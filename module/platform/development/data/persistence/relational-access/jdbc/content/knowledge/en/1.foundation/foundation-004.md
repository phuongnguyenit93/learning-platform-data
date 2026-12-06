# Comparing Plain JDBC, Spring JDBC, MyBatis, and ORM

**JDBC** (*Java Database Connectivity*) is Java's standard API for working with relational databases: opening connections, sending SQL, passing parameters, processing results, and managing transactions. When building a Java application, you can use JDBC directly or layer a library on top of it to reduce boilerplate and structure data access.

In the **Foundation** chapter, this lesson compares four common options: **Plain JDBC**, **Spring JDBC**, **MyBatis**, and **ORM** (illustrated using **JPA/Hibernate**). The goal is to understand what each tool handles for you, what the developer remains responsible for, and how to choose an approach based on the application's data model and query patterns.

After this lesson, you will be able to:

- Explain the relationship between JDBC, data access frameworks, and the JDBC driver.
- Compare SQL control, how data rows map to Java objects, and how transactions are managed.
- Read the same query written with all four approaches.
- Distinguish JPA from Hibernate, Spring JDBC from Spring Data JDBC, and MyBatis from ORM.
- Choose an implementation approach for CRUD, reporting queries, complex relationships, and performance-sensitive systems.

## 1. JDBC Is the Underlying Layer, Not Just One Way to Write a DAO

In typical Java applications using a relational database, different libraries can all go through the JDBC driver to communicate with the database:

```text
                        JAVA APPLICATION
                               |
          +--------------------+--------------------+
          |                    |                    |
      Plain JDBC          Spring JDBC       MyBatis or ORM
          |                    |                    |
          +--------------------+--------------------+
                               |
                           JDBC API
                               |
                          JDBC driver
                               |
                     Relational database
```

This diagram illustrates a common deployment model; it does not imply every ORM system has only a single internal communication path. The components hold distinct responsibilities:

- **JDBC API** defines types such as `Connection`, `PreparedStatement`, `ResultSet`, and `SQLException`.
- **JDBC driver** implements the protocol and rules of a specific database, such as PostgreSQL or MySQL.
- **Spring JDBC** provides templates to execute JDBC calls and close resources consistently.
- **MyBatis** binds developer-written SQL to mapper methods and Java objects.
- **ORM** maps an object model and relationships between objects to relational data; in Java, JPA/Hibernate is a very common combination.

Because all of them can run over a JDBC driver, switching from plain JDBC to an ORM **does not remove** the need to understand SQL, indexes, transactions, locks, and query execution plans. It changes where SQL is written and who manages object state.

## 2. Quick Comparison Table

| Criterion | Plain JDBC | Spring JDBC | MyBatis | ORM (JPA/Hibernate) |
|---|---|---|---|---|
| Who writes everyday SQL? | Developer | Developer | Developer, via mappers | Framework generates SQL for most CRUD; JPQL/native SQL when needed |
| Who maps `ResultSet`? | Developer | `RowMapper` or callback supplied by developer | MyBatis via result mapping | ORM via entity metadata |
| Managing `Connection` and statements | Managed manually or via helpers | Template manages within operation scope | `SqlSession` or Spring integration manages | `EntityManager` and transaction manager manage |
| Tracks entity changes? | No | No | Not under JPA's persistence context model | Yes, for managed entities with dirty checking |
| Relationships across tables | Manual JOINs and manual assembly | Manual JOINs and manual assembly | Result maps, nested mapping, nested select | Relationship annotations, fetch plans, and queries |
| Complex SQL control | Very direct | Very direct | Very direct, with dynamic SQL | Possible, but requires understanding JPQL/native queries, fetching, and generated SQL |
| Initial complexity | Few dependencies, lots of manual code | Usually concise in Spring apps | Requires configuring mappers and mappings | Requires entity models, lifecycle, and persistence context understanding |
| Common pitfalls | Resource leaks, boilerplate, SQL injection | Wrong mapping or query, misconfigured transactions | Wrong mapper, unsafe dynamic SQL, N+1 from nested selects | N+1, over-fetching, unexpected flushes, entity lifecycle update bugs |
| Best fit | Small apps, foundational libraries, specialized operations | Transparent SQL, CRUD and reporting, Spring apps | Many SQL queries actively tuned | Domain models rich in relationships and entity lifecycles |

