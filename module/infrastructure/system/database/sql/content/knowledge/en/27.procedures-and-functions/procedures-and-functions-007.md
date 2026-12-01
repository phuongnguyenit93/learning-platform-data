# Exception Handling and Raising Meaningful Errors

In **SQL databases**, stored procedures and functions do not merely read and write data: they enforce business rules, verify consistency, and coordinate multiple statements. When an abnormal condition occurs—an invalid transfer amount, a nonexistent account, a duplicate key, a foreign-key violation, or a deadlock—the author must decide whether to **raise an error**, **handle the error**, or **translate the error into a controlled business outcome**.

A solid procedure is not simply one that “never errors”. It must:

- **Protect correctness:** never persist partial state when a mandatory step fails.
- **Return meaningful signals:** allow callers to distinguish bad input, business-rule violations, concurrency conflicts, and system failures.
- **Avoid hiding root causes:** unexpected errors must be propagated or logged in the proper place.
- **Avoid leaking sensitive information:** error messages sent to clients must not expose passwords, internal queries, emails, or unnecessary personal data.
- **Define clear transaction behavior:** make explicit what rolls back, what stays committed, and who decides retries or commits.

This lesson belongs to the **Procedures and Functions** chapter. The primary examples use **PostgreSQL PL/pgSQL**, followed by comparisons with **MySQL/MariaDB, SQL Server, Oracle, and SQLite**. Examples can be run in a test database, though error-handling syntax **is not directly portable across DBMSs**.

## 1. SQL Errors vs. “Zero Rows Returned”

Distinguish the following scenarios:

| Scenario | Typically Appropriate Representation | Meaning |
|---|---|---|
| Querying an order and finding no matching row | Return an empty set or `NULL` per contract | May be a normal outcome |
| User submits a negative amount | Input validation error | Operation is disallowed |
| Transfer exceeds available balance | Business error with a dedicated code | Caller can adjust the request |
| Inserting an already-used `request_key` | Unique constraint error | May be a duplicate request or idempotency issue |
| Transaction hits a deadlock | Concurrency error; eligible for controlled retry | Typically not bad input data |
| Database connection lost | Infrastructure error | Outcome of the transaction may be unknown |

Example:

```sql
SELECT *
FROM orders
WHERE order_id = 999999;
```

If no matching order exists, a plain `SELECT` returns **0 rows** rather than throwing an exception. In a business function whose contract is “update exactly one existing order”, however, not finding the order can be an error worth stating explicitly.

**Do not use exceptions for every ordinary control-flow branch.** When “not found” is an expected outcome, returning `NULL`, a status code, or zero rows is often clearer and cheaper. When “not found” violates the operation's contract, raising a meaningful error is the right choice.

## 2. Raising Errors and Catching Errors Are Different Operations

**Raising an error (`raise`/`throw`/`signal`)** actively signals that the operation cannot fulfill its contract.

**Catching an error (`catch`/`handle`)** intercepts an exception when it occurs to decide whether to:

1. Recover a valid partial state if permitted by the DBMS.
2. Translate a technical error into a stable business error.
3. Add diagnostic context.
4. Perform safe cleanup and **rethrow the error**.
5. In genuinely expected cases, convert the condition into a valid result.

Mental model:

```text
Caller invokes procedure/function
               |
               v
        Validate inputs
          /          \
       Valid        Invalid
         |             |
         v             v
   Execute DML    RAISE error
         |
      /     \
  Success   DB / business error
     |               |
     v               v
Return result   Exception handler?
                    /       \
                  Yes        No
                  |           |
           Handle narrowly    v
           or rethrow     Propagate to caller
                  |
            Return result
            or rethrow
```

An exception handler **does not make an error “vanish” for free**: if it catches an error and continues, the caller might assume the operation succeeded. Always make explicit whether catching an error changes the business outcome.

## 3. Components of a Useful Error

A well-designed error can carry multiple fields:

| Component | Role | Example |
|---|---|---|
| **Error code** | Enables stable programmatic classification | `23505`, `22023`, `P3403` |
| **Message** | Explains to human readers what happened | “Insufficient balance for transfer” |
| **Detail** | Adds safe public context | “Requested amount exceeds available balance” |
| **Hint** | Suggests corrective action | “Choose a smaller amount or top up balance” |
| **Technical context** | Routine name / SQL location where error arose | Function name, line number, constraint |
| **Severity** | Whether error aborts or only warns | `EXCEPTION`, `WARNING`, `NOTICE` |

**Machines should inspect stable codes, not parse message strings.** Wording and language can change; applications should branch on SQLSTATE or documented business error codes.

Good message example:

```text
Code: P3403
Message: Insufficient balance to complete transfer
Hint: Check your balance and try a smaller amount
```

Message you should NOT send to clients:

```text
Account 101 balance=875.00, owner email=..., internal SQL=...
```

When sensitive data is involved, client-facing messages should carry **less detail** than internal audit or monitoring logs.

## 4. SQLSTATE: Important Error Code Groups

Many DBMSs and drivers support standard SQL state codes or similar codes. An SQLSTATE code typically has **5 characters**; the first two characters denote the **class**.

| Code / Class | Typical Meaning | Usual Action |
|---|---|---|
| `22xxx` | Data / value exception | Fix input or handle invalid data |
| `22012` | Division by zero | Validate denominator |
| `22023` | Invalid parameter value (PostgreSQL: `invalid_parameter_value`) | Fix parameter |
| `23xxx` | Integrity constraint violation | Check NOT NULL, UNIQUE, FK, CHECK |
| `23502` | `not_null_violation` in PostgreSQL | Supply required value |
| `23503` | `foreign_key_violation` in PostgreSQL | Fix reference |
| `23505` | `unique_violation` in PostgreSQL | Handle duplicate record |
| `23514` | `check_violation` in PostgreSQL | Fix data to satisfy CHECK |
| `40xxx` | Transaction rollback error | Consider transaction retry |
| `40001` | `serialization_failure` (common) | Controlled full-transaction retry |
| `40P01` | `deadlock_detected` in PostgreSQL | Full-transaction retry when safe |
| `42xxx` | Syntax / privilege / object definition error depending on DBMS | Fix SQL, schema, or privileges |
| `P0001` | Default PL/pgSQL `raise_exception` when RAISE EXCEPTION omits SQLSTATE | Replace with a specific code if needed |
| `45000` | Generic SQLSTATE for user-raised errors in MySQL/MariaDB | Further differentiate business codes at app tier |

This table uses several **PostgreSQL-specific codes** for hands-on work. Never assume every vendor emits the exact same code for every condition. SQL Server also uses its own **error numbers**, while Oracle primarily uses **ORA-nnnnn** and Oracle error codes.

### Custom Codes

In PL/pgSQL, you can pick 5-character uppercase/digit SQLSTATE codes, for example:

- `P3401`: account not found.
- `P3402`: account inactive.
- `P3403`: insufficient balance.
- `P3404`: transfer rejected by another business rule.

These codes are **conventions specific to this exercise**, not universal standards across systems. Avoid codes ending in `000`, because broad class-level codes are poor targets for specific handlers.

## 5. PostgreSQL: Basic RAISE EXCEPTION

Inside a **PL/pgSQL function, procedure, or DO block**, basic syntax is:

```sql
DO $$
DECLARE
    v_amount NUMERIC := -10;
BEGIN
    IF v_amount <= 0 THEN
        RAISE EXCEPTION 'Amount must be greater than 0, got %', v_amount;
    END IF;
END;
$$;
```

When executed, PL/pgSQL raises an exception; if uncaught by an appropriate handler, the statement fails.

`%` placeholders in the `RAISE` format string are substituted with the subsequent arguments; to output a literal percent sign, use `%%` per format syntax rules.

### RAISE with Error Code, Detail, and Hint

```sql
DO $$
DECLARE
    v_amount NUMERIC := -10;
BEGIN
    IF v_amount <= 0 THEN
        RAISE EXCEPTION USING
            ERRCODE = '22023',
            MESSAGE = 'Transfer amount must be positive',
            DETAIL = format('Invalid input value: %s', v_amount),
            HINT = 'Enter an amount greater than 0.';
    END IF;
END;
$$;
```

`USING` lets you specify fields such as `MESSAGE`, `DETAIL`, `HINT`, and `ERRCODE`. Never place personal data, connection strings, or secrets in `DETAIL` if it could reach untrusted clients or logs.

