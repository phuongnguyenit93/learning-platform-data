# Distinguishing JDBC, ORM, Jakarta Persistence, and Hibernate

When a Java application works with a relational database (RDBMS), the four terms **JDBC**, **ORM**, **Jakarta Persistence**, and **Hibernate** often appear together. They are closely related, yet **they are not the same kind of concept**: JDBC is a database access API, ORM is a data-mapping technique, Jakarta Persistence is the standard specification for persistence/ORM in Java, and Hibernate ORM is a framework that implements ORM capabilities and can serve as a Jakarta Persistence provider.

Understanding these boundaries properly helps you choose tools, read documentation, design the data-access layer, and troubleshoot when actual SQL does not behave as expected.

## 1. Quick overview: what question does each term answer?

| Term | Nature | Question it addresses |
| --- | --- | --- |
| **JDBC** (*Java Database Connectivity*) | Java's standard API suite for interacting with relational data sources via drivers | "How do I open a connection, send SQL, receive results, and manage transactions?" |
| **ORM** (*Object–Relational Mapping*) | A technique/solution style for mapping data between the object model and the relational model | "How do I represent and manipulate records and relationships using Java objects?" |
| **Jakarta Persistence** (formerly called **JPA**) | Standard specification and API for entity management, persistence context, queries, and relationship mapping | "What standard interfaces and behaviors must ORM providers adhere to?" |
| **Hibernate ORM** | A concrete ORM framework that is also a popular Jakarta Persistence provider | "Which software performs the mapping, tracks entities, and generates/executes SQL?" |

Points to remember: **JDBC is not an ORM**; **ORM is not the name of a library**; **Jakarta Persistence is not a complete execution engine on its own**; **Hibernate is not another name for Jakarta Persistence**.

## 2. Relationship among the four concepts in Java architecture

An application can access a database along typical paths:

```text
Path A — directly via JDBC

Java Application
    └── JDBC API (java.sql / javax.sql)
            └── DBMS JDBC driver
                    └── PostgreSQL / MySQL / Oracle / ...

Path B — using ORM with the standard Jakarta Persistence API

Java Application
    └── Jakarta Persistence API (jakarta.persistence)
            └── Hibernate ORM (an implementing provider)
                    └── JDBC + driver
                            └── Relational database

Path C — using Hibernate's native API

Java Application
    └── Hibernate API (e.g., org.hibernate.Session)
            └── Hibernate ORM
                    └── JDBC + driver
                            └── Relational database
```

The diagram illustrates common paths; not every integration mechanism has the exact same configuration. **ORM is the technique applied by Hibernate**, not a separate library layer that must be inserted between Jakarta Persistence and Hibernate. Hibernate can be invoked through the standard Jakarta Persistence API or its own API; in typical RDBMS configurations, it ultimately still uses JDBC to communicate with the database.

For example, the statement "the project uses JPA with Hibernate" means the application code primarily calls `EntityManager` from Jakarta Persistence, while Hibernate is the provider carrying out storage and queries. The statement "the project uses Hibernate" may refer to that exact setup, or to code directly using `Session` and Hibernate-specific utilities.

## 3. JDBC: working directly with SQL and tabular data

### 3.1. What does JDBC provide?

Common components:

- `DataSource` (`javax.sql`) provides connections, usually through a connection pool.
- `Connection` (`java.sql`) represents a connection to the data source; it can control `commit()` and `rollback()`.
- `PreparedStatement` sends a prepared SQL statement and binds parameters safely.
- `ResultSet` lets you read each row of a query result.
- The JDBC driver translates JDBC calls into communication suitable for the database management system.

JDBC **does not automatically know** which row in the `customers` table corresponds to which `Customer` object, or how changing the `fullName` field on an object should update the `full_name` column. The application writes SQL manually, converts types, builds objects, and decides when write statements run.

### 3.2. Example of reading data with JDBC

Suppose the database has a `customers(id, full_name)` table. The following example uses an immutable type to hold the result:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;

record CustomerView(long id, String fullName) {}

class CustomerJdbcDao {
    private final DataSource dataSource;

    CustomerJdbcDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    Optional<CustomerView> findById(long id) throws SQLException {
        String sql = "SELECT id, full_name FROM customers WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                return Optional.of(new CustomerView(
                    rs.getLong("id"), rs.getString("full_name")
                ));
            }
        }
    }
}
```

Here the programmer has full control over the SQL, reads the `ResultSet` manually, and constructs `CustomerView` directly. The `?` placeholder together with `setLong()` uses **bind parameters**; you should not concatenate user input directly into SQL strings because of SQL injection risk.

When multiple write statements must succeed or fail together, JDBC allows disabling auto-commit with `connection.setAutoCommit(false)`, then calling `commit()` on success and `rollback()` on error. Connections must be returned to the pool and connection state must be properly managed by the underlying infrastructure.

### 3.3. Strengths and costs of JDBC

JDBC fits well when you need exact SQL control, want to leverage database-specific features, run complex reports/queries, or build flows with few entities. On the flip side, if the domain has many tables and relationships, repetitive SQL and conversion code between rows and objects can grow substantially. JDBC does not by default provide an ORM's persistence context, dirty checking, or lazy loading.

## 4. ORM: the technique bridging two data models

In Java, the domain is commonly modeled with **objects**: a `Customer` has fields `id`, `fullName`, methods, and possibly a reference to a list of `Order` objects. In a relational database, data resides in **tables, rows, columns, primary keys, and foreign keys**. ORM establishes rules to connect these two worlds.

A typical mapping:

| Object model | Relational model |
| --- | --- |
| Class `Customer` | Table `customers` |
| Attribute `id` | Column `id` / primary key |
| Attribute `fullName` | Column `full_name` |
| `Customer.orders` | One-to-many relationship via foreign key |
| Reference `Order.customer` | Many-to-one relationship via foreign key |

ORM frameworks typically support this mapping via annotations, XML, or equivalent configuration. An ORM like Hibernate also provides several key mechanisms:

1. **Identity and persistence context:** tracks managed entities within a unit of work; avoids creating multiple distinct managed objects for the same identifier within the same context.
2. **Dirty checking:** detects changes on managed entities and synchronizes them into SQL statements upon flush.
3. **Relationships and fetch strategies:** manages `@ManyToOne`, `@OneToMany`, `LAZY`, `EAGER`, etc., depending on mapping and provider capabilities.
4. **Entity-model querying:** JPQL/HQL use Java entity and attribute names instead of always writing SQL against table and column names.
5. **Unit of work and synchronization:** batches changes on managed entities to synchronize with the database within appropriate transaction boundaries.

ORM **does not eliminate SQL or relational schemas**. Hibernate still emits real SQL, needs a JDBC connection, and is affected by indexes, locks, transaction isolation, and execution plans. ORM also does not guarantee automatically optimal queries: loading too many relationships, N+1 queries, or improper batching can still make an application slow.

## 5. Jakarta Persistence: the standard contract for persistence in Java

### 5.1. Specification, API, and provider

**Jakarta Persistence** is a specification in the Jakarta EE ecosystem describing the API and rules for entity management, mapping, persistence context, entity lifecycle, queries, and transactions. The older name **Java Persistence API (JPA)** is still widely used in documentation and product names such as Spring Data JPA.

Distinguish three roles:

- **Specification:** defines the required behavior and API to follow.
- **API:** the Java types imported by the application, such as `jakarta.persistence.Entity`, `EntityManager`, `EntityManagerFactory`, `Query`.
- **Provider:** the software implementing the specification, such as **Hibernate ORM** or **EclipseLink**.

Simply adding the Jakarta Persistence API to the classpath **is not enough** to have a working ORM system: you also need a provider, a driver, and appropriate connection/datasource configuration. When switching providers, code relying on the standard API is generally easier to preserve than code tied to proprietary extensions; actual portability also depends on mappings, SQL dialects, and the features used.

> **Package name note:** in modern Jakarta Persistence applications, annotations and interfaces typically belong to `jakarta.persistence.*`. Legacy JPA systems from before the namespace transition use `javax.persistence.*`. JDBC itself remains in `java.sql.*` and `javax.sql.*`; it did not change to `jakarta.sql.*`.

### 5.2. Mapping an entity with standard annotations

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

    @Column(name = "full_name", nullable = false)
    private String fullName;

    protected Customer() { } // No-arg constructor for JPA

    public Customer(String fullName) {
        this.fullName = fullName;
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public void rename(String name) {
        this.fullName = name;
    }
}
```

