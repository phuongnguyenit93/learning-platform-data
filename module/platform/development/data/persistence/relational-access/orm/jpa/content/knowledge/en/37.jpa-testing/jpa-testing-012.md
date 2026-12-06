# Using a Real DBMS in a Container When Equivalent Behavior Is Required

In **Jakarta Persistence (JPA)**, a test using an in-memory database can pass while the application fails when deployed to PostgreSQL, MySQL, Oracle, or SQL Server. The root cause is not necessarily in the Java entity code. It can stem from **SQL dialect, data types, schema structure, constraints, collation, transaction isolation, locking, ID generation, and driver behavior**.

For instance, an entity storing a JSON attribute into a PostgreSQL `jsonb` column may run properly on real PostgreSQL yet cannot be fully verified with H2 compatibility mode. A test exercising `@Version` or `PESSIMISTIC_WRITE` against an emulated database can also miss locking behaviors that the production DBMS enforces.

Therefore, when the requirement is **behavior equivalent to the deployed database**, the practical approach is running **that exact DBMS inside an isolated container** and pointing JPA integration tests at it. In Java, **Testcontainers** is a widely used library for orchestrating this workflow from JUnit and test frameworks.

> **Principle:** Choose the test database based on **what you need to prove**, not which database boots fastest. In-memory DBs suit certain fast checks; a real containerized database fits when DBMS behavior affects correctness. Containers improve production similarity, yet **do not automatically yield complete production parity**.

This lesson belongs to the **JPA Testing** chapter of **Data Persistence Relational Access ORM JPA**. It covers why real databases are needed, choosing test granularity, configuring Testcontainers with Java SE/JUnit and Spring Data JPA, running migrations, verifying mappings/constraints/queries, transactions and concurrency, managing containers in CI, stabilizing tests, and distinguishing “same DBMS” from “same operational environment.”

---

## 1. First: What Does Equivalent Behavior Mean?

Two DBMSs both supporting JDBC and SQL do not behave identically everywhere. **Equivalent behavior** should be scoped to a set of observable application requirements.

For example, if production uses PostgreSQL 16, a JPA test suite may need to verify:

- Mapping `BigDecimal` to `NUMERIC(14, 2)` does not lose precision outside defined policy.
- `@Enumerated(EnumType.STRING)` reads and writes under the expected type and collation.
- Foreign keys and unique constraints hold on the schema built by migrations.
- Native SQL using `jsonb` or `ON CONFLICT` executes cleanly.
- JPQL `JOIN FETCH` and pagination generate dialect-compatible SQL.
- `@Version` detects stale updates.
- `PESSIMISTIC_WRITE` exhibits valid lock and timeout semantics.
- Concurrent transactions cannot read uncommitted changes when isolation disallows it.
- Timestamp, timezone, case sensitivity, and index behaviors match expectations.

These are distinct goals; the test suite should clearly identify which goal each test proves.

### 1.1. Equivalence Has Multiple Dimensions

| Dimension | Question | How Does a Matching DBMS Container Help? |
| --- | --- | --- |
| **SQL dialect** | Does provider-generated SQL execute? | Very helpful |
| **Data types** | Are JSON, UUID, DATE, NUMERIC right? | Very helpful |
| **Schema / constraints** | Do FK, UNIQUE, CHECK, indexes work? | Very helpful if real migrations run |
| **Transactions / locking** | Do isolation, deadlocks, timeouts work? | Helpful with multi-connection tests |
| **Driver / JDBC** | Parameter binding, generated keys, batching? | Helpful with matching driver/config |
| **Performance** | Will query p95 match production? | Only partially representative |
| **Infrastructure** | Replication, failover, proxies, TLS, pooling? | Not automatically equivalent |
| **Data volume** | Is the query plan right at 100M rows? | Not if container holds only a few rows |
| **Operational security** | Roles, grants, RLS, secrets? | Needs explicit setup to test |

A matching database image solves only **some** dimensions in this table.

### 1.2. “Runs Correctly” and “Runs Fast” Are Two Separate Conclusions

An integration test verifies that JPQL executes and returns accurate rows. It does not necessarily prove SQL performance matches production.

Evaluating performance requires realistic data volumes, index statistics, hardware sizing, DB tuning, concurrency levels, network layout, and cache state. Container integration tests are primarily tools for **correctness and behavioral compatibility**.

## 2. Why Can H2 / In-Memory DBs Produce False Passes?

H2, HSQLDB, Derby, and lightweight DBs still have their place. Yet when production runs a different DBMS, they can differ in:

- SQL dialect and built-in functions.
- `IDENTITY`, sequences, and auto-increment behavior.
- `UUID`, `JSON`, `JSONB`, arrays, enums, and timestamps.
- Implicit type coercion rules.
- Boolean column types.
- String lengths, numeric precision, and scale.
- Identifier case sensitivity, quoting, and reserved words.
- Collation and string comparison rules.
- `UNIQUE` constraint behavior with `NULL`.
- Deferred constraints, `CHECK`s, and foreign keys.
- Isolation levels, locking, and deadlock behavior.
- Transactional DDL.
- Query optimizer, execution plans, and indexes.
- Stored procedures and native SQL.
- How the JDBC driver returns generated keys.

### 2.1. Compatibility Mode Does Not Turn H2 Into PostgreSQL

Example:

```properties
spring.datasource.url=jdbc:h2:mem:testdb;MODE=PostgreSQL
```

Compatibility mode helps emulate some syntax and semantics, yet **does not run the PostgreSQL engine**.

Features like `jsonb` operators, row-level security, PostgreSQL locking, and query planning must be tested on real PostgreSQL if they are part of the application's contract.

### 2.2. Identical JPQL Produces Different SQL

A JPA provider translates:

```jpql
SELECT p
FROM Product p
WHERE p.active = true
ORDER BY p.id
```

into dialect-specific SQL:

```text
JPQL
   |
   +-- Hibernate + H2 dialect -> SQL for H2
   |
   +-- Hibernate + PostgreSQL dialect -> SQL for PostgreSQL
   |
   +-- EclipseLink + Oracle platform -> SQL for Oracle
```

An H2 test exercises a different SQL path than production.

### 2.3. Native Queries Are Usually a Strong Signal

If code runs:

```sql
SELECT id
FROM events
WHERE payload @> '{"type":"PAYMENT"}'::jsonb;
```

that is PostgreSQL-specific syntax. H2 cannot verify behavioral equivalence for it.

### 2.4. Should H2 Be Eliminated Completely?

Not necessarily. You can stratify tests into tiers:

- Pure Java unit tests needing no database.
- Fast JPA smoke tests using an in-memory DB if scoped carefully and differences are accepted.
- Database contract/integration tests targeting the production DBMS in a container.
- Performance, failover, and replication tests in dedicated environments.

**Do not make a fast shortcut tool the sole guarantee for production quality.**

## 3. When Should You Choose a Real DBMS in a Container?

Strong indicators to use one:

1. Use of **native SQL** or DBMS-specific functions.
2. **Flyway/Liquibase migrations** needing verification against the target DBMS.
3. Mappings using **JSON/JSONB, UUID, ARRAY, enums, custom types, or sequences**.
4. Verification of **FKs, UNIQUEs, CHECKs, generated columns, or partial indexes**.
5. **Concurrency**, optimistic/pessimistic locking, or transaction isolation tests.
6. Logic sensitive to **collation, time zones, or decimal precision**.
7. Sensitivity to **schemas/catalogs** or identifier quoting.
8. Verifying provider-generated SQL against the real driver and dialect.
9. Testing **stored procedures, views, or triggers**.
10. Bugs that previously surfaced only against the production DB.
11. Testing **migration-built schemas** rather than JPA auto-generated DDL.
12. Pre-validating upgrades of the JPA provider, JDBC driver, or DBMS version.

### 3.1. When Is a Container Overkill?

A pure domain test:

```java
@Test
void subtotalIsQuantityTimesPrice() {
    OrderLine line = new OrderLine(
        3,
        new BigDecimal("19.50")
    );

    assertEquals(
        new BigDecimal("58.50"),
        line.subtotal()
    );
}
```

does not need PostgreSQL running. Booting a real DB slows tests down without adding confidence to pure Java arithmetic.

### 3.2. Categorizing by Question

| Test Question | Appropriate Choice |
| --- | --- |
| Does the domain method calculate accurately? | Unit test |
| Does basic mapping bootstrap? | Fast JPA test or real DB |
| Does a PostgreSQL `jsonb` query run? | PostgreSQL container |
| Do UNIQUEs and FKs exist in migrations? | DBMS container + migrations |
| Do two transactions conflict properly? | Real DBMS + 2 connections |
| Are API responses/policies right? | Web/service integration, optionally with DB |
| Is SQL p99 fast enough at 50M rows? | Production-like benchmark environment |
| Do replica lag / failover work? | Dedicated topology test, not one DB container |

## 4. How Does Testcontainers Work?

**Testcontainers** is a Java library managing test containers, typically via a Docker-compatible container runtime.

Conceptual flow:

```text
JUnit test JVM
       |
       v
Testcontainers library
       |
       v
Container runtime (Docker-compatible)
       |
       v
PostgreSQL container (isolated test database)
       |
       +---- ephemeral port exposed to host
       |
       v
JDBC DataSource
       |
       v
JPA provider (Hibernate/EclipseLink/...)
       |
       v
EntityManager / Repositories / Integration tests
```

Testcontainers handles:

- Creating and starting containers.
- Waiting for service readiness via configured wait strategies.
- Exposing generated JDBC URL, username, and password.
- Stopping and removing containers along the test lifecycle.
- Integrating with JUnit 5 extensions or programmatic lifecycle management.

### 4.1. A Container Is Not a “Fake Database”

With a PostgreSQL image, SQL runs inside the **real PostgreSQL engine inside the container**, not H2 mimicking syntax.

