# Mapping Metric Names and Tags from Micrometer to Prometheus Format

In a Java/Spring Boot application, a developer might register a meter named `checkout.payment.duration` with tag `operation=charge`. Yet when Prometheus scrapes `/actuator/prometheus`, it sees series like `checkout_payment_duration_seconds_count{operation="charge"}`, `checkout_payment_duration_seconds_sum{operation="charge"}`, and `checkout_payment_duration_seconds_bucket{operation="charge",le="0.3"}`. These are **not three independent meters** in code: they are time series exported from a single Micrometer `Timer` following Prometheus conventions.

Confusing **original meter names**, **converted time-series names**, **Micrometer tags**, and **labels added by Prometheus during scraping** leads operators to write broken PromQL, misconfigure histograms, create colliding metric names, or misjudge cardinality.

This lesson belongs to the **Java and Spring Boot** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. From an operational perspective covering scraping/discovery/relabeling, PromQL, recording/alerting rules, Grafana, and TSDB, we trace a meter's journey from **Micrometer API → registry → Prometheus exposition → target labels → time series**, while highlighting behaviors that depend on Spring Boot, Micrometer, and Prometheus Java Client versions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain Micrometer `Meter.Id`, `NamingConvention`, and why `dot.notation` names in Java become `snake_case` Prometheus metric names.
2. Map `tag key/value` pairs to Prometheus `label name/value` pairs and distinguish application tags from scraper `job`/`instance` labels.
3. Recognize how `Counter`, `Gauge`, `Timer`, and `DistributionSummary` export with `_total`, `_count`, `_sum`, `_max`, `_bucket`, `_seconds`, or unit suffixes.
4. Explain why one meter name can generate multiple series and why two different meter names can **collide** after normalization.
5. Configure Spring Boot Actuator, common tags, histograms/SLOs, and `MeterFilter`; design bounded tags and avoid raw URLs/user IDs.
6. Verify mappings using `/actuator/metrics`, `/actuator/prometheus`, `/api/v1/targets`, and PromQL.
7. Diagnose empty queries, wrong names/suffixes, missing labels, histograms lacking buckets, colliding series names, or abnormal cardinality growth.

## 2. The Full Pipeline from Java to PromQL

```mermaid
flowchart LR
    APP["Java code / Spring Observations<br/>meter + tags"] --> REG["Micrometer MeterRegistry<br/>Meter.Id + Filters"]
    REG --> NC["Prometheus naming convention<br/>name, base unit, suffixes"]
    NC --> EP["Spring Actuator<br/>GET /actuator/prometheus"]
    EP --> SCR["Prometheus scrape<br/>target labels + metric relabel"]
    SCR --> TSDB["TSDB<br/>metric name + labelset"]
    TSDB --> QUERY["PromQL / rules / Grafana"]
```

Three naming layers are easily confused:

| Layer | Example | Who Determines It? |
|---|---|---|
| **Micrometer meter name** | `checkout.payment.duration` | Java code, Spring instrumentation, or `MeterFilter` |
| **Prometheus metric/series name** | `checkout_payment_duration_seconds_count` | `PrometheusMeterRegistry`, meter type, unit, exposition format, and version |
| **Prometheus label name** | `operation="charge"`, `job="checkout"`, `instance="10.0.0.5:8080"` | Converted Micrometer tags; Prometheus adds target labels during scrape |

**Key rule:** to Prometheus, every time series is identified by **metric name plus its complete label set**. Two samples with the same name but different labels belong to different series; a single Micrometer meter can generate thousands of series if tag values are uncontrolled.

### Meter, Measurement, and Series Are Three Distinct Things

- **Meter:** the Micrometer object registered in `MeterRegistry`, carrying a `Meter.Id` with name, tags, base unit, description, and type.
- **Measurement:** a numeric reading Micrometer records from a Counter, Gauge, Timer, Summary, etc.
- **Series:** the converted Prometheus name **plus** labelset, e.g., `checkout_payments_total{result="success"}`.

There is no mandatory **1 meter = 1 Prometheus series** relationship. Timers and histograms commonly emit multiple series for their components.

## 3. NamingConvention: Dots Become snake_case

Micrometer recommends **lowercase, dot-separated meter names** so they can export cleanly to different backends using each backend's naming convention:

```java
registry.counter("checkout.payments", "result", "success");
registry.timer("checkout.payment.duration", "operation", "charge");
```

With the Prometheus registry, naming conventions typically translate:

| Micrometer Meter Name | Prometheus Base Name | Notes |
|---|---|---|
| `checkout.payments` | `checkout_payments` | Counters can get `_total` appended |
| `checkout.queue.depth` | `checkout_queue_depth` | Gauges do not get `_total` |
| `checkout.payment.duration` | `checkout_payment_duration` | Timers export in seconds with component suffixes |
| `checkout.payload` with `baseUnit("bytes")` | `checkout_payload_bytes` | DistributionSummary/Counter can append appropriate unit suffixes |
| `jvm.memory.used` | Typically `jvm_memory_used_bytes` | Depends on `baseUnit` and JVM instrumentation |
| `http.server.requests` | Converted Prometheus name can vary by instrumentation/version | **Never guess PromQL names from Java strings without inspecting a scrape** |

Specifically for HTTP server auto-instrumentation, some Micrometer/Spring Boot versions emit `http_server_requests_seconds_count`, while newer naming/semantic conventions can produce names containing `_duration_seconds`. Code names and Prometheus names also depend on **meter conventions** and the active registry. Use `/actuator/prometheus` to confirm **actual names on your running version** rather than treating an online example as a permanent contract.

### 3.1. NamingConvention Is More Than Replacing Dots

