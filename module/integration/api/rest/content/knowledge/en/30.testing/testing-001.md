# Separating Unit Tests, Controller Tests, Integration Tests, and End-to-End Tests

A REST API can return `201 Created` in a controller test, yet fail to create an order in practice because of an invalid database migration. Conversely, a test that invokes the real service and persists an order does not prove that the HTTP response has the correct `Location` header, that an invalid request returns `400`, or that an unauthorized user receives `403`. Therefore, to test an API effectively, you must first **choose the right boundary for each test**.

This lesson belongs to the **Testing** chapter of the **INTEGRATION_API_REST** module. You have already worked with resources, URIs, HTTP methods and status codes, data contracts, pagination, caching, idempotency, OpenAPI, authentication, and authorization. We will use an order-placement API as a running example to divide responsibilities across **unit tests**, **controller tests**, **integration tests**, and **end-to-end (E2E) tests** using Java, JUnit 5, Spring MVC/Security, MockMvc, and Testcontainers.

## 1. Objectives: Testing What Needs to Be Tested

After this lesson, you will be able to:

1. State clearly **which components run for real, which are replaced, and what is proven** at each testing level.
2. Write unit tests for pure Java business rules; controller tests for HTTP contracts, validation, serialization, and security behavior; integration tests with real repositories, transactions, and databases; and E2E tests going through the application entry point and required services.
3. Choose test data, test doubles, fixtures, and assertions so that tests catch meaningful defects rather than merely confirming how mocks were configured.
4. Build a test matrix for success/error cases, 401/403, paging, cache, optimistic concurrency, idempotency, and concurrent requests.
5. Distribute the test suite across CI/CD for fast feedback while keeping deployment-environment risks under control.

**Classification principle:** a test's level is determined by its **system boundaries and real dependencies**, not merely by the library name. Even when using MockMvc, a `@WebMvcTest` with a mocked service is typically a controller test, whereas a `@SpringBootTest` with all real beans, database, and filter chain can be an integration test.

## 2. Running Example: Creating an Order

Suppose the system provides the following API:

~~~http
POST /api/v1/orders HTTP/1.1
Authorization: Bearer <valid-access-token>
Idempotency-Key: "req-9b1"
Content-Type: application/json

{
  "skuId": "11111111-1111-4111-8111-111111111111",
  "quantity": 2
}
~~~

When the caller is authorized and inventory is available, the API records the order in the database, reserves stock, and returns:

~~~http
HTTP/1.1 201 Created
Location: /api/v1/orders/8c9b4ca4-2211-4cd0-a949-d176bcb8e35f
Content-Type: application/json

{
  "id": "8c9b4ca4-2211-4cd0-a949-d176bcb8e35f",
  "status": "PENDING"
}
~~~

Additional business and HTTP requirements:

- `quantity` must be greater than 0; malformed JSON or invalid data is rejected.
- The caller needs the `orders.create` permission and may only place orders within the appropriate tenant scope.
- If stock is insufficient, no order is created and no partial stock reservation is left behind.
- Two concurrent requests must not reserve the same last unit twice.
- Retrying with the same `Idempotency-Key` and the same payload must not create two orders.
- A successful response must have the HTTP status code, JSON, headers, and URI conforming to the OpenAPI contract.

These represent multiple distinct types of risk. You should not force a single test running from the browser through every service to verify every branch of quantity calculation; nor should you use a unit test to claim that the database, JWT verification, or gateway configuration works.

### Four Testing Layers and What They Cover

~~~mermaid
flowchart TB
    E["End-to-end: client → public gateway → application → required services"] --> I["Integration: multiple real components + controlled DB/broker/HTTP dependencies"]
    I --> C["Controller: routing + JSON + validation + HTTP/security filters"]
    C --> U["Unit: narrow-scope business function/class"]
~~~

The diagram illustrates **increasing scope**, not a mandatory test execution order or an inheritance relationship between frameworks. A controller test is a test at the web boundary; an integration test can test services and the database **without going through a controller**. An end-to-end test may start from a browser or an HTTP client depending on the product.

## 3. Responsibility Matrix

