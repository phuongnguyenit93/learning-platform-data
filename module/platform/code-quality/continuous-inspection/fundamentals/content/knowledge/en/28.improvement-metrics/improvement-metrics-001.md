# Selecting Improvement Goals Tied to Team Problems

Continuous code quality inspection generates many metrics: coverage, duplication, complexity, finding count, Quality Gate pass rate, pipeline duration, and alert handling time. However, a dashboard full of metrics does not automatically tell a team what to improve first. If a team chooses a goal solely because a metric is low or because a tool already provides a chart, they may optimize a number without solving the actual difficulties in their development process.

Improvement goals must start from **the problem the team is facing**, and only then select the desired outcome and metrics for verification. For example, if developers frequently ignore findings because alerts are irrelevant, an appropriate goal is to increase the proportion of useful alerts and reduce triage time; setting a goal only to increase the number of closed findings might lead the team to close alerts hastily. If PRs frequently wait too long for CI, the team needs to determine how much time is spent in the runner queue, tests, scanner, or server processing before setting a goal to shorten the pipeline.

This lesson explains how to select improvement goals based on evidence, align goals with outcomes the team cares about, choose appropriate metrics, and track changes in the Continuous Inspection process.

## 1. Start from the problem, not from the metric

A metric describes one aspect of a system. It does not necessarily explain the cause or indicate which action will improve the outcome.

For example:

- Low coverage may be caused by missing tests, an unimported report, an incorrect source scope, or too much auto-generated code included in the measurement scope.
- An increase in finding count may be caused by poor quality new code, but it may also be caused by a recently upgraded analyzer or a profile enabling additional rules.
- Frequent Quality Gate failures may be caused by genuine violations, an incorrect baseline, missing reports, or unsuitable gate conditions.
- A slow pipeline may be caused by slow tests, runner queues, dependency downloads, report uploads, or asynchronous server processing.
- A backlog of open findings may be caused by a lack of owners, confusing messages, unclear priorities, or a lack of team time to fix them.

Therefore, before choosing a goal, describe what is blocking the team or creating risk for the product. Metrics are only selected after knowing what needs to be observed.

### Examples of translating from metrics to problems

| Initial observation | Questions to investigate | Problem that may need solving |
|---|---|---|
| Coverage is 48% | Are tests missing on critical flows, or is the report wrong? | Changes in the payment flow lack reliable regression tests |
| There are 900 open findings | How many findings are new, real, and still relevant? | The team cannot distinguish risks that need handling from old/noisy alerts |
| Gate fails on 35% of PRs | Is the failure due to code, report, baseline, or integration? | PRs are blocked by unstable results with unclear causes |
| CI p90 is 22 minutes | Is the time spent in the queue, tests, or server? | Developers wait too long to receive actionable feedback |
| Duplication is increasing | Where are the duplicated blocks, and do they make changes hard to maintain? | Data processing rules are copied across multiple modules and easily diverge |

The problems in the last column still need to be verified with data, logs, reviews, or interviews with people doing the work directly. Do not treat the first hypothesis as a proven root cause.

## 2. Collect evidence about the team's problem

Good goals must be based on evidence from multiple sources. Not every problem is fully reflected on a quality dashboard.

### Quantitative evidence sources

- Pipeline/job duration, queue time, retries, and failure rate.
- Findings by rule, severity, module, branch, and age in backlog.
- True positive/false positive rates and triage time.
- Coverage, duplication, complexity, and measures on New Code.
- Quality Gate pass/fail rate and failure causes.
- PR lead time, review time, and wait time for required checks.
- Defects detected post-merge or post-release.
- Number of exceptions, suppressions, and reopened findings.

### Qualitative evidence sources

- Developer feedback on findings that are hard to understand or not actionable.
- Code owner reviews regarding risks and areas that are difficult to modify.
- Retrospectives on why PRs are delayed or tests are unstable.
- Interviews with people who directly handle incidents or defects.
- Observation of triage, review, and exception-handling workflows.
- Feedback from QA, security, operations, and internal users.

