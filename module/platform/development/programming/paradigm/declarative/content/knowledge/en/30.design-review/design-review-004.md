# Reviewing State, Side Effects, and Transaction Boundaries

## Objectives

A declarative specification may look like an expression describing data or a desired state, yet when the engine evaluates it, the system can read data, lock records, update state, emit events, or call external services. Therefore, a design review must clarify which state is allowed to change, where side effects arise, and which changes must succeed or fail together.

After this lesson, you will be able to:

- Model a business lifecycle using states, state transitions, and invariants.
- Distinguish evaluating a specification from executing side effects.
- Identify transaction boundaries for SQL, Java Stream, rule/constraint sets, DSLs, and desired-state systems.
- Detect failures under retries, concurrency, timeouts, or partial task failures.
- Propose tests and review questions to prove the design preserves consistency.

## 1. Context: Inventory Reservation and Order Confirmation

Consider an online store receiving orders. When a customer places an order, the system must check eligibility for sale, reserve inventory quantity, request payment, and confirm the order. Decisions such as "enough stock is available", "customer is allowed to purchase", or "order qualifies for a discount" can be expressed via declarative specifications. However, reserving stock, recording payment, and sending notifications are side effects.

An error-prone design writes the flow as if every step belonged to a single computation:

1. Read inventory quantity.
2. If sufficient, subtract the quantity.
3. Write the order.
4. Call the payment gateway.
5. Mark the order confirmed.
6. Send email.

If two requests read the same inventory quantity concurrently, both may conclude enough stock is available. If the payment service times out after receiving the request, the system does not know whether the transaction succeeded. If the email sends successfully but the database transaction rolls back, the customer receives a confirmation for a nonexistent order.

Design review must question the semantics of the entire process: which state is the source of truth, which operations must be atomic, which operations can be retried, and how the system behaves when only part of the work completes.

## 2. Model State Before Reviewing the Implementation

Before reading code or a DSL, ask the design team to describe the business lifecycle. A simple model may use two separate state machines:

| Object | State | Meaning |
|---|---|---|
| Order | `DRAFT` | Order created, inventory not yet reserved |
| Order | `AWAITING_PAYMENT` | Inventory reserved, awaiting payment result |
| Order | `CONFIRMED` | Payment confirmed and order is valid |
| Order | `CANCELLED` | Order cancelled; inventory no longer held |
| Reservation | `ACTIVE` | Quantity currently held for the order |
| Reservation | `CONSUMED` | Reserved stock used for a confirmed order |
| Reservation | `RELEASED` | Reserved stock returned to inventory |
| Reservation | `EXPIRED` | Reservation timed out and quantity returned to inventory |

Valid state transitions must be clearly defined:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> AWAITING_PAYMENT: stock reserved
    DRAFT --> CANCELLED: rejected or customer cancelled
    AWAITING_PAYMENT --> CONFIRMED: payment succeeded
    AWAITING_PAYMENT --> CANCELLED: payment failed / expired
    CONFIRMED --> [*]
    CANCELLED --> [*]
