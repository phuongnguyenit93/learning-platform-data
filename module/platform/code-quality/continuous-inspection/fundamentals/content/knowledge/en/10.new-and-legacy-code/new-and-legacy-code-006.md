# Evaluating New Code and Monitoring Overall System Health

## 1. Two Perspectives Needed in Continuous Inspection

Continuous code quality inspection must serve two parallel goals:

- **Evaluating new code:** determining whether changes in a commit or pull request (PR) meet quality standards before being integrated.
- **Monitoring overall system health:** understanding the current quality of the repository and running modules, identifying accumulated technical debt, and tracking risk reduction over time.

The two goals are related but answer different questions. PRs usually have a small scope, clear author, and clear timestamp; results must arrive fast enough to support review and merge decisions. System-wide reports have a broader scope, showing trends across modules, teams, and releases.

If you only evaluate new code, the team may stop quality debt from growing while overlooking old issues in critical modules. If you only look at overall numbers, improvements or regressions from a specific PR can be drowned out by historical code volume. A sound workflow combines per-change control with long-term tracking of the entire software asset.

## 2. Evaluating New Code in Commits and Pull Requests

### 2.1. Goals of New Code Evaluation

New code evaluation helps answer:

- Does the change introduce significant new bugs, vulnerabilities, or code smells?
- Is the new logic tested at an appropriate level?
- Does the change raise duplication or complexity beyond acceptable limits?
- Have new warnings been triaged and assigned for resolution?
- Do analysis results belong to the exact commit and PR scope?

The goal is not to make every number in a PR look pretty. The goal is to catch problems introduced by the current change early, give reviewers evidence to decide, and prevent quality from degrading with each merge.

### 2.2. Evaluating Within the Exact Change Scope

A PR might edit a few lines in an old module, add new files, or change build configuration. You must accurately determine what counts as new code per the baseline and how the platform computes diffs.

Before reading results, check:

- Are project, branch, pull request, and commit SHA accurate?
- Is the target branch or reference branch accurately determined?
- Does CI have enough Git history to compute the merge base?
- Were any files needing inspection accidentally excluded?
- Were test reports and coverage generated from the exact commit?
- Do the analysis results belong to the current run?

If the baseline is wrong, new-code numbers may not reflect the PR. Do not ask authors to change code based on results whose analysis scope is not yet reliable.

### 2.3. Evidence to Inspect in a PR

| Evidence Group | Questions During Review |
|---|---|
| Bugs and reliability findings | Are there code patterns that could cause incorrect behavior or runtime errors? |
| Security findings | Are there data flows, permissions, or sensitive operations needing verification? |
| Coverage and test reports | Is new logic executed and verified with appropriate assertions? |
| Duplication | Did the PR add duplicated code that could have been avoided? |
| Complexity | Are there new branches or responsibilities making logic hard to understand or test? |
| Build and dependencies | Did the change introduce risky dependencies, config, or compatibility issues? |
| Review context | Do warnings relate to the change and business requirements? |

Every evidence source has limits. High coverage does not prove good assertions; low duplication does not prove sound abstraction; zero findings does not prove zero bugs. Combine these signals with code review and testing proportional to the impact of the change.

## 3. Monitoring Overall System Health

### 3.1. System Health Is a Composite Picture

Overall system health reflects the state of source code and related components across the tracked repository or project portfolio. It can encompass:

- Reliability: bugs, latent defects, and issues that could cause outages.
- Security: vulnerabilities, security hotspots, risky dependencies, and secret exposures.
- Maintainability: code smells, complexity, duplication, and technical debt.
- Testability: coverage, test stability, and untested areas.
- Currency: unsupported dependencies, runtimes, frameworks, and tools.
- Ownership: whether modules have clear owners, documentation, and handling workflows.

No single metric fully represents system health. Teams must combine technical measures with architectural context, business criticality, change frequency, and operational data.

### 3.2. Looking by Project, Module, and Component

Repository-wide issue totals can hide where risks concentrate. Analyze across multiple dimensions:

- Project or repository.
- Module, package, or service.
- Language and component type.
- Owning team or responsible group.
- Environment or service criticality.
- Main branch, release version, or artifact.

