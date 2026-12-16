# Multi-User or Multi-System Coordinated Scenarios

A business workflow may require multiple users performing different roles and multiple systems exchanging data to complete. For example, a customer creates an order, a payment gateway confirms the transaction, an inventory service reserves items, warehouse staff prepares the package, a shipping carrier accepts handover, and a notification system updates the customer on status. Each component may behave properly when tested in isolation, yet the overall workflow can still fail due to wrong ordering, missing events, improper permissions, or inconsistent data across systems.

**Multi-user or multi-system coordinated business scenarios** test a business objective across actors, services, and data boundaries. Test cases must specify who performs each action, which system is responsible, what information is exchanged, which conditions must be satisfied, and what final outcomes must be observed. The test scope goes beyond whether individual APIs return success; it covers permissions, processing order, consistency, side effects, and recoverability when a component fails.

Within the scope of **VALIDATION_TESTING_TEST_DESIGN**, this technique turns cross-department or cross-service workflows into executable, traceable test cases. Designers must identify actors, systems, events, shared data, trust boundaries, synchronous and asynchronous points, and business invariants. Scenarios must be concrete enough to reproduce success flows, error branches, and critical interaction cases.

## 1. When Are Coordinated Scenarios Needed?

A coordinated scenario is needed when a business outcome depends on multiple actors or components. Common signs in requirements include:

- One user initiates a workflow while another approves or completes it.
- Multiple roles act on the same object with different permissions.
- One system sends a request and another processes it and returns a result.
- Data is replicated or synchronized across multiple services.
- One event triggers multiple downstream tasks.
- The workflow includes waiting steps, timeouts, retries, or compensating handling.
- Multiple users or processes can update the same data.
- The final outcome must be aggregated from multiple sources.

For example, a refund request may start from a customer, be reviewed by support staff, have transaction status verified by the order system, have the refund executed by the payment gateway, and have the result recorded by the accounting system. Testing only the payment gateway's refund API does not prove the overall workflow complies with policy.

### 1.1. Distinguishing multi-user and multi-system coordination

The two coordination dimensions are related yet distinct:

| Coordination dimension | Core question | Typical risks |
|---|---|---|
| Multi-user / multi-role | Who is permitted to perform which action on which object? | Wrong permissions, cross-tenant access, unauthorized approval, concurrent updates |
| Multi-system / multi-service | Which component sends, receives, and processes data? | Contract mismatch, lost events, timeouts, data drift, duplicate retries |
| Combined | How does a user action trigger a cross-system processing chain? | Permissions enforced in UI but bypassed in API; partial workflow; notifications mismatching state |

One scenario may need only multiple roles within one application. Another may need multiple services with no direct user interaction. In real workflows, both dimensions often appear together.

### 1.2. Defining the business goal before writing scenarios

Do not start with a list of APIs or screens. State the target business outcome, for example:

- An order is created and confirmed only after valid payment.
- An expense request is approved only by an authorized approver.
- A record is updated and related systems receive the same data version.
- A refund transaction is recorded exactly once even if callbacks are resent.
- A support request is routed to the right team and users see only data within granted scope.

This goal forms the basis for selecting actors, systems, data, and evidence to verify.

## 2. Identifying Actors, Roles, and Systems

A coordinated workflow needs a list of participants and their responsibilities. Actors may be users, internal services, external providers, schedulers, or event-processing jobs.

### 2.1. Listing actors and responsibilities

Example ordering workflow:

| Actor / system | Role | Actions or responsibilities |
|---|---|---|
| Customer | Initiator | Builds cart, submits order, pays, tracks order |
| Warehouse staff | Operations executor | Confirms picking, packing, and handover |
| Support staff | Support role | Looks up and handles requests per granted permissions |
| Order service | Order data coordinator | Creates orders, manages statuses, and emits events |
| Payment service / provider | Payment processor | Creates transactions, confirms or declines payments |
| Inventory service | Stock manager | Checks and reserves items, releases reservations |
| Shipping service / provider | Delivery manager | Creates shipments, updates pickup and delivery status |
| Notification service | Notification sender | Sends email, SMS, or in-app notifications |
| Message broker | Event transporter | Routes messages between components |

Not every actor is permitted to change business state. For instance, support staff may view orders and create handling requests, yet may not directly mark a payment as succeeded. Responsibilities must be tied to authoritative data sources.

### 2.2. Distinguishing roles from user identities

