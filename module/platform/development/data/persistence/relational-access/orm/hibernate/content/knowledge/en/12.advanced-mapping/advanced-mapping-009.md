# Choosing Read-Only Mappings Instead of Forcing Every Data Source into Editable Entities

Not all data an application reads should be mapped as an entity capable of `persist`, mutation, and `remove`. In Hibernate-based systems, some data sources are designed **solely for querying**: database views, multi-table aggregations, reporting tables, legacy feeds, materialized views, or specialized queries powering analytics screens.

Trying to turn every such source into a writable entity usually leads to questions with no good answers: when someone edits total revenue, which order gets updated; does deleting a summary row delete customers or orders; what stable ID does a joined result row have; which table receives a modified computed value?

Hibernate offers multiple ways to represent **read models** without forcing every query result into a write model. Common choices include:

- **DTO/projection**: returning query results directly as data for a use case without placing objects into the persistence context as managed entities.
- **`@Immutable` on an entity**: mapping a table or view with stable identity as an entity whose scalar state Hibernate does not update.
- **`@Subselect` combined with `@Immutable`**: mapping the result of a predefined SQL expression as a read-only entity using Hibernate's specific mechanism.
- **Read-only fields** such as `@Formula` or `@Column(insertable = false, updatable = false)`: when only part of an entity is computed or owned by the database.
- **Session/transaction read-only modes**: optimizing data loading within a unit of work, without replacing mapping immutability policies and database privileges.

The goal is **choosing the mapping level matching the source's capabilities and semantics**. This lesson explains when to use each option, Hibernate 6+/Jakarta Persistence examples, identity limits, lifecycles, data synchronization, performance, and data protection.

## 1. Distinguishing Write Models from Read Models

### 1.1. Write Models Express Business Behavior

Example of a `PurchaseOrder` managed by Hibernate:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private long version;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    protected PurchaseOrder() {}

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Order is not a draft");
        }
        status = OrderStatus.CONFIRMED;
    }
}
```

Here, the object has **identity**, lifecycle, state-transition rules, and meaningful database record mutations. Hibernate tracks the managed entity, checks versions, and emits SQL updates on flush.

### 1.2. Read Models Express Information for a Query

Suppose an admin screen displays:

| Customer | Orders | Total Value | Latest Order |
|---|---:|---:|---|
| Customer A | 12 | 4,500,000 | 2026-10-30 |
| Customer B | 7 | 1,200,000 | 2026-11-02 |

Each row is a **computed result** from customers and orders tables. There is no meaningful `updateCustomerOrderSummary(...)` operation: changing orders from 12 to 13 is not simply updating one column. To change order count, orders must be created or canceled via proper business operations, and total value recalculated from source data.

Thus, the read model can be:

```java
public record CustomerOrderSummary(
    Long customerId,
    String customerName,
    long orderCount,
    BigDecimal lifetimeTotal
) {}
```

`CustomerOrderSummary` is pure result data. It needs no `@Entity`, `@Id`, setters, or dirty checking.

### 1.3. Design Principle

```mermaid
flowchart TD
    A["Data source or use case"] --> B{"Has stable record and<br/>clear write behavior?"}
    B -- "Yes" --> C["Writable entity<br/>+ domain methods"]
    B -- "No / read-only" --> D{"Need Hibernate to manage identity<br/>and reuse result mapping?"}
    D -- "No" --> E["DTO / projection"]
    D -- "Yes" --> F{"Readable DB view/table<br/>with stable key?"}
    F -- "Yes" --> G["@Entity + @Immutable<br/>mapped to view/table"]
    F -- "No, but static SQL<br/>with stable identity exists" --> H["@Subselect + @Immutable"]
    F -- "No stable identity" --> E
```

The diagram is a guide, not a rigid rule. An aggregated result with stable identity is still often better served by a DTO if used on only one screen. Conversely, a database view queried in many places may warrant mapping as an immutable entity.

## 2. Why "Every Source Is a Writable Entity" Is a Dangerous Assumption

### 2.1. No Clear Write Target

A view row produced by:

```sql
SELECT
    c.id AS customer_id,
    COUNT(o.id) AS order_count,
    COALESCE(SUM(o.total_amount), 0) AS lifetime_total