You can also write:

```sql
RAISE EXCEPTION 'Invalid amount: %', v_amount
    USING ERRCODE = '22023';
```

Both raise errors, though the `USING` form scales cleanly when providing explicit codes, hints, and structured messages.

## 6. PostgreSQL: Different RAISE Levels

`RAISE` can emit messages **without failing the operation** by choosing a level other than `EXCEPTION`.

```sql
DO $$
BEGIN
    RAISE DEBUG 'Debug message';
    RAISE LOG 'Log message';
    RAISE INFO 'Informational message';
    RAISE NOTICE 'Record updated';
    RAISE WARNING 'Configuration will be deprecated soon';
    -- RAISE EXCEPTION 'Error forcing operation to abort';
END;
$$;
```

| Level | General Effect |
|---|---|
| `DEBUG` | Diagnostic trace; visibility depends on configuration |
| `LOG` | Sent to the server log per PostgreSQL settings |
| `INFO` | Informational message; does not abort |
| `NOTICE` | Notice commonly shown when running scripts |
| `WARNING` | Warning of a noteworthy condition without aborting |
| `EXCEPTION` | Raises an error; aborts operation if uncaught |

Whether a client sees each level depends on settings such as `client_min_messages`, `log_min_messages`, and environment configuration.

**Never use `NOTICE` or `WARNING` instead of an exception when a mandatory business rule is violated.** Merely printing a notice and still committing tricks callers into thinking the operation succeeded.

## 7. Setting Up the PostgreSQL Practice Dataset

The examples below use a dedicated schema prefixed `sql341`. Run them only on a **learning database** where you have privileges to create schemas, functions, and tables. The dataset models a simplified balance transfer, not a real banking system: real financial transactions require ledgering, currency controls, idempotency, authorization, and strict auditing.

### 7.1. Create Schema and Tables

```sql
CREATE SCHEMA sql341;

CREATE TABLE sql341.accounts (
    account_id INTEGER PRIMARY KEY,
    label TEXT NOT NULL,
    balance NUMERIC(14,2) NOT NULL
        CHECK (balance >= 0),
    active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE sql341.transfers (
    transfer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_key TEXT NOT NULL UNIQUE,
    from_account INTEGER NOT NULL
        REFERENCES sql341.accounts(account_id),
    to_account INTEGER NOT NULL
        REFERENCES sql341.accounts(account_id),
    amount NUMERIC(14,2) NOT NULL
        CHECK (amount > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (from_account <> to_account)
);
```

Constraints are the **database's last line of defense**:

- `PRIMARY KEY` prevents duplicate account/transfer IDs.
- `UNIQUE(request_key)` prevents inserting the same request key twice.
- `FOREIGN KEY` prevents referencing nonexistent accounts.
- `CHECK(balance >= 0)` and `CHECK(amount > 0)` enforce numeric domains.

Validation inside the function yields friendly errors **before** hitting constraints; constraints still protect the data against any write path that bypasses the function.

### 7.2. Insert Initial Data

```sql
INSERT INTO sql341.accounts (account_id, label, balance, active)
VALUES
    (101, 'Source wallet',       1000.00, TRUE),
    (102, 'Destination wallet',   200.00, TRUE),
    (103, 'Locked wallet',         50.00, FALSE);
```

Verify:

```sql
SELECT account_id, label, balance, active
FROM sql341.accounts
ORDER BY account_id;
```

The starting table has two active accounts and one inactive account—enough to test both valid transfers and business errors.

## 8. Writing a Transfer Function with Meaningful Errors

This lab uses function `transfer_funds`, accepting:

- `p_request_key`: caller-supplied request key to detect duplicate requests.
- `p_from_account`: source account.
- `p_to_account`: destination account.
- `p_amount`: transfer amount.

Output: `transfer_id` upon completion. If it cannot complete, the function **raises an error**, never returning `NULL` as if the transfer succeeded.

### 8.1. PL/pgSQL Function

```sql
CREATE OR REPLACE FUNCTION sql341.transfer_funds(
    p_request_key TEXT,
    p_from_account INTEGER,
    p_to_account INTEGER,
    p_amount NUMERIC
)
RETURNS BIGINT
LANGUAGE plpgsql
AS $func$
DECLARE
    v_source_balance NUMERIC(14,2);
    v_source_active BOOLEAN;
    v_target_active BOOLEAN;
    v_transfer_id BIGINT;
BEGIN
    -- 1. Validate parameters before touching data.
    IF p_request_key IS NULL OR btrim(p_request_key) = '' THEN
        RAISE EXCEPTION USING
            ERRCODE = '22023',
            MESSAGE = 'request_key cannot be blank',
            HINT = 'Supply a meaningful request key.';
    END IF;

    IF p_from_account IS NULL
       OR p_to_account IS NULL
       OR p_from_account = p_to_account THEN
        RAISE EXCEPTION USING
            ERRCODE = '22023',
            MESSAGE = 'Source and destination accounts must be valid and distinct';
    END IF;

    IF p_amount IS NULL
       OR p_amount <= 0
       OR p_amount <> round(p_amount, 2) THEN
        RAISE EXCEPTION USING
            ERRCODE = '22023',
            MESSAGE = 'Amount must be positive with at most 2 decimal places',
            HINT = 'Use a positive amount such as 125.00.';
    END IF;

    -- 2. Lock both accounts in ID order to reduce deadlock risk.
    PERFORM 1
    FROM sql341.accounts
    WHERE account_id IN (p_from_account, p_to_account)
    ORDER BY account_id
    FOR UPDATE;

    -- 3. Check source account.
    SELECT balance, active
    INTO v_source_balance, v_source_active
    FROM sql341.accounts
    WHERE account_id = p_from_account;

    IF NOT FOUND THEN
        RAISE EXCEPTION SQLSTATE 'P3401'
            USING MESSAGE = 'Source account not found';
    END IF;

    -- 4. Check destination account.
    SELECT active
    INTO v_target_active
    FROM sql341.accounts
    WHERE account_id = p_to_account;

    IF NOT FOUND THEN
        RAISE EXCEPTION SQLSTATE 'P3401'
            USING MESSAGE = 'Destination account not found';
    END IF;

    IF NOT v_source_active OR NOT v_target_active THEN
        RAISE EXCEPTION SQLSTATE 'P3402'
            USING MESSAGE = 'One of the two accounts is inactive';
    END IF;

    IF v_source_balance < p_amount THEN
        RAISE EXCEPTION SQLSTATE 'P3403'
            USING
                MESSAGE = 'Insufficient balance to transfer',
                HINT = 'Reduce the amount or add funds.';
    END IF;

    -- 5. Record request. UNIQUE(request_key) prevents duplicates.
    INSERT INTO sql341.transfers
        (request_key, from_account, to_account, amount)
    VALUES
        (p_request_key, p_from_account, p_to_account, p_amount)
    RETURNING transfer_id INTO v_transfer_id;

    -- 6. Update both accounts inside the calling statement.
    UPDATE sql341.accounts
    SET balance = balance - p_amount
    WHERE account_id = p_from_account;

    UPDATE sql341.accounts
    SET balance = balance + p_amount
    WHERE account_id = p_to_account;

    RETURN v_transfer_id;
END;
$func$;
```

### 8.2. Why Does Step Order Matter?

The function validates **parameters** first, then locks rows and validates **account state**, and only then performs INSERT/UPDATE.

Benefits:

- Invalid inputs receive specific validation messages immediately.
- Checking balance after locking accounts prevents two sessions from spending the same stale balance.
- Locking accounts in `account_id` order reduces deadlock risk when concurrent sessions transfer in opposite directions.
- Table constraints still guard the data if another write path bypasses the function.
- When an unhandled error occurs inside the statement calling the function, partial changes from that statement are not committed halfway.

This pattern illustrates single-currency, two-decimal logic. Production systems additionally require authorization, limits, fraud controls, request identity verification, immutable ledgers, and outcome reconciliation after connection drops.

## 9. Running Success and Failure Cases

### 9.1. Successful Transfer

```sql
SELECT sql341.transfer_funds(
    'request-001', 101, 102, 125.00
) AS new_transfer_id;
```

Inspect:

```sql
SELECT account_id, balance
FROM sql341.accounts
ORDER BY account_id;

SELECT
    transfer_id, request_key, from_account, to_account, amount
FROM sql341.transfers
ORDER BY transfer_id;
```

