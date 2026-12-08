# Establishing Baseline State, Scope, and Initial Evidence

In the `CODE_QUALITY_FUNDAMENTALS` module, the goal is to understand the properties that determine whether source code is **reliable, understandable, and easy to change**. In the **Continuous Improvement** chapter, before proposing a major change, a team needs to know where it stands, what scope the problem occupies, and what current evidence shows. Without a clear baseline state, the team struggles to know whether a problem genuinely exists, whether a change created real benefit, or whether numbers simply look different.

Consider a team that frequently says "CI is too slow." The team decides to run all tests in parallel. Afterward, average pipeline time drops, yet several tests become flaky and time spent investigating failures increases. If the team previously only remembered that the pipeline "took a long time," they lack data showing whether time was spent in compile, unit tests, integration tests, or waiting for runners—and lack a reference point to compare stability. An improvement judged by a single number can make overall quality worse.

**A baseline (current state)** is a grounded description of how the system operates within a defined scope and timeframe. It may include quantitative measurements, concrete examples, developer observations, and data limitations. A baseline is not a target, not a judgment of the team, and not a number cherry-picked to justify a predetermined solution.

After this lesson, learners can:

- Write a problem statement based on observed symptoms and impacts.
- Define the system, workflow, user segment, and time scope to examine.
- Select metrics aligned with quality goals and define calculation rules clearly.
- Gather evidence from CI, tests, production defects, pull requests, and team feedback.
- Check for missing data, sample bias, definition shifts, and confounding factors.
- Document a baseline with source, owner, limitations, and measurement timestamp.
- Use a baseline to evaluate improvements without incentivizing metric gaming.

## 1. Why Establish a Baseline Before Improving?

An improvement proposal often begins with a hunch: code is hard to change, tests are unreliable, builds are slow, bugs recur, or the team spends too long finding causes. Hunches are useful signals, yet choosing the right solution requires clarifying **what is happening, where, how often, and with what impact**.

A baseline helps the team:

- **Confirm the problem:** separate an isolated incident from a recurring trend.
- **Narrow the scope:** know which module, flow, or workflow step creates friction.
- **Prioritize:** compare impact against other problems.
- **Select solutions:** understand plausible causes before deciding to refactor, add tests, or change process.
- **Evaluate outcomes:** have a before/after benchmark using the same definitions.
- **Explain decisions:** help others see why the team is investing in that change.

For example, "slow tests" can have many causes:

| Initial observation | What to inspect |
| --- | --- |
| Whole pipeline drags | Compile, test, scan, packaging, runner wait, and deploy times |
| Integration tests are slow | DB/container startup counts, fixtures, queries, and timeouts |
| Tests frequently need reruns | Flake rate, environment causes, ordering, and shared data |
| Bugs are hard to reproduce | Logs, seeds, dependency versions, and execution conditions |
| Developers wait long for feedback | Time from push to useful result, not just total job duration |

If the main cause is runners waiting for resources, optimizing test algorithms may not solve it. If integration tests are flaky, increasing parallelism may worsen the situation.

### A Baseline Is an Observation, Not a Target

A baseline answers "how are things right now?" An improvement goal answers "what do we want to achieve?" Keep the two separate:

- Baseline: median CI time for PRs over the past four weeks was 18 minutes, under the defined measurement method.
- Goal: reduce the median below 14 minutes while keeping the flake rate within the agreed threshold.

Example numbers only illustrate phrasing, not a universal standard. A team with a 5-minute pipeline that routinely misses bugs may need better reliability rather than cutting more time. **Never treat a baseline as a quota or individual ranking.**

## 2. Turning Impressions into a Verifiable Problem Statement

A good problem statement focuses on symptoms and impact without jumping straight to a solution.

You can use this structure:

> **Within [scope]**, when [situation], we observe [symptom] with [frequency/extent]. This causes [impact]. Current evidence comes from [sources]. We do not yet know [unknowns] and need to measure [additional info].

Example:

> Within the ordering module, PRs changing inventory rules often have to edit both the service and the sync job. Across the last six changes, three PRs touched the same rule in two places and once caused quantity discrepancies between the UI and reports. This increases review time and the risk of misprocessing inventory. Current evidence comes from PR history and incident tickets; the team has not yet compiled full monthly error frequencies.

