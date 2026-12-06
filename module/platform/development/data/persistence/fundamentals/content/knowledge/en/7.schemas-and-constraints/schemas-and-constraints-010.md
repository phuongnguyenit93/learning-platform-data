# Enforcing Invariants Spanning Multiple Fields or Records

A sales system records an invoice with `total_amount = 150.000` while the sum of its lines is only `140.000`. Another service checks "one item left in stock," and two requests both place successful orders. A room-booking system accepts two overlapping reservations because both transactions saw the room free at start time.

Each operation may be **valid by data type**, and each individual SQL statement may succeed. The issue lies in **invariants**: rules that must hold across *the entire accepted data state*, sometimes spanning multiple columns, rows, or tables, and continuing to hold under concurrent load.

This lesson belongs to the **Schemas and Constraints** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module helps learners master durable persistence in Java: from data models, schemas, and queries/indexes to transactions, isolation, and concurrency; designing persistence boundaries, handling connection errors, evolving schemas, security, backup, and performance optimization. This lesson focuses on **stating invariants**, selecting matching enforcement mechanisms, and **testing under contention**, rather than merely verifying that a Java validation check works sequentially.

After this lesson, you can:

- Distinguish invariants spanning **one field**, **multiple fields on one row**, **multiple rows**, **multiple tables**, and **multiple services**.
- Apply `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, and specialized mechanisms within their proper scopes while understanding each one's limits.
- Spot *check-then-act*, lost update, and write skew bugs; choose conditional updates, locks, or `SERIALIZABLE` isolation with proper retries.
- Design transactions and Java/JDBC layers that preserve invariants across multi-record writes.
- Plan constraint rollouts for legacy data and build acceptance tests against a real database.

## 1. What Is an Invariant and When Is It Enforced?

An invariant is a data condition that must stay true under the business contract. For example:

- Prices and quantities on an order line are non-negative.
- When an invoice is `PAID`, it must carry a valid payment timestamp.
- A customer code can be used at most once **within the same tenant**.
- Orders never reference customers from another tenant.
- Available inventory cannot drop below zero.
- Two confirmed room bookings cannot overlap for the same room.
- Debit and credit totals on a posted accounting journal must balance.

Think of storage state as `S` and the invariant as condition `I(S)`. An accepted transaction must move the system from a valid state to a valid state:

```text
I(S_before) = true
      |
  transaction T
      |
I(S_after_commit) = true
```

This does **not** mean every intermediate state inside the transaction must satisfy every invariant. For example, a funds transfer may update two accounts or multiple ledger lines sequentially, finishing verification before commit. **Deferrability of checks** depends on constraint type, database engine, and transaction design.

Distinguish clearly:

| Concept | Question | Example |
| --- | --- | --- |
| **Input validation** | Does the request match expected shape and allowed values? | Submitted quantity is a positive integer |
| **Data invariant** | Can accepted state ever violate a rule? | Total ordered quantity never exceeds available stock |
| **DB constraint** | Which rules does the engine check at write time? | `CHECK(quantity > 0)`, foreign keys, unique |
| **Transaction boundary** | Which changes succeed or roll back together? | Writing reservation and deducting stock |
| **Concurrency isolation** | Can two transactions observe stale conditions and cause errors? | Both seeing one room available |
| **Cross-system consistency** | Outside the main DB, how do caches/brokers/services converge? | Creating an order then syncing a search index |

Java validation is important for friendly error responses, yet **does not replace atomic constraints at the write source**. A `SELECT` confirming valid data at 10:00:00 does not guarantee it remains valid when `INSERT` executes moments later.

## 2. Classifying Invariants by Scope

| Scope | Examples | Usually Suitable Mechanisms |
| --- | --- | --- |
| **Single column** | `quantity > 0`, `price IS NOT NULL` | Column types, `NOT NULL`, `CHECK` |
| **Multiple columns, one row** | `end_at > start_at`; `PAID` invoice requires `paid_at` | `CHECK`, generated columns, validation |
| **Multiple rows, one table** | Customer code unique per tenant; no overlapping schedules | `UNIQUE`/unique index, exclusion constraint, transaction/locking |
| **Two related tables** | Order belongs to a valid customer in same tenant | `FOREIGN KEY`, composite keys, authorization checks |
| **Aggregates across rows/tables** | Invoice total equals sum of lines; journal entries balance | Avoid duplication in model, transaction + lock/trigger, or `SERIALIZABLE` |
| **Multiple databases/services** | No shipping before payment; separate inventory and order systems | Clear owner, idempotency, workflow/outbox/reconciliation; controlled intermediate states |

**Selection rule:** prefer expressing invariants as **declarative constraints** when the database enforces them accurately. For rules beyond constraint scope, establish a write protocol that **all writers** obey, protect it with transactions, and test under concurrency. Never promise that `CHECK` can safely inspect arbitrary other tables.

## 3. Cross-Field Invariants Within a Single Row

Consider an invoice having subtotal, discount, tax, total, status, and issued/paid timestamps.

Sample contract:

1. Stored monetary amounts are non-negative; discount cannot exceed subtotal.
2. `total_amount = subtotal_amount - discount_amount + tax_amount`.
3. `DRAFT` has neither issued nor paid timestamps; `ISSUED` has issued timestamp without paid timestamp; `PAID` has paid timestamp no earlier than issued timestamp.
4. All monetary fields are non-`NULL`.

### 3.1. Illustrative DDL in PostgreSQL

```sql
CREATE TABLE invoice (
    tenant_id UUID NOT NULL,
    invoice_id UUID NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('DRAFT', 'ISSUED', 'PAID')),

    subtotal_amount NUMERIC(19, 2) NOT NULL,
    discount_amount NUMERIC(19, 2) NOT NULL DEFAULT 0,
    tax_amount NUMERIC(19, 2) NOT NULL DEFAULT 0,
    total_amount NUMERIC(19, 2) NOT NULL,

    issued_at TIMESTAMPTZ,
    paid_at TIMESTAMPTZ,

    CONSTRAINT pk_invoice PRIMARY KEY (tenant_id, invoice_id),

    CONSTRAINT ck_invoice_money CHECK (
        subtotal_amount >= 0
        AND discount_amount >= 0
        AND tax_amount >= 0
        AND discount_amount <= subtotal_amount
        AND total_amount = subtotal_amount - discount_amount + tax_amount
    ),

    CONSTRAINT ck_invoice_status_dates CHECK (
        (status = 'DRAFT'
            AND issued_at IS NULL
            AND paid_at IS NULL)
        OR
        (status = 'ISSUED'
            AND issued_at IS NOT NULL
            AND paid_at IS NULL)
        OR
        (status = 'PAID'
            AND issued_at IS NOT NULL
            AND paid_at IS NOT NULL
            AND paid_at >= issued_at)
    )
);
```

These `CHECK` constraints can inspect multiple columns **on the same row**. A request setting `status='PAID'` without `paid_at` is rejected even if the application skipped validation.

Notes:

- `NOT NULL` must be declared explicitly. In SQL, a `CHECK` expression returning **TRUE or UNKNOWN** is typically treated as passing; `NULL` can turn boolean expressions into `UNKNOWN` if unchecked.
- `NUMERIC(19,2)` represents exact decimals within the supported domain, yet the application must still specify currency, units, rounding rules, and scale checks.
- `total_amount` is intentionally stored alongside its components here to demonstrate a cross-field invariant. You could choose a **generated column** or **recompute on read** to reduce drift risk, depending on engine capabilities and query needs.
- `CHECK` does not enforce valid historical state transitions. For instance, `PAID → DRAFT` could still yield a structurally valid row while violating lifecycle rules; that requires transactions/conditional updates or additional domain policies.

### 3.2. Why Final-State Checks Are Not Enough for Workflows

Suppose business rules forbid editing an invoice once paid. Relying solely on `ck_invoice_status_dates`, an application could still update a `PAID` invoice's amounts to different numbers and save successfully as long as the arithmetic formula holds.

One way to guard the write path is a conditional update:

```sql
UPDATE invoice
SET discount_amount = :new_discount,
    total_amount = subtotal_amount - :new_discount + tax_amount
