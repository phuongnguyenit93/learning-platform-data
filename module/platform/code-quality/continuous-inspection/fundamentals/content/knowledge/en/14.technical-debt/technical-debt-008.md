# Tracking New, Resolved, and Reintroduced Debt

Technical debt accumulates when a team picks a solution that finishes immediate work while adding cost or risk to future changes. For example, a team might duplicate logic to hit a release date, defer writing tests for a critical flow, keep a legacy API because migrating right away is unfeasible, or accept a complex structure to meet a deadline. These choices can be rational in a specific context, yet they need recording and tracking so the team understands remaining costs.

Continuous code quality inspection surfaces part of technical debt via rules, quality profiles, and metrics such as coverage, duplication, and complexity. However, not every warning is technical debt and not every debt item is automatically detected by analysis tools. To manage newly introduced, resolved, and reintroduced debt, teams must combine analysis results with technical decisions in reviews, commit/PR metadata, remediation effort estimates, and post-fix verification evidence.

## What Is Technical Debt and Why Track It Over Time?

Technical debt is the future cost resulting from a technical choice that makes understanding, testing, operating, or modifying a system more expensive. The “debt” metaphor typically separates two components:

- **Principal:** estimated effort or cost to bring design, source code, tests, configuration, or dependencies to the desired state.
- **Interest:** cost incurred while continuing to work on the unimproved foundation, such as needing edits in multiple places, slower development, recurring bugs, or heightened operational risk.

Principal can often be estimated in remediation hours or person-days. Interest is harder to measure directly; teams typically watch signals like change lead time, defect frequency, incident investigation duration, or the number of modules edited together.

Technical debt can be created intentionally or unintentionally. A temporary decision can be sensible if the team understands the impact, records the rationale, assigns an owner, and knows when to revisit it. Problems arise when debt goes unseen, lacks an owner, or keeps growing unnoticed.

Tracking over time requires answering three distinct questions:

1. **New debt:** which changes introduced new debt into the system or worsened existing debt?
2. **Resolved debt:** which debt items were remediated and confirmed with verification evidence?
3. **Reintroduced debt:** which debt items were marked resolved yet later returned, and why did prior safeguards fail to hold?

Looking solely at total issue counts at one point in time hides whether debt grew due to new PRs, shrank due to refactoring, or returned after being closed. Both existing debt stock and periodic flow changes must be tracked.

## Distinguishing Technical Debt from Tool Findings

Bugs, vulnerabilities, and code smells are finding categories describing the nature of an issue. Technical debt describes the future cost or risk the team carries. A code smell can be technical debt if it increases change costs; a vulnerability must be handled per security policy and should not be downplayed by calling it mere “debt”. A bug may require immediate fixing, whereas deciding to keep a legacy API may be debt requiring a migration plan.

Do not automatically convert every scanner-generated issue into a debt item of equal weight. Evaluate root causes, impact, and remediation approaches.

| Information | What Does It Describe? | Example |
|---|---|---|
| Finding / issue | Specific detection from a rule or review | Function exceeds complexity threshold |
| Finding type | Nature of the issue | Bug, code smell, vulnerability, hotspot |
| Technical debt | Future cost or risk from a technical choice | Duplicated business logic forcing multi-module edits on every change |
| Severity | Technical consequence on the tool's scale | Critical, major, or equivalent level |
| Remediation priority | Work order in project context | Handle in current sprint or schedule later |
| Remediation effort | Estimated principal required to resolve | Roughly 4–6 hours to extract logic and add tests |

One finding can map to one debt item; one debt item can also span multiple findings, multiple files, or an architectural choice undetected by scanners. Avoid double-counting the same underlying issue when aggregating numbers.

## Three Flows of Technical Debt Change

### New Debt Introduced

New debt is debt added or worsened by a change within the period. It can appear when:

- Copying existing logic instead of using an appropriate shared component.
- Adding a complex branch without separating responsibilities or adding necessary tests.
- Deferring updates to an outdated dependency despite knowing the upgrade path.
- Adding temporary workarounds without recording bounds or removal conditions.
- Introducing APIs or structures that increase coupling with legacy components.
- Accepting a quality gate exception without a review expiration.

