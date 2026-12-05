# Test Data for Duplicate Events

> **Chapter:** Test data  
> **Scope:** `SPRING_MODULITH_VERIFICATION_TESTING` — hone skills for verifying Spring Modulith application boundaries with `ApplicationModules` and inter-module dependency rules; practice `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates to prevent illegal dependencies and regressions.

## 1. The Scenario: One Event Delivered Twice, Not Two Orders Placed

The `orders` module emits an `OrderPlaced` event so `billing` can record a ledger entry for the order. `billing` processes it successfully, but the acknowledgment is lost before the delivery layer records completion. Infrastructure retries delivering **the exact same event**. If `billing` fails to recognize the redelivery, it can create two billing entries for one event.

An illustrative log:

```text
09:00:00 orders: committed OrderPlaced(eventId=E1, orderId=O1)
09:00:01 billing: received event E1, inserted one billing entry
09:00:02 relay: acknowledgement uncertain
09:00:05 billing: received event E1 again
Expected: one committed billing effect, not two
```

The issue is not whether Java reallocated the event object. A message can pass through serialization, network, broker, retry, and deserialization — producing different Java instances that still represent **the exact same logical event**.

**Core takeaway of this lesson:** test data for duplicate events must make clear *what duplicates*, *what does not*, *the consumer's state prior to receipt*, and *which side effects are allowed after two or more deliveries*.

After this lesson, you will:

1. Distinguish **redelivery of the same event**, **payload conflict with the same event ID**, **a different event for the same entity**, **business duplicates**, and **duplicates across two consumer scopes**.
2. Build fixtures with stable `eventId`, `orderId`, `correlationId`, payload, and `occurredAt`; never use two random IDs to simulate redelivery.
3. Write JUnit tests for first delivery, second delivery, repeated redeliveries, duplicates after restart, ID collisions, and a new event.
4. Assert exact counts of **delivery attempts** and **committed business effects**, not merely exceptions or a fake collection.
5. Design receipts/inboxes with unique constraints, transactions, and payload-consistency policies; test concurrency and crash recovery on a real database.
6. Use `@ApplicationModuleTest` with `PublishedEvents` to test producers, distinguishing it from testing consumers, listeners, and DB commits.
7. Keep test data aligned with module ownership and combine `ApplicationModules.verify()` with CI quality gates.

## 2. First Classify the Types of "Duplicate"

The word "duplicate" easily misleads because two events can share fields without representing the same logical occurrence.

| Case | `eventId` | `orderId` | Payload / meaning | Is it redelivery? |
| --- | --- | --- | --- | --- |
| **Redelivery of the same event** | `E1 = E1` | `O1 = O1` | Same semantic payload | **Yes** |
| **ID collision / payload conflict** | `E1 = E1` | May match | Different payload, e.g., quantity 2 → 5 | **Not a valid duplicate**; needs policy |
| **Different event for same order** | `E1 != E2` | `O1 = O1` | `OrderPlaced` vs. `OrderCancelled` | No |
| **Two `OrderPlaced` with different IDs for same order** | `E1 != E2` | `O1 = O1` | Potential business duplicate | **No** under `eventId` key |
| **Two events in same workflow** | `E1 != E2` | May differ | Same `correlationId` | No |
| **Same event for two consumers** | `E1 = E1` | `O1 = O1` | One event, two processing responsibilities | Must not skip the second consumer |
| **Two broker envelopes** | Transport ID may differ | Same as source event | May carry same `E1` | Inspect **domain event ID**, not envelope |

### 2.1. Identity Model

```text
Entity: Order O1

Logical event: OrderPlaced E1
  eventId       E1
  orderId       O1
  correlationId C1
  payload       sku=SKU-001, quantity=2
  occurredAt    2026-01-01T09:00:00Z

Delivery attempt #1:
  domain event E1 / same semantic payload

Delivery attempt #2:
  domain event E1 / same semantic payload

Different logical event, e.g. OrderCancelled:
  eventId E2
  orderId O1
  correlationId possibly C1
```

**Entity ID** identifies the order, **event ID** identifies one specific event occurrence, **correlation ID** ties a workflow together, and **delivery/transport ID** belongs to transport mechanics. Never use `orderId` or `correlationId` as a universal dedup key *across all event types*; doing so can drop other legitimate events for the same order/flow.

### 2.2. Diagram of One Event Delivered Twice

```mermaid
flowchart LR
    O["orders: OrderPlaced E1 / O1"] --> P["Outbox / Publication Registry"]
    P --> D1["Delivery #1: E1"]
    P --> D2["Delivery #2: E1"]
    D1 --> B["billing: consumer"]
    D2 --> B
    B --> R{"Receipt billing,E1?"}
    R -->|"Absent"| X["Write receipt + effect in 1 TX"]
    R -->|"Exists, payload matches"| N["Skip duplicate effect"]
    R -->|"Same ID, payload differs"| C["Conflict / quarantine policy"]
```

This diagram is a conceptual model. In implementations backed by a database unique key, the **claim receipt** step should be an atomic write so two threads never both observe "absent" and both execute the effect.

## 3. Given–When–Then Contract for Duplicate Events

A proper consumer test needs more specificity than "send two identical events":

```text
ID: EVT-DUP-001
Goal:
  Billing applies exactly one ledger entry for one OrderPlaced
  even when the event is redelivered.

Given:
  Event E1 (eventId=E1, orderId=O1, sku=SKU-001,
            quantity=2, correlationId=C1, occurredAt=T1)
  No receipt exists for (consumer=billing, eventId=E1)
  No billing entry exists for E1

When:
  Deliver event E1 the first time
  Deliver the exact same event E1 the second time

Then:
  2 delivery attempts were performed by the test
  1 committed receipt (billing,E1) exists
  1 committed business effect/entry for E1 exists
  E1's semantic payload was unchanged on the second delivery
```

Tests must provide **data and assertions** distinguishing three implementations:

1. **Right:** receives twice, records one effect.
2. **Wrong:** receives twice, records two effects.
3. **Wrong:** receives twice yet records zero effects.

Asserting only "effect count ≤ 1" lets case (3) falsely PASS. Asserting only "second call does not throw" lets all three cases PASS. Assert **exactly one** committed effect when required by business rules.

### 3.1. Minimal Matrix for Different Scenarios

| Scenario | Given test data | When | Expected outcome |
| --- | --- | --- | --- |
| D-01 First delivery | `E1` unprocessed | Receive `E1` | 1 receipt, 1 effect |
| D-02 Duplicate delivery | `E1` unprocessed | Receive `E1` twice | 1 receipt, 1 effect |
| D-03 Many redeliveries | `E1` unprocessed | Receive same `E1` 5 times | Still 1 effect |
| D-04 Duplicate after restart | Receipt `E1` already committed in DB | New consumer instance receives `E1` | No extra write |
| D-05 Conflicting duplicate | Receipt `E1` records payload `P1` | Receive same `E1`, payload `P2 != P1` | Reject/flag per contract |
| D-06 Same order, different event | `E1` already processed | Receive `E2 != E1` related to `O1` | Not dropped due to matching `orderId` |
| D-07 Two consumer scopes | Receipt `billing,E1` exists; `analytics,E1` absent | `analytics` receives `E1` | `analytics` still processes it |
| D-08 First delivery fails | Failure before receipt/effect commits | Retry `E1` | Reprocessable; ultimately 1 effect |
| D-09 Concurrent duplicate | Receipt `E1` absent | Two threads/instances receive `E1` | DB unique/transaction keeps 1 effect |
| D-10 Malformed payload | `E_BAD` missing field/violating rule | Receive bad event | Zero effects; poison handling per policy |
| D-11 Business duplicate | `OrderPlaced(E1,O1)` already succeeded | Receive `OrderPlaced(E2,O1)` | Protected by business uniqueness **beyond** event dedup |

There is no need to cram all 11 cases into a single test. Split each scenario by **one plausible failure cause** so CI reports pinpoint which layer of protection broke.

## 4. Which Data Must Stay Identical and Which May Differ?

For **redelivery of the same logical event**, keep stable:

- `eventId`.
- `orderId` and related domain identifiers.
- `sku`, `quantity`, and immutable business fields of the event.
- `correlationId` and `occurredAt` per the event contract.
- Schema/version or a clearly defined equivalent representation.

What **may differ** between two deliveries:

- Java object identity after deserialization (`firstDelivery != secondDelivery` by reference).
- Broker delivery tag, envelope metadata, or attempt count.
- **Receipt** timestamp at the consumer, retry counter, and logging context.

**Never replace `occurredAt` with the redelivery time.** If business rules need to correct old data, that is normally a **new event** (a correction event) with a new event ID and explicit causation, rather than mutating the old event's payload and calling it a retry.

### 4.1. Two Hypotheses Requiring Separate Tests

> **Event-level dedup:** Same `(consumerName, eventId)` never produces a second business effect.

> **Business-level uniqueness:** One order receives at most one placement entry under `billing`'s contract, even if a buggy producer emits two `OrderPlaced` events with **two different `eventId`s**.

The second hypothesis does not follow automatically from the first. Test D-11 requires a dedicated business unique key/aggregate guard; never claim an event-ID inbox alone prevents every double charge.

## 5. Illustrative Spring Modulith Structure

Suppose the Spring Boot root package is `com.example.shop`:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── OrderPlaced.java
│   ├── OrderEventEmitter.java
│   └── internal/OrderJpaRepository.java
├── billing/
│   ├── BillingEventConsumer.java
│   └── internal/BillingLedgerRepository.java
└── inventory/
    ├── StockQuery.java
    └── internal/StockJpaRepository.java

src/test/java/com/example/shop/
├── ModuleArchitectureTest.java
├── orders/OrderEventProducerModuleTest.java
└── billing/
    ├── DuplicateEventFixtures.java
    ├── BillingDuplicateEventUnitTest.java
    ├── BillingDuplicateEventDbTest.java
    └── BillingDuplicateEventConcurrencyTest.java
```

