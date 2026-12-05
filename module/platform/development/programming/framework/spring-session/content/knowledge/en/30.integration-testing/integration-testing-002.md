# Testcontainers, Dynamic Connection Details, and Test Resource Lifecycle

Spring Session needs a session store that can be accessed throughout the request lifecycle. For applications using Redis or JDBC, mock-based unit tests do not prove connectivity, schema, serialization, TTL, transactions, or session sharing across requests. Testcontainers launches a real backend in a test-dedicated container; Spring Boot and Spring Test can dynamically receive the container's connection details to configure the repository.

A good integration test must control three things: the backend the test uses, the connection details the application context receives, and when resources are created/closed. If a container stops while the Spring context remains cached, subsequent tests may fail unpredictably. If multiple tests share a database or Redis namespace without data isolation, results can depend on execution order.

This lesson covers using Testcontainers with Spring Session JDBC and Redis, supplying dynamic URL/host/port values with `@DynamicPropertySource`, Spring Boot's `@ServiceConnection` option, managing JUnit lifecycles, and avoiding failures caused by context caching, parallel execution, or mistimed resource cleanup.

## 1. Why Do Integration Tests Need a Real Backend?

Mocking `SessionRepository` is useful for testing controller logic or injecting intentional faults. However, mocks do not verify backend behavior:

- whether JDBC executes against the proper `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES` schemas;
- whether transactions and foreign keys behave properly;
- whether Redis stores keys, TTLs, and namespaces correctly;
- whether the serializer can write and read back real attributes;
- whether sessions are shared across two requests or two application contexts;
- whether the connection pool uses the exact host/port assigned by the container;
- whether cleanup and expiration interact properly with the backend.

Testcontainers runs an actual database or Redis server inside a container. Tests can still use `@SpringBootTest`, `MockMvc`, or `WebTestClient`, while requests go through the real repository configuration and a dedicated test backend.

Testcontainers does not replace unit tests. Keep fast unit tests for pure logic, and use integration tests with a real backend for storage contracts, transactions, serialization, expiration, and multi-instance behavior.

## 2. Dependencies and Versions

With Gradle and Spring Boot dependency management, you can declare:

~~~kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
}
~~~

`spring-boot-testcontainers` is required when using `@ServiceConnection`. If you only use `@DynamicPropertySource`, this module may not be needed. For Redis using `GenericContainer`, the JUnit Jupiter module provides JUnit integration; the container image is chosen via the Docker image name.

To avoid version mismatches across Testcontainers modules, use the BOM appropriate for your project or a managed version catalog. Spring Boot also manages compatible library versions via its dependency management. Do not arbitrarily mix Testcontainers modules from different major versions.

Maven equivalent example:

~~~xml
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>postgresql</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-testcontainers</artifactId>
    <scope>test</scope>
</dependency>
~~~

Dependencies omit explicit versions in the example when the project imports the corresponding managed BOM. Without dependency management, compatible versions must be declared for the entire group of libraries.

## 3. How Testcontainers Manages Containers

Testcontainers uses a Docker-compatible runtime to create ephemeral resources such as PostgreSQL, MySQL, or Redis. When a container starts, the library can map its internal port to a dynamic host port. Tests must retrieve details from the running container rather than assuming a fixed port.

With JUnit Jupiter, the extension is usually enabled with `@Testcontainers`, and containers are annotated with `@Container`:

- `static` container field: started once per test class and stopped after the class finishes.
- Non-`static` container field: started and stopped for each individual test method.

Static containers reduce startup overhead when multiple test methods share a backend. Instance containers increase isolation at the cost of extra runtime. Whichever approach is chosen, test data must still be isolated separately; container lifecycle alone does not erase every record or key between test methods.

## 4. PostgreSQL Container for Spring Session JDBC

Example using a PostgreSQL container and `@DynamicPropertySource`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class JdbcSessionIntegrationTests {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("session_test")
                    .withUsername("session_user")
                    .withPassword("session_password");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("spring.datasource.driver-class-name",
                postgres::getDriverClassName);
        registry.add("spring.session.jdbc.initialize-schema",
                () -> "always");
    }

    @Test
    void contextStartsAgainstTheContainerDatabase() {
        // Call the repository or endpoint using Spring Session JDBC.
    }
}
~~~

`getJdbcUrl()`, `getUsername()`, `getPassword()`, and `getDriverClassName()` retrieve details from the running container. The test does not hardcode the PostgreSQL host port. Testcontainers may map container port 5432 to a different host port on every run.

