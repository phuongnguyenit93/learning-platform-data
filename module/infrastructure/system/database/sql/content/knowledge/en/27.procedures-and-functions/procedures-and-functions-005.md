# SELECT INTO Variables and Handling Unexpected Row Counts

In a regular `SELECT` query, a database can return **0 rows, 1 row, or multiple rows**. Inside a **procedure, function, or procedural SQL block**, however, we often want to store query results into **one or several variables** for further logic: fetching a customer's name, checking an order status, reading a limit, computing a balance, or deciding whether an action is permitted.

For example, a function takes `tenant_id` and `email` and needs `user_id`. Three outcomes carry distinct business meanings:

1. **Zero rows found:** the user does not exist within the query scope.
2. **Exactly one row found:** columns can be assigned to variables and processing continues.
3. **Multiple rows found:** the lookup predicate **is not selective enough**, or the data violates a uniqueness rule; picking an arbitrary row could act on the wrong user.

The challenge is not merely writing syntactically valid `SELECT ... INTO ...`. You must also know **how the DBMS handles each row count**, how to detect empty results, how to raise or catch errors when multiple rows match, how to distinguish a `NULL` column value from zero rows, and when intentionally selecting one row via `ORDER BY ... LIMIT 1` is valid.

This lesson belongs to the **Procedures and Functions** chapter of Database SQL. The primary examples use **PostgreSQL PL/pgSQL**, followed by comparisons with **Oracle PL/SQL, SQL Server T-SQL, MySQL stored routines**, and SQLite where equivalent stored SQL procedures do not exist. Each dialect behaves differently; in particular, **never port a `SELECT INTO` snippet from one DBMS to another assuming identical semantics**.

## 1. From Tabular Results to Variables in an SQL Program

A standard SQL query:

```sql
SELECT user_id, display_name
FROM app_users_demo
WHERE tenant_id = 1
  AND email = 'an@example.com';
```

returns a set of rows. In a procedural language, we may want two variables, for example:

```text
v_user_id   = 101
v_user_name = 'An'
```

The program can then use them in `IF`, `RETURN`, calculations, or subsequent SQL statements.

In PostgreSQL PL/pgSQL, the common syntax is:

```sql
SELECT expression_1, expression_2
INTO variable_1, variable_2
FROM some_table
WHERE condition;
```

**Important:** This syntax **assigns query results to variables inside PL/pgSQL**. In plain SQL executed outside procedural blocks, PostgreSQL and SQL Server also have `SELECT ... INTO new_table` meaning **create a new table from the query output**. These two meanings must be kept separate; Section 12 explains this in detail.

### 1.1. “Exactly One Value” vs. “Exactly One Row”

A query:

```sql
SELECT display_name
FROM app_users_demo
WHERE tenant_id = 1;
```

selects **one column** yet can return **multiple rows**. Selecting a single column does not turn it into a single-row query.

Conversely:

```sql
SELECT user_id, display_name, status
FROM app_users_demo
WHERE user_id = 101;
```

selects **three columns**, yet because `user_id` is the primary key, the query returns **at most one row**.

Thus, when saying “`SELECT INTO` must have a matching result”, we must consider **the number of rows** returned by the query as well as **the number and types of target columns/variables**.

### 1.2. Three Outcomes and Two Business Goals

| Source Row Count | If Business Rule Requires Exactly One User | If Business Rule Allows Picking the Latest User |
|---:|---|---|
| 0 | Report not found or return dedicated status | Report not found |
| 1 | Assign variables and proceed | Assign variables and proceed |
| More than 1 | **Report ambiguous/duplicate data** | May select one row using a deterministic order |

**Never add `LIMIT 1` merely to hide duplicate data.** If the rule says `(tenant, email)` must be unique, two matching rows are a **violation that must be detected**. If the rule says “pick the most recently created record”, multiple rows are normal and require an explicit `ORDER BY` strategy.

## 2. Running Sample Dataset

Let's create table `app_users_demo` in a **dedicated PostgreSQL practice database**. The table intentionally contains a duplicate email to demonstrate the “too many rows” branch and a row with a `NULL` name to distinguish “zero rows” from “row with a missing value”.

### 2.1. Create the Table

```sql
CREATE TABLE app_users_demo (
    user_id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    email TEXT NOT NULL,
    display_name TEXT,
    status TEXT NOT NULL
        CHECK (status IN ('ACTIVE', 'INACTIVE', 'SUSPENDED')),
    created_at TIMESTAMP NOT NULL,
    points INTEGER NOT NULL CHECK (points >= 0)
);
```

Column meanings:

- `user_id` is the **primary key**, unique across the entire table.
- `tenant_id` partitions users by organization/tenant.
- `email` is a lookup attribute with **no uniqueness constraint yet** in this practice dataset.
- `display_name` is nullable (`NULL` allowed): a row can exist even when display name has not been entered.
- `status` and `points` serve conditional and arithmetic examples.
- `created_at` enables deterministic selection of the latest record.

### 2.2. Load Sample Data

```sql
INSERT INTO app_users_demo
    (user_id, tenant_id, email, display_name, status, created_at, points)
VALUES
    (101, 1, 'an@example.com',    'An',   'ACTIVE',
     TIMESTAMP '2025-05-01 08:00:00', 120),
    (102, 1, 'binh@example.com',  'Binh', 'ACTIVE',
     TIMESTAMP '2025-05-02 09:00:00', 50),
    (103, 1, 'chung@example.com', 'Chi',  'ACTIVE',
     TIMESTAMP '2025-05-03 10:00:00', 75),
    (104, 1, 'chung@example.com', 'Dung', 'SUSPENDED',
     TIMESTAMP '2025-05-04 11:00:00', 30),
    (105, 2, 'an@example.com',    'An T2','ACTIVE',
     TIMESTAMP '2025-05-05 12:00:00', 200),
    (106, 1, 'em@example.com',    NULL,   'INACTIVE',
     TIMESTAMP '2025-05-06 13:00:00', 0),
    (107, 1, 'giang@example.com', 'Giang','ACTIVE',
     TIMESTAMP '2025-05-07 14:00:00', 45);
```

Initial dataset has **7 users**:

| user_id | tenant_id | email | display_name | status | points |
|---:|---:|---|---|---|---:|
| 101 | 1 | an@example.com | An | ACTIVE | 120 |
| 102 | 1 | binh@example.com | Binh | ACTIVE | 50 |
| 103 | 1 | chung@example.com | Chi | ACTIVE | 75 |
| 104 | 1 | chung@example.com | Dung | SUSPENDED | 30 |
| 105 | 2 | an@example.com | An T2 | ACTIVE | 200 |
| 106 | 1 | em@example.com | `NULL` | INACTIVE | 0 |
| 107 | 1 | giang@example.com | Giang | ACTIVE | 45 |

### 2.3. Three Test Queries to Inspect Behavior

**Exactly one row:**

```sql
SELECT user_id, display_name
FROM app_users_demo
WHERE tenant_id = 1
  AND email = 'binh@example.com';
-- (102, 'Binh')
```

**Zero rows:**

```sql
SELECT user_id, display_name
FROM app_users_demo
WHERE tenant_id = 1
  AND email = 'khongco@example.com';
-- 0 rows
```

**Two rows:**

```sql
SELECT user_id, display_name
FROM app_users_demo
WHERE tenant_id = 1
  AND email = 'chung@example.com'
ORDER BY user_id;
-- (103, 'Chi'), (104, 'Dung')
```

Another lookup case:

```sql
SELECT user_id, display_name
FROM app_users_demo
WHERE tenant_id = 1
  AND email = 'em@example.com';
-- (106, NULL): one row exists, but name is NULL
```

When inspecting outputs, clearly distinguish **0 rows** from **1 row containing `NULL`**. This is one reason never to rely solely on a variable's final value to guess whether a query found a row.

## 3. PostgreSQL PL/pgSQL: Non-STRICT SELECT INTO

In PL/pgSQL, variables are declared in `DECLARE` and assigned via `SELECT ... INTO` inside `BEGIN ... END`.

### 3.1. Assigning One or More Columns to Variables

```sql
DO $$
DECLARE
    v_user_id INTEGER;
    v_name TEXT;
BEGIN
    SELECT u.user_id, u.display_name
    INTO v_user_id, v_name
    FROM app_users_demo AS u
    WHERE u.tenant_id = 1
      AND u.email = 'binh@example.com';

    RAISE NOTICE 'id=%, name=%', v_user_id, v_name;
END
$$;
```

With the sample data, the notice is equivalent to:

```text
NOTICE: id=102, name=Binh
```

Explanation:

1. `v_user_id` and `v_name` are **PL/pgSQL block variables**, not table column names.
2. `SELECT u.user_id, u.display_name` returns two expressions in order.
3. `INTO v_user_id, v_name` assigns the first expression to the first variable and the second expression to the second variable.
4. `WHERE` filters the source rows.
5. `RAISE NOTICE` merely prints an illustrative notice; it is not how a function returns a result.

**Note:** this code runs inside a PostgreSQL PL/pgSQL `DO` block. If you execute `SELECT ... INTO v_user_id` standalone outside a procedural block, PostgreSQL has no PL/pgSQL variable `v_user_id` to assign under these semantics.

### 3.2. When Exactly One Row Matches

With non-`STRICT` `SELECT INTO`, if the query returns at least one row, PostgreSQL assigns the values of the **first fetched row** to the variables. When the query returns exactly one row, that is the natural result.

Primary-key example:

```sql
DO $$
DECLARE
    v_points INTEGER;
BEGIN
    SELECT u.points
    INTO v_points
    FROM app_users_demo AS u
    WHERE u.user_id = 101;

    RAISE NOTICE 'points=%', v_points;
END
$$;
-- points=120
```

Because `user_id` is the primary key, the query returns at most one row. Still, if `user_id` does not exist, the **0-row** case must be handled; a primary key guarantees *at most one*, not *always one*.

### 3.3. When Zero Rows Match: Variables Are Set to NULL

In PostgreSQL PL/pgSQL, a non-STRICT `SELECT ... INTO` sets the **target variables to `NULL`** when no row matches.

```sql
DO $$
DECLARE
    v_user_id INTEGER := -1;
    v_name TEXT := 'Old value';
BEGIN
    SELECT u.user_id, u.display_name
    INTO v_user_id, v_name
    FROM app_users_demo AS u
    WHERE u.tenant_id = 1
      AND u.email = 'khongco@example.com';

    RAISE NOTICE 'id=%, name=%', v_user_id, v_name;
END
$$;
```

Both variables become `NULL`; they **do not retain** their initial values `-1` and `'Old value'`.

This differs markedly from **SQL Server `SELECT @variable = ... FROM ...`** and **MySQL `SELECT ... INTO variable`**, where zero rows normally leave existing variable values untouched. When porting code, never carry over PostgreSQL's assumption.

