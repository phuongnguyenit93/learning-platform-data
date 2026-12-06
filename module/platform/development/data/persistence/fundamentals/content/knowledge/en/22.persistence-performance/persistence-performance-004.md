# The N+1 Problem and Per-Item Repeated Queries

## 1. How Can One List Screen Trigger Hundreds of Queries?

Suppose a Java application displays the **50 most recent orders**, each with its line items. To build the response, the app executes one query fetching 50 orders, and then for **each individual order** queries its order lines:

```text
SELECT ... FROM orders ... LIMIT 50;              -- 1 query
SELECT ... FROM order_lines WHERE order_id = ?;   -- order 1
SELECT ... FROM order_lines WHERE order_id = ?;   -- order 2
...
SELECT ... FROM order_lines WHERE order_id = ?;   -- order 50

Total: 1 + 50 = 51 queries.
```

This is the **N+1 problem**: one query fetches **N parent objects**, followed by one additional query **for each object** to retrieve related data. If shipping addresses and payment statuses are loaded the same way, the path can approach `1 + 3N` queries. As N grows, database round trips scale per item.

N+1 is not a SQL syntax error: every individual query can be valid and fast. The issue lies in **how the application layer coordinates multiple queries**, especially when an ORM auto-loads associations or when application code loops and invokes repositories inside a `for` loop.

This lesson belongs to the **Performance** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Learners will recognize N+1 in JPA/Hibernate, MyBatis, and JDBC; select among query projections, fetch joins, batch fetching, or bulk ID queries; and understand impacts on transactions, isolation, indexes, connections, tenant security, and stability as data scales.

> **Principle:** Do not optimize merely by "switching LAZY to EAGER" or "joining every table." Identify **what data the screen needs, actual executed SQL counts, and result sizes**, then pick an appropriate fetching strategy.

## 2. Exact Definition and Cost Calculation

Let:

- `N`: number of parent items fetched by the initial query.
- `k`: number of association types loaded separately per item.
- `Q`: total number of SQL statements sent to the database.

In the simple case where each association is queried once per item:

\[
Q(N) = 1 + kN
\]

With `N = 50` and `k = 1`, `Q = 51`. With two similarly loaded associations, `Q = 101`. This is an **illustrative model**, not a mandatory formula for all ORMs: first-level caches, second-level caches, batch fetches, and pre-loaded entities can change the observed SQL count.

| Orders N | 1 parent query + 1 child query/order | 1 parent query + 1 batched child query |
| ---: | ---: | ---: |
| 1 | 2 | 2 |
| 10 | 11 | 2 |
| 50 | 51 | 2 |
| 100 | 101 | 2 |
| 500 | 501 | 2 or several batches |

If every DB round trip adds network, parsing, scheduling, and connection/statement overhead, total cost easily spikes at p95/p99 under real load. Still, **51 queries do not equal 51 connections**: within one JDBC/JPA transaction, multiple SQL calls typically share one connection; the problem is the number of exchanges and DB-side work.

A single join query returning millions of rows can also be slower than 51 small queries. Hence **the objective is reducing total system work**, not minimizing a query counter at any cost.

## 3. Running Example Data Model

We use PostgreSQL to illustrate a multi-tenant order system:

```sql
CREATE TABLE demo_orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    status TEXT NOT NULL,
    total NUMERIC(18, 2) NOT NULL CHECK (total >= 0),
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE demo_order_lines (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL REFERENCES demo_orders(id),
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0)
);

-- Supports listing orders by tenant and recency.
CREATE INDEX ix_demo_orders_tenant_recent
ON demo_orders(tenant_id, created_at DESC, id DESC);

-- Supports fetching order lines by order ID.
CREATE INDEX ix_demo_order_lines_order
ON demo_order_lines(order_id);
```

For simplicity, the line item foreign key references the table-wide unique order ID. Queries reading order lines by order must still enforce access **via orders belonging to the proper tenant**. If the system exposes direct child-table access paths, storing/checking `tenant_id` on the child table, using composite foreign keys, or applying DB mechanisms such as RLS may be needed depending on overall design.

Screens fall into two categories:

1. **Order list:** ID, status, total amount, created time; does not need all line items.
2. **Order detail:** one order and its line items.

Those two needs **should not necessarily share the same fetch strategy**. Eagerly loading every association for list screens is a common cause of over-fetching.

## 4. How N+1 Happens in Plain Java Loops

An ORM is not required to create N+1. Suppose repositories use JDBC or MyBatis:

```java
List<Order> orders = orderRepository.findRecent(tenantId, 50); // 1 SELECT

for (Order order : orders) {
    // Each call sends a separate SELECT to the database.
    List<OrderLine> lines = lineRepository.findByOrderId(order.id());
    order.setLines(lines);
}
```

If `findRecent` returns 50 orders, the loop typically fires 50 extra SQL calls. Even when `findByOrderId` uses a great index, each call remains a network round trip and query execution.

The alternative is **coalescing data needs**:

```java
List<Order> orders = orderRepository.findRecent(tenantId, 50);
List<UUID> orderIds = orders.stream().map(Order::id).toList();

Map<UUID, List<OrderLine>> linesByOrder =
        lineRepository.findByOrderIds(tenantId, orderIds);

for (Order order : orders) {
    order.setLines(linesByOrder.getOrDefault(order.id(), List.of()));
}
```

