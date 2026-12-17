# Pessimistic Locking and Application-Level Optimistic Version Checking

Two staff members open a product record priced at 500,000 VND with inventory quantity 10. Staff member A updates the price to 520,000 VND; almost at the same time, staff member B edits the description and saves the entire form they had previously opened. If the application overwrites the whole row without checking whether data changed, B's update may unintentionally revert the price back to 500,000 VND, erasing A's valid edit.

Another scenario: two customers try to book the last remaining seat. Both read inventory as 1 and both decide to buy. If stock is checked only in the application before writing, both may receive purchase confirmations even though only one unit exists.

These are **concurrent access** problems. A database allows multiple sessions to read and write simultaneously, yet the application must choose a coordination strategy to protect data. Two common strategies are:

- **Pessimistic locking:** assumes conflicts are likely; locks the resource to be modified before checking and updating so other transactions must wait or be rejected.
- **Optimistic version checking:** lets multiple parties read and prepare changes; on write, accepts the update only if the data version still matches the version originally read.

This lesson belongs to the **Concurrent Access** chapter of the **DATABASE_FUNDAMENTALS** module. Examples use PostgreSQL and relational SQL, focusing on row locking, conditional updates, version columns, application-level conflict handling, and choosing a strategy based on business characteristics.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why multiple sessions reading the same value can overwrite each other or consume the same resource.
2. Distinguish **pessimistic locking** from **optimistic version checking**.
3. Use `SELECT ... FOR UPDATE` to lock rows before checking and updating.
4. Understand lock scope, release timing, `NOWAIT`, `SKIP LOCKED`, lock timeouts, and deadlocks.
5. Design a `version` column and compare-and-swap style update statements to detect modified data.
6. Handle a 0-row update result as a conflict to resolve rather than silently treating it as success.
7. Distinguish application-level optimistic locking from the `SERIALIZABLE` isolation level.
8. Choose an appropriate strategy, test across multiple sessions, and implement safe retries.

## 2. Why Does Concurrent Access Need Control?

A database typically serves many connections simultaneously. Transactions may read the same data, edit different rows, or contend on the same row. Without proper application coordination, final data may fail to reflect user intent.

### 2.1. Lost Update

Suppose an initial wallet balance is 1,000. Two sessions both read 1,000:

| Time | Session A | Session B |
|---|---|---|
| T1 | Read balance 1,000 | |
| T2 | | Read balance 1,000 |
| T3 | Compute new balance 900 | |
| T4 | | Compute new balance 800 |
| T5 | Write 900 | |
| T6 | | Write 800 |

The final result is 800. If the two operations were withdrawing 100 and withdrawing 200, the intended balance should be 700. A's update was overwritten by B.

This is a form of **lost update**. Writing `SET balance = 800` based on an old value cannot know that another transaction already updated the row in the meantime.

### 2.2. Check-Then-Act

Initial inventory is 1:

1. Session A reads inventory: 1.
2. Session B reads inventory: 1.
3. A checks `quantity > 0`, sees true.
4. B also sees true.
5. Both confirm an order.

Checking inside the application neither locks nor constrains the write operation, so both parties can act on an outdated observation.

**Practical rule:** checking and updating a resource must be bound to a database-level protection mechanism. Never assume two separate statements in application code form an atomic operation.

### 2.3. Common Conflict Types

| Issue | Description | Example |
|---|---|---|
| Lost update | A newer write overwrites another session's change | Two people editing the same profile |
| Double booking | Two requests claim the same single resource | Two customers booking the last seat |
| Stale write | Writing based on outdated data | Form left open a long time before saving |
| Read-modify-write race | Reading, computing in app, then writing back | Two transactions decrementing inventory |
| Write skew | Sessions modify different rows yet break a shared rule | Two doctors both taking themselves off call |
| Duplicate action | One request executes multiple times due to retries | Two orders created when client resends |

Pessimistic locking and optimistic version checking solve many single-row or well-defined multi-row contention cases cleanly. For cross-row invariants, also consider constraints, isolation levels, shared locks, or data modeling.

## 3. Two Strategies: Lock Upfront or Check on Write?

### 3.1. Pessimistic Locking

Pattern:

```text
BEGIN
  acquire lock on the row to be modified
  read the latest usable state per DB rules
  check business conditions
  update data
COMMIT
```

Other transactions trying to lock or update the locked row may have to wait. The lock is held until the transaction ends or per specific RDBMS rules.

Appropriate when:

- Conflicts happen frequently.
- Resources are high-value or conflicts cannot easily be resolved afterward.
- The operation needs to read and then decide on the same row.
- Transactions can be kept short and lock scope precise.

### 3.2. Optimistic Version Checking

Pattern:

```text
Read row with version = v
User prepares changes
UPDATE ... WHERE id = ? AND version = v
  SET new data, version = version + 1
If 1 row updated: success
If 0 rows updated: data changed or no longer exists
```

Multiple users can read the same version. Only the first writer matching `version` succeeds; later writers no longer match and encounter a conflict.

