# Why Row Order Is Not Guaranteed Without Explicit Sorting

Suppose an application stores six orders. Today, `SELECT * FROM orders` returns the orders in ascending ID order; tomorrow, after adding an index or upgrading the database, the exact same query returns a different order. **Both results can be correct**: because the query did not request any ordering.

This is a core principle of the **relational model**: **row order is not an attribute of a relation**. In SQL, if you want results displayed by date, amount, or identifier, the query author must specify `ORDER BY` explicitly.

This lesson belongs to the **Relational Model** chapter in the **DATABASE_FUNDAMENTALS** module. Understanding this rule prevents bugs when writing basic SQL, building list views and pagination, explaining index effects, and distinguishing **query results** from **how a DBMS stores or executes queries**.

## 1. "Row Order" Can Mean Three Different Things

In database discussions, the word "order" often causes confusion because it has at least three distinct meanings:

| Aspect | Question | Example | Guaranteed by an unsorted `SELECT`? |
| --- | --- | --- | --- |
| **Logical order of a relation** | Does the relation itself have a first row, second row? | The set of orders for a store. | **No**; the relational model defines no row positions. |
| **Physical storage or access order** | How does the DBMS place and read records? | Data pages, index structures, scan order, parallel threads. | **No**; those are implementation details that can change. |
| **Requested result order** | Which row does the application want displayed first? | Newest orders first, then descending order ID when dates tie. | **Yes**, when `ORDER BY` fully specifies the desired order. |

For example, you do not need to know which disk page order 101 sits on to understand "order 101 belongs to customer 7." Physical location can change while the meaning of the row stays the same.

**Key point:** "the row inserted first," "the row found first," and "the row displayed first" are three separate concepts. To determine display order, you must express it as a **sorting condition in the query**.

## 2. Why Does a Relation Have No First or Last Row?

In relational model theory, a **relation** is represented as a **set of tuples** over defined attributes. Under set semantics, tuples have no first, second, or third position.

For instance, the following two presentations describe **the exact same relation** as long as the tuples and attribute values do not change:

| order_id | status |
| ---: | --- |
| 101 | paid |
| 102 | pending |
| 103 | paid |

| order_id | status |
| ---: | --- |
| 103 | paid |
| 101 | paid |
| 102 | pending |

Neither version is "more correct" in terms of relation content. The fact that a table in documentation or a UI draws rows from top to bottom **does not turn display position into an attribute of the data**.

### 2.1. Are the Relational Model and SQL Completely Identical?

Not completely. Theoretical relational modeling uses a **set** of tuples, so no two identical tuples exist in the same relation. SQL usually processes query results as a **bag/multiset**: multiple result rows can be identical unless `DISTINCT` or appropriate constraints are used.

Example:

```sql
SELECT status
FROM orders;
```

If multiple orders have `status = 'paid'`, the result can contain multiple `paid` rows. However, **having duplicate rows** does not mean **having ordered rows**. SQL can retain repeated values while still making no promise about return sequence without `ORDER BY`.

### 2.2. To Store Business Order, Store Data Representing That Order

Suppose a lesson consists of steps required in a specific sequence. That order must be recorded as an attribute, for example:

```text
lesson_steps
-----------
lesson_id | step_no | description
55        | 1       | Mở tài liệu
55        | 2       | Thực hiện bài tập
55        | 3       | Nộp kết quả
```

The application queries with `ORDER BY step_no ASC`. Simply inserting step 1 before step 2 **is not a reliable mechanism** for preserving order.

If multiple steps could share the same step number, decide clearly whether that is valid, whether a `UNIQUE (lesson_id, step_no)` constraint is needed, or whether a tie-breaker criterion must be added on display.

## 3. Running Example: Orders Table

To analyze concretely, suppose we have the following `orders` table. The illustrative SQL syntax works across many popular relational DBMSs; details such as date types, pagination syntax, and `NULL` sorting may vary by product.

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    placed_at TIMESTAMP NOT NULL,
    amount DECIMAL(12, 2) NOT NULL,
    status VARCHAR(20) NOT NULL
);

INSERT INTO orders (order_id, customer_id, placed_at, amount, status)
VALUES
    (103, 7, '2026-12-01 09:00:00', 250000.00, 'paid'),
    (101, 3, '2026-12-01 09:00:00', 120000.00, 'paid'),
    (106, 7, '2026-12-02 10:15:00',      0.00, 'cancelled'),
    (105, 5, '2026-12-02 10:15:00', 300000.00, 'paid'),
    (104, 4, '2026-12-02 10:15:00', 180000.00, 'paid'),
    (102, 3, '2026-12-01 09:45:00',  90000.00, 'pending');
