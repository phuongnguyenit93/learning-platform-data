# Injecting Real Beans and Replacing Dependencies Deliberately

## 1. Why Bean Choice Determines Integration Test Value

In Spring Boot, a class can be instantiated with `new`, mocked with Mockito, or managed by Spring as a real bean. These three options are not equivalent in integration testing. If you manually call `new OrderService(...)`, the test may bypass transaction proxies, bean configuration, validation, or adapter behavior. If you replace the repository with a mock, the test no longer verifies SQL mappings, constraints, or atomicity in PostgreSQL. Conversely, if you turn on every bean and hit every real external service, tests become non-deterministic, network-dependent, and prone to unintended side effects.

The central question of this lesson is not "to mock or not to mock?", but rather:

> **Which boundaries must the test verify through real interactions, and which boundaries can be replaced with a controlled dependency while preserving the test goal?**

This lesson belongs to the **Spring TestContext** chapter in the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, focusing on designing integration tests across API, service, database, messaging, and external dependencies with JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to create CI-stable suites.

After this lesson, you will be able to:

1. Use Spring TestContext to inject **container-managed beans** into JUnit instead of instantiating them manually.
2. Distinguish real beans, Mockito mocks/spies, fake beans, and HTTP stubs by the boundary each verifies.
3. Use `@MockitoBean` and `@TestConfiguration` deliberately without undermining the integrations under test.
4. Combine real beans with PostgreSQL/Kafka Testcontainers and Spring `@DynamicPropertySource`.
5. Verify wiring, bean ambiguity, qualifiers, transaction proxies, context caching, and state isolation.
6. Design a multi-tiered test suite so no dependency is mocked everywhere without ever being verified for real.

## 2. What Does "Real Bean" Mean?

A **real Spring bean** is an object created or managed by the Spring `ApplicationContext`, complete with its configuration, dependency injection, bean post-processors, and proxies. "Real" here means **not replaced by a Mockito double at the boundary under examination**; it does not require every underlying dependency to be a live production resource.

Examples:

- `OrderController`, `OrderService`, and `OrderRepository` are all real beans; PostgreSQL runs inside Testcontainers. This is a valuable HTTP → service → database integration test path.
- `OrderService` is a real bean, while `ShippingQuoteClient` is replaced with a Mockito mock. The test still verifies the controller, service, persistence, and transactions; it **does not** test real HTTP serialization/sending by the shipping adapter.
- `ShippingQuoteClient` is a real bean configured to point at WireMock. When the test invokes the service, the HTTP client sends a real request, with a controlled stub on the receiving end. The test additionally covers HTTP request/response mapping.
- If `KafkaTemplate` is mocked, serializers, topics, broker ACLs, offsets, and consumers go untested. When the goal is the publisher/consumer path, use real Kafka in the test environment.

| Component | Bean in Spring? | Real external interaction? | What the test verifies |
| --- | --- | --- | --- |
| Original `@Autowired OrderService` | Yes | Depends on underlying adapters | Wiring, proxies, and service processing |
| Mockito `@Mock` created in plain JUnit | Not automatically | No | Simulated behavior; proves nothing about Spring wiring |
| Spring `@MockitoBean ShippingQuoteClient` | Yes, as a mock replacing the bean | Does not traverse replaced adapter | Gateway caller, handling simulated responses/errors |
| `@TestConfiguration` providing a fake | Yes, as a test implementation | Depends on the fake | Caller behavior against the fake's contract |
| Real HTTP client bean → WireMock | Yes | Yes, HTTP on test network | URL, headers, body, timeouts, serialize/deserialize |
| Spring Data repository → PostgreSQL Testcontainers | Yes | Yes, DB access over JDBC | Mappings, SQL, constraints, commit/rollback |
| Real producer/consumer → Kafka Testcontainers | Yes | Yes, broker communication | Schemas, topics, keys, acknowledgments, delivery |

**Scope-reading rule:** describe a test by the boundaries it **actually crosses**, not merely by its annotations. A `@SpringBootTest` can still behave like a near-unit test if most repositories and adapters are mocked.

## 3. Decision Diagram: Keep Real or Replace?

Consider an illustrative flow: HTTP `POST /orders` → `OrderService` → `OrderRepository` → PostgreSQL; the service fetches shipping fees via `ShippingQuoteClient`; after creating the order it writes `outbox_events` and a publisher emits `OrderCreated` to Kafka.

