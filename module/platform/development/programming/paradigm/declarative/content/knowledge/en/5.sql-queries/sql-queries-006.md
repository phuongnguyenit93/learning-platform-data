# DISTINCT, Set Operations, and the Impact of Duplicate Data

When querying data, one row looking like another does not necessarily mean it is redundant data. Two transactions can have the same amount while being two separate purchases; two people can share a name while being two different individuals; a record can appear multiple times because a JOIN pairs one entity with multiple related entities. To handle this properly, you need to understand **at what level duplicates are occurring and which occurrences the business question needs to keep or remove**.

SQL supports set operations and the **DISTINCT** keyword to control duplication. However, SQL query semantics are typically multiset (bag/multiset), where a row can appear multiple times. Deduplication alters row counts, aggregate results, and sometimes business meaning. Therefore, DISTINCT and set operations must be used as part of the result specification.

## 1. Set and Multiset: Two Ways of Viewing Data

In mathematics, a **set** cares only about which elements are present. An element is not counted multiple times. For example:

\[
A = \{1, 2, 3\}
\]

Writing the element 2 again does not change the set:

\[
\{1, 2, 2, 3\} = \{1, 2, 3\}
\]

A **multiset** (or bag) cares about the multiplicity (number of occurrences) of each element. A multiset can be denoted with multiplicities:

\[
M = \{1^1, 2^2, 3^1\}
\]

where exponents represent how many times an element appears. With a multiset, two records with identical values can still represent two separate occurrences.

SQL usually preserves multiset semantics for query results. For example:

~~~sql
SELECT city
FROM customers;
~~~

If 100 customers live in the same city, that city can appear 100 times in the result. The query returns one value per input row; it does not automatically remove identical values.

To turn the result into distinct values, state it explicitly:

~~~sql
SELECT DISTINCT city
FROM customers;
~~~

The result then contains one row per distinct city value according to the DBMS's comparison rules.

The crucial point is distinguishing:

- **Display value duplication:** two rows share the same values in the columns being viewed.
- **Identity duplication:** two rows share the same business key or identifier according to system rules.
- **Event duplication:** the same event was recorded multiple times due to retries, repeated syncs, or data entry errors.
- **Valid multiple occurrences:** two rows look identical in certain attributes yet represent two separate events.

You cannot conclude a row is redundant simply because the displayed columns match.

## 2. At What Level Does DISTINCT Deduplicate?

### 2.1. DISTINCT on a Single Column

If the question is "what order statuses exist?", we only need distinct status values:

~~~sql
SELECT DISTINCT status
FROM orders;
~~~

Each status appears at most once in the result. The number of result rows is the number of distinct status values, not the number of orders.

### 2.2. DISTINCT on Multiple Columns

`DISTINCT` applies to **the entire combination of expressions in the SELECT list**, not independently per column:

~~~sql
SELECT DISTINCT city, country
FROM customers;
~~~

The query returns each `(city, country)` pair once. If two customers are both in Hanoi, Vietnam, that pair appears only once. If two cities share a name in different countries, the two pairs remain distinct.

This differs from requesting "pick any one city per country". `DISTINCT` does not pick a representative row per group; it removes rows sharing the same complete combination of selected values.

### 2.3. DISTINCT and NULL

In `DISTINCT` results, rows with the same combination of values—including `NULL` values in the same positions—are treated as duplicates under SQL's deduplication semantics. Thus:

~~~sql
SELECT DISTINCT phone_number
FROM customers;
~~~

can return just one `NULL` row even though many customers have not provided a phone number.

This does not mean ordinary comparison `NULL = NULL` returns `TRUE`. In conditional expressions, comparisons with `NULL` normally yield `UNKNOWN`. `DISTINCT` and equality comparison are two different semantic contexts.

### 2.4. DISTINCT Does Not Pick a Representative Row

Suppose each customer has multiple orders and we want the most recent order for each customer. The following query does not solve that requirement:

~~~sql
SELECT DISTINCT customer_id, created_at
FROM orders;
~~~

It only removes identical `(customer_id, created_at)` pairs. A customer with multiple distinct order timestamps will still appear in multiple rows.

