# Choosing the Business Domain

*Define a hands-on problem realistic enough to demonstrate inter-module communication with Spring Modulith application events*

A hands-on project about application events needs multiple independent business areas, each owning its own data and rules, yet coordinating to complete a shared journey. If the chosen problem is too small, events become nothing more than a roundabout way of calling a few classes. If the system is too large, learners easily spend most of their time on authentication, UI, real payments, or infrastructure instead of understanding module boundaries and the event lifecycle.

The business domain chosen for this project is **the order processing workflow of a small-scale online store**. The problem includes ordering, inventory reservation, payment, fulfillment, notifications, and reporting capabilities. Each capability can become a Spring Modulith module that publishes events describing business facts and reacts to events owned by other modules.

## 1. Goals of Choosing the Business Domain

The business domain needs to create enough scenarios to practice:

- Identifying which module owns each aggregate, data, and business rule.
- Publishing application events after business changes are committed.
- Handling events with listeners in other modules without accessing the source module's repository.
- Distinguishing a command that requests an action from an event that notifies of a fact that has happened.
- Accepting eventual consistency in parts that do not need synchronous updates in the same transaction.
- Handling duplicates, retries, listener failures, and incomplete publications.
- Testing event chains, read model state, and module boundaries.
- Observing throughput, latency, backlog, and event delivery errors.

A suitable domain should make these questions arise naturally from business requirements. You should not add events just to have more events, nor split modules just to increase the number of packages.

## 2. Candidate Evaluation Criteria

Before deciding, evaluate candidate domains against the following criteria:

| Criterion | Question to Answer | Sign of Fit |
|---|---|---|
| Multiple business capabilities | Which parts own separate rules and data? | At least three capabilities with clear boundaries |
| Natural events | What facts occur that other modules need to know? | Events are past-tense and carry business meaning |
| Independence | Can parts change or run at different paces? | Some steps can be processed asynchronously |
| Consistency | Which parts need immediate transactions, and which accept delay? | Clear invariants and eventually consistent read models |
| Testability | Can success, failure, and retry be simulated? | Deterministic scenarios and reproducible test data |
| Implementation scope | Can a small slice be completed while still showing event flow? | Clear MVP without requiring real external services |
| Learning value | Does the problem reveal coupling, duplicates, and failure handling? | Multiple consumers and realistic failure branches |

A domain with many events is not automatically a good fit. There must be a business reason for modules to publish and consume events, and it must be clear where synchronous transactions are needed and where post-commit processing is appropriate.

## 3. Comparing Candidate Domains

| Business Domain | Pros for Practice | Limitations | Assessment |
|---|---|---|---|
| To-do list | Easy to understand, quick CRUD setup | Few business boundaries; events are usually simple change notifications | Too small for the main project |
| Online order processing | Includes ordering, inventory, payments, fulfillment, notifications, and reporting | Scope must be bounded to avoid building a full e-commerce platform | Best fit |
| Bank money transfer | Clear invariants and idempotency; many failure cases | Risk of learning inaccurate financial rules; high reconciliation and security demands | Better for a separate deep-dive exercise |
| Clinic appointment booking | Includes schedules, patients, reminders, and payments | Sensitive data and complex scheduling rules | Usable if domain expertise is clear |
| Content management | Includes authoring, publishing, search, and notifications | Event flow usually has fewer cross-module constraints | Suitable for a small project |

**Decision:** choose online order processing. This domain clearly demonstrates coordination across modules while still being buildable with simulated data, without needing real payment gateways or shipping carriers.

## 4. Chosen Business Context

An online store sells products with finite inventory quantities. A customer creates an order containing one or more order lines. The system validates order details, reserves inventory, simulates payment authorization, and creates a shipment request. The customer can track the order status through a read model.

Key roles:

- **Customer:** places orders, views status, and receives notifications.
- **Operations staff:** reviews rejected, failed, or manually handled orders.
- **Business modules:** each owns a portion of the rules and data.
- **Simulated external systems:** represent a payment gateway or shipping service within the learning scope.

Main journey:

1. The customer submits an order placement request.
2. The ordering module validates the data and creates the order in a pending-inventory state.
3. The inventory module receives the order-placed event and attempts to reserve stock.
4. If stock reservation succeeds, the workflow asks the payments module to authorize the transaction.
5. When payment is authorized, the fulfillment module creates a shipment.
6. The notifications and reporting modules update their own data from the appropriate events.
7. If a step fails, the workflow publishes a result event and performs the necessary compensating action.

