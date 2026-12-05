# Choosing the Right Test Slice and Testcontainers for Your Sample Store

## 1. Two Choices Solve Two Different Questions

In the **Testing** chapter of the **SPRING_DATA_COMMONS** module, a repository test needs to clarify two things:

1. Which components must the Spring context load to test the behavior of interest?
2. Which backend must that behavior run against for the results to be valid?

A **test slice** limits the portion of the application that is initialized, such as JPA entities, mappings, and repositories. **Testcontainers** provides a containerized backend, such as PostgreSQL or MongoDB, with a lifecycle suited for testing.

These two choices can be combined:

| Spring scope | Backend | Example goal |
| --- | --- | --- |
| Data slice | Embedded database | Quickly test a subset of mapping/queries not dependent on the target dialect |
| Data slice | Containerized database | Test the repository against the required engine and data characteristics |
| Full application | Containerized database | Test services, transaction manager, converters, and overall wiring |
| No Spring context | No backend | Test pure algorithms or service decision logic with test doubles |

A test using Testcontainers can still load only a slice. A test using `@SpringBootTest` can still point to the wrong backend. Therefore, never use an annotation name or the fact that Docker is running as the sole proof of test scope.

Spring Data Commons provides abstractions such as `Repository`, `Pageable`, `Sort`, projections, and Query by Example. Executing those abstractions belongs to each store module. There is no universal test slice named `@DataCommonsTest` that guarantees every type of repository works the same way.

## 2. Choose the Evidence Before Choosing the Annotation

Start with a verifiable statement:

- “The repository initializes with this derived query name.”
- “After writing and reading back, Unicode strings and required fields are preserved accurately.”
- “The active query returns the right two elements on the first page and the right total record count.”
- “The projection supplies the right SKU and label.”
- “The real schema's unique constraint rejects duplicate SKUs.”
- “Both repository operations roll back together when the service fails.”
- “The custom converter and auditing configuration are actually used.”

These statements require different levels of testing.

| Required evidence | Starting choice |
| --- | --- |
| Service picks the right branch when the repository returns data | Unit test with appropriate test doubles |
| Store mapping, query derivation, sort, page, and projection | Store module's slice and an appropriate backend |
| Engine-dependent SQL, indexes, converters, or constraints | Slice on the corresponding engine via a container |
| Multiple repositories, configuration beans, and service boundaries | Integration test loading all relevant configuration |
| Schema upgrade migrations | Corresponding backend, real migrations, and old-version fixtures |

A mock returning a pre-built `PageImpl` does not prove the store generated the count query properly. A mock returning a pre-built projection does not prove mapping from query results works. Conversely, there is no need to start a database just to test a pure calculation unrelated to persistence.

~~~mermaid
flowchart TD
    A["What needs to be verified?"] --> B{"Need to execute a real repository or mapping?"}
    B -- "No" --> C["Unit test, no store needed"]
    B -- "Yes" --> D{"Need services or wiring outside the data layer?"}
    D -- "No" --> E["Choose the slice matching the store module"]
    D -- "Yes" --> F["Load the required integration configuration"]
    E --> G{"Does behavior depend on target engine or schema?"}
    F --> G
    G -- "Yes" --> H["Corresponding backend via Testcontainers"]
    G -- "Not yet" --> I["Can use an alternate backend with clear conclusion bounds"]
    H --> J["Verify connection, fixtures, isolation, and assertions"]
    I --> J
~~~

## 3. Choose the Slice by the Executing Module

The following table uses annotation names from **Spring Boot 3.5**:

| Data access path | Typical slice | Key distinction |
| --- | --- | --- |
| JPA entities and repositories | `@DataJpaTest` | Loads the JPA layer; supports `TestEntityManager` |
| Spring Data JDBC aggregates/repositories | `@DataJdbcTest` | Tests JDBC repositories and corresponding mappings |
| Direct SQL with Spring JDBC | `@JdbcTest` | Does not replace the Spring Data JDBC repository slice |
| R2DBC repositories/templates | `@DataR2dbcTest` | Loads R2DBC infrastructure, not JDBC |
| MongoDB documents/repositories | `@DataMongoTest` | Loads MongoDB infrastructure |