This table is a guide, not a performance ranking. **No tool is inherently fastest for every query**: the actual SQL sent, indexes, result size, round-trip count, connection settings, and how the framework is used usually matter far more than the library name.

## 3. Same Requirement, Four Ways to Read Data

Suppose a product management application has the following table. The table creation syntax is illustrative SQL; column types and key generation should be adapted to your DBMS:

```sql
CREATE TABLE products (
    id       BIGINT PRIMARY KEY,
    name     VARCHAR(200) NOT NULL,
    price    DECIMAL(12, 2) NOT NULL,
    version  BIGINT NOT NULL DEFAULT 0
);
```

Requirement: **find a product by ID**, returning its name, price, and record version. `price` uses `BigDecimal` to preserve decimal precision matching `DECIMAL`. Use `DataSource` instead of hardcoding URLs/passwords in the DAO; production applications normally supply `DataSource` via configuration and a connection pool.

### 3.1. Plain JDBC: Direct Control Over the Entire Lifecycle

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

record Product(long id, String name, BigDecimal price, long version) {}

public final class PlainJdbcProductDao {
    private final DataSource dataSource;

    public PlainJdbcProductDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<Product> findById(long id) throws SQLException {
        String sql =
                "SELECT id, name, price, version FROM products WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setLong(1, id);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                return Optional.of(new Product(
                        rs.getLong("id"),
                        rs.getString("name"),
                        rs.getBigDecimal("price"),
                        rs.getLong("version")));
            }
        }
    }
}
```

**Distinguishing traits of plain JDBC:** the code explicitly acquires and closes `Connection`, creates `PreparedStatement`, binds parameters, calls `executeQuery()`, iterates `ResultSet`, and converts SQL columns to Java fields.

Its advantage is minimal abstraction and clear visibility into the SQL being executed. The cost is that every DAO repeats resource closing, error handling, `NULL` handling, and transaction wiring. When a business operation spans multiple SQL statements, you must **pass the same `Connection`** to all statements within the transaction; having each DAO method grab a new connection can break transaction boundaries.

`PreparedStatement` uses `?` for input **values**, preventing direct concatenation of user input into SQL. The `?` placeholder cannot replace table or column names; dynamic identifiers must go through an allowlist.

### 3.2. Spring JDBC: Still Writing SQL, Less JDBC Boilerplate

Spring JDBC provides `JdbcTemplate` and `NamedParameterJdbcTemplate`. The template executes SQL, integrates with Spring's connection acquisition mechanism, manages statements/result sets, and translates common JDBC errors into the `DataAccessException` hierarchy.

```java
import java.util.List;
import java.util.Map;
import java.util.Optional;
import javax.sql.DataSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;

public final class SpringJdbcProductDao {
    private final NamedParameterJdbcTemplate jdbc;

    public SpringJdbcProductDao(DataSource dataSource) {
        this.jdbc = new NamedParameterJdbcTemplate(dataSource);
    }