FROM customers c
LEFT JOIN purchase_orders o ON o.customer_id = c.id
GROUP BY c.id;
```

has no valid business operation `UPDATE order_count = 15`. The aggregated value comes from many `purchase_orders` rows. Hibernate cannot deduce which three orders to add or delete to achieve that total.

### 2.2. Result Row Identity May Be Unstable

A Hibernate entity is identified by **entity type + identifier** in the persistence context. In join/aggregation queries, one row may not correspond to a single base-table primary key:

- One-to-many joins repeat the parent's ID across multiple rows.
- Multi-column grouping may require a **composite key** rather than a single ID.
- `ROW_NUMBER() OVER (...)` changes numbers as data or sorting shifts, so it is not durable identity.
- Data merged across systems can have overlapping IDs from different namespaces.

Forcing a non-unique field into `@Id` causes Hibernate to treat distinct rows as **the same entity**, returning surprising data when reusing managed instances.

### 2.3. Dirty Checking Creates Unwanted Write Semantics

A managed writable entity is checked for changes on flush. If a developer calls a setter on an object representing a view, Hibernate may try emitting a SQL `UPDATE` against a non-updatable view/table. The error may surface only at transaction end, far from where the code mutated the object.

### 2.4. Sharing One Object Does Not Mean Underlying Data Updates Instantly

Even for mapped read-only entities, Hibernate still maintains a **first-level cache** in the persistence context. Re-reading an already-managed ID does not guarantee a fresh SQL query. Views recompute on the DB per query, while the managed entity in the Session may still retain an old snapshot.

### 2.5. Deletes or Cascades Carry Hazardous Semantics

An aggregated row does not necessarily own an independent lifecycle. Calling `remove` on a view-mapped entity or misconfiguring cascades can emit invalid SQL or cause unintended deletions. Never expose full CRUD methods for a read-only source.

## 3. Levels of "Read-Only" Are Not Interchangeable

| Technique | Applies To | Primary Effect Achieved | Does Not Automatically Guarantee |
|---|---|---|---|
| DTO/projection | Single query's results | Not a managed entity; no dirty checking for DTO | No automatic authorization or query optimization |
| Hibernate `@Immutable` on entity | An entity type | Hibernate skips tracking scalar state updates like writable entities | Does not forbid `DELETE`, native SQL, or external DB writers |
| `@Subselect` + `@Immutable` | Read model from a SQL expression | Maps query results as a read-only entity | Does not provide unique IDs or guarantee fresh data |
| `@Column(updatable=false, insertable=false)` | One attribute | Hibernate omits that column from mapping DML | Entity and other columns may still be writable |
| `@Formula` | Computed property | Value derived by SQL expression on load | Not a standalone result table with its own lifecycle |
| `Session.setReadOnly(entity, true)` | One managed entity in Session | Reduces dirty checking/updates for managed properties in read-only mode | Does not change the entity mapping system-wide |
| `@Transactional(readOnly=true)` | Spring transaction boundary | Read hints and optimizations depending on transaction manager/ORM | Not an absolute write barrier on every DB |

Options can be combined, provided you state accurately **what is prevented at which layer**. A Java immutability annotation does not replace a database user restricted to `SELECT`.

## 4. Option One: DTO or Projection for Display-Only Data

This is usually the simplest option when a use case only needs selected columns across tables.

### 4.1. DTO Projection with JPQL Constructor Expression

Suppose `Customer` has `id`, `name` and `PurchaseOrder` has `customer`, `totalAmount`. A DTO class:

```java
package com.example.readmodel;

import java.math.BigDecimal;

public record CustomerOrderSummary(
        Long customerId,
        String customerName,
        Long orderCount,
        BigDecimal lifetimeTotal) {}
```

JPQL query:

```java
List<CustomerOrderSummary> summaries =
    entityManager.createQuery(
        """
        select new com.example.readmodel.CustomerOrderSummary(
            c.id,
            c.name,
            count(o.id),
            coalesce(sum(o.totalAmount), :zero)
        )
        from Customer c
        left join c.orders o
        group by c.id, c.name
        order by c.name
        """,
        CustomerOrderSummary.class
    )
    .setParameter("zero", BigDecimal.ZERO)
    .getResultList();
```

`CustomerOrderSummary` is a **Java record** with no `@Entity` or `@Id`. Hibernate populates results via the constructor expression; the application service can return DTOs from an API without risking controllers mutating managed entities.

Technical details of this example:

- `count(o.id)` in JPQL returns `Long`.
- `sum(o.totalAmount)` on a `BigDecimal` property generally returns `BigDecimal` per JPQL aggregate type rules.
- `coalesce` handles customers with no orders. The `:zero` parameter is bound to preserve the expected type.
- The `c.orders` association must exist in the model. If no collection mapping exists, write another query based on existing entities or native SQL.
- Constructor expressions require class name and constructor signature to match query return types.

DTOs/projections excel when:

1. A screen needs only a few columns from large entities.
2. Results involve group-by, aggregates, complex joins, or lack a distinct identity.
3. Flexible pagination, sorting, and filtering per request are needed.
4. Data comes from external APIs or multiple sources unsuitable for a single managed entity.
5. You want to avoid holding thousands of managed entities in the persistence context just to render a response.

### 4.2. Native SQL and DTOs

Reports using window functions, CTEs, or vendor-specific syntax may fit native SQL better. Map via `Tuple`, `Object[]`, `@SqlResultSetMapping`/`@ConstructorResult`, or framework projection support, then convert into an explicit DTO.

Conceptual example:

```java
@SuppressWarnings("unchecked")
List<Object[]> rows = entityManager.createNativeQuery(
    """
    select c.id, count(o.id)
    from customers c
    left join purchase_orders o on o.customer_id = c.id
    group by c.id
    """
).getResultList();

List<CustomerCount> result = rows.stream()
    .map(row -> new CustomerCount(
        ((Number) row[0]).longValue(),
        ((Number) row[1]).longValue()
    ))
    .toList();
```

```java
public record CustomerCount(
    long customerId,
    long orderCount
) {}
```

Handle JDBC driver type conversions carefully for actual SQL types—especially timestamps, decimals, and nullable fields. Native SQL does not prevent injection if built by concatenating user strings; always bind parameters and allowlist dynamic SQL parts like sort column names.

### 4.3. A DTO Is Not an "Unannotated Entity"

Never instantiate a DTO and pass it to `entityManager.persist` or `find`. DTOs have no persistence identity or lifecycle. When business updates are needed, APIs accept a **command** or request DTO, and the service loads the writable entity by ID and calls a domain method.

For example:

```java
@Transactional
public void confirmOrder(Long orderId) {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, orderId);

    if (order == null) {
        throw new NoSuchElementException("Order not found");
    }

    order.confirm();
}
```

List reads can use DTOs while order confirmation uses the writable entity. There is no requirement that both flows share one Java model.

## 5. Option Two: Mapping a Database View as an `@Immutable` Entity

Database views are useful when an aggregated query is reused in many places or when SQL read models are managed centrally in the DB.

### 5.1. PostgreSQL View Example Aggregating by Customer

Suppose tables `customers(id, name)` and `purchase_orders(id, customer_id, total_amount, created_at)` exist. Create the view:

```sql
CREATE VIEW v_customer_order_metrics AS
SELECT
    c.id AS customer_id,
    c.name AS customer_name,
    COUNT(o.id) AS order_count,
    COALESCE(SUM(o.total_amount), 0) AS lifetime_total,
    MAX(o.created_at) AS latest_order_at
