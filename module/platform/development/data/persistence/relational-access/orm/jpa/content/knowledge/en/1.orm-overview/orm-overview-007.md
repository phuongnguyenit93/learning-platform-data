# Essential Java, SQL, and Transaction Knowledge

> **Topic:** Data Persistence – Relational Access, ORM, JPA  
> **Knowledge Area:** ORM Fundamentals

ORM (Object–Relational Mapping) bridges the Java object world with relational data. To use JPA/Hibernate correctly, you need to understand all three sides: **objects and their lifecycles in Java**, **tables and queries in SQL**, and **transaction boundaries when multiple operations execute together**. If one side is missing, an application may still run, yet easily suffer data bugs, slow queries, or hard-to-explain behavior.

After this lesson, learners can read a data model and identify primary/foreign keys; understand why Java entities have specific requirements; write and read essential SQL queries; distinguish flush from commit and managed from detached; explain ACID, concurrency anomalies, and choose suitable locking mechanisms. This is foundational knowledge for diving deeper into mapping, persistence contexts, JPQL, transaction management, and JPA performance.

## 1. Big Picture: Java Objects Are Not SQL Rows

Suppose a sales system has customers and orders:

~~~java
Customer customer = customerRepository.findById(10L);
List<PurchaseOrder> orders = customer.getOrders();
~~~

In Java, **Customer** is an object with state, behavior, and references to other objects. In a relational database, information is stored as rows, such as **customers(id, name, email)** and **purchase_orders(id, customer_id, placed_at)**. An object reference can be represented by a **foreign key**; a collection can correspond to multiple rows in another table.

~~~text
Java                                      Relational Database
Customer(id=10)                           customers
  └── orders: List<PurchaseOrder>             id | name
        ├── Order(id=101)                     10 | An
        └── Order(id=102)
                                          purchase_orders
                                              id  | customer_id
                                              101 | 10
                                              102 | 10
~~~

**JPA** is the Jakarta Persistence API specification and mapping rules; **Hibernate** is one of the providers implementing JPA. JPA does not eliminate SQL or transactions: ORM relies on them to read and write data, while managing entity state and synchronization timing with the database.

A typical workflow is:

~~~mermaid
flowchart LR
    A["Java Service / Business Logic"] --> B["Entities and Persistence Context"]
    B --> C["JPA Provider / ORM"]
    C --> D["JDBC and Connection"]
    D --> E[("SQL Database")]
~~~

Applications should not treat an entity as an automatically always-synced copy of a table. There is a time when the object is managed in memory, a time when the ORM sends SQL, and a time when the transaction actually commits. Understanding these three points avoids many common errors.

## 2. Java Knowledge You Must Have Solid

### 2.1. Class, Object, Reference, and Object Identity

Java distinguishes an **object** from a **reference to an object**. When two variables point to the same instance, changes through one variable become visible through the other:

~~~java
Customer a = new Customer("An");
Customer b = a;
b.setName("Bình");
System.out.println(a.getName()); // Bình: a and b share the same reference
~~~

Conversely, two separate instances can represent the same row in the database:

~~~java
Customer first = loadCustomer(10L);
Customer second = loadCustomerInAnotherContext(10L);
// first == second may be false even though both correspond to customers.id = 10.
~~~

Distinguish three concepts:

| Concept | Example | Meaning When Using ORM |
|---|---|---|
| Reference identity | **a == b** | Same Java instance |
| Logical equality | **a.equals(b)** | Equal according to rules defined by the class |
| Database identity | **customers.id = 10** | Same row by primary key |

Within a **single persistence context**, JPA maintains an identity map: for the same entity type and same database identifier, lookups typically return the same managed instance. Across two different persistence contexts, you must not rely on the **==** operator.

### 2.2. Encapsulation, Constructors, and State Mutability

An entity is usually a stateful class; JPA needs a way to instantiate it, read, and write mapped attributes. A basic form:

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 120)
    private String name;

    protected Customer() { } // No-arg constructor for JPA

    public Customer(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Name must not be blank");
        }
        this.name = name;
    }

    public Long getId() { return id; }
    public String getName() { return name; }
    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Name must not be blank");
        }
        this.name = newName;
    }
}
~~~

Notes:

- A JPA entity requires a **public or protected no-arg constructor**; it does not have to expose public setters for every field.
- If mapping annotations are placed on fields as in the example, JPA uses **field access**; if placed on getters, it uses **property access**. Stay consistent per entity.
- Getters, setters, and business methods govern state validity on the Java side. Database constraints such as **NOT NULL**, **UNIQUE**, **CHECK**, and **FOREIGN KEY** are still necessary to protect data regardless of the writer.
- Entities should not by default be treated as immutable records. Immutable types like Java **record** are generally better suited for DTOs or projections, not as the default choice for JPA entities.

### 2.3. equals(), hashCode(), and Collections

Java uses **equals/hashCode** for lookups in **HashSet**, **HashMap**, and membership checks. For entities whose primary key is generated by the database after **persist**, the identifier can change from **null** to a value; if hashCode changes after the object is placed in a HashSet, the collection can misbehave.

There is no single equals/hashCode formula suitable for all entity models. You must consider transient/managed/detached lifecycles, whether a business key is immutable and unique, and ORM-generated proxies. Safe principles:

- Do not automatically include all fields and associations in equals/hashCode: doing so can trigger lazy loading, circular recursion, and hash code mutation when fields update.
- A business key is only suitable if truly **immutable and unique** within the domain.
- If comparing by auto-generated ID, handle **null IDs**, class/proxy comparisons, and keep hashCode stable across its lifecycle in hash-based collections.
- When equality rules are unclear, do not use a Set or a Map keyed by entity just to replace a list.

**List** preserves element order in Java, yet row order returned from SQL is only guaranteed with **ORDER BY**. JPA collection mappings also need proper configuration (**@OrderBy**, **@OrderColumn**) if business logic depends on ordering.

### 2.4. Data Types: null, Monetary Amounts, and Time

Java and SQL have different type systems. Type selection directly affects data correctness:

| Need | Common Java Type | Common SQL Type | Notes |
|---|---|---|---|
| Numeric ID | **Long** | **BIGINT** | Wrapper allows null before an ID is assigned |
| Quantity | **Integer/int** | **INTEGER** | Consider meaning of null; validate value domain |
| Monetary amount | **BigDecimal** | **DECIMAL/NUMERIC(p,s)** | Avoid double/float for money |
| Date (no time) | **LocalDate** | **DATE** | Carries no time zone |
| Local date-time | **LocalDateTime** | **TIMESTAMP** | Carries no offset/time zone |
| Absolute instant | **Instant** | DB-dependent, usually timezone-aware type | Standardize UTC read/write conventions |
| Status | **enum** | **VARCHAR** or DB enum type | Prefer string mapping over ordinal |
| Boolean | **Boolean/boolean** | **BOOLEAN** | Boolean wrapper can represent null |

Monetary amount example:

~~~java
BigDecimal price = new BigDecimal("19.90");
BigDecimal quantity = BigDecimal.valueOf(3);
BigDecimal total = price.multiply(quantity); // 59.70

// BigDecimal.equals also checks scale; compareTo compares numeric value.
boolean sameAmount = new BigDecimal("1.0")
        .compareTo(new BigDecimal("1.00")) == 0;
~~~

Do not write **new BigDecimal(0.1)** if you want the exact decimal value 0.1. For time values, align the meaning across business time, JDBC timezone, driver, and database column type. For enums, **@Enumerated(EnumType.STRING)** is more readable and less risky than storing ordinals: adding or reordering enum constants will not reinterpret old values as different statuses.

### 2.5. Annotations, Reflection, and Proxies

Annotations such as **@Entity**, **@Id**, **@Column**, **@OneToMany**, and **@ManyToOne** provide metadata for ORM to map classes to tables. ORM may use reflection, bytecode enhancement, and proxies for entity management and lazy loading. Therefore:

- Do not assume every retrieved object is a "plain" non-proxied instance.
- Accessing lazy associations can trigger new SQL; outside an appropriate persistence context, loading data may fail.
- Avoid calling deep association getters inside **toString()**, loggers, JSON serializers, or equals/hashCode without controlling data loading.
- **EntityManager** and persistence contexts must not be shared arbitrarily across threads; an HTTP request/task needs a clear working scope.

### 2.6. Exceptions and Resource Management

When working directly with JDBC, master **try-with-resources** to close **Connection**, **PreparedStatement**, and **ResultSet** properly, even when errors occur. With JPA, entity operations can throw runtime exceptions; SQL errors at flush/commit time can also force the transaction to roll back. Do not catch an exception and treat the transaction as still usable normally.

## 3. Database and SQL Knowledge You Need

### 3.1. Tables, Rows, Columns, and Schemas

