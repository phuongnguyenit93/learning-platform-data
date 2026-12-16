# Condition Structure: Metric, Operator, Threshold, and Scope

A Quality Gate is a set of conditions used to evaluate whether quality analysis results meet the team's policy. A condition is meaningful when the reader understands four components: **which metric is measured, which comparison operator is used, what the threshold is, and which scope the measurement applies to**.

For example, the condition "coverage of new code must be at least 80%" contains all four components:

- **Metric:** coverage.
- **Operator:** less than is the failure condition.
- **Threshold:** 80%.
- **Scope:** new code in the pull request or branch being analyzed.

If scope is omitted, the 80% figure could be mistaken for overall project coverage. If the operator is unclear, someone configuring it might confuse "less than 80%" with "less than or equal to 80%". These details determine whether the gate accurately reflects the quality policy.

## 1. Quality Gate and Evaluation Conditions

A Quality Gate usually consists of multiple conditions. Each condition checks an aspect of the analysis results, such as coverage, duplication, number of new bugs, or severity of security findings.

A conceptual model for each condition is:

**Condition = (Metric, Operator, Threshold, Scope)**

Where:

- **Metric:** the quantity or attribute to evaluate.
- **Operator:** the rule comparing the actual value against the threshold.
- **Threshold:** the benchmark value or level chosen by the team.
- **Scope:** the set of code, branch, or time period over which the metric is calculated.

For example, a Quality Gate might consist of three conditions:

| Metric | Illustrative failure condition | Scope |
|---|---|---|
| Coverage | Less than 80% | New code |
| Duplication | Greater than 3% | New code |
| Critical vulnerabilities | Greater than 0 findings | New code |

The 80% and 3% thresholds are just examples to illustrate the structure. The team needs to determine values appropriate for the language, project type, risk, and testing capability.

In the common model, a gate passes when all mandatory conditions pass. Even a single failing condition can transition the overall gate status to Failed. How missing-data states, exceptions, or warning conditions are handled depends on the tool and configured policy.

## 2. Metric: What Is Being Measured?

A metric is a quantity computed or aggregated by the tool from source code, test reports, and analysis results. Choosing the right metric is the first step in building a useful gate.

Common metric categories:

| Metric category | Examples | Question to answer |
|---|---|---|
| Testing | Coverage, branch coverage | Is new code tested at an appropriate level? |
| Duplication | Duplicated lines, duplication percentage | Is there too much repeated code in the measured scope? |
| Quality findings | Bug count, code smell count | Are there new findings of a type that must be controlled? |
| Security | Vulnerability count by severity | Are there new vulnerabilities exceeding allowed risk? |
| Maintainability | Maintainability rating, technical debt ratio | Is maintainability within the team's accepted limit? |
| Complexity | Cyclomatic complexity, cognitive complexity | Does code structure exceed a threshold needing review? |

### Pinning down the exact meaning of a metric

Metric names can look the same while calculation methods differ across tools. Before using one in a gate, check:

- Does the metric measure lines, statements, branches, or another unit?
- Over what total is a percentage calculated?
- Are findings counted by issue, file, line, or rule occurrence?
- Is the metric computed from source code, test reports, or analysis results?
- Are generated files, vendor code, or special directories excluded?

For example, line coverage and branch coverage cannot directly substitute for each other. 80% line coverage does not mean 80% of logic branches have been tested. Similarly, duplicated lines and duplication percentage are two different forms of metrics; an absolute count cannot be compared against a percentage.

### Numeric metrics and categorical metrics

Metrics can be continuous numbers, counts, or categorical values:

- **Continuous numbers:** 82.5% coverage, 2.4% duplication, technical debt ratio.
- **Counts:** number of new bugs, number of Critical vulnerabilities, number of code smells.
- **Categorical values:** ratings A, B, C, or equivalent statuses defined by the tool.

Operators and thresholds must match the metric type. You should not compare a categorical rating as if it were a percentage. Check the ranking order defined by the tool—for instance, whether A is better than B or vice versa in that specific system.

## 3. Operator: Determining Pass or Fail

The operator defines how the metric value is compared with the threshold. Common operators:

