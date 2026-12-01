# Choosing Protection Mechanisms for Invariants from Single-Row to Multi-Row

A business invariant is a data condition that must always hold after every committed transaction. For example: customer codes must not be duplicated, inventory quantity must be non-negative, a booking must not occupy the same resource across two overlapping time intervals, or every shift must have at least one employee on call.

The right protection mechanism depends on **the scope of the invariant** and **how transactions can conflict**. If the condition involves only a single row, a CHECK constraint or a conditional UPDATE statement is usually sufficient. If the condition spans multiple rows, a separate check-then-write query can suffer from race conditions; you need a mechanism to synchronize that data scope, such as a guard row, range lock, SERIALIZABLE, or a different data model.

This lesson progresses from simple invariants to multi-row invariants. For each case, identify which data must change together, what two transactions can observe concurrently, which mechanism truly protects the condition, and how to verify it with multiple sessions.

## 1. Start by Writing the Invariant Clearly

Before choosing locks or isolation levels, express the condition as a testable statement.

Examples:

| Business case | Invariant |
|---|---|
| Account creation | account_id is unique |
| Username creation | Username is not duplicated within the same tenant |
| Inventory | available_quantity is always greater than or equal to 0 |
| Reservation | Number of reserved seats does not exceed capacity |
| Money transfer | Account balance is non-negative; both sides of the transfer commit together |
| On-call schedule | Every shift always has at least one employee on call |
| Budget | Total allocation does not exceed the approved budget |
| Time-based booking | Two active bookings do not overlap on the same resource |

An invariant should answer four questions:

1. **Scope**: does the condition apply to a single row, an aggregate, a group of rows, a tenant, or the entire system?
2. **Timing**: must the condition hold after every statement, after every transaction commit, or throughout the business lifecycle?
3. **Set of writers**: which services, batch jobs, admin tools, and import jobs can modify this data?
4. **Conflict behavior**: should the second transaction wait, be rejected, re-read the data, or retry completely?

Without defining the scope first, it is easy to choose a lock that is too narrow and still leave room for race conditions.

### Distinguishing Invariants from Validation

Application-level validation checks incoming requests and returns user-friendly messages. An invariant is a data condition that must hold regardless of whether changes arrive via API, worker, admin script, or another service.

For example, checking in Java that quantity is non-negative is useful, yet two concurrent requests can still both read the same stale quantity and both decide to decrement it. The database needs atomic write conditions or constraints to protect the data at commit time.

A well-designed system typically uses multiple layers: validation for early feedback, transactions/locking to coordinate concurrent operations, and constraints to reject invalid states.

## 2. Single-Row Invariants: Use Constraints First

When a condition depends solely on values within a single row, a constraint is usually the clearest and most reliable mechanism.

Example accounts table:

~~~sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE,
    balance DECIMAL(19, 2) NOT NULL,
    CONSTRAINT ck_accounts_balance_nonnegative
        CHECK (balance >= 0)
);
~~~

Different constraints serve different purposes:

- PRIMARY KEY ensures unique row identification.
- UNIQUE ensures no two rows share the same unique key value.
- NOT NULL ensures required fields are not left empty.
- CHECK ensures a row-level expression satisfies the condition.
- FOREIGN KEY ensures references to parent rows remain valid according to constraint rules.

Constraints are enforced by the database across every write path subject to the constraint, even when the application has bugs or multiple concurrent writers.

### UNIQUE Protects Record-Creation Races

An unsafe approach is checking whether a username exists before inserting:

~~~sql
SELECT COUNT(*)
FROM users
WHERE tenant_id = :tenant_id
  AND username = :username;

-- If count = 0 then INSERT.
~~~

Two transactions can both observe a count of 0 and both execute INSERT. A SELECT check cannot lock a non-existent value in a portable and reliable way.

Define a UNIQUE constraint matching the exact business scope:

~~~sql
ALTER TABLE users
ADD CONSTRAINT uq_users_tenant_username
UNIQUE (tenant_id, username);
~~~

Then execute INSERT directly. If two requests simultaneously create the same username within the same tenant, the database allows only one to commit; the other receives a unique violation, which the application translates into a "username is already taken" response.

There is no need to hold a long transaction just to run a pre-check SELECT. You may still check early to improve user experience, but the UNIQUE constraint is the final line of defense.

### CHECK Only Inspects Data Within a Single Row

Example:

~~~sql
ALTER TABLE inventory
ADD CONSTRAINT ck_inventory_quantity
CHECK (available_quantity >= 0);
~~~

CHECK is suitable for single-row conditions. Most DBMSs do not allow standard CHECK constraints to query multi-row aggregates or read other tables. You cannot rely on a CHECK like "SUM(order_lines.quantity) <= warehouse.capacity" as a simple row constraint.