## 5. Proposed Module Boundaries

Do not split modules by database table or technical layer such as controller/service/repository. Split by business capability and data ownership:

| Module | Responsibility | Owned Data | Example Published Events |
|---|---|---|---|
| ordering | Create orders, manage order lifecycle and status | Order, order line, order status | OrderPlaced, OrderCancelled, OrderCompleted |
| inventory | Manage stock quantities and reservations | StockItem, InventoryReservation | InventoryReserved, InventoryReservationRejected, InventoryReleased |
| payments | Manage payment requests and outcomes | Payment, payment status | PaymentAuthorized, PaymentRejected, PaymentRefunded |
| fulfillment | Prepare and track deliveries | Shipment, shipment status | ShipmentCreated, ShipmentDispatched, ShipmentDelivered |
| notifications | Send notifications for subscribed events | Notification delivery/status | NotificationFailed if that is a fact other modules care about |
| reporting | Build read models for lookup and analytics | OrderSummary, SalesProjection | Usually consumes events; only publishes events when it has its own business outcome |

Each module owns its own repositories and internal model. Other modules do not access internal repositories or tables to read data. When coordination is needed, the source module exposes an event contract or an allowed module API.

notifications and reporting are typical consumers: they react to events without becoming the owners of order, inventory, or payment data.

## 6. Distinguishing Commands and Events in the Workflow

A command asks a module to perform an action; an event announces a fact that has already occurred. Distinguishing the two prevents turning an event bus into an unwieldy RPC bus.

| Description | Type | Example |
|---|---|---|
| Request to reserve 2 items for an order | Command | ReserveInventory |
| Inventory has been successfully reserved | Event | InventoryReserved |
| Request to authorize payment | Command | AuthorizePayment |
| Payment has been authorized | Event | PaymentAuthorized |
| Request to create a shipment | Command | CreateShipment |
| Shipment has been created | Event | ShipmentCreated |

A command has a target recipient and an expected processing outcome. An event is an immutable fact that interested consumers can process independently. You can use a module API to send commands and application events to publish outcomes. Do not name a request something like PaymentAuthorizationRequested and treat it as an already-occurred event if it is actually a command to be executed.

## 7. Event Contracts for the First Slice

Initial events should be small, immutable, and carry enough data for consumers to do their work without reading the source module's internal tables.

~~~java
import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
    UUID eventId,
    UUID orderId,
    UUID customerId,
    Instant occurredAt
) {}

public record InventoryReserved(
    UUID eventId,
    UUID orderId,
    UUID reservationId,
    Instant occurredAt
) {}

public record InventoryReservationRejected(
    UUID eventId,
    UUID orderId,
    String reasonCode,
    Instant occurredAt
) {}

public record PaymentAuthorized(
    UUID eventId,
    UUID orderId,
    UUID paymentId,
    Instant occurredAt
) {}
~~~

These records are illustrative contracts for the project. In real code, place event contracts in a package/API that consumers are allowed to depend on according to the module structure. Do not include JPA entities, lazy relations, secrets, card details, or entire aggregates in the payload.

eventId identifies a single event emission and must stay the same during retry/resubmit. orderId correlates events belonging to the same workflow. occurredAt is when the business fact occurred, not when the consumer processes it.

## 8. Main Event Flow

A slice can be implemented following this sequence:

~~~mermaid
sequenceDiagram
    participant API as API
    participant O as ordering
    participant I as inventory
    participant P as payments
    participant F as fulfillment
    participant N as notifications
    participant R as reporting

    API->>O: PlaceOrder
    O->>O: Commit Order
    O-->>I: OrderPlaced
    I->>I: Reserve stock
    I-->>O: InventoryReserved
    O->>P: AuthorizePayment
    P->>P: Commit Payment
    P-->>O: PaymentAuthorized
    O->>F: CreateShipment
    F->>F: Commit Shipment
    F-->>N: ShipmentCreated
    F-->>R: ShipmentCreated
    O-->>R: OrderCompleted
~~~

The diagram illustrates business relationships; not every command call has to go through an event. ordering can orchestrate steps using an application service/process manager: receiving outcome events, updating order status in a transaction, and calling the target module API for the next command. Modules still publish their own events after their data commits.

You do not need to implement the entire chain right from the start. Begin with OrderPlaced → InventoryReserved and a simple projection, then add payment and fulfillment.

