# Should You Use Events?

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events are a way for modules to react to business occurrences without calling each other's implementations directly. However, events do not automatically make an architecture better. They add dispatch mechanisms, transaction boundaries, asynchronous processing, retries, idempotency, observability, and contract governance. If a direct call already expresses the relationship accurately and meets the requirements, adding an event may only make the system harder to understand.

The question **"Should you use events?"** should be answered based on the nature of the interaction: whether the caller needs an immediate result or is simply announcing something that has happened; whether the parties need independence in deployment and processing time; how many consumers there are; how strong the consistency requirement is; and whether the team can operate retries, duplicates, backlogs, and event contracts.

Events are appropriate when a module publishes a business fact so that one or more other modules can independently decide how to react. Direct calls are appropriate when a use case needs to ask a collaborator to perform an action and requires an immediate result to continue or reject the transaction. Choosing the right mechanism helps keep module boundaries clear without introducing unnecessary complexity.

## 1. Distinguish what is happening: request or event?

Before choosing a technology, identify the meaning of the message.

- **Command:** asks a component to perform an action. For example, ReserveInventory or CapturePayment.
- **Event:** announces something that has happened. For example, OrderConfirmed or PaymentCaptured.
- **Query:** requests data so the caller can make a decision. For example, GetAvailableInventory.

A command typically has one owner responsible for executing it and returning a result. An event describes a fact that has already occurred; zero, one, or many consumers may be interested. A query usually requires an answer within the current flow.

Do not name a command as an event just to use a publisher. ReserveInventoryRequested may be a command if the recipient is being asked to reserve inventory. InventoryReserved is an event if the inventory reservation has completed. If a consumer receives an event but actually has to decide whether to perform an action, clarify whether it is a command or a fact.

## 2. Three common communication options

In Spring Modulith, you can choose between direct calls through a public API, application events within the same application context, or integration events through a broker.

| Communication approach | Meaning | When appropriate |
|---|---|---|
| Direct call | Caller invokes a public API and receives a result | Immediate result needed, clear dependency relationship |
| In-process application event | Producer publishes a fact for listeners in the application | Multiple independent reactions, caller should not know consumers |
| Broker/integration event | Publishes a contract for independent services or systems | Need decoupled deployment, transport, or external processing |

Do not treat these three approaches as mandatory maturity levels. An application can use direct calls for use cases requiring immediate feedback, application events for internal reactions, and a broker for external integration. What matters is that each boundary uses a mechanism with the right semantics.

## 3. When should you use direct calls?

A direct call is usually the clearest choice when the caller needs the result to decide the next step. For example, Checkout needs to verify a credit limit before accepting an order. If the result from the Credit module immediately determines whether the use case succeeds or fails, calling a public API can be easier to understand than emitting an event and waiting for a response through a separate flow.

Prefer a direct call when:

- The caller needs a synchronous result to continue or stop the use case.
- There is a clear collaborator responsible for handling it.
- The action is part of the same business process and needs immediate feedback.
- Decoupling the processing to a different time adds no value.
- The number of consumers and ownership are already clear.
- Consistency requires the caller to observe the result before completing.

Example:

~~~java
@Service
class CheckoutService {

    private final CreditLimit creditLimit;

    CheckoutService(CreditLimit creditLimit) {
        this.creditLimit = creditLimit;
    }

    public CheckoutResult checkout(CheckoutCommand command) {
        CreditDecision decision =
            creditLimit.authorize(command.customerId(), command.total());

        if (!decision.approved()) {
            return CheckoutResult.rejected(decision.reason());
        }

        return CheckoutResult.accepted(command.orderId());
    }
}
~~~

This example illustrates a call through an abstraction/public API. If two modules reside in the same Spring Modulith application, the dependency must adhere to the module API and the dependency direction permitted by the architecture. A direct call does not mean accessing another module's repository or internal packages.

## 4. When should you use events?

Events are appropriate when the producer has completed an occurrence and does not need to know everything consumers will do with it. For example, an Order is confirmed; Inventory can reserve stock, Notification can send a notification, and Analytics can update a projection. The producer does not need to invoke each implementation sequentially to fulfill the Order module's responsibility.

Signs that an event brings value:

- One event has multiple independent consumers.
- Consumers can be added or changed without the producer knowing the implementations.
- The producer only needs to publish the fact that has occurred.
- Some reactions can take place after the source transaction commits.
- Consumers can process at a different time and accept eventual consistency.
- Modules have separate ownership and communicate through a public contract.
- Decoupling processing time helps reduce latency or isolate failures.