For example, a repository with 10,000 issues mostly sitting inside an isolated, rarely used module presents a different risk profile than a repository with only 100 issues concentrated in authentication and payment components. Counts must be read alongside impact.

### 3.3. Distinguishing Current State from Trends

A dashboard should show all four of these:

- **Snapshot:** state at the current point in time, such as open vulnerabilities or overall coverage.
- **Trend:** changes across multiple analyses, such as quarterly issue reductions or rising coverage across versions.
- **Flow:** new issues appearing, confirmed, fixed, and closed over a time window.
- **Aging:** how long findings have existed and how many findings are overdue.

Snapshots tell you where the system stands. Trends show whether things are improving or degrading. Flow reveals whether the team resolves issues faster than new ones arrive. Aging highlights neglected legacy debt.

## 4. Selecting Metric Groups to Track

Choose a balanced set of metrics tied to clear goals and definitions. Do not collect every measure merely because a tool can produce it.

### 4.1. Bugs and Reliability

You can track:

- Open bugs by severity.
- New bugs introduced per week or sprint.
- Mean time from detection to confirmation and fix.
- Overdue bugs per policy.
- Reopened bug rate after fixing.

A drop in bug count may be a good sign, or it may stem from profile changes, the scanner skipping certain files, or findings closed without verification. Track closure reasons and consistency of analysis scope.

### 4.2. Security and Dependencies

Useful metrics include:

- Open vulnerabilities by risk level.
- Dependencies with unsupported versions or new advisories.
- Time from advisory publication to dependency upgrade.
- Confirmed secrets and credential revocation time.
- New security findings vs. historical findings.
- Percentage of artifacts/repositories scanned successfully.

SCA should re-run periodically because a package in use may have a vulnerability disclosed after a commit has merged. Secret scanning needs a scope aligned with policy, potentially covering diffs, repositories, history, or artifacts. SAST should record the profile, rules, and analyzed code scope.

### 4.3. Coverage and Test Quality

Inspect:

- Overall line coverage or branch coverage per tool definition.
- New-code coverage on PRs.
- Number of modules with low coverage or missing test reports.
- Test failure rate, flaky tests, and test execution duration.
- Test coverage of critical business flows.

Coverage must be interpreted alongside assertions, test design, and stability. A module with high coverage whose tests flake frequently or lack outcome checks still carries risk.

### 4.4. Duplication and Complexity

You can track:

- Overall duplication and duplication on new code.
- Number of modules exceeding duplication thresholds.
- Number of functions/methods exceeding complexity thresholds.
- Areas with both high complexity and high change frequency.
- Trends in technical debt or maintainability ratings.

These metrics help find candidates for review or refactoring. They should not become targets for mechanical optimization. A duplicated snippet may have a valid reason; a multi-branch method may reflect explicit business rules. Review must determine whether a change makes code easier to understand and maintain.

### 4.5. Technical Debt and Remediation Capacity

Technical debt may be expressed as estimated fix time or a tool's rating model. Know how the tool computes it, which issue types are included, and whether the model changes between versions.

Pair debt with:

- Finding age.
- Module and owner.
- Change frequency.
- Business risk level.
- Remediation cost and ability to split the work.
- Ratio of new debt introduced to debt resolved.

Rising debt does not automatically mean the team is performing poorly; enabling new rules can surface pre-existing issues. Conversely, falling debt does not prove quality improved if scan scope narrowed or findings were excluded.

## 5. Combining Leading and Lagging Indicators

To understand how well the team controls quality, combine two signal groups:

- **Leading indicators:** show activities likely to prevent problems before they occur, such as percentage of PRs analyzed, percentage of valid test reports, percentage of scanned dependencies, expiring exceptions, and percentage of modules with owners.
- **Lagging indicators:** show problems that already occurred or were resolved, such as code-defect incidents, open vulnerabilities, remediation times, and confirmed bugs.

