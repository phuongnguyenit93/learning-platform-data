# Adding Required Configuration Without Accidentally Loading the Entire Application

## 1. Problem: one bean is missing—why did the whole application start up?

In a controller test, you only want to verify that `POST /orders` with `quantity=0` returns HTTP 400. The test uses `@WebMvcTest`, yet the controller depends on `OrderService` and Spring throws `NoSuchBeanDefinitionException`. A quick fix is switching to `@SpringBootTest` or adding `@Import(ProductionApplicationConfig.class)` to silence the error.

The test might pass, yet Spring may simultaneously initialize datasources, Kafka consumers, schedulers, HTTP clients, or unrelated migrations. Then a validation test fails because the broker is not up or a scheduled job collides with another test's data. This is a sign that **configuration expanded the test scope**.

In module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, learners design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. Practical tools include **JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation** so the suite stays stable in CI. This lesson in chapter **Spring Boot and Test Slices** answers the question:

> How do you supply the exact missing configuration for a test slice without pulling in the entire application bean graph?

After this lesson, you can:

- Choose the right slice for MVC, JPA, JSON, JDBC, and HTTP clients.
- Distinguish beans intentionally loaded by a slice from beans excluded from its scope.
- Add small collaborators via `@Import`, `@TestConfiguration`, `@Bean`, or proper boundary mocks.
- Combine Testcontainers without turning every test into `@SpringBootTest`.
- Inspect context scope, transaction boundaries, fixture state, and CI risks.
- Determine when a full integration test is needed instead of continuing to expand a slice.

**Principle:** when a slice reports a missing bean, decide **whether that bean belongs to the contract under test or to the rest of the system** before adding configuration.

## 2. Running example: the Order application

Suppose a Spring Boot application has this flow:

1. `POST /orders` reaches `OrderController`, is validated, and passes to `OrderService`.
2. The service writes `orders` and `outbox_events` in a single PostgreSQL transaction.
3. The publisher sends `order.created` to Kafka.
4. `ReservationConsumer` calls the Inventory HTTP API to reserve stock.
5. The consumer updates the order status to `CONFIRMED` or `REJECTED`.

```mermaid
flowchart LR
    CL["HTTP client"] --> C["OrderController"]
    C --> S["OrderService"]
    S --> DB[("PostgreSQL")]
    S --> O["Outbox"]
    O --> K[("Kafka")]
    K --> RC["ReservationConsumer"]
    RC --> I["Inventory HTTP"]
    RC --> DB
```

A real application also has `SecurityFilterChain`, `@ControllerAdvice`, JSON modules, scheduled publishers, exception mappers, database migrations, and many `@Configuration` beans. **No single test automatically needs to load all of them.**

| Objective | Boundaries that must be real | Boundaries that can be replaced or skipped |
| --- | --- | --- |
| Event JSON matches schema | Jackson/serializer/modules for the event | HTTP server, DB, Kafka |
| POST missing SKU returns 400 | Spring MVC, JSON, validation, relevant filters | `OrderService` can be mocked; DB/Kafka unneeded |
| Unique constraint works | Hibernate/JPA, real PostgreSQL and schema | Controller, Kafka, Inventory |
| HTTP client handles 503 error | HTTP client and fake HTTP response/stub | Controller, outbox, broker |
| Order/outbox written atomically | Service, transaction, repository, PostgreSQL | Publisher/Kafka if out of scope |
| Full flow API → Kafka → Inventory → DB | Corresponding components/protocols running for real | External Inventory can use an HTTP stub |

**A slice can still be a narrow-scope integration test.** It checks collaboration between the framework and components within one boundary, without promising to prove the entire system path.

## 3. What do Spring Boot test slices actually do?

`@WebMvcTest`, `@DataJpaTest`, `@JdbcTest`, `@JsonTest`, and `@RestClientTest` are specialized Spring Boot bootstraps using component selection, type-exclude filters, and **scoped auto-configuration**. They are not simply `@SpringBootTest` with a few beans deleted at random.

```mermaid
flowchart TD
    A["Define test objective"] --> B{"Choose slice"}
    B --> W["@WebMvcTest"]
    B --> J["@DataJpaTest"]
    B --> S["@JsonTest"]
    B --> R["@RestClientTest"]
    W --> M["MVC, converters, validator, web infrastructure"]
    J --> DB["JPA, repository, datasource, transaction"]
    S --> JSON["JSON mapper and test support"]
    R --> HTTP["HTTP client builder + mock server"]
    M --> X["Add only genuinely needed beans"]
    DB --> X
    JSON --> X
    HTTP --> X
```

| Annotation | Focus of testing | What must not be assumed |
| --- | --- | --- |
| `@WebMvcTest` | Controller, request mapping, JSON/validation, appropriate web components | Services, repositories, Kafka are automatically present |
| `@DataJpaTest` | JPA entities/repositories, datasource, transactions | HTTP server, listeners, all domain services are present |
| `@JdbcTest` | JDBC, datasource, transactions | JPA or all custom repositories are auto-loaded |
| `@JsonTest` | JSON mapper, serializer/deserializer, JSON test utilities | Kafka broker/REST routes are running |
| `@RestClientTest` | HTTP client, request/response mapping, supporting mock HTTP server | App opens an HTTP server or makes real TCP connections |
| `@SpringBootTest` | Full Boot context per configuration | Every endpoint is CI-safe by default |