After this transfer:

| account_id | balance |
| ---: | ---: |
| 101 | 875.00 |
| 102 | 325.00 |
| 103 | 50.00 |

There is one transfer record `request-001` for 125.00.

### 9.2. Invalid Amount

```sql
-- Expected ERROR, SQLSTATE 22023:
SELECT sql341.transfer_funds(
    'request-invalid', 101, 102, -50.00
);
```

The function raises an error during parameter validation. No transfer row or balance change is persisted.

### 9.3. Insufficient Balance

```sql
-- Expected ERROR, SQLSTATE P3403:
SELECT sql341.transfer_funds(
    'request-too-large', 101, 102, 100000.00
);
```

The error states the **business rule** rather than a generic “something went wrong”. If uncaught, the statement fails.

### 9.4. Account Missing or Inactive

```sql
-- Expected ERROR, SQLSTATE P3401:
SELECT sql341.transfer_funds(
    'request-no-account', 101, 999, 10.00
);

-- Expected ERROR, SQLSTATE P3402:
SELECT sql341.transfer_funds(
    'request-inactive', 101, 103, 10.00
);
```

**Run each error-triggering call as a separate test.** If you are inside an explicit PostgreSQL transaction opened with `BEGIN`, an uncaught error puts the transaction into an aborted state where subsequent statements fail with “current transaction is aborted” until you `ROLLBACK` or restore a savepoint.

### 9.5. Duplicate Request Key

```sql
-- request-001 already exists after the successful transfer:
SELECT sql341.transfer_funds(
    'request-001', 101, 102, 125.00
);
```

In this lab design, the duplicate-key error comes from `UNIQUE(request_key)`, typically SQLSTATE `23505` in PostgreSQL. Because the statement fails, it **does not execute a second transfer**.

**Distinguishing duplicate rejection from full idempotency:** a fully idempotent API also verifies that the repeated `request_key` carries the same payload, looks up/returns the prior outcome, and resolves ambiguous timeouts. This lab uses a unique constraint purely to block duplicates, **not yet to replay the previous result**.

## 10. Never “Catch All Errors and Return 0” in a Transfer Function

An anti-pattern:

```sql
-- DO NOT use this pattern for critical transactions.
CREATE OR REPLACE FUNCTION sql341.bad_transfer_example()
RETURNS INTEGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Transfer failed';

EXCEPTION WHEN OTHERS THEN
    RETURN 0;
END;
$$;
```

Callers see `0` returned and have no idea:

- Was anything updated?
- Does `0` mean “no data”, “failure”, or “ID 0”?
- Was the error insufficient funds, an infrastructure failure, or a programming bug?
- Is it safe to retry?

Catching everything merely to suppress exceptions **hides root causes**, causing silent corruption or false success reports.

If an API contract explicitly specifies “return a result object instead of throwing”, define explicit result fields, error codes, atomicity, and caller obligations. For unexpected errors, propagate exceptions so monitoring and transaction handlers catch them.

## 11. PL/pgSQL: EXCEPTION WHEN Syntax

PL/pgSQL lets you catch exceptions at the end of **a block**:

```sql
DO $$
BEGIN
    BEGIN
        RAISE EXCEPTION USING
            ERRCODE = '22023',
            MESSAGE = 'Invalid input';

    EXCEPTION
        WHEN invalid_parameter_value THEN
            RAISE NOTICE 'Caught invalid parameter error';
    END;

    RAISE NOTICE 'Outer block continues';
END;
$$;
```

Parts:

- `BEGIN ... END`: PL/pgSQL block that can contain statements.
- `EXCEPTION WHEN condition THEN ...`: handler placed at the **bottom of the block**.
- `invalid_parameter_value`: condition name for SQLSTATE `22023` in PostgreSQL.
- `RAISE NOTICE`: emits a notice without rethrowing.
- The outer block resumes after the inner block handles the error.

You can match by SQLSTATE code:

```sql
EXCEPTION
    WHEN SQLSTATE 'P3403' THEN
        RAISE NOTICE 'Detected insufficient balance error';
```

Or multiple conditions:

```sql
EXCEPTION
    WHEN unique_violation OR foreign_key_violation THEN
        RAISE NOTICE 'Data integrity violation';
```

**Do not lump unrelated errors into one handler with a single generic meaning.** `unique_violation` and `foreign_key_violation` usually require different remedies.

## 12. Catching and Rethrowing: Bare RAISE

Inside a PL/pgSQL handler, write:

```sql
RAISE;
```

to **rethrow the currently active exception** with its original error code and context intact.

Example:

```sql
DO $$
BEGIN
    BEGIN
        PERFORM sql341.transfer_funds(
            'request-should-fail', 101, 102, 999999.00
        );

    EXCEPTION
        WHEN SQLSTATE 'P3403' THEN
            RAISE NOTICE 'Insufficient balance; cannot proceed with transfer';
            RAISE;
    END;
END;
$$;
```

`RAISE;` is **not a generic message**: it forwards the original error to the caller, so the final outcome remains `ERROR` with SQLSTATE `P3403`.

This pattern is useful when you want to:

- Emit non-sensitive metrics or traces.
- Trigger external cleanup if appropriate.
- Let the caller roll back the transaction.
- Preserve the exact error signal for the application layer.

**Never replace `RAISE;` with `RAISE EXCEPTION 'some generic error'` when you need to preserve the original code.** Raising a new exception strips the original SQLSTATE, constraint metadata, and accurate retry classification.

## 13. GET STACKED DIAGNOSTICS: Inspecting Details of a Caught Error

In PostgreSQL, inside an `EXCEPTION` handler, `GET STACKED DIAGNOSTICS` reads metadata about **the exception currently being handled**.

```sql
DO $$
DECLARE
    v_state TEXT;
    v_message TEXT;
    v_detail TEXT;
    v_hint TEXT;
    v_context TEXT;
BEGIN
    BEGIN
        PERFORM sql341.transfer_funds(
            'diag-fail', 101, 102, 999999.00
        );

    EXCEPTION WHEN OTHERS THEN
        GET STACKED DIAGNOSTICS
            v_state   = RETURNED_SQLSTATE,
            v_message = MESSAGE_TEXT,
            v_detail  = PG_EXCEPTION_DETAIL,
            v_hint    = PG_EXCEPTION_HINT,
            v_context = PG_EXCEPTION_CONTEXT;

        RAISE NOTICE 'SQLSTATE: %, message: %',
            v_state, v_message;
        RAISE NOTICE 'hint: %', v_hint;
        -- In production, restrict where technical context is stored or shown.
    END;
END;
$$;
```

Common fields:

| PL/pgSQL Field | Purpose |
|---|---|
| `RETURNED_SQLSTATE` | Exception SQLSTATE code |
| `MESSAGE_TEXT` | Primary error message |
| `PG_EXCEPTION_DETAIL` | Additional detail if present |
| `PG_EXCEPTION_HINT` | Additional hint if present |
| `PG_EXCEPTION_CONTEXT` | Call stack / location context |
| `CONSTRAINT_NAME` | Related constraint name if applicable |
| `TABLE_NAME` / `SCHEMA_NAME` | Related object if supplied |
| `COLUMN_NAME` | Related column if supplied |

Fields may be empty depending on the error type. Do not assume every exception populates table, constraint, and column names.

### SQLSTATE and SQLERRM Shorthands

Inside an `EXCEPTION` handler, PostgreSQL also provides special variables:

```sql
EXCEPTION WHEN OTHERS THEN
    RAISE NOTICE 'Error %, %', SQLSTATE, SQLERRM;
```

`SQLSTATE` and `SQLERRM` are convenient for simple cases; `GET STACKED DIAGNOSTICS` is better when you need structured diagnostic fields.

**Never use `WHEN OTHERS` as a default error-swallowing policy.** In PostgreSQL, `OTHERS` does not catch special conditions like `QUERY_CANCELED` or `ASSERT_FAILURE` per PL/pgSQL rules; more importantly, a broad handler hides unexpected programming bugs.

## 14. What Rolls Back When Catching an Exception in PL/pgSQL?

A critical detail: **a PL/pgSQL block with an `EXCEPTION` section uses an internal subtransaction**. When an error occurs inside that block and is caught by a handler:

- **Data modifications** performed inside the failing block are rolled back to the state before that block began.
- Statements following the handler can continue inside the outer transaction.
- **PL/pgSQL variables** are not automatically reverted like table data; variable values reflect assignments executed prior to the error.
- Changes made outside the failing block remain intact as long as the outer transaction stays valid.

Standalone example:

```sql
DO $$
DECLARE
    v_before NUMERIC(14,2);
    v_after NUMERIC(14,2);
BEGIN
    SELECT balance INTO v_before
    FROM sql341.accounts
    WHERE account_id = 101;

    BEGIN
        UPDATE sql341.accounts
        SET balance = balance - 20
        WHERE account_id = 101;

        RAISE EXCEPTION SQLSTATE 'P3404'
            USING MESSAGE = 'Intentionally testing inner block rollback';

    EXCEPTION WHEN SQLSTATE 'P3404' THEN
        RAISE NOTICE 'Error in inner block handled';
    END;

    SELECT balance INTO v_after
    FROM sql341.accounts
    WHERE account_id = 101;

    RAISE NOTICE 'Before: %, after: %', v_before, v_after;
END;
$$;
```

Expect `v_after = v_before` because the `UPDATE` inside the inner block rolled back when the exception fired. The outer block still completes.

### Distinguishing Three Rollback Scopes

| Scenario | Typical Scope |
|---|---|
| Uncaught SQL error inside a PostgreSQL statement | Statement fails; inside an explicit transaction, the transaction enters an aborted state until rolled back |
| Error caught by a PL/pgSQL `EXCEPTION` block | Persistent changes in the failing block roll back like a subtransaction; outer block can continue |
| Caller executes `ROLLBACK` on the whole transaction | All uncommitted changes across the entire transaction are undone |

Therefore, claiming “catching an exception rolls back everything done earlier” is **too broad**. Always track block and transaction boundaries.

## 15. Do Not Arbitrarily Call COMMIT/ROLLBACK Inside Functions

In PostgreSQL, a function invoked via `SELECT my_function(...)` **cannot arbitrarily `COMMIT` or `ROLLBACK` the caller's transaction**.

Certain **procedures** invoked with `CALL` and `DO` blocks in qualifying contexts can execute transaction control with strict restrictions—for instance, transaction control inside an `EXCEPTION` block is restricted because an active subtransaction exists.

For `sql341.transfer_funds`, the clean design is:

- The function **performs only the transfer logic**, without self-committing.
- The caller decides whether to run it in its own transaction or an existing transaction.
- Only when the function succeeds and the transaction commits do changes become durable.
- If the function raises an error and the caller rolls back, nothing is persisted.

Client SQL example:

```sql
BEGIN;

SELECT sql341.transfer_funds(
    'request-002', 101, 102, 15.00
);

-- Other SQL steps in the same transaction if genuinely required.

COMMIT;
```

If an error occurs between `BEGIN` and `COMMIT`, the client must handle the aborted transaction state—normally issuing `ROLLBACK`—rather than attempting to commit anyway.

## 16. Savepoints: SQL Transaction-Level Error Recovery

Besides PL/pgSQL `EXCEPTION`, callers can use `SAVEPOINT` to create recovery points inside a transaction.

```sql
BEGIN;

SAVEPOINT before_optional_step;

-- Example statement that may fail:
-- SELECT sql341.transfer_funds(
--     'request-optional', 101, 102, 999999.00
-- );

-- If the step above fails:
-- ROLLBACK TO SAVEPOINT before_optional_step;

-- Once done with the savepoint:
-- RELEASE SAVEPOINT before_optional_step;

COMMIT;
```

This is a **structural template**, not a continuous runnable script, because taking the rollback branch depends on runtime failure. In practice, the driver or application code catches the error, rolls back to the savepoint or aborts the whole transaction, and decides how to proceed.

Never use savepoints to “ignore” a mandatory failure in a financial operation. If the transfer is the primary task, an insufficient-balance failure must fail **the entire request**, not commit half a workflow without an explicit business decision.

## 17. SELECT INTO and Zero-Row Cases

In PL/pgSQL:

```sql
SELECT balance
INTO v_source_balance
FROM sql341.accounts
WHERE account_id = p_from_account;
```

If no row matches, the target variable receives `NULL` and `FOUND` becomes `FALSE` without raising an automatic exception.

That is why `transfer_funds` checks:

```sql
IF NOT FOUND THEN
    RAISE EXCEPTION SQLSTATE 'P3401'
        USING MESSAGE = 'Source account not found';
END IF;
```

### SELECT INTO STRICT

When the contract requires **exactly one row**, use:

```sql
SELECT balance
INTO STRICT v_source_balance
FROM sql341.accounts
WHERE account_id = p_from_account;
```

In PL/pgSQL:

- Zero rows: raises `NO_DATA_FOUND` (PL/pgSQL condition).
- More than one row: raises `TOO_MANY_ROWS`.
- Exactly one row: assigns the variable.

Note that `SELECT INTO` inside **PL/pgSQL** assigns values to variables, unlike top-level SQL `SELECT INTO new_table`. Because the table has a primary key on account ID, multiple rows cannot occur when filtering by PK on an intact schema.

### Catching Missing Data Explicitly

```sql
BEGIN
    SELECT balance
    INTO STRICT v_source_balance
    FROM sql341.accounts
    WHERE account_id = p_from_account;

EXCEPTION WHEN NO_DATA_FOUND THEN
    RAISE EXCEPTION SQLSTATE 'P3401'
        USING MESSAGE = 'Source account does not exist';
END;
```

This snippet is meant to sit inside a function where variables are declared. It translates the technical “no rows” condition into a clear business error.

**Do not confuse `NO_DATA_FOUND` in `INTO STRICT` with regular `SELECT` queries returning 0 rows:** a plain `SELECT` returning an empty set does not raise an exception.

## 18. Checking FOUND and Affected Row Counts

After DML statements in PL/pgSQL, verify whether the operation affected any rows.

Example:

```sql
UPDATE sql341.accounts
SET active = FALSE
WHERE account_id = 999;

IF NOT FOUND THEN
    RAISE EXCEPTION SQLSTATE 'P3401'
        USING MESSAGE = 'Account to lock was not found';
END IF;
```

`FOUND` is a PL/pgSQL state variable updated by statements such as `SELECT INTO`, `PERFORM`, `INSERT`, `UPDATE`, and `DELETE`. Subsequent statements overwrite it, so check it **immediately after the target statement**.

When you need the exact row count:

```sql
GET DIAGNOSTICS v_row_count = ROW_COUNT;
```

`ROW_COUNT` is the number of rows processed by the most recent SQL statement per PL/pgSQL rules, not a cumulative “total rows in the transaction”.

For an “update must touch exactly one record” contract, check `v_row_count = 1`. Even so, design primary key and unique constraints properly rather than relying solely on post-UPDATE checks.

## 19. Constraints Are a Reliable Source of Integrity Errors

Database constraints protect data even when application code or routines omit checks:

```sql
-- Test on the practice table; expected CHECK error:
INSERT INTO sql341.accounts (account_id, label, balance)
VALUES (201, 'Negative balance', -1.00);
```

PostgreSQL raises `23514` (`check_violation`).

```sql
-- Expected PRIMARY KEY/UNIQUE error:
INSERT INTO sql341.accounts (account_id, label, balance)
VALUES (101, 'Duplicate ID', 10.00);
```

PostgreSQL raises `23505`.

### Why Not Just SELECT to Check Before INSERT?

Pattern:

```sql
-- Race-prone if used as a uniqueness guarantee.
IF NOT EXISTS (
    SELECT 1
    FROM sql341.transfers
    WHERE request_key = p_request_key
) THEN
    INSERT INTO sql341.transfers (...);
END IF;
```

Two concurrent transactions can both observe “key not present yet” before either inserts. A **`UNIQUE` constraint** is the mandatory duplicate guard.

You may pre-check for friendly early errors in normal cases, yet you **must still handle `unique_violation` on insert** because the race condition remains.

Similarly, an “available balance sufficient” check must pair with row locking or conditional `UPDATE`s under concurrency; never read a balance once and apply an unguarded update afterward.

## 20. Catching Constraint Errors Narrowly

Suppose an insert into `transfers` hits `unique_violation`. Writing:

```sql
EXCEPTION WHEN unique_violation THEN
    RAISE EXCEPTION SQLSTATE 'P3404'
        USING MESSAGE = 'request_key has already been used';
```

