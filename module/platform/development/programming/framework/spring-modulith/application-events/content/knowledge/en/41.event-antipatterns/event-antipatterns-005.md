# Hiding the Business Flow

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events help modules publish business facts and let other modules react without directly calling each other's implementations. This communication style reduces compile-time coupling, yet if a process is broken into too many chained listeners and events without an explicit coordination model, the business flow can become invisible.

This is the **hiding the business flow** anti-pattern: readers see individual events and listeners, yet cannot tell where the workflow starts, which step must happen next, what the completion condition is, or who is responsible when a step fails. The system may still run fine under normal conditions, but it becomes hard to explain, test, operate, and evolve as the process grows.

The goal is not to eliminate event choreography. The goal is to preserve module independence while making workflows clear enough for developers and operators to understand and control.

## 1. What is a hidden business flow?

A business workflow often has multiple steps with outcome dependencies. For example, completing an order may require:

1. Confirming the order.
2. Authorizing or capturing payment.
3. Reserving inventory.
4. Creating a shipment.
5. Sending a notification.
6. Updating read models.

If these steps are implemented as listeners publishing chained events, each module only knows the event it receives and the event it emits. Nowhere is the full sequence, branching logic, timeout, compensation, or final state represented.

Someone reading the code for the first time may see `OrderConfirmed`, `PaymentAuthorized`, `InventoryReserved`, `ShipmentCreated`, and a series of listeners, yet have to search across many packages to piece together the flow. A small change in one listener can accidentally trigger a chain of side effects unknown to the original caller.

Hidden flows commonly appear when:

- Events are used to chain tightly dependent steps without a workflow model.
- Event names do not clearly convey business outcomes or expected ordering.
- Listeners both execute domain logic and publish multiple follow-up events.
- There is no process ID/correlation ID linking the steps.
- Nowhere represents the overall state and completion criteria.
- Documentation only describes individual events without describing the process.
- A failure at one step gives no clue where the workflow stopped.

## 2. Why is this anti-pattern dangerous?

When a workflow is scattered, coupling does not vanish; it shifts from compile-time dependencies to hard-to-see runtime dependencies. Module A may not import Module B, yet the event emitted by A is a mandatory precondition for B to run. B may emit an event needed by C, which in turn triggers D. This chain forms a behavioral dependency graph.

Common consequences:

- **Hard to understand:** no single place shows the entire process.
- **Hard to change:** adding a listener can introduce unexpected side effects.
- **Hard to test:** unit tests for each listener pass, yet the overall workflow still fails.
- **Hard to investigate:** fragmented logs fail to show which step a business operation is on.
- **Hard to recover:** unclear which steps completed and which require retry or compensation.
- **Hard to predict latency:** completion time depends on multiple listeners and queues.
- **Hard to govern ownership:** multiple modules implicitly decide a workflow's progression.

A system can use events heavily and still have an understandable architecture if workflows are properly modeled and coordinated. The problem lies in a lack of transparency around flow and responsibility, not in the number of events itself.

## 3. Good choreography vs. overused choreography

In choreography, each module listens for events it cares about, fulfills its responsibility, and emits an outcome event. There is no central coordinator dictating each step.

Choreography fits well when:

- Reactions are relatively independent.
- No overall workflow state is required.
- Branches can run in parallel.
- One consumer's failure does not alter other consumers' decisions.
- The process is short and easy to follow from event contracts.
- Each module can recover independently within its scope of responsibility.

Choreography becomes problematic when chained events express a complex state machine that is never modeled explicitly. For example, `PaymentAuthorized` is only emitted after `OrderConfirmed`; `InventoryReserved` only after `PaymentAuthorized`; `ShipmentCreated` only after `InventoryReserved`; if `InventoryReservationFailed` occurs, `VoidPayment` must run; if `VoidPayment` times out, escalate to manual review. This is a stateful workflow with branches and compensation, even if the code only consists of disconnected listeners.

Do not conclude that choreography is wrong. Recognize when a workflow has grown complex enough to warrant a process manager or an explicit coordination model.

## 4. How event chains hide dependencies

An event chain is a sequence of listeners emitting new events to trigger subsequent listeners.

~~~mermaid
flowchart LR
    A[OrderPlaced] --> B[PaymentListener]
    B --> C[PaymentAuthorized]
    C --> D[InventoryListener]
    D --> E[InventoryReserved]
    E --> F[ShippingListener]
    F --> G[ShipmentCreated]
    G --> H[NotificationListener]
