# Defining Requirements, Use Cases, and Quality Attributes of an Order System

> Chapter: **Order Management Practice**

In the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module — learning to organize software using a layered architecture — system design should start from the problem to be solved. Before deciding to create controllers, services, repositories, or database tables, the team needs to understand who uses the order system, what they want to accomplish, which rules must be upheld, and what level of quality the system must achieve.

This lesson guides you on turning initial needs into verifiable functional requirements, use cases, and quality attributes. The running example is an online store that allows customers to place orders, pay, track, and cancel orders subject to conditions. The quality numbers in this lesson are illustrative targets for the team to discuss and confirm with stakeholders, not universal standards applicable to every product.

## 1. Start from the problem and stakeholders

A requirement such as "build an order management system" is still too broad to design. You need to identify whom the system serves and what the current problem is. For an online store, stakeholders may include:

| Stakeholder | Goal or concern |
|---|---|
| Customer | Browse products, place orders, pay, view status, and cancel orders when permitted |
| Customer support staff | Look up orders, explain status, and assist with handling exceptions |
| Warehouse staff | Receive picking requests, confirm packing, and update delivery status |
| Finance department | Reconcile payments, process refunds, and audit transaction history |
| Administrator | Manage access permissions, configurations, and monitor system activity |
| Payment system / shipping carrier | Exchange payment requests, transaction results, and shipping information |

Not all stakeholders are direct users. A payment provider or warehouse system is an external system with an integration contract, yet its behavior still affects the requirements and quality of the order system.

Before writing requirements, ask:

- Where are orders created from: website, mobile app, staff portal, or other sales channels?
- Can an order contain multiple products, multiple warehouses, or multiple shipping addresses?
- When is an order considered placed: when the request is recorded, when inventory is reserved, or after payment succeeds?
- Does the system allow cash on delivery, online payment, or both?
- When out of stock, when payment is declined, or when the customer cancels, how must status and inventory quantities change?
- Who is allowed to view, modify, or cancel an order?
- What are the expected transaction volume, peak hours, and operational requirements?

These questions clarify scope and prevent the team from silently assuming decisions that heavily impact the business.

## 2. Define system scope and boundaries

First, describe what the order system is responsible for and which parts belong to other systems. An example scope:

**In scope of the order system:**

- Accept order placement requests and identify the customer.
- Verify products, selling prices, and ordering conditions.
- Record order lines and prices at the time of placement.
- Coordinate inventory reservation, payment, and transition orders into fulfillment.
- Manage order status, look up history, and handle cancellations according to policy.
- Provide necessary information for warehouse, customer support, and reconciliation.

**May be out of scope or belong to integrated systems:**

- Manage the full product catalog and product content.
- Manage physical warehouse quantities in depth.
- Process card transactions and store sensitive payment information.
- Optimize delivery routes.
- Manage marketing campaigns and loyalty programs.

This boundary does not mean the systems are completely independent. The order system needs to retrieve product information, coordinate inventory reservation, and request payment, but it must clearly define which data it owns and which data it only references. For example, an order should store a snapshot of product name, code, and unit price at the time of placement so history does not change when the catalog updates prices later.

Simple context diagram:

```mermaid
flowchart LR
    Buyer[Customer] -->|Place order, view order, cancel| OMS[Order System]
    Staff[Staff] -->|Look up, process order| OMS
    OMS <-->|Products and prices| Catalog[Catalog System]
    OMS <-->|Reserve/release inventory| Inventory[Inventory System]
    OMS <-->|Payment request, result| Payment[Payment Gateway]
    OMS <-->|Delivery request, updates| Delivery[Shipping Carrier]
    OMS -->|Order events| Finance[Reconciliation & Reporting]
```

The diagram only shows the main interactions. Protocols, synchronous vs. asynchronous communication, and data ownership need to be confirmed during deeper analysis.

## 3. Write verifiable functional requirements

Functional requirements describe what behavior the system must provide. They should be written in user or business language, avoiding prematurely describing classes, tables, or endpoints before needed.

An initial set of functional requirements might be:

| ID | Functional requirement | Initial verification criteria |
|---|---|---|
| FR-01 | Customers can create an order from one or more products permitted for sale | The order is recorded with the right customer, order lines, quantities, and snapshot prices |
| FR-02 | The system checks inventory conditions before confirming ability to fulfill the order | Never confirms inventory reservation exceeding available quantity under inventory policy |
| FR-03 | The system can initiate payment and record the result | Each payment request is linked to the right order and has a trackable status |
| FR-04 | Customers can view their own orders and current status | A customer cannot read orders belonging to someone else |
| FR-05 | Customers can request order cancellation while the order is in an allowed status | The system rejects cancellation once the order has passed a non-cancellable business milestone |
| FR-06 | Authorized staff can update order processing steps | Only transitions status along allowed transitions |
| FR-07 | The system stores history of significant status changes | Before/after status, timestamp, and source of change can be identified |
| FR-08 | The system handles repeated order creation requests by idempotency key | Same key and same content do not create duplicate orders |

A good requirement must be clear about conditions, outcomes, and exceptions. "The system processes orders quickly" is not a functional requirement; it is a quality concern that needs its own context and metric.

## 4. Define business rules and order lifecycle

Functional requirements state what users can do. Business rules determine when that action is valid and how state changes.

For example, the team needs to agree on:

- When is the selling price locked in, and does it include taxes/fees?
- What is the minimum/maximum quantity in an order line?
- Can an order be created before payment?
- How long does an inventory reservation last, and what happens when payment expires?
- Can an order already packed or handed over to the carrier still be cancelled?
- Is a refund an order status or a separate payment workflow linked to the order?

You should not simply use a `status` field with arbitrary values without defining transitions. An example state machine:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CONFIRMED: Ordering conditions met
    PENDING --> REJECTED: Cannot fulfill order
    PENDING --> CANCELLED: Valid customer cancellation
    CONFIRMED --> PROCESSING: Warehouse starts processing
    PROCESSING --> SHIPPED: Handed over for shipping
    PROCESSING --> CANCELLED: Cancelled under exception policy
    SHIPPED --> DELIVERED: Delivered successfully
    SHIPPED --> DELIVERY_FAILED: Delivery failed
    DELIVERY_FAILED --> SHIPPED: Re-attempt delivery
    DELIVERY_FAILED --> RETURNED: Returned
    DELIVERED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
    RETURNED --> [*]
