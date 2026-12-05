# Low-Cardinality Key Value and High-Cardinality Key Value

In Spring Boot using **Spring Modulith**, a business request can cross application modules such as `order`, `inventory`, and `payment`. When an order placement request is slow, operators need two different kinds of information:

- **Information for aggregation:** in the last 10 minutes, how many `order.place` operations from the `web` channel failed, and what is the p95 latency?
- **Information for investigating a single execution:** which order ID was tied to the operation, which span in the corresponding trace took the most time, and which payment step failed?

The Micrometer **Observation API** splits metadata into two groups: **low-cardinality key values** and **high-cardinality key values**. Picking the right group lets you produce aggregatable metrics and sufficiently detailed traces without exploding the number of time series.

This lesson belongs to the **Observation API** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. The module uses Spring Modulith to generate application module boundary documentation and observe interactions across parts of a Spring Boot application through the module graph, Actuator, event metrics, tracing, and context propagation. These two key-value groups form the foundation for designing meaningful, economical, and safe telemetry.

After this lesson, you will be able to:

1. Explain `Observation`, `ObservationRegistry`, `ObservationHandler`, and `KeyValue`.
2. Distinguish low/high cardinality by **how many values can appear**, not just by field name.
3. Use `lowCardinalityKeyValue(...)` and `highCardinalityKeyValue(...)` in Java code.
4. Predict which metadata can appear in Micrometer metrics and spans.
5. Inspect telemetry via Spring Boot Actuator, Prometheus, and a tracing backend.
6. Apply this classification to module/event metrics without putting individual business IDs into metric tags.

## 1. Observation API and the Key-Value Concept

In Micrometer, an **Observation** represents an operation with a start and an end—for example, handling `POST /orders`, calling a module API, or running the `order.place` business operation. An observation has a **name**, **context**, **lifecycle**, and **metadata**.

A **key value** pair consists of:

- **Key:** attribute name, such as `app.module`, `order.channel`, or `order.id`.
- **Value:** attribute value for a single execution, such as `order`, `mobile`, or a specific order ID.

Example:

```text
Observation name: shop.order.place

app.module    = order
order.channel = mobile
order.id      = ORD-2026-1042
```

All three pairs are valuable for diagnostics, yet their usage differs: `app.module` and `order.channel` have small value sets; `order.id` typically changes per order.

Micrometer provides two corresponding methods:

```java
observation.lowCardinalityKeyValue("app.module", "order");
observation.highCardinalityKeyValue("order.id", "ORD-2026-1042");
```

These are two metadata classifications in the Observation API. They are **not** two different Java variable types; logically, both remain string key/value pairs.

### Participating Components

| Component | Role |
| --- | --- |
| `Observation` | Represents a recorded operation; supports start, scope, error, stop |
| `Observation.Context` | Carries operation information and attached key values |
| `ObservationRegistry` | Registers configuration and handlers for observations |
| `ObservationHandler` | Reacts to observation lifecycle to produce metrics, spans, or other processing |
| `ObservationConvention` | Standardizes observation naming and how key values are extracted per context type |
| `KeyValue` / `KeyValues` | Represents one or more metadata pairs |
| Micrometer Meter Registry | Records meters (timers, counters, etc.) with permitted labels |
| Micrometer Tracing bridge | Turns observations into spans when tracing is configured |

Having `ObservationRegistry` on the classpath **does not guarantee** the backend receives data. Viewing metrics requires an appropriate handler/registry; viewing traces requires a tracing bridge, exporter, sampling, and collector/backend.

## 2. What Is Cardinality?

**Cardinality** is the number of distinct values an attribute can take within the observed dataset. In observability, teams primarily watch the **number of distinct label combinations** that create time series.

Examples:

| Key | Sample Values | Expected Cardinality | Common Classification |
| --- | --- | --- | --- |
| `app.module` | `order`, `inventory`, `payment` | Small, determined by architecture | Low |
| `order.channel` | `web`, `mobile`, `pos` | 3 | Low |
| `operation.result` | `success`, `failure` | 2 | Low |
| `http.method` | `GET`, `POST`, `PUT` | Small, bounded | Low |
| `http.route` | `/orders/{id}`, `/payments/{id}` | Usually bounded by route templates | Low |
| `order.id` | One ID per order | Grows with order volume | High |
| `customer.id` | One ID per customer | Potentially very large | High; also sensitive |
| Raw `http.url` | `/orders/1001`, `/orders/1002`... | Potentially unbounded | High |
| `exception.message` | Free-form runtime error text | Uncontrolled | High; generally avoid logging verbatim |