When a condition extends beyond a single row, you need the mechanisms designed in the following sections.

## 3. Single-Row Invariants with Multiple Writers: Atomic Updates

Suppose current inventory is 5. Two requests simultaneously want to reserve 4 items.

Wrong approach:

~~~text
A reads available = 5
B reads available = 5
A checks 5 >= 4
B checks 5 >= 4
A writes available = 1
B writes available = 1
~~~

Both requests may be accepted even though the total reserved quantity is 8. One decrement is overwritten, and business-level overselling occurs.

Combine the condition and update into a single statement:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - :quantity
WHERE product_id = :product_id
  AND available_quantity >= :quantity;
~~~

Check the affected row count:

- One row: the requested quantity was reserved.
- Zero rows: the product does not exist or does not have enough available quantity.

You can distinguish the two cases with an additional query if a specific error message is needed, but the reservation decision must rely on the conditional UPDATE. A non-negative CHECK constraint provides an extra safety net.

### Why Is an Atomic UPDATE Sufficient Here?

Two transactions updating the same row must be coordinated by the DBMS via write locks or an equivalent mechanism. The second transaction evaluates the condition against the effective state when it is permitted to perform the update. If the first transaction already reduced the quantity, the second transaction's condition may no longer hold.

The key detail is that the expression uses the value inside the database:

~~~sql
SET available_quantity = available_quantity - :quantity
~~~

Do not send an absolute value computed from a prior SELECT.

### A Single Statement Can Replace SELECT-then-UPDATE

If you only need to decrement inventory when stock is sufficient, use a conditional UPDATE. If you need to check additional rules or write to multiple tables, keep the operations in the same transaction and ensure the critical decision is protected by appropriate conditions/locks.

## 4. Single-Row Invariants with Read-Then-Modify: Optimistic Locking

Applications do not always just add or subtract a value. For example, a user opens a document, edits it for several minutes, and then saves. During that time, someone else may have edited the same document.

Holding a database lock while the user thinks is inappropriate. Use a version column to detect whether the record has changed.

