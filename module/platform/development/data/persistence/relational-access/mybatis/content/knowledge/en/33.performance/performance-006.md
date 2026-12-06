# Controlling N+1, Network Round Trips, and Result Size

A small page of data can trigger dozens of queries if each object loads its own associations. Conversely, folding every relation into a single SQL query can sharply increase row counts and duplicated data. Optimizing data access with MyBatis requires controlling query count, network work, and result size simultaneously.

This lesson belongs to the **Performance** chapter of the **MYBATIS** module. The goal is to spot N+1 from actual SQL, choose between JOINs and batched queries, preserve accurate pagination, and verify that a fix lowers total request cost rather than only reducing a single counter.

## 1. N+1 Is a Data-Access Pattern

Example of an API fetching 50 orders:

```text
1 query fetching the order list
50 queries fetching the customer for each order
```

If each order also loads its own line items separately, the total can become:

```text
1 order query
50 customer queries
50 line-item queries
```

`N` is the number of items or relations loaded along a processing path, not necessarily equal to the page size. If many orders share a customer and local cache reuses the query, actual JDBC executions may be fewer than getter accesses.

What matters is recognizing the pattern: data-access operations grow with the number of objects in a way that could be batched, rather than counting the exact `1 + N` formula in every case.

N+1 can come from:

- Nested selects in `association` or `collection`.
- Service code calling mappers inside a loop.
- Lazy loading when mapped objects are converted into DTOs.
- Serializers or logging code accessing associations.
- A custom TypeHandler or helper performing unexpected extra data access.

It is an issue of the full request execution path, not just one XML file.

## 2. Three Quantities to Separate

| Quantity | Meaning | Example Cause of Increase |
| --- | --- | --- |
| SQL executions | Statements actually sent for execution | Calling a mapper inside a loop |
| Network round trips | Exchanges between client/driver and server | Prepare, execute, multi-batch fetch, commit |
| Result size | Rows, columns, and data transferred/read | Collection JOINs, SELECTing many wide columns |

One SQL statement does not always correspond to one network round trip. The driver may need to prepare or fetch in multiple batches. Batching can reduce some exchanges, yet it does not turn every operation into a single packet.

Likewise, dropping from 51 SQL statements to 1 SQL statement does not guarantee less total data. A wide JOIN may return thousands of repeated rows for MyBatis to collapse into 50 objects.

You can use a qualitative model:

```text
Data-access cost
  is driven by exchange latency,
  database work,
  data volume transferred,
  fetching, and Java mapping.
```

Components can interleave; do not sum nested timers as if they were independent. The model helps choose measurements, not serve as an exact formula computed from query count.

## 3. Identifying N+1 With Evidence

For a request with a correlation ID, collect:

- Statement IDs and occurrence counts.
- Actual JDBC execution counts if observation tooling allows.
- Query timing relative to when the service returns and serializes.
- Input page size, root object count, and child relation count.
- Row counts and returned data volume if measurable appropriately.

Illustrative example:

```text
OrderMapper.findPage             1 time
CustomerMapper.findById         50 times
OrderLineMapper.findByOrderId   50 times
```

When increasing page size from 10 to 50 causes child statements to scale accordingly, that is strong evidence of an N+1 pattern.

However, mapper call count does not necessarily equal SQL execution count due to caching. Name metrics accurately for the observation point. If you only check `List.size()`, you also do not know how many JOIN rows JDBC actually read.

Do not inspect individual queries in logs and conclude “each query is only a few milliseconds”. Many small operations still accumulate network latency, binding cost, statement handling, fetching, and mapping.

## 4. How Nested Selects in MyBatis Produce N+1

For example:

```xml
<resultMap id="orderWithCustomer" type="com.example.order.Order">
  <id property="id" column="id"/>
  <result property="customerId" column="customer_id"/>
  <association property="customer"
               column="customer_id"
               select="com.example.customer.CustomerMapper.findById"
               fetchType="lazy"/>
</resultMap>
```

MyBatis can defer the nested select until the association is used. If the API needs the customer for every order, the queries may still end up running for each customer that needs loading.

Switching from eager to lazy can reduce queries when the association genuinely goes unused. If the serializer reads every association, lazy mainly shifts when SQL runs and can push queries outside the region you are measuring.

