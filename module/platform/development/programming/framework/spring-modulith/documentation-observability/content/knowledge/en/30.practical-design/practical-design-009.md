# Keeping Telemetry Useful for Investigations Without Creating Excess Data

A Spring Boot application divided into **application modules** with Spring Modulith needs enough data to answer questions like: "which module is slowing the order down?", "why was the event published but the listener didn't run?", or "did a retry send the notification twice?". Collecting every full payload, creating spans for every method, putting order IDs on every metric, and storing all logs indefinitely makes the observability stack expensive, noisy to search, and prone to data leaks—without making investigations any faster.

This lesson belongs to the **Practical Design** chapter of **Spring Modulith Documentation & Observability**. The goal is to **design the smallest telemetry set that still provides sufficient investigative evidence** for cross-module interactions: combining the **module graph**, **Actuator**, **event metrics**, **tracing**, **context propagation**, and event processing state. The approach defines operational questions and verification criteria before choosing metrics, spans, or log fields.

## 1. Start from Investigative Questions, Not Log Volume

Suppose an order management application consists of three modules:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   ├── OrderConfirmed.java
│   └── internal
│       └── OrderRepositoryAdapter.java
├── inventory
│   ├── InventoryOperations.java
│   └── internal
│       └── InventoryService.java
└── notifications
    └── internal
        └── OrderConfirmationListener.java
```

An order confirmation request follows this path: `orders` calls an `inventory` API to reserve stock, persists the order, and publishes `OrderConfirmed`. The `notifications` module receives the event and sends a notification. This flow runs inside the **same application**, though the listener may run on a separate thread and transaction.

Before adding instrumentation, build a **question → minimal evidence** table:

| Investigative Question | Required Evidence | Do Not Collect by Default |
| --- | --- | --- |
| Which module depends on which? | Module graph and boundary verification | Per-method cross-call logs |
| Which step is slowing order placement? | HTTP latency, module-boundary spans, and slow dependency spans | Spans for getters, mappers, and tiny helpers |
| How many events were published? | Counters by event/module name from Modulith or equivalent meter | Full JSON of every event |
| Did listeners succeed or fail? | Duration, attempt/success/failure counts, publication state | Counting publish calls as if processing completed |
| Where is the event for order X? | Protected event ID / correlation ID, trace or log carrying that ID | Putting order ID in metric tags |
| Were there retries after a restart? | Event Publication Registry, durable event ID, and attempts/outcomes | Preserving in-memory `ThreadLocal` across restarts |
| Where did an upgrade break traces? | Sampling/exporter status, executor/context propagation, and sample traces | Setting all logging to DEBUG indefinitely |

**Signal selection rule:** metrics tell you **whether a problem exists and at what scale**; traces tell you **the execution path of a single call**; logs tell you **specific events/conditions**; publication records tell you **durable event processing progress**. Module documentation adds static architectural boundaries. These four evidence types serve distinct roles—there is no need to copy the same full payload into all of them.

## 2. Use the Module Graph as the Map and Runtime Telemetry as Evidence

Spring Modulith analyzes application modules and verifies boundary violations:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {
    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Module representations can be generated with `Documenter` (matching your version's docs library):

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleGraphTest {
    @Test
    void documentsModules() {
        var modules = ApplicationModules.of(ShopApplication.class);
        new Documenter(modules).writeModulesAsPlantUml();
    }
}
```

The diagram shows **static relationships** in the example:

```mermaid
flowchart LR
    O["orders"] -->|"InventoryOperations API"| I["inventory"]
    N["notifications"] -->|"uses OrderConfirmed type"| O
```

Notice the Java dependency direction `notifications → orders` (from the listener referencing the event type) can point the **opposite** way from the runtime business flow `orders → notifications` when the event is emitted. The static graph does not show whether an event was actually dispatched; a single runtime trace does not prove all boundaries are valid. Running `verify()` and versioning the graph per commit when building dashboards or runbooks puts runtime spans into proper context.

