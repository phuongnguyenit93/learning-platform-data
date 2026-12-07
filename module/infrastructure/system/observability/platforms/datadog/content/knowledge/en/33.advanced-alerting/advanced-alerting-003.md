# Outlier Monitors and Comparing Across Peers in the Same Group

A worker may stand out because it differs from the rest even without crossing a fixed threshold. Conversely, an entire cluster may slow down together with no single member standing out from its peers. An Outlier monitor helps answer the first question: **which member is behaving differently from an appropriate peer group?**

This lesson belongs to the **Advanced Alerting** chapter, guiding how to design comparison cohorts, understand the algorithms Datadog provides, and validate results before using them in operations. Metric names, tags, numbers, and scenarios in this lesson are all created for lab purposes. This article does not execute algorithms, emit telemetry, create/edit monitors, or send real notifications.

## 1. Distinguish Outlier, Threshold, and Anomaly by the Question Asked

| Question to answer | Mechanism to consider | Primary comparison reference |
|---|---|---|
| Has CPU exceeded an actionable limit? | Metric threshold | A defined numeric condition |
| How does one host differ from equivalent hosts? | Outlier | Peers in the same query set |
| How does a series differ from its expected historical behavior? | Anomaly | Behavior model based on history |

Datadog describes these detection types in [Metric Monitor](https://docs.datadoghq.com/monitors/types/metric/). Choose by purpose; one mechanism does not automatically replace the other questions.

For example, 55% CPU on one host may stand out clearly from other hosts at 15–20%, even without crossing a lab threshold of 85%. It could be load skew, valid workload, or a local issue; an outlier is a signal to investigate, not a root-cause diagnosis on its own.

If all hosts rise to 95%, a relative check may not see any member differing from the group. A threshold on dangerous levels or an application-impact signal may still be necessary for that separate question.

Do not call every outlier a "broken host." What has been observed is a difference under the chosen metric, query, algorithm, and window. Operational conclusions require context on workload, resources, and impact.

## 2. Input Prerequisites Matter More Than Picking an Algorithm First

Datadog documentation requires the metric to be grouped into a set with **at least three members** that have inherently similar behavior. See [Outlier Monitor — Define the metric](https://docs.datadoghq.com/monitors/types/outlier/#define-the-metric).

Members need a valid reason to be compared against each other:

- Same job role or serving tier.
- Comparable resources/capacity, or a meaningfully normalized metric.
- Sufficiently similar incoming load and operating schedule.
- Same unit, instrumentation method, and suitable cadence.
- Tags/group keys actually exist and have data within the evaluated interval.

"Both are hosts" is not enough. Batch workers, API workers, and database nodes can have very different CPU levels even when all are healthy.

A set of three members meets the minimum count yet does not prove a reliable baseline. If two members change roles or fail together, the remaining one may look like the unusual group. You need to understand member counts and the mix of work types over time.

Start by graphing the series before applying any algorithm. If they naturally form distinct steady bands, clarify why before raising tolerance to make unwanted results disappear.

## 3. Design the Comparison Group Using Filters and Grouping

Suppose `lab.worker.cpu_pct` is a GAUGE from 0–100. Each worker has `env`, `service`, `pool`, `region`, and `host` tags. A lab group is designed as API workers in the same pool and region:

```text
avg:lab.worker.cpu_pct{env:lab,service:checkout,pool:api,region:lab-a} by {host}
```

Read the query as two decisions:

| Part | Role in the example |
|---|---|
| Filter | Selects the checkout API cohort in `lab-a` |
| `by {host}` | Keeps each host as a separate series to compare |

Dropping `by {host}` can aggregate hosts into a single series, losing the individual members to compare. Dropping the `pool:api` filter can let batch workers slip into the comparison group.

Adding multiple tags to `by` creates series per tag combination; do not assume it automatically splits the algorithm into independent cohorts for every one of those tags. If each region must be its own peer group, design the corresponding queries/filters and monitors, then verify the actual set of series being compared.

Self-constructed plan example:

```text
Cohort A: env:lab, service:checkout, pool:api, region:lab-a
Cohort B: env:lab, service:checkout, pool:api, region:lab-b

Comparison members in each cohort: host
Do not mix pool:batch with pool:api without a reason to compare them
```

Do not choose a cohort just to get fewer alerts. A cohort must represent members expected to have comparable behavior. If the goal is detecting skew **between regions**, then region becomes the member to keep, and the question/normalization must be designed differently.

## 4. Five-Worker Example: Data Suggests a Difference, Not Yet an Algorithm Result

Self-constructed CPU table for five API workers with identical capacity and workload type under lab assumptions:

| Host | T1 | T2 | T3 | T4 |
|---|---:|---:|---:|---:|
| worker-a | 40 | 42 | 41 | 43 |
| worker-b | 41 | 43 | 42 | 44 |
| worker-c | 39 | 41 | 40 | 42 |
| worker-d | 40 | 42 | 42 | 43 |
| worker-e | 40 | 75 | 80 | 82 |

There is reason to ask why `worker-e` differs from the rest starting at T2. There is not yet a basis to say "Datadog will definitely alert" from this table alone: the outcome still depends on algorithm, window, aggregation, tolerance, and the actual ingested data.

Investigation steps might include:

1. Check request rate per host: is `worker-e` receiving more work?
2. Check role/capacity/version: is the cohort still homogeneous?
3. Cross-check logs/traces in the relevant scope if authorized.
4. Check whether cadence, timestamps, or missing data created a false shape.
5. Only then interpret the outlier result alongside operational impact.

If `worker-e` was legitimately assigned a special task, the difference may be expected. In that case, adjust the peer-group model or alert purpose rather than treating the algorithm as wrong simply for spotting a real difference.

## 5. Two Algorithm Families and Scaled Variants

Datadog provides DBSCAN, MAD, scaledDBSCAN, and scaledMAD; `%` is an option for the MAD family. Function syntax and parameters are described in [Algorithms — Outliers](https://docs.datadoghq.com/dashboards/functions/algorithms/#outliers).

| Option | Main perspective for operators to understand | What to test against history |
|---|---|---|
| DBSCAN | Clusters series with close shapes/values within the window | Shape differences, phase shifts, and largest cluster |
| MAD | Point deviation from the median and percentage of flagged points in a series | Natural spread and how long differences persist |
| scaledDBSCAN | Variant that factors data magnitude when determining closeness | Are small differences relative to magnitude actionable? |
| scaledMAD | Scaled variant of the MAD approach | Are small relative differences unintentionally ignored? |

This table is a way to frame operational questions, not Datadog's complete implementation formula. Do not treat an algorithm name as a guarantee to catch every failure mode.

Current documentation defaults to DBSCAN and guides testing/tuning when results do not fit. Keep that algorithm baseline as a reference rather than changing every parameter and algorithm at once without knowing what changed the result.

## 6. DBSCAN in Datadog Compares Series Within the Window

Datadog describes its DBSCAN variant by treating each series as a multidimensional point whose coordinates are values over time. Nearby series form clusters; series not belonging to the largest cluster are considered outliers under that mechanism. Tolerance adjusts the accepted distance. See Datadog's technical explanation at [Outlier detection algorithms](https://www.datadoghq.com/blog/outlier-detection-algorithms-at-datadog/).

A practical consequence is that it does not just compare one average per host and pick the host with the highest average. Two series with the same average can still differ in when they rise or fall; a time-shifted series can differ from the rest across the window.

Self-constructed example:

```text
worker-a: 20, 20, 60, 60
worker-b: 20, 20, 60, 60
worker-c: 20, 20, 60, 60
worker-d: 60, 60, 20, 20

Average of each series = 40
Shapes at the same timestamps do not match
```

If workloads are supposed to run synchronously, a timing difference may be noteworthy. If workers are designed to run on alternating schedules, that difference can be valid. Questions about synchronization must be answered from the system, not from the algorithm's name.

A larger tolerance allows more difference under the documented DBSCAN mechanism. It is not a fixed CPU threshold: a tolerance value of 3 does not mean CPU is allowed to differ by exactly 3 percentage points or exactly 3× peers.

Before changing tolerance, inspect the series over the same timeframe, peer count, and cohort changes. Do not use it to mask systematic differences caused by mixing worker types.

## 7. MAD: Understand Deviation and Percentage of Flagged Points

MAD stands for median absolute deviation, a measure of spread based on the median. Statistical intuition can be seen through a self-constructed set of numbers:

```text
Values:                    40, 41, 42, 43, 85
Median:                    42
Absolute deviations:        2, 1, 0, 1, 43
MAD of the illustrative set: 1
```

The point 85 is far from the rest in this example. Still, do not take a hand calculation and claim Datadog will alert at one exact fixed distance: the product algorithm evaluates data over the window, normalization factors, and related settings.

In Datadog's description of MAD, tolerance relates to how many deviations a point is from the median; then the percentage of outlying points in a series is used to flag the whole series. See [Outlier detection algorithms](https://www.datadoghq.com/blog/outlier-detection-algorithms-at-datadog/).

The `%` parameter belongs to MAD/scaledMAD, not the percentage of hosts needing to fail in a cohort; see [Algorithms — Outliers](https://docs.datadoghq.com/dashboards/functions/algorithms/#outliers).

Self-constructed arithmetic example: if 5 out of 20 points of a series were flagged by the point-identification step, the ratio is 25%. This is the percentage of **points per series within the evaluated window**, not "25% of hosts are experiencing an incident." How those 5 points are determined and the actual monitor outcome still require verification.

Raising tolerance can make fewer points count as unusual; raising `%` requires the difference to appear across a larger fraction of the series before the entire series is flagged under that mechanism. The two changes do not mean the same thing and can alter detection time differently.

If normal workloads have frequent single-point spikes, test against history containing both valid spikes and the conditions you want to detect. Do not tune `%` on a single known incident and conclude the new persistence level fits all cases.

## 8. Scaled Variants Account for Magnitude, Not Fix a Broken Cohort

A group with large magnitude whose values sit very close together can still show statistically significant differences under unscaled algorithms. ScaledMAD/scaledDBSCAN incorporate data scale into how difference is measured; Datadog explains this at [Introducing new scaled algorithms](https://www.datadoghq.com/blog/scaling-outlier-algorithms/).

Self-constructed example: memory used across hosts hovers around 10,000 MiB and differs by a few MiB. Operators must decide whether that small difference warrants action. Looking at a 0–large-magnitude axis can hide differences; zooming the axis can make them look huge.

Scaled is not a default way to make every alert "more accurate." A small relative difference can still matter in a metric sensitive to proximity to a limit.

Self-constructed cache-hit ratio example:

```text
Peers:       99.7% hit → 0.3% miss
One member:  98.7% hit → 1.3% miss
```

The hit difference is just 1 percentage point, yet misses under these numbers rose more than fourfold. Understand the metric's purpose before deciding a small difference in magnitude is unimportant.

By design, do not treat scaled as an automatic normalization of CPU by vCPU count or request count by distributed load. If hosts have different capacities or workloads, choose an appropriate metric, normalization, or cohort upfront. The algorithm does not replace defining "comparable members."

When switching to scaled, record which scenarios see reduced noise and which may no longer stand out. Keep the same historical dataset to observe trade-offs rather than inspecting a single post-change snapshot.

## 9. Configure an Outlier Monitor for a Specific Cohort

The UI flow documented is **Monitors → New Monitor → Outlier**, choosing a grouped metric, window, algorithm, and suitable parameters. For the API, starting from a JSON export of a configured monitor is recommended; see [Outlier Monitor](https://docs.datadoghq.com/monitors/types/outlier/).

Reference lab query based on the outlier query format described in [Create a monitor](https://docs.datadoghq.com/api/latest/monitors/create-a-monitor/):

```text
avg(last_15m):outliers(avg:lab.worker.cpu_pct{env:lab,service:checkout,pool:api,region:lab-a} by {host}, 'dbscan', 3) > 0
```

Choices in the example:

| Component | Meaning to verify |
|---|---|
| Cohort filter | Checkout API workers in region `lab-a` |
| `by {host}` | Keeps each host as a comparison member |
| `last_15m` | Lab reference analysis window |
| `'dbscan'` | Algorithm selected in the expression |
| `3` | Lab tolerance, not CPU percentage |
| `> 0` outside function | Condition on the outlier expression, not CPU greater than 0 |

This is an unexecuted/unvalidated illustrative query. The metric, tags, and peer count must genuinely exist where tested. Do not copy it into production assuming tolerance 3 or a 15-minute window is a standard suited to every pool.

Do not swap the outlier function for a CPU threshold while keeping the title "Outlier." Nor copy MAD's `%` into DBSCAN's tolerance slot just because both are numeric parameters.

If deploying as code, keep the exported query/options or cross-check against the current schema, along with cohort context and test results. Do not invent fields like `algorithm` or `peer_group` in the payload as if every name in a design doc were an accepted API field.

## 10. Window, Aggregation, and Series Coverage All Affect Results

A window that is too short can be sensitive to transient spikes; a long window can delay reactions or blend multiple role/load phases. Choose based on the type of difference to detect and test against history, not just graph size.

Questions to keep in mind:

- Does the query use `average`, `sum`, or another aggregation per member?
- Does each series represent a host, a partition, or a region?
- Are cadence and timestamps compatible enough to compare within the same window?
- What unit/type does the metric use, and has collection changed?
- Do rollups or interpolation alter the shape compared to source samples?
- How many peers actually report within the window?

If one member reports very sparsely, interpolation or gaps can make it look different from steady peers. Filling missing values with 0 can manufacture an "unusually low member" due to data handling rather than workload.

Check missing-data behavior by monitor type/configuration and ingestion path. Seeing a flat line at 0 is not enough to tell whether a host has low CPU or lost measurements. Refer to related mechanisms at [Configure Monitors](https://docs.datadoghq.com/monitors/configuration/).

Do not treat the minimum three-member requirement as permanently satisfied just because three names sit in an inventory list. The active query set in the window can change during autoscale, deploy, or when a source stops reporting.

## 11. Banding: Steady Bands Are a Sign to Revisit the Comparison Group

A metric can naturally form multiple bands: shards holding more data, workers with more cores, or regions receiving more traffic. Datadog guides splitting bands by tag and monitoring each appropriate set in [Outlier Monitor — Troubleshooting](https://docs.datadoghq.com/monitors/types/outlier/#troubleshooting).

Self-constructed CPU example:

| Actual pool | Typical values | If mixed together |
|---|---|---|
| API workers | 20–30% | A low band |
| Batch workers | 65–75% | A steady high band |

Both pools may be healthy for their respective work. Results that merely reflect the smaller band differing from the larger band are unlikely to be actionable.

An intentional way to handle this:

1. Identify the attribute explaining the bands: role, capacity, shard, or load.
2. Check whether that attribute/tag is stable and queryable.
3. Select separate cohorts if the goal is finding members differing from peers within each band.
4. If the actual goal is load skew between bands, use a question and metric suited to that level.
5. Retest across deploy/scale periods to verify whether cohorts remain sensible.

Do not split cohorts so finely that each set only has one or two members and then expect outlier comparison to work as before. Another check mechanism may be needed when topology lacks enough comparable peers.

## 12. Limits When the Whole Group Fails or the Majority Changes Behavior

Outlier detection is a relative comparison. If every member increases in latency or CPU with a similar shape, they can keep looking alike even while the system has a serious problem.

Self-constructed example:

```text
Normal: all members around 30% CPU
One period: all members around 95% CPU

Outlier question:
  Is any member different from the rest?

Absolute level / impact question:
  Is the entire pool at an actionable level?
```

The two questions need different evidence. Use an additional mechanism suited for absolute levels or application impact if needed; do not make an outlier monitor carry a question it was not designed to answer.

With DBSCAN relying on the largest cluster per product description, majority does not mean "healthy." If a subset of members shifts behavior together and becomes the largest cluster, the remaining members may be seen as the differing side. Cross-check deploys, routing, and symptoms to know which side has the problem.

A flagged member can also be lower than peers: receiving less traffic due to broken routing, or stuck not processing work. Do not assume only high lines deserve investigation.

An outlier is not proof of root cause. Differing CPU may result from extra requests, retries, cache misses, or capacity changes. Connect metrics with logs/APM within authorized scope to test hypotheses.

## 13. Tune Using Labeled History Instead of a Single Graph Screenshot

Prepare history covering multiple patterns relevant to the goal: normal baseline, one genuinely skewed member, deploys/startups, valid banding, missing data, and whole-group shifts. For each segment, record how many members the cohort actually had and which attributes could explain differences.

Use the outlier monitor preview to look back over windows and parameter candidates. Documentation explains stepping backward in preview for tuning at [Outlier Monitor — Set alert conditions](https://docs.datadoghq.com/monitors/types/outlier/#set-alert-conditions).

A workflow a team can follow:

1. Keep query/filter/grouping and metric contract as the baseline.
2. Choose an initial algorithm and window with a clear rationale.
3. Read both flagged and unflagged members across the same historical set.
4. Compare against evidence outside the monitor for actionable differences.
5. Change only one purposeful group of parameters so results stay explainable.
6. Record true detections, excess alerts, misses, and latency by scenario.
7. Test another historical segment or fresh data after choosing a candidate.

A screenshot showing zero outliers after raising tolerance only proves the candidate did not flag in that screenshot/segment. It does not prove noise dropped while keeping critical detections.

Similarly, a flagged member is not automatically a "true positive." Scenario labels must rest on role, load, symptoms, and actions meaningful to the operations team.

If preview and runtime history differ, record the configuration under review, backfilled data, and member sets at each point in time. Do not assume a new candidate would have sent notifications in the past just because preview currently highlights a series.

## 14. Capacity, Load, and Denominators Must Be Part of Comparison Meaning

Two hosts with the same role can still differ in capacity or load. Pick a metric matching the question instead of expecting the algorithm to infer every infrastructure attribute.

| Quantity | Can mislead when | Additional question needed |
|---|---|---|
| CPU percent | Calculation across cores/capacity differs | Are unit/type and capacity equivalent? |
| Request count | Routing intentionally distributes load unevenly | Is high/low request count right for the role? |
| Error count | Members receive vastly different request volumes | What are the corresponding rate and impact? |
| Error ratio | Denominator is tiny or missing | Are there enough observations to interpret differences? |
| Queue depth | Shards have different capacity/processing schedules | Should comparison stay within the same shard class? |
| Latency summary | Request sets or aggregations differ | Are we comparing the same operation and aggregation? |

Self-constructed example: 1 error out of 10 requests is 10%, while 10 errors out of 10,000 requests is 0.1%. A high ratio at tiny traffic can differ markedly in impact and stability from a high-request member. Do not drop the denominator from investigation just because you already have a percentage number.

If normalizing, document the formula and resulting unit. Do not add a constant to the denominator or turn counts into rates just to reduce outliers without reviewing the new meaning.

Nor remove a member that just developed an issue from the cohort merely to make the remainder look uniform. If excluding due to a genuinely different role/capacity, document the attribute and policy; if removing after seeing results to make statistics look neat, the baseline loses validation value.

## 15. Read Results and Write Runbooks Preserving Peer-Group Context

When a group is flagged, recipients need to know who it was compared against, on which quantity, and in which window. "Abnormal host" is too broad to start an effective investigation.

Lab content template without recipients or send commands:

```text
Difference detected among peers in the checkout API pool in lab-a.

Flagged member:
  Record group/host from actual monitor context.

Cohort:
  env:lab, service:checkout, pool:api, region:lab-a

Metric/window:
  CPU percent per lab contract, recorded outlier configuration.

First steps:
  Compare request rate, role/capacity/version, and missing data of the member against peers.
  Verify application impact before concluding root cause.
```

For real runbooks, use tag variables matching the groups actually present in the query and validate message content by monitor type. Do not paste raw logs or private data into notifications just to add context if recipients do not need or lack permission for it.

The [Notifications](https://docs.datadoghq.com/monitors/notify/) documentation supports Test Notifications for Outlier; Run Test sends to configured people/services. That is a separate notification-delivery test and does not prove the algorithm correctly detected source data. This lesson does not send test notifications.

Regarding the status UI, current documentation lists Outlier among types not yet supported by the provisional status page. See [Status Graphs — Restrictions](https://docs.datadoghq.com/monitors/status/graphs/#restrictions-of-source-data-graph). Use the actual experience supported for this monitor type and its preview; do not assume every graph shown in a metric monitor guide is available here.

When an outlier stops being flagged, read it under the current configuration and cohort. The member may have become more like its peers, or peers may have shifted together; cross-check application signals if the goal is confirming service recovery.

## 16. Scenario Matrix to Verify Before Operational Use

| Lab scenario | What to verify, not a pre-promised algorithm outcome |
|---|---|
| One member stays high vs. peers | Is the member flagged in line with target and timing? |
| One member drops low vs. peers | Is downward skew visible (e.g., routing/stuck worker)? |
| Brief spike on one member | Do window/tolerance/% filter out acceptable noise? |
| All members rise together | Are relative limits understood and impact signals added? |
| Multiple naturally valid bands | Has the query split by the right attribute? |
| Phase-shifted with identical averages | Is timing an actual workload requirement? |
| One member lacks points/filled with 0 | Did the marker come from workload or data handling? |
| Peers added/removed by autoscale | How do cohort and actual member count change? |
| Majority changes version/behavior | Is the largest cluster still the baseline to compare against? |
| Small gap on large magnitude | Which of scaled vs. unscaled surfaces actionable gaps? |

For each case, record query, window, peer count, algorithm, tolerance, `%` if applicable, and scenario label. Do not save only screenshots of colored lines because later readers will lack context to interpret them.

Practice log:

```text
Candidate version:
Cohort filter / group key:
Metric contract and source:
Historical range, time zone:
Actual number of visible members:
Algorithm / tolerance / % if applicable:

Scenario and independent evidence:
Flagged / unflagged members:
Time difference started and time detected:
Status when member or peers changed:
Missing data, deploys, or related interventions:
Expected vs. actual observed outcome:
Unverified parts:
```

These fields support monitor testing carried out by learners in the lab. They do not record that an expert Content QA pass of the lesson has been run.

## 17. Investigation Scenario: One Worker's CPU Differs from the Group

Suppose an outlier candidate flags `worker-e` in the lab API cohort. The following data is a self-constructed scenario to practice reasoning.

**Step 1 — Confirm the peer set.** Verify the query still keeps the pool/region filters and how many hosts have data meeting conditions. Check whether `worker-e` has the same capacity/role and is running the same job version to compare.

**Step 2 — Confirm the data.** Compare cadence and timestamps, checking for missing intervals or fill behavior. If `worker-e` only has a few points in the entire window, note the limitation rather than concluding it ran under sustained high load.

**Step 3 — Compare workload.** If `worker-e`'s request rate is also higher, inspect load distribution. If traffic is comparable yet CPU is high, review logs/APM/profiling or authorized signals to form further hypotheses.

**Step 4 — Check impact.** Have latency, errors, or backlog changed? A resource difference alone does not determine user impact or triage priority.

**Step 5 — Check the baseline.** Are the remaining peers experiencing a different condition together? Did a deployment change most hosts' behavior while `worker-e` is the member that has not changed yet?

**Step 6 — Record conclusions at the right level.** You can conclude "`worker-e` differs from the cohort on CPU in this window, requiring load-distribution investigation" before having evidence to say "`worker-e` is broken." Keep observations and hypotheses separate.

If the difference is validly long-term because `worker-e` changed roles, update the cohort model using a stable attribute. If the difference is a problem, keep the signal and fix the system per assigned process rather than raising tolerance merely to silence the alert.

## 18. Lab Exercise: Choosing Cohort and Algorithm

**Step 1 — Write the question.** Choose hosts, AZs, partitions, or suitable targets as members. Record what kind of difference requires team action and what kind is valid.

**Step 2 — Verify input data.** Pick a metric with clear unit/type, necessary tags, and at least three genuinely comparable members per product prerequisites. If there are not enough peers, note the limitation and explore other suitable monitoring approaches.

**Step 3 — Graph series before the algorithm.** Look for banding, phase shifts, missing data, deploys, and load/capacity differences. Select or refine the cohort with clear reasoning.

**Step 4 — Prepare a candidate.** Use supported UI/definitions for algorithm/window/parameters. The query in Section 9 is a reference template only; no real monitor was created when authoring this lesson.

**Step 5 — Inspect authorized preview/history.** Include both normal segments and target scenarios. Keep independent labels and record actual member counts to know whether the baseline shifted.

**Step 6 — Compare candidates in a controlled way.** Try varying tolerance or window, or compare algorithm families against the specific question. For MAD, understand `%` is the ratio of points in the series; for scaled, check whether relative differences get de-emphasized.

**Step 7 — Verify notifications if assigned.** Separate message/routing/delivery checks from algorithm testing. Do not click Run Test to real people or channels outside lab scope.

**Step 8 — Document what was done and what remains.** You can complete the design and expectation table without deploying. Do not write "correctly detected outliers" if you only computed median/MAD by hand or have an unexecuted query.

A sufficiently concrete output looks like: "Defined the API cohort in the same region and graphed authorized history; discovered a separate band from the batch role and excluded it from the API peer question. DBSCAN candidate is not yet deployed; still need to compare a different window across a deploy segment and test missing-data cases."

This exercise guides you toward an explainable monitor and does not require causing production errors or emitting telemetry just for demo data.

## 19. Outlier Monitor Handover Template

```text
Target difference to detect:
Owner and next action:

Metric/source, type, and unit:
Cohort filter:
Member/group key:
Why members are comparable:
Expected vs. actual reporting member count:
Capacity, load, and normalization if any:
Cadence, timestamps, rollup/interpolation:

Algorithm:
Window:
Tolerance and selection rationale:
% if using MAD/scaledMAD:
Baseline/candidate version and cross-checked query:

Historical cases and independent labels:
True detections / excess alerts / missed cases:
Latency and impact when peers change:
Banding / common-mode failure / missing-data limits:
Other mechanisms monitoring absolute levels or impact:

Cohort-scoped message/runbook:
Whether routing/delivery has been verified:
Deployment status:
Remaining limitations / configuration rollback method:
```

An Outlier monitor is valuable when differences across members carry operational meaning and the comparison group is designed properly. Keep the metric contract, cohort, and parameters aligned with one goal; validate against history with context and check the rest of the system before diagnosing a flagged member. A trustworthy result is an explainable difference that leads to appropriate action.
