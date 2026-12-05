# Testing Checklist

Testing application events must verify the entire path of an event: the publisher creates the right event, the transaction completes at the right time, the module's listener receives and processes it properly, publications are tracked and recovered on failure, and the adapter/broker preserves the contract when events leave the application. A test that only checks whether the publish method was called is not enough to prove an event flow is reliable.

The checklist in this lesson helps plan testing by layer and by risk. It can be used when building a new module, changing an event contract, upgrading Spring Modulith, or preparing for a production release. Each item should be selected based on the actual architecture; not every system needs a broker, outbox, saga, or schema registry.

## 1. Define Testing Scope and Objectives

Before writing tests, identify the event flow to protect:

- Which module emits the event?
- What are the event type and payload contract?
- Which listeners receive the event?
- Do listeners run synchronously, after commit, or asynchronously?
- Does the event pass through the Event Publication Registry, outbox, or broker?
- Which side effects must occur?
- Are there ordering, idempotency, or eventual consistency requirements?
- What are the expected processing SLA and recovery time?

Sketch a concrete path rather than testing a vague notion like "events work." For example:

~~~text
PlaceOrder
    |
    v
Order module transaction
    |
    | commit
    v
OrderPlaced
    |
    +--> Inventory listener --> InventoryReserved
    |
    +--> Notification listener --> email request
    |
    +--> Outbox adapter --> broker --> external consumer
~~~

Each branch has its own semantics and failure points. Tests need to prove the exact responsibility of each branch, avoiding one huge end-to-end test that makes failures hard to pinpoint.

A test objective should describe observable behavior, for example: "When Order commits, the Inventory listener receives OrderPlaced effectively once in terms of side effects and a reservation is created for the matching orderId." Avoid vague objectives like "check that the event runs."

## 2. Event Contract Checklist

An event is a communication contract between publisher and consumer. Verify both the structure and the meaning of the payload.

- [ ] The event name describes a business occurrence that already happened, not a command asking the consumer to act.
- [ ] The event type is stable and exposed in an appropriate package/API.
- [ ] The payload contains only data needed by consumers.
- [ ] JPA entities, lazy proxies, or internal object graphs are not placed into events.
- [ ] Fields have clear data types, units, timezones, and semantics.
- [ ] Required fields are not null or missing.
- [ ] Null, missing, and empty values are distinguished per the contract.
- [ ] Event ID, correlation ID, causation ID, or aggregate version are added when the use case needs them.
- [ ] Consumers handle unknown fields or unknown enums according to an agreed policy.
- [ ] Schema versions are checked if payloads persist across deployments or travel through a broker.

Contract tests should use payload fixtures independent of the producer class so both sides do not accidentally change simultaneously while tests still stay green. For internal events built and deployed together, compile-time checks and module integration tests can suffice; for integration events over a broker, more explicit contract tests should exist.

## 3. Publisher Checklist

The publisher is responsible for emitting the right event at the right time, with data reflecting an established business outcome.

- [ ] The event is published only when the corresponding business condition is met.
- [ ] The payload is populated from validated business outcomes.
- [ ] IDs and metadata are generated or propagated consistently.
- [ ] Events are not emitted when validation fails.
- [ ] Events are not emitted if the source transaction rolls back when the contract requires post-commit publishing.
- [ ] A single business operation does not accidentally publish the event twice.
- [ ] Error branches do not allow events to describe an uncommitted state.
- [ ] Publisher changes remain compatible with existing listeners or have a migration plan.

Example testing a publisher by calling an application service:

~~~java
@Test
void publishesOrderPlacedAfterOrderCreation() {
    UUID orderId = UUID.randomUUID();
    PlaceOrderCommand command = validCommand();

    orderManagement.placeOrder(command);

    // Assert the event is published and contains the corresponding data.
}
~~~

If using Spring Modulith `Scenario`, you can use `stimulate` to invoke a public component and await the expected event. If the goal is solely testing pure mapping, a dedicated mapper unit test is faster and easier to diagnose.

Do not only verify that a mock `ApplicationEventPublisher` was called. At least one test at the Spring context/module level is needed to prove the event is dispatched to a real listener.

## 4. Listener Checklist

The listener is where the receiving module executes its reaction. Test both the business logic and how the listener participates in transactions.

