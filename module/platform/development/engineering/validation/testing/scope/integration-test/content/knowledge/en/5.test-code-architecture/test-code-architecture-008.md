# Keeping Integration Tests Runnable Independently and as a Whole Suite

## 1. The Problem: A Test Passes Alone Yet Fails When Run Together

An integration test can pass when run individually in an IDE yet fail when the entire suite runs in CI. Conversely, a test might pass only inside the suite because it silently depends on data created by an earlier test. Both symptoms show that **the test architecture has not isolated state and dependency lifecycles**.

Example in a Spring Boot order-management application:

- Test A creates a product with a fixed SKU `SKU-01` and sends `POST /orders`.
- Test B assumes an empty database and counts total orders.
- Test C tests a Kafka consumer using a fixed consumer group already used by another test.
- Test D enables a different Spring configuration yet reuses a cached `ApplicationContext` from an earlier class.
- Test E asserts the HTTP stub received one request while the request journal still holds a request from a previous test.

When run one at a time on a fresh environment, many tests pass. When run as a whole suite, they contend on data, read wrong offsets, use stale connections, or observe leftover side effects. The business logic itself can be completely right; the defect sits in the test environment and design.

This lesson belongs to the **Test Code Architecture** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, aimed at building integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies with JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation in CI.

**Learning objective:** after this lesson, you will be able to design tests that run independently at method and class levels, run safely when combined in a suite or in parallel, manage container/context lifecycles accurately, organize reproducible fixtures, and diagnose why tests become order-dependent.

## 2. Defining Verifiable Independence

A test `T` is considered outcome-independent when its behavior and assertions rely solely on:

1. The contract of the system under test.
2. Fixtures, configurations, and dependencies explicitly declared by the test or harness.
3. Allowed shared baseline state that does not mutate across execution order.

It must **not** require another test to run beforehand, nor break assumptions of tests running afterward.

| Execution Level | Mandatory Question to Answer | Failure Sign |
| --- | --- | --- |
| Single test method | Can this method run when selected alone? | Missing fixture created by another `@Test` |
| Single test class | Are methods stable in any execution order? | Test 2 reads rows or stub journals from Test 1 |
| Multiple classes in a suite | Can classes safely share Spring contexts and containers? | Container stopped while cached datasource still points to old port |
| Parallel suite | Do concurrent tests overlap on data, topics, or consumer groups? | Deadlocks, false counts, another test's records |
| Reruns in CI | Do results hold across fast/slow machines and repeated runs? | Timeouts, hard sleeps, clock or Internet dependency |

Independence **does not require** a separate container per test. You can share one PostgreSQL instance or one `ApplicationContext` to reduce overhead, provided every test **isolates mutable state** and shared resources outlive all tests using them.

### Key Invariants

- **Self-provisioning:** each test creates the exact input data it needs.
- **Order-agnostic:** reversing execution order does not alter expected outcomes.
- **Non-polluting:** data, events, and HTTP requests from one test never skew another test's assertions.
- **Free of arbitrary timing assumptions:** asynchronous processing has clear completion criteria and timeouts.
- **Clear resource ownership:** who starts/stops containers, resets HTTP stubs, and cleans fixtures is explicit.
- **Reproducible:** on failure, anyone can run that exact method/class in isolation to investigate.

## 3. Map of Shared State Sources

In integration testing, far more state is accidentally shared than just a database table.

| Source | How It Causes Cross-Test Coupling | Primary Mitigation |
| --- | --- | --- |
| PostgreSQL tables | Fixed SKUs, request keys, order IDs; table-wide `COUNT(*)` assertions | Unique IDs, key-scoped queries, isolated schemas/databases, or controlled cleanup |
| Sequences, auto-increment | Tests assume a new ID is always `1` | Never assert specific IDs; use IDs returned by response/DB |
| Spring TestContext cache | Singleton beans or datasources retain old state across test classes | Consistent context config; reset state; purposeful `@DirtiesContext` |
| Testcontainers lifecycle | Per-class container stops while cached context holds old JDBC URL | Use a suite-consistent lifecycle strategy or force context recreation |
| Kafka topics and offsets | Old consumer group already committed offsets; stale records sit on topic | Unique groups and correlation IDs; purposeful offsets/test topics |
| HTTP stubs | Unreset request journals or scenario states | Per-test reset; separate stubs under parallel execution |
| Caches, schedulers, queues | Leftover jobs or cache entries after test | Disable out-of-scope background tasks; unique namespaces/keys or cleanup |
| Clock, timezone, randomness | Assertions depend on system clock or unlogged random data | Fix Clock where needed; inject clock; log seeds/correlation IDs |
| External APIs | Rate limits, network jitter, shared sandbox accounts | HTTP stubs for out-of-scope parts; dedicated contract tests |
| Static variables | JVM counters and collections persist across tests | Avoid mutable static state or reset under control |

