# Selecting Metrics from Goals and Questions to Answer

**Chapter:** Measurement  
**Module scope:** `VALIDATION_TESTING_STRATEGY`

Testing measurement is only valuable when it helps the team make better decisions. A dashboard can display dozens of numbers such as the number of tests executed, pass rate, code coverage, defects found, or pipeline duration. However, without knowing which questions those numbers answer, the team easily optimizes the measured activity instead of improving product quality.

Selecting metrics must start from the goals, questions, and decisions that consumers of the information must make. If the goal is to reduce release risk, the team needs to know which critical risks have been tested and what gaps remain. If the goal is to shorten feedback, it is necessary to measure the time from change to reliable results while understanding wait time and investigation time. If the goal is to improve the reliability of the automation suite, a simple pass rate is not enough; flaky tests, retries, maintenance time, and defect detection capability must be examined.

This lesson presents how to translate goals into measurement questions, select appropriate metrics, define calculation methods and data sources, distinguish lagging indicators from leading indicators, design actionable dashboards, and avoid misleading measurements. The focus is on building a measurement system that serves testing decisions and continuous improvement.

After this lesson, learners will be able to:

- Translate quality or operational goals into questions that need to be answered.
- Distinguish between goals, questions, metrics, thresholds, and actions.
- Select a balanced set of metrics based on risk and context.
- Write clear measurement definitions with formulas, scope, and data sources.
- Distinguish between leading indicators, lagging indicators, and balancing measures.
- Assess the limitations, reliability, and potential misinterpretation of metrics.
- Design dashboards and review cadences tied to specific decisions.
- Use measurement results to adjust testing strategy without creating perverse optimization incentives.

## 1. Start from goals, not from available data

Many teams start measurement by looking at what charts existing tools provide. This approach easily produces dashboards with many numbers but little connection to decisions. A better approach is to define the goal first, and only then find the data that needs to be collected.

### 1.1. Distinguish between goals and metrics

- **Goal:** the state or outcome the team wants to achieve, e.g., reducing the risk of severe defects escaping to users.
- **Measurement question:** what needs to be known to assess progress or choose an action, e.g., have high-risk flows been tested on the release build?
- **Metric:** a quantity defined to answer the question, e.g., the percentage of high-risk flows with valid test evidence.
- **Target/threshold:** a reference level to identify situations requiring attention, e.g., 100% of mandatory checks must be completed before release.
- **Action:** the decision taken when reading the result, e.g., adding tests, delaying the release, or accepting the risk under proper authority.

A metric does not create improvement by itself. Its value lies in helping answer a question and triggering an appropriate action.

### 1.2. Examples of translating goals into questions

| Goal | Question to answer | Metrics that can be used |
|---|---|---|
| Reduce severe defects escaping to production | Which severe risks are still untested or detected too late? | Severe defects escaped post-release; percentage of high risks with test evidence |
| Shorten feedback for developers | How long does it take from submitting a change to getting reliable test results? | CI feedback time; build queue time; failure triage time |
| Increase automation reliability | Are test results consistent and explainable? | Flaky rate; retry rate; investigation time; percentage of tests with an owner |
| Improve regression effectiveness | Does the regression suite detect critical defects within the allowed time? | Suite duration; pre-release defects detected; risk scope tested |
| Improve defect fixing workflow | Are fixes verified thoroughly and rarely reopened? | First-pass retest rate; reopen rate; time from handoff to closure |
| Use resources effectively | Is capacity allocated to critical risks and work? | Workload by work type; wait time; buffer utilization rate |

### 1.3. Write questions that lead to action

A good question must be specific and tied to a decision. For example:

- “Is quality good?” is too broad and does not point to an action.
- “How many severe defects were detected post-release in the last three releases, and which root causes recurred?” helps the team examine testing gaps.
- “What percentage of pull requests receive reliable test results within 15 minutes?” helps the team examine pipeline duration and fast-check scope.
- “Which tests retry frequently without an identified root cause?” helps the team prioritize handling flaky tests.

One question may require multiple metrics. Conversely, one metric may support multiple questions, though it must be interpreted according to each context.

## 2. Build the goal → question → metric → action chain

This chain ensures every metric has a clear purpose and does not exist merely to fill a dashboard.

### 2.1. Four design steps

