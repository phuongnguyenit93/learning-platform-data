# Cursors: Declaring, Opening, Fetching, Closing, and Releasing

An SQL query normally returns an entire **result set**: `SELECT` finds matching rows, the database builds the result, and the program receives those rows. Sometimes, however, a procedure must process data **row by row sequentially**—for example, iterating over orders, inspecting each order's status, and writing a log entry per record. In such situations you may encounter a **cursor** (*query cursor*).

A cursor is not a C/C++ "memory pointer." It is a **query execution state/object** that allows a program to maintain a position within a result set and read rows incrementally. Proper cursor usage also ties directly into transactions, database connections, and resource cleanup.

This lesson belongs to the **Procedures and Functions** chapter of the **Database SQL** module. After completing it, you should understand:

- How a cursor is **declared, opened, read via `FETCH`, closed, and released**.
- The difference between **SQL cursors** (`DECLARE CURSOR` then `FETCH`) and **PL/pgSQL cursors** (`DECLARE` variable, `OPEN`, `FETCH ... INTO`, `CLOSE`).
- How to use `FOUND`, `record`, parameterized cursors, dynamic cursors, and `FOR` loops that manage opening/closing automatically.
- Why ordinary cursors are **scoped to a session/transaction**, when `WITH HOLD` is an exception, and what happens on `COMMIT` or `ROLLBACK`.
- When row-by-row processing makes sense versus when a **set-based** SQL statement is safer and faster.
- How to avoid holding resources open too long in procedures, Java/JDBC applications, and SQL clients.

The main examples use **PostgreSQL**. MySQL, SQL Server, Oracle, and drivers each have their own cursor models; do not copy PL/pgSQL syntax verbatim into other DBMSs.

> **Core principle:** A cursor is **a mechanism for consuming query results**, not a way to make SQL automatically faster or safer. Every cursor must have an **explicit lifecycle** and a **clear owner responsible for closing it**.

## 1. Set-Based Queries vs. Row-by-Row Processing

SQL is fundamentally **set-oriented**. You describe what you want to retrieve or modify:

```sql
SELECT order_id, amount
FROM orders
WHERE status = 'PAID'
ORDER BY order_id;
```

The database can optimize scanning, filtering, joining, and sorting across the entire result set.

With a cursor, a program steps through results like this:

```text
SELECT query
       │
       ▼
    Open cursor
       │
       ├─ FETCH 1 → first row → process
       ├─ FETCH 2 → second row → process
       ├─ FETCH 3 → third row → process
       ├─ ...
       └─ FETCH exhausted → close cursor
```

### 1.1. Why Use a Cursor?

Valid use cases include:

1. Iterating row by row inside a **procedure** when each row requires multi-branch logic difficult to express cleanly in a single SQL statement.
2. Consuming a **large result set in chunks** rather than loading every row into application memory at once.
3. Maintaining position when an interactive application needs to `FETCH` incrementally over the same session.
4. Iterating over records with an operation tied to the **current row**, such as positioned updates with `WHERE CURRENT OF` under eligible conditions.

However, a bulk status transition:

```sql
UPDATE orders
SET status = 'ARCHIVED'
WHERE status = 'PAID'
  AND ordered_at < DATE '2025-01-01';
```

ordinarily **does not need a cursor**. A single set-based `UPDATE` lets the database plan and apply changes in SQL without issuing thousands of individual statements.

### 1.2. Cursors Do Not Mean Asynchronous Processing

`FETCH NEXT` simply advances through an already-opened query. It does not spawn a background job, start a new transaction, save durable checkpoints across deployments, or resume automatically after a connection drops.

## 2. Standard Cursor Lifecycle

Conceptually, the lifecycle consists of five stages:

```text
       ┌────────────┐
       │ 1. DECLARE │  Define cursor / cursor variable
       └──────┬─────┘
              ▼
       ┌────────────┐
       │ 2. OPEN    │  Create readable query execution state
       └──────┬─────┘
              ▼
       ┌────────────┐
       │ 3. FETCH   │  Read rows, advance position
       └──────┬─────┘
              │
        ┌─────┴──────┐
        │ More rows? │
        └──┬──────┬──┘
          Yes    No
           │      │
           └──┐   ▼
              │ ┌────────────┐
              └─│ 4. CLOSE   │  End cursor
                └──────┬─────┘
                       ▼
                ┌────────────┐
                │ 5. RELEASE │  Resources reclaimed
                └────────────┘
```

This diagram shows the **general concept**, not five distinct SQL statements in every DBMS. In PostgreSQL:

- **SQL cursor:** `DECLARE name CURSOR FOR SELECT ...` both defines **and opens** the cursor at the SQL level, followed by `FETCH`, `MOVE`, and `CLOSE`. There is no matching SQL `OPEN name` command.
- **PL/pgSQL cursor:** `DECLARE` declares the cursor variable, and inside `BEGIN ... END` you execute `OPEN`, `FETCH ... INTO`, and `CLOSE`.
- **Releasing:** `CLOSE` releases the cursor's portal state/resources; additionally, ordinary cursors automatically expire when the transaction ends. PostgreSQL does not require a separate `FREE CURSOR` command after `CLOSE`.

### 2.1. "Declared" Does Not Always Mean "Open"

This is one of the easiest points to confuse because both SQL and PL/pgSQL use the keyword `DECLARE`:

| Context | Declare | Open | Fetch | Close |
|---|---|---|---|---|
| PostgreSQL SQL | `DECLARE c CURSOR FOR ...` | Already created/opened with `DECLARE` | `FETCH NEXT FROM c` | `CLOSE c` |
| PL/pgSQL | `DECLARE c CURSOR FOR ...;` | `OPEN c;` | `FETCH c INTO var;` | `CLOSE c;` |
| Unbound PL/pgSQL `refcursor` | `DECLARE c refcursor;` | `OPEN c FOR SELECT ...;` | `FETCH c INTO var;` | `CLOSE c;` |
| PL/pgSQL `FOR record IN SELECT` | No named cursor declaration needed | Managed automatically | Loops over `record` | Closed automatically on normal exit |

**Do not copy** `OPEN c;` into a standalone SQL editor expecting PostgreSQL SQL to interpret it the same way as PL/pgSQL.

## 3. Preparing Practice Data

We will use a **PostgreSQL temporary table**, which exists for the duration of the practice session. Never use production data to test cursor-based reading, locking, and updating.

### 3.1. Creating the Orders Table

```sql
CREATE TEMP TABLE cursor_lab_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('PAID', 'PENDING', 'CANCELLED')),
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    ordered_at TIMESTAMPTZ NOT NULL,
    processed_at TIMESTAMPTZ
);
```

### 3.2. Sample Data

```sql
INSERT INTO cursor_lab_orders
    (order_id, customer_id, status, amount, ordered_at)
VALUES
    (1001, 10, 'PAID',      150, TIMESTAMPTZ '2026-07-01 09:00:00+07'),
    (1002, 10, 'PENDING',    90, TIMESTAMPTZ '2026-07-02 09:00:00+07'),
    (1003, 20, 'PAID',      320, TIMESTAMPTZ '2026-07-03 09:00:00+07'),
    (1004, 20, 'PAID',      110, TIMESTAMPTZ '2026-07-04 09:00:00+07'),
    (1005, 30, 'CANCELLED',  75, TIMESTAMPTZ '2026-07-05 09:00:00+07'),
    (1006, 10, 'PAID',      500, TIMESTAMPTZ '2026-07-06 09:00:00+07'),
    (1007, 40, 'PENDING',   240, TIMESTAMPTZ '2026-07-07 09:00:00+07'),
    (1008, 40, 'PAID',      275, TIMESTAMPTZ '2026-07-08 09:00:00+07'),
    (1009, 30, 'PAID',       40, TIMESTAMPTZ '2026-07-09 09:00:00+07'),
    (1010, 50, 'PENDING',   600, TIMESTAMPTZ '2026-07-10 09:00:00+07'),
    (1011, 50, 'PAID',      125, TIMESTAMPTZ '2026-07-11 09:00:00+07'),
    (1012, 60, 'PAID',      180, TIMESTAMPTZ '2026-07-12 09:00:00+07');
```

Total of **12 orders**:

| Status | Count | `order_id` values |
|---|---:|---|
| `PAID` | 8 | 1001, 1003, 1004, 1006, 1008, 1009, 1011, 1012 |
| `PENDING` | 3 | 1002, 1007, 1010 |
| `CANCELLED` | 1 | 1005 |

Total `amount` of the eight `PAID` orders is **1700**.

### 3.3. Inspecting Source Data

```sql
SELECT order_id, customer_id, status, amount
FROM cursor_lab_orders
ORDER BY order_id;

SELECT status, COUNT(*) AS order_count,
       SUM(amount) AS total_amount
FROM cursor_lab_orders
GROUP BY status
ORDER BY status;
```

A set-based `SELECT` like this is the simplest way to compute sums. We use cursors below to **learn their lifecycle**, not to advocate replacing `SUM` with loops.

### 3.4. Note on `TEMP` Tables

A PostgreSQL temporary table **belongs to the connection session that created it**. Opening another connection will not expose `cursor_lab_orders` on the new connection. To compare two sessions, use a regular shared table in a dedicated sandbox environment.

If you run an example with `COMMIT` that modifies sample data, open a **new session** to recreate the table and rows; `ROLLBACK` cannot undo a committed transaction.

## 4. SQL Cursors: `DECLARE`, `FETCH`, `CLOSE`

This is the shortest example illustrating PostgreSQL SQL-level cursors. Run the **entire block** on a single connection:

```sql
BEGIN;

DECLARE cur_paid NO SCROLL CURSOR FOR
SELECT order_id, customer_id, amount
FROM cursor_lab_orders
WHERE status = 'PAID'
ORDER BY order_id;

FETCH NEXT FROM cur_paid;
-- Row 1001, customer 10, amount 150.

FETCH NEXT FROM cur_paid;
-- Row 1003, customer 20, amount 320.

CLOSE cur_paid;

COMMIT;
```

