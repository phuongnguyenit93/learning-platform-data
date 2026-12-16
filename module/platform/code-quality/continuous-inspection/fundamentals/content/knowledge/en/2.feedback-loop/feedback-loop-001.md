# Code Change Flow from the Developer's Machine to the Main Branch

In a software development team, a code change typically begins on a developer's machine, goes through a commit and a pull request, is checked in the continuous integration (CI) system, and is then merged into the main branch. Each stage is an opportunity to detect defects and provide feedback to the change author. When quality checks are connected into a consistent flow, the team can detect issues early, address them right on the newly modified code, and keep the main branch in a state that can be integrated, tested, and released.

That is how **continuous inspection** is integrated into daily workflows. This practice uses rules, quality profiles, and quality gates to evaluate code, while tracking metrics such as coverage, duplication, and complexity. The goal is not to collect as many warnings as possible, but to turn inspection results into concrete, actionable, and verifiable feedback.

## 1. Goals of the Feedback Loop

A change is truly ready only when the team understands both its functional impact and its quality impact. Tests verify expected behavior; static code analysis looks for risky or hard-to-maintain patterns; coverage measurement indicates which parts of the code are executed by tests; duplication measurement highlights repeated logic; and complexity helps identify code segments with many branches or that are difficult to understand.

A good feedback loop must meet four goals:

- **Early feedback:** detect formatting errors, static analysis issues, and test failures while the cost of fixing them is still low.
- **Contextual feedback:** attach warnings to the commit, pull request, and modified lines of code so the author knows where to look.
- **Consistent decisions:** use the same rules, quality profiles, and quality gates across branches, avoiding situations where one machine reports a pass while CI reports a failure due to different configurations.
- **Evidence-based improvement:** track new code quality and trends over time, then prioritize what to fix based on impact and data.

Continuous inspection complements code review and testing. It does not replace understanding requirements, evaluating design, or validating behavior with users.

## 2. Components That Drive Quality Decisions

The three concepts—rule, quality profile, and quality gate—have distinct roles, but must be configured and operated in sync.

| Component | Role | Question the component answers |
| --- | --- | --- |
| Rule | Describes a condition or code pattern to detect, such as hard-to-control conditional branches, missing error handling, or risky API usage. | What specific signs in the code need attention? |
| Quality profile | The set of rules enabled for a language or project scope, along with severity levels and applied parameters. | Which rules will the project use to inspect code? |
| Quality gate | The set of conditions used to conclude whether an analysis run passes or fails, typically based on new issues and quality metrics. | Is the change eligible to proceed in the workflow? |

For example, a project's quality profile may enable a rule that detects overly complex conditional branches and a rule that detects improper exception handling. When analyzing a pull request, the tool applies that profile to raise issues. The quality gate then checks whether the change introduces new severe issues or causes coverage on new code to fall below the team's threshold.

Do not confuse a quality profile with a quality gate. The profile decides **what is checked**; the gate decides **which results are acceptable**. A profile may detect many types of issues, while a gate only blocks on specific conditions that are meaningful for the integration workflow.

### Common Quality Metrics

**Coverage** indicates the proportion of testable code that was executed during a test run. Depending on the tool and configuration, reports may include line coverage, condition coverage, or branch coverage. High coverage does not prove a program is correct: a statement can be executed without its outcome being verified by an assertion. Therefore, coverage must be viewed alongside the quality of test cases and critical business branches.

**Duplication** reflects repeated code blocks as identified by the tool. Duplicated code means a business change may have to be edited in multiple places; if one place is missed, behavior across parts of the system can easily diverge. However, not every similar snippet should be collapsed into a single abstraction. Extract shared code only when the blocks genuinely share the same meaning and are likely to change together.

**Complexity** describes the complexity of the code. Cyclomatic complexity is typically related to the number of independent paths through control branches; cognitive complexity attempts to reflect how hard it is for a reader to follow the control flow mentally. The two measures are calculated differently, and specific thresholds depend on the tool. Functions with high complexity often need to be reviewed to split responsibilities, reduce nested conditionals, or clarify business rules.

Metrics are signals for investigation, not standalone targets. For example, splitting one function into many small functions with vague names can reduce a complexity number without making the code easier to understand.

