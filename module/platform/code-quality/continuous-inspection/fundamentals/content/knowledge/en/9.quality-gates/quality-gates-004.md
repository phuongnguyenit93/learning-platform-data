# Distinguishing Advisory Warnings from Blocking Conditions

An analysis tool can find many issues in a pull request (PR), but not every issue needs to block merging. A slightly long function may be a reminder for the reviewer to examine the design. A critical vulnerability that could allow unauthorized access must be resolved before integration. If every warning blocks, the pipeline creates excessive friction and the team is tempted to bypass it. If everything is only shown as informational, important risks can slip into the main branch.

A quality gate turns quality policy into pass/fail conditions that can be checked automatically. For a gate to be useful, the team must distinguish finding, severity, confidence, advisory warning, and blocking condition. This lesson belongs to **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, guiding how to design feedback levels for commits, PRs, and CI based on risk, evidence, and actionability.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish finding, severity, confidence, advisory warning, and blocking condition.
- Explain the roles of quality profile, quality gate, CI status, and branch protection.
- Select blocking conditions based on impact, confidence, scope, and remediability.
- Incorporate coverage, duplication, complexity, and issues into a gate appropriately.
- Design gates focused on new code and keep baseline definitions consistent.
- Handle advisory warnings, gate failures, analysis errors, and controlled exceptions.
- Track gate effectiveness to reduce risk without generating excessive useless noise.

## 2. Distinguishing the Concepts

The following concepts are related but answer different questions:

| Concept | Question | Example |
|---|---|---|
| **Rule** | Which problem pattern should be detected? | Detect SQL queries concatenating untrusted data. |
| **Finding / issue** | What did the tool detect and where? | A location in `CustomerRepository` has a SQL injection risk. |
| **Severity** | If the finding is true, what is the technical severity? | Critical, high, medium, or low per the tool's scale. |
| **Confidence** | How certain is the tool that the rule condition actually holds? | The finding has high confidence or requires further verification. |
| **Advisory warning** | What should the developer/reviewer pay attention to? | A function with high complexity should be reviewed. |
| **Blocking condition** | Which condition causes the check to fail and prevents merging per policy? | A verified new critical vulnerability exists. |
| **Quality gate** | What set of pass/fail conditions is evaluated on the analysis results? | New code coverage meets threshold; no new issues in forbidden categories. |
| **CI status / branch protection** | Does the repository system use the check result to permit merging? | Required checks must pass before merge. |

A rule can generate a finding with high severity, yet if confidence is low the team may need review before deciding to block. Conversely, a condition like a required test failing can block merge even though it is not a static analysis finding. The quality gate is the evaluation policy; CI and branch protection are the mechanisms enforcing that policy in the integration workflow.

## 3. What Is an Advisory Warning?

An advisory warning is feedback for the author or reviewer to consider. It does not fail CI on its own and does not prevent merging under the current configuration. Warnings still have value: they can help spot trends, improve maintainability, or prompt the team to examine a design decision.

Advisory is typically appropriate when:

- The issue depends heavily on context and needs human judgment.
- The impact is low or evidence is not yet sufficient to conclude.
- The rule is new and not yet adequately validated on the repository.
- The violation is legacy technical debt that the team is addressing on a schedule.
- The metric is directional, such as a slight complexity increase or duplication in a small snippet.
- The team wants to observe before promoting the condition into the quality gate.

Example: a new function has cognitive complexity above the recommended threshold. The tool displays a warning and links to the function. The reviewer inspects the number of branches, responsibilities, and testability. If the function remains clear and has good justification, the team may keep it as is. If the logic is hard to follow, the author refactors or adds tests. The warning sparks a conversation; it does not necessarily have to block the merge.

Advisory does not mean ignore. Warnings need clear wording, specific locations, and actionable suggestions. If an advisory repeats across many PRs without anyone reviewing it, the team should revisit ownership, priority, and how it is surfaced.

## 4. What Is a Blocking Condition?

A blocking condition is a mandatory condition that must be satisfied before integration. When the condition fails, the quality gate returns fail; CI marks the corresponding check as failed and branch protection can block merging.

A blocking condition is appropriate when:

- Risk has high impact on security, data, correctness, or operability.
- The rule or measurement is sufficiently reliable and explainable.
- The affected scope is clearly defined, ideally tied to the PR's new code.
- The author can understand the cause and take concrete action to fix it.
- The policy applies consistently across relevant repositories and contributors.
- Exceptions, if any, are approved and recorded per process.

Examples of potentially blocking conditions:

