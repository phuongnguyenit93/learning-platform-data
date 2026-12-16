# Do Not Use Alert Counts or Lines of Code to Rank Individuals

Continuous inspection generates a wealth of data: finding counts, severities, lines of code, coverage, duplication, complexity, resolution time, and quality gate statuses. These data points are valuable for understanding codebase health and finding areas to improve. However, alert counts or lines of code alone cannot be used to rank developers, measure individual productivity, or judge who performs better.

Alert counts depend on rules, quality profiles, scanner versions, source scope, baselines, and legacy code history. A developer working on a legacy module may receive far more findings than someone working on a new module, even if both write code with equal care. LOC also fails to measure value contributed: a great change might delete thousands of duplicated lines, replace verbose code with a compact abstraction, or prevent a bug with a few validation lines.

Metrics should help teams ask the right questions about the system: which problems recur, which processes generate bugs, whether test evidence is sufficient, whether findings are handled promptly, and which changes make quality sustainable. When metrics are turned into individual leaderboards, organizations invite number-chasing behavior, erode collaboration, and destroy data integrity.

## 1. Distinguishing quality measurement from individual evaluation

Code quality measurement observes technical state and development workflow effectiveness. Individual evaluation is a separate decision requiring rich context and multi-dimensional evidence. Never use a single technical metric as a proxy for a person's skill or value.

| Purpose | Appropriate question | How to use data |
|---|---|---|
| Codebase health | Which modules have large issue backlogs or high complexity? | Aggregate by module, issue type, severity, and trend. |
| Policy effectiveness | Which rules generate many false positives or low value? | Analyze by rule, profile, and triage outcomes. |
| Process efficiency | Are new findings triaged and resolved on time? | Measure flow, backlog age, and response times at the team level. |
| CI reliability | Do analyses, tests, and reports run completely? | Track analysis success, test evidence, and pipeline latency. |
| Technical improvement | Which changes reduced duplication or improved testability? | Compare before/after with consistent scope and baseline. |
| Supporting developers | Where or in which skills is someone encountering difficulties? | Discuss privately with code context and support needs; never rank by count. |

A dashboard may show that the billing module has a large code smell backlog. That suggests inspecting module structure, time allocated for remediation, and ownership boundaries. It does not prove the developer owning that module is performing poorly.

### 1.1. The unit of analysis must match the question

Before choosing a metric, define what you want to understand and which unit can influence the outcome:

- System or product area: system-wide quality trends.
- Repository or module: where issues arise and owners are needed.
- Team or workflow: how reviews, testing, and remediation are organized.
- Pull request or change: impact of a specific modification.
- Rule or scanner: signal quality and tool coverage.

Do not convert a module-level metric into an individual judgment merely because commits are traceable to an author. Code is produced through reviews, pairing, reuse, design decisions, incident response, and many forms of collaboration. A commit author is not necessarily solely responsible for technical outcomes.

## 2. Why alert counts do not measure individual performance

Finding counts result from interactions among source code, scanners, rules, configurations, and issue history. They are not a direct measure of bugs created by a developer.

### 2.1. Counts depend on analysis scope

A module with more files and lines of code naturally has more surface area for findings than a small module. If one team analyzes only production source while another also analyzes generated source or multiple languages, total finding counts cannot be compared directly.

Influencing factors include:

- Number of files, LOC, and modules analyzed.
- Languages, frameworks, and scanner support levels.
- Whether production, test, generated, and vendor code are in scope.
- Exclusions and inclusions.
- Enabled rules, severities, and parameters.
- Scanner/analyzer versions.
- Baselines and new code definitions.
- Duplicate issue detection and lifecycle state tracking.

When a team enables more security rules, finding counts may rise even with unchanged source code. That reflects stronger observability, not declining developer quality.

### 2.2. Legacy debt creates unfair comparisons

A developer assigned to maintain an older module may encounter hundreds of findings lingering for years. A developer building features in a greenfield module may see only a handful of alerts. Comparing total findings by module owner rewards taking low-debt areas and penalizes tackling hard assignments.

To evaluate fairly, distinguish:

- Existing findings present before the person took ownership.
- New findings appearing in the change under review.
- Findings surfaced due to recently changed rules/profiles.
- Findings inherited from shared code or dependencies.
- Findings fixed during refactoring or remediation efforts.

Even new findings on a PR require reviewing code context, reviews, product requirements, and technical constraints. Do not automatically attribute every finding to the commit author.

### 2.3. Findings vary widely in severity and cost

A minor code smell, a correctness bug, and a vulnerability cannot be counted as equal units of work. One finding may take minutes to fix; another demands architectural analysis, API changes, data migrations, or cross-team coordination.

Raw alert counts fail to reflect:

- Severity and exploitability.
- Reproduction difficulty.
- Blast radius.
- Remediation cost and regression risk.
- Whether multiple modules require coordinated changes.
- Whether the finding was already addressed by another change.

### 2.4. Alerts are not confirmed bugs

Scanners can generate false positives, security hotspots needing review, duplicate findings, or alerts inapplicable to specific frameworks. Raw untriaged alert counts do not equal real bugs.

A team with strong triage discipline may record more findings than a team ignoring reports. Using counts to rank teams or individuals inadvertently incentivizes ignoring or suppressing alerts.

## 3. Why LOC does not measure productivity or value contributed

LOC measures only text volume under a specific counting rule. It does not measure problem difficulty, correctness, maintainability, user impact, or risk reduction.

### 3.1. More code does not mean more value

A change can create value by:

- Deleting duplicated logic.
- Replacing manual code with a clear abstraction.
- Adopting a battle-tested library instead of custom code.
- Automating workflows that previously needed verbose scripts.
- Fixing a race condition with a small surgical change.
- Adding tests to prevent regressions.
- Simplifying structure and reducing conditional branches.

In these cases, LOC may decrease while quality and maintainability increase.

### 3.2. LOC depends on languages and tooling

Implementing a feature takes different line counts across languages, frameworks, code generators, formatters, and coding styles. Java, Kotlin, SQL, YAML, and declarative languages cannot be compared via raw line counts.

Generated code, vendored sources, boilerplate, and formatting inflate LOC without reflecting design effort. A refactoring that simply changes line wrapping can swing line counts dramatically.

### 3.3. LOC encourages undesirable behavior

If an organization rewards line counts or commit counts:

- Developers may write verbose code rather than simplifying.
- Refactoring that deletes code gets perceived as lower productivity.
- Changes get split into unnecessary small commits.
- Testing, documentation, and code reviews are undervalued.
- Pairing, mentoring, and incident support go unrecognized.
- Teams avoid architectural fixes or technical debt cleanup.

A metric tied to rewards or penalties will be gamed in ways that destroy its original intent. That is why LOC must never serve as an individual productivity quota.

## 4. Using metrics to improve systems instead of ranking people

Metrics are useful when tied to a concrete improvement decision. Every dashboard should answer: what problem is happening, where is the evidence, who can improve systemic conditions, and how do we verify the change worked?

### 4.1. Appropriate metric groups

| Group | Examples | Improvement question |
|---|---|---|
| Quality findings | New findings by type/severity, issue aging, confirmed ratio | Which rules need tuning? Which areas need remediation? |
| Test evidence | Line/branch coverage, test failures, flaky rate, suite availability | Do tests protect critical behavior? |
| Maintainability | Duplication, complexity, coupling, or debt trends | Which areas are hard to change and need refactoring? |
| Delivery flow | PR lead time, review wait, rerun rate, queue wait | Is the feedback loop slowing down changes? |
| Reliability | Regressions, escaped defects, incident recurrence | Which controls are letting issues slip through? |
| Tool reliability | Analysis success, stale results, source scope completeness | Are scanners providing accurate and complete evidence? |
| Remediation flow | Triage time, owner assignment, resolution time by priority | Is the backlog handled according to risk? |

Not every group needs measuring at once. Pick metrics tied to improvement goals and reliable data collection. Avoid dashboards packed with numbers that nobody uses for decisions.

### 4.2. Measure trends instead of single snapshots

A single snapshot does not show whether quality is improving or scope simply shifted. Track over periods:

- New findings and resolved findings.
- Open backlog by priority.
- Coverage on new code.
- Duplication/complexity by module.
- Rate of valid analyses.
- Finding resolution time.

