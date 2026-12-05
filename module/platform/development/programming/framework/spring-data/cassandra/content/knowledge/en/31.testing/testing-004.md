# CassandraContainer with Testcontainers in Spring Data Cassandra Testing

Testcontainers' **CassandraContainer** runs a real Apache Cassandra instance inside a Docker container for integration testing **Spring Data Cassandra** components: entity mapping, `CassandraRepository`, `CassandraTemplate`, CQL statements, and how the driver connects to a keyspace. This lesson belongs to the **Testing** chapter of the `SPRING_DATA_CASSANDRA` module, focusing on writing repeatable tests that catch bugs commonly missed by mocked repositories.

A test using real Cassandra can verify query-driven table structures, partition keys, clustering columns, data types, CQL statements, and basic read/write settings. However, a single Cassandra container does not fully simulate a multi-node distributed cluster: it does not replace tests for replication, node failures, consistency levels across replicas, large-scale paging, or real-world performance.

## 1. When to Use CassandraContainer?

Suppose an application manages customer accounts with a Cassandra table `accounts_by_id`. A unit test mocking `AccountRepository` can verify that the service calls `save()`, but cannot catch an entity mapping with the wrong column name, a missing table, or a driver configuration selecting the wrong datacenter. Testcontainers allows tests to run through the real stack:

~~~mermaid
flowchart LR
    J["JUnit 5 / Spring Boot Test"] --> S["Service / Repository / CassandraTemplate"]
    S --> D["Spring Data Cassandra"]
    D --> C["Cassandra Java Driver"]
    C --> T["CassandraContainer (Docker)"]
    T --> K["Keyspace + CQL tables"]
~~~

| Test Type | Purpose | Real Cassandra Used? |
| --- | --- | --- |
| Unit test with mocks | Verify branching, error handling, interactions between classes | No |
| Integration test with `CassandraContainer` | Verify connections, mapping, schema, CQL, and reading/writing data | Yes, usually single-node |
| Testing on a production-like cluster | Verify replication, failover, topology, consistency, and real load | Yes, multi-node |

Examples of bugs an integration test can catch: `@PrimaryKey` annotation using the wrong column name; repository query not matching the partition key; Java data failing to convert properly to a CQL type; `INSERT` succeeding while `SELECT` fails due to a wrong table or `WHERE` clause.

## 2. Prerequisites and Version Management

Required items:

- JDK and Spring Boot compatible with the project.
- JUnit Jupiter (JUnit 5), `spring-boot-starter-test`, and `spring-boot-starter-data-cassandra`.
- Testcontainers along with its Cassandra module and JUnit Jupiter module.
- Docker Engine or a container runtime supported by Testcontainers, **accessible from the test runner process**.
- Sufficient RAM/CPU for Cassandra; starting up a database is heavier than lightweight service containers.

**Note the differences between Testcontainers branches:**

| Branch | Gradle/Maven Module | Java Import for CassandraContainer |
| --- | --- | --- |
| Testcontainers 1.x | `org.testcontainers:cassandra` | `org.testcontainers.containers.CassandraContainer` |
| Testcontainers 2.x | `org.testcontainers:testcontainers-cassandra` | `org.testcontainers.cassandra.CassandraContainer` |

The complete Java snippets below illustrate the **Testcontainers 1.x API**, fitting many Spring Boot 3.x projects using this branch. If your project is already on Testcontainers 2.x, update dependencies/imports and check constructor/API signatures for your pinned version. Do not mix 1.x and 2.x modules. Use a unified BOM or dependency management rather than specifying two different Testcontainers versions for the Cassandra module and the JUnit module.

Example Gradle Groovy DSL with Spring Boot managing dependency versions:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-cassandra'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:cassandra'
}
~~~

For projects not using a BOM to manage these dependencies, declare compatible versions across the entire Testcontainers set. If using `@ServiceConnection` in the variation below, add `org.springframework.boot:spring-boot-testcontainers`.

For stable results over time, pin the **Cassandra image version** verified with your application, such as `cassandra:4.1` in this example; in long-lived CI, consider pinning a specific patch tag or approved digest. Tags containing only major/minor versions can change contents when the publisher updates the image. Use a version matching Cassandra in production, as CQL, schema, and driver changes can cause tests to behave differently across versions.

## 3. Designing a Query-Driven Test Schema

Suppose the requirement is: retrieve an account's balance by `account_id`. The corresponding table is:

~~~sql
CREATE KEYSPACE IF NOT EXISTS shop_test
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS shop_test.accounts_by_id (
    account_id uuid PRIMARY KEY,
    balance_cents bigint
);
~~~