### 3.4. When Multiple Rows Match: Silently Picks One Row

With non-`STRICT` `SELECT INTO`, PostgreSQL PL/pgSQL **does not automatically raise an error** when a query returns multiple rows. It takes whichever row the execution plan produces first and assigns it to the variables:

```sql
DO $$
DECLARE
    v_user_id INTEGER;
    v_name TEXT;
BEGIN
    SELECT u.user_id, u.display_name
    INTO v_user_id, v_name
    FROM app_users_demo AS u
    WHERE u.tenant_id = 1
      AND u.email = 'chung@example.com';

    RAISE NOTICE 'selected id=%, name=%', v_user_id, v_name;
END
$$;
```

Both rows 103 and 104 match. There is **no guarantee** whether 103 or 104 is picked without a deterministic `ORDER BY`. The choice can depend on the query plan, indexes, statistics, physical storage, or recent updates.

If a user-lookup feature requires **exactly one user**, silently picking one of two is a design bug. Use `INTO STRICT` or enforce uniqueness via an appropriate mechanism.

### 3.5. Summary of Non-STRICT PL/pgSQL Behavior

| Source Row Count | Variable Assignment | Automatic Error? |
|---:|---|---|
| 0 | Target variables set to `NULL` | No |
| 1 | Values of the single row | No |
| 2 or more | Values of whichever row comes first per execution plan | **No** |

Thus, non-`STRICT` `SELECT INTO` fits when **0 rows are acceptable** and the query is already known to return at most one row, or when intentionally picking one row with an explicit ordering. It is **not** an automatic duplicate-detection check.

## 4. FOUND: Distinguishing “No Row” from “NULL Value”

In PL/pgSQL, the special status variable **`FOUND`** indicates whether certain preceding statements found or affected any rows. For non-`STRICT` `SELECT INTO`:

- `FOUND = TRUE` when the query returns **at least one row**.
- `FOUND = FALSE` when the query returns **zero rows**.

### 4.1. Checking Immediately After SELECT INTO

```sql
DO $$
DECLARE
    v_user_id INTEGER;
    v_name TEXT;
    v_found BOOLEAN;
BEGIN
    SELECT u.user_id, u.display_name
    INTO v_user_id, v_name
    FROM app_users_demo AS u
    WHERE u.tenant_id = 1
      AND u.email = 'khongco@example.com';

    v_found := FOUND;

    IF NOT v_found THEN
        RAISE NOTICE 'User not found';
    ELSE
        RAISE NOTICE 'Found user id=%, name=%', v_user_id, v_name;
    END IF;
END
$$;
```

Here the notice is “User not found”. Variable `v_found` captures the check right after the lookup statement.

### 4.2. A NULL Column Does Not Mean FOUND = FALSE

Consider user 106 with `display_name = NULL`:

```sql
DO $$
DECLARE
    v_name TEXT;
    v_found BOOLEAN;
BEGIN
    SELECT u.display_name
    INTO v_name
    FROM app_users_demo AS u
    WHERE u.tenant_id = 1
      AND u.email = 'em@example.com';

    v_found := FOUND;

    RAISE NOTICE 'found=%, name=%', v_found, v_name;
END
$$;
```

The output shows **`found=TRUE`** while `name=NULL`. That is completely accurate: **row 106 exists**, and only its name column lacks a value.

Hence, this check is wrong if you want to test whether the user exists:

```sql
IF v_name IS NULL THEN
    -- Wrong: cannot tell zero rows apart from a row whose name is NULL.
END IF;
```

Instead, capture `FOUND` immediately after the query, fetch a non-nullable primary key, or use `SELECT INTO STRICT` when exactly one row is required.

### 4.3. FOUND Can Be Overwritten by Subsequent Statements

`FOUND` belongs to the **current PL/pgSQL block**, not as an immutable record attached to the first SELECT. Many statements—including `PERFORM`, `SELECT INTO`, and DML—overwrite it.

Anti-pattern to avoid:

```sql
SELECT u.display_name INTO v_name
FROM app_users_demo AS u
WHERE u.user_id = 999;

PERFORM 1
FROM app_users_demo AS u
WHERE u.user_id = 101;

IF FOUND THEN
    -- FOUND now reflects PERFORM, no longer the first SELECT.
END IF;
```

If the first SELECT's outcome matters, save it:

```sql
SELECT ... INTO v_name FROM ... WHERE ...;
v_lookup_found := FOUND;
```

**immediately after the statement** and use `v_lookup_found` in later decisions.

### 4.4. FOUND Does Not Detect Multiple Rows

On the sample data:

```sql
SELECT u.user_id INTO v_user_id
FROM app_users_demo AS u
WHERE u.tenant_id = 1
  AND u.email = 'chung@example.com';
```

`FOUND` is still **TRUE**, even though **two rows** matched. It only distinguishes **at least one** from **zero** rows here, not “exactly one row”.

## 5. SELECT INTO STRICT: Requiring Exactly One Row

PostgreSQL PL/pgSQL allows adding `STRICT` after `INTO`:

```sql
SELECT expression_1, expression_2
INTO STRICT variable_1, variable_2
FROM some_table
WHERE condition;
```

Meaning: the query **must return exactly one row**.

- **0 rows:** raises `NO_DATA_FOUND`.
- **1 row:** assigns variables successfully.
- **More than 1 row:** raises `TOO_MANY_ROWS`.

### 5.1. Looking Up Exactly One Row

```sql
DO $$
DECLARE
    v_user_id INTEGER;
    v_name TEXT;
BEGIN
    SELECT u.user_id, u.display_name
    INTO STRICT v_user_id, v_name
    FROM app_users_demo AS u
    WHERE u.tenant_id = 1
      AND u.email = 'binh@example.com';

    RAISE NOTICE 'Found unique user id=%, name=%',
        v_user_id, v_name;
END
$$;
```

Result: **102/Binh**; no error because exactly one row matched.

### 5.2. Zero Rows: NO_DATA_FOUND

```sql
DO $$
DECLARE
    v_user_id INTEGER;
BEGIN
    SELECT u.user_id
    INTO STRICT v_user_id
    FROM app_users_demo AS u
    WHERE u.tenant_id = 1
      AND u.email = 'khongco@example.com';
END
$$;
```

If uncaught, PostgreSQL raises `NO_DATA_FOUND` (typically SQLSTATE **`P0002`**). It does not “assign `NULL` and continue normally” like the non-`STRICT` form.

### 5.3. Multiple Rows: TOO_MANY_ROWS

```sql
DO $$
DECLARE
    v_user_id INTEGER;
BEGIN
    SELECT u.user_id
    INTO STRICT v_user_id
    FROM app_users_demo AS u
    WHERE u.tenant_id = 1
      AND u.email = 'chung@example.com';
END
$$;
```

Because **two users (103 and 104)** match, the statement raises `TOO_MANY_ROWS` (typically SQLSTATE **`P0003`** in PL/pgSQL).

This is an important signal: if email is supposed to be unique within a tenant, the system must fix the **data integrity or key design issue**, rather than picking one user at random.

### 5.4. NULL Values Are Still a Valid Row

`STRICT` enforces **row count**, not that every column value is non-`NULL`.

```sql
DO $$
DECLARE
    v_user_id INTEGER;
    v_name TEXT;
BEGIN
    SELECT u.user_id, u.display_name
    INTO STRICT v_user_id, v_name
    FROM app_users_demo AS u
    WHERE u.user_id = 106;

    RAISE NOTICE 'id=%, name=%', v_user_id, v_name;
END
$$;
```

The statement **succeeds** with `v_user_id = 106` and `v_name = NULL`. No `NO_DATA_FOUND` occurs because user 106 exists.

If the name is **business-mandatory**, check `v_name IS NULL` separately or enforce `NOT NULL` on the table column. Do not treat `STRICT` as “all field values are valid”.

### 5.5. Comparing STRICT vs. Non-STRICT

| Source Row Count | Non-`STRICT` `INTO` (PostgreSQL) | `INTO STRICT` (PostgreSQL) |
|---:|---|---|
| 0 | Sets `NULL`; `FOUND = FALSE` | `NO_DATA_FOUND` |
| 1 | Assigns values; `FOUND = TRUE` | Assigns values successfully |
| 2+ | Assigns one first row; `FOUND = TRUE` | `TOO_MANY_ROWS` |

When business logic requires **a unique single record**, `INTO STRICT` states intent far more clearly because it never silently ignores duplicates.

## 6. Catching and Handling NO_DATA_FOUND and TOO_MANY_ROWS

In PL/pgSQL, a `BEGIN ... EXCEPTION ... END` block lets you handle specific exceptions.

### 6.1. Handling Both Errors Differently

```sql
DO $$
DECLARE
    v_user_id INTEGER;
    v_email TEXT := 'chung@example.com';
BEGIN
    BEGIN
        SELECT u.user_id
        INTO STRICT v_user_id
        FROM app_users_demo AS u
        WHERE u.tenant_id = 1
          AND u.email = v_email;

        RAISE NOTICE 'Found user id=%', v_user_id;

    EXCEPTION
        WHEN NO_DATA_FOUND THEN
            RAISE NOTICE 'Email not found=%', v_email;

        WHEN TOO_MANY_ROWS THEN
            RAISE NOTICE 'Email=% matched multiple users', v_email;
    END;
END
$$;
```

With `chung@example.com`, the **`TOO_MANY_ROWS`** branch runs. Changing it to `khongco@example.com` triggers **`NO_DATA_FOUND`**. Changing it to `binh@example.com` succeeds.

### 6.2. Do Not Swallow Every Exception Blindly

The snippet above only logs notices for illustration. In a real application:

- `NO_DATA_FOUND` may map to a documented “not found” outcome or a business error.
- `TOO_MANY_ROWS` usually indicates a uniqueness violation that should raise an error and trigger data investigation.
- Other errors—type mismatches, lost connections, constraint violations, permission errors—must never be disguised as “not found”.

To rethrow an error to the caller:

```sql
EXCEPTION
    WHEN TOO_MANY_ROWS THEN
        RAISE;
```

`RAISE;` with no arguments inside an exception handler **rethrows the active error**. Never write `WHEN OTHERS THEN RETURN NULL` to mask system failures as “missing user”.

### 6.3. EXCEPTION Blocks Have Cost and Transaction Semantics

In PostgreSQL PL/pgSQL, an `EXCEPTION` block uses an internal **subtransaction** to roll back data changes made inside the failing section when catching an exception, while PL/pgSQL variables follow their own retention rules. Avoid placing thousands of unnecessary exception blocks where a simple check works.

