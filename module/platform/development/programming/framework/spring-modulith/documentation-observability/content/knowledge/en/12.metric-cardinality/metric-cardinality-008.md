# Choosing Aggregation Without Losing Important Information

## 1. Why Fewer Time Series Are Not Always Better Observability

In a Spring Boot application organized with **Spring Modulith**, application modules such as `ordering`, `payment`, and `notification` can emit domain events or be observed at API entry points. When exporting Micrometer metrics to Prometheus/Grafana, the number of *time series* easily grows by module, event type, deployment instance, environment, and custom business labels.

**Aggregation** means combining multiple series or observations to answer a question. It makes dashboards easier to read and queries generally lighter. However, careless aggregation can erase the exact data dimension needed to spot a failure: the `mobile` channel is failing, only one module is slow, or a specific event type is spiking abnormally.

For example, a dashboard shows **200 total checkout attempts** with a **77.5%** success rate. That figure hides that `web` achieved **95%**, whereas `mobile` only reached **60%**. If the on-call team only watches the aggregate total, they may miss an outage concentrated on mobile.

Therefore, the goal is neither “keep every label” nor “drop as many labels as possible,” but **keep the exact dimensions needed for operational decisions and drop dimensions that add no analytical value or cause excessive cardinality**.

This lesson belongs to the **Cardinality** chapter of `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`. The scope of the module is using Spring Modulith to document application module boundaries and observe interactions via Actuator, the module graph, event metrics, tracing, and context propagation. Within that picture, aggregation choices decide whether operational signals retain enough semantics to verify each module's behavior.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish metric name, label, time series, cardinality, and aggregation.
2. Choose which labels to preserve for each question, especially `module.identifier`, event type, `channel`, `result`, and `environment`.
3. Use `sum by (...)` and `sum without (...)` in PromQL without accidentally mixing groups with different meanings.
4. Compute rates, error ratios, and average latency from proper numerators/denominators, avoiding averages of pre-aggregated ratios.
5. Aggregate histograms properly when calculating p95, avoiding averaging quantiles.
6. Control cardinality **right at instrumentation**, rather than merely hiding labels on dashboards.
7. Cross-check metrics with the module graph, traces, and event processing outcomes to avoid over-interpreting metrics.

## 2. Foundational Concepts

### 2.1. Meter, Label Set, and Time Series

Micrometer registers meters such as `Counter`, `Timer`, and `Gauge` in `MeterRegistry`. When exported to a Prometheus-style backend, **the metric name combined with the set of labels and label values** identifies a time series.

*Illustrative* example:

~~~text
module_events_published_total{
  module_identifier="ordering",
  module_event_type="OrderPlaced",
  instance="shop-1"
}

module_events_published_total{
  module_identifier="ordering",
  module_event_type="OrderPlaced",
  instance="shop-2"
}
~~~

Both lines have the same metric name and event type, yet they are two distinct series because `instance` differs. The Prometheus naming here is **assumed based on exporter normalization**; inspect actual text at `/actuator/prometheus` because naming rules and dot-to-underscore conversions vary by version.

In Spring Modulith, the aggregate domain event counter has the Micrometer name `module.events.published` and baseline tags:

- `module.identifier`: identifier of the publishing module.
- `module.name`: display name of the module.
- `module.event.type`: event type.

Per-event-type counters are named `module.events.published.$moduleIdentifier.$simpleEventTypeName`; Spring Modulith lets you use `ModulithEventMetricsCustomizer` to attach business tags to those dedicated counters.

**Note:** the “published” counter counts instrumented domain event publications; it is **not** a default metric of how many listeners succeeded. If dashboards need to distinguish listener success/failure, the application must emit a dedicated processing-outcome signal.

### 2.2. Cardinality Is the Number of Label Combinations That Can Arise

Suppose a metric is broken down by:

| Label | Value Count in Example |
| --- | ---: |
| `module_identifier` | 4 |
| `module_event_type` | 8 |
| `channel` | 3 |
| `environment` | 2 |
| `instance` | 4 |