## 9. Business Rules and Invariants

A hands-on domain needs rules concrete enough to test. Proposed invariants:

- An order must have at least one order line and each line's quantity must be greater than 0.
- A reservation must not reserve more quantity than available stock.
- The same orderId must not create duplicate active reservations.
- Only orders with reserved inventory may move to payment authorization.
- Only an authorized payment allows creating a shipment.
- A shipment must not transition to delivered before being created and dispatched.
- Duplicate events must not increase reserved quantities or create extra payments/shipments.
- Out-of-order events must be rejected, deferred, or handled according to explicit version/state rules.

Invariants belong to the module that owns the data. For example, only inventory decides whether stock is sufficient and creates reservations; ordering does not read the stock table directly to decide. payments decides the payment outcome; ordering only reacts to PaymentAuthorized or PaymentRejected.

## 10. Eventual Consistency and Order Status

Not every read model updates immediately within the order placement transaction. After OrderPlaced commits, a projection may take a short moment to receive the event and display the updated status. The UI or API needs to represent intermediate states such as:

- PENDING_INVENTORY
- PENDING_PAYMENT
- READY_FOR_FULFILLMENT
- SHIPPED
- COMPLETED
- CANCELLED
- REQUIRES_ATTENTION

These are states of the order workflow, not necessarily a shared enum for all modules. Inventory, payment, and fulfillment have their own state machines. Do not force modules to share a single combined status table, as that blurs ownership.

Read models in reporting can update after receiving events. Users need to know whether a status is final or still pending; the API can return 202 Accepted for asynchronous workflows and provide a lookup endpoint by orderId.

## 11. Handling Failure Branches and Compensating Actions

Business flows are not only happy paths. For example:

| Scenario | Event/Outcome | Next Action |
|---|---|---|
| Insufficient stock | InventoryReservationRejected | Order is rejected or cancelled |
| Payment declined | PaymentRejected | Ask inventory to release the reservation |
| Temporary shipment creation failure | Incomplete publication/listener | Bounded retry and observability |
| Customer cancels before payment | OrderCancelled | Release reservation if still held |
| Notification provider error | NotificationFailed or failed delivery status | Retry notification independently, do not roll back order |

A compensating action is a new business operation, such as ReleaseInventory, rather than deleting past event history. Once a payment has been captured, refunding requires a separate workflow and an event such as PaymentRefunded.

Do not let email sending failures roll back an order placement transaction if email is not a mandatory condition for accepting the order. The criticality of each consumer must be determined by the business.

## 12. MVP Scope and Deferred Parts

To complete the project incrementally, divide the scope into slices:

**MVP**

- Create an order and publish OrderPlaced.
- Inventory handles the event, reserves stock, or publishes InventoryReservationRejected.
- Ordering updates order status based on the inventory outcome.
- Reporting builds an order status projection.
- Use @ApplicationModuleListener for appropriate listeners and verify post-commit processing.
- Test duplicates, listener failures, and incomplete publications.

**Extensions**

- Add simulated payment and shipment.
- Add a notification consumer.
- Externalize an event to a broker to test the adapter.
- Add bounded retries, DLQ/quarantine, and resubmission.
- Add event versioning, idempotency inbox, and observability.
- Build a new projection generation and replay test data.

**Out of Initial Scope**

- Real payment gateways or storing card data.
- Real shipping carrier integrations.
- Full taxation, e-invoicing, and accounting.
- Multi-warehouse, complex pricing engines, and promotion engines.
- Enterprise authorization systems or a complete e-commerce storefront UI.

This boundary keeps the focus on application events and module boundaries. Simulated adapters can be used for payment/shipping to test outcomes without depending on external services.

## 13. Module Structure in Spring Modulith

A conceptual package structure:

~~~text
com.example.shop
├── ordering
│   ├── Order.java
│   ├── OrderRepository.java
│   ├── PlaceOrder.java
│   ├── OrderEventListener.java
│   └── events
├── inventory
│   ├── StockItem.java
│   ├── InventoryReservation.java
│   ├── InventoryService.java
│   └── events
├── payments
│   ├── Payment.java
│   ├── PaymentService.java
│   └── events
├── fulfillment
│   ├── Shipment.java
│   ├── FulfillmentService.java
│   └── events
├── notifications
│   └── NotificationListener.java
└── reporting
    ├── OrderSummary.java
    └── OrderProjectionListener.java
