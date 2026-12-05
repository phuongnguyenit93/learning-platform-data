# Integration Testing Data Stores and Real Services with Testcontainers When Appropriate

In the **SPRING_CLOUD_SERVICE_BROKER** module, the broker coordinates multiple components: the Open Service Broker API (OSB API) HTTP layer, databases storing service instances and bindings, queues/workers for asynchronous operations, secret stores, and provider adapters calling infrastructure services. Unit tests can verify individual layer logic, but they are insufficient to catch discrepancies between real and mocked databases, migration bugs, invalid constraints, transaction races, or how services actually start up.

**Testcontainers** lets tests spin up real dependencies inside containers, use them during test runs, and clean them up afterward. For example, a broker can run integration tests against real PostgreSQL instead of H2, test RabbitMQ with a broker container, or start Redis to verify caching/locking. This verifies behavior closer to deployment environments without requiring manual installation of every service on developer machines.

Not every dependency should run inside a container for every test. For external cloud APIs, providers may charge fees, require credentials, or create long-lived resources; in such cases, a controlled HTTP stub or a dedicated sandbox integration test may fit better. The goal is choosing the right verification boundary: use containers for services that run reliably locally, mocks/stubs for external boundaries needing determinism, and controlled sandbox tests for behaviors emulators cannot fully mimic.

## 1. What Problem Does Testcontainers Solve?

Integration tests often require one or more running dependencies. Using a database pre-installed on a developer's machine ties results to local versions, configurations, stale data, and environment state. Using an in-memory database may fail to reflect production database behavior.

Testcontainers solves this by managing container lifecycles inside tests:

1. Tests declare the image and service configuration needed.
2. The test framework starts the container before tests needing that dependency execute.
3. The container exposes ports or network aliases to tests.
4. The application receives endpoints, usernames, passwords, and corresponding properties.
5. Tests issue requests through the real application.
6. After tests finish, containers are stopped and resources cleaned up.

For a service broker, this is useful for verifying:

- Repositories storing instances, bindings, and operations in a real database.
- Flyway or Liquibase migrations executing on the exact production engine.
- Unique constraints and transaction isolation preventing duplicate resources.
- Queues delivering messages and workers updating operation states.
- Redis locks or caches operating with real configuration.
- Provider adapters calling a service capable of running inside a container.
- OSB HTTP requests flowing through the real Spring application and persistence layer.

Testcontainers does not replace an entire integration environment. It supplies real dependencies within test scope, while verifying ingress, production TLS, cloud IAM, account quotas, or managed-provider-specific behavior may require separate environments.

## 2. Choosing the Right Boundary to Run Real Services

Before adding a container, identify what the test must prove. Do not boot every dependency for every test, as that slows suites down, complicates debugging, and adds unnecessary Docker coupling.

| Component | Appropriate Test Strategy | Reason |
|---|---|---|
| PostgreSQL/MySQL broker store | Testcontainers with real database | Verify SQL, migrations, constraints, transactions |
| Redis cache/lock | Redis container when Redis semantics matter | Verify TTLs, atomic commands, and locks |
| RabbitMQ/Kafka | Corresponding container | Verify topology, serialization, redelivery |
| HTTP provider API | WireMock or stub server | Reproducible and deterministic failure scenarios |
| Provider with reliable emulator | Emulator container if required behavior is supported | Test adapter without calling live cloud |
| Managed cloud service | Controlled sandbox integration test | Only real environments verify certain semantics |
| Kubernetes API | Kind or dedicated test cluster when needed | Verify RBAC, CRDs, controllers, and resource lifecycle |
| Secret manager | Fake/stub for basic unit/integration; dedicated sandbox for contracts | Avoid creating real secrets or needing broad permissions in routine suites |

A broker might use real PostgreSQL in most integration tests while mocking provider APIs to simulate timeouts, conflicts, and error responses. A smaller set of dedicated tests runs against a cloud sandbox to confirm real provider APIs. This balances speed, reliability, and cost.

## 3. Distinguishing Unit, Slice, Integration, and End-to-End Tests

Testcontainers usually fits integration tests best, placed within an overall testing strategy.

