# Designing Alerts by Module and Event

## 1. The Problem: Detecting Failures in the Right Module and Event

Within **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**, Spring Modulith is used to describe application module boundaries and observe interactions across a Spring Boot application using the module graph, Actuator, event metrics, tracing, and context propagation. In the **Practical Design** chapter, this lesson covers designing **alerts by module and event**: when a business flow fails, alerts must indicate **which module**, **which event or listener**, **what the business impact is**, and **who should handle it**.

Suppose a commerce application has these modules:

- `ordering`: creates orders and publishes `OrderPlaced` after persisting the order.
- `inventory`: reserves stock upon receiving `OrderPlaced`.
- `billing`: generates an invoice upon receiving `OrderPlaced`.
- `notification`: sends a notification after the invoice is created.

The flow can succeed in `ordering` yet fail in `billing` minutes later. The order-creation HTTP request still returns success, while the buyer never receives an invoice. Alerts relying solely on HTTP 5xx or CPU will miss this scenario completely.

**Illustrative operational target:** 99% of orders have an invoice generated within **2 minutes** of valid event publication; no critical publication stuck longer than **5 minutes**; listener failures must be identified per module and event. This is an **illustrative SLO for this lesson** and must be tuned to product requirements and third-party SLAs.

```mermaid
flowchart LR
    A["ordering<br/>OrderPlaced"] --> B["Event Publication Registry<br/>(if enabled)"]
    B --> C["inventory listener"]
    B --> D["billing listener"]
    D --> E["InvoiceCreated"]
    E --> F["notification listener"]
    B -.-> G["Backlog / oldest age"]
    C -.-> H["Success / failure / duration"]
    D -.-> H
    F -.-> H
    G --> I["Prometheus + Alertmanager"]
    H --> I
    I --> J["Runbook + Owner"]
```

These are **conditional branches depending on actual configuration**: not every system enables the Event Publication Registry, and using Spring application events does not automatically create a durable queue. Never design alerts for metrics not actually provided by your infrastructure.

## 2. Identify Where Events Are Stored and Processed

Map the event journey before picking metrics. With Spring Modulith, `@ApplicationModuleListener` provides a convenient way to handle events asynchronously post-commit in a separate transaction. When using the Event Publication Registry, the system records a publication for each transactional listener and marks it completed once the listener succeeds.

| Mechanism | What Can Be Observed? | What Must Not Be Inferred |
|---|---|---|
| `ApplicationEventPublisher` + synchronous listener | Emission, errors, and listener duration (when instrumented) | No default asynchronous queue backlog |
| `@Async`/`@ApplicationModuleListener` | Executor active threads, queue depth if executor is instrumented; listener duration | Queue depth is not equal to incomplete publications in the registry |
| Event Publication Registry | Incomplete publications, oldest age, state/attempts if supported by version | One publication corresponds to **one delivery to one listener**, not necessarily one domain event |
| Kafka | Consumer lag by partition/group; separate handler latency | Offset lag does not automatically equal seconds of delay |
| RabbitMQ | Ready, unacknowledged, delivery rate | Ready ≠ unacked; cannot be arbitrarily added to registry backlog |
| Direct cross-module call | Method/HTTP duration, exceptions, error rate | No event publication exists merely because an edge appears on the module graph |

**Example:** a single `OrderPlaced` delivered to two listeners—`billing` and `inventory`—can produce **two publications**. If both fail, the registry holds two incomplete records even though only **one order** is involved. Dashboards must label this "outstanding listener publications," not "unprocessed orders."

In Spring Modulith 2.0+, the publication lifecycle distinguishes states `PUBLISHED`, `PROCESSING`, `COMPLETED`, `FAILED`, and `RESUBMITTED`; `ABANDONED` was added in 2.2. Older release lines may not offer the same state set. Verify against your exact version before designing state-based alerts or automated resubmission.

## 3. Select Signals by Business Impact

A sound design starts from user behavior and SLOs before mapping to metrics.

