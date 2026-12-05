# Designing Metrics That Never Miscount During Asynchronous Event Retries

In systems built with **Spring Modulith**, a single business event may be processed multiple times: a listener fails, a task is retried, the application restarts, or an operator replays an incomplete event publication. If you blindly increment an `orders.processed` counter every time a listener runs, a dashboard might report **three successful orders** when only **one order** was actually processed. This lesson shows how to design telemetry that separates **processing attempts** from **unique business outcomes**, keeping metrics accurate under retries.

This lesson belongs to the **Asynchronous Events** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. You will use Spring Modulith's application module boundaries and event publications, measure through **Micrometer/Actuator**, link **tracing** and **context propagation**, and use durable persisted data to verify metric accuracy. The focus is defining the meaning of every metric before writing code; configuring exporters or drawing dashboards only helps after clarifying **what unit is counted** and **when completion truly happens**.

## 1. The Problem: One Event, Multiple Listener Executions

Consider an application with two application modules:

- `orders` accepts an order, saves it inside a transaction, and publishes `OrderPlaced`.
- `inventory` listens for `OrderPlaced` to reserve the corresponding stock quantity.

The application emits **one event** for `order-17`, yet the listener may be invoked three times:

| Sequence | What Happened | Durable Persistence Outcome |
|---|---|---|
| Attempt 1 | Listener starts, hits a transient error before commit; transaction rolls back | No reservation persisted |
| Attempt 2 | Retry succeeds in reserving stock and commits | One reservation row |
| Attempt 3 | Same event is replayed; idempotency check sees the order is already processed | Still one reservation row |

Suppose metrics update accurately at each listener entry:

| Metric | Value | Accurate Interpretation |
|---|---:|---|
| `listener.attempts` | 3 | Three processing executions **started**, including retries |
| `listener.threw` | 1 | One execution threw an exception out of the listener body |
| `listener.returned` | 2 | Two executions returned normally, including one duplicate |
| `listener.duplicates` | 1 | One redelivered payload was detected and its side effect skipped |
| **`business.reservations_confirmed`** | **1** | Only one business outcome was committed |

If we name the counter at listener entry `reservations_confirmed`, our numbers are wrong even when business logic is completely bug-free.

### 1.1. Four Counting Units That Must Never Be Equated

**Event**: a logical event, typically carrying a stable `eventId` when the same publication is replayed.

**Attempt**: one consumer execution start, including a second or third execution for the same event.

**Publication**: a system record tracking delivery of an event to one listener. One event can go to multiple listeners; one publication can undergo multiple delivery/processing attempts.

**Business effect**: a durably persisted business outcome, such as a confirmed stock reservation for an order. This unit is typically keyed by `orderId` or a business idempotency key, which may differ from `eventId`.

The first step in metric design is picking one of these four concepts as the unit. Never assign the same metric name to different units.

## 2. Understanding Retries and Transaction Boundaries

Spring Modulith structures an application into modules with explicit boundaries. `orders` can publish domain events via Spring's `ApplicationEventPublisher`; `inventory` handles them via `@ApplicationModuleListener`. With the right configuration and version, this annotation supports transaction-bound asynchronous handling and the event publication registry.

```mermaid
sequenceDiagram
    autonumber
    participant O as orders
    participant R as Event publication registry
    participant I as inventory listener
    participant DB as Database
    O->>DB: Write Order(order-17)
    O->>R: Publish OrderPlaced
    Note over O,R: Commit event-publishing transaction
    R-->>I: Attempt 1
    I->>DB: Attempt reservation
    DB-->>I: Transient error / rollback
    I--xR: Listener throws error
    Note over R: Publication incomplete
    R-->>I: Attempt 2 (resubmit/retry)
    I->>DB: Reserve stock and commit
    I-->>R: Listener completed
    Note over R: Mark publication completed
    R-->>I: Attempt 3 (simulated duplicate delivery)
    I->>DB: Detect order-17 already processed
    I-->>R: Skip side effect, return normally
```

