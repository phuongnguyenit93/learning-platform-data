# Naming Consumers, Providers, and Interaction Descriptions

In contract testing, component names are not merely for human readability. **Consumer** and **provider** names serve as identities used to link contracts, application versions, and verification results; **interaction** descriptions help development teams pinpoint exactly which integration behavior is being protected. Inconsistent naming can cause Pact Broker to store the same service as multiple distinct participants, leaving missing evidence when running `can-i-deploy` or making it hard to locate a failing interaction.

This lesson belongs to the **Contract Design** section, focusing on naming conventions in a Java/Spring context using Pact, Pact Broker, and Spring Cloud Contract. The goal is to distinguish system identities from behavior descriptions, establish naming conventions sustainable across versions, and apply those names consistently across consumer tests, provider verification, and CI/CD.

## 1. Distinguishing Three Information Layers: Participant, Interaction, and Provider State

An HTTP contract between `checkout-service` and `orders-api` can be phrased as:

> When `checkout-service` requests details of a confirmed order, `orders-api` returns the order ID and `CONFIRMED` status; prior to verification, the provider must have a confirmed order ready.

These parts serve distinct roles:

| Component | Example | Answers the question | Desired stability |
|---|---|---|---|
| Consumer name | `checkout-service` | Which application consumes the interface? | Stable across the application lifecycle |
| Provider name | `orders-api` | Which application provides the interface? | Stable across the application lifecycle |
| Interaction description | `checkout retrieves a confirmed order by id` | Which behavior is the consumer executing? | Stable per the scenario's business intent |
| Provider state | `order 42 is confirmed` | In what state must the provider be prepared to test the scenario? | Stable per data/business precondition |
| Consumer/provider version | Git SHA of each application | Which build created or verified the evidence? | Immutable per build |

**Participant name** is the logical identity of an application in the contract ecosystem, not the name of an HTTP request or test file. **Interaction description** names an example of communication behavior. **Provider state** names the precondition on the provider side. **Version** identifies the software build; therefore, never mix versions into participant names.

One Pact can contain multiple interactions for the same consumer–provider pair. Each interaction can use the same endpoint yet differ in provider state and response expectations—for example, an existing order returns `200` while a nonexistent order returns `404`.

## 2. Principles for Naming Consumers and Providers

### 2.1. Name by Independently Released Application with Clear Ownership

Name participants after **software units that development or operations teams can release independently**, such as:

- `checkout-service`: service handling order checkout, acting as consumer when calling `orders-api`.
- `orders-api`: service providing the HTTP API for order management, acting as provider in this pair.
- `inventory-worker`: stock synchronization worker, acting as consumer when receiving messages from `orders-api`.

If `checkout-service` also exposes an API to `mobile-bff`, it is the **provider in that second pair**. Consumer/provider roles depend on each boundary; the application name stays the same.

For a shared Java API client library, such as `orders-client-sdk`, usually set the consumer name to **the application that actually runs and deploys the SDK** rather than automatically using the library name. `web-checkout` and `batch-settlement` might share the SDK yet deploy at different times; if both are recorded as `orders-client-sdk`, Pact Broker cannot tell running versions apart.

### 2.2. Use Consistent, Searchable Conventions

A pragmatic convention for participants is lowercase system names with words separated by hyphens:

```text
checkout-service
orders-api
mobile-shop-bff
inventory-worker
```

This is a **team convention**, not a mandatory syntax imposed by Pact. What matters most is that names are unique, consistent, and invariant across environments.

Names should satisfy these criteria:

1. **Unique within the Broker/registry.** Two different applications never share one participant name.
2. **Tied to the application, not the environment.** Use `orders-api` in dev, staging, and production; environment metadata is tracked separately.
3. **No embedded versions or branches.** Use `checkout-service`, not `checkout-service-v2` or `checkout-feature-price` simply because a new version is released.
4. **No endpoint names or HTTP methods attached.** `orders-api` is the provider; `get-order-api` is not a new provider if it is merely an endpoint of that application.
5. **Independent of hostname, port, or infrastructure.** `orders-api` remains the same application when moved across hosts, Kubernetes namespaces, or gateways.
6. **Clear ownership.** The team knows which repository, pipeline, and artifact correspond to each participant.

The exact same string must be used in Pact tests, provider verification configuration, publish commands, Pact Broker queries, and deployment checks. Arbitrary casing differences or suffixes create separate identities.

### 2.3. Error-Prone Names

