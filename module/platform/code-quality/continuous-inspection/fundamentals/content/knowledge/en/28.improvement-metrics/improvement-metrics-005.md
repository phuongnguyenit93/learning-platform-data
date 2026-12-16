# Observing Trends in Coverage, Duplication, and Change Hotspots

Continuous Inspection generates multiple metrics on every analysis run. A snapshot shows the state at a single commit; a series of snapshots helps teams recognize whether quality is improving, degrading, or merely fluctuating due to measurement scope changes. To evaluate meaningful improvement, observe at least three signal groups: **test coverage**, **code duplication**, and **change hotspots**.

These three signal groups complement one another. Coverage indicates how much measurable code has been executed by tests. Duplication shows whether repeated code blocks are accumulating or being reduced. Change hotspots combine change frequency, churn, and risk signals such as complexity, bugs, or missing tests to pinpoint areas needing attention. No single metric alone proves code is good or bad; the value lies in trends, scope, and accompanying evidence.

Trend reporting is trustworthy only when measurements are comparable: consistent metric definitions, scope, baseline, exclusion rules, and data collection methods. If any of these factors change, dashboards must annotate the change point and explain its impact rather than connecting numbers into a seemingly continuous trend line.

## 1. Purpose of observing trends

Observing trends helps teams answer management and technical questions:

- Is new code coverage remaining at the desired level across pull requests?
- Is overall coverage improving thanks to added tests or changes in the denominator?
- Is new duplication rising in frequently edited modules?
- Which files are both complex and frequently modified?
- Which areas have high churn and frequently generate defects or findings?
- Did a recent refactoring reduce risk or merely shift metrics?
- Where should the team invest first in writing tests, reducing duplication, or splitting modules?

Trends can inform multiple decisions:

| Decision | Signals to observe |
|---|---|
| Improve tests | New code coverage, uncovered branches, test failures |
| Reduce duplication | Rate and count of duplicate blocks, new duplication locations, owning modules |
| Refactor hotspots | Change frequency, churn, complexity, defect history |
| Select backlog | Risk, change frequency, remediation cost |
| Evaluate Quality Gate | Metrics for the exact New Code scope and commit |
| Evaluate improvement effectiveness | Before/after trends with the same definitions and same scope |

The goal is not to build a dashboard full of chart lines. The goal is to spot where investigation is needed, define verifiable actions, and track whether those actions improve outcomes.

## 2. Distinguishing snapshot, trend, and scope

These three concepts must be read together:

| Concept | Meaning | Example |
|---|---|---|
| Snapshot | Result from a single analysis run | Coverage of commit A is 78% |
| Trend | Sequence of results across multiple analysis runs | New code coverage rose from 72% to 84% over six weeks |
| Scope | Set of code and conditions included in measurement | Branch main, New Code since release 2.4, Java source |

A snapshot cannot prove improvement on its own. A trend without scope is easily misleading. A shifting scope can cause a metric to rise or fall without a corresponding change in code quality.

Each data point should be tagged with:

- Repository/project and module.
- Branch or pull request.
- Analyzed commit SHA.
- Source/target SHA and merge-base if a PR.
- Analysis ID and timestamp.
- Metric definition and unit.
- New Code Definition or baseline.
- Scanner, plugin, and Quality Profile versions.
- Exclusions/inclusions.
- Input reports and data completeness status.

If a dashboard stores only dates and metric values, teams will struggle to explain why numbers changed or reproduce past results.

## 3. Measuring coverage within the right scope

Coverage is the proportion of measurable code executed by tests. Depending on the tool and language, the metric may be line coverage, statement coverage, branch coverage, or condition coverage. Do not treat these types as the same metric.

A simple representation of line coverage:

~~~text
Line coverage =
  Executable lines covered by tests
  / Executable lines eligible for coverage
  * 100%
~~~

Example: 760 executable lines covered out of 1,000 eligible lines yields 76% line coverage.

Branch coverage answers a different question: whether decision branches were executed. A line can be executed while only one branch of a conditional is tested. Thus, high line coverage does not necessarily mean important logic cases were tested.

