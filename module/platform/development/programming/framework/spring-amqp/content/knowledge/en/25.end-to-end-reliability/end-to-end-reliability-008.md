# Handling Duplicate, Late, or Obsolete Events in Spring AMQP

## 1. Why Can a Valid Message Still Corrupt Data?

A **Spring AMQP** application typically uses `RabbitTemplate` to publish events and `@RabbitListener` to consume messages from RabbitMQ. Exchanges, queues, and bindings handle routing; acknowledgements, retries, and dead-lettering handle error recovery. However, **a successfully delivered message does not mean the event should still be applied to current state**.

Consider a service building order state from events:

1. `OrderConfirmed` version 1 confirms order `ORDER-1001`.
2. `OrderCancelled` version 2 cancels the order.
3. A duplicate of `OrderConfirmed` version 1 arrives again because the consumer lost connection before the broker received the ack.
4. An `OrderConfirmed` version 3 event arrives after the order was already cancelled; even though its version is newer, **re-confirming** is no longer valid under business rules.

If the listener blindly reads the payload and executes `UPDATE orders SET state = ...`, the final state can be flipped backward from `CANCELLED` to `CONFIRMED`.

This lesson focuses on three situations:

| Situation | Symptoms | Desired handling |
| --- | --- | --- |
| **Duplicate event** | Same `eventId` delivered multiple times. | Do not repeat side effects; acknowledge (ack) the message after safe checks. |
| **Late / out-of-order event** | `aggregateVersion` is lower than, equal to, or far ahead of current version. | Ignore older versions; for version gaps, wait/recover missing prior events or resync from source. |
| **Obsolete / expired event** | Order is already in a terminal state, or event exceeded its business validity window. | Record the skip decision without breaking invariants; optionally update observed version depending on policy. |

**Goal:** implement a consumer capable of making explicit **apply / duplicate / stale / obsolete / expired / retry / dead-letter** decisions, even with multiple instances running concurrently. This is a core pillar of **end-to-end reliability** alongside retries, DLQs, transactions, and system observability.

## 2. Do Not Confuse the Three Forms of "Duplicate" and "Late"

### 2.1. Duplicate: the same event delivered again

RabbitMQ with manual acknowledgements supports **at-least-once** processing during redeliveries. A consumer may commit to the DB and disconnect before its ack reaches the broker; the broker can then redeliver **the same message**. A producer can also retry publishing after missing a publisher confirm, creating an extra copy.

Do not use `deliveryTag` as a dedup key: the tag is only meaningful within a channel. The `redelivered` flag is useful for diagnostics, yet **insufficient** to prove a message was never processed or carries the same business meaning. You need a stable key from the producer, typically `eventId`.

### 2.2. Late: an event emitted earlier but observed later

RabbitMQ preserves delivery ordering only within specific scopes, so multiple consumers, requeues, retry queues, and concurrent publish streams can cause **business completion order** to diverge from source event order. Never assume system-wide strict ordering.

Example:

```text
Source emits:      ORDER-1001 v1 (confirmed) -> v2 (cancelled)
Consumer observes: ORDER-1001 v2              -> v1
```

If events are **deltas** ("increment by 1", "subtract 50", "transition NEW to CONFIRMED"), applying v2 before v1 can produce wrong results or fail preconditions. If events are **full state snapshots** from a trusted source, the application can adopt a "higher version wins" policy without needing every intermediate version. Choose the policy based on **event semantics**, not timestamps alone.

### 2.3. Obsolete: an event may be newer yet no longer valid

An `OrderConfirmed` version 3 event generated after `OrderCancelled` version 2 can still be invalid because the order is already in a terminal state. This is a **business invariant** check, distinct from version comparison.

A promotion engine might send an `ApplyDiscount` event with `expiresAt`. When the consumer receives it past the deadline, the event has expired even if it was never processed before. RabbitMQ **message TTL** and **business validity expiration** are not the same: TTL controls how long a message stays in a queue; `expiresAt` controls whether the consumer is still permitted to apply the action.

## 3. Designing the Event Contract

Example JSON for an order projection:

```json
{
  "eventId": "evt-101",
  "orderId": "ORDER-1001",
  "version": 1,
  "type": "ORDER_CONFIRMED",
  "occurredAt": "2026-11-26T01:00:00Z",
  "expiresAt": null
}
```