**Low cardinality** means a key value belongs to a group with a **small and reasonably bounded** number of values. **High cardinality** means the value set can be very large or practically unbounded.

Notice that having a similar key name does not guarantee similar cardinality. `http.route=/orders/{id}` is a stable route template, whereas `http.url=/orders/20261042` changes on every request. Likewise, `error.type=payment_declined` is usually finite, whereas `error.message=Payment declined for card ...` can have endless variations and contain protected data.

## 3. Where Do Low-Cardinality Key Values Go?

In the standard Spring Boot/Micrometer Observation model:

- **Low-cardinality key values** are used as **metric tags** and can also be attached as **span attributes/tags** when a tracing handler is active.
- **High-cardinality key values** are intended for **traces** and are excluded from meter tags by the standard meter observation handler.

```mermaid
flowchart TD
    OP["Observation: shop.order.place"]
    LOW["Low: app.module=order; channel=web; result=success"]
    HIGH["High: order.id=ORD-1042"]
    METER["Metrics: timer shop.order.place with low tags"]
    SPAN["Trace span: low + high attributes"]
    OP --> LOW
    OP --> HIGH
    LOW --> METER
    LOW --> SPAN
    HIGH --> SPAN
```

The diagram depicts the **expected flow when matching handlers are configured**. Not every installation has a tracing exporter; a span may be unsampled or fail to ship. Placing a key value on an observation also does not automatically write it to logs.

### Example Meter Set from an Observation

If you create an observation named `shop.order.place` with:

```text
Low:
  app.module       = order
  order.channel    = mobile
  operation.result = success

High:
  order.id         = ORD-1042
```

A meter/timer can store count, total time, and max time for the group:

```text
name: shop.order.place
tags:
  app.module       = order
  order.channel    = mobile
  operation.result = success
measurements:
  COUNT
  TOTAL_TIME
  MAX
```

`order.id` **is not used to create a separate metric series for order ORD-1042** when using the standard meter observation handler. Each order can have a new ID; putting IDs into tags risks making the metrics system impossible to aggregate efficiently.

In a tracing backend, the corresponding span can additionally carry `order.id=ORD-1042` to investigate a single run. Deciding to send order IDs to a tracing backend must still comply with data policies and access controls.

## 4. Why Is High Cardinality Dangerous for Metrics?

A time series is typically identified by **metric name + label set + collection source**. Each distinct combination of label values can create a distinct time series.

Suppose timer `shop.order.place` has three low-cardinality labels:

| Label | Illustrative Value Count |
| --- | ---: |
| `app.module` | 4 |
| `order.channel` | 3 |
| `operation.result` | 2 |

If every combination appears, these three dimensions alone can create at most:

\[
4 \times 3 \times 2 = 24 \text{ label combinations.}
\]

Suppose the system runs across 5 instances and the backend also distinguishes `instance`; the series count can reach roughly `24 × 5 = 120` for a single metric name before adding other labels. These numbers simply illustrate the combinatorial multiplication principle.

If you add `order.id` with 100,000 distinct values to **metric tags**, the series count can jump by tens or hundreds of thousands depending on actual combinations. When that happens:

- The registry must hold many meters/series and consume extra memory.
- Prometheus or the metrics backend must ingest, index, and store far more time series.
- Queries and dashboards become hard to aggregate, slow, or expensive.
- Alerts can become brittle if expressions fail to account for newly emerging labels.

**Tag design rule:** metric tags should describe **stable business groupings**, whereas attributes identifying **a specific entity** are normally unsuitable as metric tags.

### Is High Cardinality in Traces Free?

No. Traces also incur storage, network transfer, indexing, and search costs; high-cardinality values can also carry personal data or secrets. Just because the Observation API permits high cardinality does not mean all data belongs in spans.

A simulated `order.id` can help locate a trace, yet in real systems check:

1. Is sending the ID to the tracing backend permitted?
2. Does the backend/collector have appropriate retention and access controls?
3. Can it be replaced by a correlation ID free of sensitive data?
4. Is searching by ID truly necessary, or is lookup via logs/transaction database already sufficient?

