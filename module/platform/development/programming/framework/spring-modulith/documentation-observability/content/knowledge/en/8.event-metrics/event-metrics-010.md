# Differences between event publication metrics and event processing metrics

In a **Spring Boot** application using **Spring Modulith**, recording “100 events published” does not mean “100 events processed successfully”. An event might have zero listeners, multiple listeners, asynchronous execution, errors followed by retries, or be received by a listener whose external side effect still fails. Therefore, **publication metrics** and **processing/consumer metrics** must be separated from how you ask questions all the way to instrumentation, calculations, and reading dashboards.

This lesson belongs to the **Event metrics** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** learning module. Within the goal of using Spring Modulith to generate application module boundary documentation and observe interactions, this lesson focuses on **how far event counts can be trusted**. Related building blocks include the **module graph**, **Actuator**, **Event Publication Registry**, **tracing**, and **context propagation** to verify what truly happens while the system runs.

> **Version scope:** The lifecycle `PUBLISHED / PROCESSING / COMPLETED / FAILED / RESUBMITTED` applies to Spring Modulith **2.0+**; `ABANDONED` was added in **2.2**. Configuration examples assume a project using Spring Modulith **2.2** with a compatible Spring Boot version and dependency management via a BOM or equivalent. For older releases, verify against the documentation for your version.

## 1. Learning objectives

After this lesson, you can:

1. State precisely what Spring Modulith measures via `module.events.published` and per-event-type metrics.
2. Distinguish **one event emission**, **one publication targeting one listener**, **one listener execution attempt**, and **one successful listener completion**.
3. Explain why two listeners receiving the same event can yield two different processing states even though the publication counter records only one publish.
4. Understand publication statuses in the **Event Publication Registry** and the impact of failures, retries, restarts, and transactions.
5. Design event-processing metrics with Micrometer `Counter` and `Timer` using clear definitions, without confusing custom metrics with Modulith's built-in metrics.
6. Interpret scenarios like “published rises while processing stays flat”, “retries increase attempts”, and “completed record count differs from metrics”.
7. Combine counters, the publication registry, logs, module entry spans, and the module graph to diagnose event-driven incidents.

## 2. Defining the four counting units accurately

This is the most critical starting point:

| Unit | When does it increment/change? | What does it represent? |
| --- | --- | --- |
| **Event published** | When the application publishes an event through an instrumented path | One event **emission** |
| **Per-listener publication record** | When the registry registers the event for an eligible target listener | One **obligation to deliver the event to one listener** |
| **Listener attempt** | When a listener begins/executes a processing run | One processing **attempt**, potentially including retries |
| **Listener completion** | When the registry mechanism recognizes the listener completed successfully | One publication **completed per registry rules** |

One event can produce **multiple publication records** if multiple eligible transactional listeners exist. One publication record can have **multiple attempts** if it fails and is resubmitted. One attempt may fail while a subsequent attempt succeeds; therefore:

~~~text
events_published  ≠  publications_per_listener
publications_per_listener ≠ listener_attempts
listener_attempts ≠ successful_completions
~~~

The `≠` symbol here denotes **quantities that are not equivalent by default**, rather than claiming their numeric values must always differ.

### 2.1. Short example: one event, two listeners

An e-commerce system publishes `OrderPlaced` for two application modules to handle:

- `inventory` receives the event to reserve stock.
- `notification` receives the event to send an alert.

~~~mermaid
flowchart LR
    O["Orders module<br/>publish OrderPlaced"]
    R["Event Publication Registry<br/>2 listener-target publications"]
    I["Inventory listener"]
    N["Notification listener"]
    M["Publication metric<br/>1 event published"]
    O -->|"publish 1 event"| M
    O -->|"persist record per target<br/>if transaction valid"| R
    R --> I
    R --> N
    I -->|"completed"| C["COMPLETED"]
    N -->|"error"| F["FAILED"]
    F -->|"resubmit"| N
~~~

The diagram illustrates **one event published once** while the registry can create **two delivery obligations**. When `inventory` succeeds and `notification` fails, the publish metric does not automatically become “0 successful events” or “1 failed processing”.

If the publisher is inside a transaction, calling `publishEvent(...)` can occur **before the transaction commits**. Counting publications at emit time does not by itself prove the transaction ultimately committed; persisting records into the registry also depends on transactions and the configured storage backend.

## 3. Built-in Spring Modulith event publication metrics

**Spring Modulith Production-ready Features** documentation describes **two metric groups** registered for domain event publication:

| Micrometer metric name | Type | Meaning |
| --- | --- | --- |
| `module.events.published` | Counter | Aggregated count of recognized **domain event publications** |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Counter | Publication count of a **specific event type** tied to a recognized module |

Conceptual example: if the `orders` module publishes `OrderPlaced` three times in a run and instrumentation captures all three, the counter for this event increments by three. The counter **does not check whether individual listeners succeeded**.

### 3.1. Default tags

For the aggregated metric `module.events.published`, the documentation lists these **low-cardinality** keys:

| Tag | Meaning | Example |
| --- | --- | --- |
| `module.event.type` | Type of event published | `OrderPlaced` or the type name recorded by the framework |
| `module.identifier` | Technical identifier of the application module | `orders` |
| `module.name` | Module display name | `Orders` |

Per-event-type metrics carry module tags like `module.identifier` and `module.name`. Extra tags can be added to a specific event metric with `ModulithEventMetricsCustomizer` if business grouping is needed; when doing so, control the number of values per tag.

**Never put `orderId`, email, event UUID, user ID, request ID, or unbounded user data into metric tags.** A unique label per event causes time-series counts to explode and drives up storage/collection costs.

### 3.2. What can the counter answer?

With `module.events.published`, you can ask:

- Which event types is the `orders` module publishing?
- Over the last 5 minutes, did the publication rate of `OrderPlaced` spike sharply?
- How did publication proportions across different event types shift after a new release?
- Did a test business flow pass through the event publishing path?

You **cannot** directly deduce:

- Which listeners executed.
- Which listener failed, or how long processing took.
- How many events sit in a backlog.
- Whether events were durably persisted everywhere.
- Whether the entire business workflow completed.

Spring Modulith calls it an **event publication metric**, not an “event-processing success rate”.

### 3.3. Micrometer names vs. Prometheus-exported names

Micrometer metric names normally use dots, like `module.events.published`. In Prometheus, names can be normalized to `module_events_published_total` or an equivalent form per naming conventions/exporters.

Therefore, when verifying in a lab:

1. Discover the raw name in `/actuator/metrics`.
2. Inspect actual samples in `/actuator/prometheus`.
3. Write PromQL using the **actual names** from your system instead of assuming only one naming transformation exists.
4. Remember counters can reset on process restart; use `rate(...)` or `increase(...)` appropriately rather than treating raw values as an all-time total.

## 4. What are event processing metrics?

**Processing metrics** are a group of signals **from the consumer/listener perspective**, typically including:

- **Attempts**: how many times a listener was invoked to handle an event, including retries.
- **Failures**: how many execution attempts threw errors or failed per defined policy.
- **Method returns**: how many times the listener method returned normally.
- **Duration**: elapsed time of one listener execution (excluding queue wait time by default).
- **Completion**: how many publications were confirmed completed per registry rules.
- **Lag**: delay from publish/commit until the listener starts or completes, given reliable timestamps and measurement definitions.
- **Outstanding/backlog**: publications pending, in progress, failed, or needing resubmission within registry scope.

**Key takeaway:** In the default metric catalog introduced under Spring Modulith's **Observability Metrics**, the two **built-in** metrics listed are **publication** counters. Do not assume Modulith automatically provides metric names like `module.events.processed`, `module.events.completed`, or `module.events.failed` just because observability is enabled.

If a project needs counts of attempts, outcomes, or listener durations, **verify existing instrumentation** in the project or build appropriate custom metrics (for instance, using Micrometer `Counter`, `Timer`, `Observation`). Actual completion state for transactional events is also managed via the **Event Publication Registry**, which is a separate data source from Micrometer metrics.

### 4.1. Direct comparison

| Criterion | **Publication** metric | **Processing** metric |
| --- | --- | --- |
| Observation point | Publisher / emitted event | Listener, executor, registry, or consumer pipeline |
| Question | “How many were published?” | “How many attempts ran, with what outcome, and how long did it take?” |
| Documented default Modulith names | `module.events.published` and per-event-type metrics | No single built-in generic completion counter with a fixed name |
| One event with two listeners | Usually counts **one publication** at the publisher | Can have **two attempts** or more, one per listener |
| Retry | Cannot use publication metrics to infer retry counts | Attempts can increment on every retry |
| Listener failure | Publication counter can still increment | Outcome counter/registry reflects failure depending on instrumentation |
| Processing duration | Not present in publication counters | Requires timer/span on the listener |
| Backlog | Not measured directly | Must come from registry, queue, or state store |

## 5. What does the Spring Modulith Event Publication Registry add?