This description can be checked via PRs, issues, logs, and practitioner interviews. It does not conclude "must split into a microservice" or "must apply pattern X."

### Distinguishing Symptoms, Causes, and Solutions

| Element | Question | Example |
| --- | --- | --- |
| Symptom | What is observed? | One inventory rule change requires editing two places |
| Impact | Why does it matter? | Risk of count mismatch, longer reviews |
| Hypothesized cause | What could generate the symptom? | Rule is duplicated and both flows have separate deploy lifecycles |
| Hypothesized solution | What change could we try? | Extract shared rule or establish one authoritative data source |
| Result to measure | How do we know it improved? | Repeat edits, divergence bugs, and review duration |

Do not present hypothesized causes as proven facts. If you do not yet know why tests flake, write "suspected shared data" and collect logs to verify.

### Questions That Clarify the Problem

- At which stage of the development or operations lifecycle does the problem occur?
- When did it start? Did a platform, scale, or process change happen around then?
- What are its frequency and severity?
- Who is affected: users, developers, reviewers, operations, or downstream services?
- Are there concrete examples, PRs, test reports, incidents, or logs?
- Does the issue appear across all cases or only one data/flow group?
- What is currently unmeasured or uncertain?

Good questions narrow the scope without steering respondents toward a pre-chosen solution.

## 3. Defining Baseline Scope

Too broad a scope makes data hard to interpret; too narrow a scope may miss causes or impacts sitting in another component. Before measuring, specify **subject, boundaries, flows, timeframe, and applicability conditions**.

### Common Scope Dimensions to Define

| Dimension | Example questions |
| --- | --- |
| System/module | Only the ordering module, or inventory and reporting services too? |
| Business flow | Order creation, cancellation, stock sync, or all? |
| Users/teams | Developers of one squad or all teams sharing the CI platform? |
| Environment | Local, CI, staging, or production? |
| Change type | Logic PRs, dependencies, docs, or generated code? |
| Timeframe | Four weeks, one release cycle, or a peak-load window? |
| Data conditions | Data size, customer tier, region, traffic, and API version? |
| Exclusions | Manual jobs, runner-error reruns, or bot PRs—included or excluded? |

For example, to understand CI time for the payments module, decide whether release jobs, automated dependency bot PRs, and infra-caused reruns are counted. If filtering rules shift between baseline and post-improvement periods, the two datasets are no longer directly comparable.

### Distinguish System Scope from Measurement Scope

- **System scope:** the software, module, workflow, or user group under study.
- **Measurement scope:** the specific events and records included in the metric.

For instance, system scope is the entire checkout service, while lead-time metrics are measured on PRs altering business logic, excluding documentation-only PRs. State both clearly.

### State Explicitly What Is Out of Scope

Excluding something does not mean it is unimportant. It clarifies the limits of your conclusions:

- Production deploy time is not yet measured.
- Data from a team on the legacy system is not yet included.
- Automated PRs changing only lockfiles are excluded.
- Errors originating from external providers are not yet surveyed.

If an out-of-scope factor turns out to alter conclusions, expand the baseline or note it clearly as a limitation to monitor.

## 4. Choosing Metrics That Reflect the Quality to Improve

No single metric represents source code quality. Metrics must link to the problem and outcome the team wants to improve.

### Common Metric Categories

| Category | Example metrics | What it can reflect |
| --- | --- | --- |
| Reliability | Escaped production defects, incidents, rollbacks, per-flow errors | Level of errors impacting users/ops |
| Testability | Flaky test rate, test duration, skipped tests, feedback time | Reliability and speed of the test suite |
| Changeability | PR lead time, review time, places edited per rule change | Friction when developing and changing code |
| Understandability / Maintainability | Onboarding time, owner-lookup frequency, change hotspots | Comprehension cost and concentrated code risk |
| Structure / Dependencies | Dependency graph, impacted module count, dependency cycles | Coupling and change propagation radius |
| Performance / Resources | p50/p95/p99 latency, throughput, CPU, memory, build duration | Responsiveness and resource cost |
| Delivery process | Release frequency, merge-to-deploy time, recovery time | Ability to ship changes and recover |