Under standard application module detection, `orders`, `billing`, and `inventory` are modules from direct subpackages of the root. Testing `billing` uses the **published** event type `orders.OrderPlaced`; never import `orders.internal.OrderJpaRepository` to seed state. Test data for `billing` belongs to `billing`; cross-module integration tests set up via APIs or test infrastructure with clear ownership.

The classes, tables, and business limits in this lesson are **self-contained examples**, not components auto-generated by Spring Modulith. Real projects may use Spring Modulith's Event Publication Registry, an outbox/inbox framework, a broker, or another persistence strategy; test the real production path.

### 5.1. Event Contract of the `orders` Module

`src/main/java/com/example/shop/orders/OrderPlaced.java`:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        UUID correlationId,
        String sku,
        int quantity,
        Instant occurredAt
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(correlationId, "correlationId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid OrderPlaced");
        }
    }
}
```

The event is an immutable record of `UUID`, `String`, `int`, and `Instant` (all suitably immutable fields). The record's `equals(...)` compares components, so two instances with identical payloads are value-equal.

The example validates in its constructor to forbid invalid events in Java code. Malformed payloads from JSON deserialization, schema evolution, legacy inputs, or corrupted data must be tested at the appropriate adapter/consumer boundary: if the constructor rejects them, never "crack" the constructor with reflection just to inject bad objects into a happy-path test.

## 6. Building **Intentional** Duplicate-Event Fixtures

`src/test/java/com/example/shop/billing/DuplicateEventFixtures.java`:

```java
package com.example.shop.billing;

import java.time.Instant;
import java.util.UUID;
import com.example.shop.orders.OrderPlaced;

final class DuplicateEventFixtures {

    static final UUID ORDER_ID = UUID.fromString(
            "11111111-1111-1111-1111-111111111111");
    static final UUID EVENT_ID = UUID.fromString(
            "22222222-2222-2222-2222-222222222222");
    static final UUID SECOND_EVENT_ID = UUID.fromString(
            "44444444-4444-4444-4444-444444444444");
    static final UUID CORRELATION_ID = UUID.fromString(
            "33333333-3333-3333-3333-333333333333");
    static final Instant OCCURRED_AT =
            Instant.parse("2026-01-01T09:00:00Z");

    private DuplicateEventFixtures() {}

    static OrderPlaced firstDelivery() {
        return new OrderPlaced(
            EVENT_ID, ORDER_ID, CORRELATION_ID,
            "SKU-001", 2, OCCURRED_AT);
    }

    static OrderPlaced redelivery() {
        // New instance, still the SAME logical event.
        return firstDelivery();
    }

    static OrderPlaced conflictingPayload() {
        // Same eventId but DIFFERENT business payload.
        return new OrderPlaced(
            EVENT_ID, ORDER_ID, CORRELATION_ID,
            "SKU-001", 5, OCCURRED_AT);
    }

    static OrderPlaced differentEventSameOrder() {
        return new OrderPlaced(
            SECOND_EVENT_ID, ORDER_ID, CORRELATION_ID,
            "SKU-001", 2, OCCURRED_AT.plusSeconds(30));
    }
}
```

`redelivery()` returns a **different object** with identical event ID, order ID, correlation ID, payload, and `occurredAt`. `conflictingPayload()` remains constructor-valid yet carries content differing from the earlier event — ideal for testing identity conflicts. `differentEventSameOrder()` keeps the order ID while minting a new logical event ID.

### 6.1. Proving the Fixture Genuinely Represents a Duplicate

```java
package com.example.shop.billing;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import com.example.shop.orders.OrderPlaced;

class DuplicateEventFixtureTest {

    @Test
    void duplicateHasSameIdentityAndPayloadButNewInstance() {
        OrderPlaced first = DuplicateEventFixtures.firstDelivery();
        OrderPlaced retry = DuplicateEventFixtures.redelivery();

        assertNotSame(first, retry);
        assertEquals(first.eventId(), retry.eventId());
        assertEquals(first, retry);
        assertEquals(first.occurredAt(), retry.occurredAt());
    }

    @Test
    void newLogicalEventHasDifferentEventId() {
        OrderPlaced first = DuplicateEventFixtures.firstDelivery();
        OrderPlaced another = DuplicateEventFixtures.differentEventSameOrder();

        assertEquals(first.orderId(), another.orderId());
        assertNotEquals(first.eventId(), another.eventId());
    }
}
```

This tests only **fixture semantics**, not consumers or effects. Never stop at `assertEquals(first, retry)` and conclude the system handles duplicates safely.

### 6.2. When to Use Fixed IDs vs. Dedicated IDs

| Test tier | Test-data ID | Why |
| --- | --- | --- |
| Isolated unit test | Named UUID constants | Readable and reproducible; zero DB collisions |
| Unit duplicate test | Same `EVENT_ID` within one method | Exercises redelivery logic cleanly |
| Parallel DB integration test | Fresh UUID per **scenario** | Prevents receipt/ledger row collisions |
| DB duplicate test | Allocate `E1` once, reuse across two calls | Must hit the exact unique constraint |
| Business duplicate test | **Distinct** `E1` and `E2`, same `orderId` | Separates event dedup from business uniqueness |
| Consumer scopes | Same `eventId`, distinct `consumerName` | Allows each consumer to process independently |

Never share a single `static final EVENT_ID` across an entire integration suite writing into the same `processed_events` table. Independent tests can accidentally cause false FAILS or false PASSES via pre-existing rows; if deterministic IDs are needed, isolate schemas/transactions or derive per-scenario IDs.

## 7. Two Testing Tiers: Unit Semantics vs. DB Atomicity

In unit tests, you can instantiate a fresh fake receipt/effect store per method to prove input logic and expected assertions. Yet a fake `HashMap` proves nothing about two competing consumers, crash recovery, or transaction rollback.

Breakdown:

| Test type | What it proves | What it does NOT prove |
| --- | --- | --- |
| Fixture unit test | Two deliveries model the same logical event | Consumer processes properly |
| Consumer unit test | When the same event arrives twice, fake records one effect per test logic | Unique constraints, race safety, durability |
| `@ApplicationModuleTest` producer | Service/bean publishes event with right identity/payload | Consumer finished processing; DB committed |
| Consumer DB integration test | Exactly one receipt/effect across transactions | Real broker acks/retries |
| Broker/Modulith listener integration | Real runtime redelivery and callbacks | External non-DB services are exactly-once |
| Structural test `verify()` | Module dependencies/APIs are valid | Runtime idempotency |

**Never equate** "exactly one event published" with "event delivered exactly once over the network". Under at-least-once delivery, one logical event may be delivered multiple times while business effects remain idempotent per contract.

## 8. Consumer Unit Test: A Fresh Fake per Scenario

### 8.1. Port Modeling Once-Only Effects

In `billing`:

```java
package com.example.shop.billing;

