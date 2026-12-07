# Max resets to zero or data only changes on window rollover

When observing a Timer or DistributionSummary, you may encounter two phenomena easily mistaken for instrumentation bugs:

- The **max** value rises high and then drops to 0 even though the application is still running.
- Count or total time in a registry changes only after a publish cycle completes, remaining unchanged mid-cycle.

These two phenomena usually stem from two distinct Micrometer mechanisms. **TimeWindowMax** retains the maximum value within a time window that can expire. A **step-based registry** accumulates data for the current period and rolls it over to the previous period once the time step completes. Identify which meter type, registry type, and cycle you are looking at before changing configuration.

## 1. Distinguishing three types of windows

Micrometer has multiple coexisting time intervals:

| Interval | Role | Example |
|---|---|---|
| Distribution statistic expiry | How long a ring buffer bucket retains samples before rotating | 10 seconds |
| Distribution buffer length | Number of buckets kept in the ring buffer | 3 buckets |
| Registry step | Aggregation and publish cycle of a step-based registry | 60 seconds |
| Backend scrape interval | How often Prometheus reads the endpoint | 15 seconds |
| Dashboard query step/range | Sampling interval or query window when plotting charts | 30 seconds / 15 minutes |

These intervals are not synonymous. Scrape interval does not automatically alter a Timer's expiry. Dashboard refreshes also do not make a registry complete a step. When cycles are misaligned, data can look delayed or missing.

## 2. Timer and DistributionSummary max is a time-window max

In basic Timer implementations such as CumulativeTimer and StepTimer, the max value is computed using **TimeWindowMax**. It reflects the largest sample within a recent time window, not the largest value since application startup.

Example:

1. A request takes 2.4 seconds and is recorded into the Timer.
2. Max rises to 2.4 seconds.
3. Afterward, no requests are recorded into the Timer.
4. Buckets in the ring buffer expire one by one.
5. Once all old samples have expired, max returns to 0.

This behavior is designed so max reflects recent pressure. If a spike of high latency occurs and the system returns to normal, max gradually expires instead of remaining pinned to the old value forever.

DistributionSummary follows the same rule for max. For example, a summary measuring payload size can return a max of 0 after there are no new payloads for the full expiry duration.

## 3. Expiry and bufferLength govern max retention duration

The full expiry duration of the ring buffer is calculated as:

~~~text
full expiry window = expiry x bufferLength
~~~

In the default configuration:

- Default expiry comes from the registry's step size if not configured separately.
- Default buffer length is 3.

Example of a registry with a 30-second step and a Timer not overriding expiry:

| Property | Illustrative value |
|---|---:|
| Registry step | 30 seconds |
| Default expiry | 30 seconds |
| Default buffer length | 3 |
| Full expiry duration | About 90 seconds |

After the largest sample is recorded, max can persist in the ring buffer for a period and then drop as older buckets rotate and clear. Without new samples, once the entire ring buffer expires, max returns to 0.

Do not assume max always resets at an exact single step boundary. Ring buffer rotation is triggered when the registry reads or writes statistics and relies on the registry's clock. Inspect actual timestamps and expiry/bufferLength configuration.

## 4. Example configuring custom expiry on a Timer

You can set expiry and buffer length directly on the builder:

~~~java
Timer requestTimer = Timer.builder("http.server.request.duration")
        .description("HTTP request duration")
        .distributionStatisticExpiry(Duration.ofSeconds(20))
        .distributionStatisticBufferLength(3)
        .register(registry);
~~~

With this configuration, distribution statistics have a 20-second expiry and a 3-bucket ring buffer. Full sample retention is approximately 60 seconds.

Setting a custom expiry has these effects:

- Max and time-window percentiles retain recent data for longer or shorter periods.
- Memory used by the ring buffer increases as buffer length increases.
- This window does not alter the registry's publish cycle.
- It does not turn max into a cumulative lifetime value over the application's lifespan.

Do not raise buffer length just to retain max indefinitely. If the goal is analyzing latency distributions over long ranges, histograms and backend queries are usually more suitable.

## 5. Example configuring custom expiry on a DistributionSummary

~~~java
DistributionSummary payloadSize = DistributionSummary
        .builder("http.request.payload.size")
        .baseUnit("bytes")
        .distributionStatisticExpiry(Duration.ofMinutes(1))
        .distributionStatisticBufferLength(4)
        .register(registry);
~~~

