# Mapping Read Models with `@Subselect` and Declaring Synchronization with `@Synchronize`

## 1. The Problem: Data to Read Is Not Always a Single Table

A typical Hibernate ORM entity is mapped to a table:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;
    // ...
}
```

However, when building dashboards, reports, admin pages, or read-only APIs, data often comes from **multiple tables and aggregate calculations**, such as:

- Total amount of each order = sum of `quantity * unit_price` across its order lines.
- Number of line items belonging to each order.
- Current status of the order, customer ID, and computed amount.
- Metrics combined from relational tables without a separate table storing precomputed results.

In SQL, developers can write a `SELECT` statement with `JOIN`, `GROUP BY`, and aggregate functions. In Hibernate ORM, **`@Subselect`** lets you map **the result of that SELECT statement as an entity that is read-only by design**, rather than requiring the entity to map to a single physical table.

When a `Session` both modifies source tables and queries the aggregated model, another question arises: **Does Hibernate need to push pending changes to the database before querying the aggregated data?** The **`@Synchronize`** annotation declares which tables the read model depends on so Hibernate can recognize the need for *auto-flush* in appropriate situations.

```mermaid
flowchart TD
    A["purchase_orders<br/>Write data"] --> S["SQL SELECT<br/>JOIN + GROUP BY + SUM"]
    B["purchase_order_lines<br/>Write data"] --> S
    S --> M["PurchaseOrderSummary<br/>@Entity + @Subselect + @Immutable"]
    R["Session has pending changes to flush"] --> Y["@Synchronize<br/>purchase_orders, purchase_order_lines"]
    Y --> F["Auto-flush when needed<br/>and flush mode permits"]
    F --> S
    M --> C["HQL / Criteria / Reporting Read API"]
```

This is a **Hibernate ORM** technique. `@Subselect`, `@Synchronize`, and `@Immutable` belong to the `org.hibernate.annotations` API, not standard Jakarta Persistence annotations. If a project requires easy portability across JPA providers, consider more standard approaches such as DTO projections or mapping a database view.

## 2. Distinguishing Write Tables, Read Models, and Database Views

| Component | Nature | Who Manages the Data? | When to Use? |
|---|---|---|---|
| Entity with `@Table` | Maps a table or view by name | Entity can write if mapping and database permit | CRUD, core business data |
| Entity with `@Subselect` | Maps the result of an **embedded SQL SELECT** in the mapping | Source tables written by other entities or SQL; this entity should be read-only | Aggregated read models, reports |
| Database `VIEW` | Query defined in the database as a schema object | Database stores view definition, usually without pre-storing each result row | Multiple applications querying a stable read model |
| Materialized view | Query result materialized/stored in the database | Database/application manages refresh per DB mechanism | Heavy reports where refresh latency is acceptable |
| DTO projection | Query result returned directly as a non-entity object | Query/service manages it | APIs selecting a few fields without needing persistence identity |

**`@Subselect` does not create a table, a database view, or a materialized view.** Hibernate uses the declared SQL statement as the data source when querying that entity, typically by embedding it as a *derived table* inside an outer SQL query.

Example of SQL semantics Hibernate may emit:

```sql
SELECT s.order_id, s.total_amount
FROM (
    SELECT o.id AS order_id,
           COALESCE(SUM(l.quantity * l.unit_price), 0)
               AS total_amount
    FROM purchase_orders o
    LEFT JOIN purchase_order_lines l ON l.order_id = o.id
    GROUP BY o.id
) s
WHERE s.order_id = ?;
```

Alias names, selected columns, subquery wrapping, and exact SQL depend on the Hibernate version, dialect, and outer query. What matters is that the read model is built from **query results**, not directly from a summary table maintained by Hibernate.

## 3. Two Annotations Solving Two Different Problems

### `@Subselect`: Defines the Source of Rows and Columns

```java
import org.hibernate.annotations.Subselect;

@Subselect("""
    select ...
    from ...
    """)
```

This annotation supplies the SQL expression Hibernate treats as the data source for the entity. The `SELECT` columns/aliases must match the mapped entity attributes, and the result must have a **stable identifier**.

### `@Synchronize`: Declares Source Tables Affecting the Result

```java
import org.hibernate.annotations.Synchronize;

@Synchronize({
    "purchase_orders",
    "purchase_order_lines"
})
```

This annotation informs Hibernate that when preparing to query the read entity, pending changes to the listed tables **can affect the result**. Based on that information and the flush mode, Hibernate can automatically flush before the query to avoid reading stale data within the same Session.

**Do not misunderstand `@Synchronize` as a real-time sync mechanism between database and application.** It does not create triggers, synchronize multiple servers, refresh materialized views, or automatically update entities already loaded into the persistence context.

## 4. Illustrative Database: Orders and Order Lines

Let us build a read model: each order has a customer ID, status, line count, and total amount.

Reference PostgreSQL schema:

```sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE purchase_order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(14, 2) NOT NULL,
    CONSTRAINT fk_order_line_order
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id),
    CONSTRAINT ck_order_line_quantity
        CHECK (quantity > 0),
    CONSTRAINT ck_order_line_unit_price
        CHECK (unit_price >= 0)
);

