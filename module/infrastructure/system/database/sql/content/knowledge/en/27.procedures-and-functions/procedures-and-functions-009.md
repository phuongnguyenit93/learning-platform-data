# Functions with Side Effects, Determinism, and Usage Limits

## 1. Context: An SQL Function Is Not Necessarily Just a Calculation

In the **Procedures and Functions** chapter, we frequently see calls like:

```sql
SELECT calculate_discount(200000, 0.10);
```

A function like this may simply accept inputs, compute a result, and return it. Yet there are also functions that read tables, read the current time, generate random numbers, increment sequences, write logs, or update data.

Two calls look quite similar:

```sql
SELECT calculate_discount(200000, 0.10);

SELECT mark_order_paid(101);
```

yet their nature is completely different:

- `calculate_discount` only computes from its inputs.
- `mark_order_paid` may **mutate order status**, insert an audit record, and depend on transaction behavior.

Failing to distinguish these leads SQL authors into common traps:

- Calling a data-writing function inside what looks like a read-only `SELECT`.
- Labeling a time-dependent function `IMMUTABLE` or `DETERMINISTIC`.
- Assuming the database calls a function exactly once per row.
- Building an index on an expression whose result depends on external state.
- Caching or reusing a stale result that is no longer valid.
- Generating duplicate log entries or duplicate notifications when a query is re-evaluated.
- Porting PostgreSQL function syntax and rules directly to SQL Server, Oracle, or MySQL despite different engine restrictions.

This lesson explains **side effects**, **determinism**, **volatility**, and **restrictions on where functions can be used**, with PostgreSQL hands-on examples and comparisons across other DBMSs.

**Core takeaway:** Functions with side effects, non-deterministic functions, table-reading functions, and functions disallowed in specific SQL contexts are related concepts, yet they are **not synonymous**.

---

## 2. Four Concepts to Distinguish Upfront

### 2.1. Pure Function

Ideally, in programming, a pure function has two properties:

1. Its result depends solely on the supplied input arguments.
2. Executing it produces no observable change to external state.

Conceptual example:

```text
multiply(5, 3) -> 15
multiply(5, 3) -> 15
```

A plain multiplication writes to no table, increments no counter, and reads no system clock.

### 2.2. Function with Side Effects

A side effect is an observable state mutation or external interaction beyond the return value, such as:

- `INSERT`, `UPDATE`, or `DELETE` on a table.
- Writing to a log/audit table.
- Calling `nextval` to consume a sequence value.
- Sending external notifications via an extension/mechanism if supported by the DBMS.
- Modifying session state or interacting with an out-of-transaction resource via special mechanisms.

For example, `mark_order_paid(101)` both returns `TRUE` and transitions order 101 from `NEW` to `PAID`.

### 2.3. Determinism

Ordinarily, a deterministic function produces **the same result given the same inputs under fixed conditions**.

Example:

```text
price_with_vat(100) -> 110
price_with_vat(100) -> 110
```

By contrast:

```sql
SELECT random();
```

can return different values even with zero parameters.

Still, always ask: **Which conditions are actually fixed?**

- If the function reads a table, its result can change when table rows change.
- If it reads the clock, its result can change with time despite identical arguments.
- If the result depends on time zone, collation, or session settings, “identical arguments” alone are not enough.
- If the function has side effects and reads state it mutated itself, consecutive calls can return different results.

Different DBMSs define and enforce determinism/volatility **differently**, so never apply labels by intuition alone.

### 2.4. Idempotence

An operation is idempotent if repeating it causes no further change to the **observable final state** after the first successful application:

\[
f(f(s))=f(s)
\]

under a state-transition model for state `s`.

Example:

```sql
UPDATE orders
SET status = 'PAID'
WHERE order_id = 101
  AND status = 'NEW';
```

The first run transitions `NEW → PAID`; the second run matches zero rows. Assuming no duplicate side effects are emitted elsewhere, the final business state is safe to repeat.

**Idempotent does not mean deterministic or pure.** An `UPDATE` can be idempotent with respect to final state while still **having a side effect** on its first execution.

---

## 3. Comparison Table: Which Category Does Each Function Belong To?

| Example | Reads external state? | Can mutate state? | Can return different values for same arguments? |
| --- | --- | --- | --- |
| `abs(-5)` | Negligible / none | No | No, per mathematical contract |
| `price * 1.10` with exact decimals | No | No | No, if calculation rules and types hold |
| Reading balance from a table | Yes | No | Yes, when the table changes |
| Reading current time | Yes, clock/transaction | Not directly | Yes, over time |
| `random()` | Yes, RNG source | May mutate internal generator state | Yes |
| `nextval(sequence)` | Yes | **Yes**, consumes sequence | Yes |
| Writing an audit log | Possibly | **Yes** | Depends on return value and state |
| `UPDATE ... RETURNING` | Yes | **Yes** | Depends on target data |
| Guarded `PAID` status setter | Yes | **Yes** | First and subsequent calls can return different values |

This table describes **runtime behavior**, not vendor-specific syntax keywords.

### 3.1. A Table-Reading Function Is Not Automatically IMMUTABLE

Example:

```sql
SELECT get_order_status(101);
```

There is no `INSERT` or `UPDATE` inside the body, yet if someone updates order 101, a later call returns the new status.

**Having no side effects is not enough to guarantee an immutable result.**

### 3.2. Returning the Same Value Does Not Guarantee No Side Effects

Imagine:

```text
increment_counter_and_return_true() -> TRUE
increment_counter_and_return_true() -> TRUE
```

Both calls return `TRUE`, yet the counter incremented twice. Never judge safety solely by the return value.

## 4. PostgreSQL Practice Dataset

The main examples use **PostgreSQL** and are intended for a test database.

### 4.1. Create the Orders Table

```sql
CREATE TABLE lesson_fn_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    amount NUMERIC(12, 2) NOT NULL
        CHECK (amount >= 0)
);

INSERT INTO lesson_fn_orders (
    order_id, customer_id, status, amount
)
VALUES
    (101, 1, 'NEW',       120.00),
    (102, 1, 'PAID',      200.00),
    (103, 2, 'NEW',        80.00),
    (104, 3, 'CANCELLED',  40.00);
```

Initial state:

| order_id | customer_id | status | amount |
| ---: | ---: | --- | ---: |
| 101 | 1 | NEW | 120 |
| 102 | 1 | PAID | 200 |
| 103 | 2 | NEW | 80 |
| 104 | 3 | CANCELLED | 40 |

### 4.2. Create the Audit Table

```sql
CREATE TABLE lesson_fn_audit (
    audit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
        DEFAULT clock_timestamp()
);
```

Each audit row records one event. `audit_id` is auto-generated, and `created_at` takes the database default timestamp.

**Practice note:** Data-modifying examples below use `BEGIN ... ROLLBACK` to avoid altering the baseline dataset. If you ran `COMMIT` in an earlier exercise, reset the data or adjust expected outputs accordingly.

---

## 5. Pure Function: An IMMUTABLE Example in PostgreSQL

Define a function computing the total after 10% VAT from an input parameter:

```sql
CREATE OR REPLACE FUNCTION lesson_price_with_vat(
    p_amount NUMERIC
)
RETURNS NUMERIC
LANGUAGE sql
IMMUTABLE
STRICT
AS $$
    SELECT ROUND(p_amount * 1.10, 2);
$$;
```

Usage:

```sql
SELECT
    lesson_price_with_vat(100.00) AS result_1,
    lesson_price_with_vat(100.00) AS result_2;
```

Result:

| result_1 | result_2 |
| ---: | ---: |
| 110.00 | 110.00 |

### 5.1. Why Does IMMUTABLE Fit Here?

Within the `NUMERIC` type and the defined formula:

- The function reads only its `p_amount` parameter.
- It queries no tables.
- It reads no current time.
- It calls no sequences or random functions.
- It depends on no session configuration variables for its formula.
- It mutates no data or external state.

For the same `NUMERIC` input, this computation always yields the same result.

### 5.2. What Is STRICT?

In PostgreSQL, `STRICT` (equivalent to `RETURNS NULL ON NULL INPUT`) declares that the function **returns NULL whenever any argument is NULL**, skipping body execution under that contract.

```sql
SELECT lesson_price_with_vat(NULL);
```

The result is `NULL`.

**STRICT does not mean IMMUTABLE.** A `STRICT` function can still be `VOLATILE` if it causes side effects for non-NULL arguments.

### 5.3. Watch Data Types

Here, the parameter and return type are `NUMERIC`. If replaced with binary floating-point numbers, rounding and representation behavior would require separate care.

“Deterministic” does not mean every numeric type represents every decimal fraction exactly; it means identical inputs consistently produce the contractually defined output.

## 6. Table-Reading Functions: STABLE Is the Better Choice

Define a function reading an order's status:

```sql
CREATE OR REPLACE FUNCTION lesson_get_order_status(
    p_order_id INTEGER
)
RETURNS TEXT
LANGUAGE sql
STABLE
AS $$
    SELECT o.status
    FROM lesson_fn_orders AS o
    WHERE o.order_id = p_order_id;
$$;
```

Query:

```sql
SELECT
    lesson_get_order_status(101) AS order_status;
```

From the baseline data, the result is `NEW`.

### 6.1. Why Not IMMUTABLE?

Suppose another transaction commits:

```sql
UPDATE lesson_fn_orders
SET status = 'PAID'
WHERE order_id = 101;
```

A subsequent statement's read will return `PAID`. Despite the same argument `101`, the function depends on **table state**.

PostgreSQL's `STABLE` label guarantees snapshot consistency within **a single calling statement**, not that table data stays frozen across all future transactions.

### 6.2. STABLE Does Not Mean “Runs Only a Few Times”

`STABLE` is a promise about result consistency and snapshot visibility within one SQL statement. The optimizer can exploit that promise, yet authors cannot assume a **fixed invocation count** or a universal memoization cache.

### 6.3. Read-Only Functions Still Have Usage Limits

A table-reading function:

- May require `SELECT` privileges.
- May be subject to RLS and runtime privileges.
- Is not immutable across statements.
- Is generally ineligible for expression indexes requiring `IMMUTABLE`.

Querying tables directly via a JOIN is often easier for the optimizer to plan than hiding lookups inside per-row scalar functions.

---

## 7. Functions with Side Effects: VOLATILE and Data Modification