If all combinations have data, one metric name can produce up to:

\[
4 \times 8 \times 3 \times 2 \times 4 = 768\ \text{time series}
\]

This is an **illustrative upper bound**, because not every module emits all eight event types and not every event has a `channel`. With classic histograms, each label combination also creates multiple series for buckets, `_sum`, and `_count`; for example, with eight exported `_bucket` series (including the `+Inf` bucket) plus `_sum` and `_count`, the ceiling reaches around **7,680 series** for 768 combinations.

More severe explosions happen when adding a label that is nearly **unique per transaction**, such as `orderId`, `customerId`, or `traceId`. Series counts can then grow with users or requests rather than being bounded by a finite taxonomy.

### 2.3. Aggregation Does Not Erase Cost Already Incurred at the Source

Suppose an application emits 100,000 series carrying an `orderId` label, and a dashboard uses `sum(...)` to display just one total line. Prometheus still has to **ingest, store, and process those raw series** according to system policies. Querying fewer lines **does not fix high-cardinality instrumentation**.

Thus, the problem must be solved at two layers:

1. **Instrument properly:** emit only bounded tags into metrics; place high-cardinality identifiers in logs/traces under proper data policies.
2. **Aggregate properly:** preserve necessary labels in queries and recording rules so incidents are never masked.

## 3. Aggregation Must Start from the Question, Not from `sum()`

Before writing PromQL, state the question in business terms. Examples:

| Operational Question | Labels to Keep | Can Drop When Appropriate |
| --- | --- | --- |
| Total domain events app-wide in 5 minutes? | Potentially none; **must state explicitly this is only total publications**. | `module_identifier`, event type, `instance`. |
| Which module emits the most events? | `module_identifier`. | `instance`, pod; can merge event types if total volume is intended. |
| Is `OrderPlaced` spiking unusually compared to `OrderCancelled`? | `module_identifier` and `module_event_type`. | `instance`; do not merge event types. |
| Are mobile `OrderPlaced` events dropping? | `channel` on the **dedicated OrderPlaced counter**, optionally keeping `region`. | `instance`, pod; do not drop `channel`. |
| Failure rate of checkout per channel? | `channel` and `result` in raw data; final result keeps `channel`. | `instance`, while keeping numerator/denominator aligned. |
| P95 latency of the payment module by region? | `module_identifier`, `region`, and `le` bucket before `histogram_quantile`. | `instance`, pod; do not drop `le` early. |
| Is production failing or only staging? | `environment` (or filter explicitly `environment="prod"`). | `instance` within one environment. |

**A helpful rule of thumb:** every dropped label must answer “if these two groups differed, would I need to know in order to act?” If yes, do not aggregate away that label on the chart driving that decision.

## 4. Example: Total Success Masks Mobile Failures

Suppose the `checkout` team records a **custom business metric** `checkout.attempts` with `channel` and `result`. This is **not** Spring Modulith's default `module.events.published` metric. In a five-minute window, attempts recorded are:

| Channel | Success | Failed | Total Attempts | Success Rate |
| --- | ---: | ---: | ---: | ---: |
| WEB | 95 | 5 | 100 | 95% |
| MOBILE | 60 | 40 | 100 | 60% |
| **Total** | **155** | **45** | **200** | **77.5%** |

If you only run:

~~~promql
sum(increase(checkout_attempts_total[5m]))
~~~

you get total checkout attempts, yet **lose the outcome and channel dimensions**. A single total cannot reveal success rates or which area needs attention.

With the same data, preserving `channel` and `result`:

~~~promql
sum by (channel, result) (
  increase(checkout_attempts_total[5m])
)
~~~

This yields four groups instead of one. From there, compute failure rate per channel:

~~~promql
sum by (channel) (
  rate(checkout_attempts_total{result="failed"}[5m])
)
/
sum by (channel) (
  rate(checkout_attempts_total[5m])
)
~~~