Strictly avoid putting passwords, tokens, payment card numbers, raw emails, or sensitive request payloads into traces merely because they fall under high cardinality.

## 5. Java Example: Attaching Both Key-Value Types During Order Placement

Suppose the `order` module handles a `PlaceOrder` command containing `orderId` and `channel`. This module calls public APIs of `inventory` and `payment`.

```java
package com.example.shop.order;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.Locale;
import org.springframework.stereotype.Service;

@Service
class OrderPlacementService {

    private final ObservationRegistry observationRegistry;
    private final InventoryPort inventory;
    private final PaymentPort payment;

    OrderPlacementService(
            ObservationRegistry observationRegistry,
            InventoryPort inventory,
            PaymentPort payment) {
        this.observationRegistry = observationRegistry;
        this.inventory = inventory;
        this.payment = payment;
    }

    void place(PlaceOrder command) {
        Observation.createNotStarted("shop.order.place", observationRegistry)
                .contextualName("place order")
                .lowCardinalityKeyValue("app.module", "order")
                .lowCardinalityKeyValue(
                        "order.channel",
                        command.channel().name().toLowerCase(Locale.ROOT))
                .highCardinalityKeyValue(
                        "order.id",
                        command.orderId().toString())
                .observe(() -> {
                    inventory.reserve(command.orderId());
                    payment.capture(command.orderId());
                });
    }
}
```

**Snippet assumptions:** `PlaceOrder`, `InventoryPort`, and `PaymentPort` are domain types defined by the application; the example cannot compile standalone without them. The observation calls follow Micrometer Observation integrated with Spring Boot. In systems with automatic Spring Modulith observability, check which module calls already emit spans before adding manual observations to avoid duplicate telemetry.

Step-by-step explanation:

1. `Observation.createNotStarted(...)` creates an unstarted observation.
2. `contextualName(...)` supplies a readable name in tracing views; metric names still derive from the observation name and applied convention.
3. `lowCardinalityKeyValue("app.module", "order")` creates a module grouping tag with a bounded value count.
4. `lowCardinalityKeyValue("order.channel", ...)` turns an enum into a fixed set of values such as `web`, `mobile`, `pos`.
5. `highCardinalityKeyValue("order.id", ...)` adds per-execution detail, **not used as a metric label**.
6. `observe(...)` starts the observation, opens scope, runs business code, records thrown exceptions properly, closes scope, and stops the observation.

If `inventory.reserve(...)` or `payment.capture(...)` creates child observations/spans within the same tracing context, they can appear underneath the `shop.order.place` span. This is a **runtime relationship**; the API does not create or validate edges on the module graph.

### Why Choose `order.channel` as Low and `order.id` as High?

| Attribute | Example | Expected Value Count | Choice |
| --- | --- | --- | --- |
| `app.module` | `order` | Bounded number of modules | Low |
| `order.channel` | `mobile` | Enum with 3 values | Low |
| `order.id` | `ORD-2026-1042` | Grows with order count | High if policy permits |
| `customer.email` | `example@example.com` | Very large and sensitive | **Do not include in default telemetry** |

When span lookup by `order.id` is unnecessary or disallowed by data policy, **omit the high-cardinality attribute altogether**. There is no requirement to attach both key-value types to every observation.

## 6. Adding Success/Failure Status at the Right Time

Order placement can succeed or fail. Status usually fits low cardinality because there are only a few values such as `success`, `failure`.

If you need to attach the outcome **after processing**, manage the observation lifecycle with `start()`, `openScope()`, and `stop()`:

```java
Observation observation = Observation
        .createNotStarted("shop.order.place", observationRegistry)
        .lowCardinalityKeyValue("app.module", "order")
        .highCardinalityKeyValue("order.id", command.orderId().toString())
        .start();

try (Observation.Scope scope = observation.openScope()) {
    inventory.reserve(command.orderId());
    payment.capture(command.orderId());
    observation.lowCardinalityKeyValue("operation.result", "success");
} catch (RuntimeException ex) {
    observation.lowCardinalityKeyValue("operation.result", "failure");
    observation.error(ex);
    throw ex;
} finally {
    observation.stop();
}
```

The snippet above is **code inside an existing method** that already has `observationRegistry`, `command`, `inventory`, and `payment`; it is not a complete class. Calling `observation.error(ex)` records the failure for supporting handlers, while `throw ex` preserves business error behavior.

