# Running in Parallel with Independent Ports, Files, and Test Resources

When running contract tests on a personal machine, a single test can often claim a default port, write files into a fixed directory, share a database, or start a single stub server. That appears fine when running one test at a time. Yet once JUnit runs tests concurrently, Maven/Gradle launches multiple JVMs, or CI runs multiple jobs simultaneously, tests begin competing for resources.

One provider verification may accidentally send requests to another test's server. Two tests may overwrite the same Pact file or fixture file. One test wipes database tables while another is verifying an interaction. A Kafka consumer test may consume another test's message by sharing a topic and consumer group. The result is intermittent failures: passing solo, failing in parallel, and occasionally passing again on retry.

In Java/Spring contract testing, test independence matters because every Pact interaction or Spring Cloud Contract verifier test expects a predictable provider state. **Parallel execution is safe only when each test owns clear boundaries over its ports, files, data, and mutable resources.**

This lesson shows how to design parallel tests with dynamic ports, dedicated temporary directories, independent database namespaces, dedicated containers and messaging resources; how to manage shared resources intentionally; and how to diagnose race conditions across JUnit, Pact JVM, Spring Cloud Contract, and CI/CD.

## 1. Why Do Tests Pass Alone Yet Fail in Parallel?

A contract test typically executes several steps:

1. Boot the Spring application or test context.
2. Create provider states and fixtures.
3. Start HTTP stubs, message brokers, or fake dependencies.
4. Send requests/messages per the contract.
5. Compare actual results against expectations.
6. Clean up data, stop servers, and delete temporary files.

If every step uses dedicated resources, tests can run concurrently. If they share mutable resources, outcomes depend on execution order.

Example of two tests sharing port **8089**:

```text
Test A: start provider -> bind localhost:8089
Test B: start provider -> bind localhost:8089
```

Test A starts cleanly while Test B fails with **Address already in use**. A subtler failure: Test B skips starting a server and sends requests to **localhost:8089**, accidentally hitting Test A's provider. Test B may pass or fail depending on Test A's fixtures.

Similarly, two tests writing **target/test-output/response.json** can read each other's output. One test deletes the file upon completion while the other is still reading it. With a database, Test A calls **deleteAll()** right as Test B is verifying a Pact interaction.

### Resource Categories Prone to Contention

| Resource | Common Contention Pattern | Symptom |
|---|---|---|
| TCP port | Two servers bind the same port | Address already in use, hitting wrong server |
| File/path | Multiple tests write the same filename | Overwritten contents, missing files |
| Database/schema | Shared data or full-table cleanup | Order-dependent tests, disappearing records |
| HTTP stub | Shared mappings and request journal | Cross-talk in responses or verification counts |
| Message topic/queue | Shared topic and consumer group | Consuming wrong messages, shared offsets |
| Container | Multiple tests mutating one container | State leakage across tests |
| JVM global state | Mutating system properties/static singletons | Other tests observe wrong configuration |
| Pact output | Multiple builds publish same version/path | Overwritten Pacts or ambiguous result provenance |
| Spring context | Singleton beans holding mutable state | Fixtures or caches leak between tests |

A test passing in isolation only proves it works without competitors. It does not prove its resources are isolated.

## 2. Identify Parallelism Scope Before Designing

"Running in parallel" happens at several layers:

- **Within one test class:** JUnit executes methods concurrently.
- **Across test classes:** multiple classes share Spring contexts, databases, or stubs.
- **Across JVMs:** Maven Surefire/Gradle spawns multiple processes.
- **Across modules:** multiple modules build concurrently.
- **Across CI jobs:** multiple pipelines or matrix jobs share external services.
- **Between developers and CI:** both connect to a shared test environment.

```mermaid
flowchart TD
    A["CI pipeline"]
    B["Job / matrix"]
    C["Build process"]
    D["JVM fork"]
    E["JUnit test class"]
    F["Test method"]
    A --> B --> C --> D --> E --> F
    F --> R["Port / file / DB / broker / stub"]
```

Isolating one layer does not automatically isolate other layers. For instance, JUnit may instantiate a new test class per method while two JVM forks still write to the same fixed file path. A dedicated Testcontainers container per class may still share a database name or topic name inside a broker.

Before enabling parallel execution, answer:

- Which layers execute concurrently?
- Which resources are shared across tests?
- Which resources are created fresh per method, class, JVM, or CI job?
- Who owns cleanup?
- If a test is killed mid-run, will leftover resources affect the next run?

## 3. Use Dynamic Ports Instead of Fixed Ports

### 3.1. Spring Boot Random Port

