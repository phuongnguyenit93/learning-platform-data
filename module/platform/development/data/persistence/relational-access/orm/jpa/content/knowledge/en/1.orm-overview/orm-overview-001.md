# What Is Object–Relational Mapping (ORM) and What Problems Does It Solve?

In a Java application, developers typically work with **objects**: a `Customer` has a name, a `PurchaseOrder` has a total amount and a reference to the customer who placed the order. However, a relational database stores data in the form of **tables, rows, columns, primary keys, and foreign keys**. These two representations serve different purposes, so a conversion mechanism between them is needed.

**Object–Relational Mapping (ORM)** is a technique that binds classes and objects in a program to relational data structures, thereby supporting reading, writing, updating, and deleting data through objects. In the Java ecosystem, **JPA (Jakarta Persistence)** is a widely used specification for managing entities and mappings; **Hibernate ORM** is one of the tools that implement that specification.

The most important goal of ORM is to reduce repetitive conversion work between the object model and the relational model, while providing a consistent way to manage data whose lifecycle spans beyond a single program execution. ORM still works with relational databases and SQL; it does not make table structures, queries, or transactions unnecessary.

## 1. Why Do Objects and Tables Not Match Completely?

Suppose a sales system needs to store customers and orders. In Java code, we naturally think of two objects with a reference relationship:

```text
Customer
  id = 10
  name = "Lan"

PurchaseOrder
  id = 105
  totalAmount = 199000.00
  customer ──────────────> Customer(id = 10, name = "Lan")
```

In a relational database, the same information can be stored as follows:

**Table `customers`**

| id (PK) | name |
| --- | --- |
| 10 | Lan |

**Table `purchase_orders`**

| id (PK) | customer_id (FK) | total_amount |
| --- | --- | --- |
| 105 | 10 | 199000.00 |

The `PurchaseOrder` object holds a **reference** to `Customer`; the row in `purchase_orders` only holds the **foreign key** value `customer_id = 10`. When reading an order, the program must decide whether to load the customer as well, when to load it, and how to ensure two objects referencing the same customer remain consistent within the current working scope.

This is an example of the **object–relational impedance mismatch**.

| Perspective | Java Object Model | Relational Model |
| --- | --- | --- |
| Structural unit | Class, attribute, object | Table, column, row |
| Identity | Object reference; may have an `id` field | Primary key (`PRIMARY KEY`) |
| Association | References, collections of objects | Foreign key (`FOREIGN KEY`), join tables, `JOIN` |
| Data types | `String`, `BigDecimal`, `LocalDate`, enum... | `VARCHAR`, `NUMERIC`, `DATE`, SQL types... |
| Inheritance | `extends`, interface, polymorphism | No direct equivalent inheritance model between tables |
| Data access | Navigating through fields and methods | Selecting rows, filtering, grouping, joining tables via queries |
| Lifecycle | Created, modified, and garbage-collected in memory | Persisted across application runs |

ORM provides rules to bridge this gap. For example, an object can be mapped to a row; the `customer` attribute is mapped to the `customer_id` foreign key; the `totalAmount` attribute is converted to the `total_amount` column with an appropriate numeric type.

## 2. What Work Does an ORM Perform?

A typical ORM uses **mapping metadata** (often via annotations or configuration) to know:

1. Which class represents the data to be persisted, and which table it corresponds to.
2. Which attribute corresponds to which column, and what data types and constraints are required.
3. Which attribute is the primary key, and how the primary key is generated.
4. Which foreign key or join table corresponds to relationships between objects.
5. Which changes need to be synchronized to the database within a transaction.

High-level execution flow:

```text
Java code working with objects
        |
        v
ORM / JPA API (EntityManager or data access layer)
        |
        v
ORM reads metadata, manages entities, generates / executes SQL
        |
        v
JDBC driver
        |
        v
Relational database (tables, keys, indexes, transactions)
```

For example, the call `entityManager.find(Customer.class, 10L)` requests finding a `Customer` entity by primary key. The ORM may use data already managed in the *persistence context* or execute an SQL query equivalent to `SELECT ... FROM customers WHERE id = ?`, then convert the result row into a Java object. When the SQL query actually executes depends on the entity's state, cache, configuration, and the ORM provider.

