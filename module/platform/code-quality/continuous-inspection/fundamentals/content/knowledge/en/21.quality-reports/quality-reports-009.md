# Avoiding Misleading Scorecards or Hiding Missing Data

## 1. Why Can Quality Scorecards Be Misleading?

Continuous inspection reports often roll up coverage, duplication, complexity, findings, dependency risks, and quality gates into dashboards or scorecards. Scorecards help readers grasp the situation quickly, yet can lead them to wrong conclusions if figures are missing, stale, scoped differently, or combined improperly.

A dashboard showing "92/100" looks clear, yet viewers need to know:

- Which metrics were actually measured?
- Which metrics are missing or stale?
- Are denominators and calculation scopes consistent across modules?
- Is a severe finding being masked by high scores in other metrics?
- Does the composite score reflect real risk or merely arbitrary weight choices?
- Do figures belong to the same commit, timestamp, and configuration?

A good scorecard must help readers understand both what is known and what is unknown. **Missing data must be displayed as missing; never silently turn it into zero, pass, or a healthy average score.**

The goal of this lesson is designing honest, explainable, and actionable reports. Composite scores are only secondary presentation aids; underlying evidence, metric definitions, and data states must remain traceable.

## 2. Distinguishing Scorecards, Metrics, and Quality Gates

These three concepts serve distinct purposes:

- **Metric/measure:** a number measured under a specific definition, e.g., new-code coverage is 84% or new blocker findings equal 1.
- **Quality gate:** a set of policy conditions deciding whether an analysis passes. Gates can enforce mandatory conditions and must not be replaced by an average score.
- **Scorecard:** a presentation of metrics, statuses, trends, and completeness helping readers assess overall standing.

| Component | Key Question | Example |
|---|---|---|
| Metric | What was measured? | Coverage 84%, duplication 3.2% |
| Gate condition | Are mandatory thresholds met? | New-code coverage >= 80% |
| Scorecard | What is the overall state and is the data trustworthy? | Coverage passes, security has new findings, dependency scan stale |

A project may show a generally favorable scorecard yet still fail its quality gate due to a mandatory security condition. There is no contradiction: scorecards provide a multi-dimensional view, while gates enforce specific policies.

Never turn a quality gate into a composite number allowing high coverage scores to offset a critical vulnerability. Mandatory conditions must remain visible separately.

## 3. Six Data States to Distinguish

Before computing scores or plotting charts, determine the state of each measure.

| State | Meaning | How to Display |
|---|---|---|
| Measured value | Valid data exists, even when the value is 0 | Display number and unit |
| Missing / Not reported | Data was expected, yet no report was generated or ingested | Display "Missing data" |
| Pending | Analysis or report processing has not completed | Display "Pending" |
| Stale | Data exists, yet exceeds the defined freshness limit | Display "Stale data" with timestamp |
| Not applicable (N/A) | Measure does not apply to this scope per defined rules | Display "Not applicable" with reason |
| Failed / Invalid | A report exists, yet is invalid, unreadable, or failed validation | Display "Data error" |

These states are not interchangeable.

### 3.1. Zero Is a Measurement Result, Not Missing Data

For example, a valid coverage report states there are 100 executable lines and none executed. 0% coverage is a valid measurement result.

Conversely, if tests did not run or the XML was not generated, there is no evidence to conclude coverage is 0%. This case must display missing or failed depending on the cause.

Similarly, zero blocker findings is meaningful only when the scanner successfully analyzed the right scope. If the scanner never ran, never display "0 blockers."

### 3.2. N/A Requires Justification

A repository containing only documentation or configs may have no executable Java lines to measure line coverage. Coverage can be N/A if measurement rules confirm no applicable target exists.

Never use N/A to disguise missing reports. If a module has source code and expects a coverage report yet the pipeline failed to produce it, the state must be missing or failed.

### 3.3. Stale Differs from Missing

Stale means data was generated successfully in the past, yet is no longer fresh enough to represent current status. For instance, a dashboard displays a dependency scan from 20 days ago when policy requires daily scans.

Stale data can still inform historical views, yet must not be presented as current results.

## 4. Defining a Data Contract for Each Measure

A metric is meaningful only when its definition and data source are clear. For each measure, document:

- Name and description.
- Unit.
- Formula or calculation method.
- Numerator and denominator if it is a ratio.
- Source/module/branch scope.
- Source report or API.
- Conditions for data to count as valid.
- Update cadence and freshness threshold.
- Rules for zero, missing, stale, and N/A.
- Tool/version and measurement timestamp.
- Data owner.

