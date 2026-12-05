# Testing Message Ordering and Duplicates in Spring Modulith

## 1. Why Can Valid-Content Messages Still Cause Business Bugs?

In a Spring Modulith system, the `ordering` module publishes a **reserve inventory** request once an order is confirmed. A **cancel reservation** event may be emitted later. Both are externalized via Kafka and processed by the `inventory` module's consumer.

Suppose two messages for the same order are emitted in order:

1. `RESERVE(orderId, sequence=1)` — reserve stock.
2. `CANCEL(orderId, sequence=2)` — cancel reservation.

If the consumer applies **CANCEL before RESERVE**, the final state can be corrupted. If the `RESERVE` message is processed twice, inventory can be decremented twice. These bugs rarely appear in tests that only check a single valid message.

**Testing message ordering and duplicates** means verifying **which business invariants the processing flow preserves** when records arrive in order, out of order, or redelivered. This is a topic in the **Messaging testing** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` course. Alongside static boundary verification with `ApplicationModules.verify()`, the course uses `@ApplicationModuleTest`, event tests, database/integration tests, and CI quality gates to prevent invalid dependencies and regressions.

After this lesson, you will:

- Accurately state **Kafka's ordering guarantee scope** and its limits across partitions, topics, consumers, and executors.
- Design messages with `eventId`, `orderId`, and `sequence` serving distinct roles.
- Write unit tests for **in-order application**, **duplicate skipping**, and **out-of-order rejection** rules.
- Understand duplicates caused by retries, restarts, offsets/acks, and replays.
- Build producer/consumer integration tests with a broker and database when needed.
- Distinguish **exactly-once delivery in certain Kafka scopes** from **exactly-once business effects**.
- Organize multi-layer checks in CI.

## 2. Three Distinct Concepts: Order, Duplicates, and Idempotency

| Concept | Meaning | Example to Verify |
| --- | --- | --- |
| **Message ordering** | Order of records or order in which effects are applied | `RESERVE(1)` must apply before `CANCEL(2)` for the same order |
| **Duplicate delivery** | The same event/record is observed or processed again by a consumer | `RESERVE(eventId=A)` arrives twice |
| **Idempotency** | Repeatedly processing the same request changes outcomes at most once effectively | Only one reservation is created/inventory decremented for `eventId=A` |

**Record order does not equal business completion order.** Kafka can deliver records in offset order, yet a consumer dispatching records across worker threads can finish effects out of order.

**A duplicate is not merely two messages with identical payloads.** In testing, the **same `eventId`** is normally used to simulate *redelivering the same event*. Two events with different `eventId`s for the same `orderId` may be **two valid business actions**, or a business-level duplicate if the system erroneously emitted two requests.

**Idempotency does not require Kafka to deliver a record only once.** A consumer can receive a record twice yet apply the effective outcome exactly once. That is the more important invariant in inventory, payment, and shipping domains.

## 3. An Ordered Event Flow per Order

Suppose the application has three application modules:

```text
com.acme.shop
├── ShopApplication.java
├── ordering
│   └── OrderApplicationService.java
├── messaging
│   ├── StockCommand.java
│   └── internal
│       └── StockCommandPublisher.java
└── inventory
    └── internal
        ├── StockCommandKafkaListener.java
        └── StockCommandProjector.java
```

In this example, **the `messaging` module owns the `StockCommand` contract and the `StockCommandPublisher` outbound adapter**, while **the `inventory` module owns the consumer and business state**. Adapters and implementation classes stay inside their respective `internal` packages without needing to be exposed as APIs for testing.

```mermaid
sequenceDiagram
    participant O as ordering
    participant P as Producer
    participant K as Kafka partition by orderId
    participant C as inventory consumer
    participant DB as Business state
    O->>P: RESERVE(orderId, seq=1)
    P->>K: Record offset 100
    O->>P: CANCEL(orderId, seq=2)
    P->>K: Record offset 101
    K->>C: Read offset 100
    C->>DB: Apply RESERVE
    K->>C: Read offset 101
    C->>DB: Apply CANCEL
    Note over C,DB: On redelivery, same eventId must not be applied twice
```

The diagram depicts an **idealized scenario with a sequential consumer on one partition**. Do not assume Kafka provides global ordering across all partitions, topics, processes, or async executions.

## 4. How Far Does Kafka's Ordering Guarantee Go?

Kafka stores messages as a log with **monotonically increasing offsets per partition**. A consumer reads that partition's log in offset order. However, tests must understand the **scope** of this guarantee.

| Scope | What You Can Rely On | What Not to Infer |
| --- | --- | --- |
| **Same partition, same topic** | Records have deterministic offset order | Side effects across multiple async workers always finish in offset order |
| **Two different partitions** | Each partition has its own log | Global ordering across partitions |
| **Two different topics** | Each topic/partition has independent offsets | Messages on topic A always process before topic B |
| **Same key with consistent partitioner** | Typically assigned to the same partition when partition count/config is stable | No need to verify keys, or remapping never happens when partition counts change |
| **Multiple consumers in same group** | One partition is typically owned by one member at a time | Every message in the whole topic goes to a single consumer |
| **Retries or async dispatch** | Records have clear offsets to track | Business transaction completion order always matches offset order |

Publisher example:

```java
kafka.send(
        "stock.commands.v1",
        orderId.toString(), // key: routes same-order events to one partition group
        command
);
```

If **a single producer sends records for the same `orderId` in order** and the key maps consistently to the same partition, the broker can store them in matching order per producer/transport configuration. However, with **multiple producers**, producer retries, partitioner changes, or partition count changes, ordering assumptions must be re-evaluated. Projects must pick Kafka settings matching ordering requirements and test under real configuration, not just observe one local success.

**Never rely solely on a Kafka partition key as a business guarantee.** Add an aggregate `sequence` or version whenever order affects critical state.

## 5. Designing Messages with Three Distinct Identifiers

Example public transport contract in the `messaging` module:

```java
// src/main/java/com/acme/shop/messaging/StockCommand.java
package com.acme.shop.messaging;