One user can hold multiple roles; multiple users can share one role. When designing tests, determine:

- Account identity and owning tenant or organization.
- Active role in the current session.
- Permitted resource scope.
- Action-level permissions: read, create, update, approve, cancel, or export data.
- Whether permissions are inherited, directly assigned, or context-restricted.
- Cases where a user changes roles or has permissions revoked while a workflow is in progress.

Do not write only "log in with a staff account". Clarify which group the account belongs to and what permissions it holds on the specific object.

### 2.3. Role and permission matrix

A permission matrix helps surface situations requiring tests:

| Action | Customer | Warehouse staff | Support staff | Administrator |
|---|---:|---:|---:|---:|
| Create own order | Yes | No | No | Per policy |
| View own order | Yes | No | Within support scope | Yes |
| View assigned order list | No | Yes | Yes | Yes |
| Confirm items picked | No | Yes | No | Per policy |
| Cancel order | Conditional | No | Per granted permission | Per policy |
| Edit operational config | No | No | No | Yes |

The table is illustrative. In projects, take permissions from approved policies and verify server-side enforcement. An action button hidden in the UI does not prove the API rejects unauthorized users.

### 2.4. Identifying authoritative data sources

In distributed systems, the same piece of information may appear in multiple places. Identify which system is the source of truth for each piece of data:

- Order service owns order status.
- Payment provider or payment service owns payment transaction outcome.
- Inventory service owns available quantities and reservations.
- Shipping provider owns delivery journey.
- Identity service owns identities and permissions.

Another service may keep a replica for fast queries, yet replicas can lag. Tests must distinguish primary data from replicas and specify required synchronization deadlines.

## 3. Describing System Boundaries and Exchange Flows

Scenarios must clarify which components lie within product scope, which are external, and which boundaries data crosses. This helps select the right test level and determine where to collect evidence.

### 3.1. Context diagram

~~~mermaid
flowchart LR
    C["Customer"] --> UI["Web / Mobile"]
    W["Warehouse staff"] --> OPS["Operations app"]
    UI --> ORDER["Order service"]
    OPS --> ORDER
    ORDER --> PAY["Payment service"]
    PAY <--> PSP["Payment gateway"]
    ORDER <--> INV["Inventory service"]
    ORDER --> BUS["Message broker"]
    BUS --> SHIP["Shipping service"]
    SHIP <--> CARRIER["Shipping carrier"]
    BUS --> NOTI["Notification service"]
    NOTI --> C
~~~

The diagram illustrates participants and primary flows. When converting into tests, specify protocols, contracts, authentication, timeouts, and data for each relevant boundary. Diagrams do not replace API specifications or event schemas.

### 3.2. Identifying trust boundaries

Every system boundary can be a trust boundary. Examine:

- Who authenticates the sender?
- Is data revalidated on the receiving side?
- Are webhook signatures or event origins verified?
- Are tenant or resource-owner restrictions enforced?
- Is there a correlation ID to trace requests across systems?
- Is any sensitive data prohibited from being forwarded or logged?

For example, a payment callback should not be accepted simply because a client sent a request with **paymentStatus = SUCCESS**. The system must verify the callback per the defined integration mechanism and reconcile the transaction against the right order.

### 3.3. Defining exchange contracts

For each API or event, record required details:

| Attribute | Content to specify |
|---|---|
| Sender / receiver | Sending and receiving components |
| Trigger | Initiating action or event |
| Payload | Data fields, types, required/optional |
| Identity | Sending service or user identity |
| Correlation ID | Code linking steps within the same workflow |
| Idempotency key / event ID | How duplicate requests or events are recognized |
| Response / acknowledgement | Synchronous response or event receipt acknowledgement |
| Timeout / retry | Wait limits and resend rules |
| Error handling | Error processing and post-error state |
| Version | Compatible API or schema version |

You do not need to embed entire schemas inside test cases if separate contract documents exist. However, tests must reference exact versions and specify fields that affect outcomes.

## 4. Turning Workflows into Testable Scenarios

A good scenario describes an end-to-end sequence of actions and outcomes. Business flows, sequence diagrams, step tables, or Given–When–Then can be used.

### 4.1. Scenario structure

Each scenario should include:

1. ID and business objective.
2. Participating actors and roles.
3. Involved systems or services.
4. Preconditions and initial states.
5. Required data and relationships among data.
6. Chronological action sequence.
7. Inter-system exchanges and emitted events.
8. Expected results at each key milestone.
9. Final state and data invariants.
10. Error branches, side effects, and recovery paths.
11. Evidence and requirement links.

