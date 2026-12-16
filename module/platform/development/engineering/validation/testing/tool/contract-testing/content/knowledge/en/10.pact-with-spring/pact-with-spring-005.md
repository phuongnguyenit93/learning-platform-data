# Choosing the Scope of ApplicationContext in Testing

When implementing Pact provider verification in Java/Spring, many teams start by asking "should we use `@WebMvcTest` or `@SpringBootTest`?". In reality, the better question is: **which parts of the provider's behavior must run for real for contract verification results to be meaningful, and which parts can be replaced by test doubles?**

A test loading only the controller can be fast and accurate when the goal is verifying HTTP request mapping, JSON serialization, and status codes. Yet if the provider contract must prove the real service distinguishes existing items, out-of-stock items, and unauthorized access, mocking the entire service can produce a false green result. Conversely, loading the entire application along with databases, message brokers, schedulers, and dozens of HTTP clients in every test slows down feedback loops, introduces environment failures, and obscures whether a mismatch comes from the API or from infrastructure.

This lesson belongs to the **Pact with Spring** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. Its scope is consumer/provider contract testing on Java/Spring using Pact JVM and Pact Broker, referencing Spring Cloud Contract where relevant. After this lesson, you will be able to choose the Spring `ApplicationContext` scope with sound justification, design multi-tier provider verification examples, isolate dependencies, manage provider states, and split tests between fast feedback loops and CI/CD.

## 1. `ApplicationContext` Determines What Runs for Real

Spring's `ApplicationContext` holds the beans and configuration that form the application: controllers, services, repositories, serializers, filters, security, interceptors, downstream clients, caches, datasources, and more.

In a Pact provider verification test, the verifier needs to send requests described in the Pact to **a target** and compare the responses. The target may be:

- Spring MVC `MockMvc` receiving requests without a real HTTP socket.
- A Spring Boot application listening on a real HTTP port, for example with `RANDOM_PORT`.
- Another specialized adapter/target depending on the framework and Pact JVM version.

What matters is not the annotation name, but the **actual request path**.

```mermaid
flowchart LR
    P[Pact verification request] --> T[Verification target]
    T --> C[Spring HTTP controller]
    C --> V[Validation / security / exception mapping]
    V --> S[Application service]
    S --> R[Repository / database]
    S --> D[HTTP downstream / message broker]
    C --> J[JSON response]
    J --> M[Pact matching]
```

When using only an MVC slice, links such as services and repositories are mocked or absent from the context. When using a full application, more links are created for real, though outbound dependencies needing isolation can still be replaced.

**Selection rule:** keep real **all components that produce the communication behavior the Pact intends to protect**; replace only components outside that boundary and document what remains unverified.

## 2. Four Common Testing Tiers

| Tier | Initialization | Primary Real Components | Things to Note |
|---|---|---|---|
| No Spring context | JUnit + Mockito, manual object creation | Logic/DTO/mappers invoked directly | Does not automatically prove MVC request mapping, HTTP status, filters, or serialization |
| **MVC slice** | `@WebMvcTest` + `MockMvc` | Controller, selected MVC infrastructure, converters, and advice/filters in slice | Services/repositories usually mocked; verifies only HTTP boundary and controller behavior |
| **Full context, MockMvc** | `@SpringBootTest(webEnvironment = MOCK)` + `@AutoConfigureMockMvc` | Most Spring application beans, web MVC, and business layer per config | No TCP socket used; outbound dependencies need isolation |
| **Full context, real HTTP** | `@SpringBootTest(webEnvironment = RANDOM_PORT)` + `HttpTestTarget` | Application receiving requests via HTTP port, MVC stack, and real beans per config | Slower, requires stable infra and test data; downstream can still be replaced |

The "no Spring context" tier is valuable for unit tests, yet **should not be called provider HTTP contract verification** if the test completely bypasses the HTTP/MVC layer consumers interact with.

There is no single "standard" tier. For an endpoint operating through a thin controller over a service tested elsewhere, an MVC slice may suffice for HTTP shape verification. For an endpoint with security filters, tenant routing, custom serialization configuration, or complex business data, full context generally provides more reliable evidence.

### 2.1. Context Scope Differs from Dependency Fidelity

A full `ApplicationContext` does not automatically mean an end-to-end test:

- `@SpringBootTest` can load full controllers/services while still mocking repositories.
- `@WebMvcTest` can execute real validation and exception handlers if they belong to the slice.
- Full context over real HTTP that mocks every service still fails to verify real business logic.
- An MVC slice can include security filters, yet if filters are explicitly disabled, no authentication/authorization evidence remains.

