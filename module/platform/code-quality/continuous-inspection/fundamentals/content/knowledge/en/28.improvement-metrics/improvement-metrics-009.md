# Adjusting Processes Based on Evidence and Maintenance Cost

Continuous inspection creates sustainable value only when teams use measurement results to adjust how software is built. Adding rules, raising coverage thresholds, or enabling quality gates does not automatically improve code. Every process change introduces potential benefits alongside maintenance costs: CI runtime, developer time handling findings, rule tuning effort, exception governance, platform support, and workflow complexity.

A sound process answers three questions:

1. What evidence shows the current process is falling short of its goal?
2. What change is likely to improve outcomes without creating costs or risks greater than the benefits?
3. After making the change, what will the team measure to confirm the improvement is real and sustainable?

This lesson explains how to adjust continuous inspection based on evidence and maintenance cost. It covers the loop of measuring, hypothesizing, experimenting, evaluating, and standardizing; choosing suitable metrics; accounting for direct and hidden costs; prioritizing improvements to rules, quality profiles, quality gates, and pipelines; and deciding whether to continue, adjust, or drop a measure.

## 1. Purpose of process improvement

Improvement does not mean pushing every metric upward or downward in one direction. The goal is increasing risk detection and remediation capability at a reasonable cost while keeping feedback fast and trustworthy.

In continuous inspection, target outcomes may include:
- Catching critical bugs and vulnerabilities earlier.
- Reducing new high-impact findings entering the main branch.
- Increasing reliability of tests and coverage reports.
- Reducing time from push to developer feedback.
- Reducing false positives and findings lacking clear remediation steps.
- Controlling new duplication and complexity.
- Shortening resolution time for confirmed findings.
- Keeping pipelines stable and easy to operate.
- Lowering maintenance costs for rules, profiles, exceptions, and CI integrations.

A process can initially report more findings and still represent an improvement because scanners are configured more thoroughly. Conversely, fewer findings can be a bad sign if rules were disabled or scan scope shrank.

### 1.1. Distinguishing outcome and output

**Output** is what the process produces:
- Number of analyses executed.
- Number of findings recorded.
- Number of PRs with a quality gate.
- Number of reports generated.
- Number of rules enabled.
- Number of tests run.

**Outcome** is meaningful change:
- Critical risks caught prior to merge.
- Remediation time reduced.
- Fewer regressions.
- Developers fix issues within the same PR cycle.
- Analysis scope is complete and trustworthy.
- Operating cost per repository drops.

Do not substitute output for outcome. Enabling 100 extra rules does not prove quality improved if findings are inaccurate or ignored.

## 2. Start with an evidence-backed problem

Before changing processes, describe the observed problem. Avoid starting with ready-made solutions like "raise coverage to 90%" or "block all warnings".

A good problem statement specifies:
- What is happening?
- Which repositories, modules, or workflows are affected?
- How frequent and severe is the impact?
- Where does the evidence come from?
- Who is affected?
- What is the current cost?
- What factors make existing data unreliable?

### 2.1. Problem statement example

Insufficient statement:
> Developers often ignore quality alerts.

Verifiable statement:
> Over the past 6 weeks, 42% of new maintainability findings in PRs received no disposition before or after merge. Sample reviews show many findings fail to specify impact or fix direction; median handling time is 3 days. PRs with over 15 inline comments show lower response rates than the rest.

The second statement helps the team formulate a concrete hypothesis: reducing noisy comments, grouping findings, and improving feedback content may increase triage rates.

### 2.2. Separating data from interpretation

Example:
- Data: P95 PR feedback latency rose from 12 to 24 minutes.
- Interpretation: the scanner might be the cause.
- Verification needed: queue time, build duration, test duration, network, and report upload.

Never conclude a scanner is slow solely from total pipeline duration. Decompose the stages.

## 3. Establish a baseline before adjusting