```

Reservations have their own lifecycle: `ACTIVE` transitions to exactly one of the terminal states `CONSUMED` or `RELEASED`/`EXPIRED`. The same reservation must never be both consumed and released.

### 2.1. Write Down Business Invariants

An invariant is a condition that must hold before and after every valid transaction. For the inventory example, key invariants include:

- `available >= 0` and `reserved >= 0`.
- A reservation can transition out of `ACTIVE` only once.
- A `CONFIRMED` order must have a verified payment result per system policy.
- A `CANCELLED` order must no longer hold inventory.
- One idempotency key represents only one business request with the same input payload.
- Reserved quantity, reservation record, and order status must be updated consistently within the same local transaction boundary.

Not every invariant can be enforced with a simple `CHECK constraint`. For instance, the sum of active reservations across multiple rows may require a reconciliation process. Distinguish invariants enforced immediately by the database from conditions monitored or reconciled periodically.

## 3. Reviewing Declarative Specifications and Side Effects

Declarative programming specifies conditions or desired states. The engine decides how to evaluate and execute them. During review, clearly identify which parts only compute results, which parts mutate state, and which parts communicate with external systems.

| Model | Purely Evaluable Part | Side Effects to Review |
|---|---|---|
| SQL | `SELECT` expresses dataset to fetch; `WHERE` expresses conditions | `UPDATE`, `INSERT`, `DELETE`, triggers, side-effecting functions, sequences, locks, and transactions |
| Java Stream | `map`, `filter`, `reduce` with functions not mutating external state | Logging, mutating shared objects, API calls, repository writes in lambdas or `peek` |
| Logic/rule/constraint | Evaluating conditions, inferring conclusions, finding solutions | Actions attached to rules, persisting decisions, service calls, unbounded resource consumption |
| DSL | Syntax describing conditions and results per defined grammar | Extension functions with I/O, plugins, scripts, or engine-permitted commands |
| Desired state | Comparing actual state against desired state | Controller creating/updating/deleting resources, cloud API calls, permission changes, or service restarts |

A specification is only considered safe when the review understands the full behavior of the engine and any extensions it invokes. Function names like `evaluate`, `validate`, or `plan` do not prove a function is side-effect-free. Inspect function contracts, granted permissions, triggers, plugins, and runtime configuration.

### 3.1. SQL: Reads Can Hold Locks, Writes Can Fire Triggers

A regular `SELECT` does not modify table rows, yet can still acquire locks when using `FOR UPDATE`, invoke functions with side effects, or advance sequences depending on the DBMS. An `UPDATE` can fire triggers that write audit tables, update summary tables, or signal other components. Data changes made by a trigger within the same database transaction usually roll back with that transaction; if a trigger calls out to an external system, you cannot assume external side effects roll back too. Reviews must inspect the queries, schemas, triggers, and related functions together.

Do not split "read inventory" and "deduct inventory" into two independent statements without locking or an atomic condition. The following conditional update pattern prevents two requests from over-deducting stock:

```sql
UPDATE inventory
SET available = available - :quantity,
    reserved  = reserved + :quantity
WHERE sku = :sku
  AND :quantity > 0
  AND available >= :quantity;
```

The application must check the affected row count. If `1`, the quantity was reserved; if `0`, the SKU does not exist, the quantity is invalid, or stock is insufficient. In practice, distinguish these cases with appropriate queries/checks if the API needs to return an accurate message. Checking and updating must reside in one transaction along with related records.

### 3.2. Java Stream: Pipelines Are Not Transaction Coordinators

Stream intermediate operations are lazily evaluated. Creating a pipeline does not mean elements have been processed. `peek` is likewise not a reliable mechanism for auditing or event emission. With `parallelStream`, execution order is not guaranteed and shared state can cause race conditions.

Example to avoid:

```java
orders.stream()
    .filter(Order::isEligible)
    .peek(order -> inventoryService.reserve(order))
    .forEach(order -> paymentClient.charge(order));
```

This pipeline hides side effects inside lambdas, fails to express transaction boundaries, and can execute differently or out of order if the terminal operation changes. Use Stream to transform data into pure plans or results, then hand off to an orchestration step with a clear transaction contract.

```java
List<ReservationCommand> commands = orders.stream()
    .filter(orderPolicy::isEligible)
    .map(order -> ReservationCommand.from(order, policySnapshot))
    .toList();

