# Portability Limits When Monitoring Systems Support Different Statistics

## Context

Micrometer provides a unified instrumentation API for Java applications. Instead of tightly coupling business code directly to Prometheus, StatsD, Graphite, or a vendor monitoring platform, an application can create **Counter**, **Gauge**, **Timer**, and **DistributionSummary** instances through **MeterRegistry**. The registry is responsible for converting those measurements into a format understood by the target system.

In the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module, the goal is to use these meter types to instrument Java applications, integrate with Spring Boot, export metrics to monitoring systems, control cardinality, and interpret operational measurements. When designing architecture, you must understand one clear limitation: **a unified API does not give every backend the same data model, statistical capabilities, or query semantics**.

An application can switch registries without modifying most of its instrumentation code, yet the exported data may differ in names, units, resolution, aggregation behavior, and query capabilities. Therefore, Micrometer's portability is strongest at the API and source-code boundary; semantic and operational equivalence still depends on the backend.

## Three Levels of Portability

Backend portability can be evaluated at three levels:

| Level | Question to Answer | How Much Micrometer Supports |
|---|---|---|
| Source portability | Can Java code keep using the same meter API when switching registries? | Strong for common meter types and operations |
| Semantic portability | Does the same measurement preserve its meaning, unit, resolution, and aggregation behavior? | Limited; depends on registry and backend capabilities |
| Operational portability | Do dashboards, queries, alerts, retention, and cost stay the same? | Not guaranteed; usually requires separate configuration or migration |

For example, application code recording processing duration with **Timer** can continue to compile when switching from Prometheus to another registry. However, the new backend may store histograms differently, lack support for the same buckets, or require different queries to compute percentiles. Source code remains portable while dashboards and alerts are no longer equivalent.

When stating that instrumentation is portable, you must therefore specify which level you mean. Verifying that Java code compiles cleanly is not enough to conclude that measurements can be swapped seamlessly in operations.

## Why Do Backends Represent Metrics Differently?

Micrometer is an API and translation layer. It standardizes how applications declare meters, but it cannot eliminate the design decisions of receiving systems. Major differences usually fall into the following areas.

### 1. Data model and meter types

Micrometer provides several common meter types:

- **Counter** records the number of times an event occurs. Its value usually increases monotonically.
- **Gauge** observes the current value of an object or state, such as the number of waiting tasks.
- **Timer** measures the duration and count of an operation.
- **DistributionSummary** records the distribution of values that are not necessarily time, such as payload size.
- **LongTaskTimer** tracks tasks still running over an extended period.

Backends do not necessarily have one-to-one corresponding data types. One registry may translate **Timer** into multiple data series such as observation count, total time, maximum value, and histogram buckets. Another backend might receive a distribution record, or store only a subset of aggregated statistics.

This difference directly affects querying. A chart needing requests per second can compute it from a cumulative counter. A p95 latency chart requires suitable distribution data. If the backend only receives sum and count, the original distribution cannot be accurately reconstructed from those two numbers alone.

Never assume that meter names or meter types in Java code will appear verbatim across all systems. Consult the registry and backend documentation to see which data fields each type maps to.

### 2. Histograms, percentiles, and aggregation capability

Latency is the clearest example of statistical differences.

Micrometer can export percentiles computed on the application side using **publishPercentiles(...)**. For example, each instance can compute p50, p95, and p99 from its own recordings. This works well for inspecting local distributions, yet independently computed percentiles cannot be summed or averaged to produce an accurate percentile for the entire system.

Suppose two instances have p95 latencies of 100 ms and 900 ms respectively. Averaging them to 500 ms does not yield the p95 across all requests. The overall result also depends on sample counts and the distribution shape of each instance.

With **publishPercentileHistogram()**, the registry can export histogram buckets so the backend can aggregate observation counts across thresholds. If instances use identical bucket boundaries and the backend supports the corresponding aggregation, histogram data can be summed to compute percentiles over a broader scope.

Even so, histograms also have limitations:

- Backends may not support histograms in the same way or may convert data into a proprietary structure.
- Mismatched bucket boundaries degrade consistent aggregation.
- More buckets and more series increase memory, storage capacity, and query costs.
- Some systems use fixed-bucket histograms; others use distribution structures or sketches with distinct accuracy and behavioral traits.
- Client-side percentile settings and server-side histograms answer different questions and cannot be substituted arbitrarily for one another.

