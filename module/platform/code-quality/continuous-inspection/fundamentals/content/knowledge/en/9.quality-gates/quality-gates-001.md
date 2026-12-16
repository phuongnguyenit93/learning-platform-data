# What Is a Quality Gate and When Does It Decide?

In a continuous code quality inspection workflow, a **Quality Gate** is a set of agreed-upon conditions used to conclude whether a version of code meets the project's quality policy. A gate turns analysis results into an actionable decision: allow the workflow to proceed, require changes, or wait for additional evidence.

A gate typically evaluates results such as new issues, coverage, duplication, complexity, and other analysis conditions supported by the tool. It can also require that mandatory steps have completed and required reports are present. Rules define what problems to detect; quality profiles select which rules and configurations apply; quality gates evaluate the results against the defined conditions.

The key point to understand is that a gate makes its decision **after sufficient required results from the inspection run are available**. In CI, this point is typically after build, test, report collection, and code analysis. The gate status is then sent back to the commit or PR so the team can use it as an integration condition. A pre-commit hook can run fast checks, but it is not necessarily where the official gate is evaluated.

## 1. What Problem Does a Quality Gate Solve?

An analysis system can produce hundreds of findings and many metrics. If it only displays a list, each reviewer has to decide on their own what level is acceptable. A Quality Gate helps the team turn a shared policy into clear, consistent, and verifiable conditions.

A gate helps answer:

- Does the change introduce any new issues at a severity level that must be addressed?
- Does the coverage of new code meet the agreed-upon requirement?
- Does new duplication exceed the project's limit?
- Are there any new functions or structures exceeding the complexity threshold the team wants to control?
- Have mandatory checks run and is the input data complete?
- Are there any architecture or dependency policy violations that the PR is not allowed to introduce?

A gate does not explain every problem by itself, nor does it replace code review. It applies policy to the results produced by previous steps. When a gate fails, developers still need to open the specific findings, reports, and conditions to know what to fix.

## 2. Distinguishing Rule, Quality Profile, and Quality Gate

These three components work together but have different responsibilities:

| Component | Role | Example |
|---|---|---|
| Rule | Detects a specific condition, code pattern, or violation | Warn about a potentially null value, unused import, overly complex function |
| Quality Profile | Selects the set of rules and parameters applied to a language or analysis scope | TypeScript profile enabling error-handling, maintainability, and convention rules |
| Quality Gate | Evaluates results against agreed-upon quality conditions | No new issues at a critical severity level; new code coverage meets the project's threshold |

For example, a profile enables a rule that detects functions whose complexity exceeds a threshold. The scanner runs on a PR and detects a finding. The gate checks new findings within the PR scope, applies the configured condition, and returns a status. The rule detected it; the profile selected the rule; the gate is what decides whether the result meets the policy.

Not every platform uses these exact three names. Some tools manage dependency policies or architecture tests separately. Regardless of the naming, the team still needs to know which rules are being enforced, which results feed into the decision, and which policies have the authority to block integration.

## 3. What Data Does a Gate Rely On?

A gate can check many types of conditions. You should choose data with a clear definition, a well-defined scope, and a reliable source.

### Issues and findings

A gate can examine the number of new issues by severity, issue type, or status. For example, a project might stipulate that a PR cannot introduce any new findings in the critical group. When using this condition, you need to know how the tool determines that an issue is new, how it compares against the baseline, and which rules/profiles were run.

You should not look solely at the total number of issues across the entire project if the goal is to evaluate a PR. Legacy technical debt can cause a small change to be blocked even though it introduces no new problems. For severe risks in legacy code, the team can have a separate gate or policy to handle them at the system-wide level.

### Coverage

Coverage indicates what portion of coverable code was executed during the test suite, according to the coverage type provided by the tool. A gate can require line coverage or branch coverage of new code to meet a threshold.

The condition should clearly specify:

- Line coverage or branch coverage.
- New code or overall project scope.
- The baseline used to determine new code.
- Which coverage report is used and which test suite generated it.
- How to handle cases where the report is missing or invalid.

High coverage does not by itself prove that tests have good assertions. A gate only evaluates the configured metric; reviewers still need to check whether tests verify important behavior.

### Duplication