Using `STRICT` + catching `NO_DATA_FOUND` expresses intent clearly, yet if “not found” is frequent and **not exceptional**, non-STRICT `INTO` + `FOUND` can be cleaner and cheaper.

### 6.4. Variables After Too Many Rows Must Not Be Trusted as Valid Output

When `STRICT` raises `TOO_MANY_ROWS`, the SELECT **did not complete a valid lookup**. Never continue using the target variables as if they held a confirmed row. In the error handler, set an explicit status, rethrow, or recover cleanly rather than relying on leftover variable values.

## 7. Encapsulating Lookups in PostgreSQL Functions

A parameterized function rather than a hard-coded email is closer to real applications.

### 7.1. Function Requiring a Unique User

```sql
CREATE OR REPLACE FUNCTION get_user_id_strict(
    p_tenant_id INTEGER,
    p_email TEXT
)
RETURNS INTEGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_user_id INTEGER;
BEGIN
    SELECT u.user_id
    INTO STRICT v_user_id
    FROM app_users_demo AS u
    WHERE u.tenant_id = p_tenant_id
      AND u.email = p_email;

    RETURN v_user_id;
END;
$$;
```

Calling the function:

```sql
SELECT get_user_id_strict(1, 'binh@example.com');
-- 102
```

Other calls:

```sql
SELECT get_user_id_strict(1, 'khongco@example.com');
-- NO_DATA_FOUND error.

SELECT get_user_id_strict(1, 'chung@example.com');
-- TOO_MANY_ROWS error.
```

This is an intentional contract: **the function succeeds only when matching exactly one user** for the two parameters.

### 7.2. Function Returning a Status Instead of Throwing

If callers treat “not found” or “duplicate email” as **business outcomes**, return a structured record:

```sql
CREATE OR REPLACE FUNCTION find_user_with_status(
    p_tenant_id INTEGER,
    p_email TEXT
)
RETURNS TABLE (
    result_status TEXT,
    found_user_id INTEGER,
    found_name TEXT
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_user_id INTEGER;
    v_name TEXT;
BEGIN
    BEGIN
        SELECT u.user_id, u.display_name
        INTO STRICT v_user_id, v_name
        FROM app_users_demo AS u
        WHERE u.tenant_id = p_tenant_id
          AND u.email = p_email;

        result_status := 'FOUND';
        found_user_id := v_user_id;
        found_name := v_name;

    EXCEPTION
        WHEN NO_DATA_FOUND THEN
            result_status := 'NOT_FOUND';
            found_user_id := NULL;
            found_name := NULL;

        WHEN TOO_MANY_ROWS THEN
            result_status := 'AMBIGUOUS';
            found_user_id := NULL;
            found_name := NULL;
    END;

    RETURN NEXT;
END;
$$;
```

Test all three cases:

```sql
SELECT * FROM find_user_with_status(1, 'binh@example.com');
-- FOUND | 102 | Binh

SELECT * FROM find_user_with_status(1, 'khongco@example.com');
-- NOT_FOUND | NULL | NULL

SELECT * FROM find_user_with_status(1, 'chung@example.com');
-- AMBIGUOUS | NULL | NULL
```

And with a row whose display name is missing:

```sql
SELECT * FROM find_user_with_status(1, 'em@example.com');
-- FOUND | 106 | NULL
```

**Why return multiple fields?** Because a bare `NULL` cannot distinguish “no user”, “user exists with `NULL` name”, and “ambiguous duplicate match”. Returning `result_status` alongside `found_user_id` keeps these cases separate.

**Note:** This function converts only **two specific exceptions** into statuses. Other failures still raise normally. In production, decide whether `TOO_MANY_ROWS` should return a status or fail the transaction to prevent acting on ambiguous data.

### 7.3. Naming Conventions Prevent Column-vs.-Variable Ambiguity

Prefer:

- `p_tenant_id`, `p_email` for **input parameters**.
- `v_user_id`, `v_name` for **local variables**.
- `u.user_id`, `u.email` for **aliased table columns**.

Avoid ambiguous predicates:

```sql
WHERE user_id = user_id
```

Depending on context, it may accidentally compare the column to itself or fail with an ambiguous name error against a PL/pgSQL variable. Even with `NULL` values, comparing a column to itself fails to filter to one user.

Clear prefixes and explicit aliases tell readers **where both sides of every comparison come from**.

## 8. Intentionally Picking One Row Among Many: ORDER BY and LIMIT 1

Multiple matching rows are not always an error. For example, a user asks:

> “In tenant 1, get the most **recently created** account with email `chung@example.com`.”

Here, rows 103 and 104 are both valid candidates, and the business rule explicitly specifies **latest**.

### 8.1. Selecting with Deterministic Ordering

```sql
DO $$
DECLARE
    v_user_id INTEGER;
    v_name TEXT;
BEGIN
    SELECT u.user_id, u.display_name
    INTO v_user_id, v_name
    FROM app_users_demo AS u
    WHERE u.tenant_id = 1
      AND u.email = 'chung@example.com'
    ORDER BY u.created_at DESC, u.user_id DESC
    LIMIT 1;

    RAISE NOTICE 'latest id=%, name=%', v_user_id, v_name;
END
$$;
```

Result: **104 / Dung**, because 104 has a newer `created_at` than 103.

`user_id DESC` acts as a **tie-breaker** if two rows share the exact same `created_at`. Since `user_id` is the unique primary key, the ordering is deterministic for static data.

### 8.2. LIMIT 1 Does Not Replace Uniqueness Validation

Two different intents:

| Intent | Right Pattern | When Two Rows Match |
|---|---|---|
| “There must be exactly one user with this email” | `SELECT ... INTO STRICT` **without `LIMIT 1`** | Raises `TOO_MANY_ROWS` |
| “Get the most recently created user with this email” | `ORDER BY created_at DESC, user_id DESC LIMIT 1` | Selects 104 |

If you write:

```sql
SELECT u.user_id
INTO STRICT v_user_id
FROM app_users_demo AS u
WHERE u.tenant_id = 1
  AND u.email = 'chung@example.com'
ORDER BY u.created_at DESC, u.user_id DESC
LIMIT 1;
```

then `STRICT` sees **at most one row after `LIMIT 1`**. It can no longer detect that the underlying filter matched two rows. Once limited to one row, `STRICT` mainly serves to raise `NO_DATA_FOUND` when zero candidates exist.

That is appropriate **when the rule asks for the latest**, but wrong if you wanted to enforce that emails are **not duplicated**.

### 8.3. ORDER BY Without a Tie-Breaker Can Still Be Non-Deterministic

If two rows share the exact same `created_at`, writing:

```sql
ORDER BY created_at DESC
LIMIT 1
```

does not guarantee picking the same ID across executions. Add a unique tie-breaker column such as `user_id DESC` whenever an acceptable rule exists.

**Note:** Deterministic ordering applies logically to the queried snapshot; under concurrent writes, which row is “latest” can still change between transactions.

### 8.4. What When No “Latest” Row Exists?

Even with `ORDER BY ... LIMIT 1`, a query can return **0 rows**. In PL/pgSQL:

```sql
SELECT ...
INTO v_result
FROM ...
WHERE ...
ORDER BY ...
LIMIT 1;

IF NOT FOUND THEN
    -- No candidates found.
END IF;
```

If you choose `INTO STRICT`, zero rows raise `NO_DATA_FOUND`. Pick whichever style stays consistent with the function's contract.

## 9. COUNT(*), MAX(), SUM() and the “Always Returns One Row” Trap

Many developers check row counts with `COUNT(*)` before running `SELECT INTO`. However, aggregate functions carry specific cardinality rules you must understand.

### 9.1. COUNT(*) Without GROUP BY Always Returns One Row

```sql
SELECT COUNT(*)
FROM app_users_demo
WHERE tenant_id = 1
  AND email = 'khongco@example.com';
```

The result is **one row with value 0**, not zero rows.

In PL/pgSQL:

```sql
DO $$
DECLARE
    v_count BIGINT;
    v_found BOOLEAN;
BEGIN
    SELECT COUNT(*)
    INTO STRICT v_count
    FROM app_users_demo AS u
    WHERE u.tenant_id = 1
      AND u.email = 'khongco@example.com';

    v_found := FOUND;

    RAISE NOTICE 'count=%, found=%', v_count, v_found;
END
$$;
```

Result: **`count = 0`, `FOUND = TRUE`**. No `NO_DATA_FOUND` occurs because the aggregate query **returns one row**.

**Takeaway:** with `COUNT(*)` and no `GROUP BY`, check **`v_count = 0`**; never use `NOT FOUND` to infer whether matching source rows existed.

### 9.2. MAX() and SUM() on an Empty Set

```sql
SELECT MAX(points), SUM(points)
FROM app_users_demo
WHERE tenant_id = 1
  AND email = 'khongco@example.com';
```

This query also returns **one row**, where `MAX(points)` and `SUM(points)` evaluate to **`NULL`** on an empty set. Neither raises `NO_DATA_FOUND` just because no source rows matched.

Do not treat:

```sql
SELECT COALESCE(SUM(points), 0)
```

as a way to detect whether the user exists. It determines the default sum on an empty set; checking user existence requires a dedicated check or count.

### 9.3. GROUP BY Changes Aggregate Row Counts

```sql
SELECT status, COUNT(*)
FROM app_users_demo
WHERE tenant_id = 1
GROUP BY status;
```

On the sample data, this produces **three rows**: `ACTIVE`, `INACTIVE`, and `SUSPENDED`. Using `SELECT INTO STRICT` into two variables here will raise `TOO_MANY_ROWS` unless restricted further.

If `WHERE` matches nothing:

```sql
SELECT status, COUNT(*)
FROM app_users_demo
WHERE tenant_id = 999
GROUP BY status;
```

the result is **0 rows**, not one `count=0` row per status. With `GROUP BY`, only groups present in the filtered rows are emitted (excluding advanced grouping features like grouping sets).

### 9.4. Using COUNT to Classify 0 / 1 / Many Rows

If you only need to know how many users match:

```sql
SELECT COUNT(*)
FROM app_users_demo
WHERE tenant_id = 1
  AND email = 'chung@example.com';
-- 2
```

Inside a procedure:

```sql
SELECT COUNT(*) INTO v_count
FROM app_users_demo AS u
WHERE u.tenant_id = p_tenant_id
  AND u.email = p_email;

IF v_count = 0 THEN
    -- None.
ELSIF v_count = 1 THEN
    -- Exactly one at count time.
ELSE
    -- Multiple.
END IF;
```

This is a clean pattern when you only need to **classify the count**. If you follow it with a separate `SELECT INTO` to fetch the row, however, the two queries **can observe different data states** under concurrent transactions depending on isolation level. When you need both “exactly one” and the row data right away, `SELECT INTO STRICT` is cleaner, backed by a uniqueness constraint in the database.