For provider tests needing a real HTTP server, use the random-port web environment:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class CatalogProviderContractTest {

    @LocalServerPort
    int port;

    @Test
    void providerEndpointIsReachable() {
        URI uri = URI.create(
            "http://localhost:" + port + "/api/products/KB-42"
        );

        // Send request to URI using the Spring Boot-assigned port.
    }
}
```

Spring Boot starts the server on an available port and injects the actual port via **@LocalServerPort**. Tests never assume port 8080 or 8089.

With Pact JVM provider verification, set the target from the assigned port:

```java
@BeforeEach
void configureTarget(PactVerificationContext context) {
    context.setTarget(new HttpTestTarget("localhost", port));
}
```

Class names and package imports depend on your Pact JVM version. The key idea is that the verifier target takes the port from the running server in the **same test context**, never from a shared constant.

### 3.2. Never Pick Ports by Probing and Closing a Socket

A common anti-pattern:

```java
int port = findFreePort(); // open socket on port 0 then close it
startServer(port);
```

Between closing the probe socket and the real server binding that port, another process can claim it. This is a classic time-of-check/time-of-use race condition.

Instead, let the server itself bind port 0 or use framework-provided random port support. The server holds the socket upon binding, leaving no window between check and use.

If a stub library does not support port 0 directly, use its dynamic-port startup API and query the actual port after binding.

### 3.3. Stub Servers Need Dedicated Ports Too

When tests start WireMock or another HTTP stub server, configure a dynamic port and read the actual port from the instance:

```java
WireMockServer wireMock = new WireMockServer(
    WireMockConfiguration.options().dynamicPort()
);

wireMock.start();
int stubPort = wireMock.port();
```

Then pass **stubPort** into the HTTP client configuration or Spring test properties. Do not let every test share **localhost:8089** simply because it is a common local default.

### 3.4. Dynamic Ports Do Not Solve Everything

Dynamic ports only prevent bind conflicts. Tests must still:

- Pass the exact port to clients/verifiers.
- Stop servers after tests.
- Avoid storing ports in shared static mutable variables.
- Avoid hard-coding URLs inside singleton beans.
- Prevent other tests from calling a stopped server's port.

If a server starts once per class, ensure all tests in that class sharing the server can execute concurrently without overwriting each other's state.

## 4. Injecting Dynamic Ports into Spring Configuration

A Spring application may call an external stub or dependency. When the stub runs on a random port, register its URL into the environment before dependent beans are created.

With Testcontainers, **@DynamicPropertySource** is a standard approach:

```java
@Testcontainers
@SpringBootTest
class OrderClientContractTest {

    @Container
    static final GenericContainer<?> catalogStub =
        new GenericContainer<>("wiremock/wiremock:3.9.1")
            .withExposedPorts(8080);

    @DynamicPropertySource
    static void registerProperties(
            DynamicPropertyRegistry registry) {
        registry.add(
            "catalog.base-url",
            () -> "http://" + catalogStub.getHost()
                + ":" + catalogStub.getMappedPort(8080)
        );
    }
}
```

This assumes the stub image listens on port 8080 inside the container. Testcontainers maps the container port to a dynamic host port; **getMappedPort** returns the real host port.

Important notes:

- Use the host and mapped port supplied by Testcontainers; never assume the container port equals the host port.
- Register properties before Spring instantiates client beans.
- Container lifecycle must span all tests using it.
- If multiple tests need different stub states, each test must reset mappings/journals or run its own instance.
- If test classes run in parallel and mutate the same stub server, dynamic ports do not stop them from overwriting mappings.

For a Spring-booted server, use **@LocalServerPort**. For container dependencies, use host and mapped port. Both avoid hard-coded port constants in tests.

## 5. Scoping Server Lifecycles per Test, Class, or Suite

You do not always need to boot a new server for every method. Starting Spring contexts or containers is expensive. Still, sharing a server requires explicit state boundaries.

| Scope | Benefits | Risks |
|---|---|---|
| Per test method | Strong isolation | Slow startup |
| Per test class | Reuses server across class | State must reset between methods |
| Per JVM/suite | High speed | Easy state leakage, harder cleanup |
| Per CI job | Shared within job, isolated across jobs if resources are separate | Requires dedicated namespaces/containers |

A practical rule of thumb:

- Use per-class servers when configuration is immutable and each test isolates or safely resets its mappings/state.
- Use per-method servers when tests alter global mappings or lifecycles cannot reset reliably.
- Use suite-level containers for heavy dependencies while isolating data via per-test databases/schemas/topics.
- Avoid singleton servers holding mutable state when parallel tests cannot partition state.

## 6. Isolating Files with Dedicated Temporary Directories

### 6.1. JUnit @TempDir

Never write outputs to a fixed path like **target/test-output/response.json**. JUnit Jupiter provides **@TempDir** to allocate a dedicated temporary directory per test:

```java
class PactFileExportTest {

    @TempDir
    Path tempDir;