is valid **only if you are certain which unique constraint failed**. Yet the same block might insert into multiple tables or hit a different unique constraint. Turning every `23505` into “duplicate request_key” misattributes the cause.

In PostgreSQL, inspect the **constraint name**:

```sql
-- Snippet inside an EXCEPTION handler:
DECLARE
    v_constraint TEXT;
BEGIN
    -- An INSERT that might raise unique_violation.
    NULL;

EXCEPTION WHEN unique_violation THEN
    GET STACKED DIAGNOSTICS
        v_constraint = CONSTRAINT_NAME;

    IF v_constraint = 'transfers_request_key_key' THEN
        RAISE EXCEPTION SQLSTATE 'P3404'
            USING MESSAGE = 'request_key has already been used';
    ELSE
        RAISE;  -- Preserve original error if it was a different constraint.
    END IF;
END;
```

This is an **illustrative block skeleton**, not a full function; `transfers_request_key_key` is the typical default name generated for the lab table's UNIQUE constraint when left unnamed. In production, **name constraints explicitly** and verify names against migrations.

Mapping every `23505` to the same message hides unrelated data bugs and constraint failures.

## 21. Do Not Log Errors in the Same Transaction and Assume the Log Survives

Suppose:

```sql
EXCEPTION WHEN OTHERS THEN
    INSERT INTO sql341.error_log (...);
    RAISE;
```

If the handler inserts a log row inside the same transaction and then `RAISE;` causes the caller to roll back the transaction, **that log row also rolls back**. That is transactional atomicity working as designed, not a logger bug.

Distinguish:

- **In-transaction DB logging:** useful when logs should commit alongside valid work, but will not survive a full transaction rollback.
- **Application / monitoring logging:** records failures after the database returns an exception.
- **Server logs:** PostgreSQL logs errors per server settings; still manage sensitive fields and retention.
- **Business auditing:** requires explicit durability and consistency design, not just inserting into a log table before rethrowing.

Do not “fix” this by abusing autonomous transactions or out-of-band side effects without carefully designing consistency and access privileges. Often **the caller is the best place to record failed attempts**.

## 22. When Should You Handle an Error and Continue?

Some errors are genuinely recoverable locally.

For example, when importing a batch of records with the requirement to **skip invalid records** while processing valid ones, a per-record block can catch expected validation errors and record the failure instead of aborting the whole batch.

Conceptual pattern:

```sql
DO $$
DECLARE
    v_input INTEGER;
BEGIN
    FOREACH v_input IN ARRAY ARRAY[1, -2, 3]
    LOOP
        BEGIN
            IF v_input <= 0 THEN
                RAISE EXCEPTION SQLSTATE '22023'
                    USING MESSAGE = 'Input value must be positive';
            END IF;

            RAISE NOTICE 'Processed successfully: %', v_input;

        EXCEPTION WHEN invalid_parameter_value THEN
            RAISE NOTICE 'Skipped invalid value: %', v_input;
        END;
    END LOOP;
END;
$$;
```

This recovery flow is **explicitly part of the import contract**.

However:

- If the import requires **all-or-nothing**, do not continue after an error.
- If the failure is a connection loss, disk-full error, or critical constraint violation, never classify it as a “skipped invalid record”.
- Every `EXCEPTION` block incurs subtransaction overhead; do not use exceptions as ordinary loop control flow when a simple `IF` check works.

## 23. Raising Business Errors vs. Returning Status Codes

Two common API styles exist:

**A. Errors via exceptions**

```sql
SELECT sql341.transfer_funds('request-003', 101, 102, 10.00);
```

Success returns `transfer_id`; failure raises an exception with a specific code. This fits when the operation **must not commit** on failure.

**B. Expected failures via structured results**

Another function might return:

| success | error_code | message | transfer_id |
| --- | --- | --- | --- |
| true | `NULL` | `NULL` | 123 |
| false | `INSUFFICIENT_FUNDS` | Insufficient balance | `NULL` |

Style B fits workflows evaluating expected validation outcomes without aborting the surrounding transaction. Still, ensure:

- Failures leave no unwanted DML modifications behind.
- Every success/failure branch is clearly defined.
- Callers **must check `success`** rather than ignoring it.
- Unexpected infrastructure errors still propagate properly.
- Business codes are stable and independent of message text.

**Neither style is universally superior.** What matters is consistency across routines, callers, and transaction boundaries.

## 24. Retrying on Deadlock or Serialization Failure

Some errors do not come from bad user input. Under concurrent workloads, a DBMS may abort a transaction to protect consistency.

PostgreSQL has two key codes:

- `40001`: `serialization_failure`.
- `40P01`: `deadlock_detected`.

When encountering these, the caller can **retry the entire transaction** after rolling back—never blindly retry just **a single isolated UPDATE** when the transaction spans multiple dependent steps.

Mental model:

```text
Start transaction
      |
      v
Read data -> validate -> write data -> commit
      |
      +-- 40001 / 40P01 --> ROLLBACK
                              |
                              v
                        short random wait
                              |
                              v
                      retry ENTIRE transaction
                        (with max attempts)
```

Safe retry rules:

1. **Retry only explicitly retryable error classes**—never retry `22023` or `P3403` endlessly.
2. **Roll back** the failed transaction before retrying.
3. Enforce a **maximum attempt cap**, backoff, and jitter to avoid thundering herds.
4. Ensure **idempotency** when callers might not know whether a timed-out commit succeeded.
5. Never repeat **external side effects** (emails, payment gateways, webhooks) without deduplication.
6. Emit retry/failure metrics so real contention becomes visible.

In PostgreSQL, retrying at the **application layer** is usually much cleaner than building a retry loop inside a function, because a function does not own the caller's transaction.

## 25. MySQL/MariaDB: SIGNAL, HANDLER, and RESIGNAL

MySQL/MariaDB uses different syntax from PL/pgSQL.

### 25.1. SIGNAL SQLSTATE

Inside a stored procedure:

```sql
-- MySQL/MariaDB; example run in a client supporting DELIMITER.
DELIMITER //

CREATE PROCEDURE validate_transfer_amount(
    IN p_amount DECIMAL(14,2)
)
BEGIN
    IF p_amount IS NULL OR p_amount <= 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Amount must be positive';
    END IF;
END//

DELIMITER ;
```

`SIGNAL SQLSTATE '45000'` is the standard way to raise user-defined exceptions in MySQL/MariaDB. You can attach `MYSQL_ERRNO` and additional diagnostic items when needed and supported.

`DELIMITER` is a command in **many MySQL clients**, not standard server SQL. When running via drivers or migration tools, how a procedure block is submitted depends on the tool.

### 25.2. Handlers

MySQL/MariaDB supports `DECLARE ... HANDLER`:

```sql
DELIMITER //

CREATE PROCEDURE example_handler()
BEGIN
    DECLARE v_duplicate BOOLEAN DEFAULT FALSE;

    DECLARE CONTINUE HANDLER FOR 1062
        SET v_duplicate = TRUE;

    -- An INSERT that might trigger a duplicate-key error goes here.
    -- After the CONTINUE handler, code can check v_duplicate.

    IF v_duplicate THEN
        SELECT 'duplicate detected' AS outcome;
    END IF;
END//

DELIMITER ;
```

Here vendor code `1062` represents MySQL's duplicate-key error. This is a **structural template**, not a complete data-modifying procedure.

Main handler types:

- `CONTINUE`: handles the condition and continues execution per MySQL rules.
- `EXIT`: exits the block where the handler is declared after handling.
- `UNDO` appears in reference syntax but is not practically supported in the way learners might expect; do not design around it.

**Never attach a `CONTINUE` handler to all `SQLEXCEPTION`s** merely to keep running: after a write failure, assumptions made by subsequent steps may no longer hold.

### 25.3. RESIGNAL

Inside a handler, `RESIGNAL` rethrows the active condition outward and can optionally alter diagnostic fields:

```sql
DELIMITER //

CREATE PROCEDURE example_resignal(
    IN p_amount DECIMAL(14,2)
)
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        -- Perform appropriate cleanup/diagnostics if needed.
        RESIGNAL;
    END;

    IF p_amount IS NULL OR p_amount <= 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Amount must be positive';
    END IF;
END//

DELIMITER ;
```

If the procedure opens its own transaction, the handler needs an explicit `ROLLBACK` policy before `RESIGNAL`; do not assume catching an error automatically rolls back **the entire** transaction across every engine and configuration.

