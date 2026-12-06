# Capturing Business Rules That Schemas Do Not Automatically Enforce

> **Chapter:** Schemas and Constraints  
> **Module:** DATA_PERSISTENCE_FUNDAMENTALS  
> **Context:** Designing Java persistence from data structures, schemas, queries, and indexes to transactions, isolation, concurrency control, connection errors, schema evolution, security, backup, and performance.

## 1. Why "Valid Schema" Does Not Guarantee "Valid Business Logic"

Suppose a sales application has an `orders` table containing `id`, `customer_id`, `status`, and `total_minor`. The database can enforce unique IDs, non-negative totals, and status membership in a finite set. Yet that alone does not prove:

- An order in **shipped** status cannot revert to **draft**.
- Only the owner or an authorized actor may cancel an order.
- An order can be submitted only when it has lines, valid prices, and sufficient inventory.
- Two buyers ordering the last item cannot both receive confirmation.
- Duplicate payment webhooks do not record money twice.
- Order cancellation deadlines follow the policy active at the relevant time.

These conditions are **business rules**. Some can be expressed with storage constraints; others depend on multiple records, permissions, time, historical state, or external services. Without **capturing them as explicit contracts**, every API, batch job, message consumer, or script may interpret them differently, producing data that is type-valid yet semantically broken.

Lesson objectives:

1. Distinguish structural constraints from business invariants and guards.
2. Build a **rule catalog** with identifiers, owners, scopes, and verification criteria.
3. Choose enforcement layers across domain, application service, repository, database, or workflow.
4. Protect rules at write time under competing transactions.
5. Connect rules to testing, auditing, operations, and migrations so meaning is not lost over time.

## 2. What Schemas Typically Enforce—and What Remains Uncovered

| Mechanism | What It Can Enforce | What It Does Not Automatically Enforce |
| --- | --- | --- |
| `NOT NULL` | Buyer ID always holds a value | Whether the caller is authorized for that buyer ID's order |
| `CHECK` | Positive quantities, status within allowed set | Valid state transitions from source to target per workflow |
| `UNIQUE` | Request keys do not collide in defined scope | External service side effects were not duplicated |
| `FOREIGN KEY` | Order lines reference an existing order | Whether the order has enough lines to submit |
| `DEFAULT` | Default value when omitted | Whether that default is semantically right in every situation |
| `INDEX` | Accelerates specific query patterns | Whether the reader is authorized or data is fresh enough |
| Transaction | Grouped changes commit/roll back together | Whether all business rules were checked inside the transaction |

Do not assume database engines are incapable of enforcing complex rules. Some technologies offer **triggers, stored procedures, row-level security, exclusion constraints, conditional updates**, or multi-record transactions. Yet capabilities, semantics, and costs vary by product and setup. Thus, the issue is not "which rules SQL can never write" but **which rules the current schema does not protect, who owns them, and how they must be enforced**.

In PostgreSQL specifically, standard `CHECK` constraints are designed for values on the row being written; do not expect them to query across other rows and tables to maintain business totals under all concurrency patterns.

## 3. Categorizing Rules to Choose Enforcement Points

### 3.1. Domain Value Constraints

Examples: `quantity > 0`, `total_minor >= 0`, non-NULL email. These are relatively stable and can be enforced at API/domain **and** via database constraints so no write path persists bad data.

~~~sql
quantity INTEGER NOT NULL CHECK (quantity > 0),
total_minor BIGINT NOT NULL CHECK (total_minor >= 0)
~~~

### 3.2. Invariants Spanning Rows or Aggregates

Examples: order total must match line sums; reserved seats must not exceed capacity; submitting an order and deducting inventory must succeed together. These typically require **transaction boundaries** and mechanisms protecting all participating rows.

### 3.3. State Transition Guards

A valid command requires the right source status and accompanying preconditions:

~~~text
DRAFT     + SubmitOrder     + hasLinesAndStock → SUBMITTED
SUBMITTED + ConfirmPayment  + verifiedPayment → PAID
PAID      + ShipOrder       + readyToShip     → SHIPPED
SHIPPED   + CancelDraft                        → REJECT
~~~

`PAID` can be a valid column value while `DRAFT → PAID` remains an illegal transition.

### 3.4. Access Control Rules

Only the order owner can edit a draft; warehouse staff can confirm shipment without confirming payment. Use **authenticated identity** and enforce checks server-side; never trust client-supplied flags like `isAdmin`.

