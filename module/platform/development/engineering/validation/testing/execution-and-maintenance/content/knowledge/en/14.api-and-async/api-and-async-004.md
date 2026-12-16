# Testing Events, Message Queues, and Background Processing

Many APIs do not complete all work within a single request. When a user places an order, the system may save the order, emit an event, and leave workers to send email, deduct inventory, or generate an invoice in the background. The initial request might return `202 Accepted` or a business result before background tasks finish. Therefore, tests that inspect only the HTTP response are often insufficient to confirm the entire flow worked properly.

**Testing events and asynchronous processing** verifies that events/messages are created properly, delivered to the right destination, processed by consumers per contract, and produce the expected final state within a defined deadline. Testing must account for messages arriving late, being redelivered, duplicated, out of order, or routed to a dead-letter queue. A reliable test must control data, message identifiers, wait times, broker states, and evidence at each step.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, this covers operating tests from environment and data preparation through execution, evidence collection, failure analysis, and CI/CD suite maintenance. Tests must remain reproducible when workers run slowly or when brokers redeliver messages; never rely on a fixed wait and guess that background work is done.

## 1. Distinguish synchronous requests, events, commands, and messages

These concepts often coexist in the same system, yet they are not synonymous:

- **Synchronous request:** the caller sends a request and waits for a response in the same communication flow, such as an HTTP request/response.
- **Event:** information indicating that something has happened, typically expressed in the past tense, such as `OrderPlaced` or `PaymentAuthorized`. An event describes a fact rather than necessarily requiring a consumer to take a specific action.
- **Command:** a request for a component to perform work, such as `ReserveInventory` or `SendReceipt`. A command typically has one responsible consumer.
- **Message:** the unit of data transmitted over a broker or communication channel. A message may carry an event, a command, or another form of payload.
- **Background job/task:** work executed outside the initial request, usually by a worker, scheduler, or job runner.

Order placement flow example:

```mermaid
flowchart TD
    A[Client sends POST /orders] --> B[Order API validates and persists order]
    B --> C[Returns 202 or 201 response per contract]
    B --> D[Emits OrderPlaced]
    D --> E[Message broker]
    E --> F[Inventory consumer]
    E --> G[Notification consumer]
    F --> H[Updates reservation]
    G --> I[Sends email via email sink]
    H --> J[Observable final state]
    I --> J
```

In practice, each consumer may run independently and finish at different times. Tests must determine precisely what the initial response commits to and which parts complete only after consumers finish processing.

## 2. Define the contract for asynchronous flows

Before writing tests, clarify the parts of the contract:

1. **Emission condition:** which action or state creates the event/command?
2. **Identifiers:** which `message_id`, `event_id`, `correlation_id`, or `causation_id` does the message carry?
3. **Destination:** which topic, queue, routing key, subscription, or consumer group receives the message?
4. **Schema:** what are the required fields, data types, version, timestamps, and compatibility rules?
5. **Delivery behavior:** can the system redeliver, can consumers receive duplicates, and within what scope is ordering guaranteed?
6. **Processing result:** what state, record, or side effect must the consumer produce?
7. **Time expectation:** within what deadline must results appear, and from which milestone is it measured?
8. **Failure behavior:** are errors retried, moved to a DLQ, ignored, or escalated for intervention?
9. **Observability:** which logs, traces, metrics, and states connect producer to consumer?
10. **Cleanup:** how are messages, subscriptions, queues, data, and test resources reclaimed?

If requirements only state "send email after creating an order" without specifying deadlines, retry conditions, or observable final states, clarify whatever affects test verdicts. Do not invent a timeout or retry count and treat it as a product requirement.

## 3. Verify events are emitted properly

The producer is the component that constructs and sends events/messages. Producer tests typically verify that a business action generates the right message with required content and metadata.

Checks to include:

- Right event type or command type.
- Right entity ID and related business key.
- Payload contains all required fields, data types, and accurate values.
- Unique `event_id` or `message_id` per contract.
- `correlation_id` links back to request/run; `causation_id` is meaningful if the event chain uses it.
- Event version/schema version is attached accurately.
- Timestamp has an explicit timezone/format and is not used as a substitute for a unique identifier.
- Right routing key, topic, queue, or partition key.
- Events are emitted only when business conditions are satisfied.
- No event is emitted when the business transaction fails, if the contract requires atomicity.

