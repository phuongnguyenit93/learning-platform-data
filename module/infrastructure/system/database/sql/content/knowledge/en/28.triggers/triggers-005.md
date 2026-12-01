# Handling a Statement That Modifies Multiple Rows

In SQL, an `INSERT`, `UPDATE`, or `DELETE` statement **does not necessarily modify just one row**. An `UPDATE ... WHERE tenant_id = 1` statement can update hundreds of accounts; a `DELETE` can remove an entire batch of expired orders; an `INSERT ... SELECT` can insert thousands of records. When such operations fire **triggers**, the code must properly handle **the entire affected row set**, never assuming each statement affects only a single record.

Consider a system that needs to record:

- **Per-row logging:** which account changed its balance, from what amount to what amount.
- **Per-statement logging:** during one `UPDATE`, for each tenant, how many accounts were evaluated, how many accounts actually changed balance, and what was the total delta.
- **Safety rule:** if one row is invalid, the operation must fail per transaction semantics rather than silently committing partial results.

Problems arise when a trigger author uses a single variable to hold an ID, writes logic handling only the first row, or computes aggregates over intermediate table state while a statement is in the middle of modifying multiple rows.

This lesson belongs to the **Trigger** chapter of **Database SQL**, using **PostgreSQL** as the primary practice environment. We will distinguish **row-level triggers** from **statement-level triggers**, use `OLD`/`NEW` and **transition tables** (`OLD TABLE` and `NEW TABLE`), build set-based auditing and aggregation examples, and compare **SQL Server, Oracle, MySQL, and SQLite**.

> **Most important goal:** determine whether a trigger receives **one old/new row pair** or **a multi-row set**, and write the logic accordingly. A SQL statement modifying 0, 1, or 10,000 rows must have well-defined behavior.

## 1. How Many Rows Can a Single DML Statement Affect?

Look at three commands:

```sql
-- Can modify at most one row if account_id is the PRIMARY KEY.
UPDATE accounts_demo
SET balance = balance + 10
WHERE account_id = 101;

-- Can modify multiple rows.
UPDATE accounts_demo
SET balance = balance + 10
WHERE tenant_id = 1;

-- May modify zero rows if account_id 999 does not exist.
UPDATE accounts_demo
SET balance = balance + 10
WHERE account_id = 999;
```

Each of these is **a single statement**. The difference lies in **how many rows match the condition** and are successfully updated.

| Rows updated | What happens to a row-level trigger | What happens to a statement-level trigger |
|---:|---|---|
| 0 | No rows for the trigger to execute on | The statement trigger can still run **once** |
| 1 | Runs for 1 row | Runs once |
| 3 | Runs for 3 rows | Runs once |
| 10,000 | Runs for 10,000 rows | Runs once |

This table describes typical behavior in **PostgreSQL and DBMSs supporting both trigger levels**. Exact trigger firing also depends on **events**, `WHEN` clauses, `UPDATE OF` column lists, trigger enabled status, and DBMS-specific features.

### 1.1. Counting "Updated Rows" Differs from "Actually Changed Values"

The statement:

```sql
UPDATE accounts_demo
SET balance = balance
WHERE account_id IN (101, 102);
```

is still an **`UPDATE` targeting two rows**, even though `balance` keeps its numeric value. Depending on the DBMS, it can still fire update triggers and report two affected rows.

If the audit requirement is "only log when the balance actually differs," the trigger must **compare before and after values**. You cannot assume every row passing through an `UPDATE` represents a business value change.

### 1.2. One SQL Line Does Not Mean One Unit of Data

The following commands can also process **many rows in a single statement**:

```sql
INSERT INTO target_table (id, value)
SELECT id, value
FROM staging_table
WHERE is_valid = TRUE;
```

```sql
DELETE FROM order_items
WHERE order_id IN (101, 102, 103);
```

With `MERGE`, one statement can choose different insert/update/delete actions, and how triggers fire per action depends on the **DBMS and version**. Never mechanically infer trigger invocation counts from the number of SQL lines or `WHEN` clauses.

## 2. Two Trigger Levels: FOR EACH ROW and FOR EACH STATEMENT

### 2.1. Row-Level Triggers

In PostgreSQL:

```sql
CREATE TRIGGER trigger_name
AFTER UPDATE ON table_name
FOR EACH ROW
EXECUTE FUNCTION trigger_function();
```

If an `UPDATE` touches three rows, the row-level trigger fires **for each row**. Within each invocation:

- `OLD` represents the **pre-change value of the current row**.
- `NEW` represents the **post-change value of the same row**.
- The logic directly sees **one OLD/NEW pair**.

This is suitable for writing one log line for **each changed record**, or validating conditions on each individual row.

### 2.2. Statement-Level Triggers

In PostgreSQL:

```sql
CREATE TRIGGER trigger_name
AFTER UPDATE ON table_name
FOR EACH STATEMENT
EXECUTE FUNCTION trigger_function();
```

An `UPDATE` modifying three rows still fires the trigger **once** at the statement level.

At this level:

- There is no single `OLD`/`NEW` row pair naturally representing the entire command.
- Row-trigger `OLD`/`NEW` **are not a three-row list**.
- To inspect the entire before/after row sets, PostgreSQL provides **transition relations** on eligible `AFTER` triggers.

### 2.3. Which Goal Suits Each Level?

| Goal | Row-level trigger | Statement-level trigger |
|---|---|---|
| Check non-negative balance per account | Suits `BEFORE EACH ROW` | May require a different set-based check |
| Write one audit record per account whose balance changed | Suitable | Suitable using transition tables and set-based SQL |
| Compute total delta for the whole statement | Possible, but requires careful accumulation | Usually more natural with transition sets |
| Execute an aggregate operation for 10,000 rows | 10,000 invocations; easily expensive | One invocation; enables set processing |
| Inspect an `UPDATE` matching zero rows | Zero row-trigger invocations | Can run with empty transition sets |

**Note:** a statement-level trigger is not automatically "faster than every row-level trigger." It can execute an expensive scan or cause lock contention if poorly written. Its strength is the **opportunity for set-based processing** rather than running the same query repeatedly N times.

## 3. Sample Dataset: Five Accounts Across Two Tenants

The main section uses **PostgreSQL**. Create three tables isolated from real systems:

1. `accounts_demo` — current balances.
2. `account_row_audit_demo` — per-row log of balance changes.
3. `account_statement_audit_demo` — per-tenant summary log for each `UPDATE` statement.

### 3.1. Creating the Accounts Table

```sql
CREATE TABLE accounts_demo (
    account_id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    owner_name TEXT NOT NULL,
    balance NUMERIC(14, 2) NOT NULL
        CHECK (balance >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
```

`account_id` is the primary key, meaning **one account ID identifies at most one row**. In this lesson, `account_id` and `tenant_id` are treated as **stable identifiers** that do not change when updating balances. This assumption matters when joining `OLD TABLE` and `NEW TABLE` later.

### 3.2. Loading Data

```sql
INSERT INTO accounts_demo
    (account_id, tenant_id, owner_name, balance)
VALUES
    (101, 1, 'An',   100.00),
    (102, 1, 'Binh', 200.00),
    (103, 1, 'Chi',   80.00),
    (201, 2, 'Dung',  50.00),
    (202, 2, 'Em',   120.00);
```

| account_id | tenant_id | owner_name | balance |
|---:|---:|---|---:|
| 101 | 1 | An | 100.00 |
| 102 | 1 | Binh | 200.00 |
| 103 | 1 | Chi | 80.00 |
| 201 | 2 | Dung | 50.00 |
| 202 | 2 | Em | 120.00 |

Initially there are **5 accounts**: tenant 1 has total balance **380.00**; tenant 2 has total balance **170.00**. This is illustrative data, not a real financial ledger.

### 3.3. Creating the Row-Level Audit Table

```sql
CREATE TABLE account_row_audit_demo (
    audit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    account_id INTEGER NOT NULL,
    old_balance NUMERIC(14, 2) NOT NULL,
    new_balance NUMERIC(14, 2) NOT NULL,
    delta NUMERIC(14, 2) NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
```

Each audit record contains:

- `account_id`: the target row that changed.
- `old_balance` and `new_balance`: before and after values.
- `delta = new_balance - old_balance`: the change for that row.
- `recorded_at`: timestamp when logged.

### 3.4. Creating the Statement-Level Audit Table

```sql
CREATE TABLE account_statement_audit_demo (
    audit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    matched_rows BIGINT NOT NULL,
    changed_rows BIGINT NOT NULL,
    total_delta NUMERIC(14, 2) NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
```

In this table:

- `matched_rows`: number of tenant rows processed by the `UPDATE` statement, **including rows whose balance didn't change**.
- `changed_rows`: number of rows whose `balance` actually changed.
- `total_delta`: total difference of new minus old balances.

One `UPDATE` spanning multiple tenants can insert **one summary row per tenant**, not necessarily just one single summary row overall. The final number of audit rows depends on **which tenant groups had updated rows**.

> **Reproducible practice:** create the schema and sample data **once**. The `UPDATE` tests below are wrapped in `BEGIN ... ROLLBACK` so you can re-run from the initial balances. If you need a clean reset, use a dedicated practice schema/database and manage DDL intentionally—never run destructive commands on real tables.

## 4. Main Scenario: One UPDATE Affecting Two Accounts

Suppose we want to transfer **30 units** from account 101 to account 102 within tenant 1:

```sql
UPDATE accounts_demo
SET balance = CASE account_id
    WHEN 101 THEN balance - 30.00
    WHEN 102 THEN balance + 30.00
    ELSE balance
END
WHERE account_id IN (101, 102);
```

This is **a single `UPDATE` statement** whose condition selects two rows.

| account_id | Balance before | Balance after | Delta |
|---:|---:|---:|---:|
| 101 | 100.00 | 70.00 | -30.00 |
| 102 | 200.00 | 230.00 | +30.00 |

Tenant 1's total remains **380.00**.

Expected output from the audit system:

- **Two row-audit records**: one per account.
- **One statement-audit record for tenant 1**: `matched_rows=2`, `changed_rows=2`, `total_delta=0`.

### 4.1. Why Can't We Assume Only One OLD/NEW Exists for the Statement?

The row trigger invocation for account 101 sees:

```text
OLD.account_id = 101
OLD.balance    = 100
NEW.account_id = 101
NEW.balance    = 70
```

On the invocation for account 102, it sees:

```text
OLD.account_id = 102
OLD.balance    = 200
NEW.account_id = 102
NEW.balance    = 230
```

There is no "combined OLD row" carrying both old balances or "combined NEW row" carrying both new balances. To compute the sum `-30 + 30 = 0`, you must **aggregate data across rows** in a controlled manner rather than grabbing values from one row-trigger call as if it represented the whole `UPDATE`.

### 4.2. Do Not Rely on Row Processing Order

PostgreSQL **does not promise** that when updating `WHERE account_id IN (101, 102)`, row 101's trigger runs before row 102's. Execution plans, storage layout, and concurrent changes affect order.

Hence, logic such as:

```text
If first account then initialize total;
if last account then write total;
```

