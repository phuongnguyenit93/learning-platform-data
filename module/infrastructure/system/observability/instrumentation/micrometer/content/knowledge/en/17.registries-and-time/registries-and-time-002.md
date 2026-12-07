# Cumulative and Step-Based Counts Are Published Differently

## The same meter can be exported in two temporal ways

Micrometer provides a unified API for Java applications to create Counter, Timer, DistributionSummary, Gauge, and other meters. However, the API does not require every registry to publish measurements with the same time-accumulation semantics.

Two common models are:

- **Cumulative:** values accumulate from the time the meter becomes active within the lifetime of the registry or process. Counts and sums normally do not decrease between collections.
- **Step-based:** values are collected over a fixed time interval called a step. When the step completes, the registry publishes the measurements for that interval; the next step starts accumulating for the new interval.

This difference directly affects how you read Counter, Timer, and DistributionSummary metrics, how you calculate rates, how you compare across instances, and how you write dashboards or alerts. The same increment call in Java code can produce cumulative data in one registry and step-based data in another.

In the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module, applications need to instrument using meter types, export metrics to monitoring systems, and interpret operational measurements. Therefore, when changing a registry or backend, check the temporal semantics of the exported data, not just meter names and tags.

## The cumulative model

### Values continue increasing across collections

In the cumulative model, a Counter accumulates increments since the meter started. For example, the application receives 100 requests, then 40 more requests. Two scrapes may observe values of 100 and 140, respectively.

~~~java
Counter requests = Counter.builder("service.requests")
    .description("Total number of requests received")
    .register(registry);

requests.increment(100);
requests.increment(40);
~~~

If the registry exports the Counter with cumulative semantics, the published value is the current cumulative total. When there are no new requests, the value stays the same at the next scrape. It does not reset to 0 merely because the last scrape interval had no requests.

For a Timer, count and total time are also commonly published cumulatively in a cumulative registry. If 10 operations have completed with a total time of 2 seconds, count is 10 and total time is 2 seconds. After 5 more operations totaling 1 second, count becomes 15 and total time becomes 3 seconds.

### Backend calculates rate from differences between samples

With a cumulative counter, the backend can compute the rate based on the increase over a query window. In Prometheus, a common example is:

~~~promql
rate(service_requests_total[5m])
~~~

The rate function computes the per-second average rate from cumulative counter samples over a 5-minute window and handles counter resets according to Prometheus rules.

The actual series name depends on the NamingConvention and registry. The example above illustrates querying a cumulative counter; check the metric name actually published by the exporter.

If the counter value is 100 at the previous scrape and 160 at the next scrape 10 seconds later, the increase is 60. The average rate over that interval is approximately 6 requests per second. The backend needs samples over time to perform this calculation.

### When there are no new observations

If there are no new requests, a cumulative counter keeps the same value. The rate over a window can approach 0 once there is no further increase, while the counter total still retains the accumulated number.

This helps distinguish two questions:

- How many total requests have occurred since the process started?
- Over the last few minutes, what is the request rate?

The cumulative count answers the first question; rate over the cumulative series helps answer the second.

## The step-based model

### Values are grouped by fixed intervals

In a step-based registry, measurements are accumulated within a defined time interval. When the step ends, the registry publishes the measurements of the completed interval and begins collecting for the next step.

For example, with a 10-second step:

| Time interval | Requests received | Count published for step |
|---|---:|---:|
| 10:00:00–10:00:10 | 120 | 120 |
| 10:00:10–10:00:20 | 75 | 75 |
| 10:00:20–10:00:30 | 0 | 0 |
| 10:00:30–10:00:40 | 90 | 90 |

The value 75 is the number of requests in the second step, not the total requests since the application started. If a dashboard sums the step values, it can compute the total over a query range; if you want a per-second rate, interpret the count according to the step length or the backend's query rules.

Push registries often use the step model to batch measurements and send them periodically. Micrometer provides registries based on the StepMeterRegistry mechanism; the specific registry type and its configuration determine the publishing cadence and how each meter is mapped.

### Step is not the dashboard query window

Step is the accumulation interval on the registry side before publishing data. The query window in the backend is the time range that a query uses to aggregate received points. The two concepts are related but not identical.

