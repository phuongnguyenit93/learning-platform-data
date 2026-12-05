# Isolating Namespaces and Test Data Across Test Cases

Spring Session stores session state outside the memory of a single request, typically in Redis or JDBC. Because data outlives a single test method and can be accessed by multiple application instances, tests risk accidentally reading sessions created by a previous test. Two test cases may share the same cookie, principal, namespace, or session table; when that happens, outcomes depend on execution order, parallel execution, or re-runs after failures.

Test isolation must be designed across multiple layers: datastore, Spring Session namespace, test identity, cookie/session IDs, auxiliary data, and cleanup. A dedicated namespace separates keys across test groups in Redis; a separate schema or database isolates JDBC data. Within a single namespace, each test still needs its own principal and session ID, and must delete the data it created. `@Transactional` or `@DirtiesContext` does not automatically clean up all session data in Redis/JDBC.

## 1. Why do sessions cause tests to depend on each other?

In tests without Spring Session, a `MockHttpSession` may live solely in test memory. When Spring Session is enabled, `SessionRepositoryFilter` changes how `HttpSession` is saved and restored. Responses can emit a cookie containing a session ID; subsequent requests use that cookie to load the session from Redis/JDBC.

If test A creates a session and finishes without deleting it, test B can accidentally:

- Restore test A's authenticated `SecurityContext`.
- Read a cart, workflow, or attributes left behind by test A.
- Observe a higher session count than expected when testing concurrent login limits.
- Fail when expecting a principal with no existing session.
- Overwrite attributes or delete a session currently used by another test.
- Depend on execution order, passing in isolation but failing when running the whole suite.

This problem appears even more readily when tests run in parallel, when Maven/Gradle forks multiple JVMs, or when multiple CI pipelines share a common Redis/database instance.

## 2. Distinguishing layers of isolation

No single measure handles every kind of test leakage. Distinguish these layers:

| Layer | What needs to be isolated? | Common approach |
|---|---|---|
| Infrastructure | Test Redis/database from other environments | Testcontainers or dedicated test instances |
| Namespace/schema | Spring Session keys or tables for a test group | Dedicated Redis namespace; dedicated JDBC schema/database/table |
| Test identity | Principal, session, and business data per case | Unique UUID/prefix per test |
| Cookie/client | Session IDs and cookie jars between tests | Create a fresh client; avoid static shared cookies |
| Application context | Beans, filters, caches, and security state in the JVM | Consistently configured test contexts; close/rebuild when needed |
| Cleanup | Residual data after tests | Delete sessions by ID/principal and clean up auxiliary data |

Namespaces separate data by group but do not replace test identity. A namespace shared across an entire suite can still hold sessions from many tests; therefore, unique identifiers and explicit cleanup are still required.

## 3. Spring Session Redis namespaces

Spring Session Redis typically prepends a namespace to session keys. The common default namespace is `spring:session`. You can change it via the `redisNamespace` attribute of the annotation configuration or the corresponding Spring Boot property.

Example Servlet configuration:

```java
@Configuration
@EnableRedisHttpSession(
        redisNamespace = "test:servlet-session",
        maxInactiveIntervalInSeconds = 600)
class TestSessionConfiguration {
}
```

With Spring Boot, you can set properties in test configuration:

```properties
spring.session.redis.namespace=test:servlet-session
spring.session.timeout=10m
```

Property names and how auto-configuration applies should be checked against your Spring Boot/Spring Session version. If the application declares `@EnableRedisHttpSession` itself, inspect both annotation configuration and properties so you do not assume a property overrides an explicit configuration bean.

A namespace creates a key prefix for Spring Session. For example, a suite's session data might live under `test:servlet-session:*`, while another application uses `app:session:*`. Never use the production namespace in automated tests.

A namespace is only key partitioning. It is not an independent security boundary: a process with broad Redis permissions can still read/delete keys in another namespace. Use Redis ACLs, network isolation, and dedicated instances when strict isolation across environments or tenants is required.

## 4. Separating namespaces by suite, class, and test method

Choose the namespace granularity based on how Spring contexts are created and cached:

- **Per suite:** easy to manage, using one namespace per test run; each test method still uses a unique principal/session ID and cleans up.
- **Per test class:** reduces collisions across test groups, suitable when each class has distinct configuration or datasets.
- **Per test method:** stronger isolation, but requires initializing a context/repository with a new namespace per method or using dedicated infrastructure. This can slow down the suite and interact with the Spring TestContext cache.

Do not assume a dynamic property is re-evaluated for every test method. `@DynamicPropertySource` typically supplies properties when Spring TestContext builds the context; if the context is cached, the same namespace value continues across multiple methods. Generating a UUID string inside a test method and expecting already-initialized beans to switch namespaces automatically does not work.