This shows the repository contract; `findByOrderIds` must itself run **one grouped query or a few batches**. If it secretly calls `findByOrderId` inside a loop internally, N+1 remains intact.

```sql
-- Bulk query loading order lines for a list of order IDs.
-- :order_ids is a safely bound UUID parameter collection.
SELECT l.id, l.order_id, l.sku, l.quantity, l.unit_price
FROM demo_order_lines AS l
JOIN demo_orders AS o ON o.id = l.order_id
WHERE o.tenant_id = :tenant_id
  AND l.order_id IN (:order_ids)
ORDER BY l.order_id, l.id;
```

Empty ID lists must be handled explicitly in the application layer to avoid generating invalid `IN ()` SQL. For large lists, chunk according to DBMS limits and execution plans; never concatenate client-supplied IDs directly into SQL strings.

## 5. JPA/Hibernate: LAZY, Persistence Context, and When SQL Fires

In JPA, `@OneToMany` associations are commonly declared with `FetchType.LAZY`. When fetching a list of `OrderEntity`, the ORM may defer querying `order_lines` per order. Extra SQL fires only when code **touches the association**.

Example mapping:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

@Entity
@Table(name = "demo_orders")
public class OrderEntity {
    @Id
    private UUID id;

    @Column(name = "tenant_id", nullable = false)
    private UUID tenantId;

    private String status;
    private BigDecimal total;

    @Column(name = "created_at")
    private Instant createdAt;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLineEntity> lines = new ArrayList<>();

    protected OrderEntity() {}

    public UUID getId() { return id; }
    public UUID getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public BigDecimal getTotal() { return total; }
    public Instant getCreatedAt() { return createdAt; }
    public List<OrderLineEntity> getLines() { return lines; }
}

@Entity
@Table(name = "demo_order_lines")
public class OrderLineEntity {
    @Id
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "order_id", nullable = false)
    private OrderEntity order;

    private String sku;
    private int quantity;

    @Column(name = "unit_price")
    private BigDecimal unitPrice;

    protected OrderLineEntity() {}

    public UUID getId() { return id; }
    public String getSku() { return sku; }
    public int getQuantity() { return quantity; }
    public BigDecimal getUnitPrice() { return unitPrice; }
}
```

These two classes are **persistence entities**, not request/response DTOs. The example focuses on **reading data**: creation constructors, aggregate setters, auditing, and write invariants are omitted.

### A `getLines()` Call Can Trigger SQL

```java
List<OrderEntity> orders = entityManager.createQuery(
        """
        SELECT o FROM OrderEntity o
        WHERE o.tenantId = :tenantId
        ORDER BY o.createdAt DESC, o.id DESC
        """,
        OrderEntity.class)
    .setParameter("tenantId", tenantId)
    .setMaxResults(50)
    .getResultList();

for (OrderEntity order : orders) {
    // If the collection is uninitialized, Hibernate may emit a separate SELECT.
    System.out.println(order.getLines().size());
}
```

Inside a fresh persistence context without batching or caching assistance, the pattern is typically **1 + 50 SQL queries**. Outside an active persistence context, accessing LAZY associations may throw `LazyInitializationException` instead of firing queries. Those are **two symptoms of a fetch choice misaligned with usage boundaries**, not a reason to keep transactions open wide just to hide the exception.

### Why Is `EAGER` Not the "Fix N+1" Button?

`FetchType.EAGER` specifies that an association must be loaded before the entity is considered fully fetched under the fetch contract—it **does not guarantee a single SQL statement**. Depending on the query type, provider, and configuration, the ORM may still execute **secondary selects per entity**, meaning N+1 still happens.

Switching all associations to EAGER also forces screens that **do not need** child records to load them anyway, inflating load and memory. A sound strategy keeps conservative defaults and **chooses fetch plans per use case**.

## 6. Spotting N+1 from SQL Logs and Runtime Metrics

Do not judge solely from lines of Java code. To confirm N+1, observe **the actual SQL sent to the DB** and how it scales as N grows.

Suspicious trace example:

```text
1: SELECT ... FROM demo_orders WHERE tenant_id = ? LIMIT ?
2: SELECT ... FROM demo_order_lines WHERE order_id = ?
3: SELECT ... FROM demo_order_lines WHERE order_id = ?
4: SELECT ... FROM demo_order_lines WHERE order_id = ?
...
51: SELECT ... FROM demo_order_lines WHERE order_id = ?
```

Repeated SQL statements sharing identical structure with varying parameters strongly signal per-item querying. One isolated repeat proves little; the problem appears when repetition scales with parent record count.

| Tool/observation | Purpose | Limitations |
| --- | --- | --- |
| Hibernate SQL logging | Inspect executed queries, order, and repeat patterns | Noisy logs; leaks sensitive values if bind logging is enabled |
| Hibernate statistics | Count statements/collection fetches, verify fetch plan effects | Some counters are `SessionFactory`-wide, noisy under concurrent tests/threads |
| DataSource proxy / JDBC interceptor | Count queries per request/transaction | Must instrument all datasources properly |
| APM tracing | Attach DB spans to endpoints, highlight many round trips | Sampling and grouping may hide individual calls |
| `EXPLAIN (ANALYZE, BUFFERS)` | Analyze **one** slow query or poor query plan | Does not count Java-side N+1 loops |
| `pg_stat_statements` (PostgreSQL, if enabled) | View aggregated SQL patterns, call counts, and timings | Must correlate with endpoints/traces to identify loop callers |

In Hibernate test environments, statistics can be enabled via provider config:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

Exact property names depend on stack/Hibernate version. Never enable full SQL parameter logging in production without managing PII, passwords, tokens, and log volume.

### Measure Across Distinct Data Sizes

Run the same endpoint at N = 1, 10, 50, 100 under controlled data and cache states. If query count grows roughly linearly with N, N+1 is likely. If query count stays nearly constant while latency grows, inspect **returned data volume, sorting, indexes, join fan-out, or serialization**.

Warm caches can mask N+1. When testing, know whether first-level/second-level caches already hold entities/collections; a second run of a request can behave very differently from the first.

## 7. Solution A: DTO Projection When Screens Need Only a Few Fields

A list screen showing `id`, `status`, and `total` **should never load all `lines` automatically**. The most direct approach is querying straight into a DTO:

```java
package com.example.api;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderListItem(
        UUID id, String status, BigDecimal total) {}