| Operational Question | Proposed SLI / Metric | Example Target or Alert Condition |
|---|---|---|
| Order created but invoice missing? | Percentage of orders with an invoice within 2 minutes, measured from **business state** | Below 99% over evaluation window |
| Is the `billing` listener failing? | Failed executions divided by total executions, by module/event | Error rate > 5% over 10 minutes with sufficient sample volume |
| Which publications are stuck long-term? | Outstanding count + oldest publication age | Oldest age > 5 minutes and outstanding > 0 |
| Is a downstream dependency slowing handling? | p95/p99 handler duration by module/event | Exceeds baseline and corresponding SLO |
| Is the executor queue saturated? | Queue size + active threads + rejected tasks | Sustained queue growth and saturated thread pool |
| Are broker consumers keeping up? | Consumer lag/ready/unacked + consumption rate | Growing backlog alongside rising business latency |
| Is monitoring data broken? | Exporter `up`, timestamp of last successful sample | No metrics collected within expected observation interval |

**Layering SLIs:** "event published" measures intent to process; "listener succeeded" measures one handler's outcome; "invoice exists and is retrievable" reflects true business completion. Never use a publish counter as proof that the entire chain completed.

### Timings to Distinguish

Define `t0` = event created, `t1` = persisted to registry/broker, `t2` = listener starts, `t3` = business handling finishes, `t4` = result committed/visible to customer:

- **Start lag:** `t2 - t1`, reflecting wait time before listener execution if `t1` is timestamped.
- **Handler duration:** `t3 - t2`, reflecting execution time of listener code.
- **Business completion latency:** `t4 - t0`, typically the most reliable SLI for user experience.
- **Oldest outstanding age:** `now - t1` of the oldest incomplete publication; may be a failed publication lingering for days.

If an event carries an `occurredAt` timestamp assigned before transaction commit, `listenerStart - occurredAt` includes pre-commit transaction time. Across multiple processes, timestamps from different machine clocks can suffer clock skew; durations measured inside one JVM should use timers/monotonic clocks.

## 4. Metric Sources: Built-In vs. Custom Additions

### 4.1. Metrics Provided by Spring Modulith

When Spring Modulith observability is enabled, the documentation describes two groups of domain event publication counters:

- `module.events.published`: aggregate counter of published events, tagged with low-cardinality tags such as `module.identifier` and `module.event.type`.
- `module.events.published.<moduleIdentifier>.<simpleEventTypeName>`: dedicated counter per event type and module, extensible with additional tags via the corresponding customizer API.

Spring Modulith also instruments calls entering module APIs and emits spans carrying tags such as `module.identifier`, `module.name`, `module.method`, and `module.invocation-type`. That data connects module diagrams to runtime flows.

**Core limitation:** publication counters do not indicate whether listeners succeeded or failed, and `/actuator/modulith` primarily exposes **module structure**, not queue backlogs or success rates. Never label application-built gauges or timers as "default Spring Modulith metrics."

### 4.2. Metrics to Instrument in the Application

| Proposed Application Metric | Type | Low-Cardinality Tags | Measurement Source |
|---|---|---|---|
| `app.module.listener.executions` | Counter | `module`, `event`, `outcome` | `try/finally` block in listener |
| `app.module.listener.duration` | Timer, histogram | `module`, `event`, `outcome` | Listener execution duration |
| `app.module.publications.outstanding` | Gauge | `module` (or `listener` if managed) | Registry datastore/repository |
| `app.module.publications.oldest.age` | Gauge (seconds) | `module` | Age of oldest incomplete publication |
| `app.module.publications.sample.time` | Gauge (epoch seconds) | `module` | Time of last successful sample refresh |
| `app.business.invoice.completion` | Timer, histogram | `flow`, `outcome` | Business completion in `billing`/reconciliation |
| `app.module.listener.rejected` | Counter | `module`, `executor` | Executor rejections if applicable |

The `app.*` names here are **conventions for this exercise**, not default Spring Modulith metrics. Instrument only stages with reliable data sources. If you do not yet have a way to query publication age or business completion timestamps, document it as "SLI not yet available" and plan the instrumentation.