### 9.5. COUNT(DISTINCT ...) Does Not Solve Duplicate Users

`COUNT(DISTINCT email)` counts distinct email strings, not matching users. For `chung@example.com`, there are two users yet only **one distinct email**. Checking `COUNT(DISTINCT email) = 1` to conclude “exactly one user” would be wrong.

Count **rows at the exact grain you want to identify**—typically `COUNT(*)` with the exact predicate—or enforce unique keys/constraints.

## 10. Multi-Column Assignment, Record Variables, and Target Order

### 10.1. Expression Count Must Match Target Variable Count

```sql
DO $$
DECLARE
    v_user_id INTEGER;
    v_status TEXT;
    v_points INTEGER;
BEGIN
    SELECT u.user_id, u.status, u.points
    INTO STRICT v_user_id, v_status, v_points
    FROM app_users_demo AS u
    WHERE u.user_id = 101;

    RAISE NOTICE 'id=%, status=%, points=%',
        v_user_id, v_status, v_points;
END
$$;
```

Result: **101, ACTIVE, 120**.

When listing target variables:

- The first SELECT expression goes into the first variable.
- The second expression goes into the second variable.
- Data types must be compatible; type conversion may fail or alter values per DBMS rules.

Watch out for swapped order:

```sql
SELECT u.status, u.points
INTO v_points, v_status
FROM ...
```

swaps variables and values. Match column names and target variables position-by-position.

### 10.2. %TYPE to Track Column Types

PL/pgSQL allows declaring variables anchored to column types:

```sql
DO $$
DECLARE
    v_user_id app_users_demo.user_id%TYPE;
    v_points app_users_demo.points%TYPE;
BEGIN
    SELECT u.user_id, u.points
    INTO STRICT v_user_id, v_points
    FROM app_users_demo AS u
    WHERE u.user_id = 101;

    RAISE NOTICE 'id=%, points=%', v_user_id, v_points;
END
$$;
```

When a column's type changes, `%TYPE` keeps the variable aligned without retyping type names manually. Still, schema changes can require updating function logic if expressions or predicates become incompatible.

### 10.3. %ROWTYPE to Fetch an Entire Row

When you need many columns from **one row**, declare a table-typed record variable:

```sql
DO $$
DECLARE
    v_user app_users_demo%ROWTYPE;
BEGIN
    SELECT u.*
    INTO STRICT v_user
    FROM app_users_demo AS u
    WHERE u.user_id = 101;

    RAISE NOTICE 'name=%, points=%',
        v_user.display_name, v_user.points;
END
$$;
```

`%ROWTYPE` models a row matching the table's structure. However, `SELECT *` creates schema coupling; if you only need `user_id` and `status`, declaring two scalar variables or a tailored record is clearer and less brittle.

### 10.4. Flexible RECORD

PL/pgSQL provides `RECORD` for query results whose shape is determined at query execution time:

```sql
DO $$
DECLARE
    v_row RECORD;
BEGIN
    SELECT u.user_id, u.display_name, u.points
    INTO STRICT v_row
    FROM app_users_demo AS u
    WHERE u.user_id = 101;

    RAISE NOTICE 'id=%, points=%', v_row.user_id, v_row.points;
END
$$;
```

`RECORD` is useful when a query projects a subset or computed set of columns rather than the whole table. Yet if different queries assign incompatible shapes to the same record variable, accessing a missing field triggers a runtime error. Keep output shapes consistent.

## 11. PERFORM, EXISTS, and GET DIAGNOSTICS: When No Data Assignment Is Needed

Not every check requires `SELECT INTO`.

### 11.1. PERFORM When Checking Existence Only

In PL/pgSQL, `PERFORM` executes a query while **discarding its results** and setting `FOUND` appropriately.

```sql
DO $$
DECLARE
    v_exists BOOLEAN;
BEGIN
    PERFORM 1
    FROM app_users_demo AS u
    WHERE u.tenant_id = 1
      AND u.email = 'binh@example.com';

    v_exists := FOUND;

    IF v_exists THEN
        RAISE NOTICE 'At least one user exists';
    ELSE
        RAISE NOTICE 'No user exists';
    END IF;
END
$$;
```

`PERFORM 1 FROM ...` does not assign `1` to any variable. It checks **existence** without pulling an actual column value.

With duplicate emails, `FOUND` is still `TRUE`; `PERFORM` does not verify uniqueness.

### 11.2. SELECT EXISTS INTO a Boolean Variable

You can also write:

```sql
SELECT EXISTS (
    SELECT 1
    FROM app_users_demo AS u
    WHERE u.tenant_id = 1
      AND u.email = 'khongco@example.com'
)
INTO v_exists;
```

`EXISTS(...)` is a **boolean expression**, so the outer `SELECT` returns **one row** containing `FALSE` when no user matches. Therefore, `FOUND` for the outer `SELECT INTO` is `TRUE` even though `v_exists = FALSE`.

Notice the difference:

- **`FOUND`:** did the outer SELECT return a row?
- **`v_exists`:** did the inner subquery match at least one row?

Never use `FOUND` to infer the `EXISTS` result of an outer scalar/aggregate query.

### 11.3. GET DIAGNOSTICS ROW_COUNT

PL/pgSQL provides:

```sql
GET DIAGNOSTICS v_row_count = ROW_COUNT;
```

to inspect how many rows were processed by the **most recent SQL statement reporting a row count**, which is very useful after `UPDATE`, `DELETE`, or `INSERT`.

Example:

```sql
DO $$
DECLARE
    v_changed BIGINT;
BEGIN
    UPDATE app_users_demo AS u
    SET points = points + 1
    WHERE u.tenant_id = 999;

    GET DIAGNOSTICS v_changed = ROW_COUNT;
    RAISE NOTICE 'updated=%', v_changed;
END
$$;
-- updated=0
```

This runs a DML statement affecting zero rows because tenant 999 does not exist. For DML that modifies real data, wrap practice runs in a transaction if you plan to roll back.

**Do not use `ROW_COUNT` after a non-STRICT `SELECT INTO` to infer how many source rows matched before picking one.** That query intentionally fetches at most one row into variables; to detect duplicates, use `STRICT` or an appropriately scoped count query.

Also, just like `FOUND`, diagnostic values apply to the **immediately preceding statement**, so read them before executing any other SQL statement.

## 12. Same Keywords SELECT INTO, Two Different Meanings

This is one of the most frequent sources of confusion when reading examples across PostgreSQL, SQL Server, and multi-dialect SQL guides.

### 12.1. PostgreSQL PL/pgSQL: INTO Variable

Inside a `DO` block or function:

```sql
DO $$
DECLARE
    v_name TEXT;
BEGIN
    SELECT u.display_name INTO v_name
    FROM app_users_demo AS u
    WHERE u.user_id = 101;

    RAISE NOTICE '%', v_name;
END
$$;
```

`v_name` is a **PL/pgSQL variable** receiving `'An'`. No new table is created.

### 12.2. Plain PostgreSQL SQL: SELECT INTO New Table

When executed outside PL/pgSQL:

```sql
SELECT user_id, tenant_id, email
INTO app_users_copy_demo
FROM app_users_demo
WHERE tenant_id = 1;
```

this form of `SELECT INTO` means **create a new table** `app_users_copy_demo` populated with query results, **not variable assignment**. PostgreSQL generally recommends the clearer syntax:

```sql
CREATE TABLE app_users_copy_demo AS
SELECT user_id, tenant_id, email
FROM app_users_demo
WHERE tenant_id = 1;
```

These two statements are **two ways to illustrate creating the same table**; run only **one** of them since both target the same table name. Tables created via `CREATE TABLE AS` do not automatically copy constraints, indexes, triggers, or table attributes from the source table.

**Note:** When writing inside PL/pgSQL and intending to create a table from a query, use `CREATE TABLE ... AS SELECT ...`—never confuse `SELECT ... INTO variable` with DDL.

### 12.3. SQL Server: Table-Creating SELECT INTO vs. SELECT @var = ...

In SQL Server T-SQL:

```sql
-- Create a new table:
SELECT user_id, tenant_id, email
INTO dbo.app_users_copy_demo
FROM dbo.app_users_demo;
```

differs from:

```sql
-- Assign a variable:
DECLARE @user_id INT;
SELECT @user_id = user_id
FROM dbo.app_users_demo
WHERE user_id = 101;
```

SQL Server does not use `SELECT user_id INTO @user_id FROM ...` with the variable-assignment semantics of PL/pgSQL, Oracle, or MySQL stored routines.

### 12.4. Quick Comparison Table

| Environment | Pattern | Purpose |
|---|---|---|
| PostgreSQL PL/pgSQL | `SELECT col INTO v_col FROM t` | Variable assignment |
| PostgreSQL SQL outside PL/pgSQL | `SELECT col INTO new_table FROM t` | Creates a new table |
| Modern PostgreSQL SQL | `CREATE TABLE new_table AS SELECT ...` | Explicitly creates a new table |
| SQL Server T-SQL | `SELECT @v = col FROM t` | Variable assignment |
| SQL Server T-SQL | `SELECT col INTO new_table FROM t` | Creates a new table |
| Oracle PL/SQL | `SELECT col INTO v_col FROM t` | Variable assignment; requires exactly one row |
| MySQL stored routine | `SELECT col INTO v_col FROM t` | Variable assignment; row count must be handled carefully |

Always check the **language context and DBMS** before concluding that `SELECT INTO` reads one row into a variable.

## 13. Oracle PL/SQL: SELECT INTO Requires Exactly One Row

In **Oracle PL/SQL**, standard `SELECT ... INTO ... FROM ...` uses **exact fetch** semantics: there must be **exact one row**.

Unlike non-STRICT PostgreSQL, Oracle **never silently picks the first row when multiple rows match**.

### 13.1. Equivalent Oracle Example

Assuming an `app_users_demo` table with matching business data and Oracle column types has been created:

```sql
DECLARE
    v_user_id app_users_demo.user_id%TYPE;
    v_name app_users_demo.display_name%TYPE;
BEGIN
    SELECT u.user_id, u.display_name
    INTO v_user_id, v_name
    FROM app_users_demo u
    WHERE u.tenant_id = 1
      AND u.email = 'binh@example.com';

    DBMS_OUTPUT.PUT_LINE(
        'id=' || v_user_id || ', name=' || v_name
    );
END;
/
```

For `binh@example.com`, there is one row (`102/Binh`), so it succeeds.

**Do not execute the PostgreSQL DDL from Section 2 verbatim on Oracle assuming identical syntax**: this section assumes the schema was created using Oracle types and rules.

### 13.2. Zero Rows: NO_DATA_FOUND