    public Optional<Product> findById(long id) {
        String sql =
                "SELECT id, name, price, version FROM products WHERE id = :id";

        List<Product> rows = jdbc.query(
                sql,
                Map.of("id", id),
                (rs, rowNum) -> new Product(
                        rs.getLong("id"),
                        rs.getString("name"),
                        rs.getBigDecimal("price"),
                        rs.getLong("version")));

        return rows.stream().findFirst();
    }
}
```

Here `Product` is the `record` declared in the plain JDBC example. This method returns `Optional.empty()` when no row is found. If you use `queryForObject()` to fetch a single record, note that the API throws an exception if the result is empty or does not match the expected single row.

**Distinguishing traits of Spring JDBC:** SQL is still authored by the developer; results are still explicitly mapped via a `RowMapper`; the template eliminates repetitive JDBC resource boilerplate. In a Spring application, `@Transactional` combined with a properly configured transaction manager for the `DataSource` allows multiple template calls to participate in one transaction.

**Spring JDBC is not Spring Data JDBC.** Spring JDBC is the API set for JDBC operations using templates/callbacks. Spring Data JDBC is a separate project providing repositories and aggregate mapping in its own way; do not treat the two names as the same library.

### 3.3. MyBatis: SQL-Centric, Mapper Links SQL to Java

MyBatis lets you attach queries to an interface using annotations or XML mappers. The framework binds parameters, runs the SQL, and maps the results. For many systems with complex SQL or a need to control queries upfront, this keeps SQL close to business methods without manually iterating `ResultSet`.

Suppose `ProductRow` is a JavaBean with a no-arg constructor, properties `id`, `name`, `price`, `version`, and complete getters/setters:

```java
import java.math.BigDecimal;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

@Mapper  // When using MyBatis-Spring integration
public interface ProductMapper {
    @Select("""
            SELECT id, name, price, version
            FROM products
            WHERE id = #{id}
            """)
    ProductRow findById(@Param("id") long id);

    @Update("""
            UPDATE products
            SET price = #{price}, version = version + 1
            WHERE id = #{id} AND version = #{expectedVersion}
            """)
    int updatePrice(
            @Param("id") long id,
            @Param("price") BigDecimal price,
            @Param("expectedVersion") long expectedVersion);
}
```

**Distinguishing traits of MyBatis:** SQL is clearly visible in `@Select`/`@Update` or XML files; `#{id}` is bound by MyBatis as a `PreparedStatement` parameter. For complex structures, you can declare a `resultMap` to map column names, nested objects, and one-to-many relationships; XML mappers also support conditional tags, loops, and dynamic SQL.

MyBatis **is not an ORM under JPA's persistence context model**: fetching a POJO, mutating its fields, and ending the method **does not automatically** update the database. You must execute an explicit `UPDATE` (or call an update mapper). Relationships can be mapped via result maps or multiple queries, without JPA's dirty checking/unit-of-work mechanism.

MyBatis manages `SqlSession` and transactions independently by default. When integrating with Spring, `SqlSessionTemplate`/MyBatis-Spring is normally used to join Spring transactions; avoid opening and committing separate sessions outside that mechanism if you want a unified transaction.

**Be careful with dynamic SQL:** `#{value}` performs parameter binding; `${value}` interpolates text directly into SQL and can cause SQL injection if the value comes from a user. For column names or sort directions, choose from an allowlist.

### 3.4. ORM: Working Through Entities and a Persistence Context

ORM (*Object-Relational Mapping*) maps Java classes/objects to tables/rows and can manage entity state and relationships. In Java:

- **JPA** (*Jakarta Persistence*) is the API and mapping specification.
- **Hibernate ORM** is a popular JPA implementation that also provides its own extension APIs.
- **Spring Data JPA** provides a repository layer built on JPA; it is not synonymous with JPA itself or Hibernate.

Example entity corresponding to the `products` table:

```java
import java.math.BigDecimal;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "products")
public class ProductEntity {
    @Id
    private Long id;

    @Column(nullable = false, length = 200)
    private String name;

    @Column(nullable = false, precision = 12, scale = 2)
    private BigDecimal price;

    @Version
    private long version;

    protected ProductEntity() {} // JPA requires a no-arg constructor

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }
}
```

The snippet above uses **application-assigned IDs** to match the illustrative DDL. If the database generates keys automatically, you can use `@GeneratedValue` with an appropriate strategy and update the DDL accordingly.

In a Spring service configured with JPA and a transaction manager:

```java
import java.math.BigDecimal;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductPriceService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void changePrice(long id, BigDecimal newPrice) {
        ProductEntity entity = entityManager.find(ProductEntity.class, id);
        if (entity == null) {
            throw new IllegalArgumentException("Không tìm thấy sản phẩm");
        }
        entity.setPrice(newPrice);
        // The entity is managed; the ORM will synchronize changes on flush.
    }
}
```