The diagram illustrates possible states, **not that Spring Modulith automatically retries on a fixed schedule or always produces a third attempt**. Resubmission timing, retry policies, publication storage, and completion marking depend on your application's configuration and operations.

Pay special attention to **the post-commit gap**: business work may commit successfully, yet the process dies before the publication is marked completed. On restart, the same publication runs again. Therefore, **listeners must be idempotent even when using a persistent event publication registry**.

### 2.1. Where Does "Success" Happen?

| Milestone | What Can Be Asserted | What Cannot Yet Be Asserted |
|---|---|---|
| Enter listener | An attempt has started | No business effect has happened |
| Method returns | Method body did not throw | Whether the enclosing transaction committed |
| Business transaction commits | Database changes are durable | Whether the registry marked the publication complete |
| Registry records completion | Publication marked complete per registry mode | Whether any external non-DB system processed exactly once |
| Dashboard receives metric | A data point was exported and scraped | That metrics are a transactional source of truth |

Consequently, in-listener counters should only describe **attempts** or **listener behavior**. Metrics like "confirmed orders" or "unique successful stock reservations" require a **committed transactional data source**.

## 3. Designing Metrics by Semantics, Not Method Names

For the sample system, define three groups:

| Group | Illustrative Metric Name | Type | Data Source / Unit |
|---|---|---|---|
| Listener operations | `shop.event.listener.attempts` | Counter | Each listener start |
| Listener operations | `shop.event.listener.terminations` | Counter | Method `returned` or `threw` |
| Listener operations | `shop.event.listener.duration` | Timer | Latency **per attempt** |
| Publication status | `shop.event.publications.pending` | Gauge | Incomplete publications per registry |
| Business | `shop.inventory.reservations.confirmed` | DB count | Unique `orderId`s in `CONFIRMED` state |
| Business | `shop.inventory.reservations.rejected` | DB count | Unique `orderId`s in `REJECTED` state |
| Business | `shop.inventory.reservation.completion.latency` | Stats per unique event | Time from request creation to **final recorded outcome** |

These names are **example conventions**, not default metrics guaranteed by Spring Modulith. Exporters may normalize names differently; inspect actual names at `/actuator/metrics` or in your backend.

**Core rules:**

- Counters on the listener execution path measure **attempts**, which can exceed event counts.
- Count unique business outcomes from persisted records guarded by **unique keys** and transactions, never using raw in-listener counters as the source of truth.
- One error can produce multiple failed attempts while still representing **one** unfinished business request.
- A `REJECTED` business outcome can still be a **technical processing success**: the listener returns cleanly, yet the order could not reserve stock.
- Per-attempt latency differs from end-to-end request latency, which includes retry wait times.

### 3.1. Defining SLIs and Exact Formulas

Example calculation for order reservation confirmation rate over a window:

\[
\text{Confirmation rate} =
\frac{\text{Unique orderIds with CONFIRMED outcome}}
{\text{Unique orderIds with CONFIRMED or REJECTED outcome}}
\]

Compute this over a consistent time window, service type, and terminal state definition. `PENDING` orders without an outcome must be tracked separately, never implicitly treated as successful.

To measure listener health:

\[
\text{Attempt failure rate} =
\frac{\text{Attempts ending with an exception}}
{\text{Total observed attempts}}
\]

This is an **attempt** rate, not a **failed order** rate. Under heavy retries, both numerator and denominator grow; never substitute this ratio for business success rate.

## 4. Building a Spring Modulith Example with Idempotency Keys

Minimal layout:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   └── events
│       ├── package-info.java
│       └── OrderPlaced.java
└── inventory
    ├── InventoryEventListener.java
    ├── InventoryReservationService.java
    └── InventoryAttemptMetrics.java
```

The `orders` module exposes the `orders :: events` contract to `inventory`, rather than letting consumers access internal entities or repositories. Example dependency enforcement in `inventory/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "orders :: events" }
)
package com.acme.shop.inventory;
```

File `orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

### 4.1. Event with Explicit Identifiers

