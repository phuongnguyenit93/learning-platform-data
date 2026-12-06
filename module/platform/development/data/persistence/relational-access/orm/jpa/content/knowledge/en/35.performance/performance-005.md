# Choosing Projections and Aggregate Queries for Reporting Needs

An order-management API typically handles two very different kinds of work. In a mutation flow, the service needs to load an **entity** to verify state, modify fields, and let JPA perform dirty checking. In a reporting screen, however, users only want daily revenue totals, order counts by status, top products, or per-customer statistics. Using the same full-entity-graph loading approach for every scenario forces the application to hydrate many objects, waste memory, issue unnecessary queries, and even produce wrong numbers when joining one-to-many tables.

Example report:

> For the current month, per customer, display the count of paid orders, total revenue, average order value, and timestamp of the latest order, scoped to the signed-in tenant.

This is not a job for loading all `SalesOrder` records and summing in Java:

```java
List<SalesOrder> orders = orderRepository.findAll();
// Loop over hundreds of thousands of entities and aggregate in memory.
```

Instead, we can ask the database to aggregate directly:

```sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(total_amount) AS revenue,
    AVG(total_amount) AS average_order,
    MAX(created_at) AS latest_order
FROM sales_orders
WHERE tenant_id = ?
  AND status = 'PAID'
  AND created_at >= ?
  AND created_at < ?
GROUP BY customer_id;
```

The database returns **one row per customer**, rather than individual entities. When only a few fields of an order are needed, a **DTO projection** likewise selects just the required data instead of loading every column and association.

This lesson, **"Choosing Projections and Aggregate Queries for Reporting Needs"**, belongs to the **"Performance"** chapter of the **Data Persistence Relational Access ORM JPA** module. Its goal is to design reporting queries that are **business-accurate, numerically exact, safely data-scoped, and efficient**, spanning JPQL/Criteria API, Spring Data JPA, and native SQL when advanced features are required.

## 1. Three Questions Before Writing a Reporting Query

Before picking a technique, determine:

1. **What data shape does the report need?** A list of rows, a single total value, a grouped breakdown table, or a time series?
2. **How are the figures defined?** Is revenue the sum of order totals or order line items? `PAID` or `SHIPPED` orders? Are refunds, taxes, shipping, or currency conversions included?
3. **What is the scale and usage pattern?** Does it need to respond online in a few hundred milliseconds, power a dashboard refreshed every minute, or run as a batch export of millions of rows?

Only with answers to these can you decide among entities, scalars, DTOs, interface projections, tuples, grouped aggregates, native SQL, or pre-aggregated summary tables.

### 1.1. Intuitive Rule of Thumb

| Need | Usually Suitable Query Form |
|---|---|
| Mutate an order via its aggregate root | Load managed entity with appropriate fetch plan |
| Order list showing only code, customer, total | DTO/record projection |
| Merely counting orders | Scalar `COUNT` query |
| Revenue per customer | `GROUP BY` + DTO projection |
| Top products by units sold | Aggregate on order items + `ORDER BY`/limit |
| Order share by status | Conditional aggregation or grouped count |
| Monthly report and rolling averages | Native SQL / window functions or dedicated read model |
| Very large report computed many times daily | Materialized view / summary table / analytical store, depending on freshness |

**"Projection"** answers *which fields to select and what type to return*. **"Aggregation"** answers *which records to group and what to compute over them*. A single query can use both.

## 2. Data Model Used Throughout

Suppose the system tracks orders and order line items.

### 2.1. `SalesOrder`

```java
package example.sales;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "sales_orders")
public class SalesOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "order_code", nullable = false)
    private String orderCode;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false,
            precision = 15, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "currency_code", nullable = false, length = 3)
    private String currencyCode;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @OneToMany(mappedBy = "order")
    private List<OrderItem> items = new ArrayList<>();

    protected SalesOrder() {}

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getOrderCode() { return orderCode; }
    public Customer getCustomer() { return customer; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public String getCurrencyCode() { return currencyCode; }
    public Instant getCreatedAt() { return createdAt; }
}

enum OrderStatus {
    DRAFT, PAID, SHIPPED, CANCELLED, REFUNDED
}
```

### 2.2. `Customer`

```java
@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected Customer() {}

    public Long getId() { return id; }
    public String getDisplayName() { return displayName; }
}
```

### 2.3. `OrderItem`

```java
@Entity
@Table(name = "order_items")
public class OrderItem {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private SalesOrder order;

    @Column(name = "sku", nullable = false)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false,
            precision = 15, scale = 2)
    private BigDecimal unitPrice;

    protected OrderItem() {}
}
```

### 2.4. Assumptions to State Explicitly

In the initial examples:

- `SalesOrder.totalAmount` is **the total order value in the order's currency**, determined by the application.
- Only `PAID` and `SHIPPED` count as recognized revenue in certain illustrative reports, **not as a default accounting standard**.
- `REFUNDED` requires its own policy for gross/net revenue.
- Revenue sum examples **filter by a single currency**. Never directly add 100 USD and 200 VND.
- The active tenant is obtained from the server's security context, never trusted blindly from a client query parameter.
- Time filtering uses half-open intervals `[from, to)` in a chosen timezone / business reporting calendar.

The model is intentionally simple; production reporting may require transaction ledgers, payment events, discounts, taxes, shipping, refunds, and exchange-rate snapshots.

## 3. A Small Dataset to Understand Results

Assume the orders below belong to `TENANT_A`, currency `VND`:

| id | customer | status | total_amount | created_at (UTC) |
|---:|---|---|---:|---|
| 1 | A | PAID | 200.000 | 2026-10-01 02:00 |
| 2 | A | PAID | 300.000 | 2026-10-02 02:00 |
| 3 | A | CANCELLED | 150.000 | 2026-10-02 08:00 |
| 4 | B | PAID | 400.000 | 2026-10-03 02:00 |
| 5 | B | DRAFT | 100.000 | 2026-10-03 10:00 |

If the report counts only `PAID`:

| Customer | Order Count | Total Amount | Average / Order |
|---|---:|---:|---:|
| A | 2 | 500.000 | 250.000 |
| B | 1 | 400.000 | 400.000 |

Without filtering status, the report yields different numbers and can misstate revenue. **A query can run fast and be syntactically valid SQL yet still compute the wrong business metric.**

## 4. Loading Full Entities: Suited for Commands, Not Reports by Default

The JPQL snippet:

```java
List<SalesOrder> orders = em.createQuery(
        "select o from SalesOrder o " +
        "where o.tenantId = :tenant",
        SalesOrder.class)
    .setParameter("tenant", tenantId)
    .getResultList();
```

returns **managed entities** inside the persistence context when executed as a normal managed entity query.

### 4.1. The Cost Paid

A managed entity can incur:

- Full hydration of fetched persistent scalar fields.
- Identity-map bookkeeping and dirty-checking state.
- Potential lazy loads when code accesses associations.
- Memory for object graphs, the persistence context, and possibly secondary caches.
- Redundant reads when the service only needs 3 of 15 columns.

### 4.2. Why Not Aggregate in Java When the DB Can Do It?

```java
BigDecimal revenue = orders.stream()
    .filter(o -> o.getStatus() == OrderStatus.PAID)
    .map(SalesOrder::getTotalAmount)
    .reduce(BigDecimal.ZERO, BigDecimal::add);
```

This can make sense for **a small set already loaded for another reason**. However, if computing revenue across millions of rows, it:

- Transfers massive data over the network.
- Instantiates many Java objects.
- Consumes heap/GC.
- Triggers extra fetches if associations are touched.
- Produces wrong results if only one page was loaded and treated as the whole set.

Databases are built to scan, filter, group, and aggregate with SQL. Push suitable operations down to the database rather than loading entities by default.

### 4.3. `JOIN FETCH` Is Not a Projection Solution

`JOIN FETCH` is used to load an entity with associations for a **use case needing an entity graph**. It does not narrow selected fields like a DTO projection, and to-many joins can multiply rows, increase memory, and cause pagination issues.

### 4.4. `@EntityGraph` Does Not Replace DTOs Either

Entity graphs control fetch plans. They help avoid N+1 in certain entity-oriented flows; they are not a portable way to return only two scalar columns or perform `SUM`/`GROUP BY`.

## 5. Scalar Projection: Queries Returning a Single Value

When only total order count is needed:

```java
Long count = em.createQuery(
        "select count(o) " +
        "from SalesOrder o " +
        "where o.tenantId = :tenant " +
        "and o.status = :status",
        Long.class)
    .setParameter("tenant", tenantId)
    .setParameter("status", OrderStatus.PAID)
    .getSingleResult();
```

### 5.1. Advantages

Returns a single `Long` without instantiating each `SalesOrder`. The SQL backend can pick an execution plan suited to the filter and aggregate.

### 5.2. Return Type Matters

`COUNT` in JPQL returns `Long`. Do not assume `Integer` just because the dataset has few rows.

### 5.3. Do Not Use `getResultList().size()`

Anti-pattern:

```java
int count = em.createQuery(
        "select o from SalesOrder o",
        SalesOrder.class)
    .getResultList()
    .size();
```

This loads all entities just to count them. `COUNT` pushes counting down to the DB. Note that `COUNT(*)` also has a cost on large tables; aggregation may require scanning or index usage depending on the DB, and is not free.

### 5.4. An Ungrouped `COUNT` Query Always Returns One Row

Without `GROUP BY`, `COUNT` returns `0L` if no records match. Conversely, a `GROUP BY` query can return **zero rows** if no groups match.

## 6. Scalar Projection: Multiple Columns with `Object[]`

```java
List<Object[]> rows = em.createQuery(
        "select o.status, count(o) " +
        "from SalesOrder o " +
        "where o.tenantId = :tenant " +
        "group by o.status",
        Object[].class)
    .setParameter("tenant", tenantId)
    .getResultList();

for (Object[] row : rows) {
    OrderStatus status = (OrderStatus) row[0];
    Long count = (Long) row[1];
}
```

Each row is an array ordered to match the select list.

### 6.1. When `Object[]` Fits

- Short queries, tests, or small internal utilities.
- Quick prototypes/profiling.
- Few columns, with mapping clearly documented.

### 6.2. When Not to Use It Broadly

If a report has 12 fields across API versions, casts like `row[7]` or `row[11]` break easily during refactoring. There is no compile-time contract for field names/meanings; prefer DTOs/records.

## 7. `Tuple` Projection: Accessing by Alias

Jakarta Persistence supports `Tuple` to represent multi-selection rows.

```java
List<Tuple> rows = em.createQuery(
        "select o.status as orderStatus, " +
        "       count(o) as orderCount " +
        "from SalesOrder o " +
        "where o.tenantId = :tenant " +
        "group by o.status",
        Tuple.class)
    .setParameter("tenant", tenantId)
    .getResultList();

for (Tuple row : rows) {
    OrderStatus status =
        row.get("orderStatus", OrderStatus.class);
    Long count =
        row.get("orderCount", Long.class);
}
```

### 7.1. Advantages

Aliases `orderStatus` and `orderCount` are more readable than indices [0]/[1]. `Tuple` is useful when result shapes are dynamic or queries are constructed flexibly.

### 7.2. Limitations

- Aliases are still strings; renaming an alias fails only at runtime.
- `Tuple` is a persistence-oriented type and should not be exposed directly on public REST APIs.
- Does not replace validation/mapping into public DTOs.
- Queries with dialect/provider-specific expressions may return unexpected JDBC/Java types; explicit mapping is needed.

### 7.3. Choosing `Tuple` vs. DTO

If report fields are fixed, DTOs/records are usually easier to maintain. If the select list varies by user configuration and cannot be known at compile time, `Tuple` or a dynamic report-row structure can fit.

## 8. JPQL Constructor Expression: DTO Projection

This is the standard choice for reports with a stable output schema.

### 8.1. Defining a DTO Record

```java
package example.sales.reporting;

import example.sales.OrderStatus;

public record StatusCountRow(
    OrderStatus status,
    Long orderCount
) {}
```

### 8.2. JPQL `select new ...`

```java
List<StatusCountRow> rows = em.createQuery(
        "select new example.sales.reporting.StatusCountRow(" +
        "    o.status, count(o)) " +
        "from SalesOrder o " +
        "where o.tenantId = :tenant " +
        "group by o.status",
        StatusCountRow.class)
    .setParameter("tenant", tenantId)
    .getResultList();
```

### 8.3. Requirements

- A JPQL constructor expression requires a fully qualified class name per standard syntax (`package.ClassName`).
- The DTO must have a **constructor matching parameter count, order, and types**. Java records provide an auto-generated canonical constructor that fits.
- The DTO class does not need `@Entity`.
- Returned values are projection results, not managed entity instances.
- Do not assume a constructor expression maps by parameter names like Jackson JSON mapping.

### 8.4. Order List DTO Example

```java
public record OrderListRow(
    Long id,
    String code,
    String customerName,
    BigDecimal totalAmount,
    String currency,
    Instant createdAt
) {}
```

```java
List<OrderListRow> page = em.createQuery(
        "select new example.sales.reporting.OrderListRow(" +
        "    o.id, o.orderCode, c.displayName, " +
        "    o.totalAmount, o.currencyCode, o.createdAt) " +
        "from SalesOrder o " +
        "join o.customer c " +
        "where o.tenantId = :tenant " +
        "order by o.createdAt desc, o.id desc",
        OrderListRow.class)
    .setParameter("tenant", tenantId)
    .setMaxResults(50)
    .getResultList();
```

Selects only the columns needed to render the list; avoids hydrating full `SalesOrder`/`Customer` entities. Ordering by `createdAt, id` stabilizes sorting when multiple orders share a timestamp.

### 8.5. Constructor Expressions Do Not Automatically Make Queries Optimal

DTOs narrow selected columns, yet the DB still has to filter, sort, join, and aggregate. If an index is missing or a join multiplies rows, DTOs alone do not solve everything. Optimizing **returned data shape** and **execution plans** are related yet distinct tasks.

## 9. Spring Data JPA Projections

If a project uses Spring Data JPA, additional repository-specific options exist. These are **not** part of standard Jakarta Persistence.

### 9.1. Interface-Based Projections

```java
public interface OrderSummaryView {
    Long getId();
    String getOrderCode();
    BigDecimal getTotalAmount();
}
```

Example repository:

```java
public interface OrderRepository
        extends JpaRepository<SalesOrder, Long> {

    List<OrderSummaryView> findByTenantIdAndStatus(
        String tenantId, OrderStatus status);
}
```

With **closed projections** consisting of getters matching entity properties, Spring Data JPA can optimize selected fields using `Tuple`-backed proxy mapping; exact behavior depends on query type, nested properties, and Spring Data version.

### 9.2. Nested Projections Can Pull In Large Joins

If an interface declares:

```java
CustomerView getCustomer();
```

accessing the nested projection can trigger joins and materialize more fields than expected. Do not treat nested projections as a guarantee of "selecting strictly 2 SQL columns" across all versions.

### 9.3. Class/Record-Based Projections

```java
public record OrderCard(
    Long id,
    String orderCode,
    BigDecimal totalAmount
) {}
```

Spring Data supports constructor-based DTO projections when eligible, yet query derivation, explicit `@Query`, constructor names, and JPQL rewriting obey framework rules. For complex aggregate queries, **writing an explicit constructor expression** is usually easier to control.

### 9.4. Interface Projections for Aggregates

```java
public interface StatusCountView {
    OrderStatus getStatus();
    Long getOrderCount();
}
```