| Level | Real Components Running | Typically Replaced or Controlled | Needs to Prove | Does Not Yet Prove |
| --- | --- | --- | --- | --- |
| **Unit test** | A function/class or very small group; business rules | Database, clock, random, network, repository when needed | Rules, boundary branches, calculations, business decisions | Routing, JSON, Spring proxies, real SQL, TLS |
| **Controller test** | Spring MVC slice: mapping, binding, validation, JSON serializer, advice, security filters if enabled | Application service, repository, database | HTTP method/path, body/headers, response, 400/401/403 errors, request delegation | Transaction commit, DB schema, broker, reverse proxy |
| **Integration test** | Required Spring beans and at least one real integration boundary: JPA+DB, transaction, serialization+service, broker, etc. | Out-of-scope external services may use stubs/fixtures | Queries, migrations, transactions, constraints, locking, bean configuration, component mapping | Full journey through ingress, UI, staging configuration |
| **End-to-end test** | Public usage path and components required to complete the flow | Typically uses test environment and test accounts; stubs only outside intended boundary | User/consumer action flow, auth, routing, deployment, observable state | Every edge case of every layer or proof that the system is bug-free |

| Operational Criterion | Unit | Controller | Integration | E2E |
| --- | --- | --- | --- | --- |
| Expected speed | Very fast | Fast to moderate | Moderate to slow | Usually slowest |
| Fault isolation | High | High at web boundary | Medium, multiple components | Lower, failure can occur across hops |
| Stability when well written | Very high | High | Depends on DB/containers/fixtures | Prone to flakiness due to network, UI, and async |
| Maintenance cost | Low for stable logic | Moderate, tracks HTTP contract | Moderate/high, tracks schema and environment | Higher, tracks flows, data, and integrations |
| Execution frequency | Every change | Every change | PR and main CI | Key flows per PR or pre/post-deploy |

These comparisons are **general tendencies**, not strict latency thresholds or mandatory test ratios. A controller test that boots the entire application context can be slower than a minimal integration test; a simple API E2E test can be faster than a complex database test.

## 4. Unit Tests: Business Decisions Without Infrastructure Dependencies

A unit test checks **input → decision/output of a unit of logic**. Whenever a business rule can be extracted into pure Java, test it without starting a Spring context, HTTP, or a database. Example of remaining stock calculation:

~~~java
public final class InventoryPolicy {
    private InventoryPolicy() {}

    public static int remaining(int available, int requested) {
        if (available < 0 || requested <= 0) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        if (requested > available) {
            throw new InsufficientStockException();
        }
        return available - requested;
    }
}

public final class InsufficientStockException extends RuntimeException {}
~~~

JUnit 5 + AssertJ:

~~~java
class InventoryPolicyTest {

    @Test
    void reservationReducesAvailableQuantity() {
        assertThat(InventoryPolicy.remaining(5, 2)).isEqualTo(3);
    }

    @ParameterizedTest
    @CsvSource({"0,1", "1,2", "3,4"})
    void notEnoughStockIsRejected(int available, int requested) {
        assertThatThrownBy(() ->
            InventoryPolicy.remaining(available, requested))
            .isInstanceOf(InsufficientStockException.class);
    }

    @Test
    void nonPositiveQuantityIsRejected() {
        assertThatThrownBy(() -> InventoryPolicy.remaining(10, 0))
            .isInstanceOf(IllegalArgumentException.class);
    }
}
~~~

JUnit Jupiter, `org.junit.jupiter.params`, and AssertJ imports are omitted to focus on the core idea. This result only proves the rule inside `InventoryPolicy`; it does **not** prove that two concurrent requests cannot oversell inventory. That requires checking conditional SQL/locking and transactions in an integration test.

### Unit Tests for Services with Dependencies

If an application service uses a repository, Mockito mocks can be placed at those **dependency ports**:

~~~java
@ExtendWith(MockitoExtension.class)
class OrderApplicationServiceTest {
    @Mock InventoryGateway inventory;
    @Mock OrderWriter orderWriter;
    @InjectMocks OrderApplicationService orders;

    @Test
    void insufficientStockDoesNotWriteOrder() {
        UUID sku = UUID.randomUUID();
        when(inventory.tryReserve(sku, 2)).thenReturn(false);

        assertThatThrownBy(() -> orders.create(sku, 2))
            .isInstanceOf(InsufficientStockException.class);

        verify(orderWriter, never()).save(any());
    }
}
~~~

This example sketches the `InventoryGateway` and `OrderWriter` interfaces and corresponding service signature, not to replace project structural code. Mockito helps control rare scenarios such as “inventory rejects reservation”. However, a mock returning `true` for `tryReserve` **does not prove that the SQL statement locked the right row**, and mocking the entire service then verifying call counts can couple tests too tightly to implementation details. Prefer asserting **behavior and outcomes**; only verify interactions when not calling a dependency or avoiding a side effect is itself a business requirement.