A scenario does not have to test every detail of every component. Select steps directly tied to the goal and risks, and clearly document which dependencies are simulated.

### 4.2. Sequence diagram for a success flow

~~~mermaid
sequenceDiagram
    autonumber
    actor C as Customer
    participant O as Order service
    participant I as Inventory service
    participant P as Payment service
    participant PSP as Payment gateway
    participant B as Message broker
    participant S as Shipping service
    participant N as Notification service

    C->>O: Submit order creation request
    O->>I: Check and reserve stock
    I-->>O: Reservation succeeded
    O-->>C: Order PENDING_PAYMENT
    C->>P: Initiate payment
    P->>PSP: Create transaction
    PSP-->>P: Payment succeeded outcome
    P->>B: Emit PaymentSucceeded
    B-->>O: PaymentSucceeded
    O->>O: Transition order to CONFIRMED
    O->>B: Emit OrderConfirmed
    B-->>S: OrderConfirmed
    S->>S: Create shipment
    S->>B: Emit ShipmentCreated
    B-->>N: ShipmentCreated
    N-->>C: Send update notification
~~~

The diagram assumes payment and shipping are event-driven. Real architectures may differ: Order service may call Payment service synchronously, an orchestrator may drive the workflow, or another service may emit events. Tests must follow the confirmed design rather than treating an illustrative diagram as a specification.

### 4.3. Writing Given–When–Then for multiple actors

```gherkin
Scenario: Customer pays for order and warehouse receives fulfillment request
  Given customer CUS-01 is logged in and has permission to place orders
  And product SKU-01 is active and has sufficient inventory
  And the payment service and message broker are ready
  When customer creates an order with 2 units of SKU-01
  And the payment gateway confirms the order's transaction succeeded
  Then the order transitions from PENDING_PAYMENT to CONFIRMED
  And the order's reservation remains attached to exactly 2 items
  And exactly one OrderConfirmed event is recorded
  And the shipping service receives a shipment creation request per contract
```

Given–When–Then must state clearly which actor performs each action. If "the system processes" involves multiple services, break out key steps to know which component is responsible and which outcome must be verified.

## 5. Designing Data and Preconditions for Multiple Participants

Coordinated scenarios typically require multiple related records. Data must suffice to verify permissions, exchange flows, and aggregated outcomes.

### 5.1. Preparing data by actor

Example order-processing workflow:

| Data ID | Object | Attributes / status | Used for |
|---|---|---|---|
| USER-CUS-01 | Customer | ACTIVE, tenant A, role CUSTOMER | Creating and tracking orders |
| USER-WH-01 | Warehouse staff | ACTIVE, role WAREHOUSE, warehouse WH-01 | Confirming picking |
| USER-CS-01 | Support staff | Role SUPPORT, assigned group A | Lookup and support |
| PROD-01 | Product | ACTIVE, defined price | Line item in order |
| INV-01 | Inventory | Warehouse WH-01, available 10 | Testing reservation |
| ADDR-01 | Shipping address | Belongs to USER-CUS-01, served by WH-01 | Creating shipment |
| ORDER-01 | Order | Data created during test | Tracking status |
| PAY-01 | Transaction | Linked to ORDER-01 | Verifying payment |

Data relationships must be consistent: order belongs to customer, product is fulfilled from the corresponding warehouse, warehouse staff is assigned to that warehouse, and payment transaction references the right order.

### 5.2. Testing permissions across multiple layers

For each actor, create both allowed and disallowed cases if risk warrants:

- Customer A views their own order.
- Customer A attempts to view Customer B's order.
- Warehouse WH-01 staff updates an order assigned to WH-01.
- Warehouse WH-01 staff attempts to update an order belonging to WH-02.
- Support staff views orders within assigned scope.
- An unauthorized user attempts to call the state-change API directly.

Expected results must include responses, data states, and audit trails per policy. Never let UI button-hiding mask an API that still allows the operation.

### 5.3. Isolating data between scenarios

Multiple users or services may update data concurrently. For stable tests:

- Generate unique identifiers per test case or run ID.
- Do not share mutable vouchers, reservations, or transactions.
- Use dedicated accounts and warehouses for tests running in parallel.
- Identify which fixtures are read-only and which may be updated.
- Clean up data or restore state after execution.
- Record IDs of generated objects for querying and verification.