FROM customers c
LEFT JOIN purchase_orders o
    ON o.customer_id = c.id
GROUP BY c.id, c.name;
```

Each customer produces one row thanks to `GROUP BY c.id, c.name`. Because `customers.id` is a primary key, `customer_id` serves as a **stable identity** for view rows. `order_count` and `lifetime_total` are computed values with no direct update semantics.

The view itself is created by migrations or DBAs rather than letting Hibernate guess an aggregated query from an entity.

### 5.2. Read-Only Hibernate Entity Mapped to the View

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.Instant;
import org.hibernate.annotations.Immutable;

@Entity
@Immutable
@Table(name = "v_customer_order_metrics")
public class CustomerOrderMetrics {

    @Id
    @Column(name = "customer_id")
    private Long customerId;

    @Column(name = "customer_name")
    private String customerName;

    @Column(name = "order_count")
    private Long orderCount;

    @Column(name = "lifetime_total",
            precision = 19, scale = 2)
    private BigDecimal lifetimeTotal;

    @Column(name = "latest_order_at")
    private Instant latestOrderAt;

    protected CustomerOrderMetrics() {}

    public Long getCustomerId() { return customerId; }
    public String getCustomerName() { return customerName; }
    public Long getOrderCount() { return orderCount; }
    public BigDecimal getLifetimeTotal() { return lifetimeTotal; }
    public Instant getLatestOrderAt() { return latestOrderAt; }
}
```

Here:

- `@Entity` tells Hibernate this is a **managed entity type** queryable via JPQL/HQL with identity in the persistence context.
- `@Table(name = "...")` directs Hibernate to the **view** of that name. JPA mappings do not distinguish views from ordinary tables by default.
- `@Id` is required so Hibernate identifies each entity row; the key must be **unique, non-null, and stable** in view results.
- `@Immutable` is a **Hibernate-specific** annotation. For immutable entities, scalar edits on managed instances are not dirty-checked/updated like ordinary writable entities.
- Omitting public setters clarifies the object is read-only. That is an API convention; `@Immutable` declares the Hibernate entity-level policy.

Application query:

```java
List<CustomerOrderMetrics> metrics =
    entityManager.createQuery(
        """
        select m
        from CustomerOrderMetrics m
        where m.orderCount >= :minimum
        order by m.lifetimeTotal desc, m.customerId
        """,
        CustomerOrderMetrics.class
    )
    .setParameter("minimum", 5L)
    .setMaxResults(20)
    .getResultList();
```

Reading by `customerId` can also use `find(CustomerOrderMetrics.class, id)` since it is an entity type. However, if the same ID already exists in the persistence context, `find` can return the cached instance without re-querying the view.

### 5.3. What Does `@Immutable` Guarantee and What Does It Not?

**Helpful:**

- Entity state is treated by Hibernate as immutable with respect to scalar dirty-checking updates.
- Hibernate can avoid storing unnecessary snapshots and comparing dirty state for immutable entities.
- The API signals "this is a read model," discouraging expectations that calling setters and flushing updates the view.
- Enables using JPQL, query APIs, identity mapping, and Hibernate entity utilities.

**Important limits:**

- `@Immutable` **is not a DB authorization mechanism**. SQL from other tools, native SQL, or privileged users can still alter source tables.
- `@Immutable` does not block every operation like `entityManager.remove`. If code calls remove, the ORM can still emit DML; depending on DB view/privileges, it will fail or cause unintended effects.
- A view may still be updatable by the database under the engine's updatable-view rules. `@Immutable` does not change that in the DB.
- It does not stop Spring/controllers from calling a Java method that mutates fields in RAM; it only keeps Hibernate from treating that as a normal update.
- It does not guarantee fresh data when another session updates base tables or when the view is already loaded in the persistence context.

If the requirement is that **no one may write to the read-model source**, enforce proper database privileges, such as granting `SELECT` without `INSERT/UPDATE/DELETE` to the read connection user. Also separate read/write paths and avoid exposing broad CRUD repositories for this type.

### 5.4. Views in Schema Management

Because `v_customer_order_metrics` is a view, use migrations to create/replace the view in proper sequence after its source tables. Never let `hibernate.hbm2ddl.auto=update` or auto-DDL in production dictate read-model structure.

`ddl-auto=validate` can help verify mappings, though how drivers/Dialects report view metadata varies. If validation fails to recognize a view as a valid table, adapt your verification process for the DBMS rather than compromising the view schema just to satisfy auto-DDL.

Renaming a view column changes the **contract between the DB and Hibernate entity**. Plan compatible migrations and application rollouts.

## 6. Option Three: `@Subselect` for Fixed-SQL Read Models

Hibernate provides `org.hibernate.annotations.Subselect` to represent an entity backed by a predefined SQL `SELECT` query without requiring a physical view in the schema.

### 6.1. `@Subselect` + `@Immutable` Example

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import java.math.BigDecimal;
import org.hibernate.annotations.Immutable;
import org.hibernate.annotations.Subselect;
import org.hibernate.annotations.Synchronize;

@Entity
@Immutable
@Subselect("""
    select
        c.id as customer_id,
        c.name as customer_name,
        count(o.id) as order_count,
        coalesce(sum(o.total_amount), 0) as lifetime_total
    from customers c
    left join purchase_orders o
        on o.customer_id = c.id
    group by c.id, c.name
    """)
@Synchronize({"customers", "purchase_orders"})
public class CustomerOrderMetricsQuery {

    @Id
    @Column(name = "customer_id")
    private Long customerId;