Do not merely check that "there is a message in the queue." The queue may hold messages from previous test runs or other consumers. Filter by `correlation_id`, entity ID, or a unique test identifier while verifying message contents.

## 4. Transactional outbox and database-to-broker consistency

A common defect occurs when an application writes to the database successfully but fails to publish an event, or publishes the event and then rolls back the database transaction. Business state and emitted messages fall out of sync.

**Transactional outbox** is a common design pattern: within the same database transaction, the application writes the business change and an outbox record. A separate publisher reads the outbox, sends messages to the broker, and then marks them published. This ensures saving business changes and recording the intent to emit an event commit together.

Tests should check:

- When the business transaction commits, the corresponding outbox record exists.
- When the transaction rolls back, no outbox record exists for uncommitted changes.
- The publisher reads and emits the right payload, routing key, and metadata.
- If the publisher sends successfully but crashes before marking the outbox published, re-running may publish duplicates; consumers must handle this safely per idempotency policy.
- Outbox records are marked, retried, or retained according to retention policy.

Do not assume an outbox guarantees the broker receives a message exactly once. Publishers can resend in certain failure scenarios; outbox solves consistency between data transactions and emission intent, while duplicate handling must still be designed.

## 5. Verify consumers process messages properly

A consumer receives messages and performs business actions. Consumer tests must verify both the outcome and message acknowledgement rules (acknowledgement/offset commit) appropriate to the broker.

For example, with `OrderPlaced`, an inventory consumer may:

1. Read `order_id` and the item list.
2. Validate data and processing permissions.
3. Create reservations for each item.
4. Persist processing status linked to `event_id`.
5. Acknowledge the message or commit the offset after processing per policy.

Expected results should specify final conditions: reservation exists, reserved quantities match, order/reservation state is updated, and the message is acknowledged at the right time. Checking only that the consumer threw no exceptions is insufficient if business data was not persisted.

For consumers with side effects, tests should cover both success and failure paths. When side effects reside in external systems, use fakes/mocks for logic tests and a suite of integration tests with real dependencies to verify communication.

## 6. Delivery semantics: at-most-once, at-least-once, and exactly-once

Message brokers and consumers offer varying delivery guarantees. Understand guarantees within the specific scope of the broker, producer, consumer, and transactions.

| Semantics | General Meaning | Risks to Test |
|---|---|---|
| At-most-once | Messages are delivered/processed at most once per configured mechanism; may be lost if failures happen at bad moments. | Verify whether message loss is acceptable and how the system handles missing events. |
| At-least-once | Messages are redelivered until the broker records acknowledgement per policy; consumers may receive duplicates. | Verify consumers are idempotent and side effects are not duplicated. |
| Exactly-once | Some brokers support exactly-once semantics within specific transaction/processing scopes. | Verify the exact boundary of guarantees; do not extrapolate to end-to-end exactly-once across external systems. |

"Exactly once" usually has boundaries. For instance, a broker may guarantee certain read/write operations within its own transactions, but if a consumer calls a payment provider or sends email outside that transaction, external side effects can still repeat. Read the semantics of the exact technology and design idempotency for side effects.

In many distributed systems, at-least-once combined with idempotent consumers is a practical choice. Tests should intentionally deliver the same message multiple times and verify final states do not duplicate.

## 7. Idempotency and handling duplicate messages

An idempotent consumer can process the same message multiple times without producing extra unintended business effects. It can use `event_id`, `message_id`, an idempotency key, or an appropriate business key to recognize completed executions.

Scenarios to test:

- The same message delivered twice sequentially.
- The same message processed concurrently by two consumer instances.
- Consumer persisted data but stopped before ack; message is redelivered.
- Publisher retry creates a new message with the same business intent but a different ID.
- Two different events simultaneously affect one business entity.

Not every message with an identical payload is a duplicate. Determine the idempotency key per contract. Use `message_id` when the publisher keeps IDs stable across retries; use a business key when guarding against repeating a specific business operation; or store both processed IDs and business state.

Deduplication table example:

```sql
CREATE TABLE processed_messages (
    consumer_name TEXT NOT NULL,
    message_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
```

The primary key prevents one consumer from recording the same `message_id` twice. In practice, recording processed status and updating business data must sit in the same transaction if both share a database; otherwise a failure window exists between the two operations. Tests should simulate crashes/retries at that boundary.

