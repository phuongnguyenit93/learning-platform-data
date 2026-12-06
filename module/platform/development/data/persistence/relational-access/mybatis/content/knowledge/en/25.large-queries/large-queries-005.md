# Choosing a Stable Ordering When Results Have Tied Values

A query with `ORDER BY` may still leave the order of rows under-specified. When multiple rows are equal across all sort expressions, the database has no obligation to return them in a secondary order inferred by the application.

In MyBatis, this directly affects pagination, cursors, data exports, and the order of elements mapped into lists. The fundamental remedy is to keep the business criteria first and then append a tie-breaker key so every result row has a deterministic position within a fixed dataset.

## 1. ORDER BY on a single non-unique column is not enough

Suppose we have order data:

| id | created_at | total_amount |
|---:|---|---:|
| 104 | 2026-01-10 09:00:00 | 300 |
| 105 | 2026-01-10 09:00:00 | 200 |
| 106 | 2026-01-10 09:00:00 | 500 |
| 107 | 2026-01-10 09:01:00 | 100 |

Query:

```sql
SELECT id, created_at, total_amount
FROM purchase_order
ORDER BY created_at DESC;
```

Order 107 precedes the three orders timestamped 09:00. However, the order among 104, 105, and 106 is not specified by the SQL statement.

Both of the following results satisfy the sort clause:

```text
107, 106, 105, 104
107, 104, 106, 105
```

Do not rely on the database happening to return them by `id` across a few runs. Execution plans, index usage, or internal processing can change without violating the SQL contract.

## 2. Add a unique tie-breaker key

If `id` is a unique key of the result rows, you can write:

```sql
SELECT id, created_at, total_amount
FROM purchase_order
ORDER BY created_at DESC, id DESC;
```

The order is now:

```text
107, 106, 105, 104
```

The rule is evaluated from left to right:

1. Compare `created_at`; later timestamps come first.
2. If `created_at` values are equal, compare `id`; larger IDs come first.

The secondary criterion does not have to share the same direction as the primary one. `created_at DESC, id ASC` can also define a deterministic order if that is the desired rule. What matters is that the application picks and applies a consistent rule.

### 2.1. Keep business meaning first, tie-breaker second

If the requirement is "highest total amount first", adding `id` does not mean switching to sorting primarily by ID:

```sql
ORDER BY total_amount DESC, id ASC
```

`total_amount` still decides first; `id` only breaks ties among orders with the same total amount. Writing the reverse `ORDER BY id ASC, total_amount DESC` produces a different meaning.

## 3. Uniqueness must be evaluated on the result set

A column that is a table's primary key is not guaranteed to be unique in query results after JOINs or transformations.

| Result shape | Example suitable tie-breaker keys to consider |
|---|---|
| One row per order | `order.id` |
| Composite primary key | All required key components |
| One row per line item after JOIN | `order.id` together with `item.id` if that combination identifies a row |
| Aggregated results | The grouping keys distinguishing each aggregated row |
| Union of multiple sources with overlapping IDs | Source identifier plus per-source key |

One-to-many JOIN example:

```sql
SELECT o.id AS order_id, i.id AS item_id, o.created_at
FROM purchase_order o
JOIN order_item i ON i.order_id = o.id
ORDER BY o.created_at DESC, o.id DESC, i.id ASC;
```

`o.id` can repeat because one order has multiple items. Adding `i.id` determines the order within the item group under the key assumptions of this dataset.

For aggregated results:

```sql
SELECT category_id, status, COUNT(*) AS order_count
FROM purchase_order
GROUP BY category_id, status
ORDER BY order_count DESC, category_id ASC, status ASC;
```

The secondary criteria are based on the grouping keys. Do not arbitrarily add an underlying row `id` that is not a valid field of the aggregated result.

Similarly, adding an ID to a `DISTINCT` query can alter deduplication semantics. Determine the result unit first before selecting the tie-breaker key.

## 4. Why does pagination expose bugs faster?

Suppose page size is 2 and several rows share the same `created_at`. Two independent queries:

```sql
ORDER BY created_at DESC
LIMIT 2 OFFSET 0;
```

```sql
ORDER BY created_at DESC
LIMIT 2 OFFSET 2;
```

If the order within tied groups is undefined, a row can appear on both pages or be missing from both pages the caller just read. No new rows need to be inserted for this to happen; the ordering contract itself is incomplete.

Add the same tie-breaker key on every page:

```sql
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
```

