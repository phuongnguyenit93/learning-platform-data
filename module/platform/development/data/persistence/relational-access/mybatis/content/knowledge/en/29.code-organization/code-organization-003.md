# Designing Read Queries Around the Required Data Shape

An order list screen may only need the order code, customer name, total amount, and status. A detail page needs the order items. A daily report needs aggregated metrics. All three read order data, yet they do not share the same result shape.

With MyBatis, you can write SQL and mappings directly for each of these needs. A useful approach is to start from **the data the caller actually needs**, then design the projection, query, and `resultMap` accordingly, instead of always loading a full object and trimming the excess in Java.

The goal is to make read contracts explicit, avoid unnecessary queries, and preserve clarity around data semantics, pagination, and SQL cost.

## 1. What does "data shape" include?

A shape is more than a DTO's field list. It also encompasses:

| Aspect | Question to answer |
|---|---|
| Data fields | Exactly which values does the caller need? |
| Types and nullability | Can a value be absent, and which Java type is used? |
| Unit of one result | Does one element represent an order, an order line, or a summary group? |
| Relationships | Is the result flat or does it contain nested collections? |
| Ordering | Which criteria determine order, and what is the tie-breaker? |
| Scope | Which tenant, user, or permission group does it belong to? |
| Cardinality/Size | A single row, a page, or a large data stream? |
| Semantics | Current customer name or snapshot at order time? Which total amount? |

Example contract for a list:

```text
Each element = one order.
Return: id, order code, current customer name, payable amount, status, creation timestamp.
Customer name may be absent if the relation is no longer displayable by policy.
Fetch only orders belonging to the authenticated tenant.
Sort newest first; if timestamps match, higher id first.
At most one page of controlled size.
```

Such a contract catches bugs earlier than a vague description like "fetch list of Orders."

## 2. Distinguish read models from write models

A write model typically enforces invariants and performs business state transitions. A read model serves presentation, search, or data aggregation.

| Need | Suitable data type |
|---|---|
| Change order status per business rules | Write-oriented model and command |
| Display a list row | `OrderListRow` |
| Display details with order items | `OrderDetailView` |
| Summarize totals by status | `OrderStatusSummary` |
| Export line-by-line data | `OrderExportRow` |

Read models are not required to have the same fields, constructors, or relationship structure as entities used for writes. A read-only DTO can include columns from multiple tables or computed values, as long as its contract is clear.

Separating read DTOs and read mappers does not require separate databases, an eventing system, or a full CQRS architecture. You can start within the same application and database, separating responsibilities only in source code and queries.

## 3. Organize code by read-need groups

A simple feature-based organization:

```text
order/
  command/
    OrderCommandService
    ...
  query/
    OrderReadService
    OrderSearchCriteria
    OrderListRow
    OrderDetailView
    OrderStatusSummary
  persistence/
    OrderQueryMapper
    OrderQueryMapper.xml
```

This is an example, not a mandatory structure. What matters is that anyone editing a screen or query knows where to find the projection, mapper, and mapping.

Read mappers can be split by functional group when a single mapper grows too large. You do not need one mapper per tiny DTO, nor should you lump every query across the system into `CommonQueryMapper`.

Method names should describe the result or use case:

```java
List<OrderListRow> searchOrders(...);
OrderDetailView findOrderDetail(...);
List<OrderStatusSummary> summarizeOrdersByStatus(...);
```

Names like `selectAllData` or `queryGeneric` obscure the shape and scope of the call.

The read service is responsible for validating inputs, bounding page sizes, obtaining valid authorization context, and assembling results when needed. The mapper handles SQL and mapping. Do not enforce authorization rules only in the controller while leaving the same mapper callable from other paths without the required scope.

## 4. List example: start with a small projection

Assuming Java 17 or newer, a list row can be represented as a record:

```java
package example.order.query;

import java.math.BigDecimal;
import java.time.LocalDateTime;

public record OrderListRow(
    Long id,
    String orderCode,
    String customerName,
    BigDecimal payableAmount,
    String status,
    LocalDateTime createdAt
) {
}
```