is hazardous without a reliable mechanism defining first/last and protecting state. A statement-level trigger with transition sets is a far more natural fit for this aggregation.

## 5. PostgreSQL: BEFORE ROW Trigger Validating Each Row

Before writing audits, we can declare a **validation trigger**. The table already has `CHECK (balance >= 0)`; this trigger illustrates row-level checking via `NEW`, not as a replacement for the constraint.

### 5.1. Creating the Trigger Function

```sql
CREATE OR REPLACE FUNCTION check_account_balance_demo()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.balance < 0 THEN
        RAISE EXCEPTION
            'Account % would have negative balance %',
            NEW.account_id, NEW.balance
            USING ERRCODE = '23514';
    END IF;

    NEW.updated_at := clock_timestamp();

    RETURN NEW;
END;
$$;
```

### 5.2. Attaching BEFORE UPDATE FOR EACH ROW

```sql
CREATE TRIGGER trg_account_check_demo
BEFORE UPDATE OF balance ON accounts_demo
FOR EACH ROW
EXECUTE FUNCTION check_account_balance_demo();
```

In each invocation:

1. `NEW.balance` holds the proposed post-`SET` value for the current row.
2. If negative, `RAISE EXCEPTION` prevents the `UPDATE` from completing successfully.
3. If valid, the trigger updates `NEW.updated_at`.
4. `RETURN NEW` allows processing of the prepared row to proceed.

For the **two rows** 101 and 102 in the balance transfer example, the trigger runs **twice**. For `UPDATE WHERE account_id=999`, it runs **0 times**.

### 5.3. RETURN NULL in BEFORE ROW Differs from RAISE EXCEPTION

A PostgreSQL `BEFORE ROW` trigger can return `NULL` to **skip the operation for the current row**. This is not an error, and can leave fewer rows actually updated than originally matched `WHERE`.

Conversely, `RAISE EXCEPTION` throws an error; if unhandled in context, it fails the SQL statement and aborts the transaction.

For a rule like "balance must never be negative," **raising an error** is clearer than silently skipping the row. Never use `RETURN NULL` to quietly ignore a critical violation that the application assumes completed.

### 5.4. UPDATE OF Checks Columns Named in SET

`BEFORE UPDATE OF balance` fires based on **whether `balance` is targeted in the `UPDATE` statement**, not whether the final value differs from the starting value.

For example:

```sql
UPDATE accounts_demo
SET balance = balance
WHERE account_id = 101;
```

still fires the `UPDATE OF balance` trigger because `balance` appears in `SET`. To know whether the balance **actually changed**, compare `OLD.balance` and `NEW.balance`.

## 6. PostgreSQL: AFTER ROW Trigger Auditing N Rows Accurately

Let's create a row-level trigger to log **one audit record per row whose balance changed**.

### 6.1. Function Receiving Per-Row OLD and NEW

```sql
CREATE OR REPLACE FUNCTION log_account_row_demo()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO account_row_audit_demo (
        account_id, old_balance, new_balance, delta
    )
    VALUES (
        NEW.account_id,
        OLD.balance,
        NEW.balance,
        NEW.balance - OLD.balance
    );

    RETURN NULL;
END;
$$;
```

Because this is an **AFTER trigger**, the return value is not used to modify the target row; `RETURN NULL` here does not skip the update the way it does in `BEFORE ROW`. The trigger's effective action is inserting into the audit table.

### 6.2. Logging Only When the Value Actually Differs

```sql
CREATE TRIGGER trg_account_row_audit_demo
AFTER UPDATE OF balance ON accounts_demo
FOR EACH ROW
WHEN (OLD.balance IS DISTINCT FROM NEW.balance)
EXECUTE FUNCTION log_account_row_demo();
```

The `WHEN` clause filters out invocations where `balance` did not change:

- `100 → 70`: logged.
- `200 → 230`: logged.
- `100 → 100`: not logged.

PostgreSQL's `IS DISTINCT FROM` handles `NULL` comparisons with clear semantics. In the sample table, `balance` is `NOT NULL`, yet this habit pays off when designing triggers on nullable columns.

### 6.3. Testing an UPDATE Affecting Two Rows

```sql
BEGIN;

UPDATE accounts_demo
SET balance = CASE account_id
    WHEN 101 THEN balance - 30.00
    WHEN 102 THEN balance + 30.00
    ELSE balance
END
WHERE account_id IN (101, 102);

SELECT
    account_id, old_balance, new_balance, delta
FROM account_row_audit_demo
ORDER BY audit_id;

ROLLBACK;
```

Audit **row-set** output:

| account_id | old_balance | new_balance | delta |
|---:|---:|---:|---:|
| 101 | 100.00 | 70.00 | -30.00 |
| 102 | 200.00 | 230.00 | +30.00 |

**Do not rely on `ORDER BY audit_id` to claim account 101 always runs before 102.** The table shows the two expected records, while physical/invocation order must never become a business assumption.

After `ROLLBACK`, both balances and audit rows inserted inside the test transaction are reverted. Sequence/identity counters may still leave ID gaps because sequence allocations do not roll back with transactions; never rely on gapless audit IDs for correctness.

### 6.4. Why Not Use a Single Variable to Log N Rows?

A conceptually flawed trigger snippet looks like:

```sql
-- Wrong idea for a statement-level trigger needing all rows:
-- SELECT account_id INTO v_account_id FROM changed_rows;
-- INSERT INTO log ... VALUES (v_account_id);
```

If the changed set contains 100 accounts, **a single variable `v_account_id` holds only one value**, not a list of 100 IDs. In a row trigger, each invocation has one `NEW.account_id` and writes one audit record; in a statement trigger, you must **process sets** via `INSERT ... SELECT`, aggregation, or an explicit loop.

## 7. PostgreSQL: Transition Tables for Statement-Level Triggers

When you need to process **all rows modified by a statement**, PostgreSQL supports **transition tables** (*transition relations*) on eligible `AFTER` triggers.

They expose:

- **`OLD TABLE`**: the set of row versions **before** the change.
- **`NEW TABLE`**: the set of row versions **after** the change.

On `UPDATE`, a pair of transition tables can contain **multiple rows** corresponding to all updated records.

### 7.1. Comparing OLD/NEW vs. OLD TABLE/NEW TABLE

| Concept | Row-level trigger | Statement-level trigger with transition tables |
|---|---|---|
| Old value | `OLD.balance` of one row | `old_rows` relation containing many old rows |
| New value | `NEW.balance` of one row | `new_rows` relation containing many new rows |
| Unit processed | One row per call | The statement's row set |
| Auditing N rows | Function runs N times, inserting one row each | One `INSERT ... SELECT` can write N rows |
| Computing statement total delta | Must accumulate and coordinate carefully | `SUM(new.balance - old.balance)` over key-joined sets |

**Important:** a transition table is not a permanent regular table. It is a relation **provided by the DBMS for that trigger invocation**, and does not exist as an independent staging table outside that context.

### 7.2. Usage Conditions to Remember

In PostgreSQL:

- Transition relations are declared with `REFERENCING OLD TABLE AS ... NEW TABLE AS ...` in the trigger definition.
- This is available for eligible **`AFTER` triggers** on tables; do not apply the exact syntax blindly to `BEFORE` triggers or unsupported objects.
- `INSERT` provides **NEW TABLE**; `DELETE` provides **OLD TABLE**; `UPDATE` can provide **both**.
- An `UPDATE` trigger with a transition relation **cannot specify a column list like `UPDATE OF balance`** per PostgreSQL restrictions.
- Pay attention to additional rules for constraint triggers, partitions, combined events, and PostgreSQL versions.

Therefore, in the next section we declare **`AFTER UPDATE ON accounts_demo`** without `UPDATE OF balance`, and filter value changes **inside the trigger logic**.

## 8. Building a Per-Tenant Statement-Level Summary Trigger

Requirement: after **every `UPDATE` statement** on `accounts_demo`, write to `account_statement_audit_demo`:

- Which tenant had rows updated.
- How many rows in that tenant were matched/updated.
- How many rows actually had their balance change.
- Total delta `NEW.balance - OLD.balance`.

### 8.1. Trigger Function Processing OLD/NEW Sets

```sql
CREATE OR REPLACE FUNCTION log_account_statement_demo()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    v_source_rows BIGINT;
BEGIN
    SELECT COUNT(*)
    INTO v_source_rows
    FROM new_rows;

    RAISE NOTICE 'Statement UPDATE; rows in transition table=%',
        v_source_rows;

    INSERT INTO account_statement_audit_demo (
        tenant_id,
        matched_rows,
        changed_rows,
        total_delta
    )
    SELECT
        n.tenant_id,
        COUNT(*) AS matched_rows,
        COUNT(*) FILTER (
            WHERE n.balance IS DISTINCT FROM o.balance
        ) AS changed_rows,
        COALESCE(SUM(n.balance - o.balance), 0) AS total_delta
    FROM new_rows AS n
    JOIN old_rows AS o
      ON o.account_id = n.account_id
    GROUP BY n.tenant_id;

    RETURN NULL;
END;
$$;
```

Explanation:

1. `new_rows` and `old_rows` are names we **will bind in the trigger declaration**, not permanent tables from Section 3.
2. `SELECT COUNT(*) FROM new_rows` reports how many rows populated the transition table for this execution.
3. `JOIN ... ON o.account_id = n.account_id` pairs the **old and new versions of the same account**.
4. `COUNT(*)` counts rows touched by the `UPDATE`.
5. `COUNT(*) FILTER (WHERE ... IS DISTINCT FROM ...)` counts rows whose balance actually changed.
6. `SUM(n.balance - o.balance)` computes the net delta, which can be **0 even when multiple rows changed**.
7. `GROUP BY n.tenant_id` creates one summary row for each tenant participating in the statement.

**Design assumption:** `account_id` does not change within the statement. If an update alters `account_id`, joining old and new on `account_id` **fails to match the same row**, corrupting totals. On real tables, use an immutable key or dedicated key-change tracking.

Likewise, the example assumes `tenant_id` does not change; if an account moves between tenants during an `UPDATE`, you must explicitly define whether the delta belongs to the **old tenant, new tenant, or both**. Grouping solely by `n.tenant_id` attributes the entire delta to the new tenant rather than accounting for inter-tenant balance transfers.

### 8.2. Attaching the Trigger with Two Transition Tables

```sql
CREATE TRIGGER trg_account_statement_audit_demo
AFTER UPDATE ON accounts_demo
REFERENCING
    OLD TABLE AS old_rows
    NEW TABLE AS new_rows
FOR EACH STATEMENT
EXECUTE FUNCTION log_account_statement_demo();
```

We now have:

- `trg_account_check_demo`: **BEFORE ROW**, validates and sets `updated_at`.
- `trg_account_row_audit_demo`: **AFTER ROW**, writes an audit row when `balance` changes.
- `trg_account_statement_audit_demo`: **AFTER STATEMENT**, reads the old/new sets and summarizes.

All three triggers participate in the update, serving **three distinct goals**.

### 8.3. Why Can't a Statement Trigger Use NEW.balance?