```sql
DECLARE
    v_user_id NUMBER;
BEGIN
    SELECT u.user_id
    INTO v_user_id
    FROM app_users_demo u
    WHERE u.tenant_id = 1
      AND u.email = 'khongco@example.com';

EXCEPTION
    WHEN NO_DATA_FOUND THEN
        DBMS_OUTPUT.PUT_LINE('User not found');
END;
/
```

In Oracle PL/SQL, `NO_DATA_FOUND` is raised whenever an exact-fetch `SELECT INTO` returns zero rows.

### 13.3. Multiple Rows: TOO_MANY_ROWS

```sql
DECLARE
    v_user_id NUMBER;
BEGIN
    SELECT u.user_id
    INTO v_user_id
    FROM app_users_demo u
    WHERE u.tenant_id = 1
      AND u.email = 'chung@example.com';

EXCEPTION
    WHEN TOO_MANY_ROWS THEN
        DBMS_OUTPUT.PUT_LINE('Email matched multiple users');
END;
/
```

Rows 103 and 104 trigger `TOO_MANY_ROWS`. When this error occurs, never treat the target variable as a confirmed valid result.

### 13.4. SELECT INTO with COUNT in Oracle

```sql
SELECT COUNT(*)
INTO v_count
FROM app_users_demo
WHERE tenant_id = 1
  AND email = 'khongco@example.com';
```

returns one row with `v_count = 0`; **it does not raise `NO_DATA_FOUND`**. This matches PostgreSQL's aggregation rule, even though procedural syntax and exception handling differ.

### 13.5. Intentionally Selecting One Row in Oracle

If the intent is “pick the latest user” rather than “enforce uniqueness”, use an `ORDER BY` query with row limiting supported by your Oracle version. For example, on Oracle 12c+:

```sql
SELECT u.user_id, u.display_name
INTO v_user_id, v_name
FROM app_users_demo u
WHERE u.tenant_id = 1
  AND u.email = 'chung@example.com'
ORDER BY u.created_at DESC, u.user_id DESC
FETCH FIRST 1 ROW ONLY;
```

On the sample data, this picks **104/Dung**. Limiting to one row **changes the business contract**—it is not a fix for `TOO_MANY_ROWS` if email is supposed to be unique.

## 14. SQL Server T-SQL: Variable Assignment with SELECT @variable =

SQL Server does not use PL/pgSQL-style `INTO v_variable` for local variables. Instead:

```sql
DECLARE @user_id INT;
DECLARE @user_name NVARCHAR(200);

SELECT
    @user_id = user_id,
    @user_name = display_name
FROM dbo.app_users_demo
WHERE tenant_id = 1
  AND email = 'binh@example.com';

SELECT @user_id AS user_id, @user_name AS user_name;
```

On equivalent sample data, this assigns **102/Binh**.

### 14.1. Zero Rows: Variable Retains Its Prior Value

In T-SQL, `SELECT @v = column FROM table WHERE ...` when **zero rows match** normally **performs no assignment**. The variable keeps whatever value it already held.

```sql
DECLARE @user_id INT = -1;

SELECT @user_id = user_id
FROM dbo.app_users_demo
WHERE tenant_id = 1
  AND email = 'khongco@example.com';

SELECT @user_id AS user_id;
-- -1
```

This **differs from non-STRICT PostgreSQL PL/pgSQL**, where zero rows reset the target variables to `NULL`.

Never treat the variable's remaining value as proof a row was found. For instance, if a variable still holds an ID from an earlier step, a zero-row lookup could cause the code to **accidentally reuse the old ID**.

### 14.2. Multiple Rows: Assigned Repeatedly, Retaining the Last Value

```sql
DECLARE @user_id INT = -1;

SELECT @user_id = user_id
FROM dbo.app_users_demo
WHERE tenant_id = 1
  AND email = 'chung@example.com';

SELECT @user_id AS selected_user_id;
```

Rows 103 and 104 both match. This assignment style can assign the variable multiple times as rows are processed, and the final value depends on execution order; **do not assume a guaranteed order** without explicit selection criteria. SQL Server **does not raise `TOO_MANY_ROWS` by default** on `SELECT @v = col FROM ...`.

Therefore, never use this form to enforce “must match exactly one user” without checking row counts.

### 14.3. @@ROWCOUNT Immediately After SELECT Assignment

SQL Server provides `@@ROWCOUNT` to retrieve the row count processed by the preceding statement:

```sql
DECLARE @user_id INT = -1;
DECLARE @matched_rows INT;

SELECT @user_id = user_id
FROM dbo.app_users_demo
WHERE tenant_id = 1
  AND email = 'chung@example.com';

SET @matched_rows = @@ROWCOUNT;

SELECT
    @matched_rows AS matched_rows,
    @user_id AS assigned_id;
```

On equivalent data, `@matched_rows = 2`. `@user_id` must not be used to decide which user is right.

**Read `@@ROWCOUNT` immediately after the target SELECT.** Subsequent T-SQL statements overwrite it; reading it after another SELECT or SET will no longer reflect the original lookup.

### 14.4. SET @v = (scalar subquery) Has Different Semantics

In T-SQL:

```sql
DECLARE @user_id INT = -1;

SET @user_id = (
    SELECT user_id
    FROM dbo.app_users_demo
    WHERE tenant_id = 1
      AND email = 'binh@example.com'
);
```

The subquery acts as a **scalar subquery**:

- **One row, one column:** assigns the value.
- **Zero rows:** the scalar subquery evaluates to `NULL`, setting `@user_id` to `NULL`.
- **Multiple rows:** SQL Server raises an error (**“Subquery returned more than 1 value”**), rather than silently keeping the last row like `SELECT @v = col FROM ...`.

Comparison:

| T-SQL | 0 rows | Multiple rows |
|---|---|---|
| `SELECT @v = col FROM t WHERE ...` | Retains old value | May assign multiple times; final value unreliable without deterministic ordering |
| `SET @v = (SELECT col FROM t WHERE ...)` | Assigns `NULL` | Raises scalar subquery error |

Choose the syntax based on your **row-count contract**, not merely habit between `SET` and `SELECT`.

### 14.5. TOP (1) + ORDER BY When Intentionally Picking Latest

```sql
DECLARE @user_id INT;

SELECT TOP (1)
    @user_id = user_id
FROM dbo.app_users_demo
WHERE tenant_id = 1
  AND email = 'chung@example.com'
ORDER BY created_at DESC, user_id DESC;

SELECT @user_id AS latest_user_id;
-- 104 on equivalent sample data
```

**`TOP (1)` is not a uniqueness check**; it enforces a single-row selection rule. Like `LIMIT 1` in PostgreSQL, deterministic ordering is needed for “latest”.

### 14.6. An Explicit 0 / 1 / Many Pattern

In a T-SQL procedure, you can branch on `@@ROWCOUNT` immediately after SELECT. Conceptual example:

```sql
DECLARE @user_id INT = NULL;
DECLARE @row_count INT;

SELECT @user_id = user_id
FROM dbo.app_users_demo
WHERE tenant_id = 1
  AND email = 'chung@example.com';

SET @row_count = @@ROWCOUNT;

IF @row_count = 0
BEGIN
    PRINT 'NOT_FOUND';
END
ELSE IF @row_count > 1
BEGIN
    PRINT 'AMBIGUOUS';
END
ELSE
BEGIN
    PRINT 'FOUND';
END;
```

This **interprets the observed row count**; it does not replace a uniqueness constraint when concurrent transactions modify data. If `@row_count > 1`, do not proceed using the assigned `@user_id`.

## 15. MySQL Stored Routines: SELECT ... INTO Variables and Row Counts

MySQL supports `SELECT ... INTO variable` inside stored procedures/functions and can also assign **session variables** like `@name`. This section focuses on **local variables in stored procedures**.

### 15.1. Assigning Variables in a Stored Procedure

Assuming an equivalent `app_users_demo` table with the same data in MySQL:

```sql
-- MySQL: example inside a stored procedure.
SELECT u.display_name
INTO v_name
FROM app_users_demo AS u
WHERE u.tenant_id = p_tenant_id
  AND u.email = p_email;
```

In MySQL, such a query expects **one source row**:

| Row Count | Typical MySQL `SELECT ... INTO` Behavior |
|---:|---|
| 0 | **No data** warning/condition (typically code 1329, SQLSTATE `02000`); **target variable retains its old value** |
| 1 | Assigns the value to the variable |
| 2+ | **Result consisted of more than one row** error (typically code 1172) |

In particular, **zero rows keeping the prior variable value** differs from non-STRICT PostgreSQL PL/pgSQL. If a variable held a value from an earlier lookup, guard against accidentally reusing stale data.

### 15.2. Procedure Handling NOT FOUND

In a MySQL client supporting `DELIMITER`, you can create a procedure:

```sql
DELIMITER //

CREATE PROCEDURE find_user_name_mysql(
    IN p_tenant_id INT,
    IN p_email VARCHAR(255),
    OUT p_name VARCHAR(255),
    OUT p_status VARCHAR(20)
)
BEGIN
    DECLARE v_no_data BOOLEAN DEFAULT FALSE;
    DECLARE CONTINUE HANDLER FOR NOT FOUND
        SET v_no_data = TRUE;

    SET p_name = NULL;
    SET p_status = 'FOUND';

    SELECT u.display_name
    INTO p_name
    FROM app_users_demo AS u
    WHERE u.tenant_id = p_tenant_id
      AND u.email = p_email;

    IF v_no_data THEN
        SET p_status = 'NOT_FOUND';
    END IF;
END//

DELIMITER ;
```

`DELIMITER` is a helper command in many MySQL clients to separate `CREATE PROCEDURE` statements containing internal `;` semicolons—**not a standard SQL keyword** accepted by every API.

When zero rows match, the `NOT FOUND` handler sets `v_no_data = TRUE`; because `p_name = NULL` was initialized upfront, no stale name lingers. When exactly one row matches, `p_status` stays `FOUND` and `p_name` receives the name (which may be `NULL` from the source column).

If multiple rows match, MySQL raises a multi-row error. The `NOT FOUND` handler **does not catch** that error, so the procedure never silently picks one row.

### 15.3. Handling TOO_MANY_ROWS in MySQL

If business logic needs to convert a multi-row error into a dedicated status, you can declare a handler for the error code, provided **handler scope, transactions, and messages** are designed cleanly. For example:

```sql
-- Placed in the declaration section of a MySQL BEGIN ... END block.
DECLARE v_too_many BOOLEAN DEFAULT FALSE;
DECLARE CONTINUE HANDLER FOR 1172
    SET v_too_many = TRUE;
```

After `SELECT ... INTO`, check `v_too_many` and **do not trust the target variable's contents** if an error fired. In real systems, letting the error propagate and abort the operation is often safer.

