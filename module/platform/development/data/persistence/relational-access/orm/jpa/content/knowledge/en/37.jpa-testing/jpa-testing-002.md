# Setting Up a Persistence Unit and Controlled Test Schema

A JPA test is only trustworthy when its author knows precisely **which entities are managed, which database is being used, where the schema comes from, when transactions begin and end, and whether data from a previous test still affects subsequent tests**.

The following example looks like an integration test:

```java
@Test
void saveProduct() {
    EntityManager em = emf.createEntityManager();
    em.persist(new CatalogProduct(1L, 7L, "SKU-01",
            new BigDecimal("120.00")));
    assertNotNull(em.find(CatalogProduct.class, 1L));
    em.close();
}
```

However, this snippet has no valid write transaction, leaves unknown how `emf` is configured, leaves unknown whether the schema has a `catalog_products` table, lacks database isolation, and if an object remains in the persistence context, `find()` does not prove data was committed to the database.

To test JPA properly, you need to build a **controlled test harness**:

```text
JUnit 5
   │
   ├─ Choose a dedicated test database with an explicit version
   ├─ Apply versioned schema migrations
   ├─ Bootstrap EntityManagerFactory from the persistence unit
   ├─ Give each test an independent EntityManager and transaction
   ├─ Prepare fixtures, call flush/commit deliberately
   ├─ Verify results using a fresh context
   ├─ Rollback/clean up data on failure
   └─ Close EntityManagerFactory and database resources
```

The lesson **"Setting Up a Persistence Unit and Controlled Test Schema"**, part of the **JPA Testing** chapter under **Data Persistence Relational Access ORM JPA**, walks through setting up this entire flow using **Jakarta Persistence, JUnit Jupiter, PostgreSQL Testcontainers, and Flyway**. It also covers in-memory databases, Spring Data JPA, JTA, schema lifecycles, data isolation, and common false-positive test pitfalls.

Examples use `jakarta.persistence` syntax from Jakarta Persistence 3.x. In legacy JPA projects using `javax.persistence`, adjust APIs/packages and library versions for compatibility; never randomly mix the two namespaces. SQL migration snippets illustrate PostgreSQL and are not portable to every database by default.

**Core principle:** tests must control both the *persistence unit* and the *actual schema and transactions*, rather than merely checking whether a repository method returns the expected in-memory object.

---

## 1. What Is a Persistence Unit?

A **persistence unit** is a configuration set defining the JPA environment that `EntityManagerFactory` uses to create `EntityManager` instances.

Directly or via a framework, it includes:

- The persistence unit name.
- The JPA provider (e.g., Hibernate ORM, EclipseLink).
- Managed entity classes.
- Connection/DataSource and database dialect.
- Transaction type: resource-local or JTA.
- Mappings, converters, and entity listeners.
- Validation mode and optional lifecycle integration.
- Schema generation/validation settings.
- Shared cache settings.
- Other provider-specific properties.

Conceptual diagram:

```text
persistence-unit: catalog-test
   ├─ Provider: Hibernate ORM
   ├─ Entity: CatalogProduct
   ├─ Transaction: RESOURCE_LOCAL
   ├─ JDBC: PostgreSQL test container
   ├─ Schema: Flyway migrations
   ├─ Hibernate mapping check: validate
   └─ EntityManagerFactory
        ├─ EntityManager test #1
        ├─ EntityManager test #2
        └─ EntityManager test #3
```

`EntityManagerFactory` represents a relatively durable configuration over the lifecycle of a test suite/class and is typically expensive to bootstrap. `EntityManager` is lighter and **not thread-safe**; never share one EntityManager across multiple tests running in parallel.

## 2. A Persistence Unit Is Not a Database

Two easily confused concepts:

| Component | What does it determine? | What does it NOT do on its own? |
| --- | --- | --- |
| Persistence unit | Entity mappings, provider, transaction, connection config | Does not guarantee the schema has been migrated |
| Database/schema | Tables, columns, types, PK/FK/UNIQUE/CHECK, indexes | Does not create Java entity metadata |
| EntityManagerFactory | Bootstraps and creates contexts | Does not isolate data per test |
| EntityManager | Persistence context, managed entities, operations | Not equivalent to a committed transaction |
| EntityTransaction | Begin/commit/rollback for RESOURCE_LOCAL | Must not be used in place of a JTA container |
| Migration tool | Deploys deterministic schema versions | Does not test entity lifecycles on behalf of JPA |

A test can bootstrap `EntityManagerFactory` successfully yet fail on its first query because the table does not exist. Conversely, the schema may be correct while entity mappings or the transaction type are wrong.

**Both must be verified: JPA configuration and database state before running business assertions.**

## 3. Why Must the Test Schema Be Controlled?

A schema lacking constraints can make tests pass green even though production rejects the operation:

```sql
-- Weak test schema: does not enforce uniqueness or prevent negative values.
CREATE TABLE catalog_products (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT,
    sku VARCHAR(64),
    unit_price NUMERIC(12,2)
);
```

In production, you might require:

```sql
tenant_id BIGINT NOT NULL,
sku VARCHAR(64) NOT NULL,
unit_price NUMERIC(12,2) NOT NULL,
UNIQUE (tenant_id, sku),
CHECK (unit_price >= 0)
```

If a JPA integration test runs against a weak schema, it fails to prove behavior at `flush()`/`commit()` under real constraints.

A controlled test schema should:

1. Be created from a reproducible, versioned source.
2. Have types/constraints/indexes matching production for key guarantees.
3. Not depend on leftover schema state from a previous run.
4. Have clear ownership, never pointing accidentally to a shared database.
5. Seed and clean up data independently between tests.
6. Verify migration success before bootstrapping JPA.
7. Never hold privileges to drop a production schema.
8. Specify explicit DB/dialect version settings.

## 4. Choosing the Right Test Level

Not every test needs a database container:

| Test type | Infrastructure | Suitable for testing |
| --- | --- | --- |
| Pure unit test | No DB/JPA provider | Domain methods, pure business rules |
| JPA mapping/integration test | EntityManager + real DB | Persist/merge/remove, callbacks, flush, queries |
| Repository slice test | Spring test context, DB | Repository JPQL, mappings, constraints |
| Service transaction test | JPA + transaction manager | Propagation, commit/rollback, concurrency |
| Database migration test | DB engine + migration tool | Schema, constraints/indexes |
| End-to-end test | API, JPA, DB, services | Cross-layer contracts |

Consequence: **Mockito mocking `EntityManager` cannot replace a JPA integration test**, yet not every domain calculation needs PostgreSQL started either.

This lesson focuses on **JPA integration tests and schema tests**, not replacing unit tests.

---

## 5. Two Test Database Options

### Option A: In-Memory Database

For example, H2 can be fast for small development feedback loops:

```text
jdbc:h2:mem:catalogtest;DB_CLOSE_DELAY=-1
```

Advantages include fast startup, no Docker required, and ease of spinning up separate databases. However, H2 **is not real PostgreSQL/MySQL/SQL Server**. Differences may exist in:

- Data types and precision.
- SQL dialect/functions.
- Collation and Unicode.
- CHECK/UNIQUE/FK behavior, especially NULL semantics.
- Transaction isolation and locking.
- Generated IDs, sequences.
- Partial/expression indexes.
- Deferred constraints.
- JSON, arrays, timestamp/timezone.
- SQL planner and execution plans.

Compatibility mode cannot guarantee all production semantics. Use H2 for tightly scoped tests; if you need to assert constraints/schema/transactions on PostgreSQL, **test on PostgreSQL**.

### Option B: Container Running the Production DB Engine

`Testcontainers` launches a disposable database:

```java
@Container
static PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine");
```

Advantages:

- SQL engine, transactions, and constraints closely match real PostgreSQL.
- Container is independent of the developer's local database.
- Versions can be pinned and run in CI.
- Schema can be tested using migrations.
- No manual DB creation required each run.

Limitations: requires a compatible container runtime, image availability, startup time, and machine/CI resources. The image version must be pinned and compatibility-tested by the project—do not arbitrarily use `latest`.

## 6. Resource-Local vs. JTA: Choose One Clear Model

JPA supports two primary transaction types:

| Property | RESOURCE_LOCAL | JTA |
| --- | --- | --- |
| Transaction ownership | Application via `EntityTransaction` | Container / transaction manager |
| Begin | `em.getTransaction().begin()` | JTA / Spring manager |
| Commit | `em.getTransaction().commit()` | JTA / Spring manager |
| Suitable for | Small Java SE JUnit fixtures, explicit local tests | Jakarta EE or apps with a transaction framework |
| Requirement | EntityManager with appropriate JDBC connection | Persistence unit / DataSource participating in JTA |
| Pitfall | Forgetting begin/commit, reading L1 and assuming saved | Calling `getTransaction()` on a container-managed EM |

In standalone JUnit examples, we use **RESOURCE_LOCAL**. When moving to Spring/JTA, keep the testing goals intact while swapping the transaction harness; do not copy `begin()/commit()` calls into Spring-managed services.

### Why Choose RESOURCE_LOCAL for Examples?

It makes boundaries explicit:

```java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    em.persist(product);
    em.flush(); // Synchronized, NOT yet committed.

    em.getTransaction().commit(); // Ends transaction.
} finally {
    em.close();
}
```

When a test needs to prove a real commit, calling `commit()` explicitly avoids confusion with test frameworks that automatically roll back after each method.

