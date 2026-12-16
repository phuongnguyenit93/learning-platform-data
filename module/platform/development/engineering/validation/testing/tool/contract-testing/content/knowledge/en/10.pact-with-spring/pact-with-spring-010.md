# Limits of Verifying Only the Controller Layer with Mocked Services

## Lesson Objectives

In **Pact with Spring**, a provider test can spin up only the Spring MVC controller layer, mock services with Mockito, and use Pact to match HTTP responses. This approach is fast and valuable, yet **a green result does not mean the entire provider implementation satisfies the contract**. A contract can be satisfied by a response constructed by the test itself while the real service, repository, and business logic have changed or broken.

After this lesson, you will be able to:

- Pinpoint the exact **scope of evidence** when verifying Pacts with `@WebMvcTest`, `MockMvcTestTarget`, and mocked services.
- Distinguish bugs caught by a controller slice from bugs exposed only when running **real services, real mappers, a test database**, or the application over HTTP.
- Explain why **provider state** is meant to set up data conditions rather than replace the provider's entire response.
- Build balanced provider verification: keep the layers producing observable commitments real while isolating downstream dependencies appropriately.
- Design CI/CD gates and interpret Pact Broker results accurately to avoid deploying on **false confidence**.

## 1. What Does a PASS Result Actually Mean?

Suppose the system has:

- **Checkout**: a Java/Spring app calling an API to display an order; this is the consumer.
- **Orders**: a Spring Boot API receiving requests and returning JSON; this is the provider.
- **Carrier**: a shipping service called downstream by Orders; this is a downstream dependency.

Checkout needs the API:

~~~http
GET /api/v1/orders/ord-42 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord-42",
  "totalMinor": 125000,
  "deliveryStatus": "READY"
}
~~~

Checkout's specification states that the response has `id` as a string, `totalMinor` as the amount in minor currency units, and `deliveryStatus` as a status Checkout knows how to handle. In Pact, consumer tests produce this interaction and publish the Pact under a **consumer version** to Pact Broker. Provider verification is tasked with checking whether **a specific Orders version** actually fulfills the interaction.

If the provider test writes:

~~~java
when(orderService.findById("ord-42"))
    .thenReturn(new OrderResponse(
        "ord-42", 125000, "READY"
    ));
~~~

the test itself supplies almost the entire response payload. It still verifies that the controller turns this object into valid HTTP 200/JSON, yet **does not check whether Orders can construct that object from real data and logic**.

Distinguish two statements:

- **Narrow statement, likely true:** "The current controller serializes a mocked `OrderResponse` into a response matching the Pact."
- **Broad statement, unproven:** "The current Orders build processes business logic and returns the right result to Checkout."

That is the central issue of this lesson.

## 2. Verification Boundaries Matter More Than Framework Names

A real request may traverse the following layers:

~~~mermaid
flowchart TB
    C["Checkout calls GET /orders/{id}"] --> R["HTTP server / Spring Security / filters"]
    R --> M["Spring MVC: routing, binding, validation"]
    M --> K["OrderController"]
    K --> S["OrderService: calculations and business rules"]
    S --> D["OrderRepository / database"]
    S --> G["CarrierGateway / remote Carrier"]
    S --> A["OrderResponseMapper"]
    A --> J["Jackson + exception handler"]
    J --> O["HTTP status, headers, JSON"]
~~~

In a **controller slice**, many components below `OrderController` are never instantiated or are replaced by mocks:

~~~mermaid
flowchart LR
    P["Pact verifier"] --> MV["MockMvc + real controller"]
    MV --> MS["OrderService mock"]
    MS --> DTO["Test-supplied DTO"]
    DTO --> MV
    MV --> MATCH["Pact matches response"]
~~~

When matching passes, Pact cannot tell on its own whether the DTO came from a production service or from `thenReturn(...)`. It sees only the response at the **target** you configured. Thus confidence depends heavily on which components were placed inside the Spring test context.

### 2.1. What a Controller Slice Typically Can Verify

