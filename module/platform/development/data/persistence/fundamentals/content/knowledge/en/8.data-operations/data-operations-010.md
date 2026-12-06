# Choosing In-Store Updates Instead of Read-Modify-Write

In a Java application, a very easy way to write an update is **reading a record into memory, modifying the value, and saving it back**. While intuitive, this adds extra database round trips, widens the contention window, and is particularly prone to **lost updates** under concurrent requests.

For changes that can be expressed directly in terms of **the value currently stored in the database**, a better choice is often **performing the update directly in the data store**, such as `UPDATE ... SET available_qty = available_qty - ? WHERE ...`. However, in-place updates are safe only when the statement captures business predicates accurately, the application inspects the outcome, and transaction boundaries are clear.

This lesson belongs to the **Data Operations** chapter of the `DATA_PERSISTENCE_FUNDAMENTALS` module. Its principles tie directly to schema and constraint design, queries and indexes, transactions, isolation and concurrency control, Java persistence boundaries, connection-error handling and retries, security, and performance.

## 1. Opening problem: selling a product with low stock

Suppose an inventory system currently stores:

~~~text
product_id = 101
available_qty = 10
~~~

Two requests arrive almost simultaneously:

- Request A orders **3** items.
- Request B orders **4** items.

After both requests succeed, remaining stock must be:

`10 - 3 - 4 = 3` items.

Yet if both requests read 10 and compute in Java:

~~~text
A: SELECT available_qty   -> 10
B: SELECT available_qty   -> 10
A: 10 - 3 = 7
B: 10 - 4 = 6
A: UPDATE ... SET available_qty = 7
B: UPDATE ... SET available_qty = 6

Final result: 6 (wrong; should be 3).
~~~

Both requests report success, yet stored data reflects only one change. One update was **overwritten by a value computed from a stale read**.

An alternative is pushing the subtraction to the database:

~~~sql
UPDATE inventory
SET available_qty = available_qty - 3
WHERE product_id = 101
  AND available_qty >= 3;
~~~

And for request B:

~~~sql
UPDATE inventory
SET available_qty = available_qty - 4
WHERE product_id = 101
  AND available_qty >= 4;
~~~

In PostgreSQL, for **the same row**, concurrent `UPDATE`s serialize on row write locks; under `READ COMMITTED`, the second statement waits and re-evaluates its predicate against the newly committed row version. Consequently, when both succeed, the final value is **3**. If stock is insufficient, the conditional update affects **0 rows**.

**Key point:** an in-store update combines **reading the current value, checking the predicate, and applying the mutation on one row** in a single SQL operation. That eliminates the gap between reading into Java and writing back a precomputed number.

## 2. Two ways to perform a change

| Criterion | Read into Java then write back | Direct update in the data store |
| --- | --- | --- |
| Example | `SELECT qty` → `qty - 3` → `UPDATE SET qty = 7` | `UPDATE SET qty = qty - 3` |
| Typical round trips | At least one read and one write | Often a single write |
| Base value used | Stale snapshot from an earlier read | Value held by the database at update time |
| Concurrency risk | Prone to lost updates without locks/versions | Prevents single-row read-modify-write lost updates; other conflicts still matter |
| Condition checks | Vulnerable to TOCTOU if checked before writing | Conditions can sit directly inside `WHERE` |
| Getting the new value | Re-read or provider mechanism | Can use `RETURNING` in PostgreSQL or equivalent API |
| Business complexity | Easy to express complex logic in Java | Fits logic cleanly expressible in SQL expressions and predicates |
| Transaction needs | Still needed for multi-step flows | Still needed for multi-step flows |

**In-store updates do not eliminate Java or repositories.** The Java layer remains responsible for authentication, input validation, SQL parameterization, checking affected row counts, interpreting errors, and managing transactions.

### Common direct-update patterns

~~~sql
-- Increment counter relative to current value:
UPDATE counters
SET hits = hits + 1
WHERE id = 5;

-- Transition status only while PENDING:
UPDATE orders
SET status = 'CONFIRMED'
WHERE id = 42 AND status = 'PENDING';

-- Record update time using the database clock:
UPDATE jobs
SET updated_at = CURRENT_TIMESTAMP
WHERE id = 7;

-- Conditional update by version:
UPDATE documents
SET title = 'New draft', version = version + 1
WHERE id = 9 AND version = 3;
~~~