**Never turn every error into `NULL`.** Error 1172 may signal a non-unique lookup key that must be fixed in data or schema.

### 15.4. Session Variables vs. Local Variables

MySQL supports:

```sql
SELECT display_name
INTO @latest_name
FROM app_users_demo
WHERE user_id = 101;
```

`@latest_name` is a **session variable**, whose lifetime and scope differ from `DECLARE v_name ...` local variables inside stored routines. Never rely on session variables per request across a connection pool without strictly managing session state and connection reuse.

### 15.5. LIMIT 1 and ORDER BY in MySQL

When business logic explicitly wants the newest record:

```sql
SELECT u.user_id, u.display_name
INTO v_user_id, v_name
FROM app_users_demo AS u
WHERE u.tenant_id = 1
  AND u.email = 'chung@example.com'
ORDER BY u.created_at DESC, u.user_id DESC
LIMIT 1;
```

This selects **104/Dung** on equivalent data. Again, `LIMIT 1` is an **intentional single-row choice among many**, not a uniqueness check.

## 16. SQLite and the Application Layer: Without Equivalent Stored Procedures

SQLite does not provide an in-database stored procedure language with `DECLARE`, `BEGIN ... END`, and `SELECT INTO local_variable` like PL/pgSQL, PL/SQL, or T-SQL. Therefore, do not translate:

```sql
SELECT display_name INTO v_name
FROM app_users_demo
WHERE ...;
```

directly to SQLite expecting a procedural variable to be assigned.

### 16.1. Returning a Result Set to the Application

In SQLite, applications normally run:

```sql
SELECT user_id, display_name
FROM app_users_demo
WHERE tenant_id = ?
  AND email = ?;
```

and inspect the cursor/rows:

- Zero rows: handle `NOT_FOUND`.
- One row: read column values (including `NULL`).
- A second row: handle `AMBIGUOUS` if uniqueness is required.

This is the exact same **row-count** problem, simply handled at the **application/driver layer**.

### 16.2. Limiting to Two Rows to Check Uniqueness

If you only need to distinguish **0, 1, or at least 2 rows**, many applications write:

```sql
SELECT user_id, display_name
FROM app_users_demo
WHERE tenant_id = ?
  AND email = ?
LIMIT 2;
```

and read at most two rows:

| Rows Returned | Conclusion |
|---:|---|
| 0 | None found |
| 1 | Exactly one within the query snapshot/filter |
| 2 | At least two; no need to scan the entire set to detect a violation |

The intent of `LIMIT 2` here **differs from `LIMIT 1`**. It preserves **duplicate detection** without counting every duplicate. Still, if you need the exact duplicate count or a report of all conflicting rows, run a full query.

## 17. JDBC: Checking Row Counts When Reading a ResultSet

A Java application issuing raw SQL must also enforce a cardinality contract, even without stored functions. JDBC example using `PreparedStatement`:

```java
String sql = """
    SELECT user_id, display_name
    FROM app_users_demo
    WHERE tenant_id = ?
      AND email = ?
    ORDER BY user_id
    LIMIT 2
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setInt(1, tenantId);
    ps.setString(2, email);

    try (ResultSet rs = ps.executeQuery()) {
        if (!rs.next()) {
            throw new NoSuchElementException("User not found");
        }

        int userId = rs.getInt("user_id");
        String displayName = rs.getString("display_name");

        if (rs.next()) {
            throw new IllegalStateException("Multiple matching users");
        }

        // Exactly one row found here.
        // displayName may still be null because the column allows SQL NULL.
    }
}
```

This is an **illustrative snippet inside a method where `connection`, `tenantId`, and `email` are already defined**. Classes like `PreparedStatement`, `ResultSet`, and `NoSuchElementException` require imports; this is not a complete Java class.

Explanation:

1. The first `rs.next()` returns `false` on **0 rows**.
2. If a first row exists, read ID and name.
3. The second `rs.next()` detects **at least two rows**.
4. If no second row exists, exactly one row is confirmed for the query.
5. `getString("display_name")` may return **`null`** due to SQL `NULL`, which is distinct from the first `rs.next()` returning `false`.

**Note:** ORMs and repository libraries often expose `findOne`, `single`, or `optional` APIs whose behavior on multiple rows, zero rows, and `NULL` varies by library. Never assume they behave identically to PostgreSQL `SELECT INTO STRICT` without checking their API contracts.

## 18. Uniqueness Should Be Protected by Constraints

If a business rule states:

> “Within each tenant, a normalized email uniquely identifies one user.”

then putting `SELECT INTO STRICT` in a function is only a **read-time check**—it does not prevent the system from **writing duplicates**.

### 18.1. UNIQUE on the Composite Key

With clean data, an appropriate design is:

```sql
ALTER TABLE app_users_demo
ADD CONSTRAINT uq_users_tenant_email
UNIQUE (tenant_id, email);
```

On the **current sample data**, however, this command **fails** because rows `103` and `104` share `(1, 'chung@example.com')`. We intentionally kept that duplicate for practice.

Before adding a constraint to real data:

1. Confirm email is genuinely a unique key.
2. Define normalization rules for case, whitespace, and collation.
3. Triage duplicates to merge or fix via a business workflow.
4. Check foreign keys and referencing systems.
5. Add the constraint and verify concurrent write handling.

Never delete row 104 blindly just to make `UNIQUE` succeed before verifying whether it is a distinct valid account.

### 18.2. Email Is Not Always a Perfect Identifier

Emails can:

- Change over time.
- Be shared.
- Depend on system-specific normalization rules.
- Be case-sensitive or case-insensitive in applications.
- Be verified or unverified.

When a system already has `user_id` as its primary key, APIs should look up by **ID** rather than email once the true identity is known. Email can serve as a search filter returning multiple candidates rather than necessarily a unique key.

### 18.3. Never Mix Tenants

In our dataset:

```text
tenant 1, an@example.com -> user 101
tenant 2, an@example.com -> user 105
```

A filter:

```sql
WHERE email = 'an@example.com'
```

returns **two rows**, even though the email is unique **within each tenant**. If the identity key is `(tenant_id, email)`, queries must include **both components**.

In multi-tenant applications, omitting the tenant filter does not merely cause `TOO_MANY_ROWS`—it can also cause **cross-tenant data leaks**. Enforce access control, validate tenant from authenticated context, and back it with proper constraints.

## 19. Effects of Concurrency and Transactions

A `SELECT INTO STRICT` checks row count **against the query and data state observed at execution time**. It is not a promise that the row count stays unchanged forever.

### 19.1. Two Separate SELECTs Can Observe Different States

Suppose transaction A executes:

```sql
SELECT COUNT(*)
FROM app_users_demo
WHERE tenant_id = 1
  AND email = 'binh@example.com';
-- 1
```

Between that count and a subsequent lookup, transaction B could insert a duplicate email if the database lacks a uniqueness constraint. Under an isolation level like PostgreSQL `READ COMMITTED`, two SELECT statements can see **different snapshots**.

Therefore:

```text
COUNT(*) = 1
  -> pause
  -> SELECT INTO
```

does not guarantee the second SELECT still sees only one row. When requiring exactly one row, check in the same statement (e.g., `STRICT`) and enforce uniqueness constraints to protect long-term invariants.

### 19.2. SELECT INTO Does Not Lock Business Records

The statement:

```sql
SELECT u.points
INTO STRICT v_points
FROM app_users_demo AS u
WHERE u.user_id = 101;
```

reads a value inside PL/pgSQL, yet **does not lock the row across subsequent calculations**. If you must read and update based on unchanged state, use a transaction with row locking:

```sql
SELECT u.points
INTO STRICT v_points
FROM app_users_demo AS u
WHERE u.user_id = 101
FOR UPDATE;
```

In PostgreSQL, `FOR UPDATE` acquires a row lock and requires proper transaction management. If the business operation is simply adding points:

```sql
UPDATE app_users_demo
SET points = points + 10
WHERE user_id = 101;
```

a single atomic `UPDATE` is simpler and safer under concurrency than **reading points into a variable, adding in application code, and writing back an absolute value**.

### 19.3. FOR UPDATE Does Not Block Inserting New Duplicate Rows

Locking an existing row does not mean “no one can insert another user with the same email” across all isolation levels and DBMSs. Locking an existing row is not equivalent to a **`UNIQUE(tenant_id, email)`** constraint for new inserts.

Therefore:

- **`INTO STRICT`**: enforces exactly one row at read time.
- **`UNIQUE`/`PRIMARY KEY`**: prevents duplicate data at write time.
- **Transactions/isolation/locking**: coordinate multi-step state-dependent operations.
- **Business contract**: defines whether “not found” and “duplicate” are errors.

These four layers complement one another; none fully replaces the rest.

### 19.4. When SELECT INTO Drives Destructive Operations

Suppose a function reads `user_id` and deletes all data for that user. Picking the wrong row due to a duplicate email can be catastrophic. A safe workflow must:

1. Verify the full identifying key (tenant + ID or protected business key).
2. Reject multiple rows when uniqueness is required.
3. Verify caller permissions and authenticated context.
4. Use transactions and tight update/delete predicates.
5. Inspect affected row counts and actual outcomes.
6. Write audit logs and follow retention/recovery policies.

Never use `LIMIT 1` to “pick some matching user” before deletes, payments, or privilege changes.

## 20. Strategy Selection Matrix by Requirement

| Business Requirement | PostgreSQL PL/pgSQL | Key Reminder |
|---|---|---|
| User may be absent; at most one if present | `SELECT ... INTO ...; IF FOUND THEN ...` | Check `FOUND` right after SELECT |
| Strictly requires one user | `SELECT ... INTO STRICT ...` | Catch `NO_DATA_FOUND` / `TOO_MANY_ROWS` if needed |
| Only need to check if at least one exists | `PERFORM 1 FROM ...; IF FOUND ...` or `SELECT EXISTS(...) INTO v_bool` | Does not guarantee uniqueness |
| Need total count of matching users | `SELECT COUNT(*) INTO v_count ...` | COUNT without GROUP BY returns one row even when 0 |
| Need the latest user among several | `ORDER BY created_at DESC, user_id DESC LIMIT 1` | Intentional cap, not a duplicate check |
| Need all matching users | Return a result set, `FOR ... IN SELECT`, or `RETURN QUERY` | Do not cram multiple rows into a scalar variable |
| Need multiple attributes of one user | `INTO STRICT v_id, v_name` or `%ROWTYPE`/`RECORD` | Match column types and order |
| Need long-term duplicate prevention | `UNIQUE(tenant_id, email)` after verifying rules | Read checks do not replace write constraints |
| Need state-dependent updates | Transactions, locking, or atomic UPDATE | Avoid read-modify-write races |

