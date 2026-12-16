# What Is Technical Debt and How Does It Differ from a Warning List?

Technical debt is the future cost a team bears due to technical choices or conditions that make changing, operating, or extending a system more expensive than necessary. Debt can be created when a team deliberately chooses a short-term solution to meet a deadline, or accumulate unintentionally through repeated modifications, missing tests, outdated dependencies, and hard-to-change architecture.

Technical debt is often compared to a loan. The work required to improve the design or eliminate the root cause is the “principal”. The cost incurred each time the team must work around that limitation is the “interest”. For example, a module with an unclear internal API may not cause bugs immediately, but every time a feature is added, developers must understand many special branches, write extra workarounds, and run more tests. That recurring cost is the interest of technical debt.

A warning/finding list is the set of results detected by a scanner, linter, compiler, test suite, or other tool in a single run or over a period of time. A warning can be a signal of technical debt, but it does not automatically become a debt item. Some warnings are false positives, some only reflect style conventions, some findings are bugs that need immediate fixing, and there is also important technical debt that a scanner cannot detect.

Therefore, teams need to distinguish between two things: what tools detect in the code, and which technical debt items the team decides to manage, prioritize, pay down incrementally, or accept intentionally. Continuous inspection provides evidence for that decision through rules, quality profiles, quality gates, and metrics such as coverage, duplication, and complexity; it does not replace evaluating technical and business context.

## 1. Understanding Technical Debt Through Principal and Interest

The technical debt metaphor describes two components:

- **Principal:** the work needed to remove or reduce the technical root cause. For example: breaking circular module dependencies, replacing a hard-to-use internal API, adding an appropriate abstraction, or upgrading an outdated dependency.
- **Interest:** the recurring cost incurred because that root cause remains. For example: every change requires editing multiple places, longer review times, harder-to-write tests, harder-to-investigate incidents, or maintaining workarounds.

A debt item with small principal but high interest can be worth prioritizing. For example, fixing a shared utility function may take only a few hours but can reduce bugs and repetitive work across multiple modules. Conversely, a major architectural change with very high principal but currently low interest may not need to be done right away if the system rarely changes and risks are controlled.

### Example of Technical Debt Interest

A payment service currently uses a single `PaymentManager` class that does everything: validating input, calling the provider, writing to the ledger, emitting events, and handling retries. Initially, this class helped launch the feature quickly. Over time:

- Adding a new provider requires modifying multiple conditional branches.
- Unit tests need to mock many unrelated dependencies.
- A small change can affect payment, refund, and reconciliation flows.
- Reviewers spend time tracing side effects.
- When an incident occurs, logs do not indicate which step put the transaction into a bad state.

The cost incurred on every change is the interest. The principal could be separating responsibilities, defining contracts between components, adding tests, and improving observability. The team can pay down the debt incrementally by extracting one provider or ledger flow first, rather than rewriting the entire service at once.

## 2. How Does Technical Debt Differ from a Warning List?

The two datasets may overlap, but they are not identical.

| Aspect | Technical Debt | Warning / Finding List |
|---|---|---|
| Nature | Future cost or risk caused by technical condition | Detection results from a tool or check run |
| Source | Technical analysis, team experience, incidents, difficult changes, scanners, and reviews | Static analyzer, linter, compiler, tests, dependency scanner, or other tools |
| Context | Needs relation to the system, users, change frequency, and cost | Usually tied to rule, location, severity, and detector evidence |
| Time | Can exist long-term and accrue cost across multiple cycles | Can appear or disappear between two runs |
| Decision | Needs evaluation, estimation, owner, priority, and a paydown plan | Needs verification, triage, fixing, suppression, or handling per policy |
| Management unit | Debt item or debt theme with clear goal and cost | Specific finding in a report or issue tracker |
| Can go undetected by scanners? | Yes | No, unless results come from the corresponding source |

Examples:

