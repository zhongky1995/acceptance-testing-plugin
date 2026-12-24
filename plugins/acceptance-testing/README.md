# 验收测试

七个按需技能与基于证据的验收执行工具，面向通过 AI 开发产品的负责人。默认复用现有环境，先确定本轮标准和预算，再执行必要测试与生成报告。

**0.6.0** 支持按需核对独立执行条件与评价机制的对照证据。可继续按对象验证多阶段故障、续办与重复副作用。参见[多阶段故障与续办验收](references/workflow-recovery.md)。从 0.1.x / 0.2.x 升级时保留已有档案；新验收使用 schema 1.2，旧轮次仅用于历史复核。

业务检查区分定义/标准依据、实现符合性和真实业务效果，按[业务分析与校验](references/business-validation.md)处理多角色价值、AI 内容及反馈归属。必要检查进入现有门禁，程序不自动判断语义或商业价值。

需要 Python 3.10+ 标准库及宿主已有的文件、命令或浏览器能力。插件不自动安装测试框架，不另接模型 API。不同模型和宿主的实际支持范围以已验证记录为准。

安装后可描述：

> 用验收测试检查我的项目。这是持续开发中的本地产品，本轮重点验证审批规则和相关回归。复用已有环境，先说明预计投入，执行后给我报告。

完整安装说明、使用示例、验证范围与反馈入口：

[GitHub 仓库](https://github.com/zhongky1995/acceptance-testing-plugin)

每轮证据默认保存在目标项目的 .acceptance 目录。分享档案前检查敏感信息。tests/fixtures 中的审批程序故意含缺陷，只用于隔离测试。

本插件采用 [MIT 许可证](LICENSE)。

执行内核使用 schema 1.2，把实现、需求适配与交互分开计算。readiness 自动列缺口；观察先 check 再 record；完整产品门禁用 gate。局部 focused 检查不会获得整体通过。旧档案只做历史解释，不覆盖原记录。详见 [程序验收协议](references/acceptance-protocol.md)。

程序约束包括五类风险适用矩阵、按内容去重的样本覆盖、真实双向契约适配器、冻结步骤及逐样本轨迹绑定、结论强度与请求/token/费用账本。默认本地离线，仍无额外依赖。详见 [风险与证据协议](references/assurance.md)。single_run 不获得产品验收通过；代表性与持续性也仅覆盖声明矩阵或窗口。

0.4.0 提供通用项目 CI 模板：`scripts/qa_ci.py init --project PROJECT`。已有 CI 用 `--runner-only`，按风险复用既有测试，交付另执行完整产品 gate。详情见 [项目 CI 接入](references/ci-integration.md)。验收 schema 继续为 1.2。