| Test Type | Scope | Service Broker Example |
|---|---|---|
| Unit test | Single class or domain component | Quota policy, state transitions, fingerprints |
| Spring slice test | Portion of Spring context | MVC controllers, JSON serialization |
| Integration test | Multiple layers with real dependencies | OSB endpoint + service + PostgreSQL |
| Component test | Single component running as an independent service | Broker app + PostgreSQL + RabbitMQ |
| Provider contract test | Adapter checked against provider contract | Request/response, retries, error mapping |
| End-to-end test | Platform and multiple interconnected systems | Cloud Foundry/Kubernetes calling broker and provider sandbox |

Containers are unnecessary for every unit test. Unit tests should be fast, isolated, and Docker-free. Integration tests use Testcontainers to verify real dependency behavior. End-to-end tests should be fewer, running in appropriate pipelines or environments since they take longer and need heavier setup.

## 4. Preparing Dependencies and the Docker Environment

Testcontainers requires a compatible container runtime, typically a running Docker Engine or Docker Desktop. In CI, runners must have access to a Docker daemon or supported container runtime environment.

Preparation steps:

1. Select a Testcontainers version compatible with your project's JDK, JUnit, and Spring Boot versions.
2. Use unified dependency version management, such as the Testcontainers BOM.
3. Add the JUnit Jupiter module and modules for the services to run.
4. Confirm the Docker daemon is ready before running tests.
5. Pin explicit image versions, avoiding floating tags in critical pipelines.
6. Set reasonable startup timeouts and wait strategies.
7. Ensure CI can pull images or uses a configured registry mirror.

Illustrative Gradle example:

~~~groovy
dependencies {
    testImplementation platform("org.testcontainers:testcontainers-bom:<version>")
    testImplementation "org.testcontainers:junit-jupiter"
    testImplementation "org.testcontainers:postgresql"
}
~~~

Maven projects can declare the BOM in `dependencyManagement` and corresponding modules in `test` scope. Use the exact same Testcontainers version across core, JUnit integration, and service modules to prevent classpath conflicts.

Do not add Testcontainers to the broker application's runtime scope. It is a test-only dependency.

## 5. Running Real PostgreSQL for Broker Repositories

If production runs PostgreSQL, integration tests should run a PostgreSQL container instead of assuming H2 is equivalent. The two engines differ in data types, JSON operators, sequences, locking, constraints, collations, and SQL syntax.

JUnit 5 example:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class BrokerPostgresIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("broker_test")
            .withUsername("broker")
            .withPassword("broker-test");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void applicationStartsAgainstRealPostgres() {
        // Perform assertions via repositories or HTTP endpoints.
    }
}
~~~

This example demonstrates datasource wiring. Use image versions approved by the project; stable pipelines can pin exact versions or digests to prevent unexpected tag shifts.

Tests must verify the application actually connects to the container. Never allow tests to accidentally fall back to a local datasource or developer profile. One way is checking JDBC metadata in tests or executing an operation specific to the production engine.

### 5.1. Using `DynamicPropertySource` or `ServiceConnection`

There are two common ways to pass connection details into Spring:

- **`DynamicPropertySource`:** registers JDBC URL, username, and password retrieved from the container.
- **`ServiceConnection`:** when supported by your Spring Boot and Testcontainers versions, the annotation can auto-generate connection details for matching dependencies.

`DynamicPropertySource` is explicit and suits custom configurations. `ServiceConnection` reduces boilerplate but depends on Spring Boot and integration module versions. Do not assume this annotation exists in every project version.

### 5.2. Never Use Production Passwords in Tests

Container credentials must be test-only, never reusing real environment secrets. Testcontainers can generate random passwords if needed; if hardcoded, use dummy test values only. Never log real provider or vault secrets.

## 6. Testing Database Migrations with the Real Engine

Brokers typically use Flyway or Liquibase to create service instance, binding, operation, outbox, and quota tables. Migrations can succeed on H2 yet fail on PostgreSQL due to types, indexes, constraints, or SQL dialects.

Integration tests should start an empty container and let the application execute migrations just as during normal startup.

Useful assertions:

- All current migrations are applied.
- Schema history table shows the expected version.
- Primary keys and unique constraints exist.
- Foreign keys and indexes are created properly.
- JSON/JSONB, UUID, timestamp, and numeric mappings work.
- Migrating from an older schema version preserves existing data.
- Broken migrations fail startup cleanly without leaving half-applied schemas.