```

```java
List<OrderListItem> items = entityManager.createQuery(
        """
        SELECT new com.example.api.OrderListItem(o.id, o.status, o.total)
        FROM OrderEntity o
        WHERE o.tenantId = :tenantId
        ORDER BY o.createdAt DESC, o.id DESC
        """,
        OrderListItem.class)
    .setParameter("tenantId", tenantId)
    .setMaxResults(50)
    .getResultList();
```

With a valid JPQL constructor expression and mapping, the query fetches only the required columns; it produces no collections for serializers to accidentally touch. DTO read models prevent many N+1 bugs **right at the data-contract boundary**.

Benefits:

- Fewer columns, fewer managed ORM objects, and lower risk of accidental association traversal.
- Simpler list pagination compared to collection fetch joins.
- Decouples API responses from entity/schema structure, lowering accidental internal data exposure.

Limitations: if the DTO needs **line counts, multi-table totals, or aggregate fields**, suitable SQL/JPQL is still needed; projections **do not automatically** eliminate subqueries or per-item calculations.

Example aggregating total quantity per order in PostgreSQL:

```sql
SELECT o.id,
       o.status,
       o.total,
       COALESCE(SUM(l.quantity), 0) AS total_quantity
FROM demo_orders AS o
LEFT JOIN demo_order_lines AS l ON l.order_id = o.id
WHERE o.tenant_id = :tenant_id
GROUP BY o.id, o.status, o.total
ORDER BY MAX(o.created_at) DESC, o.id DESC
LIMIT :limit;
```

This illustrates one way to aggregate, yet is **not automatically better** than fetching a page of orders and aggregating just that page. Query plans, per-tenant order volume, indexes, and `GROUP BY` memory must be measured. On large tables, **paginating orders first and then joining/aggregating the small page** is often worth testing.

## 8. Solution B: `JOIN FETCH` for Detail Screens

When the client needs **one order and all of its line items**, a fetch join is often suitable:

```java
OrderEntity order = entityManager.createQuery(
        """
        SELECT DISTINCT o
        FROM OrderEntity o
        LEFT JOIN FETCH o.lines
        WHERE o.id = :orderId
          AND o.tenantId = :tenantId
        """,
        OrderEntity.class)
    .setParameter("orderId", orderId)
    .setParameter("tenantId", tenantId)
    .getSingleResult();
```

For a **single order** result, the query loads both parent and child data in one SQL statement rather than loading the parent first and triggering lazy collections. `LEFT JOIN` still returns an order **with zero line items**; using `INNER JOIN` would drop childless orders from results.

Distinguish **domain/entity object count** from **actual SQL row count**:

```text
One order O1 with 3 line items:
O1, L1
O1, L2
O1, L3

SQL returns 3 rows; ORM builds 1 OrderEntity and 3 OrderLineEntity instances.
```

`DISTINCT` in JPQL expresses deduplicated parent entity results; exact ORM/SQL deduplication details vary by JPA provider and version. It **does not eliminate** physical joined rows when one parent has many children.

### When `JOIN FETCH` Becomes Expensive

If a single order has 10,000 lines, the query loads a massive payload even in one SQL statement. Fetch-joining two independent collections simultaneously—say 20 line items and 10 status history entries—can generate **20 × 10 = 200 rows** for one order via Cartesian multiplication.

Hibernate also restricts fetch-joining multiple *bag* collections concurrently in some mappings, throwing `MultipleBagFetchException`. Never "fix" N+1 by reflexively fetch-joining every collection.

**Fetch join is a tool for a specific fetch plan**, not the universal default for every endpoint.

## 9. Solution C: Use-Case-Scoped Entity Graphs

In JPA, you can declare an `EntityGraph` or pass fetch graph hints specifying which associations to load:

```java
import jakarta.persistence.EntityGraph;
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import java.util.UUID;

EntityGraph<OrderEntity> graph =
        entityManager.createEntityGraph(OrderEntity.class);
graph.addAttributeNodes("lines");

TypedQuery<OrderEntity> query = entityManager.createQuery(
        """
        SELECT o FROM OrderEntity o
        WHERE o.id = :orderId AND o.tenantId = :tenantId
        """,
        OrderEntity.class);
