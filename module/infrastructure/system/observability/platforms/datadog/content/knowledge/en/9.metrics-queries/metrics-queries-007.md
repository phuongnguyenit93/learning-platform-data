# Handling Interpolation, Fill, default_zero, and Sparse Data

A graph with a solid line does not guarantee the application emitted metrics steadily. A gap also does not automatically mean the value is 0. When querying sparse data, you must determine whether gaps come from emission design, late-arriving data, or an interrupted collection pipeline before choosing how to fill values.

This lesson explains interpolation, `fill` methods, `default_zero`, and their impact on aggregations, formulas, and monitors. Examples use hypothetical lab metrics; verify against your system's actual metric types, submission frequencies, and data contracts.

## 1. Distinguishing Zero Values, Missing Data, and Non-Existent Sources

| Situation | What can be concluded | What cannot yet be concluded |
|---|---|---|
| Source sends gauge equal to 0 | At measurement time, reported value is 0 | Every moment between samples is also 0 |
| No point in a bucket | Query has no matching sample in that bucket | The quantity is definitely 0 |
| Metric emits only on events | Silence may be a design property | Collection pipeline is still healthy without extra signals |
| No group matches the filter | No matching series found in query context | That group exists and currently has value 0 |
| Data arrives late | Value may not have arrived at evaluation time | System was inactive during that period |

For example, having no `checkout.errors` metric might be because no errors occurred. Yet having no `queue.depth` could also be because the worker stopped, the Agent failed to send, or the service tag changed.

Filling zero is an interpretive decision. It must rest on the metric's contract: does silence genuinely represent zero activity, or simply unknown state?

## 2. How Does Sparse Data Arise?

A sparse series has fewer points than the number of buckets the query uses. Common causes include:

- Application only emits metrics when events occur.
- Scheduled jobs, such as once per hour.
- Source emits with a period longer than the bucket or evaluation window.
- Source data arrives late or is backfilled.
- Collector failure, application stop, or network interruption.
- Tag change creating a new series while the old series stops emitting.
- Query filter retaining only certain points or sources in the viewed period.

Distinguish data that is **sparse by design** from data that is **abnormally missing**. A nightly batch job does not need to emit points every second to prove it ran on schedule. A heartbeat designed to emit every minute that drops for several consecutive minutes needs investigation.

When investigating, record expected frequency, source timestamp, arrival timestamp if available, and configuration changes. Choosing an absolute window lets you compare the exact same data range after backfill completes.

## 3. Interpolation Is Used to Align Series

Sources often emit at different timestamps. To sum or average multiple sources on the same timeline, the system must handle one source having a value at a timestamp where another does not.

