# Providing Dynamic Connection Configuration and Waiting for Node Readiness

**Chapter: Testing — Spring Data Cassandra**

When integration testing a **Spring Data Cassandra** application, the first hurdle is often not `save()` or `findById()`, but **connecting to the exact Cassandra instance running in the test environment**. With Testcontainers, CQL port 9042 inside the container is mapped to a random port on the test host. At the same time, Cassandra needs time to start gossip, storage, native transport, and prepare its schema before accepting queries.

Therefore, a reliable test needs to solve **two separate tasks**:

1. **Supply dynamic connection configuration** to Spring before creating `CqlSession`, `CassandraTemplate`, and repositories.
2. **Wait until Cassandra is genuinely ready** to the level required by the test, rather than only checking that the container process is running or the TCP port is open.

The techniques in this lesson apply to testing entity mapping, `CassandraRepository`, `CassandraTemplate`, and CQL queries. They also establish a foundation for testing partition keys, paging, and consistency without relying on fixed ports on a developer's machine.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why `localhost:9042` is not a reliable endpoint when Testcontainers maps ports dynamically.
- Use `@DynamicPropertySource` and `DynamicPropertyRegistry` to pass host, port, local datacenter, and keyspace into Spring Boot before connection creation.
- Distinguish between **container running**, **TCP listening**, **driver successfully creating a session**, and **CQL/query/schema ready**.
- Use `CassandraContainer` alongside a bounded-timeout CQL probe to avoid startup race conditions.
- Prepare keyspaces/schemas, run repeatable repository and template tests, and diagnose common CI failures.
- Understand the limitations of single-node Cassandra tests when evaluating consistency, replication, paging, and performance.

## 2. Why Must Cassandra Configuration Be Determined at Test Runtime?

In Docker, `9042` is typically the **native CQL port inside the container**. Testcontainers can expose a real endpoint to the JVM such as:

~~~text
Container: 172.x.x.x:9042
Test JVM:  127.0.0.1:32781
~~~

The number `32781` is only an example; each run, different machine, or CI runner may receive a different port. On remote Docker hosts, `getHost()` may even return an address other than `localhost`. Consequently, the following configuration easily causes test failures:

~~~yaml
# Example to avoid when Cassandra is started by Testcontainers
spring:
  cassandra:
    contact-points: localhost
    port: 9042
~~~

Instead, obtain the host and **mapped port** from the running container itself, and register them into the Spring environment.

| Spring Boot 3.x Property | Test Value | Why It Matters |
|---|---|---|
| `spring.cassandra.contact-points` | `cassandra.getHost()` | Address the JVM can use to connect to the container |
| `spring.cassandra.port` | `cassandra.getMappedPort(9042)` | Actual mapped port, not the hardcoded 9042 default |
| `spring.cassandra.local-datacenter` | DC configured in Cassandra, e.g., `datacenter1` | Java Driver 4.x requires the local DC when selecting nodes |
| `spring.cassandra.keyspace-name` | Pre-created test keyspace | Repositories/templates need a valid keyspace |
| `spring.cassandra.schema-action` | e.g., `CREATE_IF_NOT_EXISTS` in tests | Allows Spring Data to create mapped tables if missing |

In Spring Boot 2.x, Cassandra settings sit under the `spring.data.cassandra.*` prefix. This lesson uses **Spring Boot 3.x / Spring Data Cassandra with Java Driver 4.x**. When applying this to a specific project, verify the property prefix and APIs for your declared version.

### 2.1. Desired Initialization Sequence

~~~mermaid
flowchart TD
    A["JUnit starts initializing test class"] --> B["Testcontainers starts Cassandra"]
    B --> C{"Is CQL queryable?"}
    C -->|"No"| D["Retry probe within bounded timeout"]
    D --> C
    C -->|"Yes"| E["Create test keyspace (if missing)"]
    E --> F["@DynamicPropertySource supplies host, mapped port, DC, keyspace"]
    F --> G["Spring TestContext creates CqlSession, CassandraTemplate, repository"]
    G --> H["Spring Data creates/verifies test schema"]
    H --> I["JUnit runs read/write tests and assertions"]
    C -->|"Timed out"| J["Fail clearly with startup cause"]