A **table** has typed columns and data rows. **DDL** defines structure (CREATE, ALTER, DROP); **DML** mutates data (INSERT, UPDATE, DELETE); **SELECT** queries data. The example below uses syntax close to **PostgreSQL**; details for ID generation, date/time, and data types vary by DBMS.

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    placed_at TIMESTAMP WITH TIME ZONE NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE order_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES purchase_orders(id),
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(19, 2) NOT NULL CHECK (unit_price >= 0),
    UNIQUE (order_id, sku)
);

CREATE INDEX idx_orders_customer_time
    ON purchase_orders (customer_id, placed_at);
~~~

Meaning of key constraints:

- **PRIMARY KEY:** uniquely identifies each row; a table can have a composite primary key across multiple columns.
- **FOREIGN KEY:** value must reference a valid key in another table (or null if the column permits); preserves referential integrity.
- **NOT NULL:** disallows null. An empty string is still distinct from null and must be checked separately.
- **UNIQUE:** prevents duplicate values per database rules; handling of multiple nulls depends on the DBMS.
- **CHECK:** expresses a validity condition directly at the database level.
- **INDEX:** structure aiding certain lookups, filters, joins, and sorts; does not replace keys or guarantee every query is fast.

**Primary keys** often use technical IDs; **business keys** are unique domain-meaningful values such as email or order code. They can be independent: changing an email does not require changing the customer ID.

### 3.2. 1–1, 1–N, and N–N Relationships

In the model above, **one customer has many orders**. The foreign key **purchase_orders.customer_id** lives on the N side:

~~~text
customers          purchase_orders           order_items
---------          ---------------           -----------
id (PK) <--------- customer_id (FK)
                    id (PK) <---------------- order_id (FK)
                                               id (PK)
~~~

| Relationship | Common Storage Pattern | Example |
|---|---|---|
| One-to-one (1–1) | FK with UNIQUE or shared PK | User – UserProfile |
| One-to-many (1–N) | FK on the "many"-side table | Customer – PurchaseOrder |
| Many-to-many (N–N) | Join table holding two FKs | Student – Course |

If an N–N relationship has its own attributes such as **quantity**, **unit_price**, or **created_at**, treat the join table as its own business entity. **OrderItem** is not just a "link" between order and product: it carries the quantity and unit price at the time of purchase.

**Data normalization** reduces duplication and update anomalies: customer name belongs in customers, with no need to copy it into every order unless there is a business reason. However, keeping **unit_price** on each order item is appropriate because you need to record the "locked-in price", not the product's current price. Both normalization and snapshot storage must be guided by data semantics.

### 3.3. SELECT, WHERE, JOIN, and ORDER BY

SQL expresses what to retrieve in terms of datasets. Example:

~~~sql
-- Orders of customer 10, newest first.
SELECT o.id, o.status, o.placed_at
FROM purchase_orders AS o
WHERE o.customer_id = 10
ORDER BY o.placed_at DESC, o.id DESC
LIMIT 20;

-- Fetch order info along with customer name.
SELECT o.id, c.name, o.status
FROM purchase_orders AS o
JOIN customers AS c ON c.id = o.customer_id;

-- Include customers who have no orders yet.
SELECT c.id, c.name, o.id AS order_id
FROM customers AS c
LEFT JOIN purchase_orders AS o ON o.customer_id = c.id;
~~~

**INNER JOIN** keeps only matching pairs; **LEFT JOIN** keeps all left-side rows and uses null for right-side columns when there is no match. Conditions placed in **ON** vs. **WHERE** can produce different results in outer joins.

An important note: joining from one customer to many orders yields **multiple rows for one customer**. ORM can deduplicate objects in memory, yet SQL still has to read multiple rows; joining multiple collections simultaneously easily causes intermediate row multiplication.

### 3.4. GROUP BY, Aggregates, and Pagination

~~~sql
SELECT o.customer_id, COUNT(*) AS order_count
FROM purchase_orders AS o
WHERE o.status = 'PAID'
GROUP BY o.customer_id
HAVING COUNT(*) >= 2
ORDER BY order_count DESC;
~~~

**WHERE** filters rows before grouping; **HAVING** filters groups after aggregation. Common aggregate functions include **COUNT**, **SUM**, **AVG**, **MIN**, and **MAX**. Remember that COUNT(*) counts rows, whereas COUNT(column) ignores nulls.

**LIMIT/OFFSET** is convenient for small pages, yet large OFFSET values can be costly and results can shift when data is inserted/deleted. For large lists requiring continuous scrolling, consider **keyset pagination** based on a deterministic order, such as **(placed_at, id)**; always include a sufficiently deterministic ORDER BY when paginating.

