# One-to-One, One-to-Many, and Many-to-Many Relationships

## 1. Why Design Relationships Between Entities?

A Java sales application typically stores multiple kinds of data: customers, extended customer profiles, orders, and products. Storing everything in one wide table duplicates customer details on every order line; updating a phone number easily causes inconsistency, and counting orders or products requires complex data modifications.

A sound design separates facts with distinct lifecycles and meanings into separate tables, then expresses **relationships** using keys and constraints. The three most common relationship types are:

- **One-to-One (1:1):** one record on side A links to at most one record on side B, and vice versa.
- **One-to-Many (1:N):** one record on side A can link to many records on side B, while each B links to at most one A in that relationship.
- **Many-to-Many (N:M):** one record on side A can link to many B records, and one B can link to many A records.

This lesson belongs to the **Identity and Relationships** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Within Java data persistence, relationship design directly impacts schemas, integrity, queries and indexing, transactions, concurrency control, and how data maps to Java objects.

After this lesson, learners can:

1. Distinguish **maximum multiplicity** (1 or many) from **optionality/mandatory participation** (0 or 1+) at each end of a relationship.
2. Express the three relationship types using **PRIMARY KEY**, **FOREIGN KEY**, **UNIQUE**, **NOT NULL**, and join tables.
3. Write appropriate **JOIN** queries and handle cases where one parent row produces multiple result rows.
4. Choose deletion, update, and historical-data retention policies.
5. Avoid common Java/JPA mapping and JDBC querying mistakes when working with relationships.

## 2. Reading Multiplicity Accurately: 1:1, 1:N, N:M Do Not Tell the Whole Story

When saying "a customer has many orders," ask explicitly:

- **Must** a customer have at least one order?
- **Must** an order belong to a customer?
- Can an order belong to two customers at the same time?
- Can a link change over time, or must its history be preserved?

To answer these, models often record **minimum and maximum multiplicity** at each end:

| Notation | Meaning | Example |
| --- | --- | --- |
| **0..1** | Zero or exactly one | A customer may not have created a detailed profile yet |
| **1..1** | Mandatory, exactly one | Every order must belong to one customer |
| **0..\*** | Zero or many | A new customer may have zero orders |
| **1..\*** | At least one; possibly many | A confirmed order must have at least one line item, if business rules require it |

**1:N does not automatically mean "every A must have N records of B."** In many apps, the customer–order relationship is one customer to **0..N** orders; one order to **exactly one** customer. Those numbers are **business rules**, and SQL constraints are tools that enforce part or all of them.

### 2.1. End-to-End Example Diagram

