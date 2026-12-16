# Acceptable Scope for Replacing Dependencies Behind the Provider

## Lesson Objectives

When verifying a Pact at the **provider**, we want to prove that the provider version under test actually satisfies the interactions requested by consumers. However, providers often call a database, a third-party service, a queue, a payment system, or another internal API. If every dependency runs live, tests become hard to reproduce and fragile due to environmental issues. If mocked too deeply, tests may pass even while the real API returns wrong results.

After this lesson, you will be able to:

- Identify **boundaries that must remain real** when running Pact provider verification in a Java/Spring application.
- Classify dependencies behind the provider: replaceable dependencies, dependencies that should use real test instances, and parts that must not be mocked if contract verification is to remain meaningful.
- Set up **provider state** and isolated data, replacing only outbound ports with controlled mocks/stubs or fakes.
- Distinguish **consumer–provider contract** verification from adapter tests, database tests, business correctness tests, and end-to-end tests.
- Design test evidence and CI/CD gates to prevent situations where Pact passes while real deployments break integration.

## 1. Ask the Right Question: What Are We Proving?

Suppose a system has three components:

- **Checkout** calls the Orders API to read order status; Checkout is a *consumer* of Orders.
- **Orders** is the *provider* of the API Checkout consumes. Orders has a controller, service, repository, serializer, and error handling.
- **Carrier** is a shipping service that Orders calls to fetch delivery status; Carrier is a **downstream dependency** from Orders' perspective.

Checkout needs the following interaction:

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

Checkout's Pact consumer test describes the requests, responses, and matching rules Checkout actually depends on. **Pact provider verification** sends matching requests to a running Orders build and compares responses against the Pact. It must prove that Orders receives the HTTP request, looks up order info, assembles data, serializes JSON, and returns responses matching the commitment.

Yet to perform that test, **calling the real Carrier is not mandatory**. If Carrier is replaced by a fake adapter supplying stable data, the test remains valid for **the contract between Checkout and Orders**—provided Orders' code responsible for handling requests and responses still runs for real.

~~~mermaid
flowchart LR
    P["Pact verifier sends HTTP request"] --> C["Orders: routing / filters / controller"]
    C --> S["Orders: service and mapping"]
    S --> D["Orders: repository + test database"]
    S --> G["Orders: CarrierGateway"]
    G --> F["Stub or mock Carrier"]
    S --> R["Orders: real JSON / HTTP response"]
    R --> V["Pact matches response"]
~~~

**The verification boundary** is the interface Checkout sees on Orders. Replacing calls **outbound from Orders** can be reasonable; replacing Orders' own mechanism that builds responses at that interface destroys evidence value.

## 2. Easily Confused Concepts

| Concept | Role in the Orders scenario | Question to answer |
| --- | --- | --- |
| Consumer | Checkout | Which behaviors does Checkout depend on? |
| Provider under verification | Orders | Can this Orders build fulfill the Pact? |
| Downstream dependency | Carrier, payment gateway, notification system | Which outputs must be controlled for test stability? |
| Test double | Mock, stub, or fake of CarrierGateway | **Which dependency** does it replace and what verification scope is lost? |
| Provider state | State setup so Orders returns meaningful responses | Which orders, data, or downstream behaviors must be seeded before the request? |
| Pact Broker | Manages Pacts and verification results by version | Which consumer/provider version pair has been verified? |

A **mock** is typically an object with programmed behavior that can record calls; a **stub** returns predefined responses; a **fake** has a simpler working implementation, like an in-memory repository. In practice terms are sometimes used interchangeably, so what matters is **which part the double replaces**, not the class name.

**Provider state** is not the place to mock the entire API response. It is the step that prepares preconditions so the **real provider** generates the response itself, such as creating record ord-42 and having CarrierGateway return READY.

## 3. Principle for Deciding Mocking Scope

A pragmatic criterion:

> In provider verification, keep real the components that fulfill the observable commitments of the provider; replace only external dependencies or adapters with clear isolation reasons, and add separate tests for the replaced parts.

