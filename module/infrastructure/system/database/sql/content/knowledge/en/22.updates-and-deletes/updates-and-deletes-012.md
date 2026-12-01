# Preventing Accidental Table-Wide Operations and Post-Change Verification

One of the most damaging SQL mistakes is not a syntax error, but a **valid statement that affects far too many rows**. Simply forgetting `WHERE`, writing an overly broad predicate, mixing up customer scopes, or misjoining a source table can turn an edit meant for **one record** into a mutation across **thousands of records**. When `DELETE` runs in a schema with foreign keys and cascading deletes, the number of lost rows can even exceed the count shown in the statement status message.

In the **Updates and Deletes** chapter of **Database SQL**, this lesson addresses two practical questions:

1. **How do you prevent accidental table-wide mutations?** Not merely remembering "`WHERE`," but designing identity keys, scope predicates, row-count checks, transactions, permissions, and guardrails.
2. **How do you verify changes afterward?** Not merely seeing SQL finish, but knowing **which rows changed**, **how many changed**, **whether the new values are right**, **how related tables were affected**, and **whether the transaction actually committed**.

The primary examples use **PostgreSQL** and **temporary** tables so you can test `UPDATE`, `DELETE`, and `ROLLBACK` without altering real data. DBMS-specific notes for MySQL, SQL Server, and other engines are called out where relevant.

> **Core principle:** A statement succeeding proves only that the database accepted the operation under the predicates written. It **does not prove those predicates match your intent**.

## 1. Why `UPDATE` and `DELETE` Are Riskier Than `SELECT`

`SELECT` ordinarily reads data. `UPDATE` alters stored values; `DELETE` removes rows from a table subject to transaction and constraint rules. One mistake can immediately break reports, APIs, concurrent transactions, or business workflows.

For instance, suppose the goal is only to **suspend one account**:

```sql
UPDATE accounts
SET status = 'SUSPENDED'
WHERE account_id = 103;
```

If written mistakenly as:

```sql
-- DANGEROUS: error illustration, DO NOT run on production tables.
UPDATE accounts
SET status = 'SUSPENDED';
```

the statement can alter the status of **every row** the connected role is allowed to update.

Similarly:

```sql
-- DANGEROUS: error illustration, DO NOT run on production tables.
DELETE FROM accounts;
```

can delete **every row** in the table, subject to applicable foreign key or trigger rules.

### 1.1. Having `WHERE` Still Does Not Guarantee Safety

These predicates can still be overly broad:

```sql
-- Equivalent to omitting WHERE, matching every row:
UPDATE accounts SET status = 'SUSPENDED' WHERE 1 = 1;

-- Has a WHERE clause, yet may select most accounts:
DELETE FROM accounts WHERE status <> 'CLOSED';

-- Specifies tenant, yet can still wipe an entire tenant:
DELETE FROM accounts WHERE tenant_id = 10;
```

`WHERE` is a tool for **selecting the target row set**, not an automatic safeguard against mistakes. You must know **how many rows and exactly which keys** the predicate is expected to match.

### 1.2. Categorizing Risks from Accidental Mutations

| Mistake | Example | Consequence |
|---|---|---|
| Omitted predicate | `UPDATE ... SET ...` without `WHERE` | Updates entire table |
| Overly broad predicate | `WHERE tenant_id = 10` without adding `account_id` | Alters an entire customer/organization |
| Wrong filter value | Selecting `status='ACTIVE'` instead of `'SUSPENDED'` | Modifies the wrong business group |
| Missing protective predicates | Missing `deleted_at IS NULL` or `version_no` | Alters inactive data or overwrites concurrent changes |
| Misunderstood `NULL` | `WHERE deleted_at = NULL` | Fails to match expected rows |
| Missing join key on source table | `UPDATE ... FROM` missing join predicate | Erroneously modifies many rows |
| Cascading deletion | FK `ON DELETE CASCADE` | Deletes extra rows in child tables |
| Wrong time boundaries | `BETWEEN` or unclear timezone bounds | Selects the wrong period |
| Autocommit | Each SQL statement saves immediately | Cannot easily undo via `ROLLBACK` once committed |

These risks require **defense in depth** rather than relying on a single trick.

## 2. Practice Dataset: Accounts and Invoices

We model a multi-tenant system: each account belongs to a `tenant_id` and carries a status, credit limit, version number, and soft-delete timestamp. Invoices link to accounts.

### 2.1. Creating Temporary Tables in PostgreSQL

Run on your **practice database** in an isolated SQL session:

```sql
CREATE TEMP TABLE safe_dml_accounts (
    account_id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    account_name TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('ACTIVE', 'SUSPENDED', 'CLOSED')),
    credit_limit NUMERIC(12, 2) NOT NULL
        CHECK (credit_limit >= 0),
    version_no INTEGER NOT NULL DEFAULT 1
        CHECK (version_no >= 1),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMPTZ
);

CREATE TEMP TABLE safe_dml_invoices (
    invoice_id INTEGER PRIMARY KEY,
    account_id INTEGER NOT NULL
        REFERENCES safe_dml_accounts(account_id)
        ON DELETE CASCADE,
    invoice_status TEXT NOT NULL
        CHECK (invoice_status IN ('OPEN', 'PAID', 'VOID')),
    amount NUMERIC(12, 2) NOT NULL
        CHECK (amount >= 0)
);

INSERT INTO safe_dml_accounts
    (account_id, tenant_id, account_name, status, credit_limit)
VALUES
    (101, 10, 'An Store',   'ACTIVE',    1000),
    (102, 10, 'Binh Shop',  'ACTIVE',    1500),
    (103, 10, 'Chi Trade',  'SUSPENDED',  500),
    (104, 10, 'Dung Lab',   'ACTIVE',     900),
    (201, 20, 'Mai Shop',   'ACTIVE',    2000),
    (202, 20, 'Nam Market','SUSPENDED',  800);

INSERT INTO safe_dml_invoices
    (invoice_id, account_id, invoice_status, amount)
VALUES
    (1001, 101, 'OPEN', 100),
    (1002, 101, 'PAID', 200),
    (1003, 102, 'OPEN', 300),
    (1004, 103, 'VOID',  50),
    (2001, 201, 'OPEN',1000),
    (2002, 202, 'PAID',  80);

SELECT account_id, tenant_id, account_name,
       status, credit_limit, version_no, deleted_at
FROM safe_dml_accounts
ORDER BY account_id;
```

Initial accounts output:

| account_id | tenant_id | account_name | status | credit_limit | version_no |
|---:|---:|---|---|---:|---:|
| 101 | 10 | An Store | ACTIVE | 1000 | 1 |
| 102 | 10 | Binh Shop | ACTIVE | 1500 | 1 |
| 103 | 10 | Chi Trade | SUSPENDED | 500 | 1 |
| 104 | 10 | Dung Lab | ACTIVE | 900 | 1 |
| 201 | 20 | Mai Shop | ACTIVE | 2000 | 1 |
| 202 | 20 | Nam Market | SUSPENDED | 800 | 1 |

All initial `deleted_at` values are `NULL`. There are **6 accounts**: **4 accounts** in `tenant_id=10`, and **2 accounts** in `tenant_id=20`.

Invoices table:

| invoice_id | account_id | invoice_status | amount |
|---:|---:|---|---:|
| 1001 | 101 | OPEN | 100 |
| 1002 | 101 | PAID | 200 |
| 1003 | 102 | OPEN | 300 |
| 1004 | 103 | VOID | 50 |
| 2001 | 201 | OPEN | 1000 |
| 2002 | 202 | PAID | 80 |

**Why include `ON DELETE CASCADE`?** To demonstrate that `DELETE` on an account can also erase **related invoices** via constraint, even when `DELETE ... RETURNING` reports only the deleted account. Real business systems usually enforce stricter invoice retention policies; never assume `CASCADE` is a safe default for financial data.

### 2.2. Using the Examples Safely

- Risk-demonstration `UPDATE`/`DELETE` snippets are marked `DO NOT run`.
- Hands-on exercises modifying data are typically wrapped in `BEGIN ... ROLLBACK`; use `COMMIT` only when you intentionally want to keep an example's changes.
- If you run an example with `COMMIT`, or run DML outside a transaction under autocommit, the dataset is no longer in its initial state. Open a **new session** to recreate the temp tables.
- If a SQL error occurs inside an explicit PostgreSQL transaction, the transaction usually enters an aborted state; issue `ROLLBACK` or a valid `ROLLBACK TO SAVEPOINT` before continuing.
- Never copy lesson SQL straight into production just by swapping table names; every system requires verifying its own schema, permissions, predicates, snapshots, and runbooks.

## 3. Turning Business Intent into a "Target Set"

Before writing `UPDATE` or `DELETE`, state **which records are permitted to change** in verifiable terms.

Example requirement:

> "Close account 103 belonging to tenant 10, **only if that account is currently suspended and not soft-deleted**."