## 8. Ordering, partitions, and consumer contention

Not every broker guarantees global ordering. Some systems preserve order only within a partition, queue, or routing key; multiple consumers or partitions can process in parallel.

Example of an order emitting three events:

```text
OrderCreated -> PaymentAuthorized -> OrderConfirmed
```

If `OrderConfirmed` arrives before `PaymentAuthorized`, the consumer may reject, buffer, retry, or process by version/state. Tests must verify the designed policy.

Cases to check:

- Two events for the same entity have monotonically increasing sequence/version.
- Messages sharing a partition/key are processed in the broker's committed order.
- Messages in different partitions can process concurrently without breaking business invariants.
- A consumer receives an older event after a newer event without overwriting newer state.
- Two workers updating one entity simultaneously use optimistic locking, version checks, or appropriate serialization.
- Rebalancing/reconnecting does not drop or misprocess messages per broker semantics.

Do not assume ordering across different queues/topics or across two independent consumers. If ordering is a business requirement, there must be a sequence number, aggregate version, or defined ordering mechanism.

## 9. Retry, backoff, and dead-letter queues

Consumers can retry on transient errors such as timeouts, rate limits, or unavailable dependencies. After the allowed number of retries or time window, messages can move to a **dead-letter queue (DLQ)** for investigation or manual handling.

Tests must distinguish:

- **Transient failure:** a temporary recoverable error, typically retried.
- **Permanent/business failure:** invalid data or rule violation; repeated retries will not help.
- **Poison message:** a message that consistently crashes or fails the consumer due to abnormal payload/schema/conditions.
- **Retry exhausted:** configured retry count or retry window has been exceeded.
- **DLQ routing:** the message is moved to the right DLQ with cause and source metadata.

Properties to verify:

- Retry count and backoff match configuration.
- Jitter is present if policy requires avoiding synchronized consumer retries.
- Which errors are retried versus routed straight to DLQ.
- Whether original message, headers, and correlation ID are preserved or linked.
- Whether consumers ack/nack/reject at the right time.
- Whether DLQs can be observed, replayed, and cleaned up per policy.
- Replays do not create duplicate side effects; idempotency still holds.

Do not write tests with long `sleep` calls to measure backoff. Use a fake clock/scheduler in unit tests when appropriate, or configure short retry intervals in a broker test environment for integration checks.

## 10. Eventual consistency and waiting for results

In asynchronous systems, the initial request can complete before consumers update the final state. This is **eventual consistency**: components may temporarily observe different states, yet per contract the system converges once processing completes.

Tests must define:

- Measurement start point: on API response success, outbox commit, or broker receipt?
- Completion condition: DB state, reservation record, downstream event, or callback?
- Timeout: how long before it is considered overdue?
- Poll interval/backoff: how frequently to recheck?
- Outcome upon timeout: fail, blocked, or inconclusive depending on test type and infrastructure status?

Do not demand final state immediately after an HTTP response if the contract permits background processing. Conversely, do not use eventual consistency as an excuse to wait forever. Timeouts must be finite and grounded in SLOs, acceptance criteria, or agreed test configurations.

## 11. Conditional polling instead of fixed sleeps

A common yet flaky pattern is:

```java
Thread.sleep(5000);
assertEquals("CONFIRMED", orderRepository.findStatus(orderId));
```

If the worker finishes in 500 ms, the test wastes time. If the worker takes 6 seconds, the test fails even though the system eventually succeeds. Fixed sleeps do not verify completion conditions.

Instead, poll the condition repeatedly with a finite timeout:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertEquals("CONFIRMED", orderRepository.findStatus(orderId))
    );
