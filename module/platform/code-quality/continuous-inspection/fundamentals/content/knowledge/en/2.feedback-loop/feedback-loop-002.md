# Checking in the IDE, Pre-Commit, Pull Requests, and Post-Merge

Continuous code quality inspection is effective when feedback appears while the author still clearly remembers their changes. A warning right in the IDE is usually easier to address than one appearing days later after a pull request (PR) has already been reviewed. A quality gate running on CI helps the entire team apply the same criteria before merging code. Post-merge, analysis on the main branch shows whether quality is stabilizing or degrading over time.

Within the scope of **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, this lesson explains how to connect checkpoints in the IDE, pre-commit, PRs, and post-merge using rules, quality profiles, quality gates, and the metrics coverage, duplication, and complexity. The goal is to catch issues early, focus on new code, and turn analysis results into trackable improvement actions.

## 1. Learning Objectives

After this lesson, you will be able to:

- Choose the right type of check for each point in a code change's lifecycle.
- Explain the roles of rules, quality profiles, and quality gates.
- Interpret coverage, duplication, and complexity without treating them as absolute measures.
- Triage warnings, decide how to handle them, and document rationale for exceptions.
- Design a feedback loop so new code quality improves with every commit and PR.

## 2. What Does a Continuous Feedback Loop Include?

Continuous inspection is the process of analyzing code repeatedly alongside changes, rather than evaluating quality only at the end of a project. Every check should produce actionable feedback: the location of the issue, the violated rule, the impact, and suggested remediation.

Three configuration concepts typically work together:

| Component | Role | Question to answer |
|---|---|---|
| **Rule** | A rule that identifies a code pattern or condition carrying risk, bugs, or maintainability problems. | What needs to be detected? |
| **Quality profile** | The set of rules enabled and configured for a language or code scope. | Which rules apply to the project? |
| **Quality gate** | A set of conditions that determine whether quality results meet requirements. | Which results are allowed to proceed? |

For example, a rule may detect a method with excessively high complexity. The quality profile determines whether that rule is enabled for the project. The quality gate may stipulate that new code must not introduce severe issues and must meet the agreed minimum coverage level. Rules detect issues; profiles select the rule set; gates make decisions based on the results.

A typical feedback loop:

```mermaid
flowchart TD
    A[Write or edit code in IDE] --> B[Local pre-commit checks]
    B --> C[Create pull request]
    C --> D[CI runs build, tests, and code analysis]
    D --> E{Quality gate passes?}
    E -- Failed --> F[Read warnings and fix code]
    F --> D
    E -- Passed --> G[Review and merge]
    G --> H[Post-merge main branch analysis]
    H --> I[Track trends and adjust rules, profile, gate]
    I --> A
```

Checkpoints share a single set of criteria agreed upon by the team, but differ in speed, scope, and strictness. The IDE needs fast feedback. CI needs reproducible results. Post-merge analysis needs to reveal trends across the entire main branch.

## 3. Checking Right in the IDE

The IDE is the right place to catch issues while the developer is writing or editing a snippet of code. Integrating static analysis into the IDE can surface syntax errors, rule violations, hard-to-read structures, or notable complexity right next to the relevant lines of code.

### Setting Up for Useful Feedback

1. **Select the right project and language.** Ensure the plugin or analysis tool recognizes the repository's exact configuration.
2. **Sync the quality profile.** Use the same rule versions and configuration applied by CI, if the tool supports syncing. If the personal machine's profile differs from CI, results may not match.
3. **Enable fast feedback.** Prioritize checking open files, recently edited code regions, or on-demand analysis. Avoid forcing every keystroke to run a full-repository pipeline.
4. **Read warnings in context.** Review the snippet, rule, reason, and impact before fixing. A complexity warning may suggest splitting conditional branches; a duplication warning may show that logic was copied.
5. **Re-run checks after fixing.** Confirm the warning is gone and the change did not introduce new issues.

### Handling Warnings in the IDE

Suppose a method just had multiple nested `if` branches added. The tool reports high complexity. Instead of merely extracting a method to make the warning disappear, check whether the branches represent distinct responsibilities. You can name conditions, separate decision logic from execution logic, or use a more suitable structure. Then run tests to ensure behavior remains correct.

