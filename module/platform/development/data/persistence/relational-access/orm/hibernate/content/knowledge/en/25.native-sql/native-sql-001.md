# When to Use Native SQL in a Hibernate Application

## 1. The Problem: HQL/Criteria Already Exist, Why Do We Still Need Native SQL?

Hibernate ORM maps Java entities to relational tables and manages the Persistence Context, dirty checking, associations, and transactions. When querying data, developers usually use **HQL/JPQL** or the **Criteria API** to write against the entity model rather than working directly with table names, columns, and SQL syntax of a specific database management system.

For example, a business operation to view the list of paid orders:

```java
List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.status = :status " +
    "order by o.createdAt desc",
    PurchaseOrder.class
)
.setParameter("status", OrderStatus.PAID)
.getResultList();
```

Hibernate automatically translates the entity path `PurchaseOrder.status` to the appropriate column, handles the parameter type, generates SQL according to the dialect, and materializes the entities.

However, there are problems that require leveraging database-specific syntax, a tightly controlled SQL plan, or an atomic update statement whose expression in HQL/Criteria is unclear or not fully supported by the version in use. In those cases, **native SQL** is a reasonable tool.

PostgreSQL example:

```sql
SELECT
    o.id,
    o.order_number,
    o.attributes ->> 'shippingMethod' AS shipping_method
FROM purchase_orders o
WHERE o.attributes @> CAST(:jsonFilter AS jsonb);
```

The query above uses PostgreSQL-specific JSONB operators `->>` and `@>`. With native SQL, the application writes the query that the database understands directly, rather than requiring Hibernate to translate an equivalent expression.

**The key question is not “Can we write native SQL?” but “Why is native SQL more worthwhile than HQL/Criteria for this use case?”**

After this lesson, you will know how to identify suitable scenarios, invoke native queries in Hibernate/JPA, choose the result mapping type, keep transactions and the Persistence Context consistent, avoid SQL injection, and measure performance instead of optimizing based on gut feeling.

## 2. What Is Native SQL in the Context of Hibernate?

Native SQL is a SQL statement written using the table names, column names, and syntax accepted by the database management system. Hibernate acts as an intermediary to create the query, bind parameters, execute the statement, and optionally map results to scalars, DTOs, or managed entities.

JPA example:

```java
Query query = entityManager.createNativeQuery(
    "select id, order_number " +
    "from purchase_orders " +
    "where status = :status"
);

query.setParameter("status", "PAID");

List<?> rows = query.getResultList();
```

Unlike HQL:

```hql
select o.id, o.orderNumber
from PurchaseOrder o
where o.status = :status
```

In native SQL:

- `purchase_orders` is the **actual table** name.
- `order_number` is the **actual column** name.
- Functions and operators belong to the **database**.
- You are responsible for specifying which columns the SQL returns.
- Hibernate does not interpret the entire SQL statement as an entity path query tree.

In HQL/JPQL:

- `PurchaseOrder` is the entity name.
- `orderNumber` is the mapped Java property.
- Hibernate manages entity path transformations, association joins, and parts of the query syntax.

Native SQL **does not mean abandoning Hibernate completely**. You can still run SQL through `EntityManager` or `Session` and participate in the managed transaction. However, features that HQL can automatically inject into queries based on mappings are not applied by default in the same way to arbitrary SQL statements you write yourself.

## 3. Three Query Tools: HQL/JPQL, Criteria, and Native SQL

| Criterion | HQL/JPQL | Criteria API | Native SQL |
|---|---|---|---|
| Query language | Entities and properties | Typed entity expression tree | Tables, columns, and database SQL |
| Readability for static queries | Usually good | Can be verbose | Good for familiar complex SQL |
| Multi-branch dynamic filters | Queries can be composed | Very suitable | Requires careful building/binding |
| Portability | JPQL is fairly portable; HQL has extensions | Standard Criteria parts are fairly portable | Depends on SQL dialect/DB features |
| Association paths | Has mapping-based syntax | Has Root/Join/Path | Must manually write table/column joins |
| Entity results | Conveniently handled by Hibernate | Conveniently handled by Hibernate | Can map to entities but requires exact columns/mapping |
| DTO/scalar | Constructor projection, Tuple | Construct, Tuple | Aliases, Object[], mapping/transformer |
| Highly DB-specific syntax | May need functions/extensions | May need functions/extensions | Uses DB syntax directly |
| Refactoring Java field names | Handled via mapping | Can use static metamodel | SQL breaks easily when table/column names change |
| SQL shape control | Hibernate decides many parts | Hibernate decides many parts | Higher, though DB optimizer still chooses plan |
| Risks | N+1, wrong join/fetch | Tangled query tree, wrong join | Injection, stale context, DB lock-in, wrong mapping |

### Default Selection Principle

1. **HQL/JPQL** when querying by entities and associations, with clear syntax and relatively stable requirements.
2. **Criteria API** when there are many dynamic filters/sorts/joins that need to be composed conditionally.
3. **Native SQL** when you need a feature or SQL shape that the current version of HQL/Criteria cannot express well, or when there is clear measured evidence of the benefit of a specific SQL query.

Do not use native SQL just because “SQL is closer to the database so it must be faster.” Hibernate can generate equivalent SQL from HQL; the same SQL plan will not become faster merely because it originated from a different API.

## 4. Decision Tree Before Choosing Native SQL

```mermaid
flowchart TD
    A["Need to retrieve or modify data"] --> B{"Can HQL/Criteria express it clearly and sufficiently?"}
    B -->|"Yes"| C["Prefer HQL/Criteria"]
    B -->|"No or overly complex"| D{"Need specific DB feature, SQL plan, or DML?"}
    D -->|"Not sure"| E["Prototype and measure generated SQL"]
    D -->|"Yes"| F{"Accept dialect dependency and own the mapping?"}
    F -->|"No"| G["Revisit query/read model design"]
    F -->|"Yes"| H["Write native SQL with bound parameters"]
    H --> I["Define DTO/entity result mapping"]
    I --> J["Control transactions, cache, tenant/filters"]
    J --> K["Integration tests + EXPLAIN/load testing"]
```

Answer the following questions during review:

- **Which specific database feature** makes native SQL necessary?
- If a Hibernate upgrade adds equivalent HQL support, should it be migrated back to HQL?
- Are the results read-only, or will entities be placed into the Persistence Context for modification?
- Are there native UPDATE/DELETE/INSERT statements affecting already managed entities?
- Are there tenant, soft-delete, or authorization filters that must be included in the SQL?
- Are stable pagination/sorting and an accompanying count required?
- If migrating from PostgreSQL to another DB, what is the cost of porting the query?
- Are the SQL and execution plan tested on a real database?

## 5. Cases Where Native SQL Is Usually Reasonable

### 5.1. DBMS-Specific Features

Examples:

- PostgreSQL `jsonb`, containment operator `@>`, expression indexes, `RETURNING`.
- PostgreSQL full-text search with `to_tsvector`, `to_tsquery`, and GIN indexes.
- PostgreSQL `DISTINCT ON` or a specific CTE/materialization hint.
- SQL Server `OUTPUT`, T-SQL locking/index hints when verified necessary.
- Oracle-specific analytic functionality, hints, or specialized syntax.
- MySQL-specific upsert syntax or version-dependent JSON functions.

Some features can be called from HQL using functions or extensions. Native SQL is appropriate **when that capability is missing, too hard to express, or fails to produce the desired query plan**.

### 5.2. Reports/Read Models with Special SQL Shapes

Examples:

- Selecting the latest few records **per customer**.
- Multi-level group analysis.
- Aggregating, ranking, or computing ratios over large datasets.
- Using recursive CTEs for tree structures when the syntax/semantics fit the DB.
- Queries using views, materialized views, or specialized table-valued functions.

