# Comparing JOIN, Nested Select, and Batch Loading by Key Set

When a screen needs a list of orders together with their line items, MyBatis can load the data using a `JOIN` query, using nested selects per order, or using one query for parents followed by one or more queries for children by key set. All three can return the same Java structure, yet database round trips, data volume transferred, and mapping costs differ substantially.

No single option is fastest for every relationship. `JOIN` minimizes query count but can multiply rows; nested selects are easy to express but risk N+1; batch loading keeps parent and child data separate but requires assembling results and considering consistency across statements.

This lesson uses the `orders` and `order_item` relationship to compare all three approaches, show how to map them in MyBatis, and choose based on real data characteristics.

## 1. Define the Exact Problem Before Choosing a Loading Strategy

Suppose a page needs:

```text
OrderView
  id
  code
  createdAt
  items: List<OrderItemView>
```

Each line item has `id`, `orderId`, `sku`, and `quantity`. The example classes are JavaBeans with appropriate properties and getters/setters; `items` is initialized as a mutable list.

The application fetches data for a single tenant per call. Every child query must preserve the corresponding tenant filter; never drop authorization predicates merely because you already have a list of order IDs.

Key quantities to know:

| Symbol | Meaning |
| --- | --- |
| `P` | Number of parent orders on the page |
| `c_i` | Number of line items on the `i`-th order |
| `C` | Total line items across the orders on the page |
| `B` | Maximum parent keys per batched child query |
| `L` | Representative latency of one sequential query round trip |

You also need to know whether the screen actually uses all of `items`. If the screen only needs the total item count or total amount, a projection/aggregate may fit better than all three full-child loading approaches.

## 2. Approach 1: JOIN and Nested Result Mapping

### 2.1. SQL Returns One Row per Parent-Child Combination

For example:

```sql
SELECT o.id AS order_id,
       o.code AS order_code,
       o.created_at AS order_created_at,
       i.id AS item_id,
       i.sku AS item_sku,
       i.quantity AS item_quantity
FROM orders o
LEFT JOIN order_item i
       ON i.tenant_id = o.tenant_id
      AND i.order_id = o.id
WHERE o.tenant_id = ?
ORDER BY o.created_at DESC, o.id DESC, i.id ASC
```

An order with 8 items appears across 8 physical rows. Order columns are repeated even though the final Java result has only one `OrderView`.

`LEFT JOIN` preserves orders with zero items. Using `INNER JOIN` drops those orders if no matching child rows exist, so the two queries are not business-equivalent.

### 2.2. MyBatis Collapses Multiple Rows Into an Object Structure

```xml
<resultMap id="orderJoinMap"
           type="com.example.order.OrderView"
           autoMapping="false">
  <id property="id" column="order_id"/>
  <result property="code" column="order_code"/>
  <result property="createdAt" column="order_created_at"/>

  <collection property="items"
              ofType="com.example.order.OrderItemView"
              notNullColumn="item_id">
    <id property="id" column="item_id"/>
    <result property="sku" column="item_sku"/>
    <result property="quantity" column="item_quantity"/>
  </collection>
</resultMap>
```

`<id>` on parent and child helps MyBatis recognize object identity when merging results. For composite keys, declare all relevant identifying components; do not use a non-unique property as an ID merely because it is in the SELECT list.

`notNullColumn="item_id"` prevents creating a dummy item from the null columns of a `LEFT JOIN`. Distinct aliases for parent and child prevent `id` or `code` columns from being confused.

Assembling the right Java objects does not eliminate the cost of the physical rows processed by the database and JDBC. MyBatis may return 50 orders while the driver had to read hundreds or thousands of JOIN rows.

### 2.3. Paginate Parents Before Joining Collections

The following query paginates joined rows, not orders:

```sql
SELECT ...
FROM orders o
LEFT JOIN order_item i ON ...
ORDER BY o.created_at DESC, o.id DESC, i.id
LIMIT 50
```

If the first order has many items, 50 rows may contain only a few orders, and the last order's collection can even be truncated. MyBatis result grouping cannot recover items that the database never returned.

A clear alternative is selecting the parent page first, then joining children. PostgreSQL example:

```xml
<select id="findPageWithItems" resultMap="orderJoinMap">
  WITH page_orders AS (
    SELECT tenant_id, id, code, created_at
    FROM orders
    WHERE tenant_id = #{tenantId}
    ORDER BY created_at DESC, id DESC
    LIMIT #{limit}
  )
  SELECT p.id AS order_id,
         p.code AS order_code,
         p.created_at AS order_created_at,
         i.id AS item_id,
         i.sku AS item_sku,
         i.quantity AS item_quantity
  FROM page_orders p
  LEFT JOIN order_item i
         ON i.tenant_id = p.tenant_id
        AND i.order_id = p.id
  ORDER BY p.created_at DESC, p.id DESC, i.id ASC
</select>
```

Pagination syntax and how the optimizer handles CTEs depend on the database engine. What must be preserved is bounding the parent set before expanding collections, while keeping ordering deterministic via a secondary key like `id`.

If using a pagination plugin, inspect the final SQL generated by the plugin. Do not assume a plugin automatically understands that the limit must apply to the parent object of a nested result map.

## 3. Approach 2: Nested Select per Parent

Nested select tells MyBatis to invoke another statement to fetch a property or collection for each object.

### 3.1. Declaring resultMap and Child Query

```xml
<resultMap id="orderNestedMap"
           type="com.example.order.OrderView"
           autoMapping="false">
  <id property="id" column="order_id"/>
  <result property="code" column="order_code"/>
  <result property="createdAt" column="order_created_at"/>

  <collection property="items"
              column="{tenantId=order_tenant_id,orderId=order_id}"
              select="findItemsByOrderId"
              fetchType="lazy"/>
</resultMap>

<resultMap id="itemMap"
           type="com.example.order.OrderItemView"
           autoMapping="false">
  <id property="id" column="id"/>
  <result property="orderId" column="order_id"/>
  <result property="sku" column="sku"/>
  <result property="quantity" column="quantity"/>
</resultMap>

<select id="findPageNested" resultMap="orderNestedMap">
  SELECT tenant_id AS order_tenant_id,
         id AS order_id,
         code AS order_code,
         created_at AS order_created_at
  FROM orders
  WHERE tenant_id = #{tenantId}
  ORDER BY created_at DESC, id DESC
  LIMIT #{limit}
</select>

<select id="findItemsByOrderId" resultMap="itemMap">
  SELECT id, order_id, sku, quantity
  FROM order_item
  WHERE tenant_id = #{tenantId}
    AND order_id = #{orderId}
  ORDER BY id
</select>
```

Because these elements reside in the same Mapper XML, the child statement name can be resolved within that namespace. If referencing a statement in another Mapper, use the full statement ID.

The syntax `column="{tenantId=...,orderId=...}"` passes parent column values as parameters to the child query. The example omits a scalar `parameterType` on the child statement because it requires a structure carrying two values.

### 3.2. Lazy Loading May Only Defer When N+1 Happens

With eager loading, a page of `P` parents typically needs:

```text
1 parent query + P child queries
```

With lazy loading, child queries fire when the property is accessed. If items are only read on two orders, there may be only two child fetches. However, if a serializer calls getters on every order to produce JSON, it can still trigger all `P` child queries.

Accesses via debuggers, logging, or configured lazy-loading trigger methods also require attention. Measure the entire flow that consumes the result, not just when the initial Mapper method returns.

Lazy behavior also depends on proxies and the application's session model. Deferred loading can occur past the original transaction boundary, run in a different context, or fail depending on the environment. Do not rely on post-session loading to guarantee response consistency.

### 3.3. Caching Can Reduce Query Count, Not the N+1 Structure

For many-to-one relationships, multiple parents can point to the same customer. Nested selects with identical statement, SQL, and parameters can be reused by local cache within an appropriate session scope.

Thus, actual query count may depend on distinct child query keys rather than always equaling parent count. For collections keyed by distinct order IDs, reuse opportunities are typically lower.

Do not take a warm-cache measurement as proof that nested selects cause no issues. Measure under representative conditions when cache is unavailable and using the application's real session lifecycle.

## 4. Approach 3: Fetch Parents Then Fetch Children by Key Set

This approach is often called batch fetching or loading relationships in batches:

```text
Query 1: fetch order page
          |
          v
Order id set: [10, 11, 12, ...]
          |
          v
Query 2: fetch items WHERE order_id IN (...)
          |
          v
Group items by order_id and attach to each order
```

If the key set is large, split it into multiple child queries of bounded size.

This is not `ExecutorType.BATCH`. MyBatis's batch executor is primarily for grouping write operations via JDBC batching; it does not automatically merge multiple nested selects into an `IN` query.

### 4.1. Parent Page Query

```xml
<resultMap id="orderPageMap"
           type="com.example.order.OrderView"
           autoMapping="false">
  <id property="id" column="id"/>
  <result property="code" column="code"/>
  <result property="createdAt" column="created_at"/>
</resultMap>

<select id="findOrderPage" resultMap="orderPageMap">
  SELECT id, code, created_at
  FROM orders
  WHERE tenant_id = #{tenantId}
  ORDER BY created_at DESC, id DESC
  LIMIT #{limit}
</select>
```

### 4.2. Batched Child Query

Reusing `itemMap` from above:

```xml
<select id="findItemsByOrderIds" resultMap="itemMap">
  SELECT id, order_id, sku, quantity
  FROM order_item
  WHERE tenant_id = #{tenantId}
  <choose>
    <when test="orderIds != null and orderIds.size() > 0">
      AND order_id IN
      <foreach collection="orderIds"
               item="orderId"
               open="(" separator="," close=")">
        #{orderId}
      </foreach>
    </when>
    <otherwise>
      AND 1 = 0
    </otherwise>
  </choose>
  ORDER BY order_id, id
</select>
```

The empty-list branch ensures it does not accidentally fetch all items of the tenant. Calling code should still short-circuit when there are no parents to avoid an unnecessary query.

Corresponding interface:

```java
List<OrderView> findOrderPage(
    @Param("tenantId") long tenantId,
    @Param("limit") int limit
);

List<OrderItemView> findItemsByOrderIds(
    @Param("tenantId") long tenantId,
    @Param("orderIds") List<Long> orderIds
);
```

### 4.3. Assembling Results in Java

```java
List<OrderView> orders = mapper.findOrderPage(tenantId, limit);
if (orders.isEmpty()) {
    return orders;
}

Map<Long, OrderView> byId = new LinkedHashMap<>();
for (OrderView order : orders) {
    order.setItems(new ArrayList<>());
    byId.put(order.getId(), order);
}

List<Long> orderIds = new ArrayList<>(byId.keySet());
int chunkSize = 200; // Illustrative value; tune for the environment.

for (int start = 0; start < orderIds.size(); start += chunkSize) {
    int end = Math.min(start + chunkSize, orderIds.size());
    List<Long> chunk = orderIds.subList(start, end);

    List<OrderItemView> items =
        mapper.findItemsByOrderIds(tenantId, chunk);

    for (OrderItemView item : items) {
        OrderView owner = byId.get(item.getOrderId());
        if (owner == null) {
            throw new IllegalStateException(
                "Received an item outside the selected order page"
            );
        }
        owner.getItems().add(item);
    }
}

return orders;
```

This snippet lives inside a service method returning `List<OrderView>`; the collection types are from `java.util`. It preserves parent order from the page query and child order from SQL, while leaving an empty list for orders without items.

A `Long`-keyed map works because one invocation covers a single tenant and order IDs are unique within that set. If assembling across multiple tenants or using composite business keys, the Java map key must also capture the full identifier.

You do not need to scan the entire parent list for every item. Using a lookup map makes the assembly step roughly linear in `P + C`, rather than nested loops that can scale as `P × C`.

## 5. Comparing Query Count and Data Transferred

For a single collection, excluding pagination count queries and cache hits:

| Approach | Typical Query Count | Rows Returned at JDBC Layer |
| --- | --- | --- |
| JOIN | `1` | `Σ max(1, c_i)` with `LEFT JOIN` |
| Nested select using all collections | `1 + P` | `P + C` across multiple result sets |
| Batch loading | `1 + ceil(P / B)` when `P > 0` | `P + C` across result sets |

When there are no parents, batch loading needs only the parent query. If lazy loading accesses only a few collections or cache hits occur, nested select may emit fewer queries than the full-use formula.