```java
@Query("""
    select o.status as status,
           count(o) as orderCount
    from SalesOrder o
    where o.tenantId = :tenantId
    group by o.status
    """)
List<StatusCountView> countByStatus(
    @Param("tenantId") String tenantId);
```

Aliases in `SELECT` must match getter/property names for projection binding to work, unlike DTO constructor projections which map by argument order.

### 9.5. Dynamic Projections

Some Spring Data repository methods accept `Class<T>` to select the projection type at the call site:

```java
<T> List<T> findByStatus(OrderStatus status, Class<T> type);
```

Use only when multiple projections genuinely serve the same use case; never expose a public API accepting an arbitrary user-controlled class. Query plans, association loading, and generated SQL must still be verified.

### 9.6. Entity vs. Interface vs. Record

| Approach | Advantages | Cautions |
|---|---|---|
| Entity | Identity/lifecycle, easy mutation | Excess data, context/memory, N+1 |
| Scalar | Compact for one metric | Little metadata / hard to extend |
| `Object[]` | Simple, arbitrary queries | Index casting, brittle |
| `Tuple` | Alias/type access | String aliases, persistence-centric |
| DTO/record | Explicit types, immutable, REST-friendly | Constructor/type compatibility |
| Spring interface | Concise for simple projections | Proxies/aliases/nested joins, framework-specific |
| Native SQL mapped DTO | Full SQL dialect features | Harder to port, needs result mapping |

## 10. Aggregate Functions in JPQL

JPQL provides standard aggregate functions:

| Function | Meaning | Notable Return Type |
|---|---|---|
| `COUNT(x)` | Counts non-NULL values of expression | `Long` |
| `COUNT(DISTINCT x)` | Counts distinct non-NULL values | `Long` |
| `SUM(x)` | Sum of numeric expression | Depends on numeric Java type |
| `AVG(x)` | Average of numeric expression | `Double` per JPQL |
| `MIN(x)` | Minimum value | Input expression type |
| `MAX(x)` | Maximum value | Input expression type |

### 10.1. `COUNT`

```java
Long paidOrders = em.createQuery(
        "select count(o) from SalesOrder o " +
        "where o.tenantId = :tenant " +
        "and o.status = :status",
        Long.class)
    .setParameter("tenant", tenantId)
    .setParameter("status", OrderStatus.PAID)
    .getSingleResult();
```

Counts **orders**, not rows of `order_items`.

### 10.2. `SUM`

```java
BigDecimal revenue = em.createQuery(
        "select sum(o.totalAmount) " +
        "from SalesOrder o " +
        "where o.tenantId = :tenant " +
        "and o.currencyCode = :currency " +
        "and o.status = :status",
        BigDecimal.class)
    .setParameter("tenant", tenantId)
    .setParameter("currency", "VND")
    .setParameter("status", OrderStatus.PAID)
    .getSingleResult();
```

For a `BigDecimal` attribute, `SUM` has type `BigDecimal` per JPQL aggregate type rules.

### 10.3. `SUM` Can Return NULL When There Is No Data

If no orders match the condition, `SUM` (unlike `COUNT`) usually returns `null`. Do not write:

```java
revenue.add(extraAmount); // NPE if revenue is null
```

Instead:

```java
BigDecimal total =
    revenue == null ? BigDecimal.ZERO : revenue;
```

or use `COALESCE` in the query with an appropriate type:

```java
BigDecimal total = em.createQuery(
        "select coalesce(sum(o.totalAmount), :zero) " +
        "from SalesOrder o " +
        "where o.tenantId = :tenant",
        BigDecimal.class)
    .setParameter("zero", BigDecimal.ZERO)
    .setParameter("tenant", tenantId)
    .getSingleResult();
```

Provider/driver type mapping for aggregates and `COALESCE` should be tested when using native SQL or custom numeric types.

### 10.4. `AVG` and Monetary Precision

JPQL `AVG` returns `Double`, even when the numeric input is `BigDecimal`. If a report requires **exact monetary average under decimal rules**, consider fetching `SUM` and `COUNT` and dividing using `BigDecimal` with an explicit `RoundingMode`.

For example:

```java
BigDecimal average = count == 0L
    ? BigDecimal.ZERO
    : sum.divide(
        BigDecimal.valueOf(count),
        2,
        RoundingMode.HALF_UP);
```

Do not carelessly call `new BigDecimal(doubleValue)`, which can carry binary floating-point representation errors. `RoundingMode` must follow product monetary rules rather than picking one mode arbitrarily for every domain.

### 10.5. `MIN` and `MAX`

Example getting earliest/latest order timestamps:

```java
List<Object[]> result = em.createQuery(
        "select min(o.createdAt), max(o.createdAt) " +
        "from SalesOrder o " +
        "where o.tenantId = :tenant",
        Object[].class)
    .setParameter("tenant", tenantId)
    .getResultList();
```

If no data exists, `MIN`/`MAX` expressions can return `NULL`. Prefer DTO/tuple when the report needs additional columns and long-term maintainability.

### 10.6. `COUNT(DISTINCT ...)`

```java
Long customerCount = em.createQuery(
        "select count(distinct o.customer.id) " +
        "from SalesOrder o " +
        "where o.tenantId = :tenant",
        Long.class)
    .setParameter("tenant", tenantId)
    .getSingleResult();
```

Counts distinct customers with at least one order, not distinct orders. When choosing a metric, state the counting unit clearly.

## 11. `GROUP BY`: Each Group Corresponds to One Report Row

`GROUP BY` collapses rows sharing the same group key and computes aggregates per group.

### 11.1. Total Revenue per Customer

DTO:

```java
package example.sales.reporting;

public record CustomerRevenueRow(
    Long customerId,
    String customerName,
    Long orderCount,
    BigDecimal revenue
) {}
```

JPQL:

```java
List<CustomerRevenueRow> report = em.createQuery(
        "select new example.sales.reporting.CustomerRevenueRow(" +
        "    c.id, c.displayName, count(o), sum(o.totalAmount)) " +
        "from SalesOrder o " +
        "join o.customer c " +
        "where o.tenantId = :tenant " +
        "and o.currencyCode = :currency " +
        "and o.status = :paid " +
        "and o.createdAt >= :from " +
        "and o.createdAt < :to " +
        "group by c.id, c.displayName " +
        "order by sum(o.totalAmount) desc, c.id asc",
        CustomerRevenueRow.class)
    .setParameter("tenant", tenantId)
    .setParameter("currency", "VND")
    .setParameter("paid", OrderStatus.PAID)
    .setParameter("from", fromInclusive)
    .setParameter("to", toExclusive)
    .getResultList();
```

### 11.2. Why Group by `c.id, c.displayName`?

Two different customers can share the same `displayName`. Grouping by display name alone can mistakenly merge two people. Grouping by stable ID preserves identity, with the name serving as supplementary display info.

### 11.3. Non-Aggregate Expressions Must Be Valid Under `GROUP BY`

In a grouped query, fields not wrapped in an aggregate that appear in select/order expressions must obey JPQL/SQL `GROUP BY` rules. Do not arbitrarily select:

```sql
SELECT customer_id, order_code, SUM(total_amount)
FROM sales_orders
GROUP BY customer_id;
```

`order_code` is not uniquely determined within each customer group. Some databases reject the query, while others have extensions picking an ambiguous value. If you need "the latest order code", define it explicitly with a subquery/window or a separate query rather than picking an arbitrary column.

### 11.4. Entity vs. Scalar Group Keys

Some JPQL forms allow grouping by an entity path such as `group by o.customer`, yet portability/performance considerations arise when the provider expands entity columns, especially with serialized/LOB/eager fields. For durable reports, it is usually clearer to group by `customer.id` and the scalar attributes needed for display.

### 11.5. `GROUP BY` Does Not Sort Automatically

Grouped rows have no guaranteed presentation order unless the query specifies `ORDER BY`. If the UI wants top revenue, add `order by sum(...) desc` and a stable tie-breaker.

## 12. `WHERE` and `HAVING`: Filtering Before and After Aggregation

`WHERE` filters **input rows** before grouping; `HAVING` filters **groups after aggregation**.

Example: customers with at least 5 `PAID` orders in the month.

```java
List<CustomerRevenueRow> report = em.createQuery(
        "select new example.sales.reporting.CustomerRevenueRow(" +
        "    c.id, c.displayName, count(o), sum(o.totalAmount)) " +
        "from SalesOrder o join o.customer c " +
        "where o.tenantId = :tenant " +
        "and o.status = :paid " +
        "and o.currencyCode = :currency " +
        "and o.createdAt >= :from " +
        "and o.createdAt < :to " +
        "group by c.id, c.displayName " +
        "having count(o) >= :minimum " +
        "order by sum(o.totalAmount) desc",
        CustomerRevenueRow.class)
    .setParameter("tenant", tenantId)
    .setParameter("paid", OrderStatus.PAID)
    .setParameter("currency", "VND")
    .setParameter("from", fromInclusive)
    .setParameter("to", toExclusive)
    .setParameter("minimum", 5L)
    .getResultList();
```

### 12.1. Do Not Put Aggregate Predicates in `WHERE`

Wrong:

```sql
WHERE COUNT(*) >= 5
```

Right:

```sql
HAVING COUNT(*) >= 5
```

### 12.2. Filtering Status in `WHERE` Changes the Metric

With `where status = PAID`, `COUNT(o)` counts **only paid orders**. If you want one group row containing both paid count and cancelled count, do not filter to only one status in `WHERE`; use conditional aggregation.

### 12.3. `HAVING` Does Not Replace Tenant Conditions

Tenant scoping and date ranges belong in `WHERE`/join restrictions to restrict rows upfront. Never load cross-tenant data into aggregates and plan to filter out groups at the application layer.

### 12.4. Performance

`WHERE` predicates reduce rows prior to grouping, letting the optimizer use indexes. `HAVING` normally has to compute aggregate state before filtering groups. Never use `HAVING` in place of `WHERE` for filters that can be applied early.

## 13. Conditional Aggregation with `CASE WHEN`

A dashboard wants all statuses on the same row:

```text
tenant=A, paid=120, shipped=90, cancelled=8, total=250
```

A commonly portable approach uses `SUM(CASE WHEN ... THEN ... ELSE ... END)`.

### 13.1. Per-Tenant Example

DTO:

```java
public record OrderStatusCounters(
    String tenantId,
    Long totalOrders,
    Long paidOrders,
    Long shippedOrders,
    Long cancelledOrders
) {}
```

JPQL:

```java
List<OrderStatusCounters> counters = em.createQuery(
        "select new example.sales.reporting.OrderStatusCounters(" +
        "    o.tenantId, " +
        "    count(o), " +
        "    sum(case when o.status = :paid " +
        "        then 1L else 0L end), " +
        "    sum(case when o.status = :shipped " +
        "        then 1L else 0L end), " +
        "    sum(case when o.status = :cancelled " +
        "        then 1L else 0L end)) " +
        "from SalesOrder o " +
        "where o.tenantId = :tenant " +
        "group by o.tenantId",
        OrderStatusCounters.class)
    .setParameter("tenant", tenantId)
    .setParameter("paid", OrderStatus.PAID)
    .setParameter("shipped", OrderStatus.SHIPPED)
    .setParameter("cancelled", OrderStatus.CANCELLED)
    .getResultList();
```

JPQL `CASE` and numeric `SUM` support depends on spec/provider; when using specific dialects or older providers, verify generated SQL and constructor types with integration tests. With `Long` inputs, `SUM` typically returns `Long` per JPQL numeric aggregation rules.

### 13.2. Zero Orders Can Yield No Group Row

If a tenant has no orders yet, grouping by `tenantId` on `SalesOrder` can return an empty list rather than a row of all zeros. The service should synthesize a default metrics row or start from a `Tenant` entity with a `LEFT JOIN` when listing tenants with zero orders.

### 13.3. Computing Ratios

When `totalOrders` is 0, avoid division by zero:

```java
double paidRate = totalOrders == 0L
    ? 0.0
    : (double) paidOrders / totalOrders;
```

If the API displays percentages, define rounding/scale clearly and never mix 0–1 ratios with 0–100 percentages.

### 13.4. A Single Aggregate Query Can Still Be Heavy

Conditional aggregation may need to scan all orders matching the tenant/time window. One round trip does not equal low DB cost; indexes, filters, and actual row counts still must be evaluated.

## 14. `COALESCE`, `NULL`, and Aggregate Semantics

SQL aggregate `NULL` semantics directly affect dashboards.

### 14.1. `COUNT(*)` Differs from `COUNT(column)`

In SQL:

```sql
COUNT(*)               -- counts rows
COUNT(discount_amount) -- counts rows where discount_amount is NOT NULL
```

If there are 100 orders and 30 lack a discount, `COUNT(discount_amount)` can be 70.

In JPQL, `count(o)` counts entity rows in the query; `count(o.optionalField)` excludes `NULL` field values. Do not interchange these when the metric is "order count".

### 14.2. `SUM` and `AVG` Ignore `NULL` Inputs

`SUM(discount_amount)` does not treat `NULL` as a discount amount, though a specific business rule may want `NULL` treated as zero. `coalesce(o.discountAmount, :zero)` makes intent explicit when the property exists.

### 14.3. No Matching Rows

`COUNT` = 0, `SUM`/`AVG`/`MIN`/`MAX` = `NULL` in ungrouped aggregate results when no input rows match. Grouped queries may return zero result rows.

### 14.4. Do Not Equate `NULL` and Zero by Default

- **Zero revenue**: data confirmed the total value is 0.
- **NULL**: the metric has no data, does not apply, or has not been computed, depending on source.

In accounting dashboards, distinguishing the two states can be critical. `COALESCE` keeps APIs tidy, yet should be chosen by business rule rather than blindly turning every `NULL` into 0.

## 15. `JOIN` in Aggregates: An Easily Overlooked Source of Error

Suppose:

```text
Order #1 total=100, items: A, B, C (3 lines)
Order #2 total=200, items: D (1 line)
```

If you run:

```sql
SELECT SUM(o.total_amount)
FROM sales_orders o
JOIN order_items i
  ON i.order_id = o.id;
```

the result is **500**, not 300:

```text
Order #1 total 100 appears 3 times
Order #2 total 200 appears 1 time
SUM = 100 + 100 + 100 + 200 = 500
```

### 15.1. Equivalent Mistake in JPQL

```java
BigDecimal revenue = em.createQuery(
        "select sum(o.totalAmount) " +
        "from SalesOrder o join o.items i",
        BigDecimal.class)
    .getSingleResult();
```

Since `o.totalAmount` is an **order-grain** amount, joining `items` multiplies rows to the **item grain**. The aggregate sums over the joined result and does not know an order should be counted only once.

### 15.2. Do Not "Fix" with `SUM(DISTINCT totalAmount)`

If two different orders both have `totalAmount=100`, `SUM(DISTINCT o.totalAmount)` adds 100 only once. `DISTINCT` applies to the **amount value**, not order identity. This bug easily slips past small tests.

### 15.3. Three Solutions Depending on the Metric

**Solution A — Compute revenue from the orders table without joining items:**

```java
"select sum(o.totalAmount) from SalesOrder o " +
"where o.tenantId = :tenant and o.status = :paid"
```

**Solution B — If filtering "has item SKU X", use `EXISTS` so order rows are not multiplied:**

```java
BigDecimal revenue = em.createQuery(
        "select sum(o.totalAmount) " +
        "from SalesOrder o " +
        "where o.tenantId = :tenant " +
        "and exists (" +
        "    select i.id from OrderItem i " +
        "    where i.order = o and i.sku = :sku" +
        ")",
        BigDecimal.class)
    .setParameter("tenant", tenantId)
    .setParameter("sku", sku)
    .getSingleResult();
```