Here `account_id` is the **partition key**. The following query matches the table structure:

~~~sql
SELECT account_id, balance_cents
FROM shop_test.accounts_by_id
WHERE account_id = 11111111-1111-1111-1111-111111111111;
~~~

This is a minimal schema to illustrate the test, not a real payment design. Each account has a partition by ID. We do not need `ALLOW FILTERING` to read by key; `SimpleStrategy` with replication factor 1 is only suitable for a single-node environment in the example. Multi-datacenter production environments typically need an appropriate replication strategy such as `NetworkTopologyStrategy`.

Save the script above at **`src/test/resources/cassandra/schema.cql`** in a real project. Testcontainers reads the resource from the classpath to initialize the schema. Keep the test script controlled and consistent with application migrations/schema; if the production schema changes, tests must be updated or apply the same migration mechanism to avoid data contract drift.

## 4. Sample Entity and Repository

A Spring Data Cassandra entity mapping the table above:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("accounts_by_id")
public class Account {

    @PrimaryKey("account_id")
    private UUID accountId;

    @Column("balance_cents")
    private Long balanceCents;

    public Account() {
    }

    public Account(UUID accountId, Long balanceCents) {
        this.accountId = accountId;
        this.balanceCents = balanceCents;
    }

    public UUID getAccountId() {
        return accountId;
    }

    public void setAccountId(UUID accountId) {
        this.accountId = accountId;
    }

    public Long getBalanceCents() {
        return balanceCents;
    }

    public void setBalanceCents(Long balanceCents) {
        this.balanceCents = balanceCents;
    }
}
~~~

Corresponding repository:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface AccountRepository
        extends CassandraRepository<Account, UUID> {
}
~~~

Using `Long` instead of `double` for monetary amounts expressed in minor units avoids floating-point representation bugs. Real applications also need consistent balance-update rules; the test below only checks basic mapping and read/write capabilities.

## 5. Complete Integration Test with JUnit 5 and @DynamicPropertySource

The most important idea is **letting Testcontainers provide the host and mapped port at runtime**, then passing those values into Spring Boot. Do not assume every developer laptop and CI runner has Cassandra listening on `localhost:9042`.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.CassandraContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest(properties = {
    "spring.cassandra.schema-action=NONE"
})
class AccountRepositoryIT {

    @Container
    static final CassandraContainer<?> CASSANDRA =
        new CassandraContainer<>(
            DockerImageName.parse("cassandra:4.1")
        ).withInitScript("cassandra/schema.cql");

    @DynamicPropertySource
    static void cassandraProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.cassandra.contact-points", CASSANDRA::getHost);
        registry.add("spring.cassandra.port",
            () -> CASSANDRA.getMappedPort(9042));
        registry.add("spring.cassandra.local-datacenter",
            CASSANDRA::getLocalDatacenter);
        registry.add("spring.cassandra.keyspace-name",
            () -> "shop_test");
    }

    @Autowired
    AccountRepository repository;

    @Autowired
    CassandraTemplate template;

    @Test
    void saveAndReadAccountThroughRepositoryAndTemplate() {
        UUID id = UUID.randomUUID();

        try {
            repository.save(new Account(id, 12_500L));

            Account fromRepository =
                repository.findById(id).orElseThrow();

            assertThat(fromRepository.getBalanceCents())
                .isEqualTo(12_500L);

            Account fromTemplate =
                template.selectOneById(id, Account.class);

            assertThat(fromTemplate).isNotNull();
            assertThat(fromTemplate.getBalanceCents())
                .isEqualTo(12_500L);
        } finally {
            repository.deleteById(id);
        }

        assertThat(repository.existsById(id)).isFalse();
    }
}
~~~

`AccountRepositoryIT` and the entity/repository must be within Spring Boot's discovery scope, or scanning/test context must be configured appropriately. The example uses `@SpringBootTest`, which loads most of the application context; for large projects, you can use a test slice or minimal context configuration if supported by your framework/version.

### Why Configure It This Way?