    @Test
    void writesPactArtifact() throws IOException {
        Path pactFile = tempDir.resolve("catalog-pact.json");

        Files.writeString(
            pactFile,
            "{\"consumer\":\"order-service\"}"
        );

        assertTrue(Files.exists(pactFile));
    }
}
```

With the default lifecycle, JUnit manages the temporary directory for the field/parameter within the corresponding test scope and cleans it up afterward. Parameter injection works as well:

```java
@Test
void writesUniqueReport(@TempDir Path tempDir) throws IOException {
    Path report = tempDir.resolve("verification.json");
    Files.writeString(report, "{}");
}
```

Each invocation gets its own directory, eliminating filename collisions. If files must be preserved for debugging, configure the cleanup policy supported by your JUnit version; never let temp directories accumulate indefinitely without cleanup.

### 6.2. Unique Filenames Do Not Replace Directory Ownership

Another pattern is appending UUIDs to filenames:

```java
String filename = "pact-" + UUID.randomUUID() + ".json";
Path output = tempDir.resolve(filename);
```

Even so, **giving each test its own root directory** is best. Child files can then keep readable fixed names without colliding.

### 6.3. Avoid Writing Files into the Source Tree

Never write generated fixtures into **src/test/resources** or contract source directories. Those directories hold version-controlled inputs that multiple tests/builds may read simultaneously.

Distinguish between:

- Contract sources: inputs tracked in version control.
- Generated test sources: code generated by plugins inside the build directory.
- Runtime outputs: files produced during test execution.

Runtime outputs belong in temporary directories or build output directories partitioned by task/test run.

## 7. Generated Files and Pact Artifacts in Parallel Builds

Spring Cloud Contract plugins generate provider test sources and stub artifacts. Pact consumer tests write Pact JSON files. When multiple modules, builds, or jobs run in parallel, prevent two processes from writing to the same output path.

A partitioned layout might look like:

```text
build/
  generated/
    contract-tests/
      module-catalog/
  pact-output/
    run-<unique-build-id>/
      order-service/
  reports/
    contract/
      <unique-test-run>/