    @Column(name = "customer_name")
    private String customerName;

    @Column(name = "order_count")
    private Long orderCount;

    @Column(name = "lifetime_total")
    private BigDecimal lifetimeTotal;

    protected CustomerOrderMetricsQuery() {}

    public Long getCustomerId() { return customerId; }
    public Long getOrderCount() { return orderCount; }
    public BigDecimal getLifetimeTotal() { return lifetimeTotal; }
}
```

`@Subselect` mappings are **Hibernate-specific**; the SQL in the annotation is **native SQL**, not JPQL. Examples use common SQL/PostgreSQL syntax and must be checked against your target DB dialect.

Querying:

```java
List<CustomerOrderMetricsQuery> rows =
    entityManager.createQuery(
        """
        select m from CustomerOrderMetricsQuery m
        where m.orderCount > :minimum
        order by m.customerId
        """,
        CustomerOrderMetricsQuery.class
    )
    .setParameter("minimum", 10L)
    .getResultList();
```

Hibernate uses the SQL in `@Subselect` as the row source when querying that entity. Because it is a read model, `@Immutable` is declared explicitly so there is no expectation of updating aggregated SQL results.

### 6.2. What Problem Does `@Synchronize` Solve?

Suppose within the same transaction:

```java
entityManager.persist(newPurchaseOrder);

// Then query CustomerOrderMetricsQuery.
```

Hibernate might not have sent `INSERT` yet, deferring until flush. If `@Subselect` is an opaque SQL string and Hibernate does not know which tables it depends on, the application risks reading stale totals before pending changes synchronize.

`@Synchronize({"customers", "purchase_orders"})` declares the underlying tables so Hibernate knows when to **auto-flush pending changes** prior to executing the query per flush mode.

**`@Synchronize` does not guarantee fresh data.** It does not:

- Automatically reload `CustomerOrderMetricsQuery` instances already managed in the same persistence context.
- Detect changes from other transactions outside database isolation rules.
- Turn a materialized view into an instantly updated view.
- Prevent `READ COMMITTED`/snapshot isolation or caches from showing unexpected snapshots.
- Replace `entityManager.flush()` when native SQL or custom flush modes require explicit synchronization.

When both `@Subselect` and source tables are mapped as entities in the same Session, Hibernate warns about **data aliasing**: identical database state can be represented by multiple independent entity objects holding diverging states. To read updated values of a read model already in the persistence context, consider `refresh`/`clear` or opening a suitable read transaction after flush.

### 6.3. When Does `@Subselect` Fit?

Use when:

- You have a fairly stable, fixed SQL query whose results have a unique identifier key.
- You want to reuse the read model as a Hibernate entity without managing a separate database view.
- The query depends on underlying tables that the ORM needs to know about for auto-flush.
- You accept dependency on Hibernate APIs and a specific SQL dialect.

Unsuitable when:

- Query structure changes heavily per request.
- Rows have no single stable unique identity.
- Data comes from HTTP APIs, search indexes, or multiple databases unexpressible in one SQL query.
- You need a DBA-managed view/materialized view, distinct DB privileges, or sharing across non-Hibernate apps.
- You need dynamic SQL parameters **inside the `@Subselect` declaration itself**. Annotation SQL is static mapping metadata, not a place to concatenate user input.

For dynamic reporting, DTOs/projections from JPQL or native queries are more direct and controllable.

## 7. `@Formula` Reads a Derived Value Without Making the Whole Entity Immutable

Sometimes an entity remains writable while one field must be computed by the database. Hibernate supports `@Formula` for a SQL expression evaluated when loading the entity.

For example:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.Formula;

@Entity
@Table(name = "products")
public class Product {
    @Id
    private Long id;

    @Column(name = "unit_price", nullable = false)
    private BigDecimal unitPrice;

    @Column(name = "quantity_on_hand", nullable = false)
    private int quantityOnHand;

    @Formula("unit_price * quantity_on_hand")
    private BigDecimal inventoryValue;

    protected Product() {}

    public BigDecimal getInventoryValue() {
        return inventoryValue;
    }

    public void adjustStock(int newQuantity) {
        if (newQuantity < 0) {
            throw new IllegalArgumentException("Negative quantity");
        }
        quantityOnHand = newQuantity;
    }
}
```

`Product` stays editable; `inventoryValue` alone is populated from a SQL expression rather than a column the application `INSERT`s/`UPDATE`s.

Notes:

- `@Formula` is Hibernate-specific; expressions must be valid in your Dialect.
- The value is read at entity load time. If you modify `quantityOnHand` in Java and read the getter **before reloading**, `inventoryValue` does not recompute like a Java computed getter.
- Complex formulas or correlated subqueries can make SELECTs expensive; inspect SQL and execution plans.
- Do not use `@Formula` to force multi-table reports into a bloated entity when a DTO or view fits better.

If the calculation belongs purely in Java and does not need SQL querying, a plain computed getter is simpler; for DB-managed computed columns, generated-property mappings have their own semantics.

## 8. `@Column(insertable=false, updatable=false)` Is Not a Read-Only Entity

Example of a writable entity with a DB-assigned `created_at` column:

```java
@Entity
@Table(name = "invoices")
class Invoice {
    @Id
    private Long id;

    @Column(name = "status")
    private String status;

    @Column(
        name = "created_at",
        insertable = false,
        updatable = false
    )
    private Instant createdAt;
}
```

Hibernate excludes `created_at` from mapped writes, yet **can still update `status`**. Nor does `createdAt` refresh itself after insert merely because `insertable/updatable` are false.

If the database truly generates the value and the application needs it immediately after writes, use Hibernate `@Generated` with matching events or explicit `flush`/`refresh`. That is a single-field readback concern, distinct from deciding an entire model is read-only.