1. **State the goal:** describe the outcome to improve, the beneficiaries, and the scope.
2. **Formulate the question:** identify the unknown that prevents the team from deciding.
3. **Select the metric:** define a collectible quantity to answer the question.
4. **Specify the action:** state what will be reviewed when a metric changes or crosses a threshold.

Example:

| Component | Content |
|---|---|
| Goal | Reduce time to detect defects introduced by code changes |
| Question | How long does it take from commit to a reliable signal? |
| Primary metric | Median and 90th percentile of CI feedback time |
| Supporting metrics | Queue time, execution time, failure triage time |
| Action | Split fast suite, reduce queue, improve runners, or remove flaky tests from blocking gates per policy |

### 2.2. Select consumers and decision cadence

Metrics can serve multiple levels:

- **Developer:** needs fast feedback on current changes and specific failures.
- **Test engineer/QA:** needs to know scope, stability, data quality, and test gaps.
- **Test lead:** needs to coordinate resources, priorities, and risk across cycles.
- **Engineering/release manager:** needs to make decisions on releases, capacity, and improvement investments.
- **Product owner/business owner:** needs to understand risks to users and business operations.

One dashboard does not have to serve every audience. Different users need different levels of detail and frequency. For example, developers view results per commit; leadership views trends by month or release.

### 2.3. Check whether a metric is truly needed

Before adding a metric, ask:

- What question does this metric answer?
- Who will use it?
- What decision could change thanks to this information?
- Is there reliable data to compute it?
- Does another metric already answer the same question?
- Are the collection and maintenance costs proportional?
- Can the metric be gamed or induce undesirable behavior?

If no user or action can be identified, consider not putting the metric on the dashboard yet.

## 3. Distinguish types of metrics

Not all metrics reflect the same aspect. Combining different types of metrics helps the team understand both outcomes and the factors leading to them.

### 3.1. Leading indicators

Leading indicators reflect activities or conditions that can influence future outcomes. Examples:

- Percentage of changes with risk analysis before merge.
- Percentage of critical tests with an owner.
- Percentage of migrations tested on a clean database.
- Percentage of flaky tests resolved within the target timeframe.
- Percentage of changes with tests at the appropriate layer.

Leading indicators help the team intervene early, but they do not guarantee the final outcome. A high rate of risk reviews does not prove all risks were correctly identified.

### 3.2. Lagging indicators

Lagging indicators reflect what has already happened:

- Number or rate of defects escaping to production.
- Number of incidents related to changes.
- Post-release rollback or hotfix rate.
- Incident recovery time.
- Defect reopen rate after retest.

These metrics are important, but they often arrive late and can be influenced by many factors outside testing.

### 3.3. Balancing measures

Balancing measures help detect side effects when optimizing a goal. Examples:

- Reducing pipeline duration while tracking escaped defects and skipped test scope.
- Increasing automation rate while tracking maintenance hours and flaky rate.
- Increasing executed test count while tracking feedback time and defect detection value.
- Increasing rapid defect closure rate while tracking reopen rate and recurring defects.

If only speed is measured, the team may drop critical checks. If only test count is measured, the team may create redundant tests. Balancing measures help reveal the cost of an improvement.

### 3.4. Activity, quality, and flow metrics

Metrics can be grouped by question:

| Group | Question | Examples |
|---|---|---|
| Activity | How much work did the team do? | Tests executed, builds run, defects retested |
| Result quality | Is the system or test reliable? | Escaped defects, flaky rate, reopen rate |
| Flow efficiency | How fast and steadily is work completed? | Lead time, cycle time, CI duration |
| Protection level | Which critical risks have been checked? | Risks with tests, requirement scope with evidence |
| Resources | How is capacity being used? | Retest hours, maintenance hours, buffer, runner utilization |

Activity volume should not be used as the sole proxy for quality or effectiveness.

## 4. Select metrics by testing goal

Each goal needs a small, balanced set of metrics with clear definitions. Below are common examples in testing strategy.

### 4.1. Goal: reduce escaped defect risk

Questions:

- Which severe defects appeared after release?
- Which critical risks still lack test evidence?
- At which layer and how late are defects detected?

Metrics that can be used:

- Production defects by severity and root-cause group.
- Percentage of severe defects detected pre-release.
- Percentage of high risks with tests and valid recent results.
- Rate of recurring defects with similar root causes.
- Number of incidents related to changes not tested at the appropriate layer.

Do not simply count total defects. Analyze severity, exposure level, product type, number of changes, and observation window.

### 4.2. Goal: shorten CI feedback

Questions:

- How long does it take from submitting a change to getting reliable results?
- Is time spent in queueing, building, testing, or investigating?
- Does the fast test suite detect critical defects early enough?

Metrics:

- Median and 90th percentile of feedback time.
- Runner wait time and execution time.
- Percentage of jobs retried or canceled.
- Percentage of critical defects detected in early pipelines.
- Flaky test rate in merge-blocking suites.

Do not measure only the average time, because a few very slow jobs can be masked. Percentiles help understand the experience of most runs as well as slow cases.

### 4.3. Goal: increase automation reliability

Questions:

- Are results stable under equivalent conditions?
- How much time is spent investigating false failures?
- Do tests have owners and stay updated when the product changes?

Metrics:

- Confirmed flaky run rate.
- Number of retries per pipeline.
- Time to resolve flaky tests.
- Overdue quarantined test rate.
- Percentage of tests with an owner and required metadata.
- Percentage of critical tests with stable results across representative runs.

A simple pass rate is insufficient because a test may pass after multiple retries or not run at all due to being skipped.

### 4.4. Goal: improve defect handling workflow

Questions:

- Are fixes retested under the right conditions?
- How many defects have to be reopened?
- What is the wait time from handoff to retest?
- Do closed defect records have sufficient evidence?

Metrics:

- First-pass retest rate.
- Reopen rate by severity and root-cause group.
- Time from `Ready for retest` to result.
- Percentage of closed defects linked to a build and test run.
- Percentage of defects closed with an appropriate resolution.

Do not use defects closed per day as the sole performance measure. That can encourage closing defects before sufficient evidence exists.

### 4.5. Goal: improve risk coverage

Questions:

- Are severe risks linked to tests?
- Do changes have impact analysis and regression selection?
- Which critical requirements still lack evidence?

Metrics:

- Percentage of critical risks with maintained tests.
- Percentage of changes with impact analysis and related tests.
- Number of high risks lacking checks or having checks that are no longer valid.
- Percentage of mandatory checks completed before release.

Code coverage can supplement information about executed code, but it does not replace linking requirements and risks to tests.

### 4.6. Goal: use resources effectively

Questions:

- How much capacity does the team spend on retesting, regression, and ad-hoc work?
- Which resource frequently becomes a bottleneck?
- Is automation maintenance effort proportional to its benefits?

Metrics:

- Hours worked by work category.
- Buffer utilization rate and number of buffer overruns.
- Wait time for environments, builds, or specialists.
- Cost per run or per regression cycle.
- Maintenance hours per test group or per period.

Do not optimize every individual's utilization to 100%. A team without flexible capacity struggles to respond to severe defects or unexpected changes.

## 5. Define metrics precisely

The same metric name can be calculated differently across teams. Without a shared definition, dashboards easily lead to wrong conclusions.

### 5.1. Metric definition template

Each metric should have:

- **Name:** short, clear, and unambiguous.
- **Purpose:** the question the metric answers.
- **Definition:** the quantity measured and the subject being counted.
- **Formula:** numerator, denominator, unit, and filtering rules.
- **Scope:** product, environment, suite, team, or time period.
- **Data source:** CI, test management, defect tracker, incident system, or time tracking.
- **Frequency:** per commit, daily, sprint, release, or monthly.
- **Owner:** the person responsible for the definition and data quality.
- **Threshold/target:** reference level along with rationale.
- **Action:** what to review when the metric changes.
- **Limitations:** what the metric does not prove.

### 5.2. Define numerator and denominator

For example, “test pass rate” needs clarification:

- Is the denominator the number of scheduled tests, tests actually started, or tests with a final result?
- How are skipped, blocked, timed-out, or quarantined tests counted?
- Are retries counted as one test or multiple attempts?
- Are tests canceled because a pipeline was stopped included?
- Is the rate calculated per job, suite, commit, or time period?

One possible definition is:

\[
\text{Pass rate} = \frac{\text{Number of tests with PASS result on first attempt}}{\text{Number of tests started with a classified result}} \times 100\%
\]

This is just one choice. If a team wants to measure the final result after retries, it should give it a separate name like `final pass rate` and still report the first attempt. Do not merge two meanings into the same chart.

### 5.3. Define time intervals

When measuring time, define start and end points clearly. Examples:

- **CI queue time:** from when a job is queued until a runner starts it.
- **Execution time:** from when tests start until results are produced.
- **Feedback time:** from when a change is submitted until the developer receives the needed result.
- **Defect retest lead time:** from when a defect moves to ready for retest until the retest result is available.

Do not call it “testing time” if the metric actually measures wait time or build time as well. Separating components helps locate the real bottleneck.

### 5.4. Define units and scope

Metrics can be calculated per test, attempt, pipeline, build, defect, change, user, or release. Units must be consistent. For instance, defects per release cannot be directly compared to defects per month if release frequency changes.

### 5.5. Specify how missing data is handled

If timestamps are missing, tests lack owners, or incidents are unclassified, define how they are represented. Do not automatically treat missing data as 0 or PASS. Statuses like `unknown` or `not recorded` can be used, or items can be excluded from calculation with a clear note.

## 6. Common metrics and their limitations

The following metrics are useful when paired with the right questions. No single metric represents overall testing quality.

### 6.1. Pass and fail rates

Indicate the results of executed tests within a defined scope. Separate:

- First-attempt results.
- Post-retry results.
- Skipped or blocked tests.
- Quarantined tests.
- Product defects, test defects, and infrastructure failures.

A high pass rate does not equate to high product quality if the test suite has low value, critical tests are skipped, or oracles are weak.

### 6.2. Flaky rate

One usable definition:

\[
\text{Flaky run rate} = \frac{\text{Number of attempts with confirmed inconsistent results}}{\text{Total eligible attempts}} \times 100\%
\]

Definitions of “eligible” and “confirmed” must be clear. A single fail-then-pass can only be a warning sign; do not conclude flakiness without comparing conditions and evidence.

### 6.3. Defect escape rate

You can track the number of defects detected post-release or the ratio of defects detected in production to total defects in a defined group. However, the denominator must be defined carefully because post-release defects can be reported at different times and severities.

Analyze by severity, defect type, version, exposure level, and root cause. Do not compare raw numbers across periods with vastly different user scales or release frequencies.

### 6.4. Code coverage

Code coverage measures the portion of code executed by tests according to a criterion such as line, branch, or instruction coverage. It helps find unexecuted code, but it does not prove assertions are meaningful or behavior is correct.

High coverage can coexist with weak tests; low coverage in non-critical code may not be a priority. Use it as a signal to support analysis, combined with requirements, risks, mutation testing, or defects detected when appropriate.

### 6.5. Feedback time and pipeline duration

Average duration can be skewed by a few very slow jobs. Use median and percentiles, analyze by job type, and examine queue time separately. Shortening pipelines must be balanced against test scope and escaped defects.

### 6.6. Defect density

Defects per unit of code size or functionality can help compare within similar scopes, but measuring size and complexity has many limitations. Do not use defect density as an individual quality measure or to rank teams without considering context.

### 6.7. Retest first-pass rate and reopen rate

These two metrics support evaluating fix handoff quality and verification processes. Analyze by defect type, complexity, and severity. A low first-pass rate may be due to poor fixes, but it can also be due to changing retest conditions or incomplete defect records.

### 6.8. Test effectiveness

You can examine the number of meaningful defects detected by a test set over a period or the percentage of known defects reproduced by test cases. Avoid assuming more defects found is always better: defect counts can rise due to declining quality, expanded test scope, or changed classification rules.

## 7. Select a balanced set of metrics

A good dashboard does not need many metrics. It needs enough perspectives to avoid false conclusions and support decisions.

### 7.1. Reference balanced model

For the goal of reducing release risk, you can use:

| Perspective | Primary metric | Balancing measure |
|---|---|---|
| Quality outcome | Severe defects escaped post-release | Number of incidents and exposure level |
| Protection level | High risks with valid tests | Risks lacking oracles or with outdated tests |
| Feedback speed | Median/P90 CI feedback time | Percentage of critical tests skipped |
| Reliability | Flaky run rate | Retry rate and investigation hours |
| Resource efficiency | Testing hours by work type | Maintenance hours and wait time |