### Common coverage types

| Metric | Question |
|---|---|
| Line coverage | Which executable lines of code ran? |
| Statement coverage | Which statements were executed? |
| Branch coverage | Were conditional branches traversed? |
| Condition coverage | Did boolean sub-expressions take the required values? |
| New Code coverage | Is code considered new under the baseline tested? |
| Overall coverage | Is all eligible code in scope tested? |

Names and calculation details vary across tools. Reports must specify the coverage type used and the report generation source.

### New Code and Overall must be displayed separately

- **New Code coverage** focuses on new code according to the New Code Definition or PR scope supported by the tool.
- **Overall coverage** is calculated across all eligible code in the project or branch.

For example, Overall coverage may be 68% because the project has much untested legacy code, while New Code coverage reaches 90%. This can signal that the team is preventing new test debt from accumulating. Conversely, Overall coverage of 90% with New Code coverage of only 55% suggests recent changes may be eroding testing discipline.

Do not merge both metrics into a single number. Each answers a different question.

## 4. Reading coverage trends over time

Coverage trends should be observed at multiple levels:

- Per commit or pull request for change-level feedback.
- Weekly or per sprint to see team testing discipline.
- Per release to compare release milestones.
- Per module to identify low-coverage areas.
- By coverage type to see whether line coverage rises while branch coverage also improves.

Example:

| Week | New Code coverage | Overall coverage | Notes |
|---|---:|---:|---|
| W1 | 72% | 64% | Pilot baseline |
| W2 | 76% | 65% | Added tests for new flow |
| W3 | 81% | 66% | Added tests in Order module |
| W4 | 84% | 67% | Refactored and added regression tests |
| W5 | 79% | 67% | One large PR lacked tests for error branches |
| W6 | 86% | 68% | Added tests following W5 findings |

The illustrative table shows New Code coverage fluctuates per change. Overall coverage rises more slowly due to a larger denominator and legacy code remaining in scope.

When coverage drops, do not rush to ask the team to add tests just to restore the percentage. Check:

1. How many coverable lines were added?
2. Does the report match the right commit and test run?
3. Which new files or directories entered scope?
4. Were exclusions or source mappings changed?
5. Do uncovered branches represent critical behavior?
6. Do new tests have assertions verifying behavior, or merely execute lines?

Coverage rising due to genuine tests is a better signal than coverage rising by removing files from the denominator.

## 5. Avoiding misinterpretation of coverage

Coverage is evidence that tests executed code; it does not by itself measure assertion quality or how thoroughly behaviors are verified.

Common misleading cases:

- Tests run through lines without asserting outcomes.
- Tests cover only the happy path, skipping error branches.
- Excessive mocking prevents tests from verifying real integration.
- Reports are missing files or mismatch commits.
- Incorrect source mapping prevents lines from being counted.
- Generated code or test code is mistakenly included in scope.
- Exclusions suddenly shrink the denominator.
- Line coverage is compared against branch coverage.

Read coverage alongside test quality, branch coverage, defect escape, mutation testing if available, and critical business flows. Never use a single percentage threshold as sole proof that a module is safe.

### Example of coverage rising while tests remain weak

A test calls `calculateDiscount()` and executes every line, yet contains no assertion on the discount value. Line coverage rises, yet the test fails to catch when the formula breaks.

Therefore, when reviewing coverage improvements, sample new tests and verify:

- Do tests have clear assertions?
- Do they verify outcomes or critical side effects?
- Do they cover boundary conditions and error branches?
- Are tests stable, independent, and reproducible?

## 6. Measuring duplication consistently

Duplication measures the degree of repeated code blocks according to tool algorithms. Tools may identify duplicate blocks or duplicated lines based on tokens, structure, or specific rules.

A conceptual ratio model:

~~~text
Duplication density =
  Duplicated lines
  / Eligible lines in scope
  * 100%
~~~

This is an intuitive explanation; tools may use different formulas, block thresholds, and denominators. When comparing trends, use the same definition and version, or explicitly note changes.

### Duplication metrics to distinguish