A gate can check the ratio or number of duplicated lines/blocks, especially on new code. You need to specify the algorithm and denominator according to the tool, file scope, generated code, and exclusions. The overall project duplication percentage cannot be directly compared to the number of duplicated blocks in a single PR.

### Complexity

A gate can apply complexity rules or thresholds to new or modified functions. You need to clarify whether cyclomatic complexity, cognitive complexity, or another metric is being used. Do not conflate different definitions into a single shared metric. High complexity is a signal to review the design, not proof by itself that the code has a bug.

### Mandatory checks and other policies

Depending on the system, a gate or aggregated check status may also evaluate:

- Mandatory build and tests have completed.
- Static analysis ran with the right profile.
- Dependency scan detected no violations of the defined policy.
- Architecture tests detected no forbidden dependencies.
- Input reports such as coverage and issue reports have been generated and ingested.

You should distinguish the code quality gate from the overall pipeline status. A pipeline can fail because of build or tests before the gate runs; conversely, a pipeline can finish all jobs while the quality gate fails. The dashboard should display the reason separately so users know which step needs attention.

## 4. When Does a Gate Decide?

A Quality Gate can be evaluated at multiple milestones in the development lifecycle. Each milestone serves a different decision.

| Timing | Typical activities | Role of the gate or check result |
|---|---|---|
| In IDE / pre-commit | Formatter, lint, targeted tests, a few fast rules | Early feedback for developers to fix immediately; typically a local check rather than an official repository gate decision |
| On commit push | CI build, tests, and analysis per branch configuration | Produces results tied to the commit; can evaluate a gate for the branch or commit per project policy |
| On PR open or update | Diff analysis, new code, tests, dependencies, and architecture | Common point for the gate to decide whether the PR meets quality conditions before merge |
| After merge to main branch | Full-project or broader-scope analysis | Monitors cumulative quality, detects new issues after integration, and confirms main branch status |
| Before release | Version/tag verification, broad tests, analysis, and release policy | Confirms the release candidate meets agreed-upon quality and risk requirements |
| On a scheduled cadence | Full repository scan, dependencies, and metric trends | Detects newly disclosed vulnerabilities, rising technical debt, and quality changes not tied to a current PR |

Not every project needs a gate at every milestone. Choose decision points based on check cost, feedback latency, and the consequences if an issue slips through. PR gates usually focus on new code for fast feedback and to tie accountability to the change. Main branch or release gates can inspect a broader scope.

## 5. Lifecycle of a Gate Decision in CI

A typical PR pipeline might proceed as follows:

```mermaid
flowchart TD
    A[Push commit / Open or update PR] --> B[CI checks out exact commit and baseline]
    B --> C[Build and run mandatory tests]
    C --> D[Collect coverage and artifacts]
    D --> E[Scanner analyzes per Quality Profile]
    E --> F[Ingest and process results]
    F --> G[Quality Gate evaluates conditions]
    G --> H{Gate passed?}
    H -- Yes --> I[Post passed status to PR]
    H -- No --> J[Post failed conditions and findings]
    H -- Insufficient data --> K[Mark pending / not evaluated]
    I --> L[Branch protection checks required conditions]
    J --> M[Fix code or handle exception per policy]
    K --> N[Supply missing data or fix pipeline]
    M --> A
    N --> A
    L --> O[Eligible to merge per policy]
```

Specific steps depend on the tool. Some scanners send results to a server for asynchronous processing; CI may need to wait for the analysis task to finish or receive a callback before updating status. The key is that the gate only evaluates after the required metrics and findings are ready, and the results must be tied to the exact commit and baseline.

### Why shouldn't evaluation happen too early?

If the gate runs before tests produce the coverage report, it may lack coverage data. If the parser has not finished ingesting the scanner report, the findings list may be incomplete. If the PR receives a new commit while an older analysis run is still in progress, stale results may be mistakenly attached to the new status.

Therefore, the system needs to associate results with the commit SHA, inspection run ID, and baseline; and also have clear statuses for `queued`, `running`, `completed`, `failed`, `partial`, or `not_evaluated` depending on the design. Never treat a state with no results yet as pass.

## 6. Pass, Fail, and Unable to Evaluate