### 4.1. The `DECLARE` Step

```sql
DECLARE cur_paid NO SCROLL CURSOR FOR
SELECT ...
```

In **PostgreSQL SQL syntax**, this creates and opens a cursor named `cur_paid` for the query. Unlike PL/pgSQL's `DECLARE` section, it does not merely define an uninitialized variable.

`NO SCROLL` specifies forward-only traversal without backward movement. The cursor name is scoped to its **connection session**.

### 4.2. The `FETCH` Step

```sql
FETCH NEXT FROM cur_paid;
```

reads the **next row** from the current cursor position. After each successful fetch, the cursor position advances.

### 4.3. The `CLOSE` Step

```sql
CLOSE cur_paid;
```

closes the cursor and frees its portal state/resources. Afterward, you cannot issue `FETCH` against `cur_paid` unless you declare/open a new cursor with that name.

### 4.4. Role of the Transaction

In PostgreSQL, a regular SQL cursor **without `WITH HOLD`** must live inside an explicit transaction to continue fetching across multiple statements. When the transaction ends, the cursor ceases to exist.

Avoid writing:

```sql
-- Invalid lifecycle illustration, DO NOT run in practice.
BEGIN;
DECLARE cur_paid CURSOR FOR SELECT order_id FROM cursor_lab_orders;
COMMIT;
FETCH NEXT FROM cur_paid;  -- Ordinary cursor has already expired.
```

Attempting `FETCH` after a cursor expires throws an error and puts an open PostgreSQL transaction into an aborted state. Respect the lifecycle rather than triggering errors intentionally on a busy session.

## 5. Fetching Multiple Rows at Once: `FETCH FORWARD n`

`FETCH` does not have to retrieve only one row at a time. With an SQL cursor:

```sql
BEGIN;

DECLARE cur_paid CURSOR FOR
SELECT order_id, amount
FROM cursor_lab_orders
WHERE status = 'PAID'
ORDER BY order_id;

FETCH FORWARD 3 FROM cur_paid;
-- 1001, 1003, 1004.

FETCH FORWARD 3 FROM cur_paid;
-- 1006, 1008, 1009.

FETCH FORWARD 3 FROM cur_paid;
-- 1011, 1012: only 2 rows left.

FETCH NEXT FROM cur_paid;
-- No more rows.

CLOSE cur_paid;
COMMIT;
```

### 5.1. A Batch May Return Fewer Than `n` Rows

`FETCH FORWARD 3` means "retrieve **up to** the next three rows," not a guarantee of always getting three. Near the end of the result set, only two, one, or zero rows may remain.

### 5.2. Benefits of Batched Fetching

Batched fetching reduces application–database network round-trips, especially for large results. A program can process **100, 500, or 1,000 rows** per batch without holding millions of rows in application memory.

However, batch size is not "bigger is always better." It impacts memory, transaction hold duration, network transfer, response latency, and the cost of stopping early on error.

### 5.3. `FETCH ALL` Reads Everything Remaining

```sql
FETCH ALL FROM cur_paid;
```

returns **all remaining rows** from the cursor's current position. For massive result sets, this defeats the memory benefits of batched consumption.

**A cursor does not automatically save memory if you call `FETCH ALL` and pull the entire result set at once.**

## 6. Current Position and `MOVE`

`MOVE` repositions the cursor **without returning row data** like `FETCH`.

```sql
BEGIN;

DECLARE cur_paid CURSOR FOR
SELECT order_id, amount
FROM cursor_lab_orders
WHERE status = 'PAID'
ORDER BY order_id;

FETCH NEXT FROM cur_paid;
-- 1001.

MOVE FORWARD 2 FROM cur_paid;
-- Skips 1003 and 1004 in cursor position.

FETCH NEXT FROM cur_paid;
-- 1006.

CLOSE cur_paid;
ROLLBACK;
```

### 6.1. `MOVE` Does Not Process Skipped Rows

With `MOVE FORWARD 2`, the program **does not receive** `1003` or `1004` to process. It is strictly a cursor-positioning command.

### 6.2. Cursors Have No Deterministic Order Without `ORDER BY`

```sql
DECLARE c CURSOR FOR
SELECT order_id FROM cursor_lab_orders;
```

does not guarantee the first row is `1001`. Skipping "two rows" only makes business sense if the query defines a **deterministic sort order**, such as:

```sql
ORDER BY order_id
```

When sorting by timestamp where `ordered_at` values can tie, include a tie-breaker key such as `order_id`.

## 7. `SCROLL` and `NO SCROLL`: Forward, Backward, and Positioned Reads

A cursor that only reads sequentially should prefer **forward-only** behavior. When backward reads or arbitrary jumps are truly needed, PostgreSQL supports `SCROLL`.

```sql
BEGIN;

DECLARE cur_scroll SCROLL CURSOR FOR
SELECT order_id, amount
FROM cursor_lab_orders
WHERE status = 'PAID'
ORDER BY order_id;

FETCH NEXT FROM cur_scroll;
-- 1001.

FETCH NEXT FROM cur_scroll;
-- 1003.

FETCH PRIOR FROM cur_scroll;
-- 1001.

FETCH ABSOLUTE 4 FROM cur_scroll;
-- 1006: fourth row in PAID order.

FETCH LAST FROM cur_scroll;
-- 1012.

CLOSE cur_scroll;
ROLLBACK;
```

### 7.1. Fetch Directions

| PostgreSQL syntax | Effect |
|---|---|
| `FETCH NEXT FROM c` | Fetch next row |
| `FETCH PRIOR FROM c` | Fetch previous row |
| `FETCH FIRST FROM c` | Move to first row |
| `FETCH LAST FROM c` | Move to last row |
| `FETCH ABSOLUTE 4 FROM c` | Fetch the fourth row |
| `FETCH RELATIVE 2 FROM c` | Move relatively and fetch row |
| `FETCH FORWARD 10 FROM c` | Fetch up to 10 rows forward |
| `FETCH ALL FROM c` | Fetch all remaining rows forward |

### 7.2. Why Not Always Enable SCROLL?

Backward scrolling may require the DBMS to retain additional state or materialize results. Certain queries involving volatile functions or special clauses also complicate re-reading semantics.

For one-way exports or batch jobs, `NO SCROLL` signals explicitly that **backward traversal is unnecessary**. For interactive navigation, weigh `SCROLL` against its resource cost.

### 7.3. Do Not Use Cursor Scrolling Instead of Stateless Pagination

A cursor works while a user steps sequentially over **one live connection**, but it is not a durable "pagination token" across independent HTTP requests if each request checks out a different connection.

For stateless paginated APIs, prefer **keyset pagination** or reconstructible query tokens instead of keeping server-side cursors open waiting for a user to click "Next Page."

## 8. `CLOSE` and Releasing Actual Resources

Each open cursor may hold execution state, snapshots, position markers, memory buffers, and sometimes temporary files or locks. Exact resource retention depends on cursor type, query plan, and transaction.

### 8.1. What `CLOSE` Does

```sql
CLOSE cur_paid;
```

tells PostgreSQL the cursor is finished and frees the cursor's portal state. In multi-user applications or batch processing, explicit cleanup is essential resource hygiene.

### 8.2. What `CLOSE` Is Not

- It is not `COMMIT`.
- It is not `ROLLBACK`.
- It does not undo data modifications already written by the transaction.
- It does not close the database connection.
- It does not guarantee other transaction locks are released immediately, since lock lifetimes depend on the transaction and executed statements.

Example:

```sql
BEGIN;
DECLARE c CURSOR FOR
SELECT order_id FROM cursor_lab_orders ORDER BY order_id;
FETCH NEXT FROM c;
CLOSE c;
-- Transaction remains open until COMMIT/ROLLBACK.
ROLLBACK;
```

### 8.3. `refcursor` Is Not the Open Cursor Itself

In PL/pgSQL, a `refcursor` variable holds a **portal name/reference**. Writing:

```sql
v_cursor := NULL;
```

is **not equivalent to closing `v_cursor`**. The variable only stores the reference; the cursor state is managed separately by the database. You must close the portal via its valid name/variable, or end the transaction per standard rules.

### 8.4. Automatic Closing at Transaction End

PostgreSQL cursors **without `WITH HOLD`** automatically close on `COMMIT` or `ROLLBACK`. That acts as a final safety net, not an excuse to skip `CLOSE` inside long procedures that perform additional steps in the same transaction.

### 8.5. Is There a `DEALLOCATE CURSOR` Command?

In PostgreSQL, **`DEALLOCATE` applies to prepared statements**, not cursors. For cursors, use `CLOSE` or let the transaction/session end cleanly. `CLOSE ALL` closes all cursors in a session, though you should not invoke it casually if other components on the same session own open cursors.

## 9. Cursors and Transactions: The Ordinary Case

An ordinary SQL cursor in PostgreSQL does not outlive the transaction that created it.

```text
Session A
  BEGIN
     DECLARE c CURSOR ...
     FETCH 10 FROM c
     FETCH 10 FROM c
     CLOSE c
  COMMIT
```

In normal usage, the transaction opens before `DECLARE`, completes all fetches, closes the cursor, and then finishes.

### 9.1. Premature `COMMIT` Invalidates the Cursor

```text
BEGIN
  DECLARE c CURSOR WITHOUT HOLD
  FETCH ...
COMMIT
FETCH c  ← fails: cursor is already closed
```

Consequently, an application streaming large row counts with a non-holdable cursor usually has to **keep the transaction open throughout fetching**. This consumes resources, delays MVCC vacuuming/cleanup, and can hold locks depending on the query.

### 9.2. `ROLLBACK` Also Closes Ordinary Cursors

If a transaction hits an error and rolls back, do not try to continue calling `FETCH` on the pre-error cursor. Open a fresh transaction and rerun the query if business policy permits.

### 9.3. Cursors Cannot Move Across Connections

A cursor opened on **session A** cannot be fetched on **session B** merely by passing the same name:

```text
Connection A: DECLARE c CURSOR ...
Connection B: FETCH FROM c   ← cannot see A's portal
```

This matters greatly with **connection pools**: consecutive `getConnection()` calls can return different connections even when targeting the exact same database.

## 10. `WITH HOLD`: Keeping Cursors Across `COMMIT`

PostgreSQL allows a **holdable** SQL cursor to remain usable after the declaring transaction **commits successfully**:

```sql
BEGIN;

DECLARE cur_hold CURSOR WITH HOLD FOR
SELECT order_id, amount
FROM cursor_lab_orders
WHERE status = 'PAID'
ORDER BY order_id;

FETCH FORWARD 2 FROM cur_hold;
-- 1001 and 1003.

COMMIT;

FETCH FORWARD 2 FROM cur_hold;
-- Continues with 1004 and 1006 on the same session.

CLOSE cur_hold;
```

### 10.1. What `WITH HOLD` Solves

It allows **continued reading after the cursor-creating transaction commits** on the **same session**, avoiding keeping a long transaction open solely to keep fetching.

### 10.2. The Cost of Holding Results

To let a holdable cursor read post-commit without tying down the original transaction, PostgreSQL **materializes the remaining result set** in memory or temporary files as needed. For huge results, that consumes significant time, RAM, and temporary disk space.

It is not a zero-cost way to "stream a billion rows without a transaction."

### 10.3. Key Limitations to Remember

- You must still stay on the **same session/connection**. Another connection cannot automatically read the cursor by name.
- `WITH HOLD` cursors are not permanent: `CLOSE` or ending the session destroys them.
- If the declaring transaction **rolls back**, the cursor is not kept after rollback.
- You cannot freely combine holdable cursors with all row-locking clauses such as `FOR UPDATE`.
- Holding post-commit results is not the same as **seeing live source changes**: never treat a holdable cursor as a real-time change feed.

### 10.4. Difference from PL/pgSQL `OPEN`

The `WITH HOLD` clause above belongs to **SQL `DECLARE CURSOR`**. Cursors opened via PL/pgSQL `OPEN` do not offer an identical `WITH HOLD` option directly on `OPEN`. If a function/procedure returns a `refcursor` for the caller to fetch, the **transaction normally stays open until the caller finishes fetching**.

## 11. PL/pgSQL: Declaring Bound Cursors and Opening Them

In **PL/pgSQL**, the `DECLARE` section declares variables and cursors, while `BEGIN ... END` forms the executable block body.

The following example runs in an **anonymous `DO` block** without creating a persistent function:

```sql
DO $$
DECLARE
    v_order_id INTEGER;
    v_amount NUMERIC(12, 2);
    v_count INTEGER := 0;
    v_total NUMERIC(14, 2) := 0;

    cur_paid CURSOR FOR
        SELECT order_id, amount
        FROM cursor_lab_orders
        WHERE status = 'PAID'
        ORDER BY order_id;
BEGIN
    OPEN cur_paid;

    LOOP
        FETCH cur_paid INTO v_order_id, v_amount;
        EXIT WHEN NOT FOUND;

        v_count := v_count + 1;
        v_total := v_total + v_amount;

        RAISE NOTICE 'Order %, amount %',
            v_order_id, v_amount;
    END LOOP;

    CLOSE cur_paid;

    RAISE NOTICE 'Paid orders: %, total amount: %',
        v_count, v_total;
END $$;
```

On the baseline sample data, the loop processes **8 `PAID` orders** and prints `v_total = 1700`.

### 11.1. The `DECLARE` Section in PL/pgSQL

```sql
cur_paid CURSOR FOR
    SELECT order_id, amount FROM ...;
```

declares a **bound cursor** (*a cursor bound to a query*). Its query is defined at declaration time, yet **execution does not begin until `OPEN cur_paid;`**.

### 11.2. `OPEN`

```sql
OPEN cur_paid;
```

opens the declared cursor and initializes execution state so rows can be fetched from its query.

### 11.3. `FETCH ... INTO`

```sql
FETCH cur_paid INTO v_order_id, v_amount;
```

fetches the next row and assigns column values into the target PL/pgSQL variables. Ensure **column count, ordering, and data types** match the target variables.

Unlike SQL `FETCH NEXT FROM c` which returns a result set to the SQL client, PL/pgSQL `FETCH ... INTO` stores values into **procedural variables** for in-code handling.

### 11.4. `EXIT WHEN NOT FOUND`

`FOUND` is a special PL/pgSQL status boolean. Immediately after `FETCH`:

- `FOUND = TRUE` if a row was retrieved.
- `FOUND = FALSE` if no row was retrieved.

Therefore:

```sql
FETCH cur_paid INTO v_order_id, v_amount;
EXIT WHEN NOT FOUND;
```

is the essential pair ensuring you **do not process stale data once the cursor reaches EOF**.

### 11.5. `CLOSE`

```sql
CLOSE cur_paid;
```

closes the cursor once the loop finishes. Inside a `DO` block, transaction control still belongs to the caller/SQL client. `CLOSE` does not `COMMIT`.

## 12. Why Check `FOUND` Immediately After `FETCH`?

A very common mistake:

```sql
LOOP
    FETCH cur_paid INTO v_order_id, v_amount;
    v_total := v_total + v_amount;
    EXIT WHEN NOT FOUND;
END LOOP;
```

On the final `FETCH` when no row remains, the target variables no longer hold a new valid row. Adding before checking corrupts **processing logic** and risks operating on stale or null values.

Correct pattern:

```sql
LOOP
    FETCH cur_paid INTO v_order_id, v_amount;
    EXIT WHEN NOT FOUND;

    v_total := v_total + v_amount;
END LOOP;
```

### 12.1. Never Place Another SQL Statement Between `FETCH` and `EXIT WHEN NOT FOUND`

In PL/pgSQL, statements such as `SELECT INTO`, `PERFORM`, `UPDATE`, `DELETE`, `INSERT`, and `MOVE` also overwrite `FOUND`.

Anti-pattern **to avoid**:

```sql
FETCH cur_paid INTO v_order_id, v_amount;
PERFORM 1;
EXIT WHEN NOT FOUND;
```

`PERFORM 1` resets `FOUND = TRUE`, preventing the exit check from reflecting the outcome of `FETCH`.

**Rule:** Whenever checking `FOUND` to detect EOF from `FETCH`, check it **immediately after `FETCH`** or save it into a boolean variable before running anything that modifies `FOUND`.

### 12.2. `FOUND` Is Not a Global Database Variable

`FOUND` exists only in the **PL/pgSQL execution context**. An SQL client running:

```sql
FETCH NEXT FROM cur_paid;
```

cannot write `IF FOUND THEN ...` as standalone SQL outside PL/pgSQL. Clients inspect the **returned row count** or driver API state instead.

## 13. Using `record` Instead of Multiple Scalar Variables

When a cursor returns several columns, use a `record` variable:

```sql
DO $$
DECLARE
    v_row RECORD;
    v_count INTEGER := 0;
    cur_large CURSOR FOR
        SELECT order_id, customer_id, amount
        FROM cursor_lab_orders
        WHERE status = 'PAID'
          AND amount >= 200
        ORDER BY order_id;
BEGIN
    OPEN cur_large;

    LOOP
        FETCH cur_large INTO v_row;
        EXIT WHEN NOT FOUND;

        v_count := v_count + 1;
        RAISE NOTICE 'Order %, customer %, amount %',
            v_row.order_id,
            v_row.customer_id,
            v_row.amount;
    END LOOP;

    CLOSE cur_large;
    RAISE NOTICE 'Large paid orders: %', v_count;
END $$;
```

`PAID` orders with `amount >= 200` in the sample data are:

| order_id | amount |
|---:|---:|
| 1003 | 320 |
| 1006 | 500 |
| 1008 | 275 |

That is **3 rows**. A `record` adopts the column layout of the fetched row; once populated, fields are accessed via `v_row.order_id` and `v_row.amount`.

### 13.1. When to Use `%ROWTYPE`

If a cursor selects **every column matching a table's exact structure**, you can declare a row-typed variable:

```sql
DECLARE
    v_order cursor_lab_orders%ROWTYPE;
```

However, if the query selects only three columns or includes computed aliases, `record` is usually cleaner. Never assume a table's `%ROWTYPE` fits arbitrary cursor projections.

### 13.2. `record` Does Not Lock Column Names Into a Rigid Contract

If the cursor query renames an alias or drops a column, accessing `v_row.amount` fails at runtime when that field disappears. Critical procedures should maintain an explicit **column contract** coupled with schema-change discipline.

## 14. `refcursor`: Unbound Cursor References

PL/pgSQL provides the `refcursor` type—a variable holding a **portal/cursor name**. You can declare the variable up front and bind its query when opening it:

```sql
DO $$
DECLARE
    v_cursor REFCURSOR;
    v_row RECORD;
BEGIN
    OPEN v_cursor FOR
        SELECT order_id, amount
        FROM cursor_lab_orders
        WHERE status = 'PAID'
        ORDER BY order_id;

    LOOP
        FETCH v_cursor INTO v_row;
        EXIT WHEN NOT FOUND;

        RAISE NOTICE '%, %', v_row.order_id, v_row.amount;
    END LOOP;

    CLOSE v_cursor;
END $$;
```

### 14.1. Bound Cursors vs. Unbound `refcursor`

| Aspect | Bound cursor | Unbound `refcursor` |
|---|---|---|
| Where is the query defined? | At declaration `CURSOR FOR SELECT` | At `OPEN ... FOR SELECT` or `OPEN ... FOR EXECUTE` |
| Needs `OPEN` in PL/pgSQL? | Yes | Yes |
| Uses `FETCH ... INTO`? | Yes | Yes |
| Dynamic query selection? | Fixed query structure; supports parameters | Query can be chosen when opening |
| Needs `CLOSE`? | Yes when finished | Yes when finished |

### 14.2. Variable Name vs. Portal Name

A variable declared as:

```sql
v_cursor REFCURSOR;
```