### 4.2. Runtime Prerequisites

Developer machines and CI runners need a compatible container runtime and permission to talk to its daemon. On Windows, Docker Desktop/WSL2 typically must be configured properly. Without an available daemon, Testcontainers tests cannot start.

### 4.3. Networking and Ports

Containers expose an internal port while Testcontainers provides a **dynamically mapped host/port**.

Never hardcode:

```text
localhost:5432
```

unless your test setup explicitly pins that port. Use the JDBC URL returned by the container to avoid colliding with local PostgreSQL or parallel test runs.

### 4.4. Container Lifecycle

```text
Before tests:
  Start PostgreSQL image
  Wait until ready
  Create datasource
  Apply schema migrations

During tests:
  Run JPA operations
  Assert DB behavior

After tests:
  Close EntityManagerFactory
  Stop/remove disposable container
```

Lifecycles can be per-class, per-suite, or managed by a shared container orchestrator; pick one that prevents tests from leaking state.

## 5. Choosing Testcontainers and DBMS Versions Deliberately

Examples below use common **Testcontainers Java 1.x** APIs for PostgreSQL:

```java
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
```

Newer major versions of Testcontainers may change module artifacts, packages, or APIs. When integrating into a real project, **check the documentation for the exact version pinned in your build** rather than copying imports across major versions blindly.

### 5.1. Pin the Image Version

Example:

```java
new PostgreSQLContainer<>("postgres:16.6");
```

This tag is **illustrative**. Pick the exact patch version controlled by your project and available in your registry.

Never use `postgres:latest` for reproducible tests. The `latest` tag silently changes engine versions across runs.

### 5.2. Stronger Reproducibility

Pin image digests in environments with strict artifact policies, and pull through managed mirrors/registries rather than arbitrary public pulls.

### 5.3. Pin Versions Together

Track:

- PostgreSQL major/minor version.
- JDBC driver version.
- JPA provider/version.
- Testcontainers version.
- Java runtime.
- Schema migration tool version.
- Application properties affecting SQL, timezone, encoding, and isolation.

A test failure after an upgrade can originate from **any component** in this chain.

## 6. Example Project: Catalog With PostgreSQL

Let's model a domain small enough to test cleanly while exercising real DB features:

```text
Category
  id, code, name
       |
       | 1
       v
Product
  id, sku, price, category_id, version
       |
       v
AuditEvent
  id, payload JSONB, occurred_at
```

Requirements to verify:

- SKU is unique in the database.
- Price is non-negative.
- Product points to a valid Category.
- `@Version` rejects stale updates.
- Audit events use PostgreSQL JSONB.
- DDL comes from migrations rather than JPA regenerating tables on every startup.

### 6.1. `Category` Entity

```java
package com.example.catalog.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "categories")
public class Category {

    @Id
    private Long id;

    @Column(name = "code", nullable = false, length = 40)
    private String code;

    @Column(name = "name", nullable = false, length = 160)
    private String name;

    protected Category() {}

    public Category(Long id, String code, String name) {
        this.id = id;
        this.code = code;
        this.name = name;
    }

    public Long getId() { return id; }
    public String getCode() { return code; }
    public String getName() { return name; }
}
```

### 6.2. `Product` Entity

```java
package com.example.catalog.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @SequenceGenerator(
        name = "product_id_generator",
        sequenceName = "product_id_seq",
        allocationSize = 1
    )
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "product_id_generator"
    )
    private Long id;

    @Column(name = "sku", nullable = false, length = 50)
    private String sku;

    @Column(
        name = "price",
        nullable = false,
        precision = 14,
        scale = 2
    )
    private BigDecimal price;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "category_id", nullable = false)
    private Category category;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected Product() {}

    public Product(
            String sku,
            BigDecimal price,
            Category category) {

        this.sku = sku;
        this.price = price;
        this.category = category;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public BigDecimal getPrice() { return price; }
    public Category getCategory() { return category; }
    public Long getVersion() { return version; }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Price must not be negative"
            );
        }
        price = newPrice;
    }
}
```

### 6.3. Why Mapping Annotations Are Not Enough

Annotations express mapping intent. They **do not prove** the running database actually has `UNIQUE(sku)`, `CHECK(price >= 0)`, or sequence `product_id_seq`. Execute real schema migrations and test the constraints directly.

## 7. PostgreSQL Migrations Creating the Schema

Illustrative migration SQL:

```sql
CREATE TABLE categories (
    id BIGINT PRIMARY KEY,
    code VARCHAR(40) NOT NULL,
    name VARCHAR(160) NOT NULL,
    CONSTRAINT uq_category_code UNIQUE (code)
);

CREATE SEQUENCE product_id_seq
    START WITH 1
    INCREMENT BY 1;

CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(50) NOT NULL,
    price NUMERIC(14, 2) NOT NULL,
    category_id BIGINT NOT NULL,
    version BIGINT NOT NULL,

    CONSTRAINT uq_product_sku UNIQUE (sku),
    CONSTRAINT fk_product_category
        FOREIGN KEY (category_id)
        REFERENCES categories(id),
    CONSTRAINT ck_product_price
        CHECK (price >= 0)
);

CREATE INDEX idx_product_category
    ON products(category_id);

CREATE TABLE audit_events (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_audit_payload
    ON audit_events USING GIN (payload);
```

This is an **illustrative PostgreSQL migration**. In real pipelines, place files under your chosen tool's versioned migration folder and review them—for example, Flyway `V1__create_catalog.sql`. If split across multiple files, respect dependency ordering.

### 7.1. Why Does This Schema Require PostgreSQL for Testing?

- `JSONB` and GIN indexes carry PostgreSQL-specific semantics.
- `TIMESTAMPTZ` follows PostgreSQL semantics.
- Sequences and ID strategies must align.
- `CHECK` and `UNIQUE` constraints require verification against the real DB.
- Native JSONB queries require the real PostgreSQL engine.

### 7.2. Disable JPA Schema Generation When Testing Migrations

In `persistence.xml` or runtime overrides:

```properties
jakarta.persistence.schema-generation.database.action=none
```

If using Hibernate-specific validation:

```properties
hibernate.hbm2ddl.auto=validate
```

note that `validate` is a Hibernate feature, not a standard JPA schema-generation action. It helps catch certain schema mismatches, yet cannot replace constraint and behavior integration tests.

### 7.3. Avoid Two Competing Schema Owners

Never run Flyway migrations and then let JPA `drop-and-create` on the same test DB when your goal is testing the production schema.

```text
Correct:
  Fresh PostgreSQL DB
    -> Flyway/Liquibase migrations
    -> Hibernate/JPA runtime (no schema create/drop)
    -> integration tests

Wrong for migration contract:
  Fresh PostgreSQL DB
    -> migrations
    -> JPA drop-and-create
    -> tests
```

The wrong flow wipes the migration-built schema and hides migration defects.

## 8. Declaring Testcontainers Dependencies

For Maven or Gradle, include the corresponding dependency groups:

- JUnit Jupiter.
- Testcontainers core / JUnit Jupiter integration.
- Testcontainers PostgreSQL module.
- PostgreSQL JDBC driver.
- Jakarta Persistence API.
- JPA provider such as Hibernate or EclipseLink.
- Flyway or Liquibase if testing migrations.
- Spring Boot Test if using Spring.

An **illustrative Gradle Kotlin DSL snippet** matching Testcontainers 1.x module layout:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter")

    testImplementation(
        "org.testcontainers:junit-jupiter:<tc-version>"
    )
    testImplementation(
        "org.testcontainers:postgresql:<tc-version>"
    )

    testRuntimeOnly("org.postgresql:postgresql:<jdbc-version>")
}
```

Replace `<tc-version>` and `<jdbc-version>` with real versions/constraints from your project's dependency management. This fragment is not a complete build script: you also need plugins, repositories, a JPA provider, a test runner, and application dependencies.

### 8.1. Testcontainers Major Versions May Change Artifacts

In a stack using Testcontainers 2.x or newer, module artifact names and package imports may differ from 1.x examples. Rely on the **exact version pinned by your build** rather than mixing APIs from two major versions.

### 8.2. Why Avoid Dynamic Versions?

`latest.release` or the `latest` image tag ruins reproducibility between developers and CI. A test that passed yesterday can fail today without any source changes.

### 8.3. The JDBC Driver Is Part of the Contract

Even against the exact PostgreSQL engine, differing JDBC driver versions can change generated-key retrieval, timezone conversion, JSON binding, or batching. Pin the driver version matching production.

## 9. JUnit 5 + Testcontainers: Test Skeleton

The snippet below uses **Testcontainers 1.x** and JUnit 5.

```java
package com.example.catalog.persistence;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class PostgreSqlContainerSmokeTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16.6")
            .withDatabaseName("catalog_test")
            .withUsername("catalog_test")
            .withPassword("local_test_password");

    @Test
    void postgresStartsAndHasJdbcUrl() {
        assertTrue(postgres.isRunning());
        assertTrue(
            postgres.getJdbcUrl().startsWith("jdbc:postgresql:")
        );
    }
}
```

This is an **infrastructure smoke test**, not yet a JPA mapping test. It illustrates:

- `@Testcontainers` activating the JUnit Jupiter extension.
- `@Container` declaring a container managed by the extension.
- A `static` container typically shared across test methods in the class.
- Obtaining the JDBC URL from the running container.

### 9.1. Never Hardcode Host Ports

Use:

```java
postgres.getJdbcUrl();
postgres.getUsername();
postgres.getPassword();
```

instead of assembling `jdbc:postgresql://localhost:5432/catalog_test`.

### 9.2. Password in the Example

`local_test_password` is strictly a credential for a disposable test container, not a production secret. Never copy production credentials into test fixtures, logs, or container config.

### 9.3. Unused Imports in the Smoke Snippet

