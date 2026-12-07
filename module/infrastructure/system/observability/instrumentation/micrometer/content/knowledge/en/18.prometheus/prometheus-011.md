# Verifying scrape data when an application restarts or a meter stops reporting

Prometheus collects metrics on each scrape. Every scrape is a snapshot of the samples published by the endpoint at collection time. Consequently, data in Prometheus is influenced by process lifecycle, meter registration status, event recording timing, and scrape configuration.

When an application restarts or a meter stops reporting, charts may show flat lines, gaps, or a new time series. These symptoms do not share the same cause. You must distinguish an unreachable target, a meter still being exported with no new updates, and a meter that disappeared from the endpoint. This lesson explains how to read each case and verify it with PromQL.

## 1. Understanding the scrape flow and data lifecycle

In the pull model, Prometheus periodically sends an HTTP request to the application's metrics endpoint, typically the endpoint provided by Spring Boot Actuator and the Micrometer registry. On each successful scrape, Prometheus stores metric samples with timestamps and label sets.

Basic flow:

~~~mermaid
flowchart LR
    A[Java application] --> B[Micrometer MeterRegistry]
    B --> C[Metrics endpoint]
    C -->|Scheduled scrape| D[Prometheus]
    D --> E[Time series]
    E --> F[PromQL and alerts]
~~~

There are three layers to inspect:

1. **Application process:** is the application running, recently restarted, or stopped?
2. **Instrumentation and endpoint:** is the meter still registered and exported in the response?
3. **Prometheus:** is the target scraping successfully, under what labels are samples stored, and is the query selecting the right series?

An empty dashboard does not by itself prove the application stopped recording events. The fault could lie in networking, the endpoint, scrape config, label changes, a meter dropped from the response, or the PromQL query.

## 2. Distinguishing target down, flat meter, and vanished meter

Three common situations show distinct symptoms:

| Situation | Endpoint/target | Data signal | How to interpret |
| --- | --- | --- | --- |
| Application stopped or endpoint unreachable | Scrape fails | up equals 0; target series get no new samples and are marked stale | Prometheus could not retrieve a response from the target. |
| Application still running, meter still exported, but no new events | Scrape succeeds | Counter or Timer count/sum stays constant; Gauge keeps having a value | The meter still exists; it simply receives no new updates. |
| Meter removed or no longer exported in response | Target may still be UP | Series marked stale after a successful scrape missing that metric | The endpoint is still working, but the specific metric vanished. |

Do not lump these situations into a single "metric equals 0" state. 0 is a scraped numeric value; a non-existent series is missing data. Alerts and dashboards must preserve that distinction.

## 3. What happens to a Counter when the application restarts?

Micrometer Counters typically hold cumulative values in process memory. When the JVM restarts, the registry object is recreated and the Counter starts from its initial value, usually 0. Prometheus keeps scraping the same target and can observe a new value lower than the previous sample.

For example, Prometheus collected:

| Time | Value of orders_created_total |
| --- | ---: |
| 10:00 | 120 |
| 10:01 | 135 |
| 10:02 | 148 |
| 10:03 | 4 after process restart |
| 10:04 | 12 |

The drop from 148 down to 4 is a counter reset. This is normal behavior when a process restarts, not necessarily corrupted data.

Prometheus provides rate() and increase() functions designed to handle counter resets when computing over a range vector. Do not manually subtract two samples with simple subtraction because subtraction can yield negative numbers upon a Counter reset.

### Querying rate of increase

~~~promql
rate(orders_created_total[5m])
~~~

The query estimates orders created per second over a five-minute window and accounts for Counter drops caused by resets.

### Querying increase over an interval

~~~promql
increase(orders_created_total[1h])
~~~

The query estimates orders created over one hour. The result can be a decimal because Prometheus extrapolates to time window boundaries; if exact transaction counts are required for business accounting, use the transactional data system as the source of truth.

### Counting resets

~~~promql
resets(orders_created_total[1h])
~~~