Metrics in this table are suggestions. Picking a few metrics directly linked to the problem is usually better than collecting dozens nobody uses.

### Lagging vs. Leading Indicators

- **Lagging indicators (outcome):** reflect what already happened, such as incidents, production defects, or rollbacks.
- **Leading indicators:** reflect conditions likely to affect future outcomes, such as flaky tests, untested risky branches, or soon-to-be-unsupported dependencies.

For example, fewer incidents can be a positive signal, yet over a short window it is not enough to prove higher quality. Better regression tests can be a leading signal, but only when tests contain useful assertions and run in the pipeline.

Combine an outcome metric with one or more relevant leading indicators. Avoid treating one proxy metric as the real goal.

### Balancing Speed and Reliability

If the team optimizes CI duration, also monitor flake rate, skipped tests, and post-merge defects. If optimizing static analyzer finding counts, track confirmed findings, suppressions, and real missed bugs. A change can improve one number while degrading quality elsewhere.

## 5. Define Metrics Before Collecting Data

Identical metric names do not always mean the same thing. "Review time" might run from PR creation to first approval, or from reviewer assignment to completion. "Flake rate" might be computed per test, per run, or per pipeline. Without clear definitions, comparing across teams or time periods easily misleads.

Every metric should have a **measurement contract**:

| Element | What to specify |
| --- | --- |
| Name | Short, consistent name |
| Purpose | Which question does the metric answer? |
| Definition | Which events count and which are excluded? |
| Formula | Numerator, denominator, aggregation method |
| Unit | Minutes, hours, percent, count, requests/second... |
| Data source | CI, Git, issue tracker, APM, logs, or survey |
| Time window | Start/end dates and sampling frequency |
| Segmentation | Module, PR type, environment, load tier, or error type |
| Owner | Who checks data quality and explains fluctuations? |
| Limitations | Missing data, bias, definition shifts, or unmeasured factors |

### Example Metric Definition

**Name:** Time from PR ready for review to first actionable review.

- **Start:** timestamp when the author marks the PR ready for review.
- **End:** timestamp when the first reviewer submits a substantive review (approve, request changes, or meaningful comment).
- **Unit:** working hours; rules for off-hours calculation must be defined.
- **Scope:** PRs modifying checkout module source; excludes bot PRs and doc-only PRs.
- **Aggregation:** report median and appropriate percentiles alongside PR count.
- **Source:** PR events from source-control management system.
- **Limitations:** waiting time for reviewers does not distinguish between reviewer overload, unclear ownership, or poorly described PRs.

This definition does not measure overall review quality or end-to-end time from work start to merge. Do not label it "change lead time" if it only measures one segment of the workflow.

### Formulas Must Specify Aggregation

Suppose five PR durations are 2, 3, 4, 4, and 40 hours:

- Arithmetic mean is 10.6 hours.
- Median is 4 hours.
- Maximum is 40 hours.

The mean is pulled upward by one long case. The median describes the midpoint yet can hide PRs stuck waiting very long. Good reporting states median, high percentiles, and sample size so readers see both typical experience and distribution tails.

Do not pick median or mean simply because one looks nicer. Choose aggregation based on the question and keep it consistent across periods.

## 6. Collecting Representative Data

A reliable baseline must reflect normal operating conditions and important cases. Treating a day with an incident, an unusually huge PR, or an anomalously fast CI run as representative leads to bad decisions.

### Choose an Appropriate Time Window

The window should span relevant variation:

- A full work cycle or release cycle.
- Weekdays and weekends if activity differs.
- Peak and off-peak load windows for performance or operations metrics.
- Diverse change types for lead time or review time.
- Normal CI runs as well as retries if stability is the goal.

No single timeframe fits all metrics. A seasonal service may require weeks or months; a build error reproducible on a PR may need only a few controlled runs to confirm the cause.

### Check Sample Size and Data Quality

When reporting metrics, state:

- Count of observed PRs, test runs, requests, incidents, or samples.
- Count of excluded items and reasons.
- Missing or unjoinable records.
- Unrepresented groups.
- Process or environment changes during the window.