Create a function that transitions an order from `NEW` to `PAID` and records an audit row when the transition succeeds:

```sql
CREATE OR REPLACE FUNCTION lesson_mark_paid(
    p_order_id INTEGER
)
RETURNS BOOLEAN
LANGUAGE plpgsql
VOLATILE
AS $$
DECLARE
    v_changed INTEGER;
BEGIN
    UPDATE lesson_fn_orders
    SET status = 'PAID'
    WHERE order_id = p_order_id
      AND status = 'NEW';

    GET DIAGNOSTICS v_changed = ROW_COUNT;

    IF v_changed = 1 THEN
        INSERT INTO lesson_fn_audit (
            order_id, event_type
        )
        VALUES (
            p_order_id, 'MARK_PAID'
        );

        RETURN TRUE;
    END IF;

    RETURN FALSE;
END;
$$;
```

### 7.1. Where Are the Side Effects?

The function does more than compute a Boolean:

1. `UPDATE lesson_fn_orders` mutates data.
2. `GET DIAGNOSTICS ... ROW_COUNT` inspects the row count affected by that UPDATE.
3. If exactly one row changed, `INSERT lesson_fn_audit` records an event.
4. The function returns `TRUE` when the status transitioned or `FALSE` when no row qualified.

### 7.2. Testing the Function in a Transaction

```sql
BEGIN;

SELECT lesson_mark_paid(101) AS first_call;

SELECT
    order_id, status
FROM lesson_fn_orders
WHERE order_id = 101;

SELECT
    order_id, event_type
FROM lesson_fn_audit
ORDER BY audit_id;

ROLLBACK;
```

Inside the transaction, starting from baseline data:

- `first_call = TRUE`.
- Order 101 has `status = 'PAID'`.
- The audit table contains one `MARK_PAID` event for order 101.

After `ROLLBACK`, both the order row change and the audit row inside the transaction are undone.

### 7.3. Calling Twice in the Same Transaction

```sql
BEGIN;

SELECT lesson_mark_paid(101) AS first_call;
SELECT lesson_mark_paid(101) AS second_call;

SELECT COUNT(*) AS audit_events_in_tx
FROM lesson_fn_audit
WHERE order_id = 101
  AND event_type = 'MARK_PAID';

ROLLBACK;
```

Starting from baseline data:

| first_call | second_call | audit_events_in_tx |
| --- | --- | ---: |
| TRUE | FALSE | 1 |

On the second call, no row still has `status = 'NEW'` to update.

### 7.4. Bounded Idempotence

With this design, calling twice in a row on the same order does not emit two `MARK_PAID` events once the status has changed. However, this is **idempotence conditioned on state and business window**, not a blanket guarantee in all cases:

- If something else reverts `PAID → NEW` and the function is called again, it can record another event.
- If external out-of-DB side effects are added, they may not roll back.
- If you need exactly one event per **logical business request** across retries, you normally also need an idempotency key and unique constraint.

---

## 8. PostgreSQL: IMMUTABLE, STABLE, and VOLATILE Are Optimizer Contracts

PostgreSQL has three **volatility** levels in function definitions:

| Label | Core Promise | Conceptual Example |
| --- | --- | --- |
| `IMMUTABLE` | Same arguments always produce the same result under the contract; depends on no mutable DB or session state | Pure arithmetic on `NUMERIC` |
| `STABLE` | Within **a single calling statement**, same arguments produce the same result per PostgreSQL's snapshot rules; writes no data | Table lookups using the statement snapshot; `now()` |
| `VOLATILE` | No guarantee of stability across evaluations; may have side effects | `random()`, `clock_timestamp()`, `nextval()`, DML functions |

### 8.1. Default Is VOLATILE

If volatility is omitted, PostgreSQL defaults the function to `VOLATILE`.

This is **safer than a false promise**, though it prevents optimizations the engine could safely apply to truly pure functions.

### 8.2. Labels Are Not Arbitrary “Speed-Up” Flags

If a function reads the system clock yet is marked `IMMUTABLE` in hopes of making queries faster, the optimizer may wrongly assume the result **can be constant-folded**. Queries can return stale values, especially with prepared or cached plans.

**Choose the volatility label that matches actual behavior; never pick a label to coerce the optimizer.**

### 8.3. There Is No Universal PURE Keyword in SQL

PostgreSQL uses volatility categories; SQL Server, MySQL, Oracle, and SQLite each have their own mechanisms. Never look for a universal `PURE` keyword across every DBMS expecting identical semantics.

---

## 9. VOLATILE Does Not Require INSERT/UPDATE/DELETE

A function that **writes to no tables** can still be `VOLATILE`.

Examples:

```sql
SELECT random();
```

or:

```sql
SELECT clock_timestamp();
```

Neither function writes to `lesson_fn_orders`, yet their results can change between calls—even within the same SQL statement.

### 9.1. Random Generator Functions

```sql
SELECT
    random() AS random_1,
    random() AS random_2;
```

The two values can differ. Never assume they match simply because it is “the same SELECT with no parameters”.

### 9.2. Current Wall-Clock Functions

```sql
SELECT
    clock_timestamp() AS time_1,
    clock_timestamp() AS time_2;
```

`clock_timestamp()` is `VOLATILE` in PostgreSQL: it returns the actual wall-clock time at evaluation, which can advance between two expressions inside a single SQL statement.

### 9.3. No Data Side Effects Does Not Mean Deterministic

A function observing external state such as a clock illustrates this clearly:

- It modifies no user tables.
- Still, its output is not fixed solely by its parameters.
- It is ineligible as an `IMMUTABLE` expression.

---

## 10. PostgreSQL: now(), statement_timestamp(), and clock_timestamp()

Three time functions are frequently confused.

```sql
BEGIN;

SELECT
    now() AS tx_time,
    transaction_timestamp() AS same_tx_time,
    statement_timestamp() AS stmt_time,
    clock_timestamp() AS wall_clock_time;

SELECT
    now() AS tx_time_again,
    statement_timestamp() AS new_stmt_time,
    clock_timestamp() AS wall_clock_again;

ROLLBACK;
```

### 10.1. now() and transaction_timestamp()

In PostgreSQL, `now()` is equivalent to `transaction_timestamp()`: it returns the **transaction start timestamp**.

Inside an open transaction, two `SELECT now()` calls at different moments still return the same transaction timestamp.

`now()` is classified as `STABLE`, **not `IMMUTABLE`**.

### 10.2. statement_timestamp()

`statement_timestamp()` returns the start time of the **current statement** per PostgreSQL semantics.

It can advance between two SQL statements in the same transaction while staying fixed for that statement.

### 10.3. clock_timestamp()

`clock_timestamp()` reflects the real-time clock at evaluation, so it can advance even within a single statement.

### 10.4. Time Zones Affect Presentation

`TIMESTAMPTZ` renders differently depending on the session `TimeZone`. Seeing a different formatted timestamp does not mean the underlying instant changed.

If you want an `IMMUTABLE` function formatting a timestamp into text using the session time zone, beware: depending on `TimeZone` means the output is not solely a function of the timestamp parameter.

### 10.5. Never Mark Today's Date as Immutable

**Design bug** example:

```sql
-- Do not use in production:
CREATE FUNCTION lesson_bad_today()
RETURNS DATE
LANGUAGE sql
IMMUTABLE
AS $$
    SELECT CURRENT_DATE;
$$;
```

The current date changes over time and depends on session context. Marking it `IMMUTABLE` makes a false promise to the optimizer.

This snippet is strictly for **recognizing the error**, not for deployment.

## 11. Sequences: Side Effects Unlike Ordinary UPDATEs

PostgreSQL:

```sql
CREATE SEQUENCE lesson_fn_ticket_seq
START WITH 1;
```

Call:

```sql
SELECT nextval('lesson_fn_ticket_seq');
```

`nextval` returns the next value from the sequence and advances the sequence state.

### 11.1. Why Is nextval VOLATILE?

Called repeatedly with the exact same sequence name argument, it returns:

```text
1
2
3
...
```

It has a **side effect** on the sequence and does not return the same result across calls.

### 11.2. ROLLBACK Does Not Reclaim Consumed Sequence Numbers

Example:

```sql
BEGIN;
SELECT nextval('lesson_fn_ticket_seq');
ROLLBACK;
```

The consumed sequence value **is not returned** merely because the transaction rolled back. The next `nextval` call receives a higher number.

### 11.3. Business Implications

- Sequence/identity-generated IDs are not strictly gapless.
- Never treat a sequence as a gap-free count of successful transactions.
- Never assume every function side effect rolls back like table rows.
- If statutory rules demand strictly gapless document numbers, implement a dedicated gapless numbering workflow.

### 11.4. Determinism of Expressions Containing Sequences

```sql
SELECT nextval('lesson_fn_ticket_seq') + 100;
```

is still non-immutable, even though adding 100 is pure. **The entire expression inherits the volatility of its `VOLATILE` component.**

---

## 12. Why Doesn't PostgreSQL Allow STABLE/IMMUTABLE Functions to Write SQL?

A `STABLE` or `IMMUTABLE` function promises not to modify the database under PostgreSQL's execution model.

Attempted misdeclaration:

```sql
-- Strictly for recognizing flawed design:
CREATE FUNCTION lesson_bad_counter()
RETURNS INTEGER
LANGUAGE plpgsql
STABLE
AS $$
BEGIN
    UPDATE lesson_fn_orders
    SET amount = amount + 1
    WHERE order_id = 101;

    RETURN 1;
END;
$$;
```

For standard SQL/PLpgSQL functions, PostgreSQL enforces checks preventing data-modifying SQL statements from running inside non-`VOLATILE` functions. The error may surface **at execution time** rather than during `CREATE FUNCTION`.

### 12.1. Do Not Try to Work Around It with Misleading Labels

If the function body needs to write:

```sql
VOLATILE
```

is the proper label in PostgreSQL. Still, just because a function **is allowed to write** does not mean you should invoke it inside arbitrary `SELECT` queries.

### 12.2. Extensions or Other Languages Require Separate Review

Engine-enforced restrictions depend on the function language and external mechanisms. Never assume PostgreSQL automatically proves that an external C/extension function **genuinely has no side effects** simply because it is labeled `IMMUTABLE`.

**The volatility label is a contract the function author is responsible for upholding.**