This example assumes `created_at` is a timestamp value compatible with `LocalDateTime` under the application's data conventions. In real systems, time-zone semantics must be explicitly defined and corresponding SQL/Java types chosen; do not assume `LocalDateTime` represents a UTC instant on its own.

Use `BigDecimal` for monetary values with decimal rules. Do not convert money to `double` merely for display convenience.

Here `status` is a string to keep the example focused on querying. If an enum or domain type is used, provide a `TypeHandler` and an appropriate policy for unrecognized database values.

With older Java versions or project conventions that do not use records, use an immutable class with a constructor or a JavaBean with getters/setters. The data shape stays the same.

## 5. Explicit constructor mapping

A record can be mapped via a constructor with matching arguments:

```xml
<resultMap id="orderListRowMap"
           type="example.order.query.OrderListRow"
           autoMapping="false">
  <constructor>
    <idArg column="id" javaType="java.lang.Long"/>
    <arg column="order_code" javaType="java.lang.String"/>
    <arg column="customer_name" javaType="java.lang.String"/>
    <arg column="payable_amount" javaType="java.math.BigDecimal"/>
    <arg column="status" javaType="java.lang.String"/>
    <arg column="created_at" javaType="java.time.LocalDateTime"/>
  </constructor>
</resultMap>
```

This mapping expresses constructor argument order and types rather than relying implicitly on inference. Keep the constructor and `javaType` compatible; primitive and wrapper types are distinct reflection types.

SQL aliases must also be clear. If two tables both have an `id` column, do not return two columns with the same label and hope the mapper picks the right one.

`autoMapping="false"` is useful when you want the projection contract fully declared. It is not mandatory for every mapper, but it prevents a new column from accidentally populating an unintended property.

## 6. List query fetches only the required columns

The pagination examples below use `LIMIT`/`OFFSET` syntax suited for PostgreSQL. When using another vendor, adjust the syntax and inspect the corresponding query plan.

```xml
<sql id="orderSearchPredicate">
  <where>
    o.tenant_id = #{tenantId}
    <if test="status != null and status != ''">
      AND o.status = #{status}
    </if>
    <if test="customerName != null and customerName != ''">
      AND c.display_name LIKE CONCAT('%', #{customerName}, '%')
    </if>
  </where>
</sql>

<select id="searchOrders" resultMap="orderListRowMap">
  SELECT
    o.id,
    o.order_code,
    c.display_name AS customer_name,
    o.payable_amount,
    o.status,
    o.created_at
  FROM purchase_order o
  LEFT JOIN customer c
    ON c.tenant_id = o.tenant_id
   AND c.id = o.customer_id
  <include refid="orderSearchPredicate"/>
  ORDER BY o.created_at DESC, o.id DESC
  LIMIT #{limit}
  OFFSET #{offset}
</select>
```

The corresponding mapper may look like:

```java
public interface OrderQueryMapper {
    List<OrderListRow> searchOrders(
        @Param("tenantId") long tenantId,
        @Param("status") String status,
        @Param("customerName") String customerName,
        @Param("limit") int limit,
        @Param("offset") long offset
    );
}
```

The example assumes the customer `(tenant_id, id)` pair is unique, so the join does not multiply an order into multiple rows. `LEFT JOIN` retains orders when there is no matching customer row; when a name filter is supplied, rows not matching the name are excluded as defined by that condition.

Choose the name source intentionally. `c.display_name` is the current name. If the screen needs the name at the time the order was placed, you should generally read the snapshot field on the order if the data model stores it.

`#{...}` binds values via JDBC. With `LIKE` searches, `%` and `_` characters in the input still act as wildcards, even when safely bound. If the contract requires literal substring matching, escape according to the vendor's SQL rules and declare an appropriate `ESCAPE` clause.

Do not use `SELECT *` for a projection that only needs six columns. Loading extra columns increases data transfer, JDBC conversion, and object allocation, especially with large text or JSON columns.

