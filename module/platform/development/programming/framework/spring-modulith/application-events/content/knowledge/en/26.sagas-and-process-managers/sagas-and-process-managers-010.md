# Testing Sagas

A saga is a business workflow spanning multiple transactions and often multiple modules or services. Each step commits independently; if a later step fails, the system executes compensating actions to bring the workflow to an acceptable business state. Because no single ACID transaction wraps the entire workflow, saga testing must verify the happy path, error branches, intermediate states, retries, duplicates, timeouts, and recovery after process stops.

In Spring Modulith, application events help modules communicate through business contracts and preserve module boundaries. A process manager can coordinate steps by receiving events, persisting workflow state, and emitting the next command or event. Spring Modulith provides event publication mechanisms and module boundary testing support; it does not provide a complete built-in saga engine. State machines, persistence, timeouts, compensation, and retry policies still must be designed in the application.

This lesson builds a layered testing strategy for sagas and process managers, from isolated transitions to integration flows with persistence and brokers. Examples use an order workflow involving inventory reservation, payment, and shipping.

## 1. Sagas Must Be Tested as Multi-Transaction Workflows

Suppose an order executes these steps:

1. Create the order and start the saga.
2. Ask inventory to reserve items.
3. Ask the payment gateway to authorize or capture funds.
4. Ask the shipping carrier to create a shipment order.
5. Mark the order complete.

Each step may commit in a different module or external system. If payment succeeds yet creating the shipment fails, you cannot roll back the payment transaction by rolling back Order's transaction. The saga must issue a compensating action, such as requesting a refund or voiding an authorization.

~~~mermaid
sequenceDiagram
    participant O as Order
    participant S as Order Saga
    participant I as Inventory
    participant P as Payment
    participant H as Shipping

    O->>S: OrderPlaced
    S->>I: ReserveInventory
    I-->>S: InventoryReserved
    S->>P: AuthorizePayment
    P-->>S: PaymentAuthorized
    S->>H: CreateShipment
    H-->>S: ShipmentCreated
    S->>O: OrderFulfillmentCompleted
~~~

The failure branch can follow the compensation path:

~~~mermaid
sequenceDiagram
    participant S as Order Saga
    participant I as Inventory
    participant P as Payment
    participant H as Shipping

    S->>I: ReserveInventory
    I-->>S: InventoryReserved
    S->>P: AuthorizePayment
    P-->>S: PaymentAuthorized
    S->>H: CreateShipment
    H-->>S: ShipmentRejected
    S->>P: RefundPayment
    P-->>S: PaymentRefunded
    S->>I: ReleaseInventory
    I-->>S: InventoryReleased
    S->>S: Mark compensation completed
~~~

This is an illustrative workflow. Compensation order must reflect real business rules. If payment was only authorized and not yet captured, the compensating action may be voiding the authorization rather than issuing a refund. Avoid using one generic name for actions with different financial semantics.

A good saga test verifies not only the final event, but also the transitions and side effects that occurred across the entire workflow.

## 2. Identify the Saga Model Before Writing Tests

### 2.1. Orchestration and Choreography

The two ways of organizing sagas lead to different testing emphases.

| Style | How it works | Testing focus |
|---|---|---|
| Orchestration | A process manager/saga coordinator decides the next step | State transitions, emitted commands, timeouts, compensation, and coordinator recovery |
| Choreography | Each module reacts to events and emits the next event | Event contracts, reaction chains, event loops, termination conditions, and overall state |

With orchestration, you can test the process manager as a pure state machine: feed in the current state and a new event, then assert the new state and the commands to emit.

With choreography, no single place knows the whole workflow. You must test each consumer individually and add integration tests verifying that the combined event chain yields the right business outcome.

Do not mix the two styles arbitrarily. Whichever style you choose, the system still needs saga identity, durable state, duplicate policies, timeouts, and late-event handling.

### 2.2. Defining the State Machine

Before writing tests, enumerate valid states and events. Example:

| Current state | Received event | Next state | Action |
|---|---|---|---|
| `STARTED` | `InventoryReserved` | `WAITING_FOR_PAYMENT` | `AuthorizePayment` |
| `STARTED` | `InventoryRejected` | `COMPENSATING` | Mark order rejected |
| `WAITING_FOR_PAYMENT` | `PaymentAuthorized` | `WAITING_FOR_SHIPMENT` | `CreateShipment` |
| `WAITING_FOR_PAYMENT` | `PaymentRejected` | `COMPENSATING` | `ReleaseInventory` |
| `WAITING_FOR_SHIPMENT` | `ShipmentCreated` | `COMPLETED` | Complete order |
| `WAITING_FOR_SHIPMENT` | `ShipmentRejected` | `COMPENSATING` | `RefundPayment` |
| `COMPENSATING` | `CompensationCompleted` | `COMPENSATING` or `COMPENSATED` | Run next compensating step or finish |
| `COMPENSATING` | `CompensationFailed` | `COMPENSATION_FAILED` | Retry/alert |

This table is a reference model. A real saga may have more steps, multiple compensation types, and retry-waiting states.

Each transition should specify:

- Which event is accepted.
- Which business conditions must hold.
- What state is persisted.
- Which next command/event is emitted.
- Which actions must never repeat.
- How duplicate, late, or invalid events are handled.

From the transition table, you can derive a structured test suite rather than testing only the happy path.

## 3. Testing the State Machine / Process Manager with Unit Tests

The process manager should separate business decisions from message transport mechanics. One design is a decision function taking current state and an event, returning the new state and a list of actions. That function can be tested without a Spring context or broker.

Example model:

~~~java
public enum OrderSagaStatus {
    STARTED,
    WAITING_FOR_PAYMENT,
    WAITING_FOR_SHIPMENT,
    COMPENSATING,
    COMPLETED,
    COMPENSATED,
    COMPENSATION_FAILED
}

public record OrderSagaState(
        UUID sagaId,
        UUID orderId,
        OrderSagaStatus status,
        boolean inventoryReserved,
        boolean paymentAuthorized,
        boolean shipmentCreated,
        long version
) {}
~~~

Processing outcomes can be represented by a decision:

~~~java
public record SagaDecision(
        OrderSagaState state,
        List<Object> outgoingMessages
) {}
~~~

Example handling the inventory reservation outcome:

~~~java
public SagaDecision onInventoryReserved(
        OrderSagaState current,
        InventoryReserved event
) {
    if (current.status() != OrderSagaStatus.STARTED) {
        return duplicateOrReject(current, event);
    }

    OrderSagaState next = new OrderSagaState(
            current.sagaId(),
            current.orderId(),
            OrderSagaStatus.WAITING_FOR_PAYMENT,
            true,
            false,
            false,
            current.version() + 1
    );

    return new SagaDecision(
            next,
            List.of(new AuthorizePayment(
                    current.sagaId(),
                    current.orderId()
            ))
    );
}
~~~

Unit tests focus on behavior:

~~~java
@Test
void inventoryReservedRequestsPaymentAuthorization() {
    OrderSagaState current = startedSaga();
    InventoryReserved event = inventoryReservedFor(current);

    SagaDecision decision = processManager.onInventoryReserved(
            current,
            event
    );

    assertThat(decision.state().status())
            .isEqualTo(OrderSagaStatus.WAITING_FOR_PAYMENT);
    assertThat(decision.state().inventoryReserved()).isTrue();
    assertThat(decision.outgoingMessages())
            .containsExactly(new AuthorizePayment(
                    current.sagaId(),
                    current.orderId()
            ));
}
~~~

This test needs no mocked RabbitMQ, database, or Spring context. It verifies the state machine's decisions quickly and deterministically.

### 3.1. Testing Valid and Invalid Transitions

For each transition, test:

- Valid event in the expected state.
- Same event type arriving in the wrong state.
- Event with a mismatched `sagaId` or `aggregateId`.
- Event with an older version.
- Duplicate event.
- Event arriving after the saga has already ended.
- Event missing required fields.

For example, `PaymentAuthorized` should be accepted only when the saga is in `WAITING_FOR_PAYMENT`. If `PaymentAuthorized` arrives while the saga is `STARTED`, the process manager must not silently transition state. It can record the invalid event, quarantine it, or apply a specific recovery rule.

### 3.2. Testing Business Invariants

Beyond specific states, verify invariants that must always hold:

- Never create a shipment before payment is authorized/captured as required.
- Never issue a refund without a corresponding payment.
- Never release inventory if stock was never successfully reserved.
- A `COMPLETED` saga must never emit out-of-policy compensation.
- A `COMPENSATED` saga must never return to normal forward processing.
- A saga must never complete twice.
- Every outgoing action must carry the matching `sagaId` and `orderId`.

Invariants often catch bugs that isolated per-method tests miss.

## 4. End-to-End Happy Path Testing

Happy-path tests verify the full chain of events/commands flowing across modules and finishing in the right state.

An integration test can initiate an order, wait for modules to process, and assert:

- The order is created.
- Inventory holds the matching reservation.
- Payment reflects the right authorized/captured state.
- Shipping has the shipment record.
- The saga transitions to `COMPLETED`.
- No compensation is emitted.
- No unhandled messages or publications remain within test scope.

With Spring Modulith, use module-scoped test contexts or Spring Boot integration tests to load the relevant beans. When testing module boundaries, bootstrap only the required modules and verify events are delivered to published listeners.

Never assert solely that the publisher was called. Verify side effects in the receiving modules and the final saga state.

### 4.1. Testing Transactions and Event Publications

When events are published inside a source transaction, tests must verify:

- Transaction commit creates both domain data and the publication.
- Transaction rollback leaves neither domain data nor the event publication behind.
- Listeners run after commit as configured.
- Listener failures leave incomplete publications when using a persistent registry.

An important note: test methods with transactions that roll back by default at the end of the test may not trigger `AFTER_COMMIT` listeners as expected. Explicitly commit transactions in tests or use `TransactionTemplate`/`TestTransaction` to exercise the commit phase properly.

When listeners are asynchronous, avoid fixed sleeps. Use Awaitility, latches, or synchronization conditions with a bounded timeout to await the final state.

## 5. Testing Compensation

Compensation is a new business action, not a cross-module database rollback. Therefore, each compensation step must be tested both as an individual transition and as part of the saga chain.

For example: inventory reservation succeeded and payment authorization succeeded, yet shipping was rejected. The saga must void/refund payment and then release inventory per policy.

The test suite should verify:

1. `ShipmentRejected` transitions the saga to `COMPENSATING`.
2. The saga emits the right payment compensation request.
3. `PaymentVoided`/`PaymentRefunded` is received and its result is persisted.
4. Only after the payment compensation step succeeds does the saga emit `ReleaseInventory`, if business ordering requires it.
5. `InventoryReleased` transitions the saga to `COMPENSATED`.
6. The order reflects the appropriate failed/cancelled status.
7. Completed compensation steps are not re-emitted on duplicate event delivery.

If compensation fails, the saga must remain in an incomplete state and either retry or escalate to manual handling. Never mark `COMPENSATED` merely because a compensation command was emitted.

### 5.1. Compensation Is Not Always Perfectly Reversible

Some external actions cannot be undone completely. Already-sent emails cannot be unsent; shipped goods may require a return workflow; captured funds may require an asynchronous refund.

Tests must verify an acceptable business outcome rather than assuming exact physical state restoration. For example, `refund pending` may be a valid intermediate state when the system has recorded the compensation request and is awaiting confirmation from the payment gateway.

### 5.2. Testing Multi-Step Compensation

When a saga has multiple side effects, compensation usually runs in reverse order or according to the dependency graph of completed steps. Write tests for each possible failure point:

| Failure point | Already-completed steps | Compensation action to verify |
|---|---|---|
| Inventory reserve fails | No downstream side effects yet | Mark order unprocessable |
| Payment authorization fails | Inventory reserved | Release inventory |
| Shipment creation fails | Inventory and payment completed | Void/refund payment, release inventory |
| Refund fails | Inventory and prior payment completed | Keep saga in compensation pending/failed state, retry refund |
| Inventory release fails | Refund already succeeded | Keep compensation incomplete, retry release |

Never run compensation for steps that never succeeded. Persist per-step outcome flags or records so the process manager knows which actions require compensation.

## 6. Testing Retries, Timeouts, and Late Events

Sagas often wait on responses from other modules or external systems. Each step needs explicit timeout and retry policies.

### 6.1. Bounded Retries

Retry tests must verify:

- Transient errors increment the attempt count.
- Delay/backoff is computed properly.
- Retries reuse the same `commandId` or idempotency key.
- Exhausting attempts transitions to an intervention-required state.
- Permanent errors are not retried indefinitely.
- A successful retry finishes the step cleanly without re-emitting earlier commands.