```java
package com.acme.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        String orderId,
        String sku,
        int quantity,
        Instant occurredAt,
        String correlationId) {
}
```

How each identifier is used:

- `eventId`: logical event identity, kept constant when replaying the same publication.
- `orderId`: **business** key preventing double stock reservation for the same order. This is the primary idempotency key in this example.
- `correlationId`: ties logs and traces across steps; **not** a deduplication key.
- `occurredAt`: when business code created the event; usable for end-to-end completion latency when clocks are synchronized.

An order might occasionally emit multiple events with distinct `eventId`s (due to a publisher bugfix or workflow re-trigger). If the business invariant is "reserve stock at most once per order," deduplicating by `eventId` alone is **not enough**. Where one order reserves multiple line items, the right key is `(orderId, lineId)` or a reservation ID; this example intentionally assumes **one SKU per order** so `orderId` works directly.

### 4.2. Publisher in `orders`

```java
package com.acme.shop.orders;

import com.acme.shop.orders.events.OrderPlaced;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderService(ApplicationEventPublisher publisher, Clock clock) {
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void placeOrder(String orderId, String sku,
                           int quantity, String correlationId) {
        // TODO: validate and persist the order by orderId inside the transaction.
        var event = new OrderPlaced(
            UUID.randomUUID(), orderId, sku, quantity,
            clock.instant(), correlationId);
        publisher.publishEvent(event);
    }
}
```

This snippet needs a `Clock` bean and a real order persistence repository. The event is published inside the transaction so transactional listeners only execute once the publishing transaction commits under proper configuration. Ensure `eventId` creation and publication remain consistent; replaying an old publication must never mint a new `eventId`.

## 5. Preventing Duplicate Side Effects with Transactional Data

There is no reliable way to "fix counts" using only an in-JVM `AtomicInteger` or cache: restarts, multiple instances, and retries discard or bypass in-memory state. For stock reservation, enforce constraints in the **database**.

### 5.1. Illustrative PostgreSQL Schema

```sql
CREATE TABLE inventory_stock (
    sku TEXT PRIMARY KEY,
    available_quantity INTEGER NOT NULL
        CHECK (available_quantity >= 0)
);

CREATE TABLE inventory_reservation (
    order_id TEXT PRIMARY KEY,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    state TEXT NOT NULL
        CHECK (state IN ('PENDING', 'CONFIRMED', 'REJECTED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at TIMESTAMPTZ
);

CREATE INDEX inventory_reservation_completed_idx
    ON inventory_reservation (completed_at, state);
```

In this schema, `PRIMARY KEY(order_id)` is the **idempotency barrier**. If two threads simultaneously process `order-17`, PostgreSQL serializes the unique key conflict inside the transaction; only one transaction can insert that key. If the first transaction rolls back, the waiting transaction proceeds to insert the row.

`PENDING` is inserted inside the same transaction and must transition to `CONFIRMED` or `REJECTED` before commit. This example avoids committing standalone `PENDING` rows; if extended into a multi-step workflow, add an explicit state machine and recovery mechanism.

### 5.2. Service Applying the Effect Exactly Once

```java
package com.acme.shop.inventory;

import com.acme.shop.orders.events.OrderPlaced;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryReservationService {

    public enum Result { CONFIRMED, REJECTED, DUPLICATE }

    private final JdbcTemplate jdbc;

    public InventoryReservationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public Result apply(OrderPlaced event) {
        if (event.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid quantity");
        }

        int inserted = jdbc.update("""
            INSERT INTO inventory_reservation
                (order_id, sku, quantity, state)
            VALUES (?, ?, ?, 'PENDING')
            ON CONFLICT (order_id) DO NOTHING
            """,
            event.orderId(), event.sku(), event.quantity());

        if (inserted == 0) {
            Map<String, Object> stored = jdbc.queryForMap("""
                SELECT sku, quantity
                FROM inventory_reservation
                WHERE order_id = ?
                """, event.orderId());

            String storedSku = (String) stored.get("sku");
            int storedQty = ((Number) stored.get("quantity")).intValue();

            if (!event.sku().equals(storedSku)
                    || event.quantity() != storedQty) {
                throw new IllegalStateException(
                    "Order id reused with different payload");
            }
            return Result.DUPLICATE;
        }

        int changed = jdbc.update("""
            UPDATE inventory_stock
            SET available_quantity = available_quantity - ?
            WHERE sku = ? AND available_quantity >= ?
            """,
            event.quantity(), event.sku(), event.quantity());

        String nextState = (changed == 1) ? "CONFIRMED" : "REJECTED";
        jdbc.update("""
            UPDATE inventory_reservation
            SET state = ?, completed_at = now()
            WHERE order_id = ?
            """, nextState, event.orderId());

        return (changed == 1) ? Result.CONFIRMED : Result.REJECTED;
    }
}
```

