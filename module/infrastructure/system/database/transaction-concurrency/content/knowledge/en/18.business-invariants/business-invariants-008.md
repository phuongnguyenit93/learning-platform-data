# Order Status and Atomic Conditional State Transitions

An order is not just a collection of columns that can be updated arbitrarily. It moves through an ordered lifecycle: created, awaiting payment, paid, processing, shipped, and finally delivered or cancelled. Each state permits specific actions; other actions must be rejected.

When multiple requests or workers handle the same order concurrently, reading the status and updating it in two separate statements can create a race condition. Two parties can both read `PENDING`, both believe they are authorized to process it, and perform two incompatible state transitions. A vital safeguard is **putting the source status and business conditions directly into the update statement**, so the database verifies the conditions and transitions the state as a single atomic operation.

For example, only one worker may claim an order awaiting processing:

```sql
UPDATE orders
SET status = 'PROCESSING',
    processing_started_at = CURRENT_TIMESTAMP
WHERE id = :orderId
  AND status = 'PAID';
```

If the statement updates one row, the worker has claimed the right to transition the order from `PAID` to `PROCESSING`. If it updates zero rows, the order either does not exist or is no longer in `PAID` status; the worker must not proceed as if it had claimed the order.

## 1. Order Status Is a State Machine

A **state machine** describes valid states and the allowed transitions between them. For an order, status reflects business progress and determines which actions can happen next.

Example of a simple workflow:

```text
CREATED -> PENDING_PAYMENT -> PAID -> PROCESSING -> SHIPPED -> DELIVERED
   |              |
   | cancel       | cancel or expire
   v              v
              CANCELLED
```

Depending on policy, a `PAID` or `PROCESSING` order might be cancelled through a dedicated workflow; a `SHIPPED` order might require a return flow rather than reverting to `PAID`. The diagram only illustrates one set of transitions. What matters is that transitions are explicitly defined by business rules.

A state transition table helps express the rules:

| Current Status | Target Status | Condition or Event |
|---|---|---|
| `CREATED` | `PENDING_PAYMENT` | Order is confirmed and awaiting payment. |
| `CREATED` | `CANCELLED` | Customer cancels before payment. |
| `PENDING_PAYMENT` | `PAID` | Payment verified successfully. |
| `PENDING_PAYMENT` | `CANCELLED` | Cancelled or payment expired per policy. |
| `PAID` | `PROCESSING` | Worker claims order for fulfillment. |
| `PROCESSING` | `SHIPPED` | Order handed off to shipping carrier. |
| `SHIPPED` | `DELIVERED` | Valid delivery confirmation received. |

Terminal states like `CANCELLED` and `DELIVERED` normally forbid arbitrary transitions. Refunds, returns, or order reopening should be modeled as separate business workflows with explicit states and audit history.

### Why Should Status Not Be Modified Arbitrarily?

If every API can execute `UPDATE orders SET status = :status`, any caller can skip business steps. An order could jump straight from `CREATED` to `SHIPPED`, or from `CANCELLED` to `DELIVERED`, even though intermediate conditions were never met.

The application should expose business-named actions such as `confirmPayment`, `startProcessing`, `shipOrder`, and `cancelOrder` rather than letting callers supply an arbitrary status value. The database must still verify the source status inside the update statement to handle concurrency.

## 2. Race Condition When Reading Status Before Updating

Suppose order `#5001` is in `PAID` status. Two workers both want to claim it for processing.

An error-prone implementation:

```text
Worker A: SELECT status -> PAID
Worker B: SELECT status -> PAID

Worker A: sees PAID, decides to process
Worker B: sees PAID, decides to process

Worker A: UPDATE status = PROCESSING
Worker B: UPDATE status = PROCESSING

Worker A: starts packing
Worker B: also starts packing
```

Both workers act on a stale status. If the `UPDATE` omits the source status condition, both can succeed and perform duplicate work.

The problem lies in the window between checking and using data (*time-of-check to time-of-use*, TOCTOU). Status can change after the `SELECT` and before the `UPDATE`.

### Conditional State Transition

Place the source status condition in `WHERE`:

```sql
UPDATE orders
SET status = 'PROCESSING',
    processing_started_at = CURRENT_TIMESTAMP
WHERE id = 5001
  AND status = 'PAID';
```

The database evaluates the condition and updates the row in a single statement. When two workers execute concurrently, one statement updates the row first. When the second statement runs, the status is no longer `PAID`, so the predicate no longer matches and zero rows are updated.

Outcome:

| Worker | Updated Rows | Result |
|---|---:|---|
| A | `1` | Granted claim via `PAID → PROCESSING` transition. |
| B | `0` | Cannot claim using stale state; must stop or read current status to handle per policy. |

This is a row-level **compare-and-set** operation: mutate only if the current value still equals the value required by the action.

## 3. Designing the UPDATE Statement for Atomic Transitions

A state-transition statement should include at minimum:

1. The order's identifying key.
2. The allowed source status(es).
3. Business conditions that can be checked directly inside the statement.
4. The target status and accompanying fields that must be recorded together.

Example transitioning an order from `PENDING_PAYMENT` to `PAID` after the server verifies payment:

```sql
UPDATE orders
SET status = 'PAID',
    paid_at = CURRENT_TIMESTAMP,
    payment_reference = :paymentReference
WHERE id = :orderId
  AND status = 'PENDING_PAYMENT';
```

Only a request matching the expected source status can perform the transition. Payment timestamp and payment reference are written in the same statement as `status` to avoid a `PAID` row missing payment details due to two separate writes.

If additional conditions must be checked, include them in `WHERE`:

```sql
UPDATE orders
SET status = 'PROCESSING',
    processing_started_at = CURRENT_TIMESTAMP
WHERE id = :orderId
  AND status = 'PAID'
  AND payment_reference IS NOT NULL
  AND total_amount > 0;
```

This only illustrates single-row conditions. Rules requiring queries across other tables or multi-row aggregates need dedicated concurrency mechanisms; not every business condition can safely fit into a simple `WHERE` clause.

### Reading the Affected Row Count

When updating a single order by primary key:

- `1` row: conditions matched and the statement transitioned the status.
- `0` rows: no order satisfied all conditions. The order may not exist, its status changed, or a business predicate no longer holds.

Never treat `0` as success. Also do not assume it always means “another worker already claimed the order”; other causes are possible.

If the API must distinguish specific failure reasons, run a read query after the failed update—in a new transaction or appropriately per isolation level. The follow-up read is only for explaining the response; the update decision must still rely on the conditional statement.

Example handling in the service layer:

```java
int changed = orderRepository.startProcessing(orderId);

if (changed == 1) {
    return StartResult.started();
}

return StartResult.notTransitioned();
```

The repository can execute a native update or equivalent statement. When using an ORM, note that bulk updates may bypass the persistence context or automatic versioning; synchronize in-memory entities and transactions per your ORM's semantics.

## 4. Protecting Critical Transition Conditions

Source status is only one part of the invariant. A transition may also require verifying amounts, permissions, deadlines, inventory, or relationships with other data.

### Cancelling an Unpaid Order

If a customer may only cancel orders awaiting payment:

```sql
UPDATE orders
SET status = 'CANCELLED',
    cancelled_at = CURRENT_TIMESTAMP,
    cancellation_reason = :reason
WHERE id = :orderId
  AND customer_id = :customerId
  AND status IN ('CREATED', 'PENDING_PAYMENT');
```

The `customer_id` filter scopes the action to the calling customer's order; application-layer authorization checks remain necessary. The status predicate prevents a cancel request from overwriting an order already paid or shipped.

If payment succeeds and a cancellation request arrives concurrently, both operations contend on the same row. Only one transition from the eligible source status can win according to database execution order. If payment wins first, the cancel update no longer matches; if cancel wins first, the mark-`PAID` update no longer matches. Actual payment processing still requires reconciliation with the payment gateway, yet the database status is never overwritten blindly by two unconditional updates.

### Shipping Only After Processing

```sql
UPDATE orders
SET status = 'SHIPPED',
    shipped_at = CURRENT_TIMESTAMP,
    tracking_number = :trackingNumber
WHERE id = :orderId
  AND status = 'PROCESSING';
```

A shipping worker cannot move an order still in `PENDING_PAYMENT` directly to `SHIPPED` using this statement. `tracking_number` and `shipped_at` are recorded together with the target status.

### Checking Quantities Before Claiming an Order

If claiming an order also depends on an inventory row or assignment row, a predicate on `orders` alone cannot protect data in another table. Coordinate all changes within the same transaction using conditional updates or appropriate locks per resource.

For example, the transaction can:

1. Transition the order `PAID → PROCESSING` with a conditional statement.
2. Deduct stock via `UPDATE inventory ... WHERE available >= :quantity`.
3. If either step fails, roll back the entire transaction.
4. Commit only when both the state transition and stock deduction succeed.