| Leading Indicator | Related Lagging Indicator |
|---|---|
| Percentage of PRs scanned successfully | Defects escaping to main branch or runtime environments |
| Percentage of valid test reports | Post-merge bugs and regression rates |
| Dependencies scanned periodically | Time to remediate new advisories |
| New findings assigned an owner | Overdue findings or long-lived backlog |
| Exceptions reviewed on time | Old risks persisting out of control |
| Critical modules with baseline and gate | Quality trend of those modules |

Leading indicators help teams adjust processes before incidents occur. Lagging indicators show whether controls truly make a difference.

## 6. Building a System Health Dashboard

A useful dashboard must answer questions for each audience, not simply display lots of charts.

### 6.1. Dashboard for Development Teams

Focus on actionable daily-work information:

- Which PRs are failing the quality gate and which conditions failed?
- Which new findings need verification?
- Are test reports valid and tied to the right commit?
- Which modules have many new warnings?
- Which findings await an owner or are nearly overdue?

### 6.2. Dashboard for Technical Leads or Engineering Managers

Focus on trends and resource allocation:

- Which modules carry high risk and change frequently?
- Is technical debt rising or falling?
- Are finding resolution times improving?
- Do any teams have many overdue findings?
- Which exceptions need renewal or removal?
- How did recent profile/gate changes affect results?

### 6.3. Dashboard for Release or Risk Governance

Focus on release readiness criteria:

- Which artifacts have been scanned?
- Are there any confirmed critical vulnerabilities?
- Do dependencies have new advisories or end-of-support status?
- Which quality gate conditions remain unmet?
- Which risk exceptions are currently active?
- Is analysis evidence tied to the exact release commit and artifact?

### 6.4. Example Dashboard Structure

| Section | Displayed Content | Supported Decisions |
|---|---|---|
| PR quality | Gate pass/fail, new findings, new coverage | Review, fix, and merge |
| Security posture | Vulnerabilities, secrets, dependency advisories | Prioritize remediation and release decisions |
| Maintainability | Duplication, complexity, code smells, debt | Select refactoring targets |
| Test health | Coverage, flaky tests, test failures | Improve tests and CI reliability |
| Portfolio trend | Trends by module/team/time | Allocate resources and set goals |
| Exceptions | Exceptions, owners, review deadlines | Renew, close, or require remediation |

Dashboards must include measure definitions, scope, data sources, update timestamps, and links to detailed findings. Without these, viewers may compare numbers measured in incompatible ways.

## 7. Reading Trends Responsibly

### 7.1. Comparing Under Identical Measurement Conditions

When comparing two time periods, verify:

- Same repository/module scope and file exclusions.
- Same new code definition and baseline.
- Are scanner versions and quality profiles equivalent?
- Were rules enabled/disabled or severities changed?
- Did measure calculation methods change?
- Are test reports complete and from the right commit?
- Were new modules added or old modules removed from reports?

If measurement conditions change, mark the milestone on the dashboard. Never conclude fewer issues mean better code if the scanner just stopped analyzing a directory.

### 7.2. Separating Quality Changes from Scope Changes

For example, overall coverage rises from 58% to 72%. There are at least three possibilities:

1. The team added tests for existing code.
2. A low-coverage module was excluded from scope.
3. Coverage calculation or data changed.

Only the first reflects genuine test additions within a stable scope. Inspect analysis metadata and test reports before interpreting.

Similarly, vulnerability counts can climb due to a new advisory, newly enabled rules, or adding a dependency. Not every increase comes from the team writing worse code.

### 7.3. Using Trends Instead of a Single Measurement

A single analysis run can be affected by missing data, pipeline errors, or temporary changes. To assess health, observe trends over multiple runs or sprints while investigating unusual spikes.

Do not smooth data to the point of hiding a critical new finding. For security issues or high-impact defects, surface alerts immediately even when overall trends look positive.

## 8. Prioritizing Modules for Improvement

Not every module deserves the same investment. Prioritize by combining:

- **Business criticality:** modules affecting core functionality, sensitive data, or revenue-generating operations.
- **Technical risk:** vulnerabilities, bugs, complexity, low coverage, or unsupported dependencies.
- **Change frequency:** frequently modified modules create more opportunities for defects and maintenance cost.
- **Exposure:** components exposed to end users or external systems.
- **Ownership:** whether a team understands and can modify the component.
- **Remediation cost:** whether it can be fixed incrementally, needs major refactoring, or requires architectural replacement.