```

These paths are illustrative. Plugins or Pact JVM may define their own default output directories; configure them according to your version's capabilities.

### Rules for Generated Sources

- One build task generates one source set into one output directory.
- Test tasks read generated sources only after generation finishes.
- Never run two independent generation tasks writing to the same directory.
- When building multiple variants, give each variant its own output directory.
- Never hand-edit generated files; update contracts or plugin configuration instead.

### Rules for Pact Files

- Each consumer build has an immutable version and its own output path.
- Never let two CI jobs publish different contents under the same consumer version.
- Never share a Pact output directory across concurrent test runs.
- Publish artifacts after tests complete with unambiguous build provenance.
- Never delete a Pact output directory while another job is still reading or publishing from it.

Pact Broker stores versions and content alongside metadata. If two builds reuse a version while producing different Pacts, records no longer identify a single build cleanly. Use unique commit/build identities and a single clear publisher.

## 8. Databases: Partition Data Before Enabling Parallel Tests

Databases are often the hardest source of race conditions to diagnose. Two provider verification tests may both insert product ID **KB-42**, truncate tables before running, or mutate the same order's status.

Hazardous example:

```java
@BeforeEach
void reset() {
    productRepository.deleteAll();
    productRepository.save(product("KB-42"));
}
```

If Test A and Test B run concurrently:
1. A deletes all data.
2. A inserts **KB-42**.
3. B deletes all data.
4. A sends its request and cannot find **KB-42**.

Each test passes alone; in parallel, A fails intermittently.

### 8.1. Namespace Data per Test

Create a dedicated tenant, schema, or key namespace per invocation:

```java
String testRunId = UUID.randomUUID().toString();
String productId = "KB-" + testRunId;
```

If the API constrains ID formats, isolate fixture IDs inside a dedicated test data scope passed via provider state. A namespace can be:

- A dedicated database/schema.
- A dedicated tenant or account.
- An entity ID prefix.
- A run ID stored in test metadata.
- A dedicated database/container per test class.

### 8.2. Never Wipe the Whole Database During Parallel Tests

Calling **repository.deleteAll()** is safe only when a test exclusively owns the entire database. On a shared database, scope cleanup strictly to the namespace:

```java
repository.deleteByTestRunId(testRunId);
```

This illustrative method must be implemented in the repository. Cleanup should also run in finally/afterEach blocks so it executes even when assertions fail.

### 8.3. Test Transactions Do Not Always Isolate HTTP Requests

A test annotated **@Transactional** expects a rollback after the method ends. Yet when sending requests to a random-port server, requests typically run on a server worker thread with its own transaction. The test thread's transaction does not automatically wrap the server thread's transaction.

Therefore, fixtures must commit so the application request can see them. Cleanup must run explicitly by namespace or via an appropriate database reset mechanism.

With MockMvc running in-process, transaction behavior varies by invocation style and setup. Do not rely on general assumptions; verify the actual execution path of your test adapter.

## 9. Testcontainers: Dedicated Containers or Shared Containers?

Testcontainers spins up real databases, Kafka, RabbitMQ, or dependencies in tests. Still, a dedicated container does not automatically isolate data inside that container across methods.

### 9.1. Container per Class

Sharing one PostgreSQL container per class reduces startup time:

```java
@Testcontainers
@SpringBootTest
class CatalogProviderTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
}
```

Static containers are usually managed by the extension's class lifecycle. Methods within the class still share that database. If method-level parallelism is enabled, use separate schemas/data namespaces or lock shared access.

### 9.2. Container per Test

Per-method containers maximize isolation at higher CPU/RAM and time cost. Use this only when isolation demands it or resetting state in a shared container is too complex.

### 9.3. Separate Databases/Schemas Inside One Container

A balanced approach:
- One PostgreSQL container per test class/suite.
- Each test creates its own schema or database.
- Test datasources point to the dedicated namespace.
- Clean up the schema after the test.
- Never run migrations/cleanups concurrently on the same schema.

This requires configuring Spring datasources per test instance and carefully managing connection pools and lifecycles.

### 9.4. Container Reuse and CI

Container reuse saves time locally, yet preserves state from prior runs. Never assume a reused container starts with a clean database. Run explicit migrations/resets and avoid relying on leftover data.

In CI, scope containers/networks/resources cleanly to each job. Never let one job prune containers or volumes in use by another job.

## 10. Isolating HTTP Stubs and Request Journals

WireMock or stub servers can share a process to save startup cost. However, mappings and request journals are mutable state.

Two tests sharing one stub:
- Test A registers a mapping returning **200** for product A.
- Test B registers a mapping on the same path returning **404**.
- A's request may receive B's response depending on priority/matching.

One test may reset mappings while the other is still verifying request counts.

### Isolation Options

**One stub server per test:** each test owns its own instance and port. Easiest to reason about, though higher resource overhead.

**One stub server per class with namespaced mappings:** distinguish paths/queries/headers and tag mappings by test ID. Ensure mappings cannot overlap.

**Shared server with locked access:** serialize tests via resource locks when modifying mappings/journals. Reduces concurrency while preserving safety.

Do not merely reset the stub in **@BeforeEach** and assume parallel safety. If two **@BeforeEach** hooks run concurrently, one test's reset can wipe the other's mappings.

### Request Journals Need Boundaries Too

If Test A asserts "received exactly one request" against a shared journal, Test B's traffic can bump the count to two. Use separate servers, distinct request metadata/IDs, or filtered journal queries if supported by the stub.

## 11. Messaging: Dedicated Topics, Queues, Groups, and Offsets

Message contract tests often run over Kafka or RabbitMQ. Sharing topics and consumer groups allows tests to steal each other's messages.

Example of two tests sharing:
- Topic **orders.events**.
- Consumer group **contract-test**.
- Message key **order-1**.

Kafka distributes partitions across consumers in the same group. Two tests split the messages; one hangs indefinitely because the other consumed its message.

### Create a Namespace per Test Run

```java
String runId = UUID.randomUUID().toString().replace("-", "");
String topic = "contract-orders-" + runId;
String groupId = "contract-verifier-" + runId;
```

Topic names must obey broker length and character rules. If dynamic topic creation is disallowed, use a fixed test topic with strictly partitioned message keys, correlation IDs, and consumer filtering—though that requires reliable filtering and cleanup.

### Isolating Message Assertions

A message contract test should verify:
- The message belongs to the right test ID/correlation ID.
- Topic/queue and routing key match expectations.
- Headers/content type/schema version match.
- Body matches the contract.
- No other test consumed the message.
- Consumer groups/offsets are freshly created or reset deterministically.

### Do Not Check Only the Body

A provider test might verify a valid message body while publishing to the wrong topic. If topic/routing is a consumer dependency, verify destination mapping in broker-backed integration tests or a message contract setup that observes the real target.

## 12. JVM Global State and Spring Singletons Can Break Isolation

Some resources have neither paths nor ports yet are still shared across tests:

- Static mutable fields.
- System properties.
- Default locale/timezone.
- Environment-dependent singleton caches.
- Shared Spring singleton beans holding mutable lists/maps.
- Shared random seeds.
- Global WireMock static DSL.
- Static Pact verifier configuration.

Example of Test A mutating a system property:

```java
System.setProperty("catalog.base-url", "http://localhost:9001");
```

Test B may read this value when constructing a client. If A has not restored the property, B receives the wrong configuration.

If you must mutate global state:
1. Save the previous value.
2. Mutate inside a locked scope.
3. Restore in finally/afterEach.
4. Use JUnit resource locks to block concurrent access.
5. Even better, inject properties via dedicated test contexts rather than mutating JVM-wide properties.

Spring context caching reuses application contexts across test classes. That optimization works great when beans and configurations are immutable. Yet if a test mutates a singleton bean's state, cache, or shared mock, state leaks into later classes. Use separate contexts or synchronize state resets when needed.

## 13. Configuring JUnit Jupiter for Parallel Execution

JUnit Jupiter enables parallel execution via configuration parameters. Example **junit-platform.properties** in test resources:

```properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
```

This configuration lets test nodes run concurrently per the chosen execution modes. Start with an isolated subset of tests and inspect reports; do not flip parallelism on across the entire suite before auditing shared resources.

### Locking Shared Resources

When a test must touch a global resource that cannot be duplicated, JUnit provides **@ResourceLock**:

```java
@ResourceLock(
    value = "shared-contract-broker",
    mode = ResourceAccessMode.READ_WRITE
)
@Test
void updatesSharedBrokerConfiguration() {
    // Operation mutating shared resource.
}
```

Tests declaring the same resource key are coordinated by JUnit's locking. Read-only tests can use READ when appropriate. Every test accessing that resource must declare the exact same key; a single unlocked test can still trigger a race.

A class can use **@Isolated** in supported JUnit versions to avoid running concurrently with any other tests in the engine execution. Reserve this for genuine broad isolation needs; it does not replace lifecycle management or external resource isolation.

### Locks Do Not Replace Namespaces

Resource locks serialize tests within one JVM. They do not stop another CI job or JVM process from touching the same port/file/database. For cross-process resources, use dedicated namespaces or properly scoped out-of-process locks.

## 14. Maven Surefire and Gradle Can Add Further Concurrency

Even with JUnit parallelism disabled, build tools can spawn multiple JVMs or build modules concurrently.

### Maven Surefire

Options such as **forkCount** and **reuseForks** control how Maven launches test processes. Illustrative configuration:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration>
        <forkCount>1</forkCount>
        <reuseForks>true</reuseForks>
    </configuration>
</plugin>
```