Conversely, switching every association to eager does not automatically merge nested selects into one SQL query. `fetchType` picks loading timing under the mapping mechanism; it is not an optimizer that automatically rewrites nested selects into JOINs.

To reduce N+1, you must change the data-fetching strategy or the scope of data requested.

## 5. When Is a JOIN Appropriate?

A many-to-one relationship backed by an appropriate key is often easy to JOIN without multiplying root rows:

```sql
SELECT o.id AS order_id,
       o.created_at,
       c.id AS customer_id,
       c.display_name AS customer_name
FROM purchase_order o
LEFT JOIN customer c
  ON c.id = o.customer_id
 AND c.tenant_id = o.tenant_id
WHERE o.tenant_id = ?
ORDER BY o.created_at DESC, o.id DESC
LIMIT ?
```

PostgreSQL example, assuming an order matches at most one customer under the JOIN predicate and the schema enforces corresponding uniqueness. The tenant condition must align with the application's data authorization model.

A JOIN can make sense when:

- The use case always needs the related data.
- Cardinality does not significantly increase row counts.
- Only needed columns are selected.
- The JOIN predicate has suitable indexes and an appropriate plan.

If an omitted JOIN condition lets one order match multiple customers, the query multiplies rows and can even break pagination. Do not assume cardinality from Java relation names alone.

## 6. Joining Multiple Collections Can Multiply Rows

Suppose each order has 4 line items and 3 events. Joining both collections simultaneously can produce:

```text
4 line items × 3 events = 12 rows per order
```

For 50 orders with the example distribution:

```text
JOIN two collections: 50 × 4 × 3 = 600 rows
```

If split into set-based queries:

```text
50 order rows + 200 line-item rows + 150 event rows = 400 rows
```

This illustrates row counts, not a guarantee that splitting is always faster. Three queries add overhead and require reviewing transactional consistency. Yet they can avoid repeating order, line-item, and event columns across the Cartesian product of two collections.

MyBatis can use `resultMap` to collapse repeated rows into an object graph. Grouping does not erase the data already sent over the network, nor is it free in CPU/memory.

With JOIN mapping, declare appropriate `<id>` elements on root and child objects so MyBatis identifies instances. Column aliases must be unambiguous so one table's `id` is not confused with another's. For LEFT JOINs, handle absent child objects through appropriate mapping; do not instantiate empty child objects due to colliding column names or misconfigured mappings.

## 7. Paginate the Root Before Loading Collections

A common trap:

```sql
SELECT o.id, l.id, l.product_name
FROM purchase_order o
LEFT JOIN order_line l ON l.order_id = o.id
ORDER BY o.id
LIMIT 20
```

`LIMIT 20` applies to SQL rows, not “20 complete order objects”. The result may contain only a few orders with the last order's collection cut off.

Design directions to evaluate:

1. Fetch the page of orders first, then fetch collections for the page's set of IDs.
2. Use a subquery/CTE to get the paginated order set before joining relations, using SQL appropriate for the database.
3. Return only the projection needed for the list, loading details in a separate use case.

Default `RowBounds` in MyBatis does not automatically mean the database executes `LIMIT/OFFSET`. Do not infer server-side pagination from parameter names; inspect the actual SQL and plugins used by the project.

A root page requires stable ordering, such as `created_at DESC, id DESC` with a tie-breaker key when timestamps match. Subsequent batch queries for relations must not inadvertently alter the root page's order.

## 8. Batched Queries: Turning Many Lookups Into Set Queries

A commonly fitting strategy for an order page:

```text
1. Fetch the order page.
2. Fetch distinct customers referenced by the page.
3. Fetch line items for orders on the page.
4. Assemble into DTOs in Java.
```

Illustrative mapper:

```java
List<OrderRow> findPage(
    @Param("tenantId") long tenantId,
    @Param("limit") int limit
);

List<CustomerRow> findCustomersByIds(
    @Param("tenantId") long tenantId,
    @Param("ids") List<Long> ids
);

List<OrderLineRow> findLinesByOrderIds(
    @Param("tenantId") long tenantId,
    @Param("orderIds") List<Long> orderIds
);
```