**Timing note for tags:** for many ordinary meters, low-cardinality keys can be collected when the observation stops; however, some handlers/meters, such as long-task timers, use tags **already present at start time**. Therefore, whenever possible, set grouping key values like module/channel **before `start()`**. Values only known after completion may require a custom convention or separate observation strategy, depending on instrumentation.

If the system needs detailed error categorization, use finite error codes such as `payment_declined`, `stock_unavailable`, or `unexpected`. Never use `ex.getMessage()` as a low-cardinality tag: exception messages can contain unbounded strings or sensitive data.

## 7. Distinguishing from Spring Modulith Module Observations

Spring Modulith can observe interactions between application modules. When calling from one module's public API into another module, instrumentation can create an observation/span for the **module boundary**.

An illustrative trace:

```text
Trace T1
└── HTTP POST /orders
    └── shop.order.place             [app.module=order]
        ├── inventory.reserve        [module=inventory]
        └── payment.capture          [module=payment]
```

The span names and bracketed attributes are **illustrative data**: actual Spring Modulith key names and manually instrumented names can differ by version/config. Not every Java method is observed automatically. Therefore:

- **Module graph** identifies which modules exist and which structural dependencies were detected.
- **Observation/trace** shows instrumented work during a single execution.
- **Low-cardinality key values** help group by module, operation type, result, or channel.
- **High-cardinality key values** can help investigate a specific execution if the backend stores that data.
- **Context propagation** decides whether spans on another thread/message retain linkage to the original trace.

When handling events with `@ApplicationModuleListener` or an async executor, an event may land in a different trace or lack a span if context is not propagated. Adding `order.id` to an observation in the publishing module **does not automatically propagate it to the listener**, extend scope, or turn that attribute into a trace ID. For durable correlation, use an event ID or business key in payloads/logs per data policy alongside proper propagation.

### Are the Observation API and Event Metrics Customizer the Same?

No. Both relate to cardinality concepts, yet act on different targets:

| Mechanism | Target Being Modified | Result |
| --- | --- | --- |
| `Observation.lowCardinalityKeyValue(...)` | Observation of an operation | Low-cardinality metadata for metrics and possibly spans |
| `Observation.highCardinalityKeyValue(...)` | Observation of an operation | High-cardinality metadata for tracing |
| `ModulithEventMetricsCustomizer` | Micrometer `Counter.Builder` for Modulith's dedicated event metric | Customizes **metric tags** on event counters |
| Spring Modulith module instrumentation | Calls crossing application module boundaries | Automatic observations/spans as supported |

When using `ModulithEventMetricsCustomizer`, add **only low-value-count tags** to counters. Do not confuse this API with adding high-cardinality attributes to spans for individual event publications.

## 8. Inspecting Data via Actuator and Tracing Backends

Suppose the Spring Boot app has Actuator and a suitable meter registry/tracing bridge. Locally, you can expose endpoints needed for study:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
  tracing:
    sampling:
      probability: 1.0
```

`management.tracing.sampling.probability=1.0` suits **low-traffic local environments** for easier trace discovery; production must balance sampling, cost, and data policy. Configuring sampling **does not automatically install an exporter/collector**.

Place a test order, then check Actuator:

```bash
curl -s http://localhost:8080/actuator/metrics
curl -s http://localhost:8080/actuator/metrics/shop.order.place
```

If the observation was recorded by a meter handler, an **illustrative** response might contain:

```json
{
  "name": "shop.order.place",
  "measurements": [
    { "statistic": "COUNT", "value": 1.0 },
    { "statistic": "TOTAL_TIME", "value": 0.15 },
    { "statistic": "MAX", "value": 0.15 }
  ],
  "availableTags": [
    { "tag": "app.module", "values": ["order"] },
    { "tag": "order.channel", "values": ["mobile"] }
  ]
}
```

Treat this response solely as a **sample to read**, not live output. Measurements, units, extra tags, and meter names vary by registry/handler and configuration. `order.id` will **not appear in `availableTags`** for a standard meter handler simply because it was attached as high-cardinality on the observation.

### Viewing in Prometheus

With a Prometheus registry and `/actuator/prometheus`, `shop.order.place` is typically converted to Prometheus naming conventions. A timer can export series such as:

```text
shop_order_place_seconds_count
shop_order_place_seconds_sum
shop_order_place_seconds_max
```

Exact names vary by Micrometer version, naming convention, and percentile/histogram config. Inspect the **actual** output before building PromQL.

For example, if the count series is named `shop_order_place_seconds_count` with label `order_channel`:

```promql
sum by (order_channel) (
  rate(shop_order_place_seconds_count[5m])
)
```

This query expresses the completion rate of observations per channel over a time window. To measure p95, configure appropriate histogram/SLO buckets and query the actual bucket metric; **you cannot derive an accurate p95 solely from `COUNT` and `TOTAL_TIME`**.

### Viewing in a Tracing Backend

With a Micrometer Tracing bridge + exporter + collector/backend configured, search for a trace of `shop.order.place`:

- Low-cardinality attributes may include `app.module=order` and `order.channel=mobile`.
- High-cardinality attributes may include `order.id=ORD-2026-1042` if attached, unfiltered, and the span was sampled/exported.
- `traceId`/`spanId` establish execution linkage; they are **different** from `order.id`.
- If an attribute is missing, check sampling, tracing handler, exporter, and filters instead of assuming the API is broken.

**Use at least two perspectives** in practice: Actuator/metrics to verify low cardinality, and a tracing backend to verify high cardinality.

## 9. Common Tags, Conventions, and Attribute Governance

Spring Boot can configure shared low-cardinality key values via properties:

```yaml
management:
  observations:
    key-values:
      application: shop-modulith
      environment: staging