### 5.3. Atomic or Vendor-Specific DML

Examples:

- Updating stock with a non-negative condition, combined with `RETURNING` to retrieve the new state.
- `INSERT ... ON CONFLICT ...` in PostgreSQL.
- Atomic job claiming with `FOR UPDATE SKIP LOCKED` per dialect.
- Very large bulk data operations unsuitable for materializing individual entities.

**Not every bulk update needs native SQL.** HQL supports `update`/`delete`; Criteria also has `CriteriaUpdate` and `CriteriaDelete`. Choose native when additional SQL syntax/features are genuinely required.

### 5.4. Proven Query Plan Control

Sometimes Hibernate-generated SQL does not have the desired shape: redundant joins, complex nested queries, or queries that do not utilize indexes well. Only after:

1. Checking mappings and fetch plans.
2. Inspecting the actual SQL.
3. Running `EXPLAIN`/`EXPLAIN ANALYZE`.
4. Trying to tune HQL/Criteria first.
5. Re-measuring results on representative data.

…should you decide to keep native SQL to control query shape. Native SQL gives you **control over choosing the statement**, not the authority to force the optimizer into a fixed plan except via vendor-specific hints/mechanisms.

## 6. Cases Where Native SQL Should Usually Not Be Chosen

Native SQL can be a poor choice if used merely to:

- Fetch an entity by ID: `em.find(PurchaseOrder.class, id)` is usually clearer.
- Read a simple already-mapped association.
- Filter a few ordinary fields; HQL/Criteria suffice.
- Patch a `LazyInitializationException` with an ad-hoc SQL query without clear boundaries.
- Work around an N+1 issue without analyzing fetch joins, batching, subselects, or DTO projections.
- Update a simple managed entity where Hibernate dirty checking already does the right thing.
- Build dynamic queries by concatenating user input strings.
- “Optimize” without benchmarks and without inspecting the SQL plan.

Native SQL should also not be used automatically for every dashboard just because a report has many columns: HQL 6.x has powerful features such as window expressions, CTEs, and set operations depending on the version. **Do not assume that only native SQL can write CTEs or window functions.** Check the actual HQL feature set of your application's version before deciding.

## 7. Example Model: Order, Customer, and Inventory

Suppose the system has the following tables:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(64) NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    status VARCHAR(24) NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE inventory (
    sku VARCHAR(60) PRIMARY KEY,
    available_quantity INTEGER NOT NULL
        CHECK (available_quantity >= 0)
);
```

Corresponding entity:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(name = "order_number")
    private String orderNumber;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @Column(name = "total_amount")
    private BigDecimal totalAmount;

    @Column(name = "created_at")
    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getOrderNumber() { return orderNumber; }
    public BigDecimal getTotalAmount() { return totalAmount; }
}
```

The snippets below may use `EntityManager em` or `Session session` within an application-managed transaction. Table names, fields, and Java classes are illustrative only; production code requires full imports and mappings consistent with the DB.

## 8. Native SELECT Returning Scalars: The Simplest Case

When only a lightweight report is needed, materializing entities is unnecessary.

SQL:

```sql
SELECT
    o.id,
    o.order_number,
    o.total_amount
FROM purchase_orders o
WHERE o.status = :status
ORDER BY o.id;
```

JPA:

```java
List<?> rows = em.createNativeQuery(
    "select o.id, o.order_number, o.total_amount " +
    "from purchase_orders o " +
    "where o.status = :status " +
    "order by o.id"
)
.setParameter("status", "PAID")
.getResultList();

for (Object row : rows) {
    Object[] values = (Object[]) row;

    Number idNumber = (Number) values[0];
    String orderNumber = (String) values[1];
    BigDecimal total = (BigDecimal) values[2];

    Long id = idNumber.longValue();
    System.out.println(id + " " + orderNumber + " " + total);
}
```

### Notes on Value Types

Native result types are affected by the JDBC driver, SQL expressions, and dialect. A `BIGINT` may be returned as different `Number` types; `COUNT(*)` may yield `Long`, `BigInteger`, or a provider-handled numeric type. `NUMERIC` values are typically `BigDecimal` but depend on schema and driver.

Do not cast every numeric column to `Long` just because the SQL uses `BIGINT`, and do not assume a single-column query always returns `Object[]`: a single-column native scalar selection can return the scalar directly per row.

### When Should This Result Type Be Used?

- Small queries with few columns.
- Internal reports that do not need many DTO classes.
- Prototypes to evaluate a query plan.

For long-lived APIs, `Object[]` is hard to maintain because it depends on SELECT column order. Consider DTO mapping with explicit aliases.

## 9. Native SELECT Returning Hibernate-Managed Entities

If you need a `PurchaseOrder` entity from the query:

```java
List<?> rows = em.createNativeQuery(
    "select o.* from purchase_orders o " +
    "where o.status = :status",
    PurchaseOrder.class
)
.setParameter("status", "PAID")
.getResultList();

for (Object value : rows) {
    PurchaseOrder order = (PurchaseOrder) value;
    System.out.println(order.getOrderNumber());
}
```

With `EntityManager#createNativeQuery(sql, EntityClass)`, Hibernate maps result rows to the declared entity type. Entities loaded into the Persistence Context can participate in the identity map and be managed like other Hibernate entities, provided the result mapping is valid.

### Must Return Enough Columns for Entity Mapping

A query like:

```sql
SELECT id, order_number
FROM purchase_orders;
```

is usually **not enough** for Hibernate to properly hydrate a `PurchaseOrder` entity that also has `status`, `totalAmount`, `createdAt`, and a foreign key. Depending on the mapping, missing columns can lead to a JDBC/SQL exception, incomplete state, or unsupported behavior.

In single-table examples, `SELECT o.*` is a concise way to retrieve all columns of an entity. However, `SELECT *` is not recommended for all native SQL:

- Multi-table joins can have colliding column names such as `id` and `status`.
- Inheritance, discriminators, or secondary tables may require additional mapping.
- Schema changes can make queries depend on unintended columns.
- A DTO projection is usually better if only a few fields are needed.

### Entity Results Do Not Automatically Fetch All Associations

If `PurchaseOrder` has a lazy `customer` association, a native SELECT from the orders table does not mean `customer` has been loaded. Accessing `order.getCustomer()` may still issue SQL according to the mapping/fetch plan.

Native SQL is not immune to N+1. When multiple associations are needed, you must design an appropriate fetch/mapping strategy or separate query.

### Queries Returning Entities Remain Subject to the Persistence Context

When an entity with the same identifier is already managed in the Session, Hibernate may return the existing managed instance. Do not treat every native SELECT as an independent “read latest state” operation regardless of the first-level cache.

If native SQL is used to confirm changes from the DB while the Session holds old state, you must consider `flush`, `refresh`, `clear`, and transaction isolation.

## 10. Native Queries via the Session API

Hibernate `Session` has its own native query API:

```java
List<PurchaseOrder> orders = session.createNativeQuery(
    "select o.* from purchase_orders o " +
    "where o.status = :status",
    PurchaseOrder.class
)
.setParameter("status", "PAID")
.getResultList();
```

Some Hibernate-specific features also allow declaring scalar/result handling or query synchronization more explicitly.

Example using `addScalar` (exact API signatures and how `BasicType`/`JavaType` are declared vary across Hibernate versions):

```java
var query = session.createNativeQuery(
    "select id, order_number from purchase_orders"
);

query.addScalar("id", Long.class);
query.addScalar("order_number", String.class);

List<?> rows = query.getResultList();
```