Field meanings:

| Field | Purpose | Notes |
| --- | --- | --- |
| `eventId` | Immutable identifier of **one logical event**. | Producer retries must keep the same event ID; never generate a new ID on resend. |
| `orderId` | Aggregate/business key grouping events for the same order. | Used to lock/update projection; do not use one global counter across all orders. |
| `version` | Monotonically increasing sequence **per aggregate**. | Must be assigned at the source under consistent rules; without reliable versions, use another strategy. |
| `type` | Business action, e.g., `ORDER_CONFIRMED`/`ORDER_CANCELLED`. | Consumer must define a clear policy for unsupported types. |
| `occurredAt` | Timestamp when event occurred at source. | Used for observability/investigation, not as sole ordering key when clocks can skew. |
| `expiresAt` | Business deadline for applying the event. | Optional; define timezone, boundary behavior, and clock skew tolerances. |

For production payloads, add `schemaVersion`, `producer`, `correlationId`/`causationId`, and tenant ID in multi-tenant systems. These fields aid migrations, tracing, and avoiding event ID collisions across independent sources.

**Prerequisite:** the examples below assume the producer emits `version = 1, 2, 3, ...` sequentially per order; events are never "renumbered"; and newer events can be identified by a trustworthy version. If the source does not guarantee this, do not rely on the version comparisons below as business truth.

## 4. Decision Table Before Touching Data

Suppose the DB stores `last_version` as the latest version the consumer has decided on for each order.

| Check | Decision | Ack / retry? |
| --- | --- | --- |
| `eventId` already exists in **this consumer's** processed markers table. | `DUPLICATE`; skip side effect. | Ack. |
| `event.version <= last_version`, `eventId` not yet recorded. | `STALE`; old event or replay with a different ID. | Record and ack. |
| `event.version > last_version + 1` on a **contiguous delta** stream. | `GAP`; one or more preceding events missing. | Do not ack as success; park or retry with delay and limit. |
| `event.version == last_version + 1` but past `expiresAt`. | `EXPIRED`; do not apply business logic. | Record, optionally update `last_version` per domain, ack. |
| `event.version == last_version + 1` but violates state invariant. | `OBSOLETE`; do not apply action. | Record, optionally update `last_version` per domain, ack. |
| `event.version == last_version + 1`, still valid, valid state transition. | `APPLIED`. | Commit DB then ack. |
| Unparseable/corrupt payload or unsupported type. | `INVALID`. | Reject without requeue → DLQ for investigation. |
| Transient DB/network error. | `RETRYABLE_ERROR`. | Roll back, retry with backoff/cap; DLQ when budget exhausted. |

**Check order matters:** verify `eventId` and version before executing business actions. Never conflate "old event" with "bad event": stale events should usually be **acked** because retrying cannot make them new again.

In this example, even when skipping a newer-version event because it is expired or obsolete, we still update `last_version`: it tracks the **last decided version**, not merely "last applied version." That way subsequent versions do not get stuck on a gap for an event the consumer already validly evaluated. This policy only holds when source versions are contiguous and trustworthy and projection rules permit skipping the event's effect; if every delta is strictly required to compute state, resolve the missing data first.

## 5. Implementation Architecture with Spring AMQP

```mermaid
flowchart LR
    P["Order service<br/>RabbitTemplate + confirms"] --> E["RabbitMQ exchange / queue"]
    E --> L["@RabbitListener"]
    L --> D{"DB transaction<br/>eventId + version"}
    D -->|"APPLIED"| A["Update state + marker"]
    D -->|"DUPLICATE / STALE /<br/>OBSOLETE / EXPIRED"| S["Record decision / no-op"]
    D -->|"GAP / transient error"| R["Delayed retry / parking"]
    D -->|"Malformed payload"| X["DLX → DLQ"]
    A --> K["Commit DB → Ack"]
    S --> K
```

Principles:

1. **Unique constraint in the DB** guards against duplicates under concurrent load; in-memory or standalone cache checks are not enough.
2. **Row locks or optimistic locking** prevent multiple instances from applying versions to the same `orderId` concurrently.
3. **DB transaction** wraps both the `processed_events` marker and the projection update, preventing "marked processed without updating data."
4. Use Spring AMQP's `AcknowledgeMode.AUTO` so the container acks after the listener returns normally; exceptions trigger reject/nack per configuration. `AUTO` here is **not** RabbitMQ auto-ack (`AcknowledgeMode.NONE`).
5. The gap between **DB commit** and **broker receiving ack** still exists: redelivery can happen, so every code path must be idempotent.