Imports like `AfterAll` and `BeforeAll` set up the full JPA version in the next section; if keeping only the smoke test, omit them. The core focus is container lifecycle.

## 10. Java SE JPA Integration Test With a Real Container

To run a JPA test, wire `EntityManagerFactory` to the container's JDBC URL and initialize the schema.

Suppose the project has `META-INF/persistence.xml` defining `catalogTestPU` with the target entities. The snippet below shows **two setup steps**:

1. Migrate the test database.
2. Create `EntityManagerFactory` with overridden JDBC properties.

```java
package com.example.catalog.persistence;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;

import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.math.BigDecimal;
import java.util.HashMap;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class ProductJpaContainerTest {

    @Container
    static final PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16.6")
            .withDatabaseName("catalog_test")
            .withUsername("catalog_test")
            .withPassword("local_test_password");

    private static EntityManagerFactory emf;

    @BeforeAll
    static void initializeJpa() {
        // Container is started by the JUnit Testcontainers extension.
        Flyway.configure()
            .dataSource(
                db.getJdbcUrl(),
                db.getUsername(),
                db.getPassword()
            )
            .locations("classpath:db/migration")
            .load()
            .migrate();

        Map<String, Object> props = new HashMap<>();

        props.put(
            "jakarta.persistence.jdbc.url",
            db.getJdbcUrl()
        );
        props.put(
            "jakarta.persistence.jdbc.user",
            db.getUsername()
        );
        props.put(
            "jakarta.persistence.jdbc.password",
            db.getPassword()
        );
        props.put(
            "jakarta.persistence.schema-generation.database.action",
            "none"
        );

        emf = Persistence.createEntityManagerFactory(
            "catalogTestPU",
            props
        );
    }

    @AfterAll
    static void closeJpa() {
        if (emf != null) {
            emf.close();
        }
    }

    @Test
    void canPersistAndReloadProduct() {
        EntityManager em = emf.createEntityManager();

        try {
            em.getTransaction().begin();

            Category category = new Category(
                10L, "KEYBOARDS", "Keyboards"
            );
            em.persist(category);

            Product product = new Product(
                "KB-101",
                new BigDecimal("199.90"),
                category
            );
            em.persist(product);

            em.flush();
            Long id = product.getId();
            em.clear();

            Product loaded = em.find(Product.class, id);

            assertNotNull(loaded);
            assertEquals("KB-101", loaded.getSku());
            assertEquals(
                0,
                new BigDecimal("199.90").compareTo(
                    loaded.getPrice()
                )
            );
            assertEquals(
                Long.valueOf(10L),
                loaded.getCategory().getId()
            );

            em.getTransaction().rollback();
        } finally {
            if (em.getTransaction().isActive()) {
                em.getTransaction().rollback();
            }
            em.close();
        }
    }
}
```

Adapt this framework to your real project: include entity imports, JPA provider, and a configured `persistence.xml`. `Flyway` may require a database-specific plugin/module depending on Flyway and PostgreSQL versions.

### 10.1. Why Run Migrations Before Creating `EntityManagerFactory`?

So the provider bootstraps against a schema already containing the tables, sequences, and constraints deployed by migrations. If `validate` is enabled, it can check basic compatibility right at startup.

### 10.2. Why Call `flush` Followed by `clear`?

`persist` followed by `find` in the same persistence context returns the managed Java object from L1 cache. `flush(); clear(); find()` verifies the write-and-reload path. If proving a physical SELECT is required, control shared/L2 cache or use JDBC assertions.

### 10.3. Why Roll Back at the End of the Test?

Rolling back avoids leaving `Category#10`/`Product#...` fixtures behind for subsequent tests. However, this test only verifies roundtrip inside one transaction; it **does not prove commit visibility** to another transaction.

### 10.4. Do You Need One PostgreSQL Container Per Test Method?

Not by default. Container startup is expensive. Sharing one container across multiple test methods works well when test data and transactions are properly isolated. However, if tests mutate global schema or state, ensure reliable resets or use isolated databases/schemas.

## 11. Spring Boot `@DataJpaTest` + PostgreSQL Container

A common setup combines Spring Data JPA's test slice with Testcontainers.

Example with Testcontainers 1.x and Spring Boot `@DynamicPropertySource`:

```java
package com.example.catalog.persistence;

import com.example.catalog.domain.Category;
import com.example.catalog.domain.Product;
import jakarta.persistence.EntityManager;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.*;

@DataJpaTest
@Testcontainers
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class ProductRepositoryPostgresTest {

    @Container
    static final PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16.6")
            .withDatabaseName("catalog_test")
            .withUsername("catalog_test")
            .withPassword("local_test_password");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {

        registry.add(
            "spring.datasource.url",
            db::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            db::getUsername
        );
        registry.add(
            "spring.datasource.password",
            db::getPassword
        );

        registry.add(
            "spring.jpa.hibernate.ddl-auto",
            () -> "validate"
        );
        registry.add(
            "spring.flyway.enabled",
            () -> true
        );
    }

    @Autowired
    EntityManager em;

    @Test
    void persistsProductUsingRealPostgres() {
        em.persist(
            new Category(10L, "KEYBOARDS", "Keyboards")
        );

        Product product = new Product(
            "KB-202",
            new BigDecimal("25.00"),
            em.getReference(Category.class, 10L)
        );

        em.persist(product);
        em.flush();

        Long id = product.getId();
        em.clear();

        Product loaded =
            em.find(Product.class, id);

        assertNotNull(loaded);
        assertEquals("KB-202", loaded.getSku());
    }
}
```

This example matches Spring Boot versions providing those annotations/packages. Newer major releases may move packages or change auto-configuration. The goal is illustrating **how to wire Spring Data JPA's test datasource to a real container**.

### 11.1. Why `@AutoConfigureTestDatabase(replace = NONE)`?

`@DataJpaTest` can automatically replace the `DataSource` with an embedded database when an embedded driver is on the classpath and test config permits it. To test a PostgreSQL container, ensure auto-configuration **does not swap the datasource** for H2 or another DB.

### 11.2. Role of `@DynamicPropertySource`

The JDBC URL, username, and password are only known after the container starts and maps its port. `@DynamicPropertySource` injects those runtime values into the Spring test context.

### 11.3. What Is Hibernate `ddl-auto=validate`?

`spring.jpa.hibernate.ddl-auto=validate` is a Spring/Hibernate setting, **not a standard Jakarta Persistence schema-generation action**.

It stops Hibernate from creating/dropping tables while checking partial mapping/schema compatibility. For other providers, use their equivalent mechanism.

### 11.4. Ensure Migrations Actually Executed

With Flyway or Liquibase, verify dependencies, resource locations, test profiles, and bootstrap ordering. Never set `spring.flyway.enabled=true` and assume all migration scripts exist and ran without verifying.

### 11.5. `@DataJpaTest` Normally Rolls Back Test Transactions

This works well for single-transaction persistence roundtrips yet does not test **independent transaction commits**. For concurrency or commit-visibility tests, orchestrate separate transactions so the outer test rollback does not mask behavior.

## 12. Spring Boot `@ServiceConnection`: Another Integration Option

Some Spring Boot versions support Testcontainers integration via `@ServiceConnection`.

Illustrative pattern:

```java
@Testcontainers
@DataJpaTest
class ProductServiceConnectionTest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16.6");

    // Repository tests...
}
```

`@ServiceConnection` is a Spring Boot feature, not a JPA API or Testcontainers core feature. Use it only on supporting Spring Boot versions with the appropriate Testcontainers service-connection module.

### 12.1. Choosing `@DynamicPropertySource` vs. `@ServiceConnection`

| Approach | When Suitable | Notes |
| --- | --- | --- |
| `@DynamicPropertySource` | Want explicit property control | More manual wiring |
| `@ServiceConnection` | Spring Boot supports connection details | Relies on Spring Boot integration |
| Manual Java SE properties | Without Spring | Must manage EMF/migrations directly |
| Testcontainers JDBC URL | Certain simple setups | Must understand lifecycle, naming, and version support |

### 12.2. Do Not Mix Approaches Unnecessarily

Configuring an H2 URL, `@DynamicPropertySource`, and `@ServiceConnection` simultaneously makes it hard to tell which datasource won. Pick one clean strategy and log test DB identity when needed.

## 13. Verify Which Database Is Actually Being Used

A dangerous misconfiguration is a test claiming to run against a container while silently connecting to H2 or an old local database.

### 13.1. Verify JDBC Metadata

A test or setup hook can inspect:

```java
try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData metadata =
        connection.getMetaData();

    assertEquals(
        "PostgreSQL",
        metadata.getDatabaseProductName()
    );
}
```

This checks metadata rather than performance or schema correctness. Product name formatting can vary slightly by driver, so pick an appropriate assertion.

### 13.2. Verify Version When Necessary

```java
int major =
    metadata.getDatabaseMajorVersion();
```

If behavior relies on a specific PostgreSQL major version, pin the image tag and assert the runtime version during setup.

### 13.3. Do Not Check Only the URL String

A string starting with `jdbc:postgresql:` suggests intent, yet JPA might use a different bean if multiple connection factories exist. Inspect the **actual connection** used by tests.

### 13.4. Check Current Database and Schema

In PostgreSQL:

```sql
SELECT current_database(), current_schema();
```

Helpful when schemas live outside `public` or tests alter `search_path`. Connecting to the right PostgreSQL instance in the wrong schema can still read wrong tables.

## 14. Testing That Schema Migrations Truly Execute

Containers provide the right environment to test a database **from an empty state**.

### 14.1. Standard Flow

```text
Start empty PostgreSQL container
              |
              v
Run V1...Vn migrations
              |
              v
Create JPA EntityManagerFactory
              |
              v
Execute CRUD and constraints tests
              |
              v
Assert current schema contract
```

