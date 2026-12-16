# Choosing a Strategy for Internal APIs, Public APIs, and Third-Party APIs

Not every API has the same ownership model, collaboration capability, or level of change control. Therefore, a contract testing strategy suited to two microservices built by the same organization may not fit a public API serving thousands of customers or an API operated by an external vendor.

In this module, contract testing focuses on automating agreements at communication boundaries using Java/Spring, particularly with Pact, Pact Broker, and Spring Cloud Contract. When choosing an approach, clearly establish who owns the provider, who owns the consumer, whose application tests can run against, and who holds authority to change contracts.

The three API categories in this lesson are defined as:

- **Internal API:** both consumer and provider belong to the same organization, typically able to collaborate directly on source code, release schedules, and pipelines.
- **Public API:** your organization owns the provider and offers the API to customers, partners, or external developers. You control API releases, but typically do not control consumer code.
- **Third-party API:** another organization owns the provider; your application is the consumer and depends on their API or service.

Public APIs and third-party APIs are easily confused because both involve an external party. The decisive factor shaping strategy is provider ownership: with a public API, you operate the provider; with a third-party API, you consume a provider operated by someone else.

## 1. Factors that determine the strategy

Before picking tools, answer questions about control and risk:

| Factor | Question to answer | Impact on strategy |
|---|---|---|
| Provider ownership | Can your team modify and deploy the provider? | If yes, provider verification can run on the real app. If no, focus on consumer-side testing and dependency control. |
| Consumer visibility | Which consumers do you know and can you contact? | A known consumer list supports consumer-driven contracts; public APIs may have anonymous or unregistered consumers. |
| Coordination ability | Can both sides co-edit contracts, tests, and release schedules? | Tight coordination enables Pact Broker and deployment gates; limited coordination requires stable published contracts and clear compatibility policies. |
| Change frequency | Does the API change frequently or follow long-lived versions? | Rapid changes need fast automated CI feedback; long-lived stable APIs still need release compatibility checks. |
| Criticality | Which transactions, data, or experiences are impacted by integration bugs? | Critical flows require more representative interactions, isolated test data, and stricter release gates. |
| Testability | Are test environments, sandboxes, stubs, or deterministic state data available? | Test conditions determine whether the provider can be verified directly or requires fixtures and adapter-level checks. |
| Observability | Do logs, metrics, traces, and provider change notices exist? | Good observability helps detect drift between contracts and actual post-deployment behavior. |

A useful principle is investing testing effort proportional to risk and control. Do not put the entire system into Pact just because a service exposes an HTTP API. Conversely, a third-party payment or identity integration may require thorough testing even when you do not control the provider.

## 2. Internal APIs: contract testing between collaborating teams

With internal APIs, both consumer and provider usually live within the same organization. Teams can communicate directly, access repositories, share versioning conventions, and integrate test results into CI/CD. This is an ideal environment for consumer-driven contract testing or provider-driven contract testing.

### 2.1. When should you use Pact?

Pact fits well when multiple independent consumers depend on one provider and each consumer uses only part of the API. Consumers describe the interactions they actually need; the provider verifies published contracts. This is especially useful when:

- Consumers and providers have separate owning teams or release schedules.
- One provider serves multiple consumers with differing needs.
- Provider changes might break consumers the provider team is not fully aware of.
- The organization wants to check deployability per version based on verified compatibility state.

For example, Order Service calls Inventory Service to reserve stock, while Shipping Service calls Inventory Service to check warehouse allocation capacity. Order Service needs a reservation ID and hold status; Shipping Service only needs allocatable quantity. Each consumer can publish a Pact containing only the interactions it uses. Inventory Service verifies both contracts against its Spring application.

A suitable implementation flow is:

1. Consumer CI runs Pact tests through the real HTTP client or adapter, then publishes contracts to Pact Broker with a traceable consumer version.
2. Provider CI fetches applicable contracts, sets up isolated provider states, and verifies against the current build's Inventory Service application.
3. Provider publishes verification results to the Broker with the provider version.
4. Before deployment, the pipeline uses `can-i-deploy` to check the candidate version combination against the target environment.