Do not check only that the application starts. A thorough migration test inserts representative records, reads them back, and verifies constraints via real operations.

## 7. Testing Transactions and Idempotency on a Real Database

OSB idempotency relies on unique constraints and transactions. In-memory database tests may not reproduce production race conditions or isolation semantics.

For example, a service broker using a composite key for instances:

~~~sql
CREATE TABLE service_instance (
    platform_instance_id VARCHAR(128) NOT NULL,
    instance_id VARCHAR(128) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    lifecycle_state VARCHAR(32) NOT NULL,
    PRIMARY KEY (platform_instance_id, instance_id)
);
~~~

Integration tests should verify:

- Two requests sharing `platformInstanceId` and `instanceId` do not create two records.
- Same ID with a differing fingerprint raises a conflict.
- Binding keys include `platformInstanceId`, `instanceId`, and `bindingId`.
- Worker retries do not increment quotas or reference counts twice.
- Optimistic locking detects updates against stale versions.
- Transaction rollbacks leave no partial reservations behind.
- Outbox events are written in the same transaction as operations.

Concurrency tests must genuinely send two requests or run two transactions simultaneously—never just call the same method sequentially twice.

## 8. Testing Contention with Two Concurrent Requests

The example below illustrates synchronizing two threads before invoking the same use case. Implementations can use `ExecutorService`, `CountDownLatch`, or test clients sending parallel requests.

~~~java
@Test
void concurrentProvisionCreatesOneInstance() throws Exception {
    var ready = new CountDownLatch(2);
    var start = new CountDownLatch(1);

    Callable<ProvisionResult> request = () -> {
        ready.countDown();
        start.await();
        return provisionService.provision(commandFor("instance-42"));
    };

    var first = executor.submit(request);
    var second = executor.submit(request);

    ready.await();
    start.countDown();

    var resultA = first.get();
    var resultB = second.get();

    assertThat(instanceRepository.countByInstanceId("instance-42"))
        .isEqualTo(1);
}
~~~

This is pseudocode that needs executor management and cleanup in real tests. The expected outcome is a single resource reservation; the second request is classified as a same-intent retry or a fingerprint conflict.

To make tests truly meaningful, assert provider call counts or outbox event counts too—not just database row counts. If the database has one row yet the provider adapter was invoked twice, side effects may still be duplicated.

## 9. Running RabbitMQ or Kafka Containers for Asynchronous Operations

If the broker uses queues to process provision/update/deprovision, verify message topology, serialization, redelivery, and worker behavior against a real broker.

RabbitMQ container example:

~~~java
@Testcontainers
@SpringBootTest
class BrokerMessagingIntegrationTest {

    @Container
    static final RabbitMQContainer rabbit =
        new RabbitMQContainer("rabbitmq:3-management-alpine");

    @DynamicPropertySource
    static void messagingProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username", rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password", rabbit::getAdminPassword);
    }
}
~~~

Property names must match the application's Spring Boot configuration. For Kafka, use the Kafka module and configure bootstrap servers from the container.

Tests should verify:

- Queues/exchanges/topics are declared properly.
- Messages include operation IDs and resource namespaces.
- Workers consume and deserialize events.
- Message redelivery creates no duplicate provider side effects.
- Acknowledgments happen only after state commits.
- Transient failures are retried per policy.
- Poison messages route to dead-letter paths if designed to do so.
- Worker restarts do not drop operations.

Do not use a fake in-memory queue when the test objective is verifying routing, acknowledgments, or redelivery behavior of a real message broker.

## 10. Testing Redis, Locks, and Caches When Meaningful

If the broker uses Redis for distributed locks, caches, or idempotency tokens, a Redis container helps verify real semantics.

Cases include:

- Locks carry TTLs and expire when workers crash.
- Two workers cannot claim the same operation simultaneously.
- Cache keys include `platformInstanceId` and tenant scope.
- Cache invalidation occurs after updates/deprovisions.
- Atomic commands or Lua scripts execute accurately.
- Retries do not increment counters or reference counts twice.

