# Reading Count, Total Time, or Max Right After a Step Changes

A Micrometer Timer typically provides at least three key statistics: **count** (number of recordings), **totalTime** (total duration), and **max** (maximum duration). When using a cumulative registry, count and totalTime usually increase over the process lifetime. With a step registry, these two values are collected per publishing step, while max is maintained over a separate statistical window. Therefore, right after a step changes, the three values do not necessarily reflect the exact same time range.

In the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module, understanding this distinction helps you read dashboards accurately and avoid mistakenly concluding that data was lost when count or totalTime drops to 0, or assuming max is always the highest latency of the exact step that just finished. This article explains how a step registry rotates data, how count and totalTime are calculated for an interval, the lifecycle of time-window max, and how to compare against a cumulative registry like Prometheus.

## 1. Step registries and cumulative registries report differently

Micrometer provides a unified meter API, yet each backend may expect different data semantics. Some systems receive cumulative values and compute rates on the query side; other systems receive data normalized by publishing interval.

### Cumulative registry

With a cumulative registry, count and totalTime usually increase continuously from when the meter is created in the process. For example, after 100 requests, the Timer has a count of 100; after 150 requests, the count is 150. When the process restarts, the new process's counters typically start over.

Prometheus is a common example: Prometheus scrapes cumulative values, and PromQL uses rate() or increase() to compute the rate or increment over a time range.

### Step registry

A step registry groups data within a publishing interval. During the current interval, the meter accumulates recordings. When the interval ends and the registry polls/rolls over, data from the just-completed interval moves to the previous state to be reported during the next interval. Data for the new interval continues to be recorded in the current state.

The reported step value corresponds to the amount measured in the completed interval. In terms of rate aggregation, Micrometer holds data for the current interval and, when polled, shifts that data to previous; the previous value is reported until the next rollover.

This means that in a step registry, count and totalTime usually describe the **just-completed interval**, not the total since the process started.

## 2. How is a step rotated?

Suppose a registry exports data every 10 seconds. You can picture two data regions:

- **current**: receives recordings during the active step.
- **previous**: holds data from the just-completed step for the registry to publish.

~~~text
Time            0s                 10s                20s
                |------------------|------------------|
Step            A                  B                  C

Recording       current = A        current = B        current = C
At rollover                        A -> previous       B -> previous
Published value                    data A              data B
~~~

When step A ends, the registry polls the step values and moves data A to previous. During step B, the backend receives A's data until B's data rolls over at the next boundary.

If step B has no events, when B finishes, B's values may be count = 0 and totalTime = 0. Then the reported data for interval B is 0, replacing A's data in the previous state.

Polling and publishing are coordinated by the registry. Exact timing at the boundary depends on the registry's scheduler and clock; do not assume a dashboard read at the exact millisecond of a step transition will always reflect the completed rollover.

## 3. Reading count and totalTime of the completed interval

A Timer records the duration of each operation. With a step registry, count is the number of recordings in the interval, and totalTime is the total duration of the recordings in that interval.

Suppose the step is 10 seconds long and during step A there are 20 requests, each taking 100 ms:

\[
\text{count} = 20
\]

\[
\text{totalTime} = 20 \times 100\text{ ms} = 2\text{ s}
\]

From these two values you can calculate average latency:

\[
\text{mean} = \frac{\text{totalTime}}{\text{count}}
= \frac{2\text{ s}}{20}
= 100\text{ ms}
\]

Average throughput in the step:

\[
\text{throughput} = \frac{\text{count}}{\text{step}}
= \frac{20}{10\text{ s}}
= 2\text{ requests/s}
\]

This example shows that count is the event count of the interval, totalTime is the total duration within the interval, and totalTime/count is the average latency. totalTime is not the latency of a single request.

| Statistic | Value in step A | Meaning |
|---|---:|---|
| count | 20 | 20 requests recorded |
| totalTime | 2 seconds | Total duration of the 20 requests |
| mean | 100 ms | Average time per request |
| throughput | 2 requests/second | Average request rate over the 10-second step |

With a step registry, Micrometer normalizes measurements by the publishing interval so the backend can sum intervals or represent rates according to the monitoring system's capabilities. The polled value corresponds to the per-second rate multiplied by the interval length, so the 10-second example above still yields count 20 and totalTime 2 seconds.

## 4. What happens right after a step changes?

Continuing the 10-second step example:

| Measurement interval | Requests | Reported count | Reported totalTime | Mean |
|---|---:|---:|---:|---:|
| Step A: 0–10s | 20 × 100 ms | 20 | 2 seconds | 100 ms |
| Step B: 10–20s | 12 × 200 ms | 12 | 2.4 seconds | 200 ms |
| Step C: 20–30s | None | 0 | 0 | Undefined |