- Mandatory build or tests fail.
- A new vulnerability exists at a severity level unacceptable under organizational policy.
- A new secret is detected in committed source or configuration.
- Mandatory architecture tests detect a forbidden dependency at a key boundary.
- Coverage of new code is below the agreed-upon threshold, provided the report is complete and measurement scope is reliable.
- Another compatibility condition or mandatory check fails.

Not every high-severity finding should automatically block. You must verify confidence, exploitability, scope, and rule accuracy. Similarly, not every metric is suitable for blocking merges. A blanket complexity threshold can create hard-to-handle cases if function type and context are not accounted for.

## 5. Criteria for Deciding Advisory vs. Blocking

Each rule or condition should be evaluated using consistent criteria:

| Criterion | Question to ask | Impact on decision |
|---|---|---|
| **Impact** | If the issue is real, what is the consequence? | Very high impact may warrant blocking. |
| **Confidence** | Is the rule accurate enough in this repository's context? | Low confidence usually warrants review or advisory first. |
| **Exploitability / likelihood** | Can the issue occur or be exploited under real conditions? | High likelihood raises priority. |
| **Scope** | Does the issue belong to new code, old code, or another controlled area? | PR gates should focus on impact created by the change; old risks still need a separate process. |
| **Actionability** | Can the author determine how to resolve it from the report? | Blocking conditions need enough information to fix or request review. |
| **Measurement quality** | Does the report match the commit, have complete data, and use an accurate baseline? | Missing or wrong data should not be treated as a trustworthy pass result. |
| **Cost of delay** | Is blocking proportionate to the risk level and remediation time? | Balance risk against the impact of delaying integration. |

A reference classification scheme:

| Enforcement level | Impact | Confidence | Action |
|---|---|---|---|
| **Blocking** | High or violates a mandatory policy. | High, with clear evidence and scope. | Fix before merge or request an authorized exception. |
| **Review required** | Medium to high. | Insufficient to conclude automatically or needs business context. | Reviewer verifies and records decision before merge. |
| **Advisory** | Low, improvement-oriented, or trend-based. | Potentially useful but insufficient basis to block. | Display for consideration, tracking, or backlog creation. |
| **Informational** | Does not directly indicate a violation. | Contextual data. | Display analyzer version, metric changes, or analysis metadata. |

This is a suggested governance model. Teams must adjust it to product risk, security policy, and tool capabilities. Do not turn scanner-assigned severity into the sole blocking criterion.

## 6. Quality Profile and Quality Gate Have Distinct Roles

A quality profile defines which rules run and how they are configured. A quality gate defines which results are acceptable. Both must work together, but neither replaces the other.

| Component | Configuration | Example |
|---|---|---|
| **Quality profile** | Rules and analysis parameters. | Enable SQL injection, null dereference, secret detection, and complexity rules. |
| **Quality gate** | Pass/fail conditions based on findings and metrics. | No new critical vulnerabilities; new code coverage meets target. |
| **CI required check** | Which checks must complete successfully before merge. | Job `code-quality` must receive a passed gate result. |
| **Branch protection** | Repository policy using CI status to permit or block merge. | Merge only when all required checks pass. |

A profile can produce many advisory warnings while the quality gate still passes. Conversely, a single finding can fail the gate if it violates a mandatory condition. Enabling a rule does not mean every finding from that rule blocks merges.

## 7. Designing a Gate for New Code

In a repository with legacy technical debt, requiring every issue across the entire codebase to vanish before every merge is usually impractical. A useful approach is to enforce a strict gate on new code while tracking legacy debt through full scans and a backlog.

A new-code gate can include:

- No new vulnerabilities in forbidden categories.
- No new bugs at severity levels designated by policy as blocking.
- Coverage on new code meets the agreed-upon threshold.
- New duplication does not exceed a reasonable limit.
- Mandatory architecture tests detect no new violations.
- Mandatory build, test, and compatibility checks all pass.

### Defining the baseline

To know which findings are new, the tool needs a clear baseline: the PR's target branch, the common ancestor between branches, a release milestone, or a configured time period. If CI fetches insufficient Git history or selects the wrong reference branch, old issues can be miscounted as new and vice versa.

Before using a new-code gate, verify:

- Are the PR's target branch and merge base correct?
- Does CI have enough SCM data to identify changes?
- Does the report belong to the exact current commit?
- Is the definition of "new code" consistent between PRs and the main branch?
- Are generated files, tests, and excluded files handled under a clear policy?

The baseline must not be used to hide serious legacy risks. Critical security or data-integrity issues still need remediation through a separate process, even if they lie outside the PR diff.

## 8. Incorporating Coverage, Duplication, and Complexity into a Gate

These metrics can form blocking conditions, but the limitations of each measurement must be understood.

