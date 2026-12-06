# Limiting Results at the SQL Statement Level

When a screen or task only needs a finite number of records, the limit should appear directly in the SQL statement sent to the database. Fetching the entire result set with MyBatis and then slicing the list in Java still pays the cost of query execution, data transfer, object mapping, and memory for the unused portion.

Limiting at the SQL level tells the database the exact number of output rows to provide and gives it the opportunity to choose an appropriate execution plan. However, limiting the number of returned rows does not mean every query will read only that exact number of rows or always complete quickly; filters, sorting, JOINs, and indexes still determine the amount of processing work.

## 1. Common mistake: limiting after loading the data

For example, needing to display the 50 most recent products:

```java
List<ProductSummary> all = mapper.findAllActiveProducts();
List<ProductSummary> first50 = all.subList(0, Math.min(50, all.size()));
```

If the mapper returns 500,000 rows, MyBatis has already had to receive and map the entire list before `subList` runs. The sublist can also retain a reference to the backing list structure, keeping the large data portion in memory.

The following pattern has the same issue if `findAllActiveProducts()` already returns a full `List`:

```java
mapper.findAllActiveProducts().stream().limit(50).toList();
```

The appropriate approach is to let SQL return only the needed number of rows:

```sql
SELECT id, name, created_at
FROM product
WHERE active = TRUE
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

The SQL above uses syntax suitable for PostgreSQL; other database management systems may use different limiting syntax.

## 2. What is reduced when limiting at the SQL level?

| Aspect | Achievable benefit |
|---|---|
| Data transferred to the application | Fewer rows and fewer bytes if projection is appropriate |
| MyBatis mapping | Fewer result objects to instantiate |
| Application memory | Returned list has a more controlled size |
| Downstream processing cost | Fewer elements to transform, serialize, or display |
| Query plan | The database can leverage top-N, indexes, and early stop when appropriate |

However, `LIMIT 50` does not guarantee that the database reads only 50 rows. If it has to search across millions of rows, JOIN multiple tables, or sort a large set without a suitable index, server-side processing can still be substantial.

Therefore, there are two separate goals:

1. Controlling the amount of returned data and application resources.
2. Optimizing the amount of work the database must perform.

SQL limiting directly addresses the first goal and can assist with the second, but it does not replace inspecting the execution plan.

## 3. Always define an order when fetching a subset of results

The statement:

```sql
SELECT id, name FROM product LIMIT 50;
```

does not express "the 50 newest products", "the 50 products with the smallest IDs", or any business ordering. Without `ORDER BY`, the returned set of rows can change depending on the execution plan and data state.

Even sorting by a non-unique column is not stable enough:

```sql
ORDER BY created_at DESC
```

Multiple records can share the same `created_at`. A unique tie-breaker key should be added:

```sql
ORDER BY created_at DESC, id DESC
```

This is especially important for pagination: if the order among tied rows is undefined, a row can appear on multiple pages or be skipped when the query plan changes.

A stable order does not automatically create an immutable snapshot across multiple API calls. If data is inserted or modified between pages, an appropriate pagination strategy and consistency requirement still need to be chosen.

## 4. Bind the limit as a typed parameter

Mapper interface:

```java
package com.example.catalog.persistence;

import java.util.List;
import com.example.catalog.model.ProductSummary;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    List<ProductSummary> findRecent(@Param("limit") int limit);
}
```

XML for PostgreSQL:

```xml
<mapper namespace="com.example.catalog.persistence.ProductMapper">
    <resultMap id="summaryMap"
               type="com.example.catalog.model.ProductSummary">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
        <result property="createdAt" column="created_at"/>
    </resultMap>

    <select id="findRecent" resultMap="summaryMap">
        SELECT id, name, created_at
        FROM product
        WHERE active = TRUE
        ORDER BY created_at DESC, id DESC
        LIMIT #{limit}
    </select>
</mapper>
```

`ProductSummary` is a bean with `id`, `name`, and `createdAt` properties along with appropriate accessors. The timestamp type must match the schema and the TypeHandler used by the application.

Here, `#{limit}` is bound via JDBC. Do not concatenate a request value using `${limit}` just to write dynamic SQL:

```xml
<!-- Do not use string interpolation for a limit taken directly from input. -->
LIMIT ${limit}
```

MyBatis does not automatically add a limit to a mapper just because the method returns a `List` or has a parameter named `limit`. The SQL or a configured pagination component must actually use that parameter.

## 5. Validate limits at the service boundary

An API needs a server-enforced upper limit rather than simply accepting any number sent by the caller.

```java
@org.springframework.stereotype.Service
public class ProductQueryService {
    private static final int DEFAULT_LIMIT = 50;
    private static final int MAX_LIMIT = 200;

    private final ProductMapper mapper;

    public ProductQueryService(ProductMapper mapper) {
        this.mapper = mapper;
    }

    public List<ProductSummary> recent(Integer requestedLimit) {
        int limit = requestedLimit == null ? DEFAULT_LIMIT : requestedLimit;
        if (limit < 1 || limit > MAX_LIMIT) {
            throw new IllegalArgumentException(
                "limit must be between 1 and " + MAX_LIMIT
            );
        }
        return mapper.findRecent(limit);
    }
}
```