Spring Boot can locate the application's root `@SpringBootConfiguration` when building a slice, yet knowing the root config **does not mean** all `@Service` and `@Component` beans are created. The bean set depends on slice filters, Boot version, security modules, and custom `@Import`/scans.

## 4. Choose the “cut line” before fixing the context

Before adding beans, answer:

1. **System under test (SUT):** which components or protocols must run for real?
2. **Framework support:** which MVC converters, validators, JPA transactions, or JSON modules are needed to test the SUT?
3. **Out-of-scope boundaries:** which collaborators can be mocked/stubbed?
4. **Must not start:** which background publishers, unrelated datasources, external API clients, or listeners?
5. **Evidence:** which assertions prove the outcome rather than just `contextLoads`?

Validation example:

```text
SUT                = OrderController + MVC binding + Bean Validation
Real framework     = MockMvc, Jackson, ControllerAdvice, intentional filters
Mocked boundary    = OrderService
Must not start     = PostgreSQL, Kafka consumer, outbox scheduler
Then               = 400 + error contract; OrderService not called
```

Transaction example:

```text
SUT                = OrderService + transaction + outbox writer
Real framework     = Spring transaction manager, JPA
Real dependency    = PostgreSQL Testcontainers
Not needed         = HTTP controller, Kafka publisher, Inventory adapter
Then               = order and outbox commit together or roll back together
```

If a test ends up importing services, repositories, transaction managers, Kafka listeners, HTTP clients, and schedulers one after another, **the test likely no longer belongs in the chosen slice**. In that case, designing an explicit full integration test is usually less risky.

## 5. `@WebMvcTest`: mock exactly what sits outside the web boundary

Suppose the controller is:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping
    ResponseEntity<CreateOrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        OrderCreated result = orders.create(request);
        return ResponseEntity.accepted()
            .body(new CreateOrderResponse(result.orderId()));
    }
}
```

With `@WebMvcTest(OrderController.class)`, Spring intentionally does not load the entire service layer. Thus missing `OrderService` **is not necessarily a bug**: it is simply a boundary that must be replaced or a sign the test scope must change.

### 5.1. Supplying collaborators via mocks

Example for Spring versions supporting `@MockitoBean`:

```java
@WebMvcTest(OrderController.class)
class CreateOrderWebMvcTest {

    @Autowired MockMvc mvc;

    @MockitoBean OrderService orders;

    @Test
    void givenMissingSku_whenPostingOrder_thenReturns400WithoutCallingService()
            throws Exception {

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"externalOrderId":"it-001","quantity":2}
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(orders);
    }
}
```

`@MockitoBean` exists in newer Spring Framework releases; for older Spring Boot projects using `@MockBean`, use the annotation matching your version. The snippet assumes `CreateOrderRequest` has a validation constraint requiring a non-empty SKU and security does not block the request beforehand. Add imports and domain classes for a real project.

The test proves **request mapping, JSON binding, validation, the 400 response**, and that the service is not called. It **does not prove** the service writes to PostgreSQL, outbox commits, or Kafka works.

### 5.2. When tests return 401/403 instead of 400

A web slice may include Spring Security filters. If a request is unauthenticated or lacks a CSRF token per policy, it is blocked before validation.

- If the test needs to verify security: configure appropriate test users/CSRF (e.g., Spring Security Test), keep the real filter chain, and assert behavior.
- If the scope is strictly MVC binding: `@AutoConfigureMockMvc(addFilters = false)` can be used **intentionally** to skip servlet filters in that case. Do not call it an authentication test.

Do not import the entire security configuration just to turn a validation test green; decide whether the security boundary is part of the target.

### 5.3. Adding `ControllerAdvice`, converters, validators

`@WebMvcTest` can auto-detect web components such as `@ControllerAdvice` and `Converter`, depending on scan/filter scope and version. If a specialized handler is not loaded and belongs to the contract:

```java
@WebMvcTest(OrderController.class)
@Import(OrderExceptionAdvice.class)
class CreateOrderErrorContractWebMvcTest {
    @Autowired MockMvc mvc;
    // Add only the advice identified as required for HTTP errors.
}
```

Check whether the advice was already detected to avoid duplicate beans. Import **specifically** a standalone mapper/validator when needed; never import a `WebAndPersistenceConfiguration` that also carries datasource or Kafka beans.

## 6. `@TestConfiguration`: adding small beans intentionally

When a controller or converter needs a `Clock` to produce deterministic timestamps, we can supply `Clock` without starting schedulers:

```java
@WebMvcTest(OrderController.class)
@Import(CreateOrderWebMvcTest.FixedClockConfig.class)
class CreateOrderWebMvcTest {

    @MockitoBean OrderService orders;

    @TestConfiguration(proxyBeanMethods = false)
    static class FixedClockConfig {
        @Bean
        Clock testClock() {
            return Clock.fixed(
                Instant.parse("2030-01-01T00:00:00Z"),
                ZoneOffset.UTC
            );
        }
    }

    @Autowired Clock clock;