A baseline is the pre-change comparison point. Without a baseline, teams cannot tell whether subsequent results improved, worsened, or simply fluctuated naturally.

### 3.1. Code quality baseline

Collect as applicable:
- New findings by type and severity.
- Confirmed vulnerabilities.
- Security hotspots awaiting review.
- New-code coverage.
- Duplication on new code.
- Complexity per method/module.
- Test failures and flaky tests.
- Reopened findings.
- Time from detection to remediation.

### 3.2. Inspection system baseline

Measure alongside code metrics:
- Scan completion rate.
- Scope completeness.
- Report freshness.
- Analyzer error rate.
- Queue time.
- Analysis duration.
- Feedback latency.
- Missing report rate.
- False positive rate in reviewed samples.
- Job retry or flakiness rate.

If scans cover only part of a module or reports are stale, code quality metrics can produce misleading conclusions.

### 3.3. Cost baseline

Capture effort across:
- Developer time triaging findings.
- Reviewer time verifying alerts.
- Platform team time maintaining pipelines.
- Quality owner time tuning rules/profiles.
- Time handling exceptions.
- Compute and storage.
- License or usage fees.
- CI wait time.
- Training and support effort.

Perfect precision is not needed from day one. Time sampling or documented estimates work well, provided before/after comparisons remain consistent.

## 4. Choose metrics that answer a specific question

A metric is useful only when tied to a decision. Before adding a metric to a dashboard, ask: "If this number changes, what will the team do?"

### 4.1. Code quality metric group

| Metric | Question it can answer | Limitations |
|---|---|---|
| New critical findings | Are new serious risks being introduced? | Requires reviewing accuracy and exposure |
| Confirmed vulnerabilities | How many verified security risks remain? | Does not represent all undetected risks |
| New-code coverage | Do tests execute newly changed code? | Does not prove strong assertions |
| Duplication on new code | Do PRs introduce significant clones? | Clones do not always warrant shared abstractions |
| Complexity trend | Is new logic harder to understand/test? | Thresholds depend on metric and context |
| Reopened findings | Are addressed issues recurring? | Requires stable identities/fingerprints |
| Time to remediation | How quickly are findings resolved? | Depends on severity and confirmation timing |

### 4.2. Process effectiveness metric group

- PR feedback latency.
- Triaged finding rate.
- Rate of findings with valid dispositions.
- Rate of findings confirmed actionable.
- Finding review duration.
- Rate of gate failures resolved within the same PR.
- Rate of active exceptions past their review date.
- Rate of developer pipeline reruns due to infrastructure errors.

### 4.3. Reliability metric group

- Scan completion rate.
- Scope coverage.
- Report SHA match rate.
- Missing evidence rate.
- Tool error rate.
- False-positive rate on reviewed samples.
- Rate of analyses carrying complete rule/profile/gate/scope revision metadata.
- Rate of reproducible reports.

### 4.4. Maintenance cost metric group

- Cost per analysis.
- CI compute minutes per PR.
- Developer minutes spent on findings.
- Platform support hours per month.
- Rule maintenance hours.
- Exception review hours.
- Storage growth.
- License/usage cost per repository.
- Downtime or gate blockage costs.

Do not build a dashboard with dozens of metrics lacking owners or linked actions. Pick a few primary metrics and use diagnostic metrics when investigating.

## 5. Leading indicators and lagging indicators

Both metric types give visibility into early signals and long-term results.

**Leading indicators** show whether the process is operating properly:
- Scan completion rate.
- Fresh and SHA-matched report rate.
- Finding triage rate.
- Rate of test tasks actually executing.
- Rate of PRs receiving feedback within target time.
- Rate of exceptions reviewed on schedule.

**Lagging indicators** reflect realized outcomes:
- Production defects.
- Security incidents.
- Post-release regressions.
- Resolution time for critical issues.
- Maintenance or incident costs.
- Reopened finding counts.