WHERE tenant_id = :tenant_id
  AND invoice_id = :invoice_id
  AND status = 'DRAFT'
  AND :new_discount >= 0
  AND :new_discount <= subtotal_amount;
```

This uses *named parameter* syntax from certain libraries; plain JDBC uses `?`. The application must inspect the affected row count and handle 0 rows (missing invoice, wrong status, or unsatisfied condition). If multiple code paths can update invoices, all must follow the rule, or enforce it in the database via triggers/privileges.

**State invariants** typically combine conditions on both the **current state** and the **next state**, unlike simple single-row shape checks.

## 4. Uniqueness Constraints Spanning Multiple Rows

Example: within a tenant, no two customers share the same `customer_code`.

```sql
CREATE TABLE customer (
    tenant_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    customer_code VARCHAR(40) NOT NULL,
    display_name TEXT NOT NULL,

    CONSTRAINT pk_customer
        PRIMARY KEY (tenant_id, customer_id),

    CONSTRAINT uq_customer_code
        UNIQUE (tenant_id, customer_code)
);
```

`UNIQUE(tenant_id, customer_code)` enforces a rule **spanning multiple rows** when two transactions concurrently create matching codes, which a pre-check `SELECT` typically cannot guarantee.

Define **scope and matching behavior**:

- Global `UNIQUE(customer_code)` is wrong if separate tenants may use identical codes.
- If `customer_code` allows `NULL`, unique behavior across multiple `NULL`s differs from "all rows unique." In PostgreSQL by default, `NULL`s are not treated as equal in unique checks; PostgreSQL 15+ supports `NULLS NOT DISTINCT`. For required codes, declare `NOT NULL` explicitly.
- Whether `"kh-001"` and `"KH-001"` match depends on normalization contracts, collations, or expression indexes. Never let Java and the DB apply conflicting rules and hope uniqueness behaves as intended.
- If code reuse after soft delete is permitted, uniqueness across *all records* vs. *active records* are distinct policies. PostgreSQL offers **partial unique indexes** for the latter, requiring careful handling of history and restores.

### Check-Then-Write: Race Condition

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant B as Transaction B
    participant DB as Database
    A->>DB: SELECT code KH-001
    DB-->>A: Not found
    B->>DB: SELECT code KH-001
    DB-->>B: Not found
    A->>DB: INSERT KH-001
    B->>DB: INSERT KH-001
    Note over DB: Unique constraint resolves conflict at source
```

Without an atomic constraint, both writes can succeed. With `UNIQUE`, the database prevents ending with two violating duplicate rows per contract; which transaction waits or fails depends on the engine and isolation level.

Never treat unique-violation error codes as transient connection errors safe for unconditional retries. Nor should you assume a duplicate key means **this exact request already succeeded**—that is the separate concern of idempotency.

## 5. Relational Constraints Spanning Multiple Tables

Suppose an order must belong to an existing customer **within the order's own tenant**.

```sql
CREATE TABLE sales_order (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_order PRIMARY KEY (tenant_id, order_id),

    CONSTRAINT fk_order_customer
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customer (tenant_id, customer_id)
        ON DELETE RESTRICT
);
```

Here:

- `PRIMARY KEY (tenant_id, order_id)` maintains order identity within a tenant.
- `FOREIGN KEY (tenant_id, customer_id)` checks **both the relationship and tenant scope**.
- If only `customer_id` were the FK alongside a separate tenant column on the order, that FK **would not verify** both tenant IDs match.
- `ON DELETE RESTRICT` enforces a policy blocking deletion of customers who still have orders; preserving history, deactivation, or soft deletes must be decided separately.
- An FK is not authorization. The API must still verify the caller has access to that tenant and customer.

FKs guarantee a record points to a valid target record; they **do not** enforce that an order total equals the sum of its lines, or that shipping status aligns with payments in another service.

## 6. Multi-Row Aggregate Invariants: Invoices and Order Lines

An important invariant:

```text
invoice.subtotal_amount
  = SUM(invoice_line.line_total)
    across all lines of that invoice
```

Assume all lines have `quantity > 0`, `unit_price >= 0`, and round each line to 2 decimal places per the example policy.

```sql
CREATE TABLE invoice_line (
    tenant_id UUID NOT NULL,
    invoice_id UUID NOT NULL,
    line_no INTEGER NOT NULL CHECK (line_no > 0),

    quantity NUMERIC(18, 3) NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(19, 2) NOT NULL CHECK (unit_price >= 0),
    line_total NUMERIC(19, 2) NOT NULL,

    CONSTRAINT pk_invoice_line
        PRIMARY KEY (tenant_id, invoice_id, line_no),

    CONSTRAINT fk_invoice_line
        FOREIGN KEY (tenant_id, invoice_id)
        REFERENCES invoice (tenant_id, invoice_id)
        ON DELETE RESTRICT,

    CONSTRAINT ck_invoice_line_total
        CHECK (line_total = ROUND(quantity * unit_price, 2))
);
```

`CHECK` ensures **each line is computed accurately**, yet **cannot automatically verify** that the sum of lines equals `invoice.subtotal_amount`. A `CHECK` on `invoice` in PostgreSQL cannot simply embed `SELECT SUM(...) FROM invoice_line` to check another table. Even calling a custom function reading another table inside `CHECK` is not a reliable cross-row integrity safeguard under edits and concurrency.

### 6.1. Strategy A — Do Not Store Redundant Totals

If `subtotal_amount` does not need to be persisted on the header, compute it from lines on read:

```sql
SELECT COALESCE(SUM(line_total), 0) AS subtotal_amount
FROM invoice_line
WHERE tenant_id = :tenant_id
  AND invoice_id = :invoice_id;
```

Advantage: fewer places to synchronize the same fact. Trade-off: totals are computed on read or maintained in a read model with a staleness contract; complex queries can add cost.

If a report reads headers and lines in **separate statements at different times**, totals and line lists may come from different snapshots. Depending on requirements, use a read transaction at an appropriate isolation level or a single consistent snapshot query.

### 6.2. Strategy B — Persist Totals and Update in the Same Transaction

If business rules or performance require storing totals on headers, every path adding/editing/deleting lines must update the header **in the same transaction**. A straightforward protocol:

1. Lock the corresponding `invoice` row (e.g., `SELECT ... FOR UPDATE`).
2. Check whether invoice status permits line edits.
3. Insert/update/delete `invoice_line` rows per rules.
4. Recompute line sums from the consistent in-transaction state.
5. Update `invoice.subtotal_amount` and `total_amount`, preserving `ck_invoice_money`.
6. Commit or roll back together.

Conceptual PostgreSQL example when modifying lines of *one* invoice:

```sql
BEGIN;

SELECT status
FROM invoice
WHERE tenant_id = :tenant_id
  AND invoice_id = :invoice_id
FOR UPDATE;

-- From result: proceed only if invoice exists and is DRAFT.
-- INSERT / UPDATE / DELETE the invoice's invoice_line rows.

UPDATE invoice AS i
SET subtotal_amount = lines.subtotal,
    total_amount = lines.subtotal - i.discount_amount + i.tax_amount
FROM (
    SELECT COALESCE(SUM(line_total), 0) AS subtotal
    FROM invoice_line
    WHERE tenant_id = :tenant_id
      AND invoice_id = :invoice_id
) AS lines
WHERE i.tenant_id = :tenant_id
  AND i.invoice_id = :invoice_id
  AND i.status = 'DRAFT';

COMMIT;
```

This is an **illustrative workflow**, not a ready-to-run script: `:...` placeholders need parameter binding, line mutation statements are omitted, lock/status outcomes and affected row counts must be checked, and *every* writer must obey the locking protocol. In PostgreSQL `READ COMMITTED`, statements running after acquiring the lock see the updated snapshot per isolation rules; under other isolation levels, verify behavior and handle serialization errors.

**Major risk:** an import job writing straight to `invoice_line` while skipping header locking/updating breaks the invariant. If the requirement is "impossible to break even across multiple write paths," consider **triggers/constraint triggers**, restricting writes to stored procedures, or another DB-enforced model. Those mechanisms still require proper concurrency design and testing—they are not automatic magic.

### 6.3. Strategy C — Approval / Issuance Gate

Another option allows `DRAFT` invoices to be temporarily out of sync during intermediate steps while enforcing **accurate totals and rules before transitioning to `ISSUED`**. Upon issuance:

- Lock the invoice and ensure no concurrent line writes bypass the protocol.
- Verify lines exist, compute subtotal/discount/tax, and confirm invariants.
- Transition status and record version inside the same transaction.
- Forbid line edits on issued invoices, or require audited adjustment/credit workflows.

The contract must state clearly whether the invariant holds in **every state** or only once **published/finalized**. "Total is always right" and "total is right at issuance" are two different requirements.

## 7. Inventory Invariants and Competing Transactions

Suppose inventory stores `available` and requires:

```text
available >= 0
Each successful reservation must deduct its exact quantity from available.
No two concurrent reservations may consume the same last unit of stock.
```

### 7.1. Unsafe Approach: Read Then Decide Outside the DB

