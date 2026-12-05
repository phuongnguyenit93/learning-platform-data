# Limitations when events are retried or published multiple times

## 1. Problem statement: does a rising counter mean multiple business successes?

Suppose a Spring Boot application organized with **Spring Modulith** has two application modules:

- `order` persists orders and publishes `OrderPlaced`.
- `inventory` listens to `OrderPlaced` to deduct stock quantities.

Observability records **100 publications** of `OrderPlaced` in five minutes. Can we conclude 100 distinct orders were created and stock was reserved successfully 100 times? **No.** A request might be retried, the same event might be published multiple times, a listener might fail and be retried, or an event might be dispatched to multiple distinct listeners.

That is why the lesson **“Limitations when events are retried or published multiple times”** in the **Event metrics** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** teaches how to read event publication metrics, use the Event Publication Registry and traces to observe inter-module interactions, and verify modular architecture in a running environment.

After this lesson, you can:

1. Distinguish **logical event**, **publish invocation**, **publication record**, **listener invocation**, and **successful business effect**.
2. Explain why `module.events.published` is insufficient to compute successful transaction counts or retry counts.
3. Understand states and resubmission capabilities of the Spring Modulith Event Publication Registry.
4. Design idempotent listeners to process repeated events without deducting stock twice.
5. Propose complementary metrics, logs, and traces to distinguish retries, duplicates, errors, and backlogs.

## 2. Five commonly confused counting units

| Unit | Description | Question it answers |
| --- | --- | --- |
| **Logical event** | One business event representing a single fact, e.g., “order X was created”; should carry a stable identifier | How many **distinct** business changes occurred? |
| **Publish invocation** | One call to `ApplicationEventPublisher.publishEvent(...)`, recorded by instrumentation where applicable | How many times did code emit an event instance? |
| **Publication record** | A record in the Event Publication Registry for **one event and one target listener** tracked by the registry | Which listener still has a publication pending? |
| **Delivery/processing attempt** | One actual invocation of a listener, including retries | How many times was the handler attempted? |
| **Successful business effect** | A business change committed or accepted by an external service | How many times was stock actually reserved / payment recorded? |

These units **do not have a 1:1 relationship**. One publish can create two publication records because two transactional listeners exist. One publication record can go through three attempts before completing. Conversely, two publishes caused by duplicate requests can represent **one logical event** if they share the same stable business identifier.

Illustrative example:

```mermaid
flowchart LR
    B["1 logical event: OrderPlaced #A"] --> P["1 publish"]
    P --> R1["Publication record: inventory"]
    P --> R2["Publication record: notification"]
    R1 --> A1["Attempt 1: FAILED"]
    A1 --> A2["Attempt 2: COMPLETED"]
    R2 --> A3["Attempt 1: COMPLETED"]
    A2 --> E1["1 inventory change"]
    A3 --> E2["1 notification"]
```

In this scenario, counts can look like:

| Quantity | Illustrative value |
| --- | ---: |
| Logical events | 1 |
| Application event publishes | 1 |
| Registry publication records | 2 |
| Total listener invocations | 3 |
| Completed executions per listener | 2 |
| Successful business effects | Up to 2 distinct side effects; verify separately |

Therefore, **never calculate retry rate by subtracting system-wide publishes directly from record counts or listener invocation counts**: multiple listeners and timing differences put numerator and denominator in different units.

## 3. Which event metrics does Spring Modulith provide?

When using Spring Modulith observability, official documentation describes two counter types:

| Micrometer Meter | Meaning | Notable default tags |
| --- | --- | --- |
| `module.events.published` | Aggregated counter of domain event publications | `module.event.type`, `module.identifier`, `module.name` |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Dedicated counter by module and event type, extendable with customization | `module.identifier`, `module.name` |

In the second name, `$moduleIdentifier` and `$simpleEventTypeName` are **placeholders replaced with actual values**, such as an event from module `order`. These are Micrometer names; when exported to Prometheus, dots and counter suffixes typically convert to underscores and `_total`. Inspect actual series names on `/actuator/prometheus` rather than guessing exact names across registry versions.

### 3.1. What does the counter actually count?

The event publication counter indicates **instrumented publishing activity**. It does not confirm:

- The publisher's transaction ultimately committed.
- The event represents a **unique** order.
- A specific listener started or finished.
- The handler ran only once.
- Database or external system effects committed.
- A retry occurred.

For example, suppose a publisher calls `publishEvent(new OrderPlaced(...))` inside a transaction that later rolls back: the publish call ran in code, yet that does not guarantee the business action committed. Similarly, if a request retry makes code publish twice, the counter can increment twice even though both express the same order intent.

**Never interpret `module.events.published` as “events processed successfully”.** It is an event-emission metric, not a listener outcome metric.

### 3.2. Republishing vs. resubmitting an old publication are different

Two flows are often loosely called “retry”:

1. **Republishing:** code calls `ApplicationEventPublisher.publishEvent(...)` again, e.g., because a client resent a request. This is a new publish action; event publish meters observe the new publish if it passes through instrumentation. The registry may create a fresh set of publication records for listeners.
2. **Resubmitting an incomplete/failed publication:** the Event Publication Registry finds an existing record and asks the listener to try again. This is another **listener attempt** on an existing publication, which cannot be assumed to be a new publisher call or a new logical event.

Resubmission paths and instrumentation points can differ across versions and configurations, so do not use deltas in `module.events.published` to deduce resubmission counts. For exact attempt counts, check Event Publication Registry metadata or listener-side metrics.

## 4. Four scenarios that skew numbers

### Scenario A — One event, two listeners

`order` publishes one `OrderPlaced` and has two transactional listeners: `inventory` and `notification`.

```text
order.publishEvent(OrderPlaced #A)   => publish counter +1
  ├── inventory listener            => 1 publication record
  └── notification listener         => 1 publication record
```

If both listeners succeed, the registry can record two completed publications while the publish counter increments only by one. Do not compare total completed publications against publishes as if they were the same kind of object.

### Scenario B — Listener fails, then gets resubmitted

`order` publishes once. `inventory` tries handling it, hits a database error, and an operator later resubmits:

```text
T0  OrderPlaced #A published                 : publish = 1
T1  inventory attempt 1 -> error             : attempts = 1
T2  publication in FAILED state
T3  resubmit FAILED publication
T4  inventory attempt 2 -> completed         : attempts = 2
```

Here **publish may stay at 1**, attempts are 2, and completed publications are 1. If partial side effects occurred before the error or before the registry recorded completion, retries can repeat side effects unless the handler is idempotent.

### Scenario C — Client retries, same business intent published twice

A client calls `POST /orders`, times out, and retries. Without command-level idempotency on the server, it may produce two `OrderPlaced` events:

```text
POST /orders (attempt 1) -> publish OrderPlaced
POST /orders (attempt 2) -> publish OrderPlaced
```

These are **two publish actions**, distinct from resubmitting an existing publication. To ensure only one order is created, you need command-layer idempotency (such as a request idempotency key and unique constraint), not the Event Publication Registry alone.

### Scenario D — Listener finishes the side effect, yet crashes before recording completion

A listener calls an external service that executes a payment, then the application crashes before marking the publication complete. After recovery, the publication may be reprocessed.

```text
listener -> payment provider: charge #A  (already succeeded)
listener -> crashes before recording COMPLETED status
registry -> publication needs recovery
resubmit -> listener attempts charge #A again
```

If the payment provider lacks idempotency keys or lookup for prior transactions, the retry can create **two payment transactions**. A local database transaction cannot roll back a charge already completed in an external system.

## 5. What does the Event Publication Registry track?

Spring Modulith's Event Publication Registry writes a publication per target transactional event listener managed by the registry. By default, listeners meta-annotated with `@TransactionalEventListener` fall within this scope; `@ApplicationModuleListener` belongs to that group. A plain synchronous `@EventListener` does not automatically get a publication record in the registry.

Depending on the persistence starter (JDBC/JPA/MongoDB/Neo4j) and active config, publications persist alongside the event-publishing transaction. If the listener completes successfully, the publication is marked completed. On error, incomplete metadata is kept for recovery/resubmission. **The registry does not make external side effects automatically exactly-once.**

### 5.1. Publication statuses in Spring Modulith 2.x

Starting in Spring Modulith **2.0**, the publication lifecycle is modeled explicitly:

| Status | Meaning | What to observe |
| --- | --- | --- |
| `PUBLISHED` | Publication recorded, awaiting processing | Age of the publication if backlogged |
| `PROCESSING` | Listener picked it up and is executing | Execution duration, hangs/crashes |
| `FAILED` | Listener threw an error or publication marked stale | Error type, failure timestamp, retry eligibility |
| `RESUBMITTED` | Failed publication re-queued for another attempt | Attempt count and latest resubmission time |
| `COMPLETED` | Listener succeeded per registry mechanism | Do not equate with guaranteed external side-effect correctness |
| `ABANDONED` | Retries stopped per abandon policy, available since **2.2** | Requires separate handling/reconciliation workflow |

Two metadata fields are especially useful:

- `EventPublication.getCompletionAttempts()`: listener invocation attempts tracked by the registry, incremented when transitioning to `PROCESSING`, including crashes mid-run.
- `EventPublication.getLastResubmissionDate()`: timestamp of the latest resubmission.

These are better sources than `module.events.published` when asking **“how many times has the listener tried?”**.

**Limitation:** Some systems still run Spring Modulith 1.x, where APIs and lifecycle states differ from 2.x. Do not build dashboards directly expecting `FAILED/PROCESSING/RESUBMITTED/ABANDONED` states without confirming your version.

### 5.2. Retries and recovery are not automatically right for every deployment

Spring Modulith provides `FailedEventPublications.resubmit(ResubmissionOptions)` to resubmit FAILED publications (since 2.0). `IncompleteEventPublications` also offers APIs to recover incomplete publications. `spring.modulith.events.republish-outstanding-events-on-restart` enables automatic recovery on restart, though it is **disabled by default** and not recommended blindly in multi-instance deployments where another instance may still be processing.

Since 2.0, a Staleness Monitor can mark publications stuck waiting/processing too long as failed when non-zero thresholds are configured. With default staleness thresholds of 0, automatic staleness marking does not run. Since 2.2, `AbandonPolicy` or attempt limits stop retrying unrecoverable errors.

These are **conditional recovery mechanisms**, not a guarantee every failure retries immediately or indefinitely. Define separate policies for transient vs. permanent errors, batch sizes, backoff, and attempt caps.

## 6. Designing idempotent consumers

**Idempotent** means processing the same **logical event** multiple times produces the same desired business outcome as processing it once. To achieve this:

1. Assign a stable `eventId` to each logical event. Preserve that ID on redelivery.
2. At each consumer, use `(consumer, eventId)` as a deduplication key.
3. Record the processed marker and business mutation inside **the same local database transaction** when both share the same datastore.
4. When calling external systems, use an idempotency key or reconciliation check on that system; a local database transaction cannot span an external service.
5. For client commands, you may also need an API/order-level idempotency key to prevent re-emitting an event with a **new eventId** for the same order.

### 6.1. An event with a stable ID

Define the contract in the `order` API package:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderPlaced(
    UUID eventId,
    UUID orderId,
    String sku,
    int quantity
) {}
```

`eventId` identifies one business event. When the registry redelivers the same event, the ID remains intact in the payload. If a client retry makes the server create a new logical event with a different ID, the consumer **cannot reliably detect** the duplicate using `eventId` alone; the command layer must also check `orderId` or an idempotency key.

### 6.2. Example PostgreSQL schema

```sql
CREATE TABLE inventory_stock (
    sku           varchar(80) PRIMARY KEY,
    available_qty bigint NOT NULL CHECK (available_qty >= 0)
);

CREATE TABLE processed_events (
    consumer      varchar(80) NOT NULL,
    event_id      uuid NOT NULL,
    processed_at  timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer, event_id)
);
```

The primary key `(consumer, event_id)` lets the same event be processed **once per consumer**. Two independent listeners do not share a marker row and accidentally block each other.

### 6.3. Atomic marker insertion and stock deduction in the listener

The example below assumes `spring-modulith-starter-jdbc` for the publication registry, Spring JDBC, PostgreSQL, and Spring-managed event listeners:

```java
package com.example.shop.inventory;