Relying solely on lagging indicators alerts teams too late. Relying solely on leading indicators risks optimizing pipelines without improving product outcomes.

### 5.1. Combining both indicator types

For example, scan completion rising from 90% to 99% is a healthy signal for the inspection system. To know whether it improved quality, also monitor critical issues fixed pre-merge and post-release regressions.

Do not claim higher scan completion reduces production bugs until evidence links the two.

## 6. Evaluating metric validity

Metrics are easily misread when definitions, scopes, or data sources change.

Before comparing, check:
- Did the formula remain constant?
- Are scope and modules identical?
- Did the analyzer version change?
- Is there a new rule/profile revision?
- Was the baseline reset?
- Are reports missing or stale?
- Is the sample size large enough?
- Did team composition, workload, or release cadence change?

### 6.1. Example: coverage rises while test quality does not

Coverage climbing from 70% to 82% might result from:
- New tests genuinely covering important branches.
- Generated code excluded from the denominator.
- Narrowed source scope.
- Tests running without verifying outcomes in assertions.
- A new report format using a different formula.

Review tests and scope before declaring improvement.

### 6.2. Example: findings drop while detection capability also drops

Findings falling after an analyzer upgrade might result from:
- Reduced false positives.
- Deprecated rules.
- Rules disabled in the profile.
- Expanded exclusions.
- Scanners skipping a module.
- Changed baselines.

Check rule/profile revisions and scope completeness before concluding the codebase improved.

## 7. Evidence-based improvement loop

A loop can consist of six steps:

1. Measure and confirm the baseline.
2. Identify an impactful problem.
3. Formulate a testable hypothesis.
4. Pick a small change and experiment.
5. Evaluate outcomes alongside costs.
6. Standardize, adjust, or roll back.

~~~mermaid
flowchart TD
    A[Collect baseline] --> B[Identify problem]
    B --> C[Formulate hypothesis]
    C --> D[Select small intervention]
    D --> E[Pilot and measure]
    E --> F{Better outcome and acceptable cost?}
    F -- Yes --> G[Standardize and expand]
    F -- Unclear --> H[Gather more evidence]
    F -- No --> I[Adjust or roll back]
    H --> C
    I --> C
    G --> J[Monitor continuously]
    J --> A
~~~

### 7.1. Do not change multiple factors at once

If analyzer, quality profile, thresholds, CI runners, and comment formatting all change simultaneously, it is nearly impossible to know which factor drove results.

When possible, change a small isolated group while keeping other conditions stable. If technical dependencies force multiple changes together, document them and design a measurement plan capable of separating impacts.

### 7.2. Set appropriate observation periods

One week may suffice to evaluate queue time, yet fail to confirm fewer production defects. Observation duration must fit:
- PR frequency.
- Finding volume.
- Release cadence.
- Incident frequency.
- Lag from change to consequence.

Do not conclude prematurely from a handful of PRs or a single pipeline run.

## 8. Formulating improvement hypotheses

A good hypothesis states the change, target, expected outcome, and measurement plan.

Template:
> If we change [intervention] for [scope], then [outcome] will improve because of [mechanism]. We will measure [primary metric] and monitor [guardrail] over [observation window].

Example:
> If duplicate maintainability findings are grouped by file/rule in the PR summary, developers will triage faster because they read fewer repetitive comments. Measure triage time and disposition rate; monitor missed finding rates and reviewer satisfaction.

### 8.1. Hypotheses must state a mechanism

Do not simply say "adding rules improves quality". Explain:
- Which risk does the rule detect?
- Where does that risk occur?
- Who receives the feedback?
- Can they fix it within the current workflow?
- Does the gate block at the right moment?
- Where do costs arise?

Without a clear mechanism, changes may merely multiply alerts.

### 8.2. Select primary metrics and guardrails

Primary metrics measure the outcome to improve. Guardrails protect against degrading other aspects.