Describe the **real path and simulated path**, rather than just labeling tests "integration test" or "unit test."

## 3. Matrix for Choosing Context Scope by Contract

One way to decide is to map each expectation in the Pact to the component responsible for producing it.

| What the Consumer Needs from the Provider | Components to Test | Usually Suitable Minimum Tier |
|---|---|---|
| `GET /v1/products/SKU-42` maps properly | Controller, MVC mappings | MVC slice |
| JSON returns `price` as number and `currency` as string | Jackson converter, controller response | MVC slice, provided real mapper/config is loaded |
| Bean Validation returns `400` on invalid body | Binding, validation, exception handler | MVC slice with real validation/advice |
| `Authorization` header is enforced | Security filter chain and auth config | MVC slice with proper security or full context |
| Tenant is passed into data queries | Controller, service/repository, and tenant filter | Full context with test DB or mandatory supplementary test |
| Out-of-stock SKU returns `409` | Business service, transaction, and fixture | Full context or equivalent supplementary business test |
| Response depends on HTTP downstream | Service and outbound adapter | Full context with disciplined fake downstream |
| Behavior depends on cache or transactions | Cache, service, repository, DB | Full context + reliable test data |
| Correct network port, servlet container, and real HTTP processing | Boot server/runtime | Full context + random port |
| Purely mapping a DTO to a response model | Mapper/domain logic | Unit test; no separate Pact needed if no HTTP |

"**Minimum tier**" does not mean running only one test at that tier. A project can use MVC Pact verification to catch wire-format changes rapidly, and then run repository/security/integration tests to protect what lies outside the slice context.

## 4. A Running Example: `catalog-service`

Suppose `checkout-service` consumes an endpoint of `catalog-service`:

```http
GET /v1/products/SKU-42 HTTP/1.1
X-Tenant-Id: tenant-a
Accept: application/json
```

When the product exists:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "name": "Wireless Mouse",
  "price": 125000.00,
  "currency": "VND"
}
```

When absent in the tenant:

```http
HTTP/1.1 404 Not Found
```

An illustrative controller:

```java
@RestController
@RequestMapping("/v1/products")
class ProductController {

    private final ProductQuery query;

    ProductController(ProductQuery query) {
        this.query = query;
    }

    @GetMapping("/{sku}")
    ResponseEntity<ProductDto> find(
            @PathVariable String sku,
            @RequestHeader("X-Tenant-Id") String tenantId) {

        return query.find(tenantId, sku)
            .map(product -> ResponseEntity.ok(product))
            .orElseGet(() ->
                ResponseEntity.status(HttpStatus.NOT_FOUND).build()
            );
    }
}

interface ProductQuery {
    Optional<ProductDto> find(String tenantId, String sku);
}

record ProductDto(
    String sku,
    String name,
    BigDecimal price,
    String currency
) {}
```

Here two boundaries must be distinguished:

- **Wire contract:** request path/header and response status/JSON. The controller and MVC infrastructure can prove this when `ProductQuery` is replaced with deliberate fake data.
- **Business contract:** does the real query filter by tenant accurately; are discontinued/out-of-stock products classified properly? If `ProductQuery` is mocked, those behaviors **are not tested**.

Do not pick annotations before answering which boundary the team needs evidence for.

## 5. MVC Slice: `@WebMvcTest` with Pact `MockMvcTestTarget`

An MVC slice loads only the MVC-related beans selected by Spring Boot. It usually fits when the goal is checking:

- Controller mapping, HTTP method, and path.
- `@RequestHeader`, `@PathVariable`, `@RequestParam`, binding, and validation.
- `ResponseEntity`, HTTP status, and JSON converter.
- `@ControllerAdvice`/exception mappings included in the slice.
- Security filters **if** configured and executed in the test.

Services/repositories are normally not loaded in full, so the test must supply mocks or replacement beans.

### 5.1. MVC Slice Configuration Pattern

Example for Spring lines with `@MockitoBean` (Spring Framework 6.2+), Pact JVM JUnit 5, and compatible Spring MVC integration:

```java
@Provider("catalog-service")
@PactFolder("pacts")
@WebMvcTest(ProductController.class)
class CatalogMvcPactVerificationTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    ProductQuery productQuery;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(
            new MockMvcTestTarget(mockMvc)
        );
    }

    @State("SKU-42 exists in tenant-a")
    void productExists() {
        given(
            productQuery.find("tenant-a", "SKU-42")
        ).willReturn(Optional.of(new ProductDto(
            "SKU-42",
            "Wireless Mouse",
            new BigDecimal("125000.00"),
            "VND"
        )));
    }

    @State("SKU-MISSING is absent from tenant-a")
    void productMissing() {
        given(
            productQuery.find("tenant-a", "SKU-MISSING")
        ).willReturn(Optional.empty());
    }

    @TestTemplate
    @ExtendWith(
        PactVerificationInvocationContextProvider.class
    )
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Imports and test dependencies are omitted to highlight responsibilities. `@PactFolder("pacts")` is a local Pact source example; real projects can use `@PactBroker` and appropriate selectors. The `MockMvcTestTarget` class name and package/target API location should be checked against your pinned Pact JVM version.