import com.example.shop.order.OrderPlaced;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOnOrderPlaced {

    private final JdbcTemplate jdbc;
    private final MeterRegistry meters;

    InventoryOnOrderPlaced(JdbcTemplate jdbc, MeterRegistry meters) {
        this.jdbc = jdbc;
        this.meters = meters;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        meters.counter(
            "app.inventory.listener.attempts",
            "event_type", "OrderPlaced"
        ).increment();

        int inserted = jdbc.update("""
            INSERT INTO processed_events (consumer, event_id)
            VALUES (?, ?)
            ON CONFLICT (consumer, event_id) DO NOTHING
            """, "inventory", event.eventId());

        if (inserted == 0) {
            meters.counter(
                "app.inventory.listener.duplicates",
                "event_type", "OrderPlaced"
            ).increment();
            return; // Event was already processed in a prior transaction.
        }

        int updated = jdbc.update("""
            UPDATE inventory_stock
            SET available_qty = available_qty - ?
            WHERE sku = ? AND available_qty >= ?
            """, event.quantity(), event.sku(), event.quantity());

        if (updated != 1) {
            throw new IllegalStateException("Inventory reservation failed");
        }
    }
}
```

**Why does this example prevent duplicate stock deduction?**

- `@ApplicationModuleListener` is a shortcut for a transactional, asynchronous listener running in its own transaction after the originating transaction commits. Both JdbcTemplate calls in the handler share **the same listener transaction**, given an appropriate transaction manager.
- On the first successful run, the `processed_events` row is inserted and stock is deducted within the same transaction.
- If the same `eventId` is redelivered after the prior transaction committed, the primary key makes `INSERT ... ON CONFLICT DO NOTHING` return 0; the handler skips deducting stock.
- If the stock update fails, the exception rolls back the transaction, including the newly inserted marker row. Retries can still try processing again.
- If two attempts run concurrently, the unique constraint enforces database-level synchronization; only one transaction can commit the marker for the same `(consumer, eventId)`.

**Example limitations:** `ON CONFLICT` syntax is PostgreSQL-specific; adapt for other databases. Real code must validate `quantity > 0`, `sku`, and stock update permissions. With multiple transaction managers, ensure the listener and both tables genuinely share **one** local transaction; otherwise atomicity breaks.

### 6.4. Listener metrics also have limitations

`app.inventory.listener.attempts` increments when the listener **starts running**, covering both retries and duplicates. `app.inventory.listener.duplicates` increments when the listener detects an already-processed ID. They **do not** prove the transaction committed because Micrometer counters do not roll back when a database rolls back. If you need a “committed successfully” metric, record it after commit or derive it from durably persisted data; to evaluate publication status, inspect the registry.

If an exception is thrown before reaching the duplicate branch, the attempts counter still increments, while failed outcomes may need separate instrumentation (such as a wrapper tracking outcome, logs, and registry status). Never label these counters “successful orders”.

## 7. Another approach: idempotency with external systems

When `payment` calls a payment gateway, the provider's transaction cannot be merged into the PostgreSQL transaction above. Options include:

- Send a **stable idempotency key**, derived from the logical payment intent ID, to the provider if its API supports it.
- Persist payment intent status in the local database; on retry, look up the existing transaction by that key before charging.
- Use an outbox or suitable transaction coordination pattern when sending commands/events over a broker.
- Maintain a manual reconciliation workflow if the provider times out after executing the side effect before returning a response.

**Never generate a new idempotency key on every retry.** That defeats the provider's duplicate-prevention mechanism.

Similarly, consumers receiving events over a message broker face *at-least-once* delivery. Account for broker redelivery, manual replay, producer republication, and application retries—not just Event Publication Registry retries.

## 8. Which metrics to measure for an accurate system view?

### 8.1. Recommended signal suite

| Signal | Source | Purpose |
| --- | --- | --- |
| `module.events.published` | Spring Modulith observability | Track event publish rate by module and type |
| `app.inventory.listener.attempts` | Custom counter at the listener | Know how many times the handler was called, including retries |
| `app.inventory.listener.duplicates` | Custom counter | Track how often already-processed IDs were detected |
| Listener failures by `event_type`/`consumer` | Custom counter or observation | Track business/technical failures |
| Age/count of `FAILED`/`PUBLISHED`/`PROCESSING` publications | Registry or custom aggregated metric | Detect backlogs, stuck tasks, incomplete recovery |
| `completionAttempts` and `lastResubmissionDate` | Publication metadata (2.x) | Analyze processing attempt history of a publication |
| Listener duration | Micrometer Timer or trace span | Spot slow listeners and evaluate performance |
| Business outcomes | Committed order/inventory/payment rows | Confirm actual business side effects |

Spring Modulith **does not automatically generate all custom metrics** in this table. Publication counters come from Modulith, whereas attempts, duplicates, failures, backlogs, or business outcomes require additional instrumentation or data queries.

### 8.2. Actuator and Prometheus example

A development configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus,modulith"
```