Never commit `PROCESSING` if the stock deduction fails when business rules require both changes to succeed together.

## 5. Recording Transition History in the Same Transaction

Storing only the current status makes queries fast, yet it does not tell who changed it, when, or why. A history table (*order status history*) can record every transition:

```sql
CREATE TABLE order_status_history (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    from_status VARCHAR(30),
    to_status VARCHAR(30) NOT NULL,
    changed_at TIMESTAMP NOT NULL,
    changed_by VARCHAR(100),
    reason VARCHAR(500),
    CONSTRAINT fk_order_history_order
        FOREIGN KEY (order_id) REFERENCES orders(id)
);
```

When transitioning status, update the current row and insert the history row in the same transaction:

```sql
BEGIN;

UPDATE orders
SET status = 'PROCESSING',
    processing_started_at = CURRENT_TIMESTAMP
WHERE id = :orderId
  AND status = 'PAID';

-- Only INSERT history if the UPDATE above updated exactly one row.
INSERT INTO order_status_history (
    id, order_id, from_status, to_status,
    changed_at, changed_by, reason
)
VALUES (
    :historyId, :orderId, 'PAID', 'PROCESSING',
    CURRENT_TIMESTAMP, :actor, 'Worker claimed order'
);

COMMIT;
```

The application must verify the row count before inserting history. If the update affected `0` rows, never insert a fake history event as though the transition succeeded. If inserting history fails, roll back the transaction so the status does not change by itself.

You can use `UPDATE ... RETURNING` in PostgreSQL or `OUTPUT` in SQL Server to obtain old/new state or confirm the updated row, though syntax varies across engines. A more portable approach is checking the row count in the same transaction and then inserting history.

### History Is Business Data

Do not arbitrarily update or delete history rows. If a mistake needs correction, consider appending an adjustment event with actor, reason, and timestamp. Immutable history supports dispute investigation, reconciliation, and auditing.

## 6. Conditional State Transitions Combined with Version

Checking source status is usually enough to stop two workers from both transitioning `PAID` to `PROCESSING`. However, if other fields also affect the decision, add a `version` column to detect any row modification since the client read it:

```sql
UPDATE orders
SET status = 'PROCESSING',
    version = version + 1,
    processing_started_at = CURRENT_TIMESTAMP
WHERE id = :orderId
  AND status = 'PAID'
  AND version = :expectedVersion;
```

Here there are two predicates:

- `status = 'PAID'` guarantees a valid transition from the current business state.
- `version = :expectedVersion` guarantees the client is operating on the exact revision it read.

Both are not always required. A worker merely claiming the right to advance the current status can use `status` as the compare-and-set predicate. A multi-field editing UI may need `version` to detect stale reads even when `status` has not changed.

If the statement updates `0` rows, the application must distinguish whether status changed, version changed, or the row does not exist if business rules require it. Any subsequent read only explains the result; it does not replace the atomic predicate.

## 7. Enforcing Valid Status Domains in the Database

Beyond transition statements, the schema should forbid invalid status values. Example:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(30) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT ck_orders_status
        CHECK (status IN (
            'CREATED',
            'PENDING_PAYMENT',
            'PAID',
            'PROCESSING',
            'SHIPPED',
            'DELIVERED',
            'CANCELLED'
        ))
);
```

`CHECK` guarantees `status` belongs to the allowed value set. It does not automatically enforce valid transitions between two states. For instance, both `CREATED` and `SHIPPED` are individually valid values, yet `CREATED → SHIPPED` may violate workflow rules. Transition rules must be enforced by conditional statements, stored procedures, properly designed triggers, or equivalent transactional mechanisms.

Another organization option is a lookup table with a foreign key:

```sql
CREATE TABLE order_statuses (
    code VARCHAR(30) PRIMARY KEY,
    description VARCHAR(200) NOT NULL
);