In a statement-level trigger, there is no "single NEW row" representing the entire statement:

```sql
-- Flawed thinking inside a statement-level trigger:
-- v_delta := NEW.balance - OLD.balance;
```

Instead, write **set-based** SQL:

```sql
SELECT
    SUM(n.balance - o.balance)
FROM new_rows AS n
JOIN old_rows AS o
  ON n.account_id = o.account_id;
```

If the source affects N accounts, this aggregation covers all N matched key pairs without depending on row-execution ordering.

### 8.4. Why Do COUNT(*) and COUNT(changed) Differ?

If an `UPDATE` targets an account while reassigning the same balance:

```sql
UPDATE accounts_demo
SET balance = balance
WHERE account_id = 101;
```

then:

- `matched_rows = 1` because the `UPDATE` touched row 101.
- `changed_rows = 0` because `OLD.balance = NEW.balance`.
- `total_delta = 0`.

Here, `matched_rows` represents **rows that passed through the statement's update operation**, not "all rows matching a standalone SELECT." `BEFORE ROW` triggers that skip rows, other rules, and concurrent access can also make those metrics diverge.

## 9. Practice: One Statement Modifying Two Rows

After creating the triggers in Sections 5, 6, and 8, run a test transaction:

```sql
BEGIN;

UPDATE accounts_demo
SET balance = CASE account_id
    WHEN 101 THEN balance - 30.00
    WHEN 102 THEN balance + 30.00
    ELSE balance
END
WHERE account_id IN (101, 102);

SELECT account_id, balance
FROM accounts_demo
WHERE account_id IN (101, 102)
ORDER BY account_id;

SELECT
    account_id, old_balance, new_balance, delta
FROM account_row_audit_demo
ORDER BY account_id;

SELECT
    tenant_id, matched_rows, changed_rows, total_delta
FROM account_statement_audit_demo
ORDER BY audit_id;

ROLLBACK;
```

### 9.1. Target Table State Inside the Transaction

| account_id | balance |
|---:|---:|
| 101 | 70.00 |
| 102 | 230.00 |

### 9.2. Row Audit Output

| account_id | old_balance | new_balance | delta |
|---:|---:|---:|---:|
| 101 | 100.00 | 70.00 | -30.00 |
| 102 | 200.00 | 230.00 | +30.00 |

There are **2 row-audit records** because both rows changed balance.

### 9.3. Statement Audit Output

| tenant_id | matched_rows | changed_rows | total_delta |
|---:|---:|---:|---:|
| 1 | 2 | 2 | 0.00 |

There is **1 statement-audit record for tenant 1** because both rows belong to that tenant.

**Common pitfall:** `total_delta = 0` does not mean "nothing changed." Account 101 decreased by 30 and account 102 increased by 30; **the two changes cancel out in the sum**. That is why the system tracks `changed_rows` alongside detailed audit entries.

After `ROLLBACK`:

- Balances revert to 100 and 200.
- Both row-audit entries from the transaction are discarded.
- The statement-audit entry from the transaction is discarded.

Thus, data changes and audit logs written in **the same database transaction** commit or roll back atomically together.

## 10. An UPDATE Affecting Three Rows, Two Tenants, or Zero Rows

### 10.1. Three Rows in the Same Tenant

```sql
BEGIN;

UPDATE accounts_demo
SET balance = balance + 10.00
WHERE tenant_id = 1;

SELECT
    tenant_id, matched_rows, changed_rows, total_delta
FROM account_statement_audit_demo
ORDER BY audit_id;

ROLLBACK;
```

From the initial state:

- Account 101: 100 → 110.
- Account 102: 200 → 210.
- Account 103: 80 → 90.
- Row audit records **3 rows**.
- Statement audit records **1 row** for tenant 1: `matched_rows=3`, `changed_rows=3`, `total_delta=30`.

### 10.2. One Command Updating Two Tenants

```sql
BEGIN;

UPDATE accounts_demo
SET balance = balance + 5.00;

SELECT
    tenant_id, matched_rows, changed_rows, total_delta
FROM account_statement_audit_demo
ORDER BY tenant_id;

ROLLBACK;
```

The `UPDATE` has no `WHERE` clause, so on the sample data it updates **all 5 accounts**.

| tenant_id | matched_rows | changed_rows | total_delta |
|---:|---:|---:|---:|
| 1 | 3 | 3 | 15.00 |
| 2 | 2 | 2 | 10.00 |

The row trigger logs **5 rows**. The statement trigger runs **once**, yet `INSERT ... SELECT ... GROUP BY` inserts **2 summary rows**.

**One statement-trigger invocation does not equal one audit row.** It may write 0, 1, or many rows depending on source data and grouping.

### 10.3. An UPDATE Matching Zero Rows

```sql
BEGIN;

UPDATE accounts_demo
SET balance = balance + 10.00
WHERE account_id = 999;

SELECT COUNT(*) AS row_audit_count
FROM account_row_audit_demo;

SELECT COUNT(*) AS statement_audit_count
FROM account_statement_audit_demo;

ROLLBACK;
```

On a clean dataset without leftover audits from other exercises:

- The `UPDATE` affects **0 rows**.
- Zero row triggers are invoked.
- The statement trigger **still fires once**.
- Both `new_rows` and `old_rows` are empty.
- The statement trigger function can log notice `rows in transition table=0`.
- `INSERT ... SELECT ... GROUP BY` inserts no audit rows because no tenant had rows.

Hence, **0 rows in the statement audit table does not prove the statement trigger didn't run**. It ran and simply produced zero groups to insert.

### 10.4. Rows Updated with Unchanged Balances

```sql
BEGIN;

UPDATE accounts_demo
SET balance = balance
WHERE account_id IN (101, 102);

SELECT
    tenant_id, matched_rows, changed_rows, total_delta
FROM account_statement_audit_demo
ORDER BY audit_id;

ROLLBACK;
```

Statement audit result:

| tenant_id | matched_rows | changed_rows | total_delta |
|---:|---:|---:|---:|
| 1 | 2 | 0 | 0.00 |

The row audit **adds no rows**, since `WHEN (OLD.balance IS DISTINCT FROM NEW.balance)` is false. Meanwhile, `BEFORE UPDATE OF balance` can still update `updated_at` on both rows; therefore "balance unchanged" **does not mean no attribute on the row changed**.

## 11. Set-Based Auditing: Writing N Rows with One INSERT ... SELECT

The main example uses a **row trigger** for `account_row_audit_demo` and a **statement trigger** for `account_statement_audit_demo`. However, if the goal is to write **N detailed log rows** using set-based execution, PostgreSQL can use transition tables:

```sql
-- This snippet illustrates the body of an AFTER UPDATE
-- statement-level trigger using OLD TABLE/NEW TABLE.
INSERT INTO account_row_audit_demo (
    account_id, old_balance, new_balance, delta
)
SELECT
    n.account_id,
    o.balance,
    n.balance,
    n.balance - o.balance
FROM new_rows AS n
JOIN old_rows AS o
  ON o.account_id = n.account_id
WHERE n.balance IS DISTINCT FROM o.balance;
```

If a statement updates 10,000 accounts, `INSERT ... SELECT` inserts all corresponding audit rows **in one set-based operation**, instead of N separate `INSERT` statements inside row-trigger invocations.

### 11.1. Do Not Accidentally Enable Two Overlapping Audit Triggers

In our practice setup, `trg_account_row_audit_demo` **already writes per-row audits**. If you attach a statement trigger running the `INSERT ... SELECT` above **onto the same audit table** without disabling or replacing the old trigger, every balance change gets logged **twice**.

The code in Section 11 is an **alternative design option**, not a required next step on top of the main setup.

Switching from row-level auditing to set-based statement auditing requires schema/migration management so only the intended mechanism is active, verifying no duplicate rows are produced by legacy triggers, and testing all supported DML types.

### 11.2. Why Is Set-Based Logic Usually Easier to Aggregate?

SQL provides operators:

```sql
COUNT(*)
SUM(...)
GROUP BY ...
JOIN ...
FILTER (WHERE ...)
```

which are built to manipulate **many rows at once**. For totals, counts, and batch audits, letting the database handle sets is far cleaner than maintaining external accumulator variables across row-trigger invocations.

Still, detailed auditing produces one log row per change, so switching to a statement trigger does not eliminate storage growth.

## 12. Multi-Row INSERT and Multi-Row DELETE

The same principles apply to `INSERT` and `DELETE`, though the available transition relation names differ.

### 12.1. INSERT Has NEW, No Target OLD Row

In row-level `AFTER INSERT`:

- `NEW` is the inserted row.
- There is no corresponding `OLD` row because the row was just created.

In statement-level `AFTER INSERT` with transition tables, PostgreSQL exposes **`NEW TABLE`** containing all newly inserted rows from the statement.

Conceptual example:

```sql
CREATE OR REPLACE FUNCTION log_bulk_insert_demo()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    v_inserted BIGINT;
BEGIN
    SELECT COUNT(*) INTO v_inserted
    FROM inserted_rows;

    RAISE NOTICE 'Rows inserted in statement=%', v_inserted;
    RETURN NULL;
END;
$$;

CREATE TRIGGER trg_bulk_insert_demo
AFTER INSERT ON accounts_demo
REFERENCING NEW TABLE AS inserted_rows
FOR EACH STATEMENT
EXECUTE FUNCTION log_bulk_insert_demo();
```

If you run:

```sql
BEGIN;

INSERT INTO accounts_demo
    (account_id, tenant_id, owner_name, balance)
VALUES
    (301, 3, 'Lan', 40.00),
    (302, 3, 'Minh', 60.00),
    (303, 3, 'Nhi', 80.00);

ROLLBACK;
```

the statement trigger runs **once**, and `inserted_rows` contains **3 rows**. If an insert adds 0 rows, such as `INSERT ... SELECT ... WHERE FALSE`, the statement trigger still runs with an empty transition table.

**Separation:** an INSERT trigger on `accounts_demo` does not fire the UPDATE triggers created earlier just because the table's row count changed; triggers fire by **event type**.

### 12.2. DELETE Has OLD, No Target NEW Row

In row-level `AFTER DELETE`:

- `OLD` is the deleted row.
- There is no `NEW` row for the deleted record.

Statement-level `AFTER DELETE` can reference all deleted rows via `OLD TABLE`:

```sql
CREATE OR REPLACE FUNCTION log_bulk_delete_demo()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    v_deleted BIGINT;
BEGIN
    SELECT COUNT(*) INTO v_deleted
    FROM deleted_rows;

    RAISE NOTICE 'Rows deleted in statement=%', v_deleted;
    RETURN NULL;
END;
$$;

CREATE TRIGGER trg_bulk_delete_demo
AFTER DELETE ON accounts_demo
REFERENCING OLD TABLE AS deleted_rows
FOR EACH STATEMENT
EXECUTE FUNCTION log_bulk_delete_demo();
```

Test on the practice database:

```sql
BEGIN;

DELETE FROM accounts_demo
WHERE tenant_id = 2;

ROLLBACK;
```

