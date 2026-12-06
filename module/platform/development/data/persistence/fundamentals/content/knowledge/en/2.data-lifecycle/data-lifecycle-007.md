# Business State Transitions and Persistence Preconditions

> **Chapter:** Data Lifecycle  
> **Module:** DATA_PERSISTENCE_FUNDAMENTALS  
> **Scope:** Designing and persisting rule-compliant state transitions in Java applications, covering business constraints, transactions, isolation, concurrency handling, connection failures, security, and recoverability.

## 1. The Problem: "Writable" Does Not Mean "Allowed to Write"

An e-commerce application could write `SHIPPED` into an order's status column using a single `UPDATE` statement. Yet if the order was just created, has not been paid for, and has no shipping label, should it be allowed to transition straight to **handed over to carrier**?

A database may accept a string that is valid by data type yet **invalid by business rules**. Likewise, a "cancel order" request might be valid while unpaid, yet become invalid if another transaction already recorded a payment moments earlier.

Therefore, a persistence system must answer two questions simultaneously:

1. **Is the state transition permitted?** This depends on current state, requested operation, actor permissions, and business preconditions.
2. **How is the change persisted safely?** This depends on transactions, data constraints, concurrency control, commit confirmation, and error handling.

Lesson objectives:

- Represent an entity's lifecycle using states, events, and permitted transitions.
- Distinguish structural data validation from business preconditions and authorization.
- Organize validation logic **before persisting** and maintain correctness under concurrent requests.
- Design a Java persistence boundary with concrete code and SQL examples.
- Identify approaches for retries, idempotency, auditing, connection failures, and schema evolution.

## 2. Concepts to Keep Separate

**Business state** describes which stage of its lifecycle an entity is currently in. For example, an order may be **draft**, **submitted**, **paid**, **shipped**, or **cancelled**. State is business data that must be persisted whenever it governs subsequent operations.

**Command** expresses a user or system intent: "submit order," "confirm payment," "ship order," "cancel." A command can be rejected; receiving a command does not mean it succeeded.

**Event** describes something that has happened: "order was placed" or "payment was confirmed." In asynchronous event systems, distinguish an **incoming event notification** from an **event verified and successfully applied**.

**Transition** is a move from a source state to a target state, such as `DRAFT → SUBMITTED`. A transition is accepted only when all relevant preconditions are satisfied.

**Guard** is a condition that must hold true to execute a transition, such as "the order has at least one line item" or "payment proof has been verified."

**Invariant** is a rule that must always hold for valid data, such as "total amount is non-negative" or "one tracking number cannot mistakenly link to two different orders."

| Concept | Question to Answer | Example |
| --- | --- | --- |
| State | Where is the record in its lifecycle? | `SUBMITTED` |
| Command | What does the actor want to do? | `ConfirmPayment` |
| Guard | Are the preconditions satisfied? | Payment matches order and exact amount |
| Transition | Moving from which state to which state? | `SUBMITTED → PAID` |
| Invariant | What must never be violated? | Ordered item quantity must be positive |
| Persistence | How is the change written and confirmed? | Conditional update inside a transaction |

Note: business state differs from technical state such as **request processing**, **connection open**, or **job retrying**. Sometimes technical states also need durable storage, but avoid mixing them into the same column if they represent two distinct lifecycles.

## 3. Running Example: Order Lifecycle

Consider an ordering system with six states:

- `DRAFT` — draft order; the buyer can still edit contents.
- `SUBMITTED` — the buyer confirmed placement; the system locked required details.
- `PAID` — a valid payment has been verified and recorded by the system.
- `SHIPPED` — goods have been handed over for delivery.
- `DELIVERED` — delivery completed per the designed workflow.
- `CANCELLED` — order cancelled under allowed rules.