With a one-minute expiry and four buckets, max data stays in the ring buffer for roughly four minutes before expiring completely if no new samples arrive. Count and total amount still depend on registry type: cumulative registries hold cumulative totals, whereas step-based registries export data per period.

## 6. Max of 0 does not mean the Timer failed to record requests

When max has expired, also inspect count and total time:

| Max | Count | Total time | Interpretation |
|---:|---:|---:|---|
| 0 | 0 | 0 | No observations in the meter scope yet, or meter has not been recorded |
| 0 | Greater than 0 | Greater than 0 | Count/sum data exists, but current max window expired or no samples remain in window |
| Greater than 0 | Greater than 0 | Greater than 0 | Samples exist within the current max window |
| Missing series | Missing series | Missing series | Meter not exported, filtered, wrong name/tags, or scrape unable to read |

With a Prometheus Timer, there are typically series:

- Metric name ending in `_seconds_count`: total number of recordings.
- Metric name ending in `_seconds_sum`: total time.
- Metric name ending in `_seconds_max`: max within the configured window.

In a cumulative registry, count and sum retain totals from previous recordings, so they can remain greater than 0 even after the max window expires back to 0. If a new observation arrives with a positive duration, max updates again. Therefore, never use max as the sole evidence to decide whether instrumentation ran.

## 7. Step-based registries operate on publish periods

Some registries use step aggregation to prepare data for the backend. Micrometer accumulates data in the current period. When the period ends, current data shifts to the previous period state and becomes the reported value for publication.

Example of a registry with a 60-second step:

~~~text
12:00:00  Step A starts
12:00:10  4 requests complete
12:00:30  6 more requests complete
12:00:45  5 more requests complete
12:01:00  Step A ends, data moves to previous state
12:01:00  Step B starts accumulating
12:01:10  Reported value of step A remains 15
12:02:00  Step B ends and previous is replaced by step B data
~~~

In a step-based registry, certain measurements are exported per interval rather than changing immediately on each recording. Values can remain constant between two step transitions; this is normal.

Step aggregation gives backends periodically normalized data. It is especially useful for systems expecting client-side computed rates or deltas.

## 8. Which statistics can change by step?

For Timer and DistributionSummary, distinguish these statistics:

| Statistic | Meaning | Typical behavior |
|---|---|---|
| Timer count | Number of recordings | Cumulative or count within step, depending on registry |
| Timer totalTime | Total duration | Cumulative or sum within step |
| Summary count | Number of observations | Cumulative or observations within step |
| Summary totalAmount | Total amount | Cumulative or sum within step |
| Max | Largest value | Time-window max, can expire |
| Percentile | Quantile | Time-window percentile |
| Histogram buckets | Sample count per bucket | Cumulative on backends requiring cumulative; may be rate/delta on others |
| Gauge | Current value of an object or reader function | Sampled on publish/scrape; not a step sum |

Do not apply a single rule to all statistics. In cumulative registries, count/sum retain totals from previous recordings after max expires. In step registries, count/sum typically change only on period rollovers.

## 9. Distinguishing Cumulative registries and Step registries

A **Cumulative registry** generally keeps cumulative values since application startup. Pull backends like Prometheus can fetch absolute values periodically and use rate functions in queries.

A **Step-based registry** generally accumulates data over an interval and publishes the value of the completed interval. Returned values can stay constant until the next step closes.

| Characteristic | Cumulative | Step-based |
|---|---|---|
| Count | Grows over process lifespan | Usually the count of the just-completed step |
| Total time/amount | Cumulative | Usually the sum within the step |
| Max | Time-window max | Time-window max |
| When values change | After each recording or corresponding read | On the step cycle for step statistics |
| Rate analysis | Usually computed at backend | May be pre-normalized before publishing |

Do not determine registry type solely from a backend or dashboard name. Check the actual registry implementation created by the application and its configuration.

## 10. Prometheus pull is not the same as a step-based push registry

Prometheus typically scrapes endpoints periodically. The Micrometer Prometheus registry exports count and sum cumulatively; Prometheus uses PromQL to compute rates across scraped samples.

Throughput (requests per second) over a five-minute window:

~~~promql
rate(http_server_request_duration_seconds_count[5m])
~~~

Average latency over the window:

~~~promql
rate(http_server_request_duration_seconds_sum[5m])
/
rate(http_server_request_duration_seconds_count[5m])
~~~

The Prometheus Timer max series is still Micrometer's time-window max. It is not the cumulative max since process startup.