**Solution C — If the metric is item revenue, compute over items:**

```java
BigDecimal itemRevenue = em.createQuery(
        "select sum(i.unitPrice * i.quantity) " +
        "from OrderItem i " +
        "join i.order o " +
        "where o.tenantId = :tenant " +
        "and o.status = :paid",
        BigDecimal.class)
    .setParameter("tenant", tenantId)
    .setParameter("paid", OrderStatus.PAID)
    .getSingleResult();
```

Arithmetic in JPQL and numeric result typing must be checked against your provider/driver, especially when mixing `BigDecimal` and integral fields. Also, `itemRevenue` may differ from `order.totalAmount` if order totals include shipping, tax, discounts, or rounding.

### 15.4. Distinguish Grain

- **Order grain**: each row is one order.
- **Item grain**: each row is one line item.
- **Customer grain**: one result row per customer.
- **Daily grain**: one result row per day.

Before writing `JOIN` and `SUM`, state **the metric's grain**. Never sum an order-level measure after shifting to item grain without adjusting.

## 16. `COUNT` After a Join: Counting Orders or Line Items?

Suppose `Order#1` has 3 items and `Order#2` has 1 item.

```java
Long joinedCount = em.createQuery(
        "select count(o) " +
        "from SalesOrder o join o.items i",
        Long.class)
    .getSingleResult();
```

The result can be 4 because it counts joined rows, **not 2 orders**.

### 16.1. Counting Distinct Orders

```java
Long distinctOrders = em.createQuery(
        "select count(distinct o.id) " +
        "from SalesOrder o join o.items i",
        Long.class)
    .getSingleResult();
```

Result is 2 in this example.

### 16.2. Why `COUNT(DISTINCT)` Is Still Sometimes Not Enough

It solves **counting order IDs**, yet does not fix multiplied `SUM(o.totalAmount)`. Each metric must be designed for its grain.

### 16.3. Counting Items

If the metric is line-item count:

```java
Long itemCount = em.createQuery(
        "select count(i) from OrderItem i " +
        "join i.order o " +
        "where o.tenantId = :tenant",
        Long.class)
    .setParameter("tenant", tenantId)
    .getSingleResult();
```

### 16.4. Total Quantity Differs from Item Row Count

`COUNT(i)` counts line-item rows; `SUM(i.quantity)` sums total product quantity. One item row with quantity 7 is one item row yet seven units sold. Pick the right metric.

## 17. `LEFT JOIN` and Zero-Data Groups

A report may need **even customers with no orders**. Starting from `SalesOrder` and inner-joining `Customer` drops customers without orders.

### 17.1. Start from `Customer`

Assume `Customer` has a reverse collection:

```java
@OneToMany(mappedBy = "customer")
private List<SalesOrder> orders;
```

JPQL:

```java
List<Tuple> rows = em.createQuery(
        "select c.id as customerId, " +
        "       c.displayName as customerName, " +
        "       count(o.id) as orderCount " +
        "from Customer c " +
        "left join c.orders o " +
        "group by c.id, c.displayName",
        Tuple.class)
    .getResultList();
```

Customers without orders get `orderCount=0` because `COUNT(o.id)` ignores `NULL`. Using `COUNT(c)` would still count the outer row containing `c` as 1—an inaccurate order metric.

### 17.2. Conditions on Joined Entities in `WHERE`

```java
"from Customer c left join c.orders o " +
"where o.status = :paid"
```

The `o.status=:paid` condition in `WHERE` filters out rows where `o=NULL`, dropping customers without orders and defeating the `LEFT JOIN`.

### 17.3. Move the Filter into `ON`

With JPQL supporting join conditions:

```java
List<Tuple> rows = em.createQuery(
        "select c.id as customerId, " +
        "       count(o.id) as paidOrderCount " +
        "from Customer c " +
        "left join c.orders o on o.status = :paid " +
        "group by c.id",
        Tuple.class)
    .setParameter("paid", OrderStatus.PAID)
    .getResultList();
```

The condition in `ON` restricts **matched orders** while keeping customers with no matches.

### 17.4. Tenant Boundaries Remain Mandatory

In a multi-tenant model, `Customer` also needs appropriate tenant scoping. If a customer could have orders across tenants or reverse collections span outside a tenant, the `ON` filter must include the tenant restriction for orders, and root `Customer` must also be scoped to the authorized tenant. Do not arbitrarily dump tenant filters on joined tables into `WHERE` without checking `LEFT JOIN` semantics.

### 17.5. Zero Rows When No Root `Customer` Exists

`LEFT JOIN` preserves rows only on the **root side**. If root `Customer` has zero matching records, the query still returns 0 rows rather than fabricating a "grand total zero" row.

## 18. Joining Multiple Collections: Unintended Row Multiplication

Suppose each `SalesOrder` has:

```text
3 OrderItem
2 PaymentAttempt
```

If a query does:

```sql
FROM sales_orders o
JOIN order_items i ON i.order_id = o.id
JOIN payment_attempts p ON p.order_id = o.id
```

each order can generate **3 × 2 = 6 rows**. In `SUM(i.quantity)`, each item's quantity is summed **twice**; in `SUM(p.amount)`, each payment attempt is summed **three times**.

### 18.1. Two 1:N Relationships Are Not Two Independent Dimensions

Joining child table A and child table B on the same parent connects them only via `parent_id`; the database produces pairs of child combinations. If you need item totals and payment totals, never sum both directly on a flat joined dataset.

### 18.2. Solution Using Pre-Aggregation

In native SQL:

```sql
WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity) AS item_quantity
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(amount) AS paid_amount
    FROM payment_attempts
    WHERE state = 'CAPTURED'
    GROUP BY order_id
)
SELECT
    o.id,
    COALESCE(i.item_quantity, 0) AS item_quantity,
    COALESCE(p.paid_amount, 0) AS paid_amount
FROM sales_orders o
LEFT JOIN item_totals i ON i.order_id = o.id
LEFT JOIN payment_totals p ON p.order_id = o.id
WHERE o.tenant_id = :tenant_id;
```

Here, each child table is aggregated **down to one row per `order_id` before joining**, avoiding a Cartesian product between the two sets. This is a PostgreSQL/native SQL example; adjust syntax/parameter binding per DB/provider.

### 18.3. Solution Using Separate Queries

For small dashboards, running two independent grouped queries and merging results by `orderId`/`customerId` in the application can be clearer and faster than one highly complex query. Understand transaction isolation/snapshots when figures across both queries must be consistent.

### 18.4. Solution Using an Aggregate Ledger

In finance, a canonical data source such as a payment ledger can be chosen to calculate `capturedAmount` rather than deriving it across multiple relational tables that do not directly model revenue. That is a domain-model decision prior to query optimization.

### 18.5. Grain Checklist

Before every `SUM`/`COUNT` after a join, ask:

- At what grain does the source metric live?
- How many times can the join multiply each source row?
- Does `DISTINCT` on an identifier fix the right kind of metric?
- Can `EXISTS` replace the join when only checking existence?
- Can children be pre-aggregated first?
- Is `COUNT DISTINCT` on entity identity needed instead of counting joined rows?

## 19. Projections with `DISTINCT`: When Is It Useful?

`DISTINCT` removes duplicate results across **selected values**; it does not resolve every semantic data duplication.

### 19.1. Distinct Customer IDs

```java
List<Long> customerIds = em.createQuery(
        "select distinct o.customer.id " +
        "from SalesOrder o " +
        "where o.tenantId = :tenant",
        Long.class)
    .setParameter("tenant", tenantId)
    .getResultList();
```

A customer with 20 orders appears only once.

### 19.2. Distinct Display Names Is the Wrong Identity

```java
"select distinct c.displayName from Customer c"
```

gives distinct names, not distinct customers. Two people sharing a name get merged. Select `c.id` when the requirement is distinct customer entities.

### 19.3. `DISTINCT` After a Join Has a Cost

The database may have to sort/hash to remove duplicates. If you only want to check child existence, `EXISTS` expresses it more cleanly. Do not "sprinkle `DISTINCT`" to mask flawed join designs.

### 19.4. Constructor DTOs and `DISTINCT`

JPQL can place `distinct` before a constructor expression where supported by the provider:

```java
"select distinct new example.sales.reporting.OrderListRow(" +
"o.id, o.orderCode, c.displayName, " +
"o.totalAmount, o.currencyCode, o.createdAt) " +
"from SalesOrder o join o.customer c"
```

Yet if you join to-many and select only order-level fields, late deduplication raises cost and breaks pagination. Prefer fixing the join or using `EXISTS` for business predicates.

## 20. Daily, Weekly, and Monthly Reports: Timezone-Aware Time Buckets

A "daily revenue" dashboard might appear to be just `GROUP BY DATE(created_at)`. However, a **business day** depends on timezone.

### 20.1. Why Does Timezone Matter?

`2026-10-01T18:30:00Z` in Vietnam (UTC+7) is `2026-10-02 01:30`. Grouped by UTC date, the order falls on Oct 1; grouped by Vietnam time, it falls on Oct 2.

**Define the reporting day before writing SQL**:

- Which timezone: UTC, tenant's configured zone, branch, or customer local zone?
- Which boundary timestamps belong to the range?
- Does that timezone observe daylight saving time?
- Use payment timestamp or order creation timestamp?
- How are late-arriving / backdated records handled?

### 20.2. Half-Open Interval `[from, to)`

In Java:

```java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

LocalDate fromDay = LocalDate.of(2026, 10, 1);
LocalDate toDayExclusive = LocalDate.of(2026, 11, 1);

Instant from = fromDay.atStartOfDay(zone).toInstant();
Instant to = toDayExclusive.atStartOfDay(zone).toInstant();
```

JPQL filter:

```java
"where o.createdAt >= :from " +
"and o.createdAt < :to"
```

Do not use `BETWEEN` with a hand-computed `"23:59:59.999"` because precisions vary and boundary bugs arise. In DST timezones, a day's length can differ from 24 hours; convert local dates to instants properly.

### 20.3. Date Bucketing in PostgreSQL

If `created_at` is `timestamptz`:

```sql
SELECT
    (created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS local_day,
    COUNT(*) AS order_count,
    SUM(total_amount) AS revenue
FROM sales_orders
WHERE tenant_id = :tenant_id
  AND currency_code = :currency
  AND status = 'PAID'
  AND created_at >= :from_utc
  AND created_at < :to_utc
GROUP BY local_day
ORDER BY local_day;
```

This is PostgreSQL-specific SQL. Other DBs have different date/time functions and timezone conversion syntax. The `WHERE` condition uses UTC instants computed from local boundaries so indexes on `created_at` remain usable; avoid wrapping the column in a function inside `WHERE` predicates whenever possible.

### 20.4. Standard JPQL Has Limited Time Bucketing Depending on Version/Provider

Some JPQL versions support datetime extraction functions, and providers may allow `FUNCTION('date_trunc', ...)`. However, when you need calendar weeks, fiscal quarters, timezone conversions, or date series, **native SQL / reporting views** are usually more transparent. Do not write `function('date_trunc', ...)` and claim it is portable across all RDBMSs.

### 20.5. Days Without Transactions

`GROUP BY date` emits rows only for days **with data**. Dashboards typically want seven consecutive days including zero days. Options:

- Calendar/date dimension with a `LEFT JOIN` to the aggregate.
- Native SQL `generate_series` on PostgreSQL.
- Or having the application generate the expected date list and fill zeros for missing buckets per metric semantics.

Do not insert zero rows blindly when a metric is unknown/unavailable rather than confirmed zero.

### 20.6. ISO Weeks, Months, and Fiscal Calendars

"Week 1" depends on ISO week/year semantics; a week at the end of December can belong to the next ISO week-year. Fiscal quarters may not start in January. A calendar dimension or domain calendar library avoids ambiguous query logic.

### 20.7. Timezone Conversion Can Shift If a Tenant Changes Timezones

If a tenant updates its configured timezone, should historical reports retain the old day boundaries? Some systems store the reporting timezone/cutoff as versioned business configuration. That is a distinct requirement not solved by `created_at` alone.

## 21. Monetary Reporting: Currency, Rounding, Refunds, and Snapshots

`SUM(totalAmount)` queries are accurate only when `totalAmount` carries uniform meaning and units.

### 21.1. Never Sum Different Currencies

Wrong:

```sql
SELECT SUM(total_amount)
FROM sales_orders;
```

when VND, USD, and EUR coexist in the same table.

At minimum, group/filter by currency:

```java
public record RevenueByCurrency(
    String currencyCode,
    BigDecimal revenue
) {}
```

```java
List<RevenueByCurrency> rows = em.createQuery(
        "select new example.sales.reporting.RevenueByCurrency(" +
        "    o.currencyCode, sum(o.totalAmount)) " +
        "from SalesOrder o " +
        "where o.tenantId = :tenant " +
        "and o.status = :paid " +
        "group by o.currencyCode",
        RevenueByCurrency.class)
    .setParameter("tenant", tenantId)
    .setParameter("paid", OrderStatus.PAID)
    .getResultList();
```

### 21.2. Currency Conversion Requires an Exchange Rate Policy

A consolidated report in VND must define:

- Rate at order creation, payment, or settlement time?
- Rate source and version.
- Currency-specific rounding rules.
- Whether converted amounts are stored as snapshots or calculated dynamically.
- Which rate applies to refunds?

Never use today's exchange rate to recompute history if the domain requires booked amounts.

### 21.3. Gross Revenue vs. Net Revenue

`status = PAID` alone does not distinguish:

- Captured paid amount.
- Completed refunds.
- Partial refunds.
- Chargebacks.
- Discounts/taxes/shipping.
- Gift cards or store credits.

For accounting use cases, a `payment_ledger` or revenue-recognition read model is usually truer than simple order status.

### 21.4. Quantities and Units

`SUM(i.quantity)` sums validly only across compatible units; an item measured in "kg" and another in "pieces" cannot be summed into one meaningful "units sold" metric without grouping by UOM or converting.

### 21.5. Average Order Value

If `AOV = total revenue / paid order count`, avoid counting item rows instead of orders. For money, divide using `BigDecimal`/rounding policy. Clearly define the denominator: `PAID` orders, unique completed checkouts, or payment events?

### 21.6. Compute from Snapshots to Avoid Mutating History

If current product prices change, historical revenue reports must use `OrderItem.unitPriceAtPurchase` or an immutable captured amount, rather than joining `Product.currentPrice` and multiplying by quantity.

**Performance cannot rescue figures from the wrong source.** Choose the right grain and source of truth before optimizing projections.

## 22. Paginating Regular Reports vs. `GROUP BY` Reports

An order list can use:

```java
query.setFirstResult(100);
query.setMaxResults(50);
```

However, for grouped reports, the paginated items are **the groups**, not raw input orders.

### 22.1. Pagination on Aggregate Results

Example:

```java
TypedQuery<CustomerRevenueRow> query =
    em.createQuery(
        "select new example.sales.reporting.CustomerRevenueRow(" +
        "c.id, c.displayName, count(o), sum(o.totalAmount)) " +
        "from SalesOrder o join o.customer c " +
        "where o.tenantId = :tenant " +
        "and o.status = :paid " +
        "group by c.id, c.displayName " +
        "order by sum(o.totalAmount) desc, c.id asc",
        CustomerRevenueRow.class);

query.setParameter("tenant", tenantId);
query.setParameter("paid", OrderStatus.PAID);
query.setFirstResult(0);
query.setMaxResults(20);

List<CustomerRevenueRow> firstPage = query.getResultList();
```

