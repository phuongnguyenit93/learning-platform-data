# Concurrency Contention and the Risks of Check-Then-Write in SQL

Two users, two order-processing threads, or two sync workers can attempt to **create or modify the same record at nearly the same instant**. If each process performs a **pre-check** first and then decides what to **write** based on that result, the check result may **no longer hold true at write time**.

This is a classic concurrency problem commonly called a **race condition** or **TOCTOU** (*time-of-check to time-of-use*). In SQL, it arises when a developer writes:

```text
If order code does not exist:
    INSERT that order code
If order code already exists:
    UPDATE that order code
```

Each process may act accurately on its own `SELECT` result, yet **two processes running concurrently** trigger unique key violations, overwrite newer data, double-count tasks, or lose a counter increment.

**The goal of this lesson** is not merely knowing `UPSERT` or `MERGE` syntax, but understanding:

- Why **`SELECT` check followed by `INSERT/UPDATE`** is not atomic across multiple sessions.
- Which risks `UNIQUE` keys and transactions solve, and **which ones they do not**.
- How PostgreSQL uses `INSERT ... ON CONFLICT DO NOTHING / DO UPDATE` to resolve key collisions.
- Why `ON CONFLICT DO UPDATE` can still overwrite newer data if there is **no update guard rule**.
- When to use **row locking**, **optimistic locking**, **`SERIALIZABLE` isolation**, **full-transaction retries**, or idempotency design.
- Why `MERGE` across different DBMSs **does not automatically carry identical concurrency guarantees**.

This lesson belongs to the **Upsert and MERGE** chapter, **Database SQL** module, with primary examples in **PostgreSQL**. To practice the concurrent sections, you need **two separate database connections** (Session A and Session B) against a test database.

## 1. Context: One Business Code Must Have At Most One Record

Suppose an application ingests orders from partners. Each order has:

- `tenant_id`: tenant/organization unit.
- `external_code`: partner-supplied order code.
- `amount`, `order_status`: business attributes.
- `source_version`: upstream source version.
- `order_id`: internal primary key.

Identity rule:

> Within **each tenant**, one `external_code` must correspond to **at most one order**.

Therefore, the business key is the **pair `(tenant_id, external_code)`**, not `external_code` alone.

Two workers can receive the same event:

```text
Worker A receives: tenant=7, code=WEB-002
Worker B receives: tenant=7, code=WEB-002
```

A naive implementation:

```sql
-- Step 1.
SELECT 1
FROM orders
WHERE tenant_id = 7
  AND external_code = 'WEB-002';

-- If no row found, Step 2.
INSERT INTO orders (
    tenant_id,
    external_code,
    amount
)
VALUES (7, 'WEB-002', 150000);
```

With a single worker, this appears to work. With two workers running simultaneously, both can observe **"not found"** and both try to insert.

The issue is not that `SELECT` malfunctioned. The issue is that `SELECT` **does not establish exclusivity** over a key that has no existing row to lock.

## 2. Three Concepts to Distinguish

### 2.1. Statement Atomicity

In PostgreSQL, a single standard `INSERT`/`UPDATE` statement is transactionally atomic in its effect: it is not committed halfway if the statement ultimately fails a constraint check.

However:

```sql
SELECT ...;
INSERT ...;
```

are **two separate statements**. Having the first statement read state **does not make the decision across both statements atomic**.

### 2.2. Transaction Atomicity

`BEGIN ... COMMIT` groups statements into a transaction. Transactions allow changes to **commit together** or **roll back together**, yet **do not automatically prevent two concurrent transactions from reading the same stale state and deciding to write duplicates**.

For instance, two transactions both running:

```sql
BEGIN;
SELECT ... WHERE key = ...;
-- sees absence
INSERT ...;
COMMIT;
```

can still both pass the `SELECT` step while the key does not exist yet.

### 2.3. Business Key Integrity

A database `PRIMARY KEY` or `UNIQUE` constraint is the guardrail ensuring **two rows with the same unique key cannot both commit** in a normal table, per constraint semantics.

Without a unique constraint on the business key, both `INSERT`s succeed and create **two duplicate-code rows**. With `UNIQUE`, one write waits on the other transaction and then succeeds or raises a conflict depending on commit/rollback outcome and SQL structure.

**`UNIQUE` guards final data integrity; `ON CONFLICT` defines how to react when a collision occurs.**

## 3. Creating the PostgreSQL Hands-On Dataset

Create the tables below only in a **practice database**. Subsequent concurrent snippets use these exact tables.

### 3.1. Orders Table

```sql
CREATE TABLE lesson292_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    external_code VARCHAR(40) NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    order_status VARCHAR(20) NOT NULL
        CHECK (order_status IN ('NEW', 'PAID', 'CANCELLED')),
    source_version INTEGER NOT NULL
        CHECK (source_version >= 1),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT lesson292_orders_business_uk
        UNIQUE (tenant_id, external_code)
);
```

There are **two keys**:

- `order_id`: internal DBMS-generated key.
- `(tenant_id, external_code)`: **business key** identifying an order from the source.

If partner A and partner B both send `WEB-001` under different tenants, those are **two distinct orders**. `UNIQUE (tenant_id, external_code)` allows them to coexist.

### 3.2. Inserting One Existing Order

```sql
INSERT INTO lesson292_orders (
    tenant_id,
    external_code,
    amount,
    order_status,
    source_version
)
VALUES
    (7, 'WEB-001', 100000.00, 'NEW', 1);
```

The table holds one row for `(7, 'WEB-001')`. Key `'WEB-002'` does **not exist yet** before running the upcoming exercises.

### 3.3. Reading State by Business Key

```sql
SELECT
    order_id,
    tenant_id,
    external_code,
    amount,
    order_status,
    source_version
FROM lesson292_orders
ORDER BY tenant_id, external_code;
```

**Do not predict auto-generated `order_id` values.** Actual values can have gaps from inserts, experiments, errors, or rollbacks.

### 3.4. Counter Table and Task Log Table

We will also use two separate tables for two distinct contention scenarios:

```sql
CREATE TABLE lesson292_counters (
    counter_name VARCHAR(50) PRIMARY KEY,
    counter_value BIGINT NOT NULL CHECK (counter_value >= 0)
);

INSERT INTO lesson292_counters (counter_name, counter_value)
VALUES ('paid_events', 0);

CREATE TABLE lesson292_request_log (
    request_key VARCHAR(80) PRIMARY KEY,
    request_status VARCHAR(20) NOT NULL
        CHECK (request_status IN ('IN_PROGRESS', 'DONE', 'FAILED')),
    result_code VARCHAR(80),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at TIMESTAMPTZ
);
```

`lesson292_counters` illustrates **lost updates**. `lesson292_request_log` illustrates **idempotency keys** and retried requests.

## 4. Race Condition: Two Sessions Both Observing "Not Found"

Suppose the database is in its initial state without order `(7, 'WEB-002')`.

Open **two separate SQL windows / two separate connections**. Both must connect to the same database, yet **not share the same connection**.

### 4.1. Timeline Leading to the Error

| Time | Session A | Session B |
|---:|---|---|
| T1 | `BEGIN` | |
| T2 | `SELECT ... WEB-002` → **0 rows** | |
| T3 | | `BEGIN` |
| T4 | | `SELECT ... WEB-002` → **0 rows** |
| T5 | `INSERT ... WEB-002` → uncommitted | |
| T6 | | `INSERT ... WEB-002` → **waits on A** |
| T7 | `COMMIT` | |
| T8 | | Receives `UNIQUE` key violation |
| T9 | | `ROLLBACK` |

At T2 and T4, both `SELECT` queries **were accurate** for each transaction's visible state. Yet at write time, two `INSERT`s cannot create the same unique key.

### 4.2. Session A: Begin and Check

Run in Session A:

```sql
BEGIN;

SELECT order_id
FROM lesson292_orders
WHERE tenant_id = 7
  AND external_code = 'WEB-002';
```

Expected result: **0 rows**.

**Do not commit or roll back yet** so transaction A stays open.

### 4.3. Session B: Begin and Check

Run in Session B:

```sql
BEGIN;

SELECT order_id
FROM lesson292_orders
WHERE tenant_id = 7
  AND external_code = 'WEB-002';
```

Result is also **0 rows**.

### 4.4. Session A: Insert Without Committing

```sql
INSERT INTO lesson292_orders (
    tenant_id,
    external_code,
    amount,
    order_status,
    source_version
)
VALUES (7, 'WEB-002', 150000.00, 'NEW', 1);
```

Session A has inserted inside its transaction, uncommitted.

### 4.5. Session B: Attempt to Insert the Same Key

```sql
INSERT INTO lesson292_orders (
    tenant_id,
    external_code,
    amount,
    order_status,
    source_version
)
VALUES (7, 'WEB-002', 150000.00, 'NEW', 1);
```

While Session A remains open, Session B **blocks waiting** to learn whether a uniqueness conflict materializes.

Return to Session A:

```sql
COMMIT;
```

