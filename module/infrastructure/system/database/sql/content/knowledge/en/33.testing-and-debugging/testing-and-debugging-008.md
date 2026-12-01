# Comparing Results with Multiplicity and Ordering When Required

When testing or debugging SQL, the question "do these two queries return the same result?" looks deceptively simple. Yet "same" can mean several different things. Two outputs may hold the exact same values with different occurrence counts; they may hold all the right rows in a different order; or they may show identical display strings while differing in data types, precision, NULLs, or string comparison rules.

By default, SQL treats query results as a **multiset (bag)**: a row can appear multiple times. Row order is **not guaranteed unless the query has an `ORDER BY`**. Therefore, your comparison strategy must derive from the query contract:

- If only the rows and how many times each row appears matter, compare as a **multiset**, preserving duplicates.
- If the contract guarantees ordering, compare as a **sequence**, i.e., position by position.
- If the business cares only about distinct values, compare as a **set**, ignoring multiplicity.
- If results contain approximate numbers, timestamps, collated text, or JSON, define comparison rules per type explicitly.

The wrong comparison method causes either false positives—failing tests when outputs are equivalent under the contract—or false negatives—missing dropped duplicates, wrong ordering, lost precision, or NULL mismatches.

> **Principle:** decide upfront whether the result is a set, multiset, or sequence. Never discard duplicates via `Set`/`DISTINCT`, never sort away ordering bugs when ordering is required, and never assert ordering when SQL has made no `ORDER BY` commitment.

This lesson belongs to **Database SQL → Testing and Debugging**. It covers result-set semantics, comparing with and without duplicates, tie-broken ordering, `EXCEPT`/`EXCEPT ALL`, portable comparisons via `GROUP BY` and counts, handling NULL/type/collation differences, differential and regression testing, large-result comparisons, and 30 exercises.

## 1. Three Result Models to Distinguish

Suppose a query returns:

```text
A
A
B
C
```

There are three ways to view this:

### 1.1. Set

A set cares only whether a value is present:

```text
{A, B, C}
```

These two outputs are equal as sets:

```text
A, A, B, C
A, B, C
```

Sets ignore occurrence counts.

### 1.2. Multiset / Bag

A multiset tracks how many times each value appears:

```text
A -> 2
B -> 1
C -> 1
```

Two results match only if every row has the same multiplicity. Hence:

```text
A, A, B, C
A, B, B, C
```

differ even though both share the distinct set `{A, B, C}`.

### 1.3. Sequence

A sequence tracks both values and positions:

```text
1: A
2: A
3: B
4: C
```

These outputs:

```text
A, A, B, C
A, B, A, C
```

share the same multiset yet differ as sequences.

### 1.4. Comparison Table

| Model | Cares About Values | Cares About Multiplicity | Cares About Position |
| --- | --- | --- | --- |
| Set | Yes | No | No |
| Multiset/bag | Yes | Yes | No |
| Sequence | Yes | Yes | Yes |

**Choose the model based on the contract**, not on whichever assertion happens to be easiest to write.

## 2. SQL Defaults to Bag Semantics, Not Set Semantics

A common misconception is that SQL `SELECT` always returns unique rows. In reality, `SELECT` preserves duplicates by default.

```sql
SELECT status
FROM orders;
```

If 20 orders have status `PAID`, the output contains `PAID` 20 times.

To eliminate duplicates:

```sql
SELECT DISTINCT status
FROM orders;
```

`DISTINCT` changes semantics: each output value appears once under the DBMS's comparison rules.

### 2.1. UNION and UNION ALL

```sql
SELECT status FROM current_orders
UNION
SELECT status FROM archived_orders;
```

`UNION` deduplicates across inputs.

```sql
SELECT status FROM current_orders
UNION ALL
SELECT status FROM archived_orders;
```

`UNION ALL` preserves every row, including duplicates.

If both sources contain `PAID`, `UNION` returns one `PAID`; `UNION ALL` returns both occurrences.

### 2.2. JOINs Can Also Produce Duplicates

Suppose a customer has three orders. JOINing `customer` with `orders` produces three rows carrying the same customer info. That is not necessarily a bug; the cardinality is one customer to many orders.

A comparison using `Set<Customer>` accidentally discards legitimate occurrences. Clarify whether the test checks:
- One unique customer row.
- One row per order.
- Or an aggregate per customer.

### 2.3. GROUP BY Changes Granularity

```sql
SELECT customer_id, COUNT(*) AS order_count
FROM orders
GROUP BY customer_id;
```

The result is no longer one row per order, but one row per customer who has orders. Comparing against a detailed query must respect the data's grain (level of detail).

## 3. SQL Guarantees No Order Without ORDER BY

Example:

```sql
SELECT order_id, created_at
FROM orders
WHERE tenant_id = 10;
```

The database may return rows in:
- Index scan order.
- Heap/table scan order.
- Join order.
- Parallel worker order.
- A different execution plan after `ANALYZE` or statistics drift.

None of those orders constitute an SQL contract without `ORDER BY`.

### 3.1. A Primary Key Does Not Imply ORDER BY

Having a primary key `order_id` does not mean:

```sql
SELECT order_id FROM orders;
```

is guaranteed to return ascending IDs. When ascending order is required, write:

```sql
SELECT order_id
FROM orders
ORDER BY order_id ASC;
```

### 3.2. Indexes Do Not Guarantee Output Order

A current plan may scan an index and happen to emit rows in index order. After adding another index, updating statistics, upgrading versions, or changing parameters, the optimizer may switch plans.

Tests relying on accidental ordering become flaky.

### 3.3. ORDER BY Does Not Remove Duplicates

```sql
SELECT status
FROM orders
ORDER BY status;
```

still returns `PAID` multiple times. `ORDER BY` controls ordering only; it does not alter bag semantics.

### 3.4. ORDER BY Is Insufficient When Ties Exist

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC;
```

If multiple rows share the same `created_at`, the DBMS gives no guarantee on their relative order within the tie group. For a deterministic sequence, add a tie-breaker:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC;
```

If `order_id` is unique within the result scope, the combined sort keys establish a total order.

### 3.5. NULL Ordering Must Be Explicit When Required

NULL sorting rules vary across DBMSs. PostgreSQL supports `NULLS FIRST` and `NULLS LAST`; other dialects have different defaults or syntax.

For a more portable expression, include a NULL flag in the sort:

```sql
SELECT order_id, due_at
FROM orders
ORDER BY
    CASE WHEN due_at IS NULL THEN 1 ELSE 0 END,
    due_at ASC,
    order_id ASC;
```

This places NULLs last, then sorts non-NULL values ascending. The `order_id` tie-breaker makes ordering deterministic when unique.

## 4. Choosing the Right Comparison per Testing Goal

| Goal | Comparison Mode |
| --- | --- |
| Two queries return the same unique value set | Set comparison |
| Two queries return the same rows with same multiplicities | Multiset/bag comparison |
| API guarantees sort order | Sequence comparison |
| API does not guarantee order | Multiset comparison |
| Verify counts per group | Grouped counts |
| Verify top-N | Sequence by explicit sort keys |
| Verify aggregate scalar/row | Type-aware scalar/row comparison |
| Verify query rewrite | Multiset first; sequence if ORDER BY is contracted |

For example, refactoring a query from `JOIN` to `EXISTS` may change duplicate counts if the old query accidentally multiplied rows. Determine whether that change is a bug fix or a compatibility behavior to preserve. Never blindly add `DISTINCT` just to force both sides to match.

## 5. Lab Data for Practicing Comparisons

The PostgreSQL examples below create two result sets with duplicates, NULLs, and intentional discrepancies. Run in a lab session:

```sql
CREATE TEMP TABLE demo_expected_result (
    category TEXT,
    amount NUMERIC(10,2),
    note TEXT
);

CREATE TEMP TABLE demo_actual_result (
    category TEXT,
    amount NUMERIC(10,2),
    note TEXT
);

INSERT INTO demo_expected_result VALUES
    ('PAID', 10.00, 'ok'),
    ('PAID', 10.00, 'ok'),
    ('PENDING', 20.00, 'later'),
    ('CANCELED', 0.00, NULL),
    ('PAID', 15.00, 'adjusted');

INSERT INTO demo_actual_result VALUES
    ('PAID', 10.00, 'ok'),
    ('PENDING', 20.00, 'later'),
    ('PENDING', 20.00, 'later'),
    ('CANCELED', 0.00, NULL),
    ('PAID', 15.00, 'adjusted');
```

Both tables share the exact same unique tuples:
- `PAID, 10.00, ok`
- `PENDING, 20.00, later`
- `CANCELED, 0.00, NULL`
- `PAID, 15.00, adjusted`

Yet their occurrence counts differ:
- Expected has two `PAID 10.00` rows.
- Actual has one `PAID 10.00` row.
- Actual has two `PENDING 20.00` rows, while expected has one.

This is a classic case where set comparison misses the bug, while bag comparison catches it.

## 6. Set Comparison with Two-Way EXCEPT

When only distinct rows matter, run `EXCEPT` in both directions:

```sql
(
    SELECT category, amount, note
    FROM demo_expected_result

    EXCEPT

    SELECT category, amount, note
    FROM demo_actual_result
)
UNION ALL
(
    SELECT category, amount, note
    FROM demo_actual_result

    EXCEPT

    SELECT category, amount, note
    FROM demo_expected_result
);
```

If the result is empty, both sides contain the exact same set of distinct values under `EXCEPT` semantics.

### 6.1. Why Compare in Both Directions?

Running only:

```sql
SELECT ... FROM expected
EXCEPT
SELECT ... FROM actual;
```

only finds rows present in `expected` and missing from `actual`. It fails to catch extra rows appearing solely in `actual`.

Two-way comparison catches both:
- Missing expected rows.
- Extra unexpected actual rows.

### 6.2. EXCEPT Ignores Multiplicity

In the lab example, `EXCEPT` deduplicates before comparing. Because both tables share the same unique tuples, the two-way result is empty even though duplicate counts differ.

This is why you must know whether you are testing a set or a multiset.

### 6.3. EXCEPT/INTERSECT Differ Across DBMSs

PostgreSQL and several DBMSs support `EXCEPT`; Oracle traditionally uses `MINUS`; SQL Server supports `EXCEPT`; modern MySQL versions support set operators. Syntax and `ALL` support vary by engine and version.

Do not assume a set-difference query is universally portable. When tests span multiple DBMSs, check dialect support or use the grouped-counts pattern below.

## 7. Multiset Comparison with EXCEPT ALL

PostgreSQL supports `EXCEPT ALL`, preserving multiplicity differences:

```sql
(
    SELECT category, amount, note
    FROM demo_expected_result

    EXCEPT ALL

    SELECT category, amount, note
    FROM demo_actual_result
)
UNION ALL
(
    SELECT category, amount, note
    FROM demo_actual_result

    EXCEPT ALL

    SELECT category, amount, note
    FROM demo_expected_result
);
```

The output shows excess/missing copies in each direction:
- `PAID, 10.00, ok` has one extra copy in expected.
- `PENDING, 20.00, later` has one extra copy in actual.

If the output is empty, both sides are equal as multisets.

### 7.1. How Does EXCEPT ALL Handle Duplicates?

If a row appears:
- 3 times on the left.
- 1 time on the right.

`EXCEPT ALL` leaves 2 copies on the left. It subtracts occurrence counts rather than merely testing presence.

### 7.2. EXCEPT ALL Is Not Available Everywhere

Some dialects only support `EXCEPT`/`MINUS` with distinct semantics and lack `ALL` or use different syntax. For cross-DBMS tests, grouped counts are explicit and usually easier to port.

## 8. Portable Approach: GROUP BY and Compare Occurrence Counts

Group each distinct row and count its occurrences:

```sql
WITH expected_counts AS (
    SELECT
        category,
        amount,
        note,
        COUNT(*) AS occurrences
    FROM demo_expected_result
    GROUP BY category, amount, note
),
actual_counts AS (
    SELECT
        category,
        amount,
        note,
        COUNT(*) AS occurrences
    FROM demo_actual_result
    GROUP BY category, amount, note
)
SELECT
    e.category AS expected_category,
    e.amount AS expected_amount,
    e.note AS expected_note,
    e.occurrences AS expected_count,
    a.occurrences AS actual_count
FROM expected_counts AS e
FULL OUTER JOIN actual_counts AS a
    ON e.category IS NOT DISTINCT FROM a.category
   AND e.amount IS NOT DISTINCT FROM a.amount
   AND e.note IS NOT DISTINCT FROM a.note
WHERE COALESCE(e.occurrences, 0) <> COALESCE(a.occurrences, 0);
```

