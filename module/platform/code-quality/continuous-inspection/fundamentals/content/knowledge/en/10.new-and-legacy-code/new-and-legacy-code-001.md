# Why You Should Control the Quality of Changed Code

In a long-lived repository, the codebase typically contains new features, areas under active development, and sections that have existed for many years. Some areas may still have bugs, code smells, duplicated code, or insufficient tests. If you require every line of old code to meet all new standards immediately, most pull requests (PRs) could be blocked by technical debt unrelated to the current change. The team would find it difficult to improve incrementally and risk delaying the adoption of quality checks into the workflow.

A practical approach is to strictly control new or changed code in each PR while managing legacy code risks with a separate plan. Each change should maintain the agreed quality level, introduce no new bugs or technical debt, and improve related code when possible. Existing issues still need to be recorded, prioritized by risk, and addressed according to a roadmap.

## Distinguishing New Code, Changed Code, and Legacy Code

These three concepts are related but not completely identical:

- **New code:** code added within a defined comparison period or scope, such as since the previous release or since the common ancestor with the PR target branch.
- **Changed code:** code whose content is modified in a PR or commit. It can include added lines, modified lines, and structurally altered sections.
- **Legacy code:** code that existed before the current baseline. Legacy code may be stable and well-tested, but it may also contain technical debt or unaddressed risks.

Editing an existing file does not mean the entire file becomes new code. Depending on the tool, the new code scope may count only added or modified lines, the entire function containing a changed line, or files marked as new within a time period. Therefore, you need to check how the scanner determines scope before interpreting metrics or a Quality Gate.

| Concept | Question | Example |
|---|---|---|
| New code | What appeared since the baseline? | A new function added to the order module. |
| Changed code | What is affected in this PR? | A condition in an old function is modified to handle empty data. |
| Legacy code | What existed before the baseline? | A reporting module from years ago that still has unresolved warnings. |

Distinguishing clearly helps the team avoid two misconceptions: treating every finding in an old file as a defect introduced by the current PR, or ignoring old risks simply because the PR gate evaluates only new code.

## Why Focus on Controlling Changed Code?

### Prevent Technical Debt from Growing

If every PR keeps its new code up to standard, quality does not continue to degrade with each change. The team can set requirements such as adding no severe bugs or vulnerabilities, adding tests for new logic, controlling new duplication, and keeping complexity within reviewable limits.

This creates an easy-to-apply working rule: the author of a change is responsible for not introducing new issues into the repository. The team can gradually raise standards once they have data and handling experience.

### Fast Feedback Tied to the Author of the Change

Findings that appear right on the PR are usually easier to investigate than findings discovered months later. The author still remembers the goal, input data, and design decisions. Reviewers can also see warnings within the same diff, assess impact, and request additional tests before merging.

When findings are tied to a commit and PR, the team can pinpoint the exact change that caused the issue, track resolution time, and refine rules if a warning is not useful.

### Avoid Turning Improvement into a Mandatory Overhaul

A large repository may have thousands of historical findings. If a new Quality Gate is applied to all code immediately, the team might have to fix many areas unrelated to the PR's goal. Small changes become hard to merge, review scope expands, and regression risk increases.

Controlling new code enables incremental policy rollout. Legacy technical debt is measured and prioritized separately instead of turning every PR into a system-wide refactoring project.

### Generate Evidence for Improvement

By tracking new code quality across many PRs, the team can see which rules detect useful issues, which metrics fluctuate, which modules frequently produce defects, and whether resolution times are appropriate. That data helps tune the Quality Profile, Quality Gate, and legacy code improvement plan.

## The Baseline Determines What Counts as New

A baseline is the reference point used to identify new code and compare quality. Several common definitions exist:

- **Compared to the PR target branch:** uses the merge base or target branch information to determine changes on the source branch. This fits PR checks when SCM metadata is accurate.
- **Compared to the previous release:** considers code introduced since a released version. This is useful when tracking quality between releases.
- **By time period:** considers code added or modified after a reference date. This may suit teams without fixed release schedules, though changes in time windows and branches must be managed.
- **By a locked baseline:** saves a commit or snapshot as a reference point to track technical debt and improvement progress.