SQL to fetch customers:

```xml
<select id="findCustomersByIds" resultMap="customerRowResult">
  SELECT id, display_name
  FROM customer
  WHERE tenant_id = #{tenantId}
    AND id IN
    <foreach collection="ids" item="id"
             open="(" separator="," close=")">
      #{id}
    </foreach>
</select>
```

SQL to fetch line items:

```xml
<select id="findLinesByOrderIds" resultMap="orderLineRowResult">
  SELECT id, order_id, product_name, quantity
  FROM order_line
  WHERE tenant_id = #{tenantId}
    AND order_id IN
    <foreach collection="orderIds" item="orderId"
             open="(" separator="," close=")">
      #{orderId}
    </foreach>
  ORDER BY order_id, id
</select>
```

The result maps are assumed to map into row DTOs without lazy relations. Both set-based methods are called only when the collection is non-empty. If a mapper is reused across callers, protect the empty-collection contract in the service or XML per the chosen semantics; never generate `IN` with an empty list.

Use `#{...}` for elements. Do not concatenate IDs with `${...}` to build the list, as that both breaks binding contracts and opens SQL injection risks.

## 9. Assembling Data in Java Without Calling Mappers per Item

Java 17 example, assuming the page size is bounded so lists do not exceed database/driver parameter limits:

```java
@Transactional(readOnly = true)
public List<OrderPageDto> findOrderPage(long tenantId, int limit) {
    validatePageLimit(limit);
    List<OrderRow> orders = orderMapper.findPage(tenantId, limit);
    if (orders.isEmpty()) {
        return List.of();
    }

    List<Long> orderIds = orders.stream()
        .map(OrderRow::getId)
        .toList();

    List<Long> customerIds = orders.stream()
        .map(OrderRow::getCustomerId)
        .filter(Objects::nonNull)
        .distinct()
        .toList();

    Map<Long, CustomerRow> customers = customerIds.isEmpty()
        ? Map.of()
        : customerMapper.findCustomersByIds(tenantId, customerIds)
            .stream()
            .collect(Collectors.toMap(CustomerRow::getId, c -> c));

    Map<Long, List<OrderLineRow>> linesByOrder =
        orderLineMapper.findLinesByOrderIds(tenantId, orderIds)
            .stream()
            .collect(Collectors.groupingBy(OrderLineRow::getOrderId));

    List<OrderPageDto> result = new ArrayList<>(orders.size());
    for (OrderRow order : orders) {
        List<OrderLineRow> lines = linesByOrder.getOrDefault(
            order.getId(), List.of()
        );
        result.add(new OrderPageDto(
            order,
            customers.get(order.getCustomerId()),
            List.copyOf(lines)
        ));
    }
    return result;
}
```

Illustrative DTO:

```java
public record OrderPageDto(
    OrderRow order,
    CustomerRow customer,
    List<OrderLineRow> lines
) {
}
```

The example uses collection types from `java.util`, `Collectors` from `java.util.stream`, and Spring's transaction annotation. The mappers, row DTOs, and `validatePageLimit` are application-provided components.

Points to note:

- `customerIds` are deduplicated before querying.
- Results are constructed in `orders` order, not arbitrary map or `IN` order.
- There are no mapper calls inside the DTO assembly loop.
- A missing customer is represented as null in the example; the application must define whether that is allowed or a data error.
- Identities are joined by ID within one fixed tenant. If a batch aggregates across tenants, the join key must reflect full identity and authorization boundaries.
- Row DTOs hold no lazy proxies, so serialization cannot emit unexpected queries.

## 10. Chunking IN Lists When Needed

Batching all IDs into one query does not mean the list can grow arbitrarily large. Databases and drivers have limits on bind parameters, SQL string length, or planning/execution cost.

Let:

- `P`: orders on the page.
- `U`: distinct customers to fetch.
- `Bc`: customer ID chunk size.
- `Bl`: order ID chunk size when loading line items.

The query count for the strategy above, excluding count or auxiliary queries, can be:

```text
1 + ceil(U / Bc) + ceil(P / Bl)
```

When `U = 0`, the customer query term is 0 under the contract that avoids querying empty lists.