If tests share data, clearly define ownership and execution order. Avoid depending on leftover state from prior tests.

## 6. Verifying Consistency Across Multiple Systems

A cross-system workflow may update data at different times. Tests must specify business invariants and deadlines within which data must synchronize.

### 6.1. Business invariants

An invariant is a condition that must always hold within a specified scope and timeframe, even as the workflow spans multiple steps.

Order examples:

- One `orderId` represents only one order.
- One successful payment transaction is recorded for only the right order.
- Inventory is not reserved beyond available quantity.
- A cancelled order must not continue shipping along the normal flow.
- Order total and payment amount must match per pricing rules.
- A shipment-creation request executes only under confirmed status conditions.
- Customer notifications must reference the right order and status.

Not every invariant must hold at every intermediate moment. For instance, a status replica in the notification service may update with lag. Clearly state which invariants must hold immediately and which are allowed to converge within a deadline.

### 6.2. Immediate consistency and eventual consistency

- **Strong / immediate consistency:** reads per contract must observe the new update once the operation finishes.
- **Eventual consistency:** replicas may temporarily differ, yet must converge within a defined deadline if no persistent failure occurs.

For example, Order service has confirmed an order while an analytics dashboard updates after a delay. Tests should not demand the dashboard update instantly if the contract permits lag. Identify the primary source, convergence deadline, and polling stop condition.

### 6.3. Checking data at the right source

For each outcome, choose the appropriate verification source:

| Outcome | Appropriate verification source |
|---|---|
| Order status | Order API or authoritative datastore of Order service |
| Payment | Payment API, provider transactions, or ledger per contract |
| Reservation | Inventory API or reservation records |
| Shipment | Shipping API / provider sandbox |
| Emitted events | Event log, broker probe, or consumer test |
| Notifications | Notification record, provider sandbox, or test inbox |
| Access rights | API response, audit log, and data state |

Do not conclude a system has updated solely from a cached UI. Query the authoritative source or use evidence defined in the test plan.

## 7. Testing Synchronous, Asynchronous, and Event-Ordering Flows

Coordinating systems can communicate synchronously or asynchronously. The two patterns require different test designs.

### 7.1. Synchronous flows

In a synchronous flow, the caller waits for a response from the receiver. Tests should verify:

- Request is sent to the right endpoint.
- Payload and authentication credentials are valid.
- Response codes and returned data match the contract.
- Timeouts are handled as specified.
- Errors are propagated or mapped properly.
- No invalid side effects occur when the receiver rejects.

For example, Order service calls Inventory service to reserve items. If inventory returns "insufficient stock", Order service must respond per contract and not create an order in confirmed status.

### 7.2. Asynchronous flows

In an asynchronous flow, the sender may receive an acknowledgement of receipt while business processing happens later. Tests must verify:

- Event is published with valid schema and ID.
- Broker or queue receives the event.
- Consumer processes the event within the deadline.
- Final state is accurate.
- Duplicate events do not create duplicate side effects.
- Processing errors are retried or sent to a dead-letter queue per policy.

Do not use a fixed sleep if state can be observed via polling or event probes. Set a maximum timeout per SLA or test contract and record correlation IDs for investigation.

### 7.3. Event ordering and dependencies

A workflow may require event A to occur before event B. For instance, **OrderConfirmed** must precede **ShipmentRequested**. Determine:

- Which event is a prerequisite for the consumer to proceed.
- Whether ordering is guaranteed per key or aggregate.
- How the consumer handles late-arriving stale events.
- Whether duplicate events are detected by event ID or idempotency key.
- Whether a lost event can be replayed.

If the broker does not guarantee global ordering, do not write tests assuming global order. Test only guarantees actually provided by the architecture and contract.

### 7.4. Testing duplicates and idempotency

A message may be resent when the sender does not receive an acknowledgement. The system must handle repetition per idempotency rules.

Test example:

1. Send a successful payment callback with event ID **EVT-100**.
2. Verify the transaction is recorded once and the order transitions to **CONFIRMED**.
3. Resend the exact same callback with the same event ID.
4. Verify no second transaction is created, no duplicate confirmation notification is emitted, and status is not wrongly changed.
5. Send a callback with a different event ID but the same transaction reference.
6. Verify duplicate-transaction prevention rules per contract.

Distinguish retrying the same event from two distinct events referencing the same transaction. The two situations may follow different rules.