- A scanner reports an unused import. This may be a minor style finding, but it is usually not a technical debt item worth managing separately.
- A scanner reports high complexity in an interest-calculation function. This may be a signal of technical debt, but it requires evaluating change frequency, testability difficulty, and business risk.
- A service has no clear owner, builds only on an old machine, and has no reproducible way to create a release. This is process, build, and operational debt even though it does not necessarily appear as a warning in a source scanner.
- An actively exploited vulnerability or a bug corrupting data may need immediate handling as a risk/incident; its urgency should not be downplayed by merely logging it into a long-term technical debt backlog.

### A Finding Is Not Automatically a Debt Item

A finding should only be added to the debt backlog when there is reason to believe it creates a technical cost or risk that needs management. A team can link multiple findings to a single debt item, or a single debt item can be supported by multiple sources of evidence.

For example, ten duplication findings in the same module might all reflect one debt item: fee calculation rules are copied across multiple places. Fixing each finding individually without addressing how the rule is shared may shrink the backlog while leaving the debt principal intact.

Conversely, a debt item such as “restore reproducible builds for the reporting module” may have no specific source finding. Its evidence consists of build logs, environment dependencies, untraceable artifacts, and build recovery time.

## 3. Distinguishing Technical Debt from Bugs, Vulnerabilities, and Operational Risks

These concepts can be related, but they should not be used interchangeably.

| Concept | Meaning | Common Handling Approach |
|---|---|---|
| Technical debt | Technical condition that increases the cost or risk of future changes | Record, prioritize, and pay down according to a plan |
| Bug/defect | Actual behavior deviates from requirements or contracts | Fix according to impact level and the defect workflow |
| Vulnerability | Weakness that can be exploited or compromise safety/security | Assess security risk and remediate per security policy |
| Operational risk | Risk regarding operability, recovery, monitoring, or deployment | Mitigate through design, configuration, runbooks, and operational controls |
| Compliance gap | Failure to meet legal, standard, or policy requirements | Handle per compliance obligations and deadlines |

A bug can arise from technical debt; a vulnerability can become debt if it is known but remediation is deferred. However, if an issue is actively causing harm or is likely to be exploited, appropriate emergency handling procedures must be applied. The label “technical debt” should not be used to defer responsibility for handling incidents, critical vulnerabilities, or data corruption bugs.

## 4. Common Types of Technical Debt

Technical debt does not exist only in code. It can be categorized by where it arises so the right remediation measures can be chosen.

### Code Debt

- Functions or classes with too many responsibilities.
- Deeply nested conditional logic that is hard to understand and hard to test.
- Code duplication causing the same rule to require changes in multiple places.
- Names, APIs, or structures that do not accurately express the domain.
- Inconsistent error handling.
- Hard-to-write tests due to coupling or uncontrolled side effects.

### Architecture Debt

- Circular dependencies between modules.
- Unclear module boundaries or multiple classes directly accessing each other's internal data.
- Services with overly broad responsibilities.
- Small changes requiring multiple components to be deployed together.
- Inter-service communication lacking clear contracts or versioning.

### Test Debt

- Missing unit, integration, contract, or regression tests on critical flows.
- Flaky tests or tests dependent on execution order.
- Tests that only verify implementation details rather than protecting behavior.
- Coverage reports that do not match the commit or cannot be reproduced.
- Test suites that take too long to run, causing the team to frequently skip them.

### Dependency and Platform Debt

- End-of-life libraries or runtimes.
- Outdated build tools/plugins incompatible with current environments.
- Unlocked dependencies or lack of a dependency inventory.
- Un-updated container base images.
- Toolchains that only work on one specific machine or runner.

### Data and Integration Debt

- Schema changes without a migration strategy.
- Data with unchecked quality rules.
- Unclear retry/idempotency semantics at integration boundaries.
- Untested contracts between producers and consumers.
- Multiple data sources for the same truth without synchronization rules.

### Documentation and Operational Debt

- No valid build, deploy, or rollback instructions.
- Unknown ownership of a service or module.
- Logs/metrics/traces lacking context for investigation.
- Runbooks not reflecting current operations.
- Releases depending on undocumented manual steps.

A single debt item can span multiple categories. For example, a hard-to-deploy module may simultaneously carry architecture, test, build, and operational debt. State the primary root cause and related impacts clearly to avoid creating duplicate backlog items.

