# Limitations of CHECK for Multi-Row Invariants

`CHECK` constraints let the DBMS reject a row whose values fail a condition. They are well suited for enforcing rules located within that row itself, such as a non-negative quantity or an end date after a start date. However, many business rules depend on **multiple rows, multiple transactions, or aggregates across an entire group**. A standard `CHECK` cannot enforce those invariants on its own.

For example, the following rules do not depend on just one row:

- A shift must always have at least one doctor on call.
- Total booked seats must not exceed room capacity.
- A room must not have two overlapping reservations.
- A customer may have at most three open orders.
- Total funds allocated across line items must equal the project budget.

If each transaction only checks the data it observes and then updates a separate row, multiple transactions can all pass the check and combine to produce an invalid state. Therefore, you must understand what `CHECK` can enforce, when to use `UNIQUE`, foreign keys, or exclusion constraints, and when transactions must be coordinated via explicit locking or `SERIALIZABLE`.

## 1. CHECK Is Designed to Validate a Single Row

A `CHECK` constraint attaches a conditional expression to a table. The DBMS evaluates the expression when a row is inserted or updated. If the condition is not satisfied, the write is rejected.

Example:

```sql
CREATE TABLE product (
    product_id bigint PRIMARY KEY,
    price      numeric(12, 2) NOT NULL,
    quantity   integer NOT NULL,
    CONSTRAINT ck_product_price_nonnegative CHECK (price >= 0),
    CONSTRAINT ck_product_quantity_nonnegative CHECK (quantity >= 0)
);
```

These two constraints inspect columns of the exact `product` row being written. They enforce `price >= 0` and `quantity >= 0` for each individual product.

Another example is ensuring each reservation's time interval has valid ordering:

```sql
CREATE TABLE reservation (
    reservation_id bigint PRIMARY KEY,
    room_id        bigint NOT NULL,
    starts_at      timestamp NOT NULL,
    ends_at        timestamp NOT NULL,
    CONSTRAINT ck_reservation_time CHECK (ends_at > starts_at)
);
```

`CHECK (ends_at > starts_at)` needs no other rows. Each row self-describes a valid time interval.

### 1.1. CHECK Is Not a Table-Wide Validation Query

A standard `CHECK` expression must not be used as a subquery to count or inspect other rows in the same table. For example, the following idea is not a valid, portable `CHECK` declaration in mainstream DBMSs:

```sql
-- Idea unsupported by standard CHECK:
CHECK (
    (SELECT count(*)
     FROM doctor_on_call
     WHERE on_call = true) >= 1
)
```

The reason is not merely syntactic. The DBMS needs a synchronization mechanism to guarantee the condition holds when multiple transactions concurrently insert, delete, or update rows. A count at write time does not automatically lock the entire dataset and does not stop another transaction from changing the result immediately afterward.

In PostgreSQL, `CHECK` expressions cannot contain subqueries and are assumed to be immutable for the same inputs. Other DBMSs similarly restrict `CHECK` primarily to row-level expressions; syntax and support details vary. Do not use custom functions that read other tables inside `CHECK` to bypass this limitation.

### 1.2. CHECK and NULL Values

In SQL, conditional expressions can evaluate to `TRUE`, `FALSE`, or `UNKNOWN` due to `NULL`. In mainstream DBMSs, `CHECK` usually rejects only when the expression returns `FALSE`; `UNKNOWN` is accepted. Therefore, `CHECK (quantity >= 0)` does not automatically forbid `quantity` from being `NULL`.

If the column must have a value, combine it with `NOT NULL`:

```sql
quantity integer NOT NULL CHECK (quantity >= 0)
```

`NOT NULL` enforces the presence of a value; `CHECK` enforces the valid domain. The two constraints serve different roles.

## 2. Single-Row vs. Multi-Row Invariants

A useful classification examines the scope of data needed to evaluate the rule.

| Invariant type | Example | Typical appropriate tool |
|---|---|---|
| Single column | Non-negative price | `CHECK`, `NOT NULL` |
| Across columns in the same row | `ends_at > starts_at` | `CHECK` |
| Uniqueness across rows | Each email belongs to only one account | `UNIQUE`, unique index |
| Cross-table reference | An order must belong to an existing customer | `FOREIGN KEY` |
| Non-overlap across rows | Two bookings for the same room do not overlap in time | Exclusion constraint or locks/Serializable depending on DBMS |
| Aggregate over a group of rows | Total booked seats do not exceed capacity | Counter/guard row, atomic update, locks, or Serializable |
| At least one row satisfies condition | Each shift retains at least one doctor | Data modeling, guard/counter, locks, or Serializable |

