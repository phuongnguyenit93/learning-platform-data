# Verifying Event-Driven Systems with Eventual Consistency

**Chapter:** Specialized Architecture  
**Module scope:** `VALIDATION_TESTING_STRATEGY`

In an event-driven system, an operation may be accepted successfully before all involved components finish processing. The order service emits an `OrderCreated` event, a consumer updates inventory, the payment service records the transaction, and query projections update afterward. During the transition window, components may observe different states. Once events are processed and propagated, the system must converge toward a consistent state according to its designed rules.

Verifying eventual consistency means confirming that the system preserves required invariants throughout asynchronous processing and ultimately reaches the expected state within an appropriate time bound. Tests must examine event emission, delivery, processing, retries, deduplication, data updates, and reflection across read models. Merely checking an initial HTTP response or waiting a fixed duration before reading data is usually insufficient to prove correct behavior.

This lesson covers consistency models in event-driven systems, identifying invariants and convergence conditions, designing time-bounded asynchronous tests, verifying ordering and duplicate events, testing outbox/inbox patterns and projections, handling failures and dead-letter queues, and building observable, reproducible test environments.

After this lesson, learners will be able to:

- Explain eventual consistency and distinguish it from other consistency models.
- Identify safety invariants, liveness conditions, and expected final states.
- Design convergence tests without relying on arbitrary wait times.
- Verify at-least-once delivery, duplicate events, ordering, and idempotent processing.
- Test outbox, inbox, retries, dead-letter handling, and consumer recovery.
- Verify projections, read models, and CQRS flows after event processing.
- Verify consistency under load, network faults, and multiple consumers.
- Collect evidence, measure convergence lag, and classify failures reliably.

## 1. Event-driven systems and eventual consistency

An event-driven system uses events to notify components that something has occurred. Producers emit events; a broker or messaging platform transports them; consumers receive and process them to update state, trigger actions, or emit subsequent events.

Example order placement journey:

1. Order Service records the order and emits `OrderCreated`.
2. Inventory Service receives the event and reserves stock.
3. Payment Service processes the payment request and emits `PaymentAuthorized` or `PaymentFailed`.
4. Order Service receives the result and updates order status.
5. Search/Reporting Projection consumes the events and updates query-serving data.

Steps do not necessarily execute simultaneously. The producer may return right after saving the order and event to an outbox while consumers are still processing. An immediate query may see the order without yet seeing updated inventory or payment states.

### 1.1. What is eventual consistency?

Eventual consistency is the property where distributed data replicas or components may temporarily diverge, yet if no new updates occur and propagation/processing continues successfully, they converge to a consistent state per the defined model.

“Eventually” does not mean the system is allowed to converge indefinitely without operational bounds. Products typically need a target duration or SLO for critical flows—for example, projections updating within a certain number of seconds at the 95th percentile under normal load. Tests should verify both correctness and committed time limits.

### 1.2. Why do transient state differences occur?

Common causes include:

- Producers and consumers operating independently.
- Brokers buffering messages before consumer processing.
- Consumers processing in batches or experiencing latency.
- Retries causing a message to be processed later.
- Partitions and multiple workers yielding different processing orders.
- Read models updating asynchronously.
- Temporary unavailability of networks, databases, or dependent services.
- Consumers stopping, restarting, or rebalancing partitions.

Transient differences are acceptable if they stay within the consistency contract. States violating invariants—such as charging twice or reserving more stock than available—cannot be justified by eventual consistency.

### 1.3. Distinguishing from other consistency models

| Model/property | Expectation | Testing question |
|---|---|---|
| Strong consistency | After an operation completes per contract, relevant reads observe the latest value | Does a read immediately after write reflect the confirmed result? |
| Read-your-writes | A user or session sees changes they just wrote | Does the order creator see the newly created order on the next query? |
| Monotonic reads | A client never observes an older version after observing a newer one | Can a state already seen as `PAID` revert to `PENDING` in the same read stream? |
| Causal consistency | Causally related operations are observed in appropriate order | Is the payment result visible only after the prerequisite order-creation event? |
| Eventual consistency | Replicas may temporarily diverge but converge once processing completes | Do read models reach the expected state within bounds? |

A single system can offer different guarantees across different boundaries. For instance, writes to a primary database may be strongly consistent while search projections update eventually. Tests must pinpoint the exact contract of each API or data flow.

## 2. Defining what must be consistent