### 5.1. Sample topology

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ProjectionTopology {
    @Bean
    Declarables projectionDeclarations() {
        Queue work = QueueBuilder.durable("orders.projection.q")
                .deadLetterExchange("orders.dlx")
                .deadLetterRoutingKey("orders.projection.failed")
                .build();
        DirectExchange dlx = new DirectExchange("orders.dlx", true, false);
        Queue dead = QueueBuilder.durable("orders.projection.dlq").build();

        return new Declarables(
                work, dlx, dead,
                BindingBuilder.bind(dead).to(dlx)
                        .with("orders.projection.failed")
        );
    }
}
```

For easy hands-on testing, the producer can send to the **default exchange** `""` with routing key `orders.projection.q`. In production, use domain exchanges and explicit bindings. An existing queue with differing x-arguments will reject redeclaration; when DLX settings need dynamic updates, consider RabbitMQ policies.

The examples below use this configuration:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        prefetch: 10
        concurrency: 2
```

`default-requeue-rejected: false` lets the **demo** send unhandled errors to the DLQ instead of creating a hot requeue loop. Because this also affects transient errors and **GAPs**, production needs a dedicated retry policy or delayed retry queues. This setting alone does not turn the DLQ into an absolute delivery guarantee; the target exchange and binding must exist and be monitored.

## 6. Storing Versions and Processing Markers in PostgreSQL

```sql
CREATE TABLE order_projection (
    order_id      VARCHAR(64) PRIMARY KEY,
    state         VARCHAR(32) NOT NULL,
    last_version  BIGINT NOT NULL DEFAULT 0 CHECK (last_version >= 0),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE consumed_events (
    consumer_name VARCHAR(64) NOT NULL,
    event_id      VARCHAR(128) NOT NULL,
    order_id      VARCHAR(64) NOT NULL,
    outcome       VARCHAR(32) NOT NULL,
    decided_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

-- Initial projection seeded via a reliable bootstrap process.
INSERT INTO order_projection (order_id, state, last_version)
VALUES ('ORDER-1001', 'NEW', 0),
       ('ORDER-2001', 'NEW', 0);
```

The composite primary key `(consumer_name, event_id)` is intentional: **two different consumer groups** may need to process the same event independently. If you have multiple tenants or producer namespaces, include them in the key/identifier accordingly. Never delete markers immediately after business completion if events can still be replayed; marker retention must match the actual replay window.

The example assumes order projections were bootstrapped. The initial event creating a new aggregate needs an `INSERT ... ON CONFLICT` flow or an `ORDER_CREATED` handler initializing the projection; **never treat a missing projection row as a successfully processed event**.

## 7. Application Code: Checking Duplicates and Ordering in One DB Transaction

The Java examples below target Spring Boot with `spring-boot-starter-amqp`, `spring-boot-starter-jdbc`, Jackson, and PostgreSQL JDBC. The schema in section 6 is a prerequisite to run them. Configure `spring.datasource.*` and `spring.rabbitmq.*` for your environment.

### 7.1. Contract and processing outcomes

```java
package example.orders;

import java.time.Instant;

public record OrderEvent(
        String eventId,
        String orderId,
        long version,
        String type,
        Instant occurredAt,
        Instant expiresAt
) {}
```

```java
package example.orders;

public enum Outcome {
    APPLIED, DUPLICATE, STALE, EXPIRED, OBSOLETE
}
```

An event is `EXPIRED` when `expiresAt` is non-null and has reached/passed its deadline at processing time. `occurredAt` is used only for observability and investigation, not to determine version ordering.

### 7.2. Service with idempotency and row locking