For example, "flake rate dropped from 4% to 1%" sounds clear, yet you must know whether the denominator was 25 or 25,000 runs, whether test selection stayed identical, and whether quarantined tests remained in the calculation. A rate without sample size can mislead.

### Segment to Avoid Hiding Differences

Aggregate metrics can mask groups with very different behaviors:

- Unit tests and integration tests have different runtimes.
- Small PRs and architectural PRs have different review times.
- Read endpoints and write endpoints have different load profiles.
- New modules and legacy modules have different test coverage.
- Code regions differ in change frequency and defect impact.

Segment by factors relevant to the question, without slicing so thinly that each bucket has only a handful of samples. When comparing, keep segmentation consistent between baseline and follow-up periods.

### Example: Defect Rates

If a team logs 8 production defects in a month, that number alone does not prove quality dropped. Check:

- Number of releases and changes that month.
- Usage volume or request count.
- Whether the definition of "production defect" changed.
- Whether detection improved.
- How defects are grouped, split, or classified.

Defect rate per release or per request adds context, yet the denominator must also fit. A severe data defect should not be dismissed merely because request volume is huge.

## 7. Combining Quantitative Data with Qualitative Evidence

Not every aspect of maintainability is directly measurable. Comprehension time for a module, API clarity, or perceived difficulty of changes may require interviews, workflow observation, and concrete examples.

### Common Evidence Sources

| Source | What it can show | What to watch out for |
| --- | --- | --- |
| CI/test reports | Runtime, pass/fail, skipped, flaky, coverage | Verify exact commit, task, and scope |
| Git/PR history | Files changed, review time, back-and-forth edits | Many files do not automatically mean poor architecture |
| Issues/incidents | Bugs, impact, recovery time, recurring causes | Classification and logging rigor may vary |
| APM/logs/traces | Latency, errors, throughput, actual call paths | Check sampling, retention, and configuration |
| Static analysis | Findings, hotspots, complexity, dependencies | Findings need contextual verification |
| Developer interviews | Pain points, comprehension time, reliance on tribal knowledge | Subject to memory and expectation bias |
| Review/onboarding observation | Where newcomers stall, repeated questions, missing docs | Get consent and avoid turning observation into personal evaluation |
| Short surveys | Confidence, friction, and team experience | Use neutral questions with clear sample and context |

### Interview for Evidence, Not Blame

Helpful questions:

- Last time you needed to change this rule, where did you look in the code?
- Which part took the longest and why?
- Was there a step where you had to ask a specific person to explain?
- Which tests or docs gave you confidence to make the change?
- What most commonly forces revisions after review?
- Do you have a specific PR or bug example to illustrate?

Avoid leading questions such as "this module is very hard to understand, right?" or "do you think we should rewrite it?" Such prompts tend to elicit answers confirming pre-existing assumptions.

### Triangulate Evidence

Whenever possible, check a problem across multiple independent sources. For instance, the hypothesis "the pricing module is hard to change because rules are duplicated" can be supported by:

- PR history showing the same rule is often modified across multiple files.
- Incidents or defects showing two paths previously diverged.
- Developers describing having to trace several locations before editing.

If the three sources disagree, that is also important information. The problem may occur only in one change type, or PR data may omit work done outside Git.

## 8. End-to-End Example: Setting a Baseline for the Checkout Service

Suppose a team wants to improve the reliability of the checkout service. In recent reviews, developers noticed regressions appearing after pricing changes and CI tests taking a long time. The team does not yet know whether to prioritize tests, code structure, or CI infrastructure.

### 8.1. State the Problem and Boundaries

Initial statement:

> In the checkout service, changes involving pricing and discounts often require updating multiple layers, and several regressions were discovered after merge. CI also has long feedback times, though it is unclear whether time goes to unit tests, integration tests, or runner wait. The baseline will focus on PRs modifying pricing logic over the past six weeks, related tests, and CI feedback times for those PRs. Production deploy duration and services outside checkout are out of initial scope.

This is a starting scope, adjustable if evidence shows errors originate in another service.

### 8.2. Choose Metrics and Definitions