## 13. Snapshots of STABLE vs. VOLATILE in PostgreSQL

PostgreSQL also uses volatility to determine how SQL statements inside a function observe data.

Broadly, for SQL/PLpgSQL functions:

- `STABLE`/`IMMUTABLE` functions run read queries using the calling statement's snapshot per PostgreSQL rules.
- `VOLATILE` functions can acquire a fresh snapshot for each internal SQL statement, observing changes across execution steps.

### 13.1. What Does STABLE Mean When a Table Is Being Updated?

Suppose one SQL query calls `lesson_get_order_status(101)` multiple times. PostgreSQL relies on the `STABLE` promise that the function will not observe changing states mid-**statement** the way a `VOLATILE` function can.

Once another transaction commits and a new statement begins, however, a table-reading function can return the updated status.

### 13.2. STABLE Is Not a Transaction-Level Cache

The word “stable” often misleads learners into thinking:

> “Within the same transaction, a STABLE function will always return the same result.”

Do not treat that assumption as a general contract. `STABLE` is fundamentally scoped to **a single statement**, whereas `now()` staying fixed across a transaction is **specific to that timestamp function's behavior**.

### 13.3. Isolation Level Still Matters

In `REPEATABLE READ` or `SERIALIZABLE`, transaction snapshot rules differ from `READ COMMITTED`. When reasoning about whether a function sees newly committed rows, always factor in isolation level and commit timing.

Volatility **never replaces understanding MVCC and transaction isolation**.

---

## 14. What Can the Optimizer Do with IMMUTABLE Functions?

When a function is genuinely `IMMUTABLE` and called with constant arguments, PostgreSQL can pre-evaluate it (*constant folding*) during query planning:

```sql
SELECT lesson_price_with_vat(100.00);
```

The optimizer can replace the call with an equivalent constant or simplified expression in the query plan.

This is one key benefit of accurate declarations.

### 14.1. False Promises Produce Confusing Stale Results

Suppose a function depends on session configuration or time zone yet is labeled `IMMUTABLE`. If a prepared statement reuses a cached plan, an erroneously folded value can persist far longer than expected.

Users will ask:

> “Why did I change my session setting and rerun the query, yet still get the old result?”

The root cause can be an **incorrect volatility label**, not just transactions.

### 14.2. IMMUTABLE Does Not Mean the Database Always Caches Results

`IMMUTABLE` permits certain optimizer transformations, yet **it does not guarantee a memoization table for all arguments**.

A function may still execute multiple times if the query plan or context requires it. Never rely on this label to predict exact execution counts.

### 14.3. Never Mark IMMUTABLE to Cheat Indexes

Example of a function fetching an exchange rate from a table:

```sql
-- Flawed idea:
-- get_exchange_rate(currency_code)
-- reads an exchange-rate table yet is marked IMMUTABLE.
```

Once exchange rates change, indexes or cached results built under the immutability assumption become out of sync with reality.

Design the function around its real dependencies, or pass the exchange rate / rate version explicitly as an input argument.

## 15. Determinism and Environment: Subtle Traps

### 15.1. Time Zones

Converting `TIMESTAMPTZ` to a calendar date in the session's time zone can vary across sessions. A function implicitly relying on `TimeZone` is not immutable based solely on its timestamp argument.

### 15.2. Locales and Collations

String comparisons and transformations can depend on collation, locale, or OS/ICU library versions. When an index stores keys computed under an older collation version, upgrading collations may require maintenance such as `REINDEX` per DBMS guidance.

### 15.3. Session Settings

A function calling `current_setting(...)` depends on session configuration. Returning the same value in dev **does not prove** immutability across all sessions.

### 15.4. Lookup Tables

A function that “only SELECTs a lookup table” depends on table data. It is not `IMMUTABLE` if the table can change, even if edits are rare.

### 15.5. External Sources

A function calling external APIs via extensions, reading files, or querying external services depends on state outside its SQL arguments. `IMMUTABLE` is almost never valid if that external source can change.

### 15.6. Functions Hardcoding One Year's Rule

A 10% tax formula can be pure if **the 10% rate is considered fixed in that version of the formula**. When tax laws change, introduce explicit versioning or a `tax_rate` parameter rather than silently altering the formula while treating previously indexed data as permanently valid.

---

## 16. Key Restriction: Functions in PostgreSQL Expression Indexes

PostgreSQL supports **expression indexes**:

```sql
CREATE INDEX lesson_fn_vat_idx
ON lesson_fn_orders (
    lesson_price_with_vat(amount)
);
```

Because `lesson_price_with_vat` is legitimately `IMMUTABLE`, the expression meets index requirements.

### 16.1. Why Do Indexes Require Immutable Expressions?

An index stores keys computed from row values when rows are inserted or updated. If simply passing time or editing another table required **index keys to change**, PostgreSQL would have no trigger telling it when to update the index, leaving the index corrupted relative to the expression's true value.

Unsafe example:

```sql
-- Do not deploy:
-- CREATE INDEX ... ON orders (get_current_exchange_rate(currency));
```

if `get_current_exchange_rate` reads a mutable exchange-rate table.

### 16.2. STABLE Is Normally Not Enough

In PostgreSQL, functions used in expression indexes must satisfy `IMMUTABLE`. `STABLE` is not a strong enough guarantee for persistent index keys.

### 16.3. Creating an Index Does Not Prove the Optimizer Uses It

Even with a valid function, the optimizer may pick a `Seq Scan` on small tables or when query predicates do not match the indexed expression.

Check actual plans with `EXPLAIN`, and **never lie about volatility just because an index wasn't picked**.

### 16.4. Maintenance When Changing an IMMUTABLE Function Body

If you alter the logic of a function used in an existing expression index, stored index keys reflect the old logic. Plan a **rebuild/`REINDEX`** and controlled migration whenever changing function semantics.

`CREATE OR REPLACE FUNCTION` does not automatically recompute dependent index keys.

## 17. Partial Indexes and Generated Columns Also Have Limits

### 17.1. Partial Index Predicates

PostgreSQL supports:

```sql
CREATE INDEX lesson_fn_new_orders_idx
ON lesson_fn_orders(order_id)
WHERE status = 'NEW';
```

The predicate depends purely on row values and compatible operators.

By contrast, a predicate like:

```sql
-- Invalid / unsafe idea:
-- WHERE due_date < CURRENT_DATE
```

lacks the required immutability: a row can become “overdue” merely because midnight passed, with no `UPDATE` ever modifying index membership.

### 17.2. Stored Generated Columns

In PostgreSQL, generated column expressions enforce restrictions including requiring **immutable functions** for computed expressions.

Example on a compatible table:

```sql
ALTER TABLE lesson_fn_orders
ADD COLUMN amount_with_vat NUMERIC
GENERATED ALWAYS AS (
    lesson_price_with_vat(amount)
) STORED;
```

The value depends solely on the row's `amount`, reading no clocks or external tables.

### 17.3. Never Put Data-Writing Functions Inside Generated Columns

A function that updates an audit table or increments a sequence is not a safe immutable expression for a generated column.

Never use generated columns to hide side effects; use explicit triggers, procedures, or transactions when writes are intended.

## 18. CHECK Constraints and Defaults Have Different Requirements

### 18.1. CHECK Constraints Should Express Row Invariants

Example:

```sql
CHECK (amount >= 0)
```

depends strictly on row values.

PostgreSQL **assumes a CHECK predicate yields the same result for the same row values**. Calling a time-dependent or table-reading function inside CHECK is unsafe; external changes will not re-validate existing rows.

Flawed idea:

```sql
-- Never write CHECK (amount <= get_current_credit_limit(customer_id))
-- if get_current_credit_limit reads a mutable limits table.
```

If limits change later, the database does not automatically re-check all existing rows.

### 18.2. DEFAULT Values Can Use Non-Immutable Functions

By contrast, defaults are **evaluated at row creation time**, so reading the current timestamp or generating an ID makes sense:

```sql
created_at TIMESTAMPTZ DEFAULT clock_timestamp()
```

or sequences/identities per DBMS support.

That does not make `clock_timestamp()` `IMMUTABLE`; rather, the **`DEFAULT` context permits non-immutable expressions**.

### 18.3. Distinguish Storing an Event Timestamp vs. “Currently Overdue”

- `created_at`: timestamp when the row was inserted; ideal to store.
- `is_overdue_today`: changes as days pass; compute at query time or refresh via scheduled jobs rather than expecting an immutable generated column to flip at midnight.

---

## 19. Functions Called in SELECT: Never Rely on Evaluation Counts

Compare:

```sql
SELECT lesson_price_with_vat(amount)
FROM lesson_fn_orders;
```

with:

```sql
SELECT lesson_mark_paid(order_id)
FROM lesson_fn_orders;
```

The first is pure per-row arithmetic.

The second **mutates tables during a `SELECT`**.

### 19.1. The Optimizer May Alter How Expressions Are Evaluated

In complex queries, the database can:

- Push down or rewrite predicates.
- Skip evaluating expressions unneeded for the final output.
- Evaluate expressions in different plan nodes or at unexpected points.
- Reorder JOINs.
- Collapse or pre-evaluate eligible functions.
- Run parallel execution where functions/operators allow.

Volatility restricts certain optimizations, yet **you must never rely on an “evaluated exactly once per row” guarantee across arbitrary SELECT/WHERE/JOIN/LIMIT shapes**.

### 19.2. Anti-Pattern: Auditing Inside WHERE

```sql
-- DO NOT use to write audit logs:
SELECT order_id
FROM lesson_fn_orders
WHERE lesson_mark_paid(order_id);
```

A `WHERE` clause exists to **filter rows**, not act as a side-effecting state-transition protocol.

### 19.3. ORDER BY / LIMIT Is Not a Function-Call Protocol

```sql
-- DO NOT use as a protocol to process exactly N orders:
SELECT lesson_mark_paid(order_id)
FROM lesson_fn_orders
ORDER BY order_id
LIMIT 1;
```

In a trivial query you may observe one call, yet you must never treat one plan's evaluation behavior as a **guaranteed business contract for exactly-once execution** across query edits or plan changes.

When you need to process exact rows, use explicit DML with predicates, locks, transactions, and `RETURNING`.

### 19.4. Beware Optimizations Dropping Unused Return Values