## 5. Metric Label Design and Ownership

Tags must identify where processing occurred while avoiding time-series explosion.

| Label | Example | Characteristics |
|---|---|---|
| `module` | `billing`, `inventory` | Bounded value set aligned with module graph |
| `event` | `OrderPlaced`, `InvoiceCreated` | Event type name; update consistently on refactor |
| `listener` | `billing.createInvoice` | Use only a known finite set of listeners |
| `outcome` | `success`, `failure` | Bounded values, clearly defined |
| `environment` | `prod`, `staging` | Usually attached by exporter/scrape pipeline |
| `service`, `cluster` | `shop-monolith`, `east` | Distinguish apps/clusters to prevent cross-aggregation |
| **Do not use** `orderId`, `customerId`, `eventId`, `traceId` | Per-request UUIDs | High cardinality, memory/cost explosion, hard to alert on |

Each critical module should have an explicit **owner**, SLO, runbook, and on-call rotation. For example, `billing` is owned by Payment/Finance Platform, while `notification` belongs to Customer Messaging; urgency depends on impact, not just module name.

**Do not attach unchecked dynamic Java types from payloads** as tags if types can vary dynamically. Use fixed event names published in contracts; class renames must accompany dashboard/alert updates.

## 6. Enable Actuator and the Metrics Export Pipeline

The example uses Spring Boot and Spring Modulith managed via compatible BOMs. The Spring Modulith Insight starter provides Actuator and observability integration; Prometheus requires the matching Micrometer registry.

```groovy
dependencies {
    // Spring Boot / Spring Modulith BOM and versions are managed in the build.
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")

    // Only when the app uses JDBC-backed Event Publication Registry:
    implementation("org.springframework.modulith:spring-modulith-starter-jdbc")
}
```

Depending on your build, include appropriate Spring Boot/JDBC dependencies and schemas. Do not add a second persistence starter if the application already uses another registry store. Adding `spring-modulith-starter-jdbc` is conditional—**not required** solely to count published events.

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus,modulith
```

Read `/actuator/metrics/module.events.published` to inspect Micrometer names and tags; use `/actuator/prometheus` to verify names after Prometheus conversion. In Prometheus, counters typically gain a `_total` suffix and `module.events.published` typically exports as `module_events_published_total`. Dotted tags like `module.identifier` typically become `module_identifier`. **Verify actual names on the endpoint**; never copy PromQL to production before seeing the live series.

`/actuator/modulith` can be used to verify module identifiers and the dependency graph, but it is not an alerting endpoint for pending events. Secure Actuator endpoints on internal networks with organization-level access controls; never expose sensitive topology and business metrics publicly by accident.

## 7. Instrument Listeners: Errors, Execution Duration, and State

Example where `ordering` provides a typed event in its public API:

```java
package com.acme.shop.order;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(UUID orderId, Instant occurredAt) {}
```

The `billing` module registers an `@ApplicationModuleListener` and measures it with Micrometer. `InvoiceService` is assumed to exist in business logic and must be idempotent because events can be retried or replayed.

```java
package com.acme.shop.billing;

