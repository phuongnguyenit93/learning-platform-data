# Overall Project Metrics vs. New-Code Metrics

In continuous code quality inspection, teams need to watch two scopes side by side: the **overall project** and **new or changed code**. Overall project metrics show the state of the codebase after years of evolution; new-code metrics show whether the current change improves quality or introduces new problems. The two scopes answer different questions and should not be used interchangeably.

In a long-lived repository, overall project coverage may be low because older modules lack tests, duplication may reflect accumulated legacy blocks, and complexity may be concentrated in historical components. If every pull request (PR) had to fix all those issues, making incremental changes would be very difficult. Conversely, looking only at new code can hide a prolonged system-wide decline. An effective workflow therefore tracks both scopes, sets clear conditions for new code, and uses overall project metrics to guide long-term improvement.

## 1. Two Scopes, Two Purposes

**Overall/project metrics** are calculated across all source code within an analysis run's scope. They reflect the cumulative state of the codebase at the inspected commit. This scope is useful for tracking trends across releases, identifying modules carrying heavy technical debt, and evaluating long-term improvement initiatives.

**New-code metrics** are calculated on the portion of code identified as new or modified relative to a reference baseline. This scope helps assess the contribution of a PR or recent development period. Teams can require new changes to be tested and comply with agreed rules, even while the legacy codebase still contains issues.

| Aspect | Overall Project | New/Changed Code |
|---|---|---|
| Scope | All analyzed code after applying exclusions | Portion identified as new/changed relative to baseline |
| Question | What is the current quality and trend of the codebase? | Does the current change maintain or improve quality? |
| Audience | Engineering team, architecture owners, and improvement planners | Developers, reviewers, and PR merge decision-makers |
| Timing | Per commit on main branch, release, or scheduled run | Per commit/PR or within a configured period |
| Strength | Reveals technical debt and cumulative trends | Ties accountability and feedback closely to the change introducing issues |
| Limitation | Legacy issues can overwhelm small PR results | Small scopes can fluctuate sharply and cannot represent the whole system |

For example, a system has 68% overall project coverage while a PR's new code reaches 92%. Those two numbers do not contradict each other: new code can be well tested while legacy modules lack tests. The team should maintain standards on new code and plan coverage improvements for high-risk legacy areas.

## 2. Accurately Identifying New Code

New-code metrics are only reliable when the system identifies the baseline properly. A baseline is the reference point used to compare current code against a prior state. Depending on platform and workflow, baselines may use:

- **PR target branch:** comparing the PR branch against the branch it will merge into. This is commonly used to evaluate a PR's changes.
- **Previous version or tag:** identifying changes since a chosen release or milestone.
- **Fixed timestamp:** examining code added or changed since a specific date. This suits periodic improvement drives, provided the start date is managed clearly.
- **Project-configured reference:** a commit or reference stored in configuration so runs apply the same new-code rule.

Not all tools identify new code with the same algorithm. Some inspect added and modified lines in a diff; others use a time window, prior version, or reference branch. Some metrics are computed over new lines, whereas some findings are detected as newly introduced issues. Read the definition of the tool in use and record the baseline of each analysis run.

### Changes That Require Care

- **Added lines:** normally belong to new-code scope because they did not exist in the baseline.
- **Modified lines:** may count as new/changed code depending on how the tool computes diffs.
- **Deleted lines:** no longer count as existing code in the current version, though they may affect denominators or history; understand how the tool handles them.
- **Renamed or moved files:** tools may detect a rename or treat it as a deletion plus new addition, depending on content-tracking capabilities.
- **Rebasing or updating target branch:** can alter the diff and baseline used to evaluate the PR.
- **Generated code and excluded files:** must be handled consistently across both scopes so metrics do not shift from scope differences.

For instance, a PR initially adds 100 lines. After the target branch receives new commits, the PR is updated and some lines no longer differ from the baseline. The new-code scope may shrink. In that situation, review the base commit and diff used by CI before comparing metrics across the two runs.

## 3. Coverage Across Both Scopes

Coverage indicates which executable code was run during testing, according to the coverage type supported by the tool. Common forms include line coverage and branch coverage. Overall coverage reflects all code in measurement scope; new-code coverage examines only code marked new/changed per baseline.