import java.util.UUID;

public record StockCommand(
        UUID eventId,
        UUID orderId,
        long sequence,
        Action action,
        String sku,
        int quantity
) {
    public enum Action {
        RESERVE,
        CANCEL
    }
}
```

Meaning:

- `eventId`: identifier of **one specific event**. When retrying/replaying the same event, **preserve** `eventId`.
- `orderId`: aggregate/business key. Events for the same order can use it as the Kafka key to favor a shared partition.
- `sequence`: monotonically **increasing number per `orderId`** issued by the state owner. E.g., `1` then `2`.
- `action`: business intent; here `RESERVE` and `CANCEL`.
- `sku`, `quantity`: payload needed to apply the action.

**Do not equate `sequence` with Kafka offset.** Offsets belong to a partition's log; sequences belong to the **domain/aggregate** and must be assigned consistently across competing producers or transactions.

Example sequence:

| Record | `eventId` | `orderId` | `sequence` | Action |
| --- | --- | --- | --- | --- |
| A | `a1` | `O-42` | 1 | `RESERVE` |
| B | `b1` | `O-42` | 2 | `CANCEL` |
| C | `a1` | `O-42` | 1 | `RESERVE` — duplicate of A |
| D | `d1` | `O-99` | 1 | `RESERVE` — different order |

The symbols `a1`, `b1`, `O-42` in the table are **illustrative labels**; when using `UUID` in Java, supply actual UUID values.

If A was applied and then B was applied, receiving C afterward **must not reopen the reservation**, even though C has a sequence lower than the current state. Check duplicates by `eventId` before applying ordering logic.

## 6. Two Ordering Failure Categories: Out-of-Order and Missing Sequence

**Out-of-order:** message `sequence=2` arrives before `sequence=1` has been seen. If the consumer processes `CANCEL` immediately, it can produce invalid state.

**Missing sequence:** the consumer already applied sequence 4 and receives sequence 6, without seeing sequence 5. If it simply bumps last sequence to 6, a critical effect can be skipped.

A simple **strict sequencing** policy:

```text
If eventId was already processed:
    ignore as duplicate
Else:
    expected = lastAppliedSequence(orderId) + 1
    If sequence != expected:
        reject or route to out-of-order handling
    If sequence == expected:
        apply action and record eventId + last sequence
```

That is **a policy choice**, not built-in behavior from Kafka or Spring Modulith.

There are at least three design strategies for out-of-order messages:

1. **Reject/quarantine:** record the ordering mismatch and route the message to an error channel/DLT for investigation and reconciliation.
2. **Durable reorder buffer:** store the waiting message until missing earlier events arrive; requires TTL, storage/memory bounds, and replay logic.
3. **State reconciliation/version check:** read an authoritative state source or accept only the newest state by version when business semantics allow.

**Logic deadlock warning:** if message sequence 2 sits **ahead of** sequence 1 in the **same partition**, and the consumer blocks on record 2 retrying endlessly at the head, record 1 behind it will never be read. Thus, “just keep retrying until sequence 1 shows up” can **never succeed**. Determine where sequence 1 can appear and choose an appropriate quarantine/reorder policy.

## 7. A Small State Machine to Unit Test the Principles

To keep testing clear, we use an **in-memory** class holding state per `orderId`. It is not a multi-instance production solution; transactions/databases are covered later.

```java
// src/main/java/com/acme/shop/inventory/internal/StockCommandProjector.java
package com.acme.shop.inventory.internal;

import com.acme.shop.messaging.StockCommand;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

class StockCommandProjector {

    enum Result { APPLIED, DUPLICATE }
    enum Status { RESERVED, CANCELLED }

    record State(long lastSequence, Status status) {}

    private final Map<UUID, State> states = new HashMap<>();
    private final Set<UUID> processedIds = new HashSet<>();

    synchronized Result apply(StockCommand command) {
        if (processedIds.contains(command.eventId())) {
            return Result.DUPLICATE;
        }

        State current = states.get(command.orderId());
        long expected = current == null ? 1 : current.lastSequence() + 1;

        if (command.sequence() != expected) {
            throw new IllegalStateException(
                    "Expected sequence " + expected
                            + " for order " + command.orderId()
            );
        }

        if (command.action() == StockCommand.Action.CANCEL
                && (current == null
                    || current.status() != Status.RESERVED)) {
            throw new IllegalStateException("No active reservation");
        }

        Status nextStatus = command.action() == StockCommand.Action.RESERVE
                ? Status.RESERVED
                : Status.CANCELLED;

        states.put(command.orderId(),
                new State(command.sequence(), nextStatus));
        processedIds.add(command.eventId());

        return Result.APPLIED;
    }

