# Comparing Behavior Verified by Test Slices vs. Full Integration Tests

## 1. The Same Feature Can Be Tested at Multiple Boundaries

An order-creation API can be tested using several test styles:

- `@WebMvcTest` verifies controller routing, validation, JSON, and HTTP error mapping.
- `@DataJpaTest` verifies entity mapping, repository queries, constraints, and transactions with PostgreSQL.
- `@RestClientTest` verifies how an HTTP client constructs requests and interprets responses from a simulated payment provider.
- `@SpringBootTest` verifies wiring and service flows inside the full application context.
- `@SpringBootTest(RANDOM_PORT)` verifies requests flowing through an embedded HTTP server, service, database, and configured dependencies.
- A test running against deployed environments verifies multiple services communicating over real networks; that is a broader end-to-end scope.

If all of them contain a test named `createsOrder`, it is easy to assume they duplicate each other. Yet each test can protect a distinct behavior. A controller returning valid JSON does not prove the transaction committed; a repository saving a row does not prove the HTTP security filter rejected the wrong tenant; an outbox containing an event does not prove the Kafka consumer processed it.

In the **Comprehensive Practice** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, we learn to design integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to keep suites stable in CI.

This lesson focuses on the question: **what does a test slice prove, what extra does a full integration test prove, and how do you select the right level of evidence for each behavior?**

### Learning Objectives

After this lesson, you will be able to:

- Distinguish a test slice, a full application-context test, an HTTP server integration test, and a deployed end-to-end test.
- Understand Spring Boot slices such as `@WebMvcTest`, `@DataJpaTest`, `@JsonTest`, `@JdbcTest`, `@WebFluxTest`, and `@RestClientTest`.
- Distinguish `@SpringBootTest(MOCK)` from `@SpringBootTest(RANDOM_PORT)`.
- Identify which boundaries are real and which are mocked or stubbed.
- Build a behavior/evidence matrix covering HTTP, validation, security, database, transactions, messaging, and external clients.
- Write the same business scenario at slice and full integration levels with appropriate oracles.
- Avoid assuming a test slice is replaceable by a full integration test merely because inputs/outputs match.
- Understand transaction rollbacks in test-managed transactions vs. requests running on server threads.
- Select test levels based on risk, feedback speed, maintenance cost, and CI stability.
- Build multi-layered test suites without redundant, low-value assertions.

## 2. Four Concepts Often Grouped Together as "Integration Tests"

| Test Type | Typical Scope | Example |
|---|---|---|
| Test slice | A deliberately scoped subset of framework/app | MVC controller + converters + filters |
| Full application-context test | Most application config/beans loaded | Services, repositories, clients, messaging config |
| HTTP server integration test | Full context + embedded server + socket | `RANDOM_PORT` and real HTTP client |
| Deployed end-to-end test | Multiple deployed apps, realer network/config | API gateway → order service → payment sandbox |

The label "full integration" means different things across teams. Therefore, when reviewing a test, record the **actual boundaries** rather than just listing annotations.

### Full Context Does Not Automatically Mean Every Dependency Is Real

A `@SpringBootTest` can use:

- Real PostgreSQL Testcontainers.
- Real Kafka Testcontainers.
- WireMock replacing the production payment provider.
- A Mockito mock for an out-of-scope gateway.
- In-memory caches or local filesystems.
- An embedded server or mock web environment.

This can still be a valuable integration test. However, conclusions must stay bounded by the real dependencies exercised. `@SpringBootTest` does not magically turn every external dependency into a production-like service.

### A Test Slice Does Not Mean Only One Class

`@WebMvcTest` can load controllers, MVC infrastructure, converters, controller advice, filters, and parts of security configuration per app setup. `@DataJpaTest` loads entities, repositories, and JPA infrastructure. Slices involve multiple collaborating components while intentionally isolating the rest.

## 3. Map of Spring Boot Test Slices

| Annotation | Focus | Commonly Verified | Not Automatically Proven |
|---|---|---|---|
| `@WebMvcTest` | Spring MVC | Routing, binding, validation, serialization, exception mapping | Real service/DB transactions |
| `@WebFluxTest` | Reactive web layer | Router/controller, codecs, reactive web behavior | Full reactive pipelines and external services |
| `@DataJpaTest` | JPA persistence | Entity mapping, repositories, JPQL/SQL integration, constraints | Full HTTP/controller/messaging workflows |
| `@JdbcTest` | JDBC | SQL, row mapping, datasource transactions | JPA and APIs |
| `@JsonTest` | JSON serialization | Jackson configuration, JSON shape | HTTP routing and business workflows |
| `@RestClientTest` | REST client | Request construction, converters, response/error handling | Production provider semantics |
| `@SpringBootTest` | Full app context | Bean wiring, auto-configuration, app composition | Real network if web environment opens no server |
| `@SpringBootTest(RANDOM_PORT)` | Full context + embedded server | HTTP requests over sockets and application flow | Deployed topology/live provider if still stubbed |

Spring Boot offers additional slices depending on modules and versions. Check your project version's annotations/auto-configuration rather than assuming identical slice behavior across Boot releases.

## 4. Comparing `@WebMvcTest` and Full HTTP Tests

An order-creation controller might perform these steps:

1. Receive `POST /api/orders`.
2. Bind JSON into a request DTO.
3. Validate quantity/product ID.
4. Extract principal/tenant from the security context.
5. Call `OrderService`.
6. Convert the result to JSON and `201 Created`.
7. Return the `Location` header.

`@WebMvcTest` is well suited to test steps 1–4 and 6–7 at the MVC boundary, typically mocking the service at step 5. A full HTTP integration test verifies the real service and DB as well, depending on dependency wiring.

### Behavior Matrix

| Behavior | `@WebMvcTest` | Full Context + `RANDOM_PORT` |
|---|---|---|
| Route/method mapping | Yes | Yes |
| JSON binding/validation | Yes | Yes |
| Controller advice/error body | Yes | Yes |
| Security filter chain | Possibly, per slice config | Yes, per full config |
| Service business rules | Usually mocked; does not prove real implementation | Yes if real service is injected |
| DB transactions | No if service/repository mocked | Yes if real datasource/transactions used |
| Post-commit response | No | Inspectable via JDBC |
| Network socket/embedded server | No, MockMvc simulates servlet requests | Yes |
| Production gateway/TLS/load balancer | No | No, if using local embedded server only |

### An Important Distinction

`@SpringBootTest(webEnvironment = MOCK)` with `@AutoConfigureMockMvc` loads the full context yet still uses MockMvc. It is **not** equivalent to `RANDOM_PORT`. It can test full wiring and the MVC flow, but requests never traverse a TCP socket to an embedded server.