**Spring version note:** `@MockitoBean` belongs to modern Spring Test. In older Spring Boot versions, `@MockBean` is used; this annotation has been deprecated in newer lines. Do not mix examples from "latest" docs with older project dependencies. Check your actual Spring Boot/Spring Framework versions and pick the right annotation.

### 5.2. What Does This Test Prove?

For state `"SKU-42 exists"`:

1. The verifier sends `GET /v1/products/SKU-42` with `X-Tenant-Id` to `MockMvc`.
2. Spring MVC runs request mapping and header/path binding.
3. `ProductController` invokes mocked `ProductQuery`.
4. The mock returns the `ProductDto` prepared by the state handler.
5. The slice's Jackson converter generates the JSON response.
6. Pact matches HTTP status, headers, and body against the Pact.

If the controller changes the path or serializes `price` into a non-conforming string, the test will likely catch it. If the production query actually drops tenant filtering, the test above **cannot detect it**, because `ProductQuery` is mocked.

### 5.3. What Might Be Missing in an MVC Slice

Depending on configuration, the following may not load automatically:

- Custom `ObjectMapper` beans or Jackson modules in a configuration outside the slice.
- `@Service` classes performing business mapping/validation.
- Security chains or authentication providers belonging to broader configuration.
- Interceptors, filters, or argument resolvers outside the slice's scan scope.
- Caches, DBs, transactions, and external clients.

Do not assume "`@WebMvcTest` runs identically to production except for the database." Observe which real beans are created and which customizations are imported. When an important converter is missing, `@Import` or suitable slice config can bring it in—yet avoid creating a configuration that **differs semantically from production** just to make tests run.

## 6. Full Context with MockMvc: `@SpringBootTest` and `@AutoConfigureMockMvc`

When you need to test the controller together with application services, Jackson config, security, and bean wiring without opening a TCP port, you can use:

```java
@Provider("catalog-service")
@PactFolder("pacts")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
@ActiveProfiles("contract-test")
class CatalogFullContextMockMvcPactTest {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    CatalogContractFixtures fixtures;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(
            new MockMvcTestTarget(mockMvc)
        );
    }

    @State("SKU-42 exists in tenant-a")
    void productExists() {
        fixtures.upsertActiveProduct(
            "tenant-a", "SKU-42"
        );
    }

    @State("SKU-MISSING is absent from tenant-a")
    void productMissing() {
        fixtures.deleteProduct(
            "tenant-a", "SKU-MISSING"
        );
    }

    @TestTemplate
    @ExtendWith(
        PactVerificationInvocationContextProvider.class
    )
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is a design skeleton, not a complete test copyable into every project. You need `CatalogContractFixtures`, a test database/profile, and corresponding Pact dependencies.

Differences from an MVC slice:

- Spring Boot loads **most application beans** according to auto-configuration and profiles.
- Controllers can call **real** services and repositories.
- State handlers prepare data in the test datasource for real logic to read.
- MockMvc operates Spring MVC through test infrastructure without a real server socket.

If the test DB is H2 while production is PostgreSQL, tests may still miss SQL dialect bugs. Depending on compatibility needs, use Testcontainers or a production-equivalent DB for query/transaction-sensitive flows.

### 6.1. When Not Using a Real Socket Is Enough

If differences in the HTTP adapter/servlet container layer do not affect the contract, full-context MockMvc can provide solid evidence without opening a server port. Network/TLS/proxy settings, servlet container behavior, deployment packaging, and some real-world filters require a higher verification tier when critical.

### 6.2. What Can Still Invalidate the Test

A `@SpringBootTest` does not guarantee a trustworthy test if:

- `@ActiveProfiles("contract-test")` accidentally disables validation or filters under test.
- The application service is replaced by a mock returning a DTO matching the Pact.
- Fixtures do not commit data needed by requests.
- Repositories are faked even though query behavior is what consumers rely on.
- Tests use HTTP client serialization different from the deployed app.
- Pacts are pulled from a different branch/consumer version than the build under verification.

Simply seeing "full context" in an annotation is never enough.

## 7. Full Context Over Real HTTP: `RANDOM_PORT` and `HttpTestTarget`

When you want the verifier to traverse the real network stack, start the provider on a random port:

```java
@Provider("catalog-service")
@PactFolder("pacts")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("contract-test")
class CatalogHttpPactVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    CatalogContractFixtures fixtures;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port)
        );
    }

    @State("SKU-42 exists in tenant-a")
    void productExists() {
        fixtures.upsertActiveProduct(
            "tenant-a", "SKU-42"
        );
    }

    @State("SKU-MISSING is absent from tenant-a")
    void productMissing() {
        fixtures.deleteProduct(
            "tenant-a", "SKU-MISSING"
        );
    }

    @TestTemplate
    @ExtendWith(
        PactVerificationInvocationContextProvider.class
    )
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

