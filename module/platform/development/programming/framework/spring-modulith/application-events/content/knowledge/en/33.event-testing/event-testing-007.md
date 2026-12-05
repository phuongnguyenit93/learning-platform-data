# Testing Idempotency

In an event-driven system, the same message can be delivered multiple times. A producer may resend after failing to receive an acknowledgement; a broker may redeliver when a consumer disconnects before acking; the Event Publication Registry may recover incomplete publications; or a replay operation may re-emit older events. Therefore, listeners must handle receiving the same event multiple times safely.

**Idempotency** is the property ensuring an operation produces the same business outcome when executed repeatedly with the same identifier or the same request. In Spring Modulith, idempotency testing must verify that redelivered events do not create extra reservations, payments, notifications, audit records, or repeated state transitions unintentionally.

Tests should focus on persisted outcomes and real side effects. Verifying that a listener was called once in a unit test does not prove the system is idempotent, because duplicates can arise from transaction retries, concurrency, restarts, or broker redeliveries.

## 1. What does idempotency protect?

Suppose the Orders module emits `OrderPlaced` and the Inventory module listens to reserve stock. If the listener reserves stock successfully but the consumer disconnects before the broker records the acknowledgement, the message may be redelivered. If the listener reserves stock a second time without checking for duplicates, inventory could be deducted twice.

Another scenario can occur on the publisher side: the broker received the message, yet the application timed out before recording a successful publish. A publisher retry may send the same event again. On the consumer side, the event ID must be used to recognize the same business event across deliveries.

Idempotency helps protect:

- Balances, inventory counts, reservations, and financial invariants.
- Aggregate/process state when listeners receive duplicate events.
- Commands that send emails, notifications, payments, or create shipments.
- Read models, projections, audit records, and aggregated metrics.
- Publication recovery flows after restarts or DLQ replays.

Idempotency does not mean ignoring every message with an identical payload. Two distinct events may carry identical data yet represent two valid actions. The deduplication key must reflect the identity of a single business occurrence rather than merely comparing JSON content.

## 2. Distinguishing event ID, command ID, and business key

Good test design starts by identifying which identifier is used for deduplication.

| Identifier | Purpose | Example |
|---|---|---|
| `eventId` | Identifies a specific event across retries/replays | An `InventoryReserved` with a stable UUID |
| `commandId` | Identifies a processing request so a participant does not repeat it | A `ReserveInventoryCommand` |
| `processId` | Identifies a single workflow/Saga execution | The fulfillment workflow for an order |
| `businessKey` | Identifies a business entity | `orderId`, `paymentId` |
| `correlationId` | Links multiple messages in the same flow | The processing chain of a single request |

Do not use `correlationId` as a deduplication key if one correlation can span multiple valid events. Do not use `orderId` as the sole key if an order can emit multiple valid `OrderUpdated` events. For a consumer, the pair `(consumerName, eventId)` is usually an appropriate key. If event IDs are unique only within a tenant, include the tenant in the key.

A retried event must keep the same `eventId`. If every retry generates a new UUID, consumers treat it as a new event and cannot detect duplicates. Conversely, if two independent business actions accidentally share an event ID, one action may be skipped.

## 3. Distinguishing idempotency from exactly-once

Message brokers and application event infrastructure often provide delivery mechanisms that can replay messages. Kafka producer idempotence, RabbitMQ acknowledgements, broker transactions, and the Event Publication Registry address different parts of the pipeline.

Do not infer that a listener runs only once because the producer enabled idempotence or a publication was marked complete. A consumer can commit its database and disconnect before acking; a publisher can miss a confirmation even though the broker accepted the message; a worker can recover a publication after an application restart.

A practical design usually aims for **at-least-once delivery combined with idempotent processing**:

1. The system persists events or publications durably enough to allow retries.
2. The consumer receives a message and inspects the event ID.
3. The Inbox/dedup record and business changes commit in the same transaction.
4. If the message is redelivered, the consumer recognizes the event as already processed and does not repeat side effects.
5. The consumer acknowledges only after processing or confirming a duplicate was handled safely.

End-to-end exactly-once across databases, brokers, and external services is a very strong guarantee that does not appear automatically from a single configuration flag. Idempotency achieves a once-only business effect within the scope designed and tested.

## 4. The Inbox pattern to prevent duplicate processing

An Inbox is where a consumer stores processed event IDs. An illustrative schema:

```sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(160) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

The primary key guarantees a consumer records an event ID only once. If IDs are unique only within a tenant scope, add `tenant_id` to the primary key. Consumer names must remain stable across deployments; renaming a consumer can break deduplication for already-processed data if the Inbox table is shared.

The critical point is writing the Inbox record and mutating business data in the same database transaction. If the Inbox write commits first and the business update fails, redelivery will skip the event even though the business effect never completed. If the business update commits first and the Inbox write fails, redelivery may repeat the side effect.

A high-level flow:

```mermaid
flowchart TD
    A[Consumer receives event] --> B[BEGIN transaction]
    B --> C[Insert consumerName + eventId into Inbox]
    C --> D{Insert succeeded?}
    D -->|No, duplicate| E[Do not repeat side effects]
    D -->|Yes| F[Apply business changes]
    F --> G[COMMIT Inbox + business state]
    E --> H[Acknowledge message]
    G --> H
```

If the transaction rolls back, both the Inbox write and the business changes roll back. The message can be redelivered and the consumer will attempt processing again from the beginning.

## 5. Example of an idempotent consumer

The following example illustrates the transaction boundary. Repositories and types are application-defined components; insert-if-absent must be implemented appropriately for the database in use.

```java
@Service
class InventoryEventHandler {

    private final ProcessedEventRepository inbox;
    private final InventoryRepository inventory;

    InventoryEventHandler(
        ProcessedEventRepository inbox,
        InventoryRepository inventory
    ) {
        this.inbox = inbox;
        this.inventory = inventory;
    }

    @Transactional
    public void on(OrderPlaced event) {
        boolean firstDelivery = inbox.insertIfAbsent(
            "inventory-order-placed",
            event.eventId()
        );

        if (!firstDelivery) {
            return;
        }

        inventory.reserve(
            event.orderId(),
            event.lines()
        );
    }
}
```

`insertIfAbsent` must rely on a unique constraint or atomic database operation. Do not implement it as separate `existsBy...()` followed by `save()` without a constraint, because two concurrent transactions can both observe absence and both apply the side effect.

When the transaction commits, both Inbox and reservation are saved together. When reservation throws an exception, the transaction rolls back the Inbox insert as well. When the event is redelivered after commit, the Inbox insert reports a duplicate and the listener does not reserve stock again.

## 6. Testing first delivery and duplicate delivery

A baseline test suite must send the same event ID at least twice and verify that business state changes only once.

Example service test:

```java
@SpringBootTest
class InventoryEventHandlerTests {

    @Autowired
    InventoryEventHandler handler;

    @Autowired
    ReservationRepository reservations;

