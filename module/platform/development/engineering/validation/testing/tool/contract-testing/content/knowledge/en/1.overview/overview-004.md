# Contracts, Interactions, and Verification Evidence

In a multi-service Java/Spring system, an API may still run normally while integration between two services has already broken. For example, `checkout-service` requests an order and expects the `status` field as a string, while `orders-api` changes that field into a nested structure. Each service may pass its own unit tests, yet the call flow between them still fails.

Contract testing checks this exact agreement at the integration boundary: what request the consumer sends, how the provider must respond, and what evidence shows that the current provider version still satisfies the interactions consumers use. With Java/Spring, Pact, Pact Broker, and Spring Cloud Contract provide ways to construct, verify, and distribute this evidence.

## 1. What does a contract test describe?

In an interaction, the **consumer** is the component calling the service; the **provider** is the component supplying the API or message. These are boundary-specific roles, not fixed labels for an entire application: a service can be a consumer of another service while simultaneously acting as a provider to a third service.

For HTTP, an interaction usually describes two parts:

- Request: method, path, query parameters, headers, and body sent by the consumer.
- Response: status code, headers, and body needed by the consumer to process the result.

For asynchronous integration, a contract can describe channel names or message types, metadata, payloads, and structures the receiver needs to understand. Whether using HTTP or a message broker, a contract focuses on data observable across the integration boundary. It should not bind the consumer to Java class names, database tables, or the provider's internal implementation details.

For example, `checkout-service` only needs to know that `GET /orders/42` returns HTTP 200 with JSON containing `id` and `status`. The consumer does not need to know whether the provider retrieves the order from PostgreSQL, a cache, or another service.

A useful contract answers three questions:

1. **Which interaction is being used?** For example: fetching an order by ID, creating an order, or handling a nonexistent order.
2. **Which parts of the request and response matter to the consumer?** For example: the consumer depends on `status` and `id`, but does not use the `internalNote` field.
3. **Which rules are used to match data?** One value may require an exact match; another value may only need the right type or format.

Contracts do not replace unit tests, integration tests, or end-to-end tests. Unit tests check logic inside a component. Contract tests focus on compatibility at a specific boundary. End-to-end tests verify a broader flow across multiple components and usually require a more complex environment. Combining these test layers helps pinpoint failures at the right scope.

## 2. Consumer-provider interaction and verification lifecycle

A typical consumer-driven contract testing workflow proceeds as follows:

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant P as Provider CI
    participant E as Deployment Environment
    C->>C: Run tests against mock provider
    C->>B: Publish pact with consumer version
    P->>B: Fetch relevant pacts
    P->>P: Start provider and prepare provider states
    P->>P: Verify each interaction
    P->>B: Publish verification results with provider version
    B-->>P: Compatibility matrix by version
    P->>B: can-i-deploy for target environment
    B-->>P: Allow or reject based on existing evidence
    P->>E: Deploy when check gate passes
```

On the consumer side, tests execute real client code against a mock server generated from the contract. When tests pass, the tool generates a pact describing the declared interactions. Consumer CI publishes the pact along with the consumer version, usually the Git commit SHA and branch information.

On the provider side, verification tests start the application or an equivalent target, set up data for each provider state, and replay the requests in the pact. Verification results are published along with the provider version. As a result, the system can answer the question: which consumer contracts has this specific provider version been checked against?

A critical point is tying evidence to immutable versions. If only a generic tag such as `latest` is stored, it is very hard to determine which exact source code was verified. A Git SHA or build version identifier keeps results traceable and reproducible.

## 3. Writing consumer-side interactions with Pact

Pact helps consumers describe the interactions their client code actually needs. In the example below, `checkout-service` calls `orders-api` to fetch order ID `42`. The test uses the Pact JUnit 5 extension to run the client against a mock server.

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "orders-api")
class OrdersClientPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact order42Exists(PactDslWithProvider builder) {
        return builder
            .given("order 42 exists")
            .uponReceiving("a request for order 42")
                .method("GET")
                .path("/orders/42")
            .willRespondWith()
                .status(200)
                .headers(Map.of("Content-Type", "application/json"))
                .body(new PactDslJsonBody()
                    .stringType("id", "42")
                    .stringValue("status", "CONFIRMED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "order42Exists")
    void returnsOrder(MockServer mockServer) {
        OrdersClient client = new OrdersClient(mockServer.getUrl());

        Order order = client.findById("42");

        assertEquals("42", order.id());
        assertEquals("CONFIRMED", order.status());
    }
}
```

