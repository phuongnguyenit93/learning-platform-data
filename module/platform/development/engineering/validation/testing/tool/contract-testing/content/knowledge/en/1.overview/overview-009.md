# Risks Contract Testing Catches and Assurance Boundaries

Contract testing checks agreement between a supplying service (provider) and a consuming service (consumer) at the integration boundary. A contract describes the interactions a consumer actually relies on: how requests are sent, message structures, headers, status codes, and response data. In Java/Spring systems, Pact can capture consumer-side expectations, Pact Broker stores contracts alongside verification results and deployment version metadata, and Spring Cloud Contract supports describing contracts, generating provider tests, and creating consumer stubs.

The primary value of contract testing is detecting early changes that prevent two services from understanding each other as agreed. Test results only provide assurance for the interactions, data, and conditions that have been described. To assess assurance accurately, distinguish the classes of risk tests catch from behaviors that lie outside the contract.

## 1. Risks contract testing catches well

### 1.1. API or message structure mismatches

Contracts catch when one side alters the shape of a request or response used by the other side. Common mismatches include:

- Changing HTTP method, path, query parameters, or header names.
- Changing HTTP status codes or `Content-Type`.
- Removing, renaming, or changing the data type of a JSON field.
- Changing date/time formats, monetary formats, enum values, or nested structures.
- Changing how empty values, `null`, or required fields are represented.
- Changing the name, metadata, or payload structure of an asynchronous message.

For example, the consumer reads the `total` field as an integer to display the order total. The provider changes the response from:

```json
{
  "id": "ORD-42",
  "total": 125000,
  "status": "PAID"
}
```

to:

```json
{
  "id": "ORD-42",
  "total": "125000",
  "status": "PAID"
}
```

If the contract requires `total` to be a number, verification detects that the data type no longer matches. The consumer could suffer casting or arithmetic failures during real integration. Likewise, if the provider removes the `status` field while the consumer still needs it, provider verification fails on that interaction.

An additive change—such as the provider adding an `estimatedDelivery` field—typically does not break a consumer that only reads declared fields. Therefore, do not assume every schema change is a breaking change. What matters is whether the change violates expectations recorded in the contract.

### 1.2. Provider changes that break existing consumers

A provider can still compile and pass unit tests while a response change stops a specific consumer from working. Contract testing targets this communication point directly.

Suppose `checkout-web` calls `order-service` to read an order. The consumer has published an interaction requiring:

- `GET /orders/ORD-42`.
- When the order exists, the provider returns HTTP 200.
- The response has `id`, `status`, and `total` with data types used by the consumer.
- `Content-Type` is `application/json`.

After refactoring, `order-service` accidentally returns HTTP 204 for success or renames `status` to `paymentStatus`. Internal tests of `order-service` may not cover this consumer, yet verifying the published contract catches the discrepancy.

With Pact, consumer tests generate a pact describing the interactions the consumer needs. Provider verification runs those interactions against the real provider in a test environment. When multiple consumers share a provider, each published pact contributes evidence of one consumer's expectations. Pact Broker aggregates pacts and verification results so teams can see which provider version is compatible with known consumer versions.

### 1.3. Consumer constructs wrong requests or mishandles responses

Consumer-side contract tests also catch faulty assumptions when the consumer builds requests or reads responses. For example:

- The consumer omits a header required by the contract.
- The consumer uses the wrong query parameter name or value format.
- The consumer sends a body missing a required field.
- The consumer assumes a response contains a specific field or value, yet the contract does not reflect that assumption accurately.
- The consumer fails to handle an error response it declared as a supported interaction.

Stubs generated from contracts help consumers test against stable response shapes. With Pact, a mock server serves responses per interactions in consumer tests. With Spring Cloud Contract, stubs generated from contracts can be used by consumers via a stub runner mechanism. This allows consumer teams to develop and test without waiting for provider deployment.

Remember that consumer tests passing against stubs only prove that the consumer interacts properly with the stub per the contract. They do not prove the live provider implements the contract; that requires provider verification.

### 1.4. Provider fails to satisfy agreed data states

An interaction often makes sense only when data or business state is prepared beforehand. For instance, testing `GET /orders/ORD-42` requires order `ORD-42` to exist; testing cancellation requires an order in a cancellable state.