When both states appear as in the table, results will be near **5%** for WEB and **40%** for MOBILE. If a dashboard only displays the overall **22.5%** error rate, on-call engineers miss that mobile is bearing the brunt of the outage.

To apply this accurately, both numerator and denominator must cover **the same attempt set, time window, and environment filter**. If events can arrive late or one transaction can retry multiple times, do not use `OrderCancelled/OrderPlaced` as a substitute “failure rate” without clearly defining populations and semantics.

### 4.1. Compute Ratios from Numerator and Denominator, Never Average Ratios

In the table above, the unweighted average of 95% and 60% equals 77.5%, matching the overall ratio **only by coincidence** because both channels had 100 attempts. If WEB had 900 attempts and MOBILE had 100 attempts, the unweighted average of the two rates would still be 77.5%, whereas the true overall success rate is:

\[
\frac{900\times 0{,}95 + 100\times 0{,}60}{900+100}
=\frac{915}{1000}=91{,}5\%.
\]

Therefore, the proper formula for aggregating rates/ratios is:

\[
\text{Overall rate}=\frac{\sum \text{matching outcomes}}{\sum \text{total eligible trials}},
\]

not `avg(percentage_of_each_instance)` or a simple average of group percentages.

## 5. `by` and `without` in PromQL

Prometheus supports aggregation with the syntax:

~~~promql
sum by (label_a, label_b) (expression)
sum without (label_c, label_d) (expression)
~~~

- **`by (...)`:** keeps only the listed labels; all other labels are dropped from the result.
- **`without (...)`:** drops the listed labels and keeps all others.

These two options express different intents and are not equivalent in every situation.

### 5.1. When to Use `by`

Suppose Spring Modulith's aggregate counter is exported to Prometheus as `module_events_published_total` with dots converted to underscores in labels (**assumed** for illustration):

~~~promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[5m])
)
~~~

Meaning: total event emission rate across all instances, **preserving** module and event type. This lets you view `ordering/OrderPlaced`, `ordering/OrderCancelled`, and other modules' events separately.

In the same scenario, the query:

~~~promql
sum(rate(module_events_published_total[5m]))
~~~

merges **all modules and all event types into a single total**. It answers “what is the overall publication volume?” but cannot answer “which event caused the sudden spike?”

### 5.2. When to Use `without`

Sometimes the goal is only collapsing instances/replicas **without discarding other dimensions** present in the data:

~~~promql
sum without (instance, pod) (
  rate(module_events_published_total[5m])
)
~~~

This query retains every label other than `instance` and `pod`, including module, event type, environment, or region if they exist on the series.

On the flip side, if instrumentation unexpectedly introduces a new label, `without` will **keep the new label too**, potentially causing dashboards or recording rules to output more series than intended. When you want a strict data contract for a dashboard, `by` with an explicit label list is easier to control.

For long-lived recording rules, Prometheus best practices also suggest considering `without` to retain other useful labels while dropping only the dimensions being aggregated. The final choice should follow the rule's goal and governed label set.

### 5.3. Narrow Scope Explicitly Before Aggregating

If metrics carry `environment` or `region`, aggregating across all environments rarely makes sense:

~~~promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total{environment="prod"}[5m])
)
~~~

Or keep region when isolating a single-region incident:

~~~promql
sum by (region, module_identifier, module_event_type) (
  rate(module_events_published_total{environment="prod"}[5m])
)
~~~

**`environment` and `region` are illustrative labels supplied by deployment infrastructure**, not an assertion that Spring Modulith attaches them automatically. If a label does not exist, a query filtering on it will return no data.

## 6. Aggregation Specifics for Spring Modulith Domain Event Counters

### 6.1. Keep Event Type When the Goal Is Diagnostics

Spring Modulith provides the Micrometer counters:

~~~text
module.events.published
module.events.published.$moduleIdentifier.$simpleEventTypeName
~~~

On the aggregate counter, `module.event.type` is a **key dimension** when distinguishing emitted events. Merging `OrderPlaced` and `OrderCancelled` into a single “ordering events” total can hide a surge in cancellations even while total event volume stays nearly flat.

