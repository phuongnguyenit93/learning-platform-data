# Distinguishing Integration Contracts from Design by Contract in Programming

In software development, the term *contract* can refer to different kinds of commitments. Two commonly confused concepts are **integration contracts** between services and **Design by Contract (DbC)** inside a program. Both describe conditions that a party must obey, yet they sit at different boundaries and address different risks.

In contract testing with Java/Spring, integration contracts verify that consumer and provider still communicate as agreed when each service is developed or deployed independently. DbC defines valid inputs, output guarantees, and valid states for methods or objects. A system may need both layers of protection.

## 1. Integration contracts are commitments between independent components

An integration contract describes how one component uses another component across a communication boundary. Two common roles are:

- **Consumer**: the service or application sending requests and relying on results—for example, `web-checkout` calling `order-service`.
- **Provider**: the service exposing the API or message consumed—for example, `order-service` receiving order-creation requests.

The contract captures what the consumer actually needs from the provider. For REST APIs, this typically includes HTTP method, path, headers, request structure, status codes, headers, and response structure. For asynchronous communication, the contract can describe message names, payload structures, and properties the receiver relies on.

For example, checkout needs to create an order with the request:

```http
POST /orders
Content-Type: application/json

{
  "customerId": "C-123",
  "total": 125.50
}
```

