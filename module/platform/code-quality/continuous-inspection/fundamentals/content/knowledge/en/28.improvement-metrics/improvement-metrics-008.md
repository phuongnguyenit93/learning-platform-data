# Distinguishing Metric Correlation from Root Cause of Improvement

After adopting continuous inspection, teams often observe metrics shifting: coverage climbs, finding counts drop, duplication decreases, complexity improves, or issue handling time shortens. These shifts are useful signals, yet they do not automatically prove that a specific measure caused the improvement.

For example, after enabling a new quality gate, production bug counts drop. The gate may have prevented bugs; equally possible, during the same period the team reduced release volume, changed code review workflows, added manual testing, or entered a low-traffic season. Looking solely at two downward-sloping lines does not reveal which factor drove the change. Similarly, rising coverage may stem from better tests, or from narrowing source scope or excluding a group of files from the denominator.

This lesson belongs to **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** and the **Improvement Metrics** chapter. Its goal is to help you distinguish correlation from causation, formulate testable hypotheses, choose appropriate baselines and comparison groups, identify confounders, and interpret improvement results using multiple sources of evidence rather than a single metric.

## 1. Learning objectives

After this lesson, you can:

- Distinguish correlation from causation.
- Explain why two metrics moving together does not prove one caused the other.
- Identify the intervention, expected outcome, impact mechanism, and confounders.
- Distinguish leading indicators and lagging indicators in continuous inspection.
- Choose appropriate metrics, denominators, baselines, and timeframes.
- Use comparison groups, phased rollouts, or time series to increase confidence.
- Recognize measurement drift, selection bias, seasonality, and regression to the mean.
- Evaluate improvements using quantitative data combined with technical evidence.
- Write reports stating confidence levels and limits of conclusions.

## 2. How do correlation and causation differ?

**Correlation** describes two variables tending to move together or having a statistical association. **Causation** occurs when changing one factor produces a change in another factor under defined conditions.

If review hours rise while defect counts drop, we can say both metrics are associated in observed data. Yet we cannot conclude that increasing review hours was the sole cause of fewer defects. The team might have hired senior engineers, reduced change complexity, or simply received fewer PRs.

### Examples in continuous inspection

| Observation | What can be said | What cannot yet be concluded |
|---|---|---|
| Coverage rises and defects drop. | Both metrics improved during the observation period. | Rising coverage directly caused defects to drop. |
| PR gate enabled and critical findings drop. | Critical findings dropped after the gate was applied. | The gate was the sole cause of the reduction. |
| CI duration drops and merge lead time drops. | Both durations decreased together. | Faster CI definitely caused all lead-time reduction. |
| Duplication drops and bug-fix speed rises. | Both changes occurred in the same period. | Reducing duplication alone caused faster bug fixes. |
| Closed issues rise and backlog drops. | More issues transitioned to closed status. | Technical debt truly shrank without verifying remediation. |

A causal conclusion requires reasoning about mechanisms, temporal ordering, alternative explanations, and supporting evidence. The rigor of evidence needed depends on the importance of the decision.

## 3. Build a causal chain before choosing metrics

Before deploying an improvement measure, describe how you expect it to produce results.

A simple logic chain:

**Intervention → behavior/process change → technical output change → operational outcome change.**

Example:

1. Intervention: integrate static analysis feedback into PRs and require resolving new blocking findings.
2. Process change: developers see findings earlier and fix them before merge.
3. Technical output: fewer new critical findings enter the main branch.
4. Expected operational outcome: fewer bugs related to that issue class appear post-release.

This chain generates testable hypotheses. If new findings drop while production defects stay flat, the gate may be blocking one issue class without touching actual incident causes, or the observation period may be too short.

### Example logic model

```mermaid
flowchart LR
    A[Intervention: PR quality gate] --> B[Developers get early feedback]
    B --> C[Blocking findings fixed before merge]
    C --> D[Fewer rule-class issues enter main]
    D --> E[Fewer related post-release defects]
    F[Training, team mix, release volume] --> B
    F --> E
    G[Analyzer/profile changes] --> C
    H[Scope and baseline] --> C
```

The diagram shows other factors can also influence outcomes. When evaluating, check whether observed changes actually flowed through the expected mechanism.

## 4. Clearly define the intervention and outcome

Weak causal evaluations often begin with vague interventions like "improve review quality". Describe what actually changed.

An intervention should specify:

- **Target:** which repositories, modules, teams, or PR types are affected?
- **Timing:** starting from which date, commit, or release?
- **Content:** which rules/profiles/gates, review steps, or tools changed?
- **Compliance:** what share of PRs actually went through the new check?
- **Comparison:** which group or period has not yet applied the change?
- **Primary outcome:** which metric is expected to move and in which direction?
- **Lag time:** how long before effects should appear?

Outcomes must also be clearly defined. "Fewer bugs" must state which bugs, severities, modules, timeframes, and whether counted as absolute numbers or normalized rates per change/release.

## 5. Selecting leading and lagging indicators

An improvement usually changes processes before affecting final outcomes.

| Indicator type | Meaning | Examples in continuous inspection |
|---|---|---|
| **Leading indicator** | Early signal showing behavior/process has changed. | Rate of PRs completing scans, time from finding to triage, rate of blocking findings fixed pre-merge. |
| **Intermediate indicator** | Technical outcome close to the intervention. | New critical findings on new code, new-code branch coverage, new architectural violations. |
| **Lagging indicator** | Outcome appearing after a time delay. | Production defects, incidents, rollbacks, hotfixes, or maintenance costs. |

For instance, after adding required PR checks, a leading indicator might be the percentage of PRs successfully scanned. An intermediate indicator is new blocking findings resolved before merge. A lagging indicator is related production defects in subsequent releases.

Measuring only lagging indicators reveals issues too late to adjust. Measuring only leading indicators risks mistaking process compliance for real quality improvement. Track both.

## 6. Choosing appropriate metrics and denominators

Absolute counts are heavily skewed by activity volume. A team with 100 PRs may generate more findings than a team with 20 PRs even with a lower defect rate.

Consider normalized measures:

- New findings per 100 PRs.
- Defects per 1,000 deployments or over a steady release interval.
- Proportion of PRs with new blocking findings.
- Median time from detection to remediation.
- Line/branch coverage on a fixed source scope.
- Proportion of modules passing quality gates, alongside count of evaluated modules.
- Risk-class incidents per total requests or transactions where appropriate.

### Example of normalizing finding counts

| Period | PR count | New blocking findings | Findings/100 PRs |
|---|---:|---:|---:|
| Pre-intervention | 40 | 20 | 50 |
| Post-intervention | 80 | 28 | 35 |

Absolute findings rose from 20 to 28, yet PR volume doubled and findings per 100 PRs fell from 50 to 35. That suggests the rate may have improved, though it does not yet prove the intervention caused it. Check PR mix, scan scope, analyzer version, and concurrent changes.

### Choosing meaningful denominators

Denominators should reflect exposure to the opportunity for issues to occur. Examples:

- Findings per PR works when PR sizes are fairly consistent; if sizes vary widely, normalize further by changed LOC or module.
- Defects per release works if releases have relatively stable scope and usage.
- Defects per request/transaction works when traffic fluctuates significantly.
- Coverage percentage must specify exact lines/branches counted and source scope.

No universal denominator fits every metric. Choose based on the question and publish definitions so readers interpret accurately.

## 7. Establishing a baseline prior to changes

A baseline provides reference data prior to the intervention. Without recording a baseline, teams struggle to quantify change and risk cherry-picking favorable points after seeing results.

A good baseline requires:

- A time window sufficiently representative of normal operations.
- Clear metric definitions and denominators.
- Recorded source scope, analyzer version, rule profile, and gate policy.
- Saved commits/releases and start timestamps.
- Annotations for missing data, anomalous incidents, and major changes.
- Avoiding picking a single good or bad week just to exaggerate contrast.

### Do not use a single snapshot as baseline if data varies strongly

If production defects swing seasonally or weekly PR volume is unstable, use multiple weeks/months to understand typical variance. Use medians, weighted averages, or reasonable bands rather than a single value.

Baselines must also be protected from measurement drift. If analyzers or rule profiles change, compare on the same commit or establish a new baseline mark rather than connecting two non-equivalent series.

## 8. Identifying confounders

A confounder is a factor affecting both the intervention and the outcome, distorting interpretation of the observed link.

For example, a team with more senior engineers may both adopt quality practices faster and produce fewer defects. If that team enables the quality gate first, the team's baseline capability can be mistaken for the gate's effect.

Common confounders include:

- PR size and complexity.
- Team experience and staffing composition.
- Architecture, framework, or dependency changes.
- Release volume, traffic, and product usage.
- Changes in code review, testing, or deployment workflows.
- Major incidents, migrations, or release freezes.
- Analyzer, rule profile, JDK, and build plugin versions.
- Exclusions, baselines, and source scope.
- Flaky tests, runner capacity, and scan completion rates.
- Seasonality or business cycles.

### Map confounders before concluding

| Factor | May affect | How to track/control |
|---|---|---|
| PR size/mix | Finding count, review time, defect rate. | Changed LOC, file counts, change types, and modules. |
| Team experience | Review quality, remediation, and defects. | Team/cohort, staffing shifts, and support levels. |
| Release volume | Incident/defect counts. | Release counts, deployment frequency, and traffic. |
| Analyzer/profile upgrade | Finding counts, severities, and gate pass rates. | Versions, rule/profile revisions, and dual-runs. |
| Source exclusions | Coverage, duplication, and issue counts. | Exclusion lists, excluded LOC/file counts. |
| Test suite changes | Coverage and defect detection. | Test counts, test types, skipped/flaky rates. |

Not every factor can be fully controlled. The goal is documenting key factors, assessing their impact, and avoiding overstated claims.

## 9. Watch out for reverse causality and mediators

**Reverse causality** occurs when we misread the direction of influence. For instance, teams with fewer incidents may have more time to invest in tests and refactoring; fewer incidents enable improvement work, rather than improvement alone reducing incidents.

**Mediators** are intermediate variables sitting on the causal pathway. Example:

`PR gate → findings fixed before merge → related defects drop`.

Findings fixed before merge is a mediator. To see how the gate works, measure both gate execution and whether findings were actually remediated.

Distinguishing mediators from confounders prevents controlling away the wrong variable. If the goal is measuring total gate effect, adjusting out a mediator removes part of the very effect you want to measure. For complex evaluations, clarify the causal question before selecting adjustment variables.

## 10. Before-and-after comparisons: useful yet insufficient

The simplest method compares metrics before and after deploying an improvement. It is easy to run yet vulnerable to other changes happening simultaneously.

### Example

After enabling a PR gate, quarterly production defects fell from 18 to 11. We can report:

- Recorded defects fell by 7, roughly 39% compared to the prior quarter.
- This is the observed change following gate deployment.
- We cannot attribute the entire drop to the gate if release volume, traffic, team mix, or defect classification also shifted.

### When is before-after useful?

- Intervention and start timing are clear.
- Sufficient before and after data exists.
- Metrics and source scope stay stable.
- No major concurrent changes occurred, or they are documented.
- Results are treated as initial signals, not final causal proof.

When possible, supplement with comparison groups or longer time series.

## 11. Use comparison groups when possible

A comparison group estimates what might have happened had the intervention group not adopted the change. It need not be a perfect randomized control, yet should resemble the treated group in size, work type, technology, and pre-intervention trends.

Example: an organization has 8 Java repositories. Four adopt a new PR gate first; the other four keep the existing process for a short period. We track finding rates, test failures, and defect rates in both groups.

### Conditions to check

- Do both groups share similar pre-intervention trends?
- Are change volumes and types comparable?
- Is the comparison group indirectly affected by the intervention?
- Are there major differences in team experience or criticality?
- Does group selection introduce selection bias?

Never leave a comparison group unprotected solely to gather data. Use phased rollouts or time-series analysis if maintaining controls is infeasible.

## 12. Phased rollouts for data-driven learning

Instead of enabling a new policy across all repositories at once, deploy by group or module:

1. Select a pilot group with clear owners and scope.
2. Record baselines and pre-intervention metrics.
3. Apply the change, logging compliance and operational errors.
4. Compare against unrolled groups or prior periods.
5. Collect feedback and tune rules/profiles.
6. Expand once results and workflows stabilize.

Phased rollouts lower operational risk and create learning opportunities. Still, pilot groups may differ from remaining groups, or teams sharing libraries and reviewers may experience spillover. Note those limits in conclusions.

## 13. Time series and difference-in-differences

When weekly/monthly data exists, time series separate short-term noise from long-term trends.

### Interrupted time series

Interrupted time series tracks a metric across multiple points before and after an intervention. Instead of comparing just two snapshots, the team inspects level shifts and slope changes after rollout.

This works well when:

- Sufficient pre- and post-intervention data points exist.
- Intervention timing is clearly defined.
- No other major concurrent shifts occurred or they can be modeled.
- Metric definitions stay stable across the series.

### Difference-in-differences (DiD)

Difference-in-differences compares how much the treated group changed versus how much the comparison group changed.