~~~mermaid
flowchart LR
    H["JUnit HTTP client"] --> C["OrderController (real)"]
    C --> S["OrderService (real)"]
    S --> R["OrderRepository (real)"]
    R --> DB[("PostgreSQL Testcontainers")]
    S --> Q{"ShippingQuoteClient"}
    Q --> M["Mockito mock / test fake"]
    Q --> W["Real HTTP client → WireMock"]
    S --> O[("Outbox real, same DB transaction")]
    O --> P["Outbox publisher"]
    P --> K[("Kafka Testcontainers")]
~~~

Choose boundaries by goal:

| Test goal | Keep real | Replace / isolate deliberately |
| --- | --- | --- |
| API validation and routing | Controller, service, and Spring MVC config | External dependencies unrelated to validation |
| Order and outbox transaction | Controller/service/repository, PostgreSQL, transaction manager | External shipping service via mock/fake; background publisher may be disabled in this test |
| Shipping HTTP API mapping | Real `ShippingQuoteClient` and JSON/HTTP serializer | External shipping server via WireMock |
| Publishing `OrderCreated` | Outbox publisher, serializer, Kafka producer, Kafka broker | Email API or out-of-scope external systems |
| Consumer processing Kafka and sending email | Real Kafka consumer, real HTTP client | External email API via HTTP stub |
| Pure price calculation | Price calculator/small service | Mock repository/adapter or omit Spring context |
| Cross-layer workflow | Target beans and broker/DB under test | Only external systems that cannot be safely controlled |

An application can have **multiple integration tests targeting different boundaries**, instead of one test pulling in all dependencies and becoming hard to debug.

## 4. How Spring TestContext Creates, Injects, and Reuses Beans

When JUnit Jupiter runs a class annotated with `@SpringBootTest`, Spring TestContext activates via Spring Boot's JUnit integration. It builds or reuses an `ApplicationContext` from the test configuration and injects beans into supported fields/constructors.

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderContextIT {
    @Autowired OrderService orderService;
    @Autowired OrderRepository orderRepository;

    @Test
    void usesManagedBeans() {
        assertThat(orderService).isNotNull();
        assertThat(orderRepository).isNotNull();
    }
}
~~~

This test only proves that the Spring context starts and can resolve beans; it **does not** prove order creation, DB reads, or successful transactions. Never treat `assertNotNull` as a complete integration test. Add real actions and real state assertions whenever that is your goal.

### 4.1. Do Not Construct Objects Manually in Place of Spring Wiring

~~~java
// Unsuitable if the goal is testing wiring or @Transactional.
OrderService service = new OrderService(repository, shippingClient);
~~~

An object created with `new` does not pass through Spring AOP proxies, `@Transactional`, security, event listeners, or application context customizers. With proxy-based Spring transactions, calls must go through the **bean proxy**; even calling `this.someTransactionalMethod()` inside the same bean bypasses the proxy.

Therefore, when verifying transactions, obtain beans from Spring and observe outcomes on the real database.

### 4.2. Differences Among `@SpringBootTest`, `@WebMvcTest`, and `@DataJpaTest`

| Annotation | Primary scope | Appropriate for | Do not extrapolate |
| --- | --- | --- | --- |
| `@SpringBootTest` | Broad application context, close to real app | Integration across service/repository/broker and HTTP if server enabled | That all external dependencies are automatically verified |
| `@WebMvcTest` | MVC slice, controllers, converters, related validation | Verifying request mapping, HTTP status/JSON at MVC layer | That repositories/services automatically run for real |
| `@DataJpaTest` | JPA/repository slice and test transactions | Queries, entity mappings, persistence layer | That controllers and brokers are in scope |
| JUnit + Mockito without Spring | Manually created objects and mocks | Unit testing algorithms | That Spring wiring, config, and proxies are verified |

Use slice tests when that is the goal; if the requirement is **real API → service → database**, pick a configuration covering those components and do not replace the whole service/repository layer with mocks.

## 5. Mockito Inside and Outside the Spring Context

### 5.1. Distinguishing `@Mock`, `@InjectMocks`, and `@MockitoBean`