The target set is:

```sql
WHERE account_id = 103
  AND tenant_id = 10
  AND status = 'SUSPENDED'
  AND deleted_at IS NULL
```

Role of each condition:

| Condition | Purpose |
|---|---|
| `account_id = 103` | Targets exact identifier |
| `tenant_id = 10` | Enforces tenant scope |
| `status = 'SUSPENDED'` | Permits transition only from an approved state |
| `deleted_at IS NULL` | Prevents touching soft-deleted rows |

From this, construct a **preview query**:

```sql
SELECT
    account_id, tenant_id, account_name, status,
    credit_limit, version_no, deleted_at
FROM safe_dml_accounts
WHERE account_id = 103
  AND tenant_id = 10
  AND status = 'SUSPENDED'
  AND deleted_at IS NULL;
```

The expected result is **one row**, ID 103.

### 3.1. Checking Expected Row Counts

When the task is to modify **exactly one account**, check:

```sql
SELECT COUNT(*) AS candidate_count
FROM safe_dml_accounts
WHERE account_id = 103
  AND tenant_id = 10
  AND status = 'SUSPENDED'
  AND deleted_at IS NULL;
-- 1 on initial dataset.
```

A flawed predicate can return:

- **0 rows**: wrong ID, wrong tenant, state already changed, or already processed.
- **1 row**: matches single-record intent if keys and fields check out.
- **Multiple rows**: suspicious if the task targets a single record.

**Never treat 0 rows as automatic success.** For "close exactly account 103," 0 rows may indicate concurrent modification or an invalid request.

### 3.2. Pick Stable Keys, Not Fuzzy Names

Avoid:

```sql
-- Can match multiple names containing "Shop".
UPDATE safe_dml_accounts
SET status = 'CLOSED'
WHERE account_name ILIKE '%Shop%';
```

Predicates on display names can collide, change over time, or vary by collation. For single-entity operations, prefer **primary keys or uniquely constrained business keys**, combined with tenant, version, and state conditions.

### 3.3. A Globally Unique ID Does Not Replace Scope Checks

In the sample table, `account_id` is the table-wide primary key, so ID 103 cannot exist in another tenant. Even so, adding `tenant_id = 10` remains valuable:

1. States the **request scope** explicitly in SQL.
2. Catches requests with a mismatched tenant: yielding 0 rows instead of silently mutating an out-of-scope account.
3. Reduces risk when real schemas use **composite** keys `(tenant_id, account_id)` or IDs unique only per tenant.

Never trust a raw client-supplied `tenant_id` without validating it against the caller's authorized scope.

## 4. First Safety Rule: Preview with `SELECT`

A practical workflow to keep in mind:

```text
Define requirement
      ↓
SELECT with the same WHERE clause
      ↓
Inspect keys and current values
      ↓
COUNT rows and compare against expectation
      ↓
UPDATE / DELETE inside transaction
      ↓
RETURNING, re-verify, and reconcile
      ↓
COMMIT or ROLLBACK
```

For example, to lower account 102's credit limit from 1500 to 1400:

```sql
SELECT account_id, tenant_id, status, credit_limit, version_no
FROM safe_dml_accounts
WHERE account_id = 102
  AND tenant_id = 10
  AND status = 'ACTIVE'
  AND deleted_at IS NULL;
```

You observe `credit_limit=1500` and `version_no=1`. Only then build the matching `UPDATE`.

### 4.1. Is Inspecting with `SELECT *` Enough?

`SELECT *` is handy during schema exploration, yet when approving a mutation, display **the decision-critical columns**:

```sql
SELECT account_id, tenant_id, status, credit_limit, version_no
...
```

An explicit column list helps operators confirm the **exact prior state**, **exact prior value**, and **exact target**. With sensitive data, avoid dumping every column recklessly into logs.

### 4.2. A Prior `SELECT` Does Not Guarantee Data Stays Unchanged

Between `SELECT` and `UPDATE`, another transaction can:

- Change status from `ACTIVE` to `CLOSED`.
- Update the credit limit.
- Soft-delete the account.
- Move the record into a state where the operation is no longer valid.

Thus, **previewing is a validation step**, not ironclad proof that data remains identical at write time. Stronger safety requires **state/version conditions in the DML itself**, row locks, and checking actual modified row counts.

## 5. Operating Safely Inside a Transaction

Transactions keep changes **uncommitted and reversible** until you decide to `COMMIT`, giving you a `ROLLBACK` path whenever checks fail.

### 5.1. `UPDATE` Pattern with Pre- and Post-Verification

```sql
BEGIN;

-- Inspect and lock the exact existing target row.
SELECT account_id, tenant_id, status, credit_limit, version_no
FROM safe_dml_accounts
WHERE account_id = 102
  AND tenant_id = 10
  AND status = 'ACTIVE'
  AND deleted_at IS NULL
FOR UPDATE;

-- Update only when key, tenant, status, and version match.
UPDATE safe_dml_accounts
SET credit_limit = 1400,
    version_no = version_no + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = 102
  AND tenant_id = 10
  AND status = 'ACTIVE'
  AND deleted_at IS NULL
  AND version_no = 1
RETURNING account_id, tenant_id, status, credit_limit, version_no;

-- Re-read inside the same transaction.
SELECT account_id, tenant_id, status, credit_limit, version_no
FROM safe_dml_accounts
WHERE account_id = 102;

-- During practice, discard test changes:
ROLLBACK;
```

`UPDATE ... RETURNING` must return **exactly one row**: ID 102, limit 1400, version 2. The subsequent `SELECT` inside the transaction observes the new values. After `ROLLBACK`, the temp table returns to its initial values (limit 1500, version 1), assuming no earlier changes were committed.

### 5.2. Why Use `FOR UPDATE`?

In PostgreSQL, `SELECT ... FOR UPDATE` locks the **selected rows**, preventing concurrent transactions from making conflicting modifications to those rows until the current transaction finishes.

However:

- Locking found rows **does not automatically lock future rows** that might satisfy the same predicate.
- Locking capabilities, isolation levels, and wait/timeout behavior vary across DBMSs.
- `FOR UPDATE` does not prove authorization over the row; permission checks remain mandatory.
- Holding transactions open too long causes lock contention and hurts performance.

For statements targeting a **specific primary key**, row locking combined with version checks is straightforward. For **predicate-based batch changes**, you must also consider *phantom rows* and explicit target ID capture.

### 5.3. `COMMIT` and `ROLLBACK` Are Separate Decisions

In this lesson, `ROLLBACK` is the default so you can practice without persisting edits. In production, only proceed to **`COMMIT`** if:

1. Actual modified row count matches expectation.
2. New values and invariants are verified.
3. Related rows behave as planned.
4. No transaction errors or missing approvals exist.

If any check fails, **`ROLLBACK`** and investigate.

**Once committed, `ROLLBACK` cannot undo a committed transaction.** Undoing committed mistakes requires compensating actions, historical audit data, controlled backup/point-in-time recovery, or other recovery procedures.

## 6. `RETURNING`: Knowing Exactly Which Rows Were Modified or Deleted

PostgreSQL supports the **`RETURNING`** clause to output fields from rows directly affected by `INSERT`, `UPDATE`, or `DELETE`.

Example:

```sql
BEGIN;

UPDATE safe_dml_accounts
SET status = 'CLOSED',
    updated_at = CURRENT_TIMESTAMP,
    version_no = version_no + 1
WHERE account_id = 103
  AND tenant_id = 10
  AND status = 'SUSPENDED'
  AND deleted_at IS NULL
RETURNING account_id, tenant_id, account_name,
          status, credit_limit, version_no;

ROLLBACK;
```

On the initial dataset, `RETURNING` yields **exactly one row** for account 103, `status='CLOSED'`, `version_no=2`. If it returns **0 rows**, a condition failed to match or the row does not exist.

### 6.1. What `RETURNING` Gives in `UPDATE` vs. `DELETE`

In PostgreSQL:

- `UPDATE ... RETURNING` returns row values **after the update**.
- `DELETE ... RETURNING` returns row values **of the deleted rows**.

Example deleting account 104 (in a test transaction):

```sql
BEGIN;

DELETE FROM safe_dml_accounts
WHERE account_id = 104
  AND tenant_id = 10
RETURNING account_id, tenant_id, account_name, status;

ROLLBACK;
```

It returns one row with ID 104, letting you confirm the exact deleted object. Do not blindly trust "DELETE 1" if the actual ID doesn't match your target.

### 6.2. `RETURNING` Alone Does Not Prove Commit

Inside a transaction:

```sql
BEGIN;
UPDATE ... RETURNING ...;
ROLLBACK;
```

`RETURNING` outputs new values **inside the transaction**, yet after `ROLLBACK`, nothing persists. To confirm a change is durable, verify a successful **`COMMIT`** and, when needed, perform an independent post-commit read.