Never call a side-effecting function just to write logs when the caller discards or short-circuits its return value. SQL optimizers rearrange unused expressions according to query structure.

Express side effects as **explicit DML operations**, never relying on side effects of secondary expressions.

---

## 20. CASE, AND/OR, and Evaluation Order

A common misconception is writing:

```sql
WHERE check_permission(user_id)
  AND do_side_effect(order_id)
```

expecting `check_permission` to always run **first**, and if false, `do_side_effect` never to run.

In SQL, the optimizer can rewrite and reorder predicates under DBMS rules. Never treat the written order of `AND`/`OR` as a side-effect execution protocol.

### 20.1. CASE Expresses Branching, Not a Write Protocol

```sql
SELECT CASE
    WHEN status = 'NEW' THEN 'CAN_PAY'
    ELSE 'SKIP'
END
FROM lesson_fn_orders;
```

`CASE` is ideal for **computing values** conditionally.

Placing a mutating function inside a `THEN` branch does not solve:

- Multi-row interactions.
- Retries.
- Transactions.
- Concurrent updates.
- Query rewrites / plan caching.
- Plan-time constant folding in edge cases.

PostgreSQL has specific rules for `CASE` evaluation, constant folding, and aggregates; never use `CASE` as a substitute for explicit transactions and business operations.

### 20.2. The Right Way for “Update Only If Still NEW”

```sql
UPDATE lesson_fn_orders
SET status = 'PAID'
WHERE order_id = 101
  AND status = 'NEW'
RETURNING order_id, status;
```

This is an **explicit** mutation with an atomic precondition that directly returns affected rows.

---

## 21. Explicit DML Is Usually Better Than Mutating Functions in SELECT

Requirement:

> Transition customer 1's `NEW` orders to `PAID` and write audit rows for the exact orders transitioned.

PostgreSQL supports data-modifying CTEs:

```sql
BEGIN;

WITH changed AS (
    UPDATE lesson_fn_orders
    SET status = 'PAID'
    WHERE customer_id = 1
      AND status = 'NEW'
    RETURNING order_id
)
INSERT INTO lesson_fn_audit (
    order_id, event_type
)
SELECT
    order_id, 'MARK_PAID'
FROM changed
RETURNING order_id, event_type;

ROLLBACK;
```

Starting from baseline data, only order `101` transitions; order `102` is already `PAID`, so it is neither updated nor audited again.

### 21.1. Advantages Over Mutating Functions in SELECT

- `UPDATE` states the side effect explicitly.
- `WHERE` defines the exact eligible rows.
- `RETURNING` captures the exact rows modified.
- `INSERT` audit receives only the IDs that actually transitioned.
- The transaction commits or rolls back both effects together.
- No dependence on how many times a SELECT expression evaluates a function.

### 21.2. Not Every Case Requires Eliminating Functions

A `VOLATILE` function can make sense as an **explicit database API**: e.g., `lesson_mark_paid(101)` encapsulating rules, status guards, and auditing.

What you must avoid is embedding side-effecting functions inside **filtering, sorting, or aggregating expressions** when exact mutation control is required.

### 21.3. Do Not Copy Data-Modifying CTEs Blindly to Every DBMS

`WITH changed AS (UPDATE ... RETURNING ...) INSERT ...` is PostgreSQL syntax. SQL Server uses `OUTPUT ... INTO`, and other engines have different DML-returning capabilities.

---

## 22. How Functions Differ from Procedures

A function is generally designed to **return a value or set of values** usable in expression contexts supported by the DBMS.

A **stored procedure** generally represents **an intentional action**, invoked via dedicated syntax such as `CALL` or `EXEC`.

However, no single rigid rule fits every engine:

- PostgreSQL lets `VOLATILE` functions mutate data.
- SQL Server restricts T-SQL user-defined functions from mutating database state.
- MySQL stored functions have different write permissions and restrictions.
- Oracle has both functions and procedures, restricting side-effecting functions called from SQL queries.

### 22.1. Simple PostgreSQL Procedure

```sql
CREATE OR REPLACE PROCEDURE lesson_cancel_order(
    p_order_id INTEGER
)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE lesson_fn_orders
    SET status = 'CANCELLED'
    WHERE order_id = p_order_id
      AND status = 'NEW';
END;
$$;
```

Call:

```sql
BEGIN;

CALL lesson_cancel_order(103);

SELECT order_id, status
FROM lesson_fn_orders
WHERE order_id = 103;

ROLLBACK;
```

From baseline data, order 103 becomes `CANCELLED` inside the transaction and reverts to `NEW` on rollback.

### 22.2. Procedures Are Not Called Like Scalar Functions

```sql
-- Invalid way to invoke a PostgreSQL procedure:
SELECT lesson_cancel_order(103);
```

Procedures are called via `CALL`, not inside value expressions.

### 22.3. Transaction Control Inside Procedures Is Conditional

PostgreSQL supports transaction control inside procedures only in **permitted `CALL` contexts** with restrictions. Not every procedure can arbitrarily `COMMIT`/`ROLLBACK`, especially inside caller-managed transaction blocks or under definition constraints.

Here `lesson_cancel_order` does not self-commit; the caller owns the transaction.

**Picking a procedure does not excuse you from designing transaction boundaries.**

---

## 23. Side Effects and Transactions: What Rolls Back?

In PostgreSQL, regular table SQL operations inside the same transaction roll back together:

```sql
BEGIN;

SELECT lesson_mark_paid(101);

SELECT status
FROM lesson_fn_orders
WHERE order_id = 101;

ROLLBACK;
```

After rollback, order 101's status reverts to its prior state (assuming no outside changes).

### 23.1. Not Every Side Effect Is Transactional

Examples:

- `nextval` advances a sequence and never returns consumed numbers on rollback.
- External API calls or emails cannot be rolled back by the DB.
- Logging to an external system on a separate connection has an independent lifecycle.
- Certain extensions or procedural languages have non-transactional resource semantics.

### 23.2. RETURN TRUE Does Not Mean Committed

`lesson_mark_paid` returns `TRUE` before the calling transaction commits.

If the caller subsequently runs `ROLLBACK`, the table changes disappear. **A function's return value reflects its execution, not durability.**

### 23.3. Never Emit External Events Before Commit

Dangerous sequence:

```text
1. UPDATE order -> PAID
2. Send "payment confirmed" email
3. Database COMMIT fails
```

The email went out even though the database change never committed.

Use a **transactional outbox** or publish events post-commit with retries and idempotency. Never bury email-sending logic inside an SQL function assuming rollback covers it.

## 24. Side Effects and Error Handling

A function can modify multiple tables and then hit an error.

In PostgreSQL, when a statement or transaction fails, understand how rollbacks and exceptions interact.

### 24.1. Desired Atomicity Example

`lesson_mark_paid` does two things:

1. Updates the order.
2. Inserts an audit row.

If the audit `INSERT` fails and is not swallowed, statement/transaction error semantics roll back the update too. Never attempt to commit a partial update after an error state without handling it properly.

### 24.2. Catching and Ignoring Errors Is Dangerous

A design like:

```text
UPDATE order
TRY INSERT audit
ON ERROR: ignore
RETURN TRUE
```

can persist the order update without an audit trail while reporting success to the caller.

If auditing is mandatory, let the error propagate or handle retries/isolation explicitly within the transaction.

### 24.3. EXCEPTION Blocks Have Distinct Transaction Semantics

In PL/pgSQL, an `EXCEPTION` block uses a subtransaction per PostgreSQL rules. When caught, changes inside the failing block roll back to the start of that block, while local variables follow separate retention rules.

Never write complex monetary/balance logic without understanding exact exception-rollback boundaries.

---

## 25. Concurrency: Data-Writing Functions Still Need Locks and Guards

Suppose two workers concurrently execute:

```sql
SELECT lesson_mark_paid(101);
```

The predicate:

```sql
WHERE order_id = p_order_id
  AND status = 'NEW'
```

guards the status transition. When two transactions concurrently update the same row, PostgreSQL applies row locks and re-evaluates the update condition per the active isolation level.

Never replace this with:

```text
SELECT status
If NEW:
    UPDATE WHERE order_id = ...
```

dropping the status predicate from the `UPDATE`, because another transaction could alter the status between read and write.

### 25.1. Single-Row Writes Do Not Prove Cross-Table Invariants

Transferring money between two accounts requires more than “updating one row”. It also requires:

- Locking all participating rows.
- Preventing negative balances under concurrency.
- Recording ledger entries.
- Managing transactions and isolation levels.
- Retrying on deadlock or serialization failure.

Putting logic inside a `VOLATILE` function does not make it concurrency-safe automatically.

### 25.2. Prevent No-Op Updates in WHERE

```sql
UPDATE lesson_fn_orders
SET status = 'PAID'
WHERE order_id = 101
  AND status = 'NEW';
```

If already `PAID`, the statement skips rewriting the exact same value, reducing unnecessary audit rows and trigger firing compared to:

```sql
UPDATE lesson_fn_orders
SET status = 'PAID'
WHERE order_id = 101;
```

### 25.3. Zero Affected Rows Can Mean Several Things

When zero rows are updated:

- The order does not exist.
- The order is already `PAID`.
- The order is `CANCELLED`.
- Another transaction transitioned it first.

Applications must distinguish `NO_MATCH`, `ALREADY_DONE`, or `CONFLICT` if business rules require it. The Boolean in `lesson_mark_paid` intentionally indicates only whether *this call performed the transition*.

---

## 26. Idempotence of Side-Effecting Functions and Retries

Many systems deliver requests or messages **at least once**, meaning the same operation may be retried.

### 26.1. Guarded State-Transition Functions

`lesson_mark_paid(101)` does not perform two `NEW → PAID` transitions unless something resets the state in between. This is conditional idempotence tied to order state.

### 26.2. Unconditional Log-Writing Functions

A function like:

```text
write_audit("payment-confirmed", order_id)
```

that unconditionally inserts a log row will create duplicate logs on retry. Returning `TRUE` every time does not prevent duplicate side effects.

### 26.3. Idempotency Keys

A design may include a table:

```sql
CREATE TABLE lesson_fn_request_keys (
    request_id TEXT PRIMARY KEY,
    order_id INTEGER NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP
);
```

A unique key on `request_id` identifies **the same replayed request**. Recording the key and applying the business DML must happen in the **same transaction** with a consistent “claim key then apply DML” protocol.