## 5. Technical Debt Can Be Intentional or Unintentional

Not all debt stems from carelessness. Sometimes a team chooses a simpler solution to validate demand, meet a deadline, or reduce immediate risk. Problems arise when the team does not understand the future cost or fails to revisit the decision when context changes.

Debt can be distinguished along two axes:

- Is the team aware that it is creating debt?
- Does the team understand the trade-offs and future consequences?

| Case | Awareness | Perspective |
|---|---|---|
| Deliberate decision with clear understanding of trade-offs | Yes | Can be a planned loan, needing an owner and review conditions |
| Deliberate decision but misjudged consequences | Partial | Risk is recognized, but cost/interest is underestimated |
| Inadvertent debt arising from lack of knowledge | Low | Needs improved knowledge, reviews, and early feedback |
| Debt accumulated due to changing context | Possibly not initially | A once-suitable solution has now become an obstacle |

### Example of Intentional Debt

A team needs to experiment with a new feature for two weeks. They use a simple adapter instead of building a generic abstraction for multiple providers. The decision can be reasonable if:

- The experiment's scope is bounded.
- The team clearly documents which part is temporary.
- There is an owner responsible for reviewing it.
- There is an exit condition, such as when a second provider is integrated.
- It does not introduce unacceptable security, data, or reliability risks.

If the temporary adapter remains in place for years, is used across multiple flows, and makes every change harder, the debt has accrued significant interest. At that point, it must be re-evaluated instead of assuming the original decision is still valid.

## 6. Identifying Technical Debt from Continuous Inspection

Continuous inspection provides signals that can help surface technical debt:

- Maintainability, bug, or security rules.
- Low coverage or untested critical branches.
- Duplication in business rules.
- High complexity in frequently changing hotspots.
- Outdated or vulnerable dependencies.
- Architecture or dependency direction violations.
- Recurring findings across multiple analysis runs.

These signals must be placed in context. For example, high complexity in a stable, rarely changed, well-tested function may carry lower priority than a moderately complex function that frequently causes regressions.

### Combining Metrics with Context

| Signal | May Suggest | Needs Further Checking |
|---|---|---|
| High complexity | Hard to understand, hard to test, or many branches | Change frequency, tests, business responsibilities, and incidents |
| High duplication | Duplicated rules, multiple places needing edits | Do the segments share the same semantics; is there an appropriate abstraction? |
| Low coverage | Missing execution evidence | Which branches are critical, are assertions meaningful, is the report accurate? |
| Recurring maintainability findings | Unresolved design issue | Do findings share the same root cause or only the same rule? |
| Outdated dependency | Hard to update or has security/compatibility risks | Support status, advisories, upgrade feasibility, and usage scope |
| Hard-to-run build/tests | Toolchain or process debt | Environment dependencies, documentation, secrets, and artifacts |

Metrics should not be converted straight into debt items without verification. A finding needs review to determine whether it creates manageable cost or risk.

## 7. Technical Debt Can Exist Outside the Warning List

Scanners only observe what their rules and input data permit. Some important debt items are difficult to detect automatically:

- Nobody understands the domain or owns the module.
- Architecture forces a single change to coordinate across multiple teams.
- Release processes rely on tribal/individual knowledge.
- Missing runbooks or incident recovery capabilities.
- Legacy data lacks a migration path.
- Undocumented or unowned API contracts.
- Tests cannot run because they depend on a decommissioned service.
- No way to identify which commit produced a production artifact.

These items must be discovered through architecture reviews, team interviews, incident analysis, build/release audits, and observing actual day-to-day work. Having zero scanner warnings does not mean having zero debt.

## 8. When Should a Warning Become a Debt Item?

Evaluate a finding against these questions:

1. Does it reflect a real problem in the current context?
2. Does the problem increase the cost of change, operations, or testing?
3. Is the impact recurring or likely to grow over time?
4. Does it share a common root cause with other findings?
5. Is there a clear solution to reduce principal or interest?
6. Who owns the code area and can make trade-off decisions?
7. Does it need immediate handling as a bug, vulnerability, or incident instead of a debt backlog item?

