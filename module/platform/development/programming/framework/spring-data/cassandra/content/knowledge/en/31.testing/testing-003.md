# `@DataCassandraTest` and the Loaded Configuration Scope

In the **SPRING_DATA_CASSANDRA** module, applications use Spring Data Cassandra to access Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL. During testing, we need to verify that the mapping layer and queries actually execute properly against Cassandra, while limiting unrelated application components so results are easy to diagnose.

This lesson belongs to the **Testing** chapter and focuses on **`@DataCassandraTest` and the loaded configuration scope**: which beans this test slice initializes, which beans it excludes, how to connect to real Cassandra in a test environment, and when to expand the context. The hands-on portion uses query-driven table modeling, partition keys, repositories, and `CassandraTemplate`; considerations around paging, consistency, and performance are framed within the proper scope of distributed data testing.

## 1. Why Do We Need a Test Slice for Cassandra?

Suppose an application has the following classes:

- `Inventory` mapped with `@Table` to a Cassandra table.
- `InventoryRepository` extending `CassandraRepository`.
- `InventoryService` using the repository to handle stock reservation rules.
- `InventoryController` receiving HTTP requests.
- Several other components connecting to Kafka, making HTTP calls, running schedulers, or configuring security.

We want to verify the question **"do the entity and repository save/read the right Cassandra table?"**. Booting every controller, service, message consumer, and integration client makes tests resource-heavy, hard to isolate, and prone to failing due to an unrelated dependency.

`@DataCassandraTest` is a **test slice** provided by Spring Boot. It configures the parts of the application related to Spring Data Cassandra instead of loading all normal application auto-configurations and components.

```mermaid
flowchart TD
    A["@DataCassandraTest"] --> B["Spring TestContext + Cassandra slice bootstrap"]
    B --> C["Cassandra connection / CqlSession"]
    B --> D["Mapping, conversion, CassandraTemplate"]
    B --> E["Entity @Table + Cassandra repository"]
    B -. "Not scanned by default" .-> F["Controller / Service / regular components"]
    B -. "Not started" .-> G["Web server and full application integrations"]
    C --> H[("Real Cassandra: container or test cluster")]
    D --> H
    E --> H
```

**Two boundaries to separate:**

1. **Spring ApplicationContext boundary:** `@DataCassandraTest` restricts which beans and auto-configurations are loaded.
2. **Data system boundary:** the test slice still executes CQL against a reachable Cassandra instance. A small context **does not mean** using a fake database or running completely in memory.

Therefore, this is usually a **persistence-layer slice integration test**, not a pure unit test. If you need to test pure Java algorithms in isolation, you should still use unit tests without starting a Spring context.

## 2. Which Beans Are Loaded, and Which Are Excluded?

### 2.1. Components Typically Loaded

According to the Spring Boot documentation, `@DataCassandraTest` configures `CassandraTemplate`, discovers `@Table` entities, and configures Spring Data Cassandra repositories by default. Underneath them, the corresponding auto-configurations can set up the Cassandra connection, session, mapping context, converters, and required infrastructure beans.

| Group | Default Behavior | Testing Purpose |
| --- | --- | --- |
| Entities annotated with `@Table` | Detected within the slice's entity scan scope. | Verify table names, partition/clustering keys, and conversions. |
| Spring Data Cassandra repositories | Created from repository interfaces within the scan scope. | Test `save`, `findById`, query methods, and declared CQL. |
| `CassandraTemplate` | Auto-configured when dependency conditions are met. | Test mapping/CQL operations through the template. |
| `CqlSession` / connection configuration | Cassandra infrastructure is configured to access the cluster. | Run CQL, set up baseline data, or clean up test data. |
| Mapping/converters and supporting beans | Configured according to Spring Data capabilities and classpath. | Verify serializing, deserializing, and custom conversions. |
| Reactive Cassandra | May be configured if the required libraries and conditions are present. | Test `ReactiveCassandraRepository` / `ReactiveCassandraTemplate` in reactive apps. |

Do not treat every bean name in the table as an unconditional guarantee: the actual list also depends on the **Spring Boot version, Spring Data version, classpath dependencies, and project configuration**. For example, if the project does not include reactive support, do not expect reactive repositories to appear.

### 2.2. Components Not Scanned by Default