    @Test
    void usesFixedBusinessTime() {
        assertThat(Instant.now(clock))
            .isEqualTo(Instant.parse("2030-01-01T00:00:00Z"));
    }
}
```

This pattern illustrates supplying a small bean; to test controller behavior, the real controller/mapper must inject `Clock` and assertions must observe responses driven by that clock. If multiple beans share the type, `@Primary` or a qualifier may be needed; do not enable global bean overriding just to avoid understanding bean selection.

Spring Boot's `@TestConfiguration` is designed to **supplement test configuration**. Nested static `@TestConfiguration` classes can often be discovered by Spring Boot; use `@Import` to state configuration sources explicitly rather than relying on ambiguous discovery rules.

| Need | Usually suitable solution | Why |
| --- | --- | --- |
| One bean for a single test class | Nested static `@TestConfiguration` | Local scope, minimal side effects |
| Custom formatter shared across classes | Top-level `@TestConfiguration` + `@Import` | Intentional reuse |
| Special business payload | Fixture/builder inside test | Keeps Given close to assertions |
| Testcontainer mapped port | `@DynamicPropertySource` | Runtime-generated value, not hardcoded |
| Service with many out-of-slice dependencies | Mock boundary or choose another test | Avoids expanding bean graph |

**Do not confuse `@TestConfiguration` with a nested `@Configuration`:** a regular `@Configuration` class can interfere with Spring Boot's primary application configuration lookup. Test-only configuration must use the appropriate mechanism.

## 7. `@Import`: import leaf beans instead of pulling the entire graph

`@Import` does not guarantee a small dependency graph. Importing a configuration class can drag in other beans via constructors, `@Bean`, `@Enable...`, `@ComponentScan`, or further imports.

| What to add | Safer approach | Avoid |
| --- | --- | --- |
| A `@ControllerAdvice` | `@Import(OrderExceptionAdvice.class)` | `@Import(WebAndDataConfig.class)` |
| Custom Jackson module | Import dedicated JSON module/config | Importing the entire messaging config |
| Pure-Java business validator | Import validator or dedicated bean | Importing service along with repository |
| A mapper | Import standalone mapper class | Pulling the full domain graph |
| HTTP interceptor | Test configuration providing only the interceptor | Importing all HTTP clients |
| Test `Clock` | Fixed Clock bean | Enabling scheduling just to get a clock |

Example:

```java
@WebMvcTest(OrderController.class)
@Import({
    OrderExceptionAdvice.class,
    OrderRequestNormalizer.class
})
class OrderRequestWebMvcTest {
    // ...
}
```

`OrderRequestNormalizer` here is an illustrative component assumed to have no database dependency. If its constructor requires `OrderRepository`, revisit the normalization design or determine whether the test genuinely requires the persistence boundary.

### 7.1. Spotting signs of unintended slice bloat

- A test meant only for MVC demands `spring.datasource.url`.
- Spring startup logs show Kafka listeners, Flyway migrations, or schedulers.
- The context initializes many out-of-scope services/repositories.
- You keep adding mock beans just so the context can load.
- A broad `@ComponentScan` or an import of the `@SpringBootApplication` class itself is present.

Stop patching this by adding more imports. Find the **smallest** bean truly needed or reconsider the scope.

## 8. Why can `@ComponentScan` break a slice?

A configuration such as:

```java
@TestConfiguration
@ComponentScan("com.example.orders")
class EverythingForTestConfiguration {
}
```

can bring into the Spring context components that the slice intentionally excludes. Likewise, if the application's `@SpringBootApplication` declares a custom `@ComponentScan` that fails to preserve slice type-exclude filters, the slice can load much more broadly than expected.

Prefer `@Import(SpecificMapper.class)` or a small `@Bean`. If the application genuinely needs custom component scanning, inspect how Spring Boot exclude filters work in that version instead of adding `@ComponentScan` in tests to make errors vanish.

During review, open the import graph of any `@Configuration`: an innocent-looking class name may contain `@EnableScheduling` or `@Import(EverythingConfig.class)` inside, activating background jobs and service clients.

## 9. `@DataJpaTest` + PostgreSQL Testcontainers

Testing mappings, SQL, and unique constraints on PostgreSQL does not require starting an HTTP server or Kafka:

```java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired OrderRepository repository;
    @Autowired EntityManager entityManager;

    @Test
    void givenValidOrder_whenSavingAndReloading_thenMappingIsPreserved() {
        String externalId = "it-" + UUID.randomUUID();
        Order order = OrderFixtures.pendingOrder(
            externalId, "BOOK-01", 2
        );

        repository.saveAndFlush(order);
        entityManager.clear();

        Order reloaded = repository.findByExternalOrderId(externalId)
            .orElseThrow();
        assertThat(reloaded.getSku()).isEqualTo("BOOK-01");
        assertThat(reloaded.getStatus()).isEqualTo(OrderStatus.PENDING);
    }
}
```

This illustrative code needs corresponding repositories/entities/fixtures/schema/imports. `@AutoConfigureTestDatabase(replace=NONE)` prevents replacing the real datasource with an embedded database. Some Boot versions have refined datasource-replacement rules; still verify the test genuinely runs against PostgreSQL.

`@DataJpaTest` normally runs each test inside a test-managed transaction and **rolls back** by default. `saveAndFlush()` forces SQL execution, useful for mappings and constraints, yet **does not prove commit**. Tests across HTTP server threads or Kafka consumers run outside the test's transaction and can commit independently; do not rely on `@DataJpaTest` rollback to clean up those side effects.

### 9.1. Real migrations and schema

When the goal includes SQL dialect, JSONB, constraints, or Flyway/Liquibase migrations, use real PostgreSQL and verify the schema was created properly:

- For migration tests, start from a database/schema in a known state (usually empty) and let production migrations run.
- Do not use `ddl-auto=create-drop` in every test and claim migrations were verified.
- Even when only testing JPA mappings, the test schema should still match the production schema.
- Do not import `Application.class` just to “get migrations”; use appropriate data-layer setup or a dedicated migration integration test.

Migration auto-configurations can participate in `@DataJpaTest` depending on dependencies/conditions; verify from logs or database state in your actual version rather than assuming.

## 10. `@JdbcTest` when only JDBC is needed

`@JdbcTest` fits when the repository uses `JdbcTemplate` directly without JPA:

```java
@JdbcTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@Import(OrderJdbcRepository.class)
class OrderJdbcRepositoryIT {
    @Autowired JdbcTemplate jdbc;
    @Autowired OrderJdbcRepository repository;