### Example: 50 Orders, 8 Items Each

Assuming every collection is used and one batch fits all 50 keys:

| Approach | Queries | JDBC Rows | Estimated Latency Portion if Each Sequential Query Takes 8 ms |
| --- | --- | --- | --- |
| JOIN | 1 | 400 | About 8 ms |
| Nested select | 51 | 450 | About 408 ms |
| Batch loading | 2 | 450 | About 16 ms |

This is a simple model to illustrate round-trip impact, not a benchmark or total time prediction. It omits database execution, multi-batch fetching, network, parse/prepare, caching, and mapping.

JOIN has fewer total rows than the sum of parent and child sets in the example, yet each row repeats parent columns. If parent rows are wide or contain large values, total bytes transferred can exceed the split-query option.

If `W_p` is parent width and `W_c` is child width, for data where most parents have children, you can estimate:

```text
JOIN:          approximately C × (W_p + W_c)
Split queries: approximately P × W_p + C × W_c
```

This is a payload estimate for comparison, excluding protocol overhead. It illustrates why counting only queries or only rows is not enough.

## 6. Joining Multiple Collections Multiplies Rows by Their Product

Suppose an order has:

```text
8 items
3 payments
```

Joining both independent collections can produce 24 rows for a single order:

```text
item 1 × payment 1
item 1 × payment 2
item 1 × payment 3
...
item 8 × payment 3
```

With `LEFT JOIN`s, rows per parent can approach:

```text
max(1, item count) × max(1, payment count)
```

MyBatis can still assemble the collections correctly when identifiers and mappings are right, yet the database still must process and JDBC still must read that combined result set.

In this case, fetching the parent page and then batch-loading each collection usually avoids the row-multiplication product:

```text
1 parent query
+ batches fetching items
+ batches fetching payments
```

Do not use `DISTINCT` as a general cure. If child columns differ, the joined rows remain distinct; dropping columns just so `DISTINCT` reduces rows can discard necessary data or identifiers.

## 7. Consistency Between One and Multiple Statements

A JOIN reads data within a single statement. On database engines with statement-level snapshots, components of the result are read within that statement's context.

Fetching parents then fetching children across multiple statements opens a window where data can change:

```text
T1: fetch order list
T2: another transaction inserts or deletes an item
T3: fetch items for the selected orders
```

The result may not represent a single point-in-time snapshot at T1. Lazy nested selects widen this window until the property is accessed.

Placing the queries inside one transaction helps manage the connection and read boundary, yet `@Transactional(readOnly=true)` does not automatically guarantee that all statements see the same snapshot. That depends on isolation level and the database engine. For example, under `READ COMMITTED` with statement-level snapshots, two SELECTs in the same transaction can still see different data.

If the business requires a consistent snapshot across queries, choose an isolation/snapshot level supported by the database and test that requirement. Also weigh transaction hold time, resources, and concurrency impact.

In MyBatis Spring, the transaction manager must manage the exact datasource used by the Mappers. A service-level annotation does not combine independent factories/datasources into one atomic transaction.

## 8. Choosing Batch Size Around Real Constraints

An overly large `IN` list can hit:

- Database/driver limits on bind parameters or expressions.
- Excessively large SQL text and network packets.
- Increased parse or planning cost.
- Selectivity and plans differing from smaller key sets.
- One batch returning too many items, spiking memory and response time.

There is no universal batch size across all databases. `200` in the example is only an illustrative configuration point. Account for fixed parameters like tenant ID, composite key parts, and limits of the target environment.

If very large key sets must be processed, consider database-appropriate mechanisms such as temporary tables, table-valued parameters, or supported array parameters, then measure and compare. Those approaches require matching SQL and TypeHandlers rather than just changing a number in `<foreach>`.

Capping the parent count does not automatically cap child count. A page of 50 orders can still include one order with hundreds of thousands of items. When collection sizes have no reasonable bound, endpoint/projection redesign or separate child pagination may be needed more than switching JOIN to IN.

## 9. Indexes and Projections Affect All Three Approaches

All loading options require suitable access paths:

```text
Parent page query:
    filter tenant, sort by created_at and id

Child query:
    filter tenant and order_id, typically sort by id
```