Spring Modulith observability (such as `spring-modulith-starter-insight`), Actuator, and `micrometer-registry-prometheus` are required to use the Prometheus exposition endpoint. If Java code references `MeterRegistry` in compile scope, ensure `micrometer-core` is on the compile classpath.

After publishing events, query the meters:

```powershell
curl.exe http://localhost:8080/actuator/metrics/module.events.published
curl.exe http://localhost:8080/actuator/metrics/app.inventory.listener.attempts
curl.exe http://localhost:8080/actuator/prometheus
```

Before any event is published or listener invoked, the corresponding meters may not be registered yet. Counter values can reset after restarts; use `rate` or `increase` over a time window in Prometheus.

PromQL examples **requiring verification against actual series/label names** in `/actuator/prometheus`:

```promql
# Event publish rate by module and event type
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[5m])
)
```

```promql
# Listener invocations over 30 minutes, including retries
increase(app_inventory_listener_attempts_total[30m])
```

```promql
# Duplicate events detected over 30 minutes
increase(app_inventory_listener_duplicates_total[30m])
```

Never take `increase(attempts) / increase(module_events_published)` directly and call it a retry rate: attempts may span multiple listeners, publishes and attempts may fall in different time buckets, and meters can encounter sampling/scrape resets. To find the duplicate ratio within **the same listener**, you can compute `duplicates / attempts` over the same time window and tags, while still understanding its business meaning; a duplicate does not always mean a registry retry.

## 9. Tag cardinality, traces, and event correlation

Investigating duplicate events may require `eventId`, `orderId`, or `publicationId`. However, these have enormous cardinality and **should not be used as Micrometer/Prometheus tags**.

| Use as metric tags | Put in controlled logs or traces |
| --- | --- |
| `module.identifier` | `eventId` |
| `event_type` | `orderId` |
| `consumer` with finite values | `publicationId` |
| `outcome=success/duplicate/failure` | Trace ID/span ID |
| `failure_category=transient/permanent` | Sanitized detailed error info |

Every distinct tag value can generate a new time series. Putting UUIDs into metric tags drives up storage and query costs rapidly, and risks exposing unnecessary details.

Traces help follow **a single execution**, yet asynchronous event listeners do not run on the publisher request's call stack. When switching threads or re-running a publication minutes later, trace context might not propagate or a new trace may start. Therefore:

1. Use metrics to detect duplicate/error rates and anomalous time windows.
2. Use logs carrying event ID / consumer / publication ID to correlate attempts over time.
3. Use traces to inspect latency and errors per attempt when tracing is instrumented, sampled, and exported.
4. Use the registry to confirm whether a publication is processing, completed, failed, or resubmitted.

**Never rely on a missing trace to conclude no retry occurred.** A retry may occur in another process or be dropped by sampling; metrics and the registry supply information a single trace lacks.

## 10. End-to-end diagnostic scenario

Suppose after a deployment, the number of “order placed” notifications users receive spikes abnormally.

| Step | What to check | Example finding | How to interpret |
| --- | --- | --- | --- |
| 1 | `module.events.published` for `OrderPlaced` | Publish rate has not risen | No evidence yet that producer is publishing more |
| 2 | `notification` attempt counter | Attempts doubled | Listener may be getting invoked multiple times |
| 3 | `notification` registry | Many FAILED/RESUBMITTED publications, completionAttempts > 1 | Retries are happening on existing publications |
| 4 | Logs correlated by `eventId` | Same ID received multiple times | Strengthens redelivery hypothesis |
| 5 | Notification database/provider | Same ID sent notification multiple times | Listener is not idempotent or provider lacks deduplication |
| 6 | After fixing | Duplicate attempts may still occur, yet business effect does not repeat | Idempotency works; continue watching backlog/errors |