For example, a registry has a 10-second step while a dashboard queries over 5 minutes. The dashboard can aggregate multiple step points within 5 minutes. Conversely, if the registry has a 1-minute step, a dashboard querying 10 seconds cannot recover 10-second resolution from data published only once per minute.

Increasing the dashboard refresh rate does not make step data more granular. Input resolution is limited by when and how the registry publishes measurements.

### What happens when a step has no observations?

For step statistics such as count and total amount, a step with no new recordings is typically published with a value of 0 for that interval. This differs from a cumulative counter: cumulative retains the old total, whereas step represents the amount generated in the current interval.

For example, if one step has 75 requests and the next step has none, a step registry may publish 75 and then 0. A cumulative registry may publish 75 and continue keeping 75.

Do not interpret a step value of 0 as the historical total being erased. It simply indicates that no values were recorded during that step interval. The backend may still retain earlier step points according to its retention policy.

## Comparing cumulative and step-based

| Aspect | Cumulative | Step-based |
|---|---|---|
| Counter value | Cumulative total over meter lifetime | Increment within the completed step |
| Timer count | Total cumulative observations | Observations within the step |
| Timer total time | Total cumulative time | Total time within the step |
| No new observations | Cumulative value stays unchanged | Count/sum of the new step is usually 0 |
| Rate calculation | Backend computes from differences between cumulative samples | Based on per-step delta or backend rate mechanism |
| Resolution | Depends on scrape/collection interval | Limited by step and publishing cadence |
| Process restart | Cumulative counter restarts with the new lifecycle | The currently accumulating step may be unpublished and lost on abrupt stop |
| Total over a query range | Use increase or total delta | Sum step deltas belonging to that range |
| Timer analysis | Cumulative count/sum; histogram per registry | Per-step count/sum; distribution statistics may have separate windows |

This table describes the common semantics of the two models. A specific registry may have its own rules for max, percentiles, histograms, gauges, or function meters. Do not infer that every statistic of every meter follows the same rule simply because the registry has a step.

## How to interpret Counters in each model

### Cumulative Counter

A cumulative counter is typically exported as a non-decreasing value. The backend computes the rate from the increase between scrapes. When the process restarts, the counter may start from 0 again; the query system needs to detect resets instead of treating a drop as a negative request amount.

With Prometheus, rate or increase is commonly used:

~~~promql
rate(service_requests_total[5m])
increase(service_requests_total[1h])
~~~

rate returns the average per-second rate over the window; increase estimates the total increase over the window. Use the exact metric name actually published by the exporter.

### Step-based Counter

A step-based counter represents the increment in the just-completed step. If a 10-second step publishes 500 requests, that is 500 requests in the step, not the total since the process started.

To interpret as a rate, divide the delta by the step duration if the backend does not normalize it automatically:

~~~text
requests per second = step request count / step duration in seconds
                    = 500 / 10
                    = 50 requests/second
~~~

If the backend or registry already normalizes the step count into a rate, do not divide again. Read the exporter documentation and check the unit of the exported series.

Do not mechanically apply a rate function designed for cumulative counters to a step-delta series. If each point is already the count for an interval, running rate on those points can calculate the rate of change of the delta rather than the request rate. Before writing a query, verify whether the data is cumulative or delta.

## How to interpret Timers in each model

### Cumulative Timer

With a cumulative registry, a Timer's count and total time normally increase with the total completed operations and their total duration.

You can calculate the mean duration within the same scope:

~~~text
mean duration = cumulative total time / cumulative count
~~~

If count is 1,000 and total time is 50 seconds, the mean is 50 milliseconds. To calculate the mean over the last 5 minutes, take the increase in total time and count within the same window; do not divide a lifetime total by a short-window count.

With Prometheus, a Timer is usually mapped into count and sum series; exact names and units depend on the registry. You can compute completion rate from the cumulative count and mean over a window from the rate of sum divided by the rate of count, provided both series share the same scope and units.

### Step-based Timer

With a step registry, count and total time typically reflect operations completed during the past step. The step mean is computed from the step's total time divided by the count of the same step.

For example, in a 30-second step there are 60 operations with a total time of 12 seconds:

~~~text
mean duration = 12 seconds / 60 = 0.2 seconds
~~~

If the next step has no operations, count and total time for the new step are usually 0. Do not divide by 0 or interpret the mean as 0 milliseconds; that is an interval with no observations. Dashboards should handle the count = 0 case as missing samples for mean calculation.