Example publication counts over five minutes:

| `ordering` Event Type | Before Change | After Change |
| --- | ---: | ---: |
| `OrderPlaced` | 100 | 80 |
| `OrderCancelled` | 10 | 30 |
| **Total** | **110** | **110** |

Keeping only `module_identifier=ordering` and dropping event type shows **110 → 110**, looking completely flat. Yet the share of cancellation events jumped dramatically—a clear signal to investigate. Note that this table only reflects **event publication counts** and is not enough on its own to compute the percentage of cancelled orders because emission timing and populations may differ.

Keep **at least two views** when needed: module-level totals for capacity, and module/event-type breakdowns to spot traffic-mix shifts.

### 6.2. Keep Channel on Per-Event Counters; Do Not Assume Tags on the Aggregate Counter

Spring Modulith lets you enrich **a specific domain event type's counter** with `ModulithEventMetricsCustomizer`. For example, `OrderPlaced` has a `channel` enum accepting `WEB`, `MOBILE`, or `POS`:

~~~java
package com.example.shop;

import java.util.Locale;
import com.example.shop.ordering.OrderPlaced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration(proxyBeanMethods = false)
public class EventMetricConfiguration {

    @Bean
    ModulithEventMetricsCustomizer eventMetricsCustomizer() {
        return metrics -> metrics.customize(
            OrderPlaced.class,
            (event, builder) -> builder.tags(
                "channel",
                event.channel().name().toLowerCase(Locale.ROOT)
            )
        );
    }
}
~~~

This snippet assumes `OrderPlaced` has a `channel()` method returning an enum with a fixed value set. The application must declare `spring-modulith-observability-api` in compile scope and include an observability runtime such as `spring-modulith-starter-insight` at a compatible version.

Key reminder: this customizer enriches the **per-event counter**. **Do not assume** the `channel` tag also appears on `module.events.published`, unless your project's own metrics infrastructure adds it via another mechanism.

If the exporter emits `module_events_published_ordering_OrderPlaced_total` for the dedicated counter (purely an **example name**), the query could be:

~~~promql
sum by (channel) (
  rate(module_events_published_ordering_OrderPlaced_total[5m])
)
~~~

Before building dashboards, verify actual Prometheus names and label values at `/actuator/prometheus`. If the exporter alters casing, dots, or suffixes, update the query to match exported data; **do not copy example names without verifying**.

### 6.3. Do Not Merge Metrics with Different Semantics

`module.events.published` and a business metric `checkout.attempts` do not share the same unit of meaning: one counts publications, the other counts attempts. Never sum them into “total activity,” and never use publications as the denominator for listener success rate without a clear business contract.

Similarly, an event may be published multiple times, and listeners may retry or run post-commit at different times. To measure **listener failure rates**, define a dedicated outcome metric inside the listener or read appropriate data from the Event Publication Registry rather than assuming `published - processed = lost`.

## 7. Compute Counter Rates Before Aggregating Across Instances

Micrometer counters normally increase monotonically but reset when an instance restarts. A naive query like:

~~~promql
sum(checkout_attempts_total)
~~~

shows cumulative totals at query time, yet cannot accurately answer “how many attempts per second over the last five minutes?” and can mislead readers when pods scale or restart.

To measure rate, use:

~~~promql
sum by (channel) (
  rate(checkout_attempts_total[5m])
)
~~~

`rate()` computes the per-second growth of **each counter series** within the window and handles counter resets per Prometheus semantics. Then `sum by(channel)` aggregates instances for each channel. **Always apply `rate` first and then `sum`**, never sum raw counters across multiple pods before handling resets.

If you need approximate counts over a window rather than per-second rate, `increase(...[5m])` can fit. Values from `rate` or `increase` rely on scrape samples and extrapolation, so they are not necessarily integers even when a counter increments by whole units.

### 7.1. Window Size Changes Signal Meaning

