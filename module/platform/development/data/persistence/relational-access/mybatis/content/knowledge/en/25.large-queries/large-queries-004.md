# RowBounds and How It Differs from Database-Level Pagination

`RowBounds` is MyBatis's way of representing an offset and limit when processing query results. In native MyBatis, this object **does not automatically rewrite SQL** into `LIMIT`, `OFFSET`, `TOP`, or `FETCH`. The database may still receive a SELECT statement containing no pagination information.

That does not mean MyBatis always maps the entire result set into objects and slices the list afterward. For simple result maps, MyBatis can skip initial rows in the `ResultSet` and map only the required slice. However, database-side costs, driver behavior, and skipping through offsets still differ from explicit pagination in SQL.

## 1. Basic RowBounds API

Example:

```java
org.apache.ibatis.session.RowBounds bounds =
    new org.apache.ibatis.session.RowBounds(100, 20);
```

Meaning:

- `offset = 100`: skip the first 100 rows in the query result.
- `limit = 20`: fetch at most 20 results through the corresponding handling path.

In a typical flat result set, this is the slice starting at row 101 and spanning up to 20 rows.

Key API constants:

| Component | Meaning |
|---|---|
| `RowBounds.DEFAULT` | No custom offset/limit requested |
| `NO_ROW_OFFSET` | Offset equal to 0 |
| `NO_ROW_LIMIT` | Very large default limit, used to represent no finite page limit |

The constructor takes `int` values. Do not rely on the constructor to validate negative offsets, invalid limits, or overly large page sizes; the application must validate beforehand.

## 2. Using with a mapper interface

Mapper:

```java
package com.example.catalog.persistence;

import java.util.List;
import com.example.catalog.model.ProductRow;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.session.RowBounds;

public interface ProductMapper {
    List<ProductRow> findActive(@Param("categoryId") long categoryId,
                                RowBounds bounds);
}
```

XML:

```xml
<mapper namespace="com.example.catalog.persistence.ProductMapper">
    <resultMap id="productMap"
               type="com.example.catalog.model.ProductRow">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
        <result property="createdAt" column="created_at"/>
    </resultMap>

    <select id="findActive" resultMap="productMap">
        SELECT id, name, created_at
        FROM product
        WHERE category_id = #{categoryId}
        ORDER BY created_at DESC, id DESC
    </select>
</mapper>
```

`ProductRow` is a DTO with matching properties and accessors. Invocation:

```java
List<ProductRow> rows = mapper.findActive(
    7L,
    new org.apache.ibatis.session.RowBounds(100, 20)
);
```

The SQL in XML still has no LIMIT or OFFSET. The presence of `RowBounds` in the method signature does not cause MyBatis to add them automatically.

`RowBounds` is recognized by MyBatis as a special parameter, not a normal business parameter. Do not assume XML can reference `#{offset}` or `#{limit}` simply because the mapper accepts a `RowBounds`. To bind those values into SQL, declare the corresponding SQL parameters explicitly.

## 3. Native execution path

For a flat result set, the flow can be visualized as:

```mermaid
flowchart TD
    A[Call mapper with RowBounds] --> B[Send original SQL over JDBC]
    B --> C[Receive ResultSet]
    C --> D[Advance past offset rows]
    D --> E[Read and map up to limit results]
    E --> F[Return List]
```

When the `ResultSet` is forward-only, skipping the offset typically requires advancing row by row via `next()`. With scrollable result sets, MyBatis can use positioning methods like `absolute()` to jump to the appropriate position.

However, JDBC positioning capabilities do not turn the SQL statement into a query with a row-limiting clause. Drivers still have their own buffering, fetching, and processing mechanisms; a scrollable result set does not guarantee that deep offsets are cheap.

Three layers of work must be distinguished:

1. The database produces results according to the SQL received.
2. The driver transfers or buffers results according to the JDBC mode.
3. MyBatis decides which rows are mapped and returned.

Native `RowBounds` primarily affects the third layer and how the `ResultSet` is traversed.

## 4. Comparison with SQL LIMIT/OFFSET

PostgreSQL example:

```sql
SELECT id, name, created_at
FROM product
WHERE category_id = #{categoryId}
ORDER BY created_at DESC, id DESC
LIMIT #{limit}
OFFSET #{offset}
```

In this case, the database receives the pagination requirement. It can select a plan suited to returning only a subset of results, though deep offsets or complex sorts can still incur substantial work.

| Aspect | Native RowBounds | Explicit pagination in SQL |
|---|---|---|
| SQL sent to DB | Does not automatically add pagination predicates | Contains row-limiting clause matching the dialect |
| Skipping offset | Via ResultSet/driver traversal | Expressed in the DB query |
| Final mapped objects | Can be bounded | Can be bounded |
| Data driver may buffer | Depends on driver and full original SQL | SQL result is already limited |
| Optimization opportunity by row count | DB cannot see the limit from RowBounds alone | DB sees the limit in SQL |
| SQL dialect dependency | No need to write dialect-specific limit syntax in XML | Requires DB-appropriate syntax or verified rewriting mechanism |