Never test locks by calling methods sequentially. Two clients/workers must contend for the same key and verify only one wins processing rights.

If production uses Redis Cluster, Sentinel, or managed Redis with special TLS/ACL settings, a standalone Redis container exercises only matching single-node semantics. Topology and authentication differences require separate tests in production-like environments.

## 11. Testing Provider Adapters: Container, Stub, or Sandbox?

Provider adapters sit at the boundary between the broker and infrastructure. Choose the approach based on provider type:

### 11.1. Providers That Can Run in Containers

If the actual service is PostgreSQL, Redis, or RabbitMQ, the broker can provision dedicated resources inside a container and verify real create, bind, revoke, and delete flows.

For example, in a PostgreSQL provider test, the adapter creates databases and roles inside the container. Tests verify the user can connect, read/write permissions match, and revoking rejects new connections.

### 11.2. External HTTP API Providers

Use WireMock or an HTTP stub to test request methods, paths, headers, payloads, timeouts, and error mapping. Stubs allow deterministic simulation of 429, 409, 500, timeouts, and malformed responses.

HTTP stubs do not replace real providers. They prove only that the broker sends the right contract and handles responses properly. When real semantics must be validated, use a provider sandbox with explicit quotas and cleanup.

### 11.3. Provider Emulators

An emulator like LocalStack can help for certain AWS APIs, yet does not guarantee reproducing every behavior, IAM edge case, quota, consistency model, or billing rule of live clouds. Use emulators only for verified supported features; supplement with sandbox tests for critical behaviors emulators do not guarantee.

Never call production clouds in default integration tests. Tests can incur charges or leave orphaned resources if cleanup fails.

## 12. Testing End-to-End OSB HTTP Lifecycles in the Application

An integration test can run the real Spring application, a PostgreSQL container, and a stubbed/containerized provider adapter. Tests send OSB API HTTP requests via a real server port or `MockMvc`/`WebTestClient` depending on test setup.

Flows to check:

| OSB Endpoint | Behavior to Verify |
|---|---|
| GET catalog | Catalog and capabilities reflect implementation |
| PUT service_instances | Reservation, provider creation, and state |
| GET last_operation | Polling reads operation state only |
| PATCH service_instances | Parameter/plan updates per policy |
| PUT service_bindings | Principal creation and credential return |
| GET service_bindings | Retrieval if capability is advertised |
| DELETE service_bindings | Exact principal revocation |
| DELETE service_instances | Exact provider resource deprovisioning |

Example HTTP provision request:

~~~http
PUT /v2/service_instances/instance-42?accepts_incomplete=true
X-Broker-API-Version: 2.17
Content-Type: application/json
Authorization: Basic <test-credential>
~~~

~~~json
{
  "service_id": "service-postgresql",
  "plan_id": "plan-standard",
  "parameters": {
    "storage_gb": 100
  }
}
~~~

Tests should verify status codes, response bodies, database rows, operation records, outbox events, and provider calls. Asserting HTTP 202 alone is insufficient if operations fail to persist or workers cannot proceed.

When using Spring Cloud Open Service Broker, use models/extension points matching your dependency version. The HTTP examples above describe the OSB contract; they do not imply every library version shares identical method signatures or test utilities.

## 13. Testcontainers and Spring Boot Context Lifecycle

Spring TestContext can cache application contexts across test classes. If a container stops after one class finishes while the context remains cached, the next class may try using connections pointing to a stopped container.

Choose an explicit lifecycle strategy:

- Static container per test class when the context is scoped to that class alone.
- Singleton container shared across the test suite when Spring contexts are cached across multiple classes.
- `@DirtiesContext` when contexts must close alongside containers at test boundaries.
- Partition test suites by dependency/lifecycle so contexts are never reused against defunct endpoints.

Do not mix strategies arbitrarily. If using singleton containers, ensure shutdown is managed at suite completion and parallel tests do not accidentally wipe another test's data.

With Spring Boot `ServiceConnection` support, connection details can bind to the context, yet container lifetimes must still align with context lifetimes.

## 14. Isolating Data Between Tests

One database container can serve many tests, provided each test keeps independent data.

Common approaches:

- Create a dedicated database or schema per test class.
- Use unique tenant IDs, instance IDs, and binding IDs per test.
- Delete records by business key after each test.
- Truncate tables in foreign-key order when appropriate.
- Launch fresh containers for test groups requiring strict isolation.
- Reset queues, caches, and provider resources between tests.

Do not rely on `@Transactional` rollback to clean up HTTP tests. When a test sends requests to a Spring server running on another thread, the test's transaction does not automatically wrap the request handler's transaction. Clean up explicitly via repositories/services or use fresh databases/schemas.

Parallel tests must avoid sharing instance IDs, binding IDs, queue names, or cache keys. Fixed resource IDs cause unrelated conflicts between concurrent tests.

## 15. Waiting for Service Readiness via Health/Readiness Strategies

A running container process does not mean the service is ready for traffic. PostgreSQL may still be recovering, RabbitMQ may be initializing plugins, or HTTP test servers may not have bound ports yet.

Testcontainers provides wait strategies for log messages, ports, or health checks. Choose conditions reflecting real readiness.

Principles:

- Prefer service-supported health checks or port readiness.
- Set reasonable timeouts; avoid infinite waits.
- Never use fixed sleeps assuming a service is ready.
- If a service runs initialization scripts, wait for script completion.
- Capture container logs on startup failure for debugging.
- For multi-stage readiness services, check actual health endpoints.

For broker asynchronous operations, use bounded polling or libraries like Awaitility to await state conditions. Avoid long `Thread.sleep` calls because they slow tests down and remain flaky.

Example:

~~~java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(operationRepository.findState(operationId))
            .contains("SUCCEEDED")
    );
~~~

Awaitility tuning should fit the test runtime. Polling must query state stores or the last-operation API without triggering new side effects.

## 16. Test Cleanup and Provider Data

Cleanup is part of correctness. Tests creating databases, roles, queues, or buckets must delete them even when assertions fail.

Guidelines:

- Prefix external names specifically for the test run.
- Track all created provider resources.
- Clean up inside `finally` blocks or lifecycle hooks.
- Delete bindings/principals before deleting instances if required by the provider.
- Verify resources are absent after cleanup.
- Retain resource ID logs to investigate cleanup failures.
- Never clean up resources outside the test's namespace.
- Use TTLs or janitor jobs for leftover sandbox resources.

If tests use only ephemeral containers, stopping the container discards most data. However, if tests connect to cloud sandboxes or real providers, stopping containers does not delete provisioned cloud resources.

## 17. Testing Sensitive Data and Security

Service brokers handle credentials in bindings and provider authentication. Integration tests must verify secrets are stored, returned, and logged safely.

Checks:

- Passwords never appear in application logs.
- Error responses never expose stack traces or provider secrets.
- Secret stores allow access only to the test broker identity.
- Binding responses return only the targeted binding's credentials.
- Tenant A cannot retrieve Tenant B's bindings.
- Unbinding invalidates credentials per policy.
- Provider API tokens are never serialized into outbox messages.
- Container logs contain no production secrets.
- Test fixtures use dummy credentials and are reset.

Never use production database snapshots or real secrets as fixtures. If legacy data migration needs testing, build PII-scrubbed fixtures with test-only secrets.

## 18. CI and Test Suite Performance

Testcontainers incurs startup overhead and depends on image pulls. For stable CI:

- Pin image versions or digests for critical suites.
- Cache image layers or use a registry mirror.
- Limit how many containers run concurrently.
- Separate fast unit tests from Docker-based integration tests into distinct tasks.
- Run integration suites on runners with a supported Docker daemon.
- Archive container logs whenever tests fail.
- Set timeouts for container startup and overall test execution.
- Avoid enabling container reuse in CI unless lifecycles are strictly controlled.
- Track startup duration, test duration, and flakiness.
- Run smoke integration tests per pull request and broader suites on schedules if costs are high.

Local developers can enable Testcontainers container reuse for faster iteration, understanding stale data may persist across runs. CI should prioritize clean, reproducible environments.

## 19. Common Pitfalls with Testcontainers