## 7. Example Directory Structure

A project layout:

```text
project/
├─ pom.xml or build.gradle
├─ src/
│  ├─ main/
│  │  └─ java/com/example/jpa/
│  │     └─ CatalogProduct.java
│  └─ test/
│     ├─ java/com/example/jpa/
│     │  └─ CatalogPersistenceIT.java
│     └─ resources/
│        ├─ META-INF/
│        │  └─ persistence.xml
│        └─ db/migration/
│           └─ V1__create_catalog_products.sql
```

`persistence.xml` under `src/test/resources/META-INF` allows tests to select a dedicated persistence unit. Migrations sit in test resources in this example; **in real projects, consider using production migrations in `src/main/resources/db/migration`** to test the exact schema that will be deployed rather than maintaining two diverging DDL copies.

When using production migrations, tests can add separate test-only seed/fixture scripts without altering the canonical schema source.

---

## 8. Required Dependencies

To run the Jakarta Persistence + PostgreSQL + Flyway + JUnit example:

- Jakarta Persistence API matching the provider version.
- A JPA provider (e.g., Hibernate ORM).
- PostgreSQL JDBC driver.
- JUnit Jupiter API/engine.
- Testcontainers PostgreSQL module and Testcontainers JUnit Jupiter integration.
- Flyway core and its PostgreSQL support module if required by your Flyway version.
- A logging implementation if needed.
- Jakarta Validation API/provider if testing the Bean Validation lifecycle.

**Do not mix a Hibernate ORM build using `javax.persistence` with the `jakarta.persistence` API.** Dependency versions should be managed via a compatible BOM/platform; do not pull the latest version of each dependency independently without checking compatibility.

A build file containing only the Jakarta Persistence API without a provider will not implement JPA. Likewise, the Testcontainers PostgreSQL module does not create entity mappings or migrations on its own.

### Aligning Versions with Project Contracts

A stack must stay consistent across:

```text
Java runtime
   ↔ Jakarta Persistence API
   ↔ Hibernate ORM version
   ↔ PostgreSQL JDBC driver
   ↔ Flyway support modules
   ↔ JUnit Jupiter / Testcontainers
   ↔ PostgreSQL Docker image version
```

Do not assume PostgreSQL JDBC driver version A supports every database version B, or that a newer Flyway core bundles every DB plugin without checking the project's docs/version manifest.

## 9. Sample Entity with Application-Assigned Identifier

To make IDs and SQL timing easy to trace, use an entity without `@GeneratedValue`:

```java
package com.example.jpa;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
@Table(name = "catalog_products")
public class CatalogProduct {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "sku", nullable = false, length = 64)
    private String sku;

    @Column(name = "unit_price",
            nullable = false,
            precision = 12,
            scale = 2)
    private BigDecimal unitPrice;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected CatalogProduct() {
        // JPA requires an appropriate no-arg constructor.
    }

    public CatalogProduct(
            Long id,
            Long tenantId,
            String sku,
            BigDecimal unitPrice) {
        this.id = id;
        this.tenantId = tenantId;
        this.sku = sku;
        this.unitPrice = unitPrice;
    }

    public Long getId() {
        return id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public String getSku() {
        return sku;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public Long getVersion() {
        return version;
    }

    public void changePrice(BigDecimal newPrice) {
        this.unitPrice = newPrice;
    }
}
```

In this example, `changePrice` intentionally omits a non-negative price check so that the DB `CHECK` constraint can be tested separately. **In a production domain**, negative prices should typically be blocked early via value objects / domain methods / Bean Validation; the DB remains the final guardrail.

`@Version` is included so future tests can check optimistic locking. It does not replace UNIQUE/CHECK.

### Why Omit IDENTITY in the First Example?

With `GenerationType.IDENTITY`, the provider may need to INSERT immediately at `persist()` to fetch the ID, changing SQL timing compared to assigned IDs or sequences. When a lesson focuses on `flush` and transactions, assigned IDs reduce variables. This **is not a recommendation to use assigned IDs for every application**.

## 10. Migrations: Schema as an Explicit Source of Truth

File `V1__create_catalog_products.sql`:

```sql
CREATE TABLE catalog_products (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(64) NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,

    CONSTRAINT uq_catalog_product_tenant_sku
        UNIQUE (tenant_id, sku),

    CONSTRAINT ck_catalog_product_nonnegative_price
        CHECK (unit_price >= 0)
);
```

This is PostgreSQL-compatible DDL.

Meaningful constraints:

- `PRIMARY KEY(id)`: a unique entity identity.
- `tenant_id NOT NULL`: no Product without a tenant.
- `UNIQUE(tenant_id, sku)`: SKUs cannot duplicate **within a single tenant**.
- `CHECK(unit_price >= 0)`: negative prices cannot commit per the DB constraint.
- `NUMERIC(12,2)`: exact decimal with fixed scale.
- `version`: stores the optimistic version.

These constraints also protect non-ORM write paths like JDBC or native SQL. Tests relying solely on `@Column` annotations without a real schema do not prove they work.

### Should Entity Annotations Also Generate Tables?

If Flyway creates the schema, **do not simultaneously enable another DDL tool to auto-create tables** without a deliberate reason. To have JPA only validate mappings against the schema, use the provider's schema-validation setting; avoid two DDL sources fighting each other.

## 11. Minimal `persistence.xml` for Testing

Create `src/test/resources/META-INF/persistence.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">

    <persistence-unit
        name="catalog-test"
        transaction-type="RESOURCE_LOCAL">

        <provider>
            org.hibernate.jpa.HibernatePersistenceProvider
        </provider>

        <class>com.example.jpa.CatalogProduct</class>

        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <validation-mode>AUTO</validation-mode>

        <properties>
            <!-- Only validate mapping against the migrated schema.
                 This property is Hibernate-specific. -->
            <property
                name="hibernate.hbm2ddl.auto"
                value="validate"/>
        </properties>
    </persistence-unit>
</persistence>
```

Details:

1. `name="catalog-test"` is the lookup name at bootstrap.
2. `RESOURCE_LOCAL` allows calling `em.getTransaction()`.
3. `provider` explicitly specifies Hibernate ORM; some projects rely on provider auto-discovery.
4. `<class>` registers entities in a Java SE test harness.
5. `exclude-unlisted-classes=true` makes explicit which entities belong to the unit; if there are relationships to other entities, all of them must be registered.
6. `AUTO` uses a Bean Validation provider if available per integration semantics; it does not guarantee annotations are checked if the runtime lacks an implementation.
7. `hibernate.hbm2ddl.auto=validate` is **Hibernate-specific**: it checks certain mapping/schema aspects instead of creating tables.
8. JDBC connection properties will be supplied by the test at bootstrap—do not hardcode host/user/password in this file.

Do not mistake `hibernate.hbm2ddl.auto=validate` for a full check of all indexes, CHECK, and unique constraints. Provider schema validation typically focuses on tables/columns/types and does not replace migration/schema integration tests.

## 12. How JPA Finds the Persistence Unit

In Java SE:

```java
EntityManagerFactory emf =
    Persistence.createEntityManagerFactory("catalog-test");
```

JPA looks for `META-INF/persistence.xml` on the runtime classpath and the persistence unit with the matching name.

Common mistakes:

- Misplacing the file at `src/test/resources/persistence.xml`.
- Unit name differs from `catalog-test`.
- Test resources excluded from the classpath by the build tool.
- Entity classes not declared/scanned.
- Provider class missing from the classpath.
- Incompatible `javax.persistence` and `jakarta.persistence` versions.
- Multiple persistence units sharing the same name.
- Missing driver or JDBC URL.
- Runtime profile loading a different config than expected.

A test should fail fast on bootstrap errors in setup rather than letting configuration failures cascade across dozens of tests.

## 13. Why Pass JDBC Settings at Bootstrap?

When tests use Testcontainers, the host port/password are generated or determined at runtime. Do not hardcode:

```xml
<property name="jakarta.persistence.jdbc.url"
          value="jdbc:postgresql://localhost:5432/production"/>
```

Instead, pass overrides:

```java
Map<String, Object> properties = Map.of(
    "jakarta.persistence.jdbc.url",
    postgres.getJdbcUrl(),

    "jakarta.persistence.jdbc.user",
    postgres.getUsername(),

    "jakarta.persistence.jdbc.password",
    postgres.getPassword(),

    "jakarta.persistence.jdbc.driver",
    "org.postgresql.Driver",

    "hibernate.hbm2ddl.auto",
    "validate"
);

EntityManagerFactory emf =
    Persistence.createEntityManagerFactory(
        "catalog-test",
        properties
    );
```

This is a **Java SE RESOURCE_LOCAL** example, not JTA DataSource wiring. With Spring Boot, use the framework-managed DataSource and transaction manager rather than opening extra `EntityManagerFactory` instances arbitrarily.

Obtaining the JDBC URL from the container prevents tests from accidentally pointing at a running developer or production database.

---

## 14. Testcontainers + Flyway + JPA: Initialization Order

The proper sequence is typically:

```text
Start PostgreSQL container
           │
           ▼
Get JDBC URL / username / password
           │
           ▼
Run Flyway migrations
           │
           ▼
Bootstrap EntityManagerFactory (schema validate)
           │
           ▼
@BeforeEach: reset fixture data
           │
           ▼
@Test: begin → persist/query/flush → commit/rollback
           │
           ▼
Readback via fresh EntityManager
           │
           ▼
@AfterAll: close EntityManagerFactory
           │
           ▼
Stop container
```