On the sample dataset, tenant 2 has accounts 201 and 202, so `deleted_rows` holds **2 rows**. After `ROLLBACK`, both accounts return.

**Never run arbitrary DELETE or TRUNCATE statements on live business tables.** This example is strictly for the self-created `accounts_demo` table in a practice environment.

### 12.3. UPDATE Requires Pairing OLD/NEW by a Stable Key

`UPDATE` provides both sets of row versions. However, to compute **per-row deltas**, joining:

```sql
FROM new_rows AS n
JOIN old_rows AS o
  ON n.account_id = o.account_id
```

is valid only if `account_id` stays unchanged. There is no guarantee that both old and new relations share **identical row ordering** allowing positional "first row to first row" matching.

Specifically, **never assign unreliably ordered `ROW_NUMBER()` values to each set and join by row number**; doing so can pair balances from two different people.

## 13. UPDATE ... FROM and Multiple Source Rows Matching One Target

A classic case where developers confuse **JOIN row count** with **actually updated row count** is PostgreSQL `UPDATE ... FROM`.

Suppose a staging table contains two rows for the same account:

```sql
CREATE TABLE account_adjustment_demo (
    adjustment_id INTEGER PRIMARY KEY,
    account_id INTEGER NOT NULL,
    delta NUMERIC(14, 2) NOT NULL
);

INSERT INTO account_adjustment_demo
    (adjustment_id, account_id, delta)
VALUES
    (1, 101, 10.00),
    (2, 101, 20.00),
    (3, 102, -5.00);
```

If we want account 101 to increase by **a total of 30** and account 102 to decrease by **5**, do not write:

```sql
-- DO NOT use to accumulate all adjustments per account:
UPDATE accounts_demo AS a
SET balance = a.balance + d.delta
FROM account_adjustment_demo AS d
WHERE d.account_id = a.account_id;
```

In PostgreSQL, a single target row can match **multiple source rows**. `UPDATE ... FROM` does not apply all matching adjustments sequentially to the same target row; which source row is used for the update is **non-deterministic** when the join condition is not unique. Never assume account 101 gets +10 and then +20.

### 13.1. Aggregating the Source to One Row per Account

```sql
BEGIN;

WITH summed_adjustments AS (
    SELECT account_id, SUM(delta) AS total_delta
    FROM account_adjustment_demo
    GROUP BY account_id
)
UPDATE accounts_demo AS a
SET balance = a.balance + s.total_delta
FROM summed_adjustments AS s
WHERE a.account_id = s.account_id
RETURNING a.account_id, a.balance;

ROLLBACK;
```

Starting from initial balances:

| account_id | Total adjustment | Balance after |
|---:|---:|---:|
| 101 | +30.00 | 130.00 |
| 102 | -5.00 | 195.00 |

The `UPDATE` actually affects **2 target rows**, not 3 source rows. The row trigger audits **2 rows**; the statement trigger for tenant 1 logs `matched_rows=2`, `changed_rows=2`, `total_delta=25`.

**Takeaway:** verify **source data granularity**, join-key uniqueness, and accumulation semantics **before updating**. A trigger cannot rescue an UPDATE written with flawed join semantics.

### 13.2. One Source Row Does Not Necessarily Equal One Audit Row

If an adjustment is disallowed (e.g., causes a negative balance), the transaction fails. If two staging rows for the same account are pre-aggregated, **one target row** gets updated. If a target row is reassigned the same value, a conditional row audit skips writing even though the statement touched the row.

Therefore distinguish:

- **Staging row count**.
- **JOIN pair count**.
- **Updated target row count**.
- **Actually changed value count**.
- **Created audit row count**.

These five numbers are not always equal.

## 14. Table-Wide Aggregation Inside a Row Trigger: Why It Fails Easily

A tempting mistake is writing a row trigger:

```sql
-- Dangerous pattern, do not implement:
-- AFTER UPDATE FOR EACH ROW:
--   SELECT SUM(balance) FROM accounts_demo;
--   INSERT INTO summary_log(total_balance) VALUES (...);
```

Suppose a statement updates **three accounts**. If the row trigger runs three times and queries the whole table each time:

1. It can insert **three summary rows** when only one post-statement total was desired.
2. Observed results may depend on **timing and DBMS visibility rules**.
3. It repeatedly scans the table, wasting resources.
4. In Oracle, querying the table **currently undergoing modification** inside a row trigger typically hits a **mutating-table** error.
5. An `UPDATE` touching thousands of accounts triggers thousands of unnecessary full aggregations.

### 14.1. Do Not Confuse Final Total Balance with Statement Delta

If you only need the final total:

```sql
SELECT tenant_id, SUM(balance)
FROM accounts_demo
GROUP BY tenant_id;
```

reading directly after the statement within the **same transaction** yields the post-operation state, whereas building a frequently updated summary table requires dedicated **concurrency, transaction, and consistency** design. Never put a table-wide aggregate query inside every row-trigger invocation without evaluating semantics.

### 14.2. Transition Tables Scope Exactly to the Statement Set

When the requirement is "**total change across rows modified by this statement**," `old_rows`/`new_rows` fit directly:

```sql
SELECT
    n.tenant_id,
    SUM(n.balance - o.balance) AS delta_for_statement
FROM new_rows AS n
JOIN old_rows AS o
  ON n.account_id = o.account_id
GROUP BY n.tenant_id;
```

It excludes rows **not touched by the statement**, computing the delta accurately over the affected set.

## 15. Atomicity, Rollback, and an Error in One of Many Rows

A DML statement in a transactional database is **atomic under transaction semantics**: if an unhandled error fails the statement, partial changes must not remain committed.

### 15.1. Example of One Row Violating Non-Negative Balance

From initial data, tenant 1 has balances 100, 200, 80. Run:

```sql
BEGIN;

UPDATE accounts_demo
SET balance = balance - 150.00
WHERE tenant_id = 1;

ROLLBACK;
```

Proposed results would make accounts 101 and 103 negative; the `BEFORE ROW` trigger and `CHECK` constraint block the invalid operation from succeeding. In PostgreSQL, when the UPDATE raises an error, an explicit transaction enters an aborted state requiring **`ROLLBACK`** before issuing normal commands again.

Never interpret this as account 102 still having decreased by 150 just because some row triggers might have fired before encountering the failing row. **A failed statement must be rolled back** per transaction rules; audit rows inserted inside the same transaction are likewise never committed as false successes.

### 15.2. Avoid Out-of-Transaction Logging When Atomic Auditing Is Needed

If a row trigger calls an external service or sends an email as soon as it processes each row, that external action happens **before another row causes the statement to fail**. A database `ROLLBACK` cannot undo a sent email.

For consistent auditing, write to an audit table in **the same transaction** or implement a reliable outbox mechanism; only perform external side effects after commit according to system rules.

### 15.3. Sequences and Side Effects Do Not Necessarily Roll Back

In PostgreSQL, numbers allocated from sequences/identities can leave **gaps** after transaction rollback. Never use contiguous vs. gapped `audit_id` values to measure "how many audit records committed."

To count persisted audits, query the committed rows by key or event; maximum ID does not equal trigger invocation count.

## 16. Trigger Order and Interacting Triggers

A statement can involve multiple trigger stages:

- `BEFORE STATEMENT`.
- `BEFORE ROW`.
- `AFTER ROW`.
- `AFTER STATEMENT`.

In PostgreSQL, stage execution follows defined rules, while **processing order across different rows is not a business contract**. When multiple triggers share the same timing and event on a table, PostgreSQL fires them in **alphabetical order by trigger name** where applicable; never base correctness on an earlier-named trigger mutating data for a later trigger without explicit dependency design.

### 16.1. BEFORE ROW Can Modify NEW

In the `check_account_balance_demo()` example:

```sql
NEW.updated_at := clock_timestamp();
RETURN NEW;
```

This alters the row value **before it is written**. The `NEW TABLE` transition relation of `AFTER UPDATE` reflects the finalized row values produced by triggers, not merely the raw `SET` expressions.

If multiple `BEFORE ROW` triggers modify the same column, verify ordering rules and avoid brittle cross-trigger dependencies.

### 16.2. AFTER ROW Is Not Where You Modify NEW to Update the Table

An `AFTER ROW` trigger uses `NEW` to read post-change values, and returning `RETURN NEW` at that point does not modify the persisted row. To adjust values before storage, use an appropriate `BEFORE ROW` trigger or an explicit `UPDATE` with recursion controls.

### 16.3. Row Triggers Have WHEN; Statement Triggers Filter the Set

PostgreSQL supports `WHEN (OLD.balance IS DISTINCT FROM NEW.balance)` on **row-level UPDATE triggers**. Statement triggers do not have a single row's `OLD`/`NEW` pair for that clause.

To make a statement trigger log only when balances actually changed, filter the transition set:

```sql
WHERE n.balance IS DISTINCT FROM o.balance
```

or use `HAVING`/`FILTER` in aggregations. The trigger **still fires**, while the function chooses to insert nothing when no business change occurred.

## 17. Avoiding Trigger Loops and Overlapping Updates

A trigger can execute additional DML. If that DML touches the **same table and event**, it risks firing repeated chains or recursion.

Dangerous pattern:

```sql
-- Inside an AFTER UPDATE trigger on accounts_demo:
-- UPDATE accounts_demo
-- SET updated_at = clock_timestamp()
-- WHERE account_id = NEW.account_id;
```

The inner `UPDATE` can fire **UPDATE triggers on `accounts_demo`** again, looping or failing if there is no exact stopping condition.

### 17.1. Choose the Right Point to Modify Data

If you only need to set `updated_at`, `BEFORE ROW`:

```sql
NEW.updated_at := clock_timestamp();
RETURN NEW;
```

is far simpler than running an `AFTER UPDATE` that issues another `UPDATE` on the same table.

### 17.2. Write Triggers to Separate Log Tables

The audit triggers in this lesson write to `account_row_audit_demo` and `account_statement_audit_demo`. Neither table has **triggers writing back to `accounts_demo`** in our examples, preventing reverse loops.

In real systems, examine the entire graph:

```text
UPDATE A
  -> trigger A writes B
      -> trigger B updates A
          -> trigger A ...
```

A single trigger may look innocent on its own yet trigger recursion when combined with triggers on another table.

### 17.3. DBMSs Have Different Limits

MySQL restricts triggers from modifying the table currently used by the triggering statement. SQL Server has configuration limits for recursive and nested triggers. Oracle enforces its own rules, including mutating-table restrictions. Never port a recursive pattern from PostgreSQL to another DBMS without verifying engine behavior.

## 18. Concurrent Data Processing and Summary Table Updates

Triggers run inside transaction contexts. When concurrent sessions update different rows or the same row, the DBMS coordinates locks and isolation rules.

### 18.1. Do Not Assume Statement Triggers Snapshot the Whole System

`new_rows` and `old_rows` capture **the rows modified by that specific statement**. They are not a global snapshot of the entire table at a point in time, nor do they include uncommitted changes from other transactions.

Therefore:

```sql
SUM(n.balance - o.balance)
```

over transition tables is **the statement's total delta**, not the system's current total balance.