In plain JUnit, Mockito provides `@Mock` and `@InjectMocks` to create objects/mocks outside Spring. They fit unit tests, yet placing Mockito's `@Mock` on a JUnit field **does not automatically replace the Spring bean** used by controllers or services.

In modern Spring Framework, `@MockitoBean` from `org.springframework.test.context.bean.override.mockito` replaces a bean inside the `ApplicationContext` with a Mockito mock. Older Spring Boot versions used `@MockBean` from Spring Boot Test. **Pick the annotation matching your Spring Framework/Spring Boot version**, and do not mix imports from the two API generations.

~~~java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@SpringBootTest
class OrderServiceIT {
    @Autowired OrderService orderService;

    // The ShippingQuoteClient bean injected into OrderService will be a mock.
    @MockitoBean
    ShippingQuoteClient shippingQuoteClient;
}
~~~

If the context has a single bean of type `ShippingQuoteClient`, type-based overriding usually suffices. With multiple beans of the same type or qualifiers/names, target the exact bean. When a test intends to replace **a bean that must already exist**, use `enforceOverride = true` (on versions supporting it) to prevent accidentally creating a new mock instead of overriding the target bean.

### 5.2. Why Is `enforceOverride` Useful?

A common misconfiguration: you intend to mock an adapter used by the production service, yet the test context does not actually contain that bean; a new mock is registered and the test still starts. At that point, the test no longer proves it replaced the real dependency.

~~~java
// When using a Spring Framework version supporting this attribute:
@MockitoBean(enforceOverride = true)
ShippingQuoteClient shippingQuoteClient;
~~~

This fails configuration early if no matching bean exists to override. It is especially valuable in integration tests where replacing the right HTTP gateway is a safety requirement so tests never accidentally hit a real external system.

**Note:** overriding can depend on bean names, qualifiers, bean scopes, and context hierarchies. Read Spring's error messages when multiple beans implement the same interface; do not add `@Primary` or arbitrary bean names just to make startup pass.

### 5.3. Mockito Mock vs. Spy

- **A mock** does not execute real methods unless stubbed. It is commonly used to replace external gateways, returning controlled responses or throwing simulated errors.
- **A spy** wraps a real instance and normally runs real methods; it fits narrow cases needing observation or partial stubbing, though stub setup can easily trigger unintended side effects.
- `@MockitoSpyBean` in Spring TestContext can wrap real beans on supported versions. With spies, when avoiding real method execution during stubbing, use `doReturn(...).when(spy).method(...)` rather than `when(spy.method(...)).thenReturn(...)`.

Avoid spying on `@Transactional` services casually just to "count invocations"; AOP proxies and internal calls can make tests confusing. Prefer assertions on DB state, HTTP responses, Kafka records, or HTTP stubs when behavior is the goal.

## 6. Hands-On Example: Real API/Service/Repository Beans, Mocking Only the HTTP Gateway

### 6.1. Illustrative Contract

Suppose a Spring Boot app has the following production components:

- `OrderController` handles `POST /orders` with `customerId`, `destinationZone`, and `items[]`.
- `OrderService` reads product prices from PostgreSQL, calls bean `ShippingQuoteClient.quote(zone, quantity)` for shipping fees, and writes `orders` and `outbox_events` in one transaction.
- Real `OrderRepository`/JDBC layer writes to the database and enforces constraints.
- `ShippingQuoteClient` has a production implementation making HTTP calls to an external shipping service.
- In this test, the outbox publisher is **paused** to isolate transaction testing without async Kafka processing.

Assumed tables: `products(sku, unit_price, stock)`; `orders(id, request_key, total_amount, ...)`; `outbox_events(id, order_id, request_key, event_type, ...)`. Table names, config, and HTTP contracts are illustrative examples, not automatically generated by the framework.

The test requires JUnit Jupiter, Spring Boot Test, Mockito, PostgreSQL Testcontainers, the PostgreSQL driver, JDBC, and a Docker runtime. `@MockitoBean` requires a Spring Framework version supporting that annotation; older versions can use the corresponding mock bean mechanism.

