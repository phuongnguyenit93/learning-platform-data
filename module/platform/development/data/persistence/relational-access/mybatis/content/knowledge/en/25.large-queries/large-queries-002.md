# Pagination Using LIMIT, OFFSET, or Equivalent Syntax

SQL-level pagination ensures that each read returns only a portion of the results rather than mapping the entire dataset into Java memory. With MyBatis, developers write the database's pagination syntax explicitly, while the Mapper binds parameters and maps the returned rows.

A correct paginated query requires more than `LIMIT`: filter conditions must be clear, ordering must be deterministic, page sizes must be bounded, and the cost of queries with a large `OFFSET` must be measured.

## 1. What do LIMIT and OFFSET represent?

Example using PostgreSQL or MySQL syntax:

```sql
SELECT id, order_code, created_at, total_amount
FROM purchase_order
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 40;
```

Query semantics:

- Filter and sort the result set according to the specified rules.
- Skip the first 40 rows in that order.
- Return at most the next 20 rows.

If the application uses 1-based page numbering, this is page 3 with a page size of 20:

```text
offset = (pageNumber - 1) × pageSize

Page 1: OFFSET 0,  fetch up to 20 rows
Page 2: OFFSET 20, fetch up to 20 rows
Page 3: OFFSET 40, fetch up to 20 rows
```

`OFFSET` is the number of rows to skip, not the page number. Passing `OFFSET 3` when the user selects page 3 yields an entirely different window of data.

## 2. ORDER BY is part of the pagination contract

Without `ORDER BY`, the database does not guarantee result ordering in a way that the application can use to stably define page 1 and page 2.

Even with ordering, a non-unique column can still leave ambiguity:

```sql
ORDER BY created_at DESC
```

Multiple orders can share the same `created_at`. If a tied group spans a page boundary, the order among them is undefined by the clause above alone.

Add a unique key as a tie-breaker:

```sql
ORDER BY created_at DESC, id DESC
```

Assuming `id` is a unique key, this ordering determines each row's position within a fixed dataset. It does not prevent the dataset from changing due to other transactions inserting, deleting, or updating rows while the user moves between pages.

If the sort column can be `NULL`, null-handling rules must be determined for the database system in use. Do not assume all databases place nulls at the same end of the ordering.

## 3. Equivalent syntax across databases

| DBMS or syntax family | Example fetching 20 rows after the first 40 rows |
|---|---|
| PostgreSQL, MySQL | `LIMIT 20 OFFSET 40` |
| MySQL two-argument form | `LIMIT 40, 20` |
| SQL Server with OFFSET/FETCH support | `ORDER BY ... OFFSET 40 ROWS FETCH NEXT 20 ROWS ONLY` |
| Oracle with corresponding row-limiting clause | `ORDER BY ... OFFSET 40 ROWS FETCH NEXT 20 ROWS ONLY` |

In MySQL's two-argument form, the order is `offset, rowCount`; this is a common source of confusion for readers expecting "limit first".

Do not assume a single syntax runs on every version of a database system. Older environments may require other techniques, such as row numbering via window functions or suitable nested queries.

Example using `ROW_NUMBER()` when supported by the database:

```sql
SELECT id, order_code, created_at, total_amount
FROM (
    SELECT id,
           order_code,
           created_at,
           total_amount,
           ROW_NUMBER() OVER (ORDER BY created_at DESC, id DESC) AS row_no
    FROM purchase_order
) ranked
WHERE row_no > 40
  AND row_no <= 60
ORDER BY row_no;
```

This style still requires a stable order and can still be expensive on large datasets. Changing syntax does not automatically eliminate the cost of finding and skipping rows before the target page.

## 4. MyBatis Mapper with LIMIT and OFFSET

Assuming the application uses a database supporting `LIMIT ... OFFSET ...`, the Mapper can be written as:

```java
package example.order.mapper;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    List<OrderRow> findPage(@Param("status") String status,
                            @Param("limit") int limit,
                            @Param("offset") long offset);

    long countMatching(@Param("status") String status);
}
```

`OrderRow` is a JavaBean containing the corresponding properties, such as `Long id`, `String orderCode`, an appropriate date/time type for `createdAt`, and `BigDecimal totalAmount`.

```xml
<mapper namespace="example.order.mapper.OrderMapper">

    <resultMap id="orderRowMap" type="example.order.mapper.OrderRow">
        <id property="id" column="id"/>
        <result property="orderCode" column="order_code"/>
        <result property="createdAt" column="created_at"/>
        <result property="totalAmount" column="total_amount"/>
    </resultMap>

    <sql id="matchingOrders">
        FROM purchase_order
        <where>
            <if test="status != null and status != ''">
                status = #{status}
            </if>
        </where>
    </sql>

    <select id="findPage" resultMap="orderRowMap">
        SELECT id, order_code, created_at, total_amount
        <include refid="matchingOrders"/>
        ORDER BY created_at DESC, id DESC
        LIMIT #{limit} OFFSET #{offset}
    </select>

    <select id="countMatching" resultType="long">
        SELECT COUNT(*)
        <include refid="matchingOrders"/>
    </select>

</mapper>
```