query.setParameter("orderId", orderId);
query.setParameter("tenantId", tenantId);
query.setHint("jakarta.persistence.fetchgraph", graph);
OrderEntity detail = query.getSingleResult();
```

The example specifies a fetch graph while filtering `tenantId` **directly at the database**. In multi-tenant systems, enforce authorization predicates in the query or via DB mechanisms like RLS rather than fetching an entity by ID and checking permissions afterward.

**Entity graphs do not guarantee a single SQL query**: providers may emit joins or secondary queries to fulfill the fetch plan. Measure query counts and result sizes. When graphs include collections, the same warnings on pagination and row multiplication apply.

## 10. Solution D: Batch Fetching When Keeping Lazy Loading

Hibernate can coalesce multiple lazy collections/proxies into one or a few queries instead of one query per parent. This is a **provider-specific capability**, not a universal JPA guarantee.

Example Hibernate configuration:

```properties
spring.jpa.properties.hibernate.default_batch_fetch_size=32
```

Or using Hibernate's annotation on the association:

```java
@org.hibernate.annotations.BatchSize(size = 32)
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLineEntity> lines = new ArrayList<>();
```

When one lazy collection is accessed, Hibernate can initialize uninitialized collections of other orders in the persistence context using queries over **multiple IDs**. With 50 orders and batch size 32, line-item queries can drop from 50 down to just a few depending on provider, access pattern, caches, and data.

Illustrative comparison:

```text
Without batching:
  1 SELECT orders + 50 SELECT order_lines per order

With batch size 32 (simplified):
  1 SELECT orders + 1 SELECT lines WHERE order_id IN (32 IDs)
                  + 1 SELECT lines WHERE order_id IN (18 IDs)
```

**Do not assume** exact SQL always splits cleanly into lists of 32 and 18 IDs. Implementations may pad parameters, pre-fetch other sizes, use caches, or vary across Hibernate versions.

Pros: minimal changes to lazy-calling code, fits diverse read paths, reduces query counts. Cons: still requires more than one round trip, may load unused associations, and relies on persistence context state. Test with large N, multiple associations, and DBMS parameter limits.

**SUBSELECT fetching** is another Hibernate option for certain collections: the provider can use the parent query to load multiple collections together. It trades off row volume and session scope; do not turn it on solely because "one query" sounds appealing.

## 11. Solution E: Paginate Parents First, Load Children Second

This is often the best approach for lists containing many parents that must also display children: **paginate orders first, then fetch associations only for the IDs on that page**.

### Why Not Fetch-Join Collections Directly with LIMIT/OFFSET?

A query like:

```java
entityManager.createQuery(
        """
        SELECT o FROM OrderEntity o
        LEFT JOIN FETCH o.lines
        WHERE o.tenantId = :tenantId
        ORDER BY o.createdAt DESC, o.id DESC
        """,
        OrderEntity.class)
    .setParameter("tenantId", tenantId)
    .setFirstResult(0)
    .setMaxResults(50)
    .getResultList();
```

looks like "50 orders with lines in one SQL," yet **LIMIT over JOIN rows is not LIMIT over 50 distinct orders**. If the DB capped at 50 **joined rows**, a single 50-line order would consume the entire page. Some Hibernate versions/configs respond by applying collection-fetch pagination in memory after fetching vast row sets, making the query extremely expensive; warnings may fire or configs can **fail fast**.

Hibernate offers a related option `hibernate.query.fail_on_pagination_over_collection_fetch` to turn some dangerous cases into errors during development. Exact property names and behavior must be checked for your version; never use such a setting as a substitute for designing a proper fetch plan.

### Two Steps: Select Page IDs, Then Load Full Data

**Step 1: Select order IDs in deterministic order.**

```java
List<UUID> pageIds = entityManager.createQuery(
        """
        SELECT o.id FROM OrderEntity o
        WHERE o.tenantId = :tenantId
        ORDER BY o.createdAt DESC, o.id DESC
        """,
        UUID.class)
    .setParameter("tenantId", tenantId)
    .setFirstResult(0)
    .setMaxResults(50)
    .getResultList();
```

**Step 2: Load orders and lines for those exact IDs**, without paginating over the collection join:

```java
List<OrderEntity> loaded = pageIds.isEmpty()
    ? List.of()
    : entityManager.createQuery(
            """
            SELECT DISTINCT o FROM OrderEntity o
            LEFT JOIN FETCH o.lines
            WHERE o.tenantId = :tenantId
              AND o.id IN :ids
            """,
            OrderEntity.class)
        .setParameter("tenantId", tenantId)
        .setParameter("ids", pageIds)
        .getResultList();
```

**Step 3: Restore page order.** `IN :ids` **does not guarantee** DB output matches the ID list order; reorder in Java by `pageIds` before building the response:

```java
Map<UUID, OrderEntity> byId = loaded.stream()
        .collect(java.util.stream.Collectors.toMap(
                OrderEntity::getId, java.util.function.Function.identity()));

List<OrderEntity> ordered = pageIds.stream()
        .map(byId::get)
        .filter(java.util.Objects::nonNull)
        .toList();