The `:limit` and `:offset` symbols here merely illustrate parameters. In MyBatis XML, use `#{limit}` and `#{offset}`.

The ordering for the first page and subsequent pages must follow the exact same rule. Do not let a dynamic SQL branch accidentally omit `id` or flip direction for only a subset of requests.

## 5. Writing a Mapper with an explicit ordering contract

```java
public interface OrderMapper {
    List<OrderRow> findPage(@Param("limit") int limit,
                            @Param("offset") long offset);
}
```

```xml
<select id="findPage" resultType="example.order.OrderRow">
    SELECT id,
           order_code AS orderCode,
           created_at AS createdAt,
           total_amount AS totalAmount
    FROM purchase_order
    ORDER BY created_at DESC, id DESC
    LIMIT #{limit} OFFSET #{offset}
</select>
```

The example assumes a dialect supporting `LIMIT/OFFSET`, a model with matching properties, and the statement residing in the interface's matching namespace. Column aliases help clarify result properties in the example.

The list MyBatis receives reflects the query's row order according to the mapping used. MyBatis does not automatically append `ORDER BY id` to a statement and has no built-in knowledge of business tie-breaking rules.

If the service contract commits to an ordering, treat the `ORDER BY` clause as part of the data API that must be protected when modifying SQL.

## 6. When allowing users to choose sort options

Do not interpolate a caller-supplied string directly into `ORDER BY` using `${sort}`. Column names and sort directions must be mapped through a controlled list of options.

Dynamic SQL example with fixed branches:

```xml
<select id="findPage" resultType="example.order.OrderRow">
    SELECT id,
           order_code AS orderCode,
           created_at AS createdAt,
           total_amount AS totalAmount
    FROM purchase_order
    ORDER BY
    <choose>
        <when test="sort == 'oldest'">
            created_at ASC, id ASC
        </when>
        <when test="sort == 'highestAmount'">
            total_amount DESC, id DESC
        </when>
        <otherwise>
            created_at DESC, id DESC
        </otherwise>
    </choose>
    LIMIT #{limit} OFFSET #{offset}
</select>
```

The corresponding mapper needs the `@Param("sort") String sort` parameter alongside limit and offset. The application should also validate valid choices on input.

Every branch includes a tie-breaker key. Adding `id` only to the default branch while forgetting it in the "highest amount" branch still leaves non-deterministic pagination in that branch.

Do not write `ORDER BY #{columnName}` expecting to bind a dynamic column name. Value placeholders do not serve the same role as SQL identifier syntax; use controlled branches or mappings.

## 7. Nulls are part of the ordering rule

Databases can handle null placement differently in ascending or descending order. If the business requires "undetermined dates always come last", state it explicitly.

One way using `CASE`:

```sql
ORDER BY CASE WHEN published_at IS NULL THEN 1 ELSE 0 END ASC,
         published_at DESC,
         id DESC
```

The rule consists of three tiers:

1. Rows with non-null `published_at` come first.
2. Within the dated group, newer dates come first.
3. Ties are broken by ID; the null group is also tie-broken by ID.

Some dialects support `NULLS FIRST` or `NULLS LAST`, though you should not assume that syntax exists on every database system. Choose syntax matching the target DBMS and check the execution plan if the extra expression affects index usage.

When building a cursor, carry the null semantics of the sort key as well. Standard comparisons against null do not automatically produce the same "after the last row of the page" condition as non-null values.

## 8. Character strings and collations can also create ties

Sorting by name normally follows database collation rules. Two distinct strings in Java can compare equal under the SQL comparison rules, such as when a collation is case-insensitive or ignores certain accents.

```sql
ORDER BY customer_name ASC, id ASC
```

The ID still breaks ties among rows whose names compare equal. If the business requires a specific linguistic rule or character sensitivity, choose an appropriate collation rather than just adding an ID and assuming the linguistic requirement is solved.

Do not re-sort data with a Java comparator using different rules from SQL after pagination. A comparator might impose a different order within the page, yet lacks the rows outside the page to reconstruct the full desired global order.

Similarly, if sorting by an expression like `LOWER(name)` or a computed value, cursor keys and performance assumptions must be based on the expression actually used, not solely the raw column.

## 9. Cursors must carry all components of the order

With the order:

```sql
ORDER BY created_at DESC, id DESC
```

keeping only `lastCreatedAt` is insufficient when multiple rows share the same timestamp. The next-page predicate can be:

```sql
WHERE created_at < :lastCreatedAt
   OR (created_at = :lastCreatedAt AND id < :lastId)
ORDER BY created_at DESC, id DESC
LIMIT :pageSize;
```