The **Event Publication Registry** records events dispatched to **transactional event listeners** tracked by the registry. By default, listeners annotated with `@TransactionalEventListener` or matching meta-annotations participate in this mechanism; `@ApplicationModuleListener` is a common shortcut for transactional and asynchronous listeners.

At publish time, the registry can create **one record per target listener** within the originating business transaction. Listeners are wrapped by an interceptor that updates status on start and completion. On failure, the registry retains metadata for retries/resubmission depending on version and configuration.

This tracks **per-listener publication lifecycles**, distinct from an aggregated counter on the publisher side.

### 5.1. Lifecycle in Spring Modulith 2.x

Spring Modulith 2.0+ defines statuses; 2.2 adds `ABANDONED`:

| `EventPublication` Status | Meaning |
| --- | --- |
| `PUBLISHED` | Publication has been persisted and is waiting or about to be processed |
| `PROCESSING` | Listener is currently executing the publication |
| `COMPLETED` | Listener finished successfully per the registry's completion mechanism |
| `FAILED` | Listener threw an exception or publication was marked failed by staleness detection |
| `RESUBMITTED` | Failed publication was re-queued for processing |
| `ABANDONED` (2.2+) | Publication was abandoned after failures per `AbandonPolicy`, no longer retried normally |

~~~mermaid
stateDiagram-v2
    [*] --> PUBLISHED
    PUBLISHED --> PROCESSING: listener starts work
    PROCESSING --> COMPLETED: completed
    PROCESSING --> FAILED: throws error
    FAILED --> RESUBMITTED: resubmit
    RESUBMITTED --> PROCESSING: retry
    FAILED --> ABANDONED: abandon policy (2.2+)
    COMPLETED --> [*]
    ABANDONED --> [*]
~~~

The diagram shows **a typical lifecycle**; stale/crash/recovery cases can introduce additional transitions. In particular, when a crash happens between updates, persisted state in the store can differ from what a single log line suggests.

### 5.2. The registry tracks attempt counts and resubmission

In 2.x, each publication also carries:

- `getCompletionAttempts()`: number of times listener invocation was attempted, incremented on transition to `PROCESSING`; attempts can still be recorded across process crashes.
- `getLastResubmissionDate()`: timestamp of the most recent resubmission, if any.
- APIs such as `IncompleteEventPublications` and `FailedEventPublications` to query/resubmit publications by status and policy.

These attributes distinguish **“one event published once”** from **“one listener attempted three times”** without guessing from publication metrics.

### 5.3. Why not use total `COMPLETED` records as a permanent completion metric?

The registry has a **completion mode**:

- `UPDATE`: default, records a completion timestamp and retains the row unless cleaned up later.
- `DELETE`: deletes the record upon completion; APIs listing completed publications will no longer see those rows.
- `ARCHIVE`: moves completed publications to an archive store/record so they remain queryable through the archive mechanism.

Consequently, the current count of `COMPLETED` rows is a **state snapshot governed by retention policy**, not a monotonically increasing counter. If you need historical processing throughput, add controlled instrumentation/aggregation or query a history store aligned with retention.

## 6. Scenario table: one event, two listeners, one retry

Suppose the system has `inventory` and `notification`, both registering transactional listeners for `OrderPlaced`. The publisher calls `publishEvent(new OrderPlaced(...))` **once** inside a transaction that commits successfully.

Illustrative timeline:

| Step | Action | Registry for `inventory` | Registry for `notification` |
| --- | --- | --- | --- |
| T0 | `orders` publishes `OrderPlaced` | `PUBLISHED` | `PUBLISHED` |
| T1 | Inventory invoked first time and succeeds | `COMPLETED` | `PUBLISHED` |
| T2 | Notification invoked first time and throws | `COMPLETED` | `FAILED` |
| T3 | Notification is resubmitted | `COMPLETED` | `RESUBMITTED` |
| T4 | Notification invoked second time and completes | `COMPLETED` | `COMPLETED` |

Suppose **custom processing metrics** are instrumented per listener method invocation:

| Quantity after T4 | Expected example value | Reason |
| --- | ---: | --- |
| **Original event publishes** | **1** | Only one `OrderPlaced` publish call by the publisher |
| Publication records created for listeners | **2** | Two eligible transactional listeners |
| Attempts by `inventory` | **1** | Succeeded on the first attempt |
| Attempts by `notification` | **2** | One failure, one successful retry |
| Total listener attempts | **3** | 1 + 2 |
| Listener method invocations returning normally | **2** | Inventory first try; Notification retry |
| Listener method invocations throwing exceptions | **1** | Notification first try |
| Final publications in `COMPLETED` | **2** | Both obligations completed, assuming rows not purged/deleted |