~~~

The key point is that **Spring must receive the configuration values before building the connection factory/session**. Changing `application.yml` after the Spring context is already running does not automatically switch an existing session to a new port.

### 2.2. How Does `@DynamicPropertySource` Work?

`@DynamicPropertySource` is a Spring TestContext facility. A `static` method receives a `DynamicPropertyRegistry` and registers suppliers that provide property values:

~~~java
@DynamicPropertySource
static void registerProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.cassandra.contact-points", cassandra::getHost);
    registry.add("spring.cassandra.port", () -> cassandra.getMappedPort(9042));
    registry.add("spring.cassandra.local-datacenter", () -> "datacenter1");
    registry.add("spring.cassandra.keyspace-name", () -> "integration_test");
}
~~~

In this example, `cassandra` is a `CassandraContainer<?>` that has already started. Suppliers are evaluated by Spring when resolving properties; **suppliers do not replace `container.start()`**. If Spring resolves the properties before the container starts, `getMappedPort(9042)` has no valid endpoint.

Properties registered through `@DynamicPropertySource` have high precedence in the test environment, which is convenient for overriding `application.yml` or profile settings. There is no need to write random Docker ports into Git-tracked files.

## 3. When Is a "Node Ready"?

Readiness state should match **what the test is about to do**:

| Observed Milestone | What Is Known | What Is **Not** Yet Guaranteed |
|---|---|---|
| Docker reports container `running` | Main process has started | Cassandra has opened CQL |
| TCP port accepts connections | A listener is accepting connections | Driver can handshake and execute queries |
| `CqlSession` initializes cleanly | Driver can communicate and discover the node | Keyspace/tables needed by the test already exist |
| `SELECT ... FROM system.local` returns a row | Native CQL can process basic queries | Schema, RF, or test seed data is ready |
| Keyspace/tables created and check query succeeds | Test can begin operating on the required schema | Multi-node cluster has completed all syncing/repair |

`CassandraContainer` provides the Testcontainers module's default startup wait mechanism. Use this specialized mechanism first. For tests that need assurance that **CQL is responding and the keyspace exists before Spring starts**, adding a CQL probe is reasonable.

Do not use a fixed `Thread.sleep(30_000)` and assume readiness. Developer laptops might boot in 5 seconds, while a slow CI runner might need over 30 seconds. A better practice is **probing the actual condition** with a maximum deadline and surfacing the root error if it fails.

## 4. Preparing Dependencies for Integration Tests

A Spring Boot project using Spring Data Cassandra usually has `spring-boot-starter-data-cassandra` as its main dependency. For testing, you need `spring-boot-starter-test` and Testcontainers' Cassandra module.

Example **Maven with Testcontainers 1.x** (versions should be managed by a BOM compatible with Spring Boot):

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-cassandra</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>cassandra</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

With Gradle, the corresponding dependencies can be:

~~~groovy
implementation 'org.springframework.boot:spring-boot-starter-data-cassandra'
testImplementation 'org.springframework.boot:spring-boot-starter-test'
testImplementation 'org.testcontainers:cassandra'
~~~

The sample code below uses the `org.testcontainers.containers.CassandraContainer` package from **Testcontainers 1.x**. Newer Testcontainers versions may change artifact coordinates or packages; consult documentation for your exact version when upgrading. The machine/runner executing tests must have a compatible Docker environment so Testcontainers can create containers.

## 5. Complete Example: Repository, Template, and Dynamically Started Cassandra

Suppose we need to test saving profiles by `profile_id`. The Cassandra table is designed around lookup by partition key:

~~~sql
CREATE TABLE profiles_by_id (
    profile_id uuid PRIMARY KEY,
    display_name text
);
~~~

Corresponding entity (for example, in package `example.cassandra`):

~~~java
package example.cassandra;

import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("profiles_by_id")
public class Profile {
    @PrimaryKey("profile_id")
    private UUID id;