### Triage Examples

| Finding | Could It Be Debt? | Rationale and Decision |
|---|---|---|
| Unused import | Usually does not need a separate debt item | Fix directly in the PR or auto-fix if safe |
| High-complexity method in a hotspot | Potentially | Evaluate churn, testability, and regression risk; create a debt item if recurring cost is significant |
| Duplication of the same fee rule across multiple services | Potentially | Log a debt item by shared root cause and define appropriate abstraction boundaries |
| Missing tests for the refund flow | Potentially | Missing evidence increases change cost and risk; define which behaviors tests must protect |
| False positive from generated code | Not debt in source logic | Fix scope/exclusions or document rationale; do not put into debt backlog as hand-written code debt |
| Dependency with an actively exploited vulnerability | Not merely debt | Handle per security incident/vulnerability policy; link debt if systemic upgrade blockers remain |
| Build only runs on one person's machine | Potentially | Build/operational debt because it blocks onboarding, CI, and recovery |

There is no need to create a debt item for every warning. If the fix is tiny, clear, and within the scope of the current change, the team can fix it immediately. The debt register should focus on issues requiring decisions, tracking, or planning.

## 9. Structure of a Good Debt Item

A debt item needs enough description so others understand why it exists and why it needs to be paid down.

Recommended fields:

- **Title:** short name describing the problem or desired outcome.
- **Context:** affected modules, services, business flows, and scope.
- **Root cause:** technical root cause, not merely symptoms.
- **Evidence:** findings, metrics, test/build reports, incidents, PRs, or examples of affected changes.
- **Impact:** effect on reliability, security, delivery speed, maintainability, or operations.
- **Interest:** recurring cost or ongoing risk.
- **Principal/effort:** estimated work and dependencies required to address it.
- **Owner:** responsible team or individual.
- **Priority:** priority level and rationale.
- **Plan:** remediation steps, milestones, or review triggers.
- **Acceptance criteria:** evidence showing the debt has been reduced or eliminated.
- **Status:** open, planned, in progress, accepted, resolved, or equivalent internal status.

### Debt Item Example

```yaml
debt_item:
  id: TD-042
  title: "Extract retry handling responsibility from PaymentManager"
  area: payment-api
  root_cause: "Retry policy, provider call, and ledger update all reside in a single class."
  evidence:
    - "Complexity finding at PaymentManager.process()"
    - "Three recent PRs had to edit the same retry branch"
    - "Missing tests for timeout after provider received the request"
  impact:
    - reliability
    - change_cost
    - testability
  interest: "Every time a provider is added, multiple related branches must be edited and reviewed."
  estimated_effort: "3-5 engineer-days"
  owner: payments-team
  priority: high
  acceptance_criteria:
    - "Retry policy has an owning module and clear contract"
    - "Regression tests cover timeout and duplicate requests"
    - "Quality scan confirms reduced complexity of the target method"
  status: planned
```

This is an illustrative example, not a mandatory schema. Effort estimates must be validated by the team. Sensitive information, secrets, or customer data should not be put into the debt register.

## 10. Measuring Technical Debt: Avoiding Treating Estimates as Absolute Truth

Technical debt is hard to measure with a single number because principal, interest, and risk depend on context. Some tools provide a rule-based technical debt estimate or remediation effort. These are tool-model estimates, not guaranteed actual times for the team to complete the work.

### Reference Measures

- Estimated remediation effort per finding/rule.
- Debt ratio or remediation-to-development/maintenance effort ratio as defined by the tool.
- Number of debt items by priority and status.
- Age of findings or debt items.
- Number of times a finding reappears.
- Change lead time in hotspots.
- Number of related incidents/regressions.
- Percentage of modules with reproducible builds, tests, and reports.

### Example of Debt Ratio

Some platforms use the concept:

\[
Debt\ Ratio = \frac{Estimated\ Remediation\ Cost}{Estimated\ Development\ Cost} \times 100\%
\]

Definitions and denominators can vary across tools. Before comparing, read how the tool computes remediation cost, development cost, scope, and exclusions. Do not compare debt ratios between two projects if their profiles, languages, rule sets, or calculation methods differ.