```

For moderately sized pages, SQL count is typically **two** (excluding any `COUNT` query if the UI needs total pages). If each order has many lines or additional collections are needed, measure joined row counts and consider **three queries**: parent IDs/page, parent data, child data, then group/map into DTOs rather than heavy joins.

### Consistency Between the Two SELECTs

Under PostgreSQL `READ COMMITTED`, each normal `SELECT` takes its own snapshot. Between steps 1 and 2, an order might be deleted/reassigned (if the model allows) or new line items committed. Two steps do not automatically form **an atomic snapshot** merely by sitting in one Java method.

If a report demands a stable snapshot, choose suitable transaction/isolation settings (e.g., PostgreSQL `REPEATABLE READ`) while weighing transaction duration, MVCC retention, and load. If the screen tolerates real-time churn, document the semantics and handle IDs that vanish before step 2 runs.

**OFFSET pagination** can also duplicate or skip records across pages on concurrent inserts. For large feeds requiring steadier paging, consider **keyset pagination** over the sort keys (`created_at`, `id`) with matching continuation predicates, tenant scope, and indexes.

## 12. Two Queries Without Joins: Merging Results Safely in Java

Sometimes only DTOs displaying lines are needed, with no need for ORM entity graphs. One option is **two explicit SQL queries**:

```sql
-- 1. Fetch the order page first; tenant parameter is verified.
SELECT id, status, total, created_at
FROM demo_orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;

-- 2. Use the exact ID set returned from step 1:
SELECT l.order_id, l.id, l.sku, l.quantity, l.unit_price
FROM demo_order_lines AS l
JOIN demo_orders AS o ON o.id = l.order_id
WHERE o.tenant_id = :tenant_id
  AND l.order_id IN (:order_ids)
ORDER BY l.order_id, l.id;
```

Then group by `order_id`:

```java
Map<UUID, List<OrderLineDto>> linesByOrder = new HashMap<>();
for (OrderLineDto line : queriedLines) {
    linesByOrder.computeIfAbsent(
            line.orderId(), ignored -> new ArrayList<>()).add(line);
}

List<OrderDetailDto> result = ordersInPageOrder.stream()
        .map(o -> new OrderDetailDto(
                o.id(), o.status(), o.total(),
                linesByOrder.getOrDefault(o.id(), List.of())))
        .toList();
```

`OrderLineDto`, `OrderDetailDto`, and `ordersInPageOrder` illustrate the application read model; in real code, define the records/mappers and align field names consistently. Handle orders without lines using an empty list rather than dropping those orders from the output.

For multi-tenant data, never check tenancy only on the parent query and blindly trust arbitrary child IDs later. The example above joins back to `demo_orders` to enforce tenant scope in the second SQL call too. With multiple datasources/replicas, both queries must also meet documented read-consistency requirements.

An ORM caveat: querying `OrderLineEntity` separately and grouping in Java **does not necessarily mark `order.getLines()` on `OrderEntity` as initialized**. Calling `getLines()` later on the parent entity can still fire N+1 queries. Build responses from the grouped read model, or use an explicit fetch plan.

## 13. MyBatis and N+1 from Nested Selects

MyBatis lacks JPA-style dirty checking or persistence contexts, yet still suffers N+1 when collections are mapped via **nested selects**. Illustrative XML:

```xml
<resultMap id="orderMap" type="com.example.persistence.OrderRow">
  <id property="id" column="id"/>
  <result property="status" column="status"/>
  <collection property="lines"
              column="id"
              select="findLinesByOrderId"/>
</resultMap>

<select id="findRecentOrders" resultMap="orderMap">
  SELECT id, status
  FROM demo_orders
  WHERE tenant_id = #{tenantId}
  ORDER BY created_at DESC, id DESC
  LIMIT #{limit}
</select>

<select id="findLinesByOrderId"
        parameterType="java.util.UUID"
        resultType="com.example.persistence.OrderLineRow">
  SELECT id, order_id, sku, quantity, unit_price
  FROM demo_order_lines
  WHERE order_id = #{value}
</select>
```

These are XML fragments for an actual mapper file with matching namespaces/interfaces and Java types. MyBatis may run nested selects eagerly or lazily depending on configuration; once collections are fetched per order, child queries can still total N.

Solutions:

- Write an explicit `JOIN` query with a `resultMap` for the list, declaring `<id>` properly to avoid duplicate objects.
- Use two mapper queries: fetch the order page, then `SELECT ... WHERE order_id IN (...)` via `<foreach>` with bound parameters, and group results in Java.
- Use DTO projections or aggregate SQL when full line items are unnecessary.

MyBatis gives **explicit SQL control**, yet does not stop callers from invoking mapper methods inside loops. When writing dynamic SQL, `#{value}` binds parameters safely; avoid interpolating untrusted input into SQL structure via text substitution.

## 14. Plain JDBC: Batching IDs Does Not Mean Unsafe String Concatenation

When repositories use JDBC directly, `PreparedStatement` supports batching IDs via placeholders:

```java
public static Map<UUID, List<String>> loadSkusByOrderIds(
        Connection connection, UUID tenantId, List<UUID> ids)
        throws SQLException {
    if (ids.isEmpty()) {
        return Map.of();
    }

    String placeholders = String.join(
            ",", java.util.Collections.nCopies(ids.size(), "?"));
    String sql = """
        SELECT l.order_id, l.sku
        FROM demo_order_lines l
        JOIN demo_orders o ON o.id = l.order_id
        WHERE o.tenant_id = ?
          AND l.order_id IN (""" + placeholders + ") ORDER BY l.order_id";

    Map<UUID, List<String>> result = new HashMap<>();
    try (PreparedStatement st = connection.prepareStatement(sql)) {
        st.setObject(1, tenantId);
        for (int i = 0; i < ids.size(); i++) {
            st.setObject(i + 2, ids.get(i));
        }
        try (ResultSet rows = st.executeQuery()) {
            while (rows.next()) {
                UUID id = (UUID) rows.getObject("order_id");
                result.computeIfAbsent(id, ignored -> new ArrayList<>())
                      .add(rows.getString("sku"));
            }
        }
    }
    return result;
}
```