A simple option is a fixed namespace per class, paired with a unique principal and cleanup after each method. When per-method namespaces are genuinely necessary, build an explicit context with a clear lifecycle or initialize the repository/connection directly in the test fixture.

## 5. Testcontainers for a suite-dedicated Redis

Testcontainers can start a dedicated Redis instance for the test suite. This avoids relying on a developer's local Redis or a shared CI Redis.

Example with JUnit 5 and Spring Boot:

```java
@SpringBootTest
@Testcontainers
class SessionRepositoryIntegrationTests {

    @Container
    static final GenericContainer<?> REDIS =
            new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
                    .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", REDIS::getHost);
        registry.add("spring.data.redis.port", () ->
                REDIS.getMappedPort(6379));
        registry.add("spring.session.redis.namespace", () ->
                "test:servlet-session");
    }
}
```

The example uses `spring.data.redis.*` properties from newer Spring Boot versions; older projects may use the `spring.redis.*` prefix. Use the exact Testcontainers dependencies and APIs in your project. If the application uses reactive Redis, configure the matching reactive connection factory as well.

A static container usually lives at class or suite scope depending on lifecycle management. You do not need a new Redis container per test method if test identities and cleanup already guarantee independence. One container per suite usually balances speed and isolation.

If multiple CI JVMs/forks share one Redis test service instead of dedicated containers, include a build ID/fork ID component in the namespace so processes do not collide on data.

## 6. Separating JDBC session data

With Spring Session JDBC, data typically lives in the `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES` tables. Applications or test suites sharing a database can collide if they share the same table and session IDs.

Common isolation strategies:

1. Use a separate database per suite or per CI job.
2. Use a separate schema per suite if the database supports schemas.
3. Use a distinct table name configured via `spring.session.jdbc.table-name` or the corresponding version configuration API.
4. Share a test table, but use unique principals/session IDs and clean up by ID.

Illustrative property example:

```properties
spring.session.jdbc.initialize-schema=always
spring.session.jdbc.table-name=TEST_SESSION
spring.session.timeout=10m
```

Check the schema script for your exact version to see how both the attributes table and related constraints/indexes are created. If you rename the table, verify the repository uses the matching name for secondary tables; do not create only the primary metadata table while missing the attributes table.

Never run automated tests against a production database or a shared database holding real data. Use dedicated credentials, least-privilege permissions, and a schema created for tests. If the database does not support separate schemas, use a separate database/container or table name as supported by the repository.

## 7. Why is @Transactional not enough to clean up sessions?

Transaction rollback is a good way to isolate business data when all operations run within the same transaction. However, you cannot assume Spring Session writes participate in the test's transaction:

- Redis does not participate in the test's JDBC transaction.
- Real HTTP requests may execute on a different thread/transaction than the test method.
- Sessions are often saved when the filter flushes or the response completes.
- Repositories may use separate transactions/connections depending on configuration.
- Cleanup, expiration, or event operations may run outside the test's transaction.

With JDBC, some repository operations may join an active transaction in specific configurations, but relying on `@Transactional` alone is not enough to prove that. Test with the real repository and read back data after rollback to confirm semantics. With Redis, explicit cleanup or isolated infrastructure is required.

Use transaction rollback for business data where appropriate, while maintaining a separate strategy for the session store. Never rely on a single annotation to manage the lifecycle of external state.

## 8. Using unique principals and test IDs

Even when the whole suite shares one namespace, each test should generate non-colliding identifiers:

```java
String testRunId = UUID.randomUUID().toString();
String principal = "test-user-" + testRunId;
String cartId = "test-cart-" + testRunId;
```

Do not use a fixed principal like `alice` for every test if the repository indexes by principal and tests run in parallel. One test could delete all sessions for `alice` while another test is asserting session counts.

For CI, you can include build ID, fork ID, or worker ID in the prefix:

```text
test:<build-id>:<fork-id>:<test-class>:<test-id>
```

Avoid putting real emails or personal data in test principals. Use synthetic data and IDs containing no real identifying information.

## 9. Tracking session IDs created by tests

To clean up accurately, record the session IDs created by the test. In HTTP tests, the ID is usually returned via `Set-Cookie`; the test client must hold the cookie within that test's scope.

Example with `MockMvc`:

```java
MvcResult result = mockMvc.perform(post("/login")
                .param("username", testUsername)
                .param("password", testPassword)
                .with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andReturn();

Cookie sessionCookie = result.getResponse().getCookie("SESSION");
assertThat(sessionCookie).isNotNull();
String sessionId = sessionCookie.getValue();
```