Illustrative example:

| Group | Findings/100 PRs before | Findings/100 PRs after | Change |
|---|---:|---:|---:|
| Gate applied | 50 | 30 | -20 |
| Not yet applied | 45 | 38 | -7 |

Simple DiD estimate is `-20 - (-7) = -13` findings per 100 PRs. One might interpret that the gate group dropped an extra 13 findings/100 PRs relative to the comparison group's shift during this period.

This is not automatic causal proof. DiD relies on assumptions, notably **parallel trends**: absent intervention, both groups would follow similar trajectories. Also watch for changing group composition, spillover, staggered timing, and concurrent policies.

Complex statistical methods are unnecessary for every minor tweak. Yet for large investments or broad impact claims, evaluation designs should be more rigorous.

## 14. Recognizing Simpson's paradox and shifting group composition

An aggregate trend can move opposite to trends within individual groups when data composition shifts. This phenomenon is known as Simpson's paradox.

For instance, after a process change, overall finding rates drop because PR volume surges in easy-to-check modules while rates in high-risk modules stay flat. Looking only at the aggregate misleads the team.

To reduce this risk:

- Analyze by module, PR type, language, or risk level.
- Report both aggregates and stratified views.
- Monitor data composition per period.
- Avoid comparing periods with sharp mix shifts without normalization.
- Do not cherry-pick well-performing groups to claim success.

### Stratification example

| Module | Finding rate before | Finding rate after | PR share before | PR share after |
|---|---:|---:|---:|---:|
| Module A, low risk | 20 | 15 | 30% | 70% |
| Module B, high risk | 60 | 58 | 70% | 30% |

Each module improved only slightly, yet because low-risk module PR share jumped sharply, the overall aggregate rate drops substantially. Module-level reporting shows where real change occurred and where action is still needed.

## 15. Measurement drift can masquerade as improvement

Measurement drift occurs when changes in measurement methods or inputs cause metrics to move without reflecting corresponding quality shifts.

Common causes:

- Upgraded analyzers or language plugins.
- Modified rules/profiles, severities, or thresholds.
- Edited source scope and exclusions.
- Shifted baselines or new code definitions.
- Changed coverage tools, test suites, or compilers.
- Generated code added to or removed from scope.
- Changed finding fingerprints or deduplication logic.
- Missing reports or failed scans treated as zero.

### Controlling measurement drift

- Store toolchain, profile, baseline, and source scope alongside reports.
- Run old/new analyzers on the same commit during upgrades.
- Annotate measurement change dates on dashboards.
- Do not connect non-equivalent metric series into one smooth trend.
- Distinguish `0 findings` from `no report`, `scan error`, and `not analyzed`.
- Retain raw reports and manifests for re-verification.

If definitions shift significantly, start a new metric series or provide a verified conversion method. Never rewrite historical data just to make charts look continuous.

## 16. Regression to the mean and timing choices

Regression to the mean happens when an extreme measurement naturally drifts closer to average on the next reading, even with no intervention.

For example, a team sees a spike in defects during a month with a major outage. Even without process changes, next month's defects may return toward normal levels. If the team starts an improvement initiative right after that abnormal month and compares only those two months, the impact gets exaggerated.

To avoid this:

- Use multiple pre-intervention data points.
- Annotate incidents or anomalous events.
- Do not choose a baseline merely because it was the worst point.
- Monitor post-intervention trends long enough.
- Compare against reference groups or baselines where appropriate.

## 17. Choosing reasonable time windows and lag periods

Metrics respond at different speeds:

- PR feedback time can shift immediately after pipeline tuning.
- New-code finding rates may shift over several weeks.
- Overall duplication or technical debt requires multiple sprints to move noticeably.
- Production defects and incidents may take several releases to show effects.

Windows that are too short get noisy from a few PRs or incidents. Windows that are too long mix too many unrelated changes.

Define upfront:

- Baseline window.
- Intervention start date.
- Rollout/learning period.
- Short-term and long-term measurement windows.
- Expected lag between intervention and outcome.
- Stop or re-evaluation criteria.

Never select windows after inspecting data just to find the prettiest interval. If windows must change, document why and report original results as well.

## 18. Combining metrics with technical evidence

A reliable conclusion rests on multiple layers of evidence.