This PostgreSQL syntax uses `IS NOT DISTINCT FROM` for null-safe comparison. The output lists tuples whose multiplicities differ.

### 8.1. Why Does GROUP BY Preserve Duplicates?

`GROUP BY` collapses identical rows into a single group while `COUNT(*)` records how many times they appeared. Comparing the two count tables preserves full multiplicity.

### 8.2. Why Is FULL OUTER JOIN Needed?

- Present only in expected: missing from actual.
- Present only in actual: extra row.
- Present in both with different counts: wrong multiplicity.

`INNER JOIN` drops rows appearing on only one side, so it is insufficient for a complete diff.

### 8.3. Null-Safe Equality

In SQL, `NULL = NULL` yields UNKNOWN rather than TRUE. Thus a standard JOIN condition:

```sql
e.note = a.note
```

fails to match two rows whose `note` is NULL.

PostgreSQL `IS NOT DISTINCT FROM` treats two NULLs as equal. In dialects lacking this syntax, write the equivalent condition:

```sql
(
    e.note = a.note
    OR (e.note IS NULL AND a.note IS NULL)
)
```

Repeat this pattern for each column in the comparison key. MySQL provides the null-safe operator `<=>`; other DBMSs have their own idioms.

### 8.4. GROUP BY Has Type-Specific Semantics

Columns used in grouping must have well-defined comparison semantics. For LOBs, JSON, custom types, or special collations, you may need canonicalization or application-side comparison. Not every DBMS allows `GROUP BY` on every type.

## 9. Key-Based Comparison Instead of Full-Row Comparison

Sometimes the contract states each `order_id` has one row and the other columns are payload. You can join on the key and compare each field:

```sql
SELECT
    COALESCE(e.order_id, a.order_id) AS order_id,
    e.status AS expected_status,
    a.status AS actual_status,
    e.amount AS expected_amount,
    a.amount AS actual_amount
FROM expected_orders AS e
FULL OUTER JOIN actual_orders AS a
    ON e.order_id = a.order_id
WHERE e.order_id IS NULL
   OR a.order_id IS NULL
   OR e.status IS DISTINCT FROM a.status
   OR e.amount IS DISTINCT FROM a.amount;
```

This checks:
- Missing or extra keys.
- Differing status.
- Differing amount.

### 9.1. When Is Key Comparison Better Than Row Comparison?

- A unique primary/business key exists.
- You want error messages showing which specific field differed.
- You want to separate missing rows from mutated rows.
- Tables have many columns while only a subset belongs to the contract.

### 9.2. When Is Key Comparison Insufficient?

If valid outputs can have multiple rows per key (e.g., joining an order with multiple tags without projecting tag IDs), joining on that key creates Cartesian matching. Pick a key that uniquely identifies each output row or compare the full projection as a multiset.

Never slap `DISTINCT` on or group by a non-unique key just to simplify tests.

## 10. Sequence Comparison When Ordering Matters

When an API promises:
- Newest orders first.
- Products in priority order.
- Workflow steps by position.
- Paginated results by sort keys.
- Reports sorted by date and code.

then row ordering must be verified.

Example two results:

```text
Expected: 101, 102, 103
Actual:   102, 101, 103
```

The multisets match yet the sequences differ. If the contract requires ascending ID order, `actual` is wrong.

### 10.1. Positional Comparison with ROW_NUMBER

PostgreSQL:

```sql
WITH expected_ordered AS (
    SELECT
        ROW_NUMBER() OVER (
            ORDER BY created_at DESC, order_id DESC
        ) AS position,
        order_id,
        status,
        amount
    FROM expected_orders
),
actual_ordered AS (
    SELECT
        ROW_NUMBER() OVER (
            ORDER BY created_at DESC, order_id DESC
        ) AS position,
        order_id,
        status,
        amount
    FROM actual_orders
)
SELECT
    COALESCE(e.position, a.position) AS position,
    e.order_id AS expected_order_id,
    a.order_id AS actual_order_id,
    e.status AS expected_status,
    a.status AS actual_status
FROM expected_ordered AS e
FULL OUTER JOIN actual_ordered AS a
    ON a.position = e.position
WHERE e.position IS NULL
   OR a.position IS NULL
   OR e.order_id IS DISTINCT FROM a.order_id
   OR e.status IS DISTINCT FROM a.status
   OR e.amount IS DISTINCT FROM a.amount
ORDER BY position;
```

If zero mismatching rows are returned, both sequences match under the defined ordering.

### 10.2. Both Sides Must Share the Same ORDER BY Contract

If `expected` uses `ORDER BY created_at, order_id` while `actual` uses `ORDER BY order_id`, positional comparison reports mismatches. Determine whether that is a real bug or two queries not yet aligned on the same ordering requirement.

### 10.3. Tie-Breakers Must Guarantee Uniqueness

`ORDER BY created_at DESC` does not form a total order if timestamps tie. Add `order_id` or another unique key:

```sql
ORDER BY created_at DESC, order_id DESC
```

Without a tie-breaker, two runs can reorder tied rows while still obeying SQL. Sequence tests become flaky.

### 10.4. Comparing Order Outside the Database

When an application reads a result list, it can compare lists positionally directly. Do this only when the query has a deterministic `ORDER BY`. Otherwise, compare as multisets instead of assuming an unguaranteed order.

## 11. Ordering Within Tie Groups: Groupwise Multiset Comparison

Sometimes business rules require only:
- Grouping by `priority`.
- Items sharing the same priority have no required order.
- Higher-priority groups must appear before lower-priority groups.

In that case, you do not need a total order across every column. Verify:
1. The order of priority groups.
2. The multiset of rows within each group.

Or add a tie-breaker if you want a stricter contract.

Example:

```sql
ORDER BY priority DESC
```

If two tasks share the same priority, their relative order is undefined. If the UI does not care, tests can compare bags inside each priority group. If the UI needs stability, add `task_id ASC`.

## 12. DISTINCT Can Mask Duplicate Bugs

Suppose a correct query must return two distinct orders with the same status:

```text
PAID
PAID
```

If a test runs:

```sql
SELECT DISTINCT status
FROM actual_query;
```

then both the right output and an output missing one order collapse to:

```text
PAID
```

The test loses cardinality signal.

### 12.1. Do Not Canonicalize into a Set When Duplicates Matter

In Java:

```java
Set<Row> expectedSet = new HashSet<>(expectedRows);
Set<Row> actualSet = new HashSet<>(actualRows);
assertEquals(expectedSet, actualSet);
```