### 7.2. Avoid redundant metrics

If two metrics answer virtually the same question and lead to the same action, you may only need one primary metric and one detailed breakdown. For example, failed job count and failed job rate can both be useful, but run scale must be distinguished. Do not place both prominently unless they drive separate decisions.

### 7.3. Choose a sufficient quantity

A team can start with a few critical questions and a small metric set. As new needs arise, add metrics based on the decisions requiring support. Dashboards with too many charts often drown out critical signals.

### 7.4. Slice data appropriately

Aggregate metrics can hide problems. Slice by:

- Severity and risk category.
- Module, service, or business flow.
- Testing layer.
- Environment and version.
- Change group or release type.
- Automated vs. manual tests.
- Root-cause group: product, test, data, infrastructure, or dependency.

Do not segment so finely that sample sizes become insufficient to draw conclusions. State observation counts when displaying percentages.

## 8. Set evidence-based thresholds and targets

Thresholds help identify when review is needed, but a number without context can cause wrong behavior.

### 8.1. Distinguish baseline, target, and threshold

- **Baseline:** the current level measured under defined conditions and an observation period.
- **Target:** the desired level within a timeframe.
- **Threshold:** the trigger level for investigation or action.
- **SLO/commitment:** the service or quality level committed to stakeholders, if the organization applies them.

For example, the current baseline P90 CI feedback time is 28 minutes; the target is to reduce it to 20 minutes within the quarter; the alert threshold is P90 exceeding 30 minutes for three consecutive days. Values must be based on real data and needs, not mechanically copied from another organization.

### 8.2. Set thresholds by risk

Not all metrics need the same threshold. For mandatory authorization checks, the target might be 100% of mandatory cases executed and passed before release. For pipeline duration, percentiles and trends can be used instead of a rigid threshold.

### 8.3. Use trends and variance

A single day with an increased fail rate is not necessarily a trend. Consider the time window, sample count, seasonality, product changes, and related events. Use time-series charts, moving averages, or percentiles when appropriate.

### 8.4. Do not create uncontrollable targets

For example, setting a target of “zero production defects” can be unrealistic because quality is influenced by many teams and factors. The testing team can commit to activities within its control, such as testing mandatory risks, maintaining tests, and providing clear evidence; production outcomes should be tracked as a shared product goal.

## 9. Measurement data quality

A metric is only trustworthy when source data is complete, accurate, and consistent.

### 9.1. Common data sources

- CI/CD: job status, queue/run duration, retries, commits, and artifacts.
- Test management: test cases, requirement links, owners, status, and executions.
- Defect tracker: severity, status, resolution, root cause, and timestamps.
- Incident management: production incidents, impact, detection time, and resolution time.
- Repository: diffs, commits, reviews, and change history.
- Monitoring/observability: latency, error rate, availability, and traces.
- Resource planning/time tracking: labor hours, WIP, capacity, and wait times.

You do not have to integrate every source from the start. Begin with the data required for priority questions, then expand under control.

### 9.2. Standardize identifiers

To link data, consistent identifiers are needed for:

- Commits, builds, and pipeline runs.
- Test cases and test executions.
- Defects and incidents.
- Requirements, risks, and modules.
- Releases, environments, and versions.

If each system uses different codes without linkage, root-cause analysis and traceability will be difficult.

### 9.3. Handle duplicate and missing data

One defect may appear in multiple reports or be opened across multiple systems. Merging rules and history preservation are needed. Missing data must be clearly marked; do not assume no defects or passed tests by default.

### 9.4. Synchronize time

When calculating lead time or feedback time, systems must use timestamps with explicit time zones, ideally normalized to UTC at the storage layer and displayed as needed. Skewed system clocks can produce negative durations or incorrect event ordering.

### 9.5. Protect data and access permissions

Dashboards may contain information about vulnerabilities, incidents, customer data, or individual capacity. Apply role-based access control, mask sensitive data, and limit retention periods. Do not use individual data to rank personal performance unless permitted by goals and policies.

## 10. Design dashboards for decision-making

Dashboards should help viewers understand the current status, possible causes, and next actions quickly.

### 10.1. Dashboard structure