A simple expression for line coverage:

\[
\text{Line Coverage} = \frac{\text{Covered eligible lines}}{\text{Total eligible lines}} \times 100\%
\]

Illustrative example:

| Scope | Covered Lines | Total Eligible Lines | Coverage |
|---|---:|---:|---:|
| Overall project | 6,800 | 10,000 | 68% |
| New code in PR | 92 | 100 | 92% |

A 92% new-code coverage shows the changed portion had high execution per the report. It does not prove all behavior is tested properly: tests might execute lines without assertions, miss business scenarios, or fail to verify error outcomes. Reviewers still need to inspect test cases and assertion quality.

### Why Can the Two Coverages Differ Widely?

Overall project coverage aggregates both legacy code and new code. When large legacy areas lack tests, strong new-code coverage moves the overall percentage only slightly. Conversely, a small PR changing a few lines can have low coverage if core logic went untested, even when overall project coverage is high.

Never average PR coverages to infer overall project coverage. Each PR has a different denominator, PRs may touch the same files, and measurement scope can change. To compute an aggregate ratio, sum covered lines/branches and total eligible lines/branches over the same scope at a single snapshot.

### Suitable Quality Conditions

- For PRs, consider setting a minimum threshold for new-code coverage or requiring tests on critical branches.
- For the main branch, monitor overall project coverage and per-module trends to plan improvements.
- When a coverage report is missing, mark status as unevaluated or failed per policy; never treat missing data as 0% or 100%.
- Document line vs. branch coverage, baseline, exclusions, test suite, and report generator.

## 4. Duplication Across Both Scopes

Duplication reflects repeated code blocks according to the tool's detection algorithm. Tools may compare token sequences, AST structures, or segments against size thresholds and custom rules. Thus, duplication ratios must be interpreted alongside the scanner's definition.

**Overall duplication** shows repetition across the analyzed codebase. It helps identify modules accumulating similar blocks and evaluate refactoring programs.

**New-code duplication** focuses on repeated blocks tied to the current change. It prevents PRs from adding copies of existing logic or duplicating a new block across multiple locations.

For example, the overall project has 9.5% duplication while a PR's new code has 0.8%. This indicates the PR introduced minimal repetition as measured by the tool, though legacy duplication remains unresolved. The team still needs to prioritize duplicated areas that change frequently or cause inconsistent bugs.

When addressing duplication, reviewers should examine the meaning of similar blocks. Two segments can look syntactically alike while representing distinct business policies; extracting them into a shared function can increase coupling. Conversely, repeated validation or data conversion logic may be a strong candidate for sharing.

When comparing duplication across runs, check:

- Are file scopes and exclusions identical?
- Did the tool change version or detection algorithm?
- Is the denominator analyzable lines, lines of code, or another quantity?
- Is the output an overall ratio, duplicated block count, or duplicated lines on new code?
- Are generated files, vendor code, or moved code handled consistently?

Do not compare an overall project duplication percentage directly against duplicated block counts in new code. They are different quantities and scopes.

## 5. Complexity Across Both Scopes

Complexity is a group of metrics reflecting control-flow structure or code comprehensibility. Tools may provide cyclomatic complexity, cognitive complexity, or other variants. No single definition applies across all tools.

Cyclomatic complexity typically estimates independent paths through control flow; cognitive complexity attempts to capture reading difficulty caused by nesting and control-flow jumps. These are distinct metrics and should not be merged or compared as if sharing one unit.

At the overall project scope, teams can monitor:

- Total complexity per module or component, if the tool defines such aggregation.
- Complexity distribution across functions or methods to spot hotspots.
- Number of functions exceeding project-defined thresholds.
- Complexity trends in frequently modified modules.

At the new-code scope, teams focus on complexity arising from added or modified functions. You can inspect each modified function's post-change value, increase relative to baseline, and count of new functions exceeding thresholds. Specific measurement details depend on tool capabilities; some tools compute metrics on changed functions, while others raise issues when a function crosses a threshold.

For instance, an old module contains many high-complexity functions. A new PR adds one function with low cyclomatic complexity and introduces no new issues. The new-code gate can pass while the overall dashboard still highlights those legacy hotspots. Teams should plan targeted splitting of risky legacy functions rather than blaming unrelated PRs.