The cookie name must match the configured `DefaultCookieSerializer`; some applications use `JSESSIONID` or a custom name. If a test invokes only the controller without going through the filter chain, it may fail to exercise real session persistence/cookie behavior.

Do not store session IDs in long-lived test logs or CI reports unnecessarily. Keep the ID in memory for cleanup, then drop references when the test ends.

## 10. Cleaning up sessions with the repository API

When you know the session ID, delete that exact session via the repository:

```java
@Autowired
SessionRepository<? extends Session> sessionRepository;

void deleteSession(String sessionId) {
    if (sessionId != null) {
        sessionRepository.deleteById(sessionId);
    }
}
```

The snippet illustrates injection; exact generic types may need adjustment to match the application's repository bean. Invoke cleanup in `@AfterEach` or fixture teardown, even when an assertion fails. Use `try/finally` or a JUnit extension to guarantee cleanup always runs.

If the repository supports `FindByIndexNameSessionRepository`, you can look up sessions by the unique test principal and delete all IDs for that principal:

```java
@Autowired
FindByIndexNameSessionRepository<? extends Session> indexedRepository;

void deleteSessionsForTestPrincipal(String principal) {
    indexedRepository.findByPrincipalName(principal)
            .keySet()
            .forEach(indexedRepository::deleteById);
}
```

Use only the principal created by the current test. Never run a delete by a shared principal that another test might be using.

If the test uses a repository that does not support principal indexing, record the session ID in the fixture as soon as it is created and delete each ID individually. Never scan the entire session store just to clean up one test.

## 11. Never run FLUSHDB or FLUSHALL on a shared store

`FLUSHDB` deletes every key in the current Redis logical database; `FLUSHALL` deletes keys across all logical databases. Both commands can wipe data belonging to other tests or other applications if Redis is shared.

Consider whole-database wipe commands only when a Redis container is created exclusively for that single test suite, has no other consumers, and the container lifecycle guarantees destruction after tests. Even then, destroying or recreating the container is usually cleaner.

With a shared Redis, cleanup must be scoped to the namespace or session IDs. If prefix deletion is ever needed, use batched `SCAN` and verify the pattern belongs exclusively to the current test; avoid `KEYS *` in loaded environments. The repository API remains the preferred option because it understands session structures and secondary metadata.

With JDBC, never execute `DELETE FROM SPRING_SESSION` on a shared database. It can delete sessions of other tests or real users. If you need to truncate tables, do so only in a dedicated test database/schema with no other consumers.

## 12. Isolating cookie jars and clients between tests

A session ID cookie is client-side state. Sharing a static HTTP client or cookie jar across tests can cause a later test to send the previous test's session.

Principles:

- Create a new client/cookie jar per test method or per test user.
- Never hold session cookies in static fields or singleton test fixtures.
- When testing logout, keep a copy of the old cookie to verify the server rejects the revoked ID; do not accidentally rely on a cookie jar that automatically discards the cookie, which defeats the check.
- With `MockMvc`, pass cookies explicitly to the requests under test and do not share `MockHttpSession` across tests.
- With real HTTP clients, disable or reset cookie stores between tests.
- Confirm the `Set-Cookie` deletion response matches the exact name, domain, and path.

An isolated cookie jar does not delete the session in the repository. Conversely, deleting the session in the repository does not automatically clear cookies in another client. Both layers must be handled.

## 13. Context caching and @DirtiesContext

Spring TestContext caches `ApplicationContext` instances to speed up suites. Multiple test classes with identical configuration can share the same context, beans, filters, and repository. This is not necessarily a problem as long as test data is isolated.

`@DirtiesContext` marks the context to be closed and recreated for the next test. It is useful when a test mutates a singleton bean or context configuration irreversibly. However, closing the context does not automatically delete data already written to Redis or JDBC. External session data can outlive destroyed beans.

Do not use `@DirtiesContext` as a default session cleanup mechanism. Use it for `ApplicationContext` state; use the repository API, isolated namespaces/schemas, or container lifecycles for external state.

## 14. Running tests in parallel safely

Parallel test execution must avoid both data collisions and cleanup collisions:

1. Dedicated namespace per suite/fork or dedicated test store.
2. Unique principal and session ID per test.
3. Independent cookie jars.
4. Cleanup deleting only IDs/principals owned by the current test.
5. No shared hardcoded test accounts for tests verifying session counts or logout-all.
6. No dynamic namespace changes inside an already-cached context.
7. Use locks/serial execution for tests genuinely mutating singleton/global configuration.
8. Set timeouts on cleanup and wait for repository operations to finish before exiting the test.