Before writing tests, clarify which states may temporarily differ and which must always hold true. Without clear definitions, tests easily become either overly strict (demanding instant updates everywhere) or overly loose (accepting any discrepancy as long as they wait long enough).

### 2.1. Defining invariants

Invariants are conditions that must always hold in every permitted system state. Examples:

- A payment transaction must not be recorded as succeeded more than once for the same idempotent request.
- Reserved quantity must not exceed sellable stock under the inventory policy.
- An order cannot transition from terminal state `CANCELLED` back to `PAID` unless an authorized new business process allows it.
- Each event belongs to an aggregate with a valid identifier and version.
- Total paid amount must match the order total per confirmed rules.
- An acknowledged message must not lose its business effect.

Invariants must be expressed in observable data, not merely statements like “the system must be correct.”

### 2.2. Distinguishing safety and liveness

- **Safety:** bad things must never happen. For example, never charging twice, never releasing goods without valid payment, never losing durably confirmed events.
- **Liveness:** good things must eventually happen. For example, a valid order eventually transitions to confirmed, projections eventually reflect new events, or transiently failed messages eventually process after retry.

Eventual consistency primarily concerns progress and convergence, but never at the expense of safety. Good tests verify both invariants throughout execution and final states.

### 2.3. Defining expected final states

For each flow, specify:

- Primary aggregate or entity.
- Input events and subsequent events.
- Valid final state.
- Read models or downstream systems that must converge.
- Data relationships to preserve.
- Permitted intermediate states.
- States that are never allowed.

For example, after `OrderCreated` and `PaymentAuthorized`, Order Service may move the order to `CONFIRMED`, Inventory Service reserves stock, and Order Projection shows confirmed status. While waiting, the projection may still display `PENDING`, but must never display `CANCELLED` without a valid cancellation event.

### 2.4. Identifying consistency boundaries

Do not assume all data converges simultaneously. Map the boundaries:

- Within a single aggregate or database transaction.
- Between producer and broker.
- Between broker and consumer.
- Between write service (write model) and read projection (read model).
- Across business services.
- Between internal systems and external providers.

Each boundary may carry distinct guarantees and time limits. Tests need to observe the exact point requiring verification.

## 3. Designing convergence conditions and time bounds

An eventual consistency test needs to know what constitutes convergence and the maximum wait duration. Waiting indefinitely hangs tests; sleeping a fixed duration then reading once creates flaky tests.

### 3.1. Defining convergence predicates

A predicate is a condition evaluable as true/false indicating the expected state has appeared. Examples:

- Projection contains the exact `orderId` and status `CONFIRMED`.
- Count of related records equals one.
- Total amount read from the read model equals the expected value.
- Consumer offset has advanced past the tested event's position.
- No pending test messages remain in the processing queue or corresponding pending state.
- All involved services reflect the same business version.

Do not check merely for “record exists.” A record may be created without key fields populated, or still hold an outdated version.

### 3.2. Using evidence-based deadlines

Test deadlines should be grounded in SLOs, observed latency, data size, load, and environment type. A maximum test bound—such as 5 seconds in a fast integration environment—can be used, provided the number fits the system.

Do not pick a timeout too close to the average. Account for high percentiles, variance, and consumer warm-up time. For performance testing, measure latency distributions separately instead of relying on a wide timeout just to make tests pass.

### 3.3. Polling until the condition holds

Instead of sleeping a fixed interval, tests should repeatedly check the condition at reasonable intervals with an explicit deadline.

Java example using Awaitility:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        OrderView view = orderQuery.findById(orderId);
        assertNotNull(view);
        assertEquals("CONFIRMED", view.status());
        assertEquals(expectedTotal, view.total());
    });