~~~

Looking at each listener in isolation, each module has only a small responsibility. Together, however, they form a sequential workflow. Without documentation or a process model, it is not easy to tell:

- Are all steps mandatory?
- Which steps can run in parallel?
- Which event marks the final outcome?
- If Inventory fails, does Payment need compensation?
- If `ShipmentCreated` arrives late, what state is Order in?
- Who decides the workflow is complete?

When a single event has multiple listeners, branching becomes even more dispersed. One listener might send an email, another updates a projection, and another emits the next command. Those side effects may not carry equal criticality, yet all are triggered by a single event.

Map out event flow diagrams for critical processes. Diagrams should show events, producers, listeners, side effects, error branches, and terminal points—not just class names.

## 5. Distinguishing events, commands, and workflow state

One cause of hidden flows is using events to express both a fact that happened and a request to perform the next step.

| Concept | Meaning | Example |
|---|---|---|
| Event | A fact that has happened | PaymentAuthorized |
| Command | A request for a module to perform an action | ReserveInventory |
| Workflow state | Current position of the process | INVENTORY_PENDING |
| Outcome | Result of a step | InventoryReserved or InventoryReservationFailed |
| Compensation | Reversing action for a completed step | VoidPayment |

`PaymentAuthorized` should not be emitted merely to tell Inventory to start reserving stock. It is the fact that payment was authorized. If Inventory must be asked to act, that is a command or an API call to the module owning Inventory.

In a modular monolith, commands can be invoked through public module APIs; events notify interested modules of outcomes. When commands are externalized over a broker, request/reply semantics, retries, and idempotency must be clearly defined.

Separating these concepts clearly makes flows readable: who requests, who owns the action, which event confirms the outcome, and which state is waiting.

## 6. Signs a process manager is needed

A workflow may need a process manager when it exhibits one or more of these traits:

- Multiple steps must complete in order.
- Success and failure follow different branches.
- A step must wait for a response from another module or external service.
- Per-step timeouts and retries are required.
- Compensation is needed when a later step fails.
- You need to know what state the workflow is in after a restart.
- Completion criteria depend on multiple outcomes.
- Operators need one place to query, inspect, and intervene in workflows.

A process manager persists progress state and decides the next step based on incoming events/outcomes. It makes control flow explicit without owning the domain data of participating modules.

For example, an Order Process Manager can hold `sagaId`, `orderId`, current status, and completed steps. It issues the `AuthorizePayment` command, waits for `PaymentAuthorized`, and only then requests `ReserveInventory`.

The process manager should not access internal repositories of Payments or Inventory. Each module still owns its own domain model and data.

## 7. Choosing choreography vs. orchestration by complexity

| Criterion | Choreography | Orchestration/process manager |
|---|---|---|
| Short flow, few branches | Suitable | May be overkill |
| Many sequential steps | Hard to see the big picture | Easy to express ordering |
| Timeouts/compensation | Scattered rules | Can be managed centrally |
| Workflow state | Often unnecessary | Persisted explicitly |
| Module independence | High at coordination level | Modules remain independent via contracts |
| Operations | Must stitch logs/events together | Can look up by process ID |
| Risk | Invisible workflow | Process manager bloats into a domain god object |

You do not need to convert every event flow to orchestration. An event like `CustomerProfileChanged` can be listened to by multiple independent modules to update caches, search indexes, or analytics. Those reactions do not necessarily belong to a single workflow.

Conversely, a payment–reservation–shipping flow with compensation and timeouts usually needs an explicit state machine. Choose the model based on business rules and operational needs.

## 8. Clarifying workflow ownership

Every critical workflow needs an owner responsible for:

- Goals and completion conditions.
- Overall states and steps.
- State transition conditions.
- Timeouts, retries, and compensation.
- Handling late or out-of-order events.
- Manual review procedures.
- Metrics, dashboards, and runbooks.

The workflow owner does not necessarily own all participating data. For example, Order Process Manager can coordinate payment, inventory, and shipping while Payments still owns payment records, Inventory still owns reservations, and Shipping still owns shipments.

Documentation must distinguish the workflow owner from domain owners. Otherwise, the process manager easily turns into a dumping ground for every other module's rules.

## 9. Modeling a state machine instead of relying on implicit listener chains

A state machine describes valid states and accepted events/outcomes in each state.