Once A commits, B's `INSERT` is **rejected by `UNIQUE (tenant_id, external_code)`**. PostgreSQL raises an error such as "duplicate key value violates unique constraint".

Finish Session B:

```sql
ROLLBACK;
```

### 4.6. What If A Rolls Back Instead?

If at T7 Session A runs `ROLLBACK` instead of `COMMIT`, A's uncommitted `WEB-002` row disappears. The waiting Session B **unblocks and inserts successfully**, barring unrelated failures.

The right mental model:

- `UNIQUE` arbitrates concurrent writes competing for the same key.
- An earlier `SELECT` result **does not guarantee** the outcome of a subsequent `INSERT`.
- Lock waits, duplicate errors, and retries are **normal cases to design for**, not rare anomalies.

### 4.7. Cleaning Practice Data Between Scenarios

The scenario above left A's `WEB-002` order in the table. To reset to the "absent" state, run **only in the practice database**:

```sql
DELETE FROM lesson292_orders
WHERE tenant_id = 7
  AND external_code = 'WEB-002';
```

Never run this delete on production data. Subsequent sections use fresh codes like `WEB-003` so examples do not depend on which prior scenarios you ran.

## 5. Why Wrapping SELECT Then INSERT in BEGIN/COMMIT Is Still Not Enough

Many developers believe:

```sql
BEGIN;

SELECT 1
FROM lesson292_orders
WHERE tenant_id = 7
  AND external_code = 'WEB-003';

-- If absent:
INSERT INTO lesson292_orders (...);
COMMIT;
```

is already "concurrency-safe" because it lives inside a transaction.

However, **transactions group mutations**, without automatically guaranteeing **only one transaction can observe "absent" and decide to insert**.

Under PostgreSQL's default `READ COMMITTED` isolation level:

- Each statement sees a snapshot of committed data as of statement start, plus that transaction's own uncommitted changes.
- Two `SELECT`s across two sessions can both observe the key as absent.
- `INSERT`'s `UNIQUE` check still coordinates with concurrent transactions, even when the conflicting row was invisible to the earlier `SELECT`'s snapshot.

**The key question is not "did I call BEGIN?", but "what arbitrates key exclusivity when two transactions write concurrently?"**

## 6. The INSERT ... SELECT ... WHERE NOT EXISTS Trap

To avoid writing separate `SELECT` and `INSERT`, some combine them into **one statement**:

```sql
INSERT INTO lesson292_orders (
    tenant_id,
    external_code,
    amount,
    order_status,
    source_version
)
SELECT
    7,
    'WEB-003',
    80000.00,
    'NEW',
    1
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson292_orders
    WHERE tenant_id = 7
      AND external_code = 'WEB-003'
);
```

In a single session, this behaves as expected: insert if absent; emit zero rows if present.

**Yet `NOT EXISTS` does not lock a key that does not exist yet.** Under concurrency, two statements can both evaluate `NOT EXISTS` as TRUE against their read snapshots, and both attempt insertion.

Without `UNIQUE`, you risk **two rows sharing the same business key**. With `UNIQUE`, one succeeds while the other hits a conflict error.

Thus:

> **Combining check and write into one statement does not automatically equal a race-safe UPSERT mechanism.**

A common mistake is thinking `NOT EXISTS` replaces `UNIQUE`. In reality, the target table's unique constraint remains the core safeguard.

### 6.1. NOT IN Does Not Solve It Either

Writing:

```sql
WHERE external_code NOT IN (
    SELECT external_code
    FROM lesson292_orders
)
```

still leaves a race window between evaluation and write; additionally, `NOT IN` carries `NULL` traps if the subquery contains any missing value. Concurrency races cannot be fixed by swapping `NOT EXISTS` for `NOT IN`.

### 6.2. Do Not Use SELECT COUNT(*) = 0 as a "Lock"

```sql
SELECT COUNT(*)
FROM lesson292_orders
WHERE tenant_id = 7
  AND external_code = 'WEB-003';
```

`COUNT = 0` is merely an observation from a read snapshot, **not an exclusive lock** reserving code `WEB-003`. Changing `EXISTS` to `COUNT` does not remove the TOCTOU risk.

## 7. PostgreSQL Mechanism: INSERT ... ON CONFLICT DO NOTHING

When the requirement is:

> Create if code does not exist; if already present, **leave unchanged** without raising a duplicate error.

write a **conflict-ignoring UPSERT**:

```sql
INSERT INTO lesson292_orders (
    tenant_id,
    external_code,
    amount,
    order_status,
    source_version
)
VALUES (
    7, 'WEB-004', 95000.00, 'NEW', 1
)
ON CONFLICT (tenant_id, external_code)
DO NOTHING
RETURNING
    order_id,
    tenant_id,
    external_code;
```

Key points:

1. `ON CONFLICT (tenant_id, external_code)` names the unique key/constraint used to detect collisions.
2. `DO NOTHING` skips inserting a conflicting row.
3. `RETURNING` returns only rows **actually inserted**.
4. If the code already exists, the statement completes cleanly with **0 `RETURNING` rows**.

### 7.1. Replaying the Same Event

Re-running the statement when `WEB-004` already exists:

- Creates no duplicate row.
- Does not overwrite `amount` or `order_status`.
- Returns no new row in `RETURNING` for that key.

This provides **idempotent insert** by business key. However, it guarantees only **at most one database record**. It does not prevent external side effects such as sending notifications, charging cards, or logging to external systems.

### 7.2. Two Concurrent INSERT DO NOTHINGs

Suppose two workers simultaneously insert `WEB-005`:

```sql
INSERT INTO lesson292_orders (
    tenant_id,
    external_code,
    amount,
    order_status,
    source_version
)
VALUES (
    7, 'WEB-005', 120000.00, 'NEW', 1
)
ON CONFLICT (tenant_id, external_code) DO NOTHING;
```

In PostgreSQL, unique-constraint coordination ensures at most one row is created for that key. One session waits on the other, then either inserts or skips depending on the competitor's transaction outcome.

**There is no guarantee that "worker A always wins"** or that connection order dictates the winner. If two workers carry **differing payloads**, `DO NOTHING` does not pick the better version: it keeps whichever won the first insert race, not necessarily the higher `source_version`.

### 7.3. Conflict Handling Must Be Backed by a Matching Index/Constraint

PostgreSQL `ON CONFLICT (tenant_id, external_code) DO NOTHING` requires a **matching unique index or unique constraint** to infer the conflict arbiter.

If the table lacks `UNIQUE(tenant_id, external_code)`, simply writing `ON CONFLICT (tenant_id, external_code)` **does not invent uniqueness**.

It raises an error such as "there is no unique or exclusion constraint matching the ON CONFLICT specification".

### 7.4. DO NOTHING Does Not Mask All Errors

`DO NOTHING` is not `IGNORE ALL ERRORS`. It does not ignore:

- `NOT NULL` violations.
- `CHECK (amount >= 0)` violations.
- Foreign key violations.
- Type casting errors.
- Permission errors.
- Transaction/concurrency failures.

Inspect actual error codes and build proper retry logic instead of lumping every failure into "record already exists".

## 8. ON CONFLICT DO UPDATE: Insert or Update on the Same Key

If the rule is:

> Create the order if absent; update its data if already present.

use `ON CONFLICT ... DO UPDATE`:

```sql
INSERT INTO lesson292_orders AS target (
    tenant_id,
    external_code,
    amount,
    order_status,
    source_version
)
VALUES (
    7, 'WEB-001', 125000.00, 'PAID', 2
)
ON CONFLICT (tenant_id, external_code)
DO UPDATE SET
    amount = EXCLUDED.amount,
    order_status = EXCLUDED.order_status,
    source_version = EXCLUDED.source_version,
    updated_at = CURRENT_TIMESTAMP
RETURNING
    order_id,
    external_code,
    amount,
    order_status,
    source_version;
```

Because `WEB-001` already exists, this updates that row.

### 8.1. What Is EXCLUDED?

In PostgreSQL, `EXCLUDED` is a special pseudo-relation holding the **values of the row proposed for insertion** that triggered a conflict.

For example:

- `target.amount`: current value on the target row inside `DO UPDATE`.
- `EXCLUDED.amount`: incoming value `125000` passed to `INSERT`.
- `EXCLUDED.source_version`: incoming version `2`.

`EXCLUDED` is built-in PostgreSQL syntax, not a table you create yourself.

### 8.2. Why Does One Statement Handle Races Better?

With a proper unique key, `INSERT ... ON CONFLICT DO UPDATE` lets the database coordinate **insert if absent** or **update on conflict** inside a single statement, rather than the app running `SELECT` and choosing a separate write command.

Under PostgreSQL `READ COMMITTED`, `ON CONFLICT DO UPDATE` has special handling: a conflicting row committed by a concurrent transaction can be updated after waiting, even if that row was not visible in the statement's initial read snapshot.

Still, **atomicity between INSERT and UPDATE branches does not make every business rule safe**. If two sources send older and newer payloads out of order, last-writer-wins overwrites remain wrong.

## 9. UPSERT Can Still Lose Newer Updates

Suppose the stored record currently holds:

```text
(tenant=7, external_code='WEB-001')
source_version = 5
amount = 180000
status = 'PAID'
```

Two events arrive out of order:

- Worker A receives **version 6**, `amount = 190000`.
- Worker B receives **version 4** late, `amount = 150000`.

If both execute an unconditional UPSERT:

```sql
ON CONFLICT (tenant_id, external_code)
DO UPDATE SET
    amount = EXCLUDED.amount,
    source_version = EXCLUDED.source_version
```

worker B overwrites `190000/version 6` with `150000/version 4` if processed afterward. `UNIQUE` remains completely satisfied: there is **only one row**. Yet **its content is wrong because the newer version was lost**.

### 9.1. Adding a Version Comparison Guard in DO UPDATE

When business policy is "**accept only `source_version` strictly greater than stored version**":

```sql
INSERT INTO lesson292_orders AS target (
    tenant_id,
    external_code,
    amount,
    order_status,
    source_version
)
VALUES (
    7, 'WEB-001', 190000.00, 'PAID', 6
)
ON CONFLICT (tenant_id, external_code)
DO UPDATE SET
    amount = EXCLUDED.amount,
    order_status = EXCLUDED.order_status,
    source_version = EXCLUDED.source_version,
    updated_at = CURRENT_TIMESTAMP
WHERE target.source_version < EXCLUDED.source_version
RETURNING
    order_id,
    external_code,
    amount,
    source_version;
```

If target is at version 5, this advances it to 6.

If a version 4 or version 6 message arrives **after target reached version 6**, `target.source_version < EXCLUDED.source_version` evaluates false and **skips overwriting**.

### 9.2. Meaning of WHERE Inside DO UPDATE

`WHERE` inside `DO UPDATE` decides **whether to actually update the conflicting row**. In PostgreSQL, locating and locking the conflicting row can happen before evaluating this predicate.

When the predicate is FALSE:

- The existing row is not modified by that branch.
- The row does not appear in `RETURNING`.
- Never infer from an empty `RETURNING` that "the code did not exist": it may simply be an **older source record that was skipped**.

### 9.3. Source Versions Must Be Trustworthy

Checking for a higher `source_version` only works if the upstream source guarantees **consistent per-key version ordering**. Never arbitrarily rely on:

- Timestamps from two machines with clock skew.
- `stage_id`s generated in separate regions without global order.
- "Receipt date" when events can arrive late.
- Version counters that get reused or reset improperly.

When **versions match yet payloads differ**, enforce an explicit conflict/error policy rather than blindly accepting the "last arriving record".

### 9.4. One UPSERT Is Not Enough for Multi-Step Workflows

If processing an order requires all of:

1. Updating the order.
2. Deducting inventory.
3. Writing ledger entries.
4. Sending notifications.

then `ON CONFLICT` on the orders table guards only that order write. You still need **multi-table transactions**, **idempotency for every side effect**, and reliable event publishing. Never assume one order UPSERT makes a distributed workflow atomic.

## 10. Lost Update: Check-Then-Write Can Drop an Increment

A second race pattern is not **key duplication**, but **lost updates**.

`lesson292_counters` starts with:

```text
counter_name = 'paid_events'
counter_value = 0
```

Two workers both want to increment the counter upon processing different PAID events.

### 10.1. Anti-Pattern: Read Into App, Then Write Absolute Value

```text
A: SELECT counter_value → 0
B: SELECT counter_value → 0
A: UPDATE ... SET counter_value = 1
B: UPDATE ... SET counter_value = 1
Final result: 1, should have been 2
```

In application SQL:

```sql
-- Separate read.
SELECT counter_value
FROM lesson292_counters
WHERE counter_name = 'paid_events';

-- App computes new_value = old_value + 1.

-- Write pre-computed value.
UPDATE lesson292_counters
SET counter_value = 1
WHERE counter_name = 'paid_events';
```

Because both workers read 0 and write 1, the second update **overwrites the first worker's increment**.

### 10.2. Right Pattern for Incrementing a Single-Row Counter

Move the arithmetic into the **UPDATE statement itself**:

```sql
UPDATE lesson292_counters
SET counter_value = counter_value + 1
WHERE counter_name = 'paid_events'
RETURNING counter_value;
```

When two sessions increment the same row this way under PostgreSQL `READ COMMITTED`, updates coordinate via row locks; after waiting for the first update to commit, the second applies `+ 1` on top of the committed row's current value.

When both updates **commit successfully** with no other interference, the counter advances by **two**, avoiding lost updates caused by stale app-side reads.

**Limitation:** if the same PAID event is redelivered twice, two increments still count **twice**. Fixing lost updates does not by itself solve **duplicate events / idempotency**.

### 10.3. Counter Upsert Pattern: Create If Absent, Increment If Present

```sql
INSERT INTO lesson292_counters AS c (
    counter_name,
    counter_value
)
VALUES ('successful_imports', 1)
ON CONFLICT (counter_name)
DO UPDATE SET
    counter_value = c.counter_value + EXCLUDED.counter_value
RETURNING
    counter_name,
    counter_value;
```

- If `successful_imports` does not exist yet: creates it with value 1.
- If it already exists: adds `EXCLUDED.counter_value` onto the stored balance.

Compare with:

```sql
-- Wrong when the goal is accumulation:
SET counter_value = EXCLUDED.counter_value
```

That flawed assignment **resets to 1** on every conflict instead of incrementing.

### 10.4. Counters Can Drift From Business Reality Without Event Tracking

A `+1` counter cannot tell the first execution apart from a retry of the same event. For payments and orders, attach a **unique event ID** and increment only when that event ID is recorded for the first time inside the same transaction.

## 11. Optimistic Locking: Detecting Concurrent Row Edits

When an application needs to:

1. Read existing data.
2. Let a user edit it.
3. Save only if **no one else modified it** since the read.

use **optimistic locking** via an internal row version column.

Standalone profile table example:

```sql
CREATE TABLE lesson292_profiles (
    profile_id INTEGER PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL,
    row_version INTEGER NOT NULL DEFAULT 1
);

INSERT INTO lesson292_profiles (
    profile_id, display_name, row_version
)
VALUES (1, 'An', 1);
```

Two users read simultaneously:

```sql
SELECT display_name, row_version
FROM lesson292_profiles
WHERE profile_id = 1;
```

Both observe `row_version = 1`.

### 11.1. Session A Writes with Version Guard

```sql
UPDATE lesson292_profiles
SET
    display_name = 'An Nguyen',
    row_version = row_version + 1
WHERE profile_id = 1
  AND row_version = 1
RETURNING
    profile_id,
    display_name,
    row_version;
```

A succeeds; the row now has `row_version = 2`.

### 11.2. Session B Writes with Stale Version

```sql
UPDATE lesson292_profiles
SET
    display_name = 'An Tran',
    row_version = row_version + 1
WHERE profile_id = 1
  AND row_version = 1
RETURNING
    profile_id,
    display_name,
    row_version;
```

B no longer matches `row_version = 1`, so **0 rows are updated**.

The application must interpret 0 updated rows as an **edit conflict** (or missing record). Refresh state or notify the user instead of silently reporting success.

### 11.3. Distinction From source_version in UPSERT

- `row_version`: **internal row** version incremented on every local edit, guarding against stale form submissions.
- `source_version`: **upstream source** version determining which sync event is newer.

Both columns can coexist and should not be treated as identical. A record may be edited internally without changing its upstream source version.

### 11.4. Simultaneous Optimistic UPDATEs

If A and B both run `UPDATE ... WHERE row_version = 1` simultaneously, PostgreSQL serializes row access. Once one commits `row_version = 2`, the other under `READ COMMITTED` fails the predicate and updates 0 rows, so **both can never succeed on version 1**.

Under stricter isolation levels, the losing transaction may receive a serialization error instead of 0 rows. Applications must handle **both zero-row outcomes and transaction errors**.

## 12. SELECT FOR UPDATE: Locks Existing Rows, Not Absent Keys

A common reaction to check-then-write is adding:

```sql
BEGIN;

SELECT order_id
FROM lesson292_orders
WHERE tenant_id = 7
  AND external_code = 'WEB-006'
FOR UPDATE;

-- If absent then INSERT ...

COMMIT;
```

**In PostgreSQL, `SELECT ... FOR UPDATE` locks existing rows returned by the query**; it does not create a "gap lock" reserving key values that **do not exist yet**.

If `WEB-006` does not exist, both A and B receive **0 rows**, meaning there is no `WEB-006` row to lock. Both still race on `INSERT`.

### 12.1. When Is FOR UPDATE Useful?

When the row already exists and you need multi-step logic depending on its current values:

```sql
BEGIN;

SELECT
    order_id,
    amount,
    source_version
FROM lesson292_orders
WHERE tenant_id = 7
  AND external_code = 'WEB-001'
FOR UPDATE;

-- Evaluate business rules against the locked row.
-- UPDATE ... WHERE ...;
-- COMMIT or ROLLBACK.

ROLLBACK;
```

The selected row is locked for the duration of the transaction. Concurrent transactions requesting conflicting locks on that row wait.