**Explicit assumption:** The retry at T3 reprocesses an already **persisted publication** without issuing another independent `ApplicationEventPublisher.publishEvent(...)` call. If the application **actually republishes the event as a new event**, the publication metric can increment again. Do not extrapolate the behavior of all retry strategies solely from this table.

**Key consequence:** Dividing “published = 1” into “successful listener calls = 2” to compute a success rate uses **the wrong denominator**. One side counts **original events**, while the other counts **executions across multiple listeners**.

## 7. Java example: publisher and two consumers

The example below illustrates application modules in packages `com.example.shop.orders`, `com.example.shop.inventory`, and `com.example.shop.notification`. Order persistence and email/DB wiring are abbreviated to focus on where instrumentation is placed.

### 7.1. Publishing events in the `orders` module

~~~java
// com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
~~~

~~~java
// com/example/shop/orders/OrderService.java
package com.example.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void placeOrder(UUID orderId) {
        // Illustrative: persist the order inside the transaction here.
        events.publishEvent(new OrderPlaced(orderId));
    }
}
~~~

With Spring Modulith observability enabled, publishing `OrderPlaced` can increment `module.events.published`. This statement **does not yet tell you which listeners ran**, because `@ApplicationModuleListener` typically executes asynchronously after the originating transaction commits.

### 7.2. Consumer `inventory` with custom per-attempt metrics

The example below intentionally prefixes application metrics with `shop.` to distinguish them from `module.events.published` **provided by the framework**.

~~~java
// com/example/shop/inventory/InventoryListener.java
package com.example.shop.inventory;

import com.example.shop.orders.OrderPlaced;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryListener {

    private final MeterRegistry meters;
    private final StockReservation stock;

    InventoryListener(MeterRegistry meters, StockReservation stock) {
        this.meters = meters;
        this.stock = stock;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        long started = System.nanoTime();
        String outcome = "returned";

        try {
            stock.reserve(event.orderId());
        } catch (RuntimeException exception) {
            outcome = "threw";
            throw exception; // Let the registry observe the error and apply retry policy.
        } finally {
            // Count EVERY method invocation, including retries.
            Counter.builder("shop.event.listener.attempts")
                    .description("Listener invocation attempts")
                    .tag("listener", "inventory.order-placed")
                    .tag("outcome", outcome)
                    .register(meters)
                    .increment();

            // Measure execution time of EACH method call, excluding queue wait time.
            Timer.builder("shop.event.listener.duration")
                    .description("Elapsed time inside the listener method")
                    .tag("listener", "inventory.order-placed")
                    .tag("outcome", outcome)
                    .register(meters)
                    .record(System.nanoTime() - started, TimeUnit.NANOSECONDS);
        }
    }
}
~~~

`StockReservation` is a domain service in the inventory module exposing `reserve(UUID orderId)`; a real app must supply its implementation. This code exercise demonstrates **instrumentation placement** rather than a complete stock-handling pattern.

### 7.3. Defining `outcome` precisely in the example

The two labels `outcome=returned` and `outcome=threw` were chosen deliberately:

- **`returned`**: `on(...)` finished normally within the instrumented code block.
- **`threw`**: `on(...)` threw a `RuntimeException` outward.

**`returned` must not be renamed by default to the Event Publication Registry's `COMPLETED`.** The method can return before interceptor/transaction completion is persisted; there may also be unawaited external asynchronous work. If you want a metric representing **confirmed registry completion**, instrument at the exact status-update point or measure from the persisted status store, accounting accurately for transactions and retries.

Similarly, if inner business logic **catches and swallows an exception**, this instrumentation will record `returned` even though a business failure occurred that should be measured separately. Define outcomes around product needs rather than relying solely on exceptions when domain states have multiple outcomes.

### 7.4. Why not use only a counter metric?

Micrometer's `Timer` already tracks `count` and `totalTime`, so the timer itself records invocation count. The `shop.event.listener.attempts` counter in this example is **an intentional choice to clearly illustrate attempts and outcomes**; in production, you may drop the redundant counter and use `Timer.count` if your export pipeline satisfies your needs.

Both the counter and timer are **application-defined** metrics, not automatic Spring Modulith event-processing metrics.

## 8. Enabling metrics and reading data in Actuator

Example for a Spring Boot application managing compatible Modulith versions:

~~~gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'

    // Modulith actuator + observability, including publication metrics.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // Micrometer registry if Prometheus scraping is desired.
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'

    // Persistent registry implementation when using transactional event publication
    // with JDBC; requires configured datasource and DB in the project.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-jdbc'
}
~~~