Micrometer also allows declaring service-level objectives (SLOs) for a timer or distribution. These thresholds are useful when checking how many observations fall below a business limit. However, exporting, storing, and querying these thresholds still depend on the registry and backend.

When aggregating latency across multiple instances, prefer histograms with unified bucket or SLO configurations if the target backend supports them. Use client-side percentiles only when the percentile's scope is clearly defined and aggregating them into a system-wide percentile is not required.

### 3. Tags, labels, and cardinality

Micrometer represents data dimensions using key-value tags. For instance, the **checkout.payment** meter might carry **payment_method=card** and **outcome=success**. This representation fits backends with a multi-dimensional metrics model.

However, not every backend shares the same tag model:

- Prometheus uses labels to distinguish time series.
- StatsD protocols or variants vary in tag support; DogStatsD has its own tag mechanism, whereas basic StatsD implementations typically lack the same capability.
- Traditional Graphite organizes metric names as hierarchical paths. Some deployments support tags, but you should not assume every Graphite environment handles dimensions like Prometheus.
- Hosted monitoring platforms may support tags while enforcing limits on tag count, tag values, or overall cardinality.

Cardinality differences can become a serious issue when a tag takes too many values. Putting **customer_id**, **order_id**, emails, or full URLs into tags can cause series counts to grow with the number of users or transactions. This increases memory consumption, ingestion costs, storage space, and query latency; some backends also reject or throttle data.

Use tags with finite, operationally meaningful value sets, such as **outcome=success|failure**, **payment_method=card|bank_transfer|wallet**, or **region=ap-southeast-1**. Per-transaction identifying data fits better in logs or traces, which have different lookup and storage mechanisms.

Tag limits can be applied directly in the registry:

~~~java
registry.config().meterFilter(
    MeterFilter.maximumAllowableTags(
        "checkout.payment",
        "payment_method",
        4,
        MeterFilter.deny()
    )
);
~~~

This filter caps the number of distinct values for the **payment_method** tag on meters whose names start with **checkout.payment**. Once exceeded, new meters are rejected according to the supplied filter. Choose the limit based on valid business values; do not use limits to hide a tag design with uncontrolled cardinality.

Shared tags such as service name or environment can be configured centrally via **commonTags**. Tag names and values should be normalized and stable across instances so the backend can group data accurately.

### 4. Naming conventions and units of measurement

Meter names in application code commonly use dots to separate segments, such as **checkout.payment.duration**. Each registry can apply a **NamingConvention** to translate names into the backend's format. One system may use underscores, while another uses hierarchical paths or custom naming rules.

Name translation can lead to several issues:

- Two distinct names in Java code collapse into the same name after normalization.
- Suffixes or prefixes added by the backend alter the metric name from its original form.
- Tag names or special characters are rejected by the backend.
- Legacy dashboards and alerts reference names transformed under a previous backend's rules.

Units of measurement must also be considered. **Timer** accepts durations via Java time types, yet a registry may export values in seconds, milliseconds, or a base unit dictated by the backend. **DistributionSummary** may represent bytes, item counts, or another business unit. Without consistent unit declaration and interpretation, two charts with the same name may display different numbers without operators noticing right away.

Choose meter names that describe the measured quantity, declare **description** and **baseUnit** where appropriate, and maintain consistent naming and unit conventions across the entire service. Do not rely on a chart's display name on a dashboard to infer the underlying unit.

### 5. Collection, temporality, and rate calculation

Monitoring systems collect data via either a pull or push model.

With pull, the backend actively scrapes an application endpoint on a schedule. Prometheus is a common example. With push, the application or an agent sends data to a server periodically or in batches; many StatsD configurations and vendor registries work this way.

The same **Counter** can be represented as a cumulative value since process startup or as a delta over an interval. This concept is commonly called temporality. The receiving system must understand the representation correctly to calculate rates and totals.

Key aspects to watch for include:

- Counters may restart from zero when a process restarts.
- The backend must distinguish counter resets from genuine decreases in a quantity.
- Scrape or push intervals affect time resolution and visibility into short spikes.
- Delta and cumulative data must be converted properly before aggregation.
- A gauge represents an observed value at collection time; if no new update arrives, backends may handle stale data differently.

Do not export a pre-computed rate and then apply another rate function in the backend. Establish clearly whether a meter stores a cumulative total, a delta, or an instantaneous value, and write queries matching that model.

