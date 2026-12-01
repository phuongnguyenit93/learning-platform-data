# Writing Data Invariants Before Choosing a Concurrency Mechanism

When multiple transactions modify data concurrently, the first important question is not whether to use row locks, which isolation level to choose, or optimistic concurrency control (OCC). The first question is: **what data states are allowed to exist after a transaction completes?** That rule is called a **business invariant**.

An invariant describes a condition that must always hold for the committed state of the system. For example: each email belongs to only one account; inventory quantity is non-negative; a room cannot have two overlapping bookings; or there is always at least one doctor on call. Only after writing out the invariant clearly do we know which data a transaction needs to read and modify, which operations may conflict, and what scope the DBMS must protect.

If you choose a concurrency mechanism before understanding the invariant, the system can easily lock the wrong row while the actual rule spans multiple rows, multiple tables, or an entire range of values. A lock may force transactions to wait on each other and still fail to protect the rule; conversely, a data constraint can solve the problem completely without complex application-level locking.

## 1. An Invariant Is a Condition on Committed State

Let the database state at a given point in time be `S`. An invariant can be described by a predicate `I(S)`, where:

- `I(S) = true`: the state satisfies the business rule.
- `I(S) = false`: the state violates the rule and must not be allowed to commit.

Examples:

| Business Rule | How to Express the Invariant |
|---|---|
| Each SKU has only one product within a tenant | No two `Product` rows exist with the same `(tenant_id, sku)` |
| Non-negative inventory | For every product/warehouse, `quantity >= 0` |
| A room cannot have two overlapping bookings | Booking time intervals for the same room do not intersect |
| Always at least one doctor on call | The total number of doctors with `on_call = true` is always greater than or equal to 1 |
| Credit limit is not exceeded | The customer's total outstanding credit-limit debt does not exceed `credit_limit` |
| An order is paid only once | Each `order_id` has at most one successful payment transaction per business identifier |

An invariant applies to the accepted state; it does not necessarily require every intermediate step inside a transaction to satisfy the condition. A transaction may temporarily pass through intermediate states and then restore the condition before committing. For some constraints, the DBMS supports deferred checking until the end of the transaction; for others, statements must be ordered so that no individual step violates the rule.

### Invariants Are Different from UI Validation

Hiding the “Book” button when a room is already scheduled does not protect the data. Two users can open the page while the room is still available and submit requests nearly simultaneously. UI checks only improve user experience; invariants must be enforced wherever all write paths pass through—typically the database or a single write service with a proper concurrency mechanism.

Similarly, the following code does not guarantee uniqueness on its own:

```java
if (!repository.existsByEmail(email)) {
    repository.save(new User(email));
}
```

Two requests can both receive `false` from `existsByEmail` before either request writes data. The database still needs a unique constraint on email; the application can translate a duplicate-key error into an appropriate business response.

## 2. Write Invariants Specifically Enough to Be Verifiable

A statement like “cannot sell more than available stock” is not specific enough to design a concurrency mechanism. You need to specify:

1. **Subject:** which product, warehouse, customer, account, room, or tenant does the invariant apply to?
2. **Scope:** a single row, a group of rows, a table, a time interval, or an aggregate across multiple sources?
3. **Timing:** must the condition hold after each statement, at commit time, or after an asynchronous workflow?
4. **Included states:** which states count toward the total? For example, does a `CANCELLED` booking occupy a room?
5. **Quantification:** is the condition equality, greater-than, non-negative, at most one, or non-overlapping intervals?
6. **Exceptions:** is any administrative role or compensating process allowed to break the rule?
7. **Source of truth:** which data is canonical when caches, read replicas, or external systems exist?

For example, let us make the room booking rule concrete:

> For the same `room_id`, two bookings with status `PENDING` or `CONFIRMED` must not have intersecting stay intervals. A `CANCELLED` booking does not occupy the room.

Define the stay interval as `[check_in, check_out)`, meaning inclusive of check-in time and exclusive of check-out time. As a result, booking A checking out at 11:00 and booking B checking in at 11:00 are not considered overlapping. Without defining interval boundaries, different development teams may implement different checks.