    // Register Testcontainers datasource per class/suite setup.
}
```

`OrderJdbcRepository` is an illustrative class; `@JdbcTest` does not automatically component-scan arbitrary custom repositories. Import **only the class under test**, without dragging in all domain services. If code depends on `EntityManager`/JPA mapping, `@DataJpaTest` fits better than importing Hibernate into a JDBC slice.

Slices for other data technologies follow the same principle: choose the technology under verification, add only needed collaborators, and isolate data.

## 11. `@JsonTest`: add only the JSON modules under test

To verify that the `order.created` event serializes per contract:

```java
@JsonTest
class OrderCreatedJsonTest {
    @Autowired JacksonTester<OrderCreatedEvent> json;

    @Test
    void givenOrderEvent_whenSerializing_thenContainsContractFields()
            throws IOException {
        OrderCreatedEvent event = new OrderCreatedEvent(
            "order-1", "BOOK-01", 2
        );
        assertThat(json.write(event))
            .hasJsonPath("$.orderId");
    }
}
```

This illustrates the domain event and JSON tester; full contract assertions must check **values**, enums, timestamps, required fields, and backward compatibility. If custom Jackson serializers/modules are needed:

```java
@JsonTest
@Import(OrderEventJsonConfig.class)
class OrderCreatedJsonTest {
    // OrderEventJsonConfig supplies only the needed JSON modules.
}
```

Do not import `OrderMessagingConfig` containing Kafka producers/consumers just for one serializer. A JSON slice does not prove the event was published to the right Kafka topic or handled by a consumer; write a separate messaging integration test for that.

## 12. `@RestClientTest`: testing client-side HTTP without loading a server

`@RestClientTest` provides client-side HTTP support and `MockRestServiceServer` for Spring Boot-integrated `RestClient`/`RestTemplate` types. Suppose the application has:

```java
final class InventoryHttpClient {
    private final RestClient http;

    InventoryHttpClient(RestClient.Builder builder,
                        InventoryProperties properties) {
        this.http = builder
            .baseUrl(properties.baseUrl())
            .build();
    }

    Reservation reserve(String orderId, String sku, int quantity) {
        return http.post()
            .uri("/reservations")
            .contentType(MediaType.APPLICATION_JSON)
            .body(new ReservationRequest(orderId, sku, quantity))
            .retrieve()
            .body(Reservation.class);
    }
}
```

`InventoryProperties` is a hypothetical config type; ensure the slice provides this bean (for example `@EnableConfigurationProperties(InventoryProperties.class)` in a small configuration) or switch to a constructor taking an explicit base URL. Crucially, the client must be built **from the builder attached to the mock server**, rather than creating another HTTP client that bypasses the setup.

Mapping test example:

```java
@RestClientTest(InventoryHttpClient.class)
@TestPropertySource(
    properties = "inventory.base-url=https://inventory.test"
)
@EnableConfigurationProperties(InventoryProperties.class)
class InventoryHttpClientTest {

    @Autowired InventoryHttpClient client;
    @Autowired MockRestServiceServer server;

    @Test
    void givenReservedResponse_whenCallingInventory_thenParsesResult() {
        server.expect(requestTo(
                "https://inventory.test/reservations"))
            .andExpect(method(HttpMethod.POST))
            .andRespond(withSuccess(
                """
                {"reservationId":"res-1","status":"RESERVED"}
                """,
                MediaType.APPLICATION_JSON
            ));

        Reservation actual = client.reserve(
            "order-1", "BOOK-01", 2
        );

        assertThat(actual.status()).isEqualTo("RESERVED");
        server.verify();
    }
}
```

This snippet applies to Spring Boot/Framework versions supporting `RestClient` and matching test support. If the HTTP adapter uses Reactor `WebClient` or an HTTP client built by a custom factory, mocking/initialization differs; do not assume every client automatically binds to `MockRestServiceServer`.

**Important limit:** `MockRestServiceServer` typically simulates HTTP responses at the client layer, **not proving DNS, TLS handshakes, TCP connection refused, proxies, or real network timeouts**. To verify transport/network behavior, use WireMock/MockWebServer listening on a real socket or a fault proxy like Toxiproxy in a corresponding HTTP integration test.

## 13. When to keep a slice vs. choose `@SpringBootTest`?

Pick scope based on the **contract**, not just the annotation that boots the fastest context:

| Test question | Starting choice | Evidence to observe |
| --- | --- | --- |
| Request missing `sku` returns 400? | `@WebMvcTest` | MockMvc status/body, service not called |
| Enum converter in JSON works? | `@JsonTest` | JSON serializes/deserializes per contract |
| JPA unique constraint on PostgreSQL works? | `@DataJpaTest` + Testcontainers | SQL flushed, DB rejects duplicate |
| JDBC row mapper reads null values properly? | `@JdbcTest` | JDBC connects to DB and maps properly |
| Inventory client sends right headers/body? | `@RestClientTest` | Mock HTTP server request journal |
| Service writes order and outbox atomically? | `@SpringBootTest` or minimal integration context | Real service transaction commit/rollback |
| Real HTTP server has right routes, port, filters? | `@SpringBootTest(RANDOM_PORT)` | HTTP request over a real socket |
| Kafka consumer processes a real event? | `@SpringBootTest` + Kafka Testcontainers or dedicated context | Broker/listener/DB state |
| API → outbox → Kafka → Inventory → DB works? | Full integration test | Final state, messages, side effects, and idempotency |

**Do not stretch a slice until it becomes the entire application.** If you keep importing services, transaction managers, repositories, schedulers, Kafka templates, and consumers, choose an isolated full integration context instead. A good test suite has **multiple verification tiers**, without forcing everything onto the same annotation.

### 13.1. `MockMvc` does not mean an HTTP server ran

`MockMvc` exercises most of the Spring MVC stack without necessarily opening a TCP socket. It is suitable for request binding, validation, exception handlers, and appropriate filters; it is not a way to prove DNS/TLS/inbound proxies or container-to-container connectivity.

With `@SpringBootTest(webEnvironment=RANDOM_PORT)`, the application runs an HTTP server on a dynamic port; use a real HTTP client against that port. In this test style, requests run on a **server thread** with its own transaction. Test-managed rollback on the JUnit method does not undo a transaction already committed by the server thread.

## 14. Scoped `@SpringBootTest` when a full context is required

`@SpringBootTest` is not an anti-pattern by default. It fits when a test genuinely needs multiple layers, provided out-of-target beans are controlled:

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {
        "order.outbox.publisher.enabled=false",
        "order.inventory.retry.max-attempts=1"
    }
)
@ActiveProfiles("integration")
class CreateOrderHttpIT {
    // Configure PostgreSQL Testcontainer and HTTP/DB assertions.
}
```