The Broker provides contract, version, and verification data. CI remains responsible for running tests, building the application, publishing results, and blocking deployment when compatibility policies fail.

### 2.2. When should you use Spring Cloud Contract?

Spring Cloud Contract (SCC) fits Spring-centric organizations wanting the provider to manage contracts in its repository and generate both provider tests and consumer stubs. This is useful when:

- The provider is the clear owner of the API and contracts.
- Multiple consumers need consistent stubs for testing without starting the real provider.
- Teams want contracts colocated with provider source code, reviewed in the same pull requests, and published as versioned stub artifacts.
- Existing Maven/Gradle build workflows and artifact repositories already support stub sharing.

For example, Pricing Service declares contracts for `GET /api/prices/{sku}`. Spring Cloud Contract Verifier generates tests running against Pricing Service; the build also produces a stub artifact. Order Service fetches the exact stub version via Stub Runner to verify how its client reads prices and handles errors.

With SCC, teams must agree on stub versioning and compatibility policies. Consumers must pin the artifact version corresponding to the provider they intend to integrate with. When the provider changes a contract, consumers must update stubs and re-verify clients before release.

### 2.3. Choosing between Pact, SCC, and integration testing

| Internal API condition | Appropriate strategy |
|---|---|
| Multiple independent consumers; provider needs to know exactly who remains compatible | Prefer consumer-driven Pact and Pact Broker |
| Provider owns contracts; multiple consumers need shared stubs; unified Spring ecosystem | Prefer Spring Cloud Contract |
| One team owns both sides, deploys in lockstep, and has few interactions | Lightweight contract tests or integration tests against real provider; add Broker/stub artifacts only when clearly valuable |
| Multiple consumer types or protocols | Choose tools per boundary; keep one source of truth per contract |

Do not maintain Pact and SCC in parallel for the same interaction merely to add an extra test layer. Two independent contract sources can drift and create a false sense of security. If there is a reason to use both, designate which tool is the canonical contract source and how the other is synchronized.

## 3. Public APIs: the provider must protect commitments to external consumers

When your organization provides a public API, you control servers, release processes, and API documentation. However, you often do not know all applications consuming the API, nor can you require every customer to publish Pacts or participate in your pipelines. Therefore, strategy must center on provider-published contracts, backward compatibility, and transparent change policies.

### 3.1. Use public schemas as foundational contracts

For HTTP APIs, OpenAPI is a common format for describing endpoints, methods, parameters, headers, request/response schemas, status codes, and security mechanisms. For event-driven APIs, AsyncAPI can describe channels, messages, and payloads. These specs help customers integrate and allow pipelines to validate API conformance.

However, a valid schema does not prove runtime behavior meets consumer needs. For instance, OpenAPI can specify that `GET /v1/accounts/{id}` returns a `status` field, yet does not by itself prove a suspended account always returns the right business status or expected auth errors. Therefore, combine:

- Validating OpenAPI/AsyncAPI specs and detecting schema changes.
- Contract testing against actual requests/responses of the Spring application.
- Testing critical behavioral rules such as status codes, authorization, pagination, and error handling.
- Compatibility testing of SDKs or sample clients published by your organization.

For example, Account Service's public API may have a contract for reading an account:

```yaml
paths:
  /v1/accounts/{accountId}:
    get:
      operationId: getAccount
      parameters:
        - name: accountId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Account found
          content:
            application/json:
              schema:
                type: object
                required: [id, status]
                properties:
                  id:
                    type: string
                  status:
                    type: string
                    enum: [ACTIVE, SUSPENDED]
        "404":
          description: Account not found
```

This specification is the published contract for consumers. In CI, the team can validate the OpenAPI file, generate test clients, or use tools to check actual responses against the schema. Important interactions should still be tested against a running Spring application to catch discrepancies between documentation and implementation.