import com.acme.shop.order.OrderPlaced;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InvoiceOnOrderPlaced {

    private final InvoiceService invoices;
    private final MeterRegistry registry;

    InvoiceOnOrderPlaced(InvoiceService invoices, MeterRegistry registry) {
        this.invoices = invoices;
        this.registry = registry;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        Timer.Sample timer = Timer.start(registry);
        boolean success = false;

        try {
            // Must ensure two invoices are never created for the same orderId.
            invoices.createIfAbsent(event.orderId());
            success = true;
        } finally {
            String outcome = success ? "success" : "failure";

            Counter.builder("app.module.listener.executions")
                    .tag("module", "billing")
                    .tag("event", "OrderPlaced")
                    .tag("outcome", outcome)
                    .register(registry)
                    .increment();

            timer.stop(Timer.builder("app.module.listener.duration")
                    .description("Business handler execution duration")
                    .tag("module", "billing")
                    .tag("event", "OrderPlaced")
                    .tag("outcome", outcome)
                    .publishPercentileHistogram()
                    .register(registry));
        }
    }
}
```

Key points to watch:

1. Exceptions are allowed to **propagate out of the listener** after `finally` so publication management knows the listener failed. Swallowing exceptions and returning normally can cause the registry to mark the publication completed despite the business failure.
2. `Timer.Sample` measures in-process execution duration; this metric may **exclude** transaction commit time or the registry marking `COMPLETED` after the method returns.
3. `success=true` here means the business method did not throw an exception. It does not prove the customer already sees the invoice; for an end-to-end SLO, instrument the business confirmation milestone.
4. The Timer enables histograms for Prometheus p95/p99 queries. Histograms carry storage cost; enable them only on metrics serving SLOs and bound bucket proliferation.
5. `orderId` is not used as a metric tag. Record it in logs/traces under data protection rules to link to specific traces.

Because `@ApplicationModuleListener` runs in its own transaction, commit failures can occur after the method finishes—outside the `try/finally` block shown. To measure **post-commit success**, observe publication/transaction status or place metrics at the business-state confirmation step. Never treat successful listener return counts as an "exactly-once" guarantee.

## 8. Measure Outstanding Publications: Design an Infrastructure Adapter

To alert on backlogs, distinguish:

- **Outstanding publications**: publications not yet confirmed completed, potentially including pending, processing, or failed depending on store and version.
- **Queue depth**: tasks waiting in an executor or broker, usually **excluding** tasks currently executing.
- **Oldest age**: age of the oldest incomplete publication, crucial because even a single long-stuck event violates SLOs.

When using the registry, query aggregates directly from storage grouped by target listener/module or agreed states. With large tables, do not deserialize full event payloads on every Prometheus scrape. Scheduled sampling caps query load.

The following example is an **illustrative application adapter**. `PublicationBacklogReader` is **not a Spring Modulith API**; projects must implement it against the JDBC/JPA/MongoDB/Neo4j repository and schema of their version.

```java
package com.acme.shop.observability;

import java.time.Instant;
import java.util.concurrent.atomic.AtomicLong;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

// Project implements readForModule() using an aggregate query over the registry store.
interface PublicationBacklogReader {
    BacklogSnapshot readForModule(String module);
}

record BacklogSnapshot(long outstanding, long oldestAgeSeconds) {}

@Component
class BillingPublicationMetrics {

    private final PublicationBacklogReader reader;
    private final AtomicLong outstanding = new AtomicLong();
    private final AtomicLong oldestAge = new AtomicLong();
    private final AtomicLong lastSampleEpoch = new AtomicLong();

    BillingPublicationMetrics(
            PublicationBacklogReader reader, MeterRegistry registry) {
        this.reader = reader;

        Gauge.builder("app.module.publications.outstanding",
                        outstanding, AtomicLong::get)
                .tag("module", "billing")
                .description("Incomplete listener publications")
                .register(registry);

        Gauge.builder("app.module.publications.oldest.age",
                        oldestAge, AtomicLong::get)
                .baseUnit("seconds")
                .tag("module", "billing")
                .description("Age of oldest incomplete publication")
                .register(registry);

        Gauge.builder("app.module.publications.sample.time",
                        lastSampleEpoch, AtomicLong::get)
                .baseUnit("seconds")
                .tag("module", "billing")
                .description("Time of last successful registry sample")
                .register(registry);
    }