The diagram below shows a **simplified workflow**. Production systems may need extra states such as payment failed, refunded, delivery failed, or returned.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: SubmitOrder
    DRAFT --> CANCELLED: CancelOrder
    SUBMITTED --> PAID: ConfirmPayment
    SUBMITTED --> CANCELLED: CancelOrder (unpaid)
    PAID --> SHIPPED: ShipOrder
    SHIPPED --> DELIVERED: ConfirmDelivery
    DELIVERED --> [*]
    CANCELLED --> [*]
~~~

The diagram defines the **allowed edges**. Each edge also needs specific guards:

| Current State | Command | Target | Typical Preconditions |
| --- | --- | --- | --- |
| `DRAFT` | `SubmitOrder` | `SUBMITTED` | At least one line item; valid shipping info; user authorized |
| `DRAFT` | `CancelOrder` | `CANCELLED` | Order owner or authorized actor |
| `SUBMITTED` | `ConfirmPayment` | `PAID` | Trusted payment, matching order, matching amount, not already applied |
| `SUBMITTED` | `CancelOrder` | `CANCELLED` | No successful payment or separate obligation requiring handling |
| `PAID` | `ShipOrder` | `SHIPPED` | Shipping details present; eligible for fulfillment; authorized staff |
| `SHIPPED` | `ConfirmDelivery` | `DELIVERED` | Delivery proof or valid confirmation |

In this model, `DRAFT → SHIPPED` is **invalid**, even if a caller manually passes `status = "SHIPPED"`. Likewise, `DELIVERED → DRAFT` does not exist in the graph. Returns or refunds require their own workflow rather than arbitrarily "rewinding" the order status by overwriting the column.

### Terminal State Does Not Mean Deleted Data

`CANCELLED` and `DELIVERED` are terminal states of **the order workflow under consideration**. Order records often must still be retained for lookup, accounting, reconciliation, auditing, or support requests. Business cancellation and physical data deletion are two different operations.

## 4. When Is a Change Allowed to Persist?

We can express the conditions conceptually:

~~~text
Transition permitted =
    valid source state
    AND command in allowed transitions
    AND actor authorized
    AND business guards satisfied
    AND target data preserves invariants

Persist succeeded =
    valid change applied atomically
    AND no unresolved concurrency conflict
    AND operation confirmed per storage contract
~~~

These are two **related yet distinct** layers of conditions. Checking beforehand and then calling `save` can still fail correctness if data changed between the two steps; thus, the persistence layer must re-enforce critical conditions at write time.

### 4.1. Valid Source State and Command

First, confirm the record is **actually** in an allowed state. For instance, `ConfirmPayment` applies only to `SUBMITTED` orders in this model. Do not trust a status sent by the client; read or check the authoritative data source's current state directly.

### 4.2. Actor Authorization

A customer may only act on orders they own, unless granted special privileges. Warehouse staff may be allowed to transition an order to `SHIPPED` without being allowed to confirm payments. Permissions must be enforced server-side from trusted identity claims, never from an `isAdmin` field submitted by the client.

### 4.3. Guards and Required Data

Submitting an order may require a non-empty item list, positive line quantities, a complete shipping address, and active purchasable products. Shipping may require a tracking code and pre-dispatch checks.

Not all guards live on the same database row. For instance, shipping might need to check inventory, line items, and staff permissions. Related changes require consistent transaction boundaries.

### 4.4. Post-Transition Invariants

Even when the new status is in the allowed list, data can still be inconsistent. For example, a `PAID` order without verified payment information is untrustworthy; a `SHIPPED` order lacking a tracking reference may violate shipping policy.

Invariants can be enforced at multiple places: domain models, services, conditional updates, and `CHECK`/`UNIQUE`/`FOREIGN KEY` constraints in the database. Not every business rule can be fully expressed as a single SQL constraint.

### 4.5. Concurrency Checks at Write Time

Two requests may both see a `SUBMITTED` order. Request A wants to cancel; request B just confirmed payment. If both read and write without conditions, the final state depends on whichever writes last, potentially losing the earlier request's result.