For example, after an Order is confirmed, sending the confirmation email does not necessarily have to happen inside the customer's request. The Notification module can process it after commit. The producer does not need to depend on the mail provider or template logic.

An event has value when it represents a fact with business meaning. Do not emit an event merely to replace a method call with an indirect mechanism.

## 5. Quick decision tree

You can use the following questions to choose a mechanism:

~~~mermaid
flowchart TD
    A["Does the caller need an immediate result to decide?"] -->|Yes| B["Use direct call/public API"]
    A -->|No| C["Does the message describe a fact that already happened?"]
    C -->|No| D["This is a command or query; use an appropriate API/command flow"]
    C -->|Yes| E["Are there independent consumers or multiple reactions?"]
    E -->|No| F["Consider a simpler direct call"]
    E -->|Yes| G["Can consumers accept delayed processing/eventual consistency?"]
    G -->|Yes| H["Use events; define durability and retries"]
    G -->|No| I["Keep synchronous orchestration or design a workflow with explicit outcomes"]
~~~

The decision tree is an initial guide, not a rigid rule. An event can be used even when there is only one consumer if it represents an important business boundary and the consumer needs independence. Conversely, multiple consumers do not automatically mean you must use a broker; internal application events may be sufficient.

## 6. Where do events reduce coupling?

With a direct call, the caller typically knows the collaborator's API and may depend on its response time, exceptions, or availability. When using events, the producer only needs to know the event contract and the publishing mechanism. Consumers subscribe on their own and own the subsequent actions.

Example:

~~~mermaid
flowchart LR
    subgraph Direct["Direct calls"]
        O1["Order"] --> I1["Inventory API"]
        O1 --> N1["Notification API"]
        O1 --> A1["Analytics API"]
    end
    subgraph Events["Event publication"]
        O2["Order"] --> E["OrderConfirmed"]
        E --> I2["Inventory listener"]
        E --> N2["Notification listener"]
        E --> A2["Analytics listener"]
    end
~~~

In the event model, Order does not need to import or call each listener. However, coupling still exists at the contract level: consumers must understand the event type, schema, semantics, and version. If the producer changes the meaning of the event, consumers can be affected even without a compile-time dependency.

Events reduce implementation and ownership coupling when the contract is well designed. They do not eliminate data, semantic, temporal, or operational coupling.

## 7. Do events actually need to be asynchronous?

No. Application events in Spring are not always asynchronous by default. With the default event multicaster, standard listeners usually run synchronously on the publishing thread. Configuring an executor or listener annotation can change this behavior.

Distinguish between:

- **Event-driven:** communication is triggered by an event.
- **Asynchronous:** the producer does not wait for the listener to finish within the same call stack.
- **Durable messaging:** messages or publications are persisted durably to recover from failures.
- **Distributed messaging:** events are transmitted across process/network boundaries.

An event can be processed synchronously within the same process. A message broker can be used such that consumers process nearly instantaneously while remaining process-independent. Do not infer durability solely from the fact that a listener runs asynchronously.

Choose async when the consumer does not need a result within the request and the system tolerates latency. If the caller must know that inventory reservation succeeded before confirming the order, you cannot simply turn inventory reservation into an async event and treat the order as completed without an appropriate workflow or intermediate state.

## 8. When are events within the same Spring Modulith sufficient?

If the producer and consumer are application modules within the same application, internal application events can be a suitable choice. The producer publishes the event via the Spring event publisher; listeners in receiving modules react via the contract.

Example:

~~~java
public record OrderConfirmed(
    String orderId,
    Instant occurredAt
) {}
~~~

~~~java
@Service
class OrderApplicationService {

    private final ApplicationEventPublisher events;

    OrderApplicationService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void confirm(Order order) {
        order.confirm();
        events.publishEvent(new OrderConfirmed(
            order.getId(),
            Instant.now()
        ));
    }
}
~~~

~~~java
@Component
class InventoryOrderListener {

    private final InventoryApplicationService inventory;

    InventoryOrderListener(InventoryApplicationService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        inventory.reserveFor(event.orderId());
    }
}
~~~

This condensed example illustrates a public event contract and a listener in the receiving module. In a real application, you should use a managed Clock, appropriate DTOs, and transaction/listener configuration matching the Spring Modulith version in use. `@ApplicationModuleListener` has specific semantics regarding async and transactional event listeners; verify the actual configuration before assuming execution timing.