A `@BeforeEach` method does not automatically solve all of these. It only executes before each method, without guaranteeing another Kafka consumer has stopped, an HTTP transaction has finished, or the Spring context is properly configured.

## 4. Layering Test Code Architecture

Separate responsibilities cleanly enough that each method stays readable and self-contained:

~~~mermaid
flowchart TD
    T["JUnit test method: Arrange - Act - Assert"]
    F["Fixture factory: unique IDs, seed data"]
    API["Order API client: HTTP request"]
    A["Assertion helpers: DB / Kafka / HTTP stub"]
    B["Test base / harness: Spring context + containers"]
    D[("PostgreSQL Testcontainers")]
    K[("Kafka Testcontainers")]
    H["HTTP stub: Email API"]
    T --> F
    T --> API
    T --> A
    F --> D
    API --> B
    A --> D
    A --> K
    A --> H
    B --> D
    B --> K
    B --> H
~~~

- **Test method** tells the business story: creates fixtures, calls API or publishes messages, asserts response and side effects.
- **Fixture builder/factory** only creates meaningful data and fresh identifiers per test. Never store business data in a mutable static map.
- **API/test client** centralizes headers, endpoints, and serialization; never sets up cross-test state.
- **Assertion helper** provides queries or verifications reflecting contracts. Never hides infinite retries or swallows errors.
- **Test harness/base** owns containers, Spring properties, and shared infrastructure. It must never silently create a “default order” and expect every test to rely on it.

Avoid premature abstraction: a few clearly named helpers beat an “internal test framework” whose layers obscure state. Every piece of data used in an assertion must trace back to the test's own fixture.

## 5. Designing Self-Sufficient Fixtures with Unique Identifiers

### 5.1. Each Test Creates the Data It Uses

A straightforward pattern is generating unique IDs per test:

~~~java
String requestKey = "it-" + UUID.randomUUID();
String sku = "SKU-" + UUID.randomUUID();
String eventId = UUID.randomUUID().toString();
~~~

Then:

- Seed `products` with the new `sku`.
- Send requests carrying the new `requestKey`.
- Query `orders`/`outbox_events` by that exact `requestKey` and verify the `orderId` link.
- When verifying Kafka or outbound HTTP, filter by the corresponding `eventId` or correlation ID.

**Do not use “random” business values in place of assertions.** Prices, stock, quantities, and expected totals should be known numbers so outcomes can be checked precisely. Unique IDs provide isolation; deterministic business inputs make debugging easy.

### 5.2. Cleanup Must Respect Ownership

| Isolation Strategy | Best Fit When | Caveat |
| --- | --- | --- |
| Dedicated database/container per class or suite | Heavy write tests using real migrations | Higher startup cost; define lifecycle clearly |
| Dedicated schema per test/class | Parallel runs needing separated data on one server | Must configure search path/migrations per schema |
| Cleanup by request key or ID | Small fixtures in a shared DB | Delete in foreign-key order; never delete another test's data |
| Test-managed transaction rollback | Repository/service tests **sharing test transaction** | Does not roll back HTTP requests running on separate server threads |
| Unique ID + ID-scoped assertions | Multiple tests with coexisting rows | Needs retention cleanup policy to avoid unbounded growth |

A frequent bug is running `TRUNCATE orders` inside `@BeforeEach` on a shared database. Under parallel execution, Test A can wipe rows Test B just inserted. If full schema resets are desired, guarantee **isolated databases or serialization** first rather than relying on run order.

### 5.3. Never Rely on Auto-Increment or SELECT Ordering

Avoid:

~~~java
// Fragile: depends on no other test having written to the table and initial sequence state.
assertThat(order.getId()).isEqualTo(1L);

// Fragile: query has no ORDER BY yet assumes first element.
Order first = repository.findAll().get(0);
~~~