Appropriate when:

- Many reads, few concurrent writes.
- Conflicts are infrequent.
- Users can be prompted to reload or merge changes.
- You do not want to hold locks while users edit a form.

### 3.3. Quick Comparison

| Criterion | Pessimistic Locking | Optimistic Version Checking |
|---|---|---|
| Assumption | Conflicts are likely, prevent upfront | Conflicts are relatively rare, detect on write |
| Coordination timing | Before reading/writing the protected part | During the update statement |
| Mechanism | Row lock, table lock, or suitable lock | Version/timestamp column and `WHERE` condition |
| On conflict | Wait, timeout, or lock acquisition error | 0 rows updated; app handles conflict |
| Lock hold duration | For the transaction duration | Usually very brief, only at write time |
| User experience | May wait or see busy error | May see "data changed" prompt |
| Risks | Long waits, deadlocks, lower throughput | Conflicts need handling; blind retries overwrite intent |
| Best suited for | Short transactions, high contention | Editing forms, read-heavy/write-light workloads |

Neither strategy is universally faster. Choice depends on conflict frequency, operation duration, business requirements, and how the application responds to conflicts.

## 4. Pessimistic Locking in PostgreSQL

### 4.1. SELECT ... FOR UPDATE

PostgreSQL supports row locking via `SELECT ... FOR UPDATE`:

```sql
BEGIN;

SELECT product_id, quantity
FROM inventory
WHERE product_id = 501
FOR UPDATE;

-- Check quantity after acquiring the lock.
-- Update within the same transaction.

COMMIT;
```

`FOR UPDATE` locks the selected rows to prevent other transactions from modifying or taking conflicting locks on those rows until the transaction ends. Other sessions can still read via MVCC in many cases; row locking does not mean locking the entire table against all read queries.

**Important:** `SELECT ... FOR UPDATE` must run inside a transaction with an appropriate lifetime. If autocommit ends the transaction right after `SELECT`, the lock is released before the next `UPDATE`. Therefore, locking read, check, and write must belong to the same transaction.

### 4.2. Example: Ordering from Inventory

Create table and data:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);

INSERT INTO inventory (product_id, product_name, quantity)
VALUES (501, 'Wooden Chair', 1);
```

Transaction ordering one product:

```sql
BEGIN;

SELECT quantity
FROM inventory
WHERE product_id = 501
FOR UPDATE;

-- Application checks returned row.
-- If quantity >= 1, proceed to update:
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 501
  AND quantity >= 1
RETURNING quantity;

-- Only COMMIT if UPDATE returned exactly one row.
COMMIT;
```

This is a practical skeleton. The application must confirm `RETURNING` gave one row; otherwise roll back and return out-of-stock or product-not-found. Never commit a confirmed order if the stock reservation step failed.

Because row `product_id = 501` is locked inside the transaction, another session trying to update the same row must wait. Once A commits, B resumes and inspects the current state; quantity is now 0, so B cannot decrement further.

### 4.3. Conditional Update Without Prior Read

In the inventory example, a single atomic statement can be used:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 501
  AND quantity >= 1
RETURNING quantity;
```

The statement deducts stock only while the condition remains true. This is typically a clean, efficient way to enforce a simple single-row invariant.

In PostgreSQL under `READ COMMITTED`, if this `UPDATE` must wait for another updater, it evaluates the condition against the appropriate row version after the earlier updater finishes. Once stock hits 0, the statement updates no rows.

**A conditional UPDATE is itself a database-level concurrency control**, without necessarily writing a separate `SELECT FOR UPDATE` first. Use explicit locking when you must read multiple fields, evaluate multiple conditions, or run multiple dependent operations inside the same transaction.

### 4.4. Locking Multiple Rows in a Consistent Order

When a transaction must lock two accounts, two sessions can deadlock if each locks rows in reverse order:

- A locks account 1 then waits for account 2.
- B locks account 2 then waits for account 1.

To reduce risk, all paths should lock in the same order, such as ascending `account_id`:

```sql
BEGIN;

SELECT account_id, balance
FROM accounts
WHERE account_id IN (1, 2)
ORDER BY account_id
FOR UPDATE;

-- After locking both rows, check and update.

COMMIT;
```

Standardizing order lowers deadlock risk, though it does not eliminate every deadlock in a system since paths may lock other resources too. Applications must still handle SQLSTATE `40P01` and retry the entire transaction when appropriate.

## 5. NOWAIT, SKIP LOCKED, and Timeouts

PostgreSQL provides options controlling behavior when a row is already locked.

### 5.1. NOWAIT: Fail Immediately Without Waiting

```sql
BEGIN;

SELECT *
FROM inventory
WHERE product_id = 501
FOR UPDATE NOWAIT;

COMMIT;
```

If the row already holds a conflicting lock, the query raises an error immediately instead of waiting. The application can display "product is currently being processed, please try again" or use a bounded retry policy.

If a statement errors inside an explicit transaction, PostgreSQL marks the transaction as failed; roll back or roll back to a savepoint before continuing.