import com.example.shop.orders.OrderPlaced;

interface BillingEffects {
    void applyOnce(OrderPlaced event);
}

final class BillingEventHandler {

    private final BillingEffects effects;

    BillingEventHandler(BillingEffects effects) {
        this.effects = effects;
    }

    void handle(OrderPlaced event) {
        effects.applyOnce(event);
    }
}
```

`BillingEffects.applyOnce` is the **port contract**. The code above performs no dedup itself — the persistence implementation is responsible. The test double below simulates that contract for unit tests, **not as a production solution**.

### 8.2. Recording Fake Checking `eventId` and Payload

```java
package com.example.shop.billing;

import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import com.example.shop.orders.OrderPlaced;

class BillingDuplicateEventUnitTest {

    static final class RecordingEffects implements BillingEffects {

        final Map<UUID, OrderPlaced> receipts = new HashMap<>();
        final List<UUID> billedOrderIds = new ArrayList<>();

        @Override
        public void applyOnce(OrderPlaced event) {
            OrderPlaced previous =
                    receipts.putIfAbsent(event.eventId(), event);

            if (previous == null) {
                billedOrderIds.add(event.orderId());
            } else if (!previous.equals(event)) {
                throw new IllegalArgumentException(
                    "Same eventId with conflicting payload");
            }
        }
    }

    @Test
    void firstAndDuplicateDeliveryCauseOneEffect() {
        RecordingEffects effects = new RecordingEffects();
        BillingEventHandler handler = new BillingEventHandler(effects);

        handler.handle(DuplicateEventFixtures.firstDelivery());
        handler.handle(DuplicateEventFixtures.redelivery());

        assertEquals(1, effects.receipts.size());
        assertEquals(List.of(DuplicateEventFixtures.ORDER_ID),
                effects.billedOrderIds);
    }

    @Test
    void conflictingDuplicateIsRejectedWithoutSecondEffect() {
        RecordingEffects effects = new RecordingEffects();
        BillingEventHandler handler = new BillingEventHandler(effects);
        handler.handle(DuplicateEventFixtures.firstDelivery());

        assertThrows(IllegalArgumentException.class,
                () -> handler.handle(
                    DuplicateEventFixtures.conflictingPayload()));

        assertEquals(1, effects.receipts.size());
        assertEquals(1, effects.billedOrderIds.size());
    }

    @Test
    void multipleRedeliveriesStillProduceOneEffect() {
        RecordingEffects effects = new RecordingEffects();
        BillingEventHandler handler = new BillingEventHandler(effects);

        for (int delivery = 0; delivery < 5; delivery++) {
            handler.handle(DuplicateEventFixtures.redelivery());
        }

        assertEquals(1, effects.receipts.size());
        assertEquals(1, effects.billedOrderIds.size());
    }
}
```

**Evidence in unit tests:** `handle(...)` is called two or five times, yet business effects equal 1. A test that only checks the list did not grow after the second call without checking the first call processed could let a **zero-effect bug** PASS.

### 8.3. Unit Fakes Do Not Protect Multi-Threading or Durability

`HashMap` and `ArrayList` above are not thread-safe; receipts and effects do not share a transaction. If a process crashes after inserting `eventId` into the map and before `billedOrderIds.add(...)`, the fake would treat the event as processed even though no effect was recorded. Therefore:

- **Unit tests** verify how we express duplicate scenarios and expectations.
- **Integration tests** must verify the real `BillingEffects`/consumer implementation with a database, unique constraints, rollbacks, and retries.
- Never label an in-memory fake "production exactly-once".

### 8.4. Two Different Event IDs for the Same Order

With `differentEventSameOrder()`, the fake above treats the second event as **new** and records a second effect. That is right for an **event-level key**, yet may violate a "one placement billing entry per order" policy. If the domain allows only one entry per order, enforce a separate **business key** guard — such as unique `order_id` or `(order_id, charge_type)` — and test D-11.

Never modify the fake to dedup every event by `orderId` regardless of event type: doing so would wrongly drop legitimate cancellation/refund events.

## 9. Database Data Design for Duplicate Events

A real consumer may run across multiple processes, restart mid-flight, or receive two deliveries concurrently. Consequently, receipts/inboxes must be durable if the contract requires idempotent effects across crashes.

Illustrative PostgreSQL schema owned by the **`billing` module**:

```sql
CREATE TABLE billing_processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    order_id UUID NOT NULL,
    correlation_id UUID NOT NULL,
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    occurred_at TIMESTAMPTZ NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE billing_entries (
    entry_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    source_event_id UUID NOT NULL UNIQUE,
    quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 10)
);
```

Assume application migrations create these tables in the test database. Never craft a fake schema incompatible with production just to get tests "green". If your project already uses an inbox framework or deduplication mechanism, test its real implementation and migrations.

### 9.1. Why Is the Unique Key `(consumer_name, event_id)`?

An event `E1` may be consumed by both `billing` and `analytics`. The two consumers have distinct responsibilities; a receipt for `billing,E1` must not cause `analytics` to treat `E1` as already handled.

```text
processed events:

consumer_name | event_id | status
--------------+----------+-----------------
billing       | E1       | processed
analytics     | E1       | no receipt yet

analytics receives E1:
  => allowed to process for the first time in analytics scope.
```

If business policy requires only one ledger entry per order, `billing_entries` needs a **separate business constraint** such as `UNIQUE(order_id)` or `UNIQUE(order_id, entry_type)` depending on the domain. Unique `source_event_id` only prevents applying **the same event ID** twice. Never merge business uniqueness and event dedup into a single concept.

### 9.2. Receipts Must Retain Enough Data to Catch Payload Conflicts

The schema above intentionally stores `order_id`, `correlation_id`, `sku`, `quantity`, and `occurredAt` alongside `event_id`. When an event with the same ID arrives again, the consumer can compare the **processed payload** against the incoming payload:

- If identical: valid redelivery; do not record the effect again.
- If different: event ID was improperly reused or payload was mutated; raise a conflict per policy.

In systems using JSON/Avro/Protobuf with schema evolution, store a canonical payload digest, event version, or essential business fields. Explicitly define **canonicalization**, timezone/precision, and schema compatibility; never compare raw JSON hashes with unstable field order and call it a conflict.

### 9.3. Delivery Attempts vs. Row Counts Differ

For D-02, a test must assert:

```text
Number of calls to consumer   = 2
Committed receipt count       = 1
Committed billing entry count = 1
```

A receipt represents **one successfully processed event** per consumer scope, not a log of every delivery attempt. To inspect actual delivery counts, emit metrics/logs or audit attempts separately rather than expecting two receipt rows merely because an event was delivered twice.

## 10. Production Consumer: Claim Receipt and Apply Effect in One Transaction

Here is an illustrative JDBC implementation using PostgreSQL `ON CONFLICT DO NOTHING` to claim events atomically. `BillingEventConsumer` lives in `billing`'s root package and references only the **public event contract** `orders.OrderPlaced`.

`src/main/java/com/example/shop/billing/BillingEventConsumer.java`:

```java
package com.example.shop.billing;

import java.sql.Timestamp;
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import com.example.shop.orders.OrderPlaced;

@Service
public class BillingEventConsumer {

    private static final String CONSUMER = "billing";

    private final JdbcTemplate jdbc;
    private final Clock clock;