CREATE INDEX ix_order_line_order_id
    ON purchase_order_lines(order_id);
```

In this example, `customer_id` is simply a numeric customer ID to keep the model simple; a full application could use a relationship to `Customer` with an appropriate foreign key.

Suppose the data is:

```text
purchase_orders
id   customer_id   status
101  7             NEW
102  9             NEW

purchase_order_lines
id   order_id   quantity   unit_price
1    101        2          15000.00
2    101        1           5000.00
```

We want the result:

| order_id | customer_id | status | line_count | total_amount |
|---|---|---|---:|---:|
| 101 | 7 | NEW | 2 | 35000.00 |
| 102 | 9 | NEW | 0 | 0.00 |

Notice that order `102` **has no order lines**, yet must still appear with line count and total amount equal to 0. This directly impacts how `LEFT JOIN`, `COUNT`, and `COALESCE` are written.

## 5. Write Entities: PurchaseOrder and PurchaseOrderLine

The example uses Hibernate ORM 6.x, Jakarta Persistence, and Java supporting text blocks (Java 15+; Java 17+ is a common choice). The imports below apply to the write entities:

```java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "customer_id", nullable = false)
    private Long customerId;

    @Column(name = "status", nullable = false, length = 20)
    private String status;

    protected PurchaseOrder() {}

    public PurchaseOrder(Long customerId) {
        this.customerId = customerId;
        this.status = "NEW";
    }

    public Long getId() {
        return id;
    }

    public void markPaid() {
        this.status = "PAID";
    }
}
```

Order line entity:

```java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.math.BigDecimal;

@Entity
@Table(name = "purchase_order_lines")
public class PurchaseOrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Column(
        name = "unit_price",
        nullable = false,
        precision = 14,
        scale = 2
    )
    private BigDecimal unitPrice;

    protected PurchaseOrderLine() {}

    public PurchaseOrderLine(
            PurchaseOrder order,
            int quantity,
            BigDecimal unitPrice) {
        if (order == null || quantity <= 0 || unitPrice == null) {
            throw new IllegalArgumentException(
                "Invalid order line"
            );
        }
        this.order = order;
        this.quantity = quantity;
        this.unitPrice = unitPrice;
    }
}
```

These two classes map to **real tables**, and Hibernate can execute `INSERT`/`UPDATE` statements on them in transactions. The read model in the next section serves a different role: providing an **aggregated view** across these two tables.

## 6. Read-Only Entity with `@Subselect`, `@Immutable`, and `@Synchronize`

Create the `PurchaseOrderSummary` class:

```java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

import org.hibernate.annotations.Immutable;
import org.hibernate.annotations.Subselect;
import org.hibernate.annotations.Synchronize;

import java.math.BigDecimal;

@Entity
@Immutable
@Subselect("""
    SELECT
        o.id AS order_id,
        o.customer_id AS customer_id,
        o.status AS order_status,
        COUNT(l.id) AS line_count,
        COALESCE(
            SUM(l.quantity * l.unit_price),
            0
        ) AS total_amount
    FROM purchase_orders o
    LEFT JOIN purchase_order_lines l
        ON l.order_id = o.id
    GROUP BY o.id, o.customer_id, o.status
    """)
@Synchronize({
    "purchase_orders",
    "purchase_order_lines"
})
public class PurchaseOrderSummary {

    @Id
    @Column(name = "order_id")
    private Long orderId;

    @Column(name = "customer_id")
    private Long customerId;

    @Column(name = "order_status")
    private String status;

    @Column(name = "line_count")
    private Long lineCount;

    @Column(name = "total_amount")
    private BigDecimal totalAmount;

    protected PurchaseOrderSummary() {}

    public Long getOrderId() {
        return orderId;
    }

    public Long getCustomerId() {
        return customerId;
    }

    public String getStatus() {
        return status;
    }