### Expressing Invariants as Conditions or Formulas

Some invariants can be written as expressions:

```text
UNIQUE(tenant_id, sku)

quantity(warehouse, product) >= 0

COUNT(active_doctors) >= 1

SUM(open_debt(customer)) <= credit_limit(customer)

No two bookings B1, B2 exist such that:
  B1.room_id = B2.room_id
  AND both B1 and B2 occupy the room
  AND B1.check_in < B2.check_out
  AND B2.check_in < B1.check_out
```

Formal expressions help identify whether an invariant concerns a single value, a set of rows, or a relationship across multiple rows. This is a key step in deciding whether a constraint can be used directly or whether transactions must be coordinated.

## 3. Classifying Invariant Scope

The scope of an invariant determines which tools can enforce it.

| Scope | Example | Typically Suitable Mechanism |
|---|---|---|
| Single row | `quantity >= 0`, `price >= 0` | `CHECK`, `NOT NULL`, data types, atomic UPDATE |
| Unique key | An email or SKU appears only once | `PRIMARY KEY`, `UNIQUE` |
| Relationship between two tables | Every `order.customer_id` must reference an existing customer | `FOREIGN KEY` |
| Multiple rows in the same group | Total stock, number of on-call doctors, credit limit | Aggregate/guard row, transaction, isolation, locking, or model redesign |
| Value/time range | Non-overlapping bookings, no two active rules for the same range | Exclusion/range constraint if supported, or appropriate serialization mechanism |
| Multiple tables or multiple systems | Order and payment must stay synchronized | Single-DB transaction; workflow/outbox/saga across multiple systems |

Not every invariant can be expressed with a `CHECK` constraint. In standard SQL, `CHECK` evaluates an expression on the current row; it is not a general-purpose tool for running `COUNT(*)` or `SUM(...)` queries across other rows. Using triggers or stored procedures also does not automatically eliminate race conditions if the internal logic lacks proper locking or isolation.

## 4. Prefer Constraints When the DBMS Can Enforce Them Directly

A constraint is a guardrail enforced by the DBMS for every write path into a table, including applications, batch jobs, admin scripts, or other services. If an invariant can be expressed as a constraint, that is usually the clearest and most reliable mechanism.

### 4.1. CHECK for Single-Row Conditions

Example for non-negative quantity and price:

```sql
CREATE TABLE ProductStock (
    product_id BIGINT NOT NULL,
    warehouse_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT ck_stock_nonnegative CHECK (quantity >= 0),
    PRIMARY KEY (product_id, warehouse_id)
);
```

This constraint prevents any statement from writing a negative value, regardless of which application issues it. However, it does not prevent overselling on its own if a statement computes the wrong value and writes an incorrect positive number. The rule “never subtract more than the current quantity” must be enforced right inside the update operation.

### 4.2. UNIQUE for Uniqueness

```sql
CREATE TABLE AppUser (
    user_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    email VARCHAR(255) NOT NULL,
    CONSTRAINT uq_user_tenant_email UNIQUE (tenant_id, email)
);
```

If two transactions attempt to create the same email for a tenant simultaneously, the unique constraint determines that one operation succeeds and the other receives a conflict. The application can catch the unique violation error and return an “email is already in use” message. There is no need to lock the entire table just to check for duplicate emails.

### 4.3. FOREIGN KEY for Referential Integrity

```sql
ALTER TABLE Orders
ADD CONSTRAINT fk_order_customer
FOREIGN KEY (customer_id)
REFERENCES Customer(customer_id);
```

A foreign key protects the existence relationship between child and parent rows. It also participates in the DBMS's locking/concurrency behavior when inserting, deleting, or updating referenced keys. If a customer is deleted while a new order is being created, the DBMS coordinates based on the constraint and the `ON DELETE` policy.

### 4.4. Range and Interval Constraints