Pact supports declaring a provider state for an interaction. The provider sets up the matching state prior to running verification. In Java, a state handler can create test data:

```java
@State("order ORD-42 exists")
void orderExists() {
    orderRepository.save(
        new Order("ORD-42", "PAID", 125000)
    );
}
```

This snippet illustrates preparing data for a provider state; exact configuration depends on the Pact JVM version and test suite in use.

Well-designed provider states catch bugs such as an endpoint failing to find data even when fixtures were prepared, incorrect data mapping, or query logic failing to satisfy the interaction. They also make tests repeatable. If tests depend on random data, execution order, or a shared database, results can flake and make root causes hard to pinpoint.

Contract testing can also describe distinct states such as nonexistent order, paid order, or non-cancellable order. Consequently, contracts not only check the happy path but also capture key error scenarios.

### 1.5. Contract drift in asynchronous messages

For integration via a message broker, the contract boundary consists of message payloads and metadata. For example, `order-service` emits an `OrderPaid` event and `billing-service` consumes it. Contract testing can catch when:

- Message name or structure changes.
- The `orderId` field is removed or changes type.
- Headers or metadata needed by the consumer are no longer sent.
- The provider emits values failing declared matchers.
- The consumer assumes a field is present while the provider does not supply it.

This test type is valuable for event-driven systems where producers and consumers deploy independently. Even so, message contracts typically describe message shapes and expectations; they do not prove the broker delivers messages exactly once, in order, or without loss.

### 1.6. Detecting compatibility risks across service versions

When one provider has many consumers, running only provider tests can miss expectations unique to each consumer. Versioning contracts helps teams learn whether a new change is compatible with published consumers.

A CI/CD flow typically includes:

1. The consumer runs contract tests and publishes the pact or contract with version information.
2. The provider runs verification against relevant contracts and publishes results.
3. Pipelines record build versions, branches, and deployed versions per team conventions.
4. Before deployment, the pipeline queries Pact Broker using a mechanism such as `can-i-deploy` to check compatibility evidence between the intended version and recorded related versions.

If a deployed consumer still depends on the old response while the new provider no longer satisfies that interaction, compatibility results can block deployment. This catches risk at release decision time rather than waiting for errors after two services meet in production.

This mechanism is only valuable when teams publish pacts, run provider verification, and record deployments completely. The Broker cannot know which service is running unless pipelines update that data.

## 2. Example: one API change and what tests detect

Suppose `checkout-web` only needs to read order ID, payment status, and total amount. An abbreviated interaction contract can be understood as follows:

```text
Consumer: checkout-web
Provider: order-service
Provider state: order ORD-42 exists

Request:
  GET /orders/ORD-42

Expected response:
  HTTP 200
  Content-Type: application/json
  {
    "id": "ORD-42",
    "status": "PAID",
    "total": 125000
  }
```

Suppose the provider alters the response in the following cases:

| Provider change | Can the contract catch it? | Reason |
|---|---|---|
| Change `total` from number to string | Yes | Data type no longer satisfies matcher |
| Remove `id` field | Yes | Consumer requires this field |
| Return HTTP 204 instead of HTTP 200 | Yes | Interaction status code changed |
| Rename `status` to `paymentStatus` | Yes | Required consumer field is missing |
| Add `estimatedDelivery` field | Usually no | Consumer does not depend on the new field |
| Return business-wrong `total` that is still a number | Not necessarily | Data shape may still match |
| Return another customer's order with identical structure | Not necessarily | Structural contracts do not prove data ownership |

This table illustrates both the strength and boundaries of contracts. They catch interface changes the consumer relies on. They cannot deduce that `125000` is the right monetary amount, or that the returned order belongs to the right user, unless those rules are expressed as appropriate interactions and assertions.

With Spring Cloud Contract, an abbreviated contract DSL for this response can be written as follows:

```groovy
Contract.make {
    description "Retrieve order ORD-42 details"

    request {
        method GET()
        urlPath("/orders/ORD-42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: "ORD-42",
            status: "PAID",
            total: 125000
        )
    }
}
```