This is not an optimal config for every project; it merely illustrates controlling JVM count. Raising fork count isolates static variables and JUnit locks between processes, yet file paths, databases, ports, and external containers can still collide.

### Gradle Test Task

Gradle can run multiple test workers:

```groovy
tasks.withType(Test).configureEach {
    maxParallelForks = 2
}
```

2 is just an example. Increasing forks launches separate worker processes. If all workers write to **build/pacts/pact.json** or share a fixed port, they still contend.

### Layered Concurrency Control

| Layer | Control Mechanism |
|---|---|
| JUnit methods/classes | JUnit parallel configuration |
| Maven JVM forks | Surefire fork settings |
| Gradle test workers | maxParallelForks |
| Gradle project tasks | Task dependencies / parallel project execution |
| CI matrix/jobs | Dedicated workspaces, service containers, databases, and namespaces |
| Shared external services | Run-ID-scoped tenants/topics/paths/locks |

Increasing concurrency across multiple layers simultaneously can spawn far more processes than expected. Plan total concurrency and cap CPU/RAM/containers accordingly.

## 15. Isolating Provider State Data for Pact and Spring Cloud Contract

Each contract interaction may require its own provider state, such as:
- Product **KB-42** exists.
- Order **ORD-201** has been paid.
- Customer **C-08** has no shipping address.
- Inventory for SKU is 0.

If multiple generated tests invoke state setups using fixed IDs simultaneously, data collides.

### With Pact Provider States

Provider state handlers should:
- Create fixtures scoped by interaction/test run.
- Use dedicated IDs or namespaces whenever possible.
- Never wipe entire shared tables.
- Clean up only data created by the state handler.
- Never depend on interaction order.
- Remain repeatable without lingering state from prior runs.

Conceptual example:

```java
@State("product exists")
void productExists(Map<String, Object> params) {
    String productId = (String) params.get("productId");
    fixture.createProduct(testNamespace, productId);
}
```

This is pseudocode; state parameter passing depends on your Pact JVM provider API version. **testNamespace** must be created per invocation or test run and passed to the fixture store.

### With Spring Cloud Contract

Generated tests can invoke setup methods in a base class or test configuration per plugin/version conventions. When multiple tests share a Spring context, state setup must be independent and cleanup must remove only the current contract invocation's data.

Never let one state handler create a fixed-ID record while another handler wipes the whole repository. When contracts require fixed IDs in requests/responses, keep those IDs inside dedicated schemas or test namespaces rather than sharing a suite-wide database.

## 16. Database Transactions vs. Requests Running on Other Threads

This failure commonly surfaces when migrating from MockMvc to random-port HTTP tests.