Example:
- Primary metric: percentage of critical findings resolved pre-merge.
- Guardrail: P95 feedback latency stays within target.
- Guardrail: scan completion and scope completeness do not drop.
- Guardrail: developer triage effort does not spike excessively.

An improvement cannot be deemed successful if it hits the primary metric by breaking guardrails.

## 9. Prioritizing improvements by impact and cost

Not every problem needs immediate action. Prioritize based on:
- Risk or damage if left unresolved.
- Occurrence frequency.
- Number of affected teams/repositories.
- Feasibility of resolution.
- Implementation cost.
- Maintenance cost.
- Strength of evidence.
- Urgency from deadlines or compliance.

### 9.1. Prioritization matrix

| Expected impact | Low cost | High cost |
|---|---|---|
| High | Prioritize early pilots | Build business case and phase rollout |
| Low | Execute when convenient if debt-free | Defer or skip |

This is a screening matrix, not a replacement for security or compliance assessments. Mandatory requirements may proceed regardless of high cost.

### 9.2. Estimating effort and uncertainty

Estimates should include:
- Initial implementation effort.
- Recurring operational effort.
- Developer support effort.
- Migration effort.
- Infrastructure/license costs.
- Estimate uncertainty level.

Use low/medium/high ranges when data is sparse. Never present rough estimates as exact numbers.

## 10. Calculating full-lifecycle maintenance costs

A process change can be cheap to implement yet expensive to maintain.

### 10.1. Initial costs

- Integrating scanners into CI.
- Standardizing builds/tests.
- Creating quality profiles and gates.
- Establishing baselines.
- Writing documentation.
- Training developers.
- Building dashboards and alerts.
- Migrating from older tools or workflows.

### 10.2. Recurring costs

- Compute, runners, and storage.
- Licenses/subscriptions.
- Upgrading analyzers/plugins.
- Tuning rules and thresholds.
- Reviewing false positives.
- Managing exceptions.
- Supporting broken pipelines.
- Fixing findings.
- Policy reviews and audits.
- Maintaining integrations.

### 10.3. Indirect costs

- Developers waiting on CI.
- Reviewers reading noisy alerts.
- PRs blocked by misconfiguration.
- Teams learning multiple divergent policies.
- Delayed releases.
- Switching effort when vendors or analyzers change.
- Risk of losing trust in quality gates.

Indirect costs rarely show up on invoices, yet heavily impact productivity and adoption.

### 10.4. Simple TCO model

\[
TCO_{period} =
C_{license} + C_{compute} + C_{people} +
C_{integration} + C_{support} + C_{disruption}
\]

Where:
- \(C_{license}\): licenses or subscriptions.
- \(C_{compute}\): runners, storage, network, and services.
- \(C_{people}\): developer, platform, quality, and security time.
- \(C_{integration}\): building and maintaining connections.
- \(C_{support}\): upgrades, tuning, audits, and support.
- \(C_{disruption}\): waiting costs, pipeline failures, and workflow interruptions.

Calculate over a fixed period such as quarterly or annually. State assumptions clearly and avoid double-counting effort across categories.

## 11. Measuring quality gate operational cost

Quality gates enforce standards yet create costs if slow, overly sensitive, or unstable.

Track:
- Blocked PR counts.
- Gate failure rate from genuine findings.
- Gate failure rate from false positives.
- Gate failure rate from tool/infrastructure errors.
- Time from fail to pass.
- Rerun counts.
- Bypass counts.
- Created exception counts.
- P95 feedback latency.

### 11.1. Classifying gate failure causes

| Cause | Handling approach |
|---|---|
| Genuine quality violation | Fix code, test, and verify |
| False positive | Verify and adjust rule/exception |
| Missing or stale report | Fix pipeline/provenance |
| Analyzer error | Fix infrastructure or integration |
| Unsuitable threshold | Review policy based on baseline |
| Incorrect scope | Fix inventory/exclusions |
| Unexpected policy change | Check revisions and rollout |