### Limitations of Metrics

- Remediation effort may only be a heuristic.
- A low debt ratio does not prove good architecture.
- Finding counts can rise due to a new scanner or an expanded profile.
- High coverage does not prove assertions are strong enough.
- Low duplication does not prove abstractions are sound.
- Low complexity does not prove behavior is easy to understand or low risk.

Use metrics to ask questions and track trends under consistent measurement conditions. Combine quantitative evidence with technical reviews and the team's lived experience.

## 11. Prioritizing Debt Paydown by Interest, Risk, and Cost

Not every debt item needs to be paid down immediately. Prioritization can be based on:

- Impact if the issue causes a failure.
- Likelihood of the issue occurring or recurring.
- Frequency with which the code area changes.
- Number of modules/teams affected.
- Cost of workarounds or repeated reviews.
- Potential to slow down the roadmap or releases.
- Effort and dependencies required to fix.
- Opportunity to combine with already planned work.

A qualitative assessment approach:

| Priority | Signals | Handling Approach |
|---|---|---|
| Critical | Severe risk, potential data loss, security breach, or service outage | Handle immediately per incident/security policy |
| High | High interest, frequently changing hotspot, or causing repeated regressions | Schedule in the near term and assign an owner |
| Medium | Increases change cost, but has a stable workaround | Schedule cyclically or when touching the code area |
| Low | Small impact, rarely changes, no evidence of significant cost | Monitor; address opportunistically if appropriate |

Do not use a scoring matrix to replace expert judgment. If scoring is used, state the criteria, weights, and rationale explicitly. Security, data, or compliance risks may have their own separate prioritization rules.

## 12. Linking Debt Items with Findings and Continuous Inspection

Continuous inspection provides up-to-date data on code condition. The debt register manages long-term decisions and work. The two systems should be linked, not conflated.

A debt item can reference:

- Multiple findings from the same rule or multiple scanners.
- A metric snapshot at a commit.
- The pull request or issue that introduced the debt.
- Related incidents or postmortems.
- Missing tests or untrusted reports.
- Module owner and paydown plan.

A finding may also have no linked debt item if it is fixed immediately or does not represent a long-term cost. When a finding disappears after a fix, the debt item should only transition to resolved if the debt's acceptance criteria are met; a scanner no longer reporting it is insufficient proof that the entire root cause is resolved.

### Linking Example

```text
Debt item TD-042: Extract retry handling responsibility
  ├── Finding JAVA-COMPLEXITY-12 at PaymentManager.process()
  ├── Finding JAVA-DUP-03 at RetryPolicy and ProviderAdapter
  ├── PR #184: added second provider, had to edit three retry branches
  ├── Incident INC-91: timeout led to unknown payment state
  └── Acceptance evidence:
       ├── Regression tests pass
       ├── Post-fix complexity metric
       └── Review confirms clear retry contract
```

IDs are illustrative. Real links should use stable URLs or keys from the issue tracker, scanner, and incident system.

## 13. Using Quality Profiles and Quality Gates to Prevent New Debt

A key goal of continuous inspection is preventing new debt from accumulating while the team pays down old debt.

### Quality Profile

A Quality Profile defines the rule set and analyzer configuration applied to a language or project. When selecting a profile for legacy code:

- Choose rules meaningful to the project's technology and risks.
- Consider false positives and scope configurability.
- Record the profile version to explain changes in findings.
- Do not enable broad rules without understanding their impact on generated/vendor code.
- Maintain a review process for profile changes.

### Quality Gate

A Quality Gate can focus on new code so the team improves incrementally without having to resolve the entire legacy backlog at once. For example, a gate can require:

- No new critical findings introduced under mandatory rule groups.
- Coverage on new code meets an agreed threshold.
- Duplication on new code does not exceed limits.
- Mandatory analysis checks ran and reports are complete.

The gate must distinguish `Failed` from `Not evaluated` or `Error`. If a scanner did not run or a report is missing, it must not be treated as zero findings. Baselines must also be managed under control; do not reset the baseline to the current commit to turn new issues into legacy ones.