With `@WebMvcTest(OrderController.class)` and `MockMvcTestTarget` properly configured, tests can verify:

- **Request mapping:** URL, HTTP method, path variables, query parameters, media types.
- **Request binding:** how Spring MVC binds queries/bodies into controller parameters or DTOs.
- **Response serialization:** JSON field names and types emitted by the controller through the test context's `ObjectMapper`.
- **HTTP status and headers:** statuses/headers actually produced by the controller and MVC config.
- **Validation and exception mapping:** provided relevant validators, `@ControllerAdvice`, and filters are loaded and run.
- **Partial authentication/authorization:** only when corresponding Spring Security is configured and not bypassed.

This benefit is real. A controller slice can catch bugs when a developer changes `@GetMapping("/api/v1/orders/{id}")` to `"/api/v2/orders/{id}"`, edits `@JsonProperty`, or drops a response header—**provided** requests/responses traverse that code and the Pact expresses matching expectations.

### 2.2. What a Controller Slice Does Not Automatically Prove

| Component or Behavior | When the Service Is Mocked, What Can Be Missed? |
| --- | --- |
| Service logic | Wrong monetary calculations, wrong order filtering, wrong status mapping, unimplemented business branches |
| Entity → domain → DTO | Currency conversions, timezones, enums, missing or null fields originating from real data |
| Repository and database | Broken queries, lazy JPA relationships, bad migrations/schemas, constraints, and transactions |
| Cache | Stale data returned, missing invalidation after writes |
| Downstream clients | Wrong paths/headers called, mishandled timeouts or remote errors |
| Configuration | Bean wiring, feature flags, profiles, production config differing from MVC slice |
| Security | Different filter chains/tokens/authorization if disabled or replaced in slice |
| Service exceptions | `@ControllerAdvice` never exercised against exceptions thrown by the real service |
| Side effects | Event publishing, record persistence, transactions, and subsequent operations do not execute |
| Runtime HTTP stack | Network ports, servlet container/HTTP config absent from `MockMvc` target |

Key takeaway: **not every row in this table has to live inside a single Pact provider test**. Yet whenever an item lies outside test scope, never use a PASS result to claim that item was verified.

## 3. Example of a Business Bug Masked by Mocking

Suppose Orders stores totals in **major currency units** in the database:

~~~text
Database:
  order_id = ord-42
  total_major = 1250.00
  carrier_code = trk-42

HTTP contract with Checkout:
  totalMinor = 125000  (1250.00 × 100)
~~~

The correct service converts `totalMajor` to `totalMinor`:

~~~java
OrderResponse getOrder(String id) {
    OrderEntity entity = repository.findById(id)
        .orElseThrow(() -> new OrderNotFoundException(id));

    long minorUnits = entity.getTotalMajor()
        .movePointRight(2)
        .longValueExact();

    return new OrderResponse(
        entity.getId(),
        minorUnits,
        carrierGateway.deliveryStatus(entity.getCarrierCode())
    );
}
~~~

An accidental regression drops multiplying by 100:

~~~java
// Business bug: failed to convert major units to minor units.
long minorUnits = entity.getTotalMajor().longValueExact();
// totalMinor becomes 1250 instead of 125000.
~~~

If the Pact test merely mocks `OrderService` to return a DTO with `totalMinor=125000`, it still PASSES: the buggy code **never ran**.

If the Pact test uses the real service with a fixture having `totalMajor=1250.00`, the response becomes `1250` and Pact can report a mismatch—provided the contract actually constrains the expected value or property. A matcher checking only **numeric type** will not catch `125000` turning into `1250` automatically; choose matching rules aligned with **Checkout's real needs** and add unit/business tests for monetary calculations.

These are two independent limits:

1. **Execution-scope limit:** mocks hide service code, so no matcher can see bugs inside the service.
2. **Contract-strength limit:** even with the real service running, overly loose matchers may fail to treat wrong results as violations.

Thus "running more layers" and "writing right-sized expectations" are both essential; neither substitutes for the other.