## Histograms, percentiles, and max do not always follow the same step

Count and total time are straightforward to understand in cumulative or step terms, but distribution statistics must be examined separately.

Micrometer can configure client-side percentiles, histogram buckets, and SLOs for Timer or DistributionSummary. These statistics can have expiry, buffer length, or semantics determined by the registry/backend. For example, max in Micrometer can be maintained over a time window; it is not necessarily the lifetime max or the max of the exact step that just finished.

Therefore:

- Do not assume max resets at the exact same time as the step count.
- Do not assume client-side percentiles share the same window as the step.
- Do not assume histogram buckets are cumulative or delta without checking the exporter format.
- Keep bucket configurations, units, and tags consistent across instances when aggregation is needed.
- Check how the backend actually receives and queries histograms.

A dashboard might show step-based counts, windowed max, and backend-computed percentiles over a query window. These measurements are not wrong just because their scopes differ, but they must be labeled and interpreted accurately.

## Gauge is not a step Counter

A Gauge represents the current value at the moment the registry reads it. A Gauge is neither a cumulative number nor the delta of a step.

For example, the number of tasks waiting in a queue is current state. The registry might read 20 at one scrape and 5 at the next. A decreasing value is completely valid for a Gauge.

Do not sum Gauge values across multiple steps to calculate total events. If you need the total number of enqueues, use a Counter. If you need the number currently waiting, use a Gauge.

Some registries may sample Gauges on their publishing schedule. The read frequency and timing still depend on the registry; a Gauge does not automatically store a history of intermediate values between two collections.

## Restarts, data loss, and publishing gaps

### Cumulative on process restart

Cumulative counters normally restart with a new process or registry lifecycle. The backend needs to detect counter resets. In systems with instance labels, series for old and new instances may be separate; if instance identity is reused, check how the backend handles resets.

Cumulative Timers also have count and total time that restart with the registry lifecycle. When querying across a restart, use calculations that support resets and do not treat a drop as negative data.

### Step when a process stops mid-interval

With a step registry, measurements for the current step may remain unpublished until the step finishes or the next publish runs. If the process stops abruptly before publishing, the accumulating data may not be sent to the backend.

Some registries have a flush mechanism on shutdown or retry on send failure; behavior depends on the implementation and configuration. Do not assume every step registry guarantees exactly-once delivery or automatically recovers unpublished data.

When high reliability is required, check the exporter's shutdown lifecycle, flush, retry, and buffering mechanisms. Metrics generally serve operational observability; if an event must be stored durably for business reconciliation, use a message log or appropriate data store.

## Choosing step length

Step length is an operational decision. A short step lets data reflect changes faster and reduces latency from when an event occurs until it is published. However, a short step can also generate more sends, increase network overhead and ingestion cost, and cause low-traffic intervals to produce many zero points.

A long step reduces publish frequency and can make metrics smoother, but delays detection of spikes or incidents. Short fluctuations may be merged into a single large aggregate point.

When choosing a step, consider:

1. Desired alert response time.
2. Scrape or push frequency supported by the backend.
3. Application traffic volume and volatility.
4. Data transmission cost and ingestion limits.
5. Ability to aggregate across multiple instances.
6. Backend query windows and retention.

Instances in the same group should use compatible step configurations. If each instance publishes different intervals, summing deltas by timestamp can misalign windows and make aggregated charts hard to interpret.

## Aggregating across multiple instances

With cumulative metrics, a common approach is to compute rate or increase per series and then aggregate by group. For example, calculating rate per instance and then summing by service avoids directly adding counter values that have different lifetimes.

With step metrics, each series is already an interval delta. You can sum deltas belonging to the same time interval if the instances use compatible step durations and time boundaries, use the same units, and count each event exactly once.

Do not average cumulative counter values across multiple instances to get total requests. Also do not add a normalized rate to a raw delta. Before aggregating, bring the series to the same meaning: same unit, same time scope, and same cumulative/delta type.

## Configuring and verifying in Spring Boot

In Spring Boot, exporter registries are usually auto-configured from dependencies and properties. Some exporters have their own step configuration property; property names and default values depend on the registry, Spring Boot version, and Micrometer version.

There is no single step property that applies to every backend. Check the configuration of the specific exporter in use and verify the actual registry created in the application context.