```

Note:

- `order_id` is the primary key, **unique** in the table, yet there is no general SQL rule that `SELECT` sorts by primary key by default.
- `placed_at` is the order placement timestamp, which can **tie** across orders.
- The order in which rows are listed in the `INSERT` statement is only for illustration and **does not establish a permanent display order**.
- `status` has multiple orders sharing the value `paid`.

Consider the query:

```sql
SELECT order_id, placed_at, amount
FROM orders;
```

We know **which rows** qualify to be returned: all six orders in the table. Yet **we cannot deduce** whether the first row is `101`, `103`, or `106`. A DBMS might return some order and repeat that order many times; that is still only an **observed outcome**, not an **SQL language guarantee**.

## 4. Why Can the Same Query Return Different Orders?

A DBMS does not necessarily read data in only one way. It can change its **execution plan** based on table size, data statistics, memory, indexes, or system load.

For example, the same query may be executed via:

- **Table/heap scan:** reading data pages according to the storage engine's mechanisms.
- **Index scan:** traversing an index structure and fetching corresponding rows.
- **Parallel execution:** multiple workers return partial results and the DBMS merges streams; stream completion timing can vary.
- **Joins or aggregations:** the DBMS may use hash join, merge join, hash aggregation, sort aggregation, and other strategies.

```mermaid
flowchart TD
    Q["SELECT from orders, no ORDER BY"] --> P{"Chosen execution plan"}
    P --> A["Table scan"]
    P --> B["Index scan"]
    P --> C["Parallel reads or stream merging"]
    A --> R["Qualifying rows"]
    B --> R
    C --> R
    R --> U["Result: no ordering guarantee"]
    S["SELECT ... ORDER BY placed_at DESC, order_id DESC"] --> O["DBMS orders by requested keys"]
    O --> T["Deterministic result order per criteria"]
```

Therefore, all of the following changes **can** affect the observed order when `ORDER BY` is absent:

1. Inserting, deleting, or updating records.
2. Creating or dropping indexes, changing statistics and query optimization.
3. Reorganizing physical data, partitioning, table maintenance, or migrating to another server.
4. Enabling/disabling parallelism, changing configuration, and changing data volume.
5. Upgrading the DBMS version or changing how the optimizer selects plans.

In practice, on a small table with a stable plan, results **often look sorted**. That phenomenon easily tempts developers into relying on an ordering rule the DBMS never promised to preserve.

### An Index Is Not a Result Order Guarantee

Even if `order_id` is a `PRIMARY KEY` and the DBMS stores data in a key-ordered structure, the statement:

```sql
SELECT order_id
FROM orders;
```

still **does not express a requirement to display order IDs in ascending order**. If that is needed, write:

```sql
SELECT order_id
FROM orders
ORDER BY order_id ASC;
```

An index can help the DBMS **execute `ORDER BY` more efficiently**, yet it does not replace the `ORDER BY` clause. Never infer that an index or physical storage layout will make results stay sorted by default.

## 5. Using ORDER BY to Define Result Order

`ORDER BY` explicitly states the **sort expressions** and sort directions:

- `ASC`: ascending, typically the default if direction is omitted.
- `DESC`: descending.
- Multiple expressions: sort by the first expression; on ties, evaluate the next expression.

For example, displaying orders with **newer placement timestamps first**:

```sql
SELECT order_id, placed_at, amount, status
FROM orders
ORDER BY placed_at DESC;
```

This statement guarantees that a row with a later `placed_at` precedes a row with an earlier `placed_at`. **However, orders 104, 105, and 106 share the exact same timestamp** `2026-12-02 10:15:00`, so the relative order among these three orders **remains undefined**.

For a total order, add a unique tie-breaker key:

```sql
SELECT order_id, placed_at, amount, status
FROM orders
ORDER BY placed_at DESC, order_id DESC;
```

On the sample data, the result order is:

| Position | order_id | placed_at |
| ---: | ---: | --- |
| 1 | 106 | 2026-12-02 10:15:00 |
| 2 | 105 | 2026-12-02 10:15:00 |
| 3 | 104 | 2026-12-02 10:15:00 |
| 4 | 102 | 2026-12-01 09:45:00 |
| 5 | 103 | 2026-12-01 09:00:00 |
| 6 | 101 | 2026-12-01 09:00:00 |

Rows with equal timestamps are broken by `order_id DESC`. Because `order_id` is the primary key, no two orders in the table share the same `(placed_at, order_id)` pair. Under the **same data state and comparison rules**, the order is completely deterministic.

**`ORDER BY` does not move or rewrite records to "re-sort the table."** It places a requirement on the **query's output order**. The DBMS may perform an explicit sort or exploit an existing index to produce the result.

### 5.1. Multi-Column Sorting Does Not Mean Independent Sorting per Column

```sql
SELECT order_id, status, amount
FROM orders
ORDER BY status ASC, amount DESC, order_id ASC;
```

The DBMS first orders by `status` (based on text comparison rules), then among rows sharing the same `status` orders by `amount` descending; if still tied, it orders by `order_id` ascending. The entire table is not simultaneously globally sorted by `status` and globally sorted by `amount`.

If the goal is "prioritize status `paid` at the top," express that business rule explicitly:

```sql
SELECT order_id, status, placed_at
FROM orders
ORDER BY
    CASE WHEN status = 'paid' THEN 0 ELSE 1 END ASC,
    placed_at DESC,
    order_id DESC;