## 4. Example Controller-Only Pact Provider Test

Java/Spring example using Pact JVM JUnit 5 with MockMvc. Imports and dependencies are omitted; illustrative syntax should be verified against your chosen Pact/Spring versions.

~~~java
@Provider("orders")
@PactBroker
@WebMvcTest(controllers = OrderController.class)
class OrdersControllerSlicePactTest {

    @Autowired
    MockMvc mockMvc;

    // Spring Framework 6.2+; older Boot versions typically use @MockBean.
    @MockitoBean
    OrderService orderService;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new MockMvcTestTarget(mockMvc));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("order ord-42 exists")
    void orderExists() {
        when(orderService.getOrder("ord-42"))
            .thenReturn(new OrderResponse(
                "ord-42", 125000, "READY"
            ));
    }

    @State("order ord-404 does not exist")
    void orderMissing() {
        when(orderService.getOrder("ord-404"))
            .thenThrow(new OrderNotFoundException("ord-404"));
    }
}
~~~

**This test is useful** when its goal is stated accurately: verifying the **HTTP/MVC contract at the controller** against mocked service data and exceptions. It can catch breaking changes in routes, DTO serialization, statuses, and exception mapping.

Yet it does not prove:

- `OrderService` retrieves `ord-42` from the real repository.
- The service calculates amounts and resolves Carrier status correctly.
- The repository locates records under the migrated database schema.
- The Spring Boot app boots and wires cleanly under the deployment profile.
- Production network/server/filter configurations match the MVC slice.

A subtle risk: the test itself constructs `OrderResponse` with the exact fields Pact requires. Even if the real service implementation **has never built that DTO**, the test can still PASS.

### 4.1. Is MockMvc the "Real Provider"?

There are two distinct perspectives:

- The controller is **real code** executing inside a Spring MVC test context. Verifying routing/serialization with MockMvc is valuable for that layer.
- Yet **the full provider application** does not execute its real business processing path when services are mocked. Consequently, the result has a **narrower scope** than verifying through the real application.

Do not declare MockMvc useless, nor insist every contract use a TCP port. What matters is the fidelity of the **response-producing path**. A MockMvc test with real services and a test database can be stronger than an HTTP port test that mocks the very service generating responses.

### 4.2. Spring Test Slice and Security Config Notes

`@WebMvcTest` typically loads a limited Spring MVC configuration set and may auto-configure security depending on version, dependencies, and setup. Adding `@AutoConfigureMockMvc(addFilters = false)` or disabling security removes proof that requests passed real security filters.

Similarly, if production `@ControllerAdvice`, custom Jackson modules, filters, interceptors, or validators are not loaded, test behavior can diverge from the live application.

Therefore, when using a controller slice, document:

- Which beans/configurations are included in the test.
- Which filters/security are applied or bypassed.
- Whether exception handlers and JSON settings match the real app.
- Which layers are replaced and which other tests protect them.

## 5. Provider State Must Not "Write the Response for the Provider"

A Pact interaction often specifies a state like:

~~~json
{
  "description": "checkout reads an existing order",
  "providerStates": [
    {"name": "order ord-42 exists"}
  ]
}
~~~

The state name expresses a **business precondition**; it does not dictate specific provider tables, columns, or services. The provider decides how to establish that condition.

Two patterns of state setup:

| Setup Pattern | What It Does | Evidence Level |
| --- | --- | --- |
| Stub `OrderService` to return a ready-made `OrderResponse` | Injects output right at the controller/service boundary | Verifies controller/MVC only with test-chosen DTO |
| Seed `OrderEntity` in test DB, stub outbound `CarrierGateway` | Prepares input for the real service to process | Covers controller, service, mapper, repository, serializer, and mocked-dependency behavior |

When writing provider states, ask yourself:

> "Am I preparing **inputs/conditions** for the provider to process, or fabricating **the very response** Pact will inspect?"

If the state returns the response directly, label it clearly as a controller contract test; never present it as evidence of the full provider implementation.