| Evidence | Question it answers | Limitations |
|---|---|---|
| **Source diff/PR** | Was the intervention actually applied? | Does not prove post-change runtime behavior. |
| **CI execution records** | Did PRs go through required checks? | Passing checks do not guarantee zero defects. |
| **Analyzer findings** | Which issue types were detected/fixed? | Depends on rules, scope, and tool versions. |
| **Test/coverage reports** | Which tests ran and which code executed? | Coverage does not fully measure assertion quality. |
| **Review records** | How did developers/reviewers handle findings? | May involve subjective judgment. |
| **Production incidents** | Did operational outcomes change? | Affected by traffic, releases, and external factors. |
| **Developer feedback** | Did the workflow reduce friction or add clarity? | Must pair with behavioral data, not surveys alone. |
| **Decision records** | Did metrics, baselines, and policies change? | Require consistent updates and ownership. |

For example, to evaluate a PR gate:

1. Verify the gate ran on the exact commit with complete reports.
2. Check whether blocking findings were fixed pre-merge or merely suppressed.
3. Track related post-release defects.
4. Compare with similar periods or peer groups.
5. Record concurrent changes in teams, release volume, and analyzers.

When layers of evidence agree, confidence in conclusions rises. When they contradict, investigate rather than picking the most flattering metric.

## 19. Example: evaluating the impact of a new quality gate

A team enables a quality gate requiring zero new critical findings and meeting a new-code coverage threshold. After two months, reporting shows:

- PRs with completed scans rose from 82% to 98%.
- New critical findings per 100 PRs dropped from 14 to 8.
- New-code coverage rose from 71% to 79%.
- Related production defects dropped from 9 to 7.

### What can be concluded

- Scan enforcement in PRs clearly increased during the observation period.
- Finding and coverage metrics moved in the expected direction.
- Related defects also dropped, though counts are small and may reflect release volume shifts.

### What needs further verification

- Did analyzer/profile stay unchanged?
- Did exclusions and baselines stay unchanged?
- Were PR mix and changed LOC comparable?
- Did findings drop due to remediation or suppression?
- Do new tests assert critical behaviors?
- Were release counts and traffic similar across both periods?
- Did reviews, staffing, or architecture change simultaneously?

### Appropriate conclusion

"Following quality gate rollout, completed scan rates rose and new finding and new-code coverage metrics moved in expected directions. Results align with the gate's intended mechanism. However, current data is insufficient to attribute the entire production defect drop solely to the gate because release volume, PR composition, and concurrent changes were not fully controlled. The team will continue monitoring future releases and verifying remediation via reports and test evidence."

This phrasing states what was observed, what supports the hypothesis, and what remains unproven.

## 20. Avoiding common interpretation traps

### Reporting only favorable metrics

If coverage rises while flaky tests and escaped defects also rise, report both. Do not cherry-pick a favorable metric while omitting unfavorable results.

### Selecting metrics after viewing data

Testing many metrics and reporting only those with big shifts raises the chance of false discoveries. Define primary outcomes and secondary metrics before evaluating; if questions change, document it.

### Confusing statistical significance with practical significance

A difference may be statistically significant yet too small to alter decisions. Conversely, a practically important improvement may lack enough data for statistical tests. Weigh effect size, uncertainty intervals, cost, and risk alike.

### Confusing absence of evidence with evidence of absence

Seeing zero findings does not prove zero problems if scans failed, scope was incomplete, or rules were off. Verify data quality before interpreting zeros.

### Attributing all change to one initiative

Improvement programs often run in parallel: training, refactoring, test automation, review updates, and CI changes. With concurrent interventions, explicitly state that individual effects cannot be isolated if the evaluation design does not support separation.

## 21. Designing an improvement evaluation report

A concise yet transparent report should cover:

1. **Question:** question to answer and the decision the results will inform.
2. **Intervention:** what changed, where, and when.
3. **Mechanism:** why the change is expected to drive the outcome.
4. **Metrics:** primary outcome, leading indicators, counter-metrics, and definitions.
5. **Baseline/comparison:** prior window, comparison group, and selection criteria.
6. **Confounders:** concurrent factors potentially affecting results.
7. **Results:** absolute counts, rates, trends, and uncertainty.
8. **Evidence:** PRs, CI runs, reports, tests, and incident data.
9. **Limitations:** missing data, scope shifts, small samples, or untested assumptions.
10. **Decision/next step:** continue, adjust, expand, or stop; owner and deadline.

### Report template