The resets() function counts how many times a Counter decreased within the window. It is useful for verifying restarts or resets, though a reset can also come from code actively recreating a meter or changing the process managing the counter.

## 4. Limits of reset detection between scrapes

Prometheus only sees samples at scrape instants. If an application restarts and the Counter grows past its old value before the next scrape, Prometheus may never observe the lower value and fail to detect that reset.

Example:

1. The previous scrape recorded Counter at 100.
2. The application restarts; Counter resets to 0.
3. Before the next scrape, the application processes 150 events.
4. The new scrape records 150.

Prometheus only sees 100 and then 150, so it cannot tell the process reset between the two samples. The actual post-restart increase may be interpreted as continuous growth from 100 to 150.

To reduce the chance of missing resets:

- Choose a scrape interval appropriate for the Counter growth rate and restart duration.
- Also monitor process start-time metrics if provided by the registry/exporter.
- Track instance or pod lifecycles via stable target labels and deployment metadata.
- Use resets() alongside target health metrics to spot restart signs.
- Do not use in-memory Counters as long-term durable storage for business counts.

No scrape interval guarantees seeing every reset in all scenarios. If exact counts across restarts are required, business data must be persisted in an appropriate system.

## 5. What happens to Timers and histograms on restart?

Timers typically export cumulative quantities such as recording count and total duration. Histograms export cumulative bucket counts. These cumulative values also typically start over when the process or registry is recreated.

With Prometheus, count, sum, and bucket series are handled with counter semantics. Use rate() or increase() on them to analyze over time rather than subtracting samples manually.

Examples:

~~~promql
rate(http_server_requests_seconds_count[5m])
~~~

~~~promql
rate(http_server_requests_seconds_sum[5m])
~~~

~~~promql
rate(http_server_requests_seconds_bucket[5m])
~~~

Actual metric names depend on the Micrometer registry version and instrumentation. Inspect the endpoint's exposition before using queries.

Series with the _bucket suffix only appear when histograms are enabled on the Timer or an appropriate bucket configuration exists. If only count/sum or client-side percentiles are published, bucket queries will have no data.

Quantiles calculated in the application via publishPercentiles() have different semantics from histogram buckets. Quantile values are local distribution statistics and should not have rate() applied or be summed like counters. If service-wide percentiles across multiple instances are needed, use histograms and histogram_quantile() as designed.

## 6. When a meter still exists but has no events

No new events does not mean the meter disappeared. If the Counter remains registered in MeterRegistry and the endpoint keeps exporting it, Prometheus continues scraping the current value even if that value stays unchanged.

For example, a Counter rises to 50 and then receives no new events:

| Scrape | Counter value |
| --- | ---: |
| 12:00 | 50 |
| 12:01 | 50 |
| 12:02 | 50 |
| 12:03 | 50 |

The series still exists. rate() approaches 0 once the query window contains only flat samples and has enough samples to calculate.

~~~promql
rate(queue_messages_received_total[5m])
~~~

A value near 0 can mean the queue received no new messages, or it can simply mean low traffic. Check alongside up, overall request volume, and expected traffic to decide whether something is actually abnormal.

### Timer with no new operations

If a Timer remains registered without new record() calls, count and sum continue to be exported at their last values. The rate of count over a window with sufficient samples will be 0. This differs from the Timer metric being removed from the registry.

### Gauge continues to be read

A Gauge can continue being scraped even without increment/decrement events. The getter still returns the object's current state. If the state stays unchanged, the Gauge is flat; if the source object is garbage-collected because only a weak reference remained, the value may become unusable or fail to be exported as expected by the registry.

## 7. When a meter is removed or stops appearing

If a meter is removed from the registry, dropped by a MeterFilter, no longer registered by a binder, or the endpoint stops exporting that metric, subsequent successful scrape responses will no longer contain that series.