```

This snippet illustrates waiting on a predicate rather than `Thread.sleep`. If a project does not use Awaitility, build an equivalent polling helper. The helper needs a deadline, poll interval, handling of transient query errors, and timeout diagnostics with useful evidence.

### 3.4. Do not let polling mask failures

Polling should wait only for states legitimately allowed to arrive late. Do not catch and ignore every exception until timeout expires. If a query returns an authentication error, invalid schema, or malformed data, the test should fail immediately. Retry only well-defined transient errors.

Upon expiration, failure messages should include:

- Entity ID or correlation ID.
- Last observed actual state.
- Unsatisfied predicate.
- Elapsed wait time and poll count.
- Related events/offsets/consumers, if available.
- Logs or traces for further investigation.

### 3.5. Verifying steady state

A predicate passing once does not guarantee the system is stable. If state can still be overwritten late by stale events or another consumer, verify version, sequence, or observe across an appropriate stabilization window.

For instance, after the projection reaches `CONFIRMED`, the test can verify the version does not regress and status is not overwritten by older events during observation. Arbitrary waits are unnecessary if clear versions/sequences prove monotonicity.

## 4. Verifying event emission and delivery flows

A correct final state can hide bugs in the event pipeline if another component happens to produce the same outcome accidentally. When verifying the pipeline, check event creation, durable storage, transmission, and processing.

### 4.1. Verifying producer event emission

Check:

- Correct event type and schema version.
- Correct aggregate/entity ID.
- Correct event ID or message ID.
- Correct timestamp, correlation ID, and causation ID if specified in the contract.
- Payload reflects committed state.
- No events emitted for rolled-back transactions.
- Events do not contain sensitive data outside the contract.

### 4.2. Verifying durable persistence before confirmation

If the producer uses a broker or outbox, verify confirmation semantics. An API may return success once the event is saved to the outbox even before the broker receives it. The contract must clarify what “accepted” means.

Tests should inject failures between writing data and publishing events to confirm no committed state lacks required events, and no event emits while the business transaction remains uncommitted.

### 4.3. Testing at-least-once delivery

Many brokers provide at-least-once semantics: a message may be redelivered if a consumer finishes processing yet stops before committing its offset/ack. Consumers must be safe when receiving the same event multiple times.

Tests should simulate:

- Consumer receives event and processes successfully.
- Consumer stops prior to acknowledgement.
- Broker redelivers the event.
- Consumer processes the redelivery without producing duplicate side effects.

Do not assume a broker delivers only once unless the contract guarantees it. “Exactly once” at one technical layer also does not automatically guarantee all side effects across multiple databases and services execute once.

### 4.4. Verifying acknowledgements and offset commits

Verify consumers ack/commit only after protected side effects are durably stored as designed. If ack occurs prior to database write and the process crashes, the message vanishes from the stream while data stays un-updated.

For batch processing, test mid-batch failures and offset commit semantics so messages are neither skipped nor misprocessed across boundaries.

## 5. Testing duplicate events and idempotency

In distributed systems, redelivery is expected to happen. Idempotency ensures an operation applied multiple times produces the same business effect as applying it once.

### 5.1. Identifying the deduplication key

The key may be an event ID, message ID, idempotency key, or a combination of aggregate ID and sequence depending on the contract. Define uniqueness scope and key retention duration.

Do not arbitrarily hash payloads if two valid events can share identical payloads while carrying distinct business meaning. Identifiers must reflect designed event identity.

### 5.2. Replaying the same event

Tests send the same event multiple times and verify:

- Business effects are applied only once as required.
- No duplicate records, transactions, or notifications are created.
- Consumer still logs receipt/redelivery per observability mechanisms.
- Final outcome does not depend on redelivery count.
- Events with distinct IDs but identical payloads are still processed per business rules rather than mistakenly dropped.

### 5.3. Consumer-side idempotency

A common implementation stores processed event IDs alongside business updates within an appropriate transaction. If data updates succeed yet marking processed fails, messages can redeliver and create duplicate effects. Tests must verify transaction boundaries and unique constraints.

Pseudocode example:

```java
@Transactional
public void handle(OrderCreated event) {
    if (processedEventRepository.exists(event.eventId())) {
        return;
    }

    inventoryRepository.reserve(event.orderId(), event.items());
    processedEventRepository.insert(event.eventId());
}
```

This example assumes reserving inventory and recording the processed event participate in the same transaction. If they reside in separate storage systems, a different design—such as an inbox, downstream idempotency key, or reconciliation workflow—is required; `@Transactional` cannot be assumed to span independent systems.

### 5.4. Testing external side effects

For emails, payments, or partner API calls, an internal database transaction cannot automatically roll back external side effects. Tests must verify idempotency keys are passed to providers, indeterminate states are handled via query/reconciliation, and retries do not trigger a second transaction.

## 6. Verifying event ordering and late-arriving events

Not all brokers guarantee global ordering. Many guarantee ordering only within a partition or key. Tests must reflect the true contract instead of assuming events always arrive in creation order.

### 6.1. Defining ordering scope

Clarify:

- Is ordering guaranteed globally, per partition, per key, or not at all?
- Can producers emit multiple concurrent events for the same aggregate?
- Do consumers process concurrently?
- Are sequences/versions present to detect stale events?
- Can events be replayed or arrive late after retries?

### 6.2. Testing out-of-order events

For example, `OrderPaid` arrives before `OrderCreated` due to routing or consumer configuration. The system may:

- Buffer the event and await prerequisites.
- Reject and retry.
- Route to a retry queue.
- Accept if current state already suffices.

Tests must verify the exact designed policy. Do not invent handling behavior unspecified by the business contract.

### 6.3. Sequences/versions and preventing stale overwrites

If events carry versions or sequences, consumers can reject events older than the processed version. Tests generate version sequences such as `1, 3, 2` and verify:

- Version 3 is not overwritten by late-arriving version 2.
- Gap at version 2 is handled per policy (wait, replay, or reconciliation).
- Duplicate events with the same version create no new side effects.
- Final state reflects valid state-transition rules.

Events cannot always be ordered solely by timestamps because producer clocks can drift. Aggregate-scoped sequences or broker offsets usually provide more reliable ordering within defined boundaries.

### 6.4. Testing late events and expiration windows

An event may arrive after business state has changed—for example, `PaymentAuthorized` arriving after an order was cancelled. Tests must verify whether the system rejects invalid transitions, triggers refunds, or routes to reconciliation per rules.

## 7. Testing Outbox and Inbox patterns

Outbox and inbox patterns are frequently used to improve reliability when business data and events must coordinate across distributed boundaries.

### 7.1. Transactional outbox

Producers write business data and an outbox record within the same database transaction. A separate publisher reads the outbox and dispatches events to the broker. This reduces the risk of committing data while losing events, or emitting events for rolled-back transactions.

Tests should verify:

- When the business transaction commits, the corresponding outbox record exists.
- When the transaction rolls back, no business event is emitted.
- The publisher can resend records not yet marked as sent.
- If the publisher sends successfully yet fails before updating outbox status, subsequent runs do not create duplicate business effects at consumers.
- Failed records have clear states and handling mechanisms.
- Outbox cleanup follows policy while preserving traceability.

### 7.2. Inbox or processed-message store

Consumers can store processed message IDs for deduplication. Tests must verify:

- The same message ID delivered multiple times produces one effect.
- Distinct message IDs are not mistakenly merged.
- Processed markers and business updates are atomic within design scope.
- Failures prior to commit allow safe reprocessing.
- Inbox data is retained long enough relative to the replay window.

### 7.3. Testing failure points between steps

With outbox/inbox, inject faults at the boundaries:

1. Before transaction commit.
2. After commit but before publisher reads outbox.
3. After broker send but before marking outbox sent.
4. After consumer receives message but before updating data.
5. After data update but before ack/offset commit.

At each point, verify zero data/event loss and no side effects beyond rules. Simulate crashes only in resettable, observable test environments.

## 8. Verifying projections and CQRS architectures

In CQRS, the write model handles commands and updates business state; read models/projections build from events to serve queries. Both models may temporarily diverge.

### 8.1. Verifying final projections

After triggering commands or events, tests should poll read models until:

- The entity appears with the right identifier.
- Key fields hold expected values.
- Version or sequence reaches the required level.
- Aggregations and data relationships are consistent.
- No duplicate records or stale overwrites exist.

### 8.2. Checking read-your-writes if promised

An eventual system can still offer read-your-writes to the data creator by returning the write model, using session tokens, or waiting until the projection reaches the required version. If the product promises this guarantee, tests must verify the exact user/session boundary rather than inferring it from general eventual consistency.

### 8.3. Testing projection rebuilds and replays

Projections can typically be rebuilt from the event log. Tests must verify:

- Replaying from a checkpoint or from the beginning produces the same logical state.
- Replay creates no unintended side effects.
- Legacy event schemas are handled per versioning policy.
- New projections can run in parallel and be compared before switching queries.
- When replay fails, checkpoints do not advance past unprocessed or failed events.

### 8.4. Testing deletions and tombstones

Deletions in event-driven systems may be represented by events or tombstones. Tests must verify projections remove or mark records per contract, preventing deleted records from reappearing on late events or projection replays.

## 9. Testing retries, backoff, and dead-letter queues

Retries handle transient errors, yet can generate load, extend convergence times, or loop messages. Policies need clear limits and observability.

### 9.1. Classifying retryable errors

Examples of transient retryable errors:

- Brief network timeouts.
- Temporary database unavailability.
- Rate limits with retry-after guidance.
- Recovering brokers or dependencies.

Errors unresolvable by repeated retries—such as invalid schemas, missing required fields, or logic errors—must be classified separately. Policies may route them to dead-letter queues or exception flows.

### 9.2. Testing backoff and limits

Tests verify:

- Maximum retry attempts.
- Configured backoff intervals and jitter.
- Retries do not trigger uncontrolled load spikes.
- Convergence time stays within limits once transient errors recover.
- Exhausting retries leads to an explicit state.

You do not need to wait full real backoff durations in every unit test. Inject clocks/schedulers or use shortened test configs; run integration tests at an appropriate level to verify production-like configuration.

### 9.3. Dead-letter queue (DLQ)

When a message remains unprocessable after the retry policy, it may move to a DLQ. Tests must verify:

- Messages route to the right DLQ while preserving needed metadata.
- Failure reasons and attempt counts are recorded.
- Correlation IDs and event IDs are not lost.
- Alerts/metrics emit as DLQ grows.
- Workflows to fix data or code and replay are controlled.
- Replay creates no duplicate effects.

A DLQ is not a place to abandon messages. Assign owners, handling SLAs, and reconciliation workflows.

### 9.4. Testing consumer recovery

Stop the consumer, build a backlog, restart, and verify:

- Consumer resumes from the right offset/checkpoint.
- Unprocessed messages are not lost.
- Already processed messages produce no duplicate side effects.
- Lag shrinks back to normal within defined limits.
- Partitions are reassigned and processed properly.

## 10. Testing sagas and multi-service workflows

A saga coordinates a business process across multiple local steps using choreography or orchestration. No single ACID transaction spans all services.

### 10.1. Defining valid states and transitions

For each step, record:

- Triggering event/command.
- Preconditions.
- Success state.
- Possible failures.
- Compensating action, if any.
- Terminal state and completion criteria.

Example order placement: create order → reserve inventory → authorize payment → confirm order. If payment fails after inventory reservation, the system may issue an inventory release command.

### 10.2. Testing both happy and compensating paths

Tests must cover:

- All steps succeed and saga completes.
- A step fails and compensating steps trigger.
- Compensation commands retry or arrive duplicated.
- Late success events arrive after compensation already ran.
- Orchestrator/consumer restarts mid-workflow.
- A compensating step fails and requires manual intervention.

### 10.3. Do not assume compensation equals rollback

Compensation is a new business action and does not necessarily erase prior side effects. For example, a refund does not make the original transaction unhappen. Tests must verify historical state and compensation outcomes, not expect data to revert identically to its initial snapshot.

## 11. Testing consistency under load and failures

A system may converge at low load yet fail when backlogs grow, consumers slow down, or dependencies throttle.

### 11.1. Measuring propagation lag

Propagation lag is the time from when an event is created/committed until the target state reflects it. Define start and end timestamps, use reliable clock sources, and avoid comparing skewed machine clocks.

Measure by percentiles and segment by event type, partition, consumer, or environment. Averages can mask a subset of messages delayed for minutes.

### 11.2. Testing backlogs and catch-up capability

Generate controlled load then reduce or stop the producer, observing whether consumers drain the backlog and bring lag back to normal. Verify zero lost messages, zero duplicates, and convergence times matching targets.

### 11.3. Testing partition and consumer scaling

Scale consumer counts up/down or shift assignments in test environments to verify:

- Per-partition ordering holds per contract.
- Two consumers never produce unintended duplicate side effects.
- Rebalances do not drop or misprocess messages.
- Checkpoints/offsets are managed accurately.
- Post-scale lag trends downward as expected.

### 11.4. Testing dependency failures

Simulate broker disconnects, slow databases, consumer crashes, or provider errors. Observe the system preserving safety and continuing convergence once dependencies recover.

### 11.5. Separating functional and performance tests

A functional test with a generous timeout does not replace load testing. Functional testing verifies correct final state within reasonable bounds; performance testing measures latency distributions, throughput, backlog behavior, and recovery under defined loads.

## 12. Building an asynchronous testing environment

Eventual consistency tests require control over events, data, and consumers while staying close enough to real infrastructure.

### 12.1. Using isolated identifiers per test

Create dedicated aggregate IDs, correlation IDs, tenants, or namespaces. This helps filter relevant events and prevents one test from reading another test's data.

Do not share a single topic or account without isolation rules. If tests run in parallel, data and subscriptions must be properly separated.

### 12.2. Controlled setup and cleanup

Tests should:

- Create needed data via defined APIs or fixtures.
- Confirm consumers and brokers are ready.
- Record offsets or watermarks before emitting events if needed.
- Emit events with unique correlation IDs.
- Poll convergence predicates.
- Collect states and traces.
- Clean up data or namespaces after completion.

Cleanup must not wipe data before failure evidence is captured. If a test times out, preserve enough information to investigate per retention policy.

### 12.3. Waiting on events or watermarks when feasible

Polling read models is common, yet a test harness can monitor event IDs, offsets, or watermarks to know consumers have passed the target position. This provides stronger evidence than a fixed sleep.

However, an offset advancing past an event does not prove the projection updated properly. You still must verify the final business state.

### 12.4. Isolating consumers and subscriptions

Check whether tests use dedicated consumer groups, how offsets reset, and how stale messages are avoided. Resetting offsets on a shared consumer group can disrupt other tests or environments.

### 12.5. Using real versus simulated brokers intentionally

Real brokers in containers or integration environments suit testing partitions, acks, offsets, persistence, and rebalances. Fake brokers suit unit testing event-handling logic. A fake does not prove real broker semantics; use integration tests at key boundaries.

## 13. Designing a layered test suite

Not every asynchronous scenario requires E2E testing. Splitting tests by question keeps suites fast, clear, and easy to diagnose.

| Layer | Suitable focus | Dependencies |
|---|---|---|
| Unit | State transitions, idempotency logic, sequences/versions, mappings | Event fixtures, fake repositories, controlled clocks/schedulers |
| Component | Consumer handlers and local error handling | Fake brokers/clients, test databases, or mock adapters |
| Contract | Event schemas, versions, required fields, compatibility | Schema registries / contract fixtures / provider verification |
| Integration | Publish, ack, retry, outbox/inbox, projections, and transactions | Real brokers/databases in test environments |
| System/E2E | Multi-service flows and final business states | Representative services, brokers, and test dependencies |
| Performance/resilience | Lag, backlogs, throughput, recovery, and rebalances | Capacity-controlled environments and managed loads |

### 13.1. Consumer unit tests

Test logic with deterministic event fixtures: valid states, duplicates, stale events, missing payloads, wrong versions, and business errors. Real brokers are unnecessary for every branch.

### 13.2. Event pipeline integration tests

Verify the producer writes the event, the broker delivers it, the consumer processes it, and data updates. Use correlation IDs and read-back state to connect the steps.

### 13.3. E2E for representative journeys

Keep a handful of critical flows such as order creation, stock reservation, payment, and confirmation. E2E should validate final states and core invariants without depending on unguaranteed internal ordering across consumers.

### 13.4. Resilience tests for faults and recovery

Inject controlled faults in brokers, consumers, or dependencies; verify retries, DLQs, replays, and convergence. These tests require dedicated environments and load caps to avoid impacting other systems.

## 14. Comprehensive example: order creation and search projection

Suppose when creating an order, Order Service records the order and emits `OrderCreated`. Search Projection consumes the event and updates the search document. The query API reading from the projection may return stale data for a brief window.

### 14.1. Contract to verify

- Order creation API returns `orderId` and confirms the order is recorded per contract.
- Event contains `eventId`, `orderId`, version, and correlation ID.
- Final projection has the exact `orderId`, status, and total amount.
- Projection does not create duplicate documents for the same order.
- If the event is redelivered, the final result remains unchanged.
- Projection converges within the time limit configured for the test environment.

### 14.2. Test scenario

1. Create an order with a test-unique ID.
2. Record correlation ID and event position if the broker supports it.
3. Call the projection read API immediately after creation and accept un-updated status if permitted by the contract.
4. Poll until the projection shows expected status and total amount, with an explicit deadline.
5. Replay the same event or simulate redelivery.
6. Verify only one logical document exists and version has not regressed.
7. Save convergence duration, poll count, and trace.

### 14.3. Pseudocode example

```java
String orderId = UUID.randomUUID().toString();
String correlationId = UUID.randomUUID().toString();