### 3.5. NULL and Three-Valued Logic

SQL has **TRUE**, **FALSE**, and **UNKNOWN** in comparison predicates involving null:

~~~sql
-- Correct
SELECT * FROM customers WHERE email IS NULL;

-- Incorrect: comparing with NULL using = never returns TRUE.
SELECT * FROM customers WHERE email = NULL;
~~~

For example, **NOT IN** can return unexpected results if the subquery contains null; **NOT EXISTS** is usually clearer when expressing "no related row exists". JPA/JPQL does not eliminate SQL's null logic; generated conditions must still be understood according to the database.

### 3.6. UPDATE, DELETE, Affected Row Count, and Integrity

~~~sql
UPDATE purchase_orders
SET status = 'PAID'
WHERE id = 101 AND status = 'NEW';

DELETE FROM order_items
WHERE order_id = 101;
~~~

The WHERE condition determines which rows change; the updated row count carries business meaning. For **UPDATE ... WHERE id=? AND status='NEW'**, **0 rows** affected can mean the order does not exist or its status already changed. Many safe transaction flows rely on checking row counts rather than merely "SQL ran without error".

Deleting a row referenced by an FK may be rejected by the database. **ON DELETE CASCADE** belongs to the database, whereas **CascadeType.REMOVE** belongs to JPA; the two mechanisms live at different layers and must not be treated as equivalent. Decide data lifecycle rules before configuring cascading deletes.

### 3.7. Indexes and Execution Plans

An index supports lookups on appropriate columns (or column prefixes), yet it also incurs write and storage costs. With **INDEX(customer_id, placed_at)**, a query filtering by **customer_id** and sorting by time generally benefits; a query filtering solely on **placed_at** may not benefit similarly. The optimizer may choose a table scan if data is small or predicates have low selectivity.

When a query is slow, inspect **EXPLAIN** or **EXPLAIN ANALYZE** (where appropriate for the environment) to read the actual plan, row counts, and cost. Do not add indexes by guesswork; examine filter predicates, joins, sort orders, selectivity, and update frequency.

### 3.8. Parameterized Queries and SQL Injection Risks

External values must be passed via **parameter binding**:

~~~java
String sql = "SELECT id, name FROM customers WHERE email = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, requestedEmail);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getLong("id") + ": " + rs.getString("name"));
        }
    }
}
~~~

Never concatenate user input directly into SQL. With JPQL as well, bind parameters using **setParameter**. Parameters typically bind **values**, not table/column names or ORDER BY keywords directly; for dynamic sorting, pick from a predefined allowlist of valid fields.

## 4. JDBC Foundations to Understand What JPA Runs On

JDBC is a lower-level API than ORM. The basic flow is obtaining a connection from a **DataSource**, preparing a statement, binding parameters, running the SQL, and reading the **ResultSet**. ORM typically uses JDBC underneath to execute the SQL it generates.

Concepts to distinguish:

| JDBC | Role | Relation to JPA |
|---|---|---|
| **DataSource** | Provides Connections; typically integrates a connection pool | JPA provider obtains connections via configuration |
| **Connection** | Working session with the DB | Borrowed/returned by ORM per lifecycle |
| **PreparedStatement** | Parameterized SQL | ORM binds values before execution |
| **ResultSet** | Returned data in rows/columns | ORM transforms results into entities/DTOs |
| **autoCommit** | Controls whether each statement commits automatically | Transaction manager coordinates commit scope |

Do not keep a connection open across the entire application lifetime or share one entity manager across all requests. A connection pool manages connection resources; a **persistence context** manages entity identity/state. They are two independent concepts.

## 5. Transactions: The Unit of Business Consistency

### 5.1. Why Must Multiple SQL Statements Belong to the Same Transaction?

Transferring 100,000 VND from account A to B typically involves **debiting A** and **crediting B**. If the debit succeeds and the credit fails, the total balance is wrong. A transaction groups both into one unit: **either both complete, or both roll back**.

~~~mermaid
flowchart TD
    A["BEGIN"] --> B["Debit A"]
    B --> C["Credit B"]
    C --> D{"All valid?"}
    D -->|Yes| E["COMMIT"]
    D -->|No / error| F["ROLLBACK"]
~~~

This is why transactions should align with **a business action requiring consistency**, rather than necessarily individual repository calls.

### 5.2. ACID: Four Properties to Understand Correctly