    synchronized State stateOf(UUID orderId) {
        return states.get(orderId);
    }
}
```

Intentional characteristics:

- `synchronized` preserves update order and state visibility across threads **within one JVM instance** in this example.
- `processedIds` skips the **exact same `eventId`**, even after sequence has advanced.
- `lastSequence` protects event ordering per order.
- An out-of-order event throws an exception so the receiving layer can apply retry/quarantine policies.
- `State` only models simplified outcomes, without checking real stock counts or transactions.

In production, **in-memory maps/sets are non-durable**, not shared across instances, and do not survive crashes. Move invariants into a database or state store with appropriate transaction/concurrency controls.

## 8. Unit Test: In-Order Events Must Produce the Right Final State

JUnit test placed in the same `inventory.internal` package to access the package-private class:

```java
// src/test/java/com/acme/shop/inventory/internal/
// StockCommandProjectorTests.java
package com.acme.shop.inventory.internal;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.acme.shop.messaging.StockCommand;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class StockCommandProjectorTests {

    @Test
    void reserveThenCancelChangesStateInOrder() {
        var projector = new StockCommandProjector();
        UUID orderId = UUID.randomUUID();

        var reserve = new StockCommand(
                UUID.randomUUID(), orderId, 1,
                StockCommand.Action.RESERVE, "SKU-01", 2
        );
        var cancel = new StockCommand(
                UUID.randomUUID(), orderId, 2,
                StockCommand.Action.CANCEL, "SKU-01", 2
        );

        assertEquals(StockCommandProjector.Result.APPLIED,
                projector.apply(reserve));
        assertEquals(StockCommandProjector.Result.APPLIED,
                projector.apply(cancel));

        assertEquals(2L, projector.stateOf(orderId).lastSequence());
        assertEquals(StockCommandProjector.Status.CANCELLED,
                projector.stateOf(orderId).status());
    }
}
```

**What the test guarantees:** the state machine applies both actions in order, the final state is right, and no sequence is lost.

**What it does not guarantee:** that Kafka delivers two records on the same partition in order, that the listener is registered, or that a database commits. This unit test focuses on **business rules once valid messages arrive**.

## 9. Unit Test: Duplicates Must Not Be Applied a Second Time

A separate test simulates **the same `eventId` and payload** being redelivered:

```java
@Test
void duplicateEventDoesNotReapplyReservation() {
    var projector = new StockCommandProjector();
    UUID orderId = UUID.randomUUID();
    UUID eventId = UUID.randomUUID();

    var reserve = new StockCommand(
            eventId, orderId, 1,
            StockCommand.Action.RESERVE, "SKU-01", 2
    );

    assertEquals(StockCommandProjector.Result.APPLIED,
            projector.apply(reserve));

    assertEquals(StockCommandProjector.Result.DUPLICATE,
            projector.apply(reserve));

    assertEquals(1L, projector.stateOf(orderId).lastSequence());
    assertEquals(StockCommandProjector.Status.RESERVED,
            projector.stateOf(orderId).status());
}
```

The test confirms duplicates do not advance the state machine again. In a real system, assert **inventory counts, reservation rows, or payment gateway call counts**, because a correct sequence number **does not by itself prove another side effect was not duplicated**.

### Duplicate Arriving After Newer Events

A case worth testing:

```text
RESERVE(seq=1, eventId=A) -> APPLIED
CANCEL (seq=2, eventId=B) -> APPLIED
RESERVE(seq=1, eventId=A) -> DUPLICATE
Final status             -> CANCELLED
```

If a consumer merely compares `sequence < lastSequence` and ignores it, outcomes look right in some cases, yet **fail to distinguish a genuinely processed event from one never processed**. A policy ignoring old sequences may need audits/alerts when an unknown `eventId` appears. Thus, storing processed `eventId`s and tracking sequence/domain versions are **complementary** safeguards, not full substitutes for one another.

## 10. Unit Test: Out-of-Order Events Must Not Corrupt State

Use `assertThrows` to verify `CANCEL(seq=2)` cannot run before `RESERVE(seq=1)`:

```java
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void cancelBeforeReserveIsRejected() {
    var projector = new StockCommandProjector();
    UUID orderId = UUID.randomUUID();

    var cancel = new StockCommand(
            UUID.randomUUID(), orderId, 2,
            StockCommand.Action.CANCEL, "SKU-01", 2
    );

    assertThrows(IllegalStateException.class,
            () -> projector.apply(cancel));

    assertNull(projector.stateOf(orderId));
}
```

Next case: `RESERVE(seq=1)` was received, then `CANCEL(seq=3)` arrives, skipping sequence 2. The expectation must be **rejecting sequence 3** rather than jumping state from 1 to 3. In real systems, identify the cause and policy clearly: gaps may stem from missing publications, inconsistent producers, wrong keys, messages routed to a DLT, or intentional business skips.

**Never use `Thread.sleep` to “wait for the earlier sequence” in a unit test.** A state machine must return deterministic results based on current input.

## 11. Producer Test: Verify Keys and Desired Emission Order

An outbound adapter can live in `messaging.internal`:

```java
// src/main/java/com/acme/shop/messaging/internal/StockCommandPublisher.java
package com.acme.shop.messaging.internal;

import com.acme.shop.messaging.StockCommand;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

@Component
class StockCommandPublisher {

    static final String TOPIC = "stock.commands.v1";

    private final KafkaTemplate<String, StockCommand> kafka;

    StockCommandPublisher(KafkaTemplate<String, StockCommand> kafka) {
        this.kafka = kafka;
    }

    void publish(StockCommand command) {
        kafka.send(TOPIC, command.orderId().toString(), command);
    }
}
```

A Mockito test confirming **two calls are emitted in order** with the same key:

```java
@Test
void sendsEventsForSameOrderWithSameKeyAndExpectedCallOrder() {
    @SuppressWarnings("unchecked")
    KafkaTemplate<String, StockCommand> kafka =
            mock(KafkaTemplate.class);

    var producer = new StockCommandPublisher(kafka);
    UUID orderId = UUID.randomUUID();
    var first = new StockCommand(UUID.randomUUID(), orderId, 1,
            StockCommand.Action.RESERVE, "SKU-01", 2);
    var second = new StockCommand(UUID.randomUUID(), orderId, 2,
            StockCommand.Action.CANCEL, "SKU-01", 2);

    producer.publish(first);
    producer.publish(second);

    InOrder calls = inOrder(kafka);
    calls.verify(kafka).send(
            "stock.commands.v1", orderId.toString(), first);
    calls.verify(kafka).send(
            "stock.commands.v1", orderId.toString(), second);
}
```

Test imports include `org.mockito.InOrder`, `static org.mockito.Mockito.inOrder`, and `static org.mockito.Mockito.mock`; place the test class in `com.acme.shop.messaging.internal` since the adapter is package-private.

**This only tests Java call order**, not whether Kafka stored records in offset order. `KafkaTemplate.send` returns an asynchronous future, and two invocations do not prove network, retry, partitioning, or consumer-side behavior.

### Events Produced by Multiple Producers

If two service instances can publish commands for the same `orderId`, you need a mechanism to **assign sequences consistently** (source transactions/versions, ordered outboxes, or per-aggregate serialization). A Kafka key **cannot fix** races caused by inconsistent sequence assignment at the source.

## 12. Kafka Consumers and the Difference Between Receiving Records and Applying State

A simple inbound adapter:

```java
// src/main/java/com/acme/shop/inventory/internal/
// StockCommandKafkaListener.java
package com.acme.shop.inventory.internal;