Some DBMSs provide stronger constraints for relationships across rows. PostgreSQL supports exclusion constraints, often combined with range types and the overlap operator `&&`, to prevent two active bookings for the same room from having intersecting intervals:

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE room_booking (
    booking_id BIGINT PRIMARY KEY,
    room_id BIGINT NOT NULL,
    stay_period TSRANGE NOT NULL,
    status TEXT NOT NULL,
    EXCLUDE USING gist (
        room_id WITH =,
        stay_period WITH &&
    ) WHERE (status IN ('PENDING', 'CONFIRMED'))
);
```

This is a PostgreSQL-specific example; `btree_gist` provides the operator class needed for equality comparisons on `room_id` in GiST. `TSRANGE` can represent a time interval with chosen boundary semantics. This syntax and data type cannot be used as-is on MySQL or SQL Server.

When the DBMS lacks an equivalent constraint, you must decide how to protect the range: lock a representative row for the room, use `SERIALIZABLE` isolation with an appropriate predicate, or model the booking schedule as discrete slots with a unique key. Simply running a `SELECT` to check for overlap followed by an `INSERT` is insufficient when two requests can both pass the check before writing.

## 5. Use Atomic DML When the Invariant Can Be Checked Directly on the Row

Some rules do not require reading first and updating afterward. You can embed the condition directly into the write statement so the DBMS checks and modifies the row in a single atomic operation.

Example of selling a product from inventory:

```sql
UPDATE ProductStock
SET quantity = quantity - :requested
WHERE product_id = :productId
  AND warehouse_id = :warehouseId
  AND :requested > 0
  AND quantity >= :requested;
```

After executing the statement, the application checks the affected row count:

- `1`: inventory was deducted successfully.
- `0`: no matching row exists, or current stock is insufficient; distinguish between these cases as required by business logic.

Because the `quantity >= :requested` check and the subtraction are in the same `UPDATE` statement, two transactions cannot both rely on a stale read and drive inventory negative. The DBMS serializes concurrent updates on that row.

Do not split this into two unprotected steps:

```sql
SELECT quantity
FROM ProductStock
WHERE product_id = :productId
  AND warehouse_id = :warehouseId;

-- Application checks quantity >= requested and then runs UPDATE.
```

Between `SELECT` and `UPDATE`, another transaction can deduct stock. If you need to display the current quantity to the user, you can still read it beforehand for display; however, the final decision must be re-checked inside the atomic write statement.

### Conditional Updates with a Version Column

If the invariant is “accept the update only if the data has not changed since the user read it,” you can use a version column:

```sql
UPDATE Customer
SET address = :newAddress,
    version = version + 1
WHERE customer_id = :customerId
  AND version = :expectedVersion;
```

If the affected row count is 0, the application knows the version has changed or the record no longer exists. This is an optimistic concurrency check. It protects against concurrent updates on the checked row; it does not automatically protect multi-row aggregate invariants such as “at least one doctor on call.”

## 6. When an Invariant Depends on Multiple Rows: Identify the Coordination Point

Multi-row invariants are harder because each transaction may read a set of rows and then write to different rows. If only the rows updated by each transaction are locked, two transactions can still both pass validation against a stale snapshot.

Example invariant: there is always at least one doctor on call.

| doctor_id | on_call |
|---:|---|
| 1 | TRUE |
| 2 | TRUE |

Two transactions run concurrently:

1. A counts two doctors on call, then turns off `on_call` for doctor 1.
2. B also counts two doctors on call, then turns off `on_call` for doctor 2.
3. A and B update different rows, so row locks on the two written rows do not necessarily conflict.
4. Both commit and the invariant is broken.

This is a form of write skew. To protect the rule, coordination is needed over a broader scope than the individually written rows.

### 6.1. Using SERIALIZABLE

The `SERIALIZABLE` isolation level requires the DBMS to guarantee that transaction outcomes are equivalent to a valid serial execution order. Depending on the product, the DBMS may use predicate/range locks, dependency tracking, or other mechanisms.

Pseudocode:

```text
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE

count doctors currently on call
if count after turning off the current doctor < 1:
    reject change
update doctor status