- `@Testcontainers`: enables Testcontainers' JUnit Jupiter extension to manage lifecycle.
- `@Container static ...`: a single container is created once for the entire test class instead of starting Cassandra before each test method. The JUnit extension stops it after the test class completes.
- `withInitScript(...)`: executes the schema from the resource when the container initializes. If keyspace/table creation fails, the test fails before repository operations run.
- `getHost()` and `getMappedPort(9042)`: retrieves the endpoint reachable from the test JVM. The external port is typically dynamic; `9042` is the CQL port **inside** the container.
- `getLocalDatacenter()`: provides the datacenter name the driver should use for this Cassandra container.
- `spring.cassandra.keyspace-name`: specifies the keyspace defined in the script.
- `spring.cassandra.schema-action=NONE`: prevents Spring from modifying the schema during this test; the schema is created explicitly via the CQL script.
- `UUID.randomUUID()`: gives each test its own primary key to minimize data collisions. The `finally` block deletes the record even if an assertion fails, which is appropriate when the container is reused within a test class.

In Spring Boot 3.x, the properties used here have the `spring.cassandra.*` prefix. If a project uses an older Boot branch, check the corresponding prefix for that version. This differs from pure driver configuration, and property names from different Spring Boot generations should not be mixed.

### On Verifying the Test

The test confirms the entity → repository → CQL → Cassandra and CassandraTemplate → entity paths. If `account_id` is mapped to the wrong column name, the save/read operation surfaces a real error instead of just verifying a mock call. However, it **does not** yet prove that business logic for updating balances is safe under concurrent writes.

Never write a test that only asserts `applicationContext` loads successfully and treat that as proof of valid mapping. Perform a representative read/write and assert the returned data.

## 6. `@ServiceConnection` Variation with Spring Boot 3.1+

When using a Spring Boot version that supports **Testcontainers service connections**, you can use `@ServiceConnection` so Spring Boot automatically generates the required connection details from `CassandraContainer`. This simplifies declaring host, port, and driver configuration.

Example variation of container setup in the same test class:

~~~java
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.CassandraContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest(properties = {
    "spring.cassandra.keyspace-name=shop_test",
    "spring.cassandra.schema-action=NONE"
})
class AccountRepositoryServiceConnectionIT {

    @Container
    @ServiceConnection
    static final CassandraContainer<?> CASSANDRA =
        new CassandraContainer<>(
            DockerImageName.parse("cassandra:4.1")
        ).withInitScript("cassandra/schema.cql");

    // Inject repository and add @Test methods similar to the previous example.
}
~~~

This requires the `spring-boot-testcontainers` test dependency and a Spring Boot version supporting Cassandra connection details. When using this variation, you generally **do not** need to re-declare `@DynamicPropertySource` just to pass host/port/datacenter. However, `@ServiceConnection` does not automatically create business schemas or select a keyspace for the application, so the init script and `spring.cassandra.keyspace-name` are still needed as shown.

Choose **one** consistent way to supply connection details per test class to avoid confusion about configuration sources. In applications with a customized `CqlSession` configuration, verify that it actually uses the container's endpoint.

## 7. Testing Partition Key and Composite Primary Key Queries

Cassandra encourages **query-driven table design**. If business logic needs to retrieve all orders for a customer, the table can use partition key `customer_id` and clustering column `order_id`:

~~~sql
CREATE TABLE shop_test.orders_by_customer (
    customer_id uuid,
    order_id timeuuid,
    total_cents bigint,
    PRIMARY KEY ((customer_id), order_id)
) WITH CLUSTERING ORDER BY (order_id DESC);
~~~

With this schema:

~~~sql
SELECT order_id, total_cents
FROM shop_test.orders_by_customer
WHERE customer_id = ?;
~~~

Querying by `customer_id` is supported naturally. Querying all orders solely by `order_id` does **not** fit this query model without an additional table or an appropriate index mechanism. Write separate tests to verify that the repository/template emits valid CQL for the key.

A good test for a composite key should verify:

1. The entity uses `@PrimaryKeyClass`, `@PrimaryKeyColumn`, and `ordinal` values matching the schema's primary key.
2. Two orders belonging to the same customer are read accurately when querying by partition key.
3. Results follow the required clustering order when using the right query.
4. Queries do not rely on `ALLOW FILTERING` to mask a broken partition key design.
5. When columns to be read are added, entity data type conversions still match the schema.

Note: `order_id timeuuid` is suitable if you need a time-bearing identifier and want time-based ordering. A standard `UUID.randomUUID()` generates a version 4 UUID, **which cannot substitute for a version 1 timeuuid value**. In tests, generate `timeuuid` values using an appropriate API or use type `uuid` in the schema if timeuuid semantics are not required.

## 8. Test Data, Isolation, and Execution Order

When tests share a container and keyspace, avoid relying on execution order between methods. Common techniques:

| Strategy | Advantage | Caveat |
| --- | --- | --- |
| Fresh UUID per case | Simple, minimal conflict between parallel tests | Must clean up data or use short-lived containers |
| Delete rows by primary key in `finally` / `@AfterEach` | Does not affect other tests' data | Must track created keys |
| `TRUNCATE` table before/after test | Guarantees clean table for sequential tests | Easily destroys parallel tests' data; high cost |
| Dedicated container/keyspace per test group | Strong isolation | Higher time and resource overhead |
| Reuse container across multiple test classes | Reduces repeated startups | Data may linger across classes; must manage isolation |

In the main example, each test uses a unique UUID and deletes the row in `finally`. For parallel test suites and multiple table groups, a separate keyspace per suite or dedicated container per group may be more reliable than truncating everything.

**Cassandra does not support transaction rollbacks the way Spring tests on RDBMS typically rely on.** Thus, adding `@Transactional` does not automatically roll back CQL writes when a test ends. You must actively design independent test data and a cleanup strategy.

Remember also that `@Container static` is managed by JUnit **for the scope of a single test class**, while Spring caches application contexts across test classes. If a context is reused after an old container has stopped while connection details still point to the old mapped port, tests can fail mysteriously. Keep container lifecycles and context lifecycles aligned; when sharing a container across multiple classes, manage the container in a stable scope or adjust context caching deliberately.

## 9. Testing Paging, Consistency, and Limitations of a Single-Node Container

### Paging

Cassandra paginates using the driver's paging state, not like SQL pagination based on `OFFSET`. When testing, seed enough data inside an appropriate partition, configure a small page size, iterate across multiple pages, and verify **the set of read IDs, ordering, and absence of duplicate/missing rows**.

Example test plan:

- Insert 23 rows into the same partition with deterministic clustering keys.
- Read in clustering order with page size 10.
- Continue iterating using the appropriate paging mechanism for your Spring Data Cassandra / Java Driver version.
- Assert all 23 rows are received, with no duplicates, in the right order.

Avoid assuming every repository returns a `Page` with total row count and offset as in Spring Data JPA. Depending on the Spring Data Cassandra API, you may receive a `Slice` or use driver paging state. If a test concurrently writes or deletes data, page results may shift over time; for deterministic tests, keep data static during traversal.

### Consistency

In a single-node script using replication factor 1, levels like `ONE` and `LOCAL_QUORUM` do not prove multi-replica cluster behavior. Single-node integration tests confirm the driver sends statements with a valid consistency level, but do not verify:

- Read/write consistency when a replica is slow or unreachable over the network.
- Coordinator switching, failover, or routing decisions across multiple nodes.
- Partition distribution and the effects of a replication factor greater than 1.
- Latency, throughput, or load balancing of a production cluster.

Evaluating those characteristics requires a multi-node test environment configured with appropriate topology, keyspace replication, and networking; that cluster model is beyond the scope of a single `CassandraContainer`.

### Performance

Do not use the execution time of a Testcontainers test to infer production latency because Docker startup, CI runners, node counts, and storage differ from production. Separate **container startup time** from query time when measuring; to evaluate paging or hot partitions, run benchmarks with warmup, representative data volumes, and representative topology.

## 10. Common Errors

| Error / Symptom | Causes to Check | How to Handle |
| --- | --- | --- |
| Testcontainers reports Docker environment not found | Docker not running, runner lacks runtime, permissions/socket unavailable | Verify Docker from the test runner process and CI configuration |
| Cassandra startup timeout | Image needs more time, host lacks RAM/CPU, CQL init error | Check container logs, resources, and script; increase startup timeout if genuinely needed |
| `AllNodesFailedException` / connection refused | Hardcoded `localhost:9042`, wrong mapped port, container already stopped | Use `getHost()`/`getMappedPort(9042)` and inspect lifecycle |
| `NoNodeAvailableException` or node selection failure | Contact point, DNS, local datacenter mismatch | Obtain datacenter from the container and verify driver config |
| Keyspace/table does not exist | Init script did not run or file is not on test classpath | Check `src/test/resources` path, contents, and init logs |
| Mapping exception when reading data | Wrong column name, type, or primary key annotations | Cross-check entity against the actual CQL schema |
| Tests pass alone but fail as a suite | Shared data, competing `TRUNCATE`, mismatched container/context cache lifecycles | Use unique keys, key-based cleanup, align container sharing |
| Very slow tests | Unnecessarily starting a new container per test method/class | Use class-level `static @Container`, organize test suites sensibly |

If a test fails while using `withInitScript()`, read **the CQL initialization failure cause** instead of just the repository stack trace. A missing semicolon, wrong keyspace name, or invalid data type in the script can prevent the entire integration test from starting cleanly.