## 7. Control filters and sorting as part of the contract

The service must validate:

- `tenantId` comes from the authenticated context, never trusting an arbitrary value from the request.
- `limit` is within the allowed range and greater than 0.
- `offset` is non-negative and offset calculations do not overflow.
- `status` is in the supported set of values if the API specifies it.
- Sort field and sort direction are selected from an allowlist.

Sort columns and directions are not bound with JDBC placeholders like ordinary values. Dynamic SQL can choose among static branches:

```xml
<choose>
  <when test="sort == 'AMOUNT_DESC'">
    ORDER BY o.payable_amount DESC, o.id DESC
  </when>
  <when test="sort == 'OLDEST_FIRST'">
    ORDER BY o.created_at ASC, o.id ASC
  </when>
  <otherwise>
    ORDER BY o.created_at DESC, o.id DESC
  </otherwise>
</choose>
```

Never interpolate a client-sent sort string directly using `${sort}`. An allowlist also gives the API stable semantics and makes it possible to design indexes for the sort orders genuinely supported.

Every sort must have a sufficient tie-breaker to produce deterministic ordering. `ORDER BY created_at DESC` alone does not define the order between two orders with the same timestamp.

## 8. Count and data page must share the same scope

If the caller needs the total order count, create a count query with the same filter set:

```xml
<select id="countOrders" resultType="long">
  SELECT COUNT(*)
  FROM purchase_order o
  LEFT JOIN customer c
    ON c.tenant_id = o.tenant_id
   AND c.id = o.customer_id
  <include refid="orderSearchPredicate"/>
</select>
```

The shared fragment here relies on aliases `o` and `c`, so queries using it must provide the right alias context. A fragment is not an independent function that can be dropped arbitrarily anywhere.

Counts must count the proper single-item unit. If a query joins to an order-items table and produces multiple rows per order, `COUNT(*)` over that join counts joined rows, not orders.

Not every screen needs an exact total. An API that only needs to know whether a next page exists can fetch `limit + 1` elements and return a `hasNext` flag, avoiding count overhead. In that case, still bound the maximum size and return only the number of elements specified by the contract.

Count and data are usually two separate SQL statements. Under concurrent writes, they may see different states depending on isolation level and runtime environment. Adding `@Transactional` alone does not guarantee two statements always use the same snapshot across all databases or configurations.

Choose the appropriate consistency requirement: a point-in-time total for display, or a consistent snapshot for stricter business needs. Test under real isolation levels instead of assuming.

## 9. Single-object details have a different shape from a list

A detail page may need:

```text
OrderDetailView
  id
  orderCode
  payableAmount
  items[]
    id
    productName
    quantity
    unitPrice
```

For a single order, a join with nested result mapping can be used. The views below are assumed to be JavaBeans with appropriate properties and collections:

```xml
<resultMap id="orderDetailMap"
           type="example.order.query.OrderDetailView"
           autoMapping="false">
  <id property="id" column="order_id"/>
  <result property="orderCode" column="order_code"/>
  <result property="payableAmount" column="payable_amount"/>

  <collection property="items"
              ofType="example.order.query.OrderItemView"
              notNullColumn="item_id">
    <id property="id" column="item_id"/>
    <result property="productName" column="product_name"/>
    <result property="quantity" column="quantity"/>
    <result property="unitPrice" column="unit_price"/>
  </collection>
</resultMap>

<select id="findOrderDetail" resultMap="orderDetailMap">
  SELECT
    o.id AS order_id,
    o.order_code,
    o.payable_amount,
    i.id AS item_id,
    i.product_name_snapshot AS product_name,
    i.quantity,
    i.unit_price
  FROM purchase_order o
  LEFT JOIN order_item i
    ON i.tenant_id = o.tenant_id
   AND i.order_id = o.id
  WHERE o.tenant_id = #{tenantId}
    AND o.id = #{orderId}
  ORDER BY i.line_no, i.id
</select>
```