**What guarantees correctness:**

1. `ON CONFLICT (order_id) DO NOTHING` prevents writing two reservations for the same database key.
2. `UPDATE inventory_stock ... AND available_quantity >= ?` conditionally decrements stock, preventing negative inventory when different orders contend on the same SKU.
3. Inserting the reservation, decrementing stock, and updating the state share one transaction. Any failure before commit rolls everything back.
4. On redelivery of an already-processed order, the method returns `DUPLICATE` without decrementing stock again. If the same `orderId` arrives with mismatched payload fields, it raises a contract conflict.
5. An out-of-stock `REJECTED` outcome is a terminal business state, **not** a technical failure to retry endlessly. If product requirements call for backordering and retrying when restocked, that is a separate workflow requiring its own states and keys.

This PostgreSQL example assumes one SKU per order, a single transaction manager covering the SQL statements, and validated inputs. On other RDBMS engines, adapt the UPSERT syntax and locking semantics accordingly. Unrecoverable exceptions caused by conflicting data require dead-lettering/controlled investigation; never configure infinite retries.

## 6. Measuring Attempts Accurately with Micrometer

These counters serve **listener behavioral diagnostics** and never replace querying business outcomes.

### 6.1. Meters in the `inventory` Module

```java
package com.acme.shop.inventory;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class InventoryAttemptMetrics {

    private final MeterRegistry registry;

    public InventoryAttemptMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void started() {
        Counter.builder("shop.event.listener.attempts")
            .description("Listener invocations started")
            .tag("consumer.module", "inventory")
            .tag("event.type", "OrderPlaced")
            .register(registry)
            .increment();
    }

    public void terminated(String outcome) {
        // outcome comes only from a fixed set: returned / threw
        Counter.builder("shop.event.listener.terminations")
            .tag("consumer.module", "inventory")
            .tag("event.type", "OrderPlaced")
            .tag("outcome", outcome)
            .register(registry)
            .increment();
    }

    public Timer.Sample startTimer() {
        return Timer.start(registry);
    }

    public void finishTimer(Timer.Sample sample, String outcome) {
        sample.stop(Timer.builder("shop.event.listener.duration")
            .tag("consumer.module", "inventory")
            .tag("event.type", "OrderPlaced")
            .tag("outcome", outcome)
            .register(registry));
    }
}
```

`Counter.builder(...).register(registry)` returns the meter registered for that name and tag set; applications must never create a separate counter per order or per correlation ID. These timers measure **per-attempt** duration, so their histograms/percentiles reflect retries as well.

### 6.2. Spring Modulith Listener

```java
package com.acme.shop.inventory;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryEventListener {

    private final InventoryReservationService reservations;
    private final InventoryAttemptMetrics metrics;

    public InventoryEventListener(InventoryReservationService reservations,
                                  InventoryAttemptMetrics metrics) {
        this.reservations = reservations;
        this.metrics = metrics;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        metrics.started();
        var timer = metrics.startTimer();
        String termination = "returned";

        try {
            var result = reservations.apply(event);
            // result is CONFIRMED, REJECTED, or DUPLICATE.
            // Do not increment a business-success counter here.
        } catch (RuntimeException ex) {
            termination = "threw";
            throw ex; // Let exception propagate so registry/handler marks failure.
        } finally {
            metrics.terminated(termination);
            metrics.finishTimer(timer, termination);
        }
    }
}
```