Annotate milestones when rules, profiles, scanner versions, exclusions, or baselines change. Otherwise, a spike in findings from enabling a new rule may be misread as codebase degradation.

### 4.3. Combine numbers with qualitative evidence

To understand root causes, inspect code samples, review findings, talk to the team, and examine architecture. Metrics merely point where to investigate; they rarely explain the full cause.

For example, rising complexity in a module might stem from:

- Adding a new business flow.
- A legacy API accumulating multiple responsibilities.
- Missing shared abstractions.
- A necessary exception-handling branch.
- An analyzer upgrade computing complexity differently.

Looking at complexity numbers alone cannot determine whether refactoring is needed or who caused the issue.

## 5. Choosing appropriate aggregation units

Certain metrics belong at the module or team level because that is where authority exists to alter design and workflows.

### 5.1. System or product area level

Suitable for viewing:

- New finding trends.
- Proportion of critical issues.
- Quality gate health.
- Analysis/test reliability.
- Backlog by priority.
- Impact on CI and releases.

Purpose is identifying trends and prioritizing technical investments.

### 5.2. Repository or module level

Suitable for viewing:

- Findings by type and severity.
- Coverage/duplication/complexity by scope.
- Source files and analysis completeness.
- Backlog age and remediation flow.
- Owners and improvement plans.

This is the right level for technical planning because modules have relatively clear boundaries and owners.

### 5.3. Team or workflow level

Suitable for viewing:

- PR analysis latency.
- Rate of required test suites executed.
- Triage coverage.
- Review wait times.
- Reruns due to infrastructure errors.
- Rate of findings fixed before merge.

Goal is improving team coordination, pipeline setup, and time allocation.

### 5.4. Individual level

Do not build leaderboards by finding count, LOC, commit count, or PR count. If individual data is needed for coaching, use it in private conversations with full context:

- Which area is the person working in?
- How difficult and debt-heavy is the assignment?
- Do they need support with rules, testing, or architecture?
- Are they contributing via reviews, mentoring, pairing, or incident response?
- Which external conditions affect the work?

The purpose is identifying support and growth opportunities, not turning scanner output into performance scores.

## 6. Standardizing metrics before comparison

Even when comparing modules or teams, metrics need clear definitions. Otherwise, reports produce misleading conclusions.

### 6.1. Specify numerator, denominator, and scope

Examples:

| Metric | Must define |
|---|---|
| Finding count | Unique findings or observations? Open only or including resolved? Which scope? |
| Finding density | Which findings over which KLOC? Are generated/test/vendor sources in denominator? |
| Coverage | Line or branch? How are executable lines defined? Which revision does the report match? |
| Duplication | Minimum tokens/lines per block? Which file types included? |
| Complexity | Cyclomatic or cognitive? Per function, file, or module? |
| Remediation time | Starts at first seen, triage, or ticket accepted? Ends at close or scan-verified resolved? |

Never present a percentage or total without its definition and data source.

### 6.2. Normalization does not eliminate context

Findings per KLOC helps view modules of differing sizes, yet does not guarantee absolute fairness. Two modules differing in criticality, language, age, and source mix still hold different contexts.

Use ratios as a supplemental view while showing absolute counts, scope, criticality, and data reliability. Never use a single ratio to rank teams.

### 6.3. Track definition changes

When scanners, analyzers, profiles, or calculation formulas change, record versions and effective dates. You may need to rerun the same revision with old and new configs to estimate impact.

If series cannot be made equivalent, mark discontinuities on dashboards. Never connect two semantically different metric series as if they were the same measurement.

## 7. Measuring findings without turning them into scorecards

Findings should be analyzed by usefulness, severity, and handling flow.

### 7.1. Separate new findings from existing backlogs

Track:

- New findings on new code.
- Existing findings in legacy code.
- Confirmed findings.
- False positives and not applicable items.
- Active accepted risks.
- Findings fixed and scan-verified.
- Reopened findings.

Separating these states relieves teams from pressure to lower raw counts via suppressions or closing tickets without code fixes.

### 7.2. Categorize by severity and priority