This is set comparison. It discards multiplicity.

In Python:

```python
set(expected_rows) == set(actual_rows)
```

also discards multiplicity.

When bag comparison is needed, use a frequency map / `Counter`.

### 12.2. DISTINCT Is Right Only When the Contract Requires Unique Values

If an API genuinely returns a list of distinct categories, `DISTINCT` and set comparison are appropriate. Verify endpoint semantics first rather than adding `DISTINCT` just to make a test pass.

### 12.3. DISTINCT After JOIN Can Hide Cardinality Bugs

A broken JOIN creates duplicates. Adding `DISTINCT` can make the output look clean while hiding a bad JOIN predicate or adding unnecessary sort/hash overhead. Diagnose why duplicates arose before removing them.

## 13. Comparing NULL, Empty, and Missing

Three states can be distinct:
- SQL `NULL`.
- Empty string `''`.
- Missing row / missing field in JSON or API response.

Never merge them into one vague "no data" state.

### 13.1. NULL in Row Comparisons

`IS DISTINCT FROM` in PostgreSQL compares NULLs safely:

```sql
SELECT
    NULL IS DISTINCT FROM NULL AS same_null,
    NULL IS DISTINCT FROM '' AS null_vs_empty,
    NULL IS DISTINCT FROM 0 AS null_vs_zero;
```

Results:
- NULL vs. NULL: not distinct.
- NULL vs. empty string: distinct.
- NULL vs. zero: distinct.

In application tests, use assertions respecting nullability.

### 13.2. Oracle and Empty Strings

Oracle treats zero-length character strings identically to NULL in many contexts. Thus in cross-DBMS tests, an input `''` can store and compare differently than in PostgreSQL or SQL Server. Document dialect semantics clearly.

### 13.3. LEFT JOIN Synthesizes NULLs

A parent without children creates a joined row with NULL child columns. That differs from an existing child row whose nullable attributes happen to be NULL. Use the child's non-NULL primary key to separate "no child" from "child with NULL data."

## 14. Data Types and Precision During Comparison

Not every value should be compared via naive `equals`.

### 14.1. DECIMAL/NUMERIC

For money, use exact decimals. PostgreSQL `NUMERIC`, MySQL `DECIMAL`, SQL Server `DECIMAL`, and Oracle `NUMBER` carry explicit precision and scale.

In Java `BigDecimal`:
- `equals()` checks scale as well.
- `compareTo()` compares numeric value.

For example, `new BigDecimal("1.0").equals(new BigDecimal("1.00"))` is `false`, whereas `compareTo()` returns `0`. Tests must state whether scale is part of the contract or only numeric value.

### 14.2. FLOAT/DOUBLE

Floating-point numbers can have representation error. For approximate calculations, use a tolerance:

\[
|actual - expected| \leq \epsilon_{abs}
\]

Or relative tolerance:

\[
|actual - expected| \leq \epsilon_{rel}\times \max(|actual|, |expected|)
\]

Near zero, absolute tolerance matters most. For very large numbers, relative tolerance helps. Handle `NaN`, `Infinity`, and signed zero explicitly per DBMS/runtime.

Never use tolerance to excuse monetary rounding bugs; money normally belongs in `DECIMAL`/`NUMERIC`.

### 14.3. DATE, TIMESTAMP, and TIME ZONE

- `DATE` represents a calendar date, not an instant.
- Zone-less timestamps carry local wall-clock values.
- `TIMESTAMP WITH TIME ZONE` / equivalents typically represent instants per DBMS rules.
- Timestamp precision differs across DBMSs and drivers.

The same instant rendered in two timezones shares the same point in time while showing different strings. Normalize to a common instant or explicit timezone when the contract compares instants. Never turn `DATE` into a UTC timestamp arbitrarily.

### 14.4. Text, Collation, and Case

`'An'` and `'an'` compare equal or distinct depending on collation and case sensitivity. Accent sensitivity also varies. Tests must use production collations or declared normalization rules.

Never `LOWER()` both sides just to make tests pass when the business requires case sensitivity.

### 14.5. Unicode Normalization

Two visually identical strings can have different Unicode code points (e.g., precomposed vs. base + combining mark). If the system normalizes Unicode, tests must apply the exact normalization form. Otherwise, byte/string equality differs despite identical rendering.

### 14.6. CHAR Padding

Some DBMSs/types pad `CHAR(n)` differently from `VARCHAR`. String comparisons must account for column type and driver mapping. Never auto-trim all strings if trailing spaces carry meaning.

## 15. JSON and Structured Data

JSON follows its own rules:
- Object key order typically carries no data meaning.
- Array element order is significant.
- `null` differs from an omitted key.
- Number formatting can vary (`1`, `1.0`).
- Duplicate object keys have parser-dependent behavior.

Example two objects:

```json
{"name":"An","role":"ADMIN"}
```

```json
{"role":"ADMIN","name":"An"}
```

are structurally equivalent despite key order. By contrast, two arrays:

```json
["A","B"]
```

```json
["B","A"]
```

differ when array order is meaningful.

When testing JSON:
1. Parse into structured data.
2. Canonicalize object key order if key order is insignificant per contract.
3. Preserve array order.
4. Distinguish missing fields from explicit `null`.
5. Compare numbers per contracted type/precision.

Do not compare JSON text byte-for-byte when the contract is structural equality; likewise, never sort arrays when array order carries meaning.

## 16. Comparing Queries Before and After Optimization

A major use case is replacing an old query with a refactored one:
- Subquery rewritten as `JOIN`.
- N+1 rewritten as `SELECT ... IN`.
- `OFFSET` rewritten as keyset pagination.
- ORM fetch strategy changes.
- Aggregation moved from application to SQL.

### 16.1. Differential Testing

Run both the old and new queries against the exact same dataset/snapshot, then compare outputs per contract:
- Bag if order is unspecified.
- Sequence if order is required.
- Key-based comparison if every row has a unique key.
- Tolerance/type-aware comparison for numbers/timestamps where appropriate.

### 16.2. Use the Same Snapshot

If data mutates between runs, two logically equivalent queries can return different outputs. On DBMSs supporting suitable transaction snapshots, run both inside the same snapshot/transaction—or materialize immutable test fixtures.