### 6.2. Illustrative Code

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "app.outbox.publisher.enabled=false"
)
class OrderApiWithShippingMockIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    // Only the bean calling the external shipping fee system is replaced.
    @MockitoBean(enforceOverride = true)
    ShippingQuoteClient shippingQuoteClient;

    private String sku;
    private String requestKey;

    @BeforeEach
    void fixture() {
        sku = "SKU-" + UUID.randomUUID();
        requestKey = "it-order-" + UUID.randomUUID();

        jdbc.update(
            "INSERT INTO products(sku, unit_price, stock) VALUES (?, ?, ?)",
            sku, new BigDecimal("100000.00"), 5
        );
    }

    @Test
    void createsOrderInRealDatabaseWithControlledShippingQuote() {
        // Arrange: simulate only the response from the external service.
        when(shippingQuoteClient.quote(eq("HCM"), eq(2)))
            .thenReturn(new BigDecimal("15000.00"));

        var headers = new HttpHeaders();
        headers.set("Idempotency-Key", requestKey);

        var request = Map.of(
            "customerId", "C-IT",
            "destinationZone", "HCM",
            "items", List.of(Map.of("sku", sku, "quantity", 2))
        );

        // Act: traverse real HTTP, controller, service, and repository.
        var response = http.exchange(
            "/orders",
            HttpMethod.POST,
            new HttpEntity<>(request, headers),
            String.class
        );

        // Assert: response and committed state.
        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);

        Long count = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
        BigDecimal total = jdbc.queryForObject(
            "SELECT total_amount FROM orders WHERE request_key = ?",
            BigDecimal.class, requestKey
        );
        Long outbox = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events WHERE request_key = ?",
            Long.class, requestKey
        );
        Integer remaining = jdbc.queryForObject(
            "SELECT stock FROM products WHERE sku = ?",
            Integer.class, sku
        );

        assertThat(count).isEqualTo(1L);
        assertThat(total).isEqualByComparingTo("215000.00");
        assertThat(outbox).isEqualTo(1L);
        assertThat(remaining).isEqualTo(3);

        verify(shippingQuoteClient).quote("HCM", 2);
    }

    @AfterEach
    void cleanupOwnedRows() {
        // Assumed schema: outbox is linked via request_key.
        // Delete only this test's data, never other tests' fixtures.
        if (requestKey != null) {
            jdbc.update(
                "DELETE FROM outbox_events WHERE request_key = ?",
                requestKey
            );
            jdbc.update(
                "DELETE FROM order_items WHERE order_id IN " +
                "(SELECT id FROM orders WHERE request_key = ?)",
                requestKey
            );
            jdbc.update(
                "DELETE FROM orders WHERE request_key = ?",
                requestKey
            );
        }
        if (sku != null) {
            jdbc.update("DELETE FROM products WHERE sku = ?", sku);
        }
    }
}
~~~

**Explaining what is real and what is simulated:**

| Boundary | Implementation in test | What do assertions protect? |
| --- | --- | --- |
| HTTP input → Spring MVC | Real `RANDOM_PORT` server, real `TestRestTemplate` | Request mapping, serialization, status |
| Controller → service → repository | Real Spring beans | Wiring, business logic, transaction proxy |
| Repository → PostgreSQL | Real JDBC + PostgreSQL Testcontainers | SQL, schema, commit, totals, and stock |
| Service → `ShippingQuoteClient` | Mockito mock replacing bean in context | Caller uses `15000.00` fee and exact arguments |
| Service → outbox DB | Real database | Outbox event written alongside business data |
| Shipping client → remote HTTP | **Not tested in this test** | Requires a dedicated HTTP adapter test |
| Outbox publisher → Kafka | **Not tested in this test** | Requires a dedicated real Kafka test |

**Do not conclude that the test above verified the shipping fee service or Kafka.** It verifies a chosen integration flow, with two out-of-scope dependencies controlled.

### 6.3. Assumptions to Adapt When Applying

- `app.outbox.publisher.enabled=false` is an **assumed application property** used to disable the publisher in this test, not a standard Spring Boot setting. Without it, control the publisher differently or assert outbox state appropriately.
- `ShippingQuoteClient`, `quote()`, table schemas, and API contracts are illustrative. The code only runs when matching beans, migrations, and classes exist.
- `@MockitoBean(enforceOverride=true)` requires a matching `ShippingQuoteClient` bean to replace. If the interface has multiple implementations, target the right bean name or qualifier.
- Product price `100000.00` × 2 plus shipping `15000.00` totaling `215000.00` is an **assumed rule**; real systems may apply taxes or discounts differently.
- `@AfterEach` cleans by request key. If other tables or background workers touch these rows, delete in foreign-key order and pause/wait for processing before deleting.
- Under `RANDOM_PORT` HTTP, request transactions run on server threads; `@Transactional` on the JUnit method **will not roll back** committed HTTP data. Owner-based cleanup or dedicated databases are required.
- `@DirtiesContext(AFTER_CLASS)` addresses cases where the Spring context may outlive a class-scoped PostgreSQL container; it carries startup cost and is not required on every test.