`HttpTestTarget` and `MockMvcTestTarget` **are not equivalent**: the first sends real HTTP to the server port, while the second executes requests through the MockMvc test layer. Annotations like `@LocalServerPort`, `@SpringBootTest`, the Pact JUnit extension, and target constructors must match your project's library versions.

### 7.1. When to Choose Real HTTP

Prefer real HTTP when the contract or deployment depends on:

- Servlet container or HTTP runtime behavior.
- Security filters, forwarding headers, sessions/cookies, HTTP status, or content negotiation across the real stack.
- Server configuration, ports, or context paths.
- Integration across controller, service, repository, and key adapters.
- Desire for verification to run close to how the application will be deployed.

You do not need to force **every** interaction over real HTTP if thousands of interactions slow down tests while differing mainly in JSON examples. Split tests by objective and risk.

### 7.2. Transaction Trap in Provider State

A provider state handler may write to the DB in the test thread's transaction, whereas real HTTP requests are handled on a different thread/transaction:

```text
@State handler
  └─ uncommitted transaction
       └─ Pact sends HTTP to localhost:<random-port>
            └─ separate server thread/query
                 └─ does not see uncommitted data
```

This leads to expected `200` but actual `404` even though the handler called `save(...)`.

The typical fix is a fixture service with its own transaction **that finishes committing** before the verifier sends requests; do not rely on `@Transactional` on the test class to roll back while simultaneously expecting another thread's server request to see uncommitted data. If cleanup is needed, use an explicit reset/cleanup strategy after each interaction.

## 8. When to Test Without an `ApplicationContext`

A unit test without a Spring context helps verify rules that do not involve HTTP:

```java
@Test
void calculatesPriceForTwoItems() {
    PriceCalculator calculator = new PriceCalculator();

    BigDecimal total = calculator.total(
        new BigDecimal("125000"),
        2
    );

    assertEquals(
        0,
        new BigDecimal("250000")
            .compareTo(total)
    );
}
```

This test protects arithmetic and runs very fast. Yet it knows nothing about whether the controller uses `GET` or `POST`, whether Jackson serializes `price` as a number, or how `404` errors are mapped.

**Never fabricate a "fake" Pact provider verification by calling controller methods directly and comparing a DTO to expected JSON**, claiming the HTTP contract is verified. If a project uses a Pact adapter suited to message-based interactions, that is a different case and must be described under the right contract type.

### 8.1. Does the Consumer Side Need a Spring Context?

Pact consumer tests can often construct the production HTTP client adapter with a base URL from the Pact mock server **without starting a Spring context**:

```java
@Test
@PactTestFor(pactMethod = "getProduct")
void consumerCallsProvider(MockServer server) {
    RestClient restClient = RestClient.builder()
        .baseUrl(server.getUrl())
        .build();

    ProductApi api = new ProductApi(restClient);

    ProductView view = api.getProduct(
        "SKU-42", "tenant-a"
    );

    assertEquals("SKU-42", view.sku());
}
```

This is an illustrative skeleton; `@Pact` interactions and DTOs/adapters must be defined. It is fast, yet you must keep important converters/interceptors identical to production. If the HTTP client bean has complex Spring configuration (auth, tenant, tracing, custom Jackson), you may need a narrow test context or a test using real application configuration so request headers are not missed.

Context scope for **consumer tests** and **provider verification** can differ because the two sides have different goals.

## 9. Choosing Context Level by Collaborating Component

When deciding whether to replace a Spring collaborator, ask: if it breaks, **will this Pact catch the behavior the consumer actually relies on?**

### 9.1. HTTP Inbound Layer Should Usually Run for Real

For HTTP provider Pacts, keep:

- Controllers/request mappings.
- Relevant request parsing, validation, and response serialization.
- Exception handlers producing status codes and error bodies consumers rely on.
- Security/authorization when part of the contract.
- Real services if they determine business codes/fields in the response.