### 14.2. Never Treat Hibernate DDL as Source of Truth When Production Uses Migrations

If production deploys via Flyway:

```text
Production schema owner = Flyway migrations
```

then tests must run Flyway migrations too. Letting Hibernate auto-`create` builds tables matching new entity annotations even when production migrations forgot a column.

### 14.3. Migration Order Matters

Example:

```text
V1__create_categories.sql
V2__create_product_sequence.sql
V3__create_products.sql
V4__add_product_constraints.sql
V5__create_audit_events.sql
```

Running the full migration chain from an empty DB catches missing tables, dialect syntax errors, and broken dependency ordering.

### 14.4. Testing Upgrades From an Older Schema

Running migrations from an empty DB **is not enough** to prove upgrading a populated production DB is safe.

A dedicated upgrade test should:

1. Build the older schema version.
2. Seed historical data fixtures.
3. Run the new migrations.
4. Assert existing data remains intact and constraints/queries work.
5. Exercise current application code against the upgraded schema.

### 14.5. Migrations and Transactions

Some DDL statements have DBMS-specific transaction and locking behaviors. A PostgreSQL container surfaces engine behavior far better than in-memory DBs, though tests still need realistic data/lock setups.

## 15. Testing FKs, `UNIQUE`, and `CHECK` on Real PostgreSQL

Saving a valid entity does not prove database constraints exist. Test **forbidden inputs**.

### 15.1. Foreign Keys

Attempt to create a Product referencing a nonexistent `category_id` via SQL or JPA and verify the database rejects it.

To test the **DB constraint** independently of Bean Validation and ORM behavior, use JDBC:

```java
try (Connection connection = dataSource.getConnection()) {
    try (PreparedStatement ps =
             connection.prepareStatement(
                 """
                 INSERT INTO products (
                     id, sku, price, category_id, version
                 )
                 VALUES (9999, 'BAD-FK', 10.00, 999999, 0)
                 """
             )) {

        assertThrows(
            SQLException.class,
            ps::executeUpdate
        );
    }
}
```

This snippet needs JDBC imports, a configured datasource, and clean transaction/cleanup handling. PostgreSQL rejects the FK immediately if active; if deferred, failure arrives at commit.

### 15.2. `UNIQUE`

Create two Products with the same SKU:

```text
Product A: sku = "KB-100"
Product B: sku = "KB-100"
```

Calling repository `existsBySku` before inserting **cannot stop concurrent writes**. Testing the DB unique constraint verifies the final safeguard.

### 15.3. `CHECK`

```sql
CONSTRAINT ck_product_price CHECK (price >= 0)
```

must reject negative prices even if a writer bypasses `Product.changePrice()`.

### 15.4. `CHECK` and `NULL`

`CHECK(price >= 0)` does not replace `NOT NULL`. In SQL, a CHECK evaluating to `UNKNOWN` is not rejected; combine both constraints when “present and non-negative” is required.

### 15.5. Why Not Only Assert Failures at JPA `flush()`?

Bean Validation can throw before sending JDBC SQL. To prove the **DB constraint** exists, write tests exercising the DB layer directly.

### 15.6. Deferred Constraints

Some constraints defer enforcement until transaction commit rather than flush. Understand schema semantics and assert around the right boundary.

## 16. Testing JSONB and Dialect-Specific Native SQL

`AuditEvent` uses:

```sql
CREATE TABLE audit_events (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL
);
```

Direct PostgreSQL check:

```sql
INSERT INTO audit_events (
    payload, occurred_at
)
VALUES (
    '{"eventType":"PAYMENT","orderId":101}'::jsonb,
    CURRENT_TIMESTAMP
);
```

Query:

```sql
SELECT id
FROM audit_events
WHERE payload @> '{"eventType":"PAYMENT"}'::jsonb;
```

### 16.1. Why Is Real PostgreSQL Needed?

- The `@>` containment operator has PostgreSQL JSONB semantics.
- The `::jsonb` cast is PostgreSQL syntax.
- JSON path and index operators are PostgreSQL-specific.
- The query planner uses GIN indexes under real semantics.

### 16.2. JPA Native SQL Tests

Parameterized query avoiding concatenating request JSON literals:

```java
List<?> ids = em.createNativeQuery(
    """
    SELECT id
    FROM audit_events
    WHERE payload @> CAST(:filter AS jsonb)
    """
)
.setParameter(
    "filter",
    "{\"eventType\":\"PAYMENT\"}"
)
.getResultList();
```

Named-parameter support in native SQL can depend on provider support. Use parameter styles supported by your provider/version; for JDBC portability, `PreparedStatement` with positional placeholders works reliably.

### 16.3. JSON Mapping to Java

If entities use Hibernate-specific JSON mappings like `@JdbcTypeCode(SqlTypes.JSON)`, testing against a PostgreSQL container validates provider type binding and reading. Note this is a **Hibernate extension**, not portable Jakarta Persistence behavior.

### 16.4. Test Beyond “Query Didn't Throw”

Verify:

- Serializing Java objects to JSON storage.
- Deserializing back after `flush/clear`.
- Querying by JSON properties.
- Handling `NULL` values.
- Querying nested fields and arrays.
- Index behavior in dedicated performance tests.

## 17. Precision, Scale, Timezone, and Locale

Business systems care about more than “did `INSERT` succeed?”

### 17.1. `BigDecimal`

A field:

```java
@Column(precision = 14, scale = 2)
private BigDecimal price;
```

should be tested with:

```text
0.00
19.99
123456789012.34 (matching precision)
Numbers with more than two fractional digits
Values exceeding precision
```

Rounding and rejection rules differ across DBMSs and drivers. Round-trip through the DB and assert **actual retrieved values** match policy.

### 17.2. Timezone

PostgreSQL `TIMESTAMPTZ` represents instants in time differently from timezone-less local timestamps. Applications using `Instant`, `OffsetDateTime`, or `LocalDateTime` need explicit policies.

Tests should confirm:

- UTC instants round-trip accurately.
- Session timezone changes do not unexpectedly shift meanings.
- Java ↔ JDBC ↔ DB conversions agree.
- Date-only values are not accidentally shifted like timestamps.

### 17.3. Collation and Case Sensitivity

For SKUs, emails, and usernames, ask:

- Do `"ABC"` and `"abc"` collide?
- How does `ORDER BY` sort case?
- How do Vietnamese diacritics affect sorting and collation?
- Does the DB use functional or partial unique indexes?

H2 defaults can differ from production PostgreSQL collation settings.

### 17.4. Encoding

Test strings like:

```text
Bàn phím cơ
Đơn hàng số ١٢٣
Café
emoji 🎹
```

When Unicode is supported, confirm JDBC/DB encoding and column constraints preserve characters intact.

### 17.5. Pin Timezone and Locale Intentionally

To avoid flaky tests, control JVM, JDBC/session, and DB timezones explicitly. Still, do not test only one timezone if production serves multiple timezones—add boundary cases.

## 18. `IDENTITY` and `SEQUENCE` Differ by DBMS

JPA defines:

```java
@GeneratedValue(strategy = GenerationType.IDENTITY)
@GeneratedValue(strategy = GenerationType.SEQUENCE)
@GeneratedValue(strategy = GenerationType.TABLE)
```

Yet specific DBMSs differ in capabilities.

### 18.1. PostgreSQL Sequence

```sql
CREATE SEQUENCE product_id_seq START WITH 1;
```

With:

```java
@SequenceGenerator(
    name = "product_id_generator",
    sequenceName = "product_id_seq",
    allocationSize = 1
)
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "product_id_generator"
)
private Long id;
```

the provider expects a matching sequence definition.

### 18.2. Why Not Only Assert `id != null`?

The provider may allocate an ID prior to `INSERT`. Tests should do:

```java
em.persist(product);
em.flush();

Long id = product.getId();

em.clear();

assertNotNull(em.find(Product.class, id));
```

### 18.3. Sequence Gaps Are Normal

Sequences typically do not roll back when transactions roll back. Tests assuming consecutive IDs like `101, 102, 103` break easily under real execution.

### 18.4. JDBC Batching

Hibernate may disable/limit `INSERT` batching with `IDENTITY` in certain mappings, whereas `SEQUENCE` permits different batching strategies.

Testing against the real DBMS validates provider + driver SQL behavior, while throughput must be measured under representative workloads.

## 19. Flush, Clear, and Real Persisted Data

JPA tests are easily fooled by the first-level cache.

### 19.1. Weak Test

```java
em.persist(product);

Product loaded =
    em.find(Product.class, product.getId());

assertEquals(product.getSku(), loaded.getSku());
```

Within the same persistence context, `loaded` may simply be the same managed `product` instance.

### 19.2. Better Test

```java
em.persist(product);
em.flush();

Long id = product.getId();

em.clear();

Product loaded = em.find(Product.class, id);

assertEquals("KB-101", loaded.getSku());
```

### 19.3. Yet L2 Cache Can Still Intervene

`clear()` only detaches L1 managed entities. If L2 shared cache is enabled, `find` may still hydrate from L2 without emitting SQL SELECT.

When targeting the **database read path**, consider:

- Disabling shared cache in the test persistence unit.
- Using `CacheRetrieveMode.BYPASS` where appropriate.
- Inspecting physical DB state via JDBC.
- Measuring SQL executions via JDBC instrumentation.

### 19.4. `flush` Is Not `commit`

`em.flush()` sends DML within the active transaction, which can still roll back. When testing committed state, commit the write transaction and read in a new transaction.

## 20. Transaction Isolation Cannot Be Tested With One `EntityManager`

A single `EntityManager` cannot simulate two competing actors.

### 20.1. Two-Transaction Diagram

```text
Transaction A / EntityManager A
       |
       +-- READ Product#101, version=5
       |
Transaction B / EntityManager B
       |
       +-- READ Product#101, version=5
       +-- UPDATE and COMMIT version=6
       |
Transaction A
       |
       +-- UPDATE with stale version=5
       +-- Optimistic lock conflict
```