~~~

Package names and event contract placement can vary by project conventions. The principle is that APIs/event contracts are published intentionally; internal implementations and repositories remain owned by each module.

You can use ApplicationEventPublisher to publish events in a use case and @ApplicationModuleListener for asynchronous post-commit processing:

~~~java
@Service
class PlaceOrder {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    @Transactional
    OrderId handle(PlaceOrderCommand command) {
        Order order = Order.place(command);
        orders.save(order);
        events.publishEvent(order.toOrderPlacedEvent());
        return order.getId();
    }
}
~~~

This example only illustrates the idea. Events must be recorded within the publisher's transaction; listeners are configured with the desired semantics. Do not publish events from code running outside a transaction and expect the registry to recover an uncommitted business change.

## 14. Data Boundaries and Ownership

Each module is the source of truth for its own data:

- ordering does not directly update inventory stock.
- inventory does not modify order status.
- payments does not access the order repository to decide payment status.
- fulfillment does not read internal payment tables.
- reporting only maintains query projections and does not become an alternative source of truth.
- notifications does not decide an order succeeded just because an email was sent.

If a module needs data from another module, use an event contract or an appropriate public API. Avoid sharing entities or repositories because that creates runtime coupling and causes internal schema changes to break consumer modules.

## 15. Data and Privacy

A learning project should use simulated data. Events should only carry information needed by consumers:

- Customer and order IDs instead of full identifying details.
- Product codes, quantities, and values required by the contract.
- Do not include passwords, tokens, card numbers, or credentials in events.
- Limit shipping addresses and personal data in events used for reporting.
- Log event ID, event type, and correlation ID; do not log the full payload.

When adding externalization, clearly define which consumers are allowed to receive each field. Message brokers and the publication registry also store data that requires access control and retention policies.

## 16. Business Domain Acceptance Scenarios

Before moving to detailed design, confirm the chosen domain satisfies these scenarios:

1. A valid order is created and publishes exactly one OrderPlaced after commit.
2. Inventory reserves stock and publishes InventoryReserved.
3. If inventory is insufficient, it publishes a rejection result and the order does not move to payment.
4. The reporting listener updates the read model after receiving events.
5. A failing listener does not lose the publication and can recover according to policy.
6. Redelivering the same event does not create duplicate reservations or projections.
7. Out-of-order events do not cause an aggregate to transition to an invalid state.
8. One failing consumer does not prevent another independent consumer from processing its event.
9. Event counts, listener failures, backlog, and processing time can be observed.
10. The flow can be tested with Spring Modulith test support without real payment/shipping services.

If these scenarios cannot yet be described with concrete test data and expected results, clarify the business domain before writing code.

## 17. Project Implementation Plan

A logical implementation order:

1. Write the glossary and business rules for orders, inventory, and simulated payments.
2. Define aggregates, states, and invariants owned by each module.
3. Create the ordering, inventory, and reporting modules with clear APIs.
4. Publish OrderPlaced inside the order placement use case transaction.
5. Handle events with listeners and publish inventory results.
6. Update order status via result events without accessing the inventory repository.
7. Build projections in reporting and test eventual consistency.
8. Add inbox/idempotency, retries, and failure testing.
9. Add simulated payment/fulfillment and compensating actions.
10. Add externalization, broker integration, metrics, alerts, and runbooks once the internal slice is stable.

Each step should have tests proving module contracts and event behavior before moving on to the next step.

## 18. Key Takeaways

- Choose online order processing because it has multiple independent business capabilities and naturally occurring events.
- Split modules by data ownership and business rules, not by database tables or technical layers.
- Use events to announce facts that happened; use commands/module APIs to request actions.
- Start with the OrderPlaced → inventory reservation → projection slice, then expand to payment and fulfillment.
- Define invariants, intermediate states, eventual consistency, and compensating actions before writing listeners.
- Event contracts need stable IDs, minimal payloads, and no dependency on internal entities.
- Design tests for success, failure, duplicates, out-of-order delivery, and incomplete publications.
- Keep payment/shipping simulated in the MVP so the focus stays on Spring Modulith application events.

The order processing domain provides a problem realistic enough to practice inter-module communication while still being boundable into small slices. Once business boundaries, event contracts, and invariants are defined upfront, the remaining parts of the project can consistently focus on publishers, listeners, transactions, the registry, retries, testing, and observability.