### Do Not Turn Every Metric into a Blocking Condition

A metric may be suitable for monitoring before it is trustworthy enough to block PRs. For example, a complexity metric can be tracked on dashboards initially, and thresholds applied to new code later once the team understands its distribution and false positives. Policies should be evidence-based and reviewed periodically.

## 14. Paying Down Technical Debt Incrementally

Technical debt often lives in large systems, so paying it all off at once can create broad changes and high risk. Splitting it into small slices helps the team reduce principal while gathering evidence.

One approach:

1. Select a hotspot with high impact and high interest.
2. Capture current behavior with characterization tests if tests are missing.
3. Identify a small boundary that can be changed independently.
4. Refactor or replace one part while preserving external contracts.
5. Run tests and continuous inspection after each step.
6. Re-measure relevant metrics and check the original findings.
7. Update the debt item, acceptance criteria, and remaining work.

### Example of Slicing

For `PaymentManager`:

- Slice 1: add tests for timeouts and duplicate requests.
- Slice 2: extract retry policy from provider call logic.
- Slice 3: migrate one provider to the new adapter.
- Slice 4: migrate remaining providers in separate PRs.
- Slice 5: remove legacy branches and update operational documentation.

Each slice needs its own completion criteria. Do not mark the entire debt item resolved after extracting only part of the responsibility.

## 15. Recording New Debt Transparently

Sometimes a team must choose a temporary solution. Debt can be accepted if the decision is informed and clearly bounded:

- Reason a temporary solution is needed.
- Scope and what is being simplified.
- Expected risk and interest.
- Responsible owner.
- Review condition or time trigger.
- How to detect if the risk materializes.

There is no need to create a debt item for every tiny workaround. However, if the choice impacts architecture, testability, security, data, or long-term change cost, document it in the PR/ADR or debt register per the team's workflow.

### Example of Recording in a PR

```text
Technical debt introduced: TD-057
Reason: Temporarily using a single adapter for the first provider trial.
Scope: Applies only to payment sandbox; not used for production settlement.
Risk: Retry contract must be extracted when adding a second provider.
Owner: Payments team
Review trigger: When starting integration of the second provider or before general availability release.
```

This is an illustrative template. Do not record temporary debt as a vague promise like “will refactor later”; verifiable triggers and a specific owner are required.

## 16. When Should Debt Not Be Paid Down?

Not every technical issue is worth investing in right now. It can be deferred or left unaddressed if:

- The component is about to be replaced or decommissioned.
- Current interest is very low and no changes are planned.
- Refactoring cost outweighs the benefit/risk reduction.
- The proposed solution increases coupling or adds unnecessary abstraction.
- There is not enough evidence to understand behavior; investigation/testing is needed first.
- Higher-priority mandatory work exists for security, reliability, or compliance.

A decision not to pay down debt must be explained and revisited when context changes. “Won't fix” does not mean the issue does not exist; it is a decision based on specific trade-offs and scope.

## 17. Example: Triaging a Warning List into a Debt Backlog

Suppose a scanner on the billing module produces these results:

| Finding | Initial Evidence | Post-Review Decision |
|---|---|---|
| 14 unused imports | Style rule, no behavioral impact | Fix directly in batch; do not create a separate debt item |
| High complexity in `calculateInvoice` | Function changes frequently, many regressions | Create a debt item to split invoice calculation rules and add tests |
| Duplication in three tax calculation locations | Same business rule copied | One shared debt item for tax calculation; link all three findings |
| Low coverage on refund branch | No tests for provider failures and partial refunds | Debt item for regression evidence on the refund flow |
| Warnings on generated source | Code generator produces files; source templates have no warnings | Adjust analysis scope; do not log as hand-written code debt |
| Dependency with critical CVE | Scanner confirms affected version | Handle per security policy immediately; link debt if systemic upgrade blockers exist |
| Build script only runs on an old machine | Missing supported JDK and plugins | Debt item to restore reproducible build and CI evidence |