| Component | Default in Slice | How to Handle When Truly Needed |
| --- | --- | --- |
| `@Service` such as `InventoryService` | Not automatically component-scanned to load all business logic. | `@Import` the specific class or choose `@SpringBootTest` if testing the full flow. |
| `@RestController`, MVC endpoints, security filters | No full web application context. | `@WebMvcTest` for web slice, `@SpringBootTest` for full-app integration. |
| Regular `@Component` | Not scanned by default solely due to the annotation. | `@Import` or intentional test configuration. |
| Custom `@ConfigurationProperties` | Not scanned by default as an application bean. | `@EnableConfigurationProperties(MyProperties.class)`. |
| Kafka integration, message listeners, schedulers, HTTP clients | Not enabled as in the full application just by being present in the project. | Separate appropriate integration tests; add only dependencies under test. |
| All application `@Configuration` classes | Not loaded automatically in full for app-specific configs. | Import minimal config, watching out for transitive imports. |

**Important exception:** A bean outside the default slice can still appear if brought in via `@Import`, `@TestConfiguration`, enabled auto-configurations, special bean definitions, or application configurations. Thus, saying "`@Service` is never loaded in `@DataCassandraTest`" is too absolute.

### 2.3. What Does the Annotation Do Underneath?

In common Spring Boot generations, `@DataCassandraTest` combines the Spring Test infrastructure, a Cassandra slice bootstrapper, component type exclusion filters, a directive to **disable full auto-configuration**, and imports only Cassandra-related auto-configurations.

Several components typically appear in the slice's auto-configuration list:

- Auto-configuration for Cassandra connection/session.
- Spring Data Cassandra mapping, template, and repositories.
- Conditional reactive variants.
- Certain supporting configurations such as SSL; in some versions, cache auto-configuration as well.
- `ServiceConnectionAutoConfiguration` integration from Testcontainers if the corresponding dependency is present and used.

Exact package names and lists **change between Spring Boot 3.x and 4.x**. Do not copy an auto-configuration class list verbatim from one version into a project running another version. The **Test Slices** appendix of your exact Spring Boot version is the definitive reference.

## 3. Preparing Dependencies and Imports by Version

The `@DataCassandraTest` API differs in **package import** when moving from Spring Boot 3.x to 4.x; in Spring Boot 4.x, the test slice is provided through a dedicated Cassandra test module.

| Item | Spring Boot 3.x | Spring Boot 4.x |
| --- | --- | --- |
| Annotation import | `org.springframework.boot.test.autoconfigure.data.cassandra.DataCassandraTest` | `org.springframework.boot.data.cassandra.test.autoconfigure.DataCassandraTest` |
| Test dependency | Usually included via `spring-boot-starter-test` and test autoconfigure. | Add the `spring-boot-data-cassandra-test` module per Boot 4 dependency layout. |
| Data layer | `spring-boot-starter-data-cassandra`. | Spring Data Cassandra dependency matching the Boot 4 BOM/starter. |
| Testcontainers | Can use `@ServiceConnection` from Boot 3.1+ if `spring-boot-testcontainers` is added. | Continue using Service Connection via the appropriate Boot 4 module. |
| Testcontainers package | Depends on Testcontainers major version; e.g., 1.x uses `org.testcontainers.containers.CassandraContainer`. | Testcontainers 2.x uses new Cassandra module artifacts/packages; check the managed version. |

Example **Gradle, Spring Boot 3.x**:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-cassandra'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:cassandra'
}
```

These dependencies illustrate the mechanism without pinning versions. Let Spring Boot dependency management/BOM resolve compatible versions. With Boot 4.x and Testcontainers 2.x, update artifacts and imports according to the corresponding BOM; in particular, the `spring-boot-data-cassandra-test` module is required.

**Do not add `@AutoConfigureTestDatabase` expecting to replace Cassandra with H2.** The relational test DataSource replacement mechanism does not turn CQL and Cassandra repositories into SQL repositories. A `@DataCassandraTest` connecting to Cassandra must have a real Cassandra endpoint: such as Testcontainers, a local cluster, or a dedicated test environment.

## 4. Complete Example: Testing a Repository Against Cassandra with Testcontainers

Let us build an end-to-end test at the **persistence layer**, loading only the Cassandra slice. This example targets **Spring Boot 3.x + Testcontainers 1.x + JUnit Jupiter**. For Boot 4, replace the imports/dependencies noted above.

### 4.1. Entity Mapped to a Table by Query Key

Suppose the business needs to look up inventory by SKU; each SKU is an independent key.

```java
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("inventory_by_sku")
public class Inventory {