    @Column("display_name")
    private String displayName;

    protected Profile() {
        // Spring Data uses the default constructor to read the entity.
    }

    public Profile(UUID id, String displayName) {
        this.id = id;
        this.displayName = displayName;
    }

    public UUID getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }
}
~~~

Repository:

~~~java
package example.cassandra;

import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface ProfileRepository extends CassandraRepository<Profile, UUID> {
}
~~~

### 5.1. Test Class That Starts the Container and Registers Dynamic Properties

The following example uses `@DataCassandraTest` to load the Cassandra configuration, repository, and template; the test must reside in a package structure where Spring Boot detects the application configuration and repository.

~~~java
package example.cassandra;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import com.datastax.oss.driver.api.core.CqlSession;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.cassandra.DataCassandraTest;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.CassandraContainer;
import org.testcontainers.utility.DockerImageName;

@DataCassandraTest
class ProfileRepositoryIntegrationTest {

    private static final String LOCAL_DC = "datacenter1";
    private static final String KEYSPACE = "integration_test";

    private static final CassandraContainer<?> CASSANDRA =
            new CassandraContainer<>(DockerImageName.parse("cassandra:4.1"))
                    .withStartupTimeout(Duration.ofMinutes(5));

    static {
        // 1. Start before Spring reads @DynamicPropertySource suppliers.
        CASSANDRA.start();

        // 2. Wait for CQL to respond, then prepare keyspace for Spring Data.
        awaitCqlReadyAndCreateKeyspace();
    }

    @DynamicPropertySource
    static void cassandraProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.cassandra.contact-points", CASSANDRA::getHost);
        registry.add("spring.cassandra.port", () -> CASSANDRA.getMappedPort(9042));
        registry.add("spring.cassandra.local-datacenter", () -> LOCAL_DC);
        registry.add("spring.cassandra.keyspace-name", () -> KEYSPACE);

        // Test-only: let Spring Data create mapped tables if they do not exist.
        registry.add("spring.cassandra.schema-action", () -> "CREATE_IF_NOT_EXISTS");
    }

    @Autowired
    private ProfileRepository repository;

    @Autowired
    private CassandraTemplate template;

    @Test
    void savesThroughRepositoryAndReadsThroughTemplate() {
        UUID id = UUID.randomUUID();
        repository.save(new Profile(id, "Lan"));

        Profile fromRepository = repository.findById(id).orElseThrow();
        assertThat(fromRepository.getDisplayName()).isEqualTo("Lan");

        Profile fromTemplate = template.selectOneById(id, Profile.class);
        assertThat(fromTemplate).isNotNull();
        assertThat(fromTemplate.getDisplayName()).isEqualTo("Lan");
    }

    private static void awaitCqlReadyAndCreateKeyspace() {
        long deadline = System.nanoTime() + Duration.ofMinutes(2).toNanos();
        RuntimeException lastFailure = null;

        while (System.nanoTime() < deadline) {
            try (CqlSession probe = CqlSession.builder()
                    .addContactPoint(CASSANDRA.getContactPoint())
                    .withLocalDatacenter(LOCAL_DC)
                    .build()) {

                // Verify with real CQL, not just TCP port state.
                if (probe.execute("SELECT release_version FROM system.local").one() == null) {
                    throw new IllegalStateException("system.local returned no row");
                }

                // Single-node keyspace for testing; do not use RF=1 as a production template.
                probe.execute(
                        "CREATE KEYSPACE IF NOT EXISTS integration_test "
                                + "WITH replication = {"
                                + "'class': 'SimpleStrategy', "
                                + "'replication_factor': 1}");
                return;
            } catch (RuntimeException ex) {
                lastFailure = ex;
                try {
                    // Pause between probes, not an assumption
                    // that Cassandra is guaranteed ready after two seconds.
                    TimeUnit.SECONDS.sleep(2);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(
                            "Interrupted while waiting for Cassandra", interrupted);
                }
            }
        }

        throw new IllegalStateException(
                "Cassandra CQL not ready / keyspace not created in time", lastFailure);
    }
}
~~~