### 8.1. Apply `@Immutable` at the Proper Scope

Hibernate supports `@Immutable` on entities and several other mappings, but semantics depend on target scope:

- On an **entity**: scalar entity state is not updated like a writable entity.
- On a **basic attribute**: marks that property as excluded from mutable dirty checking.
- On a **persistent collection**: modifying an immutable-mapped collection can throw an exception on flush; do not generalize entity-level behavior to collections.

When only one column is DB-managed, apply metadata at that field's scope; do not mark the whole entity immutable if other fields must remain updatable.

## 9. Read-Only Sessions and `@Transactional(readOnly=true)`

### 9.1. Hibernate `Session#setReadOnly`

Hibernate allows marking a managed entity read-only for the scope of a Session:

```java
Session session = entityManager.unwrap(Session.class);

Customer customer = session.find(Customer.class, customerId);
session.setReadOnly(customer, true);
```

For an entity marked read-only, Hibernate can skip tracking scalar/simple field changes and avoid generating UPDATEs for them. This is a **per-instance Session choice**, not a mapping change for the entire type.

Similarly, Hibernate queries can load results in read-only mode via the Hibernate API:

```java
Session session = entityManager.unwrap(Session.class);

List<Customer> customers = session.createQuery(
        "from Customer c where c.active = true",
        Customer.class
    )
    .setReadOnly(true)
    .getResultList();
```

If an entity was already in the persistence context before running the query, note that a read-only query **does not by default switch the read-only flag of the existing instance**. Nor is this mode an absolute barrier for every collection, cascade, or lifecycle action; for system-wide read-only enforcement, use proper mappings and DB permissions.

### 9.2. Spring's `@Transactional(readOnly=true)`

```java
@Transactional(readOnly = true)
public List<CustomerOrderSummary> report() {
    return reportRepository.fetchSummaries();
}
```

`readOnly=true` on a Spring transaction is an **optimization hint/option**. Depending on transaction manager, Hibernate integration, JDBC driver, and DBMS, it may adjust flush mode or connection/transaction settings. Do not treat it as a guarantee that `persist`, `merge`, bulk updates, or native SQL will be blocked in every environment.

When write prevention must be enforced by policy:

- Grant the read DB account only `SELECT` on needed objects.
- Use DB-level read-only transactions when appropriate and engine-supported.
- Separate read-model repositories/services from command/write paths.
- Enforce write authorization at business and infrastructure layers.

**Do not substitute `@Transactional(readOnly=true)` for `@Immutable` or vice versa:** one scopes a transaction, while the other defines how the ORM manages an entity type.

## 10. Read-Only Entity Identity: A Hard-to-Skip Requirement

`@Immutable` or `@Subselect` **does not remove the requirement that an entity have an `@Id`**. Hibernate still needs a key to manage the identity map, lazy references, and persistence context consistency.

### 10.1. Keys Should Represent Exactly One Logical Row

For a customer-level summary view, `customer_id` works as a key because each customer has one row. For statistics by **customer + month**, `customer_id` alone is no longer unique.

```text
customer_id | month    | order_count
------------+----------+------------
15          | 2026-09  | 3
15          | 2026-10  | 5
15          | 2026-11  | 4
```

Mapping `@Id customerId` treats all three rows as the same `type+ID` identity in a Session. You need a proper composite key, such as `(customer_id, month)` via `@EmbeddedId` or `@IdClass`:

```java
@Embeddable
public class CustomerMonthKey implements Serializable {
    @Column(name = "customer_id")
    private Long customerId;

    @Column(name = "report_month")
    private YearMonth reportMonth;

    protected CustomerMonthKey() {}

    // equals/hashCode and proper YearMonth mapping
    // are mandatory per the composite ID contract.
}
```

`YearMonth` in that snippet needs a valid converter/JDBC mapping for the SQL column type; a simpler design stores `report_month` as `LocalDate` representing the first day of the month. Never assume `YearMonth` maps identically to the same SQL type across all Dialects.

Example using first-of-month `LocalDate` as key:

```java
@Embeddable
public class CustomerMonthKey implements Serializable {

    @Column(name = "customer_id", nullable = false)
    private Long customerId;

    @Column(name = "month_start", nullable = false)
    private LocalDate monthStart;

    protected CustomerMonthKey() {}

    public CustomerMonthKey(Long customerId, LocalDate monthStart) {
        this.customerId = customerId;
        this.monthStart = monthStart;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof CustomerMonthKey key)) return false;
        return Objects.equals(customerId, key.customerId)
            && Objects.equals(monthStart, key.monthStart);
    }

    @Override
    public int hashCode() {
        return Objects.hash(customerId, monthStart);
    }
}

@Entity
@Immutable
@Table(name = "v_customer_month_stats")
public class CustomerMonthStats {

    @EmbeddedId
    private CustomerMonthKey id;

    @Column(name = "order_count")
    private Long orderCount;

    protected CustomerMonthStats() {}
}
```

Real code needs the corresponding imports, and the view schema must return exact non-null, unique `(customer_id, month_start, order_count)` columns.

### 10.2. `ROW_NUMBER()` Is Not an Entity Key by Default

A query:

```sql
SELECT ROW_NUMBER() OVER (ORDER BY total_amount DESC) AS id,
       customer_id, total_amount
FROM some_report;
```

can assign `id=1` to a customer today and `id=2` after unrelated data changes. Inside a persistence context holding `id=1`, Hibernate could associate two different logical rows across reads. Use row numbers only for **display numbering**, never as durable entity identity.

If results lack a stable natural or composite key, **choose a DTO**. Never invent fake IDs just to satisfy Hibernate validation.

### 10.3. Having `@Id` Does Not Imply Writable Data