### 20.2. Why Is a Real Database Needed?

Optimistic locking involves JPA provider version predicates and SQL `UPDATE` row counts; isolation and locking also depend on the engine. Testing in a PostgreSQL container surfaces real PostgreSQL behavior.

### 20.3. Two-`EntityManager` JUnit Skeleton

```java
EntityManager a = emf.createEntityManager();
EntityManager b = emf.createEntityManager();

try {
    a.getTransaction().begin();
    b.getTransaction().begin();

    Product pa = a.find(Product.class, productId);
    Product pb = b.find(Product.class, productId);

    pb.changePrice(new BigDecimal("20.00"));
    b.getTransaction().commit();

    pa.changePrice(new BigDecimal("21.00"));

    assertThrows(
        RuntimeException.class,
        () -> {
            a.flush();
            a.getTransaction().commit();
        }
    );
} finally {
    if (a.getTransaction().isActive()) {
        a.getTransaction().rollback();
    }
    if (b.getTransaction().isActive()) {
        b.getTransaction().rollback();
    }
    a.close();
    b.close();
}
```

This is a **conceptual skeleton** requiring a committed Product fixture, `@Version` mapping, and clean transaction lifecycle setup. Whether the exception fires at `flush` or `commit` varies; asserting broad `RuntimeException` here is illustrative only—real tests should check provider-specific exception categories and causes.

### 20.4. Do Not Assume Conflicts Occur Identically Under All Timings

If A acquires a lock or flushes in a different order, behavior shifts. Concurrency tests must control timing and preconditions explicitly rather than firing two threads and hoping a race happens.

### 20.5. Test Beyond Optimistic Locking

You may also need tests for:

- Pessimistic lock waits.
- Deadlocks.
- Unique constraint races.
- Isolation visibility.
- Atomic conditional updates.
- Transaction timeouts and retries.
- Referential integrity under concurrency.

## 21. Testing Pessimistic Locking on a Real DBMS

JPA provides standard lock modes:

```java
Product p = em.find(
    Product.class,
    productId,
    LockModeType.PESSIMISTIC_WRITE
);
```

Yet actual SQL, lock compatibility, and timeout semantics depend on DBMS and provider.

### 21.1. Scenario

```text
T1: SELECT product FOR UPDATE
    hold transaction open

T2: attempt PESSIMISTIC_WRITE on same product
    wait / timeout / conflict according to DB policy

T1: commit or rollback
T2: outcome inspected
```

### 21.2. Proper Concurrency Test Design

- Two `EntityManager`s and two independent connections.
- Two genuinely independent transactions.
- Synchronize via `CountDownLatch`/`CyclicBarrier` instead of `Thread.sleep` timers.
- Bounded timeouts to prevent indefinite hangs.
- Seed committed fixtures before starting.
- Explicit DB isolation and lock-timeout settings.
- Read final committed state to verify correctness.

### 21.3. Never Use `REQUIRES_NEW` Recklessly Inside an Outer Rollback Test Transaction

In Spring, an `@Transactional` test method can hold a connection or row lock, blocking an inner `REQUIRES_NEW` call on the fixture held by the outer test. Use explicit transaction orchestration to avoid self-inflicted deadlocks.

### 21.4. Should Lock Durations Be Asserted to Strict Milliseconds?

Avoid overly tight thresholds because CI scheduling fluctuates. Verify wait/timeout states per contract using reasonable bounds and deterministic synchronization.

## 22. Transaction Isolation and Read Phenomena

Common phenomena:

- Dirty reads.
- Non-repeatable reads.
- Phantom reads.
- Serialization failures.
- Lock waits and deadlocks.

JDBC/JPA relies on DBMS, connection, and transaction manager isolation settings. **There is no universal default across all DBMSs**, and implementations differ even under identical isolation level names.

### 22.1. Read Committed Example

```text
T1: updates Product price; not committed yet
T2: SELECTs Product price

T2 under READ COMMITTED:
  must not see T1's uncommitted value
```

By default on PostgreSQL, dirty reads are disallowed. H2 tests do not provide full proof of PostgreSQL locking/isolation behavior under concurrency.

### 22.2. Repeatable Read and Snapshots

If business logic relies on a consistent snapshot across multiple queries, verify actual isolation behavior directly. Never assume `@Transactional` gives repeatable reads automatically.

### 22.3. Serializable

Serializable isolation can raise serialization failures requiring full-transaction retries. A real database container lets you verify engine behavior once the concurrency harness drives an execution schedule triggering that conflict.

### 22.4. Reading Data After Commit

A test doing:

```text
T1: persist + flush, not committed
T2: find -> null
```

does not prove `persist` failed. Under proper isolation, T2 cannot see uncommitted writes. To test commit visibility, commit T1 first and then read from T2.

## 23. Testing Unique Race Conditions

Two requests creating the same SKU concurrently:

```text
T1: SELECT exists sku="KB-999" -> false
T2: SELECT exists sku="KB-999" -> false

T1: INSERT sku="KB-999"
T2: INSERT sku="KB-999"

Commit behavior:
  one committed row if UNIQUE(sku) is enforced
  other transaction conflicts/fails
```

### 23.1. Why Are Service-Level Pre-Checks Insufficient?

`SELECT exists` reports only a point-in-time snapshot. Two concurrent transactions can both observe absence simultaneously.

### 23.2. Database Constraints Provide the Final Safeguard

`UNIQUE(sku)` physically guarantees committed rows cannot hold duplicate SKUs per DB uniqueness rules.

### 23.3. Tests Must Inspect Final DB State

Never assert only an exception. Verify:

- Strictly one committed SKU exists.
- No orphaned partial related rows exist.
- The failed transaction rolled back cleanly.
- The application returns the right error category.
- Retry/idempotency policies behave intentionally.

### 23.4. Never Run Two Transactions on One Shared Connection

Concurrency tests require separate DB transactions and connections. A shared `EntityManager` is not thread-safe and must never be shared across worker threads.

## 24. `@Version` and Conflict Detection Timing

Mapping:

```java
@Version
@Column(name = "version", nullable = false)
private Long version;
```

The provider emits SQL similar to:

```sql
UPDATE products
SET price = 20.00,
    version = 6
WHERE id = 101
  AND version = 5;
```

If another transaction already updated `version` to `6`, the operation affects `0` rows and triggers an optimistic lock exception.

### 24.1. SQL Is Illustrative Only

Exact syntax and statement ordering depend on JPA provider, dialect, and mapping.

### 24.2. When Does the Exception Surface?

At `flush` or `commit`; in JTA/Spring, it may be wrapped in transaction or runtime exceptions.

### 24.3. Why Does a Database Container Help?

It verifies real interactions among the JPA provider, JDBC driver, transaction isolation, and updated row counts on the target DBMS.

### 24.4. Do Not Use Cache to Fabricate Two Versions

Two variables loaded in the same persistence context point to the same instance and never conflict. Use two independent `EntityManager`s/transactions.

## 25. Testing Database-Specific Indexes and Execution Plans

PostgreSQL index:

```sql
CREATE INDEX idx_product_category
ON products(category_id);
```

Or GIN index on JSONB:

```sql
CREATE INDEX idx_audit_payload
ON audit_events USING GIN (payload);
```

### 25.1. You Can Verify Index Existence

Inspect catalog metadata or run schema queries against the PostgreSQL container.

### 25.2. An Index Existing Does Not Mean the Optimizer Always Uses It

With 10 rows in a test database, PostgreSQL often prefers a sequential scan because it is cheapest. Never assert “EXPLAIN must show Index Scan” on tiny fixtures where index selection isn't guaranteed.

### 25.3. `EXPLAIN ANALYZE`

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM products
WHERE category_id = 10;
```

illuminates execution plans and buffer activity on realistic datasets. Small-container timings, however, do not mirror production index behavior, statistics, or large data volumes.

### 25.4. When Higher Performance Parity Is Needed

Use representative datasets, updated `ANALYZE` statistics, production indexes, and comparable hardware/networking. Small-fixture container integration tests primarily verify **executability and correctness**, not production p99.

## 26. Testing Across Multiple DBMSs When Multi-DB Is Supported

If a product claims support for both PostgreSQL and MySQL, maintain at least a test matrix:

```text
Shared contract tests
        |
        +--> PostgreSQL container
        |
        +--> MySQL container
```

### 26.1. Separate Portable Tests From DB-Specific Tests

- Common JPA CRUD contract tests run against both DBs.
- PostgreSQL JSONB tests run only on PostgreSQL.
- MySQL-specific SQL tests run only on MySQL.
- Maintain DBMS-specific migration scripts if true multi-DB support is promised.

### 26.2. Do Not Assume One Migration SQL Script Fits All DBs

`SERIAL`, `IDENTITY`, generated columns, JSON types, DDL syntax, and index definitions vary across engines. Cross-DB portability must be explicitly designed and tested.

### 26.3. One Container Does Not Prove Every DBMS

Testing only on PostgreSQL never proves Oracle compatibility simply because both implement the JPA API.

### 26.4. When Supporting One DBMS Makes Sense

If your production stack is standardized on PostgreSQL, deep testing on PostgreSQL beats shallow testing across multiple DBs you never intend to support.

## 27. CI: Running Testcontainers in Pipelines

CI runners need a container runtime. Pipeline flow:

```text
Checkout source
       |
       v
Compile test classes
       |
       v
Start Docker-compatible runtime
       |
       v
Pull/use pinned PostgreSQL image
       |
       v
Start Testcontainers PostgreSQL
       |
       v
Apply migrations
       |
       v
Run JPA integration tests
       |
       v
Collect test report/logs
       |
       v