### 22.2. Do Not Use `COUNT(o)` as Total Pages of a Grouped Report

A query grouped by customer returns 1 row/customer. `COUNT(o)` counts orders, not group rows. To get total groups (customers with paid orders):

```java
Long totalCustomers = em.createQuery(
        "select count(distinct o.customer.id) " +
        "from SalesOrder o " +
        "where o.tenantId = :tenant " +
        "and o.status = :paid",
        Long.class)
    .setParameter("tenant", tenantId)
    .setParameter("paid", OrderStatus.PAID)
    .getSingleResult();
```

This count fits **when there is no `HAVING` clause on aggregates** and root filters match. With `HAVING`, the count must be evaluated after the group condition, typically via a native subquery/CTE or another counting strategy.

### 22.3. Stable Pagination Needs a Tie-Breaker

If two customers have identical revenue:

```sql
ORDER BY revenue DESC
```

does not guarantee deterministic order between the two groups. Add `customer_id ASC` so results are predictable:

```sql
ORDER BY revenue DESC, customer_id ASC
```

### 22.4. `OFFSET` Over Aggregate Results Can Still Be Expensive

The database may have to aggregate and sort very many groups before skipping `OFFSET`. With millions of customers, consider batch exports, keyset/seek on metric+ID (where applicable), or precomputed summary tables.

### 22.5. Total Group Count Can Shift During Pagination

Real-time reports can change between page 1 and page 2. Do not promise snapshot consistency if each HTTP request runs a fresh transaction under normal isolation. For reproducible reports, use a report run / snapshot token / cutoff.

## 23. Keyset Pagination for Large Lists

For a sorted order list:

```text
ORDER BY created_at DESC, id DESC
```

instead of `OFFSET 100000`, use a seek condition:

```java
List<OrderListRow> next = em.createQuery(
        "select new example.sales.reporting.OrderListRow(" +
        "o.id, o.orderCode, c.displayName, " +
        "o.totalAmount, o.currencyCode, o.createdAt) " +
        "from SalesOrder o join o.customer c " +
        "where o.tenantId = :tenant " +
        "and (o.createdAt < :lastTime " +
        "     or (o.createdAt = :lastTime and o.id < :lastId)) " +
        "order by o.createdAt desc, o.id desc",
        OrderListRow.class)
    .setParameter("tenant", tenantId)
    .setParameter("lastTime", lastCreatedAt)
    .setParameter("lastId", lastId)
    .setMaxResults(50)
    .getResultList();
```

### 23.1. Conditions

- Sort keys must be deterministic and stable for reproducible pagination.
- `createdAt`/`id` must not mutate mid-traversal.
- The cursor must carry the fields used in `ORDER BY` and snapshot filters if any.
- Candidate index: `(tenant_id, created_at DESC, id DESC)`.
- Clients must not tamper with tenant/cursor; validate/encode cursors per security policy.

### 23.2. Keyset for Top Aggregates Is Harder

When sorting by `SUM(revenue) DESC`, totals can change between requests. Keyset over aggregates may require snapshots or materialized results to avoid duplicating/dropping groups as revenue fluctuates.

### 23.3. Do Not Confuse Keyset with "Skipping Aggregation"

Seeking efficiently skips rows/groups in certain query shapes; if a report still needs to compute `SUM` over hundreds of millions of orders to determine rankings, the database still pays heavy aggregation cost. That is when summary tables or analytical stores are needed.

## 24. Criteria API: Typed Dynamic Projections

When users toggle arbitrary filters on and off, manually concatenating JPQL strings is error-prone. Criteria API builds a query AST.

### 24.1. Criteria DTO Projection

Suppose DTO:

```java
public record CustomerTotal(
    Long customerId,
    BigDecimal revenue
) {}
```

Criteria query:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<CustomerTotal> cq =
    cb.createQuery(CustomerTotal.class);

Root<SalesOrder> order = cq.from(SalesOrder.class);
Path<Long> customerId =
    order.get("customer").get("id");
Path<BigDecimal> amount = order.get("totalAmount");

cq.select(
    cb.construct(
        CustomerTotal.class,
        customerId,
        cb.sum(amount)
    )
);

cq.where(
    cb.equal(order.get("tenantId"), tenantId),
    cb.equal(order.get("status"), OrderStatus.PAID)
);

cq.groupBy(customerId);
cq.orderBy(cb.desc(cb.sum(amount)));

List<CustomerTotal> results =
    em.createQuery(cq).getResultList();
```

### 24.2. `cb.construct` Is a Constructor Projection

It constructs the DTO using constructor arguments in order, akin to JPQL `select new`; it does not make the DTO a managed entity.

### 24.3. `groupBy` / `having`

```java
Expression<Long> orderCount = cb.count(order);
cq.having(cb.ge(orderCount, 5L));
```

Ensure `cq.groupBy(customerId)` aligns with select expressions. Aggregation semantics remain SQL-based; Criteria API does not automatically prevent duplicated join rows.

### 24.4. Criteria `Tuple`

```java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<SalesOrder> root = cq.from(SalesOrder.class);

cq.multiselect(
    root.get("status").alias("status"),
    cb.count(root).alias("count")
);
cq.groupBy(root.get("status"));
```

Useful for report builders with dynamically chosen dimensions. For public APIs, convert `Tuple` to application-defined column descriptors/rows rather than returning JPA types directly.

### 24.5. Static Metamodel

`root.get("tenantId")` is still a string property name. If the project enables JPA static metamodel generation, `SalesOrder_.tenantId` reduces rename errors, requiring annotation processor setup.

### 24.6. Criteria Does Not Solve Every SQL Analytics Need

Window functions, recursive CTEs, `generate_series`, percentile distributions, and vendor-specific aggregates are usually much easier to express in native SQL or reporting read models than pure Jakarta Persistence Criteria.

## 25. Choosing JPQL vs. Native SQL

This is a trade-off among **expressiveness, portability, optimizability, and maintenance cost**.

| Criterion | JPQL/Criteria | Native SQL |
|---|---|---|
| Entity/attribute mapping references | Direct | Must use physical tables/columns |
| Basic projection, joins, `GROUP BY`/`HAVING` | Good | Good |
| Multi-database, minimal SQL-specific syntax | Usually advantageous | Needs SQL dialect strategy |
| Complex window functions / CTEs | Depends on version/provider extensions | Strong in supporting DBs |
| `date_trunc` / `generate_series` / timezone buckets | Usually provider-specific | Expressed directly per DB |
| Complex pre-aggregation | Possible via multiple JPQL queries / suitable subqueries | CTEs/subqueries express cleanly |
| Query plan tuning | Inspect provider-generated SQL | Direct SQL control |
| Result mapping | Convenient DTO/record/tuple | Requires result mapping / aliases / type conversion |
| DB-specific SQL optimizations | Limited | Actively uses optimizer features |

### 25.1. Do Not Pick Native SQL Just to Be "Faster"

A simple grouped JPQL query can compile to SQL equivalent to a native query and share the exact same execution plan. **Performance differences must be measured**, never assume "native is always faster".

### 25.2. When Native SQL Is Worth Using

- Multi-step pre-aggregation CTEs.
- Window functions for ranking / top-N per group.
- Conditional aggregation using DB-specific syntax.
- Timezone-aware date buckets, `generate_series` / calendar dimensions.
- Recursive hierarchy reports.
- DB-specific percentiles/medians/histograms.
- Materialized views or DB table functions.
- SQL hints / index-only plans when measured as necessary.

### 25.3. When JPQL Is Usually Better

- Querying data across 1–3 simple entities.
- DTO projections and single-dimension `COUNT`/`SUM` aggregates.
- Natural filters over entity attributes.
- Applications needing portability across database vendors.
- Staying consistent with entity field/relationship mappings.

### 25.4. Reading Lots of Data with Native Queries Still Has Cost

Native `SELECT *` over one million orders is not automatically better than JPQL `SELECT o`. You still need proper column selection, filters, aggregation, pagination, and data-access strategy.

## 26. Native SQL Returning DTOs: How to Map Results

With Jakarta Persistence:

```java
List<?> raw = em.createNativeQuery(
        "select status, count(*) from sales_orders " +
        "where tenant_id = ? " +
        "group by status")
    .setParameter(1, tenantId)
    .getResultList();
```

Multi-column results are typically returned as `Object[]` with JDBC/provider-specific numeric types. For instance, `COUNT(*)` may map to `BigInteger` or `Long` depending on the stack; avoid brittle arbitrary casts if code must remain portable.

### 26.1. `@SqlResultSetMapping`

To map data into a DTO, JPA offers `@SqlResultSetMapping` and `@ConstructorResult`.

```java
@SqlResultSetMapping(
    name = "CustomerRevenueMapping",
    classes = @ConstructorResult(
        targetClass =
            example.sales.reporting.CustomerRevenueRow.class,
        columns = {
            @ColumnResult(name = "customer_id", type = Long.class),
            @ColumnResult(name = "customer_name", type = String.class),
            @ColumnResult(name = "order_count", type = Long.class),
            @ColumnResult(name = "revenue", type = BigDecimal.class)
        }
    )
)
@Entity
public class SalesOrder {
    // Entity mapping...
}
```

Query:

```java
@SuppressWarnings("unchecked")
List<CustomerRevenueRow> rows =
    em.createNativeQuery(
        """
        SELECT
            c.id AS customer_id,
            c.display_name AS customer_name,
            COUNT(o.id) AS order_count,
            SUM(o.total_amount) AS revenue
        FROM sales_orders o
        JOIN customers c ON c.id = o.customer_id
        WHERE o.tenant_id = ?
          AND o.status = 'PAID'
        GROUP BY c.id, c.display_name
        """,
        "CustomerRevenueMapping")
    .setParameter(1, tenantId)
    .getResultList();
```

These are illustrative code fragments requiring the mapping annotation on a managed class recognized by the persistence unit; aliases, JDBC types, and constructor signatures must match. Casting/conversion should be verified for your provider/driver.

### 26.2. Native SQL Parameters

Bind parameters for **values** such as tenant, dates, and statuses. Never concatenate input:

```java
String sql =
    "where tenant_id = '" + userInput + "'";
```

as that creates SQL injection risks. JPA native SQL support for named parameters is not uniform across all providers; use positional parameters when portability is needed and verify syntax on your stack.

### 26.3. Dynamic `ORDER BY` Cannot Bind Column Names

You cannot pass an arbitrary column name into a bind parameter for the database to treat as an SQL identifier:

```sql
ORDER BY ?
```

If the UI selects a sort field, map from an **allowlist enum → trusted SQL fragment** in the application rather than concatenating raw user strings:

```java
String sortExpression = switch (sortKey) {
    case REVENUE -> "revenue DESC";
    case ORDER_COUNT -> "order_count DESC";
    case CUSTOMER_NAME -> "customer_name ASC";
};
```

Append a stable tie-breaker, validate direction, and never allow clients to send arbitrary SQL expressions.

### 26.4. DTOs Are Good for Read Models; Do Not Fake Entity Mappings

Do not map aggregate rows onto a fake `@Entity` with arbitrary or duplicated `@Id` values just to have JPA return an object type. Entities have identity/lifecycle semantics and can suffer identity-map collisions when group IDs are not unique. Use DTO/constructor mappings for report rows.

## 27. CTEs: Breaking Complex Reports into Clear Steps

Common Table Expressions (`WITH`) help express **pre-aggregation, filtering, and reconciliation**.

Example: customer revenue, quantity, and order count without multiplying rows:

```sql
WITH order_summary AS (
    SELECT
        o.id,
        o.customer_id,
        o.total_amount
    FROM sales_orders o
    WHERE o.tenant_id = :tenant_id
      AND o.status = 'PAID'
      AND o.currency_code = 'VND'
      AND o.created_at >= :from_utc
      AND o.created_at < :to_utc
),
item_summary AS (
    SELECT
        i.order_id,
        SUM(i.quantity) AS total_quantity
    FROM order_items i
    JOIN order_summary o ON o.id = i.order_id
    GROUP BY i.order_id
)
SELECT
    o.customer_id,
    COUNT(*) AS order_count,
    SUM(o.total_amount) AS revenue,
    COALESCE(SUM(i.total_quantity), 0) AS quantity
FROM order_summary o
LEFT JOIN item_summary i ON i.order_id = o.id
GROUP BY o.customer_id;
```

### 27.1. Why Are CTEs Useful?

`order_summary` preserves the exact **one row per order** grain, while `item_summary` preserves **one quantity row per order**. The final join is one-to-one on order ID, never multiplying by item rows.

### 27.2. Do Not Assume CTEs Are Faster Than Subqueries

PostgreSQL and other DBs differ across versions in CTE materialization vs. inlining optimizer behavior. CTEs primarily help **correctness and readability**; measure performance via execution plans.

### 27.3. Use Filter Pushdown

Placing tenant/status/date filters in `order_summary` shrinks the number of order IDs joined with items. Still, optimizers can rewrite queries; inspect actual plans and scanned rows.

### 27.4. When to Split into Multiple Queries?

If a dashboard has cards that do not share the same aggregation grain, 2–4 independent queries can be easier to cache, index, and optimize than one massive CTE. Keep snapshot consistency and transaction isolation in mind if card numbers must match at the exact same point in time.

## 28. Window Functions: Top-N, Ranking, and Running Totals

Some reports do not only group; they also **compare rows within a partition**.

### 28.1. Top 3 Customers by Revenue per Tenant

Illustrative SQL:

```sql
WITH revenue_per_customer AS (
    SELECT
        tenant_id,
        customer_id,
        SUM(total_amount) AS revenue
    FROM sales_orders
    WHERE status = 'PAID'
      AND currency_code = 'VND'
    GROUP BY tenant_id, customer_id
),
ranked AS (
    SELECT
        tenant_id,
        customer_id,
        revenue,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id
            ORDER BY revenue DESC, customer_id ASC
        ) AS position
    FROM revenue_per_customer
)
SELECT tenant_id, customer_id, revenue, position
FROM ranked
WHERE position <= 3
ORDER BY tenant_id, position;
```

### 28.2. `ROW_NUMBER` vs. `RANK` vs. `DENSE_RANK`

- `ROW_NUMBER()`: unique position, breaks ties by ordering.
- `RANK()`: ties receive the same rank, with gaps after ties.
- `DENSE_RANK()`: ties receive the same rank, without gaps.

If business rules want "top 3 positions", use `ROW_NUMBER` with a stable tie-breaker. If they want "all customers in the top 3 revenue tiers, including ties", `DENSE_RANK`/`RANK` have different semantics. Do not pick arbitrarily.

### 28.3. Daily Running Total

```sql
WITH daily AS (
    SELECT
        created_at::date AS day,
        SUM(total_amount) AS revenue
    FROM sales_orders
    WHERE tenant_id = :tenant_id
      AND status = 'PAID'
      AND currency_code = 'VND'
    GROUP BY created_at::date
)
SELECT
    day,
    revenue,
    SUM(revenue) OVER (
        ORDER BY day
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND CURRENT ROW
    ) AS cumulative_revenue