Not every warning needs to be fixed immediately while typing. An issue requiring major design changes can be noted for discussion in the PR. However, obvious defects in newly written code should be addressed before moving to the next step.

## 4. Pre-Commit Checks

Before committing, the goal is to quickly check the changes about to enter Git history. This is the layer of defense closest to the commit action, helping avoid pushing simple mistakes or inconsistent formatting into a PR.

A local check sequence typically includes:

- A formatter to standardize formatting.
- A linter or static analysis to find bugs and rule violations.
- Type checking or compilation if the project uses them.
- Unit tests related to the modified code.
- Inspecting staged files to ensure the commit contains only intended content.

These commands can be attached to Git hooks such as `pre-commit` or `pre-push`. Illustrative example:

```sh
# Actual commands depend on the project's package manager and scripts.
git diff --cached --check
npm run lint
npm test -- --runInBand
```

This is only an example of how to organize check steps; not every repository uses npm or supports these exact flags. Invoke the standard scripts defined by the project so results remain consistent between personal machines and CI.

### Keeping Pre-Commit Fast and Reliable

- Run on relevant code when possible, keeping feedback time short enough for regular use.
- Use the same runtime versions, dependencies, and critical configurations as CI.
- Clearly display failing commands and how to re-run them.
- Avoid turning hooks into a slow replica of the entire CI pipeline.
- Do not treat hooks as the sole quality assurance boundary. Hooks may not be installed or can be bypassed; CI must still run mandatory checks server-side.

If a hook fails, first determine whether the error lies in the source code, configuration, or environment. Do not bypass a hook just to commit quickly without documenting the reason. If a temporary exception is needed, discuss it with the team and create a follow-up item to close the exception.

## 5. Checks in Pull Requests

A PR is the team's shared checkpoint. The author, reviewers, and the CI system examine a well-scoped set of changes together. Here, checks must be broad enough to evaluate the buildability, behavior, and quality of the change before merging.

### What Should CI Check?

A PR pipeline typically has the following groups of steps:

1. **Build or compile:** confirm the code can be compiled or packaged.
2. **Automated tests:** run unit tests and test suites suited to the project's scope.
3. **Static analysis:** apply the quality profile to find bugs, security issues if configured in the profile, code smells, duplication, and abnormal complexity.
4. **Coverage analysis:** measure how much code is executed by tests, paying particular attention to new or modified code.
5. **Quality gate:** evaluate agreed conditions and return a pass or fail status.

Results should be displayed directly on the PR as check statuses, reports, or line-level annotations. Reviewers can use these results to focus on design decisions, correctness, and maintainability instead of manually hunting for mechanical violations.

### Focusing on New Code

In long-lived repositories, many unaddressed legacy issues may exist. If every PR had to fix all accumulated technical debt, the team would struggle to maintain delivery speed. A practical approach is to set a strict quality gate for **new code**, while tracking and gradually reducing legacy issues according to a plan.

For this approach to be fair, the team needs a clear definition of "new code"—for example, based on the target branch, a release milestone, or a time period configured in the tool. Members must understand the same baseline; if the baseline changes arbitrarily, results across PRs become hard to compare.

Overall coverage and new code coverage answer two different questions. Overall coverage shows the state of the entire repository. New code coverage shows whether recent changes are executed by tests. For a project with lots of untested legacy code, the new code metric helps the team improve incrementally without waiting to address the entire history.

### Quality Gates and Merge Decisions

A quality gate is an automated condition determining whether analysis results meet team policy. A gate may combine conditions such as:

- No new issues at severity levels the team designates as merge-blocking.
- Coverage on new code meets the target threshold.
- Duplication on new code does not exceed the agreed threshold.
- No mandatory quality condition is violated.

Specific thresholds must be based on the project's language, system type, risk, and testing capability. For instance, a team might try setting new code coverage at 80% and duplication at no more than 3% to illustrate a policy. This is not a default threshold suitable for every project. Consider measurement accuracy, auto-generated code, framework specifics, and maintenance cost before finalizing thresholds.

