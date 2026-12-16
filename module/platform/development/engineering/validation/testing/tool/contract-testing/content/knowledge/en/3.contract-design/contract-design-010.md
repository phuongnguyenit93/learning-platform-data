# Defining Testing Responsibilities of Both Sides

In a Java/Spring microservices system, integration bugs frequently happen at the boundary between the service **consuming an API (consumer)** and the service **providing an API (provider)**. For example, a payment app relies on the `totalAmount` field returned by an order service; if the provider renames the field to `amount` without discovering that dependency, the consumer can break even though each service continues passing its own unit tests.

**Contract testing** reduces that risk by checking an executable agreement on requests, responses, or messages exchanged between the two sides. However, a contract is only useful when it is clear **who states expectations, who verifies compliance, who prepares data, who publishes results, and who handles changes**.

This lesson belongs to the **Contract Design** chapter, within the scope of automating contract testing using **Pact, Pact Broker, and Spring Cloud Contract**. The focus is defining the boundary of responsibilities between consumer and provider, coordinating to protect compatibility, using stubs for their proper purpose, and bringing results into CI/CD.

## 1. Two Sides Are Two Roles at an Integration Boundary

**Consumer** is the component calling an API or receiving a message to do its work. **Provider** is the component handling requests or publishing messages per a published interface. These are **relative roles per interaction**, not necessarily two fixed teams, two repositories, or two companies.

Example in an e-commerce system:

```text
checkout-service  -- GET /orders/{id} -->  order-service
    consumer                               provider

order-service     -- POST /payments ----> payment-service
    consumer                               provider
```

`order-service` is the provider in the first interaction yet the consumer in the second interaction. Therefore, you cannot permanently hand "all contract testing" to one team merely because that team owns many APIs.

An HTTP contract typically clarifies:

- **Request:** method, path, query, headers, and body the consumer actually sends.
- **Response:** HTTP status, headers, and data fields the consumer needs to read.
- **Matching rules:** exact match, type match, regular expressions, array structures, or other constraints.
- **Provider state:** conditions needed on the provider for the interaction to be tested deterministically, such as "order ORD-42 is in PAID status".

A contract describes **observable behavior at the communication point**. It does not delegate responsibility for testing all pricing logic, database correctness, security, or performance to the contract testing tool.

## 2. Running Scenario: Consumer Displaying a Paid Order

Suppose `checkout-service` needs to display a receipt for a paid order. It calls the `order-service` API:

```http
GET /orders/ORD-42 HTTP/1.1
Accept: application/json
```