### 3.5. Time-Based, Historical, and External-Source Rules

Examples: cancel within 15 minutes; use a coupon at most once; accept payment after provider verification; handle late-arriving events. These require trusted clocks, authoritative sources, event identifiers, and reconciliation policies.

## 4. How to Document an Actionable Rule

"Never oversell inventory" is too vague for developers to code and testers to verify. A **rule card** should include:

| Field | Content to Document |
| --- | --- |
| **Rule ID** | Stable ID, e.g., `INV-001` |
| **Name / Statement** | One precise, testable sentence |
| **Owner** | Person/team approving changes |
| **Scope** | Aggregate, table, tenant, and applicable flows |
| **Trigger** | Command or event firing the rule |
| **Preconditions / Guards** | Conditions required before writing |
| **Postconditions / Invariants** | Conditions that must hold after commit |
| **Authoritative source** | Primary database, payment provider, approved policy |
| **Enforcement point** | Domain, service, repository, constraint, workflow |
| **Atomicity boundary** | Tables/rows/effects that must be protected together |
| **Errors and conflicts** | Rejection, conflict reporting, retry, compensation, reconciliation |
| **Idempotency** | How new requests are distinguished from retries |
| **Tests** | Happy path, edge cases, races, rollbacks, network faults |
| **Version / Effective date** | Which rules apply to legacy vs. new data |

Not every rule needs a long document. However, rules governing **money, entitlements, inventory, or legal commitments** need enough detail to explain and reproduce any decision later.

### 4.1. Complete Rule Card Example

**ID:** `INV-001 — Do not confirm orders if inventory would go negative`.

**Statement:** When an order transitions `DRAFT → SUBMITTED`, total requested quantity per product must not exceed allocatable stock. After commit, `available_qty >= 0`.

**Source of truth:** authoritative inventory, not a cached product-page count.

**Guards:** caller authorized; order is draft; at least one line; all quantities positive; stock sufficient at update time.

**Enforcement:** service orchestrates, repository executes conditional stock update, database enforces `CHECK (available_qty >= 0)`; order state and stock share a transaction when in the same DB.

**Violation:** roll back; return out-of-stock or conflict error; never emit an "order placed" event as if successful.

**Concurrency:** all reserve/deduct/release paths share the same row-control and idempotency protocol.

**Testing:** two requests competing for the last item; order with two items where the second is out of stock; retry after timeout.

**Exceptions:** if backorders are allowed by policy, create a dedicated rule with an owner and bounds rather than silently removing stock checks.

## 5. Sample Rule Catalog Across the Order Lifecycle

These IDs illustrate a learning system:

| ID | Rule | Primary Protection | Test Evidence |
| --- | --- | --- | --- |
| `ORD-001` | Only order owner can submit/cancel | Authorization + owner-scoped queries | Other users cannot modify |
| `ORD-002` | Submitted order must have valid lines | Domain + locking/transaction over lines | Empty draft rejected |
| `ORD-003` | Forbid direct `DRAFT → PAID` | State machine + conditional update | Illegal transition fails |
| `INV-001` | Never deduct stock below zero | Constraint + conditional update | Two orders compete for last unit |
| `PAY-001` | Mark PAID only after provider verification | Verification + workflow | Forged webhook rejected |
| `PAY-002` | Apply each payment event at most once | Unique event ID + transaction | Duplicate webhook has one effect |
| `ORD-004` | Order total locks to valid prices and lines | Domain + transaction/snapshot | Line edits race with submission |
| `ORD-005` | Shipped order cannot cancel like a draft | State guard + compensation workflow | Cancelling SHIPPED rejected |
| `AUD-001` | Sensitive changes record actor, time, reason | Transaction + audit log | History saved on commit |

**Rule IDs bridge requirements, code, SQL, tests, and operations.** Even when renaming classes or migrating from JDBC to JPA, the ID stays stable to track business meaning.

## 6. Which Java Layer Owns Which Rule?

~~~mermaid
flowchart TD
    A["API / message / batch command"] --> B["AuthN and input validation"]
    B --> C["Application service: permissions, workflow, transaction"]
    C --> D["Domain: state guards and invariants"]
    D --> E["Repository: conditional writes, versions, locks"]
    E --> F[("Database: NOT NULL, UNIQUE, CHECK, FK")]
    F --> G["Commit per persistence contract"]
    G --> H["Return response / publish messages from outbox"]