ALTER TABLE orders
ADD CONSTRAINT fk_orders_status
FOREIGN KEY (status) REFERENCES order_statuses(code);
```

A foreign key helps manage a configurable status set, yet it still only verifies that the target status exists. It does not check source status or transition edges.

## 8. When Do You Need a Transition-Edge Definition Table?

For complex or configurable workflows, valid transition edges can be stored in a table:

```sql
CREATE TABLE allowed_order_transitions (
    from_status VARCHAR(30) NOT NULL,
    to_status VARCHAR(30) NOT NULL,
    PRIMARY KEY (from_status, to_status)
);
```

The application can verify that the status pair exists in this table. However, running `SELECT` followed by an unconditional `UPDATE` still leaves a race condition. Use a conditional statement referencing the transition table, a stored procedure, or appropriate locking so validation and update share the same atomic guarantee.

There is no need for an edge table for a small, fixed state machine. Code enums, rule tables, or stored procedures are design choices; what matters is having one clear source of truth for rules and enforcing it on every transition path.

## 9. Idempotency When Receiving the Same Event Multiple Times

In distributed systems, the same webhook or message may be redelivered. For example, a payment gateway sends `payment_succeeded` multiple times for the same payment. A conditional transition prevents transitioning `PENDING_PAYMENT` to `PAID` twice, yet the application still needs to handle duplicate events and record outcomes.

You can store processed event IDs:

```sql
CREATE TABLE processed_events (
    provider_event_id VARCHAR(120) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
```

Within a single transaction:

1. Insert `provider_event_id` into `processed_events`.
2. If the insert succeeds, execute the conditional state transition and related updates.
3. If the event ID already exists, treat it as previously received and return an idempotent result.
4. Commit the event marker together with the business changes.

If the transition fails due to an invalid source status, decide whether to retain the event record to avoid reprocessing or roll back the whole transaction to handle later. That choice depends on event type, event ordering, and reconciliation capabilities. Never mark an event complete and skip business updates without an explicit handling status.

An idempotency key or event ID distinguishes a new request from a redelivery of the same intent. It does not replace the `status` predicate; the two mechanisms protect different concerns.

## 10. Emitting Events After a State Transition

When an order moves to `SHIPPED`, the system may need to notify the customer, publish a message to a shipping service, or update analytics. Never assume a database transaction can roll back an already sent HTTP call or broker message.

An error-prone sequence:

```text
UPDATE order status = SHIPPED
Publish OrderShipped message
COMMIT
```

If publishing succeeds but commit fails, external systems received an event for a non-existent change. If commit succeeds but publishing fails, the order is `SHIPPED` while consumers remain unaware.

Use a **transactional outbox**: write the outbox row in the same transaction as the state transition:

```sql
BEGIN;

UPDATE orders
SET status = 'SHIPPED',
    shipped_at = CURRENT_TIMESTAMP
WHERE id = :orderId
  AND status = 'PROCESSING';

-- Write outbox only when UPDATE succeeds.
INSERT INTO outbox_events (
    event_id, aggregate_id, event_type, payload, created_at
)
VALUES (
    :eventId, :orderId, 'OrderShipped', :payload, CURRENT_TIMESTAMP
);

COMMIT;
```

A separate worker reads the outbox and publishes messages after commit. If the worker republishes after crashing between sending and marking sent, consumers need idempotency or deduplication by `event_id`.

This guarantees the state change and the intent to emit an event are persisted together. It does not create a single atomic distributed transaction across database and broker; delivery is typically at-least-once and requires duplicate handling.

## 11. State Transitions and Multi-Table Updates

An action such as confirming an order can update multiple objects:

- `orders.status` transitions to `PAID`.
- `payments.status` transitions to `CAPTURED`.
- `inventory.available` decreases.
- `order_status_history` appends an event.
- `outbox_events` appends a message.

If all data lives in the same database and must succeed together, execute all updates in one transaction. Each critical update still needs proper predicates, and affected row counts must be checked.

Example structure:

```text
BEGIN
  1. Claim payment/event by ID and expected status
  2. Transition order from PENDING_PAYMENT to PAID
  3. Update related business rows
  4. Write status history
  5. Write outbox event
  If any mandatory step fails: ROLLBACK
COMMIT
```

If an external service participates, a database transaction cannot lock or roll back external data. In that case, use sagas, outbox/inbox, idempotency, and business compensation mechanisms.

### Pay Attention to Lock Ordering

Two transition flows may lock multiple tables. If one flow locks `orders` then `inventory`, while another locks `inventory` then `orders`, deadlocks can occur. Establish a consistent table and row access order across contending workflows; keep transactions short and handle deadlocks by retrying the entire transaction where appropriate.

## 12. How Should the API Respond When a Transition Fails?

When a conditional update affects `0` rows, the API must return a meaningful response. Common choices:

| Situation | Potentially Suitable Response |
|---|---|
| Order does not exist | `404 Not Found` |
| Caller lacks permission on the order | `403 Forbidden` or `404` per resource-disclosure policy |
| Current status does not allow the action | `409 Conflict` |
| Invalid request data | `400 Bad Request` or `422 Unprocessable Content` |
| Stale Version/ETag | `409 Conflict` or `412 Precondition Failed` for HTTP conditional requests |
| Transient database error | Appropriate transient error response, potentially retryable per API contract |

Never return `200 OK` for a state transition that did not actually occur. Also never let the client decide that an arbitrary target status is valid. The server must enforce authorization and state-machine transitions.

The error message may state the current status if the caller is authorized to view the order. Otherwise, avoid leaking information about another user's order.

## 13. Testing Atomic State Transitions

A single sequential test confirming `PAID → PROCESSING` succeeds is not enough. Test races between incompatible actions.

### Two Workers Claiming the Same Order

1. Prepare an order in `PAID`.
2. Use two independent connections to execute `UPDATE ... WHERE status = 'PAID'` concurrently.
3. Synchronize both workers so they start nearly simultaneously.
4. Verify the total updated row count equals `1`.
5. Verify only one `PAID → PROCESSING` history entry and only one processing job are created.

### Concurrent Cancellation and Payment

Run one transaction transitioning `PENDING_PAYMENT → CANCELLED` and another transitioning `PENDING_PAYMENT → PAID`. Only one transition from the same source status may be accepted. Also verify reconciliation workflows if the payment gateway captured funds while cancellation won in the database.

### Duplicate Payment Events

Deliver the same provider event ID multiple times. Verify only one business execution occurs, no duplicate history/outbox events are created for the same intent, and responses stay consistent.

### Mid-Step Rollback

Force the history or outbox insert to fail after the status update has executed. Verify the transaction rolls back so status returns to its original value and leaves no partial history/outbox records.

### Invalid Transitions

Attempt `CREATED → SHIPPED`, `CANCELLED → PAID`, or another transition outside the rule table. Verify no changes occur and the API returns an appropriate business error.

To make concurrency tests reproducible, use barriers/latches instead of relying solely on `sleep`. Verify final state, row counts, history, outbox, and emitted side effects.

## 14. Common Design Mistakes

- **Reading status then updating unconditionally:** creates a check-then-write race. Put the source status in `WHERE`.
- **Treating `0` updated rows as success:** a worker may proceed without actually claiming the order. Always inspect row counts.
- **Letting clients send arbitrary target statuses:** bypasses the state machine. Expose specific business actions and validate transitions on the server.
- **Relying solely on `CHECK` to enforce workflow transitions:** `CHECK` validates allowed status values, not valid transition edges from one status to another.
- **Writing status and history in separate transactions:** can produce a status change without history or history not matching status.
- **Publishing messages before commit:** consumers may receive events for changes that roll back. Use an outbox when durable coordination is required.
- **Ignoring duplicate events:** webhook or message redeliveries can repeat actions. Use event IDs/idempotency alongside conditional transitions.
- **Updating one row conditionally while ignoring multi-row invariants:** order status may look right while inventory, payment, or global limits are wrong. Use transactions, constraints, locks, or Serializable as appropriate.
- **Retrying only the final statement after a deadlock:** previously read data may be stale. Retry the entire transaction in a fresh transaction.

## 15. How to Design a State Transition

When adding an action to an order workflow, specify:

1. Which source statuses are permitted?
2. Which target status will be written?
3. Who is authorized to perform this action?
4. Which business conditions must hold at update time?
5. Which tables or resources must change in the same transaction?
6. Can the update check source status and predicates directly in `WHERE`?
7. How does the application interpret `row count = 0`?
8. Must history, idempotency records, and outbox rows be written in the same transaction?
9. Upon a deadlock or serialization failure, is retrying the entire workflow safe?
10. Which pairs of actions can execute concurrently and must be tested?

Keep the state machine clear in one place, while enforcing critical conditions directly in the database. For a single row, conditional `UPDATE` is usually a concise way to implement compare-and-set. For multiple rows or services, use transactions and broader coordination; never assume a predicate on `orders` automatically protects all related resources.

## 16. Conclusion

Order status represents business progress and permitted next actions. Transitions must follow a state machine with explicit source conditions and never allow two concurrent requests to perform the same action simply because both read the same stale status.

Placing the source status and verifiable predicates directly into the `UPDATE` statement enables the database to compare and mutate atomically. Check the affected row count to confirm whether the transition succeeded. Where needed, combine versioning, history logging, idempotency, and an outbox in the same transaction. For invariants spanning multiple rows or services, add appropriate constraints, locks, Serializable isolation, or sagas. Designed this way, order status, history, and related side effects accurately reflect a controlled workflow even under concurrent transactions.
