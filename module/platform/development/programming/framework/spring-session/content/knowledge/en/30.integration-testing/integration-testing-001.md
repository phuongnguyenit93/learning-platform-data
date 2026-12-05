# Using Redis and a Test Database Close to the Deployment Environment

Spring Session stores sessions in a repository outside the application process, typically Redis or JDBC. Therefore, a test that only uses `MockHttpSession`, a mocked repository, or an in-memory H2 database can verify controller logic but cannot prove the serializer, TTL, cookies, SQL schema, indexes, transactions, and behavior when multiple instances access the store concurrently.

Reliable integration testing should use a real Redis instance and a real database management system in an isolated environment, usually launched with Testcontainers. Image versions, configuration, schema, encoding, and connection settings should be close to production. The goal is to reproduce the real boundaries between the application, Spring Session, cookies, and the data store, while keeping test data independent so tests can run repeatably.

## 1. Why Are Real Redis and Database Instances Needed?

Different test levels catch different types of bugs:

| Testing approach | Detects well | Does not fully prove |
|---|---|---|
| Unit test with mocked repository | Business logic, control-flow branches | Serialization, SQL, TTL, and store communication |
| MockMvc with `MockHttpSession` | MVC mapping, status codes, validation, part of the security flow | Cookie resolver and real Spring Session repository if the filter/repository is bypassed |
| In-memory H2 | Some basic SQL and transactions | Dialect, collation, locking, indexes, and production DB behavior that differs from H2 |
| Redis/database via Testcontainers | Repository integration, serializer, TTL, schema, queries, and cookies through filters | Does not on its own represent full network topology, HA, production load, or failure domains |
| Production-like staging environment | Deployment, proxy, topology, and multi-node load | Does not replace fast, repeatable, and isolated tests in CI |

A real Redis instance helps verify keys, serialization, expiration, namespaces, and repository commands. A database from the same family as production helps verify SQL, column types, indexes, transactions, and migrations. Testcontainers creates these services for the test lifecycle, avoiding reliance on a shared development Redis/database instance across the team.

## 2. Principles for Selecting a Test Environment

An integration environment should match production in factors that can change the outcome:

- Same database engine and major version as production, for example PostgreSQL 16 if production uses PostgreSQL 16.
- Same Redis major/minor version appropriate for production, especially when relying on specific commands, modules, or expiration notifications.
- Same versions of Spring Boot, Spring Session, Spring Data Redis, JDBC driver, and serializer.
- Same schema migrations, indexes, constraints, collation, and timezone.
- Same transaction manager type, isolation level, and connection pool configuration where relevant.
- Same Redis namespace, cookie serializer, and session timeout as the application configuration.
- Use TLS/ACL configuration in a dedicated test environment when connection security needs verification.

You do not need to duplicate every production parameter in every test. You need to accurately reproduce the characteristics that affect the behavior under test while documenting any remaining differences.

## 3. Testcontainers for Creating Isolated Services

Testcontainers starts Redis or database containers when tests begin and stops them according to the configured lifecycle. JUnit 5 integrates via `@Testcontainers` and `@Container`.