`<id>` at both parent and child levels helps MyBatis deduplicate objects repeated across joined rows. `notNullColumn="item_id"` specifies that a child exists only when the line-item key is present, avoiding creating a dummy element for an order with no items.

This does not mean every immutable view can use this exact collection mapping approach unchanged. If using records or immutable constructors for nested structures, design an appropriate result-construction approach rather than assuming mutable setters or collections exist.

A join query for single-order details does not force the list view to load all items too. The two use cases can use two separate mapper methods and two result maps.

## 10. Paginate by parent before loading children

A common mistake is applying `LIMIT` directly to a one-to-many join:

```sql
SELECT ...
FROM purchase_order o
JOIN order_item i ON i.order_id = o.id
ORDER BY o.created_at DESC, o.id DESC
LIMIT 20;
```

Here the limit applies to joined result rows. If one order has 20 items, the page may contain only a single order. Worse, an order's collection can be truncated mid-way.

A clean way to return a page of orders with their items is:

1. Query the parents belonging to the page according to filters, sorting, and access rights.
2. Extract the list of IDs of the selected parents.
3. Query all required children for that ID list in a batch call.
4. Attach children to their parents by key while preserving the original page order.

The child query can use:

```xml
<select id="findItemsForOrders" resultMap="orderItemRowMap">
  SELECT
    i.id,
    i.order_id,
    i.product_name_snapshot AS product_name,
    i.quantity,
    i.unit_price
  FROM order_item i
  WHERE i.tenant_id = #{tenantId}
    AND i.order_id IN
    <foreach collection="orderIds"
             item="orderId"
             open="(" separator="," close=")">
      #{orderId}
    </foreach>
  ORDER BY i.order_id, i.line_no, i.id
</select>
```

`orderItemRowMap` must preserve `order_id` so the service can match items accurately. When the parent page is empty, the service returns immediately without calling the child query. Do not allow an empty ID list to drop the `IN` condition and inadvertently read every item of the tenant.

The tenant condition is still required on the child query. The IDs must come from the parent set authorized by design, not merely from an arbitrary list submitted by a client.

This approach typically uses two queries for data, or three if a count is needed. The query count does not grow with the number of parents like a one-child-query-per-parent pattern. For large pages or many parameters, bind-parameter limits and database/driver batching rules still need to be considered.

Another option is paginating parents in a CTE/subquery and then joining children. Choose between approaches based on clarity, optimizability, and measurements; what must be preserved is that the page limit applies to parents, not final joined rows.

## 11. Avoid N+1 by measuring actual query counts

A nested select such as "read a list of orders, then read items for each order" can produce:

```text
1 list query
+ N item queries
```

Lazy loading can defer sub-queries, but when serialization or rendering accesses all collections, the cost still hits.

Options include:

| Need | Approach to consider |
|---|---|
| List only needs summary | Do not load children |
| Page needs children for all parents | Query parents then batch-query children, or join after parent pagination |
| Single parent details | Join with nested mapping or a small number of explicit queries |
| Only a small fraction of relations are actually accessed | Consider deferred loading with verified session lifecycle and query count |

A very wide join can also repeat parent data extensively and produce large row counts. Do not assume "one query is always faster than two queries." Measure row counts, data transfer, and total cost for the shape in use.

## 12. Aggregation reads need a dedicated projection

Suppose a screen summarizes order count and total payable amount by status. There is no need to load every `OrderListRow` and sum them in Java:

```sql
SELECT
    o.status,
    COUNT(*) AS order_count,
    SUM(o.payable_amount) AS payable_total
FROM purchase_order o
WHERE o.tenant_id = #{tenantId}
GROUP BY o.status
ORDER BY o.status;
```

The result can map to:

```java
public record OrderStatusSummary(
    String status,
    Long orderCount,
    BigDecimal payableTotal
) {
}
```

Agree on the meaning of the monetary value: `payable_amount` in the example is the payable amount stored on the order, not automatically collected revenue or post-refund value. Financial/business reports require their own defined formulas and status scopes.