If Hibernate validates the schema **before** Flyway migrates, startup may fail with `missing table`. If Hibernate creates the schema itself and Flyway runs afterward, you may hit `relation already exists` or schema drift.

A test harness must have **one DDL source with clear ownership**.

## 15. Complete JUnit 5 Integration Test Fixture

Skeleton example in `CatalogPersistenceIT.java`:

```java
package com.example.jpa;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.math.BigDecimal;
import java.util.Map;
import java.util.function.Consumer;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class CatalogPersistenceIT {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    private static EntityManagerFactory emf;

    @BeforeAll
    static void setUpPersistenceUnit() {
        Flyway.configure()
            .dataSource(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword()
            )
            .locations("classpath:db/migration")
            .load()
            .migrate();

        Map<String, Object> overrides = Map.of(
            "jakarta.persistence.jdbc.url",
            postgres.getJdbcUrl(),
            "jakarta.persistence.jdbc.user",
            postgres.getUsername(),
            "jakarta.persistence.jdbc.password",
            postgres.getPassword(),
            "jakarta.persistence.jdbc.driver",
            "org.postgresql.Driver",
            "hibernate.hbm2ddl.auto",
            "validate"
        );

        emf = Persistence.createEntityManagerFactory(
            "catalog-test",
            overrides
        );
    }

    @AfterAll
    static void closePersistenceUnit() {
        if (emf != null) {
            emf.close();
        }
    }

    @BeforeEach
    void resetData() {
        inTransaction(em -> {
            em.createQuery("DELETE FROM CatalogProduct p")
                .executeUpdate();
        });
    }

    static void inTransaction(Consumer<EntityManager> work) {
        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();
            work.accept(em);
            tx.commit();
        } catch (RuntimeException failure) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
            }
            throw failure;
        } finally {
            em.close();
        }
    }

    // @Test methods in the following sections.
}
```

The Testcontainers JUnit extension manages the lifecycle of the static `@Container` before `@BeforeAll` and cleans it up after the class finishes. Flyway runs on the newly created DB prior to JPA schema validation. The sample code assumes dependencies/versions are properly configured and the migration resource path is correct.

### Why Does `@BeforeEach` Delete Data?

The example only has one table, so a simple JPQL bulk DELETE ensures each test begins with an empty table. However, this **is only a strategy for small fixtures**:

- JPQL bulk DELETE bypasses per-entity callbacks and does not synchronize L1 managed entities.
- With foreign keys, child tables may need to be deleted before parent tables.
- Parallel tests running against the same database will interfere with each other.
- If triggers/audit tables exist, corresponding cleanup is needed.
- With multi-table datasets, transaction rollback, per-test schemas/containers, or test data builders may be more suitable.

Never execute unbounded global DELETE/TRUNCATE on a database containing shared data.

---

## 16. First Test: Persist and Reload in a Fresh Context

```java
@Test
void persistedProductIsVisibleAfterCommit() {
    inTransaction(em -> {
        CatalogProduct product = new CatalogProduct(
            101L,
            7L,
            "SKU-101",
            new BigDecimal("125.00")
        );

        em.persist(product);
        em.flush(); // SQL synchronized, not yet committed.
    });

    EntityManager fresh = emf.createEntityManager();

    try {
        CatalogProduct persisted = fresh.find(
            CatalogProduct.class,
            101L
        );

        assertNotNull(persisted);
        assertEquals("SKU-101", persisted.getSku());
        assertEquals(7L, persisted.getTenantId());

        assertEquals(
            0,
            new BigDecimal("125.00").compareTo(
                persisted.getUnitPrice()
            )
        );
    } finally {
        fresh.close();
    }
}
```

What is verified:

1. The entity is persisted within a transaction.
2. Explicit flush allows observing persistence synchronization.
3. `inTransaction` has committed before returning.
4. A new `EntityManager` reads the row rather than retrieving the object from the old L1 context.
5. Decimal values are compared using `compareTo` to avoid scale differences in `BigDecimal.equals` after DB mapping.

If `em.persist` merely keeps the entity in L1 without committing, a test reading from the same EntityManager may still find it; that is not proof the database stored it.

## 17. `flush()` Is Not `commit()`

You can visualize it as:

```text
em.persist(product)
     │
     ▼
Product managed in L1
     │
     ▼
em.flush()
  └─ INSERT sent into the database transaction
     │
     ├─ ROLLBACK → row not committed
     └─ COMMIT   → row committed
```

With certain ID generation strategies, the INSERT may fire before an explicit flush; thus exact SQL timing varies by provider/ID strategy. Still, **flush does not equal a durable commit** is a critical rule.

Tests for commit and rollback must check after transaction completion, not solely rely on object state.

## 18. Testing Rollback Actually Discards the Row

A test-only exception:

```java
static final class AbortForTest extends RuntimeException {
}
```

JUnit test:

```java
@Test
void rollbackDoesNotCommitProduct() {
    assertThrows(AbortForTest.class, () ->
        inTransaction(em -> {
            em.persist(new CatalogProduct(
                202L, 7L, "SKU-202",
                new BigDecimal("30.00")
            ));

            em.flush();

            throw new AbortForTest();
        })
    );

    EntityManager fresh = emf.createEntityManager();

    try {
        assertNull(fresh.find(CatalogProduct.class, 202L));
    } finally {
        fresh.close();
    }
}
```

Here `flush` issued an INSERT inside the transaction, yet the transaction rolled back so a fresh context cannot find the row. This test proves the difference between **SQL sent** and **data committed**.

Do not use the same entity instance after rollback to infer database state; the Java object may still retain its ID and previous values.

## 19. Testing Database UNIQUE Constraints

The schema specifies `UNIQUE(tenant_id, sku)`. Test:

```java
@Test
void duplicateSkuWithinTenantIsRejected() {
    inTransaction(em -> {
        em.persist(new CatalogProduct(
            301L, 7L, "SKU-X",
            new BigDecimal("10.00")
        ));
    });

    RuntimeException failure = assertThrows(
        RuntimeException.class,
        () -> inTransaction(em -> {
            em.persist(new CatalogProduct(
                302L, 7L, "SKU-X",
                new BigDecimal("20.00")
            ));
            em.flush();
        })
    );

    assertTrue(
        containsSqlState(failure, "23505"),
        "Expected PostgreSQL unique violation"
    );
}
```

SQLState helper for PostgreSQL:

```java
static boolean containsSqlState(
        Throwable failure,
        String expectedState) {

    Throwable current = failure;

    while (current != null) {
        if (current instanceof java.sql.SQLException sql
                && expectedState.equals(sql.getSQLState())) {
            return true;
        }

        current = current.getCause();
    }

    return false;
}
```

`23505` is PostgreSQL's unique violation code. When using another DB, SQLState/vendor codes and provider exception wrapping may differ; choose assertions tailored to the actual DB.

This test does not invoke Bean Validation in place of UNIQUE. It deliberately verifies **the real database constraint rejected the duplicate**.

## 20. Testing CHECK Constraints

DDL:

```sql
CONSTRAINT ck_catalog_product_nonnegative_price
CHECK (unit_price >= 0)
```

Test:

```java
@Test
void negativePriceIsRejectedByDatabase() {
    RuntimeException failure = assertThrows(
        RuntimeException.class,
        () -> inTransaction(em -> {
            em.persist(new CatalogProduct(
                401L,
                7L,
                "SKU-NEGATIVE",
                new BigDecimal("-1.00")
            ));
            em.flush();
        })
    );

    assertTrue(
        containsSqlState(failure, "23514"),
        "Expected PostgreSQL CHECK violation"
    );
}
```

`23514` is PostgreSQL's CHECK violation. In the example entity, `@DecimalMin` is absent intentionally to isolate testing the DB CHECK constraint. If a project adds Bean Validation, an exception may fire before SQL; in that case, DB constraint tests should use a controlled JDBC/native SQL write path to avoid confusing the error source.

**A test passing on any arbitrary RuntimeException is insufficient**: you must verify the cause matches the specific constraint under test.

## 21. Data Cleanup Should Not Rely Solely on Rollback

Some frameworks wrap an entire test in a transaction and automatically roll it back after the method. While useful, this does not mirror every production flow.

For instance, if a service starts a new transaction or uses a separate autocommit JDBC connection, those operations can **commit outside the test transaction**. Test rollback will not clean up those rows.

Choose an explicit isolation strategy:

- Full-test transaction rollback when only testing reads/writes within a single transaction.
- Explicit commit + cleanup when testing commit semantics.
- Per-test schema/container when strong isolation is required.
- Unique test IDs/tenant IDs combined with cleanup when datasets do not collide.
- Database restore/snapshot when running destructive migrations.

**Do not rely on "the test framework rolls back automatically" without understanding the transaction boundaries of the code under test.**

---

## 22. Schema Creation Strategies

Three common approaches exist:

### A. ORM Generates Schema from Entity Metadata

For example, Hibernate:

```properties
hibernate.hbm2ddl.auto=create-drop
```

Convenient for prototypes or quick tests, yet the provider-generated schema can omit:

- Partial indexes.
- Complex CHECK constraints.
- Triggers.
- Materialized views.
- Computed columns.
- Vendor-specific types.
- Schema migration history.
- Specialized referential actions.
- Data migrations accompanying schema changes.