```markdown
# Improvement Evaluation — <initiative>

## Question and hypothesis
- Question:
- Intervention:
- Expected mechanism:
- Primary outcome:

## Scope and measurement
- Repositories/modules/teams:
- Baseline period:
- Evaluation period:
- Metric definitions and denominators:
- Analyzer/profile/baseline versions:

## Comparison and confounders
- Comparison group or time series:
- Differences before intervention:
- Concurrent changes:
- Known confounders:

## Results
- Leading indicators:
- Intermediate outcomes:
- Lagging outcomes:
- Absolute values and normalized rates:
- Uncertainty and sample size:

## Evidence and limitations
- PR/commit/CI reports:
- Test and production evidence:
- Measurement changes:
- Missing data or assumptions:

## Conclusion and action
- What is observed:
- What is supported:
- What is not yet established:
- Next action / owner / due date:
```

## 22. Step-by-step evaluation workflow

1. Identify the decision to support and the improvement question.
2. Write a hypothesis on the impact mechanism before rollout.
3. Select the primary outcome, leading indicators, and counter-metrics.
4. Define denominators, source scope, baseline, and observation windows.
5. List confounders and tracking methods.
6. Choose a suitable design: before-after, comparison group, phased rollout, or time series.
7. Record tool/profile/configuration versions.
8. Collect data consistently and verify completeness.
9. Analyze results by subgroup and inspect composition shifts.
10. Cross-check metrics against source, tests, CI reports, and production evidence.
11. State conclusions proportionate to the strength of evidence.
12. Record decisions, limitations, and next actions.

## 23. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Seeing two metrics move together and concluding causation. | Misattributes impact to the intervention. | Write a mechanism hypothesis and check alternative factors. |
| Comparing only single before/after snapshots. | Skewed by seasonality or anomalous events. | Use multiple data points and comparison groups when feasible. |
| Using absolute counts when volume shifts. | Mistakes scale shifts for rate changes. | Choose meaningful denominators and normalized rates. |
| Failing to log analyzer/profile/exclusions. | Measurement drift gets mistaken for improvement. | Store provenance and annotate measurement shifts. |
| Measuring only leading indicators. | Process compliance climbs without guaranteeing better outcomes. | Track intermediate and lagging indicators too. |
| Measuring only production defects. | Signals arrive too late and reflect many external factors. | Pair leading indicators with long-term outcomes. |
| Ignoring team/PR mix. | Shifting data composition invalidates conclusions. | Stratify by module, PR type, and risk level. |
| Picking the worst period as baseline. | Regression to the mean gets mistaken for impact. | Use representative baseline windows and note anomalies. |
| Treating closed findings as remediation. | Numbers fail to reflect reduced real risk. | Verify commits, tests, and fresh scans. |
| Publishing only favorable results. | Readers miss limitations and conflicting metrics. | Report counter-metrics and uncertainty too. |
| Overstating claims on small samples. | Decisions rest on weak evidence. | State sample size, uncertainty bands, and continue observing. |

## 24. Checklist for distinguishing correlation from causation

### Questions and hypotheses

- [ ] Evaluation question and supported decision are clear.
- [ ] Intervention is specifically defined in scope and timing.
- [ ] Hypothesis states the expected impact mechanism.
- [ ] Primary outcome and leading/lagging indicators are defined upfront.

### Measurement and comparison

- [ ] Metrics have clear definitions, denominators, and source scope.
- [ ] Representative baseline and timeframe are documented.
- [ ] Comparison group or time series is used where appropriate.
- [ ] PR mix, team mix, release volume, and confounders are examined.
- [ ] Analyzer/profile/baseline/exclusions did not shift silently.
- [ ] Results are stratified to avoid group-composition artifacts.

### Evidence and conclusions

- [ ] Metrics are cross-checked against PR, test, scan, and production evidence.
- [ ] Remediation is verified; suppressions/accepted risks are separated.
- [ ] Missing reports, scan errors, and zero findings are distinguished.
- [ ] Conclusions clearly separate observations, interpretations, and unproven claims.
- [ ] Limitations, uncertainty, and sample sizes are published.
- [ ] Next actions have owners, deadlines, and re-evaluation criteria.

Correlation surfaces signals worth investigating; it does not automatically explain causes. To evaluate an improvement in continuous inspection, start with a clear mechanism hypothesis, define metrics and baselines prior to deployment, track confounders, and cross-verify results against technical and operational evidence. When conclusions state accurately what was observed, what is supported, and what remains uncertain, teams make more reliable improvement decisions without turning dashboards into unfounded causal stories.