If scrapes happen every 15 seconds while max expiry is 60 seconds, a dashboard may see max stay unchanged across several scrapes and then drop to 0 when there are no new samples long enough. Scrape interval only governs how often the backend observes; it does not extend max's lifetime.

## 11. Querying max in Prometheus

A Timer's max series usually has the suffix `_seconds_max`. You can display it directly:

~~~promql
http_server_request_duration_seconds_max
~~~

If a dashboard needs to show the largest max value scraped within 15 minutes:

~~~promql
max_over_time(http_server_request_duration_seconds_max[15m])
~~~

`max_over_time` retains the largest value among scraped samples in the query window. It does not recover a spike that occurred between two scrapes if that spike never appeared in any scraped sample.

If you need latency distribution analysis that can be aggregated across multiple instances, enable histograms and use appropriate buckets. Example:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

Prometheus cumulative histogram buckets do not expire the same way time-window max does. They are better suited for percentile queries aggregatable across instances.

## 12. Why does data seem to change only on window rollover?

There are several common reasons:

1. The registry uses step aggregation and only publishes data for the completed period.
2. The dashboard uses a query step larger than the actual update interval.
3. The exporter publishes periodically, while the dashboard refreshes faster than the publish cycle.
4. Max and percentiles are computed via a ring buffer, so they change when buckets rotate.
5. The backend retains old samples or interpolates data between scrape points.

To tell them apart, record the recording timestamp, registry publish timestamp, scrape timestamp, and data point timestamp in the backend. If values change exactly on step boundaries, that points to step aggregation. If only max expires after a quiet period with no recordings, that points to a time-window statistic.

## 13. Quick diagnostic workflow

Proceed in order:

1. Determine whether the meter is a Timer or DistributionSummary.
2. Determine which statistic has the issue: max, count, sum, percentile, or bucket.
3. Identify the registry type: cumulative or step-based.
4. Read the registry's step size.
5. Read the meter's expiry and buffer length.
6. Check the scrape interval or push interval.
7. Compare raw data at the endpoint/exporter with dashboard-transformed data.
8. Check tags and meter name to be sure you are viewing the right time series.
9. Record a sample with a known value and observe across multiple reads.
10. Use `MockClock` to reproduce expiration or time boundaries in tests.

Do not change step, expiry, scrape interval, and dashboard range at the same time. Change one parameter at a time to see exactly which mechanism changes the data.

## 14. Checking raw metrics before checking dashboards

With a Prometheus registry, inspect scrape output directly:

~~~java
PrometheusMeterRegistry registry =
        new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);

Timer timer = Timer.builder("http.server.request.duration")
        .register(registry);

timer.record(Duration.ofMillis(850));

String scrape = registry.scrape();
System.out.println(scrape);
~~~

Locate the meter's count, sum, and max series. Exact names depend on naming conventions and exporter version.

With Spring Boot, check the Prometheus Actuator endpoint if exposed. If raw scrape already has the right values while the dashboard is wrong, focus on PromQL, label matching, recording rules, query step, and panel rendering.

If raw scrape lacks the meter, check whether the registry is injected properly into instrumentation, whether the meter is created, whether a MeterFilter blocks it, and whether the endpoint scrapes the right registry.

## 15. Testing TimeWindowMax with MockClock

You do not need to wait a real 60 or 90 seconds in unit tests. Use `MockClock` to control time:

~~~java
import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.simple.SimpleConfig;
import org.junit.jupiter.api.Test;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;

class TimerMaxWindowTest {

    @Test
    void maxExpiresAfterAllWindowBucketsRotate() {
        MockClock clock = new MockClock();
        SimpleMeterRegistry registry =
                new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);

        try {
            Timer timer = Timer.builder("request.duration")
                    .distributionStatisticExpiry(Duration.ofSeconds(10))
                    .distributionStatisticBufferLength(3)
                    .register(registry);

            timer.record(Duration.ofMillis(850));

            assertThat(timer.max(TimeUnit.MILLISECONDS))
                    .isEqualTo(850.0);
            assertThat(timer.count()).isEqualTo(1);

            clock.add(Duration.ofSeconds(31));

            assertThat(timer.max(TimeUnit.MILLISECONDS))
                    .isEqualTo(0.0);
            assertThat(timer.count()).isEqualTo(1);
        } finally {
            registry.close();
        }
    }
}
~~~

The test proves max can expire while count retains recorded observations. The 31-second duration is chosen to exceed the 10-second expiry times buffer length of 3. Across version or config changes, base assertions on the full expiration contract rather than assuming an exact reset point between buckets.