### 20.1. When Returning Multiple Rows Is Correct

A reporting function like “list all ACTIVE users in a tenant” **is supposed to return multiple rows**. Never force that query into `SELECT INTO STRICT` with scalar variables. In PostgreSQL PL/pgSQL, use `RETURN QUERY` in a set-returning function:

```sql
CREATE OR REPLACE FUNCTION active_users_for_tenant(
    p_tenant_id INTEGER
)
RETURNS TABLE (
    result_user_id INTEGER,
    result_name TEXT
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    SELECT u.user_id, u.display_name
    FROM app_users_demo AS u
    WHERE u.tenant_id = p_tenant_id
      AND u.status = 'ACTIVE'
    ORDER BY u.user_id;
END;
$$;
```

```sql
SELECT * FROM active_users_for_tenant(1);
```

Result has **4 users**: **101, 102, 103, 107**. Multiple rows here are **not an error**, because the function's contract is returning a **result table**.

### 20.2. Returning a Single Value Does Not Mean the Underlying Query Scanned One Row

A `RETURNS INTEGER` function can count users with `COUNT(*)`; the underlying table scan may read thousands of users, yet the aggregate expression produces one row containing the count. Conversely, a `RETURNS TEXT` function running `SELECT name INTO ...` may hit multiple users if `WHERE` is underspecified.

When designing routines, separate:

- **Underlying rows scanned**.
- **Rows produced by the SELECT at SQL level**.
- **Target variables receiving results**.
- **Final return shape of the function/procedure**.

## 21. Common Mistakes

### Mistake 1 — Assuming PostgreSQL SELECT INTO Errors by Default on Two Rows

Without `STRICT`, PostgreSQL picks whichever row arrives first. To enforce exactly one row, use `STRICT` and proper constraints.

### Mistake 2 — Treating a NULL Variable Value as Not Found

User 106 exists with `display_name = NULL`. The query returns one row and `FOUND = TRUE`. Separate “row does not exist” from “column value is NULL”.

### Mistake 3 — Not Saving FOUND Immediately After SELECT

An intervening `PERFORM` or DML statement overwrites `FOUND`. Save `v_lookup_found := FOUND` right after the lookup.

### Mistake 4 — Using FOUND to Assert Only One Row Matched

`FOUND = TRUE` for both 1 and 2+ rows in non-STRICT `SELECT INTO`. It only indicates at least one row was fetched.

### Mistake 5 — Adding LIMIT 1 to STRICT to “Silence Duplicate Errors”

`LIMIT 1` hides evidence of multiple matching rows. If uniqueness is required, preserve real cardinality checks and fix the data or keys.

### Mistake 6 — Using ORDER BY Without a Tie-Breaker

“Latest” by `created_at` can tie. Add a unique tie-breaker such as `user_id DESC` when rules allow.

### Mistake 7 — Thinking COUNT(*) on an Empty Set Raises NO_DATA_FOUND

`COUNT(*)` without `GROUP BY` returns one row with 0, so `STRICT` sees one row. Check `v_count = 0`.

### Mistake 8 — Thinking GROUP BY Also Always Returns One Row

With no matching groups, `GROUP BY` returns 0 rows; with multiple statuses, it returns multiple rows. Check the cardinality of the **final query**, not just the presence of `COUNT`.

### Mistake 9 — Swapping SELECT Expression and INTO Variable Order

`SELECT user_id, status INTO v_status, v_user_id` causes type errors or silently swaps values. Align positions and use clear names.

### Mistake 10 — Confusing Table-Creating SQL SELECT INTO with Variable PL/pgSQL SELECT INTO

In PostgreSQL outside PL/pgSQL, `SELECT ... INTO new_table` creates a table. Inside PL/pgSQL, `INTO v_variable` assigns variables. Use `CREATE TABLE ... AS SELECT` to create tables inside workflows.

### Mistake 11 — Porting Non-STRICT PostgreSQL to Oracle Without Adjusting Semantics

Oracle PL/SQL `SELECT INTO` uses exact fetch and raises `NO_DATA_FOUND` or `TOO_MANY_ROWS`; it does not silently pick the first row like non-STRICT PL/pgSQL.

### Mistake 12 — Thinking SQL Server SELECT @v = col FROM Assigns NULL on Zero Rows

It normally **retains the prior value**. `SET @v = (scalar subquery)` assigns `NULL` when the subquery returns zero rows.

### Mistake 13 — Thinking SQL Server SELECT @v = col FROM Errors on Multiple Rows

The variable may be assigned multiple times, and the final value must not be relied upon without a selection rule. Check `@@ROWCOUNT` or use a scalar subquery/constraint as needed.

### Mistake 14 — Reading @@ROWCOUNT Too Late

In SQL Server, subsequent statements overwrite `@@ROWCOUNT`. Capture it immediately after the SELECT being checked.

### Mistake 15 — Reusing Stale Variables After Zero-Row MySQL SELECT INTO

MySQL can leave variables untouched on zero rows while raising a `No data` condition. Use handlers or explicit checks, and initialize variables before each lookup.

### Mistake 16 — Catching All Exceptions and Returning NULL

Duplicate errors, permission errors, connection failures, and type errors all get disguised as “user does not exist”. Catch only narrow expected cases and let unexpected errors surface.

### Mistake 17 — Counting First and Looking Up Later Ignoring Concurrency

Two `SELECT` statements can observe different states under concurrent transactions. Uniqueness constraints and proper transaction/locking strategies are required for consistency.

### Mistake 18 — Filtering by Email Alone and Forgetting Tenant

`an@example.com` exists in tenants 1 and 2. Omitting `tenant_id` produces ambiguity and risks cross-tenant data leaks.

### Mistake 19 — Thinking SELECT INTO STRICT Prevents Writing Duplicates

`STRICT` only checks at read time; it is not a write constraint. Use `UNIQUE`/`PRIMARY KEY` for long-term protection.

### Mistake 20 — Using LIMIT 1 Before Deletions or Sensitive Privilege Changes

If a lookup key is non-unique, picking an arbitrary user before a destructive action can hit the wrong person. Validate unique keys and reject ambiguous data.

### Mistake 21 — Using a Scalar Variable to “Hold a List”

If you need all ACTIVE users, design a set-returning function or loop; `SELECT INTO` scalar variables fits single-row semantics.

### Mistake 22 — Confusing NULL from MAX/SUM with Zero Result Rows

Aggregates over an empty set return one row with `NULL` (except `COUNT` returning 0). Distinguish **number of result rows** from **values inside the row**.

## 22. Practice Exercises with Solutions

Exercises default to the 7-row `app_users_demo` table from Section 2. Each exercise is independent; `DO`/function snippets target PostgreSQL unless another DBMS is stated. You do not need to modify the source table to practice repeatedly.

### Exercise 1 — Fetching One User by Primary Key

Write a PL/pgSQL block retrieving `display_name` and `points` for `user_id = 101`:

```sql
DO $$
DECLARE
    v_name TEXT;
    v_points INTEGER;
BEGIN
    SELECT display_name, points
    INTO STRICT v_name, v_points
    FROM app_users_demo
    WHERE user_id = 101;

    RAISE NOTICE 'name=%, points=%', v_name, v_points;
END
$$;
```

**Answer:** `An` and `120`; no exception because exactly one row matches.

### Exercise 2 — Non-STRICT, Not Found

A variable `v_id INTEGER := -1` runs:

```sql
SELECT user_id INTO v_id
FROM app_users_demo
WHERE user_id = 999;
```

After SELECT, what is `v_id` in PL/pgSQL?

**Answer:** `NULL`, not `-1`. `FOUND = FALSE`.

### Exercise 3 — Non-STRICT, Multiple Rows

```sql
SELECT user_id INTO v_id
FROM app_users_demo
WHERE tenant_id = 1
  AND email = 'chung@example.com';
```

**Answer:** A non-`STRICT` statement does not raise an error; it can assign **103 or 104** depending on whichever row comes first in execution. Never assume 103 is guaranteed without an explicit `ORDER BY`.

### Exercise 4 — STRICT, Not Found

```sql
SELECT user_id INTO STRICT v_id
FROM app_users_demo
WHERE user_id = 999;
```

**Answer:** `NO_DATA_FOUND`. Catch it or let it propagate per contract.

### Exercise 5 — STRICT, Multiple Rows

```sql
SELECT user_id INTO STRICT v_id
FROM app_users_demo
WHERE tenant_id = 1
  AND email = 'chung@example.com';
```

**Answer:** `TOO_MANY_ROWS` due to IDs 103 and 104.

### Exercise 6 — FOUND and a NULL Name

```sql
SELECT display_name INTO v_name
FROM app_users_demo
WHERE user_id = 106;
```

**Answer:** `FOUND = TRUE`, `v_name = NULL`. Do not confuse with zero rows.

### Exercise 7 — FOUND Overwritten

The first statement looks up user 999, then `PERFORM 1 FROM app_users_demo WHERE user_id = 101` runs, and finally `FOUND` is checked. Which query does it reflect?

**Answer:** It reflects the most recent `PERFORM`. Save `v_lookup_found := FOUND` immediately after looking up user 999 if you need that result.

### Exercise 8 — Fetching the Latest Record

Select the newest user in tenant 1 with email `chung@example.com`:

```sql
SELECT user_id, display_name
INTO v_id, v_name
FROM app_users_demo
WHERE tenant_id = 1
  AND email = 'chung@example.com'
ORDER BY created_at DESC, user_id DESC
LIMIT 1;
```

**Answer:** **104/Dung**. This picks the newest row; it does not prove email uniqueness.

### Exercise 9 — Why Doesn't STRICT + LIMIT 1 Report Duplicates?

Take Exercise 5 and add `ORDER BY ... LIMIT 1`.

**Answer:** Input to `STRICT` is now capped at one row. `TOO_MANY_ROWS` will not fire even though the base filter matches two users; `STRICT` can still raise `NO_DATA_FOUND` when zero rows match.

### Exercise 10 — COUNT(*) for Nonexistent Email

```sql
SELECT COUNT(*) INTO STRICT v_count
FROM app_users_demo
WHERE tenant_id = 1
  AND email = 'khongco@example.com';
```

**Answer:** `v_count = 0`, `FOUND = TRUE`, and no `NO_DATA_FOUND`, because an ungrouped aggregate always returns one row.

### Exercise 11 — COUNT(*) for Duplicate Email

```sql
SELECT COUNT(*) INTO v_count
FROM app_users_demo
WHERE tenant_id = 1
  AND email = 'chung@example.com';
```

**Answer:** `v_count = 2`. Check `v_count > 1` to classify ambiguity; do not use `FOUND` from the count to infer user count.

### Exercise 12 — GROUP BY Alters Cardinality