receives an automatically assigned PostgreSQL portal name upon `OPEN`. That portal name is what outer SQL `FETCH` needs when a cursor is returned across a function boundary.

Never assume `'v_cursor'` is always the runtime cursor name: portal initialization/naming varies with declaration style and PostgreSQL version.

### 14.3. Assigning an Explicit Portal Name

When a known name is desired:

```sql
DO $$
DECLARE
    v_cursor REFCURSOR := 'cursor_lab_named';
    v_row RECORD;
BEGIN
    OPEN v_cursor FOR
        SELECT order_id, amount
        FROM cursor_lab_orders
        WHERE status = 'PAID'
        ORDER BY order_id;

    FETCH v_cursor INTO v_row;
    RAISE NOTICE 'First order: %', v_row.order_id;

    CLOSE v_cursor;
END $$;
```

Never open two simultaneously active cursors with the **same portal name** on the same session. Applications handling concurrent requests need a collision-free naming strategy.

## 15. Parameterized Cursors: Reusing One Definition

When a procedure iterates over orders using varying status or threshold criteria, PL/pgSQL supports **parameterized bound cursors**:

```sql
DO $$
DECLARE
    v_row RECORD;

    cur_filtered CURSOR (
        p_status TEXT,
        p_min_amount NUMERIC
    ) FOR
        SELECT order_id, amount
        FROM cursor_lab_orders
        WHERE status = p_status
          AND amount >= p_min_amount
        ORDER BY order_id;
BEGIN
    OPEN cur_filtered('PAID', 200);

    LOOP
        FETCH cur_filtered INTO v_row;
        EXIT WHEN NOT FOUND;

        RAISE NOTICE 'Matching order %, amount %',
            v_row.order_id, v_row.amount;
    END LOOP;

    CLOSE cur_filtered;
END $$;
```

### 15.1. How to Read It

```sql
cur_filtered CURSOR (p_status TEXT, p_min_amount NUMERIC) FOR ...
```

defines a cursor taking **two cursor parameters**.

```sql
OPEN cur_filtered('PAID', 200);
```

passes values when opening. Filtering uses the argument values supplied to that specific `OPEN`.

### 15.2. Why This Beats String Concatenation

Passing values such as `'PAID'` or `200` via parameters:

- Avoids string-quoting bugs.
- Makes data types explicit.
- Prevents SQL injection from untrusted string concatenation.
- Encourages clean cursor reuse.

Do not switch to dynamic SQL merely because `status` or `amount` changes; bound parameters suffice whenever **query structure stays fixed**.

## 16. Dynamic Cursors: `OPEN ... FOR EXECUTE ... USING`

When the query structure itself must be chosen at runtime, PL/pgSQL lets you open a cursor from a dynamic SQL command:

```sql
DO $$
DECLARE
    v_cursor REFCURSOR;
    v_row RECORD;
    v_status TEXT := 'PAID';
    v_min_amount NUMERIC := 200;
BEGIN
    OPEN v_cursor FOR EXECUTE
        'SELECT order_id, amount
         FROM cursor_lab_orders
         WHERE status = $1
           AND amount >= $2
         ORDER BY order_id'
    USING v_status, v_min_amount;

    LOOP
        FETCH v_cursor INTO v_row;
        EXIT WHEN NOT FOUND;

        RAISE NOTICE '%, %', v_row.order_id, v_row.amount;
    END LOOP;

    CLOSE v_cursor;
END $$;
```

### 16.1. `$1` and `$2` Are Data Parameters

Inside the dynamic SQL string, `$1` and `$2` receive values from:

```sql
USING v_status, v_min_amount
```

Never concatenate user values directly into SQL strings like:

```sql
-- Avoid:
-- '... WHERE status = ''' || user_status || ''''
```

### 16.2. Table and Column Names Cannot Be Bound This Way

If identifier names must truly be dynamic, validate against an explicit allowlist and quote identifiers safely using `format('%I', identifier)` in PostgreSQL. `USING` binds **data values**, never converting a parameter into an arbitrary table name.

Dynamic SQL carries extra security, plan-caching, and complexity risks; use it only when the query structure itself genuinely varies.

## 17. `FOR ... IN SELECT`: Often Simpler Than Explicit Cursors

In PL/pgSQL, when your goal is simply looping row by row over query output, you frequently **do not need manual `OPEN`/`FETCH`/`CLOSE` statements**:

```sql
DO $$
DECLARE
    v_row RECORD;
    v_count INTEGER := 0;
    v_total NUMERIC(14, 2) := 0;
BEGIN
    FOR v_row IN
        SELECT order_id, amount
        FROM cursor_lab_orders
        WHERE status = 'PAID'
        ORDER BY order_id
    LOOP
        v_count := v_count + 1;
        v_total := v_total + v_row.amount;
    END LOOP;

    RAISE NOTICE 'Orders: %, total: %', v_count, v_total;
END $$;
```

Result: **8 orders, total 1700**.

### 17.1. Why `FOR` Loops Are Advantageous

- No manual multi-variable assignments from `FETCH`.
- No manual `EXIT WHEN NOT FOUND`.
- No manual `OPEN`/`CLOSE` boilerplate for normal iteration.
- Shorter code with lower risk of forgetting to close the cursor along normal paths.

PL/pgSQL manages an internal cursor automatically for the duration of the loop.

### 17.2. When Explicit Cursors Remain Useful

Use explicit cursors when you need to:

- Preserve position across separate processing phases.
- Manually `FETCH` rows at multiple distinct points.
- Reposition or drive a cursor through a custom interface.
- Return a `refcursor` to a caller.
- Perform positioned operations (`WHERE CURRENT OF`) where needed.

If `FOR row IN SELECT` meets your need, never force an explicit cursor just out of habit ("procedures must use cursors").

## 18. Looping Over a Bound Cursor with `FOR ... IN cursor`

PL/pgSQL also lets you use a `FOR` loop over a **bound cursor** with arguments:

```sql
DO $$
DECLARE
    v_row RECORD;
    v_count INTEGER := 0;
    cur_filtered CURSOR (p_min NUMERIC) FOR
        SELECT order_id, amount
        FROM cursor_lab_orders
        WHERE status = 'PAID'
          AND amount >= p_min
        ORDER BY order_id;
BEGIN
    FOR v_row IN cur_filtered(200) LOOP
        v_count := v_count + 1;
        RAISE NOTICE 'Large paid order: %', v_row.order_id;
    END LOOP;

    RAISE NOTICE 'Count: %', v_count;
END $$;
```

The `FOR ... IN cursor(...)` loop **automatically opens and closes the cursor**. Do not call `OPEN cur_filtered(...)` before a `FOR` loop targeting that cursor, or PostgreSQL will raise a "cursor already in use" error.

### 18.1. Choosing Between the Two `FOR` Forms

If a query appears only once, `FOR record IN SELECT ... LOOP` is usually clearest.

If you want a **named, parameterized cursor definition** iterated completely, `FOR record IN cursor(args) LOOP` eliminates manual `FETCH` boilerplate.

If you need full lifecycle control or need to return the cursor to a caller, choose `OPEN`/`FETCH`/`CLOSE`.

## 19. Cursors Inside Functions and Procedures

A `DO` block lets you practice PL/pgSQL without creating persistent database objects. In real systems, the same logic typically resides in a **function** or **procedure**.

### 19.1. Summing Function Using a Cursor

The following creates a **function in the current schema**. Run it only in a practice database and drop it afterward:

```sql
CREATE OR REPLACE FUNCTION cursor_lab_paid_total()
RETURNS NUMERIC
LANGUAGE plpgsql
AS $$
DECLARE
    v_total NUMERIC(14, 2) := 0;
    v_amount NUMERIC(12, 2);
    cur CURSOR FOR
        SELECT amount
        FROM cursor_lab_orders
        WHERE status = 'PAID';
BEGIN
    OPEN cur;

    LOOP
        FETCH cur INTO v_amount;
        EXIT WHEN NOT FOUND;

        v_total := v_total + v_amount;
    END LOOP;

    CLOSE cur;
    RETURN v_total;
END;
$$;

SELECT cursor_lab_paid_total() AS total_paid;
-- 1700 on baseline data.
```

The function only works when the **calling session can see the temporary table** `cursor_lab_orders`. Creating a function does not expose a session-scoped temporary table to other connections.

Clean up after practice:

```sql
DROP FUNCTION cursor_lab_paid_total();
```

### 19.2. Simpler Set-Based Alternative

For totaling `PAID` amounts, prefer:

```sql
SELECT COALESCE(SUM(amount), 0) AS total_paid
FROM cursor_lab_orders
WHERE status = 'PAID';
-- 1700.
```

`SUM` is shorter, engine-optimized, and avoids row-by-row looping. The cursor function above is a **lifecycle teaching example**, not a recommended way to sum revenue.

### 19.3. Procedure Using a Cursor

In PostgreSQL versions supporting procedures, a procedure can contain similar PL/pgSQL cursor logic:

```sql
CREATE OR REPLACE PROCEDURE cursor_lab_print_paid()
LANGUAGE plpgsql
AS $$
DECLARE
    v_row RECORD;
    cur CURSOR FOR
        SELECT order_id, amount
        FROM cursor_lab_orders
        WHERE status = 'PAID'
        ORDER BY order_id;
BEGIN
    OPEN cur;

    LOOP
        FETCH cur INTO v_row;
        EXIT WHEN NOT FOUND;

        RAISE NOTICE 'Paid order %, amount %',
            v_row.order_id, v_row.amount;
    END LOOP;

    CLOSE cur;
END;
$$;

CALL cursor_lab_print_paid();
```

Clean up afterward:

```sql
DROP PROCEDURE cursor_lab_print_paid();
```

In this example the procedure **does not issue `COMMIT`/`ROLLBACK` internally**. Transaction control inside PostgreSQL procedures follows specific rules regarding invocation, nesting, and call context; never assume a procedure can always commit anywhere.