Example Maven dependencies (choose Testcontainers versions compatible with the project's BOM and JDK):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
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
```

Redis can be run using `GenericContainer` if the project does not use a dedicated Redis module:

```java
@Container
static final GenericContainer<?> redis =
        new GenericContainer<>(DockerImageName.parse("redis:7.2-alpine"))
                .withExposedPorts(6379);
```

In CI, pin specific image versions; for strict reproducibility requirements, pin digests as well. Do not use the `latest` tag, because the image can change without any change to the test source code.

### Example Test Class Using Redis and PostgreSQL

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
abstract class SessionStoreIntegrationTestBase {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("session_test")
                    .withUsername("test_user")
                    .withPassword("test_password");

    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>(DockerImageName.parse("redis:7.2-alpine"))
                    .withExposedPorts(6379);

    @DynamicPropertySource
    static void registerProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port", redis::getFirstMappedPort);
    }
}
```

This is an illustrative base class for supplying dynamic endpoints. In a real project, Redis and JDBC tests should usually be separated into distinct contexts/classes, each selecting the appropriate `spring.session.store-type`. Do not enable two repository implementations simultaneously in the same application context if auto-configuration does not clearly determine which store is used.

`@DynamicPropertySource` registers values after the containers have started. Tests should not hardcode `localhost:6379` or a fixed database port because Testcontainers typically maps random ports.

## 4. Separating Redis and JDBC Tests

If the application supports both Redis and JDBC, there should be two independent groups of integration tests:

| Group | Selected store | Components to verify |
|---|---|---|
| Redis session tests | `spring.session.store-type=redis` | Redis repository, serializer, namespace, TTL, and indexes |
| JDBC session tests | `spring.session.store-type=jdbc` | JDBC repository, schema, SQL, transactions, indexes, and cleanup |

Example configuration for Redis tests:

```properties
spring.session.store-type=redis
spring.session.redis.namespace=integration-test:sessions
spring.session.timeout=30m
```

And JDBC tests:

```properties
spring.session.store-type=jdbc
spring.session.jdbc.initialize-schema=always
spring.session.timeout=30m
```

`initialize-schema=always` can be suitable for a newly created database container in tests. If production uses Flyway or Liquibase, there should be tests running the application's actual migrations and typically disabling schema auto-initialization so two mechanisms do not manage DDL at the same time. Property names may vary by Spring Boot/Spring Session version; verify the configuration metadata for your project's version.

Do not rely on the presence of `spring-session-data-redis` or `spring-session-jdbc` on the classpath to conclude which store is active. Check the auto-configuration report or repository bean in tests if there is a risk of selecting the wrong implementation.

## 5. Testing JDBC with a Production-Like Schema

The JDBC repository requires session and attribute tables matching the schema of the exact Spring Session version. When the production database is PostgreSQL, run tests against PostgreSQL rather than H2 alone.

Differences that can cause H2 tests to pass while production fails:

- Column types and length limits for `SESSION_ID`, `PRINCIPAL_NAME`, or attribute names.
- String comparison/collation rules and case sensitivity.
- Primary keys, unique constraints, and foreign keys.
- Indexes and execution plans.
- How the database locks rows and handles concurrent transactions.
- SQL dialect, timestamp precision, and timezone.
- Isolation levels, deadlocks, and retry behavior.

### Using Real Migrations

If production uses Flyway, tests should run the same migration scripts:

```properties
spring.flyway.enabled=true
spring.session.jdbc.initialize-schema=never
```

Migrations must create the exact Spring Session tables and indexes expected by the application. If using official Spring Session schema scripts for test initialization, ensure the scripts match the dependency version. Do not copy a schema from a different version and treat it as a production-like test.

### Checking Indexes and Queries

Queries typically require indexes on session ID and expiry; if principal lookup is used, a corresponding principal index is required. Integration tests can verify that migrations create indexes and execute repository queries against a real database. For performance-sensitive paths, inspect `EXPLAIN`/execution plans using a production-like database.

Do not add indexes to the production schema solely to make a test pass. Evaluate actual queries, execution plans, and write overhead before changing migrations.

## 6. Testing the Redis Repository and Serializer

Redis integration tests should verify:

- Sessions are stored with the correct ID and namespace.
- Attributes can be serialized and deserialized across requests.
- Attribute changes are persisted according to `SaveMode`/`FlushMode`.
- Session timeout is reflected in TTL according to repository semantics.
- Logout/invalidate prevents the session from being loaded again.
- Principal index works if the application uses that feature.
- Multiple application contexts/nodes can read the same session when configured identically.
- Legacy data and the current serializer are compatible during a rollout if required.

Do not just check whether a key exists with a single Redis command. Send requests through the Spring Session filter, then read the session back via the repository or a subsequent request. This verifies serialization, the cookie resolver, and the lifecycle together.

If production uses Redis ACLs, TLS, Sentinel, or Cluster, a standalone Redis container only verifies basic repository behavior. Additional tests are needed for topology and connection security if the application depends on those features.

## 7. Round-Trip Testing via HTTP Cookies

A high-value test creates a session in the first request, receives the cookie, and sends that cookie in a second request to read the attribute. For example, a test-only controller or test-profile endpoint can write and read an attribute.

```java
@RestController
class SessionProbeController {

    @PostMapping("/test/session")
    String write(HttpSession session,
                 @RequestParam String value) {
        session.setAttribute("probe", value);
        return "stored";
    }

    @GetMapping("/test/session")
    String read(HttpSession session) {
        return (String) session.getAttribute("probe");
    }
}
```

Test using MockMvc through the Spring Session filter:

```java
MvcResult created = mockMvc.perform(post("/test/session")
        .with(csrf())
        .param("value", "redis-round-trip"))
    .andExpect(status().isOk())
    .andReturn();

Cookie sessionCookie = created.getResponse().getCookie("APPSESSION");
assertThat(sessionCookie).isNotNull();

mockMvc.perform(get("/test/session").cookie(sessionCookie))
    .andExpect(status().isOk())
    .andExpect(content().string("redis-round-trip"));
```

This example assumes the cookie serializer is configured with the name `APPSESSION`, the endpoint only exists in the test profile, and Spring Security CSRF is enabled. If the test does not use CSRF, adjust it to match the actual configuration rather than disabling protection just to make the test run.

The key point is that the second request sends the cookie issued by the first response. Do not pass the same `MockHttpSession` object directly if the goal is to verify cookies and the real repository; doing so can bypass the serialization/lookup path used in production.

## 8. Testing TTL and Expiration

Session timeout must be verified at both the API and store levels. You can set a short timeout in a test, create a session, confirm it still exists, wait until it expires, and confirm the repository no longer returns a valid session.

General testing example:

```java
session.setMaxInactiveInterval(Duration.ofSeconds(2));
repository.save(session);

assertThat(repository.findById(session.getId())).isNotNull();

await().atMost(Duration.ofSeconds(8))
        .untilAsserted(() ->
                assertThat(repository.findById(session.getId())).isNull());
```

This example uses Awaitility for polling instead of a fixed `Thread.sleep`. Repository timeout/TTL must be configured appropriately; `setMaxInactiveInterval` may be stored according to the implementation's semantics. A Redis key may still exist very briefly after TTL due to asynchronous expiration handling; a JDBC row may only be physically deleted when cleanup runs. What must be verified is that the repository rejects expired sessions according to its contract.

To inspect Redis TTL, you can read the key's TTL in tests if the key layout is a known implementation detail. Do not write assertions that depend on internal key names that may be unstable across versions when the test's goal is public API behavior.

For JDBC, test both expiry metadata and the cleanup job separately. Do not use a few-second timeout test to infer exact production deletion lag if cleanup runs on a minute-level schedule.

## 9. Isolating Data Between Tests

Sharing a container across multiple tests saves time, but session data must be isolated. If an earlier test creates a session and does not clean it up, a subsequent test may read stale data or fail intermittently.

Options:

- Use a separate Redis namespace per test class or suite.
- Use a separate database/schema per test suite.
- Delete test data during teardown using repository APIs or controlled SQL cleanup.
- Generate a unique random principal/session ID per test.
- Launch a fresh container per test when isolation is more important than speed.

Do not run `FLUSHALL` on a Redis instance shared with other tests or a dev environment. If using `FLUSHDB`, apply it only to a dedicated Redis database/container owned by that test.

For JDBC, cleanup must delete from the attributes table before the session table if cascade delete is not configured. The SQL example below illustrates the structure; adjust table/column names to match the actual schema:

```sql
DELETE FROM SPRING_SESSION_ATTRIBUTES;
DELETE FROM SPRING_SESSION;
```

If tests run in parallel, full-table cleanup can delete sessions belonging to other tests. Use separate schemas/databases, namespaces, or known session IDs; avoid global cleanup when multiple tests share a store.

## 10. Transactional Tests and Committed Data

Some Spring tests use `@Transactional` and roll back after each test. Be careful: test transaction rollback may not cover session repository operations if Spring Session uses a different transaction boundary/connection, or if the test is verifying commit behavior through real requests.

For JDBC repository tests, identify the actual transaction manager and propagation behavior. For HTTP integration tests, the request may run on a different thread/transaction than the test thread. Do not assume `@Transactional` on a test method will roll back all session changes created by a request.

Recommended practices:

- Use a dedicated database/container for the test suite.
- Clean up data via the repository or SQL in a controlled teardown.
- Include tests that verify data is actually committed and readable from subsequent connections/requests.
- Do not wrap HTTP tests in a rolled-back transaction and conclude that repository commit behavior has been verified.

## 11. Testing Multiple Nodes Sharing One Store

To verify that Spring Session supports multiple instances, you can run two application contexts or two server instances pointing to the same Redis/JDBC container.

Scenario:

1. Send a login or session-creation request to node A.
2. Extract the session cookie from response A.
3. Send a request with the same cookie to node B.
4. Confirm B can read the expected attributes and `SecurityContext`.
5. Update an attribute on B.
6. Send the next request to A and verify the data according to repository semantics.
7. Log out or delete the session on A.
8. Resend the old cookie to B and confirm the session is no longer valid.

Both contexts must use the same cookie serializer, namespace/schema, serializer, and store. Do not rely on sticky sessions to make the test pass; the goal is to prove any node can read data persisted in the shared repository.

Testing two contexts in the same JVM does not fully simulate network/process isolation, but it can catch many configuration errors. For high deployment risk, run two separate application processes/containers in the test environment.

## 12. Testing Schema and Migrations

JDBC tests should start from an empty database and run all migrations just like production. This catches migrations missing tables, having wrong data types, missing indexes, or depending on pre-existing database state.

Scenarios to cover:

- Creating the schema from scratch on a database container.
- Upgrading from the previous schema version to the new schema.
- Confirming session and attribute tables are compatible with the repository dependency.
- Checking principal/expiry/session ID indexes if required.
- Verifying migrations are repeatable according to the migration tool.
- Ensuring the application does not attempt to run DDL concurrently across all production nodes.

If Spring Session provides dialect-specific schema scripts, use the script matching the exact dialect and version. If the schema is managed by custom migrations, include those scripts in tests. Do not rely only on H2 because it may accept SQL or data types that the production database rejects.

## 13. Testing Connection Failures and Recovery

Testcontainers allows stopping/restarting containers or severing connections in certain scenarios. You can test:

- Redis/database unavailable when a request loads a session.
- Store losing connection during save at the end of a request.
- Connection pool timeout or database restart.
- Bounded retries without creating duplicate sessions.
- Requests after store recovery being able to load still-valid sessions.
- Store errors not being swallowed to return a false success response.

Do not turn every store error into an anonymous session without a clear policy. For security-sensitive applications, if a session cannot be verified, the system should usually fail closed or return an appropriate service error rather than granting access as authenticated.

A test that stops a container may not accurately model Sentinel/Cluster failover or network partitions. Document limitations clearly and add specialized tests if production relies on those topologies.

## 14. Test Profiles and Preventing Configuration Leakage to Production

Test settings should live in `src/test/resources` or Testcontainers configuration. Never commit real passwords or production endpoints. Test profiles must never be enabled automatically in production artifacts.

Key rules:

- Do not use shared dev Redis/databases for CI tests.
- Never allow tests to delete data outside their own container.
- Never let `initialize-schema=always` apply DDL to a production database.
- Use random test credentials or credentials that exist only inside the container.
- Use version-pinned images downloadable from a controlled internal registry.
- Restrict SQL/Redis logging if logs could contain session IDs or serialized data.
- Clean up containers after tests and ensure no orphan processes remain after CI jobs.

## 15. Choosing the Right Level of Testing

You do not need to start both Redis and PostgreSQL for every test. Separate tests by objective:

| Objective | Suitable test |
|---|---|
| Store-independent controller logic | Unit test or MockMvc with mocks |
| Security filter and cookie flow | MockMvc through the filter chain with a Spring Session repository |
| Redis serializer/TTL/namespace | Testcontainers Redis |
| JDBC schema/queries/transactions | Testcontainers production-like database |
| Cross-node session sharing | Two contexts/processes sharing one store |
| Failover, latency, and pool exhaustion | Dedicated integration/performance tests |

Fast tests remain valuable, but they do not replace real repository tests. Conversely, a heavy Testcontainers suite does not need to run for every unit test, as it slows feedback and increases CI cost.

## 16. Example Test Suite Structure

A maintainable structure can look like this:

```text
src/test/java/
  .../session/
    SessionMvcTest.java
    RedisSessionIntegrationTest.java
    JdbcSessionIntegrationTest.java
    SessionExpirationIntegrationTest.java
    MultiNodeSessionIntegrationTest.java
    SessionStoreFailureIntegrationTest.java
src/test/resources/
  application-redis-test.properties
  application-jdbc-test.properties
  db/migration/
```

Filenames are suggestions only. What matters is clearly separating objectives, stores, and integration levels. Tests can share an abstract Testcontainers fixture as long as it does not mix Spring context caches or test data.

## 17. Common Pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| Test passes with H2 but fails on production DB | Different dialect, collation, types, or locking | Use Testcontainers with the same DB family/version |
| Test cannot find session after first request | Bypassed `SessionRepositoryFilter` or cookie was not sent | Check filter registration and `Set-Cookie` |
| Test depends on a fixed port | Container ports are mapped dynamically | Use `getMappedPort` via `@DynamicPropertySource` |
| Redis test reads stale data | Shared namespace/database and missing cleanup | Use a dedicated namespace or dedicated container |
| JDBC test fails intermittently with duplicate key | Shared test data or cleanup race | Isolate schema/IDs and avoid parallel full-table cleanup |
| Flaky TTL test | Using fixed sleep and assuming physical deletion timing | Poll with timeout; verify repository semantics |
| Migration test passes but production fails | Test used auto-init schema instead of real migrations | Run exact production migrations on the container |
| Test transaction rolls back but session still exists | Request/repository uses a different transaction | Clean store explicitly and test commit via next request |
| Multi-node test passes due to sticky sessions | Client always hits the same instance | Alternate requests between A/B and use a shared store |
| CI fails to start containers | Docker runtime or Docker permissions not ready | Check runner environment and Testcontainers logs |

## 18. Pre-Merge Checklist

- Pin Redis and database image versions close to production.
- Use Testcontainers instead of shared dev services.
- Select the exact `spring.session.store-type` in each test context.
- Run production schema migrations against the database container.
- Test Redis serializer, namespace, and TTL.
- Test JDBC SQL, indexes, transactions, and cleanup.
- Resend real session cookies across requests to verify round-trips.
- Confirm requests pass through `SessionRepositoryFilter`.
- Test invalidation/logout and session expiration.
- Test two nodes/contexts sharing one store if the application runs multiple instances.
- Isolate test data and avoid `FLUSHALL`/full-table cleanup on shared stores.
- Include connection failure and recovery tests if operational requirements call for them.
- Keep production credentials and endpoints out of test configs.
- Document differences between test containers and production topology.

Testing against Redis and a database close to the deployment environment exercises what mocks cannot prove: serializers, TTL, cookies, SQL dialects, schemas, indexes, transactions, and cross-node session sharing. Testcontainers provides isolated services, while configuration and migrations should align with production versions. Combining cookie round-trip tests, store-specific tests, multi-node tests, and connection-failure tests produces reliable evidence for Spring Session prior to deployment.
