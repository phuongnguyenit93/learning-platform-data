# Check-Then-Act Contention

## 1. The Nature of Check-Then-Act

**Check-then-act** is a two-step processing pattern: read state and verify a condition (*check*), then perform a change based on the result (*act*). With only a single thread of execution, this pattern is straightforward. When multiple transactions run concurrently, another transaction can change the data after the check step but before the action happens.

For example, a store has only one item left. Two purchase requests both read inventory as 1, verify sufficient stock, and both create an order. If both write inventory as 0 based on the value they read, the system confirms two orders for a single item.

~~~text
Initially: stock = 1

T1: CHECK stock >= 1  -> TRUE
T2: CHECK stock >= 1  -> TRUE
T1: ACT create order, stock = 0
T2: ACT create order, stock = 0

Business outcome: two orders for one product
~~~

The comparison was not wrong at the moment each transaction evaluated it. The issue is that the check result is no longer guaranteed to hold when the action executes. This is a race condition between the read/check operation and the write operation.

A common name for this bug is **TOCTOU (Time Of Check To Time Of Use)**: the state at check time differs from the state at use time.

~~~text
Time of check                                Time of use
       |                                          |
       v                                          v
   read and check ------------------------- perform action
                         ^
                         |
           another transaction can update data
~~~

Common examples: reading balance, seeing sufficient funds, then deducting; checking a username does not exist yet, then registering; checking a seat is available, then creating a booking; checking remaining quota, then allocating; checking permissions, then performing a sensitive operation.

TOCTOU also appears in filesystems, caches, and distributed APIs. This article focuses on the case where multiple database transactions concurrently check and modify data.

### 1.1. Putting Two Statements in One Transaction Is Not Necessarily Enough

A common misconception is that simply placing `SELECT` and `UPDATE` inside the same `BEGIN`/`COMMIT` eliminates race conditions. A transaction guarantees commit/rollback boundaries for the group of operations, yet the isolation level and how the engine resolves conflicts determine how other transactions can observe or change data.

Under `READ COMMITTED`, two transactions can both read the same previously committed value. If updating with a fixed value computed from the stale read, the later transaction can overwrite the earlier transaction's result.

~~~sql
BEGIN;

SELECT stock
FROM products
WHERE id = 10;

-- Application checks stock >= 1.

UPDATE products
SET stock = 0
WHERE id = 10;

INSERT INTO orders(product_id, quantity)
VALUES (10, 1);

COMMIT;
~~~

Both transactions can pass the `SELECT` and both create an order. The condition must be protected at write time using an atomic update statement, constraints, locks, or suitable isolation.

### 1.2. When Is Check-Then-Act Acceptable?

If data cannot be changed by another actor between check and act, or if a stale outcome does not violate a business invariant, separating the two steps can be fine. Reading a UI configuration can tolerate data that is a few seconds stale. However, issuing the last ticket, deducting money, reserving a seat, or verifying access rights typically requires strict control.

Before choosing a technique, identify which data determines the condition; whether another actor can change that data; the consequences if the condition changes; whether the check can be placed directly in the write statement; and, if the decision spans multiple rows, where everything is coordinated.

## 2. Interleaved Schedules That Cause Contention

### 2.1. Lost Update from Reading Then Writing a Stale Value

Suppose a counter starts at 10. T1 and T2 both want to increment by one:

~~~text
T1: READ value = 10
T2: READ value = 10
T1: compute 11
T2: compute 11
T1: WRITE value = 11; COMMIT
T2: WRITE value = 11; COMMIT

Final value = 11, whereas it should be 12.
~~~

This is a **lost update**. Both transactions executed full read and write steps, yet the later update overwrote the earlier one's result.

For a single row, the following atomic statement is usually more appropriate:

~~~sql
UPDATE counters
SET value = value + 1
WHERE id = 1;
~~~

The database performs the addition on the current value according to the engine's write coordination mechanism. Two competing updates on the same row no longer both write the value 11 computed from two stale application reads.

### 2.2. Overselling Inventory

Given stock = 5, two customers each buy 4 units:

| Order | T1 | T2 |
|---:|---|---|
| 1 | Read stock = 5 | |
| 2 | | Read stock = 5 |
| 3 | Check 5 >= 4, true | |
| 4 | | Check 5 >= 4, true |
| 5 | Create order for 4 units | |
| 6 | | Create order for 4 units |
| 7 | Write stock = 1 | |
| 8 | | Write stock = 1 |

Final stock is 1, yet the system confirmed a total of 8 units when only 5 existed. Because the stock column is non-negative, a simple `CHECK (stock >= 0)` does not detect selling beyond the initial inventory. Do not equate a data-type-valid final value with preserving the business invariant.

### 2.3. Two Users Registering the Same Username

Two registration requests for username `alice` both run `SELECT` and neither sees a row; then both try `INSERT`. Without a unique constraint, both requests can create duplicate data. The ultimate safeguard is `UNIQUE` in the database; the application handles the conflict error as a normal business outcome.

### 2.4. Write Skew Across Multiple Rows

An on-call shift has two doctors A and B; the invariant is that at least one person is always on call. T1 reads that both are on call and takes A off call. T2 also reads the initial state and takes B off call. Because each transaction updates a different row, a mechanism that only detects same-row writes may not prevent both from going off call.

~~~text
T1: reads A=on, B=on -> updates A=off
T2: reads A=on, B=on -> updates B=off
T1: COMMIT
T2: COMMIT

Result: A=off, B=off, invariant is violated.
~~~

This is **write skew**. An atomic `UPDATE` on a single row is insufficient when the decision depends on a set of rows. A shared coordination point, suitable locks, or `SERIALIZABLE` isolation with retries is needed.

## 3. Combining Condition and Action into Atomic SQL

For a single row or a condition checkable directly inside the write statement, this is usually concise and effective.

### 3.1. Conditional Inventory Deduction

Instead of `SELECT` first and `UPDATE` later:

~~~sql
UPDATE products
SET stock = stock - :quantity
WHERE id = :product_id
  AND :quantity > 0
  AND stock >= :quantity;
~~~

The application checks the affected row count:

- 1 row: the deduction executed.
- 0 rows: product does not exist, quantity is invalid, or stock is insufficient.
- Greater than 1: violates the unique identifier assumption; investigate schema.

With `id` as primary key, a normal update affects at most one row.

A `CHECK` constraint can be added as a defense layer:

~~~sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    stock INTEGER NOT NULL CHECK (stock >= 0)
);
~~~

`CHECK` prevents negative stock numbers, while `stock >= quantity` enforces the sufficient-stock rule at update time.

### 3.2. Deduct Stock and Create Order in the Same Transaction

~~~sql
BEGIN;

UPDATE products
SET stock = stock - :quantity
WHERE id = :product_id
  AND :quantity > 0
  AND stock >= :quantity;

-- Only proceed when UPDATE affects exactly one row.

INSERT INTO orders(request_key, product_id, quantity)
VALUES (:request_key, :product_id, :quantity);

COMMIT;
~~~

If the order `INSERT` fails, the transaction rolls back and the stock deduction is undone. If the `UPDATE` affects 0 rows, the application must not proceed to insert; end the transaction appropriately and return an out-of-stock/invalid result.

This is an illustrative skeleton: the application must actually check the affected row count between `UPDATE` and `INSERT`.

### 3.3. Idempotency Key

A client may time out after the database has already committed. If it resends the request under a new key, the system might create an order and deduct inventory a second time.

~~~sql
ALTER TABLE orders
ADD CONSTRAINT uq_orders_request_key UNIQUE (request_key);
~~~

`request_key` must remain stable for the same business operation. Upon hitting a duplicate key, the application looks up the existing order and returns the corresponding result. Also verify that the payload carries the same semantics; do not treat the same key with conflicting parameters as the same valid request.

Idempotency detects duplicate submissions at the application boundary; atomic updates resolve contention when modifying data. In practice, both are often needed.

### 3.4. Conditional Balance Deduction

~~~sql
UPDATE accounts
SET balance = balance - :amount
WHERE id = :account_id
  AND :amount > 0
  AND balance >= :amount;