- [ ] The listener is registered in the `ApplicationContext`.
- [ ] The listener receives the expected event type.
- [ ] The listener lives in the module that owns the handling behavior.
- [ ] The listener calls its own module's application service instead of directly manipulating another module's data.
- [ ] The payload is validated before use.
- [ ] Side effects match the corresponding event and aggregate.
- [ ] The listener does not perform extra actions outside the contract.
- [ ] Exceptions are propagated or classified per retry policy, not silently swallowed.
- [ ] The listener handles duplicates according to the idempotency policy.
- [ ] Logs and metrics identify the listener, event type, and outcome.

For listeners with multiple business branches, write unit tests for each branch and a module integration test for real wiring. Mock dependencies outside the module when the test's goal is not testing integration with them.

## 5. Transaction Phase Checklist

Transactions are easy to test incorrectly because test frameworks can automatically start a transaction and roll it back after the test.

- [ ] Identify whether the listener is synchronous, AFTER_COMMIT, BEFORE_COMMIT, or asynchronous.
- [ ] Tests create transactions following the same call path as production.
- [ ] A test proves AFTER_COMMIT listeners run only after commit.
- [ ] A test proves rollbacks do not trigger AFTER_COMMIT listeners.
- [ ] A test covers the publisher running outside a transaction if the application permits it.
- [ ] Verify `fallbackExecution` if intentionally enabled.
- [ ] Listeners writing data use an appropriate transaction manager.
- [ ] Do not assume multiple datasources commit atomically automatically.
- [ ] Tests distinguish exceptions before commit from exceptions after commit.
- [ ] Test data cleanup follows actual transaction boundaries.

For `@TransactionalEventListener`, a test method annotated with `@Transactional` that rolls back by default can prevent `AFTER_COMMIT` from running. Commit the stimulus transaction for real or use appropriate transaction-control utilities.

For `@ApplicationModuleListener`, verify the listener is triggered according to post-commit semantics and runs in its own transaction. Do not assert immediately after the publisher returns if the listener is asynchronous.

## 6. Module Boundary Testing Checklist

Spring Modulith helps verify module structure and inter-module communication through exposed APIs.

- [ ] Tests are placed in the appropriate module package.
- [ ] Bootstrap scope loads only the modules needed for the test goal.
- [ ] Publisher modules depend only on public APIs of other modules.
- [ ] Listeners belong to the receiving module and do not expose internal implementations.
- [ ] Event classes reside in packages that consumers are permitted to depend on.
- [ ] No circular dependencies exist between modules.
- [ ] `ApplicationModuleTest` verifies wiring for the relevant modules.
- [ ] Module verification detects dependency violations when structure changes.
- [ ] Tests do not load the entire application when testing only one module and its direct dependencies suffices.

Choose a bootstrap mode matching the goal. Isolated module tests can run with a narrow scope; tests of communication between two modules need the involved modules loaded. Bootstrapping the entire application for every test slows tests down and can hide unclear dependencies.

## 7. Scenario and Asynchronous Expectation Checklist

For asynchronous events, `Scenario` helps wait for outcomes based on conditions instead of fixed sleeps.

- [ ] Stimulus uses `publish` when testing a listener reacting to an incoming event.
- [ ] Stimulus uses `stimulate` when testing a service emitting an event after a business action.
- [ ] The expected event has the right type.
- [ ] Matching predicates filter by a stable ID such as `orderId` or `eventId`.
- [ ] Assertions check payload fields and key invariants.
- [ ] Timeouts are finite and appropriate for the test environment.
- [ ] Negative expectations are used only when absence is part of the contract under test.
- [ ] State-change expectations are used when final state matters more than intermediate events.
- [ ] Cleanup runs even when expectations fail.
- [ ] Tests do not depend on the execution order of other tests.

Example:

~~~java
@Test
void publishesInventoryReserved(Scenario scenario) {
    UUID orderId = UUID.randomUUID();

    scenario.publish(new OrderPlaced(orderId))
            .andWaitForEventOfType(InventoryReserved.class)
            .matching(event -> event.orderId().equals(orderId))
            .toArriveAndVerify(event -> {
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.reservationId()).isNotNull();
            });
}
~~~

Method names and `Scenario` overloads may vary across Spring Modulith versions. Use the API matching your project's dependency version. Do not replace `Scenario` with `Thread.sleep`, because sleeping does not prove the condition occurred and makes tests slow and flaky.

## 8. Event Publication Registry Checklist

If using the Event Publication Registry, test recording, completion, and publication recovery.

