# Controlling the Cost of Counting Total Results

An API that returns only 50 rows can still run slowly because the total-count query has to examine a massive dataset. On many paginated screens, `COUNT(*)` is a separate query with its own execution plan and cost; limiting the list query does not automatically make the count query cheap.

Controlling count cost starts with product requirements: do you need an exact total, only whether a next page exists, or is an approximate number acceptable? Only then should you choose the SQL, caching, and MyBatis call structure.

## 1. Distinguishing three types of information

| Required information | The real question | Possible calculation methods |
|---|---|---|
| Exact total | How many results exist under the exact defined filters and unit? | Exact count query or a properly maintained counter source |
| `hasNext` | Is there at least one more result after the current page? | Fetch one extra row |
| Approximate total | Roughly how large is the dataset? | Statistics or an appropriate estimation mechanism |

Do not put an approximate figure into an API field understood as exact without explanation. Nor should you run an exact count solely because a pagination DTO happens to have a `total` field when the UI only needs a "Load more" button.

A count returned fast from cache may still be stale. Speed and point-in-time accuracy are two separate criteria.

## 2. Why can a small page still have an expensive COUNT?

List query:

```sql
SELECT id, name, created_at
FROM product
WHERE active = TRUE
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

Total query:

```sql
SELECT COUNT(*)
FROM product
WHERE active = TRUE;
```

With an appropriate plan and index, the first query can find 50 rows and stop early. The second query must determine the total number of matching rows per database semantics; it cannot stop just because it reached 50.

Cost can be influenced by:

- Row count and filter selectivity.
- Indexes and whether index-only counts are possible.
- JOIN conditions or existence checks.
- `DISTINCT`, `GROUP BY`, window functions, and subqueries.
- The database's visibility/isolation mechanism.
- Call frequency and concurrent count requests.

There is no general rule that `COUNT(*)` is always an instant metadata lookup. Nor does changing the count expression's argument guarantee faster execution across all database systems.

## 3. Identify the counted unit before optimizing

"Total results" could mean:

```text
Number of SQL rows
Number of distinct products
Number of orders
Number of category groups
Number of parent objects after resultMap
Number of results remaining after a pagination cursor
```

These units are not always identical.

For example, a product has three tags. A JOIN query between products and tags can return three rows for the same product. If the UI displays one product per card, counting three JOIN rows is a business error even though the SQL ran fine.

Clarify whether the total is the total before pagination or the remaining count after a cursor. With keyset pagination, adding `id > lastId` to the count yields the remaining items after the cursor, not the full total matching the original filters.

## 4. Sharing filter conditions between SELECT and COUNT

Mapper interface:

```java
public interface ProductSearchMapper {
    List<ProductSummary> findPage(
        @org.apache.ibatis.annotations.Param("filter") ProductFilter filter,
        @org.apache.ibatis.annotations.Param("offset") long offset,
        @org.apache.ibatis.annotations.Param("limit") int limit
    );

    long countExact(
        @org.apache.ibatis.annotations.Param("filter") ProductFilter filter
    );
}
```

`ProductFilter` in the example has `categoryId` and `minPrice` properties with suitable accessors. `ProductSummary` maps the selected columns. SQL uses PostgreSQL-compatible LIMIT syntax:

```xml
<mapper namespace="com.example.search.ProductSearchMapper">
    <sql id="productConditions">
        <where>
            p.active = TRUE
            <if test="filter.categoryId != null">
                AND p.category_id = #{filter.categoryId}
            </if>
            <if test="filter.minPrice != null">
                AND p.price &gt;= #{filter.minPrice}
            </if>
        </where>
    </sql>

    <select id="findPage"
            resultType="com.example.search.ProductSummary">
        SELECT p.id, p.name, p.price
        FROM product p
        <include refid="productConditions"/>
        ORDER BY p.created_at DESC, p.id DESC
        LIMIT #{limit}
        OFFSET #{offset}
    </select>

    <select id="countExact" resultType="long" useCache="false">
        SELECT COUNT(*)
        FROM product p
        <include refid="productConditions"/>
    </select>
