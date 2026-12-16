# Designing Reports Around the Audience and Decisions to Be Made

A continuous inspection system can generate a large amount of data: findings from rules, severity, coverage, duplication, complexity, quality gate status, analysis history, and pipeline duration. However, a long report with hundreds of numbers does not necessarily help a team make better decisions. Developers need to know which line of code to fix; reviewers need to know what risks a PR carries; tech leads need to identify hotspots and improvement plans; product managers need to understand how quality affects releases and customers.

Therefore, a quality report should start from **the audience and the decisions they must make**, and only then select the metrics, presentation format, and level of detail. This lesson belongs to the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** scope, guiding how to design reports for each audience group, present evidence in context, and turn analysis results into trackable actions.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify the audience, questions, and decisions to be supported before selecting metrics.
- Distinguish between executive reports, development team reports, and detailed technical reports.
- Select metrics aligned with goals and accurately explain their limitations.
- Present new-code quality and overall codebase quality in two separate scopes.
- Design reports with clear baselines, trends, thresholds, data sources, and update timestamps.
- Organize information into overview layers, drill-downs, and links to original evidence.
- Avoid misleading composite scores, charts lacking context, and unactionable metrics.
- Build templates for PR reports, operational reports, and release quality reports.
- Manage access control, sensitive data, and report lifecycles.

## 2. Start from Decisions, Not Dashboards

Before creating a report, answer three questions:

1. **Who will read it?** Developers, reviewers, tech leads, engineering managers, product owners, security/operations, or release owners?
2. **What do they need to decide?** Fixing a finding, allowing a merge, prioritizing debt payoff, adjusting a release plan, or investing in pipeline improvements?
3. **What evidence is sufficient to decide?** A finding at a specific line of code, a monthly trend, a gate status, or a detailed root-cause analysis?

If the decision has not been identified, it is very easy to pack too many metrics into the same dashboard. A good report keeps only the information that helps the audience understand the situation, evaluate options, and know the next step.

### Audience and Decision Matrix

| Audience | Key Question | Decision to Support | Information to Prioritize |
|---|---|---|---|
| **Developer** | What do I need to fix in the current change? | Fix finding, add tests, update code, or request review. | File/line, rule ID, explanation, severity, fix suggestion, and CI status. |
| **Reviewer** | What risks or condition violations does the PR have? | Approve, request changes, request more evidence, or escalate. | New findings, test results, new-code coverage, gate conditions, and diff. |
| **Tech lead** | Which modules are becoming hard to change or causing recurring bugs? | Prioritize refactoring, adjust profiles, assign owners, and break down remediation. | Hotspots, complexity, duplication, coverage, bug history, and change frequency. |
| **Engineering manager** | How are quality and stability affecting delivery capacity? | Allocate capacity, address bottlenecks, improve processes, and monitor risks. | Trends, remediation time, technical debt, pipeline reliability, and risk groups. |
| **Product owner** | How do technical risks affect the release or customer experience? | Adjust scope, feature order, or release timing. | Business risks, releasability, incidents, and release conditions. |
| **Security/operations** | Are there vulnerabilities, weak configurations, or operational risks requiring action? | Incident response, remediation, containment, and controlled risk acceptance. | Vulnerability, exploitability, affected component, exposure, owner, and deadline. |
| **Release owner** | Does the release satisfy all mandatory conditions? | Allow release, delay, or request an exception per authority. | Required checks, quality gate, unresolved blocking issues, and artifact status. |

One person may wear multiple hats, yet different views should still be designed. Not every reader needs to see all raw findings.

## 3. Designing Reports in Three Information Layers

An easy-to-use structure splits a report into three layers, from overview to detailed evidence.

### Layer 1: Overview for Decision-Making

This layer answers quickly:

- What is the current status?
- Are there any blocking conditions or severe risks?
- Is quality improving, stable, or degrading?
- What decision or action needs to be taken next?

Content should be concise, with an update date, scope, and links to detailed sections. Avoid putting too many charts or dozens of metrics at the top of the report.

### Layer 2: Breakdown by Team, Module, or Time

This layer helps tech leads and managers identify where to focus:

- Findings by severity, issue type, and module.
- New code compared to the overall codebase.
- Coverage, duplication, and complexity by module.
- Change hotspots and bug history.
- Triage/remediation time and backlog status.
- Pipeline duration, failure rate, and flaky tests.

### Layer 3: Technical Evidence

This layer is for developers, reviewers, and assignees:

- Specific finding, rule ID, and source location.
- Test reports, coverage details, and clone groups.
- Scanner logs, analysis ID, and commit SHA.
- Dependency graph, stack trace, or dataflow if available.
- Owner, resolution status, related PRs, and acceptance criteria.

The overview layer does not need to contain every detail. It needs to link to the original evidence so readers can drill down when needed.

## 4. Distinguishing Reports by Purpose

| Report Type | Typical Update Cadence | Primary Audience | Question to Answer |
|---|---|---|---|
| **PR quality summary** | Every CI run or PR update. | Developer, reviewer. | Does this change meet quality conditions? |
| **Team quality report** | Weekly or per sprint. | Tech lead, team. | Which new findings, hotspots, and backlog items need handling? |
| **Engineering quality report** | Monthly or per governance cycle. | Engineering manager, leadership. | Are quality trends and bottlenecks impacting delivery capacity? |
| **Release readiness report** | Before release. | Release owner, product, engineering, security. | What are the release conditions and remaining risks? |
| **Security/remediation report** | Per policy and risk level. | Security, service owner, operations. | Which vulnerabilities need containment or remediation? |
| **Technical debt report** | Per sprint/quarter or during planning. | Tech lead, architecture owner. | Which debt creates high interest and should be paid down first? |

Update cadence must match the rate of change and risk level. A PR report needs to be near real-time; trend reports can be aggregated weekly/monthly. For severe security findings, do not wait until the periodic reporting cycle to notify.

## 5. Selecting Metrics Aligned with Questions

No single metric represents all of code quality. Each metric reflects one aspect and has its own limitations.

| Metric | Question It Can Answer | Additional Explanation Needed |
|---|---|---|
| **New issues/findings** | What problems does the new change introduce? | Rule, severity, confidence, baseline, and scan scope. |
| **Vulnerabilities** | Are there security weaknesses that need handling? | Exposure, exploitability, data, permissions, and false positive verification. |
| **Coverage** | Which parts of the code were executed during tests? | Line/branch/instruction coverage, denominator, source scope, and assertion quality. |
| **Duplication** | How much duplicated code exists as measured by the tool? | Clone definition, file types, generated code, and business meaning. |
| **Complexity** | Which areas have complex control flow or structure? | Complexity type, unit of measurement, hotspots, and change frequency. |
| **Technical debt/remediation effort** | What is the estimated effort to address findings/debt? | Estimation model, assumptions, and differences across tools. |
| **Quality gate status** | Have the mandatory conditions been met? | Policy version, failed conditions, error/unknown, and exceptions. |
| **Change frequency/churn** | Which areas change frequently? | Time window, counting method, generated code, and bug history. |
| **Pipeline duration/reliability** | Is feedback fast and reliable? | Queue time, execution time, retries, flaky tests, and infrastructure errors. |
| **Time to triage/remediate** | How fast are findings verified and resolved? | Risk level, awaiting-owner status, and when the clock starts. |

### Choose Few but Meaningful Metrics

A PR summary may only need gate status, test results, new-code coverage, and blocking findings. A team report may need to add duplication, complexity, and hotspots. An executive report may only show risk trends, remediation time, and pipeline reliability.

Do not add a metric just because the tool can export it. If readers do not know what decision changes when a number rises or falls, that metric likely does not belong in the primary view.

## 6. Always State Metric Definitions and Scope

A number is only meaningful when the reader knows how it was calculated.

Each metric should include metadata:

- Name and definition.
- Unit of measurement and calculation method.
- Numerator/denominator if it is a ratio.
- Scope: project, module, file, PR, new code, or overall codebase.
- Baseline and time period.
- Tool, analyzer version, and rule/profile configuration.
- Exclusions and handling of generated/vendor/test code.
- Threshold or target, along with the policy owner.
- Timestamp when data was collected and the corresponding analysis run.

For example, "82% coverage" does not provide enough information. You need to know whether it is line or branch coverage, overall codebase or new code, whether the report includes the full test suite, and which commit generated it.

### Example Metric Annotation

| Field | Illustrative Value |
|---|---|
| Metric | New-code branch coverage |
| Value | 84% |
| Definition | Executed executable branches / total executable branches within new-code scope |
| Scope | PR `#248`, source belonging to module `pricing` |
| Baseline | Merge base with `main` |
| Target | Minimum 80% per module policy |
| Source | Coverage report from test run `ci-248-3` |
| Freshness | Generated from the current commit SHA of the PR |