**Distinguishing traits of ORM:** `EntityManager.find()` loads the entity into the *persistence context*. While an entity is **managed**, field changes can be detected by the ORM via *dirty checking* and translated into SQL `UPDATE` during *flush*, typically before the transaction completes. Not every setter call emits SQL immediately. For **detached** objects or outside a valid transaction, the write mechanism and timing differ.

The `@Version` annotation enables JPA *optimistic locking*: when two transactions modify the same entity version, the later write can be rejected with a conflict exception. This requires a transaction and proper exception handling at the service layer. JPA also supports JPQL, the Criteria API, and native SQL for queries that are awkward to express solely by navigating entities.

## 4. Transaction Mechanisms and Resource Management

A major difference lies in who creates the transaction boundary. **A transaction belongs to the relevant database connection/session, not to an individual DAO method.**

| Tool | Common Management Approach | What Must Be Checked |
|---|---|---|
| Plain JDBC | `setAutoCommit(false)`, `commit()`, `rollback()` on the same `Connection` | All statements in the business operation use the exact same connection |
| Spring JDBC | `@Transactional` with an appropriate transaction manager | Templates use the same data source managed by the transaction manager |
| MyBatis | `SqlSession`/commit; or MyBatis-Spring with `@Transactional` | Do not open separate sessions/commits that break transaction boundaries |
| JPA/Hibernate | `EntityTransaction`, JTA, or framework transaction manager | Entity is managed, flush timing, optimistic locking errors |

Manual JDBC example:

```java
try (Connection connection = dataSource.getConnection()) {
    boolean originalAutoCommit = connection.getAutoCommit();
    connection.setAutoCommit(false);
    try {
        // Send multiple PreparedStatements on the same connection.
        // Example: insert order and its order_item rows.
        connection.commit();
    } catch (SQLException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    } finally {
        connection.setAutoCommit(originalAutoCommit);
    }
}
```

This skeleton illustrates transaction boundaries: SQL statements and business checks must be added inside the `try` block. In real applications, restoring connection state must also follow the connection pool/transaction manager policy, and cases where the connection becomes unusable after a severe error must be handled.

With Spring, `@Transactional` usually takes effect only when calls pass through the configured proxy/transaction interceptor. A direct internal method call within the same object may bypass the proxy; do not assume the annotation guarantees a transaction in every context.

With ORM, distinguish:

- **Persistence context** holds managed entities and tracks state within a defined scope.
- **Flush** synchronizes changes into SQL, which does not mean the transaction has been committed yet.
- **Commit** finalizes the transaction if successful; constraint errors or version conflicts can surface at flush/commit time.
- **Lazy loading** may require an active persistence context/session to load unfetched relationships.

## 5. How CRUD Changes Across the Four Approaches

Consider the operation "update product price if the record is still at the version the user read":

```sql
UPDATE products
SET price = ?, version = version + 1
WHERE id = ? AND version = ?
```

- **Plain JDBC:** prepare the SQL manually, bind three parameters, then inspect `executeUpdate()`; `0` rows usually means the record does not exist or the version changed.
- **Spring JDBC:** run the same SQL with `jdbcTemplate.update(...)` or `namedParameterJdbcTemplate.update(...)`; still check the affected row count.
- **MyBatis:** place SQL in a mapper, bind with `#{...}`, and have the method return an `int` row count; the application handles conflicts explicitly.
- **JPA/Hibernate:** load a managed entity with `@Version` and update the price; the ORM can generate an `UPDATE` with a version condition and throw a conflict exception if the row count does not match.

Note that the exact SQL generated by JPA depends on the provider, mapping strategy, and flush timing; if the application runs a direct **bulk JPQL update**, dirty checking and optimistic locking for individual managed entities do not behave the same way as modifying regular entities. Separate version control must be designed for bulk statements when needed.