Stop/remove test resources
```

### 27.1. No Need to Pin Host Port `5432`

Testcontainers maps ephemeral ports automatically so concurrent jobs on the same runner do not collide.

### 27.2. CI Runners Need Runtime Access

When tests run inside a CI container, you may need a Docker sidecar or a managed container-in-container mechanism.

Never expose the raw Docker socket carelessly to untrusted code; container runtime sockets typically carry broad host privileges.

### 27.3. Image Pulls Can Fail

Builds can fail due to:

- Unreachable registry.
- Rate limiting.
- Missing image tags.
- CPU architecture mismatches.
- Broken proxy/network settings.
- Container runtime startup failures.

Maintain clear logs distinguishing **infrastructure failures** from **JPA query failures**.

### 27.4. Define Image Caching Policies Clearly

Caching images on runners cuts startup latency without altering pinned versions or breaking cross-job isolation.

### 27.5. Test Reports Should Record Database Identity

For hard-to-reproduce bugs, log DBMS name/version, JPA provider/driver versions, and applied migration versions—never DB passwords or secrets.

## 28. Test Data: Isolated, Reproducible, and Representative

A containerized real database does not automatically manage test data.

### 28.1. Minimal Fixtures

For an FK test:

```text
Category#10
Product#101 -> Category#10
```

For a `UNIQUE` test:

```text
Product SKU="KB-101" exists
Try to insert SKU="KB-101" again
```

For an optimistic locking test:

```text
Product#101 committed version=1
T1 and T2 load the same version
```

### 28.2. Both Valid and Invalid Fixtures

Go beyond “INSERT succeeded.” Negative tests prove constraints actually reject invalid writes.

### 28.3. Fixture Rollback

Rolling back test transactions after assertions keeps databases clean, yet is insufficient when tests need commit visibility, failed-transaction behavior, or DDL verification.

### 28.4. Cleanup After Committed Tests

Options:

- Dedicated temporary database or schema.
- Explicit cleanup transactions.
- FK-ordered data truncation/deletion.
- Recreating the container for state-sensitive test groups.
- Distinct, collision-free fixture identifiers.

### 28.5. Never Hardcode Sequential Expected IDs

Sequences/`IDENTITY` leave gaps on rollback and concurrency. Reference returned IDs or business keys rather than assuming the first test gets ID `1`.

## 29. Container Lifetime: Per Method or Per Class?

Booting PostgreSQL containers takes time; reusing them lowers overhead.

### 29.1. One Container Per Test Class

Pros:

- Amortized startup cost.
- Easy via `static` `@Container`.
- Suits repository integration tests well.

Risks:

- Test methods can leak data to one another.
- Parallel test methods require isolation strategies.
- Non-transactional schema mutations persist across methods.

### 29.2. One Container Per Test Method

Pros:

- Stronger isolation.
- Minimal stale state.

Risks:

- Slow startup.
- High CI resource usage.
- Unnecessary for most tests.

### 29.3. One Container Across the Entire Test Suite

Efficient when carefully engineered, yet requires matching lifecycles across JUnit test classes, Spring `ApplicationContext` caching, and container ownership.

A classic bug is a cached Spring context holding a datasource pointing at a container stopped after an earlier test class finished, causing subsequent classes to fail.

### 29.4. Reusable Testcontainers

Reusable container modes speed up local iteration, yet **should not be enabled silently on CI** when the goal is fresh disposable state and strict reproducibility. Govern with explicit policy.

### 29.5. Measure Build Time Holistically

Optimize lifecycles balancing suite count, total startup overhead, CPU/RAM limits, and flakiness. Never shave a few seconds by sharing dirty state that breaks test independence.

## 30. Limits of Transaction Rollback in Spring Tests

`@DataJpaTest` and `@Transactional` tests normally roll back when the method finishes. Helpful as a default, this brings constraints.

### 30.1. Does Not Exercise Commit-Time Exceptions

If a deferred constraint fires only at commit, rollback tests miss failures that happen in production.

### 30.2. `REQUIRES_NEW` Commits Independently

A service method with `Propagation.REQUIRES_NEW` commits its own transaction and leaves committed rows behind even though the outer test rolls back.

### 30.3. Async Code Runs Outside the Test Transaction

Worker threads and message listeners run in separate transactions. Never assume test rollback automatically undoes async side effects.

### 30.4. Rollback Does Not Rewind Sequence Counters

Many DBMSs do not roll back sequence increments, so expected IDs must not depend on test execution count.

### 30.5. Verify Commits With Explicit Transaction Orchestration

When proving committed outcomes, omit the outer test transaction or use `TransactionTemplate` with appropriate propagation, then read in a fresh transaction.

Never open a “fake” second transaction on the exact same JDBC connection and call it concurrent visibility testing.

## 31. Upgrade Migration Tests With Legacy Data

Suppose V1 schema:

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(50) NOT NULL
);
```

V2 adds:

```sql
ALTER TABLE products
ADD COLUMN price NUMERIC(14,2);
```

Followed by a backfill before enforcing `NOT NULL`.

### 31.1. Empty-DB Tests Miss Broken Backfills

Running all migrations on an empty DB passes trivially, whereas production with millions of rows fails `SET NOT NULL` if backfill logic is missing or faulty.

### 31.2. Better Upgrade Test Flow

```text
Start Postgres container
       |
       v
Apply migrations up to V1
       |
       v
Insert historical fixture rows
       |
       v
Apply V2..Vn migrations
       |
       v
Assert old data preserved
       |
       v
Create JPA EMF with current mappings
       |
       v
Run domain reads/writes
```

### 31.3. Verify the Backfill Directly

Assert existing `Product` rows gained valid prices after upgrade, not just that new `Product` inserts succeed.

### 31.4. Small Fixtures Do Not Measure Production Lock Duration

Small-fixture upgrade tests validate logic; gauging migration runtime and table locks requires production-scale datasets in representative environments.

## 32. Testing Row-Level Security If Using PostgreSQL

PostgreSQL RLS is a DBMS-specific mechanism outside standard JPA.

Example policy:

```sql
ALTER TABLE purchase_orders
ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_orders
ON purchase_orders
USING (
    tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
    tenant_id = current_setting('app.tenant_id', true)
);
```

### 32.1. Why Real PostgreSQL Is Essential

H2 does not enforce PostgreSQL RLS semantics.

### 32.2. Tenant Isolation Cases to Test

- Tenant A sees only A's rows.
- Tenant B sees only B's rows.
- Missing tenant context fails closed per policy.
- Cross-tenant `INSERT`/`UPDATE` is rejected.
- Returning connections to the pool never leaks tenant context.

### 32.3. Watch Database Roles

Table owners, superusers, and roles with `BYPASSRLS` bypass policies. Running tests as a superuser silently skips RLS enforcement.

Create an application-like DB role with least privileges mirroring production when testing RLS.

### 32.4. Same-DBMS Container Is Insufficient With Wrong Roles

Default container admin credentials execute queries that the runtime application role cannot. Security/privilege tests must reproduce production roles and grants.

## 33. Connection Pools, Timeouts, and Settings

To align closer with production, examine:

- JDBC driver version.
- Connection pool implementation and version.
- Maximum pool size.
- Minimum idle connections.
- Connection timeout.
- Statement timeout.
- Transaction isolation.
- Auto-commit policy.
- Default schema / `search_path`.
- Session timezone.
- SSL/TLS settings when required.

### 33.1. Do Not Over-Engineer Simple CRUD Tests

A basic mapping test does not need a 100-connection pool or TLS termination. Configure the knobs relevant to what you are testing.

### 33.2. Pool Saturation Tests

Testing pool exhaustion requires concurrent connections and deliberate workload—a container alone creates neither.

### 33.3. Session Variables and Connection Reuse

If tenant RLS or timezone relies on session variables, test resetting them upon pool return. Connection-reuse bugs stay hidden if every test creates a fresh unpooled connection.

### 33.4. Statement Timeouts

Driver, JPA hint, pool, and DB timeouts follow different semantics. Real-DBMS tests help, provided you know which layer enforces the timeout.

## 34. Docker/Containers Do Not Automatically Equal Production

A common fallacy:

> “The test uses the same PostgreSQL image, so it is guaranteed identical to production.”

More accurately:

> “The test runs the matching PostgreSQL engine/version under simulated conditions, giving high confidence in engine-specific features we exercised with appropriate data.”

### 34.1. Remaining Differences

| Factor | Simple Test Container | Production |
| --- | --- | --- |
| Data volume | Hundreds of rows | Potentially millions/billions |
| CPU/RAM | Dev laptop / CI runner | Dedicated sizing |
| Storage | Ephemeral local volume | SSD / networked storage |
| Traffic | Low or single-threaded | Heavy concurrency |
| Schema history | Freshly created | Evolved through many upgrades |
| Index statistics | Minimal/brand new | Shaped by long-term workloads |
| Pool/network | Local loopback | Cross-AZ / VPC / proxies |
| Roles/grants | Broad test credentials | Least privilege |
| Replication | Single primary | Primary/replicas/failover |
| Backups | None or minimal | Backup/restore/retention |
| Config | Image defaults | Tuned parameters |
| Extensions | May be absent | Managed extensions/permissions |
| Timezone/collation | Image defaults | Production policy |

### 34.2. Containers Increase Fidelity; They Are Not Absolute Oracles

Issues triggered only by production-scale volume or distributed topology still happen. Separate **behavioral correctness** tests from performance/resilience validation.

### 34.3. Managed Production Databases

Managed PostgreSQL offerings restrict superusers/extensions and impose specific networking, failover, and patching rules absent in local containers. Verify managed-service specifics in staging environments.

## 35. When Is a Multi-Container Topology Needed?

An application may integrate:

- PostgreSQL.
- Kafka / RabbitMQ.
- Redis.
- Object storage.
- External auth mocks.
- Internal microservices.

Coordinating multiple containers enables end-to-end transaction/outbox/consumer tests.