Indexes with prefixes matching filter conditions and sort requirements are candidates to evaluate via execution plans. Do not create indexes purely from column names in an article; also consider data distribution, column order, other queries, and write costs.

Select only columns needed for the response. A `JOIN` dragging along an unused large text column can be very expensive on bandwidth; batched queries with tight projections can perform better despite extra round trips.

Conversely, a well-indexed JOIN returning a few narrow columns can be faster than splitting queries and assembling objects. Measure on representative data instead of inferring outcomes solely from SQL style.

## 10. When Does Each Approach Usually Fit?

| Scenario | Starting Point to Evaluate | Reason |
| --- | --- | --- |
| Many-to-one or one-to-one, needed immediately | JOIN | Typically does not multiply rows like independent collections |
| One small collection, few parents, narrow payload | JOIN or batch loading | Balances round trips against repeated parent data |
| Multiple independent collections | Batch load each collection | Avoids row-multiplication product |
| Large parent list where all collections are used | Batch loading | Cuts many round trips compared to N+1 |
| Relation accessed only occasionally on one object | Controlled lazy nested select | Can avoid loading unused data |
| API always serializes the entire collection | Avoid relying on lazy as an optimization | Getters can trigger all child queries anyway |
| Requires single-statement consistent read and small result set | JOIN fits | Avoids gaps between multiple reads |
| Very large collections | Projection or child pagination | Should not always load everything under any approach |

You can mix them: JOIN a small many-to-one customer relation while batch-loading items and payments. You do not have to pick one strategy for the entire object graph.

## 11. Test Data Correctness Before Measuring Speed

The three approaches are only valid alternatives if they preserve the same result contract:

- Same parent count and pagination order.
- No items lost at the end of a JOIN page.
- Orders without children remain present if business rules require.
- No dummy items from null `LEFT JOIN` columns.
- No duplicated children in collections due to wrong identity declarations.
- Same tenant and authorization predicates across all queries.
- Deterministic child ordering if required by the API.
- Consistent policy when data changes between statements.

Test data should include orders with zero items, one item, many items, identical attribute values with different IDs, and a skewed case with a very large child count.

For multi-collection JOINs, assert element counts per collection by ID rather than glancing at JSON that “looks right”. A response with duplicated data may benchmark faster or slower in ways that are no longer business-equivalent.

## 12. Measure Performance in the Actual Usage Flow

For each option, record:

| Metric | Meaning |
| --- | --- |
| Actual statements executed | Detects N+1 and lazy-load queries |
| Database time and plan | Scan, join, sort cost and estimated/actual rows |
| JDBC rows and bytes transferred | Reveals row multiplication, wide projections |
| Mapper/service time | Object assembly, handlers, and Java logic cost |
| Memory, allocations, and GC | Impact of large results or temporary objects |
| Connection acquisition time | Avoid blaming SQL when the pool is congested |
| Percentile latency | Shows slow tail from high-child orders or large tenants |

If the response is serialized, the measurement must include when the serializer accesses collections. Measuring `findPageNested()` alone and stopping before touching `items` makes lazy loading look fast while failing to reflect API latency.

Keep cache state, connection counts, concurrent load, data, and network latency equivalent. Running against a database on localhost can hide round-trip penalties that only show up in deployed environments.

Measure both typical pages and pages with unusual child counts. Averages are insufficient when a small set of orders generates most JOIN rows or response size.

## 13. Practical Selection Workflow

1. Finalize what data actually needs to be returned, including parent pagination and collection policy.
2. Estimate parent count, child count, and column widths from representative data.
3. Write a simple version preserving the contract—typically JOIN for small relations or batch loading for multiple collections.
4. Verify resultMaps, identifiers, nulls, and authorization via data tests.
5. Count queries across the full flow, including lazy loading and serialization.
6. Measure database, network, and mapping separately enough to pinpoint the main cost.
7. Adjust projections, indexes, or batch sizes based on evidence.
8. Re-check concurrency and consistency before choosing the final option.

JOIN optimizes statement count, nested select optimizes expressiveness and on-demand loading, and batch loading typically balances round trips against avoiding duplicated parent data. The right choice is the one that preserves business data correctness and reduces the measured cost in the real usage flow.