A PR can create new debt even if zero scanner issues cross thresholds. For example, a new design might depend directly on multiple services, making future edits harder even though current rules do not catch that dependency relationship. Reviews should log the debt if there is evidence of future cost.

Conversely, an issue detected for the first time in a period is not automatically new debt. A rule may have just been enabled, scope expanded, or the scanner upgraded. Teams must distinguish when an issue entered the code from when it was detected.

### Resolved Debt

Resolved debt is debt that received a corrective change and was confirmed by appropriate evidence. Opening a PR, closing a ticket, or seeing issue counts dip is insufficient to conclude debt is paid down.

For instance, a team extracts duplicated logic into a shared component. To verify resolution, check that calling flows use the new component properly, behavioral tests pass, re-analysis confirms duplication fell in the target scope, and no hard-to-manage new coupling was introduced.

Debt should only transition to a verified state when:

- The change fixes the actual root cause or achieves the agreed goal.
- Relevant tests, reviews, or checks are complete.
- Re-analysis on the exact commit yields expected results.
- Measurement scope and configuration are comparable before and after.
- Links exist to the commit, PR, and verification results.

If only part of a debt item is resolved, update the remaining portion instead of closing the whole debt. For example, if three modules share duplicated logic and a PR migrates only two, debt still exists in the third.

### Reintroduced Debt

Reintroduced debt is debt previously confirmed resolved or closed that returns in a later change. Causes can include:

- A commit reverts or drops part of an earlier refactor.
- Another module copies logic that had previously been centralized.
- Regression tests fail to protect the right behavior or get deleted in another edit.
- A temporary workaround lingers past schedule and becomes default implementation.
- A dependency is upgraded and later rolled back to an older version.
- An expired quality gate exception remains active in configuration.

Teams must distinguish the exact same debt returning from a new debt item of the same pattern. If the same location and root cause reappear, reopen the old record to preserve history. If a different module repeats the pattern, create a new record and link it to the original issue or shared root cause. Avoid merging two distinct locations into one debt item if doing so obscures traceability and ownership.

## Tracking Both Debt Stock and Debt Flow

A tracker showing only current debt totals cannot explain trends. Teams should record opening stock, new debt, reintroduced debt, resolved debt, and scope adjustments.

A simple management equation is:

\[
\text{Ending Debt} = \text{Beginning Debt} + \text{New Debt} + \text{Reintroduced Debt} - \text{Resolved Debt} \pm \text{Scope Adjustments}
\]

This is a governance tracking equation, not a mandatory standardized formula across all tools. Every term must use the same unit and recording rules. If measuring in estimated remediation effort, all additions and subtractions must be effort; never mix issue counts with hours.

### Example of Calculating Debt Flow in a Sprint

Suppose at sprint start, the backlog holds 120 hours of estimated remediation effort. During the sprint:

- New PRs introduce 18 hours of debt.
- A previously resolved debt item returns, estimated at 6 hours.
- The team fixes and verifies 25 hours of debt.
- Measurement scope does not change.

Then:

\[
120 + 18 + 6 - 25 = 119\text{ hours}
\]

Ending backlog is 119 hours. Even though the team resolved more than new debt added, reintroduced debt eroded part of the gain. Reporting only “paid down 25 hours” without noting 18 hours new and 6 hours returned gives an inaccurate picture.

### Scope Adjustments Must Be Recorded Separately

Debt numbers can shift when teams enable new rules, add modules to analysis, update remediation effort algorithms, or uncover previously unrecorded issues. These are scope or measurement adjustments, not new debt created by current PRs.

When adjustments occur, record the reason and timestamp. If feasible, re-run the baseline under the new configuration to establish a comparable reference. Never lump increases from expanded scope into new debt without explanation.

## Measuring Technical Debt with Effort and Supporting Metrics

No single metric captures technical debt completely. Teams can track complementary measures.

### Remediation Effort

Remediation effort is the estimated work to resolve an issue or debt item. Analysis tools may supply rule-based effort, while teams can adjust for real complexity, missing tests, deployment risk, and cross-module coordination.