This shows illustrative Mapper content; actual XML resources require the full MyBatis declaration format per project conventions. The namespace and model location must match the actual Java classes.

The values `limit`, `offset`, and `status` are all bound with `#{...}`. There is no need to interpolate page numbers into SQL with `${...}`. For other syntaxes, replace only the pagination clause accordingly, for example:

```xml
ORDER BY created_at DESC, id DESC
OFFSET #{offset} ROWS FETCH NEXT #{limit} ROWS ONLY
```

SQL Server and Oracle still need to be verified against the project's actual database version, driver, and data types.

## 5. Validate parameters before calling the Mapper

Do not allow callers to pick an arbitrarily large page size that turns a paginated query into a full data fetch.

```java
public static long calculateOffset(int pageNumber, int pageSize) {
    if (pageNumber < 1) {
        throw new IllegalArgumentException("Page number must start from 1");
    }
    if (pageSize < 1 || pageSize > 100) {
        throw new IllegalArgumentException("Page size must be between 1 and 100");
    }

    return Math.multiplyExact((long) pageNumber - 1L, (long) pageSize);
}
```

The limit of 100 is merely an illustrative policy and should be chosen based on application load and row size. The calculation uses `long` so multiplying page number by page size does not overflow a 32-bit integer.

Example call:

```java
long offset = calculateOffset(pageNumber, pageSize);
List<OrderRow> rows = orderMapper.findPage(status, pageSize, offset);
long total = orderMapper.countMatching(status);
```

If the system does not support navigating arbitrarily deep, the offset or page range can be capped by API policy. Capping page size does not prevent the cost of an extremely large `OFFSET`.

When a page falls past the end of the data, an empty result is a normal state. Do not confuse it with a statement or connection error.

## 6. COUNT must count the same dataset

`COUNT(*)` serves to provide the total number of items or total pages; it is not mandatory for fetching a single page.

If total pages are needed with `total >= 0` and `pageSize > 0`, it can be calculated while avoiding unnecessary large additions:

```java
long totalPages = total / pageSize + (total % pageSize == 0 ? 0 : 1);
```

When there are no results, this formula gives 0 pages by convention. The API may choose a different presentation, but it must remain consistent with the UI.

More important than the formula is that the count query and the page query must use the same business criteria. If the page filters by status, access scope, or search conditions while the count omits a condition, the UI will report an incorrect total.

The `matchingOrders` fragment in the example helps reduce duplication of filter conditions. For more complex queries, the meaning of the count still needs verification; simply replacing the column list with `COUNT(*)` does not always count the right number of business objects.

### 6.1. COUNT can be an expensive step of its own

A 20-row page might be read quickly using an index, while counting the entire matching set remains expensive. If the UI only needs to know whether a next page exists, one extra row can be fetched:

```java
List<OrderRow> fetched = orderMapper.findPage(status, pageSize + 1, offset);
boolean hasNext = fetched.size() > pageSize;

List<OrderRow> pageRows = hasNext
        ? new ArrayList<>(fetched.subList(0, pageSize))
        : fetched;
```

This approach requires adjusting internal limits to allow reading one extra row and ensuring the extra row is not returned to the user. It does not provide an exact total page count, but it avoids a count query when the total is unnecessary.

## 7. Paginating one-to-many JOINs requires defining the page unit

Suppose an order has multiple line items. If you directly paginate the JOIN result:

```sql
SELECT o.id, o.order_code, i.id AS item_id
FROM purchase_order o
JOIN order_item i ON i.order_id = o.id
ORDER BY o.created_at DESC, o.id DESC, i.id
LIMIT 20 OFFSET 0;
```

The limit of 20 applies to SQL rows after the JOIN, not 20 orders. One order can occupy multiple rows, or even be split across two pages. Merging rows into a collection via `resultMap` does not turn that SQL limit into parent-object pagination.

If the business requires a page of 20 orders, you can:

1. Paginate the set of order IDs according to the desired conditions and ordering.
2. Load details for that set of IDs with an appropriate query.
3. Assemble the results preserving the order of the selected ID page.

Keep in mind that `WHERE id IN (...)` does not automatically preserve the order of the input ID list. If splitting into two queries, the order must be restored via appropriate SQL or intentional Java code.

The count query must also count orders, not JOIN rows, if the presented total is the total number of orders.

## 8. RowBounds does not automatically replace SQL pagination

MyBatis provides `RowBounds`, but passing offset and limit through this API does not automatically guarantee that the SQL is rewritten into the database's physical pagination syntax.