**Important caveat:** `returned` here means **the listener body ran to completion**, not that every enclosing transaction committed and the publication was marked complete. Annotation/AOP advisor ordering can make commit happen after the `finally` block. Therefore, label it `returned`/`threw`—never label it `committed` from this hook.

In-memory/exported metrics are **best effort**: if the process crashes before a scrape or push, an attempt can be lost. If the process is killed before `finally` runs, total `terminations` can be lower than `attempts`. That is why they suit operational telemetry rather than business ledgers or financial reporting.

### 6.3. Should You Add a Dedicated Duplicate Counter?

You may add `shop.event.listener.duplicates` when `result == DUPLICATE`, clearly documented as **duplicate attempt deliveries**, not unique logical events duplicated. Repeatedly replaying a publication continues incrementing this counter. Track duplicates only if operations genuinely need it to diagnose retries; never interpret it as "failed orders."

Similarly, a metric like `result=CONFIRMED` inside the listener only indicates an execution **returned `CONFIRMED`** in Java; it still does not replace committed `CONFIRMED` rows.

## 7. Deriving Business Metrics from a Durable Source

**The safest way to answer "how many orders were successfully reserved?"** in this lab is querying `inventory_reservation` **after commit**, not summing callback counters.

Example PostgreSQL queries:

```sql
-- Successfully reserved orders up to query time:
SELECT COUNT(*) AS reservations_confirmed
FROM inventory_reservation
WHERE state = 'CONFIRMED';

-- Orders rejected due to insufficient stock:
SELECT COUNT(*) AS reservations_rejected
FROM inventory_reservation
WHERE state = 'REJECTED';

-- Unique outcomes per UTC completion hour:
SELECT
    date_trunc('hour', completed_at AT TIME ZONE 'UTC') AS hour_utc,
    state,
    COUNT(*) AS unique_orders
FROM inventory_reservation
WHERE completed_at >= :from_time
  AND completed_at < :to_time
  AND state IN ('CONFIRMED', 'REJECTED')
GROUP BY 1, 2
ORDER BY 1, 2;
```

With this schema, `order_id` is the primary key, so `COUNT(*)` equals the unique `orderId` count in each state. If you store one row per attempt instead, equivalent queries must target a separate unique-keyed outcome table or use `COUNT(DISTINCT order_id)` aligned with business semantics.

### 7.1. How Gauges and Counters Differ

- **Gauges** represent point-in-time state, such as total reservations currently `CONFIRMED` or currently pending publications. Gauges can rise or fall if rows are canceled or purged.
- **Counters** represent cumulative events observed by a process; they reset on process restarts or instance churn, and backends apply `rate`/`increase` per scrape rules.
- **Hourly historical data** requires durable storage with timestamps and canonical states; you cannot reconstruct exact history solely from a current-state gauge.

If the table retains every reservation, `COUNT(*) WHERE state='CONFIRMED'` is the current total. If your business supports cancellations/refunds, "total ever confirmed" and "currently active" are **two distinct metrics**; add an audit/state-transition table instead of overloading one name for both.

### 7.2. Can Database Counts Be Exported to Prometheus?

Yes, provided their meaning is explicit: exposing `COUNT(*)` as a scrapeable **gauge** yields a snapshot measurement, not an exact per-event counter. For critical historical reporting, use database aggregate queries/tables, reconciliation jobs, or idempotently updated analytics pipelines.

If you need a "business event completed" stream pushed outside the DB, write an **outbox record in the same transaction** as the reservation, carrying a unique `event_id`/`order_id`. Downstream consumers must still deduplicate because external delivery/acks can repeat; a successful publish call never guarantees the destination metric incremented exactly once.

There is no atomic transaction spanning a database commit and an ordinary in-memory counter increment. Either ordering has a failure window:

```text
A. increment counter -> DB commit fails
   => Counter reports phantom success.

B. DB commit succeeds -> process dies before increment
   => Counter misses real outcome.

C. DB commit succeeds -> publication not yet marked completed
   => Retry may increment a second time.
```

Therefore, as **the source of truth**, rely on transactions, unique keys, and post-commit reconciliation.

## 8. Metrics for the Event Publication Registry

Spring Modulith's event publication registry (when configured with compatible persistence) tracks publications awaiting listener completion. A **pending publication** signals something to investigate, though it does not prove business work failed to commit: the side effect might have succeeded with only completion marking missing.

Suggested operational SLIs:

| Suggested Name | Definition to Align On |
|---|---|
| `publications.pending` | Publications not yet recorded complete at measurement time |
| `publications.oldest.age` | Age of the oldest pending publication |
| `publications.resubmitted` | Operator/job attempts requesting publication redelivery |
| `publications.completed` | Publications confirmed complete by the registry; distinct from business completion |
| `listener.attempts` | Number of times listeners started running |

Do not assume every Modulith version exposes these exact metrics automatically or provides one fixed Actuator endpoint to read them. Check your configured event publication backend (JDBC/JPA/other) and the query/status APIs of your version, then build suitable gauges/queries. In multi-instance deployments, never sum identical pending snapshots across instances; run one centralized query or label instances and read from a single designated source for cluster totals.

**Useful alerts** usually evaluate `pending_age` and completion rate rather than an instantaneous pending count. For example, a brief pending spike during a traffic burst is normal, whereas pending items exceeding SLO age warrant paging. Separate unretryable data failures from transient errors to prevent endless redelivery loops.

## 9. Tracing and Correlation When One Event Has Multiple Attempts

Metrics are aggregated, so never attach `eventId`, `orderId`, or `correlationId` as tags. Yet to investigate why attempts rose, operators need to trace **one specific event**.

### 9.1. How Trace Flows Can Shift Across Retries

```mermaid
flowchart LR
    A["orders: publish OrderPlaced<br/>correlationId=C17"]
    B["inventory attempt #1<br/>trace T1 - rollback"]
    C["inventory attempt #2<br/>trace T2 - commit"]
    D["inventory attempt #3<br/>trace T3 - duplicate"]
    A --> B
    A --> C
    A --> D
```

Three attempts may share a single trace if context propagates continuously, or belong to separate traces if executed after a restart, on different threads/executors, or via a broker. Never assume "same traceId implies same event" or "different traceId implies different events."

Structured logs should include:

- `eventId`, `orderId`, and `correlationId` (subject to data privacy and log access policies);
- module names `orders`/`inventory`, event type, and attempt outcome;
- `traceId` and `spanId` when trace context is present;
- safe failure reason without logging secrets, tokens, or sensitive PII.

If using Micrometer Tracing and MDC integration, verify trace context actually propagates across the `@Async` executor. With compatible Spring Framework / Micrometer Context Propagation, configure `ContextPropagatingTaskDecorator` on the exact executor in use. Broker propagation requires dedicated headers/libraries; during post-restart replays, a business correlation ID is generally far more useful than trying to extend a dead trace.

### 9.2. Cardinality: The Boundary of Metrics

Use tags with **bounded value sets**:

```text
consumer.module = inventory
event.type      = OrderPlaced
outcome         = returned | threw
business.state  = CONFIRMED | REJECTED
```

Never use:

```text
orderId         = order-17, order-18, ... (grows per order)
eventId         = <UUID per event>
correlationId   = <UUID per request>
exception       = <full exception message>
```

If every order creates a new time series, storage and query costs explode. Use logs, traces, or business data queries to look up individual orders; keep metrics for aggregation.

## 10. Setting Up Actuator and Observing Live Metrics

A Spring Boot application can add:

```xml
<!-- Spring Boot manages Micrometer and Actuator versions.
     Spring Modulith uses a BOM compatible with the project's Boot version. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-observability</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
```