### 5.2. SKIP LOCKED: Skip Already-Locked Rows

Useful for workers claiming jobs from a queue:

```sql
BEGIN;

SELECT job_id, payload
FROM job_queue
WHERE status = 'READY'
ORDER BY created_at, job_id
FOR UPDATE SKIP LOCKED
LIMIT 10;

-- Worker marks claimed jobs within the same transaction.

COMMIT;
```

`SKIP LOCKED` skips rows that cannot be locked immediately and returns other available rows. Two workers can pick up disjoint batches of jobs without waiting on each other for the same row.

This is an illustrative example; a real `job_queue` table needs statuses, worker ownership, lease expirations, and recovery for abandoned jobs. `SKIP LOCKED` **does not guarantee strict FIFO order**, since an older locked job can be skipped in favor of a newer one.

### 5.3. Lock Timeout

You can set a lock wait limit inside a transaction:

```sql
BEGIN;

SET LOCAL lock_timeout = '2s';

SELECT *
FROM inventory
WHERE product_id = 501
FOR UPDATE;

COMMIT;
```

`SET LOCAL` applies only to the current transaction and resets when the transaction ends.

2 seconds is an example, not a universal recommendation. Choose timeouts based on SLAs, normal processing time, and application retry behavior.

## 6. Lock Scope and Hold Duration

Pessimistic locking helps only when the application clearly knows **which rows are locked** and **how long locks are held**.

- Row locks are held until the transaction commits/rolls back or ends per DB rules.
- Locks are not released just because `SELECT FOR UPDATE` finished while the transaction stays open.
- Locking many rows or keeping transactions open during user interaction forces other sessions to wait long.
- Plain MVCC read statements can generally still read previously committed versions; do not interpret a row lock as "nobody can read the row."
- A locking query can lock more rows than intended if filters are broad or joins are complex; inspect SQL and execution plans.

**Never keep a transaction open while a user edits a form in a browser.** Opening a form, running `BEGIN`, locking a row, waiting minutes while the user thinks, and then saving is a dangerous design: it holds connections, locks, and resources far too long. For slow editing forms, optimistic version checking usually fits much better.

## 7. Optimistic Version Checking

### 7.1. Adding a Version Column

A common approach is adding an integer `version` column:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    version BIGINT NOT NULL DEFAULT 1
        CHECK (version > 0)
);

INSERT INTO products (product_id, product_name, unit_price)
VALUES (501, 'Wooden Chair', 500000);
```

Application reads:

```sql
SELECT product_id, product_name, unit_price, version
FROM products
WHERE product_id = 501;
```

Initial result:

| product_id | product_name | unit_price | version |
|---:|---|---:|---:|
| 501 | Wooden Chair | 500000.00 | 1 |

The application retains `version = 1` alongside the data the user is editing.

### 7.2. Compare-and-Swap Style Update

When the user clicks Save, the application sends back the version it read:

```sql
UPDATE products
SET product_name = 'Wooden Chair with Backrest',
    unit_price = 520000,
    version = version + 1
WHERE product_id = 501
  AND version = 1
RETURNING product_id, product_name, unit_price, version;
```

If the row still has `version = 1`, the update succeeds and the new version becomes 2. If another session updated first, version already incremented; `WHERE version = 1` no longer matches and the statement returns **0 rows**.

A 0-row result is a signal to classify:

- Row does not exist.
- Row was deleted.
- Row exists, but version changed.
- Access permissions or another business condition matched no rows.

If the application needs to distinguish "not found" from "version conflict," it can query the new state after the failed update. Note that state can change again during that read; if complex atomic decisions are required, use a transaction and suitable coordination.

### 7.3. Two Users Editing Together Scenario

Suppose A and B both read version 1:

| Time | Session A | Session B |
|---|---|---|
| T1 | Read version 1 | |
| T2 | | Read version 1 |
| T3 | UPDATE with `version = 1`, succeeds | |
| T4 | Version becomes 2 | |
| T5 | | UPDATE with `version = 1`, updates 0 rows |
| T6 | A saves successfully | B receives conflict |

A's change is not silently overwritten by B. B can load the new data, compare fields, let the user merge, or prompt them to edit again.

### 7.4. Why Must Version Increment Inside the Same UPDATE?

If an application does:

1. Read version.
2. Check version in code.
3. Run `UPDATE` without a version condition.
4. Increment version afterward in another statement.

then two sessions can still pass the check simultaneously. Checking the version and incrementing it must happen inside **the same atomic UPDATE operation**:

```sql
UPDATE products
SET unit_price = 530000,
    version = version + 1
WHERE product_id = 501
  AND version = 2
RETURNING version;
```

This is the **compare-and-swap (CAS)** pattern: modify only if the current value still equals the expected value.

## 8. Optimistic Locking with Multi-Column Data and Editing Forms

Web applications typically return multiple fields for users to edit. On save, two patterns are common:

### Pattern A: Send the Entire Form with Version

```sql
UPDATE products
SET product_name = $1,
    unit_price = $2,
    version = version + 1