import com.acme.shop.messaging.StockCommand;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class StockCommandKafkaListener {

    private final StockCommandProjector projector;

    StockCommandKafkaListener(StockCommandProjector projector) {
        this.projector = projector;
    }

    @KafkaListener(
        topics = "stock.commands.v1",
        groupId = "shop-inventory"
    )
    void on(StockCommand command) {
        projector.apply(command);
    }
}
```

For the example to wire inside a Spring context, `StockCommandProjector` from section 7 must be registered as a bean, e.g., via `@Component` on the class or a `@Bean` declaration inside `inventory`. This illustration still **uses only in-memory state**, suitable for learning ordering/duplicate behavior but insufficient for multi-instance deployments.

### Be Careful with Parallel Processing Inside Consumers

Kafka can deliver a partition's records to a listener in offset order, yet if `on(...)` submits each command to an executor and returns immediately:

```java
void on(StockCommand command) {
    executor.execute(() -> projector.apply(command));
}
```

then completion of sequence 2 can happen **before** sequence 1. Furthermore, the container may consider the listener returned while the business effect has not committed, depending on ack mode and async handling. Never add async dispatch like this and still assume acks/ordering are safe.

If concurrency is needed, shard by aggregate key, use a per-key sequencer/actor/mailbox, or let the state store reject out-of-order updates with proper recovery. When using `@KafkaListener(concurrency = ...)`, verify partition assignment and sequential processing within each partition under your listener configuration.

## 13. Why Can Duplicates Appear Even If the Producer Never Sent Twice?

A classic scenario:

```mermaid
sequenceDiagram
    participant K as Kafka broker
    participant C as Consumer
    participant DB as Database
    K->>C: Deliver record eventId=A
    C->>DB: Apply reservation, commit succeeds
    Note over C: Process crashes before offset commits
    K->>C: Redeliver eventId=A after restart
    C->>DB: Check if eventId was processed
    DB-->>C: A already exists: skip business effect
    C-->>K: Commit offset/ack per policy
```

A consumer that finished its database write before committing offsets may see the same record again after restarts, rebalances, or retries. This is a common situation in **at-least-once processing**.

Other sources of duplicates:

- Producer timeouts after the broker already accepted the record, and the app retries sending the **same event**.
- Outbox/publication registry recovery re-externalizing an event not yet marked completed.
- Error handler retries when a listener throws after partial side effects.
- Operator replays from a DLT/DLQ or archive topic.
- Deployments/rebalances causing redelivery when offsets remain uncommitted.

**Never generate a fresh `UUID.randomUUID()` on each retry of the same logical event.** If each resend creates a new `eventId`, `eventId`-based deduplication will fail to recognize it as the same event.

## 14. Designing Durable Idempotency with a Database

In production, duplicate checks must hold across multiple JVMs, restarts, and consumer instances. An in-memory `HashSet<UUID>` is not enough.

A simple table model:

```sql
CREATE TABLE processed_message (
    event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL
);

CREATE TABLE stock_reservation (
    order_id UUID PRIMARY KEY,
    last_sequence BIGINT NOT NULL,
    status VARCHAR(32) NOT NULL
);
```

This is **illustrative DDL**; exact syntax and timestamp types depend on the RDBMS. If handling real sequences, stock quantities, and multi-SKUs, schemas and unique constraints must reflect actual aggregates and transactional boundaries.

Applying a message inside **one database transaction**:

```text
BEGIN TRANSACTION

1. Check/mark eventId with UNIQUE(event_id).
2. If eventId already exists:
      do not re-apply business effect;
      complete per duplicate policy.
3. If not yet present:
      fetch orderId state with appropriate lock/version.
      expected = last_sequence + 1.
      if sequence is wrong -> rollback, route to out-of-order handling.
      if sequence matches -> update reservation/stock and last_sequence.
4. Commit both eventId marker and business effect.

COMMIT
```

**Subtle detail:** the `processed_message` marker must never commit **first** while the business effect fails; otherwise, retries see the marker and skip a message that was never successfully applied. Marker and effect must commit in the same unit of work whenever possible.

Under concurrency, two transactions may receive `eventId=A` simultaneously. **Database unique constraints**, locking/versioning, and conflict handling are what protect you; doing only `if (!exists(A)) insert(A)` without a constraint creates a race condition.

### What If the Same `eventId` Arrives with a Different Payload?

A message `eventId=A, quantity=2` followed by `eventId=A, quantity=99` should not automatically be treated as a benign duplicate. You can store a **payload hash/schema version** or key business attributes alongside the event ID to detect **contract-violating ID reuse** and alert.

### Event-Level Duplicates vs. Business-Intent Duplicates

- **Event-level duplicate:** the same `eventId` sent again.
- **Business-level duplicate:** different `eventId`s carrying the same intent (e.g., two attempts confirming one payment). Requires a **business idempotency key** and dedicated invariants, not just `processed_message(event_id)`.

## 15. Database Test: Duplicates Must Not Change Inventory Twice

The goal of database integration tests is verifying **durable effects**, not merely method invocations.

Example test body (`stockService`/`stockQuery` are illustrative domain APIs requiring real implementation and transactions):

```java
UUID orderId = UUID.randomUUID();
UUID eventId = UUID.randomUUID();
var reserve = new StockCommand(
        eventId, orderId, 1,
        StockCommand.Action.RESERVE, "SKU-01", 2
);

