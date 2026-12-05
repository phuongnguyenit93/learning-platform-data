# Circular Dependencies via Events

## Objectives

Application events help Spring Modulith modules exchange business outcomes without calling each other's implementations directly. However, if module A publishes an event for module B, B handles it and publishes an event that triggers A—or a chain of other modules circles back to trigger A—the system can form a runtime dependency cycle.

**Circular dependencies via events** occur when modules become linked in a cycle through event publishing and listening relationships. A cycle can be a deliberately designed finite workflow, or it can become an endless loop that creates repeated side effects, becomes hard to trace, and undermines module boundaries.

After this lesson, you will be able to:

- Distinguish source-code dependency cycles from runtime event-flow cycles.
- Recognize event ping-pong, feedback chains, and hidden business dependencies.
- Understand why events do not automatically eliminate coupling between modules.
- Detect cycles using event flow maps, correlation metadata, logs, and traces.
- Redesign flows with clear ownership, commands, process managers, or finite workflows.
- Prevent repeated side effects using state transitions, idempotency, and retry limits.

## 1. What is a circular dependency via events?

Suppose the Orders module publishes `OrderPlaced`. The Inventory module receives the event, reserves stock, and publishes `InventoryReserved`. The Orders module receives this event, confirms the order, and publishes `OrderConfirmed`. If Inventory then listens to `OrderConfirmed`, updates inventory state, and publishes an event that causes Orders to process again, the two modules have formed a feedback loop.

Simple diagram:

```mermaid
flowchart LR
    A[Orders] -->|OrderPlaced| B[Inventory]
    B -->|InventoryReserved| A
    A -->|OrderConfirmed| B
    B -->|InventoryUpdated| A
```

The issue is not that two modules exchange multiple events. The problem arises when the output of one module continuously triggers the other in a cycle without a clear termination condition or a component owning workflow state.

### Event graph and module dependency graph

Distinguish between two graphs:

- **Module dependency graph:** represents which module references which module's packages/APIs in source code.
- **Event flow graph:** represents which module publishes an event, which module listens to it, and what subsequent event can be emitted.

A cycle in the event flow graph can exist even when modules depend only on public event contracts and never directly call each other's implementations. Conversely, the module dependency graph can have direct cycles from type imports or cross-module API calls without using events.

Spring Modulith can help verify certain dependency rules and structural cycles through `ApplicationModules.verify()`. That architectural check does not replace analyzing event flows, publishing conditions, and runtime side effects.

## 2. Why event cycles are dangerous

Circular dependencies via events are often harder to spot than direct method calls. Each individual listener may look reasonable, yet when listeners are composed together, the overall flow can create unintended feedback.

Common consequences:

- **Event ping-pong:** A emits an event to B, and B emits a similar or reactive event that makes A run again.
- **Repeated side effects:** sending emails, updating balances, reserving/releasing stock, or calling external APIs multiple times.
- **Continuously growing backlog:** every execution creates new publications, filling up executor or broker queues.
- **Retries amplifying the loop:** a failed event is resubmitted and emits a brand-new chain of events.
- **Oscillating state:** two modules continually overwrite or adjust each other's state.
- **Unclear ownership:** unclear which module has authority over the final state.
- **Hard to test:** unit tests for each listener pass, yet full-flow integration never stops.
- **Hard to operate:** scattered logs show operators many events without revealing which chain produced them.

A loop can also put heavy load on the database and Event Publication Registry. For listeners managed by Spring Modulith, publications are tracked per listener; if each execution emits a new event, the number of publications to process can grow rapidly even though every listener completes successfully.

## 3. Distinguishing finite workflows from unintended loops

Not every cycle in an event flow is an anti-pattern. A business process may return to a previous step under clear conditions—such as requesting additional information before resuming approval. What matters is that the cycle has an owner, state, transition conditions, and termination criteria.

| Characteristic | Intentional finite workflow | Unintended loop |
| --- | --- | --- |
| Process owner | Explicit process manager or state-owning module. | Multiple listeners triggering one another. |
| Transition conditions | Well-defined preconditions and state transitions. | Emits an event every time an event is received without checking state. |
| Termination conditions | Has terminal states or deadlines. | No terminal state or unreliable stopping condition. |
| Duplicates | Uses event IDs/idempotency and reprocesses safely. | Duplicates can trigger extra side effects. |
| Observability | Has correlation/causation and a per-workflow timeline. | Only scattered logs/events are visible. |
| Testing | Happy path, error branches, and termination points are tested. | Individual tests pass, but integrated flows can loop indefinitely. |