A read-only entity still carries an ID for read-state management. An ID does not grant CRUD semantics or imply an independent write lifecycle.

## 11. Freshness: The View Changes While Managed Entities Stay Stale

Suppose within the same transaction:

```java
CustomerOrderMetrics metrics =
    entityManager.find(CustomerOrderMetrics.class, customerId);

// At some point, a new order is persisted.
purchaseOrderRepository.save(order);

// Reusing the metrics object:
long orderCount = metrics.getOrderCount();
```

Even though the database view computes fresh totals on query, `metrics` can still hold old values from when it was loaded. Hibernate is not an event subscription system pushed from every view; the Session's identity map does not auto-refresh loaded objects.

If you need updated values **within the same transaction**, consider:

```java
entityManager.flush();         // Send appropriate pending DML.
entityManager.refresh(metrics); // Reload row from mapped source.
```

Notes:

- `refresh` requires the entity to still be managed; it issues a SELECT and remains subject to transaction isolation.
- `flush` sends **all pending changes** in the persistence context, not just the newly saved order.
- If `metrics` maps an unrefreshed materialized view, `EntityManager.refresh` does not execute `REFRESH MATERIALIZED VIEW`.
- If data was written by another transaction, isolation levels may hide new commits from the current transaction.
- With second-level or query caching enabled, plan invalidation, TTL, or eviction; `@Immutable` does not guarantee freshness.

Another option for independent reporting queries is completing the write transaction, starting a new read transaction at the required consistency level, and querying a DTO directly.

### 11.1. Materialized Views Have a Different Lifecycle from Regular Views

Standard database views run their query against base tables when read. **Materialized views** persist precomputed results and only update according to database refresh mechanisms. Thus:

```text
New order commits
       ↓
purchase_orders table is fresh
       ↓
Materialized view may still be stale
       ↓
Job/command refreshes materialized view
       ↓
Read model reflects new data
```

This lag can be intentional to cut reporting load. Applications should document acceptable staleness, refresh schedules, refresh error handling, and "last updated" timestamps for users.

`@Immutable` on an entity mapping a materialized view only governs Hibernate's read/write behavior for that entity; it **does not refresh the materialization**.

## 12. Performance Optimization: Read-Only Does Not Automatically Make Queries Fast

Read-only mappings can shave off some dirty-checking overhead, yet overall performance depends on query structure and data volume.

### 12.1. Immutable Entities Still Incur Persistence Context Costs

With `@Entity`, Hibernate still tracks identity, objects, and metadata. A report returning hundreds of thousands of records can pressure memory if loaded as managed entities into a long-lived Session.

DTOs/projections usually fit screens needing a few columns, streaming exports, or single-pass read pipelines better. At high volume, consider pagination, streaming, short Session lifetimes, and batch processing.

### 12.2. Views/Subselects Can Execute Very Expensive SQL

Views do not automatically cache results. A group-by view over tens of millions of orders can perform heavy scans/aggregations on every query. `@Subselect` can also form large subqueries when the ORM wraps outer `WHERE`/`ORDER BY`/pagination clauses.

Measure:

- Execution plans on the target DB.
- Indexes on join keys, filter columns, and sort columns.
- Rows scanned versus rows returned.
- Stable pagination and ordering.
- Whether the database pushes filters down into the view/subquery.
- Refresh overhead when using materialized views.

Choosing read-only addresses **model semantics**, while indexes, aggregation strategies, and pagination address **performance**.

### 12.3. Entity Associations on Views Can Cause N+1

An immutable entity can still declare associations. Looping over lazy associations across 100 read-model rows can cause Hibernate to emit many SELECTs. Never treat `@Immutable` as protection against N+1.

For simple report screens, projecting needed fields directly eliminates association traversal and fits better than entity graphs with multiple relationships.

### 12.4. Read-Model Caching Needs Explicit Refresh Policies

When base tables change frequently while views/models are cached for long periods, results become stale. If using second-level or query caches, define invalidation mechanisms and acceptable staleness windows—especially when updates arrive via native SQL, external services, or out-of-ORM materialized view refreshes.

## 13. Data Authorization and Multi-Layer Read-Only Enforcement

Read-only mappings do not mean every user may view every row. Reporting queries often need filtering by `tenant_id`, owner, department, or permission scope.

### 13.1. Do Not Hardcode Arbitrary Tenant Assumptions into Static SQL

For example, a fixed `@Subselect`:

```java
@Subselect("""
    select customer_id, count(*) as order_count
    from purchase_orders
    group by customer_id
    """)
```

can leak or collide data if customer IDs overlap or rows span tenants. When data is multi-tenant, design logical keys/mappings carefully and enforce tenant filtering **reliably on every access path**.

A DTO query easily enforces per-request authorization filters:

```java
List<CustomerOrderSummary> result =
    entityManager.createQuery(
        """
        select new com.example.readmodel.CustomerOrderSummary(
            c.id,
            c.name,
            count(o.id),
            coalesce(sum(o.totalAmount), :zero)
        )
        from Customer c
        left join c.orders o
        where c.tenantId = :tenantId
        group by c.id, c.name
        """,
        CustomerOrderSummary.class
    )
    .setParameter("zero", BigDecimal.ZERO)
    .setParameter("tenantId", authenticatedTenantId)
    .getResultList();
```

`authenticatedTenantId` must come from a trusted security context, never directly from unverified URL/request input. If your DB supports row-level security, it can reinforce protection across access paths, provided DB session/identity configuration is properly handled.

### 13.2. Dedicated Database Read Privileges

If a service performs only reporting, run it with a DB account granted only `SELECT` on allowed views/tables. This enforces protection even if code accidentally attempts a native update.

Depending on the database, views may execute under owner/definer/invoker privileges with vendor-specific security rules. Verify vendor policies, especially on views exposing sensitive or multi-tenant data.