### Combining multiple sources

For example, the dashboard shows that finding triage time is increasing. Quantitative data indicates that findings per PR are rising; developer interviews reveal that many alerts do not clearly state the error condition; sample reviews confirm that some rules produce false alarms in the framework being used. Combining these three sources gives the team a basis to set a goal of improving alert quality and messaging, rather than simply asking developers to process them faster.

## 3. Write the problem specifically enough to be solvable

A good problem statement identifies who is affected, in what situation, what the consequences are, and what evidence exists.

Phrasing template:

> In [scope/process], [team or role] is experiencing [observed problem], leading to [impact]. Current evidence includes [metrics, data samples, or feedback]. The hypothesized cause to be verified is [hypothesis].

Example:

> In PRs for `order-service`, developers spend significant time verifying findings because many nullability alerts do not match the framework's contracts. The false positive rate in recent triage samples is high, and PR feedback time has increased. The hypothesis is that some rules are using a generic configuration that does not reflect the module's patterns.

This description includes scope, impact, evidence, and a hypothesis. It does not immediately assert that rules must be disabled; the team still needs to verify configuration, analyzer version, and concrete code examples.

### Avoid overly broad descriptions

Statements like "poor code quality", "slow CI", or "developers don't fix findings" are insufficient to choose actions. Break them down by module, finding type, pipeline type, waiting stage, or user group.

## 4. Distinguish between problem, cause, goal, and action

These four concepts are related but not interchangeable.

| Component | Question | Example |
|---|---|---|
| Problem | What is happening and what impact does it have? | PRs wait long for check results; developers do not know what can be fixed while waiting |
| Cause | Why is the problem happening? | The scanner waits in the server queue; some test suites run sequentially unnecessarily |
| Goal | What is the better state to achieve? | Reduce p90 feedback time while keeping all required checks |
| Action | What change will the team try? | Measure the queue separately, parallelize independent tests, and optimize polling |

Do not write goals as a list of activities like "install SonarQube", "add 10 rules", or "build a dashboard". Those are tasks or outputs. A goal must describe a meaningful change for the team or product.

## 5. Choose the outcome the team wants to improve

A goal should aim for an outcome rather than just an output (a produced artifact).

Examples:

- Output: add a coverage report to the pipeline.
- Outcome: developers recognize untested new logic and add tests before merging.
- Output: enable 20 additional static analysis rules.
- Outcome: detect high-impact bugs earlier without increasing false alarms beyond triage capacity.
- Output: create a Quality Gate dashboard.
- Outcome: reviewers understand why a PR failed and can make consistent decisions.
- Output: optimize scanner configuration.
- Outcome: shorten feedback time while still analyzing the right revision and not missing required reports.

An outcome may require multiple coordinated actions. For example, improving test quality may require test-writing guidelines, test fixture support, fixing flaky tests, and adjusting the pipeline. Simply adding a metric to a dashboard will not automatically create an outcome.

## 6. Turn the problem into a measurable goal

A useful goal must be specific about scope, outcome, timeframe, and verification method. You can use this structure:

> By [timeframe], improve [outcome] in [scope] from [baseline] up/down to [target], measured by [metric and method], while not degrading [guardrail].

Example:

> Within two months, reduce the p90 time from PR update to Quality Gate result for `order-service` from 18 minutes to under 12 minutes, measured on regular PRs, while keeping all required tests and the report ingestion success rate unchanged.

Another example:

> Within one quarter, increase the proportion of high-severity findings on New Code confirmed as actionable from 65% to at least 85% in the payment module group, while not increasing the rate of missed vulnerabilities according to an independent review process.

The numbers in these examples are illustrative only. Real goals must be based on the baseline, variability, risk, and team capacity.

### Goal quality check