Hence, never treat a `create-drop` test as proof that production migrations are valid.

### B. JPA Standard Schema Generation

Jakarta Persistence defines properties such as:

```properties
jakarta.persistence.schema-generation.database.action=drop-and-create
jakarta.persistence.schema-generation.create-source=metadata
```

Supported values/actions depend on the specification/provider; verify behavior when using scripts or custom DDL. These properties are distinct from `hibernate.hbm2ddl.auto`.

### C. Migration-First (Recommended for Critical Schema Integration)

- Flyway/Liquibase creates versioned schemas.
- The JPA provider validates mappings at bootstrap.
- Tests run queries/transactions against the real schema.
- CI uses the exact same migrations as production.
- Schema drift is caught early.

Do not enable multiple schema creation mechanisms simultaneously unless you have a clearly proven reason and execution order.

## 23. `create`, `create-drop`, `update`, `validate`, and `none`

With Hibernate-specific `hibernate.hbm2ddl.auto`, common modes are:

| Setting | General purpose | Suitable for |
| --- | --- | --- |
| `create` | Creates schema at bootstrap, may affect existing tables | Disposable DBs/tests not preserving data |
| `create-drop` | Creates at bootstrap, drops on shutdown per provider lifecycle | Simple demos / disposable fixtures |
| `update` | Attempts to adjust schema to match metadata | Dev convenience, not a production migration substitute |
| `validate` | Checks mappings against existing schema | Migration-first integration tests |
| `none` | Performs no automatic DDL | Externally managed schemas |

Exact syntax/behavior varies by Hibernate version. **`update` is not a safe migration tool to replace Flyway/Liquibase in production**, as it may fail to handle data migrations, drops/renames, constraint modifications, and controlled rollbacks.

### Caution with `create-drop`

If the JDBC URL accidentally points to a shared DB, bootstrap/shutdown can wipe critical data structures. Use only on disposable databases with verified ownership; never infer safety from an arbitrary database name.

## 24. Migration-First and Schema Validation Serve Different Roles

`Flyway.migrate()` verifies script sets against the history table and applies necessary changes. Hibernate `validate` checks entity-to-schema mappings within the provider's capabilities.

The two checks do not replace each other:

- Flyway does not know whether entity fields map to the wrong column types.
- Hibernate `validate` does not guarantee every UNIQUE/CHECK/index/FK was created properly.
- Unit tests do not prove migrations have run.
- Database integrity tests do not prove all JPA entity mappings are right.

A solid test infrastructure combines migrations, bootstrap validation, and targeted SQL/schema tests.

## 25. Why Not Maintain Two Parallel Schemas?

An error-prone setup:

```text
src/main/resources/db/migration/V1.sql   (production)
src/test/resources/schema.sql             (test)
```

If you only update production V1/V2 and forget `schema.sql`, JPA tests may run against constraints no longer representative of production.

Better approach:

- Use production migrations for integration tests.
- Add separate test-only fixtures.
- Maintain a dedicated test schema only when genuinely testing a legacy or FK-free variant.
- Clearly document which test schemas represent production and which simulate faults.
- When production migrations involve data backfills, test with pre- and post-migration data if needed.

**A single authoritative schema source prevents "tests pass, production fails."**

---

## 26. Bootstrap Timing: Migrate Before Creating the Factory

Anti-pattern:

```java
EntityManagerFactory emf =
    Persistence.createEntityManagerFactory("catalog-test");

flyway.migrate();
```

If Hibernate runs `validate`, tables do not exist yet, so bootstrap fails. If Hibernate is configured with `create`, it may generate tables before Flyway runs, breaking the migration.

Better:

```java
flyway.migrate();

EntityManagerFactory emf =
    Persistence.createEntityManagerFactory(
        "catalog-test",
        overrides
    );
```

Preserve this ordering in CI, IDEs, and build tool test runners. Spring Boot integrates migration startup automatically; when using the framework, let it own that sequence rather than bootstrapping a parallel factory manually.

## 27. Do Not Use H2 to Assert PostgreSQL SQL Behavior

For example:

```sql
CREATE INDEX ... WHERE deleted_at IS NULL;
```

or:

```sql
EXPLAIN (ANALYZE, BUFFERS) ...
```

are PostgreSQL-specific. H2 may not support them or behave differently even with compatibility mode enabled. Concurrency and transaction behaviors may also diverge.

Select the test database suited to the goal:

- Dialect-independent unit mapping smoke tests: H2 may suffice.
- Optimistic/pessimistic locking, isolation, FK/UNIQUE/CHECK, native SQL, migrations: choose the production engine.
- Query plan/index tuning: requires production-like schema/data/statistics—an empty container is insufficient.
- PostgreSQL-specific JSONB/trigram/partial indexes: must use PostgreSQL.

No single database choice is optimal for all tests.

## 28. Schema per Test or per Class?

Approaches:

| Approach | Advantages | Limitations |
| --- | --- | --- |
| One container per test method | Very strong isolation | Expensive startup/migration |
| One container per test class | Reuses connections/schema | Needs cleanup between methods |
| One container per suite | Fast for large suites | Cross-test contamination / parallel races |
| Dedicated schema/database per test | Good isolation, shares server | Complex schema name/connection management |
| Transaction rollback per method | Fast, simple | Cannot fully test commits; REQUIRES_NEW/other JDBC won't roll back |
| Reset via SQL | Explicit, allows commit testing | FK ordering, triggers, cleanup cost |
| Unique IDs/tenants | Fewer ID collisions | Data may accumulate if uncleaned |

This lesson's example uses a static container per class plus `@BeforeEach` cleanup since there is only one table. As a project grows, pick a strategy consistent with parallelism, speed, and correctness.

## 29. Risks of Parallel Tests Sharing a Schema

Test A:

```text
@BeforeEach DELETE FROM catalog_products
test creates Product #1
```

Test B in parallel:

```text
@BeforeEach DELETE FROM catalog_products
test expects Product #1 ...
```

One test can wipe the other's fixture, resulting in flakiness unrelated to JPA mappings.

Solutions:

- Do not run tests sharing schema/cleanup in parallel.
- Use dedicated test DBs/schemas.
- Use isolated tenant/ID namespaces and scoped cleanup.
- Configure appropriate transaction isolation.
- When using global Statistics counters, do not compare SQL counts while interfered with by other tests.
- With shared containers, treat cleanup/ownership as contended shared resources.

**Never share one EntityManager across threads** even if IDs do not collide; EntityManager is not thread-safe.

## 30. Migrations May Not Roll Back with the Test Transaction

DDL transaction semantics vary across databases. On some engines, DDL commits implicitly or has rollback restrictions; sequence increments are not always undone either.

Therefore:

- Do not try to "migrate inside `@Test`, then roll back to revert to the old schema" as a portable strategy.
- Test migrations on disposable DBs/schemas/snapshots.
- Seed entities after the schema stabilizes.
- Do not rely on Spring's `@Transactional` to roll back DDL executed by another connection or migration tool.
- Keep the Flyway history table consistent when testing failed migrations.
- To test migrating from V1 to V2, initialize a DB with V1 fixtures and apply V2 in a separate scenario.

A test method rollback handles **DML within one transaction**, not a universal "undo database" button.

## 31. Cleaning Up Data with Foreign Keys

When adding `orders` and `order_lines`:

```text
customers
  └─ purchase_orders
        └─ order_lines
```

Clean up in dependency order:

```sql
DELETE FROM order_lines;
DELETE FROM purchase_orders;
DELETE FROM customers;
```

In a DB with FKs, deleting the parent first can fail. `TRUNCATE ... CASCADE` on PostgreSQL can wipe unintended tables; use it only in an isolated schema with an audited table list.

Do not disable FKs for faster test cleanup if doing so leaves subsequent tests running without constraint enforcement.

Some projects use transaction rollback instead of DML cleanup, though keep in mind its limits with commit tests and independent transactions.

## 32. Fixture Builders and Stable IDs

Do not hardcode IDs like `1L` across a shared-DB suite if tests can run in parallel or retain data from earlier runs.

Create explicit fixtures:

```java
static CatalogProduct product(
        long id,
        long tenantId,
        String sku) {

    return new CatalogProduct(
        id,
        tenantId,
        sku,
        new BigDecimal("99.00")
    );
}
```

With a clean per-test database, fixed IDs can make assertions readable. With shared DBs or parallel tests, assign separate namespaces per test/tenant with scoped cleanup.

Do not generate random data that renders tests non-reproducible without logging the seed. A good fixture is **diverse enough to catch bugs yet deterministic**.

---

## 33. Persistence Context Can Mask Data-Reading Bugs

JPA maintains an identity map in the context:

```java
CatalogProduct p =
    em.find(CatalogProduct.class, 101L);

CatalogProduct again =
    em.find(CatalogProduct.class, 101L);

assertSame(p, again);
```

This is expected behavior. However, if a test aims to prove the database received and committed an UPDATE, reading back in the same EntityManager may just return the managed object.

How to verify committed state:

1. Complete the transaction (commit/rollback).
2. Close the old EntityManager.
3. Open a new EntityManager.
4. Call `find` or perform a query/JDBC readback.
5. If an L2 cache exists, account for cache policy or use JDBC when inspecting the database directly.

A test asserting only `assertEquals(newValue, p.getValue())` right after a setter does not prove persistence works.

## 34. EntityManagerFactory and EntityManager Have Different Lifecycles

Factory:

```java
EntityManagerFactory emf =
    Persistence.createEntityManagerFactory("catalog-test");
```

should be reused across a class/suite, then closed once.

EntityManager:

```java
try {
    EntityManager em = emf.createEntityManager();

    try {
        // Unit of work.
    } finally {
        em.close();
    }
} finally {
    emf.close();
}
```

Do not instantiate an `EntityManagerFactory` for every row or query; bootstrap is costly in time and resources. Do not keep one `EntityManager` alive across an entire suite when tests need isolation; L1 state and pending changes will interfere.

### When to Close the Factory?

After all EntityManagers/transactions using the factory have finished. With Testcontainers, close the factory **before the container stops** so connection pools and provider resources release cleanly.

## 35. Handling Transaction Failures in Fixtures

A solid helper rolls back on exceptions:

```java
try {
    tx.begin();
    work.accept(em);
    tx.commit();
} catch (RuntimeException failure) {
    if (tx.isActive()) {
        try {
            tx.rollback();
        } catch (RuntimeException rollbackError) {
            failure.addSuppressed(rollbackError);
        }
    }

    throw failure;
} finally {
    em.close();
}
```

Do not do this:

```java
try {
    em.flush();
} catch (RuntimeException ignored) {
    em.persist(nextProduct);
    em.getTransaction().commit();
}
```

After a persistence failure, the transaction may be marked rollback-only or unsafe to continue. Tests should discard the context rather than producing false positives from a corrupted state.

## 36. Commit Error Tests Must Cover Transaction Completion

Anti-pattern:

```java
em.persist(product);
assertDoesNotThrow(em::flush);
// Conclusion: the transaction will commit successfully.
```

Wrong, because deferred constraints, optimistic conflicts, or transaction completion can still fail after flush.

If the test target is commit:

```java
RuntimeException failure = assertThrows(
    RuntimeException.class,
    () -> inTransaction(em -> {
        // Arrange invalid work.
        em.persist(invalidProduct);
        // No explicit flush needed if you want
        // to observe the full commit boundary.
    })
);
```

To classify the failure accurately, inspect the cause chain / constraint name / SQLState for the specific DB.

Do not broadly check "an exception occurred" and assume the test verified the exact target constraint.

---

## 37. Bean Validation Is a Separate Layer from Schema

An entity may add:

```java
@NotBlank
private String sku;

@NotNull
@DecimalMin("0.00")
private BigDecimal unitPrice;
```

With a Jakarta Bean Validation provider and proper JPA lifecycle integration, errors can be caught before SQL at pre-persist/pre-update.

Distinction:

| Check | Source | When |
| --- | --- | --- |
| `Validator.validate(entity)` | Jakarta Validation | When code invokes it |
| Lifecycle Bean Validation | JPA + Validation provider | At pre-persist/update events and flush timing |
| `NOT NULL` | Database | When SQL is evaluated |
| `CHECK` | Database | Per statement/transaction constraints |
| `UNIQUE` | Database | When checking unique keys |
| `FOREIGN KEY` | Database | When checking referential integrity |

A JPA test asserting only `jakarta.validation.ConstraintViolationException` does not prove a DB CHECK exists. Likewise, a DB test reporting SQLState `23514` does not prove Bean Validation integration works.

Keep tests separate to know **which layer blocked the invalid data**.

## 38. Controlling Validation Mode

In `persistence.xml`:

```xml
<validation-mode>AUTO</validation-mode>
```

allows the provider to integrate Jakarta Bean Validation automatically if an implementation is present per spec.

Common modes:

- `AUTO`: integrates if a compatible implementation is present.
- `CALLBACK`: mandates lifecycle validation callbacks per contract.
- `NONE`: disables automatic Bean Validation callback integration via JPA.

`NONE` does not turn off DB constraints, nor does it prevent the application from calling `Validator.validate` directly.

For Bean Validation tests, ensure both a compatible API **and implementation** are present and check the exact exception type. For DB constraint tests, isolate the write path or configuration so Java validation does not intercept it first.

## 39. Cases Schema Validation Does Not Catch

Hibernate `validate` is useful, yet does not replace targeted database tests for:

- Missing CHECK constraints.
- Unique indexes on the wrong columns.
- Disabled FKs.
- Missing indexes.
- Partial/expression indexes with wrong predicates.
- Collation/Unicode differences.
- Trigger logic.
- RLS/tenant policies.
- Deferrable constraints.
- DDL privileges and migration history.
- Performance regressions caused by indexes.

If a constraint matters, **test the violation behavior** via appropriate SQL/JPA/JDBC against a real test DB.

---

## 40. Spring Data JPA: Persistence Unit May Be Framework-Managed

In Spring Boot, many applications do not need a manual `persistence.xml` because Spring configures:

- `DataSource`.
- `EntityManagerFactory`.
- Entity scanning.
- Transaction manager.
- Hibernate/JPA properties.
- Flyway/Liquibase integration.

A test configuration might use:

```properties
spring.jpa.hibernate.ddl-auto=validate
spring.flyway.enabled=true
spring.jpa.open-in-view=false
```

Specific settings depend on the Spring Boot version and classpath setup. When using Boot, **pick one wiring strategy**: do not manually create a separate `RESOURCE_LOCAL` JPA factory in the same test if the goal is testing repositories/services backed by the Spring-managed EntityManager.

## 41. `@DataJpaTest` Is Helpful but Has Pitfalls

Spring Boot `@DataJpaTest` typically sets up a JPA test slice with transaction rollback per test. Example:

```java
@DataJpaTest
class CatalogRepositoryTest {

    @Autowired
    private CatalogProductRepository repository;

    @Autowired
    private TestEntityManager testEntityManager;

    @Test
    void findsProductBySku() {
        CatalogProduct p = new CatalogProduct(
            51L, 7L, "SKU-51",
            new BigDecimal("30.00")
        );

        testEntityManager.persistAndFlush(p);

        testEntityManager.clear();

        assertTrue(
            repository.findByTenantIdAndSku(
                7L,
                "SKU-51"
            ).isPresent()
        );
    }
}
```

The fixture assumes the repository method is declared. Imports/dependencies belong to Spring Boot Test, not standard Jakarta Persistence.

Important notes:

- Test transactions typically roll back at the end of each method.
- Flush is not commit.
- If a test needs to check constraints **evaluated only at commit**, real transaction completion is required.
- The slice may replace the DataSource with an embedded DB depending on default test database replacement settings for that version.
- Never assume you are testing PostgreSQL solely because production uses PostgreSQL.

## 42. Forcing Spring to Use PostgreSQL Testcontainers When Needed

One approach with `@DynamicPropertySource`:

```java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class CatalogRepositoryPostgresIT {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {

        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );

        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );

        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }
}
```

This is a Spring Boot pattern; ensure matching imports and version support. Newer Spring Boot versions may offer `@ServiceConnection` or Testcontainers JDBC URL integration, but you must still verify **which database is actually bound to the test DataSource**.

With Flyway, confirm auto-configuration actually runs migrations before Hibernate validation; slice composition/auto-configuration varies across versions.

## 43. `@Transactional` Test Rollback Masks Commit Bugs

Example:

```java
@Test
@Transactional
void savesProduct() {
    repository.save(product);
    // When the test method finishes, Spring Test may roll back.
}
```

You cannot conclude the Product committed. Certain constraints are deferred until commit; a method that never truly commits will not trigger them.

Ways to test commits:

- `TestTransaction.flagForCommit(); TestTransaction.end();` when using a Spring test-managed transaction.
- `TransactionTemplate` outside an enclosing test transaction so the template owns the real commit.
- Integration tests without an outer `@Transactional`, invoking a service proxy and reading back in a fresh transaction/context.
- Understanding `Propagation.REQUIRES_NEW` and the active transaction manager.

Do not carelessly turn on `@Commit` across the whole suite and leak data into other tests.

## 44. Spring Service Boundaries and Rollback

```java
@Service
class CatalogService {

    private final CatalogProductRepository repository;

    CatalogService(CatalogProductRepository repository) {
        this.repository = repository;
    }

    @Transactional
    void create(CatalogProduct product) {
        repository.save(product);
    }
}
```

If flushing is deferred, an exception may occur **when the Spring transaction interceptor commits after the method body returns**. A `try/catch` inside the method around `repository.save` will likely miss that failure.

When writing service integration tests:

1. Invoke the service through the Spring proxy.
2. Wrap the entire method call in the assertion.
3. Inspect the exception cause/constraint.
4. Check committed DB state using a fresh transaction.
5. Avoid an outer rollback test transaction if you want the service to actually commit.
6. Do not rely on entities still managed in the same context.

---

## 45. Testing Production Schema Migrations from Scratch

A realistic test should simulate:

```text
Disposable empty PostgreSQL
        │
        ▼
Run all production Flyway migrations
        │
        ▼
Bootstrap Hibernate in validate mode
        │
        ▼
Exercise representative CRUD / queries
        │
        ▼
Check critical DB constraints
```

This catches bugs such as:

- A migration missing a column used by an entity.
- A column changing type without updating the mapping.
- Missing unique constraints.
- Incorrect FKs.
- A column renamed while JPQL/native SQL still references the old name.
- Wrong migration order/dependencies.
- Scripts that only succeeded because a developer had pre-created a table manually.

Do not simply copy DDL from a production SQL dump and assume migrations are tested.

## 46. Testing Schema Upgrades on Legacy Data