### 18.2. Updating Rollup Tables Requires Concurrency Design

Suppose an application maintains a per-tenant balance rollup table incremented by statement triggers:

```sql
-- Conceptual pattern, assuming a tenant_rollup table exists.
UPDATE tenant_rollup AS r
SET total_balance = r.total_balance + d.total_delta
FROM (
    SELECT n.tenant_id,
           SUM(n.balance - o.balance) AS total_delta
    FROM new_rows AS n
    JOIN old_rows AS o USING (account_id)
    GROUP BY n.tenant_id
) AS d
WHERE r.tenant_id = d.tenant_id;
```

Using `SET total_balance = total_balance + delta` on the rollup row avoids **reading the sum into a variable and overwriting**. Still, it requires:

- Ensuring the tenant rollup row already exists or using an `INSERT/UPSERT` strategy.
- A unique key on tenant in the rollup table.
- Transactions and deadlock/retry handling under concurrent load.
- Handling account `INSERT` and `DELETE`, not just `UPDATE balance`.
- Handling tenant transfers or account key changes.
- Periodic reconciliation of rollups against source data as needed.

**An UPDATE trigger alone does not keep a rollup accurate if the system also performs INSERTs, DELETEs, or out-of-band imports.**

### 18.3. Avoid Updating Rollups Per Row When You Can Batch

If 10,000 accounts in the same tenant are updated, a row trigger can issue 10,000 `UPDATE tenant_rollup` statements, creating fierce contention on **one rollup row**. A statement trigger using `GROUP BY tenant_id` updates the rollup **once per tenant** in the statement.

That reduces rollup write operations, though it does not eliminate lock waits across concurrent transactions. Under heavy write workloads, benchmark carefully and consider asynchronous/streaming aggregation when consistency requirements allow.

## 19. Triggers and TRUNCATE, MERGE, and Foreign Keys

### 19.1. TRUNCATE Is Not a Multi-Row DELETE

In PostgreSQL, `TRUNCATE` differs from `DELETE`:

```sql
TRUNCATE TABLE accounts_demo;
```

It **does not fire DELETE row triggers per row**, because it does not process rows like `DELETE`. PostgreSQL supports statement-level **`ON TRUNCATE` triggers**, not `FOR EACH ROW` truncate triggers.

Therefore, if an audit table relies solely on `AFTER DELETE FOR EACH ROW`, never assume it captures deleted rows when someone runs `TRUNCATE`.

`TRUNCATE` affects locks and foreign keys and wipes all table data in the execution environment. Never run this illustrative command on real business tables.

### 19.2. MERGE Can Perform Multiple Action Types

`MERGE` can insert, update, or delete within a single statement on supporting DBMSs. Trigger firing when `MERGE` executes multiple actions can be intricate:

- Which INSERT/UPDATE/DELETE triggers fire?
- Do statement-level triggers fire even if a branch affects zero rows?
- Which actions execute first?
- Is action metadata exposed via `OUTPUT`, `RETURNING`, or another mechanism?

Answers depend on **DBMS and version**. Never assume a `MERGE` touching 20 rows invokes one single trigger kind exactly 20 times.

### 19.3. Foreign Key CASCADE Can Create Indirect Changes

Deleting a parent row with `ON DELETE CASCADE` triggers modifications on child tables. Those indirect changes can fire corresponding child triggers per DBMS rules. Hence distinguish:

- Row count of the initial target DML statement.
- Row count modified in child tables.
- Trigger invocation counts per table/event.
- Audit row counts generated.

Never lump all of those counts together as the "UPDATE row count" of the original command.

## 20. SQL Server: inserted and deleted Are Multi-Row Sets

SQL Server T-SQL illustrates the **set-based** trigger model clearly: inside DML triggers, two logical tables **`inserted`** and **`deleted`** hold the post/pre-operation row sets.

### 20.1. Semantics of inserted/deleted

| Event | `inserted` | `deleted` |
|---|---|---|
| `INSERT` | Newly inserted rows | No corresponding old rows |
| `DELETE` | No corresponding new rows | Deleted rows |
| `UPDATE` | Row versions after update | Row versions before update |

In an `UPDATE` affecting 500 rows, **`inserted` and `deleted` contain 500 rows**, not a single scalar value.

**This differs from PostgreSQL row-level `NEW/OLD`.** SQL Server DML triggers run **at statement level**, so you must write **set-based** logic even if a unit test only modifies one row.

### 20.2. SQL Server Example: Auditing with INSERT ... SELECT

Assume equivalent `dbo.accounts_demo` and `dbo.account_row_audit_demo` tables exist in SQL Server:

```sql
CREATE OR ALTER TRIGGER dbo.trg_account_audit_sqlserver
ON dbo.accounts_demo
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    INSERT INTO dbo.account_row_audit_demo (
        account_id, old_balance, new_balance, delta
    )
    SELECT
        i.account_id,
        d.balance,
        i.balance,
        i.balance - d.balance
    FROM inserted AS i
    INNER JOIN deleted AS d
        ON d.account_id = i.account_id
    WHERE i.balance <> d.balance;
END;
```

If accounts 101 and 102 are updated per the transfer-30 example, `INSERT ... SELECT` logs **two audit rows**. For nullable `balance` columns, `<>` misses `NULL` transitions; use null-safe comparisons per your SQL Server version and DBMS rules.

**Assumption:** `account_id` does not change. If the key is updated, joining old and new versions on the changing key drops rows, just as with transition tables.

### 20.3. Classic Bug: SELECTing into a Variable from inserted

Flawed pattern:

```sql
-- DO NOT use if inserted can contain multiple rows:
DECLARE @account_id INT;
SELECT @account_id = account_id
FROM inserted;

-- Process only @account_id ...
```

In SQL Server, `SELECT @variable = column FROM inserted` across multiple rows assigns repeatedly and retains **only one arbitrary last value**. It does not loop over all accounts, and the surviving value's order is not a reliable business rule.

Instead of scalar assignment, use:

```sql
INSERT INTO audit_table (...)
SELECT ...
FROM inserted AS i
JOIN deleted AS d ON ...;
```

or an appropriate `GROUP BY` aggregation.

### 20.4. SQL Server Triggers Can Run on Zero Rows

Never write triggers assuming `inserted` always contains rows. A valid `UPDATE` whose condition matches nothing can still fire the trigger with empty logical tables.

Pattern:

```sql
IF NOT EXISTS (SELECT 1 FROM inserted)
    RETURN;
```

lets you exit early if the trigger has nothing to do. However, with `INSERT ... SELECT FROM inserted` audit logic, an empty source naturally inserts zero rows; an explicit early check is mainly useful before heavier downstream steps.

### 20.5. UPDATE(column) Does Not Prove the Value Changed

SQL Server provides `UPDATE(balance)` and `COLUMNS_UPDATED()` inside triggers to detect columns targeted by DML per engine rules. Yet:

```sql
UPDATE dbo.accounts_demo
SET balance = balance
WHERE account_id = 101;
```

still makes `UPDATE(balance)` evaluate to true, even though `balance` didn't change.

To audit value changes, compare **`inserted` against `deleted`**, not just which column appeared in the statement.

### 20.6. SET NOCOUNT ON Does Not Make a Trigger Single-Row

`SET NOCOUNT ON` suppresses extra row-count messages from DML statements inside the trigger. It does not convert the trigger into a row-level trigger, eliminate the need for set-based handling, or ensure only one row was updated.

SQL Server can also use `OUTPUT inserted.../deleted...` in eligible DML statements, though source-statement `OUTPUT` and trigger audit logic are distinct mechanisms; design result inspection, constraints, and transactions appropriately.

## 21. Oracle: Row Triggers, Statement Triggers, and Compound Triggers

Oracle PL/SQL supports row-level and statement-level triggers. Inside row triggers, use **`:OLD` and `:NEW`**; the colon is part of Oracle's syntax in that context, unlike PostgreSQL's `OLD.balance`/`NEW.balance`.

### 21.1. Oracle Row Triggers and Multiple Rows

Conceptual example:

```sql
CREATE OR REPLACE TRIGGER trg_account_row_oracle
AFTER UPDATE OF balance ON accounts_demo
FOR EACH ROW
BEGIN
    IF :OLD.balance <> :NEW.balance THEN
        INSERT INTO account_row_audit_demo (
            account_id, old_balance, new_balance, delta
        )
        VALUES (
            :NEW.account_id,
            :OLD.balance,
            :NEW.balance,
            :NEW.balance - :OLD.balance
        );
    END IF;
END;
/
```

Assuming an equivalent Oracle schema exists, when rows 101 and 102 change, the row trigger executes **twice**, each with its corresponding `:OLD/:NEW` pair.

### 21.2. Mutating Tables: Do Not Re-Query the Changing Table Inside a Row Trigger

In Oracle, if a row trigger tries to query or modify the table **currently undergoing modification by the source statement** in restricted contexts, it can raise:

```text
ORA-04091: table ... is mutating, trigger/function may not see it
```

Conceptual bug: inside `AFTER UPDATE FOR EACH ROW` on `accounts_demo`, querying all of `accounts_demo` to compute a total after every row edit.

This is a major reason to **collect per-row details** and process them **in an after-statement phase**, or perform set-based calculations outside the trigger, rather than querying intermediate state of a mutating table.

### 21.3. Compound Triggers for Multi-Row Statements

Oracle provides **compound DML triggers**, allowing multiple **timing sections** inside one trigger sharing state **per statement invocation**.

Minimal example counting updated rows and summing delta, then writing once after the statement:

```sql
CREATE OR REPLACE TRIGGER trg_account_compound_oracle
FOR UPDATE OF balance ON accounts_demo
COMPOUND TRIGGER

    g_affected_rows PLS_INTEGER := 0;
    g_total_delta NUMBER := 0;

    AFTER EACH ROW IS
    BEGIN
        g_affected_rows := g_affected_rows + 1;
        g_total_delta := g_total_delta
                         + (:NEW.balance - :OLD.balance);
    END AFTER EACH ROW;

    AFTER STATEMENT IS
    BEGIN
        IF g_affected_rows > 0 THEN
            INSERT INTO account_statement_audit_demo (
                matched_rows, total_delta
            )
            VALUES (g_affected_rows, g_total_delta);
        END IF;
    END AFTER STATEMENT;

END trg_account_compound_oracle;
/
```

This snippet is a **standalone Oracle template**, assuming the Oracle audit table has `matched_rows` and `total_delta` with suitable defaults/values for any other mandatory columns; **do not reuse the Section 3 PostgreSQL table directly** because that table has `tenant_id NOT NULL`. It illustrates accumulating in `AFTER EACH ROW` and writing once in `AFTER STATEMENT`.

With the 30-unit transfer between 101 and 102:

- `g_affected_rows = 2`.
- `g_total_delta = -30 + 30 = 0`.
- `AFTER STATEMENT` inserts one summary row if the example's condition holds.

**Note:** a compound trigger does not automatically handle **grouping by tenant**. If per-tenant totals are needed, use a collection/map structure or appropriate staging, or reorganize the logic; this example only shows a statement-wide total.