int before = stockQuery.availableQuantity("SKU-01");

stockService.apply(reserve);
stockService.apply(reserve); // simulate redelivery of the same event

int after = stockQuery.availableQuantity("SKU-01");

assertThat(after).isEqualTo(before - 2);
assertThat(stockQuery.reservationCount(orderId)).isEqualTo(1);
assertThat(stockQuery.lastSequence(orderId)).isEqualTo(1L);
```

Here **no mock service is used**; the test must run against a database close enough to production to verify unique constraints, locking, transactions, and isolation.

Additional cases to include:

1. Two threads concurrently submit `eventId=A`.
2. Process restarts and receives `eventId=A` again.
3. `CANCEL(seq=2)` after `RESERVE(seq=1)`, followed by a duplicate RESERVE arriving.
4. Error occurs after inserting the marker but before the business effect; rollback must protect consistency.
5. Two different `eventId`s with the same business intent constrained by an invariant if business rules demand it.

**Expected outcome:** inventory records/quantities reflect each valid effect exactly once effectively, regardless of delivery count.

## 16. Broker Integration Test: Verifying Same Key and Increasing Offsets

To test real Kafka, use Testcontainers or an appropriate test broker. A **producer-to-broker** test should have a dedicated observer consumer:

1. Start the Kafka test broker and `stock.commands.v1` topic.
2. Subscribe a **dedicated test consumer group**, waiting for assignment or setting offsets appropriately.
3. Publish two commands for the same `orderId` in order: `sequence=1`, then `sequence=2`.
4. Poll both records and filter by `orderId`/`eventId`.
5. Assert **same topic, same partition, offset of record 1 less than offset of record 2**, and right payload/keys.

Example assertions after the test helper retrieves the two `ConsumerRecord`s:

```java
assertThat(first.topic()).isEqualTo("stock.commands.v1");
assertThat(second.topic()).isEqualTo(first.topic());

assertThat(first.key()).isEqualTo(orderId.toString());
assertThat(second.key()).isEqualTo(orderId.toString());

assertThat(first.partition()).isEqualTo(second.partition());
assertThat(first.offset()).isLessThan(second.offset());

assertThat(first.value().sequence()).isEqualTo(1L);
assertThat(second.value().sequence()).isEqualTo(2L);
```

**This is an illustrative assertion snippet, not a full test class with setup.** `first` and `second` must come from **real records read back from Kafka**, not two Java objects constructed in the test before sending.

For the test to be meaningful, do not just call `kafka.send` twice and verify Mockito calls; inspect actual records from the broker. At the same time, **testing broker record order does not prove business effect order** if the consumer dispatches asynchronously.

### Avoid Overgeneralizing from One Passing Run

A passing Kafka test proves **the tested configuration scenario**. It does not guarantee correctness when partition counts increase, two producers emit for the same aggregate, client configs change, or consumers process concurrently. Ordering-sensitive scenarios need dedicated tests or explicit design constraints.

## 17. Broker-to-Consumer Test: Verifying Final Business State

A consumer integration test can send messages **through a real broker** and wait for state from the `inventory` module:

```java
UUID orderId = UUID.randomUUID();

var reserve = new StockCommand(UUID.randomUUID(), orderId, 1,
        StockCommand.Action.RESERVE, "SKU-01", 2);
var cancel = new StockCommand(UUID.randomUUID(), orderId, 2,
        StockCommand.Action.CANCEL, "SKU-01", 2);

kafka.send("stock.commands.v1",
        orderId.toString(), reserve).get(10, TimeUnit.SECONDS);
kafka.send("stock.commands.v1",
        orderId.toString(), cancel).get(10, TimeUnit.SECONDS);

await()
        .atMost(Duration.ofSeconds(15))
        .untilAsserted(() -> {
            var state = stockQuery.findByOrderId(orderId).orElseThrow();
            assertThat(state.status()).isEqualTo("CANCELLED");
            assertThat(state.lastSequence()).isEqualTo(2L);
        });
```

This is an **integration test body**; it assumes Kafka/Testcontainers, JSON serde, topics, consumers, databases, and `stockQuery` are configured to read committed state. `StockCommand` uses the record from section 5.

This test checks **final effect order** when everything runs over transport. Isolate data with a fresh `orderId`, use deadline-bound conditions instead of `Thread.sleep`, and inspect logs/consumer errors on timeout.

For cancelled state, if you only assert `CANCELLED` without checking `lastSequence` or audit history, a buggy consumer could accidentally end up `CANCELLED` while skipping the reserve step. When business rules require proof that the reserve step actually ran, verify the corresponding event log or transaction history.

## 18. Testing Duplicates Across a Broker: Sending the Same Event Twice

Another test sends **the same message with the same `eventId`** twice through Kafka:

```java
UUID orderId = UUID.randomUUID();
UUID eventId = UUID.randomUUID();

var reserve = new StockCommand(
        eventId, orderId, 1,
        StockCommand.Action.RESERVE, "SKU-01", 2
);

kafka.send("stock.commands.v1",
        orderId.toString(), reserve).get(10, TimeUnit.SECONDS);
kafka.send("stock.commands.v1",
        orderId.toString(), reserve).get(10, TimeUnit.SECONDS);

await()
        .atMost(Duration.ofSeconds(15))
        .untilAsserted(() -> {
            assertThat(stockQuery.reservationCount(orderId))
                    .isEqualTo(1);
            assertThat(stockQuery.lastSequence(orderId))
                    .isEqualTo(1L);
        });