| Metric | Meaning |
|---|---|
| Duplicated lines | Number of lines belonging to duplicated blocks per tool definition |
| Duplicated blocks | Number of groups/blocks identified as duplicates |
| Duplication density | Ratio of duplicated lines to eligible lines |
| New Code duplication | Duplication within new code |
| Overall duplication | Duplication across the entire scope |

A low percentage does not always mean no problem exists. A small duplicated snippet inside security or billing logic may matter far more than large duplication in static display code.

### Not every similar snippet should be merged

Two syntactically similar code blocks may represent two distinct business rules. Before refactoring, verify:

- Do they share the same meaning and same reason to change?
- Do they share the same invariants and error conditions?
- Is one likely to evolve independently?
- Would a shared abstraction increase coupling?
- Can tests be written to preserve each case's behavior?

The goal is reducing meaningful duplication, not driving percentages down at all costs.

## 7. Observing duplication trends

Track both New Code and Overall duplication:

| Release | New Code duplication | Overall duplication | Event |
|---|---:|---:|---|
| R1 | 4.8% | 8.2% | Baseline |
| R2 | 3.9% | 8.0% | Refactored Invoice module |
| R3 | 2.7% | 7.9% | Added PR duplication review rule |
| R4 | 4.1% | 7.9% | New PR copied validation logic |
| R5 | 2.4% | 7.6% | Extracted shared logic with tests |

Overall duplication changes slowly because it contains accumulated code. New Code duplication responds faster to recent coding habits.

When duplication rises, drill down to the specific blocks and commits that introduced it. Verify scope, file types, generated code, and detection algorithms before requesting refactors. When duplication drops, check whether code was properly extracted or merely excluded from analysis.

### Distinguishing genuine duplication reduction from scope changes

Duplication can drop when:

- Duplicated blocks are consolidated or removed.
- Files are deleted from the repository.
- Files are excluded from scope via exclusions.
- The eligible lines denominator grows.
- The scanner or detection algorithm changes.
- A module is split out of the reported project.

Only the first case reliably demonstrates removal of code repetition. Document the remaining cases so trends do not give a false impression of improvement.

## 8. What is a change hotspot?

A change hotspot is a file, module, or code region that changes frequently and may accumulate risk. A hotspot is not necessarily bad code; it is a place worth investigating due to frequent changes, blast radius, or high maintenance cost.

Common signals:

- **Change frequency:** number of times a file/module changes within a time window.
- **Churn:** total lines added, modified, or deleted.
- **Complexity:** complexity of functions or modules.
- **Defect history:** number of related bugs or incidents.
- **Test coverage:** testing level of the code area.
- **Dependency centrality:** number of components depending on the area.
- **Ownership concentration:** degree of reliance on one team or a small set of maintainers, used at team level and never to rank individuals.

There is no single hotspot formula for every organization. Start by combining change frequency/churn with complexity and defect history, then calibrate to system characteristics.

### Why churn alone is insufficient

A file may change often because it is actively maintained and well tested. A rarely modified file may be critical yet stable. Therefore:

- High churn does not automatically prove code smells.
- High complexity does not automatically prove a module is buggy.
- Low coverage does not automatically prove defects exist.
- A single bug does not automatically make a file a long-term hotspot.

Hotspots are valuable when multiple signals converge on a code region and are backed by verification context.

## 9. Calculating change frequency and churn

A simple way to measure change frequency is counting commits touching a file within a time window. Churn can sum lines added and deleted over the same window.

Example with Git:

~~~bash
# Count commits touching a file within a time range
git log --since="90 days ago" --format="%H" -- path/to/OrderService.java

# View added/deleted line stats per file
git log --since="90 days ago" --numstat -- path/to/OrderService.java
~~~

These commands are only a starting point. Note:

- Merge commits can cause change counts to vary depending on counting options.
- Rename detection affects linking history to files.
- Force pushes or shallow clones can lose history.
- Churn does not distinguish good changes, bad changes, or formatting-only edits.
- One large commit can create high churn even if it is only generated code.
- Windows of 30, 90, or 180 days yield different perspectives.