### 6.3. Cascaded or Trigger-Modified Rows May Not Appear in the Primary Output

`DELETE FROM safe_dml_accounts ... RETURNING ...` reports **accounts deleted directly by the statement**. If `ON DELETE CASCADE` deletes child invoices too, those invoice rows **do not automatically appear** in the account `DELETE`'s `RETURNING` output.

Thus, the `RETURNING` row count is not the total affected row count **across all tables**. Inspect related relationships before and after.

## 7. Trial Deletion Workflow Checking Related Data

Suppose you need to physically delete account 101 in tenant 10, while `safe_dml_invoices` defines **`ON DELETE CASCADE`**. In the sample data, account 101 has **2 invoices**.

### 7.1. Checking Before Deletion

```sql
SELECT
    a.account_id,
    a.tenant_id,
    a.account_name,
    COUNT(i.invoice_id) AS invoice_count
FROM safe_dml_accounts AS a
LEFT JOIN safe_dml_invoices AS i
    ON i.account_id = a.account_id
WHERE a.account_id = 101
  AND a.tenant_id = 10
GROUP BY a.account_id, a.tenant_id, a.account_name;
-- account 101 has 2 invoices.
```

If business policy **forbids deleting accounts that have invoices**, the right answer is **not to execute `DELETE`** merely because SQL allows cascading. Use another policy such as deactivating/hiding the account, or seek approval for schema/workflow changes.

### 7.2. Demonstrating Cascade Impact in a Trial Transaction

```sql
BEGIN;

SELECT invoice_id, account_id, invoice_status, amount
FROM safe_dml_invoices
WHERE account_id = 101
ORDER BY invoice_id;
-- 2 rows: invoices 1001 and 1002.

DELETE FROM safe_dml_accounts
WHERE account_id = 101
  AND tenant_id = 10
RETURNING account_id, tenant_id, account_name;
-- 1 row: account 101.

SELECT COUNT(*) AS remaining_invoices
FROM safe_dml_invoices
WHERE account_id = 101;
-- 0 inside the transaction due to ON DELETE CASCADE.

SELECT COUNT(*) AS remaining_accounts
FROM safe_dml_accounts
WHERE account_id = 101;
-- 0 inside the transaction.

ROLLBACK;
```

After `ROLLBACK`, account 101 and invoices 1001 and 1002 return to the session's initial state (assuming no interleaved commits occurred).

### 7.3. Why `DELETE 1` Is Misleading

The command tag reports only rows directly removed from `safe_dml_accounts`. The true data impact is:

```text
DELETE account 101
         │
         ├── account 101: 1 row
         │
         └── FK CASCADE to safe_dml_invoices
                  ├── invoice 1001
                  └── invoice 1002
```

That is at least **three direct and cascaded rows across two tables** in this example. Real schemas may involve multiple reference layers, triggers, or sync pipelines. Inspect **relationship diagrams and FK rules before hard-deleting**.

## 8. Before/After Counts and Invariant Checks

Good verification asks not just "how many rows changed?" but verifies **invariants that must hold after the operation**.

For instance, after transitioning account 103 from `SUSPENDED` to `CLOSED`:

- Account 103 **still exists** (was not deleted).
- Status became `CLOSED`.
- `version_no` incremented from 1 to 2.
- `credit_limit` **did not change**.
- Accounts 101, 102, 104, 201, and 202 **remained unchanged**.
- Invoices were not deleted by `UPDATE status` (assuming no trigger does so).

### 8.1. Counting by Status Before and After

```sql
SELECT tenant_id, status, COUNT(*) AS account_count
FROM safe_dml_accounts
GROUP BY tenant_id, status
ORDER BY tenant_id, status;
```

On the initial dataset:

| tenant | status | account_count |
|---:|---|---:|
| 10 | ACTIVE | 3 |
| 10 | SUSPENDED | 1 |
| 20 | ACTIVE | 1 |
| 20 | SUSPENDED | 1 |

If account 103 closes cleanly, expected post-update counts are:

| tenant | status | account_count |
|---:|---|---:|
| 10 | ACTIVE | 3 |
| 10 | CLOSED | 1 |
| 20 | ACTIVE | 1 |
| 20 | SUSPENDED | 1 |

**Total accounts** remains 6; the change merely **shifts one row between two statuses** in tenant 10. If total count drops, unexpected deletions occurred.

### 8.2. Verifying Target Keys and Untouched Keys

After a large `UPDATE`, in addition to `COUNT`, inspect:

```sql
SELECT account_id, tenant_id, status, credit_limit, version_no
FROM safe_dml_accounts
WHERE account_id IN (101, 102, 103, 104, 201, 202)
ORDER BY account_id;
```

`COUNT=1` can still mean **one wrong row**. Reviewing the affected ID list (`RETURNING`/audit) and before-after state catches that mistake.

### 8.3. Checking Negative Scope (Untouched Tenants/Records)

If you intended to edit only account 103 in tenant 10, verify **tenant 20 did not change**. In production, store pre-operation snapshots or change trails, since inspecting only post-state cannot always prove other fields weren't mutated.

```sql
SELECT account_id, status, credit_limit, version_no
FROM safe_dml_accounts
WHERE tenant_id = 20
ORDER BY account_id;
```

In the sample dataset, accounts 201 and 202 must stay identical when updating only account 103.

## 9. Row Limits: Actual Modified Rows Must Match Expectation

A single-account action should require **`affected_rows = 1`**. A batch action may require **`1 <= affected_rows <= 50`** per an approved plan.

### 9.1. Row Count Reported by the SQL Client

After:

```sql
UPDATE safe_dml_accounts
SET credit_limit = 1400
WHERE account_id = 102
  AND tenant_id = 10;
```

PostgreSQL typically reports `UPDATE 1`, indicating **one row updated by the statement**.

However:

- A row counts as **affected** even if assigned the same value it already held; never assume every matched row changed value.
- Row count alone does not identify **which ID** or **which values** were written.
- `UPDATE 0` can stem from a missing record, state mismatch, stale version, or concurrent change.

### 9.2. Counting `RETURNING` Inside the Same Statement

PostgreSQL supports data-modifying CTEs:

```sql
BEGIN;

WITH changed AS (
    UPDATE safe_dml_accounts
    SET status = 'CLOSED',
        version_no = version_no + 1,
        updated_at = CURRENT_TIMESTAMP
    WHERE account_id = 103
      AND tenant_id = 10
      AND status = 'SUSPENDED'
      AND deleted_at IS NULL
    RETURNING account_id, tenant_id, status, version_no
)
SELECT COUNT(*) AS affected_rows
FROM changed;
-- 1 on initial dataset.

ROLLBACK;
```

This counts **actual rows modified by the `UPDATE` itself**, rather than relying solely on a prior `SELECT` count.

### 9.3. Counting Is Not Enough: Check the Exact Key Set

For a batch supposed to update `{101, 102}`, returning `{102, 103}` still has `COUNT=2` yet hits the **wrong targets**. Strict workflows reconcile:

1. **Expected row count**.
2. **Expected key list**.
3. **Expected before/after values**.
4. **Allowed tenant/period/status scope**.

For sensitive operations, approval can bind to a **pre-saved target ID list** rather than just a text predicate.

## 10. Enforcing Cardinality Inside SQL

For a query allowed to modify **at most two `SUSPENDED` accounts in tenant 10**, you can capture a **candidate list** and guard its size in the same SQL statement. This example uses PostgreSQL syntax.

```sql
BEGIN;

WITH candidates AS MATERIALIZED (
    SELECT account_id
    FROM safe_dml_accounts
    WHERE tenant_id = 10
      AND status = 'SUSPENDED'
      AND deleted_at IS NULL
    FOR UPDATE
),
guard AS (
    SELECT COUNT(*) AS candidate_count
    FROM candidates
),
changed AS (
    UPDATE safe_dml_accounts AS a
    SET status = 'CLOSED',
        version_no = a.version_no + 1,
        updated_at = CURRENT_TIMESTAMP
    FROM candidates AS c
    WHERE a.account_id = c.account_id
      AND (
          SELECT candidate_count BETWEEN 1 AND 2
          FROM guard
      )
    RETURNING a.account_id, a.tenant_id, a.status, a.version_no
)
SELECT account_id, tenant_id, status, version_no
FROM changed
ORDER BY account_id;

ROLLBACK;
```

In the initial dataset, tenant 10 has one candidate (**account 103**), so one row updates. If **more than two candidates** exist, the `guard` predicate evaluates false and the `changed` CTE updates zero rows.

### 10.1. Zero Rows Blocked by a Guard Does Not Raise an Error Automatically

When blocked by `guard`, the pattern above **does not throw an exception**; it simply returns **0 rows** from `changed`. Your application or runbook **must inspect the result** and treat 0 rows as a **failed expectation** whenever at least one row was required. Never log "success" merely because SQL threw no error.