```

Under this rule, `paid` orders come before all other statuses regardless of the alphabetical value of the status strings.

## 6. What to Watch Out for When Sorting Dates, Strings, Numbers, and NULLs?

Ordering depends not only on `ASC`/`DESC` direction, but also on **data types and comparison rules**.

### 6.1. Dates, Times, and Time Zones

If you need "newest orders," use the column representing the **true business timestamp**, such as `placed_at`. Do not assume a larger ID means a later order; IDs may be pre-allocated, imported from external sources, or generated across multiple systems.

For temporal data, understand whether a column stores an **absolute instant**, **local date/time**, or merely a **text string**, and how the application normalizes time zones. The example above uses `TIMESTAMP` for illustration; specific timezone handling differs across DBMSs and column types.

### 6.2. Text Sorting and Collation

`ORDER BY full_name ASC` does not necessarily match the dictionary order users expect in every language. Uppercase/lowercase ordering, Vietnamese diacritics, and special characters depend on **collation** and DBMS configuration.

If business logic requires consistent name ordering, specify the desired collation, normalize data where appropriate, and test on the target DBMS. To break ties when multiple names compare equal, add an identifier key:

```sql
SELECT customer_id, full_name
FROM customers
ORDER BY full_name ASC, customer_id ASC;
```

This is a **hypothetical query example** assuming a `customers` table with those two columns; the `customers` table was not created in the Section 3 sample dataset.

### 6.3. NULLs Are Not Sorted the Same Way Across All DBMSs

For nullable columns, the position of `NULL` values under `ASC`/`DESC` **varies by DBMS**. Some products support `NULLS FIRST` or `NULLS LAST`; do not assume that syntax works everywhere.

To push orders **without a delivery date** to the bottom of a list, you can use a `CASE` expression in standard SQL syntax:

```sql
SELECT order_id, delivered_at
FROM deliveries
ORDER BY
    CASE WHEN delivered_at IS NULL THEN 1 ELSE 0 END ASC,
    delivered_at ASC,
    order_id ASC;