If you need to select one representative row by a "newest" rule, express the row selection rule:

~~~sql
WITH ranked_orders AS (
    SELECT
        order_id,
        customer_id,
        created_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY created_at DESC, order_id DESC
        ) AS row_num
    FROM orders
)
SELECT order_id, customer_id, created_at
FROM ranked_orders
WHERE row_num = 1;
~~~

`PARTITION BY` partitions orders by customer; `ORDER BY` determines which order ranks first; `ROW_NUMBER` numbers each order within the group. Adding `order_id` as a secondary criterion makes the result deterministic when multiple orders share the same timestamp. If business rules use another priority criterion, update the ordering accordingly.

## 3. DISTINCT and Aggregate Operations

`DISTINCT` can be used inside certain aggregate functions to change the set of values being computed.

~~~sql
SELECT
    COUNT(*) AS order_rows,
    COUNT(customer_id) AS rows_with_customer,
    COUNT(DISTINCT customer_id) AS unique_customers
FROM orders;
~~~

The three expressions answer three different questions:

- `COUNT(*)` counts all rows.
- `COUNT(customer_id)` counts rows where `customer_id` is not `NULL`.
- `COUNT(DISTINCT customer_id)` counts distinct, non-NULL `customer_id` values.

For example, if the data has `customer_id` values A, A, B, NULL, the three results are 4, 3, and 2 respectively.

### 3.1. SUM(DISTINCT ...) Can Distort Meaning

A common mistake is using `SUM(DISTINCT amount)` to avoid double-counting after a JOIN:

~~~sql
SELECT SUM(DISTINCT amount)
FROM order_items;
~~~

Suppose there are two valid line items, each with `amount` equal to 100. The correct total is 200. `SUM(DISTINCT amount)` adds the value 100 only once, returning 100.

`SUM(DISTINCT expression)` deduplicates **identical expression values**, not duplicate records by transaction ID or line-item key. To avoid multiplication caused by JOINs, fix the join condition or aggregate at the right grain before joining. Never use `DISTINCT` on monetary amounts as a substitute for identifying record identity.

### 3.2. COUNT(DISTINCT ...) Across Multiple Attributes

Counting the number of unique value pairs can be expressed by generating the set of pairs and then counting:

~~~sql
SELECT COUNT(*)
FROM (
    SELECT DISTINCT customer_id, product_id
    FROM order_items
) AS customer_products;
~~~

The subquery produces each customer-product pair once; the outer query counts the pairs. Syntax like `COUNT(DISTINCT col1, col2)` can vary across DBMSs, so the subquery form is typically easier to read and more portable.

## 4. UNION and UNION ALL

`UNION` combines the results of two queries that are compatible in column count and corresponding data types.

### 4.1. UNION Deduplicates

~~~sql
SELECT email FROM customers_2025
UNION
SELECT email FROM customers_2026;
~~~

`UNION` returns distinct rows from the combined result. If the same email appears in both sources, that email appears only once in the result.

Compatibility requirements for the two branches include:

- Same number of columns.
- Columns in matching positions must have combinable data types according to DBMS rules.
- Column order must carry the same meaning.

`UNION` compares **the entire row across columns at corresponding positions** to detect duplicates. If two rows share the same email but differ in another column in the `SELECT` list, they remain two distinct rows. Comparison rules are also influenced by DBMS data types and collation.

Result column names are normally taken from the first branch. If clear names are needed, assign aliases in the first branch.

### 4.2. UNION ALL Preserves Multiplicity

~~~sql
SELECT email FROM customers_2025
UNION ALL
SELECT email FROM customers_2026;
~~~

`UNION ALL` keeps every row from both branches, including identical values. If email X appears twice in the first source and three times in the second source, the result contains five occurrences of X.

### 4.3. Choosing UNION vs. UNION ALL

| Criterion | UNION | UNION ALL |
|---|---|---|
| Duplicates | Removes duplicate rows in combined result | Preserves all occurrences |
| Meaning | Union of sets of distinct values | Concatenation of row streams |
| Cost | Typically requires a deduplication step | Typically less work |
| When to use | Need a list of unique values | Each occurrence is meaningful or source data must be preserved as-is |