Severity describes technical seriousness; priority reflects handling order in context. A P1 finding needs a clear owner and plan. A large P3 backlog can be chipped away incrementally when touching related areas.

Do not sum all findings into one score. Report counts by category and priority alongside backlog age and handling status.

### 7.3. Evaluate rule quality

For each rule, examine:

- Number of findings generated.
- Confirmed rate post-triage.
- False positive/not applicable rate.
- Severity of confirmed findings.
- Triage time.
- Runtime and language/framework scope.
- Positive/negative fixtures.

This data tunes scanner configurations and developer guidance. Never use per-rule finding counts to judge who writes poor code.

## 8. Measuring LOC for limited purposes

LOC remains useful in certain technical analyses, provided it is clearly framed solely as a source-size characteristic.

### 8.1. Where LOC can be useful

- Estimating module or source scope size.
- Checking whether scanners suddenly skipped large portions of source.
- Monitoring finding rates relative to code size within a fixed scope.
- Identifying fast-growing modules needing boundary reviews.
- Estimating system-wide refactoring scope.

### 8.2. Where LOC must not be used

- Ranking developers by lines added/deleted.
- Evaluating productivity or work ethic.
- Comparing across different languages or frameworks.
- Evaluating design quality.
- Assessing the value of reviews, mentoring, test design, or incident response.
- Setting quotas for lines written per sprint.

### 8.3. Specify the counting method

If using LOC in technical dashboards, specify:

- Physical lines vs. logical statements.
- Whether blank/comment lines are counted.
- Whether generated/vendor/test sources are in scope.
- Counting tool and version.
- Measurement timestamp and commit.

When comparing before/after, keep the same counting method and source scope. Formatter or generator updates can shift LOC without functional changes.

## 9. Avoiding metric gaming and side effects

When a metric ties to rewards, penalties, or rankings, people naturally optimize the numbers instead of technical goals. This does not require malicious intent; it is a rational response to incentives.

### 9.1. Behaviors that may emerge

| Misused metric | Potential behavior | Harm |
|---|---|---|
| Finding count | Disabling rules, adding suppressions, or avoiding debt-heavy modules. | Risks hidden and data loses trustworthiness. |
| Rising LOC | Writing verbose code, boilerplate, or splitting changes. | Harder to maintain and review code. |
| Falling LOC | Avoiding adding tests or needed refactors to avoid appearing less productive. | Quality and behavioral protection degrade. |
| Commit/PR count | Splitting changes unnecessarily. | Increases review and pipeline overhead. |
| Coverage percentage | Writing weak assertions or tests that only touch lines without verifying behavior. | Numbers climb while defects persist. |
| Closed issue count | Closing tickets before scan verification or marking accepted risk. | Backlog looks cleaner while problems remain unresolved. |
| Remediation time | Cherry-picking easy findings to close fast. | Difficult, critical issues get delayed. |

### 9.2. Principles to reduce gaming

- Never tie a single metric to individual rewards or penalties.
- Combine multiple evidence sources and evaluate in context.
- Publish definitions, denominators, and metric limitations.
- Monitor both quality and side effects.
- Review changes to rules, exclusions, and suppressions.
- Evaluate outcomes at team/system level when ownership is collaborative.
- Allow teams to explain legitimate variations.
- Never establish LOC, commit, or finding-count quotas.

### 9.3. Do not turn dashboards into individual surveillance tools

Continuous inspection dashboards belong to engineering: finding risky modules, rules needing tuning, test gaps, and pipeline bottlenecks. Never publish ranked developer leaderboards by alert count, LOC, complexity, or closed issues.

When investigating a specific change, accountable people can inspect commits, reviews, and related findings. That traceability serves technical problem-solving, not automated individual performance judgments.

## 10. Building a team-level improvement scorecard

A useful scorecard combines quality outcomes, process reliability, and handling capacity.

Example:

| Goal | Metric | How to read |
|---|---|---|
| Introduce no new risks | New P1/P0 findings on PRs | Track by module and trend; inspect confirmed findings. |
| Increase test evidence | New-code coverage and required suite availability | Read alongside test quality and behavior assertions. |
| Selectively pay down debt | P1/P2 backlog by module, duplication/complexity trends | Prioritize critical areas and actively edited code. |
| Triage on time | Triage coverage and age by priority | Evaluate team-level flow, not tied to individuals. |
| Keep feedback fast | PR analysis p95 and queue wait | Locate CI/scanner bottlenecks. |
| Increase tool reliability | Analysis success, scope completeness, report freshness | Never treat missing evidence as a pass. |

Scorecards need team-level goals and owners. They are not weighted point formulas to rank teams; metrics can conflict and demand interpretation.

### 10.1. Balancing leading and lagging indicators

Leading indicators give early signals of process health—such as full test suite runs, triaged findings, valid rule mappings, and completed reviews.

Lagging indicators capture realized outcomes—such as escaped defects, incidents, regressions, or lingering backlogs.

Looking solely at lagging indicators warns teams too late. Looking solely at leading indicators creates false confidence while bugs reach production. Combine both to evaluate the system.

### 10.2. Do not optimize one metric at another's expense

Rising coverage accompanied by rising flaky tests is not clear improvement. Closing findings rapidly alongside a high reopen rate points to non-durable fixes. Lowering queue waits by dropping required rules is an invalid optimization.

Review the scorecard as an interconnected system of signals, not independent targets.

## 11. Example: two modules with different alert counts

Suppose Module A is a legacy service with 80,000 LOC, many legacy rules, and 240 open findings. Module B is a newer service with 12,000 LOC and 25 open findings.

You cannot conclude Team A performs worse than Team B. Before judging, ask:

- Do both modules use the same scanner/profile/version?
- Are source scopes and exclusions identical?
- Are Module A's findings mostly existing debt?
- Does Module A have mostly security/correctness findings or maintainability issues?
- Is Team A steadily shrinking backlog and blocking new findings?
- Is Module B actually fully analyzed with test evidence?
- Are criticality, history, and business complexity comparable?

A thorough report might show:

- Module A has 240 old findings, yet only 4 new findings this period; 3 P1 findings were fixed and scan-verified.
- Module B has 25 findings, yet analysis scope covers only part of the source due to incomplete configuration.

Here, Module A's raw total is higher while its quality controls may be working better. Module B needs scope fixed before results can be evaluated.

## 12. Example: LOC decreases while quality improves

A team refactors an order-processing module:

- Deletes 1,200 lines of duplicated logic.
- Creates a shared abstraction.
- Adds tests for critical error branches.
- Lowers complexity in several functions.
- Increases coverage on new code.
- Reduces maintainability findings in the refactored area.

Dropping LOC does not signal low productivity. It provides evidence of eliminating duplication and lowering maintenance cost. Verify behavior, tests, and change reviews to conclude whether the improvement is durable.

## 13. Metric review workflow in improvement meetings

A review session should start from improvement questions rather than rankings.

### Step 1: State the goal

Example: reduce new security findings in the identity module or reduce p95 PR analysis time.

### Step 2: Verify data reliability

Confirm analyses, source scope, baselines, profiles, test reports, and metric definitions. If data is incomplete, document limitations before interpreting.

### Step 3: Examine trends and groupings

Break down by module, issue type, severity, priority, and time. Separate new findings from existing backlogs.

### Step 4: Find root causes

Inspect sample findings, code context, review feedback, pipeline logs, and developer input. Never guess causes from a single aggregate number.

### Step 5: Choose system/team-level actions

Examples: add rule fixtures, fix source mappings, provide test templates, allocate remediation time, or optimize queues.

### Step 6: Define verification

Set outcome metrics, scope, measurement period, and owners. Specify side effects to monitor.

### Step 7: Post-change review

Compare on the same scope/baseline when possible. Record policy/tool changes to explain discontinuities.

## 14. Privacy and governance of measurement data

Metrics may link to commit authors, reviewers, or tickets. Organizations must govern collection purposes, access rights, and retention periods.

Appropriate principles:

- Collect data necessary for quality and operational goals.
- Prefer module/team aggregation over individual profiles.
- Restrict access to personally identifiable data.
- Never use scanner data as automated HR scoring systems.
- Explain metric purposes and limits to participants.
- Allow viewing source data and fixing mapping errors.
- Provide a feedback channel when dashboards misassign ownership.
- Comply with internal data policies and applicable regulations.