```

This is an illustrative model. A real system may have statuses like `PAYMENT_PENDING`, `PARTIALLY_FULFILLED`, `REFUND_PENDING`, or separate payment status and delivery status into distinct workflows. Do not force every progression into a single enum if they have independent lifecycles.

Some invariants to state explicitly:

- An order must have at least one valid order line.
- The quantity of each line must be greater than 0.
- Snapshot prices must not change simply because catalog prices change after placement.
- An order cannot be confirmed if mandatory conditions to fulfill the order are not satisfied.
- A successfully delivered order cannot return to processing status through the normal flow.
- Cancellation must release inventory reservations and handle payment/refunds according to policy, not merely change `status`.

## 5. Describe use cases

Use cases connect functional requirements to the steps an actor performs. A useful description typically includes: name/goal, primary actor, trigger, preconditions, success flow, alternative flows, postconditions, and related rules.

### Use case UC-01: Place Order

| Attribute | Description |
|---|---|
| Primary actor | Authenticated customer |
| Secondary actors/systems | Catalog, Inventory, Payment |
| Goal | Submit a purchase order for products and receive an order ID for tracking |
| Trigger | Customer confirms the shopping cart |
| Preconditions | Customer is permitted to place orders; cart has at least one line |
| Success postconditions | Order is recorded; inventory reservation/payment results are reflected with trackable status |
| Failure postconditions | No falsely confirmed order is created; temporary reservations or transactions are handled per recovery policy |

**Example success flow:**

1. Customer submits an order placement request with product lines, quantities, shipping address, and an idempotency key.
2. Presentation validates the request, extracts customer identity from the authenticated session, and converts it into a command.
3. Application loads necessary product/price data and verifies the customer can place an order.
4. Domain checks order invariants and creates order data with price snapshots.
5. Application coordinates inventory reservation and payment initiation according to the chosen workflow.
6. The system persists the order along with related statuses, returning the order ID and current status.
7. Customer uses the order ID to track progress.

**Alternative and exception flows:**

- A1: Malformed request or invalid quantity. Reject before creating the order and return an input error.
- A2: Product does not exist or is no longer for sale. Reject the order with an appropriate business error.
- A3: Insufficient inventory. Do not confirm the order; if partial reservation occurred, release it via compensation.
- A4: Payment provider declines payment. Order transitions to failed/pending state per policy; must not report as paid.
- A5: Payment provider times out, unclear whether the transaction succeeded. Query or handle callback by transaction reference/idempotency; do not blindly send a new charge request.
- A6: Client resends the same request due to timeout. Idempotency key returns the result of the recognized execution instead of creating another order.
- A7: Inventory or payment service is temporarily unavailable. Return a retryable status or record pending work per policy; do not claim the order is completed without required confirmation.

This use case shows that "placing an order" is not simply inserting a row into a table. It coordinates multiple rules and systems, so you must clearly define which point accepts the request, which point confirms the order, and which point completes payment.

### Use case UC-02: Cancel Order

| Attribute | Description |
|---|---|
| Primary actor | Customer owning the order or authorized staff |
| Trigger | Actor submits a cancellation request with a reason |
| Preconditions | Order exists; actor has permission; current status permits cancellation |
| Main flow | Load order, verify permission and status, record cancellation request, coordinate inventory release and payment handling |
| Postconditions | Order transitions status per policy; history and related effects are recorded |

If an order has already been delivered, cancelling it may no longer be appropriate; the customer needs a return/refund workflow. Separating cancel and return use cases keeps contracts and rules clearer.

## 6. From use cases to Application and API contracts

Once you understand the goal and business flow, you can design an Application contract independent of HTTP. Example command for the place order use case:

```java
public record OrderLineCommand(
    UUID productId,
    int quantity
) {}

public record PlaceOrderCommand(
    UUID customerId,
    List<OrderLineCommand> lines,
    String shippingAddress,
    String idempotencyKey
) {}

public record PlaceOrderResult(
    UUID orderId,
    OrderStatus status,
    BigDecimal total
) {}