    public BillingEventConsumer(JdbcTemplate jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    @Transactional
    public void on(OrderPlaced event) {
        if (event == null) {
            throw new IllegalArgumentException("event is required");
        }

        int claimed = jdbc.update(
            "INSERT INTO billing_processed_events "
                + "(consumer_name, event_id, order_id, correlation_id, "
                + "sku, quantity, occurred_at, processed_at) "
                + "VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
                + "ON CONFLICT (consumer_name, event_id) DO NOTHING",
            CONSUMER,
            event.eventId(),
            event.orderId(),
            event.correlationId(),
            event.sku(),
            event.quantity(),
            Timestamp.from(event.occurredAt()),
            Timestamp.from(clock.instant())
        );

        if (claimed == 0) {
            Receipt old = jdbc.queryForObject(
                "SELECT order_id, correlation_id, sku, quantity, "
                    + "occurred_at FROM billing_processed_events "
                    + "WHERE consumer_name = ? AND event_id = ?",
                (rs, rowNum) -> new Receipt(
                    rs.getObject("order_id", UUID.class),
                    rs.getObject("correlation_id", UUID.class),
                    rs.getString("sku"),
                    rs.getInt("quantity"),
                    rs.getTimestamp("occurred_at").toInstant()
                ),
                CONSUMER, event.eventId()
            );

            if (old == null || !old.samePayload(event)) {
                throw new IllegalStateException(
                    "Conflicting payload for an existing eventId");
            }
            return; // Valid redelivery: do not create a second effect.
        }

        // Receipt claim and effect share the SAME transaction.
        jdbc.update(
            "INSERT INTO billing_entries "
                + "(entry_id, order_id, source_event_id, quantity) "
                + "VALUES (?, ?, ?, ?)",
            UUID.randomUUID(), event.orderId(),
            event.eventId(), event.quantity()
        );
    }

    private record Receipt(
            UUID orderId, UUID correlationId, String sku,
            int quantity, Instant occurredAt) {

        boolean samePayload(OrderPlaced event) {
            return orderId.equals(event.orderId())
                && correlationId.equals(event.correlationId())
                && sku.equals(event.sku())
                && quantity == event.quantity()
                && occurredAt.equals(event.occurredAt());
        }
    }
}
```

### 10.1. Flow Across Two Deliveries

```text
First delivery E1:
  INSERT receipt (billing,E1) -> affectedRows = 1
  INSERT billing entry for E1
  COMMIT

Second delivery E1, same semantic payload:
  INSERT receipt (billing,E1) -> affectedRows = 0
  SELECT old payload -> matches
  return without adding billing entry

Second delivery E1, changed payload:
  INSERT receipt -> affectedRows = 0
  SELECT old payload -> conflicts
  throw exception / hand off to error policy
```

**Transaction requirements:** the method must be called via a Spring-managed proxy, both tables must share the same database/transaction manager, and unchecked exceptions roll back per Spring's defaults. `ON CONFLICT` plus the unique key prevent two concurrent workers from both **committing two receipts for the same key**. Contention handling, isolation levels, and retries on deadlock/serialization failures still require integration tests on a real database.

### 10.2. Four Explicit Limitations

1. **Not exactly-once delivery.** Brokers can still deliver repeatedly; this design achieves idempotent effects within the database under test.
2. **Does not replace business uniqueness.** Two `OrderPlaced` events with different `eventId`s and the same `orderId` still write two entries unless a business constraint exists.
3. **Does not handle external side effects.** If the DB insert becomes an HTTP call to a payment gateway, a DB transaction does not make HTTP atomic. Use external idempotency keys, outbox/sagas, or equivalent designs.
4. **Does not wire the broker.** `on` is a consumer service method; `@ApplicationModuleListener`, `@TransactionalEventListener`, or message-broker adapters are separate integration choices. The tests below invoke the real consumer service to verify receipts and effects.

Additionally, comparing `Instant` values must align with DB column/driver precision. Fixtures here use whole seconds to avoid nanosecond/microsecond mismatches; in real projects, establish exact time precision and payload normalization standards.

## 11. Integration Test: Deliver Twice, DB Records One Effect

To prove the real production mechanism, invoke the Spring bean and query the database after each transaction completes. Example using PostgreSQL via `DataSource`/JDBC and migrations, with **no `@Transactional` on the test method**.

`src/test/java/com/example/shop/billing/BillingDuplicateEventDbTest.java`:

```java
package com.example.shop.billing;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.jdbc.core.JdbcTemplate;
import com.example.shop.orders.OrderPlaced;

@SpringBootTest
@Import(BillingDuplicateEventDbTest.TestTime.class)
class BillingDuplicateEventDbTest {

    @TestConfiguration(proxyBeanMethods = false)
    static class TestTime {
        @Bean
        @Primary
        Clock fixedClock() {
            return Clock.fixed(
                Instant.parse("2026-01-01T10:00:00Z"),
                ZoneOffset.UTC);
        }
    }

    @Autowired BillingEventConsumer consumer;
    @Autowired JdbcTemplate jdbc;

    private OrderPlaced event(UUID eventId, UUID orderId) {
        return new OrderPlaced(
            eventId, orderId, UUID.randomUUID(),
            "SKU-001", 2,
            Instant.parse("2026-01-01T09:00:00Z"));
    }

    private int receipts(UUID eventId) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM billing_processed_events "
                + "WHERE consumer_name = ? AND event_id = ?",
            Integer.class, "billing", eventId);
    }

    private int entries(UUID eventId) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM billing_entries "
                + "WHERE source_event_id = ?",
            Integer.class, eventId);
    }

    private void cleanup(UUID eventId) {
        jdbc.update(
            "DELETE FROM billing_entries WHERE source_event_id = ?",
            eventId);
        jdbc.update(
            "DELETE FROM billing_processed_events "
                + "WHERE consumer_name = ? AND event_id = ?",
            "billing", eventId);
    }

    @Test
    void twoDeliveriesCreateExactlyOneCommittedEffect() {
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        OrderPlaced original = event(eventId, orderId);
        OrderPlaced duplicate = new OrderPlaced(
            original.eventId(),
            original.orderId(),
            original.correlationId(),
            original.sku(),
            original.quantity(),
            original.occurredAt());

        try {
            assertEquals(0, receipts(eventId));
            assertEquals(0, entries(eventId));
            assertNotSame(original, duplicate);

            consumer.on(original);
            assertEquals(1, receipts(eventId));
            assertEquals(1, entries(eventId));

            consumer.on(duplicate);
            assertEquals(1, receipts(eventId));
            assertEquals(1, entries(eventId));
        } finally {
            cleanup(eventId);
        }
    }
}
```

**Why not call `event(eventId, orderId)` twice?** The `event(...)` helper generates a fresh `correlationId` on each call. Calling it twice would produce differing payloads and cause a conforming consumer to report a conflict! Instead, the test builds `original` **once**, then copies every field intact into `duplicate`. That is a crucial fixture-design detail.

Alternatively, change the helper to `event(eventId, orderId, correlationId)` and pass the same correlation ID in both calls. Either approach works as long as identity and payload remain consistent.

### 11.1. Notes on the Spring Context

`@SpringBootTest` boots the real application context. If other beans in the system require `StockQuery`, external collaborators outside test scope must be supplied via suitable test configuration/infrastructure; never assume the snippet runs unmodified in every project. If you only need the `billing` module and its database, consider `@ApplicationModuleTest` with an appropriate bootstrap mode and test beans, provided it loads the transactions and persistence under test.

### 11.2. Notes on Cleanup

`eventId` is allocated **per test**, reducing collisions on shared DBs. Cleanup deletes rows matching that ID, ordered effect before receipt. When a failure aborts a connection/transaction, cleanup may need a fresh transaction; `finally` does not replace proper database test isolation. Never truncate whole tables while other tests run concurrently.

## 12. Conflict Testing: Same `eventId` with Altered Payload

D-05 requires **one committed receipt for P1**, followed by the same `eventId` with a different `quantity` or `sku`. Do not pass a malformed payload that the constructor rejects upfront; the goal is **the consumer catching a mismatch against previously processed data**, not constructor validation.

An additional method for `BillingDuplicateEventDbTest`:

```java
@Test
void sameEventIdWithDifferentQuantityIsNotSilentDuplicate() {
    UUID eventId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();
    OrderPlaced first = event(eventId, orderId);
    OrderPlaced conflicting = new OrderPlaced(
        first.eventId(), first.orderId(), first.correlationId(),
        first.sku(), 5, first.occurredAt());

    try {
        consumer.on(first);
        assertThrows(IllegalStateException.class,
            () -> consumer.on(conflicting));

        assertEquals(1, receipts(eventId));
        assertEquals(1, entries(eventId));

        Integer quantity = jdbc.queryForObject(
            "SELECT quantity FROM billing_entries "
                + "WHERE source_event_id = ?",
            Integer.class, eventId);
        assertEquals(2, quantity);
    } finally {
        cleanup(eventId);
    }
}
```

In this example, the consumer rejects payload conflicts with `IllegalStateException`. Production systems must define whether to log/quarantine/dead-letter, perform controlled retries, or open an incident; never let a conflicting payload spin in an infinite retry loop with no terminal policy.

### 12.1. Schema Evolution Can Alter Payload Representation

Not every byte-level difference is a semantic conflict. A newer event version might add an optional field without changing meaning. If a consumer stores payload hashes:

- Canonicalize fields/formats according to the version contract.
- Identify which fields define logical event identity versus transport-envelope metadata.
- Never alter `occurredAt` on redelivery.
- Write tests for both **same semantic payload, different envelope** and **true semantic conflict**.

In this lesson, `OrderPlaced` uses an immutable Java record and direct field comparisons to avoid ambiguity.

## 13. Testing Receipt Scope: Same `eventId`, Two Consumers

D-07 tests that `analytics` is not blocked by `billing`'s receipt. With primary key `(consumer_name, event_id)`, the two consumer scopes form distinct keys:

```text
Given:
  receipt billing,E1   = committed
  receipt analytics,E1 = absent