This is a **method body snippet**: the enclosing class needs `java.sql.*` and `java.util.*` imports. The SQL string varies dynamically **only in the number of `?` placeholders**, while every ID and tenant is bound via JDBC parameters; never concatenate client values directly into SQL.

For very large `ids` lists, bind-parameter limits, SQL length, parse overhead, and plans can make one giant `IN` query inefficient. Chunk into bounded batches, use array parameters (such as PostgreSQL `= ANY(?::uuid[])` with appropriate array types), temporary tables, or other DBMS-specific techniques.

Batch fetching to **read multiple IDs** differs from JDBC's `addBatch()/executeBatch()` to **run multiple write statements**. Both reduce overhead in distinct ways; do not confuse the two concepts.

## 15. Where Else Can N+1 Appear Outside Collections?

| Context | N+1 pattern | How to think about solutions |
| --- | --- | --- |
| `@ManyToOne` associations | Every `OrderLine` calls `getProduct()` for product name | Join or batch fetch / product projection |
| Permission checks | Each order invokes permission repository individually | Query permissions by ID set or evaluate DB policy |
| DTO construction | Mapper queries discounts/shipping per item | Aggregate needed data prior to mapping |
| GraphQL resolvers | Each field resolver queries DB per parent | Request-scoped, tenant-scoped DataLoader/batching |
| REST serializers | Serializing entities touches lazy properties | Explicit DTO responses and use-case fetch plans |
| Templates/views | View calls `getLines().size()` per order | Eliminate hidden I/O inside views |
| Batch inventory checks | Each CSV line calls `findSku(...)` | Fetch data in sets, enforce invariants at write time |
| Message consumers | Processing a batch of events, each running a similar SELECT | Coalesce lookups or reuse data safely |

In GraphQL, `DataLoader` can batch IDs collected from resolvers within a tick; however, the batch loader must actually run **a bulk query**, align results to each ID, and never coalesce data across tenants or authorization scopes.

For permissions and inventory, query optimization must never weaken **authorization checks or concurrency correctness**. Batch-reading stale display data differs from making write decisions on state that could already have changed.

## 16. N+1, Indexes, and Query Plans: Optimize Both Query Count and SQL

Cutting from 51 SQL calls to 2 is helpful, yet those two queries must also perform well:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT l.id, l.order_id, l.sku, l.quantity, l.unit_price
FROM demo_order_lines l
JOIN demo_orders o ON o.id = l.order_id
WHERE o.tenant_id = '00000000-0000-0000-0000-000000000001'::uuid
  AND l.order_id IN (
      '00000000-0000-0000-0000-000000000010'::uuid,
      '00000000-0000-0000-0000-000000000011'::uuid
  );
```

These UUIDs are solely for running against matching **test data**. `EXPLAIN ANALYZE` executes the query; even for `SELECT`, it consumes resources, so choose appropriate timing and environments. Inspect:

- **Index scan, bitmap scan, or sequential scan**: planner choices depend on selectivity, table size, and stats.
- **Actual vs. estimated rows**: misestimates can cause poor join choices.
- **Buffers/I/O**: whether excessive pages are being read.
- **Sort/hash memory and temp I/O**: whether large joins/aggregations spill to temporary disk.
- **SQL execution time**: compare with Java and network latency to pinpoint the true bottleneck.

An index on `demo_order_lines(order_id)` accelerates both per-order child queries and bulk-ID queries. An index on `demo_orders(tenant_id, created_at DESC, id DESC)` supports tenant filtering and page sorting. Yet indexes do not cut the number of ORM SQL calls; N+1 remains a **data-loading pattern** issue.

A `JOIN FETCH` returning wide columns and repeated rows can trigger **network transfer**, GC pressure, and slow object hydration. Therefore measure `rows returned`, bytes, CPU, heap, GC, serialization duration, and endpoint p95/p99.

## 17. Caching Can Hide N+1 Without Fixing Access Structure

JPA's first-level cache avoids reloading **the exact same entity** within one persistence context. Second-level caches or application caches can cut some DB trips. However:

- Cache misses and cold starts still expose N+1.
- Multi-tenant workloads or fresh keys can cause simultaneous misses.
- Caches introduce invalidation, TTL, and freshness management.
- Raising cache hit rates does not prove a per-item repository loop is well designed.
- Calling the same SQL pattern N times while hitting cache on a second benchmark run can yield deceptively fast numbers and false conclusions.

**Never use caching as the first fix** for a problem solvable by fetching the right dataset in one or a few queries. Once fetch plans are sound, caching can be layered on if consistent with freshness contracts.

## 18. Transactions, Pools, and Performance Under Load

N+1 lengthens resource hold times:

```text
request -> borrow connection
        -> query parent
        -> N child queries
        -> map/serialize
        -> return connection