The `order.*` keys are **application-specific**: they only work if application code actually binds them to conditions/schedulers/retry config. If the scope is the full outbox/Kafka flow, keep the publisher and consumer enabled per architecture. Never disable the component under test just to turn a test green.

Organizational guidelines:

- Keep `application-integration.yml` for static configuration and safe test profiles.
- Inject runtime endpoints via `@DynamicPropertySource` or service connections supported by your Spring Boot version.
- Add test `Clock`/Inventory stubs only for out-of-scope dependencies; do not replace JPA or Kafka under verification with mocks.
- Verify `@ConditionalOnProperty` genuinely controls the intended beans/workers.
- Run tests on clean runners without assuming a local DB or broker exists on a laptop.

### 14.1. `@SpringBootTest(classes = ...)` and `@ContextConfiguration`

When you want an integration context with a restricted bean set, you can specify `classes` on `@SpringBootTest` or use `@ExtendWith(SpringExtension.class)` + `@ContextConfiguration(classes = ...)`. However:

- `@SpringBootTest` still uses Spring Boot's bootstrap mechanism; it does not turn into `@DataJpaTest` merely by listing a few classes.
- `@ContextConfiguration` provides basic Spring TestContext; it does not automatically add all Spring Boot auto-configurations.
- You become responsible for transaction managers, datasources, converters, and needed collaborators if assembling contexts manually.

Use this route only for clear design reasons, not to hide missing-bean errors in a `@WebMvcTest` that a boundary mock would resolve cleanly.

## 15. Using Testcontainers without expanding every test

Testcontainers provides **real dependencies** without forcing a full context. A `@DataJpaTest` can easily use a PostgreSQL container; an HTTP adapter test can run WireMock on a random port.

```java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }
}
```

`@DynamicPropertySource` registers suppliers for dynamic endpoints. In supporting Spring Boot versions, `@ServiceConnection` can automatically supply connection details for recognized container/service types; not every `GenericContainer` or custom client is auto-recognized. If the application reads a custom `inventory.base-url`, still inject that URL intentionally.

### 15.1. Spring context cache and container lifecycles

Spring TestContext can cache `ApplicationContext` instances across classes with equivalent configurations. If class A uses a `static @Container` and the JUnit extension stops the container when the class finishes, class A's cached `DataSource` can still hold that port. Class B starting another container yet accidentally reusing the old context will hit `Connection refused`.

```mermaid
sequenceDiagram
    participant A as TestClass A
    participant DB1 as PostgreSQL A
    participant CTX as Cached Spring Context
    participant B as TestClass B
    participant DB2 as PostgreSQL B
    A->>DB1: start - mapped port P1
    A->>CTX: create DataSource with P1
    A->>DB1: stop after class
    B->>DB2: start - mapped port P2
    B->>CTX: reuse DataSource P1
    CTX--xDB1: Connection refused
```

Two sound lifecycle designs:

1. A singleton container that outlives every cached context using it; **isolate data** per class/test.
2. Separate per-class containers paired with separate contexts, using distinguishing configuration or intentional `@DirtiesContext` when required.

Do not put `@DirtiesContext` on every test “just to be safe,” as context creation time climbs sharply. Nor should you pair a singleton PostgreSQL with global `TRUNCATE` on shared tables during parallel test execution.

### 15.2. Fixtures still must stay isolated

```java
String externalOrderId = "it-order-" + UUID.randomUUID();
String eventId = UUID.randomUUID().toString();
String idempotencyKey = "reserve:" + externalOrderId;
```