**Distinguishing dependencies:** `spring-modulith-starter-insight` enables Modulith Actuator/observability; `spring-modulith-starter-jdbc` sets up a persistent **Event Publication Registry** backed by JDBC, which also requires a datasource/transaction manager and DB configuration. **Metrics do not replace the event registry, and the event registry is not a Prometheus registry.**

Example `application.yml` for a lab with Actuator and Prometheus:

~~~yaml
spring:
  application:
    name: shop-modulith

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus,modulith
~~~

After startup and invoking the business flow that publishes events:

~~~bash
# List of metric names currently in Micrometer.
curl -fsS http://localhost:8080/actuator/metrics

# Built-in counter published by Spring Modulith.
curl -fsS http://localhost:8080/actuator/metrics/module.events.published

# Custom listener attempts, present only after the listener has been invoked.
curl -fsS http://localhost:8080/actuator/metrics/shop.event.listener.attempts

# Application-instrumented timer for the listener.
curl -fsS http://localhost:8080/actuator/metrics/shop.event.listener.duration

# Inspect actual names exported to Prometheus.
curl -fsS http://localhost:8080/actuator/prometheus | grep 'module_events_published'
curl -fsS http://localhost:8080/actuator/prometheus | grep 'shop_event_listener'
~~~

Notes:

1. If a metric is not yet registered because no event/attempt has occurred, its name may not appear in `/actuator/metrics`.
2. `/actuator/prometheus` requires the Prometheus registry and web exposure; `/actuator/metrics` can still work without Prometheus installed.
3. Normalized Prometheus names and suffixes like `_total` and `_seconds_count` depend on conventions/exporters; inspect live output before writing queries.
4. One call does not mean counters are durably persisted: counters live in-process; Prometheus scrapes periodically and needs external storage for history.
5. With asynchronous listeners, custom measurements may appear some time **after** the publication metric.

### 8.1. PromQL examples for publish and processing rates

The names below **illustrate naming patterns after verifying the Prometheus endpoint**:

~~~promql
# Publications in a 5-minute window by module/event type.
sum by (module_identifier, module_event_type) (
  increase(module_events_published_total[5m])
)
~~~

~~~promql
# Listener attempt rate by outcome over 5 minutes.
sum by (listener, outcome) (
  rate(shop_event_listener_attempts_total[5m])
)
~~~

~~~promql
# Average processing time across attempts recorded by the timer.
sum(rate(shop_event_listener_duration_seconds_sum[5m]))
/
sum(rate(shop_event_listener_duration_seconds_count[5m]))
~~~

**The final division** is meaningful only with sufficient samples and a non-zero denominator, and should filter by matching listener/outcome groups if isolating one slice. This measures **time inside the listener method**, not end-to-end latency from publish to completion. For p95, configure histogram/SLO buckets accordingly; you cannot derive percentiles from averages.

### 8.2. Dashboards should separate panels clearly

A useful event dashboard distinguishes:

| Panel | Source | Unit and how to read |
| --- | --- | --- |
| Event publications/min | `module.events.published` | Events published over a time interval |
| Listener attempts/min | `shop.event.listener.attempts` (custom) | Listener invocations, including retries |
| Listener throw rate | Custom metric `outcome=threw` | Method calls throwing exceptions, not necessarily terminal publication failure |
| Listener latency p95 | Custom timer/histogram | Listener method latency; excludes queue lag unless separately instrumented |
| Outstanding publications | Event Publication Registry / state query | Backlog snapshot by status, not a Counter |
| End-to-end publish→complete lag | Dedicated measurement via publication/completion timestamps | Time from defined publication milestone to completion |
| Module interaction trace | Micrometer Tracing / module entry spans | Which modules a specific transaction traversed |

## 9. Distinguishing processing metrics from registry state

A metric recording `outcome=returned` typically increments **immediately when the method finishes**. However, the registry updates publication status according to its lifecycle and transaction strategy; therefore, separate these two definitions:

- **Method-level metrics:** “One listener invocation completed its method body and returned normally or threw an exception”.
- **Registry-level completion:** “One publication targeting a listener completed according to the registry's commit/completion rules”.

When computing figures like **completion rate**, the denominator and time window must be explicitly defined. Never take:

~~~text
completed_records_now / all_published_events_since_start
~~~

and call it a “success rate” when multiple listeners exist per event, retries occur, `DELETE` mode removes completed rows, history is purged, or new events are still in flight.

### 9.1. An accurate rate requires matching units

Example problem: “Out of a cohort of 500 **publication-targets** created on day D, how many publication-targets ultimately reached completion within 1 hour?”