However, `FOR UPDATE`:

- Does not fix flawed business predicates.
- Does not lock non-existent key values in PostgreSQL as "empty-row locks".
- Does not automatically lock child tables or external systems.
- Can cause lock waits and deadlocks if transactions lock rows in inconsistent orders.

### 12.2. Locking an Existing "Anchor Row"

Another technique maintains a lock table keyed by tenant or parent resource; before check-then-write, the transaction **locks an existing anchor row** representing the scope to serialize.

Design illustration:

```sql
-- Assumes a tenants(tenant_id PRIMARY KEY) table exists.
BEGIN;

SELECT tenant_id
FROM tenants
WHERE tenant_id = 7
FOR UPDATE;

-- Every writer follows the convention of locking tenant=7 first,
-- before checking and writing order codes for that tenant.

COMMIT;
```

This technique **works only if every competing write path obeys the exact same convention**. It also serializes all operations for that tenant, creating a potential bottleneck.

Avoid building complex manual locking schemes when `UNIQUE + ON CONFLICT` cleanly solves the problem.

## 13. Transaction Isolation Levels: READ COMMITTED, REPEATABLE READ, SERIALIZABLE

The *isolation level* governs which concurrent read/write phenomena the DBMS permits or flags.

### 13.1. READ COMMITTED in PostgreSQL

This is PostgreSQL's default isolation level.

- Two `SELECT`s at different points in the same transaction can observe **newly committed changes from other transactions**.
- A `SELECT` seeing "code absent" does not guarantee it stays absent until `INSERT` runs.
- `UNIQUE` still arbitrates duplicate key insertions.

Do not view `READ COMMITTED` as "unprotected"; it enforces transactional consistency and row locking. Still, applications must account for races across multi-statement decisions.

### 13.2. REPEATABLE READ Does Not Replace UNIQUE

In PostgreSQL, `REPEATABLE READ` gives a consistent transaction-wide snapshot and blocks certain write anomalies. Yet two transactions both reading an absent key can still race on inserting that key, encountering waits, unique violations, or serialization failures.

**Keep unique constraints on business keys**; never replace them with assumptions about snapshots.

### 13.3. SERIALIZABLE and Serialization Failures

`SERIALIZABLE` guarantees that concurrently committed transactions yield results equivalent to some valid serial execution order.

In PostgreSQL, it **detects dangerous dependency cycles** and aborts one transaction with `serialization_failure` (SQLSTATE `40001`), rather than letting both commit with an unserializable outcome.

Standalone practice example:

```sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*)
FROM lesson292_orders
WHERE tenant_id = 7
  AND external_code = 'WEB-007';

-- Transaction write decision logic.
-- INSERT ... WHERE ...;

COMMIT;
```

Raising isolation **does not mean "never errors"**. On the contrary, when detecting contention, the DBMS expects the application to **retry the transaction**.

### 13.4. SERIALIZABLE Is Not a Substitute for UNIQUE

Even under `SERIALIZABLE`, "at most one row per business key" should be enforced via **`UNIQUE`**. PostgreSQL notes cases where concurrent serializable transactions inserting the same key can hit unique violations unless coordinated properly.

Never assume every unique conflict can blindly turn into a safe retry; distinguish:

- **Serialization/deadlock errors:** eligible for **full-transaction retries** per policy.
- **Unique errors:** indicate "record already exists" or a logic bug; handle per business semantics.
- **Data errors** (`CHECK`, `NOT NULL`, permissions): never fixable by blind retries.

## 14. Retrying Properly: Retry the Whole Transaction, Not Just the Last Statement

Suppose a transaction executes:

1. Read order state.
2. Check balance/inventory.
3. Compute discount.
4. Write order and balance.
5. Commit.

If PostgreSQL raises a serialization error at commit, never retry only the final `UPDATE` because decisions in steps 1–3 were computed from an invalidated snapshot.

**A safe retry re-runs the entire transaction logic from the start against fresh state**, if business rules permit.

### 14.1. Application-Layer Retry Skeleton

```text
for attempt in 1..MAX_RETRIES:
    BEGIN
    try:
        read required data
        recompute business decision
        execute INSERT/UPDATE/DELETE
        COMMIT
        report success
        break
    catch serialization_failure_or_deadlock:
        ROLLBACK
        if attempts remain: sleep with backoff then retry full transaction
        else: return transient failure
    catch business_or_validation_error:
        ROLLBACK
        report proper error; do not blindly retry
```

Production systems need:

- Bounded retry counts.
- Backoff with jitter so competing workers don't collide in lockstep.
- Checking DBMS error codes (SQLSTATE) rather than matching error message text.
- Preserving request/idempotency keys across retries.
- Avoiding repeated irreversible external calls (emails, charges, external APIs) on uncontrolled retry attempts.

### 14.2. Common PostgreSQL Error Codes

| SQLSTATE | Common Meaning | Handling |
|---|---|---|
| `23505` | `unique_violation` | Check business key and INSERT/UPSERT policy; do not blindly retry |
| `40001` | `serialization_failure` | Retry **whole transaction** when appropriate |
| `40P01` | `deadlock_detected` | Controlled transaction retry; review lock ordering |
| `23503` | `foreign_key_violation` | Fix referential data; never retry endlessly |
| `23514` | `check_violation` | Fix data/rules; do not just retry |
| `23502` | `not_null_violation` | Fix missing required fields; never retry endlessly |

Error codes are technical signals; whether an error is retryable still depends on **business context and transaction state**.

## 15. Does MERGE Solve TOCTOU Like ON CONFLICT?

`MERGE` lets you define actions depending on whether source rows are **MATCHED** or **NOT MATCHED** against target rows.

A standalone modern PostgreSQL example:

```sql
MERGE INTO lesson292_orders AS t
USING (
    VALUES (
        7,
        'WEB-008',
        78000.00::NUMERIC(12, 2),
        'NEW',
        1
    )
) AS s (
    tenant_id,
    external_code,
    amount,
    order_status,
    source_version
)
ON (
    t.tenant_id = s.tenant_id
    AND t.external_code = s.external_code
)
WHEN MATCHED THEN
    UPDATE SET
        amount = s.amount,
        order_status = s.order_status,
        source_version = s.source_version,
        updated_at = CURRENT_TIMESTAMP
WHEN NOT MATCHED THEN
    INSERT (
        tenant_id,
        external_code,
        amount,
        order_status,
        source_version
    )
    VALUES (
        s.tenant_id,
        s.external_code,
        s.amount,
        s.order_status,
        s.source_version
    );
```

`MERGE` expresses both branches in one statement. Yet **not all MERGE implementations share `INSERT ... ON CONFLICT DO UPDATE`'s concurrency mechanics**.

### 15.1. Crucial Difference in PostgreSQL

PostgreSQL documentation distinguishes `MERGE` from `INSERT ... ON CONFLICT`. With `MERGE`, if another transaction concurrently inserts a matching row, `WHEN NOT MATCHED THEN INSERT` **can raise a unique violation** rather than being guaranteed to automatically switch into `MATCHED UPDATE`.

In short:

- `ON CONFLICT DO UPDATE` is purpose-built around unique collisions with specific guarantees for **INSERT or UPDATE** in supported PostgreSQL scenarios.
- `MERGE` implements **multi-branch matching logic**, yet should not be treated as a drop-in concurrency-equivalent replacement for `ON CONFLICT`.

Thus, if the requirement is simply **high-concurrency unique-key UPSERT in PostgreSQL**, prefer `INSERT ... ON CONFLICT`. When multi-branch source/target logic is needed, `MERGE` works well alongside proper error/retry handling, constraints, and predicates.

### 15.2. MERGE with Duplicate Keys in Source

If `USING` contains **two rows matching the same target key**, a `MERGE` statement can attempt to affect **one target row multiple times** or trigger unexpected errors/effects depending on branch and DBMS.

Example source:

```text
(tenant=7, code=WEB-001, amount=100000)
(tenant=7, code=WEB-001, amount=120000)
```

When one representative version per code is required, before `MERGE`:

- Identify the proper business key.
- Select one representative source row via explicit precedence rules.
- Enforce version ordering.
- Let target unique constraints guard final integrity.

**MERGE does not invent a rule for "best source row" just because it has MATCHED/NOT MATCHED branches.**

### 15.3. MERGE Across Other DBMSs

| DBMS | Related Mechanism | Concurrency Notes |
|---|---|---|
| PostgreSQL | `INSERT ... ON CONFLICT` and `MERGE` | Do not treat `MERGE` as offering identical unique-UPSERT guarantees as `ON CONFLICT`; details depend on version |
| SQL Server | `MERGE`, `UPDATE`/`INSERT`, T-SQL locking | Has concurrency, plan, and version caveats; verify locking, isolation, and official advisories |
| Oracle Database | `MERGE` | Has specific unique, duplicate-source, and transaction rules; do not assume PostgreSQL parity |
| MySQL | `INSERT ... ON DUPLICATE KEY UPDATE` | No `ON CONFLICT`; multiple unique keys affect collision matching |
| SQLite | `INSERT ... ON CONFLICT DO UPDATE` | Partially similar syntax, yet locking, transactions, and engine differ from PostgreSQL |