Dedicated IDs protect queries and correlations, yet they do not stop a worker from polling all pending orders or another test from truncating shared tables. When running integration flows, isolate schemas/databases/topics/groups if needed, wait for background jobs to finish before cleanup, and assert business state post-commit.

## 16. Profiles, property sources, and bean-creation conditions

Even inside slices, Spring TestContext still uses standard configuration-selection mechanisms:

```java
@WebMvcTest(OrderController.class)
@ActiveProfiles("integration")
@TestPropertySource(properties = {
    "order.api.max-items=10"
})
class OrderValidationWebMvcTest {
    // ...
}
```

Distinguish their roles:

- `@ActiveProfiles` selects active profiles, affecting profile configs and `@Profile` beans; **it does not turn a slice into a full context**.
- `@TestPropertySource` overrides a few test properties; setting a property **does not conjure beans** excluded from the slice's scope.
- `@DynamicPropertySource` provides runtime-generated endpoints, such as Testcontainers JDBC URLs.
- `@TestConfiguration`/`@Import` adds beans, though importing a large configuration can still pull in its graph.
- `@ConditionalOnProperty` works only if the application actually applies that condition to the bean/worker.

If a test overrides the same key in multiple places—profile YAML, `@SpringBootTest(properties)`, `@TestPropertySource`, and `@DynamicPropertySource`—verify both the effective property in `Environment` **and** the real client's behavior. A bean constructed from a hardcoded URL will not necessarily pick up the `Environment` value you inspected.

**Do not enable global bean definition overriding** just to fix one stubborn test class. Explicitly pick candidates, use `@Primary` where appropriate, mock at the right boundary, or refactor wiring.

## 17. Verify the context does not load out-of-scope components

A passing test does not prove the context stayed lean. You can add guard assertions reflecting the slice's actual policy:

```java
@WebMvcTest(OrderController.class)
class OrderControllerScopeTest {

    @Autowired ApplicationContext context;
    @MockitoBean OrderService orders;

    @Test
    void webSliceDoesNotInstantiateDataSourceOrKafkaTemplate() {
        assertThat(
            context.getBeanNamesForType(DataSource.class)
        ).isEmpty();

        assertThat(
            context.getBeanNamesForType(KafkaTemplate.class)
        ).isEmpty();
    }
}
```

If this test suite is designed without databases and brokers, finding a `DataSource` or `KafkaTemplate` indicates scope creep. However, **not every web slice in every project has to be identical**: assertions must match the agreed-upon scope.

A few other measurements:

```java
@Autowired ConfigurableApplicationContext context;

@Test
void reportsContextConfiguration() {
    int beanCount = context.getBeanDefinitionCount();
    String[] activeProfiles =
        context.getEnvironment().getActiveProfiles();

    assertThat(beanCount).isPositive();
    assertThat(activeProfiles).contains("integration");
}
```

This is a diagnostic example requiring a real test class with `@ActiveProfiles("integration")`. Do not hardcode an **absolute bean count** as a pass/fail gate since it shifts across Spring Boot versions and dependencies. Instead, track startup trends, context cache hits/misses, and the presence/absence of critical beans.

### 17.1. Spotting abnormal startup signs

- Read the root cause when Spring throws `Failed to load ApplicationContext`.
- Inspect condition evaluation logs and active profiles.
- Enable debug logging for `org.springframework.test.context.cache` when observing context caching.
- Count how many containers start and identify which bean holds an old port/datasource.
- Check whether any Kafka listener, scheduler, or external HTTP client opens unnecessarily.

A simple slice test should never depend on a network broker or migrations merely due to uncontrolled imports.

## 18. Common anti-patterns

| Anti-pattern | Consequence | Alternative |
| --- | --- | --- |
| Immediately switching to `@SpringBootTest` when a web slice lacks a service | Full app startup, prone to DB/Kafka dependencies | Mock service boundary or import a leaf collaborator |
| `@Import(Application.class)` inside a slice | Pulls in broad component scan/auto-config | Import a small mapper/advice/config |
| Package-wide `@ComponentScan` in tests | Bypasses slice boundaries | Specific `@Import` or explicit `@Bean` |
| Mocking the repository in a transaction test | Fails to test real SQL/transactions | Use real repository + PostgreSQL Testcontainers |
| Using H2 for PostgreSQL-specific behavior | Misses dialect/constraint bugs | `@DataJpaTest` with real PostgreSQL |
| `@RestClientTest` then claiming TLS was tested | Mock HTTP responses use no sockets | Real HTTPS stub when transport testing is needed |
| Disabling security while claiming authorization was verified | Security boundary was skipped | Test with matching filters and real identities |
| `contextLoads` as the sole assertion | Does not verify business contracts | Assert mappings, SQL, JSON, messages, state |
| `@DirtiesContext` on every method | Defeats cache, slows suite | Isolate fixtures/bean state and use only when necessary |
| Adding 4 mocks every time a bean is missing | Masks wrong-scope dependency graph | Re-evaluate the boundary under test |
| Reusing singleton with global cleanup in parallel | Tests wipe each other's state | Dedicated namespaces or reduced parallelism |

**Names and assertions must match scope:** `CreateOrderWebMvcTest` can prove controller validation, yet must not be named `persistsOrderAndPublishesKafkaEvent` if the service is mocked.

## 19. Diagnosing `NoSuchBeanDefinitionException` by scope

Suppose the log reports:

```text
UnsatisfiedDependencyException:
  OrderController requires OrderService
NoSuchBeanDefinitionException: OrderService
```

Procedure:

1. Does `OrderService` belong inside the boundary under test?
2. If testing only MVC: mock the service and keep the real controller.
3. If the real service is needed: which repositories, transactions, Kafka, or HTTP clients does it depend on?
4. If a small mapper/formatter is missing: import that component alone or create a test bean.
5. If a web/security bean is missing: check slice auto-configuration or import the right small config.
6. If multiple subsystems must be pulled in: change scope to a full integration test.

```mermaid
flowchart TD
    A["Slice reports missing bean"] --> B{"Bean inside boundary that must be real?"}
    B -->|No| C["Mock/stub boundary or drop dependency"]
    B -->|Yes| D{"Standalone with few dependencies?"}
    D -->|Yes| E["@Import leaf bean / @TestConfiguration"]
    D -->|No| F{"Need multiple real subsystems?"}
    F -->|Yes| G["Design an isolated full integration test"]
    F -->|No| H["Decouple adapter/mapper and pick fitting slice"]
    C --> I["Verify context shape + business assertions"]
    E --> I
    G --> I
    H --> I
```

**Distinguish root causes** when `Failed to load ApplicationContext` occurs:

- `NoSuchBeanDefinitionException`: out-of-scope collaborator or unimported bean config.
- Bean definition conflict/override: two beans with the same name or unclear `@Primary`/qualifier.
- Datasource/migration exception: persistence loaded in the wrong scope or DB not ready.
- Kafka timeout: listener started unintentionally, or wrong broker URL/advertised listener.
- Security failure: filter/provider misconfigured.

Never apply a single blanket fix—`@SpringBootTest`—to every cause.

## 20. Fixtures, transactions, and async side effects

A small slice shrinks the state that needs cleanup, yet **does not guarantee test independence**. When using real PostgreSQL or a real broker:

- Fixtures use unique external IDs per test; never rely on leftover orders/events from prior cases.
- With `@DataJpaTest`, test transaction rollback fits repository tests, yet cannot substitute for cleaning up HTTP/Kafka worker commits.
- With Kafka, isolate groups/topics/event IDs by scope; wait for consumer assignment before publishing and wait on outcomes instead of fixed sleeps.
- With stateful WireMock scenarios, reset mappings/request journals per test or use separate stub servers under parallel runs.
- Prevent retries/schedulers from continuing to write data after test teardown.

Example waiting for committed business state:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(loadCommittedOrderStatus(orderId))
            .isEqualTo(OrderStatus.CONFIRMED)
    );
```

`loadCommittedOrderStatus` is an illustrative helper that must query through an independent transaction/connection. Never assert on a JPA entity in a stale persistence context and infer the Kafka consumer committed. Never use `Thread.sleep(5000)` to mask races or readiness bugs.

## 21. Organizing builds and CI for multiple test tiers

A repository can be organized as:

```text
src/test/java/com/example/orders/
  web/CreateOrderWebMvcTest.java
  json/OrderCreatedJsonTest.java
  client/InventoryHttpClientTest.java
  persistence/OrderRepositoryIT.java
  service/OrderTransactionIT.java
  flow/OrderReservationFlowIT.java
```

The `*IT` suffix is a **convention**; it does not automatically cause Gradle or Maven to run those tests in a separate phase. CI must configure matching source sets/tasks or runners; JUnit `@Tag("integration")` likewise filters tests only if the build actually uses tags.

| Group | Infrastructure | Relative cost | Evidence |
| --- | --- | --- | --- |
| JSON slice | Jackson/JSON support | Low | JSON contract |
| MVC slice | Spring MVC/MockMvc | Low–medium | Mapping, validation, HTTP shape |
| HTTP client slice | RestClient + mock HTTP server | Low–medium | Request/response mapping |
| JPA slice | PostgreSQL Testcontainers | Medium | SQL/mappings/constraints |
| Service integration | Spring services + PostgreSQL | Medium–high | Atomicity, transactions |
| Full-flow integration | API + DB + Kafka + HTTP stub | High | End-to-end business state |

Lightweight tests running frequently catch validation/serialization regressions early; full-flow tests are reserved for genuine cross-boundary contracts. Do not replace all integration tests with unit mocks merely to shave CI time.

### 21.1. Minimum CI checklist

- Pin images and keep Spring Boot/JUnit/Testcontainers versions compatible.
- Docker runtime/Testcontainers available on runners; dynamic ports never hardcoded.
- Tests never point to production or depend on laptop containers/credentials.
- Test isolation for DB, Kafka, HTTP stubs, and schedulers matches parallel execution level.
- On failure, preserve Spring context root causes, container logs, and relevant correlation IDs (with secrets stripped).
- Monitor context load counts and container starts whenever test configuration changes.

## 22. Workflow from a broken slice to a proper slice

**Step 1 — State the contract.** E.g., `POST /orders` missing `sku` returns HTTP 400 per the JSON error schema and does not call `OrderService`.

**Step 2 — Initialize the right slice.** `@WebMvcTest(OrderController.class)`, inject `MockMvc`, mock `OrderService` using the version-appropriate annotation.

**Step 3 — Add web-only collaborators.** If `OrderExceptionAdvice` and a pure-Java `ErrorCodeMapper` are needed, import them individually or provide the mapper in `@TestConfiguration`; avoid `OrderApplication`.

**Step 4 — Verify scope.** Assert `DataSource` and `KafkaTemplate` are absent if that is slice policy. Inspect Spring logs if tests still start listeners or schedulers.

**Step 5 — Verify behavior.** Execute MockMvc requests, assert status/body, verify the mock service had no interactions.

**Step 6 — Test the next boundary separately.** `@DataJpaTest` proves PostgreSQL constraints; service/full-flow integration proves transactions, Kafka, and Inventory.

Decision flowchart:

```mermaid
flowchart TD
    R["Identify behavior to test"] --> A{"Only MVC/JPA/JSON/HTTP client?"}
    A -->|Yes| B["Choose matching slice"]
    A -->|No| C["Design full integration test"]
    B --> D{"Missing bean?"}
    D -->|No| E["Assert real behavior"]
    D -->|Yes| F{"Bean out of scope?"}
    F -->|Yes| G["Mock/stub boundary"]
    F -->|No| H["Import small bean/config"]
    G --> E
    H --> I{"Import pulls another subsystem?"}
    I -->|No| E
    I -->|Yes| J["Narrow import or change scope"]
    J --> B
    C --> E
