# Base Units for Time, Size, and Business Quantities

## Meter Identification and Units of Measurement

In the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module, Java applications use Micrometer to instrument metrics with counters, gauges, timers, distribution summaries, and controlled labels. When identifying a meter, its name and tags tell what object or event is being measured; its unit tells what scale the value is expressed on.

A meter with a clear name but without a consistent unit convention can still produce misleading dashboards. For example, one instance records latency in milliseconds while another records in seconds. The backend can aggregate those values into a technically valid yet operationally meaningless data series. Similarly, adding sizes in bytes with sizes in kilobytes, or summing monetary amounts in different currencies, yields wrong results without conversion rules.

Therefore, every meter needs a minimal measurement contract:

- **Quantity:** time, size, count, ratio, or specific business quantity being observed.
- **Unit:** seconds, bytes, orders, items, a specific currency, or a dimensionless quantity.
- **Recording convention:** how values are normalized before recording.
- **Aggregation scope:** whether values can be summed, averaged, or compared within the same group.
- **Display convention:** dashboards and queries must interpret the unit accurately and convert to an appropriate display format.

A unit is not decoration on a metric name. It is part of the measurement's semantics and must stay consistent from Java code through the registry to the backend, queries, and dashboards.

## What Does baseUnit Mean in Micrometer?

Micrometer lets you describe a meter's base unit using **baseUnit** metadata. This metadata helps the registry and receiving systems understand the quantity represented by the meter. For meters whose values are supplied by the application, such as **Counter** or **DistributionSummary**, you can declare the unit when building the meter.

Example:

~~~java
Counter completedOrders = Counter.builder("commerce.orders.completed")
    .description("Number of completed orders")
    .baseUnit("orders")
    .register(registry);
~~~

The meter name describes the order completion event; the **orders** unit indicates that the count corresponds to orders. Each time an order completes, the application calls **increment()**.

You must distinguish between two concepts:

1. **Unit metadata:** describes what unit the value is in. **baseUnit("bytes")** declares that the recorded numbers represent bytes.
2. **Value conversion:** performs the arithmetic to bring values to the agreed unit. Declaring **baseUnit("bytes")** by itself does not turn kilobytes into bytes, nor does it convert milliseconds into seconds.

If the application records the number 12 with metadata **bytes**, the backend interprets the measurement as 12 bytes. If the original intent was 12 KiB, the application must convert it to 12 × 1024 bytes before recording, or use an intentional scaling mechanism. Metadata cannot guess the input unit.

Micrometer does not require every meter to declare a base unit. However, for quantities with clear units, you should provide consistent metadata. The common convention is to use lowercase, plural unit names and prefer SI units where appropriate, such as **seconds**, **bytes**, **requests**, or **items**. For business quantities, choose concise, unambiguous words.

## Time Units: Using Timer for Duration

### Timer and Registry Time Units

**Timer** is designed to measure the duration of an operation and the number of times that operation is recorded. It is the right choice for HTTP request processing time, database queries, external service calls, message processing, or running a business step.

Timer accepts durations via **java.time.Duration** or a numeric value paired with a **TimeUnit**. The registry decides the appropriate base time unit when exporting data. For example, the Prometheus registry normally represents time in seconds; other registries may choose their own export unit according to their backend.

Example:

~~~java
Timer paymentTimer = Timer.builder("checkout.payment.processing")
    .description("Payment processing time")
    .publishPercentileHistogram()
    .register(registry);

paymentTimer.record(() -> paymentService.charge(command));
~~~

Recording with a lambda lets the Timer measure execution duration automatically, even if the operation throws an exception. If you already have a duration value, you can record it directly:

~~~java
paymentTimer.record(Duration.ofMillis(250));
paymentTimer.record(150, TimeUnit.MILLISECONDS);
~~~

Both approaches represent the same time quantity. Timer handles converting to the unit used by the registry during export.

When reading Timer measurements via the API, you must pass the desired unit to methods that return time values, such as **totalTime(TimeUnit.SECONDS)** or **mean(TimeUnit.MILLISECONDS)**. Do not compare values obtained in different units without converting them to the same scale.

### Do Not Mix Seconds, Milliseconds, and Nanoseconds Manually

A common mistake is recording a raw time number without specifying a unit:

~~~java
// This value is 250 milliseconds, not 250 seconds.
paymentTimer.record(250, TimeUnit.MILLISECONDS);
~~~

If **TimeUnit** is omitted or 250 is treated as seconds, latency is overstated by 1,000x compared to intent. Similarly, confusing nanoseconds with milliseconds creates huge discrepancies.