    public Long getLineCount() {
        return lineCount;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
}
```

### Role of Each Annotation

| Annotation | In This Example |
|---|---|
| `@Entity` | Allows Hibernate to manage query results as an entity with identity and property mappings |
| `@Subselect` | Supplies the SQL query aggregating the two tables as the data source |
| `@Id` | Selects `order_id` as the unique, stable identifier of each aggregated row |
| `@Column` | Associates Java fields with the **column aliases** returned by the SELECT query |
| `@Immutable` | Marks the entity as not intended to be modified via standard dirty checking/updates |
| `@Synchronize` | Declares the two source tables so Hibernate considers flushing related changes before reading |

This class does not need `@Table(name = "...")` because the data source is supplied by `@Subselect`. Declaring `@Immutable` makes it clear this is a **read model**; do not call `persist(...)`, `merge(...)`, or `remove(...)` on it as a CRUD entity.

### Why Is `@Id` Required?

Hibernate ORM still treats `PurchaseOrderSummary` as an **entity**. An entity must have an identifier so the persistence context can distinguish records.

Here, each order is grouped into **one row** via `GROUP BY o.id, ...` and `order_id` is the order's key, so `@Id` on `orderId` makes sense.

If you put `@Id` on a **non-unique** column in the result, such as `status`, multiple aggregated rows could be treated by Hibernate as **the same entity**. Results become unpredictable and corrupt.

A read model grouped by multiple keys, such as `(customer_id, year, month)`, may require a **composite identifier** using `@EmbeddedId` or `@IdClass` if no single stable unique key exists. Do not use `row_number()` as an ID if row positions can shift between two queries.

### Why `COUNT(l.id)` Instead of `COUNT(*)`?

With a `LEFT JOIN`, an order with no lines still produces one SQL row with `NULL` values for columns from `l`. Therefore:

- `COUNT(*)` counts that row as 1, even with no real order lines.
- `COUNT(l.id)` counts only rows where `l.id` is non-null, returning 0 as required.
- `SUM(l.quantity * l.unit_price)` evaluates to `NULL` when there are no lines; `COALESCE(..., 0)` turns it into 0.

This is a **SQL semantics** issue, not a Hibernate quirk.

## 7. Querying the Read Model with HQL or `Session.find()`

After registering `PurchaseOrderSummary.class` in the metadata or persistence unit, you can use HQL:

```java
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;

public PurchaseOrderSummary findSummary(
        SessionFactory sessionFactory,
        long orderId) {

    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();
        try {
            PurchaseOrderSummary summary =
                session.createQuery(
                    "from PurchaseOrderSummary s " +
                    "where s.orderId = :orderId",
                    PurchaseOrderSummary.class
                )
                .setParameter("orderId", orderId)
                .uniqueResult();

            tx.commit();
            return summary;
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        }
    }
}
```

Or load by identifier:

```java
PurchaseOrderSummary summary =
    session.find(PurchaseOrderSummary.class, orderId);
```

`summary` can be used to build an API DTO or render a report. Once the Session closes, the returned object becomes **detached** and does not automatically refresh when source tables change.

In web applications, it is usually good practice to map to a DTO inside the transaction to control output data:

```java
public record OrderSummaryDto(
    Long orderId,
    String status,
    Long lineCount,
    BigDecimal totalAmount
) {}

OrderSummaryDto dto = new OrderSummaryDto(
    summary.getOrderId(),
    summary.getStatus(),
    summary.getLineCount(),
    summary.getTotalAmount()
);
```

The `@Subselect` model lets you use familiar Hibernate query syntax and identity mapping, but it **does not turn the aggregated result into a writable table**.

## 8. Why `@Synchronize` Matters Within the Same Session

Hibernate generally **does not emit a SQL UPDATE at the exact moment you mutate a field** on a managed entity. It can hold changes in the persistence context until flush, commit, or when a query requires synchronization.

For example:

```java
PurchaseOrder order =
    session.find(PurchaseOrder.class, orderId);

order.markPaid(); // No SQL UPDATE guaranteed yet.

// Query the read model sharing the same source table.
PurchaseOrderSummary summary =
    session.createQuery(
        "from PurchaseOrderSummary s where s.orderId = :id",
        PurchaseOrderSummary.class
    )
    .setParameter("id", orderId)
    .uniqueResult();
```

Suppose `status` in the database is still `NEW`, while `order` in the Session is `PAID`. If the summary query runs **before Hibernate flushes the UPDATE**, the SQL query may read `NEW`. This is the risk of **desynchronization between pending changes and read-model queries**.

Hibernate has an *auto-flush* mechanism based on the tables (*query spaces*) involved in a query. For ordinary `@Table`-mapped entities, Hibernate has metadata to identify the table. For a SQL string inside `@Subselect`, identifying all underlying tables should not be left to guesswork from the SQL text.

Declaring:

```java
@Synchronize({
    "purchase_orders",
    "purchase_order_lines"
})
```

tells Hibernate that **querying `PurchaseOrderSummary` involves these two tables**.

### Expected Flow Under `FlushMode.AUTO`

```mermaid
sequenceDiagram
    participant App as Service
    participant PC as Session / Persistence Context
    participant DB as Database
    App->>PC: order.markPaid()
    Note over PC: Order managed, pending changes queued
    App->>PC: HQL query PurchaseOrderSummary
    Note over PC: @Synchronize includes purchase_orders
    PC->>DB: Auto-flush UPDATE purchase_orders
    DB-->>PC: UPDATE completed in transaction
    PC->>DB: SELECT from @Subselect
    DB-->>PC: PAID status / current aggregation
    PC-->>App: PurchaseOrderSummary