Example data contract:

~~~yaml
metric:
  name: new_code_line_coverage
  unit: percent
  numerator: covered_executable_lines
  denominator: executable_lines_to_cover
  scope: pull_request_new_code
  source: coverage_xml
  required: true
  freshness_max_age: 24h
  missing_state: NOT_REPORTED
  zero_denominator_state: NOT_APPLICABLE
~~~

This is an illustrative example, not a mandatory schema. Field names and calculations must match actual tools. What matters is that readers can tell which data and scope produced the 84%.

## 5. Always Display Denominators and Measurement Scope

Percentages without denominators can mislead.

Example:

| Module | Covered lines | Lines to cover | Coverage |
|---|---:|---:|---:|
| Auth | 90 | 100 | 90% |
| Shared utility | 9 | 10 | 90% |
| Payment | 40 | 100 | 40% |

Auth and Shared utility both show 90%, yet their sizes and impacts differ. A tiny module can swing wildly from just a few lines added or removed.

When showing ratios, let readers inspect covered/total counts, file counts, or module counts behind the math. For findings, show counts by severity and scope rather than a single score.

### 5.1. Consistent Denominator Definitions

Tools can differ in how they count executable lines, branches, generated code, test code, and file exclusions. Never compare two ratios whose denominators or scopes are not equivalent.

Whenever exclusions or source scopes change, mark the change on dashboards. A coverage bump achieved by excluding hard-to-test modules from scope is not a testing improvement.

### 5.2. Distinguish New-Code Ratios from Overall Ratios

New-code coverage answers questions about PR changes; overall coverage reflects all code in project scope. Place these two numbers side by side, never substituting one for the other.

For instance, 90% new-code coverage and 54% overall coverage can both be true at once: the PR is well-tested while the repository still holds historical test debt.

## 6. Never Arbitrarily Combine Metrics with Different Units

Coverage is a percentage; complexity may be branch counts or tool scores; vulnerabilities have severities; duplication is a ratio or line count; debt may be estimated hours.

These quantities cannot be summed directly into a meaningful score without an explicit, well-explained normalization model.

For instance, adding 85% coverage + 4 blockers + 12 complexity points produces no total with a clear unit. Before combining, define:

- Which aspect does each metric measure?
- Is a higher value better or worse?
- What thresholds or normalization scales apply?
- Are weights grounded in risk or merely presentation choices?
- Can one metric compensate for another?
- Does missing data alter the total score's denominator?

In many cases, a multi-dimensional scorecard per dimension carries more meaning than a composite score.

## 7. Risks of Composite Scores and Weighting

Some organizations want a 0–100 score to track trends. Composite scores can be built, provided formulas and limits are published openly.

Suppose an illustrative model combines:

- Coverage score.
- Maintainability score.
- Security score.
- Test reliability score.

Each component is normalized onto a shared scale with weights. However, weight selection is a policy choice. Changing weights can shift rankings even when underlying data stays unchanged.

### 7.1. High Scores Can Mask Severe Problems

Suppose coverage and maintainability are excellent, while one confirmed critical vulnerability exists. Averaging dimensions lets two strong areas offset a security risk.

For mandatory requirements, enforce hard gates or separate statuses. Never allow composite scores to overshadow blockers, critical vulnerabilities, or mandatory release conditions.

### 7.2. Publish Formulas and Weights

When using composite scores, openly publish:

- Included metrics.
- Normalization formula for each metric.
- Weights and justification.
- Handling of out-of-bounds values.
- Handling of missing, stale, and N/A values.
- Effective date and model version.
- Limitations when comparing across projects or periods.

Never adjust weights quietly between periods. When the model changes, version the scorecard and avoid splicing trends together as if the formula stayed constant.

## 8. Never Turn Missing Data Into a Healthy Average

A common bug is averaging whichever metrics happen to be present and presenting the result as a complete score.

For example, a scorecard expects three equally weighted dimensions:

| Dimension | Score |
|---|---:|
| Coverage | 90 |
| Security | 100 |
| Duplication | Missing |

Dropping duplication and averaging the remaining two produces 95/100. Viewers may think the system looks great even though a major dimension went unmeasured.

Three transparent ways to handle this:

1. **Skip composite score:** display individual metrics and missing statuses.
2. **Display partial score:** explicitly state "95/100 across 2/3 dimensions," with overall status Partial.
3. **Compute only when mandatory data is complete:** withhold the total score whenever a critical dimension is missing.