    @Scheduled(fixedDelay = 30_000)
    void sample() {
        BacklogSnapshot snapshot = reader.readForModule("billing");
        if (snapshot.outstanding() < 0 || snapshot.oldestAgeSeconds() < 0) {
            throw new IllegalStateException("Invalid backlog snapshot");
        }

        outstanding.set(snapshot.outstanding());
        oldestAge.set(snapshot.oldestAgeSeconds());
        lastSampleEpoch.set(Instant.now().getEpochSecond());
    }
}
```

Enable scheduling via `@EnableScheduling` in an application `@Configuration`. In a real adapter, `readForModule("billing")` must map accurately to `billing`'s listener targets and avoid double-counting publications during joins. Use existing state columns and indexes on the registry store and cap query cost.

Adapter design constraints:

- If multiple instances read **one shared registry database**, every instance's Gauge counts the whole system. Dashboards should use `max` or elect a single collector; `sum` will multiply by replica count.
- If each instance owns an **independent partition**, attach a partition label and `sum` by ownership; do not use `max` instead.
- When the sampling job fails, the Gauge retains its previous value: `sample.time` (epoch seconds) detects **staleness**. Add sampling-failure logs/counters as needed.
- When there are zero outstanding publications, standardize on `oldestAge=0`. When the registry is down or queries fail, **never** convert the error into `0`, which produces a "false green."
- On Spring Modulith 2.x, split `PUBLISHED`, `PROCESSING`, `FAILED`, `RESUBMITTED`, and `ABANDONED` into distinct alert groups if supported by your store/version. Do not lump all of them together as a simple pending queue.

Outside the registry, if bottlenecks sit in executors or brokers, add queue depth, active threads, rejected counts, or consumer lag/ready/unacked metrics respectively. Never sum `outstanding + consumer lag` as "total pending orders," as that can double-count stages of a single event.

## 9. PromQL from SLIs to Alerts

The queries below use **the application metric names declared in the examples**; verify actual exporter names/tags before deploying. `Timer` emits histograms when `publishPercentileHistogram()` is enabled; Prometheus typically exports `_seconds_bucket`, `_seconds_count`, and `_seconds_sum`.

### 9.1. Event Publication Rate

```promql
# Built-in Spring Modulith counter, if observability is enabled.
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[5m])
)
```

This chart measures publisher load, but **does not prove downstream processing completed**.

### 9.2. Listener Error Ratio by Module/Event

```promql
sum by (module, event) (
  rate(app_module_listener_executions_total{outcome="failure"}[10m])
)
/
clamp_min(
  sum by (module, event) (
    rate(app_module_listener_executions_total[10m])
  ),
  1e-9
)
```

The result is a ratio between 0 and 1. Combine it with a minimum sample guard—e.g., `sum by (module,event)(increase(app_module_listener_executions_total[10m])) >= 50`—so a single error on one request does not trigger an exaggerated "100% failure" page.

### 9.3. p95 Handler Duration

```promql
histogram_quantile(
  0.95,
  sum by (le, module, event) (
    rate(app_module_listener_duration_seconds_bucket[5m])
  )
)
```

This histogram measures **handler** execution time, not necessarily end-to-end duration. Compare it against business-outcome latency and queue wait time to pinpoint root causes.

### 9.4. Backlog and Oldest Publication

```promql
# When all instances reflect one shared registry store:
max by (module) (app_module_publications_outstanding)

max by (module) (app_module_publications_oldest_age_seconds)