Do not relax gates simply because failure rates are high. First determine whether gates fail due to quality, data, or infrastructure.

### 11.2. Cost of waiting

A PR waiting 20 minutes does not necessarily waste 20 minutes of active labor, yet can force context switching and lengthen cycle time. Use surveys or time studies to estimate impact instead of mechanically multiplying wait minutes by salaries.

## 12. Evaluating the value of a rule

Each rule must be weighed by detection benefit versus generated cost.

### 12.1. Rule value

Consider:
- Severity of issues detected by the rule.
- Frequency of the issue in the codebase.
- Early detection capability.
- Finding precision.
- Remediation rate of findings.
- Availability of auto-fixes or guidance.
- Language/framework applicability.
- Execution and maintenance cost.

### 12.2. Rule cost

May include:
- Scan duration.
- Triage duration.
- False positive review.
- Tuning and suppressions.
- Documentation and training.
- Impact on PR gates.
- Compatibility across analyzer upgrades.

### 12.3. Do not measure value by finding volume

A rule generating many findings is not inherently more useful than a rarely triggered rule. A critical security rule might catch only a few issues a year while delivering immense preventive value.

Conversely, a style rule generating thousands of minor findings without motivating developer action can create heavy noise.

## 13. Adjusting quality profiles under control

Quality profiles should reflect project risk and tech stack without fragmenting so far that every repository enforces an entirely different standard.

Approaches:
- Maintain a core profile for mandatory rules.
- Add language/framework-specific profiles.
- Use overlays for specialized requirements.
- Run advisory mode prior to enabling blocking.
- Version every change.
- Monitor false positives and rule usage.
- Review low-value or overly expensive rules.

### 13.1. When to add a rule

Add when:
- A real problem or risk needs control.
- The analyzer handles codebase constructs well.
- Findings are explainable.
- An owner is accountable for handling.
- Scan/triage costs are acceptable.
- Effectiveness can be measured.

### 13.2. When to adjust or remove a rule

Consider when:
- The rule is no longer supported.
- False positives are high and unresolvable.
- The rule duplicates another check.
- The rule is irrelevant to the current stack.
- Operating costs exceed value.
- The rule incentivizes workarounds that harm code readability.

When removing a rule, document the reason, scope, revision, and residual risk. Do not erase history.

## 14. Adjusting thresholds based on baseline and team capacity

Thresholds should rise or fall based on evidence, not a desire to turn dashboards green.

Example:
- New-code coverage sits at 62% with stable test reports.
- The team determines critical modules can reach 70% initially.
- After several cycles, test quality and branch coverage improve.
- The team considers raising the threshold to 75% if test-writing costs and feedback latency remain acceptable.

Thresholds should not climb merely because time passed. Inspect test quality, risk profiles, and maintainability.

### 14.1. Thresholds may vary by risk class

Modules handling access control or financial math may need stricter test requirements than low-risk data transformation modules. If maintaining multiple thresholds, govern clearly:
- Why do they differ?
- Who approves them?
- Which scope do they apply to?
- When are they reviewed?
- Do they hinder portfolio comparisons?

Never use threshold differences to mask weak performance in a team.

## 15. Improving triage and developer feedback workflows

If findings are generated yet go unaddressed, the problem may lie in feedback delivery rather than rule count.

### 15.1. Optimizing notifications

A finding should provide:
- Location.
- Rule and rationale.
- Evidence.
- Impact.
- Fix guidance or review question.
- Severity and blocking/advisory status.
- Documentation link.

### 15.2. Grouping and prioritizing

Approaches:
- Group findings by rule/file.
- Surface blockers ahead of advisories.
- Separate new findings from old debt.
- Avoid duplicate comments between analyzers and CI.
- Put summary metrics in the PR overview.
- Keep detailed reports in artifacts/dashboards.

### 15.3. Measuring feedback effectiveness