## 16. Testing DistributionSummary max

DistributionSummary has the same time-window max:

~~~java
MockClock clock = new MockClock();
SimpleMeterRegistry registry =
        new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);

try {
    DistributionSummary summary = DistributionSummary
            .builder("request.payload.size")
            .distributionStatisticExpiry(Duration.ofSeconds(5))
            .distributionStatisticBufferLength(2)
            .register(registry);

    summary.record(4096);
    assertThat(summary.max()).isEqualTo(4096.0);

    clock.add(Duration.ofSeconds(11));

    assertThat(summary.max()).isEqualTo(0.0);
    assertThat(summary.count()).isEqualTo(1);
} finally {
    registry.close();
}
~~~

The max value reflects samples in the window; count still reflects recording count per the cumulative implementation used in the test.

## 17. Checking step-based registries

Do not use `SimpleMeterRegistry` to draw conclusions about the step behavior of a push registry. `SimpleMeterRegistry` is primarily a minimal registry for testing; it does not simulate every backend's publish cycle.

To test step behavior:

- Use the actual backend registry implementation, such as the push registry configured by the application.
- Supply a controllable clock if the registry constructor accepts one.
- Record several samples in the current step.
- Poll or publish before the step boundary and verify previous-period data is still reported.
- Advance the clock past the step boundary.
- Verify data for the just-completed period appears and the new period begins accumulating.

For integration tests, you can use a mock server or exporter test hook to capture payloads. Do not rely on real wall-clock sleep if the registry supports a mock clock.

## 18. Where is step configured?

Step size belongs to each registry implementation's configuration. Depending on the backend, it can be set via the registry's constructor/config object or Spring Boot properties specific to that exporter.

There is no single property applying to all registries. Check:

- The registry class being created.
- The config object passed to the constructor.
- Spring Boot configuration properties for that exporter.
- The effective step value after configuration binding.

If you change step size, re-evaluate default expiry for Timer/DistributionSummary since default expiry often derives from the registry's step size. Changing step can simultaneously change the max window length if meters do not override expiry.

## 19. Configuring expiry does not change publish step

Example:

~~~java
Timer timer = Timer.builder("payment.duration")
        .distributionStatisticExpiry(Duration.ofSeconds(15))
        .distributionStatisticBufferLength(4)
        .register(registry);
~~~

With the configuration above:

- The max ring buffer has a 15-second expiry.
- Full expiry window is roughly 60 seconds.
- The registry still publishes on its own step, such as 30 seconds.

Thus, you may observe:

- Max changes or expires on the 15-second window.
- Step count/total time only outputs when the 30-second step completes.

These are two distinct update cadences. Do not increase expiry just because a step registry's count has not changed yet; likewise, do not shrink step just because max expires quickly.

## 20. If you want max to persist longer

First clarify the requirement:

| Requirement | Appropriate approach |
|---|---|
| Recent max over a short interval | Keep default TimeWindowMax or adjust expiry |
| Max over a longer dashboard range | Use `max_over_time` over scraped max samples |
| Percentiles aggregatable across instances | Enable histograms and query buckets |
| Latency SLO | Use service-level objective boundaries/histograms |
| Largest value since process startup | Maintain a Gauge with lifetime-max semantics yourself, accepting resets on process restart |

Increasing buffer length only extends sample retention in the ring buffer; it does not turn max into a lifetime maximum. If a lifetime max is needed, define lifecycle scope clearly, account for restarts, and consider multi-instance aggregation.

## 21. When max is 0 while histograms still have data

Histogram buckets and max have different semantics. With a backend like Prometheus, histogram buckets are usually cumulative counters; they do not reset alongside time-window max.

Hence you may observe:

- `_max` equals 0 after max expires.
- `_count` and `_sum` continue accumulating.
- `_bucket` continues incrementing according to total observations in each bucket.

Do not try to infer max from an individual bucket. Histogram buckets represent the count of observations less than or equal to a boundary; to derive percentiles, use an appropriate histogram query.

With other push backends, histogram counts may be exported as step rates/deltas. Check exporter and backend semantics before comparing figures.

## 22. Other reasons data may appear delayed

Not all window-based updates are caused by `StepMeterRegistry`:

**Long scrape interval:** The backend only sees data at scrape points. Brief spikes between two scrapes may not appear.

**Long push interval:** Push registries only send data periodically. Dashboards may display stale points until the next publish.