| Property | Meaning | Example |
|---|---|---|
| **Atomicity** | Entire transaction succeeds or rolls back as one unit | Debit and credit succeed together |
| **Consistency** | A valid transaction moves data from one rule-compliant state to another | No FK/CHECK violations; business logic preserves total funds |
| **Isolation** | Governs visibility/interference between concurrent transactions | Two users updating inventory concurrently |
| **Durability** | After a successful commit, changes are persisted per DB guarantees | Committed balance is not lost if the app restarts |

**Consistency** does not mean the database automatically knows every business rule. The database enforces declared constraints; the application must protect other invariants (such as transfer logic) through proper transactional logic.

### 5.3. BEGIN, COMMIT, ROLLBACK, and Auto-Commit

In JDBC, many drivers run with **auto-commit=true** by default: each standalone statement can commit immediately. To group multiple statements:

~~~java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public void transfer(
        DataSource dataSource, long fromId, long toId, BigDecimal amount
) throws SQLException {
    if (amount == null || amount.signum() <= 0 || fromId == toId) {
        throw new IllegalArgumentException("Invalid transfer transaction");
    }

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        try {
            String debitSql = """
                    UPDATE accounts SET balance = balance - ?
                    WHERE id = ? AND balance >= ?
                    """;
            try (PreparedStatement debit = connection.prepareStatement(debitSql)) {
                debit.setBigDecimal(1, amount);
                debit.setLong(2, fromId);
                debit.setBigDecimal(3, amount);
                if (debit.executeUpdate() != 1) {
                    throw new IllegalStateException("Source account has insufficient funds or does not exist");
                }
            }

            String creditSql = "UPDATE accounts SET balance = balance + ? WHERE id = ?";
            try (PreparedStatement credit = connection.prepareStatement(creditSql)) {
                credit.setBigDecimal(1, amount);
                credit.setLong(2, toId);
                if (credit.executeUpdate() != 1) {
                    throw new IllegalStateException("Target account does not exist");
                }
            }

            connection.commit();
        } catch (SQLException | RuntimeException ex) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                ex.addSuppressed(rollbackError);
            }
            throw ex;
        }
    }
}
~~~

This example illustrates atomicity with an **accounts(id, balance)** table and a DECIMAL/NUMERIC balance column. The **balance >= amount** predicate in the UPDATE avoids the check-then-act pattern that is prone to race conditions. Production systems also need to handle lock ordering, deadlocks/retries, idempotency, and business rules; connection management depends on the transaction manager. This snippet intentionally uses raw JDBC to make the transaction visible.

### 5.4. Data Concurrency Phenomena

Suppose two transactions A and B execute concurrently:

- **Dirty read:** A sees data modified by B even though B has not committed; B rolls back, leaving A having observed uncommitted data.
- **Non-repeatable read:** A reads the same row twice and gets different values because B committed an update in between.
- **Phantom read:** A re-runs a predicate query and sees added/removed rows due to B committing.
- **Lost update:** A and B both read an old value and overwrite each other's changes without proper protection.
- **Write skew:** Two transactions both read a shared condition set, update disjoint rows, and together violate a business invariant.

Example of lost update when stock is 10:

~~~text
T1: reads stock = 10
T2: reads stock = 10
T1: computes 10 - 1, writes stock = 9, commits
T2: computes 10 - 1, writes stock = 9, commits
Result: stock = 9 even though two orders were sold (expected 8).
~~~

Conditional updates directly on the DB can avoid this case:

~~~sql
UPDATE products
SET stock = stock - 1
WHERE id = :product_id AND stock >= 1;
-- Allow selling 1 item only when updated row count = 1.
~~~

For entities read, modified in Java, and written back, you can use **optimistic locking** with a version column; if data changed, the later transaction must handle the conflict instead of silently overwriting.

### 5.5. Transaction Isolation Levels

SQL defines **READ UNCOMMITTED**, **READ COMMITTED**, **REPEATABLE READ**, and **SERIALIZABLE**. Higher isolation levels generally restrict more anomalies, at the cost of potentially increased waiting, conflicts, or operational overhead. Actual implementation depends on the database, MVCC, statement types, and locking policy.

| Isolation Level | Conceptual Understanding |
|---|---|
| **READ UNCOMMITTED** | Minimal level; standard permits observing uncommitted data |
| **READ COMMITTED** | Each statement generally sees only committed data, though two reads may differ |
| **REPEATABLE READ** | Stronger protection for repeated reads; phantom/write skew depend on DB implementation |
| **SERIALIZABLE** | Outcome of concurrent transactions must match some serial execution order; may require retry when DB detects conflicts |