These values are illustrative examples. In real reports, use values from actual reports and active policies.

## 7. Separate New Code from the Overall Codebase

This is one of the most important distinctions when designing reports.

**New code** indicates the quality of the changed portion since the selected baseline. It supports PR decisions and tracks whether the team is adding new debt.

**Overall code** indicates the accumulated state of the repository. It supports debt payoff planning, hotspot management, and understanding long-term risk.

| Question | Appropriate Scope |
|---|---|
| Does this PR introduce a vulnerability or blocking issue? | New code / PR diff against baseline. |
| Does the coverage of newly added code meet the target? | New-code coverage. |
| How many open issues remain in the repository? | Overall codebase. |
| Which modules have large accumulated duplication or complexity? | Overall codebase, grouped by module. |
| Is legacy debt decreasing or increasing across releases? | Overall codebase trend with consistent baseline and configuration. |

Do not directly compare two ratios with different denominators. A repository with 61% overall coverage and 88% new-code coverage may be improving new parts while still carrying substantial legacy test debt. The report needs to show both so readers do not mistakenly believe legacy debt is already solved.

## 8. Presenting Trends Over Time

A snapshot shows the state at a single point in time. Trends help readers see which direction things are moving.

When plotting trends:

- Use consistent time windows and aggregation cadences.
- Keep metric definitions, baselines, and source scopes consistent across the comparison series.
- Annotate when analyzers were upgraded, profiles changed, thresholds adjusted, or baselines shifted.
- Display both absolute values and ratios when necessary.
- Do not mix PR, release, and full-scan data into one series if their scopes differ.
- Explain major shifts via releases, migrations, incidents, or process changes.

For example, a drop in finding count after changing an analyzer version may result from changed rules or broader exclusions rather than better code. Reports should annotate configuration changes so readers interpret them correctly.

### Metric Increases/Decreases Require Context

- Coverage increasing could be due to better tests, or due to removing source files from the denominator.
- Duplication decreasing could be due to refactoring, or due to generated code being excluded from scope.
- Complexity decreasing could be due to splitting functions, or logic simply being moved elsewhere.
- Finding count decreasing could be due to bug fixes, suppressions, or rule changes.
- Pipeline getting faster could be due to cache optimization, or due to skipping tests.

Do not simply color an increasing metric green or a decreasing metric red. Explicitly state the good/bad direction according to its definition and related evidence.

## 9. Designing PR Reports for Developers and Reviewers

A PR report needs to answer quickly whether the current change meets requirements and what the developer should do next.

### Recommended Contents

1. **Revision:** PR number, source/target branch, commit SHA, and analysis timestamp.
2. **Overall status:** pass, fail, error, pending, or skipped with reason.
3. **Blocking conditions:** which conditions failed, current values, and thresholds.
4. **New findings:** counts by severity/category and links to locations.
5. **Tests:** test suites executed, pass/fail/skipped counts, and report links.
6. **Coverage:** metric type, new-code value, baseline, and exclusions.
7. **Advisory:** warnings needing review that do not block merging.
8. **Next action:** owner or next remediation step.

### Sample PR Summary

```text
PR Quality Summary
Repository: orders-service
PR: #248  |  Commit: 9f2a...  |  Target: main
Analysis: 2026-12-13 14:20 UTC

Overall: FAIL

Blocking conditions
- New critical vulnerability: 1 (see finding SEC-104)
- New-code branch coverage: 78% (target: 80%)

Tests
- Unit tests: 246 passed, 0 failed
- Integration tests: 38 passed, 0 failed

Quality metrics
- New-code branch coverage: 78%
- New duplicated lines: 2.1%
- New high-severity maintainability issues: 0

Advisory
- 1 function exceeds the team's complexity guideline

Next actions
- Fix SEC-104 and add a regression test for the affected path.
- Add tests for the uncovered branch in PricingPolicy.

Reports: [analysis link] [test report] [coverage details]
```

This is a hypothetical sample. Values, rule names, and statuses in a real report must come from the CI report; do not copy sample numbers into real decisions.

### Do Not Turn a PR Summary into a Full Scanner Log Dump

Display only findings relevant to the PR and gate conditions. Existing or advisory findings can be linked to the repository-wide dashboard. If a finding has an exact location, use an annotation; if an aggregate metric has no specific line, use the summary/report instead of creating a fake inline comment.

## 10. Designing Reports for Teams and Tech Leads

A team report should help identify where to invest in improvements during the sprint or upcoming cycle.