```

**Watch out:** if this assertion runs right after the **first send** finishes, the test can pass before the consumer even sees the second copy. To prove the duplicate was actually processed or skipped, have an **explicit signal showing the consumer read both records**, such as a message-received audit, correlation-tagged metric, test probe, or verifiable offset boundary.

Merely seeing `reservationCount == 1` in one poll **is not enough** to guarantee a second effect will not happen right after the test ends. When checking final state and needing stability verification, wait for a **completion/reconciliation milestone** before asserting, or rely on database invariants/unique constraints as the long-term safeguard.

### Testing Redelivery Is More Than Sending Two Records

Sending two identical records is a useful duplicate check. Yet it **does not fully simulate** a consumer crashing after DB commit before offset commit. To test real redelivery policies, write fault tests that actively control transactions, acknowledgments, and consumer restarts/rebalances, then confirm a single effective business outcome.

## 19. Out-of-Order Across a Broker: Pick the Policy and Test the Right Scenario

In tests, you can intentionally send:

```text
StockCommand(orderId=O, sequence=2, action=CANCEL)
StockCommand(orderId=O, sequence=1, action=RESERVE)
```

**Expected outcomes depend on policy**, with no single universal answer:

| Policy | Expectation When seq=2 Arrives Before seq=1 | What Tests Must Assert |
| --- | --- | --- |
| Strict reject/quarantine | Do not apply seq=2; record error/DLT for later handling | State not corrupted, record has trace |
| Durable reorder buffer | Store seq=2 in buffer; process after seq=1 | Buffer durable, no leaks, final state right |
| Version reconciliation | Look up valid source/target state and update | Business invariants preserved; monotonic versions |
| Controlled stale-event skip | Only when event is genuinely older than state and allowed by reason | Audit/metric detects unknown `eventId` |

If using **head-of-partition retries** for seq=2, seq=1 sitting behind it may never be read. A test timing out in this case **does not prove Kafka is broken**: the error/retry policy itself may be causing a logical deadlock.

**Never weaken the policy to “just apply the latest message”** when business rules require steps to execute in order. For instance, you cannot simply apply CANCEL and then RESERVE in a model that decrements and restores inventory accordingly.

## 20. Ordering with Event-Driven Spring Modulith and `@ApplicationModuleTest`

Not every messaging flow travels over Kafka. Some modules communicate via **Spring application events** inside the same process.

Example:

- `ordering` emits `OrderConfirmed`.
- A listener in `inventory` or a related module receives and processes the event.
- `Scenario.publish(...)` triggers the consumer in an `@ApplicationModuleTest`.
- `Scenario.stimulate(...)` calls real ordering behavior and waits for emitted events.

A module test can verify that the listener receives the right `orderId` and emits outcome events, yet it **does not reproduce** Kafka partitions, offsets, rebalances, or broker redeliveries.

Use `Scenario` to test **application event behavior at module boundaries**, and broker integration tests to test **transport ordering/duplicates**. If messages are externalized via Spring Modulith, test the **externalization path** under its configuration as well; never assume Spring application events and Kafka messages share identical delivery guarantees.

### Do Not Test “Ordering” with a Single-Event Test

A test sending only `RESERVE(1)` and asserting a reservation exists does not cover ordering. You need **at least two ordered events** and an assertion that catches reversed order or missing events.

## 21. Spring Modulith `verify()` Is Still Needed, Answering a Different Question

Here is the static architecture test:

```java
// src/test/java/com/acme/shop/ModuleArchitectureTests.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleArchitectureIsValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` prevents:

- References to internal packages of other modules.
- Dependency cycles across application modules.
- Dependencies outside `allowedDependencies` if declared.

In the example, `inventory.internal.StockCommandKafkaListener` references `messaging.StockCommand`, creating a static dependency edge **`inventory → messaging`**. That edge must comply with module APIs and designed dependency rules.

**`verify()` does not check whether Kafka records share a partition, consumers deduplicate, or transactions commit twice.** Conversely, a passing broker integration test does not prove modules lack static dependency cycles. Both test layers complement each other.

## 22. Kafka “Exactly-Once” Does Not Replace Business Idempotency

Kafka has producer idempotence and transaction/exactly-once semantics **within certain properly configured Kafka-to-Kafka scopes**. However, an application consumer writing to an RDBMS, calling a payment gateway, or updating an external non-Kafka API **does not gain exactly-once business effects** merely because the broker/producer is configured transactionally.

Distinguish clearly:

| Scope | What Can Be Protected | What Still Must Be Designed |
| --- | --- | --- |
| Producer idempotence | Reduces duplicate appends from producer retries per Kafka mechanics | Application emitting the same event twice with different logical IDs |
| Kafka transactions | Atomically processes supported Kafka operations | Effects in RDBMS or external non-Kafka APIs |
| Consumer offset commits | Records partition reading progress | Consistency between offsets and DB transactions |
| Unique `processed_message(event_id)` | Prevents re-applying the same event ID in the database | Business duplicates with different event IDs |
| `last_sequence`/version | Blocks stale or out-of-order updates per aggregate | Recovery on missing events and reordering |

**Never claim “exactly once” without defining scope**: exactly-once record processing, database state transitions, and payment gateway charges are different problems.

For critical flows, testing **crash after commit, redelivery, concurrent consumers, and replay** provides evidence much closer to business reality than counting Kafka records alone.

## 23. Common Mistakes That Cause False-Green Tests