This is an illustrative example for Pact JVM with JUnit 5; package names and configuration depend on the Pact JVM version chosen by the project. Notable elements:

- `@Pact` specifies the consumer name and provides the interaction definition.
- `given("order 42 exists")` describes the data state required on the provider during verification. This is a state name, not a call that creates data in the consumer test.
- `uponReceiving` provides a human-readable description for the interaction; `method` and `path` define the request.
- `willRespondWith` declares the response expected by the consumer.
- `stringType("id", "42")` requires the `id` field to be a string, using `42` as an example. `stringValue("status", "CONFIRMED")` requires the `status` value to match exactly.
- The test receives `MockServer` and points `OrdersClient` at that server. Thus, the test verifies how the client constructs requests, decodes responses, and maps data into the application's model.

Do not include every field the provider returns in the contract just because it appears in a sample response. Describe only what the consumer depends on. The more unrelated data a contract covers, the harder it becomes for the provider to evolve without triggering false breaking changes.

### Choosing appropriate matching rules

Pact can match exact values or use matchers based on data type, format, or regular expressions. Choose rules according to each field's semantics:

- Use exact matching for values that consumer logic depends on, such as `status = CONFIRMED` in a specific scenario.
- Use type matchers for IDs, names, or string fields where the consumer does not depend on a specific sample value.
- Use format matchers for timestamps, emails, or codes with clear structural rules.
- Avoid checking per-request dynamic headers such as trace IDs if the consumer does not use them to decide behavior.

Create multiple interactions for branches meaningful to the consumer, such as order exists, does not exist, and access denied. Each interaction should have a clear description and provider state so readers understand why it exists.

## 4. Provider verification and data isolation

Consumer tests only prove that consumer code works with mock responses per the contract. They do not prove that the provider application actually returns those responses. Provider verification fills this gap by replaying interactions against the running provider.

With Pact JVM, a JUnit 5 provider test can use `@Provider`, `@PactFolder` or a loader from Pact Broker, `PactVerificationInvocationContextProvider`, and `PactVerificationContext`. The following example uses pacts stored in the `pacts` folder:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT)
@Provider("orders-api")
@PactFolder("pacts")
class OrdersProviderPactTest {