- `rate(...[1m])` reacts quickly to short spikes, yet is noisy under low traffic or sparse scrape intervals.
- `rate(...[5m])` balances stability and responsiveness.
- `rate(...[30m])` is smoother, yet can mask newly started or brief incidents.

There is no single optimal window for every case. For fast-reacting alerts, choose a window with enough samples to avoid noise. For long-term reporting, larger windows or verified recording rules work well.

## 8. Aggregating Latency: Preserve Weights and Histograms

Beyond event counters, Spring Modulith emits **module-entry observations/spans** when instrumented module API calls occur. When metric handlers and timers/histograms are configured, they can supply latency data. Below we use a **hypothetical metric name** `module_entry_duration_seconds` to illustrate PromQL; **this does not claim it is Spring Modulith's default metric name**.

### 8.1. Average Latency Must Be Computed as Sum / Count

With a timer providing:

~~~text
module_entry_duration_seconds_sum
module_entry_duration_seconds_count
~~~

average latency per module over a five-minute window is computed as:

~~~promql
sum by (module_identifier) (
  rate(module_entry_duration_seconds_sum[5m])
)
/
sum by (module_identifier) (
  rate(module_entry_duration_seconds_count[5m])
)
~~~

**Semantically sound:** sum total duration across all calls and divide by total call count. Never take a plain average of `avg_duration_per_instance`.

For example, instance A processes 1,000 requests averaging 0.1 s; instance B processes 10 requests averaging 1.0 s. The unweighted mean across both instances is 0.55 s, whereas the true mean latency across all requests is:

\[
\frac{1000 \times 0{,}1 + 10 \times 1{,}0}{1000+10}
=\frac{110}{1010}\approx 0{,}109\ \text{seconds}.
\]

Putting 0.55 s on a dashboard makes the system look more than five times slower than reality due to bad aggregation.

### 8.2. P95 Must Preserve the `le` Bucket When Using Classic Histograms

When classic histograms are genuinely enabled and the exporter emits `_bucket` series, compute p95 per module as:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, module_identifier) (
    rate(module_entry_duration_seconds_bucket[5m])
  )
)
~~~

The `le` label represents each bucket's upper bound. **Never drop `le` before calling `histogram_quantile`**, because the function needs the bucket distribution to estimate quantiles.

If you also want to preserve region to catch a single slow region:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, module_identifier, region) (
    rate(module_entry_duration_seconds_bucket[5m])
  )
)
~~~

When using **native histograms**, the formula differs and does not necessarily use an `le` label; use Prometheus syntax matching your actual data format. Never take `avg` of p95s across instances or modules to create a “system-wide p95”: **the average of quantiles is not the quantile of the combined set**.

### 8.3. Why Overall Averages Can Hide Outliers

Even a properly weighted mean can hide tail latency. The payment module might handle most requests in 50 ms while 5% take 3 seconds due to one gateway; p95 or p99 helps uncover slow-tail experiences.

At the same time, **not every default observation exports classic histogram buckets**. To query `_bucket`, ensure timers/distributions are configured to publish histograms in Micrometer or your registry. Without buckets, the example query cannot compute p95.

## 9. Rules for Choosing Labels That Are Detailed Yet Safe

### 9.1. Classifying Labels by Need

| Label | Recommendation | Reason |
| --- | --- | --- |
| `module_identifier` | Keep for module-level dashboards/troubleshooting. | Aligns with architectural boundaries recognized by Spring Modulith. |
| `module_event_type` | Keep when distinguishing publication types. | Avoids mixing order-placed, cancelled, or error events. |
| finite enum `channel` | Keep if questions depend on WEB/MOBILE/POS. | Easy per-channel issue spotting, small value count. |
| finite enum `result` | Keep on metrics with clear processing outcomes. | Enables accurate success/error ratios. |
| `environment` | Filter or retain explicitly. | Avoids mixing production with staging. |
| `region` | Keep for regional incidents or SLOs. | Prevents hiding localized failures. |
| `instance`, `pod` | Can aggregate on overview charts; keep on pod debug charts. | Not every overview chart needs per-pod detail. |
| `orderId`, `customerId`, `traceId` | **Do not use as metric tags.** | High cardinality and privacy risk. |
| `rawUrl` with dynamic parameters | **Do not use directly.** | Creates series per ID; use route templates. |