`spring.session.jdbc.initialize-schema=always` instructs Spring Session to initialize the JDBC schema according to the test application configuration. If the project uses Flyway/Liquibase or manages schemas via dedicated migrations, choose a single schema owner and configure migration order clearly; avoid letting both Spring Session and a migration tool create the same table with two different definitions.

Container images should be pinned to a major/minor tag or digest appropriate for your CI environment. Do not use floating tags if tests need reproducible results across runs.

## 5. Redis Container for Spring Session

Redis can run using `GenericContainer` exposing port 6379:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class RedisSessionIntegrationTests {

    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>(DockerImageName.parse("redis:7-alpine"))
                    .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
                () -> redis.getMappedPort(6379));
        registry.add("spring.session.redis.namespace",
                () -> "test:spring-session");
    }

    @Test
    void contextStartsAgainstTheContainerRedis() {
        // Create and restore a session via the real Redis repository.
    }
}
~~~

Spring Boot 3.x uses the `spring.data.redis.*` properties. Older Boot projects may use a different prefix; cross-check the configuration for the exact version in use. `getHost()` and `getMappedPort(6379)` are the actual connection source. Do not assume Redis is always on `localhost:6379`.

A dedicated namespace prevents tests from colliding with application keys or other test suites. If multiple test classes share the same Redis container, assign a per-class namespace or delete only the keys belonging to the test namespace after each test. Do not run `FLUSHALL` on a Redis instance shared across multiple parallel tests.

If you need to test keyspace notifications or expiration events, configure the Redis container and repository according to the test requirements. A default Redis container does not prove that production configuration has notifications or ACLs properly enabled.

## 6. Dynamic Connection Details via `DynamicPropertySource`

`@DynamicPropertySource` is an extension point of Spring TestContext. The method must be `static` and accept a `DynamicPropertyRegistry`. Each property is registered with a `Supplier` so its value is resolved when Spring needs the property.

~~~java
@DynamicPropertySource
static void registerProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
~~~

Advantages:

- No need to put fixed host/port values in `application-test.yml`.
- Works with containers whose host ports are dynamically mapped.
- Can register URLs, usernames, passwords, Redis host/port, namespaces, and custom properties.
- Can be used with `@SpringBootTest`, `@DataJdbcTest`, or an appropriate test slice.

Rules to follow:

1. The container must be started before the property supplier is invoked.
2. The supplier must read values from the exact container field in use, not from a different container.
3. Property names must match the project's Spring Boot/Spring Session version.
4. Do not write connection strings containing passwords to logs or test artifacts.
5. Do not use default host ports; use the mapped port assigned by Testcontainers.

`DynamicPropertySource` only registers configuration values. It does not start containers on its own, manage cleanup, or guarantee that the Spring context closes before the container stops. Those lifecycle responsibilities must still be designed explicitly.

## 7. Spring Boot `ServiceConnection`

Starting in Spring Boot 3.1, `@ServiceConnection` can create `ConnectionDetails` from supported containers, reducing manual property registration. For PostgreSQL:

~~~java
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;

@Testcontainers
@SpringBootTest
class JdbcSessionServiceConnectionTests {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");
}
~~~

Spring Boot detects the container type and supplies the appropriate connection details for the datasource. This approach is concise when the container type has a service connection factory supported by Spring Boot.

Not every `GenericContainer` is automatically recognized. For custom containers or backends without a service connection factory, use `@DynamicPropertySource`. Some generic containers may require an explicit service name depending on the Spring Boot version's API; check the documentation for your exact version before applying it.

There is no need to declare `@ServiceConnection` and also re-register the same datasource properties with `@DynamicPropertySource` unless there is a specific reason. Having two configuration sources coexist can make property precedence confusing. Pick one clear mechanism per service.

`@ServiceConnection` only supplies connection details. It does not replace migration/schema initialization, namespace isolation, lifecycle management, or assertions on session data.

## 8. Choosing How to Supply Connection Details

| Situation | Appropriate approach |
|---|---|
| PostgreSQL/MySQL container supported by Spring Boot | Prefer `@ServiceConnection` if using Boot 3.1+ |
| Redis container or custom `GenericContainer` | `@DynamicPropertySource` is usually clearer and more flexible |
| Many specific properties such as namespace, timeout, key prefix | `@DynamicPropertySource` |
| Non-Spring Boot application | `@DynamicPropertySource` or direct test context configuration |
| Internal backend with a custom connection factory | Dynamic properties or custom test configuration |
| Wanting to verify actual resolved configuration values | Read the `Environment`/configured beans in the test, not just annotations |