~~~sql
CREATE TABLE documents (
    document_id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    body TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
~~~

On read, the application retrieves the current version. On write:

~~~sql
UPDATE documents
SET title = :new_title,
    body = :new_body,
    version = version + 1
WHERE document_id = :document_id
  AND version = :version_read;
~~~

If UPDATE affects one row, the edit based on the current version is accepted. If zero rows are affected, the document was modified or deleted. The application returns a conflict so the user can reload, merge changes, or decide to overwrite according to policy.

### What Does Optimistic Locking Protect?

It detects when two writers both based their changes on the same stale version. It does not automatically protect multi-row aggregate invariants. If a decision depends on the sum of multiple records, a single row's version is insufficient unless that row represents the entire invariant.

### When Is Optimistic Locking Appropriate?

- Conflicts are rare.
- Transactions are short.
- Users edit data over long think times.
- Clients can be asked to re-read and resolve conflicts.
- There is no need to lock the resource before the client submits the save request.

Do not automatically retry overwriting with the new version without re-reading the new data and recalculating business logic. Blind retries can turn optimistic locking into a disguised lost update.

## 5. Single-Row Invariants with Multi-Step Read/Write: Pessimistic Locking

Some use cases need to read a row, check multiple conditions, and then decide how to update. If conflicts are frequent or cannot be easily recomputed, a transaction can lock the row before reading.

PostgreSQL:

~~~sql
BEGIN;

SELECT available_quantity
FROM inventory
WHERE product_id = :product_id
FOR UPDATE;

-- Check and update within the same transaction.

UPDATE inventory
SET available_quantity = available_quantity - :quantity
WHERE product_id = :product_id;

COMMIT;
~~~

SQL Server can use an update lock:

~~~sql
BEGIN TRANSACTION;

SELECT AvailableQuantity
FROM dbo.Inventory WITH (UPDLOCK)
WHERE ProductId = @ProductId;

-- Check and update within the same transaction.

UPDATE dbo.Inventory
SET AvailableQuantity = AvailableQuantity - @Quantity
WHERE ProductId = @ProductId;

COMMIT TRANSACTION;
~~~

Syntax and semantics vary across DBMSs. With MySQL InnoDB, you can use an appropriate locking read such as SELECT ... FOR UPDATE. You must check the isolation level and indexes to know the exact lock scope.

### Row Locks Do Not Replace Constraints

Even when the application uses SELECT FOR UPDATE, you should still keep appropriate CHECK/UNIQUE/FK constraints. Other write paths may exist that do not follow the same protocol. Constraints enforce invariants at the database level.

### Keep Transactions Short

Do not make HTTP calls, wait for user input, or publish messages while holding locks. Perform only the necessary operations and then commit or roll back.

## 6. Multiple Rows Within One Aggregate: Protect with Transactions and Ordered Locks

A money transfer is the classic example. One transaction must debit the source account and credit the destination account. Both changes must commit or roll back together.

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - :amount
WHERE account_id = :source_id
  AND balance >= :amount;

-- If exactly one row is not updated, abort the transaction.

UPDATE accounts
SET balance = balance + :amount
WHERE account_id = :destination_id;

COMMIT;
~~~

If the credit step fails, the transaction rolls back the debit step. CHECK balance >= 0 continues to protect each individual row.

When multiple transactions transfer money in opposite directions, lock ordering can cause deadlocks:

~~~text
A: locks account 10, then requests 20
B: locks account 20, then requests 10
~~~

A common convention is locking accounts in ascending ID order regardless of transfer direction. Both code paths access the same set of accounts in the same order:

~~~text
Transaction A: account 10 -> account 20
Transaction B: account 10 -> account 20
~~~

One transaction may wait on the first account, but wait cycles caused by reversed ordering are eliminated for that resource set.

When using separate UPDATE statements, the execution plan and DBMS still determine internal lock acquisition order within a statement. When explicit ordering must be guaranteed, lock the rows in a consistent order using locking reads inside the transaction before updating. Test against the exact DBMS and indexes.

### Cross-Table Invariants Must Commit Together

Account rows and transfer ledger rows should be updated in the same transaction:

~~~sql
BEGIN;

-- Conditional debit on source.
-- Credit on destination.
-- Insert transfer record and ledger entries.

COMMIT;
~~~

Do not commit each repository separately. If balances changed without corresponding ledger records, the system cannot reconcile accurately.

## 7. Multiple Rows by Predicate: Risk of Write Skew

An invariant can depend on the set of rows matching a predicate, rather than just a single specific row.

On-call schedule example: every shift must have at least one employee on call.

Initial data:

| Employee | On call |
|---|---|
| An | Yes |
| Binh | Yes |

Two transactions run concurrently:

~~~text
A reads: 2 people are on call
B reads: 2 people are on call

A turns off An's on-call status
B turns off Binh's on-call status

A commits
B commits
~~~

A and B modify two different rows. If each transaction checks only the snapshot it read, both can see the condition "another person remains" as true. The final result is nobody on call.

This is write skew. Locking only the row each transaction intends to modify may be insufficient, because the two transactions modify different rows.

### Why Is SELECT COUNT Followed by UPDATE Insufficient?

~~~sql
SELECT COUNT(*)
FROM on_call_roster
WHERE shift_id = :shift_id
  AND is_on_call = TRUE;
~~~

Then the application checks that count is greater than 1 and turns off one person. Two transactions can both count 2 before writing. Each transaction modifies a different row and does not create a write-write conflict.

This invariant belongs to the scope of the entire shift. The protection mechanism must coordinate all operations that modify the roster within that shift's scope.

## 8. Guard Row: Creating a Synchronization Point for Multi-Row Invariants

A straightforward approach is having one row represent the invariant's scope, such as one row per shift. Every transaction modifying the roster must lock that row before reading or writing the employee list.

~~~sql
CREATE TABLE shift_guards (
    shift_id BIGINT PRIMARY KEY
);
~~~

With PostgreSQL:

~~~sql
BEGIN;

SELECT shift_id
FROM shift_guards
WHERE shift_id = :shift_id
FOR UPDATE;

SELECT COUNT(*)
FROM on_call_roster
WHERE shift_id = :shift_id
  AND is_on_call = TRUE;

-- Verify we are not turning off the last person.
-- Update roster.

COMMIT;
~~~

With SQL Server, you can use UPDLOCK/HOLDLOCK on the guard row inside the transaction:

~~~sql
BEGIN TRANSACTION;

SELECT ShiftId
FROM dbo.ShiftGuards WITH (UPDLOCK, HOLDLOCK)
WHERE ShiftId = @ShiftId;

-- Count on-call staff, check invariant, and update.

COMMIT TRANSACTION;
~~~

A second transaction for the same shift must wait on the guard row. After the first transaction commits, the second reads the new state and decides based on current data.

### A Guard Row Only Works If All Writers Follow It

If an admin script or batch job updates the roster without locking the guard row, it can break the invariant. This protocol must be enforced across every write path: APIs, workers, imports, admin tools, and data migrations.

You can encapsulate the operation in a stored procedure or shared application service, restrict direct table write permissions, and add auditing to reduce the risk of bypassing the protocol.

A guard row is an intentional serialization point. It reduces concurrency within the same shift, while different shifts use different guard rows and continue running in parallel.

## 9. SERIALIZABLE: Protecting Predicates with Isolation

Another approach is using SERIALIZABLE isolation for transactions whose invariants depend on a set of rows.

PostgreSQL:

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*)
FROM on_call_roster
WHERE shift_id = :shift_id
  AND is_on_call = TRUE;