Rising complexity does not automatically mean a change is wrong. A genuinely intricate business algorithm may require multiple branches. Still, when complexity spikes, review function responsibilities, nested conditions, repeated logic, and opportunities to break into clearly named steps. Do not split functions purely to lower a number if control flow becomes harder to follow.

## 6. Setting Quality Gates for New Code vs. Overall Project

A quality gate is a set of conditions evaluating analysis results. Gates may check new issues, coverage, duplication, complexity, or other metrics depending on the tool. Conditions should reflect the team's goals and desired level of control.

### Gates on New Code

Gates on new code fit PR decisions well because they tie results to the current change. For example, a team may require:

- Zero new issues at or above a specified severity.
- New-code coverage meeting the project's chosen threshold.
- New duplication within policy limits.
- No violations of mandatory architecture rules.
- Required checks and reports executed with complete input data.

These thresholds illustrate condition types, not universal constants for all projects. Teams must calibrate thresholds from baselines, language, system type, and business risk.

### Gates or Targets on the Overall Project

Overall metrics are useful for quarterly targets, release goals, or technical debt reduction programs. For instance, a team might aim to raise coverage in a critical module, cut duplication in a high-churn component, or reduce functions exceeding complexity thresholds.

Long-term targets do not all need to become blocking gates on every PR. Enforcing an overall gate without a baseline or legacy remediation plan can block small PRs over long-standing issues elsewhere. For severe risks or mandatory policies, global gates may still be needed; what matters is clarifying scope and rationale.

### Combining Both Scopes

| Goal | Recommended Scope | Application |
|---|---|---|
| Prevent new changes from introducing critical issues | New code | Mandatory condition in PR gate |
| Ensure tests cover newly added logic | New code | Coverage and test targets against PR baseline |
| Reduce accumulated technical debt | Overall project or module | Track trends and improvement plan with owners |
| Identify modules with high duplication | Overall project | Dashboards, architecture reviews, and refactoring backlog |
| Prevent overly complex new functions | New code | Per-function rules or suitable complexity thresholds |
| Monitor post-release quality | Overall project | Snapshots on main branch or release tags |

## 7. Baselines and Comparison Fairness

Baselines must be managed as part of analysis configuration. If a baseline shifts while a dashboard connects data points into a single trend line, readers may mistakenly conclude metrics improved or regressed.

For PRs, record the target-branch commit used for comparison, source-branch commit, report timestamp, and new-code rule. When the target branch advances, CI should re-run on the updated diff and record the new baseline. For fixed time windows, store the start date and change-detection rule.

For meaningful comparisons, maintain consistency in:

1. Metric type and definition (line coverage with line coverage, never mixing branch coverage).
2. Scope, or explicit annotations when scope changes.
3. Handling of generated code, vendor code, and exclusions.
4. New-code definition, or explicit recording of a new baseline.
5. Compatible scanner versions and configurations, or marked upgrade milestones.
6. Units and aggregation rules.

When these conditions cannot be guaranteed, display two separate data series or annotate methodology shifts. Never join incompatible values into a continuous trend line.

## 8. Tracking Technical Debt Without Neglecting Legacy Code

Focusing on new code stops further degradation, but does not mean ignoring existing problems. Teams need a mechanism to prioritize technical debt by risk and remediation value.

Helpful signals to combine include:

- Issue severity and consequences if a defect occurs.
- Module change frequency and number of PRs touching that area.
- Criticality of the business flow or data processed.
- Coverage, duplication, and complexity within the module.
- Observed incidents, production defects, or maintenance overhead.
- Feasibility of addressing nearby issues within a change without bloating PR scope.

A high-complexity area rarely touched may rank lower than a moderately complex function in a weekly-changed payment flow that frequently causes bugs. Metrics pinpoint where to inspect; change history and operational evidence determine priority order.

When planning debt work, specify the module, problem, owner, completion criteria, and review date. When a PR touches legacy code, developers can address nearby issues if scope stays reasonable. Never demand that a small PR refactor an entire module solely because overall dashboards show legacy debt.

## 9. End-to-End Example on a Pull Request