When a gate fails, the author needs to open the report, identify the failing condition, and fix the root cause. If analysis results appear wrong, check the rule, file scope, baseline, and configuration before creating an exception. Merge only when required checks pass or an exception has been approved by an authorized person per team process with a documented reason.

## 6. Post-Merge Checks

Merging does not end the inspection loop. After changes land on the main branch, CI should re-run necessary steps on the actual integrated state. This confirms that the change remains valid when combined with other commits and provides a fresh baseline for subsequent analyses.

Post-merge activities may include:

- Running build, tests, and analysis on the main branch.
- Updating quality reports and the new code baseline according to tool configuration.
- Tracking trends in coverage, duplication, complexity, and issue counts over time.
- Inspecting new warnings that emerge after integration, including warnings not tied directly to a line in a PR.
- Creating tasks with an owner and due date for issues that need follow-up.

For instance, a PR might pass the gate because its new code coverage is high enough, yet after multiple merges, overall coverage still drops because other areas keep getting additions without tests. Trend dashboards help the team spot system-level problems and plan improvements. Similarly, gradually rising complexity in a component can signal that too many responsibilities are concentrating in one place.

Distinguish post-merge code analysis results from operational monitoring. Continuous inspection reveals characteristics and risks in source code; runtime logs, metrics, and alerts reveal system behavior in execution. Both sources of information complement each other, but do not replace each other.

## 7. Reading Quality Metrics

Metrics are useful when interpreted alongside context, trends, and team goals. Do not optimize a number by degrading design value or system reliability.

| Metric | Meaning | How to read and limitations |
|---|---|---|
| **Coverage** | Proportion of lines, branches, or code segments executed during test runs, depending on how the tool measures. | High coverage does not prove tests verify the right outcomes. Inspect assertions, edge cases, and test quality; prioritize tracking new code coverage. |
| **Duplication** | Ratio or volume of code identified as duplicated by the tool's algorithm and configured thresholds. | A short repeated snippet does not always warrant abstraction. Check whether logic changes together, whether the abstraction is understandable, and whether duplication increases bug-fix cost. |
| **Complexity** | Degree of control-flow or cognitive complexity, usually measured by one or more metrics. | High complexity can increase the number of paths needing testing and hurt readability. Consider separating responsibilities, simplifying conditions, and adding appropriate tests. |
| **Issues** | Rule findings, which may be categorized as bugs, vulnerabilities, code smells, or equivalent tool categories. | Raw count alone is insufficient; examine issue type, severity, location, exploitability or impact, and detection confidence. |

### Coverage Does Not Equal Test Quality

A test can execute a line of code without verifying its outcome. Thus, 100% coverage can still miss logic bugs. When reviewing reports, ask:

- Are key branches and edge cases tested?
- Do tests have assertions specific enough to catch incorrect behavior?
- Are there tests for invalid inputs, invalid states, or failing dependencies?
- Are uncovered lines genuinely on critical execution paths?

### Duplication Must Be Evaluated by Meaning

Two syntactically identical snippets may serve two different business rules. Merging them into one shared function sometimes creates a confusing abstraction or causes a change in one place to have unintended side effects elsewhere. Conversely, copying the same data-processing algorithm across multiple places can cause bug fixes to be missed. Evaluate likelihood of changing together and business responsibility before refactoring.

### Complexity Is a Signal to Review Design

High complexity often arises when a method contains many conditional branches, loops, or multiple responsibilities. Consider splitting by intent, naming complex conditions, reducing shared state, or replacing conditional chains with suitable structures. Do not break one method into many one-line functions solely to lower a score if control flow becomes harder to follow.

## 8. Triaging and Handling Warnings

Analysis results only create improvements when someone evaluates them and decides on the next step. When receiving a warning, process it in sequence:

1. **Verify the finding.** Read the rule, location, relevant code snippet, and trigger condition.
2. **Assess impact.** Determine the effect on correctness, security, maintainability, or cost of change.
3. **Choose an action.** Fix the code, add tests, adjust design, convert into a tracked task, or propose a justified exception.
4. **Record the decision.** For unresolved issues or exceptions, store the reason, owner, and review date.
5. **Re-verify.** Run analysis and tests after fixing to confirm the result.

Common finding categories:

| Category | Common meaning | Handling approach |
|---|---|---|
| **Bug** | A code pattern likely to cause wrong behavior or runtime errors. | Reproduce, identify the fault condition, fix, and add regression tests. |
| **Vulnerability** | A code pattern that may create a security weakness. | Assess exploit paths and affected data; prioritize according to risk level and security policy. |
| **Code smell** | A structure that makes code hard to understand, modify, or prone to future bugs. | Consider refactoring based on impact and change scope. |
| **False positive** | The tool reports an issue, but context shows the finding does not apply. | Verify with evidence; adjust scope or rules when appropriate and record the rationale. |
| **Accepted risk / Won't fix** | The team decides to accept the risk or not fix the finding. | State rationale, scope, approver, and review conditions; do not use as a way to bulk-clear warnings. |

Status names and classifications may vary across tools. Do not equate tool-assigned severity with team priority: severity describes the issue level according to analysis rules, while priority also depends on product context, likelihood, impact, and remediation timelines.

## 9. End-to-End Example: Adding Fee Calculation Functionality

Suppose a PR adds fee calculation logic by customer type and usage duration.

**In the IDE:** the tool detects that the fee calculation method has many nested conditional branches. The author extracts rate determination into small functions named after business rules, then runs tests for each customer type.

**Pre-commit:** formatter, linter, and unit tests pass. The author inspects the staged diff to ensure only intended source code and tests enter the commit.

**In the PR:** CI runs build, tests, and static analysis. The report shows one new conditional branch is untested and a duration-checking snippet is duplicated with an existing module. The author adds a test for the expiration case, then reuses the existing shared function because both places genuinely apply the same business rule. New code coverage rises and duplication drops. The quality gate turns green.

**Post-merge:** the pipeline re-runs on the main branch. The dashboard records new code coverage and complexity trends. If subsequent PRs continue increasing complexity in the fee module, the team can prioritize a design task before the module becomes hard to change.

This example shows each inspection layer has a role: the IDE supports immediate fixes, pre-commit filters out quick mistakes, PRs drive shared decisions via CI and review, and post-merge supplies data for long-term improvement.

## 10. Principles for Operating the Feedback Loop

- **Bring feedback close to when the issue is created.** Earlier warnings cost less effort to recover context.
- **Keep configurations consistent.** IDE and CI should share the same rules, quality profiles, and definition of new code.
- **Set actionable gates.** Every condition must be measurable, meaningful, and have an accountable owner when it fails.
- **Prioritize new code quality.** Prevent technical debt from growing while addressing legacy code on a realistic schedule.
- **Evaluate metrics by trend.** A single rise or drop may come from changing measurement scope; examine both causes and behavior across multiple runs.
- **Manage exceptions transparently.** Exceptions need rationale, an approver, and a review date.
- **Tune rules based on evidence.** If a rule continuously produces unhelpful warnings, review its configuration and context instead of disabling it broadly right away.
- **Combine automation with human review.** Tools help spot issue patterns; reviewers still need to evaluate business logic, architecture, and understandability.

## 11. Checklist for Applying to a Change

### In the IDE

- [ ] IDE recognizes the right project and quality profile.
- [ ] New warnings in the modified code have been reviewed.
- [ ] Retained warnings have clear justifications.

### Pre-Commit

- [ ] Formatter, lint, and required local checks have run.
- [ ] Relevant tests have run and results have been checked.
- [ ] Staged diff contains only content intended for the commit.

### In the Pull Request

- [ ] CI build and tests succeed.
- [ ] Analysis report has been read, especially issues on new code.
- [ ] Coverage, duplication, and complexity are reviewed in context.
- [ ] Quality gate passes, or an exception is approved and recorded per workflow.
- [ ] Reviewers understand remaining risks and how they will be tracked.

### Post-Merge

- [ ] Pipeline on the main branch has completed.
- [ ] Analysis results and baseline have been updated.
- [ ] Follow-up items have an owner and due date.
- [ ] Quality trends are reviewed periodically to adjust rules, profiles, or gates when supported by evidence.

When these steps are practiced consistently, code quality becomes part of the daily development workflow. The team spots problems earlier, makes merge decisions on clear criteria, and uses post-merge data for continuous improvement.