Prometheus uses stale markers to mark series that stop appearing in a scrape. With instant queries, the series is typically no longer returned after a stale marker. This differs from a stationary Counter, which still receives a fresh sample on every scrape.

When a scrape fails, Prometheus also marks that target's application series as stale; the up metric is updated to 0 to indicate the scrape failure. When the target recovers, new samples continue or recreate series according to the scraped label set. If the label set changed, post-recovery data belongs to a new time series.

Common causes:

- Code no longer registers the meter due to configuration changes or startup conditions.
- A MeterBinder is no longer applied by Spring or was removed from configuration.
- MeterFilter denies the meter or alters its name/tags.
- Tag-value change causes the old series to vanish and a new series to appear.
- Gauge source is reclaimed by the garbage collector.
- Metrics endpoint changes configuration or stops exposing the required metric.

When a metric changes tags, Prometheus treats the new label combination as a different time series. The old series stops receiving samples and is marked stale when it stops appearing in scrapes; the new series starts its own history. Consequently, tag changes can create gaps in dashboards even while the application runs normally.

## 8. Stale markers, lookback, and historical queries

Prometheus does not treat a series without new samples as value 0. When a series disappears from a successful scrape, Prometheus typically writes a stale marker to indicate the series ceased existing from that point on.

With instant vector selectors, stale markers prevent the series from being selected at subsequent evaluation times. Prometheus also has a lookback mechanism to find the most recent sample in the past when no stale marker exists; the default lookback delta is typically five minutes and is configurable.

With range vector selectors like [1h], queries can still see historical samples within the selected time span even if the series is already stale for instant queries. Therefore, the following two queries can return different results:

~~~promql
orders_created_total
~~~

~~~promql
last_over_time(orders_created_total[1h])
~~~

The first query retrieves the current value per instant selector and staleness rules. The second query finds the most recent sample within a one-hour range, so it can return an old value from a series that stopped appearing. Do not use last_over_time() as evidence that a meter is still active.

A stale marker is an internal Prometheus mechanism and not a numeric 0 sample exported by the application. When investigating historical data, inspect timestamps and range query spans.

## 9. Using up to check scrape health

Prometheus automatically generates the up metric for each target:

- up = 1: most recent scrape succeeded.
- up = 0: most recent scrape failed.

up is generated by Prometheus, not a meter registered by Micrometer in the application.

Check a service's targets:

~~~promql
up{job="orders-api"}
~~~

If the result is 0, check target status on Prometheus's Targets page, scrape logs, DNS, routing, firewall, port, endpoint path, and authentication.

If no matching up series exists, the target may have been dropped from service discovery or target relabeling. In that case, check scrape and discovery configs rather than looking only at application metrics dashboards.

## 10. Distinguishing a zero metric from a non-existent metric

Two expressions have different meanings:

~~~promql
orders_created_total == 0
~~~

~~~promql
absent(orders_created_total{job="orders-api"})
~~~

The first expression selects existing series whose value equals 0. The second expression returns a vector when no series matches the selector.

To check for a metric having no samples over a period of time:

~~~promql
absent_over_time(orders_created_total{job="orders-api"}[10m])
~~~

absent_over_time() only returns a result when the range has zero samples within the specified window. If a metric just disappeared while an older sample still falls inside those 10 minutes, the query will not report absent yet. This behavior is useful for distinguishing a brief interruption from a metric that has been gone longer.

Do not automatically turn every absent case into 0 using or vector(0) without understanding the cause. That approach can hide instrumentation or scrape failures.

## 11. Checking the timestamp of the last sample

When a series is still returned by an instant selector, you can check the sample's timestamp:

~~~promql
timestamp(orders_created_total{job="orders-api"})
~~~

To compute the age of the selected sample:

~~~promql
time() - timestamp(orders_created_total{job="orders-api"})
~~~

If the series is already stale and no longer selected by an instant selector, the two expressions above may return no results for that series. When you need to view historical samples, use a range query and inspect timestamps in the result.