Therefore, **checking guards in RAM** is not enough: locks, version checks, conditional updates, or appropriate transaction isolation levels are needed to protect preconditions at write time.

## 5. Distinguishing Structural Validity from Valid State Transitions

Validation layers serve different roles:

| Validation Layer | Example Condition | Outcome on Violation |
| --- | --- | --- |
| Format/type | `orderId` is a UUID, quantity is an integer | Reject input payload |
| Database constraint | `status` in allowed set; total non-negative | Database rejects invalid values |
| Lifecycle rules | `PAID` cannot transition directly back to `DRAFT` | Reject business command |
| Access control | Only order owner may edit their draft | Reject unauthorized action |
| Concurrency | Current version equals version read | Detect conflict; do not silently overwrite |
| Effect uniqueness | A payment event must not be credited twice | Return already-processed result or apply idempotency rules |

For example, a database `CHECK (status IN (...))` constraint only guarantees values belong to the list of statuses. It **does not automatically know** that `DRAFT → PAID` is an illegal jump. Validating transition edges and guards must happen in business logic and/or conditional write statements.

## 6. State-Dependent Editing Rules

Beyond state transitions, **which fields may be edited** also evolves through the lifecycle:

| State | What Can Be Edited? | What Should Be Restricted |
| --- | --- | --- |
| `DRAFT` | Line items, quantities, shipping address, notes | Disallow modifying identifiers or fields owned by others |
| `SUBMITTED` | Selected support info per policy; valid pay/cancel actions | Disallow arbitrarily changing locked prices or quantities |
| `PAID` | Shipping details per permissions and workflow | Disallow modifying original total or payment proof |
| `SHIPPED` | Delivery progress updates via verified events | Disallow editing data already used for dispatch records |
| `DELIVERED`/`CANCELLED` | Notes, support requests, separate adjustment records | Disallow overwriting finalized history with draft values |

An API like `PATCH /orders/{id}` that accepts any client-sent field and updates the whole record creates a **mass assignment** risk: callers might alter `status`, `totalMinor`, or `ownerId` outside allowed commands.

A better approach exposes business-meaningful commands such as `UpdateDraftOrder`, `SubmitOrder`, `CancelOrder`, or `ConfirmPayment`, each with its own input schema. Even with a PATCH API, the server must strictly whitelist fields and check permissions.

### Distinguishing Drafts from Finalized Data

In some systems, users need to save incomplete drafts. In those cases, rules for **saving a draft** can be looser than rules for **submitting/confirming**. For instance:

- A draft might omit a full shipping address.
- When transitioning to `SUBMITTED`, the address and item list must be valid.
- When transitioning to `PAID`, trusted payment proof must exist.

Do not impose all final-state guards on drafts, as that prevents users from saving unfinished work. Still, fundamental invariants such as ownership, identity, and data types must always be protected.

## 7. Implementing Rules in Java

The example below models an order domain on Java 17+. A transition method **produces a proposed new state**, without yet writing to the database:

~~~java
import java.time.Instant;
import java.util.UUID;

enum OrderStatus {
    DRAFT, SUBMITTED, PAID, SHIPPED, DELIVERED, CANCELLED
}

record Order(
        UUID id,
        long customerId,
        OrderStatus status,
        long version,
        int itemCount,
        long totalMinor,
        Instant submittedAt) {

    Order submit(Instant at) {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can be submitted");
        }
        if (itemCount <= 0 || totalMinor < 0) {
            throw new IllegalArgumentException(
                    "Order has no items or invalid total amount");
        }
        if (at == null) {
            throw new IllegalArgumentException("Submission timestamp is required");
        }
        return new Order(
                id, customerId, OrderStatus.SUBMITTED,
                version + 1, itemCount, totalMinor, at);
    }
}
~~~

