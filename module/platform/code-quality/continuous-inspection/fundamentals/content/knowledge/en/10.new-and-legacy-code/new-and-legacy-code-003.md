# Distinguishing Changed Code in a Pull Request from a Branch's New Code Period

Continuous Inspection typically evaluates quality on new code so teams can prevent new issues from arising without having to resolve all legacy technical debt at once. However, "changed code in a pull request" and "new code in a branch's New Code Period" are two different scoping mechanisms.

**Changed code in a pull request** is determined from the difference between the source branch and target branch of the pull request. This scope supports code review and decision-making for that specific pull request.

**New Code Period of a branch** is determined by a comparison baseline or time period configured for the branch. This scope supports tracking the quality of accumulated changes on the branch during that period.

The two scopes may share much of the same code, but they should not be assumed to be identical. Understanding the difference helps teams read analysis results, set Quality Gates, and explain why a pull request passes while a branch report may display different results.

## 1. The Two Concepts and Their Purposes

### Changed Code in a Pull Request

A pull request (PR) proposes merging changes from a source branch into a target branch. During PR analysis, the tool typically identifies new or modified code by comparing the source branch content against the target branch at the time of analysis.

This scope generally includes added or modified lines in the diff. Deleted lines no longer exist to measure coverage or analyze code in the same way as new lines; exact handling depends on the tool. A PR with multiple commits is still evaluated on the overall diff proposed by the PR, not just the latest commit.

The goal is to answer: **Do the proposed changes meet quality standards for review and merge?**

### New Code Period of a Branch

A New Code Period is the timeframe or comparison scope used to determine what counts as new code on a branch. The team configures this reference point in the analysis tool. When running branch analysis, the tool evaluates changes considered new relative to the selected baseline.

Depending on the tool, the New Code Period can be defined by a previous version, a specific analysis, a number of recent days, or a reference branch. This period may span multiple commits and multiple pull requests merged into the branch.

The goal is to answer: **Does the quality of accumulated changes on the branch since the baseline meet the team's standards?**

## 2. Direct Comparison

| Criterion | Changed Code in a Pull Request | New Code Period of a Branch |
|---|---|---|
| How it is determined | Comparing the PR's source branch against its target branch | Comparing against a configured baseline or time period |
| Scope | The diff the PR proposes to merge | Changes identified as new within the branch's period |
| Purpose | Feedback for authors and reviewers before merging | Tracking quality and trends of changes on a branch |
| Unit of work | One pull request | One branch within a New Code Period |
| Comparison point | Target branch at the time of PR analysis | Previous version, specific analysis, number of days, or reference branch depending on tool |
| Cumulative nature | Covers the entire current diff of the PR | Can accumulate changes from multiple commits or PRs |
| Common decision | Allow or block merge per PR policy | Evaluate branch quality status and release readiness |
| When scope changes | When the PR diff changes or the target branch updates | When the baseline, time period, or branch configuration changes |

A key distinction is that a PR has a specific target branch to compare against, whereas a branch's New Code Period depends on its configured baseline definition. A long-lived branch can contain many changes within its period; a new PR may contain a much smaller diff.

## 3. How Changed Code in a Pull Request Is Determined

A PR has a source branch and a target branch. The analysis tool needs both sides to determine the change scope.

Example:

- Target branch is main.
- Source branch is feature/order-search.
- The PR proposes adding an order lookup endpoint and modifying several shared functions.
- The tool compares the source branch content against the target branch to find code added or modified in the PR.

PR analysis results are typically associated with:

- Repository and pull request ID.
- Source branch and target branch.
- Source branch commit SHA being analyzed.
- Target branch version or commit used as the comparison baseline.
- Lines or issues identified as part of the changed code.

If the author pushes additional commits, the PR diff may change and analysis results must attach to the new commit. If the target branch changes, the system may require updating the source branch or re-running analysis depending on the platform's mechanism.

### A PR Diff Is Not Just the Last Commit

Suppose a PR has three commits:

1. Add lookup endpoint.
2. Add access permission checks.
3. Fix tests and handle not-found data cases.