| Unsuitable name | Problem | Suggestion |
|---|---|---|
| `service` | Unclear which application it belongs to | `orders-api` |
| `orders-api-prod` | Mixes environment into application identity | `orders-api`, track production separately |
| `orders-api-8080` | Couples identity to network port | `orders-api` |
| `checkout-service-1.8.0` | Mixes version into participant | `checkout-service` and version `1.8.0` |
| `GET-/orders/{id}` | Describes an endpoint, not a provider | `orders-api` |
| `test-consumer` | Does not represent an application using the API | `web-checkout` or the real application name |
| `orders-api-for-checkout` | Creates fake split providers when multiple consumers share one service | `orders-api` for every consumer calling this provider |

There are cases where a version name is part of an **independent API product**, such as two services that truly exist and deploy separately. In those cases, two names can make sense. The deciding factor is deployment lifecycle and operational ownership, not merely a number in a URL.

## 3. Naming When One Provider Serves Multiple Consumers

Suppose `orders-api` has three consumers:

| Consumer | Provider | Contract scope to verify |
|---|---|---|
| `checkout-service` | `orders-api` | Reads order status before collecting payment |
| `shipping-service` | `orders-api` | Reads shipping address and shippable eligibility status |
| `support-portal` | `orders-api` | Reads order history for customer support |

The three consumers keep three separate participant names while sharing the provider name `orders-api`.

```mermaid
flowchart LR
    C[checkout-service] -->|Contract A| P[orders-api]
    S[shipping-service] -->|Contract B| P
    U[support-portal] -->|Contract C| P
    P --> V[Provider verification]
    V --> B[Pact Broker: per pair + version]
```

This structure allows the provider to verify each pair and see which consumer is affected when a field changes. If `shipping-service` depends on `deliveryAddress` while `checkout-service` does not use that field, the difference shows up in their respective interactions.

Do not create `orders-api-for-checkout`, `orders-api-for-shipping`, and `orders-api-for-support` if all three are truly the same service. Doing so fragments verification results and makes it hard to answer: does the `orders-api` version about to be deployed satisfy all active consumers?

## 4. Describe Interactions by Behavior, Not Merely Technical Details

In Pact HTTP consumer tests, the interaction description is typically declared with `uponReceiving(...)`. This name explains **the purpose of a specific communication from the consumer's perspective**.

A good description answers:

- What is the consumer doing or requesting?
- Which business entity or case is under consideration?
- What distinguishes this scenario from other interactions?

Comparison examples:

| Vague description | Clearer description | Reason |
|---|---|---|
| `GET test` | `checkout retrieves a confirmed order by id` | Has subject, action, and scenario |
| `GET /orders/42` | `checkout retrieves an existing order by id` | Does not lock meaning to a fixture ID |
| `returns 200` | `support portal retrieves an order summary` | Describes intent instead of just status code |
| `negative case` | `checkout requests an order that does not exist` | States the error branch clearly |
| `order API test` | `shipping reads delivery details for a shippable order` | Distinguishes shipping needs |
| `test 1` | `checkout receives a validation error for an invalid order id` | Identifiable when failing in CI |

A handy template is:

```text
<consumer or context> <action> <object> <distinguishing scenario>
```

Examples: `checkout retrieves a confirmed order by id`, `shipping requests delivery details for an eligible order`, or `support reads an order that is cancelled`.

There is no need to repeat the provider name in every description when the contract already carries participant names. Prefer clear business language, avoiding tokens, build timestamps, or secret data. You may write them in English to match the organization's Java codebase or in Vietnamese if the whole team understands it; what matters is maintaining a consistent convention.

### 4.1. One Endpoint Can Have Multiple Interactions

For `GET /orders/{id}`, at least three scenarios may need checking:

| Interaction description | Provider state | Response expectation |
|---|---|---|
| `checkout retrieves a confirmed order by id` | `order 42 is confirmed` | `200`, JSON with status `CONFIRMED` |
| `checkout requests an order that does not exist` | `order 42 does not exist` | `404` per agreed error schema |
| `checkout requests an order without access` | `caller is not allowed to read order 42` | `403` or designed security rule |

Same method and path does not mean same interaction. Putting a generic description like `GET order` on every case makes it hard for report readers to tell which branch broke. Interaction names should distinguish scenarios within the same pair; there is no need to create a separate interaction for every ID or data value.

### 4.2. Distinguish Interaction Descriptions from Java Test Names

In consumer tests, three names often sit close together:

- **`@Pact` method name:** the Java function name building the Pact, which should be concise and reflect the scenario.
- **`uponReceiving` description:** the communication behavior description stored in the contract.
- **`@Test` method name:** describes what the consumer application proves when calling the mock provider.

The three names do not have to be character-for-character identical; they should talk about the same behavior so readers can cross-reference them when a test fails.