In addition to application metrics, you can inspect scrape metrics generated by Prometheus:

| Metric | Purpose |
| --- | --- |
| scrape_duration_seconds | Duration taken to perform the scrape. |
| scrape_samples_scraped | Number of samples read from the endpoint in the scrape. |
| scrape_samples_post_metric_relabeling | Number of samples remaining after metric relabeling. |

If scrape_samples_scraped remains high while scrape_samples_post_metric_relabeling drops unusually, check whether metric relabeling is dropping metrics you want to monitor.

## 12. Verifying a restart step by step

Suppose the orders-api service is redeployed while target labels retain the same job and instance. You can follow this procedure:

1. Record the Counter value before restart and the timestamp of the latest sample.
2. Watch up{job="orders-api"} while the application stops and starts.
3. After the target returns UP, call the metrics endpoint directly to confirm the meter is registered.
4. Observe whether the Counter dropped back to its initial value.
5. Use resets(orders_created_total[1h]) to check for resets in the window.
6. Use rate() or increase() instead of subtracting two samples.
7. Check whether the label set before and after restart remained the same.

If the instance label changes after deployment, a new series may appear alongside the old series in history. That is not necessarily a Counter reset on the same series; it may be a new target. Analyze by actual job, instance, pod, or deployment labels.

Example viewing order creation rate by instance:

~~~promql
sum by (instance) (
  rate(orders_created_total{job="orders-api"}[5m])
)
~~~

To aggregate across the whole service, drop instance from the grouping:

~~~promql
sum by (job) (
  rate(orders_created_total{job="orders-api"}[5m])
)
~~~

Only aggregate when series genuinely represent independent slices of traffic. If the same event is scraped across multiple paths or multiple exporter replicas, addition can double-count.

## 13. Verifying a meter that stopped recording events

To determine whether a meter is still active but has no new events:

1. Verify up is still 1.
2. Call the metrics endpoint directly and confirm the metric name and labels are still present.
3. Observe whether Counter or Timer count stays constant across multiple scrapes.
4. Use rate() over a sufficiently long window to see if the rate settles to 0.
5. Confirm whether business activity actually generated no events during that span.

Example:

~~~promql
rate(queue_messages_received_total{queue="orders"}[5m])
~~~

If the result is 0 while the target is UP and the series still exists, the queue may simply not be receiving new messages. If no series is returned, check whether the meter is still exported, whether tags changed, or whether the metric was relabeled/dropped.

Do not conclude a Counter is broken just because rate is 0. A low-traffic system may genuinely have no events during the query window. Conversely, rate returning no data may happen because there are not yet two samples in the range, the series just appeared, or the metric is already stale.

## 14. Scrape configuration and impact on observability

A scrape configuration might look like:

~~~yaml
scrape_configs:
  - job_name: orders-api
    scrape_interval: 15s
    scrape_timeout: 10s
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - orders-api:8080
~~~

Items to verify:

- scrape_interval determines the gap between sampling instants.
- scrape_timeout must be less than or equal to scrape_interval.
- metrics_path must match the actual endpoint.
- The target must be reachable from Prometheus's network environment.
- Service discovery config must track instances properly across restarts or rollouts.
- Metric relabeling must not accidentally drop metrics needed for observation.

A scrape interval that is too long can miss short fluctuations and make resets between scrapes hard to detect. An interval that is too short increases load on both the application and Prometheus. Choose the interval according to event durations to observe, series volume, and system capacity.

With rate(), range windows generally need to contain multiple samples; a common rule of thumb is picking a window several times larger than the scrape interval. For instance, with a 15-second scrape, a 5-minute window has plenty of samples under stable scraping, though it should be tuned for alerting latency and traffic goals.

## 15. Designing alerts without conflating states

Alerts should be separated by cause:

| Goal | Illustrative expression | Meaning |
| --- | --- | --- |
| Target unreachable | up{job="orders-api"} == 0 | Prometheus failed to fetch metrics on the last scrape. |
| Counter not increasing | rate(orders_created_total[10m]) == 0 | Series exists and rate of increase is 0; compare against expected traffic. |
| Metric missing for long | absent_over_time(orders_created_total{job="orders-api"}[10m]) | No metric samples in the 10-minute window. |
| Counter reset | resets(orders_created_total[1h]) > 0 | Signs of Counter decrease in the window. |

The expressions above are examples; tune labels, windows, and thresholds per environment. A "no new orders" alert only makes sense when the service is expected to have traffic; for seasonal or low-traffic services, combine with operating schedules or overall request metrics.

If a target is removed from service discovery, up may no longer have a series to compare against 0. In that case, you need a separate alert detecting when expected targets vanish, based on inventory or service discovery monitoring metrics.

## 16. Quick diagnosis table

| Observation | Possible cause | Action to take |
| --- | --- | --- |
| up=0 | App stopped, endpoint error, timeout, or network blocked | Check Targets, app logs, endpoint, DNS, and network. |
| up=1, Counter stays constant | No new events or code stopped calling increment | Verify business traffic and Counter recording call sites. |
| up=1, metric vanished | Meter no longer registered, dropped by MeterFilter, tags changed, or exposition changed | Compare endpoint response and Actuator/registry/filter configuration. |
| Counter drops after restart | Process-local counter reset | Use rate(), increase(), and resets(); inspect process lifecycle. |
| Counter did not drop despite restart | Restart occurred between two scrapes and new value exceeded old sample, or series belongs to another target | Check scrape interval, target labels, and restart timestamp. |
| Dashboard has gaps while range query still shows old data | Series is stale but old samples still lie inside the range window | Check instant selector, range selector, and timestamps. |
| Metric split into two series | Label set changed | Normalize tags and compare labels before/after deployment. |
| Metric has no samples after relabeling | Metric relabeling rule dropped series | Check scrape_samples_scraped and scrape_samples_post_metric_relabeling. |

## 17. Verification procedure before drawing conclusions

When a chart changes after a restart or a meter stops reporting, follow these steps in order:

1. **Check target:** look at up and Targets status to confirm Prometheus is scraping successfully.
2. **Check endpoint:** call the metrics endpoint directly and look for the expected metric name and tags.
3. **Check identity:** compare the full label set before and after the event.
4. **Check timestamp:** identify the latest sample and historical gaps.
5. **Check resets:** use resets() for Counters and cumulative series.
6. **Check rate:** use rate() or increase() instead of manual sample subtraction.
7. **Distinguish flat vs. absent:** confirm whether the metric is still exported unchanged or vanished from exposition.
8. **Check relabeling:** confirm Prometheus is not dropping the series after scraping.
9. **Cross-check business activity:** confirm whether new events actually occurred during that time span.

This procedure prevents changing instrumentation when the actual cause lies in scrape config, service discovery, or dashboard queries.

## 18. Operational checklist

- [ ] Distinguished target down, flat meter, and vanished meter.
- [ ] Aware that in-memory Counters can reset when a process restarts.
- [ ] Using rate() and increase() for Counters instead of manual sample subtraction.
- [ ] Aware that Prometheus can miss a reset occurring between two scrapes.
- [ ] Checking up before concluding an application stopped exporting metrics.
- [ ] Distinguishing a 0 value from an absent series.
- [ ] Understanding stale markers and the difference between instant queries and range queries.
- [ ] Checking label sets during deployments or tag changes.
- [ ] Verifying metric relabeling does not drop essential series.
- [ ] Alerts do not conflate no traffic with broken instrumentation.
- [ ] Using durable business data if exact counts across restarts are required.

Prometheus stores samples over time and accurately reflects what the endpoint publishes at each scrape. To verify data after a restart or when a meter stops reporting, inspect target health, meter lifecycle, label sets, timestamps, and query semantics together. A flat Counter, a Counter reset, a stale series, and a down target are distinct states that must be diagnosed separately.