The mapping above requires the `customers` table to have `id` and `full_name` columns, with primary key generation compatible with the `IDENTITY` strategy of the database in use. Annotations describe the mapping; SQL generation and database reads/writes are handled by the provider.

### 5.3. EntityManager and managed changes

Assuming an `EntityManagerFactory` named `emf` has already been configured, an example of renaming a customer in a Java SE application with a **resource-local transaction**:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityTransaction;

EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Customer customer = em.find(Customer.class, 10L);
    if (customer == null) {
        throw new IllegalArgumentException("Customer not found");
    }
    customer.rename("Nguyen An");

    tx.commit(); // Provider synchronizes changes (flush) before/during commit
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

There is no hand-written `UPDATE`: the object returned by `em.find()` is **managed** in the persistence context, and the provider can detect changes to `fullName`. In container-managed transaction environments or Spring `@Transactional`, transactions are usually managed by the infrastructure; do not use the `getTransaction()` pattern to manually open transactions in a JTA/container-managed context.

Methods to distinguish:

| Jakarta Persistence API | Basic meaning |
| --- | --- |
| `persist(entity)` | Puts a new entity into the managed state to be inserted into the database upon synchronization |
| `find(Entity.class, id)` | Finds an entity by primary key; returns `null` if not found |
| `merge(entity)` | Copies state from the passed object into a managed copy and **returns the managed copy** |
| `remove(entity)` | Marks a managed entity for deletion upon synchronization |
| `flush()` | Synchronizes pending changes with the database; **does not mean commit** |
| `clear()` / `detach(entity)` | Stops managing entities in the current persistence context |

An entity can be in the *new/transient*, managed, detached, or removed state. A common pitfall is that **modifying properties on a detached entity is not automatically tracked**; `merge()` does not turn the passed-in instance itself into a managed one, but returns the corresponding managed instance. An `EntityManager` is typically tied to a single unit of work and is not safe to share arbitrarily across threads; `EntityManagerFactory` is designed to be shared and used to create `EntityManager` instances.

### 5.4. How does JPQL differ from SQL?

```java
// JPQL: Customer is the entity name; fullName is the Java property.
var customers = em.createQuery(
        "SELECT c FROM Customer c WHERE c.fullName = :name",
        Customer.class
    )
    .setParameter("name", "Nguyen An")
    .getResultList();
```

Compared to the corresponding SQL:

```sql
SELECT id, full_name
FROM customers
WHERE full_name = ?;
```

JPQL is interpreted according to the entity mapping, and the provider translates it into SQL for the specific database. Jakarta Persistence also includes the Criteria API and native SQL queries when needed. Parameters in JPQL should be bound via `setParameter()`, similar to JDBC's `PreparedStatement`.

## 6. Hibernate ORM: ORM execution framework and Jakarta Persistence provider

Hibernate ORM performs concrete tasks such as parsing mappings, building query plans, managing the persistence context, tracking entities, generating SQL, working with the JDBC driver, and synchronizing changes within transactions. Hibernate **implements the Jakarta Persistence standard** while also offering many proprietary capabilities: the `Session`/`SessionFactory` API, HQL, batching support, extended mapping features, configurable caching, and other optimization mechanisms.

An application using Jakarta Persistence with Hibernate as its provider may import only `jakarta.persistence.*` in the business layer. However, it can also use the Hibernate API directly:

```java
import org.hibernate.Session;

// sessionFactory has been configured for the same entity model and database.
try (Session session = sessionFactory.openSession()) {
    Customer customer = session.get(Customer.class, 10L);
    if (customer != null) {
        System.out.println(customer.getFullName());
    }
}
```

Here `Session` plays a role similar to an ORM session/persistence context. `SessionFactory` is typically created once and reused, while `Session` is tied to a single unit of work and must not be used concurrently from multiple threads. In many modern Hibernate versions, `Session` also exposes methods familiar from `EntityManager`; when portability is desired, prefer the standard Jakarta Persistence API.

**HQL** (*Hibernate Query Language*) is Hibernate's entity-oriented query language, closely related to JPQL but with its own extensions. You should not assume all HQL syntax is supported by every Jakarta Persistence provider. Similarly, annotations or APIs from `org.hibernate.*` can introduce coupling to Hibernate.