Do not assume `UNION` is always better just because the result is shorter. If two sources are independent event streams, the same row values can represent two valid occurrences. Deduplicating loses occurrence-count information.

Conversely, if the goal is a list of unique identifiers to send a notification once, `UNION` may align better with the contract than `UNION ALL`.

### 4.4. Result Order of UNION

`UNION` and `UNION ALL` do not guarantee row order. If sorting is needed, place `ORDER BY` at the end of the entire combined expression:

~~~sql
SELECT city FROM customers
UNION
SELECT city FROM suppliers
ORDER BY city;
~~~

`ORDER BY` applies to the combined result. Do not rely on incidental branch ordering or table storage order.

## 5. INTERSECT and EXCEPT

Besides `UNION`, SQL also provides set operations to obtain the intersection and difference between two results.

### 5.1. INTERSECT

`INTERSECT` returns rows that appear in both results:

~~~sql
SELECT customer_id FROM customers_2025
INTERSECT
SELECT customer_id FROM customers_2026;
~~~

The query finds customers present in both datasets. By default semantics, `INTERSECT` deduplicates and returns each distinct row once.

### 5.2. EXCEPT

`EXCEPT` returns rows belonging to the left result that do not belong to the right result:

~~~sql
SELECT customer_id FROM customers_2025
EXCEPT
SELECT customer_id FROM customers_2026;
~~~

The query finds customers present in the 2025 set but absent from the 2026 set. The operation is order-sensitive with respect to its two branches: swapping the two queries changes the meaning.

Some DBMSs use a different keyword, such as `MINUS`, or differ in level of support. Check the syntax of the DBMS in use.

`INTERSECT` and `EXCEPT` also require both branches to have the same number of columns and combinable corresponding data types. Duplicate detection is based on the entire combination of columns at corresponding positions, similar to `UNION`. When comparing rows for deduplication, `NULL` values in corresponding positions are treated under the "not distinct" rule of set operations, unlike ordinary equality comparison with `=`.

### 5.3. Comparison Example of the Three Operations

Suppose:

~~~text
A = {1, 1, 2, 3}
B = {2, 2, 3, 4}
~~~

Under the set semantics of the default operations:

| Operation | Distinct Result | Meaning |
|---|---|---|
| A UNION B | {1, 2, 3, 4} | In A or B |
| A INTERSECT B | {2, 3} | In both A and B |
| A EXCEPT B | {1} | In A and not in B |
| B EXCEPT A | {4} | In B and not in A |

These results do not preserve element multiplicities. When occurrence counts matter, examine the `ALL` variants if the DBMS supports them.

## 6. Set Operations with ALL Variants

Some DBMSs support `UNION ALL`, `INTERSECT ALL`, and `EXCEPT ALL`. The `ALL` variants handle occurrence counts according to multiset rules:

- `UNION ALL` adds the occurrence counts from both sides.
- `INTERSECT ALL` keeps an occurrence count equal to the minimum of the two sides.
- `EXCEPT ALL` keeps the remaining occurrence count on the left after subtracting the occurrence count on the right, not less than 0.

Example with element 2:

~~~text
A has 2 occurrences of 2
B has 1 occurrence of 2
~~~

- `UNION ALL` has 3 occurrences of 2.
- `INTERSECT ALL` has 1 occurrence of 2.
- `A EXCEPT ALL B` leaves 1 occurrence of 2.

Not every DBMS supports all `ALL` variants. When multiset computation is needed without built-in syntax, group each side by key and occurrence count, then combine the counts per business rules.

## 7. Where Does Duplicate Data Come From?

To handle duplicates correctly, understand their origin. Common causes include:

### 7.1. Repeatedly Submitted or Imported Records

An application retries a request after a timeout; a sync job reruns a batch; a user uploads the same file twice. If the system lacks an idempotency key or event recognition rule, the same transaction may be written multiple times.

In this case, deduplicating by event identity may be appropriate. However, you must define the event key and the policy for choosing the canonical record, such as the latest version or the confirmed record.

### 7.2. Two Different Events Having the Same Values

Two customers sharing a name, two orders having the same total, or two payments with the same amount do not mean they are the same record. Using `DISTINCT` on non-identifying columns can mistakenly merge independent events.