Choose a window matching release cadence and apply it consistently. You can aggregate weekly or per sprint while annotating large migrations or reformatting passes.

## 10. Combining hotspots with complexity and defect history

An analysis table can rank code areas across multiple dimensions:

| Module/file | Change frequency | Churn | Complexity | Coverage | Defect history |
|---|---:|---:|---:|---:|---:|
| OrderService | High | High | High | 58% | Many |
| TaxPolicy | Medium | Low | High | 82% | Few |
| ReportFormatter | High | Medium | Low | 91% | Few |
| LegacyImporter | Low | High in bursts | High | 35% | Medium |

Suggested interpretation from the illustrative table:

- OrderService is a clear hotspot candidate due to frequent changes, high churn, high complexity, low coverage, and defect history.
- TaxPolicy is complex yet changes rarely with few bugs; monitor it, perhaps not immediate refactoring priority.
- ReportFormatter changes frequently yet has low complexity and high coverage; maintaining tests may suffice.
- LegacyImporter has low coverage and high complexity yet changes in bursts; priority depends on criticality and migration plans.

Do not use a single composite score without inspecting components. If scoring is needed, publish normalization rules, weights, and limits; allow reviewers to drill down into each signal.

## 11. Identifying hotspots by time window

Hotspots shift over time. A file can be a hotspot during a major release and stabilize afterward. Thus, dashboards should support multiple windows:

- 30 days: reflects recent changes.
- 90 days: balances short-term shifts and trends.
- 180 days or one year: offers a longer view of stable or legacy modules.

Do not compare absolute churn across windows of different lengths. You can normalize by days, commits, or change counts, provided formulas are clearly stated.

Also observe hotspot trajectories:

- Newly emerging hotspots.
- Hotspots persisting across multiple periods.
- Hotspots declining after remediation.
- Hotspots shifting to another module.
- Hotspots spiking after architectural changes or releases.

A hotspot with declining churn has not necessarily improved. The team might have stopped touching the module out of fear of difficult code. Check defects, incidents, and roadmaps as well.

## 12. Building a three-signal dashboard

A useful dashboard can have three areas:

### Coverage

- New Code coverage weekly/per release.
- Overall coverage monthly/per release.
- Branch coverage for critical modules.
- List of modules with low or rapidly dropping coverage.
- Report freshness and data status.

### Duplication

- New Code duplication trend.
- Overall duplication trend.
- New blocks introduced per PR.
- Modules with high duplicated lines.
- Addressed blocks and post-remediation status.

### Change hotspots

- Top modules/files by change frequency and churn.
- Complexity in frequently changed regions.
- Coverage and defect history at hotspots.
- New or multi-period persistent hotspots.
- Owners/modules and linked remediation tickets.

Dashboards need filters for repository, branch, module, language, release, and time. Clicking an anomaly should navigate to the underlying commits, PRs, findings, or original reports.

### Dashboards do not replace investigation

Dashboards highlight where to look; they do not automatically provide root causes. For instance, dropping coverage might stem from missing tests, scope changes, or broken reports. Rising duplication might stem from copied code or a shrinking denominator. Spiking hotspots might stem from major migrations or recurring defects. Always verify evidence before choosing actions.

## 13. Maintaining comparability across measurements

A trend is meaningful when data points rest on compatible foundations. Record changes to:

- Scanner or plugin versions.
- Quality Profiles and rule parameters.
- Metric definitions.
- Baselines/New Code Definitions.
- Include/exclude patterns.
- Branch or project scope.
- Source mappings and coverage collectors.
- Duplication algorithms and file eligibility.
- Git history depth and rename detection.
- Time windows used for change frequency/churn.

If any of these factors change, annotate the point on the dashboard. When impacts are large, start a new baseline series or run side-by-side comparisons on the same commit using old and new configurations.

### Do not connect points from different scopes

For instance, PR coverage cannot be stitched directly onto branch Overall coverage as a single series. Similarly, New Code duplication cannot be compared directly to Overall duplication without distinguishing scope. Per-file change frequency cannot be compared directly to per-module churn without proper aggregation.