## 7. Comparison across common criteria

| Criterion | JDBC | ORM (concept) | Jakarta Persistence | Hibernate ORM |
| --- | --- | --- | --- | --- |
| Category | Data access API | Technique/architecture | Specification + API | Framework/implementation |
| Abstraction level | SQL, rows/columns, connection | Entities/object relationships | Entities, `EntityManager`, JPQL | Entities, `Session` or `EntityManager`, HQL/JPQL |
| Who writes the SQL? | Primarily the developer | Depends on the ORM tool | API lets provider generate SQL or run native SQL | Usually generates SQL from mappings/queries; still allows raw SQL |
| Object–table mapping | Hand-coded | Primary purpose | Standard metadata/annotations | Executes mappings and provides extensions |
| Dirty checking | Not built-in | Depends on the tool | Managed entity sync behavior per spec | Execution mechanism provided by Hibernate |
| Transaction management | `Connection`, or external infrastructure | Depends on the solution | Resource-local or JTA/container | Integrates with transactions, supports standard and native APIs |
| Portability | Common JDBC API; SQL can be DB-dependent | Cannot be evaluated independently | Standard contract across providers | Using native APIs couples more tightly to Hibernate |
| SQL control | Very direct | Depends on the ORM | Has JPQL and native SQL | Has HQL/JPQL, native SQL, fetch/batching configuration |

One cannot claim "JDBC is always faster than Hibernate" or "ORM is always better than JDBC." Performance depends on the executed SQL, indexes, network round-trips, fetch strategies, batch sizes, caching, data model, and transaction design quality.

## 8. One operation, three coding styles

For the operation "find a customer by ID," the code illustrates how the abstraction level changes:

**JDBC** — write SQL and manually map `ResultSet` to an object:

```java
String sql = "SELECT id, full_name FROM customers WHERE id = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, id);
    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            return new CustomerView(rs.getLong("id"), rs.getString("full_name"));
        }
        return null;
    }
}
```

**Jakarta Persistence** — work with entities and the standard API; the configured provider executes the query:

```java
Customer customer = entityManager.find(Customer.class, id);
```

**Hibernate native API** — work with the same entity through `Session`:

```java
Customer customer = session.get(Customer.class, id);
```

These three snippets express the same data-retrieval goal, assuming `connection`, `entityManager`, or `session` has already been initialized with proper lifecycle management. In both ORM approaches, actual SQL must still be executed by the database.

## 9. Transaction, persistence context, and connection: three things not to conflate

- **Database transaction** determines which set of operations commits or rolls back together according to database capabilities. Transactions can be controlled directly via JDBC, or via Jakarta Persistence/Hibernate/transaction management infrastructure.
- **Persistence context** is the scope that tracks managed entities. It knows object state and decides which changes need synchronization. `flush()` sends changes to the database, though the transaction can still roll back; `commit()` is the transaction confirmation boundary.
- **JDBC connection** is the communication channel to the database. An `EntityManager` or `Session` **is not equivalent** to a single fixed physical connection for its entire lifetime; how connections are acquired and released depends on the provider and configuration.

This relationship explains why modifying a field on a managed entity can lead to an `UPDATE` on commit, whereas modifying a field on a plain Java object created by JDBC does not automatically update the database.

## 10. Common misconceptions when learning Hibernate

### "Using Hibernate means no need to learn SQL"

False. Hibernate hides repetitive SQL boilerplate, but developers still need to understand `JOIN`, indexes, foreign keys, locking, transaction isolation, execution plans, and how to read SQL logs. Looping over `LAZY` associations can cause **N+1 queries**: one query fetching the main list and many separate queries fetching related data. This can be addressed with `JOIN FETCH`, entity graphs, batch fetching, or projections depending on the case, after measuring the actual SQL.

### "Having `@Entity` means the database is already connected"

False. `@Entity` only declares mapping metadata. The application still needs a provider, datasource/connection configuration, JDBC driver, and proper transaction boundaries. The schema must also exist or be created/managed through an appropriate process, typically a migration tool in production environments.

### "JPA and Hibernate are two independent frameworks and you must pick one"