Express estimates as ranges or relative tiers when uncertainty is high. For instance, “4–8 hours” is more honest than “6 hours” creating false precision. Post-fix, compare actual effort against estimates to calibrate forecasts for similar items.

### Debt Stock and Debt Flow

- **Debt stock:** total remaining debt at a point in time, in the chosen unit.
- **Debt inflow:** new debt added during the period.
- **Debt repayment/outflow:** debt resolved and verified during the period.
- **Debt reintroduced:** closed debt that returned.
- **Net change:** net shift in debt stock over the period.

Tracking each stream separately reveals whether debt grows due to heavy inflow, slow paydown, or fixes repeatedly regressing.

### Technical Debt Ratio

Some platforms use Technical Debt Ratio to compare remediation effort against an estimated software development cost. Formulas and denominators vary by tool, so no universal formula applies without checking definitions.

When using a ratio, specify:

- Whether remediation effort comes from tool rules, team estimates, or another source.
- Whether the denominator represents development cost, code size, or another basis.
- Whether measurement scope is whole project, module, or new code.
- Which tool version and configuration generated the value.

Never compare ratios across tools or projects using different calculation methods. A low ratio also does not prove critical risks are absent; a severe vulnerability can sit inside a project with a low overall debt ratio.

### Debt Age and Resolution Time

Debt age shows how long an item has existed. Resolution time shows elapsed duration from logging or intake until verified fix. Both highlight neglected items, yet require interpretation by debt type and risk.

A low-impact code smell may sit long without major cost. A vulnerability may need immediate action despite just being found. Therefore, never prioritize by issue age alone.

### Reintroduction Rate

Reintroduction rate can be tracked as closed debt items that returned divided by total debt items closed in a period or cohort. Clearly define the tracking window and how the exact same debt is identified. Counting similar warnings at different locations reflects pattern recurrence rather than the same debt returning.

### Code Quality Metrics

Coverage, duplication, complexity, and issue counts can serve as signals to spot debt:

| Metric | Potential Debt Signal | Limitation |
|---|---|---|
| Coverage | Missing tests for critical logic or hard-to-test branches | Coverage does not evaluate assertion strength |
| Duplication | Repeated logic driving up multi-site edit costs | Not every duplicated snippet should be merged |
| Complexity | Many-branched functions increasing comprehension, test, and edit costs | High complexity does not prove code is buggy |
| Rule issues | Risky or hard-to-maintain patterns detected | One finding does not necessarily equal one standalone debt item |

Read metrics alongside change history, module criticality, and operational evidence. Do not turn an isolated metric into a composite debt score without understanding its calculation.

## Recording Debt as Soon as It Arises

New debt should be recognized close to when the technical decision is made. Waiting until a later scan or refactor risks losing the rationale, decision-maker, and conditions for removing the workaround.

A debt item should have a minimal record:

| Field | What to Store |
|---|---|
| ID | Unique key linking PRs, issues, and dashboards |
| Description | Technical problem or choice creating future cost |
| Reason introduced | Time constraint, dependency, compatibility, or design choice |
| Scope | Repository, module, file, service, or business flow |
| Source | Related commit, PR, review, or finding |
| Nature | Maintainability, test gap, dependency, architecture, config, or appropriate category |
| Impact | Change cost, defect risk, security, operations, or scalability |
| Remediation effort | Estimate and confidence level |
| Owner | Person or team accountable for tracking |
| Plan | Review milestone, removal condition, or deadline |
| Evidence | Rules, metrics, review notes, tests, or incident data |

Not every debt item requires a separate ticket. Teams can bundle findings sharing root causes and remediation paths into one debt record while retaining links to individual locations and issues to preserve traceability.

### Recording Debt Acceptance Decisions

If a team deliberately accepts a workaround to satisfy a constraint, the record must state:

- Why the temporary choice fits at that time.
- Limitations and risks accepted.
- Interim mitigations while waiting.
- Trigger conditions for re-evaluation.
- Approver and owner.

Never use the label “temporary” without an exit condition. Without a review date or trigger event, a workaround can harden into permanent design without explicit intent.

## Detecting New Debt in Commits, PRs, and CI

Continuous analysis helps surface part of new debt right when changes are created. A workflow can operate as follows:

1. Developer makes commits and opens a PR.
2. CI builds the exact commit, runs tests, and analyzes code per the quality profile.
3. Scanner generates findings and metrics for new code; the system checks against the baseline to separate new issues from legacy ones.
4. Reviewers inspect findings alongside architectural changes, test gaps, dependencies, or workarounds noted in the PR description.
5. Team decides which findings constitute technical debt, their impact, and remediation effort.
6. New debt is fixed immediately, or logged as an item with an owner, rationale, and plan if accepted.
7. Quality gate enforces mandatory new-code conditions per policy.
8. After merge, dashboards update technical debt stock and flow.

```mermaid
flowchart TD
    A[Commit and open PR] --> B[Build, test, and analyze]
    B --> C[Compare baseline and detect new issues]
    C --> D[Review findings and technical decisions]
    D --> E{Introduces technical debt?}
    E -->|No| F[Continue reviewing other conditions]
    E -->|Yes| G{Fixable inside PR?}
    G -->|Yes| H[Fix and add tests]
    H --> I[Re-analyze and verify]
    G -->|Not yet| J[Log debt record, owner, and plan]
    J --> K[Accept per policy]
    I --> L[Merge per quality gate]
    K --> L
    F --> L
    L --> M[Update debt stock and dashboard]
```

Quality gates do not need to block all debt. Teams can enforce hard gates on vulnerabilities, blocker bugs, or new-code metrics while design decisions are logged and tracked through reviews/backlogs. What matters is keeping debt visible and owned rather than letting it vanish from reports.

## Confirming Debt Has Been Resolved

When a debt item is fixed, verify outcomes at both code level and original goal level. Metrics may drop without resolving the root cause; conversely, a good refactor may not reduce every metric while eliminating specific change costs.

### Verify Exact Scope

Run analysis on the exact commit containing the fix. Ensure modules, files, rules, and profiles remain active. If a warning vanished because a file was excluded, a rule disabled, or the baseline shifted, that is not proof of resolution.

### Verify Remediation Goals

Check outcomes against the debt description. If the goal was removing duplication, confirm duplicated spots are resolved and business logic remains accurate. If the goal was reducing complexity, verify new responsibilities and control flow are clearer—not merely a lower number. If the goal was adding tests, confirm tests genuinely assert critical behaviors.

### Verify Behavior and Regression Risk

Run regression tests, review changes, and check edge cases. For architectural or dependency debt, verify dependent modules, compatibility, and deployment paths. Solving debt structurally in one spot may create new costs elsewhere; document any such shift.

### Close Records with Evidence

Records should retain commit/PR links, pre- and post-analysis results, relevant tests, review notes, and verification dates. If partially addressed, update remaining effort and keep status open or partially resolved per team workflow.

## Investigating Reintroduced Debt

When closed debt returns, investigate why the previous fix did not stick. Simply filing a new ticket and fixing it again treats the symptom while missing why recurrence happened.

A useful investigation sequence:

1. **Check the old record:** identify ID, location, description, findings, effort, and closed status.
2. **Confirm same debt vs. similar pattern:** compare root cause, scope, and logic location.
3. **Locate related commits/PRs:** find which change reverted, bypassed, or recreated the issue.
4. **Read prior verification evidence:** examine tests, reviews, and analyses used to close the record.
5. **Find gaps in safeguards:** tests not protecting the right behavior, rules missing the pattern, unused shared helpers, or missed review criteria.
6. **Reopen or link records:** preserve history and assign a clear owner.
7. **Fix root cause and update safeguards:** add regression tests, refine rules/profiles, update review guides, or adjust architecture where needed.
8. **Re-verify and monitor:** run analysis/tests on the new commit and watch subsequent periods.

### Same Debt Returning vs. New Debt with Same Pattern?

| Situation | Appropriate Recording Method |
|---|---|
| Old refactor reverted and same duplicated logic reappears at original site | Reopen old record or mark reintroduced, preserving history link |
| Another module copies legacy logic and creates similar cost | Create new debt record, link to original debt or shared pattern |
| New rule enabled and detects a long-existing issue | Log as newly discovered legacy debt/issue, not newly introduced debt |
| Baseline or scope change moves issue categories | Record method/scope adjustment; do not label reintroduced without evidence |
| Regression test deleted and behavioral bug returns | Reopen related issue, inspect test-deletion commit, and add controls |