Simply adding a `request_id` table **does not automatically** solve:

- Key recorded successfully while the business UPDATE fails outside the transaction.
- Two requests with different IDs targeting the same action.
- One `request_id` reused with two different payloads.
- External side effects fired before an error.

### 26.4. Determinism, Idempotence, and Exactly-Once

- **Deterministic:** property of returned values.
- **Idempotent:** property of resulting state after repeating an operation.
- **Exactly-once:** system/protocol-level guarantee requiring dedicated end-to-end mechanisms.

Never infer an exactly-once pipeline guarantee from an `IMMUTABLE` or `VOLATILE` label.

---

## 27. Side-Effecting Functions Inside Triggers

Triggers are an **intentional** context for reacting to table modifications.

Conceptual flow:

```text
UPDATE orders
  |
  +--> AFTER UPDATE trigger
           |
           +--> INSERT audit
```

In PostgreSQL, trigger functions declare `RETURNS trigger`, use `NEW`/`OLD`, and are invoked by the trigger mechanism rather than as regular scalar functions.

### 27.1. Triggers Can Suit Centralized Auditing

When every write path through the database must be audited, triggers ensure mutations from any application or ad-hoc tool are captured.

Still, triggers must handle:

- Multi-row `UPDATE`s.
- No-op updates.
- Recursive triggers.
- Bulk loads.
- Trigger execution order.
- Rollback and performance impact.
- Privileges and traceability.

### 27.2. Triggers Do Not Make Side Effects “Free”

Hiding audit inserts inside a trigger still adds execution time and locks to an otherwise simple-looking `UPDATE`.

When analyzing query plans and performance, include trigger work and downstream writes—not just the top-level SQL statement.

### 27.3. Never Send Uncontrolled Emails from Triggers

External side effects are hard to roll back, cause timeouts, and create duplicate sends on retries. A transactional outbox plus a post-commit worker is far cleaner when external delivery is needed.

---

## 28. Functions in WHERE, JOIN, GROUP BY, and ORDER BY: Design Limits

Using a **pure** function in SQL expressions is natural:

```sql
SELECT
    order_id,
    lesson_price_with_vat(amount) AS gross_amount
FROM lesson_fn_orders
ORDER BY gross_amount DESC;
```

Replacing a pure calculation with an audit-writing function makes invocation counts and cost unpredictable.

### 28.1. WHERE

```sql
WHERE lesson_price_with_vat(amount) > 100
```

is a computed predicate (potentially optimizable via a matching expression index).

### 28.2. JOIN

```sql
JOIN rules AS r
  ON normalize_code(o.code) = r.code
```

is reasonable when `normalize_code` is genuinely pure and semantically accurate. Join predicates can execute many times depending on the join strategy, so placing a side-effecting function here is dangerous.

### 28.3. GROUP BY

```sql
GROUP BY normalize_code(o.code)
```

can compute grouping keys. If the function returns inconsistent outputs for the same code across evaluations, grouping becomes unreliable.

### 28.4. ORDER BY

```sql
ORDER BY random()
```

intentionally uses a non-deterministic function to shuffle row order. It can be expensive on large tables and breaks deterministic pagination.

`ORDER BY` is a valid place for `VOLATILE` functions that merely **read or generate values**, never for hidden `UPDATE`/`INSERT` side effects.

### 28.5. DISTINCT and Expression Evaluation

`DISTINCT`/`GROUP BY` deduplicate based on computed expression values; with a side-effecting function, both outputs and call counts may diverge from “one write per source row”.

---

## 29. Performance: Row-by-Row Scalar Functions Can Be Costly

Example:

```sql
SELECT
    order_id,
    lesson_get_order_status(order_id)
FROM lesson_fn_orders;
```

`lesson_get_order_status` re-queries `lesson_fn_orders` for every `order_id`. On large tables, this pattern triggers repeated per-row lookups.

### 29.1. Set-Based SQL Is Usually Clearer

If the status is already in the table:

```sql
SELECT order_id, status
FROM lesson_fn_orders;
```

is clean and avoids looking up the same row twice.

If the status lives in another table, a proper `JOIN` lets the optimizer inspect the full relation and pick a better join plan.

### 29.2. Inlining Is Not Guaranteed Everywhere

PostgreSQL can inline certain SQL functions under qualifying conditions; SQL Server supports scalar UDF inlining in eligible cases. Yet not every function gets inlined.

Never skip benchmarking on the assumption that “the optimizer will turn every function into a JOIN”.

### 29.3. Side Effects Inhibit Optimization

A `VOLATILE` function with side effects restricts safe transformations and caching, and can prevent parallel plans or complicate analysis.

Always measure the real cost drivers:

- Execution count.
- Internal SQL queries.
- Locks and WAL/logging.
- Network/extension overhead.
- Row volume and transaction duration.

### 29.4. EXPLAIN ANALYZE Executes Side Effects

```sql
EXPLAIN ANALYZE
SELECT lesson_mark_paid(101);
```

in PostgreSQL **actually executes the `SELECT`**; because the function writes data, it updates the order and inserts an audit row.

Use plain `EXPLAIN` to inspect an estimated plan without execution. When running `EXPLAIN ANALYZE`, run in an authorized test environment with explicit transactions/rollbacks.

---

## 30. Parallel Safety Differs from Volatility

In PostgreSQL, alongside `IMMUTABLE/STABLE/VOLATILE`, functions also have:

- `PARALLEL SAFE`.
- `PARALLEL RESTRICTED`.
- `PARALLEL UNSAFE`.

These answer **whether a function can safely run inside parallel worker processes**, a different question from volatility.

### 30.1. Simple Pure Function Example

A pure calculation function can be marked `PARALLEL SAFE` if it truly meets parallel-safety requirements—no leader-only state, no writes, no sequences, and no worker-disallowed resources.

### 30.2. Data-Writing Functions Must Be Classified Accurately

Functions that write data, advance sequences, or interact with worker-unsafe state must not be declared `PARALLEL SAFE`.

### 30.3. Default for User-Defined Functions

In PostgreSQL, user-defined functions are not assumed parallel-safe by default; they default to `PARALLEL UNSAFE` and should be marked safe only when justified.

**Never slap `PARALLEL SAFE` onto a function to force parallel queries without verifying side effects and worker constraints.**

### 30.4. Even an IMMUTABLE Function Is Not Automatically PARALLEL SAFE

Immutability of **return values** does not automatically guarantee parallel execution safety, especially for specialized or extension-backed functions.

---

## 31. Privilege Boundaries and SECURITY DEFINER

A side-effecting function can run with either caller privileges or owner privileges depending on DBMS configuration.

PostgreSQL offers:

- `SECURITY INVOKER`: uses caller privileges (default for standard functions).
- `SECURITY DEFINER`: runs with the function owner's privileges per PostgreSQL rules.

### 31.1. Why Is SECURITY DEFINER Sensitive?

Allowing low-privilege users to invoke a controlled operation can be useful. However, if the body uses unqualified object names or dynamic SQL, callers might exploit name resolution to make the routine execute unintended logic under elevated privileges.

### 31.2. Design Rules

- Use `SECURITY DEFINER` only when genuinely required.
- Use schema-qualified names in critical SQL.
- Pin a safe `search_path` on the function, excluding schemas where callers can freely create objects.
- Restrict `GRANT EXECUTE`.
- Validate parameters and prevent SQL injection in dynamic SQL.
- Grant **least privilege** to the owner role.
- Review RLS interactions and policies.

### 31.3. EXECUTE Privilege Example

Assuming role `app_writer` already exists:

```sql
REVOKE ALL ON FUNCTION lesson_mark_paid(INTEGER)
FROM PUBLIC;

GRANT EXECUTE
ON FUNCTION lesson_mark_paid(INTEGER)
TO app_writer;
```

Do not run `GRANT` verbatim if the role does not exist or does not match your database authorization model.

### 31.4. Even Read-Only Functions Can Leak Data

A `STABLE` function reading a sensitive table under elevated privileges can leak unauthorized data just as seriously as a mutating function.

**Having no side effects does not mean having no security risk.**

---

## 32. Inspecting Volatility and Function Attributes in PostgreSQL

PostgreSQL stores routine metadata in catalogs such as `pg_proc` and `pg_namespace`.

### 32.1. Listing Demo Functions

```sql
SELECT
    p.proname AS function_name,
    pg_get_function_identity_arguments(p.oid) AS arguments,
    CASE p.provolatile
        WHEN 'i' THEN 'IMMUTABLE'
        WHEN 's' THEN 'STABLE'
        WHEN 'v' THEN 'VOLATILE'
    END AS volatility,
    p.proisstrict AS is_strict,
    p.prosecdef AS security_definer,
    p.proparallel AS parallel_flag
FROM pg_proc AS p
JOIN pg_namespace AS n
    ON n.oid = p.pronamespace
WHERE n.nspname = current_schema()
  AND p.proname LIKE 'lesson_%'
ORDER BY p.proname;
```

In PostgreSQL:

| `provolatile` | Meaning |
| --- | --- |
| `i` | IMMUTABLE |
| `s` | STABLE |
| `v` | VOLATILE |

`proparallel` encodes parallel safety separately; never read `proparallel` as another volatility flag.

### 32.2. Viewing Function DDL

```sql
SELECT pg_get_functiondef(
    'lesson_mark_paid(integer)'::regprocedure
);
```

`regprocedure` disambiguates overloaded functions by parameter type list. Include the schema name when multiple schemas contain identically named functions.

### 32.3. Inspecting in psql

In `psql`, commands like `\df+` display relevant function metadata.

Remember that `\df+` is a `psql` client meta-command, not SQL sent directly over JDBC.

### 32.4. Catalog Metadata Does Not Prove Body Correctness

Seeing `provolatile = 'i'` only tells you the function was **declared** `IMMUTABLE`. Catalog metadata does not replace inspecting the implementation for real dependencies and side effects.

---

## 33. SQL Server: User-Defined Functions Restrict Data Writes

SQL Server provides **scalar UDFs** and **table-valued functions**, yet T-SQL user-defined functions are far more restricted than PostgreSQL when mutating database state.

### 33.1. Functions Are Intended for Permitted Calculations and Reads

T-SQL example:

```sql
CREATE FUNCTION dbo.lesson_price_with_vat (
    @amount DECIMAL(12,2)
)
RETURNS DECIMAL(12,2)
WITH SCHEMABINDING
AS
BEGIN
    RETURN ROUND(@amount * 1.10, 2);
END;
```

Call:

```sql
SELECT dbo.lesson_price_with_vat(100.00);
```

In SQL Server, `SCHEMABINDING` binds the UDF to underlying schema objects and affects UDF properties, yet **does not automatically prove** immutability in every sense.

### 33.2. Arbitrary UPDATE/INSERT on User Tables Is Disallowed in T-SQL UDFs

Attempted pattern:

```sql
-- NOT a valid T-SQL UDF:
CREATE FUNCTION dbo.mark_paid (@id int)
RETURNS bit
AS
BEGIN
    UPDATE dbo.orders
    SET status = 'PAID'
    WHERE order_id = @id;

    RETURN 1;
END;
```

T-SQL functions are barred from side effects that **modify persistent database state** like this.

### 33.3. Certain Built-In Functions Are Restricted Inside UDFs

SQL Server also restricts side-effecting operators/functions—such as value generators like `NEWID` or version-specific side-effecting functions—inside T-SQL UDFs.

Do not assume that because `GETDATE` is non-deterministic it is banned from all UDF forms, nor that every built-in usable in `SELECT` works inside every UDF.

### 33.4. Use Stored Procedures for Write Operations

T-SQL example, assuming `dbo.orders` has `order_id` and `status`:

```sql
CREATE PROCEDURE dbo.usp_mark_paid
    @order_id INT
AS
BEGIN
    SET NOCOUNT ON;

    UPDATE dbo.orders
    SET status = 'PAID'
    WHERE order_id = @order_id
      AND status = 'NEW';

    SELECT @@ROWCOUNT AS changed_rows;
END;
```

Call:

```sql
EXEC dbo.usp_mark_paid @order_id = 101;
```

Design proper transactions, error checks, and auditing for production workflows. Read `@@ROWCOUNT` immediately after the DML statement before intervening statements overwrite it.

### 33.5. Indexed Views and Computed Columns

SQL Server enforces specific rules around determinism, precision, ownership, `SCHEMABINDING`, and `SET` options for computed columns and indexed views.

Never copy PostgreSQL's `IMMUTABLE` keyword directly into SQL Server.

---

## 34. SQL Server: Deterministic vs. Nondeterministic Functions

SQL Server classifies built-in and user-defined functions by whether they always return the same result under fixed conditions.

Examples:

- Pure arithmetic is typically deterministic per contract.
- `GETDATE()` depends on time, so it is nondeterministic.
- `NEWID()` generates a new UUID, so it is nondeterministic.
- Date/string conversions may depend on style, collation, settings, or input types.

### 34.1. Checking UDF Determinism Metadata

For eligible functions, inspect object properties:

```sql
SELECT OBJECTPROPERTY(
    OBJECT_ID(N'dbo.lesson_price_with_vat'),
    'IsDeterministic'
) AS is_deterministic;
```

Whether this returns `1` or `0` follows SQL Server rules—for T-SQL UDFs, `SCHEMABINDING` is a major prerequisite.

### 34.2. Deterministic Does Not Mean “Allowed to Write”

Even if an operation were mathematically repeatable, SQL Server still enforces **UDF context restrictions**. You cannot use determinism to bypass the ban on `UPDATE` inside UDFs.

### 34.3. Scalar UDF Inlining

Modern SQL Server versions support scalar UDF inlining for qualifying functions. While this improves performance, never rely on “one physical invocation” for side effects, and remember not every UDF qualifies for inlining.

---

## 35. MySQL: DETERMINISTIC and SQL DATA Characteristics

MySQL stored function/procedure definitions support keywords such as:

- `DETERMINISTIC`.
- `NOT DETERMINISTIC`.
- `NO SQL`.
- `CONTAINS SQL`.
- `READS SQL DATA`.
- `MODIFIES SQL DATA`.

### 35.1. Pure Calculation Function

MySQL example:

```sql
DELIMITER //

CREATE FUNCTION lesson_price_with_vat(
    p_amount DECIMAL(12,2)
)
RETURNS DECIMAL(12,2)
DETERMINISTIC
NO SQL
BEGIN
    RETURN ROUND(p_amount * 1.10, 2);
END//

DELIMITER ;
```

`DELIMITER` is a client command used by MySQL clients to change statement separators; **it is not a server SQL keyword** sent directly in standard JDBC statements.

### 35.2. DETERMINISTIC Is a Declaration, Not a Proof

MySQL does not exhaustively verify that a body labeled `DETERMINISTIC` genuinely produces identical outputs for identical inputs in every context.

Mislabeling can break optimizer assumptions, replication safety, and policy enforcement.

### 35.3. Data-Access Characteristics Differ from Determinism

| MySQL Declaration | Descriptive Purpose |
| --- | --- |
| `NO SQL` | Routine contains no SQL statements |
| `READS SQL DATA` | Routine reads SQL data |
| `MODIFIES SQL DATA` | Routine modifies SQL data |
| `CONTAINS SQL` | Routine executes SQL that neither reads nor writes table data per this classification |

These characteristics describe **data-access behavior**, not whether the function is deterministic.

### 35.4. MySQL Stored Functions Can Mutate Data, with Restrictions

Unlike SQL Server T-SQL UDFs, MySQL stored functions can modify data in certain scenarios under strict rules.

Notable MySQL restrictions:

- Stored functions cannot execute arbitrary transaction-control statements like `COMMIT`/`ROLLBACK`.
- Stored functions cannot return result sets from bare `SELECT` statements without `INTO` like procedures can.
- Stored functions cannot modify a table already being used by the calling SQL statement under restricted conditions.
- Prepared/dynamic SQL and certain statement types are restricted inside stored functions.
- Binary logging/replication may enforce extra declarations or privileges to prevent unsafe replay.

**Because MySQL permits more than SQL Server in some respects does not mean it behaves like PostgreSQL with different syntax.**

### 35.5. Binary Logging and Determinism

A nondeterministic or side-effecting routine can compromise **statement-based replication** safety.

When designing replication, account for binlog format, routine policies, and MySQL version logging rules. Never falsely mark `DETERMINISTIC` just to satisfy a function-creation check.

### 35.6. Procedures Remain Better for Write Workflows

When business logic needs multi-step DML, error handling, transaction control, and explicit outputs, a stored procedure is far clearer than hiding writes inside a `SELECT` expression.

---

## 36. Oracle: Oracle Does Not Prove DETERMINISTIC for You

Oracle supports the `DETERMINISTIC` keyword on functions in eligible contexts.

Conceptual PL/SQL example:

```sql
CREATE OR REPLACE FUNCTION lesson_price_with_vat(
    p_amount IN NUMBER
)
RETURN NUMBER
DETERMINISTIC
IS
BEGIN
    RETURN ROUND(p_amount * 1.10, 2);
END;
/
```

### 36.1. Author's Responsibility

Oracle trusts the `DETERMINISTIC` declaration for certain optimizations and function-based indexes; it does not formally prove the function body is truly deterministic.

Never casually label functions using `SYSDATE`, `SYSTIMESTAMP`, sequences, mutable lookup tables, or session state as deterministic.

### 36.2. Function-Based Indexes

Oracle provides function-based indexes with determinism requirements on user-defined expressions. Misdeclaring determinism causes indexes to store values inconsistent with current semantics.

### 36.3. Functions with DML Called from SELECT

In Oracle, calling a PL/SQL function containing DML from an ordinary `SELECT` statement can be rejected by Oracle's side-effect rules (errors prohibiting **DML operations inside a query**).

A function may execute DML in other valid PL/SQL contexts, so never assume “creating the function succeeded” means it can write data from any `SELECT`.

### 36.4. Autonomous Transactions Are a Cautious Exception

Oracle provides `PRAGMA AUTONOMOUS_TRANSACTION` in PL/SQL, allowing an execution block to run an independent transaction where supported.

If used to write audit logs from a query-invoked function, remember that the autonomous transaction **commits even if the outer transaction rolls back**. It is not a simple trick to “bypass” side-effect restrictions while keeping atomicity.

### 36.5. RESULT_CACHE Is Not the Same as DETERMINISTIC

Oracle's result cache has its own rules and invalidation conditions. Marking a function deterministic does not automatically enable identical or indefinite result caching.

Verify dependency/invalidation behavior and Oracle version before relying on caching over changing data.

---

## 37. SQLite: Deterministic User-Defined Functions

SQLite lets applications register user-defined functions (UDFs) with appropriate characteristic flags.

Python example using `sqlite3` as the host interface to SQLite:

```python
import sqlite3

connection = sqlite3.connect(":memory:")

def price_with_vat(amount):
    if amount is None:
        return None
    return round(amount * 1.10, 2)

connection.create_function(
    "price_with_vat",
    1,
    price_with_vat,
    deterministic=True
)

value = connection.execute(
    "SELECT price_with_vat(?)",
    (100.0,)
).fetchone()[0]

print(value)
```

This illustrates the registration flag; Python binary `float` is unsuitable for exact production money math where strict decimal rounding is required.

### 37.1. Where Does SQLite Use the Deterministic Flag?

SQLite restricts nondeterministic functions in schema contexts requiring stable results, including:

- `CHECK` constraint expressions.
- Partial index predicates.
- Expression index expressions.
- Generated column expressions.

In those contexts, an application-created UDF must be flagged appropriately **and actually uphold the contract**.

### 37.2. Misflagging Can Corrupt Stored Data or Indexes

If a UDF reads the clock or an external table/cache yet is registered as deterministic, stored indexes or generated columns become stale when results change.

Passing `deterministic=True` does not turn a Python function into a pure function.

### 37.3. Do Not Treat Deterministic as Guaranteed Memoization

SQLite can optimize based on the deterministic flag, yet makes no universal promise that every identical call is evaluated once and cached across all query shapes.

### 37.4. SQLite Has No PostgreSQL-Style Stored Procedures

Custom functions and side effects in SQLite flow through host application APIs, triggers, and direct DML statements. Never copy `CREATE FUNCTION ... LANGUAGE plpgsql` into SQLite.

---

## 38. Comparison Table of Restrictions Across DBMSs