`UNIQUE` and `FOREIGN KEY` are also constraints, yet they have specialized semantics so the DBMS coordinates related operations across multiple rows or tables. You cannot conclude that because `CHECK` is unsuitable for multi-row invariants, all constraint types only inspect a single row.

## 3. Write Skew Example: Every Row Is Valid, Yet the Global Rule Breaks

Suppose a shift must always have at least one doctor on call. Initial table data:

| shift_id | doctor_id | on_call |
|---:|---|---|
| 10 | A | true |
| 10 | B | true |

T1 and T2 both read the on-call count as 2. T1 updates A to off-call; T2 updates B to off-call. The two transactions write to two different rows, so there is no direct write conflict on the same row.

```text
T1                                      T2
-----------------------------------     -----------------------------------
Read on-call count = 2                  Read on-call count = 2
Set A.on_call = false                   Set B.on_call = false
COMMIT                                  COMMIT
```

The final state has 0 doctors on call. Every row still holds a valid boolean value, yet the shift-wide invariant is broken.

This is **write skew**: each transaction makes a decision based on its own valid snapshot and then updates a different subset of the data. A `CHECK (on_call IN (true, false))` cannot prevent this because that condition only validates the domain of each individual row.

This example shows you must protect the condition at the right scope. If the rule spans all rows with `shift_id = 10`, the synchronization mechanism must cover every operation capable of altering that row set.

## 4. Do Not Use CHECK to Read Other Tables via Custom Functions

A commonly attempted workaround is creating a function `count_active_doctors(shift_id)` and calling it in `CHECK`. The idea might look like:

```sql
-- Illustration of a design you should not rely on:
CHECK (count_active_doctors(shift_id) >= 1)
```

This design has multiple flaws:

- Some DBMSs forbid subqueries or data-accessing functions inside `CHECK` expressions.
- The DBMS may evaluate the constraint only when the written row changes; updating another row in the referenced table may not trigger re-checking this row.
- The function may read a snapshot that misses uncommitted changes from other transactions.
- Two concurrent transactions may both read the same stale count and both write, leading to write skew.
- The DBMS generally does not know which tables the function depends on in order to plan locking or re-check constraints when those tables change.
- In PostgreSQL, `CHECK` is assumed to be an immutable expression for the same input values; using a function that reads other tables violates that assumption and can leave data inconsistent when the function or other tables change.

If multi-row validation is needed, use specialized constraints, aggregated storage designs, triggers with proper synchronization, or appropriate isolation/locking. A function returning `TRUE` at call time does not create concurrency safety on its own.

## 5. Other Constraints That Can Protect Cross-Row Data

Before writing triggers or manual locks, check whether the rule can be expressed with a specialized constraint.

### 5.1. UNIQUE: Disallowing Duplicate Keys

If each customer may have only one profile per account type, use a unique constraint:

```sql
ALTER TABLE customer_account
ADD CONSTRAINT uq_customer_account_type
UNIQUE (customer_id, account_type);
```

The DBMS coordinates competing inserts/updates so two rows with the same pair of values cannot both commit per unique constraint semantics. This is far more reliable than running a pre-check `SELECT` followed by `INSERT`, where two transactions can both see no existing row.

In PostgreSQL, a unique partial index can apply to a subset of rows, such as allowing only one active profile:

```sql
CREATE UNIQUE INDEX uq_one_active_profile
ON profile (customer_id)
WHERE status = 'ACTIVE';
```

Other DBMSs may support filtered/partial unique indexes with different syntax or limitations. Check the version in use.

### 5.2. FOREIGN KEY: Protecting Referential Relationships

An order must reference an existing customer:

```sql
CREATE TABLE orders (
    order_id    bigint PRIMARY KEY,
    customer_id bigint NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

Foreign keys protect referential integrity when inserting/updating orders and when deleting/updating referenced customers. The DBMS coordinates the related operations. It does not automatically enforce aggregate rules like "a customer may have at most three open orders."

### 5.3. Exclusion Constraints: Preventing Conflicting Data Ranges

A common booking rule is that two reservations for the same room must not overlap in time. PostgreSQL supports exclusion constraints for this class of invariant.

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE room_reservation (
    reservation_id bigint PRIMARY KEY,
    room_id        bigint NOT NULL,
    starts_at      timestamptz NOT NULL,
    ends_at        timestamptz NOT NULL,
    status         text NOT NULL,
    CONSTRAINT ck_reservation_interval CHECK (ends_at > starts_at),
    CONSTRAINT ex_room_no_overlap
        EXCLUDE USING gist (
            room_id WITH =,
            tstzrange(starts_at, ends_at, '[)') WITH &&
        )
        WHERE (status <> 'CANCELLED')
);
```