For **creating records**, JDBC/Spring JDBC/MyBatis typically require specifying how to obtain driver- or mapper-generated IDs. JPA has `@GeneratedValue` and lets the provider manage IDs according to the configured strategy, which must align with the database's key generation mechanism. For **deleting records**, a manual `DELETE` makes the `WHERE` condition easy to control; an ORM may also trigger cascade rules, orphan removal, or declared relationship constraints, so always inspect the actual generated SQL.

## 6. Table Relationships and the N+1 Problem

Suppose there are 100 orders and each order references a customer. If the application loads the order list and then queries once per customer, it can execute **1 + 100 SQL queries**. This is commonly called the *N+1 queries* problem.

- JDBC/Spring JDBC: if a developer writes a loop calling a DAO to look up customers, N+1 still occurs. You can use a JOIN or a `WHERE id IN (...)` query and group results.
- MyBatis: nested selects in result maps or mapper loops can cause N+1; a JOIN with a result map or batched query usually cuts round-trips.
- ORM: lazily loaded relationships accessed one by one easily trigger N+1; you can choose `JOIN FETCH`, entity graphs, batch fetching, or projections depending on context.

**Lazy loading is not automatically bad; eager loading is not automatically good.** Over-fetching data, JOINs multiplying rows for one-to-many collections, and pagination over JOIN fetches can all cause other problems. What matters is defining the **data-fetching plan** per use case, measuring SQL query counts, and checking result sizes.

ORM shines when managing an *aggregate* of multiple entities with many state changes in one transaction. For read-only dashboards aggregating thousands of rows across multiple JOINs, DTOs/projections or custom SQL are often easier to reason about than loading full entity graphs.

## 7. Performance: Guided by Actual SQL and Behavior

A common myth is "plain JDBC is always faster than ORM" or "ORM automatically optimizes everything." Both claims are overly simplistic. Performance is shaped by:

1. **The SQL query and execution plan:** indexes, scanned rows, JOINs, filter predicates, and sorting.
2. **Round-trip count:** 1 well-shaped query versus 101 unintended small queries.
3. **Rows/columns transferred:** querying only needed columns is usually lighter than loading entire entities.
4. **Transactions and locking:** connection/lock hold duration, deadlocks, and isolation levels.
5. **Batching:** grouping multiple writes can reduce round-trips, though activation differs across frameworks/drivers.
6. **Caches and persistence context:** can avoid duplicate queries within an appropriate scope, but do not replace an application-level caching strategy.

With JDBC, SQL and `ResultSet` lifecycle control are explicit, at the cost of manual mapping and batching. Spring JDBC trims boilerplate around the same SQL. MyBatis supports tuning hand-written queries, though dynamic SQL and result mappings need careful review. ORM can cut business-layer code volume, provided you understand fetch plans, flushing, caching, cascades, and inspect generated SQL.

A sound evaluation process: use the **same dataset and output requirements**, enable safe SQL logging, measure query/transaction times, inspect `EXPLAIN` or database profiling tools, and test throughput under concurrent requests. Never draw conclusions solely from Java line counts or unrealistic single-threaded benchmarks.

## 8. Choosing Tools by System Profile

| Context | Often Suitable Option | Why |
|---|---|---|
| Learning JDBC or writing a small infrastructure module with few queries | Plain JDBC | Makes connections, statements, result sets, and transactions transparent |
| Spring application with straightforward SQL or custom reports | Spring JDBC | Keeps SQL clear and reduces boilerplate |
| SQL-centric system with many dynamic or complex queries | MyBatis | Mappers hold directly tuned SQL and bind cleanly to DTOs |
| Complex domain app with rich entities/relationships and state transitions | JPA/Hibernate | Persistence context, relationship mapping, and dirty checking cut manual work |
| Service with both entity CRUD and specialized reporting SQL | Combine ORM with Spring JDBC/MyBatis when clearly justified | Uses the right tool per query; requires aligned transactions and data ownership |

You do not have to pick a single tool for an entire product. For instance, a service might use JPA for order lifecycles and `JdbcTemplate` for analytical queries. Mixing them requires aligning the transaction manager, sharing the same data source, and accounting for loaded entity state when direct SQL modifies data while a persistence context still holds stale copies.