## 3. End-to-End View from the Developer's Machine to the Main Branch

```mermaid
flowchart TD
    A[Code change on developer's machine] --> B[Fast local checks: format, lint, test]
    B --> C[Commit and push working branch]
    C --> D[CI: build, test, collect coverage]
    D --> E[Analyze code and generate issue report]
    E --> F[Quality gate evaluates change]
    F -->|Pass| G[Review pull request and verify conditions]
    F -->|Fail| H[Read warnings, fix code or tests]
    H --> B
    G -->|Approved| I[Merge into main branch]
    G -->|Changes requested| H
    I --> J[CI on main branch and trend tracking]
    J --> K[Feedback into improvement backlog]
    K --> A
```

The diagram shows a loop, not a one-off sequence. If CI detects an issue, the developer fixes it on the working branch, creates a new commit, and re-runs the relevant steps. After merging, results on the main branch continue to provide data for the team to improve rules, tests, and design.

## 4. Practical Verification Stages

### 4.1. Working on the Developer's Machine

The developer starts by understanding the requirements, modifying the code, and adding or adjusting tests. Before committing, fast checks that can run reliably locally should be executed:

- A formatter to keep presentation consistent.
- A linter or local static analysis to catch common mistakes.
- Unit tests and tests appropriate for the modified behavior.
- Build checks or type checks if the project uses them.

A pre-commit hook can automatically run a short set of checks when creating a commit. Hooks help remind the author before changes leave their machine, but they are not a quality assurance boundary: users may have different environments and hooks can be bypassed. CI must still re-run critical checks in a shared environment.

At this stage, feedback should be fast and easy to understand. If the formatter finds an error, the tool should point out which file needs formatting. If a unit test fails, the output needs to clearly identify the test case and provide information to reproduce the failure. A generic message like "quality check failed" is not enough for the author to fix it effectively.

### 4.2. Committing and Pushing to a Working Branch

A commit creates a traceable checkpoint of changes. The commit message should describe the purpose of the change; each commit should be focused enough for reviewers to understand the relationship between the code, tests, and requirements. When pushing the branch to the remote, CI can receive the event and run automated check steps.

A working branch isolates changes until they are reviewed and integrated. If the team analyzes pull requests, the system needs to know the target branch and the diff between the working branch and the target branch. Git history information may also be needed to associate issues with authors and lines of code. Some analysis tools lose accuracy when a checkout is too shallow or lacks pull request metadata; CI configuration must provide sufficient history and branch information as required by the tool in use.

### 4.3. CI Build and Test Execution

CI checks changes in a shared, reproducible environment. A basic pipeline typically executes in the following order:

1. Check out the exact commit and fetch metadata needed for branch or pull request analysis.
2. Install dependencies from the lockfile and configure the agreed tool versions.
3. Run formatter check, lint, type check, and build.
4. Run unit tests, integration tests, or required test suites.
5. Export the coverage report in a format that the analysis tool can read.
6. Run code analysis, publish issues, and publish the quality gate result.

The order may vary by technology. What matters is that the coverage report must be generated from the exact version of the code being analyzed and passed to the quality tool. If the report is missing, has an incorrect path, or belongs to a different commit, the displayed coverage may not reflect the current change.

The example below illustrates the steps at a conceptual level; job names, commands, and configuration syntax must be replaced with the implementation of the project's CI system:

```yaml
pipeline:
  checkout:
    revision: current_commit
    include_branch_history: true
  validate:
    - format_check
    - lint
    - build
    - tests_with_coverage_report
  inspect:
    - static_analysis_with_pull_request_metadata
    - publish_issues_and_metrics
    - evaluate_quality_gate
  result:
    - report_status_to_pull_request
```

CI needs to retain logs, test reports, and analysis results long enough for developers to investigate. When a job fails due to infrastructure—for instance, the dependency registry is unreachable—environment failures must be distinguished from code quality failures in the change. These two types of failures require different handling.

### 4.4. Pull Request Analysis and New Code Feedback

When a pull request is created or updated, the analysis system can compare the working branch against the target branch. Results are usually attached to the pull request as check statuses, metric summaries, or inline comments on the relevant lines of code.