| Operator | Meaning | Example failure condition |
|---|---|---|
| Less than | Value is below threshold | Coverage is less than 80% |
| Less than or equal to | Value does not exceed threshold on the low side | Coverage is less than or equal to 80% |
| Greater than | Value is above threshold | Duplication is greater than 3% |
| Greater than or equal to | Value meets or exceeds threshold on the high side | New bug count is greater than or equal to 1 |
| Equal to | Value matches | Configuration error count equals 0 or a specific status |
| Not equal to | Value does not match | Status differs from expected value |
| Rank comparison | Better than, worse than, or equal to a level | Maintainability rating is worse than B |

Some tool interfaces display conditions in the form "metric is less than threshold". In that case, the displayed condition usually describes the situation that makes the gate fail. Read the tool's documentation or help text to know whether the operator represents a pass condition or a violation condition.

### Choosing the right comparison direction

Not all metrics share the same good/bad direction:

- Coverage is usually better when higher, so the gate can fail when coverage is below the threshold.
- Duplication usually needs to be kept low, so the gate can fail when the percentage exceeds the threshold.
- New bugs or vulnerabilities usually need to be 0 at blocking severity, so the gate fails when the count is greater than 0.
- Ratings may use letter or numeric ranks; understand the ordering before configuring the condition.

Examples:

| Metric | Target threshold | Condition that fails the gate |
|---|---:|---|
| Coverage | At least 80% | Less than 80% |
| Duplication | At most 3% | Greater than 3% |
| New Critical vulnerabilities | Equal to 0 | Greater than 0 |
| New blocking bugs | Equal to 0 | Greater than 0 |

### Paying attention to equality at the boundary

If the policy requires "at least 80%", a value of exactly 80% must pass. Therefore, the appropriate failure condition is less than 80%, not less than or equal to 80%.

If the policy requires "at most 3%", a value of exactly 3% must pass. The appropriate failure condition is greater than 3%, not greater than or equal to 3%.

Boundary cases should be tested when configuring a gate, especially when the tool rounds displayed values. The internal value may have many decimal places even if the UI displays only one or two.

## 4. Threshold: Setting the Acceptable Level

A threshold is the benchmark value to which a metric is compared. A useful threshold must tie to a quality goal and be explainable.

Teams should consider:

- **Business risk:** Components handling payments or access control may need stricter criteria than low-impact internal utilities.
- **Technology characteristics:** Languages, frameworks, and tool reporting capabilities affect how measurements are taken.
- **Current codebase state:** Legacy systems may carry substantial technical debt; set targets for new code and a separate plan for legacy code.
- **Testing capability:** Coverage thresholds must go hand in hand with the ability to write tests with useful assertions.
- **Feedback cost:** A gate with too many conditions or unrealistic thresholds can slow down the pipeline and trigger constant exceptions.
- **Historical evidence:** Data from past analyses and incidents helps the team calibrate thresholds.

Do not pick a threshold simply because it is a popular number on the Internet. A project with 75% coverage whose tests cover the risky flows may be more reliable than a project with 95% coverage that lacks important assertions.

### Absolute thresholds vs. change-based thresholds

There are two common perspectives:

- **Absolute thresholds:** Evaluate the metric across the entire project or branch. For example, overall coverage must reach a certain level.
- **New-code thresholds:** Evaluate code added or modified within a defined time window/baseline. For example, new code coverage must be at least 80%.

For long-lived projects, a gate on new code usually prevents quality from degrading further while the team addresses legacy technical debt according to plan. However, project-wide metrics still need to be tracked to understand current status and trends.

### Calibrating thresholds over time

Thresholds do not have to remain fixed forever. A team can:

1. Collect baseline figures and analyze current metric distributions.
2. Choose an initial threshold that is achievable and aligned with risk.
3. Apply it to new code first to observe the impact.
4. Track gate failure counts, finding types, and resolution times.
5. Adjust when there is evidence that a threshold is too loose, too strict, or the metric does not accurately reflect the goal.

Each threshold change needs a rationale, an approver, and an effective time so results across analysis runs remain explainable.

## 5. Scope: Which Part Is the Metric Calculated On?

Scope defines the set of code or target to which the metric applies. This is the component most easily overlooked when configuring a gate.

Common scopes:

| Scope | Content | Use case |
|---|---|---|
| Overall code | All code belonging to the analyzed project or branch | Monitor overall health and technical debt |
| New code | Code added or changed relative to the baseline | Prevent new changes from degrading quality |
| Pull request | Changes within a pull request or merge request | Direct feedback for the change author |
| Branch | Code of a specific branch | Compare development, release, or main branches |
| Project/module | A sub-project or module in a large system | Apply criteria by risk level or component responsibility |