~~~mermaid
erDiagram
    CUSTOMER ||--o| CUSTOMER_PROFILE : "has profile"
    CUSTOMER ||--o{ PURCHASE_ORDER : "places"
    PURCHASE_ORDER ||--o{ ORDER_ITEM : "contains"
    PRODUCT ||--o{ ORDER_ITEM : "appears in"

    CUSTOMER {
        bigint customer_id PK
        varchar full_name
        varchar email UK
    }
    CUSTOMER_PROFILE {
        bigint customer_id PK, FK
        varchar phone
        date birth_date
    }
    PURCHASE_ORDER {
        bigint order_id PK
        bigint customer_id FK
        timestamptz ordered_at
        varchar status
    }
    PRODUCT {
        bigint product_id PK
        varchar sku UK
        numeric current_price
    }
    ORDER_ITEM {
        bigint order_id PK, FK
        bigint product_id PK, FK
        integer quantity
        numeric unit_price
    }
~~~

Reading left to right in business terms:

- **Customer ↔ CustomerProfile** is **1:0..1**: a customer may lack a profile, yet each profile belongs to exactly one customer.
- **Customer → PurchaseOrder** is **1:N**: a customer can have many orders; each order belongs to exactly one customer.
- **PurchaseOrder ↔ Product** is **N:M** via **OrderItem**: an order contains multiple products, and a product appears across multiple orders.

An ER diagram describes intended constraints. Only when the schema and write workflows actively enforce them is data guaranteed to obey the model.

## 3. Three Foundational Building Blocks: Identity, Foreign Keys, and Unique Constraints

### 3.1. PRIMARY KEY Identifies Rows

A **PRIMARY KEY** distinguishes individual rows in a table; primary key values must be unique and non-NULL.

For example, **customer.customer_id = 42** identifies a specific customer. Display names or phone numbers are usually poor primary keys because they can change or are not guaranteed unique.

A primary key can consist of one or multiple columns; **(order_id, product_id)** in **order_item** is a composite key if business rules stipulate that each product appears on **at most one line** per order.

### 3.2. FOREIGN KEY Expresses Links

A **FOREIGN KEY** requires the referencing value to match an eligible target key in another table. For instance, **purchase_order.customer_id** references **customer.customer_id**.

If an order holds **customer_id = 999** when customer 999 does not exist, the database rejects the write while the FK constraint is active. This is **referential integrity**.

A foreign key can sit on the "child" table of a 1:N relationship, or inside the join table of an N:M relationship. **Creating a FOREIGN KEY alone is not enough to make a relationship 1:1**, since multiple rows in the referencing table can point to the same target row.

### 3.3. UNIQUE Controls Maximum Multiplicity

To ensure each customer has at most one profile, **customer_profile.customer_id** must be unique. If that column is also the **PRIMARY KEY**, uniqueness is already guaranteed; do not add a redundant UNIQUE constraint.

In an alternative design using a separate **customer_profile.profile_id** as primary key, **customer_profile.customer_id** needs **UNIQUE** to preserve the 1:1 relationship.

Note: in many SQL engines, a standard UNIQUE constraint allows multiple NULL values. Therefore, if the rule states "every profile must belong to exactly one customer," also add **NOT NULL** or make the column the PRIMARY KEY. Exact NULL handling under UNIQUE varies by DBMS and configuration.

## 4. One-to-One Relationships (1:1)

### 4.1. When to Use Them

For example, a customer (**customer**) may have an extended profile (**customer_profile**) holding phone number and birth date. Splitting into two tables can be useful when:

- Profile data is **optional**: customers can create accounts without filling in extra details.
- The profile has **different access permissions, lifecycle, or retention policies** from account data.
- The profile is managed by a separate component or business workflow.

However, do not split columns into 1:1 simply because they look distinct. If they are always created, read, and modified together, keeping them in one table reduces JOIN complexity. Base the design on data lifecycle and constraints.

### 4.2. Common Pattern: Primary Key Also Serving as Foreign Key

~~~sql
CREATE TABLE customer (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name   VARCHAR(200) NOT NULL,
    email       VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE customer_profile (
    customer_id BIGINT PRIMARY KEY
                REFERENCES customer(customer_id) ON DELETE CASCADE,
    phone       VARCHAR(30),
    birth_date  DATE
);
~~~

In **customer_profile**, **customer_id** plays two roles:

1. **PRIMARY KEY**: there cannot be two profiles with the same customer_id.
2. **FOREIGN KEY**: there cannot be a profile for a non-existent customer.

As a result, each profile has **exactly one** customer, and each customer has **at most one** profile. A customer can still have **no** profile, because the current structure does not force a corresponding profile row to exist.

**ON DELETE CASCADE** here means deleting a customer also deletes that customer's profile. In real systems, evaluate data retention policies carefully; do not enable CASCADE out of habit.

### 4.3. Variant: Unique Foreign Key Separate from Primary Key

A profile table can also carry its own **profile_id** and apply:

~~~sql
-- Illustrates column definitions needed in a schema variant
profile_id  BIGINT PRIMARY KEY,
customer_id BIGINT NOT NULL UNIQUE REFERENCES customer(customer_id)
~~~

This still guarantees **at most one profile per customer**, while giving each profile an independent identifier. The snippet above shows illustrative column declarations, not a complete standalone SQL statement.

**What if 1:1 is mandatory on both sides?** If a customer must immediately have a profile at creation time, an FK from profile to customer alone does not enforce that. You can merge the tables, or control creating both rows in the same transaction alongside DBMS-appropriate extra constraints. Two separate tables with individual FKs do not automatically enforce bidirectional mandatory participation and can create circular insertion dependencies.

### 4.4. Querying 1:1 with LEFT JOIN

~~~sql
SELECT c.customer_id, c.full_name, p.phone, p.birth_date
FROM customer AS c
LEFT JOIN customer_profile AS p
       ON p.customer_id = c.customer_id
ORDER BY c.customer_id;
~~~

**LEFT JOIN** preserves customers who lack a profile; columns from **p** will be NULL. Switching to **INNER JOIN** keeps only customers who have created a profile.

Distinguish "no profile row exists" from "profile row exists with **phone** equal to NULL": the two cases have different meanings, even though both yield NULL in the phone column. To test whether a profile exists, inspect **p.customer_id IS NULL** or **IS NOT NULL**.

## 5. One-to-Many Relationships (1:N)

### 5.1. Customers and Orders

One customer can place many orders, whereas each order belongs to only one customer. Therefore, **the foreign key sits on the "many" side**: the **purchase_order** table.

~~~sql
CREATE TABLE purchase_order (
    order_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
                REFERENCES customer(customer_id) ON DELETE RESTRICT,
    ordered_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status      VARCHAR(20) NOT NULL DEFAULT 'NEW'
                CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
);
~~~

The constraints here express:

- **customer_id NOT NULL**: every order must reference a customer.
- **FOREIGN KEY**: the referenced customer must exist.
- **No UNIQUE on purchase_order.customer_id**: multiple orders may reference the same customer.
- **ON DELETE RESTRICT**: a customer with referencing orders cannot be physically deleted; this policy avoids losing transaction-history links.

A customer may have placed zero orders, because no rows in **purchase_order** point to them yet. **NOT NULL on the foreign key ensures each child row has a parent**, not that each parent row has children.

### 5.2. Illustrative Data

**customer**

| customer_id | full_name |
| ---: | --- |
| 1 | Nguyễn An |
| 2 | Trần Bình |

**purchase_order**

| order_id | customer_id | status |
| ---: | ---: | --- |
| 100 | 1 | PAID |
| 101 | 1 | NEW |

In this dataset:

- Customer **1** has two orders.
- Customer **2** has zero orders.
- Both orders belong to customer **1**; a single order cannot simultaneously belong to two customers via the current `customer_id` column.

### 5.3. Querying Parent-to-Child and Aggregations

~~~sql
-- Orders belonging to a customer
SELECT order_id, status, ordered_at
FROM purchase_order
WHERE customer_id = 1
ORDER BY ordered_at DESC, order_id DESC;
~~~

An aggregation query can retain customers who have not placed any orders:

~~~sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS order_count
FROM customer AS c
LEFT JOIN purchase_order AS o
       ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
~~~

With the sample data, the result is **2 orders** for Nguyễn An and **0 orders** for Trần Bình.

**Why COUNT(o.order_id) instead of COUNT(*)?** When LEFT JOIN finds no order, it still emits one result row with NULLs on the order side. **COUNT(*)** counts that row and would return **1** for a customer with no orders; **COUNT(o.order_id)** counts only non-NULL order IDs.

### 5.4. One-to-Many Can Be Self-Referencing

For example, an **employee** table has **manager_id** referencing **employee.employee_id**: one manager manages many employees, and each employee has at most one direct manager in the model.

~~~sql
CREATE TABLE employee (
    employee_id BIGINT PRIMARY KEY,
    full_name   VARCHAR(200) NOT NULL,
    manager_id  BIGINT REFERENCES employee(employee_id),
    CHECK (manager_id IS NULL OR manager_id <> employee_id)
);
~~~

**manager_id NULL** can represent top executives with no direct manager. **CHECK** only blocks direct self-management; it does not prevent indirect cycles like A managing B, B managing C, and C managing A. When the business requires an acyclic tree structure, enforce that condition separately.

## 6. Many-to-Many Relationships (N:M)

### 6.1. Why Is an Intermediate Table Needed?

An order can contain multiple products. A product can appear in multiple orders. You cannot represent both sides accurately with **a single foreign key on purchase_order** or **a single foreign key on product**.

In relational modeling, the standard solution is a **junction / association table**: each row represents **one link instance** between an order and a product.

~~~text
purchase_order (1) ---- (N) order_item (N) ---- (1) product

Looking from purchase_order to product:
one order has many products; one product belongs to many orders.
```
~~~
*(Wait — let's keep the exact `~~~text` block without extra markers!)* Let's make sure we write exact `~~~text` verbatim:

```text
purchase_order (1) ---- (N) order_item (N) ---- (1) product

Looking from purchase_order to product:
one order has many products; one product belongs to many orders.
```

Wait: in `006.md` lines 280-285, it uses `~~~text` and `~~~`, so keep `~~~text` and `~~~`. Good, I haven't written the file yet — writing cleanly now!

Instead of storing multiple product IDs inside a string like **"10,11,12"**, each **(order_id, product_id)** pair is stored as its own row. This enables foreign keys, filtering by product, aggregations, and clean quantity updates.

### 6.2. Complete Schema with Relationship Attributes

~~~sql
CREATE TABLE product (
    product_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku           VARCHAR(64) NOT NULL UNIQUE,
    display_name  VARCHAR(200) NOT NULL,
    current_price NUMERIC(12, 2) NOT NULL
                  CHECK (current_price >= 0)
);

CREATE TABLE order_item (
    order_id   BIGINT NOT NULL
               REFERENCES purchase_order(order_id) ON DELETE RESTRICT,
    product_id BIGINT NOT NULL
               REFERENCES product(product_id) ON DELETE RESTRICT,
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, product_id)
);
~~~

In this example:

- **order_id** references the order.
- **product_id** references the product.
- **quantity** and **unit_price** describe *the product within that specific order*, not the order or product independently.
- **PRIMARY KEY (order_id, product_id)** guarantees each product appears at most once per order.

If business rules allow the same product to appear on multiple lines in a single order (e.g., different packaging options, discounts, or lots), a composite key on **(order_id, product_id)** is too restrictive. You can then introduce a dedicated **order_item_id** or add **line_no** to the key to identify each line.

### 6.3. Illustrative Data and the Difference Between Current Price and Transaction Price

**product**

| product_id | sku | current_price |
| ---: | --- | ---: |
| 10 | MOUSE-01 | 170000.00 |
| 11 | KEY-01 | 350000.00 |

**order_item**

| order_id | product_id | quantity | unit_price |
| ---: | ---: | ---: | ---: |
| 100 | 10 | 2 | 150000.00 |
| 100 | 11 | 1 | 350000.00 |
| 101 | 10 | 1 | 170000.00 |

Order **100** contains two product types; product **10** appears in both orders **100** and **101**. The unit price of product 10 in the earlier order was **150000**, whereas its current price is **170000**. These are two separate facts; never recalculate past order totals from **product.current_price**.

The total of order **100** is **2 × 150000 + 1 × 350000 = 650000**.

### 6.4. Joining Through the Intermediate Table

~~~sql
SELECT
    o.order_id,
    p.sku,
    p.display_name,
    oi.quantity,
    oi.unit_price,
    oi.quantity * oi.unit_price AS line_total
FROM purchase_order AS o
JOIN order_item AS oi ON oi.order_id = o.order_id
JOIN product AS p ON p.product_id = oi.product_id
WHERE o.order_id = 100
ORDER BY p.sku;
~~~

The result contains **two rows**, corresponding to the two line items of order **100**. Having **order_id** repeat in the output does not mean order data is duplicated in **purchase_order**; that is a property of a one-to-many JOIN result.

Total amount for orders that have line items:

~~~sql
SELECT
    o.order_id,
    SUM(oi.quantity * oi.unit_price) AS total_amount
FROM purchase_order AS o
JOIN order_item AS oi ON oi.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
~~~

Because the query uses **INNER JOIN**, orders without line items do not appear. To include empty orders with total 0:

~~~sql
SELECT
    o.order_id,
    COALESCE(SUM(oi.quantity * oi.unit_price), 0) AS total_amount
FROM purchase_order AS o
LEFT JOIN order_item AS oi ON oi.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
~~~

**COALESCE** turns the NULL result of SUM into 0. That fits the semantics of "total when there are no line items"; in other problems, NULL can mean "not yet calculated" and should not be replaced automatically.

## 7. Constraints That Relational Schemas Do Not Automatically Guarantee

### 7.1. Maximum Multiplicity Is Usually Easier to Enforce Than Minimum Multiplicity

Common enforceable constraints:

| Requirement | Typical SQL Tool |
| --- | --- |
| Every row has a unique identifier | PRIMARY KEY |
| Every order belongs to one existing customer | NOT NULL + FOREIGN KEY |
| Each customer has at most one profile | PRIMARY KEY or UNIQUE on profile.customer_id |
| A product appears at most once per order | PRIMARY KEY(order_id, product_id) |
| Ordered quantity must be positive | CHECK (quantity > 0) |

Conversely, the rule **"a PAID order must have at least one order_item"** is not enforced by an FK from **order_item** pointing to **purchase_order**. The foreign key only requires line items (if any exist) to point to a valid order; it does not force every order to have line items.

This rule can be enforced inside **the transaction that transitions status to PAID**, or with supplemental checks suited to your DBMS. Under concurrent writes, account for line items being modified between the check and the status update.

### 7.2. Optional Relationships and NULL

If a foreign key is nullable, a record can exist without being linked to the other side. For example, **employee.manager_id** allows NULL because top executives have no manager.

However, **NULL is not equivalent to "no relationship exists, represented by ID 0."** Avoid sentinel values like **-1** or **0** to represent missing relationships unless specifically required; they break FK clarity and complicate query logic.

### 7.3. Temporal Relationships

A person can change departments or managers; a member can join multiple projects during different periods. If the business needs history, storing only a single current **manager_id** column cannot answer "who was the manager last month?"

When a relationship carries validity periods, status, or distinct roles, you may need an **attributed association table** such as **membership(user_id, team_id, valid_from, valid_to, role)**. Keys and constraints must reflect rules on repeated participation, overlapping time intervals, and point-in-time uniqueness.

**There is no single formula for all N:M relationships.** Decide whether an intermediate row represents a currently active link pair or a recurring link event.

## 8. Impact of Relationships on Deletes and Updates

When a row is referenced by other rows, establish clear policies:

| Policy | General Meaning | When to Consider |
| --- | --- | --- |
| **RESTRICT / NO ACTION** | Rejects or checks delete/update of a referenced key while dependents exist; check timing depends on DBMS | Prevent deleting customers with order history |
| **ON DELETE CASCADE** | Deletes dependent rows when deleting the parent row | Deleting supplementary profile with an account, if policy permits |
| **ON DELETE SET NULL** | Sets child FK column to NULL when deleting parent row | Optional links like current assignee, if allowed by business rules |
| **Soft delete / archived status** | Keeps row and key, marks inactive via a business column | Discontinued products that still appear on past orders |

To use **SET NULL**, the foreign key column must allow NULL and "no longer linked to the other side" must make domain sense. In many systems, identifying keys should never be modified; avoid relying on **ON UPDATE** policies when there is no real need.

Our example design uses **ON DELETE RESTRICT** for referenced customers, orders, and products; it prioritizes preserving transaction history. For systems subject to legal personal-data deletion mandates, build deletion/anonymization workflows compatible with record-retention obligations rather than blindly enabling CASCADE.

### 8.1. Do Not Confuse SQL Cascade with ORM Cascade

**ON DELETE CASCADE** is database behavior when deleting a parent row across an FK. By contrast, **cascade** options in ORMs like JPA/Hibernate control object lifecycle operations propagated to associated entities.

They operate at different layers. ORM cascade does not govern SQL statements executed outside the ORM; conversely, database cascade can delete rows that already-loaded ORM objects in memory do not immediately reflect. Choose and test both mechanisms together, especially on tables holding transaction history.

## 9. From SQL to the Java Object Model

### 9.1. A Row from a JOIN Is Not Necessarily a Business Object

An order-and-product query as in section 6 returns **one row per order_item**. With JDBC, each row can map into an order-line DTO:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public final class OrderItemQueries {
    public record OrderLine(
            long productId,
            String sku,
            int quantity,
            BigDecimal unitPrice
    ) {}

    public static List<OrderLine> findLines(
            Connection connection,
            long orderId
    ) throws SQLException {
        String sql = """
                SELECT oi.product_id, p.sku, oi.quantity, oi.unit_price
                FROM order_item AS oi
                JOIN product AS p ON p.product_id = oi.product_id
                WHERE oi.order_id = ?
                ORDER BY p.sku
                """;

        List<OrderLine> lines = new ArrayList<>();

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, orderId);

            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    lines.add(new OrderLine(
                            rs.getLong("product_id"),
                            rs.getString("sku"),
                            rs.getInt("quantity"),
                            rs.getBigDecimal("unit_price")
                    ));
                }
            }
        }
        return lines;
    }
}
~~~

This example assumes the tables already exist and the caller manages **Connection** lifecycle. The fields product_id, quantity, and unit_price are NOT NULL per the schema, so the getters omit NULL checks here.

Key points to remember:

- **PreparedStatement** separates parameters from the query, avoiding raw concatenation of input data into SQL strings.
- **BigDecimal** fits **NUMERIC(12,2)** monetary columns better than binary floating-point types.
- **try-with-resources** closes statements and result sets even if errors occur.
- The **OrderLine** DTO models the query result shape; it does not have to mirror the entire **Product** or **OrderItem** entity.
- To construct a **PurchaseOrder** with its line list, group joined rows by **order_id** to avoid creating duplicate order objects with the same identity.

### 9.2. Mapping Relationships with JPA/Hibernate

In JPA, common annotations include:

| Java Relationship | Common Annotation | Foreign Key Location in Example |
| --- | --- | --- |
| Customer → CustomerProfile | **@OneToOne** | **customer_profile.customer_id** |
| PurchaseOrder → Customer | **@ManyToOne** | **purchase_order.customer_id** |
| Customer → PurchaseOrders | **@OneToMany** | Still uses **purchase_order.customer_id** when mapped bidirectionally |
| PurchaseOrder → OrderItem | **@OneToMany** | **order_item.order_id** |
| OrderItem → Product | **@ManyToOne** | **order_item.product_id** |
| Simple N:M with no extra attributes | **@ManyToMany** | Join table with two FKs |

Example of the **PurchaseOrder → Customer** link in JPA:

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrderEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "order_id")
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private CustomerEntity customer;

    // Other fields, constructors, and accessors omitted.
}
~~~

**CustomerEntity** is the entity class corresponding to the customer table that the application must define. The snippet illustrates the relationship mapping itself; it is not a complete JPA application.

**Why should order–product N:M not use @ManyToMany directly?** Because **order_item** carries business attributes **quantity** and **unit_price**. It is usually better to model **OrderItemEntity** as a dedicated association entity with two **@ManyToOne** relationships; this lets you read, edit, validate, and track history per line.

### 9.3. "Bidirectional in Java" Does Not Mean "Two FKs in SQL"

Java can expose both:

- **order.getCustomer()**;
- **customer.getOrders()**.

That is bidirectional navigation in the object model. Physically, **purchase_order.customer_id** can remain **a single foreign key** storing the relationship. In JPA, configure the owning side and **mappedBy** properly to avoid generating unintended join tables or duplicate FKs.

Do not eagerly load the entire orders collection whenever reading a customer. **FetchType.LAZY** defers loading large associations, though you must manage sessions/transactions and avoid accessing lazy data after the persistence context closes.

### 9.4. N+1 Queries and Row Multiplication

A common performance bug: the application queries 100 customers, then executes one extra SQL query per customer to fetch their orders. That produces **1 + 100** queries when the data could be fetched far more efficiently via JOINs, batch loading, or tailored projections.

Conversely, joining multiple one-to-many collections at once can produce a Cartesian product in the result set: a customer with **5 orders and 4 addresses**, when joined across both independent sets, can yield **20 rows** for one customer. Optimizing association loading therefore requires measuring actual data volume, not just counting SQL statements.

## 10. Transactions and Concurrency Control When Updating Relationships

A business operation "create an order with two products" typically performs write steps:

1. Insert the **purchase_order** row.
2. Insert two **order_item** rows referencing the newly created order.
3. Validate business conditions and commit the transaction.

If the order row is written but inserting line items fails, persisted state may not reflect a valid complete order. When business rules require **all-or-nothing**, execute all steps inside **one transaction** and **COMMIT** or **ROLLBACK**.

Logic example with JDBC:

~~~java
boolean previousAutoCommit = connection.getAutoCommit();
try {
    connection.setAutoCommit(false);

    // INSERT purchase_order; read back generated order_id.
    // INSERT order_item rows referencing order_id.
    // Validate order creation invariants.

    connection.commit();
} catch (Exception error) {
    try {
        connection.rollback();
    } catch (java.sql.SQLException rollbackError) {
        error.addSuppressed(rollbackError);
    }
    throw error;
} finally {
    connection.setAutoCommit(previousAutoCommit);
}
~~~

This snippet illustrates **transaction boundaries** only; in real code, place it inside a method with appropriate exception handling, a supplied Connection, and concrete INSERT statements. With Connections managed by a pool/framework, commit and close behavior must follow the application's transaction manager.

**Database constraints remain vital during concurrent writes.** For example, two requests both check "customer A has no profile yet" and try to create one. If checked only via pre-INSERT queries, both see "none exists." A **PRIMARY KEY or UNIQUE constraint on customer_profile.customer_id** makes the database reject the duplicate, upholding the "at most one" rule.

When modifying many-to-many relationships, contention can also affect quantities and prices—not just key uniqueness. Depending on the domain, use row locking, optimistic versioning, or appropriate transaction isolation levels. Never infer complete correctness solely from valid FKs.

## 11. Indexes and Relationship Query Performance

Queries along FKs are very common:

- Fetch all orders of a customer ordered by time.
- Fetch line items of an order.
- Find orders containing a given product.
- JOIN orders with customers or order items with products.

In PostgreSQL, a **PRIMARY KEY** automatically creates a unique index on the primary key, but **foreign keys on referencing tables do not automatically create corresponding indexes**. Additional indexes can help:

~~~sql
CREATE INDEX idx_order_customer_time
ON purchase_order (customer_id, ordered_at DESC);

CREATE INDEX idx_order_item_product
ON order_item (product_id);
~~~

With the composite primary key **order_item(order_id, product_id)**, its B-tree index efficiently serves queries starting with **order_id** in key order. Queries filtering only by **product_id** may need a separate index as shown above. Evaluate based on execution plans and real data, rather than following a blind formula like "every FK must have an index" for all workloads.

Indexes increase write, storage, and maintenance costs. Use **EXPLAIN** or **EXPLAIN ANALYZE** in an appropriate environment to verify instead of adding many indexes unmeasured.

**A JOIN returning multiple rows is not inherently a performance bug.** It is normally the expected shape of 1:N or N:M relationships. Issues arise when applications select excessive columns, paginate improperly, run redundant queries, or accumulate huge datasets in memory unchecked.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Placing FK on the "one" side of customer–order | Hard or impossible to represent multiple orders per customer | Put **customer_id** in **purchase_order** |
| Using FK without UNIQUE for a 1:1 relationship | One customer can end up with multiple profiles | Use shared PK or **UNIQUE + NOT NULL** |
| Confusing "at most one" with "mandatory one" | Assuming every customer has a profile when DB allows absence | Specify minimum and maximum multiplicity separately |
| Storing a list of product_ids in a text column | No FK per ID, hard to JOIN, hard to update lines | Use an **order_item** table |
| Using @ManyToMany when links carry quantity, unit_price | Hard to model relationship attributes | Use an association entity **OrderItem** |
| Using COUNT(*) after LEFT JOIN to count children | Customers with no orders get counted as 1 | Use **COUNT(child.primary_key)** |
| Counting orders after joining order_item | Multi-line orders get counted multiple times | Count before joining, group by order, or use **COUNT(DISTINCT o.order_id)** where appropriate |
| Enabling CASCADE delete broadly | Unexpected loss of history or related data | Define delete policies per business rules |
| Checking existence in Java as a substitute for uniqueness | Two concurrent requests create duplicate records | Enforce **PRIMARY KEY/UNIQUE** in the database |
| Eagerly loading all collections when reading a parent row | N+1 queries or huge result multiplication | Choose fetch strategies and DTOs per use case |
| Missing suitable indexes on frequently filtered FKs | JOIN/WHERE queries degrade as data grows | Evaluate indexes via queries and EXPLAIN |

## 13. Self-Check Exercises

### Exercise 1: Identify Relationship Type

A course registration system has **Student**, **Course**, and **Enrollment**. A student can register for many courses, each course has many students, and each registration stores **enrolled_at** and **grade**.

**Question:** What kind of relationship is Student–Course? What minimal keys does the design need?

**Answer hint:** It is **N:M**, implemented via **Enrollment(student_id FK, course_id FK, enrolled_at, grade)**. If each student can enroll in a course only once, **PRIMARY KEY(student_id, course_id)** fits. If re-enrolling across semesters is allowed, give enrollments their own identifier or include semester in the key and uniqueness rules.

### Exercise 2: Check Optionality

Can a customer without a detailed profile be inserted into **customer**? Can an order with **customer_id = NULL** be inserted?

**Answer:** A customer without a profile can be inserted; the profile table is optional on the customer side. An order with **customer_id = NULL** cannot be inserted because the column is declared **NOT NULL**.

### Exercise 3: Counting Orders After JOIN

Customer A has two orders. The first order has three line items; the second has two. If you JOIN **customer → purchase_order → order_item** and run **COUNT(*)** for customer A, what number can you get?

**Answer:** **5 rows** in the JOIN result, yet only **2 orders**. To count orders, change the aggregation—such as **COUNT(DISTINCT o.order_id)**, or group/count from purchase_order before joining detail lines.

### Exercise 4: Understanding Composite Keys

Why is **PRIMARY KEY(order_id, product_id)** insufficient for the rule "an order can contain the same product twice with two different discount tiers"?

**Answer:** That composite key forbids two rows sharing the same order_id and product_id pair. When each occurrence has independent meaning, identify lines with **line_no** or **order_item_id**, then store price/discount per line.

### Exercise 5: Preserving History

A product currently costs **170000**, while an older order recorded **unit_price = 150000**. When computing the older order's total, which column must be used?

**Answer:** Use **order_item.unit_price** because that was the price at purchase time. **product.current_price** reflects current pricing and cannot replace historical fact.

## 14. Core Knowledge Summary

**1:1 relationships** are usually modeled with a **unique** foreign key or a shared primary key across two tables. **1:N relationships** place the foreign key on the "many" table. **N:M relationships** require a join table with two foreign keys; when the link holds attributes like quantity or role, the intermediate row is a first-class part of the domain model.

Multiplicity **0..1, 1..1, 0..N, 1..N** must be understood on both ends. **PRIMARY KEY, UNIQUE, FOREIGN KEY, NOT NULL, and CHECK** enforce many rules in the database, whereas complex minimum-participation or multi-row rules may require transactions and concurrency control. In Java programming, load and map relationships to match the query shape, avoiding N+1 queries and confusing JOIN row counts with entity counts. Good design keeps data durable, consistent, and safe to evolve as business requirements expand.