Example order workflow:

| Current state | Event received | Next state | Action |
|---|---|---|---|
| STARTED | OrderPlaced | PAYMENT_PENDING | Send AuthorizePayment |
| PAYMENT_PENDING | PaymentAuthorized | INVENTORY_PENDING | Send ReserveInventory |
| PAYMENT_PENDING | PaymentFailed | FAILED | End failure branch |
| INVENTORY_PENDING | InventoryReserved | SHIPPING_PENDING | Send CreateShipment |
| INVENTORY_PENDING | InventoryReservationFailed | COMPENSATING | Send VoidPayment |
| SHIPPING_PENDING | ShipmentCreated | COMPLETED | Record completion |
| COMPENSATING | PaymentVoided | COMPENSATED | End compensation |
| COMPENSATING | CompensationFailed | MANUAL_REVIEW | Escalate for intervention |

Each state transition should have explicit conditions and durable persistence. When the process manager receives an event, it checks the current state and determines whether the event is valid.

Do not let a listener emit the next event on its own without checking workflow state if that step is part of a coordinated process. A duplicate or out-of-order event can advance the chain illegitimately.

## 10. Do not turn events into indirect function calls

Some systems emit events while actually using them as asynchronous function calls to hide dependencies. The caller emits an event and assumes a specific listener will immediately perform the needed action.

For example, an order confirmation API emits `OrderConfirmed` and returns success, whereas business rules actually require Inventory to reserve stock before the order is truly considered CONFIRMED. If Inventory is only an asynchronous listener, the response can return success before that critical condition is satisfied.

Ask:

- Does the caller immediately need the receiving module's result to make a decision?
- If the listener fails or does not run, should the original command still be considered successful?
- Is the result returned via an API, an outcome event, or a process status?
- Where can users check the progress status?

If the result is a mandatory precondition for command success, consider a synchronous module API or a workflow with a pending state and explicit outcome. Events are appropriate when the producer announces a fact that has occurred and consumers can react independently.

## 11. Keeping listeners small and easy to understand

A listener should make three things clear: which event it receives, what responsibility it executes, and what outcome (if any) it emits. Avoid listeners that simultaneously coordinate multiple modules, run cross-module queries, contain compensation logic, and send notifications.

Example of a locally scoped listener:

~~~java
@Component
class InventoryReservationListener {

    private final InventoryService inventory;

    InventoryReservationListener(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        inventory.reserve(
            event.orderId(),
            event.items()
        );
    }
}
~~~

This listener translates the event into an action belonging to the Inventory module. Reservation rules reside in `InventoryService`; the listener does not access Orders repositories or decide the entire workflow itself.

If a listener has to emit multiple follow-up events, check whether it is handling an independent reaction or orchestrating a state machine. In the latter case, move orchestration into a process manager so responsibility becomes visible.

## 12. Naming events to express business facts

Vague event names leave readers unsure of what happened or which step is allowed to proceed.

Names like `ProcessOrder`, `HandleCheckout`, `NextStep`, or `UpdateData` usually describe generic actions, not concrete facts. Prefer past tense or achieved states such as:

- `OrderPlaced`
- `PaymentAuthorized`
- `InventoryReserved`
- `ShipmentDispatched`
- `PaymentVoided`

Event names should answer "what happened?". Command names should answer "what needs to be done?". Events should not depend on listener ordering or consumer internal class names.

Payloads need enough identifiers for consumers to understand context: event ID, aggregate ID, correlation ID, causation ID, version, and minimal domain data. Do not pack the entire object graph to avoid coupling to internal models.

## 13. Creating correlation and process IDs across the flow

When a workflow spans multiple listeners, per-event logs are hard to stitch into a coherent story. Each workflow run should have a stable identifier, such as `processId` or `sagaId`. Events carry a correlation ID to link steps; a causation ID indicates which message directly produced the current event.

Distinguish:

| ID | Role |
|---|---|
| eventId | Identifies a specific event |
| processId/sagaId | Identifies a single workflow execution |
| correlationId | Links messages belonging to the same flow |
| causationId | Links the direct cause |
| aggregateId | Identifies the domain object |

Do not reuse `orderId` as `processId` if a single order can have multiple independent workflows such as fulfillment, refund, and return. Workflow identifiers must distinguish separate executions or process types.

Include these IDs in structured logs and traces. Do not put high-cardinality IDs in metric labels; metrics should group by event type, listener, state, and outcome.