Do not create dedicated meters for every dependency edge without an investigative question requiring them. For many interactions, metrics already provided by Spring Modulith/Micrometer are enough. Add custom instrumentation only when you need to distinguish business outcomes or latencies that default meters do not expose.

## 3. Design a Non-Overlapping Telemetry Map

```mermaid
flowchart TD
    A["HTTP /orders/confirm"] --> O["orders.confirm"]
    O --> I["inventory.reserve"]
    O --> P["publish OrderConfirmed"]
    P --> L["@ApplicationModuleListener notifications"]
    O -.-> M1["HTTP/module latency metrics"]
    P -.-> M2["Event published counters"]
    L -.-> M3["Handler outcome + duration"]
    O -.-> T["Sampled trace"]
    I -.-> T
    L -.-> T
    P -.-> R["Event Publication Registry (if used)"]
    L -.-> R
    T --> D["Trace backend / investigation"]
    M1 --> A1["Metrics dashboard / alerts"]
    M2 --> A1
    M3 --> A1
    R --> D
```

| Observation Point | What to Collect | Meaning | When Not to Add |
| --- | --- | --- | --- |
| HTTP controller | RPS, latency, error status; server span when sampled | User-visible errors or slowness | When Spring Boot already instruments HTTP properly |
| Cross-module API | Source/target module, slow or failed calls | Isolates bottlenecks between modules | When it is just an internal helper with no diagnostic value |
| Event publisher | Published event counter | Event emission frequency | When Modulith already creates the same counter |
| Async handler | Processing duration, success/failure/attempts | Identifies slow event handlers or retries | When an observation with identical semantics already exists |
| Durable registry | Outstanding/failed/completed if backed by storage | Publication health, replays | When no registry is used and work is not durable |
| Event logs | Event ID, module, outcome, error category | Finding a specific execution | Never log full payloads or every successful step |

Spring Modulith can emit counters for published domain events, such as `module.events.published` and per-module/event-type counters in supported versions. Before creating custom metrics, inspect actual names at `/actuator/metrics` or `MeterRegistry`. **Published count** does not equal **completed count**: an event might have no listeners, multiple listeners, a rolled-back transaction, or retried listeners.

Avoid both forms of double-counting:

1. Putting `@Observed` or a custom `Observation` on a method already auto-instrumented, creating two redundant observations over the exact same interval.
2. Manually creating `Counter.builder("module.events.published")` when Spring Modulith already registers that counter.

When a separate business metric is needed, give it a clear new name such as `shop.notification.handle`, attach bounded tags, and document the exact unit of work measured.

## 4. Manage Cardinality Before Adding Tags

Each **meter name + tag-value combination** can create a distinct time series in the backend. For a metric with label dimensions of 4 modules, 6 event types, 3 outcomes, and 2 environments, the **multiplicative upper bound** of combinations is:

\[
4 \times 6 \times 3 \times 2 = 144.
\]

If you add `orderId` with 50,000 distinct values, potential combinations jump to:

\[
144 \times 50{,}000 = 7{,}200{,}000.
\]

In practice not every combination occurs, yet this example illustrates how **one unbounded-cardinality tag** can drastically inflate registry memory, storage volume, and query latency.

| Value | Use as Low-Cardinality Metric Tag? | Better Destination |
| --- | --- | --- |
| `module=orders|inventory|notifications` | Yes | Metrics, traces, logs |
| `event.type=OrderConfirmed|OrderCancelled` | Yes, if event list is controlled | Metrics, traces, logs |
| `outcome=success|failure|rejected` | Yes | Metrics, traces, logs |
| `error.category=validation|timeout|dependency` | Yes, with a fixed taxonomy | Metrics, traces, logs |
| `orderId` or `eventId` | No | Access-controlled trace attribute/log when truly needed |
| `traceId`, `spanId` | No | Trace backend and structured logs |
| Email, phone, tokens, event payloads | No | Generally do not record; must obey data policy |
| Exception message or dynamic URL path | No | Sanitized logs, standardized error codes/route templates |