Labels kept on overview charts **do not all have to be created at application instrumentation**. If a dimension is already attached by infrastructure/resource labels like `region`, do not duplicate it needlessly; govern each label's name and source consistently.

### 9.2. Bound Value Domains in the Application

For `channel`, use an enum or normalize to a managed value set:

~~~java
enum SalesChannel {
    WEB, MOBILE, POS, OTHER
}
~~~

Do not pass arbitrary user-supplied strings straight into a metric tag. If a client sends `channel="my-custom-channel-12345"`, series creation for every arbitrary value may never stop.

To bucket unknown values, map them to `OTHER` and record details in access-controlled logs. Mapping to `OTHER` is also an **intentional information-loss decision**: ensure `OTHER` does not obscure a major trend, e.g., monitor the share of `OTHER` and update the enum when a new group becomes significant.

### 9.3. Guardrail Tools Do Not Replace Metric Design

Micrometer offers `HighCardinalityTagsDetector` and `MeterFilter` to detect or cap meter/tag counts depending on version. They work well as guardrails, yet **blocking new meters** can cause missing data. Do not rely on `MeterFilter` to “fix” metrics carrying unique IDs; fix the instrumentation site and assess impact if blocking occurs.

If a metric already emits hundreds of thousands of series, merely adding `sum without(orderId)` in a query will not protect application memory or the metrics backend. Fix the emission source or managed ingestion rules.

## 10. Preserving Needed Information at Each Dashboard Tier

A well-structured dashboard typically offers **multiple levels of aggregation** instead of a single chart:

~~~mermaid
flowchart TB
    S["Meters by module / event type / channel / result / instance"]
    A["Overall activity: rate per application"]
    B["Module detail: rate by module and event type"]
    C["Business detail: rate by channel/result"]
    D["Deep investigation: region, instance, traces, and logs"]
    S --> A
    S --> B
    S --> C
    B --> D
    C --> D
~~~

| Tier | Purpose | Aggregation Hint |
| --- | --- | --- |
| **Overview** | Overall app load—are there sudden spikes? | Aggregate instances; may merge module/event if only total matters. |
| **By module** | Which module is under load or slow? | Keep `module_identifier`. |
| **By event** | Which event type is fluctuating? | Keep `module_identifier` and `module_event_type`. |
| **By business outcome** | Which channel and outcome type are impacted? | Keep `channel` and `result` on dedicated metrics. |
| **Incident drilldown** | Are errors concentrated in a specific region/pod? | Keep `region`, optionally drill into `instance`/`pod`; link traces/logs. |

**Do not overwrite raw metrics too early with an overly aggregated recording rule** if you still need module or event-type breakdowns. Store multi-level recording rules aligned with retention/cost policies. A recording rule holding only totals cannot “reconstruct” dimensions it already dropped.

### 10.1. Distinguish Query-Time Information Loss from Instrumentation Loss

- If the source **still has the `channel` tag** while a query summed it away, fix the query or add another panel.
- If instrumentation **never recorded `channel`**, historical queries cannot recover it; add proper instrumentation and wait for new data.
- If the backend **dropped the label or retained only a recording rule**, that detail no longer exists in retained data.
- If only a **publication counter** exists, you cannot infer successful event handling unless outcomes are instrumented or read from another reliable source.

## 11. Verifying in Spring Boot + Spring Modulith

### 11.1. Minimal Setup for Observability

Gradle Kotlin DSL example for a project already using a compatible BOM:

~~~kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
    implementation("org.springframework.modulith:spring-modulith-observability-api")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

`observability-api` is only needed in compile scope when source code explicitly uses APIs such as `ModulithEventMetricsCustomizer`. The Insight starter provides Actuator and runtime instrumentation; the Prometheus registry is needed when exporting Prometheus format.