# Seconds since the last registry metric refresh:
time() - max by (module) (app_module_publications_sample_time_seconds)
```

In multi-cluster production, include `environment`/`cluster` in labels and grouping clauses. If series vanish completely, `max` expressions return no data; monitor exporter `up` or metric presence separately.

### 9.5. Example Prometheus Alert Group

This example gives **starting thresholds for testing**, not universal recommendations for every system:

```yaml
groups:
  - name: modulith-event-alerts
    rules:
      - alert: ModulithPublicationStuck
        expr: |
          max by (module) (app_module_publications_oldest_age_seconds{module="billing"}) > 300
          and on (module)
          max by (module) (app_module_publications_outstanding{module="billing"}) > 0
        for: 5m
        labels:
          severity: page
          team: billing
        annotations:
          summary: "Publication incomplete for over 5 minutes: {{ $labels.module }}"
          description: "Inspect registry state, listeners, DB, and retries."

      - alert: ModulithListenerErrorRateHigh
        expr: |
          (
            sum by (module, event) (
              rate(app_module_listener_executions_total{module="billing",outcome="failure"}[10m])
            )
            /
            clamp_min(
              sum by (module, event) (
                rate(app_module_listener_executions_total{module="billing"}[10m])
              ),
              1e-9
            )
          ) > 0.05
          and on (module, event)
          sum by (module, event) (
            increase(app_module_listener_executions_total{module="billing"}[10m])
          ) >= 50
        for: 5m
        labels:
          severity: warning
          team: billing
        annotations:
          summary: "High listener error rate: {{ $labels.module }} / {{ $labels.event }}"
          description: "Cross-check traces, publication status, and downstream dependencies."

      - alert: ModulithPublicationSampleStale
        expr: |
          time() - max by (module) (
            app_module_publications_sample_time_seconds{module="billing"}
          ) > 120
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Backlog data not updated: {{ $labels.module }}"
```

The alerts above only watch `module="billing"` and route to the `billing` on-call team. For other modules, create matching rules or use a managed `module → team` mapping. The example rules also assume a single environment/cluster; add consistent scoping to expressions and labels in multi-environment deployments.

**Blind spot:** `ModulithPublicationSampleStale` only works once the series has appeared at least once. If the entire exporter or app is down, use `up == 0`/`absent_over_time` alerts and monitor scrape targets to catch complete telemetry loss. Listener meters may not exist before the first invocation; **never** alert on "missing listener events" when the system is validly idle.

## 10. Severity Tiers, Evaluation Windows, and Avoiding Alert Fatigue

A tiered approach:

| Tier | Illustrative Condition | Target | Action |
|---|---|---|---|
| **P1 / page** | Invoicing SLO threatened, critical backlog stuck too long, or many orders unable to complete | `billing` on-call / incident commander | Verify impact, contain blast radius, execute recovery runbook |
| **P2 / warning** | Listener error rate exceeds threshold over 10 minutes with sufficient samples | Module owner | Check downstream services, recent deploys, retries, and payload errors |
| **P3 / ticket** | p95 rises above baseline while business SLO is still met | Module owner | Profile performance and plan optimization |
| **Monitoring-health** | Exporter losing data or registry samples stale | Platform / observability | Restore instrumentation and pipeline before trusting dashboards |

Tune thresholds using real measurements:

- **Use sufficiently long windows** to avoid flapping on single transient errors, yet short enough to detect SLO violations promptly. For example, `for: 5m` requires the condition to persist continuously.
- **Combine ratio and volume** for low-rate events: 1 failure out of 1 attempt is 100%, which does not warrant a page if manual recovery is acceptable.
- **Pair backlog count with oldest age**: a mild backlog spike during a batch run can be normal; a single 30-minute-old publication (`count=1`) can still be severe for invoicing.
- **Suppress duplicate alerts**: route by owner, group by `module,event`, and inhibit symptom alerts when a root incident (e.g., shared database outage) is already firing.
- **Use time-bounded maintenance silences** with an approver and reason; never mute alerts permanently after one noisy incident.

For end-to-end success SLOs, consider **multi-window burn-rate** alerts instead of a fixed 5-minute error window. A short window catches fast outages while a long window confirms meaningful error-budget burn; tune burn-rate multipliers to your SLO and traffic history.

## 11. Connect Alerts to the Module Graph, Tracing, and Context Propagation

The **module graph** and `/actuator/modulith` show structural dependencies—for example, `billing` has an `EVENT_LISTENER` dependency on `ordering`. However, they cannot confirm whether the handler succeeded at 14:00. Alerts require runtime metric evidence.

When a `billing / OrderPlaced` alert fires, the runbook can guide responders:

1. Read metric dashboards: `app.module.listener.executions`, handler duration, outstanding count, and oldest age.
2. Search traces/spans tagged with module and method: `module.identifier`, `module.invocation-type`, `module.method`, filtered to the incident window.
3. Starting from `billing`, inspect downstream dependencies in traces—DB, HTTP clients, Kafka, or other application modules.
4. Use event/business identifiers to cross-check **in access-controlled logs or business queries**; never attach sensitive IDs as metric/Alertmanager labels.
5. If spans linking `ordering` to `billing` are missing, check context propagation across `@Async`/executors, sampling, and exporters. A broken trace does not prove the event was never sent.

```mermaid
flowchart TD
    A["Alert: billing / OrderPlaced"] --> B["Metrics: failure + latency + oldest age"]
    B --> C["Traces: listener and downstream calls"]
    C --> D["Module graph: boundaries & dependencies"]
    D --> E["Logs / registry / business state"]
    E --> F{"Where is the error or slowdown?"}
    F -->|"Listener logic"| G["Fix data / code bug"]
    F -->|"Downstream"| H["Restore DB / API / broker"]
    F -->|"Backlog"| I["Throttle load, scale workers, safe recovery"]