Response that `checkout-service` depends on:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ORD-42",
  "status": "PAID",
  "totalAmount": 125000
}
```

In this scenario, both sides must share three understandings:

1. The consumer needs the `GET /orders/ORD-42` endpoint to work with the order ID prepared in the fixture.
2. The consumer needs `status` to be exact `PAID`; `totalAmount` is an integer it can display. Depending on requirements, the monetary amount can vary without breaking how data is read.
3. The provider can prepare the state "order ORD-42 is paid" to return the matching response during contract verification.

**The desired result is not two teams writing two different contracts**, but a clear set of expectations tested on both the consuming and providing sides. The consumer proves client code can handle the described interaction; the provider proves the real application satisfies relevant interactions.

## 3. What Is the Consumer Responsible For?

In the **consumer-driven contract testing** model commonly used with Pact, expectations originate from the consumer. It is responsible for accurately expressing its dependencies and producing evidence that client code works against the agreed responses.

### 3.1. Identify the Interactions Actually Used

The consumer selects the requests and responses truly important for its functionality. For instance, `checkout-service` needs to read a paid receipt, so it needs a contract for HTTP 200 with `id`, `status`, and `totalAmount`. If the application also handles nonexistent orders, it needs an appropriate HTTP 404 interaction.

The consumer should not try to list every endpoint of `order-service` just to turn the contract into a copy of the API documentation. Contract scope derives from **what the consumer actually needs and handles**.

### 3.2. Define Data Acceptance Rules with the Right Strictness

The consumer decides which parts must match exactly and which parts may vary:

| Component | Expectation of `checkout-service` | Why |
|---|---|---|
| Method and path | `GET /orders/ORD-42` in the test scenario | Client must call the right API |
| Response status | `200` | Receipt display branch requires a success response |
| `id` | `ORD-42` for this fixture state, or matching rule if using dynamic IDs | Must tie response to the requested order |
| `status` | Exact `PAID` | Screen specifically displays paid orders |
| `totalAmount` | Integer type | Client displays varying amounts |
| A new internal field | No rule needed if unused by client | Avoid needlessly locking the provider |

A JSON example lets the mock provider return a concrete response. Matching rules determine whether an actual response is accepted. Thus, the consumer must ensure **matchers are strong enough to protect data usage**, neither overly tight around sample values nor overly loose so dangerous changes slip through.

### 3.3. Write Consumer Tests Executed Against a Mock Provider or Stub

The consumer runs its real client code against the Pact mock server, or against stubs generated from contracts in Spring Cloud Contract. Tests must verify:

- The client constructs the right request: method, URL, headers, body.
- The client decodes the response according to the schema and sample data.
- Consumer functionality handles the response corresponding to the scenario.

A mock server can accept requests and return sample JSON even after the real provider has changed. Hence, consumer tests **prove how the consumer uses expectations**, not yet that the provider actually fulfills those expectations.

### 3.4. Maintain Tests and Contracts When the Consumer Changes

When the consumer starts using a new `discountAmount` field, switches endpoints, adds error states, or changes authentication, **the consumer must proactively update expectations and related tests**. Do not silently depend on a new field without adding detection for changes.

When an interaction is no longer used, the consumer must manage version lifecycles and the presence of older contracts in deployment environments. Do not delete a contract and assume every running consumer version has disappeared.

### 3.5. Publish Contracts Under Consumer Versions

In the Pact workflow, consumers publish Pact files to **Pact Broker** with a traceable version identifier, such as a commit or build version. Linking contracts to exact versions distinguishes new consumers under development from older consumers still running in live environments.

Consumers must ensure contracts are generated from the exact build intended for release and published consistently with branch, version, and environment per shared conventions. An ambiguous tag like "latest" cannot replace concrete versions when evaluating deployability.

## 4. What Is the Provider Responsible For?

The provider owns fulfilling the agreed behavior with **the deployable application**, along with appropriate test data and configuration. With Pact, the provider typically fetches relevant consumer contracts and runs **provider verification**.

### 4.1. Run Contracts Against the Real Provider in a Test Environment

The provider must run the real Spring application or an appropriate provider target, rather than testing only against a stub mocking the provider itself. Pact provider verification sends requests described in the contract to the provider and compares actual responses against consumer expectations.

If the provider renames `totalAmount` to `amount`, a proper contract test will fail when the consumer requires `totalAmount`. That is evidence that the new provider version does not satisfy published dependencies.

A provider may need to verify multiple contracts when serving multiple consumers. Passing for one consumer does not replace verifying the remaining relevant consumers.

### 4.2. Prepare Provider States and Isolate Data

The provider is responsible for establishing the business conditions required for each interaction, such as `"order ORD-42 is paid"`. It can use repositories, fixtures, or test-only internal APIs to prepare records.

States must be **stable, repeatable, and independent of random data**. The provider should:

1. Prepare the right records and state before verifying an interaction.
2. Isolate data across runs, interactions, and parallel jobs.
3. Clean up or restore data via an appropriate mechanism after tests.
4. Never assume a test-method transaction will automatically roll back changes from HTTP requests handled in another thread or process.
5. Keep state handlers as business-state setup steps, without exposing database table details to consumers.

The consumer **names the scenario** it needs; the provider **decides how to put the application into that scenario**. This is an important ownership boundary.

### 4.3. Publish Verification Results with Version Identity

The provider must publish verification results to Pact Broker with a **specific provider version**. Results from an old build cannot count as evidence for a new untested build.

When verification fails, the provider must investigate whether it is a contract-breaking change, missing state data, wrong environment config, or an outdated contract. The provider team should not simply loosen matchers to pass if doing so drops a real consumer need.

### 4.4. Maintain Deep Testing of the Provider Itself

Contract tests verify declared boundary behavior. The provider remains responsible for unit tests, application-layer tests, authentication/authorization, business-rule testing, data durability, and operational testing as needed.

For instance, a contract test can verify `totalAmount` is an integer. It does not necessarily verify that the amount is computed accurately from all line items, promotions, and taxes. The provider must test calculations separately; "green contract tests" do not automatically prove all business logic is correct.

## 5. Responsibility Split Across the Full Lifecycle

| Activity | Consumer | Provider | Shared coordination |
|---|---|---|---|
| Identify needed interactions | Points out what the client uses | Confirms API feasibility | Align versions and change approach |
| Choose requests and matchers | Describes actual requests sent, responses read | Advises on execution limits/cases | Clarify business requirements together |
| Write consumer-side tests | **Primary owner** | May assist with sample data | Agree on meaningful examples |
| Create Pact contracts | **Primary owner** | Reads and gives feedback on contracts | Review potentially breaking changes |
| Prepare provider states | Specifies needed state names/conditions | **Primary owner** | Keep state meanings stable |
| Run provider verification | Tracks relevant results | **Primary owner** | Resolve contract-mismatch failures together |
| Publish versions and results | Publishes consumer version/Pact | Publishes provider version/verification | Establish Broker and CI conventions |
| Deployment decisions | Checks consumer version | Checks provider version | Rely on compatibility evidence for the exact version pair |
| Internal business testing | Owns client-side business logic | Owns server-side business logic | Add end-to-end tests if integration risk demands |

"Primary owner" denotes who ensures the work happens, not the only party allowed to propose changes. In practice, both teams must discuss compatibility strictness, because matchers that are too loose or too tight affect both sides.

## 6. Pact JVM Example: How Does the Consumer Create a Contract?

The Java snippet below expresses an interaction for `checkout-service`. This is an illustration following the Pact JVM JUnit 5 pattern; `OrderApiClient` and `OrderDto` are assumed application classes, while imports, library dependencies, and configuration must be added for your version.

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "order-service")
class CheckoutOrderContractTest {

    @Pact(consumer = "checkout-service", provider = "order-service")
    RequestResponsePact paidOrder(PactDslWithProvider builder) {
        return builder
            .given("order ORD-42 is paid")
            .uponReceiving("fetch paid order ORD-42")
            .path("/orders/ORD-42")
            .method("GET")
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringValue("id", "ORD-42")
                .stringValue("status", "PAID")
                .integerType("totalAmount", 125000L))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "paidOrder")
    void checkoutReadsPaidOrder(MockServer mockServer) {
        OrderApiClient client = new OrderApiClient(mockServer.getUrl());
        OrderDto result = client.getOrder("ORD-42");

        assertEquals("ORD-42", result.id());
        assertEquals("PAID", result.status());
        assertEquals(125000L, result.totalAmount());
    }
}
```