```

This example uses Awaitility in Java; declare the corresponding test dependency. A 10-second timeout and 200 ms interval are illustrative values and must be tuned to the contract and environment. On timeout, save the final state, poll count, and correlation ID for investigation.

Polling should read an authoritative state source. If reading a replica with lag or a cache, account for the consistency of that observation source itself. Do not poll with broad queries that might mistakenly return results from another test run.

## 12. Deterministic consumer testing

To keep tests reproducible, control message inputs and initial states:

1. Create a dedicated queue/topic or namespace for the test.
2. Start the consumer with known configuration.
3. Seed the database and required dependencies.
4. Send messages with deterministic IDs, correlation IDs, and payloads.
5. Wait for terminal processing conditions via time-bounded polling.
6. Verify data, side effects, and acknowledgements per contract.
7. Collect logs/traces and message metadata.
8. Stop the consumer, drain/clean up the queue, and delete test-owned data.

If tests must verify concurrency, generate multiple messages with distinct business keys and use barriers/latches to synchronize start timing. Do not use `sleep` hoping two consumers run simultaneously; synchronizing with observable signals keeps tests stable.

## 13. Test doubles, mock brokers, and real brokers

Not every test needs to spin up a real broker. Choose tools based on the goal:

| Testing Approach | Suitable for Verifying | Insufficient to Prove |
|---|---|---|
| Stub/mock publisher in unit tests | Service creates the right event object and calls publisher with accurate metadata | Broker actually receives, stores, or delivers messages |
| Fake queue/in-memory channel | Consumer logic on known messages and simple states | Broker delivery semantics, persistence, partitions, acks, and networking |
| Mock broker/service virtualization | Client protocol, mapping, error handling, and modeled scenarios | Full behavior of a real broker outside modeled aspects |
| Real broker in container/test environment | Serialization, publish/consume, acks, routing, persistence, and partial concurrency behavior | Large-scale production behavior or differing infrastructure configurations |
| Broker/provider in integration environment | Connectivity, auth, policies, quotas, and coordination with real systems | All failure modes or full production load capacity |

A test suite typically uses mocks/fakes for logic and real brokers for integration tests. If a broker is a core component or tests need to verify acks, redelivery, partitions, or transactions, include tests against an appropriate broker implementation.

## 14. Testing with real brokers in test environments

Brokers can be started via containers or isolated shared integration environments. Tests must control broker versions, configuration, and lifecycles.

Preparation checklist:

- Broker version and protocol compatibility are pinned.
- Topics/queues, exchanges, bindings, subscriptions, or consumer groups are isolated.
- Credentials and permissions allow operations only within the test namespace.
- Consumer readiness is confirmed before sending messages.
- Offset/ack states start at deterministic positions.
- Retention, visibility timeouts, prefetch, and retry policies are configured per test goals.
- Clock, timezone, and timestamp behaviors are understood.
- Cleanup stops consumers and deletes run-owned topics/queues or resources.

Do not let multiple tests share one queue under the same consumer group if each needs to receive the same messages independently. Within a consumer group, messages are distributed across consumers; each test might receive only a subset. Use separate groups/queues per test or explicitly design which test verifies load distribution.

## 15. Testing acknowledgement and commits

Acknowledgement signals to the broker that a message has been handled under the corresponding mechanism. Ack semantics vary across brokers:

- Some queue brokers use ack/nack/reject per delivery.
- Some log brokers use offset commits per partition.
- Some systems support transactions across consume and produce within broker boundaries.

Tests must pinpoint acknowledgement timing:

- Acking before processing finishes can lose messages if the consumer crashes afterward.
- Acking after side effects complete can lead to redelivery if the consumer crashes before ack; consumers must be idempotent.
- Committing offsets too early can skip unprocessed messages.
- Batch commits can mark earlier messages complete together, depending on broker and client.

Do not apply the same ack assumptions across all technologies. Tests must reflect the exact client library and broker semantics in use, and simulate crashes at the processing/ack boundary when risks are significant.

## 16. Testing errors and poison messages

Invalid messages can cause consumers to crash repeatedly or stall a partition/queue. Define policies for unsupported schemas, missing fields, oversized payloads, or violated business rules.

Useful tests:

- Missing required fields or wrong data types.
- Schema version newer than the consumer supports.
- Unparseable payload or invalid encoding.
- Message exceeding size limits.
- Reference to a non-existent entity.
- Business state disallowing the transition.
- External dependency failing temporarily and then recovering.

Expected outcomes may be rejection, DLQ routing, error logging with correlation ID, or recording a failed processing state. Do not check only that the consumer didn't crash; verify the message is not retried endlessly and valid messages continue processing per broker semantics.

## 17. Schema evolution and event compatibility

Events often persist or circulate longer than a single service release lifecycle. Producers and consumers may deploy at different times, so schemas require compatibility rules.

Tests should check:

- Do new fields have defaults or optionality per rules?
- Do older consumers safely ignore unknown fields?
- Do removed/retyped fields break currently deployed consumers?
- How are schema versions attached and validated?
- Can historical replayed events still be handled by new consumers?
- How do consumers handle unsupported event versions?

Do not use a single event fixture to represent all versions. Store versioned sample payloads, tag schema/contract versions, and run compatibility tests whenever producers or consumers change.

## 18. Correlation IDs, traces, and end-to-end evidence

An asynchronous flow can span multiple processes and take seconds or longer. Evidence must link the initial request to messages and consumer outcomes.

Useful metadata:

- `run_id`: test run or pipeline job.
- `test_id`: test case that generated the message.
- `correlation_id`: links messages/operations within one business flow.
- `message_id`/`event_id`: identifies the specific message.
- `causation_id`: message or command that caused the current event if modeled.
- `aggregate_id` and `aggregate_version`: entity and version of business state.
- `trace_id`/span context: links traces across producer, broker, and consumer.
- `consumer_name`, attempt/retry count, partition/offset, or delivery tag depending on broker.

When a test times out, there must be enough metadata to tell whether the message was published, received by the consumer, where processing failed, and whether ack/commit occurred. Never log sensitive payloads, credentials, tokens, or real personal data. Store redacted payloads or hashes for fields that do not need display.

## 19. Analyzing failing asynchronous tests

When a test misses its expected result, categorize by stage rather than immediately blaming the consumer:

| Observation | Investigation Direction |
|---|---|
| API returns error before event creation | Request validation, transaction, producer, or outbox setup. |
| API succeeds but no outbox record exists | Transaction boundary, event condition, or outbox write failure. |
| Outbox has record but broker lacks message | Publisher, connection, routing, credentials, or retries. |
| Broker has message but consumer receives nothing | Subscription/binding, consumer group, offset, filter, or readiness. |
| Consumer receives message but creates no final state | Payload/schema, business validation, dependency, or exception. |
| Message redelivered repeatedly | Ack/commit timing, crashes, timeouts, retries, or non-idempotent consumer. |
| Message moved to DLQ | Retry policy, poison message, schema incompatibility, or permanent error. |
| Final state is right yet test still times out | Polling query, replica lag, wrong correlation ID, or overly strict assertion. |
| Test fails only when running in parallel | Shared queue/group, duplicate data, consumer contention, or cross-cleanup. |

Collect timestamps at milestones: request, outbox commit, publish, broker receipt, consumer start, processing complete, and ack/commit. Comparing segment latencies helps locate bottlenecks instead of blindly increasing timeouts.

## 20. Designing timeouts and retries in tests

Test timeouts and application retries are two distinct concepts:

- **Application retry** is product behavior when dependencies or background processing fail.
- **Test polling timeout** is the wait limit for the test to observe final conditions.
- **Test retry/rerun** is the framework re-executing a test after failure; it should not be used to mask asynchronous defects.

Set timeouts based on contract and environment. If the system has an SLO for event processing within a window, tests can evaluate percentiles or thresholds matching goals. If CI integration tests run slower than local ones, measure actual latency distributions and distinguish environment overload from functional bugs.

Do not retry failed assertions repeatedly if doing so creates new side effects. For command-sending tests, use idempotency keys or fresh data per attempt. When a test times out, record final state and preserve evidence before cleanup.

## 21. Cleaning up queues, consumers, and test data

Shared queues/topics can hold messages from previous runs and cause subsequent tests to pick up wrong items. Cleanup must rely on namespaces and ownership, never wiping an entire shared queue while other workers remain active.

Suggested sequence:

1. Stop emitting new messages for the test.
2. Wait for consumers to finish or stop within a defined timeout.
3. Collect logs, traces, offset/delivery metadata, and DLQ status.
4. Confirm no consumer instances belonging to the run remain.
5. Drain or delete run-owned queues/topics/subscriptions if permitted.
6. Delete test-owned database/outbox records and side effects.
7. Verify resource inventory and record cleanup status.

With brokers using shared topics/partitions, deleting topics after every test may not be feasible. Instead, isolate via dedicated consumer groups, offsets, correlation IDs, and retention/cleanup policies. Never reset offsets of a shared group serving other tests.

## 22. End-to-end example: verifying OrderPlaced and inventory reservation

Suppose the order creation API persists data and emits `OrderPlaced`; the inventory consumer creates reservations asynchronously.

**Preconditions**

- Dedicated tenant and database namespace for the test.
- Test topic/queue or consumer group is ready.
- Consumer is running on a known version.
- Unique correlation ID for the test.
- Product has sufficient stock per fixture.

**Execution**

1. Send `POST /orders` with correlation ID and deterministic product data.
2. Verify response per API contract; do not assume reservation finished if response only confirms request receipt.
3. Verify outbox record or published message has the right `order_id`, `event_id`, version, and correlation ID.
4. Poll reservation state by `order_id` and correlation ID with a finite timeout.
5. Verify reserved quantity matches, available stock updates per rules, and no duplicate reservation exists.
6. Resend the same message ID in a dedicated idempotency test; verify side effects do not duplicate.
7. Collect logs/traces and message metadata.
8. Stop consumer, clean up queues/groups, and delete test data.

**Variations to include**

- Consumer processes successfully.
- Message is redelivered after consumer processing but before ack.
- Inventory dependency times out and then recovers.
- Schema-invalid payload moves to DLQ per policy.
- Old event arrives after new event without overwriting newer state.
- Consumer is unavailable when producer publishes; system handles per durability/retry contract.

This example tests producer, broker, and consumer together. Using only a mock publisher verifies `OrderService` creates the right event, but does not verify consumers or brokers. Split into clearly scoped tests and include at least one integration test with an appropriate broker.

## 23. Anti-patterns to avoid

- **Using fixed sleeps to wait for consumers:** creates slow tests that become flaky when processing time varies.
- **Checking HTTP responses only:** misses unpublished events or incomplete consumer work.
- **Reading messages without filtering by correlation ID:** risks consuming messages from other test runs.
- **Assuming messages are delivered once only:** consumers may receive redeliveries under delivery semantics.
- **Skipping idempotency checks:** duplicate messages generate duplicate records or side effects.
- **Assuming broker exactly-once protects external side effects:** emails/payments/API calls can still repeat.
- **Skipping ack/offset checks:** messages may be lost or redelivered unintentionally.
- **Assuming global ordering:** distinct partitions/queues/consumers can execute concurrently.
- **Retrying every exception:** business errors or poison messages may retry forever.
- **Ignoring DLQs:** failed messages accumulate without evidence or handling procedures.
- **Sharing queues/groups across independent tests:** tests compete for messages and corrupt each other's offsets.
- **Cleaning up before collecting evidence:** loses messages or logs needed for investigation.
- **Rerunning tests to hide async failures:** may generate extra requests/messages and skew data.
- **Not versioning event fixtures:** stale fixtures stop representing active schemas.

## 24. Checklist for testing events and background processing

**Contracts and data**

- [ ] Events/commands, producer, broker, destination, and consumer are identified.
- [ ] Expected results, schema versions, and delivery semantics are clear.
- [ ] Messages carry appropriate IDs, correlation IDs, and business keys.
- [ ] Test data and namespaces are isolated per run/worker.

**Producer and broker**

- [ ] Producer emits the right message type, payload, routing key, and metadata.
- [ ] Transaction/outbox behavior is tested where present.
- [ ] Broker version, topics/queues, subscriptions, and permissions are ready.
- [ ] Ack/offset, retention, partitions, and ordering are understood for the actual broker.

**Consumer and consistency**

- [ ] Consumer creates the expected state and side effects.
- [ ] Duplicate messages are handled idempotently.
- [ ] Retry/backoff and transient/permanent error classification are accurate.
- [ ] Poison messages are handled; DLQs have evidence and replay procedures.
- [ ] Eventual consistency is checked using time-bounded conditional polling.
- [ ] Ordering and concurrency are verified within the actual guarantee scope.

**Evidence and cleanup**

- [ ] Run/test/correlation/message/trace IDs and milestone timestamps are recorded.
- [ ] Reports distinguish producer failures, broker failures, consumer failures, and observation timeouts.
- [ ] Logs/payloads have secrets and sensitive data redacted.
- [ ] Evidence is collected before cleanup.
- [ ] Consumers, subscriptions, queues, and test data are cleaned up by owner.
- [ ] Repeated and parallel runs exist to detect state leakage/flakiness.

Testing events and background processing must verify the full contract from message emission through final state while accounting for redeliveries, duplicates, ordering, retries, and eventual consistency. Use test doubles for fast logic checks, real brokers to verify essential semantics, time-bounded polling to await results, and correlation metadata for traceability. When test data, consumers, and queues are isolated per run, results remain stable and actionable in CI/CD.