## 5. Same Behavior: Controller Returns 422 When Quantity Is Zero

This behavior fits fast verification in an MVC slice:

```java
@WebMvcTest(OrderController.class)
class OrderControllerValidationTest {

    @Autowired MockMvc mvc;

    @MockitoBean
    OrderService orderService;

    @Test
    void zeroQuantity_returns422WithoutCallingService()
            throws Exception {

        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"productId":"P-100","quantity":0}
                    """))
            .andExpect(status().isUnprocessableEntity())
            .andExpect(jsonPath("$.code")
                .value("INVALID_QUANTITY"));

        verifyNoInteractions(orderService);
    }
}
```

`@MockitoBean` exists in newer Spring Framework and corresponding Spring Boot versions; older projects should use the mock-bean annotation supported by that version. Include the static imports for `post`, `status`, `jsonPath`, Mockito `verify`, and appropriate test configuration.

### What Does This Test Prove?

- The controller route accepts POST.
- The JSON request binds properly.
- Validation/error mapping yields the right status and error code.
- The controller does not invoke the service when validation catches the error beforehand.

### What Has This Test Not Yet Proven?

- That PostgreSQL has no order/outbox rows.
- That no background job was enqueued by a filter or other side effect.
- Full production-like application security configuration.
- That the request traversed a network socket.
- That DB-backed service-level business validations also behave properly.

`verifyNoInteractions(orderService)` is in-process invocation evidence, not a database readback. If code outside the controller can enqueue side effects, a test at a broader boundary is required.

## 6. Security in Slice Tests Requires Proper Scope Configuration

`@WebMvcTest` can include security filters/configuration recognized by Spring Boot/Spring Security or explicitly imported into the slice. However, custom `SecurityFilterChain` beans, method security, tenant resolvers, or filters declared outside the slice may not load automatically.

When testing 401/403:

- Verify the required filter chain is present in the test context.
- Use test principals/authorizations matching the contract.
- Never rely on a test-user annotation alone and conclude token parsing/JWT signature verification was tested.
- When verifying JWT decoders, issuer/audience, or claim mapping, configure the real decoder or a contract-accurate test double.
- To verify application-wide security configuration, add a full-context/server test.
- Assert the response leaks no data and the service is not invoked when access is denied.

### Example: Slice and Full Test Playing Different Roles

- Slice: role lacks permission → controller endpoint returns 403, service is not called.
- Full HTTP: real token/tenant per security config → tenant B request cannot read tenant A's order and triggers no side effects.

Both tests may return 403 yet guard distinct failure modes.

## 7. `@DataJpaTest`: Persistence Slices Can Use a Real Database

`@DataJpaTest` focuses on JPA. It typically configures entities/repositories, `TestEntityManager`, and test-managed transactions. By default, tests wrap in a transaction and roll back after each method. While convenient for isolation, this does not prove another HTTP server thread participates in that transaction.

Example:

```java
@DataJpaTest
@Testcontainers
class OrderRepositoryTest {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired OrderRepository orders;
    @Autowired TestEntityManager entityManager;

    @Test
    void findsOrdersByTenantAndStatus() {
        UUID tenantId = UUID.randomUUID();

        OrderEntity order = new OrderEntity(
            UUID.randomUUID(),
            tenantId,
            "P-100",
            2,
            new BigDecimal("250000.00"),
            OrderStatus.CONFIRMED
        );

        entityManager.persist(order);
        entityManager.flush();
        entityManager.clear();

        List<OrderEntity> found =
            orders.findByTenantIdAndStatus(
                tenantId, OrderStatus.CONFIRMED
            );

        assertThat(found)
            .extracting(OrderEntity::getProductId)
            .containsExactly("P-100");
    }
}
```

This is an illustrative example; constructors, repository methods, and entity mappings depend on your project. `@ServiceConnection` requires compatible Spring Boot/Testcontainers support (Spring Boot 3.1+). Older versions can wire the datasource via `@DynamicPropertySource`.

### What Does This Test Prove?

- Entity-to-PostgreSQL schema mapping works.
- Repository queries return expected data.
- Constraints/SQL/JPQL interact with a real database engine.
- Flushing can expose SQL/constraint violations before the test ends.

### What Is Not Yet Proven?

- HTTP routing/security/controllers.
- Service transaction boundaries in a real request.
- Durable commits after the API returns a response.
- Outbox relays or Kafka consumers.
- Payment provider side effects.

`flush()` sends changes to the database, yet the test-managed transaction can still roll back. `clear()` evicts the persistence context cache, which still does not mean the transaction committed.

## 8. Distinguishing Flush, Commit, and Visibility from Another Transaction

These three states must never be conflated:

| Milestone | Meaning | Can Roll Back? |
|---|---|---|
| Entity persisted in persistence context | Changes tracked in memory | Yes |
| `flush()` | SQL sent to DB in current transaction | Yes |
| Transaction commit | Database accepts commit | Cannot be rolled back by old transaction |
| Another connection reads post-commit | Observes durable state per isolation/replica path | Reflects visible committed state |

In `@DataJpaTest`, tests normally run inside a Spring TestContext-managed transaction. If the goal is checking repository mappings, end-of-test rollback is helpful. If the goal is checking commit boundaries, design a test that commits for real and reads back via a separate transaction/connection with scoped cleanup.

### A Common Reasoning Error

A test calls repository `save()`, then `findById()` returns the expected entity. That entity might still come from the first-level cache. Never use that to conclude the row committed. Use `flush`/`clear` to check SQL/ORM behavior; use transaction commit and a fresh read to check durability.

## 9. `@RestClientTest`: Testing HTTP Clients Without the Full Application

A payment client is responsible for building requests:

- Correct URL/path.
- Correct idempotency/correlation headers.
- Correct JSON payload amount/currency.
- Parsing provider responses.
- Mapping 4xx/5xx/timeouts into domain errors per policy.

`@RestClientTest` configures a client slice with `MockRestServiceServer` for supported client types. Example:

```java
@RestClientTest(PaymentRestClient.class)
class PaymentRestClientTest {

    @Autowired PaymentRestClient client;
    @Autowired MockRestServiceServer server;

    @Test
    void authorize_sendsIdempotencyKeyAndMapsResponse() {
        server.expect(requestTo("/authorizations"))
            .andExpect(method(HttpMethod.POST))
            .andExpect(header(
                "Idempotency-Key", "checkout-K1"
            ))
            .andRespond(withSuccess(
                """
                {"authorizationId":"A-10","status":"AUTHORIZED"}
                """,
                MediaType.APPLICATION_JSON
            ));

        PaymentAuthorization result =
            client.authorize(
                new AuthorizePayment("checkout-K1", "250000.00")
            );

        assertThat(result.authorizationId())
            .isEqualTo("A-10");
        assertThat(result.status())
            .isEqualTo(PaymentStatus.AUTHORIZED);

        server.verify();
    }
}
```