In a **@Transactional** test, the test framework opens a transaction on the test thread. Yet an embedded server handles HTTP requests on worker threads. The test thread's transaction does not automatically propagate to server worker threads.

Consequences:
- Uncommitted fixtures are invisible to the provider.
- Rollback cleanup touches only the test transaction, leaving server-committed side effects behind.
- Server requests commit data outside test transaction control.
- Concurrent requests updating the same record encounter locks or lost updates.

Solutions:
1. Commit fixtures before sending requests.
2. Create dedicated test namespaces.
3. Clean up by namespace after requests finish.
4. When testing transaction semantics explicitly, use tests designed for that boundary.
5. Never rely on rollback annotations to clean up side effects from external processes.

With MockMvc running in-process, transaction behavior differs depending on setup and dispatch. Never rely on blanket assumptions; verify your test adapter's actual execution path.

## 17. Using File Locks Only When Files Truly Must Be Shared

Some tests must write to a single file because they verify an integration specifying a fixed path. When the path cannot vary, synchronize access.

In Java, **FileChannel** and **FileLock** provide cross-process file locking on supported filesystems:

```java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {

    writeSharedArtifact();
}
```

This is illustrative only. File locks have OS/filesystem limitations and file-open semantics; handle **OverlappingFileLockException**, lock timeouts, and cleanup. Do not use file locks as the default solution across tests.

Preferences:
- Create dedicated directories/files.
- Use unique artifact names.
- Write temp files and perform atomic moves when supported.
- Lock only when a resource truly must be shared.

When two tests can write two separate files, that design is simpler and far more reliable than serializing the test suite.

## 18. Cleanup Must Be Safe When Tests Fail or Abort

A test may fail halfway through after having:
- Started a stub server.
- Created a topic.
- Created a schema.
- Written files.
- Opened containers or connection pools.

Tie cleanup to framework-managed lifecycles:
- JUnit **@AfterEach/@AfterAll**.
- **AutoCloseable** inside try-with-resources.
- Testcontainers extension lifecycle.
- **@TempDir** cleanup.
- Spring bean destruction or test context lifecycle.

Self-closing server example:

```java
class StubServerResource implements AutoCloseable {

    private final WireMockServer server;

    StubServerResource() {
        server = new WireMockServer(
            WireMockConfiguration.options().dynamicPort()
        );
        server.start();
    }

    int port() {
        return server.port();
    }

    @Override
    public void close() {
        server.stop();
    }
}
```

If a resource starts in setup and the test fails, teardown must still close it. Never place **stop()** only at the end of a test method after assertions, since a failed assertion skips it.

### Idempotent Cleanup

Cleanup may run after an incomplete setup or during a retry. Design it to:
- Delete strictly the namespace owned by that test.
- Succeed gracefully if the resource is already gone.
- Never delete another test's resources.
- Log cleanup errors for investigation.
- Provide orphan-resource reaping when CI jobs are killed.

## 19. Controlled Container Sharing

Not every resource needs a separate container. Sharing one PostgreSQL container across a class is safe when each test:
- Uses its own schema.
- Uses its own data namespace.
- Avoids concurrent migrations on the same schema.
- Never resets the entire database.
- Never shares mutable transactions/sessions.
- Cleans up only its own test data.

Similarly, one Kafka container can be shared when each test uses dedicated topics/groups and cleanups. An HTTP server can be shared when routing/mappings are immutable and request journals are partitioned.

Distinguish **sharing immutable infrastructure** from **sharing mutable state**. Sharing a database container is not inherently unsafe; sharing tables and running global wipes causes races.

## 20. Tracking Resources with Run IDs

CI frequently executes multiple pipelines for the same branch or commit. A branch-based namespace is insufficient when two runs overlap.

Generate a unique run ID per build/test execution, such as:
- CI build number.
- Pipeline execution ID.
- UUID generated at suite startup.

Use the run ID to name:
- Database schemas or tenants.
- Kafka topics and consumer groups.
- Temporary root directories.
- Stub server names or mapping metadata.
- Container/network labels.
- Log correlation IDs.
- Pact artifact output directories.

Example namespace pattern:

```text
contract-test-<run-id>-<module>-<test-class>
```

Keep sensitive data out of namespaces. Respect length limits and valid character sets for databases, brokers, and filesystems.

### Never Hard-Code a Fixed Run ID in the Repository

If tests hard-code **contract-test-main**, two CI jobs on branch main will still collide. Run IDs must differ across concurrent runs, and that ID must propagate consistently to every created resource for accurate cleanup.

## 21. Logging and Diagnosing Race Conditions

Concurrency bugs are intermittent. Logs must capture enough metadata to identify resource ownership.