Do not memorize a table like "level X always prevents anomaly Y" and apply it blindly to every DBMS. For example, PostgreSQL uses MVCC and snapshot isolation for REPEATABLE READ; other databases may use locks with different semantics. Check the **default isolation**, DB documentation, and test empirically where appropriate.

**MVCC (Multi-Version Concurrency Control)** maintains multiple data versions so concurrent reads and writes can proceed according to visibility rules. MVCC does not mean every race condition is solved; lost updates and cross-row invariants still require deliberate design.

### 5.6. Optimistic Locking and Pessimistic Locking

**Optimistic locking** fits when conflicts are relatively rare: read the entity with its version, and update only if the version has not changed.

~~~sql
UPDATE purchase_orders
SET status = 'PAID', version = version + 1
WHERE id = 101 AND version = 3;
-- 0 rows: may have been updated by another transaction.
~~~

In JPA, mark a version field:

~~~java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @Version
    private Long version;

    // Remaining business fields and mappings...
}
~~~

The JPA provider uses version to detect conflicting updates; it typically throws **OptimisticLockException** or a corresponding framework-level exception, which may surface at flush/commit. When retrying, re-run **the entire unit of work** in a new transaction, reload fresh data, and re-verify business rules; do not simply resubmit the same old object.

**Pessimistic locking** acquires a lock earlier (e.g., SQL **SELECT ... FOR UPDATE** or JPA **LockModeType.PESSIMISTIC_WRITE**). It is useful when preventing other transactions from modifying rows during processing, though it can cause blocking, deadlocks, and reduced throughput. Row locks also do not by default protect multi-row invariants or "not-yet-existing rows".

### 5.7. Deadlocks, Timeouts, and Retries

If A holds a lock on row 1 waiting for row 2, while B holds row 2 waiting for row 1, the database can detect a **deadlock** and force one transaction to roll back. Applications must allow transactions to fail, handle errors appropriately, and retry safely when warranted.

Ways to reduce risk include updating resources in a consistent order, keeping transactions short, indexing predicates properly, avoiding long network calls inside transactions, and designing operations with an **idempotency key** when clients may retry requests.

## 6. Connecting the Three Foundations to JPA

### 6.1. Mapping a Many-to-One Relationship

In SQL, each order has **customer_id**. In Java/JPA, this can be a **Customer** reference:

~~~java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(name = "placed_at", nullable = false)
    private java.time.Instant placedAt;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Version
    private Long version;

    protected PurchaseOrder() { }

    public PurchaseOrder(Customer customer, java.time.Instant placedAt) {
        this.customer = java.util.Objects.requireNonNull(customer);
        this.placedAt = java.util.Objects.requireNonNull(placedAt);
        this.status = OrderStatus.NEW;
    }

    public Customer getCustomer() { return customer; }
}

enum OrderStatus { NEW, PAID, CANCELLED }
~~~

**@ManyToOne** is an object relationship, **@JoinColumn** specifies the FK column, and **@Version** enables optimistic locking. SQL still governs actual FK and uniqueness constraints. **@Column(nullable=false)** does not replace a migration adding **NOT NULL** to an existing schema.

If adding the inverse side **Customer.orders**:

~~~java
@OneToMany(mappedBy = "customer")
private List<PurchaseOrder> orders = new ArrayList<>();
~~~

**mappedBy = "customer"** indicates that the other side owns the FK mapping. In bidirectional relationships, domain code should keep both reference sides consistent; merely adding an element to the inverse list may not update the FK as expected if the owning side remains unset.

### 6.2. Entity States and Persistence Context

| State | Meaning | Example |
|---|---|---|
| **New / transient** | New instance, not yet managed | **new Customer("An")** |
| **Managed / persistent** | Managed inside a persistence context; changes can be detected by dirty checking | **em.find(Customer.class, 10L)** |
| **Detached** | Previously managed, now outside that context | Entity after **em.detach**, **em.clear**, closing context |
| **Removed** | Marked for deletion inside the context | **em.remove(entity)** |

Example with a **resource-local JPA** transaction:

~~~java
EntityManager em = entityManagerFactory.createEntityManager();
EntityTransaction tx = em.getTransaction();
try {
    tx.begin();
    Customer customer = em.find(Customer.class, 10L); // managed
    customer.rename("New Name");                      // dirty checking
    tx.commit(); // provider flushes as needed and commits transaction
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

This example applies only when the application manages **resource-local transactions** directly. With **JTA** or frameworks like Spring, transactions are typically managed by the container/transaction manager; do not call **getTransaction()** manually on a container-managed EntityManager.

**Dirty checking** means the ORM detects changes on managed entities and can generate UPDATEs during synchronization. It is not a mechanism that auto-saves arbitrary POJOs: mutating a detached entity does not automatically generate an UPDATE in a closed context.

### 6.3. persist(), merge(), remove(), flush(), and commit()

- **persist(entity):** puts a new entity under management and schedules an INSERT; does not by default issue an INSERT immediately upon calling.
- **merge(entity):** copies state from a detached/new entity into a **returned managed instance**; the input argument itself does not become managed. When updating, understand which fields merge overwrites and business constraints.
- **remove(managedEntity):** marks for deletion; SQL DELETE may happen at flush.
- **flush():** synchronizes pending changes from the persistence context to the DB via SQL **within the current transaction**; does not mean data is committed.
- **commit():** completes the transaction (usually flushing first before committing); only after commit do changes take durable effect per DB guarantees.

~~~text
new Entity ──persist──> managed ──flush──> INSERT/UPDATE sent to DB
                           │
                           └──commit──> transaction completes

                 rollback: transaction's DB changes are undone;
                 in-memory Java object fields do not auto-"revert".
~~~

A query may trigger a flush before executing, depending on **FlushMode**, provider, and context. Primary keys using IDENTITY can also cause INSERT to happen early to obtain the ID. Thus, never reason that "only commit sends SQL"; what must be distinguished is **SQL dispatch timing** vs. **commit timing**.

Upon rollback, do not continue reusing modified entities/context as if they were clean. Open a new transaction and reload data when needed.

### 6.4. Fetching, N+1, and Actual SQL Query Count

Suppose we fetch 100 orders and access **order.getCustomer().getName()** inside a loop:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "select o from PurchaseOrder o", PurchaseOrder.class
).getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getName());
}
~~~

If the association is lazy and each order points to a different customer, the ORM may issue **1 order query + many customer queries**: a form of **N+1 query**. The exact query count depends on the data, cache, batch fetching, and provider.

For a screen needing customer names as well, choose a projection or an intentional **JOIN FETCH**:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "select o from PurchaseOrder o join fetch o.customer",
    PurchaseOrder.class
).getResultList();
~~~

Do not turn every mapping into EAGER to "fix" N+1. Choose fetched data **per use case**, inspect SQL/logs/profilers, and note that join-fetching multiple collections can multiply rows and break or complicate pagination.

### 6.5. Transaction Boundaries in Services

Place transactions around business actions requiring consistency, such as "create order + create order lines + reserve stock". In a Spring application, you can use **@Transactional** on the service:

~~~java
@Service
public class CheckoutService {
    private final OrderRepository orders;
    private final StockRepository stock;

    public CheckoutService(OrderRepository orders, StockRepository stock) {
        this.orders = orders;
        this.stock = stock;
    }

    @Transactional
    public void checkout(CreateOrderCommand command) {
        stock.reserveFor(command.items()); // must check conflicts/inventory
        orders.save(PurchaseOrder.from(command));
    }
}
~~~

This is **structurally illustrative code**, not a full implementation: **CreateOrderCommand**, **OrderRepository**, **StockRepository**, and the **from** factory are application-defined. Spring **@Transactional** is a framework mechanism outside the JPA specification. Spring's default rollback exception rules, propagation, self-invocation, and proxy invocation must be understood in production.

When a transaction involves sending emails, HTTP calls, or external payments, a single DB transaction cannot roll back side effects in external systems. You may need the **outbox pattern**, **idempotency**, or compensating workflows instead of holding a DB transaction open across network calls.

## 7. Misconceptions to Clear Before Learning Advanced ORM

| Misconception | Accurate Understanding |
|---|---|
| "Calling save means it is already committed." | Save/persist may only change managed state; SQL, flush, and commit happen at different points. |
| "Adding @Column(nullable=false) guarantees DB has NOT NULL." | Migrations/schema must actually create the constraint. |
| "A Java relationship is one column storing the whole object." | Usually an FK or a join table in the relational model. |
| "Every collection preserves the order from SELECT." | Without ORDER BY or order mapping, ordering is not guaranteed. |
| "LAZY always costs only one SQL." | Lazy access can generate additional SQL and N+1 queries. |
| "Once a transaction finishes, all objects auto-update to match DB." | Persistence contexts have their own state rules; rollback does not revert Java fields. |
| "REPEATABLE READ always prevents every race condition." | Check the database, locking, snapshots, and business invariants. |
| "@Version stops people from editing concurrently." | It detects write conflicts by version; the app still has to handle retries or errors. |
| "Cascade is how you fix FK errors on delete." | Cascade relates to entity lifecycle; delete decisions must be based on ownership and data rules. |
| "ORM means you don't need to know SQL." | Correctness and speed still require knowing JOINs, indexes, constraints, transactions, and generated queries. |