## 14. Checking data completeness and freshness

A data point should enter a trend only when its completeness is known.

Distinguish:

| Status | Meaning |
|---|---|
| Complete | Required steps and reports are present |
| Partial | Some data exists, but components are missing |
| Pending | Analysis or report ingestion is not finished |
| Failed | Collection or analysis step errored |
| Stale | Results belong to an older commit or configuration |
| No data | No data available to calculate |
| Not applicable | Metric does not apply to that scope |

Never display No data as 0%. A missing coverage report does not mean 0% coverage. A skipped scanner does not mean zero findings. A stale result does not represent current HEAD.

For coverage, verify reports belong to the exact commit and test run. For duplication, verify analysis scope and file exclusions. For hotspots, verify Git history depth is sufficient and file rename history is intact.

## 15. Reading relationships across the three signals

These three metrics are most valuable when read together.

| Coverage | Duplication | Hotspot | Initial interpretation |
|---|---|---|---|
| Falling | Rising | Rising | Frequently changing area lacks tests and may be copying logic; investigate early |
| Rising | Falling | Falling | Likely genuine improvement if scope and test quality remain stable |
| High | High | High | Tests may cover code, yet duplication and change risk persist |
| Low | Low | Low | Likely rarely changed code; priority depends on criticality |
| High | Low | High | Code is tested yet changing constantly; check defects and complexity |
| Low | High | Medium | May need tests added before refactoring duplicated blocks |

These are investigation prompts, not automatic conclusions. For example, high coverage, low duplication, and high hotspot activity may reflect an actively developed, well-controlled module. Examine defect history, complexity, architecture, and business goals.

## 16. Example of investigating a real hotspot

Suppose OrderService shows these signals over 90 days:

- 42 commits modifying it.
- 1,200 lines added and 900 lines deleted.
- Cognitive complexity of several functions is high.
- New Code coverage dropped from 84% to 61%.
- New duplication rose from 2.2% to 5.1%.
- Multiple defects reported in the pricing calculation flow.

Investigation approach:

1. Identify the files/functions with the highest churn and complexity.
2. Group commits by business change, not merely line counts.
3. Read defects and incidents to find recurring causes.
4. Inspect existing tests and uncovered branches.
5. Verify whether duplicate blocks share the same business rules.
6. Map dependencies for callers and related modules.
7. Pick a small change that lowers risk without full-scale refactoring.
8. Add characterization tests before altering structure.
9. Monitor coverage, duplication, and defects post-remediation.
10. Re-evaluate the hotspot after several change cycles.

Do not plan work solely to reduce churn or complexity. Actions must address concrete issues such as missing tests on pricing branches, copied validation logic, or functions holding too many responsibilities.

## 17. Turning trends into improvement actions

A signal should lead to a verifiable action:

| Observation | Action to try | Post-action evidence |
|---|---|---|
| New Code coverage drops | Add tests for new branches and edge cases | Coverage reports and assertion reviews |
| Overall coverage low while New Code is stable | Build test backlog for high-risk legacy modules | Per-module coverage trends |
| New Code duplication rises | Review duplicate blocks in PRs and extract logic when semantically shared | Duplication trends and regression tests |
| Hotspot has high complexity and repeat defects | Refactor with protective tests, split responsibilities | Complexity, defect recurrence, and cycle time |
| Hotspot has high churn but few bugs and good coverage | Maintain observation; do not refactor solely due to churn | Stable trends across periods |
| Metrics shift abnormally after config update | Check scope, baseline, and reports before touching code | Same-commit/config comparison |

Each action should have an owner, scope, review deadline, and verification criteria. Simply creating a "increase coverage" ticket without specifying which module or behavior needs testing leaves the team unsure what problem was solved.

## 18. Measuring remediation effectiveness

After addressing a hotspot or duplication, inspect both technical outcomes and operational impact.

Metrics to monitor:

- Before/after new code coverage.
- Duplication density within the exact scope.
- Complexity of refactored functions.
- Defect recurrence in the code area.
- Change frequency and churn after several cycles.
- Review time and cycle time.
- Regression test failures.
- New finding counts and old finding statuses.