PostgreSQL `READ COMMITTED` takes a fresh snapshot per statement; to let two queries read the exact same snapshot, use an appropriate isolation level like `REPEATABLE READ` inside one transaction per test contract. Mechanisms differ across DBMSs.

### 16.3. Never Compare Across Asynchronously Replicating Databases

A replica with replication lag can expose a stale snapshot. When testing query logic, run against the exact same database/snapshot or identical fixtures. Testing replication consistency is a separate test with different criteria.

### 16.4. Distinguish Legacy Bugs from Legacy Behavior

The old query may have produced wrong duplicates via a bad JOIN, while the new query correctly eliminates them per business rules. In that case, the difference is intentional. Write assertions against the business contract rather than treating the old query as an infallible oracle.

## 17. Fixtures Needed to Catch Duplicate and Ordering Bugs

A good fixture set includes cases that discriminate semantics:

| Case | Why Needed |
| --- | --- |
| Two rows with identical projection | Catches dropped duplicates |
| Two rows sharing key but differing payload | Catches broken joins/grouping |
| Parent without children | Tests `LEFT JOIN` / empty collections |
| Parent with multiple children | Tests multiplicity |
| Two rows sharing the same sort key | Catches missing tie-breakers |
| NULL and empty string | Distinguishes null semantics |
| Decimals with differing scale | Tests precision |
| Same instant with different offsets | Tests timezones |
| Composed/decomposed Unicode | Tests normalization |
| Multiple tenants sharing local IDs | Tests composite scopes |
| Empty result | Tests empty-set handling |
| Single row | Tests cardinality edge case |
| Extra and missing rows | Tests two-way diff |

If a fixture has only one row per group and no ties or NULLs, many bugs stay hidden.

## 18. Application-Side Comparison: Multiset / Frequency Maps

Once results are loaded into the application and sizes are moderate, count row occurrences with a map.

### 18.1. Python Counter

```python
from collections import Counter

expected = [
    ("PAID", 10, "ok"),
    ("PAID", 10, "ok"),
    ("PENDING", 20, "later"),
]

actual = [
    ("PAID", 10, "ok"),
    ("PENDING", 20, "later"),
    ("PENDING", 20, "later"),
]

expected_counts = Counter(expected)
actual_counts = Counter(actual)

missing_or_extra = expected_counts - actual_counts
extra_or_missing = actual_counts - expected_counts

assert expected_counts == actual_counts
```

`Counter` preserves multiplicity. Both subtractions reveal excess elements on each side. For `Decimal`, datetimes, or JSON, normalize per contract before using them as keys.

### 18.2. Java Frequency Map

```java
Map<RowKey, Long> expectedCounts =
    expectedRows.stream().collect(
        Collectors.groupingBy(
            RowKey::from,
            Collectors.counting()
        )
    );

Map<RowKey, Long> actualCounts =
    actualRows.stream().collect(
        Collectors.groupingBy(
            RowKey::from,
            Collectors.counting()
        )
    );

assertEquals(expectedCounts, actualCounts);
```

`RowKey` is an application-defined canonical record. Avoid using ORM entities directly when lazy fields or `equals`/`hashCode` do not reflect the exact row projection.

### 18.3. Intentional Canonicalization for Java BigDecimal

If `amount` is a `BigDecimal` and scale is not part of the contract, `RowKey` can normalize via `stripTrailingZeros()` or a numeric comparator. If scale matters, preserve it. Never normalize all decimals blindly.

### 18.4. Sequence Comparison with Lists

When ordering is contracted:

```python
assert expected_rows == actual_rows
```

Or in Java:

```java
assertEquals(expectedRows, actualRows);
```

This is valid only when both queries share the exact same total `ORDER BY` and values are normalized per type. Otherwise, tests depend on unguaranteed ordering.

## 19. Comparing Large Results Without Loading Everything into RAM

With millions or tens of millions of rows, materializing both results into lists and `Counter`s can exhaust memory.

### 19.1. With Total Order, Stream Both Results in Parallel

When both queries share an identical total `ORDER BY`, stream sequentially:
1. Read next row from `expected`.
2. Read next row from `actual`.
3. Compare types and values.
4. Report the first differing position.
5. Stop if either stream ends early or mismatches.

Time complexity $O(n)$, auxiliary memory $O(1)$ with genuine driver streaming.

### 19.2. When Only Multiset Matters

Options:
- Sort both sides by full canonical row values and stream-compare.
- `GROUP BY`/count inside the database.
- Use disk-backed external sorting.
- Partition by a stable hash/key and compare each partition.
- Use controlled hash/frequency maps when partitions fit comfortably.

Canonical sorting must preserve duplicates. If a row appears three times, the sorted stream must still emit it three times.

### 19.3. Partitioning Must Keep Identical Copies Together

Partitioning by hashing the entire canonical row guarantees identical copies land in the same partition. Partitioning on an incomplete key or slicing arbitrarily by page offsets can split duplicates across partitions and miss discrepancies.

### 19.4. Hashes/Checksums Are Probabilistic Evidence Only

You can hash each row and aggregate, yet:
- Hash collisions remain theoretically possible.
- Non-canonical serialization produces different bytes for equal values.
- Delimiter-joined columns introduce ambiguity.
- NULLs, types, timezones, and numeric scales require unambiguous encoding.
- Naive XOR/sum of hashes can ignore order or fail to catch multiplicity patterns if poorly designed.

Hashes help screen quickly or isolate differing partitions, yet should not serve as sole proof when false negatives are unacceptable. For exact verification, compare rows or grouped counts.

### 19.5. COUNT and SUM Do Not Prove Two Sets Are Equal

Two results can share identical:
- Row count.
- Total `amount`.
- `MIN`/`MAX`.
- Simple checksums.

while still differing row by row. For example, `[1, 4]` and `[2, 3]` share count and sum. Use aggregates as diagnostics, not proof of equality.

## 20. Comparing Schema and Metadata Beyond Row Values

Two result sets can have identical values yet differ in schema:
- Column names / aliases.
- Column order.
- SQL types.
- Nullability.
- Precision/scale.
- Collations.
- Driver metadata.
- JSON/API field names.

When consumers depend on schema, test metadata too. For instance, changing `amount NUMERIC(12,2)` to `FLOAT` may preserve a few small fixture values while altering downstream precision and behavior.

### 20.1. Column Order

In SQL, consumers usually read columns by label/name; some code uses positional index `getLong(1)`. Changing column order breaks positional readers even when row values look identical. Verify schema or use stable column labels.