Analyzing on new code helps the team focus on the impact of the current change. If a project already has a large amount of legacy code needing improvement, using the entire technical debt to block every pull request can make it hard for the team to move forward. A practical way to operate is to set strict conditions for new code while tracking overall quality through a separate improvement target.

The team needs to agree on how "new code" is defined. Depending on the tool, the reference baseline may be the target branch, a previous release version, or a configured time period. If members use different baselines, the same change can produce different metrics. This baseline should be documented and kept consistent across local analysis, pull request analysis, and CI.

### 4.5. Quality Gate Evaluation

A quality gate turns analysis results into a decision usable in the workflow. A gate typically includes conditions such as no new issues at specified severity levels, new code coverage meeting a threshold, new code duplication within limits, or a maintainability rating not exceeding a threshold.

Illustrative example of a policy for new code:

| Condition | Illustrative threshold | Meaning when failed |
| --- | --- | --- |
| New Blocker/Critical issues | None | Investigate and address the risk before merging. |
| Coverage on new code | 80% or higher | Add tests for uncovered important behaviors and branches. |
| Duplication on new code | No more than 3% | Review repeated logic and how responsibilities are organized. |
| Complexity of new functions | Per project threshold | Consider splitting branches, reducing nesting, or clarifying logic. |

The numbers above are only examples to explain how a gate works, not a universal standard for every project. The team needs to choose thresholds based on language, architecture, business risk, current test quality, and maintainability capacity. Thresholds that are too lenient will not produce useful feedback; thresholds that are too strict without a roadmap can lead members to look for ways to bypass checks.

Gate results should be clearly displayed in the pull request. When the gate fails, the change author needs to inspect which condition failed, which issues are involved, and which report provides the evidence. After fixing, push a new commit for CI to re-run. Do not manually mark a gate as passed without a documented exception reason and approval from an authorized person.

### 4.6. Review and Merge into the Main Branch

A quality gate is a technical condition, whereas code review evaluates aspects requiring human judgment: whether requirements were understood properly, whether the design is appropriate, whether naming is clear, whether tests verify the right behavior, and whether the change affects other components.

Before merging, teams typically verify:

- Required CI checks have completed successfully.
- The quality gate passes, or an exception has been approved per the workflow.
- Reviewers have examined the change and open comments have been addressed.
- The working branch is up to date with the target branch per team policy.
- There are no remaining conflicts or un-committed changes omitted from the merge commit.

After merging, CI on the main branch should continue to build and run appropriate checks. This confirms the actual integrated state, especially when multiple changes are merged close together or the pipeline differs between pull requests and the main branch.

## 5. Classifying Warnings to Choose the Right Action

Not every warning carries the same priority. When receiving analysis results, classify them by issue type, impact, detection confidence, and scope of affected code.

| Warning category | How to interpret | Appropriate action |
| --- | --- | --- |
| Bug or potential defect | A code pattern that may lead to incorrect behavior, runtime errors, or data inconsistency. | Reproduce or trace the relevant code path; prioritize fixing if it affects critical behavior. |
| Vulnerability | A finding related to an exploitable security weakness. | Assess the exploit path and affected data; address according to security risk level. |
| Code smell | A sign of code that is hard to understand, hard to maintain, or error-prone when modified. | Consider context; fix immediately if in new code and clearly beneficial. |
| Security hotspot | A location requiring expert review to determine whether an actual security risk exists. | Perform a security review and record an evidence-based conclusion. A hotspot does not automatically equal a vulnerability. |
| Possible false warning | The result does not accurately reflect the context or cannot be reproduced under the rule's conditions. | Check the rule and evidence; mark as false positive only with a clear technical reason. |

When handling an issue, read the rule description, inspect the code snippet and related data flow, and determine the actual impact. You can prioritize in order: security risks or critical bugs; defects affecting behavior; maintainability issues on new code; and finally low-impact warnings or legacy technical debt. Actual ordering must account for exposure and business consequences.

If the team decides to accept an issue, clearly record the rationale, accountable owner, acceptance scope, and review date where appropriate. Avoid bulk-closing warnings just to make the dashboard look clean. Ignoring findings without evidence undermines the value of the feedback system and makes it harder for reviewers to distinguish real risks from noise.