| Topic | PostgreSQL | SQL Server | MySQL | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| Function property labels | `IMMUTABLE/STABLE/VOLATILE` | Deterministic metadata, `SCHEMABINDING`, and UDF rules | `DETERMINISTIC/NOT DETERMINISTIC` and SQL DATA characteristics | `DETERMINISTIC`, PL/SQL / result-cache rules | Deterministic flag at UDF registration |
| Data-writing functions | Allowed with `VOLATILE` in valid contexts | T-SQL UDFs restrict modifying DB state | Allowed in certain cases, with restrictions | Allowed in PL/SQL contexts; restricted from SQL queries | Via callback/extension mechanisms; no PG-style SQL stored functions |
| Procedures for DML | `CREATE PROCEDURE ... CALL` | `CREATE PROCEDURE ... EXEC` | `CREATE PROCEDURE ... CALL` | `CREATE PROCEDURE` / PL/SQL call | No equivalent core stored procedures |
| Functions in expression indexes | Requires appropriate immutability | Computed/indexed view and determinism rules | Version-dependent generated column / index rules | Function-based indexes require matching properties | Deterministic-only in restricted schema contexts |
| Is a table-reading function immutable? | No, typically `STABLE`/`VOLATILE` | Depends on metadata and conditions | Not deterministic merely for being read-only | Not deterministic merely for being read-only | Never flag deterministic if reading mutable tables |
| Side effects and rollback | Tables are transactional; sequences are an exception | Per transaction / specific side effect | Per storage engine / routine / transaction | Per transaction; autonomous transactions are independent | Per transaction / external callback |
| Call count inside SELECT | Never use as a side-effect protocol | Never use as a side-effect protocol | Never use as a side-effect protocol | Never use as a side-effect protocol | Never use as a side-effect protocol |

**There is no single set of syntax and restrictions shared by all DBMSs.** Before writing production functions, read the docs for your exact **DBMS, version, routine language, and call context**.

## 39. Choosing Functions, Procedures, Triggers, or Direct DML

| Need | Typically Best Fit |
| --- | --- |
| Compute VAT from input argument | Pure function / SQL expression |
| Normalize an identifier string | Pure function with accurate determinism |
| Read order status by key | Direct `SELECT` or read-only function if justified |
| Transition order `NEW → PAID` | Guarded `UPDATE ... WHERE`, optionally wrapped in a DBMS-appropriate procedure/function |
| Transition status and audit in one transaction | DML `RETURNING/OUTPUT` or controlled procedure/trigger |
| Audit every write path into a table | Trigger / dedicated auditing feature |
| Generate IDs from a sequence | Sequence / identity with awareness of gaps/rollbacks |
| Send email after order payment | Transactional outbox + post-commit worker instead of external calls ignoring rollback |
| Index a computed expression | Truly immutable function satisfying DBMS rules |
| Display current timestamp | Properly categorized time function, never labeled immutable |
| Multi-table, multi-step workflow with error handling | Stored procedure or application service with transactions |

### 39.1. No One Choice Fits Every Problem

When a pure calculation runs over millions of rows, wrapping it in a function aids reuse yet still requires benchmarking.

When write workflows grow complex, procedures help organize logic yet never replace locking, row-count checks, and transactions.

When auditing is mandatory across every writer, triggers help enforce coverage yet add lock and latency costs that must be managed.

---

## 40. Common Anti-Patterns

### 40.1. Marking IMMUTABLE Just to Create an Index

**Wrong:** A function reads an exchange-rate table yet is declared `IMMUTABLE` so PostgreSQL accepts an expression index.

**Risk:** Index keys become stale whenever exchange rates update.

**Alternative:** Pass explicit rates/rate versions as inputs and design an appropriate indexing strategy.

### 40.2. Using SELECT to Perform Updates via a Function

**Wrong:** `SELECT mark_paid(order_id) FROM orders WHERE ...` as a batch update.

**Risk:** Evaluation count/order, retries, and side effects are hard to control.

**Alternative:** `UPDATE ... WHERE ... RETURNING` or a procedure.

### 40.3. Believing STABLE Means Cached Forever in a Transaction

**Wrong:** Assuming a table-reading function never changes within a transaction because it is `STABLE`.

**Risk:** Misunderstanding snapshot scope and statement timing.

**Alternative:** Read the volatility and isolation documentation for your version.

### 40.4. Using random() as a Business Grouping Key

**Wrong:** Using `random()` output as a stable entity identifier.

**Risk:** The same entity gets multiple keys and reports are non-reproducible.

**Alternative:** Use deterministic business keys or properly generated IDs.

### 40.5. Expecting Rollback to Undo Sequence Values

**Wrong:** Relying on sequence-generated IDs to remain gapless after failed transactions.

**Risk:** Broken numbering expectations.

**Alternative:** Separate sequences from gapless statutory document-numbering mechanisms.

### 40.6. Catching Audit Errors and Returning Success Anyway

**Wrong:** `UPDATE` succeeds while the audit failure is silently swallowed.

**Risk:** Missing audit trail.

**Alternative:** Enforce clear transaction atomicity and error policies.

### 40.7. Mislabeling Deterministic in MySQL/Oracle/SQLite

**Wrong:** Declaring a clock- or table-reading function deterministic.

**Risk:** Optimizer, indexes, caches, and replication rely on broken assumptions.

**Alternative:** Declare determinism only after verifying every dependency.

### 40.8. Neglecting SECURITY DEFINER Privileges

**Wrong:** High-privilege function with an unsafe `search_path` or `PUBLIC` execute access.

**Risk:** Out-of-scope data exposure or mutation.

**Alternative:** Schema-qualify objects, pin safe `search_path`, enforce least privilege.

### 40.9. Calling a Scalar Function to Re-Query a Table Per Row

**Wrong:** A 1-million-row `SELECT` invokes a lookup function executing a separate SQL query per row.

**Risk:** Massive repeated lookups and poor optimization.

**Alternative:** Use a `JOIN` / set-based query where appropriate and verify with `EXPLAIN`.

### 40.10. Changing an IMMUTABLE Function Body While Forgetting Its Index

**Wrong:** Modifying the formula inside an indexed function without refreshing stored index keys.

**Risk:** Index reflects the old formula.

**Alternative:** Plan controlled `REINDEX`/rebuild migrations.

### 40.11. Firing External Side Effects Before COMMIT

**Wrong:** Sending a webhook while the transaction can still roll back.

**Risk:** External systems observe events that never committed in the database.

**Alternative:** Use a transactional outbox and publish post-commit.

### 40.12. Confusing Deterministic with Idempotent

**Wrong:** Assuming a function returning `TRUE` twice is safe to replay.

**Risk:** Audit logs or counters may increment twice.

**Alternative:** Inspect **state transitions and side effects**, not just the return value.

---

## 41. Guided Practice Exercises with Solutions

PostgreSQL exercises use the tables and functions from Sections 4–7. Run data-modifying exercises inside transactions and roll back so you can repeat from baseline data.

### Exercise 1. Classifying the VAT Function

```sql
SELECT lesson_price_with_vat(200.00);
```

**Answer:** Pure calculation over `NUMERIC` with a fixed multiplier, declared `IMMUTABLE`. Result is `220.00`.

### Exercise 2. Order Status Lookup Function

```sql
SELECT lesson_get_order_status(101);
```

**Answer:** From baseline data, returns `NEW`. Declared `STABLE` because it reads table state; it is not immutable across future statements.

### Exercise 3. Which Category Does the Mutating Function Belong To?

```sql
SELECT lesson_mark_paid(101);
```

**Answer:** A `VOLATILE` function with side effects: updates an order and potentially inserts an audit row. Not a read-only `SELECT`.

### Exercise 4. Calling Twice

```sql
BEGIN;
SELECT lesson_mark_paid(101);
SELECT lesson_mark_paid(101);
ROLLBACK;
```

**Answer:** From baseline data, the first call returns `TRUE` and the second returns `FALSE` due to `status = 'NEW'`. Calling twice does not create two audit events here unless another operation resets the status in between.

### Exercise 5. Same Arguments: Does a Table-Reading Function Always Return the Same Result?

**Question:** `lesson_get_order_status(101)` is called before and after another transaction commits an `UPDATE`.

**Answer:** Not necessarily. PostgreSQL's statement-level stability does not promise immutability across separate statements or transactions.

### Exercise 6. Classifying random()

```sql
SELECT random();
```

**Answer:** `VOLATILE`. It does not return a fixed constant result from fixed arguments.

### Exercise 7. Comparing now() and clock_timestamp()

**Question:** Inside the same transaction, two calls run a few seconds apart. Which stays at the transaction start time, and which reflects the real-time clock at evaluation?

**Answer:** `now()`/`transaction_timestamp()` keep the transaction start time; `clock_timestamp()` advances with wall-clock time.

### Exercise 8. Does a Sequence Roll Back Issued Numbers?

```sql
BEGIN;
SELECT nextval('lesson_fn_ticket_seq');
ROLLBACK;
```

**Answer:** No. Sequences do not reclaim issued values merely because a transaction rolled back.

### Exercise 9. Can a CURRENT_DATE Function Be Declared IMMUTABLE?

**Answer:** Behaviorally wrong. The current date changes over time and depends on session context; labeling it immutable makes a false promise.

### Exercise 10. Can a Side-Effecting Function Be Used in an Expression Index?

**Answer:** No under PostgreSQL's immutability rules. Functions that write data or read mutable state are ineligible for expression index keys.

### Exercise 11. Creating a Valid Index on a Pure Function

```sql
CREATE INDEX lesson_fn_vat_practice_idx
ON lesson_fn_orders (
    lesson_price_with_vat(amount)
);
```

**Answer:** The VAT function is designed and declared `IMMUTABLE`, satisfying index volatility rules. Whether the DBMS actually uses the index in a given query still depends on the query plan.

### Exercise 12. Why Shouldn't CHECK Read a Credit-Limits Table?

**Answer:** Credit limits can change without existing rows being updated, so the database would not automatically re-validate `CHECK` on previously inserted rows. `CHECK` should express row-local invariants.

### Exercise 13. Can a Column DEFAULT Use clock_timestamp()?

**Answer:** Yes, because defaults are evaluated at row creation time per DBMS rules. That does not mean `clock_timestamp()` is immutable.

### Exercise 14. Choosing How to Update Multiple Orders

**Task:** Transition all `NEW` orders for customer 1 to `PAID` and return their IDs.