Keeping accurate relationships between old and new records prevents double-counting in reports while revealing recurring debt patterns across areas.

## Prioritizing Paydown by Impact, Not Just Counts

The debt item with the largest effort is not always the first to tackle. A small debt item in the authentication flow may carry higher risk than a large refactor in a minor module. Conversely, a high-effort debt item slowing down every change may accrue hefty interest.

When prioritizing, weigh:

- **Business impact:** effect on transactions, users, data, or availability.
- **Exposure and security:** exploitability, required privileges, and trust boundaries.
- **Interest cost:** extra time per change, number of places needing sync, and investigation overhead.
- **Change frequency:** frequently edited modules yield faster payoff from early paydown.
- **Recurrence likelihood:** debt returning repeatedly signals ineffective safeguards.
- **Remediation effort and risk:** time, dependencies, regression risk, and sliceability.
- **Execution opportunity:** current PRs, dependency upgrades, or architectural shifts offering a good window.

Teams can use a qualitative priority matrix:

| Priority | Characteristics | Action |
|---|---|---|
| Urgent | Severe security or functional risk likely affecting production | Mitigate and remediate per incident/risk workflow |
| High | High interest, critical module, frequent bugs, or blocking changes | Schedule in nearest cycle with owner and verification milestone |
| Medium | Adds extra effort yet manageable in the short term | Add to backlog and resolve during suitable change opportunities |
| Low | Limited impact, rarely changes, no signs of incidents | Monitor, review periodically, and avoid unnecessary refactoring |

This matrix is a planning guide. For vulnerabilities or compliance risks, apply the organization's specialized workflows rather than relying solely on general priority scores.

## Dashboards for New, Resolved, and Reintroduced Debt

Dashboards should show both current stock and flow changes. A practical layout can cover:

### Debt Stock Overview

- Total remaining remediation effort.
- Open debt items by priority level.
- Debt by module, issue type, and owner.
- Debt age and overdue exceptions.

### Periodic Debt Flow

- New debt effort introduced per week/sprint/month.
- Debt effort resolved and verified.
- Reintroduced debt effort.
- Adjustments from rule, baseline, or scope changes.
- Net change in stock.

### Resolution Quality

- Percentage of debt closed with complete evidence.
- Reintroduction rate over a defined tracking window.
- Variance between estimated and actual effort.
- Time from logging to owner assignment, and from pickup to verification.
- Number of debt items lacking an owner or plan.

### Improvement Effectiveness

- Coverage, duplication, and complexity trends on a stable scope.
- New findings on new code.
- Legacy findings resolved.
- Recurring issue counts by rule or module.
- Profile, baseline, and exclusion changes affecting comparability.

Never use dashboards as individual leaderboards. Technical debt usually stems from team decisions, architectural history, and product constraints. Data should pinpoint bottlenecks and improvement paths—not incentivize rushing ticket closures or shrinking numbers via arbitrary exclusions.

## End-to-End Example: Duplication Debt Created, Paid Down, and Reintroduced

An order-service team has three modules implementing transaction-status checks. In one PR, to hit a release deadline, a developer copies a check snippet from `checkout` into `refund`. Review spots the duplication but accepts it temporarily due to urgency.

### Recording New Debt

The team creates record `TD-104` scoped to both modules, describing the copied status check, rationale, owner, and estimated effort of 6–8 hours. The scanner's duplication finding is linked to the record. The PR still satisfies mandatory quality gate checks; debt acceptance is explicitly recorded with a review deadline.

### Confirming Debt Resolved

Next sprint, the team builds a shared status-rule component, switches both modules to use it, and adds tests for valid, invalid, and transition states. CI reruns on the new commit. Review confirms both modules use the same rule, tests pass, and duplication within target scope dropped. Record `TD-104` is closed with links to the PR and report.

### Investigating Reintroduced Debt