Another scenario: the publish counter doubles **and** the registry shows multiple new publications with different `eventId`s for the same `orderId`. Then investigate API command/request retries and unintended new event creation instead of merely tweaking consumer resubmission logic.

### Handling permanent errors

An event with an invalid payload or a nonexistent SKU can fail forever if retried unchanged. Do not resubmit indefinitely. Spring Modulith 2.2 supports `AbandonPolicy`; applications should separate transient from permanent errors and define handling procedures for abandoned publications. `FAILED`/`ABANDONED` backlogs are a separate concern from publication rate.

## 11. Common wrong conclusions

| Wrong conclusion | Correct understanding |
| --- | --- |
| “Publish counter increased by 2 means 2 distinct orders.” | Two publishes may belong to one business intent; rely on identifiers/reconciliation. |
| “Publish counter is 1 so the listener ran only once.” | The registry can resubmit and the listener can have multiple attempts. |
| “One publish always creates exactly one publication record.” | The registry typically creates one record per **target transactional listener**. |
| “COMPLETED publication proves the external system wasn't double-charged.” | Completion describes listener completion per the registry; external effects require idempotency/reconciliation. |
| “Adding a unique constraint after deducting stock still prevents duplicates.” | The marker and stock change must share the same transaction and execute in the right order before side effects repeat. |
| “Minting a new eventId on each retry is fine.” | If the ID changes, consumers struggle to recognize the same logical event. |
| “All registry states are built into default event metrics.” | Publish counters and publication lifecycles are two separate data sources. |
| “Spring Modulith always enables retries automatically.” | Check specific version configuration and resubmission policies. |
| “An event with no trace was never retried.” | Sampling, async propagation, and backends can cause missing traces. |
| “Attaching eventId as a Prometheus tag speeds up debugging.” | Cardinality is far too high; place IDs in controlled logs/traces. |

## 12. Verifiable hands-on lab

Run in a development environment with PostgreSQL and at least one transactional listener:

1. **Baseline:** publish a single `OrderPlaced` with `eventId=A`. Record the publication meter, publication record count, and listener attempts.
2. **Simulate failure:** force `inventory` to throw an exception before commit. Verify stock stays unchanged, the marker also rolls back, and the registry records the version-appropriate failure state.
3. **Resubmit:** after fixing the fault, resubmit the old publication. Verify attempts increase, `eventId` stays unchanged, and only one stock change commits.
4. **Test duplicate after success:** intentionally emit a fresh publication carrying the **same `eventId=A`**. Verify the idempotency marker skips the second stock deduction even though the publish counter may increment.
5. **Test command retry:** resend the same API request so it emits an event with `eventId=B`. Observe that `eventId`-based deduplication does not block `B`; add a command-side idempotency key / unique business constraint on the publisher.
6. **Test multiple listeners:** add `notification`. Verify a single publish can create two publication records without equaling two logical events.
7. **Verify observability:** distinguish `module.events.published`, `listener.attempts`, `listener.duplicates`, registry states, and final business data.

Completion checklist:

- [ ] Correctly distinguish the five counting units: logical event, publish, publication, attempt, business effect.
- [ ] Understand that event publish metrics cannot confirm listener completion or transaction commit.
- [ ] Explain the difference between republishing and resubmitting an old publication.
- [ ] Know that the registry manages publications per transactional listener, potentially creating multiple records per event.
- [ ] Know how to use `completionAttempts`/`lastResubmissionDate` and supported statuses in Spring Modulith 2.x.
- [ ] Implement deduplication with a stable ID, keeping marker and database mutation in one transaction.
- [ ] Recognize the limits of local transactions regarding external system APIs.
- [ ] Avoid using `eventId`/`orderId`/`traceId` as metric tags.
- [ ] Maintain panels/dashboards separating publishes, attempts, duplicates, failures, and backlogs.

## 13. References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): `module.events.published` counters and supported tags.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, Event Publication Registry, lifecycle states, resubmission, and completion attempts.
- [Spring Modulith — EventPublicationRegistry API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/core/EventPublicationRegistry.html): storing, querying, and marking publications.
- [Spring Modulith — IncompleteEventPublications API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/IncompleteEventPublications.html): resubmitting incomplete publications.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, Actuator, Prometheus, and metric naming conventions.
- [Micrometer — Concepts: Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): counter semantics and using rates instead of raw cumulative values.