```

When a transaction keeps the connection open across all of this, long hold times can exhaust the pool under concurrent traffic. If child queries run outside the transaction or grab separate connections, extra acquisition overhead occurs and snapshot consistency across queries is lost.

**Never keep write transactions wide open solely to avoid `LazyInitializationException`.** Load and map into DTOs within an appropriate read boundary, closing resources promptly. In Spring, `@Transactional(readOnly = true)` communicates read-only intent, yet **does not reduce SQL calls by itself, guarantee zero writes/queries, or replace isolation choices**.

Watch out for **Open Session in View** options in Spring/Hibernate: keeping the persistence context open during controller/view response serialization lets lazy loading keep firing after the service layer. That can mask N+1 at HTTP boundaries and delay I/O work. Disabling OSIV (when architecturally appropriate) surfaces missing fetch plans earlier, yet you must **fix how data is loaded** rather than changing config and leaving failures unhandled.

If a solution uses two or three queries to assemble a page, define snapshot consistency: `READ COMMITTED` can observe commits made between statements; PostgreSQL `REPEATABLE READ` holds a consistent snapshot suited for reports at the cost of snapshot retention. Choose based on business requirements, not performance alone.

## 19. Measuring Impact Before and After a Fetch Plan Change

An experiment you can run in a test environment:

1. Seed at least 100 orders for a tenant with varied line-item counts: 0, 1, 10, 100, plus a few large orders.
2. Hit the endpoint with page sizes 10, 50, 100 and clear return caps.
3. Record SQL count, row count, transferred bytes, DB execution time, request p50/p95/p99, pool occupancy, and heap usage.
4. Run first with **cold cache**, then warm cache; report both separately.
5. Keep data/traffic identical when comparing baseline against DTO projection, fetch join, batching, or two-query alternatives.
6. Verify **business equivalence of responses**: complete line items, order preservation, childless orders included, tenant scope intact, no lost paginated items.
7. Test 10–50 concurrent requests (scaled to environment capacity) to spot pool waits and query contention, without assuming one load test matches production.

A **hypothetical** results table illustrating evaluation—not real benchmark figures:

| Strategy | Page size | SQL/request | Trade-offs to measure |
| --- | ---: | ---: | --- |
| Loop loading order lines | 50 | About 51 | Many round trips; few rows per query |
| Batch fetch size 32 | 50 | Possibly about 3 | Depends on provider/cache/persistence context |
| Two-step page IDs then fetch join | 50 | Typically about 2 | Joined row count, order mapping, two snapshots |
| List-only DTO projection | 50 | Typically 1 | No line-item details |
| Single fetch join for everything | 50 | Maybe 1, risky pagination | Row explosion and in-memory pagination |

The optimal choice is the strategy meeting **latency SLOs, correctness, and resource bounds**, not necessarily the absolute lowest SQL count.

## 20. Setting Up N+1 Regression Tests

An integration test can fail whenever a mapping change causes SQL counts to scale with N. Using Hibernate statistics:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;

// Run in an isolated test environment with Hibernate statistics enabled.
@Test
void listOrdersShouldNotExecuteOneQueryPerOrder() {
    Statistics statistics = sessionFactory.getStatistics();
    statistics.clear();

    List<OrderListItem> result =
            orderQueryService.listRecent(tenantId, 50);

    long prepared = statistics.getPrepareStatementCount();
    assertThat(result).hasSize(50);
    assertThat(prepared).isLessThanOrEqualTo(3);
}
```

This is an **illustrative test method**: `sessionFactory`, `orderQueryService`, `tenantId`, and seed data must come from test fixtures. `getPrepareStatementCount()` is typically `SessionFactory`-scoped; concurrent tests or requests pollute the counter. If you need **per-request** counts, use a datasource query counter tied to correlation IDs/transactions or an appropriate proxy tool.

Asserting only query count is **not enough**:

- Testing only N=1 cannot catch SQL scaling with N.
- Pre-cached related data can produce false-positive passes.
- A low query count with one giant query returning huge payloads still fails performance goals.
- A mapper changing order or tenant filtering while running two queries still produces wrong data.

Assert **query counts, result correctness, and critical pagination invariants**, backed by periodic benchmarks at production-like scale and load.

## 21. Workflow for Fixing an Endpoint with N+1

**Step 1 — Specify what data the API genuinely needs.** Does the list screen need full details or just counts/totals? Are any associations forbidden from being exposed?

**Step 2 — Trace SQL per request.** Count parent SELECTs, child SELECTs, and spot repeated queries over a foreign key. Measure across multiple page sizes.

**Step 3 — Find where I/O triggers.** Could be a `for` loop, `getLines()`, DTO mappers, JSON serializers, GraphQL resolvers, MyBatis nested selects, or lazy loading in views.

**Step 4 — Pick the fetch plan.** DTO projection for lists; fetch join/entity graph for small-scope details; batch or two-step fetch when loading children for a page. Never combine collection fetch joins carelessly with pagination.

**Step 5 — Preserve invariants.** Filter tenant in every query, choose transaction/snapshot behavior, handle empty associations, and avoid multiplied/duplicated outputs.

**Step 6 — Inspect query plans.** Ensure new queries have fitting indexes, avoid Cartesian explosions, and keep transferred row sizes bounded.

**Step 7 — Measure and add regression tests.** Compare latency, query count, row count, memory, pool usage, and business output across values of N.

**Step 8 — Monitor post-deploy.** Watch DB spans/request and alert on endpoints firing unexpected SQL volumes; check p95/p99 and regressions whenever DTOs add new association fields.

## 22. Common Mistakes