When reviewing the PR, reviewers must evaluate the combined result after all three commits. The diff compared against the target branch reflects the state the PR proposes to merge. Looking only at the third commit would miss code added in the first two commits.

### Limitations to Know

- Results depend on the target branch and target commit used during analysis.
- Detection of new lines, modified lines, renamed files, or auto-generated files can vary between tools.
- Some metrics apply only to new code or new lines; not every metric can be derived directly from a diff.
- If PR analysis lacks SCM information or misidentifies the target branch, the change scope may be inaccurate.

Therefore, when a PR report looks unusual, verify the source branch, target branch, commit SHA, and SCM configuration before concluding that code quality has changed.

## 4. How a Branch's New Code Period Is Determined

A New Code Period needs a reference point to answer "new relative to when?". Common definitions include:

| Definition Method | Comparison Baseline | Meaning |
|---|---|---|
| Previous version | Previous version of the project | Tracks changes since the previously marked version |
| Specific analysis | A specific analysis run | Treats changes since the selected analysis as new |
| Number of days | A number of recent days | Views changes within the most recent configured timeframe |
| Reference branch | A reference branch, typically main | Compares the analyzed branch against the state of the reference branch |

Naming, feature support, and calculation details depend on the product. Consult your tool's documentation to see whether baselines apply at the project level or can be configured per branch.

### Previous Version

When a team marks a new version, changes after the previous version can be treated as new code in the next period. This suits teams with clear release cycles and consistent version management.

For example, a project releases version 2.4 and continues development. When marking version 2.5, the team can use the previous version milestone to track the quality of changes between the two releases.

### Specific Analysis

The team picks an analysis run as the baseline. Changes after that run are considered new. This fits when fixing a specific point to begin tracking, such as after completing a technical debt cleanup effort.

Record which analysis was chosen. If the baseline is changed without documentation, the same branch can suddenly show a different new code scope.

### Number of Days

The team sets a period, such as 30 days. Branch analysis examines changes falling within that recent period per the tool's calculation.

This fits continuously developing branches, though note that the time window shifts daily. A commit may count as new code today and leave the New Code Period once it exceeds the configured number of days.

### Reference Branch

The team chooses a branch as a reference point, usually main or a standard development branch. The tool determines the difference between the analyzed branch and the reference branch according to its rules.

This is useful for feature branches or long-lived branches needing comparison against the current state of the main branch. Ensure the reference branch stays updated and properly specified; if the reference branch changes, the comparison scope can also change.

## 5. Timeline Example: PR Diff and New Code Period Are Not the Same

Suppose the main branch has version 3.0 as its baseline. The release/3.1 branch receives several pull requests over a few weeks. The team configures the release branch's New Code Period by previous version.

~~~text
Time       ───────────────────────────────────────────────────────────────>

main:       [Version 3.0] ────────●──────────────●──────────────●
                                  │              │              │
release/3.1:                      └─ PR-A ───────┴─ PR-B ───────┴─ PR-C
                                      │              │              │
PR analysis:                      Diff PR-A      Diff PR-B      Diff PR-C

Branch analysis:
New Code Period = since Version 3.0
Scope = cumulative changes of PR-A + PR-B + PR-C
~~~ 

In this example:

- When analyzing PR-A, the tool focuses on PR-A's diff against the target branch.
- When analyzing PR-B, the tool focuses on PR-B's diff against the target branch.
- When analyzing the release/3.1 branch, the New Code Period may include changes from PR-A, PR-B, and PR-C combined since version 3.0.
- The branch report can display aggregated metrics or findings for the cumulative scope, while each PR has its own separate result.

The diagram only illustrates the relationship between the two scopes. Actual timing and calculation depend on the baseline, branch configuration, and the tool's analysis mechanism.

## 6. Why PR Results and Branch Results Can Differ

There are several common causes:

### Different Baselines

PRs normally compare against the target branch at analysis time. Branch analysis uses the configured New Code Definition. When the two reference points differ, the sets of code counted as new also differ.

### Different Cumulative Scopes

A PR report serves only one PR. A branch's New Code Period can contain many merged PRs and other commits within the period. An issue introduced in an earlier PR may still count within the branch's New Code Period.

### Different Analysis Times

