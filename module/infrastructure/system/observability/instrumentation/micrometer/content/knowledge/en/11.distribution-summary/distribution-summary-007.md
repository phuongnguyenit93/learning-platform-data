# Statistics Windows and Behavior When There Are No New Observations

## DistributionSummary Records Value Distributions

Micrometer provides **DistributionSummary** to record the distribution of numeric quantities that are not necessarily durations. Common examples are request or response size, file size, number of items in a lot, number of records processed per batch, or load value computed per execution.

Each call to **record(value)** creates an observation. From those observations, DistributionSummary provides statistics such as sample count, total amount, maximum value (max), and, if configured, percentiles or histograms.

Example:

~~~java
DistributionSummary payloadSize = DistributionSummary
    .builder("http.request.payload.size")
    .description("Request payload size")
    .baseUnit("bytes")
    .register(registry);

payloadSize.record(1024);
payloadSize.record(2048);
payloadSize.record(4096);
~~~

In this example there are three observations. Count is 3, total amount is 7,168 bytes, average is approximately 2,389.33 bytes, and max is 4,096 bytes. These numbers describe what the registry currently stores or exports under its statistical model.

One important point is that not all statistics share the same time scope. Count and total amount are typically cumulative in a cumulative registry; Micrometer's max and percentiles can be computed over a time window. A step registry or backend may export data over its own collection interval. Therefore, you must understand the scope of each measurement before interpreting dashboards.

## Two Types of Statistical Scope

### Cumulative Statistics

Count and total amount typically reflect the total number of observations and total recorded value since the meter became active in a cumulative registry.

For example, if three recordings are 10, 20, and 30, count is 3 and total amount is 60. If there are no new observations afterward, these cumulative values do not automatically drop to 0; they remain unchanged until the next observation occurs or the registry/process lifecycle ends.

From count and total amount, you can calculate the mean:

`mean = totalAmount / count`

If count is 0, there is no meaningful mean to calculate. You should not treat 0 as an actual observation when there is no data yet.

### Time-Windowed Statistics

Some statistics in Micrometer, such as max and percentiles, are designed to reflect recent observations. This allows operational metrics to react to current state rather than being permanently dominated by an extreme value from long ago.

Micrometer supports configuring the expiration time of distribution statistics via **distributionStatisticExpiry** and the number of buffer segments via **distributionStatisticBufferLength**. These settings affect the window over which time-based statistics retain data.

If expiry is 1 minute and buffer length is 3, the retention window is approximately 3 minutes. As buffer segments rotate, old data gradually expires and no longer affects max or percentiles in the current window.

Do not mistake expiry for the scrape interval. Expiry controls the lifecycle of statistics inside Micrometer; scrape or push controls when the backend collects data. These two intervals can differ.

## How Are Statistics Windows Configured?

### Expiry and Buffer Length

**distributionStatisticExpiry** determines the lifetime of a statistical segment. **distributionStatisticBufferLength** determines how many segments are retained in the window structure. Total window duration is approximately the product of the two values:

`windowDuration = expiry × bufferLength`

Example:

~~~java
DistributionSummary payloadSize = DistributionSummary
    .builder("http.request.payload.size")
    .baseUnit("bytes")
    .distributionStatisticExpiry(Duration.ofMinutes(1))
    .distributionStatisticBufferLength(3)
    .register(registry);
~~~

This configuration retains windowed statistics for approximately three minutes. Old observations are phased out as their corresponding statistical segments expire.

The default value of expiry is typically based on the registry's step if the registry has one; if there is no step, Micrometer uses a default interval. Default buffer length is typically 3. Specific settings can be adjusted by the registry, global configuration, or `MeterFilter`, so verify the application's actual values instead of assuming every backend shares the same window.

### Impact of Window Selection

Short windows help max and percentiles reflect recent changes quickly. However, if traffic is sparse or observations arrive irregularly, the window can quickly run out of samples for computing statistics.

Long windows retain more observations and make metrics steadier, but an unusual spike can continue to affect max or percentiles for longer.