Prometheus enforces rules on metric and label names; the registry may strip or convert invalid characters, normalize names per backend, append unit suffixes, and apply Counter/Timer rules. Therefore:

- `checkout.payment.duration` is not the name PromQL normally queries directly.
- `checkout.payment.duration` and `checkout_payment_duration` can **collide** after normalization if registered as two separate meters.
- Handling of letter case, colons (`:`), dots, or Unicode characters depends on both Prometheus conventions and the Prometheus Java Client version. Do not assume character replacement follows a single regex across all versions.
- Stick to lowercase dot-separated base meter names, stable label keys, and explicit units to minimize collisions.

### 3.2. Do Not Manually Append Prometheus Suffixes to Java Names

Suppose:

```java
registry.counter("checkout.payments").increment();
registry.counter("checkout.payments.total").increment();
```

One might expect `checkout_payments_total` and `checkout_payments_total_total`. **Do not assume that.** Prometheus Java Client 1.x reserves suffixes such as `_total`, `_bucket`, `_info`, and `_created`; names are normalized/stripped of suffixes before forming a metric family. Two differently named meters can map to the exact same Prometheus name.

In **Micrometer 1.17+**, distinct names that collide in the Prometheus registry may be rejected at registration with a warning; older versions could silently overwrite or drop a meter. Duplicate-label scrape errors can also occur if two meter types emit the same series. **Never "fix" this by reordering meter registrations**: change the names, meter types, units, or tags so they do not map to the same exported name.

Another notable change: starting with Micrometer 1.16 and Prometheus Java Client 1.4.x, colons (`:`) are no longer normalized to `_` in certain cases as before. If your system uses special characters in names, **re-verify output after upgrading** and prefer simple names to avoid unintended migrations.

## 4. Micrometer Tags Become Prometheus Labels

In Micrometer, `Tags` or `Tag.of(key, value)` describe analytical dimensions. For example:

```java
Counter success = Counter.builder("checkout.payments")
    .tag("result", "success")
    .tag("customer.tier", "business")
    .register(registry);

success.increment();
```

Corresponding Prometheus output (illustrative for a registry using standard naming conventions):

```text
# HELP checkout_payments_total ...
# TYPE checkout_payments_total counter
checkout_payments_total{result="success",customer_tier="business"} 1
```

The **tag value** `business` stays as the label value; the **tag key** `customer.tier` may normalize to `customer_tier`. Do not confuse a value like `success` with a metric name suffix. To Prometheus, `result="success"` and `result="error"` are **two different series**, yet part of the same metric family.

### 4.1. Distinguishing Application Labels from Prometheus Labels

An application might export:

```text
checkout_payments_total{result="success",customer_tier="business"} 120
```

Once Prometheus scrapes the target, the series in local TSDB may become:

```text
checkout_payments_total{
  result="success",
  customer_tier="business",
  job="checkout-api",
  instance="10.10.0.8:8080",
  environment="production"
}
```

`result`/`customer_tier` come from **Micrometer**. `job`/`instance` usually come from **Prometheus target config/discovery**. `environment` may come from `static_configs.labels`, target relabeling, or a Micrometer common tag depending on architecture; track the source to avoid conflicts.

| Label Source | Example | When Added? | Operational Effect |
|---|---|---|---|
| Micrometer tag | `result="success"` | When registering/recording a meter and exporting `/actuator/prometheus` | Present in exporter response |
| Micrometer common tag | `application="checkout"` | Spring Boot registry configuration | Applied broadly across meters |
| Prometheus target label | `job="checkout-api"`, `instance="..."` | Discovery and target relabeling | Present in TSDB after scrape |
| Prometheus external label | `cluster="prod-eu"` | Prometheus `external_labels` | Used in external communication such as remote write/alerts per context; **not shown by default on local queries** |
| Metric relabel label | `team="payments"` | Post-scrape, pre-ingest | Applied to retained local samples |

If an exporter emits `job`/`instance` while Prometheus also attaches them, conflict handling depends on `honor_labels`. By default, Prometheus prefers target labels and may rename incoming conflicting labels to `exported_job` and `exported_instance`. Avoid emitting `job`/`instance` tags in Micrometer when scraping/discovery already owns them.

### 4.2. Tag Values Must Have a Controlled Domain

**Good:**

```text
checkout_payments_total{result="success",method="card",region="eu"}
checkout_payments_total{result="failure",method="card",region="eu"}
```

**Bad:**

```text
checkout_payments_total{user_id="458132",request_id="d20c...",raw_uri="/orders/458132"}
checkout_payments_total{user_id="458133",request_id="d20d...",raw_uri="/orders/458133"}
```

Every unique combination of metric name + label keys + label values creates a series. For instance, 3 values of `result` × 4 `method` × 5 `region` × 20 instances = **1,200 series** for a Counter. Adding a `request_id` with 50,000 values can push theoretical combinations to **60 million series** if all combinations appear.

Never put user IDs, session IDs, tokens, raw URLs containing order numbers, exception messages, transaction IDs, timestamps, or emails into labels. For per-request debugging, use **logs/traces** keyed by trace ID; metrics should hold only stable dimensions such as route template `/orders/{id}`, HTTP status group, outcome, or bounded business categories.

## 5. Micrometer Counter → Prometheus `_total`

A Micrometer `Counter` counts cumulative events, incrementing when events occur. Example:

```java
Counter.builder("checkout.payments")
    .description("Payments completed.")
    .tag("result", "success")
    .register(registry)
    .increment();
```

Prometheus typically sees:

```text
# TYPE checkout_payments_total counter
checkout_payments_total{result="success"} 128
```

The `_total` suffix is a Counter convention; **it does not necessarily appear verbatim in the Java meter name**. Rate queries must use the **exported name**:

```promql
sum by (result) (
  rate(checkout_payments_total{job="checkout-api"}[5m])
)
```

When an app restarts, Counters reset; `rate()`/`increase()` handle normal resets. Do not compute requests/s via `rate(checkout_payments[5m])` merely because the Java meter is `checkout.payments` if `checkout_payments` does not exist in TSDB.

**Note:** Micrometer also offers `FunctionCounter`, whose exposition can differ from standard Counters depending on the underlying source; always verify `# TYPE` and the actual exported name rather than guessing from class names.

## 6. Micrometer Gauge → Prometheus State Series

A `Gauge` reads a **state at scrape time**: backlog, in-flight requests, or open connections. Example:

```java
private final AtomicInteger queueDepth = new AtomicInteger(0);

public CheckoutMetrics(MeterRegistry registry) {
    Gauge.builder("checkout.queue.depth", queueDepth, AtomicInteger::get)
        .description("Jobs waiting to be handled.")
        .register(registry);
}

public void setQueueDepth(int value) {
    queueDepth.set(Math.max(0, value));
}
```

Output:

```text
# TYPE checkout_queue_depth gauge
checkout_queue_depth 17
```

A `Gauge` **does not carry `_total`** because it can rise and fall. Even if PromQL runs `rate(checkout_queue_depth[5m])`, that measures rate of change of the value, **not throughput**. To measure jobs enqueued/dequeued per second, instrument separate Counters.

**Reference caveat:** Micrometer Gauges typically hold a **weak reference** to the observed object. If the application loses its strong reference to that object, the Gauge may report `NaN` or vanish. In the example, the `queueDepth` field retains a strong reference so the value remains readable.

## 7. Micrometer Timer → Multiple Time Series in Seconds

A `Timer` records **event count**, **total duration**, and related statistics. Developers pass `Duration` or time units in Java; Prometheus conventions standardize on **seconds**.

```java
Timer timer = Timer.builder("checkout.payment.duration")
    .description("Checkout payment processing duration.")
    .tag("operation", "charge")
    .register(registry);

timer.record(Duration.ofMillis(185));
```

Typical time series:

```text
checkout_payment_duration_seconds_count{operation="charge"} 120
checkout_payment_duration_seconds_sum{operation="charge"} 21.2
checkout_payment_duration_seconds_max{operation="charge"} 0.65
```

| Prometheus Series | Meaning | Type / How to Query |
|---|---|---|
| `checkout_payment_duration_seconds_count` | Total measurements recorded | Counter-like; `rate()` / `increase()` |
| `checkout_payment_duration_seconds_sum` | Total duration in **seconds** | Counter-like for non-negative durations; `rate()` |
| `checkout_payment_duration_seconds_max` | Max value inside **Micrometer's rolling window/buffer** | Gauge; do not use `rate()` as throughput |
| `checkout_payment_duration_seconds_bucket{le="..."}` | Observations ≤ bucket upper bound | Emitted only when appropriate histogram/SLO is enabled |

**Do not interpret `_max` as "all-time maximum since startup."** Micrometer Timers normally track a rolling time-window max that can decay to 0 if no new observations arrive. For cluster-wide p95 over time, use histogram buckets—not an average of `_max`.

### 7.1. Throughput and Mean from a Timer

```promql
# Operations per second.
sum by (operation) (
  rate(checkout_payment_duration_seconds_count[5m])
)
```

```promql
# Mean processing duration (seconds) across all replicas.
sum by (operation) (
  rate(checkout_payment_duration_seconds_sum[5m])
)
/
sum by (operation) (
  rate(checkout_payment_duration_seconds_count[5m])
)
```

Never take a simple "average of per-instance averages" when instances serve unequal traffic; use `sum(rate(_sum)) / sum(rate(_count))` for an observation-weighted mean. When the denominator is 0, the query yields empty/`NaN` and must be handled properly in Grafana/alerts.

### 7.2. Enabling Histograms for Cluster-Wide p95

By default, a Timer **does not necessarily emit `_bucket`**. Enable histograms or define SLO buckets:

```java
Timer timer = Timer.builder("checkout.payment.duration")
    .tag("operation", "charge")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(100),
        Duration.ofMillis(300),
        Duration.ofSeconds(1))
    .register(registry);
```

An output fragment might look like:

```text
# TYPE checkout_payment_duration_seconds histogram
checkout_payment_duration_seconds_bucket{operation="charge",le="0.1"} 80
checkout_payment_duration_seconds_bucket{operation="charge",le="0.3"} 113
checkout_payment_duration_seconds_bucket{operation="charge",le="1.0"} 120
checkout_payment_duration_seconds_bucket{operation="charge",le="+Inf"} 120
checkout_payment_duration_seconds_count{operation="charge"} 120
checkout_payment_duration_seconds_sum{operation="charge"} 21.2
```

This is **illustrative**, not the full bucket list produced by `publishPercentileHistogram()`. Micrometer generates additional buckets depending on minimum/maximum expected values and its algorithm; never assume only four buckets exist. Inspect actual output to verify whether `le="0.3"` is present.

PromQL p95 by operation aggregated across replicas:

```promql
histogram_quantile(
  0.95,
  sum by (operation, le) (
    rate(checkout_payment_duration_seconds_bucket[5m])
  )
)
```

Fraction of observations finishing within 300 ms **only when a 0.3s bucket boundary exists**:

```promql
sum by (operation) (
  rate(checkout_payment_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (operation) (
  rate(checkout_payment_duration_seconds_count[5m])
)
```

Classic histograms use `le` with cumulative buckets, so do not sum all buckets to compute count. If using native histograms on supported Micrometer/Prometheus versions, sample types and PromQL differ: native histograms do not rely on `_bucket` selectors; verify the export and scrape path rather than assuming `publishPercentileHistogram()` automatically emits native histograms.