The example depends on your HTTP client configuration and `@RestClientTest` version. `MockRestServiceServer` intercepts requests/responses at the client harness without normally starting a real external TCP provider process. If your client uses `WebClient`, custom transports, or needs socket-level timeout/network testing, pick an appropriate setup such as WireMock against the real adapter.

### This Slice Protects

- URI/request construction.
- Headers and serialization.
- Response mapping and client-side error handling.

### It Does Not Protect

- Production provider authorization/settlement.
- Payment ledger state.
- Order DB transactions.
- Cross-service retry orchestration.

A full integration test can pair the application with a WireMock server over HTTP sockets to test wiring/configuration; it still does not prove live production provider semantics.

## 10. `@JsonTest`: Serialization Is Its Own Contract

When an API returns `OrderResponse`, you may need to verify:

- Field names, enum representation, null inclusion.
- Date/time formats and timezones.
- Decimal formatting.
- Custom serializers/deserializers.
- Versioned event JSON.

`@JsonTest` focuses on JSON components and `ObjectMapper` configuration. It catches wire-contract regressions faster than booting the full context.

Example:

```java
@JsonTest
class OrderResponseJsonTest {

    @Autowired JacksonTester<OrderResponse> json;

    @Test
    void serializesStableApiFields() throws Exception {
        OrderResponse response = new OrderResponse(
            "O-100",
            "CONFIRMED",
            new BigDecimal("250000.00")
        );

        assertThat(json.write(response))
            .extractingJsonPathStringValue("$.orderId")
            .isEqualTo("O-100");

        assertThat(json.write(response))
            .extractingJsonPathStringValue("$.status")
            .isEqualTo("CONFIRMED");
    }
}
```

Constructors and record/class fields are illustrative. A JSON slice test does not prove the controller selects the right DTO or HTTP content negotiation; an MVC test handles that. If serializer configs are imported only in the full app context, ensure the slice loads the relevant config.

## 11. `@WebFluxTest` and Reactive Full Integration

For WebFlux, distinguish:

- `@WebFluxTest`: slice of the reactive web layer.
- `WebTestClient` bound to the application context: tests the reactive web stack without opening a TCP server.
- `@SpringBootTest(RANDOM_PORT)` + `WebTestClient`: calls the embedded server over HTTP.
- Deployed E2E: calls the deployed service.

A WebFlux slice can verify reactive controllers, codecs, validation, and error mapping; it does not automatically prove backpressure across Kafka/databases or external provider network timeouts.

### Do Not Turn Reactive Pipelines into Blocking Tests

When an application uses Reactor, assertions must subscribe/await with proper semantics, bounded timeouts, and avoid arbitrary `.block()` calls on event-loop threads. Slice tests can verify `Mono`/`Flux` outputs, whereas full integration tests must verify resource lifecycles, cancellation, timeouts, and transactional/reactive contexts when contracted.

## 12. Full `@SpringBootTest` Does Not Necessarily Open an HTTP Port

Common configurations:

| Configuration | Context | Web Runtime | Typical Test Client |
|---|---|---|---|
| Default `@SpringBootTest` | Full | Depends on web app type, usually mock web env in tests | Often paired with MockMvc |
| `@SpringBootTest(webEnvironment = MOCK)` | Full | Mock servlet/reactive environment | MockMvc/context-bound client |
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` | Full | Embedded server on random port | TestRestTemplate/WebTestClient |
| `@SpringBootTest(webEnvironment = DEFINED_PORT)` | Full | Embedded server on configured port | HTTP client; prone to port collisions |
| `@SpringBootTest(webEnvironment = NONE)` | Full non-web | No web server | Direct bean/service invocation |

Exact options depend on servlet vs. reactive stack and Spring Boot version. For parallel integration suites, `RANDOM_PORT` avoids host port conflicts far better than `DEFINED_PORT`.

### Full Context + MockMvc Still Has Value

It catches bean wiring, security config, controller advice, service integration, and repository wiring across the full context. Yet MockMvc does not create the same network boundary as an embedded server + TCP client. When a bug requires checking actual server connectors, port binding, HTTP stack, or socket behavior, choose `RANDOM_PORT`.

## 13. Full HTTP Integration Test: Response and Database Must Be Cross-Checked

Example order creation request through an embedded server:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Testcontainers
class OrderApiIntegrationTest {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    @Test
    void createsOrder_andCommitsExpectedState()
            throws Exception {

        UUID tenantId = seedAuthenticatedTenant();
        HttpHeaders headers =
            authenticatedJsonHeaders(tenantId);
        headers.set(
            "Idempotency-Key",
            UUID.randomUUID().toString()
        );

        ResponseEntity<String> response =
            http.exchange(
                "/api/orders",
                HttpMethod.POST,
                new HttpEntity<>(
                    """
                    {"productId":"P-100","quantity":2}
                    """,
                    headers
                ),
                String.class
            );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);

        JsonNode body = mapper.readTree(response.getBody());
        UUID orderId = UUID.fromString(
            body.path("orderId").asText()
        );

        Map<String, Object> row = jdbc.queryForMap(
            """
            SELECT tenant_id, product_id, quantity,
                   total_amount, status
            FROM orders
            WHERE order_id = ?
            """,
            orderId
        );

        assertThat(row.get("tenant_id")).isEqualTo(tenantId);
        assertThat(row.get("product_id")).isEqualTo("P-100");
        assertThat(row.get("quantity")).isEqualTo(2);
        assertThat((BigDecimal) row.get("total_amount"))
            .isEqualByComparingTo("250000.00");
        assertThat(row.get("status")).isEqualTo("CONFIRMED");
    }
}
```

This is an illustrative skeleton, not standalone buildable code without application classes, migrations, auth fixtures, and schema. Product `P-100` needs a separately seeded unit price fixture of 125000 VND; `seedAuthenticatedTenant()` must establish state that the security configuration genuinely trusts. Never assume an arbitrary tenant header constitutes valid authentication.

### Newly Proven Behaviors

- HTTP request traverses the embedded server.
- Full application wiring and controller/service path execute.
- Response ID correlates with a committed PostgreSQL row.
- DB business fields match an independent oracle.

### Still Unproven

- Payment provider if its adapter is mocked or not invoked.
- Kafka broker/consumer if messaging is disabled.
- Eventual projections if not awaited.
- Production gateway/TLS/routing when running a local embedded server.
- Correctness of every error/authorization branch.