A larger buffer length retains more time segments, while also increasing memory and internal storage overhead. Do not increase the buffer just to try to retain long-term historical data; DistributionSummary does not replace a metrics storage system or event store.

Choose expiry and buffer length according to your goal:

- Want to detect recent fluctuations quickly: use a short window suited to collection frequency.
- Want steadier percentiles under uneven traffic: consider a longer window.
- Want to keep history for hours or days: rely on a metrics backend with suitable retention, not an in-memory meter buffer.
- Want to control resources: measure meter count, cardinality, and histogram cost before widening the window.

## What Happens When There Are No New Observations?

This is a common point of confusion when reading DistributionSummary.

Suppose an application records a large 8 MiB payload, and then receives no requests for several minutes. Count and total amount in a cumulative registry still reflect the observation that occurred. However, the windowed max may return to 0 when the statistical segment containing that value expires. Windowed percentiles also cease to reflect old samples after the corresponding segments expire; how the values are represented or exported can depend on the registry and backend.

Thus, a dashboard may simultaneously display:

- Count still holding the total number of recorded observations.
- Total amount still holding the cumulative sum of values.
- Windowed max returning to 0 once no samples remain in the window.
- Windowed percentiles no longer representing the old distribution once data has expired.

This is not necessarily a bug or data being deleted from the backend. It is the difference between cumulative statistics and time-bounded statistics. When reading a chart, you must know which type of statistic each series represents and what time scope it has.

With a step registry, count and total amount may be exported per step rather than accumulated across the entire lifecycle. When there are no observations in a new step, that step's value may be 0, even though historical totals remain in the backend if the backend stored previous data points. Therefore, do not assert that count and sum are always lifetime cumulative across all registries.

### No Samples Does Not Mean the Measured Value Is 0

Having no new requests does not mean payload size is 0. It only means there were no new payload observations in that interval.

Similarly, having no new batches does not mean the number of records per batch is 0. If an application records a DistributionSummary only when a batch completes, intervals with no batches produce no additional samples.

Dashboards should distinguish:

- **No observations:** no new samples during the time interval.
- **Observation equal to 0:** the application actually called `record(0)` and 0 is a valid value.
- **Series no longer exported:** possibly because the meter was removed, the registry stopped, scraping failed, or the backend applied a stale-data policy.

Do not replace missing data with 0 if doing so alters statistical meaning. A system receiving no requests and a system receiving requests with empty payloads are two different states.

## Example Tracking Window and Max Value

You can configure DistributionSummary with expiry and buffer length to control the statistics window:

~~~java
DistributionSummary batchSize = DistributionSummary
    .builder("import.batch.records")
    .description("Number of records in each import batch")
    .baseUnit("records")
    .distributionStatisticExpiry(Duration.ofSeconds(30))
    .distributionStatisticBufferLength(2)
    .register(registry);

batchSize.record(100);
batchSize.record(250);
batchSize.record(180);
~~~

With the configuration above, the statistics window is approximately 60 seconds. While the window still holds these observations, max is 250. If there are no new observations and the statistical segments containing these samples expire, the windowed max may return to 0.

Count and total amount in a cumulative registry still reflect three observations and a total of 530 records. If using a step registry, how count and total are exported may follow the registry's step, so verify against the backend in use.

Do not write tests that wait in real time to verify expiry. Use a controllable clock if the Micrometer version and test fixture allow it, or test configuration and behavior at the appropriate registry layer.

## Percentiles and Histograms Within the Statistics Window

### Windowed Percentiles

You can ask Micrometer to compute application-side percentiles:

~~~java
DistributionSummary summary = DistributionSummary
    .builder("import.batch.records")
    .publishPercentiles(0.5, 0.95, 0.99)
    .distributionStatisticExpiry(Duration.ofMinutes(1))
    .distributionStatisticBufferLength(3)
    .register(registry);
~~~

The percentiles p50, p95, and p99 are computed from the observation distribution within the meter's statistical scope. When there are no new samples and old data expires from the window, percentiles no longer describe previous observations. The exact value exported by the API or backend for an empty window can depend on registry type; do not interpret it as a 0 percentile if there are no samples.