1. **"LAZY causes N+1, so just use EAGER."** EAGER can still emit secondary selects and increases over-fetching.
2. **"One JOIN is always faster than multiple SELECTs."** Joins can multiply rows, inflate transferred bytes, and burn memory.
3. **"With indexes, N+1 stops mattering."** Indexes speed up each query; they do not reduce round trips.
4. **"Returning JPA entities straight from APIs is convenient."** Serializers trigger lazy queries, leak fields, and couple APIs to ORM models.
5. **"Adding JOIN FETCH to a paginated collection query."** Can trigger in-memory pagination or incorrect page counts.
6. **"`SELECT ... IN (...)` is always one query regardless of N."** Huge ID lists hit parameter limits, parse costs, and poor plans; chunking may be needed.
7. **"The largest batch fetch size is always best."** Can over-fetch unused IDs/bytes and bloat caches/memory.
8. **"Using an entity graph guarantees a single SQL query."** Providers choose execution strategies; always measure.
9. **"Reading parents then querying children separately initializes ORM collections automatically."** Not necessarily; ORM may query again later.
10. **"Fetching two pages at slightly different times has no effect."** Account for snapshots and read-consistency contracts.
11. **"N+1 only happens in JPA."** JDBC loops, MyBatis nested selects, and GraphQL resolvers all cause N+1.
12. **"Warm-cache benchmarks are enough."** Cold caches, multiple tenants, and burst loads reveal hidden costs.
13. **"Fewer queries always means a more accurate response."** Few SQL queries with missing rows, leaked tenants, or broken paging still fail.
14. **"Enabling Open Session in View completely solves N+1."** It may simply allow hidden queries to keep firing during serialization.

## 23. Self-Check Exercises

**Question 1.** An API returns 80 orders. One query fetches the order list, then each order loads `orderLines` via a separate SELECT. How many queries run in the simple N+1 model? What if two more associations also load once per order?

**Question 2.** Does changing `@OneToMany(fetch=LAZY)` to EAGER guarantee the ORM uses only one SQL statement? Why?

**Question 3.** A screen needs only `id`, `status`, and `total`. Is DTO projection or fetch-joining all line items more suitable, and why?

**Question 4.** A `LEFT JOIN FETCH o.lines` query has `setMaxResults(20)`. Why does capping at 20 joined rows not guarantee receiving 20 orders?

**Question 5.** Using the page-IDs-first then `IN :ids` fetch-join strategy, can you assume the second result preserves the order of page IDs?

**Question 6.** Hibernate batch size 32 is enabled. A page has 70 orders and one lazy collection per order. Is the query count guaranteed to equal `1 + ceil(70/32)`?

**Question 7.** Two queries loading parents and children run under PostgreSQL `READ COMMITTED`. Another transaction inserts a child between the two SELECTs. Is the response guaranteed to reflect one snapshot?

**Question 8.** MyBatis uses `<collection select="findLinesByOrderId">`. Can N+1 occur even without JPA?

**Question 9.** Replacing N+1 with one join makes latency and heap usage jump. Name possible causes and metrics to check.

**Question 10.** A test checks N=1 and counts two queries. Is that enough to conclude the endpoint has no N+1?

**Question 11.** Fetch-joining two collections per order: 15 line items and 8 history events. How many rows per order can the join yield under a Cartesian product?

**Question 12.** A Java API reads a tenant's order page, yet the bulk line-item query accepts an arbitrary list of IDs from the client without checking tenant. Why is this more than a performance issue?

**Suggested Answers:**

1. About **81 queries**; with three separate per-order associations total, about `1 + 3×80 = 241`.
2. **No.** EAGER requires loading the association, yet the provider may still issue secondary selects; measure actual SQL and choose fetch plans per use case.
3. **DTO projection** typically fits: avoids loading unnecessary child data, creates fewer objects, and paginates cleanly.
4. One order can span multiple joined rows; the ORM may paginate in memory or emit warnings/errors depending on provider.
5. **No.** Reorder by `pageIds` in Java or apply an appropriate `ORDER BY`; `IN` does not impose ordering.
6. **Not guaranteed.** Batching, caching, provider version, and access patterns affect query counts; the formula is only an estimate.
7. **No.** `READ COMMITTED` normally takes per-statement snapshots; if a single snapshot is required, use appropriate isolation/transactions.
8. **Yes.** Nested selects can execute one SELECT per parent item.
9. Row explosion, repeated payload transfer, object hydration, and GC; inspect actual rows, bytes, query plans, heap, and p95/p99.
10. **No.** At N=1, even N+1 executes only two queries; test across larger N values with cold caches.
11. Potentially **15×8 = 120 rows** for a single order before other factors; fetching multiple bags may also be rejected by the ORM.
12. There is a **cross-tenant data access** vulnerability, not just N+1. Bulk queries must enforce access scope at the authoritative database/boundary.

## Conclusion

**N+1 is the consequence of querying related data item by item**, whether code uses JDBC, MyBatis, or JPA/Hibernate. It often surfaces only as N grows or when serializers/resolvers touch deferred associations, causing SQL counts, network traffic, and connection hold times to scale with response size.

In **DATA_PERSISTENCE_FUNDAMENTALS**, pick data-loading strategies by purpose: **DTO projections** for simple lists, **fetch joins/entity graphs** for small-scope details, **batch fetching** to cut round trips on lazy associations, or **paginating parents first then bulk-loading children by ID sets** when displaying many orders with line items. After every change, check not only SQL counts but also **row counts, query plans, memory, pagination, tenant scoping, snapshot consistency, and p95/p99**. Persistence optimization succeeds only when the system runs faster while preserving full data correctness.