## 14. A Full Integration Test Is Not Automatically Stronger in Every Aspect

A full test can be weaker than a slice test if:

- It asserts only status 2xx without inspecting body or DB.
- It mocks critical repositories or services.
- It uses H2 instead of PostgreSQL when production relies on JSONB/locking/constraint semantics.
- It fails to seed proper tenants/roles.
- It ignores verifying event consumers.
- It contains many assertions yet derives expected values from the production service itself.
- It runs in a context stripped of required security filters.
- It is `@Disabled` or omitted from discovery by the required CI task.

A `@DataJpaTest` with real PostgreSQL, real constraints, and independent query assertions can offer stronger evidence than a `@SpringBootTest` backed by an in-memory DB and mocked services.

**Test strength comes from boundary + oracle + assertions + isolation**, not from annotations or loaded bean count.

## 15. Behavior Matrix for an Order-Creation Use Case

| Behavior | Appropriate Slice | Additional Full Integration |
|---|---|---|
| JSON binding/required fields | `@WebMvcTest` | Can confirm via HTTP |
| Quantity 0 validation | MVC slice + parameterized | One representative negative IT confirming zero side effects |
| DTO JSON format | `@JsonTest` | Wire response contract if needed |
| Repository tenant query | `@DataJpaTest` + PostgreSQL | HTTP security + tenant data path |
| Unique constraint | `@DataJpaTest` + PostgreSQL | Concurrent requests if needed |
| Service pricing rule | Unit/service test with oracle | Representative HTTP–DB scenario |
| Order transaction commit | Testable in persistence/service slice | `RANDOM_PORT` + fresh JDBC readback |
| Order + outbox atomicity | Repository/transaction-focused IT | Full request workflow if risk warrants |
| Kafka publish | Relay/broker integration | Full flow from API to broker |
| Kafka consumer replay | Consumer IT + broker/DB | Deployed E2E if topology needed |
| Payment request construction | `@RestClientTest` | WireMock socket + app wiring |
| Payment unknown outcome | Stateful fake + orchestration IT | Sandbox/E2E per risk |
| Cross-tenant access | MVC security slice | Full HTTP security + DB ownership |
| TLS/gateway/deployment config | Insufficient | Deployed smoke/E2E |

You do not need a full integration test for every input value. A few representative cross-boundary tests paired with numerous slice tests for equivalence classes typically deliver faster feedback and sharper failure diagnosis.

## 16. Choosing Scope by the Question You Need Answered

Before writing a test, complete this sentence:

> "If regression X occurs, I need to observe boundary Y to prove Z."

Examples:

| Question | Test Scope |
|---|---|
| Does JSON field `quantity` parse properly? | `@WebMvcTest` or `@JsonTest` depending on failure |
| Does the repository filter tenants properly? | `@DataJpaTest` |
| Does the service compute discounts properly? | Unit/service test with oracle |
| Does the order service have all required Spring beans wired? | Full context test |
| Does a request through a real HTTP server commit the order? | `RANDOM_PORT` + JDBC |
| Does the outbox relay deliver the record to Kafka? | Relay + Kafka Testcontainers |
| Does the consumer handle replays without multiplying effects? | Consumer + Kafka + DB |
| Does the payment client build requests properly? | `@RestClientTest` |
| Is a provider timeout after authorization reconciled properly? | Stateful provider fake + orchestration IT |
| Are deployed gateway routes/secrets/network policies valid? | Staging smoke/E2E |

If you cannot name the boundary to observe, the test may be either too broad or too narrow.

## 17. Do Not Equate "Slice" with "Mock Everything"

A slice test can use real dependencies within its slice boundary:

- `@DataJpaTest` can use PostgreSQL Testcontainers.
- `@WebMvcTest` can use the Spring Security filter chain and real Jackson configuration.
- `@JsonTest` uses real `ObjectMapper` modules loaded into the slice.
- `@RestClientTest` exercises the app's real client adapter even though provider responses are mocked.

Conversely, a full context can swap out a dependency with a Mockito mock. Classify tests by **which objects are real and which boundaries are substituted**.

### Dependency Comparison Table

| Dependency | Slice | Full Integration |
|---|---|---|
| Controller | Real in MVC slice | Real unless mocked |
| Service | Usually mocked in MVC slice | Real if real bean loaded |
| Repository | Outside MVC slice | Real or mocked depending on config |
| PostgreSQL | Not in MVC slice | Testcontainers if configured |
| Kafka | Outside MVC slice | Real broker if container started |
| Payment provider | Not in MVC slice | WireMock/stateful fake/sandbox |
| Security | Subset slice config | Full config if full context |

Test documentation should record real vs. mocked dependencies explicitly rather than labeling everything "integration".

## 18. Transaction Rollback in Slices vs. Full HTTP Tests

`@DataJpaTest` normally runs inside a test-managed transaction that rolls back after each method, keeping repository tests clean. Yet a `@SpringBootTest(RANDOM_PORT)` test sending HTTP requests to the server:

- Runs JUnit on the test thread.
- Processes HTTP requests on a server thread.
- Opens/commits service transactions per request.
- Runs `@KafkaListener` or `@Async` handlers in their own transactions.
- Cannot roll back transactions on other threads/processes via JUnit rollback.

### Consequences for Selecting Test Scope

When testing repository operations rolling back within one transaction, `@DataJpaTest` fits. When testing HTTP request commits and responses, use a full HTTP test and clean up by operation ID or disposable container/schema. Never put `@Transactional` on an HTTP test assuming server rows will roll back.

### Example Choices

- Slice: persist entity, flush to test constraint, rely on default transaction rollback.
- Full: `POST` to server, read committed row afterward via `JdbcTemplate`/fresh connection, then run scoped cleanup.
- Async: await job/event terminal state before cleaning up fixtures.

## 19. Slices and Full Integration Can Both Use Testcontainers

`@DataJpaTest` + PostgreSQL Testcontainers proves persistence against a more production-like engine than H2. `@SpringBootTest(RANDOM_PORT)` + the same container type proves `request → service → DB`.

The two tests are not redundant just because both start a container:

- Repository tests check JPQL, mappings, constraints, and query edge cases.
- HTTP integration tests check controller/service wiring, request context, transaction commits, and response mapping.

### Lifecycle Management

- Static `@Container` typically binds container lifecycle to the test class.
- `@ServiceConnection` auto-configures connection details in supported Spring Boot versions.
- `@DynamicPropertySource` registers dynamic URLs/credentials when needed.
- Spring TestContext caching can outlive a container lifecycle if classes are organized carelessly.
- Shared singleton containers cut startup time yet require data namespacing and clear lifecycle ownership.
- Container `isRunning()` does not prove schema migrations or application readiness.