### 3.2. Use Spring Cloud Contract to enforce provider behavior

For public APIs, the provider is usually the side able to manage contracts and deployments. Spring Cloud Contract can generate tests from provider-owned contracts. Example Groovy contract for the account lookup API:

```groovy
Contract.make {
    description "Return an active account"

    request {
        method GET()
        urlPath("/v1/accounts/acc-100")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: "acc-100",
            status: "ACTIVE"
        )
    }
}
```

Verifier generates tests confirming the Spring application returns responses matching the contract. For dynamic fields, use data-type or format matchers; do not hardcode runtime-generated timestamps, tokens, or IDs if consumers do not require a specific value.

Provider contract tests should cover both success cases and errors meaningful to consumers, such as missing resources, invalid requests, or unauthorized access. Set up deterministic test data and avoid real customer data.

### 3.3. Selectively apply Pact for known partners

Some public APIs have strategic partners or enterprise customers willing to collaborate on contract testing. When both sides agree to share Pacts and verification results, Pact Broker or an equivalent contract-exchange workflow can verify critical interactions.

However, do not assume every public consumer can publish Pacts. Anonymous clients, legacy apps, or partners outside integration programs will not appear in the Broker. Hence, Pact adds evidence for known consumers; it does not replace the responsibility of maintaining a compatible public API.

### 3.4. Versioning and deprecation management

Public APIs usually need explicit change policies because consumers have independent release cycles. Define:

- Which changes count as compatible, such as adding new endpoints or adding optional response fields if clients tolerate unknown fields.
- Which changes can break integrations, such as removing required fields, changing data types, changing enum semantics, or changing authentication.
- How new versions are released, maintenance windows for old versions, and end-of-support dates.
- How deprecation is announced, migration guides are provided, and usage of older versions is tracked.

Adding response fields is not always safe: some clients deserialize strictly and reject unknown properties. Renaming fields or shifting field semantics can break consumers even when schemas remain syntactically valid. Consider how real clients parse data, test SDKs, and gather partner feedback.

Before removing an endpoint or field, allow a sufficient transition window, migration documentation, and usage metrics showing which consumers still call the old version. If partners participate in Pact, use Broker results as supplemental evidence of verified version combinations.

## 4. Third-party APIs: controlling the integration you own

For third-party APIs, your application is the consumer and the external vendor is the provider. You typically cannot edit server code, run provider verification in the vendor's pipeline, or require them to publish results to your Pact Broker. Vendors may provide OpenAPI docs, sandboxes, SDKs, fixtures, or test environments, with varying levels of support.

The right strategy is strictly testing the adapter/client you own, controlling expectations based on trustworthy docs and test data, and preparing to detect vendor changes.

### 4.1. Place an adapter at the integration boundary

Do not let every business component call a vendor's SDK or HTTP API directly. Isolate the integration behind an application adapter/gateway. The adapter is responsible for:

- Constructing requests with the right method, URL, headers, and payload per vendor docs.
- Mapping vendor responses into a stable internal model.
- Standardizing timeouts, retries, rate limits, and recoverable errors.
- Managing authentication, masking sensitive data, and controlled logging.
- Shielding remaining business logic from vendor changes.

For example, Payment Service uses `AcquirerClient` to call the payment gateway. Business classes only know `PaymentGateway` and the internal `PaymentResult`. When the vendor renames a field or error structure, the team updates the adapter and tests at one centralized boundary.

### 4.2. Consumer-side contract testing for requests and responses

For third-party APIs, use a Pact mock server or HTTP stubs like WireMock/MockWebServer to test how your client interacts with a simulated provider. Tests should verify:

- Requests hit the right endpoint, method, query, headers, and body.
- Tokens or credentials are passed as required by the vendor without leaking into logs.
- The adapter reads valid success responses and handles known error codes properly.
- Timeouts, rate limits, error responses, or malformed payloads translate into controlled internal outcomes.
- Retries apply only to safe operations and errors; never automatically resend operations that can create duplicate transactions without idempotency keys or safeguards.