- Directly connected to an observed problem.
- Desired outcome is clearly articulated.
- Scope and affected groups are defined.
- Has a sufficiently reliable baseline.
- Metric has a clear definition and data source.
- Target is achievable yet creates meaningful improvement.
- Has a deadline or review cadence.
- Has guardrails to prevent optimizing the metric by degrading other aspects of quality.

## 7. Choose metrics that fit the problem

Metrics should answer the question posed by the goal. More metrics is not necessarily better. A goal typically has one primary outcome metric, a few explanatory or leading metrics, and guardrails to protect quality.

### Outcome (lagging) metrics

Measure the final state the team wants to change, for example:

- Rate of defects escaping to production.
- Time from push to final gate result.
- Rate of new findings confirmed and resolved before merge.
- Rate of PRs blocked due to genuine quality issues.
- Percentage of modules meeting New Code coverage standards.

### Leading metrics

Measure activities or conditions likely to affect the outcome, for example:

- Percentage of PRs with tests for new logic branches.
- Percentage of findings triaged within the target time.
- Percentage of reports attached to the correct commit SHA.
- Flaky test rate.
- Percentage of modules with clear owners and baselines.
- Percentage of findings with specific remediation guidance.

Leading metrics help the team recognize early whether actions are moving in the right direction. However, improving a leading metric does not guarantee the outcome will improve; the relationship must be verified with data.

### Guardrail metrics

Guardrails help detect side effects:

- False positive rate does not increase.
- Required tests are not skipped.
- Report ingestion rate does not decrease.
- PR lead time does not exceed the level accepted by the team.
- Bypass/suppression rate does not increase abnormally.
- Post-release defect count does not increase.

For example, a goal to shorten CI needs guardrails on the number of required tests and report completeness. If the pipeline is faster only because tests are skipped or the Quality Gate is not awaited, the goal has been misoptimized.

## 8. Choose metrics for common Continuous Inspection problems

| Team problem | Possible goal | Primary metric | Guardrails to monitor |
|---|---|---|---|
| Confusing or false-alarm findings | Increase useful feedback for developers | Precision, actionability rate, triage time | False negatives, missed critical findings |
| PRs wait long for CI | Shorten end-to-end feedback | p50/p90 feedback time | Test coverage, report completeness, failure rate |
| New code lacks tests | Increase test evidence for changes | New Code coverage, test assertion review | Flaky tests, test duration, defect escape |
| Duplication rising in frequently edited modules | Reduce repeated logic with maintenance risk | Duplicated lines/blocks on New Code | Complexity, readability, abstraction overhead |
| Gate fails with unclear cause | Increase diagnosability and handling | Rate of gate failures with categorized causes | Report ingestion errors, false positives |
| Legacy finding backlog | Reduce risk in critical areas | Findings by risk/age and remediation rate | New findings, workload, regressions |
| Unstable scanner results | Increase analysis consistency | Rate of analyses tied to correct revision, ingestion success | Pipeline duration, scanner failures |

Do not take the metrics in the table as default goals. Choose based on actual problems and the measurement definitions of the tools in use.

## 9. Establish a baseline before setting a target

A baseline is the current level used for comparison. If the baseline is wrong or unrepresentative, the target may be too easy, too hard, or fail to reflect improvement.

### What should be recorded?

- Measurement period and data window.
- Project/module, branch, and PR/pipeline type.
- Commit/revision or New Code definition.
- Analyzer version, Quality Profile, and Quality Gate.
- Metric calculation method, unit, and data source.
- Sample size and cases excluded from measurement.
- Environmental factors affecting results such as runners, cache, and server load.

### Use distributions instead of a single number

For pipeline duration, median and p90 are usually more useful than a simple average because duration can have outliers. For findings, examine the distribution by rule, severity, module, and issue age. For coverage, examine both overall and New Code.

For example, an 18-minute p90 pipeline duration might be caused by a batch of large PRs or runner queues during peak hours. If the goal applies to all PRs, separate regular PRs from large PRs so targets are not set based on two different workload types.