Track:
- Finding open/view rates if supported by the platform.
- Finding disposition rates.
- Triage time.
- False positive rates.
- Rate of findings fixed in the same PR.
- Developer surveys or qualitative feedback.

Never use comment counts or closed finding counts to evaluate individuals.

## 16. Optimizing pipelines while preserving reliability

Reducing CI time is a sensible goal provided required checks are preserved.

Recommended:
- Run independent tasks in parallel.
- Cache dependencies properly.
- Use incremental analysis when semantics are guaranteed.
- Separate fast checks from deep checks.
- Upload only necessary artifacts.
- Eliminate duplicate jobs.
- Optimize test setup.
- Match runners to workloads.
- Analyze P95 to locate bottlenecks.

Avoid:
- Skipping mandatory security scans to speed up pipelines.
- Reusing stale reports to avoid rerunning.
- Letting analyzer errors pass silently.
- Narrowing scope without documentation.
- Lowering thresholds without evidence.

### 16.1. Measuring before and after optimization

Record:
- Queue time.
- Build/test duration.
- Analyzer duration.
- Upload/download time.
- Total feedback latency.
- Cache hit rate alongside correctness.
- Scan completion and scope completeness.

An optimization succeeds only when duration drops while reports remain fresh, fully scoped, and matched to the exact commit.

## 17. Experimenting with small changes

Before broad deployment, pilot on a group of repositories or a fixed time window.

### 17.1. Designing the experiment

- Select a single problem.
- Define primary metrics.
- Define guardrails.
- Pick pilot teams or repositories.
- Keep measurement consistent.
- Set the observation period.
- Log concurrent changes.
- Establish stop conditions.

### 17.2. Comparing before/after

Comparisons must check:
- Is PR workload comparable?
- Did developer headcount change?
- Were there major releases or incidents?
- Did analyzers/profiles change?
- Is scope identical?
- Are there seasonal effects or holidays?

If a suitable control group exists, compare trends between the pilot group and unchanged groups. However, never delay mandatory security controls just to preserve a control group.

### 17.3. When results are unclear

If metrics fluctuate or samples are small:
- Extend the measurement window.
- Add more representative repositories/PRs.
- Break down by module or finding type.
- Gather additional qualitative feedback.
- Do not conclude effectiveness from a handful of cases.

## 18. Example: reducing false positives without losing detection

A team receives many findings from a null-handling rule. Developers spend substantial time triaging; a sizable share are false positives caused by internal framework annotations.

Hypothesis:
> Adding internal model/annotation definitions to analyzer configuration and creating exceptions only for verified cases will reduce false positives while still catching real null bugs.

Primary metrics:
- False-positive rate on review samples.
- Triage time.
- Actionable finding rate.

Guardrails:
- No drop in known null bugs caught in the regression corpus.
- Scope completeness remains unchanged.
- Scan duration stays within limits.

Experiment:
1. Sample findings pre-change.
2. Confirm true/false positives with reviewers.
3. Update configuration in a test environment.
4. Run against the same commit and regression corpus.
5. Compare findings and duration.
6. Roll out to selected repositories.
7. Monitor across subsequent PR cycles.

If false positives drop while the regression corpus misses known bugs, the change failed guardrails and needs adjustment.

## 19. Example: raising coverage with excessive maintenance cost

A team sets a high new-code coverage gate right at launch. PRs frequently block because branches depending on external systems are hard to test. Developers write heavily mocked tests solely to bump coverage numbers, with weak assertions.

Data shows:
- Coverage rises.
- PR feedback time rises.
- Flaky test counts rise.
- Developers spend significant time fixing test setups.
- Some defects still escape because tests do not verify business outcomes.

Adjustment:
- Categorize tests into unit, integration, and contract tests.
- Keep coverage gates for pure logic testable reliably.
- Require tests for high-risk branches.
- Review assertions and test quality.
- Run integration tests at appropriate stages.
- Maintain guardrails for feedback latency and flakiness rate.