`@ServiceConnection` and `@DynamicPropertySource` do not change how Spring Session uses its repository. They only ensure the Spring context receives the right details to connect to the test backend.

## 9. Verifying That Sessions Are Actually Saved and Restored

A test context starting up successfully is not enough to prove Spring Session is using the right backend. Verify behavior through requests:

1. Send a request that creates or updates a session attribute.
2. Extract the session cookie from the response.
3. Send a second request including that cookie.
4. Confirm the attribute is restored.
5. Inspect data in the test backend or use the repository API to confirm.

Example with `MockMvc`, assuming the test application has a `/test/session` endpoint to write and read an attribute:

~~~java
@Autowired
MockMvc mockMvc;

@Test
void sessionSurvivesAcrossRequests() throws Exception {
    MvcResult first = mockMvc.perform(post("/test/session")
                    .param("value", "spring-session"))
            .andExpect(status().isOk())
            .andReturn();

    Cookie sessionCookie = first.getResponse().getCookie("SESSION");
    assertThat(sessionCookie).isNotNull();

    mockMvc.perform(get("/test/session").cookie(sessionCookie))
            .andExpect(status().isOk())
            .andExpect(content().string("spring-session"));
}
~~~

This endpoint is for testing only, and the cookie name must match the application's `CookieSerializer`. If the application uses a different default cookie name, adjust the assertion. This test verifies session handling across requests, but to prove two instances share data, requests must be sent to two application instances/contexts using the same backend.

With JDBC, you can verify that rows were written to the session and attributes tables. With Redis, you can use a Redis client/test inspection to verify that keys belong to the configured namespace. Avoid over-relying on internal key structure if the test's goal is only the public contract; internal key layouts may change across versions.

## 10. Container Lifecycle with JUnit Jupiter

There are two common declaration patterns:

~~~java
@Container
static PostgreSQLContainer<?> postgres = ...;
~~~

A `static` container is started once for the class and stopped after the class finishes.

~~~java
@Container
PostgreSQLContainer<?> postgres = ...;
~~~

An instance container is started before each test method and stopped after that method finishes.

| Pattern | Benefit | Cost/risk |
|---|---|---|
| Static per class | Starts once; methods share the backend | Data between methods requires cleanup; container stops after the class |
| Instance per method | Method-level backend isolation | Slow startup, consumes more CPU/RAM and time |
| Singleton across the entire test JVM | Can share the backend across multiple classes | Must explicitly manage context cache, test state, and shutdown |

Choose the lifecycle based on isolation goals and runtime budget. Do not use instance containers for every test if the backend is heavy to start and tests do not require process-level isolation.

## 11. Spring TestContext Cache and Stopped Containers

Spring TestContext can cache an `ApplicationContext` for reuse across test classes with compatible configurations. Meanwhile, the JUnit Testcontainers extension stops `static` `@Container` fields after the class finishes.

This creates a dangerous situation:

1. Test class A starts the container and the Spring context connects to it.
2. Class A finishes; the JUnit extension stops the container.
3. Spring keeps context A in its cache.
4. Test class B reuses that cached context.
5. The `DataSource`/`RedisConnectionFactory` in the context still points to the port of the stopped container.
6. Test B hits connection refused even though the context was not recreated.

Ways to handle this:

- Use a singleton container that lives for the entire test JVM if multiple classes need the same backend.
- Use `@DirtiesContext(classMode = AFTER_CLASS)` when the context must be closed after the class to prevent reusing a context bound to a stopped container.
- Organize tests to share a base class/context and a compatible container lifecycle.
- Reduce caching or split test suites when complete isolation is needed.

Do not mechanically add `@DirtiesContext` to every test; it increases context creation time. Choose a deliberate strategy and verify it by running multiple classes consecutively.

## 12. Singleton Container for Multiple Test Classes

When multiple test classes share a backend, you can create a singleton container in a base class:

~~~java
abstract class SharedPostgresTestBase {

    static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("session_test")
                    .withUsername("session_user")
                    .withPassword("session_password");

    static {
        POSTGRES.start();
    }

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }
}
~~~

In this pattern, do not put `@Container` on the singleton if you want it to stay alive across classes; the JUnit extension would stop it after each class. Testcontainers/Ryuk helps clean up remaining containers when the JVM exits abnormally or completes, depending on the environment. You can register a shutdown hook if your project has custom lifecycle requirements; avoid stopping the container while a context is still using it.