Useful information:

- New findings by module, severity, and owner.
- Unresolved existing findings by age and risk level.
- Hotspots combining change frequency, churn, bug history, and complexity.
- Duplication in frequently changing modules.
- Coverage of new code and critical business areas.
- Technical debt items, estimated principal/interest, and remediation status.
- Triage/remediation time, overdue findings, and reopen rate.
- Pipeline issues causing slow feedback or flaky tests.

### Questions to Answer

- Which module generated the most new findings in the period?
- Is any debt item repeatedly slowing down feature work?
- Which findings recur due to the same root cause?
- Which debt carries high interest or large business impact?
- Which PRs need support from other teams?
- Did improvements in the previous period reduce bugs, review time, or change friction?

Do not rank modules solely by finding count. Combine with file count, LOC, change frequency, business criticality, and data quality to avoid skewed comparisons between large and small modules.

## 11. Designing Executive Reports

Managers need to understand impacts on delivery, risk, and resources. They typically do not need raw line-level findings, but they need access to evidence when required.

An executive report may include:

- **Release/portfolio risk:** number of releases or services with unresolved blocking conditions.
- **New-code health:** trends of new severe issues, coverage, and gate pass/fail rates.
- **Legacy debt:** high-impact hotspots or debt items that are overdue.
- **Delivery friction:** CI duration, feedback wait times, flaky tests, and remediation lead time.
- **Trend:** monthly/quarterly changes, annotated with baseline and policy changes.
- **Decisions needed:** resources, owners, deadlines, or risk acceptance decisions.

### Executive Reports Should Not

- Put hundreds of findings on the front page.
- Use a single "quality score" without explaining its components.
- Compare teams by absolute finding counts without considering size and scope.
- Hide uncertainty, failed reports, or stale data.
- Use technical metrics to judge individual productivity.

The goal is to help management make decisions on risk and investment, not turn metrics into a leaderboard of people.

## 12. Designing a Release Readiness Report

Before a release, the responsible owner needs to know whether mandatory conditions have been met and what risks remain accepted.

| Section | Contents |
|---|---|
| **Release identity** | Version, commit/tag, branch, timestamp, and artifact. |
| **Required checks** | Build, tests, security scans, quality gate, and compatibility checks. |
| **Blocking findings** | Unresolved findings, risk level, owner, and decision. |
| **Quality metrics** | Coverage, duplication, and complexity per defined scope. |
| **Known limitations** | Tests not run, unanalyzed components, incomplete data. |
| **Accepted risks** | Rationale, mitigations, approver, and review deadline. |
| **Go/no-go decision** | Decision, approver, and supporting evidence. |

A release report must distinguish "passed the gate" from "approved for release under an exception." If there is an accepted risk, do not display it as an unqualified pass; clearly record the remaining risk and the accountable person.

## 13. Presenting Statuses and Meaningful Colors

Colors and icons aid quick scanning, but they do not replace labels and explanations.

Recommendations:

- Use clear statuses such as `PASS`, `FAIL`, `ERROR`, `PENDING`, or `ACCEPTED RISK`.
- Always include text explaining which condition triggered that status.
- Do not use the same color for a failed state and a missing-data state.
- Do not rely on color alone to convey meaning; add text/icons for accessibility.
- Place thresholds and units next to metrics instead of forcing readers to look in another document.
- Use consistent colors across PR summaries, dashboards, and release reports.

An error status differs from a fail status: error means no reliable result was produced because the system did not complete; fail means evaluation completed and conditions were not met. Unknown or stale data must also be clearly indicated.

## 14. Charts and Data Presentation

Choose chart types based on the question, not the dashboard creator's preference.

| Question | Suitable Presentation | Avoid |
|---|---|---|
| Trend over time? | Line chart with baseline and policy-change annotations. | Connecting points from different scopes without notes. |
| Distribution by severity/module? | Bar chart or sortable/filterable table. | Pie chart with too many tiny slices. |
| Which module needs attention? | Hotspot table with impact, change frequency, and owner. | Ranking by a single metric. |
| Which condition failed the gate? | Condition list with actual value, threshold, and link. | An overall gauge that does not explain the cause. |
| What status are issues in? | Stacked bar or table by status/age. | Total issue count without separating open, accepted risk, and resolved. |
| Compare new code and overall? | Two separate columns/series with denominators stated. | Merging into a single percentage. |

### Tables Are Often Better Than Charts