In production, use the exact overload provided by your project's Hibernate version. Do not assume old `addScalar` examples using `StandardBasicTypes` will compile identically across major versions.

### When to Choose Session over EntityManager?

- The application already uses Hibernate native APIs.
- You need query-space synchronization APIs (`addSynchronized...`).
- You need mapping/transformer mechanisms or Hibernate-specific extensions.

When Hibernate-specific features are not needed, `EntityManager` suffices for many native SELECT/DML statements and keeps the code on the familiar JPA API surface.

## 11. DTO Result Mapping: Avoiding Object[] in Business Code

DTOs decouple native SQL results from managed entities and prevent APIs from accidentally serializing an entity graph.

```java
public record OrderReportRow(
    Long orderId,
    String orderNumber,
    BigDecimal totalAmount,
    Long itemCount
) {}
```

Suppose there is an `order_lines` table:

```sql
CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES purchase_orders(id),
    sku VARCHAR(60) NOT NULL,
    quantity INTEGER NOT NULL
);
```

Query:

```sql
SELECT
    o.id AS order_id,
    o.order_number AS order_number,
    o.total_amount AS total_amount,
    COUNT(l.id) AS item_count
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
WHERE o.status = :status
GROUP BY o.id, o.order_number, o.total_amount
ORDER BY o.id;
```

### 11.1. Manual, Order-Explicit Mapping

```java
List<?> raw = em.createNativeQuery(sql)
    .setParameter("status", "PAID")
    .getResultList();

List<OrderReportRow> report = new ArrayList<>();

for (Object row : raw) {
    Object[] values = (Object[]) row;
    report.add(new OrderReportRow(
        ((Number) values[0]).longValue(),
        (String) values[1],
        (BigDecimal) values[2],
        ((Number) values[3]).longValue()
    ));
}
```

This is a simple approach that requires no mapping annotations. Downside: column order and casts must be kept consistent manually.

### 11.2. @SqlResultSetMapping and @ConstructorResult

Jakarta Persistence supports declaring native query mappings:

```java
@SqlResultSetMapping(
    name = "OrderReportRowMapping",
    classes = @ConstructorResult(
        targetClass = OrderReportRow.class,
        columns = {
            @ColumnResult(name = "order_id", type = Long.class),
            @ColumnResult(name = "order_number", type = String.class),
            @ColumnResult(name = "total_amount", type = BigDecimal.class),
            @ColumnResult(name = "item_count", type = Long.class)
        }
    )
)
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    // PurchaseOrder entity mappings.
}
```

This annotation snippet illustrates the mapping placed on a managed class, **not a replacement for the full entity definition** shown in the previous section.

Execution:

```java
List<?> rows = em.createNativeQuery(
    sql,
    "OrderReportRowMapping"
).setParameter("status", "PAID")
 .getResultList();

List<OrderReportRow> report = rows.stream()
    .map(OrderReportRow.class::cast)
    .toList();
```

`@ColumnResult` and `@ConstructorResult` match aliases to constructor arguments. The SQL must return the declared aliases, and constructor types and order must be compatible. `COUNT` and numeric conversions are cases that should be tested with the specific JDBC driver.

### 11.3. EntityResult and FieldResult

`@SqlResultSetMapping` also supports mapping query columns to an entity via `@EntityResult`/`@FieldResult`. This is an option when the result set has aliases that do not match standard mapping names or in complex join queries.

However, entity mapping for a native query does not automatically resolve arbitrary nested relationships. For read models spanning multiple tables with aggregated fields, DTOs are usually clearer and less coupled to the Persistence Context lifecycle.

## 12. Parameter Binding: Safe for Values, Not Safe for Arbitrary Structure

Native queries should bind values via parameters:

```java
List<?> rows = em.createNativeQuery(
    "select id, order_number " +
    "from purchase_orders " +
    "where status = :status and total_amount >= :minimum"
)
.setParameter("status", "PAID")
.setParameter("minimum", new BigDecimal("100000"))
.getResultList();
```

Avoid string concatenation of values:

```java
// Unsafe:
String sql =
    "select * from purchase_orders where order_number = '" +
    userSuppliedNumber + "'";
```

The bug is not only quotes and injection; you also take on escaping, conversion, and query plan caching yourself.

### 12.1. Table/Column Names Cannot Be Bound Like Values

Wrong idea:

```java
String sql = "select * from :tableName order by :sortColumn";
```

JDBC parameters represent **values**, not table names, column identifiers, or SQL keywords. `:sortColumn` in ORDER BY does not become a column name understood by the optimizer the way you might expect.

If an API allows sorting:

```java
String orderBy = switch (sortField) {
    case CREATED_AT -> "o.created_at";
    case AMOUNT -> "o.total_amount";
    case ORDER_NUMBER -> "o.order_number";
};

String direction = descending ? "DESC" : "ASC";

String sql = """
    SELECT o.id, o.order_number, o.total_amount
    FROM purchase_orders o
    WHERE o.status = :status
    ORDER BY
    """ + orderBy + " " + direction + ", o.id DESC";
```

`sortField` is an application-defined enum/allow-list, not an arbitrary column name from an HTTP request. The sort direction is also chosen from valid values rather than taking raw user input directly.

### 12.2. IN Lists

Some Hibernate native query APIs support `setParameterList`:

```java
var query = session.createNativeQuery(
    "select id, order_number " +
    "from purchase_orders where id in (:ids)"
);

query.setParameterList("ids", orderIds);
List<?> result = query.getResultList();
```

`setParameterList` is a Hibernate-specific API; do not assume `EntityManager#createNativeQuery` or every JDBC driver supports binding a Java `List` as a standard SQL placeholder in all cases.

If the list is empty, define the business rule: return empty, omit the filter, or reject the input. Do not emit `IN ()` and expect every dialect to handle it identically.

For very large lists, consider temporary tables, batching, or database-specific array/table-valued parameters.

## 13. PostgreSQL JSONB: An Example Where Native SQL Has Clear Benefits

Suppose `purchase_orders` has a JSONB column `attributes`:

```sql
ALTER TABLE purchase_orders
ADD COLUMN attributes jsonb NOT NULL DEFAULT '{}'::jsonb;

CREATE INDEX ix_orders_attributes_gin
ON purchase_orders USING GIN (attributes);
```

Query to retrieve the shipping method and filter orders that have matching JSON attributes:

```sql
SELECT
    o.id,
    o.order_number,
    o.attributes ->> 'shippingMethod' AS shipping_method
FROM purchase_orders o
WHERE o.attributes @> CAST(:filterJson AS jsonb)
ORDER BY o.id;
```

Java:

```java
String filterJson = "{\"shippingMethod\":\"EXPRESS\"}";

List<?> rows = em.createNativeQuery(sql)
    .setParameter("filterJson", filterJson)
    .getResultList();
```

In PostgreSQL:

- `->>` extracts a JSON attribute value as text.
- `@>` checks JSONB containment.
- `CAST(:filterJson AS jsonb)` tells the database the JSONB type of the parameter.
- A GIN index can support certain forms of JSONB predicates, though you must check the specific operator class and query plan.

### Limitations

This query is **not portable** to MySQL/Oracle/SQL Server without rewriting the syntax. If the application is committed to PostgreSQL and JSONB is a core part of the domain/read model, that dependency can be completely reasonable.

Conversely, if you only need to query common fields like `status` or `createdAt`, HQL/Criteria usually incur less database coupling.

## 14. Window Functions and CTEs: Choose Native Based on Real Need

Problem: fetch **at most the three most recent orders for each customer**.

Example SQL:

```sql
WITH ranked_orders AS (
    SELECT
        o.id,
        o.customer_id,
        o.order_number,
        o.created_at,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.created_at DESC, o.id DESC
        ) AS rn
    FROM purchase_orders o
    WHERE o.status = :status
)
SELECT
    id,
    customer_id,
    order_number,
    created_at
FROM ranked_orders
WHERE rn <= :limitPerCustomer
ORDER BY customer_id, rn;
```

`ROW_NUMBER() OVER (PARTITION BY ...)` numbers rows within each customer group. `rn <= :limitPerCustomer` selects a maximum count per group, rather than a single global LIMIT across the entire list.

### Why Might Native Be Chosen?

- The query was designed and tuned specifically by the database/DBA team.
- Dialect-dependent hints or CTE structures are needed.
- The HQL/Criteria version in use cannot express a specific feature accurately.
- There are clear measurements from query plans or additional features.

### Important Distinction

Modern Hibernate HQL supports advanced constructs such as window functions and CTEs in certain versions. Therefore, **a CTE or window function does not automatically force native SQL**.

A sound workflow is to try expressing it in HQL if your version supports it, inspect the generated SQL, and then decide whether native truly gives an advantage in expressiveness, optimization, or maintainability.

## 15. Upsert and RETURNING: Native SQL for Dialect-Dependent Operations

PostgreSQL provides:

```sql
INSERT INTO inventory_reservations (
    request_key,
    sku,
    quantity
)
VALUES (
    :requestKey,
    :sku,
    :quantity
)
ON CONFLICT (request_key) DO NOTHING
RETURNING id;
```

Suppose the table is:

```sql
CREATE TABLE inventory_reservations (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    request_key VARCHAR(80) NOT NULL UNIQUE,
    sku VARCHAR(60) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
```

The application wants a given request key to create at most one reservation record. `ON CONFLICT DO NOTHING` avoids duplicate key inserts when two requests race; `RETURNING id` returns the ID if the row was just inserted.

### Critical Pitfall: Conflict Does Not Mean the Operation Completed

If `RETURNING` returns no row because `request_key` already exists:

1. Re-read the existing reservation.
2. Compare `sku` and `quantity` with the original intent.
3. If the payload matches, apply the idempotent replay policy.
4. If the payload differs, return a business conflict; do not treat it as success.

If the reservation must also deduct inventory or emit an event, those steps need the **same transaction and consistent concurrency rules**. Simply inserting the key does not guarantee the entire use case completed properly.

### RETURNING Is Not Like a Standard executeUpdate()

An `INSERT/UPDATE ... RETURNING` statement can return a **result set**. The calling API and result type must follow the provider/JDBC driver; do not automatically call `executeUpdate()` and expect to receive all RETURNING columns.

When only the affected row count is needed, `executeUpdate()` on native UPDATE/DELETE can be appropriate. When returned data is needed, construct the native query using an API and dialect that support result sets, and test how results are retrieved.

## 16. Atomic UPDATE: When Does Native SQL Help Avoid Read-Modify-Write Races?

Suppose multiple requests buy the same SKU concurrently. Code that reads stock and subtracts on the entity without concurrency controls can suffer lost updates or version contention.

A conditional SQL statement:

```sql
UPDATE inventory
SET available_quantity = available_quantity - :requested
WHERE sku = :sku
  AND available_quantity >= :requested;
```

Java:

```java
int updated = em.createNativeQuery(
    "update inventory " +
    "set available_quantity = available_quantity - :requested " +
    "where sku = :sku " +
    "and available_quantity >= :requested"
)
.setParameter("requested", requestedQuantity)
.setParameter("sku", sku)
.executeUpdate();

if (updated != 1) {
    throw new InsufficientStockOrMissingSkuException();
}
```

The predicate and subtraction are executed by the database in a single statement, avoiding splitting “read -> compute -> write” into unsynchronized steps.

### Do Not Conclude Only Native SQL Can Do This

An HQL bulk update can also express subtraction and predicates over mapped entities. Choose native if you additionally need specialized syntax, `RETURNING`, lock hints, or a SQL shape that ORM queries do not conveniently provide.

### Transaction Condition

If the use case also creates an Order and an OutboxEvent, it must run within an appropriate transaction so all steps commit or roll back together. An atomic UPDATE protects the stock invariant in a single statement, but does not replace the transaction boundary of the entire use case.

## 17. Native DML and the Persistence Context: Stale Data Risk

This is the most important difference when mixing ORM with native UPDATE/DELETE.

Suppose the Session has loaded:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 101L);
System.out.println(order.getStatus()); // NEW
```

Then native SQL changes the status:

```java
em.createNativeQuery(
    "update purchase_orders " +
    "set status = :status " +
    "where id = :id"
)
.setParameter("status", "PAID")
.setParameter("id", 101L)
.executeUpdate();
```

Within the same Persistence Context, `order` may still hold `status = NEW`. Native DML operates directly on the database and does not go through dirty checking on each managed entity.

```text
Persistence Context                         Database
-------------------                         --------
PurchaseOrder#101.status = NEW              status = NEW
                   |
                   | native UPDATE
                   +--------------------->  status = PAID
                   |
PurchaseOrder#101.status = NEW              status = PAID
        (stale object)
```

### Handling Options by Situation

**Refresh a specific entity:**

```java
em.refresh(order);
```

Hibernate can reload state from the database according to the active transaction/isolation.

**Clear the Persistence Context:**

```java
em.clear();
```

This detaches managed entities. Subsequent `find` calls can build fresh state. However, `clear()` **does not flush unwritten changes**, so pending work must be handled before clearing.

**Separate unit-of-work boundaries:** execute native batch DML in a dedicated transaction/Persistence Context if appropriate, then use another context to read state.

### Decision Table

| Situation | Action to Consider |
|---|---|
| Native UPDATE modifies a single managed Order | `refresh(order)` or separate transaction/context |
| Native bulk UPDATE affects thousands of Orders | Flush pending changes first, execute DML, clear/detach appropriately |
| Native DELETE deletes a managed entity | Do not keep using the entity as if it still exists; clear/detach and handle associations |
| Pending changes exist on entities touched by native UPDATE | Define flush order; avoid a later flush overwriting native state |
| L2 cache/query cache is enabled | Review synchronization/invalidation per Hibernate API/version |

**`refresh` or `clear` does not guarantee business consistency if transaction isolation or business steps are already flawed.** They address Persistence Context state, not concurrency design.

## 18. Flush and Execution Order: ORM Write Before Native Read

Suppose an entity has been modified in memory:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 101L);
order.markPaid();

// Hibernate may not have sent the UPDATE for the entity yet.
Object status = em.createNativeQuery(
    "select status from purchase_orders where id = :id"
)
.setParameter("id", 101L)
.getSingleResult();
```

Hibernate dirty checking may defer SQL UPDATE until flush/commit. When a native query reads the database before those changes are flushed, the order of data visibility must be considered.

### Do Not Rely on One Auto-Flush Rule for All APIs

Flush behavior for native queries can vary across:

- `EntityManager` vs `Session` API.
- `FlushModeType.AUTO`, `COMMIT`, or Hibernate-specific flush modes.
- Whether the native query declares synchronized query spaces.
- Hibernate version.
- Active transaction and persistence context state.

Do not claim that “every native SELECT always flushes first” or “native SELECT never flushes.”

### When a Native Query Must See Prior ORM Writes

An explicit approach within a transaction:

```java
order.markPaid();
em.flush();

Object status = em.createNativeQuery(
    "select status from purchase_orders where id = :id"
)
.setParameter("id", order.getId())
.getSingleResult();
```

`flush()` sends pending DML to the database **within the current transaction**, which does not mean commit. The transaction can still roll back afterward.