### 10.2. Why Capture Candidates by ID?

The `candidates` CTE freezes the **intended key set**, and `UPDATE` joins strictly against those keys. This limits the risk of an overly broad predicate being **re-evaluated unpredictably elsewhere** in the statement.

`MATERIALIZED` in modern PostgreSQL emphasizes evaluating the candidate CTE as a discrete result; `FOR UPDATE` locks existing candidate rows. Overall safety still depends on permissions, isolation level, and side effects outside the table.

### 10.3. Crucial Limitation Under Concurrent Transactions

`FOR UPDATE` locks **already selected rows**, and does not automatically block another transaction from **inserting a new row** matching `tenant_id=10` and `status='SUSPENDED'` after `candidates` runs. Thus, this pattern protects the **captured snapshot of keys**, rather than guaranteeing every matching account across time entered the batch.

If business logic demands an exhaustive set immune to concurrent insertions/deletions, design appropriate isolation/locking/coordination or operate strictly on a **pre-approved ID list**. Never assume `COUNT` + `FOR UPDATE` locks future rows.

## 11. Requiring Exactly One Row: Raising an Error on Wrong Count

For statements that **must modify exactly one row**, you can assert the count directly inside a database-side block. PostgreSQL supports PL/pgSQL `DO` blocks:

```sql
BEGIN;

DO $$
DECLARE
    affected_count BIGINT;
BEGIN
    UPDATE safe_dml_accounts
    SET credit_limit = 1400,
        version_no = version_no + 1,
        updated_at = CURRENT_TIMESTAMP
    WHERE account_id = 102
      AND tenant_id = 10
      AND status = 'ACTIVE'
      AND deleted_at IS NULL
      AND version_no = 1;

    GET DIAGNOSTICS affected_count = ROW_COUNT;

    IF affected_count <> 1 THEN
        RAISE EXCEPTION
            'Expected exactly one account, changed %',
            affected_count;
    END IF;
END $$;

-- Inspect directly if the block succeeded:
SELECT account_id, credit_limit, version_no
FROM safe_dml_accounts
WHERE account_id = 102;

-- In practice sessions, always discard changes:
ROLLBACK;
```

Key takeaways:

- `GET DIAGNOSTICS ... = ROW_COUNT` reads the row count affected by the preceding `UPDATE` inside the block.
- If the count is **0 or greater than 1**, `RAISE EXCEPTION` aborts with an error.
- When a `DO` statement fails, changes made by that statement are rolled back; inside an explicit PostgreSQL transaction, you still issue `ROLLBACK` to clear the aborted transaction state.
- Because `account_id` is the primary key, a valid match affects at most one row; checking `<> 1` is especially vital to catch **0 rows**.

In applications, a simpler option is managing the transaction in your DB driver, executing `UPDATE ... RETURNING`, verifying **exactly one row**, and calling `COMMIT` only then (otherwise `ROLLBACK`). PL/pgSQL is not required for every operation.

## 12. `UPDATE ... FROM`: Watch Your Join Predicates

In PostgreSQL, `UPDATE ... FROM` updates one table using data from another. Omitting or miswriting the join predicate can turn a targeted update into mass corruption.

### 12.1. New Credit-Limit Source Example

```sql
CREATE TEMP TABLE safe_dml_limit_changes (
    tenant_id INTEGER NOT NULL,
    account_id INTEGER NOT NULL,
    new_credit_limit NUMERIC(12, 2) NOT NULL,
    PRIMARY KEY (tenant_id, account_id)
);

INSERT INTO safe_dml_limit_changes
    (tenant_id, account_id, new_credit_limit)
VALUES
    (10, 101, 1100),
    (10, 102, 1600);
```

The source stages two changes for tenant 10. Safe update pattern with explicit join predicates:

```sql
BEGIN;

UPDATE safe_dml_accounts AS a
SET credit_limit = s.new_credit_limit,
    version_no = a.version_no + 1,
    updated_at = CURRENT_TIMESTAMP
FROM safe_dml_limit_changes AS s
WHERE a.account_id = s.account_id
  AND a.tenant_id = s.tenant_id
  AND a.tenant_id = 10
  AND a.status = 'ACTIVE'
  AND a.deleted_at IS NULL
RETURNING a.account_id, a.tenant_id, a.credit_limit;

ROLLBACK;
```

Expected output: account 101 becomes 1100, account 102 becomes 1600—**two rows** in tenant 10.

### 12.2. Missing Join Condition Is Extremely Dangerous

```sql
-- DANGEROUS: illustrates semantically broken syntax, DO NOT run.
UPDATE safe_dml_accounts AS a
SET credit_limit = s.new_credit_limit
FROM safe_dml_limit_changes AS s
WHERE a.tenant_id = 10;
```

Without `a.account_id = s.account_id` and `a.tenant_id = s.tenant_id`, every tenant 10 account joins against **multiple source rows**. PostgreSQL may pick a value from whichever matching source row it encounters first in `UPDATE ... FROM`; you must **never rely on that arbitrary selection**.

### 12.3. Each Target Row Must Match at Most One Source Row

If the same `account_id` appears multiple times in the source table, `UPDATE ... FROM` produces **nondeterministic results under business rules**. In `safe_dml_limit_changes`, `PRIMARY KEY(tenant_id,account_id)` prevents multiple source rows per key.

When reading from staging tables:

1. Detect duplicate `(tenant_id, account_id)` keys.
2. Apply an explicit resolution policy: reject, pick latest version, or aggregate validly.
3. Ensure the processed source produces **one row per target key**.
4. Only then execute `UPDATE ... FROM`.

Never leave the database to "pick a random row" when multiple source rows collide.

## 13. `DELETE ... USING`: Verifying the Source Relation

PostgreSQL supports `DELETE ... USING` to delete target rows joined against another relation.

Suppose an approved cleanup list exists:

```sql
CREATE TEMP TABLE safe_dml_delete_requests (
    tenant_id INTEGER NOT NULL,
    account_id INTEGER NOT NULL,
    reason TEXT NOT NULL,
    PRIMARY KEY (tenant_id, account_id)
);

INSERT INTO safe_dml_delete_requests
    (tenant_id, account_id, reason)
VALUES
    (10, 104, 'Approved cleanup');
```

Trial deletion on matching keys:

```sql
BEGIN;

DELETE FROM safe_dml_accounts AS a
USING safe_dml_delete_requests AS r
WHERE a.account_id = r.account_id
  AND a.tenant_id = r.tenant_id
  AND r.tenant_id = 10
  AND r.reason = 'Approved cleanup'
RETURNING a.account_id, a.tenant_id, a.account_name;

ROLLBACK;
```

On the initial dataset, only account 104 matches, so `RETURNING` emits **one row**.

### 13.1. Two Major Risks

1. **Missing key join predicate:** can match the wrong target set by joining every target row to request rows via broad filters.
2. **Stale request validation:** a row in the deletion-request table might carry the wrong tenant or no longer qualify for deletion at execution time.

Preview with a `SELECT` using the **exact same join conditions**, verify the ID list and count, and only then run `DELETE`.

### 13.2. A Request Table Is Data, Not Automatic Authorization

A row inside `safe_dml_delete_requests` should not suffice on its own without checking:

- Trusted request origin.
- Requester permissions.
- Business rules validating deletability.
- Approval status or expiration windows if required.
- Auditability and recoverability.

In multi-tenant schemas, never join solely on `account_id` if IDs are unique only **within each tenant**.

## 14. Time-Based `UPDATE`: Period Boundaries and Timezones

A scheduled job might require:

> "Deactivate records created **before July 1, 2026 in Vietnam time**."

With a `created_at TIMESTAMPTZ` column, use an **explicit timezone-aware boundary**:

```sql
WHERE created_at < (
    TIMESTAMP '2026-07-01 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
```

For a window spanning June up to the start of July:

```sql
WHERE created_at >= (
    TIMESTAMP '2026-06-01 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
AND created_at < (
    TIMESTAMP '2026-07-01 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
```

This **half-open** interval `[start, end)` avoids dropping records with fractional seconds after `23:59:59`.

### 14.1. Avoid Timezone Drift on "Date" Boundaries

If one machine runs SQL in UTC and another in UTC+7, timezone-naive timestamp predicates select different row sets. For **data-modifying** jobs, this is far more dangerous than in read reports because changes persist.

Always verify:

- **Business timezone**.
- Column type: `DATE`, `TIMESTAMP`, or `TIMESTAMPTZ`.
- **Inclusive** and **exclusive** endpoints.
- When the job runs and whether data is eligible yet.

### 14.2. Time Boundaries Do Not Replace Tenant or Status Checks

Even with exact dates:

```sql
-- DANGEROUS if this does not capture full business criteria.
DELETE FROM accounts
WHERE created_at < :cutoff;
```

can wipe old records across every tenant and status. Combine **scope, status, retention rules, and approvals** with time predicates.