| Metric | Can be blocking when | Should remain advisory when |
|---|---|---|
| **Coverage** | Report is complete and matches commit; new-code threshold is agreed upon and meaningful for the module. | Test report is missing, denominator is unstable, or hard-to-test code needs risk-based assessment. |
| **Duplication** | New repetition exceeds a clear limit and causes significant maintenance cost. | Small repeated snippets, generated code, or abstraction would make the design worse. |
| **Complexity** | Narrow rule targets dangerous constructs, or functions exceed a limit verified by the team as high-risk. | Complexity increases slightly, depends on algorithm type, or needs a reviewer to inspect design. |
| **Issues** | Finding has high impact, suitable confidence, and a validated rule. | Finding needs context, has low severity, or lacks sufficient evidence to conclude. |

### Coverage

High coverage does not prove tests verify correct outcomes. If using coverage as a blocking condition, apply it to new code and combine it with reviewing assertions, edge cases, and critical branches. Specific thresholds must reflect the application type and measurability; for instance, 80% can be a starting target for one team, not a universal standard for every project.

### Duplication

Duplication is a signal to inspect repeated code, not proof that every repeated snippet must be merged. Before blocking, inspect the detection algorithm, denominator, file types, and impact. Avoid gates that push the team into creating convoluted abstractions just to lower a percentage.

### Complexity

Complexity can be measured in multiple ways, such as cyclomatic or cognitive complexity. Know which type the tool measures and whether the threshold applies to functions, classes, or modules. Advisory warnings can direct reviewers toward hotspots before deciding whether refactoring is needed.

## 9. Handling Workflow in PR and CI

A clear workflow helps authors understand exactly what is blocking a merge:

```mermaid
flowchart TD
    A[Developer creates PR] --> B[CI builds, tests, and analyzes code]
    B --> C[Classify findings and compute metrics]
    C --> D[Display advisory warnings]
    C --> E[Evaluate blocking conditions]
    E --> F{Quality gate passed?}
    F -- Yes --> G[Required check passes]
    G --> H[Review and merge per branch protection]
    F -- No --> I[Required check fails]
    I --> J[Read failing conditions and fix code]
    J --> B
```

A PR should separately display:

- Overall status of the required check.
- Specific conditions that caused the gate to fail.
- Advisory warnings and the corresponding code locations.
- Metrics and measurement scope, especially new code.
- Link to the full report, commit SHA, and analyzer/profile version.
- Guidance on how to fix or who is responsible if review is needed.

Do not display only a generic message like "Quality gate failed". Authors need to know which condition failed, the current value, the applied threshold, and where to inspect the evidence.

## 10. Distinguishing Fail, Pass, and Error/Unknown

Analysis results are not always pass or fail. A scanner may fail to run, a report may be missing, or the analysis service may fail to return a result.

| Status | Meaning | Appropriate action |
|---|---|---|
| **Pass** | Analysis completed and all mandatory conditions passed. | Required check can pass. |
| **Fail** | Analysis completed and at least one mandatory condition did not pass. | Fix the cause or use an approved exception workflow. |
| **Error** | Analysis could not complete due to scanner, CI, network, or service error. | Investigate and rerun; do not interpret technical errors as passing quality. |
| **Unknown / Pending** | Reliable result is not yet available or report is incomplete. | Wait for result or handle missing data per defined policy. |
| **Skipped / Not applicable** | Check does not apply under published configuration. | Confirm reason and exemption scope. |

For required checks, analysis errors must not automatically turn into pass. Organizations need rules for handling unavailable services: retry, switch to a fallback runner, pause merges, or use an audited emergency exception. Handling must match risk level; do not let "no data" be mistaken for "no problems".

## 11. Exceptions and Override Process

Sometimes there is a legitimate reason to integrate even when a condition fails—for instance, an urgent service recovery or a finding verified as a false positive before the rule is tuned. Exceptions must be managed transparently.

An override request should record:

- The failed required check or gate condition.
- The PR, commit, and affected code scope.
- The reason the exception is needed and supporting evidence.
- Residual risk and temporary mitigations.
- The authorized approver.
- The person responsible for remediation and the deadline.
- Expiration date or review checkpoint.

Overrides should not be used routinely just to preserve merge velocity. If a rule constantly needs exemptions, review its accuracy, configuration, or advisory/blocking classification. An exception for a single finding must also not accidentally disable the entire rule or the entire quality gate.

## 12. Example: A PR with Both Advisory and Blocking Findings

Suppose a PR adds an order lookup endpoint. CI runs build, unit tests, static analysis, coverage, and architecture tests.

Results:

| Finding | Enforcement level | Reason |
|---|---|---|
| Build and unit tests all pass. | Mandatory – pass | Basic checks completed successfully. |
| New code coverage reaches 86%; module target is 80%. | Blocking condition – pass | Report is complete and threshold was agreed upon by the team. |
| One function has cognitive complexity above recommendation. | Advisory | Reviewer should evaluate readability and function responsibility. |
| New SQL injection finding with unparameterized data flow from request to query. | Blocking condition – fail | High security impact; location and data flow verified. |
| Small duplicated snippet in test fixture. | Advisory | Maintenance risk is not large enough to block merge. |

The quality gate fails because of the SQL injection finding. The author fixes it using parameter binding, adds tests with edge inputs, and reruns CI. Once the gate passes, the reviewer still checks the complexity advisory and decides whether to refactor in the PR or create a backlog item. In this way, blocking conditions focus on unacceptable risks while remaining improvements stay visible and tracked.

## 13. Monitoring Quality Gate Effectiveness

After rollout, the team should evaluate whether the gate actually improves quality and feedback. You can track:

| Operational metric | Question to answer |
|---|---|
| **PR block rate** | Is the gate blocking too many PRs over low-value conditions or misconfiguration? |
| **Override rate** | Are certain conditions frequently bypassed? Why? |
| **False-positive rate of blocking rules** | How many blocking alerts are verified as false alarms? |
| **Time from fail to pass** | Can authors understand and resolve failing conditions quickly? |
| **Post-merge defects** | Are serious risks slipping past the gate and requiring gap investigation? |
| **New-code trends** | Are coverage, duplication, complexity, and new issues improving or worsening? |
| **Pipeline stability** | Do scanners, reports, and analysis services frequently fail or lack data? |

Do not optimize a gate solely to lower the PR block rate. A gate might block rarely and still be valuable if it catches severe risks. Conversely, a high failure rate from noisy rules can erode team trust and drive excessive overrides. Read operational metrics alongside finding types, impact, and post-merge outcomes.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Blocking merge on every warning. | Noisy pipeline, reviewers lose focus, and overrides surge. | Classify advisory, review-required, and blocking by risk. |
| Using severity as the sole criterion. | Low-confidence or non-applicable findings block; context-specific risks may be underrated. | Combine impact, confidence, scope, and actionability. |
| Using a single composite score as the gate. | Good metrics offset serious problems. | Separate non-compensable conditions into blocking checks. |
| Blocking on codebase-wide metrics for every PR. | Legacy debt blocks new PRs that introduce no issues. | Use new-code conditions and manage legacy debt separately. |
| Not verifying the baseline. | Old/new findings are misclassified. | Verify target branch, merge base, and SCM data. |
| Treating scanner errors as pass. | PRs can merge without check results. | Distinguish pass, fail, error, and unknown. |
| Allowing unlogged overrides. | Exceptions become the default path and cannot be audited. | Require approver, scope, rationale, and expiration. |
| Not reviewing the gate after rollout. | Outdated rules and low-value conditions persist. | Monitor false positives, overrides, fix times, and post-merge issues. |

## 15. Quality Gate Design Checklist

### Policy and conditions

- [ ] Each blocking condition ties to a clear risk or mandatory policy.
- [ ] Impact, confidence, scope, and actionability have been considered.
- [ ] Advisory warnings are displayed separately with handling guidance.
- [ ] Quality profile and quality gate are managed as two distinct configurations.
- [ ] Composite scores are not used to offset unacceptable risks.

### Data and scope

- [ ] Baseline, target branch, and commit are accurately identified.
- [ ] New-code conditions have clear scope and denominators.
- [ ] Coverage, duplication, and complexity use appropriate metric types and thresholds.
- [ ] Reports are complete; errors or missing data are not treated as pass.
- [ ] Legacy technical debt has a separate tracking process.

### CI and merge

- [ ] Required checks are configured in branch protection.
- [ ] PR displays failing conditions, current metrics, thresholds, and report links.
- [ ] Pass, fail, error, unknown, and skipped are distinguished.
- [ ] Retry and fallback processes exist when scanners/services are unavailable.
- [ ] Overrides require rationale, approver, scope, and expiration.

### Continuous improvement

- [ ] Track PR block rate, overrides, and false positives.
- [ ] Investigate severe issues discovered post-merge.
- [ ] Review rules and gates when languages, frameworks, or risks change.
- [ ] Collect feedback from developers and reviewers.
- [ ] All policy changes have an owner and history.

A good quality gate clarifies the conditions that truly must be met before integration, while advisory warnings help the team spot improvement opportunities without turning every alert into a roadblock. When blocking conditions have clear impact, reliable evidence, and transparent exception workflows, continuous inspection can protect the main branch while keeping feedback useful for developers.