`btree_gist` provides GiST operator support enabling equality comparisons on `room_id` for suitable types. The `&&` range operator tests whether two ranges overlap. The `[)` interval includes the start timestamp and excludes the end timestamp, so a booking ending at 10:00 can be followed immediately by another starting right at 10:00.

Exclusion constraints are enforced by the DBMS under concurrency, avoiding the race of "both check no overlapping reservation exists and then both insert." This is a much better tool than a `CHECK` or a trigger that merely counts current rows.

Exclusion constraints are a DBMS-specific feature. On DBMSs that do not support them, you may need a per-room guard row, appropriate range locks, or Serializable transactions.

## 6. Aggregate Invariants: Total Booked Seats Must Not Exceed Capacity

Suppose a room has capacity 100. Each reservation stores the number of seats booked. The rule is:

\[
\sum_{r \in Reservations(room)} r.seats \le capacity(room)
\]

A `CHECK (seats > 0)` on each reservation only guarantees each row has a positive seat count. It does not guarantee the sum across rows stays at or below 100.

### 6.1. Why Is SELECT SUM Then INSERT Unsafe?

Suppose 5 seats remain. T1 wants to book 4 seats, and T2 also wants to book 4 seats. If both transactions run:

```sql
SELECT 100 - SUM(seats)
FROM reservation
WHERE room_id = 8;
```

T1 sees 5 seats remaining; T2 also sees 5 seats remaining. Both insert 4 seats and both commit. The new total increases by 8, exceeding capacity.

```text
T1                                      T2
-----------------------------------     -----------------------------------
Read booked sum = 95                    Read booked sum = 95
Compute 5 seats left                    Compute 5 seats left
INSERT 4 seats                          INSERT 4 seats
COMMIT                                  COMMIT

Final total = 103 > 100
```

Running `SELECT SUM` before insert is only an application-level check. Without synchronization on a shared resource or Serializable isolation, the two transactions are unaware of each other's decisions.

### 6.2. Storing a Counter on a Representative Row

A common pattern is storing `capacity` and `reserved_seats` on the `room` row. Whenever seats are booked or cancelled, the transaction updates this row alongside the reservation.

```sql
CREATE TABLE room (
    room_id        bigint PRIMARY KEY,
    capacity       integer NOT NULL,
    reserved_seats integer NOT NULL DEFAULT 0,
    CONSTRAINT ck_room_capacity CHECK (capacity >= 0),
    CONSTRAINT ck_room_reserved CHECK (
        reserved_seats >= 0 AND reserved_seats <= capacity
    )
);
```

Here `CHECK` protects values on **a single room row**. The aggregate invariant is maintained because every operation modifying reservations must update the counter within the same transaction.

Booking 4 seats:

```sql
BEGIN;

UPDATE room
SET reserved_seats = reserved_seats + 4
WHERE room_id = 8
  AND reserved_seats + 4 <= capacity;

-- Application must confirm exactly one row was updated.
-- If 0 rows: insufficient capacity or room does not exist; ROLLBACK.

INSERT INTO reservation(room_id, seats, status)
VALUES (8, 4, 'CONFIRMED');

COMMIT;
```

Two transactions booking seats must update the same `room` row. The row lock on this row serializes counter changes. When one transaction waits for the other, the DBMS evaluates the update against the current value per `UPDATE` semantics; the condition `reserved_seats + 4 <= capacity` is evaluated together with the counter increment. Only the transaction with sufficient remaining capacity succeeds in updating.

If `UPDATE room` updates zero rows, the application must not insert the reservation. If inserting the reservation fails, the transaction must roll back so the counter is reverted as well.

Cancelling a reservation must also decrement the counter in the same transaction, and only when the reservation transitions from a state counted toward the total to one that is no longer counted. If modifying seat counts is supported, update the delta atomically.

### 6.3. A Counter Is Accurate Only If Every Write Path Follows the Protocol

If an API, import job, or admin script inserts a reservation without incrementing `reserved_seats`, the counter drifts. If a cancellation flow decrements the counter twice, the value is wrong as well.

To reduce risk:

- Encapsulate reservation and counter changes inside a stored procedure or shared service layer.
- Restrict direct write privileges on the tables when applications must adhere to a specific protocol.
- Use transactions to update both the counter and the reservation.
- Apply conditional state transitions to avoid processing the same transition twice.
- Run periodic reconciliation jobs comparing the counter against `SUM(seats)` to detect discrepancies.

A counter is an intentionally denormalized data model that turns an aggregate invariant into a condition on a coordinating row. It speeds up checks and creates an explicit synchronization point, though counter consistency must be managed.

## 7. The "At Least One Doctor On Call" Invariant

For the shift rule, you can use a guard row or counter representing each shift. The guard row establishes a synchronization point for every transaction modifying doctor status in that shift.

Example:

```sql
CREATE TABLE shift_guard (
    shift_id       bigint PRIMARY KEY,
    on_call_count  integer NOT NULL,
    version        bigint NOT NULL DEFAULT 0,
    CONSTRAINT ck_shift_on_call_count CHECK (on_call_count >= 1)
);
```

When a doctor switches from on-call to off-call, the transaction can conditionally update the counter:

```sql
BEGIN;

UPDATE doctor_on_call
SET on_call = false
WHERE shift_id = 10
  AND doctor_id = 'A'
  AND on_call = true;

-- If not exactly one row updated, ROLLBACK.

UPDATE shift_guard
SET on_call_count = on_call_count - 1,
    version = version + 1
WHERE shift_id = 10
  AND on_call_count > 1;

-- If not exactly one row updated, ROLLBACK:
-- the shift cannot drop below minimum coverage.

COMMIT;
```

The actual statement order can be reversed depending on design, but both updates must reside in the same transaction and any failure at either step must roll back the whole transaction. `UPDATE shift_guard ... WHERE on_call_count > 1` serializes counter decrements on the same shift. If the last two doctors both request off-call simultaneously, only one transaction can decrement from 2 to 1; the other cannot decrement further to 0.

When a doctor goes on call, the transaction updates the doctor row and increments `on_call_count` in the same transaction. State-changing operations must act only when the prior state matches expectations, preventing duplicate increments/decrements.

### 7.1. What About Acquiring a Guard Lock and Then Counting?

Another pattern is locking the `shift_guard` row first, then counting on-call doctors and deciding whether to update. Every transaction modifying doctors in the shift must lock the same guard row.

```sql
BEGIN;

SELECT shift_id
FROM shift_guard
WHERE shift_id = 10
FOR UPDATE;

SELECT count(*)
FROM doctor_on_call
WHERE shift_id = 10 AND on_call = true;

-- Allow going off-call only if post-update count remains >= 1.

COMMIT;
```

This pattern requires attention to isolation level. Under PostgreSQL `READ COMMITTED`, if locking the guard row happens first and the count query runs after acquiring the lock, the subsequent `SELECT count(*)` receives a fresh snapshot and can see changes committed by the preceding transaction. Under `REPEATABLE READ`, the transaction's snapshot remains fixed; if you only lock without modifying the guard row, a waiting transaction might still read an older snapshot. You can force a write conflict by updating `version`, using an atomic counter as shown earlier, or choosing `SERIALIZABLE` and handling serialization failures. Exact details must be verified for the target DBMS.

A guard row only works when every operation capable of affecting the invariant participates in the same protocol. If a background job bypasses the guard/counter, the rule can still be broken.

## 8. Triggers Do Not Automatically Solve Concurrency Races

Triggers can centralize validation logic inside the DBMS so every write path activates it. However, a trigger is merely a place to execute code; it does not inherently create a serialization mechanism across concurrent transactions.

For instance, an `AFTER INSERT` trigger on `reservation` runs `SELECT SUM(seats)` and raises an error if the sum exceeds capacity. If T1 and T2 insert concurrently, each transaction's trigger cannot see the other's uncommitted rows. Both can compute a sum below the threshold and both commit.

```text
T1                                      T2
-----------------------------------     -----------------------------------
INSERT reservation 4 seats              INSERT reservation 4 seats
Trigger reads old SUM                   Trigger reads old SUM
Sees enough capacity                    Sees enough capacity
Trigger allows                          Trigger allows
COMMIT                                  COMMIT
```

Triggers are suitable for maintaining a counter automatically or forcing every change through a shared rule, provided the synchronization part is still sound. For example, a trigger can update the `room` row via a conditional counter increment; because concurrent transactions update the same row, row locking serializes the modification. If the trigger merely counts the table and decides, the race remains.

When using triggers, examine:

- Whether the trigger fires per row or per statement.
- Whether concurrent transactions can run the trigger on different rows simultaneously.
- Whether the trigger updates a shared guard/counter row to create a synchronization point.
- The isolation level and snapshot used by queries inside the trigger.
- Whether lock ordering between the trigger and calling statement can cause deadlocks.
- Whether any write path disables triggers or modifies the counter directly.

In PostgreSQL, deferred constraint triggers can postpone checks until transaction end, but late evaluation by itself does not prevent write skew between concurrent transactions. Specialized constraints, locking, or Serializable isolation are still required to handle the race.

## 9. Using SERIALIZABLE When Invariants Are Hard to Lock Manually

If a rule depends on a dynamic set of rows or multiple predicates, choosing a guard row and forcing every write path to obey a locking protocol can become complex. `SERIALIZABLE` assigns the DBMS the responsibility of ensuring committed outcomes match some serial execution order.

For example, two transactions both read the on-call doctor count and update two different rows. Under PostgreSQL `SERIALIZABLE`, SSI tracks read/write dependencies that could form a serialization anomaly. One transaction may be aborted with SQLSTATE `40001` instead of both committing.

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT count(*)
FROM doctor_on_call
WHERE shift_id = 10 AND on_call = true;

-- Check invariant and update the doctor's row.

COMMIT;
```

The application must roll back and retry **the entire transaction** when encountering a serialization failure. Do not re-run only the `UPDATE` statement, because the decision must be recomputed on a fresh snapshot.

`SERIALIZABLE` is not implemented identically across all DBMSs. PostgreSQL uses SSI; some systems use range/key-range locks; other engines have their own conflict-detection mechanisms. Blocking, deadlocks, or serialization failures may occur depending on the product and execution schedule.

## 10. Using Advisory Locks When You Need to Lock a Logical Resource

Sometimes an invariant pertains to a resource without an obvious representative row, or the application needs to lock by a logical key such as `shift_id`, `account_group_id`, or a workflow name. Some DBMSs provide application locks/advisory locks.

An advisory lock is an application-defined lock. The DBMS does not inherently know which invariant the lock represents and does not automatically force write statements to acquire it. Every related write path must follow the same convention.

In PostgreSQL, example using a transaction-level advisory lock:

```sql
BEGIN;

-- Logical lock representing shift number 10.
SELECT pg_advisory_xact_lock(7001, 10);

-- Read shift state, validate invariant, update related rows.

COMMIT;
```

Transaction-level advisory locks are released when the transaction ends. The integer pair in the example is simply an application-chosen namespace key; choose a mapping that does not collide with other logical resources. If a transaction forgets to acquire the advisory lock, the DBMS still allows it to update the table under normal permissions.

Advisory locks are useful when logical coordination is needed, though a unique constraint or specialized constraint should still be preferred whenever the invariant can be expressed directly.

## 11. Comparing Approaches to Protecting Multi-Row Invariants

| Approach | How it protects | Advantages | Costs/limitations |
|---|---|---|---|
| `UNIQUE`/unique index | DBMS disallows duplicate key values | Declarative, DBMS-synchronized, protects all write paths | Only fits uniqueness rules expressible as keys |
| `FOREIGN KEY` | DBMS coordinates changes on both sides of a reference | Protects referential integrity | Does not enforce sums or aggregate conditions |
| Exclusion constraint | DBMS rejects rows whose operators conflict | Fits non-overlapping time intervals/regions | Support and syntax depend on DBMS, data types/operators |
| Counter/guard row | Every change updates the same representative row in-transaction | Clear synchronization scope; can put `CHECK` on counter | Hot spot; counter must be maintained across all write paths |
| Synchronized trigger | Automatically runs logic and updates shared resource | Centralizes logic in DBMS, avoids caller omissions | Triggers do not prevent races alone; need locks/counter/Serializable |
| Explicit/advisory lock | Transactions lock a shared resource before checking | Explicit control over order and scope | Must follow protocol everywhere; risks blocking/deadlock |
| `SERIALIZABLE` | DBMS prevents or detects non-serializable schedules | Protects predicates and multi-read/write relationships | May abort/retry or block; requires error handling |

## 12. Common Design Mistakes

- **Using CHECK to validate `COUNT(*)` or `SUM(...)` on another table.** Standard `CHECK` lacks the semantics to protect a related row set.
- **Counting first and writing afterward.** Two transactions can read the same stale total and both pass validation.
- **Using a trigger just to SELECT COUNT and raise an error.** The trigger still runs inside a concurrent transaction and can suffer from write skew.
- **Locking existing rows while forgetting new rows.** `SELECT FOR UPDATE` on an empty result set does not automatically lock gaps in every DBMS.
- **Using a counter while some write path bypasses it.** Counter drift leaves the representative row's constraint out of sync with actual data.
- **Updating the counter and detail rows in two separate transactions.** A mid-flight failure can leave the two parts inconsistent.
- **Ignoring NULL handling.** `CHECK` usually accepts `UNKNOWN`; add `NOT NULL` when a value is required.
- **Assuming commit-time checking automatically solves concurrency.** Deferred triggers/constraints only shift check timing; cross-transaction synchronization is still needed.
- **Using Serializable but retrying only a single statement.** The entire transaction must be retried to recompute decisions on a fresh state.
- **Assuming every application follows the same locking protocol.** An admin script or background job can break the invariant if it skips the guard/advisory lock.

## 13. Process for Selecting the Right Mechanism

When you need to protect a data rule, follow this sequence:

1. **Write the invariant as a clear statement.** Specify scope, row group, condition, and when the rule must hold.
2. **Determine data scope.** Is the rule within one row, across rows sharing a key, over a range, or over a dynamic aggregate?
3. **Use a specialized constraint if available.** Check `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, exclusion constraints, or filtered unique indexes.
4. **If it is an aggregate, consider a counter/guard row.** Turn the aggregate condition into an atomic update on a representative row.
5. **If a logical lock is needed, define a shared protocol.** Use row locks or advisory locks and require all write paths to participate.
6. **If the scope is hard to describe or easy to miss, consider SERIALIZABLE.** Design full-transaction retries on serialization failures.
7. **Audit triggers and background jobs.** Every component that can modify data must protect the same invariant.
8. **Test with concurrent transactions.** Use barriers so two transactions read before writing, reproduce write skew, and verify only valid schedules can commit.
9. **Reconcile existing data.** Adding constraints or counters to a running system requires auditing and fixing violating rows first.