-- Check and update roster.

COMMIT;
~~~

PostgreSQL uses Serializable Snapshot Isolation (SSI) to detect dangerous dependency structures. A transaction may be aborted with SQLSTATE 40001 and must retry the entire transaction.

SQL Server SERIALIZABLE can use key-range locks to protect predicates according to the access path and indexes. MySQL InnoDB uses locking/gap/next-key behavior depending on the query and isolation level. Do not assume all DBMSs implement SERIALIZABLE in the same way.

### Retry Is Part of the Design

If the DBMS rejects a transaction due to a serialization conflict, the application must:

1. Roll back the failed transaction.
2. Start a new transaction.
3. Re-read the data.
4. Recalculate the business decision.
5. Re-execute the entire use case if still valid.
6. Stop when the retry budget is exhausted or a non-retryable error occurs.

Do not retry only the final UPDATE statement, because earlier SELECTs and decisions came from a stale snapshot.

### Guard Row or SERIALIZABLE?

| Criterion | Guard row | SERIALIZABLE |
|---|---|---|
| Synchronization scope | A key representing the aggregate | Predicates and dependent reads/writes per DBMS |
| Coordination method | Explicit lock on the guard row | Isolation engine detects/locks conflicts |
| Scalability | Can partition guards by tenant/shift/resource | Depends on indexes, workload, and DBMS |
| Contention | Transactions sharing a guard queue up | May wait or abort for retry |
| Code requirement | Every writer must lock the guard | Transactions must retry serialization failures |
| Observability | Guard rows and locks are directly visible | Requires understanding serialization/dependency behavior |

A guard row fits well when there is a clear business scope and every writer can follow the protocol. SERIALIZABLE fits well when complex predicates must be protected and the DBMS provides reliable semantics for that workload. Both can be combined when needed, provided you understand which lock protects which condition.

## 10. Total Allocation Must Not Exceed Budget Invariant

Suppose a project has a budget of 100. Multiple requests allocate funds to different line items. The invariant is that total allocations do not exceed 100.

A naive approach:

~~~sql
SELECT SUM(amount)
FROM allocations
WHERE project_id = :project_id;

-- If sum + new_amount <= budget then INSERT.
~~~

Two transactions can both read a sum of 80. A adds 15 and B adds 15. Both see 95 <= 100 and both commit; the final total is 110.

This is a multi-row invariant, even though each transaction inserts into a different allocation row.

### Using a Guard Row per Project

~~~sql
CREATE TABLE project_budgets (
    project_id BIGINT PRIMARY KEY,
    budget DECIMAL(19, 2) NOT NULL,
    allocated DECIMAL(19, 2) NOT NULL,
    CONSTRAINT ck_project_allocated
        CHECK (allocated >= 0 AND allocated <= budget)
);
~~~

Inside the allocation creation transaction:

~~~sql
BEGIN;

UPDATE project_budgets
SET allocated = allocated + :amount
WHERE project_id = :project_id
  AND allocated + :amount <= budget;

-- If one row is not updated, reject the allocation.

INSERT INTO allocations (project_id, amount)
VALUES (:project_id, :amount);

COMMIT;
~~~

The `project_budgets` row acts as the synchronization point for total budget. The conditional UPDATE enforces the limit and locks the project row for the duration of the transaction. INSERT into `allocations` must be in the same transaction so the counter and allocation details do not diverge.

This is a form of materialized aggregate: `allocated` is stored upfront for fast decisions. Ensure every path that creates, edits, or cancels an allocation updates `allocated` in the same transaction. Add periodic reconciliation between `allocated` and `SUM(amount)` from the detail table.

### Remodeling Data to Simplify Invariants

If the business frequently checks a sum, an aggregate row can make the invariant much easier to protect than scanning and locking batches of rows. In return, the aggregate row can become a hotspot. Scope it by project/tenant/resource if business rules allow.

Do not arbitrarily shard totals if an exact global cap is required. If multiple shards accept allocations independently without pre-allocated quotas, the total can exceed the budget.

## 11. No Overlapping Time Intervals Invariant

Meeting room booking example: the same room must not have two ACTIVE bookings with overlapping time intervals.

This condition is not just UNIQUE on `room_id`, because one room can have multiple bookings at different times.

### PostgreSQL: Exclusion Constraint

PostgreSQL can use range types and exclusion constraints:

~~~sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE room_bookings (
    booking_id BIGINT PRIMARY KEY,
    room_id BIGINT NOT NULL,
    during TSTZRANGE NOT NULL,
    status VARCHAR(20) NOT NULL
);

ALTER TABLE room_bookings
ADD CONSTRAINT ex_room_booking_no_overlap
EXCLUDE USING gist (
    room_id WITH =,
    during WITH &&
)
WHERE (status = 'ACTIVE');
~~~