    @PrimaryKey
    private String sku;

    private int available;

    public Inventory() {
    }

    public Inventory(String sku, int available) {
        this.sku = sku;
        this.available = available;
    }

    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = sku;
    }

    public int getAvailable() {
        return available;
    }

    public void setAvailable(int available) {
        this.available = available;
    }
}
```

Here, `sku` is both the partition key and single-column primary key. Tests must verify the actual mapping and round trip; merely testing Java objects in memory does not prove Cassandra mapping.

Repository:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface InventoryRepository
        extends CassandraRepository<Inventory, String> {
}
```

`@DataCassandraTest` is enough to create the repository proxy, mapping, and template as long as the classes are in the proper scan scope. There is no need to import `InventoryService` or start an HTTP server.

### 4.2. Explicitly Creating Keyspace and Table

Create `src/test/resources/cql/inventory-schema.cql`:

```sql
CREATE KEYSPACE IF NOT EXISTS learning_test
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS learning_test.inventory_by_sku (
    sku text PRIMARY KEY,
    available int
);
```

This schema is for a **single-node test Cassandra**, not a replication factor recommendation for production. `SimpleStrategy` and RF=1 fit a simple container example; multi-datacenter deployments must choose replication strategy, RF, and consistency levels according to real requirements.

Important point: `@Table` is mapping metadata, **not a guarantee that Cassandra automatically has the keyspace/table**. Other schema initialization approaches exist, but a reliable test should manage the schema explicitly. The example below uses Testcontainers' `withInitScript` to create the schema before Spring Data executes repository queries.

### 4.3. Running the Test Slice with a Container

```java
import com.datastax.oss.driver.api.core.CqlSession;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.cassandra.DataCassandraTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.testcontainers.containers.CassandraContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@DataCassandraTest(properties = "spring.cassandra.keyspace-name=learning_test")
class InventoryRepositorySliceTest {

    @Container
    @ServiceConnection
    static final CassandraContainer<?> cassandra =
            new CassandraContainer<>("cassandra:4.1")
                    .withInitScript("cql/inventory-schema.cql");

    @Autowired InventoryRepository repository;
    @Autowired CassandraTemplate template;
    @Autowired CqlSession session;

    @BeforeEach
    void clearData() {
        session.execute("TRUNCATE learning_test.inventory_by_sku");
    }

    @Test
    void repositoryPersistsAndReadsMappedEntity() {
        repository.save(new Inventory("SKU-001", 12));

        assertThat(repository.findById("SKU-001"))
                .hasValueSatisfying(saved ->
                        assertThat(saved.getAvailable()).isEqualTo(12));
    }

    @Test
    void templateSeesTheSamePersistedRow() {
        repository.save(new Inventory("SKU-002", 7));

        Inventory found =
                template.selectOneById("SKU-002", Inventory.class);

        assertThat(found).isNotNull();
        assertThat(found.getSku()).isEqualTo("SKU-002");
        assertThat(found.getAvailable()).isEqualTo(7);
    }
}
```

Key points to understand:

1. `@Testcontainers` combined with `@Container` manages the container lifecycle for the test class. A static container is shared across test methods in the class.
2. `@ServiceConnection` supplies Cassandra connection details to Spring Boot from the container (requires `spring-boot-testcontainers`), avoiding hardcoded host/port values that change across runs.
3. The `spring.cassandra.keyspace-name` property selects the default keyspace. Service connection primarily provides connection details; **the schema/keyspace must still be initialized**.
4. `CassandraTemplate` and the repository share the same Spring Data Cassandra configuration in the slice. Round-trip tests catch table name, column type, key, and conversion bugs.
5. `TRUNCATE` gives each test a clean initial state. This is straightforward for **sequentially run test classes**; do not share a table across parallel tests that truncate over each other.
6. This test requires Docker/Testcontainers and Cassandra startup time. It is not an environment-independent unit test.

**Compatibility note:** With Testcontainers 2.x, the `CassandraContainer` namespace and module artifact have changed. When porting the example to Spring Boot 4, update Spring Boot imports, the test slice module, and Testcontainers dependencies together according to the project BOM.