### 7.3. Client-Published Percentiles Differ from Histograms

`publishPercentiles(0.95, 0.99)` emits quantile series computed inside the application. You must not sum or average per-replica `quantile="0.95"` series to claim a cluster-wide p95: local quantiles **are not mathematically aggregatable**. When SLOs require p95 across multiple instances, configure histogram buckets with appropriate resolution and aggregate buckets before calling `histogram_quantile()`.

## 8. DistributionSummary, TimeGauge, and LongTaskTimer

Not every "duration" meter is a Timer, nor does every time-series measurement carry `_seconds`.

| Micrometer Type | Java Meter Example | Typical Prometheus Output | Notes |
|---|---|---|---|
| `Counter` | `checkout.payments` | `checkout_payments_total` | Cumulative events |
| `Gauge` | `checkout.queue.depth` | `checkout_queue_depth` | Instantaneous value |
| `Timer` | `checkout.payment.duration` | `checkout_payment_duration_seconds_count`, `_sum`, `_max`; optional `_bucket` | Duration observations; Prometheus exports in seconds |
| `DistributionSummary` | `checkout.payload` with base unit bytes | `checkout_payload_bytes_count`, `_sum`, `_max`; `_bucket` if histogram enabled | Distribution of sizes or non-duration values |
| `TimeGauge` | `checkout.token.age` | Usually a gauge with `_seconds` when base unit is time | Preserves correct unit after conversion |
| `LongTaskTimer` | `checkout.long.running` | Series tracking **currently running** tasks; names and `count/sum/max` forms depend on histogram mode | Unlike Timer, which measures completed tasks |

With DistributionSummary:

```java
DistributionSummary payloadSize = DistributionSummary
    .builder("checkout.payload")
    .baseUnit("bytes")
    .description("Payload size for checkout requests.")
    .register(registry);

payloadSize.record(2048);
```

Output can contain `checkout_payload_bytes_count` (observation count), `checkout_payload_bytes_sum` (total bytes), and `checkout_payload_bytes_max`. Adding `serviceLevelObjectives(...)` or `publishPercentileHistogram()` may add `checkout_payload_bytes_bucket`. Do not blindly apply `rate()` to `_max`, as it is a rolling maximum, not a Counter.

In every case, **`baseUnit` affects the series name**; changing `baseUnit` after dashboards and rules are written creates a **new metric**, breaking old selectors and splitting historical data across two names.

## 9. Spring Boot Actuator: Where to Inspect Micrometer Names vs. Prometheus Names

With Actuator and the Prometheus registry in Spring Boot, you have two endpoints with different purposes:

| Endpoint | Content | Which Names to Use? |
|---|---|---|
| `/actuator/metrics` | List of meters managed by Micrometer and aggregated measurements | **Original Micrometer names**, e.g., `checkout.payment.duration` |
| `/actuator/metrics/{meter.name}` | Drill-down for one meter, optional `tag=KEY:VALUE` | Original Micrometer name and **original tag key/value** |
| `/actuator/prometheus` | Text/OpenMetrics exposition for the Prometheus scraper | **Converted series names**, e.g., `checkout_payment_duration_seconds_count` |

Example:

```bash
# Original meter (if the metrics endpoint is exposed).
curl -fsS http://localhost:8080/actuator/metrics/checkout.payment.duration

# Filter by original tag.
curl -fsSG \
  --data-urlencode 'tag=operation:charge' \
  http://localhost:8080/actuator/metrics/checkout.payment.duration

# Inspect actual Prometheus exposition.
curl -fsS http://localhost:8080/actuator/prometheus
```

`/actuator/metrics/jvm.memory.max` still uses dots, **not** `/actuator/metrics/jvm_memory_max_bytes`, even though Prometheus exports the `_bytes` suffix. This is a key debugging technique: does the meter exist in the Java registry? If yes, under what name is it exported? Only then check whether Prometheus is scraping it.

### 9.1. Minimal Dependencies

In a Spring Boot project using Spring's BOM/dependency management, with Gradle Groovy DSL:

```gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

Or Maven, letting Spring's BOM manage versions:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
```

Spring Boot 3.x/4.x changes some auto-configuration packages/modules; this guide does not manually override Micrometer versions, since your Spring Boot BOM should keep components aligned. Never arbitrarily combine `micrometer-registry-prometheus` (Prometheus Java Client 1.x) with `micrometer-registry-prometheus-simpleclient` (legacy 0.x) in the same app just to "get both outputs."

### 9.2. Exposing Endpoints by Policy

Example `application.yml` for a lab:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    tags:
      application: checkout
      region: lab-vn
```

Spring Boot Actuator **does not expose all endpoints over HTTP automatically**; add `prometheus` (and `metrics` if needed for debugging) to `management.endpoints.web.exposure.include`. In production, restrict exposure and use authentication/authorization, network policies, or a separate management port; `/actuator/metrics` can leak internal details. Path and port also depend on `management.server.port`/base-path and reverse proxies.

Prometheus scrape config:

```yaml
scrape_configs:
  - job_name: checkout-api
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["checkout-app:8080"]
        labels:
          environment: production