~~~

The **API boundary** checks formats, payload limits, and authenticated permissions. The **domain** expresses valid actions like `submit()` rather than arbitrary setters. The **application service** coordinates multiple aggregates, transactions, and external sources. **Repositories and the database** enforce critical conditions at write time and prevent conflicts.

Checking a rule in multiple layers **is not necessarily wasteful duplication**: once early for clear error feedback, and once at the source of truth where data can change concurrently. Keep **one authoritative business statement** and test that layers never contradict each other.

### 6.1. Domain Objects Do Not Prove Commit

Java 17+:

~~~java
import java.time.Instant;
import java.util.UUID;

enum OrderStatus {
    DRAFT, SUBMITTED, PAID, SHIPPED, CANCELLED
}

record OrderDraft(
        UUID id,
        UUID customerId,
        OrderStatus status,
        int itemCount,
        long totalMinor,
        long version,
        Instant submittedAt) {

    OrderDraft submit(Instant at) {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can be submitted");
        }
        if (itemCount <= 0 || totalMinor < 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        if (at == null) {
            throw new IllegalArgumentException("Missing submission timestamp");
        }
        return new OrderDraft(
                id, customerId, OrderStatus.SUBMITTED,
                itemCount, totalMinor, version + 1, at);
    }
}
~~~

This checks **internal invariants** and returns a **proposed** state. It does not verify caller permissions, check inventory, or write to the database. An updated in-memory object does not mean a transaction committed.

## 7. State Machines: Valid Values Differ from Valid Transitions

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: SubmitOrder
    DRAFT --> CANCELLED: CancelDraft
    SUBMITTED --> PAID: ConfirmVerifiedPayment
    SUBMITTED --> CANCELLED: CancelUnpaid
    PAID --> SHIPPED: ShipOrder
    SHIPPED --> [*]
    CANCELLED --> [*]
~~~

The schema may allow `PAID`:

~~~sql
CHECK (status IN ('DRAFT', 'SUBMITTED', 'PAID',
                 'SHIPPED', 'CANCELLED'))
~~~

yet does not ensure `DRAFT → PAID` is valid. A complete guard for `SubmitOrder` might be:

~~~text
Source status: DRAFT
Actor: order owner or authorized delegate
Lines: exist, positive quantities, valid prices and currency
Inventory: sufficient at actual update time
Target: SUBMITTED
Effects: reserve/deduct stock and update status in same transaction
~~~

For commands relying on previously read state, the repository should check **source status and version at write time**:

~~~sql
UPDATE orders
SET status = 'SUBMITTED', version = version + 1
WHERE id = :orderId
  AND customer_id = :authenticatedCustomerId
  AND status = 'DRAFT'
  AND version = :expectedVersion;
~~~

If 0 rows are updated, the caller must not treat it as success; distinguish missing permission, altered status, and version conflicts while following non-disclosure policies. If 1 row, the statement applied; if still inside a transaction, wait until commit.

## 8. Time-of-Check / Time-of-Use: Checking Correctly Still Risks Bad Writes

Inventory has one item left. Two requests read `available = 1`, compute `available - 1 = 0`, and both confirm an order. This happens because **decisions made on stale reads are unguarded at write time**.

### 8.1. Conditional Inventory Updates

~~~sql
UPDATE inventory
SET available_qty = available_qty - :requestedQty
WHERE product_id = :productId
  AND available_qty >= :requestedQty;
~~~

`requestedQty > 0` must be validated at the boundary/domain. Affected rows must equal 1; 0 rows means missing product or insufficient stock. This enforces the condition at write time rather than reading first and blindly writing an absolute value.

### 8.2. What Do Versions and Locks Protect?

**Optimistic locking** uses `version` or source-state predicates to detect changes. **Pessimistic locking**, such as `SELECT ... FOR UPDATE`, locks inspected rows for the transaction. Neither automatically protects an aggregate if another write path modifies related records without following the same convention.

For example, if `orders.version` does not increment when `order_lines` changes, checking `orders` version alone will not stop a worker from deleting lines just as a service verifies "order has at least one line."

### 8.3. Requiring All Write Paths to Comply

A rule card must state clearly:

- Who can edit `order_lines` and in which states.
- Whether line edits must lock the parent `orders` row or bump the aggregate version.
- Whether reads and writes during submission share a transaction or require specific isolation.
- When two transactions contend, whether to report a conflict or perform bounded retries.