| Metric | Example definition | Source |
| --- | --- | --- |
| Pricing logic PR count | PRs touching source files in defined pricing/discount areas | PR history |
| Time from PR ready to first review | Working hours between those two events | PR events |
| CI time | From job start to completion; separate queue time and execution time if available | CI reports |
| Related flaky tests | Tests giving varying outcomes across runs on the same revision/controlled input | Test reports |
| Post-merge regressions | Defects confirmed related to pricing logic changes | Issues/incidents |
| Places edited per rule | Number of implementations/config points needing updates for a similar change | PR diffs and reviews |

The metric "places edited per rule" must define what counts as one place: file, class, module, or rule source. If people count differently, results cannot be compared.

### 8.3. Record a Hypothetical Baseline

The following figures are **purely hypothetical to illustrate table structure**, not real project data:

| Metric | Hypothetical baseline value | Sample / limitations |
| --- | ---: | --- |
| Pricing logic PRs | 12 | Six weeks |
| Median ready-to-first-review | 7 working hours | 12 PRs; not stratified by size |
| Median CI execution time | 16 minutes | 12 PRs; excludes runner wait time |
| Related flaky tests | 3 tests | 40 tracked tests; flaky defined as varying outcomes on same revision |
| Confirmed regression defects | 2 | 12 PRs; manual classification from issues and reviews |
| Rule implementation points edited | Median 2 points | 6 policy-changing PRs; counting rule needs standardization |

Do not interpret "2/12 PRs caused bugs" as a universal defect probability for all checkout changes. The sample is small, covers only one PR category, and uses manual classification; state these limits when making decisions.

### 8.4. Use the Baseline to Pick Next Questions

These numbers do not yet prove causes. The team can investigate:

- Do the two regression defects share a cause? Are they tied to duplicated rules or missing boundary tests?
- Do the three flaky tests run concurrently against shared data?
- Is the 16-minute CI time mostly execution or queue wait?
- Do the two policy implementation points actually share one contract, or does one use historical pricing?
- Do PRs wait long for review due to missing reviewers, missing context, or change size?

These questions guide targeted improvements. If queue time dominates, adding workers or optimizing tests may have less impact than expected. If flakiness comes from a shared DB, switching test frameworks alone may not fix it.

### 8.5. Set Targets After Understanding the Baseline

After investigating, the team can set a balanced goal, for example:

- Reduce median CI execution within pricing-logic PRs.
- Avoid increasing flaky or skipped tests.
- Protect thresholds and rounding rules with regression tests.
- Monitor regression defects across subsequent cycles.

Concrete targets must reflect baseline levels, team capacity, and acceptable risk. Do not pick arbitrary numbers merely to look ambitious.

## 9. Comparing Before and After Without Overclaiming

After implementing an improvement, compare against baseline using identical definitions and roughly equivalent conditions. If measurement methods changed, build a bridge or explicitly note that the two periods cannot be directly compared.

### Common Confounding Factors

- **Workload:** the follow-up period has fewer or smaller PRs.
- **Change mix:** the team worked on easier or lower-risk modules.
- **Environment:** runners were upgraded, test DB got faster, or caching improved.
- **Staffing:** team size changed, experience shifted, or reviewers were assigned differently.
- **Process:** how PRs are marked ready, how defects are triaged, or test selection changed.
- **Seasonality/load:** request volume, releases, or user activity differed.
- **Measurement:** timestamps, filters, or metric definitions changed.

If CI speeds up after a runner upgrade, do not attribute the entire gain to test refactoring. If defects fall during a month with fewer releases, be cautious before concluding code structure made the system more reliable.

### Like-for-Like Comparison with Identical Definitions

A before/after table might include:

| Metric | Baseline | Post-improvement | What to check |
| --- | --- | --- | --- |
| Median CI execution | 16 minutes | 12 minutes | Same module, PR type, and calculation? |
| Flaky tests | 3/40 | 2/42 | Did test selection change? Were old flaky tests fixed or quarantined? |
| Regression defects | 2/12 PRs | 1/14 PRs | Consistent defect classification? Large enough sample? |
| Median first review | 7 hours | 5 hours | Comparable reviewer count and PR sizes? |