When joining orders to items, parent amounts can be multiplied by the number of line items. `SUM(DISTINCT payable_amount)` is not a general fix: two different orders can have the same amount and be erroneously collapsed.

The solution is usually to aggregate children to strictly one row per parent before joining, use `EXISTS` when only checking existence, or compute sums at appropriate query stages.

## 13. Use EXISTS when only an existence check is needed

If a list requires "orders that have at least one item of product X," you do not necessarily have to join items into the result set:

```sql
SELECT o.id, o.order_code, o.payable_amount
FROM purchase_order o
WHERE o.tenant_id = #{tenantId}
  AND EXISTS (
    SELECT 1
    FROM order_item i
    WHERE i.tenant_id = o.tenant_id
      AND i.order_id = o.id
      AND i.product_id = #{productId}
  )
ORDER BY o.created_at DESC, o.id DESC;
```

`EXISTS` expresses the existence condition directly and keeps the unit of one row equal to one order. It avoids having to add `DISTINCT` merely to eliminate rows multiplied by a filtering join.

Actual optimization behavior still depends on the database, data, and indexes. Write semantically sound SQL first, then inspect the query plan in a suitable environment.

## 14. Offset and keyset serve different contracts

Offset is convenient when jumping to numbered pages. However, large offsets can force the database to scan past many discarded rows, and results between calls can drift when new data arrives.

For a "load older orders" flow, keyset pagination can use the sort-key pair:

```xml
<select id="findNextOrders" resultMap="orderListRowMap">
  SELECT
    o.id,
    o.order_code,
    c.display_name AS customer_name,
    o.payable_amount,
    o.status,
    o.created_at
  FROM purchase_order o
  LEFT JOIN customer c
    ON c.tenant_id = o.tenant_id
   AND c.id = o.customer_id
  WHERE o.tenant_id = #{tenantId}
    AND (
      o.created_at &lt; #{cursorCreatedAt}
      OR (
        o.created_at = #{cursorCreatedAt}
        AND o.id &lt; #{cursorId}
      )
    )
  ORDER BY o.created_at DESC, o.id DESC
  LIMIT #{limit}
</select>
```

This example is the next-page query and assumes `created_at` is non-null. The first page uses a query without the cursor condition or a clearly tested dynamic branch.

The cursor must carry both `createdAt` and `id` and be bound to the corresponding filters and sort order. Do not take a cursor from one filter and continue on a different filter while expecting semantically valid results.

Keyset does not inherently provide an immutable snapshot across multiple requests. If an older row's sort key changes, the desired behavior still needs to be defined. Choose keys matching the use case and consistency requirements rather than treating keyset as a universal pagination solution.

## 15. Nulls and default values must have clear semantics

Some cases to decide at the query/projection layer:

| Situation | Decision to document |
|---|---|
| No matching customer | `customerName=null` or a display label in the UI layer? |
| No order items | Empty collection or null? |
| No rows for aggregation | Should `SUM` returning null be converted to 0? |
| Unrecognized status | Keep value, raise error, or use an intentional fallback status? |
| Large counts | Use a type with sufficient range, typically `Long` for counts |

`COALESCE` is helpful when the contract truly defines a missing value as 0 or another fallback. Do not use it to mask missing data that the business needs to distinguish.

With `LEFT JOIN`, `COUNT(*)` counts retained parent rows even when no child exists. If you need the actual child count, typically use `COUNT(child.id)` on a non-null child key.

These rules belong to the read data shape, so they should be tested alongside the mapper rather than letting every display site guess differently.

## 16. Fetching fewer columns alone is not enough for query efficiency

Small projections reduce data transfer and mapping overhead, but queries are still governed by filters, joins, sorting, and the dataset processed.

For order queries filtered by tenant, status, and timestamp, you might consider an index starting from columns matching the filter and sort pattern, such as an index involving:

```text
tenant_id, status, created_at, id
```

This is an analytical starting point, not a universally optimal default index. When status is not filtered, when selectivity changes, or when sorting differs, the execution plan can differ. Inspect the plan and representative data before finalizing.