```

`deliveries` here is a **hypothetical table** containing `order_id` and `delivered_at`; the example demonstrates placing `NULL` last. Rows with equal delivery dates are broken by `order_id`. Clarify what `NULL` means in business terms: "not yet delivered," "not yet recorded," and "not applicable" may need distinct representation in the schema.

## 7. Operations Commonly Mistaken for Implicitly Sorting

Without an `ORDER BY` on the outermost query, the following operations **do not guarantee output order**:

| Construct | What does it actually do? | Wrong inference to avoid |
| --- | --- | --- |
| `WHERE` | Filters rows by condition. | "Filtering preserves the order previously seen in the table." |
| `JOIN` | Combines rows from sources by condition. | "Rows are returned in the left table's order." |
| `GROUP BY` | Groups rows to compute or select per-group expressions. | "Groups will be sorted by the `GROUP BY` column." |
| `DISTINCT` | Removes duplicate result rows over selected expressions. | "Because it deduplicates, results automatically sort ascending." |
| `UNION` | Combines and deduplicates records under set rules. | "The result preserves the order of each branch query." |
| `UNION ALL` | Combines results and keeps duplicate rows. | "The first branch always comes before the second branch." |
| `PRIMARY KEY` / index | Identifies rows and/or accelerates access. | "Reading without sorting defaults to key order." |
| View or CTE | Encapsulates a query expression or sub-part of a query. | "If it sorts inside, the outer query stays sorted." |

### 7.1. GROUP BY Is Not Synonymous with ORDER BY

The query:

```sql
SELECT customer_id, COUNT(*) AS total_orders
FROM orders
GROUP BY customer_id;
```

counts each customer's orders, yet does not request listing customers ascending or descending by `customer_id`. To show customers with the most orders first:

```sql
SELECT customer_id, COUNT(*) AS total_orders
FROM orders
GROUP BY customer_id
ORDER BY total_orders DESC, customer_id ASC;
```

On the sample data, customers 3 and 7 both have two orders; `customer_id ASC` defines the order between them.

### 7.2. DISTINCT Is Not a Sort Either

```sql
SELECT DISTINCT status
FROM orders;
```

returns distinct statuses such as `paid`, `pending`, `cancelled`, yet the order of those statuses is not guaranteed.

```sql
SELECT DISTINCT status
FROM orders
ORDER BY status ASC;
```

adds the requirement to sort statuses using the DBMS's text comparison rules.

### 7.3. ORDER BY Inside a Subquery Does Not Replace Outer ORDER BY

Suppose we want to **pick the three newest orders** yet **display those three orders from oldest to newest**:

```sql
SELECT order_id, placed_at
FROM (
    SELECT order_id, placed_at
    FROM orders
    ORDER BY placed_at DESC, order_id DESC
    LIMIT 3
) AS newest
ORDER BY placed_at ASC, order_id ASC;
```

The inner `ORDER BY` combined with `LIMIT 3` determines **which three orders are selected**: 106, 105, 104. The outermost `ORDER BY` determines the **display order**: 104, 105, 106.

The `LIMIT` syntax here is used in several DBMSs such as PostgreSQL, MySQL, and SQLite; others may use `FETCH FIRST`, `OFFSET … FETCH`, or `TOP`. Never rely on an `ORDER BY` placed inside a subquery, view, or CTE as an ordering guarantee for the **outermost query**.

### 7.4. ORDER BY in a Window Function Does Not Sort the Whole Result

The query:

```sql
SELECT
    order_id,
    customer_id,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY placed_at DESC, order_id DESC
    ) AS row_num
FROM orders;
```

`ORDER BY` inside `OVER (...)` governs how rows are numbered **within each customer partition**, yet does not request a return order for the **entire result**. To present results ordered by customer and row number:

```sql
SELECT
    order_id,
    customer_id,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY placed_at DESC, order_id DESC
    ) AS row_num
FROM orders
ORDER BY customer_id ASC, row_num ASC;
```

## 8. LIMIT, OFFSET, and the "Get Top N Rows" Bug

When writing:

```sql
SELECT order_id, placed_at
FROM orders
LIMIT 3;
```

the application only asks for **at most three rows**, without saying **which three rows**. If the DBMS switches scan plans, the set of three output rows can change. This is a serious bug if the UI labels it "Three Newest Orders."

Explicitly stating the requirement:

```sql
SELECT order_id, placed_at
FROM orders
ORDER BY placed_at DESC, order_id DESC
LIMIT 3;
```

With the sample data, this returns `106`, `105`, `104` in that order.

### 8.1. An ORDER BY Without Tie-Breaking Can Still Make LIMIT Unstable

Suppose an application writes:

```sql
SELECT order_id, placed_at
FROM orders
ORDER BY placed_at DESC
LIMIT 2;
```

All three orders 104, 105, and 106 share the same `placed_at`. Thus the DBMS is permitted to return **any two of the three tied orders**, as long as they belong to the newest timestamp group.

If stable display matters, use `ORDER BY placed_at DESC, order_id DESC` to provide a unique tie-breaker key. Then `LIMIT 2` selects 106 and 105 in the example.

### 8.2. OFFSET Requires Clear Ordering

Example first page with two orders:

```sql
SELECT order_id, placed_at
FROM orders
ORDER BY placed_at DESC, order_id DESC
LIMIT 2 OFFSET 0;
```

Second page:

```sql
SELECT order_id, placed_at
FROM orders
ORDER BY placed_at DESC, order_id DESC
LIMIT 2 OFFSET 2;
```

If data **does not change between the two queries**, page one is 106, 105; page two is 104, 102. Omitting `ORDER BY` leaves the two pages with no defined row-partitioning sequence, making duplicates or skipped records easy to hit across queries.

**Even a complete `ORDER BY` does not guarantee pagination stays identical across points in time.** If a new order is inserted between two page fetches, `OFFSET` positions can shift. Therefore, you must also account for **data changing between reads**, not just sorting.

## 9. Cursor Pagination: Using Sort Keys as the Continuation Point

For a large list sorted by `placed_at DESC, order_id DESC`, the application can remember the **last value pair from the previous page** and fetch records strictly after that pair. This technique is commonly called **keyset pagination** or **cursor pagination**.

For example, after the first page of `paid` orders, the application saves:

```text
last_placed_at = '2026-12-02 10:15:00'
last_order_id  = 104
```

Next page:

```sql
SELECT order_id, placed_at, amount
FROM orders
WHERE status = 'paid'
  AND (
      placed_at < :last_placed_at
      OR (
          placed_at = :last_placed_at
          AND order_id < :last_order_id
      )
  )