### 5.1. Preventing State Leakage

A state inserting an order into the database without cleaning up can cause `"order does not exist"` to return `200`. Conversely, mocks left stubbed from a prior state can distort statuses or bodies of subsequent states.

Make setup independent per interaction and cleanup/reset idempotent; avoid relying on Pact execution order. With HTTP requests over Spring Boot's random port, test and server threads can use different transactions: **rollback on the test thread does not automatically roll back side effects committed by server requests**.

## 6. Expanding Scope: Verifying the Real Running Provider

A stronger option runs the Orders Spring Boot app with real services and real repositories against a test database while **isolating `CarrierGateway`**—an external dependency outside the Checkout–Orders boundary.

~~~mermaid
flowchart LR
    V["Pact HTTP verifier"] --> API["Real Orders Spring Boot"]
    API --> CT["Controller + exception handler"]
    CT --> SV["Real OrderService"]
    SV --> DB["OrderRepository + test database"]
    SV --> CG["CarrierGateway mock"]
    SV --> MAP["Real DTO mapper + Jackson"]
    MAP --> RES["HTTP response matched by Pact"]
~~~

Illustrative skeleton:

~~~java
@Provider("orders")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("contract-test")
class OrdersProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    ContractOrderFixture fixture;

    // Replace only outbound dependencies; never replace OrderService.
    @MockitoBean
    CarrierGateway carrierGateway;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("order ord-42 exists")
    void existingOrder() {
        fixture.reset();
        fixture.saveOrder(
            "ord-42",
            new BigDecimal("1250.00"),
            "trk-42"
        );
        when(carrierGateway.deliveryStatus("trk-42"))
            .thenReturn("READY");
    }

    @State("order ord-404 does not exist")
    void missingOrder() {
        fixture.reset();
    }

    @AfterEach
    void cleanup() {
        fixture.reset();
    }
}
~~~

Here `ContractOrderFixture` is a project-built test helper, not a Pact API. It must write data via an appropriate transaction so HTTP requests see the fixture, delete only test resources, and remain repeatable. `OrderService`, `OrderController`, mappers, Jackson, and repositories are real beans.

Pact calls Orders over HTTP on the test port; Orders reads from the test database and uses the mock for `CarrierGateway`. When the service miscalculates totals or the controller mis-serializes JSON, the live response diverges from the Pact. To guard monetary fields properly, matchers must express **values or rules Checkout depends on**, not merely numeric types.

**This is still not an end-to-end test:** the real Carrier HTTP client and live Carrier system are untested. Verify those in another layer such as adapter integration tests with WireMock or a separate Orders–Carrier contract.

### 6.1. Why Keeping a Real Database Is Usually Valuable

A service can pass with a mocked repository yet break on real JPA because:

- Fields map to wrong column types or names.
- N+1 queries, lazy loading, or transactions fail while assembling DTOs.
- Pagination/filtering logic behaves wrongly.
- Migrations conflict with entities.
- Timezone/decimal precision differs between H2 and PostgreSQL.

Using a production-compatible test database (such as PostgreSQL via Testcontainers) boosts confidence at higher runtime cost. If using fake repositories to keep provider verification fast, note that persistence is out of scope and keep dedicated **repository/integration tests**.

### 6.2. Keeping Business Paths That Decide the HTTP Response

Some services invoke complex downstreams. You may mock **outbound ports** (such as `CarrierGateway`), yet keep:

- Logic mapping gateway errors to HTTP `503`/`504` if Pact covers those interactions.
- Logic deciding `404`, `409`, validation errors, or retries/fallbacks affecting responses.
- Entity/domain-to-API DTO mappers and Jackson serializers.
- Code branches that determine fields read by the consumer.

Mocking the entire `OrderService` prevents those branches from running. Mocking `CarrierGateway` to return `READY` keeps `OrderService` branches under test; verifying that the real HTTP client calls Carrier with the right path/headers requires another test.

