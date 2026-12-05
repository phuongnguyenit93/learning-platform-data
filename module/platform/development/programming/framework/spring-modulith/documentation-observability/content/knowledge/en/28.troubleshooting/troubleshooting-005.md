# Metric Appears Multiple Times Due to Duplicate Instrumentation

## 1. Context and Diagnostic Objective

A Spring Boot application uses **Spring Modulith** to represent application modules, expose interaction boundaries, and observe runtime behavior. A team adds Actuator, Micrometer metrics, tracing, module entry spans, and business event measurements. After deployment, the dashboard records **two event publications** per created order, or a timer reports twice as many executions as actual requests.

This scenario belongs to the **Troubleshooting** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** course module. The module scope covers documentation/module graph generation, Actuator inspection, event metrics, tracing, and context propagation. This lesson dives into **metrics appearing multiple times due to duplicate instrumentation**, and how to locate the source of double counting before editing architecture or monitoring configs.

After this lesson, you will be able to:

- Distinguish **meter**, **time series**, **observation**, **span**, and a **business execution**.
- Distinguish **a single meter incremented twice in the app** from **a metric scraped twice** or **valid series differing by tags**.
- Inspect exact metric emission points via `MeterRegistry`, `/actuator/metrics`, `/actuator/prometheus`, PromQL, and traces/logs.
- Spot overlaps such as Spring Boot auto-instrumentation + `@Observed`, Spring Modulith event metrics + custom counters, multiple aspects/handlers, or duplicate scrape targets.
- Choose a single authoritative instrumentation owner per measurement and write tests to prevent double counting after upgrades.

> **Principle:** before deleting an instrumentation, determine whether the metric measures *publications*, *deliveries*, *executions*, *retries*, or *HTTP requests*. Two metrics with similar names do not automatically represent the same business data.

## 2. Fault Model: One Behavior, Multiple Instrumentation Points

Assume two application modules:

- `orders` publishes `OrderCompleted` after confirming an order.
- `billing` consumes the event via `@ApplicationModuleListener` to generate an invoice projection.

A successful flow can produce several valid observability signals:

```mermaid
flowchart TD
    H[HTTP POST /orders] --> A[Spring MVC HTTP observation]
    H --> O[orders.complete]
    O --> M[Spring Modulith module-entry observation]
    O --> P[ApplicationEventPublisher.publishEvent]
    P --> C[Spring Modulith published-event counter]
    P --> E[Event publication registry]
    E --> L[billing @ApplicationModuleListener]
    L --> S[Spring Modulith module-entry span]
    L --> B[billing.handle Timer/Observation]

    P -. Custom counter with duplicate semantics .-> D[Custom event counter]
    L -. @Observed with identical scope .-> N[Annotated observation]
```

`A`, `M`, `S`, and `B` can validly coexist because they observe **different operations**. However, if both `C` and `D` record "events published" to the **same metric identity**, one publication can increment the counter by two. Likewise, if `B` and `N` both create an observation for the **exact same scope** with the same name/tags, the observation count can double.

In real applications, "doubled metrics" can also stem from backend configuration, histogram/timer representation, or business retries rather than duplicate instrumentation code.

### 2.1. Five Kinds of "Duplication" to Distinguish

| Kind | Symptom | Underlying Cause |
|---|---|---|
| **Double counting in the same meter** | One real event increments the counter by 2 instead of 1 | Two code paths calling `increment()`/recording on the same meter identity |
| **Two meters/series with different tags** | Same metric name appears with two different tag sets | May be valid grouping or inconsistent tag instrumentation |
| **Two observations/spans wrapping the same work** | One method produces two nearly identical spans | Aspect/annotation and auto-instrumentation both observe the method |
| **Duplicate collection** | One exporter is scraped by two jobs/targets or sent via two ingestion paths | Source metric is accurate; collection/aggregation layer duplicates it |
| **Actual repeated execution** | Listener runs twice and both runs are measured | Retries/resubmission, two listeners, or double publication; metrics may be completely accurate |