```java
package example.orders;

import java.time.Clock;
import java.time.Instant;
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProjectionService {
    private static final String CONSUMER = "orders-projection";

    private final JdbcTemplate jdbc;
    private final Clock clock;

    public OrderProjectionService(JdbcTemplate jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    private record CurrentOrder(String state, long version) {}

    @Transactional
    public Outcome apply(OrderEvent event) {
        // 1. Claim eventId with unique constraint in the same transaction.
        int claimed = jdbc.update("""
            INSERT INTO consumed_events(consumer_name, event_id, order_id, outcome)
            VALUES (?, ?, ?, 'IN_PROGRESS')
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """, CONSUMER, event.eventId(), event.orderId());

        if (claimed == 0) {
            return Outcome.DUPLICATE;
        }

        // 2. Lock aggregate row to serialize different-ID events for the same order.
        List<CurrentOrder> rows = jdbc.query("""
            SELECT state, last_version
              FROM order_projection
             WHERE order_id = ?
             FOR UPDATE
            """, (rs, row) -> new CurrentOrder(
                    rs.getString("state"), rs.getLong("last_version")),
                event.orderId());

        if (rows.isEmpty()) {
            // Roll back marker: requires order creation event or source resync.
            throw new IllegalStateException(
                    "Projection does not exist yet: " + event.orderId());
        }

        CurrentOrder current = rows.get(0);
        Outcome result;
        String nextState = current.state();

        // 3. Stale: version already decided, even with a different event ID.
        if (event.version() <= current.version()) {
            result = Outcome.STALE;
        } else {
            // Contiguous delta stream requiring every sequential version.
            if (event.version() != current.version() + 1) {
                // Exception rolls back marker: do not record as processed.
                throw new IllegalStateException(
                        "Missing version prior to " + event.version()
                        + " for " + event.orderId()
                        + ", current " + current.version());
            }

            // 4. Expired or incompatible with current state.
            if (event.expiresAt() != null
                    && !event.expiresAt().isAfter(Instant.now(clock))) {
                result = Outcome.EXPIRED;
            } else if ("ORDER_CONFIRMED".equals(event.type())) {
                if ("NEW".equals(current.state())) {
                    nextState = "CONFIRMED";
                    result = Outcome.APPLIED;
                } else {
                    result = Outcome.OBSOLETE;
                }
            } else if ("ORDER_CANCELLED".equals(event.type())) {
                if ("NEW".equals(current.state())
                        || "CONFIRMED".equals(current.state())) {
                    nextState = "CANCELLED";
                    result = Outcome.APPLIED;
                } else {
                    result = Outcome.OBSOLETE;
                }
            } else {
                // Do not ack an unknown type as if processed successfully.
                throw new IllegalArgumentException(
                        "Unsupported event type: " + event.type());
            }

            // 5. Version reflects the decided event, even when no-op.
            jdbc.update("""
                UPDATE order_projection
                   SET state = ?, last_version = ?, updated_at = now()
                 WHERE order_id = ?
                """, nextState, event.version(), event.orderId());
        }

        // 6. Commit marker only when the transaction and steps above succeed.
        jdbc.update("""
            UPDATE consumed_events
               SET outcome = ?, decided_at = now()
             WHERE consumer_name = ? AND event_id = ?
            """, result.name(), CONSUMER, event.eventId());

        return result;
    }
}
```

Spring Boot can register a clock bean for deterministic deadline testing:

```java
import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class TimeConfig {
    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

**Why use both a unique key and `SELECT ... FOR UPDATE`?** The unique key prevents two threads from applying **the same `eventId`**. The row lock ensures two events with **different `eventId`s for the same `orderId`** do not concurrently read the same `last_version` and overwrite each other. When instance A holds the transaction and instance B touches the same key, the DB coordinates locks/unique conflicts, allowing B to see committed results or retry on deadlock/timeout.

`IN_PROGRESS` is inserted **inside** the transaction and updated to the outcome before commit. If any step throws a `RuntimeException`, both the marker and projection roll back. Never implement markers as "write `processed=true` first, then update DB in a separate transaction," because if the process dies midway, redeliveries would be wrongly skipped.

**Limitation of this example:** if two messages share the same `eventId` with different payloads, the unique key treats the second as a duplicate. The producer contract must guarantee `eventId` immutability; critical systems should also store a payload hash/producer ID and alert when identical IDs carry inconsistent data.

### 7.3. Listener: ack no-op cases, reject real errors

```java
package example.orders;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderProjectionListener {
    private final ObjectMapper mapper;
    private final OrderProjectionService service;

    public OrderProjectionListener(
            ObjectMapper mapper, OrderProjectionService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(queues = "orders.projection.q")
    public void consume(String json) {
        OrderEvent event;
        try {
            event = mapper.readValue(json, OrderEvent.class);
        } catch (JsonProcessingException ex) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid JSON message", ex);
        }

        if (event.eventId() == null || event.eventId().isBlank()
                || event.orderId() == null || event.orderId().isBlank()
                || event.version() <= 0 || event.type() == null
                || !("ORDER_CONFIRMED".equals(event.type())
                        || "ORDER_CANCELLED".equals(event.type()))) {
            throw new AmqpRejectAndDontRequeueException(
                    "Missing field or unsupported event type");
        }

        // Outcomes APPLIED, DUPLICATE, STALE, EXPIRED, OBSOLETE
        // are all completed business decisions -> return normally.
        Outcome outcome = service.apply(event);
        System.out.printf("event=%s order=%s outcome=%s%n",
                event.eventId(), event.orderId(), outcome);
    }
}
```

With an `AcknowledgeMode.AUTO` listener container, if `service.apply(...)` **returns normally after DB commit**, Spring AMQP acks the message. If the method throws an exception, the container rejects/nacks according to `defaultRequeueRejected` and its error handler; setting `false` routes failed messages to the DLQ if configured.

In this example, a **GAP**, missing projection, or database error throws an exception and goes to the DLQ for controlled inspection/replay. This is a demo choice to prevent hot requeue loops; production should separate **recoverable gaps** from **poison messages**, using a dedicated delayed-retry/parking queue and capped attempts. Never confuse a DLQ with "processed successfully."

## 8. Testing Sequential Scenarios

Use `RabbitTemplate` or the Management UI to publish JSON to the default exchange with routing key `orders.projection.q`:

```java
// Inside a service/test runner with injected RabbitTemplate:
rabbitTemplate.convertAndSend("", "orders.projection.q", json);
```

### 8.1. Apply then receive duplicate

Send event v1:

```json
{"eventId":"evt-101","orderId":"ORDER-1001","version":1,
 "type":"ORDER_CONFIRMED","occurredAt":"2026-11-26T01:00:00Z","expiresAt":null}
```

DB: `ORDER-1001 → CONFIRMED, last_version=1`; marker `evt-101 → APPLIED`. Resend the **exact same JSON**: the unique key causes the service to return `DUPLICATE`, skips updating the order again, and the listener acks.

### 8.2. Order cancelled then old event arrives

Send `evt-102` version 2, type `ORDER_CANCELLED`: `ORDER-1001 → CANCELLED, last_version=2`.

Next send an event with a different ID but version 1:

```json
{"eventId":"evt-101-republished","orderId":"ORDER-1001","version":1,
 "type":"ORDER_CONFIRMED","occurredAt":"2026-11-26T01:00:00Z","expiresAt":null}
```

Result is `STALE`; state stays `CANCELLED`. This is the second line of defense when a producer accidentally emits a logical event with a **new ID** and an older version.

### 8.3. Newer event that is no longer valid

Send version 3 with type `ORDER_CONFIRMED`, `eventId` `evt-103`. Since the order is already `CANCELLED`, the outcome is `OBSOLETE`, state stays `CANCELLED`, yet `last_version=3` so subsequent event versions do not stall.

### 8.4. Expired event

Send version 4, `eventId` `evt-104`, type `ORDER_CONFIRMED`, with `expiresAt` in the past. Outcome is `EXPIRED` and `last_version=4`; the order is not reopened. Use a fixed clock in automated tests instead of depending on wall-clock execution time.

### 8.5. Event arriving before a required prior version

With `ORDER-2001` at `last_version=0`, send **v2 before v1**:

```json
{"eventId":"evt-202","orderId":"ORDER-2001","version":2,
 "type":"ORDER_CANCELLED","occurredAt":"2026-11-26T02:02:00Z","expiresAt":null}