## 7. When to Mock a Bean vs. When to Use an HTTP Stub?

### 7.1. Mocking an Interface Is a Narrow Boundary

Replacing `ShippingQuoteClient` with Mockito gives fast responses, easy error injection, and network independence. When the goal is testing service/transaction behavior under shipping conditions, this is a reasonable choice.

Example error scenario:

~~~java
when(shippingQuoteClient.quote("HCM", 2))
    .thenThrow(new ShippingUnavailableException("simulated outage"));

// Send real request.
// If the API contract mandates HTTP 503 on temporary shipping failure:
// assert status == 503;
// assert orders(requestKey) == 0;
// assert outbox(requestKey) == 0;
// assert stock unchanged.
~~~

This scenario is only meaningful when using real service and database beans. If `OrderService` is also mocked, the test no longer verifies rollback behavior.

### 7.2. When Verifying the HTTP Client, Use WireMock or an HTTP Stub

If the goal is verifying `HttpShippingQuoteClient` itself, keep it as a real bean and point its outbound URL to an HTTP stub. Replacing that interface with Mockito skips critical bugs: wrong path, missing authentication headers, JSON schema mismatches, timeouts, retries, or serialization/deserialization errors.

Conceptual sketch:

~~~java
// Assumes shippingStub (WireMockServer) started before the Spring context.
@DynamicPropertySource
static void shippingProperties(DynamicPropertyRegistry registry) {
    registry.add("clients.shipping.base-url", shippingStub::baseUrl);
}

// HTTP stub:
// GET /shipping/quotes?zone=HCM&quantity=2
// -> 200 {"amount":15000.00}
//
// Invoke real HttpShippingQuoteClient bean through OrderService.
// Verify the HTTP stub received the right path/headers and the app parsed the amount correctly.
~~~

Property names and HTTP contracts depend entirely on the application. Such a test needs stub setup, response mappings, and request journal resets per test for suite stability; the snippet above is a design sketch, not a complete test.

### 7.3. Selection Rules per Layer

| Goal | Appropriate replacement | Avoid doing |
| --- | --- | --- |
| Service reacts properly when shipping rejects | `@MockitoBean` on gateway | Mocking the service under test itself |
| Gateway sends valid JSON/headers over HTTP | HTTP stub, keeping real adapter | Mocking the gateway itself and claiming HTTP contract passes |
| Repository SQL and transactions | Real PostgreSQL | Mocking the repository and concluding DB passes |
| Kafka serializer/topic/key | Kafka Testcontainers | Mocking `KafkaTemplate` and concluding broker passes |
| Pure computation | Unit test with plain objects | Starting unnecessary Spring context, DB, or broker |
| Notification consumer → Email API | Real Kafka + HTTP stub | Sending real emails in PR CI |

A sound strategy has **tests for each boundary**. Mocking a dependency in test A is completely fine when test B verifies that dependency directly using appropriate test resources.

## 8. `@TestConfiguration` and Deliberate Fake Beans

Not every situation calls for Mockito. A stateful, deterministic **fake** is often cleaner when reusing the same implementation across cases or simulating a richer contract than a chain of `when(...).thenReturn(...)`.

### 8.1. Test-Only Configuration and `@Import`

Suppose a service requires a `Clock` to compute order expiration dates. You can supply a fixed `Clock` bean in tests:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.context.annotation.Import;

@TestConfiguration(proxyBeanMethods = false)
class FixedClockConfig {
    @Bean
    @Primary
    Clock fixedClock() {
        return Clock.fixed(
            Instant.parse("2026-01-15T10:00:00Z"),
            ZoneOffset.UTC
        );
    }
}

@SpringBootTest
@Import(FixedClockConfig.class)
class OrderExpiryIT {
    @Autowired Clock clock;
    @Autowired OrderService orderService;