reservationCoordinator.reserveBatch(commands);
```

`reserveBatch` must itself define batch atomicity, partial failure handling, and idempotency. Separating steps clarifies where side effects start, though it does not guarantee transactions by itself.

### 3.3. Rules, Constraints, and DSLs: Inspect Allowed Actions

A ruleset may return `APPROVE`, `REJECT`, or a list of actions to perform. Reviews should check whether the engine executes actions immediately when a rule matches or only produces a decision object. If rules can make HTTP calls, send emails, or write directly to storage, re-evaluation can repeat side effects.

A more controllable design splits execution into two phases:

1. **Evaluate:** takes an input snapshot and rule version, returns a decision along with reason codes/action proposals; writes no business state.
2. **Apply:** checks permissions, current state, idempotency, and transaction boundaries before applying the proposal.

For constraint solvers, also review time limits, memory limits, solution counts, and termination statuses. `SAT`, `UNSAT`, `OPTIMAL`, and `UNKNOWN/TIMEOUT` carry distinct meanings; do not treat a timeout as "invalid".

In a DSL, audit the function registry and capabilities. A DSL restricted to numeric and string comparisons has a much smaller side-effect surface than one that can invoke arbitrary functions. If functions like `reserveStock()` or `sendPayment()` exist, establish who grants permission, how many times the engine may invoke them, how retries work, and whether transactions can be controlled.

### 3.4. Desired State: Controllers Can Reconcile Repeatedly

Controllers typically run in a loop: read desired state, read observed state, compute diffs, and apply actions to converge. A reconciliation may be re-triggered by retries, restarts, resyncs, or duplicate events. Actions must therefore be idempotent or able to detect prior application.

For instance, declaring `replicas: 3` means the desired state is three replicas. The controller must check the actual replica count before creating more. If every reconciliation creates three new replicas, that is a design defect. Reviews must also clarify resource ownership, how manual operator drift is handled, dependency ordering, and behavior when updating a subset of resources fails.

## 4. Choose Transaction Boundaries Based on Invariants

A transaction is the scope of data changes that must commit together or roll back together. Do not draw transaction boundaries around a method for convenience; draw them around the invariants that must be preserved.

For stock reservation, the following changes typically belong in the same database transaction:

- Decrement `inventory.available` and increment `inventory.reserved`.
- Create an `ACTIVE` reservation.
- Transition the order to `AWAITING_PAYMENT`.
- Write a payment-request event to the outbox table.

If any operation fails, all of these local changes must roll back. Upon commit, a separate worker reads the outbox and sends the request to the payment gateway.

```mermaid
flowchart TD
    A[Receive ReserveOrder command] --> B[Validate input and policy]
    B --> C[Start DB transaction]
    C --> D[Claim idempotency key]
    D --> E[Conditional inventory update]
    E --> F[Create reservation and update order]
    F --> G[Write PaymentRequested to outbox]
    G --> H[Commit transaction]
    H --> I[Outbox worker sends payment request]
    I --> J[Receive result / webhook]
    J --> K[DB transaction updates payment, order, reservation]
```

### 4.1. Do Not Hold Database Transactions While Calling External Services

Calling payment gateways, email providers, shipping services, or cloud APIs inside a database transaction extends lock hold times and creates situations that cannot be rolled back synchronously. For example, the payment gateway captures funds, then the database rolls back due to a lost connection. The database cannot automatically reverse the captured charge.

Commit local changes and the outbox message in the same transaction. A worker dispatches the message after commit. If dispatch fails, the worker retries. If the provider processed the request but the response was lost, the worker may resend; the provider or integration layer needs an idempotency key to prevent double-charging.

This is an eventual consistency model. Users may see the order in `AWAITING_PAYMENT` while awaiting the result. UIs and APIs must represent this intermediate state explicitly.

### 4.2. Example Schema Supporting Idempotency and Outbox

The SQL example below uses common data types; syntax and ID types may need adjustment for specific DBMSs.

```sql
CREATE TABLE command_receipt (
    idempotency_key VARCHAR(120) PRIMARY KEY,
    request_hash    CHAR(64) NOT NULL,
    result_ref      VARCHAR(120),
    created_at      TIMESTAMP NOT NULL
);

CREATE TABLE outbox_event (
    event_id        VARCHAR(120) PRIMARY KEY,
    aggregate_id    VARCHAR(120) NOT NULL,
    event_type      VARCHAR(120) NOT NULL,
    payload         TEXT NOT NULL,
    created_at      TIMESTAMP NOT NULL,
    published_at    TIMESTAMP
);
```

`command_receipt` prevents a business command from being applied twice when a client retries. `request_hash` detects cases where a client reuses the same key for a different payload. `outbox_event` stores events to publish after commit. Workers can mark events as sent, but need claim/lease and retry mechanisms so multiple workers do not unintentionally process the same event concurrently. Outboxes typically provide at-least-once delivery: if a worker sends successfully and crashes before marking `published_at`, the event may be resent. Consumers must therefore still deduplicate by `event_id` or an inbox record in the same transaction as the business update; do not claim exactly-once merely because an outbox is used.

An illustrative transaction flow in SQL-like pseudocode. The `ON CONFLICT` syntax follows PostgreSQL; other DBMSs need an equivalent upsert/insert-ignore mechanism and exact verification of semantics under two competing transactions:

```sql
BEGIN;