PRs are typically analyzed before merging. Branch analysis usually runs after commits land on the branch. Between the two runs, source code, reference branches, baselines, or configuration may have changed.

### Different Metric Calculation Rules

Some metrics are calculated on new lines, some on the overall scope, and some aggregated by issue or file. Tools may show the same metric name while applying different scopes to PR and branch analyses.

### Missing Data or SCM Configuration Issues

If coverage reports are not generated, the scanner cannot read reports, or branch info is inaccurate, results may be missing or unexpected. A "no data" state should never automatically be interpreted as 0 or as passing.

When comparing two reports, first check the commit SHA, target/reference branch, baseline, analysis timestamp, metric scope, and input data.

## 7. Impact on Coverage, Duplication, and Findings

Choosing the right scope directly affects how metrics are interpreted in Continuous Inspection.

| Metric | In PR Analysis | In a Branch's New Code Period |
|---|---|---|
| Coverage | Typically reflects coverage of new code in the PR, based on imported test reports | Reflects coverage of new code in the branch period per the tool's calculation |
| Duplication | Finds duplicated code within the PR's change scope | Aggregates duplication within the branch period's new code scope |
| Bugs / Vulnerabilities | Displays findings tied to new or changed code in the PR | Tracks findings within the branch's new code scope |
| Code smells | Helps the author address maintainability issues arising from the PR | Tracks maintainability issues accumulated during the period |
| Complexity | May focus on modified functions or code if supported by the tool | May reflect new components in the period, depending on metric and scope |

Not every tool supports every metric identically for both PR and branch analysis. Read the metric definitions and specific integration documentation.

### Coverage Example

A PR adds a new fee-calculation function. Unit tests run and produce a coverage report for the PR commit. PR analysis evaluates coverage on the relevant new code. If coverage meets the threshold, the PR's coverage condition can pass.

After multiple PRs merge into the release branch, branch analysis evaluates coverage across all new code since the baseline. If another PR in the same period lacked tests, the branch period's coverage may be lower even though the current PR passed.

### Duplication Example

A PR adds a duplicated block of logic. PR analysis may flag duplication in the diff. After merging, branch analysis continues counting that code in the New Code Period. If multiple PRs add duplicated logic, the branch report makes the cumulative trend clearer.

### Findings Example

A vulnerability is introduced in a PR and fixed before merging. If re-analysis on the new commit shows the finding is gone, the PR can pass. If another vulnerability remains from an earlier PR in the same period, branch analysis can still report that finding within the New Code Period.

## 8. Relationship to Quality Gates

Quality Gates can apply to PR analysis or branch analysis results, but conditions and scopes must match each workflow's goal.

### Pull Request Gate

The goal is feedback on changes pending merge. Conditions can focus on:

- Introducing no new vulnerabilities at blocking severity.
- Introducing no new critical bugs.
- Meeting the target coverage on new code in the PR.
- Keeping new duplication within limits.
- Passing other mandatory repository checks.

A PR gate tells the author what must be fixed before merging. Conditions should focus on changes the PR is responsible for.

### Branch Gate

The goal is monitoring the quality of accumulated changes on a branch. Conditions can apply to the configured New Code Period, such as:

- New code coverage since baseline meets the target.
- No new severe vulnerabilities in the period.
- Duplication on new code does not exceed the threshold.
- No additional bugs at blocking severity.

A branch gate helps the team monitor the health of a development or release branch. It can run post-merge or on a schedule depending on the pipeline.

### Avoiding Misuse of Gate Results

A passing PR does not mean the entire branch is passing. Conversely, a failing branch gate does not necessarily mean the latest PR caused all the issues. Check the findings list, new code scope, and associated commits before assigning responsibility.

## 9. Choosing the Right New Code Definition

No single baseline fits every branch. Choose according to how the team develops and releases:

| Context | Potentially Suitable Definition | Reason |
|---|---|---|
| Project with clear release versions | Previous version | Tracks changes between versions |
| Adopting a Quality Gate after a major cleanup | Specific analysis | Fixes a new reference point to measure changes from that time |
| Continuously developed branch, frequent releases | Number of days | Focuses on changes within a recent timeframe |
| Feature or long-lived branch needing comparison with main | Reference branch | Measures differences relative to the canonical branch |