`submit` returns a new copy with status `SUBMITTED` when guards pass. If the source status is not `DRAFT`, it fails immediately in the domain. **Returning a new object does not mean the data has been persisted successfully.**

The application can use a repository contract:

~~~java
import java.time.Instant;
import java.util.ConcurrentModificationException;
import java.util.Optional;
import java.util.UUID;

interface OrderRepository {
    Optional<Order> findById(UUID id);

    // Returns true only if exactly one record transitioned.
    boolean saveTransition(
            Order proposed,
            OrderStatus expectedStatus,
            long expectedVersion);
}

final class SubmitOrderService {
    private final OrderRepository repository;

    SubmitOrderService(OrderRepository repository) {
        this.repository = repository;
    }

    void submit(UUID orderId, long actingCustomerId, Instant now) {
        Order current = repository.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Order not found"));

        if (current.customerId() != actingCustomerId) {
            throw new SecurityException("Not authorized to submit order");
        }

        Order proposed = current.submit(now);
        boolean saved = repository.saveTransition(
                proposed, current.status(), current.version());

        if (!saved) {
            throw new ConcurrentModificationException(
                    "Order changed concurrently; reload state required");
        }
    }
}
~~~

This pattern illustrates:

1. **Application service** coordinating requests, identity, and data access.
2. **Domain** validating source state and intrinsic guards.
3. **Repository** persisting transitions with overwrite-prevention conditions.

The example is intentionally simplified: it omits multi-line handling, inventory locking, pricing policy verification, and payment checks. When guards span multiple records, checking only a previously read object is insufficient; protect reading, deciding, and writing inside the same transaction or use equivalent concurrency control.

## 8. Conditional Writes and Optimistic Locking in SQL

Suppose the orders table uses a simple schema in PostgreSQL syntax:

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN (
            'DRAFT', 'SUBMITTED', 'PAID',
            'SHIPPED', 'DELIVERED', 'CANCELLED'
        )
    ),
    version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
    item_count INTEGER NOT NULL DEFAULT 0 CHECK (item_count >= 0),
    total_minor BIGINT NOT NULL DEFAULT 0 CHECK (total_minor >= 0),
    submitted_at TIMESTAMPTZ,
    paid_at TIMESTAMPTZ,
    CHECK (
        status NOT IN ('SUBMITTED', 'PAID', 'SHIPPED', 'DELIVERED')
        OR (item_count > 0 AND submitted_at IS NOT NULL)
    ),
    CHECK (
        status NOT IN ('PAID', 'SHIPPED', 'DELIVERED')
        OR paid_at IS NOT NULL
    )
);
~~~

These constraints protect part of the data regardless of which API issues the write. They **do not validate full transition history** and do not prove a payment was genuinely valid. Payment verification must reside in a dedicated workflow.

To execute `DRAFT → SUBMITTED`, the repository can issue a conditional update:

~~~sql
UPDATE orders
SET status = 'SUBMITTED',
    submitted_at = :submittedAt,
    version = version + 1
WHERE id = :orderId
  AND customer_id = :customerId
  AND status = 'DRAFT'
  AND version = :expectedVersion
  AND item_count > 0;
~~~

Names prefixed with `:` denote data-access layer parameters, e.g., bound via `PreparedStatement` or a framework. This is not SQL meant to run verbatim in every SQL console.

After the statement, the **updated row count** is vital information:

- **1 row:** the transition applied at the statement level; if inside a transaction, it must still commit successfully.
- **0 rows:** the record does not exist, wrong owner, source is not `DRAFT`, version changed, or a guard failed. The application must re-read/re-evaluate to respond accurately per access controls.
- **Database error/timeout:** you cannot assert success or failure solely from catching an exception; handle according to transaction context and commit outcome.

The condition `status = 'DRAFT' AND version = :expectedVersion` is an example of **optimistic concurrency control**. If two requests both read version 4, the first writes and increments to 5, preventing the second from silently overwriting based on version 4.

### When Line Items Change Concurrently