Use only syntax supported by your **actual deployed version**; two DBMSs sharing the `MERGE` keyword do not guarantee identical concurrency behavior.

## 16. SQL Server MERGE and HOLDLOCK: Avoid Copy-Pasting Tricks Blindly

In SQL Server, discussions and guides often pair `MERGE` with locking hints like `HOLDLOCK` in UPSERT patterns to handle races on absent keys.

Principles to understand:

- `MERGE` runs under **SQL Server's locking and isolation model**, different from PostgreSQL.
- `HOLDLOCK` applies serializable-like range locking semantics to the targeted object in T-SQL, not a portable cross-DBMS SQL keyword.
- Correctness still depends on **unique indexes**, `ON` predicates, **lock ordering**, source structure, and workload.
- SQL Server `MERGE` carries documented correctness, performance, and version advisories; in some workloads, transactional `UPDATE` then `INSERT` with appropriate locks is easier to reason about.

**Never** bring `WITH (HOLDLOCK)` into PostgreSQL, and never assume adding one hint eliminates all races or lost updates.

When building on SQL Server, consult `MERGE` and T-SQL locking docs for your exact version rather than implicitly assuming PostgreSQL `ON CONFLICT` semantics.

## 17. Idempotency Keys: Preventing Duplicate Processing at the Request Level

`UNIQUE (tenant_id, external_code)` prevents **two orders with the same code**. Yet a single business request can trigger multiple effects:

```text
POST /charge
  ├── create processing record
  ├── write payment ledger entry
  ├── deduct balance
  └── send receipt
```

If a client resends the same request after a network drop, **you must not double-charge** merely because the client missed the first response.

One technique is an **idempotency key**: the client or system assigns a unique key representing **the same logical request**. `lesson292_request_log` uses `request_key PRIMARY KEY`.

### 17.1. Recording the Initial Execution

```sql
INSERT INTO lesson292_request_log (
    request_key,
    request_status
)
VALUES (
    'charge:tenant7:request-2026-001',
    'IN_PROGRESS'
)
ON CONFLICT (request_key) DO NOTHING
RETURNING request_key;
```

- Row returned in `RETURNING`: this worker **claimed** the key by creating the row.
- Zero rows returned: another request already claimed or concurrently inserted that key.

### 17.2. Claiming the Key Does Not Mean Business Work Succeeded

Suppose worker A inserts `IN_PROGRESS` and crashes **before charging or before setting DONE**. Worker B receives the same idempotency key:

- It must not blindly launch a second charge.
- It must not assume `IN_PROGRESS` means "completed successfully".
- You need lifecycle handling for **in-progress**, **done**, **failed**, **lease expiration**, and **crash recovery**.

When state lives in the same database, steps can share **a single transaction**. For external payment gateways, combine partner idempotency keys, the transactional outbox pattern, or equivalent coordination.

### 17.3. Same Key with Differing Payload Is a Business Conflict

If the first `request_key = K` asks to "charge 100,000" and a retry sends the same K asking to "charge 200,000", never silently return the cached result without checking.

Store a **payload hash/fingerprint or normalized request signature** to reject **reusing an idempotency key with altered parameters**.

### 17.4. Idempotent Insert Does Not Equal Idempotent Processing

```sql
INSERT ... ON CONFLICT DO NOTHING;
```

can be idempotent regarding **the inserted row**. Yet if every retry still executes:

```text
send email
call charge API
increment counter
```

outside the branch where insertion actually succeeded, side effects still duplicate.

**Preventing duplicate rows is only part of preventing duplicate processing, not the whole solution.**

## 18. Using UNIQUE on the Right Business Key and Minding NULLs

A `UNIQUE` constraint helps only when placed on the **right key**.

### 18.1. Key Combining Tenant and Source Code

Appropriate for our dataset:

```sql
UNIQUE (tenant_id, external_code)
```

With only:

```sql
UNIQUE (external_code)
```

tenant 7 and tenant 8 could not both use `WEB-001`, violating multi-tenant requirements.

Conversely, `UNIQUE(tenant_id)` alone allows only one order per tenant—far too narrow.

### 18.2. NULL and UNIQUE

In PostgreSQL, standard unique constraints treat `NULL` values as **distinct** during uniqueness checks, so a nullable column can hold multiple `NULL` rows without violating default uniqueness.

If `external_code` allows `NULL`:

```sql
UNIQUE (tenant_id, external_code)
```

does not by default restrict each tenant to one row with `NULL external_code`.

In our example, we declare:

```sql
tenant_id INTEGER NOT NULL,
external_code VARCHAR(40) NOT NULL
```

so the business key is **always populated**. PostgreSQL 15+ also offers `NULLS NOT DISTINCT` on unique indexes/constraints, though that is an explicit policy and not uniform across all DBMSs.

### 18.3. Key Normalization

`'web-001'` and `'WEB-001'` differ under many string comparisons and collations. If the source contract defines case-insensitivity, normalize consistently before writing, or align column types, indexes, and conflict targets.

Never apply `LOWER` arbitrarily if business rules are case-sensitive. Identity and comparison rules must stay consistent across **application, target table, unique index, and UPSERT**.

## 19. Partial Unique Indexes and "Unique Only Among Active Records"

Some systems soft-delete using `deleted_at`. A rule might state:

> Each `(tenant_id, external_code)` may have multiple archived deleted records, yet **at most one active record**.

PostgreSQL supports **partial unique indexes**:

```sql
-- Standalone illustrative model, separate from lesson292_orders.
CREATE TABLE lesson292_soft_orders (
    record_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    external_code VARCHAR(40) NOT NULL,
    amount NUMERIC(12, 2) NOT NULL,
    deleted_at TIMESTAMPTZ
);

CREATE UNIQUE INDEX lesson292_soft_orders_active_uk
    ON lesson292_soft_orders (tenant_id, external_code)
    WHERE deleted_at IS NULL;
```

Only rows with `deleted_at IS NULL` participate in this uniqueness constraint.

### 19.1. Conflict Target Must Match the Partial Unique Index

Common PostgreSQL syntax:

```sql
INSERT INTO lesson292_soft_orders AS t (
    tenant_id,
    external_code,
    amount,
    deleted_at
)
VALUES (
    7,
    'WEB-010',
    105000.00,
    NULL
)
ON CONFLICT (tenant_id, external_code)
    WHERE deleted_at IS NULL
DO UPDATE SET
    amount = EXCLUDED.amount
RETURNING record_id, amount;
```

`WHERE deleted_at IS NULL` in the **conflict target** lets PostgreSQL infer the matching partial unique index.

Distinguish this from `DO UPDATE ... WHERE ...`:

- `ON CONFLICT (columns) WHERE index_predicate`: selects **which partial index arbitrates conflicts**.
- `DO UPDATE SET ... WHERE update_condition`: decides **whether to update the matched conflicting row**.

Never swap those two predicates.

### 19.2. Soft Delete and Code Reuse

Once an active order receives a non-NULL `deleted_at`, the partial index permits inserting a fresh active row with the same code. That makes sense only when business rules **permit reusing codes** after logical deletion.

If order codes must remain globally unique across all history, **do not use a partial unique index** that allows reuse.

## 20. Single INSERT Containing Multiple Source Rows Sharing a Key

An incoming batch might contain:

```text
tenant=7, code=WEB-011, source_version=2
tenant=7, code=WEB-011, source_version=3
```

Even though `ON CONFLICT DO UPDATE` handles contention across separate statements, **one statement carrying duplicate conflict keys** is a separate hazard.

Risky example:

```sql
-- Can raise cardinality_violation when the same target row
-- is targeted for update multiple times in one statement.
INSERT INTO lesson292_orders (
    tenant_id,
    external_code,
    amount,
    order_status,
    source_version
)
VALUES
    (7, 'WEB-011', 100000.00, 'NEW', 2),
    (7, 'WEB-011', 120000.00, 'PAID', 3)
ON CONFLICT (tenant_id, external_code)
DO UPDATE SET
    amount = EXCLUDED.amount,
    order_status = EXCLUDED.order_status,
    source_version = EXCLUDED.source_version;
```

PostgreSQL forbids a single `INSERT ... ON CONFLICT DO UPDATE` from **affecting the same target row more than once**; it raises `cardinality_violation` when proposed rows collide with each other.

### 20.1. Selecting One Source Record Before UPSERT

Use `ROW_NUMBER` to pick the highest version per key:

```sql
WITH source_rows (
    tenant_id,
    external_code,
    amount,
    order_status,
    source_version
) AS (
    VALUES
        (7, 'WEB-011', 100000::NUMERIC, 'NEW', 2),
        (7, 'WEB-011', 120000::NUMERIC, 'PAID', 3),
        (7, 'WEB-012',  80000::NUMERIC, 'NEW', 1)
),
ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, external_code
            ORDER BY source_version DESC, amount DESC
        ) AS rn
    FROM source_rows AS s
)
INSERT INTO lesson292_orders AS target (
    tenant_id,
    external_code,
    amount,
    order_status,
    source_version
)
SELECT
    r.tenant_id,
    r.external_code,
    r.amount,
    r.order_status,
    r.source_version
FROM ranked AS r
WHERE r.rn = 1
ON CONFLICT (tenant_id, external_code)
DO UPDATE SET
    amount = EXCLUDED.amount,
    order_status = EXCLUDED.order_status,
    source_version = EXCLUDED.source_version,
    updated_at = CURRENT_TIMESTAMP
WHERE target.source_version < EXCLUDED.source_version
RETURNING
    external_code,
    amount,
    source_version;
```

Here:

- `WEB-011` is reduced to **version 3** before entering INSERT.
- `WEB-012` retains version 1.
- Existing rows update only when incoming version **strictly exceeds** target version.

**Note:** when two source rows share a version with differing payloads, breaking ties by `amount DESC` is purely an **illustrative convention**, not universally valid. Production systems should flag conflicting equal-version payloads or apply an approved source-authority rule.

### 20.2. DISTINCT Does Not Pick the Latest Version

`SELECT DISTINCT tenant_id, external_code, amount, source_version` still keeps both rows for the same code because other columns differ. Getting the single best version requires an explicit **winner selection rule**, not blind whole-row deduplication.

## 21. Deadlocks: Two Transactions Holding Crossed Locks

Contention is not limited to waiting on a single code. Two transactions updating **two rows in opposite orders** can deadlock.

Example:

| Time | Session A | Session B |
|---:|---|---|
| T1 | UPDATE row X, holds lock on X | |
| T2 | | UPDATE row Y, holds lock on Y |
| T3 | UPDATE row Y → waits on B | |
| T4 | | UPDATE row X → waits on A |
| T5 | DBMS detects lock cycle | One transaction is aborted |

Never intentionally induce deadlocks on critical data. Upon hitting `deadlock_detected`:

1. Roll back the failed transaction.
2. Retry the whole transaction if business logic permits.
3. Enforce a **consistent lock ordering**, e.g., always sort keys by ascending `(tenant_id, external_code)`.
4. Keep transactions short; avoid external network calls while holding locks.
5. Inspect logs and plans instead of endlessly bumping retry counts.

### 21.1. UPSERT Is Not Immune to Deadlocks

When a multi-row UPSERT touches multiple keys, concurrent transactions can acquire locks in opposite orders. `ON CONFLICT` arbitrates per-key conflicts, **not deadlock elimination** across multi-row operations.

Even a single-statement upsert needs retryable transaction error handling in high-concurrency environments.

## 22. Live Inspection with pg_stat_activity and EXPLAIN

In PostgreSQL, when a session blocks on a lock, monitoring views reveal what is waiting (assuming sufficient privileges).

General diagnostic query:

```sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    query
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY pid;
```

If a query is waiting, `wait_event_type` may show `Lock`. Never jump to "the DBMS hung" from one snapshot; it may be a legitimate lock wait caused by an uncommitted transaction.

**Never run `pg_terminate_backend` to kill other users' sessions just for practice exercises.** Investigate open transactions and lock holders via proper operational procedures.

### 22.1. Limitations of EXPLAIN

`EXPLAIN` reveals the execution plan, index usage, and operators, helping measure `SELECT` or lookup cost. Yet an execution plan cannot prove **race-freedom**.

An ultra-fast indexed query can still be executed simultaneously by two workers that both pass the pre-check. **Correctness under concurrency comes from constraints, locks, isolation, and operation semantics**, not raw execution speed.

## 23. Safe Architecture: Matching Strategy to Risk Type

No single SQL trick solves every concurrency pattern. Use a decision table:

| Problem | Risk | Tool to Consider |
|---|---|---|
| Two workers create the same order code | Duplicate rows or unique error | Properly scoped `UNIQUE` + `INSERT ... ON CONFLICT` |
| Retrying an existing order | Duplicates or reprocessing | Unique business key, `DO NOTHING`/guarded UPSERT, idempotency |
| Late stale event arrives after newer one | Overwriting newer state | `DO UPDATE ... WHERE target.version < EXCLUDED.version` |
| Two users edit the same form | Lost update | `row_version` + `UPDATE ... WHERE row_version = old` |
| Multiple workers increment a counter | Lost increment | `UPDATE SET n = n + delta` or accumulative upsert |
| Replayed event increments counter twice | Double-counting | Unique event key + record-and-increment in one transaction |
| Multi-table writes tied to shared reads | Broken invariants | Transactions, proper locks, `SERIALIZABLE` when needed |
| Two transactions lock X/Y in opposite order | Deadlock | Canonical lock order + bounded retries |
| Absent row needs scope serialization | Both workers observe absence | Unique + conflict handling; or locking an existing anchor row |
| MERGE source has duplicate keys | Target row hit multiple times | Deduplicate source via business rules |
| Workflow calls external services | Repeated side effects | End-to-end idempotency, outbox, orchestration |

Common thread: **define the data invariant**, enforce it in the database wherever possible, and pair it with matching write semantics and error handling.

## 24. Recommended Design Checklist for Concurrent UPSERTs

Follow these steps in order:

1. **Identify the business key:** which columns make a record unique, including tenant or other scopes?
2. **Design constraints:** enforce matching `UNIQUE`/`PRIMARY KEY` plus `NOT NULL` or explicit `NULL` rules.
3. **Define conflict policy:** on existing key, **keep unchanged**, **update**, **error**, or **append a new event**?
4. **Define data ordering:** on update, what makes one record newer or more authoritative? Version, sequence, trustworthy timestamp, or approval state?
5. **Resolve intra-batch duplicates:** if multiple source rows share a key, pick or reject per explicit rules.
6. **Use atomic DBMS primitives:** PostgreSQL `ON CONFLICT` for unique-key UPSERTs; `MERGE`/dialect patterns honoring their specific guarantees.
7. **Handle multi-step invariants:** when reading and writing across tables, choose isolation level and locking deliberately.
8. **Retry by exact SQLSTATE:** retry full transactions on serialization/deadlock when safe; never infinitely retry data errors.
9. **Account for external idempotency:** emails, payments, message brokers, and external APIs.
10. **Test concurrency with two connections:** never test only single-session sequential runs.
11. **Inspect outcomes:** inserted/updated/skipped counts, final versions, conflict errors, and lock wait times.
12. **Test failure recovery:** mid-flight worker crash, transaction rollback, post-commit disconnect, and client request retries.

A solution is sound only when it satisfies the **exact business rules**, not merely because `ON CONFLICT` was tacked onto an SQL query.

## 25. Common Mistakes

### Mistake 1. Running SELECT-Then-INSERT and Assuming Low Traffic Makes It Safe

Races depend on **two overlapping operations**, not thousands of requests per second. Even low-traffic systems hit unlucky timing windows.

### Mistake 2. Dropping UNIQUE Because NOT EXISTS Exists

`NOT EXISTS` does not enforce target uniqueness. Two sessions can both observe absence and both insert.

### Mistake 3. Assuming BEGIN/COMMIT Alone Makes Two Statements One Atomic Decision

Transactions do not automatically serialize absence checks. You still need unique constraints, UPSERT primitives, or appropriate locks/isolation.

### Mistake 4. Running SELECT FOR UPDATE on an Absent Key Thinking the Code Is Locked

In PostgreSQL, `FOR UPDATE` locks existing selected rows. When `SELECT` returns 0 rows, it provides zero protection for an absent key.

### Mistake 5. Using DO NOTHING and Assuming Stored Data Is Always Freshest

If a stale record arrived first and created the row, a newer version arriving afterward gets dropped despite having a higher version. `DO NOTHING` fits only **"keep first / ignore later"** policies.

### Mistake 6. Using Unguarded DO UPDATE When Events Can Arrive Late

Check versions or effective timestamps to guard overwrite authority. `UNIQUE` does not protect against regressing content.

### Mistake 7. Using Untrusted Source Timestamps as Absolute Ordering

Clock skew, delayed ingestion, or coarse timestamp resolution can scramble event order. Use guaranteed source versions when available, or deterministic tie-breaking rules.

### Mistake 8. Combining MAX(version) and MAX(payload) as If From One Row

Independent aggregates can pull values from different source rows. Select one **intact source row** by version/precedence, then UPSERT.

### Mistake 9. Sending Duplicate Keys Inside One DO UPDATE Statement

PostgreSQL raises a cardinality violation when one target row is updated twice in one statement. Deduplicate to one source row per conflict key first.

### Mistake 10. Reading a Counter and Writing Back an Absolute Value

Two workers both reading 0 and writing 1 cause lost updates. For increments, use `UPDATE SET n = n + 1`; add event keys when replay protection is needed.

### Mistake 11. Assuming Atomic Increment Means Event Idempotency

Two `n = n + 1` executions are both DBMS-valid, yet re-processing the same event twice still overcounts by business rules.

### Mistake 12. Ignoring Affected Row Count in Optimistic Locking