Other stores have corresponding slices and auto-configuration depending on the Spring Boot version. Check the supported list rather than inferring from a Commons interface name. [Spring Boot 3.5 test slices list](https://docs.spring.io/spring-boot/3.5/appendix/test-auto-configuration/slices.html).

`@DataJpaTest` focuses on JPA components, with test transactions and rollback enabled by default. It does not load all application services/controllers. [DataJpaTest API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/orm/jpa/DataJpaTest.html).

`@DataJdbcTest` also provides test transactions and default rollback for the JDBC scope, but it does not turn a JPA entity into a JDBC aggregate. [DataJdbcTest API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/data/jdbc/DataJdbcTest.html).

Do not place both `@DataJpaTest` and `@SpringBootTest` on the same class “to get everything.” Choose one primary bootstrap mechanism; if a slice lacks a specific configuration, consider an intentional import or switch to an appropriate integration test.

## 4. Choose the Container by Store and Behavior Under Test

A store name alone does not describe the entire required environment:

| Application pattern | Goal-appropriate test backend | Details to pin |
| --- | --- | --- |
| JPA or JDBC using PostgreSQL | PostgreSQL container | Required version, extensions, collation, and schema |
| JPA or JDBC using MySQL | MySQL container | Required SQL mode, charset, and comparison rules |
| MongoDB needing multi-document transactions | MongoDB with a transaction-capable topology | Replica set and transaction configuration |
| R2DBC using PostgreSQL | PostgreSQL container with R2DBC driver | Correct `ConnectionFactory` and URL/protocol |
| Search repository using custom indexes/analyzers | Corresponding search engine | Mapping, analyzers, and when data becomes searchable |

For example, H2 can serve some fast tests but does not prove that a SQL statement using PostgreSQL-specific extensions will run on PostgreSQL. Compatibility modes do not replace full target-engine behavior.

Even with the same engine, a single container does not reproduce every production characteristic such as replication, failover, or concurrent load. Keep conclusions bounded to the verified configuration.

Images should be chosen to match the target environment. Tags in this lesson are illustrative; when strict reproducibility is needed, pin a patch version or digest accepted by the project. Avoid using `latest` and assuming different runs use the same backend.

## 5. Primary Example: JPA Slice on PostgreSQL

The following code illustrates **Spring Boot 3.5, Java 17+, JUnit Jupiter, Jakarta Persistence, and Testcontainers 1.x APIs** with compatible dependency management. This is the scope of the example, not a claim about the versions in use in a specific repository.

If using a different major version of Spring Boot or Testcontainers, check the packages, artifacts, and APIs for that major version. Do not mix imports and dependencies randomly across major versions.

Required dependencies by role:

| Dependency | Role |
| --- | --- |
| Spring Boot starter Data JPA | JPA repositories, ORM, and integration |
| Spring Boot starter Test | JUnit Jupiter, Spring Test, and assertions |
| `spring-boot-testcontainers` | Service connection and Spring Boot container integration |
| `org.testcontainers:postgresql` (1.x line) | `PostgreSQLContainer` used in the example |
| PostgreSQL JDBC driver | JDBC connection from the test application to PostgreSQL |

The primary example lets Spring Boot manage the container as a bean, so no JUnit extension is needed solely to control the container lifecycle. If you choose the `@Testcontainers` approach shown later, add the corresponding Testcontainers JUnit Jupiter module.

A database server inside a container does not automatically supply a JDBC driver to the application JVM. [Testcontainers PostgreSQL module](https://java.testcontainers.org/modules/databases/postgres/).

The public types shown are assumed to reside in separate Java files when applied. The test application needs to locate the root Spring Boot configuration and scan the entity/repository packages properly.

## 6. Sample Entity, Repository, and Projection

### 6.1. CatalogItem Entity

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "catalog_item")
public class CatalogItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 40)
    private String sku;

    @Column(nullable = false, length = 160)
    private String label;

    @Column(nullable = false)
    private boolean active;

    protected CatalogItem() {
    }

    public CatalogItem(String sku, String label, boolean active) {
        this.sku = sku;
        this.label = label;
        this.active = active;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getLabel() {
        return label;
    }

    public boolean isActive() {
        return active;
    }
}
~~~

### 6.2. Projection and Query Methods

~~~java
public interface CatalogLabel {
    String getSku();
    String getLabel();
}
~~~