The post-improvement values here are also **illustrative hypotheticals**. They do not prove causality if environment or samples changed. Good reporting states variance, supporting data, confounders, and confidence level.

### When Can You Say a Change Contributed to Improvement?

A cautious conclusion might read:

> "After separating tests sharing a DB and scoping fixture data per test, the flaky test rate in the checkout group fell over the four-week observation window. Run counts and test scope were similar to baseline. We have not fully ruled out the impact of runner changes in week two; further observation is needed before generalizing to the whole repository."

This conclusion is bounded yet useful because it states the action, observation, and uncontrolled factors.

## 10. Saving the Baseline as an Auditable Record

Baselines should be stored where the team can find and update them, such as issues, improvement docs, or ADRs. A table of numbers lacking definitions, sources, and limits quickly loses meaning when personnel change.

### Baseline Record Template

```yaml
baseline:
  id: BASELINE-CHECKOUT-001
  title: Checkout pricing change and CI feedback
  purpose: >
    Understand regression risk and feedback delay for pricing changes
    before selecting an improvement.
  scope:
    system: checkout
    workflows:
      - pricing
      - discount
    change_types:
      - application-code PR
    period:
      start: 2026-09-01
      end: 2026-10-12
    exclusions:
      - documentation-only PR
      - automated dependency update
  metrics:
    - name: ci_execution_median
      definition: >
        Median elapsed execution time from job start to completion;
        excludes runner queue time.
      unit: minutes
      source: CI reports
      sample_count: 12
      value: 16
      limitations:
        - small sample
        - PR sizes not stratified
    - name: confirmed_regression_defects
      definition: >
        Defects confirmed as regressions in pricing changes
        during the observation period.
      unit: count
      source: issue tracker and PR review
      sample_count: 12
      value: 2
      limitations:
        - manual classification
        - detection may be incomplete
  assumptions:
    - metric definitions remain unchanged during comparison
  owner: checkout-team
  recorded_at: 2026-10-14
  review_when:
    - scope changes
    - metric definition changes
    - new evidence changes the problem statement
```

This is an illustrative structure, not a mandatory schema. Example values are not real project metrics. A real record must link verifiable reports or data sources while avoiding unnecessary tokens, personal data, or sensitive logs.

### Records Must Preserve Change History

If a metric's definition changes, do not silently overwrite old values. Record:

- Old and new definitions.
- Reason for the change.
- Effective date of the new definition.
- Whether old baselines can be recomputed under the new definition.
- Which time intervals are non-comparable.

This matters because a dashboard can appear improved merely because the calculation changed. Definition history helps readers distinguish **real change** from **measurement change**.

### Single Observation Record Template

An observation should include at minimum:

```text
Metric: ci_execution_time
Revision: <commit or pipeline run id>
Observed at: <timestamp>
Value: <value and unit>
Scope: <module, job type, environment>
Source: <traceable report/log>
Conditions: <cache, runner, toolchain, test selection>
Notes: <anomalies or limitations>
```

You do not need manual records for every job if CI already stores complete metadata. The goal is ensuring aggregate numbers trace back to raw observations when investigating.

## 11. Missing Data and When No Good Baseline Exists Yet

Many teams lack complete telemetry, have inconsistent issue classification, or lack full revision history in PRs. Never invent a number to finish a table. Start with a **provisional baseline** and improve measurement.

### Three Evidence Levels

| Level | Example | How to use |
| --- | --- | --- |
| Reliable system data | CI records timestamps and revisions; APM has clear definitions | Compute metrics within data scope |
| Partial data | Issues logged but classification inconsistent; some jobs lack reports | Use to form hypotheses; state missing rate |
| Mostly qualitative | Developers recall painful fixes; incomplete logs or history | Record as observations/interviews; do not convert into exact rates |

### How to Start When Data Is Insufficient

1. Pick one small question and narrow scope.
2. Gather recent verifiable examples.
3. Agree on definitions for new observations.
4. Start recording data from a defined date.
5. Clearly label the initial period as a provisional baseline.
6. Improve telemetry or logging processes if missing data constrains decisions.

For example, if you do not know how many PRs wait on review due to missing reviewers, start recording ready time, first-review time, and wait reasons for a few weeks. Then see if data suffices for analysis.