`UPDATE ... WHERE row_version = old` affects 0 rows when someone else edited the row. Handle conflicts explicitly instead of falsely reporting success.

### Mistake 13. Retrying Only the Last INSERT After a SERIALIZABLE Error

When a transaction aborts due to serialization failure, decisions made earlier in that transaction are stale; retry the full transaction under controlled limits.

### Mistake 14. Retrying Every SQLSTATE Indiscriminately

Never retry `CHECK`, `NOT NULL`, FK, privilege, or syntax errors. Classify errors and cap retry attempts.

### Mistake 15. Conflating MERGE with ON CONFLICT Across DBMSs

`MERGE` has its own conflict mechanics and guarantees. In PostgreSQL, `MERGE WHEN NOT MATCHED THEN INSERT` can still fail with unique errors under concurrent inserts.

### Mistake 16. Confusing Column Name with Key Scope

In multi-tenant systems, `external_code` alone is not globally unique. Match conflict targets to `(tenant_id, external_code)`.

### Mistake 17. Assuming a Nullable Unique Index Blocks Duplicate NULLs

`NULL` semantics in unique indexes vary across DBMSs, and default PostgreSQL permits multiple `NULL`s. Mark mandatory key columns `NOT NULL`.

### Mistake 18. Firing External Side Effects After Every UPSERT Without Checking Outcome

If an UPSERT skipped a duplicate or stale record, blindly sending emails or charging cards duplicates actions. Log state and guard side effects idempotently.

### Mistake 19. Failing to Check Errors at COMMIT

Some transaction errors surface at `COMMIT`, especially deferred constraints or serialization checks. Treat a transaction as successful only after **COMMIT succeeds**.

### Mistake 20. Never Testing with Two Independent Connections

Running two queries back-to-back on one connection never reproduces real concurrency races. Test with two genuine concurrent sessions following explicit T1–Tn interleavings.

## 26. Practice Exercises with Answers

Exercises use PostgreSQL and the `lesson292_*` tables in a test database. Two-session scenarios are **simulations**; never intentionally trigger deadlocks or errors on live data. Exercises with `INSERT` modify state for subsequent ones: use fresh codes or reset practice rows between runs.

### Exercise 1. Identifying the Race Window

Two workers both run:

```text
SELECT does key exist?
If not: INSERT
```

Both `SELECT`s return "not found". What can happen?

**Answer:** without a unique constraint on the key, both insert duplicates. With a unique constraint, one write blocks and then errors or resolves via conflict handling. Both `SELECT`s were accurate for their snapshots, yet their subsequent decision lacked exclusivity.

### Exercise 2. Does NOT EXISTS Fix the Race?

```sql
INSERT INTO lesson292_orders (
    tenant_id, external_code, amount, order_status, source_version
)
SELECT
    7, 'EX-002', 50000, 'NEW', 1
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson292_orders
    WHERE tenant_id = 7
      AND external_code = 'EX-002'
);
```

**Answer:** Not guaranteed. Two transactions can both evaluate `NOT EXISTS` as TRUE. `UNIQUE (tenant_id, external_code)` is still required to prevent duplicates. To ignore collisions cleanly instead of hitting unique errors, use `ON CONFLICT`.

### Exercise 3. Writing an Idempotent INSERT for EX-003

**Task:** if `(7,'EX-003')` already exists, leave data unchanged.

```sql
INSERT INTO lesson292_orders (
    tenant_id,
    external_code,
    amount,
    order_status,
    source_version
)
VALUES (7, 'EX-003', 60000.00, 'NEW', 1)
ON CONFLICT (tenant_id, external_code) DO NOTHING
RETURNING order_id, external_code;
```

**Answer:** the first run inserts and returns the row; subsequent runs with the same key insert nothing and leave existing values untouched.

### Exercise 4. Why Is UNIQUE Needed Before Using a Conflict Target?

**Question:** if you drop the unique constraint on `(tenant_id, external_code)`, does writing `ON CONFLICT (tenant_id, external_code)` still protect uniqueness?

**Answer:** No. PostgreSQL needs a matching unique index/constraint to infer the arbiter. `ON CONFLICT` does not add uniqueness to the schema.

### Exercise 5. UPSERT Updating amount If Code Exists

```sql
INSERT INTO lesson292_orders AS t (
    tenant_id, external_code, amount, order_status, source_version
)
VALUES (7, 'EX-004', 70000.00, 'PAID', 2)
ON CONFLICT (tenant_id, external_code)
DO UPDATE SET
    amount = EXCLUDED.amount,
    order_status = EXCLUDED.order_status,
    source_version = EXCLUDED.source_version,
    updated_at = CURRENT_TIMESTAMP
RETURNING external_code, amount, source_version;
```

**Answer:** creates the row if absent; updates it with proposed values if present. Note that if a stale event arrives late, an unguarded update overwrites newer data.

### Exercise 6. Fixing UPSERT to Accept Only Newer Versions

```sql
INSERT INTO lesson292_orders AS t (
    tenant_id, external_code, amount, order_status, source_version
)
VALUES (7, 'EX-005', 90000.00, 'PAID', 5)
ON CONFLICT (tenant_id, external_code)
DO UPDATE SET
    amount = EXCLUDED.amount,
    order_status = EXCLUDED.order_status,
    source_version = EXCLUDED.source_version
WHERE t.source_version < EXCLUDED.source_version
RETURNING external_code, amount, source_version;
```

**Answer:** a target row at version 3 advances to 5; version 6 stays at 6; version 5 stays unchanged. When the update predicate fails, `RETURNING` omits that row.

### Exercise 7. Two Workers Incrementing a Counter from 0

**Task:** prevent both workers from reading 0 and writing 1.

```sql
UPDATE lesson292_counters
SET counter_value = counter_value + 1
WHERE counter_name = 'paid_events'
RETURNING counter_value;
```

**Answer:** with two committed updates on the same row and no interference, the final value increases by 2. Row locking plus evaluating arithmetic against the live row prevents lost updates from stale app-side reads.

### Exercise 8. Why Can Incrementing a Counter Still Overcount?

A payment event `evt-101` is delivered twice, each running `UPDATE counter_value = counter_value + 1`.

**Answer:** SQL incremented twice accurately, yet there was only **one logical business event**. Record a unique `event_id` and increment only on first acceptance inside the same transaction.

### Exercise 9. Optimistic Locking with row_version

Suppose `lesson292_profiles` has `profile_id=1`, `row_version=2`. The app read version 1 and tries to save a rename.

```sql
UPDATE lesson292_profiles
SET
    display_name = 'Edited name from stale form',
    row_version = row_version + 1
WHERE profile_id = 1
  AND row_version = 1
RETURNING profile_id;
```

**Answer:** **0 rows** updated because the version mismatched. The app must signal a conflict, reload fresh data, and let the user decide—never overwrite silently.

### Exercise 10. SELECT FOR UPDATE on a Non-Existent Row

Two transactions both run:

```sql
SELECT *
FROM lesson292_orders
WHERE tenant_id = 7
  AND external_code = 'EX-010'
FOR UPDATE;
```

and both receive 0 rows. Have they locked `EX-010`?

**Answer:** No. In PostgreSQL, `FOR UPDATE` locks existing selected rows; it places no lock on an absent key. Preventing duplicate inserts still requires UNIQUE plus conflict handling or a custom anchor-locking scheme.

### Exercise 11. Distinguishing READ COMMITTED and SERIALIZABLE

**Question:** Does switching a transaction to `SERIALIZABLE` guarantee you never have to handle concurrency errors again?

**Answer:** No. PostgreSQL can raise `serialization_failure` requiring transaction retries, and unique constraints remain needed for business keys. Higher isolation can actually increase retry rates under contention.

### Exercise 12. What to Retry After a 40001 Error?

A transaction read stock, computed price, and updated an order, then failed with SQLSTATE `40001` at commit.

**Answer:** if business policy allows retrying, roll back and **retry the entire transaction**, including re-reading stock and recomputing decisions. Never retry only the last `UPDATE` using values computed from the invalidated snapshot.

### Exercise 13. Why Doesn't MERGE Automatically Guarantee "Race-Free" Execution?

Two sessions simultaneously run `MERGE WHEN NOT MATCHED THEN INSERT` for the same absent code.

**Answer:** depending on DBMS and isolation level, both sessions can enter the unmatched branch and collide on insertion. In PostgreSQL, `MERGE` can throw a unique error rather than guaranteeing automatic fallback to the update branch like `ON CONFLICT DO UPDATE`. You still need target UNIQUE, concurrency control, and error handling.

### Exercise 14. Duplicate Source Rows Before ON CONFLICT DO UPDATE

The source has two `(7,'EX-014')` rows at versions 4 and 5. Should both go directly into one `INSERT ... ON CONFLICT DO UPDATE`?

**Answer:** Not when both target the same row: PostgreSQL raises an error for updating the same target row twice in one statement. Use `ROW_NUMBER() OVER (PARTITION BY tenant_id, external_code ORDER BY source_version DESC, tie_breaker DESC)` keeping `rn = 1`, or reject conflicting source rows.