A verification workflow should include:

- Identifying the registry type injected into MeterRegistry.
- Determining whether the registry uses pull or push.
- Checking the step configuration if the registry supports steps.
- Recording predictable values across two or three intervals.
- Observing the values published at each point in time.
- Verifying count, sum, rate, and units against expected semantics.
- Checking the case of a step with no observations.
- Checking behavior on application shutdown or restart.

If the application uses CompositeMeterRegistry to export the same meters to multiple backends, each component registry can have different publishing semantics. The same meter may appear cumulative in one backend and step/delta in another. Do not share the exact same query for both simply because the meter name in code is identical.

## Testing temporal semantics

SimpleMeterRegistry is useful for verifying basic instrumentation, but it does not represent all semantics of a step registry. A test confirming that a Counter increments from 0 to 5 in SimpleMeterRegistry does not prove which interval a step exporter will publish 5 in.

For a specific step registry, test using a controllable clock or fixtures provided by the registry:

1. Create the registry with a defined step.
2. Record several observations in the first step.
3. Check values before and after rollover according to the registry's semantics.
4. Record no observations in the next step and verify the published value.
5. Record observations in the new step and verify data is not mistakenly added to the previous step.
6. Verify publish timing, flush, and shutdown.
7. Verify the exporter payload and how the backend interprets cumulative or delta data.

Do not use long Thread.sleep calls in unit tests to wait for a step when a clock can be controlled. Real-time tests are slow and prone to flakiness from scheduler delays or machine load.

For cumulative registries, verify that count/sum continue increasing across multiple collections and stay unchanged when there are no new observations. For step registries, verify each interval separately. The test suite should reflect the actual registry to be deployed.

## Common mistakes

**Treating a step number as a lifetime total.** A step count reflects only the just-completed interval. For a historical total, sum the deltas or use an appropriate cumulative source.

**Applying rate to delta data as if it were a cumulative counter.** This can produce the rate of change of the delta instead of the event rate. Verify temporality before writing queries.

**Treating a step count of 0 as a counter reset.** It may simply be an interval without observations. Do not confuse an empty delta with a reset in a cumulative series.

**Assuming all Timer statistics are step-based.** Max, percentiles, and histograms may have their own windows or rules. Check each exported series.

**Using SimpleMeterRegistry to infer exporter semantics.** An in-memory registry does not fully simulate step, push, rollover, and retry behavior. Test the specific registry.

**Configuring different step lengths across instances.** Deltas can be misaligned across intervals and cause inaccuracies during aggregation. Standardize step durations and publishing boundaries.

**Ignoring unpublished data on shutdown.** An open step may remain unsent if the process stops abruptly. Check flush behavior and exporter lifecycle.

**Using the same dashboard for cumulative and step.** A rate query may be right for cumulative but wrong for delta. Dashboards must reflect the actual semantics of the backend.

**Summing Gauges over time.** A Gauge is state at read time, not the event count of each step. Use a Counter for events.

## Checklist when switching registries or backends

Before deploying or changing a registry, verify:

1. Does the current registry export cumulative or step/delta for each meter type?
2. Does the new registry have the same semantics?
3. Are Counter and Timer count/sum published per lifetime or per interval?
4. When there are no observations, is the value retained or published as 0?
5. Do rate and increase in dashboards match the data type?
6. Do histograms, max, and percentiles have separate windows?
7. Are step durations and publishing boundaries identical across instances?
8. Does the backend automatically normalize deltas into rates?
9. How is open-step data flushed on shutdown?
10. Have queries, dashboards, and alerts been adjusted for the new semantics?
11. Do tests run against the actual exporter registry?
12. Do series share the same units, tags, and time scope before aggregation?

## Conclusion

Cumulative and step-based describe two different ways of publishing measurements over time. Cumulative keeps an accumulated total across collections; step-based publishes the amount generated within each fixed interval. When there are no new observations, cumulative usually preserves the value while step count/sum is typically 0 for the new interval.

This difference determines how to calculate rate, mean, window totals, how to handle restarts, and how to aggregate across instances. Identify the semantics of your specific registry, inspect count, sum, max, histogram, and Gauge separately, and adjust queries and alerts to match actual data. When switching backends, test rollover boundaries, empty steps, and shutdown to avoid dashboards that are syntactically valid yet semantically wrong.