**Choosing by concrete criteria:**

- If the team needs **exact SQL control**, complex reporting tables, and DTO mapping: Spring JDBC or MyBatis can be easier to maintain.
- If the business centers on **long-lived objects within a transaction and relationships among many entities**: JPA/Hibernate provides useful mechanisms.
- If the goal is to **understand or debug how applications access an RDBMS**, you need to understand JDBC even when production code uses higher-level frameworks.
- If the application has few queries and does not use Spring, plain JDBC may suffice; add a framework only when its benefits outweigh configuration and learning costs.

## 9. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Concatenating user input into SQL | SQL injection, escaping bugs | Parameter binding: `?`, `:name`, `#{name}`, or JPQL parameters |
| Each DAO method acquires its own connection for a multi-step transaction | Changes may commit independently and fail to roll back together | Establish transaction boundaries at the service layer |
| Assuming `@Transactional` works on every call | Operations may run outside the expected transaction | Verify proxy/interceptor behavior and transaction manager |
| Assuming MyBatis auto-saves after mutating a POJO | Database data remains unchanged | Call mapper `INSERT/UPDATE/DELETE` explicitly |
| Assuming all JPA entities are managed | Changes to detached objects do not flush as expected | Understand entity lifecycle and use appropriate transactions |
| Relying solely on `SELECT` before `INSERT` for uniqueness | Race condition across concurrent requests | Enforce `UNIQUE` constraint in the database and handle errors |
| Treating `FetchType.EAGER` as a cure-all for N+1 | Can load excessive data or add heavy JOINs | Design fetch plans per use case |
| Overwriting records without checking version | Lost update under concurrent writes | Version condition in SQL or JPA `@Version` |
| Choosing ORM to avoid learning SQL | Hard to spot N+1, missing indexes, heavy queries | Observe generated SQL and execution plans |
| Concluding MyBatis/JPA is always faster or slower than JDBC | Misplaced optimization | Benchmark with real data, concurrency, and drivers |

Every framework still requires rules for handling `NULL`, date/time types, decimals, transactions, pagination limits, access security, and database constraints. They do not replace schema design or access control.

## 10. Tool Selection Exercises

**Scenario A — Reporting:** You need monthly revenue reports using multiple `JOIN`s, `GROUP BY`, and returning a flat DTO. You want code readers to see the complete SQL. Explain why Spring JDBC or MyBatis is a logical fit, and how JPA can still handle it via projections/native queries.

**Scenario B — Orders:** When a user confirms an order, the system updates order status, inserts multiple line items, and updates related values. Define transaction boundaries, rollback behavior, and concurrent edit conflict scenarios. Compare explicit SQL against managed entities.

**Scenario C — N+1:** A page displaying 50 orders with customer names executes 51 SQL queries. Propose at least two ways to reduce round-trips. Why is this problem not unique to ORM?

**Scenario D — Migrating tools:** A project uses `JdbcTemplate` and wants to move part of it to Hibernate. What changes must be planned for mapping, entity lifecycle, transactions, testing, and SQL observability? Can reporting DAOs stay on Spring JDBC?

**Scenario E — Code reading:** In MyBatis, distinguish `#{sortColumn}` from `${sortColumn}` when building dynamic `ORDER BY`. Why should column names be mapped from an application-layer allowlist?

## 11. Summary

Plain JDBC lets you write and manage almost every detail of database access. Spring JDBC keeps SQL authoring while removing much of the boilerplate. MyBatis puts SQL and mappings into mappers. JPA/Hibernate shifts the focus to entities, relationships, and the persistence context while generating SQL for many CRUD operations. Whichever option you choose, **the actual SQL executed, transactions, indexes, query count, and data constraints** still govern system correctness and efficiency.

The best practice is to implement **the same use case** with multiple approaches, inspect the actual SQL executed, and test behavior when a record is missing, a constraint fails, or two sessions update concurrently. That grounds tool selection in data needs rather than framework popularity alone.