## 26. SQL Server: TRY...CATCH and THROW

In T-SQL, error handling typically uses `BEGIN TRY ... END TRY` and `BEGIN CATCH ... END CATCH`.

```sql
-- SQL Server; illustrative procedure snippet.
CREATE OR ALTER PROCEDURE dbo.validate_transfer_amount
    @amount DECIMAL(14,2)
AS
BEGIN
    SET NOCOUNT ON;

    BEGIN TRY
        IF @amount IS NULL OR @amount <= 0
        BEGIN
            THROW 51001, 'Amount must be positive', 1;
        END;
    END TRY
    BEGIN CATCH
        -- Can read ERROR_NUMBER(), ERROR_MESSAGE(), etc.
        THROW;
    END CATCH;
END;
```

- `THROW 51001, '...', 1` raises a user-defined error; in SQL Server, user error numbers in this form must be **50000 or greater**.
- `THROW;` inside `CATCH` rethrows the current error.
- `ERROR_NUMBER()`, `ERROR_MESSAGE()`, `ERROR_LINE()`, `ERROR_PROCEDURE()`, `ERROR_SEVERITY()`, and `ERROR_STATE()` expose diagnostics inside `CATCH`.

### Transactions and XACT_STATE

When a procedure owns its own transaction, a common pattern is:

```sql
CREATE OR ALTER PROCEDURE dbo.example_transaction
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    BEGIN TRY
        BEGIN TRANSACTION;

        -- Execute related DML steps.
        -- On error, jumps to CATCH.

        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        IF XACT_STATE() <> 0
            ROLLBACK TRANSACTION;

        THROW;
    END CATCH;
END;
```

`XACT_STATE()` reports whether the current transaction is committable, uncommittable, or absent; when the procedure **owns the transaction**, rolling back inside `CATCH` is standard practice.

**Important:** When a procedure is called **inside an application-owned transaction**, do not blindly copy `BEGIN/COMMIT/ROLLBACK` without designing transaction ownership and savepoints. `ROLLBACK` can abort the entire outer transaction.

SQL Server also has `RAISERROR` in legacy code; for new code, `THROW` is generally preferred where appropriate. `RAISERROR` and `THROW` differ in how they interact with `SET XACT_ABORT` and error parameters.

## 27. Oracle PL/SQL: EXCEPTION, RAISE, and RAISE_APPLICATION_ERROR

Oracle PL/SQL uses:

```sql
CREATE OR REPLACE PROCEDURE validate_transfer_amount(
    p_amount IN NUMBER
)
AS
BEGIN
    IF p_amount IS NULL OR p_amount <= 0 THEN
        RAISE_APPLICATION_ERROR(
            -20001,
            'Amount must be positive'
        );
    END IF;

EXCEPTION
    WHEN OTHERS THEN
        -- When there is no real recovery strategy:
        RAISE;
END;
/
```

In Oracle:

- `RAISE_APPLICATION_ERROR` uses application error codes in the range **-20000 to -20999**.
- `RAISE;` inside an exception handler rethrows the active exception.
- `SQLCODE` and `SQLERRM` retrieve the error code and message inside an exception handler.
- `WHEN OTHERS` catches errors not handled by a more specific handler; never swallow errors by default.

Some built-in named exceptions:

```sql
EXCEPTION
    WHEN NO_DATA_FOUND THEN
        RAISE_APPLICATION_ERROR(
            -20002,
            'Required account was not found'
        );
    WHEN DUP_VAL_ON_INDEX THEN
        RAISE_APPLICATION_ERROR(
            -20003,
            'Duplicate request'
        );
    WHEN OTHERS THEN
        RAISE;
```

This is an **illustrative handler snippet**; map `DUP_VAL_ON_INDEX` to “duplicate request” only when you have verified which constraint/statement failed.

Oracle supports a third parameter on `RAISE_APPLICATION_ERROR` controlling whether the error stack is preserved; align this with your messaging contract, data security, and rollback policy. Never assume every `WHEN OTHERS` should issue `COMMIT` or `ROLLBACK`; the caller may own the transaction.

The trailing `/` is an execution directive in certain Oracle clients, not part of the PL/SQL procedure body.

## 28. SQLite: No Server-Style Stored Procedures

SQLite does not provide stored procedures/functions in SQL the way PostgreSQL PL/pgSQL, SQL Server T-SQL, and Oracle PL/SQL do. However, SQLite supports constraints and raising errors inside **triggers** via the `RAISE(...)` function.

```sql
-- SQLite:
CREATE TABLE transfers (
    transfer_id INTEGER PRIMARY KEY,
    amount NUMERIC
);

CREATE TRIGGER trg_transfer_positive
BEFORE INSERT ON transfers
WHEN NEW.amount IS NULL OR NEW.amount <= 0
BEGIN
    SELECT RAISE(ABORT, 'Amount must be positive');
END;
```

When an invalid amount is inserted, the trigger raises an error. SQLite provides `RAISE(ROLLBACK, ...)`, `RAISE(ABORT, ...)`, `RAISE(FAIL, ...)`, and `RAISE(IGNORE)` with distinct semantics for undoing changes and transactions.

Do not assume SQLite lets you call `RAISE(...)` in arbitrary `SELECT` queries or provides `EXCEPTION WHEN` blocks like PL/pgSQL. In SQLite applications, business rules are commonly enforced at the **application layer** combined with constraints and triggers.

## 29. Quick DBMS Comparison

| DBMS | Raising Intentional Errors | Catching / Handling | Rethrowing | Notes |
|---|---|---|---|---|
| PostgreSQL | `RAISE EXCEPTION` in PL/pgSQL | `EXCEPTION WHEN ...` | `RAISE;` | SQLSTATE, subtransaction per EXCEPTION block |
| MySQL/MariaDB | `SIGNAL SQLSTATE` | `DECLARE ... HANDLER` | `RESIGNAL` | `CONTINUE`/`EXIT`, diagnostics area, transaction depends on engine |
| SQL Server | `THROW number, message, state` | `TRY...CATCH` | `THROW;` | `XACT_STATE()`, `XACT_ABORT`, error numbers |
| Oracle | `RAISE` / `RAISE_APPLICATION_ERROR` | `EXCEPTION WHEN ...` | `RAISE;` | App codes `-20000..-20999`, `SQLCODE` |
| SQLite | Constraints; `RAISE(...)` in triggers | Handled in application / SQLite API | Application-managed | No built-in PL/pgSQL-style SQL stored procedures |

**Never mix syntax across engines.** For instance, `SIGNAL SQLSTATE` is not PL/pgSQL syntax, and `THROW 51001...` is SQL Server syntax.

## 30. How Java/JDBC Receives SQL Errors

In Java, SQL errors are represented by `SQLException` or its subclasses. Key accessors:

- `getSQLState()`: SQLSTATE string if provided by the driver.
- `getErrorCode()`: vendor/driver-specific error code.
- `getMessage()`: descriptive message, which may vary and include technical details.
- `getCause()` / `getNextException()`: chained exception context.

Illustrative example:

```java
try {
    // Call routine / run statement with PreparedStatement.
} catch (SQLException e) {
    String sqlState = e.getSQLState();

    if ("22023".equals(sqlState)) {
        // Invalid input value.
        // Return validation error per API contract.
    } else if ("P3403".equals(sqlState)) {
        // Business rule: insufficient balance.
    } else if ("23505".equals(sqlState)) {
        // UNIQUE violation; check constraint/context.
    } else if ("40001".equals(sqlState)
            || "40P01".equals(sqlState)) {
        // Eligible to retry the ENTIRE transaction if safe.
    } else {
        // Never swallow unexpected errors.
        throw e;
    }
}
```

This is a **routing skeleton**, not complete production code: it omits connections, transactions, rollbacks, retry counts, and HTTP/API mapping. When supporting multiple DBMSs, build vendor-specific error adapters rather than assuming every driver returns PostgreSQL's exact SQLSTATE codes.

### Never Classify by Message String

Avoid:

```java
if (e.getMessage().contains("duplicate")) {
    // ...
}
```

Because:

- Messages can be localized or change across versions.
- Many different constraints mention “duplicate”.
- Error text can contain sensitive data.
- Substring matching is brittle compared to error codes.

Prefer **SQLSTATE + vendor code/constraint name when needed + operation context**.

## 31. SQL Errors and HTTP/API Status Codes