### 3.1. Component Map

| Component when verifying HTTP API | Recommended handling | Risk if mocked |
| --- | --- | --- |
| HTTP route, HTTP method, path, query, status | **Run real** via application/controller | Fails to catch changed routes or status codes |
| JSON serialization, DTO, headers, content type | **Run real** | Contract stays green even when Jackson renames fields or changes types |
| Validation and exception mapping | **Run real** if behavior belongs to Pact | Fails to catch 400/404/409 turning into different responses |
| Endpoint authentication/authorization | **Run real** if consumer depends on it; use test credentials | Misses changed headers/tokens or 401/403 behavior |
| Service logic producing provider response | **Run real** within the verified interaction scope | Mocking service to return canned DTOs makes tests nearly meaningless |
| Repositories/data stores owned by Orders | Prefer **real test database with fixtures**; fake/mock only with scope awareness | May miss SQL queries, mappings, and transaction/schema issues |
| Network client calling Carrier | **Can stub/mock/fake** at outbound boundary | Does not test that client's HTTP adapter, timeouts, or error translation |
| External email/SMS, Kafka publisher, telemetry | **Can replace** if side effects are outside the Pact under test | Does not test publishing messages or sending emails |
| Clocks, random IDs, volatile data sources | Can pin or inject deterministic sources | Mocking at the wrong level can mask formatting or semantic bugs |
| Orders HTTP web server | Prefer real server or appropriate real HTTP layer | Testing too low in stack can miss production config |

These are **evidence-level recommendations**, not a mandate that every test use the exact same architecture. A contract test using MockMvc can still prove routing/serialization/controller behavior if real config is loaded; a test using a random HTTP port additionally tests the network/server layer. Document clearly which level is used.

### 3.2. Three Questions Before Replacing a Dependency

1. **Which side of the boundary is the dependency on?** If it is a client calling an external system, replacement is usually reasonable. If it is Orders' controller or response mapper, replacement enters the area under test.
2. **Which Pact commitments does it affect?** If consumers rely on Orders translating a Carrier timeout into 503 with a specific error code, tests must traverse that error-translation logic; you can make the mock Carrier *throw a timeout*, without mocking the controller to return 503 directly.
3. **Do other tests protect the isolated part?** Mocking CarrierGateway skips how the adapter builds HTTP requests, parses responses, and handles network errors. Test the adapter separately with an HTTP stub or matching integration tests.

## 4. Concrete Example: Keep Orders Real, Replace CarrierGateway

Suppose Orders has the architecture:

~~~text
GET /api/v1/orders/{id}
  -> OrderController
  -> OrderService
       -> OrderRepository (PostgreSQL)
       -> CarrierGateway (calls Carrier API)
  -> OrderResponseMapper
  -> Jackson / HTTP response
~~~

**What must be verified:** Orders returns the status 200, Content-Type, id, totalMinor, and deliveryStatus described by Checkout in the Pact. Carrier supplies status behind Orders; it is not part of the direct contract between Checkout and Orders.

### 4.1. Consumer-Side Pact

Condensed example using Pact JVM Java DSL (imports and dependencies omitted):

~~~java
@Pact(consumer = "checkout", provider = "orders")
RequestResponsePact orderReady(PactDslWithProvider builder) {
    return builder
        .given("order ord-42 exists and carrier reports READY")
        .uponReceiving("checkout reads an order")
        .path("/api/v1/orders/ord-42")
        .method("GET")
        .headers("Accept", "application/json")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringType("id", "ord-42")
            .numberType("totalMinor", 125000)
            .stringValue("deliveryStatus", "READY"))
        .toPact();
}
~~~

In this example, id and totalMinor are declared by type, whereas deliveryStatus is pinned to READY. That is **Checkout's choice**: if Checkout only needs statuses from an enum set, design a fitting matching rule; if UI behavior depends specifically on READY, write an interaction describing READY.

Checkout's Pact test only simulates the provider. To know whether real Orders satisfies the Pact, run **provider verification**.