### 21.4. Do Not Misuse Global Package Variables

An older workaround stored ID lists in package variables across row-trigger calls. Without carefully managing **lifecycle, resets, errors, concurrency, and re-entrant trigger calls**, accumulated state can leak across executions.

Oracle's compound trigger scopes state to the statement execution cleanly for many cases; even then, handle exceptions and rollbacks per Oracle mechanics.

## 22. MySQL: Row-Level Triggers Only, No Standard FOR EACH STATEMENT

MySQL supports standard **`BEFORE/AFTER INSERT/UPDATE/DELETE FOR EACH ROW`** triggers. It **has no general PostgreSQL-style `FOR EACH STATEMENT` trigger syntax**.

Thus, an `UPDATE` modifying 100 rows executes a row trigger **100 times**; there is no built-in statement-wide `new_rows` transition table to query as in PostgreSQL.

### 22.1. MySQL Row Audit Example

Assuming an equivalent schema in MySQL InnoDB:

```sql
DELIMITER //

CREATE TRIGGER trg_account_audit_mysql
AFTER UPDATE ON accounts_demo
FOR EACH ROW
BEGIN
    IF NOT (OLD.balance <=> NEW.balance) THEN
        INSERT INTO account_row_audit_demo (
            account_id, old_balance, new_balance, delta
        )
        VALUES (
            NEW.account_id,
            OLD.balance,
            NEW.balance,
            NEW.balance - OLD.balance
        );
    END IF;
END//

DELIMITER ;
```

`<=>` is MySQL's **null-safe equality** operator; `NOT (OLD.balance <=> NEW.balance)` is true when two values differ under null-safe semantics.

`DELIMITER` is a MySQL client directive for entering blocks containing semicolons; it is not standard SQL accepted verbatim by every driver.

If two rows are updated, the trigger writes **two audit records**. If a balance is unchanged, the `IF` branch skips logging.

### 22.2. What If You Want One Summary per Batch?

Because MySQL lacks general statement triggers like PostgreSQL, you can design:

1. A **stored procedure** orchestrating the batch and writing the summary after the `UPDATE` within a transaction.
2. A staging table keyed by `batch_id` using `GROUP BY` to compute deltas under control.
3. Aggregation in the application tier or pipeline, with proper transactions and idempotency.
4. Row triggers reserved strictly for mandatory per-row rules.

Do not attempt to write `CREATE TRIGGER ... FOR EACH STATEMENT` by copying PostgreSQL syntax: MySQL will reject it.

### 22.3. Restrictions on Updating the Triggering Table

MySQL restricts triggers and stored functions from **modifying a table already used by the triggering statement**, raising errors like "can't update table ... because it is already used by statement." This reinforces avoiding overlapping updates from row triggers onto the same table.

With InnoDB, trigger operations participate in the source statement's transaction; an error can abort the statement. Never assume identical rollback behavior on non-transactional storage engines.

## 23. SQLite: Per-Row NEW/OLD, No Statement-Level Triggers

SQLite supports `BEFORE`, `AFTER`, and `INSTEAD OF` triggers in appropriate contexts. For table DML, triggers operate **per row** using `NEW` and `OLD`.

### 23.1. SQLite Example

Assuming equivalent SQLite account and audit tables exist:

```sql
CREATE TRIGGER trg_account_audit_sqlite
AFTER UPDATE OF balance ON accounts_demo
FOR EACH ROW
WHEN NEW.balance <> OLD.balance
BEGIN
    INSERT INTO account_row_audit_demo (
        account_id, old_balance, new_balance, delta
    )
    VALUES (
        NEW.account_id,
        OLD.balance,
        NEW.balance,
        NEW.balance - OLD.balance
    );
END;
```

With `balance NOT NULL` in our dataset, `<>` detects numeric changes. For nullable columns, handle `NULL` comparisons explicitly (SQLite supports `IS`/`IS NOT` with suitable semantics).

In SQLite, `FOR EACH ROW` is the row-trigger mechanism; there are no statement-level transition tables as in PostgreSQL.

### 23.2. Why Not Port the PostgreSQL Example Verbatim?

The syntax:

```sql
REFERENCING OLD TABLE AS old_rows
            NEW TABLE AS new_rows
FOR EACH STATEMENT
```

is not valid SQLite syntax. To write one summary per batch in SQLite, usually let the **application/transaction layer** run the aggregation, or design an explicit staging/batch table. Row-level triggers can log details, without a built-in statement callback to aggregate once.

### 23.3. Recursive Triggers and Transactions

SQLite has configuration settings for recursive triggers and specific restrictions when triggers execute further DML. Using triggers to edit other tables or the same table must be verified against version and configuration.

For batch needs, never rely on incidental row-trigger execution order to compute totals; prefer explicit aggregations and transactions.

## 24. Dialect Comparison Table

| Feature | PostgreSQL | SQL Server | Oracle | MySQL | SQLite |
|---|---|---|---|---|---|
| Per-row trigger | `FOR EACH ROW` | Standard DML triggers process sets via `inserted/deleted` | `FOR EACH ROW` | `FOR EACH ROW` | Row-level triggers |
| Per-statement trigger | `FOR EACH STATEMENT` | DML triggers are normally statement-level | Yes | No standard statement trigger type | No equivalent statement trigger type |
| Old/new of one row | `OLD`/`NEW` in row trigger | Join `deleted`/`inserted` sets by key | `:OLD`/`:NEW` in row trigger | `OLD`/`NEW` | `OLD`/`NEW` |
| Entire old/new set | `OLD TABLE`/`NEW TABLE` transition tables for eligible AFTER triggers | Logical tables `deleted`/`inserted` | Compound triggers/collections or other designs | Must organize batch/workflow manually | Must organize batch/workflow manually |
| Zero-row UPDATE | Statement trigger can still run; row trigger does not | Trigger can run with empty sets | Statement section can run; row section has zero rows | Zero row-trigger invocations | Zero row-trigger invocations |
| Aggregating N changes at once | `GROUP BY` over transition tables | `GROUP BY` over `inserted`/`deleted` | Compound trigger or post-statement processing | Procedure/staging/application | Transaction/application/staging |
| Classic trap | Treating `NEW` in statement trigger as one row, joining old/new on wrong key | Assigning `@id` from multi-row `inserted` | Mutating table in row trigger | No statement-level triggers | No transition tables / row-level only |

**This table is a conceptual map**, not a substitute for official documentation of your exact DBMS and version. In particular, `MERGE`, partitioned tables, view triggers, replicas, constraint/deferrable triggers, and DDL operations follow dedicated rules.

## 25. Inspecting Results and Observing Triggers

### 25.1. Reading DML Affected Row Counts

PostgreSQL may return command status:

```text
UPDATE 2
```

for the 30-unit transfer between accounts 101 and 102. This count reflects the rows directly affected by the `UPDATE` statement in command context, **not total trigger invocations** and not rows written across all audit tables.

Inside PL/pgSQL, you can read the row count of the most recent DML via:

```sql
GET DIAGNOSTICS v_affected_rows = ROW_COUNT;
```

used directly within the PL/pgSQL block at the right moment. Never read `ROW_COUNT` after a subsequent `SELECT` and claim it represents the earlier `UPDATE`.

### 25.2. Inspecting the Audit Tables

After a DML statement, verify:

```sql
SELECT
    account_id, old_balance, new_balance, delta
FROM account_row_audit_demo
ORDER BY audit_id;

SELECT
    tenant_id, matched_rows, changed_rows, total_delta
FROM account_statement_audit_demo
ORDER BY audit_id;
```

When verifying a specific command in production, logs should include a **transaction ID, batch ID, request ID, or correlation ID** by design to match exact records from that run. Our sample tables omit those columns, so the examples rely on transaction rollback to keep newly generated audit rows isolated.

### 25.3. Never Use Audit COUNT(*) Alone to Judge Total DML

A trigger may filter out unchanged rows. A statement trigger may collapse 100 rows into **one summary row**. An error may roll back all audits. A trigger might be disabled in a special import path or inapplicable to another event.

Therefore:

- `UPDATE 100` does not necessarily create 100 **statement audit** rows.
- It may create 100 **row audit** rows—or fewer when filtering changes.
- `total_delta = 0` does not mean nothing changed.
- Audit row counts are meaningful only under a **specific audit contract**.

### 25.4. Test Multiple Scenarios, Not Just a Single-Row UPDATE

When building multi-row triggers, test:

| Scenario | What to observe |
|---|---|
| 0 rows | Does the statement trigger run, and does it log? |
| 1 changed row | OLD/NEW and delta |
| N rows in one tenant | Row audit count and total delta |
| N rows across multiple tenants | `GROUP BY` creates the expected groups |
| UPDATE reassigning old value | `matched_rows` differs from `changed_rows` |
| One row violating CHECK | Statement and audits roll back |
| Source JOIN with duplicate keys | Does not double-apply or corrupt updates |
| Mutable key/tenant transfer | Are join and grouping assumptions still valid? |
| Concurrent access | Locks, conflicts, deadlocks, final totals |

These are **illustrative design scenarios** to verify when engineering triggers.

## 26. Performance When a Statement Modifies Many Rows

### 26.1. Row Triggers Can Create an N-Fold Overhead

Suppose:

```sql
UPDATE accounts_demo
SET balance = balance + 1
WHERE tenant_id = 1;
```

updates 50,000 accounts in production. A row trigger executing:

```sql
INSERT INTO audit_table VALUES (...);
```

for every row generates 50,000 trigger invocations and 50,000 insert operations. That may be acceptable for detailed auditing, yet becomes very expensive if the trigger also runs aggregate queries or external calls per row.

### 26.2. Set-Based Statement Triggers Can Reduce Overhead

With transition tables:

```sql
INSERT INTO audit_table (...)
SELECT ...
FROM new_rows AS n
JOIN old_rows AS o ON ...
WHERE ...;
```

the database processes data as sets, reducing repeated function/statement invocation overhead and allowing the optimizer to plan the JOIN/aggregation.

Still, it must **read source rows**, **write audit rows**, **maintain indexes**, and pay transaction logging costs. Never assume statement triggers are universally faster; benchmark on representative volumes.

### 26.3. Proper Indexing on Audit Tables

If audit queries frequently filter by `account_id` or timestamp:

```sql
CREATE INDEX idx_account_row_audit_account_time_demo
ON account_row_audit_demo (account_id, recorded_at DESC);
```

can benefit large audit tables. However, each added index increases maintenance overhead on **audit INSERTs**. Balance query needs against write throughput.

### 26.4. Batched UPDATEs and Multi-Statement Effects

If an application splits a 100,000-row campaign into 100 `UPDATE` statements of ~1,000 rows each, **the statement trigger runs 100 times**, not once for the campaign.

If auditing is defined as "one row per SQL statement," chunking generates more records. If auditing must reflect **one business batch** spanning multiple statements, add a **batch ID** and batch-level aggregation rather than relying solely on statement-trigger firing counts.

### 26.5. Transaction Duration and Locks