Forming the right hypothesis avoids "fixing metrics" when the real bug is publishing an event twice, or vice versa.

## 3. From Observation to Meter and Time Series

### 3.1. One Observation Can Emit Multiple Signals

Micrometer Observation is an API for observing an activity. `ObservationRegistry` coordinates `ObservationHandler` instances to produce metrics, spans, and other signals:

```mermaid
flowchart LR
    C[Code calls Observation.start/stop] --> R[ObservationRegistry]
    R --> MH[Meter ObservationHandler]
    R --> TH[Tracing ObservationHandler]
    MH --> T[Timer/Counter]
    TH --> S[Tracing Span]
    T --> PR[MeterRegistry]
    PR --> EX[Prometheus/OTLP/other]
```

Spring Boot Actuator can register `DefaultMeterObservationHandler` to convert a completed Observation into a Timer. A tracing bridge creates spans for the same observation. This is **not** "double measurement": converting a single observation into both a metric **and** a span is normal.

Example:

```java
Observation.createNotStarted("billing.invoice.generate", observationRegistry)
    .lowCardinalityKeyValue("module", "billing")
    .observe(() -> generateInvoice());
```

With the meter handler, one completion typically records **one timing measurement** into Timer `billing.invoice.generate`. If another piece of code also calls `Timer.record(...)` for the **same operation** and **same name/tags**, the timer's `count` can increment once more.

**Key distinction:** a Timer already tracks execution count (`count`) alongside total duration (`totalTime`). There is no need to create another Counter just to recount what the Timer already records.

### 3.2. Meter Identity Is Not Just the Name

In Micrometer, a meter is uniquely identified by its identity metadata, primarily **name** and **tags**; within a registry, registering an identical identity usually returns the existing meter rather than creating two independent meters.

Example:

```text
invoice.process{module="billing", outcome="success"}  count=10
invoice.process{module="billing", outcome="error"}    count=2
```

These are **two valid time series**, distinguished by the `outcome` tag. When querying only by the name `invoice.process`, Actuator may aggregate measurements across multiple meters. Thus, seeing multiple series under one metric name **does not prove a bug**.

If an app calls `registry.counter("orders.events", "type", "OrderCompleted").increment()` twice for one event, both calls typically mutate **the same meter**. Listing meters still shows only one meter, yet its value is counted as 2.

### 3.3. Prometheus Data Has Technical Suffixes

A Timer exported to Prometheus can appear as series such as:

```text
billing_invoice_generate_seconds_count
billing_invoice_generate_seconds_sum
billing_invoice_generate_seconds_max
billing_invoice_generate_seconds_bucket   # if appropriate histogram is enabled
```

These suffixes represent statistics of **one timing measurement**, not four separate instrumentations. A Counter named `module.events.published` in Micrometer may appear under Prometheus conventions as `module_events_published_total`. Exact names and label sets depend on the exporter, version, and naming convention; verify against actual output.

On dashboards, do not add `_count` to `_bucket` or sum timer and counter series to infer event counts. `_bucket` values are cumulative threshold counters, not independent invocations.

## 4. Which Metrics Does Spring Modulith Provide Out of the Box?

Spring Modulith provides observability for module boundaries, module entry spans, and event statistics. Depending on project configuration, this typically uses `spring-modulith-starter-insight` or `spring-modulith-observability-core` alongside Spring Boot Actuator, Micrometer, and an exporter.

Spring Modulith documentation describes **two counters for published domain events**:

| Micrometer Meter Name | Meaning | Notable Tags |
|---|---|---|
| `module.events.published` | Total published domain events by source | `module.event.type`, `module.identifier`, `module.name` |
| `module.events.published.<moduleIdentifier>.<simpleEventTypeName>` | Dedicated counter per module and event type | `module.identifier`, `module.name`; extensible with controlled tags |