Do not demand that all metrics improve immediately. Refactoring may temporarily spike churn as multiple files change. Coverage may dip short-term when new code lands before tests complete. Duplication may rise temporarily when migrations keep old and new implementations side by side. Annotate events and evaluate at the right timing.

### Use controlled before/after comparisons

When comparing before and after remediation:

1. Use the same scope/module, or state scope changes clearly.
2. Record before and after commits.
3. Keep metric definitions and scanner versions consistent.
4. Verify input reports.
5. Record baseline or exclusion changes.
6. Wait through sufficient activity to observe defect and change patterns.
7. Read both quantitative results and qualitative reviews.

## 19. Avoid turning metrics into behavior-distorting targets

If teams are judged solely by coverage or finding counts, they may optimize numbers instead of actual quality.

Behaviors to avoid:

- Writing tests just to execute lines without assertions.
- Excluding hard-to-test files to boost coverage.
- Splitting or moving code merely to lower duplication within one scope.
- Reducing commit counts by bundling huge changes, making reviews harder.
- Avoiding fixing hotspots out of fear of increasing churn.
- Disabling rules to lower finding counts.
- Ranking developers by churn or defect counts.

Use metrics to ask questions and help teams improve systems. Never use churn or hotspot scores to rank individuals. Ownership exists to locate people who understand modules and coordinate work, not to assign blame from charts.

## 20. Establishing a trend review cadence

A simple cadence:

| Cadence | Participants | Focus |
|---|---|---|
| Every PR | Developer, reviewer | New Code coverage, duplication, and findings in diff |
| Weekly | Tech lead, module owner | New hotspots, abnormal metric drops, and remediation backlog |
| Every sprint | Development team | Pick a few improvement actions, review previous cycle outcomes |
| Every release | Engineering/quality owner | Overall trends, baselines, gates, and risk hotspots |
| Quarterly | Architecture/quality group | Long-term shifts, legacy modules, and investment effectiveness |

Not every chart needs a dedicated meeting. Reviews can be integrated into existing technical cadences. What matters is having a designated person or group accountable for inspecting anomalies and turning them into action.

## 21. Checklist for observing coverage, duplication, and hotspot trends

- [ ] Coverage is distinguished by line/branch/condition and New Code/Overall.
- [ ] Coverage reports match the right commit and test run.
- [ ] Denominators, source mappings, and exclusions are verified.
- [ ] New tests contain assertions verifying important behavior.
- [ ] Duplication uses consistent algorithms, scope, and definitions across periods.
- [ ] New Code duplication and Overall duplication are displayed separately.
- [ ] Duplicate blocks are reviewed semantically prior to refactoring.
- [ ] Change frequency and churn use consistent time windows.
- [ ] Git history is deep enough and handles file renames properly.
- [ ] Hotspots are combined with complexity, coverage, and defect history.
- [ ] High churn is not treated as automatic proof of bad code.
- [ ] Baseline, scanner, profile, and scope changes are annotated on trends.
- [ ] Partial, Pending, Failed, Stale, and No data are distinguished.
- [ ] Dashboards allow drilling down to module, file, commit, and finding.
- [ ] Every remediation action has an owner and verification criteria.
- [ ] Before/after comparisons use consistent definitions and comparable scope.
- [ ] Metrics are not used to rank individuals or incentivize gaming.

## Conclusion

Observing trends in coverage, duplication, and change hotspots helps teams understand where code quality is shifting and why action is needed. Coverage reflects how much eligible code tests execute; duplication shows repetition levels per scanner definitions; change hotspots combine change frequency, churn, complexity, and bug history to locate areas needing investigation.

For trends to be trustworthy, keep scope, baselines, metric definitions, and input data consistent while annotating any configuration changes. Never rely on a single percentage or hotspot score to judge quality; drill down to tests, duplicate blocks, commits, and defect evidence. When every anomaly drives an owned action that is re-measured post-remediation, metrics become an engine for learning and continuous improvement rather than mere numbers on a dashboard.