FROM daily
ORDER BY day;
```

Note: `created_at::date` in PostgreSQL depends on column type/session timezone; for `timestamptz`, bucket by **business timezone** as in Section 20 rather than defaulting to UTC/session.

### 28.4. Moving Average

```sql
AVG(revenue) OVER (
    ORDER BY day
    ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
)
```

this averages **the seven most recent daily rows**, not necessarily seven **calendar days** if zero-revenue days are missing. For a true 7-day moving average, generate a complete date series or apply appropriate frame semantics.

### 28.5. JPQL/Criteria Support Depends on Version/Provider

Hibernate HQL supports window-function extensions in certain versions; portable Jakarta Persistence JPQL should not be assumed to support every `OVER (PARTITION BY ...)`/CTE form. When a project values portability, isolate SQL analytics behind repository adapters and integration tests.

### 28.6. Query Plans

Window functions typically require sorting/partitioning, consuming memory and potentially spilling to disk on large datasets. Pre-aggregate prior to windowing and consider indexes where suitable.

## 29. Date Dimensions and Days Without Transactions

A daily report usually needs every day, including zero days.

### 29.1. PostgreSQL `generate_series`

```sql
WITH days AS (
    SELECT d::date AS day
    FROM generate_series(
        DATE '2026-10-01',
        DATE '2026-10-07',
        INTERVAL '1 day'
    ) AS d
),
daily AS (
    SELECT
        (created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            AS day,
        SUM(total_amount) AS revenue
    FROM sales_orders
    WHERE tenant_id = :tenant_id
      AND status = 'PAID'
      AND currency_code = 'VND'
    GROUP BY 1
)
SELECT
    days.day,
    COALESCE(daily.revenue, 0) AS revenue
FROM days
LEFT JOIN daily ON daily.day = days.day
ORDER BY days.day;
```

This example illustrates date series; production code should add a **UTC range filter** matching the requested dates inside the `daily` CTE to avoid scanning all history, bind dynamic date/time parameters safely, and control timezone/boundaries.

### 29.2. Calendar Table

For fiscal calendars, holidays, business weeks, and holiday/weekend flags, a `dim_date` table can be cleaner than generating dates in SQL for every report:

```text
date_key
calendar_date
iso_week
iso_week_year
fiscal_period
is_business_day
```

### 29.3. Zero Filling in the Application

If there are only 7–30 buckets and the query returns sparse rows, Java can map by date and fill missing days. This works well once zero vs. missing, currency, and timezone are agreed upon; control data volume and output ordering.

### 29.4. Monthly Reports Need Deterministic Boundaries

Do not substitute "last 30 days" for "last month"; those are two different definitions. Construct local calendar boundaries, convert to instants in the reporting timezone, and filter using half-open `[from, to)`.

## 30. Designing Spring Data Repositories for Reporting

Separating **command repositories** from **reporting query services** keeps responsibilities clear:

```text
OrderCommandService
    -> EntityManager / managed SalesOrder

OrderReportingService
    -> DTO projections / aggregate queries
    -> native SQL read models when needed
```

### 30.1. A Reporting Query Repository

```java
public interface OrderReportingRepository
        extends Repository<SalesOrder, Long> {

    @Query("""
        select new example.sales.reporting.RevenueByCurrency(
            o.currencyCode, sum(o.totalAmount))
        from SalesOrder o
        where o.tenantId = :tenantId
          and o.status = :paid
          and o.createdAt >= :from
          and o.createdAt < :to
        group by o.currencyCode
        """)
    List<RevenueByCurrency> revenues(
        @Param("tenantId") String tenantId,
        @Param("paid") OrderStatus status,
        @Param("from") Instant from,
        @Param("to") Instant to);
}
```

### 30.2. Do Not Turn Every Report into a Long Method Name

`findByTenantIdAndStatusAndCreatedAtBetween...` works for simple queries, yet multi-dimension aggregates/groupings are much more readable with explicit `@Query`, Criteria, or custom reporting repositories.

### 30.3. Spring Data `Page` with Grouped Queries

When using `Page<T>` on aggregate JPQL, Spring Data may fail to derive the correct **count of groups**, especially with `GROUP BY`/`HAVING`. Specify a `countQuery` reflecting the group count, or build a custom pagination result holding content + `totalGroups`.

Example:

```java
@Query(
    value = """
        select new example.sales.reporting.CustomerTotal(
            o.customer.id, sum(o.totalAmount))
        from SalesOrder o
        where o.tenantId = :tenantId
          and o.status = :paid
        group by o.customer.id
        """,
    countQuery = """
        select count(distinct o.customer.id)
        from SalesOrder o
        where o.tenantId = :tenantId
          and o.status = :paid
        """
)
Page<CustomerTotal> groupByCustomer(
    @Param("tenantId") String tenantId,
    @Param("paid") OrderStatus paid,
    Pageable pageable);
```

This count query works **when there is no `HAVING` clause on aggregates** and root filters match. With `HAVING`, the count must be evaluated after group filtering, requiring a different solution.

### 30.4. `Slice<T>` When Total Groups Are Not Needed

If the UI only offers "load more" without needing total pages, `Slice` or a keyset cursor avoids an expensive grouped count query. Ensure stable ordering and accurate next-page detection.

### 30.5. Projections + Filter Authorization

Repositories must never accept an arbitrary tenant ID from a client and treat it as authorized. Reporting services must obtain the authorized tenant context, verify user permissions, and apply tenant predicates across roots, joined tables, and native queries.

## 31. Large Reports: Streaming, Batching, and Exports

Some reports export millions of rows to CSV/Parquet or downstream analytics. Returning a `List<DTO>` of all rows still risks `OutOfMemoryError`.

### 31.1. JPA `getResultStream()`

```java
try (Stream<OrderListRow> stream =
        em.createQuery(
            "select new example.sales.reporting.OrderListRow(" +
            "o.id, o.orderCode, c.displayName, " +
            "o.totalAmount, o.currencyCode, o.createdAt) " +
            "from SalesOrder o join o.customer c " +
            "where o.tenantId = :tenant " +
            "order by o.id",
            OrderListRow.class)
        .setParameter("tenant", tenantId)
        .getResultStream()) {
    stream.forEach(csvWriter::writeRow);
}
```

### 31.2. `Stream` Does Not Guarantee a Server-Side Cursor

JPA/providers may implement `getResultStream()` using in-memory results or driver cursors depending on version/configuration. For genuine bounded-memory streaming, verify:

- JDBC fetch size.
- Driver autocommit/transaction rules.
- Provider stream implementation.
- Persistence context / connection lifetime.
- Timeouts/cancellation.
- Writer backpressure and stream closure.

Do not use `Stream` as proof that a query takes O(1) memory.

### 31.3. Batch/Keyset Export

A controllable alternative:

```text
while more:
  select 1000 DTO rows WHERE id > lastId ORDER BY id
  write batch to export sink
  lastId = max id processed
```

Define snapshot/cutoff, stable ordering, and semantics for concurrent inserts/updates if the export must be reproducible.

### 31.4. Read-Only Transactions

A Spring `readOnly=true` transaction can pass provider hints optimizing dirty checking in certain setups, yet **does not mean the database skips SQL or that security/authorization can be skipped**; behavior depends on the transaction manager/provider. DTO projections are read models and barely need persistence context state anyway.

### 31.5. Connection Lifetime and Backpressure

Long-running streaming holds DB connections/transactions open, risking pool exhaustion or affecting vacuum/locks depending on DB isolation. For very large exports, consider asynchronous jobs, chunking, analytic stores, or object storage output.

### 31.6. Do Not Hold HTTP Requests Open Indefinitely

A 10 GB report should be generated by an async job with status, progress, idempotency, and access controls, and downloaded from appropriate storage. That is reporting architecture, not just optimizing a Java list.

## 32. Indexes for Projection and Aggregate Queries

Even a well-written JPA query will be slow if the database must scan too many rows or perform massive sorts.

### 32.1. Candidate Index for Order Lists

Query:

```sql
SELECT id, order_code, total_amount, created_at
FROM sales_orders
WHERE tenant_id = ?
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

A candidate B-tree:

```sql
CREATE INDEX idx_orders_tenant_status_time_id
ON sales_orders (
    tenant_id,
    status,
    created_at DESC,
    id DESC
);
```

This reflects equality filters first, followed by sort columns. It does not guarantee the index is always chosen; inspect the query plan and data distribution.

### 32.2. Candidate for Aggregate Reports

Query:

```sql
SELECT customer_id, SUM(total_amount)
FROM sales_orders
WHERE tenant_id = ?
  AND currency_code = 'VND'
  AND status = 'PAID'
  AND created_at >= ?
  AND created_at < ?
GROUP BY customer_id;
```

No single index is universally optimal. Consider `(tenant_id, status, currency_code, created_at, customer_id)` or variants depending on selectivity, group keys, and index-only scan potential. Even then, the query still must aggregate matching rows.

### 32.3. Covering Indexes / `INCLUDE`

PostgreSQL supports:

```sql
CREATE INDEX idx_orders_paid_report
ON sales_orders (
    tenant_id,
    status,
    currency_code,
    created_at
)
INCLUDE (customer_id, total_amount);
```

Included columns can enable index-only scans when database visibility/optimizer permit, trading off larger index size and write overhead. Standard JPA `@Index` cannot express `INCLUDE` options; vendor-specific migrations are required.

### 32.4. Partial Indexes

If 95% of queries filter only `PAID`:

```sql
CREATE INDEX idx_orders_paid_by_tenant_time
ON sales_orders (tenant_id, created_at)
WHERE status = 'PAID';
```

A partial index can be smaller than the full table, yet query predicates/parameterization must align so the optimizer can match it. Do not assume that binding `status=:status` to `PAID` lets every planner automatically pick up a partial predicate.

### 32.5. Indexing Child Foreign Keys

When reports join `OrderItem` to `SalesOrder` via `order_id`, an index on child FK `order_items(order_id)` can help depending on the access plan, though existing indexes may already cover it. Do not add duplicate indexes before checking catalogs and plans.

### 32.6. Indexes for Low-Cardinality Status

If status has five values and most rows are `PAID`, an index on `status` alone provides little benefit. Composites starting with tenant/time/currency or partial indexes suit the workload better, subject to measurement.

### 32.7. Indexes Are a Trade-Off

Every index has costs:

- Storage and cache footprint.
- `INSERT`/`UPDATE`/`DELETE` maintenance.
- WAL/redo, vacuum/rebuild/statistics.
- Migration locking and rollout time.

Do not create an index for every column in `WHERE`. Monitor index usage and safely retire duplicate/unused indexes.

## 33. Reading `EXPLAIN`: Finding Where Time Actually Goes

The cleanest JPQL cannot replace the database optimizer. Measure the **SQL actually emitted**.

### 33.1. PostgreSQL Example

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    customer_id,
    SUM(total_amount)
FROM sales_orders
WHERE tenant_id = 'TENANT_A'
  AND status = 'PAID'
  AND currency_code = 'VND'
  AND created_at >= TIMESTAMPTZ '2026-10-01T00:00:00Z'
  AND created_at < TIMESTAMPTZ '2026-11-01T00:00:00Z'
GROUP BY customer_id;
```

### 33.2. Signals to Read

| Node/Metric | Possible Indication |
|---|---|
| `Seq Scan` | Full scan may be appropriate or filters/indexes are suboptimal |
| `Index Scan` | Index locates rows yet may incur many heap reads |
| `Index Only Scan` | Can cut heap reads when visibility permits |
| `HashAggregate` | Grouping via hash table; memory/spill matters |
| `GroupAggregate` | Usually tied to sorted input/order |
| `Sort` | Can consume RAM/disk with many groups |
| `Nested Loop` | Good for small sets, poor with large fan-out |
| `Hash Join` | Helpful for large sets; memory matters |
| Estimated vs. actual rows | Whether statistics/cardinality estimates are accurate |
| Buffers read/hit | I/O pressure, cache behavior |
| Sort spill / temp files | Working memory and query structure |
| Execution time | Actual cost under test conditions |

### 33.3. Comparing JPQL and SQL

Inspect:

1. JPQL / repository method source.
2. Generated SQL and bound parameter **types**.
3. Execution plans with representative tenant/date ranges.
4. SQL row counts before/after joins.
5. DB time vs. serialization/network/Java mapping time.

A slow report can be caused by a DB scan, yet also by N+1, per-row service calls, oversized JSON responses, or client rendering.

### 33.4. `EXPLAIN ANALYZE` Runs the Real Query

It consumes resources. On DML, it executes writes. Use only in appropriate environments or controlled transaction/test protocols; never run `UPDATE`/`DELETE` carelessly in production.

### 33.5. Test Tenants with Different Data Distributions

`TENANT_A` has 100 orders; `TENANT_B` has 10 million. A plan fast for A does not prove performance for B. Use representative cardinality/skew and measure p95/p99 latency.

### 33.6. Query Plans Change Over Time

Statistics, `VACUUM`/`ANALYZE`, DB versions, histograms, table growth, data skew, and parameter values can all shift plans. A single benchmark is not valid indefinitely.

## 34. Query Performance Budgets and Result Limits

A reporting endpoint typically needs guardrails:

### 34.1. Date Range Limits

Prevent users from accidentally querying 10 years of data when a screen needs at most 90 days. Limits must enforce domain/security policies, not merely UI convenience.

### 34.2. Group Cardinality Limits

`GROUP BY customerId` across 10 million customers can produce huge output. Enforce paging/top-N, async exports, or summary stores.

### 34.3. Timeouts and Cancellation

JPA `Query` offers a standard query timeout hint in supporting environments:

```java
query.setHint("jakarta.persistence.query.timeout", 3000);
```

The value is interpreted in **milliseconds** under the Jakarta Persistence query timeout hint; support/behavior depends on provider/driver/database. Timeouts do not cleanly kill every DB execution and do not replace bounding work.

### 34.4. Output Limits

DTO projections trim columns, yet one million DTOs is still huge. Use paging, verified streaming, batch exports, and response size caps.

### 34.5. Concurrency Limits

A dashboard auto-refreshing every 2 seconds for 10,000 users creates massive DB load even if each query takes 100 ms. Consider caching, refresh cadence, rate limits, shared materialized results, and an analytic read model.

### 34.6. Do Not Turn SQL Reports into Uncontrolled Ad-Hoc SQL Editors

Dynamic dimensions, filters, and sorts must be allowlisted; values bound; and complexity, query cost, output size, and permissions bounded. A reporting API accepting arbitrary SQL fragments risks injection and resource exhaustion.

## 35. Read Replicas and Data Freshness

Read replicas offload reporting from the primary DB, yet introduce **replication lag**.

### 35.1. Example

```text
12:00:00 Order PAID commits on primary
12:00:01 UI calls report on replica
12:00:01 Replica has not applied change yet
12:00:03 Replica catches up
```

The report at 12:00:01 can miss the just-committed order. This is not necessarily an SQL bug.

### 35.2. Choose a Consistency Contract

- **Read-your-writes**: after a user pays, figures must appear immediately.
- **Eventual consistency**: dashboards lagging by seconds/minutes are acceptable.
- **Snapshot consistency**: all cards/pages in one report represent the same cutoff/version.
- **Auditable reports**: must be reproducible from finalized data/events.

Do not route strong read-your-writes requirements to an eventually consistent replica without an appropriate routing/LSN/synchronization strategy.

### 35.3. Communicate Freshness to Users

The UI can show:

```text
Data as of: 2026-10-03 10:45 UTC
Source: reporting snapshot
```

Display only timestamps grounded in the data pipeline/snapshot; never display HTTP response time as "data as of" if the replica/summary is lagging.

### 35.4. Multi-Query Dashboard Consistency

If a "Total Revenue" card and a "Daily Revenue" card run two queries against different snapshots, totals may mismatch. Use the same transaction snapshot at an appropriate isolation level or the same materialized snapshot version. Weigh consistency cost alongside SLAs.

### 35.5. Replicas Can Have Different Execution Plans

Indexes/schemas should match, yet replica statistics/caches/hardware may differ. Benchmark reporting SQL where it actually runs, not solely on primary.

## 36. Report Caching: Faster Yet Harder to Invalidate

Identical aggregate queries are often invoked repeatedly; caching can cut DB load.

### 36.1. Cache Keys Must Include All Dimensions

For example:

```text
tenantId
fromUtc
toUtc
statuses
currency
reportVersion
timezone
filters
```

Omitting `tenantId` from the cache key risks **cross-tenant data leaks**. Omitting currency or timezone corrupts metric meaning.

### 36.2. TTL and Invalidation

A daily revenue dashboard may accept a 1-minute cache; a screen needing totals immediately after a committed transaction may not. Cache invalidation must align with business events or TTL/freshness SLAs.

### 36.3. Hibernate Second-Level / Query Caches Do Not Replace Report Caches

The JPA L1 persistence context does not cache arbitrary `GROUP BY` report results across requests. Hibernate's query cache (when configured) carries invalidation, space usage, and tenant-correctness considerations; do not assume it suffices for high-cardinality analytical reports.

### 36.4. Response Caching Must Respect Authorization

A cached response computed for an authorized user in role A may include fields role B cannot view. Cache keys or boundaries must reflect data-scope/permission policies; avoid caching sensitive responses and reusing them cross-user.

### 36.5. Caching Does Not Fix Wrong Metrics

If a query inflates revenue due to a join, caching only serves **wrong numbers faster**. Correctness tests must precede performance caching.

## 37. Materialized Views and Pre-Aggregated Summary Tables

When dashboards must repeatedly aggregate hundreds of millions of transactions, querying the OLTP DB directly may miss latency/SLOs.

### 37.1. Summary Tables

Example:

```sql
CREATE TABLE daily_revenue_summary (
    tenant_id VARCHAR(64) NOT NULL,
    business_day DATE NOT NULL,
    currency_code VARCHAR(3) NOT NULL,
    paid_order_count BIGINT NOT NULL,
    revenue NUMERIC(20, 2) NOT NULL,
    calculated_at TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, business_day, currency_code)
);
```

One row represents:

```text
(tenant A, 2026-10-01, VND)
    -> paid_order_count=1024
    -> revenue=502300000.00