## 14. Documenting event flows instead of only documenting events

Every event contract should have a schema, semantics, and producer/consumer details. For important workflows, also document the flow:

- Trigger starting the process.
- Sequential steps or parallel branches.
- Module owning each step.
- Events/commands between steps.
- States and state transition conditions.
- Timeouts, retries, and compensation.
- Completion criteria and failure states.
- Process ID/correlation ID.
- Metrics and runbooks.

Sequence diagrams or state diagrams help readers understand faster than a list of listeners. However, diagrams must stay updated alongside code. If manual docs quickly go stale, keep them close to the workflow-owning module and include documentation review in pull requests.

## 15. Observing workflows end-to-end

To operate a workflow, you need visibility at the business operation level, not just per listener.

Track:

- Number of active workflows by state.
- Age of the oldest active workflow.
- Completion duration by outcome.
- Timed-out workflow count.
- Retries per step.
- Compensation successes/failures.
- Workflows in `MANUAL_REVIEW`.
- Duplicate or out-of-order events.
- Publication backlog per listener.
- Outbox/broker backlog at each stage.

A dashboard can support lookup by process ID and display a timeline: received events, emitted commands, state transitions, retries, timeouts, and compensation. Even without a process manager, correlation IDs and tracing should be sufficient to connect related events.

Spring Modulith's Event Publication Registry tracks publications to each listener in the application. The registry does not represent the entire workflow or business process state by itself. Combine the registry with process state, logs, traces, and appropriate metrics.

## 16. Retries, timeouts, and compensation need an owner

If every listener retries independently without workflow rules, one step may loop indefinitely while other steps have already moved on. If timeouts are not tied to process state, an old timeout can trigger compensation after the workflow has already completed.

For coordinated workflows, the process manager needs to know:

- Which step is currently waiting.
- The deadline for that step.
- Attempt count and next retry time.
- Whether an outcome event has already been processed.
- Which steps have completed and may require compensation.
- Whether the workflow has reached a terminal state.

Each consumer must still be idempotent. A process manager does not replace an inbox/outbox, publication registry, or message delivery guarantees. It orchestrates business state; transport reliability still must be designed separately.

## 17. Transactions and side effects must not be hidden

An event chain can span multiple independent transactions. Do not assume the entire workflow executes in a single database transaction. Once a step commits, a failure in a later step cannot roll back earlier changes via a normal database transaction.

Distinguish:
- Producer's local transaction.
- Application event publication.
- Each listener's individual transaction.
- Outbox write and broker relay.
- External consumer transactions.
- Business-level compensation.

If a process manager updates state and emits the next command, ensure the state transition and intent to emit the command are persisted atomically, typically via an outbox. Consumers use an inbox to guard against duplicate processing. Never let orchestration code create uncontrolled dual-writes.

## 18. Testing to detect hidden flows

Unit tests for individual listeners can pass without proving the end-to-end workflow works. Test at multiple levels:

**Architecture/module tests**
- Modules depend only on published event contracts or APIs.
- No access to internal repositories of other modules.
- Dependency cycles are detected.

**Event contract tests**
- Events accurately express business facts.
- Payloads contain required identifiers and versions.
- Producers do not emit events before valid domain transitions occur.

**Workflow/scenario tests**
- Happy path traverses the expected steps.
- Failure branches reach the proper states and compensation.
- Timeouts, retries, and late events do not corrupt the workflow.
- Duplicate events do not produce double effects.
- Workflows can resume after process restarts if required.

**Operational tests**
- Workflows can be looked up by process ID.
- Alerts detect overdue workflows.
- Manual review has a documented runbook.
- Replays do not repeat unintended side effects.

Tests should assert final states and critical state transitions, not merely that an event was published.

## 19. Example: from implicit event chain to explicit workflow

Initial choreography flow:

~~~mermaid
flowchart TD
    A[OrderPlaced] --> B[PaymentListener]
    B --> C[PaymentAuthorized]
    C --> D[InventoryListener]
    D --> E[InventoryReserved]
    E --> F[ShippingListener]
    F --> G[ShipmentCreated]
    G --> H[OrderCompletedListener]
~~~

If Inventory fails, compensation logic might live in another listener listening to `InventoryReservationFailed`. If `VoidPayment` fails, yet another listener emits `PaymentVoidRetryRequested`. The process grows harder to understand because every branch is bolted on as an independent reaction.