### 6. Retention, downsampling, and query semantics

Micrometer does not determine final storage policies. A backend may retain raw data for a period and then downsample it into longer aggregation intervals. Some platforms also restrict resolution, query dimensionality, or retention by data type.

As a result, two backends can yield different answers when querying the same time range. A brief spike may show clearly in raw data but disappear after downsampling. Max values may be preserved, aggregated, or computed over different time windows. Handling of missing intervals and late-arriving data can also vary.

Therefore, switching backends requires reviewing both queries and retention policies. An alert based on a five-minute average is not equivalent to an alert based on a histogram p95 over the same interval. Identical metric names do not give two query expressions identical semantics.

## Comparing Backend Categories

The table below outlines typical characteristics to guide design. Exact capabilities still depend on registry version, configuration, and the deployed backend product.

| Backend Category | Typical Model | What to Check When Migrating |
|---|---|---|
| Prometheus | Pull, multi-dimensional time series via labels, counters/gauges and histograms | Label cardinality, histogram buckets, metric naming rules, and query functions |
| StatsD / DogStatsD | Push, metrics sent over protocol; tag support depends on variant | Supported meter types, whether tags are preserved, flush interval, and server aggregation |
| Graphite | Often uses hierarchical paths to represent metrics | How tags are encoded into names, name collision risks, resolution, and downsampling |
| OTLP and OpenTelemetry receivers | Metrics with attributes, resources, data types, and temporality | Histogram translation, cumulative/delta handling, resource attributes, and collector/backend capabilities |
| Hosted monitoring platforms | Often have custom tags and proprietary query APIs | Cardinality limits, distribution types, ingestion policies, retention, and cost |

This table is not a ranking. Each backend is optimized for different collection, storage, and query patterns. Architecture should choose a backend based on operational needs, then define the common subset that instrumentation must adhere to.

## Designing Portable Instrumentation

### 1. Define a common feature set

Before writing instrumentation, identify the capabilities adequately supported by every target backend:

- Basic counters and gauges.
- Timers or duration measurements with count and total time.
- Tags with finite value sets.
- Stable naming and unit conventions.
- Collection and rate calculation aligned with the registry's temporality.
- A distribution representation that satisfies common query needs.

This feature set forms the application's metrics contract. Advanced capabilities such as client-side percentiles, custom histograms, exemplars, or backend-specific queries should be treated as conditional extensions. Business code should not depend on extensions if switching backends without altering measurement semantics is a requirement.

### 2. Keep instrumentation close to business semantics

The following example records payment duration. The **payment_method** tag only accepts values from a controlled set of methods.

~~~java
Timer paymentTimer = Timer.builder("checkout.payment")
    .description("Payment processing duration")
    .tag("payment_method", paymentMethod)
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(100),
        Duration.ofMillis(300),
        Duration.ofSeconds(1)
    )
    .register(registry);

paymentTimer.record(() -> paymentGateway.charge(request));
~~~

This snippet shows how to declare a timer and instruct the registry to export a histogram with SLO thresholds. When applying this in a real system:

- **paymentMethod** must be validated or mapped to an allowed value before becoming a tag.
- All instances must use compatible distribution settings if data is aggregated.
- The target backend must support how the registry exports histograms and SLOs.
- If the backend does not support these distribution options, identify explicitly which statistics are still retained.

If the requirement is simply to measure total time and execution count, omit the histogram configuration to reduce series volume. Enable distributions only when dashboards or alerts genuinely require latency analysis.

### 3. Standardize tags and meter names

Shared tags can be added to the registry:

~~~java
registry.config().commonTags(
    "service", serviceName,
    "environment", environment
);
~~~

These values should come from deployment configuration and remain consistent across instances of the same service. Do not put request IDs, user IDs, IP addresses, or parameterized URLs into common tags.

Establish naming conventions based on measured quantity and unit, such as:

| Meter Name | Meaning | Unit or Interpretation |
|---|---|---|
| **checkout.payment** | Count and duration distribution of payment processing when using `Timer` | Time |
| **checkout.payment.failures** | Number of failed payments | Count |
| **checkout.queue.waiting** | Number of tasks currently waiting | Tasks |
| **checkout.request.payload** | Distribution of payload sizes | Bytes |

Exact names should follow project conventions. What matters is that a meter does not change its meaning merely because a backend or dashboard changes.