- [ ] An appropriate persistence implementation is configured.
- [ ] Registry schema/migrations are present in the integration test environment.
- [ ] Publications are recorded for tracked listeners.
- [ ] Successful listeners mark publications completed.
- [ ] Failing listeners leave an incomplete state per framework semantics.
- [ ] Publications are associated with the right listener.
- [ ] A test covers recovery/resubmission after the root cause is fixed.
- [ ] Resubmission does not produce duplicate side effects.
- [ ] Completed publications of other listeners are not unintentionally reprocessed.
- [ ] Raw SQL is never used to alter registry state just to make tests pass.

Include a test for the critical failure window: a listener executed side effects, but the process failed before the publication was marked completed. Upon resubmission, the listener may run again; idempotency must protect business state.

The registry tracks publications to listeners. It does not replace a long-term event store, a transactional outbox, or confirmation that an external consumer processed the message.

## 9. Idempotency, Duplicates, and Ordering Checklist

Events may be reprocessed due to retries, redelivery, resubmission, or replay.

- [ ] Every event has a stable identifier when deduplication is required.
- [ ] Consumers record processed events using an appropriate key.
- [ ] Deduplication records and side effects commit in the same transaction when possible.
- [ ] Redelivery of the same event creates no additional side effects.
- [ ] Two payload versions representing the same logical event are recognized under the same identity policy.
- [ ] New events receive new event IDs.
- [ ] Retries of the same event preserve the original event ID.
- [ ] Aggregate version/sequence is checked when ordering matters.
- [ ] Late-arriving events or sequence gaps have explicit wait, skip, or reconcile policies.
- [ ] Parallel tests do not share static mutable state.

Duplicate tests must verify final state or side-effect counts, not just how many times the listener was invoked. A listener can be called twice and still be idempotent if the side effect happens only once.

## 10. Retry, Failure, and DLQ Checklist

Retries are only suitable for self-recovering errors. Contract or permanent data errors must be handled separately.

- [ ] Transient and non-recoverable errors are classified.
- [ ] Retries have bounded attempt counts or time limits.
- [ ] Backoff and jitter prevent thundering retry storms.
- [ ] Dependency timeouts are configured.
- [ ] Requeueing does not create tight hot loops.
- [ ] Poison messages are routed to a DLQ/quarantine.
- [ ] DLQ entries retain event ID, schema version, correlation ID, and failure reason.
- [ ] DLQ replay has a procedure for batch selection and side-effect verification.
- [ ] Listeners are idempotent before enabling resubmission/retries.
- [ ] Tests prove permanent errors do not retry infinitely.

Failure tests should inspect publication/outbox/message state after failure, attempt counts, and key logs/metrics. Avoid merely asserting that an exception was thrown without verifying recovery state.

## 11. Transactional Outbox and Broker Checklist

If events are externalized, test transport separately from internal application events.

**Transactional outbox**

- [ ] Outbox records are written in the same business transaction.
- [ ] Business rollbacks leave no pending records to send.
- [ ] The relay marks `SENT` only according to transport confirm/return semantics.
- [ ] The relay can recover after restarts.
- [ ] Sending successfully while failing to update status does not lose messages.
- [ ] Duplicates caused by relay retries are handled idempotently by consumers.
- [ ] `PENDING`/`FAILED` records are observable and alerted on.

**RabbitMQ/AMQP**

- [ ] Exchanges, queues, and bindings are correct.
- [ ] Routing keys deliver messages to the intended queues.
- [ ] Publisher confirms and returned messages are handled.
- [ ] Consumer acknowledgments occur after side effects as designed.
- [ ] Retry queues, DLX, and dead-letter routing work.
- [ ] Minimal credentials and permissions are sufficient for publish/consume.
- [ ] Redelivery does not produce duplicate side effects.

**Kafka**

- [ ] Topics, partitions, and keys are configured properly.
- [ ] Consumer groups read from the intended topics.
- [ ] Offset commits align with transactions/side effects.
- [ ] Retry topics or DLTs have proper routing.
- [ ] Rebalances do not lose processing or produce duplicates beyond idempotency guarantees.
- [ ] Ordering by partition key is verified.
- [ ] Lag and retention are monitored.

Broker mocks only verify that code calls the adapter. Integration tests against a real broker or compatible environment are required to verify topology, acknowledgments, confirms, and redelivery.

## 12. Serialization and Schema Version Checklist

Payloads may be read by consumers running different code versions or replayed across multiple deployments.

- [ ] Serializers/deserializers use the proper content type and encoding.
- [ ] Envelopes include event type and schema version when required.
- [ ] Consumers support all versions still within the retention/replay window.
- [ ] Unknown fields are handled per tolerant-reader policy.
- [ ] Missing required fields are rejected explicitly.
- [ ] Unknown enums have safe fallbacks or quarantine handling.
- [ ] Changes to data types/semantics are versioned.
- [ ] Upcasters are deterministic and preserve the original payload.
- [ ] Fixtures for older versions are kept in source control.
- [ ] Unsupported versions do not retry infinitely.