## 15. `NULL`: Never Write `= NULL`

In SQL, `NULL` represents an unknown or missing value. To select **non-soft-deleted rows**, write:

```sql
WHERE deleted_at IS NULL
```

Do not write:

```sql
-- Logic bug: fails to match NULL rows as intended.
WHERE deleted_at = NULL
```

The expression `deleted_at = NULL` normally evaluates to **`UNKNOWN`**, not `TRUE`, causing `WHERE` to exclude those rows.

### 15.1. Negation Predicates and `NULL`

```sql
WHERE status <> 'CLOSED'
```

if `status` is nullable, rows where `status IS NULL` are **not** matched because the comparison returns `UNKNOWN`. That may contradict "every unclosed status, including missing status."

In our practice table `status` is `NOT NULL`, avoiding that trap here; on real tables, always verify each column's nullability.

### 15.2. `COALESCE` Is Not a Cure-All

```sql
WHERE COALESCE(status, 'ACTIVE') = 'ACTIVE'
```

treats rows with **unknown status** as `ACTIVE`. Before using that inside a `DELETE`/`UPDATE`, confirm this reflects an intentional business rule.

## 16. Optional Filter Parameters Can Neutralize `WHERE`

A dangerous application pattern:

```sql
-- Illustrative anti-pattern only; never use for risky mutations.
UPDATE accounts
SET status = 'CLOSED'
WHERE (:account_id IS NULL OR account_id = :account_id);
```

If `:account_id` arrives as `NULL`, `:account_id IS NULL` evaluates `TRUE` for every row, potentially **updating the entire table**.

Similarly:

```sql
WHERE account_id = COALESCE(:account_id, account_id)
```

matches every row with a non-NULL `account_id` whenever the parameter is omitted.

### 16.1. Safer Implementation

For operations targeting **one account**:

1. **Require** non-null `account_id` and `tenant_id` at the API/application layer.
2. Validate types and tenant ownership.
3. Run queries using `WHERE account_id = :account_id AND tenant_id = :tenant_id`.
4. Verify `affected_rows = 1`.
5. If parameters are missing, **reject the request before issuing SQL**.

Never construct `WHERE` via raw string concatenation from user inputs. Use **prepared statements/bind parameters** to stop SQL injection, while remembering that bind parameters protect SQL structure only—they **do not stop a valid yet overly broad predicate**.

### 16.2. Separate Batch Operations into Distinct APIs

Instead of overloading `account_id = NULL` to mean "apply to all accounts," define **two separate service endpoints**:

- `updateOneAccount(accountId, tenantId, ...)`: strictly requires one key.
- `bulkUpdateAccounts(approvedIds, approvalToken, ...)`: requires a bounded, controlled ID list.

Separating single and bulk operations prevents a missing parameter from turning a pinpoint edit into a full-table sweep.

## 17. Avoid Using `LIMIT` as Your Sole Safeguard

A common idea is:

> "To avoid updating the whole table by mistake, just add `LIMIT 1`."

That is insufficient, and PostgreSQL does not support direct `LIMIT` syntax on `UPDATE`/`DELETE` the way some engines do.

### 17.1. `LIMIT 1` Can Still Modify the **Wrong Single Row**

Even in DBMSs supporting row limits on `UPDATE`, capping at 1 row only prevents modifying **many rows**—it **never proves the chosen row is right**. If predicates are wrong or lack deterministic ordering, that single mutated row can belong to another customer.

### 17.2. Batching Safely in PostgreSQL

PostgreSQL typically captures target keys in a CTE before updating/deleting by key:

```sql
BEGIN;

WITH candidates AS (
    SELECT account_id
    FROM safe_dml_accounts
    WHERE tenant_id = 10
      AND status = 'SUSPENDED'
      AND deleted_at IS NULL
    ORDER BY account_id
    LIMIT 2
    FOR UPDATE
)
UPDATE safe_dml_accounts AS a
SET status = 'CLOSED',
    version_no = a.version_no + 1
FROM candidates AS c
WHERE a.account_id = c.account_id
RETURNING a.account_id, a.tenant_id, a.status;

ROLLBACK;
```

This selects **at most 2 eligible candidates** ordered by ID, not an arbitrary permission to mutate any two accounts. Production batches also need business guards, checkpoints, auditing, and idempotent retry handling.

### 17.3. Candidate Ordering Must Be Deterministic

If `ORDER BY` lacks a tie-breaker key, `LIMIT 2` can pick different rows across runs. Use a **stable sort order** such as the primary key whenever batching mutations.

## 18. Soft Delete: Marking Deletion Instead of Physical Removal

In many systems, permanently deleting an account is too risky or violates retention rules. **Soft delete** records a deletion timestamp or flag rather than removing the row.

Example:

```sql
BEGIN;

UPDATE safe_dml_accounts
SET deleted_at = CURRENT_TIMESTAMP,
    version_no = version_no + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = 104
  AND tenant_id = 10
  AND deleted_at IS NULL
RETURNING account_id, tenant_id, deleted_at, version_no;

ROLLBACK;
```

The row remains in the table while application queries filter active rows via:

```sql
WHERE deleted_at IS NULL
```

### 18.1. Benefits and Limitations

**Benefits:**

- Avoids physical deletion and does not normally trigger `ON DELETE CASCADE`.
- Allows visibility restoration by clearing the flag if policy permits.
- Useful for review workflows or cooling-off periods before hard purge.

**Limitations:**

- Every business query must handle `deleted_at` properly to avoid exposing or counting soft-deleted rows.
- `UNIQUE` constraints may require redesign when deleted rows' keys must be reusable.
- Personal data remains stored; soft delete **does not equate** to legal/regulatory erasure.
- Triggers, sync jobs, or reports must understand `deleted_at` semantics.

### 18.2. Soft Delete Needs State Guards and Idempotency Awareness

If retried:

```sql
UPDATE safe_dml_accounts
SET deleted_at = CURRENT_TIMESTAMP
WHERE account_id = 104
  AND deleted_at IS NULL;
```

the first run updates 1 row while the second updates **0 rows** because it is already soft-deleted. While retries do not overwrite state again, the application still must distinguish:

- 0 rows because **already processed**.
- 0 rows because **wrong tenant or unauthorized**.
- 0 rows because **ID does not exist**.

Do not blindly return identical success responses for all 0-row outcomes without explicit policy.

## 19. Hard Delete: Mandatory Relationship and Retention Checks

**Hard delete** removes rows physically:

```sql
DELETE FROM safe_dml_accounts
WHERE account_id = 104
  AND tenant_id = 10;
```

It fits temporary records, erroneous entries with zero transactions, or data past mandatory retention windows. Before deleting, verify:

1. Valid **reason and authorization**.
2. Target row and incoming references.
3. Whether `ON DELETE CASCADE`, `RESTRICT`, `NO ACTION`, `SET NULL`, or triggers apply.
4. Regulatory/audit retention requirements.
5. Recovery capability if process requires it.
6. Execution inside a transaction with `RETURNING` and post-check of related data.

### 19.1. `TRUNCATE` Is Not a Safe `DELETE`

```sql
-- Especially dangerous on real tables; DO NOT run.
TRUNCATE TABLE safe_dml_accounts;
```

`TRUNCATE` empties an entire table and **has no `WHERE` clause to filter rows**. In PostgreSQL it participates in transactions under specific lock/FK rules; in other DBMSs, `TRUNCATE` may commit implicitly or limit rollback behavior.

**Never use `TRUNCATE` as a "faster delete"** when you only intend to remove part of a table. Its purpose and scope are fundamentally different.

### 19.2. `DROP TABLE` Is a Separate Class of Risk

`DROP TABLE` removes the table object itself, not just its rows. It is not a variant of `DELETE WHERE` and carries its own privileges, object dependencies, and recovery paths. In cleanup runbooks, distinguish clearly among **row deletion**, **table emptying**, and **schema object removal**.

## 20. Version Checks to Prevent Concurrent Overwrites

Suppose two operators open account 102 at the same time:

```text
08:00 Client A reads credit_limit=1500, version_no=1
08:01 Client B updates credit_limit=1800, version_no=2
08:02 Client A attempts to write credit_limit=1400 from stale data
```

If Client A simply executes:

```sql
UPDATE safe_dml_accounts
SET credit_limit = 1400
WHERE account_id = 102;
```

it silently overwrites B's newer change.

### 20.1. Optimistic Locking via `version_no`

Client A should send back the version it read:

```sql
UPDATE safe_dml_accounts
SET credit_limit = 1400,
    version_no = version_no + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = 102
  AND tenant_id = 10
  AND version_no = 1
  AND status = 'ACTIVE'
  AND deleted_at IS NULL
RETURNING account_id, credit_limit, version_no;
```

Because Client B already bumped `version_no=2`, A's statement returns **0 rows** instead of overwriting. The application reports a **version conflict** and prompts reload rather than assuming "account not found."