### 4.4. When Not Using `@ServiceConnection`

You can register connection properties using `@DynamicPropertySource`. This is an explicit alternative when a project does not yet use Service Connection or needs environment-specific host/port control:

```java
@Testcontainers
@DataCassandraTest
class InventoryWithDynamicPropertiesTest {

    @Container
    static final CassandraContainer<?> cassandra =
            new CassandraContainer<>("cassandra:4.1")
                    .withInitScript("cql/inventory-schema.cql");

    @DynamicPropertySource
    static void cassandraProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.cassandra.contact-points",
                () -> cassandra.getHost() + ":"
                        + cassandra.getMappedPort(9042));
        registry.add("spring.cassandra.local-datacenter",
                cassandra::getLocalDatacenter);
        registry.add("spring.cassandra.keyspace-name",
                () -> "learning_test");
    }

    @Autowired InventoryRepository repository;
}
```

This snippet requires importing the same annotations/test classes as the previous example, plus `org.springframework.test.context.DynamicPropertyRegistry` and `DynamicPropertySource`. With Testcontainers 1.x, `CassandraContainer` provides datacenter and mapped port details; values should not be guessed statically.

Choose **one primary mechanism for providing connection details** to avoid confusing configurations. When `@ServiceConnection` is used, Spring Boot prioritizes the connection details it provides over the corresponding connection properties. Other properties such as keyspace still need to be specified when necessary.

## 5. Loading Extra Beans Without Turning the Slice into a Full Context

A common need: a repository uses a custom converter, entity callback, or simple helper that the default slice does not scan. There are clear ways to add only what is needed.

### 5.1. `@Import` a Specific Configuration or Bean

```java
@DataCassandraTest
@Import(InventoryCassandraMappingConfig.class)
class InventoryMappingTest {

    @Autowired InventoryRepository repository;
}
```

In this example, `InventoryCassandraMappingConfig` is a real application configuration that only registers mapping/conversion beans relevant to the test. Spring may also bring that configuration's dependencies into the context; therefore, choose small configurations that do not pull in HTTP clients, brokers, or the entire service layer.

If a repository requires a custom callback (such as normalizing data before writes), importing the real callback may be necessary so the test reflects production behavior. Conversely, if the test targets **default mapping**, avoid automatically importing batches of unrelated configurations.

### 5.2. `@TestConfiguration` for Test-Only Beans

```java
@DataCassandraTest
class InventoryWithClockTest {

    @TestConfiguration(proxyBeanMethods = false)
    static class ExtraBeans {

        @Bean
        Clock clock() {
            return Clock.fixed(
                    Instant.parse("2026-01-01T00:00:00Z"),
                    ZoneOffset.UTC);
        }
    }

    @Autowired Clock clock;
}
```

Import `Clock`, `Instant`, and `ZoneOffset` from `java.time`, and `@Bean`, `@TestConfiguration` from Spring accordingly. This nested configuration illustrates providing a controlled dependency when the test genuinely uses it. **Do not create dummy beans just to make the context start** if a missing bean signals an unsuitable dependency design.

### 5.3. Intentionally Loading `@ConfigurationProperties`

Per Spring Boot documentation, regular `@ConfigurationProperties` beans are not scanned in `@DataCassandraTest`. If a custom Cassandra mapper needs a properties object:

```java
@DataCassandraTest
@EnableConfigurationProperties(MyMappingProperties.class)
class InventoryPropertiesTest {

    @Autowired MyMappingProperties properties;
}
```

This is a structural example: `MyMappingProperties` must be a `@ConfigurationProperties` class declared in the application. The fact that Boot binds internal `spring.cassandra.*` properties for auto-configuration **does not mean** all custom properties classes are scanned as well.

### 5.4. Using `includeFilters` / `excludeFilters` When Scan Control Is Needed

`@DataCassandraTest` provides `includeFilters` and `excludeFilters` to adjust which beans pass through component scanning, and `excludeAutoConfiguration` to exclude specific auto-configurations. For example:

```java
@DataCassandraTest(
    includeFilters = @ComponentScan.Filter(
        type = FilterType.ASSIGNABLE_TYPE,
        classes = CustomMappingHelper.class
    )
)
class InventoryWithHelperTest {
    // CustomMappingHelper must be within an appropriate scan scope.
}
```