Application-side percentiles are useful for viewing the local distribution of a single instance. You cannot sum or average p95 across multiple instances to produce an accurate system-wide p95.

### Histograms and Bucket Boundaries

You can export histograms so the backend aggregates observations by bucket:

~~~java
DistributionSummary summary = DistributionSummary
    .builder("http.request.payload.size")
    .baseUnit("bytes")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        1024,
        4096,
        16384
    )
    .register(registry);
~~~

In the example, the SLO thresholds are expressed in bytes: 1 KiB, 4 KiB, and 16 KiB. Ensure values recorded into the summary are also normalized to bytes.

Histograms can help aggregate distributions across multiple instances if the backend supports it and instances share the same bucket configuration. However, how histograms are exported and stored can vary by registry. One backend may provide cumulative buckets; another registry or backend may apply its own window or step.

Do not equate the client-side percentile window with the backend query window. A 5-minute query in Prometheus does not automatically turn client-side percentiles into 5-minute percentiles; percentile data has already been calculated in the application using the meter's window.

## Count, Total Amount, Max, and Mean

Four metrics are commonly used to interpret DistributionSummary:

| Statistic | Meaning | Operational Question |
|---|---|---|
| Count | Number of recorded observations | How many recordings occurred? |
| Total amount | Sum of recorded values | What is the total volume or quantity processed? |
| Max | Largest value within the statistical scope applied by the registry | What is the largest recent observation? |
| Mean | Total amount divided by count within the same scope | What is the average value of observations? |

Ensure count and total amount come from the same time scope when computing mean. If count is for the current step while total amount is a cumulative sum, the division will be wrong. If max is a time-window max while count is a lifetime count, you cannot use them to infer a single shared distribution.

For example, if cumulative count is 1,000 and cumulative total amount is 5,000,000 bytes, the cumulative mean is 5,000 bytes. A windowed max of 50,000 bytes only indicates the largest value in the current window, not the largest value across all 1,000 historical observations.

## Integrating with Spring Boot

In Spring Boot, inject `MeterRegistry` and register `DistributionSummary` once in a component managing measurements:

~~~java
@Component
public class BatchMetrics {

    private final DistributionSummary batchSize;

    public BatchMetrics(MeterRegistry registry) {
        this.batchSize = DistributionSummary
            .builder("import.batch.records")
            .description("Number of records in each import batch")
            .baseUnit("records")
            .distributionStatisticExpiry(Duration.ofMinutes(1))
            .distributionStatisticBufferLength(3)
            .register(registry);
    }

    public void recordBatchSize(long records) {
        batchSize.record(records);
    }
}
~~~

Each time a batch completes, the component records one observation. If there are no new batches, no recordings are added. Cumulative statistics and windowed statistics will change according to the registry's own rules.

Distribution statistics can be configured centrally through a **MeterFilter** if you want to apply expiry, buffer length, percentiles, or histograms to a group of meters. However, avoid applying heavy configurations to every meter by default. Histograms and multiple percentiles can increase series count, memory usage, and backend cost.

If the application runs multiple instances, use the same conventions for units, tags, expiry, buffer length, and histogram settings on meters with the same meaning. Configuration differences can cause dashboards to compare statistics with mismatched scopes.

## Testing When There Are No New Observations

### Checking Count and Total Amount

`SimpleMeterRegistry` can confirm that `count` and `totalAmount` change on `record`:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

DistributionSummary summary = DistributionSummary
    .builder("test.payload.size")
    .baseUnit("bytes")
    .register(registry);

summary.record(100);
summary.record(300);

assertThat(summary.count()).isEqualTo(2);
assertThat(summary.totalAmount()).isEqualTo(400.0);
~~~

If `record` is not called again, `count` and `totalAmount` in a cumulative registry remain unchanged. This test does not prove the behavior of a step registry.

### Checking Windowed Max