~~~

Then determine success based on the updated row count. `CHECK (balance >= 0)` can be added if the account does not allow overdrafts. For money transfers, credit the receiving account and record ledger entries in the same transaction, coordinating lock order and idempotency.

## 4. Constraints Protecting Business Conditions

### 4.1. UNIQUE Instead of SELECT Then INSERT

~~~sql
CREATE UNIQUE INDEX uq_user_username
ON users(username);
~~~

The application inserts and handles duplicate-key errors. You can still `SELECT` beforehand to improve user experience, yet `UNIQUE` is the final line of defense when two requests race. Define normalization and comparison rules for username/email, such as case sensitivity, whitespace, and collation.

### 4.2. CHECK for Single-Row Invariants

~~~sql
CREATE TABLE reservations (
    id BIGINT PRIMARY KEY,
    capacity INTEGER NOT NULL CHECK (capacity >= 0),
    used INTEGER NOT NULL CHECK (used >= 0),
    CONSTRAINT ck_reservation_capacity CHECK (used <= capacity)
);
~~~

`CHECK` guarantees `used` does not exceed `capacity` on the written row state. If multiple transactions concurrently increment `used`, atomic updates or locks are still required.

### 4.3. FOREIGN KEY and Exclusion Constraints

`FOREIGN KEY` protects referential integrity; `UNIQUE` protects uniqueness; `CHECK` protects per-row expressions. Some DBMSs provide exclusion constraints to prevent overlapping time ranges or resources.

PostgreSQL example:

~~~sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE room_bookings (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    room_id BIGINT NOT NULL,
    booked_period TSTZRANGE NOT NULL,
    EXCLUDE USING gist (
        room_id WITH =,
        booked_period WITH &&
    )
);
~~~

This constraint disallows two bookings for the same room with overlapping time intervals. When two transactions insert overlapping intervals, the database coordinates the conflict and prevents both from committing a constraint violation. Not every multi-row invariant can be expressed by simple constraints.

## 5. Locking Data Between Check and Act

### 5.1. SELECT FOR UPDATE

When atomic SQL cannot express the logic, you can read data with a lock and check while the lock is held.

~~~sql
BEGIN;

SELECT stock
FROM products
WHERE id = :product_id
FOR UPDATE;

-- Check stock >= quantity while holding the row lock.

UPDATE products
SET stock = stock - :quantity
WHERE id = :product_id;

INSERT INTO orders(request_key, product_id, quantity)
VALUES (:request_key, :product_id, :quantity);

COMMIT;
~~~

`FOR UPDATE` locks the selected rows according to engine rules. Another transaction attempting to acquire an incompatible write lock on the same row must wait or be handled by conflict rules. Check that the row exists and has sufficient quantity, update the exact locked row within the same transaction/connection, and do not make HTTP calls or perform slow tasks while holding locks.

Locking existing rows does not protect a row that does not yet exist or an entire result set. Deadlocks can still occur if transactions lock multiple rows in different orders.

### 5.2. Consistent Lock Acquisition Order

Transferring between A and B can deadlock if T1 locks A then waits for B, while T2 locks B then waits for A. One way to reduce risk is for all transactions to acquire locks in the same order, such as ascending `account_id`, regardless of transfer direction.

### 5.3. Predicates and Non-Existent Rows

If checking that no booking exists for room 5 in a given interval before inserting, `FOR UPDATE` on an empty result does not necessarily lock rows that do not yet exist. Use an exclusion/unique constraint, `SERIALIZABLE`, predicate/range locks when supported by the engine, or a representative row for the room as a shared lock point.

## 6. Optimistic Concurrency Control

Pessimistic locking fits high contention and short decisions. For low-contention data or forms kept open for a long time, version checks can be used.