**Low cardinality** means values come from a finite set suitable for grouping and aggregation. **High cardinality** can be valuable when investigating a single request, provided it lives in an appropriate search store under access controls. In Micrometer Observation, `lowCardinalityKeyValue` populates metric tags; `highCardinalityKeyValue` is reserved for detailed metadata such as traces and is not placed onto meters by default.

Avoid casually using exception class names as tags if code can generate dynamic classes or messages. Prefer mapping to a stable error taxonomy:

```text
error.category:
  validation
  business
  dependency
  timeout
  unexpected
```

If you need `MeterFilter.maximumAllowableTags(...)` to protect the backend from series explosion, treat it as a **last-resort guardrail**. When the limit triggers, meters are dropped; include a signal to detect drops. The primary fix remains proper tag design upfront.

## 5. Instrument Event Handlers Only at Meaningful Boundaries

Suppose `orders` publishes an event carrying a stable ID:

```java
package com.acme.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

The `notifications` module needs to observe **processing duration and outcome**, while still locating specific events. Example using **one application-owned Observation**:

```java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.OrderConfirmed;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmationListener {
    private static final Logger log =
            LoggerFactory.getLogger(OrderConfirmationListener.class);

    private final NotificationSender sender;
    private final ObservationRegistry observations;

    OrderConfirmationListener(NotificationSender sender,
                              ObservationRegistry observations) {
        this.sender = sender;
        this.observations = observations;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        // Event ID enters logs within an auto-cleaned scope.
        try (var ignored = MDC.putCloseable(
                "eventId", event.eventId().toString())) {

            var observation = Observation.createNotStarted(
                    "shop.notification.handle", observations)
                .lowCardinalityKeyValue("module", "notifications")
                .lowCardinalityKeyValue("event.type", "OrderConfirmed")
                .highCardinalityKeyValue(
                    "event.id", event.eventId().toString());

            observation.observe(() -> {
                sender.sendForOrder(event.orderId());
            });
            log.info("notification completed");
        } catch (RuntimeException ex) {
            log.warn("notification failed, category=dependency");
            throw ex;
        }
    }
}
```

This is an **illustrative pattern**: you still need a real `NotificationSender`, event infrastructure, database/transactions, and tracing backend; exceptions should be classified accurately rather than labeling every failure `dependency`. `@ApplicationModuleListener` in Spring Modulith combines post-commit, asynchronous, and new-transaction listener behavior. Exceptions are rethrown so the infrastructure knows the handler did not finish; swallowing an exception after logging can falsely mark the publication completed.

`event.id` is declared high-cardinality, so it will not spawn unbounded metric series. If your tracing backend policy prohibits storing event IDs, use a controlled correlation token or keep it solely in logs/publication state; exporting every event ID to traces is optional.

**Avoid double instrumentation.** If Spring Modulith already creates an observation at the listener boundary, decide whether this business `shop.notification.handle` observation is truly needed. Keep it only if you need to measure the notification-sending step distinctly; if the existing observation already answers your question, drop the wrapper and use built-in telemetry.

**Do not log every successful event at high throughput by default.** `log.info("notification completed")` in the example demonstrates the mechanism; in production, represent routine successes via aggregate metrics and log only errors, notable transitions, or sampled events.

### When You Truly Need Outcome on a Metric

You can create a dedicated observation for the handler and set a bounded outcome before it stops, or use a Timer/Counter with fixed tag sets. Check your Micrometer version and stop lifecycle to confirm outcome tags are captured properly by exporters; do not assume adding a tag **after a meter is registered** always updates every metric representation.

Alternative example with `Timer.Sample` when you want a duration metric with an explicit outcome tag:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

final class HandlerTimer {
    private final MeterRegistry meters;

    HandlerTimer(MeterRegistry meters) {
        this.meters = meters;
    }

    void run(Runnable work) {
        Timer.Sample sample = Timer.start(meters);
        String outcome = "success";
        try {
            work.run();
        } catch (RuntimeException ex) {
            outcome = "failure";
            throw ex;
        } finally {
            var timer = Timer.builder("shop.event.handler.duration")
                .tag("module", "notifications")
                .tag("event.type", "OrderConfirmed")
                .tag("outcome", outcome)
                .register(meters);
            sample.stop(timer);
        }
    }
}
```