The example assumes non-null timestamps and uniqueness by ID. The next page includes rows with earlier timestamps, or the same timestamp with an ID smaller than the last row read.

Using `<=` for the trailing ID branch can re-read the previous page's last row. Dropping the timestamp equality branch and using only `created_at < ...` can skip remaining rows with the same timestamp.

In MyBatis XML, bind values with `#{...}` and escape `<` operators appropriately, such as `&lt;`. When combining with other filter conditions, wrap the OR group in parentheses so filtering logic is not altered.

For mixed ascending/descending orders, the "comes after" predicate must follow each column's direction. Do not copy the formula of an all-descending order verbatim to a different ordering.

## 10. JOIN, resultMap, and resultOrdered

When MyBatis maps multiple JOIN rows into an object with a collection, distinguish between:

- SQL row order.
- Object identity keys in `resultMap`.
- Order of root objects and assembled collection elements.

Declaring `<id>` in `resultMap` helps MyBatis identify objects to merge matching rows. It does not automatically inject a sorting rule into SQL.

The attribute `resultOrdered="true"` likewise does not ask the database to sort. It informs MyBatis that the data is already organized appropriately for processing nested result groups.

Example query needing rows of the same order grouped contiguously and items ordered by ID:

```sql
ORDER BY o.created_at DESC, o.id DESC, i.id ASC
```

If `resultOrdered` is enabled while the data is not contiguous by root object as promised, result processing can behave incorrectly. Design SQL and `resultMap` together.

Furthermore, paginating JOIN rows directly still paginates SQL rows, not root object counts. Stable ordering and pagination unit are two separate requirements to verify.

## 11. Stable ordering does not freeze data

Adding a tie-breaker key makes ordering deterministic within a fixed dataset. It does not prevent data from changing between two requests.

| Issue | Does a unique tie-breaker key solve it? |
|---|---|
| Multiple rows with identical timestamps and undefined relative positions | Yes, when the extra key uniquely distinguishes rows |
| A new row inserted before the OFFSET boundary | Does not solve on its own |
| A row's sort value changing between two reads | Does not solve on its own |
| Two queries reading two different snapshots | Does not solve on its own |
| SQL returning multiple rows per object after JOIN | Requires redefining keys and result unit |

For a continuously updated list UI, some drift across page transitions may be acceptable. For data exports needing a fixed scope, an appropriate snapshot strategy, range limit, or selection condition is required.

Do not treat adding `id` to `ORDER BY` as a substitute for concurrency design and transaction isolation levels.

## 12. Indexes and performance of secondary criteria

A complete ordering may require an index aligned with filter predicates and sort columns. For example, a query filtering by a status and sorting by `created_at DESC, id DESC` should be evaluated alongside indexes supporting that workload.

Do not drop the tie-breaker key merely because the current plan adds a sort step. If the contract requires deterministic ordering, support it with indexes, query structure, or a suitable pagination strategy.

Also do not assume every index starting with the `ORDER BY` columns is optimal. Filter predicates, sort directions, expressions, page sizes, and data statistics can all influence the plan.

Measure on both data with many duplicate values and pages at various positions. A dataset where every timestamp is distinct can mask the real need for a tie-breaker.

## 13. Designing intentional test data

Create data where tied groups cross page boundaries. For example, 7 rows sharing the same `created_at` while the page size is 3.

Verify the following:

1. All results adhere to the committed primary and secondary order.
2. Combining pages over static data neither misses nor duplicates result keys.
3. Every sort option in dynamic SQL has an adequate tie-breaker key.
4. Nulls and collation-dependent strings behave per requirements.
5. Cursors traverse an entire same-timestamp group without skipping remaining rows.
6. JOINs and `resultMap` preserve object groups and the required collection order.

Running the same SQL multiple times and seeing the same order does not prove a deterministic contract. Inspect the `ORDER BY` expressions themselves and confirm they sufficiently distinguish result rows.

In MyBatis tests, caches can return previously read lists and make calls appear more stable than in reality. To verify the SQL execution path, use appropriate sessions/cache controls and inspect actual queries.

## 14. Application rule

Identify the result unit, place business sort criteria first, and append a uniquely distinguishing tie-breaker key afterward. Apply the same rule across all pages, dynamic SQL branches, and related cursor predicates.

Then verify nulls, collations, JOINs, and inter-read data mutations according to specific requirements. MyBatis maps SQL results; stable ordering must be designed directly into the query contract.