Each test should log:
- Test class/method or Pact interaction.
- CI run ID / JVM worker ID.
- Provider version and consumer version where relevant.
- HTTP port and target URL.
- Temporary directory or artifact path.
- Database schema/tenant/test namespace.
- Topic/queue/consumer group.
- Resource lifecycle: created, started, stopped, cleaned.
- Request/message correlation ID.

Never log credentials, bearer tokens, personal data, or full secret-bearing payloads.

Readable log example:

```text
run=ci-4821
test=CatalogProviderContractTest.firstPage
providerVersion=c-205
httpPort=53142
dbSchema=ct_ci4821_catalog_firstpage
stubPort=54210
result=PASS
```

When a test fails:
1. Rerun the test standalone to verify baseline behavior.
2. Run the related test group in parallel to reproduce.
3. Check for colliding resource identities.
4. Identify whether another test's cleanup ran during active execution.
5. Inspect Spring context caching and static mutable state.
6. Increase lifecycle logging rather than merely increasing timeouts.
7. Add dedicated namespaces or properly scoped resource locks.
8. Rerun at the same parallelism level to confirm the fix.

Raising timeouts can hide a race condition without fixing the cause. If Test A deleted Test B's data, waiting longer will not bring the data back.

## 22. Distinguishing Concurrency Flakiness from Real Contract Bugs

| Symptom | Leans Toward Concurrency | Leans Toward Contract/Provider Mismatch |
|---|---|---|
| Passes solo, fails in parallel suite | Yes | Possible, less likely |
| Address already in use error | Very clear | No |
| Test observes another test's fixture | Very clear | No |
| File output changes across runs | Yes | Possible |
| Consistently wrong response field/type | Unlikely | Clear |
| Provider returns 404 as fixture vanishes randomly | Yes | Possibly broken state setup |
| Same interaction always reports identical mismatch | Unlikely | Clear |
| Kafka messages sporadically arrive or vanish | Likely group/topic/offset collision | Possibly producer bug |
| Test reports missing tests in parallel builds | Likely output/source race | Possibly plugin lifecycle issue |

Never auto-retry a verification mismatch and treat a subsequent pass as sufficient proof. Determine whether the failure stems from provider behavior or resource isolation before concluding.

## 23. Parallel Provider Test Architecture in Java/Spring

An overall architecture might look like:

```text
JUnit test invocation
  ├── Spring provider on random HTTP port
  ├── Testcontainers PostgreSQL
  │     └── dedicated schema/test namespace
  ├── WireMock on dynamic port
  ├── @TempDir output directory
  ├── provider state fixture scoped by run ID
  └── cleanup owned resources after invocation
```

Provider verification runs Pact JVM or Spring Cloud Contract Verifier against the real application boundary. Each invocation receives:
- A dynamically allocated target port.
- Independent provider state data.
- Stub/dependency URLs injected into the Spring context.
- File outputs inside its own temporary directory.
- Explicitly managed resource lifecycles.

If startup cost is high, containers or Spring contexts can be shared provided you prove zero state leakage and namespace/lock every mutable operation.

## 24. JUnit Jupiter Example: Test Resources per Invocation