## 6. Example: A Pull Request Failing the Gate

Suppose a pull request adds fee calculation rules for orders. The CI build succeeds and existing tests pass, but the report shows new code coverage is 62%, duplication is 5.2%, and a new function has complexity above the internal threshold. There are no new Blocker or Critical issues.

The quality gate can still fail because coverage and duplication violate the team's policy. This result does not mean the entire change is wrong; it indicates the change does not yet meet agreed quality conditions. The developer should:

1. Open the coverage report to identify which fee calculation branches or edge cases lack tests.
2. Add tests verifying fee calculation results for key business cases, including both valid and invalid inputs.
3. Inspect the duplicated code blocks to determine whether they share the same meaning and should share a single function.
4. Review the high-complexity function; split processing by business responsibility if doing so makes control flow easier to understand.
5. Push the changes and let CI generate a new report. Reviewers verify both the fixes and the updated gate result.

After fixing, coverage may rise and duplication may drop. However, the goal is not to game metrics by adding meaningless assertions or creating forced abstractions. Reviewers still need to verify that tests reflect actual fee calculation requirements and that the new structure is easier to understand.

## 7. Maintaining the Feedback Loop After Merge

The feedback loop does not end when a pull request is merged. The team needs to monitor quality on the main branch to see whether integrated changes maintain the desired state. Reports over time can help detect declining coverage, rising duplication, or complexity concentrating in specific components.

Use data to choose concrete actions:

- If new code coverage is frequently low, review test design practices and mandatory conditions in the gate.
- If duplication increases in an area, identify repeated blocks sharing the same meaning before planning refactoring.
- If complexity concentrates in certain modules, review responsibility boundaries and how business logic is partitioned.
- If a rule produces too many unhelpful warnings, re-evaluate its parameters or scope in the quality profile, then communicate the change to the team.
- If severe issues keep slipping through, inspect the rules, pipeline, review quality, and how the gate is wired into merge policies.

Changing a quality profile or quality gate is also a process change. Trial it on an appropriate scope, explain the rationale, agree on when it takes effect, and monitor the impact. Increasing strictness alone without helping the team understand how to address warnings can add wait time without improving quality.

## 8. Common Operational Pitfalls

**Running analysis only after merge:** issues are detected late and require follow-up fix commits on the main branch. Move appropriate checks into pull requests so authors get feedback before integration.

**Different local and CI configurations:** developers see passing results locally while CI fails. Manage tool versions, rules, and parameters centrally; document the corresponding local execution steps.

**Missing coverage reports or using stale reports:** displayed metrics do not represent the commit being analyzed. Verify the report generation step, path, format, and association between the report and the current revision.

**Using legacy code thresholds to block every change:** a project with heavy technical debt may be unable to improve incrementally if every pull request must fix the entire history. Set clear policies for new code and track legacy debt under a separate plan.

**Treating a passing gate as proof of bug-free code:** a gate only checks configured rules and conditions. Code review, requirement-based testing, integration testing, and security practices remain essential.

**Ignoring warnings without documentation:** the team loses traceability for why risks were accepted. Record the reason, scope, and owner for exceptions; periodically review active exceptions.

## 9. Checklist for a Pull Request

Before submitting a pull request, the developer can self-check:

- [ ] The change has a clear scope and the commit message accurately describes its purpose.
- [ ] Formatter, lint, build, and relevant local tests have been run.
- [ ] New tests verify primary behavior and risky edge cases.
- [ ] The pull request describes the impact, testing approach, and points reviewers should focus on.
- [ ] CI has run on the exact commit; coverage and code analysis reports uploaded successfully.
- [ ] New issues have been triaged and addressed, or have an approved exception justification.
- [ ] The quality gate passes per project policy.
- [ ] Reviewers have examined the change and actionable comments have been resolved.

When these steps are executed consistently, each commit and pull request becomes a short feedback loop: changes produce evidence, evidence leads to decisions, and decisions point to the next action. As a result, code quality improves continuously right within the development flow from the developer's machine to the main branch.