A rule enforced in **one API** yet bypassed by **a batch job or script** is not fully enforced.

## 9. Minimal Schema Example Protecting a Workflow

PostgreSQL illustration:

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('DRAFT', 'SUBMITTED', 'CANCELLED')
    ),
    version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0)
);

CREATE TABLE order_lines (
    order_id UUID NOT NULL REFERENCES orders(id),
    product_id UUID NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, product_id)
);

CREATE TABLE inventory (
    product_id UUID PRIMARY KEY,
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0)
);
~~~

**Additional business contract**, not inferable from DDL alone:

1. All order-line modifications must lock the parent `orders` row first and proceed only while status is `DRAFT`.
2. All reserve/deduct/release flows follow the same update and deduplication rules.
3. On submission, a single transaction checks draft status, verifies lines exist, verifies/deducts stock, and transitions `orders.status`.
4. If any step fails, the entire transaction rolls back.
5. On connection drop near commit, callers have a mechanism to verify outcomes by stable identifier.

### 9.1. Transaction Boundaries

~~~mermaid
flowchart TD
    A["Receive SubmitOrder"] --> B["Verify order owner"]
    B --> C["BEGIN transaction"]
    C --> D["Lock orders and check DRAFT"]
    D --> E["Read order_lines in same transaction"]
    E --> F{"Valid lines present?"}
    F -- No --> R["ROLLBACK"]
    F -- Yes --> G["Conditionally decrement stock per product"]
    G --> H{"Every update hit 1 row?"}
    H -- No --> R
    H -- Yes --> I["Transition order to SUBMITTED"]
    I --> J["COMMIT"]
    J --> K["Confirm if outcome is clear"]
~~~

With multiple products, updating in a consistent lock order (e.g., sorted by ID) **reduces** deadlock probability; still implement deadlock detection and safe retries.

### 9.2. Transactions Do Not Encompass External Network Calls

Never send emails or call payment gateways inside a database transaction expecting both sides to roll back together. When notifications must follow a change, a **transactional outbox** persists the message inside the same transaction and a worker dispatches it post-commit. Receivers must still tolerate duplicate deliveries.

## 10. JDBC: Conditional Writes Without Fragmented Transactions

The Java 17+ snippet below illustrates only the **stock deduction** step inside a **caller-managed transaction**:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;