If a finding is misattributed to the wrong module or author due to renames, merges, generated code, or ownership mappings, fix the source data or mapping. Never make decisions about people using data known to be flawed.

## 15. Questions to ask instead of "who has the most alerts?"

| Question to avoid | More useful question |
|---|---|
| Who creates the most findings? | Which module has high confirmed new findings and what is the cause? |
| Who writes the most LOC? | Which changes create value, reduce risk, or make the system easier to maintain? |
| Who closes the most issues? | How sustainably is the prioritized backlog being handled? |
| Which team has the highest coverage? | Do tests verify critical behaviors and share the same report scope? |
| Who has the highest complexity? | Which functions or modules are hard to change and need design improvement? |
| Who finishes PRs fastest? | Where are reviews, CI, and coordination creating wait times? |
| Who has the fewest alerts? | Is analysis complete, is the profile right, and are issues triaged? |

These better questions focus on technical conditions and processes the team can improve. They also create room for contextual explanations instead of attributing individual blame from raw numbers.

## 16. Common mistakes

**Ranking developers by finding count:** ignores scope, legacy debt, rules, and difficulty. Aggregate findings by module/type/priority to improve systems.

**Treating LOC as output:** incentivizes verbose code and penalizes refactoring. Use LOC only as a clearly defined size attribute.

**Comparing teams by total alert count:** large modules or thorough rule coverage naturally yield higher counts. Standardize scope and inspect multiple dimensions.

**Using raw untriaged findings:** false positives and duplicates skew results. Separate confirmed, false positive, accepted risk, and needs investigation.

**Ignoring legacy debt:** penalizes maintainers of older modules. Separate new code, existing code, and changed legacy code.

**Using a single density ratio to rank:** denominators do not remove differences in criticality, language, and complexity. Use ratios as supplemental signals.

**Rewarding coverage percentages:** encourages weak tests written just to bump numbers. Inspect test behavior, assertions, and defect escapes alongside coverage.

**Counting closed issues as individual achievement:** issues may be merged, transitioned, or worked on by multiple people. Evaluate remediation flow at team level.

**Failing to annotate scanner/profile changes:** leads to misread trends. Version configurations and mark effective dates.

**Publishing leaderboards:** fuels unhealthy competition and erodes collaboration. Use dashboards to spot technical issues, not rank people.

**Ignoring hard-to-measure work:** reviews, mentoring, design, incident response, and helping teammates do not show up cleanly in LOC or finding counts. Use conversations and multi-dimensional evidence.

## 17. Checklist for responsible metric usage

- [ ] Measurement purpose is stated before choosing metrics.
- [ ] Metrics attach to the right unit: system, module, team, workflow, or change.
- [ ] Finding counts or LOC are never used to rank individuals.
- [ ] New findings are separated from legacy backlogs.
- [ ] Raw findings are distinguished from confirmed, false positive, accepted risk, and duplicate.
- [ ] Rules/profiles, scanner versions, source scope, and baselines are recorded.
- [ ] Metrics have clear numerators, denominators, units, and sources.
- [ ] Coverage is viewed alongside test quality and behavior evidence.
- [ ] LOC is used solely for bounded size/technical analysis purposes.
- [ ] Trends are observed over time with markers for configuration changes.
- [ ] Dashboards never expose individual leaderboards or LOC/commit quotas.
- [ ] Scorecards combine leading and lagging indicators.
- [ ] Conflicting metrics are examined together.
- [ ] Quantitative results are supplemented with code reviews and qualitative context.
- [ ] Improvement actions have owners, deadlines, and verification criteria.
- [ ] Personally identifiable data is governed by purpose and access controls.
- [ ] Incorrect mappings or incomplete data can be challenged and fixed.

Alert counts and lines of code provide partial insight into a codebase, yet never measure an individual's skill or value. Use them to understand scope, trends, and systemic improvement opportunities; combine them with severity, test evidence, remediation flow, scanner reliability, and team feedback. When metrics are kept from becoming scoreboards, continuous inspection helps organizations raise code quality while encouraging refactoring, collaboration, and tackling tough problems.