```

After scraping, target labels like `job`, `instance`, and `environment` are attached alongside application tags `application`, `region`, and `operation`. Test from **Prometheus's network**, not just a laptop. Source and target labels can collide; define clear ownership for every dimension.

## 10. Complete Java Example: Custom Meters with Intentional Names and Tags

A Spring bean used by the application can register a Counter, Gauge, and Timer:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {
    private final Counter successPayments;
    private final Counter failedPayments;
    private final Timer paymentDuration;
    private final AtomicInteger queueDepth = new AtomicInteger();

    public CheckoutMetrics(MeterRegistry registry) {
        this.successPayments = Counter.builder("checkout.payments")
            .description("Completed payment attempts.")
            .tag("result", "success")
            .register(registry);

        this.failedPayments = Counter.builder("checkout.payments")
            .description("Completed payment attempts.")
            .tag("result", "failure")
            .register(registry);

        this.paymentDuration = Timer.builder("checkout.payment.duration")
            .description("Time to finish a checkout payment attempt.")
            .tag("operation", "charge")
            .publishPercentileHistogram()
            .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(300),
                Duration.ofSeconds(1))
            .register(registry);

        Gauge.builder("checkout.queue.depth", queueDepth, AtomicInteger::get)
            .description("Current number of waiting checkout jobs.")
            .register(registry);
    }

    public void recordPayment(boolean successful, Duration elapsed) {
        if (successful) {
            successPayments.increment();
        } else {
            failedPayments.increment();
        }
        paymentDuration.record(elapsed);
    }

    public void updateQueueDepth(int currentDepth) {
        queueDepth.set(Math.max(0, currentDepth));
    }
}
```

**Instrumentation semantics in the example:**

- `checkout.payments`: Counter incremented once when an attempt finishes, differentiating outcomes via `result`. Do not use a Counter for queue depth because queue depth can decrease.
- `checkout.payment.duration`: Timer recording attempt completion duration; uses histograms for quantiles/SLOs aggregatable across replicas.
- `checkout.queue.depth`: Gauge updated from an authoritative queue source. If the queue is distributed and every replica reports the global count, PromQL `sum(queue_depth)` will **double-count**; pick an appropriate measurement source.
- `queueDepth` holds a strong reference to the object observed by the Gauge. Creating `new AtomicInteger()` in a temporary variable that gets dropped can cause the Gauge to stop emitting meaningful values.
- `Duration` is normalized by Micrometer to Prometheus seconds; do not manually multiply/divide milliseconds in PromQL when output already carries `_seconds`.
- This example uses a Spring component to hold long-lived meters and avoid calling `registry.counter(...)` per request. Depending on use cases, meter caches/registrations can be managed differently, but never create a new meter with a `request_id` tag per request.

### Expected Output After Recording Data

The snippet below is an **illustrative fragment**, not full output or guaranteed numbers:

```text
# TYPE checkout_payments_total counter
checkout_payments_total{application="checkout",region="lab-vn",result="success"} 84
checkout_payments_total{application="checkout",region="lab-vn",result="failure"} 16

# TYPE checkout_queue_depth gauge
checkout_queue_depth{application="checkout",region="lab-vn"} 7

# TYPE checkout_payment_duration_seconds histogram
checkout_payment_duration_seconds_bucket{operation="charge",le="0.1"} 65
checkout_payment_duration_seconds_bucket{operation="charge",le="0.3"} 91
checkout_payment_duration_seconds_bucket{operation="charge",le="1.0"} 100
checkout_payment_duration_seconds_bucket{operation="charge",le="+Inf"} 100
checkout_payment_duration_seconds_count{operation="charge"} 100
checkout_payment_duration_seconds_sum{operation="charge"} 19.25
```

Here, the Timer series omit common tags for readability; **in a real application**, `application`/`region` common tags also appear on the Timer. When `publishPercentileHistogram()` is enabled, there are usually **many intermediate buckets** beyond the four shown. In tests, assert presence/suffixes/tags rather than exact line-for-line matching against this fragment.

## 11. Common Tags and MeterFilter: Transforming Before Exposition

Micrometer supports **common tags**, `MeterFilter`, and `NamingConvention`. They serve distinct purposes.

| Mechanism | What Does It Change? | Example |
|---|---|---|
| `commonTags` / `management.metrics.tags.*` | Attaches tags to meters | `application=checkout`, `region=lab-vn` |
| `MeterFilter.map`, `renameTag`, `ignoreTags` | Transforms or drops `Meter.Id`/tag keys/values before export | Normalize `result` tag or drop `debug_id` |
| `MeterFilter.maximumAllowableTags` | Caps the number of **distinct values** of a tag on a meter group | Prevent excessive `raw_uri` values |
| `NamingConvention` | Translates meter names/tag keys per backend | `checkout.payment.duration` → `checkout_payment_duration...` |
| Spring Observation Convention | Sets names/tags when instrumenting HTTP/DB/business logic | `http.server.requests`, `uri`, `method`, `status` |
| Prometheus `relabel_configs`/`metric_relabel_configs` | Modifies/drops targets and samples in the Prometheus scrape pipeline | Add target `job`, filter samples |

These mechanisms **execute at different stages**. Fixing things in Micrometer before meter registration protects cardinality at the source far better than dropping metrics after the exporter already generated them.

### 11.1. Safe MeterFilter Example