| Pitfall | Consequence | Fix |
|---|---|---|
| Using H2 instead of production PostgreSQL | Misses SQL/transaction differences | Test with PostgreSQL container |
| Using floating image tags | Results shift whenever images are pulled | Pin exact versions or digests |
| Container started but not yet ready | Random test failures | Wait strategies and health checks |
| Cached Spring context pointing to stopped container | Connection refused in subsequent test classes | Align container and context lifecycles |
| Using `@Transactional` to roll back HTTP requests | Test data persists across tests | Explicit cleanup or dedicated schemas/databases |
| Running parallel tests with fixed IDs | Cross-test data collisions | Unique test namespaces |
| Mocking every provider behavior | Misses protocol bugs or real service behavior | Containers/sandboxes for critical behavior |
| Treating emulators as live clouds | Misses IAM/quota/consistency quirks | Controlled sandbox tests |
| Not cleaning up cloud resources | Extra costs and leaked resources | Resource registries and janitor jobs |
| Asserting only HTTP responses | Misses duplicate side effects | Inspect databases, queues, and providers |
| Using `Thread.sleep` to wait for workers | Slow and flaky tests | Bounded Awaitility/polling |
| Using production secrets in tests | Credential exposure | Test-only secrets and redaction |

## 20. Reference Integration Test Suite for a Service Broker

Suites can be organized by objective:

| Test Suite | Dependencies | What to Prove |
|---|---|---|
| RepositoryIT | PostgreSQL | Mappings, constraints, transactions, migrations |
| LifecycleHttpIT | PostgreSQL + provider stub | OSB HTTP requests, validation, and responses |
| BindingProviderIT | PostgreSQL + PostgreSQL/RabbitMQ container | User/role creation, credentials, revocation |
| AsyncOperationIT | PostgreSQL + RabbitMQ | Outbox, workers, retries, `last_operation` |
| CacheLockIT | PostgreSQL + Redis | Locks, TTLs, cache isolation |
| ProviderContractIT | WireMock or sandbox | Provider requests/responses and error mapping |
| KubernetesAdapterIT | Kind/test cluster when needed | RBAC, namespaces, resource adoption |
| SmokeIT | Minimal dependencies | Application startup and one lifecycle path |

Not every suite must run in the same pipeline stage. Pick dependencies tailored to each test objective so suites stay fast and diagnosable.

A complete integration scenario might look like:

1. Start PostgreSQL container and run schema migrations.
2. Start provider container or HTTP stub.
3. Send `GET` catalog and verify offerings/plans.
4. Send `PUT` provision for an instance.
5. Verify reservation, provider resource mapping, and operation state.
6. Poll `last_operation` to terminal state.
7. Send `PUT` binding and verify credentials/permissions.
8. Resend identical requests to verify idempotency.
9. Send `DELETE` binding and verify credentials are revoked.
10. Send `DELETE` instance and verify provider resources are released.
11. Verify quotas, outbox, and audits have no duplicate records.
12. Clean up data and stop dependency containers.

## 21. Checklist for Deciding to Use Testcontainers

Before adding a container to a test, ask:

- [ ] Which behavior must this test verify that mocks cannot prove?
- [ ] Can the dependency run reliably locally inside a container?
- [ ] Are the image and version compatible with production?
- [ ] Does the test require a real database engine to verify SQL/transactions?
- [ ] Can an HTTP stub be used for provider APIs to control errors and timeouts?
- [ ] If using an emulator, is the target behavior genuinely supported?
- [ ] If a live cloud is required, do we have a sandbox, quotas, credentials, and cleanup policies?
- [ ] Are container readiness and lifecycle synchronized with the Spring context?
- [ ] Is test data isolated when running in parallel?
- [ ] Are created resources cleaned up even when tests fail?
- [ ] Does the CI runner have Docker/runtime support and adequate image caching?
- [ ] Are logs and fixtures free of secrets and production data?

Testcontainers delivers value when verifying real dependencies at the exact boundary under test: PostgreSQL for repositories and transactions, RabbitMQ for message delivery, Redis for locks/caches, or service containers for provider adapters. For cloud APIs that cannot be fully emulated, combine deterministic stubs with controlled sandbox tests. When integration tests verify HTTP contracts, database states, queue/worker behaviors, provider side effects, and cleanup together, Spring Cloud Service Broker gains reliable evidence that OSB flows work harmoniously in near-production environments.