**Large dashboard query step:** Panels sample more sparsely, hiding small fluctuations between points.

**Scheduled recording rules:** Rule outputs may update behind raw series.

**Tag aggregation:** Summing or taking max across a set of labels can make an aggregated series behave differently from an individual series.

**Timezone or clock skew:** Clock drift between applications, collectors, and backends can place data into different windows.

**Meter not continuously recorded:** Without new samples, max naturally expires by design.

## 23. Symptom differentiation table

| Symptom | Likely cause | How to verify |
|---|---|---|
| Max rose high then returned to 0 | TimeWindowMax expired | Check expiry, bufferLength, and last recording time |
| Max is 0 while count/sum remain large | Max window expired, count/sum have different semantics | Compare raw max, count, and sum |
| Count/sum stay constant then jump per step | Step-based aggregation | Compare registry step and publish timestamps |
| Gauge updates immediately on scrape | Gauge is read at scrape time | Check registry and endpoint |
| Raw scrape is right, dashboard lags | Query step, panel refresh, or recording rule | Run queries directly on raw series |
| No series at all | Meter not created, filtered, or exporter not exposed | Check `registry.getMeters` and scrape endpoint |
| Histogram buckets have data while max is 0 | Buckets are cumulative, max is time-window | Compare semantics of each statistic |

## 24. Common mistakes

**Treating max as a lifetime maximum.** Max on basic Timer/DistributionSummary is a time-window max and can return to 0 when old samples expire.

**Assuming max resets after exactly one expiry.** The ring buffer holds multiple buckets; full expiry depends on expiry times buffer length.

**Confusing expiry with registry step.** Expiry controls statistic ring buffers; step controls publish/aggregation periods in step registries.

**Confusing scrape interval with expiry.** Scrape interval is how often the backend reads; it does not determine max sample lifetime.

**Assuming every statistic expires like max.** Count, total time/amount, and histogram buckets have different semantics depending on registry/backend.

**Increasing buffer length to keep a lifetime max.** Longer buffers only extend the retention window and increase memory usage.

**Using SimpleMeterRegistry to verify step behavior.** Use the real step-based registry or test that registry's clock/publisher.

**Looking only at dashboards.** Panels may apply query ranges, steps, or aggregations making data look delayed. Check raw scrape first.

**Not distinguishing 0 from an absent series.** A value of 0 can be an expired max; an absent series can mean an unexported meter or bad query.

**Changing multiple intervals at once.** Changing step, expiry, scrape interval, and dashboard range simultaneously makes root-cause analysis impossible.

## 25. Investigation checklist

When max returns to 0 or data only changes on window rollover, check:

- [ ] Whether inspecting a Timer or a DistributionSummary.
- [ ] Whether the affected statistic is max, count, sum, percentile, or histogram bucket.
- [ ] Whether the registry is cumulative or step-based.
- [ ] Actual registry step size.
- [ ] Actual meter expiry.
- [ ] Distribution statistic buffer length.
- [ ] Timestamp of the last recorded sample.
- [ ] Scrape interval or push interval.
- [ ] Whether raw metrics at the exporter are accurate.
- [ ] Whether the dashboard query uses `max_over_time`, `rate`, aggregation, or recording rules.
- [ ] Whether tags and meter name match between instrumentation and query.
- [ ] Whether a `MockClock` test reproduces expiration behavior.
- [ ] Whether step tests use the right registry implementation.

## 26. Conclusion

Max returning to 0 is usually expected `TimeWindowMax` behavior: Timer and DistributionSummary keep max in a ring buffer with an expiry and buffer length; once all old samples expire without new ones, max returns to 0. Count, total time/amount, and histogram buckets have different semantics; in cumulative registries, they retain totals from prior recordings. When a new observation arrives with a positive duration, max updates again.

Data changing only on window rollover usually involves a step-based registry: the registry accumulates in the current period and reports the completed period. Distinguish expiry, registry step, scrape interval, and dashboard query step. Inspect raw metrics, compare max with count/sum, and use `MockClock` to reproduce expiration. Understanding each window lets you choose suitable configurations without distorting data semantics.

## References

- [Micrometer – Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer – Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html)
- [Micrometer – Rate Aggregation](https://docs.micrometer.io/micrometer/reference/concepts/rate-aggregation.html)
- [Micrometer – Prometheus Registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html)
- [Micrometer – Timer.Builder API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/Timer.Builder.html)
- [Micrometer – MockClock API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/MockClock.html)