## 8. Practice Exercises Connecting Java – SQL – Transactions

### Exercise 1: Read the Model and Identify Constraints

Given the three tables **customers**, **purchase_orders**, and **order_items** above, identify:

1. Which tables sit on the "many" side of Customer–Order and Order–Item?
2. Why does **order_items.unit_price** need to be stored separately even though the system has a product table with current prices?
3. Which constraint ensures **quantity > 0**? Which constraint ensures an item cannot point to a nonexistent order?
4. When deleting a customer who still has orders, how does the database react if no cascade is configured?

Hint: FKs sit in **purchase_orders** and **order_items**; unit price is a historical snapshot; CHECK and FOREIGN KEY enforce the two conditions; the database typically rejects deleting a parent row still referenced by an FK.

### Exercise 2: Write SQL for a Screen

Requirement: return the 20 newest orders of customer 10, including order ID, placement time, line item count, and total amount computed from **quantity × unit_price**. Think about why LEFT JOIN is needed so orders with zero items still appear.

~~~sql
SELECT
    o.id,
    o.placed_at,
    COUNT(i.id) AS item_count,
    COALESCE(SUM(i.quantity * i.unit_price), 0) AS total_amount
FROM purchase_orders AS o
LEFT JOIN order_items AS i ON i.order_id = o.id
WHERE o.customer_id = 10
GROUP BY o.id, o.placed_at
ORDER BY o.placed_at DESC, o.id DESC
LIMIT 20;
~~~

In PostgreSQL, **COALESCE** replaces SUM's null when there are no items with 0; **COUNT(i.id)** evaluates to 0 for an order with no items. If order counts are very large, consider selecting the 20 orders first before aggregating to avoid computing over too many orders; evaluate with an execution plan.

### Exercise 3: Analyze Two-Transaction History

Initial stock is 1. T1 and T2 both read stock = 1, then both attempt to place an order. Compare:

**Approach A:** read stock, check in Java, finally write stock = 0.  
**Approach B:** execute **UPDATE products SET stock=stock-1 WHERE id=? AND stock>=1** and only create the order if row count equals 1.

Approach A risks letting both accept the order without locking/versioning. Approach B lets the database decide the conditional update atomically on that row; only one transaction can decrement from 1 to 0. You still must group the UPDATE and order creation in the same transaction and handle failure explicitly.

### Exercise 4: Predict SQL Execution Timing

In a resource-local JPA transaction:

~~~java
tx.begin();
Customer customer = new Customer("Lan");
em.persist(customer);
customer.rename("Lan Anh");
em.flush();
tx.rollback();
~~~

Answer: Could the entity have been INSERTed before calling flush? Does flush mean commit? After rollback, does the name value in the Java object automatically revert to "Lan"?

Answer: INSERT **could** have been sent earlier depending on the ID strategy/provider; flush is not commit; rollback cancels the transaction's DB changes, yet does not automatically revert field state in the Java object.

## 9. Roadmap for Applying This Knowledge When Learning JPA

When starting a data-persisting feature, follow this reasoning order:

1. **Describe business invariants:** what must always hold true, even with two concurrent requests?
2. **Design the schema:** tables, PK, FK, UNIQUE, NOT NULL, CHECK, and indexes aligned with actual queries.
3. **Design the object model:** which entities have distinct identity and lifecycle; which relationships need to be bidirectional; which Java types capture the right semantics.
4. **Set transaction boundaries:** which changes must commit or roll back together; when optimistic/pessimistic locking is required.
5. **Write mappings and queries:** choose persist/merge appropriately, control fetching, use parameters, avoid N+1.
6. **Observe the system:** inspect generated SQL, statement counts, row counts, query plans, rollbacks, deadlocks, and conflict behavior.

Mastering this foundation turns subsequent concepts—such as **owning side**, **cascade**, **dirty checking**, **JPQL**, **flush mode**, **entity graph**, **optimistic locking**, and **transaction propagation**—into grounded engineering decisions rather than annotations tried at random.