```sql
SELECT status, COUNT(*)
FROM app_users_demo
WHERE tenant_id = 1
GROUP BY status;
```

**Answer:** **3 rows** for ACTIVE (4), INACTIVE (1), SUSPENDED (1). Using `INTO STRICT` with two variables will raise `TOO_MANY_ROWS`.

### Exercise 13 — PERFORM and EXISTS

In PostgreSQL, write a check testing whether user 102 exists without fetching their name.

```sql
PERFORM 1
FROM app_users_demo
WHERE user_id = 102;

IF FOUND THEN
    RAISE NOTICE 'exists';
END IF;
```

**Answer:** Prints `exists`. You can also use `SELECT EXISTS(SELECT 1 ... ) INTO v_exists` and check `v_exists`, not the outer SELECT's `FOUND`.

### Exercise 14 — Ambiguous Parameter and Column Names

Inside a function whose parameter `user_id` shares the table column's name, why is `WHERE user_id = user_id` dangerous?

**Answer:** Depending on context, it may compare the column to itself or trigger an ambiguous-name error rather than matching the parameter. Name the parameter `p_user_id` and write `u.user_id = p_user_id`.

### Exercise 15 — %ROWTYPE

Declare a variable holding the full row for user 101:

```sql
DECLARE
    v_user app_users_demo%ROWTYPE;
BEGIN
    SELECT u.* INTO STRICT v_user
    FROM app_users_demo AS u
    WHERE u.user_id = 101;

    RAISE NOTICE '%', v_user.display_name;
END;
```

**Answer:** Prints `An`. `%ROWTYPE` binds the variable's structure to the table; `STRICT` enforces row count.

### Exercise 16 — Oracle SELECT INTO with Zero Rows

Oracle PL/SQL runs `SELECT user_id INTO v_id ... WHERE user_id = 999`. What happens?

**Answer:** Raises `NO_DATA_FOUND`, rather than assigning `NULL` and continuing like non-STRICT PL/pgSQL.

### Exercise 17 — Oracle SELECT INTO with Multiple Rows

Oracle PL/SQL queries tenant 1 / email `chung@example.com` with `SELECT ... INTO v_id`.

**Answer:** `TOO_MANY_ROWS`. To pick “latest”, use `ORDER BY` with row limiting; never do that if email must be unique.

### Exercise 18 — SQL Server SELECT @v = col with Zero Rows

```sql
DECLARE @id INT = -1;
SELECT @id = user_id
FROM dbo.app_users_demo
WHERE user_id = 999;
```

**Answer:** `@id` normally **stays `-1`**. It is not automatically reset to `NULL`.

### Exercise 19 — SQL Server SET with Scalar Subquery

Compare:

```sql
DECLARE @id INT = -1;
SET @id = (
    SELECT user_id
    FROM dbo.app_users_demo
    WHERE user_id = 999
);
```

**Answer:** `@id = NULL` because the scalar subquery returns no rows. If the subquery returns two rows (103/104), SQL Server raises a multi-value error.

### Exercise 20 — @@ROWCOUNT

```sql
DECLARE @id INT;
DECLARE @n INT;

SELECT @id = user_id
FROM dbo.app_users_demo
WHERE tenant_id = 1
  AND email = 'chung@example.com';

SET @n = @@ROWCOUNT;
```

**Answer:** `@n = 2`. Do not use `@id` as a confirmed unique result. Read `@@ROWCOUNT` right after the target statement.

### Exercise 21 — MySQL Zero Rows

In a MySQL stored procedure, `v_name = 'old'`. Run `SELECT display_name INTO v_name ... WHERE user_id = 999`.

**Answer:** Zero rows raise a `No data` condition/warning and **typically preserve the old value `'old'`**. Use a handler or explicit check and avoid relying on stale variables.

### Exercise 22 — MySQL Multiple Rows

What happens with `SELECT user_id INTO v_id FROM app_users_demo WHERE tenant_id=1 AND email='chung@example.com'` inside a MySQL stored routine?

**Answer:** Raises a multi-row error (typically code 1172). It does not silently pick one of the two rows like non-STRICT PL/pgSQL.

### Exercise 23 — JDBC ResultSet

An application executes `SELECT user_id, display_name ... LIMIT 2`, then:

1. First `rs.next()` returns `false`.
2. First returns `true`, second returns `false`.
3. Both return `true`.

**Answer:** Respectively **0 rows**, **exactly one row**, and **at least two rows**. `display_name = NULL` does not cause `rs.next()` to return `false` when the row exists.

### Exercise 24 — Duplicate Email Across Tenants

How many rows does `WHERE email = 'an@example.com'` return?

**Answer:** **2 users** (101 in tenant 1, 105 in tenant 2). For tenant-scoped email identity, always include `tenant_id`.

### Exercise 25 — Cannot Add UNIQUE Immediately

Why would `ALTER TABLE ... UNIQUE (tenant_id, email)` fail on the sample table?

**Answer:** Rows **103 and 104** share `(1, 'chung@example.com')`. Verify business rules and clean up duplicates before adding the constraint—never delete a row arbitrarily.

### Exercise 26 — When Should a Set-Returning Function Be Used?

Requirement: “Return all ACTIVE users in tenant 1.” Should you use `SELECT INTO STRICT` into one variable or `RETURN QUERY`?

**Answer:** `RETURN QUERY` or a set-returning function because **4 rows** (101, 102, 103, 107) match. Multiple rows are the expected business result.

### Exercise 27 — Counting Then Fetching Inside a Transaction

Transaction A sees `COUNT(*) = 1` for an email, then Transaction B inserts another user with the same tenant/email before A executes `SELECT ... INTO`. Why was the initial count insufficient?

**Answer:** Two queries can observe different snapshots depending on isolation level and concurrency. Enforce checks inside the appropriate statement, back uniqueness with database constraints, and apply proper transaction design.

### Exercise 28 — Choosing a Strategy per Requirement

Match each requirement with the right tool:

1. Check only if at least one user exists.
2. Strictly require exactly one user.
3. Pick the newest user among multiple matches.
4. Return all ACTIVE users.
5. Count matching users.

**Answer:**

1. `EXISTS` or `PERFORM` + `FOUND`.
2. `SELECT INTO STRICT` with `NO_DATA_FOUND`/`TOO_MANY_ROWS` handling.
3. `ORDER BY` with a tie-breaker and `LIMIT 1`.
4. Set-returning function, `RETURN QUERY`, or a multi-row processing loop.
5. `COUNT(*)` and inspect the count value.

## 23. Quick Reference Table

| Question | PostgreSQL PL/pgSQL | Key Note |
|---|---|---|
| Assign one value to a variable | `SELECT col INTO v FROM t WHERE ...` | Non-STRICT picks a first row |
| Zero rows, non-STRICT | Target variables become `NULL` | `FOUND = FALSE` |
| Multiple rows, non-STRICT | Assigns a first row | No automatic error; order unguaranteed without `ORDER BY` |
| Strictly require one row | `SELECT ... INTO STRICT ...` | 0 → `NO_DATA_FOUND`, 2+ → `TOO_MANY_ROWS` |
| One row containing NULL | `FOUND = TRUE` | NULL column differs from zero rows |
| Check row existence | `FOUND` right after `SELECT INTO` or `PERFORM` | Does not guarantee uniqueness |
| Count source rows | `SELECT COUNT(*) INTO v_count ...` | Without GROUP BY: always one row; `v_count` may be 0 |
| Pick latest | `ORDER BY created_at DESC, id DESC LIMIT 1` | Different intent from uniqueness checking |
| Select multiple columns | `INTO v1, v2` or `%ROWTYPE`/`RECORD` | Order and types must match |
| Return multiple rows | `RETURN QUERY` / table-returning function | Do not force into scalar variable |
| Create table from PostgreSQL query | `CREATE TABLE x AS SELECT ...` | Distinct from PL/pgSQL `SELECT INTO variable` |
| Oracle PL/SQL SELECT INTO | Exact fetch | 0 → `NO_DATA_FOUND`, 2+ → `TOO_MANY_ROWS` |
| SQL Server `SELECT @v = col FROM` | 0 keeps old value; multiple rows may assign repeatedly | Check `@@ROWCOUNT` immediately afterward |
| SQL Server `SET @v = (SELECT ...)` | 0 sets `NULL`; 2+ raises scalar subquery error | Differs from `SELECT @v = col FROM` |
| MySQL stored routine `SELECT ... INTO` | 0: No data & retains old value; 2+: error 1172 | Use `NOT FOUND` handler if needed |
| SQLite | Read `ResultSet`/rows in application | No equivalent stored-procedure `SELECT INTO` |
| Enforce unique business key | `UNIQUE` or `PRIMARY KEY` | `STRICT` only validates reads |
| Concurrent data modifications | Appropriate transaction/isolation/locks/statements | Count-then-fetch is not atomic |

## Conclusion

**`SELECT INTO variable`** is a vital tool in SQL procedures and functions, provided you understand the **query's row-count contract**:

- **Non-STRICT PostgreSQL PL/pgSQL**: 0 rows → variables set to `NULL`; 1 row → assigned; multiple rows → picks one first row. Use `FOUND` to detect whether at least one row matched, keeping in mind `FOUND` does not detect duplicates.
- **PostgreSQL `INTO STRICT`**: requires **exactly one row**; raises `NO_DATA_FOUND` for 0 rows and `TOO_MANY_ROWS` for multiple rows. A row containing `NULL` is still one valid row in cardinality terms.
- **Oracle PL/SQL**: standard `SELECT INTO` enforces exact fetch; its row-count behavior matches the goal of `INTO STRICT`, using Oracle's syntax and exceptions.
- **SQL Server T-SQL**: uses `SELECT @v = col FROM ...` or `SET @v = (scalar subquery)`, with **different 0/multi-row semantics**; verify `@@ROWCOUNT` or scalar subquery behavior according to intent.
- **MySQL stored routines**: `SELECT ... INTO` requires one row; 0 rows raise `No data` and **do not clear prior variable values**, while multiple rows raise an error.
- **When business logic permits multiple rows**, use `ORDER BY ... LIMIT 1` to **intentionally pick one** by deterministic criteria, or design a set-returning function to return **all**. Never add `LIMIT 1` just to hide uniqueness violations.
- **When data must stay unique long-term**, enforce `UNIQUE`/`PRIMARY KEY` constraints. Read-time checks in functions and transactions do not replace write-time constraints.

The most important habit is to **decide upfront whether a query may return 0, 1, or multiple rows**, then choose the matching variable assignment, `FOUND` check, exception handling, or set-returning pattern. Once you separate **row count**, **`NULL` values**, **selection order**, and **DBMS-specific semantics**, your SQL procedures and functions become predictable, resilient, and immune to silent wrong-record bugs.