## 7. When Is a Controller Slice with Mocked Services Still Reasonable?

Using a controller slice is not always wrong. It fits when:

1. **Goal is strictly protecting the MVC contract:** route changes, request DTOs, response serialization, status codes, and exception handlers.
2. **Remaining layers are protected by other test tiers:** service integration tests, repository tests, downstream contracts.
3. **Team accepts the narrow evidence scope** and does not rely on that result alone to gate provider deployment.
4. **Fast pull-request feedback is needed:** controller slices run many interactions quickly to catch HTTP bugs early while full provider verification runs at a later gate.
5. **Architecture has clean boundaries:** the controller is purely a thin adapter and the controller/MVC contract is a defined API commitment.

Conversely, running only a controller slice is especially risky when:

- The service was recently refactored or changed mapping/calculation rules.
- The provider aggregates multiple data sources and business states.
- Field names and types depend on real mappers/entities.
- States involve complex `200/404/409` conditions.
- Endpoints depend on critical auth, filters, exception handlers, or feature flags.
- The pipeline uses **Pact verification PASS** as the primary signal authorizing independent deployment.

### Verification Depth Matrix

| Tier | How It Runs | What Bugs It Catches Well | What Must Not Be Inferred |
| --- | --- | --- | --- |
| L1 | `@WebMvcTest` + MockMvc + mocked service | MVC routes, binding, serialization with mocked DTOs | Service, DB, and full wiring work |
| L2 | `@SpringBootTest` + MockMvc + real service + test DB | Service, repository, MVC context in-process | Production network/server config is always right |
| L3 | `@SpringBootTest(RANDOM_PORT)` + real service + test DB + downstream stub | Server HTTP, service, data, mapping, and responses | Production downstreams work, all prod configs are right |
| L4 | Environment integration / E2E across multiple live services | Connectivity and behavior of deployed app versions | All branches, rare faults, or load capacity covered |
| Supplementary | Service unit, repository/adapter, security/resilience tests | Business rules and isolated adapters | All consumer Pacts automatically satisfied |

Tiers are not an absolute ranking of quality. An L3 test with overly loose matchers or bad fixtures can still miss bugs. A strong strategy combines **clear scope + deterministic data + accurate matching rules + appropriate supplementary evidence**.

## 8. Three Bug Classes Easily Missed When Mocking Services

### 8.1. Data Mapping Bugs

Suppose Orders stores `totalMajor` in the database yet the API must emit `totalMinor`. The controller receives an already-correct DTO from the mock, leaving conversion untested.

**Protection:** keep real services and response mappers in provider verification; add unit tests for monetary calculations covering boundary values and decimal precision.

### 8.2. Exception Handling Bugs

A controller slice can stub:

~~~java
when(orderService.getOrder("ord-404"))
    .thenThrow(new OrderNotFoundException("ord-404"));
~~~

This tests that the exception handler converts `OrderNotFoundException` into HTTP `404`, yet **does not prove** the real service actually throws that exception when the database lacks the order. If the real service returns `null`, throws a different exception, or returns a default object, the real contract may break.

**Protection:** prepare a provider state with no record and invoke the real service/repository. Add dedicated tests for exception-mapping logic when needed.

### 8.3. Security and Environment Config Bugs

An MVC slice test might disable filters and send tokenless requests and PASS. Yet when deployed, Spring Security may require a different scope, return `403`, or alter CORS/headers Checkout relies on.

**Protection:** retain the security chain in at least one verification tier if the contract depends on auth; use controlled test credentials/issuers and test `401/403` statuses per consumer needs. Never treat fake auth as proof of the full production OAuth flow.

## 9. Balancing Speed and Confidence

A pragmatic two-tier strategy:

~~~mermaid
flowchart TD
    A["PR modifies Orders API"] --> B["L1 controller slice: fast run"]
    B --> C{"PASS?"}
    C -- "No" --> X["Fix HTTP/MVC contract"]
    C -- "Yes" --> D["L3 full provider verification: real service + test DB"]
    D --> E{"PASS?"}
    E -- "No" --> Y["Fix service, mapper, fixture, or contract"]
    E -- "Yes" --> F["Required adapter/repository/security tests"]
    F --> G{"Enough evidence for candidate version?"}
    G -- "No" --> Z["Block release"]
    G -- "Yes" --> H["Publish verification result + evaluate deploy"]
~~~

Controller slices help provide **fast feedback**, yet when deciding whether a provider version meets consumer Pacts, the final gate must rest on tests with sufficient implementation depth or a tightly governed combination of tests.

**Never publish a controller-slice PASS as if it verified real services/repositories** when using Pact Broker and `can-i-deploy` as a deployment gate. Pact Broker records verification results per version pair; it **cannot automatically inspect how deeply a test mocked internals**. That responsibility belongs to the pipeline, test ownership, and publication policy.

### Suggested Gate Allocation

| CI Gate | Test Tier | Objective |
| --- | --- | --- |
| Fast PR | MVC/controller slice + unit tests | Catch syntax and HTTP contract breaks early |
| Provider build candidate | Pact provider verification via real app with fixtures | Compatibility evidence for the candidate |
| Dependency adapters | WireMock/MockWebServer, database integration | Verify outbound/DB parts replaced in contract tests |
| Deployment | Pact Broker compatibility + environment version data | Block version pairs lacking sufficient evidence |
| Post-deploy | Smoke/observability | Confirm live config, routing, and connectivity work |

Never treat an all-green pipeline as absolute proof: every tier has its own goals, data, environment, and limits.

## 10. Role of Matching Rules and Provider State in This Problem

Even after replacing mocks with real services, Pact quality still depends on matching rules.

Example:

~~~java
new PactDslJsonBody()
    .stringType("id", "ord-42")
    .numberType("totalMinor", 125000)
    .stringValue("deliveryStatus", "READY");
~~~

- `stringType("id", ...)` only requires `id` to be a string, not specifically `ord-42`.
- `numberType("totalMinor", ...)` only requires a number, so `1250` and `125000` both match **by type**.
- `stringValue("deliveryStatus", "READY")` pins the exact status `READY`.

If Checkout genuinely relies on `id` matching the request and exact pricing, select matchers or supplementary tests expressing that relationship. Pact protects **what the contract specifies**, not every implicit business rule.

Provider state should create concrete data putting the app on the branch to verify:

~~~java
@State("order ord-42 exists")
void stateOrderExists() {
    fixture.reset();
    fixture.saveOrder("ord-42", new BigDecimal("1250.00"));
}
~~~

States should not inject `OrderResponse` directly into service mocks when verifying real services. If a state serves a controller slice, stubbing is allowed provided the narrow scope of that test is interpreted accurately.

An interaction may still require a downstream mock returning a fixed Carrier status. Mocking **dependencies behind the provider** is fine, while avoiding mocking the code that translates provider data into fields consumers rely on.

## 11. Relationship to Spring Cloud Contract

**Spring Cloud Contract** generates provider verification tests and stubs from a Groovy/YAML contract DSL; **Pact** typically originates from consumer needs with Pact Broker managing versions and verification results. Their workflows differ, yet **neither framework prevents mocking at the wrong boundary**.

A provider verification test generated by Spring Cloud Contract, if its base test class mocks the entire service to return expected responses, risks checking only a controller slice as well. Conversely, a Pact test using MockMvc that loads real services and a test database can verify far more.

When reviewing tests in either tool, ask not merely "Pact or Spring Cloud Contract?", but:

- Which **component** actually receives requests in the test?
- What creates the response the verifier inspects?
- Do provider state inputs pass through business logic?
- What is the contract source and which version is verified?
- Do mocked parts have matching supplementary tests?

If an organization also publishes **Spring Cloud Contract stubs** downstream, consumer tests against stubs do not prove a candidate provider works unless the matching provider build passed its contract tests. Keep the chain of evidence intact: contract → provider verification → stub artifact → consumer test → deploy gate.