The example below illustrates testing an adapter with MockWebServer. It checks the request sent by your app and how the adapter handles a sample response:

```java
class AcquirerClientTest {

    private MockWebServer server;
    private AcquirerClient client;

    @BeforeEach
    void setUp() throws IOException {
        server = new MockWebServer();
        server.start();
        client = new AcquirerClient(server.url("/").toString(), "test-token");
    }

    @AfterEach
    void tearDown() throws IOException {
        server.shutdown();
    }

    @Test
    void sends_authorized_payment_request_and_maps_response() throws Exception {
        server.enqueue(new MockResponse()
            .setResponseCode(201)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                {
                  "transaction_ref": "tx-9001",
                  "state": "approved"
                }
                """));

        PaymentResult result = client.charge("order-42", 12500);

        RecordedRequest request = server.takeRequest();
        assertEquals("POST", request.getMethod());
        assertEquals("/v2/charges", request.getPath());
        assertEquals("Bearer test-token", request.getHeader("Authorization"));
        assertEquals("tx-9001", result.reference());
        assertEquals(PaymentStatus.APPROVED, result.status());
    }
}
```

This is a consumer-side test for your adapter. It proves the client builds requests and handles sample responses according to expectations encoded in the test. It **does not** prove the vendor's real server fulfills the contract. Only the vendor or a vendor-controlled test environment can provide corresponding provider verification evidence.

If the vendor publishes OpenAPI, validate request/response fixtures against that schema. If a sandbox exists, run additional safe smoke tests using test accounts and data with no financial or real business impact. Never call side-effecting production endpoints just to verify contracts on every build.

### 4.3. Managing fixtures and recorded data

When vendor docs are incomplete, teams can record responses from a sandbox or controlled test sessions, then save sanitized fixtures. Fixtures should be named by scenario, for example:

- `charge-approved.json`: transaction approved.
- `charge-declined.json`: transaction declined by business rules.
- `rate-limited.json`: vendor returns rate limit response.
- `invalid-request.json`: vendor rejects invalid payload.

Never commit access tokens, card numbers, personal info, addresses, or real customer data into repositories. Replace them with dummy values, inspect fixture history before committing, and restrict access to test logs.

Fixtures must reflect official vendor docs or observed behavior and record source, capture date, API version, and corresponding scenario. An old fixture does not become an official contract on its own; if the vendor changes while fixtures stay stale, tests keep passing while the real integration is broken.

### 4.4. Detecting drift and vendor changes

Because you do not control the provider, add mechanisms to spot changes:

- Monitor vendor changelogs, deprecation notices, SDK releases, and API specs.
- Run scheduled smoke tests against the sandbox when provided by the vendor.
- Track error rates, timeouts, unexpected response codes, and payload parsing errors in production.
- Log correlation IDs and operation names while masking tokens and sensitive data.
- Maintain circuit breakers, fallback handling, or transaction queuing when the vendor experiences outages.

Consumer-side contract tests reduce bugs caused by your client sending malformed requests or misreading responses. Smoke tests, monitoring, and vendor notices detect drift in the external system. These two groups of evidence complement each other.

## 5. Strategy selection matrix

The table summarizes how to start based on ownership and collaboration capability:

| API type | Who owns the provider? | Foundational contract | Priority tests | Sharing / coordination |
|---|---|---|---|---|
| Internal | Your organization | Pact contract or SCC contract | Consumer tests and provider verification on real app | Pact Broker with version/branch/env; or stub artifacts via Maven repo |
| Public | Your organization | Published and versioned OpenAPI/AsyncAPI | Provider contract tests, schema/conformance tests, SDK and backward-compatibility tests | Public docs and changelog; Pact with known partners if mutually agreed |
| Third-party | External vendor | Vendor specs, documentation, or API commitments | Consumer-side adapter tests, fixture/schema validation, sandbox smoke tests, and monitoring | Track changelogs/vendor portals; manage fixtures and internal dependency versions |