If an organization re-normalizes weights over available data, clearly state the dimension count used and avoid direct comparisons against full scores.

### 8.1. Missing Is Not Zero

Setting missing to 0 creates artificially low scores; dropping missing from the denominator creates artificially high scores. Both obscure data quality.

Separate two questions:

- What is the current code quality?
- Has all required evidence been collected?

A scorecard can show strong metrics alongside low evidence completeness. Overall status should express both.

## 9. Handling Missing Data by Root Cause

Do not lump every missing case under one generic label when causes can be distinguished.

| Cause | Recommended Status | Action |
|---|---|---|
| Test task did not run | Pending or Missing | Run tests or wait for task |
| Coverage XML not generated | Missing | Check task and output path |
| XML failed parsing | Failed/Invalid | Fix schema or format |
| Scanner has not analyzed module | Missing | Check module scope |
| Module lacks executable source | N/A | Record reason |
| Analysis processing on server | Pending | Wait for final state |
| Data older than freshness threshold | Stale | Re-run scan |
| API unreachable | Unavailable | Report data-source error |
| Report missing some modules | Partial | Display covered modules and missing modules |

Statuses must reflect where failure occurred. For example, if scanner upload succeeded yet server processing is still pending, never display "0 findings"—results are not ready yet.

## 10. Validating Data Completeness Before Scoring

Before rendering a scorecard, run a data validation step.

Check:

- Were all mandatory modules in the build graph analyzed?
- Did mandatory test tasks execute?
- Do test reports exist and parse cleanly?
- Do coverage reports match the exact commit/build?
- Did scanner analyses finish?
- Do mandatory measures have valid values and denominators?
- Are reports too old?
- Did source exclusions change?
- Were new modules added to expected scope lists?
- Did any task time out or fail while the dashboard kept stale data?

### 10.1. Data Completeness as a Dedicated Metric

Track the percentage of modules with complete mandatory data:

~~~text
Evidence completeness
= Modules with complete valid data
  / Total mandatory modules
  x 100%
~~~

For example, if 8 of 10 modules have valid coverage and scan results, completeness is 80%. Never display a quality scorecard for just those 8 modules as if it represented the whole repository.

Completeness does not replace code quality. It tells you how complete the evidence used for evaluation is.

## 11. Data Freshness and Update Timestamps

Dashboards can pull from sources running on different cadences: source analysis on every PR, dependency scans daily, and full scans weekly.

Displaying them side by side without timestamps misleads viewers into assuming simultaneous updates.

Every metric should carry:

- Measurement or analysis completion timestamp.
- Timestamp ingested into dashboard.
- Freshness threshold.
- Source system.
- Pending/stale flag if overdue.

Example:

| Metric | Value | Timestamp | Status |
|---|---:|---|---|
| New-code coverage | 86% | 10:42 UTC | Current |
| Static analysis | 2 new issues | 10:45 UTC | Current |
| Dependency scan | 1 advisory | 3 days ago | Stale if policy requires daily scans |
| Integration test | Pending | Running | Pending |

A dashboard may combine asynchronous sources, provided timestamps and comparison caveats are made explicit.

## 12. Aggregating by Module Without Hiding Risk

A repository-wide score can mask small yet critical modules. For example, overall coverage looks high because a large `common` module has heavy test coverage while the `payment` module has low coverage.

Display multiple levels:

- Repository or product overall.
- Module/service.
- Package or critical component.
- PR new code.
- Overall code.
- Modules with missing data.

### 12.1. Do Not Average Ratios When Inappropriate

Example:

| Module | Covered | To cover | Coverage |
|---|---:|---:|---:|
| Common | 900 | 1,000 | 90% |
| Payment | 40 | 100 | 40% |

Line-weighted total coverage is:

~~~text
(900 + 40) / (1,000 + 100) = 85.45%
~~~

The simple average of 90% and 40% is 65%. These two numbers answer different questions. The line-weighted ratio reflects all lines in scope; the module average gives every module equal weight. Dashboards must state the aggregation method and avoid mixing them.

When wanting to evaluate modules equally, display module distributions or the share of modules meeting targets alongside overall weighted coverage.

### 12.2. Avoiding Simpson's Paradox

An overall ratio can improve even while individual modules worsen if module sizes or proportions shift. For example, adding a large module with high coverage lifts overall coverage even as the `payment` module drops.