Never copy the same Testcontainers setup across classes without checking context reuse and cleanup.

## 20. When Is `@SpringBootTest(MOCK)` Enough, and When Do You Need `RANDOM_PORT`?

### Use Full Context + MockMvc When:

- You need full bean configuration/service/repository wiring.
- You need to test controller advice, filters, and security configuration.
- You do not need sockets, server connectors, port binding, or actual HTTP transport.
- You want tests faster than full server startup.

### Use `RANDOM_PORT` When:

- You must verify the embedded server accepts HTTP requests over a socket.
- You need to verify real server filters/connector behavior in the local app.
- You must test serialization/content negotiation through an HTTP client.
- You want proof that the response corresponds to a transaction committed on the request thread.
- You need to verify local transport server/client timeout behavior.

### Use Deployed E2E When:

- Gateways, service discovery, TLS, network policies, deployment config, or service-to-service routing are the risk.
- Multiple services must run as deployed.
- External sandboxes or real credentials must be exercised under safe procedures.

Do not pick `RANDOM_PORT` just because it sounds "more real"; if the question is controller validation, an MVC slice may be plenty.

## 21. Messaging: A Test Slice Cannot Replace Consumer Integration

A `@DataJpaTest` verifying an outbox row does not prove Kafka received the event. A relay unit test verifying `kafkaTemplate.send()` does not prove broker ACK. A producer test does not prove the consumer updated its projection.

### Separate Boundaries Explicitly

```mermaid
flowchart LR
    A["Order API"] --> B["Order + outbox transaction"]
    B --> C["Outbox relay"]
    C --> D[("Kafka broker")]
    D --> E["Consumer"]
    E --> F[("Inbox + projection DB")]
```

| Test | Evidence |
|---|---|
| Persistence slice | Outbox row commit/rollback |
| Relay integration | Broker received `eventId` |
| Consumer integration | Event deserialized and projection committed |
| Replay integration | Same event E twice yields one effect |
| Full API-to-event | API request creates durable intent and event processes if test awaits terminal |

When a slice test intentionally omits Kafka, that is a deliberate scope boundary. Never write "Kafka tested" in a report merely because the repository saved an outbox row.

## 22. External HTTP: Client Slice vs. Full App with WireMock

`@RestClientTest` focuses on request mapping/response conversion. Full context + WireMock server tests:

- App property `payment.base-url` binds correctly.
- Real HTTP adapter is injected into the service.
- Auth/signature/idempotency headers propagate.
- Context timeout/retry configurations take effect.
- Provider responses map into the order workflow.
- The fake payment ledger records one authorization when retrying with the same key.

### Distinguishing Sources

1. Mockito mock gateway: in-process method invocation.
2. `MockRestServiceServer`: request expectations in the client harness, client-type dependent.
3. WireMock over socket: HTTP requests hitting a fake server.
4. Stateful provider fake/sandbox ledger: business effect recorded per contract.

Not every test requires level 4. Yet when a requirement says "only one authorization", checking a single request journal entry is insufficient; use stateful fake or provider sandbox evidence.

## 23. Example Negative Behavior at Two Levels

**Requirement:** an invalid quantity must return 422 and create no order, write no outbox row, and make no payment call.

### MVC Slice

Check status/error code and verify the service is never called:

```java
@WebMvcTest(OrderController.class)
class OrderValidationSliceTest {

    @Autowired MockMvc mvc;

    @MockitoBean
    OrderService service;

    @Test
    void invalidQuantityIsRejectedBeforeService()
            throws Exception {

        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"productId":"P-100","quantity":0}
                    """))
            .andExpect(status().isUnprocessableEntity())
            .andExpect(jsonPath("$.code")
                .value("INVALID_QUANTITY"));

        verifyNoInteractions(service);
    }
}
```

### Full HTTP Integration

Send the request to the server, then after the response query the database/outbox by unique operation ID and inspect the provider journal by correlation key. Only that provides evidence that the entire workflow produced zero forbidden side effects across the configured scope.

If validation definitely sits at MVC binding before service invocation, the slice test suffices for controller behavior. Full negative ITs remain valuable when filters, auditing, middleware, or async enqueues could cause side effects before/after the controller.

## 24. Positive Behavior: What Should Full Integration Verify?

For `POST /orders`, a representative full HTTP–DB test should:

- Verify exact status, content type, location, and body fields.
- Parse the ID from the response.
- Read back the committed row via a fresh connection or `JdbcTemplate` post-transaction.
- Verify tenant, product, quantity, amount, currency, and status.
- Verify outbox intent if required by contract.
- Derive expected amount from an independent fixture rather than calling production pricing code to compute expected values.
- Never query the "latest row" or global counts.
- If Kafka/providers are involved, separate assertions by completion boundary.
- Capture correlation IDs for failure diagnosis.

There is no need to repeat all invalid/valid quantity combinations in full integration tests once MVC/domain slices cover equivalence classes and critical cross-boundary effects are represented.

## 25. Behavior Equivalence: When Can a Slice Test Replace a Full Test?

The answer depends on the **target behavior**, not the annotation.

| Target Behavior | Can a Slice Replace? | Conditions |
|---|---|---|
| DTO JSON serialization | Usually yes | Slice loads exact `ObjectMapper`/modules |
| Controller validation | Usually yes | Required validation config/filters are in slice |
| Repository query | Possibly | Persistence slice uses compatible DB engine |
| SQL dialect/constraints | Possibly | Real PostgreSQL if production depends on PostgreSQL semantics |
| App-wide bean wiring | No | Requires full context or suitable wiring integration |
| Request over embedded socket | No | Requires `RANDOM_PORT`/real server |
| Commit via HTTP request thread | No | Requires server request and committed readback |
| Kafka consumer replay | No | Requires real broker/consumer path or equivalent harness |
| Provider request mapping | Possibly | Client slice covers exact adapter contract |
| Provider + app property wiring/retry | Usually requires full context + stub server | Verifies real app/client configuration |
| Deployed gateway/TLS | No | Requires deployed environment |

### Replacement Criteria

A new test replaces an old one only if:

1. Same requirement/contract version.
2. Same critical failure mode.
3. Observed boundary is equally strong.
4. Oracle/assertions are equivalent or stronger.
5. The new test is discovered and executed in a required CI gate.
6. No loss of security, concurrency, rollback, or async semantics.

Matching inputs/responses across different boundaries does not establish equivalence.

## 26. Sizing Test Suites by Risk, Not Quotas

A pragmatic strategy:

- Many unit tests for business calculations and edge cases.
- Many slice tests for MVC, JSON, persistence, and client mapping.
- Several full context tests for wiring/configuration.
- Several full HTTP–DB tests for critical workflows.
- Several messaging/provider tests for failure windows and eventual consistency.
- Few deployed E2E tests for deployment topology and cross-service smoke checks.

Exact proportions depend on the system. Never apply "70/20/10" or a rigid pyramid as a KPI. A module heavy on SQL dialects needs more PostgreSQL persistence tests; an event-heavy module needs more consumer tests.

## 27. Do Not Let Slice Tests Become False Greens

Common culprits:

- Mock service returns a hardcoded object; controller merely serializes.
- Test uses `@WithMockUser` while production JWT claim mapping is broken.
- `@WebMvcTest` fails to load real custom converters/advice.
- `@DataJpaTest` runs on H2 while production relies on PostgreSQL JSONB, locking, or collation.
- Persistence test reads only from the persistence context cache.
- `@RestClientTest` checks request body while ignoring error/retry semantics.
- `@JsonTest` omits serialization modules loaded in the full app.
- Full context test mocks out critical repositories or clients.
- `@Disabled` or tag filters prevent tests from running in CI.

### Improving Trustworthiness

- Document real/mocked dependencies in test descriptions or docs.
- Use independent fixtures and expected values.
- Use Testcontainers matching production engines when database semantics matter.
- Verify essential beans/configurations actually exist in the slice.
- Assert negative interactions alongside state when zero side effects are required.
- Inspect test reports to confirm invocations actually ran.

## 28. Full Integration Tests Can Also Produce False Greens

A long `@SpringBootTest` is not automatically strong:

- It might use H2 or an embedded broker instead of production-compatible engines.
- It might call the service directly instead of HTTP.
- It might mock `OrderRepository`.
- It might assert only `status is 2xx`.
- It might skip awaiting the async consumer.
- It might read a shared DB row left behind by a previous test.
- It might use `@Transactional` rolling back the test thread while the server committed.
- It might assert the request journal and label it provider business success.

Naming a class `FullIntegrationTest` adds zero strength to its evidence. Write test reports stating real boundaries and what remains untested.

## 29. Slices and Full Tests Can Share Fixtures, Never Share State

Share fixture builders and expected domain examples:

```java
final class OrderFixtures {

    static CreateOrderRequest validRequest() {
        return new CreateOrderRequest("P-100", 2);
    }

    static BigDecimal expectedTotal() {
        return new BigDecimal("250000.00");
    }
}
```

Avoid sharing a single static mutable `tenantId`, order entity, or WireMock server state across tests. Fixture factories should generate fresh identities per scenario; expected business values can stay fixed when serving as the oracle.

### Fixtures Must Match the Test Level

- MVC slice: request JSON and security principal.
- JPA slice: entities/related rows seeded in the test transaction.
- Full HTTP: tenant/account/product committed so the server thread sees them.
- Kafka: `eventId`, topic/group, and consumer readiness.
- Provider: distinct idempotency key and fake ledger scope.

Never seed an uncommitted entity in a slice fixture and expect a full HTTP server thread to see it.

## 30. Testcontainers and Context Cache: Lifecycles Must Align

Both a test slice and a full context class might use a PostgreSQL Testcontainer. Avoid:

- Stopping a container after a class while a cached Spring context keeps reusing its old datasource URL.
- Multiple forks spawning more containers/pools than budget allows.
- Fixed host port collisions.
- Repeated migrations locking a shared schema.
- Reusable containers preserving leftover data from prior runs.
- Cleanup truncating schemas before async workers finish.

Options include per-class containers, a shared per-JVM singleton, or a suite-level resource owner. Choose based on lifecycle, parallelism, and isolation; no single pattern fits every module.

## 31. Measuring Runtime and Stability per Test Level

| Metric | Slice | Full Integration |
|---|---|---|
| Context startup | Typically smaller | Typically larger |
| External service startup | Usually unnecessary | Possibly multiple containers/stubs |
| Feedback latency | Fast for small mapping/queries | Slower across multiple boundaries |
| Failure diagnosis | Narrow, easy to pinpoint | Harder to isolate the failing hop |
| Environment sensitivity | Lower with fewer dependencies | Higher |
| Isolation requirements | Framework/global state | DB, broker, ports, providers, async |
| Flake sources | Mock/config/ordering | Timing/network/containers/transactions |
| CI frequency | Can run very frequently | Gate/schedule based on cost and risk |

Never abandon full integration tests just for being slow. Optimize container/context reuse, fixtures, readiness, and test selection while keeping critical boundaries. Conversely, never boot the full context for every input permutation when a slice provides an adequate oracle.

## 32. Organizing CI Across Multiple Test Levels

A pipeline can be structured as:

```mermaid
flowchart TD
    A["Compile + unit tests"] --> B["Test slices"]
    B --> C["Persistence/client integration"]
    C --> D["Critical full HTTP integration"]
    D --> E["Messaging / provider failure scenarios"]
    E --> F["Deployed smoke / E2E"]
    F --> G["Release decision"]
```

This ordering is suggestive, not mandatory. Suites may run in parallel if resources/isolation allow; deployed E2E may run on schedules or pre-release. Essentials:

- Required PR gates must include tests covering critical risks.
- Never run full integration tests manually only while docs claim continuous protection.
- Never allow a CI task discovering zero tests to pass.
- Report slices, persistence, full HTTP, messaging, and E2E separately.
- Retain test artifacts/correlation IDs on failure.
- Enforce time budgets and owners for quarantined tests.

## 33. Reading a Test Report: Annotations Are Not Evidence

Example test report entry:

```text
OrderApiTest.createOrder
  annotation: @SpringBootTest
  webEnvironment: MOCK
  client: MockMvc
  database: H2
  repository: real
  kafka: disabled
  payment: Mockito mock
  assertions:
    status = 201
    JSON orderId not blank
```

Such a test proves the full Spring context + MVC request path in that setup, and that the repository bean wires. It does not prove PostgreSQL dialect, real HTTP sockets, Kafka publish/consume, or provider requests.

Another report:

```text
OrderApiIT.createOrder
  annotation: @SpringBootTest(RANDOM_PORT)
  client: TestRestTemplate
  database: PostgreSQL Testcontainers
  kafka: Kafka Testcontainers
  payment: WireMock over HTTP
  assertions:
    HTTP contract
    committed order + outbox
    Kafka consumer projection
    provider request/ledger fake
```

The second report covers wider boundaries, yet still does not prove live production payment provider semantics or deployed gateway/TLS if relying on WireMock and an embedded server. **Read the configuration and assertions, not just the annotation.**