This constraint rejects two ACTIVE rows with the same `room_id` and intersecting time ranges. The check lives in the database and coordinates concurrent transactions.

Define open/closed interval endpoints clearly. For example, use half-open intervals `[start, end)` so bookings from 10:00–11:00 and 11:00–12:00 are not considered overlapping.

### SQL Server or DBMSs Without Equivalent Exclusion Constraints

You can use a SERIALIZABLE transaction or range locking with a suitable index:

~~~sql
BEGIN TRANSACTION;

SELECT BookingId
FROM dbo.RoomBookings WITH (UPDLOCK, HOLDLOCK)
WHERE RoomId = @RoomId
  AND Status = 'ACTIVE'
  AND StartAt < @NewEnd
  AND EndAt > @NewStart;

IF @@ROWCOUNT = 0
BEGIN
    INSERT INTO dbo.RoomBookings
        (BookingId, RoomId, StartAt, EndAt, Status)
    VALUES
        (@BookingId, @RoomId, @NewStart, @NewEnd, 'ACTIVE');
END
ELSE
BEGIN
    ROLLBACK TRANSACTION;
    THROW 50002, 'Room is already booked for this interval', 1;
END;

COMMIT TRANSACTION;
~~~

This is an illustrative pattern. Range protection depends on indexes, execution plans, and DBMS lock semantics. Without an appropriate index, locks can be overly broad and expensive. When two transactions concurrently look for an empty slot, test with two sessions on the exact target engine.

If the DBMS cannot protect the predicate clearly enough, use a guard row per `room_id`: all booking operations for the same room lock the guard row before checking overlap and executing INSERT. A UNIQUE constraint alone cannot express arbitrary interval overlap conditions in every DBMS.

## 12. Cross-Table Invariants: Use Foreign Keys and Transactions

An order must reference a valid customer. This is a cross-table reference, and databases provide a direct mechanism for it: a foreign key.

~~~sql
ALTER TABLE orders
ADD CONSTRAINT fk_orders_customer
FOREIGN KEY (customer_id)
REFERENCES customers(customer_id);
~~~

When creating an order and its line items, use a transaction so mandatory steps commit together:

~~~sql
BEGIN;

INSERT INTO orders (order_id, customer_id, status)
VALUES (:order_id, :customer_id, 'NEW');

INSERT INTO order_lines (order_id, product_id, quantity)
VALUES
    (:order_id, :product_a, :quantity_a),
    (:order_id, :product_b, :quantity_b);

COMMIT;
~~~

Foreign keys protect referential integrity. Transactions prevent an order from being partially committed. The two mechanisms complement each other.

### Not All Cross-Table Invariants Can Be Solved by FKs

An FK ensures child rows reference a parent row, but it does not automatically ensure:

- The sum of order line quantities equals `order.total`.
- Total payments do not exceed order amount.
- Each order has at most one successful payment.
- Total reservations do not exceed capacity.

For each condition, choose UNIQUE, CHECK on an aggregate row, atomic updates, guard rows, SERIALIZABLE, or an appropriate data model.

## 13. Protecting Multiple Resources by Tenant or Partition

The scope of an invariant may be per tenant rather than system-wide.

For example, each tenant has a quota of 10,000 requests per day. Use a counter row keyed by `(tenant_id, quota_date)` with a conditional UPDATE:

~~~sql
UPDATE tenant_daily_quotas
SET used = used + :cost
WHERE tenant_id = :tenant_id
  AND quota_date = :quota_date
  AND used + :cost <= quota_limit;
~~~

A single tenant can become a hotspot if all requests update the same row. However, different tenants have different rows and can be processed in parallel.

When partitioning scope, identify the composite key that accurately reflects the invariant:

- Tenant + date.
- Warehouse + product.
- Room + date or room guard.
- Project + budget period.
- Account ID.
- Shift ID.

If the quota is system-wide, you cannot simply split counters per worker and sum later while still promising never to exceed the quota. You can pre-allocate sub-quotas to each worker/partition and ensure the sum of allocated quotas never exceeds the global limit.

## 14. Using Constraints, Locks, and Isolation Together

These mechanisms are not mutually exclusive. Combining multiple layers is often necessary:

| Layer | Role | Example |
|---|---|---|
| Schema constraint | Reject invalid states | PK, UNIQUE, CHECK, FK |
| Atomic statement | Combine check and change into one operation | Conditional UPDATE on quantity |
| Optimistic concurrency | Detect data changed since read | Version column / rowversion |
| Pessimistic lock | Serialize writers on a defined resource | FOR UPDATE, UPDLOCK |
| Guard row | Represent a multi-row invariant scope | One guard per shift/project |
| Isolation level | Coordinate or detect transaction dependencies | SERIALIZABLE, SNAPSHOT |
| Transaction boundary | Keep multiple changes committing together | Order + lines + inventory |
| Idempotency | Prevent duplicate requests/messages from repeating effects | Unique operation key, inbox |