</mapper>
```

The application must ensure `filter` is non-null or have a clear null-handling policy. The fragment uses the same alias `p` in both queries.

Reusing the condition fragment lowers the risk of the count missing a filter. In real systems, tenant conditions, soft-deletes, access permissions, and business status predicates must also be applied consistently.

Do not reuse `ORDER BY`, `LIMIT`, and `OFFSET` merely to make the SQL look identical. The total query needs the same filtering set, not the page presentation clauses.

## 5. Understanding COUNT(*) vs. COUNT(column)

| Expression | Basic meaning |
|---|---|
| `COUNT(*)` | Counts rows in the evaluated set |
| `COUNT(column)` | Counts rows where `column` is non-null |
| `COUNT(DISTINCT column)` | Counts distinct non-null values of `column` |

If `id` is a non-null primary key, `COUNT(id)` can produce the same result as `COUNT(*)`. That does not prove it is always faster.

Switching to a nullable column just to "optimize" can make the count smaller than the real result count. Pick the expression by semantics first, then measure the plan on the target DB.

The Java return type must also be large enough for the figure. Use `long` instead of `int` for totals that can grow large, and check the return type and limits of your database's count function. A wide Java type does not change internal SQL calculation limits inside the DB.

## 6. Avoiding duplicate counting from JOINs

Example where a product has multiple tags:

```sql
SELECT COUNT(*)
FROM product p
JOIN product_tag pt ON pt.product_id = p.id
WHERE pt.tag_id IN (...);
```

A product matching multiple tags can be counted multiple times. If the goal is the number of products, you might need:

```sql
SELECT COUNT(DISTINCT p.id)
FROM product p
JOIN product_tag pt ON pt.product_id = p.id
WHERE pt.tag_id IN (...);
```

However, `DISTINCT` can add sort/hash steps or other plan overhead. When a JOIN is solely for checking whether related records exist, you can express it with `EXISTS`:

```sql
SELECT COUNT(*)
FROM product p
WHERE EXISTS (
    SELECT 1
    FROM product_tag pt
    WHERE pt.product_id = p.id
      AND pt.tag_id = #{tagId}
);
```

This avoids row multiplication at the outer query level in the illustrative scenario. It carries no guarantee of always beating every JOIN; measure against real schema, indexes, and data.

Do not drop a JOIN from the count if that JOIN determines whether a product qualifies to appear. "Count does not need child columns" does not mean "count does not need child filtering conditions".

## 7. GROUP BY and total group count

The following query returns one count per category:

```sql
SELECT category_id, COUNT(*)
FROM product
GROUP BY category_id;
```

It does not return a single total number of groups. Mapping this query as-is onto a `long countExact(...)` mapper violates the contract and can fail due to multiple result rows.

If the UI paginates category groups and needs the group count, count the grouped set:

```sql
SELECT COUNT(*)
FROM (
    SELECT category_id
    FROM product
    WHERE active = TRUE
    GROUP BY category_id
) grouped_categories;
```

If there is a `HAVING` clause, keep it inside the part defining the displayed groups. Replacing the whole query with `COUNT(*) FROM product` loses that semantics.

Queries with `UNION`, `DISTINCT`, or other transformations likewise require identifying the result set before writing an equivalent count. Do not mechanically swap `SELECT ...` for `SELECT COUNT(*)` on every SQL statement.

## 8. When total is not needed, fetch one extra row

If the API only needs `hasNext`, fetch `pageSize + 1` rows:

```java
public record Slice<T>(List<T> items, boolean hasNext) {
}
```

Example with Java record support:

```java
public Slice<ProductSummary> searchSlice(
        ProductFilter filter, long offset, int pageSize) {
    if (offset < 0 || pageSize < 1 || pageSize > 200) {
        throw new IllegalArgumentException("Invalid pagination parameters");
    }

    List<ProductSummary> rows = mapper.findPage(
        filter, offset, pageSize + 1
    );

    boolean hasNext = rows.size() > pageSize;
    List<ProductSummary> items = hasNext
        ? List.copyOf(rows.subList(0, pageSize))
        : List.copyOf(rows);

    return new Slice<>(items, hasNext);
}
```

The upper bound of 200 is an example application contract. The SQL query must genuinely enforce the limit; do not load everything and take N+1 in Java.

This avoids the count, though it does not eliminate all deep-offset costs. For large traversal flows, N+1 can be combined with keyset pagination.

In responses without a total, represent it as omitted or unrequested. Never set `total=0` to represent "not counted", as consumers can interpret that as zero results.

## 9. Allowing callers to request total intentionally

An API can let callers pass `includeTotal` or expose a dedicated statistics endpoint. When total is unnecessary, skip calling the count mapper.

Decisions to design:

- Is the total exact or approximate?
- Which filters does it apply to?
- At what point in time is it computed?
- If the count fails, does the whole response fail or just omit total?
- Are rate limits or execution timeouts enforced?

Another option is counting only on the initial search and reusing it per policy. Once data changes, that total can go stale; accept and communicate this rather than treating it as perpetually exact.

A first page shorter than requested sometimes lets you infer the total from results, provided SQL and the read context meet required conditions. Do not generalize `total = offset + rows.size()` to every case: an empty page at a huge offset does not reveal the real total, and concurrent data changes between reads can break the assumption.

## 10. COUNT(*) OVER() does not make counting cost vanish

You can embed the total into the same query using a window function:

```sql
SELECT id,
       name,
       COUNT(*) OVER () AS total_count