**Noteworthy points explained:**

1. `CASSANDRA.start()` is called in the static initializer, so before Spring resolves suppliers and creates `CqlSession`, the container is already running to provide its host and mapped port.
2. `getHost()` and `getMappedPort(9042)` build the endpoint from **the test JVM's perspective**. Do not use Docker's internal IP or assume the host port is 9042.
3. `getContactPoint()` supplies the endpoint for the probing `CqlSession`; `withLocalDatacenter(LOCAL_DC)` must match the actual DC. The default Cassandra container image uses `datacenter1`; if you configure another image, update both places.
4. Only after querying `system.local` succeeds does the code create keyspace `integration_test`. This avoids Spring creating a session against a nonexistent keyspace.
5. `CREATE_IF_NOT_EXISTS` lets Spring Data create tables from entity mappings. This schema behavior is strictly for test environments; production systems typically manage schemas via migrations/dedicated deployment workflows.
6. The test asserts that data written via the repository can be read back via `CassandraTemplate` — meaning both abstractions share the exact same Cassandra configuration.

### 5.2. Why Must the Keyspace Be Created Before the Spring Context?

If `spring.cassandra.keyspace-name=integration_test` is configured before the keyspace exists, the driver or Spring bean initialization can fail with errors like `Keyspace integration_test does not exist`. At that point, table-creating `schema-action` **cannot rescue** a connection requesting a missing keyspace.

In the main example, the test creates the keyspace **via a session that does not select a keyspace first**, and only then lets Spring build a session targeting that keyspace. Valid alternatives include:

- Executing a CQL keyspace initialization script via Testcontainers Cassandra's init script mechanism.
- Preparing the keyspace via fixtures/migrations with a deterministic startup order before Spring creates its session.
- For tests targeting a pre-existing Cassandra on CI, running an idempotent provisioning step and awaiting keyspace/schema confirmation before building the ApplicationContext.

Avoid letting two components initialize concurrently and hoping by "luck" one finishes creating the keyspace before the other connects.

## 6. Alternative: JUnit Lifecycle and Init Script

If you want Testcontainers to manage start/stop per test class, use `@Testcontainers` and `@Container` (requires adding `org.testcontainers:junit-jupiter` with Testcontainers 1.x). With this approach, **prepare the keyspace using the container's init script** so you do not have to manually open a CQL session in a static initializer.

~~~java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.autoconfigure.data.cassandra.DataCassandraTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.CassandraContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@DataCassandraTest
class CassandraWithInitScriptTest {

    @Container
    static final CassandraContainer<?> CASSANDRA =
            new CassandraContainer<>(DockerImageName.parse("cassandra:4.1"))
                    .withStartupTimeout(Duration.ofMinutes(5))
                    .withInitScript("cassandra/init-test.cql");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.cassandra.contact-points", CASSANDRA::getHost);
        registry.add("spring.cassandra.port", () -> CASSANDRA.getMappedPort(9042));
        registry.add("spring.cassandra.local-datacenter", () -> "datacenter1");
        registry.add("spring.cassandra.keyspace-name", () -> "integration_test");
        registry.add("spring.cassandra.schema-action", () -> "CREATE_IF_NOT_EXISTS");
    }

    @Test
    void contextCanConnect() {
        // Repository/template assertions are written like the previous example.
    }
}
~~~

Contents of `src/test/resources/cassandra/init-test.cql`:

~~~sql
CREATE KEYSPACE IF NOT EXISTS integration_test
WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};
~~~

The two examples describe **two independent options**, rather than combining both keyspace-initialization mechanisms in the same test. The first sample illustrates checking readiness directly with CQL; this second one is more convenient when you maintain controlled schema scripts in test resources. Either way, a smoke-test query remains helpful if your test's requirements exceed Testcontainers' default readiness check.

**Lifecycle caveat:** With a static `@Container`, the JUnit extension starts/stops the container per test class. Spring **caches ApplicationContexts** across test classes. If two classes share identical configuration properties but use containers on different ports, a reused context can point at a stopped endpoint. Either share one stable container across tests reusing the context, or intentionally refresh the context, e.g., with `@DirtiesContext` on the appropriate class. Do not enable global container reuse without understanding data isolation requirements between tests.