public interface PlaceOrderUseCase {
    PlaceOrderResult execute(PlaceOrderCommand command);
}
```

In a Spring application, the controller can receive a request DTO, extract the customer ID from the authenticated principal, and call the use case:

```java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final PlaceOrderUseCase placeOrder;

    OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody PlaceOrderRequest request,
            @AuthenticationPrincipal CustomerPrincipal principal,
            @RequestHeader("Idempotency-Key") String key) {

        var command = new PlaceOrderCommand(
            principal.customerId(),
            request.lines().stream()
                .map(line -> new OrderLineCommand(
                    line.productId(), line.quantity()))
                .toList(),
            request.shippingAddress(),
            key);

        var result = placeOrder.execute(command);
        var body = new OrderResponse(
            result.orderId(), result.status().name(), result.total());
        return ResponseEntity.ok(body);
    }
}
```

The code snippet illustrates how contracts are translated, not a full production implementation. Request DTOs need validation for the order line list, quantities, address, and size limits; the use case must enforce business rules even when invoked from a message consumer or job. `customerId` is taken from the principal so clients cannot arbitrarily place orders under someone else's identity.

The HTTP contract and Application contract do not have to be identical. HTTP has headers, status codes, and JSON formatting; Application receives commands/results expressing business intent. This separation allows API changes with minimal impact on Domain and use cases.

## 7. Identify quality attributes

Functional requirements state what the system does. **Quality attributes** describe how well the system must operate in a given context. Attributes typically important for an order system include:

- **Performance:** response time and throughput under load.
- **Availability:** ability to serve during required operating hours.
- **Reliability:** ability to complete behavior correctly and recover when components fail.
- **Consistency and integrity:** no duplicate orders, no inventory reservations exceeding stock, no reporting payment success without confirmation.
- **Security and privacy:** protect customer data, order data, and operational permissions.
- **Scalability:** ability to scale load with customers, orders, and events.
- **Modifiability:** ability to change pricing, payment, or shipping policies with a controlled blast radius.
- **Observability:** ability to trace an order across steps and integrated systems.
- **Maintainability and testability:** ability to understand, modify, and verify each part of the system.

Do not simply write "the system must be fast, secure, and scalable." Those words are not testable. Each attribute should be tied to a stimulus, context, expected response, and measure.

## 8. Write measurable quality attribute scenarios

A quality attribute scenario typically has six parts:

1. **Source:** who or what component generates the stimulus?
2. **Stimulus:** what event or load occurs?
3. **Environment:** under what operating conditions is the system running?
4. **Artifact:** which component is affected?
5. **Response:** how should the system react?
6. **Response measure:** by what criteria is the response measured?

Illustrative examples for an order system:

| Attribute | Stimulus and environment | Expected response / sample measure |
|---|---|---|
| Performance | 500 order-status read requests per second during peak hours, data at expected volume | 95% of requests complete under 300 ms, 99% under 800 ms, measured at API gateway |
| Availability | One application instance stops during operating hours | Load balancer shifts traffic to healthy instances; order/lookup APIs continue serving per agreed SLO |
| Consistency | Two customers concurrently order a product with only one unit left | At most one reservation request is confirmed successfully; stock count never goes negative |
| Reliability | Payment provider times out after receiving a charge request | System retains an undetermined status, queries/reconciles by transaction reference, and does not double-charge |
| Security | Customer A attempts to read Customer B's order | Request is rejected; none of Order B's data is returned; access event is logged per policy |
| Modifiability | Add a second payment provider | New adapter can be implemented without modifying total-calculation rules or order lifecycle; gateway contract tests still pass |
| Observability | An order gets stuck in awaiting-payment status | All related logs/traces can be found by order ID/correlation ID and the last step can be identified |

Numbers like 500 requests/second or 300 ms are only examples to illustrate writing measurable scenarios. The team needs baselines, load forecasts, operational budgets, and user expectations to agree on real targets. Always specify where measurements are taken, request types, data sizes, and acceptable error rates.

## 9. Distinguish business consistency from technical transactions

An order system typically coordinates a database, inventory service, and payment provider. A Spring/JPA `@Transactional` only manages a transaction within the scope of its corresponding transaction manager, usually a single database. It does not automatically make HTTP calls to a payment provider or inventory service part of the same ACID transaction.

For example, do not assume the following snippet can roll back both the database and a collected charge:

```java
@Transactional
public void placeOrder(PlaceOrderCommand command) {
    Order order = createAndSaveOrder(command);
    paymentClient.charge(order); // External system
    inventoryClient.reserve(order); // External system
}
```

If the payment provider already charged the customer and then the database rolls back, the money is not automatically refunded. If inventory already reserved stock and the payment request fails, the system must release the reservation via a compensating workflow. A timeout also does not prove the external operation failed; you need to query status or handle callbacks.

A common design is:

1. Within a local database transaction, write the order in a pending status and write an outbox event.
2. After commit, a worker sends inventory reservation/payment requests or publishes events.
3. Record success/failure outcomes in a new transaction.
4. If a step fails after an earlier step succeeded, run the appropriate compensating action, such as releasing inventory or requesting a refund.
5. Use idempotency keys and transaction references to retry safely without creating duplicate effects.

This is an asynchronous workflow or saga at a high level. Not every system needs a saga; if the scope is a single database with no distributed integrations, a local transaction may suffice. Choose based on actual consistency boundaries.

## 10. Trace requirements to use cases and architectural decisions

A requirement is only useful when it can be linked to implementation and testing. Sample traceability matrix:

| Requirement | Use case | Related quality attributes | Design/testing direction |
|---|---|---|---|
| FR-01 Create order | UC-01 Place Order | Performance, integrity, reliability | API/Application use case; test order creation and price snapshots |
| FR-02 Reserve inventory | UC-01 Place Order, UC-02 Cancel Order | Consistency, concurrency | Inventory contract; concurrency and no-oversell tests |
| FR-03 Payment | UC-01 Place Order | Reliability, security, observability | Payment port/adapter; idempotency, timeout, and reconciliation tests |
| FR-04 Look up order | UC-03 View Order | Performance, privacy | Read API/projection; authorization and p95 latency tests |
| FR-05 Cancel order | UC-02 Cancel Order | Consistency, modifiability | Domain state transition; cancellation condition and compensation tests |
| FR-07 Status history | UC-01/02 and warehouse processing | Auditability, observability | Order history/events; test no lost history |

Traceability helps avoid choosing technologies because of trends without knowing which requirement they solve. For example, event-driven architecture is only justified when attributes such as integration decoupling, resilience, or asynchronous processing are genuinely needed and the team accepts the corresponding operational cost.

## 11. Prioritize and manage changing requirements

Not every requirement needs to be implemented immediately. You can use MoSCoW to discuss priority levels:

- **Must have:** order creation, basic condition checks, status recording, and access protection.
- **Should have:** status history, idempotency for order creation, staff support tools.
- **Could have:** delivery time estimates, advanced reporting, or additional sales channel integrations.
- **Won't have now:** features identified as out of scope for the current release.

Priorities must be confirmed with stakeholders. A security or data integrity requirement may be a Must have even though it is not a user-visible feature.

When requirements change, update the related use cases, rules, quality scenarios, API contracts, and tests. For instance, allowing cancellation after packing can affect warehouse workflows, inventory reservations, payments, and refunds; it is not merely adding an `if` condition in a controller.

## 12. From requirements to architectural layers

Requirements and use cases help define the responsibilities of each layer:

```mermaid
flowchart TD
    U[Actor / Client] --> P[Presentation<br/>HTTP request, validation, response]
    P --> A[Application<br/>PlaceOrderUseCase]
    A --> D[Domain<br/>Order, OrderPolicy, state rules]
    A --> R[Ports / Repository contracts]
    R -. implements .-> I[Infrastructure adapters<br/>JPA, Inventory, Payment]
    I --> DB[(Database)]
    I --> EXT[External systems]