```

The conditions are that the query runs within the appropriate Session/transaction, Hibernate recognizes the relevant changes, and the **flush mode permits auto-flush**. When there are unflushed changes to `purchase_order_lines`, declaring that table name also helps Hibernate detect the dependency.

### `@Synchronize` Does Not Mean Every Query Flushes

If the Session has no relevant changes, Hibernate may not need to flush. If configured with `FlushMode.MANUAL`, or an environment uses a flush mode other than `AUTO`, auto-flush behavior follows that mode's contract. `@Synchronize` **does not force Hibernate to override the application's chosen flush mode**.

When a unit of work requires reading updated state immediately after changes, the application can explicitly call `session.flush()` before querying. However, adding manual flushes does not replace declaring accurate dependencies if the system normally relies on auto-flush.

## 9. Query Spaces: What Must `@Synchronize` List?

With the example:

```sql
FROM purchase_orders o
LEFT JOIN purchase_order_lines l ON l.order_id = o.id
```

the read model depends on **both `purchase_orders` and `purchase_order_lines`**. If status changes, the summary changes; if order lines are added, removed, or have quantity/unit price modified, `line_count` and `total_amount` change.

Therefore:

```java
@Synchronize({"purchase_orders", "purchase_order_lines"})
```

Several guidelines:

1. List the **actual table names read by the source SQL**, not the class names `PurchaseOrder` or `PurchaseOrderLine`.
2. If the subselect joins additional tables like `refunds` or `discounts`, consider adding them to the synchronized tables set.
3. When adding a new `JOIN` or changing the calculation definition, update `@Synchronize` to reflect the new dependency.
4. Watch out for naming strategies, schemas/catalogs, and physical table names; use the actual names compatible with the mapping in your running version and environment.
5. For views or complex SQL, do not expect Hibernate to infer every dependency automatically.

`@Synchronize` helps Hibernate make auto-flush decisions. It does not create FKs between the read model and source tables, nor does it detect writes performed outside Hibernate in real time.

## 10. Easily Missed Detail: Data Aliasing in the Persistence Context

Even when `@Synchronize` is declared accurately, you **can still read stale data if the read model was already loaded earlier in the same Session**.

For example:

```java
PurchaseOrderSummary before =
    session.find(PurchaseOrderSummary.class, orderId);

PurchaseOrder order =
    session.find(PurchaseOrder.class, orderId);
order.markPaid();

// May auto-flush before query thanks to @Synchronize.
PurchaseOrderSummary after =
    session.find(PurchaseOrderSummary.class, orderId);
```

This is a situation where two entity mappings represent aspects of **the same underlying data**. `PurchaseOrderSummary` is already managed by Hibernate under the same `@Id` in the persistence context, so the second `session.find(...)` may return **the exact `before` instance already held** without executing a new SELECT. It is not a "live snapshot" that auto-updates when another entity modifies source tables.

This is **data aliasing**: one Session can hold both a write entity and a read-model entity reflecting portions of database state, yet Hibernate has no general way to automatically deduce all cross-entity updates.

### Why Doesn't `@Synchronize` Solve This Completely?

`@Synchronize` answers: **"Before executing a related query, should pending changes to these tables be flushed?"**

It does not answer: **"Should every `@Subselect` entity sitting in the first-level cache be recomputed whenever any source entity changes?"**

Similarly, `@Immutable` only states that the read model should not be modified via normal managed-entity dirty checking; it **does not turn instances in the Session into reactive/live results**.

### Safer Ways to Organize

- **Separate write and read units of work:** complete the write transaction, then open a new Session/persistence context to query the read model.
- **Query after flushing and refreshing context when needed:** you can call `session.flush()` then `session.clear()` before re-reading; note that `clear()` detaches **all entities** in the Session and discards unflushed changes.
- **Evict/detach the existing object before re-querying** if you only want to refresh one specific read model, while still handling pending changes and transactions properly.
- **Use DTO queries** for flows needing fresh data immediately without dealing with identity-map semantics of a read-only entity.

Clear example with two Sessions:

```java
public PurchaseOrderSummary markPaidAndRead(
        SessionFactory factory,
        long orderId) {

    try (Session writeSession = factory.openSession()) {
        Transaction tx = writeSession.beginTransaction();
        try {
            PurchaseOrder order =
                writeSession.find(PurchaseOrder.class, orderId);
            if (order == null) {
                throw new IllegalArgumentException(
                    "Order not found: " + orderId
                );
            }
            order.markPaid();
            tx.commit();
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        }
    }

    // New persistence context, holding no stale summary.
    try (Session readSession = factory.openSession()) {
        return readSession.find(PurchaseOrderSummary.class, orderId);
    }
}
```

This example demonstrates **two units of work**, not a recipe for every business flow requiring atomicity. If you must both write and read results **within the same transaction**, flush and manage persistence context state explicitly; never commit early just to evade cache when business operations must roll back together.

## 11. `@Immutable`: Readable, Not Intended for Writing

In Hibernate, `@Immutable` indicates that an entity's state should not be modified through standard dirty checking. For an aggregated entity via `@Subselect`, this makes semantic sense:

```java
@Entity
@Immutable
@Subselect("select ...")
public class PurchaseOrderSummary {
    // ...
}
```

### Expected Usage

- Query the entity via `Session.find(...)`, HQL, or suitable APIs.
- Read attributes to build reports, dashboards, or DTOs.
- Treat it as a **query model**, not a write source.

### What Not to Do

```java
summary.setTotalAmount(new BigDecimal("999.00"));
session.persist(summary);
session.remove(summary);
```

These operations **have no business meaning** on an aggregated model. Depending on the API and object state, operations may be ignored, rejected, or throw errors; do not build application logic around specific write-failure behavior.

Hibernate's immutability **is not a database security constraint**. If the connection still has `UPDATE` privileges on source tables, native SQL or another application can still modify them. When infrastructure-level read-model protection is needed, use database permissions, read-only connections/roles, and appropriate access architecture.

### Should You Expose Setters?

For a read model, consider exposing only getters and keeping the constructor `protected` for Hibernate. This makes it obvious to code readers that the entity is read-only and reduces the risk of services accidentally mutating properties and expecting Hibernate to write them back to source tables.

## 12. How Fresh Is the Data? Different Kinds of "Synchronization"

The word "sync" easily causes confusion. In this architecture there are at least four layers:

| Layer | Question | Does `@Synchronize` Solve It? |
|---|---|---|
| **Flush within the same Session** | Have pending DML statements been sent to the DB before the query? | **Can help** in AUTO flush mode |
| **First-level cache** | Does an already-loaded summary entity auto-update when source entities change? | **No** |
| **Changes from another Session/app** | Are commits from elsewhere immediately visible? | **No**; depends on transaction isolation/cache/re-reading |
| **Materialized view or external cache** | Is the materialized result refreshed? | **No** |

### Flush Is Not Commit

`session.flush()` synchronizes pending DML to JDBC within the transaction scope. It **does not confirm the transaction**. If the transaction rolls back, flushed changes are undone according to database semantics.

### Transaction Isolation Still Applies

Even after a proper flush, query results obey the transaction's isolation level. A transaction running under snapshot or repeatable read isolation may not see commits from other transactions that occurred after its snapshot began. You cannot use `@Synchronize` to bypass database isolation.

### Second-Level Cache and Query Cache Need Separate Consideration

An aggregated read model changes whenever any source row changes. If caching is enabled inappropriately, results may be staler than expected. Declaring query spaces assists some Hibernate dependency management mechanisms, though it does not guarantee every external cache or native SQL path is accurately invalidated.

For reporting models needing fresh data, it is usually best to **start without caching aggregated results**, measure performance first, and only then decide TTL, invalidation, and consistency policies.

## 13. SQL in `@Subselect`: Aliasing and Choosing a Stable Key

Hibernate maps **column names in the SELECT result** to fields via `@Column`.

For example:

```sql
SELECT
    o.id AS order_id,
    COUNT(l.id) AS line_count,
    COALESCE(SUM(l.quantity * l.unit_price), 0) AS total_amount