### Baselines must be consistent

If the analyzer version or Quality Profile changes between the baseline and subsequent measurements, finding counts may increase even if the source code has not changed. If the New Code definition changes, coverage/duplication on New Code may no longer be directly comparable. Record configuration changes and establish a new justified baseline when needed.

## 10. Choose achievable and meaningful targets

A target should be ambitious enough to drive improvement without forcing the team to manipulate metrics or skip important work.

When setting a target, consider:

- Baseline level and natural variance.
- Technical capacity and available time of the team.
- Volume of PRs/modules covered.
- Level of dependency on other teams or platforms.
- Risk if the target is not met.
- Time needed for changes to take effect.
- Guardrails that must be maintained.

### Absolute targets and relative targets

- **Absolute target:** e.g., p90 feedback time under 12 minutes.
- **Relative target:** e.g., reduce p90 by at least 20% compared to baseline.

Absolute targets are easy to understand when the team has a clear SLA. Relative targets are useful when modules have different baselines. Both can be used, but you must define how to handle baseline shifts or workload size changes.

### Do not set targets just to turn metrics green

If coverage rises by adding tests without meaningful assertions, the metric looks good while test quality does not improve. If finding counts drop because rules are disabled, the dashboard looks clean while detection capability degrades. If pipelines get faster by skipping scans, the outcome is not improved. Always ask: "What behavior or risk actually changes when the metric meets the target?"

## 11. Prioritize problems to select goals first

Teams usually have more problems than capacity to improve simultaneously. Select a few high-impact, verifiable goals.

Prioritization criteria:

- **Impact:** effect on users, reliability, security, or development speed.
- **Frequency:** how often the problem occurs.
- **Scope:** how many modules, PRs, or people are affected.
- **Risk:** consequences if left unresolved.
- **Evidence strength:** how certain the evidence of the problem and cause is.
- **Effort:** work and dependencies required.
- **Control:** whether the team can directly influence the cause.
- **Time to value:** how long before changes can be observed.

### Impact and feasibility matrix

| | High feasibility | Low feasibility |
|---|---|---|
| High impact | Prioritize early experimentation | Plan, reduce dependencies, or break down |
| Low impact | Do when cost is low or combine with other work | Move to backlog, revisit when context changes |

The matrix is a discussion aid, not a replacement for risk assessment. A critical security issue may require immediate priority even if remediation is difficult.

### Prioritization example

Suppose a team has three problems:

1. Critical security finding in a data processing flow.
2. Slow CI p90 due to runner queue.
3. Slight increase in duplication in rarely modified configuration files.

The first problem may carry high impact/risk and must be handled according to security procedures. The second problem broadly affects developers and can be improved through capacity/scheduling. The third problem can be placed in the backlog if it does not yet cause practical difficulty. Do not choose goals solely based on which metric is easiest to measure.

## 12. Link goals to improvement hypotheses

After selecting the problem and outcome, write a hypothesis describing how the planned action is expected to produce change.

Template:

> If we make [specific change] for [scope], then [metric/outcome] will change in [direction/magnitude], because of [observed mechanism or cause]. We will verify this with [data], while monitoring [guardrail].

Example:

> If the team tunes a nullability rule configuration for verified framework patterns and improves finding messages, then the rate of actionable findings in the module will increase and triage time will decrease, because developers will no longer investigate many inapplicable alerts. The team will triage a sample of findings before/after and monitor the rate of critical issues detected through independent review.

Hypotheses help teams avoid acting on gut feelings. If results do not match expectations, the initial cause may be wrong or the change may not have sufficient impact.

## 13. Design small improvement experiments

Not every goal needs to be rolled out across all modules at once. If risk is low and scope can be bounded, run a small experiment to test the hypothesis.

Process:

1. Select a representative module, PR type, or group of developers.
2. Record the baseline and guardrail metrics.
3. Describe the specific change and experiment duration.
4. Keep other conditions stable if possible.
5. Collect metrics and qualitative feedback.
6. Compare against the baseline or a suitable control group.
7. Document confounding factors and limits of the conclusion.
8. Decide whether to expand, adjust, or stop the experiment.

If scanner version, Quality Profile, CI runners, and gate thresholds all change simultaneously, it is very hard to know which factor caused the result. Change separable groups of factors one at a time, or explicitly document them in the analysis.

### Do not infer causation from correlation alone

If pipeline duration drops after the team changes caching, that does not prove caching was the sole cause. PRs might have been smaller, runner load lower, or test suites smaller. Compare similar runs and monitor environmental factors.

## 14. Track goals with a concise scorecard

A good tracking table should clarify the goal, metrics, data source, owner, and review cadence.

Example:

| Component | Example |
|---|---|
| Problem | Developers spend too much time triaging unhelpful findings |
| Outcome | Increase the rate of actionable new findings |
| Primary metric | Actionability rate on sampled triaged findings |
| Baseline | 62% out of 60 evaluated findings |
| Target | At least 80% next quarter |
| Leading metric | Percentage of findings with messages stating conditions and verification steps |
| Guardrail | Critical false negatives do not increase; ignored finding count does not increase |
| Scope | Two Java modules with high PR volume |
| Owner | Quality owner together with code owners |
| Review cadence | Weekly during pilot, monthly after rollout |

Numbers are illustrative examples only. Record sample size, sampling method, and actionability criteria so readers do not interpret 80% as the absolute accuracy of the entire analyzer.

### Questions a dashboard should answer

- Is the problem improving or worsening?
- Which changes have been tested?
- Where do the primary metric and guardrails stand relative to targets?
- Is the data sufficient in sample size and tied to the right revision?
- Who is responsible for the next action?
- What decisions need to be made in this review cycle?

If a dashboard simply has many charts that do not lead to decisions, reduce the number of metrics and clarify the management questions that need answering.

## 15. Assign an owner and review cadence

A goal without an owner often becomes a tracked metric with no action. The owner is responsible for coordinating measurement, analysis, and proposing next steps; they do not necessarily execute every change themselves.

Roles may include:

- **Engineering lead:** confirms priority problems and desired outcomes.
- **Quality owner:** defines metrics, baselines, sampling methods, and reporting.
- **Developer/code owner:** verifies root causes and implements changes in modules.
- **CI/platform owner:** provides reliable pipeline data, scanners, and integrations.
- **Security/QA:** supports risk assessment, testing, and guardrails when needed.

The review cadence should match the pace of change. During an experiment, the team may review weekly to catch issues early; once the process stabilizes, review per sprint or monthly. For critical incidents, do not wait for the scheduled review.

## 16. Distinguish improvement goals from individual quotas

Code quality metrics generally reflect systems, processes, and working context. Do not use finding count, lines of code, coverage, or individual issue closure speed to rank developers.

For example, a developer maintaining a legacy module with many findings may have more issues detected than someone working only on a new module. Using closed finding counts as an individual KPI can incentivize picking easy work, hastily closing alerts, or avoiding high-risk areas.

Use metrics to:

- Find bottlenecks in the process.
- Evaluate the effectiveness of systemic changes.
- Identify where support or training is needed.
- Track trends at the team/module level.
- Verify improvement hypotheses.

When evaluating individual contributions, use context, decision quality, collaboration, and broader work results; do not infer them from a single technical metric.

## 17. Mistakes when selecting improvement goals