When writing data, the ORM can generate `INSERT`, `UPDATE`, and `DELETE` statements based on entity state. The exact statements and execution timing may vary between tools or primary key generation strategies.

## 3. Problems That ORM Helps Solve

### 3.1. Reducing Boilerplate Code That Converts Data Rows into Objects

With plain JDBC, even fetching a single customer typically requires opening a statement, binding parameters, running the query, reading each column, and constructing an object:

```java
// connection is a JDBC Connection managed externally.
CustomerView customer = null;

try (PreparedStatement statement = connection.prepareStatement(
        "SELECT id, name FROM customers WHERE id = ?")) {
    statement.setLong(1, customerId);

    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            customer = new CustomerView(
                    result.getLong("id"),
                    result.getString("name")
            );
        }
    }
}

// Example target data type: record CustomerView(Long id, String name) {}
```

When a table has many columns or a query joins multiple tables, the code for reading `ResultSet`, converting types, building objects, and handling relationships grows longer. With a class mapped using JPA, the corresponding operation can be expressed concisely:

```java
Customer customer = entityManager.find(Customer.class, customerId);
```

The ORM takes care of the declared mapping. This is especially useful when an application has many entities and standard CRUD operations. JDBC remains a reasonable choice if direct control over every SQL statement is needed or when only simple data reads are performed.

### 3.2. Representing and Managing Relationships Between Entities

In Java, navigating from an order to a customer is usually `order.getCustomer()`. In the database, this operation must rely on `customer_id` and may require a `JOIN` or a separate query.

ORM lets you declare relationship types such as `@ManyToOne`, `@OneToMany`, `@OneToOne`, and `@ManyToMany`. From that metadata, the ORM knows how to link foreign keys to object references or collections. It also supports configuring **eager/lazy loading** and **cascade** rules when appropriate.

However, having relationships in code does not mean the ORM will query efficiently in every case. Accessing a lazy-loaded relationship can trigger extra SQL; loading in bulk without careful design can cause the **N+1 query** problem.

### 3.3. Tracking Changes and Synchronizing Data

An ORM like Hibernate typically manages entities inside a *persistence context*. Within that context, a managed entity has **consistent identity**: for the same entity type and the same primary key, repeated lookups usually return the same managed object instance.

When an attribute of a managed entity changes, the ORM can detect the modification (*dirty checking*) and synchronize it to the database during *flush*. For example:

```java
EntityTransaction transaction = entityManager.getTransaction();
transaction.begin();

PurchaseOrder order = entityManager.find(PurchaseOrder.class, 105L);
if (order == null) {
    transaction.rollback();
    throw new IllegalArgumentException("Order not found");
}

order.changeTotalAmount(new BigDecimal("250000.00"));
transaction.commit(); // ORM synchronizes changes according to the transaction lifecycle.
```

This snippet illustrates `EntityManager` managing transactions directly in a Java SE environment. In applications with framework- or container-managed transactions, the way transactions are started and ended differs. The example also assumes no errors occur during the operation; real application code must handle rollback and resource cleanup according to the runtime environment.

Change tracking reduces manual update statements. It applies strictly according to entity state and the persistence context; modifying a **detached** object does not automatically update the database.

### 3.4. Consistent Approach to Queries and Transactions

ORM usually comes with a consistent API for finding, saving, deleting, and querying data. In JPA, besides querying by primary key, you can use **JPQL** to write queries in terms of Java entity names and attributes:

```java
List<PurchaseOrder> orders = entityManager.createQuery(
        "SELECT o FROM PurchaseOrder o WHERE o.totalAmount >= :minimum",
        PurchaseOrder.class
    )
    .setParameter("minimum", new BigDecimal("100000.00"))
    .getResultList();
```

JPQL operates on `PurchaseOrder` and `totalAmount`, whereas SQL operates on `purchase_orders` and `total_amount`. The ORM translates the query into SQL according to the database engine and mapping. The `:minimum` parameter is passed using parameterized binding instead of directly concatenating input strings into the query.

ORM also coordinates with transactions to ensure a group of operations succeeds or fails according to database guarantees. **ACID, locks, isolation levels, and integrity constraints are still enforced by the database management system**; ORM does not replace them.