Example `application.yml` in development:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus,modulith"
~~~

In production, expose management endpoints only to authorized callers via access controls, Spring Security, and network policies. `/actuator/modulith` exposes architecture and must not be left public.

### 11.2. Collecting Actual Meters and Labels

After startup and publishing a few domain events:

~~~bash
# List meters by Micrometer name.
curl -s http://localhost:8080/actuator/metrics

# Inspect aggregate publication metric and availableTags.
curl -s http://localhost:8080/actuator/metrics/module.events.published

# Filter for a specific module and event type.
curl -s "http://localhost:8080/actuator/metrics/module.events.published?tag=module.identifier:ordering"

# Inspect actual exported names and labels.
curl -s http://localhost:8080/actuator/prometheus
~~~

First confirm **actual meter names and `availableTags`**, then write PromQL queries. Metric names in Actuator `/metrics` can differ from `/prometheus`. Also, do not expect event counters to appear before any domain event has been published and the meter registered.

### 11.3. Aggregation Verification Checklist

1. Clarify the business question and expected action when thresholds trip.
2. Verify the **unit of measurement**: event publications, checkout attempts, successes, processing seconds, or latency buckets.
3. Inspect actual labels on each metric; do not assume `channel` exists on Spring Modulith's aggregate counter.
4. Decide **mandatory labels to preserve**: module, event type, result, channel, region, or environment per the question.
5. Decide whether to aggregate instances/pods; keep a separate drill-down query if per-pod debugging is needed.
6. For counters, apply `rate`/`increase` before aggregating across replicas; account for resets and window size.
7. For ratios, compute **sum of numerators / sum of denominators**; handle zero-denominator or absent-series cases.
8. For latency, compute averages via total `_sum`/`_count`; compute p95 via properly formatted histograms rather than averaging p95s.
9. Compare totals against subgroups to catch bad subgroups masked by aggregates.
10. Audit cardinality per meter name and validate new tags before rollout.

## 12. Common Pitfalls in Aggregation

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| Total events stay flat during an anomaly | Dropped `module_event_type` or `module_identifier` too early. | Keep event type and module on diagnostic charts. |
| Mobile fails heavily yet dashboard barely moves | Viewing only overall rate without `channel`. | Compute ratio by `channel` using aligned numerators/denominators. |
| Dashboard shows sharp rate drops on pod restarts | Reading raw counters or summing before handling resets. | Apply `rate(counter[window])` per series before `sum`. |
| Empty data after filtering `environment="prod"` | Source lacks `environment` label, or name/value differs. | Inspect actual labels and how the exporter attaches resource labels. |
| Per-event query lacks `channel` | Tag was only added to the dedicated counter, queried aggregate counter by mistake. | Check the per-event meter and customizer configuration. |
| Overall `avg` latency is noticeably skewed | Averaging per-instance averages across unequal traffic. | Use `sum(rate(_sum)) / sum(rate(_count))`. |
| P95 yields strange results | Averaging p95s, missing `le` bucket, or histograms not enabled. | Check histogram format and use `histogram_quantile` properly. |
| Overview dashboard has few series yet backend burns memory | Source metric carries per-transaction ID labels. | Fix instrumentation and ingestion rules; query-time aggregation never deletes raw series. |
| Error rate turns into `NaN` or missing data | Zero denominator, absent series, or mismatched filters on numerator/denominator. | Check both sides and zero-traffic cases; never treat absent as “0 errors.” |
| Numbers disagree with logs/traces | Different sources, time windows, sampling, retries, or transaction phases. | Reconcile metric semantics, instrumentation, and business correlation keys. |

## 13. Practice Exercises

### Exercise 1 — Choose the Right Aggregation Level

Using the example data in Section 4, design two charts: (a) total app-wide checkout attempts; (b) failure rate per channel. Explain why both charts are useful and why chart (a) alone fails to catch the mobile incident.

### Exercise 2 — Spot Changes Masked by Totals