```

- Presentation handles communication contracts and caller identity.
- Application orchestrates use case sequences, local transactions, and ports.
- Domain protects invariants, policies, and valid state transitions.
- Infrastructure implements storage and technical integrations.

Not every order system needs a large domain model or a fixed number of layers. If the business logic is simple, a leaner structure can be used. If rules and integrations are complex, clear boundaries make testing and change safer. The number of layers should reflect actual needs, not be a goal in itself.

## 13. Requirements checklist for an order system

Before starting detailed design, check:

1. Are actors, stakeholders, and each party's goals identified?
2. Are system scope and responsibilities of catalog, inventory, payment, and delivery clear?
3. Do functional requirements have IDs, conditions, and verifiable acceptance criteria?
4. Are order statuses, valid transitions, and cancellation conditions agreed upon?
5. Do use cases have actors, triggers, preconditions, main flows, exceptions, and postconditions?
6. Are decisions about price snapshots, inventory reservation, payment, refunds, and duplicate requests clear?
7. Do quality attributes have measurable scenarios with load context and specific measurement points?
8. Are performance/availability targets confirmed based on needs and operational capability?
9. Are local transaction boundaries and distributed integration steps clearly distinguished?
10. Are requirements traced to use cases, architectural decisions, and tests?

If important questions remain unanswered, record them as assumptions or decisions requiring stakeholder confirmation. Do not silently turn assumptions into system rules. A solid set of requirements helps the team know what to build, how to verify success, and which attributes the architecture must protect.

## Key takeaways

- Start from stakeholders, goals, and scope; clearly identify which data/business logic the order system owns and which systems it integrates with.
- Functional requirements describe behavior; business rules define conditions and state transitions; use cases describe main flows, exceptions, and outcomes.
- Quality attributes such as performance, availability, consistency, security, and modifiability should be described using scenarios with context and metrics.
- Numeric targets in examples are only initial assumptions; they must be confirmed against needs, baselines, and operational capacity.
- `@Transactional` typically protects a local database transaction; it does not automatically provide atomicity with a payment provider or inventory service.
- Use idempotency, outbox, reconciliation, and compensating actions when workflows span multiple systems and require safe recovery.
- Tracing requirements to use cases, architectural decisions, and tests keeps design aligned with real needs.