Wrong at the classification level: Jakarta Persistence is a specification; Hibernate is an implementation of that specification. A project can certainly use **both the Jakarta Persistence API and the Hibernate provider together**. The main technical decision is whether to code against the standard API or also use Hibernate-specific features, alongside choosing an appropriate provider.

### "Spring Data JPA is JPA or Hibernate"

Incorrect. **Spring Data JPA** provides repository abstractions like `JpaRepository` to reduce data-access code in Spring applications. It builds on top of Jakarta Persistence; underneath, it still needs a provider such as Hibernate. A common call stack is `Service → Spring Data JPA repository → EntityManager → Hibernate → JDBC → database`.

### "LAZY attributes can be read anytime"

Not always. If an association has not been loaded and the persistence context/session is already closed, Hibernate may throw `LazyInitializationException`. Design transaction boundaries and fetch plans according to use-case needs; avoid setting `EAGER` on every relationship as a quick fix, as it can increase fetched data and query count.

### "`flush()` is the same as `commit()`"

No. `flush()` synchronizes changes to the database within the transaction context; the transaction may still be uncommitted and can roll back. SQL emission can also happen before an explicit `flush()`, depending on the operation, ID generation strategy, and flush mode. Distinguish **when SQL is sent** from **when the transaction is committed**.

## 11. Choosing an approach in real-world projects

| Situation | Suitable approach to consider | Why |
| --- | --- | --- |
| Small tool, fixed SQL queries, few entities | JDBC or a thin JDBC library | Explicit SQL, minimal mapping and lifecycle overhead |
| Service with many entities, associations, and object-based update logic | Jakarta Persistence with Hibernate provider | Reduces repetitive CRUD code, supports entity state management |
| Want to avoid coupling to a single provider's proprietary API | Write most of the persistence layer with Jakarta Persistence | Easier to switch providers within standard feature limits |
| Need special ORM features not offered by the standard | Intentionally use Hibernate extensions | Leverages specific features while accepting coupling |
| Very complex reports or aggregation queries | SQL/native queries, JDBC, or suitable projections | Easier to control SQL and result shape |
| Using Spring Boot with repositories for a typical domain | Spring Data JPA + Jakarta Persistence + Hibernate (if chosen as provider) | Repositories simplify application APIs; provider still handles ORM |

These approaches can be **combined within the same application**: use JPA/Hibernate for writes and domain entities while using JDBC or native SQL for certain reporting queries. When combining them, consistently manage transactions, caches/persistence contexts, and write/read ordering to avoid in-memory data drifting out of sync with changes made outside the ORM.

## 12. How to identify technologies when reading source code

| Signal in code | Likely in use |
| --- | --- |
| `Connection`, `PreparedStatement`, `ResultSet`, `DataSource` | Direct JDBC or JDBC-based data-access infrastructure |
| `@Entity`, `@Id`, `@OneToMany` from `jakarta.persistence` | Entity mapping per Jakarta Persistence |
| `EntityManager`, `EntityManagerFactory`, JPQL | Jakarta Persistence API |
| `Session`, `SessionFactory`, `org.hibernate.*`, HQL extensions | Hibernate-specific API or features |
| `JpaRepository`, `@EnableJpaRepositories` | Spring Data JPA (still requires a Jakarta Persistence provider) |
| SQL logs emitted by Hibernate despite no SQL in services | ORM automatically translating entity operations/queries into SQL |

**Self-check:** If code calls `entityManager.persist(new Customer("An"))` while the application configures Hibernate as its provider, which library defines the `persist` call and which component performs the write? Answer: `EntityManager.persist` belongs to the **Jakarta Persistence API**; **Hibernate ORM** is the provider handling mapping, data synchronization, and SQL execution via JDBC/driver. If `EntityManager` were replaced with `Connection`/`PreparedStatement`, the developer would have to write the corresponding SQL and mapping manually.

## Conclusion

To distinguish them accurately, keep **four layers of meaning** in mind: **JDBC = how Java communicates with a database using SQL**; **ORM = the object–relational mapping technique**; **Jakarta Persistence = the standard API/behavior contract for persistence**; **Hibernate ORM = the software implementing ORM and capable of fulfilling the Jakarta Persistence contract**. Seeing Hibernate in a system does not mean JDBC has disappeared; ORM simply sits at a higher layer and still relies on JDBC to reach the relational database.