A critical migration scenario:

```text
V1 schema + legacy data fixture
        │
        ▼
Apply V2 / V3 migrations
        │
        ▼
Check data backfill/invariants
        │
        ▼
Bootstrap new EntityManagerFactory
        │
        ▼
Verify old rows and new queries
```

This is an **upgrade migration test**, distinct from a fresh DB migration test. Start a DB at an older version containing representative rows, then apply the new migration.

For example, changing `price` from nullable to NOT NULL requires backfilling old rows before adding the constraint. A fresh DB test with zero rows will miss migration failures on real data.

## 47. Testing Native SQL Requires the Real Schema

If the application runs:

```java
em.createNativeQuery(
    "SELECT id, tenant_id, sku, unit_price " +
    "FROM catalog_products WHERE tenant_id = ?"
)
.setParameter(1, 7L)
.getResultList();
```

JPA mapping validation may not catch column name errors or SQL dialect issues in native queries. Integration tests must **execute native SQL against the migrated database/schema**, not just verify that the repository interface compiles.

Furthermore, native/bulk DML can bypass Bean Validation lifecycles and render managed entities stale, so after direct updates, read back in a fresh context or `clear/refresh` appropriately during tests.

## 48. Testing Schema Constraints with Independent JDBC

To verify the real DB rejects invalid data, you can bypass JPA:

```java
try (Connection connection =
         DriverManager.getConnection(
             postgres.getJdbcUrl(),
             postgres.getUsername(),
             postgres.getPassword()
         );
     PreparedStatement stmt =
         connection.prepareStatement(
             "INSERT INTO catalog_products " +
             "(id, tenant_id, sku, unit_price, version) " +
             "VALUES (?, ?, ?, ?, ?)"
         )) {

    stmt.setLong(1, 901L);
    stmt.setLong(2, 7L);
    stmt.setString(3, "SKU-BAD");
    stmt.setBigDecimal(4, new BigDecimal("-20.00"));
    stmt.setLong(5, 0L);

    assertThrows(
        SQLException.class,
        stmt::executeUpdate
    );
}
```

Requires `java.sql.*` imports, JUnit assertions, and the Postgres fixture. With a non-deferred PostgreSQL CHECK as in the example, the statement fails on `executeUpdate`; if testing deferred constraints, assert across `commit`.

This test confirms the database constraint exists; it does not test JPA event callbacks.

## 49. Spring `@Sql` and Test Scripts

In Spring Test, `@Sql` can execute setup/cleanup scripts. Understand:

- Which DataSource/transaction context does the script use?
- Does it run before or after the test?
- Does it commit separately?
- Does it affect test rollback?
- Does cleanup DML violate FKs?
- Does it run when the test fails?
- Is the script portable to the production DB engine?

Do not assume every `@Sql` script automatically shares a transaction with a `REQUIRES_NEW` service method. For transaction-sensitive tests, explicitly verify the transaction mode and actual execution order.

---

## 50. Managing Multiple Persistence Units

A project might contain:

```text
catalog-test
billing-test
audit-test
```

Each unit manages different entities, connections, and transaction settings. Tests must reference the exact unit name and avoid accidentally selecting the production persistence unit.

Common issues:

- Entity declared in the wrong unit.
- `@ManyToOne` referencing a class not managed in the unit.
- EntityManagerFactories pointing to the same schema despite seeming isolated.
- Transaction manager managing only one DataSource.
- Migrations applied to database A while EntityManager uses database B.
- Unintentionally shared cache.
- Same table name across schemas with the wrong default schema.

Explicitly document the mapping **unit → DataSource → schema → migration history → transaction manager** for every test.

## 51. Default Schema and Search Path

In PostgreSQL, a connection may have a default `search_path`. If migrations create tables in `catalog_test.catalog_products` while JPA queries unqualified `catalog_products` under a different `search_path`, tests can fail with missing table or read the wrong schema.

Pick a consistent policy:

- Consistent default schema in connection settings.
- `@Table(schema = "...")` when explicit qualification is truly needed.
- Hibernate default schema provider property if suitable.
- Consistent Flyway `schemas`/`defaultSchema`.
- Clearly configured DB user permissions and `search_path`.
- Never depend on session state leaked from another test.

When running per-test schemas, construct schema names safely—never concatenate user input directly into SQL DDL.

## 52. Multi-Tenant Databases and Isolation

A test can verify:

- Tenant A creates Product `SKU-X`.
- Tenant B also has Product `SKU-X`.
- `UNIQUE(tenant_id, sku)` permits both.
- Two Products in the same tenant with `SKU-X` are rejected.
- Repository queries apply the tenant predicate.
- JPA filters / row-level policies prevent cross-tenant data leaks.

This depends on composite UNIQUE migrations and correct application query logic.

Do not place `@Column(unique=true)` alone on `sku` if the business rule is uniqueness **per tenant**, as that creates global table uniqueness and cannot express the required composite constraint.

## 53. Foreign Keys and Cleanup Order

If the schema has:

```sql
CREATE TABLE catalog_stock_movements (
    id BIGINT PRIMARY KEY,
    product_id BIGINT NOT NULL REFERENCES catalog_products(id),
    delta INTEGER NOT NULL
);
```

Before deleting a Product fixture, delete related stock movements or rely on database cascade if defined by the business schema.

For test cleanup:

```sql
DELETE FROM catalog_stock_movements;
DELETE FROM catalog_products;
```

This is child-first ordering. Do not disable FKs just to speed up cleanup and forget to re-enable them, or subsequent tests may pass on an unconstrained schema.

---

## 54. Preventing Accidental Production Connections

An integration test authorized to create/drop schemas or delete data is dangerous if its JDBC URL points to the wrong target.

Safeguard using:

1. Testcontainers generating JDBC URLs directly from disposable containers.
2. Test profiles isolated from production secrets.
3. Dedicated DB users with privileges restricted to the test database.
4. Guards at test bootstrap if the database lacks test-ownership markers.
5. Never running `Flyway.clean` against a shared DB.
6. Never enabling Hibernate `create-drop` on a production DataSource.
7. Clear separation of CI secrets and profiles.
8. Logging the test database host/schema at bootstrap without printing credentials.
9. Never automatically falling back to a default connection URL if the container fails to start.
10. Never executing destructive cleanup if ownership checks fail.

Tests must never "temporarily borrow a developer DB" assuming no one else is running against it.

## 55. Testcontainers Reuse and Shared State

Testcontainers provides a reuse mechanism in certain setups to cut startup overhead. While helpful locally, reuse increases risks of:

- Leftover data from earlier tests.
- Stale migration history.
- Non-empty schemas.
- Multiple test suites colliding on the same database.
- Order-dependent tests.

If using reuse, enforce a clear reset/ownership strategy. For integration tests verifying migrations from an empty DB, a truly clean container is far more reproducible.

## 56. CI Requirements for JPA Integration Tests

The CI runner needs:

- Compatible Java runtime and build tool.
- Container runtime or service supporting Testcontainers.
- Ability to pull PostgreSQL images per policy.
- Sufficient CPU/memory/disk for the DB.
- Test timeouts accommodating container startup.
- Permitted network access if image downloads are needed.
- Zero production secrets.
- Test profiles/migrations on the right classpath.
- Logs to diagnose bootstrap failures.
- Container/resource cleanup after runs.
- Preventing parallel jobs from unintentionally targeting the same test schema.

A test passing on a laptop yet failing in CI due to unavailable Docker is not a JPA mapping bug; distinguish environmental failures from test assertion failures.

---

## 57. Diagnosing "No Persistence provider for EntityManager named ..."

Example:

```text
No Persistence provider for EntityManager named catalog-test
```

Check:

- Is `persistence.xml` on the runtime classpath?
- Does the unit name match `catalog-test`?
- Is a JPA provider implementation (Hibernate) present?
- Does the provider version use `jakarta.persistence`?
- Are XML namespaces/versions compatible?
- Is the `<provider>` class correct?
- Are test resources excluded by the build?
- Are two `persistence.xml` files with the same unit name conflicting?

Never fix this by dropping the unit name and picking a random factory.

## 58. Diagnosing "relation does not exist"

If you see `relation "catalog_products" does not exist`:

1. Has the Testcontainer started?
2. Did Flyway migrate run before JPA bootstrap?
3. Do Flyway and JPA share the same JDBC URL/DB/schema?
4. Is there a schema/`search_path` mismatch?
5. Is the migration resource path correct?
6. Was there a failed migration/rollback?
7. Did another factory wipe the table via `create-drop`?
8. Did test cleanup accidentally run DDL?
9. Does the database/user have access privileges to the schema?

"Enabling Hibernate `create` so the table appears" hides genuine migration errors; never do that in migration-first tests.

## 59. Diagnosing Mapping/Column Mismatches

Example:

```text
Schema-validation: missing column [unit_price]
```

Possible causes:

- Entity `@Column(name=...)` differs from migration.
- Hibernate naming strategy differs from expectations.
- A migration has not run.
- JPA points to the wrong schema.
- The database column was renamed in a migration.
- A provider upgrade altered type inference.

Fix the **authoritative source**: align the mapping or migration to the true schema contract rather than disabling validation to force green tests.

## 60. Diagnosing False-Positive Constraint Tests

Test:

```java
assertThrows(
    RuntimeException.class,
    () -> {
        // write invalid data
    }
);
```

can pass due to:

- DB connection failure.
- Duplicate PK from stale fixtures.
- Broken entity mapping.
- Bean Validation intercepting before CHECK.
- SQL syntax error.
- Lock timeout.
- Missing table.

A UNIQUE test must verify the unique-specific cause/constraint/SQLState. Likewise for CHECK/FK tests. On PostgreSQL, check the corresponding codes; on other DBs, use matching contracts.

## 61. Diagnosing Flaky Tests

Common causes:

- Shared DB/schema across parallel tests.
- Incomplete cleanup.
- Hardcoded IDs combined with database reuse.
- Clock/timezone depending on machine local time.
- Uncommitted transactions when another context reads.
- Fixtures seeded inside a test transaction while a service opens `REQUIRES_NEW`.
- L1/L2 cache masking state.
- SQL sorting without a tie-breaker.
- Using `Thread.sleep` instead of proper synchronization primitives.
- DB container not ready or migrations incomplete.
- Sequence counters not rolling back even when data rolls back.
- Randomly generated data without recording the seed.
- Global Hibernate Statistics mutated by other tests.

Resolve via isolation, deterministic fixtures, explicit transaction boundaries, standard waiting mechanisms, and context logging. Do not use retries to paper over undiagnosed flakiness.

---

## 62. Verifying Consistency with a Fresh EntityManager

An update test:

```java
@Test
void priceUpdateIsCommitted() {
    inTransaction(em -> em.persist(
        new CatalogProduct(
            601L, 7L, "SKU-601",
            new BigDecimal("100.00")
        )
    ));

    inTransaction(em -> {
        CatalogProduct product =
            em.find(CatalogProduct.class, 601L);

        product.changePrice(new BigDecimal("120.00"));
        em.flush();
    });

    EntityManager fresh = emf.createEntityManager();

    try {
        CatalogProduct persisted =
            fresh.find(CatalogProduct.class, 601L);

        assertEquals(
            0,
            persisted.getUnitPrice().compareTo(
                new BigDecimal("120.00")
            )
        );
    } finally {
        fresh.close();
    }
}
```

These are three separate contexts: seed commit, update commit, and readback. Checking `product.getUnitPrice()` right after the setter inside the update transaction is only a Java-state assertion, not proof data committed.

## 63. Tests Requiring a Schema-Clean Database

Certain tests cannot rely on `DELETE FROM`:

- Fresh migration from version zero.
- V1→V2 upgrade with pre-migration data.
- Verifying schema constraints that never previously existed.
- Destructive DDL.
- Index creation validity.
- Trigger/procedure creation.
- Default schema/`search_path` setup.
- Database role/permission behavior.
- Tenant schema creation/dropping.
- Partition maintenance.

For these tests, use a **dedicated disposable schema/database/container** with a clean setup/teardown lifecycle. DML cleanup after each test does not turn an already-migrated schema into an "unmigrated database."

## 64. When to Create a Dedicated Test Persistence Unit?

A `catalog-test` unit makes sense when:

- You want `RESOURCE_LOCAL` to explicitly test transactions.
- You want a different provider/schema mode than production while keeping identical mappings.
- You need a disposable database or runtime URL.
- You want to exclude unrelated entities to test a small module.
- Multiple data sources require isolation.
- You need custom validation/lifecycle settings for a test group.

However, if a test aims to verify **production runtime configuration**, include an integration test suite running production-like Spring/JTA wiring. A minimal test PU cannot replace tests using actual deployment settings.

## 65. Limitations of a Simple Example

This example:

- Uses only one entity/table to focus on setup.
- Uses assigned IDs, not testing IDENTITY/SEQUENCE.
- Uses resource-local transactions, not distributed JTA.
- Disables L2 cache to avoid interference.
- Does not share a global container across multiple test classes.
- Cleans up via JPQL bulk DELETE without a foreign-key graph.
- Uses PostgreSQL CHECK/UNIQUE without covering all engine semantics.
- Does not run upgrade migrations from production data.
- Does not benchmark performance across millions of rows.

In real projects, expand tests for the scenarios that need verification rather than treating a passing minimal fixture as a guarantee for every integration case.

---

## 66. Common Misconceptions

### Misconception 1: Having `@Entity` Means JPA Tests Run Automatically

No. You need a provider, persistence unit, DB, schema, and transaction configuration.

### Misconception 2: `persistence.xml` Creates All Tables Automatically

No. Schema generation must be explicitly configured; migration-first setups can restrict the provider to validation only.

### Misconception 3: Hibernate `create-drop` Matches Production Migrations

No. It derives from mappings and can miss vendor-specific constraints, indexes/triggers, and data migrations.

### Misconception 4: Passing Flyway Migrations Guarantees JPA Mappings Are Correct

No. You still need bootstrap/mapping checks and CRUD/query tests.

### Misconception 5: Hibernate `validate` Verifies Every CHECK/UNIQUE/FK/Index

No. It does not replace deliberate database integrity/schema tests.

### Misconception 6: H2 PostgreSQL Mode = Real PostgreSQL

No. Dialect/locking/constraint/index behaviors still differ.

### Misconception 7: `EntityManagerFactory` Should Be Created for Every Test Row

Usually no; bootstrap is resource-intensive. Share the factory across an appropriate scope.

### Misconception 8: One EntityManager Can Be Used by Parallel Tests

No. EntityManager is not thread-safe and L1 state interferes.

### Misconception 9: Returning from `persist()` Means Committed

No. It may only reside in the persistence context.

### Misconception 10: `flush()` Means Commit Succeeded

No. The transaction can still roll back or fail at commit.

### Misconception 11: Reading Back in the Same EntityManager Proves DB Commit

No. The identity map can return the managed object.

### Misconception 12: `@DataJpaTest` Always Tests the Real Production DB

No. Embedded replacement and transaction rollback may be active.

### Misconception 13: Test Transaction Rollback Rolls Back `REQUIRES_NEW` Transactions

No. An independently committed transaction is not undone by an outer test rollback.

### Misconception 14: DDL Can Always Be Rolled Back

Not portable; DDL/sequence semantics vary by engine.

### Misconception 15: Cleanup `DELETE FROM parent` Always Works

No, when FK children must be deleted first.

### Misconception 16: A Per-Class Testcontainer Automatically Isolates Every Method

No. Static containers retain DB state across methods; cleanup/transactions are still required.

### Misconception 17: Random IDs Prevent All Cross-Test Interference

No, if tests globally DELETE tables or share tenants.

### Misconception 18: Asserting `RuntimeException` Alone Is Sufficient

No. You must verify the exact DB/JPA failure cause.

### Misconception 19: `@Column(nullable=false)` Replaces Database NOT NULL

No, if the production schema is not built correctly.

### Misconception 20: `UNIQUE(tenant_id,sku)` Is Equivalent to `UNIQUE(sku)`

No. Business scoping differs.

### Misconception 21: Isolated Schemas Are Fine Even If Flyway and JPA Point to Different Databases

No. Migrations and queries must target the exact same DB/schema.

### Misconception 22: PostgreSQL SQLStates Apply to Every DB

No. SQLState/vendor codes and exception wrapping depend on the specific DB.

### Misconception 23: A Fresh DB Migration Test Proves Upgrades from Old Data

No. You need a V1→V2 fixture with preexisting rows.

### Misconception 24: Failing Tests Should Always Be Retried

No. Flakiness from isolation/concurrency bugs must be fixed, not masked.

### Misconception 25: A Disposable DB Means Any Schema Can Be Dropped

No. Cleanup and destructive operations still require clear ownership and scoping to avoid hitting the wrong DataSource.

---

## 67. Exercise 1: Persistence Unit vs. Schema

**Question:** Can JPA bootstrap successfully while `SELECT` reports the table does not exist?

**Answer:** Yes. The unit defines provider/mappings, whereas the actual schema might remain unmigrated or point to the wrong database.

## 68. Exercise 2: Misplaced XML

`persistence.xml` is placed in `src/test/resources/config`.

**Answer:** Java SE JPA typically searches for `META-INF/persistence.xml` on the classpath. Fix the path or bootstrap configuration accordingly.

## 69. Exercise 3: RESOURCE_LOCAL

A test calls `em.persist(product)` without beginning a transaction.

**Answer:** Persistence writes require an active transaction; add proper begin/commit/rollback handling.

## 70. Exercise 4: Commit and Flush

A test calls `em.flush()` and then throws an exception causing rollback.

**Question:** Is the row committed?

**Answer:** No. Flush only synchronizes SQL within the transaction.

## 71. Exercise 5: L1 Cache

A test uses a setter to change price, then calls `em.find` with the same ID and sees the new price.

**Answer:** Persistence is not yet proven; commit and read back with a fresh EntityManager.

## 72. Exercise 6: Migration Order

Hibernate `validate` runs before Flyway migration.

**Answer:** It may fail on missing tables/columns. Migrate before factory bootstrap.

## 73. Exercise 7: Schema Source of Truth

Production Flyway adds a CHECK constraint, while H2 test `schema.sql` omits it.

**Answer:** Tests can give false greens. Run production migrations against a production-like DB.

## 74. Exercise 8: Duplicate SKU

Two Products share the same SKU in different tenants.

**Answer:** `UNIQUE(tenant_id,sku)` allows this if IDs differ; two Products in the same tenant with the same SKU must be rejected.

## 75. Exercise 9: Bean Validation vs. DB CHECK

An entity's `@DecimalMin` blocks negative prices before SQL runs.