A good gate must distinguish between passing, failing, and insufficient data. Just two states (pass/fail) may not be enough to describe all operational situations.

| Status | Meaning | Example | Action |
|---|---|---|---|
| Passed | All mandatory conditions are evaluated and met | New code coverage meets threshold; no new issues at a forbidden level | Allow next step if other CI conditions also pass |
| Failed | At least one mandatory condition is not met | New critical issue exists or duplication exceeds threshold | Review failed conditions, fix, and rerun |
| Pending / Running | Analysis or result processing is not yet complete | Scanner is processing the report | Wait for results of the right run; do not conclude early |
| Not evaluated / Unknown | Missing data or condition cannot be computed | Coverage report does not exist or baseline is undefined | Supply data or fix pipeline; apply fail-closed policy if needed |
| Error | Tool or infrastructure could not execute the check | Scanner connection error, broken parser | Investigate job/infrastructure and rerun after fixing |

The policy for missing-data states needs to be clearly defined. For mandatory conditions, a project can choose fail-closed: disallow merge when evidence is not yet available. For an informational metric, it may allow proceeding while clearly displaying an unknown status. Never automatically turn unknown into passed.

## 7. Designing Explainable Gate Conditions

A gate condition should specify which metric or finding is evaluated, the scope, baseline, operator, threshold, and how missing data is handled.

Conceptual configuration example:

```yaml
quality_gate:
  id: pull-request-gate
  scope: new_code
  conditions:
    - metric: new_critical_issues
      operator: "="
      threshold: 0
      on_missing: fail
    - metric: new_line_coverage
      operator: ">="
      threshold: 80
      unit: percent
      on_missing: fail
    - metric: new_duplication
      operator: "<="
      threshold: 3
      unit: percent
      on_missing: fail
```

The values in the example only illustrate the structure, not default standards. Actual thresholds must be chosen by the team based on baseline, application type, testing capability, and business risk. Metric names and calculation methods also depend on the tool.

When designing a gate, consider:

1. **Actionable:** a failing condition must point to what needs to be fixed or checked.
2. **Verifiable:** the metric has a clear definition, source, and scope.
3. **Change-focused:** use new-code conditions to prevent legacy debt from dominating every PR, unless there is a specific reason for a global policy.
4. **Appropriate thresholds:** do not copy thresholds from another project without checking the baseline and context.
5. **Missing-data status:** clearly specify what happens when a report is absent or analysis fails.
6. **Stable and versioned:** record versions of the profile, gate, scanner, and baseline to explain history.
7. **Low noise:** avoid duplicate conditions, hard-to-interpret metrics, or constantly changing thresholds that erode team trust.

## 8. Quality Gate and Merge Policy

The gate produces the quality verdict. Source control management systems usually have a separate mechanism to specify which check statuses are required before merging, such as required status checks or branch protection.

For a gate to genuinely protect a branch:

- CI must publish the gate result as a check status attached to the right commit or PR.
- The repository must configure that status as a required condition if policy mandates it.
- The workflow must handle cases where the job is skipped, canceled, or fails to report a status.
- Only authorized individuals may change required conditions or grant exceptions per process.
- When a PR receives a new commit, the status of an older commit must not be treated as the result for the new commit.

If the gate fails but the check status is not configured as required, the source control system may still allow merging depending on settings. Conversely, a required check may fail because CI did not run or failed to report a status, even without evidence that code quality failed. Distinguish a check execution error from a quality failure.

## 9. Gates at Different Stages

### Pre-commit: local feedback

Developers can run a formatter, linter, targeted unit tests, and a few fast rules before committing. The goal is to catch simple mistakes right where the code is written. These steps can usually run via IDE, local commands, or pre-commit hooks. They support the workflow but do not necessarily produce an official repository gate decision because the environment and scope can differ from CI.

### Pull request: pre-merge decision

This is usually the most important milestone for a gate checking new code. CI fetches the exact commit and baseline, runs build/tests, collects reports, analyzes per the profile, and evaluates the gate conditions. The results are displayed on the PR so developers can fix issues before merging.

A PR gate should prioritize conditions attributable to the current change: new critical issues, new code coverage, new duplication, complexity of new functions, or mandatory architecture violations. Project-wide metrics can still be displayed to provide context.

### Post-merge: main branch monitoring