    @Autowired
    OrderRepository repository;

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", 8080));
    }

    @State("order 42 exists")
    void order42Exists() {
        repository.deleteAll();
        repository.save(new Order("42", "CONFIRMED"));
    }
}
```

In this configuration, Spring Boot starts the provider on the chosen port. Pact invokes the `@State`-annotated method before the corresponding interaction; that method prepares the data the provider needs to produce the response. When using Pact Broker, replace the folder loader with broker configuration and supply credentials via CI configuration or a secret store. Do not hardcode tokens in source code.

**Provider state is a critical boundary for keeping tests stable.** Each state must establish the exact condition the interaction requires, independent of test execution order or leftover data from a previous run. In Spring applications, you can use repositories, test fixtures, a dedicated test database, or helper APIs to prepare state. After each interaction or test run, data must be cleaned up according to a consistent strategy.

Several practical principles:

- Prepare deterministic data before verifying; avoid relying on shared data in development environments.
- Make state handlers idempotent/repeatable. Rerunning the same test must yield the same result.
- Isolate the database and auxiliary services. If the provider calls another system, configure test doubles or a dedicated test environment for that dependency.
- Control time, random IDs, and external data to prevent responses from changing across runs.
- Do not let one interaction mutate state in a way that breaks the next interaction.

If provider verification fails, inspect which interaction mismatched, what actual request was sent, which provider state ran, and where the actual response differed from expectations. Do not modify the contract just to make tests green without first confirming whether the change reflects the agreed business contract.

## 5. Using Pact Broker to manage contracts and evidence

Pact Broker stores pacts alongside provider verification results and version metadata. The Broker helps teams answer questions beyond a single test run: which consumers use the provider, which provider version verified which contract, and which version can be deployed into a specific environment.

A CI workflow typically includes the following steps:

1. Consumer CI runs Pact tests and publishes the pact with the consumer version—typically the Git SHA—along with the corresponding branch.
2. When a new pact is published or the provider changes, Provider CI fetches the pacts needing verification.
3. Provider CI starts the application, prepares provider states, runs verification, and publishes results alongside the provider version.
4. Before deployment, the pipeline calls `can-i-deploy` for the specific participant, version, and target environment.
5. After a successful deployment, the pipeline records the deployment in the Broker so subsequent checks know which version is running in that environment.

Example deployment gate check on the consumer side:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version "$GIT_SHA" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

The command must be run inside the pipeline with valid broker settings. Participant names must be consistent across consumer tests, provider tests, and Broker configuration. The version must match the published version; if one SHA is published while a different version is checked, the evidence is no longer attached to the artifact being deployed.

`can-i-deploy` evaluates existing evidence in the Broker for the requested version and environment. A passing result does not mean every possible scenario has been tested; it indicates that relevant compatibility relationships have supporting evidence according to the policy and data currently managed by the Broker. Therefore, pipelines must publish complete pacts, verification results, and deployment records. The Broker is a registry and compatibility evaluator, not an API gateway handling runtime requests.

## 6. Spring Cloud Contract: provider-side contracts

Spring Cloud Contract (SCC) is a suitable choice when the team owning the provider manages contract definitions. Contracts usually live in the provider repository. From those definitions, SCC can generate:

- Provider-side tests to verify that the application fulfills the contract.
- Stub artifacts for consumers to run integration tests against the described provider behavior.

Example Groovy DSL for the order-lookup endpoint:

```groovy
Contract.make {
    description "GET /orders/42 returns a confirmed order"

    request {
        method GET()
        urlPath("/orders/42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: "42",
            status: "CONFIRMED"
        )
    }
}
```

This definition describes an HTTP request and its corresponding response. In a Spring project, `spring-cloud-contract-verifier` is configured to generate tests from contracts. The provider team supplies a test base class or test configuration suited to how the application runs—for instance, using Spring Boot Test with MockMvc or starting a server on a test port. When the generated tests run, they verify whether the real endpoint meets the contract.

After the build, SCC can package stubs into a Maven artifact. The consumer uses Spring Cloud Contract Stub Runner to download stubs by artifact coordinates and start a local server for integration tests. Example:

```java
@AutoConfigureStubRunner(
    ids = "com.example:orders-api:1.4.2:stubs:8080",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
@SpringBootTest
class CheckoutAgainstOrdersStubTest {
    // Test the checkout-service integration flow via the orders-api stub.
}
```

In the example, coordinates include group, artifact, version, `stubs` classifier, and server port. `LOCAL` requires the stub artifact to already exist in the local Maven repository; projects can configure remote mode to fetch artifacts from an appropriate repository. For reproducible CI, pin stub versions explicitly rather than selecting a version that changes over time.

Stubs help the consumer verify integration against published provider behavior. However, tests run against stubs do not prove that the live provider returns the right response. That evidence comes from the provider verification tests generated by SCC and executed in the provider's pipeline. Both sides must run to fully govern the contract lifecycle.

## 7. Choosing Pact or Spring Cloud Contract?

Both tools solve the same class of problems, but organize contract ownership differently.

| Aspect | Pact | Spring Cloud Contract |
|---|---|---|
| Common approach | Consumer-driven: consumer declares the interactions it needs | Provider-driven: provider publishes contracts |
| Starting point | Consumer tests generate pacts | Contracts are managed in the provider repository |
| Provider verification | Provider replays and verifies consumer pacts | SCC generates tests from contracts to check the provider |
| Consumer stub | Mock server built from the pact during consumer tests | Stub artifact generated and distributed, usually via Stub Runner |
| Evidence management | Pact Broker stores pacts, verification results, and deployment info | Stub artifacts and build/test results in pipelines; can be combined with registry mechanisms per organizational architecture |
| Best suited when | Multiple consumers have differing needs and each consumer's expectations must be explicit | The provider team wants centralized API contract management and stub distribution to consumers |

There is no single right choice for every organization. If multiple independent consumer teams dictate how they use an API, Pact makes those expectations explicit and allows the provider to verify each pact. If the provider is the formal contract owner and wants to generate both tests and stubs from one definition, SCC provides a convenient workflow.

A system can use both across different boundaries. If both are used for the same API, define which contract source is authoritative, the update workflow, and how discrepancies are resolved. Maintaining two independent definitions for the same interaction without synchronization easily causes stubs and verification evidence to diverge.

## 8. Recognizing compatible changes and breaking changes

Not all schema changes carry the same risk. Evaluate changes based on how consumers actually use the data and the matching rules in the contract.

| Provider change | Typical assessment | Reason to check |
|---|---|---|
| Adding an optional response field | Usually compatible | Older consumers can usually ignore new fields, though overly strict matchers may fail tests |
| Removing or renaming a field the consumer uses | Breaking change | The consumer may fail to decode or process the response |
| Changing a field type, e.g., string to object | Breaking change | Consumer mapping code and logic may stop working |
| Changing enum semantics or value set | Potentially breaking | Consumers may assume only the old values exist |
| Changing status codes or error structure | Potentially breaking | Consumers may branch on status codes and error schemas |
| Adding an optional query parameter | Usually compatible | Verify the provider handles both old and new requests as agreed |
| Making a previously optional header or field required | Potentially breaking | Older consumers may not send the new value yet |

For example, adding `estimatedDeliveryDate` to the response may be compatible if older consumers ignore that field. But if the provider changes `status` from a string to an object, a consumer reading `order.status()` can break even when the provider still returns HTTP 200.

When a compatibility-breaking change is needed, plan a controlled transition: extend the provider to support both old and new forms, update consumers, verify relevant versions, and only then retire the old form. For major changes, an endpoint version or a transition period may be required. Bumping an application version number should not be treated as a substitute for contract verification.

## 9. Bringing contract testing into CI/CD

A pragmatic pipeline ties each step to the right type of evidence.

**Consumer pipeline:**

1. Compile and run unit tests.
2. Run Pact consumer tests or integration tests with version-pinned stubs.
3. Publish pacts with an immutable version and branch if using Pact Broker.
4. Before deployment, check compatibility with the target environment via `can-i-deploy`.
5. After deployment, record the deployed version so the Broker evaluates subsequent changes accurately.

**Provider pipeline:**

1. Start the application using test configuration.
2. Prepare provider states and isolated data.
3. Run Pact provider verification or SCC-generated tests.
4. Publish verification results or stub artifacts tagged with the build version.
5. Pass the artifact through the deployment gate only when required compatibility checks pass.

Provider verification should be triggered automatically whenever a new pact is published or the provider changes. If verification runs only on provider commits, a consumer could publish a new interaction that the provider has not checked yet. Conversely, if checks run only on consumer changes, the provider could break an existing contract.

When a contract test fails, the pipeline should surface the consumer name, provider name, interaction, and mismatched request/response parts. Logs must not contain tokens, passwords, or real personal data. Fixtures should use fake, reproducible data and not rely on the production environment.

## 10. Common errors and troubleshooting

| Symptom | Possible cause | How to check |
|---|---|---|
| Consumer test mismatches mock server | Sent method, path, query, headers, or body differ from interaction | Inspect actual client request; check base URL, serialization, and query values |
| Provider verification fails on a state | State handler did not create the right data or stale data persists | Inspect `@State`, fixtures, cleanup, and the database used by the test |
| Passes locally but `can-i-deploy` fails | Wrong participant/version, missing verification result, or unrecorded deployment | Cross-check participant name, Git SHA, branch, and environment in the Broker |
| Stub test passes but real provider fails | Stub artifact does not reflect current provider build or provider verification did not run | Check stub version and provider-side test results |
| Tests pass intermittently | Shared data, random timestamps, execution order, or unisolated external dependencies | Rerun with fresh data; remove order dependencies and stabilize fixtures |
| Contract breaks repeatedly after unrelated changes | Contract checks too many fields or unstable headers | Retain only fields the consumer truly uses; select appropriate matchers |

Do not solve every failure by loosening matchers. If the consumer depends on a specific value and the contract checks only data type, a business change can slip through. Conversely, if the contract locks down every response field, harmless additive changes may also get blocked. Verification strictness must reflect actual dependencies.

## 11. Checklist for designing a maintainable contract

- [ ] Clearly identify the consumer, provider, and purpose of each interaction.
- [ ] Describe only the requests, responses, or messages the consumer actually depends on.
- [ ] Use exact values for critical behaviors; use type or format matchers for valid variable data.
- [ ] Cover key branches such as success, not found, and unauthorized access.
- [ ] Ensure every provider state produces deterministic data and runs independently.
- [ ] Tests do not depend on production data, execution order, or uncontrolled external services.
- [ ] Publish contracts and verification results tagged with immutable versions.
- [ ] Enforce a compatibility gate before deployment and record deployments afterward.
- [ ] Maintain a process for handling breaking changes and phasing consumer updates.
- [ ] Trace CI failures back to the specific interaction and mismatched data segment.

Contract testing works when contracts accurately reflect what both parties agreed on, provider states are reproducible, and verification results are bound to specific software versions. Pact provides a consumer-driven workflow alongside Pact Broker for managing compatibility evidence; Spring Cloud Contract helps providers manage contracts and generate both tests and stubs. Placed properly into CI/CD, these tools catch integration-breaking changes early and provide clear grounds before deployment.