A testing dashboard can be divided into:

1. **Current status:** mandatory checks, release gates, and unresolved risks.
2. **Quality trends:** escaped defects, incidents, recurring defects, and severity.
3. **Feedback speed:** CI duration, queue time, retest time, and regression duration.
4. **Reliability:** flakiness, retries, quarantine, and tests missing owners.
5. **Protection level:** risks/requirements with tests, changes with impact analysis.
6. **Resources:** load by category, wait times, and buffer.

Not all groups need to be placed on the same screen. Separate dashboards can be built for developers, QA leads, and release managers.

### 10.2. Display scope and denominators

When displaying percentages, always state observation counts. For example, `95% pass (190/200 tests)` is more meaningful than `95%` alone. State the suite, environment, time period, and calculation method clearly.

### 10.3. Show trends instead of a single snapshot

A single data point only reflects one moment in time. Trends by day, sprint, or release help identify sustained changes. When major events occur, such as changing runners or changing classification rules, annotate the chart so viewers do not misinterpret it.

### 10.4. Enable drill-down from overview to detail

Viewers need the ability to drill down from a metric to related items: jobs, tests, defects, incidents, or changes. If a dashboard only shows aggregate numbers without tracing back to the source, it hardly supports investigation.

### 10.5. State actions or owners

When a metric crosses a threshold, the dashboard or report should indicate:

- What changed?
- What is the scope and level of impact?
- What are the hypothesized causes?
- Who is responsible for investigating?
- When will it be reviewed again?

Do not create alerts for every small fluctuation. Too many alerts cause users to ignore important signals.

## 11. Interpret metrics in context

Metrics do not explain root causes by themselves. Combine quantitative data with change context, qualitative investigation, and domain knowledge.

### 11.1. Correlation does not prove causation

If test pass rate drops after updating the JDK, that alone does not prove the JDK caused the failures. Dependency, runner, or test data changes may have occurred at the same time. Controlled comparisons and evidence are needed.

### 11.2. Rising defect counts can be a positive signal

Detected defect counts can rise because:

- Product quality declined.
- Test scope expanded.
- New tests have better oracles.
- The team improved observability.
- Users can report defects more easily.

Therefore, do not conclude quality declined solely from rising defect counts. Analyze severity, detection location, usage scope, and trends over time.

### 11.3. Rising pass rates can mask gaps

Pass rates can rise if failing tests are quarantined, skipped, or not executed. Track scheduled, started, completed, skipped, and quarantined test counts.

### 11.4. Rising coverage does not equal better testing

Coverage can rise by executing more code without meaningful assertions. Combine with test quality, mutation score if appropriate, traceability, and defects detected.

### 11.5. Comparisons must share the same baseline

Before comparing two teams or two periods, check:

- Are the definitions and formulas the same?
- Are the scope and product type the same?
- Are observation counts comparable?
- Do change rates and release frequencies differ?
- Did tools or data collection methods change?

If the baseline differs, adjust, segment, or explain limitations instead of ranking directly.

## 12. Avoid perverse optimization driven by metrics

When a metric becomes a target, practitioners may alter behavior to improve the number without improving actual outcomes. This is a risk to consider when designing a measurement system.

### 12.1. Counting tests to measure productivity

If a team is evaluated by the number of tests written, duplicate tests, weak assertions, or low-value tests may emerge. Measure risk protection, evidence quality, stability, and defects detected.

### 12.2. Counting closed defects

If the goal is to close as many defects as possible, the team may close them prematurely, use inappropriate resolutions, or avoid picking up complex defects. Balance with reopen rate, evidence quality, recurring defects, and severity.

### 12.3. Optimizing pass rate

If only pass rate is watched, the team may skip difficult tests, quarantine failing tests, or retry until passing. Reports must preserve first-attempt results, retry counts, skipped tests, and untested scope.

### 12.4. Optimizing pipeline duration by reducing checks

Reducing time by dropping critical tests can increase escaped defects. Monitor tested risk scope, late-detected defects, and feedback time concurrently.

### 12.5. Using metrics to rank individuals

Testing metrics are often influenced by complexity, assignments, dependencies, and input quality. Using them to mechanically evaluate individuals can reduce collaboration and encourage hiding issues. Prioritize using numbers to improve processes and system capacity.