Months later, a `batch-reconciliation` module adds similar logic copied from an outdated internal doc snippet. The scanner flags duplication. Since this is a new location, the team creates a new debt record linked to `TD-104` as a recurrence of the same design pattern. Had the shared component itself been replaced with old logic inside `refund`, the team would reopen `TD-104` because the exact same debt returned.

The team adds usage guidance for the shared component, updates module tests, and adds a review check when creating new status logic. The dashboard records new debt in the batch module, keeps the old debt resolved, and tracks a shared-cause recurrence link. This accounting reveals both paydown results and gaps in prevention.

## Mistakes That Distort Technical Debt Figures

- **Treating every finding as an independent debt item:** can double-count one root cause appearing across multiple lines or rules.
- **Treating newly detected issues as new debt:** rule or scope changes may merely expose old debt.
- **Closing debt upon PR merge:** lacks evidence that remediation goals were met.
- **Recording only paid-down debt:** omitting new and reintroduced debt leaves flow incomplete.
- **Summing mismatched units:** mixing issue counts, person-hours, coverage percentages, and severity points into one total.
- **Treating effort estimates as exact numbers:** hides uncertainty and skips calibration against actuals.
- **Changing rules or baselines unrecorded:** shifts metrics while dashboards read it as code quality change.
- **Treating N/A or exclusions as debt paydown:** dropping code from scope does not fix technical causes.
- **Failing to separate reopened items from new pattern occurrences:** breaks history or skews reintroduction rates.
- **Prioritizing purely by count or age:** ignores impact, exploitability, and interest cost.
- **Chasing debt-ratio reduction at all costs:** encourages cosmetic refactors, shrunk scan scopes, or hiding new debt.
- **No owner or exit conditions:** temporary workarounds turn into permanent debt.

## Recommended Operational Conventions

To manage technical debt consistently, teams can agree on:

1. Every significant debt item has an ID, description, scope, owner, effort, and reason introduced.
2. Distinguish findings from debt records; link multiple findings to one debt item when they share root causes and fixes.
3. Tie new debt to the commit/PR containing the decision or change that introduced it.
4. Track new debt, resolved debt, reintroduced debt, and scope adjustments as separate streams.
5. Count debt as resolved only when analysis, tests, or reviews verify remediation goals.
6. When debt returns, cross-check old records and separate reopening the same debt from logging a new site.
7. Estimate effort in consistent units and note uncertainty when needed.
8. Prioritize by risk, interest cost, change frequency, and fixability.
9. Track new code via PR/CI while continuing to measure overall code so legacy debt is not forgotten.
10. Record every baseline, rule, profile, scope, and exclusion change affecting metrics.
11. Audit unowned debt, expired exceptions, and reintroduced debt on a schedule.

## Checklist for Tracking the Technical Debt Lifecycle

- [ ] Verified whether an issue actually creates future cost/risk or is just an isolated finding.
- [ ] Debt item has description, scope, origin, and owner.
- [ ] New debt is linked to its commit/PR and decision rationale.
- [ ] Remediation effort uses consistent units and notes uncertainty.
- [ ] Outstanding debt is prioritized by impact, exposure, and interest cost.
- [ ] Resolved debt has verifying analysis/test/review results on the exact commit.
- [ ] Reintroduced debt is cross-checked against history and root causes.
- [ ] The same debt is not double-counted across related findings.
- [ ] Dashboards separate stock, new debt, resolved debt, reintroduced debt, and scope adjustments.
- [ ] Baseline, rule, and exclusion changes are logged to preserve comparability.
- [ ] Exceptions and workarounds have expiration dates, owners, and review conditions.

## Conclusion

Tracking technical debt requires examining both existing stock and the flows of new, resolved, and reintroduced debt. Scanner findings provide vital evidence without automatically equaling standalone debt items; teams must identify root causes, future costs, scope, and remediation paths. Debt is only considered paid down once changes are verified on the exact commit via appropriate analysis, tests, or reviews. When problems return, preserve historical links to pinpoint prevention gaps. With owned records, consistent effort units, clear baselines, and stock/flow dashboards, teams control new debt through commits, PRs, and CI, reduce legacy debt by risk, and stop resolved items from creeping back in.