We can define:

\[
\text{completion rate}_{1h}
=
\frac{\text{publication-targets from cohort D reaching COMPLETED within 1h}}
{\text{valid publication-targets in cohort D}}
\]

This is a **cohort-based, per-listener-target rate**, distinct from the ratio of `returned` across all attempts in 1 hour. It requires enough historical data to identify the cohort, completion timestamps, and terminal states; depending on `completion-mode`, the live registry may or may not retain that data.

If the question is instead “What percentage of listener method calls **did not throw an exception** over 5 minutes?”, the formula from custom metrics differs:

\[
\text{method return ratio}
=
\frac{\text{attempts tagged outcome=returned}}
{\text{all measured attempts}}
\]

Both ratios are valuable, yet they measure **two different layers** and should not share the same name “event success rate”.

### 9.2. Backlog is a point-in-time quantity

A snapshot can count publications currently in `PUBLISHED`, `PROCESSING`, `FAILED`, `RESUBMITTED`, or `ABANDONED` per operational needs. This suits a **gauge/state count** better than a counter, because backlog volume can go both up and down.

The registry includes a staleness monitor that transitions publications stuck too long into `FAILED` per configuration. That **does not necessarily represent a new failed listener attempt**. Treating `FAILED` count as “exception count” misattributes the failure cause.

## 10. What do tracing and context propagation add?

Metrics answer **how many times** and **at what rate**. **Module entry spans** help determine **where a specific listener execution ran and how long it took** when tracing is enabled.

Spring Modulith module entry spans carry attributes such as:

| Attribute | Value when inspecting a listener |
| --- | --- |
| `module.identifier` | Which application module owns the listener, e.g., `inventory` |
| `module.name` | Module name |
| `module.invocation-type` | Distinguishes `event listener` from `bean` |
| `module.method` | Module entry method invoked |

Example workflow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Orders
    participant R as Publication Registry
    participant I as Inventory
    C->>O: placeOrder()
    O->>R: publish OrderPlaced / persist target publication
    O-->>C: HTTP response
    R-->>I: dispatch listener (async)
    Note over I: module entry span<br/>invocation-type=event listener
    I-->>R: complete or fail
~~~

Do not assume a listener's span shares the same trace as the HTTP request: `@ApplicationModuleListener` runs asynchronously, and context may not propagate or be restored after commit automatically. Spring Boot/Micrometer needs **context propagation** configured across the appropriate executor/transport to link contexts.

**Distinguish three things:**

- Publication metric increments: the event **was published** on the publisher side.
- Listener span appears: one execution **was instrumented and sampled**.
- Registry publication reaches `COMPLETED`: the listener-target **was marked completed**.

These three provide distinct pieces of evidence; none fully replaces the other two. Sampling can omit a listener span even though the listener ran; method metrics and registry state still provide independent visibility.

## 11. Connecting to the module graph and Actuator

Spring Modulith's **module graph** describes dependencies between application modules. A listener in `inventory` receiving `OrderPlaced` from `orders` can produce an `EVENT_LISTENER` dependency **inventory → orders**, because `inventory` references the event type exposed by `orders`.

Conversely, the **runtime event direction** is `orders publishes → inventory receives`.

`GET /actuator/modulith` reports module names, base packages, and outgoing dependencies, but does not return publish/attempt/completion counts or historical publication states.

Therefore, when verifying “has the inventory module registered an event relationship with orders?”, check the module graph/Actuator and code. When asking “did the listener process this order's event?”, inspect the registry/logs/traces; never deduce that from the `EVENT_LISTENER` edge alone.

## 12. Common diagnostic scenarios

| Symptom | Possible interpretation | Next diagnostic step |
| --- | --- | --- |
| `module.events.published` rises, listener attempts stay flat | Event has not reached listener; trigger condition unmet; transaction un-committed; async listener queued; missing custom instrumentation | Check transactional listener, registry state, logs, executor, wait time |
| Published = 1, attempts = 2 | Either one event has 2 listeners or one listener retried twice | Split by listener label and check publication-target/attempt counts |
| Published rises, `FAILED` in registry rises | A listener threw an exception or a stale publication was marked failed | Read exception logs and `FAILED` cause; do not blame every FAILED on a new exception |
| `threw` attempts rise, then `returned` also rises | Listener likely retried and recovered | Correlate the same publication ID and terminal state |
| `COMPLETED` records drop while listeners succeed | Registry uses `DELETE`, archiving, or cleanup | Check completion mode, retention, and archive store |
| Published rises, Prometheus has no metric | Missing exporter/registry, unexposed endpoint, different naming, broken scrape | Inspect `/actuator/metrics` and `/actuator/prometheus` first, then scrape targets |
| Listener method `returned`, business state wrong | Swallowed error, external side effect failed, transaction or outbox incomplete | Check business invariants, DB commit, downstream acknowledgements |
| Event published before crash, listener never seen | Transaction rolled back or publication persistence/recovery misconfigured | Check transaction outcome, registry store, and resubmission setup |
| Metrics look right, listener traces missing | Tracing disabled/dropped by sampling/broken context propagation | Check tracer/exporter/sampling and async executor |
| Event count and record count differ | Multiple target listeners or only a subset tracked by registry | Check listener registration and `registry-trigger-annotation` |