## 5. Pact JVM/JUnit 5 Example with Consistent Naming

The example below places identities at class and method level:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "orders-api")
class CheckoutOrdersContractTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact confirmedOrderExists(PactDslWithProvider builder) {
        return builder
            .given("order 42 is confirmed")
            .uponReceiving("checkout retrieves a confirmed order by id")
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
    @PactTestFor(pactMethod = "confirmedOrderExists")
    void checkoutCanReadConfirmedOrder(MockServer mockServer) {
        OrdersClient client = new OrdersClient(mockServer.getUrl());

        OrderDto order = client.findById("42");

        assertEquals("42", order.id());
        assertEquals("CONFIRMED", order.status());
    }
}
```

The illustrative snippet uses Pact JVM consumer JUnit 5; project-specific dependencies and `OrdersClient`/`OrderDto` classes must be configured in your Java/Spring project. Name breakdown:

1. `@PactTestFor(providerName = "orders-api")` specifies the provider targeted by the test's interactions.
2. `@Pact(consumer = "checkout-service")` declares the participant consuming the API.
3. `confirmedOrderExists` is the Java method name creating the Pact.
4. `given("order 42 is confirmed")` declares the **provider state**; it does not seed data on the consumer side.
5. `uponReceiving("checkout retrieves a confirmed order by id")` sets the communication scenario description.
6. `checkoutCanReadConfirmedOrder` tests the real client calling the mock server and decoding the response.

Matcher `stringType("id", "42")` accepts a string ID matching the type and uses `42` as an example value; `stringValue("status", "CONFIRMED")` requires an exact status match in this scenario. Matching rules must follow the consumer's real expectations. Do not verify all provider data simply because the response contains many fields.

### 5.1. Adding an Error Scenario with Its Own Description

Another interaction for the same pair can declare:

```java
@Pact(consumer = "checkout-service")
RequestResponsePact missingOrder(PactDslWithProvider builder) {
    return builder
        .given("order 42 does not exist")
        .uponReceiving("checkout requests an order that does not exist")
            .method("GET")
            .path("/orders/42")
        .willRespondWith()
            .status(404)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringValue("code", "ORDER_NOT_FOUND"))
        .toPact();
}
```

The interaction description states the consumer behavior, while the provider state specifies what data must or must not exist. When a test reports a mismatch, the team knows immediately whether the failure belongs to the happy path or the missing-order case without guessing from `test1`/`test2`.

In a real test suite, each `@Pact` method must be linked to a corresponding consumer test so pacts are generated from verified interactions. Do not define interactions without running tests that exercise them.

## 6. Naming Provider States: Conditions, Not Procedural Instructions

Provider verification runs against the real provider or a configured target. With Pact, states are declared on the consumer via `given(...)` and mapped to handlers on the provider via `@State(...)`. State strings must match on both sides.

Ideally, state names describe **reproducible business conditions**, such as:

- `order 42 is confirmed`.
- `order 42 does not exist`.
- `customer 7 has no active subscription`.
- `inventory for sku A-100 is sufficient`.

Names like `insert order into database`, `run SQL 3`, or `mock repository` describe fixture implementation rather than business behavior. If the provider later switches databases or changes repositories, the business condition stays unchanged; the state handler can be updated without changing the contract.

Illustrative provider-side handler using Spring:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT)
@Provider("orders-api")
@PactBroker
class OrdersProviderContractTest {

    @Autowired
    OrderRepository orders;

    @State("order 42 is confirmed")
    void order42IsConfirmed() {
        orders.deleteAll();
        orders.save(new OrderEntity("42", "CONFIRMED"));
    }

    @State("order 42 does not exist")
    void order42DoesNotExist() {
        orders.deleteById("42");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is an illustrative skeleton: to actually run, the test needs a suitable HTTP target, Broker configuration, isolated database, and Spring Boot initialization. `orders.deleteAll()` is only appropriate for a dedicated test database; never point fixtures at shared or production data.

State names are part of the communication between consumer and provider; changing a state string arbitrarily prevents the provider from finding the matching handler. When changes are needed, coordinate and verify both sides following the contract workflow.

### 6.1. When to Use Parameterized Provider States?

If multiple orders share the same condition, Pact supports parameterized states. In that case, keep a meaningful name like `an order exists with status` and pass values such as ID and status in state metadata instead of creating dozens of names like `order 42 is confirmed`, `order 43 is confirmed`, `order 44 is confirmed`.

When designing parameters, distinguish a scenario's true precondition from illustrative values. Parameterization enables reusing state handlers, yet each interaction still needs its own description if behaviors and expectations differ. Do not use overly generic states like `database ready` when the test needs a specific business state.

## 7. Naming in Asynchronous Contracts

Consumer/provider names depend on the direction of data exchange. In Pact message contract testing, the party **creating or publishing the message** is typically the provider; the party **reading or handling the message** is typically the consumer. This can differ from HTTP terminology because here the provider supplies a message rather than an endpoint.

Example where `orders-api` publishes an order-confirmed event and `billing-worker` consumes it:

| Component | Suggested name | Meaning |
|---|---|---|
| Consumer | `billing-worker` | Component handling the event |
| Provider | `orders-api` | Component publishing the event |
| Interaction description | `billing receives an order confirmed event` | Communication scenario |
| Message type / event name | `order.confirmed` | Business identifier of the event |
| Provider state | `order 42 has been confirmed` | Condition for provider to emit the message |

Message interactions can verify payload and metadata such as event type, schema version, content type, and correlation ID if the consumer depends on them. Interaction names do not replace event types in payload or metadata: one name explains the test, while the other may be part of the runtime protocol.

Do not embed Kafka topic names, cluster names, or broker URLs into participant names merely because they appear in infrastructure. Those details can change while the consumer/provider applications remain the same applications.

## 8. Spring Cloud Contract: Naming Files, Folders, and Descriptions

Spring Cloud Contract (SCC) is organized differently from Pact. With a provider-driven style, contracts are typically managed inside the provider repository, from which provider tests and stubs are generated. Filenames and descriptions still need clarity, though folder names **do not automatically substitute for consumer–provider identities tracked in Pact Broker**.

A clear layout:

```text
orders-api/
  src/test/resources/contracts/
    checkout-service/
      get-confirmed-order.groovy
      get-missing-order.groovy
    shipping-service/
      get-shippable-order.groovy