### 20.2. Version Increments Must Be Universal

`version_no` must be incremented consistently across every write path. If one batch script modifies accounts while **forgetting to increment `version_no`**, optimistic locking misses concurrent edits.

With ORMs, verify whether the framework enforces version predicates automatically or whether manual SQL must write `WHERE version_no = expected_version`. Never assume ORMs guard raw SQL writes.

### 20.3. Zero Updated Rows Does Not Pinpoint the Cause

A 0-row result can mean:

- ID 102 does not exist.
- Wrong tenant.
- `status` is no longer `ACTIVE`.
- `deleted_at` is non-`NULL`.
- `version_no` changed.

Applications need **authorized diagnostic checks** to distinguish business errors without leaking whether an out-of-tenant account exists.

## 21. Verifying Changes with Pre/Post Snapshots and Audit Logs

For sensitive edits, capture **before-images** and **after-images** so every mutation is explainable.

A thorough audit entry can include:

```text
operation_id
actor_id
tenant_id
target_table
target_primary_keys
approved_row_count
actual_row_count
before_values
after_values
business_reason
requested_at
committed_at
transaction_outcome
```

Not all fields need to live in one table; design storage around privacy, performance, and audit needs.

### 21.1. Capturing Before-Snapshot Inside the Same Transaction

An **experimental** pattern staging old values in a temp table before updating:

```sql
CREATE TEMP TABLE safe_dml_before_snapshot AS
SELECT
    account_id, tenant_id, status, credit_limit, version_no
FROM safe_dml_accounts
WHERE FALSE;
```

During execution:

```sql
BEGIN;

INSERT INTO safe_dml_before_snapshot
    (account_id, tenant_id, status, credit_limit, version_no)
SELECT
    account_id, tenant_id, status, credit_limit, version_no
FROM safe_dml_accounts
WHERE account_id = 102
  AND tenant_id = 10
  AND status = 'ACTIVE'
  AND deleted_at IS NULL
FOR UPDATE;

UPDATE safe_dml_accounts
SET credit_limit = 1400,
    version_no = version_no + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = 102
  AND tenant_id = 10
  AND status = 'ACTIVE'
  AND deleted_at IS NULL
  AND version_no = 1
RETURNING account_id, credit_limit, version_no;

SELECT
    b.account_id,
    b.credit_limit AS before_limit,
    a.credit_limit AS after_limit,
    b.version_no AS before_version,
    a.version_no AS after_version
FROM safe_dml_before_snapshot AS b
JOIN safe_dml_accounts AS a
    ON a.account_id = b.account_id
WHERE b.account_id = 102;

ROLLBACK;
```

Expected diff starting from initial data:

```text
before_limit=1500, after_limit=1400
before_version=1, after_version=2
```

**Note:** `safe_dml_before_snapshot` was created outside the example transaction. Re-running the example repeatedly in the same session without cleanup can accumulate stale snapshots and duplicate rows in `JOIN`. Production code must key audit rows by a unique **`operation_id`** or structured table key so runs never mix.

### 21.2. Audit Writes Must Share the Transaction for Atomicity

If audit logs must strictly match data changes, write audit rows **inside the same transaction as UPDATE/DELETE**. Writing audits in a separate post-commit call risks persisting data changes while the audit write fails.

Still, logging into a DB table does not solve external publishing. Sending events to Kafka, email, or external APIs calls for an **outbox pattern** with idempotent retries.

### 21.3. Do Not Confuse Audits with Full Backups

An audit table might capture only selected columns or a summary event ("deleted account 101"). It does not replace physical backups for restoring **complete schema structures and relationships** after severe mistakes. Verify true recovery capability before large deletions.

## 22. Post-`COMMIT` Verification

`RETURNING` and `SELECT` inside a transaction inspect pre-commit state. After `COMMIT` succeeds, critical operations can re-read state:

```sql
SELECT account_id, tenant_id, status, credit_limit, version_no
FROM safe_dml_accounts
WHERE account_id = 102
  AND tenant_id = 10;
```

Unlike in-transaction reads, this confirms committed state. In replicated environments:

- A **read replica** can lag behind and miss freshly committed primary writes.
- Route post-commit verification to the primary or use appropriate consistency guarantees to avoid falsely concluding "COMMIT failed."
- Concurrent transactions may update the row right after commit, altering subsequent reads; use audit logs/versions/snapshots to tell your change apart from later ones.

### 22.1. Successful `COMMIT` Is the Critical Boundary

Even after DML `RETURNING` emits the right rows, deferred constraints or system errors **can still fail the commit**. Report completion only after the client receives the driver's commit confirmation.

If the connection drops mid-commit, the application may face an **ambiguous commit outcome**. Rely on **operation IDs/idempotency keys** and reconciliation queries rather than blindly retrying non-idempotent writes.

### 22.2. Checking Totals and Cross-Table Invariants

After `UPDATE`, verify:

- Total accounts per tenant stays constant when only status updates.
- Total `credit_limit` within scope rises or drops by the expected delta.
- Invoices remain intact when updating an account attribute (absent cascading triggers).
- Accounts outside the target list remain unaltered.

After `DELETE`, verify:

- Target keys no longer exist.
- Related records conform to FK and business retention rules.
- Zero unexpected rows vanished.
- Archive/audit counts match the approved deletion manifest.

## 23. Least Privilege: Preventing Bad SQL Before It Runs

Even disciplined workflows encounter human error. Proper permissions **limit the blast radius**.

### 23.1. Separating Read and Write Roles

Reporting roles typically need only `SELECT`; they **should never hold `UPDATE`, `DELETE`, or `TRUNCATE`** without explicit justification.

Operational update roles should receive write grants strictly on **required tables and columns**, rather than database-wide admin rights.

PostgreSQL illustration (requires existing roles and admin privileges):

```sql
-- Example privilege grant on a real business table; do not run directly
-- unless corresponding roles and policies exist:
GRANT SELECT, UPDATE (credit_limit)
ON TABLE accounts
TO billing_operator;
```

Column-level grants on `credit_limit` stop that role from modifying protected columns such as `status`, yet **do not replace `WHERE`**: the role can still update `credit_limit` across every row unless bounded by other controls.

### 23.2. Row-Level Security (RLS) in PostgreSQL

For multi-tenant systems, PostgreSQL **Row-Level Security** restricts which rows a role may read or write. RLS adds defense in depth if a query omits tenant filters.

However:

- RLS applies only when properly enabled and enforced for the active role and table.
- Table owners, privileged roles, or misconfigured policies may bypass RLS.
- RLS does not verify **expected row counts** or **specific business intent**.

Keep explicit `WHERE tenant_id = ...` filters, authorization checks, and `affected_rows` validation. Never treat RLS as permission to omit `WHERE`.

### 23.3. Separating Environments and Production Access

Sound organizational controls:

- Default SQL clients to **read-only** connections when inspecting production.
- Require explicit, time-bound, or approved elevation for production writes.
- Use representative schema data in staging without unnecessarily copying sensitive production PII.
- Route large changes through reviewed migrations or tooling rather than untracked ad-hoc scripts.

These practices reinforce SQL-level safeguards without replacing them.

## 24. Client "Safe Updates" Modes: Helpful but Limited

Several SQL clients and engines include warnings or blockers for un-filtered `UPDATE`/`DELETE`.

### 24.1. MySQL `SQL_SAFE_UPDATES`

MySQL provides the `SQL_SAFE_UPDATES` session variable (shown as "safe update mode" in some GUIs). When enabled, it blocks `UPDATE`/`DELETE` statements lacking key-based predicates or MySQL-recognized limits.

```sql
-- MySQL example, NOT valid PostgreSQL:
SET SQL_SAFE_UPDATES = 1;
```

Never mistake this for proof that your target set is right:

- Key-based predicates can still match **huge numbers of rows**.
- Row limits prevent full-table wipes while still risking updating the **wrong rows**.
- Session settings can differ across connections.
- PostgreSQL has no `SQL_SAFE_UPDATES` variable.

### 24.2. IDE and SQL Client Warnings

Many IDEs warn on `UPDATE`/`DELETE` lacking `WHERE`, offer "preview affected rows," or ask confirmation. Exact behavior depends on tool and configuration.

Treat them as **helpful tripwires**, knowing they cannot tell whether a condition truly means "only terminated contracts in tenant 10" if you wrote the wrong predicate.

## 25. Operational Pre-During-Post Checklist

### 25.1. Before Running

| Check | Question |
|---|---|
| Environment | Is this definitely the right database, schema, and tenant? |
| Privileges | Is the active role scoped to least privilege? |
| Business approval | Is the change reason formally approved? |
| Target keys | Are all target IDs accurate and complete? |
| State guards | Should `status`, `deleted_at`, and `version_no` be checked? |
| Cardinality | Do you expect 1 row, N rows, or a strict cap? |
| Relationships | Could FKs, triggers, or cascades alter child tables? |
| Time | Are date predicates, boundaries, and timezones unambiguous? |
| Recovery | Are transactions, backups/snapshots, and a rollback plan ready? |