## 34. Comprehensive Practice Exercise: Choosing Test Levels for Checkout

**Context:** A Spring Boot API accepts order creation requests; PostgreSQL stores orders; an outbox relay publishes to Kafka; a consumer builds a fulfillment projection; a payment adapter calls an HTTP provider.

### Scenario A — JSON Field Binding

`quantity` input is a mistyped string.

- Test: `@WebMvcTest`.
- Assert: 400 per contract, error code/field.
- No PostgreSQL/Kafka needed if validation/binding terminates at MVC.
- Add a full IT only if custom filters/middleware create side effects or wiring is risky.

### Scenario B — Quantity Equals 0

- Slice test: 422 + `INVALID_QUANTITY`, service never called.
- Representative full negative IT: zero order/outbox/provider side effects by operation ID.
- Avoid repeating every invalid value in full context once parameterized MVC tests cover equivalence classes.

### Scenario C — Repository Tenant Query

- Test: `@DataJpaTest` + PostgreSQL Testcontainers.
- Seed orders for tenants A and B.
- Assert repository query for tenant A never returns row B.
- Full security test: tenant B token cannot GET tenant A's order.

### Scenario D — Committing Order and Outbox

- Test: `@SpringBootTest(RANDOM_PORT)` + PostgreSQL.
- Real POST through embedded server.
- Assert 201/body/Location.
- Fresh JDBC readback of order and outbox for the same operation.
- Separate fault-injection test if proving rollback atomicity.

### Scenario E — Kafka Consumer Replay

- Test: Kafka Testcontainers + real consumer + projection DB.
- Publish event E twice.
- Await inbox/projection terminal state.
- Assert one logical business effect.
- Never substitute `verify(kafkaTemplate.send())`.

### Scenario F — Payment Timeout After Authorization

- Client slice test: 503/timeout mapping per adapter contract.
- Full orchestration IT: stateful provider fake records authorization then drops response.
- Retry with same idempotency key; assert one ledger authorization and accurate order reconciliation.

### Scenario G — Deployment Routing

- Test: deployed smoke/E2E.
- Call gateway URL in the test environment.
- Assert routing, auth, TLS/cert/config, and cross-service behavior.
- Never try to simulate all of this inside `@WebMvcTest`.

### Decision Sheet

| Behavior | Test Level | Real Dependencies | Mock/Stub | Completion Evidence |
|---|---|---|---|---|
| JSON binding | MVC slice | MVC/Jackson | Service | Status/error JSON |
| JPA query | Persistence slice | PostgreSQL | External services | JDBC/JPA rows |
| HTTP create | Full HTTP IT | Server + PostgreSQL | Payment/Kafka if out of scope | Response + committed row |
| Outbox publish | Relay IT | PostgreSQL + Kafka | External payment | Broker record |
| Consumer replay | Consumer IT | Kafka + projection DB | Other services | Inbox + one projection effect |
| Payment recovery | Orchestration IT | App + DB | Stateful provider fake | Provider ledger + reconciled order |
| Gateway/TLS | Deployed E2E | Deployed topology | Per environment | Gateway response + service state |

**Passing criterion:** for each critical behavior, specify which test runs in CI, which boundaries are real, the expected oracle, and what remains unproven.

## 35. Practice: Writing the Same Behavior at Two Levels

Choose behavior: **a tenant must not view another tenant's order**.

### Slice Version

- Use `@WebMvcTest`.
- Load required security config/filters.
- Mock service to return forbidden/not found per policy, or verify service is uncalled when security blocks earlier.
- Assert status and error body leak zero order details.

### Full HTTP Version

- Boot full app with `RANDOM_PORT`.
- Seed tenant A and order O in PostgreSQL, committing the fixture.
- Generate a real token/identity per test security configuration for tenant B.
- Send GET via HTTP client.
- Assert 403/404 per contract.
- JDBC readback proves order A was untouched.
- Check audit/event side effects if mandated by the security contract.
- Never pass an arbitrary `X-Tenant` header instead of a token if production does not trust that header.

### Comparison

The slice verifies MVC/security wiring within the slice scope. The full test verifies security config, identity mapping, DB ownership, and request threads. If both are needed, document their distinct objectives; never delete one solely because both return 403.

## 36. Reviewing Replacement Tests: Mandatory Questionnaire

| Question | If Answered "No" |
|---|---|
| Does the replacement keep the same contract/version? | Not ready to replace |
| Is the primary failure mode still triggered? | Add fault/scenario coverage |
| Are real boundaries equivalent? | Do not claim equivalence |
| Does any mock/stub drop a required dependency? | Pick another test or keep both |
| Are oracles/assertions equal or stronger? | Fix expected values/assertions |
| Is DB state read after commit when required? | Durability not proven |
| Does messaging include consumer evidence when needed? | Completion not proven |
| Do provider side effects have outcome evidence when needed? | Request invocation insufficient |
| Is security/tenant context real per scope? | Access control not proven |
| Is the test discovered in required CI? | Replacement not active yet |
| Are test isolation/cleanup parallel-safe? | Fix before increasing concurrency |
| Are failure diagnostics sufficient to pinpoint the boundary? | Add appropriate evidence |

## 37. Common Mistakes When Selecting Test Levels

### Mistake 1 — Assuming Full Context Is Always Better Than a Slice

Full contexts are slower with more flake sources and do not guarantee stronger assertions. **Fix:** pick boundaries based on the question.

### Mistake 2 — Assuming a Slice Is Just a Unit Test with Spring

Slices can exercise multiple real framework components, such as the MVC pipeline or JPA with a real database. **Fix:** document actual boundaries.

### Mistake 3 — Calling `@SpringBootTest` an HTTP Integration Test Despite Using MockMvc

MockMvc opens no TCP sockets. **Fix:** record `webEnvironment`, client, and server lifecycle; use `RANDOM_PORT` when sockets matter.

### Mistake 4 — Using `@DataJpaTest` with H2 While Concluding PostgreSQL Production Behavior

Dialects, locking, JSONB, collation, and constraints can differ. **Fix:** use PostgreSQL Testcontainers when semantics depend on PostgreSQL.

### Mistake 5 — Treating `flush()` as Commit

Flush stays inside the transaction. **Fix:** commit and read back through an independent connection/transaction.

### Mistake 6 — Treating a Mocked Service as Testing Business Workflows

Mocks verify only controller interactions/response mapping. **Fix:** use full service integration when verifying business rules.

### Mistake 7 — Treating Producer ACK as Consumer Completion

Broker acceptance does not prove projection commit. **Fix:** verify consumer + DB readback.

### Mistake 8 — Treating a WireMock Request as Payment Authorization