    @Test
    void usesDeterministicTime() {
        assertThat(clock.instant())
            .isEqualTo(Instant.parse("2026-01-15T10:00:00Z"));
        // Call real service and verify expiration rules.
    }
}
~~~

`@TestConfiguration` marks configuration exclusively for tests; `@Import` makes its usage explicit. `@Primary` prioritizes the fake clock when another `Clock` bean exists for type-based injection. However, it **does not guarantee the production clock bean is removed or prevented from initializing**; if the production bean has startup side effects, use conditions/profiles or a proper bean override mechanism.

**Use explicit bean names and qualifiers** if the app defines multiple `Clock` beans. If production services inject via `@Qualifier("businessClock")`, adding `@Primary` to a differently named bean may fail to inject the fake into the service.

### 8.2. Fakes Are Not Always Safer Than Mocks

A fake can hold internal state (maps, counters, queues) and be reused across tests via the Spring context cache. Without proper resets, test results become order-dependent. When fakes serve concurrent requests, thread safety also matters. The upside of a fake is simulating a small contract cleanly; the downside is keeping it aligned with the real contract.

### 8.3. `@Primary` Does Not Mean Replacing the Original Bean

~~~java
@TestConfiguration
class TestGatewayConfig {
    @Bean
    @Primary
    ShippingQuoteClient deterministicQuoteClient() {
        return (zone, quantity) -> new BigDecimal("15000.00");
    }
}
~~~

For a suitable functional interface, this registers an extra implementation preferred during type-based injection. **The production bean may still be registered and initialized**, and injection points using bean names or qualifiers may skip the fake. If tests must strictly guarantee external shipping is never contacted, use conditional configuration so the production bean is not created, use proper bean overriding, or block outbound networking in the test environment.

Use `@Primary` to select a bean, not as proof that the external component was excluded from the context.

## 9. Qualifiers, Bean Names, and Multiple Implementations

In real applications, both `DomesticShippingQuoteClient` and `InternationalShippingQuoteClient` might implement `ShippingQuoteClient`. Then `@Autowired ShippingQuoteClient` is ambiguous without `@Primary` or a qualifier.

~~~java
@Service
class OrderService {
    private final ShippingQuoteClient shipping;

    OrderService(
        @Qualifier("domesticShippingQuoteClient")
        ShippingQuoteClient shipping
    ) {
        this.shipping = shipping;
    }
}
~~~

In tests, override **the exact bean** the service consumes:

~~~java
@MockitoBean(name = "domesticShippingQuoteClient",
             enforceOverride = true)
ShippingQuoteClient shipping;
~~~

This syntax illustrates name-based selection in Spring Framework supporting `@MockitoBean`. When targeting by name, ensure the target bean has a compatible type. If field names act as fallback qualifiers, two test classes using different field names can end up creating separate context cache configurations despite mocking the same type.

**Diagnostic steps when the wrong bean is injected:**

1. List all beans implementing the interface in the context along with their actual bean names.
2. Inspect `@Qualifier`, `@Primary`, and profile/conditional properties.
3. When overriding a bean, specify the target name or qualifier explicitly and require overriding an existing bean where appropriate.
4. Execute a real request and observe side effects rather than only checking that a mock field is non-null.
5. Do not alter production wiring arbitrarily just to make tests "easier to inject" if doing so breaks contracts.

## 10. Context Caching and Test Double State

Spring TestContext caches `ApplicationContext` instances to avoid booting from scratch for every test class. This is an important optimization, but introduces two categories of risk:

1. **Mock/fake state:** stubbings, invocation histories, and in-memory state can outlive a single method without proper resets.
2. **Dependency lifecycles:** a context holds connection pools or HTTP clients pointing to a prior class's PostgreSQL container/stub; once that resource stops, later classes reuse the stale context and fail to connect.

### 10.1. Do Not Use Global Mutable State to Configure Tests

~~~java
// Risky under parallel execution or context reuse:
System.setProperty("clients.shipping.base-url", oneTestStubUrl);
~~~

Changing a property after a bean is constructed does not make the bean re-read the URL if it cached the value in a field. Instead, use `@DynamicPropertySource` or appropriate test config **before context startup**. Do not rely on `@BeforeEach` mutating global system properties for shared application contexts.