### Synchronizing Query Spaces via Hibernate API

For native queries via Hibernate `Session`, you can declare which tables/entities the SQL accesses:

```java
var query = session.createNativeQuery(
    "select o.id, o.order_number " +
    "from purchase_orders o where o.status = :status"
);

query.addSynchronizedEntityClass(PurchaseOrder.class);
query.setParameter("status", "PAID");
List<?> rows = query.getResultList();
```

Synchronization APIs tell Hibernate which entity/table spaces the query touches, supporting auto-flush and cache invalidation aspects depending on version.

There is also an API like `addSynchronizedQuerySpace("purchase_orders")` in appropriate versions. You must use the exact query space name and verify the exact API version.

**Registering synchronization alone does not replace analyzing DML ordering** when native queries modify multiple tables or when mappings are complex.

## 19. Native UPDATE/DELETE and Optimistic Locking

Suppose an entity uses a version:

```java
@Version
private long version;
```

Hibernate normally uses `version` when updating a managed entity to detect optimistic locking conflicts.

A native SQL statement:

```sql
UPDATE purchase_orders
SET status = 'PAID'
WHERE id = :id;
```

**does not automatically enforce the entity's full optimistic locking protocol** if you do not write it into the SQL. The database can update the row regardless of the current version, and managed entities in the context will not automatically update their snapshot/version.

If explicit optimistic concurrency is needed in native SQL:

```sql
UPDATE purchase_orders
SET
    status = :newStatus,
    version = version + 1
WHERE id = :id
  AND version = :expectedVersion;
```

Then:

```java
if (updatedRows == 0) {
    throw new OptimisticConflictException();
}
```

This is only a pattern. You must check:

- Does the version column have the right type and generation strategy?
- Does a DB trigger or mapping update the version separately?
- Are there other invariants in the `WHERE` clause?
- Does any managed entity hold the old version?
- Is the driver's affected row count reliable for your case?

When modifying a normal managed entity, letting Hibernate handle `@Version` is usually less risky than hand-rolling the protocol.

## 20. Native SQL Bypasses Parts of the Entity Lifecycle

Native bulk UPDATE/DELETE does not run as per-entity operations:

- Does not dirty check individual objects.
- Does not automatically update the first-level cache of already-loaded objects.
- Should not be assumed to run entity lifecycle callbacks like `@PreUpdate` or `@PreRemove` per row.
- Does not automatically apply all `CascadeType`/`orphanRemoval` rules at the object-graph level.
- Does not automatically update versions with managed-update semantics.
- Does not automatically run Bean Validation the way persist/merge on entities can.
- Database constraints, triggers, and database cascades still remain in effect.

Example:

```java
@PreRemove
public void beforeDelete() {
    auditService.recordRemoval(id);
}
```

Do not expect:

```sql
DELETE FROM purchase_orders WHERE status = 'CANCELLED';
```

to invoke `beforeDelete()` for every Order. If auditing is a critical invariant, design auditing at the appropriate layer: transaction service, domain operation, database trigger, or explicit batch audit records.

## 21. Second-Level Cache, Query Cache, and Synchronization

Hibernate may have:

1. **First-level cache** in the Persistence Context (always present with Session/EntityManager).
2. **Second-level cache** for entities/collections if configured.
3. **Query cache** if enabled and used.

Native SQL modifies the database directly, and caches may not know the full scope of affected data if query spaces are not declared or statements execute outside Hibernate.

Some Hibernate versions apply broad invalidation for native DML with unknown query spaces; other cases require synchronization metadata for Hibernate to identify the affected scope. **Do not describe a single cache invalidation rule for all versions/configurations.**

### If Native SQL Reads/Modifies Cached Entities

- Check whether entity/collection caches and query cache are enabled.
- Identify the tables/query spaces read or modified by the statement.
- Use Hibernate synchronization APIs where appropriate.
- For JDBC executed outside Hibernate, you may need explicit cache invalidation by design.
- Test re-reading from a new Session and from L2 cache after native DML.

Do not use `em.clear()` as a solution for L2 cache; it primarily affects the first-level cache of the current `EntityManager`.

## 22. Native SQL, Tenants, and Soft Delete: Critical for Security

Suppose a multi-tenant system stores tenant IDs in a shared table:

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    order_number VARCHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL,
    deleted_at TIMESTAMP NULL
);
```

In HQL over entities, Hibernate may apply configured filters, discriminator restrictions, or multi-tenancy mechanisms. With raw native SQL written directly, **never assume Hibernate automatically appends all tenant, soft-delete, or authorization conditions to every native query**.

Dangerous query:

```sql
SELECT id, order_number
FROM purchase_orders
WHERE status = :status;
```

If multiple tenants share the table, this query can read another tenant's data.

Safer query matching business boundaries:

```sql
SELECT id, order_number
FROM purchase_orders
WHERE tenant_id = :tenantId
  AND deleted_at IS NULL
  AND status = :status;
```

### Things You Must Guarantee Yourself

- Take `tenantId` from trusted request/session identity, never verbatim from unverified input.
- Every join/subquery has appropriate tenant boundaries.
- Soft-delete semantics apply consistently across all involved tables.
- Authorization is not merely “hidden” in a UI query; it must be enforced at the access point.
- Database Row-Level Security, if used, is an independent defense layer that still depends on role/session configuration.
- Schema/database-based multi-tenancy can affect connection/schema routing; still verify that SQL queries the right schema/database.

**Native SQL may bypass ORM-level mapping conveniences, but must never bypass data access rules.**

## 23. Pagination and Sorting in Native Queries

Native queries can paginate via the API:

```java
Query query = em.createNativeQuery(
    "select o.id, o.order_number " +
    "from purchase_orders o " +
    "where o.status = :status " +
    "order by o.created_at desc, o.id desc"
);

query.setParameter("status", "PAID");
query.setFirstResult(page * size);
query.setMaxResults(size);

List<?> rows = query.getResultList();
```

Whether and how Hibernate applies limit/offset to native SQL depends on dialect, SQL shape, and version. If the SQL already contains `LIMIT/OFFSET`, `FETCH FIRST`, or CTE pagination, avoid applying two conflicting layers of pagination.

### Deterministic Ordering

`ORDER BY created_at DESC` is insufficient when multiple rows share the same timestamp. Add an ID or unique key:

```sql
ORDER BY o.created_at DESC, o.id DESC
```

With large offsets, the database may have to skip many rows before returning a page. For large data streams, consider keyset pagination:

```sql
SELECT o.id, o.order_number, o.created_at
FROM purchase_orders o
WHERE o.status = :status
  AND (
      o.created_at < :lastCreatedAt
      OR (
          o.created_at = :lastCreatedAt
          AND o.id < :lastId
      )
  )