### 35.1. Do Not Turn Every Repository Test Into an E2E Test

Testing `@JoinColumn` does not need Kafka. Keep scope tight so tests run fast and pinpoint failures cleanly.

### 35.2. Testing Transactional Outbox

When updating an `Order` and inserting an outbox row in the same DB transaction, a PostgreSQL container confirms:

- `Order` and outbox row commit together.
- Rollback discards both.
- Pollers skip uncommitted outbox rows.
- Retry/idempotency policies behave accurately.

To test broker delivery as well, add a broker container in a dedicated suite.

### 35.3. Network Failures Do Not Simulate Themselves

Testing dropped connections or failover requires fault-injection tooling or specialized topologies rather than a single default PostgreSQL container.

## 36. Test Data and Security

Local test containers are not a place to dump production PII indiscriminately.

### 36.1. Prefer Synthetic Fixtures

Craft fixtures reflecting realistic:

- String lengths.
- Unicode characters.
- Numeric boundaries.
- FK relationships.
- Data distributions/skew when benchmarking.
- Transactional edge cases.

No real personal records are required.

### 36.2. When Extracted Data Must Be Used

Apply strict masking/anonymization, access controls, and retention limits; never commit dumps containing secrets or PII into Git repositories or container image layers.

### 36.3. Container Logs Can Leak Data

SQL logs, DB error messages, and bind parameters can expose sensitive values. Configure logging per environment and avoid archiving raw sensitive payloads indefinitely in CI artifacts.

### 36.4. Container Credentials

Disposable test credentials are fine for ephemeral test DBs; manage production credentials separately and never reuse production secrets in test code.

## 37. Choosing a Layered Test Strategy for Speed and Confidence

A sound pyramid:

```text
Tests
  |
  +-- Pure unit tests
  |     fast, no DB
  |
  +-- JPA contract integration tests
  |     real PostgreSQL container
  |     migrations + entity round-trip
  |
  +-- Concurrency/locking tests
  |     real DB, independent transactions
  |
  +-- Migration upgrade tests
  |     old schema + old data -> new schema
  |
  +-- Performance/load tests
  |     representative dataset and infrastructure
  |
  +-- Production-like staging validation
        deployment + full stack/operational settings
```

### 37.1. Local Developer Feedback

Unit tests run continuously; JPA container tests run per module or test group. CI should enforce strong integration coverage before merging or releasing.

### 37.2. Not Every Container Test Is a Good Integration Test

A test asserting only that the container started validates nothing about JPA. Assert schemas, mappings, behaviors, and transactions.

### 37.3. Not Every Integration Test Needs a Fresh Container

Sharing one properly isolated container reduces CI time while keeping reliability intact.

### 37.4. Simple Runs Should Not Rely on Live Internet Pulls Every Time

Use pinned images and CI image caches/mirrors per policy without allowing uncontrolled artifact drift.

## 38. Common Pitfalls Summary

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Claiming H2 proves PostgreSQL behavior | False passes | Run the real PostgreSQL engine |
| Treating H2 PostgreSQL mode as full parity | Misses JSONB/locks/DDL bugs | Test dependent features on real DBMS |
| Using `postgres:latest` | Non-reproducible builds | Pin image tag or digest |
| Hardcoding `localhost:5432` | Port collisions, wrong DB | Read container JDBC URL dynamically |
| Silently falling back to H2 | Wrong DB tested | Disable replacement, assert JDBC metadata |
| Running Hibernate `create` after migrations | Masks schema drift | Let migrations own schema exclusively |
| Testing migrations only on empty DB | Misses backfill failures | Add legacy-data upgrade tests |
| Testing commit visibility inside rollback-only tx | Misleading conclusions | Use independent transactions and EMs |
| `persist` then `find` in same EM | L1 cache hides read path | `flush`/`clear`, manage L2 cache |
| Expecting exceptions strictly at `flush` | Deferred constraints fail at `commit` | Cover exact DB constraint timing |
| Sharing one EM across two concurrent actors | No true concurrency | Use two EMs and two connections |
| Ordering races with `Thread.sleep` | Flaky tests | Use latches/barriers with timeouts |
| Asserting contiguous sequence IDs | Sequence gaps fail tests | Use returned IDs |
| Asserting index scans on 10 rows | Flaky / misguided assertions | Test index existence and realistic plans separately |
| Testing RLS with DB superuser | Policies silently bypassed | Use an application-like least-privilege role |
| Reusing DB across tests without cleanup | Cross-test data leaks | Rollback or clean fixtures deterministically |
| Spring context cached after container stops | Connection refused in later classes | Align Spring context and container lifecycles |
| Leaving JDBC driver unpinned | Binding discrepancies | Pin exact driver version |
| Not logging DB/provider versions | Hard-to-reproduce bugs | Log engine/provider metadata |
| Treating tiny-container timings as prod p99 | Wrong performance claims | Run dedicated benchmarks |
| Copying unmasked production dumps | PII leakage | Use synthetic data or proper masking |
| Exposing Docker socket to untrusted code | Host security risk | Enforce CI runtime security controls |
| Conflating infra startup errors with SQL failures | Confusing triage | Separate infra vs. test logs clearly |
| Booting containers for pure unit tests | Slow feedback loop | Follow the test pyramid |

## 39. Hands-On Exercises

### Exercise 1 — Choosing a DB for JSONB Queries

An application runs PostgreSQL `payload @> ...::jsonb`, while the team tests solely on H2.

**Question:** Do those tests verify PostgreSQL syntax and semantics?

**Answer:** No. Use a PostgreSQL container or appropriate PostgreSQL test instance.

### Exercise 2 — When Is H2 Needed?

A service contains only pure arithmetic domain methods with no `EntityManager`.

**Answer:** No database is needed at all; use fast unit tests.

### Exercise 3 — Ports

Two CI jobs run PostgreSQL Testcontainers in parallel on one host.

**Question:** Should both bind host port `5432`?

**Answer:** No. Use dynamic mapped ports and container-provided JDBC URLs.

### Exercise 4 — Schema Ownership

A test runs migrations and then runs Hibernate `ddl-auto=create`.

**Answer:** Unsuitable for verifying production migration contracts; turn JPA DDL generation off and execute real migrations.

### Exercise 5 — L1 Cache

A test runs `em.persist(p); em.find(id)` and passes.

**Answer:** It may only read from L1 cache; use `flush/clear` or a fresh context for real roundtrip verification.

### Exercise 6 — L2 Cache

After calling `clear()`, zero SQL SELECTs appear.

**Answer:** L2 cache may be serving the entity; disable/bypass it or measure SQL when testing the DB read path.

### Exercise 7 — `UNIQUE` Race

Two transactions both check a SKU does not exist and then insert it.

**Answer:** The DB `UNIQUE` constraint enforces the final invariant under concurrency; test with two independent transactions on a real DB.

### Exercise 8 — `@Version`

Two variables both call `em.find(Product.class, id)` inside one EM.

**Answer:** Not a two-transaction optimistic locking test; use EM A and EM B with independent commits.

### Exercise 9 — Foreign Key

`@JoinColumn(nullable=false)` exists on the entity, yet production migration omitted the FK.

**Answer:** Test against real migrations and DB constraints rather than inspecting annotations alone.

### Exercise 10 — `CHECK`

`Product.changePrice()` rejects negative prices, and the team assumes DB `CHECK` is verified.

**Answer:** False. Test DB `CHECK` directly via SQL/JDBC or a path bypassing domain/Bean Validation.

### Exercise 11 — Deferred Constraint

`flush()` succeeds while `commit()` throws.

**Answer:** Likely a deferred constraint; tests must span commit boundaries.

### Exercise 12 — Sequences

A test hardcodes the second Product ID to `2` after a prior rollback.

**Answer:** Brittle; sequences do not typically roll back.

### Exercise 13 — Upgrade Migrations

Migrations pass on an empty DB, yet production holds legacy data.

**Answer:** Add upgrade tests starting from old schema + legacy fixture rows and verify backfills.

### Exercise 14 — Timezones

A test uses `LocalDateTime` on a UTC JVM while production uses a different DB session timezone.

**Answer:** Test timestamp semantics per explicit policy on the real DBMS with matching timezone configs.

### Exercise 15 — Testcontainers Version Upgrade

Upgrading Testcontainers to a new major version breaks an older `PostgreSQLContainer` import.

**Answer:** Check the module and package API for that exact pinned version rather than mixing docs from different majors.

### Exercise 16 — CI Missing Container Daemon

Tests pass locally, yet CI fails to connect to a Docker daemon.

**Answer:** Infrastructure configuration error, not a JPA query bug; configure a supported container runtime on CI runners.

### Exercise 17 — RLS

A test runs as PostgreSQL superuser and claims to verify app tenant isolation policies.

**Answer:** Insufficient because privileged roles bypass RLS. Test with least-privilege runtime-like roles.

### Exercise 18 — Indexes

A PostgreSQL container holds 20 Products and `EXPLAIN` picks a sequential scan despite an index existing.

**Answer:** Normal behavior—seq scans are often cheaper on tiny tables. Test index existence and benchmark realistic volumes separately.

### Exercise 19 — Connection Pooling

A tenant session setting persists when a pooled connection is reused.

**Answer:** Test transaction-local settings and pool reset hooks, not just schema permissions.

### Exercise 20 — Production Parity

A PostgreSQL container matches the production engine version while production runs replicas and 1 TB of data.

**Answer:** The container validates engine semantics, not replica lag, failover, or production p99 performance.

## 40. Self-Check Questions

**1. What is the main goal of using a real DBMS inside a container?**

To verify behaviors tied to engine semantics, dialect, schema, constraints, and transactions using the target DBMS itself.

**2. Does H2 PostgreSQL mode completely replace PostgreSQL?**

No.