When:
  analytics consumer receives E1

Then:
  analytics effect is applied once
  analytics,E1 receipt is committed
  billing effect is not duplicated
```

A real integration test should run **two consumer implementations** on the same event, each with its own consumer namespace. Never "prove" this simply by changing a hardcoded consumer name inside assertions without invoking the second consumer.

Conversely, two instances of the **same `billing` service** must never use different consumer names for the same responsibility; if instances use `billing-instance-1`/`billing-instance-2`, the same event gets claimed twice and business effects duplicate. The consumer name in the key must represent the **logical consumer responsibility**, not an instance ID.

## 14. Business Duplicates: Same Order, Two Distinct `eventId`s

D-11 assumes the application enforces **at most one placement billing entry per order**. A producer bug might emit:

```text
OrderPlaced(eventId=E1, orderId=O1, quantity=2)
OrderPlaced(eventId=E2, orderId=O1, quantity=2)
                     ^ E2 differs from E1
```

Event-level dedup views these as **two logical events** and records two receipts/effects. To guard the business invariant, `billing` needs its own rule (for example, unique `order_id` when an order has only one placement billing entry).

Example schema if matching the contract:

```sql
ALTER TABLE billing_entries
ADD CONSTRAINT uq_billing_one_placement_per_order UNIQUE (order_id);
```

**Do not add this constraint blindly.** If `billing_entries` records multiple entry types per order (deposit, supplemental charge, refund), a blanket unique `order_id` breaks valid business flows; you may need `entry_type` and `(order_id, entry_type)` or an aggregate-level policy instead.

### 14.1. Two Distinct Datasets for Two Distinct Bugs

| Test | Input | Risk to catch | Protection |
| --- | --- | --- | --- |
| Redelivery | `E1` twice | Broker/relay redelivery | Unique receipt by `eventId` |
| Business duplicate | `E1` and `E2` with same `O1` | Producer emits two occurrences or processes command twice | Business constraint/idempotency by order/request |

Never change `eventId` in a duplicate-delivery test "to have more varied data": that changes the question under test. Nor should you block every `E2` for the same order if it is a different event type with valid effects.

### 14.2. DB Test Results Must Reflect Policy

If a unique business key rejects `E2`, the consumer transaction must roll back receipt `E2` along with the failed entry. Never leave receipt `E2` marked "processed" if the business effect never succeeded. Then handle/flag the business-duplicate error per policy; endlessly retrying `E2` against a permanent unique conflict will never resolve the root cause.

## 15. Mid-Consumer Fault: Receipts Must Never Commit Alone

D-08 checks a different failure path from successful deduplication:

```text
Given:
  billing_processed_events[billing,E8] = absent
  billing_entries[source_event_id=E8] = absent
  A failure is triggered AFTER claiming the receipt
  and BEFORE committing the business effect

When:
  consumer.on(E8) -> exception

Then (after rollback):
  billing_processed_events[billing,E8] = absent
  billing_entries[source_event_id=E8] = absent

Once the transient condition clears:
  redeliver the EXACT SAME E8 with original payload

Then:
  1 receipt and 1 effect exist
```

In the illustrative schema, `billing_entries.quantity` enforces **1 to 10**, while `OrderPlaced`'s constructor only requires positive quantity. An event with `quantity = 11` can exercise a **DB constraint failure after claiming the receipt**:

```java
// Additional test method inside BillingDuplicateEventDbTest.
// Add import org.springframework.dao.DataIntegrityViolationException.

@Test
void failedEffectWriteAlsoRollsBackReceipt() {
    UUID eventId = UUID.randomUUID();
    OrderPlaced event = new OrderPlaced(
        eventId, UUID.randomUUID(), UUID.randomUUID(),
        "SKU-001", 11,
        Instant.parse("2026-01-01T09:00:00Z"));

    try {
        assertThrows(DataIntegrityViolationException.class,
            () -> consumer.on(event));

        assertEquals(0, receipts(eventId));
        assertEquals(0, entries(eventId));
    } finally {
        cleanup(eventId);
    }
}
```

With `quantity = 11`, inserting into `billing_processed_events` succeeds because the receipt table only checks `quantity > 0`. Inserting into `billing_entries` then violates `CHECK(quantity BETWEEN 1 AND 10)`, rolling back **both writes including the receipt**. In real projects, verify the failure stems from the intended constraint rather than an unrelated error.

**Limitation:** this is a *permanent validation/integrity fault*, **not something to retry forever with payload 11**. To test "first attempt fails, retry succeeds", inject a **transient fault** in a billing-write port or controlled transient DB condition. Once the fault clears, redeliver **the exact same `E8` with unchanged payload** and assert one receipt/effect. Never mutate `quantity = 11` to 2 under the same `eventId` to "make retry pass": that is a payload conflict, not valid redelivery.

### 15.1. Receipt Failures vs. Effect Failures Differ

| Failure point | Receipt write started? | What must roll back? |
| --- | --- | --- |
| Invalid payload rejected before SQL | No | No effect, no receipt |
| Receipt claim hits DB error | Attempted | No effect, no partial receipt |
| Claim succeeds, billing entry fails | Inserted in transaction | **Roll back both receipt and effect** |
| Business effect commits, ack lost | Receipt/effect committed | Redelivery reads receipt; **no second write** |

A test asserting only the exception can miss an early-committed receipt bug. Query the database after the transaction ends, from a valid transaction/connection.

## 16. Concurrent Duplicates: Two Consumers Racing to Claim One Event

Two sequential calls are not enough to prove duplicate safety when multiple worker instances run:

```text
Thread A: receives E9, attempts receipt claim
Thread B: receives E9, attempts receipt claim

Expected with DB unique + atomic transaction:
  exactly one committed receipt (billing,E9)
  exactly one billing entry for E9