A Spring bean applying a MeterFilter to the Spring-managed registry:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MetricFilters {
    @Bean
    MeterFilter ignoreDebugTag() {
        return MeterFilter.ignoreTags("debug_id");
    }
}
```

Use only when `debug_id` is genuinely unneeded in metrics. If two meters **differ solely by that tag**, ignoring it can merge distinct measurements or break uniqueness; fix instrumentation at the source so it collects proper aggregates instead.

### 11.2. Controlling Tag Value Counts

When tag-producing code cannot be fixed immediately, `MeterFilter.maximumAllowableTags` can impose a cap, though **it is not a data aggregation mechanism**. Meters exceeding the cap are denied (NOOP), causing real traffic to go unmeasured:

```java
@Bean
MeterFilter limitPaymentResultValues() {
    return MeterFilter.maximumAllowableTags(
        "checkout.payments",
        "result",
        4,
        MeterFilter.deny()
    );
}
```

`4` is an example for a controlled `result` tag; do not reuse it blindly for `uri`, `exception`, or tags with different domains. Design tags with bounded sets from the start—such as normalized URI templates in Spring MVC rather than emitting raw URIs and patching them with a filter.

## 12. Auto-Generated HTTP Server Metrics and How Names Can Vary

Spring Boot can auto-instrument HTTP requests under base meter `http.server.requests` (depending on the Micrometer Observation/semantic conventions in use). Common tags include **method**, **uri template**, **status**, **exception**, and **outcome**; exact tag sets and conventions can vary across Spring Boot versions, Spring MVC/WebFlux, and Observation libraries.

Conceptual example:

```text
Micrometer:
  name: http.server.requests
  tags:
    method: GET
    uri: /orders/{id}
    status: 200
    outcome: SUCCESS

Prometheus:
  http_server_requests_seconds_count{method="GET",uri="/orders/{id}",status="200",...}
```

The Prometheus name above reflects a common convention; other versions/conventions may produce `http_server_requests_duration_seconds_count`. Inspect `/actuator/prometheus` before hardcoding dashboards or alerts—never guess names from `http.server.requests`.

### Why Must `uri` Be a Template?

If an app records:

```text
uri="/orders/10001"
uri="/orders/10002"
uri="/orders/10003"
```

every request with a different ID creates a new series. Using:

```text
uri="/orders/{id}"
```

lets requests on the same route share one label value so Counters/Timers increment without multiplying series per ID. For unmatched routes or 404s, many frameworks apply a grouped fallback like `NOT_FOUND`; check your version because exact fallback labels vary.

**Do not drop `uri` entirely** if dashboards need per-route latency; instead, constrain it to route templates and group unknown paths. For HTTP status SLOs, control `status` values (normally numeric HTTP codes as strings) and never bake `status` into the metric name.

## 13. PromQL: Choosing the Right Names and Aggregating Tags Properly

### 13.1. Throughput and Error Ratio from a Counter

```promql
sum by (result) (
  rate(checkout_payments_total{job="checkout-api"}[5m])
)
```

```promql
sum(
  rate(checkout_payments_total{job="checkout-api",result="failure"}[5m])
)
/
sum(
  rate(checkout_payments_total{job="checkout-api"}[5m])
)
```

The second expression gives the failure ratio from 0 to 1 across instrumented payment attempts—**not HTTP 5xx error rate by default**. If the denominator is 0 during zero-traffic windows, the ratio may have no meaningful value.

### 13.2. Mean Latency and p95

```promql
# Mean duration by operation.
sum by (operation) (rate(checkout_payment_duration_seconds_sum[5m]))
/
sum by (operation) (rate(checkout_payment_duration_seconds_count[5m]))
```

```promql
# p95 from classic histogram, aggregating buckets across replicas.
histogram_quantile(
  0.95,
  sum by (operation, le) (
    rate(checkout_payment_duration_seconds_bucket[5m])
  )
)
```

**Why preserve `le`:** classic histograms have one series per bucket upper bound. Doing `sum by (operation)` without `le` before computing the quantile destroys bucket boundaries and yields wrong or empty results.

### 13.3. Do Not Confuse Label Names with Metric Names

**Wrong:**

```promql
rate(checkout.payments[5m])
```

PromQL does not query TSDB using dot-separated Micrometer names. **Right** for the example Counter output:

```promql
rate(checkout_payments_total[5m])
```

**Semantically wrong:**

```promql
rate(checkout_queue_depth[5m])
```

Queue depth is a Gauge that rises and falls; `rate` on a Gauge is not processing throughput. Instrument separate Counters for jobs enqueued/dequeued.

**Do not average per-replica p95 values:** quantiles cannot be combined by simple averaging. Use histogram buckets, `sum by (le, ...)`, and then `histogram_quantile()`.

## 14. Name Collisions, Inconsistent Tags, and Version Impact

The Micrometer Prometheus registry has two client families to distinguish:

| Component | Role | What to Check |
|---|---|---|
| `micrometer-registry-prometheus` | Registry using modern Prometheus Java Client **1.x** | Naming conventions, suffixes, histograms, duplicate rules, exposition formats |
| `micrometer-registry-prometheus-simpleclient` | Registry using legacy Prometheus Java Client **0.x** (deprecated in newer lines) | Names and export capabilities can differ; never mix arbitrarily |
| Spring Boot BOM | Manages compatible versions | Do not arbitrarily bump Micrometer/Prometheus Java Client independently |
| Spring Observation/conventions | Determines built-in HTTP/JVM instrumentation names and tags | Convention changes can rename time series |

**Upgrade warnings to remember:**

1. **Micrometer 1.13 / Prometheus Java Client 1.x:** reserved suffixes like `_total`, `_bucket`, `_info`, and `_created` follow special logic; meter names in code already containing suffixes may normalize unexpectedly.
2. **Micrometer 1.16:** colon `:` handling in names/tags changed due to Unicode support in Prometheus Java Client 1.4.x; re-verify names with special characters after upgrading.
3. **Micrometer 1.17:** the Prometheus registry handles **duplicate Prometheus names** more strictly and may refuse to register a second meter that maps to an earlier meter's name. Multiple meters producing identical time series can still fail during scrape.
4. **Later releases:** naming/semantic conventions and native histogram support continue evolving. Check docs for your exact version and real output rather than holding fixed assumptions.

### 14.1. Common Collision Patterns

| Original Meter or Design | Potential Collision / Skew | Prevention |
|---|---|---|
| `checkout.payments` Counter and `checkout.payments.total` Counter | Both can map to `checkout_payments_total` | Pick one meaningful meter name; do not add suffixes manually |
| `checkout.payment.duration` Timer and Gauge named `checkout.payment.duration.seconds.max` | Gauge can collide with Timer's `_seconds_max` | Never name a custom meter identical to a Timer-generated component |
| `http.requests` with tag `status` in one place and `result` in another | Single metric family has inconsistent label keys | Standardize tag keys across all meters sharing a name |
| `result="success"` vs. `result="Success"` | Splits into two series despite identical meaning | Use enums/constants to standardize values |
| `uri` tag holding raw path | High churn/cardinality; higher TSDB/remote-write cost | Use route templates and cap unknown paths |
| Manually adding `job`/`instance` in app | Collides with Prometheus scrape labels | Let targets/discovery own those two labels |

When two meters share a name but have different **tag key sets**, behavior varies by version. Never design assuming the system will "fill in missing tags": series within a metric family should share a consistent, meaningful label set for reliable querying. When `/actuator/prometheus` returns 500 or logs report duplicate samples/labels, inspect Micrometer Prometheus registry logs and audit every registration of that metric name.

## 15. Workflow for Debugging Mapping from Code to TSDB

### Scenario A — `/actuator/metrics` Has the Meter, but PromQL Is Empty

Check in order:

1. Call `/actuator/metrics/checkout.payment.duration`. If present, Spring holds the meter under its original name.
2. Call `/actuator/prometheus`. Look for the **converted name** such as `checkout_payment_duration_seconds_count`; do not search verbatim for `checkout.payment.duration`.
3. Check `management.endpoints.web.exposure.include`, Prometheus registry dependencies, and any `MeterFilter` (a filter may deny the meter).
4. In Prometheus Targets, verify `metrics_path: /actuator/prometheus`, host/port, auth/TLS, and `up{job="checkout-api"} == 1`.
5. If the target is UP yet the metric is missing, check `metric_relabel_configs`, selector labels, and whether the meter registers **only after the first event**.
6. Once located, update recording/alerting rules and Grafana variables to the exported series name.

### Scenario B — Counter Lacks Expected Suffix

Inspect `# TYPE` and actual names in `/actuator/prometheus`. A Java meter ending in `total` will not necessarily get `_total` appended a second time. Legacy simpleclient and the modern registry can also behave differently. Never write bulk PromQL rules from an unverified string-concatenation formula.