### Exercise 15. Which Unique Key Fits Multi-Tenant Orders?

Both tenants 7 and 8 have order code `EX-015`. They are independent orders.

**Answer:** use `UNIQUE (tenant_id, external_code)`. Putting unique solely on `external_code` wrongly prevents two tenants from sharing the same code.

### Exercise 16. Request Retried After Connection Drop

A client sends `request_key=charge-123`; the server finishes processing, yet the client drops before receiving the response and resends the same key.

**Answer:** look up/record the idempotency key in a uniquely constrained store; return the stored outcome if the request completed with matching payload, or handle in-progress/recovery state if incomplete. Never charge twice merely because the HTTP request repeated.

### Exercise 17. Reading DO NOTHING Outcome via RETURNING

```sql
INSERT INTO lesson292_orders (
    tenant_id, external_code, amount, order_status, source_version
)
VALUES (7, 'EX-017', 85000, 'NEW', 1)
ON CONFLICT (tenant_id, external_code) DO NOTHING
RETURNING order_id;
```

The first call returns one row; the second returns 0 rows. Does 0 rows imply the second call failed?

**Answer:** No. `DO NOTHING` succeeds while skipping duplicates. Zero `RETURNING` rows does not mean failure; distinguish "already existed so skipped" from actual error states.

### Exercise 18. Using ON CONFLICT to Initialize or Increment a Counter

```sql
INSERT INTO lesson292_counters AS c (
    counter_name,
    counter_value
)
VALUES ('processed_batches', 1)
ON CONFLICT (counter_name)
DO UPDATE SET
    counter_value = c.counter_value + EXCLUDED.counter_value
RETURNING counter_name, counter_value;
```

**Answer:** creates 1 on the first call, and increments by 1 on each subsequent call. However, if the same batch retries, it overcounts—attach a batch idempotency key if counting unique logical batches.

### Exercise 19. Detecting Equal-Version Input Conflicts

A source sends two rows for the same key, both at `source_version = 7`, with `amount` 100000 and 200000. Should we pick `MAX(amount)`?

**Answer:** there is no general basis to assume the larger amount is right. Define an error-detection policy or authoritative source precedence rule. `MAX(amount)` is an arbitrary heuristic that can store wrong numbers without triggering key errors.

### Exercise 20. Picking the Solution for Four Risk Types

| Scenario | Solution to Consider |
|---|---|
| Two workers create the same order code | Unique business key + `ON CONFLICT` |
| Two users edit the same profile | `row_version` / optimistic locking |
| Two workers increment a single-row counter | `UPDATE SET n = n + 1` |
| Client resends the same payment request | End-to-end idempotency key with state and side-effect management |

**Answer:** each row relies on a different primary mechanism. Never rely solely on `ON CONFLICT DO NOTHING` to cover all four protections.

## 27. Summary of Essential SQL Patterns

### 27.1. Pattern Exposed to TOCTOU

```sql
SELECT 1
FROM target
WHERE business_key = :key;

-- If absent:
INSERT INTO target (business_key, value)
VALUES (:key, :value);
```

**Not concurrency-safe solely because SELECT ran first.**

### 27.2. Insert-If-Absent Pattern in PostgreSQL

```sql
INSERT INTO target (business_key, value)
VALUES (:key, :value)
ON CONFLICT (business_key) DO NOTHING;
```

Requires a matching unique index/constraint.

### 27.3. Version-Guarded UPSERT Pattern

```sql
INSERT INTO target AS t (business_key, value, source_version)
VALUES (:key, :value, :version)
ON CONFLICT (business_key)
DO UPDATE SET
    value = EXCLUDED.value,
    source_version = EXCLUDED.source_version
WHERE t.source_version < EXCLUDED.source_version;
```

Requires well-defined and reliable `source_version` ordering.

### 27.4. Relative Counter Increment Pattern

```sql
UPDATE counters
SET counter_value = counter_value + 1
WHERE counter_name = :counter_name;
```

Eliminates lost updates from read-modify-write in the app; still add idempotency if events can replay.

### 27.5. Optimistic Locking Pattern

```sql
UPDATE profiles
SET
    display_name = :new_name,
    row_version = row_version + 1
WHERE profile_id = :id
  AND row_version = :observed_version;
```

**0 updated rows** must be explicitly handled as a conflict, never treated as silent success.

Examples using `:key`, `:version` use **application parameter notation**, not literal syntax valid across all SQL clients. In Java/JDBC, `PreparedStatement` uses `?` placeholders.

## 28. Quick Reference Table

| Question | Key Takeaway |
|---|---|
| What is TOCTOU in SQL? | Check results can turn stale before the write executes |
| Does a transaction alone prevent duplicate INSERTs? | Not merely by wrapping in `BEGIN/COMMIT` |
| Is `NOT EXISTS` before INSERT enough? | Not sufficient to arbitrate concurrency on absent keys |
| What does `UNIQUE` provide? | Final enforcement of business key uniqueness |
| `ON CONFLICT DO NOTHING` | Inserts if possible; skips on conflict against conflict target |
| `ON CONFLICT DO UPDATE` | Atomically inserts or updates on unique conflict per PostgreSQL rules |
| Can DO UPDATE overwrite newer data? | Yes, without version/policy guards |
| `WHERE t.version < EXCLUDED.version` | Updates only when source carries a strictly higher version |
| What is `EXCLUDED`? | Values of the row proposed for insertion in PostgreSQL |
| Empty `RETURNING` | Can result from DO NOTHING or a false DO UPDATE WHERE |
| `SELECT FOR UPDATE` returning 0 rows | Does not lock an absent key in PostgreSQL |
| What is a lost update? | An update overwritten by another operation acting on stale read data |
| How to increment a counter | `UPDATE SET n = n + 1`, plus event idempotency if needed |
| Optimistic locking | `row_version` + `UPDATE ... WHERE row_version = old` |
| When to retry the whole transaction? | On retryable serialization/deadlock errors when business logic allows |
| Is `MERGE` identical to `ON CONFLICT`? | Not by default, especially regarding concurrent key races |
| Multi-row source with duplicate keys | Deduplicate to one row per key before UPSERT/MERGE |
| Idempotency key | Identifies the same logical request; still requires state and side-effect control |
| Unique and NULL | Know your DBMS's `NULL` rules; use `NOT NULL` for mandatory keys |
| Multi-tenant keys | Usually require `(tenant_id, external_code)` |
| Proper concurrency testing | Two independent connections/transactions testing both commits and rollbacks |

## 29. Conclusion

**The biggest hazard of "check-then-write" is the window between the two steps.** Two transactions can both check and see a key as absent, then both attempt to insert. Without a matching unique constraint, duplicate data enters the table. With `UNIQUE`, one statement waits or errors, and the application must still handle that outcome.

In PostgreSQL, instead of manually running `SELECT` then `INSERT`, prefer a **`UNIQUE` constraint** paired with **`INSERT ... ON CONFLICT`** whenever the goal is key-based UPSERT. To preserve the latest state, add **version guards** so late stale events never overwrite newer versions. To increment counters, update relative to the live column value. To prevent stale user edits, use **optimistic locking**. For multi-row/multi-table invariants, combine transactions, isolation levels, locks, and full-transaction retries.

Ask five questions before finalizing any design:

1. **Which workers or transactions can concurrently touch this key?**
2. **Does the database enforce uniqueness and invariants via constraints?**
3. **When two requests arrive simultaneously, what is the right business outcome?**
4. **Can a late-arriving stale update overwrite newer state?**
5. **If a transaction rolls back or a client retries, will side effects run twice?**

**UPSERT/MERGE are data-writing tools, not automatic silver bullets for every concurrency problem.** Correctness comes from **clear business keys, proper constraints, sound write semantics, and end-to-end conflict handling**.

## References

- [PostgreSQL — INSERT](https://www.postgresql.org/docs/current/sql-insert.html): `ON CONFLICT DO NOTHING`, `ON CONFLICT DO UPDATE`, `EXCLUDED`, `RETURNING`, and conflict handling behavior.
- [PostgreSQL — MERGE](https://www.postgresql.org/docs/current/sql-merge.html): matched/not matched conditions and concurrency differences compared with `ON CONFLICT`.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): `READ COMMITTED`, `REPEATABLE READ`, `SERIALIZABLE`, concurrency, and retries.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row locks, lock waits, and deadlocks.
- [PostgreSQL — Unique Indexes](https://www.postgresql.org/docs/current/indexes-unique.html): unique indexes, `NULL` handling, and uniqueness enforcement.
- [Microsoft Learn — MERGE (Transact-SQL)](https://learn.microsoft.com/en-us/sql/t-sql/statements/merge-transact-sql): syntax, concurrency notes, and `MERGE` limitations in SQL Server.
- [MySQL — INSERT ... ON DUPLICATE KEY UPDATE](https://dev.mysql.com/doc/refman/8.4/en/insert-on-duplicate.html): duplicate-key handling syntax in MySQL.
- [SQLite — UPSERT](https://www.sqlite.org/lang_upsert.html): unique conflict resolution using SQLite UPSERT clauses.