### Do Not Fill Gaps with Assumptions

If the issue tracker only logs user-reported bugs, recorded bugs do not equal total true defects. If CI saves only final runs after retries, flake rates appear artificially low. If developers are asked months later, memory omits cases.

Write "no reliable data yet" rather than concluding "no problem." Missing data itself can be an improvement item, especially when demonstrating reliability or investigating incidents.

## 12. Avoiding Turning Baselines into Pressure Tools

Measurement helps teams learn, yet can drive gaming behavior when used for individual evaluation or direct rewards/penalties.

Examples:

- Setting a PR-per-person target leads to unnatural PR splitting.
- Setting a review-time cap can push reviewers to rubber-stamp approvals.
- Setting a single minimum coverage gate can incentivize weak assertions.
- Counting fewer findings can encourage broad suppressions.
- Counting fewer incidents can cause downgrading or underreporting incidents.

### Principles for Responsible Metric Use

- Measure **systems and processes** to find improvement opportunities; do not judge individual capability from isolated metrics.
- Explain the measurement purpose before collecting data.
- Use balanced metrics; when optimizing speed, track quality and stability.
- Let the team audit definitions, spot bad data, and surface confounders.
- Never hide excluded samples, skipped tests, or suppressed findings.
- Minimize personal data and restrict access to authorized purposes.
- State clearly when metrics inform operations, quality, or resource decisions.

### Measurement Does Not Replace Conversation

A chart showing rising review time cannot tell whether reviewers are overloaded, PRs lack descriptions, business requirements are unclear, or dependent teams are waiting. Use metrics to ask questions and talk with the people doing the work. Do not infer motives or judge people from a composite metric.

## 13. A Baseline Is an Updatable Reference Point

A baseline is not an immutable constant. It may need updating when:

- System scope or business workflows change.
- Metrics are redefined or data sources fixed.
- Toolchain, CI runners, release processes, or ownership change significantly.
- Seasonality, load events, or product shifts make old data unrepresentative.
- A causal hypothesis is disproved and a different scope must be measured.

When updating, retain the **previous baseline version** and document why. If environment shifts make measurements non-comparable, run old and new methods in parallel briefly or establish a new baseline.

### When to Keep the Same Baseline

Keep the same definitions and scope when the question remains identical, conditions are fairly stable, and data stays representative—e.g., comparing CI duration of the same module, job type, and execution-time formula.

### When to Create a New Baseline

If a team moves from a monolith to multiple services, switches CI platforms, or overhauls review workflows, old metrics may no longer reflect the same system. Record a new baseline and explain why direct comparison with earlier numbers is invalid.

Do not force two periods onto one chart if definitions or scopes differ. A neat trendline built on mismatched comparisons undermines decision reliability.

## 14. Common Mistakes When Setting Baselines

| Mistake | Why it misleads | How to address |
| --- | --- | --- |
| Picking one unusual run as baseline | Unrepresentative of normal conditions | Use proper window and sample; keep outliers for investigation |
| Measuring too many irrelevant metrics | Wastes effort without aiding decisions | Start from concrete questions and risks |
| Not defining numerator/denominator | Rates across periods cannot be compared | Write formula and inclusion rules |
| Reporting only averages | Extreme values mask typical experience | Show median, percentiles, distribution, and sample size as appropriate |
| Reporting counts without denominators | Hides how work volume changed | Add suitable denominator and still note severe individual events |
| Mixing heterogeneous groups | Small groups get masked by large ones | Segment by relevant factors and keep segments consistent |
| Changing definitions midstream unrecorded | Shifts may stem purely from measurement | Version definitions and effective timestamps |
| Treating partial data as complete | Understates issues or inflates gains | Report sample size, missing data, and uncovered sources |
| Treating correlation as causation | Multiple factors shift simultaneously | Note confounders, test hypotheses, phrase conclusions cautiously |
| Ranking individuals by metrics | Creates metric gaming and hides issues | Improve systems; pair metrics with conversation and context |
| Choosing baseline after seeing results | Risks picking a favorable window | Lock scope and metrics before post-change evaluation |
| Omitting sources and revisions | Numbers cannot be traced back | Link reports, commits, pipeline runs, and formulas |