For a durable event publication registry, add the persistence dependencies matching your Spring Modulith version (e.g., supported JDBC/JPA starters) and configure the datasource and schema migrations separately. Having only the observability or Actuator starter does not enable a persistent registry, tracing exporter, Prometheus registry, or retry scheduler.

Minimal development configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics
```

For Prometheus, add the matching registry and expose `prometheus` in permitted environments. For tracing, add a bridge/exporter and configure sampling. In production, secure Actuator on an administrative port/network and authenticate sensitive endpoints.

Verify:

```bash
curl -s http://localhost:8080/actuator/metrics
curl -s http://localhost:8080/actuator/metrics/shop.event.listener.attempts
curl -s http://localhost:8080/actuator/metrics/shop.event.listener.terminations
curl -s http://localhost:8080/actuator/metrics/shop.event.listener.duration
```

If a metric is missing, the listener may not have run yet, the meter may not be registered, or the endpoint may not be exposed. Check logs and the dependency tree before concluding code dropped events. Some backends export on an interval, so seeing a meter in Actuator does not guarantee data has already landed in the backend.

## 11. Testing Retries, Concurrency, and Reporting Accuracy

Simulate these states against a real database (such as PostgreSQL via Testcontainers) and measure both **row counts** and attempt metrics. Unit tests mocking repositories cannot prove unique constraints under concurrency.

| ID | Scenario | Business Outcome | Expected Metrics Outcome |
|---|---|---|---|
| RET-01 | Single event processed normally | One `CONFIRMED` | `attempts` +1 |
| RET-02 | Pre-commit failure, then retry succeeds | One `CONFIRMED` | `attempts` +2; one `threw` attempt |
| RET-03 | Same event replayed after commit | Still one `CONFIRMED` | `attempts` +1; `duplicates` may increment |
| RET-04 | Two consumers receive same `orderId`, same SKU/quantity | One reservation, stock decremented once | May see 2 attempts; never 2 outcomes |
| RET-05 | Two consumers with different `orderId`s, same SKU, stock enough for one | One `CONFIRMED`, one `REJECTED` | Two attempts; business results show two rows with distinct states |
| RET-06 | Same `orderId` with different SKU/quantity | No extra reservation written | Reports conflict; not treated as a benign duplicate |
| RET-07 | DB commit succeeds, process crashes before completion ack | Retry does not decrement stock again | `attempts` increments on new run; business count unchanged |
| RET-08 | Process crashes before metric scrape/export | Business data stays intact after commit | Attempt counters may lose data; never use as financial truth |
| RET-09 | 1,000 distinct `orderId`s | 1,000 unique DB results (given sufficient stock) | Time-series count does not grow per `orderId` |

### 11.1. Concrete Quantitative Scenario

Seed `inventory_stock(sku='BOOK', available_quantity=5)`. Send `OrderPlaced(orderId='order-17', sku='BOOK', quantity=1)`. Deliberately inject a transient pre-commit failure on attempt 1, allow a retry, and then replay once more.

Expected database query results:

```sql
SELECT order_id, sku, quantity, state
FROM inventory_reservation
WHERE order_id = 'order-17';
-- 1 row: order-17 | BOOK | 1 | CONFIRMED