Clearer orchestrated flow:

~~~mermaid
sequenceDiagram
    participant O as Orders
    participant M as Order Process Manager
    participant P as Payments
    participant I as Inventory
    participant S as Shipping

    O->>M: OrderPlaced
    M->>P: AuthorizePayment
    P-->>M: PaymentAuthorized
    M->>I: ReserveInventory
    I-->>M: InventoryReserved
    M->>S: CreateShipment
    S-->>M: ShipmentCreated
    M->>M: Mark COMPLETED
~~~

The failure branch can also be expressed clearly:

~~~mermaid
sequenceDiagram
    participant M as Order Process Manager
    participant I as Inventory
    participant P as Payments

    M->>I: ReserveInventory
    I-->>M: InventoryReservationFailed
    M->>M: Mark COMPENSATING
    M->>P: VoidPayment
    P-->>M: PaymentVoided
    M->>M: Mark COMPENSATED
~~~

The process manager does not own payment or inventory business logic. It simply decides the next step based on outcomes and stores progress so it can be observed, retried, and recovered.

## 20. Roadmap for fixing the anti-pattern

You do not need to rewrite the entire event architecture at once. Reduce opacity one workflow at a time:

1. Pick a process that causes confusion or frequent incidents.
2. Map the current event flow from producers, listeners, and downstream consumers.
3. Identify mandatory steps, branches, timeouts, and compensation.
4. Record the module owner and side effects of each step.
5. Add correlation/process IDs and structured logging.
6. Write scenario tests for happy and failure paths.
7. If the workflow is complex, introduce a state machine and process manager in an explicit owning module.
8. Migrate steps to appropriate command/outcome contracts.
9. Add persistence/outbox/inbox and idempotency based on reliability requirements.
10. Update diagrams, runbooks, and metrics.
11. Remove legacy listener/event chains once the new flow is verified.

Keeping change scope small reduces risk. You can start by documenting and adding tests before altering the coordination structure.

## 21. Mistakes when fixing it

**Moving every event to orchestration.** This creates unnecessary process managers for independent reactions.

**Creating one giant process manager.** A single coordinator should not own all domain rules of Payments, Inventory, and Shipping. Split workflows along business boundaries.

**Using events to send commands while naming them like facts.** Consumers cannot tell requests apart from outcomes.

**Using correlation IDs instead of state persistence.** Correlation helps tracing, yet does not tell which steps committed or need resumption after restart.

**Only adding dashboards.** Good observability does not replace workflow modeling and ownership.

**Keeping orchestration logic inside listeners.** As branches and compensation grow, listeners become hard to test and prone to hidden side effects.

**Letting the process manager access other modules' repositories.** This breaks encapsulation and introduces new coupling.

**Skipping idempotency.** Orchestration does not prevent broker redelivery or listener retries.

## 22. Checklist for avoiding hidden business flows

- [ ] Every critical workflow has a clear trigger and completion condition.
- [ ] Events express facts that occurred; commands express action requests.
- [ ] Producers, consumers, and module owners are explicitly documented.
- [ ] Complex workflows have an event flow diagram or state machine.
- [ ] Sequential steps, parallel steps, and failure branches are shown.
- [ ] Timeouts, retries, and compensation have an owner.
- [ ] Process IDs/correlation IDs link steps together.
- [ ] Workflow state is persisted durably if recovery after restart is needed.
- [ ] Listeners stay focused on the owning module's responsibilities.
- [ ] Process managers do not access internal repositories of other modules.
- [ ] State transitions and next commands are recorded reliably.
- [ ] Inbox/outbox and idempotency protect against redelivery and duplicate side effects.
- [ ] Metrics and runbooks allow locating stuck workflows.
- [ ] Scenario tests cover success, failure, timeouts, and late-arriving events.
- [ ] Documentation is updated alongside event contract and workflow changes.

## 23. Principles for keeping workflows transparent

Application events reduce direct dependencies between modules, yet chains of listeners can hide a workflow when ownership, state, and documentation are missing. Choreography fits independent reactions; workflows with multiple steps, branches, timeouts, or compensation usually need a process manager to express coordination explicitly.

In Spring Modulith, keep event contracts in each module's published API, let each module own its data and actions, and use a process manager when overall progress must be tracked. Combining a state machine, process/correlation IDs, publication observability, idempotency, scenario tests, and runbooks makes business flows easy to understand, change, and recover when a step fails.