| Test Design Flaw | Why Dangerous | Fix |
| --- | --- | --- |
| Checking only that producer `send` was called twice | Proves nothing about offsets/partitions | Use observer consumer reading real broker |
| Asserting final state without knowing both messages processed | Test may finish before duplicate arrives | Add completion/audit signals and DB invariants |
| Using `Thread.sleep(500)` after send | Does not prove consumer finished | Awaitility / conditional waiting with deadline |
| Reusing the same `orderId` across tests | Old data or parallel tests collide | Fresh UUIDs, isolated fixtures |
| Sharing consumer group between observer and app | Consumers split partitions and steal records | Dedicated group for observer |
| Counting `verify(mock).apply(times(2))` as proof of idempotency | Mock does not prove DB applied once | Real service and DB integration |
| Using an in-memory `Set` for production deduplication | Restarts/multi-instance lose state | Durable database/store + unique constraint |
| Ignoring same sequence with a new `eventId` | Can hide missing/corrupted messages | Distinguish stale, duplicate, and contract violations |
| Retrying seq=2 forever in same partition when seq=1 is behind | Can deadlock indefinitely | Explicit quarantine/reorder/reconcile |
| Marking `@Disabled` or skipping broker tests in CI | Loses quality gate | Enforce execution and inspect test reports |
| Catching exceptions and only logging | Offsets/acks treat failed work as done | Policy-driven error handling, never swallow errors |

**A reliable test must verify something a broken implementation actually breaks.** If you change the consumer to “apply duplicates twice” and the test stays green, your assertions do not protect the invariant.

## 24. Test Matrix for Ordering and Duplicates

| Scenario | Best Test Type | Mandatory Observable |
| --- | --- | --- |
| `RESERVE(1) → CANCEL(2)` in order | State machine unit + DB integration | Final state and sequence accurate |
| `CANCEL(2)` arrives before `RESERVE(1)` | Unit + error-path integration | No invalid state; quarantine/reorder per policy |
| Missing sequence 2, sequence 3 arrives | Unit + recovery test | Gap detected, version never silently jumps |
| Same `eventId` twice | Unit + DB integration | One effective business change |
| Duplicate after sequence advanced | Unit + DB integration | Old event does not revert newer state |
| Two `eventId`s with same business intent | Domain integration | Unique business operation per contract |
| Same key across Kafka | Broker producer test | Same partition, increasing offsets per scenario |
| Consumer restarts before offset commit | Fault/rebalance test | No duplicated effect after redelivery |
| Two competing consumer instances | DB concurrency test | Unique constraint/version protects consistency |
| Producer changes topic/partition strategy | Contract + broker integration | Ordering assumptions still hold or updated |
| Cross-module event types | `ApplicationModules.verify()` | No package/module boundary violations |
| Pull request | CI required checks | Critical tests truly run and fail when wrong |

Not every scenario requires a real broker on every run. Unit tests check logic fast; integration tests with Kafka/Testcontainers and databases verify infrastructure assumptions. Crash/rebalance scenarios can run in an intensive integration job depending on risk.

## 25. A CI Pipeline Protecting Both Architecture and Message Semantics

```mermaid
flowchart TD
    PR["Pull request"] --> ARCH["ApplicationModules.verify()"]
    ARCH -->|"Fail"| BLOCK["Required check failed"]
    ARCH -->|"Pass"| UNIT["Unit tests: ordering + duplicate rules"]
    UNIT -->|"Fail"| BLOCK
    UNIT -->|"Pass"| CONTRACT["Event/schema contract tests"]
    CONTRACT -->|"Fail"| BLOCK
    CONTRACT -->|"Pass"| BROKER["Kafka/Testcontainers partition & consumer tests"]
    BROKER -->|"Fail"| BLOCK
    BROKER -->|"Pass"| DB["DB idempotency + recovery tests"]
    DB -->|"Fail"| BLOCK
    DB -->|"Pass"| READY["Required checks passed"]
```

Common build commands:

```bash
# Maven
./mvnw test
./mvnw verify

# Gradle
./gradlew test
./gradlew check
```

**Do not confuse `mvn verify` with `ApplicationModules.verify()`.** The Java method only runs when a JUnit test or build step invokes it; integration tests suffixed `*IT` may require Maven Failsafe or a dedicated Gradle task. CI must check **test reports** to confirm unit, architecture, and broker/database tests actually executed.

Broker integration requires Docker/Testcontainers or an appropriate test broker, isolated topics and groups, readiness/assignment, compatible serializers, and Awaitility or completion signals. Never allow `@Disabled`, `skipTests`, `-x test`, `continue-on-error`, or swallowed exceptions to turn a red check green.

### Directly Verifying Quality Gate Effectiveness

On a scratch test branch, you can intentionally:

1. Modify the projector to **re-apply duplicates**.
2. Remove the `expected sequence` check.
3. Change the publisher to use random keys for the same `orderId`.
4. Disable processing of one required ordered message.

Each change must turn **the corresponding test red**. Revert the experimental changes once verified. That confirms the pipeline not only runs tests, but catches the bugs it was designed to block.

## 26. Diagnostic Workflow When State Is Out of Order

When a reservation is reopened after cancellation or stock is decremented twice, trace step by step:

1. **Source events:** are `eventId` and `sequence` assigned consistently per `orderId`?
2. **Producer:** in what order were `send` calls made, and do keys and topics match?
3. **Broker:** did they land on the same partition, and in what order were offsets stored?
4. **Consumer:** does the listener process synchronously per partition or dispatch async out of order?
5. **Retry/redelivery:** was a record redelivered after commit/ack failure or restart?
6. **Database:** do the `processed_message` marker and business effect share the same transaction?
7. **Version guard:** is `lastSequence` checked with locking/optimistic versioning under concurrency?
8. **Error policy:** are out-of-order messages rejected, buffered, or replayed? Is a retry loop stuck?
9. **Tests:** do assertions wait for enough messages and match the exact `orderId`/`eventId`?
10. **CI:** do ordering/duplicate tests actually run and belong to required checks?