Example of reserving inventory:

- Conditional UPDATE decides whether stock is sufficient.
- CHECK protects non-negative quantity.
- Transaction writes the reservation together with the inventory update.
- UNIQUE(operation_id) prevents request retries from creating duplicate reservations.
- Outbox writes the fulfillment request event in the same transaction if publishing is needed.

Each layer has a specific responsibility. Do not add locks merely to replace a constraint that the database can enforce directly.

## 15. Choosing Between Pessimistic Locking and Optimistic Concurrency

| Question | Pessimistic locking | Optimistic concurrency |
|---|---|---|
| When is a conflict detected? | Before or during lock acquisition | When UPDATE/COMMIT checks the version |
| Behavior under contention | Transactions wait for locks | One transaction may be rejected |
| Suitable when | Frequent conflicts, short critical sections | Rare conflicts, read-heavy, write-light |
| Primary cost | Lock waits, deadlocks, holding connections | Retries/reloads and conflict handling |
| Risk | Transactions holding locks too long | Blind client retries causing overwrites |
| Needs constraints? | Yes | Yes |

No single option is best for every system. Measure conflict rates, transaction duration, and business sensitivity. For user-edited data, optimistic locking is usually appropriate. For a hot quota row requiring an immediate decision, an atomic UPDATE or pessimistic lock may fit better.

## 16. Choosing a Guard Row vs. Locking All Relevant Rows Directly

When an invariant depends on multiple rows, there are two common strategies.

**Lock the relevant rows directly** when the set of rows is known in advance and can be locked in a consistent order. For example, transferring money between two specific accounts.

**Lock a guard row** when the invariant belongs to a group or predicate whose membership changes over time. For example, "at least one person remains on call in the shift" or "total project allocations do not exceed budget".

A guard row simplifies synchronization scope, but creates a serialization point for all writers in the same group. Partition guards by business scope where possible, without splitting finer than the invariant permits.

### Comparison Examples

| Invariant | Direct locking | Guard row |
|---|---|---|
| Money transfer between two accounts | Lock both accounts in ascending ID order | No separate guard needed since the two accounts are the primary resources |
| Do not turn off the last on-call person | Hard to know which row will be last if locking only the modified person | One guard per shift |
| Total project allocation within budget | Must lock/serialize a broad set of allocations | One budget row per project |
| Non-overlapping bookings per room | Range lock via index if DBMS supports it | One guard per room |

If using a guard row, ensure the guard row exists. If there is no row to lock, two transactions may both lock nothing and proceed. Create the guard before allowing writes, or use an upsert/insert with a constraint to guarantee a single unique guard row.

## 17. When to Use SERIALIZABLE?

Use SERIALIZABLE when logic requires results equivalent to running transactions serially and simpler mechanisms are insufficient to protect the predicate or invariant.

Examples:

- Checking that no overlapping booking exists before executing INSERT.
- Counting reservations before accepting a new reservation.
- Checking a total limit across multiple rows.
- Reading a set of rows and updating different rows based on the read result.

However, SERIALIZABLE has costs:

- Can increase lock waits or transaction aborts.
- May require indexes to keep range locks reasonable.
- Requires retrying the entire transaction when the DBMS reports a serialization failure.
- Long transactions increase conflict probability.
- Exact behavior and errors vary across DBMSs.

Raise the isolation level only for the scope that needs it if your framework/DBMS supports it. Do not use application-wide SERIALIZABLE as a substitute for defining invariants.

## 18. When Should You Remodel the Data?

Sometimes an invariant is hard to protect because state is scattered across too many rows or tables. You can remodel the data to turn a complex condition into an atomic operation on a single row.

For example, instead of scanning all reservations on every booking to count remaining seats, store `capacity` and `reserved_count` on the event row. A conditional UPDATE increments `reserved_count` if seats remain, and then INSERTs the reservation in the same transaction.

Similarly, project budgets can store an aggregated `allocated` column on the project row. Every allocation updates that row before creating the detail row.

This is intentional denormalization. It requires:

- A clear source of truth.
- Every write path updating the aggregate in the same transaction.
- A CHECK constraint on the aggregate row.
- A unique key for operations to prevent duplicates.
- A reconciliation job or a way to rebuild from detail data.
- Hotspot monitoring if an aggregate row has many writers.

Do not add derived counters without a plan to keep them synchronized and recover them.

## 19. Protecting Invariants with Triggers or Multiple Writer Services

A database constraint applies to every writer. However, a protocol living only in application code—such as "always lock the guard row before updating"—can be bypassed by:

- A legacy service.
- Batch imports.
- Another stored procedure.
- Admin scripts.
- Migrations or data repair jobs.

Map out all writers for each table/aggregate and choose the right enforcement point.

Options:

- Restrict direct write privileges and allow writes only through stored procedures.
- Use a shared application service/repository as the single entry point.
- Use constraints to protect conditions expressible in the schema.
- Use triggers only when trigger semantics and locking are well understood and covered by concurrency tests.
- Add auditing to detect writes bypassing the protocol.

A trigger does not automatically make a multi-row aggregate query safe. If a trigger runs COUNT and checks the result, it can still hit race conditions unless proper locking or isolation is used.

## 20. Retries Must Match the Protection Mechanism

When a transaction is rejected or aborted due to conflict, retry behavior must match the error type.

| Outcome | How to handle |
|---|---|
| UNIQUE violation | Usually an existing business conflict; return an appropriate result, do not blindly retry |
| CHECK/FK violation | Invalid data or logic; fix input/logic |
| Optimistic version conflict | Re-read and ask to merge or recalculate |
| Deadlock victim | Can retry the entire transaction with backoff/jitter if the operation is idempotent |
| Serialization failure | Roll back and re-run the entire transaction on a fresh snapshot |
| Lock timeout | Analyze the blocker; bounded retry if business rules permit |
| Insufficient inventory/quota | Business rejection result, do not retry continuously |
| Duplicate message | Deduplicate via event ID/inbox |

Do not retry every SQLException. A constraint violation is usually a business signal to handle; retrying with the same data will not make it disappear. Retry the entire transaction whenever earlier read decisions may have become stale.

## 21. Mechanism Selection Matrix by Invariant Scope

| Invariant scope | Example | Preferred mechanism | Additional protection layer |
|---|---|---|---|
| Single row, uniqueness | account_id, email | PRIMARY KEY / UNIQUE | Handle unique violation |
| Single row, value domain | balance >= 0 | CHECK + atomic UPDATE | Validation |
| Single row, multiple writers inc/dec | inventory, quota | Conditional atomic UPDATE | CHECK, transaction |
| Single row, read-then-edit | Document version | Optimistic version check | Conflict response |
| Single row, critical section | Claim job | Pessimistic lock/atomic status update | Lease, claim token |
| Two or a few known rows | Transfer between two accounts | Single transaction + ordered locking | CHECK, ledger |
| Multiple rows per aggregate | Shift, project budget | Guard row or aggregate row | CHECK, audit/reconciliation |
| Predicate/range | No overlapping bookings | Exclusion constraint or SERIALIZABLE/range lock | Index, UNIQUE if applicable |
| Multiple tables in one use case | Order + lines + inventory | Transaction boundary | FK, CHECK, UNIQUE, outbox |
| Multiple services/databases | Order → inventory → payment | Saga and local transactions | Outbox, idempotency |

## 22. Synthesis Exercises: Choose Mechanisms and Explain Trade-Offs

For each scenario, identify the invariant scope, where two transactions can conflict, the protection mechanism, and how to test it.

### Exercise 1 — Unique Username per Tenant

Two requests concurrently create the same username within one tenant.

**Mechanism hint:** UNIQUE(tenant_id, username). Do not rely on SELECT COUNT before INSERT. Test two connections executing INSERT concurrently and verify only one transaction commits.

### Exercise 2 — Non-Negative Inventory

Two requests concurrently attempt to buy quantities exceeding total available stock.

**Mechanism hint:** Conditional UPDATE on the inventory row, CHECK quantity >= 0, and insert reservation in the same transaction. Verify total reservations after multiple concurrent requests.

### Exercise 3 — Concurrent Document Editing

Two users open the same document, each edits it, and then saves.

**Mechanism hint:** version column/rowversion and conditional UPDATE matching the read version. The second request receives a conflict and must re-read or merge.

### Exercise 4 — Money Transfer Between Two Accounts

Two transfers run in opposite directions between the same pair of accounts.

**Mechanism hint:** one transaction for debit, credit, and ledger; check balance using conditional UPDATE; lock accounts in consistent ID order to reduce deadlocks. Verify total balance and ledger after stress testing.

### Exercise 5 — Every Shift Must Have at Least One On-Call Person

Two transactions concurrently turn off two different people.

**Mechanism hint:** guard row per shift or SERIALIZABLE with appropriate semantics. Test write skew using two sessions both reading the roster before writing.

### Exercise 6 — Total Allocations Within Budget

Two requests create allocations on two different detail rows.

**Mechanism hint:** budget/aggregate row with conditional UPDATE and detail INSERT in the same transaction; or SERIALIZABLE if checking SUM directly. Reconcile the aggregate against SUM of details.

### Exercise 7 — No Overlapping Bookings

Two requests book the same room for two intersecting time intervals.