### 4.2. Provider Verification with Spring Boot and a Fake Dependency

An illustrative test class running Orders over real HTTP:

~~~java
@Provider("orders")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrdersPactProviderTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderRepository orderRepository;

    // Spring Framework 6.2+; older projects may use @MockBean.
    @MockitoBean
    CarrierGateway carrierGateway;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("order ord-42 exists and carrier reports READY")
    void readyOrder() {
        orderRepository.deleteAll();
        orderRepository.save(
            new OrderEntity("ord-42", 125000, "trk-42")
        );
        when(carrierGateway.statusFor("trk-42"))
            .thenReturn("READY");
    }

    @State("order ord-404 does not exist")
    void missingOrder() {
        orderRepository.deleteAll();
    }
}
~~~

**This is an illustrative skeleton**, not a standalone compilable Java file: OrderEntity, OrderRepository, and CarrierGateway are application classes; imports, Pact/Spring/Mockito dependencies, Broker config, test database, and corresponding Pacts are required. `@MockitoBean` is from Spring Framework 6.2+; older Spring Boot versions commonly use `@MockBean`. If Orders enforces authentication, also configure valid test credentials.

Key points:

- `@SpringBootTest(RANDOM_PORT)` runs the Spring Boot application; Pact sends requests to a real HTTP port.
- `@Provider` picks the provider name matching the Pact; `@PactBroker` fetches Pacts from the Broker per project config.
- `@State` prepares state before the interaction, creating ord-42 data and CarrierGateway's return value. It does not return HTTP responses to Pact directly.
- **OrderController, OrderService, response mapper, and Jackson still run for real**. If the controller renames `totalMinor` to `amount`, verification must fail even though CarrierGateway is mocked.
- `@MockitoBean` replaces only an **outbound port**. It does not prove the HTTP client adapter calls Carrier with the right path/headers; that needs a separate test.

Reset mocks and fixtures using appropriate test mechanisms so state never leaks between interactions. When sharing a database, global deletes can conflict with parallel tests; prefer dedicated databases/schemas/containers or isolated seed/reset schemes.

### 4.3. What to Strictly Avoid

The following example undermines provider verification:

~~~java
// Anti-pattern: mocking the service that builds Orders responses.
@MockitoBean
OrderService orderService;

@State("order ord-42 exists and carrier reports READY")
void ready() {
    when(orderService.getOrder("ord-42"))
        .thenReturn(new OrderResponse(
            "ord-42", 125000, "READY"
        ));
}
~~~

If OrderService contains mapping, validation, or pricing logic, this test no longer runs that logic. Tests can pass while the real implementation maps statuses wrongly, rounds prices wrongly, or queries the wrong repository. It still checks parts of the HTTP controller/serialization, yet **is insufficient to conclude the provider implements the interaction end-to-end within application scope**.

An even worse anti-pattern is returning canned responses directly inside a test controller or using a mock HTTP server **in place of Orders itself**. Pact would only compare against a response fabricated by the test; the provider build goes unverified.

## 5. Replacing Mock Objects with HTTP Stubs When Adapter Coverage Is Needed

There are two styles of replacing an external dependency, yielding two levels of evidence:

| Approach | What is actually tested | What is not tested |
| --- | --- | --- |
| Mock `CarrierGateway` interface with Mockito | Orders controller/service/mapping; Orders' reaction to gateway values or errors | HTTP client adapter, base URL, headers, JSON mapping from Carrier |
| Have Orders call an HTTP stub like WireMock/MockWebServer | Orders and Carrier HTTP adapter: method/path/headers/request parser/response parser against stub | Real production Carrier, production auth, and real network stability |
| Call real Carrier in an integration environment | Network path across both apps if test conditions are stable | May still not represent all production states, and tests couple to environment |

If Orders needs to prove translating Carrier's response into Checkout's response, an **HTTP stub at the Carrier boundary** may fit better than Mockito at the gateway.

Illustrative HTTP stub defining Carrier response:

~~~json
{
  "request": {
    "method": "GET",
    "url": "/v1/tracking/trk-42"
  },
  "response": {
    "status": 200,
    "headers": {
      "Content-Type": "application/json"
    },
    "jsonBody": {
      "trackingCode": "trk-42",
      "state": "READY"
    }
  }
}
~~~

This is an example WireMock mapping. In tests, point `carrier.base-url` to WireMock running on a test port so **Orders' `CarrierHttpClient` remains real**. Provider Pact verification traverses the HTTP adapter before building Checkout's response. Bugs where Orders sends the wrong path or misparses `state` are caught.

Spring Cloud Contract can also produce **stub artifacts** for the Carrier dependency if Carrier publishes contracts via Spring Cloud Contract. Orders can use Stub Runner in downstream integration tests. This adds control over the Orders–Carrier contract; it **does not replace** Orders verifying Pacts generated by Checkout.

### Choose Depth by Purpose

**If the sole goal** is verifying Checkout–Orders commitments, mocking the out-of-scope gateway is valid as long as internal mapping stays real. **If the goal also covers how Orders integrates with Carrier**, use an HTTP stub and add dedicated adapter tests. Do not force a single Pact provider test to prove every network call and every operational property simultaneously.

## 6. Is the Database a Replaceable Dependency?

The database sits behind the provider, yet should not always be mocked. It directly shapes responses and can surface bugs in SQL queries, ORM mappings, transactions, timezones, or entity-to-DTO serialization.

### Options by Confidence Level

1. **Production-like test database** (e.g., PostgreSQL in Testcontainers): fits when provider states create data and endpoints read it. Tests repository/ORM/queries with realistic behavior.
2. **In-memory database**: fast setup, yet can differ from production in SQL dialect, constraints, and transactions. Use only when differences are acceptable or covered by other tests.
3. **In-memory fake repository**: useful for contract tests focused on mapping and responses. Recognize that queries/ORM fall outside verification scope.
4. **Mockito mock repository**: narrowest isolation. Can be valid for HTTP/controller tests if persistence is tested elsewhere, yet hard to prove integrated provider behavior when heavy logic lives in real repositories.

Distinguish **repeatability** from **realism**: fake test data does not require a fake database. A PostgreSQL test container holding fake record `ord-42` both isolates data and tests the real repository implementation.

### Provider State Must Prepare Conditions, Not Rewrite Outcomes

Two example states:

| Provider state | Fixture | Interaction expectation |
| --- | --- | --- |
| `order ord-42 exists and carrier reports READY` | Record ord-42 has totalMinor=125000 and trackingCode=trk-42; CarrierGateway returns READY | 200 with valid body |
| `order ord-404 does not exist` | No record ord-404 | 404 and committed error code |

In the second state, if the implementation accidentally returns 200 for a missing order, provider verification must catch it. Never mock OrderService to return 404 directly just to push the test through.

**Data isolation** must ensure the 200 state no longer exists when verifying 404. A sound strategy uses dedicated schemas/databases per test suite, resets fixtures before interactions, and avoids concurrent writes to the same table without locking.

## 7. Testing Downstream Errors and Degraded Behavior

Replacing downstream dependencies does not mean returning only "success" responses. If Checkout depends on behavior when Carrier times out or fails, the provider Pact must contain corresponding interactions, and provider state configures the fake dependency to trigger the right handling branch.

Suppose the agreed contract states:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{
  "code": "DELIVERY_STATUS_UNAVAILABLE"
}
~~~

An Orders-side test state might look like:

~~~java
@State("carrier cannot provide status for ord-42")
void carrierUnavailable() {
    orderRepository.deleteAll();
    orderRepository.save(
        new OrderEntity("ord-42", 125000, "trk-42")
    );

    when(carrierGateway.statusFor("trk-42"))
        .thenThrow(new CarrierUnavailableException());
}
~~~