Instead, read the `orderId` from the request's own response and query by key, or match via unique business keys. Whenever ordering is part of the contract, SQL must include `ORDER BY` and assertions must specify the expected order.

## 6. Testcontainers and Spring TestContext Lifecycles

### 6.1. A Common Multi-Class Pitfall

Consider two classes `OrderApiIT` and `OrderCancellationIT` booting Spring contexts with the same cache key. Each declares its own `static @Container PostgreSQLContainer`; the JUnit extension may stop the first class's container when that class finishes, while Spring TestContext cache keeps the `ApplicationContext` and connection pool alive. The second class reuses the cached context, but the previous database port is now closed.

Result: **each class passes alone, yet running the whole suite fails to connect**. This is a *lifecycle mismatch*: the context outlives the dependency it holds.

Two common strategies:

1. **JVM-wide shared container:** a support class owns the PostgreSQL container and starts it once, all classes share one datasource, and the container lives for the test JVM's lifetime. Test data must stay isolated by key/schema. Spring context cache reuses contexts stably when configs match.
2. **Per-class container and context:** each class gets its own database and avoids reusing cached contexts pointing to stopped containers; use `@DirtiesContext` appropriately or distinct context configs. Startup and memory costs are higher.

Never mix both strategies accidentally. `@DirtiesContext` is meant for when a test **genuinely needs a fresh context**, not as an annotation slapped onto every test to “cure” data pollution; it slows suites down and does not automatically clean Kafka or HTTP stubs.

### 6.2. Example PostgreSQL Harness Living for the Test JVM

The example below **does not** place `@Container` on PostgreSQL because we intentionally tie the container to the test JVM's lifetime. In each separate forked JVM, containers and Spring contexts are created fresh. Testcontainers manages containers within the test session; avoid `withReuse(true)` when predictable clean state is needed in CI.

~~~java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;

public abstract class PostgreSqlIntegrationSupport {

    protected static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine");

    static {
        POSTGRES.start();
    }

    @DynamicPropertySource
    static void datasourceProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }
}
~~~

In a real Spring Boot app, migrations must run in the test profile, the datasource must pick up these properties, and a Docker/container runtime must be available. If subclasses sharing this harness apply different bean overrides or Spring properties, the context cache will spin up separate contexts; understand each class's configuration.

**Note on Spring context caching:** cache keys depend on test context configuration and customizers, not simply class names. Never store current-test state in a singleton bean expecting a fresh context per test. If `@DynamicPropertySource` in a superclass produces per-subclass values invisible to the cache key, adjust the lifecycle strategy or apply `@DirtiesContext` deliberately.

## 7. Example: Two Self-Contained HTTP + PostgreSQL Tests

Assume the app exposes `POST /orders`, reads prices from `products`, and writes `orders` and `outbox_events` in one PostgreSQL transaction. Invalid quantities return HTTP 400. Assumed test schema:

- `products(sku, unit_price, available_qty)`;
- `orders(id, request_key, total_amount, ...)`;
- `outbox_events(id, order_id, request_key, event_type, ...)`.

Within this example, the publisher is disabled via an **assumed property** `app.outbox.publisher.enabled=false` so it does not run in the background and delete/mark outbox rows during assertions. If an app lacks this switch, use the project's real mechanism or verify publishing in a dedicated test.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "app.outbox.publisher.enabled=false"
)
class OrderIsolationIT extends PostgreSqlIntegrationSupport {

    @Autowired
    JdbcTemplate jdbc;

    @Autowired
    TestRestTemplate http;

    private String newSku() {
        return "SKU-" + UUID.randomUUID();
    }

    private String newKey() {
        return "order-" + UUID.randomUUID();
    }

    private void seedProduct(String sku, int quantity) {
        jdbc.update(
            """
            INSERT INTO products (sku, unit_price, available_qty)
            VALUES (?, ?, ?)
            """,
            sku, new BigDecimal("125000.00"), quantity
        );
    }