```

The service throws an exception reporting missing version 1; the transaction rolls back so **no `evt-202` marker is saved**. Under the demo configuration, the message goes to `orders.projection.dlq`. Next send `evt-201` version 1 type `ORDER_CONFIRMED`, wait for it to apply; only then perform a **controlled replay** of `evt-202` from the DLQ. Final result: `CANCELLED, last_version=2`.

If the consumer blindly acked `evt-202` before v1 arrived, a business delta could be lost. If the consumer immediately requeued v2 endlessly, the queue and worker would enter a hot loop. A clear delay/parking policy is essential.

## 9. Designing Retries, DLQs, and Handling Late-Arriving Events

| Error type | Appropriate action | What NOT to do |
| --- | --- | --- |
| Duplicate / stale | Commit no-op + ack; record metric. | Nack/requeue when there is nothing new to retry. |
| Obsolete / expired per explicit rule | Record outcome, commit + ack; store audit if needed. | Keep retrying until a side effect occurs. |
| Missing prior version | Move to **parking queue** or bounded delayed retry; resync from source if missing long-term. | Immediate infinite requeue. |
| Transient DB failure | Roll back, exponential backoff, bounded retry; DLQ when budget exhausted. | Ack before DB commit or drop errors silently. |
| Unparseable payload / invalid schema | Reject without requeue, DLQ, and alert. | Retry the unchanged broken payload forever. |
| Unexpected business invariant violation | Distinguish **expected obsolete** from data corruption needing investigation. | Lump all exceptions into "ignore as success." |

DLQs and retry queues serve **two different purposes**. A retry queue holds messages scheduled for another attempt; a DLQ holds messages needing exception handling or investigation. A common pattern is a retry queue with TTL and a DLX routing back to the work queue, while tracking an explicit **retry count** to avoid infinite loops; for tiered delays, design matching queues/policies. Note that RabbitMQ has specific behaviors/rules for quorum queues and delivery limits that vary by broker version; never rely solely on the `redelivered` header or nack count as a retry counter.

For "very late" events, rules also depend on the **retention window**:

- If the source stores events and supports replay: keep `processed_events` at least as long as the maximum replay horizon, or use versions/watermarks for protection.
- If the event involves monetary totals or legal obligations: never arbitrarily drop markers or skip events just because `occurredAt` looks "too old"; follow business rules.
- If an event ID is replayed with a different payload: alert on a producer contract violation rather than treating it as a normal duplicate.
- If version numbers "jump" because a valid source emits snapshots: update the algorithm to inspect snapshots/versions and apply an **explicitly approved policy** instead of the delta stream's `version == last+1` rule.

## 10. End-to-End Guarantees: Ack, Transactions, Publisher Confirms, and Outbox

Two common failure scenarios:

```text
Consumer:
  Receive event -> DB update COMMIT -> disconnect before ACK
  => Broker may redeliver: eventId + version keep processing idempotent.

Producer:
  Send message -> broker accepts but producer loses confirm -> retry publish
  => Broker may hold multiple logical copies: consumer must still be idempotent.
```

`@Transactional` around the service guarantees **marker and projection** commit/roll back in one DB transaction; it **does not provide a distributed transaction** across PostgreSQL and RabbitMQ. Using `channelTransacted`/transaction synchronization can improve coordination, yet still cannot achieve cross-system exactly-once when failures strike between commit steps.

If the consumer must also emit a new event after processing, consider a **Transactional Outbox**: in a single DB transaction, update the projection, write the marker, and insert into `outbox_events`; a separate publisher dispatches outbox events using publisher confirms and retries. The publisher can still send duplicates if confirms are lost, so **downstream consumers need idempotency too**.

Other reliability requirements:

- **Ordering:** if business logic truly requires ordering, partition by `aggregateId` or implement consumer-side ordering/sequencing. Increasing `prefetch`, adding consumers, or switching to quorum queues does not by itself guarantee in-order business processing.
- **Concurrency:** row locks or optimistic updates (`WHERE last_version = ?`) protect against two distinct events mutating state simultaneously; handle deadlocks/lock timeouts with bounded retries.
- **Observability:** log `eventId`, `orderId`, `version`, `outcome`, and `correlationId`; emit metrics counting duplicate/stale/obsolete/expired/gap outcomes, latency from `occurredAt` to processing, DLQ depth, unacked counts, and DB transaction duration. Never use `eventId`/`orderId` as high-cardinality **metric labels**.
- **Replay:** replaying from a DLQ requires operational authorization, rate limits, monitoring, and safeguards against re-running irreversible actions.

## 11. Common Design Mistakes and How to Fix Them

### Wrong: checking duplicates via separate SELECT then INSERT

```java
// Unsafe when two consumers process an event concurrently.
if (!repository.existsByEventId(eventId)) {
    chargePayment();
    repository.save(new ProcessedEvent(eventId));
}
```

Two consumers can both observe `false` before either inserts. Use a **unique constraint** on event ID and wrap the business work in an appropriate transaction. For non-DB side effects like sending emails or calling payment gateways, use an idempotency key at the **target system** or a durable workflow/outbox; an internal unique marker cannot roll back an external payment transaction that already occurred.

### Wrong: determining "latest" solely by timestamp

```java
// Never treat a newer timestamp as always meaning a newer business version.
if (event.occurredAt().isAfter(current.updatedAt())) {
    apply(event);
}
```

Producer clocks can skew, historical events can be re-ingested, and projection `updatedAt` can change during replays/maintenance. Prefer a **monotonic version/sequence** assigned by the business source. When only timestamps exist, define explicit domain conflict-resolution rules.

### Wrong: sending every old event to the DLQ

`STALE` and `DUPLICATE` are usually **expected outcomes** in an at-least-once system. Routing all of them to a DLQ creates alert noise and manual toil. Only send cases to the DLQ that cannot be safely handled or require investigation.

### Wrong: calling `basicAck` manually before DB commit

If the listener acks first and the DB rolls back, the message can vanish even though the update failed. With synchronous `@RabbitListener` and `AcknowledgeMode.AUTO`, let the listener return only after the service transaction completes. If switching to `MANUAL` or returning `Mono`, explicitly redesign ack/nack timing; those modes carry different semantics.

## 12. Hands-On Lab and Self-Check Questions

**Lab:** run with the topology and schema above, send the events from section 8, and verify using:

```sql
SELECT order_id, state, last_version
FROM order_projection ORDER BY order_id;