When diagnosing connections, identify the failure boundary: Docker startup → container ready → TCP/CQL connection → datacenter selection → keyspace/schema initialization → repository query. This order helps distinguish test environment issues from mapping or business query bugs.

## 11. CI Integration and Runtime Optimization

A CI pipeline running real Cassandra tests typically needs:

1. Docker or a container runtime supported by Testcontainers.
2. Ability to pull the Cassandra image from an allowed registry.
3. Sufficient CPU, RAM, and timeouts for Cassandra bootstrap.
4. A test task running integration tests after code and dependencies build.
5. JUnit reports and container logs collected on test failures.

Fast tests and integration tests can be separated by project convention, such as class names ending in `IT`. **The `IT` suffix alone does not guarantee Gradle/Maven will run or skip that class**; configure the appropriate test task or plugin. In Maven you can use Surefire/Failsafe per convention; in Gradle you can configure a dedicated test suite/task for integration tests.

Do not carelessly enable `withReuse(true)` in CI: a container reused across runs can retain stale data and make tests depend on prior state. Reuse can be helpful on developer machines when configured intentionally, whereas CI should prioritize repeatable, traceable environments.

To reduce runtime, optimize by grouping related cases into a test class with a static container, reusing Spring configurations sensibly, and keeping test data small. You do not need to start Cassandra to test a pure Java transformation that can be verified with a unit test.

## 12. Practice Exercises

### Exercise 1 — Identifying an Environment Error

A test using `new CassandraContainer<>("cassandra:4.1")` passes on a laptop, but CI fails with connection refused on `localhost:9042`. CI started the container successfully.

**Suggested answer:** The test is using the default host port instead of the mapped port assigned by Testcontainers. Retrieve the host from `getHost()` and port from `getMappedPort(9042)`, and pass them to Spring Boot via `@DynamicPropertySource`, or use `@ServiceConnection` if supported by your version.

### Exercise 2 — Checking Query-Driven Design

Table `orders_by_customer` has primary key `((customer_id), order_id)`. The repository passes only `order_id` in the `WHERE` clause, and then adds `ALLOW FILTERING` to make the query run.

**Suggested answer:** Revisit the query requirement and table design. Querying by `customer_id` matches the current partition key; if the business genuinely needs lookup by `order_id`, you may need another denormalized table keyed by `order_id`, updated according to the application's consistency strategy. Testcontainers helps catch unsuitable CQL, though it does not replace the designer in choosing the table model.

### Exercise 3 — Leaking Test Data

Two tests both `TRUNCATE shop_test.accounts_by_id` in `@BeforeEach` and run in parallel. One test occasionally cannot find the row it just wrote.

**Suggested answer:** One test may be wiping the other test's data. Use independent IDs, primary-key-based cleanup, or separate keyspaces/containers per group. Do not assume `@Transactional` will roll back CQL operations.

### Exercise 4 — Interpreting Consistency Results

A single-container integration test with RF=1 passes when reading with `LOCAL_QUORUM`. The development team wants to conclude from this that the system will still read accurately when one node in a 3-replica cluster fails.

**Suggested answer:** The conclusion is invalid. RF=1 on one node does not reproduce a three-replica quorum scenario. You need to test on a multi-node cluster with a replication strategy, consistency level, and fault injection reflecting the test goal.

## 13. Checklist Before Trusting Integration Tests

- [ ] Testcontainers, Cassandra image, Spring Boot, and Java Driver versions are compatible; dependencies/imports are consistent.
- [ ] Docker and resources are sufficient for Cassandra startup in both local and CI environments.
- [ ] Only host/port supplied by the container are used; published ports are never hardcoded.
- [ ] Local datacenter, keyspace, and schema configuration match the running Cassandra instance.
- [ ] CQL schema is initialized in a controlled manner and represents the application schema.
- [ ] Tests actually write, read, and assert data using a repository or `CassandraTemplate`.
- [ ] Tests have independent data, clear cleanup, and no order dependencies.
- [ ] Queries use proper partition keys; paging and consistency are interpreted within single-node limits.
- [ ] Spring context and `CassandraContainer` lifecycles do not cause stale connections across test classes.
- [ ] CI collects sufficient logs when container startup or CQL initialization fails.

**Key takeaway:** the value of `CassandraContainer` is bringing real Cassandra into the Spring Data Cassandra test loop in a repeatable way. Start with a query-driven schema, let Testcontainers provide the endpoint at runtime, execute repository/template operations with assertions, and clean up test data. When you need to prove fault tolerance or distributed consistency, move to an appropriate multi-node test environment.