Singletons make tests run faster but share the backend. Each class must still isolate its data: use separate schemas/databases, separate namespaces, or clean up the exact data created by the test. Never let one test delete another test's data.

## 13. Data Cleanup Between Tests

A fresh container per class does not mean every test method starts with an empty database. Static containers retain data across methods. You need a reset strategy:

**JDBC**

- Create a separate database/schema per test class.
- Use transaction rollback when all test operations participate in the same transaction (does not apply by default to HTTP requests or async operations).
- Delete sessions/attributes created by the test via fixtures or repository cleanup.
- Reset sequences/tables in a controlled way when needed.
- Do not truncate session tables if other tests are running in parallel on the same database.

**Redis**

- Use a separate namespace per test class or test suite.
- Delete keys within the test's namespace rather than flushing the entire shared server.
- Set short TTLs on test data if appropriate, but do not rely on TTL as a substitute for deterministic cleanup.
- Do not share prefixes with developer applications or non-test environments.

When running in parallel, databases/schemas/namespaces must be genuinely separate or tests must use unique IDs. Global cleanup can delete sessions belonging to tests running on another thread.

## 14. Parallel Tests and Dynamic Ports

Testcontainers maps container ports to dynamic host ports. This reduces collisions when multiple containers expose PostgreSQL port 5432 or Redis port 6379. Always retrieve the port using `getMappedPort()` and the host using `getHost()`.

However, dynamic ports alone do not make tests thread-safe in parallel execution. Consider:

- whether each class has its own container or uses a singleton;
- whether tests share the same database/schema;
- whether Redis namespaces collide;
- whether cleanup deletes data from other tests;
- whether too many connection pools are created simultaneously;
- whether CPU/RAM is sufficient for the number of concurrent containers;
- whether port mappings and networks resolve to the corresponding container instance.

If the test suite enables parallel execution, start with low parallelism and monitor resource usage. Increase concurrency only after data and lifecycles are isolated.

## 15. Wait Strategies and Readiness

A container being in the `running` state does not necessarily mean the service inside is ready to accept connections. Testcontainers uses wait strategies to wait for readiness conditions. Database modules typically include a default wait strategy; custom containers may require log messages, health checks, or port readiness.

Example with a generic Redis container:

~~~java
import org.testcontainers.containers.wait.strategy.Wait;

GenericContainer<?> redis = new GenericContainer<>(
        DockerImageName.parse("redis:7-alpine"))
        .withExposedPorts(6379)
        .waitingFor(Wait.forListeningPort());
~~~

Port listening only proves the port is open—it does not prove authentication, ACLs, database schemas, or keyspace notifications are configured properly. Once the container is ready, tests should execute a real health or read-write operation if that is a precondition for Spring Session.

Do not inflate startup timeouts excessively to mask misconfigured images or services. Read container logs and tune the wait strategy around an appropriate readiness signal.

## 16. Testing Spring Session JDBC End-to-End

For JDBC, an integration test should verify:

1. The Spring context creates a `DataSource` pointing to the PostgreSQL container.
2. The Spring Session schema is initialized or migrations have run.
3. A request creates a session and the response issues a cookie.
4. A subsequent request using that cookie restores the expected attributes.
5. Logout/invalidate removes or invalidates the session per contract.
6. Expired sessions are not returned even while physical rows may await cleanup.
7. Two instances using the same database can share sessions.

If verifying schema via `spring.session.jdbc.initialize-schema=always`, ensure the test database is isolated and do not treat this property as a replacement for production migrations. Production should generally manage schemas through reviewed migrations.

To test transactions and foreign key cascades, use the exact production DBMS. H2 can differ from PostgreSQL/MySQL in locking, DDL, and query plans, so it is not sufficient proof of production behavior.

## 17. Testing Spring Session Redis End-to-End

For Redis, verify:

- Spring Boot receives the dynamic host/port from the container.
- The repository writes and reads sessions through a real Redis instance.
- Namespaces are isolated.
- Session TTL is set/renewed according to policy.
- Logout or invalidation prevents the session from being restored.
- Principal index/keyspace notifications work if those features are enabled.
- Two instances sharing Redis can restore sessions created by the other node.

Do not just test `PING`. A Redis server can respond to `PING` while the application still has the wrong password, namespace, serializer, or key permissions. Create and restore an actual session via Spring Session.