### 19.4. When Functions/Procedures Execute Multiple Writes

DML statements still run inside the calling execution context's transaction. Cursors govern only how a query is **read/iterated**, never creating separate per-`FETCH` transactions.

Never equate `CLOSE` with "business work is finished and committed."

## 20. Returning a `refcursor` from a Function for the Caller to `FETCH`

A PostgreSQL function can return a **cursor name** so the caller can fetch rows itself. In this pattern you must understand the boundary where **the function returns while the cursor stays open inside the transaction**.

The snippet below creates a function in the **practice database's current schema**:

```sql
CREATE OR REPLACE FUNCTION cursor_lab_open_paid(p_min NUMERIC)
RETURNS REFCURSOR
LANGUAGE plpgsql
AS $$
DECLARE
    v_cursor REFCURSOR := 'cursor_lab_paid_export';
BEGIN
    OPEN v_cursor FOR
        SELECT order_id, customer_id, amount
        FROM cursor_lab_orders
        WHERE status = 'PAID'
          AND amount >= p_min
        ORDER BY order_id;

    RETURN v_cursor;
END;
$$;
```

The caller must stay in the **same transaction and same session**:

```sql
BEGIN;

SELECT cursor_lab_open_paid(200);
-- Returns name: cursor_lab_paid_export.

FETCH FORWARD 2 FROM cursor_lab_paid_export;
-- 1003 and 1006.

FETCH ALL FROM cursor_lab_paid_export;
-- Remainder: 1008.

CLOSE cursor_lab_paid_export;
COMMIT;
```

Drop the practice function once the cursor is closed:

```sql
DROP FUNCTION cursor_lab_open_paid(NUMERIC);
```

### 20.1. Why `SELECT function()` Followed by `FETCH` Fails Under Autocommit

If a caller executes `SELECT cursor_lab_open_paid(200)` **outside an explicit transaction** and the SQL client autocommits immediately after the `SELECT`, the non-holdable cursor opened inside the function **closes upon commit**. The next `FETCH` finds no cursor.

That is why examples always wrap the sequence:

```sql
BEGIN;
SELECT ...;
FETCH ...;
CLOSE ...;
COMMIT;
```

### 20.2. Why Fixed Portal Names Collide

If the same session invokes this function twice before closing the first cursor, both calls try to open portal `'cursor_lab_paid_export'`, causing the second call to fail because the portal name is already in use.

Real applications using multiple cursors should rely on PostgreSQL-generated names or a unique naming convention returned to the caller. A portal name is never a durable identifier suitable for a job queue.

### 20.3. `refcursor` Does Not Survive Reconnects

The function returns a cursor name valid on session A. If the caller runs `FETCH` on connection B from a pool, connection B **has no such portal**. Returning a `refcursor` does not promote a cursor into a cluster- or database-wide object.

## 21. Updating the Current Row: `WHERE CURRENT OF`

Under supported conditions, PostgreSQL lets you update or delete the row currently positioned under a cursor via `WHERE CURRENT OF`.

Practice example wrapped in a transaction ending with rollback:

```sql
BEGIN;

DECLARE cur_pending CURSOR FOR
SELECT order_id, status
FROM cursor_lab_orders
WHERE status = 'PENDING'
ORDER BY order_id
FOR UPDATE;

FETCH NEXT FROM cur_pending;
-- Order 1002.

UPDATE cursor_lab_orders
SET processed_at = CURRENT_TIMESTAMP
WHERE CURRENT OF cur_pending
RETURNING order_id, processed_at;
-- Updates current row: 1002.

CLOSE cur_pending;
ROLLBACK;
```

### 21.1. What Role Does `FOR UPDATE` Play?

`FOR UPDATE` in the cursor query tells PostgreSQL to lock selected rows for update, with exact timing depending on cursor type and execution. This coordinates safely with concurrent transactions trying to touch the same fetched rows.

Never keep a transaction holding row locks open via a cursor while waiting on user input, HTTP calls, or external processing.

### 21.2. Requirements for Using `WHERE CURRENT OF`

Key rules:

- The cursor must be open and positioned on a **valid current row**.
- The cursor query must be simply updatable against the target table; joins, aggregates, `DISTINCT`, and complex constructs are generally ineligible.
- Never combine `SCROLL` carelessly with `FOR UPDATE`; observe PostgreSQL's restrictions on scrollable/locking cursors.
- `WHERE CURRENT OF` modifies only the **current row**, never all rows the cursor will read.

### 21.3. Should It Be Used for Bulk Updates?

If the requirement is simply marking all `PENDING` orders before a cutoff date:

```sql
UPDATE cursor_lab_orders
SET processed_at = CURRENT_TIMESTAMP
WHERE status = 'PENDING'
  AND processed_at IS NULL;
```

is far cleaner as a **set-based** update. `WHERE CURRENT OF` shines only when row-level procedural decisions determine updates, not as a replacement for `UPDATE ... WHERE`.

## 22. Cursors, MVCC, and Data Changing During Iteration

PostgreSQL uses **MVCC** to manage row versions and snapshots. A cursor reads a query snapshot—it is not a live stream showing "the newest committed rows on every fetch."

### 22.1. Rows Inserted After Opening a Cursor

A practical question:

> "I opened a cursor for `PAID` orders. Another transaction inserts a new `PAID` order while I'm calling `FETCH`. Will my cursor automatically pick it up?"

**Do not expect that behavior.** A cursor reads according to its transaction/snapshot semantics; fetching forward does not periodically re-execute `SELECT` to pick up new inserts.

To process a **continuous queue**, design explicit batch/checkpoint queries or a proper queue mechanism rather than holding one cursor open forever to "watch a table."

### 22.2. Isolation Semantics

In PostgreSQL, snapshot visibility depends on transaction isolation level and cursor execution. `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` differ under concurrency.

Cursors do not replace:

- Accurate filter predicates.
- Row locks where concurrent writes compete.
- Optimistic concurrency version checks (`version_no`) to prevent lost updates.
- Whole-transaction retries upon serialization/deadlock errors.

### 22.3. `FOR UPDATE` Does Not Lock Future Inserts

Locking existing rows does not stop another transaction from **inserting a brand-new row matching the predicate** unless stronger isolation or locking applies. If a process must handle "**all** PAID orders as of a business cutoff," explicitly define the snapshot cutoff, queue state, and transaction boundaries.

## 23. Managing Cursors When Errors Occur

An error can occur mid-loop:

```text
OPEN cursor
    ↓
FETCH 1 → processed
FETCH 2 → processed
FETCH 3 → constraint violation / SQL error
    ↓
Who frees the cursor and terminates the transaction?
```

### 23.1. SQL Errors Inside a PostgreSQL Transaction

When any statement raises an error inside an explicit transaction, PostgreSQL moves the transaction into an **aborted** state. Subsequent statements fail with:

```text
current transaction is aborted, commands ignored
until end of transaction block
```

At that point you must run `ROLLBACK` or recover to an earlier `SAVEPOINT` via `ROLLBACK TO SAVEPOINT`. **Do not attempt to keep calling `FETCH` or `CLOSE` as if the transaction were still healthy.**

### 23.2. Cleanup in PL/pgSQL

On the success path, call `CLOSE` explicitly. If an unhandled error causes the transaction to roll back, the database cleans up ordinary cursors tied to that transaction.

With `EXCEPTION` blocks/subtransactions, cursor lifetime depends on whether the cursor opened inside or outside the guarded subtransaction. Do not blindly put `CLOSE c` into every handler without confirming the cursor is **still open**; otherwise closing an already-cleaned portal raises a secondary error.

### 23.3. Distinguish EOF from SQL Errors

- **No more rows**: in PL/pgSQL, `FOUND = FALSE` right after `FETCH`; this is the normal loop termination signal.
- **SQL error**: such as nonexistent cursor, type mismatch, deadlock, or constraint violation; handle as a failure rather than treating it as "finished reading rows."

A cursor returning 0 rows on its first fetch is not an SQL error, though business logic requiring at least one item must treat an empty result as an unmet precondition explicitly.

### 23.4. Never Use `COMMIT` as Cleanup After an Error

Closing a cursor frees read state; `COMMIT` persists transaction changes. On failure in an **all-or-nothing** flow, never call `COMMIT` merely "to close cursors." Roll back the transaction according to policy.

## 24. Inspecting Open Cursors in a Session

PostgreSQL provides the **`pg_cursors`** system view to inspect open cursors visible in the current session:

```sql
SELECT
    name,
    statement,
    is_holdable,
    is_scrollable,
    creation_time
FROM pg_cursors
ORDER BY creation_time;
```

### 24.1. Using It to Verify Lifecycle

```sql
BEGIN;

DECLARE cur_inspect CURSOR FOR
SELECT order_id
FROM cursor_lab_orders
ORDER BY order_id;

SELECT name, is_holdable, is_scrollable
FROM pg_cursors
WHERE name = 'cur_inspect';
-- The open cursor appears here.

CLOSE cur_inspect;

SELECT name
FROM pg_cursors
WHERE name = 'cur_inspect';
-- No matching row remains.

ROLLBACK;
```

### 24.2. Limitations of `pg_cursors`

`pg_cursors` reports cursors belonging to the **current session**, not a server-wide view of open cursors across all connections.

Its `statement` column shows the query bound to the cursor, not how many rows were already fetched or exact memory consumption. When diagnosing long-lived cursors, correlate transaction state, active queries, and monitoring metrics.

## 25. Cursors in Java Applications: JDBC `ResultSet`

In Java, a `ResultSet` iterates over `SELECT` rows sequentially:

```java
while (resultSet.next()) {
    long orderId = resultSet.getLong("order_id");
    // Process current row.
}
```

This is **API-level cursor-style iteration**, yet you must not assume every `ResultSet` uses a real PostgreSQL server-side cursor. Depending on configuration, the driver may buffer the entire result set in memory or stream in batches.

### 25.1. JDBC Batched Streaming with PostgreSQL

With the **PostgreSQL JDBC driver (pgJDBC)**, enabling server-side cursor/batched fetching typically requires:

- An active transaction with **autocommit disabled**.
- A **forward-only**, read-only Statement/ResultSet (`TYPE_FORWARD_ONLY`, `CONCUR_READ_ONLY`).
- `setFetchSize(n)` with `n > 0`.
- An eligible SQL query supported by the driver's cursor mode.

Illustrative Java example (assuming a standard shared `orders` table in the application database, **not a session-local TEMP table from an SQL editor**):

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderExporter {
    private final DataSource dataSource;

    public OrderExporter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void exportPaidOrders() throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                String sql = """
                    SELECT order_id, customer_id, amount
                    FROM orders
                    WHERE status = ?
                    ORDER BY order_id
                    """;

                try (PreparedStatement statement =
                        connection.prepareStatement(
                            sql,
                            ResultSet.TYPE_FORWARD_ONLY,
                            ResultSet.CONCUR_READ_ONLY)) {

                    statement.setString(1, "PAID");
                    statement.setFetchSize(500);

                    try (ResultSet result = statement.executeQuery()) {
                        while (result.next()) {
                            long orderId = result.getLong("order_id");
                            long customerId =
                                result.getLong("customer_id");
                            java.math.BigDecimal amount =
                                result.getBigDecimal("amount");

                            // Process or stream out in bounded fashion.
                            // Avoid accumulating every row in a large List.
                            process(orderId, customerId, amount);
                        }
                    }
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private void process(
            long orderId,
            long customerId,
            java.math.BigDecimal amount) {
        // Lesson extension hook.
    }
}
```

The example uses a **Java text block** (`"""`), supported in Java 15+. On older Java versions, replace it with regular string concatenation.

### 25.2. What `setFetchSize(500)` Means

It is a **JDBC driver hint/contract** specifying how many rows to fetch per round-trip. With pgJDBC properly configured, it directs the driver to pull rows in batches instead of loading the entire query result into memory before returning.

It does **not** restrict the SQL query to 500 total rows, nor guarantee exact batches of 500 rows across every driver version or statement type.

### 25.3. Why `autoCommit=false` Matters to pgJDBC

Server-side cursors require an active transaction across fetches. With autocommit enabled, each statement commits immediately, destroying non-holdable cursors before subsequent batch fetches can run.

That is why pgJDBC ordinarily requires **autocommit disabled** to activate cursor-based streaming. Check actual driver settings and metrics before assuming a `ResultSet` streams.

### 25.4. Why Use `try-with-resources`?

It guarantees `ResultSet`, `PreparedStatement`, and `Connection` are closed cleanly along both normal and exception paths.

With connection pooling, `connection.close()` usually **returns the connection to the pool** rather than tearing down the TCP socket immediately. Even so, you must still **finish transactions explicitly**—never rely on closing the connection instead of committing or rolling back.

### 25.5. Never Manage Transactions Manually If Spring Owns Them

The example above illustrates **JDBC local transaction management**. If running under Spring `@Transactional`, do not call `setAutoCommit(false)`, `commit()`, or `rollback()` directly inside repositories.

When a framework owns the transaction, configure framework/driver fetch settings so streaming participates in the framework-managed transaction. Accessing a `ResultSet` outside its owning transaction or on another connection breaks fetching.

## 26. Batch Size, Memory, and Transaction Duration

Cursors and streaming shine on large datasets, yet you must balance three trade-offs:

```text
Small batch
  ├─ Lower memory footprint per batch
  ├─ More network round-trips
  └─ Long total transaction duration for huge datasets

Large batch
  ├─ Fewer round-trips
  ├─ Higher per-batch memory/buffer usage
  └─ Higher time-to-first-row / per-batch latency
```

There is no single optimal batch size for all workloads. Factor in row width, per-row processing speed, network latency, database load, connection pool limits, snapshot age, and SLAs.

### 26.1. Never Hold Transactions Open Across External I/O

Code like:

```text
BEGIN
  OPEN CURSOR
  FETCH 500
  call partner HTTP API (20-second wait)
  FETCH 500
  send email
  FETCH 500
COMMIT
```

pins the transaction and connection for long periods. If the query also takes row locks, it blocks concurrent transactions.

Instead, consider:

- Reading/writing DB state quickly; never hold transactions open waiting for users or slow network calls.
- Moving external I/O outside database transactions whenever business correctness allows.
- Using **key-based checkpoints and independent batches** for long jobs that need restartability.
- Using queues/outbox tables or job frameworks for cross-service workflows.

### 26.2. A Cursor Is Not a Checkpoint System

If an application reads up to order 1008 and loses its connection, the cursor portal is gone and cannot resume at 1009. To support restartability, persist a durable checkpoint such as:

```text
last_processed_order_id = 1008
```

and continue with a query like:

```sql
SELECT order_id, customer_id, amount
FROM cursor_lab_orders
WHERE status = 'PAID'
  AND order_id > 1008
ORDER BY order_id
LIMIT 100;
```

Because concurrent jobs may insert or modify rows while your batch runs, pair checkpoints with **snapshot boundaries, deterministic ordering, idempotency, and cutoff timestamps**. Keyset pagination alone does not solve every concurrency edge case.

## 27. Cursors vs. Set-Based Processing

### 27.1. When Set-Based SQL Fits Best

Example: mark every `PAID` order before August 2026 as processed:

```sql
BEGIN;

UPDATE cursor_lab_orders
SET processed_at = CURRENT_TIMESTAMP
WHERE status = 'PAID'
  AND ordered_at < TIMESTAMPTZ '2026-08-01 00:00:00+07'
  AND processed_at IS NULL
RETURNING order_id, processed_at;

ROLLBACK;
```

This single DML statement describes the target set declaratively so the engine optimizes scanning and updating. `RETURNING` reports affected rows directly.

### 27.2. When Complex Row-by-Row Handling Is Justified

Suppose each order must go through a specialized procedural validation algorithm, invoke an internal status function, or apply row-specific branching. A cursor or `FOR record IN SELECT` loop makes sense when a pure set-based expression would become unreadable or impossible.

**Even then, avoid** calling external network APIs per `FETCH` inside a long transaction whenever a cleaner async/outbox architecture exists.

### 27.3. The N+1 Query Risk

A procedure structured as:

```text
SELECT 10,000 customers
  → for each customer, SELECT their orders separately
```

issues **10,001 queries** instead of one set-based JOIN/aggregation. Cursors do not magically prevent N+1 queries. Whenever a loop issues a secondary query per row, evaluate **JOINs, aggregations, prefetching**, or batched lookups.

### 27.4. Decision Table

| Requirement | Preferred option |
|---|---|
| Sum / count / group rows | `SUM`, `COUNT`, `GROUP BY` |
| Apply uniform status transition across rows | `UPDATE ... WHERE ...` |
| Conditional bulk delete | Guarded `DELETE ... WHERE ...` |
| Iterate rows with custom logic in a procedure | `FOR record IN SELECT` |
| Fine-grained cursor positioning inside a procedure | Explicit cursor |
| Export huge result sets in Java | JDBC streaming with appropriate fetch size |
| Crash-recoverable background jobs | Key-ordered batches + checkpoints/idempotency |
| Stateless pagination across HTTP requests | Keyset pagination or query tokens |
| Update the exact currently fetched locked row | `WHERE CURRENT OF` when genuinely required |

## 28. Common Pitfalls

| Misconception / Error | Consequence | Fix |
|---|---|---|
| Running `OPEN c` as standalone SQL | PostgreSQL SQL lacks PL/pgSQL-style `OPEN` | SQL uses `DECLARE c CURSOR`; PL/pgSQL uses `OPEN` |
| Declaring `CURSOR FOR` in PL/pgSQL then calling `FETCH` immediately | Cursor has not been opened | Call `OPEN` before `FETCH` |
| Calling `FETCH` after `CLOSE` | Cursor no longer exists | Fetch only while open |
| Calling `FETCH` after `COMMIT` on an ordinary cursor | Cursor expired on commit | Finish fetching before commit, or use `WITH HOLD` purposefully |
| Returning `refcursor` from a function under autocommit | Cursor closes immediately when function call autocommits | Wrap function call and `FETCH` in one transaction |
| Fetching from a different pooled connection | Portal not found | Stay on the same session/connection |
| Omitting `FOUND` check | Processes stale data after EOF | Put `EXIT WHEN NOT FOUND` right after `FETCH` |
| Running SQL between `FETCH` and `FOUND` check | Overwrites `FOUND` before checking EOF | Check or store `FOUND` immediately |
| Calling `MOVE` assuming skipped rows were processed | Data silently skipped | Use `FETCH` whenever row values are needed |
| Omitting `ORDER BY` when relying on row order | Iteration order may shift | Specify `ORDER BY` with deterministic tie-breaker |
| Enabling `SCROLL` on every cursor | Extra memory/materialization overhead | Stick to forward-only unless backward travel is needed |
| Calling `FETCH ALL` on massive datasets | Pulls everything into RAM, defeating batching | Use bounded `FETCH n` or streaming |
| Setting `refcursor := NULL` expecting it to close | Portal remains open on server | Call `CLOSE` on the cursor |
| Assuming `CLOSE` means `COMMIT` | Data stays uncommitted / transaction stays open | Manage `COMMIT`/`ROLLBACK` separately |
| Holding cursors open during HTTP/UI waits | Pins locks, snapshots, and pooled connections | Batch cleanly, close early, move I/O out |
| Treating `WITH HOLD` as zero-cost | Server materializes results to RAM/temp disk | Account for disk/memory and session lifetime |
| Expecting open cursors to pick up concurrent inserts | Misunderstood snapshot visibility | Design cutoff batches, queues, or checkpoints |
| Using a cursor for a simple `SUM` | Verbose code, slower execution | Use set-based `SUM` |
| Issuing queries per cursor iteration | Severe N+1 round-trips and CPU load | Use JOINs, prefetching, or batching |
| Catching errors and treating them as EOF | Swallows execution failures | Distinguish `FOUND = FALSE` from SQL exceptions |
| Leaking `ResultSet`/statement/connection objects | Resource leaks / pool exhaustion | Use `try-with-resources` and explicit commit/rollback |
| Assuming `setFetchSize` always creates a server cursor | Depends on driver, autocommit, and result-set flags | Verify driver configuration, execution plans, and metrics |
| Assuming `WHERE CURRENT OF` updates all cursor rows | Modifies only the single current row | Verify update target and row counts explicitly |

## 29. Self-Practice Exercises

All exercises below use the **`cursor_lab_orders` table from Section 3**. For exercises that modify data, wrap them in `BEGIN ... ROLLBACK` or use a fresh sandbox session. Some questions only ask you to read code and explain; avoid intentionally throwing errors inside sessions doing real work.

### Exercise 1 — Cursor Definition

Is a cursor a persistent table stored in the database? What is the main difference between a cursor and a plain `SELECT` returning results all at once?

### Exercise 2 — Five-Step Lifecycle

List the conceptual stages: declare, open, fetch, close, release. In a PostgreSQL SQL cursor, which step is combined into `DECLARE`?

### Exercise 3 — First SQL Cursor

Write a transaction declaring `cur_paid` to select `order_id, amount` for `PAID` orders sorted by `order_id`, fetch two rows via `FETCH NEXT`, close the cursor, and `ROLLBACK`.

### Exercise 4 — First Rows

Using the sample data, what IDs and amounts do the first two `FETCH NEXT` calls return on the `PAID ORDER BY order_id` cursor?

### Exercise 5 — Batched `FETCH`

If you invoke `FETCH FORWARD 3` three consecutive times across the eight `PAID` orders, how many rows does each call return? Which IDs appear in the last batch?

### Exercise 6 — `MOVE`

After `FETCH NEXT` returns 1001, execute `MOVE FORWARD 2` followed by `FETCH NEXT`. Which row does the final fetch return? Are the two skipped rows sent to the client?

### Exercise 7 — SCROLL

Write a `SCROLL` cursor over `PAID` orders sorted by ID, then fetch the fourth row and the last row. Explain why `ORDER BY` is mandatory to make "fourth row" meaningful.

### Exercise 8 — `CLOSE`

What happens if an application calls `FETCH` after calling `CLOSE` on the cursor? Does `CLOSE` commit `UPDATE` statements executed earlier in the same transaction?

### Exercise 9 — Transactions

Explain why an ordinary cursor cannot continue fetching after its declaring transaction runs `COMMIT`. What PostgreSQL option supports fetching after commit on the same session?

### Exercise 10 — `WITH HOLD`

Write an example using `DECLARE ... CURSOR WITH HOLD`, fetch two rows, commit, fetch more rows, and close. List at least two limitations of this approach.

### Exercise 11 — PL/pgSQL

Write a `DO $$ ... $$` block using a bound cursor `cur_paid`, `OPEN`, `FETCH INTO`, `EXIT WHEN NOT FOUND`, and `CLOSE` to count the eight `PAID` orders.

### Exercise 12 — `FOUND`

Why must `EXIT WHEN NOT FOUND` appear immediately after `FETCH`? What goes wrong if `PERFORM 1` executes in between?

### Exercise 13 — `record`

Write a PL/pgSQL example retrieving `order_id, customer_id, amount` into a single `record` variable instead of three separate scalar variables. How are fields accessed?

### Exercise 14 — Total Amount

What is the total `amount` of all `PAID` orders? Write a set-based SQL query producing the same number. Why should it normally be preferred over a cursor for summing?

### Exercise 15 — Parameterized Cursors

Write a bound cursor taking parameter `p_min_amount` to read only `PAID` orders with `amount >= 200`. Which IDs match in the baseline dataset?

### Exercise 16 — Dynamic Cursors

Use `OPEN refcursor FOR EXECUTE ... USING` to read orders with `status = 'PAID'` and `amount >= 200` without concatenating values directly into the SQL string.

### Exercise 17 — `FOR record IN SELECT`

Rewrite Exercise 11's loop using `FOR r IN SELECT ... LOOP`. Which version requires manual `OPEN` and `CLOSE` calls?

### Exercise 18 — Returning `refcursor` from a Function

A function returns an open cursor, yet the caller runs under autocommit and tries `FETCH` in a subsequent SQL command. Why does the cursor disappear? What is the proper calling pattern?

### Exercise 19 — `WHERE CURRENT OF`

Write a transaction declaring a cursor over `PENDING ORDER BY order_id FOR UPDATE`, fetch one row, and update its `processed_at` using `WHERE CURRENT OF`. Which row is modified in the sample dataset?

### Exercise 20 — Sessions and Connection Pools

Connection A opens a cursor named `export_cur`; connection B receives that name and runs `FETCH`. Will it succeed? Why is pointing to the same PostgreSQL database not enough?

### Exercise 21 — Concurrent Data Modifications

Another transaction inserts a new `PAID` order after you open your cursor. Can you guarantee your cursor will read that new row at the end? How should continuous background workers be designed instead?

### Exercise 22 — `pg_cursors`

Write a PostgreSQL query listing open cursors in the current session. Does `pg_cursors` display cursors belonging to all other sessions?

### Exercise 23 — JDBC

In pgJDBC, list the typical requirements for `setFetchSize(500)` to use server-side cursor batch fetching. Why doesn't `ResultSet.next()` automatically guarantee streaming?

### Exercise 24 — Errors Mid-Loop

Inside a PostgreSQL transaction, an SQL statement within a cursor loop violates a constraint. Why must this never be treated as "cursor exhausted"? When are `ROLLBACK` or `ROLLBACK TO SAVEPOINT` required?

### Exercise 25 — Cursor vs. `UPDATE`?

Requirement: mark all `PAID` orders from July 2026 as processed. Would you choose a row-by-row cursor or a single `UPDATE ... WHERE ...`? State your reasoning and show the query.

### Exercise 26 — Streaming Is Not Checkpointing

An application reads through order 1008 and loses its connection. Why can't the cursor name resume from 1009? Propose a stable-key checkpoint design and note what concurrency risks remain between batches.

### Exercise 27 — Resource Leaks

A service opens a cursor and holds the transaction open while waiting 30 seconds per row for an HTTP response. Name three operational impacts and explain how to redesign it.

### Exercise 28 — SQL vs. PL/pgSQL

Complete the table:

| Context | Declare/Open | Read | Finish |
|---|---|---|---|
| SQL cursor | ... | ... | ... |
| PL/pgSQL bound cursor | ... | ... | ... |
| PL/pgSQL `FOR r IN SELECT` | ... | ... | ... |

<details>
<summary>Hints and Solutions</summary>

**Exercise 1:** A cursor is a query execution state/portal, not a persisted table created by `CREATE TABLE`. A cursor preserves position for incremental fetching, whereas a plain `SELECT` hands the result set to the driver without caller-controlled server cursor state.

**Exercise 2:** Declare → open → fetch → close → release. In **PostgreSQL SQL**, `DECLARE c CURSOR FOR ...` both defines and opens the cursor; there is no separate SQL `OPEN c`. In PL/pgSQL, `OPEN` runs inside the executable block after declaring the cursor variable.

**Exercise 3:**

```sql
BEGIN;
DECLARE cur_paid CURSOR FOR
SELECT order_id, amount
FROM cursor_lab_orders
WHERE status = 'PAID'
ORDER BY order_id;
FETCH NEXT FROM cur_paid;
FETCH NEXT FROM cur_paid;
CLOSE cur_paid;
ROLLBACK;
```

**Exercise 4:** First fetch: `1001`, amount `150`. Second fetch: `1003`, amount `320`.

**Exercise 5:** The three batches contain **3, 3, and 2** rows. Final batch IDs: `1011` and `1012`.

**Exercise 6:** The final fetch returns `1006`. `MOVE FORWARD 2` skips past positions `1003` and `1004` without returning their values to the client.

**Exercise 7:**

```sql
BEGIN;
DECLARE c SCROLL CURSOR FOR
SELECT order_id, amount
FROM cursor_lab_orders
WHERE status = 'PAID'
ORDER BY order_id;
FETCH ABSOLUTE 4 FROM c;
FETCH LAST FROM c;
CLOSE c;
ROLLBACK;
```

Fourth row is `1006`, last row is `1012`. Without `ORDER BY`, physical row order is not guaranteed.

**Exercise 8:** Calling `FETCH` after `CLOSE` fails because the cursor no longer exists. `CLOSE` only cleans up the cursor, never committing changes; the transaction still requires `COMMIT` or `ROLLBACK`.

**Exercise 9:** Ordinary cursors are scoped to their transaction and close automatically at commit. To keep fetching post-commit **on the same session**, PostgreSQL offers `DECLARE ... CURSOR WITH HOLD ...`, subject to materialization costs and explicit closing.

**Exercise 10:**

```sql
BEGIN;
DECLARE c CURSOR WITH HOLD FOR
SELECT order_id FROM cursor_lab_orders
WHERE status = 'PAID' ORDER BY order_id;
FETCH 2 FROM c;
COMMIT;
FETCH 2 FROM c;
CLOSE c;
```

Limitations: bound to the same session; may materialize results in memory/temp disk; incompatible with general row-locking clauses; disappears when the session ends.

**Exercise 11:**

```sql
DO $$
DECLARE
    v_id INTEGER;
    n INTEGER := 0;
    c CURSOR FOR
        SELECT order_id FROM cursor_lab_orders
        WHERE status = 'PAID' ORDER BY order_id;
BEGIN
    OPEN c;
    LOOP
        FETCH c INTO v_id;
        EXIT WHEN NOT FOUND;
        n := n + 1;
    END LOOP;
    CLOSE c;
    RAISE NOTICE 'Count=%', n;
END $$;
```

Outputs `n=8`.

**Exercise 12:** `FOUND` reflects the latest PL/pgSQL command capable of setting it. After an empty `FETCH`, you must exit immediately. `PERFORM 1` sets `FOUND=TRUE`, masking EOF.

**Exercise 13:**

```sql
DO $$
DECLARE
    r RECORD;
    c CURSOR FOR
        SELECT order_id, customer_id, amount
        FROM cursor_lab_orders
        WHERE status = 'PAID'
        ORDER BY order_id;
BEGIN
    OPEN c;
    LOOP
        FETCH c INTO r;
        EXIT WHEN NOT FOUND;
        RAISE NOTICE '%, %, %',
            r.order_id, r.customer_id, r.amount;
    END LOOP;
    CLOSE c;
END $$;
```

**Exercise 14:** Total is `1700`:

```sql
SELECT SUM(amount)
FROM cursor_lab_orders
WHERE status = 'PAID';
```

Set-based `SUM` is concise and lets the optimizer compute the aggregate directly without row-by-row overhead.

**Exercise 15:** Declare:

```sql
cur CURSOR (p_min_amount NUMERIC) FOR
    SELECT order_id, amount
    FROM cursor_lab_orders
    WHERE status = 'PAID'
      AND amount >= p_min_amount
    ORDER BY order_id;
```

Inside PL/pgSQL: `OPEN cur(200); ... CLOSE cur;`. Matching IDs: **1003, 1006, 1008**.

**Exercise 16:**

```sql
DO $$
DECLARE
    c REFCURSOR;
    r RECORD;
    s TEXT := 'PAID';
    m NUMERIC := 200;
BEGIN
    OPEN c FOR EXECUTE
        'SELECT order_id, amount
         FROM cursor_lab_orders
         WHERE status = $1 AND amount >= $2
         ORDER BY order_id'
    USING s, m;
    LOOP
        FETCH c INTO r;
        EXIT WHEN NOT FOUND;
        RAISE NOTICE '%', r.order_id;
    END LOOP;
    CLOSE c;
END $$;
```

**Exercise 17:**

```sql
DO $$
DECLARE
    r RECORD;
BEGIN
    FOR r IN
        SELECT order_id FROM cursor_lab_orders
        WHERE status = 'PAID'
        ORDER BY order_id
    LOOP
        RAISE NOTICE '%', r.order_id;
    END LOOP;
END $$;
```

`FOR ... IN SELECT` needs no explicit `OPEN`/`CLOSE`; explicit cursors do.

**Exercise 18:** An autocommitting SQL client closes non-holdable cursors immediately when the function statement commits. Keep everything in one session and transaction:

```sql
BEGIN;
SELECT cursor_lab_open_paid(200);
FETCH ALL FROM cursor_lab_paid_export;
CLOSE cursor_lab_paid_export;
COMMIT;
```

**Exercise 19:**

```sql
BEGIN;
DECLARE c CURSOR FOR
SELECT order_id, status
FROM cursor_lab_orders
WHERE status = 'PENDING'
ORDER BY order_id
FOR UPDATE;
FETCH NEXT FROM c;
UPDATE cursor_lab_orders
SET processed_at = CURRENT_TIMESTAMP
WHERE CURRENT OF c
RETURNING order_id;
CLOSE c;
ROLLBACK;
```

The first matching row updated is **1002**.

**Exercise 20:** No. The portal belongs solely to session A; B has no access to it. Matching cursor names do not link separate transactions or connections.

**Exercise 21:** No, you cannot assume the cursor sees newly inserted rows. A cursor reads according to its query snapshot rather than acting as a live feed. Continuous workers should use queues, key/cutoff-based batches, checkpoints, and idempotency.

**Exercise 22:**

```sql
SELECT name, statement, is_holdable, is_scrollable
FROM pg_cursors;
```

This shows cursors open in the **current session** visible to PostgreSQL, not all sessions server-wide.

**Exercise 23:** With pgJDBC, you normally need an active transaction (`autoCommit=false`), a forward-only read-only ResultSet, a positive fetch size, and a driver-supported query. `ResultSet.next()` is just an iteration API; without proper configuration the driver buffers the whole result set upfront.

**Exercise 24:** An SQL error and cursor EOF are completely distinct. When an SQL error aborts a PostgreSQL transaction, you must roll back or recover via an earlier savepoint—never suppress the error and keep calling `FETCH` on an invalid cursor.

**Exercise 25:** Use a single set-based update:

```sql
BEGIN;
UPDATE cursor_lab_orders
SET processed_at = CURRENT_TIMESTAMP
WHERE status = 'PAID'
  AND ordered_at >= TIMESTAMPTZ '2026-07-01 00:00:00+07'
  AND ordered_at <  TIMESTAMPTZ '2026-08-01 00:00:00+07'
  AND processed_at IS NULL
RETURNING order_id;
ROLLBACK;
```

One DML statement clearly defines the target set and transaction without fetching row by row just to assign the same timestamp.

**Exercise 26:** Cursor names do not persist after connections/sessions drop. Persist `last_processed_order_id=1008` and resume with `WHERE order_id > 1008 ORDER BY order_id LIMIT n`. You must also handle snapshot visibility, late-arriving rows before the watermark, and idempotency on retry.

**Exercise 27:** Long transactions/connections retain row locks and snapshots (blocking peers and delaying vacuum), exhaust connection pools, and elevate MVCC bloat. Redesign using short batches, prompt cursor closing, external I/O outside transactions, and queues/outbox patterns.

**Exercise 28:**

| Context | Declare/Open | Read | Finish |
|---|---|---|---|
| SQL cursor | `BEGIN; DECLARE c CURSOR FOR SELECT ...` | `FETCH NEXT FROM c` | `CLOSE c; COMMIT` |
| PL/pgSQL bound cursor | `DECLARE c CURSOR FOR ...; BEGIN OPEN c;` | `FETCH c INTO var; EXIT WHEN NOT FOUND;` | `CLOSE c; END` |
| PL/pgSQL `FOR r IN SELECT` | `FOR r IN SELECT ... LOOP` | Assigns `r` automatically per iteration | `END LOOP`, closes automatically |

</details>

## 30. Cursor Operations Checklist

Before introducing a cursor into a stored procedure or application, verify:

1. **Is row-by-row iteration truly necessary?** Could `UPDATE`, `SUM`, `JOIN`, `GROUP BY`, or a window function solve it cleanly?
2. **Is this an SQL cursor or a PL/pgSQL cursor?** Does `DECLARE` open it immediately, or is `OPEN` required?
3. **Which columns make up each row?** Do `FETCH ... INTO` variable counts/types match, or do `record` field names stay aligned?
4. **How is EOF detected?** Immediately via `FOUND` after `FETCH`, or via client row counts?
5. **Is sort order deterministic?** Does `ORDER BY` include a unique tie-breaker?
6. **Is backward scrolling needed?** If only forward iteration is used, keep it forward-only.
7. **Which transaction/session owns the cursor?** Will the caller stay on the exact same connection throughout fetching?
8. **Is `WITH HOLD` needed?** If yes, have you accounted for materialization cost and closing time?
9. **Who closes the cursor?** Are both normal completion and error/rollback cleanup paths explicit?
10. **Are iterated rows being modified?** Are locking semantics, `WHERE CURRENT OF`, and concurrency thoroughly analyzed?
11. **Could transactions stay open too long?** Are fetch sizes and external I/O boundaries appropriate?
12. **Is crash recovery needed?** Remember cursors never replace durable checkpoints.
13. **Does a framework manage transactions?** Never override framework-owned connections with manual commits/rollbacks.
14. **Can it be observed cleanly?** Monitor via `pg_cursors`, logs, and metrics without exposing sensitive data.

### 30.1. Three Quick Reference Patterns

**SQL cursor pattern:**

```sql
BEGIN;
DECLARE c CURSOR FOR
SELECT order_id FROM cursor_lab_orders ORDER BY order_id;
FETCH 10 FROM c;
CLOSE c;
COMMIT;
```

**Explicit PL/pgSQL cursor pattern:**

```sql
DO $$
DECLARE
    r RECORD;
    c CURSOR FOR
        SELECT order_id FROM cursor_lab_orders ORDER BY order_id;
BEGIN
    OPEN c;
    LOOP
        FETCH c INTO r;
        EXIT WHEN NOT FOUND;
        RAISE NOTICE '%', r.order_id;
    END LOOP;
    CLOSE c;
END $$;
```

**Preferred PL/pgSQL pattern for simple iteration:**

```sql
DO $$
DECLARE
    r RECORD;
BEGIN
    FOR r IN
        SELECT order_id FROM cursor_lab_orders ORDER BY order_id
    LOOP
        RAISE NOTICE '%', r.order_id;
    END LOOP;
END $$;
```

## 31. Conclusion

A cursor is a tool for **reading and processing query results step by step**, especially useful in procedures, functions, and streaming or positioned-navigation workflows. Yet a cursor is only safe when its lifecycle is designed explicitly:

```text
Declare → Open → FETCH until exhausted → CLOSE → Release
               │
               ├── Verify row presence
               ├── Respect ordering and snapshots
               └── Stay within owning transaction/session
```

Three rules worth remembering most:

1. **Distinguish syntax and lifecycle:** PostgreSQL SQL uses `DECLARE CURSOR` to both create and open; PL/pgSQL declares a variable first and then calls `OPEN`. Inside loops, pair `FETCH ... INTO` immediately with `EXIT WHEN NOT FOUND`.
2. **Release resources explicitly:** Call `CLOSE` when finished; manage `COMMIT`/`ROLLBACK` separately. Ordinary cursors do not outlive their transaction, and `WITH HOLD` introduces specific materialization costs and limits.
3. **Never replace set-based operations indiscriminately:** Before writing a row-by-row loop, consider `UPDATE ... WHERE`, `SUM`, `GROUP BY`, `FOR ... IN SELECT`, or keyset-batched updates. Good database code gets data correctness right, bounds resources cleanly, and recovers safely from failures.

When you know **which cursor is open, what position was last fetched, who owns the transaction, and when resources close**, row-by-row procedures become predictable, verifiable, and far less prone to production incidents.