Prefer **Duration** when duration data already has that type, since the unit is attached directly to the value. When using numeric overloads, always pass **TimeUnit** explicitly. Do not manually convert duration to a floating-point number and record it with a Timer without a concrete reason.

There is no need to name the meter **checkout.payment.processing.milliseconds** just as a reminder that it is time. Timer already carries duration semantics, and the registry chooses the export unit. Putting a unit in the name can mislead readers into thinking every backend exports the same unit, or cause duplication when the naming convention automatically appends a suffix.

### Timer, Percentiles, and SLOs

Timer distribution thresholds must also use the same time semantics. For example, **serviceLevelObjectives(Duration.ofMillis(100), Duration.ofMillis(300))** expresses thresholds of 100 ms and 300 ms. Micrometer converts Duration values in a manner appropriate for the registry.

If percentile histograms are configured, verify that dashboards and queries understand the time unit exported by the backend. A chart showing 0.25 seconds and a chart showing 250 milliseconds can describe the same latency, but comparisons or alert thresholds must be written in the exact unit of the corresponding data.

Timer is suited for elapsed duration. If you want to track an instantaneous time quantity, such as a timestamp or the age of a state, choose a meter suited for that semantics; do not use a Counter to store processing time.

## Size Units: Normalizing to Bytes

### Bytes as the Practical Base Unit for Size

Request, response, file, payload, buffer, and network transfer sizes are typically expressed in bytes. For these quantities, standardize on recording in **bytes** so values can be compared and aggregated consistently.

**DistributionSummary** is suitable for recording size distributions, such as request body size. Example:

~~~java
DistributionSummary requestPayloadSize = DistributionSummary
    .builder("http.request.payload.size")
    .description("Request payload size")
    .baseUnit("bytes")
    .register(registry);

requestPayloadSize.record(requestBody.length);
~~~

For a byte array, **length** is already the byte count. If size comes from another library, check whether the API returns bytes, kilobytes, or another unit before recording.

DistributionSummary can provide count, total amount, and distribution statistics. Consequently, beyond average size, the system can analyze large sizes, percentiles, or observation counts exceeding configured thresholds if the backend supports the corresponding histograms.

### Distinguishing kB and KiB

Two ways of expressing size are frequently confused:

| Unit | Conversion Factor | Example |
|---|---:|---:|
| byte (B) | 1 | 1 B = 1 byte |
| kilobyte (kB) | 1,000 bytes | 1 kB = 1,000 B |
| kibibyte (KiB) | 1,024 bytes | 1 KiB = 1,024 B |
| megabyte (MB) | 1,000,000 bytes | 1 MB = 1,000,000 B |
| mebibyte (MiB) | 1,048,576 bytes | 1 MiB = 1,048,576 B |

If a library returns 4 KiB, the normalized value must be 4,096 bytes. If a system returns 4 decimal kB, the normalized value is 4,000 bytes. The difference may be small on individual data points, but it accumulates in traffic or capacity reports.

Example of explicit conversion before recording:

~~~java
long payloadSizeInBytes = payloadSizeInKiB * 1024L;
requestPayloadSize.record(payloadSizeInBytes);
~~~

Name variables to reflect the input data's unit to avoid multiplying or dividing by the wrong factor. Do not record KiB counts into a meter with base unit **bytes** and expect the backend to convert them automatically.

### Size Histograms Also Use Bytes

If you want to track request size thresholds, the thresholds must use the same unit as the recorded values. For example, if data is recorded in bytes, boundaries of 1 KiB, 4 KiB, and 16 KiB correspond to 1,024, 4,096, and 16,384 bytes.

When comparing instances or services, keep threshold configurations uniform. Histograms aggregated from different buckets may not yield equivalent results. Moreover, increasing bucket counts and data series affects cardinality, storage capacity, and query cost.

## Units for Business Quantities

Not every measurement is time or size. Operational metrics often represent counts, currency, ratios, or domain-specific quantities. The unit must describe exactly what the number represents.

### Event and Object Counts

For the number of times an event occurs, use **Counter**. For example, completed orders have unit **orders**; processed messages have unit **messages**. Each event increments the counter:

~~~java
Counter completedOrders = Counter.builder("commerce.orders.completed")
    .description("Number of completed orders")
    .baseUnit("orders")
    .register(registry);

completedOrders.increment();
~~~

Counter is suited for cumulative counts. If you need to know how many orders are currently waiting to be processed, that is an instantaneous state and usually suits **Gauge**. If you want to know how many items each order has, you need the distribution of item counts per order; **DistributionSummary** can record that quantity with unit **items**.

Do not use the same meter to represent both cumulative event counts and currently existing objects. Although both are integers, they have different operational meanings.

Rates such as requests/second are usually calculated from a Counter over a time window in the backend. The Counter stores the total request count; a rate query computes requests per second. Do not record a rate value into a Counter defined as a total event count and then apply rate again.