If a test verifies a limit such as "one session per user", two tests running in parallel with the same principal will produce non-deterministic results. Use separate principals or mark those tests to run sequentially in an isolated environment.

## 15. Test isolation for Redis and JDBC

| Characteristic | Redis | JDBC |
|---|---|---|
| Separating test groups | Dedicated `redisNamespace` | Dedicated database/schema/table |
| Identifying each test | Unique principal and session ID | Unique principal and session ID |
| Cleanup | Repository `deleteById`; prefix key deletion only in dedicated test environments | Repository `deleteById`; clean up secondary tables in dedicated schema |
| Transaction rollback | Not rolled back by JDBC transactions | Effective only if session operations actually join the test transaction |
| Specific risks | `FLUSHDB`, keyspace and TTL persisting after tests | Attributes table, FKs, cleanup jobs, and table name mismatches |
| Integration testing | Dedicated Redis container | Dedicated database container/schema close to production |

With Redis, verify TTLs and expiration markers if the indexed implementation uses them. With JDBC, verify both metadata and attributes are deleted; if you delete only the primary table while missing the attributes table, test data can remain or constraints can fail.

## 16. Example JUnit fixture for principal and session cleanup

A fixture can generate a unique principal and clean up all of its sessions after the test:

```java
@SpringBootTest
class SessionIsolationTests {

    @Autowired
    FindByIndexNameSessionRepository<? extends Session> sessions;

    private String testPrincipal;

    @BeforeEach
    void setUp() {
        testPrincipal = "test-user-" + UUID.randomUUID();
    }

    @AfterEach
    void tearDown() {
        sessions.findByPrincipalName(testPrincipal)
                .keySet()
                .forEach(sessions::deleteById);
    }
}
```

The example assumes the repository in use supports principal indexing and the test authentication flow actually records the principal in the session. If a test creates a session without a `SecurityContext`/index, track the ID directly instead of expecting `findByPrincipalName` to find it.

In tests where cleanup might throw an exception, ensure teardown errors do not mask the original assertion failure. You can collect cleanup failures and attach them as suppressed exceptions or use a resource-managing extension.

## 17. Testing namespace isolation between two applications

A test can prove that two namespaces do not see each other's sessions even when sharing a single Redis container:

1. Start context A with namespace `test:app-a`.
2. Start context B with namespace `test:app-b`.
3. Log in/create a session through A and capture cookie A.
4. Send cookie A to B.
5. Confirm B does not restore session A and treats the request as anonymous or creates a new session B per endpoint behavior.
6. Create a session through B and confirm A does not see that session.
7. Clean up sessions in each namespace using its respective repository.

When testing two contexts, ensure they genuinely use different namespaces. If Spring context caching reuses A's configuration beans for B, the test could accidentally test the same namespace. Inspect properties/configuration beans in each context and avoid mutating properties after a context has been created.

Namespace isolation does not mean Redis ACLs isolate the two applications. The test above only proves repository prefixes do not collide; Redis permissions must still be controlled separately.

## 18. Testing that data does not leak between two test methods

A useful regression check:

1. Test A creates a session with a unique principal and a marker attribute such as `ownerTestId`.
2. A finishes and cleans up the session.
3. Test B uses a new client without sending A's cookie.
4. B verifies it cannot find A's session by principal or session ID.
5. B creates its own session and verifies only B's data appears.

Do not use a generic marker value like `test-data`; use UUIDs to detect leaks accurately. When cleanup is missed, test B can detect the leftover session. Still, test B must stay isolated so it does not delete data belonging to a parallel test.

## 19. Test context and security state

A session can hold a `SecurityContext`. If tests share the same cookie or `MockHttpSession`, a later request can be authenticated as the principal from the previous test. This causes authorization tests to produce false results even when the test method created a new user.

Principles:

- Create a separate user/principal per test when testing session persistence.
- Delete session repository records after the test.
- Never reuse `MockHttpSession` across test methods.
- Use security test support to set up authentication for unit tests, but use the real login flow in integration tests verifying session persistence.
- Clear `SecurityContextHolder` if a test sets the `ThreadLocal` directly; Spring Security Test normally registers a listener to manage the context, but that does not replace cleaning up persisted sessions.
- Test logout with the old cookie ID rather than only clearing authentication in the test thread.

With WebFlux, the security context resides in the current publisher's Reactor Context; that is distinct from the `SecurityContext` persisted to `WebSession` via the repository. Clearing a test's Reactor Context does not delete the `WebSession` in Redis.

## 20. Cleanup jobs and test execution time