If there is only one consumer, no requirement to decouple timing, and a direct call is easier to understand, a public API can be the simpler choice. If the event expresses an important fact and another module needs to react independently, application events help preserve cleaner ownership.

## 9. When do you need a broker or integration event?

Not every application event needs to go through a broker. A broker makes sense when communicating across process/network boundaries, when consumers deploy independently, when buffering messages with transport semantics, or when integrating with external systems.

Consider a broker when:

- Producer and consumer have separate deployment lifecycles.
- Consumers do not live in the same application context.
- Buffering is needed when consumers are temporarily unavailable.
- Partitioning, consumer groups, replay, or transport-level throughput are needed.
- Multiple systems need to receive an integration contract.
- Availability isolation between services is required.

When using a broker, you must also manage schema compatibility, authentication/authorization, networking, retries, redelivery, ordering, DLQ, observability, and cluster operations. Do not introduce a broker just to feel "microservice-ready" if modules are still deployed together and application events meet the requirements.

## 10. When should you not use events?

Events are usually an unsuitable choice in the following cases:

- The caller needs an immediate answer and there is no designed asynchronous workflow.
- The interaction is just a simple internal step with a single collaborator and no need for decoupling.
- Consumers must be invoked in a strict order to produce a single outcome, yet the event flow lacks clear orchestration.
- The system cannot accept eventual consistency or intermediate states.
- The event merely disguises a command/query without carrying the meaning of a fact.
- There is no capability to operate retries, duplicates, backlogs, or message failures.
- Payloads and schemas are unstable, and consumers lack a versioning strategy.
- The team cannot observe events end-to-end or identify an owner when processing fails.

In particular, do not use events to avoid designing an API. An OrderService emitting CheckCustomerCredit and waiting for some listener to update a result can make the flow harder to trace than a direct call. If an async workflow is genuinely needed, model states, correlation, timeouts, compensation, and outcomes explicitly.

## 11. Avoid events for queries needing immediate results

A query needs an answer at the time of the call. If Checkout needs the current price or credit limit to decide whether to accept a request, a query API is usually clearer than publishing a CreditLimitRequested event and waiting for CreditLimitChecked.

A query can be cached or optimized independently. Turning a query into an event requires correlation IDs, reply events, timeouts, reply routing, pending states, and late-reply handling. That is a request/reply messaging pattern, not a simple event notification.

Use request/reply over a broker when there is a clear architectural reason such as network boundaries, protocols, or fault tolerance. If you only need to call a module within the same application, a synchronous public API is usually easier to understand and test.

## 12. Avoid events to orchestrate a synchronous chain of actions

Suppose an order confirmation process must check inventory, reserve stock, charge payment, and confirm payment before returning a result. If every step is emitted as an event and each listener emits the next event, the caller struggles to know whether the process has finished or what state it is in.

For a process with ordering and an aggregated outcome, consider:

- An application service orchestrating via public APIs.
- A process manager or saga with explicit state if the process is long-running and asynchronous.
- Commands for requests to perform actions.
- Events for facts after each step completes.
- Explicitly modeled timeouts, retries, and compensation.

Do not use an anonymous event chain to replace orchestration. Events can serve as signals between steps, but a component is still needed to take responsibility for overall progress when the business requires it.

## 13. Transactions and reliability: events do not guarantee delivery by themselves

Publishing an application event does not automatically guarantee that the message will be processed exactly once or survive a process crash. Reliability depends on listener type, transaction phase, persistence registry, outbox, or broker adapter.

You need to answer:

- Which transaction is the event published in?
- Does the listener run before or after commit?
- What happens if the transaction rolls back?
- If the listener fails after the source commits, who retries it?
- Where is the publication state persisted durably?
- Can consumers receive duplicates?
- Do the business effect and the inbox/dedup marker commit atomically?
- If an external API times out with an unknown outcome, how do you reconcile?

With Spring Modulith, the Event Publication Registry tracks publications to transactional listeners and can support detecting and recovering incomplete publications according to configuration. It is not a distributed transaction spanning every consumer or external system. For external messaging, a transactional outbox and consumer idempotency may be required.

Do not promise exactly-once solely because you use events or a broker. Practical designs typically require at-least-once delivery combined with idempotent consumers.

## 14. Events and eventual consistency

When consumers process after the producer commits, two modules may temporarily observe different states. For example, Order is already CONFIRMED while Inventory has not yet recorded the reservation. This is eventual consistency.