Use the short decision tree below to select an implementation direction:

```mermaid
flowchart TD
    A[Classify API and determine provider ownership] --> B{Do you control the provider?}
    B -->|Yes| C{Are there multiple independent consumer teams?}
    C -->|Yes| D[Consumer-driven Pact and Broker]
    C -->|No or provider owns contract| E[Spring Cloud Contract or integrated contract tests]
    D --> F[Provider verification and CI/CD compatibility gates]
    E --> F
    B -->|No| G[Third-party API]
    G --> H[Adapter + consumer-side contract tests]
    H --> I{Official sandbox or schema available?}
    I -->|Yes| J[Schema validation and safe smoke tests]
    I -->|No| K[Provenance-tracked fixtures and drift monitoring]
    J --> L[Monitoring and change response workflow]
    K --> L
```

One system may contain all three API types. For instance, Order Service consumes an internal API from Inventory Service, exposes a public API for partners, and calls a third-party payment gateway. Choose strategies per boundary; there is no need to force the entire system into a single tool or release workflow.

## 6. Organizing test data and environments

A contract strategy is reliable only when data states and test environments are controlled. This is especially important for stateful interactions like inventory, accounts, orders, and payments.

For internal and public APIs that you own:

- Use provider states or fixtures to prepare data before each interaction.
- Use dedicated test databases/schemas or transaction rollback where appropriate.
- Assign dedicated test IDs, make state handlers idempotent, and clean up after tests.
- Do not depend on test execution order or data created by another pipeline.
- Keep test environment configs separate from production; never embed real secrets in contract artifacts.

For third-party APIs:

- Use vendor-provided sandboxes and dedicated credentials when available.
- Separate side-effect-free tests from smoke tests hitting external services.
- Never rerun transaction-creating calls without safe idempotency mechanisms.
- Mask credentials and sensitive data in fixtures, logs, traces, and CI reports.
- Respect rate limits so pipelines do not disrupt sandboxes or test accounts.

Avoid sharing one mutable dataset across parallel tests. If two interactions update the same account or SKU simultaneously, results may depend on execution order. Create isolated per-test data or reset state to a deterministic fixture.

## 7. Connecting strategy to CI/CD

Pipelines should reflect the degree of control over each API category.

### Internal APIs

In the consumer pipeline, run contract tests, publish Pacts or pull pinned SCC stub versions, and tie artifacts to commits/builds. In the provider pipeline, run provider verification or SCC-generated tests against the built application. Before deployment, check supported version combinations. Upon successful deployment, record the deployed version in the corresponding environment so subsequent checks evaluate against actual state.

### Public APIs

In the provider pipeline, validate OpenAPI/AsyncAPI specs, detect breaking changes, run contract/conformance tests on the Spring application, and test SDKs or sample clients. Pull requests changing APIs must state consumer impact, versioning plans, and deprecation windows if applicable. For partners participating in Pact, run additional verification for shared contracts.

### Third-party APIs

On every build, run unit tests and consumer-side adapter tests with mock servers/fixtures to verify request and response mapping. Run sandbox smoke tests only in dedicated pipelines or schedules with proper credentials, rate caps, and no harmful side effects. Monitor vendor changelogs and production metrics to catch changes beyond automated test scope.

Never treat a green consumer-side test as proof that the entire third-party integration works. That test only proves the adapter aligns with encoded expectations. Add sandbox checks, monitoring, and incident procedures to evaluate the real provider.

## 8. Common strategy selection mistakes

**Using Pact for every API without considering ownership.** Pact can describe consumer expectations, but if a third-party provider does not participate in verification, publishing a contract will not make the vendor automatically test their server. Use Pact's mock server to test your client and accurately state the boundaries of your evidence.