From the contract, Spring Cloud Contract can generate provider-side tests and consumer-usable stubs. Generated tests verify the provider's actual response under configured test conditions. Stubs help the consumer test independently against the same specification. Both depend on contract quality and how test data is prepared.

## 3. Assurance boundaries that must be clearly understood

### 3.1. Only described interactions are verified

Contract testing does not automatically discover the entire API or every way services communicate. If a consumer has not published a pact, an endpoint lacks interactions, or a branch is undescribed, changes there may not appear in test results.

A contract with a single `GET` order interaction does not represent all other operations such as creating orders, updating addresses, issuing refunds, or cancelling orders. Likewise, one success example does not cover error responses, denied permissions, or boundary data.

Therefore, pact count or interaction count does not automatically reflect risk coverage. Teams must cross-check contracts against consumer lists, critical business flows, and real failure cases.

### 3.2. Structural match does not guarantee business semantics

This is the most easily misunderstood limitation. A provider can return the right data types, field names, and status codes while still returning a business-incorrect result.

For example, a response has `status` equal to `PAID` when payment has not actually been recorded; `total` is a valid number yet omits tax; or an endpoint returns a valid order structure fetched from the wrong customer. If contracts check only response shape, these bugs still pass.

Interactions and assertions can be added for rules observable at the service boundary—such as unauthorized access returning `403` or cancelled orders disallowing payment. However, contract tests still do not replace unit tests for domain rules, integration tests with databases, or end-to-end business checks.

### 3.3. Does not prove the entire end-to-end flow

A contract test typically isolates one consumer-provider interaction. It does not prove that the entire chain of services operates properly when wired together for real.

For example, `checkout-web` may communicate properly with `order-service`, and `order-service` may fulfill its contract with `payment-service`. Yet the checkout flow can still fail because:

- An intermediate service routes or is configured incorrectly.
- A workflow step is skipped or called out of order.
- Data is transformed erroneously across multiple services.
- DNS, TLS, gateway, service discovery, or network policy settings have issues.
- The database or message broker in the integration environment is unavailable.

Integration tests and selective end-to-end tests are needed to verify these live connected flows.

### 3.4. Does not guarantee non-functional properties

Contract tests primarily verify boundary behavior under declared conditions. They do not automatically prove:

- Latency meeting SLAs under real load.
- Concurrency capacity or behavior under traffic spikes.
- Availability, fault recovery, or failover.
- Timeouts, retries, circuit breakers, and backpressure behaving properly in all situations.
- Absence of race conditions, deadlocks, or connection pool exhaustion.

A provider returning a valid response in a few milliseconds in a test environment can still overload when production receives thousands of concurrent requests. These properties require dedicated performance, load, endurance, and resilience testing.

### 3.5. Does not replace security testing

A contract can capture certain API security behaviors—for example, a request without a token receiving `401`, or a user lacking permissions receiving `403`. These are useful interactions and should be tested.

However, contract tests do not comprehensively evaluate authentication, authorization, data leakage, injection, secret management, TLS configuration, or dependency vulnerabilities. A schema-valid response may still contain sensitive data that should not be returned. Security testing and access-control checks by identity, role, and data scope remain essential.

### 3.6. Provider states and test data may not represent production

Provider verification usually prepares dedicated data or states so each interaction runs stably. While this boosts repeatability, it creates distance from production.

If fixtures are overly simplified, tests can miss data constraints, permissions, or complex states. If state handlers depend on unstable external services, tests may fail due to environment issues rather than contract issues. If interactions share mutable data, execution order can affect outcomes.

Create independent, repeatable provider states and prepare only the conditions required for the interaction. For dynamic data such as IDs or timestamps, use suitable matchers to verify needed characteristics rather than hardcoding a random value. Critical data rules still need verification at appropriate layers.

### 3.7. Overly strict or overly loose matchers distort signals

Matchers govern how flexible actual-versus-contract comparisons are.

- Overly strict matchers can cause harmless changes, such as dynamically generated timestamps or IDs, to repeatedly fail tests.
- Overly loose matchers may only check that a field is a string without checking whether the value belongs to a valid enum set, letting meaningful changes slip through.
- Describing overly large responses can bind consumers to fields they do not truly use, making provider evolution harder.
- Describing too little can omit a header, field, or error code the consumer truly depends on.