### 25.2. During Execution

1. Start a transaction when verification precedes commit.
2. Lock or capture target keys when needed rather than counting blindly.
3. Run DML with full `WHERE` guards and `RETURNING` where supported.
4. Verify **exact modified row count** and **exact returned ID list**.
5. Reconcile before/after values and related-table invariants.
6. If anything deviates from expectation, **`ROLLBACK`**.
7. Only when all checks pass, **`COMMIT`**.

### 25.3. After Execution

- Confirm commit completed cleanly.
- Re-read with appropriate consistency (watch replica lag).
- Match audit records by operation ID, row count, and key list.
- Document the change: **what changed, how many rows, when, and who approved**.
- If anomalies arise, trigger the prepared rollback or compensation runbook.

## 26. Common Pitfalls Table

| Assumption or Practice | Problem | Fix |
|---|---|---|
| "Having `WHERE` makes it safe" | `WHERE` can still match true everywhere or too broadly | Preview key list and check row count |
| "`UPDATE 1` means the right row changed" | One row can still be the wrong ID or tenant | Inspect `RETURNING` and reconcile keys |
| "`DELETE 1` means only one row vanished DB-wide" | FK cascades or triggers can hit other tables | Audit relationships and child data |
| "Prior `SELECT` guarantees `UPDATE` hits identical rows" | Concurrent transactions can change rows | Lock rows, check versions, operate on captured IDs |
| "Wrapping in a transaction makes edits automatically safe" | Transactions cheerfully commit wrong edits too | Assert invariants before committing |
| "`ROLLBACK` undoes committed statements" | Committed transactions cannot be rolled back | Perform controlled recovery or compensation |
| "`RETURNING` proves changes saved durably" | Runs inside uncommitted transactions too | Verify successful `COMMIT` |
| "Adding `LIMIT 1` prevents mistakes" | Can still corrupt one wrong row; unsupported directly in PostgreSQL | Target exact PKs and enforce row-count guards |
| "Hard-deleting an account leaves invoices intact" | `ON DELETE CASCADE` deletes child rows too | Inspect FKs and financial retention rules |
| "`WHERE deleted_at = NULL` selects active rows" | `= NULL` yields `UNKNOWN` | Use `IS NULL` |
| "Missing parameter makes optional filter harmless" | `:id IS NULL OR ...` matches entire table | Require parameters in API and SQL |
| "In `UPDATE FROM`, each target matches one source" | Missing join keys or duplicate source keys break determinism | Enforce unique source keys per target |
| "`ROW_NUMBER` previews safely guide updates" | Row numbers aren't stable keys; sort order shifts | Key by PK and `operation_id`-scoped snapshots |
| "No SQL error means row count was right" | `UPDATE 0` is syntactically valid | Assert expected modified row count |
| "Pre-write `COUNT(*)` guarantees exact batch size" | Set can change concurrently | Guard at write time via locks, versions, or isolation |
| "Soft delete equals physical deletion" | Rows persist and leak into unfiltered queries | Enforce active filters and purge policies |
| "Safe update mode stops every mistake" | Tooling lacks business intent awareness | Combine independent verification layers |
| "Everything rolls back cleanly" | Sequences, emails, external APIs have side effects | Use outbox/idempotency and planned recovery |

## 27. Hands-On Exercises

Use the **initial state** of `safe_dml_accounts` and `safe_dml_invoices` from Section 2 for each exercise unless noted otherwise. Run DML exercises inside `BEGIN ... ROLLBACK`. For conceptual questions, specify **expected row counts**, **affected keys**, and **mandatory checks**, not merely a `WHERE` snippet.

### Exercise 1 — Distinguishing Dangerous Statements

Compare:

```sql
UPDATE safe_dml_accounts SET status = 'CLOSED';
```

versus:

```sql
UPDATE safe_dml_accounts
SET status = 'CLOSED'
WHERE account_id = 103
  AND tenant_id = 10
  AND status = 'SUSPENDED'
  AND deleted_at IS NULL;
```

On the initial dataset, how many rows does each affect? Why is the second `WHERE` safer?

### Exercise 2 — Previewing the Exact Target Set

Write a `SELECT` returning `account_id, tenant_id, status, credit_limit, version_no` before closing account 103 in tenant 10. Also write a `COUNT(*)` query with identical predicates and predict the result.

### Exercise 3 — Trial Update in a Transaction

Write `BEGIN`, an `UPDATE ... RETURNING` setting account 102's limit to 1400, a post-update verification `SELECT`, and `ROLLBACK`. After rollback, what are account 102's credit limit and version?

### Exercise 4 — `DELETE` and Cascades

How many invoices does account 101 have? If you run `DELETE FROM safe_dml_accounts WHERE account_id=101 RETURNING account_id` inside a transaction, how many rows does `RETURNING` emit and how many invoices cascade-delete? What happens after `ROLLBACK`?

### Exercise 5 — Mismatched Tenant

Write an `UPDATE` with `account_id=201 AND tenant_id=10`. On the initial dataset, how many rows are affected? How should an application respond if the request expected to edit one row?

### Exercise 6 — `WHERE 1=1`

Explain why `WHERE 1=1` makes a `DELETE` no safer than omitting `WHERE`. Describe how to confirm a predicate selects only approved IDs.

### Exercise 7 — `NULL` Handling

Which predicate selects non-soft-deleted accounts:

```sql
WHERE deleted_at = NULL
```

or:

```sql
WHERE deleted_at IS NULL
```

Why?

### Exercise 8 — Interpreting Row Counts

An operation must update **one account**. You run `UPDATE ... RETURNING` and receive **0 rows**. Name at least three possible causes and how to handle them.

### Exercise 9 — `UPDATE ... FROM` Missing Keys

`safe_dml_limit_changes` holds updates for accounts 101 and 102. Why is:

```sql
UPDATE safe_dml_accounts AS a
SET credit_limit = s.new_credit_limit
FROM safe_dml_limit_changes AS s
WHERE a.tenant_id = 10;
```

wrong? Write the minimal required join predicates and tenant scope.

### Exercise 10 — Soft Delete

Write an `UPDATE` soft-deleting account 104 in tenant 10 only when `deleted_at IS NULL`, with `RETURNING` and `ROLLBACK`. Does updating `deleted_at` cascade-delete invoices in the sample schema?

### Exercise 11 — Optimistic Locking

Suppose Client A read `version_no=1` for account 102, while Client B bumped it to 2. Write the `UPDATE` predicates preventing an overwrite. How many rows does `RETURNING` yield when the version mismatches?

### Exercise 12 — Is Counting Enough?

A batch must update `{101,102}`, yet `RETURNING` returns `{102,103}`. Both have two rows. Why must you still `ROLLBACK`?

### Exercise 13 — Half-Open Time Intervals

Write predicates selecting records created in **June 2026 Vietnam time**, including the exact start of June and excluding July 1 at midnight. Why avoid `23:59:59`?

### Exercise 14 — Blocking Missing Parameters

Why is `WHERE (:account_id IS NULL OR account_id=:account_id)` dangerous in a delete query? Design safer input validation and SQL for a single-account deletion API.

### Exercise 15 — Least-Privilege Grants

A role needs only to edit `credit_limit`, never delete accounts. State the grant principle and explain why `UPDATE(credit_limit)` still fails to prevent full-table limit overwrites.

### Exercise 16 — Concurrency Between Preview and Update

User A inspects `status='ACTIVE', version_no=1` for account 102. Before A writes, User B changes status or version. Why doesn't the earlier `SELECT` keep A safe? Name two techniques to protect against this.

### Exercise 17 — `LIMIT` Does Not Guarantee the Right Target

Suppose an engine allows `UPDATE ... LIMIT 1`. Why can it still edit the wrong record? How does PostgreSQL safely batch updates by key?

### Exercise 18 — Pre- and Post-Commit Verification

Describe a workflow to update **exactly 50 approved records**: what checks happen before running, inside the transaction, and after commit? What should you do if only 49 rows change?

### Exercise 19 — Auditing and Recoverability

If a hard delete is approved for 100 accounts, what metadata and snapshots should you store to explain the change and support recovery? Does `RETURNING` replace backups?

### Exercise 20 — Policy-Guarded Safe Query Design

Requirement: "Close accounts that are **`SUSPENDED`**, **not soft-deleted**, belong to tenant 10, **only when candidate count is 1 or 2**." Write or describe a CTE capturing target keys, counting candidates, locking rows, updating only that set, and returning updated IDs. What is expected if 3 candidates match?

<details>
<summary>Answer Hints and Solutions</summary>

**Exercise 1:** Without `WHERE`, it updates all **6 rows** if authorized; the second targets only account **103** (1 row) in the initial state. Combining key, tenant, status, and `deleted_at` accurately encodes intent.