-- Only one transaction can claim the same idempotency key.
INSERT INTO command_receipt
    (idempotency_key, request_hash, created_at)
VALUES
    (:key, :request_hash, CURRENT_TIMESTAMP)
ON CONFLICT (idempotency_key) DO NOTHING;

-- If insert created no new row, read the existing receipt:
-- if request_hash matches, return the prior result;
-- if request_hash differs, reject the misused key.

UPDATE inventory
SET available = available - :quantity,
    reserved = reserved + :quantity
WHERE sku = :sku
  AND :quantity > 0
  AND available >= :quantity;

-- Application verifies row count = 1; otherwise ROLLBACK.

INSERT INTO reservation (...);
UPDATE orders
SET status = 'AWAITING_PAYMENT'
WHERE order_id = :order_id AND status = 'DRAFT';
-- Application verifies row count = 1 to prevent invalid state transitions.
INSERT INTO outbox_event (..., event_type, ...) VALUES (..., 'PaymentRequested', ...);
UPDATE command_receipt
SET result_ref = :reservation_id
WHERE idempotency_key = :key;

COMMIT;
```

This is a review sketch, not an executable script: control flow must inspect the `INSERT` outcome, read the receipt when the key already exists, check affected row counts on both `UPDATE`s, store `result_ref`, and roll back whenever any invariant fails. Conflict handling must live inside the same transaction design, not rely on a pre-transaction check since two requests can run concurrently.

### 4.3. Transactions Do Not Replace Idempotency

A transaction protects a single local execution. It does not prevent a client from sending the same request twice, a worker from replaying an event, or webhooks from arriving repeatedly. For every retryable command/event, define:

- What is the uniqueness scope of the idempotency key: per user, order, command type, or system-wide?
- Is the same key with a different payload rejected?
- How long are prior results retained to handle late retries?
- Does the consumer mark an event processed in the same transaction as the business update?
- If an external side effect occurred before the result was recorded, how does the system look it up or reconcile it?

Do not use an in-process boolean as proof of idempotency in multi-instance systems or across restarts.

## 5. Consistency Under Contention and Mid-Flight Failures

### 5.1. Race Conditions When Reserving Stock

The read-then-update pattern is flawed:

```text
Request A: SELECT available -> 1
Request B: SELECT available -> 1
Request A: decides sufficient stock
Request B: decides sufficient stock
Request A: UPDATE available = 0
Request B: UPDATE available = -1
```

To prevent this, use conditional updates as in the earlier SQL example, optimistic locking with a `@Version` column, or pessimistic row locks where appropriate. Whichever approach is chosen, the review must point out where the condition check and state write are protected by the same concurrency control.

Example entity with optimistic locking:

```java
@Entity
public class Inventory {
    @Id
    private String sku;

    private int available;
    private int reserved;