ORDER BY placed_at DESC, order_id DESC
LIMIT 2;
```

In the example, `:last_placed_at` and `:last_order_id` are **hypothetical bound parameters** safely passed by the application; actual parameter syntax depends on the library and DBMS. Among `paid` orders, the first page retrieves 105, 104; the next page retrieves 103, 101.

The condition uses `<` because **both keys are sorted descending**. If you change sort directions, have `NULL`s, or use other sort expressions, you must redesign the condition accordingly.

| Pagination method | Common advantages | Things to watch out for |
| --- | --- | --- |
| `LIMIT … OFFSET` with complete `ORDER BY` | Easy to request page N, familiar syntax. | Large offsets can be costly; inserts/deletes shift row positions. |
| Keyset on unique sort key tuple | Resumes from prior position; often efficient with a matching index. | Harder to "jump straight to page N"; requires keeping cursor and writing condition properly. |

Keyset avoids many **position-shift bugs from inserts/deletes ahead of the cursor**, yet **does not automatically guarantee an immutable data snapshot**: if a record's `placed_at` or `status` changes or it is deleted between reads, results can vary. To ensure a list matches a **single point in time**, consider snapshots, transactions with suitable isolation levels, or a business-level dataset freezing mechanism.

## 10. Performance: ORDER BY Can Consume Resources, but Removing It Is Not the Right Fix

Sorting a large set can require CPU, memory, and temporary disk space. When only the first few rows are needed, the DBMS may use a **top-N** strategy or leverage a matching index instead of sorting the entire dataset; the optimizer chooses the specific plan.

Example of a repeated query:

```sql
SELECT order_id, placed_at, amount
FROM orders
WHERE status = 'paid'
ORDER BY placed_at DESC, order_id DESC
LIMIT 20;
```

In principle, an index supporting filtering and sorting on `status`, `placed_at`, `order_id` can help this query:

```sql
CREATE INDEX idx_orders_status_placed_id
ON orders (status, placed_at DESC, order_id DESC);
```

However, **measure with execution plans and real data** before concluding an index helps: DBMSs differ in index direction support, sort optimizations, and index utilization. Indexes also occupy storage and increase write/update overhead.

If a query is slow, check:

1. Can we filter down to only needed rows before sorting?
2. Do we truly need to return thousands of records at once, or can we paginate?
3. Do the sort expressions and filter conditions match an existing index?
4. Are there many tied rows needing a unique tie-breaker key?
5. Is the execution plan sorting an oversized region or spilling to temporary storage?

**Never delete `ORDER BY` merely because results "still look right."** When a UI or algorithm needs ordering, `ORDER BY` is part of **correctness**, not just a display detail.

## 11. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Inserted first means read first on `SELECT`." | Insertion order is not a result-order guarantee. |
| "Having a `PRIMARY KEY` means the table sorts by primary key by default." | A primary key identifies rows and enforces uniqueness; to sort, write `ORDER BY`. |
| "The DBMS always returns rows randomly without `ORDER BY`." | Not necessarily random; order is simply **unguaranteed** and can look stable for a long time. |
| "`GROUP BY` or `DISTINCT` sorts automatically." | Those operations determine groups/deduplication, not presentation order. |
| "`ORDER BY placed_at` is enough for all rows to hold fixed positions." | Rows tied on `placed_at` can swap places; add a unique tie-breaker key. |
| "`LIMIT 10` means the first ten inserted records." | There is no "first" in a business sense without an explicit ordering key. |
| "If a view or CTE has `ORDER BY`, the outer query needs no sort." | Final result ordering must be requested on the outermost query. |
| "`ROW_NUMBER() OVER (ORDER BY ...)` sorts output rows automatically." | It defines numbering order within the window; output still needs an outer `ORDER BY`. |
| "With `ORDER BY`, page 2 can never repeat a record." | Ordering must break ties; data changing between page fetches can still cause duplicates/gaps. |
| "A sorted index makes dropping `ORDER BY` safe." | An index is an execution tool, not a substitute for SQL's ordering contract. |

## 12. Worked Practice Exercises

### Exercise 1 — Identifying Guarantees

With the `orders` table from Section 3, evaluate:

```sql
SELECT order_id
FROM orders
WHERE status = 'paid';
```

Question: if the current result is `101, 103, 104, 105`, can we say the DBMS **always** returns `order_id` ascending?

**Answer:** No. The query only filters `paid` orders and requests no ordering. To guarantee ascending order, add `ORDER BY order_id ASC`.

### Exercise 2 — Finding a Tie-Breaker Key

Requirement: **Display newest orders first; when two orders have the same timestamp, the larger order ID comes first.**

**Answer:**

```sql
SELECT order_id, placed_at
FROM orders
ORDER BY placed_at DESC, order_id DESC;
```

The pair `(placed_at, order_id)` breaks all ties because `order_id` is unique in the table.

### Exercise 3 — LIMIT Without Specifying Which Rows

Point out the issue with:

```sql
SELECT order_id, amount
FROM orders
LIMIT 2;
```

**Answer:** It is undefined which two rows will be picked. If the goal is the two highest-amount orders, use:

```sql
SELECT order_id, amount
FROM orders
ORDER BY amount DESC, order_id DESC
LIMIT 2;
```

On the sample data, this returns `105` (300,000) and `103` (250,000). If the requirement includes only `paid` orders, add `WHERE status = 'paid'`.

### Exercise 4 — Does GROUP BY Sort by Customer ID?

```sql
SELECT customer_id, COUNT(*) AS total_orders
FROM orders
GROUP BY customer_id;
```

**Answer:** No. To put the group with the most orders first and break ties by ascending customer ID, add:

```sql
ORDER BY total_orders DESC, customer_id ASC;
```

### Exercise 5 — Explaining Order Changes After Adding an Index

A report uses `SELECT * FROM orders`. After operations adds an index, rows appear in a different order. Is this necessarily a DBMS bug?

**Answer:** No. Without `ORDER BY`, output order is not guaranteed. An index can cause the optimizer to choose a different access path. The fix is to identify the required business order and express it explicitly in the query.

### Exercise 6 — Choosing a Pagination Method

An application displays a very long order history sorted by `placed_at DESC, order_id DESC`. Each time it only needs the next page, with no need to jump straight to page 1000. Choose large `OFFSET` or keyset?

**Suggested answer:** Keyset is a strong choice when a suitable index exists: store the `(placed_at, order_id)` pair from the end of the previous page and query rows following that pair. Handle cases where data and sort keys change between reads.

### Exercise 7 — Window Order vs. Display Order

A query uses `ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY placed_at DESC)`. Question: is the output automatically sorted by `customer_id` ascending?

**Answer:** No. `ORDER BY` inside a window function affects only numbering within each partition; an outer `ORDER BY customer_id ASC, ...` at the end of the query is required to sort the output. You should also add `order_id` as a tie-breaker inside the window if timestamps can tie.

## Key Takeaways

**The relational model does not treat row order as data.** SQL without `ORDER BY` can return the **exact right set or multiset of rows** while returning them in whatever order suits the execution plan. Thus, one run that looks ordered creates no guarantee for the next run.

Whenever order matters, **write `ORDER BY` on the final query**, choose the right business attributes, define tie-breaking rules (typically using a unique key), and apply `LIMIT` or pagination on top of that order. If data changes between queries, also consider consistency and snapshot mechanisms, because **deterministic ordering and stable data state are two distinct requirements**.