After review, the warning list is converted into a small set of debt items with clear root causes and goals, some findings are fixed immediately, some are handled under security policy, and some are excluded from analysis scope with evidence. This is how raw findings become manageable decisions.

## 18. Common Mistakes in Managing Technical Debt

1. **Treating every warning as debt:** the backlog bloats and loses focus.
2. **Treating debt as a bug list:** ignores change cost, testing, architecture, and operations.
3. **Not describing interest:** fails to explain why a debt item should be prioritized.
4. **Recording only finding counts:** fails to link root causes or business impact.
5. **Using remediation estimates as actual time:** leads to poor planning because heuristics do not reflect context.
6. **Creating duplicate debt items:** multiple findings with the same root cause are managed as independent debts.
7. **Lumping unrelated risks together:** an overly broad debt item lacks a clear owner or acceptance criteria.
8. **No owner and review date:** debt lingers indefinitely.
9. **Paying old debt without preventing new debt:** the backlog keeps growing back.
10. **Setting gates too broadly upfront:** PRs get blocked by un-triaged legacy findings.
11. **Resetting baselines to clean up dashboards:** hides new findings and destroys history.
12. **Measuring success by decreased finding counts:** could merely reflect profile changes, exclusions, or missing reports.
13. **Large refactors without characterization tests:** increases the risk of unintended behavioral changes.

## 19. Checklist for Distinguishing Debt from Warnings

When reviewing a finding, check:

- [ ] Is the finding reproducible or confirmed at the exact source revision?
- [ ] Do the rule and detector apply appropriately to the context?
- [ ] Is this a bug/vulnerability needing a separate workflow, or a long-term maintainability issue?
- [ ] Does the issue increase change, operational, or testing costs?
- [ ] Is there recurring interest or cumulative risk?
- [ ] Do other findings share the same root cause?
- [ ] Can it be fixed immediately in the current PR within a safe scope?
- [ ] If tracking is needed, does the debt item have an owner, impact, effort, and acceptance criteria?
- [ ] Is it linked to findings, metrics, incidents, or PRs as evidence?
- [ ] Are there any false positive, exception, or won't-fix decisions requiring an audit trail?

## 20. Checklist for Managing a Debt Backlog

- [ ] Each debt item describes a clear root cause and scope.
- [ ] Principal and interest are explained, not just a single effort number.
- [ ] Impact is tied to modules, business flows, or risks.
- [ ] Evidence includes commit, report, metric, or incident references.
- [ ] Findings with the same root cause are linked rather than creating duplicate items.
- [ ] Owner and trade-off decision-maker are identified.
- [ ] Priority is based on impact, recurrence, change frequency, and cost of delay.
- [ ] There is an incremental paydown plan and acceptance criteria.
- [ ] Accepted debt has documented rationale, scope, and review triggers.
- [ ] Quality Profile and Quality Gate control new debt within a reliable scope.
- [ ] Baselines are not automatically reset to hide new findings.
- [ ] A debt item is only closed when there is evidence the objective is met.

## 21. Practical Principles

- View technical debt as a future cost or risk, not another name for every warning.
- Use principal to describe the work to remove the root cause and interest to describe recurring cost.
- Distinguish technical debt from bugs, vulnerabilities, incidents, and compliance gaps.
- Use findings, metrics, and reports as evidence; review context before creating debt items.
- Find root causes and group related findings in a controlled manner.
- Record owner, impact, effort, priority, plan, and acceptance criteria for tracked debt.
- Use Quality Profiles/Gates to prevent new debt in new code while managing the legacy backlog separately.
- Never treat a single metric or remediation estimate as an absolute conclusion.
- Pay down debt in small slices with tests and evidence after each step.
- Record intentional debt with review conditions; do not let workarounds become vague commitments.

Technical debt describes the cost and risk that technical condition creates over time; a warning list only records what tools detect within the analysis scope. When a team verifies findings, identifies root causes, evaluates principal and interest, and manages them as debt items with owners and completion criteria, continuous inspection data becomes a sound basis for technical investment decisions. The goal is not to empty the dashboard of warnings, but to reduce actual change costs and risks while preventing new debt from accumulating.