...
```

Then the entity:

```java
@Id
@Column(name = "order_id")
private Long orderId;

@Column(name = "line_count")
private Long lineCount;

@Column(name = "total_amount")
private BigDecimal totalAmount;
```

If an alias changes from `total_amount` to `gross_total` while the entity still uses `@Column(name = "total_amount")`, Hibernate may fail to find the column in generated SQL.

### Identifier Rules for Read Models

An ORM entity requires **one logical row corresponding to one stable ID**. For example:

| Grouping Approach | What `@Id` Can Be Used? | Remarks |
|---|---|---|
| Total amount per order | `order_id` | Unique, stable |
| Revenue by customer | `customer_id` | Appropriate only if one row/customer |
| Revenue by customer and month | Composite ID of customer + year + month | Requires composite key mapping |
| Top products with `row_number()` | Do not use row number as stable identity | Rankings shift when data changes |
| SELECT order details joining multiple lines, picking order ID | **Unsuitable** if each order appears in multiple rows | Duplicate IDs cause data aliasing |

If the SQL returns multiple rows for one `@Id`, Hibernate cannot distinguish the results as separate entities. Never attach `@Id` arbitrarily just to pass entity ID validation.

## 14. SQL Portability and Dialect Dependency

`@Subselect` takes **native SQL**, not HQL/JPQL. Therefore:

- Table/column names in the `SELECT` are the names the database actually knows.
- Functions like `STRING_AGG`, `DATE_TRUNC`, `JSONB_BUILD_OBJECT`, or cast syntax may only exist on certain databases.
- Return types of `COUNT`, `SUM`, `CASE`, `COALESCE`, and rounding behavior depend on the DBMS/driver.
- Pagination syntax, aliases, identifier quoting, schemas, and analytic/window functions must be tested on the target DB.

Examples in this lesson use widely supported SQL constructs (`LEFT JOIN`, `GROUP BY`, `SUM`, `COUNT`), yet **PostgreSQL DDL and Java type choices still need adjustment** if moving to MySQL, Oracle, or SQL Server.

### Do Not End `@Subselect` SQL with a Semicolon

Hibernate typically wraps the subselect SQL inside a larger SQL query. Thus:

```java
@Subselect("""
    SELECT id AS order_id FROM purchase_orders
    """)
```

is preferred over adding a trailing `;` as in a standalone SQL script. A trailing semicolon in the string can produce invalid derived-table SQL on some databases.

### Avoid Fixed `ORDER BY` Unless Necessary

Result ordering should be decided by the outer query:

```java
List<PurchaseOrderSummary> summaries =
    session.createQuery(
        "from PurchaseOrderSummary s " +
        "order by s.totalAmount desc, s.orderId asc",
        PurchaseOrderSummary.class
    ).setMaxResults(20)
     .getResultList();