SELECT consumer_name, event_id, order_id, outcome
FROM consumed_events ORDER BY decided_at, event_id;
```

```bash
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged
```

Expected results for `ORDER-1001` after v1, v2, stale copy, obsolete v3, and expired v4: `state=CANCELLED`, `last_version=4`, no duplicate side effects. For `ORDER-2001`, receiving v2 before v1 must hold v2 for retry; after applying v1 and replaying v2, `state=CANCELLED` and `last_version=2`.

Questions:

1. Why can `deliveryTag` and the `redelivered` flag not replace `eventId`?
2. When `eventId` is new but `version` is lower than the already-decided version, should you ack or retry? Why?
3. When event version 8 arrives while the projection is at version 5, how does handling differ between a **delta event** and a **snapshot event**?
4. Why might an obsolete event still need to update `last_version`?
5. The DB committed, the broker did not receive ack, and the consumer stopped. Which mechanism prevents duplicate side effects upon restart?
6. When a consumer emits a new message after writing to the DB, why do outbox and publisher confirms not eliminate the need for idempotency?

**Suggested answers:** (1) `deliveryTag` is channel-scoped and `redelivered` does not prove business effects; (2) usually commit a no-op + ack since the event is already stale; (3) deltas need gap recovery/waiting, whereas full snapshots can allow skipping gaps per policy; (4) so subsequent versions are not treated as missing an already-decided event; (5) unique `eventId` within the DB transaction plus version/state guards; (6) the publisher can retry after the broker accepted the event if the confirm was lost, so downstream still sees duplicates.

## 13. Summary

A reliable Spring AMQP consumer **does not merely process incoming messages**—it must **decide whether an event should still be applied to current state**. Use `eventId` keys with unique constraints against duplicates; `aggregateVersion` with row locks for late/out-of-order events; and state invariants plus `expiresAt` to skip obsolete/expired events. Valid skip outcomes must still be committed/acked; transient errors or version gaps require controlled retries/parking, while malformed data goes to a DLQ for investigation.

Combining these rules with `RabbitTemplate`, `@RabbitListener`, publisher confirms, DB transactions, retries, DLQs, outboxes, and observability keeps asynchronous pipelines **at-least-once yet idempotent**, rather than relying on the false assumption that "messages always arrive once and in order."

## References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ack, redelivery, requeue, and publisher confirms.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): ordering guarantee limits across different consumer/requeue setups.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering conditions, DLX, and routing.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limits, redelivery, and at-least-once dead-lettering.
- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): `defaultRequeueRejected`, `AmqpRejectAndDontRequeueException`, retries, and error handling.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): acknowledge modes, prefetch, concurrency, and requeue policies.
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): transaction boundaries and rollback in Spring.