Spring Session may run cleanup/expiration tasks. Tests using very short timeouts can be affected by cleanup schedules, Redis expiration notifications, or schedulers. Do not assume physical keys vanish at the exact millisecond of the timeout.

For reliable tests:

- Assert the session is no longer valid via the repository/API before asserting the physical key was removed.
- If you must verify cleanup, wait for the eventual condition using bounded polling with a timeout.
- Do not use fixed `Thread.sleep` calls as proof that cleanup ran.
- Disable or adjust scheduled cleanup in tests only when the test is not verifying cleanup behavior itself.
- When testing real expiration, keep schedulers/notifications similar to production and allow reasonable latency.
- Clean up test data directly via the repository API after each test; do not wait for TTL expiration so the suite stays fast and independent.

## 21. Dangerous cleanup practices

| Practice | Risk | Safer alternative |
|---|---|---|
| `FLUSHALL` on shared Redis | Deletes sessions across every database/application | Dedicated Redis container or delete by test ID/namespace |
| `FLUSHDB` on shared database | Deletes other tests' data | Dedicated container or namespace-scoped cleanup |
| `DELETE FROM SPRING_SESSION` on shared DB | Deletes sessions of other tests/users | Dedicated database/schema/table or delete by session ID |
| Deleting by fixed principal | Deletes sessions of parallel tests | Unique principal UUID per test |
| Using only `@Transactional` | External Redis/session writes may not roll back | Explicit repository cleanup |
| Using only `@DirtiesContext` | Redis/JDBC data remains behind | Context lifecycle plus external state cleanup |
| Waiting only for TTL | Slow suite and scheduler-dependent | Repository delete after tests |
| Using a static cookie jar | Later test sends previous test's session | Per-test cookie jar |

## 22. Verifying suite independence

Beyond testing individual methods, verify the suite under different execution modes:

1. Run each test class individually.
2. Run the full suite in default order.
3. Re-run a test class multiple times.
4. Run tests in parallel if the project enables parallel execution.
5. Run across multiple CI forks/workers if configuration supports it.
6. Run tests after a previously failed build when external containers or services may still contain leftover data.
7. Check teardown behavior when a test fails mid-execution.

A truly isolated suite yields the same results regardless of execution order and never depends on leftover data from prior runs. If a test only passes when run alone, check namespaces, principals, cookie jars, context caching, and cleanup before raising timeouts or adding retries.

## 23. Spring Session test design checklist

| Question | Expected |
|---|---|
| Does the test use dedicated Redis/JDBC or a dedicated namespace/schema? | Yes |
| Does each test have its own principal and session ID? | Yes |
| Is a fresh cookie jar created per test? | Yes |
| Are session IDs tracked for cleanup? | Yes |
| Does cleanup run even when an assertion fails? | Yes |
| Does cleanup delete only data belonging to the current test? | Yes |
| Are `FLUSHDB`/`FLUSHALL` avoided on shared stores? | Yes |
| Are the rollback limits of `@Transactional` understood? | Yes |
| Is context caching distinguished from external session data? | Yes |
| Do parallel tests use isolated data? | Yes |
| Are sessions verified genuinely through filters/cookies/repository? | Yes |
| Is data verified absent after cleanup? | Yes |

## 24. Project implementation workflow

1. Choose a dedicated Redis/JDBC container or test service; never point tests at production stores.
2. Assign a dedicated Redis namespace or JDBC schema/table per suite/class.
3. Use a unique principal, session ID, and synthetic business data for every test.
4. Create a fresh HTTP client/cookie jar per test method.
5. Track created session IDs or principal indexes for cleanup.
6. Clean up sessions using `SessionRepository`/`FindByIndexNameSessionRepository` during teardown.
7. Do not rely on transaction rollback or `@DirtiesContext` to erase external session data.
8. Never run whole-store wipe commands on shared Redis/databases.
9. Test expiration/cleanup with observable conditions and bounded timeouts.
10. Run the suite in varying orders, in parallel, and across multiple CI workers to uncover leaks.

## 25. Official reference documentation

Properties and annotations vary by Spring Boot/Spring Session version. When configuring tests, consult the documentation for the exact release line in use:

- [Spring Session — Redis configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — JDBC configuration](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [Spring Boot — Application properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html)
- [Spring TestContext Framework — Context caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html)

Isolating namespaces and test data allows each test case to start from a predictable state and finish without leaving sessions behind for other cases. Use a dedicated Redis namespace or JDBC schema for partitioning, unique principals/session IDs and cookie jars to avoid collisions within the same partition, and then clean up via the repository API. Treat transaction rollback, context caching, and TTLs as mechanisms with their own distinct scopes; none of them alone replaces a complete strategy for isolating external session state.