Do not use this table to infer that paginated SQL always reads only `limit` rows. The DB may still have to filter, JOIN, sort, or skip many rows before returning the page.

## 5. RowBounds differs from slicing a List in Java

The following three approaches do not have the same cost:

```java
// A: Load entire List then slice.
List<ProductRow> all = mapper.findAllActive(categoryId);
List<ProductRow> page = all.subList(offset,
    Math.min(offset + limit, all.size()));
```

```java
// B: Native RowBounds.
List<ProductRow> page = mapper.findActive(
    categoryId,
    new org.apache.ibatis.session.RowBounds(offset, limit)
);
```

```java
// C: SQL with LIMIT/OFFSET via mapper parameters.
List<ProductRow> page = mapper.findActivePage(categoryId, offset, limit);
```

Approach A builds the full list and also has to handle index bounds, integer overflow, or offsets exceeding the actual size. Approach B can avoid mapping unneeded portions, yet the database-side SQL remains unbounded. Approach C expresses pagination at the database level.

This is why describing `RowBounds` as "always loads everything and calls `subList`" is inaccurate. The actual limitation to state accurately is that it does not automatically perform physical pagination in SQL and remains subject to ResultSet and driver behavior.

## 6. fetchSize does not replace SQL limits

Example:

```xml
<select id="findActive" resultMap="productMap" fetchSize="100">
    SELECT id, name, created_at
    FROM product
    WHERE category_id = #{categoryId}
    ORDER BY created_at DESC, id DESC
</select>
```

`fetchSize=100` is a hint for how the driver retrieves results in batches, not a cap limiting total results to 100 rows.

Combining `RowBounds(1000, 20)` with fetch size 100 does not guarantee that only 20 rows cross the network. The driver may prefetch, buffer many rows, or require a specific cursor mode. Under an appropriate streaming configuration, stopping consumption early can avoid reading the tail; under a full-buffering configuration, much more data may already have been loaded.

There is no single universal rule that "RowBounds always transfers all data" across every driver, nor should one assume it limits data transfer like SQL LIMIT. Measure and test against the actual driver and configuration.

## 7. Deep offset remains an issue

Compare:

```text
RowBounds(offset = 0, limit = 20)
RowBounds(offset = 1_000_000, limit = 20)
```

With forward-only results, the second case may have to step through a million rows before starting to map the page to return. The final object count is still just 20, yet execution time, fetched data, and connection occupancy can be huge.

SQL `OFFSET` pagination can also be expensive on deep pages, since the DB must locate or skip preceding rows. Moving from RowBounds to LIMIT/OFFSET improves how the query is expressed, not a cure-all for every deep pagination scenario.

For large sequential traversals, consider keyset pagination along an appropriately indexed order:

```sql
SELECT id, name, created_at
FROM product
WHERE category_id = #{categoryId}
  AND id > #{lastId}
ORDER BY id ASC
LIMIT #{limit}
```

The keyset example uses ascending ID and LIMIT syntax; verify whether it matches real business ordering requirements. If ordering spans multiple columns, the cursor must also carry full tie-breaking information.

## 8. ORDER BY is required for both approaches

RowBounds does not establish a default order. The following SQL still lacks deterministic page semantics:

```sql
SELECT id, name FROM product WHERE category_id = #{categoryId}
```

Define an explicit order with a unique tie-breaker key:

```sql
ORDER BY created_at DESC, id DESC
```

Using only `created_at` allows rows with the same timestamp to swap relative positions. When paginating, that can cause duplicated or missing results across reads.

A stable ORDER BY also does not prevent new data from being inserted or existing data from being modified between two pages. Choosing RowBounds, SQL offset, or keyset must align with the traversal flow's consistency requirements.

## 9. When a plugin turns RowBounds into SQL pagination

A pagination interceptor can inspect RowBounds, detect the dialect, and rewrite the SQL before execution. In that setup, the same Java call can produce SQL containing LIMIT/OFFSET or equivalent syntax.

This is plugin behavior, not a default guarantee of RowBounds.

Check the following:

- Is the plugin actually registered in the active factory?
- Is the dialect detected accurately?
- Does the executed SQL include the row limit?
- Are offset/limit applied a second time at the ResultSet layer?
- Does the cache key accurately reflect the page after rewriting?
- Does the plugin run any extra COUNT or auxiliary SQL?

A plugin that rewrites SQL while still letting the executor skip offset again can return wrong or empty pages. SQL rewriting and RowBounds/cache state must stay synchronized according to the plugin's design.

Do not combine two pagination plugins, or place LIMIT in XML alongside a rewriting plugin without understanding how they interact. Paginating twice can produce invalid SQL or alter query semantics.

## 10. RowBounds participates in the cache key

MyBatis can incorporate offset and limit into the cache key alongside the mapped statement, SQL, and parameters. Thus:

```java
mapper.findActive(7L, new RowBounds(0, 20));
mapper.findActive(7L, new RowBounds(20, 20));
```

are two distinct page requests and will not collide on the same cache entry merely because their base SQL is identical.