In the example, `item_count` sits directly on the order row and is checked by `UPDATE`. If real data is normalized into a separate `order_items` table, line-item edits must also be coordinated with order submission. One approach has all line-item modifications lock the parent `orders` row and execute only while the order is `DRAFT`. Upon submission, the transaction uses the same locking convention and re-validates all conditions.

Simply adding a `version` column to `orders` is **insufficient** if another thread modifies `order_items` without locking or incrementing the corresponding aggregate version.

## 9. Transactions: Decision and Write Must Form One Unit

When a transition causes multiple effects, related updates must stay synchronized. For example, confirming an order might require:

1. Verifying the order is still `DRAFT` with valid line items.
2. Locking prices per rules and reserving or deducting inventory per design.
3. Updating the order to `SUBMITTED`.
4. Recording a business event for other components to process.

If step 3 succeeds while step 2 fails, data becomes inconsistent. The usual solution is a database transaction paired with inventory-protecting constraints. The logic below is **pseudocode**, not a standalone runnable SQL script:

~~~text
BEGIN TRANSACTION
    lock/inspect related records
    validate guards and permissions from trusted data
    update inventory via conditional operation
    update order if status/version remain valid
    write outbox event in the same database if needed
COMMIT

If any mandatory step fails:
    ROLLBACK
~~~

If the transaction rolls back, never announce that the status changed. Also, **a database transaction does not automatically wrap external network calls into the same atomic transaction**. Sending an email or calling a payment gateway mid-transaction can result in notifications being sent while data rolls back.

A common pattern is the **transactional outbox**: update business data and write an outbox record in the same transaction; a worker sends messages from the outbox afterward. Recipients must handle duplicate delivery because messages may be redelivered. When workflows span multiple services, design explicit state machines and compensating actions for each step.

### Isolation Levels Do Not Replace Business Rules

`READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` address different concurrency anomalies depending on the DBMS. Never assume turning on transactions or relying on the default isolation level suffices. Rules like "do not overbook," "do not double-charge," or "do not generate two shipments" still require constraints, conditional statements, and sometimes locking or serializable transactions.

## 10. Idempotency: Handling Re-Sent Requests

In real systems, requests can arrive twice due to repeated user clicks, client retries, or message redelivery. When an operation means **create another** or **record money**, executing twice can cause serious damage.

For example: a payment gateway sends the same `payment_succeeded` event twice. The application must verify:

- Did the event come from a trusted, authenticated source?
- Was `providerEventId` already processed successfully?
- Do amount, currency, and order reference match the order's details?
- Is the order still in `SUBMITTED` state?
- If the order was cancelled before the event arrived, how should late payment be handled?

One design stores `provider_event_id` with a unique constraint while updating order status in the **same transaction**. When a duplicate event arrives, return the "already processed" outcome based on the existing record rather than repeating the effect.

Never treat a client-supplied arbitrary event ID as proof of payment. Only after verifying with a trusted source may the application record `PAID`. If a payment event arrives after the order is already `CANCELLED`, never force the order back to `PAID` automatically; follow a separately defined reconciliation/refund workflow.

**Idempotency** also helps when commit outcomes are unknown. If the connection drops right after sending `COMMIT`, the system may have persisted the data even though the client sees a timeout. Instead of creating a new order with another ID, reuse the same request key to look up status and decide whether to proceed.

## 11. Recording Change History and Auditing

The current `status` column only answers **which state the order is in now**. To know **who**, **when**, and **why** it transitioned, you may need a history table:

~~~sql
CREATE TABLE order_status_history (
    event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL REFERENCES orders(id),
    from_status TEXT NOT NULL,
    to_status TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    reason TEXT,
    occurred_at TIMESTAMPTZ NOT NULL
);
~~~

Upon a successful transition, the application inserts a history record **in the same transaction** as the `orders` update. For sensitive actions, also capture request ID, actor type, event source, and reconcilable evidence. Limit personal data inside history logs and enforce read permissions on history.