**Exercise 2:**

```sql
SELECT account_id, tenant_id, status, credit_limit, version_no
FROM safe_dml_accounts
WHERE account_id = 103
  AND tenant_id = 10
  AND status = 'SUSPENDED'
  AND deleted_at IS NULL;

SELECT COUNT(*) AS candidate_count
FROM safe_dml_accounts
WHERE account_id = 103
  AND tenant_id = 10
  AND status = 'SUSPENDED'
  AND deleted_at IS NULL;
-- 1.
```

**Exercise 3:**

```sql
BEGIN;
UPDATE safe_dml_accounts
SET credit_limit = 1400,
    version_no = version_no + 1
WHERE account_id = 102
  AND tenant_id = 10
  AND version_no = 1
RETURNING account_id, credit_limit, version_no;
SELECT credit_limit, version_no
FROM safe_dml_accounts WHERE account_id = 102;
ROLLBACK;
```

After rollback, values return to **1500 and version 1** assuming no prior commit altered them.

**Exercise 4:** Account 101 has **2 invoices** (1001, 1002). `DELETE ... RETURNING` returns **1 account row**, while FK `ON DELETE CASCADE` deletes **2 invoices** inside the transaction. `ROLLBACK` restores both the account and invoices.

**Exercise 5:** **0 rows**, because account 201 belongs to tenant 20. When expecting one row, treat 0 as a **failure**, roll back/do not commit, and report a scope mismatch; never strip the tenant check just to make the update succeed.

**Exercise 6:** `WHERE 1=1` is always true and narrows nothing. Preview primary keys, count candidates, compare against an approved ID manifest, and inspect `RETURNING` post-DML.

**Exercise 7:** Use `IS NULL`. Comparing with `= NULL` evaluates to `UNKNOWN`, failing to match in `WHERE`.

**Exercise 8:** 0 rows can occur when the ID doesn't exist, tenant doesn't match, status changed, `deleted_at` is set, or `version_no` no longer matches. Do not claim success when 1 row is expected; inspect via authorized diagnostics and return an appropriate conflict/not-found error.

**Exercise 9:** The query omits key joins, allowing each tenant 10 target to match multiple source rows. Require:

```sql
WHERE a.account_id = s.account_id
  AND a.tenant_id = s.tenant_id
  AND a.tenant_id = 10
```

and ensure the source contains **at most one row per `(tenant_id,account_id)`**.

**Exercise 10:**

```sql
BEGIN;
UPDATE safe_dml_accounts
SET deleted_at = CURRENT_TIMESTAMP,
    updated_at = CURRENT_TIMESTAMP,
    version_no = version_no + 1
WHERE account_id = 104
  AND tenant_id = 10
  AND deleted_at IS NULL
RETURNING account_id, deleted_at, version_no;
ROLLBACK;
```

No physical `DELETE` executes, so **FK `ON DELETE CASCADE` does not trigger** in the sample schema.

**Exercise 11:** Filter with `WHERE account_id=102 AND tenant_id=10 AND version_no=1` alongside status guards. Once version is 2, `UPDATE ... RETURNING` yields **0 rows**, handled as a version conflict.

**Exercise 12:** Despite a count of 2, the **key set is wrong**: account 101 was missed and account 103 was wrongly altered. Roll back and fix the predicate rather than trusting row count alone.

**Exercise 13:**

```sql
WHERE created_at >= (
    TIMESTAMP '2026-06-01 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
AND created_at < (
    TIMESTAMP '2026-07-01 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
```

A half-open interval captures sub-second timestamps on June 30; `23:59:59` can drop fractional seconds.

**Exercise 14:** When `:account_id` is `NULL`, the left side of `OR` is true for every row. Require non-null `account_id`, bind parameters, write `WHERE account_id=:account_id AND tenant_id=:tenant_id`, check permissions, and assert `affected_rows=1`.

**Exercise 15:** Grant only `SELECT` and `UPDATE(credit_limit)` on needed tables without `DELETE`, `TRUNCATE`, or unnecessary admin roles. Still, column-level UPDATE lets that role overwrite **every row's limit** under a wide `WHERE`; constrain queries at SQL/API layers and optionally via RLS.

**Exercise 16:** Data can mutate between read and write. Use **optimistic locking** (`version_no` in `WHERE`) or **`SELECT ... FOR UPDATE` row locking inside a transaction**, paired with `RETURNING`/row-count verification.

**Exercise 17:** Limiting row count does not validate identity, and lacking a tie-breaking sort picks rows nondeterministically. PostgreSQL uses a CTE choosing PKs with deterministic `ORDER BY` and `LIMIT`, then joins via `UPDATE ... FROM candidates`.

**Exercise 18:** Pre-run: verify all 50 approved IDs, current states, FKs/triggers, and snapshots. In-transaction: update **the exact key list**, assert all 50 IDs and expected values in `RETURNING`, check related invariants. If only 49 update, **roll back** and inspect the missing ID; never commit a partial batch when policy requires all 50. Post-commit: re-read consistently and record audit/operation ID.

**Exercise 19:** Record operation ID, actor/approver, reason, tenant scope, ID list, relevant pre-change snapshots, direct and cascaded row counts, commit timestamp/outcome, and schema/backup versions. `RETURNING` reports direct SQL output only and **never replaces full backups or recovery capability**.

**Exercise 20:** Use a `candidates` CTE selecting IDs with `tenant_id=10`, `status='SUSPENDED'`, `deleted_at IS NULL`, and `FOR UPDATE`; a `guard` CTE counting them; and an `UPDATE` CTE joining `candidates` gated by `COUNT BETWEEN 1 AND 2`, returning `account_id` via `RETURNING`. See Section 10 for the complete SQL. If 3 candidates match, **zero rows change** and 0 rows return; the caller must treat this as a **guard rejection**, not success.

</details>

## 28. Standard Operational Workflow

Before every significant data modification or deletion, follow this framework:

```text
DEFINE
  - Right database / schema / tenant?
  - Business goal and target keys?
  - Exact expected row count and values?
  - Relevant FKs, triggers, or retention rules?
         │
         ▼
PREVIEW
  - SELECT IDs and prior state
  - COUNT candidate rows
  - Reconcile against approved list
  - Stage snapshot / audit / recovery plan
         │
         ▼
TRANSACT
  - BEGIN
  - Lock key set / check version as needed
  - UPDATE or DELETE with full WHERE predicates
  - RETURNING directly affected IDs and values
         │
         ▼
VERIFY
  - Right row count and exact ID list?
  - Right new state?
  - Related tables / cascades clean?
  - Zero out-of-scope edits?
         │
         ├── NO  → ROLLBACK, investigate, revise plan
         │
         └── YES → COMMIT, confirm success
                          │
                          ▼
                   RE-READ / RECONCILE
                   - Verify committed state
                   - Store operation ID / audit
                   - Report outcome and any alerts
```

Minimal PostgreSQL template when **modifying one specific account**:

```sql
BEGIN;

-- 1. Inspect and lock the row inside the transaction.
SELECT account_id, tenant_id, status, version_no
FROM safe_dml_accounts
WHERE account_id = 103
  AND tenant_id = 10
FOR UPDATE;

-- 2. Update with protective conditions.
UPDATE safe_dml_accounts
SET status = 'CLOSED',
    version_no = version_no + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = 103
  AND tenant_id = 10
  AND status = 'SUSPENDED'
  AND version_no = 1
  AND deleted_at IS NULL
RETURNING account_id, tenant_id, status, version_no;

-- 3. Operator or application MUST verify:
--    exact count 1 row, account_id 103, status CLOSED, version_no 2.
--    On any discrepancy, ROLLBACK instead of COMMIT.

ROLLBACK; -- Practice session: discard test edits.
```

In production code, verification must be **enforced programmatically to block commits**, not left as a comment reminder.

## 29. Conclusion

**Preventing accidental table-wide mutations** takes more than merely writing a `WHERE` clause. A syntactically valid yet broad `WHERE`, a missing join predicate, a nullable optional filter parameter, or a cascading FK (`ON DELETE CASCADE`) can all push the blast radius far beyond what you intended.

Three rules to remember:

1. **Identify accurately before writing:** enforce primary keys, tenant scope, state guards, and version checks; preview **target IDs** and **expected row counts**.
2. **Verify before committing:** wrap work in transactions, assert `RETURNING`/row counts, reconcile before-after states and related tables, and **roll back** on any mismatch.
3. **Contain the blast radius:** enforce least privilege, separate bulk APIs, keep audits, honor soft/hard delete policies, preserve recovery options, and guard against concurrency races.

An `UPDATE` or `DELETE` is genuinely safe not merely when it **runs without errors**, but when you can prove: **"Exactly which records changed, why, under whose authority, with what outcome, and how can we audit or recover them?"**