Mocking the controller itself or a central service deciding status/body can turn verification into "checking that a mock returns what the mock was programmed to return."

### 9.2. Outbound Integrations Can Be Isolated

Components commonly replaced during provider verification:

- Third-party HTTP clients outside the provider contract.
- Email/SMS gateways.
- Message publishers to other systems when the interaction only checks an HTTP response.
- Unstable external tax/rate providers, if results are deliberately faked.
- System clocks for checking expiration logic.
- Message brokers when the current contract interaction does not verify published messages.

For example, `catalog-service` calls `ExchangeRatesClient` to convert currencies. That client can be faked to return a deterministic rate while still running the **real catalog service** with pricing rules and real controller. If the contract also promises an event will be published, write a separate event contract test; do not assert only the HTTP response and assume the event is right.

### 9.3. Do Not Mock Too Close to the Boundary

Mistake:

```java
@MockitoBean
ProductQuery productQuery;

// In every @State:
given(productQuery.find(anyString(), anyString()))
    .willReturn(Optional.of(
        new ProductDto(
            "SKU-42", "Wireless Mouse",
            new BigDecimal("125000.00"), "VND"
        )
    ));
```

Overly broad stubbing with `anyString()` passes even if the provider drops tenant checking. If consumers depend on tenant isolation, this creates a severe blind spot.

Improvement: mock external repositories only when scope is **strictly the HTTP/controller contract**, using exact arguments; or run real service/query logic against a test DB to verify tenant filtering. Never pick mocks just to reduce setup work without noting the trade-off.

## 10. Security and Filters Determine Scope

An endpoint may return `200` in `@WebMvcTest` yet `401` in the real app because the filter chain is not loaded as in production.

Common cases:

| Case | Risk If Slice Lacks Configuration |
|---|---|
| `Authorization` bearer token | Skips authentication or rejects all requests |
| `X-Tenant-Id` from security context | Tenant receives wrong default value |
| Custom `OncePerRequestFilter` | Missing header validation/tracing |
| `@PreAuthorize` on service | Mocked service bypasses method security |
| Custom content-type/converter | JSON differs from production |
| Custom controller advice | Error status/body differs |

### 10.1. `@AutoConfigureMockMvc(addFilters = false)` Is Not the Default Fix

In some tests, authors add:

```java
@AutoConfigureMockMvc(addFilters = false)
```

to make Pact verification pass when encountering `401`. Yet disabling all filters removes authentication/authorization and vital HTTP logic. If auth is part of the contract, the test can turn falsely green.

Sound handling:

1. Identify which filter actually caused `401`.
2. Decide whether the interaction requires valid auth or represents a `401` case.
3. Supply non-sensitive test credentials/identity or security test config reflecting the rules under verification.
4. Keep necessary filters enabled, replacing external identity providers where appropriate.
5. If intentionally omitting filters in a slice because scope excludes security, ensure separate tests cover the security contract and document the boundary.

Never store production access tokens in Pact files or CI logs.

### 10.2. Auth Layers to Distinguish

- Authentication: who is the caller?
- Authorization: do they have permission for this resource?
- Tenant isolation: are they reading the right tenant?

A Pact with a fixed `X-Tenant-Id` header does not prove the provider enforces tenant checks if the service is mocked. Dedicated security interactions or integration tests are necessary when consumers rely on this behavior.

## 11. `ObjectMapper`, Validation, and Error Handlers in Context

Many contract breaks stem from how Spring MVC transforms data rather than business services.

### 11.1. Jackson Can Differ Between Slice and Full Context

Suppose the response DTO is:

```java
record PriceDto(
    BigDecimal amount,
    String currency
) {}
```

A configuration might format `amount` as a string, switch naming strategy to `snake_case`, or omit null properties. If a slice fails to load that customization, Pact verification can produce results differing from production.

When deciding on `@WebMvcTest`:

- Inspect the actual `ObjectMapper`/HTTP message converters in the slice.
- Import relevant configuration when needed.
- Avoid creating a test-only `ObjectMapper` with business-logic differences.
- If serialization is a high risk, use full context or integration tests for that aspect.

### 11.2. Bean Validation Must Be Properly Activated

Controller:

```java
@PostMapping("/v1/orders")
ResponseEntity<OrderResponse> create(
        @Valid @RequestBody CreateOrderRequest request) {
    // handle order creation
}
```

If `CreateOrderRequest` has `@Min(1)` on quantity, a Pact interaction sending `quantity=0` may expect `400`. `@WebMvcTest` can verify binding and validation if validation infrastructure is properly configured.