    @Version
    private long version;
}
```

If two transactions read the same version and attempt to update concurrently, only one can commit; the other receives an optimistic locking failure. The application must retry the entire business operation in a fresh transaction, with bounded retries and idempotency checks. Do not retry only the final statement on a failed persistence context.

### 5.2. Isolation Levels and Locking

Isolation levels govern dirty reads, repeatable reads, and phantoms. Choose isolation based on actual invariants and queries. `SERIALIZABLE` can protect complex conditions, though it may increase conflicts and require transaction retries. Pessimistic locks serialize updates on a row, though they can cause lock waits or deadlocks.

Reviews should ask for evidence from the target database: do queries have proper indexes, is multi-lock acquisition ordered consistently, how are timeouts configured, and how are deadlocks logged and retried? Do not infer concurrency behavior solely from sequential unit tests.

### 5.3. Timeouts Do Not Mean Failure

If a client times out calling the payment service, the outcome could be:

- The provider never received the request.
- The provider received it and is still processing.
- The provider succeeded, but the response was lost.
- The provider declined, but the client received no response.

Therefore, state should reflect `UNKNOWN` or `PENDING_CONFIRMATION` when inconclusive. Query by idempotency key or provider transaction ID before re-sending a chargeable operation. Transition the order to `CONFIRMED` only with verified evidence of payment success.

### 5.4. Retries, Compensation, and Sagas

When a workflow spans multiple services, no single ACID transaction covers everything. Define local steps and compensating actions. For example, if payment is declined, the system can release the reservation and transition the order to `CANCELLED`. A compensating action is a new business transaction, not a rollback of committed history.

Compensating actions must also be idempotent. Only `ACTIVE` reservations may be released; if already `CONSUMED` or `RELEASED`, repeated handling must return an appropriate outcome without incrementing inventory again. For ambiguous payment outcomes, do not release inventory immediately before verifying whether funds were captured; if captured, a refund or policy-defined order handling process is needed.

## 6. Reviewing the Desired-State Lifecycle

In state-control systems, transaction boundaries typically lie at individual resource writes or control-plane API calls, while convergence spans multiple reconciliations. You cannot assume a whole multi-resource change is atomic.

When reviewing a controller, ask:

1. Who owns each resource and configuration field? Do two controllers edit the same field?
2. Are create/update/delete actions idempotent under repeated reconciliation?
3. If resource A updates successfully but B fails, how does the controller track progress and where does it resume?
4. Is there a finalizer/cleanup mechanism to release dependent resources on deletion?
5. How is manual operator drift detected and handled?
6. Can changes trigger restarts, connection drops, data loss, or privilege escalation?
7. Are there health gates, timeouts, retry backoffs, and rate limits to prevent error loops?

A manifest accepted by an API server only proves the configuration request was valid at that step. Observe `Ready` status, reconciled generation, and individual controller outcomes before declaring the service has reached desired state.

## 7. Layer-by-Layer Review Checklist

| Review Layer | Questions to Answer | Expected Evidence |
|---|---|---|
| State model | What are the valid states and transitions? | State diagram, transition table, invariants |
| Specification | Which conditions, defaults, ordering, and versions affect results? | Spec diff, schema, rule priority, engine version |
| Side effects | Which functions, triggers, plugins, or controllers write data or call services? | Capability list, call graph, event/action proposals |
| Transaction | Which changes must commit/roll back together? | Transaction boundaries, SQL, isolation/locking strategy |
| Concurrency | Which invariants could two concurrent requests break? | Unique constraints, conditional updates, locks/versions, concurrency tests |
| Retry | What happens when a command/event is resent? | Idempotency keys, deduplication records, retry policies |
| External systems | How are timeouts, unknown outcomes, and completed external effects handled? | Outbox/inbox, provider keys, reconciliation, compensation |
| Observability | Can you tell which step state is in and why it failed? | Correlation IDs, transition logs, metrics, alerts, traces |
| Recovery | Can it resume, compensate, or recover safely? | Runbooks, replay procedures, compensation plans, recovery tests |

### 7.1. Classifying Review Findings

- **Blocker:** Can violate data invariants, corrupt payment records, grant improper permissions, or trigger uncontrollable side effects. Do not release until redesigned.
- **High:** Retries or concurrency can cause duplicate updates, lost events, negative stock, or contradictory business states. Must be resolved before production load.
- **Medium:** Missing observability, timeout handling, retry bounds, or runbooks, making incidents hard to detect and recover from.
- **Low:** Unclear state names, docs, or error messages that do not yet alter flow correctness.

Each finding should describe the trigger condition, impact, evidence in the design, severity, owner, and closure criteria. Avoid vague comments like "improve transactions"; pinpoint which two operations belong in the same transaction and which invariant is at risk.

## 8. Test Suite Proving the Design

A good design review proposes tests capable of exposing bugs, not just testing the happy path.

| Test Type | Scenario | Result to Verify |
|---|---|---|
| State transition | Confirm an already `CANCELLED` order | Cannot transition back to `CONFIRMED` via a stale event |
| Invariant | Reserve multiple orders concurrently under low stock | `available` never goes negative; reservation totals match |
| Concurrency | Two requests reserve the last unit of stock | At most one request succeeds |
| Idempotency | Submit the same command key multiple times | Only one reservation and one logical payment request created |
| Key misuse | Reuse a key with a different payload | Request rejected; prior result not mistakenly returned |
| Partial failure | Reservation write succeeds, outbox insert fails | Transaction rolls back both changes |
| Delivery retry | Worker sends event, provider processes, response lost | Retry does not create a second charge |
| Duplicate event | Consumer receives the same `PaymentSucceeded` twice | Order and reservation transition only once |
| Compensation | Payment declined after stock reserved | Reservation released exactly once |
| Reconcile | Controller restarts mid-update across multiple resources | Next reconcile converges without duplicate resources |

Concurrency tests should run on a database with locking behavior matching the target environment. H2 is useful for repository tests, but does not replace concurrency testing on PostgreSQL, MySQL, or the actual production DBMS.

### 8.1. Verifying Atomicity via Fault Injection

Intentionally fail each step: after updating stock, before inserting the reservation; after writing outbox, before commit; after provider processing, before the worker marks sent; after updating the order, before the consumer writes its receipt. For each failure point, verify what committed, what rolled back, what gets retried, and what needs compensation.

If a failure cannot be simulated in a unit test, use transactional integration tests, test doubles for providers, or a staging environment with fault injection. Record final states and emitted events to prove the system converges to a valid outcome.

## 9. Example of a Review Finding

Suppose a pull request contains:

```java
@Transactional
public void placeOrder(Order order) {
    inventoryRepository.decrease(order.getSku(), order.getQuantity());
    orderRepository.save(order);
    paymentClient.charge(order.getPaymentDetails());
    order.confirm();
    emailClient.sendConfirmation(order.getCustomerEmail());
}
```

A concrete review finding can be written as:

> **Severity: Blocker — Calling payment and email systems inside a DB transaction.**
>
> If the provider captures payment but the request times out or the DB transaction rolls back, order state and payment result can diverge. If the email sends successfully and commit fails, the customer receives confirmation for an unsaved order. Additionally, the transaction holds connections and locks throughout network waits.
>
> **Required fix:** Inside the local transaction, check and reserve stock via conditional update, create order/reservation, and record the idempotency receipt and outbox event. After commit, a worker processes payment using a provider idempotency key. Confirm the order only after receiving and verifying the result; trigger email from an event after state is committed. Add tests for provider timeouts, delivery retries, and duplicate webhooks.

This finding clearly states the defect, trigger condition, impact, and required design change. It also tells the development team the acceptance criteria when resubmitting the pull request.

## 10. Question Template for Design Review Sessions

Before approving a design, ask the presenter to answer with concrete diagrams or examples:

1. Is the source of truth for this state a database, event log, or external system?
2. What are the states? Which transitions are forbidden? Who is authorized to transition them?
3. Which invariants must always hold? What mechanism enforces each invariant?
4. Which parts of the specification only evaluate data? Which parts can write or call external systems?
5. Which triggers, functions, plugins, lambdas, or controllers create indirect side effects?
6. Which data updates must commit together? Where do transactions start and end?
7. Can two concurrent requests read the same stale state? How do locks or versions handle it?
8. If a client retries, a worker restarts, or an event arrives repeatedly, what prevents side effects from happening twice?
9. What state represents an external service timeout? When are retries, lookups, or compensation permitted?
10. How are stuck intermediate states detected and recovered without corrupting data?
11. Can you replay or reconcile without re-sending emails, double-charging, or creating duplicate resources?
12. Which tests prove invariants, atomicity, idempotency, and recoverability?

If the answer is merely "the framework handles it", ask for the specific behavior of that framework, database, or provider and how it is verified in the version in use.

## 11. Design Acceptance Criteria

- [ ] State diagrams or transition tables exist for affected entities.
- [ ] Business invariants are explicitly written and paired with enforcement mechanisms.
- [ ] Declarative specifications are separated from unnecessary side effects.
- [ ] Triggers, plugins, lambdas, functions, and controllers with side effects are identified.
- [ ] Transaction boundaries encompass all updates that must be atomic.
- [ ] Anti-race-condition and concurrent update protections are in place.
- [ ] Retryable commands and events are protected by idempotency/deduplication.
- [ ] External side effects are handled post-commit or via proper orchestration workflows.
- [ ] Timeouts, duplicate events, partial failures, and compensating actions are specified.
- [ ] Tests exist for state transitions, concurrency, fault injection, and recovery.
- [ ] Logs, metrics, traces, and runbooks exist to determine state and recover.

## Conclusion

Design reviews for declarative systems must trace from states and invariants down to actual engine behavior. Identify where evaluation ends, where side effects begin, which data must commit together, and how the system handles retries, contention, timeouts, and partial failures. When these boundaries are explicit in the design and backed by tests, the system can maintain consistent state even as workflows span multiple components and executions.