And expects the response:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "orderId": "O-9001",
  "status": "CREATED"
}
```

This is an abbreviated example of interaction content, not a Pact file format. The key point is that checkout depends on `201`, `orderId`, and `status`. If the provider renames `orderId` to `id`, or changes `CREATED` to a value the consumer does not handle, integration can break even while each service still runs independently.

### Consumer-driven contract testing with Pact

With consumer-driven contract testing, the consumer defines the interactions it needs and tests consumer code against a simulated provider. The tool generates a contract from those interactions. The provider then runs contract verification against the provider application itself to prove the current implementation fulfills the published expectations.

Typical workflow with Pact and Pact Broker:

1. **Consumer writes interaction tests.** Tests describe requests the consumer sends and responses the consumer expects. A simulated provider returns responses per the interaction so consumer tests can run independently.
2. **Generate and publish the Pact.** The resulting contract is tagged with the consumer version and published to Pact Broker. Contracts can be stored with branch or environment metadata according to team conventions.
3. **Provider verifies the contract.** The provider pipeline fetches relevant contracts from the Broker, prepares the data state required for each interaction, and sends requests to the running provider application to compare actual responses against expectations.
4. **Publish verification results.** The provider sends results along with the provider version to the Broker. The Broker records the relationship between consumer version, provider version, and verification result.
5. **Check deployability.** Before deploying, the pipeline can use compatibility information in the Broker—such as via `can-i-deploy`—to verify whether versions intended for deployment have been verified with one another.

Pact Broker is where contracts, versions, and verification results are managed and shared. The Broker does not sit between runtime requests and does not fix compatibility errors automatically; it provides data for pipelines to make deployment decisions.

On the provider side, a Pact JVM test with JUnit 5 typically has the following structure. This is an illustrative skeleton; the project must configure application address, Broker access credentials, and appropriate data state:

```java
@Provider("order-service")
@PactBroker
class OrderProviderContractTest {

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", 8080));
    }

    @State("customer C-123 is eligible")
    void prepareEligibleCustomer() {
        // Create or load customer data for the interaction.
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

`@State` prepares the state required by the interaction—for example, that the customer exists and is eligible to place orders. Each interaction is verified against the running provider. In real projects, state setup must create stable, repeatable data and clean up when needed; do not rely on random data or an uncontrolled shared environment.

### Spring Cloud Contract

Spring Cloud Contract also supports contract testing between Spring services, though organization usually starts from contract definitions managed on the provider side. From those definitions, the tool can generate tests to verify the provider and generate stubs for the consumer to use in its tests.

A common workflow is:

- The provider team defines supported requests and responses in the contract DSL.
- The provider build generates tests verifying that the application implements that definition properly.
- The build publishes corresponding stubs so consumers can test integration without starting the real provider.
- When a contract changes, provider and consumer update tests, stubs, and dependency versions according to the release workflow.

Pact is commonly used with consumers publishing the interactions they need, and providers verifying those contracts via the Broker. Spring Cloud Contract is commonly used with providers managing contract definitions and supplying generated tests and stubs. Both aim to catch discrepancies at integration boundaries; the choice depends on contract ownership, ecosystem, and existing build workflows.

## 2. Design by Contract describes commitments inside a program

**Design by Contract** is an approach to designing methods and data types by explicitly stating the conditions the caller must satisfy, what the method promises after execution, and what must always hold true for an object.

DbC is typically presented through three components:

| Component | Meaning | Question to answer |
|---|---|---|
| Preconditions | Conditions the caller must satisfy before calling | Which inputs are allowed? |
| Postconditions | Results the callee guarantees after successful execution | After the call, what must hold true? |
| Invariants | Conditions that must always hold across observable states of an object | Does the object remain in a valid state? |

For example, an order-creation method might specify:

- Preconditions: customer ID is not blank; total amount must be non-`null` and greater than 0.
- Postconditions: the method returns an order with an assigned identifier and initial status `PENDING`.
- Invariant: an order's total amount is always positive; a cancelled order cannot transition directly to delivered status.

In Java, development teams can express these conditions using input checks, exceptions, state checks inside domain objects, validation annotations, or dedicated tools. Simple example:

```java
public Order createOrder(String customerId, BigDecimal total) {
    // Preconditions: the caller must supply valid data.
    Objects.requireNonNull(customerId, "customerId");
    Objects.requireNonNull(total, "total");

    if (customerId.isBlank()) {
        throw new IllegalArgumentException("customerId must not be blank");
    }
    if (total.signum() <= 0) {
        throw new IllegalArgumentException("total must be positive");
    }

    Order order = repository.save(new Order(customerId, total));

    // Postcondition: a successfully persisted result must have an identifier.
    if (order.getId() == null) {
        throw new IllegalStateException("saved order must have an id");
    }
    return order;
}
```

The `Order` object can also protect invariants inside its constructor or state-mutating operations. Then every path that creates or updates the object must uphold domain rules, rather than relying solely on a particular controller.

Using `Objects.requireNonNull` and explicit exceptions fits runtime input validation. Java's `assert` keyword can help with internal assumptions during development, but assertions are usually disabled unless the JVM is run with `-ea`; therefore, do not rely on `assert` as the sole mechanism for validating request data or protecting public APIs.

## 3. How do the two types of contracts differ?

| Criterion | Integration Contract | Design by Contract |
|---|---|---|
| Boundary | Between services or components communicating via API/messages | Between caller and callee, or across states of an object |
| Parties involved | Consumer and provider, often owned by different teams | Calling code and executing method; usually in the same application or library |
| Content | Requests, responses, messages, schemas, statuses, headers, and interaction rules | Preconditions, postconditions, and invariants |
| Goal | Detect changes that break communication between components | Prevent methods from being called improperly and keep objects in valid states |
| Verification approach | Consumer tests, provider verification, Pact Broker, Spring Cloud Contract, and stubs | Input/output checks, validation, appropriate assertions, unit tests, and domain model checks |
| Failures typically caught | Provider changes a field or status used by consumer; requests are no longer accepted | Caller passes invalid data; method breaks its guarantee; object violates an invariant |
| Outcome | Evidence of service-version compatibility at the communication boundary | Explicit rules for method usage and valid program state |

The core distinction is **the scope of the commitment**. An integration contract answers: "Does this service communicate with the other service in the way the consumer needs?". DbC answers: "Is this method call valid, and what must the method guarantee upon completion?".

## 4. A business flow may need both

Consider a checkout flow calling `order-service` to create an order. Two contract layers can be placed at two boundaries:

**Inside `order-service`, use DbC:**

- The `createOrder` method rejects blank `customerId` and non-positive `total`.
- Domain objects ensure a valid total amount and state transitions obeying business rules.
- Unit tests verify input conditions, outcomes, and invariants.

**At the boundary between checkout and `order-service`, use an integration contract:**

- Consumer tests verify checkout sends the right `POST /orders` request with a payload the provider accepts.
- The contract specifies the response checkout needs—for example, status `201` with `orderId` and `status` fields.
- Provider verification confirms the running Spring application returns a response compatible with the published contract.
- Pipelines query Pact Broker results or use Spring Cloud Contract-generated stubs to check compatibility during builds and deployments.

Suppose a developer renames the response field from `orderId` to `id`. Unit tests in `order-service` may still pass, and `Order` invariants remain intact. However, provider verification will detect that the response no longer matches the contract published by checkout. Conversely, if the API still returns valid JSON yet an internal branch allows creating an order with a total of 0, the integration contract may still pass; DbC checks and unit tests must catch that business bug.

Thus, the two approaches complement each other. Integration contracts do not replace validation and domain rules. DbC does not prove that JSON is serialized correctly, HTTP statuses match, or a consumer version is compatible with the deployed provider.

## 5. Managing integration contracts to prevent version drift

Contract testing is only useful when results are tied to exact software versions. When adopting Pact Broker or Spring Cloud Contract in CI/CD, follow several principles:

1. **Version contracts alongside source code.** Tag Pacts with a specific consumer version; record the provider version that ran verification. Avoid overwriting a published contract with untraceable content.
2. **Describe only what the consumer truly depends on.** If the consumer does not use a response field, do not force the provider to freeze every unnecessary internal detail. For variable values such as identifiers, timestamps, or amounts, use appropriate matchers rather than hardcoding a sample value when behavior permits.
3. **Prepare repeatable provider states.** Each interaction must have deterministic and independent input data. Tests must not rely on execution order or leftover data from previous runs.
4. **Verify critical error cases as well.** Beyond the happy path, consider responses such as invalid input, resource not found, or insufficient permissions if the consumer handles those cases.
5. **Use compatibility results in pipelines.** Run consumer tests on consumer changes, provider verification on provider changes, and check deployability using the exact versions about to be deployed.
6. **Evolve APIs compatibly when possible.** Add optional fields first, update consumers, track verified versions, and only then remove old fields. For compatibility-breaking changes, plan coordinated releases or maintain parallel API versions.

Contracts cannot cover every aspect of a system. Contract tests focus on described interactions; they do not automatically prove performance, security, load resilience, correctness of all business rules, or complete user journeys. Other test layers and controls remain necessary.

## 6. When should each concept be used?

- If you need to specify what inputs a method accepts, what results it returns, and what state an object must maintain, model it with **Design by Contract**.
- If you need to verify that two independently deployed services still understand each other's requests, responses, or messages, use **integration contracts** and contract testing.
- If a domain rule both governs how a method behaves and is exposed through an API, check at both boundaries: DbC protects internal logic, and contract tests protect external communication.

Do not treat OpenAPI documentation, JSON Schema, or a Java DTO as sufficient proof that two services are compatible. They can describe API structure or shape, whereas contract tests verify specific interactions against real implementations. Likewise, a method having clear preconditions does not automatically create a Pact contract or verify a provider.

When analyzing an integration failure, first identify where the commitment was violated: if internal method data or state is wrong, inspect DbC and domain tests; if requests/responses between two services are wrong, inspect the integration contract, provider verification, and version results in the Broker. This distinction helps select the right test type and place checks where bugs can be detected earliest.