No single method automatically fits every project. Choose a definition that matches the development cadence and how the team manages branches. Record the baseline, source SHA, target SHA, or corresponding release so others understand why a line is counted as new.

### The Baseline Must Be Stable and Traceable

If the target branch changes, the merge base shifts, or a PR is rebased, the new code scope can change. If the scanner uses the wrong commit or lacks Git history, some lines may be misclassified. Analysis results must therefore be tied to the exact commit and baseline definition.

When changing the baseline, record the effective date, reference commit or release, reason, and impact on metrics. Do not shift the baseline merely to reduce the number of new findings or make a gate pass.

## Quality Gate for New Code

A Quality Gate for new code focuses on conditions that a PR can directly control. An illustrative configuration might include:

| Condition | Control Objective | How to Review |
|---|---|---|
| Severe new bugs | Prevent high-impact defects from entering the main branch. | Verify the finding, execution flow, and related tests. |
| New vulnerabilities | Prevent introducing new security weaknesses. | Inspect data sources, usage points, access controls, and safeguards. |
| New code coverage | Ensure tests exist for added or changed logic. | Review line/branch coverage along with assertions and edge cases. |
| New duplication | Avoid unnecessary duplication of logic. | Check duplicated blocks and business boundaries before refactoring. |
| New complexity | Keep logic easy enough to understand and test. | Inspect functions exceeding thresholds, nested branches, and function responsibilities. |
| Analysis data | Ensure the gate is based on valid reports. | Confirm the scanner read the right files, reports, and commit. |

Specific thresholds must be based on the project's risk and data. A module handling authentication or transactions may need stricter branch testing and expert review than a format conversion module. High coverage does not prove tests are correct; low complexity does not prove good design. Reviewers still need to read the change and verify behavior.

### Quality of Modified Code

When a PR modifies an existing function, tools may evaluate the changed lines, the entire function, or the entire file depending on calculation rules. If a function already has high complexity and the PR only edits a small condition, the gate might still display metrics for the whole function. The team needs to understand the measurement rules to avoid attributing all historical complexity to the current change.

A useful principle is not to make the touched code worse and to improve it when the cost and refactoring risk are reasonable. For example, if editing an order-processing function with many branches, you can add tests for the new branch and extract part of the logic if doing so helps control the change. You do not necessarily have to refactor the entire module in the same PR.

## Legacy Code Still Needs to Be Managed

Focusing gate enforcement on new code does not mean ignoring legacy code. Historical findings can still cause incidents, data leaks, or slow down future changes. The team needs a separate workflow to manage technical debt and backlog risks.

### Cataloging and Classifying Technical Debt

Legacy code issues can be grouped by:

- **Security risk:** confirmed vulnerabilities, sensitive code areas, missing access checks, or untrusted data handling.
- **Correctness risk:** bugs that could cause corrupted data, data loss, or functional disruption.
- **Maintainability:** high complexity, duplicated logic, modules with unclear responsibilities, or missing tests.
- **Data reliability:** areas not fully analyzed, missing coverage reports, or unassigned ownership.

Each issue should have a location, finding type, severity, impact scope, owner, and resolution status. Do not rank modules solely by total code smell count; some issues have minor impact, while a single vulnerability can be critical.

### Prioritizing by Risk and Usage

When planning legacy code remediation, consider:

1. Severity and likelihood of exploitation or triggering.
2. Number of affected users, business flows, and data.
3. Exposure of the module and the components calling it.
4. Change frequency: frequently modified modules create more opportunities to pay down technical debt.
5. Cost and risk of fixing, including regression potential and existing test coverage.
6. Compliance, release, or remediation deadlines agreed upon by the organization.

Critical vulnerabilities need to be handled through the security workflow even if they fall outside the new code scope. Bugs causing data corruption or affecting critical functionality also need an owner and a deadline. Low-risk code smells can be addressed when the module is modified or scheduled in quarterly improvement plans.