Note: this tests whether **OrderService and Orders' exception handler** translate the gateway exception into the promised 503 response. It **does not test** whether the real adapter throws `CarrierUnavailableException` on HTTP timeouts, 502s, or dropped connections. Add a separate adapter test, e.g., an HTTP stub injecting delays, 5xx statuses, or resets, to verify error mapping.

Scenario table:

| Signal from downstream | Evidence to check at provider | Supplemental tests outside Pact |
| --- | --- | --- |
| Carrier returns READY | Orders maps deliveryStatus and JSON properly | Adapter parses Carrier responses accurately |
| Carrier reports unknown tracking code | Orders returns error/status promised to Checkout | Adapter distinguishes Carrier 404 from connection errors |
| Carrier times out | Orders returns 503 or agreed fallback | Real HTTP timeouts, retries, and circuit breakers |
| Carrier returns malformed JSON | Orders handles errors in a controlled way | Adapter decoder/deserializer and logging |
| Event publisher unavailable | Include in Pact only if it alters responses consumers depend on | Separate contract/event tests or resilience tests |

Do not add 503 errors to a Pact solely for "100% system coverage" if Checkout does not depend on that interaction. Pacts express consumer expectations; internal operational failures often fit integration/resilience tests better.

## 8. Impact on Security, Authentication, and Side Effects

### 8.1. Authentication in Front of the Provider

If Checkout sends `Authorization: Bearer ...` and relies on `401/403` error codes, security filters and endpoint protection policies belong to **contract scope**. You may simulate an issuer or signing key, using test tokens and mock OAuth/JWKS setups, yet avoid disabling Spring Security entirely and claiming the auth contract was verified.

In HTTP Pact provider verification, using a test annotation that bypasses security keeps requests from passing through the mechanism real consumers encounter. Pick valid test credentials and keep verified filters active. If a test intentionally verifies only business responses without auth, document the evidence limitation and maintain separate security tests.

### 8.2. Side Effects Behind the Provider

After GET, Orders may write audit logs, emit events, or push metrics. Side effects unobserved by Checkout in HTTP responses can be replaced during Pact verification to avoid affecting external environments.

However, if Checkout depends on a POST order-creation triggering an event or subsequent queryable state, **do not ignore that behavior merely because it sits behind the provider**. Identify the right contract type (HTTP interaction, message Pact, or dedicated workflow test) and test at the consumer-observable boundary.

For example, mocking KafkaPublisher allows verifying HTTP 201 on POST /orders, yet **does not prove** OrderCreated events are published with the right schema. Add matching message contract or adapter/message-publishing tests.

## 9. Test Layers That Must Work Together

Pact provider verification is **one layer of evidence**, not a replacement for all test types.

| Test type | Question answered | Typically replaced dependencies |
| --- | --- | --- |
| Service unit tests | Are Orders' calculation rules/error branches right? | Repositories and gateways can be mocked |
| Pact provider verification | Does this Orders build satisfy interactions Checkout uses? | Carrier and external side effects can be stubbed; keep HTTP/response logic real |
| Adapter integration tests | Does CarrierHttpClient send/read requests, headers, timeouts, errors properly? | Real Carrier replaced by WireMock/MockWebServer |
| Repository integration tests | Are SQL/ORM/migrations/queries right against target DB? | Use real test database, do not mock repository |
| Message contract tests | Do emitted events match schemas event consumers need? | Broker or transport can use test infrastructure |
| End-to-end/smoke tests | Can deployed services connect together? | Fewer mocks, more reliance on real environment |
| Load/resilience tests | Are latency, retries, and circuit breakers right under load? | Dedicated experimental test setup |

For a critical API, a valuable combination is **Pact provider verification with downstream stubs + adapter integration tests + repository tests + a few smoke tests across integration environments**. Each layer has a distinct target, so green tests must be interpreted strictly within their layer.

### Two Fallacies About Evidence Scope

**Fallacy A: "Pact is green, so downstream works."** Groundless if CarrierGateway was mocked. Pact only proves Orders handled simulated responses according to its contract with Checkout.