```sql
BEGIN;

UPDATE lesson_fn_orders
SET status = 'PAID'
WHERE customer_id = 1
  AND status = 'NEW'
RETURNING order_id, status;

ROLLBACK;
```

**Answer:** One row for order `101`. No side-effecting function in `SELECT` is needed.

### Exercise 15. Auditing the Exact Rows Updated

```sql
BEGIN;

WITH changed AS (
    UPDATE lesson_fn_orders
    SET status = 'PAID'
    WHERE customer_id = 2
      AND status = 'NEW'
    RETURNING order_id
)
INSERT INTO lesson_fn_audit(order_id, event_type)
SELECT order_id, 'MARK_PAID'
FROM changed
RETURNING order_id, event_type;

ROLLBACK;
```

**Answer:** One event for order `103` from baseline data. Both the `UPDATE` and audit `INSERT` roll back together in the same transaction.

### Exercise 16. Does Returning TRUE Prove COMMIT Happened?

**Answer:** No. The enclosing transaction can still roll back; a function return value never guarantees durability.

### Exercise 17. Can a SQL Server T-SQL UDF Update a User Table?

**Answer:** No, regular T-SQL UDFs are barred from modifying user table state. Use a stored procedure or direct DML with transactions.

### Exercise 18. Does MySQL Formally Verify DETERMINISTIC?

**Answer:** No, it does not exhaustively verify the body. The author must uphold the contract; meanwhile `READS SQL DATA`/`MODIFIES SQL DATA` describe SQL interaction rather than proving determinism.

### Exercise 19. Is an Oracle DML Function Always Valid Inside SELECT?

**Answer:** No. Oracle restricts DML inside functions called from SQL queries; autonomous transactions are a separate feature carrying independent-commit risks.

### Exercise 20. What Does SQLite's Deterministic Flag Guarantee?

**Answer:** It declares to SQLite that the function may be used in schema contexts requiring stable outputs and certain optimizations. It **does not verify that the Python/UDF body is truly pure**, nor does it guarantee caching of every call.

### Exercise 21. Distinguishing Idempotent from Deterministic

**Scenario:** A function sets `status='PAID'` conditioned on `status='NEW'`. First call returns `TRUE`, second returns `FALSE`.

**Answer:** The operation is idempotent regarding final state, yet the function is not deterministic because its output depends on table state and it causes side effects.

### Exercise 22. Trap with ORDER BY random()

```sql
SELECT order_id
FROM lesson_fn_orders
ORDER BY random()
LIMIT 2;
```

**Answer:** Result order changes across runs; the query has no stable ordering. Fine for intentional random sampling, unsuitable for deterministic pagination.

### Exercise 23. Does a Table-Reading Function Fit an Expression Index?

**Scenario:** `get_customer_segment(customer_id)` reads a live segments table.

**Answer:** Do not declare it `IMMUTABLE` if the segments table can change. An expression index built on a false immutability claim goes stale when source rows change.

### Exercise 24. Changing an IMMUTABLE Function's Formula

**Question:** An expression index uses `lesson_price_with_vat(amount)`. Later the VAT formula changes. What must you watch out for?

**Answer:** Stored index keys still reflect the old formula. Plan a migration with `REINDEX`/index rebuild, not merely `CREATE OR REPLACE FUNCTION`.

### Exercise 25. Side-Effecting Functions and EXPLAIN ANALYZE

```sql
EXPLAIN ANALYZE
SELECT lesson_mark_paid(101);
```

**Answer:** In PostgreSQL, `EXPLAIN ANALYZE` actually executes the query and triggers the `UPDATE`/audit inside the function. Never run it on production thinking it is “just inspecting” the plan.

### Exercise 26. Managing Privileges on a Mutating Function

**Question:** A `SECURITY DEFINER` function can `UPDATE` a sensitive table. Which safeguards should you verify?

**Answer:** Least-privileged owner, restricted `GRANT EXECUTE`, schema-qualified objects, safe `search_path`, parameter validation, SQL injection/RLS checks, and auditing.

### Exercise 27. Pure Function Left as VOLATILE

**Question:** A function simply computes `a + b` with no volatility clause. What is PostgreSQL's default, and what is the impact?

**Answer:** It defaults to `VOLATILE`. Logical results remain identical, yet the optimizer misses optimizations that an accurate `IMMUTABLE` label enables.

### Exercise 28. Using a STABLE Function in a Generated Column?

**Question:** A function returns a current limit by reading a table and is declared `STABLE`. Should it be used in a PostgreSQL stored generated column?

**Answer:** No. Generated column expressions require immutability, and limits stored in another table can change without touching the row containing the generated column.

### Exercise 29. Same Return Value While Counter Increments

**Scenario:**

```text
f() -> TRUE, counter 1
f() -> TRUE, counter 2
```

**Answer:** Returning identical values does not prove a function is side-effect-free. Never treat returning `TRUE` as proof of idempotence.

### Exercise 30. Choosing the Right Tool for Three Needs

| Requirement | Well-Founded Choice |
| --- | --- |
| Compute VAT from input amount | Pure function, `IMMUTABLE` if contract holds |
| Confirm payment and write audit | `UPDATE/RETURNING`, procedure, or `VOLATILE` function in clear transaction |
| Send webhook after state commits | Transactional outbox + post-commit worker |

---

## 42. Design Checklist Before Deploying an SQL Function

Before creating a function, ask yourself:

1. **What are the inputs?** Do parameters supply everything needed, or must the function read external state?
2. **What is the return value?** Scalar, row set, updated row count, or business status?
3. **Are there side effects?** `UPDATE/INSERT/DELETE`, sequences, logs, network calls, session state?
4. **Do identical parameters within the same statement always yield the same result?**
5. **Can identical parameters in a different transaction yield a different result?**
6. **Does it depend on clocks, time zones, collations, lookup tables, or settings?**
7. **Which DBMS and version are targeted?**
8. **Where will the function be called?** `SELECT`, `WHERE`, `JOIN`, index, generated column, `CHECK`, `DEFAULT`, trigger, or procedure?
9. **Is the determinism/volatility label permitted and accurate?**
10. **Might the optimizer inline, fold, cache, or re-evaluate it differently?**
11. **Must execution count be strictly guaranteed?** If so, use explicit DML/transactions and idempotency protocols rather than arbitrary SQL expressions.
12. **Do all side effects roll back cleanly?**
13. **Are there concurrency, locking, or versioning risks?**
14. **Is auditing or a transactional outbox needed?**
15. **Does it require elevated privileges beyond the caller?** If so, tighten `SECURITY DEFINER`/`EXECUTE` controls.
16. **What is the performance impact across large row sets?**
17. **If the function body changes, must any indexes or cached results be rebuilt?**
18. **If replayed after a timeout, are state and side effects safe?**

### 42.1. Simple Decision Flow

```mermaid
flowchart TD
    A["Need reusable SQL logic"] --> B{"Does it mutate state?"}
    B -->|Yes| C["DML / procedure / permitted write function"]
    C --> D["Transactions + concurrency + idempotency"]
    B -->|No| E{"Does it read mutable state?"}
    E -->|Yes| F["Read-only function; STABLE/VOLATILE per DBMS"]
    E -->|No| G["Pure calculation; consider IMMUTABLE/DETERMINISTIC"]
    F --> H["Check index/schema limits and snapshots"]
    G --> I["Eligible for optimization/indexing per contract"]
    D --> J["Verify commit boundaries and external side effects"]
```

This diagram is a design guide, not a literal 1-to-1 translation across DBMSs.

---

## 43. Quick Reference Table

| Question | Answer |
| --- | --- |
| Is a function with no INSERT/UPDATE definitely deterministic? | **No**; it may read time, random generators, or tables |
| Is a function returning the same value definitely free of side effects? | **No**; it may write logs or increment counters |
| What is PostgreSQL's default volatility? | `VOLATILE` |
| What should pure parameter-only PostgreSQL functions consider? | `IMMUTABLE` when the contract truly holds |
| What can table-reading functions be? | Typically `STABLE` or `VOLATILE` depending on behavior |
| What must DML functions in PostgreSQL be? | `VOLATILE` |
| Is PostgreSQL `now()` permanently immutable? | No, it holds the transaction timestamp; not `IMMUTABLE` |
| What is `clock_timestamp()`? | `VOLATILE`, reading the live wall clock |
| Does `nextval()` have side effects? | Yes, advances the sequence and does not roll back issued numbers |
| What do PostgreSQL expression indexes require? | Expressions/functions satisfying `IMMUTABLE` |
| Is `STABLE` enough for a stored generated column? | No under PostgreSQL generated-column rules |
| Is a function in `WHERE` guaranteed to run once per row? | Never rely on it as a side-effect protocol |
| Is `SELECT` on a mutating function as safe as a read-only `SELECT`? | No; it can execute DML |
| Can SQL Server T-SQL UDFs `UPDATE` user tables? | Restricted; typically use stored procedures |
| Does MySQL fully verify `DETERMINISTIC`? | No; it is a declaration by the routine author |
| Can Oracle functions run DML when called from `SELECT`? | Restricted; understand the calling context |
| Can SQLite deterministic UDFs be used in indexes? | Yes in eligible versions/cases when the contract truly holds |
| Does `IMMUTABLE` mean idempotent? | No |
| Does a function returning `TRUE` mean the transaction committed? | No |
| Do external side effects roll back with SQL? | Never assume so |
| What do high-privilege functions require? | Least privilege, controlled `EXECUTE`/`search_path`, auditing |
| What is needed when changing an indexed function's body? | Plan `REINDEX`/rebuild and migration |

**Conclusion:** When mastering **procedures and functions** in SQL, never treat every function like a simple mathematical formula. Some functions are pure, some read mutable state, some depend on time or randomness, and some actively mutate data. PostgreSQL uses `IMMUTABLE`, `STABLE`, and `VOLATILE` to convey vital promises to the optimizer and execution engine, while other DBMSs enforce their own rules and restrictions. Picking the wrong label breaks assumptions around indexes, generated columns, caching, and query results; hiding side effects inside `SELECT` introduces bugs around execution counts, retries, privileges, and transactions. Reliable engineering means **classifying function behavior accurately, using explicit DML or procedures for write workflows, controlling commits and idempotency, and declaring determinism only on solid grounds**.