CreateOrderResult created = orderClient.create(
    validOrderRequest(orderId, correlationId));

assertEquals(orderId, created.orderId());

await()
    .atMost(Duration.ofSeconds(8))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        SearchOrderView view = searchClient.find(orderId);
        assertNotNull(view);
        assertEquals("CREATED", view.status());
        assertEquals(expectedTotal, view.total());
        assertEquals(1, searchClient.countByOrderId(orderId));
    });
```

This pseudocode assumes the search API may return missing results during convergence and that the test has query-by-ID access. If the endpoint transiently returns `404`, the helper should treat only “not yet present” as waitable, while failing immediately on authentication errors, schema errors, or non-retryable faults.

### 14.4. Testing duplicate and late events

Resend the same `eventId`, then verify the projection does not increment document counts or repeat side effects. Send an older-version event after a newer version, confirming the projection is not overwritten. If the contract mandates handling event gaps via replay, test that mechanism separately.

### 14.5. Pass/fail criteria

The test passes when the final state is right, invariants are unviolated, duplicates cause no repeated effects, and convergence time stays within bounds. If the deadline expires, the report must capture projection state, offset/lag, consumer status, and traces to determine whether the fault lies in the producer, broker, consumer, or read model.

## 15. Example: payment and stock reservation via saga

Another flow covers stock reservation, payment, and order confirmation. Operations span multiple services without a global transaction.

### 15.1. Invariants

- Never confirm an order if payment is declined.
- Never reserve stock exceeding sellable inventory.
- Never apply a payment authorization twice.
- If payment fails after stock reservation, stock must be released per policy.
- If cancellation occurs before a late payment result arrives, the system must act per compensation rules.

### 15.2. Happy path

- Emit `OrderCreated`.
- Inventory processes and emits `InventoryReserved`.
- Payment processes and emits `PaymentAuthorized`.
- Order updates to `CONFIRMED`.
- Read model converges to confirmed state.

Tests verify individual events or traces by correlation ID, without assuming exact timing between consumers. Final states and invariants serve as the primary oracle.

### 15.3. Failure and compensation path

- Payment declines after inventory reserved stock.
- Order transitions to the appropriate state.
- Saga emits the stock-release command.
- Inventory processes the compensation command, even when redelivered.
- Final projection reflects a failed order and released inventory.

Tests must verify no erroneous state persists beyond the deadline and compensating actions do not repeat to cause drift. If a compensating step fails, the system must enter an investigable or manual-intervention state rather than silently marking the saga complete.

## 16. Measuring convergence lag and setting SLOs

Eventual consistency should be measured by elapsed time from the source event until the target state accurately reflects it.

### 16.1. Defining measurement milestones

Examples:

- Start: timestamp when the event commits to the outbox or broker per contract.
- End: projection updates the corresponding version and queries return the new state.

Do not mix timestamps from clock-skewed machines without calibration. Where possible, use a single clock source or measure elapsed time from the test harness.

### 16.2. Using percentiles instead of averages alone

Measure median, P90, P95, or P99 as needed. Averages can hide a cluster of events delayed by several minutes. Segment by event type, partition, consumer, tenant, and load to locate where lag originates.

### 16.3. Distinguishing test deadlines from operational SLOs

A test deadline is the bound within which a test must conclude in a specific environment and scenario. An SLO is a service target under defined operational conditions. The two values relate yet need not match identically. Do not use a single isolated test to claim a long-term SLO is met.

### 16.4. Tracking supporting metrics

- Consumer lag or backlog depth.
- Per-message processing time.
- Retry rate and attempt count.
- DLQ message count.
- Handler error rate.
- Outbox-to-broker latency.
- Broker-to-projection latency.
- Projection records pending update.

These metrics distinguish whether latency stems from producers, brokers, consumers, or read models.

## 17. Common test design mistakes

### 17.1. Fixed sleep followed by a single read

A brief sleep may fall short in CI; a long sleep slows the suite and still fails to guarantee convergence. Poll a predicate with a deadline and timeout diagnostics.

### 17.2. Asserting only the producer response

HTTP 202 or an accepted response proves only that the request was accepted per contract. It does not prove consumers processed it or projections converged.

### 17.3. Waiting for a state without checking invariants

A projection might reach `CONFIRMED` yet create two transactions. Verify final states alongside counts, totals, and side effects.

### 17.4. Assuming global ordering

Tests become flaky if they expect events in an order the broker does not promise. Identify ordering keys and check versions/sequences within contract scope.

### 17.5. Skipping redelivery tests

Tests sending each event only once miss idempotency defects. Create duplicate scenarios and crashes at ack/commit boundaries.

### 17.6. Treating exactly-once as cross-system guarantee

Broker semantics do not automatically ensure emails, payments, databases, and partner APIs execute once. Test idempotency at each side-effect boundary.

### 17.7. Polling that ignores all errors

If a helper swallows all exceptions, auth or schema bugs can get disguised as timeouts. Retry only classified transient errors.

### 17.8. Sharing data and consumer groups

Tests may read stale messages or shift another test's offsets. Isolate IDs, groups, topics/namespaces, and data per run.

### 17.9. Failing to capture evidence on timeout

Simply reporting “eventual consistency timeout” is insufficient for diagnosis. Preserve current state, event IDs, offsets, consumer lag, poll counts, and traces.

### 17.10. Using one E2E test for every failure mode

E2E struggles to reproduce exact duplicates, out-of-order arrivals, or ack-boundary crashes reliably. Use unit/component/integration tests to control individual cases, keeping E2E for representative flows.

## 18. Workflow for building and running eventual consistency tests

1. **Describe event flows:** producers, brokers, consumers, databases, projections, and dependencies.
2. **Define consistency contracts:** which boundaries are strong, eventual, read-your-writes, or causal.
3. **Define invariants:** conditions that must never occur in any state.
4. **Define final states:** convergence predicates and target versions/sequences.
5. **Set time bounds:** grounded in SLOs, load, and environment.
6. **Design layered tests:** unit, component, contract, integration, E2E, and resilience.
7. **Isolate data:** dedicated IDs, correlations, consumer groups, and namespaces.
8. **Create normal and fault scenarios:** duplicates, out-of-order, retries, crashes, backlogs, and unavailable dependencies.
9. **Execute with deadline-bounded polling:** avoid arbitrary sleeps or catching all exceptions.
10. **Collect evidence:** events, offsets, data states, traces, lag, and attempt counts.
11. **Classify outcomes:** PASS, FAIL, BLOCKED, or INCONCLUSIVE based on evidence.
12. **Evaluate trends:** measure propagation lag, retry rates, DLQs, and recovery capability.
13. **Update contracts and tests:** whenever event schemas, consumers, or SLOs change.

## 19. Review checklist for verifying event-driven systems

Before finalizing an eventual consistency test suite, verify:

- [ ] Producers, brokers, consumers, and read models are clearly identified.
- [ ] Consistency boundaries and delivery guarantees are documented.
- [ ] Safety invariants and liveness conditions are defined.
- [ ] Final states and convergence predicates are observable.
- [ ] Deadlines are requirement-based and provide diagnostic timeout messages.
- [ ] Tests use bounded polling instead of fixed sleeps.
- [ ] Non-retryable errors are not masked by helpers.
- [ ] Event IDs, correlation IDs, and sequences/versions are verified.
- [ ] Duplicate delivery and idempotency are validated.
- [ ] Ordering, late events, and stale versions are tested per contract.
- [ ] Outbox/inbox, ack/offsets, and mid-step failure points are tested.
- [ ] Retries, backoff, DLQs, replay, and consumer recovery are tested.
- [ ] Projections converge accurately without being overwritten by stale events.
- [ ] Sagas and compensating actions are verified on both happy and failure paths.
- [ ] Data, consumer groups, and namespaces are isolated.
- [ ] Tests preserve events, state, offsets, lag, and traces upon failure.
- [ ] Convergence lag is measured by percentiles under appropriate load.
- [ ] Results distinguish product, broker, consumer, environment, and test defects.

## 20. Conclusion

Verifying event-driven systems with eventual consistency requires teams to specify explicitly which transient discrepancies are permitted and which final state must eventually hold. Tests need to check safety invariants throughout execution, liveness conditions, and convergence predicates within justified deadlines. Conditional polling with deadlines yields stable tests and richer diagnostics than sleeping a fixed interval before a single read.

A complete strategy spans the event pipeline, redeliveries, idempotency, ordering, outbox/inbox, projections, retries, DLQs, sagas, and consumer recovery. Each test layer proves part of the contract; real brokers and integration environments should be used where infrastructure semantics matter. When data is isolated, states are observable, and convergence lag is measured, teams can verify not only that the system eventually produces the right outcome, but also that it upholds invariants and recovers cleanly under failure.