When comparing trends, keep the same cohort/module set or annotate newly added modules, removed modules, and denominator shifts.

## 13. Do Not Mechanically Rank Teams Using Scorecards

Scorecards help prioritize improvements, yet ranking teams by a single total score drives metric optimization rather than risk reduction.

Possible consequences:

- Excluding hard-to-measure files to boost coverage.
- Suppressing findings instead of fixing root causes.
- Splitting or moving code to alter duplication numbers.
- Writing easy-coverage tests with weak assertions.
- Delaying dependency upgrades to avoid surfacing new advisories.
- Avoiding edits to complex modules out of fear of lowering scores.
- Prioritizing count of closed findings over actual risk reduced.

These are symptoms of optimizing the metric instead of the quality goal.

When reviewing scorecards with teams, consider context: module criticality, change size, work type, ownership, and data completeness. Use numbers to ask questions and support decisions—never to automatically infer individual productivity or skill.

## 14. Selecting Balanced, Actionable Metrics

A scorecard should cover enough categories to reflect multiple dimensions.

| Category | Example Measures | Supported Question |
|---|---|---|
| Reliability | New bugs by severity, time to fix | Are there significant new or open defects? |
| Security | Vulnerabilities, hotspots, dependency advisories | Which security risks need verification? |
| Testability | New-code coverage, test failures, flaky rate | Are changes reliably tested? |
| Maintainability | Duplication, complexity, code smells/debt | Is code easy to understand and change? |
| Delivery | Gate status, analysis success, time to feedback | Are checks completing on time? |
| Evidence quality | Completeness, freshness, mapping validity | Is data complete and timely? |

Not every metric belongs on the front page. An overview with statuses and drill-down links works well, provided missing data and mandatory gate conditions remain visible.

## 15. Designing Overall Statuses Instead of a Single Score

Clear aggregate statuses can be used:

- **Pass:** all mandatory conditions met and required data is complete and fresh.
- **Fail:** at least one mandatory condition failed.
- **Partial:** some metrics exist yet a mandatory dimension is missing.
- **Pending:** analysis or reporting is not yet complete.
- **Stale:** data exists yet exceeds freshness thresholds.
- **Unavailable:** data source errored or is unreachable.
- **Not applicable:** scope has no applicable targets per defined rules.

If using a composite score, show it alongside status and completeness. Never let a score mask Partial, Stale, or Fail states.

### 15.1. Status Precedence Order

When multiple conditions occur together, define an evaluation order. Example:

1. Fail if any hard gate condition was evaluated and failed.
2. Pending if a mandatory analysis has not completed.
3. Partial if a mandatory source is missing.
4. Stale if critical data is overdue.
5. Pass only when mandatory data is complete, fresh, and gates pass.
6. N/A only when all relevant measures genuinely do not apply.

Exact ordering depends on policy. What matters is that Pass cannot be assigned when mandatory data is missing.

## 16. Presenting Trends Without Creating False Impressions

Trend charts must make clear whether points are comparable.

When comparing weekly/sprint series:

- Keep metric definitions and denominators stable.
- Annotate scanner, profile, gate, and exclusion changes.
- Flag new modules or modules removed from scope.
- Never connect across missing intervals as if values were zero.
- Distinguish actual measurements from forecasts or estimates.
- Record timestamps and timezones.
- Explain sharp jumps or drops.

If a week's data is missing, show a gap or missing label. Never auto-interpolate if viewers might mistake estimates for real measurements.

### 16.1. Using Moving Averages Conditionally

Moving averages smooth trend noise, yet must not blur severe new findings. When using moving averages, preserve raw values and show dedicated alerts for new blockers/vulnerabilities.

### 16.2. Comparing Consistent Cohorts

When measuring the share of modules meeting a coverage target, keep the same module list across periods or explain changes. If cohorts shift, display both matching modules and total participating modules.

## 17. Example: Scorecard with Missing Data

Suppose a repository has four mandatory modules. The dashboard receives:

| Module | Coverage | Static Analysis | Dependency Scan | Data State |
|---|---:|---|---|---|
| Auth | 88% | 0 blockers | 0 advisories | Current |
| Payment | 72% | 1 blocker | 1 advisory | Current |
| Catalog | 91% | 2 minor issues | No report | Partial |
| Reporting | No report | Analysis pending | 0 advisories | Pending |

Do not display a single average score for the entire repository. Clearly state:

- Payment has risk conditions needing remediation.
- Catalog is missing its dependency report.
- Reporting has no coverage report and static analysis is pending.
- Auth has complete data across listed dimensions.

Overall status may be Fail due to the blocker in Payment, while evidence completeness also fails to meet requirements because Catalog and Reporting lack data. Both signals complement one another: one reflects quality outcome, the other reflects evidence completeness.

## 18. Example: Distinguishing Zero, Missing, and N/A

Three modules have different coverage states:

| Module | Situation | Accurate Display Value |
|---|---|---|
| Module A | Valid report, 100 executable lines, 0 covered lines | 0% |
| Module B | Test task did not run, no execution data | Missing |
| Module C | Contains only config files, no executable source in scope | N/A, with reason |

Displaying 0% for all three misrepresents Module B and Module C. Marking all three as N/A hides Module A's test problem.

## 19. Governance for Scorecard Definitions

Every scorecard needs an owner accountable for definitions and data quality.

The owner should:

- Approve metrics and formulas.
- Define missing, stale, pending, and N/A states.
- Identify mandatory modules and data sources.
- Version weights, thresholds, and aggregation rules.
- Review impacts of scanner/profile changes.
- Monitor completeness and freshness.
- Explain major trend shifts.
- Ensure scorecards do not replace quality gates or expert reviews.

When changing models, record effective date, rationale, old/new versions, and historical comparison guidance. If a new formula is incompatible, begin a new trend series or mark the transition point.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Converting missing to 0 | Viewers assume measurement ran and coverage/findings equal zero | Use a dedicated missing state |
| Dropping missing metrics from composite silently | Total score rises artificially | Display Partial and completeness |
| Averaging module percentages | Small and large modules receive unclear weighting | State weighted/unweighted aggregation clearly |
| Using gate pass as overall score | Hides missing data or out-of-gate risks | Display gates and metrics separately |
| Letting coverage offset vulnerabilities | Severe risks masked by strong metrics | Use hard conditions for mandatory risks |
| Comparing trends across differing scopes | Wrong improvement/regression conclusions | Hold cohorts steady or annotate changes |
| Presenting stale data as current | Decisions rely on outdated status | Show timestamps and freshness |
| Showing only green/red colors | Readers miss causes and evidence | Show values, thresholds, scopes, and links |
| Ranking teams by scores | Encourages gaming and avoiding hard work | Read scorecards in context, never as personal metrics |
| Changing weights silently | Breaks historical comparability | Version the model |
| Hiding modules without reports | Dashboard looks healthier than reality | Display expected scope and missing modules |

## 21. Honest Scorecard Design Checklist

### Metric Definitions

- [ ] Every metric has a description, unit, and formula.
- [ ] Numerators/denominators are defined.
- [ ] Scope, exclusions, and source systems are stated.
- [ ] Rules exist for zero, missing, pending, stale, and N/A.
- [ ] Owner and freshness threshold are assigned.

### Completeness and Trustworthiness

- [ ] Mandatory module lists are defined.
- [ ] Mandatory reports are checked for existence and validity.
- [ ] Results match the exact commit, build, and analysis.
- [ ] Outdated data is marked stale.
- [ ] Modules missing data still appear on dashboards.
- [ ] Completeness is displayed separately from code quality.

### Scoring and Aggregation

- [ ] Metrics with differing units are never summed directly.
- [ ] Normalization formulas and weights are published if using composite scores.
- [ ] Missing data is never silently turned into zero or dropped.
- [ ] Hard gates cannot be compensated by high scores in other dimensions.
- [ ] Module aggregation methods are explained.
- [ ] Model changes carry versions and timestamps.

### Presentation and Governance

- [ ] Values, statuses, timestamps, and evidence links are shown.
- [ ] Trends annotate scope/policy changes.
- [ ] Scores are not used to rank individuals mechanically.
- [ ] An owner reviews definitions and data quality.
- [ ] Viewers can drill down from scorecards to original reports.

## 22. Key Takeaways

A quality scorecard is useful only when it honestly reflects both results and data quality. Zero is a measurement result; missing is absent evidence; stale is outdated data; N/A is inapplicable per rules. Never collapse these states into a single number without explanation.

Show metrics alongside denominators, scopes, timestamps, and sources; keep quality gates separate from composite scores; surface modules missing data; and publish formulas if composite scores exist. When data is complete, fresh, and traceable, scorecards help teams spot risks and prioritize improvements. When data is missing, a good scorecard highlights those limits instead of hiding them.