These are **independent** examples assuming tables/columns exist. All require the application to inspect affected row counts: `0` can mean missing record, wrong status, stale version, or unmet condition.

## 3. Schemas as guardrails for updates

Before writing updates, declare invariants that the database can enforce.

PostgreSQL example:

~~~sql
CREATE TABLE inventory (
    product_id    BIGINT PRIMARY KEY,
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0),
    version       BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO inventory (product_id, available_qty)
VALUES (101, 10);
~~~

Three key points:

1. `PRIMARY KEY` guarantees each `product_id` has at most one row in the table.
2. `NOT NULL` and `CHECK (available_qty >= 0)` block invalid writes across every path hitting the database.
3. `version` detects conflicts when updates depend on data previously read by users.

`CHECK` constraints help **but do not fully replace business conditions**. For example:

~~~sql
UPDATE inventory
SET available_qty = available_qty - 20
WHERE product_id = 101;
~~~

This violates `CHECK` when current stock is 10. The DB rejects it, yet a constraint violation is not as clean a business signal as "insufficient stock." A conditional `available_qty >= ?` lets the application detect an ineligible order cleanly without relying on deliberately triggering constraint exceptions.

For large quantities or values risking integer overflow, use `BIGINT`, add range validation, and define explicit overflow rules rather than permitting unchecked arithmetic.

## 4. Putting conditions inside UPDATE to protect invariants

An inventory update must answer **how much to change** and **when the change is allowed**:

~~~sql
UPDATE inventory
SET available_qty = available_qty - :quantity,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = :product_id
  AND available_qty >= :quantity
RETURNING product_id, available_qty, version;
~~~

In this example:

- `:quantity` is the amount to reserve, already verified by Java as a **positive integer**.
- `:product_id` identifies the product.
- `WHERE` locates the exact row and verifies sufficient stock.
- `SET available_qty = available_qty - :quantity` computes from the database's current value.
- `version = version + 1` records that the row mutated.
- PostgreSQL `RETURNING` emits the updated row and its new values.

If `RETURNING` yields no rows, never treat the update as successful. Also avoid jumping straight to "out of stock": the product may not exist or the caller may fail access predicates if permission checks are included. If the UI needs a specific error reason, perform a follow-up read **after the update yields 0 rows** per policy while avoiding unauthorized data disclosure.

### Why not pre-check with SELECT alone?

This pattern has a timing gap:

~~~sql
SELECT available_qty
FROM inventory
WHERE product_id = 101;
-- Java confirms quantity suffices.
-- Meanwhile, another transaction sells stock.

UPDATE inventory
SET available_qty = :new_qty
WHERE product_id = 101;
~~~

This is **time of check to time of use (TOCTOU)**: a condition that held at read time no longer holds at write time. Putting the check inside `UPDATE ... WHERE` eliminates that gap for **single-row invariants**.

If the statement returns 0 rows, that can be a normal business outcome, not necessarily a JDBC exception.

## 5. JDBC: conditional update and row-count checking

The following Java code uses plain JDBC without an ORM. Its goal is **deducting inventory once** and retrieving the updated quantity. Assumes a configured `DataSource` and the `inventory` table from above.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.OptionalInt;
import javax.sql.DataSource;

public final class InventoryRepository {
    private final DataSource dataSource;