```

### 16.1. Concurrency Test Pattern

The snippet below is an **additional test method inside `BillingDuplicateEventDbTest`**. Add `java.util.concurrent` and `java.util.concurrent.Callable` imports via your IDE:

```java
@Test
void concurrentRedeliveryCreatesOneCommittedEffect() throws Exception {
    UUID eventId = UUID.randomUUID();
    OrderPlaced event = event(eventId, UUID.randomUUID());

    var executor = java.util.concurrent.Executors
            .newFixedThreadPool(2);
    var start = new java.util.concurrent.CountDownLatch(1);

    try {
        java.util.concurrent.Callable<Void> delivery = () -> {
            if (!start.await(5, java.util.concurrent.TimeUnit.SECONDS)) {
                throw new IllegalStateException("Start gate timed out");
            }
            consumer.on(event);
            return null;
        };

        var first = executor.submit(delivery);
        var second = executor.submit(delivery);
        start.countDown();

        first.get(10, java.util.concurrent.TimeUnit.SECONDS);
        second.get(10, java.util.concurrent.TimeUnit.SECONDS);

        assertEquals(1, receipts(eventId));
        assertEquals(1, entries(eventId));
    } finally {
        executor.shutdownNow();
        cleanup(eventId);
    }
}
```

This is a **deliberate integration test**, not a unit test with a `HashSet`. For stability:

- Ensure at least two database connections are available when two threads execute concurrently.
- Do not wrap the test method in an outer transaction.
- Both tasks invoke the consumer bean via the Spring proxy so each thread runs in its own transaction.
- Unique constraints/transaction isolation are backed by a real DB.
- Use finite timeouts to detect deadlocks or stalled contention.
- Ensure the test database/connection pool and other scenarios do not interfere.

Both tasks launch nearly simultaneously, though `CountDownLatch` does not guarantee both pause **on the exact same SQL statement**. For deeper race testing, inject synchronization hooks at the receipt-claim boundary, measure SQL contention, or use dedicated DB test tooling. Passing this test provides solid evidence for that execution path, not a mathematical proof across every possible schedule.

### 16.2. What If One Worker Fails with Serialization/Deadlock?

Under certain isolation levels and DB engines, competing transactions can hit serialization failures/deadlocks and require bounded retries. When applicable, tests must reflect the **actual retryable-exception policy** rather than swallowing every exception inside `Callable` just to report PASS. Final state must still preserve exactly one committed effect and no spurious receipts.

## 17. Producer in `@ApplicationModuleTest`: Verifying Which Events Are Published

Consumer tests D-02/D-09 focus on **redelivery of the same event**. Producer tests in `orders` must verify that **each valid business action emits an event with contract-compliant identity and payload**. `@ApplicationModuleTest` and `PublishedEvents` observe Spring-published events within module scope.

### 17.1. An Illustrative Emitter in `orders`

`src/main/java/com/example/shop/orders/OrderEventEmitter.java`:

```java
package com.example.shop.orders;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;

@Component
public class OrderEventEmitter {

    private final ApplicationEventPublisher publisher;