~~~java
import java.util.List;
import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.jpa.repository.JpaRepository;

public interface CatalogItemRepository
        extends JpaRepository<CatalogItem, Long> {

    Optional<CatalogItem> findBySku(String sku);

    Page<CatalogItem> findByActiveTrue(Pageable pageable);

    List<CatalogLabel> findByActiveTrueAndLabelStartingWithIgnoreCase(
        String prefix, Sort sort
    );
}
~~~

The `Pageable`, `Sort`, and projection abstractions are shared concepts, yet these methods are being verified with a concrete JPA implementation.

Test data must expose filtering, ordering, and page counts. With only a single record, a query with a broken predicate or non-functioning sort can still produce results that look valid.

## 7. Container Configuration Managed by Spring Boot

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class PostgresSliceConfiguration {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgresContainer() {
        return new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("catalog_test")
            .withUsername("catalog_test")
            .withPassword("catalog_test");
    }
}
~~~

`@ServiceConnection` supplies connection details from a supported container to the appropriate auto-configuration. It does not write schemas or generate business fixtures on its own. [ServiceConnection API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/testcontainers/service/connection/ServiceConnection.html).

In the bean approach, Spring Boot manages the container lifecycle alongside the application context. There is no need to add `@Container`, or manually call `start()` or `stop()` on that same bean. When contexts are cached, the backend lifecycle must align with how long the context remains in use. [Spring Boot Testcontainers integration](https://docs.spring.io/spring-boot/3.5/reference/testing/testcontainers.html).

Using `PostgreSQLContainer<?>` as the return type makes the backend type explicit. For generic containers or custom images, verify the service connection detection mechanism instead of assuming the framework always infers the right service type.

## 8. Complete Test Slice with Meaningful Assertions

The example below uses a Hibernate-generated schema for an **isolated learning fixture**:

- `create-drop` to build the schema from sample entities.
- Disabling SQL init and migration auto-configuration so multiple schema sources do not mix in the example.
- Keeping the container `DataSource` via `Replace.NONE`.

This is a mapping/query test on a fixture schema, not a production migration test.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.sql.Connection;
import java.util.List;

import javax.sql.DataSource;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;
import org.springframework.context.annotation.Import;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

@DataJpaTest(properties = {
    "spring.jpa.hibernate.ddl-auto=create-drop",
    "spring.sql.init.mode=never",
    "spring.flyway.enabled=false",
    "spring.liquibase.enabled=false"
})
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@Import(PostgresSliceConfiguration.class)
class CatalogItemRepositoryTest {

    @Autowired
    CatalogItemRepository repository;

    @Autowired
    TestEntityManager entityManager;

    @Autowired
    DataSource dataSource;

    @Test
    void usesPostgreSqlBackend() throws Exception {
        try (Connection connection = dataSource.getConnection()) {
            assertThat(
                connection.getMetaData().getDatabaseProductName()
            ).isEqualTo("PostgreSQL");
        }
    }

    @Test
    void writesAndReadsMappedValues() {
        CatalogItem saved = repository.saveAndFlush(
            new CatalogItem("MAP-001", "Java Study Handbook", true)
        );

        Long id = saved.getId();
        assertThat(id).isNotNull();

        entityManager.clear();

        CatalogItem loaded = repository.findBySku("MAP-001")
            .orElseThrow();

        assertThat(loaded.getId()).isEqualTo(id);
        assertThat(loaded.getLabel()).isEqualTo("Java Study Handbook");
        assertThat(loaded.isActive()).isTrue();
    }

    @Test
    void filtersSortsAndPagesActiveItems() {
        seedCatalog();

        Page<CatalogItem> first = repository.findByActiveTrue(
            PageRequest.of(0, 2, Sort.by("sku").ascending())
        );
        Page<CatalogItem> second = repository.findByActiveTrue(
            PageRequest.of(1, 2, Sort.by("sku").ascending())
        );

        assertThat(first.getContent())
            .extracting(CatalogItem::getSku)
            .containsExactly("A100", "B100");
        assertThat(first.getTotalElements()).isEqualTo(3);
        assertThat(first.hasNext()).isTrue();

        assertThat(second.getContent())
            .extracting(CatalogItem::getSku)
            .containsExactly("C100");
        assertThat(second.getTotalElements()).isEqualTo(3);
        assertThat(second.hasNext()).isFalse();
    }

    @Test
    void mapsClosedProjectionWithDerivedPredicate() {
        seedCatalog();

        List<CatalogLabel> labels =
            repository.findByActiveTrueAndLabelStartingWithIgnoreCase(
                "jAvA", Sort.by("sku").ascending()
            );

        assertThat(labels)
            .extracting(CatalogLabel::getSku)
            .containsExactly("A100", "B100");
        assertThat(labels)
            .extracting(CatalogLabel::getLabel)
            .containsExactly("Advanced Java", "Java Basics");
    }

    @Test
    void databaseRejectsDuplicateSku() {
        repository.saveAndFlush(
            new CatalogItem("DUP-001", "First entry", true)
        );

        assertThatThrownBy(() -> repository.saveAndFlush(
            new CatalogItem("DUP-001", "Duplicate entry", false)
        )).isInstanceOf(DataIntegrityViolationException.class);
    }

    private void seedCatalog() {
        repository.saveAll(List.of(
            new CatalogItem("B100", "Java Basics", true),
            new CatalogItem("D100", "Java Persistence", false),
            new CatalogItem("C100", "Kotlin in Practice", true),
            new CatalogItem("A100", "Advanced Java", true)
        ));
        repository.flush();
        entityManager.clear();
    }
}
~~~

`Replace.NONE` requests not replacing the application's `DataSource` with a different test database. Default test database detection policies vary across versions; declaring this explicitly makes the intent to use the container clear. [AutoConfigureTestDatabase.Replace API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/jdbc/AutoConfigureTestDatabase.Replace.html).

### 8.1. Why Are These Assertions Valuable?

- Checking metadata catches configurations running H2 even though a PostgreSQL container started.
- `flush` pushes changes to the database rather than letting write errors surface only after assertions finish.
- `clear` removes entities held in the first-level persistence context before reading back.
- Fixtures are inserted out of sort order to avoid accidental reliance on insertion order.
- An inactive record is present so a predicate missing `active = true` produces wrong results.
- More than one page exists so both page content and total record counts are observed.
- The projection test verifies both SKU order and the `label` field.
- The unique test forces the database to execute the conflicting write operation.

After a constraint exception, the unique test does not continue running queries inside the already-failed transaction; it finishes so the framework rolls back. Nor does this test slice prove that services have proper transaction boundaries or that every production Unicode collation option has been tested.

The code snippets are illustrative material for test design, not a report of executed passes in a specific project.

## 9. When DynamicPropertySource Is Needed Instead of Service Connection

Another connection option is registering dynamic properties from the container. This option is useful when a project needs manual control over properties or does not yet use service connections.

The following snippet illustrates **the declaration of an alternative test class**, not something to merge into the class using `PostgresSliceConfiguration` above:

~~~java
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DataJpaTest(properties = {
    "spring.jpa.hibernate.ddl-auto=create-drop",
    "spring.sql.init.mode=never",
    "spring.flyway.enabled=false",
    "spring.liquibase.enabled=false"
})
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class CatalogItemDynamicConnectionTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("catalog_test")
            .withUsername("catalog_test")
            .withPassword("catalog_test");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    // Add repository test methods matching the goals in the previous section.
}
~~~