In this example, **the consumer is responsible for** describing the request, the required state, and the response the client can process. `stringValue("status", "PAID")` requires an exact value; `integerType("totalAmount", 125000L)` requires an integer type, while `125000` is the example value the mock server returns for the test.

Distinguish two layers of confirmation:

- **Assertions in the consumer test:** client code works with sample response `125000` and reads the fields properly.
- **Matchers in the contract:** the provider can return another integer and still satisfy the `totalAmount` type requirement, if no extra constraint exists.

Because the mock server uses sample data, this test does not prove client code handles every valid value. Complementary consumer tests can use varied amounts, boundary values, or missing-data cases as needed.

If the real provider returns `"totalAmount": "125000"` as a string, contract verification can fail due to type mismatch. If the provider omits `totalAmount` entirely, the consumer loses required data and the contract catches it as well.

## 7. Pact JVM Example: How Does the Provider Verify the Contract?

On the `order-service` side, the provider team configures tests running the Spring Boot application and verifying published interactions. The snippet below illustrates the JUnit 5 structure; configuring Pact Broker URL, credentials, dependencies, and fixtures is the project's responsibility.

```java
@Provider("order-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderProviderContractTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderTestFixture fixture;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order ORD-42 is paid")
    void paidOrderExists() {
        fixture.ensurePaidOrder("ORD-42", 125000L);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

When provider verification runs, Pact fetches matching contracts, invokes `@State` to prepare data, sends HTTP requests to the running Spring app, and checks actual responses against declared matchers. `OrderTestFixture` is an illustrative utility built by the provider team, not a built-in Pact API.

**The provider is responsible for** enabling tests to run with deterministic states and ensuring the real application's responses satisfy the contract. The provider team does not need to rely on how the consumer implements its UI or internal serializer to prepare test data.

One limitation to understand: passing verification in a test environment proves compatibility for the tested version, configuration, and executed interactions. It does not replace real-environment integration testing, security, timeouts, routing, data migrations, or factors outside the contract.

## 8. Verifying Multiple Consumers: Provider Responsibility Does Not Stop at One Contract

Suppose `order-service` serves two consumers:

- `checkout-service` needs `id`, `status`, and `totalAmount`.
- `analytics-service` needs `id`, `status`, and `createdAt` in an agreed timestamp format.

If the provider changes `createdAt` from an ISO-8601 string to a Unix timestamp number, `checkout-service` tests may still pass because it does not depend on that field. **`analytics-service`'s contract is where that risk must be expressed and caught.**

Therefore, the provider must know **which consumer versions can still encounter the provider version about to be deployed**. The set of relevant contracts should be selected via version, branch, environment, and deployment tracking in the Broker, rather than arbitrarily verifying one "latest" Pact file and concluding all consumers are safe.

This also explains why consumers must publish contracts with versions: without knowing which consumer versions are running, the provider struggles to make well-founded decisions when changing the API.

## 9. Spring Cloud Contract: Responsibility Split May Differ While Principles Stay the Same

With **Spring Cloud Contract (SCC)**, teams often store contracts near the provider and use the DSL to **generate provider tests** and **generate stubs** for consumers. Contract organization may be provider-driven or contributed by both sides, not necessarily identical to Pact's consumer-driven flow.

Example SCC contract in Groovy DSL for the agreed endpoint:

```groovy
Contract.make {
    request {
        method GET()
        urlPath('/orders/ORD-42')
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: 'ORD-42',
            status: 'PAID',
            totalAmount: 125000
        )
    }
}
```

This condensed example uses concrete response values. When the consumer does not require `totalAmount` to equal exact `125000`, the team should consider an appropriate matcher matching the SCC version and syntax in use; otherwise, generated tests may become overly strict.

In an SCC workflow, responsibilities are usually understood as follows:

| Task | Consumer side | Provider side |
|---|---|---|
| State interaction needs | Presents requests/responses and needed fields | Evaluates API feasibility, agrees on API |
| Write or review DSL | Reviews contracts satisfying the client | Usually manages contracts in provider repo; may accept consumer contributions |
| Create stubs | Pulls exact stub/version to test client | Generates and publishes stubs from contracts |
| Generate and run verification | Tracks compatibility evidence | Runs generated tests against provider app |
| Release changes | Upgrades stub version on schedule | Maintains contracts and provider tests across changes |

**Consumer tests running against stubs** prove the client works with the simulation. **Generated provider tests passing** verify the real application against the contract. A published stub whose corresponding provider tests have not passed provides incomplete compatibility evidence.

In SCC, ownership of contract files may reside with the provider, yet ownership of **usage needs** still belongs to the consumer. Both teams must agree on changes, especially when the provider wants to remove fields or alter request structure.

## 10. When a Contract Changes: Who Must Act?

Consider three scenarios at `GET /orders/ORD-42`.

### Scenario A: Provider Wants to Rename `totalAmount` to `amount`

Before the change, the consumer reads:

```java
long amount = response.totalAmount();
```

If the provider deploys the field rename immediately, existing consumer contract tests will fail. A safe coordination path is usually:

1. Provider announces the change and identifies consumers using `totalAmount`.
2. If appropriate, provider temporarily returns **both** `totalAmount` and `amount` to preserve compatibility.
3. Consumer updates client code and contracts, and publishes a new consumer version.
4. Provider verifies relevant contracts and both sides check deployability of running/upcoming versions.
5. Retire `totalAmount` only after no consumer versions needing the old field remain in the relevant deployment scope.

The provider **proposes the change**, the consumer **confirms its needs**, and both **rely on versioned verification results** rather than promises that the API "will probably still work".

### Scenario B: Consumer Begins Needing `discountAmount`

The consumer states why it uses the new field, its data type, and whether absence is tolerated. After both sides agree, the consumer updates tests/contracts; the provider adds the field and runs verification. If the new consumer deploys before the provider supports a required field, the UI can break.

When there is no natural compatible upgrade path, both sides must agree on deployment ordering or use a temporary compatibility mechanism; contract tests help expose that gap before release.

### Scenario C: Provider Changes Pricing Logic While Keeping Response Schema Identical

A contract checking only that `totalAmount` is an integer will **not** catch the provider miscalculating the total. The provider team must have unit and business tests for calculations. If the consumer truly depends on a value rule, both sides should consider expressing that rule in contract tests or adding corresponding business-integration tests.

This example shows why **splitting responsibilities by test layer** matters more than cramming every check into one contract.

## 11. CI/CD Workflow and Deployment Decisions

A typical Pact flow:

```mermaid
flowchart TD
    A["Consumer code + contract test"] --> B["Run consumer test"]
    B --> C["Publish Pact with consumer version"]
    C --> D["Pact Broker"]
    E["Provider build"] --> F["Provider verification"]
    D --> F
    F --> G["Publish verification with provider version"]
    G --> D
    D --> H["Check version pair planned for deploy"]
    H --> I{"Compatibility evidence present?"}
    I -->|Yes| J["Allow proceeding to release step"]
    I -->|No or missing| K["Investigate / update / re-verify"]