### 12.6. Setting targets without a baseline

Arbitrary targets can make the team focus on unrealistic numbers. Measure the baseline, understand variance, and set targets aligned with what can be controlled.

## 13. Example: designing a metric suite for a goal

Suppose the team's goal is **to reduce detection time for critical defects without reducing pre-release protection**.

### 13.1. Measurement questions

- Do changes receive fast test feedback?
- Are severe defects detected in early test runs?
- Does shortening the pipeline reduce testing scope?
- Are tests in the early run reliable?

### 13.2. Metric selection

| Type | Metric | Role |
|---|---|---|
| Primary | Median and P90 time from commit to first CI result | Measure feedback speed |
| Outcome | Severe defects detected pre-release and post-release | Track quality impact |
| Protection | Percentage of high risks with tests in early runs or supplemental pre-release checks | Prevent optimizing speed by dropping risks |
| Reliability | Flaky run rate and retry rate of the early suite | Assess signal trustworthiness |
| Balancing | Percentage of critical tests skipped/blocked and reopened defect count | Detect quality degradation |

### 13.3. Primary metric definition

**P90 CI feedback time** can be defined as the 90th percentile of time from the commit receipt timestamp in the pipeline to the first result of the mandatory check suite.

Rules to state:

- Count only pipelines for changes within the selected scope.
- Use consistent timestamps and the same storage time zone.
- First result excludes retry duration.
- Canceled or blocked jobs are reported separately, not silently excluded from data.
- Segment by runner type or suite if differences are significant.

### 13.4. Setting baseline and target

Suppose the four-week baseline is a median of 12 minutes and P90 of 27 minutes. The team sets a target to reduce P90 to 20 minutes within eight weeks while maintaining the agreed percentage of high risks with test evidence and not increasing severe defects escaping post-release.

These numbers are only examples. The team must check pipeline volume, change counts, and seasonality before comparing.

### 13.5. Decisions based on results

- If P90 increases due to queue time, review runners and job scheduling.
- If P90 increases due to slow tests, analyze the suite and parallelism level.
- If duration drops but skipped critical tests rise, review the test selection strategy.
- If flaky rate rises, address stability before relying on results to block merges.
- If severe defects still escape, analyze risk gaps rather than only continuing to optimize duration.

This example shows that one goal requires multiple supporting metrics to make the right decision.

## 14. Examples of metric definitions

### 14.1. Percentage of high risks with test evidence

\[
\text{Risk evidence rate} = \frac{\text{Number of high risks with valid tests and valid results}}{\text{Total number of high risks in scope}} \times 100\%
\]

“Valid test” must be defined, e.g., a test with a clear oracle, an owner, run on the appropriate version, and with a most recent result meeting policy. A link to an unexecuted test should not be counted as complete evidence.

### 14.2. Defect reopen rate

\[
\text{Reopen rate} = \frac{\text{Number of closed defects reopened in period}}{\text{Number of defects closed in period}} \times 100\%
\]

The team must specify how to handle duplicate defects, defects reopened multiple times, and defects reopened in a different period. Segment by severity and resolution.

### 14.3. Overdue quarantined test rate

\[
\text{Overdue quarantine rate} = \frac{\text{Number of quarantined tests past review date}}{\text{Total open quarantined tests}} \times 100\%
\]

This metric helps identify tests isolated without follow-up action. Each test needs an owner and a review date.

### 14.4. Buffer utilization rate

\[
\text{Buffer utilization} = \frac{\text{Ad-hoc work hours used}}{\text{Buffer hours allocated}} \times 100\%
\]

If it exceeds 100%, the team used more than its reserve capacity. If it is consistently very low, allocation can be adjusted, though variance and rare high-consequence incidents must be considered.

### 14.5. Retest time

You can measure time from when a defect moves to `Ready for retest` until the first retest result. Separate build/environment wait time from tester execution and analysis time to locate the true bottleneck.

## 15. Process for managing the metric catalog

Metrics must be maintained as part of the testing system. When goals, tools, or processes change, definitions may need updating.