This is an **alternative approach for duration measurement**, not meant to run alongside an observation duration with identical semantics. A Timer records both count and total duration; if you only need success/failure rate breakdown by tag, you do not need a second Counter counting the same handler unless required separately. When aggregating on dashboards, state clearly whether the denominator is **attempts** or **unique events**.

## 6. Separate Identifiers to Preserve Investigability Across Retries

A business workflow involves multiple IDs with different lifecycles:

| ID | Meaning | Lifecycle | Where Used |
| --- | --- | --- | --- |
| `orderId` | Business order identifier | Long-lived | Database, APIs; limit exposure in telemetry |
| `eventId` | A specific published event | Survives retries if event is preserved | Publication record, controlled logs/correlation |
| `traceId` | One collected trace | Per execution/chain; subject to sampling | Tracing backend and structured logs |
| `spanId` | A unit of work inside a trace | Short-lived | Tracing backend |
| `attempt` | Event handling attempt number | Per execution | Controlled logs or metadata; never dynamic IDs on metrics |

Example flow:

```text
HTTP request R1
  trace=A
  orders.confirm(orderId=O1)
    publish OrderConfirmed(eventId=E1)
      notification attempt 1 -> failure

[application restart]
  publication E1 is reprocessed
  trace=B
  notification attempt 2 -> success
```

After a restart, the previous active `Observation`, MDC, and `ThreadLocal` state are gone. You cannot expect a task decorator to resurrect trace `A` from memory. Use `eventId=E1` (or a persisted correlation ID) to link evidence across both attempts, and use **span links** if your tracing stack supports them under policy. Never keep the original HTTP span open for hours waiting for eventual event completion.

With the Event Publication Registry, per-listener publication records help answer "published, pending, failed, or completed?". Exact states and APIs vary by version, so consult documentation for your running version. The registry also does not guarantee **exactly-once** external side effects: listeners must be idempotent or use verified deduplication.

## 7. Context Propagation: Keep Links, Avoid Carrying Bloat