**Question:** Has the DB CHECK constraint been tested?

**Answer:** Not yet. Use SQL/JDBC or a test path bypassing validation to verify the real database constraint.

## 76. Exercise 10: Static Testcontainers

A static `PostgreSQLContainer` is shared across the class.

**Question:** Is the DB automatically clean between every `@Test`?

**Answer:** No. You need cleanup, rollback, or per-test namespaces.

## 77. Exercise 11: Parallel Tests

Test A deletes all products in `@BeforeEach`; Test B is concurrently reading the same table.

**Answer:** Race condition. Use database/schema/tenant isolation or run sequentially per policy.

## 78. Exercise 12: Spring `@DataJpaTest`

A test succeeds with `persist` + `flush`, then rolls back at the end of the method.

**Question:** Does this prove a real commit?

**Answer:** No. Explicit transaction completion is needed.

## 79. Exercise 13: Hibernate DDL

A test uses `hibernate.hbm2ddl.auto=create-drop` against a shared DB.

**Answer:** Dangerous; can destroy tables/data. Switch to a disposable DB with migration-first/`validate`.

## 80. Exercise 14: JDBC CHECK SQLState

A PostgreSQL check constraint fails with `23514`.

**Question:** Should you assert the SQLState?

**Hint:** If the test targets a specific DB CHECK, verify the failure source/constraint rather than asserting `RuntimeException` alone; adapt assertions for other DBs.

## 81. Exercise 15: Child-First Cleanup

You have Orders and Lines with FK `line.order_id`.

**Answer:** Delete Lines before Orders unless the schema defines appropriate cascading and you intentionally test it.

## 82. Exercise 16: ID Strategy

`GenerationType.IDENTITY` causes INSERT to execute earlier than expected.

**Answer:** SQL timing can vary; tests should not assume every INSERT waits until flush.

## 83. Exercise 17: Testing Schema Upgrades

V2 adds a NOT NULL column, yet the production database contains existing rows lacking values.

**Answer:** Fresh migrations on an empty DB are insufficient; test upgrading from V1 with legacy data and backfills.

## 84. Exercise 18: Multi-Persistence-Unit

Flyway migrates DB A, while Hibernate uses DB B.

**Answer:** JPA may report missing tables or query wrong data; ensure URL/schema/transaction manager match.

## 85. Exercise 19: Concurrency

Two tests share a static `EntityManager` while running in parallel.

**Answer:** Wrong. Each thread/test needs its own EntityManager; EM is not thread-safe.

## 86. Exercise 20: CI Docker Unavailable

Unit tests pass, yet JPA ITs fail to start Testcontainers.

**Answer:** This is an infrastructure/runtime configuration issue; CI needs container support rather than modifying entity mappings.

## 87. Exercise 21: Native Queries

A native SQL query references a new column; mapping bootstrap passes, yet the query fails.

**Answer:** Targeted integration tests must execute native SQL against the migrated schema.

## 88. Exercise 22: NoResult vs. DB Integrity

`find` returns null, while a duplicate SKU INSERT throws a SQL unique violation.

**Answer:** These are two distinct failure modes; test and handle their exceptions separately.

## 89. Exercise 23: SQL Cleanup on the Wrong DB

A test script reads its JDBC URL from a production environment variable.

**Answer:** Unsafe. Bind directly to a disposable container DataSource and guard destructive operations.

## 90. Exercise 24: Snapshot/Fixture Independence

Test two only passes when test one runs before it.

**Answer:** Fixtures are not independent. Each test must have isolated setup data and clear cleanup.

## 91. Exercise 25: Designing a Foundational Test Suite

**Requirement:** Write JPA integration tests ensuring Product has a unique SKU per tenant, non-negative prices, and proper rollback.

**Solution outline:**

1. PostgreSQL Testcontainers per class.
2. Flyway applies the production migration schema.
3. `persistence.xml` with `RESOURCE_LOCAL` and Hibernate `validate`.
4. Bootstrap `EntityManagerFactory` after migrations.
5. Scoped `@BeforeEach` cleanup.
6. Test persist/commit + fresh readback.
7. Test explicit flush + rollback + fresh readback.
8. Test duplicate SKU in the same tenant receives SQL unique failure.
9. Test identical SKU in a different tenant is permitted.
10. Test negative price receives DB CHECK failure.
11. Use fresh transactions/contexts per test.
12. Close the factory before stopping the container.
13. Add Spring/JTA integration tests if production uses those transaction managers.

---

## 92. Persistence Unit and Test Schema Setup Checklist

Before trusting JPA integration test results, verify:

1. Does the test truly target JPA integration rather than just unit mocks?
2. Is the persistence unit named clearly and referenced accurately by the test?
3. Is `META-INF/persistence.xml` on the runtime test classpath?
4. Are the Jakarta Persistence API and ORM provider compatible?
5. Are `javax.persistence` and `jakarta.persistence` kept unmixed?
6. Are all required entities registered/scanned?
7. Is the transaction type (`RESOURCE_LOCAL`/`JTA`) accurate?
8. Are you avoiding calling `getTransaction()` on a container-managed EM?
9. Is the database targeted by tests truly disposable?
10. Are JDBC URL/user/schema obtained directly from Testcontainers/DataSource?
11. Are production secrets or production hosts excluded?
12. Does the database engine/version represent production for the scenario?
13. Have migrations run before JPA bootstrap?
14. Do migrations use the exact same JDBC URL/schema as `EntityManagerFactory`?
15. Is there a single DDL source with clear ownership?
16. Have you avoided unintentionally mixing Hibernate `create-drop` with Flyway?
17. Is schema validation enabled when using migration-first?
18. Are you aware Hibernate `validate` does not cover every CHECK/UNIQUE/FK/index?
19. Have critical constraints been tested via violating operations?
20. Does each test create its own EntityManager and close it in `finally`?
21. Is the factory closed after the suite/class?
22. Are transaction begin/commit/rollback owned by the right layer?
23. Do tests requiring real commits actually commit?
24. Do rollback tests verify state via a fresh context?
25. Do you avoid using L1 managed objects to conclude DB commits?
26. Are duplicate key tests scoped properly by tenant?
27. Are Bean Validation exceptions distinguished from DB SQLStates?
28. Do you avoid overly broad `RuntimeException` assertions?
29. Are fixture datasets independent across methods?
30. Does cleanup respect FKs/cascades?
31. Are parallel tests running against the same schema?
32. If so, is isolation strong enough?
33. Do you avoid resetting schemas on shared DBs?
34. Are default schemas/`search_path` verified?
35. Are necessary native SQL / DB-specific mappings tested?
36. Are upgrade migrations tested on legacy data where applicable?
37. Are the engine's DDL/sequence rollback semantics understood?
38. Are PostgreSQL/driver/provider/migration tool versions recorded?
39. Does CI have a container runtime and image access?
40. Is logging detailed enough to debug startup without leaking credentials?
41. Could Testcontainers reuse leave stale data across runs?
42. Are non-reproducible random fixtures avoided?
43. Are rollback-only transactions handled after failed flushes?
44. Is Spring `@DataJpaTest` rollback distinguished from service commits?
45. Is the DB catalog/schema checked in index/constraint tests?
46. Is the test setup fast enough without sacrificing correctness?
47. Do you know which tests run on H2 and which on the production engine?
48. Is cleanup scoped properly on failures?
49. Are unit/domain tests separated cleanly from integration/schema tests?
50. Can the entire suite re-run from a clean database with identical results?

This checklist does not demand heavy infrastructure for every test; it ensures **assertions about JPA persistence, transactions, and databases are genuinely verified in a reproducible environment**.

## Conclusion

**Setting up a controlled persistence unit and test schema** is the foundation of all JPA testing.

Key principles:

- The persistence unit governs entity mappings, provider, and transactions; the database schema governs physical structure and real constraints. Both must stay aligned.
- For Java SE integration tests, `RESOURCE_LOCAL` + `EntityManagerFactory` + an isolated EntityManager per unit of work clarify begin/flush/commit/rollback boundaries.
- A disposable database running the production engine, such as PostgreSQL Testcontainers, tests transaction/constraint semantics more reliably than H2 emulation when DB-specific behavior matters.
- **Migration-first** with Flyway/Liquibase plus Hibernate schema `validate` is typically more reliable for verifying deployable schemas, though targeted tests for CHECK/UNIQUE/FK/indexes remain necessary.
- Writing in the persistence context and calling `flush()` **does not equal commit**. Always read back in a fresh context after transaction completion.
- Test fixtures must be isolated with properly scoped cleanup/rollback, avoiding parallel race conditions and never running destructive operations on shared/prod DBs.
- Spring `@DataJpaTest` usually rolls back at test completion; to prove commits, establish real boundaries and know which transaction manager owns them.
- Upgrading schemas from older versions, native SQL, constraints, and concurrency may each warrant dedicated integration scenarios.
- CI must reproduce the exact DB/schema/settings rather than relying on leftover state in a developer's environment.

A well-configured test environment answers six questions: **“Which persistence unit does the EntityManager belong to? Which database/schema is it connected to? Who creates and validates the schema? Who owns the transaction? How is data isolated and cleaned up? And did the assertion read actual committed state or merely an in-memory object?”**

Once these six questions have clear answers, tests for `persist`, `merge`, lazy fetching, JPQL, flush, optimistic locking, and rollback stand on solid ground to catch bugs prior to deployment.