A trigger executing heavy queries prolongs the calling transaction, extending lock hold times and deadlock likelihood. Avoid triggers that repeatedly scan large tables or run synchronous work better handled elsewhere.

### 26.6. Audits Are Governed Data

In production systems:

- Store only needed columns; avoid recording sensitive fields without purpose.
- Apply retention, partitioning, and archiving per policy.
- Strictly restrict read and modification privileges on audit tables.
- Record actor/request context reliably.
- Reconcile whenever an import path bypasses triggers or triggers are disabled.

Merely "having a trigger" does not equal a complete, secure audit system.

## 27. Common Errors

### Error 1 — Thinking UPDATE Is One Statement So Triggers See Only One Row

`UPDATE ... WHERE tenant_id = 1` can modify many accounts. Row triggers run per row, and statement triggers operate at statement level; never use a single scalar variable to represent all rows.

### Error 2 — Using NEW.balance Inside a Statement Trigger

In PostgreSQL, `NEW`/`OLD` describe a single row inside a **row trigger**. To access row sets in a statement trigger, use transition tables where supported.

### Error 3 — Assigning SELECT from inserted to One Variable in SQL Server

`SELECT @id = id FROM inserted` across 100 rows retains only one final value; the other 99 rows go unprocessed. Use set-based `INSERT ... SELECT` or aggregation.

### Error 4 — Thinking Statement Triggers Don't Run If Row Triggers Don't

In PostgreSQL, `UPDATE WHERE id=999` fires statement triggers with empty transition tables, even though row triggers run zero times.

### Error 5 — Confusing Matched Rows with Changed Rows

`SET balance=balance` is still an UPDATE; an audit with `WHEN OLD.balance IS DISTINCT FROM NEW.balance` skips unchanged balances. Track the two metrics separately.

### Error 6 — Thinking Zero Total Delta Means Nothing Changed

Transferring -30 from account 101 and +30 to account 102 yields a total delta of 0 despite two critical updates.

### Error 7 — Pairing OLD TABLE and NEW TABLE by Row Order

Row order is not a join key. Join versions on a unique stable key, and handle cases where keys can change.

### Error 8 — Mutating the Primary Key While Still Joining on It

If `account_id` changes, `o.account_id = n.account_id` fails to match. Require key immutability or design explicit mapping.

### Error 9 — Grouping by New Tenant Without Handling Tenant Transfers

`GROUP BY n.tenant_id` attributes deltas to the new tenant; if an account moves tenants, that no longer reflects net old-vs-new tenant balance changes. Handle debits on the old tenant and credits on the new tenant separately.

### Error 10 — Running Table-Wide SUM(balance) Inside Every Row Trigger

A 10,000-row UPDATE scans the table 10,000 times, reads intermediate states, or hits mutating-table errors in Oracle. Use transition tables, statement-level strategies, or proper aggregation.

### Error 11 — Confusing Columns in SET with Actually Changed Values

`UPDATE OF balance` and SQL Server `UPDATE(balance)` do not guarantee `OLD.balance <> NEW.balance`. Compare values explicitly.

### Error 12 — Enabling Two Overlapping Audit Paths Simultaneously

Running both a row trigger and a statement trigger that insert into the same per-row audit table produces **duplicate data**. Choose one detailed audit source or clearly separate destinations.

### Error 13 — Treating AFTER ROW RETURN NULL as Skipping the UPDATE

In PostgreSQL, an AFTER trigger's return value never alters or skips the row. `RETURN NULL` skips rows only in eligible **BEFORE ROW** triggers, not AFTER.

### Error 14 — Trying to Use Transition Tables on BEFORE Triggers

Transition relations in PostgreSQL apply to **supported AFTER triggers**; do not copy `REFERENCING OLD TABLE/NEW TABLE` onto arbitrary trigger types.

### Error 15 — Combining AFTER UPDATE OF balance with Transition Tables

PostgreSQL restricts transition relations on UPDATE triggers that specify an `OF ...` column list. Use `AFTER UPDATE ON ...` and filter changes inside the logic.

### Error 16 — Thinking Statement Triggers Always Write One Summary Row

When grouping by tenant, one statement can insert 0, 1, or many summary rows. Trigger invocation count does not equal logged row count.

### Error 17 — Assuming Prior Rows Committed When a Later Row Fails

In a PostgreSQL transaction, an exception fails the statement and earlier rows in the statement are not committed piecemeal. Never trigger external side effects prior to commit.

### Error 18 — Using UPDATE FROM with Duplicate Join Keys Expecting Cumulative Deltas

A target row matching two adjustment rows does not get updated twice to sum both deltas. Pre-aggregate the source with `GROUP BY account_id`.

### Error 19 — Assuming Row-Trigger Order Follows PRIMARY KEY

Never use triggers to detect "first/last row" by ID when the DBMS makes no ordering guarantee. Use set-based aggregation or explicit orchestration.

### Error 20 — Letting a Trigger Re-UPDATE the Same Table Without a Stop Condition

This can cause recursion or overlapping DML. For timestamps, modify `NEW` in a suitable `BEFORE ROW` trigger.

### Error 21 — Copying SQL Server inserted/deleted to PostgreSQL

`inserted`/`deleted` are SQL Server DML logical tables; PostgreSQL uses row-level `OLD`/`NEW` or transition tables via `REFERENCING`.

### Error 22 — Querying the Mutating Table in an Oracle Row Trigger

This risks `ORA-04091 mutating table`. Use compound triggers or post-statement/set-based designs.

### Error 23 — Writing MySQL FOR EACH STATEMENT

Standard MySQL only supports row-level DML triggers, not PostgreSQL-style statement triggers. Use procedures/staging/application logic for batch summaries.

### Error 24 — Thinking SQLite Has Statement-Wide NEW TABLE/OLD TABLE

SQLite provides per-row `NEW`/`OLD`, without PostgreSQL-style statement-level transition tables.

### Error 25 — Thinking TRUNCATE Fires DELETE Row Triggers

In PostgreSQL, `TRUNCATE` does not invoke DELETE row triggers for each row. Use dedicated truncate-event mechanisms and data governance rules.

### Error 26 — Ignoring FK CASCADE and MERGE Effects

DML can trigger cascading child changes or multiple trigger events depending on DBMS/version. Never infer firing counts solely from the top-level syntax.

### Error 27 — Using Transaction or Sequence IDs as Exact Audit Counts

Identity/sequence IDs can have gaps from rollbacks; multiple audit rows can belong to one statement, and multiple statements to one batch. Use correlation IDs and direct counts.

### Error 28 — Keeping Heavy Triggers on Hot Transactional Paths

Synchronous triggers on DML increase latency, lock waits, and write load. Benchmark large batches and consider set-based logic, outboxes, or async pipelines.

## 28. Practice Exercises with Answers

Exercises use `accounts_demo` and the triggers from Sections 3–8, unless marked "other dialect." **Each exercise is independent**, starting from the initial five-account dataset; wrap DML tests in `BEGIN ... ROLLBACK` so you can reset cleanly. `account_adjustment_demo` is only needed for staging exercises.

### Exercise 1 — Single-Row UPDATE

```sql
BEGIN;

UPDATE accounts_demo
SET balance = balance + 10
WHERE account_id = 101;

ROLLBACK;
```

**Answer:** the row audit trigger writes **1 row** for account 101 with `100 → 110`, delta `+10`. The statement trigger runs **1 time**, logging tenant 1: `matched_rows=1`, `changed_rows=1`, `total_delta=10`.

### Exercise 2 — Two-Row Balance Transfer UPDATE

```sql
BEGIN;

UPDATE accounts_demo
SET balance = CASE account_id
    WHEN 101 THEN balance - 30
    WHEN 102 THEN balance + 30
END
WHERE account_id IN (101, 102);

ROLLBACK;
```

**Answer:** account 101: 100→70; account 102: 200→230. **2 row audits**, **1 statement audit** for tenant 1; `matched_rows=2`, `changed_rows=2`, `total_delta=0`.

### Exercise 3 — Three-Row UPDATE

```sql
BEGIN;

UPDATE accounts_demo
SET balance = balance + 10
WHERE tenant_id = 1;

ROLLBACK;
```

**Answer:** rows 101, 102, 103 change balance; tenant 1's statement audit logs **3 matched, 3 changed, delta +30**.

### Exercise 4 — Updating All Five Rows

```sql
BEGIN;

UPDATE accounts_demo
SET balance = balance + 5;

ROLLBACK;
```

**Answer:** the statement trigger runs **1 time**, yet `GROUP BY tenant_id` writes **2 summary rows**: tenant 1 with `3/3/+15`; tenant 2 with `2/2/+10`. The row audit logs **5 rows**.

### Exercise 5 — Non-Matching WHERE

```sql
BEGIN;

UPDATE accounts_demo
SET balance = balance + 1
WHERE account_id = 999;

ROLLBACK;
```

**Answer:** row trigger **0 times**; statement trigger **still runs once** with empty transition tables. The statement audit table has no groups to insert, so no rows are added.

### Exercise 6 — Unchanged-Value UPDATE

```sql
BEGIN;

UPDATE accounts_demo
SET balance = balance
WHERE account_id IN (101, 102);

ROLLBACK;
```

**Answer:** `matched_rows=2`, `changed_rows=0`, `total_delta=0`; row audit adds no rows because `WHEN` checks balance changes. The BEFORE trigger can still update `updated_at`.

### Exercise 7 — Distinguishing OLD/NEW

During the row-trigger call for account 101 on `100 → 70`, what are `OLD.balance` and `NEW.balance`?

**Answer:** `OLD.balance=100`, `NEW.balance=70`. This invocation holds only **one row pair**, not account 102's balance.

### Exercise 8 — OLD TABLE/NEW TABLE

After updating rows 101 and 102, how many rows do `old_rows` and `new_rows` contain in the statement trigger?

**Answer:** each relation holds **2 rows** corresponding to the two updated accounts; joining on immutable `account_id` forms two old/new pairs.

### Exercise 9 — Computing Total Delta

Compute `SUM(n.balance - o.balance)` after transferring 30 between two accounts.

**Answer:** `-30 + 30 = 0`. This does not mean zero rows matched or no data changed.

### Exercise 10 — COUNT(*) vs. COUNT(FILTER)

Suppose an UPDATE touches three rows, where only two change balance and the third executes `SET balance=balance`. What are `matched_rows` and `changed_rows`?

**Answer:** `matched_rows=3`, `changed_rows=2`. Rows processed by the statement differ from rows whose business value changed.

### Exercise 11 — Why Is a Stable Key Required?

In transition tables, why is joining:

```sql
ON n.account_id = o.account_id
```

valid only when `account_id` is not updated?

**Answer:** if the ID key changes, old and new versions have different IDs and the JOIN fails to pair a row with itself. Key immutability or a stable mapping is required.

### Exercise 12 — Tenant Transfer

An UPDATE changes `tenant_id` from 1 to 2 without changing balance. Does grouping by `n.tenant_id` with balance delta reflect balance movement across tenants?

**Answer:** **no**. It only groups by the new tenant and computes `new.balance-old.balance=0`, missing the inter-tenant balance transfer. You must separately account for reducing the old tenant and increasing the new tenant.