FROM product
WHERE active = TRUE
ORDER BY created_at DESC, id DESC
LIMIT #{limit}
OFFSET #{offset};
```

A potential benefit is saving one round trip and computing list and total within the same statement per query semantics. However, the database still has to do the work to compute the total of the matching set. The trailing LIMIT does not make the window count inspect only N rows.

Inspect the execution plan, latency, and database memory instead of assuming "one SQL statement is always faster than two".

Another API limitation: if the page contains zero rows, there is no result row carrying `total_count`. Offsets past the end of the dataset need a separate policy rather than defaulting total to 0.

## 11. Page data and total can drift across time

Suppose:

```text
Step 1: COUNT returns 1,000
Another transaction inserts or deletes data
Step 2: SELECT fetches the page
```

Total and page can reflect two different states.

Placing two SELECTs inside the same transaction does not guarantee the same snapshot across all databases and isolation levels. Under certain read modes, each statement can observe data committed at a different instant.

Choose an appropriate level of guarantee:

| Requirement | Consideration |
|---|---|
| UI tolerates slight drift | Can return point-in-time total without promising strict snapshots |
| Page and total must be consistent in one snapshot | Transaction/isolation mechanism or a single statement with suitable semantics |
| Total comes from cache or background job | Document freshness and data scope clearly |

Do not use caching or `@Transactional(readOnly=true)` as a blanket guarantee that total and list always correspond perfectly.

## 12. Caching totals requires a matching invalidation policy

A total is just a small number, yet computing it can touch huge data—creating strong motivation to cache. The real challenge is not value size, but knowing when it stops being valid.

The cache key must capture all filters, such as category, status, tenant scope, and date ranges. Different requests must never share a total merely because they invoke the same mapper method.

Count caches must also be invalidated when changes affect the matching set. If updates occur in another namespace, datasource, or external service, default MyBatis caching cannot automatically infer all those dependencies.

`useCache=false` keeps the count out of the second-level cache, though it does not disable the session's local cache. If the same session repeats a count after a change outside that session's MyBatis path, local cache and transaction isolation still apply.

A TTL bounds staleness by policy without making the total exact at every instant. Describe a cached total as an eventually fresh or delayed figure if the system accepts that tradeoff.

## 13. Approximations and pre-maintained counters

For screens that do not require instant exact numbers, options include:

- Database statistics or estimates.
- A summary table updated on a schedule or by events.
- A counter maintained alongside business writes.

Each option has limits. Table statistics do not automatically yield exact counts for arbitrary filters. Summary tables require knowing which point in time they reflect. Synchronously updated counters can introduce contention or complex edge cases across write paths.

When maintaining an exact counter, verify every insert, delete, and update path that moves records into or out of the counted set, including rollbacks and retries. A fast counter that drifts out of sync is a data bug, not merely an imperfect performance optimization.

In the UI, distinguish "about N results" or "total updated at ..." from an exact count at query time.

## 14. Inspect the count SQL actually generated by plugins

If the application uses a pagination plugin, the plugin may auto-generate count queries. Inspect the final SQL rather than looking solely at the list query XML.

Cases to check:

- JOINs multiplying rows.
- `DISTINCT` or `GROUP BY`.
- Access control, tenant, and soft-delete predicates.
- Subqueries with meaningful ORDER BY/LIMIT clauses.
- `UNION` and special SQL constructs.
- Plugins stripping JOINs or columns via optimization heuristics.

Stripping a JOIN might be valid for a simple query yet wrong when the child table governs existence or filtering. If the plugin allows custom count queries, use them wherever automatic derivation breaks semantics.

Do not add a manual count mapper while leaving the plugin counting a second time unknowingly. A single page could accidentally execute two counts plus one SELECT.

## 15. Timeouts and fallback when counts are too expensive

A dedicated timeout can be set on the count statement:

```xml
<select id="countExact"
        resultType="long"
        useCache="false"
        timeout="5">
    SELECT COUNT(*)
    FROM product p
    <include refid="productConditions"/>
</select>
```

The `5` illustrates a timeout in seconds; enforcement depends on the driver and database. A timeout is an operational guardrail, not a way to make the query faster.

If total is optional, the API may have a policy to return the page without a total when counting times out. Do not blindly catch the error and keep using the same transaction: certain DB errors can invalidate the transaction or mark it rollback-only.

For an independent best-effort count, design transaction scopes and data contracts explicitly. A separately executed count can also see a different snapshot from the page, so do not simultaneously promise strict consistency.

## 16. Measure count cost as an independent query

Record separately:

```text
Page SELECT duration
COUNT duration
Semantic count unit (rows/groups)
Number of counts per request
Cache hit rate and total freshness
Filters, data scope, and query version
```

Use execution-plan analysis tools in a test environment matching production data. Tools with execution-measuring modes actually run the count; account for that load when designing measurements.

Test cases should cover:

| Case | Goal |
|---|---|
| Zero results | Total is 0, not confused with "uncounted" |
| More than one page | Total is not capped by page size |
| JOIN with multiple child rows | Does not double-count business units |
| GROUP BY/HAVING | Counts the displayed groups accurately |
| Page past the end | Does not falsely infer total as offset or 0 |
| Data changes between count and list | Consistency contract is understood and satisfied |
| Cached total | Invalidation and staleness meet policy |
| Total not requested | Does not trigger unexpected count queries |

Controlling count cost means choosing the exact information needed and computing it with semantically correct SQL. When `hasNext` suffices, avoid paying for an exact total; when an exact total is truly required, measure and optimize it as a critical query in the system.