`includeFilters` is not a universal fix for every missing-bean issue: its effectiveness depends on component scan roots, package boundaries, and the test slice's filters. When only one specific class is needed, `@Import` is usually easier to read and control.

**Avoid placing `@SpringBootApplication` on auxiliary test configurations** or manually declaring overly broad `@ComponentScan` without understanding `TypeExcludeFilter`; doing so can pull service/controller beans and unintended integrations into the slice.

## 6. Verifying the Actual ApplicationContext Scope

Do not rely solely on annotation names. You can verify which beans actually exist or are excluded in a test:

```java
@DataCassandraTest
class CassandraSliceBoundaryTest {

    @Autowired ApplicationContext context;

    @Test
    void containsPersistenceInfrastructure() {
        assertThat(context.getBeansOfType(CassandraTemplate.class))
                .isNotEmpty();
        assertThat(context.getBeansOfType(InventoryRepository.class))
                .isNotEmpty();
    }

    @Test
    void doesNotScanBusinessServiceByDefault() {
        assertThat(context.getBeansOfType(InventoryService.class))
                .isEmpty();
    }
}
```

These test snippets assume `InventoryRepository` resides in a scanned package and `InventoryService` is a normal `@Service` not manually `@Import`ed. Import `ApplicationContext` and the corresponding JUnit/Spring/AssertJ classes.

If `InventoryService` unexpectedly appears, check:

- `@Import` or `@TestConfiguration` in the test class or base test class.
- Manual `@ComponentScan` and `@EnableCassandraRepositories` declarations in application configuration.
- Configurations transitively imported from the discovered `@SpringBootConfiguration`.
- Special auto-configurations or bean definitions provided by libraries.

A slice needs enough configuration to run the persistence layer, while maintaining **explainable dependency boundaries**. Trying to "patch" a test by loading the entire application defeats the benefit of catching improper layer coupling.

## 7. What Should Be Tested in `@DataCassandraTest`?

### 7.1. Entity Mapping and Data Keys

A meaningful test should catch mapping mistakes, such as:

- `@Table` pointing to the wrong table or keyspace.
- `@PrimaryKey`, `@PrimaryKeyClass`, or `@PrimaryKeyColumn` not matching Cassandra's primary key structure.
- Clustering columns having the wrong order or sort direction for the query to be served.
- Incompatible Java and Cassandra types; missing custom converters.
- CQL column names and Java field names not mapped properly.

Example with a user-keyed table:

```sql
CREATE TABLE learning_test.orders_by_customer (
    customer_id uuid,
    created_at timestamp,
    order_id uuid,
    state text,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

If an entity uses a composite key, a test that only calls the constructor cannot catch code that misidentifies `customer_id` as a non-partition key or reverses the clustering key order. Save multiple rows, query by `customer_id`, and verify that the returned order matches the table design; if paging is used, verify advancing with the paging state / API paging mechanism as well.

### 7.2. Repository Queries and CQL

Tests should cover key operations:

1. `save` and `findById` round trip.
2. Query methods or `@Query` executing properly with real query keys.
3. Multi-row operations with paging/sorting matching partition/clustering keys.
4. Conditional CQL queries (`IF NOT EXISTS` or `IF ...`) handled via the `[applied]` result, not merely checking for exceptions.
5. Special data types (timestamp, UUID, collections, enums/converters) converting accurately.

Example of a simple `@Query`, querying strictly by an existing partition key:

```java
public interface InventoryRepository
        extends CassandraRepository<Inventory, String> {

    @Query("SELECT * FROM inventory_by_sku WHERE sku = ?0")
    Inventory readBySku(String sku);
}
```

When executed against real Cassandra, queries invalid for the partition/clustering key model can fail; those are precisely the defects a mocked repository misses.

### 7.3. Distinguishing "Written" from "Visible" When Testing

Cassandra is a distributed system. A test running against a single-node container can prove mapping and CQL, but **cannot prove** consistency behavior when replicas/networks are distributed. Evaluating `LOCAL_QUORUM`, `LOCAL_ONE`, serial consistency, failover, and availability requires an appropriate test topology and real failure cases.

Similarly, a test slice does not by itself prove:

- p95/p99 latency under production load.
- Absence of hot partitions when millions of records share a partition key.
- Atomic rollback across a multi-service flow.
- No duplicate payment transactions when clients retry over HTTP.
- Stable paging under arbitrary concurrent writes across multiple partitions.

Those requirements need supplementary load testing, concurrency testing, cross-service integration testing, and fault injection aligned with each goal.

## 8. Test Data, Isolation, and the Rollback Question

An important difference compared to `@DataJpaTest`: never assume `@DataCassandraTest` opens a transaction per test and automatically rolls back data.

| Common Misconception | Reality for the Cassandra Slice | Appropriate Action |
| --- | --- | --- |
| "Because of `@DataCassandraTest`, each test rolls back automatically." | The slice does not provide JDBC-style ACID transactions or Cassandra rollbacks. | Explicitly delete/overwrite data or use an isolated test keyspace. |
| "`@DirtiesContext` will delete Cassandra records." | That annotation prevents Spring from reusing the context; data in Cassandra is external state. | Clean data via CQL or swap dataset/keyspace. |
| "All tests sharing a container and keyspace are isolated." | Other tests can observe each other's data or `TRUNCATE` calls. | Use unique test keys, separate keyspaces, or serialize destructive tests. |
| "We can run tests on dev/prod keyspaces since they roll back." | CQL writes/truncates are real side effects on the connected cluster. | Use a dedicated test container or test cluster and separate profiles. |

Several approaches to designing test data:

- **Unique key per test:** include a UUID in the SKU/partition key; delete the specific keys created by the test during cleanup.
- **Sequential `TRUNCATE`:** easy to understand and suitable for examples, but safe only when no other test uses the same table concurrently.
- **Separate keyspace/container per test group:** strong isolation, higher startup overhead.
- **Versioned CQL fixtures:** manage schema/seeds explicitly; avoid execution-order dependencies between tests.

Avoid using `Thread.sleep(...)` to "wait for Cassandra consistency" as a default practice. If the invariant under test is eventually consistent, define explicit wait conditions, deadlines, and diagnosable failure reporting. For synchronous single-node queries, inserting sleeps usually hides configuration mistakes or broken asynchronous handling in the application.

## 9. Diagnosing Common Test Slice Errors

| Symptom | Cause to Check First | Resolution |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` for `InventoryService` | `@Service` is not scanned by default. | Choose `@Import` if a real collaborator is needed, or `@SpringBootTest` for full flows. |
| `NoSuchBeanDefinitionException` for repository | Test/app packages do not cover the repository, missing starter, or invalid repository. | Check package structure, dependencies, and scan boundaries. |
| Unable to find `@SpringBootConfiguration` | Test is outside the package tree where the bootstrapper searches for app config. | Place the test in the proper package or declare minimal context config explicitly. |
| Connection to `localhost:9042` failed | No cluster running; Testcontainers or connection properties not loaded. | Check Docker, `@Container`, `@ServiceConnection`/`@DynamicPropertySource`, and port. |
| `InvalidQueryException: Keyspace ... does not exist` | Keyspace not created or misspelled. | Create the keyspace in an init script before the test context executes queries. |
| `unconfigured table` | CQL DDL has not run, table is in another keyspace, or mapped name is wrong. | Check scripts, initialization order, and `@Table`. |
| Query fails due to primary key/filter | Query does not fit the partition/clustering key or schema. | Fix table design for the query pattern; do not enable `ALLOW FILTERING` just to make tests pass. |
| Tests pass individually, fail as a suite | Shared keyspace, `TRUNCATE`, static container, or order-dependent fixtures. | Isolate data, watch context caching and container lifecycle. |
| Unusually slow tests | Cassandra startup, slow migrations/schema, too many uncached contexts. | Separate unit tests, share fixtures thoughtfully, measure setup and query time. |
| Application `@ConfigurationProperties` missing | Slice does not scan custom properties by default. | Add `@EnableConfigurationProperties` for the target class. |
| Test starts loading unexpected web/service beans | `@ComponentScan`/`@Import` is too broad. | Narrow configuration and assert beans in the context. |

### Why Can Context Caching Cause Surprises?

Spring TestContext caches **ApplicationContext** instances to avoid repeated initialization. A static container managed by JUnit may be stopped after its test class finishes, while an eligible Spring context gets reused by another test class. If the cached context holds connections pointing to a stopped container, later tests can fail intermittently.