**Assuming OpenAPI replaces all contract tests.** Schemas describe structure and part of the protocol. They do not automatically test business rules, access controls, data state, or error behaviors. Run tests against the real application.

**Making public APIs depend entirely on consumer-driven contracts.** You may not know every consumer or receive Pacts from them. The provider must maintain schemas, compatibility policies, and an independent test suite.

**Sharing contracts across internal services with no owner.** Every contract needs someone accountable for reviewing and updating it. Otherwise, changes break tests with no clarity on which team decides the fix.

**Testing third-party APIs with provenance-free fixtures.** Assumed responses may differ from the real vendor. Fixtures should come from official docs or sanitized sandbox captures, annotated with version and capture date.

**Calling production APIs on every build.** This can create real transactions, consume quota, leak data, or tie pipeline stability to network availability. Use mocks/stubs for frequent testing and limit smoke tests to safe environments.

**Lacking a policy when contracts change.** Failing tests are only a signal. Teams must define who assesses changes, when consumers update, how deprecation works, and what gates allow release.

## 9. Decision and rollout workflow

When taking on a new integration requirement or re-evaluating an existing API, follow this sequence:

1. **Map the communication boundary.** Record calling service, receiving service, protocol, operations, and data flowing across.
2. **Confirm ownership.** Identify which team owns the provider, who can modify the server, and who controls versioning.
3. **Assess consumers.** List known consumers, criticality, and testing participation capability. For public APIs, note that unknown consumers may exist.
4. **Select contract source.** Use Pact when capturing individual consumer expectations; SCC when the provider manages contracts and publishes stubs; OpenAPI/AsyncAPI as public specs; for third-party APIs, rely on vendor docs plus adapter contract tests.
5. **Determine obtainable evidence.** Decide which tests run on the client, which on the provider, whether a sandbox exists, and what can only be monitored post-deploy.
6. **Isolate state.** Prepare provider states, fixtures, databases, and credentials suited to the API type.
7. **Wire into pipelines.** Run tests at appropriate stages, attach contracts/stubs/verifications to versions, and set release gates proportional to risk.
8. **Govern changes.** Specify contract owners, breaking-change review processes, transition windows, and drift detection.

For example, when Order Service integrates with a new payment provider, the team can define a `PaymentGateway` interface and `AcquirerClient` adapter; use MockWebServer to test requests/responses; validate fixtures against vendor docs; run sandbox smoke tests for test transactions; and monitor error rates and API changes post-deployment. If Payment Service later calls an internal Fraud Service owned by another team, that boundary can use Pact so both teams verify independently before deploying.

## 10. Selection checklist

Before finalizing the strategy for an API, confirm:

- [ ] Internal APIs, self-provided public APIs, and external third-party APIs are clearly distinguished.
- [ ] Consumer, provider, and owners for each side are identified.
- [ ] Whether provider verification can be executed or only consumer-side testing is feasible is known.
- [ ] Appropriate contract source is selected: Pact, Spring Cloud Contract, OpenAPI/AsyncAPI, or vendor docs.
- [ ] Interactions and data fields the consumer actually depends on are identified.
- [ ] Isolated data, provider states, fixtures, or suitable sandboxes are prepared.
- [ ] Contracts, stubs, and verification results are tied to traceable versions.
- [ ] Mechanisms to detect breaking changes, deprecation, and drift are defined.
- [ ] Credentials and customer data are protected, avoiding unsafe side effects in CI.
- [ ] Limits of test evidence and post-deployment monitoring mechanisms are explicitly stated.

A sound strategy starts from ownership and collaboration capability between both sides. For internal APIs, both consumer and provider can be verified, using a Broker or stub artifacts to coordinate releases. For public APIs, providers publish schemas, enforce compatibility, and support consumer upgrades. For third-party APIs, teams focus on controlling adapters, testing requests/responses against available evidence, and detecting vendor changes. Combining these testing layers properly reduces integration failures while honestly reflecting what the organization controls.