This sample illustrates combining a temporary directory and a random HTTP port. It is not a complete test class for every Pact JVM version; imports, target setup, and fixture APIs must match your project dependencies.

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class ProductPaginationProviderTest {

    @LocalServerPort
    int port;

    @TempDir
    Path tempDir;

    @Test
    void firstPageUsesRequestedSort() throws IOException {
        String runId = UUID.randomUUID().toString();
        Path output = tempDir.resolve("response.json");

        // Seed fixture owned strictly by runId.
        // Call provider via localhost and dynamically assigned port.
        // Write response into this invocation's tempDir.
        // Assert status, pagination metadata, and ordering.
    }
}
```

In real tests, fixtures must be seeded through a managed service/repository and committed before HTTP requests hit the server. If multiple methods in the class run concurrently, separate **@TempDir** instances alone do not isolate the database; run IDs must still flow into data fixtures.

## 25. When Should You Serialize Instead of Forcing Parallelism?

Some tests genuinely require unpartitionable global resources:
- Mutating JVM-wide singleton configurations.
- Testing migrations on a single database/schema.
- Modifying a shared webhook or broker configuration.
- Testing destructive operations on a single-instance system.

In these cases, serializing the affected tests is the right choice. Use resource locks or isolate them into a separate test task/job. Never lock the entire suite when only a small group needs serialization.

A sound strategy:
1. Run independent tests in parallel by default.
2. Apply resource locks to tests touching global resources.
3. Separate heavy side-effect integration tests from lightweight unit/provider tests.
4. Cap container-heavy test concurrency to machine capacity.
5. Keep release/contract verification tests reproducible.

The goal is not maximizing thread count; the goal is cutting runtime while keeping results trustworthy.

## 26. Pre-Parallel-Execution Checklist

- [ ] Identify all concurrency layers: JUnit, JVM forks, modules, and CI jobs.
- [ ] HTTP providers and stub servers use dynamic ports.
- [ ] Clients/verifiers retrieve actual ports from running server instances.
- [ ] Never probe a free port and close the socket before binding.
- [ ] Every test owns a dedicated temporary directory.
- [ ] Generated sources and Pact artifacts write to non-colliding output paths.
- [ ] Every CI build gets a unique run ID.
- [ ] Database fixtures use dedicated namespaces/schemas or tests are serialized.
- [ ] Cleanup never deletes data owned by other tests.
- [ ] Transaction semantics match requests running on separate server threads.
- [ ] Testcontainers lifecycles and exposed ports are managed cleanly.
- [ ] WireMock mappings and request journals cannot be reset across tests.
- [ ] Kafka topics, queues, consumer groups, and correlation IDs are partitioned.
- [ ] Mutable Spring singletons and static state are eliminated, reset, or locked.
- [ ] JUnit resource locks are declared consistently across every test accessing a resource.
- [ ] Maven/Gradle worker counts stay within CPU/RAM/container capacity.
- [ ] Cleanup executes on assertion failures and orphan reaping is in place.
- [ ] Logs include run IDs and resource identities without secrets.
- [ ] Suites are rerun at target parallelism to confirm zero remaining races.
- [ ] Verification mismatches are classified before retrying.

## 27. Case-Study Exercises

### Case A — Two Provider Tests Claim the Same Port

Two Pact provider tests both boot servers on port 8089. One fails with Address already in use; the other intermittently passes using the first test's responses.

**Analysis:** Use Spring random ports or server dynamic ports, retrieve the port from the instance, and pass it to the verifier/client. Never probe ports with a socket and close it before server bind.

### Case B — Test B Loses Its Fixture Due to Test A's Cleanup

Two tests share a database. Test A calls deleteAll() during cleanup right as Test B sends its request.

**Analysis:** Full-table wipes violate ownership. Create dedicated schemas/tenants/testRunIds and delete only test-owned data. If separation is impossible, serialize tests sharing that database.

### Case C — Pact JSON Gets Overwritten

Two CI jobs both write **build/pacts/order-catalog.json**; the later job overwrites the file while the publisher is reading it.

**Analysis:** Partition output paths by build/run and module. Consumer versions must also be immutable and distinct per build; never publish differing Pact contents under the same version.

### Case D — Kafka Consumer Reads Another Test's Message

Two tests share a topic and consumer group. Test A publishes a message, yet Test B consumes it first.

**Analysis:** Use dedicated topic/group namespaces or well-designed correlation/filtering. Adding sleeps or raising timeouts does not stop the broker from load-balancing messages across consumers in the same group.

### Case E — Cross-Test WireMock Mapping Reset

Tests A and B share one WireMock server. B's BeforeEach resets mappings while A is still verifying.

**Analysis:** Dynamic ports alone do not help when a server is still shared. Use per-test servers, non-overlapping namespaced mappings, or resource locks covering every test that modifies mappings/journals.

### Case F — Test Transaction Fails to Roll Back HTTP Requests

A test annotated @Transactional creates fixtures, yet the random-port provider returns 404. Local MockMvc tests pass.

**Analysis:** Random-port requests execute on server threads in separate transactions; uncommitted fixtures are invisible to the server. Commit fixtures before requests and clean up by namespace. MockMvc and random-port servers have different transaction boundaries.

### Case G — Parallel Tests Share a Spring Singleton

One test mutates a singleton cache to simulate a provider state. Another test in the same Spring context reads the cache and receives wrong data.

**Analysis:** Mutable singleton state is shared. Key state by test ID, adjust bean scope, synchronize resets, or lock the resource. Spring context caching does not automatically reset bean state.

### Case H — JUnit-Parallel Tests Still Collide Across CI Jobs

Every test uses @ResourceLock, yet two pipelines still wipe the same contract_test database schema.

**Analysis:** JUnit locks span only a single engine execution/JVM, not separate processes or CI jobs. Use build-ID namespaces, dedicated databases/schemas, or distributed locks when a resource truly must be shared.

## Conclusion

Safe parallel execution requires giving every test clear ownership boundaries for **ports, files, data, and external state**. Use random ports for HTTP servers, **@TempDir** for files, dedicated namespaces for databases/topics, dynamically mapped ports for containers, and resource locks only when global resources genuinely must be shared.

In Pact JVM and Spring Cloud Contract, provider verification is only valid when an interaction runs against the test's own provider, fixtures, and dependencies. Whenever one test can alter or delete resources in use by another, suites turn flaky and PASS/FAIL outcomes lose credibility. Design isolation before scaling concurrency, tie cleanup strictly to ownership, and validate at the exact level of parallelism CI actually runs.