Naming and support for each scope depend on the tool. Some platforms can evaluate directly on a pull request; others use a reference branch or time period to define new code.

### Defining "new code" and the baseline

New code is not always simply the lines added in a diff. A tool may determine new code based on:

- Comparison against a reference branch.
- Time period since a previous release or baseline milestone.
- Scope of changes identified from SCM.
- Project- or branch-specific configuration.

If the baseline changes, the same commit can be evaluated over a different scope. The team needs to define how the baseline is selected, who has permission to change it, and when it is updated. When comparing trends, ensure runs use the same scope definition or record any changes.

### The metric scope must match the goal

For example, suppose the team wants to ensure new code is adequately tested. If coverage is configured on overall code, a system with low historical coverage can cause the gate to fail even when the pull request has good tests. Conversely, if the goal is to keep overall quality from dropping below a minimum level, measuring only new code will not reflect the overall state.

The question before choosing a scope is: **does the team want to control the risk of the current change or the health of the entire system?** Both can be tracked, but conditions and purposes should be kept clearly separated.

## 6. Combining the Four Components into a Complete Condition

Each condition should be described thoroughly enough that the person configuring it, the reviewer, and the person resolving failures share the same understanding.

Example:

| Component | Coverage condition example |
|---|---|
| Metric | New code coverage |
| Operator | Less than |
| Threshold | 80% |
| Scope | New code of the pull request compared to the reference branch |
| Meaning | The gate fails if new code coverage is lower than 80% |

Another example with duplication:

| Component | Duplication condition example |
|---|---|
| Metric | Duplicated lines percentage |
| Operator | Greater than |
| Threshold | 3% |
| Scope | New code |
| Meaning | The gate fails if the percentage of duplicated lines in new code exceeds 3% |

Example with security findings:

| Component | Vulnerability condition example |
|---|---|
| Metric | New Critical vulnerabilities |
| Operator | Greater than |
| Threshold | 0 |
| Scope | New code of the branch being analyzed |
| Meaning | The gate fails if there is at least one new Critical vulnerability |

These three examples show that metric and threshold alone are not enough; operator and scope must be specified to avoid mis-evaluation.

### Condition description template

Before entering values into a tool, the team can write the condition using a natural-language template:

> For **[scope]**, if **[metric] [operator] [threshold]**, the Quality Gate will **[pass/fail per policy]**.

Example:

> For new code in a pull request, if coverage is less than 80%, the Quality Gate fails.

This template helps review policy before technical configuration. When the tool has its own UI, the person configuring it maps the four components to the corresponding fields.

## 7. How a Quality Gate Evaluates Multiple Conditions

Suppose a gate has three conditions:

1. New code coverage must be at least 80%.
2. New code duplication must not exceed 3%.
3. No new Critical vulnerabilities.

A hypothetical analysis result:

| Condition | Actual value | Failure condition | Result |
|---|---:|---|---|
| New code coverage | 84% | Less than 80% | Passed |
| New code duplication | 2.1% | Greater than 3% | Passed |
| New Critical vulnerabilities | 1 | Greater than 0 | Failed |

Even though the first two conditions pass, the overall gate still fails because the security condition is not met. This result tells the team exactly what needs to be fixed rather than just giving a red pipeline status.

### Conceptual evaluation model

The evaluation workflow can be described as follows:

1. For each condition, retrieve the metric value in the right scope.
2. Check whether the value is available and the measurement has completed.
3. Compare the value using the operator and threshold.
4. Record Passed or Failed status for the condition.
5. Aggregate mandatory conditions to determine the Quality Gate status.

This is a model explaining the logic, not the syntax of a specific product. Tools may evaluate asynchronously, compute metrics server-side, or have their own rules for missing data and exception conditions.

## 8. Missing Data, Not Applicable, and Boundary Values

A condition may not be evaluated due to a missing report or because the metric does not apply to the current scope. Missing data should not automatically be treated as 0.

Examples:

- No coverage report may mean the test step did not generate data, the report path is wrong, or the scanner could not read the file.
- A pull request with zero lines of code may have coverage measured in a tool-specific way or return a not-applicable status.
- A module that does not support a metric may have no corresponding value.
- An incomplete analysis may not yet have a final Quality Gate result.

The team needs to define policies for these cases:

| Situation | Handling to consider |
|---|---|
| Metric has no data due to misconfiguration | Report a pipeline error or status requiring investigation; do not treat as passed by default |
| Metric does not apply to the scope | Use not-applicable status if the tool supports it and policy permits |
| Analysis in progress | Wait for the final result before making a decision |
| Missing input report | Check the test job, path, and report format |
| Value lies exactly on threshold | Apply the chosen operator precisely, including the tool's rounding rules |

Do not configure conditions to "work around" missing data by raising thresholds or adding broad exclusions. Investigate the cause, because a metric with no data may indicate the pipeline failed to execute a mandatory step properly.

## 9. Common Quality Gate Configuration Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Choosing the wrong metric | Gate controls something the team does not actually care about | Read the metric definition and sample tool output |
| Reversing the operator | Passing conditions are marked failed or vice versa | Write the failure condition clearly in plain language and test boundary values |
| Setting ungrounded thresholds | Gate is too easy or too hard to pass | Base thresholds on baseline, risk, and historical data |
| Choosing the wrong scope | Evaluates whole project when intending to control new code or vice versa | Clearly specify new code, overall, branch, or pull request |
| Not managing the baseline | Results change across runs even when code is unchanged | Manage the reference branch and baseline timestamp |
| Treating missing data as 0 | Pipeline may report pass without any measurement | Define a missing-data policy and validate input reports |
| Adding too many conditions | Hard to understand, hard to maintain, and creates many exceptions | Keep only conditions tied to clear goals and risks |
| Not testing configuration changes | Gate may behave unexpectedly | Review, record history, and test configuration before applying |

## 10. Goal-Driven Quality Gate Design

A good gate should be easy to understand, verifiable, and focused on important conditions. You can start with these steps:

1. **Define the goal:** For example, protect new code from critical bugs, security vulnerabilities, and lack of testing on critical flows.
2. **Choose metrics:** Pick metrics that directly reflect the goal and have reliable data.
3. **Choose operators:** Determine the good/bad direction and boundary behavior.
4. **Set thresholds:** Use baseline, risk, and historical data to select reasonable levels.
5. **Choose scope:** Specify measurement on new code, overall project, branch, or pull request.
6. **Define missing-data behavior:** Specify when to fail, mark not applicable, or investigate.
7. **Test the gate:** Run on representative results: below threshold, at threshold, above threshold, and missing data.
8. **Govern changes:** Record rationale, approver, effective date, and expected impact.

### Example starter policy

| Goal | Metric | Failure condition | Scope |
|---|---|---|---|
| No added critical vulnerabilities | Critical vulnerabilities | Greater than 0 | New code |
| Test new code at an appropriate level | Coverage | Less than 80% | New code |
| Limit new duplicated code | Duplication percentage | Greater than 3% | New code |
| No added critical bugs | New blocker/critical bugs | Greater than 0 | New code |

This is only an illustrative set to start discussion. Thresholds need to be adjusted to the project's specifics. A service handling sensitive data may require stricter security conditions; a project with auto-generated code needs clear exclusions.

## 11. Checklist for Reviewing a Quality Gate Condition

- [ ] The chosen metric has a clear definition and fits the goal.
- [ ] The metric's data type and unit are confirmed.
- [ ] The operator reflects the right good/bad direction.
- [ ] Behavior when the value equals the threshold has been checked.
- [ ] The threshold is grounded in risk, baseline, or historical data.
- [ ] Scope is clearly specified: new code, overall code, branch, pull request, or module.
- [ ] Baseline and reference branch are managed consistently.
- [ ] Missing data and not-applicable statuses have a specific policy.
- [ ] The gate provides messages explaining failing conditions.
- [ ] Configuration changes are reviewed and have history.
- [ ] Cases below threshold, at threshold, above threshold, and with missing data have been tested.

## Conclusion

A Quality Gate condition is composed of metric, operator, threshold, and scope. The metric defines what to measure; the operator defines how to compare; the threshold expresses the acceptable level; the scope tells which portion of code the measurement applies to. Missing any single component can cause the gate to mis-evaluate or produce hard-to-explain results.

When you choose the right metrics, set the proper operator direction, establish evidence-based thresholds, and manage scope/baseline consistently, a Quality Gate becomes a quality control policy that is understandable, verifiable, and maintainable. The team can use the gate to protect new code, prioritize risk, and make evidence-based merge decisions.