Yet if the rule "product is out of stock" lives in the real service/repository, mocking the service to return the expected error DTO will not prove out-of-stock detection logic. Full context or additional service-level integration tests are needed.

### 11.3. Error Handlers Define Data Contracts for Errors

`@RestControllerAdvice` or `@ExceptionHandler` can produce:

```json
{
  "code": "ITEM_NOT_FOUND",
  "message": "Product SKU-42 was not found"
}
```

If the consumer uses `code` to choose a fallback, the advice must lie inside the test boundary. Do not have a controller mock return canned error JSON while bypassing the real exception handler. With an MVC slice, `@Import(ApiErrorHandler.class)` can be used if the component is not automatically included by project config.

## 12. Provider State Must Match Context Scope

Provider state is the precondition established by Pact verification before sending a request. How state is prepared must align with what was replaced.

| Context Level | Where Does Provider State Prepare Data? | Risk |
|---|---|---|
| MVC slice with mocked service | Mockito stubbing matching interaction arguments | Does not test real database/business queries |
| Full context + fake downstream | Test fixtures in DB, fake outbound responses | Misses real downstream bugs, yet protects provider service |
| Full context + test DB | Seed/update/delete records and relations | Requires solid transaction/cleanup/isolation |
| Full context + real HTTP | Fixtures committed prior to HTTP request | Test thread transaction differs from server thread |

State example with MVC slice:

```java
@State("SKU-42 exists in tenant-a")
void productExists() {
    given(
        productQuery.find("tenant-a", "SKU-42")
    ).willReturn(Optional.of(new ProductDto(
        "SKU-42",
        "Wireless Mouse",
        new BigDecimal("125000.00"),
        "VND"
    )));
}
```

State example with test DB:

```java
@State("SKU-42 exists in tenant-a")
void productExists() {
    fixtures.upsertActiveProduct(
        "tenant-a", "SKU-42"
    );
}
```

Both handlers share **the same state name** yet set up differently because their context scopes differ. In a real provider, state handlers should never return HTTP responses directly; they only prepare conditions.

### 12.1. When Data Does Not Exist

A state `"SKU-MISSING is absent"` must actively ensure the record is missing in the target tenant—not just pick an odd ID hoping the DB lacks it. In a full context with caches or search indexes, caches must be handled too. In an MVC slice with a mocked service, stubbing `Optional.empty()` only verifies the controller maps an empty result to `404`, **not that the real query returns empty properly**.

### 12.2. When Data Is Invalid

Distinguish:

- Invalid request, e.g. `quantity=0`: controller validation/MVC may suffice to emit `400`.
- Existing entity in a disallowed state, e.g. `DISCONTINUED`: requires real service/domain logic if that is what the provider contract intends to prove.
- Corrupt data in persistence or downstream: needs tests reproducing the specific failure, not necessarily a consumer HTTP Pact.

## 13. Context Caching and Test Execution Speed

Spring Test can cache `ApplicationContext` instances across tests with equivalent configurations. That cuts bean initialization cost, yet does not guarantee test data and mock states are cleanly reset.

Factors causing multiple contexts to be initialized:

- `@SpringBootTest` classes with differing profiles/properties.
- `@WebMvcTest` selecting different controllers.
- Different sets of `@MockitoBean`/`@MockBean`.
- Different `@Import`/custom test configurations.
- `@DirtiesContext` forcing eviction from the cache.
- Differing context hierarchies and dynamic properties.

A suite of a few hundred tests with many context variants can become very slow. To keep it under control:

1. Group tests by unified scope and profile.
2. Do not add arbitrary mock beans just for a single test.
3. Use `@DirtiesContext` only when a test genuinely alters context state that cannot be reset via fixtures, never as a default cleanup tool.
4. Reset data and mock interactions via appropriate lifecycle hooks.
5. Avoid depending on test order or shared mutable state.

### 13.1. Context Cache Is Not Database Isolation

Two tests reusing the same `ApplicationContext` still share database rows, Redis keys, or static state. Context caching optimizes bean creation; **it does not replace transactions, fixture resets, or isolated environments**.

With Mockito mocks in Spring Test, reset lifecycles depend on annotations/configurations. Even if the framework resets mocks between tests, provider states must still set up the stubbing for their interaction; never rely on leftover state.

## 14. Comparing Fidelity and Cost

Avoid assigning fixed millisecond numbers, since times depend on project, hardware, and caching. Trends hold, however:

| Criterion | Unit/no context | MVC slice | Full MockMvc | Full real HTTP |
|---|---|---|---|---|
| Feedback speed | Usually fastest | Fast | Slower | Usually slowest |
| Stability with simple fixtures | High | High | Depends on DB/dependencies | Depends on DB/network/test setup |
| Spring MVC mapping/conversion | No | Yes | Yes | Yes |
| Real service/business logic | If instantiated directly | Usually no | Yes if unmocked | Yes if unmocked |
| Real repository/transaction | Not by default | Not by default | Possible | Possible |
| Servlet/network behavior | No | No socket | No socket | Yes |
| Isolation from external systems | High | High | Must be designed | Must be designed |
| Evidence of whole-provider behavior | Very limited | Depends on goal | Fairly broad | Broadest among these tiers |

"Broadest" still **does not mean full-system E2E** if upstreams/messaging/cloud services are faked. For Pact provider verification, usually pick a scope just wide enough to prove the contract, then add targeted integration/E2E tests for remaining risks.

## 15. A Practical Tiered Strategy

A system can distribute tests as follows:

```mermaid
flowchart TD
    A[Unit tests: domain, validation, mapping] --> B[Fast Pact verification: MVC slice]
    B --> C[Full-context verification: critical interactions]
    C --> D[End-to-end smoke: selected workflows]
    E[Pact Broker compatibility gate] --> F[Deploy decision]
    B --> E
    C --> E
```

However, note that **you cannot arbitrarily substitute a provider verification step with a separate test that publishes no results**. If a project uses Pact Broker for deployment decisions, provider verification results must be published from the right build/version and satisfy relevant Pacts. Supplementary unit/integration/E2E tests bring confidence, yet do not automatically generate verification records on the Broker.

A viable layout:

- **Fast pull request:** consumer pact tests, provider MVC slice verification for pure HTTP interactions, unit tests, and a key set of integration tests.
- **Official provider build:** full verification for supported Pact selectors; full-context tests for high-risk business/security endpoints.
- **Pre-deploy:** use `can-i-deploy` with version/environment metadata when supported by the Pact Broker workflow.
- **Post-deploy:** record deployment with exact version; monitor live interactions and run selected smoke tests.

Never use "slice verification passed" as an excuse to drop all integration tests for service/domain logic.

## 16. Adjusting Scope Based on Typical Mismatches

### Scenario A: MVC Slice Green, Production Returns 401

Cause may be that the test omits Spring Security filters or identity providers. Actions:

1. Determine whether auth belongs to the communication the consumer relies on.
2. If yes, expand slice config to run the right filters and test credentials, or move to full context.
3. Add interactions for `401`/`403` if consumers actually handle those branches.
4. Do not change Pact `200` to `401` just because the test profile lacks auth config.

### Scenario B: MVC Slice Green, Production Returns Wrong Currency

A mocked `ProductQuery` returns hardcoded `VND`, while the real service wrongly converts to `USD`. This is a **blind spot caused by mocking too deeply**. Move verification of the currency scenario to full context with the real service and a test rates gateway, or add mandatory service integration tests.

### Scenario C: Full Real HTTP Returns 404 Despite Fixture Inserting Row

The state handler may have written data in an uncommitted transaction invisible to the HTTP server thread. Ensure the fixture commits before the request, confirm the provider points to the right DB/tenant, and reset caches. Never change the Pact expectation to `404`.

### Scenario D: `@WebMvcTest` Fails with "No qualifying bean"

The controller needs `ProductQuery`, which the slice does not load. If the goal is the controller contract, provide `@MockitoBean ProductQuery` or a suitable test configuration. If the goal is end-to-end business logic, use a wider scope rather than mocking the entire graph with dozens of fake beans.

### Scenario E: Full Context Fails to Start Due to Missing Kafka/Redis

Before expanding the entire context, ask whether this Pact needs real Kafka/Redis. If not, use a test profile/fake outbound beans and Testcontainers for critical data; **do not** disable the logic that directly builds the contracted response.

### Scenario F: Changed `@WebMvcTest` to `@SpringBootTest` Yet Still Falsely Green

If `@MockitoBean ProductQuery` remains, widening the context does not test the real query. Inspect **the graph of mocked beans**, not just class annotations.

## 17. Spring Cloud Contract and Context Scope

Spring Cloud Contract Verifier can generate JUnit provider tests from Groovy/YAML contracts. Depending on configuration, generated tests use a Spring test base class to set up the environment; Stub Runner supplies HTTP stubs to consumers.

Even though the tool differs from Pact, context decisions remain similar:

- **MVC slice:** fast, verifies routing/HTTP serialization via MockMvc when generated tests and base classes support it.
- **Full context:** verifies deeper service/provider behavior with fixtures.
- **Real HTTP:** used when generated test targets, environments, and risks require going through a real server.