### 20.2. Aliases

Renaming alias `customer_name` to `name` can break mappers or JSON contracts. Row-value comparison alone misses this if tests skip metadata.

### 20.3. Type Coercion

`INTEGER` vs. `BIGINT`, `DECIMAL` vs. `DOUBLE`, and `DATE` vs. timestamp can behave differently in applications. Verify types per contract rather than stringifying everything before comparing.

## 21. Regression Testing for Ordering

When an API guarantees sorting, tests must cover:
- Sort direction (`ASC`/`DESC`).
- Tie-breakers.
- NULL placement.
- Collation/case rules.
- Pagination boundaries.
- Duplicate rows.
- Stable ordering across pages.

Example:

```sql
SELECT order_id, priority, created_at
FROM tasks
WHERE tenant_id = $1
ORDER BY
    priority DESC,
    created_at ASC,
    order_id ASC;
```

Test fixtures should include:
- Two tasks with identical `priority`.
- Two tasks with identical `created_at`.
- A task with NULL `priority` if permitted by schema.
- Tasks with distinct `order_id`s.

Assert the exact expected sequence per sort contract.

### 21.1. Pagination and Ordering

A page query:

```sql
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 20;
```

Without a unique sort key, rows can shift positions between requests. For keyset pagination, the cursor must carry all sort keys. Test across page-1 / page-2 boundaries to catch duplicates or skips.

### 21.2. Never Test Pages in Isolation While Ignoring Boundaries

Page 1 and Page 2 might each look valid alone while duplicating a row at the end of Page 1 and start of Page 2. Pagination tests must stitch all pages together and verify:
- Zero unintended duplicates.
- Zero missing rows.
- Global ordering holds.
- Cursor advances forward.

## 22. Differential Testing Across DBMS or Driver Changes

When migrating PostgreSQL to SQL Server/MySQL/Oracle, identical SQL business logic can diverge on:
- NULL ordering.
- Collation/casing.
- Empty strings.
- Timestamp precision/timezones.
- Decimal rounding.
- Boolean mapping.
- JSON semantics.
- `LIMIT`/pagination.
- Duplicate handling in set operators.
- String padding.

### 22.1. Same Fixture, Same Contract

Run identical inputs and equivalent fixtures on both DBMSs. Normalize differences allowed by the contract, then run appropriate bag/sequence comparisons.

Never over-normalize to the point of masking real bugs—for instance, applying `LOWER()` to all text hides case-sensitivity bugs.

### 22.2. Dialect Adapters in Tests

You may run dialect-specific queries while asserting the same output contract:
- Same column names.
- Same semantic types.
- Same nullability.
- Same multiplicity.
- Same ordering when guaranteed.

### 22.3. Test Boundary Data

Especially critical when switching engines:
- `''` and NULL.
- Decimal rounding.
- Timestamps near precision limits.
- Unicode/collations.
- Duplicates in `UNION`/`JOIN`.
- NULLs in sort keys.
- `COUNT` and aggregates over `LEFT JOIN`.

## 23. Metamorphic and Property-Based Testing

Hand-written expected results are not always practical for every input. You can verify relational invariants across runs.

### 23.1. Metamorphic Properties

For a tenant-filtered query:
- Adding rows to tenant 20 must not alter tenant 10's result.
- Adding an unrelated order must not alter another customer's count.
- Changing insertion order must not alter the result sequence when `ORDER BY` is fully specified.
- Re-running on an unchanged snapshot must yield identical results.
- Refactoring to a set-based implementation must preserve the contracted multiset.

### 23.2. Property-Based Generation

Randomly generate:
- Multiple parents/children.
- Childless parents.
- Duplicate projected values.
- NULLs.
- Tied sort keys.
- Multiple tenants.
- Boundary decimals and timestamps.

Then compare the SQL implementation against a simpler oracle or application reference model. Save seeds to reproduce failures.

### 23.3. The Oracle Model Must Share the Same Semantics

If a Python reference model uses `set` while SQL keeps bags, the oracle disagrees wrongly. If the model sorts by Unicode code points while the DB uses a linguistic collation, expected orders diverge. Models must mirror the exact semantics under test.

## 24. Testing Query Equivalence with EXCEPT and Grouped Counts

A practical regression pattern materializes both outputs on the same fixture/snapshot:

```sql
CREATE TEMP TABLE demo_old_output AS
SELECT category, amount, note
FROM demo_expected_result;

CREATE TEMP TABLE demo_new_output AS
SELECT category, amount, note
FROM demo_actual_result;
```

Then run a bag diff via grouped counts or `EXCEPT ALL` if supported by the DBMS.

### 24.1. When to Use EXCEPT ALL

Pros:
- Concise.
- Expresses multiplicity directly.
- Reports excess rows per direction.

Trade-offs:
- Not portable everywhere.
- Data type and equality support depend on the DBMS.
- Can incur heavy sort/hash/temp-space costs on large sets.

### 24.2. When to Use Grouped Counts

Pros:
- Explicitly shows occurrence counts.
- Easily extends into `expected_count`/`actual_count` reports.
- Portable across dialects supporting `GROUP BY`/`FULL JOIN` or equivalents.

Trade-offs:
- Requires null-safe join conditions.
- Requires all relevant types to be groupable.
- Can be expensive on massive datasets.

### 24.3. When to Use Key-Based Diff

Pros:
- Pinpoints missing, extra, and changed rows by key.
- Produces highly readable failure reports.

Trade-offs:
- Valid only when the key is genuinely unique in both outputs.
- Misses multiplicity bugs if the chosen key does not uniquely identify rows.
- Joining on a non-unique key hides or multiplies rows.

## 25. Diff Reports Should Help Debuggers

A test outputting only `expected != actual` is unhelpful on large results.

A good diff report includes:
- Comparison mode: set, bag, or sequence.
- Expected and actual row counts.
- Distinct value counts.
- Missing rows.
- Extra rows.
- Expected vs. actual multiplicity.
- First mismatching position if ordered.
- Differing keys and fields.
- Data types and normalization applied.
- Query/request ID or fixture seed.

Example bag report:

```text
Comparison mode: MULTISET
Expected rows: 5
Actual rows:   5
Distinct rows: 4

Difference:
  Row: ("PAID", 10.00, "ok")
  Expected occurrences: 2
  Actual occurrences:   1

Difference:
  Row: ("PENDING", 20.00, "later")
  Expected occurrences: 1
  Actual occurrences:   2
```

