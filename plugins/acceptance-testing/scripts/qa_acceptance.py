"""Versioned acceptance policy shared by every host, skill and CLI entry point."""
from qa_store import QAError

LAYERS = ("implementation", "need_fit", "interaction")
LAYER_LABELS = {"implementation": "实现符合性", "need_fit": "需求适配", "interaction": "交互与可用性"}
STATES = ("loading", "empty", "error", "interrupted", "permission")
SURFACES = {"gui", "cli", "api", "background", "unknown"}
METHODS = {"analysis", "ui_walkthrough", "human_observation"}
RELEASE_AREAS = {"business": "最新业务口径", "entry": "正式入口", "architecture": "架构依赖"}
RELEASE_STATUSES = {"verified": "已核对", "conflict": "存在冲突", "unknown": "待核实"}


def need(ok, message):
    if not ok:
        raise QAError(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def sources(value):
    return isinstance(value, list) and bool(value) and all(text(v) for v in value)


def assessment(case):
    # Unclassified technical cases can never satisfy business or interaction checks.
    return case.get("assessment", {"layer": "implementation", "checkpoints": ["outcome"]})


def needs_release_review(scope, scenario):
    return scope == "product" or scenario == "target-delivery"


def template(scope="product", scenario="local-iteration"):
    policy = {"scope": scope, "reason": "", "sources": [], "surfaces": ["unknown"],
              "layers": {layer: {"status": "required"} for layer in LAYERS},
              "journeys": [], "surface_exclusions": []}
    if needs_release_review(scope, scenario):
        policy["release_review"] = {"risks": []}
    return policy


# Only declared, consequential business claims need additional observations.
PROOF_POINTS = {"independent": "workflow_fit", "contrast": "goal_alignment"}


def validate_release_review(policy):
    if "release_review" not in policy:
        return
    review = policy["release_review"]
    need(isinstance(review, dict) and set(review) <= (RELEASE_AREAS.keys() | {"risks"}), "release_review 核对字段无效")
    for area, label in RELEASE_AREAS.items():
        if area in review:
            item = review[area]
            need(isinstance(item, dict) and item.get("status") in RELEASE_STATUSES and text(item.get("finding"))
                 and sources(item.get("sources")), f"上线前核对/{label}：需要有效状态、实际发现和依据")
    risks = review.get("risks", [])
    need(isinstance(risks, list), "上线前核对/关键风险必须为列表")
    for risk in risks:
        need(isinstance(risk, dict) and text(risk.get("finding")) and sources(risk.get("sources"))
             and isinstance(risk.get("case_ids"), list) and all(text(case_id) for case_id in risk["case_ids"]),
             "上线前核对/关键风险需要具体影响、依据和用例编号列表")
        if "proof" in risk:
            need(text(risk["proof"]) and risk["proof"] in PROOF_POINTS, "未知的关键风险取证方式")


def expand_focused_deferrals(plan):
    """Reuse a declared local scope only for explicit deferrals, before freezing."""
    policy = plan.get("acceptance")
    if (plan.get("schema_version") != "1.2" or plan.get("scenario") != "local-iteration"
            or not isinstance(policy, dict) or policy.get("scope") != "focused"
            or not text(policy.get("reason")) or not sources(policy.get("sources"))):
        return
    assurance = plan.get("assurance")
    groups = [policy.get("layers")]
    if isinstance(assurance, dict):
        groups.append(assurance.get("features"))
    if isinstance(policy.get("journeys"), list):
        groups.extend(j.get("states") for j in policy["journeys"] if isinstance(j, dict))
    for group in groups:
        if isinstance(group, dict):
            for rule in group.values():
                if rule == {"status": "deferred"}:
                    rule.update(reason=policy["reason"], sources=list(policy["sources"]))


def validate_acceptance(plan):
    if plan["schema_version"] == "1.0":
        return  # History is readable; execution and product approval have separate guards.
    expand_focused_deferrals(plan)
    policy = plan.get("acceptance")
    need(isinstance(policy, dict), "缺少 acceptance；请用新版 init 建立验收范围")
    need(policy.get("scope") in {"product", "focused"}, "acceptance.scope 必须为 product 或 focused")
    validate_release_review(policy)
    need(text(policy.get("reason")) and sources(policy.get("sources")), "验收范围需要理由与来源")
    surfaces = policy.get("surfaces")
    need(isinstance(surfaces, list) and surfaces and all(s in SURFACES for s in surfaces), "需要声明产品入口类型")
    layers = policy.get("layers")
    need(isinstance(layers, dict) and set(layers) == set(LAYERS), "三类验收必须逐项声明，不得省略")
    for layer, rule in layers.items():
        need(isinstance(rule, dict) and rule.get("status") in {"required", "deferred", "not_applicable"}, "验收适用状态无效")
        if rule["status"] != "required":
            need(text(rule.get("reason")) and sources(rule.get("sources")), f"{layer} 未评估/不适用需要理由与来源")
        if policy["scope"] == "product" and layer in {"implementation", "need_fit"}:
            need(rule["status"] == "required", "整体验收不能略过实现或需求适配")
        if layer == "interaction" and rule["status"] == "not_applicable":
            need(not set(surfaces) & {"gui", "cli", "unknown"}, "存在用户入口或入口未知，交互不能声明不适用")
        if policy["scope"] == "product":
            need(rule["status"] != "deferred", "整体验收的必要板块不能延期后仍申请整体通过")
    need(any(rule["status"] == "required" for rule in layers.values()), "本轮至少需要一类必要验收")
    journeys = policy.get("journeys")
    need(isinstance(journeys, list), "journeys 必须是列表")
    by_id = {}
    req_ids = {r["id"] for r in plan["requirements"]}
    for journey in journeys:
        need(isinstance(journey, dict), "任务必须是对象")
        for key in ["id", "title", "role", "trigger", "entry", "outcome"]:
            need(text(journey.get(key)), f"任务缺少 {key}")
        need(journey["id"] not in by_id, "任务编号重复")
        by_id[journey["id"]] = journey
        need(sources(journey.get("sources")), "任务需要独立于实现的依据")
        refs = journey.get("requirement_ids")
        need(isinstance(refs, list) and refs and all(r in req_ids for r in refs), "任务要求对应关系无效")
        steps = journey.get("steps")
        need(isinstance(steps, list) and steps, "任务需要预期路径")
        ids = set()
        for step in steps:
            need(isinstance(step, dict) and all(text(step.get(k)) for k in ["id", "action", "feedback"]), "路径步骤需要编号、动作和可见反馈")
            need(step["id"] not in ids, "路径步骤编号重复")
            ids.add(step["id"])
        patterns = journey.get("patterns", [])
        need(isinstance(patterns, list), "patterns 必须是列表")
        for pattern in patterns:
            need(isinstance(pattern, dict) and all(text(pattern.get(k)) for k in ["name", "reason", "source"])
                 and pattern.get("decision") in {"adopt", "adapt", "not_applicable"}, "常规模式需要来源、适用判断及理由")
        states = journey.get("states", {})
        need(isinstance(states, dict) and set(states) <= set(STATES), "未知的交互状态")
        for state in states.values():
            need(isinstance(state, dict) and state.get("status") in {"required", "not_applicable", "deferred"}, "交互状态适用性无效")
            need(state["status"] != "deferred" or policy["scope"] == "focused", "整体验收不能延期适用状态")
            if state["status"] != "required":
                need(text(state.get("reason")) and sources(state.get("sources")), "跳过交互状态需要理由与来源")
    exclusions = policy.get("surface_exclusions", [])
    need(isinstance(exclusions, list), "surface_exclusions 必须是列表")
    for item in exclusions:
        need(isinstance(item, dict) and text(item.get("path")) and text(item.get("reason"))
             and sources(item.get("sources")), "排除界面线索需要路径、理由与依据")
    for case in plan["cases"]:
        item = assessment(case)
        need(isinstance(item, dict) and item.get("layer") in LAYERS, "用例验收层面无效")
        if case["required"]:
            need(layers[item["layer"]]["status"] == "required", "必需用例的所属板块不能同时声明未评估或不适用")
        points = item.get("checkpoints")
        need(isinstance(points, list) and points and all(text(p) for p in points) and len(points) == len(set(points)), "用例需要不重复的检查点")
        for key in PROOF_POINTS.keys() & item.keys():
            need(plan["schema_version"] == "1.2" and item["layer"] == "need_fit"
                 and PROOF_POINTS[key] in points, f"{key} 需关联业务观察的 {PROOF_POINTS[key]}")
        if "independent" in item:
            rule = item["independent"]
            need(isinstance(rule, dict) and text(rule.get("start")) and sources(rule.get("requires")),
                 "独立能力必须明确正常起点和必要条件")
        journey_id = item.get("journey_id")
        if journey_id is not None:
            need(journey_id in by_id, "用例对应的任务不存在")
            need(set(case["requirement_ids"]) & set(by_id[journey_id]["requirement_ids"]), "用例与任务必须关联同一要求")
        if item["layer"] != "implementation":
            need(journey_id in by_id, "需求适配与交互检查必须对应用户任务")
            need(case["executor"]["kind"] == "observation", "语义/交互检查必须导入观察，命令成功不能替代")


def expected_points(layer, journey):
    if layer == "implementation":
        return ["outcome"]
    if layer == "need_fit":
        return ["goal_alignment", "workflow_fit"]
    return (["entry", "comprehension", "feedback", "completion"]
            + [f"step:{s['id']}" for s in journey["steps"]]
            + [f"state:{name}" for name, state in journey.get("states", {}).items() if state["status"] == "required"])


def matching_cases(plan, layer, journey_id, point):
    return [c for c in plan["cases"] if c["required"] and c["in_scope"]
            and assessment(c)["layer"] == layer and assessment(c).get("journey_id") == journey_id
            and point in assessment(c)["checkpoints"]]


def readiness(plan, snapshot=None):
    """Derive obligations, never trust an agent's aggregate 'coverage complete' flag."""
    if plan["schema_version"] == "1.0":
        return {"scope": "legacy", "obligations": [], "exceptions": [], "layers": {},
                "gaps": ["旧方案未声明三类验收；只能解释历史，不能获得新版整体通过"]}
    policy = plan["acceptance"]
    gaps, obligations, exceptions = [], [], []
    layer_gaps = {layer: [] for layer in LAYERS}

    def gap(message, layer):
        gaps.append(message)
        layer_gaps[layer].append(message)

    if "unknown" in policy["surfaces"]:
        gap("产品入口类型尚未核实", "interaction")
    if "gui" not in policy["surfaces"]:
        excluded = {i["path"] for i in policy.get("surface_exclusions", [])}
        for signal in (snapshot or plan["snapshot"]).get("ui_signals", []):
            if signal not in excluded:
                gap(f"发现界面线索 {signal}；声明 gui 或提供排除依据", "interaction")
    exceptions.extend(policy.get("surface_exclusions", []))
    for layer, rule in policy["layers"].items():
        if rule["status"] != "required":
            exceptions.append({"layer": layer, **rule})
            continue
        journeys = policy["journeys"]
        if not journeys and layer != "implementation":
            gap(f"{LAYER_LABELS[layer]}：缺少关键用户任务", layer)
        targets = journeys or ([None] if layer == "implementation" else [])
        for journey in targets:
            jid = journey["id"] if journey else None
            if journey and layer == "interaction":
                if not journey.get("patterns"):
                    gap(f"{jid}：未评估常规交互模式的适用性", layer)
                for state in STATES:
                    if state not in journey.get("states", {}):
                        gap(f"{jid}：尚未判断 {state} 状态是否适用", layer)
                    elif journey["states"][state]["status"] != "required":
                        exceptions.append({"journey_id": jid, "state": state, **journey["states"][state]})
            for point in expected_points(layer, journey):
                cases = matching_cases(plan, layer, jid, point)
                item = {"layer": layer, "journey_id": jid, "checkpoint": point, "case_ids": [c["id"] for c in cases]}
                obligations.append(item)
                if not cases:
                    gap(f"{jid or '本轮'}/{layer}/{point}：缺少范围内的必需用例", layer)
    from qa_policy import coverage
    assurance = coverage(plan)
    gaps.extend(assurance["gaps"])
    result = {"assurance": assurance, "scope": policy["scope"], "reason": policy["reason"], "sources": policy["sources"],
              "surfaces": policy["surfaces"], "layers": policy["layers"], "obligations": obligations,
              "exceptions": exceptions, "gaps": gaps, "layer_gaps": layer_gaps}
    if needs_release_review(policy["scope"], plan["scenario"]):
        review = policy.get("release_review", {})
        result["release_review"] = review
        gaps.extend(release_review_gaps(plan, review))
    return result


def release_review_gaps(plan, review):
    gaps = []
    for area, label in RELEASE_AREAS.items():
        item = review.get(area)
        if not item:
            gaps.append(f"上线前核对/{label}：缺少实际核对记录")
        elif item["status"] != "verified":
            gaps.append(f"上线前核对/{label}：{RELEASE_STATUSES[item['status']]}（{item['finding']}）")
    risks = review.get("risks", [])
    if not risks:
        gaps.append("上线前核对：未从业务、正式入口或架构依赖选出关键风险")
    required = {c["id"]: c for c in plan["cases"] if c["required"] and c["in_scope"]}
    confirmed = {r["id"] for r in plan["requirements"] if r["required"] and r["status"] == "confirmed"}
    for risk in risks:
        label = f"关键风险「{risk['finding']}」"
        if not risk["case_ids"] or not set(risk["case_ids"]) <= required.keys():
            gaps.append(f"{label}：未完整关联范围内的必需用例")
            continue
        req, expected, failure = (risk.get(k) for k in ("requirement_id", "expected", "failure_signal"))
        if not text(req) or req not in confirmed:
            gaps.append(f"{label}：未关联已确认的必需要求")
            continue
        if not text(expected) or not text(failure) or expected.strip() == failure.strip():
            gaps.append(f"{label}：需要区分预期结果和风险发生时可观察的失败信号")
            continue
        proof = risk.get("proof")
        if proof and (risk.get("checkpoint") != PROOF_POINTS[proof]
                      or not any(proof in assessment(required[cid]) for cid in risk["case_ids"])):
            gaps.append(f"{label}：{proof} 缺少对应的必需业务观察或检查点")
        for cid in risk["case_ids"]:
            case = required[cid]
            if req not in case["requirement_ids"]:
                gaps.append(f"{label}：{cid} 未验证要求 {req}")
            if expected != risk_expectation(plan, case, risk.get("checkpoint")):
                gaps.append(f"{label}：{cid} 未绑定同一预期断言，核对具体检查点及其预期结果")
    return gaps


def risk_expectation(plan, case, point):
    """Resolve a specific assertion. Step feedback overrides generic case text."""
    item = assessment(case)
    points = item["checkpoints"]
    if point is None and len(points) == 1:
        point = points[0]
    if point not in points:
        return None
    journey = next((j for j in plan["acceptance"]["journeys"] if j["id"] == item.get("journey_id")), None)
    if journey:
        step = next((s for s in journey["steps"] if point == f"step:{s['id']}"), None)
        if step:
            return step["feedback"]
    return case.get("point_expectations", {}).get(point, case["expected"] if len(points) == 1 else None)


def baseline_blocker(plan, case, statuses):
    item = assessment(case)
    policy = plan.get("acceptance", {})
    if item["layer"] != "interaction" or policy.get("layers", {}).get("need_fit", {}).get("status") != "required":
        return None
    for point in ["goal_alignment", "workflow_fit"]:
        cases = matching_cases(plan, "need_fit", item["journey_id"], point)
        if not cases or not all(statuses.get(c["id"]) == "passed" for c in cases):
            return "交互检查前需完成同一任务的需求与路径基线核对"
    return None


def business_issues(item, payload, linked):
    """Cross-check recorded conditions and sample outcomes, never infer quality from prose."""
    issues = []
    if "independent" in item:
        run = payload.get("execution")
        if not isinstance(run, dict) or not text(run.get("start")) or not linked(run.get("evidence_indices")):
            issues.append("独立能力缺少实际起点和运行证据")
        else:
            if run.get("mode") != "live":
                issues.append("未实际运行，回放只能证明所回放的环节")
            if run.get("start_matches") is not True:
                issues.append("未证实实际起点符合正常来料")
            if run.get("assistance") != []:
                issues.append("关键步骤有人代办或未交代人工贡献，不能证明独立完成")
            available = run.get("available")
            missing = set(item["independent"]["requires"]) - set(available if sources(available) else [])
            if missing:
                issues.append("未具备或未证实必要条件：" + "、".join(sorted(missing)))
    if "contrast" in item:
        point = next((a for a in payload.get("assertions", []) if a.get("checkpoint") == "goal_alignment"), {})
        indices = point.get("evidence_indices")
        seen = set()
        for sid, expected in item["contrast"].items():
            rows = [r for r in payload.get("sample_evidence", []) if isinstance(r, dict) and r.get("id") == sid]
            if len(rows) != 1:
                issues.append(f"{sid} 缺少唯一对照记录")
                continue
            row = rows[0]
            evidence = row.get("evidence_indices")
            if not linked(evidence) or not linked(indices) or not set(evidence).intersection(indices):
                issues.append(f"{sid} 对照证据未关联业务断言")
                continue
            location = (tuple(sorted(set(evidence))), str(row.get("locator", "")).strip())
            if location in seen:
                issues.append(f"{sid} 对照结果未分别定位")
            seen.add(location)
            actual = row.get("decision")
            if actual not in ("accept", "flag"):
                issues.append(f"{sid} 缺少实际处置结果")
            elif actual != expected and point.get("passed") is not False:
                issues.append(f"{sid} " + ("错误放行" if expected == "flag" else "错误干预") + "，业务断言不能通过")
    return issues


def observation_issues(plan, case, payload):
    """Validate point-level observations, not the truth of their semantic judgment."""
    item = assessment(case)
    if (item["layer"] == "implementation" and plan["schema_version"] != "1.2") or payload.get("status") in {"blocked", "skipped"}:
        return []
    from qa_policy import binding_issues
    issues = binding_issues(plan, case, payload)
    method, actor = payload.get("method"), payload.get("actor_kind")
    if method not in METHODS or actor not in {"agent", "human"}:
        issues.append("需要真实观察方法与执行者类型")
    if method == "human_observation" and actor != "human":
        issues.append("Agent 走查不能登记为真实用户观察")
    if item["layer"] == "interaction" and method not in {"ui_walkthrough", "human_observation"}:
        issues.append("接口结果或文档分析不能替代交互走查")
    files = payload.get("evidence_files", [])

    def linked(value):
        return (isinstance(value, list) and bool(value) and all(type(v) is int and 0 <= v < len(files) for v in value))

    if item["layer"] == "need_fit" and plan["schema_version"] == "1.2":
        issues.extend(business_issues(item, payload, linked))
    assertions = payload.get("assertions", [])
    for point in item["checkpoints"]:
        found = [a for a in assertions if a.get("checkpoint") == point]
        if not found or any(not text(a.get("expected")) or not text(a.get("actual")) or not linked(a.get("evidence_indices")) for a in found):
            issues.append(f"{point}：缺少预期、实际与原始文件对应关系")
    if item["layer"] == "interaction":
        execution = payload.get("execution", {})
        if not isinstance(execution, dict):
            return issues + ["缺少实际界面操作记录"]
        if execution.get("surface") not in {"gui", "cli"} or execution.get("surface") not in plan["acceptance"]["surfaces"]:
            issues.append("走查入口与方案的用户界面类型不一致")
        if not text(execution.get("entry")) or type(execution.get("backend_bypass")) is not bool or execution.get("backend_bypass"):
            issues.append("需要实际用户入口；后台绕过不能证明交互通过")
        if execution.get("source_access") not in {"none", "implementation-informed"}:
            issues.append("需声明走查是否利用了实现知识")
        if not isinstance(execution.get("assistance"), list) or not all(text(v) for v in execution["assistance"]):
            issues.append("需记录辅助说明/人工补救，无辅助填写空列表")
        trace = execution.get("trace")
        if not isinstance(trace, list) or not trace or any(not isinstance(s, dict) or not text(s.get("action"))
                or not text(s.get("visible_result")) or not linked(s.get("evidence_indices")) for s in trace):
            issues.append("缺少有原始文件定位的实际操作轨迹")
    return issues