For large test suites, align container and context lifecycles: use context-managed containers or the appropriate Testcontainers import mechanism, design fixture sharing deliberately, and avoid varying connection properties in ways that fragment cache keys. If you choose `@DirtiesContext` to solve lifecycle issues, remember it increases startup overhead and **does not clear Cassandra data**.

## 10. Choosing the Right Test Type for the Goal

| Goal | Appropriate Choice | Coverage |
| --- | --- | --- |
| Test pure Java stock calculation logic | JUnit + Mockito, no Spring startup | Fast logic check, does not test CQL/mapping. |
| Test entity mapping, repository, `CassandraTemplate` | **`@DataCassandraTest` + test Cassandra** | Real persistence, small context. |
| Test controller serialization, validation, HTTP routes | `@WebMvcTest` and mocked dependencies | Web slice, does not test real Cassandra. |
| Test combined service + repository + app configuration | `@SpringBootTest` + test Cassandra | More beans, full app wiring, slower. |
| Test HTTP → service → Cassandra → event broker | `@SpringBootTest` and required real/container dependencies | Cross-system integration journey. |
| Test quorum, failover, contention, high-load latency | Integration/performance tests with matching cluster topology | Distributed operational traits; beyond normal slice scope. |

`@DataCassandraTest` is the right choice when **what you need to verify lives in the Cassandra data layer**. If the target is service business logic, decide what to test via unit tests and what must be tested via integration tests. Turning every check into `@SpringBootTest` slows runs and obscures failures, while mocking out every repository inside the test slice skips the very thing the slice exists to prove.

## 11. Practical Workflow for a Spring Data Cassandra Project

Before adding a `@DataCassandraTest` class, walk through these steps:

1. **Confirm versions.** Verify Spring Boot major version, annotation package, and compatible test slice/Testcontainers dependencies.
2. **Select the technical invariant to test.** Column/key mapping, repository query, `CassandraTemplate`, conversions, paging, or conditional CQL?
3. **Provide real test Cassandra.** Use Testcontainers or a dedicated cluster; supply contact points, local datacenter, keyspace, and credentials if required.
4. **Prepare transparent schema.** Create keyspace and tables matching the real query model, avoiding reliance on leftover config/schema on the runner machine.
5. **Keep the slice minimal.** Import only relevant custom converters/configurations/properties; do not pull in every service just to silence missing-bean errors.
6. **Manage fixtures and isolation.** Use unique keys, cleanup, or dedicated keyspaces; never rely on automatic rollbacks.
7. **Assert real persisted/read results.** Write assertions against stored rows and repository/template queries, including invalid/empty/boundary cases.
8. **Expand tests by risk.** Concurrency, consistency levels, multi-node behavior, performance, and end-to-end flows are verified with test types that have suitable environments.

### Self-Check Questions

1. Does `@DataCassandraTest` automatically load regular `@Service` and `@RestController` beans? When can such a bean still appear?
2. When `CassandraTemplate` autowires successfully, can you conclude that the keyspace and all tables already exist?
3. Why does a repository test using Mockito instead of real Cassandra fail to prove partition key structure and CQL queries?
4. After a test calls `repository.save(...)`, should you expect Spring to roll back Cassandra data when the test finishes?
5. If a test needs a custom converter and `@ConfigurationProperties`, how do you add just those beans while preserving the slice scope?
6. Why does a passing single-node Cassandra test not prove consistency and availability in a multi-replica cluster?
7. How do Spring Boot 3.x and 4.x differ when importing and adding dependencies for `@DataCassandraTest`?

### References

- [Spring Boot — Auto-configured Data Cassandra Tests (current documentation)](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Boot 3.5 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)
- [Spring Boot — Test Slices, auto-configuration list](https://docs.spring.io/spring-boot/appendix/test-auto-configuration/slices.html)
- [Spring Boot — Testcontainers and Service Connections](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [Testcontainers for Java — Cassandra module](https://java.testcontainers.org/modules/databases/cassandra/)

**Key points to remember:** `@DataCassandraTest` creates a **Cassandra-focused Spring context**, containing entity mapping, template, repositories, and required data infrastructure while excluding business/web components. It still requires real Cassandra and explicitly managed test data; it does not automatically provide rollbacks like relational transactions. For reliable testing, establish **bean scope, dependency versions, schema, connection, and isolation** before writing assertions.