**Fallacy B: "Zero mocks is the only real contract test."** Calling every live dependency makes tests flaky or coupled to environment state. Pact does not demand testing the whole system end-to-end; it demands verifying **the real provider at the contract boundary**.

## 10. Practical Checklist When Deciding to Replace a Dependency

Before creating a provider verification test, answer:

1. **Which consumer wrote this Pact, and which HTTP/message interface does it describe?**
2. **Do verifier requests pass through the provider's real HTTP routing, filters, DTO serialization, and exception handlers?**
3. **Which classes determine the status, body, and headers Pact matches? Are any of them mocked?**
4. **Where should dependencies be isolated?** Pick outbound interfaces or remote HTTP endpoints; avoid mocking controllers/services that build responses.
5. **What data does provider state create?** Ensure independence between interactions and never use production data.
6. **Do doubles simulate both success and error branches consumers depend on?** If not, add targeted states and tests.
7. **Where is code skipped due to mocking tested?** Link to matching adapter/database/message tests.
8. **Which provider version, consumer Pact version, and deployment environment are verification results tied to?** Never use an old build's results to approve a new build.

A quick decision workflow:

~~~mermaid
flowchart TD
    A["Want to replace a dependency in provider tests"] --> B{"Does it build responses at the Pact boundary?"}
    B -- "Yes" --> C["Keep real code; seed fixtures behind it"]
    B -- "No, outbound" --> D{"Need to test real HTTP adapter?"}
    D -- "Yes" --> E["Use HTTP stub / test server"]
    D -- "No" --> F["Mock or fake gateway"]
    C --> G["Run Pact verification against provider build"]
    E --> G
    F --> G
    G --> H["Add tests for isolated parts and document scope"]
~~~

## 11. Signs Provider Tests Are Over-Isolated

| Sign | Why it is dangerous | How to fix |
| --- | --- | --- |
| Pact sends requests to a stub server representing Orders | Does not verify the real Orders build at all | Point verifier to the real Orders app/controller |
| Mocking both OrderService and OrderResponseMapper | Responses are fabricated almost entirely in tests | Keep real logic/mapping; mock only CarrierGateway |
| Adding provider states solely to return a hardcoded DTO | Tests skip real data and transformations | Seed state in DB/gateway; let Orders build responses |
| Disabling security while claiming to verify auth contract | Filters and token checks never run | Use test issuer/tokens or dedicated security tests |
| Using H2 and assuming PostgreSQL queries are verified | Two databases handle SQL differently | Add repository tests against real PostgreSQL in test containers |
| Mocking gateway timeout and concluding retries work | Mock exceptions lack real sockets or latency | Use WireMock or resilience tests for retry/timeout checks |
| Every state writes into the same shared database | Other interactions alter responses | Isolate schemas/containers and perform controlled fixture resets |
| Provider verification green on an old build | Does not prove new candidate is safe | Publish verifications tagged with exact commit/build/version |
| Pact passes while Carrier client parses JSON wrongly | HTTP adapter was mocked out | Add adapter integration tests or verify via HTTP stub |

## 12. Integrating into CI/CD and Version Management

In a consumer-driven contract model:

1. **Checkout CI** runs Pact consumer tests and publishes Checkout's Pact with a specific consumer version/branch to **Pact Broker**.
2. **Orders CI** builds the app and runs provider verification with isolated fixtures and explicitly configured downstream doubles.
3. The verifier fetches relevant Pacts from the Broker, sends requests to the Orders build under test, and publishes **verification results tagged with provider version**.
4. The pipeline runs additional adapter/database tests needed to protect replaced parts.
5. Before deployment, consult Pact Broker data (e.g., `can-i-deploy`) and deployed/released version records in the target environment to check whether **sufficient compatibility evidence** exists.