```text
Initially: available = 1

Transaction A: SELECT available → 1
Transaction B: SELECT available → 1
A: Java checks "1 >= 1" → true
B: Java checks "1 >= 1" → true
A: writes reservation and updates stock using stale value
B: writes reservation and updates stock using stale value

=> Can oversell or lose updates, depending on SQL written.
```

Adding `CHECK(available >= 0)` prevents negative counts, yet **is insufficient if the application writes `available` from stale reads** or fails to pair stock deduction with reservation writes. For instance, two threads both setting `available = 0` pass CHECK while creating **two reservations** for one unit of stock.

### 7.2. Atomic Conditional Writes

A simple schema:

```sql
CREATE TABLE stock (
    sku TEXT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE reservation (
    reservation_id UUID PRIMARY KEY,
    sku TEXT NOT NULL REFERENCES stock (sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    request_key TEXT NOT NULL UNIQUE
);
```

Instead of separating stock checks from updates:

```sql
UPDATE stock
SET available = available - :qty
WHERE sku = :sku
  AND available >= :qty;
```

This is **one conditional write**. Under PostgreSQL's transaction/locking rules for row `UPDATE`s, competing requests cannot subtract blindly from stale values. The application must inspect the updated row count: `1` means the deduction took effect **in the current transaction**; `0` means insufficient stock or missing SKU.

Even that is **not enough alone**: `reservation` must be inserted in the *same transaction* as the stock deduction. If inserting the reservation fails after stock committed, inventory goes out of balance. Conversely, if the reservation succeeds without deducting stock, that reservation must roll back too.

### 7.3. Java/JDBC Example: Single Transaction Boundary

The following PostgreSQL/JDBC code demonstrates conditional update and reservation insertion on the same connection/transaction. **It intentionally does not return prior success for repeated `request_key`s**: retry handling needs an idempotency lookup/ledger with its own contract. This example focuses on the inventory invariant.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

final class ReservationService {
    private final DataSource dataSource;