After merging, the system can run full-project analysis on the main branch. The results help confirm the codebase status after integration and track trends. If the main branch gate fails, the team needs to define how to respond: raise an alert, prioritize a fix, freeze releases, or trigger an incident process depending on severity.

### Pre-release: version-level decision

Before releasing, broader checks can be run again on the release tag or commit, including integration tests, full-scope analysis, and policy checks. A release gate can have its own conditions because it decides the readiness of a release version, not just a single PR.

## 10. Example: Gate Decision on a PR

A PR adds shipping fee calculation functionality. CI runs build and tests successfully, generates a coverage report, and then the scanner analyzes the code with the backend profile. The PR gate checks three conditions:

| Condition | Measured result | Illustrative threshold | Result |
|---|---:|---:|---|
| New critical issues | 0 | = 0 | Passed |
| New code coverage | 76% | >= 80% | Failed |
| New code duplication | 1.2% | <= 3% | Passed |

The gate returns Failed because new code coverage has not met the threshold. The reviewer opens the coverage report and sees that the free-shipping branch has not been tested. The developer adds tests for that branch, pushes a new commit, and CI runs again. The new run is linked to the new commit, generating a new report and a new gate decision. Once coverage meets the condition and the other conditions remain satisfied, the gate returns Passed.

After merging, full-project analysis may still show low overall coverage due to legacy modules. That is tracked on the dashboard and in the improvement backlog; it does not alter the historical decision of the completed PR.

## 11. When Should You Review or Change a Quality Gate?

A gate should not remain immutable forever, but changes must have a rationale and be versioned. The team should review the gate when:

- The project adds a new language, module, or application type.
- The baseline changes significantly or legacy technical debt has been reduced enough to raise standards.
- New rules are added, severities are adjusted, or the scanner changes how a metric is calculated.
- Current conditions produce many false positives or block PRs due to unsuitable data.
- An incident reveals that the gate is not controlling the right risk.
- The release process or business requirements change.

When making a change, record the approver, rationale, version, effective time, and expected impact. Do not modify snapshots of completed runs; historical results must continue to reflect the gate used at that point in time.

If loosening a threshold, explain the accepted risk and set a review deadline. If tightening a threshold, check the impact on the pipeline and prepare guidance so the team can meet it. A trustworthy gate needs to be strict enough to protect quality and stable enough for the team to understand how to make changes meet the requirements.

## 12. Common Mistakes When Implementing a Gate

1. **Treating a gate as a rule:** a rule detects one issue; a gate aggregates multiple conditions to make a decision.
2. **Evaluating before data is ready:** the coverage report or scanner results have not been ingested yet, so the gate concludes without sufficient basis.
3. **Using project-wide metrics to block every PR:** legacy debt in unrelated areas can block small changes; consider a new-code gate.
4. **Failing to distinguish gate fail from CI error:** a scanner unable to connect is an execution error, not evidence that the code violated a quality condition.
5. **Treating a missing report as pass:** having no data does not mean requirements are met.
6. **Not tying results to the commit:** status from an old run can be mistaken for the result of a new commit.
7. **Not configuring a required check:** the gate may report fail, yet the repository still allows merging depending on settings.
8. **Changing thresholds without history:** the team cannot explain why the same commit yielded different results.
9. **Setting too many unactionable conditions:** noisy alerts drive the team to bypass the gate instead of improving code.

## 13. Practical Principles

- Define the gate as a decision policy based on analysis results, not a single check.
- Choose the evaluation point after mandatory reports and metrics are ready.
- Use PR gates to control new code; use main branch and release analysis to monitor broader scope.
- Record the commit SHA, baseline, scanner version, profile version, gate version, and each evaluated condition.
- Clearly display Passed, Failed, Pending, Not evaluated, and Error; define how missing data is handled.
- Connect gate status to required checks or branch protection if merges must be blocked.
- Provide actionable failure messages, including the metric, threshold, actual value, and related findings.
- Manage gate changes with versioning, approvers, and rationale.

A Quality Gate is valuable when it makes decisions at the right time, on the right commit, with complete data and a policy the team clearly understands. When integrated this way, the gate helps control the quality of each PR, protects the main branch, and provides a consistent basis for release decisions.