~~~mermaid
sequenceDiagram
    participant C as Checkout CI
    participant B as Pact Broker
    participant P as Orders CI
    participant D as Stub Carrier / test DB
    C->>B: Publish Pact with Checkout version
    P->>B: Fetch Pacts to verify
    P->>D: Prepare provider state
    P->>P: Send HTTP requests to real Orders build
    P->>D: Orders calls downstream stub and test DB
    P->>P: Match responses against Pact
    P->>B: Publish verification with Orders version
    P->>P: Run adapter and repository tests
    P->>B: Check deployability for target environment
~~~

When receiving a **PASS**, understand accurately: "Orders version X satisfied selected Pact interactions under the test's configured provider states and simulated dependencies." It does not mean "production Carrier has been confirmed working."

If using **Spring Cloud Contract** to generate stubs for Carrier, track which contract version produced the stub and which Carrier build verified it. Passing against a stub inside Orders CI still does not prove current production Carrier shares the same behavior without corresponding verification.

## 13. Applied Scenario: Carrier Error Changes Affect Checkout

Previously Carrier returned `state: "READY"`; Orders mapped that to `deliveryStatus: "READY"`. After a change, Carrier starts returning `state: "QUEUED"` or HTTP 404 for unknown tracking codes.

Layer-by-layer analysis:

- **Checkout–Orders Pact:** If Checkout does not recognize QUEUED, it may crash or display wrongly. Add appropriate provider states and Pact interactions when Checkout genuinely relies on that behavior.
- **Orders–Carrier adapter:** Test with HTTP stubs to ensure the adapter parses QUEUED or 404 per the new convention; if Orders does not support it yet, tests must fail.
- **Orders logic:** Keep the real mapper deciding which public status QUEUED maps to (e.g., PENDING), without mocking it into a valid OrderResponse.
- **Compatible rollout:** If Orders plans to add a new enum value in Checkout responses, verify current Checkout handles it before deploying. The provider can use intermediate states or API versioning when needed.

A test that merely mocks `CarrierGateway.statusFor()` to return `"READY"` will not catch Carrier changing its API. It remains useful for protecting the Checkout–Orders contract for state READY, yet needs supplemental adapter tests and contract version checks at the Orders–Carrier boundary.

## 14. Practice Exercise

Build a Spring Boot Orders API with endpoint `GET /api/v1/orders/{id}`, an `OrderRepository`, and a `CarrierGateway`. Checkout has a Pact requiring 200 with id, totalMinor, deliveryStatus and 404 when the order does not exist.

Tasks:

1. Write provider state creating `ord-42` in a test database with CarrierGateway returning READY; verify the Pact via HTTP requests through real Orders.
2. Intentionally rename JSON field `totalMinor` to `amount` in the controller/mapper. Observe provider verification catching the change.
3. Write an incorrect test version mocking OrderService to return a canned `OrderResponse`. Explain why the test can stay green and which parts were skipped.
4. Instead of mocking CarrierGateway, run an HTTP stub so Orders calls the real Carrier adapter. Intentionally change the remote path from `/v1/tracking/trk-42` to an unstubbed path and identify which test fails.
5. Create state `order ord-404 does not exist` and ensure the 404 response passes through the real exception handler. Rerun tests in another order to check for fixture leakage.
6. Simulate a Carrier timeout and verify Orders maps it to HTTP 503 per commitment; add a separate adapter test for real network timeouts.
7. Write a verification-scope table listing: which components ran real, which were replaced, why they were replaced, and which tests protect the replaced parts.

**Passing criteria:** Pact verifier calls the real Orders build, breaking the HTTP contract fails tests, fixtures stay isolated, downstream is replaced at a sound boundary, and isolated adapter behaviors have clear supplemental tests.

## Summary

The right scope for replacing dependencies behind a provider is governed by **the contract boundary under verification**. For a Checkout–Orders Pact, Carrier and out-of-scope side effects can be simulated, yet execution paths producing HTTP status, headers, bodies, and errors observed by Checkout must stay real. Use provider state to drive fixtures rather than fabricating responses on the provider's behalf. Combining Pact provider verification with adapter/database/message tests and versioned data in Pact Broker yields reliable evidence while keeping tests stable and repeatable.