With `@Async` or `@ApplicationModuleListener`, tasks may execute on thread-pool workers. Trace/Observation context typically needs to be **captured at scheduling time** and **restored for the handler scope**. On Spring Framework 6.1+, you can use `ContextPropagatingTaskDecorator`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class EventExecutorConfiguration {

    @Bean("taskExecutor")
    ThreadPoolTaskExecutor taskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("modulith-event-");
        executor.setTaskDecorator(
            new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

This configuration only works if listeners actually run on this executor. If your project uses `AsyncConfigurer`, multiple executors, or other auto-configurations, verify thread names, `ObservationRegistry.getCurrentObservation()`, and exported traces. On some Spring Boot versions, context propagation for auto-configured async executors can be enabled via a dedicated property; choose the right mechanism for your version and avoid double-wrapping.

**Propagate only essential context.** Usually that means trace/span context and a few safe correlation fields. Never pass entire HTTP requests, access tokens, JPA `EntityManager`s, transaction contexts, or arbitrary `ThreadLocal`s into listeners. Any code setting MDC manually must clean up via `MDC.putCloseable` or `try/finally` to prevent leaking data into the next task on the pooled thread.

A single unbroken trace **is not the sole criterion of correctness**. For post-commit listeners or delayed replays, correlation via event ID / span links plus completion timestamps can represent reality more faithfully than an artificially stretched parent-child tree.

## 8. Align Metrics, Traces, and Logs with Investigative Needs

### 8.1. Metrics: Maintain Complete Overview

**Goal:** dashboards still accurately reflect rates, latency, and errors even when only a fraction of traces are sampled.

- Use Spring Boot's default HTTP/JVM metrics for traffic and resources before building duplicates.
- Use Spring Modulith's event publish counters when supported by your version; add custom outcome/timers only when operators need listener completion or duration details.
- Slice metrics by module, event type, outcome, and environment using small-value-set tags.
- Track errors at the **actual layer**: HTTP 500s, failed handlers, pending publications, and downstream timeouts should not be collapsed into one meaningless error counter.
- Depending on backend, consider histograms/SLO buckets for p95/p99; never accumulate millions of raw request latencies in JVM arrays.

### 8.2. Traces: Sample to Reveal Execution Paths

**Goal:** capture enough traces of typical, slow, and failing flows to diagnose issues within an acceptable budget.

| Strategy | When Appropriate | Risk |
| --- | --- | --- |
| Fixed sampling rate | Relatively steady load, predictable cost baseline | May miss rare failures |
| Per-route/operation sampling rates | Critical endpoints need higher visibility | Must be supported and configured properly in tracer |
| Collector-side tail sampling (if available) | Keep error/slow traces after seeing outcome | Collector memory cost; depends on receiving complete spans |
| Short-lived controlled sampling bump | Investigating an active incident | Can spike storage/network; requires expiration and owner |

Never assume **"any error trace is always kept"** when using probabilistic head sampling; sampling decisions often happen before the error occurs. During incidents, metrics, log correlation, and the event registry must still identify failures even if that attempt's trace was dropped.

In low-traffic lab environments, you can set:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
  endpoints:
    web:
      exposure:
        include: health,info,metrics
```

Here `1.0` is strictly for verifying behavior in a lab; production must balance load, access controls, and cost. Check collector/exporter config and exact property names for your Spring Boot version.

### 8.3. Logs: Record Important State Transitions, Omit Excess Payloads

Suggested **structured log schema** for events:

```json
{
  "timestamp": "2026-01-01T10:00:00Z",
  "service": "shop",
  "module": "notifications",
  "eventType": "OrderConfirmed",
  "eventId": "example-event-id",
  "phase": "handler_completed",
  "outcome": "success",
  "traceId": "example-trace-id"
}
```

This is illustrative, not a live captured log. ID fields should appear only when policy permits storage and querying. Never use `eventId`/`traceId` as **metric tags**. If your log backend supports trace correlation, avoid duplicating every span attribute.

**Do log:** failed handlers, retries or abnormal state transitions, validation/contract violations, timeouts, recovery actions, and critical configuration changes.

**Do not log by default:** raw event payloads, emails, tokens, JPA entities, identical stack traces on every retry, full requests/responses, or a line for every internal helper method. When sample data is genuinely needed to reproduce a bug, use an authorized environment with redaction, size caps, and strict retention limits.

## 9. Set Flow-Based Telemetry Budgets, Not Guesses

A solid budget defines numbers, owners, and thresholds reviewed periodically:

| Category | What to Decide | Example Verification Criterion |
| --- | --- | --- |
| Metrics | Series count, tags/values, scrape frequency | No `orderId`/`eventId` in labels; bounded series growth |
| Traces | Sampling rate, span creation rate, exporter throughput | Target failures remain investigable; collector has no backlog |
| Logs | Lines/sec, average byte size, DEBUG/INFO levels | Success flows don't repeat noise; no payloads/secrets logged |
| Retention | Retention windows for logs, traces, metrics | Covers incident investigation SLA and data policy |
| Cardinality | Value sets for module, event type, outcome | Adding new modules/events doesn't cause series explosion |
| Runtime overhead | CPU, allocation, GC, p95/p99 with telemetry enabled | Stays within team's performance budget |
| Security | Actuator access, trace/log access, masking | Sensitive data never enters spans, tags, or logs |

There is no single sampling rate or retention period right for every business. Smaller apps may retain detailed traces briefly, while teams investigating rare failures need longer lookup windows. Derive budgets from **incident detection time, query frequency, and storage requirements**, then measure real costs.

### Estimating Before Rollout

Suppose an app handles `R` requests/sec, each request emits `S` spans on average, and the trace sampling rate is `p`. Rough estimate of exported spans per second:

\[
\text{span/s} \approx R \times S \times p.
\]

For example, `R=200`, `S=8`, `p=0.1` yields roughly `160 span/s`. This is only a **rough estimate**; async events, retries, background jobs, child spans, multi-hop sampling, and collector tail sampling can shift actual figures. When sizing storage, measure **bytes per exported span after compression** rather than multiplying by an arbitrary fixed size.

Similarly, watch **metric series counts** in the registry/exporter and backend to catch unexpected jumps across releases, modules, or new events. When adding tags, test against a representative dataset before shipping.

## 10. Minimal Dashboard for Cross-Module Investigations

Do not start with dozens of near-identical panels. An operations dashboard can prioritize:

| Item | Panel / Question Answered | Where to Pivot on Anomaly? |
| --- | --- | --- |
| 1. System health | HTTP success/error, RPS, p95 latency | Traces of slow routes or error categories |
| 2. Module interaction | Critical cross-module calls, latency/errors if instrumented | Module graph, traces, and called dependencies |
| 3. Event publish | Event count/rate by module and type | Inspect producer and `ApplicationEventPublisher` |
| 4. Event handling | Attempts, success/failure, processing duration | Event ID in logs/traces, handler exceptions |
| 5. Publication backlog | Outstanding/failed/retries if using Event Publication Registry | Storage state, resubmission, lock/retry policy |
| 6. Async capacity | Executor active threads, queue, rejections, thread usage | Thread pools and downstream bottlenecks |
| 7. Telemetry health | Scrape/collector health, missing series, exporter errors | Metrics/traces pipeline before blaming business logic |

In some versions, Spring Modulith provides event counters without **automatically emitting all handler/backlog metrics** in the table. Confirm via `/actuator/metrics` and version docs; add missing meters only when justified by investigative needs and reliable sources.

When linking panels to trace search, prefer filtering by **module, operation, error category, and time range**. For an individual event, guide operators from warning → protected event ID in logs/registry → attempt trace. Never build dashboards assuming **every** request's trace is sampled.

## 11. Runbook: "Event Was Published, Yet Recipient Received No Notification"

**Context:** an order was confirmed in `orders`, yet the user received no notification from `notifications`.

```mermaid
flowchart TD
    A["Complaint: missing notification"] --> B{"Did orders commit?"}
    B -->|No| C["Investigate orders transaction/business logic"]
    B -->|Yes| D{"Does event publication exist?"}
    D -->|No| E["Check publish path, module/event metrics"]
    D -->|Yes| F{"Listener completed?"}
    F -->|No| G["Check handler failure, retry, queue, registry"]
    F -->|Yes| H["Check downstream provider and idempotency"]
    G --> I["Use event ID → attempt logs/traces"]
    I --> J["Fix root cause, verify outcome after retry"]
```

Step-by-step procedure:

1. **Confirm business outcome:** verify the order sits in a valid confirmed state. HTTP 200 logs alone do not prove the DB transaction committed as expected.
2. **Check event counters:** if total events from `orders` did not rise during the incident window, verify the app actually published and runtime instrumentation is active; **counters are aggregates**, so never try to locate a specific order directly from a counter.
3. **Look up `eventId` in durable stores:** when isolating a single event, query the publication record, business audit log, or authorized correlation logs. Do not rely on order-ID metric labels.
4. **Inspect listener state:** distinguish never started, queued in executor, threw error, retrying, or completed. Compare attempt count, processing duration, and publication status.
5. **Inspect traces if available:** look for the `orders → notifications` leg and downstream calls. If traces are absent, check sampling and context propagation before claiming the listener never ran.
6. **Handle once:** after fixing the cause, retry per policy and idempotency guarantees; never arbitrarily republish events and double side effects.
7. **Close the investigation:** add one deliberate missing signal if the runbook could not answer a current question, without turning the incident into an excuse for permanent full-payload logging.

### Example: Distinguishing Two Kinds of Missing Data

| Observation | Sound Conclusion | Next Step |
| --- | --- | --- |
| `module.events.published` rises, registry holds incomplete record | Event was published and a publication awaits completion | Check handler, retries, transactions, and executor |
| Counter missing on dashboard, yet Actuator shows values | Export, scrape, label, or query pipeline has an issue | Check exporter, scrape target, labels, dashboard |
| No listener trace, yet completion log exists | Likely sampling or missing instrumentation | Check sampling/context; do not claim listener failed |
| Unbroken trace, yet duplicate emails sent | Propagation worked, idempotency is insufficient | Fix side-effect deduplication/retry handling |

## 12. Test Telemetry Utility and Cost

Tests should prove **two goals**: investigations are feasible, and no excess data is produced.

| ID | Test Case | Required Evidence |
| --- | --- | --- |
| T01 | Verify module structure | `ApplicationModules.verify()` passes; module graph matches |
| T02 | Place order successfully | HTTP metrics and sample trace (when sampled) show path |
| T03 | Publish `OrderConfirmed` | Event counter increments at runtime/Actuator on supported versions |
| T04 | Handler completes | Outcome/duration and publication completion observed per design |
| T05 | Handler throws error | Error category, attempts, and publication state recorded cleanly |
| T06 | Controlled retry | Same event ID, attempts evidenced, no duplicate notification sent |
| T07 | Publisher transaction rolls back | Event is not falsely counted as committed or listener completed |
| T08 | Async listener switches threads | Context/correlation intact when executor instrumented; scope cleaned |
| T09 | Two events on same worker | Zero MDC, `traceId`, or event ID leakage across tasks |
| T10 | Restart / publication replay | Event ID links attempts even though old trace no longer exists |
| T11 | Trace dropped by sampling | Metrics still reflect totals; runbook locates logs/registry |
| T12 | Send many events with distinct IDs | Time-series count per meter/tag stays bounded; never grows per event ID |
| T13 | Toggle extra instrumentation on/off | Compare CPU, allocation, GC, p95 latency, and exporter volume under identical workload |
| T14 | Security audit | No tokens, PII, or sensitive payloads in tags, spans, or logs |
| T15 | Simulate missing dashboard series | Runbook isolates registry, endpoint, exporter, or query |

Never mark T03 or T04 as PASS merely because the service returned HTTP 200. Verify against the **exact backing source**. Async tests should await **outcome conditions with bounded timeouts** rather than fixed sleeps; retry/restart tests apply only when matching durable publication persistence is configured.

### Fair Overhead Comparison

Run the exact same workload in staging, for instance:

- **Baseline A:** existing telemetry (HTTP/JVM/Modulith).
- **Candidate B:** adding the newly designed observation or logs.

Keep the JDK, business build, dataset, concurrency, database, trace sampling, and collector identical. Warm up each setup, run multiple trials, and record p50/p95/p99, CPU, allocation/GC, log bytes/s, exported spans/s, and series counts. Discard measurements if exporters fail or load generators fall behind.

A valid comparison states: "At identical load N req/s and sampling rate p, B adds X% CPU and Y MiB logs/day while enabling listener fault isolation in Z minutes." Fill N/X/Y/Z only with measured numbers; if unmeasured, mark **not yet measured**.

## 13. Common Mistakes

### 13.1. Using Metric Tags for Per-Order Lookups

Putting `orderId` or `eventId` in tags creates unbounded cardinality. Keep metrics aggregated by module/event/outcome; store controlled identifiers in logs, traces, or publication records for investigations.

### 13.2. Logging Full Payloads and Deferring Masking

Event payloads can hold personal info, prices, addresses, or tokens. Once data reaches log backends or collectors, deletion and revocation become far harder. Enforce a field allowlist upfront; pipeline masking is only a secondary defense.

### 13.3. Creating Spans for Every Small Method

This bloats traces, burns CPU/export bandwidth, and hides the critical path. Prioritize module boundaries, slow I/O calls, and diagnosable units of work. Avoid double-measuring methods already auto-instrumented.

### 13.4. Counting Event Publishes as Completed Events

`@ApplicationModuleListener` typically runs post-commit, asynchronously, in its own transaction. Publish counts can rise even when handlers fail. Track outcomes/registry/attempts separately, using event IDs to correlate retries.

### 13.5. Treating a Single Trace as the Entire Truth

Traces get sampled; async tasks can drop context; post-restart replays start new traces. Use metrics, registry state, and log correlation as complementary evidence. Never write runbooks assuming 100% trace sampling in production.

### 13.6. Leaving DEBUG Enabled Permanently After an Incident

Raising log verbosity for an investigation can make sense briefly with explicit scope, deadline, access controls, and owner. Afterward, convert insights into meaningful metrics/alerts or remove unhelpful log noise.

### 13.7. Forgetting the Telemetry Pipeline Itself

If `/actuator/metrics` shows meters yet dashboards are blank, the problem lies in the exporter, scraper, labels, or query. Do not touch event code before verifying the export path. Monitor collector health, drop rates, queues, and exporter errors appropriate to your stack.

## 14. Lab Exercise: Designing a Minimal Telemetry Package for Shop

### Prompt

A team operating a Spring Boot application with modules `orders`, `inventory`, and `notifications` currently has noisy duplicate logs, HTTP-only dashboards that cannot pinpoint failed events, and full-payload logging on every message. Redesign telemetry so **failed or retried events are investigable** without spiking series counts, trace volume, or log volume.

### Steps

1. **Draw the module graph.** Use `ApplicationModules.verify()` and `Documenter` to identify boundaries, public APIs, and dependencies across the three modules.
2. **Define three primary investigative questions.** E.g., "which module is slow?", "which handler failed?", "which events are retrying?"; specify minimal evidence sources for each.
3. **Inventory built-in signals.** Inspect Actuator, `MeterRegistry`, your Modulith version's event counter names, and current traces. Note what can be reused and what is missing.
4. **Design the schema.** Pick low-cardinality tags `module`, `event.type`, `outcome`; define where event IDs / trace IDs live and redaction policies.
5. **Instrument one handler.** Add only the right Observation or Timer; ensure exceptions report properly, logs carry cleaned-up correlation scopes, and double instrumentation is avoided.
6. **Verify async and retries.** Publish an event inside a real transaction, verify post-commit listener execution, executor context propagation, and attempt correlation by event ID.
7. **Cap telemetry.** Set sampling, retention, cardinality budgets, and the allowlist of events/code logged at INFO/WARN.
8. **Run T01–T15.** Focus on T05/T06/T09/T11/T12/T14: sufficient investigative evidence on errors even without traces; zero per-order series growth.
9. **Measure overhead.** Compare against baseline under identical workload for latency, CPU, log volume, series count, and exporter throughput; tune if over budget.
10. **Write the runbook.** From a handler-failed alert, on-call operators must locate the module, error category, event ID, and next remediation step without raw payloads.

### Deliverable Template

| Deliverable | Required Contents | Status |
| --- | --- | --- |
| Module graph | Boundaries and permitted dependencies | Not started |
| Telemetry contract | Investigative questions and matching metrics/traces/logs/registry | Not started |
| Schema and tag policy | Bounded tag sets; identifiers/correlation kept out of metrics | Not started |
| Handler instrumentation | Code and rationale avoiding duplicate instrumentation | Not started |
| Test evidence | T01–T15, especially async, failure, retry, and missing trace | Not started |
| Cost baseline | Series count, log bytes, spans/s, CPU/latency before/after | Not started |
| Runbook | Question-driven troubleshooting procedure without raw payloads | Not started |

**Completion criteria:** when a handler-failed alert fires, learners can identify the module, event type, error, publication state, and attempts using approved telemetry sources—while proving **zero dynamic IDs in metric tags**, **zero sensitive payload logging**, zero context leakage across tasks, and measured collection overhead within budget.

## References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module observability, event counters, and version-dependent customization.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): transactional listeners and Event Publication Registry.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation, context propagation, and interaction with built-in instrumentation.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracing bridges, sampling, correlation, and exporters.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): distinguishing high- and low-cardinality key values.
- [Micrometer — High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html): tracking and capping cardinality.

Effective telemetry for Spring Modulith starts with **being able to answer investigative questions**, then selecting the necessary metrics, spans, and logs. The module graph grounds interactions in architectural structure; Actuator and metrics detect anomalies at scale; traces reveal execution paths; event IDs, log correlation, and publication state preserve continuity across async execution or retries. When every signal has a clear purpose, the system remains investigable while keeping excess data and operational costs under control.