Imports are added according to the project packages. The values 50 and 200 are illustrative choices for the API contract, not universal optimal thresholds.

A consistent policy must be agreed upon with callers: reject out-of-range values or clamp them to the maximum. The example uses rejection so requests are not silently altered.

Negative numbers, zero, and omitted values must all be validated. SQL behavior with invalid limits can vary across database systems; the service should not rely on those differences as an API contract.

Internal call paths must also respect limits if the goal is to protect resources across the entire application. Validation in a controller does not prevent a batch job from calling the mapper directly with a very large limit.

## 6. Choose syntax per database management system

The following patterns illustrate ways to limit row counts; syntax and parameter-binding support must be verified against the specific database version and driver used by the project.

| DBMS or syntax family | Common pattern |
|---|---|
| PostgreSQL | `ORDER BY ... LIMIT #{limit}` |
| MySQL | `ORDER BY ... LIMIT #{limit}` |
| SQL Server | `SELECT TOP (#{limit}) ... ORDER BY ...` |
| SQL Server with offset/fetch | `ORDER BY ... OFFSET #{offset} ROWS FETCH NEXT #{limit} ROWS ONLY` |
| Oracle with row-limiting clause support | `ORDER BY ... FETCH FIRST #{limit} ROWS ONLY` |

Do not add `LIMIT` to every SQL statement and treat it as MyBatis syntax. MyBatis maps and executes SQL; by default it does not translate one database's row-limiting syntax into another's.

If the project supports multiple database systems, statements keyed by `databaseId` or an explicitly designed dialect solution can be used. Testing must be performed on all claimed supported databases, not just an embedded database.

Variants such as `WITH TIES` can return additional tied rows at the sort boundary. If the contract requires no more than N rows, do not use a variant that can exceed N without adjusting expectations.

## 7. SQL limiting differs from RowBounds, fetchSize, and maxRows

| Mechanism | Primary role | Can it be considered a direct limit in SQL? |
|---|---|---|
| `LIMIT`, `TOP`, `FETCH FIRST/NEXT` | Database-side row limiting according to SQL semantics | Yes |
| Native `RowBounds` | Offset/limit in MyBatis result processing layer | Does not automatically rewrite SQL into physical pagination |
| `fetchSize` | Driver hint on how to fetch data in batches | No |
| `Statement.setMaxRows()` | JDBC API limiting results according to driver capabilities | Not equivalent to the optimization mechanisms of SQL with a row limit |
| Slicing a `List` in Java | Reducing the data used after the list has been created | No |

### 7.1. RowBounds does not add LIMIT by default

```java
sqlSession.selectList(
    "com.example.catalog.persistence.ProductMapper.findAllActive",
    null,
    new org.apache.ibatis.session.RowBounds(0, 50)
);
```

Without a SQL-rewriting plugin, the database may still receive a SELECT statement with no row-limiting clause. MyBatis handles offset/limit while reading results, and the driver may have buffered more data than the final number of objects returned.

This does not mean MyBatis always maps every row in all cases. The key point is that the database-side SQL has not been given a limit, so it lacks the same optimization and control capabilities as an explicit SQL limit.

### 7.2. fetchSize is not a page size

```xml
<select id="scanProducts" resultMap="summaryMap" fetchSize="100">
    SELECT id, name, created_at FROM product
</select>
```

The configuration above does not mean only 100 products are returned. The driver may use fetch size to retrieve rows in batches, while the total row count still depends on the SQL and how results are consumed.

`fetchSize` can be combined with a SQL limit when there is a reason to do so, but it is important to understand that each mechanism controls a different aspect.

## 8. When the next page is needed: offset has its own limits

PostgreSQL example:

```sql
SELECT id, name, created_at
FROM product
WHERE active = TRUE
ORDER BY created_at DESC, id DESC
LIMIT #{limit}
OFFSET #{offset}
```

`LIMIT` controls the number of returned rows, but a very large offset can force the database to process many rows before reaching the desired position. Therefore, page 10,000 does not have the same cost as the first page even though both return 50 rows.

In the Java layer, validate that the offset is non-negative and avoid integer overflow when calculating it from a page index. When multiplying, use a sufficiently wide type and appropriate overflow detection rather than multiplying two `int` values before casting to `long`.

Do not use a large page limit to turn a list API into a full data export feature. An export task may require a dedicated workflow such as keyset batching or a cursor, with an explicit resource policy.

## 9. Keyset pagination still needs LIMIT

With the order `created_at DESC, id DESC`, the next page can use the key of the last row from the previous page:

```sql
SELECT id, name, created_at
FROM product
WHERE active = TRUE
  AND (
      created_at < #{cursorCreatedAt}
      OR (created_at = #{cursorCreatedAt} AND id < #{cursorId})
  )
ORDER BY created_at DESC, id DESC
LIMIT #{limit}
```

In this example, the sort column is assumed to be non-null. If the schema allows nulls, appropriate ordering and cursor conditions must be defined.