    private long orderCount(String requestKey) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
    }

    private long outboxCount(String requestKey) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events WHERE request_key = ?",
            Long.class, requestKey
        );
    }

    private int stock(String sku) {
        return jdbc.queryForObject(
            "SELECT available_qty FROM products WHERE sku = ?",
            Integer.class, sku
        );
    }

    private HttpHeaders headers(String requestKey) {
        var h = new HttpHeaders();
        h.set("Idempotency-Key", requestKey);
        return h;
    }

    private Map<String, Object> orderPayload(String sku, int quantity) {
        return Map.of(
            "customerId", "C-001",
            "items", List.of(
                Map.of("sku", sku, "quantity", quantity)
            )
        );
    }

    @Test
    void validOrder_persistsItsOwnData() {
        String sku = newSku();
        String key = newKey();
        seedProduct(sku, 7);

        var response = http.exchange(
            "/orders",
            HttpMethod.POST,
            new HttpEntity<>(orderPayload(sku, 2), headers(key)),
            String.class
        );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(orderCount(key)).isEqualTo(1L);
        assertThat(outboxCount(key)).isEqualTo(1L);
        assertThat(stock(sku)).isEqualTo(5);

        BigDecimal total = jdbc.queryForObject(
            "SELECT total_amount FROM orders WHERE request_key = ?",
            BigDecimal.class, key
        );
        assertThat(total).isEqualByComparingTo("250000.00");
    }

    @Test
    void invalidOrder_doesNotDependOnAnyPreviousTest() {
        String sku = newSku();
        String key = newKey();
        seedProduct(sku, 7);

        var response = http.exchange(
            "/orders",
            HttpMethod.POST,
            new HttpEntity<>(orderPayload(sku, 0), headers(key)),
            String.class
        );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.BAD_REQUEST);
        assertThat(orderCount(key)).isZero();
        assertThat(outboxCount(key)).isZero();
        assertThat(stock(sku)).isEqualTo(7);
    }
}
~~~

Why can both methods run individually and in a suite?

- Each method seeds **its own** data and generates fresh `sku` and `requestKey`; no `@BeforeAll` writes a shared order for other methods.
- Every assertion filters by the exact request key, avoiding counts across other methods' orders.
- No `@TestMethodOrder` or method names enforcing execution order.
- The PostgreSQL container outlives the cached context; datasource config is declared once in the harness.
- Synchronous state is checked after the HTTP response, when the business transaction is contracted to have committed.

**Example limitations:** this template relies on an assumed schema, HTTP contract, and test switch. It does not cover Kafka/consumers, rollback faults, duplicate requests, inventory concurrency, or long-term cleanup. Fixture rows stay in the test database for the JVM lifetime; for very large suites or long-lived DBs, add key-scoped cleanup or isolated schemas to prevent data accumulation.

### Why Not Attach `@Transactional` to Auto-Delete HTTP Data?

With `@SpringBootTest(webEnvironment = RANDOM_PORT)`, HTTP requests execute on a separate server thread where the application manages transactions. `@Transactional` on the JUnit method only controls the test method's own transaction; it **does not roll back** committed HTTP transactions. Never use it as an isolation mechanism for this style of test. For same-transaction repository tests, Spring TestContext rollbacks can help, though they can also mask commit-only bugs.

## 8. When Kafka, Schedulers, and HTTP Stubs Are Involved

### 8.1. Kafka: Consumer Groups, Offsets, and Dedicated Events

A consumer test can pass standalone yet fail in a suite because:

- Test 1 and Test 2 share the same consumer group and topic; their consumers compete for partitions or interfere via offset commits.
- Old records remain on the topic; a test accidentally reads an event emitted in another run.
- The consumer has not finished subscribing/assigning partitions when the test publishes; with `auto.offset.reset=latest`, the record can be skipped if offsets settle after the message arrives.
- A background publisher or consumer continues processing after the prior method exits.

Good design defines: **who owns the topic and group**, which offset reading starts from, when the consumer is ready, which events belong to the test, and what marks consumer completion. Use unique group IDs per test, dedicated topics, or shared brokers with unique correlation IDs. When multiple tests share a topic, filter by `eventId` and control offsets instead of asserting “the first message read is mine”.

Pseudocode example:

~~~java
String eventId = UUID.randomUUID().toString();
String groupId = "it-consumer-" + UUID.randomUUID();

// Create consumer with unique groupId, subscribe/assign, and ensure readiness.
// Publish record containing eventId.
// Poll with deadline, selecting only records matching eventId.
// Assert key, payload, and processed state.
~~~