COMMIT
```

If two transactions create a write skew cycle, the DBMS may block one transaction or abort one with a serialization error. The application must handle that error and may retry the entire transaction after reading the new state.

The exact naming and implementation of `SERIALIZABLE` vary. PostgreSQL uses Serializable Snapshot Isolation (SSI) to track dangerous dependencies and may raise `serialization_failure`; SQL Server uses locking/range-lock behavior at this isolation level. Do not assume every DBMS implements this by locking every row read.

### 6.2. Using a Guard Row or Aggregate Row

Another approach is to create a row representing the business scope to coordinate. For example, a `DutyRosterGuard` table has one row per department. Every transaction that modifies on-call status locks the guard row before counting and updating:

```sql
BEGIN TRANSACTION;

SELECT roster_id
FROM DutyRosterGuard
WHERE roster_id = :rosterId
FOR UPDATE;

SELECT COUNT(*)
FROM DoctorDuty
WHERE roster_id = :rosterId
  AND on_call = TRUE;

-- Check remaining on-call doctors after the change.
-- Only UPDATE if the invariant still holds.

COMMIT;
```

`FOR UPDATE` is common syntax in PostgreSQL and MySQL; SQL Server uses different row-locking syntax. This example only illustrates the design pattern. The guard row must exist, and every write path that can affect the invariant must acquire the same lock before reading/writing.

A guard row turns a multi-row rule into a single coordination point. It is easy to understand, though it can become a hotspot if all changes must wait on the same row. You can partition guards by department, room, or business scope when groups are independent.

### 6.3. Using Advisory Locks by Business Key

If the coordination scope is a logical resource without a representative row, you can use an advisory lock such as `roster:department-7`. Every transaction modifying that department's schedule acquires the same lock before checking and updating.

Advisory locks only protect flows that follow the protocol. Constraints or other checks are still needed if write paths exist outside that protocol. For work contained within a single transaction, prefer transaction-scoped locks if supported by the DBMS so that commit/rollback releases them automatically.

### 6.4. Shaping the Data Model to Make Invariants Easier to Protect

Sometimes changing the data model is better than adding locks. For instance, instead of summing thousands of transactions every time credit is extended, the system maintains a `CustomerCredit` row with `used_amount` and `credit_limit`, and updates it conditionally:

```sql
UPDATE CustomerCredit
SET used_amount = used_amount + :newDebt
WHERE customer_id = :customerId
  AND used_amount + :newDebt <= credit_limit;
```

An aggregate row creates an atomic checkpoint for the credit limit. However, every debt increase or repayment must update the aggregate row in the same transaction as the underlying ledger. If any write path forgets to update `used_amount`, the aggregate data will drift. Periodic reconciliation may be needed to detect discrepancies.

## 7. Choosing a Mechanism Based on Invariant Type

Once the invariant is described, you can choose a mechanism using this guideline table:

| Invariant Type | First Mechanism to Consider | When Is an Additional Concurrency Mechanism Needed? |
|---|---|---|
| Valid value on a single row | `CHECK`, `NOT NULL`, data types | When the update calculation depends on the old value; use atomic UPDATE |
| Uniqueness | `PRIMARY KEY`, `UNIQUE` | When insert-or-update behavior is required; use appropriate UPSERT |
| Referential existence | `FOREIGN KEY` | When cascading rules or multi-table changes require a transaction |
| Not exceeding inventory | Conditional UPDATE and CHECK | When stock is distributed across multiple rows/warehouses or involves complex reservations |
| Not exceeding total limit | Aggregate row/ledger + atomic update | When the invariant is computed across multiple transaction types or sources |
| Non-overlapping time intervals | Exclusion/range constraint if supported by DBMS | If no equivalent constraint exists, use SERIALIZABLE or scoped guard/lock |
| At least one active member | SERIALIZABLE, guard row, or advisory lock | When multiple transactions can modify different rows |
| Single owner for a logical job | Unique key, lease, or advisory lock | For long-running jobs needing timeout, heartbeat, and owner recovery |
| Workflow across multiple systems | Outbox/saga/idempotency | A DB transaction cannot span commits of external services |

A practical order of preference is usually:

1. Direct constraints if the DBMS can express the invariant.
2. Atomic DML if the condition can be evaluated directly on the updated row.
3. Transactions with locks/guards when a defined scope must be coordinated.
4. `SERIALIZABLE` isolation or conflict detection when dependencies are complex and well supported by the DBMS.
5. Redesigning the data model or workflow if the invariant spans multiple systems or long-running work.

This is a checklist order, not a rigid rule. A system may combine constraints with serializable isolation or guard rows. The goal is to protect the invariant correctly with appropriate cost and complexity.

## 8. Do Not Confuse the Invariant with the Implementation Mechanism

A statement like “use row locks to prevent negative stock” is an implementation choice, not an invariant. An invariant must be tool-independent:

> For every `(product_id, warehouse_id)` pair, the available quantity after every committed transaction is non-negative.

Only then do you choose the implementation: `CHECK (quantity >= 0)` and a conditional atomic UPDATE. If you later migrate to another DBMS, the invariant remains unchanged even if syntax or locking mechanisms change.

Similarly:

- “Use SERIALIZABLE to protect the duty roster” is a mechanism.
- “Each department always has at least one doctor assigned on call in every operating period” is the invariant.
- “Use an advisory lock by customer ID” is a mechanism.
- “No two workers generate an invoice for the same customer and accounting period” is a business rule, which may also need a unique constraint to protect the data.

Separating these two layers allows architecture documentation to explain the rationale behind technical decisions and helps the team re-evaluate when load or the DBMS changes.

## 9. Transaction Boundaries Must Cover All Related Changes

An invariant can be broken if update steps are committed in separate transactions. Consider transferring money between two accounts:

```text
Initial state:
  Account A = 1,000
  Account B = 500