```

In the example, consumer-named folders help teams locate related contract groups, while filenames describe scenarios. A `<action>-<scenario>.groovy` convention works well; avoid names like `contract1.groovy`, `test2.groovy`, or `response.groovy` that obscure behavior.

Groovy DSL example:

```groovy
Contract.make {
    description "checkout retrieves a confirmed order by id"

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

`description` should reflect the same purpose as `uponReceiving` in Pact: naming a concrete integration behavior. If the same endpoint has multiple cases, create contracts with distinct filenames and descriptions—such as `get-missing-order.groovy` expecting `404`.

When renaming SCC files or folders, check test-generation and stub-packaging configurations because directory structure can affect contract discovery and distributed stubs. In particular, two contracts describing **the same request** yet different responses due solely to different state may require appropriate request matchers, priorities, or scenarios; folder names and descriptions alone do not let a stub server tell two identical requests apart.

## 9. Keeping Names Consistent from Tests to Pact Broker and CI/CD

A naming convention is only useful when every step uses the exact same identities. With Pact, the chain can be traced as follows:

```text
Consumer test
  @Pact(consumer = "checkout-service")
  @PactTestFor(providerName = "orders-api")
            |
            v
Pact artifact
  consumer: checkout-service
  provider: orders-api
  interactions: checkout retrieves a confirmed order by id
            |
            v
Pact Broker
  checkout-service@consumer-version
  orders-api@provider-version
  verification result per pair
            |
            v
CI/CD can-i-deploy
  participant + version + environment
```

For example, in the pipeline: the `checkout-service` consumer build creates a pact and publishes it with the consumer's Git SHA; the `orders-api` provider build fetches relevant pacts, runs verification, and publishes results with the provider's Git SHA. Before deployment, `can-i-deploy` uses participant names and versions matching the published builds; after deployment, the system records the deployment in the Broker.

If the consumer publishes as `checkout-service` while the provider test configures `checkout`, or `can-i-deploy` queries `checkout-app`, those strings can be treated as separate participants. Consequences can include missing pacts, invisible verification results, or deployment gates lacking evidence.

Keep four categories of information distinct:

| Category | Example | Purpose |
|---|---|---|
| Participant name | `checkout-service` | Application identity |
| Version | `8f12c0a` | Build identity |
| Branch | `main` | Development stream |
| Environment | `production` | Where a version runs or is planned to deploy |

Do not bake `main` or `production` into participant names to solve pact selection needs. Pact Broker has dedicated features for tracking branches/versions and deployments/releases; pipelines should use those features for their intended purpose.

### 9.1. Renaming a Participant Is a Managed Change

Suppose the team wants to rename `orders-api` to `order-management-service`. If only `@Provider` in the provider test is changed while consumers still generate pacts for `orders-api`, the Broker may see two provider identities and fail to link verification results.

Before renaming, plan synchronized updates:

1. Identify all consumers, provider tests, and pipelines using the old name.
2. Pick a canonical name and notify consumer-owning teams.
3. Update pact generation code and provider verification config on a coordinated timeline.
4. Publish pacts along with verification results for the new identity before using it as a deployment gate.
5. Track consumer versions still active under the old name until transition is complete.

Do not rename merely for aesthetics when the benefit does not outweigh transition cost. If only a hostname, Java package, or internal repository layout changes while the application remains the same participant, changing Broker names is usually unnecessary.

## 10. Description Conventions That Aid Debugging When Contract Tests Fail

An actionable failure report should show **who** called **whom**, **which scenario**, and **which data condition**. For example:

```text
Consumer:    checkout-service
Provider:    orders-api
Interaction: checkout retrieves a confirmed order by id
Given:       order 42 is confirmed
Request:     GET /orders/42
Expected:    200, status = "CONFIRMED"
Actual:      200, status = "PENDING"
```

Thanks to clear naming, the team identifies either a business-meaning change or an improperly seeded fixture without hunting for a generic `getOrderTest` among hundreds of tests.

Useful principles:

- **One interaction, one clear reason to exist.** Do not add interactions differing only in sample ID when behavior is identical.
- **Describe by business expectation.** Avoid names overly tied to current implementation details.
- **Descriptions do not replace assertions.** No matter how clear the name, request/response matchers must still verify important data.
- **Keep descriptions consistent across pull requests and logs.** When contracts change, reviewers can see which interaction changed.
- **Never put sensitive data in names.** Real customer IDs, emails, or tokens should not appear in pact artifacts or CI logs.

## 11. Practice Exercise: Designing Names for an Integration Flow

Suppose a Spring system consists of:

- `purchase-bff` receives purchase requests from the web application.
- `inventory-api` provides stock data.
- `payment-service` processes payments.
- `notification-worker` receives payment-completed events from `payment-service`.

Name participants per boundary rather than collapsing everything into `purchase-system`.

| Consumer | Provider | Suggested interaction description | Suggested provider state |
|---|---|---|---|
| `purchase-bff` | `inventory-api` | `purchase checks stock for an available sku` | `sku A-100 has sufficient stock` |
| `purchase-bff` | `inventory-api` | `purchase checks stock for an unavailable sku` | `sku A-100 is out of stock` |
| `purchase-bff` | `payment-service` | `purchase creates a payment for a valid order` | `order 42 is eligible for payment` |
| `notification-worker` | `payment-service` | `notification receives a payment completed event` | `payment 17 has completed` |

The first two rows share the same participants yet are two distinct interactions because state and expected outcomes must differ. The last row is a **message contract**: `payment-service` emits the message while `notification-worker` consumes it. There is not necessarily an HTTP request from `notification-worker` to `payment-service`.

When implementing Pact in Java/Spring, keep participant names exact as in the table, pick scenario-oriented descriptions, and map state strings to reproducible provider fixtures. When implementing SCC, use equivalent names in file paths and descriptions and verify test/stub generation per consumer group.

## 12. Checklist Before Publishing a Contract

- [ ] Consumer name represents the application using the interface with a clear release lifecycle.
- [ ] Provider name represents the application providing the interface; consumers share one provider identity when calling the same service.
- [ ] Participant names contain no environment, port, hostname, branch, or build version.
- [ ] Names are used consistently across consumer tests, provider verification, Broker, and CI/CD.
- [ ] Each interaction description captures behavior and scenario clearly enough to distinguish it from other interactions.
- [ ] Provider states describe business conditions, not SQL operations or fixture internals.
- [ ] State strings in pacts have matching handlers on the provider and execute independently.
- [ ] Java method names, descriptions, and assertions reflect the same scenario.
- [ ] HTTP or message contracts verify only data the consumer actually depends on.
- [ ] If using SCC, folder names, filenames, and `description` reflect consumer groups and scenarios; stub packaging rules are clearly defined.
- [ ] Consumer/provider versions, branches, and environments are stored using appropriate metadata/features instead of embedding into participant names.
- [ ] Any plan to rename a participant has a migration path for active integration pairs.

Accurate naming makes contracts readable technical documentation and traceable evidence. **Consumer/provider names** identify relationships between applications; **interaction descriptions** explain the protected behavior; **provider states** define verification conditions; **versions and environments** establish where evidence applies. When these information layers are kept distinct and used consistently, Pact Broker tracks per-pair compatibility accurately and Spring Cloud Contract organizes tests and stubs cleanly for every integration scenario.