Unit tests should cover boundary values, empty inputs, negative numbers/overflow, data normalization, state transitions, and internal authorization conditions. Non-deterministic sources such as time, ID generation, exchange rates, randomness, or decisions from external services should be passed via a `Clock`, generator, or interface for repeatable results. Avoid using `Thread.sleep` or `Instant.now()` directly inside assertions that require determinism.

## 5. Controller Tests: HTTP Contracts and the Web Layer

A controller test answers: **does the route exist and accept the right request; does validation produce the right status; do JSON/headers match the contract; is the web-layer security flow enforced?** With Spring MVC, `@WebMvcTest` loads a partial application context focused on MVC instead of starting all services and the database.

Suppose the controller is:

~~~java
public record PlaceOrderRequest(
    @NotNull UUID skuId,
    @Min(1) int quantity) {}

public record OrderReceipt(UUID id, String status) {}

@RestController
@RequestMapping("/api/v1/orders")
class OrderController {
    private final OrderApplicationService orders;

    OrderController(OrderApplicationService orders) {
        this.orders = orders;
    }

    @PostMapping
    ResponseEntity<OrderReceipt> create(
            @Valid @RequestBody PlaceOrderRequest body,
            Authentication authentication) {
        OrderReceipt receipt =
            orders.placeOrder(authentication.getName(), body);

        return ResponseEntity
            .created(URI.create("/api/v1/orders/" + receipt.id()))
            .body(receipt);
    }
}
~~~

### 5.1. Testing HTTP Status, Location, JSON, and Input Validation

~~~java
@WebMvcTest(OrderController.class)
class OrderControllerTest {
    @Autowired MockMvc mvc;
    @MockitoBean OrderApplicationService orders;