## 8. Testing Concurrent Coordination and Data Contention

Multiple users or systems may act on the same object nearly simultaneously. Scenarios must describe possible orderings and required consistent outcomes.

### 8.1. Inventory contention example

Suppose inventory has exactly one unit left. Two customers submit requests to order that product nearly concurrently.

Expected result under rules permitting reservation only when stock suffices:

- At most one request succeeds in reserving.
- No negative available stock occurs.
- The successful order has exactly one reservation.
- The remaining request receives an out-of-stock or conflict outcome per contract.
- No two orders confirm the same unit of stock.

The scenario must be tested at integration or concurrency test level. Running two requests sequentially cannot reproduce a race condition.

### 8.2. Two users updating the same record example

A support agent and a manager edit the same customer profile concurrently. If both read version 5 and then write changes sequentially, the system needs conflict-handling rules:

- Optimistic locking via version or ETag.
- Locking data during updates.
- Priority-based overwrite policy.
- Rejecting the stale update and prompting reload.

Tests must establish true concurrency and verify version numbers, final data, conflict responses, and audit logs. Do not assume last-write-wins if requirements do not specify it.

### 8.3. Concurrent order cancellation and payment example

Two actions may arrive nearly together: the customer submits a cancellation request while a successful payment callback is being processed. Confirmed business rules must govern the outcome:

- If cancellation is accepted first, the later callback must be handled under late-payment policy.
- If payment is confirmed first, the cancellation request may be rejected or routed to a refund workflow.
- Final state and financial transactions must remain consistent.
- Reservations and notifications must not reflect contradictory outcomes.

This is an example requiring the business owner to confirm precedence and compensating behavior before locking expected results.

## 9. Partial Failures and Workflow Recovery

In a multi-system workflow, one step may succeed while another fails. Tests must check how the system returns the workflow to a valid state or continues processing.

### 9.1. Classifying failures by point of occurrence

| Failure point | Example | Outcome to verify |
|---|---|---|
| Before object creation | Validation fails | No order or reservation created |
| After reserving resources | Order service save fails | Reservation is released or compensated |
| After recording transaction | Provider response lost | Retry does not create duplicate transaction |
| After emitting event | Consumer goes down | Event is retained and reprocessed per policy |
| During notification | Email provider errors | Business state is not reversed solely due to notification error, if contract decouples them |
| While updating replica | Read model lags | Data converges within allowed deadline |

Not every failure requires full rollback. Distributed systems often rely on retries, outboxes, compensation, or manual handling processes. Tests must rest on confirmed design and business rules.

### 9.2. Sagas and compensating actions

A long-running workflow may be implemented as a Saga: each business step has a corresponding compensating action when a later step fails. Example:

| Step | Forward action | Illustrative compensating action |
|---|---|---|
| 1 | Reserve inventory | Release reservation |
| 2 | Create payment transaction | Void transaction or refund based on actual state |
| 3 | Confirm order | Transition to compensating state if specified |
| 4 | Create shipment | Cancel shipment if carrier allows |

Compensation does not necessarily restore everything identically as before. For instance, a refund is a new transaction with its own trail. Expected results must verify final business outcomes and transaction history, not merely that data was deleted.

### 9.3. Orchestration and choreography

Two common workflow patterns:

- **Orchestration:** a coordinator decides the next step and invokes participating services.
- **Choreography:** services react to events emitted by other services without a central orchestrator driving everything.

For orchestration, tests must verify coordination logic, call sequence, timeout handling, and compensating steps. For choreography, tests must verify event contracts, consumers, duplicate handling, required ordering, and state convergence. Real architectures may combine both; tests must reflect the exact responsibility boundaries.

### 9.4. Testing recovery after interruption

You can simulate:

- Consumer stopping after receiving a message but before recording processing.
- Dependent service timing out after performing an action.
- Broker temporarily unavailable.
- Process restarting while a workflow is waiting.
- A compensating step failing and needing retry.
- Dead-letter messages requiring investigation or replay.

Expected results must state workflow state, side-effect counts, retry conditions, and how completion or manual intervention is determined.

## 10. End-to-End Example: Ordering, Payment, Warehouse, and Shipping

Suppose a sales workflow has confirmed rules:

- Customer is authenticated and permitted to create orders.
- Product is active and stock is sufficient.
- On order creation, the system reserves required quantity and creates the order in **PENDING_PAYMENT**.
- Upon valid payment confirmation, the order transitions to **CONFIRMED**.
- Only assigned warehouse staff may confirm picking and handover.
- Shipping service creates a shipment upon receiving a valid request.
- Notification service sends notifications on notifiable states.
- Duplicate events must not create duplicate transactions or business side effects.

These rules are illustrative assumptions. Before applying in a project, cross-check actual statuses, permissions, deadlines, and integration contracts.

### 10.1. Success scenario

**Goal:** a customer creates and pays for an order; warehouse processes the order; shipping system creates a shipment; and the customer receives appropriate notifications.

**Preconditions**

- Customer **CUS-01** is active, belongs to tenant A, and has ordering permission.
- Warehouse staff **WH-01** is assigned to warehouse **WAREHOUSE-01**.
- Product **SKU-01** is active and the warehouse has 10 units available.
- Shipping address belongs to **CUS-01** and is served by **WAREHOUSE-01**.
- Payment provider sandbox, message broker, and shipping provider sandbox are ready.
- Relevant feature flags are enabled and currency configuration is accurate.

**Steps and expected results**

| Step | Actor | Action | Outcome to verify |
|---|---|---|---|
| 1 | CUS-01 | Create order with 2 units of SKU-01 | One order created in `PENDING_PAYMENT` |
| 2 | Order service | Send stock reservation request | One reservation exists for exactly 2 units |
| 3 | CUS-01 | Pay via supported method | Payment provider receives exact amount and order reference |
| 4 | Payment provider | Send valid success callback | Payment service records exact transaction |
| 5 | Order service | Process `PaymentSucceeded` | Order transitions to `CONFIRMED` exactly once |
| 6 | WH-01 | Open assigned order list | Sees only orders within authorized warehouse scope |
| 7 | WH-01 | Confirm picking and handover | Order transitions status per workflow; handover info recorded |
| 8 | Shipping service | Create shipment | One shipment exists referencing the exact `orderId` |
| 9 | Notification service | Send event-based notification | Notification attached to right customer, order, and status |

Upon completion, inspect authoritative data sources: Order service holds the right final state, Payment service holds one transaction, Inventory service holds the corresponding reservation or stock-out state, Shipping service holds one shipment, and Notification service holds send records per policy.

### 10.2. Permission-denied scenario

**Goal:** ensure warehouse staff operate only on orders within assigned scope.

- Prepare **WH-01** assigned to **WAREHOUSE-01**.
- Prepare an order belonging to **WAREHOUSE-02**.
- Staff **WH-01** calls the API to confirm picking for the order belonging to the other warehouse.
- API rejects per authorization contract.
- Order status does not change.
- No new reservation, shipment, or handover event is created.
- Audit log records the denied access attempt per policy.

The test must call the API directly with **WH-01**'s identity, not merely check whether the UI hides the action button.

### 10.3. Duplicate payment callback scenario

**Goal:** verify idempotent handling when the provider resends the same event.

1. Create order **ORDER-01** in **PENDING_PAYMENT**.
2. Send a successful payment callback with event ID **PAY-EVT-01**.
3. Verify the order transitions to **CONFIRMED** and the transaction is recorded once.
4. Resend the exact same payload and event ID **PAY-EVT-01**.
5. Verify no second transaction is created, no duplicate confirmation events are emitted, and no duplicate notifications are sent if policy requires deduplication.
6. Re-read status, ledger, event log, and notification record.

If a callback shares the transaction reference with a different event ID, test separately per duplicate-transaction prevention rules.

### 10.4. Temporary shipping service failure scenario

**Goal:** verify a confirmed order preserves valid state when Shipping service is unavailable.

- Order is already **CONFIRMED** and warehouse completed preparation.
- Shipping service returns timeout or unavailable.
- System persists the shipment-creation request for retry or handling per policy.
- Order is not transitioned to delivered status without a valid shipment.
- Multiple shipments are not created on retry.
- Once Shipping service recovers, the workflow completes within the defined deadline.
- Customer receives only notifications reflecting actual state.

Do not invent retry intervals or intermediate states. Take those values from approved contracts or configurations.

## 11. Creating Scenario and Traceability Matrices

A matrix provides clear visibility into actors, systems, rules, and evidence. You can start from business objectives and add test cases by flow and risk.