When readers need to locate modules, owners, rule IDs, or actions, tables can be more useful than charts. Allow sorting/filtering by severity, age, module, and owner; provide links to the original findings. Do not use charts to obscure details needed for remediation.

## 15. Data Quality and Freshness of Reports

A polished report with wrong or stale data can lead to worse decisions than having no report at all.

Each report should record:

- Last updated timestamp and synchronization status.
- Analyzed commit SHA, branch, PR, or release.
- Analysis ID/run ID and tool/analyzer version.
- Quality profile/policy version.
- Baseline and source scope.
- Number of analyzed modules/files and excluded scopes.
- Any required reports that are missing or incomplete.
- Known data limitations.

### Handling Missing or Erroneous Data

- Do not replace a missing metric with 0 if 0 means zero findings.
- Do not treat an empty scanner report as a pass without verifying source scope.
- Do not reuse an old coverage report for a new commit.
- Do not mix results from multiple SHAs into a single snapshot.
- Record error/unknown status when an analyzer or service fails to complete.
- If the most recent available data must be used, clearly display data age and the reason.

### Consistency Checks

Before publishing, verify whether reports share the same revision, scope, and metric definitions. For trend dashboards, log analyzer, profile, baseline, and exclusion changes to explain sudden jumps.

## 16. From Metrics to Action

A metric is only useful when it leads to an actionable decision or an investigable question.

Examples:

| Observation | Next Question | Potentially Appropriate Action |
|---|---|---|
| New-code coverage drops | Which modules have untested new branches? | Add tests for risky flows; review test scope. |
| Duplication rises in hotspots | Do the clones share the same business meaning? | Verify and refactor with protective tests if appropriate. |
| High complexity and recurring bug fixes | Is there a root cause in responsibilities or dependencies? | Create debt item, split logic, and add regression tests. |
| New critical finding | What is the execution path and blast radius? | Urgent triage, containment, and remediation. |
| CI duration increases | Which step is slow or retrying frequently? | Optimize task graph, cache, or runners after verification. |
| Many overdue findings | Is an owner, effort allocation, or prioritization decision missing? | Escalate, break down remediation, or review capacity. |

Reports should have an owner or an intake mechanism for actions. A chart showing rising duplication without a module, owner, or link to clone groups typically raises awareness without driving improvement.

## 17. Avoiding Misleading Composite Quality Scores

Some dashboards create an overall score by summing or averaging coverage, issues, duplication, and complexity. This is easy to read but carries major risk: a good metric can mask a critical risk.

For example, high coverage cannot compensate for a critical vulnerability. Low duplication does not prove an API is secure. Low complexity does not prove data is protected.

If an organization still requires a composite metric:

- Publish the formula, weights, and limitations.
- Keep mandatory conditions separate; do not allow compensation.
- Show the components and trends, not just a final number.
- Do not use that score to rank individuals or teams when size/scope differ.
- Verify whether changes in the score correspond to real improvements.

Typically, a panel showing a few individual metrics alongside a clear gate status is more trustworthy than a single composite score.

## 18. End-to-End Example: Quality Report for a Release

A team is preparing to release `orders-service 4.2.0`. CI reports show:

- Build and unit/integration tests all pass on the release candidate SHA.
- No new blocking vulnerabilities.
- One existing high finding remains in a legacy module with a valid accepted-risk record.
- New-code branch coverage meets the 82% target; overall line coverage is 64%.
- Duplication in new code decreased slightly; overall codebase duplication remains high in the legacy module.
- The pipeline had one flaky job that succeeded on retry, though the monthly flaky rate is rising.

### View for the Release Owner

Status: required checks passed; there is one existing accepted risk that must be recorded in the release decision. The release owner checks the approver, mitigations, and review date of the exception before deciding.

### View for the Tech Lead

Next priorities: log a debt item for the legacy module, review duplication hotspots, and investigate why flaky jobs are increasing. New-code coverage meets target, while low overall coverage indicates remaining accumulated test debt.

### View for the Developer/Reviewer

The PR report shows only new findings, test results, new-code coverage, and gate conditions. Developers working on the legacy module open the detailed dashboard to inspect older findings and history.

A single dataset presented across three views helps each role make appropriate decisions without creating three conflicting metric systems.

## 19. Quality Report Structure Template

A team or release report can follow this structure:

```markdown
# Quality Report — <project / release>

## 1. Decision summary
- Overall status:
- Main risks:
- Decisions required:
- Data freshness / analyzed revision:

## 2. Scope and method
- Repositories / modules:
- Commit, branch or release:
- New-code baseline:
- Analyzer and profile versions:
- Exclusions / limitations:

## 3. Quality gate and required checks
- Pass / fail / error / accepted risk:
- Failed or waived conditions:
- Owners and due dates:

## 4. New-code health
- New findings by severity:
- New-code coverage:
- New duplication / complexity:

## 5. Overall codebase and technical debt
- Open findings and age:
- Hotspots:
- Principal / interest estimates:
- Remediation progress:

## 6. Delivery and pipeline health
- CI duration:
- Failure / retry / flaky test trends:
- Time to triage / remediate:

## 7. Actions and decisions
- Action:
- Owner:
- Priority:
- Due date:
- Acceptance criteria:

## 8. Evidence links
- Analysis reports:
- Test / coverage reports:
- Findings / PRs / incidents:
```

This is a suggested structure. A PR summary can be much shorter; an executive report can bring the decision summary and risk trends to the top. Keep data sources and metric definitions consistent so views can be cross-referenced.

## 20. Report Security and Access Control

Quality reports can contain internal module names, dependency trees, source paths, vulnerability details, operational information, or details about production systems. Not every reader needs permission to view all details.

Apply:

- Role-based access control on a need-to-know basis.
- Executive reports using aggregated data; security details shared only with authorized groups.
- Never include secrets, tokens, personal data, or sensitive payloads in reports.
- Link to origin systems with access control instead of copying full logs.
- Define report retention and deletion policies per organizational standards.
- Maintain audit logs for accepted-risk changes, gate overrides, and sensitive access where required.
- Be cautious when sharing reports on public PRs or untrusted forks.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using one dashboard for every reader. | Developers lack detail; managers are overwhelmed by raw findings. | Design views around decisions. |
| Starting from every metric the tool outputs. | Reports are long without clear actions. | Start from the audience's questions and decisions. |
| Showing percentages without definitions. | Readers compare mismatched scopes or denominators. | State metric type, baseline, scope, and source. |
| Merging new code and overall code. | Legacy debt is hidden or new PRs are judged unfairly. | Display the two scopes separately. |
| Using a single quality score. | Good metrics compensate for critical risks. | Show mandatory conditions and component metrics. |
| Comparing teams by absolute finding counts. | Large teams or broad repositories are penalized. | Normalize by scope and consider context. |
| Omitting timestamp and commit. | Readers use stale reports for new decisions. | Attach SHA, analysis ID, and freshness. |
| Assuming a metric decrease means better code. | Exclusion or analyzer changes can create artificial trends. | Annotate config changes and verify evidence. |
| Lacking an owner or next action. | Reports only create awareness without changing outcomes. | Link findings/debt items with owners and done criteria. |
| Sharing sensitive details too broadly. | Exposes information about source, vulnerabilities, or systems. | Enforce permissions and link to controlled sources. |

## 22. Audience-Driven Report Design Checklist

### Audience and Decisions

- [ ] Primary audience and the decisions they need to make are clearly identified.
- [ ] Reports have an appropriate level of summary and do not dump raw findings into every view.
- [ ] Links lead from summaries to detailed evidence.
- [ ] Update cadence matches the rate of change and risk level.

### Metrics and Context

- [ ] Each metric has a definition, unit, scope, and baseline.
- [ ] New-code and overall metrics are presented separately.
- [ ] Update timestamp, commit SHA, analysis ID, and tool/profile versions are present.
- [ ] Thresholds and pass/fail/error/unknown statuses are explained.
- [ ] Analyzer, profile, exclusion, or baseline changes are annotated in trends.
- [ ] No composite score is used to hide mandatory risks.

### Actions and Governance

- [ ] Findings and debt items have owners or receiving teams.
- [ ] Reports specify next actions, priorities, and deadlines where appropriate.
- [ ] Accepted risks and exceptions have approvers, mitigations, and review dates.
- [ ] Missing or stale data is clearly marked rather than replaced with misleading values.
- [ ] Access control, sensitive data, and retention are managed.
- [ ] There is a way to evaluate whether the report helps decisions and improves outcomes.

An effective quality report is not the one with the most metrics. It is the one that helps the right people understand the right situation, see the evidence, and make the next decision. By designing from the audience, clearly separating new code from the overall codebase, explaining definitions and data freshness, and tying results to owners and actions, continuous inspection becomes part of an improvement workflow rather than just a dashboard generator.