Using the `OrderPlaced/OrderCancelled` table in Section 6.1, show that total publications for ordering remained unchanged. Then preserve event type to spot which event increased. Explain why you **must not** call `OrderCancelled/OrderPlaced` the true order cancellation rate without a unified business contract.

### Exercise 3 — Distinguish `by` and `without`

Given hypothetical labels `module_identifier`, `module_event_type`, `instance`, and `region`, compare:

~~~promql
sum by (module_identifier, module_event_type) (rate(module_events_published_total[5m]))

sum without (instance) (rate(module_events_published_total[5m]))
~~~

Which one keeps `region` in the output? If a single region fails, which dashboard should keep that label?

### Exercise 4 — Compute Weighted Averages

Use Section 8.1's data where instance A handles 1,000 requests averaging 0.1 s and B handles 10 requests averaging 1.0 s. Calculate total duration, request count, and true average latency yourself. Explain why `avg(0.1, 1.0)` is semantically wrong.

### Exercise 5 — Select Tags and Verify Cardinality

Design tags for `OrderPlaced` using `channel` and a two-value `priority`. Estimate combinations for 3 channels and 2 priorities before multiplying by instance count. Then suppose `orderId` is added: explain why querying `sum by(channel)` does not eliminate metric emission costs at the source.

### Exercise 6 — Real-World Observation

If you have a test app, add `spring-modulith-starter-insight` and `micrometer-registry-prometheus`, and emit a few events. Inspect `/actuator/metrics` and `/actuator/prometheus`, verify how your exporter names labels, and only then write queries tailored to your actual data. Avoid public endpoints or real customer data in exercises.

### Self-Check Questions

**Question 1.** Why can `sum(rate(...))` mask an outage in a single module?

**Answer:** It collapses classification dimensions like module and event type. Growth in one group can be offset by decline in another.

**Question 2.** When should you use `sum without(instance, pod)` instead of `sum by(module_identifier)`?

**Answer:** When you want to collapse only replica/pod dimensions while preserving other labels like event type or region; watch out for unexpected new labels increasing result series.

**Question 3.** Why should `orderId` not be a metric tag even if the final dashboard aggregates by channel?

**Answer:** Meters and the backend still have to process each individual series at the source; query-time aggregation does not remove emitted cardinality.

**Question 4.** Does the `module.events.published` counter tell you whether a listener successfully sent an email?

**Answer:** No. It reflects instrumented event publications; you need listener outcome metrics, logs/traces, or publication status.

**Question 5.** What is the right formula to combine success rates across multiple instances?

**Answer:** Total successes divided by total attempts across the same population and window, never an unweighted mean of per-instance rates.

**Question 6.** When computing p95 from a classic histogram, which label must be kept before calling `histogram_quantile`?

**Answer:** The `le` label along with any dimensions you want to preserve such as module or region; you cannot compute a combined p95 by averaging per-instance p95s.

## 14. References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): event counters, module/event-type tags, `ModulithEventMetricsCustomizer`, and module-entry observations.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): low/high cardinality in observations and converting metadata into metrics.
- [Micrometer — High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html): cardinality risks, detection, and limiting mechanisms.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): interpreting counters and rates instead of raw cumulative totals.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum`, `by`, `without`, and aggregation semantics.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, and `histogram_quantile`.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): aggregating histograms and why quantiles cannot be averaged.
- [Prometheus — Recording rules](https://prometheus.io/docs/practices/rules/): naming rules, aggregating ratios via numerators/denominators, and choosing preserved labels.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer registries and reading metrics via Actuator.

**Takeaway:** good aggregation **reduces chart clutter while preserving the information needed to act**. With Spring Modulith, generally preserve module and event type when diagnosing publications; preserve channel/result when analyzing business quality; preserve `le` when computing p95 on classic histograms; and only collapse instance/pod when per-replica debugging isn't needed. Most importantly, design metrics with bounded tags at the source: `sum` in a dashboard cannot fix high cardinality created at emission time.