```

**In the consumer pipeline:** run Pact-generating tests, verify client code against the mock provider, and publish contracts tagged with the exact consumer version.

**In the provider pipeline:** start the test application, prepare provider states, fetch relevant contracts, run provider verification, and publish results tagged with the exact provider version.

**At the release step:** tools like Pact Broker can support `can-i-deploy`, cross-referencing versions planned for an environment with corresponding verification results. An "unverified" status must never be interpreted as "compatible". Checks are trustworthy only when versions, environments, deployment status, and verification data are accurately managed.

In SCC, provider pipelines typically run contract-generated tests and publish versioned stubs; consumer pipelines pick the right stub version and run client tests. Both sides must keep clear traceability between stubs, contracts, and verified provider versions.

## 12. When a Test Fails, Who Investigates?

A contract test failure does not automatically assign "blame" to one team. Distinguish where the failure occurs from its root cause.

| Symptom | First investigation step | Primary coordinators |
|---|---|---|
| Consumer test fails to send right method/path | Inspect HTTP client code and request expectations | Consumer |
| Consumer test fails to decode sample response | Inspect DTO, deserializer, and contract example | Consumer |
| Provider verification gets 404 instead of 200 | Inspect routes, provider state, fixture data, and version | Provider; confer with consumer if expectation is wrong |
| Provider verification misses a required field | Compare application response with matching rules | Provider and consumer |
| A provider state passes intermittently | Inspect shared data, transactions, cleanup | Provider |
| Two sides disagree on enum/matcher rules | Review consumer needs and committed provider API | Both |
| Broker lacks evidence for version pair | Check publish versions, selectors, verification, and CI | Both plus pipeline owners |
| Stub passes yet production breaks | Check provider verification, live versions, and uncontracted integration factors | Both; infrastructure team where relevant |

For instance, a `404` during provider verification could stem from the provider dropping an endpoint, or from the fixture failing to seed `ORD-42`. The provider team owns fixing the state, while the consumer still confirms the described scenario reflects real needs.

When fixing failures, prioritize **restoring compatible behavior or purposefully updating the agreement**. Do not delete assertions, drop matchers, or re-tag old build verifications just to turn the pipeline green while stripping consumer protection.

## 13. Which Tests Should Not Be Delegated to Contracts?

Contract testing is one layer in a testing strategy, not a replacement for every test type.

| Question | Typical owner | Appropriate test type |
|---|---|---|
| Does the consumer call and handle the API as expected? | Consumer | Consumer contract tests; client unit tests |
| Does the provider deliver the committed interface? | Provider | Provider verification |
| Are discounts and taxes calculated accurately? | Provider | Unit/business/component tests |
| Does the consumer display currency and status properly in the UI? | Consumer | Unit/UI/component tests |
| Is the user authorized to view this order? | Provider and relevant security team | Security/integration tests; partial contract if auth headers/access rules are an integration dependency |
| Does the API meet latency and load targets? | Provider and operations team | Performance/load tests |
| Does the full multi-service checkout flow work? | Teams along the flow | Selective end-to-end tests |
| Do two deployed versions have compatibility evidence? | Both consumer and provider | Pact Broker/CI, version verification |

A contract can include auth header requirements if that is an interface the consumer must send, yet the presence of a header does not prove the entire authorization scheme is secure. Similarly, returning `200` with valid JSON does not prove amounts were computed accurately.

## 14. Scenario Exercise: Assigning Responsibilities Clearly

Given three planned changes in `order-service`:

1. Rename `status = PAID` to `status = COMPLETED`.
2. Add optional field `paymentMethod` to the response.
3. Move endpoint `/orders/{id}` to `/v2/orders/{id}` and delete the old path.

Assume `checkout-service` only understands `PAID`, ignores unknown JSON fields, and still calls the old path.

**Analysis:**

- **Change 1:** Risk of breaking change. The provider should not switch immediately while consumers still depend on `PAID`; the consumer must update handling for the new status and contracts if both sides agree to migrate.
- **Change 2:** Usually compatible assuming the client truly ignores unknown fields. The provider can add it; the consumer does not need to change contracts if unused, though both sides must still check real deserializer and schema policies.
- **Change 3:** Breaking change for consumers still calling the old path. The provider should keep the old endpoint during a transition period or coordinate a rollout plan; the consumer updates request tests/contracts when migrating to the new path.

**Who does what?** The consumer describes and tests the client version it uses. The provider verifies compliance with relevant contracts and preserves needed compatibility. Both sides check version combinations before retiring old support.

### Self-Check Questions

1. If Pact consumer tests pass yet provider verification has not run, is provider compatibility confirmed? **No**. Evidence exists only for the consumer and simulated interaction.
2. If provider verification passes for `checkout-service` yet fails for `analytics-service`, can the provider claim all consumers are safe? **No**. Every relevant consumer version must be considered.
3. Who is responsible for creating record `ORD-42` prior to verification? **Provider**. The consumer is responsible for describing the needed scenario.
4. Who decides whether a field is required in a consumer-driven contract? **The consumer states the dependency**, both sides agree on supported behavior; the provider verifies implementation.
5. When changing a matcher from exact to any string, can that be treated as merely editing sample data? **No**. It alters the set of accepted responses and can mask breaking changes.

## 15. Responsibility Checklist Before Putting Tests into CI

### Consumer

- [ ] Clearly identified each interaction used by consumer code, including meaningful error cases.
- [ ] Described method, path, headers, request body, response, and matchers based on real dependencies.
- [ ] Executed client code against mocks/stubs, checking requests and response-handling behavior.
- [ ] Used valid sample data; avoided treating every sample value as an exact requirement.
- [ ] Published contracts under exact consumer versions, with branches/environments where applicable.
- [ ] Coordinated when changing fields, endpoints, statuses, or compatibility assumptions.

### Provider

- [ ] Executed provider verification against the real app in a test environment.
- [ ] Prepared and isolated provider states per interaction; cleaned up data appropriately.
- [ ] Verified contracts and consumer versions relevant to the provider build planned for deployment.
- [ ] Published verification under the exact provider version; avoided reusing old build results for new builds.
- [ ] Maintained business, security, data, and operational tests within provider scope.
- [ ] Investigated root causes on failure rather than loosening matchers just to turn tests green.

### Both Sides

- [ ] Agreed on change rules, backward compatibility, and retirement timing for old versions.
- [ ] Established contract review workflows, diff checks, and version traceability.
- [ ] Added pre-deployment compatibility evidence checks along with handling for missing verifications.
- [ ] Assigned coordination contacts when tests fail and clarified when complementary non-contract tests are needed.

**Conclusion:** The consumer is responsible for clarifying **how it uses the interface** and testing client code against those expectations; the provider is responsible for proving **the providing application actually fulfills expectations** and preparing verification preconditions. Pact and Spring Cloud Contract may differ in where contract files are managed and how stubs are generated, yet the evidence boundary remains identical: **consumer tests verify usage, provider verification verifies delivery, and version management plus CI/CD join both results into a basis for deployment decisions**.