Keyset avoids the cost of skipping a deep offset in many cases when a suitable index is present. `LIMIT` is still needed to bound the number of rows per fetch.

The cursor must contain all components of the tie-breaking order, not just `created_at` if timestamps can repeat. If the sort column changes between pages, the impact on duplicated or skipped data still needs to be evaluated.

## 10. Using N+1 rows to detect if a next page exists

If only `hasNext` is needed instead of the total record count, up to `pageSize + 1` rows can be fetched:

```text
User requests a 50-row page
    -> SQL fetches up to 51 rows
    -> 51 rows returned: hasNext = true, return the first 50 rows
    -> At most 50 rows returned: hasNext = false
```

This approach can avoid a separate `COUNT(*)` query. However, the internal maximum must account for the extra row and ensure no overflow occurs when adding.

A count query still carries its own cost even when the list query has a LIMIT. If the system does not need an exact total, do not inadvertently run a count on every read just because the response structure has a total field.

## 11. Limiting JOIN rows does not mean limiting parent objects

Suppose each product has multiple variants:

```sql
SELECT p.id, p.name, v.id AS variant_id, v.sku
FROM product p
LEFT JOIN product_variant v ON v.product_id = p.id
ORDER BY p.id, v.id
LIMIT 20;
```

The SQL limits to 20 **JOIN result rows**, not 20 products. If one product has 20 variants, the result may contain only a single product. If the boundary cuts across child rows, the last product's variant collection may even be incomplete.

When the goal is to fetch N products along with their variants, the parent set must be limited first and then joined, for example in PostgreSQL:

```sql
WITH chosen_products AS (
    SELECT id, name, created_at
    FROM product
    WHERE active = TRUE
    ORDER BY created_at DESC, id DESC
    LIMIT #{limit}
)
SELECT p.id,
       p.name,
       p.created_at,
       v.id AS variant_id,
       v.sku AS variant_sku
FROM chosen_products p
LEFT JOIN product_variant v ON v.product_id = p.id
ORDER BY p.created_at DESC, p.id DESC, v.id ASC;
```

The result map needs proper parent/child identifier keys so MyBatis merges rows into the desired object graph.

However, limiting to N parents can still return many child rows. If each parent has a very large collection, a different contract for child data or a separate bounded query is needed. Limiting parents is not an absolute bound on total rows or bytes.

## 12. Limiting after GROUP BY does not eliminate aggregation cost

Example:

```sql
SELECT category_id, COUNT(*) AS product_count
FROM product
GROUP BY category_id
ORDER BY product_count DESC, category_id ASC
LIMIT 10;
```

The database may still need to process a large volume of data to compute aggregates and rank them before knowing the top 10 groups. LIMIT reduces the number of returned groups; it does not guarantee reading data for only 10 groups.

Similarly, `DISTINCT`, window functions, and complex sorting can generate substantial work before the row limit is applied in the execution plan.

Inspect the plan on realistic data, especially when filters have low selectivity or the ordering is not supported by an index.

## 13. Row limiting should go hand in hand with sensible projection

The statement:

```sql
SELECT * FROM document ORDER BY id LIMIT 50;
```

can still return a large amount of data if each row contains a BLOB, large text content, or many unused columns.

A list view should select summary columns:

```sql
SELECT id, title, updated_at
FROM document
ORDER BY updated_at DESC, id DESC
LIMIT #{limit};
```

When full content is needed, it can be fetched with a separate detail query. Limiting row count and limiting per-row size are two parts of the same payload control goal.

If the result map has nested selects, N parent rows can still trigger additional child queries. The parent query's LIMIT does not automatically limit the number of secondary SQL statements. Measure query counts and revisit the mapping strategy when N+1 occurs.

## 14. Testing limits at the right layer

A meaningful test suite should include:

| Test case | What to verify |
|---|---|
| More data than the limit | Returned row count does not exceed the requested limit |
| Less data than the limit | Returns all actual data without assuming N rows are always present |
| Multiple records tied on sort column | Order is deterministically resolved using the tie-breaker key |
| Out-of-range limit | Service rejects or applies the cap policy properly |
| Supported dialects | Syntax, binding, and results work on the corresponding DB |
| JOIN with collection | Parent/child object sets are not truncated inconsistently with the contract |
| Deep pagination or keyset | Cost and correctness meet requirements |

Inspect the actual SQL sent over JDBC to confirm the row limit is present in the statement. An assertion like `list.size() <= 50` does not prove the limit is at the SQL level; it could also pass because data was sliced in Java or via RowBounds.

With MyBatis caching, use controlled data and sessions so a cache hit is not mistaken for a fresh query measurement. When evaluating performance, measure the query separately from post-query processing.

## 15. Consistent application approach

For APIs returning bounded lists, declare the limit directly in SQL or use a pagination mechanism verified to rewrite SQL correctly. Bind the size via a parameter, enforce upper bounds at the application boundary, and specify an appropriate `ORDER BY`.

Then check what unit the limit applies to: SQL rows, aggregated groups, or parent objects after mapping. Only when that unit aligns with the business contract does SQL limiting truly control the amount of data the application must process.