### 3.5. Supporting Portability and Maintainability

Centralizing mapping definitions makes renaming attributes, adjusting relationships, or refactoring code structure easier to control than scattering manual column-reading code across many places. JPA provides a common API, while ORM providers handle SQL differences across database systems (*SQL dialect*).

**Portability is only relative**: vendor-specific data types, native SQL statements, pagination syntax, locking, database functions, and query performance can still depend on the database management system. Likewise, ORM does not replace schema migration tools such as Flyway or Liquibase.

## 4. JPA Mapping Example: From Tables to Java Entities

Continuing the `Customer` and `PurchaseOrder` example. Suppose a PostgreSQL database has the following minimal schema:

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name VARCHAR(120) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    total_amount NUMERIC(12, 2) NOT NULL
);
```

We can map this using Jakarta Persistence as follows. The first class represents the `customers` table:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 120)
    private String name;

    protected Customer() {
        // No-arg constructor for JPA to instantiate entities.
    }

    public Customer(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

The second class represents the `purchase_orders` table and the relationship where many orders belong to one customer:

```java
import java.math.BigDecimal;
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

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(name = "total_amount", nullable = false,
            precision = 12, scale = 2)
    private BigDecimal totalAmount;

    protected PurchaseOrder() {
        // No-arg constructor for JPA.
    }

    public PurchaseOrder(Customer customer, BigDecimal totalAmount) {
        this.customer = customer;
        this.totalAmount = totalAmount;
    }

    public Long getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void changeTotalAmount(BigDecimal newAmount) {
        this.totalAmount = newAmount;
    }
}
```

Meaning of key annotations:

| Annotation | Role |
| --- | --- |
| `@Entity` | Declares the class as an entity that can be managed by JPA. |
| `@Table(name = ...)` | Explicitly specifies the corresponding table. |
| `@Id` | Identifies the entity identifier attribute. |
| `@GeneratedValue` | Declares the primary key generation strategy. |
| `@Column` | Configures the column, column name, nullability, length, or precision. |
| `@ManyToOne` | Represents that multiple orders can reference the same customer. |
| `@JoinColumn` | Specifies the foreign key column `customer_id` used for the relationship. |

Once a customer with primary key `10` exists, creating an order can be written at the object level:

```java
EntityTransaction transaction = entityManager.getTransaction();
try {
    transaction.begin();

    Customer customer = entityManager.find(Customer.class, 10L);
    if (customer == null) {
        throw new IllegalArgumentException("Customer not found");
    }

    PurchaseOrder order = new PurchaseOrder(
            customer,
            new BigDecimal("199000.00")
    );
    entityManager.persist(order);

    transaction.commit();
} catch (RuntimeException exception) {
    if (transaction.isActive()) {
        transaction.rollback();
    }
    throw exception;
}
```

This snippet is used in an **application-managed transaction** environment, where `entityManager` has been created beforehand and will be closed in an appropriate scope. It illustrates API usage, not a complete program with connection configuration.

The ORM knows that `order.customer` maps to the `purchase_orders.customer_id` column and can generate an SQL statement with equivalent semantics:

```sql
INSERT INTO purchase_orders (customer_id, total_amount)
VALUES (10, 199000.00);
```

The SQL above only illustrates the **semantic intent of the operation**; the actual SQL generated by the provider may use `?` parameters, statements to retrieve auto-generated keys, or a different column order. With the `IDENTITY` strategy, record insertion may occur early to obtain the primary key, rather than necessarily waiting until `commit`.

## 5. Distinguishing ORM, JPA, Hibernate, JDBC, and Spring Data JPA

These terms appear together in Java applications, yet they sit at different layers:

| Component | Nature | Example Responsibilities |
| --- | --- | --- |
| **ORM** | Technique/category of tools for mapping objects to relational data | Class–table and attribute–column mapping, entity lifecycle management |
| **JPA / Jakarta Persistence** | Standard specification and API for persistence in Java | `@Entity`, `EntityManager`, JPQL |
| **Hibernate ORM** | An ORM tool, and also a provider implementing Jakarta Persistence | Executing mappings, managing persistence context, generating SQL |
| **JDBC** | Low-level Java API for working with relational databases | `Connection`, `PreparedStatement`, `ResultSet` |
| **Spring Data JPA** | Repository abstraction layer built on top of JPA | `JpaRepository`, deriving queries from method names |

For example, when using `JpaRepository<Customer, Long>`, the developer is using Spring Data JPA; underneath may sit the Jakarta Persistence API, a provider such as Hibernate, and then the JDBC driver to communicate with the database. **Spring Data JPA is not another name for Hibernate**, and **JPA is not a database**.

## 6. What Does ORM Not Solve?

ORM is useful, but hiding part of the SQL can cause you to overlook actual costs. Notable limitations include:

- **Query performance still requires design:** Fetching a list of 100 orders and then accessing `getCustomer()` one by one can produce one query for orders plus many additional queries. Depending on the case, you may need `JOIN FETCH`, an entity graph, a projection query, or an appropriate separate query.
- **Lazy loading depends on context:** Accessing an unloaded relationship after the persistence context closes may fail. You must decide which data needs to be loaded within a transaction boundary.
- **Table design still matters:** Indexes, foreign keys, `NOT NULL`, data normalization, and migration strategies must be designed and managed. Annotations do not guarantee an optimal schema or valid data in every situation.
- **Transactions and concurrency do not disappear:** You must understand commit, rollback, isolation levels, and when optimistic/pessimistic locking is needed. Two users editing the same record concurrently may require `@Version` or an appropriate concurrency control mechanism.
- **ORM does not replace all SQL:** Aggregate reports, bulk data processing, database-specific queries, or operations requiring deep optimization are sometimes better suited to direct SQL, JDBC, or specialized query tools.
- **Not every object is an entity:** DTOs for APIs, display data, or report results usually do not need to—and should not—be managed as ORM entities.

Therefore, using ORM well requires understanding both the **Java model** and the **relational model**. You should inspect the generated SQL and execution plans when performance issues arise, rather than reasoning solely from the number of lines of Java code.

## 7. When Should You Use ORM, and When Should You Consider Alternatives?

| Need | Typically Suitable Approach | Reason |
| --- | --- | --- |
| Business application with many entities, relationships, and CRUD | ORM/JPA | Leverage mapping and entity state management; reduce boilerplate |
| Domain-model development with business rules tied to entities | ORM/JPA | Easy to express and operate on object relationships |
| Read-heavy reporting, selecting few columns, complex aggregations | SQL, projections, or specialized query tools | Clearer control over retrieved data and execution plans |
| Importing/exporting or bulk-updating very large datasets | JDBC batch, bulk SQL, or specialized approaches | Avoid creating and tracking too many unnecessary entities |
| Small service with only a few fixed queries | JDBC or ORM depending on context | Weigh complexity, mapping needs, and maintainability |

This is not an all-or-nothing choice. An application can use JPA for standard business workflows while using native SQL or JDBC for tasks clearly identified as needing specialized optimization.

## 8. Common Misconceptions

**"Does ORM mean you don't need to learn SQL?"** No. ORM generates and executes SQL; designing relationships, diagnosing foreign key errors, avoiding N+1, and tuning the application still require understanding SQL and the database.

**"Does one Java object always correspond to exactly one row in one table?"** That is a common case, but real mappings also include multi-table relationships, inheritance, embeddable types, and other mapping strategies. You should not treat the one-class–one-table rule as the complete definition of ORM.

**"Does calling `persist()` always issue an `INSERT` immediately?"** Not necessarily. JPA has a *flush* mechanism, and SQL execution timing depends on the provider, identifier strategy, and transaction context.

**"With ORM, will the database automatically ensure every update is correct?"** No. Data constraints, transaction design, update conflict handling, and access control remain the design responsibility of the application and database.

## 9. Core Takeaways

ORM is a **bridge between objects in a program and data in a relational database**. It solves class–table, attribute–column, and reference–foreign key mapping and reduces manual CRUD/conversion code. An ORM with entity management capabilities like Hibernate also helps track changes, manage relationships, and coordinate data synchronization with transactions.

In return, developers must be aware of the underlying SQL, entity management scope, transaction boundaries, and data-loading costs. Grasping this forms the foundation for learning subsequent JPA concepts: `@Entity`, entity states, `EntityManager`, relationships, JPQL queries, and performance optimization.