The lesson is that coverage must sit in the context of testability and maintenance cost. High thresholds generating weak tests are not sustainable improvement.

## 20. Example: duplication drops while maintenance cost rises

A team refactors several similar snippets into a shared utility. The duplication metric drops, yet afterward:
- The utility accumulates many flags.
- Multiple modules depend on the same package.
- Small changes require releasing a library.
- Teams must synchronize versions.
- Regressions in one caller break multiple domains.

Duplication metrics improved while change costs rose. The team needs to revisit abstraction boundaries, potentially splitting policies by domain and keeping only genuinely shared primitives.

Do not cling to a bad abstraction just because refactoring effort was already spent. Use change history, coupling, and release overhead to decide.

## 21. Weighing benefits against costs

A simple estimate can guide discussion:

\[
NetBenefit = AvoidedCost + RiskReductionValue - TCO
\]

Where:
- AvoidedCost: time or costs saved through early detection, less rework, and fewer incidents.
- RiskReductionValue: risk reduction value, estimated qualitatively or quantitatively per organizational models.
- TCO: total cost of implementation and maintenance.

Not every benefit converts cleanly into dollars. For security or compliance risks, decisions may rest on acceptable risk levels rather than pure ROI.

### 21.1. Effort savings example

Suppose:
- Pre-improvement, the team spent 18 hours monthly triaging noisy findings.
- Post-improvement, effort drops to 8 hours.
- The team saves 10 hours per month.
- Periodic rule tuning and reviews add 3 hours per month.

Net effort saved is 7 hours per month, excluding upfront setup costs and risk reduction value. This is an operational estimate, not a full ROI calculation.

### 21.2. Do not overlook switching costs

If an improvement requires migrating analyzers or rewriting CI templates, account for:
- Pilot effort.
- Rollout effort.
- Parallel run duration.
- Training.
- Finding/baseline mapping.
- Transition risks.
- Exit cost if the solution proves unsuitable.

## 22. Deciding to continue, adjust, or stop

After piloting, three primary paths exist.

### 22.1. Continue and standardize

When:
- Primary outcome improves.
- Guardrails remain unviolated.
- Maintenance costs are acceptable.
- Results repeat across multiple cycles or repositories.
- Owners and operational workflows exist.

Standardize configuration, documentation, dashboards, and ownership, then roll out in phases.

### 22.2. Adjust and retry

When:
- Improvement occurs yet misses target.
- Primary metric improves while guardrails degrade.
- Some modules benefit while others do not.
- False positives or support costs remain high.
- Evidence remains inconclusive.

Narrow scope, revise hypotheses, or adjust rollout mechanics.

### 22.3. Stop or remove

When:
- No meaningful outcome occurs.
- Maintenance cost exceeds benefit.
- Rules lack sufficient accuracy.
- Tools fail to support needed stacks.
- Workflows cause unacceptable disruption.
- A simpler solution achieves the same goal.

Stopping a measure does not mean abandoning the quality goal. Replace it with a less costly approach.

## 23. Standardizing decisions and preserving history

Every significant improvement should have a decision record:
- Problem and evidence.
- Baseline.
- Hypothesis.
- Pilot scope.
- Config/pipeline changes.
- Primary metrics and guardrails.
- Before/after results.
- Incurred costs.
- Data limitations.
- Decision and accountable owner.
- Next review date.

Rule/profile/gate configurations need dedicated revisions. Each analysis must store the revision used to avoid confusion when metrics shift.

### 23.1. Also record unsuccessful results

Failed experiments still hold value if documented:
- What did not work?
- Which guardrails were violated?
- Which hypothesis proved wrong?
- Which costs were underestimated?
- Which conditions must change before retrying?

Never delete history or publish only successful experiments. That leads teams to repeat mistakes and underestimate true costs.

## 24. Continuous review schedule and ownership

Inspection processes require periodic review as codebases, toolchains, and teams evolve.