## 7. Accurate Readiness Checks: From TCP to CQL

### 7.1. Why Can Wait-for-Port Report "Done" Too Early?

A health check that merely opens a socket to 9042 proves only that a process is accepting TCP connections. Cassandra may still be initializing internal subsystems, stabilizing schema, or not yet ready to serve queries. Executing `SELECT release_version FROM system.local` via the Java Driver tests far more layers: connection, protocol handshake, session setup, and CQL execution.

With a **multi-node cluster**, one coordinator answering a query does not mean all replicas are up, schema is converged, or newly written data is sufficiently replicated. For consistency or failover tests, probe the exact condition the test requires instead of using one node's `system.local` result as a proxy for the entire cluster.

### 7.2. Wait Deadlines and Error Handling

A well-designed probing pattern has these characteristics:

| Component | Recommendation | Meaning |
|---|---|---|
| Condition | Real CQL query returns a result; verify keyspace/tables too if needed | Checks actual usability |
| Deadline | e.g., 2 minutes after container start | Prevents CI from hanging indefinitely |
| Poll interval | e.g., 2 seconds | Avoids hammering the node while it boots |
| Error handling | Preserve the last exception as `cause` on timeout | Distinguishes connection, auth, local DC, and schema errors |
| Interrupt | Restore interrupt flag and fail | Allows the test runner to stop work cleanly |
| Failure | Fail test setup explicitly | Prevents infrastructure errors from masquerading as business test failures |

Never wrap an entire test in `catch (Exception e)` and swallow it or let the test pass. A non-functional Cassandra environment must be reported as a **setup/infrastructure failure**, never presented as "the repository works."

### 7.3. Tuning Deadlines for CI

`withStartupTimeout(Duration.ofMinutes(5))` in the example caps container startup wait time; the CQL probe loop sets an additional bounded timeout for the subsequent phase. Both thresholds are **upper limits**, not fixed delays every test must wait through. Execution proceeds immediately once the condition succeeds.

If Cassandra boots very slowly on shared runners, measure actual bootstrap duration, CPU/memory pressure, and container logs before increasing timeouts. Do not tweak deadlines merely to mask broken images, Docker daemon trouble, or resource starvation.

## 8. Testing Across Spring Data Cassandra Components

Dynamic connection details must flow through all Spring Data components. When Spring builds them from the same configuration, they all point to the test Cassandra instance:

~~~mermaid
flowchart LR
    P["@DynamicPropertySource"] --> S["CqlSession / SessionFactory"]
    S --> R["CassandraRepository"]
    S --> T["CassandraTemplate"]
    S --> Q["CQL operations"]
    R --> K["Test keyspace"]
    T --> K
    Q --> K
~~~

### 8.1. Entity Mapping and Partition Keys

The `@PrimaryKey("profile_id")` field in the example corresponds to the table's single partition key. Tests should verify round-trip behavior: write via repository, read back via repository or template, and compare values. If an entity changes `@Column` or field naming, running a test on real Cassandra reveals mapping-vs-schema mismatches much more clearly than mocking a repository.

For tables with composite partition keys or clustering keys, craft fixtures reflecting the exact keys and queries the application runs. Never use test data that happens to sit in a tiny partition to conclude the model will scale in production.

### 8.2. Paging

For instance, when testing pagination flows, insert enough rows to force the driver to read multiple pages. `fetchSize`/page size settings must align with the test, then verify no rows are dropped or duplicated across pages. Distinguish **driver paging state** from API-level page numbers; a multi-page query does not behave like `LIMIT/OFFSET` pagination in relational databases.

Node readiness at the start of a test only guarantees initial connectivity. When measuring paging query latency, you must also control partition counts, clustering order, tombstones, payload sizes, and round-trip counts. Single-node Testcontainers is not a representative p95/p99 benchmark for production.

### 8.3. Consistency and Replication