| Scenario ID | Objective | Primary actor | Involved systems | Key outcome |
|---|---|---|---|---|
| SC-ORD-01 | Place and pay for order successfully | Customer | Order, Inventory, Payment, Broker | Order confirmed, transaction and reservation accurate |
| SC-ORD-02 | Warehouse handles only assigned orders | Warehouse staff | Identity, Order, Inventory | Proper permissions and data scope |
| SC-ORD-03 | Duplicate payment callback | Payment provider | Payment, Order, Broker | Idempotent handling |
| SC-ORD-04 | Shipping service temporarily down | Order service / Shipping | Order, Broker, Shipping | Retry and recovery without duplicates |
| SC-ORD-05 | Two customers contend for last inventory unit | Two customers | Order, Inventory | Only one reservation succeeds |
| SC-ORD-06 | Concurrent order cancellation and payment callback | Customer / Payment provider | Order, Payment, Inventory | Consistent state and transactions |

Each Scenario ID can be broken into multiple Test Case IDs. For instance, SC-ORD-01 has tests for success flow, boundary data, permissions, dependency errors, and side effects. Maintain bidirectional links among requirements, scenarios, test cases, defects, and execution evidence.

### 11.1. Actor and action matrix

| Action | Customer | Warehouse staff | Payment provider | Shipping service |
|---|---|---|---|---|
| Create order | Permitted | No | No | No |
| Confirm payment | Not directly | No | Sends transaction outcome | No |
| Confirm picking | No | Permitted per assignment | No | No |
| Create shipment | No | Per warehouse workflow | No | Permitted per contract |
| Update delivery | Tracks | No | No | Sends shipping status |
| View transaction data | Within own scope | No | Provider transaction data | No |

This matrix helps identify actions needing permission checks and actions executed solely by an authoritative system.

### 11.2. Traceability from requirements to evidence

Example:

| Requirement ID | Scenario ID | Test Case ID | Evidence |
|---|---|---|---|
| BR-ORD-01: Create order only with valid data | SC-ORD-01 | TC-ORD-01 | Order API, order record |
| BR-PAY-02: Record transaction only once | SC-ORD-03 | TC-PAY-03 | Payment ledger, event log |
| BR-WH-04: Staff handle only assigned orders | SC-ORD-02 | TC-WH-02 | API response, status, audit log |
| BR-SHIP-03: Retries do not create duplicate shipments | SC-ORD-04 | TC-SHIP-04 | Shipment records, retry log |

When a requirement changes, affected scenarios and test cases can be identified. When a defect surfaces in one service, the matrix helps locate cross-system flows needing regression execution.

## 12. Distinguishing Business Outcomes from Technical Outcomes

In a coordinated scenario, a request may be accepted technically yet not yet complete in business terms.

For example, the broker acknowledging receipt of **OrderConfirmed** does not mean Shipping service has created the shipment. Similarly, the Payment provider returning an accepted response for a transaction does not mean the transaction succeeded.

Distinguish:

| Outcome | Meaning | Evidence |
|---|---|---|
| Request accepted | Receiving component accepted the request | HTTP response or acknowledgement |
| Message published | Event written or pushed to broker per contract | Broker/event log |
| Message consumed | Consumer received the message | Consumer log or processing record |
| Business operation completed | Business action finished | Authoritative state and data |
| Side effect completed | Side effect finished | Reservation, shipment, notification, or ledger |

Expected results must clarify which level the test waits for. If the goal is verifying order creation, there is no need to wait for confirmation email completion unless that is part of the requirement. If the goal is the entire delivery workflow, verify final shipping status as well.

## 13. Common Mistakes When Designing Coordinated Scenarios

| Mistake | Consequence | Fix |
|---|---|---|
| Testing only individual APIs | Misses bugs across steps and systems | Create end-to-end tests aligned with business goals |
| Not defining roles and data scopes | Misses authorization or cross-access bugs | Use role, resource, and action matrices |
| Testing only the UI | APIs may still allow unauthorized operations | Call APIs with real identities and permissions |
| Not identifying authoritative data sources | Misreads replicas or caches and draws wrong conclusions | Record source of truth for each piece of data |
| Assuming all processing is synchronous | Tests time out or fail prematurely | Identify asynchronous points, timeouts, and convergence conditions |
| Not testing duplicate events | May create duplicate transactions or notifications | Test event IDs, idempotency, and side effects |
| Not testing concurrent updates | Misses race conditions and data loss | Design contention scenarios with deterministic preconditions |
| Not testing partial failures | Data may remain half-finished across systems | Verify rollback, compensation, retries, and recovery |
| Treating acknowledgements as business completion | Wrong conclusions when consumers have not processed yet | Inspect business state and target data sources |
| Sharing data across multiple tests | Results depend on execution order | Isolate data per test or run |
| Not saving correlation IDs | Hard to trace a flow across multiple services | Record correlation IDs, event IDs, and object IDs |
| Not specifying completion deadlines | Asynchronous tests become flaky | Use confirmed SLAs/timeouts and polling mechanisms |