```

These stable attributes are useful for slicing telemetry by service and environment. However, `environment` is just a self-declared label; it does not replace deployment config or prove traces are reaching the right collector.

For multiple observations of the same kind, consider using `ObservationConvention` to centralize naming rules and produce `KeyValues` from an `Observation.Context`, rather than letting every class attach keys differently. For instance, a team can agree on a convention table:

| Standard Key | Meaning | Source | Cardinality |
| --- | --- | --- | --- |
| `app.module` | Application module identifier | Module metadata | Low |
| `operation.result` | Business outcome | Finite status code | Low |
| `order.channel` | Order channel | Normalized enum | Low |
| `order.id` | Order ID | Business command | High if permitted |
| `event.id` | ID of a specific event publication | Event metadata | High if permitted |

Maintain an **approved key registry** documenting data types/expected value ranges, origin, retention policy, and owner. Changing `order.channel=mobile` to `order.channel=app` splits time series on dashboards; label changes should be reviewed alongside alerts and runbooks.

### Distinguishing Key from Value

A key with a **fixed name** can still be high cardinality if its values have huge variation. For example, the key `order.id` is always the same string, yet its values change per order. Conversely, `app.module` may take only a handful of values in an application even when users send millions of requests.

Therefore, the low/high criterion **depends primarily on the number of distinct values of the key/value pair**, not key length, String type, or whether a field comes from a domain event.

## 10. Common Pitfalls and Correct Interpretation

| Symptom / Misconception | Correct Understanding and Check |
| --- | --- |
| "Put `order.id` in low tags to look up individual orders." | Likely creates excessive time series; use controlled high attributes or logs/correlation stores. |
| "High-cardinality keys will appear in Prometheus because they were attached to the observation." | Standard meter observation handlers do not turn high-cardinality keys into meter tags. |
| "Low cardinality is only for metrics." | In Spring Boot/Micrometer tracing, low key values can feed both metrics **and** traces. |
| "A key is always low or high regardless of data." | You must inspect actual value sets and how they grow. |
| "Same trace ID means same module." | One trace can span multiple modules; traces show runtime execution, modules are architectural boundaries. |
| "Setting `sampling=1.0` guarantees traces appear in the UI." | You also need tracing handler/bridge, exporter, collector, backend, and working connectivity. |
| "Tag missing from meter means the observation did not run." | Check meter handler, filters, tag timing, and exact meter name. |
| "Adding high cardinality automatically links async listeners to the original request." | Context propagation or explicit correlation is required across executors/brokers. |
| "Exception message is a reasonable status tag." | Messages can have unbounded values and sensitive info; use finite error codes instead. |
| "A metric with low tags is completely safe." | Low cardinality does not sanitize sensitive content; still review values and access controls. |

### Troubleshooting Flow When a Tag Is Missing

```mermaid
flowchart TD
    A["Expected key value is missing"] --> B{"Was Observation created/run?"}
    B -->|No| C["Check code and execution path"]
    B -->|Yes| D{"Checking metric or trace?"}
    D -->|Metric| E{"Is it low-cardinality?"}
    E -->|No| F["Do not put high-cardinality in metric labels"]
    E -->|Yes| G["Check MeterRegistry, handler, tag timing, endpoint"]
    D -->|Trace| H["Check bridge, sampling, exporter, backend"]
    H --> I["Check filters and span attributes"]