Suppose the main branch has 10,000 eligible lines, with 6,800 executed—an overall project line coverage of 68%. Overall duplication is 9.5%. Several legacy modules contain high-complexity functions.

A PR adds a shipping-fee feature with 100 newly eligible lines. Test reports show 92 executed, yielding 92% new-code coverage. New duplication is 0.8%. The new fee function's complexity stays below the team's threshold. The PR gate checks new issues, new-code coverage, new duplication, and mandatory architecture rules; all pass.

This outcome means the PR satisfies policy for new changes. It does not mean the entire project meets target quality: overall coverage remains 68%, overall duplication remains 9.5%, and complex legacy functions still exist. The overall project dashboard continues surfacing those gaps for improvement planning.

In a subsequent PR, if a new function has 40% coverage, high duplication, and excessive complexity, the gate can fail even though overall project coverage stays at 68%. The author must add tests and revisit the new function's design. Dual scopes let the team separate cumulative quality from the quality of the current contribution.

## 10. Designing Dashboards and Reports

Dashboards should display both scopes separately and allow drilling down from aggregate metrics to specific modules, files, or PRs.

### Overall Project View

- Line/branch coverage by repository and module.
- Duplication by module or component.
- Complexity distribution and count of functions exceeding thresholds.
- Issue counts by type, severity, and status.
- Trends by main-branch commit or release version.
- Change markers for baselines, scanners, rules, profiles, and exclusions.

### New-Code View

- New-code coverage and duplication for each PR.
- New issues by rule and severity.
- Complexity of added or modified functions.
- Pass/fail status of each quality gate condition.
- Links to diffs, test reports, and detailed findings.
- Baseline, commit SHA, and configuration version used in the run.

Do not show only a single composite score. If a score exists, publish component metrics, weights, normalization method, and scope. A useful dashboard helps readers answer: "what changed, in what scope, which evidence supports the conclusion, and who acts next?"

## 11. Common Interpretation Mistakes

1. **Using overall coverage to judge a PR:** overall results can be dominated by legacy code. Inspect new-code coverage alongside tests and report scope.
2. **Assuming high new-code coverage is enough:** tests may lack assertions or miss key scenarios. Check test quality and business behavior.
3. **Comparing ratios with different denominators:** module duplication cannot be compared directly to whole-project duplication; line coverage cannot be compared to branch coverage.
4. **Forgetting the baseline:** when the target branch or new-code period changes, new-code scope shifts too. Check the reference before concluding metrics improved or degraded.
5. **Treating total complexity as quality:** total complexity can rise simply as features are added. Inspect per-function distributions, trends, and risky hotspots.
6. **Ignoring legacy code because gates check new code:** continue tracking technical debt and scheduling remediation by risk.
7. **Applying one threshold to every project:** thresholds must fit the language, system type, baseline, and testing capability.
8. **Equating tool changes with quality changes:** a new scanner or profile can shift numbers without code changes. Log versions and upgrade milestones.

## 12. Practical Workflow

```mermaid
flowchart TD
    A[Commit / Pull Request] --> B[Identify commit and baseline]
    B --> C[Analyze new code]
    B --> D[Analyze full scope]
    C --> E[New-code metrics and findings]
    D --> F[Overall project metrics]
    E --> G[Evaluate PR Quality Gate]
    G --> H{Gate passed?}
    H -- No --> I[Fix changes and re-run]
    I --> B
    H -- Yes --> J[Eligible per policy to merge]
    F --> K[Dashboards and improvement backlog]
    J --> K
```

For each run, the team should:

1. Record commit SHA, branch, PR, baseline, and analysis scope.
2. Generate overall project metrics and new-code metrics per tool definitions.
3. Store coverage reports, duplication findings, complexity, and issues with scanner/profile versions.
4. Evaluate the quality gate on the proper scope and configured conditions.
5. Surface PR results with links to supporting evidence.
6. Update overall project dashboards and technical debt backlogs once results are confirmed.
7. Whenever scanners, rules, or baselines change, log milestones to preserve historical comparability.

Overall project metrics show where the codebase stands and what needs long-term improvement. New-code metrics show whether the current change meets quality policy. With clear baselines, scopes, and formulas, teams can use both to safeguard every PR while steadily paying down accumulated technical debt.