    @Test
    void validRequestReturnsCreatedAndLocation() throws Exception {
        UUID sku = UUID.fromString(
            "11111111-1111-4111-8111-111111111111");
        UUID orderId = UUID.fromString(
            "8c9b4ca4-2211-4cd0-a949-d176bcb8e35f");
        when(orders.placeOrder(eq("alice"), any(PlaceOrderRequest.class)))
            .thenReturn(new OrderReceipt(orderId, "PENDING"));

        mvc.perform(post("/api/v1/orders")
                .with(user("alice"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"skuId":"11111111-1111-4111-8111-111111111111",
                     "quantity":2}
                    """))
            .andExpect(status().isCreated())
            .andExpect(header().string(
                "Location", "/api/v1/orders/" + orderId))
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.status").value("PENDING"));
    }

    @Test
    void invalidQuantityReturnsBadRequestBeforeCallingService()
            throws Exception {
        mvc.perform(post("/api/v1/orders")
                .with(user("alice"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"skuId":"11111111-1111-4111-8111-111111111111",
                     "quantity":0}
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(orders);
    }
}
~~~

The example uses Spring Boot with `spring-boot-starter-validation`, `spring-security-test`, JUnit, Mockito, and appropriate MockMvc/AssertJ static imports. `@MockitoBean` belongs to Spring Framework 6.2 (typically shipped with Spring Boot 3.4+); older Spring Boot 3 projects may still use Spring Boot's `@MockBean`. Choose the annotation according to your project version; do not mix the two mechanisms arbitrarily.

`with(user("alice"))` creates a test principal to send requests through the filter chain; this test succeeding assumes the slice's security configuration accepts that user. A project checking scopes/roles will need to add authorities or import the appropriate `SecurityFilterChain` configuration. **Do not use the test above to claim that JWT signature, issuer, audience, or gateway configuration has been tested**: the user here is simulated.

### 5.2. Controller Slices Must Test What Truly Belongs to HTTP

| Contract to Test | Expected Example | Why It Belongs in Controller Tests |
| --- | --- | --- |
| Routing and method | Valid `POST /orders`; unsupported method may return `405` | Verifies Spring MVC mapping |
| JSON deserialization | Malformed UUID → `400` | Verifies Jackson/message converter |
| Bean Validation | `quantity=0` → `400` | Verifies `@Valid` and validation |
| Content negotiation | Unsupported `Accept`/`Content-Type` → `406`/`415` where applicable | Representation contract |
| Success response | `201`, `Location`, exact JSON fields | Client-visible contract |
| Error mapping | Domain exception → `409` or Problem Details | Verifies `@ControllerAdvice` |
| Web authentication/authorization | Missing principal → `401`, missing permission → `403` per policy | Spring Security filters/method policy if enabled in the slice |
| Cache/ETag | `Cache-Control`, `ETag`, `304`/`412` when supported | HTTP behavior; real DB conditions require integration tests |
| CORS | Allowed origin receives headers; unknown origin is not granted read access | Browser contract configured by MVC/security |

An important point about error handlers: if you want to verify that `InsufficientStockException` becomes `409 Conflict` structured as `application/problem+json`, you can have the mocked service throw the exception and assert the response. There is no need to start PostgreSQL to test a simple HTTP mapping.

Do not disable all filters with `@AutoConfigureMockMvc(addFilters = false)` and then cite that test as proof that authentication/CSRF/CORS is protected. If you use a filter-disabled configuration to focus on mappings, you must have separate security tests executing the real filter chain. Similarly, `@WebMvcTest` may not load all application-wide security configuration and beans; tests must declare the policies under test within the slice.

## 6. Integration Tests: Interactions Between Real Components

Integration tests target the **connection boundaries** that mocks cannot simulate accurately: JPA mappings, SQL, constraints, transactions, database isolation, migrations, real serialization between beans, brokers, or REST clients. There are two typical styles:

1. **Slice integration** with `@DataJpaTest` + an appropriate database: focuses on entities/repositories, queries, and constraints without loading the full web stack.
2. **Application integration** with `@SpringBootTest`: loads real beans and tests one or more use cases via services or HTTP. You can use `@AutoConfigureMockMvc` to run through the Spring MVC filter chain **without opening a real port**, or `webEnvironment = RANDOM_PORT` to open an HTTP socket.

Which style you choose depends on the risk to be proven. A service+database test does not need HTTP when the goal is rollback; a full-stack HTTP test may be needed to verify transactions and status codes together.

### 6.1. Use the Same Database Engine as Production When SQL/Locking Matters

An in-memory database like H2 is useful for simple exercises but does not guarantee compatibility with PostgreSQL/MySQL/Oracle regarding data types, migrations, row locking, isolation, JSON columns, SQL dialects, and constraints. For APIs with contention or native queries, use **Testcontainers** to run an engine close to production:

~~~java
@Testcontainers
@SpringBootTest
class OrderTransactionIT {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired OrderApplicationService orders;
    @Autowired InventoryRepository inventory;
    @Autowired OrderRepository repository;

    @Test
    void insufficientStockDoesNotCreateOrder() {
        // Independent fixture: tenant-a, sku-1 has one unit remaining.
        // currentTenant in test must authenticate tenant-a.
        UUID sku = TestFixtures.skuWithAvailableQuantity(1);
        long beforeOrders = repository.count();

        assertThatThrownBy(() ->
            orders.placeOrder("alice", new PlaceOrderRequest(sku, 2)))
            .isInstanceOf(InsufficientStockException.class);

        assertThat(repository.count()).isEqualTo(beforeOrders);
        assertThat(inventory.availableQuantity("tenant-a", sku))
            .isEqualTo(1);
    }
}
~~~

This snippet is an **integration skeleton**, assuming the project provides `TestFixtures`, repository helpers, and the service as shown. `@ServiceConnection` supports container connection wiring in Spring Boot 3.1+, alongside Testcontainers dependencies and a Docker runtime; older versions can use `@DynamicPropertySource`. Migrations (Flyway/Liquibase) must run against the test database if deployment also uses migrations.

To prove rollback when **an error occurs after a write statement**, intentionally make the order-saving step violate a unique constraint after updating stock, then inspect both tables. Errors raised at `flush` or `commit` must be handled properly; testing only insufficient stock (which fails before writing) **does not prove rollback**. Separate tests are needed for mid-transaction failure branches.

**Special warning:** putting `@Transactional` on the test method itself can cause the test to roll back everything at the end, masking commit/transaction boundary bugs in production code. For rollback/commit tests, avoid wrapping the entire test in a transaction and observe data after the service call via an independent transaction or another connection. Also ensure the service is called through a Spring proxy so `@Transactional` takes effect.

### 6.2. Testing Migrations, Uniqueness, and Concurrency

At a minimum, integration tests should answer:

- Do entity mappings, relations, indexes, and migrations initialize the actual schema?
- Does `UNIQUE (tenant_id, customer_id, client_reference)` prevent duplicates under concurrent requests?
- Does `UPDATE inventory SET available = available - :qty WHERE available >= :qty` prevent overselling even when two transactions run concurrently?
- Does an error on the second write step roll back the first write step?
- Do repository queries **filter by tenant** and never return another user's records?
- Does `@Version` optimistic locking or `If-Match` prevent lost updates?
- Do an outbox event and business state commit together; do worker retries cause duplicate processing?

With a SKU that has one unit remaining, a test sends two parallel requests through the real service with different `clientReference` values, using a barrier so they start close together; the result must show that only one request reserved the item and final stock is non-negative. Data must be seeded in a real database and cleaned up under an isolated namespace. Do not rely solely on a test passing 100 times: protect invariants with **atomic SQL, constraints, and well-understood locking mechanisms**.

### 6.3. Integrating with External Systems

When testing the application's HTTP client, you can run a stub server like WireMock/MockWebServer to verify URL, method, timeout, retry, and JSON contract, while actively returning `429`, `500`, dropped connections, or delayed responses. At this level, you are testing **your side's integration against a simulated partner contract**, not claiming the real partner will always behave like the stub.

For Kafka/RabbitMQ/Redis, prefer containers or dedicated test environments for behaviors hard to simulate: acks, duplicate delivery, TTL, ordering, redelivery, and transaction/outbox. Anything involving network, broker, or database should be exercised under near-real conditions; unit tests remain appropriate for pure Java event-handling policies.

## 7. End-to-End: Journeys Through the Public Interface

E2E tests should simulate a **realistic journey** from the point where clients consume the product. For API-first systems, the client can be a REST client using a real test-environment token; for web applications, the journey might start at the login page, click “Place Order”, verify the confirmation page, and inspect the resource via the API.

~~~mermaid
sequenceDiagram
    participant C as Test client / Browser
    participant G as Gateway
    participant A as Deployed API
    participant D as Database
    participant W as Worker / Broker
    C->>G: Authenticate, create order over HTTPS
    G->>A: Forward request
    A->>D: Commit order + outbox
    A-->>G: 201 Created / 202 Accepted
    G-->>C: Status + Location
    D->>W: Process outbox, if any
    C->>G: GET /orders/{id} or /jobs/{id}
    G->>A: Query status
    A-->>C: PENDING / CONFIRMED per workflow
~~~

An E2E flow might include:

1. Obtaining a session/access token via the **test environment's** login mechanism; never hardcode secrets into the repository.
2. Sending `POST /api/v1/orders` through the **public base URL** and verifying `201 Created` or `202 Accepted` per contract.
3. Reading the returned `Location` or ID; calling `GET` to verify the resource belongs to the right principal/tenant.
4. For async processing, polling with a bounded deadline/backoff and verifying the eventual outcome; avoid fixed sleeps without a stop condition.
5. Resending the same idempotency key and payload, verifying that no second order is created.
6. Cleaning up via a test-environment admin API or TTL data; do not let E2E tests corrupt shared data.

Example smoke-test commands, assuming a test token and deployed API already exist:

~~~bash
curl -i -X POST "https://staging-api.example.test/api/v1/orders" \
  -H "Authorization: Bearer <test-access-token>" \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: "e2e-order-unique-001"' \
  --data '{"skuId":"11111111-1111-4111-8111-111111111111","quantity":1}'

curl -i "https://staging-api.example.test/api/v1/orders/<returned-order-id>" \
  -H "Authorization: Bearer <test-access-token>"
~~~

`<test-access-token>` and `<returned-order-id>` are illustrative placeholders only; real E2E scripts must handle JSON/headers, failure states, cleanup, and isolated test data. Never log tokens to console output or CI artifacts; never reuse the same idempotency key with a changed payload. API E2E tests without a browser **do not prove** `SameSite` cookies, browser CSRF, browser-side CORS enforcement, or UI behavior; when those risks matter, add browser-based E2E tests with Playwright/Selenium.

E2E tests are highly valuable for catching bugs that “only happen when the system is wired together”: misconfigured gateway routes, TLS/certificate hostname mismatches, missing environment variables, JWT audience mismatches, CORS blocking the frontend, unmigrated schemas, dropped messages, or unreachable callbacks. However, overly broad E2E tests make root-cause diagnosis difficult when they fail; keep the number of E2E flows reasonable, focus on critical journeys, and let lower layers cover minor branches.

## 8. Designing a Risk-Based REST API Test Matrix

Instead of asking “what percentage of tests must be unit tests?”, ask “**at which layer is each risk proven most cheaply and reliably?**”. The matrix below illustrates these decisions:

| Risk / Requirement | Primary Test | Supplementary Test | Success Criteria |
| --- | --- | --- | --- |
| Domain rule `quantity > 0` | Unit | Controller validation | Bad data creates no order |
| Wrong JSON types/missing fields, content type | Controller | Few E2E smoke samples | `400`/`415` and consistent error format |
| `POST` returns `201` + `Location` | Controller | E2E | Client can locate resource using Location |
| Exception → Problem Details | Controller | Integration for real DB errors | Exact status, `type`, `title`, `status`, media type |
| Missing or invalid token | Controller/security integration | E2E with real token | `401`; no data modified |
| Valid token lacking scope/permission | Controller/security integration | E2E on one sensitive route | `403`; no side effects |
| BOLA/cross-tenant | Integration | E2E for high-risk path | Tenant A cannot read/modify B's record |
| Sufficient/insufficient stock | Unit for policy, integration for SQL | E2E happy path | Inventory invariants hold after commit |
| Race when one unit remains | Integration with real database | Selective load test | Only one order succeeds, non-negative stock |
| Unique/idempotency key | Integration with real DB | E2E retry after simulated timeout | Same key/payload yields single effect |
| Pagination/sorting | Controller for params, integration for query | E2E for one collection journey | Limit, cursor/page, stable sort, no duplicates/gaps |
| Cache/ETag/If-Match | Controller for headers, integration for version | E2E through gateway/CDN if needed | `304`/`412`/`428` per contract, no unauthorized stale data |
| Outbox and consumer retries | Integration with DB/broker | E2E eventual status | No lost events on commit; duplicates cause no repeated side effects |
| HTTPS/HSTS/CORS/proxy | Web config integration | E2E through real ingress/browser | Correct headers, cert, origin, reverse proxy |
| OpenAPI schema | Contract/controller | Consumer-driven contract/E2E smoke | Client/server aligned on URI, fields, status |

A feature often needs **multiple complementary test levels**. For example, order creation requires unit tests for calculations, controller tests for the `POST` contract, integration tests for atomic transactions, and E2E tests proving the client-to-database path works. Not every test needs to repeat all assertions at every level.

### 8.1. Negative Tests Must Observe Side Effects Too

Asserting `403` alone does not guarantee the controller/service did not write to the DB before returning the error. For sensitive actions, verify post-request state: order count unchanged, stock unchanged, no new jobs created, and no unauthorized events emitted. This is especially important for authorization, CSRF, idempotency, and transaction errors.

### 8.2. Pagination and Caching Require Stability Checks

If `GET /api/v1/orders?limit=20&cursor=...` uses keyset pagination, real query tests must cover duplicate sort-field values, records sharing timestamps, and tie-breaker ordering. Controller tests only prove parsing/defaults/validation of `limit` and `cursor`. For caching, `Cache-Control` and `ETag` headers can be tested in MVC; shared cache or CDN behavior, `Vary` handling, and per-tenant data isolation must be verified at the corresponding integration/deployment layer.

### 8.3. Contract Tests Do Not Replace All E2E Tests

OpenAPI validation and consumer-driven contracts are useful for catching renamed fields, enums, response codes, headers, or backward incompatibilities. They are faster than running full distributed journeys and can run in PRs. However, a schema match **does not prove** that the database committed, object-level authorization is enforced, events are delivered, or the API is routed to the right deployed version.

## 9. Organizing Test Doubles and Test Data

### 9.1. Fake, Stub, Mock: Different Tools for Different Purposes

| Type | Role | Example |
| --- | --- | --- |
| **Stub** | Returns predefined data/responses to drive scenarios | HTTP server returning `503` for client retry |
| **Fake** | Lightweight working implementation | In-memory repository for an algorithm |
| **Mock** | Records/verifies interactions with dependencies | Mockito verifying `paymentClient.charge()` is not called |
| **Spy** | Wraps a real object and observes/alters part of its behavior | Observing callbacks when needed, used sparingly |
| **Real dependency** | Runs the actual component to verify interaction | PostgreSQL Testcontainers, Redis, broker |

Do not mock the very thing **you are trying to test**. If you want to prove a query filters by tenant, do not mock the repository. If you want to prove the JWT validator checks `issuer`/`audience`/signature, a Spring Security Test using `with(jwt())` is insufficient because it injects a synthetic principal into the context; you need tests exercising the decoder with valid and invalid tokens or an integration test following the real authentication flow.

### 9.2. Fixtures and Data Isolation

Test data should clearly express the business domain: `tenant-a`, `tenant-b`, two accounts with different permissions, a SKU with only one unit left, an approved order. Use fixture builders/factories with valid defaults and override only the fields relevant to each test. ID values can be fixed for readability, provided you **prevent collisions under parallel execution**; namespace using distinct IDs or create per-test data.

Choose isolation mechanisms per layer: fresh objects for unit tests, mock resets per test for controller tests, dedicated schemas/databases or deliberate transaction cleanup for integration tests, and dedicated test accounts/resources with teardown for E2E tests. Never design tests that depend on “test A creates data first for test B to read”, because running tests individually or in parallel will fail.

For time, use `Clock.fixed(...)` or a test clock. For async work, wait on a condition up to a deadline instead of a fixed `Thread.sleep(5000)`. For random IDs/names, use randomness only when it helps isolation; on failure, print a safe seed/correlation ID for reproduction without exposing credentials.

## 10. Speed, Reliability, and CI/CD Execution

A common pipeline layout:

~~~mermaid
flowchart TD
    P["Pull request"] --> U["Unit + controller tests"]
    U --> I["Integration / contract tests"]
    I --> M{"Gates pass?"}
    M -- "No" --> F["Block merge, inspect failure by layer"]
    M -- "Yes" --> D["Deploy to test environment"]
    D --> E["E2E smoke + security/route checks"]
    E --> R["Continue rollout if criteria met"]
~~~

In practice, groups can run **in parallel** in CI; the diagram shows gate dependencies. Provide clear test names and metadata so failures immediately pinpoint logic, MVC, database, or deployment-path issues. Use tags/suites such as `unit`, `web`, `integration`, `e2e` if supported by your project's build tool.

| Stage | Priority | Conditions for Reliable Execution |
| --- | --- | --- |
| Developer workstation | Unit + controller for changed code | Zero external environment dependencies |
| PR | All unit, controller, contract, and critical integration tests | Managed containers/test data; never touch production services |
| Main / release build | Full integration, concurrency, and critical failure flows | Real database/broker in test environment |
| Post-staging deploy | Select core-journey E2E, HTTPS/auth/gateway/headers | Dedicated test accounts, secrets, and cleanup |
| Scheduled / pre-major release | Broader E2E, performance, resilience, and deep security | Environment with realistic data/load, monitoring, and rollback |

Do not set a goal like “100% of tests must be unit tests” or measure line coverage alone. High line coverage achieved by mocking services and asserting mock return values says nothing about quality. When prioritizing new tests, focus on past production incidents, actions with hard-to-reverse side effects, recent schema/authorization changes, and concurrent behaviors.

### 10.1. Identifying and Fixing Flaky Tests

Common causes:

- Using fixed timeouts/sleeps for async operations, brokers, or polling.
- Tests sharing the same user, DB row, port, or queue with other tests.
- Execution order affecting outcomes due to singleton caches, static state, or leftover test transactions.
- Depending on system clock, time zone, locale, random IDs, or non-deterministic SQL ordering.
- E2E tests selecting UI elements with brittle selectors or asserting before eventual state finishes settling.
- HTTP stubs not matching requests accurately; tests routing through a real proxy while fixtures are unready.

When a flaky test fails, capture the request ID, DB/queue state, and sanitized logs. Fix the root cause rather than merely increasing timeouts or infinitely auto-retrying the entire suite. Quarantining a failing test should only be a temporary measure with an assigned owner and fix deadline; a red gate must never be treated as green by default.

## 11. Workflow for Writing Tests for a New Endpoint

Suppose the team adds `PATCH /api/v1/orders/{id}` to cancel an order:

1. **State the contract and invariants:** who may cancel, which order states are cancellable, whether stock is restored, whether `If-Match` or idempotency is required, and what status codes valid outcomes return.
2. **Write unit tests:** state policy allows `PENDING → CANCELLED` and rejects `SHIPPED → CANCELLED`; no DB is needed to verify the state transition table.
3. **Write controller tests:** PATCH route, JSON path, body/schema, `If-Match`, `412`/`409`/`204` per contract, security filters/exception handler; service is mocked at this layer.
4. **Write integration tests:** transaction updating status and restoring inventory must commit atomically; concurrent cancellations of the same order must not double-restore stock; other tenants cannot cancel; DB constraints/versions work properly.
5. **Select E2E coverage:** one flow from a real client cancelling an order and reading back its status through the gateway/test environment; if emails/events exist, verify eventual state intentionally.
6. **Wire into CI:** unit/controller run fast on code edits, integration runs against real schemas, E2E runs in a pipeline with stable environments and data.

For production bugs, add a test at the **lowest layer that reproduces the root cause**, then consider a higher-layer test if the bug also involves routing, configuration, or deployment. For example, wrong JSON field → controller/contract test; partial transaction write → integration test; ingress stripping `Authorization` header → E2E/infra smoke test.

## 12. Practice Exercises

**Exercise 1 — Classify and Explain.** A team wrote four tests:

- A: calls `InventoryPolicy.remaining(5, 2)` with JUnit, no Spring.
- B: uses `@WebMvcTest`, MockMvc, mocks `OrderApplicationService`, asserts `201` and `Location`.
- C: uses `@SpringBootTest`, PostgreSQL Testcontainers, calls the real service, and checks inventory.
- D: sends `POST /orders` to staging through the gateway with a test token, then calls `GET /orders/{id}`.

Classify A/B/C/D; state one bug each test can detect and **one bug it lacks sufficient evidence to detect**. Explain why changing `@WebMvcTest` to `@SpringBootTest` can change the testing level even though MockMvc is still used.

**Exercise 2 — Build a Test Matrix for Order Creation.** `POST /api/v1/orders` must handle valid requests, `quantity=0`, malformed JSON, missing token, insufficient permissions, cross-tenant access, out-of-stock, retried request with same idempotency key, same key with different payload, and two requests racing for the last SKU. Choose the primary layer for each case, write HTTP/status/data assertions, and decide which dependencies must run for real.

**Exercise 3 — Write a Spring Controller Test.** Create `OrderController` accepting `PlaceOrderRequest` with `@Valid`. Use `@WebMvcTest` to verify `201`, `Location`, JSON status, `400` for invalid quantity, and mapping `InsufficientStockException` to Problem Details `409`. Ensure the test does not rely on PostgreSQL; if filters are temporarily disabled to focus on MVC, add a corresponding security test with real filters enabled.

**Exercise 4 — Test Rollback and Concurrency.** Use PostgreSQL Testcontainers and a `@Transactional` service. One test triggers an order-insert failure **after** reserving stock; another test fires two concurrent requests when one unit remains in stock. Observe data after the service call from an independent transaction; prove no partial order/inventory exists and no two requests reserve the same unit.

**Exercise 5 — Design a Reliable E2E Test.** Write a scenario creating an order over staging HTTPS, reading `Location`, verifying the resource, retrying with the same key, and cleaning up. Add negative tests for wrong-audience tokens or admin routes lacking permission. Specify token management, fixture IDs, deadlines for async processing, and what log details are permitted on failure.

### Completion Criteria

A solution meets the bar when: (1) tests are classified by real execution boundaries; (2) each business/HTTP requirement is assigned a justified testing level; (3) web tests verify contracts without conflating mock behavior with database outcomes; (4) integration tests prove commit, rollback, constraints, and concurrency on an appropriate DB; (5) E2E tests traverse the public entry point with isolated data; (6) rejected negative tests verify **no side effects**; and (7) the CI suite runs repeatably without order dependencies.

## 13. REST API Test Suite Review Checklist

- [ ] Test names describe observable behavior/outcomes, especially error and boundary cases.
- [ ] Unit tests do not boot infrastructure when testing rules alone; they do not mock the very logic under proof.
- [ ] Controller tests verify method/path, validation, status, headers, JSON, Problem Details, and security within their declared scope.
- [ ] `with(jwt())`/`with(user())` tests are not mistaken for real token-verification tests.
- [ ] Integration tests use a database/transaction manager matching production when checking SQL, locking, or constraints; migrations are executed.
- [ ] Rollback tests inspect data after the call from an independent transaction; test `@Transactional` does not mask commit failures.
- [ ] 401/403/cross-tenant/CSRF and conflict errors create no unauthorized side effects.
- [ ] Idempotency, optimistic locking, paging, caching, and outbox features are tested at a layer with real data/infrastructure.
- [ ] E2E tests verify critical journeys through real entry points, with test credentials, isolated data, bounded timeouts, and cleanup.
- [ ] Layered CI provides fast feedback, flaky tests are investigated, and test coverage is not treated as the sole quality metric.

**Key takeaway:** unit tests protect **rules**, controller tests protect **HTTP contracts**, integration tests protect **collaboration among real components**, and end-to-end tests protect **post-deployment user journeys**. A trustworthy REST API test suite needs all four sized appropriately to risk, with each test making assertions that reflect real behavior and explicitly stated boundaries.