Contract tests should run in both required directions: new consumers reading old payloads, and old consumers reading new payloads if rollout requires forward compatibility. Do not test only payloads generated by the current producer.

## 13. Correlation, Logging, and Observability Checklist

When tests fail, the development team must be able to correlate publisher, listener, and broker logs.

- [ ] Logs include event type, event ID, and listener/consumer name.
- [ ] Correlation ID is propagated through event metadata when needed.
- [ ] Trace context is managed separately according to instrumentation.
- [ ] MDC is populated and cleared in a `finally` block.
- [ ] Context does not leak across tasks on thread pools.
- [ ] Logs do not contain secrets or sensitive payloads.
- [ ] Metrics include event type/listener/outcome with controlled cardinality.
- [ ] Event ID/correlation ID are not used as metric labels.
- [ ] Metrics exist for incomplete publications, backlog age, and processing latency.
- [ ] Alerts exist for retries, DLQs, and backlogs exceeding SLAs.

Logging tests do not have to assert on every log sentence. Prioritize verifying structured fields or confirming instrumentation is configured properly at key boundaries.

## 14. Concurrency and Load Checklist

A single isolated test cannot uncover race conditions or bottlenecks under rapid event bursts.

- [ ] Multiple independent events are processed concurrently and correctly.
- [ ] Events for the same aggregate preserve invariants and ordering if required.
- [ ] Database locks and optimistic conflicts are handled.
- [ ] Executor queues are bounded.
- [ ] Rejection policies do not silently drop critical work.
- [ ] Prefetch/concurrency does not exceed downstream capacity.
- [ ] Arrival rate and completion rate are measured.
- [ ] Backlog age does not grow continuously under expected load.
- [ ] Retry storms do not exhaust connection pools.
- [ ] Shutdown/restart does not lose in-flight publications/messages.

Performance tests need data and concurrency representative of production. Do not use a tiny benchmark to conclude the system can sustain high load.

## 15. Test Data and Cleanup Checklist

Event tests often create data across multiple modules and can run asynchronously after the test method finishes.

- [ ] Each test uses unique IDs for aggregates/events/correlations.
- [ ] Tests do not depend on execution order.
- [ ] Cleanup removes data generated by the stimulus.
- [ ] Cleanup runs even when assertions fail.
- [ ] Test queues/topics are isolated or reset in a controlled way.
- [ ] Shared resources are not purged while tests run in parallel.
- [ ] Scheduled jobs do not fire unexpectedly during tests.
- [ ] Clocks can be controlled when testing timestamps/timeouts.
- [ ] Async tasks finish before tests exit or are explicitly managed.
- [ ] Payload fixtures are kept independent of current implementations.

With `Scenario`, note that the stimulus transaction may be independent of the test method's transaction. Use cleanup callbacks or appropriate test fixtures instead of assuming test rollback cleans up everything.

## 16. CI and Test Environment Checklist

Organize tests into layers for fast feedback while still verifying critical boundaries.

| Test Layer | Scope | When to Run |
|---|---|---|
| Unit | Mapping, validation, handler logic, upcasters | On every relevant change |
| Module integration | Publisher/listener, transactions, module boundaries | Frequently in CI |
| Scenario | Async event/state expectations | Frequently in CI |
| Persistence integration | Registry/outbox, schemas, retry state | CI or integration pipeline |
| Broker integration | Routing, confirm, ack, redelivery, DLQ | CI with appropriate containers/services |
| Contract compatibility | Fixtures and old/new schema versions | Whenever event contracts change |
| Load/resilience | Throughput, backlogs, restarts, fault injection | Dedicated pipeline or pre-release |

- [ ] Tests do not depend on a broker/database running manually on a developer's machine.
- [ ] Test containers have pinned versions and production-compatible configuration.
- [ ] CI does not print secrets or sensitive payloads.
- [ ] Migrations/schemas are applied in integration tests.
- [ ] Async tests have finite timeouts.
- [ ] Flaky tests are investigated rather than merely increasing timeouts.
- [ ] Test reporting is available per module and event flow.
- [ ] Contract tests run whenever event DTOs or schemas change.

You do not need to run the entire broker test suite on every unit change if the pipeline is properly tiered. However, changes to topology, converters, or acknowledgments must trigger the corresponding integration tests.