ORDER BY o.created_at DESC, o.id DESC
LIMIT :pageSize;
```

The pattern above illustrates descending pagination after the last key pair. You must handle the first page without a cursor, nullable columns, sort keys, and transaction snapshots according to the actual contract.

### Separate Count Query

If the API needs the total number of Orders:

```sql
SELECT COUNT(*)
FROM purchase_orders o
WHERE o.status = :status;
```

Do not use the row count of the current page as the total. If the data query has a to-many join that multiplies rows, the count must also match the number of **unique entities/orders** presented by the API, potentially using `COUNT(DISTINCT o.id)` or `EXISTS`.

## 24. Native Locking and Job Queues: Know Your Specific DB

A worker claiming unprocessed jobs may want to avoid multiple workers picking the same job:

```sql
SELECT j.id, j.payload
FROM jobs j
WHERE j.status = 'READY'
ORDER BY j.created_at, j.id
FOR UPDATE SKIP LOCKED
LIMIT :batchSize;
```

Locking syntax and semantics must be verified on the target database. Within an appropriate transaction, `SKIP LOCKED` allows a worker to skip rows already locked by another transaction, suiting certain competing-consumer queues.

### Do Not Just SELECT and Drop the Transaction

If a worker:

1. SELECTs unprocessed jobs.
2. Commits immediately, releasing locks.
3. Processes externally without recording a claim/reservation state.

…then another worker can pick up the same job. Design an appropriate state machine/claim token, transaction boundary, retry, and idempotency.

### HQL Also Has Locking APIs

Hibernate supports lock modes and lock hints/timeouts depending on version/dialect. Having `FOR UPDATE` does not automatically require native SQL. Native is usually chosen when an exact vendor-specific locking statement or query shape is needed that ORM APIs do not cover well.

## 25. Native SQL and Transactions: Business Boundaries Still Apply

Native SQL run via `EntityManager` or `Session` **does not automatically turn multiple statements into an atomic transaction**.

Service example:

```java
@Transactional
public void confirmOrder(long orderId) {
    PurchaseOrder order = repository.findById(orderId)
        .orElseThrow(OrderNotFoundException::new);

    int updated = entityManager.createNativeQuery(
        "update purchase_orders " +
        "set status = :newStatus " +
        "where id = :orderId and status = :expectedStatus"
    )
    .setParameter("newStatus", "PAID")
    .setParameter("expectedStatus", "NEW")
    .setParameter("orderId", orderId)
    .executeUpdate();

    if (updated != 1) {
        throw new OrderStateConflictException();
    }

    // If order is needed again, handle stale state.
    entityManager.refresh(order);
}
```

This is an example illustrating transactions and stale state. In a real system, consider `@Version`, payment idempotency, auditing, and side-effect steps; do not call an external payment provider inside a long transaction just because the SQL update is atomic.

### SQLException and Rollback-Only

Databases can mark a transaction as aborted when native SQL hits a constraint violation, deadlock, or syntax error. After a serious persistence error, do not continue using the same Session as if nothing happened.

When using Spring `@Transactional`, exceptions and rollback rules must be handled properly at the transaction boundary. When using the resource-local Session API, roll back/close the Session if the attempt fails. For transient errors requiring retry, retry the **entire business operation in a new transaction/context**, rather than re-running the last statement in a broken transaction.

## 26. Combining Native SQL with JDBC/JdbcTemplate: Know Who Owns the Connection

In some cases, a very large workload or batch import fits plain JDBC, Spring `JdbcTemplate`, or a driver-specific bulk API better than the Hibernate entity lifecycle.

If the application uses Hibernate:

- `Session#doWork(...)` or `doReturningWork(...)` allows JDBC operations on the Session-associated connection.
- With Spring, `JdbcTemplate` can participate in the transaction when the `DataSource` and transaction manager are configured consistently.
- Do not close or commit a connection owned by Hibernate or the transaction manager.
- Do not run SQL through an entirely different `DataSource`/connection and assume it shares a transaction with entity changes.
- After JDBC DML, the Persistence Context and caches can become stale just like with native DML.

Hibernate example:

```java
session.doWork(connection -> {
    try (PreparedStatement ps = connection.prepareStatement(
            "update inventory " +
            "set available_quantity = available_quantity - ? " +
            "where sku = ? and available_quantity >= ?")) {

        ps.setInt(1, quantity);
        ps.setString(2, sku);
        ps.setInt(3, quantity);
        int updated = ps.executeUpdate();

        if (updated != 1) {
            throw new SQLException("Inventory reservation failed");
        }
    }
});
```

This snippet illustrates using the connection and prepared statement; exception semantics and translation to domain exceptions must be designed separately. If only a single native UPDATE is needed, `EntityManager.createNativeQuery` is usually more concise.

## 27. SQL Schema Migrations, Views, and Access Permissions

Native queries are tightly coupled to the real schema. During a migration:

```text
purchase_orders.order_number
             |
             v
purchase_orders.external_order_code
```

HQL queries using entity properties can keep working if the mapping is updated while the Java property name remains unchanged. Native SQL containing `order_number` will fail if the physical column is renamed or split and the query is not updated.

### Practices to Coordinate

- Maintain versioned migrations via Flyway, Liquibase, or an equivalent tool.
- Search for native SQL references when renaming tables/columns.
- Test queries against the post-migration schema.
- Check database views, materialized views, and application role permissions.
- For zero-downtime migrations, consider the overlap window when two application versions run simultaneously.
- Do not alter a view in a way that changes aliases/types without updating DTO mappings.

If native SQL depends on a view such as `order_reporting_view`, that view becomes a **data contract** requiring versioning and permission management just like code.

## 28. Native Queries Can Fail Due to Aliases and Column Names

Join example:

```sql
SELECT *
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id;
```

Both tables may have `id` and `created_at` columns. With alias-based or DTO result mappings, duplicate aliases make values ambiguous or cause Hibernate/JDBC errors.

Clearer approach:

```sql
SELECT
    o.id AS order_id,
    o.order_number AS order_number,
    c.id AS customer_id,
    c.full_name AS customer_name
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id;
```

For DTOs, give each selection a specific alias. For complex entity result mappings, `@SqlResultSetMapping`/`@FieldResult` or an appropriate Hibernate mechanism must be used to resolve aliases.

### Do Not Confuse Aliases with Java Properties

A query returning alias `customer_name` does not make `PurchaseOrder.customer.name` eagerly fetched into the entity. Aliases only name columns in the result set; entity relationships are still governed by entity mappings and how result mapping is configured.

## 29. Where Can Native Queries Break Portability?

It is not only JSONB syntax that is non-portable. Other areas include:

| Issue | Example Differences Across DBs |
|---|---|
| Pagination | `LIMIT/OFFSET`, `FETCH FIRST`, `TOP` |
| Upsert | `ON CONFLICT`, `ON DUPLICATE KEY UPDATE`, `MERGE` |
| Returning | `RETURNING`, `OUTPUT`, or equivalent APIs |
| JSON | `jsonb`, `JSON_EXTRACT`, `JSON_VALUE` |
| Arrays | `ANY`, array parameters, table-valued parameters |
| Full-text | `tsvector`, `MATCH ... AGAINST`, vendor search APIs |
| Locking | `FOR UPDATE SKIP LOCKED`, hints, or other syntax |
| Boolean | SQL boolean and JDBC representations differ |
| Date/time | Intervals, timezone arithmetic, timestamp syntax |
| Case/Collation | Case-sensitive/case-insensitive matching |
| Identifier quoting | Quotes, reserved words, case folding |
| Data types | UUID, JSON, NUMERIC, binary, custom types |

If a project has committed to one DB long-term, **dialect dependency is an acceptable trade-off**. Still, document it clearly in code/docs and protect it with integration tests.

If a product must support multiple DBs, you should:

- Keep portable query logic in HQL/Criteria where possible.
- Isolate native SQL in dedicated repositories/adapters.
- Provide per-dialect implementations for required DB-specific features.
- Test all supported dialects.
- Avoid scattering vendor-specific SQL strings across services/controllers.

## 30. Performance: Native SQL Is Not Automatically Faster

Compare:

```hql
select o.id, o.orderNumber
from PurchaseOrder o
where o.status = :status
```

and native:

```sql
SELECT id, order_number
FROM purchase_orders
WHERE status = :status;
```

If Hibernate generates SQL with the same conditions and the database chooses the same query plan, there is no basis to claim native SQL is significantly faster.

Real sources of cost:

- Number of round trips to the DB.
- Number of rows and bytes returned.
- Join cardinality.
- Index selectivity and plan stability.
- Query parse/bind/prepare and caching.
- Entity hydration and dirty checking.
- Transaction/lock duration.
- Concurrency with other workloads.

Native SQL can **reduce** cost if it returns a small DTO directly, avoids an unnecessary join, or uses a specialized operator/index. It can also **increase** cost if the query plan is poor, the result is overly wide, or it bypasses existing ORM optimizations.

### Reliable Benchmarking Process

1. Capture the actual SQL generated by HQL/Criteria.
2. Write the native alternative with **equivalent results**.
3. Run against a database of the same production version/dialect.
4. Create representative data in row counts, skew, and hot rows.
5. Compare `EXPLAIN`, row counts, p50/p95/p99 latency, and network bytes.
6. Ensure fetch/result mapping/transaction semantics are equivalent.
7. Run warm-ups and multiple iterations; isolate cache effects.
8. Pick the most maintainable option that meets the SLO, not merely the winner of a microbenchmark.

## 31. Native SQL in Multi-Team Systems: Organizing Code for Maintainability

Do not place long SQL directly in controllers:

```java
@GetMapping("/report")
public List<?> report() {
    return em.createNativeQuery(
        "with ... select ... join ... where ... "
    ).getResultList();
}
```

Instead:

```text
Controller
   |
   v
Application service
   |
   v
OrderReportingRepository
   |
   +-- native SQL template
   +-- parameter validation/binding
   +-- DTO result mapping
   +-- SQL error translation
   +-- integration tests
```

A read-model repository might look like:

```java
@Repository
public class OrderReportingRepository {

    @PersistenceContext
    private EntityManager em;

    public List<OrderReportRow> reportPaidOrders() {
        String sql = """
            SELECT
                o.id AS order_id,
                o.order_number AS order_number,
                o.total_amount AS total_amount,
                COUNT(l.id) AS item_count
            FROM purchase_orders o
            LEFT JOIN order_lines l ON l.order_id = o.id
            WHERE o.status = :status
            GROUP BY o.id, o.order_number, o.total_amount
            ORDER BY o.id
            """;

        List<?> raw = em.createNativeQuery(sql)
            .setParameter("status", "PAID")
            .getResultList();

        return raw.stream()
            .map(Object[].class::cast)
            .map(values -> new OrderReportRow(
                ((Number) values[0]).longValue(),
                (String) values[1],
                (BigDecimal) values[2],
                ((Number) values[3]).longValue()
            ))
            .toList();
    }
}
```

**This is illustrative code**, lacking tenant filters, paging, input validation, mapping errors, and full error translation. When using `@SqlResultSetMapping`, mapping logic can be separated to reduce manual casts.

### Where to Place SQL

- Java text blocks in repositories: easy to locate and refactor alongside code, fitting moderate-sized queries.
- Named native queries / JPA metadata: useful when placing mappings next to entities.
- SQL resource files: suitable for long queries, versioned review, or syntax highlighting.
- Database views/materialized views: suitable for read models consumed by multiple places.

Pick one convention to avoid scattering queries across too many places, and ensure migrations/tests can discover every critical native query.

## 32. What Should Native SQL Testing Cover?

With HQL, Hibernate validates entity/attribute names at parse time. With native SQL, the database is usually where query validity is determined. **Integration tests against the target DB are critical.**

### 32.1. Core Scenarios

- Query runs against the latest schema.
- Aliases and data types map accurately to DTOs/entities.
- Does not leak wrong-tenant or soft-deleted rows.
- Nulls, empty results, large numbers, and timestamps are handled properly.
- Sorting/pagination produces deterministic results.
- Count query returns accurate totals after JOINs.

### 32.2. Persistence Context Scenarios

1. Load a managed entity.
2. Run native UPDATE on the same row.
3. Verify the managed state can be stale.
4. Test `refresh`/`clear` or a new transaction.
5. If L2 cache is enabled, test re-reading from another Session.

### 32.3. Transaction and Concurrency Scenarios

- Atomic UPDATE under two competing transactions.
- Optimistic version predicate produces accurate row counts.
- Constraint violations roll back properly.
- Locking statements do not cause uncontrolled deadlocks.
- Retryable failures are not retried inside a broken Session.

### 32.4. SQL Injection Scenarios

Craft inputs containing quotes, wildcards, fake column names, and “special” strings. Verify:

- Scalar values are always bound.
- Dynamic ORDER BY uses an allow-list only.
- Clients cannot choose arbitrary tables/schemas.
- `LIKE` searches handle `%` and `_` according to contract.

### 32.5. Testing Against a Real Database

H2 may not emulate PostgreSQL JSONB, `ON CONFLICT`, locking, or SQL functions identically to production. Use Testcontainers or a test database instance matching the production vendor/version when queries use vendor-specific features.

## 33. Logging and Observing Native Queries

Example Hibernate SQL logging:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Depending on Hibernate version and logging framework, the bind parameter logger may have a different name; check the appropriate configuration.

With native SQL, logs should include:

- Use case/query name.
- Correlation/request ID.
- SQL execution duration.
- Number of rows returned or affected.
- Page/cursor number and **non-sensitive** parameters.
- SQLState/vendor code on failure.

Do not log raw payment details, secrets, session tokens, or personal data in production bind parameter logs.

### StatementInspector

Hibernate has `StatementInspector` to observe SQL before it is sent to JDBC. For queries requiring execution latency measurements, metrics are needed at the JDBC/DataSource/driver or DB layer, because inspecting statement text does not measure full execution/network/hydration time.

### Reading Query Plans

- PostgreSQL provides `EXPLAIN` and `EXPLAIN (ANALYZE, BUFFERS)`.
- Other DBs have their own plan tools.
- `ANALYZE` can **execute** the statement, so be especially careful with DML.
- Watch estimated vs actual rows, scans, joins, sorts, and indexes.

Measure full workloads rather than optimizing SQL based on line count.

## 34. Common Mistakes When Using Native SQL

### Mistake 1: Using Java Property Names as SQL Column Names

```sql
SELECT orderNumber FROM purchase_orders;
```

If the schema uses `order_number`, the SQL above fails. Native SQL uses database names; HQL uses Java property names.

### Mistake 2: Returning Entities from a SELECT Missing Columns

`SELECT id, order_number` and asking Hibernate to construct a full `PurchaseOrder` entity may not satisfy the mapping. For small projections, use DTOs/scalars.

### Mistake 3: `SELECT *` in Multi-Table Join Queries

Duplicate `id`/`status` aliases cause errors or ambiguous mappings. List columns and aliases explicitly.

### Mistake 4: Concatenating Input Directly into SQL

Leads to injection and escaping bugs. Use bound parameters for values and allow-lists for identifiers/sorting.

### Mistake 5: Confusing Entity Results with DTO Results

Entity results participate in the Persistence Context; DTOs/scalars are plain data. The two have different lifecycles and stale-state behavior.

### Mistake 6: Reading an Old Managed Entity After a Native UPDATE

The Persistence Context does not automatically sync all bulk SQL. Use `refresh`/`clear`/a new context when appropriate.

### Mistake 7: Relying on Default Auto-Flush for All Native Queries

Behavior depends on API/flush mode/query spaces. When exact ordering is required, flush/synchronize intentionally and test.

### Mistake 8: Forgetting `@Version` and Callbacks

Native DML does not automatically run optimistic locking/lifecycle callbacks as managed entity updates do. Handle them explicitly if required by the business logic.

### Mistake 9: Forgetting Tenant/Soft-Delete Filters

SQL may access data that HQL mappings normally restrict. This is a serious data-isolation bug.

### Mistake 10: Switching to Native SQL to Fix N+1 Without a Plan