Example sequence report:

```text
Comparison mode: ORDERED
First mismatch at position 3

Expected: (order_id=103, status="PAID")
Actual:   (order_id=102, status="PENDING")
```

## 26. Anti-Patterns When Comparing Results

| Anti-Pattern | Why It Is Wrong | Right Approach |
| --- | --- | --- |
| Converting both results to Sets | Drops duplicates | Frequency map / Counter |
| Adding DISTINCT before comparing | Masks multiplicity | Only use when contract is a unique set |
| Comparing Lists without ORDER BY | Relies on accidental order | Bag comparison or add ORDER BY |
| ORDER BY without a tie-breaker | Ties can reorder arbitrarily | Establish total order |
| One-way EXCEPT only | Misses extra rows | Two-way comparison |
| Using EXCEPT to check duplicates | EXCEPT discards duplicates | EXCEPT ALL or grouped counts |
| INNER JOIN when diffing | Drops missing/extra rows | FULL OUTER JOIN or two anti-joins |
| Using `=` with NULL | NULL never matches NULL | Null-safe comparison |
| Comparing everything as strings | Loses types/precision/timezone | Type-aware canonicalization |
| Calling BigDecimal.equals blindly | Differing scale causes false diff | Define scale vs. value semantics |
| Comparing timestamp text | Offsets/formats differ | Compare instants or local time per contract |
| Lowercasing all text | Hides case-sensitivity bugs | Use exact production collation/contract |
| Sorting solely by timestamp | Ties remain non-deterministic | Add unique tie-breaker |
| Checking count and sum as proof | Different sets share aggregates | Compare rows and multiplicities |
| Hash-only equality | Collision/canonicalization risks | Hash to screen, exact diff to confirm |
| Running old/new queries on different snapshots | Data drift creates fake diffs | Same snapshot or fixed fixture |
| Treating legacy query as absolute oracle | May preserve legacy bugs | Validate against business contract |
| Ignoring schema metadata | Values match while types/aliases change | Test metadata too |
| Testing pages independently | Misses duplicates/skips across page edges | Stitch and verify full pagination |
| Over-normalizing | Hides real bugs | Normalize strictly per contract |

## 27. SQL Result Comparison Workflow

### Step 1 — Define the Contract

Document clearly:
- Grain: what does one row represent?
- Are duplicates valid or forbidden?
- Is ordering required?
- If so, which sort keys and tie-breaker?
- How are NULL, empty, types, and precision defined?
- Are schema/column aliases part of the contract?

### Step 2 — Choose the Comparison Mode

- Set.
- Multiset.
- Sequence.
- Key-based field diff.
- Approximate numeric comparison where appropriate.

### Step 3 — Prepare Bug-Discriminating Fixtures

Include duplicates, ties, NULLs, empty strings, childless parents, multiple tenants, boundary values, and empty results.

### Step 4 — Run Under Comparable Conditions

Use the same dataset/snapshot, parameters, and timezone/collation where contracted. Never let two queries silently read two different data states.

### Step 5 — Compare Bidirectionally

For sets: two-way `EXCEPT`. For bags: `EXCEPT ALL` or grouped counts. For sequences: positional check with identical total `ORDER BY`. For keys: missing/extra keys and field changes.

### Step 6 — Report Concrete Diffs

Show exact rows, counts, positions, or differing fields instead of returning a bare boolean.

### Step 7 — Run Separate Performance/Plan Tests

Result equivalence does not prove the new query is faster. Measure execution time, rows scanned, buffers, network bytes, memory, and plans separately—and never sacrifice semantic correctness for speed.

## 28. Practice Exercises

PostgreSQL exercises use `demo_expected_result` and `demo_actual_result` from Section 5 in the same session. Some exercises require creating extra fixtures.

### Exercise 1 — Set, Bag, and Sequence
For output `A, A, B, C`, write its set, multiset, and sequence representations. Give an example of two outputs that are equal as sets but differ as bags.

### Exercise 2 — SELECT Duplicates
Create a table with three rows sharing status `PAID`. Compare plain `SELECT` with `SELECT DISTINCT`. Which retains occurrence counts?

### Exercise 3 — UNION
Create two sources both containing `PAID`. Compare `UNION` and `UNION ALL`. Explain multiplicity.

### Exercise 4 — JOIN Multiplication
A customer has three orders and two addresses. Joining both collections can produce how many rows? Why is that not necessarily source-data duplication?

### Exercise 5 — Missing ORDER BY
Run a query multiple times with and without an index. Why does differing order not prove a database bug when `ORDER BY` is omitted?

### Exercise 6 — ORDER BY Ties
Create 5 rows sharing `created_at`. Write an `ORDER BY` with a unique tie-breaker. Remove the tie-breaker and explain why sequence tests become flaky.

### Exercise 7 — One-Way EXCEPT
Run `expected EXCEPT actual`. Then reverse it. Which rows are caught in each direction?

### Exercise 8 — EXCEPT ALL
Run a two-way bag diff on the lab fixture. Identify which rows are extra/missing and their multiplicities.

### Exercise 9 — Grouped Counts
Write `expected_counts` and `actual_counts` CTEs, `FULL OUTER JOIN` them, and return all rows with differing counts.

### Exercise 10 — Null-Safe Join
Replace an `IS NOT DISTINCT FROM` condition with `=`. Observe whether rows with NULL `note` match. Write the portable equivalent predicate.

### Exercise 11 — INNER vs. FULL OUTER
Use `INNER JOIN` to compare grouped counts. Create a row appearing on only one side. Why does `INNER JOIN` miss it?

### Exercise 12 — Key-Based Comparison
Create `expected_orders`/`actual_orders` with unique `order_id`. Write a diff reporting missing, extra, and differing `amount`/`status`.

### Exercise 13 — Duplicates Sharing a Key
Create outputs with two rows sharing `order_id` but differing `tag`. Why is a simple join on `order_id` insufficient for comparison?

### Exercise 14 — Sequence via ROW_NUMBER
Materialize two queries under a total `ORDER BY`. Compare rows at every position and report the first mismatch.

### Exercise 15 — Ties in Sequences
Remove the tie-breaker from `ROW_NUMBER`'s `ORDER BY`. Create tied data and explain why positional results are no longer guaranteed.

### Exercise 16 — Null Ordering
Create NULL and non-NULL `due_at` values. Write an `ORDER BY` placing NULLs last using `CASE`. Compare with PostgreSQL `NULLS LAST`.