final class InventoryJdbc {
    static void reserve(
            Connection tx, UUID productId, int requestedQty)
            throws SQLException {
        if (requestedQty <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        String sql = """
                UPDATE inventory
                SET available_qty = available_qty - ?
                WHERE product_id = ?
                  AND available_qty >= ?
                """;
        try (PreparedStatement statement = tx.prepareStatement(sql)) {
            statement.setInt(1, requestedQty);
            statement.setObject(2, productId);
            statement.setInt(3, requestedQty);
            if (statement.executeUpdate() != 1) {
                throw new IllegalStateException(
                        "Product missing or insufficient stock");
            }
        }
    }
}
~~~

`reserve()` does not commit on its own because it must participate in the same transaction as the order status transition. If every repository method opens its own auto-commit `DataSource.getConnection()`, changes lose atomicity.

A simple application-service sequence (pseudocode):

~~~text
connection.setAutoCommit(false)
try:
    lock parent order, verify owner and status
    read order lines under locking convention
    if order empty: reject
    for each line ordered by product ID:
        InventoryJdbc.reserve(connection, productId, qty)
    update orders WHERE status=DRAFT AND version=expected
    if rowCount != 1: reject
    connection.commit()
catch error:
    attempt rollback; classify commit outcome if uncertain
    respond or reconcile per contract
finally:
    close connection
~~~

This is **pseudocode**, not compilable Java. Correctness also relies on all line-editing paths respecting parent locks, residing in the same database, isolation level, and defined transaction rules.

**Important:** `commit()` throwing a network error does not prove the transaction never committed; rolling back after an exception does not undo a commit that already finished on the server. For creations or payments, use idempotency keys and outcome lookup.

## 11. Multi-Table Invariants: Order Totals and Price Snapshots

The rule "order total must match its lines" can be written:

~~~text
order.total_minor =
    SUM(line.quantity × line.unit_price_minor)
    under the finalized tax/discount policy
~~~

This invariant spans **multiple rows** and depends on pricing policies and lock-in timing. Implementation options:

| Approach | Benefit | Risk or Prerequisite |
| --- | --- | --- |
| Do not persist total; compute from lines on read | Eliminates derived-data drift | Read/aggregation overhead |
| Persist snapshot total and update in transaction | Fast reads, easy reconciliation | Every line edit must obey the same protocol |
| DB triggers / procedures | Reduces risk of bypassed write paths | Vendor-specific, needs testing and documentation |
| Asynchronous aggregation for reporting | Offloads OLTP database | Derived results lag |

If a product's price changes today, **never recompute** historical order totals using today's price. Rules must specify price source, tax/discount policy version, rounding point, and audit fields needed for reconciliation.

Never add a `CHECK` assuming it will scan all child rows. Choose a mechanism genuinely supported by the DB and verify it under contention.

## 12. Time-Based Rules and Late Events

"Auto-cancel unpaid orders after 15 minutes" requires deeper specification:

- Measured from draft creation, order submission, or payment initiation?
- Which clock is authoritative: client, app server, database, or provider timestamp?
- If payment succeeded at the provider before the deadline yet the webhook arrives late, what happens?
- If the job runs late or executes twice, could inventory be restored twice?
- Does a policy change apply to existing orders or only orders created after an effective timestamp?

Example rule capture:

~~~text
Rule ID: ORD-EXP-001
Trigger: Job scanning orders awaiting payment
Precondition: status = SUBMITTED, no valid payment recorded
Time anchor: system-recorded submitted_at
Deadline: 15 minutes per policy_version attached to order
Postcondition: order validly cancelled, stock hold released at most once
Concurrency: update guarded by status/version inside transaction
Late event: route to reconciliation/refund
Retry: idempotent by order ID and action type
~~~

### 12.1. Jobs Must Not Update Status with an Unguarded UPDATE

Sketch example:

~~~sql
UPDATE orders
SET status = 'CANCELLED',
    version = version + 1
WHERE id = :orderId
  AND status = 'SUBMITTED'
  AND version = :expectedVersion;
~~~

This only guards **status and version**; it does not verify external payment status or business-owner conditions. Cancellation may also need to restore inventory and write history in the same transaction; if atomic updates across services are impossible, use a reconciliation workflow.

### 12.2. Clocks and Time Zones Are Part of the Rule

Store business-meaningful instants consistently, typically UTC/instant where appropriate. Distinguish "15 minutes after submission" from "end of the store's local business day." For deadline rules, never trust client-supplied timestamps as sole evidence.

## 13. Rules Involving External Services

When a payment gateway sends `payment_succeeded`, the application database can enforce event ID uniqueness, yet **cannot verify on its own** that the sender is genuine or that the amount matches the order.

Rule `PAY-001` should require:

1. Verify webhook signature per provider contract or query status via a trusted channel.
2. Reconcile `paymentId`, `orderId`, amount, currency, and expected status.
3. Reject or quarantine invalid events.
4. Apply valid events at most once by stable identifier.
5. Transition `SUBMITTED → PAID` only if the state guard still holds.
6. If the order is already cancelled or the event arrived late, trigger an approved reconciliation/compensation workflow.

### 13.1. Idempotency Does Not Happen Automatically Just Because of a Transaction

An auxiliary table might store:

~~~sql
CREATE TABLE processed_payment_events (
    provider_event_id TEXT PRIMARY KEY,
    order_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL
);
~~~

For **at-most-once side effects**, recording `provider_event_id` and updating order state must share the **same transaction**, or use an equivalent atomic protocol. Inserting an event ID first and calling an external system outside the transaction can leave partial effects.

Event keys must also come from an authenticated source. Random `event_id` values sent by untrusted clients are not proof of payment.

### 13.2. Transactional Outbox and Compensation Workflows

A transaction can record:

~~~text
BEGIN
  verify order state and authenticated payment event
  record processed event and update order
  write outbox message for downstream system
COMMIT
~~~

A worker publishes outbox messages post-commit. Consumers must handle redeliveries safely since messages can arrive more than once. Ordinary database transactions **do not** make calls to payment gateways or shipping providers atomic with local commits.

Across multiple services, sagas/workflows use compensating actions. Compensation is a **new business operation**, not a magical cross-system SQL rollback.

## 14. Authorization Must Be Documented as a Testable Rule

Hiding a "Cancel Order" button in the UI **does not mean** a user cannot call the API directly.

Rule `ORD-001` must specify:

- How callers are authenticated.
- Whether only the order owner, tenant admin, or authorized staff has permission.
- Whether permissions change across order states.
- Which fields are editable versus read-only.
- Whether export endpoints, background jobs, support tools, and scripts enforce the same controls.

One repository-level safeguard:

~~~sql
UPDATE orders
SET status = 'CANCELLED',
    version = version + 1
WHERE id = :orderId
  AND customer_id = :authenticatedCustomerId
  AND status = 'DRAFT'
  AND version = :expectedVersion;
~~~

`:authenticatedCustomerId` must come from trusted identity context, never from user-editable input fields. The database can also enforce least-privilege accounts and row-level security where supported and verified for scope.

### 14.1. Avoid Arbitrary Field-Updating APIs

An API `PATCH /orders/{id}` accepting raw JSON with `status`, `ownerId`, `totalMinor`, and `paidAt` invites **mass assignment**. Prefer explicit task-based commands like `UpdateDraftOrder`, `CancelOrder`, or `ConfirmPayment`, each with well-defined fields and guards.

When unauthorized, design responses so other users' order IDs are not leaked. An `UPDATE` returning 0 rows has multiple possible causes; never blindly assume the order does not exist.

## 15. Auditing: Proving Why a Change Was Permitted

A column `status = PAID` shows only **current state**. To know **who, when, and under which rule** payment was recorded, the system may need transition history:

~~~sql
CREATE TABLE order_transition_history (
    event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    rule_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    from_status TEXT NOT NULL,
    to_status TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    request_id TEXT,
    reason TEXT,
    occurred_at TIMESTAMPTZ NOT NULL
);
~~~

For critical transitions, write history **in the same transaction** as the status update so state never changes without an audit entry. Depending on business needs, store document IDs, pricing policies, exchange rates, or approval decisions.

### 15.1. Distinguishing Audit Trails, Events, and Event Sourcing

- **Audit trail:** supports compliance, root-cause analysis, and actor traceability.
- **Domain event:** describes a business occurrence for other systems to consume.
- **Event sourcing:** treats events as the primary source of truth and rebuilds state from the event stream.

Adding a history table **does not turn a system into an event-sourced system**. True event sourcing also manages ordering, event versioning, replay, idempotency, and event-schema evolution.

### 15.2. Auditing Must Protect Sensitive Data

Never log raw passwords, tokens, card numbers, or entire request payloads solely for debugging. Record minimal useful metadata such as `rule_id`, `request_id`, and actor, alongside access controls, encryption, and retention policies.

## 16. Tracing a Rule from Requirement to Code, SQL, and Tests

A rule documented only in a wiki is easily forgotten as code evolves. Maintain traceability:

~~~text
Business requirement
    ↓
Rule ID / owner / version
    ↓
Domain method and application service
    ↓
Repository / SQL / transaction / constraint
    ↓
Unit tests + integration tests + concurrency tests
    ↓
Metrics + audit + incident runbook
~~~

| Rule ID | Logic Check Point | Data Protection Point | Test |
| --- | --- | --- | --- |
| `ORD-002` | `Order.submit()` | Lock order and check lines in transaction | Empty draft cannot submit |
| `INV-001` | `SubmitOrderService` | Conditional stock update | Two orders compete for one item |
| `PAY-002` | `PaymentEventHandler` | Unique event ID in same transaction | Duplicate webhook applies once |
| `ORD-003` | State machine | `UPDATE ... WHERE status=? AND version=?` | Illegal transition rejected |
| `ORD-001` | Authorization policy | Owner-scoped query + DB privileges | Another customer cannot edit |

Function names in the table are illustrative. What matters is keeping **Rule IDs stable** across refactors with tests protecting their meaning.

## 17. Testing Rules: Happy Paths Are Never Enough

Unit tests on `OrderDraft.submit()` prove internal guards work, yet **do not prove** the database blocks two requests racing for stock or rolls back partial transactions cleanly.

### 17.1. Test Matrix

| Scenario | What to Prove |
| --- | --- |
| Zero/negative or excessive quantity | Validation and constraints reject cleanly |
| Draft order with no lines | Cannot be submitted |
| Unauthorized user sends command | No state mutation or data leak |
| Two requests with same version | No silent overwrite |
| Two orders competing for last unit | Only one request reserves/deducts successfully |
| Order with two items, second out of stock | Full rollback; no partial hold |
| Two webhooks with same event ID | Payment applied at most once |
| Timeout near commit | Never creates duplicate order/payment without checking outcome |
| Payment succeeds after cancellation | Reconciliation policy executes |
| Auto-cancel job runs twice | Stock is not restored twice |
| New reader reads legacy data | Applies matching rule version |

### 17.2. JUnit 5 Unit Test Example

Using `OrderDraft` from section 6:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderDraftTest {
    @Test
    void cannotSubmitEmptyDraft() {
        OrderDraft draft = new OrderDraft(
                UUID.randomUUID(),
                UUID.randomUUID(),
                OrderStatus.DRAFT,
                0, 0, 1, null);

        assertThrows(
                IllegalArgumentException.class,
                () -> draft.submit(
                        Instant.parse("2026-01-01T00:00:00Z")));
    }
}
~~~

This tests only the domain guard; it **does not replace integration tests** on a real database.

### 17.3. Proper Concurrency Testing

Seed a product with exactly one unit in stock. Launch two independent transactions nearly simultaneously, each attempting to reserve one unit for a different order. Once both finish, verify:

1. Exactly one order is confirmed per policy.
2. Stock is non-negative.
3. No confirmed order lacks its matching deduction/reservation.
4. The failed transaction left no partial writes.

Run the test repeatedly, synchronizing start barriers and inspecting **post-commit database state** rather than relying on logs from a sequential run.

## 18. Evolving Rules While Historical Data Exists

Suppose cancellation deadlines extend from 15 to 30 minutes. Changing a constant in Java leaves unanswered:

- Should orders created before the policy change receive 30 minutes?
- What should cancellation jobs already scheduled for 15 minutes do?
- When auditing a previously cancelled order, how do we know the rule at that time was 15 minutes?
- Will two application versions running side by side make the same decision?

A controlled approach:

1. Update the rule card, confirm owner and effective timestamp.
2. Specify rules for pre-change vs. post-change data.
3. Persist `expires_at` or `policy_version` when creation-time policies must be preserved.
4. Update domain, jobs, read/write paths, auditing, and tests together.
5. Plan migrations/backfills only from trustworthy data sources.
6. Deploy compatibly across rolling upgrades.
7. Monitor rule violations post-release.

### 18.1. Adding New Constraints Requires Cleaning Legacy Data First

If you decide coupon codes must be unique per customer while existing rows contain duplicates, adding `UNIQUE(customer_id, coupon_code)` fails. Find collisions, decide business resolution, test migrations, and verify on representative datasets.

In large systems, account for table locks, index builds, and older writer compatibility. **Changing a schema is changing a contract**, not just SQL syntax.

## 19. Auditing Data and Post-Incident Recovery

Backups preserve bytes yet lack meaning if interpretation metadata is lost: prices at transaction time, exchange rates, tax rules, statuses, and rule versions.

During restore drills, beyond row counts and schemas, run invariant checks:

~~~text
No negative inventory.available_qty
No SUBMITTED orders missing lines under applicable policy
No duplicate provider_event_id in processed events
No orphan referential links
Reconciled totals match snapshots and rounding policies
~~~

Some checks must respect **legacy policy versions**, rather than blindly applying today's rules and overwriting flagged historical records.

Replication does not replace backups: logic bugs or accidental deletes propagate to replicas too. Restore drills must also verify RPO/RTO and confirm the Java app reads recovered data properly.

## 20. Monitoring and Responding When Violations Appear

| Metric or Event | Value |
| --- | --- |
| Rejections by `rule_id` | Spots input error spikes or shifting behavior |
| Optimistic-lock conflicts | Measures contention and workflow friction |
| Deadlock / serialization retries | Flags lock-holding transactions or ordering issues |
| Duplicate events skipped | Tracks replays and idempotency |
| Unknown commit outcomes | Tracks connection errors and reconciliation needs |
| Invariant violations found in audits | Detects write paths bypassing the contract |
| Compensation workflow duration | Monitors unfinished obligations |

When bad data appears, **block new violations**, isolate and inspect the source of truth, repair under an audited plan, and add regression tests. Never blindly overwrite financial or historical data without confirming semantics.

Logs should carry traceability fields like `rule_id`, `request_id`, error codes, and safe state metadata; keep raw personal data and secrets out of logs.

## 21. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| "Having CHECK is enough" | Misses state transitions, permissions, multi-row rules | Write rule cards and enforce per scope |
| Rules live only in comments | Services diverge in interpretation | Rule IDs, owners, authoritative sources, versions, tests |
| Check in RAM then write unlocked | Races, oversells, lost updates | Conditional updates, transactions, versions/locks |
| Validate only in controllers | Scripts and jobs bypass checks | Enforce in domain/repository/DB as appropriate |
| Put all logic in undocumented triggers | Vendor lock-in, hard to debug | Document contract and test DB logic |
| Use cache for final stock decisions | Stale cache causes oversells | Check authoritative source at write time |
| Webhook arrives → immediately mark PAID | Forged, duplicate, or late events corrupt state | Verify source, state guard, idempotency |
| Retry after timeout with new ID | Duplicate side effects | Idempotency keys and outcome lookup |
| Change policies without versioning | Cannot explain historical decisions | Policy versions / effective times and migrations |
| Test only happy paths | Misses races and partial rollbacks | Integration, concurrency, and failure tests |

## 22. Applied Exercises

### Exercise 1: Classify Rules

Classify five requirements: non-negative product price; forbid `DELIVERED → DRAFT`; payment code processed once; only account owner reads history; order total equals sum of lines plus tax. For each, specify what `CHECK`, `UNIQUE`, and FK can protect vs. what needs service/domain/transactions.

**Hint:** Non-negative price suits `CHECK`; state transitions need guards and conditional updates; duplicate payments need unique IDs in the same transaction; access requires authorization; order totals need calculation rules and multi-row concurrency protection.

### Exercise 2: Write a Rule Card

Draft `ORD-002` — "submit orders only when they have at least one line." Document owner, trigger, source of truth, preconditions, postconditions, transaction boundary, conflicts, and tests. Why is reading `COUNT(*) > 0` before updating the order insufficient if another job can delete lines concurrently?

### Exercise 3: Inventory Contention

Stock is 1. Two requests order one unit simultaneously. Propose the conditional SQL update, row-count check, and commit criteria. If an order has two products and the second is out of stock, how do you avoid holding the first?

**Hint:** Keep all stock deductions and order updates in one transaction; any failed step must roll back.

### Exercise 4: Late Payment

A job just cancelled an expired order, yet a late webhook confirms payment was collected. Describe the Rule ID covering deadlines, source verification, idempotency, reconciliation, and refunds; never force `CANCELLED → PAID`.

### Exercise 5: Changing Cancellation Deadlines

The rule increases from 15 to 30 minutes. Should it apply to old or new orders? How should `expires_at`, `policy_version`, jobs, tests, and migrations change so historical decisions remain explainable?

## 23. Checklist for Handing Off Business Rules Beyond the Schema

- [ ] Has Rule ID, precise statement, owner, scope, and version/effective time.
- [ ] Clearly classifies single-row, multi-row, state, permission, time, and external-source invariants.
- [ ] Identifies authoritative source; never uses client input or stale caches for final decisions.
- [ ] Documents guards, post-commit invariants, rejection behavior, and error handling.
- [ ] Specifies what DB constraints enforce vs. what domain/service/workflows handle.
- [ ] Uses appropriate transaction boundaries, isolation/locks/versions/conditional updates.
- [ ] All related write paths obey the same invariant-protection protocol.
- [ ] Covers idempotency, retries, and unknown commit outcomes.
- [ ] Handles late events, timeouts, and compensation when external services participate.
- [ ] Audits/metrics link to rule IDs without exposing sensitive data.
- [ ] Tests cover domain, integration, concurrency, rollback, network faults, and recovery.
- [ ] Migrations and policy versions preserve accurate meaning for historical data.

## 24. Summary

**Schemas are an essential defense layer, not a complete specification of all business decisions.** Data types, keys, and constraints protect conditions the database engine can check directly; state transitions, permissions, history, timing, multi-record invariants, and external sources must be **captured as rules with owners, conditions, and test evidence**.

In Java applications, the domain expresses permitted behaviors; services coordinate permissions and workflows; repositories and the database enforce write-time conditions. Transactions, optimistic/pessimistic locking, idempotency, auditing, and restores keep rules intact through contention and failures. Critical rules should trace end-to-end: **Rule ID → enforcement → tests → monitoring → change versions**. Thus, the system not only stores data durably, it **preserves accurate business meaning** across the entire data lifecycle.