Transfer 200:
  subtract 200 from A
  add 200 to B

Desired final state:
  Account A = 800
  Account B = 700
  total balance unchanged
```

Both updates must belong to the same transaction:

```sql
BEGIN;

UPDATE Account
SET balance = balance - 200
WHERE account_id = 1
  AND balance >= 200;

-- Application verifies that exactly one row was updated.

UPDATE Account
SET balance = balance + 200
WHERE account_id = 2;

COMMIT;
```

This simplified example must check the affected row counts of both `UPDATE` statements and roll back if an account does not exist or any step fails. A `CHECK (balance >= 0)` constraint can be added to enforce non-negative balances. If there are multiple types of fees or limits, they must be incorporated into the corresponding calculation model and transaction.

If the update to A commits first and the update to B commits later, a failure between the two steps can cause money to be lost. If the system also calls a bank or external payment provider, a DB transaction cannot roll back the provider's transaction; an idempotency key, outbox, or saga/compensation mechanism is needed to coordinate.

## 10. Testing Invariants Under Concurrent Load

Sequential tests are not enough to prove that a concurrency mechanism protects an invariant. You need to construct execution schedules where transactions interleave.

For example, with initial inventory equal to 1 and two requests both selling one unit:

```text
T1: Transaction A reads quantity = 1
T2: Transaction B reads quantity = 1
T3: A requests to deduct 1
T4: B requests to deduct 1
T5: A commits
T6: B proceeds or is rejected

Valid outcome:
  Only one sale succeeds.
  Final quantity = 0.
  No negative quantity.