### 7.3. JOIN Increasing Row Counts

A customer with multiple orders appears multiple times after joining customers with orders. Joining further with order lines increases occurrences via one-to-many relationships. This is a result of relationship cardinality, not necessarily duplicate data to eliminate.

### 7.4. Formatting Differences

Two codes can differ due to whitespace, casing, equivalent Unicode characters, or normalization rules. Before deduplicating, define the normalization transformation and check the risk of merging two distinct identifiers into one.

### 7.5. Data Sources with Overlapping Scope

Two systems may both store a customer or publish an event. When merging, you need global identity, source priority, and conflict resolution rules.

## 8. Distinguishing Duplicate Detection from Canonical Record Selection

`DISTINCT` only returns distinct value combinations. It does not determine which record is the right one if multiple records share the same key but differ in attributes.

To detect duplicated keys:

~~~sql
SELECT transaction_id, COUNT(*) AS occurrences
FROM transactions
GROUP BY transaction_id
HAVING COUNT(*) > 1;
~~~

This query tells you which `transaction_id` values appear multiple times. It does not decide which record to keep.

If the rule is to keep the newest record per `transaction_id`:

~~~sql
WITH ranked AS (
    SELECT
        transaction_id,
        status,
        amount,
        updated_at,
        ROW_NUMBER() OVER (
            PARTITION BY transaction_id
            ORDER BY updated_at DESC, ingestion_id DESC
        ) AS rn
    FROM transaction_events
)
SELECT transaction_id, status, amount, updated_at
FROM ranked
WHERE rn = 1;
~~~

The query ranks each record within the same `transaction_id` group. The secondary order `ingestion_id` breaks ties when `updated_at` values are equal, assuming `ingestion_id` is unique and meaningful for priority. Without a stable tie-breaker, the selected record can vary across runs.

If all newest tied records must be kept, `RANK` or `DENSE_RANK` filtering rank 1 can be used. The choice of ranking function depends on whether the contract wants strictly one row or all rows sharing top priority.

## 9. DISTINCT, GROUP BY, and Choosing How to Express It

To retrieve distinct values:

~~~sql
SELECT DISTINCT category_id
FROM products;
~~~

can be expressed similarly as:

~~~sql
SELECT category_id
FROM products
GROUP BY category_id;
~~~

These two queries normally yield the same value set when only grouping expressions are selected. However, `GROUP BY` is also used to compute aggregates:

~~~sql
SELECT category_id, COUNT(*) AS product_count
FROM products
GROUP BY category_id;
~~~

Use `DISTINCT` when the main goal is eliminating duplicate rows in the projection list. Use `GROUP BY` when forming groups and computing aggregate values per group. Both can be optimized in various ways depending on the engine and query plan.

Do not use `GROUP BY` merely to force one row per key without defining how other columns are handled. Every non-aggregated column in `SELECT` must conform to the DBMS's grouping rules.

## 10. Cost and How the Engine Deduplicates

Deduplication requires identifying which rows are considered identical. The engine may use strategies such as:

- **Sort and unique:** sort by the compared columns, then remove adjacent identical rows.
- **Hash aggregate/hash distinct:** hash value combinations to detect previously seen combinations.
- **Combined plans:** the optimizer can leverage existing order, indexes, or intermediate results to reduce work.

These are common execution methods; the actual choice depends on DBMS, statistics, data size, memory, and index structures.

Factors affecting cost include:

- Number of input rows and number of unique value combinations.
- Number and width of columns in `DISTINCT`.
- Data types and comparison or hashing cost.
- Available memory and likelihood of spilling intermediate data to disk.
- Position of deduplication within the overall query plan.

`DISTINCT` over many wide columns generally needs to compare or store more data than `DISTINCT` over a narrow key. Still, do not optimize by dropping required business conditions. First ensure the result is right; then check `EXPLAIN` or the query plan tool to assess cost.

## 11. Testing Duplication Semantics

A good test should contain representative data for various forms of duplication:

| Data | Question to Verify |
|---|---|
| Two rows identical across all selected columns | Does `DISTINCT` merge them properly? |
| Two rows with the same name but different IDs | Are they mistakenly merged? |
| Two transactions with different IDs but same amount | Does total amount keep both? |
| Multiple rows with the same business key | Are detection and canonical selection rules right? |
| Multiple `NULL`s in selected columns | Do `DISTINCT` and `COUNT` follow semantics? |
| A row appearing in both `UNION` branches | Do `UNION` and `UNION ALL` match the contract? |
| One-to-many and many-to-many JOINs | Are row counts and aggregates multiplied? |
| Two records with the same update timestamp | Does the tie-breaker determine the representative record? |

You can test via properties:

- Adding an identical row to the input does not change the `DISTINCT` result on the same columns.
- Adding a new event with a different ID but the same amount must increase the total amount by that event's value.
- Reordering input rows does not change the result set of `UNION`, `INTERSECT`, or `EXCEPT`.
- With `UNION ALL`, adding one row to a branch must increase its corresponding occurrence count by one.
- When picking the newest record per key, adding an older record must not change the representative record.

When testing output order, use an explicit `ORDER BY`. Set operations and `DISTINCT` do not guarantee order on their own.

## 12. Common Mistakes

**Using DISTINCT to fix any query with too many rows.** Extra rows may be a valid consequence of one-to-many or many-to-many relationships. Identify the row grain before deduplicating.

**Confusing value duplication with entity duplication.** Two orders with the same total amount are still two orders if their order IDs differ. Deduplicating by `amount` drops transactions.

**Using SUM(DISTINCT amount) to patch a multiplying JOIN.** This removes identical monetary values even when they belong to distinct line items. Fix the join or aggregate before joining.

**Using UNION when every event must be kept.** `UNION` removes duplicate rows across the combined result. If each row is an occurrence that must be preserved, use `UNION ALL`.

**Using UNION ALL when the contract requires a unique list.** The result can contain the same identifier multiple times. Clearly define uniqueness criteria and deduplication scope.

**Assuming DISTINCT picks the newest record.** `DISTINCT` has no priority rule among differing records. Use a window function or selection with deterministic ordering.

**Ignoring NULL.** `DISTINCT`, `COUNT(DISTINCT ...)`, and ordinary comparisons have different rules regarding `NULL`. Read each expression's semantics accurately.

**Relying on incidental ordering.** Results of `DISTINCT`, `UNION`, `INTERSECT`, and `EXCEPT` have no guaranteed order without `ORDER BY`.

## 13. Decision Process for Deduplication

Before adding `DISTINCT` or choosing a set operation, answer in sequence:

1. What does one row in the result represent: a value, entity, event, or relationship?
2. Which key identifies two rows as the same entity or same event?
3. Could identical rows be valid distinct occurrences?
4. Is the deduplication scope a column, combination of columns, business key, or entire row?
5. If multiple records share a key with different data, what is the canonical selection rule?
6. Does the operation need to merge distinct values or preserve occurrence counts?
7. Does the result require ordering or tie-breaking criteria?
8. Can the rule be tested with duplicates, `NULL`s, and edge cases?

A clear decision can be written as a short contract:

~~~text
Result grain:
  One row per transaction_id.

Duplicate definition:
  Records sharing the same transaction_id belong to the same transaction.

Selection rule:
  Keep the version with the newest updated_at.
  If timestamps are equal, choose the largest ingestion_id.

Result:
  Each transaction_id appears at most once.

Order:
  updated_at descending, transaction_id ascending.
~~~

This template forces explicit specification of the key, selection rule, and ordering. Plain `DISTINCT` is only suitable when the selected columns themselves define the distinct values required by business logic.

## 14. Conclusion

SQL normally processes results under multiset semantics, so duplicates can be retained through projections, JOINs, and combination operations. `DISTINCT` produces distinct rows across the entire selected expression list. `UNION` removes duplicates while `UNION ALL` keeps occurrences; `INTERSECT` and `EXCEPT` express intersection and difference between two results.

To pick the right operation, identify whether a row represents a value, entity, event, or relationship; understand the source of multiple occurrences; and define keys or canonical record selection rules. When `DISTINCT` and set operations accurately reflect the data contract, results both satisfy business meaning and allow the engine to optimize without losing necessary information.