```

This lets the application vary sorting and pagination without embedding `ORDER BY` into every evaluation of the base model.

## 15. `@Subselect` Does Not Take Dynamic Parameters Like a Normal Query

The SQL of `@Subselect` is declared **statically at mapping time**, for example:

```java
@Subselect("""
    SELECT o.id AS order_id, o.status AS order_status
    FROM purchase_orders o
    """)
```

It is not a Java method receiving `customerId` or `fromDate` at call time. Do not put arbitrary placeholders inside the SQL annotation string expecting HQL `setParameter(...)` to bind parameters **inside the annotation string** like a dynamic native query.

To filter by customer from the read model:

```java
List<PurchaseOrderSummary> summaries =
    session.createQuery(
        "from PurchaseOrderSummary s " +
        "where s.customerId = :customerId " +
        "order by s.orderId desc",
        PurchaseOrderSummary.class
    ).setParameter("customerId", customerId)
     .getResultList();
```

Hibernate applies the predicate to the outer query. However, **whether the database pushes the filter predicate down into the subquery before aggregation** is an optimizer concern; not every complex `SELECT` optimizes identically.

For reports where users toggle many conditions, date partitions, or dynamic top-N criteria, consider **HQL/JPQL DTO projections**, Criteria API, or native SQL with `@SqlResultSetMapping`/DTOs rather than forcing everything into one giant `@Subselect`.

## 16. Performance: Derived Tables May Be Recomputed on Query

`@Subselect` does not pre-store aggregated results. On query execution, the database may have to scan `purchase_order_lines`, join, group, and aggregate.

At large scale:

- An index on `purchase_order_lines(order_id)` usually helps per-order joins.
- Filter predicates and related indexes on `purchase_orders` should align with dashboard queries.
- `SUM`/`GROUP BY` can consume CPU, RAM, disk spills, or read I/O.
- A read model with multiple joins to one-to-many tables risks **row multiplication** before aggregation, producing wrong sums unless SQL is structured properly.
- Fetching all read-model entities to filter in Java is typically far costlier than filtered, paginated queries.

Suppose besides order lines you also directly join an `order_discounts` table with multiple rows per order. If an order has 3 lines and 2 discounts, a simple join yields 6 rows, doubling `SUM(line_amount)`. In such cases, pre-aggregate each set, use appropriate subqueries/CTEs, or redesign the SQL.

### When to Use a Database View or Materialized View?

If aggregation logic is shared by multiple applications, needs migration-managed versioning, or DBAs want to tune/manage view permissions, a **database view** may be a better option. If aggregation is very heavy and stale-read latency is acceptable, a **materialized view or job-updated snapshot table** can reduce read costs.

Note: `@Synchronize` **does not refresh a materialized view**. If a materialized view must refresh on a schedule or event, that mechanism must be implemented separately in the database/application.

## 17. Comparing `@Subselect`, `@Formula`, VIEW, and DTO Projection

| Approach | Suitable Use Case | Advantages | Trade-Offs |
|---|---|---|---|
| **`@Subselect`** | Whole read entity built from a complex SELECT result | Uses `@Entity`, HQL, ORM identity | Hibernate-specific, data aliasing, static SQL |
| **`@Formula`** | Single property computed from a SQL expression | Adds a computed field to an existing entity | Not an independent aggregated model; SQL may be costly |
| **Database VIEW + `@Table`** | Shared read model in the database | Centralized DDL management, multi-client usage | Requires migrations/view permissions; still needs entity ID |
| **Materialized view** | Heavy reports tolerating latency | Can read faster from precomputed data | Must be refreshed; data may lag |
| **JPQL/HQL DTO projection** | API returning fields under dynamic filters | No entity identity-map, more portable | Requires defining query/projection |
| **Native query -> DTO** | Complex SQL, DB-specific, dynamic filters | Full control over SQL and parameters | Manual result mapping or mapping API |

### How Is `@Formula` Different?

`@Formula` adds **a computed value to an entity already mapped to a table**, for example:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @Formula("""
        (select coalesce(sum(l.quantity * l.unit_price), 0)
         from purchase_order_lines l
         where l.order_id = id)
        """)
    private BigDecimal calculatedTotal;
}
```

This example illustrates `@Formula`; outer-query column references, identifier quoting, and exact SQL must fit your dialect and Hibernate version. With `@Formula`, `calculatedTotal` belongs to the **`PurchaseOrder` entity**, rather than creating a new read-model entity.

Specifically, a `@Formula` value already loaded into an entity does not instantly update when the order lines table changes; persistence context and refresh mechanics must still be understood.

### VIEW Mapped Like a Table

Suppose a DBA creates a view:

```sql
CREATE VIEW v_purchase_order_summary AS
SELECT
    o.id AS order_id,
    o.customer_id,
    o.status AS order_status,
    COUNT(l.id) AS line_count,
    COALESCE(SUM(l.quantity * l.unit_price), 0) AS total_amount
FROM purchase_orders o
LEFT JOIN purchase_order_lines l ON l.order_id = o.id
GROUP BY o.id, o.customer_id, o.status;
```

The ORM can map:

```java
@Entity
@Immutable
@Table(name = "v_purchase_order_summary")
public class PurchaseOrderView {
    @Id
    @Column(name = "order_id")
    private Long orderId;
    // Other read fields...
}
```

This cleanly separates SQL definition (managed in the database) from mapping (managed in the ORM). If the application needs immediate reads after changes in the same Session, flush/query dependencies and cache state must still be considered.

## 18. Process for Choosing `@Subselect` for a New Read Model

**Step 1 — State the read requirement clearly.** For instance, "each order has a line count and total amount" is a reasonable read model because there is one row per order and clear source tables.

**Step 2 — Write the SQL independently.** Check `JOIN`, `GROUP BY`, `COUNT`, `SUM`, and empty-child cases. Separate verifying SQL results from annotation mapping.

**Step 3 — Identify the key.** Pick unique, stable, non-null columns. If no meaningful `@Id` exists, reconsider the model or use a DTO projection.

**Step 4 — Map aliases to Java fields.** Choose `Long`, `BigDecimal`, and `String` matching JDBC results and avoid precision loss.

**Step 5 — Mark as read-only.** Use `@Immutable` and avoid exposing CRUD APIs for the aggregated entity.

**Step 6 — List source tables in `@Synchronize`.** Include every table whose changes must flush before re-reading, not only the primary table.

**Step 7 — Define transaction and cache boundaries.** When both writing and reading, distinguish auto-flush from entities already loaded in the first-level cache; choose an appropriate fresh-read strategy.

**Step 8 — Evaluate performance and portability.** If the query is too large, requires materialized data, or runs on multiple DBs, revisit choosing between `@Subselect`, VIEW, DTO, or snapshot table.

## 19. Common Mistakes and How to Address Them

### Mistake 1 — Forgetting `@Id` or Choosing a Non-Unique ID

Hibernate entities require an identifier. Using `status` as `@Id` when summarizing multiple orders with the same status causes wrong identity collisions. Pick a stable natural key per summary row or design a composite ID.

### Mistake 2 — Assuming `@Subselect` Automatically Creates a Table or View

`@Subselect` only provides SQL as a mapping source. It does not replace migrations for source tables, does not create views, and does not alter DB schema.

### Mistake 3 — Treating `@Subselect` as a Writable Entity

Aggregated columns like `SUM(...)` have no obvious inverse mapping to `UPDATE` source tables. Design read models with `@Immutable` and write through `PurchaseOrder`, `PurchaseOrderLine`, or business services.

### Mistake 4 — Omitting a Table from `@Synchronize`

If the total depends on `purchase_order_lines` but only `purchase_orders` is listed, Hibernate may not treat pending DML on order lines as a reason to auto-flush before querying. Keep the list aligned with actual SQL dependencies.

### Mistake 5 — Thinking `@Synchronize` Always Guarantees the Latest Data

It aids auto-flush within the same Session under compatible flush modes; it **does not** refresh already-loaded summary entities, bypass transaction isolation, or refresh caches/materialized views outside the ORM.

### Mistake 6 — Querying After an Update Still Shows the Old Status

Check:

1. Is the Session in `FlushMode.AUTO` or MANUAL/COMMIT?
2. Does `@Synchronize` list the right source table names?
3. Have pending updates been flushed/committed?
4. Was `PurchaseOrderSummary` **already loaded earlier in the same Session**?
5. Is a second-level/query cache or transaction isolation preventing visibility?
6. Is the query hitting the expected database and schema?

Do not look at `@Synchronize` alone and conclude every layer is synchronized.

### Mistake 7 — Wrong Alias or Aggregated Column Data Type

If SQL uses `AS amount_total` while mapping uses `@Column(name="total_amount")`, Hibernate cannot read the column by name. For `SUM` or `COUNT`, pick wide-enough Java types (`BigDecimal`, `Long`) and check what the JDBC driver returns on the target DB.

### Mistake 8 — SELECT Multiplies Row Counts

Joining multiple one-to-many tables can multiply rows before summing. Structure the SQL properly; do not assume `DISTINCT` on the outer result fixes sums that were inflated before aggregation.

### Mistake 9 — Using `@Subselect` for Reports with Dynamic SQL Parameters

Do not embed arbitrary placeholders into the annotation string expecting HQL parameters to bind inside it. Filter on the outer query or switch to a query/DTO if conditions inside the aggregation must vary.

### Mistake 10 — Confusing `@Synchronize` with Multi-System Synchronization

It does not publish events, update read replicas, or schedule refreshes. For CQRS read stores, distributed caches, or materialized views, implement dedicated update and consistency mechanisms.

## 20. Practice Exercise: Revenue by Customer

A system needs a dashboard with **one row per customer**, total order count, and total revenue.

Requirements:

1. Use `customer_id` as the identifier if each customer produces one row.
2. Include customers who have orders with no order lines; revenue should be 0.
3. When changing an order's `status` or adding order lines in the same Session, Hibernate must recognize the source tables for auto-flush before querying.
4. Disallow modifying `totalRevenue` via read-model dirty checking.

A suggested SQL query (counting revenue only on `PAID` orders, while keeping customers with orders in other statuses at revenue 0):