    public InventoryRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public OptionalInt reserve(long productId, int quantity)
            throws SQLException {
        if (productId <= 0 || quantity <= 0) {
            throw new IllegalArgumentException("ID and quantity must be positive");
        }

        String sql = """
            UPDATE inventory
            SET available_qty = available_qty - ?,
                version = version + 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE product_id = ?
              AND available_qty >= ?
            RETURNING available_qty
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement stmt = connection.prepareStatement(sql)) {
            stmt.setInt(1, quantity);
            stmt.setLong(2, productId);
            stmt.setInt(3, quantity);

            try (ResultSet rows = stmt.executeQuery()) {
                if (!rows.next()) {
                    return OptionalInt.empty();
                }
                return OptionalInt.of(rows.getInt("available_qty"));
            }
        }
    }
}
~~~

In this example:

- `PreparedStatement` binds parameters separately instead of concatenating user inputs into SQL.
- `OptionalInt.empty()` means **no row met the update conditions**, not necessarily "out of stock."
- The method updates **one table with one statement**. On a JDBC connection with `autoCommit = true` (often the raw driver default), the statement commits automatically; real apps must honor pool/framework transaction configuration.
- If the flow must also create an order, record a reservation, or emit an event, you cannot call this auto-committing method and treat the whole multi-step flow as atomic. Move the boundary to a **service-layer transaction**.

On databases lacking `UPDATE ... RETURNING`, use `executeUpdate()`, verify affected row count, and re-read if the new value is truly required. `RETURNING` here is PostgreSQL syntax, not portable SQL across every engine.

### Checking row counts with executeUpdate()

~~~java
String sql = """
    UPDATE inventory
    SET available_qty = available_qty - ?
    WHERE product_id = ? AND available_qty >= ?
    """;

try (PreparedStatement stmt = connection.prepareStatement(sql)) {
    stmt.setInt(1, quantity);
    stmt.setLong(2, productId);
    stmt.setInt(3, quantity);

    int affected = stmt.executeUpdate();
    if (affected != 1) {
        // Halt subsequent business steps; handle conflict or insufficient stock.
    }
}
~~~

Here `connection` is managed by the caller. When expecting "exactly one row updated," handle both 0 and unexpected counts; never call `executeUpdate()` and ignore its return value.

## 6. Transactions: direct updates do not replace multi-step atomicity

Placing an order usually requires multiple steps:

1. Deduct inventory.
2. Create the order.
3. Create order lines or record stock movements.
4. Commit **the entire group** of work.

If stock deduction commits while order creation fails, the system loses available stock without an order. Wrap everything in **one transaction** when all data resides in the same transactional database.

Illustrative SQL:

~~~sql
BEGIN;

UPDATE inventory
SET available_qty = available_qty - 3,
    version = version + 1
WHERE product_id = 101
  AND available_qty >= 3;
-- Application must verify exactly 1 row was updated.

INSERT INTO reservations (reservation_id, product_id, quantity)
VALUES ('reserve-2026-001', 101, 3);
-- Assumes the reservations table and its constraints are defined.

COMMIT;
~~~

**Never execute an illustrative script without checks:** if `UPDATE` affects 0 rows, stop and `ROLLBACK` without inserting the reservation or committing. If `INSERT` fails, roll back the inventory deduction too. Unique keys on `reservation_id` and retry handling must also be designed.

### Transaction structure in JDBC

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        // 1. UPDATE inventory ... WHERE available_qty >= ?.
        // 2. Assert updated row count == 1.
        // 3. INSERT reservation and verify outcome.
        // 4. Verify any remaining invariants inside transaction.
        connection.commit();
    } catch (SQLException | RuntimeException error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }
}
~~~

This is a **transaction skeleton**, not a complete order-placement method. Implement and verify every step. When using Spring `@Transactional`, Jakarta `@Transactional`, or managed pools, let the framework govern transactions per its contract; avoid toggling `autoCommit` manually inside a managed transaction without understanding the consequences.

**An atomic SQL statement does not make an entire cross-DB or HTTP workflow atomic.** If updating the DB and notifying another service, use outbox, idempotency, or appropriate distributed-error patterns.

## 7. Replacing values based on previously read data: optimistic locking

Not all updates are increments/decrements. Suppose a user opens a document, edits title and body for 10 minutes, and clicks Save. If someone else edited the document in the meantime, overwriting blindly loses their work.

The standard solution is **compare-and-set / optimistic locking**.

Illustrative schema:

~~~sql
CREATE TABLE documents (
    id         BIGINT PRIMARY KEY,
    title      TEXT NOT NULL,
    body       TEXT NOT NULL,
    version    BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0)
);
~~~

When the API reads, it returns content plus `version = 7`. On save:

~~~sql
UPDATE documents
SET title = :new_title,
    body = :new_body,
    version = version + 1
WHERE id = :id
  AND version = :expected_version
RETURNING version;
~~~

If someone else saved and incremented version from 7 to 8, saving with `expected_version = 7` affects 0 rows. The app reports a conflict so the user can review/merge or re-apply edits per contract.

| Need | Typical SQL | Primary guard |
| --- | --- | --- |
| Increment counter from current value | `SET hits = hits + 1` | Avoid computing from stale reads |
| Deduct stock if sufficient | `SET qty = qty - ? WHERE qty >= ?` | Single-row business predicate |
| Transition state | `SET state = 'DONE' WHERE state = 'PENDING'` | Prevent re-applying after transition |
| Save user edits | `SET ..., version = version + 1 WHERE version = ?` | Detect interleaved modifications |
| Conditional multi-row updates | `UPDATE ... FROM ...` or transaction | Analyze multi-table locks and isolation |

**Do not confuse optimistic locking with automatic content merging.** It detects conflicts; the application must still decide whether to reject, prompt re-editing, or merge.

### With JPA/Hibernate

JPA can track loaded entities and use `@Version` to detect conflicts at flush/commit per provider rules:

~~~java
@Entity
public class DocumentEntity {
    @Id
    private Long id;

    @Version
    private Long version;

    private String title;
}
~~~

This snippet illustrates mapping annotations only; a complete entity requires constructors, getters/setters, and persistence config. `@Version` is valuable for **controlled read-modify-write**, yet does not automatically add version checks to every write path.

In particular, **bulk JPQL/SQL updates** bypass dirty checking and entity sync in the persistence context; `flush`, `clear`, or refreshing may be required. When writing bulk statements where versions must advance, increment and check `version` explicitly.

## 8. Set-based updates instead of looping SELECT then UPDATE

Reading a list into Java and issuing separate `UPDATE`s per row adds network trips and stretches transactions. SQL can transform **an entire set** at once.

Expiring held reservations:

~~~sql
UPDATE reservations
SET state = 'EXPIRED',
    updated_at = CURRENT_TIMESTAMP
WHERE state = 'HELD'
  AND expires_at < CURRENT_TIMESTAMP;
~~~

Increasing an allowance for eligible employees:

~~~sql
UPDATE employee_allowances
SET monthly_allowance = monthly_allowance + 100000
WHERE department_id = :department_id
  AND monthly_allowance < :upper_bound;
~~~

The second query is purely illustrative technically and does not express full HR rules or authorization. Real business operations need limit policies and reconciliation.

**Advantages** of set-based updates: the database plans, filters, and updates centrally, cutting round trips. However, large bulk updates can:

- Lock many rows within one transaction.
- Generate heavy WAL/redo and I/O.
- Fire triggers, constraints, and cascading work.
- Increase contention and latency for concurrent queries.
- Bypass ORM entity callbacks when run directly in SQL.

For huge datasets, chunk work into bounded batches with stop conditions and resumability rather than assuming a single multi-million-row `UPDATE` is always optimal.

## 9. Upserts and updates on key conflict

A closely related case is "create if absent, increment if present":

~~~sql
CREATE TABLE daily_metrics (
    tenant_id BIGINT NOT NULL,
    metric_day DATE NOT NULL,
    event_count BIGINT NOT NULL DEFAULT 0 CHECK (event_count >= 0),
    PRIMARY KEY (tenant_id, metric_day)
);
~~~

To increment a daily counter, PostgreSQL supports `INSERT ... ON CONFLICT DO UPDATE`:

~~~sql
INSERT INTO daily_metrics (tenant_id, metric_day, event_count)
VALUES (:tenant_id, :metric_day, 1)
ON CONFLICT (tenant_id, metric_day)
DO UPDATE
SET event_count = daily_metrics.event_count + EXCLUDED.event_count;
~~~

The database handles inserting or updating atomically via the primary key constraint, eliminating the racy "check existence then insert/update" sequence.

Even so:

- **Upsert does not deduplicate repeated requests.** If an event arrives twice, the counter increments twice.
- For "count each event at most once," track event IDs with unique/idempotency constraints.
- When maintaining aggregates, deleted/adjusted events also need compensating updates or recomputation.
- Conflict syntax differs across PostgreSQL, MySQL, SQL Server, and others; verify engine semantics.

## 10. Applicability limits of atomic updates

**Single-statement, single-row** atomicity is powerful, yet **insufficient for invariants spanning multiple rows or tables**.

### Example: reservation limit across multiple rows

Suppose a user may hold at most 3 active reservations, stored as individual rows in `reservations`. Two transactions can both count 2 existing rows and each insert one more, resulting in 4 rows even though each `INSERT` succeeded validly on its own.

This is no longer a simple "`SET count = count + 1` on one row." Remedies include:

- A parent counter row with constraints and consistent conditional updates.
- Locking a row representing the user or resource.
- Appropriate isolation, such as `SERIALIZABLE` with conflict retries.
- Exclusion/unique constraints or schema designs that express the invariant directly in the DB.

**Never treat a prior `READ COMMITTED` read as proof a multi-row invariant will stay valid.** The right pattern depends on engine, data model, and all write paths.

### Example: transferring money between two accounts

A conditional debit protects the source balance:

~~~sql
UPDATE accounts
SET balance = balance - :amount
WHERE id = :from_id
  AND balance >= :amount;
~~~

Yet a transfer must also **credit** the destination account and **record history**. Wrap all changes in a transaction and verify count = 1 on each update. Committing after only debiting the source violates business invariants even though the debit itself was atomic.

## 11. Retries, idempotency, and uncertain commit outcomes

Suppose an API reserves 3 items via `SET qty = qty - 3`. The database commits, then the network drops before the client receives a reply. The client does not know whether it succeeded or failed.

If the client retries the raw statement:

~~~sql
UPDATE inventory
SET available_qty = available_qty - 3
WHERE product_id = 101 AND available_qty >= 3;
~~~

and stock suffices, quantity is deducted **a second time**. Thus, **in-store updates can be atomic yet not idempotent**.

One solution stores a **stable business request ID** in the database:

~~~sql
CREATE TABLE inventory_reservations (
    request_id UUID PRIMARY KEY,
    product_id BIGINT NOT NULL REFERENCES inventory(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Processing principles:

1. Client supplies or server issues a `request_id` reused across retries.
2. In one transaction, claim/deduplicate the request, conditionally deduct inventory, and create the reservation record.
3. If the request was already processed, return the saved result; **never deduct stock again**.
4. If `request_id` exists with a different payload, reject as a conflict per contract.
5. When a transaction outcome is unknown after connection drop, look up `request_id` before deciding how to proceed.

**Design the concurrency path explicitly:** two transactions receiving the same `request_id` simultaneously must coordinate via unique constraints, upserts/locks, or equivalent so only one executes the business effect. Checking `SELECT` first is not race-safe.

### Retrying transaction errors

Errors like deadlocks or serialization failures can warrant retrying **the entire transaction** with bounded attempts, backoff, and jitter. In PostgreSQL, SQLSTATE `40001` is serialization failure and `40P01` is deadlock detected. Never auto-retry all SQL errors—especially constraint violations, authorization denials, or insufficient stock.

When commit outcome is unknown, retries must pair with **idempotency**. Blindly rerunning `SET balance = balance - ?` on "network error" causes hard-to-reverse damage.

## 12. In-store updates do not mean abandoning domain logic

Putting increments, decrements, or state checks in SQL works well when the database holds all required data and predicates are clear. Yet many tasks belong in the domain layer.

Pricing, for instance, can depend on promotions, tax rules, and user tiers; cramming volatile domain logic into opaque SQL just to save one round trip hurts maintainability.

A clean division of responsibilities:

| Responsibility | Appropriate layer |
| --- | --- |
| Token authentication, API authorization | API/service; optionally reinforced in DB via permissions/row security |
| Input validation (positive qty, formats) | Service and matching DB constraints |
| Relative mutations on current row values | `UPDATE ... SET x = x + ?` |
| Single-row state preconditions | `WHERE` predicates |
| Value domains, keys, relationships | `CHECK`, `NOT NULL`, `PRIMARY KEY`, `FOREIGN KEY` |
| Multi-table coordination in one DB | Transaction/service with verified SQL updates |
| Detecting concurrent edits to read data | Version / optimistic locking |
| Complex or cross-service workflows | Domain/service, transactions, and coordination patterns |

Readable, verifiable SQL beats hundreds of lines of Java loading rows just to add 1. Conversely, overly complex SQL hiding side effects or locking you tightly into obscure dialect quirks becomes hard to test and evolve. Balance correctness, performance, and maintainability.

## 13. Security and access control on direct updates

Direct SQL updates must never skip tenant or ownership checks.

Multi-tenant example:

~~~sql
UPDATE inventory
SET available_qty = available_qty - :quantity
WHERE tenant_id = :tenant_id
  AND product_id = :product_id
  AND available_qty >= :quantity;
~~~

When the schema defines `PRIMARY KEY (tenant_id, product_id)` or tenant-scoped unique keys, queries must match that identity scope. Derive `tenant_id` from authenticated identity or verified policy—**never trust a client-selected HTTP parameter blindly**.

Key safeguards:

- Use `PreparedStatement` or parameterized APIs; never concatenate user values into SQL.
- Grant least-privilege DB roles to application accounts.
- If using Row-Level Security, test carefully how policies interact with pooled connection contexts.
- Do not confirm "record exists in another tenant" to unauthorized callers if existence disclosure is forbidden.
- Audit critical changes while omitting unnecessary sensitive values from logs.
- Guard broad bulk updates so they can never spill into another customer's records.

Saving one database round trip has no value if a write crosses authorization boundaries or erases auditability.

## 14. Measuring performance and concurrency impact

Collapsing "`SELECT` then `UPDATE`" into one statement cuts **round trips**, narrows stale-state windows, and simplifies code. Yet performance does not improve automatically in every scenario.

### Metrics to track

| Metric | What to watch |
| --- | --- |
| Write API p50/p95/p99 latency | End-to-end duration perceived by callers |
| SQL statements per request | Whether extra queries were actually eliminated |
| Lock wait times | Whether concurrent requests contend on a hot row |
| Committed transaction throughput | Sustainable load within error budgets |
| Deadlocks / serialization failures | Concurrency error spikes under peak load |
| DB CPU / I/O / WAL | Storage and replication load from set-based writes |
| Pool waits and transaction duration | Connections held by locks or app stalls |
| Retry and duplicate rates | Repeated side-effect attempts from connectivity issues |

For instance, incrementing a single `view_count` row on every page view with `SET view_count = view_count + 1` avoids lost updates yet turns that row into a **hot spot**. When immediate exact precision is unnecessary, consider sharded counters, batched aggregation, or event pipelines—recognizing those add sync lag and reconciliation obligations, so decide from data requirements, not RPS alone.

**Never trade consistency for speed** on money, inventory, or mandatory limits. Measure both throughput and correctness.

## 15. Designing meaningful concurrency tests

To prove an update prevents lost updates, test multiple independent transactions targeting **the exact same record**.

### Scenario A — read then write back

Seed `available_qty = 100`. Have two clients both read 100 and prepare to write `90`. Without version checks or locks, final stock ends up 90 instead of 80.

The test must force the bad interleaving; sequential execution hides the bug.

### Scenario B — in-store update

Seed `available_qty = 100`. Have two transactions execute:

~~~sql
UPDATE inventory
SET available_qty = available_qty - 10
WHERE product_id = 101 AND available_qty >= 10;
~~~

After both **commit** with 1 affected row each, final stock must equal **80**. When stock cannot cover all requests, only eligible requests succeed and stock never goes negative.

### Scenario C — surviving retries

Seed 10 items. Send **the same request ID** twice to reserve 3 items while simulating a connection drop after commit. Expected outcome: only one reservation exists and stock equals 7, verifying idempotency.

### Scenario D — failing multi-step transaction

Inside a transaction deducting stock and inserting a reservation, force the `INSERT` to fail. After rollback, stock returns to its initial value with no new reservation.

### Scenario E — versioned document edit

Two users open `version = 7`. One saves successfully to version 8; the second submits with expected version 7 and must get a conflict instead of overwriting version 8.

The highest-value tests verify **final committed state, affected counts, commit status, retries, and constraints**—not just that SQL returned without throwing.

## 16. Decision checklist for choosing an update style

Before adding an update to a repository, ask:

1. **Can the new value be computed from the currently stored value and input?** If so, prefer `SET column = column ± ?` over computing on stale reads.
2. **Can validity predicates live inside `WHERE`?** E.g., sufficient stock, `PENDING` state, matching version.
3. **Which database constraints protect invariants?** `CHECK`, `NOT NULL`, unique keys, foreign keys.
4. **Must one row or multiple rows/tables change together?** Define transactions and update ordering.
5. **If 0 rows update, what is the business meaning?** Not found, ineligible, conflict, or unauthorized?
6. **What happens under concurrent requests?** Check isolation, row locks, optimistic versions, and multi-row invariants.
7. **What if the network fails right at commit?** Do you have an idempotency key and outcome lookup?
8. **Are there multiple write paths?** Do APIs, batches, ORM dirty checking, and admin scripts all respect invariants?
9. **Are access boundaries inside the query?** Tenant, ownership, and row policies.
10. **Have you measured real impact?** SQL counts, latency, throughput, lock waits, and correctness under load.

Not every read-before-write is wrong. When **user interaction, complex domain decisions, or edits against a user-viewed snapshot** are required, reading, processing, and writing remains valid—provided **version checks, locks, or transactions** protect it.

## 17. Common misconceptions

**"One UPDATE statement always secures an entire business workflow."** False. Updating one row may be atomic, yet order creation, audits, or external calls need broader boundaries.

**"Read-then-write always causes lost updates."** Not strictly. Read-then-write is safe with proper locking or optimistic versioning and conflict handling; the bug is unguarded read-then-write.

**"Updating `SET x = x + 1` can be retried freely."** False. Increments accumulate; retrying after an unknown commit can double-count.

**"`WHERE qty >= ?` guarantees all inventory invariants."** False. It guards what fits on that row; multi-row, reservation, or multi-warehouse rules need extra design.

**"0 updated rows always means out of stock."** False. It could mean missing ID, wrong tenant, wrong status, or stale version.

**"With a CHECK constraint, `WHERE` is unnecessary."** False. Constraints reject illegal state, whereas `WHERE` enables clean business control flow without relying on exceptions.

**"You cannot do direct updates with an ORM."** False. ORM/JPA supports bulk updates and native SQL, provided persistence context sync and versioning are handled.

**"Bulk UPDATE is always faster than chunked batches."** False. Unbounded updates can hold locks, spike I/O, and bloat WAL; measure and chunk when needed.

## 18. Self-check questions and applied exercises

**Question 1.** An account has 100 points; two requests each add 10. If both read 100 and write 110, what can the final score be? How do you fix it?

**Answer:** 110 instead of 120 due to lost update. Use `UPDATE accounts SET points = points + 10 WHERE id = ?` on the same row, or locking/versioning with conflict handling.

**Question 2.** `UPDATE inventory SET available_qty = available_qty - 5 WHERE product_id = 101 AND available_qty >= 5` affects 0 rows. May you report "order placed"?

**Answer:** No. No row matched the condition; halt the business flow and handle per contract without inserting a reservation.

**Question 3.** Why is `@Version` useful when a user edits a document over several minutes, yet potentially unnecessary for a simple atomic counter increment?

**Answer:** Document edits need to detect whether the user's viewed copy went stale. For `SET count = count + 1` on one row, the database applies the increment directly to current state under its update serialization. Even so, versions or other guards are needed when invariants depend on multiple fields or steps.

**Question 4.** Why does replacing `SELECT ...; INSERT ...` with an upsert still not guarantee an event is processed once?

**Answer:** Upsert prevents duplicate rows for one key, yet replaying the same event can still increment counters twice. Event/request IDs, unique constraints, and transactions/idempotency are required.

**Question 5.** If a request deducts stock and then creates a reservation, should you commit immediately after `UPDATE`?

**Answer:** Not if both must succeed or cancel together. Keep them in one transaction, verify affected counts, and commit only after the reservation insert succeeds.

**Question 6.** A JPA bulk update succeeds, yet an already-loaded entity retains its old value. What is a likely cause?

**Answer:** Bulk updates bypass syncing entities already held in the persistence context. Manage `flush`/`clear`/`refresh` per framework rules and handle versioning to avoid later overwriting with stale values.

**Exercise A — inventory:** Implement a JDBC repository deducting product `quantity` with `UPDATE ... WHERE qty >= ? RETURNING`, returning remaining stock or failure. Fire 10 concurrent requests reserving 3 items each when stock is 20; verify successful request count and final quantity.

**Exercise B — state transition:** An order transitions `PENDING → CONFIRMED` at most once. Design the conditional `UPDATE`, row-count check, request tracking for retries, and handling if the order was already cancelled.

**Exercise C — transaction coordination:** Create a `reservation` table with a unique `request_id`. Deduct stock and insert the reservation in one transaction. Simulate a commit timeout and resend the same request; prove stock is not deducted twice.

**Exercise D — load optimization:** Compare two counter designs: Java `SELECT`/`UPDATE` vs. `UPDATE SET counter = counter + 1`. Measure p95/p99, query count, contention, and correctness. If the counter row becomes hot, propose scaling options and explain consistency trade-offs.

When an update only needs to **transform current values or transition state conditionally**, prefer placing both the transformation and predicate **directly inside SQL**. That reduces reads and prevents stale-read overwrites. For multi-step workflows, long-lived user edits, or retryable systems, add **transactions, versions/locks, idempotency, and result checks** to keep persistence durable and accurate.