| Field | Purpose |
| --- | --- |
| `from_status`, `to_status` | Shows the transition edge executed |
| `actor_id` | Supports permission audits and incident investigation |
| `occurred_at` | Provides the business timestamp |
| `reason` | Explains actions such as order cancellation |
| `event_id` or `request_id` | Supports tracing and duplicate-processing prevention |

Action history, domain events, and event sourcing are related yet distinct concepts. Adding an audit table **does not automatically make** a system event-sourced. If current state is rebuilt from an event stream, requirements around ordering, versioning, event schemas, and replay are significantly stricter.

## 12. State in Java Applications vs. Committed State

In Java, an object may hold `OrderStatus.PAID` after code assigns it or builds a new copy, while the database remains at `SUBMITTED`. This gap arises when:

- The application updated the object without calling the repository yet.
- The ORM detected dirty fields without flushing yet.
- SQL was sent, but the transaction has not committed yet.
- The transaction rolled back.
- Commit succeeded, yet the application lost connection before receiving the response.

In JPA/Hibernate, `flush` synchronizes persistence-context changes to SQL operations; **it does not mean** commit succeeded and does not guarantee effects are visible to other transactions. Inspect your framework's transaction boundaries and never emit success notifications based on in-RAM objects before system commitments complete.

For asynchronous workflows, an API can return **accepted for processing**, provided it states the commitment accurately: "request received" differs from "order paid" or "order shipped." Persist separate intermediate processing state so clients can poll progress.

## 13. When to Reject, Retry, or Report a Conflict?

| Scenario | Appropriate Handling |
| --- | --- |
| Input missing or wrong type | Reject and indicate invalid fields |
| User lacks permission on order | Reject per authorization policy |
| Command has no valid transition edge | Reject as a state/business conflict |
| Guards fail even though source state matches | State missing conditions or run corresponding business flow |
| Version mismatch; row updated concurrently | Reload state; report conflict or bounded retry if safe |
| Deadlock or DB-flagged retryable transaction error | Roll back, start a fresh transaction, and retry with bounds |
| Connection drop near commit time | Do not guess outcome; look up by stable ID before resending |
| Successfully processed event redelivered | Return processed result via idempotency mechanism |
| Late event conflicts with current state | Run reconciliation/compensation workflow; never ignore or blindly overwrite |

In HTTP APIs, you might use `400` for malformed input, `403` for insufficient permissions, `404` for nonexistent resources, and `409` for state or version conflicts. Exact mapping depends on API conventions and avoiding leaking the existence of others' data. More important than HTTP status codes is **reporting the true reason without creating the illusion that an operation was persisted**.

### Retries Are Safe Only When Effects Are Repeatable

Ordinary reads are easier to retry than payments or inventory deductions. When retrying due to conflict, you must **re-read fresh state** and re-evaluate guards. Never blindly repeat a statement with a stale version or overwrite using the original request's values.

## 14. Automatic Transitions, Timeouts, and Stale Data

Not every transition comes from a user clicking a button. A `SUBMITTED` order may auto-cancel after a payment deadline if policy permits. A scheduled job might run:

~~~sql
UPDATE orders
SET status = 'CANCELLED',
    version = version + 1
WHERE status = 'SUBMITTED'
  AND submitted_at < :cutoff;
~~~

This is a **simplified** example. Production systems must also check payment status, grace-period policies, pending payment attempts, and races with incoming webhooks. Relying purely on time lets a job cancel an order right as payment is confirmed externally.

The solution must place critical conditions inside the same transaction/lock boundary, or coordinate via a workflow designed for late events. Scheduled jobs must be idempotent, resumable after restarts, and record execution outcomes for monitoring.

**Business time** also needs clear definition: take timestamps from a trusted system clock, store in UTC when appropriate, and specify exact expiration rules. Never trust client-supplied timestamps to decide privileges that could be abused.