1. **Propose the question:** state the decision to support and the consumer.
2. **Select the metric:** identify the smallest quantity sufficient to answer the question.
3. **Define:** write the formula, scope, unit, denominator, and exceptions.
4. **Validate data:** verify sources, completeness, timestamps, and identifiers.
5. **Measure baseline:** collect data over a sufficiently representative period.
6. **Set threshold or target:** based on baseline, risk, and controllability.
7. **Design action:** specify who investigates and what is decided upon a signal.
8. **Pilot the dashboard:** verify users understand and can act on the information.
9. **Review periodically:** check whether metrics remain relevant, accurate, and free of perverse incentives.
10. **Retire metrics that no longer add value:** preserve necessary history, announce definition changes, and avoid maintaining unused dashboards.

### 15.1. Definition changes must be versioned

If the calculation of pass rate, severity, or feedback time changes, record the effective date and the impact on historical comparisons. Do not join data calculated under two different definitions without marking it.

### 15.2. Assign an owner for each metric

The owner is responsible for:

- Maintaining the definition and formula.
- Verifying data sources.
- Monitoring missing or anomalous data.
- Explaining changes and limitations.
- Coordinating with metric consumers to update actions.

The owner does not necessarily collect all data manually; they ensure the metric is meaningful and trustworthy.

## 16. Common pitfalls

### 16.1. Choosing metrics because a tool provides them

A tool may provide dozens of charts, but not every chart supports the goal. Start from the question and use only relevant data.

### 16.2. Using one metric as a proxy for quality

Pass rate, coverage, defect count, or test count does not represent overall quality. Use a balanced set of metrics and interpret them in context.

### 16.3. Failing to define denominators and exceptions

Two dashboards may both say “90% pass,” yet one excludes skipped tests while the other counts them as failures. Formulas and filtering rules must be published.

### 16.4. Comparing raw numbers across different scopes

Comparing defect counts across products with different user bases, release frequencies, and testing levels can be misleading. Segment or normalize by an appropriate unit.

### 16.5. Measuring only after incidents occur

Lagging indicators show what happened, which may be too late to intervene. Supplement with leading indicators for risk, tests, stability, and feedback.

### 16.6. Lacking balancing measures

Optimizing speed without tracking test scope can increase risk. Increasing automation without tracking maintenance can create a burden. Each primary goal should have at least one suitable balancing perspective.

### 16.7. Setting arbitrary targets

Targets without baselines or outside control can erode trust. Measure the current state, understand variance, and agree on realistic targets.

### 16.8. Turning metrics into punitive tools

When numbers are used to rank or penalize individuals, practitioners may hide defects, avoid hard work, or game numbers. Use measurement to improve the system and foster transparent discussion.

### 16.9. Maintaining unused metrics

Outdated dashboards create cost and noise. Review consumers and supported decisions, and retire metrics that no longer add value.

## 17. Pre-dashboard review checklist

Before publishing a metric, check:

- [ ] The metric is tied to a specific goal and question.
- [ ] Consumers and decisions are identified.
- [ ] Name, definition, formula, numerator, and denominator are clear.
- [ ] Unit, scope, and time period are stated.
- [ ] Rules for handling retries, skipped, blocked, quarantined, and missing data are defined.
- [ ] Data sources and data quality are verified.
- [ ] A baseline exists before setting targets, when appropriate.
- [ ] Balancing measures exist to detect side effects.
- [ ] Appropriate segmentation exists without creating overly small samples.
- [ ] The dashboard displays observation counts and trends.
- [ ] Owner, thresholds, and actions upon metric changes are defined.
- [ ] Limitations and risks of misinterpretation are documented.
- [ ] The definition is versioned with an effective date.
- [ ] Metrics are reviewed or retired when they no longer serve decisions.

## 18. Conclusion

Selecting metrics must start from the goals and questions the team needs to answer. A clear chain from goal to question, metric, and action prevents dashboards full of numbers that do not support decisions. Metrics should have unified definitions, formulas, scopes, data sources, owners, and interpretation limits.

A useful measurement system combines leading indicators, lagging indicators, and balancing measures, considering risk, speed, reliability, resources, and evidence quality. Do not use pass rate, coverage, test count, or defect count as the sole proxy for quality. Measure baselines, set evidence-based targets, view trends in context, and tie every signal to a concrete action. When goals change or a metric stops aiding decisions, update or remove it. Good measurement is not about collecting the most numbers, but having enough reliable information to choose the right action.