## 15. Pre-Improvement Baseline Checklist

Before picking a solution, check:

- [ ] Problem is described using observed symptoms and impacts.
- [ ] Causes are recorded as hypotheses until backed by evidence.
- [ ] System, workflow, change-type, and environment scope are defined.
- [ ] Timeframe and data conditions represent the question adequately.
- [ ] Exclusions and limitations are explicitly documented.
- [ ] Every metric has a definition, formula, unit, source, and owner.
- [ ] Sample sizes, missing data, and outlier handling are disclosed.
- [ ] Important segments are analyzed separately where needed.
- [ ] Both quantitative and relevant qualitative evidence are present.
- [ ] Metrics balance speed, reliability, and changeability.
- [ ] Data is used for improvement with privacy safeguards.
- [ ] Baseline is saved with measurement date, revision/source, and definition version.

Not every project needs every metric category. The checklist highlights gaps; explain non-applicable items instead of collecting data without purpose.

## 16. Practice Exercises

### Exercise 1 — Turn Impression into Problem Statement

A developer says: "The customer module is really hard to change and tests are always slow." Rewrite this into a problem description with scope, symptoms, impact, current evidence, and unknowns. Leave solutions out of the statement.

### Exercise 2 — Choose Measurement Scope

The team wants to measure CI feedback time for payment-service PRs. Define system, PR types, job types, environment, timeframe, and exclusions. Explain why runner wait time and execution time should not be combined if the question is test performance.

### Exercise 3 — Define a Metric

Write a measurement contract for "flaky test rate." Specify observation unit (test vs. test run), criteria for calling a failure flaky, denominator, timeframe, handling of retries and quarantined tests. State limitations if only final pipeline outcomes are stored.

### Exercise 4 — Read Numbers Cautiously

Review times for five PRs are 2, 3, 4, 4, and 40 hours. Compute mean and median; explain what question each answers. Explain why the 40-hour PR should be inspected rather than automatically discarded as an outlier.

### Exercise 5 — Triangulate Sources

A team suspects a business rule is duplicated in multiple places. Propose evidence from Git/PRs, incidents/issues, and developer interviews. State one finding that could disprove the initial hypothesis.

### Exercise 6 — Assess Representativeness

Baseline covers 4 PRs during a major release week; follow-up covers 20 small PRs in a quiet month. Show why direct comparison misleads and how segmenting or extending measurement produces better results.

### Exercise 7 — Build a Checkout Baseline

Based on Section 8, create a baseline table with at least three metrics, definitions, hypothetical values, sample sizes, sources, and limitations. Clearly separate hypothetical data from real data.

### Exercise 8 — Identify Confounders

After optimizing tests, CI is 30% faster. At the same time, the team upgraded runners, removed some integration tests, and changed caching. Write a cautious conclusion and propose evidence collection to isolate each change's effect.

### Exercise 9 — Prevent Metric Gaming

A manager sets a target that each developer must merge at least five PRs per week with review time under two hours. Analyze likely gaming behaviors, balancing metrics to track, and how to use baselines for process improvement rather than individual ranking.

### Exercise 10 — Write a Baseline Record

Choose a quality issue in a project. Write a record with purpose, scope, timeframe, metrics, definitions, sources, sample sizes, limitations, owner, and review trigger. Could someone uninvolved in data collection tell where the numbers came from and which conclusions are not yet justified?

**Self-assessment criteria:** solutions should connect **problem → scope → defined metrics → sources and samples → limitations → how baseline informs next decisions**. A number without a formula, source, or context is not yet reliable evidence.

## Key Takeaways

**Evidence-based improvement starts with understanding the current state.** Describe symptoms and impact before choosing solutions; bound the system, flows, timeframe, and measurement conditions; define metrics with formulas, units, sources, and owners; combine numbers with examples and real feedback. Check samples, missing data, confounders, and conclusion limits. Store traceable baselines and update definitions transparently. The goal is not pretty dashboards or ranking people, but helping teams pick the right improvements and know whether the software is becoming **more reliable, easier to understand, and easier to change**.