Do not assume Spring Cloud Contract generated tests "automatically run the full app" or that all plugin versions share identical annotation setups. Read generated tests and reference docs **for the exact pinned SCC version**.

### 17.1. Distinguishing Consumer Stubs from Provider Verification

Consumer tests running against Stub Runner can pass even when the real provider business service is broken: stubs serve generated responses without invoking the real provider. The provider verifier is where contracts are checked against actual provider behavior.

Similarly, Pact consumer tests using the mock server do not prove the Spring provider returns the right response. Thus context scope is an especially vital decision on the **provider side**, where real HTTP behavior must be verified.

## 18. Hands-On Exercise: Choosing Context for Four Contracts

A `booking-service` provider exposes:

- `GET /v1/bookings/{id}`: reads booking and serializes JSON.
- `POST /v1/bookings`: validates body, creates booking in database, sends email.
- `POST /v1/bookings/{id}/confirm`: checks state and owner permission.
- `GET /v1/rates`: calls an external rate service, returns normalized data.

Consumer `trip-ui` needs:

1. `GET` returns `200` with `bookingId`, `status`, and `total.amount` of proper types.
2. `POST` with missing `guestName` returns `400` and `code=INVALID_GUEST`.
3. Confirming another user's booking returns `403`, without leaking data.
4. `GET /v1/rates` returns `currency=VND` and rates calculated per `booking-service` rules.

Choose a context level for each interaction and explain:

- Which controllers, advice, validation, security filters, and services must run for real?
- Which repositories need a test DB vs. can be faked?
- Does the email gateway belong to the response contract or should it be replaced by a test double?
- Should security filters be disabled in `@WebMvcTest` to fix a `403`?
- Can the rate service be faked at the outbound boundary while still testing real normalization formulas?
- With a real HTTP port, when must provider state commit data?
- If MVC slice and full context yield different results, which dependency caused the difference?
- Which results get published as provider verification on Pact Broker, and what other test types are still required?

**Reference Approach:**

| Interaction | Sound Choice | What Must Not Be Replaced |
|---|---|---|
| GET booking JSON | MVC slice if only protecting HTTP shape; full context if query/tenant matters | Converters and controller |
| Invalid `guestName` `400` | MVC slice + real validation/advice | Validation/error mapping |
| Confirm different owner `403` | Full context or slice with real security/authorization + test service | Owner/tenant policy |
| Rates normalization | Full context + fake external rate service | Provider normalization/serialization logic |

In the create-booking case, the email gateway can be faked to avoid sending real emails; if the contract also covers emitting messages/emails, test that outbound interaction separately. Never use speed as the sole criterion.

## 19. Checklist for Deciding `ApplicationContext` Scope

- [ ] Documented which request/response conditions consumers require.
- [ ] Distinguished goals of consumer Pact tests and provider verification.
- [ ] Identified whether the test target is MockMvc or a real HTTP port.
- [ ] Confirmed whether controller, validation, converters, and advice run for real.
- [ ] Decided whether real service logic, repository, transactions, and tenant filtering are needed.
- [ ] Recorded which collaborators are mocked/faked and what remains unverified as a result.
- [ ] Avoided mocking the exact behavior used as contract evidence.
- [ ] Evaluated security filters, authentication/authorization, and business headers.
- [ ] Checked `ObjectMapper` and custom MVC configurations between slice and full context.
- [ ] Selected `@WebMvcTest` only when scope is strictly the web boundary and supplementary tests exist.
- [ ] Used full context when outcomes depend on business services, data, or full-app config.
- [ ] Chose real HTTP when server runtime/network behavior genuinely needs testing.
- [ ] Designed provider states aligned with how dependencies are faked or run for real.
- [ ] Ensured fixtures are committed, isolated, and cleaned up appropriately.
- [ ] Controlled context caching, mock lifecycles, test profiles, and parallel execution risks.
- [ ] Checked Pact JVM/Spring Boot/SCC versions when using test annotations and target APIs.
- [ ] Ran tests at the appropriate scope before publishing verification results.
- [ ] Checked compatibility across consumer/provider application versions in Pact Broker.

**`ApplicationContext` scope is a decision about evidence reliability, not a contest over who boots the most beans.** A faithful MVC slice catches HTTP contract errors fast; a well-isolated full context protects business rules and wiring invisible to slices. Picking the smallest tier **that still executes the real behavior consumers depend on**, paired with supplementary test layers and accurately versioned verification publication, is the effective way to use Pact with Spring in CI/CD.