Name searches using `LIKE '%...%'` also do not inherently use a regular B-tree efficiently. If that is a primary need, choose a search mechanism and index suited to the database while keeping the search contract clear.

Measure at least:

- Number of queries per use case.
- Number of rows read by the database versus rows returned.
- Database execution time and mapping/end-to-end time.
- Data transfer size, memory, and allocations when results are large.
- Effects of caching, page size, and concurrent load.

Do not rely on a query running fast on a few dozen rows to conclude the design suits production data volumes.

## 17. Keep read contracts separate from API contracts when needed

A mapper DTO may directly fit a simple API. However, you are not required to expose the raw SQL shape externally.

A transformation step from projection to response can be added when you need to:

- Format money or timestamps per UI conventions.
- Hide internal fields and limit information returned to users.
- Assemble pagination metadata.
- Keep the API stable when query strategies or column names change.

Do not copy data across every layer purely out of formality. When two types share the same purpose and stable contract, sharing them can follow project conventions. When responsibilities differ, an explicit conversion step avoids unintended coupling.

Read-only objects should also not be reused as bulk-update inputs. A projection typically lacks the data and invariants of write operations; having an `id` field does not make it a valid command.

## 18. Test by data shape and element cardinality

Mapper tests need to verify more than whether a single field is populated:

| Scenario | What to verify |
|---|---|
| One-to-many list | Each element remains one parent, without duplication |
| Two orders with identical timestamps | Sort tie-breaker orders pages deterministically |
| Parent with no children | No dummy items created, parent not dropped unexpectedly |
| Many children on one parent | Collection is complete, not truncated by joined-row LIMIT |
| Empty page | No unintended child queries executed |
| Two tenants with similar or overlapping local IDs | No cross-tenant parent/child leakage |
| Name/status filters | Count and data queries share identical filter semantics |
| Nulls and decimal currency | Correct Java types and default rules |
| Aggregation with joins | No multiplied totals or erroneous DISTINCT |
| Next page | Cursor uses the exact key pair and filters |
| Sufficiently large dataset | No N+1 or payload exceeding the required shape |

Test data should include at least one parent with more children than the test page size to expose join-level pagination bugs. For counts and monetary totals, include multiple parents with identical amounts to catch broken `SUM(DISTINCT ...)` workarounds.

When querying parents then children, verify parent ordering after assembly. `IN (...)` does not guarantee the database returns rows in the order of the passed IDs; preserve the original parent list order and attach children by key.

## 19. Signs a read query design needs adjustment

| Symptom | Adjustment direction |
|---|---|
| Screen uses only a few fields yet loads an entire object tree | Create a small projection for the screen |
| DTO has dozens of fields that are always null per API | Split by need groups with distinct contracts |
| Query count grows with list size | Check nested selects and replace with batch queries or a different shape |
| Page parent count fluctuates | Check for LIMIT on a one-to-many join |
| Count and data disagree due to differing filters | Unify condition semantics and verify joins/authorization scope |
| Monetary totals look abnormally high | Check for row multiplication caused by joins |
| Changing a customer's name alters historical reports | Clarify current data versus snapshot data |
| One mapper serves every screen via dozens of flags | Split use cases or projections when contracts clearly diverge |
| Arbitrary filter/sort inputs yield hard-to-control SQL | Narrow supported choices and bind values properly |

You do not need to rewrite the entire data access layer at once. Start with a use case whose cost or contract is hard to reason about, create a dedicated projection and mapper, and compare behavior before switching callers.

## 20. Guiding principles

Start from the unit of a single element and the data the caller needs, then select the corresponding projection, SQL, and mapping. Lists, details, aggregations, and exports can use different shapes even when reading the same tables.

Keep authorization scope, nullability, ordering, and pagination inside the read contract. Load relationships only when the use case needs them; when paginating, paginate parents first and verify actual query counts. MyBatis shines when SQL and Java objects work together to express a concrete read need that can be verified against data and execution plans.