After step A rolls over, the registry reports A's data during step B. After step B rolls over, B's data replaces A's data. After step C rolls over, count and totalTime are reported as 0 because step C had no requests.

Do not read count = 0 in an empty step as though the entire service has never processed a request. It only means the just-completed interval recorded no requests. If you want total requests over an hour, aggregate across intervals or use a cumulative system and query increase/rate appropriately.

Also do not compute mean when count is 0. At that point totalTime/count is meaningless; dashboards should display a gap or a no-samples state instead of interpreting it as 0 latency.

## 5. max has its own time window

Max on a basic Timer in Micrometer is a **time-window maximum**. It represents the largest duration within a statistical window, not necessarily the maximum value of the exact publishing step that just finished.

The max window is determined by:

\[
\text{window size} = \text{expiry} \times \text{bufferLength}
\]

With a step registry, the default expiry usually equals the step size unless configured otherwise. The default bufferLength is 3. For example, a 10-second step and bufferLength of 3 create a max window of roughly 30 seconds.

This allows max to retain a latency peak from a previous step across several subsequent steps. Only when there are no new samples across the entire window and old data has expired does max drop back to 0.

For example:

- Step A records a request taking 2.5 seconds; max becomes 2.5 seconds.
- Step B only has requests up to 300 ms; max may remain 2.5 seconds because the old sample is still within the window.
- Step C has no requests; max may still hold 2.5 seconds if the old sample has not fully expired.
- After the full window since the large sample elapses without a larger sample, max can return to 0.

Consequently, max does not always change at the same time as count and totalTime. This is intentional behavior to preserve visibility of a latency spike for a period after a resource incident occurs.

## 6. Reading the three statistics together

When a step has just changed, read count, totalTime, and max according to their respective meanings:

| Observation | Interpretation |
|---|---|
| count > 0, totalTime > 0, max > 0 | Interval had requests; max may span a window longer than the interval |
| count = 0, totalTime = 0, max > 0 | Just-completed interval had no requests, but the max window still holds an older sample |
| count > 0, totalTime > 0, max = 0 | Check configuration/export or how the backend handles max; with valid Timer data, there are usually positive duration samples |
| count = 0, totalTime = 0, max = 0 | Interval had no requests and the max window has no remaining samples |
| count increases by lifetime total instead of per step | Likely using a cumulative registry, or viewing a backend aggregation |

A practical example: a service receives a heavy burst in step A, including one slow 2.5-second request. Moving into step B, traffic drops and requests take only 100–300 ms. B's count and totalTime reflect B alone; max may still display 2.5 seconds so operators see the spike that just occurred.

If a dashboard plots all three lines on the same timeline without explaining semantics, viewers might assume B's max must be less than or equal to B's highest latency. In reality, max may be representing a multi-step window.

## 7. Comparing with the Prometheus cumulative registry

The Prometheus registry typically exports count and total time cumulatively. For example, after 20 requests, count is 20; after 12 more requests, count is 32. totalTime also continues increasing with total duration.

PromQL can be used to compute request rate:

~~~promql
sum(rate(checkout_request_seconds_count[5m]))
~~~

Computing average latency over a five-minute window:

~~~promql
sum(rate(checkout_request_seconds_sum[5m]))
/
sum(rate(checkout_request_seconds_count[5m]))
~~~

rate() handles counter resets caused by process restarts. This calculation happens on the backend side, unlike a step registry which normalizes measurements by publishing interval on the application side.

For max, Prometheus can still receive a max series from a Timer, which is Micrometer's windowed max. If you use max_over_time() in PromQL, that is instead taking the maximum across historical points scraped by Prometheus. These two windows are different:

- Micrometer time-window max: window of duration samples inside the application.
- PromQL max_over_time: window of data points already stored by Prometheus.

Do not use max_over_time() as though it completely replaces Micrometer's expiry and bufferLength configuration.

## 8. Reading values directly from Timer

In code, Timer provides methods to read count, totalTime, and max:

~~~java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Timer;

public void inspect(Timer timer) {
    long count = timer.count();
    double totalSeconds = timer.totalTime(TimeUnit.SECONDS);
    double maxSeconds = timer.max(TimeUnit.SECONDS);

    double meanSeconds = count == 0
            ? Double.NaN
            : totalSeconds / count;
}
~~~

The meaning of these values depends on the Timer type and registry:

- With a cumulative Timer, count and totalTime are cumulative.
- With a step Timer, count and totalTime represent the completed step according to the registry's rollover mechanism.
- max is a time-window max, affected by expiry and bufferLength.