### 12.1. Distinguishing application errors from observability errors

When a metric fails to appear, there are two very different root causes:

1. **Business logic did not trigger the measured action**: no publish happened, listener never ran, transaction rolled back, or no retry occurred.
2. **The action occurred, yet telemetry did not reach the dashboard**: meter not registered, missing Micrometer registry, exporter failure, Prometheus not scraping, or tag/metric names differ from expectations.

Do not change business logic just because a dashboard query returns empty results. Verify from the data source closest to the application first before debugging exporters/backends.

### 12.2. What should you alert on?

Useful alert conditions include:

- **Abnormal drop in publication rate** while business traffic remains normal.
- **Listener attempt failure rate** rising above its stable baseline.
- **Processing duration p95** sustained elevation.
- **Outstanding/FAILED/stale publications** climbing or failing to drain periodically.
- **Oldest outstanding age** exceeding operational thresholds.
- **Retry attempts** on a publication exceeding permitted limits.

Avoid naive alerts like “published > processed within one exact minute” without accounting for listener counts, async latency, retries, and statistical windows.

## 13. Designing metrics with clear principles

### 13.1. Choose units and names upfront

Instead of a vague `events_processed`, specify:

| Proposed metric (application-defined) | Unit | Semantics |
| --- | --- | --- |
| `shop.event.listener.attempts` | Counter | One listener method invocation finishing the instrumented block |
| `shop.event.listener.duration` | Timer | Elapsed time of each listener method invocation |
| `shop.event.listener.pending` | Gauge if backed by valid state source | Incomplete publication-targets at observation time |
| `shop.event.listener.oldest.pending.age` | Gauge/derived metric | Age of the oldest incomplete publication |
| `shop.event.listener.completed` | Custom counter if reliable hook exists | Registry-confirmed completions during measurement window |

**You cannot use an in-method `Timer` to certify the accuracy of `shop.event.listener.completed`.** When accuracy demands “registry confirmed completed”, instrument against registry state or a transactionally consistent completion event/hook.

### 13.2. Keep tags low-cardinality

Recommended tags: `event_type` (finite event set), `listener` (fixed name), `module` (module ID), `outcome` (small enum), `attempt_kind` (original/retry if reliably distinguishable).

Avoid: `order_id`, `event_id`, `publication_id`, `user_id`, email, URLs with tokens, or customer info. Such identifiers belong in **structured logs** under proper security and access controls; never turn them into time-series labels.

### 13.3. Define precisely when metrics are recorded

If the goal is “count every processing start”, increment right at the **start** of the listener; if “count every completed invocation”, increment inside `finally` as illustrated. Both behave differently on process crashes. To accurately count attempts still interrupted by crashes, use **registry completion attempts** or a durable state source; an in-memory JVM counter cannot solve that.

Likewise, a timer placed inside the listener method excludes **queue wait time** from publish to listener start. Measuring end-to-end processing lag requires reliable publication timestamps and final completion timestamps, along with rules for handling retries.

## 14. Practice exercises

### Exercise 1 — Identifying quantities

Consider three questions:

1. “In the last 5 minutes, how many `OrderPlaced` events did `orders` publish?”
2. “How many times did `inventory` attempt to process `OrderPlaced`, including retries?”
3. “How many `notification` publication-targets reached `COMPLETED`?”

Select the right data source for each question and explain why one counter cannot answer all three.

**Hint:** (1) built-in publication counter; (2) custom attempt metric or registry attempt history; (3) per-listener-target registry/completion instrumentation.

### Exercise 2 — Counting with fan-out and retries

One `OrderPlaced` event is published once and has three listeners: `inventory`, `notification`, `billing`. `inventory` succeeds on try 1, `notification` succeeds on try 2, and `billing` fails all 3 tries and becomes `ABANDONED`. Calculate:

- Original events published.
- Target publications created, assuming all three are tracked by the registry.
- Total attempts.
- Successes and failures at the **method level**.
- Completed and abandoned publication-targets at the **registry level**.

**Guided answer:** 1 original publication; 3 target publications; attempts = `1+2+3=6`; method-level 2 successes, 4 failures; registry-level `COMPLETED=2`, `ABANDONED=1` assuming version 2.2 and the applied abandon policy.

### Exercise 3 — Instrumenting a listener

Create an `@ApplicationModuleListener` receiving `OrderPlaced`. Use Micrometer `Counter` and `Timer` inside the method as in section 7. Run three executions: success, thrown error, and successful retry. Query `/actuator/metrics` and explain the difference between `returned`/`threw` and the registry's `COMPLETED`/`FAILED`.

### Exercise 4 — Separating queue lag from processing duration

Suppose:

~~~text
Event persisted:         10:00:00.000
Listener started:        10:00:03.000
Listener finished:       10:00:03.200
Publication completed:   10:00:03.250
~~~

Calculate:

1. Wait time before the listener started.
2. Execution time of the listener method.
3. Time from persisting the publication to registry completion.

**Answer:** wait time 3,000 ms; method duration 200 ms; end-to-end 3,250 ms. These are **three distinct measurements**; choose the right landmarks for your analytical goal.

### Exercise 5 — Diagnosing differing registry and metric counts

An application uses `spring.modulith.events.completion-mode=DELETE`. The custom counter `shop.event.listener.attempts{outcome="returned"}` grows steadily, yet `CompletedEventPublications` returns no records. Explain why this can be correct behavior, and propose an appropriate data source if the organization needs daily completion reports.

### Exercise 6 — Cross-checking module graph, metrics, and tracing

Inspect an `orders → OrderPlaced → inventory` flow:

1. Use `/actuator/modulith` to identify the listener dependency at the module level.
2. Use `module.events.published` to verify publications were recorded.
3. Use custom metrics or the registry to inspect listener attempts and final status.
4. If tracing is present, locate the `inventory` module entry span and read `module.invocation-type=event listener`.
5. Explain a scenario where traces are dropped by sampling while metrics and the registry still hold data.

## 15. Review questions

1. Does `module.events.published` measure publication or listener completion?
2. If an event has three listeners, must the publisher counter increment by three?
3. Are registry publication records created per original event or per target listener?
4. Why can retries increase listener attempts while original publication count stays unchanged?
5. What do `PUBLISHED`, `PROCESSING`, `COMPLETED`, `FAILED`, and `RESUBMITTED` mean?
6. Starting in which version does `ABANDONED` apply, and how does it differ from `COMPLETED`?
7. What question does `getCompletionAttempts()` help answer?
8. Why does `DELETE` completion mode prevent current completed record counts from representing historical success?
9. Does a listener method returning normally always guarantee the registry transitioned to `COMPLETED`?
10. How is queue lag measured differently from method execution duration?
11. When Prometheus lacks a metric, which layers should you inspect before concluding no event was published?
12. Why should metrics stick to low-cardinality tags?
13. When do you use module entry spans instead of event publication counters?
14. Why does an `EVENT_LISTENER` edge on the module graph not prove the listener processed successfully?

## 16. Takeaways

**Publication metrics count emitted events; processing metrics count listener work according to designed definitions.** In Spring Modulith, `module.events.published` and per-event-type metrics are **built-in publication counters**; they are not listener success/failure counters.

To track processing progress, distinguish **each original event**, **each publication-target**, and **each listener attempt**; use the **Event Publication Registry** to track lifecycle, attempts, completion, failed/resubmitted/abandoned states per version, and use **custom Micrometer metrics** for listener throughput/latency/outcomes when needed. **Tracing** reveals which modules a specific execution traversed; **Actuator/module graph** describes boundaries and dependencies; **context propagation** links spans across asynchronous execution and retries.

### Official references

- [Spring Modulith — Production-ready Features: Observability Metrics, `module.events.published`](https://docs.spring.io/spring-modulith/reference/production-ready.html).
- [Spring Modulith — Working with Application Events: `@ApplicationModuleListener` and Event Publication Registry](https://docs.spring.io/spring-modulith/reference/events.html).
- [Spring Modulith — EventPublicationRegistry JavaDoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/core/EventPublicationRegistry.html).
- [Spring Boot — Metrics, Actuator, and Micrometer registries](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).
- [Spring Boot — Observability and context propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html).
- [Micrometer — Concepts: Counters, Timers, and Dimensional Metrics](https://docs.micrometer.io/micrometer/reference/concepts/index.html).