## 12. Review Checklist for a Spring Pact Provider Test

Before declaring a provider verification test sufficient as a deployment gate, check:

1. **Target:** Does Pact run with `MockMvcTestTarget` or `HttpTestTarget`? Which components live in the test context?
2. **Spring scope:** `@WebMvcTest` or `@SpringBootTest`? Which service/controller/mapper beans are real vs. mocked?
3. **Response source:** Are DTOs/bodies built by real services, or returned straight from `when(...).thenReturn(...)`?
4. **Provider state:** Creates repeatable fixtures, or merely stubs a value to "satisfy Pact"?
5. **Security:** Do filters, authorization, and exception handlers run when Pact checks them?
6. **Database:** Are queries/repositories/transactions tested, or protected by another integration test layer?
7. **Downstream:** Which gateways are stubbed, which HTTP adapter layers go untested, and which tests cover them?
8. **Matching rules:** Are critical fields constrained with the right type/value/format/policy?
9. **Isolation:** Are state/setup/cleanup independent across interactions and CI workers?
10. **Provenance:** Which Pact version and provider build are attached to the verification result? Does the pipeline distinguish slice results from full verification?
11. **Release:** Do Pact Broker and target environment records hold enough data for `can-i-deploy`?
12. **Limits:** Does test documentation state clearly what **remains unproven**?

A "PASS" contract where the team cannot answer questions 3 and 10 warrants re-examination.

## 13. Hands-On Exercise

Build a Spring Boot Orders API containing:

- `OrderController` with `GET /api/v1/orders/{id}`.
- `OrderService` reading from `OrderRepository` and converting `totalMajor` to `totalMinor`.
- `CarrierGateway` returning shipping status.
- Two Pact interactions: existing order returning `200` and missing order returning `404`.

**Part A — Demonstrate the limits of a controller slice**

1. Write Pact provider verification using `@WebMvcTest`, `MockMvcTestTarget`, and a mocked `OrderService` returning exact DTOs.
2. Intentionally alter the real service to miscalculate money conversion or fail to throw `OrderNotFoundException` when missing.
3. Observe that the controller slice can still PASS because the real service never ran.
4. Change a route, JSON field, or controller response status and note which bugs the slice catches.

**Part B — Add verification against the real application**

5. Use `@SpringBootTest(RANDOM_PORT)`, `HttpTestTarget`, real repository/test database; mock only `CarrierGateway`.
6. Seed `ord-42` with `totalMajor=1250.00`; inspect the response and compare against the Pact.
7. Create a missing-order state; verify `404` logic, exception handler, and real error JSON.
8. Tighten Pact constraints on values Checkout truly uses; add service unit tests for currency conversion.
9. Make fixture cleanup idempotent after each interaction, run the suite multiple times, and reverse execution order.

**Part C — Design CI/CD**

10. Propose a fast PR gate using the controller slice and a candidate gate using full provider verification.
11. Specify which results get published to Pact Broker with provider versions; explain how to avoid publishing a slice PASS with overly broad claims.
12. Add tests for the `CarrierGateway` adapter using an HTTP stub and document remaining limits.

**Completion criteria:** clearly explain why a passing controller slice does not mean `OrderService` is correct, demonstrate a bug slipping past mocks and getting caught by real services (or suitable business tests), and design a test strategy with clear evidence boundaries before deployment.

## Summary

**Verifying only the controller with mocked services** is a useful tool for protecting HTTP/MVC interfaces, yet it does not prove the provider can genuinely construct responses from data and business rules. Pact merely compares responses from **the configured target** against the contract; it cannot automatically tell DTOs from mocks apart from DTOs from real services. In Java/Spring, choose the appropriate depth—keeping layers that determine status/body/headers real when using results as compatibility evidence, and replacing only dependencies outside the boundary under verification. Combining isolated provider states, sound matching rules, supplementary adapter/repository tests, and version tracking in Pact Broker keeps CI/CD gates free from false confidence caused by over-deep mocking.