The demo keyspace uses `SimpleStrategy` with replication factor 1 for fast single-node setup. This is a **functional test setup**, not a comprehensive distributed consistency test. With RF=1, scenarios like `LOCAL_QUORUM` across multiple replicas, node failures, replica lag, or read repair require a multi-node cluster and matching keyspace/CL design.

Do not rely on `repository.save()` succeeding on a single-node cluster to conclude that the same operation will succeed when production demands higher consistency levels or replicas spread across multiple DCs.

### 8.4. Reactive and Custom Templates

If the application uses `ReactiveCassandraRepository` or `ReactiveCassandraTemplate`, those components need the same dynamic endpoint. The main differences lie in when queries are subscribed/triggered and how errors are observed in `Mono`/`Flux`. When testing reactive code, subscribe and assert properly using suitable test utilities instead of calling publisher-returning methods without triggering execution.

If the application instantiates a custom `CqlSession` bean via its own configuration, verify that the bean actually reads the dynamic properties. A bean hardcoding `localhost:9042` can bypass `@DynamicPropertySource` completely even when the annotation is properly registered.

## 9. Diagnosing Connection and Startup Errors

| Symptom | Common Causes | Verification and Fix |
|---|---|---|
| `IllegalStateException` when calling `getMappedPort` | Container has not started yet | Check lifecycle order; start container before suppliers are evaluated |
| Driver cannot find node / `AllNodesFailedException` | Wrong host/port, Docker networking, node not ready | Log `getHost()` and mapped port, inspect per-node errors and Cassandra logs |
| `NoNodeAvailableException` | Driver has no eligible/ready node | Check endpoint, local DC, connectivity, and node state |
| Invalid "Local datacenter ..." | DC value does not match real node | Check `system.local`/image config, pass exact `spring.cassandra.local-datacenter` |
| "Keyspace does not exist" | Spring session initializes before keyspace is created | Create keyspace before Spring context starts; enabling table creation alone is not enough |
| "Unconfigured table" | `SchemaAction` did not run, entity not scanned, or migration not applied | Check keyspace, entity mapping, schema-action, and setup order |
| Tests pass locally but fail in CI | Missing Docker, weak resources, endpoint differs from `localhost` | Inspect runner, image pull, container logs, mapped host/port, and timeouts |
| First test passes, later test fails to connect | Cached context points to stopped container | Align context/container lifecycles or use `@DirtiesContext` |
| Unusually slow tests | Resource-heavy Cassandra boot or starting a new container per method | Share container at an appropriate scope, shrink fixtures, measure boot time |
| Login/TLS failure | Test cluster and client config use mismatched security modes | Register matching credentials/SSL; never print secrets in logs |

### 9.1. Do Not Diagnose Only from Top-Level Exceptions

When the driver throws `AllNodesFailedException`, per-node errors may be inside `getAllErrors()` (depending on Java Driver version). A node refusing connections, a node timing out, or the driver picking the wrong datacenter each have different fixes. You can log error types, node identifiers, test class names, and trace IDs; avoid logging passwords or personal data from fixtures.

### 9.2. Readiness Errors Differ from Business Assertion Failures

Quick classification:

- **Container fails to start / fails CQL probe:** test environment is not ready. Check Docker, startup logs, host/port, datacenter, and resources.
- **CQL probe succeeds but Spring context fails:** check keyspace, mapping, bean config, schema-action, or Spring Boot configuration.
- **Spring context succeeds but assertions fail:** check repository queries, entity mapping, fixture data, consistency, and business logic.

This separation avoids debugging repository logic when the real root cause is a changed Docker port.

## 10. Best Practices for Stable Test Suites

### 10.1. Data Isolation and Cleanup

Generate random IDs for test data; delete records created by the test when sharing a keyspace, or design fixtures independent of execution order. Avoid relying on state left by previous tests. If tests run in parallel, design test keyspaces/partitions so concurrent threads do not overwrite one another.

For tests requiring production-like schema initialization, apply **the same migration/schema contract**. `CREATE_IF_NOT_EXISTS` is convenient for simple examples, but does not verify that production migrations contain every index, UDT, column, and table the application needs.