**3. Is Testcontainers a JPA provider?**

No. It manages test containers; JPA still runs through Hibernate, EclipseLink, or another provider.

**4. Why pin PostgreSQL image versions?**

To guarantee reproducibility and know the exact runtime being verified.

**5. Why avoid hardcoding `localhost:5432`?**

Containers map dynamically to host ports and may run concurrently.

**6. Where should tests obtain the JDBC URL?**

From the running container instance.

**7. Can `@DataJpaTest` swap the datasource for an embedded DB?**

Yes, depending on configuration; disable replacement when testing PostgreSQL.

**8. What is `@DynamicPropertySource` used for?**

Supplying dynamic container datasource properties into the Spring test context.

**9. Is `@ServiceConnection` part of the JPA standard?**

No; it is a Spring Boot integration feature where supported.

**10. Why run Flyway/Liquibase migrations in tests?**

To verify the actual schema deployed in production, not just provider-generated DDL.

**11. Is Hibernate `ddl-auto=validate` standard JPA?**

No; it is a Hibernate/Spring configuration setting.

**12. Why avoid running JPA create/drop after migrations?**

It can overwrite the schema or mask broken migrations.

**13. Does running migrations on an empty DB verify legacy-data backfills?**

No, not adequately.

**14. What is needed to test commit visibility?**

Writer commit plus a fresh reader transaction and persistence context.

**15. Does `flush` mean `commit`?**

No.

**16. Does `clear` guarantee a SQL SELECT fires?**

No; L2 cache may intercept.

**17. Does a `@Version` test need one EM or multiple EMs?**

Typically at least two independent EMs and transactions to produce a conflict.

**18. Why test constraints on a real DB?**

To prove physical constraint enforcement and check timing, not just metadata or Java validation.

**19. When can a constraint fail at `commit`?**

When the DB uses deferred constraints or commit-time transaction checks.

**20. Is transaction isolation identical across all DBMSs?**

No.

**21. Can a Java `exists` check reliably prevent a `UNIQUE` race?**

No.

**22. Where should PostgreSQL `JSONB` queries be tested?**

On real PostgreSQL, such as inside a container.

**23. Will an index scan always be chosen whenever an index exists?**

No; the optimizer picks plans based on estimated cost and data statistics.

**24. Do containers automatically provide production data volumes?**

No.

**25. Do containers automatically simulate replica failover?**

No.

**26. What must RLS tests pay attention to regarding DB roles?**

Use roles and permissions matching the runtime app to prevent superuser bypass.

**27. From what starting state should migration tests run?**

At least from an empty DB; upgrade tests also require legacy schemas populated with historical fixtures.

**28. Why do sequence IDs exhibit gaps?**

Rollbacks, concurrency, and sequence allocation semantics do not return consumed sequence values.

**29. What is the advantage of a static `@Container`?**

Amortizes container startup across test methods when test data isolation is maintained.

**30. Why avoid enabling reusable containers by default in CI?**

Risk of leaking state and losing clean disposable reproducibility.

**31. What security risk does a container runtime socket carry?**

Broad host-level privileges requiring strict CI security controls.

**32. Why not copy production data casually into test containers?**

Risk of exposing PII and secrets; prefer synthetic fixtures or governed masking.

**33. When are direct JDBC assertions needed?**

When inspecting physical DB constraints, column values, triggers, or bypassing ORM caching.

**34. Do pure Java unit tests need a DB container?**

No, when testing pure Java logic.

**35. What is the single most important principle when choosing a test database?**

Use the matching DBMS and version whenever correctness depends on DBMS behavior, while staying clear-eyed about remaining production-parity gaps.

## 41. End-to-End Scenario: Migrating From H2 JPA Tests to PostgreSQL Containers

A team builds a Catalog API using Spring Data JPA/Hibernate and deploys to PostgreSQL.

### 41.1. Initial Phase

The team ran:

```text
@DataJpaTest
  -> H2 in-memory
  -> Hibernate creates schema
  -> repository.save(product)
  -> repository.findById(id)
```

Tests stayed green, yet production deployment failed with:

- Migration missing `product_id_seq`.
- Unique constraint differing from expectations.
- Native JSONB query failing on a cast.
- Date/time conversion discrepancy.
- A lock timeout appearing only under concurrent writes.

### 41.2. Scoping the New Tests

The team does not need to move every unit test onto PostgreSQL. They add **JPA PostgreSQL contract tests** covering:

1. Migrations.
2. Entity roundtrips.
3. ID generation.
4. Foreign keys, `UNIQUE`, and `CHECK` constraints.
5. Native JSONB queries.
6. Commit visibility.
7. Optimistic and pessimistic locking.
8. Transaction rollback and error mapping.

### 41.3. Updated Architecture

```text
JUnit / @DataJpaTest
       |
       v
PostgreSQL Testcontainers
       |
       v
Flyway migrations
       |
       v
Hibernate validate (optional, provider-specific)
       |
       v
JPA repository tests
```

### 41.4. Adding Negative Tests

Beyond “create Product succeeds,” tests verify:

- Duplicate SKU rejection.
- Nonexistent Category ID rejection.
- Negative price when bypassing domain validation.
- Missing or misconfigured ID sequence.
- JSONB queries with realistic filters.
- Stale `@Version` rejection.
- Two transactions updating the same record concurrently.
- Connection/session settings under RLS tests.

### 41.5. Deterministic Fixtures

Fixtures include a Category, multiple Products, boundary `BigDecimal` amounts, varied JSON payloads, and timestamped records governed by an explicit timezone policy.

### 41.6. Distinguishing Conclusions

**What can be claimed:**

- Mappings and migrations execute on the pinned PostgreSQL version.
- Constraints, JSONB queries, and transactions are verified on that engine.
- PostgreSQL-specific failures are surfaced before deployment.

**What cannot yet be claimed:**

- Production p99 matches the test container.
- Replicas and failover work smoothly.
- An upgrade migration over 1 TB of data avoids locking tables for too long.
- Runtime app roles are secure if tests ran as superuser.
- Zero risks remain around connection pooling, networking, or wider concurrency.

### 41.7. Completing the Test Strategy

A mature pipeline separates tiers:

```text
Every code change:
  pure unit tests
  JPA container integration tests
  migration-from-empty tests

When schema changes:
  migration upgrade tests with historical fixtures

When concurrency changes:
  locking/version/transaction tests

Before critical release:
  production-like performance and staging verification
```

Each tier answers one clear question without equating a single container with the entire production environment.

## 42. Practical Design Checklist

Before introducing containers into a JPA test suite, ask:

1. **Which DBMS must behave identically?** PostgreSQL, MySQL, or another engine?
2. **What is the target version?** Are image, driver, and provider versions pinned?
3. **Who owns schema creation?** Migrations or JPA schema generation?
4. **Is the real database truly hit?** Were JDBC datasource and metadata verified?
5. **Are transaction boundaries right?** Rollback vs. real commit?
6. **Are L1/L2 caches controlled?** Do `persist/find` tests actually reload persisted state?
7. **Are physical constraints tested directly, not just annotations?**
8. **Are two `EntityManager`s/connections used for concurrency tests?**
9. **Are edge-case and legacy-upgrade data fixtures covered?**
10. **Are least-privilege DB roles tested when using RLS?**
11. **Are timezone, collation, decimal precision, and JSON tested where required?**
12. **Are hardcoded host ports, real credentials, and `latest` image tags avoided?**
13. **Are container lifetime and cleanup policies well defined?**
14. **Do CI runners provide properly secured container runtimes?**
15. **Are infrastructure failures separated cleanly from test assertion failures?**
16. **Are remaining production-parity gaps understood?**
17. **Are pure unit tests kept independent of Docker?**
18. **Are engine/driver/provider versions logged for bug reproduction?**

This checklist defines test contracts without forcing every single test to spin up every service.

## 43. Conclusion

**Running a real DBMS inside a container** is an essential JPA testing technique whenever correctness depends on target DBMS semantics. It runs queries, JDBC bindings, constraints, migrations, and transactions on the **same engine** as production rather than a simulator or differing SQL dialect.

Key takeaways:

1. **In-memory databases are not full replicas of production DBMSs.** Compatibility modes cover only part of the differences.
2. **Match DBMS and version to what must be proven.** Pin image, driver, and JPA provider versions for reproducibility.
3. **Run real migrations inside integration tests** when migrations own the production schema.
4. **Never let JPA create/drop overwrite migration schemas** and conclude production migrations are valid.
5. **Connect using Testcontainers' dynamic host/port**, never hardcoded ports.
6. **Verify the `DataSource` actually points to the container**, especially where Spring test slices might substitute an embedded DB.
7. **Test `INSERT`/`UPDATE`/`DELETE`, relationships, converters, and constraints via roundtrips** with proper `flush`/`clear` and cache control.
8. **Use independent transactions to test locking, optimistic conflicts, and commit visibility**; rollback-only tests never prove committed writes.
9. **Test DB-specific features on that exact engine**—such as PostgreSQL JSONB/RLS, partial indexes, and deferred constraints.
10. **Separate correctness tests from performance tests.** Tiny-dataset containers do not simulate production query plans or p99 latency.
11. **Keep test data and container lifecycles isolated**, preventing flakiness from leaked fixtures, sequence assumptions, or stale Spring context caches.
12. **Never copy production secrets or PII into containers** and govern CI container runtime permissions carefully.
13. **Stay mindful of production-parity limits:** data volumes, distributed topologies, replication, managed-service constraints, networking, roles, and scale still require dedicated validation.

The goal is never “Docker for every test,” but a layered testing strategy: **fast unit tests for pure Java logic, real-DBMS JPA integration tests for database semantics, migration/concurrency tests for change safety, and production-like validation for performance and operations**. When every layer has a crisp purpose, database-specific defects surface early without slowing the entire test suite down or making it brittle.