```

For multi-row invariants, you must reproduce the exact write skew scenario. For instance, two transactions both read two doctors on call and each turns off a different doctor. Tests must verify that only one transaction commits or that coordination forces the second transaction to re-read the state after the first completes.

### What to Observe

- Does the final data state satisfy the invariant expression?
- Did any transaction fail with a constraint error, deadlock, or serialization failure?
- How many retries occurred and what is the retry success rate?
- How do lock wait times and p95/p99 latency change?
- Are there any write paths that bypass the protection mechanism?
- When a worker is killed mid-flight, do transactions roll back and are locks released?
- When a request is retried after a timeout, is the result debited/credited twice?

Test both same-key and different-key cases. A solution that is functionally correct but locks the entire tenant for every operation can create an unnecessary major bottleneck.

## 11. Error Handling and Retries Based on the Invariant

Concurrency mechanisms can reject a transaction for different reasons:

| Error | Meaning | How to Handle |
|---|---|---|
| Unique violation | Another row already holds the unique key | Return a duplicate error, or read the existing row if business logic allows |
| Check/FK violation | Data violates a constraint | Usually a business/data error; do not retry unconditionally |
| Deadlock victim | Transaction aborted to break a wait cycle | May retry the entire transaction up to a limit if the operation is safe |
| Serialization failure | DBMS rejected a schedule risking non-serializability | Roll back and retry the entire transaction from the start |
| Optimistic version mismatch | Data changed since the version was read | Reload, merge changes, or return a conflict to the user |
| Lock timeout | Failed to acquire the resource within the time limit | Wait again with a cap, enqueue a job, or return an error |

Do not lump all errors into a single retry branch. A constraint violation usually indicates invalid input or a business rule already claimed by another operation; retrying immediately with the same data will likely fail again. Deadlocks and serialization failures can be transient contention errors, yet retries still need a cap and must re-execute the entire unit of business work.

If a transaction has external side effects outside the DB, ensure retries do not send emails, payments, or messages multiple times. Transactional outbox and idempotency keys help decouple committing data from emitting external side effects.

## 12. Questions to Answer Before Choosing a Lock

Before writing `SELECT ... FOR UPDATE`, adding an advisory lock, or changing isolation levels, answer:

1. Which states are forbidden? Write them as a testable expression.
2. Does the invariant apply to a single row, a unique key, a set of rows, a range, or multiple systems?
3. Does the DBMS have a direct constraint for that rule?
4. Can the check condition and mutation be combined into a single atomic DML statement?
5. If multiple rows are involved, what scope must be coordinated: a guard row, a range/predicate, or the entire transaction?
6. Do all write paths follow the same protocol?
7. How long does the transaction run and which resources does it hold?
8. If the DBMS aborts the transaction, how does the application handle the error and retry?
9. If a request is duplicated or a worker crashes, does the state recover correctly?
10. Can both correctness and concurrency cost be measured?

## 13. Combined Example: Protecting a Credit Limit

Suppose each customer has a credit limit of 10,000,000 VND. Total open debts must not exceed the credit limit:

```text
SUM(open_debt for customer) <= credit_limit(customer)
```

If the application simply reads the total debt and checks it before inserting a new debt record, two transactions can both see sufficient remaining credit and both create debt records, causing the total to exceed the limit.

There are several design options:

**Approach A — Maintain an aggregate row and perform conditional updates.** A `CustomerCredit` table stores `used_amount` and `credit_limit`. An `UPDATE` increases `used_amount` only when the new total does not exceed the limit. Inserting into the ledger and updating the aggregate occur in the same transaction. This creates an atomic control point, though every debt and repayment must update the aggregate accurately.

**Approach B — Use SERIALIZABLE.** The transaction reads total debt, checks the limit, and inserts the debt. The DBMS ensures a valid serial schedule via locks or conflict detection. The application must handle serialization failures/deadlocks and retry the full transaction.

**Approach C — Use a guard row.** Each customer has a representative row. The transaction locks the customer row before summing debt and writing the new record. Transactions for the same customer are serialized; different customers can still be processed in parallel.

The choice depends on the number of debt records, update frequency, latency requirements, and ability to maintain aggregate data. Regardless of the approach chosen, the invariant remains unchanged: total debt calculated according to the business definition must never exceed the approved limit.

## 14. Design Conclusion

Writing invariants before choosing a concurrency mechanism turns a business requirement into a verifiable technical condition. Once you know the exact scope and timing of the condition, you can choose constraints for direct data rules, atomic DML for conditional row updates, or transactions/locking/serializable isolation for multi-row dependencies. For workflows spanning multiple systems, add idempotency, an outbox, or compensation mechanisms.

What matters most is keeping the invariant as the continuous evaluation criterion: across every allowed concurrent execution schedule, the committed state must remain valid. Locks, isolation levels, and OCC are simply different tools to achieve that condition; they should be chosen after the data rules have been clearly specified.