Events fit when the business tolerates that window and the system exposes transparent states. The UI or API can return CONFIRMATION_PENDING or PROCESSING while consumers finish. If the business requires that an order can never be CONFIRMED without stock reserved, adjust the state model or use synchronous orchestration.

Evaluate eventual consistency by:

- Maximum acceptable latency.
- UI/API behavior during the pending window.
- Success/failure state transition conditions.
- Retries and completion deadlines.
- Compensation if a subsequent step fails.
- Reconciliation procedures when events are stuck or consumers stop.

Do not merely say eventual consistency will converge on its own. Describe the timing, intermediate states, and procedures when it fails to converge.

## 15. Event contracts and ownership

A public event is a contract. The module emitting the event is responsible for its meaning and schema; consumers are responsible for reacting based on the parts of the contract they use.

The contract should define:

- Event type and business meaning.
- eventId, occurredAt, and correlation metadata.
- Required, optional, and nullable fields, along with units.
- Schema version and backward-compatibility change rules.
- Which fields/enums consumers are expected to ignore.
- Whether the payload carries a snapshot or a reference.
- Retention and sensitive data handling.
- Producer owner and list of consumers.

Do not publish entire entities or database rows as integration events. Create DTOs dedicated to the contract. Internal domain events can be more detailed, but they should not couple consumers to the producer's persistence structure.

## 16. Event fan-out and consumer cost

One event having multiple consumers keeps the producer from having to know each consumer. However, fan-out increases the number of tasks, failure points, and the blast radius of schema changes.

For example, OrderConfirmed is handled by Inventory, Notification, Analytics, and FraudDetection. If one consumer fails, the producer can still complete its use case; however, the operations team needs to know which consumer has not finished.

Before choosing fan-out, determine:

- Which consumers genuinely need the event.
- Which consumers are on the critical path and which are best-effort.
- Whether one consumer failing affects other consumers.
- Whether each consumer has its own retry and idempotency handling.
- Who owns alerts and backlogs.
- Whether a new consumer can be added without altering producer semantics.

Do not add a listener just to write a log or emit a metric if direct instrumentation suffices. Event fan-out carries operational cost; only create a consumer when it has distinct business or data responsibilities.

## 17. Check observability before choosing events

Events make execution flows more indirect. Without metadata and telemetry, root-cause analysis can be harder than with direct calls.

An event design needs at minimum:

- A unique eventId that remains stable across retries.
- A correlationId linking the business flow.
- A causationId if you need to know which event/command caused the current event.
- Structured logs at both producer and consumer.
- Metrics by eventType, consumer, and outcome.
- Trace context across supported boundaries.
- Dashboards for incomplete publications, outbox backlog, queue/lag, retries, and DLQ.
- An owner and runbook when consumers stop making progress.

Do not use eventId or customerId as high-cardinality metric labels. Avoid logging sensitive payloads. If the team cannot yet trace events end-to-end, consider keeping interactions simple and synchronous until operational capabilities are in place.

## 18. Cost and trade-off comparison

| Criterion | Direct call | In-process event | Broker event |
|---|---|---|---|
| Immediate result | Yes | Not by default; depends on listener | Usually no |
| Implementation coupling | Explicit and direct | Lower between producer/consumer | Lower across process boundaries |
| Processing order | Easy to express in call flow | Depends on listener and executor | Depends on transport/topology |
| Eventual consistency | Not required | Yes if handled post-commit/async | Usually yes |
| Durability | Follows transaction/call | Requires appropriate registry/persistence | Depends on broker and producer design |
| Retry/duplicate | Caller manages call failures | Requires listener/registry policy | Requires broker/consumer policy |
| Observability | Stack trace is usually direct | Requires correlation/tracing | Requires cross-service tracing |
| Operations | Usually simpler | Adds listener lifecycle | Adds broker and topology |
| Fan-out | Caller knows each collaborator | Natural within application context | Natural via subscriptions |
| Schema evolution | Compile-time checks can help | Must consider persisted events/replay | Requires explicit contract/versioning |

No single option wins across all criteria. Choose based on business requirements and operational capability, not architectural trends.

## 19. Decision example: order confirmation

Suppose when a customer places an order, the system needs to:

1. Validate data and pricing.
2. Confirm the order.
3. Reserve inventory.
4. Send a confirmation email.
5. Update analytics.

Not every step has to use the same mechanism.