An HTTP call to a fake server does not equal a ledger effect. **Fix:** use stateful fakes or sandbox evidence when requirements demand authorization.

### Mistake 9 — Using a Full IT for Every Input Permutation

Makes suites slow and diagnosis painful. **Fix:** parameterized slice tests + critical full ITs.

### Mistake 10 — Using `@Transactional` Rollback to Clean Up HTTP Server State

Server transactions run on another thread. **Fix:** scoped cleanup or disposable DB/container.

### Mistake 11 — Omitting Mock Boundaries

Calling everything "integration" misleads readers. **Fix:** record real/mock/stub dependencies in test docs/reports.

### Mistake 12 — Looking Only at Test Count/Coverage

Does not show which requirements/failure modes are protected. **Fix:** maintain a behavior/evidence matrix.

## 38. Pre-Merge Review Checklist

- [ ] Does the test state its target behavior/contract, not just annotations?
- [ ] Are slices, full context, HTTP server integration, and deployed E2E distinguished?
- [ ] Does `@WebMvcTest` include required controller advice, converters, filters, and security config?
- [ ] Are mocked services in MVC slices documented so they are not mistaken for real business services?
- [ ] Does `@DataJpaTest` use a database engine matching the semantics under test?
- [ ] Are PostgreSQL-specific behaviors tested on PostgreSQL when required?
- [ ] Do tests distinguish persist, flush, commit, and fresh reads?
- [ ] Does `@RestClientTest` match the application's actual client/transport type?
- [ ] Do JSON serialization slices load the right `ObjectMapper` modules/config?
- [ ] Is `@SpringBootTest(MOCK)` not mislabeled as a socket/network test?
- [ ] Is `RANDOM_PORT` used when an embedded server/socket boundary is needed?
- [ ] Do full-context tests avoid mocking critical dependencies they claim to verify?
- [ ] Are real, mocked, stubbed, and in-memory dependencies clearly listed?
- [ ] Are expected values independent of production calculations?
- [ ] Are HTTP responses cross-checked against committed DB state when required?
- [ ] Do security/tenant tests verify identities/claims per contract?
- [ ] Are `@Transactional` tests not misused to roll back server/listener transactions?
- [ ] Are outbox intents distinguished from Kafka publishing and consumer completion?
- [ ] Are provider request journals distinguished from business ledgers/effects?
- [ ] Do async tests await terminal states with deadlines?
- [ ] Do Testcontainers lifecycles align with Spring context caching?
- [ ] Are fixtures committed when server threads need to read them?
- [ ] Is cleanup scoped by test/operation ID without deleting other tests' state?
- [ ] Do parallel tests avoid uncontrolled shared mutable state?
- [ ] Does the required CI task discover and execute tests without silent skips/disables?
- [ ] Do replacement tests preserve failure modes/boundaries/oracles before deleting old tests?
- [ ] Do reports state both what was proven and what remains unproven?
- [ ] Are staging/live provider behaviors not inferred from embedded servers/WireMock?

## 39. Self-Check Questions

**1. What does `@WebMvcTest` primarily test?** The MVC pipeline: routing, binding, validation, serialization, controller advice, and security components included in the slice.

**2. Does `@WebMvcTest` with a mocked service prove service business rules?** No. It verifies the controller boundary and interactions with a test double.

**3. Can `@DataJpaTest` use real PostgreSQL?** Yes, via PostgreSQL Testcontainers integration; the slice remains scoped to the persistence layer.

**4. Why does `@DataJpaTest` normally roll back at the end of a test?** It runs a test-managed transaction to isolate database changes; convenient for repository tests, though it does not prove commits in production workflows.

**5. Is `flush()` a commit?** No. SQL is sent within the current transaction and can still roll back.

**6. How do `@SpringBootTest(MOCK)` and `RANDOM_PORT` differ?** Both load the full context; `MOCK` uses a mock web environment/client like MockMvc, while `RANDOM_PORT` starts an embedded server on a random port.

**7. Does full application context mean Kafka and the payment provider are both real?** No. Dependencies may still be mocked/stubbed/disabled; document the boundaries explicitly.

**8. What does `@RestClientTest` typically help verify?** Request construction, headers, converters, and response/error mapping of HTTP clients within supported scopes.

**9. Can `@JsonTest` replace `@WebMvcTest`?** Not completely; the JSON slice tests serializers, whereas the MVC slice also tests routing/binding/error mapping.

**10. When is `RANDOM_PORT` needed?** When verifying the embedded server/socket/HTTP request path or server-thread transaction boundaries.

**11. Does an HTTP 201 prove the order committed?** Not by itself. Perform a fresh readback from the source of truth by order ID after the request transaction.

**12. Does an outbox row prove the Kafka consumer processed it?** No. You need broker/consumer/inbox/projection evidence matching scope.

**13. Does WireMock verifying a request prove payment was authorized?** No. It proves the fake HTTP server received a request; business outcomes require a stateful fake ledger or sandbox.

**14. Why does `@Transactional` on a test not roll back data from HTTP `RANDOM_PORT`?** The server handles requests on a different thread/transaction.

**15. Must every validation input be tested via full integration tests?** No. Use slices/parameterized tests for equivalence classes, reserving full ITs for critical side-effect/risk boundaries.

**16. When can `@DataJpaTest` be stronger than a `@SpringBootTest`?** When it runs on real PostgreSQL with precise SQL/constraint assertions while the full test uses H2/mocks or weak assertions.

**17. Can full context + MockMvc test bean wiring?** Yes, though it does not test real TCP server connectors like `RANDOM_PORT`.

**18. When can a test slice replace a full integration test?** When the requirement lives entirely within the slice boundary and does not depend on excluded behaviors.

**19. Why must mock/stub boundaries be documented?** So readers know which claims are proven and which dependencies remain unverified.

**20. What is the most important question when choosing a test level?** **Which regression must be caught, which boundary yields strong enough evidence, and whether each boundary uses a real dependency or a test double.**

**Conclusion:** Test slices and full integration tests complement each other by answering different questions. Slice tests deliver fast feedback focused on MVC, JSON, persistence, or HTTP clients; full application-context tests check broader wiring; `RANDOM_PORT` adds the embedded server/socket boundary; deployed E2E tests actual deployed topology. Do not measure test strength by annotations or bean counts: specify behaviors, failure modes, oracles, and real vs. mocked dependencies. With JUnit, Spring TestContext, PostgreSQL/Kafka Testcontainers, fixtures, and transactions properly managed, a multi-layered test suite keeps evidence at the right boundaries, runs stably in CI, and avoids both missing integration coverage and needless full-context duplication.