### Setting Separate Improvement Goals for Legacy Code

Teams can track goals such as reducing open backlog vulnerabilities, increasing coverage of critical modules, reducing the number of functions exceeding complexity thresholds, or addressing large duplication blocks. Goals should have a baseline, owner, deadline, and verification method.

Do not set goals based solely on reducing the total finding count. Finding counts can drop due to profile changes or file exclusions without fixing any actual issue. Track remediation commits, tests, metric changes, and finding closure reasons to prove real progress.

## Improving Legacy Code While Making Changes: The "Leave It Better" Principle

When touching an area of legacy code, the team can improve just enough to make the new change safer and easier to understand. This practice is sometimes called the "boy scout" rule: try to leave the modified area slightly better than before.

For example, when adding a branch to handle an order status:

- Add tests for the new status and adjacent statuses.
- Clarify misleading variable names or conditions.
- Avoid duplicating existing permission-check logic.
- Extract a small function if it makes the flow easier to test.
- Fix old findings near the modified location if the cause is related and the scope remains safe.

However, do not expand every PR into a massive refactoring effort. Each extra change increases the diff, review scope, and regression risk. If unrelated technical debt is discovered, file a ticket, assign an owner, and link it to the PR for later handling. For severe issues posing immediate risk, re-evaluate scope and prioritize immediate handling according to team process.

## Workflow for Checking New Code in a Pull Request

A workflow that can be applied to each PR:

1. **Define goal and scope:** the PR describes the feature, affected files or modules, related requirements, and testing approach.
2. **Confirm baseline:** CI checks out the exact source commit and target branch, with sufficient SCM metadata to identify changes.
3. **Run tests:** execute appropriate unit/integration tests and generate coverage reports on the same commit.
4. **Analyze code:** the scanner uses the agreed Quality Profile and configuration to identify new code findings and metrics.
5. **Evaluate Quality Gate:** check mandatory conditions, data status, and pass/fail reasons.
6. **Review changes:** reviewers inspect business logic, architecture, tests, and related findings; determine which legacy debt should be addressed in the PR.
7. **Fix and re-verify:** the author updates code, CI re-analyzes the new commit, and reviewers confirm comments are resolved.
8. **Log remaining work:** unaddressed legacy code issues are moved to the backlog with an owner, priority, and link to the module or PR.

```text
PR changes code
      |
      v
Determine baseline and diff
      |
      v
Tests + coverage + code analysis
      |
      v
Quality Gate for new code
      |
      v
Review behavior and findings
      |
  +---+---+
  |       |
Pass    Needs fix
  |       |
  |    Update code/tests
  |       |
  |    Re-run CI
  |       |
  +---<---+
      |
      v
Merge and record legacy debt
      |
      v
Legacy code improvement plan
```

The gate status and review must belong to the same code revision. If a PR receives new commits, results from an older commit are not sufficient to prove the new revision meets standards.

## Example: Adding a Feature to an Old Module with Many Warnings

Suppose a team needs to add order filtering to a module that has existed for many years. The module-wide report shows many code smells, low overall coverage, and several high-complexity functions. The PR only adds filtering by status.

The team can handle it as follows:

| Issue | Scope | Handling Approach |
|---|---|---|
| Insufficient tests for new filtering logic | New code | Add tests for valid statuses, empty results, and invalid input data. |
| A new branch might access null data | New code | Fix the logic and verify with tests and analysis. |
| Existing function has high complexity | Legacy code, related | Assess whether the new change makes the function harder to understand; extract small logic if safe and helpful. |
| Many code smells in unrelated functions | Legacy code | Log in backlog, prioritize by usage and risk. |
| Critical vulnerability in another module | Legacy code, high risk | Escalate immediately to the security owner per remediation workflow, without waiting for this PR. |

The Quality Gate evaluates new code according to team policy. The PR can be merged if mandatory conditions pass, review is complete, and no related critical risks remain unaddressed. The backlog continues tracking old findings with a separate plan. This approach prevents the PR from carrying the entire historical technical debt while ensuring critical security issues are not forgotten.