```java
List<OrderRow> rows = session.selectList(
        "example.order.mapper.OrderMapper.findAll",
        parameter,
        new RowBounds(40, 20));
```

Under the default mechanism, MyBatis applies limits along the result-reading path; one should not infer that the database returns only 20 rows over JDBC or processes only the page's data.

If the project uses a pagination plugin, the plugin may alter this behavior by rewriting the SQL. Check the configuration and actual SQL to avoid manually adding `LIMIT/OFFSET` while simultaneously letting the plugin paginate a second time.

Similarly, `fetchSize` is a hint for how JDBC fetches data in batches, not a business page size. It does not replace a row-limiting clause in SQL.

## 9. Cost of deep OFFSET

Early pages can usually be retrieved with less work than very deep pages. With the query:

```sql
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 500000;
```

the database may have to locate or scan a large number of rows before returning the final 20 rows needed. A small number of returned rows does not prove that a small amount of internal data was processed.

An index matching the filter conditions and ordering can help reduce sorting or scanning work, but it does not make every large offset cheap.

For a query that always filters on a specific status, an index on `status`, `created_at`, `id` may be a candidate to evaluate. A query without the status filter may need a different plan. Choose indexes based on workload and execution plans rather than copying column order from an example.

When evaluating, measure the first page, middle pages, and deep pages using data close to production scale. Observe rows read, sort steps, execution time, and count cost if applicable.

## 10. Data changes between page transitions

Suppose page 1 is read ordered newest-first. Before the user reads page 2, a new order is inserted at the top:

```text
Read 1: page 1 fetches positions 1..20
Then: a new row is inserted at the top of the list
Read 2: OFFSET 20 fetches positions 21..40 of the modified list
```

A row that was at the bottom of page 1 can reappear on page 2. If rows are deleted or the sort column changes, some rows can also be skipped when navigating by offset.

`ORDER BY` with a unique key resolves ambiguity within a fixed dataset; it does not freeze the dataset across two requests.

The count query and the page query can also observe different states if data changes in between. Even when placed in the same transaction, whether they see the same snapshot depends on the isolation level and database behavior.

If the business needs a stable snapshot for reporting exports, an appropriate scope-pinning or snapshot mechanism must be designed. Do not keep a transaction open across multiple user UI actions solely to stabilize pagination.

## 11. When to consider keyset pagination

If the flow is primarily "load next" over large data, keyset pagination can avoid the cost of skipping a large offset. With `created_at DESC, id DESC`, the next page can start after the key of the last row from the previous page:

```sql
SELECT id, order_code, created_at, total_amount
FROM purchase_order
WHERE created_at < :lastCreatedAt
   OR (created_at = :lastCreatedAt AND id < :lastId)
ORDER BY created_at DESC, id DESC
LIMIT :pageSize;
```

This is conceptual SQL; in a Mapper, use the corresponding `#{...}` parameters. The example assumes `created_at` is non-null, and other business filters are combined with proper parentheses.

This approach changes the navigation contract: callers pass a key/cursor instead of arbitrarily jumping to a very high page number. It also requires explicitly handling changes to sort columns and data consistency requirements.

`LIMIT/OFFSET` remains useful for moderately sized lists and UIs requiring page numbers. When deep offsets become a practical issue, choosing a different pagination model usually makes more sense than merely increasing timeouts.

## 12. Verifying a paginated query

A test dataset should include multiple rows with identical `created_at`, enough data to span several pages, and empty-result cases.

| Scenario | What to verify |
|---|---|
| First page | Offset equals 0, correct order, and does not exceed page size |
| Two consecutive pages on static data | No duplicate or missing rows caused by non-deterministic ordering |
| Last partial page | Returns remaining rows accurately without padding |
| Page beyond the last page | Returns an empty list per contract |
| Invalid page number or size | Blocked before executing the Mapper |
| With filters | Count and page data apply the same criteria |
| One-to-many JOIN | Pagination unit is SQL rows or business objects as designed |
| Deep page | Execution plan and response time are acceptable |

Inspect the actual SQL sent to confirm pagination syntax and parameters. If multiple database systems are used, test each supported dialect; mocking the Mapper does not verify database-side row limiting.

In MyBatis, different offset/limit parameter sets generally produce different cache entries. Do not rely on caching to mask an unoptimized deep-page query, especially when filters and page numbers create a vast number of combinations.

## 13. Implementation principles

Write pagination directly in SQL using the right dialect, bind values via `#{...}`, validate inputs, and use an ordering with a unique tie-breaker key. If a total item count is needed, ensure the count targets the same data unit and filter conditions.

Then measure costs on realistic data, especially for deep offsets and JOIN queries. When navigation patterns or consistency requirements exceed what offset pagination suits, change the pagination strategy to fit the data flow.