SELECT available_quantity
FROM inventory_stock
WHERE sku = 'BOOK';
-- 4 (decremented only once)
```

Starting from `attempts=0` with no lost telemetry, after three listener invocations we observe `attempts=3`, `terminations{outcome="threw"}=1`, and `terminations{outcome="returned"}=2`. In real deployments, an instance's counters reset on restart; comparisons must account for instance scope and collection intervals.

### 11.2. Validating Metric Accuracy Against Ground Truth

Write an integration test or reconciliation report pulling `COUNT(*)` from `inventory_reservation` and comparing against the business numbers shown on the dashboard for the same window and states. If a dashboard built from listener counters disagrees, fix **the metric definition** or data source—never apply fudge factors assuming each event retries at most N times.

For concurrency tests, execute two transactions genuinely in parallel, wait for both to finish, and inspect remaining stock. Avoid simulating concurrency with two sequential calls, which never exercises race conditions.

## 12. Common Counting Mistakes

| Practice | Why It Is Wrong | Better Alternative |
|---|---|---|
| `counter.increment()` at listener entry named `orders.completed` | Retries inflate "success" counts | Name it `attempts`; query completed counts from DB |
| Incrementing counter when method returns | Commit may happen after method return | Persist business result in transaction; query after commit |
| Relying on `eventId` while ignoring `orderId` | Two distinct `eventId`s can trigger the same side effect | Use a domain-appropriate business idempotency key |
| Deduplicating via local in-memory cache | Cache vanishes on restart and fails across instances | Unique constraint / durable inbox inside transaction |
| Treating `REJECTED` as a technical failure | Valid business rejection is still a terminal business outcome | Separate business outcomes from handler terminations |
| Counting publication completions as completed orders | One event can have multiple subscribers; acks can lag or replay | Separate publication metrics from business outcomes |
| Putting dynamic IDs in metric tags | Cardinality explodes with event volume | Keep IDs in logs/traces; use bounded metric tags |
| Using per-attempt timers for end-to-end latency | Misses retries and queue waits | Persist `occurredAt`/`completedAt` and measure end-to-end |
| Swallowing exceptions to avoid retries | Registry may mark publication completed despite failed DB work | Handle intentional cases explicitly; rethrow transient failures |
| Retrying every error infinitely | Data or conflict errors never self-heal | Classify errors, bound retries, and route to manual handling |

## 13. Hands-On Exercise and Acceptance Criteria

Implement on a Spring Boot application using Spring Modulith with two modules, `orders` and `inventory`:

1. **Define counting units.** Document `attempts`, `terminations`, `pending`, `business CONFIRMED`, and `business REJECTED`, specifying data sources and update points.
2. **Create event and listener.** Publish `OrderPlaced` inside `orders`'s transaction and handle it with `@ApplicationModuleListener` in `inventory`; enable persistent event publications to test post-restart replay.
3. **Protect business effects.** Create the database schema with `PRIMARY KEY(order_id)` and conditional stock updates. Verify idempotency even with two running instances.
4. **Add operational telemetry.** Measure attempt counters and timers via Micrometer using a fixed tag set, keeping correlation/event IDs in logs/traces.
5. **Build business reports.** Query the reservation table by state/time and explain why outcome counts remain invariant under replays.
6. **Inject deliberate failures.** Force the first transaction to roll back, retry, and then deliver a duplicate; observe three attempts yet only one `CONFIRMED`.
7. **Evaluate runtime observability.** Inspect metrics via Actuator, check pending/completed publications in your enabled backend, cross-check traces across attempts, and keep management endpoints secured.

**Deliverables:** publisher/listener code, idempotent schema and service, meter definitions, business metric queries, RET-01 through RET-09 results, and an explanation of how double counting is prevented. Prove accuracy using database queries and real fault injection, not just dashboard screenshots.

### Self-Check Questions

1. Why doesn't `attempts=3` contradict `confirmed=1`?
2. Why doesn't completing the listener body guarantee the transaction committed?
3. If commit succeeded yet the process died before the registry recorded completion, how can a replay occur?
4. Why might deduplicating solely by `eventId` violate "reserve stock at most once per order"?
5. Which metrics should count retries, and which must rely on transactional data?
6. Why are per-attempt duration and end-to-end business operation latency two distinct metrics?
7. When an instance restarts, what happens to in-memory counters, and why does that leave completed order counts in the database unchanged?
8. If `orderId` is added as a Micrometer counter tag, how does observability system cost change?
9. When the registry shows pending yet the reservation table already shows `CONFIRMED`, which step must you inspect?
10. Should out-of-stock errors be retried indefinitely like transient database connection errors? Why or why not?

**Key takeaway:** retries are normal in asynchronous event processing. A sound measurement design truthfully captures both **attempt volume** and **unique business outcomes**. Spring Modulith, Actuator, tracing, and Micrometer illuminate an event's journey; transactions, unique keys, and durable records prove the effect happened once according to business rules.