## 14. Test Case Template for Multi-Actor or Multi-System Scenarios

The following template can be used in test management tools:

| Field | Content to record |
|---|---|
| Scenario ID / Title | Code and business objective |
| Requirement IDs | Related requirements and acceptance criteria |
| Actors / Roles | Users, roles, and permissions |
| Systems / Services | Participating systems and responsibilities |
| Trust boundaries | Authentication, tenant, and data-exchange boundaries |
| Preconditions | Initial states and conditions |
| Test data | Data IDs, relationships, states, and historical data |
| Configuration | Endpoints, feature flags, timeouts, locales, and business config |
| Steps / Sequence | Ordered actions and executing actors |
| Events / Contracts | APIs, events, payloads, schemas, and correlation IDs |
| Expected results | Responses, states, data, and side effects |
| Invariants | Conditions that must always hold |
| Failure / Recovery | Errors, retries, compensation, and recovery conditions |
| Verification sources | APIs, databases, brokers, audit logs, provider sandboxes |
| Cleanup | Data cleanup and resource restoration |
| Execution evidence | Run ID, timestamps, versions, logs, and results |

Compact example:

~~~text
SC-ORD-03 - Duplicate payment callback does not create duplicate transactions

Actors:
- Payment provider sandbox
- Payment service
- Order service

Preconditions:
- ORDER-01 is in PENDING_PAYMENT.
- Payment transaction PAY-01 is linked to ORDER-01.
- Broker and consumers are ready.

Steps:
1. Send PaymentSucceeded with eventId EVT-100.
2. Wait for Payment service and Order service to process.
3. Resend the same eventId EVT-100.
4. Re-read payment ledger, order state, and event log.

Expected:
- Exactly one successful payment transaction exists.
- Order is in CONFIRMED.
- No duplicate confirmation side effects occur.
- Records share the same orderId and correlationId.
~~~

The compact format is only a starting point. Real tests must add payloads, response codes, timeouts, and verification sources per contract.

## 15. Pre-Execution Review Checklist

**Actors and permissions**
- Are all participating users, roles, and systems identified?
- Does each action have a specific subject and permission?
- Have cross-user, cross-tenant, or assigned-scope accesses been tested?
- Is the authoritative data source clear for each piece of information?

**Flows and contracts**
- Are the business goal and start/end points clear?
- Are action sequences, triggers, guards, and states described?
- Do APIs and events include schemas, versions, identities, and correlation IDs?
- Are synchronous and asynchronous processing distinguished?

**Data and consistency**
- Are data relationships across actors consistent?
- Are business invariants and convergence deadlines defined?
- Are states, side effects, and data checked at the right sources?
- Is test data isolated and cleaned up?

**Errors and recovery**
- Are there scenarios for timeouts, dependency errors, duplicate events, and out-of-order events?
- Are concurrent updates or data contention tested where needed?
- Are retries, idempotency, rollbacks, or compensations defined?
- Is the final business outcome observable and reproducible?

**Traceability**
- Are Scenario IDs and Test Case IDs linked to Requirement IDs?
- Are verification sources defined for every step across systems?
- Are correlation IDs, event IDs, and environment versions saved?
- Are dependency-blocked tests distinguished from product failures?

## 16. Conclusion

Multi-user or multi-system coordinated scenarios test a business objective across roles, services, and data boundaries. To design them well, identify actors, permissions, responsibilities, authoritative data sources, exchange contracts, and action sequences. Tests must verify outcomes at key milestones along with final states, data invariants, and side effects.

For distributed systems, distinguish technical acknowledgements from business completion; specify synchronous handling, asynchronous handling, and convergence deadlines; and test duplicate events, concurrent contention, partial failures, and compensating actions. When scenarios have stable IDs, reproducible data, and linked cross-system evidence, the team can accurately evaluate end-to-end workflow quality and trace defects back to the responsible actor or component.