With expiry and buffer length configured, `max` can expire when there are no new observations in the window. To test accurately, control the clock used by the registry or use a fixture supporting simulated time. Do not use `Thread.sleep` with real durations because tests become slow and flaky.

Verify separately:

1. After recording values, `max` reflects the largest value in the window.
2. As time passes and segments holding old observations expire, `max` is no longer held by the old value.
3. When new observations arrive, windowed statistics reflect the new data.
4. `count` and `totalAmount` behave consistently with the cumulative or step registry under test.
5. The exporter and backend represent empty data or sampleless series as expected.

`SimpleMeterRegistry` is useful for basic meter logic, but does not replace registry exporter tests. For Prometheus, OTLP, or other backends, verify the actual payload and queries because naming conventions, step behavior, histograms, and empty-sample representation can differ.

## Interpreting Dashboards When Traffic Stops

When the system temporarily stops receiving requests or batches, dashboards may show `count` and `totalAmount` staying flat while windowed `max` or percentiles drop or become inactive. This reflects the absence of new observations and the expiration of data in the window.

A good dashboard should:

- Display `count` or its rate to show whether new observations are arriving.
- Display `totalAmount` or the rate of total amount if measuring throughput.
- Label clearly that `max` and percentiles are windowed.
- Avoid displaying 0 as if an empty payload were observed when there are actually no samples.
- Distinguish series with no data, failed scrapes, and measured values of 0.
- Align query windows with the registry's expiry, buffer length, and step.

If you need an alert for "no new observations", base it on `count`/rate or an appropriate heartbeat signal, rather than inferring solely from `max` being 0. A `max` of 0 can be the result of an expired window, or it can be an actual value if the application records 0 observations. Inspect `count` and collection context together.

## Common Mistakes

**Assuming all statistics share the same time scope.** Count and total amount may be cumulative, while max and percentiles may be windowed. Read each metric according to the registry's exact semantics.

**Treating max returning to 0 as the application just recording 0.** Windowed max can expire when there are no new observations. Check count and time range together.

**Treating no observations as a 0 observation.** Having no new requests is different from receiving a request with an empty payload. Do not replace missing data with 0.

**Setting expiry equal to the scrape interval without considering buffer length.** The statistics window is approximately expiry times buffer length. Calculate total sample retention time and compare against operational goals.

**Using long buffers instead of backend retention.** Meter buffers serve recent in-application statistics, not long-term historical storage.

**Comparing percentiles across instances by averaging.** Client-side percentiles do not aggregate accurately. Use histograms with compatible buckets if the backend supports aggregation.

**Not aligning units and distribution configuration across instances.** Data with the same name but different units or buckets cannot be compared reliably.

**Using max to detect missing traffic.** A max of 0 can result from an empty window or 0 observations. Use count/rate and proper liveness signals.

## DistributionSummary Design Checklist

Before putting a DistributionSummary into production, verify:

1. Is the quantity to measure suitable for DistributionSummary?
2. Do the meter name, description, and base unit accurately describe recorded values?
3. Are input values normalized to the same unit?
4. Are count and total amount exported by the backend as cumulative or step?
5. What window scope do max and percentiles have?
6. What total window duration do expiry and buffer length produce?
7. When there are no new observations, how does the dashboard distinguish expired data from a value of 0?
8. Are client-side percentiles or backend histograms appropriate for aggregation needs?
9. Do all instances share the same units, tags, and distribution settings?
10. Do tests cover having samples, having no samples, and data expiration?

## Conclusion

DistributionSummary records numeric observations and provides count, total amount, and distribution statistics. It is essential to distinguish cumulative statistics from windowed statistics: count and total amount typically keep cumulative data in a cumulative registry, while max and percentiles can expire when no new observations remain in the window.

Expiry and buffer length govern how long windowed statistics retain the influence of old samples. When there are no new observations, do not rush to interpret a max of 0 or unavailable percentiles as a 0 observation. Check count, total, registry type, step, histogram configuration, and how the backend handles empty samples. Understanding statistical scope accurately ensures dashboards and alerts reflect the true state of the application.