### 4. Place backend-specific configuration at the registry boundary

Backend configuration should reside in registry initialization, Spring Boot configuration, or deployment configuration. For example, the same business meter can be exported via a Prometheus registry in one environment and an OTLP registry in another.

**MeterFilter** and **NamingConvention** help adjust names, tags, or meter types at the registry boundary. This is the right place to handle backend differences. If a tag or naming style is needed solely for one backend, document it clearly as a backend-specific extension and keep business code free of it.

**CompositeMeterRegistry** can send the same measurement to multiple registries. This is helpful during phased migrations or temporary dual-export periods. However, composite simply distributes measurements to child registries; it does not make names, histograms, tags, temporality, or queries identical across backends. Each registry still applies its own translation rules.

### 5. Test both instrumentation and exported output

**SimpleMeterRegistry** is useful for testing meter-creation code without connecting to a real backend. You can verify that meters are registered, tags carry expected values, counters increment properly, and timers record counts and durations.

Example:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

Counter counter = Counter.builder("checkout.payment.failures")
    .register(registry);

counter.increment();

assertThat(registry.get("checkout.payment.failures")
    .counter()
    .count()).isEqualTo(1.0);
~~~

This test verifies instrumentation behavior at the Micrometer level. It does not prove that Prometheus, OTLP, or StatsD exporters produce identical data.

For critical backends, add tests at the export boundary. You can initialize the corresponding registry against a mock server and inspect sent payloads, transformed names and units, preserved tags, and histogram configuration. When switching backends, run the same suite of test scenarios and compare the meaning of output data rather than merely comparing meter counts.

## Evaluation Workflow When Changing Backends

A backend migration should go through the following steps:

1. **Inventory meters:** record the name, type, unit, tags, description, and operational purpose of each important meter.
2. **Identify query requirements:** list dashboards, alerts, SLOs, and queries depending on each meter.
3. **Map data models:** check how the new registry maps counters, gauges, timers, summaries, histograms, and tags.
4. **Map distributions:** confirm whether percentiles are calculated client-side or backend-side, and whether buckets/SLOs are compatible and aggregatable across instances.
5. **Assess cardinality:** calculate expected dimensions and tag values; eliminate unbounded tags.
6. **Check units and names:** verify naming conventions, suffixes, base units, and potential name collisions.
7. **Check collection and storage:** determine pull/push, collection interval, temporality, counter resets, retention, and downsampling.
8. **Run controlled parallel export:** if needed, use a composite registry or a dual-export phase to compare data under identical conditions.
9. **Migrate dashboards and alerts:** rewrite queries for the new backend model, then verify results on live data.
10. **Finalize the metrics contract:** update documentation on allowed names, units, tags, buckets, and limits for other services to follow.

When comparing two backends, use the same set of input events and the same time range. If data is collected at different intervals, or one side has already downsampled while the other still holds raw data, observed differences may come from the pipeline rather than the application.

## Common Mistakes

**Assuming the same API means the same data.** The same **Timer** can be exported as multiple data series or a single distribution structure. Inspect the registry's actual mapping.

**Using client-side percentiles and summing across instances.** Per-instance percentiles cannot be summed or averaged to yield an accurate system-wide percentile. Use aggregatable histograms if the backend supports them and configure uniform buckets.

**Putting unique identifiers into tags.** High-cardinality tags can dramatically increase time series counts, cost, and query latency. Use logs or traces for per-request identifying data.

**Inferring units from metric names.** A registry may rename metrics or convert units on export. Verify metadata and actual queries in the backend.

**Testing only with SimpleMeterRegistry.** This test validates meter creation logic, not the payload or semantics of the target backend.

**Migrating backends without migrating dashboards and alerts.** Query languages, rate calculations, histograms, and retention may differ. Old dashboards may still execute yet return wrong or meaningless results.

## Conclusion

Micrometer creates a unified instrumentation layer for Java applications and reduces business code's coupling to a specific metrics system. This abstraction cannot guarantee that every backend supports the same statistics or stores data with identical semantics.

To preserve portability, design an explicit metrics contract: meters with stable meaning, consistent names and units, cardinality-controlled tags, histograms suited to aggregation needs, and backend configuration placed at the registry boundary. When changing monitoring systems, test exported data, queries, dashboards, and alerts as part of the migration process.