### 13.3. Do Not Expose CRUD APIs Just Because `@Entity` Exists

A Spring Data `JpaRepository<CustomerOrderMetrics, Long>` inherits methods like `save` and `delete`, even when the object is marked immutable. That creates misleading APIs. For read-model repositories, consider:

- An interface containing only required query methods.
- A dedicated read repository using `EntityManager`, `JdbcClient`, Spring Data projections, or native SQL.
- Never passing read-only entities to controllers with setters or update endpoints.
- Exposing command services solely for operations that genuinely mutate source tables.

In Spring Data JPA, you can extend `Repository<T, ID>` and declare only read methods rather than inheriting all of `JpaRepository`. That is an API-organization choice, not a DB authorization mechanism.

## 14. Lightweight CQRS vs. Complex CQRS Architectures

Separating a behavioral `PurchaseOrder` (with confirm/cancel) from a reporting `CustomerOrderSummary` already introduces **read/write model separation** at the code level. Doing so does not force adopting event sourcing, message brokers, or separate databases.

```mermaid
flowchart TD
    A["HTTP / application API"] --> B{"Use case type"}
    B -- "Command: confirm order" --> C["Order application service"]
    C --> D["Writable PurchaseOrder entity"]
    D --> E[("Business tables")]
    B -- "Query: customer stats" --> F["Read query service"]
    F --> G["DTO / immutable view / @Subselect"]
    E --> G
```

Simply pick the **model suited to each responsibility**. For small systems, both can share one database and transaction manager. As reporting scales, you can increase separation with materialized views, read replicas, warehouses, or search engines—none of which should ever be forced into writable JPA entities without clear write semantics.

## 15. Cases Where Read-Only Entities Are Not the Right Fit

Not every "display-only" case calls for `@Immutable`. Other choices often fit better:

| Scenario | Usually Suitable Choice | Reason |
|---|---|---|
| A GET returning five fields from three tables | JPQL constructor DTO | No identity map or entity metadata needed |
| Dynamic group-by report with user filters | DTO/native query | SQL/query parameters vary per use case |
| Join results with duplicate IDs or no stable key | DTO | Does not satisfy entity identity contract |
| Database view with one stable row per customer | `@Entity + @Immutable` | Mapping and JPQL can be reused cleanly |
| Fixed SQL aggregation without creating a DB view | `@Subselect + @Immutable` | Dedicated Hibernate read entity |
| Single database-computed column | `@Formula` or generated property | Rest of entity remains writable |
| Turning off dirty checking for a read job | Read-only session or transaction hint | No need to change global entity mapping |
| Data from REST API / Elasticsearch | Plain DTO/read model | Cannot naturally participate in DB JDBC transactions |
| Business aggregate executing write behaviors | Writable entity + domain methods | Clear identity and update semantics |

### 15.1. Do Not Use `@Immutable` to Hide Missing Update Methods

If an object genuinely has a write lifecycle yet code updates it improperly, adding `@Immutable` simply makes Hibernate **ignore changes** instead of fixing the bug. Fix domain methods, transactions, and mappings properly.

### 15.2. Do Not Use DTOs When Real Entity Tracking Is Needed

When a use case needs dirty checking, versioning, cascades, and managed relationships within a transaction, DTOs do not supply those capabilities. Load the appropriate entity via a repository/entity manager and execute business logic there.

## 16. Practical Scenarios: History Tables, Reporting Views, and Legacy Sources

### 16.1. Immutable History Tables

An `audit_events` table populated by a separate audit mechanism and only queried by the app. `@Immutable` fits well if each event has a stable ID and Hibernate reads it.

Still, `@Immutable` does not shield the audit trail from non-Hibernate SQL edits/deletes. Preserving historical integrity requires combining DB permissions, storage constraints, retention policies, or independent audit systems per requirements.

### 16.2. Revenue Summary Database Views

A view keyed uniquely by `customer_id` shared across screens maps neatly via `@Immutable`. When reporting branches across months, regions, employees, and dozens of dynamic filters, DTO queries or dedicated reporting models optimize far better than mapping hundreds of view variants as hundreds of entities.

### 16.3. Materialized Views Powering Dashboards

Use read-only entities or DTOs to read materialized data, while explicitly designing refresh frequency, latency, and freshness indicators. If a dashboard says "revenue as of 10:00," lagging data can be valid under the business contract; Hibernate does not govern that policy.

### 16.4. Read-Only Legacy Tables

If your app does not own the schema and lacks write rights, mapping as `@Immutable` with a valid `@Id` allows reusing JPQL. If the legacy table lacks stable keys or contains dirty data violating JPA identity assumptions, native queries returning DTOs are safer and clearer.

### 16.5. Search Indexes or External Service Responses

Elasticsearch or HTTP APIs do not participate in Hibernate's persistence context or JDBC transactions like database tables. Never invent "fake entities" just because responses have an `id` field. Use DTOs/read models and manage freshness, retries, and source authorization explicitly.

## 17. Common Pitfalls and How to Spot Them

### "The view only allows SELECT, yet Hibernate tries to UPDATE"

The entity may be missing `@Immutable`, or code modified a managed object and dirty checking emitted DML. Confirm this is truly a read model; switch to a DTO or `@Immutable`, and remove misleading public CRUD methods rather than swallowing flush exceptions.

### "Even with `@Immutable`, calling remove still emits SQL"

`@Immutable` focuses on skipping entity state updates; it is **not an absolute delete blocker**. To block DML, restrict APIs, DB privileges, and service workflows.

### "`@Subselect` isn't missing tables, yet the query still misses fresh data"

`@Synchronize` informs Hibernate of base tables for auto-flush; it does not refresh already-loaded managed read entities or bypass transaction isolation. Check Session state, flush, refresh/clear, materialized views, and caches.