Interpolation generates values for calculation from existing samples according to a rule. It does not prove the application measured or sent the generated value. Datadog describes interpolation primarily as a mechanism for aligning sources for aggregation. [Interpolation and the Fill Modifier](https://docs.datadoghq.com/metrics/guide/interpolation-the-fill-modifier-explained/).

Suppose two workers both measure pending items, but emit at staggered timestamps:

```text
Timestamp       10:00   10:01   10:02
worker-a          10      —      30
worker-b          —      20      —
```

The `—` mark means no sample in the table, not the number 0.

If you need a summed result at 10:01, you must decide how to handle worker-a. Keeping data missing, taking the previous sample, linearly interpolating, or filling 0 yields different interpretations.

No single method fits every quantity. What works for slowly changing temperature may not fit an instantaneous error event.

## 4. Reading Fill Syntax

Common syntax:

```text
<metric_query>.fill(<method>,<limit_seconds>)
```

Example turning off interpolation when viewing per worker:

```text
avg:learning.worker.queue.depth{env:lab} by {worker}.fill(null)
```

Example holding the last value within an allowed interval:

```text
avg:learning.worker.queue.depth{env:lab} by {worker}.fill(last,120)
```

Main methods:

| Method | Rule | Assumption you are making |
|---|---|---|
| `linear` | Linear interpolation between points over time | Intermediate levels can be approximated by a straight line |
| `last` | Use the most recent prior value within limit | Prior state remains valid for the allowed interval |
| `zero` | Use 0 for missing intervals within limit | Missing intervals can be interpreted as 0 |
| `null` | Disable interpolation | Preserve missingness so gaps remain visible |

The limit parameter is in seconds, not point count. Current function docs state a default of 300 seconds and a maximum limit of 600 seconds. Examples in this lesson use small, explicit limits for easy verification. [Interpolation functions](https://docs.datadoghq.com/dashboards/functions/interpolation/).

Choose limit from the maximum age a sample remains trustworthy. Do not increase limit just so every line looks solid or every division produces a result.

## 5. Comparing Four Methods on the Same Data

Suppose a gauge has sample 10 at minute 0 and sample 30 at minute 2. The minute 1 bucket has no sample. Buckets are aligned and the gap is within limit.

| Timestamp | Source sample | Linear | Last | Zero | Null |
|---|---:|---:|---:|---:|---|
| Minute 0 | 10 | 10 | 10 | 10 | 10 |
| Minute 1 | — | 20 | 10 | 0 | — |
| Minute 2 | 30 | 30 | 30 | 30 | 30 |

The table illustrates operations under ideal conditions. Behavior at window start, window end, or long gaps also depends on neighboring points, limit, and actual rollup.

Queries to compare:

```text
avg:learning.worker.queue.depth{env:lab,worker:worker-a}.fill(linear,180)
```

```text
avg:learning.worker.queue.depth{env:lab,worker:worker-a}.fill(last,180)
```

```text
avg:learning.worker.queue.depth{env:lab,worker:worker-a}.fill(zero,180)
```

```text
avg:learning.worker.queue.depth{env:lab,worker:worker-a}.fill(null)
```

For queue state, filling last can make viewers continue seeing backlog even after a worker died. Filling zero can make viewers think the queue drained completely. Keeping null surfaces the unknown. The final choice must rest on how the queue and metric source operate.

## 6. A Straight Line on a Graph Is Not Proof of Samples

A line graph can connect two distant points with a straight segment. The connecting segment is a drawing choice, not confirmation of real points at every timestamp along it.

Even when adding `fill(null)`, a line that looks continuous can still be a display artifact. To know how often points were actually reported, switch to Bars or a visualization showing per-bucket timestamps, and inspect tooltips and source data. Datadog recommends Bars to make sparse data easier to spot. [Monitoring Sparse Metrics](https://docs.datadoghq.com/monitors/guide/monitoring-sparse-metrics/).

Distinguish three layers:

| Layer | Question |
|---|---|
| Source samples | What did the application or collector actually emit, and when? |
| Query results | Which buckets did rollup, interpolation, and formulas produce? |
| Visualization | How does the widget connect lines, draw bars, or reduce to a number? |

Changing plot style does not fix source data. Adding a query function also does not make the collector re-send lost samples.

## 7. default_zero Differs from fill(zero)

Example:

```text
default_zero(avg:learning.batch.failure.signal{env:lab})
```

`default_zero()` adds a default value for gaps in the result. If interpolation is still enabled, interpolated values may appear before zero fills in. The function is applied after time and space aggregation, whereas fill adjusts how series are aligned for querying.

Thus, `default_zero()` is not always equivalent to `.fill(zero,120)`:

| Comparison point | fill(zero,limit) | default_zero |
|---|---|---|
| Primary purpose | Bounded interpolation rule | Default value for gaps in the result |
| Relation to sources | Can affect alignment before merging sources | Acts after time/space aggregation |
| Effect of existing interpolation | Already chose zero fill | Enabled interpolation may still be used |
| What to check | Is the gap within limit | Which gaps exist in result and is zero meaningful |

A useful test when you want to remove interpolation to inspect zero's effect:

```text
default_zero(avg:learning.batch.failure.signal{env:lab}.fill(null))
```

This is a deliberate test query. Do not copy it onto every metric just because it makes graphs look tidier.

`default_zero()` is not an inventory mechanism for every resource that ought to exist. If you need to track workers that have never reported data or groups completely unknown to the query, you need an expected-list source or suitable monitoring signal. Test a scope with no matching sources before promising that every group will be synthesized with 0.

## 8. Why Does Position Before or After Aggregation Matter?

Suppose there are two workers, both normally sending a gauge. In one bucket, worker-a reports 100 and worker-b does not report. The worker-b series existed before and after the gap; this is a short gap potentially within limit.

| Source | Value at current bucket |
|---|---:|
| worker-a | 100 |
| worker-b | — |

If interpolation is turned off and present values are averaged, the result in that bucket is 100. Adding zero **after** already getting an average result of 100 does not make this bucket empty:

```text
default_zero(avg:learning.worker.queue.depth{env:lab}.fill(null))
```

If zero is used to align worker-b before averaging, the idealized calculation is:

```text
(100 + 0) / 2 = 50
```

A test query for filling before merging:

```text
avg:learning.worker.queue.depth{env:lab}.fill(zero,120)
```

The result depends on series recognition conditions and gaps within limit; the table states the mathematical meaning to verify. It shows that "fill zero" is not enough to describe a query: you must know which series receive zero and at which step.

If worker average is used as an autoscaling signal, 100 versus 50 can lead to different decisions. You must decide whether "worker-b not reporting" should count as an active worker with a queue of 0.

## 9. Adding Zero Changes Statistics

Suppose a window has five buckets and only two values:

```text
10, —, —, —, 30
```

Considering only present values, the average is:

```text
(10 + 30) / 2 = 20
```

If you decide the three empty buckets all equal 0:

```text
(10 + 0 + 0 + 0 + 30) / 5 = 8
```

Min also changes from 10 to 0. The sum of finite values in the example remains 40, yet that does not guarantee all downstream formulas retain the same meaning.

For an "emit 1 when event occurs" signal, holding 1 via interpolation across extra buckets and then summing can make the displayed number look like more events than actually occurred. A pulse-like GAUGE does not turn into a counter by summing buckets.

If the true goal is counting events, pick the appropriate metric type and submission method at the source. Sparse data is not a reason to bypass the COUNT/RATE/GAUGE contract.

## 10. Metric Type Affects Gap Handling

A gauge typically describes state. COUNT and RATE usually relate to event counts in an interval or rates. Their gap handling should not be chosen by the same habit.

For COUNT/RATE queried with `as_count()` or `as_rate()`, alignment already follows the rules set by those modifiers; adding `default_zero()` does not alter that alignment the way it does for gauges. Do not add this function by default to every event query. Documentation also recommends avoiding it on error-rate monitors using `as_count()` queries.

A gauge metric whose name contains `error` does not necessarily carry the contract "not reporting means no errors". An error-state gauge can lose data because the collector failed to read state. To choose zero, you must know the exact circumstances under which the source will not emit.

When using COUNT/RATE in monitors, do not enable interpolation merely to make data look smooth. Check both the metric type and all modifiers present in the final expression. [Monitor Arithmetic and Sparse Metrics](https://docs.datadoghq.com/monitors/guide/monitor-arithmetic-and-sparse-metrics/).

## 11. Formulas with Sparse Data Need Both Sides Checked

Suppose two gauge series:

| Bucket | A | B |
|---|---:|---:|
| 1 | 8 | 2 |
| 2 | 8 | — |
| 3 | 8 | 0 |

For formula `A / B`:

- Bucket 1 has result 4.
- Bucket 2 is missing the denominator.
- Bucket 3 has division by 0.

Filling a missing denominator with 0 does not fix division. Filling another constant can make the formula output a number yet changes the meaning of the quantity. A gap after division may be more accurate behavior than a fabricated ratio.

An addition formula has a different meaning. If A and B are two independent signals whose contracts confirm "no emission means 0", using a default value on each side can help addition reflect intent. However, you must verify how groups match: same service, region, or agreed keys.

Do not simply wrap zero around the final result of a ratio to turn every calculation failure into 0%. A 0% result can be read as completely healthy while the denominator has stopped reporting.

For error rates based on event metrics, check total errors, total requests, minimum traffic, and monitor evaluation path separately. When there are no requests, "undefined rate" and "0% errors on real traffic" are two different states.

## 12. Late-Arriving Data Needs Wait Time, Not Zero

Suppose a cloud source emits a point timestamped 10:00 that reaches Datadog at 10:03. A monitor evaluating at 10:01 may not yet see the data you see when looking back at 10:05.

Adding zero during the first evaluation does not make data arrive earlier. It merely replaces an unarrived sample with an assumed value.

Evaluation delay pushes the evaluation window backward so data has time to arrive. Depending on the source, pick an appropriate delay and weigh the trade-off against detection speed. [Adjusting No Data alerts for metric monitors](https://docs.datadoghq.com/monitors/guide/adjusting-no-data-alerts-for-metric-monitors/).

Illustrative timing example:

```text
Evaluation time:                 10:10
5-minute window, 3-minute delay:
Evaluated data range:            10:02 → 10:07
```

This is window shifting, not data replay and not a guarantee that the source will arrive within three minutes. Measure actual ingestion latency before choosing a value.

For a source emitting every 10 minutes, a two-minute window may frequently contain no points even when the source is operating as designed. Choose window, evaluation schedule, and source cadence together.

## 13. Monitors Must Distinguish Application Health from Telemetry Health

A "backlog greater than 100" monitor can return to low values if you fill zero after a worker stops emitting. Yet a worker stopping emission does not mean the backlog was drained.

Separate two operational questions:

| Question | Appropriate signal |
|---|---|
| Is backlog too high? | Successfully read backlog gauge |
| Is the worker or collector still running? | Heartbeat, check status, or periodic telemetry signal |
| Did the batch complete on time? | Completion signal and expected schedule |
| Are errors zero because the system is healthy or because there is no traffic? | Errors alongside total requests and traffic |

`default_zero()` can help a monitor recover if zero is the normal state and does not trip the alert condition. Yet for a condition like "idle CPU less than 10", zero makes the alert worse instead of helping recovery.

Monitor Missing data configuration must also be read alongside the query. Current documentation notes that using `default_zero()` can constrain missing-data handling options depending on query type. Do not assume all options remain unchanged after adding the function; verify in the UI and effective behavior. [Configure Monitors](https://docs.datadoghq.com/monitors/configuration/).

Some sparse-data monitors need to evaluate without requiring every bucket in the window to be present. Disabling the full-window requirement avoids skipping evaluations, yet does not generate extra data and does not solve every case where a source stops reporting.

## 14. Investigation Workflow Before Adding Fill

1. **Choose a small scope.** Pick one worker or host, the right metric, and an absolute time range.
2. **Verify the source.** What is the expected cadence, does it explicitly emit 0, is there backfill?
3. **Inspect gaps.** Compare Bars, tooltips, and a query with interpolation disabled.
4. **Keep other factors constant.** Same time range, rollup, and filters when switching fill methods.
5. **Cross-check by group.** Inspect each source separately before looking only at sums or averages.
6. **Test limits.** Create a short gap and a gap longer than limit in the lab.
7. **Check derived numbers.** Inspect min, avg, divisions, and disappearing groups.
8. **Check monitor preview.** Compare Source Data with Evaluated Data and expected state.
9. **Document the decision.** Explain why gaps are kept null, held last, or filled zero.
10. **Monitor the collection pipeline.** Have a way to detect a silent collector independently of filled values.

The stopping point of investigation is understanding why each gap is handled that way, not turning every widget green.

## 15. Practice Exercise: Comparing Four Queries

Prepare a lab gauge with tag `env:lab` and two workers. Emit several samples, create an intentional pause on one worker, then resume emitting. Do not stop production Agents or workloads just to practice.

Compare these expressions on the same time range:

```text
avg:learning.worker.queue.depth{env:lab} by {worker}.fill(null)
```

```text
avg:learning.worker.queue.depth{env:lab} by {worker}.fill(last,120)
```

```text
avg:learning.worker.queue.depth{env:lab} by {worker}.fill(zero,120)
```

```text
default_zero(avg:learning.worker.queue.depth{env:lab} by {worker}.fill(null))
```

Then remove `by {worker}` to inspect the aggregated average. Explain why filling before or after merging can create a difference. Try adding a scope matching no worker to distinguish sparse series from unfound groups.

The report should record:

| Item | Content |
|---|---|
| Metric contract | State gauge or event signal, when 0 values are emitted |
| Timing | Source timestamp, arrival time if known, expected cadence |
| Created gap | Length, which worker stopped reporting, whether it resumed |
| Query | Scope, grouping, rollup, method, and limit |
| Result | Real points, interpolated values, default values |
| Operational meaning | Does it mask a silent source or alter threshold evaluation |

If testing a monitor in the lab, use preview only or a notification config suited to a test environment. Pick one case where zero causes recovery and one case where zero triggers the condition to understand the effect of the comparison operator.

## 16. Self-Check Questions

- Why does No Data not automatically mean a value of 0?
- What is the purpose of interpolation when sources emit at staggered timestamps?
- What assumption about sample age is `fill(last,120)` applying?
- Why may `fill(null)` not remove every connecting segment on a line graph?
- Why does `default_zero(avg:metric)` differ from averaging after filling 0 per source?
- For an error gauge that only emits on errors, what extra signal is needed to distinguish no errors from a dead collector?
- Why does filling zero in the denominator not solve a ratio formula?
- How does evaluation delay differ from interpolation?
- Why must full window and Missing data be checked when turning a query into a monitor?
- In a scheduled batch scenario, why can lengthening fill hide a missed schedule?

Reliable sparse-data handling must state clearly what was measured, what was inferred, and what remains unknown. Choose fill or default_zero only after determining what the missing interval means and how it impacts operational decisions.