**Mechanism hint:** exclusion constraint if the DBMS supports it; otherwise SERIALIZABLE/range lock or a guard row per room. Test two requests both checking availability before INSERT.

### Exercise 8 — One Message Creates Only One Payment Attempt

The broker delivers the same event multiple times or two consumers receive it simultaneously.

**Mechanism hint:** UNIQUE idempotency key/event ID, writing inbox and payment attempt in the same transaction; provider side effects use their own idempotency key. Test redelivery and crash windows.

### How to Present Your Solution

For each exercise, document:

1. The invariant in one precise sentence.
2. The scope of rows/aggregates/predicates to protect.
3. What could two transactions read or write concurrently?
4. Which constraint can express the condition?
5. If locking is needed, which resource is locked and for how long?
6. What isolation level or retry behavior is required?
7. Which writers must follow the protocol?
8. Which two-session test proves the mechanism works?
9. Which metrics indicate contention as load increases?
10. How to reconcile if data has already diverged.

## 23. Process for Choosing Mechanisms from Simple to Multi-Row

1. **Write the invariant**: state the condition in words and formulas if applicable.
2. **Determine scope**: single row, known set of rows, aggregate, predicate/range, or multiple services.
3. **Look for direct constraints**: PK, UNIQUE, CHECK, FK, or exclusion constraint.
4. **Prefer atomic DML**: combine check and update in a single statement when possible.
5. **Choose concurrency control**: optimistic version, row lock, guard row, or SERIALIZABLE.
6. **Define transaction boundaries**: which changes must commit/roll back together?
7. **List every writer**: APIs, workers, batch jobs, admin tools, imports, and scripts.
8. **Define conflict behavior**: wait, reject, reload, or retry the entire transaction?
9. **Test concurrent schedules**: use two independent connections and synchronization points.
10. **Verify final constraints and invariants**: read using a fresh connection after transactions finish.
11. **Measure trade-offs**: lock waits, deadlocks, aborts, retries, latency, and throughput.
12. **Prepare recovery**: auditing, reconciliation, aggregate rebuilds, and idempotency.

## 24. Common Mistakes

### Using Application Validation as the Only Protection Layer

Two requests can both pass validation based on the same stale state. You need constraints or atomic operations in the database.

### Using SELECT-then-INSERT to Enforce Uniqueness

Two transactions can both observe that the value does not exist yet. Use a UNIQUE constraint and handle the conflict.

### Using CHECK for Multi-Row Aggregate Conditions

CHECK normally protects only expressions on the current row. Use a guard/aggregate row, exclusion constraint, or appropriate isolation.

### Locking Each Row While Forgetting the Predicate

Two transactions modifying two different rows can still break an aggregate invariant. Use range locks, a guard row, or SERIALIZABLE.

### Using SERIALIZABLE Without Retries

The DBMS may reject transactions to preserve serializability. Without handling serialization failures, requests simply turn into user-facing errors.

### Having a Guard Row That One Writer Ignores

A batch job or direct write script can break the invariant. Every write path must follow the same protocol or be protected by constraints.

### Denormalizing Aggregates Without Reconciliation

Stored counters can drift from detail data if one write path forgets to update them. Use shared transactions, auditing, and a rebuild procedure.

### Measuring Only Performance While Forgetting Correctness

A mechanism with fewer locks is not necessarily correct. Always verify invariants after concurrency tests and failure paths.

## 25. Checklist for Verifying Protection Mechanisms

- [ ] The invariant is clearly written with a specific scope.
- [ ] All relevant tables/rows/predicates have been identified.
- [ ] Direct constraints are chosen wherever the schema can express the condition.
- [ ] Critical checks and updates are executed atomically.
- [ ] Transaction boundaries cover all changes that must commit together.
- [ ] Locks/guards are acquired before reading data used for decisions.
- [ ] Every writer follows the same protocol.
- [ ] Retries properly handle unique conflicts, deadlocks, and serialization failures.
- [ ] Two-session tests exist reproducing the race condition.
- [ ] Rollback and duplicate operation/message tests exist.
- [ ] Final state is verified using a fresh connection.
- [ ] Metrics exist for lock waits, deadlocks, retries, aborts, and latency.
- [ ] A reconciliation/rebuild mechanism exists if derived data drifts.

Protection mechanisms should match the exact scope of the invariant. Single-row conditions are usually best protected by constraints and atomic UPDATEs. Read-then-modify workflows may need optimistic versioning or pessimistic locks. Multi-row invariants require synchronizing the entire relevant scope using guard rows, SERIALIZABLE, range constraints, or an appropriate aggregate model. Ultimately, every write path must follow the same protocol and be verified using two-session schedules; a design is only correct when the data preserves its invariants across commits, rollbacks, retries, and real-world concurrency.