## 17. Minimum Scenario Matrix

The following matrix provides a baseline set of scenarios to evaluate an important event flow:

| Scenario | Expected Outcome |
|---|---|
| Publisher succeeds | Event with right type and payload is emitted |
| Validation fails | No event describing unoccurred business state is emitted |
| Transaction commits | `AFTER_COMMIT` listener is triggered |
| Transaction rolls back | `AFTER_COMMIT` listener does not run |
| Listener succeeds | Side effects and publication state complete |
| Listener throws exception | Listener transaction rolls back; failure is observable |
| Listener is resubmitted | Side effects are not duplicated |
| Duplicate event | Idempotency keeps business state accurate |
| Wrong event version | Controlled rejection/quarantine |
| Broker unavailable | Outbox holds work for redelivery |
| Consumer restarts | Messages/publications recover per semantics |
| Backlog grows | Metrics and alerts reflect age, rate, and count |
| Out-of-order event arrives | Sequence/invariants detect and handle it |
| Shutdown mid-processing | Work protected by persistence is not lost |

Not every event requires the entire matrix. Select tests according to criticality, though flows with financial, inventory, or order-state side effects must thoroughly cover failures and duplicates.

## 18. Using the Checklist in Code Reviews

When reviewing event changes, follow this order:

1. Read the event contract and identify affected producers/consumers.
2. Check transaction phases and sync/async semantics.
3. Check module dependencies and API packages.
4. Review unit tests for mapping/handlers.
5. Review module/`Scenario` tests for event dispatch.
6. Review failure, retry, registry, and idempotency tests.
7. If transport is involved, review outbox/broker integration tests.
8. Review fixtures/schema compatibility if payloads changed.
9. Review logs, metrics, and alerts for new paths.
10. Confirm cleanup and stable test runs in CI.

A change that only adds a field may require contract fixtures; changing an async listener requires `Scenario` and failure tests; changing exchanges or routing requires broker integration tests. Choose tests according to the impacted boundary.

## 19. Common Mistakes When Testing Application Events

**Only verifying `publishEvent` was called.** This does not prove listeners are registered or side effects are correct. Add module integration/`Scenario` tests.

**Asserting async results immediately after publishing.** The listener may not have run yet. Wait for events or state with a finite timeout.

**Using default-rollback `@Transactional` tests to verify `AFTER_COMMIT`.** The transaction never commits so the listener never runs. Control the stimulus transaction explicitly.

**Using `Thread.sleep`.** Tests become slow and non-deterministic. Use `Scenario`, Awaitility, or latches.

**Mocking the entire `ApplicationContext`.** This can bypass wiring, module boundaries, and transaction behavior. Keep real integration tests.

**Skipping duplicate and retry tests.** Side effects can repeat during resubmission or redelivery. Verify idempotency at the business-state level.

**Testing brokers only with mocks.** This does not prove routing, confirms, acknowledgments, or DLQs. Use broker integration tests.

**Not keeping old schema fixtures.** New consumers might fail to read backlogs/replays. Test all still-supported versions.

**Cleanup that ignores async tasks.** Subsequent tests may receive events from earlier tests. Use unique IDs, cleanup, and wait for completion.

**Equating the registry with an event store.** Tests should verify publication tracking accurately and use separate storage for long-term replay when needed.

## 20. Pre-Release Checklist

- [ ] Event contract and owner are defined.
- [ ] Publisher tests cover success and validation/rollback.
- [ ] Listener tests cover primary business behaviors.
- [ ] Transaction phases are tested.
- [ ] Module boundaries and dependency rules are verified.
- [ ] Async `Scenario` tests have predicates and timeouts.
- [ ] Registry/outbox persistence is tested if used.
- [ ] Retries, DLQs, and resubmission are tested.
- [ ] Idempotency and ordering are tested as required.
- [ ] Broker routing/confirm/ack are tested if applicable.
- [ ] Schema compatibility and old fixtures are tested.
- [ ] Correlation/logs/metrics are traceable.
- [ ] Load/backpressure matches SLAs.
- [ ] Test data and async cleanup are stable.
- [ ] CI runs all affected test layers.
- [ ] Runbooks and recovery alerts are ready.

The application events testing checklist is not meant to force every event to carry the exact same test suite. It helps pick the right evidence for each boundary: publisher, transaction, listener, registry, broker, and downstream business logic. When tests cover both happy paths and failures, duplicates, replays, and load, Spring Modulith systems can evolve more safely and operators have concrete grounds to trust inter-module communication.