## Reading Metrics by Scope

When viewing a dashboard, separate new code metrics from overall code metrics:

| Metric | On New Code | On Overall Code |
|---|---|---|
| Bugs/vulnerabilities | Tracks issues introduced in the current change. | Tracks backlog risk and historical remediation status. |
| Coverage | Checks whether tests cover added or modified logic. | Assesses testing gaps across the system and modules. |
| Duplication | Prevents the PR from adding unnecessary copied logic. | Identifies areas with long-term duplication debt. |
| Complexity | Keeps new or modified functions understandable. | Finds hotspots needing refactoring based on usage and risk. |

Do not compare percentages between the two scopes if their definitions or denominators differ. For coverage, know the number of measurable lines or branches; for duplication, know how the tool counts duplicated blocks; for complexity, inspect distribution per function rather than looking only at averages. When an old file is edited, verify whether the tool computes changes at the line, function, or file level.

A small PR may experience sharp coverage percentage swings due to a small denominator. In such cases, inspect the number of executable lines, business branches, and critical tests. If there are no executable lines or coverage data was not imported, the status should be represented as not applicable or missing data, rather than automatically treated as 0% or 100%.

## Managing Exceptions and Avoiding Baseline Abuse

There may be legitimate reasons for not yet meeting a new code condition, such as an emergency change or a temporary technical limitation. An exception should include:

- The failed gate condition and related evidence.
- Rationale for accepting the risk and the affected scope.
- Authorized approver.
- Mitigation measures, owner, and review deadline.
- Ticket or remediation plan if the issue is deferred.

The baseline should not be shifted arbitrarily to make findings disappear. Do not change the new code definition simply because a PR has many warnings. If the baseline must change due to a release, branch restructuring, or measurement change, record the reference commit and explain the impact on metrics.

Similarly, do not exclude entire files or modules just to make the gate pass. If a file genuinely does not belong in the analysis scope, document the reason and apply consistent rules. If a file contains production code with many findings, address it by risk or adjust the profile in a controlled manner.

## Tracking the Effectiveness of the Approach

To know whether focusing on changed code delivers results, the team can track:

- Number of new bugs and vulnerabilities detected before merge.
- First-pass PR gate pass rate and common failure reasons.
- New code coverage and duplication across snapshots.
- Number of new functions exceeding complexity thresholds.
- Time from finding appearance to confirmation or fix.
- Number of open severe legacy findings, finding age, and remediation progress.
- Number of post-merge defects related to recent changes.

Do not use the PR gate pass rate as the sole metric. If the pass rate rises because thresholds were relaxed or rules were disabled, quality may not have improved. Read metrics alongside configuration history, incident outcomes, audit findings, and fix evidence.

## Checklist for Controlling New and Legacy Code

- [ ] New code and baseline definitions are agreed upon, documented, and traceable.
- [ ] CI analyzes the correct source commit, target branch, and PR file scope.
- [ ] The gate focuses on conditions controllable within the current change.
- [ ] New bugs and vulnerabilities are verified by risk and severity.
- [ ] Coverage has valid reports and tests verify behavior, not just line execution.
- [ ] Duplication and complexity are interpreted using the right units and measurement scope.
- [ ] When modifying legacy code, the team does not worsen related areas and improves them when appropriate.
- [ ] Legacy findings have owners, priorities, and a separate remediation plan.
- [ ] Severe legacy security risks or defects are not delayed simply because they fall outside new code.
- [ ] Exceptions and baseline changes have justification, approvers, and an audit trail.
- [ ] Dashboards separate new code metrics from overall code metrics and indicate missing data.

Controlling the quality of changed code helps teams stop technical debt from growing, receive feedback while context is fresh, and apply new standards without forcing every PR to solve the entire history. At the same time, legacy code needs to be classified, prioritized, and improved by risk. When the baseline is clearly managed, the gate focuses on new code, and the legacy backlog has owners and deadlines, teams can continuously improve quality commit by commit while keeping backlog issues under control.