```

Context propagation is the responsibility of the executor/tracing stack: with custom executors, you may need `ContextPropagatingTaskDecorator` or the equivalent Spring Boot configuration for your exact version. Never assume log correlation propagates automatically across every async branch or broker.

## 12. Runbooks for Three Critical Alerts

### 12.1. Publication Stuck Beyond Age Threshold

**Symptom:** oldest age > 5 minutes and outstanding > 0 while `ordering` continues publishing.

**Checks:** Which listener target is piling up? Is state `PUBLISHED`, `PROCESSING`, `FAILED`, or `ABANDONED`? Is the registry DB reachable? Is the executor queue full? Is the listener timing out downstream? Are retry/resubmission policies configured?

**Response:** fix the root cause, restore downstream health, and consider **bounded resubmission** using the capabilities of your running version. For operations with side effects, confirm idempotency or verify transaction state before replaying. Never delete outstanding records just to drop the Gauge to 0.

### 12.2. Listener Error Rate Spike

**Symptom:** over 10 minutes, many `OrderPlaced` events fail in `billing`; handler failure ratio > 5%.

**Checks:** exception types, validation errors, DB deadlocks, downstream HTTP 429/503, recent deployments, error breakdown by event subtype, attempt counts, and count of missing invoices.

**Response:** roll back or hotfix if deploy-induced, throttle concurrency or trip circuit breakers protecting downstream dependencies, then recover once stable. Retries must follow event policy and business contracts.

### 12.3. Stale Backlog Data

**Symptom:** `sample.time` stops advancing while event publishing continues, or exporter `up` drops.

**Checks:** is the scheduled job running (`@EnableScheduling`)? Are registry queries timing out? Is the DB pool exhausted? Did credentials change? Is Prometheus scraping the right instance/namespace? Is the Gauge frozen at a flat stale line?

**Response:** repair the sampling pipeline; mark dashboards as **unreliable** until data refreshes. Never report "zero backlog" when data collection is broken.

## 13. Ensure Alert Accuracy in Multi-Instance Deployments

In production, multiple app instances often share one registry database and broker:

- For **per-instance listener counters**, `sum by (module,event)` is usually appropriate once Prometheus handles series cleanly; inspect `instance` labels and duplicate event delivery behavior.
- For **outstanding Gauges from a shared datastore**, use `max` or export from a single elected collector; never `sum` readings of the same publication set.
- For **broker lag**, always group by consumer group and partition properly; never add lags from unrelated consumer groups as one backlog.
- For **event handler duration**, aggregate histograms sharing the exact same bucket schema before computing p95; never average per-instance p95 values.
- For **stale or missing metrics**, distinguish app down, scrape failure, absent series due to zero events, and registry-sampler job errors.
- For **resubmission**, account for multi-instance contention and registry policies; even one extra successful retry can duplicate side effects if business logic lacks idempotency.

Formulas also depend on `environment`, `service`, `cluster`, `module`, `event`, and `listener`. Filter consistently so staging is never mixed with production or two apps sharing the module name `billing`.

## 14. Hands-On Lab: Designing and Testing Alerts

This lab can be run with `ordering`, `billing`, Prometheus, and a compatible registry:

1. **Baseline:** publish 20 `OrderPlaced` events and generate invoices successfully. Verify published event counters increment, listener execution successes increment, and backlog returns to 0 after completion. Verify one invoice per `orderId`.
2. **Slow handler:** intentionally inject a 3–5 second delay in `InvoiceService` in a test environment. Send enough traffic to observe handler p95 rising and backlog accumulating. Compare against business completion latency.
3. **Business failure:** make `InvoiceService` throw an exception for a batch of events. Verify listener failure counters increment and the registry keeps publications incomplete/failed per version behavior.
4. **Recovery:** restore the listener and replay failed publications via controlled procedure; confirm no duplicate invoices are created and outstanding/oldest-age return to expected levels.
5. **Broken telemetry pipeline:** stop the sampling job or break the query adapter. Confirm the stale-data alert fires and dashboards do not render sampling failures as zero backlog.
6. **Zero traffic:** stop publishing events while keeping the app healthy; confirm no false alert fires for "missing listener counter" simply because no new events arrived.
7. **Multi-instance:** start two instances reading the same registry. Confirm the outstanding Gauge is not double-counted and listener Counters aggregate accurately.
8. **Trace context:** pick a specific event and correlate logs/traces across `ordering` and `billing`; inspect context propagation config if spans split.
9. **Owner walkthrough:** simulate P1 and P2 alerts; on-call responders must identify the right module, event, runbook, impact, and safe recovery action.

Run these tests in environments isolated from real orders/payments. When using message brokers or external services, build test doubles or sandboxes capable of reproducing delays and failures.

### Acceptance Criteria

Alerts meet acceptance criteria when:

- Triggered by **signals tied to SLOs or actual failures**, not merely event existence.
- Displaying **module**, **event/listener**, **environment**, severity, and **owner**.
- Avoiding false positives on zero traffic, missing snapshots, or multi-instance Gauge duplication.
- Linking directly from alert to dashboard, traces, access-controlled logs, and recovery runbook.
- Backed by test evidence for success, failure, backlog, recovery, lost metrics, and multi-instance behavior.

## 15. Practical Implementation Checklist

- [ ] Business-flow SLOs are agreed upon, distinguishing publication, listener completion, and business completion.
- [ ] Critical modules, events, module graph boundaries, and owners are documented.
- [ ] Real data sources are verified (Spring Modulith event counters, registry, executor, broker, business state).
- [ ] Built-in metrics are distinguished from custom metrics, with explicit name/tag/unit contracts.
- [ ] Tags use only bounded value sets; no event ID, order ID, or trace ID in metric labels.
- [ ] Listener errors are recorded and propagated cleanly; duration histograms measure the right timing boundary.
- [ ] Backlog Gauges use proper aggregation without double-counting listeners/instances and include a freshness metric.
- [ ] PromQL/Alertmanager rules are verified against actual exporter metric names and labels.
- [ ] Thresholds, `for` durations, minimum sample guards, severities, and module-owner routing are configured.
- [ ] Telemetry-loss alerts exist; missing metrics are never treated as "0 errors."
- [ ] Tracing and context propagation are verified across async boundaries, with registry/broker recovery runbooks.
- [ ] Retries/resubmissions are bounded, observable, and idempotent against duplicate side effects.
- [ ] Dashboards, alerts, runbooks, and module graphs are updated whenever modules/events are renamed or Spring Modulith is upgraded.

### References

- [Spring Modulith — Production-ready Features: Actuator, Metrics, and Tracing](https://docs.spring.io/spring-modulith/reference/production-ready.html)
- [Spring Modulith — Working with Application Events, Event Publication Registry, and Lifecycle](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Fundamentals and Application Module Discovery](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Boot — Metrics and Task Executor Instrumentation](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Micrometer — Concepts: Timers, Counters, and Gauges](https://docs.micrometer.io/micrometer/reference/concepts.html)
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — PromQL Functions and Histogram Quantiles](https://prometheus.io/docs/prometheus/latest/querying/functions/)