```

When running multiple instances, Actuator on a single process only reports that process's metrics. For system-wide aggregation, Prometheus or a metrics backend must scrape and group by labels such as `service`, `instance`, and `environment`.

## 11. Hands-On Exercise: Designing Metadata for an Order Flow

**Context:** A Spring Modulith application has `order`, `inventory`, and `payment` modules. The order command carries `orderId`, `channel`, and `customerEmail`; outcome is `success` or `failure`.

Perform these steps:

1. **Create a classification table:** specify low / high / do-not-collect for `app.module`, `order.channel`, `operation.result`, `order.id`, and `customerEmail`. Explain cardinality bounds, sensitivity, and operational needs.
2. **Create the observation:** write code using `Observation.createNotStarted("shop.order.place", registry)`, attach low keys for module/channel and a high key for a simulated ID if permitted. Close scope and stop properly or use `observe(...)`.
3. **Test two channels:** send three `web` requests and two `mobile` requests. Check `/actuator/metrics/shop.order.place` for available tags and how counters/timers group results.
4. **Inspect traces:** open a sampled `shop.order.place` span; identify low tags, high attributes, `traceId`, and any child spans corresponding to other modules.
5. **Test error handling:** have `payment.capture` throw an exception. Confirm the exception is not swallowed and `operation.result` takes a finite code rather than the message text.
6. **Evaluate cardinality:** simulate 10,000 order IDs. Explain why metrics still stay within a few series when IDs sit in high attributes, yet the tracing backend still pays the cost of exporting many spans.
7. **Test asynchronously:** publish `OrderPlaced` to a listener. Verify propagation across the executor and explain why `order.id` on the initial span does not automatically become a tag on the listener span.
8. **Reconcile with the module graph:** verify `order` has valid structural relationships with `inventory`/`payment`; use traces to inspect individual flows and metrics to evaluate aggregate runs.
9. **Review data governance:** identify storage location, retention, and attribute access rights; strip email/tokens/sensitive identifiers from telemetry if unapproved.

**Expected outcome:** learners distinguish data for **group aggregation** from data for **investigating a single execution**; code avoids generating high-cardinality metric tags; and both low and high key values are verified through the proper runtime signals.

## 12. Production Principles

For every business observation, ask: **which dimensions do we need to aggregate by, and how much detail do we need during incident investigation?**

- Put into **low-cardinality keys** the finite, stable grouping dimensions needed for dashboards/alerts, such as module, operation, channel, and outcome.
- Put into **high-cardinality keys** a small amount of targeted detail permitted by security policy, such as a synthetic correlation ID.
- **Keep secrets and unnecessary personal data out of both groups.**
- Avoid dynamic tags such as UUIDs, raw paths, exception messages, and free-form user input in metrics.
- Confirm instrumentation and exporters actually run; check sampling, pipelines, cardinality/cost, and retention per environment.
- Keep key names consistent across modules, module graph documentation, dashboards, and alerts; evaluate impact before changing conventions.

A well-designed observation lets **metrics answer the overall health picture** while **traces reveal single-request details**. Combined with the module graph and Spring Modulith tools, these two key-value categories help teams understand not only how the system behaves, but also which module boundaries that behavior traverses.

## References

- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): official examples of `lowCardinalityKeyValue(...)` and `highCardinalityKeyValue(...)`, and how both flow into metrics/traces.
- [Micrometer — Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): Observation API, observation lifecycle, and cardinality concepts.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): handlers, meter tags, conventions, and when metadata is read.
- [Micrometer Tracing — Configuring with Observation](https://docs.micrometer.io/tracing/reference/configuring.html): illustrates a single observation producing metrics and spans with different tag sets.
- [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html): `ObservationContext`, `ObservationHandler`, and `ObservationConvention`.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module instrumentation and runtime observability telemetry.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): inspecting meters via Actuator, registry, and Prometheus.

**Note:** Java snippets, YAML configurations, span names, and metric outputs in this lesson are learning samples and must be adapted to your actual BOM, observability setup, and data governance policies.