```

This is a dedicated read model with **day × tenant × currency grain**, letting the dashboard query dozens of summary rows instead of millions of orders.

### 37.2. Materialized Views

PostgreSQL:

```sql
CREATE MATERIALIZED VIEW mv_daily_revenue AS
SELECT
    tenant_id,
    currency_code,
    created_at::date AS business_day,
    COUNT(*) AS paid_order_count,
    SUM(total_amount) AS revenue
FROM sales_orders
WHERE status = 'PAID'
GROUP BY tenant_id, currency_code, created_at::date;
```

The example uses `created_at::date` for illustration; production needs timezone/calendar semantics as in Section 20. Materialized view data can be **stale** until refreshed. Refresh strategies, concurrent refreshes, and index requirements depend on the database.

### 37.3. Incremental Summary Updates

Daily summaries can be updated from events such as `OrderPaid` and `RefundCompleted`. However, you must handle:

- At-least-once event delivery and idempotency.
- Late or out-of-order events.
- Refunds/chargebacks reversing metrics.
- Post-write changes to date/currency/status.
- Ability to rebuild from the source of truth.
- Reconciliation against transactional data.

### 37.4. Reconciliation

Periodically compare:

```text
SUM(source orders/ledger for day)
vs
daily_revenue_summary.revenue
```

If they diverge, check for missing/duplicated events, timezone boundaries, refunds, or conversion policies. Never deploy a summary table without verification/rebuild paths.

### 37.5. Snapshot/Cutoff Versions

A reproducible report can record:

```text
reportId
tenantId
from/to
currency
reportDefinitionVersion
sourceWatermark
generatedAt
```

When re-opening the same `reportId`, users see the same snapshot instead of shifting numbers every time. This is vital for audited reports or signed-off figures.

### 37.6. Do Not Confuse Summary Tables with Pure Caches

A summary table has a schema, grain, update pipeline, reconciliation, and data retention; it is **a lifecycle-managed read model**, not just a Java `Map`.

## 38. OLTP, OLAP, and Routing Reporting Workloads

JPA usually runs on **OLTP** databases optimized for transactional reads/writes per aggregate. Complex reporting has different workload traits:

| Characteristic | OLTP Query | Analytical Query |
|---|---|---|
| Rows accessed | Few, by PK/tenant | Many, across time/dimensions |
| Output | Entity / command state | Grouped metrics / time series |
| Latency | Low, predictable | Can be long / batch |
| Indexes | Point/range lookups | Scans, aggregates, columnar structures |
| Consistency | Current transaction state | Snapshot / freshness SLA |
| Data | Normalized transactional | Views / denormalized / star schemas |

### 38.1. When to Move Off Direct JPA Queries?

Signs include:

- Dashboards aggregate massive data and run constantly.
- P95 latency stays high despite good indexes/filters.
- Queries need multi-step CTEs, window functions, and percentiles.
- Large exports strain connection pools / DB I/O.
- Long retention or historical snapshots diverge from transactional tables.
- OLTP writes suffer from reporting scans.

### 38.2. Options

- Read replicas for heavy queries where freshness allows.
- Summary tables and materialized views.
- CDC pipelines to an analytical DB / data warehouse.
- Dedicated reporting services with DTO APIs.
- Async exports with snapshots and object storage.

Not every problem needs a data warehouse; choose based on SLAs, volume, complexity, and operational cost.

### 38.3. Maintain a Reliable Source of Truth

Even with an OLAP read model, define the source of truth and reconciliation path. Projections/aggregate queries are **views over data**, not replacements for transactional business rules.

## 39. Security, Tenant Scope, and Aggregated Data

Reports can leak sensitive information even when returning only counts:

```text
Order count of a specific customer
Revenue of another organization
Employee count in a small department
Hourly transaction frequency
```

### 39.1. Tenant Scoping

Apply `tenant_id` on **source rows** before aggregation. A query omitting a tenant filter can expose cross-tenant total revenue even without leaking individual orders.

### 39.2. Do Not Trust Client-Supplied Tenant IDs

A client sending `tenant=A` does not prove permission to view A. Reporting services must extract authorized scope from the security principal/permissions and validate requested filters.

### 39.3. Joined Tables

If customer/order/item tables carry tenant IDs, review join predicates to ensure rows are never accidentally joined across tenants when IDs are not globally unique. Composite keys / tenant scoping must be preserved in SQL.

### 39.4. Data Suppression

In some reports, a group with a single person/customer can reveal personal data. Minimum group sizes, suppression, permission-gated fields, or delayed aggregation may be needed under privacy/compliance policies.

### 39.5. Native SQL and ORM-Level Filters

Hibernate filters, `@Where`/`@SQLRestriction`, or soft-delete/tenant mechanisms are provider-specific and may **not apply automatically** to native SQL depending on configuration. Audit every native report query against authorization, tenant isolation, and soft-delete semantics.

### 39.6. SQL Injection

Bind filter values, allowlist dimension/aggregate/sort names, cap report query complexity, and audit permissions. Projections do not eliminate SQL injection.

### 39.7. Logging

Do not log raw report rows containing PII or financial data; log `traceId`, authorized tenant scope, report definition ID, query duration, row counts, and safe diagnostic metadata.

## 40. Testing Reports: Verify Exact Numbers Before Benchmarking Speed

A report can return in under 100 ms yet compute wrong revenue because of a join or status filter. Tests must guard **metric semantics** independently of performance.

### 40.1. Small Fixtures Covering Edge Cases

Example:

```text
Tenant A:
    Customer X:
        Order 1 PAID, 100 VND, items=3
        Order 2 PAID, 200 VND, items=1
        Order 3 CANCELLED, 900 VND, items=2
    Customer Y:
        Order 4 PAID, 100 VND, items=0
    Customer Z:
        no orders

Tenant B:
    Customer Q:
        Order 5 PAID, 999 VND
```

For paid-only Tenant A:

```text
Revenue = 400 VND
Paid orders = 3
Distinct paying customers = 2
Customer X revenue = 300 VND
Customer Y revenue = 100 VND
Customer Z paid orders = 0 (if report starts from Customer + LEFT JOIN)
Tenant B's 999 VND must not leak into A's report
```

A compact fixture covers:

- One-to-many fanout.
- Status exclusion.
- Equal amounts across distinct orders.
- Customers without orders.
- Tenant isolation.

If tests only have one item per order and unique amounts, a buggy `SUM(DISTINCT amount)` query will still pass.

### 40.2. Testing DTO Projection Field Mapping

Example skeleton:

```java
@Test
void projectionContainsOnlyExpectedFields() {
    List<OrderListRow> rows =
        reportingService.listOrders("TENANT_A", 50);

    assertFalse(rows.isEmpty());
    OrderListRow row = rows.get(0);
    assertNotNull(row.id());
    assertNotNull(row.code());
    assertNotNull(row.totalAmount());
}
```

What matters is not just field presence, but matching **constructor order and types**; swapping two JPQL `SELECT` arguments of the same Java type can silently corrupt the DTO.

### 40.3. Testing Aggregate Values

```java
@Test
void customerRevenueHasCorrectOrderGrain() {
    Map<Long, CustomerRevenueRow> byId =
        reportingService.revenueByCustomer("TENANT_A")
            .stream()
            .collect(Collectors.toMap(
                CustomerRevenueRow::customerId,
                Function.identity()));

    assertEquals(
        new BigDecimal("300"),
        byId.get(customerXId).revenue());
    assertEquals(
        2L,
        byId.get(customerXId).orderCount());
}
```

This is a test skeleton: `reportingService`, fixture IDs, and imports are supplied by the application. The query must enforce a single defined currency/grain; for `BigDecimal`, tests can use `compareTo` if scale is not part of the output contract.

### 40.4. Testing Duplicate Join Rows

Create one order with 3 items (`amount=100`) and one order with 1 item (`amount=200`). Assert order revenue is 300 (not 500), distinct order count = 2, and item row count = 4.

### 40.5. Testing No-Data Cases

Pick a date range with zero orders:

- `COUNT` returns 0.
- `SUM` returns null or application-defined zero.
- Grouped query returns an empty list.
- Daily charts fill missing days if required by contract.

Avoid `NullPointerException` simply because a newly onboarded tenant has no orders yet.

### 40.6. Testing Date Boundaries

Create orders at:

```text
2026-10-01T16:59:59.999Z
2026-10-01T17:00:00.000Z
```

In `Asia/Ho_Chi_Minh`, these belong to two different local calendar dates. Test `[from, to)` mapping, conversion, and aggregation; avoid relying on the test runner's default timezone.

### 40.7. Testing Money and Currencies

Create 100 VND and 10 USD; assert no query returns 110 under a generic revenue label without an explicit conversion policy. Verify reporting DTOs include a currency dimension or conversion snapshot.

### 40.8. Testing `HAVING` / Pagination Counts

Create customers with 0, 1, 5, and 10 `PAID` orders. With `HAVING COUNT >= 5`, group count must be 2, not the sum of paid orders. Assert `totalGroups` and content page size reflect filters/`HAVING` accurately.

### 40.9. Testing Status Transitions and Refunds

If an order moves `PAID → REFUNDED`, revenue reports must follow explicit domain policy. With payment ledgers, test partial refunds; never assume every refund reverses the full order amount.

### 40.10. Testing Consistency Across Report Cards

If a dashboard shows total revenue and daily revenues, assert:

```text
SUM(daily revenue over selected days)
    == total revenue