## 14. Testing Invariants Under Concurrent Load

Sequential testing is insufficient to prove a protection mechanism works. Create two independent sessions and control ordering so both read the initial state before updating.

For the on-call doctor example:

```text
Session T1                              Session T2
-----------------------------------     -----------------------------------
BEGIN                                   BEGIN
Read on_call_count = 2                  Read on_call_count = 2
Wait for sync signal                    Wait for sync signal
UPDATE doctor A off-call                UPDATE doctor B off-call
COMMIT                                  COMMIT
```

Run the same scenario under different designs:

- Per-row `CHECK` only: confirm it does not prevent write skew.
- Counter with conditional `UPDATE`: confirm one transaction cannot drop the total below the limit.
- Guard lock: confirm every writer acquires the same lock and reads fresh state per the chosen isolation semantics.
- `SERIALIZABLE`: confirm one transaction aborts when the schedule forms a serialization anomaly and the application retries properly.
- Trigger: confirm the trigger synchronizes on a shared resource rather than merely counting each transaction's private snapshot.

After the test, query the data to verify the final invariant, inspect commit/abort counts, and check whether the counter matches the detail rows. Test inserts, updates, deletes, cancellations, and retries because each state transition can affect the invariant differently.

## 15. Key Takeaways

- `CHECK` fits conditions on the row currently being written, such as non-negative prices or end time after start time.
- Standard `CHECK` does not count or aggregate other rows and does not protect a dataset against concurrent transactions on its own.
- `CHECK` typically accepts `UNKNOWN` results caused by `NULL`; use `NOT NULL` if a column must have a value.
- Use `UNIQUE`, `FOREIGN KEY`, or exclusion constraints when the rule matches those constraints' semantics.
- For aggregate invariants, a counter/guard row can establish a synchronization point; updating the counter and detail data must stay in the same transaction.
- Triggers are merely a place to execute logic. A trigger that counts a table without locking or serialization can still suffer race conditions.
- Explicit locks or advisory locks protect an invariant only if every write path obeys the protocol.
- `SERIALIZABLE` suits complex invariants spanning multiple rows or predicates, provided the application retries the entire transaction on serialization failures.
- Concurrency testing must reproduce multiple transactions reading and writing concurrently, not just isolated statements.

When designing data constraints, choose tools according to the invariant's scope. `CHECK` keeps individual rows valid; specialized constraints protect relationships the DBMS understands; counters, locks, or Serializable isolation protect aggregate and multi-row rules. Identifying the proper scope keeps data valid even when multiple transactions modify it simultaneously.