`@DynamicPropertySource` uses a static method receiving `DynamicPropertyRegistry`; values are supplied lazily via suppliers when properties are resolved. [Dynamic property sources](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html).

In the JUnit extension approach, a static `@Container` is shared across methods of the class; an instance field has a different lifecycle. The extension module does not guarantee parallel execution safety by default. [Testcontainers JUnit Jupiter integration](https://java.testcontainers.org/test_framework_integration/junit_5/).

Do not control the same container with both Spring bean lifecycle and the JUnit extension. Clearly pick one owner for start/stop.

If multiple classes reuse a Spring context, the context can be cached according to test configuration. A stopped container while a cached context still holds an old `DataSource` will cause connection errors in the next class. Coordinate backend and context lifecycles; do not add `@DirtiesContext` to every test out of habit. [Spring TestContext context caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html).

## 10. Choose Schema Creation Based on What Needs to Be Proven

A fresh database container is merely a place running an engine. It does not know on its own which tables, indexes, extensions, or baseline data the application needs.

| Goal | Suitable structure-creation approach | Scope of conclusion |
| --- | --- | --- |
| Learning simple JPA mapping | Hibernate generates fixture schema | Mapping/queries run against entity-generated schema |
| Testing repositories on application schema | Run application migrations | Queries and mapping match the managed schema |
| Testing schema upgrades | Start from old schema/data then run new migrations | The chosen transition path preserves the data contract |
| JDBC/R2DBC without ORM schema generation | Controlled migrations or SQL init | Structure is initialized properly before repositories run |

For a real migration test, you can choose Flyway as the primary mechanism and let Hibernate validate:

~~~text
spring.jpa.hibernate.ddl-auto=validate
spring.flyway.enabled=true
spring.liquibase.enabled=false
spring.sql.init.mode=never
~~~

This is an illustrative choice. If the application uses Liquibase, use the corresponding mechanism; do not enable both just to increase the number of components under test.

Spring Boot supports several database initialization mechanisms and recommends choosing one primary schema-creation mechanism. When moving from an embedded database to another database, explicitly declare how the schema is built instead of relying on old defaults. [Spring Boot 3.5 database initialization](https://docs.spring.io/spring-boot/3.5/how-to/data-initialization.html).

For the unique SKU example, the fixture schema was generated from annotations. If production only manages constraints through migrations, add a test on the real migrations; valid annotations do not prove that migrations created the right constraint.

Seed data must also be intentional. Do not load hundreds of sample rows into every test when a handful of records can clearly expose predicates, ordering, and page boundaries.

## 11. Adjustments When the Sample Store Is JDBC

With Spring Data JDBC, keep the PostgreSQL container if that is the engine to verify, but choose `@DataJdbcTest` and an appropriate relational model.

What needs to change:

- Mapping annotations to those supported by Spring Data JDBC.
- Repository infrastructure to Spring Data JDBC.
- Schema creation mechanism to appropriate migrations or SQL init.
- Assertions to match aggregate semantics and actual write operations.

Do not keep `@Entity`, `TestEntityManager`, or JPA dirty-checking assumptions in a JDBC test.

An example model might look like:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Table;

@Table("catalog_item")
public record CatalogRow(
    @Id Long id,
    String sku,
    String label,
    boolean active
) {
}
~~~

This class only illustrates JDBC mapping; using it requires the corresponding schema, repository, and initialization configuration. Query and projection capabilities must be evaluated under the JDBC module rather than copying every JPA method and assuming identical execution.

If the goal is solely to test a DAO using `JdbcTemplate`, `@JdbcTest` may be a better-scoped fit. It focuses on JDBC components and disables regular component scanning per slice configuration; custom DAOs may need to be imported explicitly. [JdbcTest API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/jdbc/JdbcTest.html).

This distinction helps explain a “repository bean not found” error: the slice annotation might be loading the wrong layer, not necessarily that the database or container is broken.

## 12. Adjustments When the Sample Store Is R2DBC

`@DataR2dbcTest` focuses on R2DBC repositories, models, and infrastructure. Do not apply JDBC test transaction assumptions to it just because the backend is still PostgreSQL. [DataR2dbcTest API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/data/r2dbc/DataR2dbcTest.html).

Verify separately:

1. The JVM has the corresponding R2DBC driver.
2. Configuration creates the right `ConnectionFactory` pointing to the container.
3. URLs and connection details follow the R2DBC protocol when using reactive APIs.
4. The schema has been initialized via an appropriate mechanism.
5. The test actually awaits completion/error of the operation.

The assertion flow should express the executed work:

~~~text
Create fixture
    -> await write completion
    -> execute query
    -> collect results
    -> verify data and completion/error
    -> clean up fixture per chosen strategy
~~~

Simply calling `repository.save(...)` and discarding the publisher does not prove data was written. Avoid fire-and-forget `subscribe()` calls that allow the test method to exit before assertions run.

You can use tools like Reactor `StepVerifier` or the appropriate stack's coroutine adapter to observe results. That choice should preserve pipeline errors rather than turning every error into an empty list.

If the test requires reactive transactions, design the corresponding reactive transaction boundary. Otherwise, use cleanup mechanisms and an isolated test database/schema; do not assume the slice annotation rolls back every operation automatically.

Also distinguish the PostgreSQL server container from a JDBC client and an R2DBC client. Sharing the same server does not mean two different clients automatically share the same transaction.

## 13. Adjustments When the Sample Store Is MongoDB

`@DataMongoTest` is the slice for MongoDB mapping/repositories; do not carry over `@DataJpaTest`'s default test transaction assumptions. [DataMongoTest API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/data/mongo/DataMongoTest.html).

The test needs to establish:

- Which database and collections fall within the test's scope.
- Where required indexes or validators are created.
- How IDs, nullable fields, and missing fields are represented.
- Which custom converters and auditing configurations need to be imported.
- How fixtures are cleaned up when rollback is not applicable.

If the goal involves multi-document transactions, a standalone `mongod` does not sufficiently represent the required topology. `MongoDBContainer` provides support for setting up a replica set depending on API/version; use the proper configuration and wait for the replica set to become ready. A single-node replica set also does not prove multi-node failover behavior. [Testcontainers MongoDB module](https://java.testcontainers.org/modules/databases/mongodb/).

Do not assume a field marked unique on the model has automatically become an index in the backend. If the contract requires rejecting duplicate data, ensure the index is created through the real mechanism and then verify the rejection behavior.

With search-capable stores or asynchronously updated indexes, post-write assertions must also respect the engine's visibility rules. Adding a fixed sleep does not replace awaiting the condition the test actually requires.

## 14. Isolating Test Data and Transactions

Distinguish four lifecycle levels:

| Level | Question to answer |
| --- | --- |
| Container | Is the backend started/stopped per method, class, or context? |
| Database/schema | Do tests share data structures and namespaces? |
| Transaction | Which operations are actually rolled back after each test? |
| Fixture | Which records, indexes, or seed data remain? |

Sharing one container is not necessarily a bug if data is isolated properly. Starting a new container is also not enough if the application still points to an external database via an overriding property.

With JPA/JDBC slices that have test transactions, rollback helps isolate changes within the managed scope. It does not automatically undo a transaction committed separately via `REQUIRES_NEW`, work on another thread, or side effects outside the database.

Spring TestContext transactions and application transactions are two scopes to distinguish. When you want to verify service boundaries or failures at commit time, design tests to avoid an outer test transaction altering the behavior under observation. [Spring TestContext transaction management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html).

For example, repository tests after `flush` help catch statement errors. A deferred constraint checked at commit or a callback that only runs after commit may require a separate test where the transaction actually ends.

If cleaning up data via delete statements, account for foreign key order and parallel test execution. Never let one method wipe an entire table currently in use by another method. You can choose separate schemas/databases per test group or clear data namespaces.

Do not blindly use a query currently under test to clean up fixtures. If that query has a faulty predicate, leftover data can cause later tests to fail mysteriously.

## 15. Intentionally Supplement Configuration When a Slice Is Not Enough

A slice is only valuable when it includes the dependencies of the behavior being tested.

| Missing component | Resolution direction |
| --- | --- |
| Application-specific converter | Import the required converter configuration or bean |
| Auditor/time provider | Import auditing configuration and use deterministic actor/time sources |
| Repository fragment depending on another bean | Load the fragment and the minimal required collaborators |
| Service coordinating multiple repositories | Choose an integration test or intentionally import the service scope |
| External client outside test scope | Use a contract-aligned test double instead of starting unnecessary systems |
| Coordinated multiple stores | Load and explicitly define each backend, manager, and coordination boundary |

Do not switch to `@SpringBootTest` for every missing-bean error before understanding whether that bean belongs in the test target. Conversely, if the goal is full-application wiring, a slice patched to load nearly every bean may no longer be an understandable choice.

For auditing, verify metadata is written/read according to contract, not merely that an auditor bean exists. For fragments, observe the modified data through the real backend if the goal is the fragment's SQL/mapping.

When testing Query by Example, fixtures and probes must also make clear which properties participate in the predicate; default values of primitive fields can inadvertently create unintended filter conditions. Test only the capabilities the store module supports and the application actually uses.

## 16. Running Tests Reliably Locally and in CI

### 16.1. Host and Port Must Come from the Container

Do not hard-code `localhost:5432` for Testcontainers PostgreSQL. The host-published port may be dynamically assigned; the host itself may also differ from `localhost` in some runtimes. Use the JDBC URL provided by the container or the appropriate connection details. [Testcontainers networking](https://java.testcontainers.org/features/networking/).

For generic containers, distinguish the port inside the container from the mapped port on the host. A URL with the right protocol but the wrong side of the port mapping still causes connection failures.

### 16.2. Wait for Readiness Using Appropriate Signals

A running process does not guarantee the service is ready to accept requests or has finished initializing. Use the module/container wait strategy and appropriate readiness checks; avoid adding `Thread.sleep` to paper over startup races. [Startup and wait strategies](https://java.testcontainers.org/features/startup_and_waits/).

Even after the database is ready, migrations/schema initialization must still finish before queries touch those tables.

### 16.3. Distinguish Infrastructure Errors from Data Contract Errors

| Observed error | What to check first |
| --- | --- |
| Docker/compatible runtime not found | Runtime accessibility from the test process |
| Unable to pull image | Registry connectivity, permissions, or image/tag |
| Connection refused | Container lifecycle, host, mapped port, and readiness |
| Authentication failed | Connection details actually used by the application |
| Table/collection missing as expected | Migrations, schema init, namespace, and initialization order |
| Repository bean missing | Slice, package scanning, and module configuration |
| Query returns wrong data | Fixtures, mapping, predicates, sorting, and engine semantics |
| Passes alone but fails in full suite | Shared data, context cache, and backend lifecycle |

Do not turn a backend startup failure into a “passed” test. If a group of tests is skipped due to environment conditions, CI reports must clearly distinguish passed, failed, and skipped.

### 16.4. Optimize After Knowing Where the Cost Lies

You can group tests by store and configuration to leverage contexts/containers with matching lifecycles. Before changing anything, measure time spent pulling images, starting databases, loading contexts, running migrations, and executing queries.

A brand-new container per test usually increases startup cost; an overly broad shared container makes data isolation harder. Base the decision on failure blast radius and desired concurrency.

Increasing parallelism does not automatically cut runtime if the database faces resource contention or tests delete each other's fixtures. Prioritize an understandable isolation model before tuning concurrency.

## 17. Selection Matrix for a Sample Module

Suppose the sample module has four verification groups:

| Group | Test scope | Backend | Primary evidence |
| --- | --- | --- | --- |
| Calculation rules in services | Unit | None | Outcomes and business logic branches |
| JPA mapping, derived queries, pages, and projections | Data JPA slice | PostgreSQL container | Real data and contract-compliant queries |
| JDBC-specific repositories in the JDBC sample | Data JDBC slice | Corresponding sample engine | Aggregate mapping and accurate SQL |
| Coordinated service/repository/fragment workflows | Application integration | Required backend | Wiring and commit/rollback outcomes |

If the module also includes MongoDB or R2DBC, create groups for those stores with suitable drivers, fixtures, and cleanup. Do not treat a passing JPA test suite as proof for all Commons abstractions across every module.

A minimal useful scope should be able to answer:

1. Which exact Spring layer is being loaded?
2. Which backend is connected, via which client/driver?
3. From which source are schemas, indexes, or mappings created?
4. Can the fixtures expose faulty predicates/sorts/counts?
5. Do assertions observe real data and completion/error signals?
6. Is state isolated when running multiple tests?
7. Which production capabilities are not yet reproduced by this environment?

## 18. Knowledge Self-Check

1. Why are test slices and Testcontainers not mutually exclusive choices?
2. When is `DataJdbcTest` more appropriate than `JdbcTest`, and vice versa?
3. What does a running `PostgreSQLContainer` still fail to prove about the test's `DataSource`?
4. Why are more records than one page size needed when testing pagination and counts?
5. Which blind spots do `flush` and `clear` eliminate in the JPA example?
6. What evidence about application migrations does a Hibernate schema generated from entities miss?
7. Why should you not assume a MongoDB or R2DBC slice has the same rollback behavior as a JPA slice?
8. How should context caching be coordinated with container lifecycles?
9. When is it necessary to leave a slice to verify real services and transactions?
10. How does a container with the same engine but different topology, extensions, or collation limit conclusions?

Choosing a slice focuses on the right Spring components; choosing a backend verifies the right store behavior. Purposeful fixtures, confirmed connections, and assertions observing real data clarify the capabilities of each Spring Data implementation rather than merely confirming that an application context starts.