```

within the same snapshot, timezone, currency, and status scope. If data includes late arrivals or asynchronous summaries, tests must account for expected lag/cutoffs.

### 40.11. Testing Privacy / Tenant Scope

Create Tenant B with large revenue and customer display names colliding with Tenant A. Assert both DTO projections and native SQL reports return only authorized-tenant rows. Do not test controllers alone; test reporting repositories/services directly as well.

### 40.12. Integration Testing Against the Target RDBMS

H2 tests or mocked `EntityManager`s cannot simulate:

- Native functions, timezone conversions.
- Window/CTE semantics.
- Numeric `SUM`/`AVG` result types.
- Index/query plan behavior.
- Partial unique indexes.
- PostgreSQL `generate_series` / collation.

If production uses PostgreSQL, test critical SQL analytics on real PostgreSQL or Testcontainers with real migrations.

## 41. Performance Tests: Separating DB and Java Costs

A useful benchmark answers "where is the bottleneck?".

### 41.1. Collecting Measurements

| Metric | Meaning |
|---|---|
| Query execution time | DB SQL cost |
| Rows scanned / rows returned | Whether data reduction is effective |
| Sort/hash aggregate spill | Memory/disk pressure |
| Network bytes | Data transferred from DB to app |
| JPA hydration time | Cost of constructing entities/DTOs |
| Heap/GC pressure | Memory from object materialization |
| Connection wait time | Pool saturation |
| p50/p95/p99 endpoint latency | Real-world experience |
| Concurrent requests/sec | Dashboard load capacity |
| Index maintenance overhead | Impact on OLTP writes |

### 41.2. Comparing Two Approaches Fairly

To compare entities vs. DTOs:

1. Use identical tenant/date/status filters.
2. Return identical business fields to the UI.
3. Use a representative dataset.
4. Warm up sufficiently to avoid cold-start conclusions.
5. Inspect SQL/N+1 before attributing performance to projection choice.
6. Measure memory and network bytes beyond response latency.

### 41.3. Do Not Benchmark Wrong Queries

A `SUM(DISTINCT totalAmount)` query may run faster than the right query yet compute wrong business results. Correctness fixtures must pass before comparing speed.

### 41.4. Count Queries Can Be the Bottleneck

A 20-row grouped page may return fast while counting distinct across 10 million customers is slow. If the UI does not need total pages, use `Slice`/load-more or snapshot-based pagination.

### 41.5. Test Data Distributions

Do not measure with 10,000 evenly distributed orders if production has one tenant holding 90% of data, status skew, and peak-time clusters. Index optimization depends on understanding distributions.

## 42. Common Anti-Patterns

### 42.1. `findAll()` and Streaming to Compute `SUM`

The database can aggregate far more efficiently; Java only needs to receive one aggregate row.

### 42.2. Using Entities to Serve Dashboard Cards

Hydrating managed entities, dirty checking, and lazy loads when only a few numbers are needed. Use scalar/DTO/report queries.

### 42.3. Passing `Object[]` Through Multiple Application Layers

Index casts break easily when fields are added or `SELECT` ordering changes. DTOs/records have stabler contracts.

### 42.4. Using Interface Projections Assuming Only a Few Columns Are Selected

Nested properties and open SpEL projections can trigger extra associations / full entity loading. Inspect generated SQL and check your Spring Data version.

### 42.5. Using `JOIN FETCH` to "Optimize Aggregates"

Fetch joins serve entity graphs, not aggregation formulas. They can multiply rows and break pagination.

### 42.6. Summing Order Amounts After Joining Order Items

Multiplies order totals by item counts, inflating reported revenue falsely.

### 42.7. `SUM(DISTINCT amount)` to "Fix" Duplicated Join Rows

If two legitimate orders share an amount, one gets dropped. Fix the grain/join instead.

### 42.8. `COUNT(o)` After a To-Many Join to Count Orders

Counts joined rows. Use `COUNT(DISTINCT o.id)` for distinct order IDs or remove the unnecessary join.

### 42.9. `COUNT(*)` on `LEFT JOIN` When Counting Children

Parents with 0 children still have a null-extended row, giving `COUNT(*) = 1`. Use `COUNT(child.id)`.

### 42.10. Putting Left-Joined Child Filters in `WHERE`

Can drop parents lacking matching children. Move into `ON` with proper scope/tenant filters.

### 42.11. Grouping by Display Name

Two customers sharing a name get merged. Group by a stable identifier plus needed display attributes.

### 42.12. Selecting an Unaggregated Column from an Arbitrary Grouped Row

For example, selecting `order_code` in `GROUP BY customer_id` when a customer has multiple orders. A metric like "latest order code" requires an unambiguous query.

### 42.13. Grouping by UTC Date When the UI Displays Local Dates

Orders near midnight land on the wrong business day. Define timezone/calendar and use half-open boundaries.

### 42.14. Failing to Fill Zero-Transaction Days

Charts omit zero days, and moving averages calculate over 7 rows rather than 7 calendar days.

### 42.15. Summing Different Currencies

`SUM(amount)` is meaningless across mixed units. Filter, group, or convert per rate policy.

### 42.16. Using Current Product Prices for Historical Revenue

Historical revenue must use captured order/item prices or ledgers, not current prices.

### 42.17. Counting Groups by Counting Source Rows

`GROUP BY customerId` returns customer counts; `COUNT(order)` counts orders. `Page` totals can be completely wrong.

### 42.18. `HAVING` Reports Whose `countQuery` Omits `HAVING`

Total pages mismatch content. Count grouped results after `HAVING` or change the pagination contract.

### 42.19. Lacking a Stable Tie-Breaker

Two groups with equal revenue can swap order across pages. Add a stable identifier to `ORDER BY`.

### 42.20. Using Large `OFFSET` and Being Surprised by Slow Queries

The DB may still aggregate/sort and discard huge numbers of rows/groups. Consider keyset/snapshot/async exports.

### 42.21. Concatenating Raw User Input into Native SQL

Risks SQL injection and arbitrary heavy queries. Bind values and allowlist dimensions/sorts.

### 42.22. Enabling Caching Without Tenant in the Key

Risks cross-tenant data leaks. Cache keys must include full data scope and metric dimensions.

### 42.23. Treating a Read Replica as Strictly Real-Time Data

Replica lag delays numbers. Define freshness SLAs and show a grounded as-of timestamp.

### 42.24. Assuming Materialized Views Are Always Current After a Transaction

Refresh/CDC pipelines can lag. Build watermarks and reconciliation.

### 42.25. Using `getResultStream` and Assuming Bounded Memory

Providers/drivers may materialize all rows; verify cursors/fetch size/transaction lifecycles or use batch exports.

### 42.26. Using Indexes to Fix Everything

Indexes cannot fix wrong joins, wrong grain, N+1, oversized JSON output, missing `WHERE` clauses, bad aggregate semantics, or missing snapshots.

### 42.27. Not Inspecting Generated SQL

JPQL/Criteria/Spring projections can emit unexpected joins/casts. Inspect actual SQL and execution plans on the target DB.

### 42.28. Testing Only the Happy Path of One Item per Order

Misses multiplication bugs. Test multiple items, multiple payment attempts, identical amounts, zero orders, and mixed currencies.

### 42.29. Using `Double` `AVG` for Exact Monetary Requirements Without a Rounding Policy

Define decimal computation for money metrics; consider `SUM`/`COUNT` with `BigDecimal`.

### 42.30. Ignoring Transaction Snapshots Across Multiple Dashboard Cards

Two queries can read data at two different times, creating internal dashboard inconsistency. Choose a consistency contract.

### 42.31. Ignoring Late-Arriving / Refund Data

An end-of-day report can change after adjustments arrive. Define cutoffs, restatement policies, and reconciliation.

### 42.32. Running Long Reports Directly on OLTP Primary During Peak Hours

Can slow writes, hold connections, and cause resource contention. Bound queries or use async jobs / read replicas / read models.

### 42.33. Returning Sensitive Metrics Simply Because They Are `GROUP BY`

Aggregated data can still reveal customer/tenant information. Authorization, row-level scoping, and privacy rules remain mandatory.

## 43. Practice Exercises

### Exercise 1 — Choosing a Projection Technique

Given four features:

1. Transitioning an order's status.
2. Listing 50 orders with ID, code, customer name, and amount.
3. Counting `PAID` orders this month.
4. Revenue per customer.

**Task:** pick entity, DTO, scalar, aggregate, or native query for each case; explain why `findAll()` should not be used for all of them.

### Exercise 2 — Scalar `COUNT`

Write JPQL counting `SalesOrder`s for an authorized tenant with status `PAID` in `[from, to)`. Identify the return type of `getSingleResult()` and the result when zero orders match.

### Exercise 3 — `SUM` and `NULL`

Write JPQL `SUM(o.totalAmount)` for a single currency/status. Explain why the result can be `NULL` when no orders exist; decide between `COALESCE` or application default based on metric contract.

### Exercise 4 — DTO Record

Create `OrderListRow(id, orderCode, customerName, totalAmount, currencyCode, createdAt)` and a JPQL constructor expression. Avoid loading managed `SalesOrder` entities when the UI only renders these fields.

### Exercise 5 — `Object[]` vs. `Tuple`

Write a status-count query returning `Object[]` and an aliased `Tuple` version. Compare refactoring resilience and why DTOs suit public APIs better.

### Exercise 6 — Spring Data Interface Projection

Create interface `OrderSummaryView` with getters for `id`, `orderCode`, and `totalAmount`. Write a repository method; explain why generated SQL must be inspected if the projection includes a nested customer.

### Exercise 7 — `GROUP BY` Customer

Write a query returning `CustomerRevenueRow` with `customer.id`, `displayName`, `count`, and `sum`. If two customers share the same display name, the result must keep two independent groups.

### Exercise 8 — `HAVING`

Retrieve only customers with at least 5 `PAID` orders. Put status and date conditions in `WHERE`, the count condition in `HAVING`, and order by descending revenue.

### Exercise 9 — Top-N

Fetch the top 10 customers by revenue in a tenant. Add a `customerId` tie-breaker for stable sorting and limit results. Explain why large `OFFSET`s can be expensive.

### Exercise 10 — Conditional Aggregation

Write a query returning one row per tenant containing total, paid, shipped, and cancelled counts via `CASE WHEN`. Handle tenants with zero orders (no group row).

### Exercise 11 — Duplicate Count After Join

Two orders exist: Order A with 3 items, Order B with 1 item. Write:

```java
select count(o) from SalesOrder o join o.items i
```

Explain why the count can be 4 instead of 2. Write two accurate ways to count orders: removing the unnecessary join, and `count(distinct o.id)` when a join filter is needed.

### Exercise 12 — Inflated Revenue Sum After Join

Order A (`amount=100`) has 3 items; Order B (`amount=200`) has 1 item. Compute the result of:

```sql
SELECT SUM(o.total_amount)
FROM sales_orders o
JOIN order_items i ON i.order_id = o.id;
```

Fix the SQL to return 300. Prove why `SUM(DISTINCT o.total_amount)` is unsafe when two distinct orders both have amount 100.

### Exercise 13 — Joining Two Collections

An order has 4 items and 3 payment attempts. How many rows does a query joining both collections generate? Why do `SUM(quantity)` and `SUM(payment_amount)` multiply? Design pre-aggregation CTEs keyed by `order_id`.

### Exercise 14 — `EXISTS` Instead of Join

Write JPQL computing revenue of orders **containing at least one item with SKU X** without multiplying `totalAmount` if an order has multiple items of SKU X.

### Exercise 15 — `LEFT JOIN` Zero-Count

A report lists customers even with zero orders. Compare `COUNT(*)` vs. `COUNT(o.id)` after `LEFT JOIN`. Explain why filtering status in `WHERE` can drop zero-order customers.

### Exercise 16 — Grouping by Stable Key

Two customers share the name "Nguyen Van A" with different IDs. Write a grouped query ensuring both customers are not collapsed into one row.

### Exercise 17 — Grouping by Local Date

Given `2026-10-01T18:30:00Z` and timezone `Asia/Ho_Chi_Minh`, determine the local date. Write Java generating `[from, to)` instants for Oct 02 and PostgreSQL SQL grouping by local date.

### Exercise 18 — Zero-Data Days

A weekly report has orders only on Monday, Wednesday, and Friday. Generate a full seven-day output using a date dimension or `generate_series`/zero-filling. Explain the difference between zero and unknown.

### Exercise 19 — AOV and `BigDecimal`

`SUM` paid amount is `1001.00` and order count is `3`. Compute the average with `BigDecimal.divide(..., scale=2, roundingMode=...)`. Explain why `Double` `AVG` may violate financial accuracy policies.

### Exercise 20 — Mixed Currencies

Orders exist in VND, USD, and EUR. Write JPQL `GROUP BY currencyCode`; define what additional data is needed to aggregate everything into VND auditably.

### Exercise 21 — Refund Semantics

A `PAID` order of 1,000,000 VND receives a 300,000 VND refund. Define gross revenue, net revenue, and required data sources; explain why grouping by status alone can be insufficient.

### Exercise 22 — Total Groups vs. Total Orders

A grouped query returns revenue per customer across 20,000 orders and 700 customers. Which count query determines page count? Add `HAVING SUM > threshold` and explain why simple `count(distinct customerId)` is no longer correct.

### Exercise 23 — Criteria API

Write a Criteria query using `cb.construct(CustomerTotal.class, customerId, cb.sum(amount))`, adding tenant/status predicates and `groupBy`. Then add an optional date range filter only when parameters are provided.

### Exercise 24 — Native CTE

A report needs order revenue, item quantity, and payment amount. Write CTEs aggregating items and payments to one row per order before joining without multiplying measures.

### Exercise 25 — Window Function Ranking

Write native SQL for top 3 customers per tenant using `ROW_NUMBER() OVER (PARTITION BY tenant_id ORDER BY revenue DESC, customer_id)`. If business wants to keep ties, compare `RANK`/`DENSE_RANK`.

### Exercise 26 — Running 7-Day Average

A daily revenue report lacks days without orders. Apply a moving window `ROWS BETWEEN 6 PRECEDING AND CURRENT ROW`. Why is this not 7 calendar days when buckets are missing? Design a calendar series.

### Exercise 27 — Keyset Paging

An order list is sorted `createdAt DESC, id DESC`. Write the seek predicate for the next page; specify candidate indexes and how to protect the cursor against cross-tenant access.

### Exercise 28 — DTO vs. Entity Benchmark

Compare a report list of 50,000 orders using entities vs. DTO records. Collect selected SQL columns, network bytes, hydration time, memory allocation, and end-to-end p95 latency. Do not conclude from a single request timing.

### Exercise 29 — `EXPLAIN`

A per-customer aggregate query performs a full table scan over 10 million rows. Design an experiment with a tenant/status/date index, read `HashAggregate`/`Sort`/buffer metrics, and decide whether to create the index.

### Exercise 30 — Materialized Views

A dashboard has 10,000 users refreshing daily revenue every minute. Compare direct `GROUP BY`, cache TTL, read replicas, materialized views, and daily summary tables. Design freshness SLAs and reconciliation.

### Exercise 31 — Partial Success in Pipelines

A CDC job updating daily summaries receives the same event twice. Design event-ID idempotency and a way to rebuild summaries from the source of truth.

### Exercise 32 — Read Replicas

A user completes payment yet the dashboard does not increase revenue for 3 seconds. Explain replica lag and propose two UX/consistency designs: read-your-writes and eventual reporting.

### Exercise 33 — CSV Export

Export 5 million rows. Compare `getResultStream()`, verified cursor/fetch-size, keyset batches, and async jobs. Consider connection lifetime, memory, and retries.

### Exercise 34 — Safe Native SQL

Users can sort by revenue, `orderCount`, or `customerName`. Write an allowlist mapping to SQL fragments and bind tenant/date filters via parameters. State the risks of raw sort strings.

### Exercise 35 — Tenant Isolation

Create Tenant A/B fixtures sharing identical customer display names. Write an integration test proving grouped reports and native SQL return rows only from the authorized tenant.

### Exercise 36 — Cache Keys

A report has dimensions tenant, currency, timezone, date range, status filter, and definition version. Design the cache key; explain the consequences of omitting tenant or currency.

### Exercise 37 — Reproducible Reports

A monthly report must be re-exportable 6 months later with identical numbers despite late refunds/updates. Propose snapshot cutoffs, reporting versions, immutable ledgers, or report-run storage.

### Exercise 38 — Testing Fan-Out and Identical Amounts

Create two orders with identical amount 100 and 2 items each. Write a test catching both `SUM(o.amount)` after join and `SUM(DISTINCT o.amount)` bugs.

### Exercise 39 — Testing Totals vs. Breakdowns

Create fixtures and compare `total revenue` against the sum of `revenue by customer` and `revenue by day` under the same snapshot/filter/currency. Explain why totals can diverge if cards run at different times.

### Exercise 40 — Designing a Complete Report Service

Design a dashboard containing:

- Total paid orders and revenue for the month.
- Breakdown by currency and customer.
- Top 10 products by quantity.
- Complete daily revenue across all days.
- Detailed CSV download.

For each requirement, pick entity/DTO/aggregate/native/summary, query grain, filters, index candidates, pagination, cache/freshness, authorization, and integration tests.

## 44. Self-Check Questions

**1. What is a projection?**

Choosing which fields/expressions and result type a query returns, instead of returning full managed entities by default.

**2. What is aggregation?**

Computing values over a set of rows or per group, such as `COUNT`/`SUM`/`AVG`.

**3. What are entity projections best suited for?**

Commands needing managed entity state, lifecycle callbacks, and dirty checking.

**4. Does a DTO projection place results into the persistence context as managed entities?**

No; DTOs/records are not managed JPA entities.

**5. What is the weakness of `Object[]`?**

Index/cast-based mapping breaks easily when query `SELECT` order changes.

**6. How is `Tuple` better than `Object[]`?**

Supports alias access and typed retrieval instead of numeric indices alone.

**7. What syntax does a JPQL constructor expression use?**

`select new full.package.Dto(args...)` with a matching constructor.

**8. Can Java records serve as JPQL DTOs?**

Yes, when the canonical constructor and selected argument types/order match the provider/JPA query.

**9. Are Spring interface-based projections standard JPA?**

No, they are a Spring Data JPA feature.

**10. Do nested interface projections always fetch strictly two columns?**

No; joins/nested attributes can cause more data to be read.

**11. To count orders, should you use `findAll().size()`?**

Not for large sets; use a `COUNT` query.

**12. What is the return type of JPQL `COUNT`?**

`Long`.

**13. What does `SUM(BigDecimal)` typically return in JPQL?**

`BigDecimal`.

**14. What does `AVG` typically return in JPQL?**

`Double`, so precision must be considered for money.

**15. What does `SUM` return with zero input rows?**

`NULL` in ungrouped aggregates; `COALESCE` or application fallback can be used per contract.

**16. What does `COUNT` return with zero input rows?**

`0L` in an aggregate without `GROUP BY`.

**17. What does a grouped query return when nothing matches?**

Normally an empty list of groups, not a default row.

**18. Are `COUNT(*)` and `COUNT(optionalColumn)` identical?**

No; `COUNT(column)` skips `NULL` values.

**19. Why can `GROUP BY customerName` be wrong?**

Two different customers can share a display name; a stable ID is needed.

**20. How does `HAVING` differ from `WHERE`?**

`WHERE` filters rows before grouping; `HAVING` filters groups after aggregation.

**21. Where do you place a condition requiring customers to have at least 5 orders?**

`HAVING COUNT(order) >= 5`.

**22. Does `GROUP BY` sort results automatically?**

No; `ORDER BY` is required.

**23. What is `CASE WHEN` used for inside aggregates?**

Conditionally counting or summing status groups within a single query.

**24. Why can summing order totals after joining items be wrong?**

Order-level amounts repeat across item rows.

**25. Does `SUM(DISTINCT amount)` solve it properly?**

No; two distinct orders with equal amounts collapse into one.

**26. What do you use to count distinct orders after a join?**

`COUNT(DISTINCT order.id)` or omit the unnecessary join.

**27. Is `COUNT(items)` total product units sold?**

No; it counts item rows. Use `SUM(quantity)` for units sold.

**28. What is the problem with joining two to-many collections?**

It can cause row multiplication (fan-out) and distort aggregations.

**29. When is `EXISTS` useful?**

When checking for related rows without multiplying parent rows via a join.

**30. When are pre-aggregation CTEs useful?**

When aggregating multiple child sources down to the same parent grain before joining.

**31. When `LEFT JOIN`ing customers with no orders, use `COUNT(*)` or `COUNT(o.id)`?**

`COUNT(o.id)` so customers with zero matched orders get 0.

**32. Why can a `WHERE` filter on a left-joined child drop parent rows?**

It eliminates null-extended rows, turning the `LEFT JOIN` into an `INNER JOIN` for that filter.

**33. Is counting total pages of a grouped report by counting orders right?**

No; count groups after filters/`HAVING`.

**34. Is `COUNT(DISTINCT customerId)` always enough when a query has `HAVING`?**

No; it does not apply the `HAVING` aggregate predicate to groups.

**35. What does stable pagination require?**

`ORDER BY` with a deterministic tie-breaker and an appropriate consistency/snapshot policy.

**36. What does keyset pagination help with?**

Reduces the cost of skipping large `OFFSET`s for queries with matching ordering and seek predicates.

**37. What is difficult about keyset pagination over real-time top revenue?**

Aggregate sort keys can shift between pages; snapshots/read models are needed for stability.

**38. Should daily reports use UTC or tenant local time?**

Must be defined by the business contract; never pick UTC automatically if the UI expects local dates.

**39. Why is `[from, to)` usually better than inclusive end-of-day?**

Avoids precision/boundary bugs and composes adjacent intervals cleanly.

**40. Does `GROUP BY date` generate zero-revenue days?**

No; a calendar/date series or application zero-fill is needed.

**41. Can 100 USD and 200 VND be summed directly?**

No, unless converted under an explicit FX policy.

**42. Why shouldn't current product prices be used for historical revenue?**

Prices change; use captured order/item prices or immutable ledgers.

**43. Is native SQL always faster than JPQL?**

No; compare generated SQL and execution plans.

**44. When should native SQL be used?**

When CTEs, window functions, time buckets, DB-specific analytics, or plan control exceed portable JPQL.

**45. What is `@SqlResultSetMapping` used for?**

Defines how native query result columns map to objects, constructors, or entities in JPA.

**46. How does window `ROW_NUMBER` differ from `DENSE_RANK`?**

`ROW_NUMBER` assigns unique positions; `DENSE_RANK` keeps ties at the same rank without gaps.

**47. Is `ROWS 6 PRECEDING` always 7 calendar days?**

No if the daily series lacks zero days; it means the 7 most recent rows.

**48. What does Criteria `cb.construct` create?**

A DTO constructor projection.

**49. Does Criteria API automatically prevent join multiplication?**

No. You still must design grain and joins properly.

**50. Does `getResultStream` guarantee a server-side cursor?**

No; verify provider/driver/fetch size.

**51. Does having an index mean the optimizer will definitely use it?**

No; the planner decides based on cost and statistics.

**52. Are covering indexes free?**

No, they increase storage and write maintenance.

**53. Are reports on read replicas always real-time?**

No, there is replication lag.

**54. What must report cache keys include?**

Dimensions, filters, and security scope such as tenant, currency, timezone, range, and version per contract.

**55. Do materialized views always reflect recent updates immediately?**

No; depends on refresh/incremental pipelines.

**56. What does a daily summary table need to be trustworthy?**

Clear grain, update logic, idempotency, watermarks, and reconciliation.

**57. Why can two dashboard cards diverge?**

Different filters, snapshot times, currency/timezone, cache freshness, or query logic.

**58. Do reports still need authorization if they return only totals?**

Yes. Aggregated metrics can still be sensitive.

**59. What must be tested to prove a report query is accurate?**

Known fixtures, expected aggregates, join fan-out edge cases, no-data, currencies, tenant scope, and time boundaries.

**60. What must be checked to prove a report query is fast?**

Generated SQL, `EXPLAIN`/`ANALYZE`, representative data, p95 latency, memory/network, concurrency, and index costs.

## 45. Decision Table: Choosing Techniques by Problem

| Problem | Starting Technique | When to Pivot |
|---|---|---|
| Mutate one order's status | Load managed entity | Add fetch plan / batch associations as needed |
| List 50 orders | JPQL DTO/record projection | Keyset when `OFFSET` is deep; read model if UI has many dimensions |
| Count orders by tenant/status | Scalar `COUNT` | Cached summary if high-frequency over huge source |
| Sum amount in one currency | Scalar `SUM` + NULL handling | Ledger/summary if financial semantics are complex |
| Count by status | `GROUP BY` + DTO/record | Conditional aggregate if needing multiple statuses on one row |
| Revenue by customer | Many-to-one `JOIN` + `GROUP BY` stable ID | Native CTE if adding child metrics of another grain |
| Include customers with zero orders | `Customer` root + `LEFT JOIN` | Calendar/dimension table when master rows are absent |
| Count unique orders after joining items | `COUNT(DISTINCT order.id)` or `EXISTS` | Drop join if unneeded |
| Sum order totals after joining items | Aggregate from `Orders` first | Pre-aggregate or `EXISTS`, never `SUM(DISTINCT amount)` |
| Top products by units | `SUM(item.quantity) GROUP BY SKU` | Snapshot product name/UOM; native/summary at scale |
| Revenue by local day | Timezone-safe date bucket + half-open boundaries | Calendar table, native SQL, summary table |
| Top 3 per tenant | Native CTE + `ROW_NUMBER` | Summary/warehouse at large scale |
| Rolling average | Daily series + window function | Precomputed time-series |
| Reports with dynamic filters | Criteria / typed query builder | Query DSL / allowlisted report engine |
| Paginated grouped report | DTO + accurate group count | `Slice`/keyset/snapshot if count is costly |
| Export 5 million rows | Keyset batches or verified cursor stream | Async job + object storage |
| Frequently refreshed dashboard | Cache with tenant/freshness scope | Materialized view / summary / OLAP |
| Audited accounting report | Ledger + snapshot/report version | Dedicated reconciled analytical pipeline |

### 45.1. Rule of Starting Simple

Do not start with a warehouse, event pipeline, and dedicated aggregation system for a report over 2,000 orders. Start with JPQL DTOs and an appropriate index. As volume, traffic, or metric complexity grows, measure and then upgrade architecture.

### 45.2. Do Not Pick Technology Before Defining Metrics

If "revenue" has not clarified whether refunded orders are included, JPQL, CTEs, windows, and materialized views will all return wrong numbers. Business metric definitions must be written down and agreed upon with owners.

### 45.3. Do Not Use One Data Model for Every Use Case

The command model serves invariants and transactions. The reporting read model serves dimensions, aggregates, and latency. Both can share a DB/JPA initially; when needed, separate the read model without forcing entities to act as DTO reports.

## 46. Checklist for Building Safe, Accurate, and Fast Reporting Queries

### 46.1. Metric Definition

1. **Purpose:** does the screen need metrics or details?
2. **Grain:** is each source row an order, item, payment, customer, or day?
3. **Dimensions:** tenant, customer, date bucket, status, currency, product, channel.
4. **Measure:** order count, sum amount, sum quantity, average, distinct customers?
5. **Status policy:** how are paid, shipped, cancelled, and refunded handled?
6. **Money policy:** currency grouping, FX rates, rounding, taxes, discounts, and refunds?
7. **Time policy:** timezone, UTC boundaries, fiscal calendar, and late data?
8. **Freshness:** real-time, eventual, daily cutoff, or audited snapshot?
9. **Data scope:** user/tenant authorization and minimum group-size privacy requirements?

### 46.2. Projection Design

10. Does the report truly need managed entities?
11. If displaying only a few fields, is an appropriate DTO/record/interface/scalar projection chosen?
12. Are constructor expression arguments in the right order and types?
13. Are numeric `COUNT`/`SUM`/`AVG` types and `NULL` cases handled?
14. Do API DTOs avoid leaking persistence `Tuple`/`Object[]`/lazy proxies?
15. Do nested projections trigger extra joins/loading?
16. If fields are dynamic, do aliases/types have a stable contract?

### 46.3. Query Semantics

17. Does `WHERE` filter tenant/status/currency/date accurately before aggregation?
18. Does `GROUP BY` use stable identity rather than display name alone?
19. Does `HAVING` filter after aggregation per definition?
20. Are all non-aggregate selected expressions valid in `GROUP BY`?
21. Does `JOIN` cardinality multiply metric source rows?
22. When counting orders through items, are `DISTINCT` ID or `EXISTS` used?
23. When summing order totals, is to-many join duplication avoided?
24. Does `LEFT JOIN` preserve zero-data groups when needed, with filters placed properly in `ON`/`WHERE`?
25. No-data: do scalar `NULL`/zero and empty group lists match the API contract?
26. Are `ORDER BY` and a stable tie-breaker applied before pagination?
27. Do total groups / `countQuery` share identical filters and `HAVING`?
28. Is the date series complete or missing zero buckets?
29. Are currencies/units uniform prior to summation?
30. Are historical sources immutable captured values?

### 46.4. Performance

31. Does the query select the fewest suitable columns/rows?
32. Was SQL generated by JPQL/Criteria/Spring Data inspected?
33. Are there any N+1 or unnecessary join fetches?
34. Do index candidates match actual `WHERE`/`JOIN`/`ORDER BY`?
35. Does `EXPLAIN`/`ANALYZE` on representative data reveal scan/sort/hash bottlenecks?
36. Are there redundant indexes inflating write overhead?
37. Does pagination use deep `OFFSET` or very expensive `COUNT DISTINCT`?
38. Does the report cap date ranges, group counts, timeouts, and output bytes?
39. Is streaming genuinely bounded-memory on the current provider/driver?
40. Do caches / read replicas / materialized views match traffic and freshness requirements?

### 46.5. Operational Correctness

41. Does native SQL use parameter binding and allowlisted sorts?
42. Do cache keys and report snapshots include tenant/currency/timezone/filter/version?
43. Do queries across multiple dashboard cards share a snapshot/cutoff when needed?
44. Do materialized summaries have idempotency, rebuilds, and reconciliation?
45. Do read replicas have lag monitoring and genuine as-of timestamps?
46. Do async exports support restartability, access control, and retention?
47. Do tests cover fan-out, duplicate equal amounts, zero groups, and mixed currencies?
48. Are timezone boundaries, partial refunds, and late-arriving events tested?
49. Do integration tests use a database/dialect and migrations close to production?
50. Do metrics track query plans, p95 latency, DB reads, memory, and reporting error rates?

## 47. Further Reading and References

When applying to a real project, consult the specification/provider version matching your application:

- [Jakarta Persistence 3.2 Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): JPQL `SELECT`, constructor expressions, `GROUP BY`/`HAVING`, aggregate functions, Criteria API, typed queries.
- [Jakarta Persistence 3.2 API](https://jakarta.ee/specifications/persistence/3.2/apidocs/): `Tuple`, `CriteriaBuilder`, `Query`, and related API types.
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/): interface/class-based projections, repository queries, pagination, `countQuery`.
- [PostgreSQL Documentation](https://www.postgresql.org/docs/current/): aggregate functions, window functions, `EXPLAIN`, indexes, materialized views, date/time functions.
- [Hibernate ORM User Guide](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html): JPQL/HQL, DTO projections, query execution, fetch plans, and provider-specific behavior.

These links serve as reference documentation to verify APIs/versions during implementation; do not assume every HQL extension or PostgreSQL syntax is portable JPQL.

## 48. Summary

**Choosing projections and aggregate queries for reporting needs** requires distinguishing two questions: *what shape to return data in* and *at what grain to compute metrics*. The best optimization is **getting the metric right first, trimming unneeded data second, and only then tuning execution plans and scaling architecture**.

### 48.1. Core Rules

1. **Do not load entity graphs just to display numbers.** For stable lists/reports, DTO/record projections select only needed fields and cut object hydration / persistence context overhead.
2. **Use scalar aggregates for single metrics** such as `COUNT`/`SUM`, keeping in mind `COUNT=Long`, `AVG=Double`, and `SUM`'s `NULL` semantics.
3. **Use `GROUP BY` + DTO for breakdowns** by customer/status/currency; `HAVING` filters after grouping, `WHERE` filters source rows before grouping.
4. **Group by stable identity**, not display names that can collide.
5. **Know the grain before joining.** To-many joins can multiply order rows, breaking both `COUNT` and `SUM`. `COUNT(DISTINCT order.id)` fixes distinct counts, yet `SUM(DISTINCT amount)` never replaces a grain-accurate metric.
6. **Use `EXISTS` or pre-aggregation** when merely checking child existence or combining multiple child aggregates without multiplying rows.
7. **`LEFT JOIN` requires understanding `ON`/`WHERE` and `NULL`**, especially when showing customers/days without data.
8. **Money and time require business policies.** Never sum different currencies, never use current prices for historical figures, and never group by UTC days if reports follow local timezones.
9. **Grouped pagination counts groups**, not total source rows; add a stable tie-breaker and consider keyset/snapshots if figures shift.
10. **JPQL/Criteria fit moderate reports**, while native SQL fits when CTEs, window functions, time buckets, and DB-specific analytical features are needed.
11. **Read actual SQL and measure `EXPLAIN`**, indexes, sorting, memory, network, p95 latency, and concurrency. A DTO query can still be slow if scans/aggregates are huge.
12. **Use caches/replicas/materialized views/summary tables when workloads demand**, while defining freshness, security scope, snapshots, and reconciliation.
13. **Test arithmetic and edge-case data**, especially fan-out, identical amounts, zero results, timezone boundaries, refunds, mixed currencies, and cross-tenant isolation.

### 48.2. Simple Process to Remember

```text
Business report requirement
        |
        v
Define metric / grain / filters
        |
        v
Choose projection output contract
        |
        v
Choose JPQL / Criteria / native SQL
        |
        v
Check GROUP BY + JOIN correctness
        |
        v
Verify known fixture results
        |
        v
Inspect SQL + EXPLAIN + indexes
        |
        v
Measure memory / latency / concurrency
        |
        v
Scale with cache, replica, summary or OLAP
        |
        v
Monitor freshness, reconcile, retest
```

> **Practical principle:** *An effective report is not the query returning the fewest objects at all costs, but the query returning exact numbers, at the right scope, and at the right time for a reasonable cost. Projection solves data shape; aggregation solves computation; execution plans and read-model architecture solve scale.*