### 10.2. Keeping Tests Independent

- Use fixtures with unique request keys, SKUs, and event IDs; query the DB by the test's own IDs.
- Define Mockito stubbings per test or in clear setup; never let one method rely on stubbing from an earlier test.
- Understand reset semantics in your version of Spring's Mockito test integration; if resetting manually, never reset a mock while an async request is still in flight.
- Reset HTTP stub request journals when stubs are not shared concurrently; under parallel runs, consider separate stubs or correlation IDs.
- For class-scoped containers, ensure the Spring context never outlives a stopped datasource/client. Use `@DirtiesContext(classMode = AFTER_CLASS)` where appropriate, accepting its cost.
- Avoid scattering `@DirtiesContext` across every test: it evicts the context from cache, **without cleaning external databases, Kafka topics, or request journals**.

### 10.3. Mock Beans Also Affect Context Cache Keys

Bean override configuration is part of test context configuration. Two classes with different sets of `@MockitoBean`s or qualifiers require separate contexts. That is normal when testing different boundaries. However, arbitrarily renaming fields or sprinkling mocks everywhere inflates context counts, slows the suite, and complicates debugging.

Group classes with compatible configurations cleanly; never force context reuse when test dependencies have different lifecycles.

## 11. Side Effects, Transactions, and Two-Way Testing

Keeping real beans matters because real behavior must either produce or withhold side effects per contract. For instance, when `ShippingQuoteClient` rejects or times out:

| Scenario | Real beans that must run | Replaced dependency | Behavioral assertions |
| --- | --- | --- | --- |
| Shipping quote returns 15,000 | Controller, service, repository, DB | Mockito shipping gateway | One order with right total, stock decremented, one outbox row |
| Shipping gateway raises transient error | Controller, service, DB transaction | Mockito throws simulated exception | Error response per contract; no unintended order/outbox/stock updates |
| Outbox write fails | Real service, repository, DB transaction | Shipping mock returns valid quote; DB raises controlled error | Order and stock roll back; nothing published |
| Gateway HTTP mapping bug | Real HTTP shipping adapter | External HTTP server replaced by WireMock | Headers/path/JSON/timeouts match |
| Kafka publish fails | Outbox publisher, Kafka producer, broker | Other external systems stubbed | Outbox remains retryable, not falsely marked published |

An HTTP 4xx/5xx response does not by itself prove the database remained untouched. Inspect the database **after the HTTP request completes and transactions finish**. Similarly, Mockito `verify(service).create(...)` does not prove a transaction committed: `verify` only proves a method was called.

When testing failures occurring mid-write, inject the fault at the right point to verify genuine rollback; validation errors blocked at the controller do not test atomicity between `orders` and `outbox_events`.

## 12. Common Mistakes When Replacing Dependencies

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Mocking `OrderService` in API → DB test | Skips business logic and transactions | Keep service/repository real; replace only external gateway |
| Mocking `JpaRepository` and claiming SQL works | Never hits the database | PostgreSQL Testcontainers and post-commit assertions |
| Using Mockito `@Mock` expecting Spring service to receive it | Service still uses real Spring bean | Use `@MockitoBean` or proper Spring test config |
| Using `@MockitoBean` when target bean does not exist | Registers a brand-new mock instead of overriding | Use `enforceOverride = true` and right name/qualifier |
| Multiple beans implement same interface | Overrides wrong implementation or fails startup | Specify explicit bean name or qualifier |
| Using `@Primary` assuming production bean is never created | Production bean may still contact external service on init | Use conditions/profiles/bean overrides or block network |
| Mocking HTTP client in JSON/timeout tests | Fails to test wire protocol | Real adapter + WireMock |
| Mocking `KafkaTemplate` in publisher tests | Fails to test topics/serializers/broker | Kafka Testcontainers |
| Spy bean triggers side effects inside `when(spy.method())` | Real method executes during stubbing | Use `doReturn` or switch to an appropriate mock/fake |
| Calling `new OrderService(...)` to test Spring transactions | Bypasses proxies | Inject Spring bean via `@Autowired` |
| Changing URL via `System.setProperty` post-startup | Bean already cached old URL | `@DynamicPropertySource` before initialization |
| Putting `@Transactional` on HTTP test expecting DB rollback | Server request runs on different thread/transaction | ID-based cleanup or dedicated database |
| Shared mock retains stale stubbings | Order-dependent tests | Lifecycle-aligned setup/resets and test isolation |
| Enabling all real external dependencies over the Internet | Flaky tests, unintended side effects | Use containers/stubs per boundary and block production URLs |