```mermaid
flowchart TD
    WRONG["Wrong state / duplicate effect"] --> SOURCE{"Source sequence and eventId right?"}
    SOURCE -->|"No"| FIXPUB["Fix producer/outbox/version allocation"]
    SOURCE -->|"Yes"| PART{"Same Kafka partition and right offsets?"}
    PART -->|"No"| KEY["Check key, topic, partitions, multi-producer"]
    PART -->|"Yes"| APPLY{"Side effects applied in right order?"}
    APPLY -->|"No"| EXEC["Check async executor, transaction, and sequence guard"]
    APPLY -->|"Yes"| DEDUP{"Did duplicate pass unique/idempotency?"}
    DEDUP -->|"No"| DB["Fix processed_event + business transaction"]
    DEDUP -->|"Yes"| ASSERT["Check test isolation, correlation, and observable"]
```

Never just raise timeouts when the bug is a **missing sequence** or an **unprotected unique constraint**. Waiting longer does not turn a broken transaction into a valid one.

## 27. Self-Check Exercises

**Question 1.** Kafka stores `RESERVE(1)` and `CANCEL(2)` in the same partition at offsets 100 and 101. The listener dispatches to two threads, and CANCEL finishes first. Did Kafka violate ordering?

**Answer:** Not necessarily. Kafka preserved record order inside the partition; the application created a different completion order via async processing. A sequence guard or per-key sequential processing is needed.

**Question 2.** The same `eventId` is redelivered after DB commit but before the consumer commits offsets. Does relying on Kafka alone prevent decrementing stock twice?

**Answer:** No. Consumers need durable idempotency, such as an `eventId` marker and business effect in the same DB transaction with a unique constraint.

**Question 3.** Two events share the same `orderId` but have different `eventId`s. Can they automatically be treated as duplicates?

**Answer:** No. They may be two valid actions (reserve/cancel). Use `sequence`/`action` and business idempotency rules to distinguish them.

**Question 4.** `RESERVE(seq=1)` was processed; `CANCEL(seq=3)` arrives. Under a strict policy, what should happen?

**Answer:** Detect missing `sequence=2` instead of silently jumping version to 3. Quarantine/reorder/reconcile per a defined and tested policy.

**Question 5.** A consumer endlessly retries `CANCEL(seq=2)` while `RESERVE(seq=1)` sits behind it in the same partition. Why can it get stuck?

**Answer:** The consumer is blocked at the failing record at the head and never advances to `seq=1`. A quarantine/reorder mechanism that does not block forever is needed.

**Question 6.** A unit test uses `Mockito.verify(kafka).send(...)` with the right key. Has it proven two records were stored by Kafka at the right offsets?

**Answer:** No. A real producer-to-broker test with a consumer observer reading partition/offsets is needed.

**Question 7.** A test sends a duplicate twice and passes immediately because `reservationCount == 1`. What is missing?

**Answer:** Proof that the consumer actually had a chance to process **both deliveries**, or durable invariants/unique constraints and observable completion milestones. Asserting too early can yield a false green.

**Question 8.** `processed_message` marks processed and commits before the stock update runs. When the stock update fails, retries skip it. Where is the bug?

**Answer:** Marker and business effect are not atomic. They need the same transaction or an appropriate consistency mechanism so an event is never marked complete before its effect succeeds.

**Question 9.** `ApplicationModules.verify()` passes, yet duplicates cause two payment charges. Is there a contradiction?

**Answer:** No. `verify()` checks static dependencies, not delivery/idempotency or external side effects.

**Question 10.** A consumer group reads multiple partitions. Is there global ordering across events of two different `orderId`s?

**Answer:** No. Offset ordering exists within each partition, not globally across the entire topic by default.

**Question 11.** The same `eventId` arrives with two different payloads. Should the second message silently be dropped?

**Answer:** Do not assume so. It may be a contract bug or ID reuse; define a policy verifying payload hashes/comparisons and alerting.

**Question 12.** A project has a test named `StockKafkaIT`, and `mvn test` passes with no report for it. Should you conclude the broker test passed?

**Answer:** No. Check Maven Failsafe/Surefire or runner configuration; `*IT` tests may not match Surefire's default pattern.

## 28. Pre-Merge Checklist for Ordering/Duplicate Changes

- **Domain ordering:** every critical aggregate has consistent `sequence`/version assignment.
- **Transport:** keys/topics/partitioners and consumer concurrency reflect ordering assumptions.
- **Out-of-order:** reject, buffer, or reconcile policies are explicit; avoid head-of-partition retry deadlocks.
- **Duplicates:** the same `eventId` is recognized across redeliveries, restarts, and replays.
- **Business idempotency:** beyond `eventId` deduplication, critical business invariants are protected.
- **Atomicity:** processed markers and business effects use appropriate transactions/locking.
- **Source contract:** distinguish `eventId`, `orderId`, `sequence`; never regenerate `eventId` when retrying the same event.
- **Unit tests:** cover in-order, out-of-order, gaps, and duplicates before/after newer events.
- **Broker tests:** check same key/partition/offset, listener delivery, and async state.
- **Database tests:** duplicates/restarts/concurrent consumers produce no repeated side effects.
- **Architecture:** `ApplicationModules.verify()` protects API boundaries and dependencies.
- **Module tests:** `@ApplicationModuleTest` and `Scenario` protect interactions inside the Spring context.
- **CI:** critical tests genuinely execute, report failures clearly, and belong to required checks.

**Key takeaway:** Kafka orders records **within each partition**, without guaranteeing all business effects complete in order or without redelivery. Design **per-aggregate keys, action-version sequences, `eventId`s for deduplication, and durable database/use-case invariants**. Verify across layers—unit tests, `@ApplicationModuleTest`, broker/database integration, and `ApplicationModules.verify()`—to preserve both Spring Modulith boundaries and the business semantics of every message in CI.