    public OrderEventEmitter(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public void emit(OrderPlaced event) {
        publisher.publishEvent(event);
    }
}
```

This emitter is a **simple adapter illustrating Spring event publication**. It does not prevent calling `emit` twice, guarantee DB outbox/transactions, or verify command handling. When testing a real business producer, invoke the **real service/command handler** rather than a pass-through emitter alone.

### 17.2. Observing Events with `PublishedEvents`

`src/test/java/com/example/shop/orders/OrderEventProducerModuleTest.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderEventProducerModuleTest {

    @Autowired
    OrderEventEmitter emitter;

    @Test
    void publishesAnEventWithTheGivenLogicalIdentity(
            PublishedEvents published) {
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        UUID correlationId = UUID.randomUUID();
        Instant occurredAt = Instant.parse("2026-01-01T09:00:00Z");
        OrderPlaced event = new OrderPlaced(
            eventId, orderId, correlationId, "SKU-001", 2, occurredAt);

        emitter.emit(event);

        assertThat(published.ofType(OrderPlaced.class))
                .anySatisfy(observed -> {
                    assertThat(observed.eventId()).isEqualTo(eventId);
                    assertThat(observed.orderId()).isEqualTo(orderId);
                    assertThat(observed.correlationId())
                            .isEqualTo(correlationId);
                    assertThat(observed.quantity()).isEqualTo(2);
                    assertThat(observed.occurredAt()).isEqualTo(occurredAt);
                });
    }
}
```

This test confirms the emitter published an event **matching** the input. `anySatisfy` does not prove **exactly one** event; if the contract demands exactly one publication per business action, add a count check using the `PublishedEvents` API matching your Spring Modulith version. More importantly, replace the direct emitter call with **real production event-producing behavior** to catch duplicate-emitting producer bugs.

### 17.3. Distinguish Publication, Delivery, and Committed Effect

| Layer | Evidence | Do not over-infer |
| --- | --- | --- |
| Service publishes to Spring | `PublishedEvents` sees the event | Does not prove the broker delivered it |
| Outbox/registry commit | Durable publication row | Does not prove consumers processed it |
| Broker redelivery | Same event ID delivered again | Does not prove the consumer is idempotent |
| Consumer commit | Exactly one receipt + business effect | Does not prove the broker delivered only once |

Spring Modulith provides `@ApplicationModuleListener` and event publication support for module event handling. After-commit, async, and retry behavior depend on configuration/version. Listener tests must run under real transaction lifecycles and wait on observable side effects rather than guessing with `Thread.sleep(100)`.

### 17.4. Source Rollback and Duplicate Delivery Are Not the Same

If the source transaction rolls back, uncommitted events are not processed by after-commit listeners. If the source transaction **committed** and the ack was lost, listeners/relays can receive the same event again. The two tests require different data:

- **Rollback test:** zero committed outbox/side effects after failure.
- **Redelivery test:** committed logical event `E1`, redeliver `E1`; effect appears once.

`PublishedEvents` in a module test records events published during processing, without proving they committed or reached consumers. Never use `PublishedEvents` as the sole assertion for R-08 or D-09.

## 18. Test Fixtures for Invalid Events, Ordering, and Schema Evolution

For a duplicate-event test suite to stay clear, separate bad-input errors from redelivery errors:

| Case | Fixture | Appropriate assertion |
| --- | --- | --- |
| Malformed JSON event | Malformed string payload for adapter | Deserialization/validation rejects; zero business effects |
| Missing `eventId` | Null/missing ID payload | Adapter/constructor rejects; zero receipts |
| Quantity ≤ 0 | Event violating domain contract | Validation fails; zero receipts |
| Duplicate `eventId` with new payload | Two separately valid parsed events | Consumer catches ID conflict |
| Two distinct event IDs for same order | `E1 != E2` | Not treated as redelivery; check business invariants |
| Out-of-order versions | Version 4 then 3 for same aggregate | Version/sequence policy, never UUID ordering |
| Same semantic payload, new envelope | Old event ID/payload; different transport metadata | Dedup by event identity, not envelope ID |
| Newer event schema version | Canonicalized optional/version fields | Compatible per contract; no false conflicts |

Event IDs do not encode ordering by default; when ordering matters, use explicit aggregate versions/sequences. An assumption like "E2 has a larger UUID than E1" never proves E2 occurred after E1.

### 18.1. Never Use Shared Mutable Event Fixtures

`OrderPlaced` in this lesson is a record with immutable components, making value copying safe. If an event contains a `List<MutableLineItem>` or `Map<String, Object>`, two deliveries could share mutable references and Test A could mutate Test B's data. Use immutable snapshots/deep copies of semantic payloads; redelivery tests must preserve **identical values**, not necessarily the same Java object reference.

### 18.2. Never Use Real Production Data in Fixtures

Never copy real customer event payloads, tokens, or payment details from production dumps into repository commits. Use synthetic IDs and synthesized or anonymized data containing only the fields needed to distinguish duplicates, conflicts, retries, and business uniqueness.

## 19. Spring Modulith Architectural Gate Is an Independent Safeguard

Within `SPRING_MODULITH_VERIFICATION_TESTING`, duplicate-event testing belongs to **behavioral/integration verification**. It does not replace Spring Modulith structural verification.

`src/test/java/com/example/shop/ModuleArchitectureTest.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void moduleBoundariesRemainValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

In our illustrative structure:

- `billing` references `orders.OrderPlaced` as a **published public event contract** when dependency policy permits.
- `billing` **never** accesses `orders.internal.OrderJpaRepository` to read state or "clean up duplicates".
- `orders` calls only `inventory.StockQuery`, never touching `inventory.internal.StockJpaRepository`.
- `billing_processed_events` and `billing_entries` belong to `billing`; `orders` never writes directly into `billing`'s internal data.

`ApplicationModules.verify()` needs zero seeded events or database rows. It inspects module dependencies/APIs under the `ApplicationModules` model; it cannot prove a consumer dedups properly when a broker delivers `E1` twice.

### 19.1. A Negative Architectural Probe

On a separate test branch, make `billing` production code import a `public` type in `orders.internal`. Under default module settings, Java may still compile while `ApplicationModules.verify()` must report a violation and fail the CI quality gate.

Restore the code to use the public `OrderPlaced` event contract before merging. This is an **architectural negative probe**, distinct from duplicate-event negative tests: test D-02 must **PASS** when the consumer dedups properly, whereas an illegal cross-module import must make the **structural test FAIL**.

## 20. Integrating Duplicate-Event Tests into the CI Quality Gate

A trustworthy CI gate requires two categories of evidence:

1. **Structural:** module boundaries remain intact.
2. **Behavioral/integration:** producers emit contract-compliant events and consumers handle duplicates/redeliveries properly with the required database, transactions, and concurrency.

```mermaid
flowchart TD
    PR["Commit / pull request"] --> COMPILE["Compile production & tests"]
    COMPILE --> ARCH["ApplicationModules.verify()"]
    ARCH -->|"FAIL"| RED["CI FAIL"]
    ARCH --> UNIT["JUnit: fixture identity & consumer unit"]
    UNIT --> MODULE["@ApplicationModuleTest: PublishedEvents"]
    MODULE --> DB["DB: redelivery & payload conflict"]
    DB --> FAULT["Rollback + concurrency tests"]
    FAULT --> GATE["Required checks PASS"]
    UNIT -->|"FAIL"| RED
    MODULE -->|"FAIL"| RED
    DB -->|"FAIL"| RED
    FAULT -->|"FAIL"| RED
```

### 20.1. Maven/Gradle: Running the Right Test Groups

With Maven Wrapper and configured Surefire/JUnit Platform:

```bash
# Run structural test separately to confirm discovery.
./mvnw -B -Dtest=ModuleArchitectureTest test

# Run project's configured verification lifecycle.
./mvnw -B verify
```

With Gradle Wrapper and `useJUnitPlatform()` on the `test` task:

```bash
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'
./gradlew check
```

These are two alternatives by build tool; you do not need to run both. Maven `verify` includes `*IT` tests only when Failsafe/lifecycle is configured; Gradle `check` runs custom `integrationTest` or DB/broker tasks only when wired into its task graph. In multi-project builds, target the right subproject containing the tests.

### 20.2. Reports and Evidence to Inspect

| Test class/group | Evidence |
| --- | --- |
| `ModuleArchitectureTest` | `verify()` ran, detected right modules, not skipped |
| `DuplicateEventFixtureTest` | Same event ID/payload for redelivery; distinct ID for new event |
| `BillingDuplicateEventUnitTest` | Two/five deliveries → one effect in fresh fake |
| `OrderEventProducerModuleTest` | Event published with matching ID/payload |
| `BillingDuplicateEventDbTest` | Receipt + effect commit once across two transactions |
| Conflict/rollback tests | Altered payload caught; receipt rolls back when effect fails |
| Concurrency test | Two workers racing on same event commit exactly one effect |
| Broker/listener integration (if applicable) | Real redelivery/ack and side effects match contract |

On Maven, inspect `target/surefire-reports` and `target/failsafe-reports` if Failsafe is configured. On Gradle, inspect `build/test-results/<task>` and `build/reports/tests/<task>` per task/subproject.

A green build missing `BillingDuplicateEventDbTest` from its reports **does not** prove DB dedup was tested. Avoid `-DskipTests`, Gradle `-x test`, `ignoreFailures`, `continue-on-error: true`, or shell commands swallowing exit codes. Critical jobs must be **required checks** in merge policies.

### 20.3. Never Turn Flakiness into "Allow Failure"

If concurrency/broker tests are flaky:

- Check for colliding fixture IDs, leftover receipts, missing cleanup, exhausted connection pools, slow listeners, or transaction isolation issues.
- Add proper test synchronization and finite timeouts instead of adding fixed sleeps and calling it fixed.
- Log test event IDs, consumer scopes, attempt numbers, and expected vs. actual committed effects.
- If infrastructure requires sequential runs for an exclusive resource, document the constraint and isolate that job.
- Never treat an occasional "passed once" run as proof in place of solid assertions and isolation.

### 20.4. Scheduling Heavy Suites Over Time

In active pipelines, expensive duplicate/redelivery/concurrency suites can be valuable in nightly/integration runs **when infrastructure is costly**. Even then, minimal tests catching critical idempotency regressions must remain in the required pre-merge gate; never offload all duplicate detection onto a non-blocking job.

## 21. Common Mistakes with Duplicate-Event Fixtures

| Mistake | Why it is dangerous | Fix |
| --- | --- | --- |
| Two deliveries call `UUID.randomUUID()` for `eventId` | Never enters duplicate branch | Build event once; redeliver same `eventId` |
| Keeps `eventId` yet mints fresh correlation/timestamp | Conforming consumer flags payload conflict | Copy entire original semantic payload |
| Compares `firstDelivery == secondDelivery` | Deserialized objects have distinct references | Compare event ID and semantic payload |
| Dedups all event types by `orderId` | Drops legitimate sibling events on the same order | Dedup by event ID + consumer scope; enforce business rules separately |
| Uses `correlationId` as unique event key | Drops distinct events in the same workflow | Use correlation for tracing, not dedup by default |
| Test asserts only "does not throw" | Double billing still PASSES | Assert exactly one committed effect |
| Test asserts only "at most one entry" | Consumer doing nothing on first delivery still PASSES | Assert **exactly one** effect after deliveries |
| Receipt written before effect in separate transaction | Crash leaves a phantom receipt | Make receipt + effect atomic |
| Fake `HashSet` treated as production solution | Loses state on restart/multi-instance races | Durable DB unique/inbox + transaction |
| Receipt conflicts silently swallowed | Masks contract-violating payload mutations | Detect/report/quarantine per policy |
| Duplicate test reuses pre-existing receipt from earlier scenario | False PASS from leftover rows | Dedicated receipt namespace/ID per test |
| `Thread.sleep(100)` after publish | Listener may not have committed yet | Wait on observable condition by ID |
| Using `PublishedEvents` alone to claim exactly-once billing | Publication differs from consumer commit | Write DB/consumer integration tests |
| Using H2 to infer PostgreSQL locking parity | Concurrency/SQL semantics differ | Test on a matching DB engine |
| `@Transactional` on test wraps both deliveries | Neither commits as in production | Give each consumer call its own service transaction |
| Cleanup truncates entire receipts table | Breaks parallel tests | Delete by `consumer_name` and `eventId` |
| Blanket `UNIQUE(order_id)` ignoring refunds/partial charges | Blocks legitimate transactions | Use domain-accurate business keys |
| CI green while DB tests were skipped | Zero proof of real dedup | Fix discovery/tasks and required checks |

## 22. Diagnostic Guide When Duplicate Tests FAIL

Suppose a build reports `expected 1 but was 2` in `billing_entries`. Do not "fix" the test by deleting a row after receiving the event.

### 22.1. Six-Step Triage Process

1. **Verify event identity:** do both deliveries share the exact same `eventId`, or were two logical events created?
2. **Compare semantic payloads:** do `orderId`, `correlationId`, `sku`, `quantity`, and `occurredAt` match?
3. **Check initial state:** did receipts/effects for `eventId` already exist from another test? Is the test querying the right consumer scope?
4. **Check transactions:** do receipt and effect share the same transaction? Do calls go through a Spring-managed proxy?
5. **Check concurrency and DB:** does the unique index exist on CI's schema? Are isolation, migrations, and pool size adequate?
6. **Check test runner:** did integration/broker tests actually execute, propagate errors to CI, and respect timeouts/async side effects?

### 22.2. Quick Diagnosis Table

| Symptom | Likely culprit | What to check? |
| --- | --- | --- |
| Same `E1` produces two effects | Lookup-then-insert race; missing unique key; wrong scope | Unique constraints and transactions |
| Consumer drops new event `E2` | Deduped by `orderId`/correlation | Which field the dedup key actually uses |
| Duplicate flagged as conflict | Fixture altered timestamp/correlation or payload | Copy committed data instead of regenerating |
| D-02 PASSES yet restarts double-bill | Receipts live only in RAM | Durability across process restarts |
| Receipt exists, billing entry missing | Receipt committed ahead of effect | Atomicity; rollback test D-08 |
| D-09 FAILS only on CI | Race, pool exhaustion, DB isolation, or stale rows | SQL logs, transactions, ID isolation |
| Two different consumers share receipts | Wrong consumer namespace | Composite key `(consumer_name, event_id)` |
| Producer test sees event yet consumer never runs | Uncommitted TX, async listener, context wiring | Separate publish/after-commit/effect tests |
| Duplicate test hits unique `order_id` error | Actually testing business duplicate, not redelivery | Check `E1`/`E2` and per-layer policy |
| JUnit reports lack DB tests | Misconfigured Failsafe/Gradle task | Test discovery and required jobs |

### 22.3. Signals to Include in Test Reports

In controlled failure messages/logs, include:

- Scenario name (`D-02`, `D-05`, `D-09`), commit, and test runner.
- Synthetic **test IDs** for `eventId`, `orderId`, and logical consumer scope.
- Order of delivery attempts and committed state after each step.
- Expected vs. actual receipt/effect counts, plus violated DB constraint name if any.
- On conflict: which semantic field differed, without dumping sensitive full payloads.

Never log real customer info, tokens, payment details, or secrets into CI artifacts.

## 23. Hands-On Exercise: Proving One Event Never Creates Two Business Effects

**Context:** Spring Boot app `ShopApplication` where `orders` publishes `OrderPlaced` and `billing` owns receipts and ledger entries. Practice with Maven or Gradle per your project.

### Part A — Design the Fixture Matrix

1. Document exact semantics for `eventId`, `orderId`, `correlationId`, and `occurredAt`.
2. Build `firstDelivery()` and `redelivery()` with identical ID/payload yet distinct Java instances.
3. Build `conflictingPayload()` with the same `eventId` and different quantity.
4. Build `differentEventSameOrder()` with a different `eventId` and the same `orderId`.
5. Write `Given–When–Then` and expected effect counts for D-01, D-02, D-05, D-06, and D-11.

### Part B — Unit Duplicate Tests

1. Implement `BillingEventHandler` with the `BillingEffects.applyOnce(...)` port.
2. Instantiate a fresh `RecordingEffects` inside **each** JUnit method.
3. Deliver the same event twice; assert one effect.
4. Deliver the same event five times; assert still one effect.
5. Deliver the same event ID with a different quantity; assert conflict and no additional effect.
6. Document clearly that this is a unit fake and does not prove concurrency or DB durability.

### Part C — Database Integration

1. Create migrations for `billing_processed_events` keyed by `(consumer_name, event_id)` and `billing_entries` per contract.
2. Implement `@Transactional` `BillingEventConsumer`, claiming receipts via unique insert and writing effects in the same transaction.
3. Deliver the same `E1` twice to the Spring-managed bean; assert one receipt and one entry.
4. Test payload conflict after the first receipt commits; assert receipt and entry remain unchanged.
5. Inject a fault **after receipt claim**; assert both receipt and effect roll back.
6. If applicable, add a unique business key and test `E1 != E2` with the same `orderId` per business policy.

### Part D — Concurrency and Two-Consumer Scope

1. Deliver the same `E9` concurrently from two worker threads against the test DB.
2. Verify zero duplicate committed effects and no swallowed unexpected transaction errors.
3. Run with a matching DB engine, isolation level, and connection pool.
4. Create `billing` and `analytics` as two logical consumer scopes; verify each scope keeps its own receipt.
5. Never name consumers after hostnames/instance IDs, preventing multiple instances from double-processing.

### Part E — Spring Modulith and Quality Gate

1. Write an `@ApplicationModuleTest` for `orders`; invoke the real producer and verify event identity/payload with `PublishedEvents`.
2. Write an after-commit listener test if using `@ApplicationModuleListener` or a broker; wait for side effects by `eventId`.
3. Run `ApplicationModules.of(ShopApplication.class).verify()` in JUnit; verify `billing` does not import `orders.internal`.
4. On a test branch, add an illegal cross-boundary dependency to confirm both the architectural test and CI FAIL; revert afterward.
5. Run the full unit/module/event/DB/concurrency suite, inspect test reports, and confirm required checks PASS.

### Acceptance Checklist

- [ ] Every duplicate scenario defines logical event, consumer scope, and expected effect count.
- [ ] Redelivery uses **the exact same `eventId` and semantic payload** without minting new correlation/timestamps.
- [ ] Distinct events for the same entity carry distinct `eventId`s and are not confused with redeliveries.
- [ ] Tests assert **exactly one** effect after two/many deliveries, not merely "no exception".
- [ ] Separate receipts keyed by `(consumer_name, event_id)` with durable unique constraints.
- [ ] Receipts and business effects share one transaction within the same DB.
- [ ] Conflict tests catch same-ID/different-payload mismatches; retries never silently alter committed events.
- [ ] Failure-path tests prove receipts roll back if business effects fail.
- [ ] Concurrency tests use a real DB, two competing workers, and finite timeouts.
- [ ] Business duplicates with `E1 != E2` are guarded by dedicated rules when needed.
- [ ] `@ApplicationModuleTest`/`PublishedEvents` is never equated with committed consumer effects.
- [ ] Test data, IDs, receipts, and cleanup are isolated across scenarios without production PII.
- [ ] `ApplicationModules.verify()` and unit/module/integration suites run in CI, surfacing failures to required checks.

## 24. Self-Check Questions

1. Are two `OrderPlaced` events with the same `orderId` and different `eventId`s necessarily a duplicate delivery?
2. When a broker redelivers a logical event, which fields must remain unchanged and which may be fresh delivery metadata?
3. Why does calling `UUID.randomUUID()` twice make a "duplicate event" test check the wrong scenario?
4. Is `assertEquals(firstDelivery, secondDelivery)` enough by itself to prove consumer idempotency? Why or why not?
5. Why is asserting "at most one effect" weaker than asserting "exactly one effect"?
6. Why is a receipt keyed uniquely on `(consumer_name, event_id)` better than keying solely on `event_id` when multiple logical consumers process the same event?
7. Should two instances of the same consumer use two different `consumer_name`s to claim receipts?
8. When `eventId` matches yet `quantity` changed, why must it not be silently treated as a valid redelivery?
9. If a receipt commits ahead of the business effect and the process crashes, what risk arises on retry?
10. Why does a fake `HashMap`/`HashSet` fail to prove duplicate protection across restarts or multiple instances?
11. When testing concurrency, what evidence do a `CountDownLatch` and two DB transactions provide that sequential tests cannot?
12. How does business uniqueness (one entry per order) differ from event-level deduplication (one effect per `eventId`)?
13. What does `PublishedEvents` prove about a producer, and what requires integration tests to confirm?
14. Why does `ApplicationModules.verify()` PASSING not prove consumers handle redeliveries properly?
15. If CI reports `BUILD SUCCESS` while `BillingDuplicateEventDbTest` is missing from reports, what is missing from the quality gate?

**Key Takeaway:** Test data for **duplicate events** must model **the exact same logical event delivered multiple times**, not merely two objects or two events on the same order. Preserve event ID and semantic payload across redeliveries, distinguish payload conflicts from business duplicates, verify **exactly one committed effect** alongside durable consumer-scoped receipts, and test failure/concurrency paths on a real database. In Spring Modulith, combine `@ApplicationModuleTest`/`PublishedEvents` for producer contracts, event/DB integration tests for idempotent consumers, `ApplicationModules.verify()` for static boundaries, and CI required checks to prevent regressions.