### Exercise 13 — Auditing via One INSERT ... SELECT

Write the body of a statement trigger using transition tables:

```sql
INSERT INTO account_row_audit_demo (
    account_id, old_balance, new_balance, delta
)
SELECT
    n.account_id,
    o.balance,
    n.balance,
    n.balance - o.balance
FROM new_rows AS n
JOIN old_rows AS o USING (account_id)
WHERE n.balance IS DISTINCT FROM o.balance;
```

**Answer:** on updating 101/102 this inserts **2 audit rows**. This is an **alternative** to the existing row audit trigger; do not enable both simultaneously or audits will duplicate.

### Exercise 14 — What Does UPDATE OF balance Mean?

Can `SET balance = balance` fire an `AFTER UPDATE OF balance` row trigger?

**Answer:** **yes**, because the column is listed in `SET`. However, `WHEN (OLD.balance IS DISTINCT FROM NEW.balance)` is false, so the row audit function is skipped for unchanged balances.

### Exercise 15 — RETURN NULL Differs Between BEFORE and AFTER

Compare `RETURN NULL` in PostgreSQL `BEFORE UPDATE FOR EACH ROW` vs. `AFTER UPDATE FOR EACH ROW`.

**Answer:** in BEFORE ROW, `RETURN NULL` **skips the operation for that row**. In AFTER ROW, the return value is ignored for modifying/skipping updates; it does not undo the update.

### Exercise 16 — Row Going Negative

What happens with `UPDATE accounts_demo SET balance=balance-150 WHERE tenant_id=1` on the initial data?

**Answer:** rows propose negative balances, causing the guard trigger/constraint to raise an error; the command does not partially commit. An explicit PostgreSQL transaction requires rollback after the error.

### Exercise 17 — Why Not SUM the Whole Table in Every Row Trigger?

A 100,000-row UPDATE has a row trigger calling `SELECT SUM(balance)` per row. Name two problems.

**Answer:** repeating **100,000 full aggregations** wastes I/O and CPU, and intermediate mid-statement states may not match final totals. In Oracle, it also triggers mutating-table errors. Use post-statement/set-based processing instead.

### Exercise 18 — UPDATE FROM with Duplicate Staging Keys

Staging has `(101,+10)`, `(101,+20)`, `(102,-5)`. To apply total adjustments, how should you normalize?

**Answer:**

```sql
WITH summed AS (
    SELECT account_id, SUM(delta) AS total_delta
    FROM account_adjustment_demo
    GROUP BY account_id
)
UPDATE accounts_demo AS a
SET balance = a.balance + s.total_delta
FROM summed AS s
WHERE a.account_id = s.account_id;
```

Result on initial data: account 101 = **130**, account 102 = **195**, statement total delta for tenant 1 = **+25**.

### Exercise 19 — Does SQL Server inserted Have One Row?

A SQL Server trigger runs:

```sql
DECLARE @id INT;
SELECT @id = account_id FROM inserted;
```

during a 200-row UPDATE. Did it process all 200 rows?

**Answer:** **no**. One scalar variable holds only a single final value; treat `inserted` as a **set** via `JOIN`, `INSERT ... SELECT`, or `GROUP BY`.

### Exercise 20 — SQL Server Value-Change Detection

Why is `UPDATE(balance)` insufficient to tell whether balance actually changed?

**Answer:** the column can appear in `SET` while keeping its old value. Compare `inserted.balance` with `deleted.balance` by key, handling `NULL`s if nullable.

### Exercise 21 — Oracle Compound Trigger

In Oracle, you want to sum deltas across all rows and log one row when the statement finishes. Which sections of a compound trigger do you use?

**Answer:** `AFTER EACH ROW` accumulates `:NEW.balance - :OLD.balance` and row counts in statement-scoped state; `AFTER STATEMENT` inserts the combined result once.

### Exercise 22 — Oracle ORA-04091

Why can an Oracle row trigger fail when querying the whole table currently being updated?

**Answer:** that is a **mutating-table** condition, because the table is mid-change and row triggers are restricted from reading it in that context. Use a compound trigger or appropriate post-statement logic.

### Exercise 23 — MySQL Statement Triggers

Can you write in MySQL:

```sql
CREATE TRIGGER ...
AFTER UPDATE ON accounts_demo
FOR EACH STATEMENT ...
```

following PostgreSQL's model?

**Answer:** **no**. Standard MySQL only supports row-level DML triggers. To summarize a batch, use procedures, staging tables, transactions, or application logic.

### Exercise 24 — SQLite Triggers and NEW/OLD

In SQLite, what do `NEW.balance` and `OLD.balance` represent?

**Answer:** the new/old versions of **the single row currently being processed by the trigger**, not a multi-row relation like PostgreSQL's `new_rows`.

### Exercise 25 — Three-Row INSERT

`INSERT INTO accounts_demo VALUES ...` inserts three accounts (301/302/303) in **one statement**. How many times does `AFTER INSERT REFERENCING NEW TABLE AS inserted_rows` run, and how many rows does it contain?

**Answer:** once, with **3 rows** in the transition table; row-level INSERT triggers (if any) run per row per DBMS mechanics.

### Exercise 26 — Deleting Tenant 2

`DELETE FROM accounts_demo WHERE tenant_id=2` on initial data: how many rows does `OLD TABLE` of the DELETE statement contain?

**Answer:** **2 rows** (201 and 202). There is no `NEW TABLE` for the deleted rows.

### Exercise 27 — TRUNCATE and DELETE Triggers

Can you rely on `AFTER DELETE FOR EACH ROW` to audit every row when running `TRUNCATE TABLE accounts_demo` in PostgreSQL?

**Answer:** **no**. `TRUNCATE` has separate trigger semantics and does not invoke row-level DELETE triggers per record.

### Exercise 28 — Splitting a Batch into 100 Statements

A cleanup job splits 100,000 rows into 100 UPDATE statements. How many times does a `FOR EACH STATEMENT` trigger run?

**Answer:** typically **100 times** for the 100 executed statements, not once for the business batch. If one summary per batch is desired, use a `batch_id` and a dedicated aggregation process.

### Exercise 29 — Audit Counts vs. Operation Counts

One statement updates 5 accounts: 3 change balance and 2 do not; the 5 accounts span two tenants. Under our lesson's model, how many distinct metrics exist?

**Answer:** the statement affects **5 rows**; row audit logs **3 rows**; statement trigger runs **1 time**; statement audit writes **up to 2 rows per participating tenant** (2 if both tenants had updated rows); total delta depends on values and can be 0. Never conflate these numbers.

### Exercise 30 — Choosing Trigger Granularity

Match each requirement with an appropriate design:

1. Validate `NEW.balance >= 0` before writing each row.
2. Write one audit record per row whose balance changed.
3. Compute total delta per tenant across an entire UPDATE statement.
4. On SQL Server, audit 1,000 updated rows.
5. On MySQL, compute a summary for an entire batch.

**Answer:**

1. `BEFORE EACH ROW` or a constraint.
2. `AFTER EACH ROW` with `WHEN`, or a set-based statement trigger + transition table in PostgreSQL.
3. `AFTER EACH STATEMENT` using PostgreSQL `OLD TABLE/NEW TABLE`.
4. Use `INSERT ... SELECT FROM inserted JOIN deleted`, never a scalar variable.
5. Stored procedure/staging/transaction or application handling, as MySQL has no equivalent general statement trigger.

## 29. Quick Reference Table

| Question | Accurate understanding |
|---|---|
| How many rows can one `UPDATE` touch? | 0, 1, or many rows; determined by `WHERE` and data |
| How many times does a row-level trigger run? | Once per matching row meeting event/condition |
| How many times does a statement-level trigger run? | Usually once per statement/event, even for 0 rows in supporting DBMSs |
| Where are PostgreSQL `OLD`/`NEW` used? | Single-row values inside row-level triggers |
| Where does PostgreSQL expose the full changed set? | `REFERENCING OLD TABLE/NEW TABLE` in eligible AFTER triggers |
| What is in a transition table on a 0-row UPDATE? | Empty; the statement trigger can still run |
| Is `UPDATE SET balance=balance` a business change? | Balance is unchanged, though it is still an UPDATE statement |
| How to count rows whose balance actually changed? | `IS DISTINCT FROM` or DBMS-equivalent null-safe comparison |
| Does total delta = 0 mean no updates happened? | No; increases and decreases can cancel out |
| How to pair old and new rows? | A unique stable key; never pair by row order |
| How to audit N rows? | N row-trigger runs or a statement trigger with `INSERT ... SELECT` |
| How to write per-tenant totals? | `JOIN` old/new, `GROUP BY tenant_id`, `COUNT`/`SUM` |
| Does `AFTER ROW RETURN NULL` skip the update? | No; return value isn't used like `BEFORE ROW` |
| What happens if one row errors? | Per transaction semantics, statement fails/rolls back; never partially commit |
| What does SQL Server use? | Set-based `inserted`/`deleted` tables |
| How does Oracle differ? | `:OLD/:NEW` per row, compound triggers, and mutating tables |
| Does MySQL have `FOR EACH STATEMENT`? | Not in standard trigger syntax |
| Does SQLite have statement transition tables? | No; triggers are row-level |
| Does `TRUNCATE` fire `DELETE ROW` triggers? | No in PostgreSQL |
| Do triggers alone guarantee complete auditing? | No; account for all write paths, cascades, MERGE, permissions, and transactions |

## Conclusion

A single DML statement can modify **a large number of rows**, so triggers must be written at the **right granularity for the operation**:

- **Row-level triggers** handle one `OLD`/`NEW` pair per invocation. They suit per-row checks and logging, though an UPDATE touching N rows invokes the logic N times.
- **Statement-level triggers** execute once per statement. In PostgreSQL, transition tables expose **the entire old/new row sets** for processing via `JOIN`, `GROUP BY`, `INSERT ... SELECT`, `COUNT`, and `SUM`.
- **Zero updated rows** does not necessarily mean a statement trigger didn't run. **Updated rows with unchanged values** also differs from "no UPDATE occurred."
- **Pair by a stable key** when computing deltas. Never assume old and new sets share identical row order, and do not overlook key or tenant changes.
- **One trigger invocation does not equal one audit row**: a statement trigger can write multiple grouped rows, while a row trigger can skip unchanged rows.
- **Semantics differ by dialect**: SQL Server processes `inserted`/`deleted` sets; Oracle offers row/statement/compound triggers with mutating-table constraints; MySQL and SQLite lack PostgreSQL-style general statement triggers.
- **Correctness also depends on transactions, concurrency, constraints, DML kinds, and side effects**. A trigger that works for a 1-row UPDATE may fail on a 10,000-row UPDATE or when `MERGE`/cascades trigger additional operations.

The core principle is to **design triggers to be correct across the full row set of a statement first, and only then tune performance and implementation details**. Once you understand the distinction between **row-level** and **statement-level**, you can build SQL audits, validations, and aggregations without dropping rows, duplicating results, or relying on unguaranteed execution ordering.