Responsibilities can be assigned:
- Developer team: finding triage and quality feedback.
- Repository maintainer: build/test scope and workflows.
- Quality owner: rules/profiles/gates and baselines.
- Platform team: reliability, performance, and integrations.
- Security owner: security rules and risk exceptions.
- Engineering lead: investment priorities and trade-off decisions.

Review cadences can be quarterly or event-driven—such as analyzer upgrades, build tool changes, new modules, or release policy updates. Frequency should match volatility and risk.

### 24.1. Questions during periodic reviews

- Which rules deliver clear value?
- Which rules create noise?
- Were any severe new findings ignored?
- Is scope complete and fresh?
- Do gates block for the right reasons?
- Is feedback latency appropriate?
- Which exceptions are overdue?
- Are support and tuning costs rising or falling?
- Do toolchain or analyzer updates need rehearsal?
- Can pipelines be simplified while preserving guardrails?

## 25. Common pitfalls in metric-driven improvement

| Pitfall | Consequence | Improvement |
|---|---|---|
| Optimizing for low finding counts | Rules get disabled or scope narrows | Monitor detection coverage and scope health |
| Picking metrics unattached to decisions | Dashboards full of numbers without action | Every metric needs an owner and question |
| Lacking a baseline | Cannot tell if changes worked | Measure upfront and preserve consistent definitions |
| Changing multiple factors together | Root cause of outcomes unknown | Pilot small changes and log confounders |
| Treating coverage as the sole measure | Tests run with weak assertions | Combine test quality and risk coverage |
| Forcing duplication down | Creates wrong abstractions and coupling | Review semantics and change vectors |
| Gating every warning | Noisy pipelines, developers lose trust | Separate blockers from advisories |
| Relaxing gates because PRs block | Masks real problems | Classify failure causes |
| Measuring only average CI duration | Hides slow outliers | Track P50/P95 and stage breakdowns |
| Ignoring support costs | TCO underestimated | Account for recurring effort and hidden costs |
| Concluding from small samples | Faulty decisions | Increase duration or observation counts |
| Failing to monitor guardrails | Improves one metric while harming others | Define guardrails before experimenting |
| Omitting decision records | Repeats experiments and loses context | Record evidence, costs, and decisions |

## 26. Checklist for adjusting processes by evidence and maintenance cost

- [ ] Problem described with concrete data and scope.
- [ ] Output distinguished from outcome.
- [ ] Baselines collected for code quality and inspection health.
- [ ] Metric definitions and scope documented clearly.
- [ ] Primary metrics and guardrails defined.
- [ ] Hypothesis and explanatory mechanism stated.
- [ ] Changes bounded within pilot scope.
- [ ] Concurrent factors documented.
- [ ] Observation period fits outcome lag.
- [ ] Initial and recurring costs calculated.
- [ ] Developer, reviewer, and platform costs considered.
- [ ] Gate failures classified by root cause.
- [ ] Rules/profiles/gates have revisions and approvals.
- [ ] Reports are fresh, match exact commits, and cover full scope.
- [ ] Results compared under consistent metric definitions.
- [ ] False positives and missed findings examined.
- [ ] Decision records cover continue, adjust, or stop.
- [ ] Failed experiment results also preserved.
- [ ] Owners and periodic review schedules assigned.
- [ ] Rollbacks or fallback options defined.

Adjusting continuous inspection based on evidence requires understanding the problem before picking solutions, measuring baselines, formulating testable hypotheses, and weighing both outcomes and maintenance costs. Coverage, duplication, complexity, findings, and quality gates make sense only when scope, rules/profiles, and report reliability stay consistent. A change worth keeping improves risk posture or workflow efficiency without incurring operational costs exceeding delivered value. With primary metrics, guardrails, small experiments, TCO, decision records, and clear ownership, continuous inspection evolves to fit real needs rather than chasing dashboard numbers.