Choose chunk sizes based on actual limits and measurements, rather than copying a single number across all database engines. Each chunk must still include the tenant filter and the same filter contract.

Other options such as temporary tables, array parameters, or database set-passing mechanisms may suit large sets. They carry their own costs and TypeHandler/configuration requirements, so analyze them as a distinct design rather than just bumping `<foreach>` size.

## 11. Consistency When Splitting Queries

A JOIN and multiple consecutive queries do not always see the same view of data if updates happen between reads. Transactions help organize access scope, yet the exact snapshot still depends on isolation level and the database.

For example:

1. First query fetches the order page.
2. Another transaction inserts or deletes line items.
3. Second query reads the collection.

The result may fit a “near-current read” contract, yet fail a consistent-snapshot requirement. Do not assume `@Transactional(readOnly = true)` always establishes the same snapshot across all SELECTs in every database.

Choose an appropriate consistency level, keep transaction duration reasonable, and test concurrent update scenarios if the use case depends on it.

Additionally, batched queries must repeat all data predicates: tenant, soft-delete status, or relevant permission scopes. Eliminating N+1 must never widen data visibility.

## 12. Cache Can Assist, Not Replace a Loading Strategy

Session-local cache can cut repeated lookups for the exact same statement and parameters. Second-level or application caches can reduce load for shared data under the right conditions.

However:

- Data with many distinct IDs still triggers many lookups on cache misses.
- Effectiveness varies between cold and warm caches.
- Invalidation and data freshness must be designed.
- Memory and object graph size still carry costs.
- Caching does not fix a JOIN query that returns excess data.

Do not evaluate an N+1 fix solely from a warm-cache run. Know behavior across the critical states of the workload.

A cache hit also does not mean every remaining cost is zero: cache lookup, copying or deserializing data, and graph processing may still take time.

## 13. Reduce Data Read and Data Returned

Once query counts are sensible, inspect data volume:

- Replace `SELECT *` with the columns the use case needs.
- Split large text/binary columns out of list screens if unused.
- Return counts or aggregated data when the UI does not need full collections.
- Bound page sizes and collection sizes per the API contract.
- Use a separate detail query for large relations when UX permits.
- Avoid loading a large graph only to discard most of it when building DTOs.

For example, an order page displaying only item counts can use an appropriate aggregate result rather than loading all line items. Still inspect the plan and batch aggregation; firing one COUNT query per order just creates a new N+1 shape.

For large exports, cursors can reduce heap materialization in Java, yet they do not automatically cut rows read, bandwidth, or nested queries. Fetch size is likewise a driver setting to verify, not a business limit on result counts.

## 14. Verify Under the Same Workload

Compare before and after on identical inputs, data, and representative load:

| Metric Group | What to Inspect |
| --- | --- |
| Queries | Execution count, repeated statements, late queries |
| Network/data | Row count, row width, fetches, and response size |
| Database | Plans, CPU/I/O, locks/waits, and intermediate rows |
| Java | Read/mapping duration, allocations, GC, and DTO creation |
| Request | p50/p95, throughput, error rate |
| Correctness | Complete relations, page order, tenant scope, and snapshot per contract |

Cover empty pages, single-item pages, full pages, multiple orders sharing a customer, orders without line items, and large collections. For multi-collection JOINs, use data with multiple elements on both sides to catch row multiplication.

Tests checking only query count can miss missing data or truncated collections. Tests checking data on only one order can miss N+1. Combine data correctness with access-pattern verification.

You also do not need to enforce a rigid query count across every use case if counting, authorization, or chunking introduces valid variations. Verify the budget and scaling behavior appropriate to the design.

## 15. Practical Strategy Selection

| Need Shape | Starting Point to Evaluate |
| --- | --- |
| List needing small many-to-one relations | JOIN/projection with clear cardinality |
| Root page with one or more collections | Paginate root then batch-query collections |
| Relation rarely used | Controlled lazy loading or detail endpoint |
| Only a few aggregate values needed | Set-based aggregate query |
| Large ID list | Chunking or database set-passing mechanisms |
| Large dataset export | Bounded-resource streaming with tight projection |

The goal is not forcing every API down to a single query. The goal is using a reasonable number of round trips to read only the data needed, then mapping it into correct results with stable cost as item counts grow.