WHERE product_id = $3
  AND version = $4
RETURNING product_id, product_name, unit_price, version;
```

If 0 rows are updated, the entire form is treated as stale. The application reloads the latest version and displays the conflict.

### Pattern B: Send Only Actually Changed Fields with Version

If the user edited only the description, update only the description and version. This reduces the risk of re-sending fields the user did not intend to touch:

```sql
UPDATE products
SET product_name = $1,
    version = version + 1
WHERE product_id = $2
  AND version = $3
RETURNING product_id, product_name, unit_price, version;
```

Even when changing one field, version still represents **the whole row's version** in this simple model. If anyone else modified the row earlier, the update is rejected.

### 8.1. One Version for the Whole Row or Partial Versions?

One version per row is simple to understand and protects consistency across fields. However, two users editing two independent attributes may conflict even when their edits do not logically clash.

For instance, A edits the product name while B edits internal notes. With one shared version, one user must reload and retry. You can design partial versions or field-specific conditional updates, though that adds complexity and requires clarifying whether fields have cross-field business dependencies.

Do not split versions merely to lower conflict counts without understanding invariants across fields.

## 9. Version Columns and Timestamps

Some applications use `updated_at` instead of an integer version:

```sql
CREATE TABLE documents (
    document_id BIGINT PRIMARY KEY,
    body TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Read `updated_at`, then update only when the timestamp still equals the value read:

```sql
UPDATE documents
SET body = $1,
    updated_at = clock_timestamp()
WHERE document_id = $2
  AND updated_at = $3
RETURNING document_id, updated_at;
```

This can work if timestamps are managed consistently, but consider these caveats:

- Time resolution and representation precision.
- Two updates could receive the same timestamp under certain designs/clock sources.
- Timestamps can be manually edited or reset.
- Business timestamps must be distinguished from concurrency-version timestamps.

A monotonically incremented `BIGINT version` per update usually expresses concurrency control intent more cleanly. Timestamps are great for audit and display, not necessarily the best default concurrency token.

## 10. Handling Conflicts in the Application

Optimistic locking detects conflicts; it does not decide what to do next. The application needs a policy.

### 10.1. Response Options

| Policy | Behavior | Suitable For |
|---|---|---|
| Report conflict and prompt reload | User reviews latest data and edits again | Admin forms, content editing |
| Show field-level diff | User picks which changes to keep | Documents, multi-field profiles |
| Auto-merge non-conflicting fields | Apply only non-overlapping edits | Data with clear merge rules |
| Auto-retry against fresh data | Recompute changes from new state | Operations safe to repeat automatically |
| Reject and require fresh action | Cannot safely merge | Prices, limits, permissions, or sensitive statuses |

### 10.2. Do Not Blindly Retry the Old Payload

Suppose B read price 500,000, and A changed it to 520,000. B hits a conflict, and the application merely fetches the new version 2 while resending the old 500,000 payload. Then B overwrites the new price even though the version check "succeeded" on the second attempt.

That is a **technically passing retry that violates business intent**. On conflict, reload fresh data and decide:

- Keep the other user's change.
- Merge independent changes.
- Re-apply the user's intent on the new state after user confirmation.
- Reject if merging is unsafe.

### 10.3. Always Verify the Update Outcome

With SQL:

```sql
UPDATE products
SET product_name = $1,
    version = version + 1
WHERE product_id = $2
  AND version = $3
RETURNING version;
```

The application should check:

- Returns one row: update affected exactly one row.
- Returns no rows: no row matched; handle not-found or conflict.
- Multiple rows: impossible by design if `product_id` is a PK; if the condition is non-unique, review update scope.

Never ignore the return count and show "saved" simply because no exception was thrown.

## 11. Atomic Updates and Condition Checks

Not every operation needs to read a row first. For simple transformations, a conditional `UPDATE` is often enough to prevent races.

### 11.1. Conditional Inventory Deduction

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 501
  AND quantity >= 1
RETURNING quantity;
```

The statement checks and updates in the same database operation. If two sessions compete for one last item, only one succeeds; the other gets 0 rows once the condition is no longer true.

This is a form of **compare-and-update against current state**, needing no version column if the only invariant is `quantity >= 0` and the operation decrements one unit.

### 11.2. Incrementing Version and Conditional Update

For rows with multiple fields needing stale-form detection, use version:

```sql
UPDATE products
SET unit_price = $1,
    version = version + 1
WHERE product_id = $2
  AND version = $3
RETURNING version;
```

Both patterns rely on conditions in the write statement. The difference is:

- Inventory condition protects **value domain and current business state**.
- Version condition protects **against overwriting a version the user has not seen**.

Both can be combined:

```sql
UPDATE inventory
SET quantity = quantity - $1,
    version = version + 1
WHERE product_id = $2
  AND version = $3
  AND quantity >= $1
RETURNING quantity, version;
```

The statement succeeds only if both version and inventory remain valid.

## 12. Pessimistic Locking and Optimistic Versioning Do Not Replace All Constraints

Locks and versions govern **update contention**, not all integrity constraints.

For example:

- `PRIMARY KEY` is still needed to identify rows.
- `FOREIGN KEY` is still needed to prevent orphan references.
- `CHECK (quantity >= 0)` remains a value guardrail.
- `UNIQUE` is still needed to prevent duplicate business codes.
- Idempotency keys are still needed when requests can be re-sent and cause duplicate effects.

A statement with a version check can still succeed while writing an invalid business value if `CHECK` or validation is missing.

### 12.1. Single-Row Versioning Does Not Protect Multi-Row Invariants

Suppose a shift has two doctors. Each row has its own version column. Both read the roster and each updates their own row with the matching version. Both updates can succeed, leaving no doctors on call.

Per-row optimistic versioning detects only two users editing **the same row**. It does not automatically detect two transactions editing different rows yet breaking a shared invariant.

Options include:

- Locking a parent row representing the shift before checking.
- Using `SERIALIZABLE` and handling serialization failures.
- Modeling the invariant via constraints or suitable data structures if supported by the RDBMS.
- Using a centralized conditional update in the database.

### 12.2. Never Use Version Checks to Replace Multi-Step Transactions

If an operation updates two tables that must succeed together, use a transaction. A version check on the first table does not make changes to the second table automatically atomic.

Example:

```sql
BEGIN;

UPDATE products
SET unit_price = 520000,
    version = version + 1
WHERE product_id = 501
  AND version = 1
RETURNING product_id;

-- Proceed only if exactly one row was updated.
-- Other related updates belong to the same transaction.

COMMIT;
```

If no row is returned, the application must roll back or execute the appropriate conflict branch. If a subsequent related update fails, roll back the transaction so no half-completed changes remain.

## 13. Optimistic Locking and Isolation Levels

Application-level version checking is a **data-writing convention**; isolation level is the mechanism the database uses to coordinate concurrent transactions. They relate to each other yet are not synonymous.

| Mechanism | What Does It Protect? | Limitation |
|---|---|---|
| `READ COMMITTED` | Each statement reads an appropriate snapshot and writes acquire locks per DB rules | Does not automatically protect multi-row invariants |
| `SELECT FOR UPDATE` | Locks selected rows to coordinate read–modify | Requires transactions and consistent protocol |
| Version check | Detects whether a row changed since the application read it | Protects only rows/conditions where version is checked |
| `REPEATABLE READ` | Keeps a consistent snapshot within the transaction per DB mechanics | Does not automatically prevent all write skew in all DBs |
| `SERIALIZABLE` | Rejects schedules not equivalent to a serial order | Can raise serialization failures; app must retry |

In PostgreSQL, `REPEATABLE READ` is based on snapshot isolation; certain write skew cases can still occur when transactions edit different rows. PostgreSQL's `SERIALIZABLE` uses Serializable Snapshot Isolation to detect dangerous dependencies and may abort a transaction.

Never reason "because we use optimistic locking, we don't need to think about isolation." Nor should you elevate every transaction to `SERIALIZABLE` without measuring costs and designing retries.

## 14. Deadlocks, Timeouts, and Error Handling

Pessimistic locking increases the likelihood that transactions wait. If transactions acquire locks in different orders, deadlocks can occur.

### 14.1. Deadlock Illustration

```mermaid
sequenceDiagram
    participant A as Session A
    participant B as Session B
    participant DB as Database
    A->>DB: Lock row 1
    B->>DB: Lock row 2
    A->>DB: Request lock on row 2, waits for B
    B->>DB: Request lock on row 1, waits for A
    DB-->>A: Detects deadlock, aborts one transaction
    DB-->>B: Remaining transaction can proceed
```

The database usually detects the wait cycle and aborts one transaction to break the deadlock. The application must roll back/close the aborted transaction, and may then retry **the entire transaction** with bounds.

### 14.2. Reducing Deadlock Risk

- Lock rows in the same stable order, such as ascending ID.
- Keep transactions short; avoid external API calls while holding row locks whenever possible.
- Lock only necessary rows.
- Never wait for user input inside a transaction holding locks.
- Set a reasonable `lock_timeout` and monitor wait durations.
- Retry the entire transaction after deadlock/serialization failure, not a single statement relying on stale decisions.

### 14.3. Handling PostgreSQL SQLSTATEs

Relevant codes:

| SQLSTATE | Meaning | Handling Direction |
|---|---|---|
| `40P01` | `deadlock_detected` | Roll back and consider retrying the whole transaction |
| `40001` | `serialization_failure` | Retry the whole transaction with bounds |
| `55P03` | `lock_not_available` | Could be `NOWAIT` or lock timeout; wait/retry per policy |
| `25P02` | `in_failed_sql_transaction` | Roll back or roll back to savepoint before continuing |
| `23505` | `unique_violation` | Analyze unique key conflict; do not retry blindly |
| `23514` | `check_violation` | Fix data/logic; do not retry identical input |

Drivers may wrap SQLSTATE in custom exceptions. Use structured error codes rather than matching English substrings in error messages.

## 15. Designing a Safe Version Column

A version strategy works only if **every write path capable of modifying the row maintains the version properly**.

### 15.1. Rules to Enforce Uniformly

1. Every row starts with an initial version, e.g., 1.
2. Every update affecting protected data must increment the version.
3. Every application update must check the version it previously read.
4. Never let another script or service update the row without incrementing version.
5. Handle deleted or nonexistent rows.
6. If using an integer version, choose a sufficiently large type such as `BIGINT`.
7. Bulk updates, migrations, and background jobs must also adhere to the policy.

### 15.2. Using a Trigger to Increment Version?

Triggers can auto-increment version when rows change, yet require careful design: if a trigger increments version while the application also increments it, it can increment twice; if a statement fails to check version, a trigger **does not automatically prevent lost updates**.

The core requirement remains a conditional write statement like:

```sql
WHERE product_id = $id
  AND version = $expected_version
```

A trigger can only assist metadata maintenance; it does not replace compare-and-swap.

### 15.3. Avoid Using updated_at as Version Without Understanding Resolution

Timestamps can work for optimistic checks when updated reliably and compared accurately. However, timestamps can collide or be altered by system rules. A `BIGINT version` usually communicates intent more clearly and depends less on clock resolution.

### 15.4. Direct Updates Outside the Application

If a DBA runs:

```sql
UPDATE products
SET unit_price = 530000
WHERE product_id = 501;
```

without incrementing version, an application holding the old version may fail to detect the out-of-band change. Therefore, govern all write paths or centralize version increment logic carefully. Never allow arbitrary write paths to break the concurrency contract.

## 16. Testing Both Strategies with Two Sessions

To see the difference clearly, open **two independent PostgreSQL connections** (two SQL tabs or two terminals). You cannot thoroughly test contention by running statements sequentially in one session.

### 16.1. Testing Pessimistic Locking

Create data:

```sql
CREATE TABLE stock_demo (
    product_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);

INSERT INTO stock_demo VALUES (1, 1);
```

**Session A:**

```sql
BEGIN;

SELECT quantity
FROM stock_demo
WHERE product_id = 1
FOR UPDATE;

-- Pause here, do not COMMIT yet.
```

**Session B:**

```sql
BEGIN;

SELECT quantity
FROM stock_demo
WHERE product_id = 1
FOR UPDATE;

-- This command must wait for Session A to release the lock.
```

**Return to Session A:**

```sql
UPDATE stock_demo
SET quantity = quantity - 1
WHERE product_id = 1
  AND quantity >= 1;

COMMIT;
```

Once A commits, B resumes. Under `READ COMMITTED`, B sees the appropriate updated row version after waiting. If B executes a conditional update `quantity >= 1`, it cannot decrement further because quantity is now 0.

### 16.2. Testing Optimistic Version Checking

Create table:

```sql
CREATE TABLE version_demo (
    item_id BIGINT PRIMARY KEY,
    item_name TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1
);

INSERT INTO version_demo (item_id, item_name)
VALUES (1, 'Draft');
```

Both A and B read `version = 1`.

**Session A:**

```sql
UPDATE version_demo
SET item_name = 'Edit by A',
    version = version + 1
WHERE item_id = 1
  AND version = 1
RETURNING item_id, item_name, version;
```

A receives one row, version becomes 2.

**Session B:**

```sql
UPDATE version_demo
SET item_name = 'Edit by B',
    version = version + 1
WHERE item_id = 1
  AND version = 1
RETURNING item_id, item_name, version;
```

B receives **0 rows**. This is a conflict detected at write time.

If A has not committed yet and B runs the statement, B may wait per write-locking rules; after A commits, PostgreSQL under `READ COMMITTED` re-evaluates the update condition against the new row and B still fails to match version 1. If A rolls back, B can update successfully because version 1 remains.

### 16.3. Do Not Share Test Data with Production

Testing locks and transactions requires isolated data, proper permissions, and a controlled environment. Never intentionally hold locks or induce deadlocks on production tables to learn.

## 17. Choosing a Strategy by Scenario

| Scenario | Approach to Consider | Reason |
|---|---|---|
| User opens form, edits for minutes, then saves | Optimistic version | Does not hold transactions/locks while user thinks |
| Decrementing one unit of stock | `UPDATE ... WHERE quantity >= 1` | Checks and decrements on the same row in one statement |
| Transferring money between two accounts | Pessimistic lock in short transaction, or carefully designed conditional update | Needs control over two rows and money invariants |
| Workers pulling jobs from a queue | `FOR UPDATE SKIP LOCKED` combined with lease/state | Other workers skip jobs already being processed |
| Multiple people editing one document, low conflict | Optimistic version | Detects conflicts and prompts merge when needed |
| Booking a unique seat | `UNIQUE` on seat/event in transaction; optionally lock per design | Unique constraint serves as direct line of defense |
| Multi-row invariants | Lock parent row or `SERIALIZABLE` with retry and suitable constraints | Single-row version may be insufficient |
| Very large batch updates | Chunking, planned locking, isolation evaluation | Avoids holding locks too long and causing bottlenecks |

### 17.1. Decision Questions

Before choosing, ask:

1. How often do conflicts happen?
2. How long does a user hold read data before writing?
3. Is rejecting a request to reload acceptable?
4. Does an operation touch one row or multiple rows?
5. Can conditions be expressed directly in `UPDATE` or `UNIQUE`?
6. How many write paths exist, and do all obey the same rules?
7. On timeout, deadlock, or serialization failure, can the application retry safely?
8. Must invariants be protected across multiple rows or multiple services?

## 18. Common Misconceptions

| Misconception | Consequence | Correct Understanding |
|---|---|---|
| "`FOR UPDATE` locks the entire table." | Misunderstands concurrency for other sessions | It locks selected rows with the corresponding row lock mode |
| "`SELECT FOR UPDATE` outside a transaction keeps locking until the next UPDATE." | Lock can be released immediately when the autocommit statement ends | Locking read and update must be in the same transaction |
| "Using row locks prevents deadlocks." | Transactions can still lock multiple rows in different orders | Standardize lock order and handle deadlocks |
| "Optimistic locking uses no database locks." | Misunderstands execution mechanics | UPDATE still acquires brief write locks in the DB; the app simply avoids holding locks while users edit |
| "Having a version column is enough." | Any write path forgetting to increment version still causes lost updates | All write paths must honor the version contract |
| "UPDATE returning 0 rows succeeded because there was no SQL error." | Application falsely reports save success | Distinguish conflict, not-found, and unmet condition |
| "After conflict, just grab the new version and resend the old payload." | Can overwrite newer changes | Reload fresh data and merge per user intent |
| "Per-row versions prevent write skew." | Multi-row invariants can still break | Use shared locks, constraints, or SERIALIZABLE as needed |
| "Timestamp is always a unique version." | Resolution limits/collisions or inconsistent updates can happen | Integer versions are usually clearer |
| "SERIALIZABLE and optimistic locking are the same." | Confuses DB isolation with app version conventions | They can complement each other and guard different scopes |
| "Retries only need to re-run the UPDATE." | Skips checks and decisions based on old state | Retry the entire transaction when a transaction was aborted |
| "SKIP LOCKED guarantees FIFO." | Older locked jobs can be skipped | It is a work-distribution tool, not a strict ordering guarantee |

## 19. Design and Implementation Process

### Step 1. Identify Resources and Invariants

State clearly which rows or row sets need protection. Examples: inventory per `product_id` is non-negative; each seat per event is sold once; profiles cannot overwrite changed versions.

### Step 2. Choose Mechanisms at the Right Scope

- Single row and simple condition: consider conditional `UPDATE`.
- A few rows needing read then update: consider `SELECT FOR UPDATE`.
- Long-open forms, rare conflicts: consider a version column.
- Business uniqueness: use `UNIQUE` or a unique partial index.
- Multi-row invariants: consider shared locks, `SERIALIZABLE` isolation, and retries.

### Step 3. Define Conflict Behavior

The application must define what 0 updated rows means, whether to reload, whether to merge fields, and what message to return. Never leave the client guessing.

### Step 4. Define Timeouts and Retries

Configure lock wait limits, transaction durations, retry counts, and backoff. Retries must rely on error classification, never blanket catching of all exceptions.

### Step 5. Audit All Write Paths

APIs, background jobs, imports, admin scripts, and migrations can all modify data. If one write path skips versioning or locking protocols, protection is incomplete.

### Step 6. Test Concurrently

Open multiple sessions and reproduce lost updates, lock waits, version conflicts, deadlocks, and retries. Verify final states against invariants rather than merely seeing that SQL ran without syntax errors.

### Step 7. Monitor Post-Deployment

Measure lock waits, deadlocks, conflict rates, retry counts, transaction durations, 0-row updates, and how often users must reload forms. Tune strategy with real metrics.

## 20. Self-Check Exercises

### Exercise 1. Identifying Lost Update

Initial balance is 1,000. A and B both read the balance. A wants to deduct 100, B wants to deduct 200. Both write back the balance computed from the value they read.

**Question:** If B writes after A, what can the final result be? Why is it wrong?

**Answer:** It can be 800 instead of 700, because B overwrote A's result using a calculation from a stale snapshot.

### Exercise 2. Choosing a Strategy for a Form

A staff member opens a product description edit form and may leave it open for 10 minutes before saving. Should you hold `SELECT FOR UPDATE` for the whole 10 minutes?

**Answer:** No. Holding transactions and locks long causes waits, ties up connections, and raises deadlock risk. Using a version column to detect changes at save time is usually much better.

### Exercise 3. Reading Optimistic Update Results

The statement `UPDATE ... WHERE id = 5 AND version = 3 RETURNING *` returns 0 rows.

**Question:** What should the application conclude?

**Answer:** No row matched the condition. Either the row does not exist or version is no longer 3. Query/check the new state per policy; never report save success.

### Exercise 4. Explaining NOWAIT

One session locked a row using `FOR UPDATE`. Another session runs `FOR UPDATE NOWAIT`.

**Question:** What happens?

**Answer:** The second session does not wait; PostgreSQL returns an error if the row holds a conflicting lock. Inside an explicit transaction, roll back or roll back to a savepoint before proceeding.

### Exercise 5. Last Unit of Stock

Table `inventory` has `quantity = 1`. Two sessions run the same query:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 501
  AND quantity >= 1
RETURNING quantity;
```

**Question:** Can both decrement to -1 assuming no other design flaws?

**Answer:** In PostgreSQL with conditional updates on the same row, competing updaters are coordinated by write locks; the second statement evaluates its condition on the appropriate row version after waiting. Once quantity is 0, the condition is false and no row is updated. `CHECK (quantity >= 0)` provides an additional guardrail.

### Exercise 6. Why Increment Version in the Same UPDATE?

An application checks version with `SELECT`, then runs an `UPDATE` without a version condition, and increments version in a separate statement.

**Question:** Does this stop two sessions from both writing?

**Answer:** No. Two sessions can both pass the check before either writes. Both `WHERE version = expected` and `version = version + 1` must be inside the same atomic `UPDATE`.

### Exercise 7. Does Per-Row Version Prevent Write Skew?

Two doctors each have their own row and version. Both see two doctors on call, and each updates their own row with the matching version to go off call.

**Question:** What can happen?

**Answer:** Both updates on different rows can succeed, leaving no one on call. Per-row versions do not protect multi-row invariants; use shared locks or `SERIALIZABLE` with retries and business checks.

### Exercise 8. Deadlock

Session A locks row 1 then waits for row 2. Session B locks row 2 then waits for row 1.

**Question:** How do you reduce the risk?

**Answer:** Require all transactions to lock in the same order, e.g., ascending ID; keep transactions short and handle `40P01` by retrying the whole transaction when safe.

### Exercise 9. Stale Form Data

A changes product price from 500,000 to 520,000. B read the old price and intends only to edit the description. Whole-row optimistic locking rejects B's update.

**Question:** Is this necessarily a bug?

**Answer:** No. It is a conflict detected according to the whole-row version policy. The application can reload the new price and merge the description field if business rules allow, instead of overwriting the whole stale payload.

### Exercise 10. Choosing a Mechanism

Workers pick ready jobs from a queue; multiple workers run concurrently and must not wait on the same job.

**Question:** Which PostgreSQL option helps?

**Answer:** `FOR UPDATE SKIP LOCKED` skips rows currently locked so other workers take other rows. Pair it with statuses/leases and abandoned-job recovery; it does not guarantee strict FIFO.

### Exercise 11. Comparing with SERIALIZABLE

An application uses a version column to update single-row profiles. Can you ignore all isolation concerns for other transactions in the system?

**Answer:** No. The version column only protects updates adhering to the version condition on those rows. Multi-row invariants or other transactions still need appropriate isolation, locks, and constraints.

### Exercise 12. Multiple Choice

Which statement is most accurate?

A. `SELECT FOR UPDATE` keeps its lock after autocommit finishes so a later UPDATE can reuse it.

B. Optimistic locking detects conflicts by checking version in the UPDATE statement.

C. Having a version column is enough even if another script updates without incrementing version.

D. `SKIP LOCKED` guarantees workers always pick the oldest job.

**Answer:** **B**. A is false because locks release when the transaction ends; C is false because all write paths must respect version; D is false because locked rows can be skipped.

## 21. Summary

**Pessimistic locking** and **optimistic version checking** are two ways to coordinate updates when multiple sessions access data concurrently:

- **Pessimistic locking** acquires locks before reading-and-modifying, forcing competing transactions on the row to wait or fail. Keep transactions short, lock the right scope, standardize lock ordering, and handle deadlocks/timeouts.
- **Optimistic version checking** records the version read and updates only if the current version still matches. `UPDATE ... WHERE id = ? AND version = ?` must increment version in the same operation; updating 0 rows is a conflict to resolve.
- **Conditional updates** such as decrementing inventory when `quantity >= 1` can concisely protect single-row invariants without reading beforehand.
- **Integrity constraints remain essential.** Locks and versions do not replace PK, FK, UNIQUE, CHECK, idempotency, or multi-row invariant enforcement.
- **Isolation levels and applications work together.** Per-row versioning does not stop write skew; multi-row invariants may need shared locks or SERIALIZABLE and retries.
- **Conflicts must receive proper responses.** Never overwrite with stale payloads after conflicts, never report success on 0-row UPDATEs, and never blindly retry non-idempotent transactions.

Start from **business invariants and concurrent access patterns**: which resources are contended, how long users hold read data, how often conflicts happen, and whether the app can merge or must reject. From there choose pessimistic locking, optimistic versioning, or conditional updates, then test across multiple sessions to prove the final state remains valid.