This does not make RowBounds paginate at the DB. It only distinguishes cached results by request.

When measuring SQL counts or execution time, reading a cached page might not hit the DB at all. Control local cache and second-level cache so you do not mistakenly conclude that RowBounds is fast on a deep page that happened to be cached.

A pagination plugin must also ensure the cache key matches the modified SQL and bounds. Bugs at this layer can cause two pages to receive the same data even if rewritten SQL looks right in an isolated run.

## 11. Be careful with result maps containing collections and JOINs

Suppose a JOIN query returns multiple rows per product because each product has multiple variants. A physical offset can land in the middle of a product's row group; limit or stopping processing may no longer correspond cleanly to "N complete products".

MyBatis has specific logic for nested result maps, and related safety settings may reject non-default RowBounds in these situations. Do not simply disable the check to suppress the exception and assume collection data is valid.

Define the pagination unit:

| Desired unit | Design direction |
|---|---|
| N flat rows | Limit on the corresponding flat SQL query |
| N parent objects with complete children | Limit the parent set first, then JOIN or fetch children by key set |
| N child elements of a single parent | Query/paginate the child set separately |

A result map with proper `<id>` elements helps MyBatis identify objects, but it cannot fix a pagination query that slices across data boundaries incorrectly.

Even a physical SQL LIMIT placed directly on a JOIN can suffer the same issue. Restructure the query rather than merely changing the API passing offset/limit.

## 12. Switching to explicit SQL pagination

Define a clearly named mapper method:

```java
List<ProductRow> findActivePage(
    @org.apache.ibatis.annotations.Param("categoryId") long categoryId,
    @org.apache.ibatis.annotations.Param("offset") long offset,
    @org.apache.ibatis.annotations.Param("limit") int limit
);
```

PostgreSQL SQL:

```xml
<select id="findActivePage" resultMap="productMap">
    SELECT id, name, created_at
    FROM product
    WHERE category_id = #{categoryId}
    ORDER BY created_at DESC, id DESC
    LIMIT #{limit}
    OFFSET #{offset}
</select>
```

Do not pass an additional RowBounds to this method only to repeat pagination already present in SQL.

The service checks that offset is non-negative and limit is within allowed bounds. If computing offset from a page index, use a sufficiently wide type and detect overflow. RowBounds only accepts `int`; do not cast an out-of-range `long` offset to `int` expecting it to preserve its value.

Using distinct method names between unpaginated and paginated queries makes XML easier to cross-reference. Avoid relying on Java method overloading to map multiple statements to the same ID without a clear strategy.

## 13. RowBounds does not automatically return total record counts

A method returning `List<ProductRow>` with RowBounds does not automatically know the total number of matching rows. Nor does it automatically run `COUNT(*)` to build page metadata.

If the API needs a total, it requires an appropriate count query or a pagination mechanism designed to supply it. A count query can have substantial cost and must apply the exact same filter criteria as the list query.

If only knowing whether a next page exists is needed, one option is fetching `pageSize + 1` rows via limited SQL and discarding the extra row. Totals are not required for every list API.

With `limit=0`, do not assume MyBatis skips the database query altogether. If the application contract requires returning an empty list without hitting the DB, handle that explicitly before calling the mapper.

## 14. Verifying differences via JDBC integration tests

A meaningful test requires more data than the page being read and measurements at the JDBC level:

1. Run a mapper with native RowBounds and no pagination plugin.
2. Record the actual SQL and number of returned objects.
3. Run an equivalent mapper with explicit LIMIT/OFFSET.
4. Compare SQL, execution time, fetched data, and memory under the same conditions.
5. Repeat at small and deep offsets if the application encounters deep pages.

Do not rely solely on `list.size() == 20` to conclude physical pagination is active. RowBounds, list slicing, and SQL LIMIT can all produce a 20-element list.

Factors to fix or record:

```text
DBMS and driver
Fetch/buffer mode
ResultSet type
Registered plugins
localCacheScope and second-level cache
Row count and filter selectivity
ORDER BY and indexes
Offset/limit
```

When measuring, prevent cache hits from hiding the query under observation. With Spring, also know whether calls share the same transaction session, as the local cache can alter the number of SQL executions.

## 15. Choosing an approach by goal

| Goal | Option to consider |
|---|---|
| List API with finite pages | Dialect-appropriate SQL pagination or a verified plugin |
| Utility API with an existing plugin rewriting RowBounds | Can use RowBounds per plugin contract while observing actual SQL |
| Small dataset with clearly bounded data source | Native RowBounds may suffice, while understanding its cost and scope |
| Sequential traversal across many pages | Keyset pagination or appropriate batching |
| Processing full results without holding a large List | Cursor/ResultHandler with proper resource lifecycle and driver configuration |

RowBounds provides offset/limit instructions to MyBatis, not a guarantee that the database performed pagination. To evaluate it properly, examine the SQL sent to the DB, how the driver provides the ResultSet, and what unit of data the mapper returns. When those layers align with the application contract, pagination choices become predictable in both results and cost.