Spring Modulith intentionally provides both counter forms to view an event at **two aggregation levels**. They do **not** represent two publications of the same event. Do not sum both groups together and conclude event counts doubled.

Besides metrics, Modulith can emit **module entry spans** for interactions crossing module APIs or event listeners. Spans indicate which method ran, with attributes like `module.identifier`, `module.invocation-type`, and `module.method`. That span **does not by itself confirm** that event publication completed in the registry.

In systems using the event publication registry, status records such as `PUBLISHED`, `PROCESSING`, `FAILED`, `COMPLETED` (in applicable Spring Modulith 2.x releases) expose individual listener lifecycles. The registry is a separate data source from **published-event counters**.

### 4.1. Do Not Confuse "Adding a Dependency" with "Double-Registering Instrumentation"

If `spring-modulith-starter-insight` already brings in the observability library, declaring the same artifact explicitly via the dependency manager **normally puts only one copy** on the classpath. That alone does not prove an aspect or handler runs twice.

Conclude duplicate instrumentation only with evidence such as:

- Two beans/aspects/`ObservationHandler`s actually write measurements to a `MeterRegistry`.
- A class manually increments a counter with the same semantics as an automatic counter.
- An auto-instrumented method also has an observation annotation or custom aspect measuring the same operation.
- A telemetry/exporter/scrape setup sends identical metrics into the same ingestion sink.

Inspect **runtime instances** and counts for a controlled test case rather than guessing from dependency names alone.

## 5. Scenario 1: Spring Modulith Counter and Custom Counter

Suppose `orders` publishes `OrderCompleted`. Spring Modulith already tracks `module.events.published`, yet the team adds an auxiliary listener solely to increment that same aggregate metric.

```java
@Component
class RedundantOrderEventCounter {

    private final MeterRegistry meters;

    RedundantOrderEventCounter(MeterRegistry meters) {
        this.meters = meters;
    }

    @EventListener
    void on(OrderCompleted event) {
        Counter.builder("module.events.published")
            .tag("module.event.type", "OrderCompleted")
            .tag("module.identifier", "orders")
            .tag("module.name", "Orders")
            .register(meters)
            .increment();
    }
}
```

If the tags match the existing meter exactly, the automatic counter and custom counter increment **the same series**. If tags differ, they create **two distinct series** both claiming to measure "published events", corrupting aggregations. The `module.name` and tags in the example are illustrative; inspect the actual values emitted by Spring Modulith.

**Fix:** remove `RedundantOrderEventCounter` if you only want to count published domain events. Use Spring Modulith's counter as the default source. If you want to track **successfully handled** events, define a dedicated metric with distinct semantics, for example:

```text
billing.order.completed.handled{outcome="success"}
billing.order.completed.handled{outcome="error"}
```

Never treat `module.events.published` as the count of completed listeners. One event can have multiple listeners, retries, or rejections due to errors.

### 5.1. Customize Built-In Metrics Instead of Cloning Counters

Spring Modulith supports `ModulithEventMetricsCustomizer` to attach tags to specialized event metrics. Only use tags with a **finite, small, and stable** value set, such as `channel=web|mobile|batch`.

Never put `orderId`, `eventId`, email, or trace ID into metric tags: series cardinality can grow per event, making the metric appear "thousands of times" even without duplicate instrumentation. Fine-grained identifiers belong in structured logs or trace attributes and must follow security rules.

## 6. Scenario 2: `@Observed`/`@Timed` Overlapping Auto-Instrumentation

Spring Boot includes extensive auto-instrumentation: Spring MVC, WebClient/RestClient, Spring Data Repositories, task executors, etc. Spring Boot also supports annotation-based observation (`@Observed`, `@Timed`, `@Counted`, `@NewSpan`) when annotation support is enabled and AOP is available.

A risky example:

```java
@RestController
class OrderController {

    @PostMapping("/orders/{id}/complete")
    @Observed(name = "http.server.requests") // Wrong: duplicates request scope
    void complete(@PathVariable UUID id) {
        orders.complete(id);
    }
}
```

Spring MVC already observes HTTP requests under standard configuration. Annotating the controller with `@Observed` for the same request can create **another observation** alongside the web server observation. If names, tags, and measurements overlap, some queries double-count; if tags differ, you still see two spans/timers for one request.

**Preference:** rely on auto-observation for HTTP and customize names/tags via `ServerRequestObservationConvention` or Spring Boot properties when metrics need adjustments. Reserve `@Observed` for distinct business operations, such as `invoice.generate`, when you genuinely need a measurement separate from HTTP request timing.

In Spring Modulith, a module API method may already produce a module entry span. Adding `@Observed` to that same method can produce both the module span and the annotation span. This is not necessarily an error if each span serves a different purpose, but document the scope clearly; never give them the same metric identity just to "count method calls."

### 6.1. Manual Instrumentation Pattern with Distinct Semantics

```java
@Component
public class BillingEventListener {

    private final ObservationRegistry observations;
    private final BillingService billing;

    public BillingEventListener(
            ObservationRegistry observations,
            BillingService billing) {
        this.observations = observations;
        this.billing = billing;
    }

    @ApplicationModuleListener
    public void on(OrderCompleted event) {
        Observation observation =
            Observation.createNotStarted("billing.order-completed.handle",
                                         observations)
                .lowCardinalityKeyValue("module", "billing")
                .lowCardinalityKeyValue("event.type", "OrderCompleted")
                .start();
        try (Observation.Scope ignored = observation.openScope()) {
            billing.applyOnce(event.eventId(), event.orderId());
        } catch (RuntimeException error) {
            observation.error(error);
            throw error;
        } finally {
            observation.stop();
        }
    }
}
```

This example uses Spring Modulith's `@ApplicationModuleListener` and Micrometer Observation. It measures **the listener method body**, without asserting that an outer transaction committed. Notably, when a listener fails and retries, each **attempt** produces its own measurement: that is meaningful data, not duplicate instrumentation.

If the project already enabled an observation with the same name and scope on the same method via annotation/AOP, **remove one of the two layers**. Keep `Observation` to measure duration and produce tracing/metrics via handlers, without simultaneously creating a duplicate `Timer` or `Counter` for the same measurement.

### 6.2. Check Annotation and Handler Configuration

In projects using a Spring Boot version supporting observation annotations, for example:

```properties
management.observations.annotations.enabled=true
```

If enabled, audit `@Observed`/`@Timed`/`@Counted` across controllers, repositories, module API methods, and listeners. In particular, check whether custom aspects declared by the app instrument those same methods a second time.

Spring Boot already registers a meter observation handler under typical setups. If the application registers another `DefaultMeterObservationHandler` on the **same `ObservationRegistry`/`MeterRegistry`**, verify whether every observation is recorded multiple times. Avoid creating two handlers just to "enable both metrics and tracing": tracing uses its own handler.

## 7. Scenario 3: Meter Collected or Aggregated Multiple Times

In-process metrics can be completely accurate while the dashboard still doubles due to the pipeline:

```mermaid
flowchart LR
    A[Spring Boot /actuator/prometheus] --> S1[Prometheus scrape job A]
    A --> S2[Prometheus scrape job B]
    S1 --> DB[Metric storage / remote write]
    S2 --> DB
    DB --> Q[Dashboard sum without source labels]
```

For example, the same pod is scraped by both a `ServiceMonitor` and a manual `scrape_config`; or two independent Prometheus servers remote-write to the same backend and a query aggregates without controlling replica labels.

Analysis must inspect `job`, `instance`, `pod`, `namespace`, cluster/replica labels, and actual remote-write configuration:

- If a single exporter reports **count = 1**, while the dashboard shows **2**, look for errors in scraping/routing/aggregation.
- If the exporter already shows **count = 2** after a single event, check instrumentation or event execution inside the application first.
- If **two independent instances** exist, a total count of 2 may be correct if each instance processed one event; verify event IDs and desired aggregation level.

`CompositeMeterRegistry` can intentionally forward a metric to multiple backends; that is not automatically a bug. The bug occurs when results from multiple paths are **merged back and summed twice** as if they were independent measurements.

## 8. Step-by-Step Diagnostic Procedure

### Step 1: Define "Once" and Create a Reproducible Case

Pick an operation with clear identity, such as `OrderCompleted(eventId=...)` published once by the publisher. Confirm:

1. The publisher ran once; the publisher's transaction committed.
2. How many listeners are registered and which listeners executed.
3. Whether retries/resubmissions, schedulers, message broker redeliveries, or repeated HTTP calls occurred.
4. Measure **before/after deltas**, rather than reading only an absolute counter that already accumulated earlier increments.

Use `eventId` in logs or traces to locate every execution for the same event. If the event really published twice, the counter incrementing by 2 may be accurate; fix the publisher/delivery path or design idempotency depending on the root cause.

### Step 2: Inspect Meters Directly Inside the App via Actuator

Spring Boot Actuator provides `/actuator/metrics` to inspect meter names and statistics. In a test environment where the endpoint is exposed and authorized:

```bash
curl -sS http://localhost:8080/actuator/metrics
curl -sS http://localhost:8080/actuator/metrics/module.events.published
curl -sS "http://localhost:8080/actuator/metrics/module.events.published?tag=module.identifier:orders"
```

The endpoint accepts **dot-separated Micrometer names**, not Prometheus-converted names. If customized, read the actual name from the initial list.

Note that this endpoint may return measurements **aggregated across meters sharing a name**, with multiple tag sets participating. Use `tag=key:value` to isolate a specific series, and inspect `availableTags` to see which dimensions exist. Do not conclude duplication solely because the endpoint returns an aggregate sum.

Actuator endpoints may not be exposed over HTTP by default and typically require authorization; verify Spring Boot configuration and secure endpoints before remote access.

### Step 3: Inspect `MeterRegistry` and Tags Directly

In tests or diagnostic environments you can use:

```java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.MeterRegistry;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class MeterInspector {

    private static final Logger log = LoggerFactory.getLogger(MeterInspector.class);

    public static void inspectEventMetrics(MeterRegistry registry) {
        registry.getMeters().stream()
            .filter(m -> m.getId().getName().startsWith("module.events.published"))
            .forEach(m -> {
                Meter.Id id = m.getId();
                log.info("name={}, type={}, tags={}",
                    id.getName(), id.getType(), id.getTags());
                m.measure().forEach(measurement ->
                    log.info("measurement={} value={}",
                        measurement.getStatistic(), measurement.getValue()));
            });
    }
}
```

The output helps identify:

- Which meters have **different tags** under the same name.
- Whether a meter is a `COUNTER` or `TIMER`, and what each statistic means.
- Whether instrumentation recorded values in-process.

**Important limitation:** seeing exactly **one** `Meter.Id` does not prove there is only one `increment()` call site. Micrometer reuses meters with identical identity. To trace the source, inspect the code and call sites recording metrics/observations.

Do not put a full meter dump on a production hot path: meter counts can be huge, tag values may carry internal details, and continuous logging adds overhead.

### Step 4: Inspect the Exporter Before Checking Prometheus Queries

If using the Prometheus registry:

```bash
curl -sS http://localhost:8080/actuator/prometheus \
  | grep -E 'module_events_published|billing_order_completed_handle'
```

Inspect raw output to verify values straight at the exporter, especially after one controlled event. For timers, read `_count` and `_sum`, without adding them together. For histograms, each bucket has its own interpretation.