    ReservationService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    boolean reserve(String sku, int quantity, String requestKey)
            throws SQLException {
        if (sku == null || sku.isBlank() || requestKey == null
                || requestKey.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation input");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            boolean commitStarted = false;
            try {
                int updated;
                try (PreparedStatement update = connection.prepareStatement("""
                        UPDATE stock
                        SET available = available - ?
                        WHERE sku = ? AND available >= ?
                        """)) {
                    update.setInt(1, quantity);
                    update.setString(2, sku);
                    update.setInt(3, quantity);
                    updated = update.executeUpdate();
                }

                if (updated == 0) {
                    connection.rollback();
                    return false;
                }

                try (PreparedStatement insert = connection.prepareStatement("""
                        INSERT INTO reservation
                            (reservation_id, sku, quantity, request_key)
                        VALUES (?, ?, ?, ?)
                        """)) {
                    insert.setObject(1, UUID.randomUUID());
                    insert.setString(2, sku);
                    insert.setInt(3, quantity);
                    insert.setString(4, requestKey);
                    insert.executeUpdate();
                }

                commitStarted = true;
                connection.commit();
                return true;
            } catch (SQLException failure) {
                if (commitStarted) {
                    // Connection loss during COMMIT can leave outcome uncertain.
                    throw new CommitOutcomeUnknownException(failure);
                }
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    static final class CommitOutcomeUnknownException
            extends RuntimeException {
        CommitOutcomeUnknownException(SQLException cause) {
            super("Reconcile request_key before retrying", cause);
        }
    }
}
```

**Limitations to understand before applying:**

- `request_key` is unique to prevent duplicate *reservation records*, yet this method **does not implement complete idempotency**. Retrying an already succeeded operation can hit unique conflict or return `false` if remaining stock dropped. Production needs a lookup by `request_key` and payload comparison before returning prior results or re-attempting.
- If an error happens during `commit()`, the outcome may be uncertain; **never retry blindly** or you could deduct stock twice. Reconcile via a stable request key against the authoritative write store.
- If pool `close()` fails after a confirmed commit, error handling must distinguish cleanup failures from commit outcomes. This example is not a complete transaction framework.
- For `SERIALIZATION_FAILURE`/deadlock errors, retries must wrap the **entire transaction** with retry limits, backoff, and idempotency—not an isolated SQL statement.
- `CHECK(available >= 0)` serves as backup defense across other write paths; all inventory updates must obey the same business rules.

Preserving invariants is more than "did the transaction commit"; verify **coupled actions all succeed or roll back together** and no code path bypasses the protocol.

## 8. Write Skew: When Every Row Looks Valid Yet the Set Is Wrong

Consider an on-call schedule for a team with two doctors, A and B. The invariant is **at least one doctor is always on call**.

Initially both A and B are on call:

```text
doctor_id   on_call
A           true
B           true
```

Two concurrent transactions:

1. T1 reads that two doctors are on call, decides A can go off-call, and updates row A.
2. T2 also reads that two doctors are on call, decides B can go off-call, and updates row B.
3. Each transaction updates a **different row**; each individual row remains valid.
4. If the isolation level allows *write skew*, both can commit, leaving zero doctors on call.

```mermaid
sequenceDiagram
    participant T1 as Transaction 1
    participant T2 as Transaction 2
    participant DB as Database
    T1->>DB: COUNT(on_call=true) = 2
    T2->>DB: COUNT(on_call=true) = 2
    T1->>DB: UPDATE doctor A SET on_call=false
    T2->>DB: UPDATE doctor B SET on_call=false
    T1->>DB: COMMIT
    T2->>DB: COMMIT
    Note over DB: Total on-call = 0, cross-row invariant broken
```

This diagram shows a **scenario possible under permissive isolation configurations**, not a claim that every database lets both commit. PostgreSQL `REPEATABLE READ` (snapshot isolation) can permit write skew; `SERIALIZABLE` detects non-serializable histories and aborts one transaction, requiring the application to catch and retry.

### Two Protection Approaches

**Approach A — Lock a row representing the protected set**

Suppose there is a `duty_team(team_id, ...)` table. Any transaction modifying a doctor's on-call status in that team must:

1. Run `SELECT ... FROM duty_team WHERE team_id = ? FOR UPDATE` to lock the shared team row.
2. After acquiring the lock, **re-read** the on-call count inside the transaction under an appropriate isolation level (e.g., PostgreSQL `READ COMMITTED`).
3. Apply the change only if at least one doctor remains on call afterward.
4. Commit or roll back; every write path must obey this locking convention.

If any writer skips the shared lock, the guarantee breaks. Under other isolation levels, analyze snapshot/serialization semantics rather than assuming locking a parent automatically refreshes query snapshots.

**Approach B — Use `SERIALIZABLE` and retry the entire transaction**

With an engine enforcing true serializable isolation, the DB detects dangerous dependency cycles and aborts one transaction. The application must catch serialization failures, perform bounded **retries of the full use case**, and prevent duplicating external side effects. Simply annotating `@Transactional(isolation = SERIALIZABLE)` does not eliminate errors: test on the real engine and implement retries.

Which option fits best depends on record counts, contention frequency, lock overhead, write paths, and latency goals.

## 9. Non-Overlapping Time Interval Constraints

The rule "no two confirmed bookings overlap for the same room" is also an invariant **across multiple rows**.

Simple but broken approach:

```text
SELECT whether the room has any overlapping booking
→ if none found, INSERT new booking
```

Two transactions can both observe the room free before either inserts. `CHECK(start_at < end_at)` only validates **one individual booking**, not overlapping intervals across rows.

### PostgreSQL Example with Exclusion Constraints

PostgreSQL expresses this at the database level using range types and GiST:

```sql
-- Requires appropriate privileges/config to install the extension.
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE room_booking (
    booking_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    room_id BIGINT NOT NULL,
    start_at TIMESTAMPTZ NOT NULL,
    end_at TIMESTAMPTZ NOT NULL,
    state TEXT NOT NULL
        CHECK (state IN ('DRAFT', 'CONFIRMED', 'CANCELLED')),

    CONSTRAINT ck_booking_interval
        CHECK (start_at < end_at),

    CONSTRAINT ex_no_overlap_confirmed_room
        EXCLUDE USING gist (
            room_id WITH =,
            tstzrange(start_at, end_at, '[)') WITH &&
        )
        WHERE (state = 'CONFIRMED')
);
```

Explanation:

- `[)` means **inclusive start, exclusive end**. A booking ending at 10:00 and the next starting at 10:00 may sit back-to-back.
- `&&` checks whether two intervals overlap.
- `EXCLUDE` prevents two `CONFIRMED` rows with the same `room_id` from having overlapping ranges, under PostgreSQL's constraint semantics.
- `DRAFT` and `CANCELLED` rows are excluded from this example constraint's predicate; transitioning from `DRAFT` to `CONFIRMED` must also pass the check.
- In multi-tenant systems, include the appropriate scope (such as `tenant_id`), never assuming `room_id` is globally unique.
- Time zone offsets, DST, check-in/check-out buffers, and maintenance windows must be defined outside SQL syntax.

Exclusion constraints are a **PostgreSQL-specific feature**, not universal SQL syntax. If your engine lacks an equivalent, consider resource locking, unique time-slot reservations, or serializable transactions with concurrent booking tests.

## 10. Multi-Table Invariants and Transactions: Choosing Where to Enforce

Not every rule can be written as a `CHECK` or `FOREIGN KEY`:

- Total debits equal total credits in a posted accounting journal.
- Active member count in a group does not exceed plan limits.
- An order transitions to `FULFILLED` only when all lines are valid and stock is reserved.
- A schedule always has at least one person on duty across distributed rows.

Common design approaches:

| Approach | Idea | Risks / Prerequisites |
| --- | --- | --- |
| **Restructure model into a single-row invariant** | E.g., group counter on one row updated conditionally | Counter must stay in sync with member rows in the same transaction; hotspot risk |
| **Transaction + locking protocol** | All writers lock the same aggregate root, verify, and write | Every write path must comply, including batches/imports and migrations |
| **Trigger / procedure / constraint trigger** | Put enforcement in DB on DML | Easy to get wrong without understanding trigger order, concurrency, bulk writes, deadlocks; needs real tests |
| **`SERIALIZABLE` with retries** | DB detects violating schedules | Can abort/retry; must read and verify all predicates needing protection |
| **State machine / finalization** | Allow intermediate drafts; publish only when invariants hold | Must lock/prevent post-finalization edits or require audited adjustment workflows |

### 10.1. Example: Balanced Accounting Journal

A journal entry has multiple `journal_line` rows with `debit` and `credit`. The invariant states:

```text
For every POSTED journal:
    SUM(debit_amount) = SUM(credit_amount)
    and line count, currency, and accounts are valid.
```

Each line can satisfy `CHECK(debit_amount >= 0 AND credit_amount >= 0)`. However, total debits equaling total credits is **not a single-row condition**.

One approach:

1. While the journal is `DRAFT`, allow line edits in explicit transactions.
2. On `POST`, lock the `journal` row and validate all lines and sums.
3. Transition status to `POSTED` in the same transaction.
4. Block mutations to `POSTED` journal lines, including direct batch/import writes.
5. If an error is found post-posting, issue an audited adjustment/reversal entry rather than silently rewriting history.

Related rules **must be enforced across all write paths**. If a trigger only checks at `POST` time while allowing subsequent inserts into an already posted journal, the invariant can still break. DB permissions, procedures, and triggers can add defense where requirements are strict.

### 10.2. Constraint Triggers and `DEFERRABLE`

In PostgreSQL, certain constraints like `FOREIGN KEY`, `UNIQUE`, and `EXCLUDE` support deferrability depending on type and declaration; ordinary `CHECK` constraints are **not deferrable**. PostgreSQL also supports **constraint triggers**, which can be declared `DEFERRABLE` to run at transaction end under designed conditions.

However, **waiting until transaction end does not automatically eliminate races**: two parallel transactions can inspect a set of rows before seeing each other's changes. If a trigger computes `SUM(...)` without protecting the controlled predicate/row set, write skew can still occur.

For transactions with temporarily invalid intermediate stages, clarify explicitly:

- Which intermediate states are allowed inside the transaction?
- Who is authorized to transition to the published state?
- Which checks run per statement vs. deferred?
- Which concurrent transactions can modify related data?
- On rollback or failover, where is the invariant protected?

## 11. Transaction Isolation Is Not a Single Universal Policy

Familiar isolation names like `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` do not imply identical behavior across engines regarding predicates, locks, and snapshots.

| Situation | Risk | Handling Options to Consider |
| --- | --- | --- |
| **Lost update** | Two transactions read the same old value and overwrite | Atomic updates, optimistic versions, locks |
| **Write skew** | Two transactions edit different rows, breaking a set invariant | Lock shared aggregate or serializable with retries |
| **Phantom / predicate race** | Check "no conflicting schedule," then a new row appears | Exclusion/unique or contracted locking/serializable |
| **Stale read** | Reading from lagging replica/cache | Read from authoritative source or enforce freshness contract |
| **Deadlock** | Transactions lock resources in opposite orders | Consistent lock ordering, timeouts, full-transaction retry |
| **Serialization failure** | DB aborts a transaction to preserve serializability | Bounded retries and idempotency; never swallow errors |
| **Unknown commit outcome** | Connection drops after sending COMMIT | Reconcile via request ID; never assume rollback |

**How to choose:**

- When the DB expresses the invariant directly (`UNIQUE`, `FK`, `EXCLUDE`), prefer declarative constraints.
- For invariants needing reads/sums, consider **remodeling** or **locking an aggregate root** to contain contention.
- When transactions must protect complex predicates, consider `SERIALIZABLE` with proper retry loops.
- Across multiple regions/partitions/DBs writing independently, a local transaction cannot guarantee global invariants.

Test behavior against the **actual engine, isolation level, and configuration**, not just unit tests with mock DAOs.

## 12. When an Invariant Spans Multiple Databases or Services

For example:

- Ordering service owns orders.
- Inventory service owns remaining stock.
- Payment service owns payment transactions.

The rule "a shipped order must have valid payment and reserved stock" cannot be proven by a `CHECK` inside one database when authoritative states live across independent services.

A workflow can be modeled with explicit states:

```mermaid
flowchart TD
    A["Order CREATED"] --> B["Request stock reservation"]
    B --> C{"Inventory confirmed hold?"}
    C -->|No| F["Order REJECTED / CANCELLED"]
    C -->|Yes| D["Order RESERVED"]
    D --> E["Request payment"]
    E --> G{"Payment succeeded?"}
    G -->|No| H["Release inventory / compensate"]
    G -->|Yes| I["Order PAID"]
    I --> J["Verify conditions before FULFILLED"]
    H --> F
```

Here distinguish:

- **Hard invariants at each source:** inventory never permits negative `available` within its own transactions; payments never record duplicate transactions for the same idempotency key.
- **Cross-service conditions:** step ordering, state machines, events, retries, timeouts, compensation, and reconciliation must be defined.
- **Allowed intermediate states:** an order in `RESERVED` but not yet `PAID` is a valid workflow state, not corrupted data.
- **Publishing outcomes:** transition to `FULFILLED` only after verifying evidence from authoritative sources per contract.

Transactional outbox, inbox/idempotent consumers, and sagas help deliver changes and handle failures; **they do not turn multiple databases into a single ACID transaction**. If a global rule must never be violated even briefly, consider consolidating onto a single coordinator/write source or using distributed consensus/transactions while accepting their costs and limits.

## 13. Designing the Java Boundary: Do Not Hide Invariants Inside a Setter

Cross-field rules can be expressed in the domain for early errors:

```java
import java.math.BigDecimal;
import java.util.Objects;

record InvoiceAmounts(
        BigDecimal subtotal,
        BigDecimal discount,
        BigDecimal tax,
        BigDecimal total
) {
    InvoiceAmounts {
        Objects.requireNonNull(subtotal);
        Objects.requireNonNull(discount);
        Objects.requireNonNull(tax);
        Objects.requireNonNull(total);

        if (subtotal.signum() < 0 || discount.signum() < 0
                || tax.signum() < 0 || discount.compareTo(subtotal) > 0) {
            throw new IllegalArgumentException("Invalid invoice amounts");
        }

        BigDecimal expected = subtotal.subtract(discount).add(tax);
        if (total.compareTo(expected) != 0) {
            throw new IllegalArgumentException("Invoice total mismatch");
        }
    }
}
```

Yet a Java `record` only validates data **inside the running process**. It cannot stop:

- Direct SQL from an admin tool.
- An older app version with different validation.
- Batch/ETL jobs bypassing the application service.
- Two concurrent requests contending over the same records.
- Late events from another store overwriting derived data.

Hence layer defenses properly:

| Layer | Responsibility | Limitation |
| --- | --- | --- |
| **Domain / validation** | Clear rule expression, fast failure | Cannot guard non-app write paths |
| **Application service** | Workflow coordination, transactions, authorization, retries | Must follow isolation and locking protocols |
| **Repository / JDBC / JPA** | Targeted row access, conditional updates, mapping | Frameworks do not enforce cross-row invariants automatically |
| **Database schema** | Enforces `NOT NULL`, `CHECK`, `UNIQUE`, `FK`, and available constraints | Not all invariants can be stated declaratively |
| **Operations / reconciliation** | Audits historical drift, import/migration/replica errors | Does not prevent all write-time bugs by itself |

`@Transactional` is useful for demarcating framework-managed transaction boundaries, though you must verify **calls actually cross the transaction proxy**, the transaction spans all required SQL statements, and **which systems truly participate**. An HTTP call to another service does not join the local DB transaction.

## 14. Handling Constraint Errors Accurately and Safely

Database constraint rejections are part of the contract. Common PostgreSQL SQLSTATE codes:

| SQLSTATE | Error Type | Handling Hint |
| --- | --- | --- |
| `23505` | Unique violation | Distinguish constraint name; return domain conflict or reconcile idempotency |
| `23503` | Foreign key violation | Missing valid relation or blocked delete/update; do not confuse with missing permission |
| `23514` | Check violation | Value violates row invariant |
| `23P01` | Exclusion violation | Schedule/resource conflict per exclusion constraint |
| `40001` | Serialization failure | Retry **entire transaction** within limits when use case allows |
| `40P01` | Deadlock detected | Retry entire transaction under appropriate policy |
| Error on `COMMIT` / connection loss | Outcome uncertain | Reconcile using stable request ID before retrying |

Never use one `catch(SQLException)` returning a generic "code already exists"; even `23505` must distinguish **which constraint** failed. Never expose stack traces, sensitive table names, or another user's data in HTTP responses.

When implementing retries, separate **deterministic business conflicts** from **transient technical errors**, and avoid repeating side effects like sending emails or charging cards. On unknown commit outcomes, query the authoritative source by request key to determine whether it succeeded; reading from a lagging replica can mislead.

## 15. Applying Invariants to Legacy Data and Schema Evolution

When adding a constraint to a table with millions of rows, the question is not just "will the DDL run?" but **does historical data satisfy the invariant**, will older app instances keep writing invalid rows, and will the migration create production locks or bottlenecks?

A structured rollout:

1. **State the exact invariant:** define scope, `NULL` behavior, allowed states, schema version, and owner.
2. **Survey legacy data:** query for invalid rows, duplicate keys, orphan FKs, mismatched invoice totals, and overlapping schedules.
3. **Agree on remediation policy:** reject, backfill, merge records, preserve history, or quarantine; never delete data blindly.
4. **Deploy compatible code:** ensure all new write paths obey the rule before tightening constraints, or use phased enforcement supported by the engine.
5. **Add/validate constraints:** pick lock-reducing approaches, assess index sizes, and estimate migration duration.
6. **Verify on a real DB:** test edge cases, concurrency, rollbacks, failovers, and mixed old/new app versions.
7. **Observe and reconcile:** track discovered violations, new constraint errors, retries, deadlocks, and query times.
8. **Clean up legacy write paths:** remove old logic/columns only after dependencies migrate and rollback options are verified.

### PostgreSQL Notes

- `NOT VALID`/`VALIDATE CONSTRAINT` can help when rolling out **CHECK** or **FOREIGN KEY** constraints on existing data; understand what each phase checks for **new writes** versus **legacy rows**.
- Not all constraint types share `NOT VALID` syntax. Adding `UNIQUE` typically requires resolving duplicates and choosing an appropriate index rollout strategy.
- `CREATE UNIQUE INDEX CONCURRENTLY` reduces some write blocking yet carries operational constraints, can fail on duplicates or concurrent edits, and cannot run freely inside a transaction block.
- Constraint triggers, exclusions, and column-type changes each have distinct locking, performance, and rollback characteristics.

**Schema evolution is part of preserving invariants**. A constraint valid for new rows while legacy rows still violate it—or an old application still writing against the rules—must be managed transparently rather than declaring "we have a constraint."

## 16. Testing: Actively Induce Contention

Unit tests calling validation with `quantity = -1` prove input checks, not multi-row invariants.

| Test Case | How to Set Up | Pass Criteria |
| --- | --- | --- |
| **Valid cross-field row** | `subtotal=100, discount=10, tax=5, total=95` | Insert/commit succeeds |
| **Invalid cross-field row** | `total=94` with the same components | DB rejects via check constraint |
| **Status / timestamp mismatch** | `status=PAID` with `paid_at=NULL` | Rejected even when Java validation is bypassed |
| **Concurrent uniqueness** | Two transactions insert same `(tenant, customer_code)` | Two duplicates cannot both commit |
| **Multi-tenant FK** | Tenant A order pointing to Tenant B customer | Rejected |
| **Add/edit/delete invoice lines** | Concurrent writers editing same invoice | Header total matches lines after every committed change |
| **Writer bypassing protocol** | Batch writing straight to `invoice_line` | Blocked via permissions/trigger or flagged as a gap to fix |
| **Concurrent stock deduction** | 100 requests buying 1 unit when stock is 10 | No more than 10 reservations succeed, no negative stock, deductions match |
| **Retry after timeout** | Send same request key twice | Stock not deducted twice; outcome reconciled cleanly |
| **Write skew** | Two transactions taking both doctors off-call | Never ends with 0 on-call doctors |
| **Overlapping schedules** | Two transactions confirming overlapping times in one room | At most one booking confirmed in the conflicting window |
| **Adjacent schedules** | One booking ends when the next starts | Accepted under `[)` contract |
| **Serialization / deadlock** | Intentionally induce contention aborts | Bounded retries succeed without duplicating side effects |
| **Migration with dirty data** | Seed duplicates/orphans then add constraint | Detected, classified, zero silent data loss |
| **Restore / reconciliation** | Restore DB and verify totals/FKs | Invariants checked; discrepancies resolved |

Concurrency tests must run against a **real database engine and isolation level** with **real multiple connections/transactions**. Mock repositories or in-memory DBs can differ in locking, unique semantics, and anomalies.

### A Two-Transaction Test Schedule

To test write skew, open two connections A and B at the configured isolation level:

```text
A: BEGIN
B: BEGIN

A: SELECT on-call count → 2
B: SELECT on-call count → 2

A: UPDATE doctor_A SET on_call = false
B: UPDATE doctor_B SET on_call = false

A: COMMIT
B: COMMIT

ASSERT on-call count >= 1
```

If both commit and the assertion fails, the design does not protect the invariant in this scenario. After adding parent locking or `SERIALIZABLE` + retry, rerun it and also check batch/admin write paths.

For inventory tests, do not assert only `available >= 0`: also reconcile **accepted reservations**, deducted quantities, and retried request outcomes. Non-negative stock coupled with over-confirmed orders is still a business failure.

## 17. Checklist for Reviewing a Multi-Field or Multi-Record Invariant

Before implementation, answer every question:

- **What is the exact invariant statement?** Are formulas, tenant scope, units, states, and `NULL` handling clear?
- **In which states may it temporarily not hold?** Never after commit, or only once `ISSUED/POSTED`?
- **Where is the authoritative source?** One database, one aggregate, or multiple services?
- **Which declarative constraints enforce parts directly?** `NOT NULL`, `CHECK`, `UNIQUE`, `FK`, `EXCLUDE`?
- **Is there redundant derived data?** Can a total column be omitted or replaced by a generated column?
- **Which rows must be locked or read?** Are there set-level predicates vulnerable to write skew?
- **How many write paths exist?** Do APIs, jobs, migrations, manual SQL, and consumers share one protocol?
- **What happens during races?** Wait, unique conflict, rollback, or serialization failure?
- **What if commit loses the response?** Is there idempotency/reconciliation at the source?
- **Are external systems outside the transaction?** Are intermediate states, compensation, and convergence defined?
- **Does legacy data satisfy the new rule?** What is the backfill and verification plan?
- **Which tests prove it?** Multi-connection tests, boundary errors, restore checks, and performance measurements?

## 18. Practice Exercises

**Exercise 1 — Cross-field.** A `subscription` table has `start_at`, `end_at` (nullable if open-ended), `state`, and `cancelled_at`. Propose `NOT NULL`/`CHECK` constraints so `end_at`, if present, follows `start_at`, and `CANCELLED` state has a valid `cancelled_at`. Why must `NULL` semantics be checked?

*Hint:* `start_at NOT NULL`, `CHECK(end_at IS NULL OR end_at > start_at)`, plus explicit state/`cancelled_at` rules. Omitting required null checks lets `UNKNOWN` in CHECK pass unvalidated states.

**Exercise 2 — Invoice totals.** Header stores `subtotal=100`, yet lines sum to 90. Why is `CHECK (subtotal >= 0)` insufficient? Choose among three strategies—no stored total, transaction locking header, or checking at issuance—and analyze how each could be bypassed.

*Hint:* The rule spans multiple rows. If storing totals, every line-edit path must sync/lock the header, or the DB must enforce it appropriately. If checking only at issuance, post-issuance line edits must be blocked.

**Exercise 3 — Inventory.** Stock is 1; two concurrent requests both read `available=1`. Why does `CHECK(available >= 0)` fail to ensure only one reservation succeeds if the app writes `available=0` from stale reads?

*Hint:* Lost updates can occur; both reservations record despite non-negative stock. Use atomic conditional updates paired with reservation insertion in one transaction, reconciling retries by request key.

**Exercise 4 — Room schedules.** Two rooms can be booked simultaneously; one room cannot have two overlapping `CONFIRMED` bookings. Design constraint scope and explain why 09:00–10:00 and 10:00–11:00 can both be valid.

*Hint:* Scope by `room_id` (and tenant if needed), interval `[start,end)`. PostgreSQL supports `EXCLUDE USING gist`; other engines need alternative locking/serialization designs.

**Exercise 5 — Write skew.** Two doctors are on call and either may go off-call if the other remains. Why can snapshot isolation let both go off-call even though each updates a different row? Name two protections.

*Hint:* Each reads the pair and updates a disjoint row; no write-write conflict occurs on the same row. Lock a shared team row and re-check, or use serializable isolation + full-transaction retries.

**Exercise 6 — Distributed data.** Orders, inventory, and payments reside in three services with separate databases. Can the rule "ship only after payment is collected and stock reserved" be enforced by a `CHECK` in the order DB?

*Hint:* No, because authoritative data lives outside that DB's transactions. Define ownership, business states, source confirmations, idempotency, workflows, and reconciliation with contracts for intermediate states.

**Supervised lab:** Create `invoice`/`invoice_line`, `customer`/`sales_order`, and `stock`/`reservation` in a test PostgreSQL instance. Write JDBC services for two flows: editing invoice lines and placing orders. Run concurrent request batches, intentionally skip steps, simulate timeouts before/after COMMIT, trigger constraint violations and rollbacks. Produce a report detailing **invariant, enforcement point, write paths, isolation, race cases, post-commit state, and reconciliation**. Real DB evidence beats relying on validation annotations alone.

## Key Takeaways

**Invariants spanning multiple fields or records govern overall state validity, not merely individual input values.** `CHECK` handles single-row relationships well; `UNIQUE` and `FOREIGN KEY` protect uniqueness and links; specialized tools like exclusion constraints handle specific multi-row cases. For aggregates and multi-record rules, design provable transactions, locking, or isolation, enforce compliance across all writers, and handle errors/retries cleanly. Across multiple services, invariants rely on clear data ownership and verified workflows. **Consider a design complete only when it survives concurrency with proof from a real database**, not when a sequential `SELECT` or unit test passes.