For instance, an authentication module with low coverage and frequent changes may outweigh an internal, rarely used library with high duplication. A dependency with a critical vulnerability in a public service may require immediate action even if that module rarely changes.

A directional matrix can help:

| Business Criticality | Technical Risk | Action Direction |
|---|---|---|
| High | High | Prioritize remediation, add tests, and monitor closely |
| High | Low | Maintain controls, prevent regression, and review periodically |
| Low | High | Assess isolation, narrow scope, or plan replacement |
| Low | Low | Monitor and address with spare capacity |

The matrix is a tool to structure discussion, not an absolute risk formula. Confirmed security findings or potentially exposed secrets still follow corresponding incident procedures.

## 9. Managing System-Wide Technical Debt

### 9.1. Turning Findings into Trackable Work

A finding only has management value when triaged and assigned ownership. For each item needing work, record:

- Finding ID and scanner source.
- Related project, module, file, or dependency.
- Risk level and evidence.
- Responsible owner or team.
- Status: new, needs investigation, confirmed, in progress, risk accepted, or verified closed.
- Due date or review date.
- Links to PRs, tests, and re-scan results.

Do not turn raw issue counts into a backlog. Duplicate findings or false positives do not carry the same weight as a confirmed vulnerability.

### 9.2. Choosing Debt Remediation Strategies

Work can be divided into:

- **Fix when touched:** resolve related issues when a module is modified.
- **Dedicated remediation:** allocate capacity to high-risk legacy issues.
- **Refactoring initiative:** group high-complexity or high-duplication areas into dedicated improvement targets.
- **Upgrade/replace:** upgrade or replace unsupported dependencies, frameworks, or modules.
- **Retire:** decommission and remove unneeded components after verifying dependencies.

Each strategy needs selection criteria, an owner, and expected outcomes. Do not let findings linger indefinitely simply because they sit in legacy code.

### 9.3. Measuring Technical Debt Progress

You can track:

- Total estimated debt and newly added debt.
- Debt resolved during the period.
- Overdue findings by risk level.
- Median age of open findings.
- Number of modules without an owner.
- Percentage of findings verified after fixing.
- Percentage of active exceptions and expired exceptions.

When a tool changes its debt model, mark the version to avoid directly comparing incompatible numbers.

## 10. Combining PR Gates with System-Wide Goals

A balanced policy usually has two layers:

**At the PR level:**

- Evaluate new findings and changed code.
- Set conditions for coverage, duplication, or issues on new code.
- Block new issues in defined risk categories.
- Require exceptions to have justification, an owner, and an expiration date.

**At the system level:**

- Run periodic full scans across repositories, dependencies, and artifacts.
- Track overall measures by module and team.
- Maintain a backlog for legacy findings.
- Set technical debt reduction targets and risk deadlines.
- Review profiles, gates, baselines, and exclusions.

For example, a PR might pass the new-code gate with 85% coverage and zero new vulnerabilities, while overall repository coverage stands at 55%. There is no contradiction: the PR met standards for its changes while the system still carries testing debt. Dashboards must display both so the team does not mistake a passing gate for a completely healthy repository.

## 11. Practical Example: Spotting Modules to Prioritize

Suppose an organization has three modules:

| Module | Status | Context |
|---|---|---|
| Identity | Low coverage, security findings, frequent changes | Handles login and access permissions |
| Reporting | High duplication, high complexity, infrequent changes | Generates internal reports |
| Catalog | Decent coverage, few findings, frequent changes | Serves product lookup |

Assessment:

1. **Identity:** prioritize verifying and fixing security findings; add tests for authentication and authorization flows. Increase monitoring because the module is critical and changes often.
2. **Reporting:** plan refactoring around modified areas or high-maintenance spots. Confirm whether the module is still used and who owns it.
3. **Catalog:** maintain the new-code gate and watch for regressions. No large refactoring needed unless evidence shows clear benefit.