```sql
SELECT
    o.customer_id AS customer_id,
    COUNT(DISTINCT o.id) AS order_count,
    COALESCE(
        SUM(
            CASE WHEN o.status = 'PAID'
                THEN l.quantity * l.unit_price
                ELSE 0
            END
        ),
        0
    ) AS total_revenue
FROM purchase_orders o
LEFT JOIN purchase_order_lines l ON l.order_id = o.id
GROUP BY o.customer_id;
```

In this query, `COUNT(DISTINCT o.id)` avoids counting an order multiple times due to joining multiple order lines. However, if you add other multi-valued tables to the query, `SUM` still risks multiplying amounts and would need properly restructured aggregation.

Condensed mapping:

```java
@Entity
@Immutable
@Subselect("""
    SELECT
        o.customer_id AS customer_id,
        COUNT(DISTINCT o.id) AS order_count,
        COALESCE(
            SUM(
                CASE WHEN o.status = 'PAID'
                    THEN l.quantity * l.unit_price
                    ELSE 0
                END
            ),
            0
        ) AS total_revenue
    FROM purchase_orders o
    LEFT JOIN purchase_order_lines l ON l.order_id = o.id
    GROUP BY o.customer_id
    """)
@Synchronize({"purchase_orders", "purchase_order_lines"})
public class CustomerRevenue {

    @Id
    @Column(name = "customer_id")
    private Long customerId;

    @Column(name = "order_count")
    private Long orderCount;

    @Column(name = "total_revenue")
    private BigDecimal totalRevenue;

    protected CustomerRevenue() {}
    // Getters...
}
```

Remarks:

- `customer_id` is a valid identifier **for the set of customers with at least one order** in this query; customers with no orders do not appear because the primary source is `purchase_orders`.
- If you also need to show customers **without orders**, the SQL must start from the `customers` table and `LEFT JOIN` to orders and order lines, and `@Synchronize` should consider `customers` as well.
- `@Immutable` expresses the read-only model.
- `@Synchronize` declares write-table dependencies; it does not refresh entities already present in the persistence context.

### Self-Check Questions

1. Why does `@Subselect` still need `@Id` even though it does not map a physical table?
2. When SQL depends on `orders` and `order_lines`, what risk arises if `order_lines` is missing from `@Synchronize`?
3. Why can calling `Session.find()` again for the same entity ID in the same Session return stale values even after auto-flush?
4. Does `@Immutable` make the database forbid SQL UPDATEs on source tables?
5. If you need to report on customers who have never placed an order, how must the root table in SQL change?
6. Why can `COUNT(*)` after a `LEFT JOIN` report a line count of 1 for an empty order?

Hints: (1) identity map still needs a stable key; (2) pending writes might not flush; (3) first-level cache returns the already-managed instance; (4) no; (5) start from `customers` and left join; (6) `COUNT(*)` counts the null-extended row produced by the left join.

## 21. Summary of Technical Principles

1. **`@Subselect` maps an entity from a SQL SELECT**, fitting multi-table aggregated read models without needing a dedicated result table.
2. **Read entities still require a unique, stable, non-null `@Id`.** A SELECT returning multiple rows with the same ID does not produce distinct entities.
3. **`@Immutable` expresses read-only intent.** Write data via source entities and business transactions rather than trying to UPDATE a SQL aggregation.
4. **`@Synchronize` declares the tables on which the read model depends**, helping Hibernate decide when to auto-flush related changes before queries under an appropriate flush mode.
5. **Auto-flush is not commit; `@Synchronize` is not refresh.** It does not synchronize already-loaded entities, external caches, materialized views, or external changes.
6. **Source data and read entities can suffer from aliasing in the same persistence context.** When a fresh snapshot is needed, manage Session/transaction boundaries or explicitly refresh/detach and re-query.
7. **SQL in `@Subselect` is static native SQL.** Aliases, dialect, aggregates, joins, and JDBC types must be properly designed; dynamic multi-parameter filters may fit DTO queries better.
8. **Control read costs.** Indexes, filters, grouping, and pagination matter because `@Subselect` does not materialize results automatically.
9. **Pick the right tool:** `@Subselect` for stable read entities in Hibernate; `@Formula` for computed properties; VIEWs for database-managed models; DTO/native queries for flexible output; materialized views for heavy aggregations tolerating latency.

When designing a read model with Hibernate ORM, ask in order: **"Which key yields exactly one row in SQL?", "Which tables contribute to the result?", "When do we need freshly written data?", and "Does this read model need entity management or just a DTO?"** Answering these clearly helps use `@Subselect` and `@Synchronize` accurately without confusing transaction synchronization, caching, and aggregated data.

### References

- [Hibernate ORM — User Guide](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html)
- [Hibernate ORM — Javadocs: @Subselect](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/annotations/Subselect.html)
- [Hibernate ORM — Javadocs: @Synchronize](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/annotations/Synchronize.html)
- [Hibernate ORM — Javadocs: @Immutable](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/annotations/Immutable.html)
- [Hibernate ORM — Javadocs: @Formula](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/annotations/Formula.html)
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/)