### Scenario C — Timer Has `_count`/`_sum` but No `_bucket`

Common cause: percentile histograms or SLO buckets were not enabled for that exact meter. Check:

- Are `publishPercentileHistogram()`/`serviceLevelObjectives()` set in code, or do `management.metrics.distribution.percentiles-histogram...`/`slo...` properties match the exact original meter name?
- Have enough observations occurred to register the meter?
- Are you using the right Prometheus registry with compatible sample/histogram settings?
- Is `metric_relabel_configs` dropping `_bucket` series?

Do not confuse `publishPercentiles(0.95)` with a histogram whose buckets can be aggregated across replicas.

### Scenario D — Tag Renamed or Vanished

Cross-check:

1. Tag key/value created in code.
2. `MeterFilter` and common tags applied at the Micrometer registry.
3. `NamingConvention` normalizing the tag key to a Prometheus label name.
4. `relabel_configs`/`metric_relabel_configs` applying target labels and modifying post-scrape samples.
5. `honor_labels` on conflicts.

If code sets `customer.tier`, PromQL usually queries `customer_tier` per Prometheus output. Dropping a label in `metric_relabel_configs` removes it locally too; dropping it only in `write_relabel_configs` preserves it locally while stripping it from the remote backend.

### Scenario E — Cardinality/Churn Spikes After a Release