- Validating data and pricing needs an immediate result: call a service/public API.
- Reserving inventory, if mandatory before confirming: use orchestration with an explicit result—either a direct call or a saga depending on timing and boundaries.
- Sending an email after the order is confirmed: events fit well because there is no need to block the response.
- Updating analytics: events fit well because the consumer is independent and can process with a delay.
- If sending events to an external system: use an integration contract and an appropriate durable delivery mechanism.

~~~mermaid
flowchart TD
    A["Checkout request"] --> B["Validate and price via API"]
    B --> C["Reserve inventory / required workflow"]
    C --> D["Commit OrderConfirmed"]
    D --> E["Publish OrderConfirmed event"]
    E --> F["Notification consumer"]
    E --> G["Analytics consumer"]
~~~

The diagram illustrates choosing multiple mechanisms within a single use case. Events are not the only option for the entire flow. If inventory reservation is asynchronous, the state machine must represent the order waiting for reservation and how failures are handled.

## 20. Anti-patterns to avoid

- **Events for every method call:** makes the flow indirect without meaningfully reducing coupling.
- **Event disguised as a command:** named like a fact, yet the consumer executes an unconfirmed request.
- **Unnecessary request/reply:** using events to obtain an immediate answer within the same process.
- **Ownerless event chain:** no process manager responsible for overall progress.
- **God event:** a single payload packed with many fields serving many purposes for every consumer.
- **Hidden synchronous dependency:** the producer assumes no dependency on consumers, yet a synchronous listener still slows down or fails the request.
- **Unobservable fire-and-forget:** no retries, registry, outbox, or alerts.
- **Lack of idempotency:** retries/redeliveries produce duplicate side effects.
- **Shared entity event:** consumers depend on the producer's persistence entity.
- **Premature broker:** adding a broker and topology when in-process events are sufficient.

When you encounter an anti-pattern, return to the questions of what the caller needs, what fact has occurred, and who owns the action. Sometimes the right fix is turning an event into a direct call; other times it is redesigning into a command, a process manager, or an integration event with a clear contract.

## 21. Decision process for using events

You can use the following steps during design reviews:

1. Describe the interaction in one sentence and identify whether it is a command, query, or fact.
2. Determine whether the caller needs an immediate result or only needs to announce what happened.
3. Identify the module that owns the action and data.
4. List the number of consumers and the degree of independence of each consumer.
5. Evaluate consistency requirements and maximum acceptable latency.
6. Choose direct call, in-process event, or broker event.
7. Define transaction phase, durability, and retries.
8. Define duplicate handling, idempotency, and ordering.
9. Design the event contract, versioning, and data minimization.
10. Define logs, metrics, traces, alerts, and ownership.
11. Test failure paths, rollbacks, replays, and unavailable consumers.
12. Document the rationale along with accepted trade-offs.

If there is no concrete benefit from using events, keep a direct call. If events help separate ownership and consumers can react independently, use events with proportional contracts and operational rigor.

## 22. Example of documenting an architectural decision

A short ADR might state:

~~~text
Decision: Publish OrderConfirmed as an application event.

Context:
Order confirmation has independent reactions in Inventory,
Notification and Analytics. Order does not need their completion
to return the confirmation result.

Consequences:
- Consumers own their reaction and may process after commit.
- Order does not call consumer implementations directly.
- Consumers must be idempotent and observable.
- Publication recovery and retry policy must be configured.
- The event contract requires versioning and compatibility tests.

Rejected option:
Directly invoking every consumer from Order would make Order
depend on each consumer's availability and implementation.
~~~

This example fits when consumers are truly independent and their outcomes are not synchronous preconditions for confirming the order. If Inventory reservation is a mandatory precondition before an order is confirmed, change the decision or model a stateful workflow.

## 23. Practical conclusion

Use events when a producer publishes a business-meaningful fact, there are independent consumers or multiple reactions that should be decoupled from the source use case, and the system accepts processing on separate timelines. Use direct calls when the caller needs an immediate result, there is a clear single collaborator, and consistency must be decided within the same flow.

With Spring Modulith, application events are a tool to preserve boundaries between modules within the same application; broker events are the option for process boundaries or independent systems. Both require clear contracts, transaction semantics, retries, idempotency, and observability commensurate with the required reliability.

A good decision is not turning as many interactions as possible into events. It is choosing the simplest mechanism that still satisfies the semantics, consistency, ownership, and operational capabilities of the business. When there is no clear benefit yet, direct calls via a public module API are usually a sensible starting point; when you need to publish facts for independent consumers to react to, events become the right choice.