A finite processing loop can be modeled with a saga/process manager. In that case, the cycle is part of a managed state machine, not an ad-hoc chain of reactions between listeners.

## 4. Common forms of circular dependencies

### Event echo

A module receives an event and republishes the same event type without a new business change. If a listener in the original publishing module picks up this event, the loop restarts.

Anti-pattern example:

```java
@Component
class CustomerListener {

    private final ApplicationEventPublisher events;

    CustomerListener(ApplicationEventPublisher events) {
        this.events = events;
    }

    @ApplicationModuleListener
    void on(CustomerUpdated event) {
        // Only normalizes data, yet always publishes CustomerUpdated.
        events.publishEvent(new CustomerUpdated(event.customerId()));
    }
}
```

The listener always republishes the event even though there is no new transition. The new event can be received by this same listener again and keep looping.

### Two modules trying to own the same state

The Orders module treats payment status as its own data; the Payments module also decides order status on its own. When each side emits events to "fix" the other's state, two sources of truth collide.

For example: Orders emits `OrderNeedsPayment`, Payments emits `PaymentStatusChanged`, Orders emits `OrderPaymentUpdated`, and Payments interprets that event as a request to modify the payment again. The boundary between requests and facts has blurred.

### Events carrying intent instead of a past occurrence

If an event named `CancelOrder` is actually asking another module to cancel an order, it is acting as a command. After processing, the consumer emits `CancelOrder` for the first module to act on, creating a feedback loop and obscuring action ownership.

Commands express what needs to be done; events express what has happened. Distinguishing the two message types clarifies who has decision authority and when events are published.

### Cross-feedback across multiple modules

A cycle can pass through multiple modules, such as Orders → Inventory → Shipping → Orders. Each pair of modules may not appear directly coupled in a cycle, yet the overall graph still contains a cycle.

### Loops caused by projections emitting events

Read models/projections commonly consume events to update query-optimized data. If updating a projection emits an event carrying the same meaning as the source event, other consumers may treat the read-model update as a new business change and create a loop.

Projections should be read outputs built from events; they should not re-emit domain events merely because a read-model row was updated. If a projection-ready notification is needed, use a dedicated technical event with clear semantics and ensure it cannot re-trigger the source workflow.

## 5. Example loop between Orders and Inventory

Suppose Orders publishes `OrderPlaced`. Inventory reserves stock and publishes `InventoryReserved`. Orders listens to the event, transitions the order to `CONFIRMED`, and publishes `OrderConfirmed`. Inventory listens to `OrderConfirmed` and runs its reservation logic again.

```mermaid
sequenceDiagram
    participant O as Orders
    participant I as Inventory
    O->>I: OrderPlaced(orderId)
    I->>I: Reserve stock
    I-->>O: InventoryReserved(orderId)
    O->>O: Set order CONFIRMED
    O-->>I: OrderConfirmed(orderId)
    I->>I: Reserve stock again?
    I-->>O: InventoryReserved(orderId)
```

If Inventory does not check whether a reservation already exists and does not distinguish input events from response events, it can create duplicate reservations. Orders can also process `InventoryReserved` multiple times and repeatedly publish `OrderConfirmed`.

### Signs in code

- A module's listener emits an event that the same module or the source module listens to.
- Handlers do not check current state before mutating data and publishing an event.
- Event names are identical, yet payloads lack event IDs, causation IDs, or aggregate versions.
- Multiple modules update the same business state.
- Events are emitted after every save, even when data did not change.
- A listener emits an "updated" event solely to acknowledge to the producer that it received the event.

## 6. Detecting cycles during design

### Building an event flow map

For each event, record its producer, consumers, and subsequent events each consumer may publish. Use a directed graph:

- Nodes are modules or process managers.
- Edges are producer → consumer relationships labeled with the event type.
- Subsequent edges are added when a consumer emits a new event.

Example table:

| Producer | Event | Consumer | Next event |
| --- | --- | --- | --- |
| Orders | `OrderPlaced` | Inventory | `InventoryReserved` or `InventoryRejected` |
| Inventory | `InventoryReserved` | Orders | `OrderConfirmed` |
| Orders | `OrderConfirmed` | Shipping | `ShipmentRequested` |
| Shipping | `ShipmentCreated` | Orders | `OrderShipped` |

This table makes multi-step workflows visible. If an edge returns to a previously visited module, determine whether it represents a finite workflow or unintended feedback.

### Reviewing consumers and publishers together

Do not review a listener in isolation. For every listener, ask:

1. Which event triggers the listener?
2. Which module owns the data mutated by the listener?
3. What events does it emit after processing?
4. Which modules listen to those subsequent events?
5. Is there any path leading back to the original producer or consumer?
6. What condition guarantees that progression terminates?

Include the event flow map in code reviews when adding new events to critical workflows. The producer/consumer catalog and module diagrams should link to the same event types and versions.

### Using Spring Modulith architecture verification

`ApplicationModules.verify()` can detect dependencies that violate module rules, including certain package/module-level dependency cycles when types are referenced directly. For example:

```java
class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

This is a useful architectural check, but it is not enough to prove an event flow is cycle-free. When modules communicate via intermediate contracts, externalized events, string destinations, or adapters, runtime relationships may not appear completely in the source dependency graph. Combine module verification with an event catalog, flow map, and integration tests.

## 7. Using correlation and causation for tracing

Every event in a workflow should carry enough metadata to link the steps:

- `eventId`: unique identifier of the event.
- `correlationId`: identifier of the entire workflow or business process.
- `causationId`: the event/command that directly caused the current event.
- `aggregateId`: identifier of the relevant aggregate.
- `aggregateVersion`: change sequence of the aggregate if needed.
- `eventType` and `schemaVersion`: contract type and version.
- `occurredAt`: business occurrence timestamp.

Example causation chain:

```text
OrderPlaced (eventId=E1, correlationId=C1)
  └─ InventoryReserved (eventId=E2, causationId=E1, correlationId=C1)
       └─ OrderConfirmed (eventId=E3, causationId=E2, correlationId=C1)
            └─ ShipmentRequested (eventId=E4, causationId=E3, correlationId=C1)
```

When traces show a correlation ID repeatedly generating the same event type or an unusually rising hop count, event ping-pong can be detected. Do not use `correlationId` in place of an idempotency key: correlation links a workflow, whereas idempotency ensures an operation is not executed twice.

You can add `workflowStep`, `attempt`, or `hopCount` for diagnostics. A hop count limit is a last-resort safeguard, not a substitute for proper workflow design and termination criteria.

## 8. Redesigning with clear ownership

The most important measure is defining which module owns which data and business decisions. Other modules send requests through published contracts; the data-owning module decides whether to accept and publishes an event describing the result.

For example:

- Orders owns order status.
- Inventory owns stock and reservations.
- Payments owns payment transactions.
- Shipping owns shipments and delivery status.

Orders does not update inventory directly; Inventory does not change order status directly. Inventory emits `InventoryReserved` or `InventoryRejected`; Orders decides the next step based on that result.

### Only publish events on new transitions

Handlers must check current state before producing side effects:

```java
@ApplicationModuleListener
@Transactional
void on(OrderPlaced event) {
    if (reservations.existsByOrderId(event.orderId())) {
        return;
    }

    Reservation reservation = inventory.reserve(
            event.orderId(), event.lines());

    events.publishEvent(new InventoryReserved(
            event.eventId(),
            event.orderId(),
            reservation.id()));
}
```

This snippet illustrates the idempotency idea, not a complete production implementation. In production, a unique constraint or inbox/idempotency record is needed to guard against two concurrent deliveries both seeing no reservation yet. The new event's `eventId` should have its own unique identifier and link `causationId` to the input event; do not reuse the input event ID for a different event.

Do not publish an event just because a listener was called. Publish only when a new business transition has occurred and the transaction recording that transition commits under the chosen semantics.

## 9. Distinguishing commands and events

A common cause of event cycles is using events to ask another module to perform an action.

| Message | Meaning | Example |
| --- | --- | --- |
| Command | Request for an owner to perform an action. | `ReserveInventory`, `CapturePayment`, `CancelShipment`. |
| Event | Fact that occurred and may interest multiple consumers. | `InventoryReserved`, `PaymentCaptured`, `ShipmentCancelled`. |

Commands typically have a single owner handling the decision. Events describe facts and may have multiple listeners. A name like `InventoryReservationRequested` can be an event if the fact "the request was recorded" actually occurred; if it is simply an instruction telling Inventory to reserve stock, it is a command.

Within the same Spring Modulith application, a module can call the public application API of the action-owning module when a direct command-response is needed. If using asynchronous messaging, represent commands and results explicitly with correlation IDs and processing states.

Do not publish a reactive event solely so the source module can "call back" itself to finish an operation it already owns. The state-owning module should execute its transition inside its application service, then publish the fact for interested modules.

## 10. Using a process manager for multi-step workflows

When a process spans multiple modules and involves failure branches, retries, or compensation, a process manager/saga centralizes workflow state coordination.

A process manager can:

- Store `sagaId`, business key, state, and current step.
- Receive outcome events from modules.
- Verify whether an event matches the currently awaited step/version.
- Record the next command or initiate compensation.
- Stop at terminal states such as `COMPLETED`, `REJECTED`, or `COMPENSATED`.
- Transition to `MANUAL_REVIEW` when automatic recovery is not possible.

Example order workflow:

```mermaid
stateDiagram-v2
    [*] --> WAITING_INVENTORY
    WAITING_INVENTORY --> WAITING_PAYMENT: InventoryReserved
    WAITING_INVENTORY --> REJECTED: InventoryRejected
    WAITING_PAYMENT --> WAITING_SHIPMENT: PaymentCaptured
    WAITING_PAYMENT --> COMPENSATING_INVENTORY: PaymentRejected
    WAITING_SHIPMENT --> COMPLETED: ShipmentCreated
    COMPENSATING_INVENTORY --> COMPENSATED: InventoryReleased
    COMPLETED --> [*]
    REJECTED --> [*]
    COMPENSATED --> [*]