## 13. Applied Exercise: Designing Bean Boundaries for a Payment System

A Spring Boot service has:

- `PaymentController` accepting `POST /payments`.
- `PaymentService` validating invoices and amounts.
- `InvoiceRepository` and `PaymentRepository` backed by PostgreSQL.
- `FraudScreeningClient` making HTTP calls to a risk-scoring service.
- `PaymentOutboxPublisher` sending `PaymentCaptured` to Kafka.
- `LedgerConsumer` calling a Ledger API over HTTP.

Design at least **four tests**. For each test, specify real beans, replaced beans/services, fixtures, and key assertions:

| Test | Real beans / resources | Deliberate replacements | Key assertions |
| --- | --- | --- | --- |
| Create valid payment | Controller, service, repositories, PostgreSQL | `FraudScreeningClient` mock returns approval; publisher disabled if needed | One payment, PAID invoice, and outbox row in the same transaction |
| Fraud rejects | Controller, service, PostgreSQL | Fraud mock returns rejection | Proper HTTP/business error; no payment/outbox created, invoice unchanged |
| Fraud HTTP contract | Real `HttpFraudScreeningClient` | Fraud HTTP server via WireMock | URL, headers, JSON, timeouts/retries correct |
| Publish payment event | Real outbox publisher, Kafka producer/broker | Ledger API out of scope | `PaymentCaptured` has right topic/key/payload; outbox state updated |
| Consumer → Ledger | Real Kafka consumer + real HTTP client | External Ledger API via HTTP stub | Exactly one request per `eventId`; errors/replays follow contract |

**Reasoning question:** if you replace `PaymentRepository` with a mock in the first test, can you still prove the idempotency-key unique constraint, the combined invoice + outbox transaction, and post-commit data? The answer is **no**. Those guarantees require real repositories and a real database at the test boundary.

**Extension exercise:** explain when `@MockitoBean(name=...)` is necessary, and why a `@TestConfiguration` adding a `@Primary` bean can still allow the production HTTP bean to initialize. Propose safe mechanisms to control outbound calls in CI.

## 14. Pre-CI Review Checklist

- [ ] Clearly documents which boundaries **must use real beans/resources** and which may be replaced.
- [ ] Controllers, services, and repositories are real in tests verifying HTTP → transaction → PostgreSQL.
- [ ] External dependencies are replaced cleanly at a single interface/bean without mocking upward into business logic under test.
- [ ] Unit-test Mockito `@Mock` is not confused with Spring TestContext bean overrides.
- [ ] `@MockitoBean`/`@TestConfiguration` match the project's Spring version.
- [ ] With multiple implementations, the exact bean name/qualifier is targeted; `enforceOverride` is used where needed.
- [ ] Does not assume `@Primary` removes the production bean.
- [ ] HTTP client tests use the real adapter + HTTP stub rather than mocking the client itself.
- [ ] Kafka tests use a real Kafka broker and in-scope serializers/consumers.
- [ ] PostgreSQL Testcontainers uses dynamic endpoints and matching schemas/migrations.
- [ ] Fixtures are isolated by request key/event ID; assertions inspect post-commit data.
- [ ] Does not rely on JUnit method rollbacks to clean up server-side HTTP transactions.
- [ ] Mock/fake state, HTTP stub journals, and Spring context cache have clear lifecycles.
- [ ] Covers happy paths, dependency failures, and forbidden side effects.
- [ ] No test configuration allows outbound clients to accidentally reach production.
- [ ] Running a single method, a class, or the full suite produces consistent results under the same contract.

**Core principle:** Spring TestContext lets tests execute **real beans** using the application's wiring, yet integration test quality depends on the boundaries you intentionally preserve or replace. Keep controllers, services, repositories, databases, and messaging real whenever they are the target of verification; mock or fake only out-of-scope dependencies, and use HTTP stubs when testing adapters over the wire. State clearly what each test **did** and **did not** prove so the suite remains trustworthy in CI.