This is **lifecycle pseudocode**, not a complete Kafka client API. When verifying real serializers, producers, and consumers, use Kafka Testcontainers; avoid mocking the entire broker path and claiming integration succeeded.

### 8.2. HTTP Stubs: The Request Journal Is Also State

If two methods share a single WireMock server and both assert `verify(1, postRequestedFor(...))`, the second method can see the first method's requests. Two options exist:

- Reset the journal before each test **when the server is not used concurrently**.
- Give each test its own stub instance/port, or assert using unique `X-Correlation-ID`/`Idempotency-Key` headers in parallel runs.

Example assertion scoped by event key:

~~~java
wireMock.verify(
    1,
    postRequestedFor(urlEqualTo("/emails"))
        .withHeader("Idempotency-Key", equalTo(eventId))
);
~~~

For an asynchronous consumer, wait via a bounded condition (e.g., Awaitility) before verifying the request appeared. An “absence of request” assertion must run after processing finishes; seeing zero requests after a brief delay does not prove none will arrive later.

### 8.3. Schedulers and Caches

A scheduler can scan pending outbox rows and auto-publish while a test is asserting. When test scope is **order creation transaction**, disable the publisher in the test profile. When scope is **outbox publisher**, enable it and verify the broker while controlling fixtures and trigger timing.

For in-memory caches or singletons, give each test its own keys or cleanup. `@DirtiesContext` clears bean state, yet does not wipe DB rows, Kafka messages, or external service request journals. Never treat it as a universal isolation mechanism.

## 9. Running Independently Does Not Mean Skipping Cleanup

A test may leave data inside a temporary container if the container is destroyed at the end of an appropriate scope and the suite does not rely on that leftover state. However:

- Large suites can accumulate excessive rows, affecting query speed and constraints.
- Tests touching shared reference data (such as a fixed SKU's inventory) cannot isolate solely via other requests' UUIDs.
- In parallel CI against a shared database, table-wide cleanup causes races.

**Practical rule:** combine *unique IDs for disambiguation* with *ownership-based cleanup* when needed. For parallel runs, choose dedicated namespaces/schemas/containers or delete only rows created by the test, respecting foreign keys and awaiting background tasks.

A fixture can be extended with ID-scoped cleanup:

~~~java
// Conceptual example: delete only test-owned fixtures in FK order.
// Do not run this while background workers may still access these rows.
jdbc.update("DELETE FROM outbox_events WHERE request_key = ?", key);
jdbc.update("DELETE FROM orders WHERE request_key = ?", key);
jdbc.update("DELETE FROM products WHERE sku = ?", sku);
~~~

This snippet is not a universal cleanup policy for every schema: audit tables, foreign keys, or cascades may need handling. If a test verifies durable post-commit history, do not clean up before assertions finish.

## 10. Verifying Independence Across Multiple Execution Modes

Never assume tests are independent from a single green CI run. Exercise these execution modes during development (adjust build syntax for Gradle/Maven, real package names, and source sets):

~~~powershell
# Run a single method: no other test creates data for it.
.\gradlew.bat test --tests "com.example.OrderIsolationIT.validOrder_persistsItsOwnData"

# Run a single class: methods must be independent of one another.
.\gradlew.bat test --tests "com.example.OrderIsolationIT"

# Run the full suite in the configured task.
.\gradlew.bat test
~~~

If the project puts integration tests in an `integrationTest` source set/task, substitute that task name for `test`; never assume every project runs integration tests in `test`. The commands above are usage guidance, not commands run or verified results in this lesson.

Test all of the following:

1. **Single method:** run from a clean environment.
2. **Single class:** multiple methods, no imposed order.
3. **Sequential suite:** multiple classes sharing Spring context/cache and container lifecycles.
4. **Parallel suite** if CI enables parallelism: actively stress-test fixture, topic, group, and HTTP stub contention.
5. **Repeated runs:** execute multiple times to catch races and timing assumptions.
6. **Reversed or randomized order** in a deliberate check: expose hidden assumptions left by earlier tests.

JUnit 5 does not guarantee source-file execution order by default; `@TestMethodOrder` can help when **ordering is a business goal within one scenario**, but should never mask coupling among supposedly independent tests.

## 11. Diagnosing “Passes Alone, Fails in Suite”

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| `Unique constraint violation` only in full suite | Fixed SKU/request key or missing cleanup | Log keys, inspect stale fixtures, switch to unique IDs |
| `Connection refused` starting at the second class | Testcontainers stopped before cached Spring context | Inspect container lifecycle, cached ApplicationContext, JDBC URL |
| Counted 2 orders instead of 1 | Table-wide count assertion or duplicate send | Filter by `requestKey`, verify idempotency |
| Kafka record never reaches test consumer | Group/offset/subscription race or wrong topic | Check group ID, partition assignment, offset, correlation ID |
| WireMock sees more requests than expected | Shared journal or unintended retries | Separate stubs/controlled reset; filter by `eventId` |
| Timeouts only in CI | Fixed waits, CPU contention, slow container startup | Bounded wait conditions, inspect processing state |
| Outcomes flip when order reverses | Cross-test data or bean state leakage | Inspect mutable statics, singletons, `@BeforeAll`, `@AfterEach` |
| Prior failure cascades across subsequent tests | Cleanup runs only at end of happy path or shared resource closed early | Use proper lifecycle hooks/`finally`, manage ownership |
| Passes in suite yet fails alone | Fixture or config created only by earlier class | Self-provision data in method/base harness with clear contract |

To investigate, log `requestKey`, `eventId`, topic/group names, and transaction/publish timestamps for the **failing test**. Never print passwords, tokens, or real personal data into CI logs.

## 12. Exercise: Fixing an Order-Dependent Suite

Suppose three tests exist:

~~~java
@Test
void createProduct() {
    productRepository.save(new Product("SKU-1", 100));
}

@Test
void createOrder() {
    orderApi.post("/orders", order("SKU-1", 2));
    assertThat(orderRepository.count()).isEqualTo(1);
}

@Test
void sendNotification() {
    publisher.publishPending();
    assertThat(emailStub.allRequests()).hasSize(1);
}
~~~

Issues to point out:

- `createOrder` depends on `createProduct` running first and creates no fixture itself.
- `sendNotification` depends on `createOrder` running first and relies on a background publisher.
- Table-wide `count()` depends on rows from other tests.
- `SKU-1` and the HTTP stub request journal may carry leftovers from previous runs.
- Neither transaction commit nor notification completion is verified before asserting.

Redesign as independent tests:

| Test | Self-Prepared Fixture | Act | Independent Assertion |
| --- | --- | --- | --- |
| Create order | Dedicated SKU, explicit price and stock, unique `requestKey` | Send POST orders | Counts by `requestKey`, stock, outbox, and response |
| Publish event | Dedicated **committed outbox** with unique `eventId` | Trigger publisher | Kafka record matches topic/schema/`eventId` |
| Send email | Send dedicated test Kafka record and test-scoped HTTP stub | Let consumer process | Exactly one HTTP request for `eventId` after completion |

If these three steps truly form **one indivisible end-to-end workflow**, place them inside **one test** with three clear phases and assertions per phase, rather than splitting into three `@Test` methods and forcing JUnit ordering.

## 13. Test Architecture Review Checklist

- [ ] Each test creates the fixtures it needs without reading data generated by another test.
- [ ] IDs, request keys, `eventId`s, and Kafka correlation IDs are scoped per test.
- [ ] Assertions filter by test identifiers instead of assuming an empty database/topic.
- [ ] Containers, Spring contexts, and clients follow a consistent lifecycle strategy across multiple classes.
- [ ] No unexpected mutable static shared state; singletons/jobs are reset or scoped appropriately.
- [ ] `@Transactional` is not misused to assume rollback of HTTP requests running on separate threads.
- [ ] Kafka topics/consumer groups/offsets and HTTP stub journals do not cross-contaminate.
- [ ] Asynchronous tests use bounded condition waits rather than fixed `Thread.sleep`.
- [ ] Cleanup touches only test-owned data or runs in isolated environments.
- [ ] Individual methods, classes, and the suite all run reliably; concurrency is tested if parallelism is enabled.
- [ ] Failures are reproducible via that exact method/class and traceable via test fixtures.
- [ ] Infrastructure is shared intentionally while business state stays isolated.

**Conclusion:** keeping integration tests runnable both independently and across an entire suite is a **state ownership boundary** problem. A reliable suite can share Spring TestContext and Testcontainers to save resources, provided each test provisions its own data, controls side effects, and avoids depending on another test's assumptions. That is the foundation for integration tests that are both technically valuable and stable in CI.