Do not use these read methods to build business logic that depends on step boundaries. A step registry primarily governs how metrics are exported; scheduler polling and publishing times may not align strictly with when another thread reads the Timer.

If you need exact business event counts or long-term historical aggregation, use business data or backend metrics with appropriate queries instead of treating the current step value as a cumulative total.

## 9. Reasons numbers appear mismatched

| Symptom | Possible cause | How to check |
|---|---|---|
| count drops to a small number after each step | Step registry reports data for the completed interval | Confirm whether the registry has step semantics and check publishing interval |
| totalTime drops or resets to 0 | The new interval has few or no requests | Compare count for the same interval |
| max stays high after count changed | max still holds a sample inside its time window | Compute expiry × bufferLength and check when the large sample was recorded |
| max drops to 0 after a quiet period | The entire max window has run out of samples | Check expiry, bufferLength, and the last recorded observation |
| Dashboard shows data delayed by one beat | Rollover/poll and publish run on a schedule | Correlate step boundary, poll, and backend ingestion time |
| Prometheus values increase continuously | Prometheus registry exports cumulative series | Use rate() or increase() to view changes over an interval |
| count and totalTime seem to belong to a different period than max | The two statistic groups have different window semantics | Check registry type and distribution statistic configuration |

A crucial step is identifying the exact registry in use. Never infer semantics solely from meter names or dashboards. Inspect the registry type, step size, expiry, bufferLength, and the series types received by the backend.

## 10. Testing behavior at step boundaries

To test a step registry, use a mock clock or the registry's testing mechanisms to control time. Do not use long Thread.sleep() calls in unit tests because tests become slow and flaky depending on the host's scheduler.

An integration test should verify the following:

1. Record several requests in step A.
2. Poll/rollover past the step boundary.
3. Confirm that count and totalTime of step A move into the reported state.
4. Record requests in step B and confirm they do not mix into the completed step A data.
5. Leave a step with no requests and confirm count/totalTime for the empty step are 0 after its rollover.
6. Record a large latency followed by small latencies in the next step; confirm max can still retain the prior peak.
7. Advance the clock past the full expiry × bufferLength without recording further samples; confirm max expires as configured.
8. Verify data actually sent by the exporter, not just reading meters in memory.

Exact testing APIs depend on the StepMeterRegistry type and Micrometer version. With vendor registries, you may need a fake publisher or inspect requests sent to a test endpoint. Do not use SimpleMeterRegistry to draw conclusions about step rollover because SimpleMeterRegistry does not have publishing steps like StepMeterRegistry.

## 11. Workflow for reading a dashboard right after a step changes

When you see count, totalTime, or max change at a step boundary, follow this order:

1. Identify whether the backend uses a step registry or a cumulative registry.
2. Identify the step length and when the registry polls/rolls over.
3. Read count and totalTime as data of the completed interval if the registry uses step semantics.
4. Calculate mean as totalTime/count only when count is greater than 0.
5. Read max as the maximum over the expiry × bufferLength window, rather than assuming it is the max of a single step.
6. Cross-check the timestamp when the backend received data to spot publish delays.
7. If using the Prometheus cumulative registry, use rate()/increase() rather than expecting count to reset by step.
8. Clearly label time units and windows on dashboard panels.

A well-designed dashboard should name and describe panels clearly: "request count per step," "total request time per step," "mean latency per step," and "time-window max latency." Naming panels this way helps operators understand which interval each curve represents.

## 12. Checklist for interpreting count, totalTime, and max

Before drawing conclusions from Timer data, verify:

- You know whether the registry is step-based or cumulative.
- You know the step size and the registry's poll/rollover behavior.
- Count and totalTime are interpreted per interval or per process lifetime as appropriate.
- Mean is computed only when count is greater than 0.
- Max is understood as a time-window max, not automatically the max of the just-ended step.
- Actual expiry and bufferLength are known.
- Micrometer windows are distinguished from backend query ranges and retention.
- Publish time has been correlated with the time dashboards receive samples.
- Step boundaries have been tested using an appropriate clock or registry test.

Right after a step changes, a step registry's count and totalTime shift to represent the completed interval, while max may continue reflecting a window spanning multiple steps. A cumulative registry like Prometheus instead keeps count and totalTime cumulative so the backend can calculate rate or increase. Mastering these three semantics ensures accurate latency and throughput readings, especially when dashboard metrics change right after a publishing interval boundary.

## References

- [Micrometer - Rate Aggregation](https://docs.micrometer.io/micrometer/reference/concepts/rate-aggregation.html)
- [Micrometer - Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer - StepMeterRegistry source](https://github.com/micrometer-metrics/micrometer/blob/main/micrometer-core/src/main/java/io/micrometer/core/instrument/step/StepMeterRegistry.java)