If production enables TLS, ACLs, passwords, or keyspace notifications, test containers should model the parts that affect the contract. A default container only tests the baseline path.

## 18. Testing Multiple `ApplicationContext`s or Multiple Instances

To prove sessions are shared, at least two repositories/clients must access the same backend. You can create two application contexts with separate server ports, both receiving the container's datasource/Redis connection details:

~~~mermaid
flowchart LR
    C[HTTP client holding cookie] --> A[Application context A]
    C --> B[Application context B]
    A --> RA[Spring Session repository A]
    B --> RB[Spring Session repository B]
    RA --> DB[(PostgreSQL or Redis container)]
    RB --> DB
~~~

The test creates a session through A, keeps the cookie, and sends a request to B. B must restore the expected session attributes and `SecurityContext` per configuration. Then you can log out via B and verify that A can no longer restore the old session.

Two contexts in the same JVM are not completely equivalent to two production processes, but they can verify most of the shared-store contract. For requirements involving networking, load balancers, or failover, add tests running two separate application processes/containers.

## 19. `DynamicPropertySource` and Initialization Order

A common bug is a property supplier being invoked before the container is running or fetching the port before Testcontainers maps it. Let JUnit/Testcontainers manage container lifecycle and have suppliers reference containers started in accordance with the extension lifecycle.

If using a singleton container, call `start()` before Spring creates the context. Do not start containers inside a controller, a business bean's `@PostConstruct`, or inside a test method after the context has already refreshed, because `DataSource`/`RedisConnectionFactory` may already have been created with invalid values.

Do not manually cache `getMappedPort()` before the container starts. Call the getter inside the supplier after lifecycle startup. If a container restarts, port mappings can change; an existing context will not automatically update its connection factory. You must either close and recreate the context or keep the container alive throughout the context's lifetime.

## 20. `@ServiceConnection` and Context Caching

`@ServiceConnection` reduces manual registration of connection properties, but it does not solve container lifecycle issues. If a `static` `@Container` stops after a class while the Spring context remains cached, the connection details in that context still point to the stopped container.

Therefore, the lifecycle rules remain the same as with `@DynamicPropertySource`:

- the container must outlive every context that uses it;
- if a container stops, dependent contexts must be closed or recreated;
- if contexts are cached across classes, choose a singleton container or an appropriate `@DirtiesContext` strategy;
- never allow another test class to reuse connection details from an old container.

## 21. Resource Cleanup and Test Shutdown

The Testcontainers JUnit extension automatically stops `@Container`-annotated containers according to the class/method lifecycle. Ryuk is a helper mechanism that cleans up leftover containers/networks when the JVM exits or tests are interrupted, depending on the environment. Do not rely on Ryuk as an excuse to neglect application resource management.

Resources that must be closed or cleaned up:

- database/Redis containers;
- Spring `ApplicationContext` and `DataSource` connection pools;
- Redis clients/connection factories;
- embedded web servers;
- thread pools or schedulers created by tests;
- test data, schemas, and namespaces;
- temporary files, networks, or volumes created by tests.

When managing containers manually with `start()`/`stop()`, use a clear lifecycle and ensure contexts/connection pools are closed before the backend stops. If using the JUnit extension, avoid calling `stop()` manually in `@AfterAll` unless there is a specific reason; do not let two components manage the same resource with conflicting lifecycles.

Container reuse can shorten local test runs, but it leaves backend state across runs. It is an opt-in mode and should not be enabled by default in CI or in tests requiring reproducibility. If using local reuse, isolate namespaces and data, and never rely on leftover state for tests to pass.

## 22. Troubleshooting and Diagnostics

| Symptom | Common cause | Where to check |
|---|---|---|
| Connection refused | Container is not ready yet or already stopped | Check lifecycle, wait strategy, and container logs |
| Connected to wrong port | Hardcoded container port instead of mapped port | Use `getHost`/`getMappedPort` or container connection details |
| Context cache uses old container | Container stopped after class while context was reused | Singleton lifecycle or close context after class |
| Spring ignores dynamic property | Wrong property name or non-static method | Check `@DynamicPropertySource` and Boot version |
| Cannot inject `ServiceConnection` | Missing `spring-boot-testcontainers` or unsupported container type | Check dependencies and service connection factory |
| JDBC missing session tables | Schema initialization/migration has not run | Check `initialize-schema`, migration order, and schema |
| Redis session not found | Mismatched namespace, host, port, or serializer | Check properties and round-trip requests |
| Tests affect each other | Shared schema/namespace and broad cleanup | Create separate namespaces/schemas or unique data |
| Flaky parallel tests | Insufficient resources or cleanup race | Reduce concurrency, isolate data, and inspect logs |
| Container stops too early | JUnit lifecycle incompatible with context cache | Compare context lifetime and container lifetime |
| Containers left uncleaned | Test killed or Ryuk disabled/unavailable in environment | Check Docker runtime, Ryuk, and cleanup pipeline |