| Mistake | Consequence | Appropriate practice |
|---|---|---|
| Starting from a low metric | May optimize the wrong problem | Identify impact and root cause first |
| Choosing too many goals | Resources scattered, hard to tell what works | Select a few high-impact goals |
| Confusing output with outcome | Dashboards/tools built without behavior changing | State the desired outcome for the team/product |
| No baseline | Cannot tell how much improvement occurred | Measure current state with clear scope and method |
| Target too easy or too distant | Creates no change or causes metric gaming | Use data, capacity, and risk levels |
| Using only outcome metrics | Late detection when goals drift off track | Add leading metrics and guardrails |
| Using metrics unrelated to the problem | Actions do not affect the outcome | Choose metrics answering the right question |
| Changing multiple factors at once | Unknown which cause drove results | Run controlled experiments and log changes |
| Ignoring confounding factors | False conclusions about effectiveness | Segment runs/modules and examine context |
| Using metrics to rank individuals | Drives number-optimizing behavior | Use metrics at the system level and discuss with context |

## 18. Complete example: selecting a goal to improve CI feedback

Suppose a team notices developers often wait long after pushing a PR. Some members propose "reducing pipeline duration by 30%". Before accepting, the team needs to clarify the problem.

### Step 1: Verify the problem

The team collects data for several weeks and notices p90 from push to Quality Gate result exceeds the internal target. Stage-level analysis shows build/test are relatively stable; the increase is mainly in the runner queue and server processing during peak hours.

### Step 2: Write the outcome

The selected outcome is to reduce wait time for final PR feedback so developers can fix issues earlier.

### Step 3: Select metrics

- Primary metric: p90 end-to-end feedback time.
- Leading metrics: runner queue time, server queue time, upload time.
- Guardrails: required tests still run; reports attach to the right commit; ingestion success rate does not drop; Quality Gate is still awaited to final result.

### Step 4: Set baseline and target

The team measures p90 at 18 minutes on regular PRs, with sample size and scope clearly recorded. The experimental target is to reduce it below 12 minutes within one improvement cycle. This is an illustrative goal; the team must confirm runner/server capacity before committing.

### Step 5: Write the hypothesis

If schedules are adjusted to reduce runner peak load and concurrent full analyses are capped during peak hours, queue time will decrease without skipping tests or scans. The team will monitor queue duration, end-to-end time, and report completeness.

### Step 6: Experiment and review

The team tests on a representative set of pipelines, compares with the baseline, and checks run times and PR sizes. If queue time drops while server processing increases, workload may simply have shifted from runners to the server; concurrency or capacity must be tuned on both sides.

### Step 7: Decide

If both the outcome and guardrails are met, expand the configuration. If not, update the hypothesis and continue investigating. Do not declare success just because a single run was faster.

## 19. Checklist for selecting improvement goals

- [ ] The problem is described by concrete impact on developers, reviewers, the product, or operations.
- [ ] Quantitative and qualitative evidence supports it.
- [ ] Scope of modules, branches, PR types, or processes is defined.
- [ ] Symptoms, hypothesized causes, and verified causes are distinguished.
- [ ] The goal describes an outcome rather than just listing activities/outputs.
- [ ] The primary metric directly reflects the desired outcome.
- [ ] Leading metrics exist to track early progress.
- [ ] Guardrails exist to prevent optimizing metrics at the expense of other quality aspects.
- [ ] The baseline specifies timeframe, scope, method, and sample size.
- [ ] The target is feasible, meaningful, and has an evaluation milestone.
- [ ] Goals are prioritized by impact, risk, frequency, effort, and controllability.
- [ ] A hypothesis explains why the planned action is expected to produce results.
- [ ] An owner and review cadence are assigned.
- [ ] An experiment plan and approach for handling confounders exist.
- [ ] Metrics are not used in isolation to rank individuals.
- [ ] Follow-up decisions exist for when targets are met, missed, or data is insufficient.

## Conclusion

Selecting effective improvement goals begins by understanding the team's real problem and its impact, then defining the outcome, metrics, baseline, target, and actions. The primary metric shows whether the outcome changed; leading metrics track progress; guardrails protect quality and reliability. When goals have clear scope, owners, hypotheses, and measurement methods, teams can experiment with improvements in Continuous Inspection, learn from evidence, and focus resources on the problems that deliver the greatest value.
