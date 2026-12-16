# ORDER BY, LIMIT, and Ordering Requirements When Fetching Partial Results

SQL describes the set of rows to retrieve, while the database management system chooses how to execute the query. When an application needs only part of the result, the `ORDER BY` and `LIMIT` clauses are often used together. However, they solve two different requirements: `ORDER BY` specifies row order; `LIMIT` restricts the number of returned rows.

If only `LIMIT` is used, the database may return any rows matching the conditions based on the chosen execution plan. If `ORDER BY` is used but the sort keys have duplicate values, the order among tied rows remains underspecified. To reliably fetch "the 10 newest orders", "the 20 highest-scoring products", or "the next page", you must describe both the sorting criteria and tie-breaking rules.

This topic clearly demonstrates the declarative nature of SQL: the author states the result set and observable properties; the engine can choose an index scan, sort, top-N, or another plan as long as it fulfills the contract. The more precise the ordering specification, the less the application depends on physical order or incidental engine choices.

## 1. ORDER BY and LIMIT Solve Two Different Problems

`ORDER BY` requests sorting the result by one or more expressions. `LIMIT` requests returning no more than a certain number of rows. For example:

```sql
SELECT order_id, customer_id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 10;
```

This query asks for paid orders sorted by creation time descending, then by order ID descending, and taking at most the first 10 rows in that order.

The two clauses do not substitute for each other:

- `ORDER BY` does not limit row count; it defines result order.
- `LIMIT` does not specify which rows take priority; it only limits the number of rows returned.
- Only combining both expresses "fetch the first N rows according to sorting criteria".

Without `ORDER BY`, SQL makes no commitment regarding returned row order. The database may change that order after index creation, statistics updates, data changes, parallel execution, or version upgrades. One run happening to return rows in primary-key order does not turn that order into a contract.

## 2. Why Is LIMIT Without ORDER BY Unstable?

Consider the query:

```sql
SELECT order_id, amount
FROM orders
WHERE status = 'PAID'
LIMIT 10;
```

The query only asks for at most 10 matching rows. It does not say which 10 orders take priority. The engine may pick the first rows from whichever data access path is convenient, such as an index or part of a table. When the plan changes, the set of 10 returned rows can also change.

This is not necessarily a database bug. The specification gave no selection criteria. If the application needs the 10 newest orders, express that explicitly:

```sql
SELECT order_id, amount, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 10;
```

The query now defines priority criteria. `order_id` is added as a tie-breaker key to determine order among orders sharing the same `created_at`.

## 3. Partial Order and Total Order

A query with `ORDER BY` does not necessarily establish a unique order for every row. If multiple rows share the same values across all sort expressions, they belong to the same tie/peer group. SQL does not require a specific order among rows within that group.

For example:

```sql
SELECT product_id, score
FROM products
ORDER BY score DESC
LIMIT 5;
```

If the products in fifth and sixth place have the same `score`, the engine can pick either product at the boundary. Results can change between runs even when data and scores are unchanged.

### Adding a Tie-Breaker Key

To establish a deterministic order, add a unique key or a sufficiently unique combination of keys:

```sql
SELECT product_id, score
FROM products
ORDER BY score DESC, product_id ASC
LIMIT 5;
```

The contract now states:

1. Higher score comes first.
2. If scores are equal, smaller `product_id` comes first.

If `product_id` is a primary key, each row has a unique position in the ordering. This is a total order over the considered row set.

The tie-breaker key should reflect business rules. Do not add an arbitrary column merely to make results look stable if that order has no meaning. A primary key can be used as a tie-breaker when business rules specify no other priority.

### Total Order Does Not Mean Immutable Data

A total order guarantees how rows are ranked within the same dataset. It does not prevent the dataset from changing between two queries. When new orders arrive, scores are updated, or records are deleted, row positions can legitimately change.

Therefore, distinguish between:

- **Order stability:** rows within the same data state have a deterministic order.
- **Dataset stability:** multiple queries see the same data version or the same snapshot.

Consistent pagination usually requires both.

## 4. Ordering Details That Must Be Specified Explicitly

### ASC and DESC

Each sort expression has its own direction:

```sql
ORDER BY priority DESC, created_at ASC, order_id ASC
```

The query prioritizes high `priority`, then earlier creation time, and finally uses `order_id` to break ties. Do not assume all columns in `ORDER BY` share the same direction.

### NULLS FIRST and NULLS LAST

`NULL` is not compared like an ordinary value. The default position of `NULL` in ordering can differ across DBMSs and depend on sort direction. If this position matters, state it explicitly:

```sql
SELECT product_id, discontinued_at
FROM products
ORDER BY discontinued_at ASC NULLS LAST, product_id ASC;
```

`NULLS FIRST` or `NULLS LAST` is supported by many DBMSs, but syntax is not uniform across every dialect. For DBMSs that do not support this syntax, ordering can be expressed using `CASE`:

```sql
SELECT product_id, discontinued_at
FROM products
ORDER BY
    CASE WHEN discontinued_at IS NULL THEN 1 ELSE 0 END,
    discontinued_at ASC,
    product_id ASC;
```

### Collation and String Comparison

String ordering depends on collation: rules comparing uppercase/lowercase, diacritics, language, and equivalent characters. For example, the order of Vietnamese names can differ when using a different collation or changing collation library versions. If results must be consistent across environments, specify an appropriate collation and test on the exact deployment configuration.

Do not assume byte order or default dictionary order matches the linguistic order expected by users. With multilingual data, collation is part of the ordering contract.

### Sort Expressions and Computed Values

`ORDER BY` can use expressions, such as:

```sql
SELECT product_id, price, discount_rate
FROM products
ORDER BY price * (1 - discount_rate) ASC, product_id ASC;
```

The engine must evaluate or exploit a suitable index for this expression. If the expression is complex or uses non-deterministic functions, understand the function's semantics and impact on optimization. When reproducible results are required, sort expressions should rely on data stable within the query scope.

## 5. Fetching the Top N Rows and Handling Ties

Normally, `LIMIT N` returns at most N rows. If multiple rows tie at the boundary, the query still returns only N rows and may pick part of the tie group.

In DBMSs supporting the standard `FETCH FIRST ... WITH TIES` syntax, you can request retaining all rows tied with the last row:

```sql
SELECT product_id, score
FROM products
ORDER BY score DESC
FETCH FIRST 5 ROWS WITH TIES;
```

If three products share the same score at the fifth-place boundary, the result can contain more than five rows so as not to split the tie group defined by the `ORDER BY` keys. `WITH TIES` typically depends on the sort expressions, so adding a unique key to `ORDER BY` means rows will no longer tie on the full key list.

DBMSs use different syntax: many support `LIMIT`, some support `FETCH FIRST`, and SQL Server uses `TOP`. Check the database dialect and version. Do not copy pagination syntax between DBMSs without verifying support.

### Fetching One Representative Row per Group

A common requirement is fetching the newest order per customer. A global `LIMIT 1` does not solve a per-group requirement. Window functions can be used:

```sql
WITH ranked_orders AS (
    SELECT
        order_id,
        customer_id,
        created_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY created_at DESC, order_id DESC
        ) AS rn
    FROM orders
)
SELECT order_id, customer_id, created_at
FROM ranked_orders
WHERE rn = 1;
```

`PARTITION BY` divides data into customer groups; `ROW_NUMBER()` numbers rows within each group according to the stated order. The `order_id` key breaks ties when multiple orders share the same creation time. If business rules want to keep all newest tied orders, consider `RANK()` or `DENSE_RANK()` filtering for rank 1 instead of `ROW_NUMBER()`.

## 6. OFFSET Pagination

A common pagination approach uses `LIMIT` and `OFFSET`:

```sql
SELECT order_id, created_at, amount
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 40;
```

The query skips the first 40 rows in order and fetches at most the next 20 rows. This is easy to understand and suits interfaces needing to jump directly to a specific page.

### Conditions for Reliable OFFSET Pagination

- `ORDER BY` must define a sufficiently clear order, typically with a unique tie-breaker key.
- If multiple pages must reflect the same data state, an appropriate snapshot or transaction isolation is needed.
- The application must accept that data changes between reads can shift row positions without a shared snapshot.

For example, page one is read when there are 100 orders. Before reading page two, a new order is inserted at the top of the list. With `OFFSET 20`, a row can be repeated or skipped because the positions of older rows shifted.

### Cost of Large OFFSET

As `OFFSET` grows, the engine typically still has to locate or scan through the skipped rows before returning the next page. Some plans can leverage indexes, yet cost still tends to increase with page position. For large datasets where users typically advance sequentially page by page, keyset pagination is often more suitable.

## 7. Keyset Pagination (Seek Pagination)

Keyset pagination uses the values of the last row on the current page as an anchor to request the next page. Instead of skipping a count of rows, the query finds rows that come after the anchor key in the defined order.

Suppose the order is `created_at DESC, order_id DESC`. First page:

```sql
SELECT order_id, created_at, amount
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

The application saves the `(created_at, order_id)` pair of the page's last row. Next page:

```sql
SELECT order_id, created_at, amount
FROM orders
WHERE status = 'PAID'
  AND (
      created_at < :last_created_at
      OR (created_at = :last_created_at AND order_id < :last_order_id)
  )
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

The comparison condition matches the descending order of both keys. In DBMSs that support lexicographical tuple comparison, the condition can be written more concisely, though syntax and `NULL` handling should be verified per dialect.

### Advantages and Limitations

Advantages:

- Does not have to scan past all preceding pages.
- Efficient when an index aligns with the filter and sort keys.
- Less prone to positional shifts caused by new records inserted ahead of the current anchor.

Limitations:

- Does not easily support jumping to an arbitrary page like OFFSET.
- The cursor must contain enough sort keys to determine the next position.
- Requires careful handling of keys with `NULL`, keys modified between pages, and deleted records.
- If a strictly consistent snapshot is required, keyset still needs an appropriate snapshot or transaction strategy.

Keyset pagination does not automatically guarantee a snapshot. It determines the continuation position in the ordering, while data consistency depends on isolation levels and application design.

## 8. Snapshots and Concurrent Updates

Even when `ORDER BY` defines a total order, two paginated queries executed at two different times can observe two different data states. Inserting, deleting, or updating a sort key can alter the result set or relative positions.

If business logic requires all pages to reflect the same data snapshot, consider:

- Using a transaction with an appropriate isolation level so queries read the same snapshot, if the DBMS and transaction duration permit.
- Using application-managed snapshots or data versions.
- Bounding the dataset with a fixed timestamp or version key, if appropriate for business rules.
- Designing cursors containing snapshot or watermark information when supported by the system.

Do not hold read transactions open too long without evaluating impacts on locks, vacuum, row versions, or DBMS resources. Balance consistency requirements against operational cost.

## 9. How Does ORDER BY Affect the Execution Plan?

Because SQL is declarative, the author describes the required order while the optimizer chooses how to produce that order. Common strategies include:

- Using a suitably ordered index to read data in sort-key order.
- Scanning data and sorting in memory.
- Using top-N sort to retain only the best candidates when only the first few rows are needed.
- Partial sorting or spilling to disk when data exceeds memory.
- Combining filters, joins, and sorts into an overall optimal plan.

`ORDER BY` can increase cost because the engine must sort or maintain order. However, if a matching index exists, the query may retrieve data in order without a separate sort. Composite indexes require checking column order, ASC/DESC direction, filter conditions, and DBMS support.

### Top-N and Early Termination

With the query:

```sql
SELECT order_id, amount
FROM orders
WHERE status = 'PAID'
ORDER BY amount DESC, order_id ASC
LIMIT 10;
```

The optimizer can use a top-N algorithm or an index to avoid sorting the entire dataset. If a full sort is required, the engine must inspect many or all rows before knowing the exact first 10 rows. With a suitable access path, the engine can read in order and stop once 10 qualifying rows have been fetched.

Do not guess the plan solely from the SQL statement. Use the DBMS's plan explanation tool, such as `EXPLAIN`, and measure actual runtime on data close to the deployment environment. Plans can vary with statistics, data distribution, indexes, parameters, and engine versions.

## 10. Testing Ordering Requirements and Partial Results

Tests must verify the true contract rather than relying on incidental order from a single run.

| Requirement | How to Test |
|---|---|
| Need at most N arbitrary rows | Verify row count does not exceed N and all rows pass filters |
| Need top N ordered rows | Verify full order and the top N set by criteria |
| Need stable order on ties | Create data with duplicate sort keys and verify tie-breaker |
| Need to keep all tied rows | Test `WITH TIES` or equivalent ranking strategy |
| OFFSET pagination | Test adjacent pages, ordering, and behavior under data changes |
| Keyset pagination | Test cursor at duplicate-key boundaries, deleted rows, and `NULL` keys |
| Need shared snapshot | Test multiple pages within the same transaction or data version |

Edge cases should include:

- No rows satisfy the condition.
- Row count is less than N, equal to N, and greater than N.
- Multiple rows share the same sort key at the boundary position.
- Sort keys contain `NULL`.
- Strings have case or diacritic differences under collation.
- New records are added or old records are deleted between page fetches.
- Sort order involves multiple columns with mixed ASC/DESC directions.

Do not write tests expecting a specific order for queries without `ORDER BY`. If the contract does not require order, compare as a set or multiset depending on whether duplicate records are meaningful.

## 11. Checklist When Writing Partial-Result Queries

Before shipping a query in an application, verify:

1. Does the query need an arbitrary item, N arbitrary items, or the top N items by specific criteria?
2. Is there an `ORDER BY` on the outermost query?
3. Do the sort keys define a sufficiently unique order? If ties exist, what is the tie-breaker?
4. Are `NULL` placement, collation, and ASC/DESC directions clear?
5. Do all tied rows at the boundary need to be retained?
6. Use OFFSET or keyset? Which choice fits data size and user navigation?
7. Do pages need the same data snapshot?
8. Do indexes and the execution plan meet latency requirements?
9. Do tests cover duplicates, tied keys, and concurrent changes?

## Conclusion

`ORDER BY` defines order and `LIMIT` bounds row count; only combining them with a sufficiently clear ordering accurately describes a request for the top N rows. Tie-breaker keys, `NULL` rules, collation, and snapshots determine the stability an application can rely on. OFFSET is convenient for jumping to pages but can be costly and sensitive to data changes; keyset suits sequential navigation over large datasets given suitable keys and indexes. Specify the required order accurately, then let the optimizer select an execution plan that satisfies that contract.