You can still trigger N+1 when mapping entity results that contain lazy associations. Choose DTOs, fetch plans, or batching appropriately.

### Mistake 11: Forgetting Portability and Migrations

Queries are coupled to DB columns/features; schema or dialect changes can cause runtime failures. Integration tests and ownership are essential.

### Mistake 12: Overusing Native Queries to Hold Untestable Business Logic

A long query mixing authorization checks, side effects, state transitions, and reporting can be hard to observe. Separate transactions/business invariants and isolate SQL appropriately.

## 35. Exercise 1: Comparing HQL with Native SQL

Given the `PurchaseOrder` table:

1. Write HQL to find the 20 latest PAID Orders, sorted by `createdAt DESC, id DESC`.
2. Write native SQL for the same result selecting only `id`, `orderNumber`, `totalAmount`.
3. Create an `OrderSummary` DTO.
4. Run against the same data on the target database.
5. Compare generated SQL, row counts, execution plans, hydration time, and maintainability.

### Questions

- Why might an HQL entity query and a native scalar query differ in speed despite identical WHERE clauses?
- If you switch HQL to a DTO projection, is the advantage of native still significant?
- Does a native entity SELECT automatically make the `customer` association eager?

Hint: compare **the same amount of data** for a fair comparison; entity hydration and DTO mapping have different costs.

## 36. Exercise 2: JSONB and Database-Specific Features

On PostgreSQL:

1. Add an `attributes jsonb` column to `orders`.
2. Create Orders with different `shippingMethod` values.
3. Write native SQL filtering JSONB containment with `@>`.
4. Bind the JSON filter as a parameter without concatenating input.
5. Try a GIN index and `EXPLAIN`.
6. Write tests against PostgreSQL, not just H2.
7. Document why native was chosen and whether current HQL features can satisfy it.

### Questions

- What happens if you migrate the database to one that does not support `@>`?
- When filtering JSONB on a large table, which indexes can help?
- Does a short SQL statement guarantee a good execution plan?

## 37. Exercise 3: Stale Persistence Context After Native UPDATE

Scenario:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 101L);

em.createNativeQuery(
    "update purchase_orders set status='PAID' where id=:id"
)
.setParameter("id", 101L)
.executeUpdate();

System.out.println(order.getStatus());
```

Tasks:

1. Observe managed state before and after the native UPDATE.
2. Call `em.refresh(order)` inside an appropriate transaction.
3. Call `em.clear()` and `find` again from `EntityManager`.
4. Dirty a field before the native UPDATE and observe how flush ordering affects the outcome.
5. If `@Version` is present, test concurrency with native SQL.
6. If L2 cache is enabled, check state when reading from a new Session.

Do not run this exercise against a production database; DML operations require a test environment.

## 38. Exercise 4: Upsert / Idempotency

Create an `inventory_reservations` table with a unique `request_key`.

Requirements:

1. Two concurrent requests with the same `request_key` must not create two reservations.
2. Same key with a different payload must be rejected by business logic.
3. Results can be determined when a client retries after a timeout.
4. Reservation and inventory updates must occur within a consistent transaction.
5. Side effects like emitting events require outbox/idempotency where applicable.

Write native SQL `ON CONFLICT`/`RETURNING` for PostgreSQL. Then define how to handle the case where `RETURNING` yields no rows and verify the business key in a new transaction.

## 39. Exercise 5: Ensuring Tenant Isolation

Suppose `orders` has `tenant_id` and `deleted_at`.

1. Write a native query returning an Order report by status.
2. Add tenant and soft-delete conditions to the query.
3. Seed two tenants with identical `order_number` values.
4. With an integration test, verify tenant A never sees tenant B's data.
5. Try a subquery/join to `order_lines`; verify the tenant link.
6. If the DB uses Row-Level Security, test with the actual application DB role.

This kind of test matters more than proving native SQL is a few milliseconds faster.

## 40. Decision Checklist

| Question | If the Answer Is “No” |
|---|---|
| Is there a real need that HQL/Criteria cannot satisfy well? | Keep HQL/Criteria |
| Have actual SQL and query plans been measured? | Measure before optimizing |
| Is database/dialect dependency acceptable? | Find a portable solution |
| Is output clearly defined as entity, scalar, or DTO? | Not ready for production |
| Are values bound and identifiers/sorts allow-listed? | Fix security first |
| Are tenant, soft delete, and authorization enforced? | Block release |
| Are flush, stale Persistence Context, and version handled? | Redesign transaction handling |
| Are L2 cache/query cache accounted for if enabled? | Add verification |
| Are pagination and count accurate and deterministic? | Complete the contract |
| Are there integration tests on a real database? | Insufficient evidence |
| Is there an owner for the query when the schema changes? | Assign maintenance ownership |

## 41. Key Principles to Remember

1. **Native SQL is a supplementary tool, not the default replacement for HQL/Criteria.** It is most useful when there is a clear need for database syntax, query shape, or specialized DML.
2. **HQL/Criteria work with the entity model; native SQL works with the physical schema.** Never confuse Java property names with SQL columns.
3. **Choose the result type intentionally:** scalar/`Object[]`, DTO/`ConstructorResult`, or Hibernate-managed entity. Each choice has different trade-offs.
4. **Bind values with parameters; allow-list column names, sort directions, and dynamic identifiers.** Prepared parameters cannot substitute for SQL identifiers.
5. **Native DML does not automatically sync the first-level cache or full entity lifecycle.** Flush/refresh/clear or use a fresh transaction/context when appropriate.
6. **Do not forget `@Version`, callbacks, and caches when bypassing managed entity updates.** These invariants must be redesigned if SQL executes directly.
7. **Do not assume Hibernate applies every filter, tenant, and soft-delete restriction to native SQL.** Enforce data access boundaries in the statement or database policy.
8. **Database-specific syntax trades off portability.** Isolate SQL, manage schema migrations, and test on the exact DB version.
9. **Native is not automatically faster.** Compare equivalent semantics, data volume, query plans, row counts, latency, and hydration.
10. **Transactions still govern business atomicity.** Native statements, ORM entity changes, retries, and side effects need clear boundaries.
11. **Modern HQL has advanced features.** Do not reach for native just for CTEs, window functions, or bulk updates; check what your current version already supports.
12. **The most important tests are integration tests on a real database**, covering result mapping, concurrency, tenant isolation, and stale Persistence Context behavior.

When choosing between HQL/Criteria and native SQL, prioritize **clear business semantics, data safety, and maintainability**. Native SQL is a powerful option when you genuinely need database-level expression, but the closer you get to the database, the more responsibility the application assumes for mapping, transactions, filters, caching, portability, and test coverage.

### Official References

- [Hibernate ORM User Guide — Native SQL](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#sql)
- [Hibernate ORM User Guide — Native SQL queries](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#sql-native-query)
- [Hibernate ORM User Guide — Flushing](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#flushing)
- [Hibernate ORM User Guide — Fetching](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#fetching)
- [Hibernate ORM Query Language reference](https://docs.jboss.org/hibernate/orm/current/querylanguage/html_single/Hibernate_Query_Language.html)
- [Hibernate ORM Javadocs — NativeQuery](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/query/NativeQuery.html)
- [Jakarta Persistence specification — Native queries and SQL result set mapping](https://jakarta.ee/specifications/persistence/)
- [PostgreSQL documentation — JSON Types](https://www.postgresql.org/docs/current/datatype-json.html)
- [PostgreSQL documentation — INSERT, ON CONFLICT and RETURNING](https://www.postgresql.org/docs/current/sql-insert.html)
- [PostgreSQL documentation — EXPLAIN](https://www.postgresql.org/docs/current/sql-explain.html)