Raw metrics are a snapshot; Counters are cumulative since the process/registry started. Across multiple test runs, read *before* and *after* values rather than expecting the absolute total to equal 1 after every action.

### Step 5: Inspect Series and Scrape Configuration

**Illustrative** Prometheus query assuming the exporter produces `module_events_published_total`:

```promql
module_events_published_total
```

Examine `job`, `instance`, and module labels. To inspect rate by source over a stable window:

```promql
sum by (job, instance) (
  rate(module_events_published_total[5m])
)
```

If the dashboard uses:

```promql
sum(rate(module_events_published_total[5m]))
```

then this sum includes **all series** matching the metric name; when two scrape jobs record the same data under different labels, the sum can double. Fix the scrape source/config to match the intent rather than dividing numbers by 2.

Audit the Targets list and scrape config in Prometheus, `ServiceMonitor`/`PodMonitor` on Kubernetes, remote-write pipelines, and storage deduplication/replica policies. Do not strip real replicas just to shrink a chart: define replica aggregation according to your SLI definition.

### Step 6: Audit All Potential Instrumentation Sites

Search **your own project's source code** for the following patterns (commands are examples for the reader to apply; this lesson assumes no fixed project folder layout):

```bash
rg '@Observed|@Timed|@Counted|@NewSpan' src
rg 'Observation\.createNotStarted|Observation\.start|Timer\.builder|Counter\.builder' src
rg 'increment\(|record\(' src
rg 'DefaultMeterObservationHandler|ObservationHandler|ObservationRegistry' src
rg 'module.events.published|ModulithEventMetricsCustomizer' src
```

Where auto-instrumentation is active, audit Spring Boot/Modulith configuration and aspect creation sites. For each metric suspected of duplication, designate *exactly one* owner. Build a minimal table:

| Metric / Signal Group | Owner | What It Measures | Potential Scope Overlap? |
|---|---|---|---|
| `http.server.requests` | Spring Boot Web server observation | One HTTP server request | Check `@Observed` on controllers |
| `module.events.published` | Spring Modulith | One domain event publication | Check manual counters with identical semantics |
| Module entry span | Spring Modulith Observability | One call through a module API/listener | Check aspects/`@Observed` sharing scope |
| `billing.order-completed.handle` | `billing` application | One listener handling execution | Check Timer/Observation recorded twice |
| `spring.data.repository.invocations` | Spring Data/Boot | One repository invocation | Check custom `@Timed` measuring same method |

### Step 7: Choose an Evidence-Based Fix

Do not disable all instrumentation just to "reduce metric counts". Fix the exact layer causing the problem:

| Root Cause | Where to Fix | Post-Fix Verification |
|---|---|---|
| Custom counter re-counts Spring Modulith event | Remove the custom counter with duplicate semantics; keep the built-in metric | One `publishEvent` increments the relevant counter by exactly 1 |
| `@Observed` on a controller already instrumented by Web MVC | Remove annotation for the same scope; use a convention to add tags if needed | One HTTP request is measured once and retains useful traces |
| `@Observed` and manual Observation both wrap a listener | Keep one observation layer with a clear name/scope | One listener execution produces the expected measurement count |
| Metric observation handler registered multiple times | Keep one appropriate meter observation handler in the registry | Each completed Observation records one measurement |
| Both `Timer` and Counter count method invocations | Use `Timer.count`, or dedicate the counter to a distinct meaningful event | "Execution count" is not summed twice |
| Two scrape jobs target the same exporter | Fix discovery/scrape or proper deduplication | Raw exporter unchanged; backend query returns accurate level |
| Event genuinely published/retried twice | Fix publisher or idempotency handling; measure attempts separately | Logs/registry clearly distinguish each event and attempt |
| Unintended tag differences | Standardize conventions/low-cardinality tags | Series group properly without losing needed dimensions |

## 9. Reproduction Example: One `Meter.Id` Incremented Twice