~~~sql
CREATE TABLE documents (
    id BIGINT PRIMARY KEY,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
~~~

The application reads `version = 5`. When saving:

~~~sql
UPDATE documents
SET title = :title,
    body = :body,
    version = version + 1
WHERE id = :document_id
  AND version = :expected_version;
~~~

If `UPDATE` affects 1 row, the update succeeded. If 0 rows, the data changed, the record no longer exists, or the condition was not met. The application reloads/merges or returns a conflict. The version condition must appear in the `UPDATE` statement itself; `SELECT`ing version and comparing in memory still leaves a TOCTOU window.

Per-row versions do not protect set-level invariants if two transactions edit two different rows.

## 7. Appropriate Isolation Levels

### 7.1. READ COMMITTED

`READ COMMITTED` usually prevents dirty reads, yet two transactions can still both read a committed value and make the same decision. If the `UPDATE` lacks a condition, the earlier check result is not re-verified.

### 7.2. REPEATABLE READ

`REPEATABLE READ` typically maintains a consistent snapshot within the transaction, depending on the engine. It can prevent certain reads from changing, yet does not automatically prevent all write skew. Two transactions can read the same snapshot and write different rows.

### 7.3. SERIALIZABLE

`SERIALIZABLE` requires committed transaction outcomes to be equivalent to a serial order. For multi-row decisions, the database can detect dangerous schedules and abort one transaction so the application can retry.

~~~text
T1: BEGIN SERIALIZABLE
    read on-call count = 2
    let A go off call

T2: BEGIN SERIALIZABLE
    read on-call count = 2
    let B go off call

Database detects dependency conflict
One transaction may abort with serialization failure
Application re-runs entire logic on a fresh snapshot
~~~

Serializable does not mean no retries are needed. Retries must use a new transaction and re-run the entire decision.

| Strategy | Suitable For | Cost / Risk |
|---|---|---|
| Atomic conditional UPDATE | Condition on a single row | Must check affected rows |
| UNIQUE/CHECK/FK/exclusion | Rules expressible as constraints | Limited constraint expressiveness |
| Pessimistic lock | High contention, short operations | Lock waits, deadlocks |
| Optimistic version | Low contention, long-lived edits | Conflicts / retries |
| SERIALIZABLE | Multi-row / range invariants | Serialization failures and retries |

## 8. Business Examples

### 8.1. Seat Booking

~~~sql
CREATE TABLE seat_bookings (
    show_id BIGINT NOT NULL,
    seat_no TEXT NOT NULL,
    customer_id BIGINT NOT NULL,
    PRIMARY KEY (show_id, seat_no)
);
~~~

Two requests booking the same seat may both check that no booking exists yet, yet only one `INSERT` succeeds thanks to the primary key. The remaining request receives a duplicate key error and returns that the seat is already booked.

If seats have a status row, conditional state transitions can be used:

~~~sql
UPDATE seats
SET status = 'BOOKED',
    customer_id = :customer_id
WHERE show_id = :show_id
  AND seat_no = :seat_no
  AND status = 'AVAILABLE';
~~~

Only the request that transitions the row from `AVAILABLE` to `BOOKED` succeeds.

### 8.2. Holding a Seat Before Payment

~~~sql
UPDATE seats
SET status = 'HELD',
    customer_id = :customer_id,
    hold_until = :expiry
WHERE show_id = :show_id
  AND seat_no = :seat_no
  AND (
      status = 'AVAILABLE'
      OR (status = 'HELD' AND hold_until < CURRENT_TIMESTAMP)
  );
~~~

Specify expiration rules, timezones, who is allowed to extend, and how late payment callbacks are handled. Cleanup jobs for expired holds must also update conditionally to avoid releasing a seat that was just renewed.

### 8.3. Credit Limit Allocation

Suppose a customer has a limit of 100. Two services both allocate 70. An aggregate row can be modeled:

~~~sql
UPDATE credit_limits
SET allocated = allocated + :requested
WHERE customer_id = :customer_id
  AND allocated + :requested <= credit_limit;
~~~

If successful, write the detailed allocation record in the same transaction. If limits span multiple databases/services, a local transaction cannot protect the global invariant; a limit authority, reservation/lease, or partitioned quota is needed.

## 9. Java and Spring

### 9.1. Conditional Update Repository

~~~java
@Repository
public class InventoryRepository {
    private final JdbcTemplate jdbc;

    public InventoryRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public boolean decreaseIfAvailable(long productId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        int affected = jdbc.update("""
            UPDATE products
               SET stock = stock - ?
             WHERE id = ?
               AND stock >= ?
            """,
            quantity, productId, quantity
        );

        return affected == 1;
    }
}
~~~

The repository does not need a separate `SELECT` before deducting stock. The `UPDATE` both checks the condition and updates the data.

### 9.2. Service Grouping Changes in a Transaction

~~~java
@Service
public class OrderService {
    private final InventoryRepository inventory;
    private final OrderRepository orders;

    public OrderService(InventoryRepository inventory,
                        OrderRepository orders) {
        this.inventory = inventory;
        this.orders = orders;
    }

    @Transactional
    public void placeOrder(long productId, int quantity, String requestKey) {
        boolean decreased =
                inventory.decreaseIfAvailable(productId, quantity);

        if (!decreased) {
            throw new IllegalStateException("Product is unavailable");
        }

        orders.insert(requestKey, productId, quantity);
    }
}
~~~

If inserting the order fails with an exception configured to roll back, the inventory change also rolls back. If you want to return out-of-stock instead of throwing an exception, define how the transaction ends and skip the insert step.

### 9.3. Optimistic Locking in JPA

~~~java
@Entity
public class Document {
    @Id
    private Long id;

    @Version
    private Long version;

    private String title;
    private String body;
}
~~~

Hibernate/JPA includes `version` in the `UPDATE` and throws an optimistic locking exception when the row was updated by another transaction. The service must catch the error at an appropriate boundary, return a conflict, or reload and merge. `@Version` protects updates to the same entity; it does not create a shared lock for multi-entity invariants.

### 9.4. Rules for Using @Transactional

Invoke through Spring's transaction proxy; self-invocation can bypass the interceptor. Ensure repositories use the same transaction manager/connection context. Define rollback rules for exceptions. Avoid calling external services while holding transactions and locks for long periods. Do not manually commit connections managed by Spring.

Retries for deadlocks/serialization failures must start a new transaction and re-run the entire decision. A retry loop inside a transaction already marked rollback-only cannot recover that transaction.

## 10. Check-Then-Act Outside the Database

**Filesystem:** checking that a file does not exist and then creating it has a race condition. When unique creation is required, use an API with an atomic create-new mode rather than checking existence and creating separately.

**Access permissions:** checking permissions on a path and then reopening it can allow the path to be swapped in between. Depending on the OS, open a handle safely and check permissions on the opened object.

**APIs and caches:** a service checking remaining capacity in a cache and then calling a reservation API can have the resource taken by another service. The target API needs conditional reservation or idempotency keys. Caches help fast reads but should not be the final source of truth when data is contended.

**Revoked permissions:** if permissions must remain valid until commit time, coordinate revocation and action using versions, locks, or an appropriate authority. If policy only requires permission at request start, a permission snapshot may be acceptable. Timing requirements must be explicitly specified.

## 11. Analysis and Testing Workflow

For each use case:

1. Write the invariant: one seat one booking, non-negative stock, total allocation within limit.
2. Identify the data governing the check: one row, multiple rows, predicate, or external data.
3. Construct an interleaved schedule: two transactions both read initial state then modify.
4. Look for an atomic expression: conditional `UPDATE`, `INSERT` with `UNIQUE`, `UPSERT`, or constraints.
5. If multi-step reads are unavoidable, determine a shared lock or isolation level protecting the dataset.
6. Handle affected rows = 0, duplicate key, optimistic conflict, deadlock, and serialization failure.
7. Retry using a new transaction, stable key, bounded attempts, and backoff.
8. Concurrently test multiple requests and assert the invariant after commit.
9. Measure lock waits, conflict rates, retries, throughput, and latency.

### 11.1. Test Scenarios

**Two users buying the last item:** initialize `stock = 1`, use two independent connections and a barrier so both requests start together. The correct outcome is that only one request decrements stock, only one order commits, final stock is 0; the other request receives out-of-stock/conflict. Barriers and independent sessions are more reliable than random sleeps.

**Two requests with the same username:** send two concurrent requests registering one username. One insert succeeds, the other gets a unique violation; the database has only one row.

**Optimistic version:** two clients read version 4. Client A updates to 5. Client B sends expected version 4 and must receive a conflict.

**Multi-row invariant:** two transactions concurrently let two doctors go off call. The result must leave at least one person on call; serialization failures are retried from the start.

**Timeout after commit:** send a request with a fixed idempotency key, simulate lost response after commit, resend with the same key, and verify only one order exists. A timeout does not prove a transaction rolled back.

## 12. Common Mistakes

- **Checking beforehand only:** `SELECT` then `UPDATE` with a pre-computed value creates a contention window.
- **Assuming transactions automatically lock all data:** protection depends on the isolation level and engine mechanisms.
- **FOR UPDATE but transaction ends early:** locks release before the act step.
- **Using CHECK alone to prevent overselling:** `CHECK stock >= 0` fails to detect two orders selling the same unit.
- **Retrying with a new key:** can create a second business transaction.
- **Retrying inside the old transaction:** previously read data may already be stale; must re-run in a new transaction.
- **Assuming SERIALIZABLE never needs retries:** serialization failure is an expected outcome.
- **Holding transactions too long:** calling APIs or waiting for users while holding locks increases contention.

## 13. Practice Exercises

### Exercise 1 — Analyzing Overselling

`stock = 3`. T1 buys 2, T2 buys 2. Both `SELECT` 3 and write `stock = 1`.

**Question:** What does the final stock value show, and what is still wrong?

**Hint:** The inventory table still has 1, yet the business promised 4 units when only 3 existed. Write a conditional `UPDATE` with `stock >= 2` and check affected rows.

### Exercise 2 — Choosing UNIQUE or SELECT

Two users register the same email. Both `SELECT`s find no email.

**Answer:** A `UNIQUE` constraint on email is the final safeguard, accounting for normalization/case per system policy. `SELECT` beforehand only improves user experience.

### Exercise 3 — Version Check

T1 and T2 both read version 10. T1 updates to 11. T2 sends `UPDATE` with `WHERE version = 10`.

**Answer:** `affected rows = 0`; the application handles the conflict and does not overwrite the new data.

### Exercise 4 — Multi-Row Invariant

A branch has two active servers. Two transactions both read that both are active and each turns off a different server.

**Answer:** Per-row versions are insufficient because the two transactions write different rows. A shared coordination row, range locking, or `SERIALIZABLE` with retries is required.

### Exercise 5 — Atomic Update and Idempotency

A conditional `UPDATE` prevents deducting more inventory than available. Why is an idempotency key still needed?

**Answer:** The client may resend the same order after a timeout; the second submission can still be a valid `UPDATE` and deduct stock again. Atomicity protects against concurrency at write time; idempotency identifies the same request sent multiple times.

### Exercise 6 — Designing Ticket Booking

Each seat has one booking; users hold a seat for 5 minutes to pay; retries do not create duplicate bookings.

**Hint:** Unique key by showtime and seat; conditional status update when `AVAILABLE` or expired `HELD`; store owner/expiry; idempotency key; transaction recording status and reservation. Specify extension rules and late payment callbacks.

## 14. Principles to Remember

Check-then-act contention arises when a decision relies on data at read time, yet the action occurs after another transaction has had a chance to alter the data. Putting two statements in the same transaction does not necessarily solve the issue; protect the condition at write time or maintain control over the data for the required duration.

- For a single row: prefer conditional atomic SQL and check the affected row count.
- For uniqueness or valid values: use `UNIQUE`, `CHECK`, foreign keys, or exclusion constraints.
- For multi-step logic: use pessimistic locks in short transactions or optimistic version checks.
- For multi-row/range invariants: choose a shared coordination point or `SERIALIZABLE` with retries.
- For retryable requests: use an idempotency key and persist the result atomically.
- For data outside the database: use reservations, an outbox, or an appropriate distributed mechanism; a local transaction cannot lock all external systems.

Sound design starts from business invariants and plausible interleaved schedules. Only once competing paths are analyzed can an application ensure actions align with the data state at commit time.