A service can translate database errors into API responses. Illustrative **reference** design (not a rigid mapping table):

| Scenario | DB Signal | Typical API Direction |
|---|---|---|
| Invalid amount parameter | `22023` | 400 Bad Request or 422 Unprocessable Content per contract |
| Account does not exist | `P3401` | 404 Not Found if disclosing existence is appropriate |
| Account inactive/locked | `P3402` | 409 Conflict or matching business code |
| Insufficient balance | `P3403` | 409 Conflict or 422 per policy |
| Duplicate request key | `23505` on `request_key` constraint | 409, or replay prior result if verified idempotent API |
| Deadlock / serialization failure | `40P01` / `40001` | Bounded internal retry; if exhausted, return appropriate transient error |
| Unexpected system error | Various | 500/503 depending on case; log safely |

Choose HTTP status codes based on resource semantics, security, and public contracts. Never return function stack traces, SQL queries, or sensitive table/constraint names in production responses.

Always preserve a **correlation ID / request ID** to link application logs with database errors without dumping full user payloads into logs.

## 32. Conventions for Naming Business Error Codes

A good error-code catalog must be **stable, easy to classify, and collision-free**.

Example:

| Lab DB Code | Application Name | Meaning |
|---|---|---|
| `P3401` | `ACCOUNT_NOT_FOUND` | Required source/destination account missing |
| `P3402` | `ACCOUNT_INACTIVE` | Account is inactive |
| `P3403` | `INSUFFICIENT_FUNDS` | Insufficient available balance |
| `P3404` | `DUPLICATE_REQUEST` or other business error per contract | Must follow a single project-wide convention |

**Never reuse the same code `P3404` for two different meanings in a real system.** Earlier snippets used `P3404` to illustrate rollback testing and duplicate mapping in independent sections; in real software, lock down **one unique meaning per code**, keeping test codes separate from production codes.

Good governance includes:

1. A centrally managed, versioned code registry.
2. Exact trigger conditions documented per code.
3. Public messages separated from internal diagnostics.
4. Caller guidance (fix input, ignore, retry, contact support).
5. Automated test cases for each code.
6. Never repurposing an existing code with a new breaking meaning.

Error codes are part of the **interface between database routines and applications**, just like return types and parameter names.

## 33. Security: Errors Can Leak Data

Exceptions are not purely technical concerns. Error messages can expose:

- Internal table, column, and constraint names.
- Customer keys or whether an account exists.
- Sensitive values included in violated constraints.
- File paths, function call stacks, or queries containing sensitive data.
- Differences between “user does not exist” and “unauthorized to view user” that enable enumeration attacks.

Therefore:

- **Client-visible error messages** should provide just enough detail to fix valid inputs.
- **Internal logs** retain SQLSTATE, constraint names, and correlation IDs under proper access control.
- **Never log secrets** such as tokens, passwords, or unnecessary detailed financial records.
- **Do not use overly specific errors to reveal account existence** to unauthorized callers; return a generic error when required by security policy.
- **Restrict routine EXECUTE privileges**; a `SECURITY DEFINER` function emitting overly detailed errors can become a data-inference side channel.

Even when a function returns zero rows, responding differently for existing vs. nonexistent IDs can leak information. Error design must balance usability with authorization boundaries.

## 34. Testing Error Handling Properly

A routine test suite covers more than the “happy path”.

| Test | Input / Scenario | Expectation |
|---|---|---|
| Success | Two active accounts, sufficient balance | Transfer recorded, total balance conserved |
| Negative / zero | `p_amount <= 0` | `22023`, no writes persisted |
| Extra decimal places | e.g., `10.123` | `22023` |
| Self-transfer | Source equals destination | `22023` |
| Missing account | Nonexistent ID | `P3401` |
| Locked account | ID 103 | `P3402` |
| Insufficient funds | Amount exceeds balance | `P3403` |
| Duplicate request key | Reusing `request-001` | `23505` or designed idempotency API code |
| Mid-write DML failure | Trigger constraint failure at a chosen point | No half-written updates retained |
| Two concurrent sessions | Concurrent / opposite-direction transfers | Non-negative balances, no double-spend; proper deadlock/retry handling |
| Timeout / dropped connection | Caller unsure if commit succeeded | Query idempotency key before controlled retry |
| Unexpected failure | Missing privilege / missing table / bad type | Never swallowed by handler as “success” |

In PostgreSQL, use an integration test harness to assert **SQLSTATE** and **post-error database state**, rather than merely eyeballing message text.

### Query to Verify Total Balance Conservation

```sql
SELECT SUM(balance) AS combined_balance
FROM sql341.accounts;
```

Before and after a successful **internal** transfer, the total balance across the three lab accounts must remain **1250.00** (absent deposit, withdrawal, or fee operations). Checking invariants matters far more than merely checking that the function returned without throwing.

### Checking Transfers After Failed Requests

```sql
SELECT request_key, from_account, to_account, amount
FROM sql341.transfers
ORDER BY transfer_id;
```

After failed attempts that were not retried successfully, no new transfer rows must exist for invalid inputs or insufficient-balance requests.

## 35. Common Design Mistakes

| Anti-Pattern | Consequence | Improvement |
|---|---|---|
| `WHEN OTHERS THEN NULL` | Swallows errors; callers think it succeeded | Catch only expected errors; `RAISE;` everything else |
| Returning `0`/`NULL` for all errors | Loses error semantics; confused with valid outputs | Define explicit error codes |
| Using `RAISE NOTICE` for mandatory rule violations | Workflow continues and commits | `RAISE EXCEPTION` or caller-checked failure result |
| Raising a brand-new generic error when catching any exception | Loses original error code, breaks retries | Translate only known errors; `RAISE;` others |
| Parsing error message strings | Breaks across locales and versions | Match SQLSTATE / vendor codes |
| Logging inside the transaction then rethrowing expecting log persistence | Log row rolls back too | Log outside transaction / use dedicated audit design |
| Checking existence before INSERT without UNIQUE | Concurrency race condition | Enforce UNIQUE constraint + handle conflicts |
| Reading balance then updating without lock/guard | Lost update / double spend | Row locks or conditional UPDATEs |
| Retrying every error | Useless loops, duplicate side effects | Retry only known transient errors across the whole transaction |
| Unbounded retries | Retry storms under overload | Backoff, jitter, max attempt cap |
| Calling COMMIT inside functions or non-owner procedures | Syntax error or breaks workflow atomicity | Define explicit transaction ownership |
| Using `EXCEPTION` for routine branching in huge loops | Subtransaction overhead, unreadable code | Validate normal conditions with `IF` |
| Returning SQL/constraint details to unauthorized callers | Information disclosure | Sanitize responses, secure internal logs |
| Reusing one custom SQLSTATE for two meanings | Callers misroute errors | Maintain a stable error registry |
| Asserting only that an error fired without checking data | Misses partial updates | Assert post-error state and invariants |

## 36. Practice Exercises

Exercises below use the `sql341` tables/functions unless another DBMS is specified. Run each statement expected to ERROR as an isolated test or inside a harness with proper transaction rollback.

### Exercise 1 — Classification

Given four scenarios: negative amount, duplicate request key, insufficient balance, and deadlock. Identify which require fixing input, which involve integrity constraints, and which are eligible for transaction retry. Do not assume every error should be retried.

### Exercise 2 — Raising a Coded Error

Write a PostgreSQL `DO` block taking `v_discount NUMERIC = 150`. If discount is outside `0–100`, raise SQLSTATE `22023` with `MESSAGE` and `HINT`.

### Exercise 3 — Catching a Specific Error

Write an inner block catching specifically SQLSTATE `P3403` when calling `transfer_funds` with an excessive amount. Print a `NOTICE`, then rethrow the original error. Why shouldn't you replace it with `WHEN OTHERS`?

### Exercise 4 — Reading Diagnostics

Inside an `EXCEPTION` block, use `GET STACKED DIAGNOSTICS` to read `RETURNED_SQLSTATE`, `MESSAGE_TEXT`, and `PG_EXCEPTION_CONTEXT`. Distinguish which field suits automated classification vs. investigation.

### Exercise 5 — Transaction Semantics

An inner PL/pgSQL block updates balance by `-20`, then runs `RAISE EXCEPTION`, which is caught by that block's handler. Does the balance stay reduced by 20 when the outer block resumes? Explain using subtransactions.

### Exercise 6 — SELECT INTO