## 15. Changing Rules When Data Already Exists

Suppose a new `PAYMENT_PENDING` state is introduced between `SUBMITTED` and `PAID`. The team must evaluate:

1. **Existing data:** how will orders currently in `SUBMITTED` be handled?
2. **Schema:** valid state lists in constraints, enums, and mappings must be updated safely.
3. **Application versions:** during rolling deployments across instances, do older instances understand the new state?
4. **Transition conditions:** how do commands and guards change?
5. **Events and history:** can older consumers process new events? Is schema versioning needed?
6. **Testing and operations:** can the release be rolled back without making data unreadable?

Typically, roll out changes in compatible phases: support reading the new state, update schemas and migrations, then enable the new write path. For legally or financially meaningful states, never "fix" data by directly editing database columns without history and reconciliation.

## 16. Practice Scenarios

**Scenario A — Submitting an order twice.** Two requests both read a `DRAFT` order at version 7 and both call `SubmitOrder`. The first updates to `SUBMITTED` version 8. What should the second request return? Why is checking `status` in Java before saving insufficient?

**Hint:** The second request's conditional update `WHERE status = 'DRAFT' AND version = 7` affects 0 rows; the application re-queries and handles it as a conflict—or as the same already-executed request if a suitable idempotency mechanism is in place.

**Scenario B — Cancelling during payment.** An order is `SUBMITTED`. A scheduled job tries to cancel it due to expiration at the exact same moment a webhook reports payment success. Propose a decision rule for transitioning to `CANCELLED` vs. `PAID` and how to protect that rule under concurrent execution.

**Hint:** Define cutoff timestamps, authoritative payment state, operation ordering or coordination, transactional update conditions, and a reconciliation workflow for late-arriving payments.

**Scenario C — Incomplete draft.** A user saves a draft order without a shipping address. Should it be rejected? What about when they submit the order?

**Hint:** Draft saves can allow partial details; transitioning to `SUBMITTED` must run guards verifying all required fields.

**Scenario D — Connection drop at commit.** An API sends an order-creation command, then loses connectivity without knowing whether the database committed. The client retries with the same `idempotencyKey`. What must the system store and look up to avoid creating two orders?

**Hint:** Persist a unique request key linked to the business outcome within the same transaction boundary; on retry, check for the already-processed outcome before creating a new order.

## 17. Checklist for Designing Persisted State Transitions

- [ ] Clearly diagrammed or described states, commands, valid edges, and terminal states.
- [ ] Distinguished draft persistence from business confirmation; mandatory rules depend on stage.
- [ ] Identified guards, invariants, and permissions for every transition.
- [ ] Prevented clients from directly modifying status, prices, permissions, or ownership outside allowed commands.
- [ ] Protected critical preconditions at write time using versions, conditional updates, locks, or transactions.
- [ ] Established atomic boundaries and error-handling plans for multi-record changes.
- [ ] Defined mechanisms to prevent duplicate processing, handle late events, and resolve indeterminate commits.
- [ ] Included transition history logging where auditing/traceability is required.
- [ ] Reviewed security, migration, backup, and historical-read permissions.
- [ ] Ensured API responses clearly separate business rejections, conflicts, infrastructure errors, and persisted successes.

## 18. Summary

A state change is **allowed to persist only** when the command matches the current lifecycle state, the actor is authorized, guards are satisfied, and the new state preserves business invariants. After making the decision, the system must still guard writes against concurrent races, ensure proper transactions, and report success only according to confirmed outcomes.

In Java applications, separating **the domain that decides state transitions**, **the service that coordinates permissions and workflows**, and **the repository that executes conditional updates** builds a clearer, more trustworthy system. Deeper topics on schemas, indexes, isolation levels, connection errors, data evolution, security, backups, and performance all serve one goal: **persisting only genuinely valid business transitions, across time and across failures**.