Write contracts around genuine consumer assumptions. Use type matchers for dynamic values, value-set matchers when the consumer relies on enums, and explicit checks for fields meaningful to behavior. When a change should be treated as a breaking change, the contract must express that constraint.

### 3.8. Compatibility results depend on version metadata and CI/CD discipline

Pact Broker supports querying pacts, verification results, and deployment metadata. However, `can-i-deploy` results reflect only published and recorded data. If a consumer fails to publish a pact, the provider skips verification, a pipeline tags the wrong version, or deployment environments fail to record deployments, the compatibility picture is incomplete.

Moreover, a passing verification is evidence that the tested provider version satisfies the selected pacts under those test conditions. It does not prove that that exact artifact was deployed, that production config matches test config, or that all dependencies are ready. Teams must consistently tag artifacts with versions, publish test results, and record deployments after release.

Spring Cloud Contract also requires explicit contract and stub management workflows. Consumers pulling stubs from an artifact repository must know which version a stub belongs to; providers must run tests generated from matching contracts. Successfully generating stubs does not by itself verify the running provider.

## 4. Designing contract tests for reliable signals

To ensure contract testing catches real risks and minimizes noise, teams should:

1. **Identify critical consumers and interactions.** List services calling the provider, endpoints or messages used, and the fields and error codes consumers truly rely on.
2. **Author contracts around consumer needs.** Constrain only what the consumer needs; avoid copying large full responses when the consumer uses only a small subset.
3. **Cover both meaningful success and error cases.** Add interactions for nonexistent data, invalid requests, missing permissions, or rejected business states when the consumer handles them.
4. **Prepare isolated provider states.** Every interaction needs deterministic, reproducible state independent of run order.
5. **Choose matchers by risk.** Strictly check fields and values affecting consumer logic; allow variation in genuinely dynamic values.
6. **Automate both sides.** Consumers generate and publish contracts; providers verify contracts in CI. With Pact, publish pacts and verification results to the Broker; with Spring Cloud Contract, manage contracts, generated provider tests, and stubs by version.
7. **Place a compatibility gate before deployment.** Use consistent version and deployment records to verify whether an intended version is compatible with deployed services.
8. **Combine with other test layers.** Use unit tests for business rules, integration tests for real dependencies, end-to-end tests for critical flows, and specialized tests for performance, security, and resilience.

When a contract test fails, triage the cause before fixing. Perhaps the provider unintentionally broke the contract; the consumer changed expectations without publishing a new contract; provider state setup was incomplete; a stub or pact is stale; or the test environment failed. Do not automatically loosen matchers just to turn pipelines green, as that can hide integration-breaking changes.

## 5. Interpreting test results accurately

A passing contract verification means the provider satisfied the tested interactions given the state data and matchers of that run. A failure indicates a discrepancy requiring investigation among contract, consumer, provider, or test environment. Both outcomes have specific scopes.

You can use the following table when evaluating assurance levels:

| Question | Contract testing provides evidence | Additional testing typically needed |
|---|---|---|
| Does the consumer send requests in the agreed format? | Yes, if the interaction is described | Integration tests for real connection config |
| Does the provider return responses compatible with the consumer? | Yes, via provider verification | E2E for multi-service flows |
| Does returned data obey business rules? | Only when rules are explicitly expressed in contracts/assertions | Unit tests, domain tests, integration tests |
| Can users access only authorized data? | Only checks described permission cases | Security tests and authorization tests |
| Can the system sustain high load? | No | Load/stress tests |
| Are messages delivered in order without loss? | Not from payload matching alone | Broker integration tests, resilience tests |
| Is the version about to deploy compatible with recorded consumers? | Conditionally, if the Broker has full pacts, verifications, and deployment records | Pipeline checks and deployment-environment verification |

Contract testing should be viewed as a protective layer at service boundaries. It is especially effective at catching consumer-breaking interface changes and providing compatibility evidence prior to independent deployments. Ultimate assurance still comes from selecting the right interactions, maintaining trustworthy version data, and pairing contracts with tests that verify business logic, system behavior, and live environments.