Never use `Thread.sleep` to test backoff. Abstract the scheduler/clock so tests can trigger retry instants deterministically.

### 6.2. Timeouts

Use `Clock` or a time abstraction to write deterministic tests:

- Before the deadline, the saga keeps waiting.
- Once the deadline expires, the saga moves to the timeout branch.
- Timing out on the inventory step may cancel the saga without issuing a refund.
- Timing out after payment authorization must trigger the corresponding compensation action.
- Success events arriving after timeout are handled according to an explicit policy.

An event arriving after a timeout may be the real outcome of an external operation that completed. Never blindly ignore it if ignoring it would leak a reservation or a payment. You may need to record the late outcome and emit additional compensation.

### 6.3. Fake Clocks and Schedulers

Example test using a fixed `Clock`:

~~~java
@Test
void sagaTimesOutAfterDeadline() {
    Clock clock = Clock.fixed(
            Instant.parse("2026-11-25T10:00:00Z"),
            ZoneOffset.UTC
    );

    OrderSagaState state = waitingForPayment(
            clock.instant(),
            Duration.ofMinutes(5)
    );

    SagaDecision beforeDeadline = processManager.onTimeoutCheck(
            state,
            clock.instant().plus(Duration.ofMinutes(4))
    );

    assertThat(beforeDeadline.state().status())
            .isEqualTo(OrderSagaStatus.WAITING_FOR_PAYMENT);

    SagaDecision afterDeadline = processManager.onTimeoutCheck(
            state,
            clock.instant().plus(Duration.ofMinutes(6))
    );

    assertThat(afterDeadline.state().status())
            .isEqualTo(OrderSagaStatus.COMPENSATING);
}
~~~

This example illustrates time control; the exact process manager API depends on your implementation. What matters is passing time into the logic instead of waiting on wall-clock time.

## 7. Testing Duplicates, Ordering, and Idempotency

Event brokers or publication registries may redeliver events. The process manager must handle duplicates safely.

Use `sagaId` + `eventId` or an appropriate business key to identify already-applied events. Recording the event and updating saga state must share the same transaction.

Tests should send the same event twice and verify:

- Saga state transitions only once.
- The next command is logically produced only once.
- No extra reservation, payment, or shipment is created.
- Duplicate events are logged/counted when observability is required.

For out-of-order events—such as `PaymentAuthorized` arriving before `InventoryReserved`—verify the process manager follows one of these policies:

- Reject/quarantine the out-of-state event.
- Store the event in a waiting inbox and apply it once prerequisites complete.
- Query source state to reconcile.
- Use sequence/version numbers to detect gaps and recover.

Never let an out-of-order event cause a saga to skip a mandatory business step.

### 7.1. Race Conditions

Two events may arrive almost simultaneously, or two process manager instances may read the same saga state concurrently. Concurrency tests must verify that only one transition commits.

Common safeguards:

- Optimistic locking via saga state version.
- Pessimistic row locks keyed by `sagaId`.
- Unique constraints for processed events and emitted commands.
- A transactional outbox persisting state transitions alongside outgoing messages.

Tests running two events in parallel may accept either valid ordering outcome, but final invariants must hold and duplicate side effects must never occur.

## 8. Testing Persistence and Recovery After Restarts

A process manager must persist state durably if sagas can span multiple requests or hours/days. Persistence tests must verify not just saving/loading objects, but also failure windows.

A restart scenario:

1. Start the saga and handle `InventoryReserved`.
2. Persist `WAITING_FOR_PAYMENT` state along with the `AuthorizePayment` command.
3. Stop or recreate the application context.
4. Restart the process manager.
5. Send `PaymentAuthorized`.
6. Verify the saga resumes from persisted state and finishes properly.

What to verify:

- State, current step, attempt count, and deadline are persisted.
- Outgoing commands/events are saved in the same transaction as the state transition.
- Restarts do not re-emit already-completed commands outside policy.
- Old leases/locks recover or expire properly.
- Sagas are not lost when process manager instances change.

If state commits while the outgoing command is not persisted, the saga can stall. If the command sends while state has not committed, the command can be re-emitted. A transactional outbox or equivalent persistence mechanism closes this gap.

### 8.1. Testing Outbox Atomicity