Inspect series counts and label values in TSDB:

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
```

Use `/api/v1/status/tsdb` to identify high-cardinality metric families and labels, then inspect `/actuator/prometheus` and instrumentation. Check `uri`, `user_id`, `session_id`, `error_message`, and `order_id` tags in particular. Never just give Prometheus more memory: fix the **source generating dynamic tags** first before considering scrape/remote filtering.

## 16. Practice Lab: Mapping Three Meters from Java to Prometheus

**Prerequisites:** a Spring Boot app with Actuator/Prometheus registry, `curl`, and a Prometheus server configured to scrape `/actuator/prometheus`. Use a BOM-managed Spring Boot version in a lab environment; never run high-cardinality tag experiments in production.

### Part A — Setup and Name Comparison

1. Add `spring-boot-starter-actuator` and `micrometer-registry-prometheus`.
2. Expose `health`, `metrics`, `prometheus` and add common tags `application`, `region`.
3. Register three meters: `checkout.payments` (Counter), `checkout.queue.depth` (Gauge), and `checkout.payment.duration` (Timer).
4. Query `/actuator/metrics/{meter.name}` to record original Java meter names and tags.
5. Query `/actuator/prometheus`, locate `checkout_payments_total`, `checkout_queue_depth`, and `checkout_payment_duration_seconds_count`/`_sum`; note any naming differences if your version differs from the example.

### Part B — Generating Traffic and Enabling Histograms

1. Generate at least 100 payment attempts in the lab, including both successes and failures; update the Gauge with waiting job counts.
2. Enable `publishPercentileHistogram()` and a 300ms SLO bucket for the Timer; confirm `_bucket` and `le="0.3"` appear when supported by your version/registry.
3. Query `rate(checkout_payments_total[5m])` by `result`; query `sum(rate(_sum)) / sum(rate(_count))` for mean latency.
4. Query p95 using `histogram_quantile(0.95, sum by (le, operation) (rate(..._bucket[5m])))`.
5. If running two replicas, aggregate buckets by `le, operation` before computing p95, and compare against a single replica's p95 to understand the difference.

### Part C — Inspecting Tag Mapping and Testing Collisions

1. Register tag `customer.tier=business` on a test Counter; check Prometheus output and note the **actual label name**.
2. Use `customer_tier` instead of `customer.tier` on another meter and observe potential mapping collisions; never run both variants concurrently on the same production metric family.
3. In an isolated lab, test two Counters `collision.test` and `collision.test.total`; inspect warnings/logs or registry behavior on your version. **Do not leave colliding configs in the final application**.
4. Compare a templated `uri` tag `/orders/{id}` against raw paths in a **very small test**; explain why raw paths multiply series.

### Part D — Verifying Through Prometheus and Grafana

1. Verify `up{job="checkout-api"}==1`, and confirm `scrapeUrl` points to the Actuator endpoint.
2. Run Counter, Gauge, and Timer queries; note exact series names and labels to build a dashboard.
3. Add sample alerts when `rate(checkout_payments_total{result="failure"}[5m])` is high and histogram p95 exceeds SLO (lab thresholds only; do not copy verbatim to production).
4. Monitor `prometheus_tsdb_head_series` before/after tag changes; weigh measurement cost against drill-down value.
5. Leave the code clean: no raw user IDs, tokens, or dynamic metric names.

### Self-Check Questions

1. **Does Java meter `checkout.payment.duration` mean PromQL selectors use that exact string?** No; use the Prometheus exposition name after naming convention conversion.
2. **Does one Timer produce only one series?** No; it can emit `_count`, `_sum`, `_max`, and `_bucket`, each further multiplied by tag values.
3. **Is Java tag `customer.tier` guaranteed to be queried as `customer.tier`?** No; it is typically normalized to `customer_tier`—always inspect output.
4. **Where do `job` and `instance` normally come from?** Prometheus target/discovery, not necessarily from Micrometer.
5. **If a Java Counter name already ends in `total`, will the registry definitely emit `_total_total`?** No; reserved suffixes have special handling and carry collision risks.
6. **Does `http.server.requests` always export an immutable Prometheus name across every version?** No; it depends on Meter/Observation conventions and version—verify in runtime.
7. **Can `publishPercentiles(0.95)` replace histogram buckets for cluster-wide p95?** No; client-computed p95 values cannot be accurately summed/averaged.
8. **What happens when a new `request_id` tag is added for every request?** It continuously creates new time series, driving up cardinality/churn and TSDB load.

## 17. Production Readiness Checklist for Instrumentation

| Item | What to Verify |
|---|---|
| Meter names | Consistent lowercase/dot notation; one clear measurement meaning |
| Prometheus names | Verified against `/actuator/prometheus` on the actual version |
| Suffixes and units | Counter `_total`; Timer `_seconds_*`; DistributionSummary uses proper `baseUnit` |
| Tags | Stable keys, bounded values, no IDs/tokens/emails/raw paths |
| Label ownership | Micrometer owns business dimensions; targets/discovery own `job`/`instance` |
| Name collisions | No two distinct `Meter.Id` definitions normalize to the same Prometheus metric |
| Histograms | Enabled deliberately; SLO buckets present; bucket cardinality budgeted |
| Spring Actuator | Proper registry dependency and endpoint exposure, not publicly open |
| PromQL | Uses actual exported names, proper `sum`/`rate` per metric type, `histogram_quantile` retains `le` |
| Version upgrades | Diffed output before/after upgrading Micrometer, Prometheus Java Client, Spring Boot |
| Alerting | No stale selectors broken by naming convention changes |
| TSDB | Series count/churn/scrape size and remote write monitored post-release |

## 18. Official References

- [Micrometer — Naming Meters](https://docs.micrometer.io/micrometer/reference/concepts/naming.html): dot notation, backend naming translation, common tags, and tag-value risks.
- [Micrometer — Meters](https://docs.micrometer.io/micrometer/reference/concepts/meters.html): `Meter.Id`, Counter/Gauge/Timer/DistributionSummary/LongTaskTimer.
- [Micrometer — Prometheus registry](https://docs.micrometer.io/micrometer/reference/1.17/implementations/prometheus.html): 1.x registry vs. simpleclient, Timers, histograms, `_count`, `_sum`, `_max`, `_bucket`.
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): renaming/transforming tags, ignore/rename, capping tag values, distribution config.
- [Micrometer — Histograms and percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): SLO buckets, `publishPercentileHistogram()`, and local percentiles.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `/actuator/metrics`, `/actuator/prometheus`, HTTP metrics, common tags, and distribution settings.
- [Spring Boot 3.5 — Metrics](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html): reference for operating Spring Boot 3.x apps.
- [Micrometer 1.13 Migration Guide](https://github.com/micrometer-metrics/micrometer/wiki/1.13-Migration-Guide): reserved suffixes in Prometheus Java Client 1.x.
- [Micrometer 1.16 Migration Guide](https://github.com/micrometer-metrics/micrometer/wiki/1.16-Migration-Guide): special character changes in naming conventions.
- [Micrometer 1.17 Migration Guide](https://github.com/micrometer-metrics/micrometer/wiki/1.17-Migration-Guide): duplicate Prometheus names/time series and upgrade handling.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): metric names, base units, suffixes, and cardinality limits.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): computing means, p95, and threshold ratios.

**Remember:** **Micrometer names are not PromQL names.** Micrometer uses meter names/tags; the Prometheus registry translates names, attaches units/suffixes, and emits multiple series per meter type; the Prometheus scraper adds target labels. For reliable operations, verify the full chain **`/actuator/metrics` → `/actuator/prometheus` → Targets/`up` → PromQL**, keep tags bounded, and check for name collisions on every upgrade.