When choosing a baseline, answer:

1. Which branch is the canonical branch?
2. Who has permission to change the baseline?
3. When is the baseline updated?
4. Do release branches follow the same rules as main?
5. If the reference branch is renamed or missing, how does the tool behave?
6. How do reviewers know which baseline a report is using?

Baselines should be managed as part of quality configuration. Changing a baseline can alter new code volume, metrics, and findings even when not a single line of code changed in the current commit.

## 10. Workflow Combining PR Analysis and Branch Analysis

A typical implementation flow:

1. A developer creates a branch and makes changes.
2. When opening or updating a PR, CI builds, tests, and runs PR analysis against the target branch.
3. PR results show findings and Quality Gate conditions on the changed code.
4. The author fixes issues, pushes new commits, and the pipeline re-runs.
5. Once the PR passes conditions and is merged, the target branch receives the new commits.
6. Branch analysis runs on the target branch according to the configured New Code Period.
7. The team monitors cumulative metrics and findings in the period; remaining issues are assigned for resolution.
8. Upon release or baseline milestone, the team updates the version or reference point per policy.

~~~mermaid
flowchart TD
    A["Create branch and write code"] --> B["Open / update Pull Request"]
    B --> C["PR analysis: diff against target branch"]
    C --> D{"PR Quality Gate passed?"}
    D -->|No| E["Fix code and push commit"]
    E --> C
    D -->|Yes| F["Review and merge"]
    F --> G["Branch analysis on target branch"]
    G --> H["Evaluate New Code Period against baseline"]
    H --> I["Track cumulative metrics and findings"]
    I --> J["Improve / update baseline per policy"]
~~~

This flow shows how PR analysis and branch analysis complement each other: PRs support merge decisions for a specific change; branch analysis tracks cumulative branch health over time.

## 11. Common Mistakes When Defining New Code

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming PR diff and New Code Period are identical | Misreading scope or misassigning blame | Check the PR's target branch and the branch's baseline |
| Choosing the wrong reference branch | New code scope is too broad or too narrow | Verify the main branch and reference branch configuration |
| Changing baseline without logging it | Metrics shift unexpectedly between runs | Manage permissions, rationale, and baseline update history |
| Not updating the PR after target branch changes | PR results rely on an outdated reference point | Sync the branch and re-run analysis per repository policy |
| Comparing reports from different commits | False conclusions about change quality | Check SHA and timestamp of each run |
| Using overall metrics to judge a PR | Legacy issues are blamed on new changes | Read the exact scope of each metric and report |
| Missing coverage data | Gate may fail to reflect test quality | Verify test jobs, reports, and import paths |
| Day-based period passes unnoticed | Some changes drop out of new code scope | Note timeframe and baseline policy when reading trends |

## 12. Checklist for Reviewing New Code Scope

- [ ] Correct source branch and target branch of the pull request are confirmed.
- [ ] PR analysis is linked to the exact commit SHA and pull request ID.
- [ ] Understood which diff lines the tool treats as new or changed code.
- [ ] New Code Definition of the analyzed branch is identified.
- [ ] Known whether the baseline is previous version, specific analysis, number of days, or reference branch.
- [ ] Understood that a New Code Period may contain changes from multiple commits or pull requests.
- [ ] Scopes of the PR gate and branch gate are distinguished.
- [ ] Coverage, duplication, and finding metrics are read in the right scope.
- [ ] Cumulative branch issues are not blamed on the latest PR without evidence.
- [ ] Every baseline change has a reason, owner, and history.
- [ ] When results look abnormal, commit, target/reference branch, timing, and input data have been checked.

## Conclusion

Changed code in a pull request is determined from the diff between source and target branches, supporting review and merge decisions for a specific change. A branch's New Code Period is determined by a configured baseline or time period and can cover cumulative changes across multiple commits and pull requests.

When teams clearly distinguish the two scopes, they can read reports accurately, set appropriate Quality Gates, and avoid misattributing blame to a single pull request. PR analysis helps prevent issues right where changes are proposed; branch analysis tracks new code quality over time and supports evidence-based continuous improvement.