### 10.2. Choosing the Right Test Scope

| Test Type | Infrastructure | What to Verify |
|---|---|---|
| Unit test | Mock repositories, no Cassandra needed | Business rules, mapping errors to API responses |
| Slice test `@DataCassandraTest` | Testcontainers Cassandra | Entity/repository/template, basic CQL, mapping |
| Integration test `@SpringBootTest` | Cassandra and strictly necessary components | Full service/config/event flow, Spring wiring |
| Cluster/failure test | Multi-node/multi-DC Cassandra, controlled network/node faults | Consistency, retries, failover, replication |
| Performance test | Representative dataset and topology | Partition hotspots, paging latency, throughput, p95/p99 |

You do not need a multi-node cluster for every CRUD test. Conversely, never use results from a single-node test to make claims about distributed system behavior.

### 10.3. Test-Specific Configuration

A few important rules:

- Dynamic properties must come from **the exact Cassandra instance** started by the test.
- Never hardcode random hosts/ports into `application.yml` or source code.
- DC, keyspace, credentials, and SSL values must match between node and driver.
- Container readiness must have a **finite timeout** and preserve the final failure cause.
- DDL creating keyspaces/tables must be deterministically ordered before query assertions.
- Test context caching and container lifecycles must be compatible; reuse a context only while its endpoint remains alive.
- Add bounded retries only for the **infrastructure readiness phase**; never blindly retry failed assertions or invalid CQL errors.

## 11. Self-Check Scenarios

**Scenario A.** Testcontainers Cassandra reports `getMappedPort(9042) = 32817`, yet `application-test.yml` still sets `port: 9042`. The test fails to connect. What needs fixing?

**Hint:** Register `spring.cassandra.port` via `@DynamicPropertySource` using the container's mapped port; obtain the host via `getHost()` instead of always assuming `localhost`.

**Scenario B.** Docker reports the container `running` and port 9042 is open; `@DataCassandraTest` still fails with "Keyspace integration_test does not exist". Is this a Java Driver bug?

**Hint:** Not necessarily. Native CQL may already be working, while the test keyspace has not been created yet. Prepare the keyspace before Spring initializes the session that uses it.

**Scenario C.** A static `@Container` stops after the first test class, while Spring reuses the ApplicationContext for the second class. The second class hits connection errors. What is an appropriate fix?

**Hint:** Ensure the container stays alive across the entire cached context lifetime, or isolate/mark the context dirty so Spring builds a fresh context pointing to an active endpoint.

**Scenario D.** A repository test passes with single-node Cassandra, RF=1. Can this be taken as proof that `LOCAL_QUORUM` will work properly when a production replica goes down?

**Hint:** No. That test only verifies basic access functionality; you need a multi-replica cluster scenario with appropriately configured RF, DC, and consistency.

**Scenario E.** A CI pipeline is sometimes fast and sometimes slow. Should we replace the CQL probe loop with `Thread.sleep(120000)` to "be sure" Cassandra has finished starting?

**Hint:** No. Keep conditional probing with a deadline and an interval between attempts; if it times out, report the technical root cause for investigation.

## 12. Summary

In **Spring Data Cassandra**, reliable integration testing begins with connecting to the right Cassandra instance and waiting until the node is ready enough to serve queries. `@DynamicPropertySource` solves **dynamic connection configuration**, while `CassandraContainer` and CQL probing solve **startup ordering and readiness**. The two mechanisms complement each other.

Once connectivity is stable, prepare the keyspace/schema before using `CassandraRepository`, `CassandraTemplate`, or CQL. Tests should separate infrastructure errors from business assertions, keep context/container lifecycles consistent, and remember that single-node tests verify only part of distributed Cassandra behavior.

## References

- [Spring Framework — Dynamic Property Sources in TestContext](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html)
- [Testcontainers Java — Cassandra module](https://java.testcontainers.org/modules/databases/cassandra/)
- [Spring Boot — Testcontainers support](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Apache Cassandra — CQL](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/index.html)