    @Test
    void duplicateEventCreatesOnlyOneReservation() {
        var event = TestEvents.orderPlaced(
            UUID.fromString("9f0b2b2e-86c8-4d2a-b0d1-14c8b8c6f101")
        );

        handler.on(event);
        handler.on(event);

        assertThat(reservations.countByOrderId(event.orderId()))
            .isEqualTo(1);
    }
}
```

This is an illustrative example; test data and repositories must match the application. If the test method runs inside an outer transaction, both calls may share the same transaction and fail to simulate two independent deliveries accurately. In integration tests, verify real transaction boundaries or execute two deliveries in separate transactions.

Assertions should focus on business outcomes:

- Only one reservation exists for that command/event.
- Stock quantity decreases only once.
- Two payments/shipments are not created.
- Process state transitions only once.
- Inbox contains only one record for the consumer and event ID.

Asserting only that `inventory.reserve()` was called once in a mock test is insufficient. A mock cannot test database atomicity, unique constraints, or rollbacks.

## 7. Testing different event IDs with identical payloads

A common mistake is using a payload hash as the deduplication key. This can drop two valid actions that happen to have identical content.

For example, a user ordering the same product with the same quantity twice can produce two events with identical payloads yet different event IDs. The consumer must process both if business rules allow it.

Tests should verify:

1. Send event A with `eventId=A` and payload X.
2. Send event B with `eventId=B` and the same payload X.
3. Verify both business actions are applied according to business rules.
4. Resend event A with the same ID and payload X.
5. Verify the resend produces no additional effect.

Conversely, if the same event ID carries a different payload, that indicates a producer contract violation or tampered data. The consumer should not silently treat it as a valid duplicate. You can store a payload checksum/fingerprint alongside the Inbox entry to detect same-ID/mismatched-content conflicts, then quarantine and alert.

## 8. Testing concurrent contention

Two consumer instances can receive the same event almost simultaneously, for example when a message is redelivered while an earlier consumer is still processing or when a publication is resent. Sequential tests cannot uncover race conditions between `exists` and `insert`.

A concurrency test should:

1. Prepare the same event ID and initial database state.
2. Start two independent transactions/workers.
3. Use a barrier or latch so both workers reach the Inbox operation together.
4. Let both proceed concurrently.
5. Wait for both to finish and read state from a fresh transaction.
6. Verify only one worker produced the business effect.

Mechanisms to verify:

- Unique constraint prevents two Inbox rows with the same key.
- Insert-if-absent returns an unambiguous result on conflict.
- The losing transaction performs no business effect.
- Optimistic/pessimistic locking protects related invariants.
- Duplicate exceptions are handled as idempotent outcomes rather than causing infinite consumer retries.

Do not use a mocked database or fake repository to conclude a race condition is solved. Run integration tests against the actual database engine, because unique constraint, isolation, and locking semantics are database-dependent.

## 9. Testing rollbacks and retries

Idempotency must work properly even when the first processing attempt fails midway.

An important scenario:

1. Consumer inserts into Inbox.
2. Consumer starts updating business state.
3. A business operation throws an exception.
4. Transaction rolls back.
5. Verify the Inbox row does not exist and business data has no partial changes.
6. Resend the same event ID after the dependency recovers.
7. Verify the event is processed successfully exactly once.

The opposite scenario must also be tested: the first attempt commits successfully yet the acknowledgement is lost. When the same event is redelivered, the Inbox must recognize the duplicate so the consumer can ack without repeating side effects.

If code catches an exception and returns normally, the framework may treat the listener as succeeded and not retry. Tests must verify that retryable errors propagate to infrastructure or transition to a durable recovery state per design.

## 10. Testing the Event Publication Registry

The Spring Modulith Event Publication Registry tracks publications of application events to managed listeners. With an appropriate persistence implementation, the registry persists publication state to identify incomplete work and support recovery according to the mechanism of the version in use.

The Registry and Inbox solve two different problems:

| Mechanism | Responsibility |
|---|---|
| Event Publication Registry | Tracks publications to listeners and completion state |
| Inbox/dedup store | Prevents the same event from repeating business effects on the consumer |
| Outbox | Persists event/message publishing intent in the business transaction |
| Broker acknowledgement | Confirms the consumer processed a message per broker semantics |

The Registry does not automatically deduplicate every business effect. A publication can be recovered and a listener invoked again; an Inbox or state guard on the consumer is still needed.

Integration tests should verify:

- Publications are recorded according to persistence configuration.
- Listener success marks the publication complete per its lifecycle.
- Listener failure does not falsely mark the publication succeeded.
- Publications can be recovered after an application restart via supported APIs.
- When a publication is redelivered, the consumer Inbox prevents duplicate business effects.
- Two independent publications with different event IDs are still processed separately.

Do not edit registry tables directly to manufacture test scenarios. Use public APIs, persistence adapters, and recovery mechanisms of the Spring Modulith version in use.

## 11. Testing process managers and state transitions

Process managers/Sagas also need idempotency. An outcome event such as `PaymentAuthorized` can be redelivered, and if the handler does not check state, it might emit `CreateShipmentCommand` multiple times.

Tests should cover:

- Same event ID redelivered when the process has already advanced.
- Two outcome events for the same process arriving concurrently.
- Stale event arriving after the process reached a terminal state.
- Command re-emitted after an incomplete publication.
- Process state committed while the dispatcher has not yet sent the command.
- Participant command redelivered after timeout or lost confirmation.

An Inbox can deduplicate by event ID, while a state machine protects valid transitions. Participants also need to deduplicate commands by `commandId` or an appropriate business key. These two layers complement each other: event dedup does not replace state-machine invariants, and state guards do not always replace dedup for out-of-database side effects.

## 12. Idempotency for out-of-database side effects

A database transaction cannot automatically roll back a sent email, an executed payment, or an HTTP request accepted by another service. If a consumer calls an external system and then the local transaction fails, a retry may invoke that side effect again.

For example, the Payments module sends a charge request to a payment gateway. Use a stable idempotency key tied to the payment command/event:

```java
paymentGateway.charge(
    request,
    IdempotencyKey.of(command.commandId().toString())
);
```

Actual gateway APIs depend on the provider; the example illustrates the principle. If the provider supports idempotency keys, every retry of the same command must reuse that key. Do not generate a new key on each retry.

If the target system does not support idempotency, persist operation state and implement an inquiry/reconciliation step to determine whether the previous request succeeded before resending. For emails/notifications, use a notification outbox with a unique key per business action to avoid duplicate sends.

Tests must simulate the case where the external system received the request yet the client timed out before getting a response. On retry, verify the provider executes only one transaction or the application reconciles before resending.

## 13. Testing Outbox and publisher retries

An Outbox stores outgoing messages in the same transaction as business changes. A dispatcher may send successfully yet stop before marking the outbox row published. After a restart, the row may be sent again.

Consequently, an outbox generally provides durable at-least-once publishing; consumers still require idempotency.

Scenarios to test:

| Scenario | Expected outcome |
|---|---|
| Business transaction rolls back | No outbox row |
| Business transaction commits | Exactly one outbox row per event ID |
| Dispatcher fails before broker receives | Row remains pending for retry |
| Broker receives but confirmation is lost | Resend keeps same event ID; consumer deduplicates |
| Dispatcher sends successfully and marks row | Row transitions to published per policy |
| Two dispatchers claim the same row | Only one claim succeeds or duplicate is handled safely |
| Outbox row replay | No duplicate business effect on consumers |

Do not test an outbox merely by verifying `send()` was called. Verify row state, event ID, transaction rollback, and behavior when the send outcome is uncertain.

## 14. Idempotency for read models and projections

Projection consumers often accumulate numbers or update state from events. If an event is processed twice, total revenue, order counts, or displayed status can become wrong.

Example of a non-idempotent addition:

```java
summary.increaseOrderCount(1);
summary.addRevenue(event.total());
```

If the same event runs twice, count and revenue double. Protect this with an Inbox in the same transaction as the projection update. Another option is recomputing projections from an event store with unique event IDs, though source deduplication must still be defined.

Tests should send the same event multiple times and verify that order counts, revenue, and projection version do not change after the first delivery. Also send different event IDs with identical values to verify two valid events are still accumulated separately.

## 15. Testing audits and notifications

Audit records usually need deduplication by event ID so retries do not create multiple entries for the same action. However, do not merge two distinct access attempts solely because actor, resource, and action match; each access attempt is an independent action and needs its own event ID.

Notifications also need clear semantics:

- One notification per event ID.
- One notification per business action.
- Whether resending is allowed when a user explicitly requests a resend.

If a user actively requests a resend, that can be a new command with a new ID even when the notification text is identical. Tests must distinguish intentional user resends from technical retries of the same notification request.

## 16. Retention period for dedup records

The Inbox must retain event IDs long enough to cover every possible retry/replay window. If an Inbox row is purged too early, an older event replayed later can trigger duplicate business effects.

Retention periods should be based on:

- Broker message retention.
- Duration over which publications can be recovered.
- Retry windows and DLQ retention.
- Allowed replay/backfill windows.
- Audit and business requirements.
- Storage capacity and Inbox table partitioning.

If events can be replayed months later, a few days of retention is insufficient. For high data volumes, partition the Inbox by time or store dedup keys in a dedicated store, ensuring the effective retention matches the replay policy.

Do not delete Inbox rows based solely on `processed_at` without verifying whether messages can still reappear from brokers, outboxes, registries, or operational tools.

## 17. Testing improper reuse of event IDs

An event ID must be unique to one event and stay immutable across retries. A producer bug might reuse an ID for a different payload. If the consumer checks only the ID, the new event may be skipped and the bug hidden.

You can store a checksum of the payload or critical contract fields alongside the Inbox entry. When the event ID already exists:

- If the checksum matches, treat it as a valid duplicate.
- If the checksum differs, record an integrity violation and quarantine.

Tests must send two different payloads sharing the same event ID and verify the consumer does not silently treat it as a normal duplicate. You do not need to hash the entire payload if the contract has a stable and safe fingerprint; the choice must ensure meaningful changes are detected.

## 18. Testing with Spring Modulith

In a modular monolith, combine unit tests for handlers/state transitions with integration tests for event publication and persistence.

Common tools/components involved:

- Spring Boot Test to build the application context and real dependencies.
- JUnit and AssertJ to describe behavior and verify outcomes.
- Test transactions/databases to verify Inbox and business state commit/rollback together.
- Spring Modulith integration testing to test module event interactions.
- Persistence implementation of the Event Publication Registry to test the publication lifecycle.
- Test brokers or Testcontainers when events are externalized.

An architecture test can verify module boundaries, yet it does not prove idempotency by itself. A test using a mock event publisher can check that an event was emitted properly, yet it does not test listener redelivery. Choose test layers according to the risks being verified.

Example using `ApplicationModules` to verify module structure:

```java
class ModularityTests {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

This is an architectural check, not an idempotency test. It protects module boundaries while separate integration tests verify duplicate delivery and transaction behavior.

## 19. Idempotency test matrix

A matrix covering common scenarios:

| Category | Scenario | Primary assertion |
|---|---|---|
| Sequential duplicate | Same event ID sent twice | Business effect occurs only once |
| Same payload, different ID | Two independent events with identical content | Both are processed per business rules |
| Same ID, different payload | Producer improperly reuses ID | Conflict detected and quarantined |
| Concurrency | Two workers process same ID concurrently | Only one transaction applies the effect |
| Rollback | Error after Inbox insert | Inbox and business state both roll back |
| Retry | Resend after dependency recovers | Event completes once |
| Lost ack | DB commits but broker redelivers | No duplicate business effect |
| Restart | Application stops mid-flow | Recovery creates no duplicate effects |
| Outbox | Broker receives yet confirmation is lost | Retry keeps event ID and consumer deduplicates |
| Registry | Incomplete publication is resubmitted | Listener is idempotent |
| External side effect | Provider receives request yet client times out | Uses idempotency key or reconciliation |
| Retention | Replay after a long interval | Dedup policy still protects or replay is controlled |
| Projection | Event re-applied | Aggregate/read model does not accumulate twice |
| Process manager | Outcome event redelivered | State transition and next command do not repeat |

## 20. Organizing test fixtures and data

Test fixtures should produce events with fixed IDs to simulate duplicates easily. Avoid factories that always generate random UUIDs when tests need to resend the same event. Allow factories to accept event ID and timestamp from the test.

Example:

```java
static OrderPlaced orderPlaced(UUID eventId, UUID orderId) {
    return new OrderPlaced(
        eventId,
        orderId,
        List.of(new OrderLine(UUID.randomUUID(), 2))
    );
}
```

When testing two independent events, use two distinct event IDs. When testing retries, keep both event ID and payload unchanged. When testing ID conflicts, keep the ID unchanged while intentionally altering the payload.

Each integration test should have isolated database data, cleaning up Inbox and business state according to transaction/test lifecycles. For concurrency tests, do not wrap all workers inside a single outer test transaction, because other threads may not see setup data or commit with real semantics. Prepare and commit setup data before starting workers.

## 21. Common mistakes in idempotency tests

- **Only testing by calling the listener twice in the same transaction:** fails to simulate redelivery across two independent transactions.
- **Only mocking repositories:** fails to test unique constraints and race conditions.
- **Using payload hashes as event identity:** can drop two independent events with identical content.
- **Generating a new event ID on each retry:** deduplication cannot recognize the same event.
- **Committing the Inbox separately:** can skip events even if the business transaction rolled back.
- **Committing business state before the Inbox:** can duplicate effects when the Inbox insert fails.
- **Failing to test provider timeouts:** out-of-database side effects may execute twice.
- **Too-short retention:** late replays can trigger duplicate effects after dedup rows are deleted.
- **Asserting only method invocation counts:** does not prove final state is accurate.
- **Assuming the Event Publication Registry automatically prevents duplicates:** the registry tracks publications, while consumers must protect business effects.

## 22. Pre-release checklist

- [ ] Event ID is stable and unique per business event.
- [ ] Command ID/business key is chosen appropriately for participants.
- [ ] Consumer Inbox has a unique key matching consumer/tenant scope.
- [ ] Inbox insert and business state update share the same transaction.
- [ ] Database constraints protect against race conditions under concurrent processing.
- [ ] Duplicates with the same ID do not repeat side effects.
- [ ] Two events with different IDs and identical payloads are still processed properly.
- [ ] Same ID with different payloads is detected.
- [ ] Rollback leaves no Inbox row or partial business update.
- [ ] Redelivery after commit/ack loss does not duplicate effects.
- [ ] External side effects use idempotency keys or reconciliation.
- [ ] Event Publication Registry/outbox is tested with recovery.
- [ ] Process managers and projections have appropriate state guards/dedup.
- [ ] Inbox retention covers retry and replay windows.
- [ ] Concurrency integration tests run against a real database.
- [ ] Metrics/logs exist for duplicates, ID conflicts, retries, and replays.

Testing idempotency must prove that the same event can be redelivered without duplicating business effects. In Spring Modulith, the Event Publication Registry assists with tracking and recovering publications, while an Inbox, unique constraints, transaction boundaries, and state guards protect the consumer. Combining tests for sequential duplicates, concurrency, rollbacks, lost acks, restarts, outboxes, and out-of-database side effects catches bugs that appear only under asynchronous execution and failure recovery.