In integration tests, verify state transitions and outbox records share the same transaction:

- Successful commit: both saga state and the outgoing command exist.
- Rollback: both the state transition and the outbox record roll back.
- Relay sends successfully: the record is marked `SENT` after publisher confirm.
- Relay stops after broker confirm but before marking `SENT`: the message may resend and the consumer is idempotent.

When using Spring Modulith's Event Publication Registry for internal listeners, test publication state separately. The registry does not replace an outbox for every integration message sent to a broker.

## 9. Layered Testing in Spring Modulith

An effective testing strategy spans multiple layers with distinct goals.

| Test layer | Scope | Suitable tools | What it proves |
|---|---|---|---|
| Unit test | State machine, policies, compensation decisions | JUnit, AssertJ, Mockito if needed | Transitions and invariants are sound |
| Module integration test | Listeners, repositories, application events in one module | Spring Modulith test support, Spring Test | Module receives events and updates state properly |
| Application integration test | Multiple modules collaborating in one application | Spring Boot test/appropriate context | Internal event chain produces right outcomes |
| Persistence/recovery test | DB, outbox, publication registry, restarts | Testcontainers DB, Spring Test | Transactions, checkpoints, and durable recovery |
| Broker integration test | Exchanges/queues, confirms, redeliveries, DLQs | Testcontainers RabbitMQ or target broker | Real transport semantics |
| Contract test | Payloads/versions and adapter boundaries | JSON fixtures, schema validation | Consumers stay compatible with event contracts |

Spring Modulith provides module testing tools and structural verification. Structural checks like `ApplicationModules.verify()` answer whether modules violate dependency rules; they do not replace behavioral saga tests.

You can use `@ApplicationModuleTest` to test a single module with an appropriate context. For workflows spanning multiple modules, application-level integration tests are needed to verify events actually flow across the participating listeners.

You do not need a real broker for every unit test. Bring a real broker into integration tests specifically when verifying routing, acknowledgements, redeliveries, or topology.

## 10. Testing Listeners and Transaction Boundaries

Process manager listeners typically receive an event, update saga state, and emit the next command. Tests must verify that the state transition and outgoing action share the same transaction.

Illustrative example:

~~~java
@ApplicationModuleListener
void on(InventoryReserved event) {
    sagaApplicationService.inventoryReserved(event);
}
~~~

The handling service can be transactional:

~~~java
@Transactional
public void inventoryReserved(InventoryReserved event) {
    if (!processedEvents.tryRegister(event.eventId())) {
        return;
    }

    SagaDecision decision = processManager.onInventoryReserved(
            sagaRepository.get(event.sagaId()),
            event
    );

    sagaRepository.save(decision.state());
    outbox.appendAll(decision.outgoingMessages());
}
~~~

Integration tests should verify:

- Valid events are received by the listener.
- New state is persisted.
- The next outbox command is recorded.
- Duplicates do not produce extra commands.
- If outbox insertion fails, the state transition rolls back as well.
- If the transaction rolls back, publications/listeners can be recovered per configuration.

Never let a listener catch an exception and return normally if state was not updated. Doing so can mark the publication complete while the saga remains unfinished.

## 11. Testing Event Contracts Between Modules

Modules must agree on event types, identifiers, schema versions, and semantics. Contract tests should verify:

- Events include required `eventId`, `sagaId`, and `aggregateId`/`correlationId`.
- Event names and meanings do not drift unintentionally.
- Schema versions are supported by consumers.
- Required fields do not serialize as null or get dropped.
- Adapter mappings do not corrupt amounts, currencies, timestamps, or statuses.
- Internal events do not accidentally expose domain entities or sensitive data.

Use versioned JSON fixtures to test deserializing older payloads. When making breaking contract changes, introduce a new version or a controlled upcaster/adapter.

For choreography, contract tests are especially critical because one event can trigger multiple independent consumers. For orchestration, tests focus on emitted commands and the response events awaited by the coordinator.

## 12. Testing Timeouts, Schedulers, and Background Work

Sagas may have timers for timeouts, retries, or business deadlines. Do not make tests depend on wall-clock time.

Extract schedulers behind a test-controllable abstraction, or inject `Clock` into deadline logic. Tests can:

- Create a saga with a fixed deadline.
- Trigger a simulated timer callback.
- Verify the state transitions properly.
- Verify timers are cancelled when the step finishes.
- Verify stale callbacks do not alter an already-finished saga.
- Verify restarts recover timers from persisted deadlines.

When using Spring scheduling, test scheduling logic separately and keep integration testing of job registration minimal. Avoid waiting minutes inside a test suite just to prove a timeout works.

## 13. Observability as Part of Testability

Sagas are difficult to debug if logs only capture isolated messages. Every step should attach `sagaId`, `orderId`, `eventId`, `commandId`, `correlationId`, and step name.

Useful metrics:

- Saga counts by state.
- Count of sagas waiting longer than SLA.
- Retry counts by step.
- Succeeded/failed compensation counts.
- Duplicate or out-of-order event counts.
- Count of sagas recovered after restarts.
- Latency from step start to step completion.
- Counts of incomplete outbox records or publications.

Tests can verify that critical metrics/counters increment when a failure branch occurs. You do not need to assert every log line; focus on valuable operational signals.

A dashboard should help answer: which saga is stuck, who it is waiting on, which step failed, which compensations remain pending, and when the next retry is scheduled.

## 14. Minimum Test Matrix for a Saga

Before releasing a new saga, build a matrix per step and per failure window. Example:

| Category | Minimum scenarios |
|---|---|
| Happy path | All steps succeed, saga `COMPLETED` |
| Business rejection | Inventory/Payment/Shipping rejects and right compensation branch runs |
| Technical failure | Dependency timeout, bounded retries |
| Compensation | Compensation succeeds, compensation fails, compensation retries |
| Duplicate | Same event/command delivered multiple times |
| Ordering | Out-of-order event or missing sequence |
| Timeout | Deadline expires, response event arrives late |
| Concurrency | Two events update the same saga concurrently |
| Persistence | Restart between two steps |
| Atomicity | State and outbox commit/roll back together |
| Contract | Old payloads, new versions, missing fields |
| Operations | Stuck saga, alerting, and intervention procedures |

This matrix does not replace domain risk analysis. For payments, inventory, or shipping, add scenarios matching actual provider semantics and intermediate states such as `authorization pending`, `capture pending`, and `refund pending`.

## 15. Common Mistakes When Testing Sagas

**Testing only the happy path.** The hard parts of sagas lie in failures and compensation. Write tests for every point that can fail after a committed side effect.

**Mocking entire modules.** Tests only verify the coordinator calls mocks in sequence without proving event contracts, transactions, or persistence work. Add targeted integration tests.

**Using sleep to wait for listeners.** Tests become slow and flaky. Use await conditions with timeouts or latches.

**Skipping duplicate tests.** Brokers and publication registries can redeliver. Tests must prove side effects are idempotent.

**Skipping late-event tests.** A timeout does not make external system outcomes disappear. Define and test late-outcome handling policies.

**Marking the saga complete as soon as a compensation command is emitted.** Wait for confirmed compensation success or a clearly defined terminal business state.

**Skipping restart tests.** Durable sagas must resume after the application context or process manager instance restarts.

**Asserting only state without asserting outgoing messages.** Wrong commands can put a saga into a seemingly valid state while making no progress. Assert both state and emitted commands/events.

**Skipping atomicity tests.** Committing state while losing commands—or vice versa—can stall workflows. Test state and outbox in the same transaction.

## 16. Process for Building a Saga Test Suite

When developing a saga in Spring Modulith, follow this sequence:

1. Write the state machine and transition table before implementation.
2. Define invariants and success/failure terminal conditions.
3. Write unit tests for every valid, invalid, and duplicate transition.
4. Write tests for every compensation branch and compensation order.
5. Use fake `Clock`/schedulers to test timeouts and retries.
6. Write module integration tests for listeners and transactions.
7. Write application integration tests for happy paths and business rejections.
8. Test persistence, outbox, restarts, and recovery.
9. Test broker/contracts when cross-process communication exists.
10. Verify metrics and audits to ensure the saga is operable.

A reliable saga has deterministic state transitions, idempotency protecting every side effect, durable persistence of state and outgoing actions, and tracked outcomes for every failure branch. Spring Modulith helps structure modules and deliver internal events across clear boundaries; the test suite must prove the process manager coordinates modules properly both when everything succeeds and when transactions, listeners, brokers, or external systems fail.