### Currency and Transaction Values

Transaction value is a quantity with a currency unit. 100,000 VND and 100 USD cannot be added directly or compared on the same scale.

There are two common design approaches:

- Record each currency using a meter with its corresponding fixed unit, such as VND or USD. Only aggregate values of the same currency.
- If the business requires reporting in one standard currency, convert according to a clearly defined exchange-rate policy before recording. The rule should specify the rate source, effective time, and how adjustment transactions are handled.

Do not declare a meter with base unit **USD** and record VND amounts into it. Likewise, do not merely add a currency tag and sum all values into one grand total. Tags can separate data for querying, but they do not perform currency conversion.

If a **currency** tag is used, the value set must be controlled and dashboards must group or filter by each currency. For reports with accounting or reconciliation requirements, metrics should serve only as high-level operational monitoring; the transactional system or dedicated financial data remains the authoritative source for reconciliation.

### Ratios, Percentages, and Dimensionless Quantities

Error rate, success rate, resource utilization, or cache hit ratio are dimensionless quantities. To avoid confusion, choose a single fixed convention:

- Record ratios in the range 0 to 1—for example, 0.025 represents 2.5%.
- Let the dashboard format the value as a percentage when displaying.
- If the system chooses to store values from 0 to 100, document the convention explicitly and keep it consistent across all instances.

Do not mix 0.025 and 2.5 in the same meter. A backend or dashboard may automatically format ratios as percentages; having the application multiply by 100 inconsistently will make displayed results 100 times too large.

For ratios computed from two counters, it is usually best to keep the raw counts and compute the ratio at query time. For example, error rate can be computed by dividing failed requests by total requests over the same time window. This allows operators to inspect the numerator, denominator, and ratio, while avoiding the loss of information that occurs when recording only a precomputed percentage.

## Choosing Meters and Units by Measurement Meaning

The following table suggests how to pair quantity, meter, and unit:

| Observation Need | Appropriate Meter | Suggested Base Unit | Interpretation |
|---|---|---|---|
| Request processing time | Timer | Time unit chosen by registry, typically seconds when exporting to Prometheus | Total time, count, distribution, and percentiles |
| Payload size | DistributionSummary | bytes | Size distribution and total recorded bytes |
| Completed orders count | Counter | orders | Total count of completion events |
| Pending messages count | Gauge | messages | Current state at collection time |
| Items per order | DistributionSummary | items | Distribution of item counts per order |
| Order value | DistributionSummary | Specific currency unit | Distribution of transaction values in the same currency |
| Failed request rate | Derived from Counter or appropriate Gauge | ratio | Ratio of errors to total requests |

Choose the meter based on the quantity's behavior first, then determine the unit. Counter is a cumulative count, Gauge is a state value, Timer is duration, and DistributionSummary is a distribution of numeric values. Do not choose a meter just because it accepts a numeric type while ignoring semantics.

## Setting Units in Micrometer Code

### Declaring Metadata Where the Meter Is Created

Units should be declared where the meter is constructed so readers can understand the measurement's meaning right at the instrumentation site:

~~~java
DistributionSummary responseSize = DistributionSummary
    .builder("http.response.size")
    .description("Response size")
    .baseUnit("bytes")
    .register(registry);
~~~

The unit must match the values passed to **record()**. If the data source uses KiB, convert to bytes before recording or build a separate meter with a clearly defined unit. Do not change the meaning of the same meter per request.

For Timer, time units are handled according to Timer and registry APIs. You do not need to declare an arbitrary base unit for a Timer. Record Duration or numbers with TimeUnit, then verify the unit exported by the backend.

### Using Scale Only When Truly Needed

Some distribution meter builders support scale to multiply values before recording. This is a scale conversion tool, but it must be used intentionally and documented clearly.

For example, if a data source always returns KiB and you want to store values in bytes, you can normalize directly before calling **record()**. This explicit conversion is usually easier to read and test. If you use scale, check the API of the meter and registry in use, and verify that histograms, SLOs, and query values are interpreted in the post-scale unit.

Do not use scale to hide inconsistent data sources. If some requests return bytes and others return KiB, normalize each source before recording; a constant multiplier cannot fix input data whose unit varies.

### Meter Name and Base Unit Should Complement Each Other

The meter name should describe the event or quantity; base unit describes the scale. For example, **http.request.payload.size** paired with base unit **bytes** is clearer than a vague name like **http.request.value**. However, avoid repeating the unit in the name if the registry's naming convention already appends a unit suffix during export.

Micrometer registries can transform meter names according to backend conventions. With Prometheus, Timer names are usually expressed in seconds with a corresponding suffix. Other registries may use different metadata or naming conventions. Therefore:

- Do not assume the exported metric name is identical to the name in Java.
- Check the registry's name normalization rules and unit suffixes.
- Verify whether the backend preserves unit metadata.
- Write queries according to the actual unit and name in the backend.
- When switching backends, recheck dashboards and alerts rather than merely changing the export endpoint.

## Keeping Units Consistent Across Tags and Instances

A meter often has multiple time series due to tags such as service, environment, region, or outcome. Values belonging to the same meter must share the same unit. Do not put the unit in a tag so some series record seconds and others record milliseconds. Doing so turns a measurement contract bug into multiple series that are hard to aggregate.

If two sources have different input units for the same quantity, convert them to a common unit before recording. For example, one client provides time as a Duration while another provides milliseconds; both must be converted into valid durations before recording into the same Timer.

Tags also need controlled cardinality. Values such as **currency**, **region**, or **payment_method** should only be used when the value set is finite and meaningful for queries. Do not use customer ID, order ID, or unique identifiers as tags merely to separate measurements. When you need to look up a specific transaction, logs or traces are more appropriate.

In a multi-instance environment, meter configurations, units, names, and buckets must be uniform. If one instance records bytes and another records KiB, the backend can still group them under the same name and tags; aggregated results will be wrong without necessarily producing a technical error.

## Testing the Unit Contract

Instrumentation tests should verify both that the meter is created properly and that recorded values use the right unit.

Example with DistributionSummary:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

DistributionSummary payloadSize = DistributionSummary
    .builder("http.request.payload.size")
    .baseUnit("bytes")
    .register(registry);

payloadSize.record(4096);

assertThat(registry.get("http.request.payload.size")
    .summary()
    .totalAmount()).isEqualTo(4096.0);
~~~

The test above verifies that the application records 4,096 units under the meter's byte convention. It does not prove that the exporter will name or display the unit identically across all backends.

For Timer, test values by requesting a specific TimeUnit when reading:

~~~java
Timer timer = registry.timer("checkout.payment.processing");
timer.record(250, TimeUnit.MILLISECONDS);

assertThat(timer.totalTime(TimeUnit.MILLISECONDS))
    .isEqualTo(250.0);
~~~

In exporter integration tests, inspect the actual payload to confirm names after NamingConvention, exported units, metadata, and histogram representation. A good test suite should include input unit conversion cases—such as 250 ms, 2 KiB, and 4 kB—as well as business quantities like 3 items or 125,000 VND. These cases catch wrong multipliers and wrong units before data reaches dashboards.

## Checklist When Designing a New Meter

Before putting a meter into production, verify:

1. Is the quantity being measured clearly described in the name and description?
2. Has the base unit been chosen and declared where appropriate?
3. What unit are input values in? Do they need conversion before recording?
4. Do all instances and code paths use the same convention?
5. Do histograms, percentiles, and SLOs use the same unit as recorded values?
6. Does the backend transform names or units upon export?
7. Do dashboards and alerts interpret the unit correctly?
8. Do quantities that can be aggregated together truly share the same unit and meaning?
9. For currencies or ratios, have conversion and formatting policies been defined?
10. Do tests verify both Micrometer values and exported data?

## Common Pitfalls

**Declaring baseUnit without converting data.** Metadata only describes the unit. If input is in KiB, convert to bytes before recording into a meter with base unit bytes.

**Recording durations as raw numbers without TimeUnit.** A bare 250 does not indicate seconds or milliseconds. Use Duration or pass TimeUnit explicitly to Timer.

**Mixing bytes, kB, and KiB.** Decimal and binary factors differ. Normalize to bytes and name variables to show the input unit.

**Summing different currencies.** Keep each currency separate or convert according to a defined exchange-rate policy.

**Storing percentages inconsistently.** Do not mix ratios from 0 to 1 with values from 0 to 100 in the same meter. Keep ratios and format percentages at the display layer.

**Using Counter for current state.** Counter is a cumulative count; Gauge is better suited for pending or active counts at observation time.

**Testing only with SimpleMeterRegistry.** Local tests do not verify the backend's actual naming convention, metadata, or units. Also verify exporter output.

## Conclusion

Base units preserve the meaning of Micrometer measurements as they pass through registries, backends, queries, and dashboards. Timers should be recorded using Duration or an explicit TimeUnit; sizes should be normalized to bytes; business quantities need distinct, clear units that aggregate properly.

Treat units as part of the instrumentation contract. Declare appropriate metadata, convert input values explicitly, keep configuration uniform across instances, and test data after export. Only when names, units, and meanings stay stable can metrics reliably support comparisons, alerting, and operational analysis.