### "Two report rows return the same object or identical data"

Check whether `@Id` is genuinely unique per **result row**. If grouping by customer + month while `@Id` is only customer, Hibernate merges rows under one identity. Use a valid composite ID or a DTO.

### "Report query returns 100 rows yet SQL is extremely slow"

Read-only does not automatically lower JOIN/GROUP BY costs. Inspect execution plans, indexes, predicates, ordering, and scanned row counts. You may need pre-aggregation, materialized views, or a data warehouse.

### "`@Transactional(readOnly=true)` is set, yet data was still written"

It is an integration-dependent hint, not universal enforcement. Verify transaction manager/DB behavior, restrict write APIs, and assign a read-only DB user.

### "`@Column(updatable=false)` still triggers entity UPDATEs"

That flag excludes only **one column** from updates. Other attributes can still become dirty. If the whole entity is a read model, handle it at the entity or DTO level.

### "Fresh updates don't appear when calling `find` again"

First-level cache returns the managed instance by identity. Refresh/reload in an appropriate transaction and account for isolation/caching. Never assume underlying view changes mutate existing Java objects in place.

### "Hibernate fails to recognize the view during schema validation"

View metadata handling depends on the JDBC driver and Dialect. Manage views via migrations; check names, schemas, permissions, and validation setups. Never turn a view into a writable table just to pass startup validation.

## 18. Questions to Ask Before Choosing a Mapping

A read-model design workflow can begin with these questions:

1. **Who owns the data?** Does this application have rights and responsibility to update it, or only read from another source?
2. **Does each result row have a stable identity?** Is there a unique/composite key matching business semantics, or does row shape vary per query?
3. **Is there clear write behavior?** Does editing a field map unambiguously to valid operations on source tables?
4. **Does the model need managed entities?** Or are DTOs sufficient to return responses?
5. **Is the query static or dynamic?** Does one fixed view/subselect serve multiple places, or does each request need different grouping/filters?
6. **Where is the source located?** Table/view in the primary database, materialized view, read replica, warehouse, or external API?
7. **How fresh must data be?** Within the same transaction, post-commit, within seconds, or hourly refreshes?
8. **Who is authorized to read it?** Are there tenant/owner restrictions, personal data rules, or row-level security?
9. **How is performance measured?** SQL count, latency, execution plan, memory footprint, refresh cadence?
10. **Who maintains schema changes?** Which Hibernate mappings, migrations, view definitions, and cross-system contracts must stay aligned?

Deciding between **DTOs and immutable entities** should follow from these answers—not simply from having an annotation handy in a framework.

## 19. Application Service Pattern for Separating Read and Write Paths

A clean organizational pattern:

```java
@Service
public class OrderReportService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional(readOnly = true)
    public List<CustomerOrderSummary> listCustomerSummaries(
            long minimumOrders) {

        return entityManager.createQuery(
            """
            select new com.example.readmodel.CustomerOrderSummary(
                c.id,
                c.name,
                count(o.id),
                coalesce(sum(o.totalAmount), :zero)
            )
            from Customer c
            left join c.orders o
            group by c.id, c.name
            having count(o.id) >= :minimum
            order by c.name
            """,
            CustomerOrderSummary.class
        )
        .setParameter("zero", BigDecimal.ZERO)
        .setParameter("minimum", minimumOrders)
        .getResultList();
    }
}

@Service
public class OrderCommandService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void confirm(Long orderId) {
        PurchaseOrder order =
            entityManager.find(PurchaseOrder.class, orderId);

        if (order == null) {
            throw new NoSuchElementException("Order not found");
        }

        order.confirm();
    }
}
```

In this example, the read service queries DTOs while the command service manipulates entities carrying business behavior. Add authentication, authorization, and pagination per actual application requirements. This gives clean separation of concerns without building heavy CQRS infrastructure.

If choosing a view entity over a DTO, the read service can query `@Immutable CustomerOrderMetrics`. Still, when an API needs only a handful of fields and per-request authorization varies, projections often fit better.

## 20. Conclusion

**Not every tabular result is a writable entity.** A writable Hibernate entity requires stable identity and clear update semantics. Database views, aggregations, materialized views, and reporting datasets generally make sense only on the **read side**; forcing them into CRUD lifecycles easily causes invalid mappings, broken SQL, identity collisions, and accidental write attempts.

When only displaying data, favor **DTOs/projections**. When a view or table has stable identity and you want to reuse entity queries, use **`@Entity` with `@Immutable`**. When mapping static SQL without a physical view, consider **`@Subselect` + `@Immutable`** and declare `@Synchronize` for source tables. When only one attribute is derived, choose **`@Formula`**, generated properties, or column-level writability flags.

Ultimately, every approach must address **identity, freshness, isolation, authorization, and performance** according to the source's nature. Hibernate's read-only annotations help the ORM play its proper role; they do not replace schema design, database privileges, transaction architecture, or business rules.

### Version-Specific References

- [Hibernate ORM User Guide](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html) — sections on immutable entities, read-only entities, `@Subselect`, `@Synchronize`, `@Formula`, queries, and persistence context.
- [Hibernate ORM Javadocs](https://docs.jboss.org/hibernate/orm/current/javadocs/) — verify contracts of `org.hibernate.annotations.Immutable`, `Subselect`, `Synchronize`, and `Formula` for your specific Hibernate release.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — entity identity requirements, JPQL projections, persistence context, refresh, transactions, and lifecycle.
- [Spring Framework Reference: Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — semantics and limits of `@Transactional(readOnly = true)` in Spring.

When implementing, always match your exact Hibernate/Jakarta Persistence versions, Dialect, JDBC driver, and target DBMS; Hibernate-specific features are not portable contracts across all JPA providers.