```

## 23. Practical Exercises and Self-Check

### Exercise A — Add exactly one bean

`OrderController` needs `OrderService`, `OrderExceptionAdvice`, and `CurrencyFormatter`. Write a `@WebMvcTest` checking that missing `sku` returns HTTP 400:

1. Draw the MVC boundary and dependencies that do not need loading.
2. Mock `OrderService`, import real `CurrencyFormatter` if it participates in formatting.
3. Add `OrderExceptionAdvice` if the slice did not load it.
4. Assert error status/JSON and that DB/Kafka were not instantiated.
5. Explain why importing `OrderApplication` is a fix with heavy side effects.

### Exercise B — Persistence slice with real DB

Create `OrderRepositoryIT` using `@DataJpaTest`, PostgreSQL Testcontainers, `@DynamicPropertySource`, and `@AutoConfigureTestDatabase(replace=NONE)`. Assert a unique constraint and field mappings. Distinguish `saveAndFlush` from commit and explain why you cannot conclude an HTTP transaction committed.

### Exercise C — Comparing mock HTTP vs. HTTP over socket

Write a `@RestClientTest` checking that the Inventory client sends the right JSON/headers and classifies HTTP 503. Then describe another test using real WireMock (dynamic port) to verify timeouts, TLS, or connection resets. State the **distinct outcome** each test proves.

### Exercise D — When to switch to a full context?

Choose the right approach:

| Requirement | Approach |
| --- | --- |
| Missing quantity returns 400 | MVC slice |
| Old event version still parses | JSON slice |
| Outbox write failure rolls back order | Service + DB integration |
| Kafka event redelivery does not double-reserve stock | Broker + consumer + DB + provider idempotency test |

### Self-Check Questions

1. Why doesn't `@WebMvcTest` automatically provide every `@Service`?
2. When is mocking `OrderService` right, and when does it obscure the test objective?
3. How does importing a leaf bean differ from importing a `@Configuration` with `@ComponentScan`?
4. How does `@TestConfiguration` differ from `@SpringBootTest` in scope of responsibility?
5. Why can using H2 miss SQL errors when production runs PostgreSQL?
6. Why doesn't `@RestClientTest` prove TLS or real socket errors?
7. Why is a MockMvc request not equivalent to an HTTP server over TCP?
8. When a cached datasource holds a stopped container's port, can raising timeouts fix it?
9. How do you detect that an MVC test accidentally started a Kafka listener?
10. What signs indicate you should stop adding imports and switch to a full integration test?

## 24. Checklist before merging a test slice

- [ ] Clearly documented which boundaries are real and which are mocked/stubbed.
- [ ] Slice annotation matches the objective; `@SpringBootTest` is not the default for every case.
- [ ] A missing service in a web slice is not patched by importing the whole application.
- [ ] `@Import` supplies only leaf collaborators, without triggering system-wide `@ComponentScan`.
- [ ] `@TestConfiguration` has clear scope and does not accidentally start scheduled workers.
- [ ] Mock annotations match the framework version and sit at the right boundary.
- [ ] Security tests know whether filters are running; never claim auth was verified when filters are disabled.
- [ ] JPA slices use the real database if PostgreSQL SQL/constraints/migrations are in scope.
- [ ] HTTP client slices are not used to claim transport/network behavior was tested.
- [ ] JSON slices test only serializers/contracts, without claiming Kafka delivery works.
- [ ] Context contains no out-of-scope datasources, Kafka templates/listeners, or HTTP clients per policy.
- [ ] Dynamic Testcontainers endpoints and Spring context cache have compatible lifecycles.
- [ ] Fixtures are isolated; transactions and async side effects are verified post-commit.
- [ ] CI runs in a clean environment with dynamic ports and sufficient diagnostic logs.
- [ ] Necessary full-flow tests still exist to verify real components working together.

## 25. Summary

Adding configuration to a Spring Boot test slice is an exercise in **keeping boundaries clean**. `@WebMvcTest`, `@DataJpaTest`, `@JdbcTest`, `@JsonTest`, and `@RestClientTest` provide the framework pieces fitting narrow goals; `@Import` and `@TestConfiguration` supply small dependencies; mocks/stubs replace only out-of-scope boundaries. When you must verify multi-layer transactions, Kafka consumers, HTTP servers over sockets, and the API → database → messaging → external API journey, pick an appropriate integration context instead of forcing a slice into an uncontrolled full application. **A trustworthy test must prove exactly what its name promises, wire the right dependencies, and avoid loading everything else just because configuration wasn't designed cleanly.**