Always inspect container logs and Spring context startup logs before increasing timeouts. Do not print passwords or full connection URLs to CI logs. When diagnostics are needed, log sanitized host/port values and service names.

## 23. Parallel Testing, Isolation, and Reproducibility

A reliable integration test must produce the same result whether run alone, as part of the full suite, or rerun after a failure. To achieve this:

- use pinned image tags;
- retrieve dynamic ports from containers;
- create dedicated databases/schemas/namespaces;
- use unique test IDs;
- clean up only the scope of data created by the test;
- avoid test-order dependencies;
- avoid fixed sleep durations when waiting for services;
- use wait strategies and eventual assertions with timeouts;
- cap the number of parallel containers according to CI resources;
- log image versions, Testcontainers version, and backend version when a test fails.

If a test must wait for session expiration, choose a short TTL in the test profile and use polling assertions with a deadline instead of a long `Thread.sleep()`. Tests should distinguish expiration logic from physical cleanup if the repository has a separate cleanup job.

## 24. Checklist for Spring Session Integration Tests

- [ ] Testcontainers/JUnit dependencies and backend modules use the same managed version.
- [ ] Container images are pinned to appropriate versions.
- [ ] Containers start before Spring resolves connection properties.
- [ ] `@DynamicPropertySource` or `@ServiceConnection` is used consistently.
- [ ] Host and mapped port provided by Testcontainers are used.
- [ ] Spring Session JDBC schema/migrations are initialized explicitly.
- [ ] Redis namespace or JDBC schema is isolated.
- [ ] Tests create a session, restore it in a subsequent request, and verify attributes.
- [ ] Logout, expiration, and required repository behaviors are tested.
- [ ] Multiple contexts/instances are tested if the module requires shared sessions.
- [ ] Containers stay alive long enough for every `ApplicationContext` using them.
- [ ] Contexts/connection pools close before containers stop.
- [ ] Cleanup does not delete data from tests running in parallel.
- [ ] Startup logs, readiness, and backend errors are verified.
- [ ] CI has a Docker-compatible runtime and necessary permissions for Testcontainers.

## 25. Practical Implementation Workflow

1. Choose the backend matching the production repository: PostgreSQL/MySQL for JDBC or Redis for the Redis repository.
2. Declare Testcontainers modules and align versions via the BOM.
3. Create a static container per class or a singleton per test suite based on Spring context lifetime.
4. Supply connection details via `@ServiceConnection` if supported; otherwise use `@DynamicPropertySource`.
5. Configure schema, namespace, timeout, and serializer according to the test objective.
6. Run a session round-trip through real requests.
7. Test expiration, logout, and indexes/events if those features are in scope.
8. Run multi-instance and parallel tests when needed.
9. Close contexts, pools, and containers, and clean up data according to the chosen lifecycle.
10. Rerun individual test classes and the full suite to detect ordering dependencies.

Testcontainers brings integration tests closer to the operational environment, but they are only reliable when connection details come from actual containers, resource lifecycles match Spring contexts, and data is isolated. `@DynamicPropertySource` offers flexible dynamic configuration; `@ServiceConnection` reduces boilerplate for Spring Boot-supported services. Both require a clear strategy for startup, context caching, cleanup, and shutdown so Spring Session tests are reproducible on both developer machines and CI.

## References

- Testcontainers for Java – JUnit 5: https://java.testcontainers.org/test_framework_integration/junit_5/
- Testcontainers for Java – Container lifecycle: https://java.testcontainers.org/test_framework_integration/manual_lifecycle_control/
- Spring Framework – DynamicPropertySource: https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html
- Spring Boot – Testcontainers and service connections: https://docs.spring.io/spring-boot/reference/testing/testcontainers.html
- Spring Session – JDBC configuration: https://docs.spring.io/spring-session/reference/configuration/jdbc.html
- Spring Session – Redis configuration: https://docs.spring.io/spring-session/reference/configuration/redis.html