### Exercise 17 — DISTINCT Masking Bugs
Delete one of the two duplicate rows in `expected` and compare using `DISTINCT`. Why does the test miss the bug?

### Exercise 18 — BigDecimal Scale
In Java, compare `BigDecimal` `1.0` and `1.00` using `equals` and `compareTo`. Choose a contract for `amount`.

### Exercise 19 — Float Tolerance
Compare two floating-point results using absolute and relative tolerance. Handle near-zero, `NaN`, and `Infinity`.

### Exercise 20 — Timestamps and Timezones
Construct the same instant with two different offsets. Normalize to instant and compare. Contrast with `DATE` and local timestamps.

### Exercise 21 — Collation and Case
Compare `'An'` and `'an'` under case-sensitive and case-insensitive collations. Why must tests run with production collations?

### Exercise 22 — JSON Structural Equality
Compare two JSON objects with reordered keys and two JSON arrays with swapped elements. Which part do you canonicalize and which part do you preserve?

### Exercise 23 — Differential Query Testing
Run an old and new query on the same snapshot. Compare multisets and report diffs. Introduce a duplicate bug to confirm the test catches it.

### Exercise 24 — Order Regression
Write an endpoint query contracted for `created_at DESC, order_id DESC`. Build tests with timestamp ties and verify sequence.

### Exercise 25 — Pagination Boundaries
Fetch three consecutive pages. Stitch them together and verify zero duplicates/skips and global ordering. Simulate a sort key changing mid-pagination.

### Exercise 26 — Python Counter
Write a test using `Counter` to compare two lists of tuples with duplicates. Print expected excess and actual excess.

### Exercise 27 — Large Result Streaming
Suppose two results are already sorted under the same total order. Write pseudocode streaming both in parallel to find the first mismatch in $O(1)$ extra memory.

### Exercise 28 — Hashes and Checksums
Design a canonical row encoding and hash. List at least four risks of concluding equality solely from matching hash/checksum totals.

### Exercise 29 — Cross-DBMS Comparison
Compare the same fixture on PostgreSQL and SQL Server or MySQL. Check NULLs, empty strings, decimals, timestamps, collations, and duplicate semantics.

### Exercise 30 — Designing a Comparison Helper
Build a helper accepting two result sets and mode `SET`, `MULTISET`, `ORDERED`, or `KEYED`. Specify type normalization, null handling, diff reporting, fixtures, and snapshot consistency. Write tests proving the helper catches duplicate and tie-order bugs.

## 29. Checklist Before Concluding Two Results Match

### Semantics
- [ ] Defined whether result is set, multiset, or sequence?
- [ ] Clarified whether duplicates are valid or must be eliminated?
- [ ] Included `ORDER BY` when ordering is part of the contract?
- [ ] Sort keys form a total order or tie groups are explicitly handled?
- [ ] Grain / logical key of each row is clear?

### Values
- [ ] NULL, empty, and missing are distinguished?
- [ ] Types, precision, and scale are compared properly?
- [ ] Timestamps, timezones, and precision rules are clear?
- [ ] Collation, casing, Unicode, and padding match rules?
- [ ] JSON objects/arrays are compared per semantics?
- [ ] Numeric tolerances used only when permitted by contract?

### Methodology
- [ ] Set diffs run bidirectionally?
- [ ] Bag diffs preserve multiplicity?
- [ ] `FULL OUTER JOIN` or equivalent catches one-sided rows?
- [ ] Null-safe comparisons used?
- [ ] Key-based comparisons used only when keys are unique?
- [ ] Sequence comparisons share identical `ORDER BY`?

### Testing and Operations
- [ ] Expected and actual run on the same fixture or snapshot?
- [ ] Fixtures cover duplicates, ties, NULLs, and empty results?
- [ ] Pagination tested across page boundaries?
- [ ] Diff reports identify exact rows, counts, positions, or fields?
- [ ] Large results streamed or externally sorted appropriately?
- [ ] Hashes/checksums not relied upon as sole proof?
- [ ] Schema metadata verified when part of the contract?
- [ ] Performance measured separately from correctness?

## 30. Method Selection Flowchart

```text
               TWO SQL RESULTS TO COMPARE
                           |
                           v
              Is ordering part of the contract?
                     /              \
                   Yes               No
                    |                 |
                    v                 v
          Total ORDER BY?       Does multiplicity matter?
              /      \              /       \
            Yes       No          Yes        No
             |         |           |          |
             v         v           v          v
         Sequence   Cannot yet  Multiset     Set
        comparison assert order comparison comparison
             |                      |
             +----------+-----------+
                        |
                        v
                Choose diff method
                  /      |       \
              EXCEPT  GROUP BY   App Counter/
               ALL    + counts   frequency map
                  \      |       /
                   +-----+------+
                         |
                         v
            NULL/type/collation/precision
                         |
                         v
             Same snapshot + useful diff
                         |
                         v
             Separate performance tests
```

## 31. Summary

SQL result comparison must respect data semantics. Because SQL `SELECT` preserves duplicates by default, using a `Set` or `DISTINCT` in tests hides missing or extra rows. Without `ORDER BY`, SQL makes no ordering guarantees; with ties, a tie-breaker is needed for deterministic ordering. Always decide explicitly between **set**, **multiset**, and **sequence** before writing assertions.

For set comparisons, use two-way `EXCEPT`. For multiset comparisons, PostgreSQL offers `EXCEPT ALL`; a more portable pattern groups by the full projection, counts occurrences, and performs a `FULL OUTER JOIN` with null-safe comparisons. For sequence comparisons, attach `ROW_NUMBER()` using the exact same total `ORDER BY` and compare position by position. When a unique key exists, key-based diffs cleanly isolate missing, extra, and modified fields.

Beyond multiplicity and ordering, check NULLs, empty strings, data types, decimal scale, floating-point tolerances, timezones, collations, Unicode normalization, and JSON semantics. When comparing old vs. new queries, execute against the exact same snapshot or fixture; for large results, stream pre-sorted sequences or use grouped counts / external sorting. Hashes and checksums help screen fast, yet never replace exact comparisons.

A strong test does not merely answer "same or different"—it tells you **which row, how many times, at which position, and which field differed**. When comparison modes align with contracts, fixtures cover duplicates/ties/NULLs, and diff reports are clear, query rewrites and result-set debugging become dramatically more reliable.