```

The diagram is a simplified example. The process manager owns progression, while each module still owns its internal data and rules. Do not turn the process manager into a component that directly accesses every module's repositories.

### Preventing loops in a process manager

- Accept only events valid for the current step.
- Persist processed event IDs to block duplicates.
- Use optimistic locking or row locking per saga instance.
- Emit the next command only when the state transition succeeds.
- Define deadlines, retry budgets, and terminal states.
- Persist commands/outbox entries in the same transaction as the state transition when durable dispatch is required.

## 11. Idempotency, state transitions, and retry limits

Even after eliminating event cycles in design, duplicate deliveries and retries can still execute listeners multiple times. Handlers must be safe when receiving the same event again.

Safeguards:

- Write an inbox/processed-event record with unique key `(listenerId, eventId)`.
- Update business state and the inbox record in the same transaction.
- Use unique constraints for side effects such as reservations or payment operations.
- Check aggregate version and current state before applying an event.
- Emit new events only upon valid transitions.
- Classify transient vs. permanent errors; configure retry budgets, backoff, and jitter.
- Route unprocessable events to quarantine/DLQ with an audit trail.

Do not use "have already seen this event type" as a deduplication condition. A single aggregate can emit multiple events of the same type at different times. Use a sufficiently specific event ID or business operation ID.

### Do not rely on in-memory deduplication flags

A `Set<UUID>` in a singleton bean can block duplicates within a single instance, yet is lost on restart and not shared across instances. Use persistence/unique constraints or durable idempotency mechanisms matched to the side effect.

### Retry limits

Retrying an event caught in a loop indefinitely worsens the incident. Enforce attempt limits, deadlines, and quarantine policies. When an event is quarantined, preserve correlation/causation metadata and related event chains so operators can identify where the feedback loop began.

## 12. Role of `@ApplicationModuleListener` and the Event Publication Registry

`@ApplicationModuleListener` supports cross-module event handling under Spring Modulith's asynchronous, post-commit model. Asynchrony reduces temporal coupling, yet does not eliminate business coupling or prevent event cycles on its own.

The Event Publication Registry tracks publications to managed listeners and their completion status. If a listener fails, incomplete publications can be resubmitted according to the configured application mechanism. This improves event delivery reliability, yet when a listener has a buggy loop emitting events repeatedly, retries can keep feeding the event chain.

When investigating:

- Check whether event types and listeners show incomplete publications or abnormal retry spikes.
- Correlate `eventId`, `correlationId`, `causationId`, and aggregate version.
- Distinguish a resubmitted publication from a brand-new event emitted by a listener.
- Identify which listeners already committed side effects before a publication was redelivered.
- Check whether events externalized to a broker are creating an external feedback loop back into the application.

Publication completion only means the listener finished handling that specific publication according to the registry. It does not prove the overall workflow has terminated or that no other event cycle remains.

## 13. Testing to detect circular dependencies

Testing individual listeners in isolation is insufficient. Test the entire related event flow with verifiable emission counts and final states.

### Testing emission counts

For a finite workflow, establish expected event/transition counts per business key. For example, an order must only create one reservation even if `OrderPlaced` is redelivered.

### Testing terminal states

Trigger the workflow and wait for the process manager to reach `COMPLETED`, `REJECTED`, or `COMPENSATED`. After reaching the terminal state, verify no further business commands/events are generated from the same transition.

### Testing duplicates and echoes

Replay the same event ID and verify:

- No second side effect occurs.
- No new echo event is emitted.
- State/version do not change unexpectedly.
- Inbox/registry records reflect the expected state.

### Testing hop limits

A guard can be placed in the test harness to record hop counts per correlation ID. If a workflow exceeds the expected threshold, fail the test and print the causation chain for diagnosis. This guard serves detection in tests and does not replace state machines or idempotency in production.

### Architectural tests

```java
@Test
void verifiesModuleDependencies() {
    ApplicationModules.of(Application.class).verify();
}
```

Combine this check with module tests per listener and integration tests for multi-module workflows. Architectural checks detect certain source-code dependency cycles; integration tests prove the runtime event flow terminates and produces no repeated side effects.

## 14. Observing event cycles in production

Useful metrics and logs:

- Events emitted by event type and producer.
- Occurrences of an event type within the same correlation ID.
- Causation chain depth/hop count.
- Incomplete publication count and oldest incomplete publication age.
- Retry/resubmission rate per listener.
- Consumer lag, queue depth, and event age.
- Duplicates rejected by inbox/idempotency checks.
- Transitions rejected due to invalid state/version.
- Workflows failing to reach a terminal state before deadline.

Logs/traces should carry `eventId`, `correlationId`, `causationId`, `producerModule`, `consumerModule`, `eventType`, `aggregateId`, `aggregateVersion`, `attempt`, and `workflowStep`. Do not include sensitive payloads in traces.

Set alerts when the same correlation ID generates repeated events abnormally, hop counts exceed thresholds, an event type spikes suddenly, or backlogs grow while workflows fail to reach terminal states. Avoid using `correlationId` as a metric label if cardinality is unbounded; per-workflow detail belongs in logs and traces.

## 15. Incident response when an event cycle is detected

When production shows signs of event ping-pong:

1. Identify the correlation ID/business key and collect the event chain by causation.
2. Find the first producer/consumer pair that initiated the loop.
3. Distinguish new events from business transitions vs. old publications being retried.
4. Determine which side effects already committed and which module owns the data.
5. If necessary, pause specific consumers or routing per the runbook to stop load growth; preserve messages and evidence for investigation.
6. Fix the publishing condition, state transition, or command/event contract.
7. Add idempotency and terminal-state checks before reopening the flow.
8. Perform controlled replay after verifying side effects will not repeat.
9. Monitor backlog, duplicates, event age, and workflow state after recovery.
10. Document the root cause and add an integration test reproducing the loop.

Do not bulk-delete messages or publications merely to drain queues quickly without knowing whether side effects already ran. For payments, inventory, or shipping, reconcile against authoritative state before replaying or discarding events.

## 16. Common design mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Listener always publishes an event after receiving one | Creates event echoes and loops. | Publish only when a new state transition occurs. |
| Using events to ask another module to perform an action | Blurs commands and facts; obscures ownership. | Use commands/APIs for intent, events for occurred outcomes. |
| Multiple modules owning the same state | Both sides keep overwriting each other's state. | Assign a single owner for each piece of data/aggregate. |
| Missing correlation/causation IDs | Unable to trace feedback chains. | Attach metadata throughout the workflow. |
| Relying solely on `@Order` or async dispatch | False assumptions about completion ordering. | Coordinate via process manager/state transitions. |
| Infinite retries | Amplifies event loops and backlogs. | Retry budgets, backoff, deadlines, and quarantine. |
| Using in-memory flags for deduplication | Restarts/multi-instance setups break guarantees. | Inbox/unique constraints and durable idempotency. |
| Running only `ApplicationModules.verify()` | Misses cycles that exist only in runtime event flows. | Combine event maps, module tests, and integration tests. |
| Replaying before reconciling side effects | Triggers duplicate payments/reservations/shipments. | Verify authoritative state before replay. |

## 17. Application workflow

When designing or reviewing application events in Spring Modulith:

1. Draw the module dependency graph and event flow graph separately.
2. Document producer, consumer, next event, and side effects for every listener.
3. Look for any path returning to a previously seen module or workflow.
4. Identify the module owner for each aggregate and business state.
5. Distinguish commands from events; events only describe facts that occurred.
6. Publish events only upon new transitions whose recording transaction meets commit conditions.
7. Use a process manager for multi-step workflows with branches, retries, or compensation.
8. Add event ID, correlation ID, causation ID, sequence/version, and idempotency.
9. Test duplicates, echoes, terminal states, retries, and multi-module flows.
10. Monitor hop counts, event rates, incomplete publications, backlogs, and workflow timeouts.

Events reduce direct dependencies between modules, but do not erase business relationships between them. When event flows have clear owners, transition conditions, and termination points, Spring Modulith preserves modularity without spawning uncontrollable feedback chains.