This is a **minimal, runnable example with Micrometer and JUnit 5** proving that two instrumentation paths sharing an ID write to the same counter. It does not depend on Spring Modulith; it illustrates Micrometer's registry mechanism.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class DuplicateInstrumentationTest {

    @Test
    void twoInstrumentersCanIncrementTheSameMeter() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            Counter fromFramework = Counter.builder("demo.orders.published")
                .tag("event.type", "OrderCompleted")
                .register(registry);

            Counter fromCustomListener = Counter.builder("demo.orders.published")
                .tag("event.type", "OrderCompleted")
                .register(registry);

            // Same name + tags are reused within one registry.
            assertSame(fromFramework, fromCustomListener);
            assertEquals(1, registry.getMeters().size());

            // Simulate two instrumentation paths for a single event publication.
            fromFramework.increment();
            fromCustomListener.increment();

            assertEquals(2.0, fromFramework.count(), 0.00001);
        }
    }
}
```

**Explanation:** the meter table has exactly one entry; yet the counter still holds `count=2`. Therefore, merely counting series or checking that "only one meter exists" is not enough to rule out duplicate instrumentation.

After removing the second manual instrumentation path:

```java
fromFramework.increment();
// Do not call fromCustomListener.increment() for the same event.
assertEquals(1.0, fromFramework.count(), 0.00001);
```

This second snippet illustrates the fix if run in a separate test or fresh registry; do not replace the `count=2` assertion inside the first test with `count=1` on the same registry that was incremented twice.

### 9.1. Integration Testing with Spring Modulith

Create a module test or `@SpringBootTest` with a configured `MeterRegistry` actually wired for observations. Do not assume a test with a bare `ObservationRegistry` automatically produces metrics: an appropriate meter observation handler or Spring Boot auto-configuration is required.

Recommended test scenario:

1. Read `module.events.published` at **a specific tag set** before publishing the event.
2. Publish one `OrderCompleted` with a unique `eventId` and verify the publisher ran once.
3. Re-read the counter and assert a delta of 1 in **a test free of interfering concurrent publications**. If background async/batch jobs exist, isolate or use dedicated test metrics.
4. If listeners exist, measure listener execution counts and the `event publication registry` separately: they may differ from publish counts if retries or multiple subscribers occur.
5. Temporarily add a manual instrumenter in a test config to reproduce a delta of 2; remove it and re-run to confirm the true root cause is fixed.
6. When testing traces/spans, assert observations with the expected scope/name and corresponding parent-child spans, rather than using HTTP request counts as module invocation counts.

With Spring Modulith, `@ApplicationModuleTest` can be helpful when isolating the `orders` or `billing` module; the scope of loaded beans determines which listeners/aspects are active, so compare test findings against production configuration before concluding.

### 9.2. Avoiding Test and Registry Skew

- Do not read cumulative counters left over from earlier tests if sharing an `ApplicationContext`/registry.
- Do not run a "single event" test concurrently with scheduled jobs emitting events with the same tags.
- Do not mix Prometheus-converted names with original Micrometer names when calling `MeterRegistry.find(...)`.
- If a metric is lazily created on first execution, the counter may not exist before publishing; use 0 as the baseline when absence is expected, and query with the exact same tag set afterward.
- Do not assert on exported span/trace ordering in async tests without awaiting proper completion conditions.

## 10. Recognizing Abnormal Metric Counts in Operations

### 10.1. Symptom: `module.events.published` Is Double the Publisher Logs

Three priority hypotheses:

1. The publisher really ran twice; events repeated due to retries or duplicate HTTP requests.
2. A manual counter or custom aspect records the same semantics as the auto metric.
3. The monitoring system collects the same counter twice.

**Distinguishing evidence:** compare actual `publishEvent` calls by `eventId`, deltas in `MeterRegistry` or Actuator, raw exporter output, and backend queries. Working outward from inside the application narrows down the fault.

### 10.2. Symptom: Two Identical Spans for One Module Method

Inspect Spring Modulith's module entry span alongside `@Observed`/`@NewSpan`, AOP advice, and manual observations. Two spans can be valid parent/child layers if they measure different layers of work. If both genuinely observe the exact same code block with identical names and attributes, keep one layer.

Trace sampling and context propagation cause visible span counts to **not necessarily equal** event counts or request counts. Context propagation alters links between spans, but is not itself a counter increment mechanism.

### 10.3. Symptom: Timer Count Increments by 2, Event Counter Only by 1

If the Timer measures listener duration while the counter measures **published** events, the two values measure different activities. The listener may have retried, or multiple listeners may consume the same event; check method execution counts. If only one execution occurred, inspect manual Timers + `@Observed` on the same scope or two advice layers recording the Timer.

### 10.4. Symptom: Only One Dashboard Is Wrong While Actuator Is Right

Likely causes lie in series labels, PromQL queries, summing series with different tags, or duplicated scrape/remote-write ingestion. Inspect the dashboard query and raw exporter before deleting instrumentation code unverified.

### 10.5. Symptom: Series Count Explodes Even Though Event Rate Is Normal

Check high-cardinality tags such as `orderId`, `eventId`, or URLs containing IDs. When every event creates a new tag value, series count explodes even though each event is counted once. Fix tag design using bounded value sets; move high-cardinality details to logs/traces. This is a **cardinality** bug, not double-counting a metric.

## 11. Post-Fix Acceptance Checklist

| Criterion | Evidence to Collect |
|---|---|
| One domain event publication is counted once by the chosen aggregate counter | `module.events.published` delta at the specified tag set |
| Per-event-type counters are not mistakenly summed with the aggregate counter | Dashboard/query displays each metric separately |
| One processing scope records the exact number of executions | Timer `count` or Observation/trace by scope name |
| Retries can be distinguished from duplicate instrumentation | Logs with `eventId` and attempt count; registry publication records |
| No annotations unintentionally overlap auto-instrumentation | Audited list of `@Observed`, `@Timed`, aspects/handlers |
| Metric tags remain stable | No user/order/event IDs used as low-cardinality tags |
| Monitoring pipeline does not unintentionally scrape the same exporter twice | Target list, labels, remote-write config, and queries |
| Module graph/tracing remain useful | Modulith Actuator and cross-module interaction spans still render properly |
| Diagnostic capability is preserved | Clear error/latency metrics, logs, or spans for listener failures |

**Hands-on exercise:** in a two-module application (`orders` and `billing`), intentionally add `RedundantOrderEventCounter` to a flow with Spring Modulith observability enabled. Publish exactly one event, collect counter deltas at Actuator and raw Prometheus; remove the duplicate instrumenter and compare. Then configure a second scrape job and demonstrate that the exporter value remains unchanged while backend queries can double. Finally, introduce a listener retry and confirm how to distinguish **multiple valid executions** from **double-counting a single execution**.

This exercise is complete when the learner identifies whether the fault lies in the **application**, **multiple series**, **collection pipeline**, or **business retries** using concrete evidence, assigns a clear metric owner, and preserves essential Spring Modulith observability signals.

## 12. References

- [Spring Modulith – Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module Actuator endpoint, module entry spans, `module.events.published` metric, and `ModulithEventMetricsCustomizer`.
- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event listeners, publication registry, retries, and publication states.
- [Spring Boot – Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): metric auto-configuration, Actuator metrics endpoint, tags, and differences between original meter names and exporter names.
- [Spring Boot – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): annotation observability and duplication when observing already auto-instrumented components.
- [Micrometer – Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): `ObservationRegistry`, `DefaultMeterObservationHandler`, and Timers/counters/long-task timers from Observations.
- [Micrometer – Registry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html): meter registry, composite registry, and meter identity.
- [Micrometer – Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): Counters and why Timers already track execution counts.