Inside a function, `SELECT balance INTO v_balance FROM accounts WHERE account_id = 999` returns zero rows. What is `FOUND`? What happens if `INTO STRICT` is used instead?

### Exercise 7 — Constraints and Races

Two sessions concurrently verify `request_key = 'abc'` does not exist, then both INSERT. Why does a bare `IF NOT EXISTS` fail to guarantee uniqueness? Which constraint is the mandatory safeguard?

### Exercise 8 — Error Auditing

A handler runs `INSERT INTO error_log(...)` then `RAISE;`, causing the outer transaction to roll back. Is the log row guaranteed to persist? Propose a more durable place to record failures.

### Exercise 9 — SQL Server

Write a `TRY...CATCH` skeleton for a procedure validating `@amount > 0` using `THROW 51001, ...`. Explain the role of `XACT_STATE()` when a procedure manages a transaction.

### Exercise 10 — MySQL/MariaDB

Sketch raising an error for `amount <= 0` using `SIGNAL SQLSTATE '45000'`. How does a `CONTINUE` handler differ from `EXIT`? What is `RESIGNAL` used for?

### Exercise 11 — Oracle

In Oracle, which function raises application error `-20001`? When catching an unrecoverable error, which statement rethrows the original exception?

### Exercise 12 — SQLite

Why can't you write PostgreSQL-style `EXCEPTION WHEN` inside an SQLite SQL stored procedure? Which mechanism can raise a custom error message when inserting `amount <= 0`?

### Exercise 13 — Retrying at the Right Scope

A transaction reads inventory, inserts an order, decrements stock, and records payment. It hits `40001` at the end. Why can't you retry only the final UPDATE? What must you watch for regarding external side effects and idempotency when retrying the whole transaction?

### Exercise 14 — Error Code Design

Propose four codes and business names for: account not found, account inactive, insufficient funds, duplicate request key. Why should one code never carry two meanings?

### Exercise 15 — Data Verification

After transferring 125 from account 101 to 102 successfully, write SQL checking the total `balance` across all accounts and the total transfer row count. When a subsequent transfer fails due to insufficient funds, should either value change?

### Exercise 16 — Message Security

An error returns verbatim: “account 101 has balance 875.00, owner email ...”. Why is this message dangerous? Propose how to separate public error codes from internal diagnostic details.

## 37. Suggested Answers

**Exercise 1.** Negative amount: data/input error `22023`. Duplicate request key: typically `23505` in PostgreSQL (inspect constraint and idempotency). Insufficient balance: business error `P3403`. Deadlock: `40P01`, eligible for **full-transaction** retry when safe.

**Exercise 2.**

```sql
DO $$
DECLARE
    v_discount NUMERIC := 150;
BEGIN
    IF v_discount < 0 OR v_discount > 100 THEN
        RAISE EXCEPTION USING
            ERRCODE = '22023',
            MESSAGE = 'Discount out of valid range',
            HINT = 'Discount must be within [0, 100].';
    END IF;
END;
$$;
```

**Exercise 3.**

```sql
DO $$
BEGIN
    BEGIN
        PERFORM sql341.transfer_funds(
            'exercise-too-large', 101, 102, 999999
        );
    EXCEPTION WHEN SQLSTATE 'P3403' THEN
        RAISE NOTICE 'Request exceeds balance';
        RAISE;
    END;
END;
$$;
```

Matching the exact condition avoids swallowing unrelated errors such as missing tables, permission denials, or deadlocks.

**Exercise 4.**

```sql
GET STACKED DIAGNOSTICS
    v_state   = RETURNED_SQLSTATE,
    v_message = MESSAGE_TEXT,
    v_context = PG_EXCEPTION_CONTEXT;
```

`v_state` suits stable automated classification; `v_message` is human-readable yet subject to change; `v_context` belongs in access-controlled diagnostic logs.

**Exercise 5.** No. DML changes inside the failing inner block roll back when the exception is caught; the outer block continues with the state from before the inner block.

**Exercise 6.** `FOUND` is `FALSE`; the variable receives `NULL` in non-STRICT mode. With `INTO STRICT`, PL/pgSQL raises `NO_DATA_FOUND` when zero rows match.

**Exercise 7.** Both sessions can observe “does not exist” concurrently before either inserts. `UNIQUE(request_key)` is the required safeguard; application/routine code should also handle duplicate-key errors meaningfully.

**Exercise 8.** No. The log row inserted in the same transaction rolls back with it. Log at the application/monitoring layer or use an intentional independent auditing design rather than catching and inserting inside the failing transaction.

**Exercise 9.**

```sql
BEGIN TRY
    IF @amount IS NULL OR @amount <= 0
        THROW 51001, 'Amount must be positive', 1;
END TRY
BEGIN CATCH
    -- If procedure owns the transaction, inspect XACT_STATE()
    -- and roll back if needed, then rethrow.
    THROW;
END CATCH;
```

`XACT_STATE()` distinguishes having no transaction from committable vs. uncommittable transaction states; it does not determine ownership automatically.

**Exercise 10.**

```sql
IF p_amount IS NULL OR p_amount <= 0 THEN
    SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Amount must be positive';
END IF;
```

`CONTINUE` handles the condition and resumes; `EXIT` leaves the handler's enclosing block; `RESIGNAL` rethrows or modifies the condition inside a handler.

**Exercise 11.** `RAISE_APPLICATION_ERROR(-20001, '...')` raises an application error. `RAISE;` inside a handler rethrows the active error.

**Exercise 12.** SQLite lacks built-in PL/pgSQL-style SQL stored procedures. Use constraints or a trigger executing `SELECT RAISE(ABORT, '...')` in trigger context.

**Exercise 13.** `40001` indicates the transaction rolled back due to a serialization conflict; calculations must be recomputed from fresh state. Retrying only the last UPDATE breaks consistency. Enforce bounded retries, backoff, idempotency, and keep external side effects outside the DB transaction.

**Exercise 14.** E.g., `P3401/ACCOUNT_NOT_FOUND`, `P3402/ACCOUNT_INACTIVE`, `P3403/INSUFFICIENT_FUNDS`, `P3405/DUPLICATE_REQUEST`. Overloading one code with two meanings causes callers to react incorrectly.

**Exercise 15.**

```sql
SELECT SUM(balance) AS total_balance
FROM sql341.accounts;

SELECT COUNT(*) AS transfer_count
FROM sql341.transfers;
```

After the single successful transfer in Section 9, total balance is **1250.00** and transfer count is **1**. A subsequent transfer failing for insufficient funds must not add any transfer row or alter total balance.

**Exercise 16.** The message leaks balance and identity details to potentially unauthorized callers. Return code `INSUFFICIENT_FUNDS` with a safe public explanation; write technical details to access-controlled logs with retention policies, linked via correlation ID.

## 38. Cleaning Up Practice Data

Once finished with the lesson and after confirming these tables/functions belong **strictly to a test environment**, you can drop the practice schema:

```sql
-- PostgreSQL: run only on a confirmed learning database.
DROP SCHEMA sql341 CASCADE;
```

`CASCADE` drops contained objects and dependent objects per PostgreSQL rules. Never run it on shared/production schemas or use it blindly to “force cleanup” without knowing what dependencies will be removed.

## 39. Summary

**Exception handling and raising meaningful errors** are core parts of API design in stored procedures and functions, not merely crash prevention. A reliable routine clearly separates **data validation errors**, **business-rule violations**, **concurrency conflicts**, and **system failures**.

In PostgreSQL, master **`RAISE EXCEPTION`**, **`ERRCODE`**, **`EXCEPTION WHEN`**, **`RAISE;`**, **`GET STACKED DIAGNOSTICS`**, `FOUND`/`INTO STRICT`, and especially **subtransaction rollback behavior in `EXCEPTION` blocks**. Across dialects, use **`SIGNAL/RESIGNAL`** in MySQL/MariaDB, **`TRY...CATCH/THROW`** in SQL Server, **`EXCEPTION/RAISE_APPLICATION_ERROR`** in Oracle, or constraints/triggers in SQLite.

The safe engineering formula is: **enforce integrity with database constraints, validate business rules explicitly, catch only errors you can legitimately handle, rethrow unexpected failures, manage transactions at the right layer, and return stable error codes without leaking sensitive data**. More important than “never throwing an exception” is ensuring **the system stays in a consistent state when an exception occurs**.