At the PR level, all three modules adhere to new-code inspection standards. At the system level, resources are allocated by risk and context rather than raw finding counts.

## 12. Periodic Operational Workflow

A continuous inspection cycle may look like:

~~~mermaid
flowchart TD
    A[Commits and pull requests] --> B[Build, test, and scan]
    B --> C[Evaluate findings and measures on new code]
    C --> D{New-code gate passed?}
    D -->|No| E[Fix or handle controlled exception]
    E --> B
    D -->|Yes| F[Review and merge per workflow]
    F --> G[Full scan and update dashboard]
    G --> H[Analyze trends by module]
    H --> I[Prioritize technical debt and risk]
    I --> J[Put improvement items into backlog]
    J --> A
~~~

Operating cadence can be structured as:

- **Every commit/PR:** check new code, test reports, new findings, and gate.
- **Daily or every main build:** update main branch results and artifacts if needed.
- **Weekly/sprint:** review new findings, overdue findings, risky modules, and remediation progress.
- **Monthly/quarterly:** review overall trends, baselines, profiles, gates, and quality targets.

Actual frequency depends on change velocity, tool capability, and risk level. Dependency and advisory scans may need a separate schedule because vulnerability disclosures can change even when source code does not.

## 13. Mistakes When Evaluating Quality

| Mistake | Consequence | Fix |
|---|---|---|
| Watching only the new-code gate | Legacy issues in critical modules are forgotten | Monitor overall health and backlog |
| Watching only the overall score | Specific PR impacts are hidden | Display new-code findings and measures |
| Using total issue count as sole metric | Fails to distinguish risk levels and false positives | Classify by type, severity, confidence, and context |
| Comparing numbers when profiles changed | Mistaking config changes for code improvement | Record scanner/profile versions and mark milestones |
| Tracking only coverage | Misses assertion quality and other risk types | Combine test reviews, security, and maintainability |
| Closing findings immediately after editing | No evidence that the change resolved the issue | Re-scan and test to verify |
| Modules lacking owners | Technical debt goes unaddressed | Assign owners or interim points of contact |
| Running full scans without action | Dashboards become passive data storage | Turn trends into backlog items and concrete decisions |

## 14. Checklist for Evaluating New Code and Monitoring System Health

### New Code Evaluation

- [ ] Correct commit, branch, PR, and baseline confirmed.
- [ ] Scanner analyzed the full required source scope.
- [ ] Test reports and coverage belong to the exact run.
- [ ] New findings are triaged and assigned owners when needed.
- [ ] Coverage, duplication, and complexity are interpreted in context.
- [ ] Gate evaluated on the right analysis.
- [ ] Exceptions have rationale, approver, and expiration date.

### System-Wide Monitoring

- [ ] Snapshots and trends exist by project/module.
- [ ] Appropriate bug, security, dependency, coverage, duplication, and complexity data is collected.
- [ ] Scopes and measure definitions are documented.
- [ ] Changes to profiles, gates, scanners, and exclusions are marked.
- [ ] Critical modules have owners and defined risk levels.
- [ ] Legacy findings have backlogs, priorities, and deadlines.
- [ ] Expired exceptions are reviewed.
- [ ] Periodic scans cover required dependencies and artifacts.

### Continuous Improvement

- [ ] Evidence-based quality goals are established.
- [ ] Both leading indicators and lagging indicators are tracked.
- [ ] Root causes of recurring findings are examined.
- [ ] Effectiveness is evaluated after fixes or refactoring.
- [ ] Rules/profiles/gates are tuned when data shows need.
- [ ] A single composite score never replaces technical review.

## 15. Conclusion

Evaluating new code and monitoring overall system health are two complementary activities in continuous inspection. New code evaluation controls individual changes before merging; overall system monitoring identifies technical debt, concentrated risks, and long-term trends.

Teams need to combine findings, coverage, duplication, complexity, dependencies, and operational data; analyze by module and criticality; and keep measure definitions stable for meaningful comparisons. When every finding has evidence, an owner, and an action plan, dashboards become decision-making tools and continuous inspection genuinely drives software quality improvements across every commit, PR, and release cycle.
