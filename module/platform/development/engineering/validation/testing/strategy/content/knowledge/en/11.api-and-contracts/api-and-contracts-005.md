# Selecting Consumer-Driven Contract Testing When Appropriate

## Lesson Objectives

In systems with multiple services or APIs developed and deployed independently, a change on the provider side can break a consumer application even when each component still passes its own isolated tests. Consumer-Driven Contract Testing (commonly abbreviated as CDC) helps teams define and verify the consumer's actual expectations for inter-component communication.

Within the `VALIDATION_TESTING_STRATEGY` strategy, CDC is a way to test integration boundaries. The consumer describes the interactions it needs; the provider verifies that its implementation satisfies those interactions. As a result, teams can detect incompatible changes early without spinning up a large integrated environment for every change.

CDC is not the default choice for every API. It is valuable when there are clear service boundaries, parties change independently, and compatibility needs protection. If components are always developed, tested, and released together, a direct integration test suite may be simpler.

After this lesson, learners can:

- Explain consumer-driven contract testing and distinguish it from general API testing or standard integration testing.
- Identify scenarios where adopting CDC is beneficial and cases where it is unnecessary.
- Describe the lifecycle from consumer expectations to provider verification.
- Design contracts focused on behavior and data actually used by the consumer.
- Manage provider state, contract versions, and compatibility conditions.
- Combine CDC with unit tests, schema validation, integration tests, and end-to-end tests.

## 1. The Problem CDC Solves

Suppose an e-commerce platform has an Order service providing APIs to a web application, a mobile application, and a Customer Support service. Each consumer uses a different slice of data:

- The web application needs order ID, status, and total amount.
- The mobile application additionally needs update timestamps and delivery information.
- The Support service needs order ID, payment status, and customer ID.

The provider might change response structure, field rules, or error handling. That change might not affect one consumer yet break another. Testing the provider alone cannot prove all consumers can still use the API. Testing the consumer only with mocks also does not prove the real provider satisfies expectations.

CDC connects both sides through an automatically verifiable contract:

1. The consumer describes an interaction it needs and the outcome it expects.
2. Tooling generates a contract from the consumer-side tests.
3. The provider runs contract verification against its own implementation.
4. Verification results are tied to the consumer, provider, and contract versions.
5. Teams use compatibility evidence to decide whether a version can be deployed or released.

This approach detects certain compatibility issues early at service boundaries while allowing each team to maintain its own development cadence.

## 2. What Is a Consumer-Driven Contract?

**A Consumer** is a component that calls or consumes an API, event, or message provided by another component. **A Provider** is the component supplying that interface.

**A Consumer-driven contract** is an executable description of the interactions and outcomes a specific consumer needs from a provider. The contract is shaped by consumer needs rather than trying to describe every capability the provider could offer.

A contract may describe:

- Method, path, or message type.
- Required headers or metadata.
- Request data sent by the consumer.
- Response status or message type.
- Data fields the consumer needs to read and key constraints.
- Behavior when data is invalid, a resource does not exist, or access is denied.
- Initial conditions or states required for the interaction to occur.

A contract should focus on observable behavior at the boundary. It should not bind the consumer to internal provider implementation details such as class names, storage design, or database query order.

### 2.1. How Does Consumer-Driven Differ from Provider-Defined Schemas?

An API schema such as OpenAPI typically describes the interface published by the provider: endpoints, data structures, field types, and supported responses. It is a key artifact for API discovery and inspection.

CDC adds a complementary perspective: each consumer indicates the specific interactions and data slices it actually depends on. A general schema may allow many fields or variants, whereas a consumer contract highlights which parts must be protected so a specific consumer continues working.

Both approaches complement each other:

- Schemas or OpenAPI describe the API surface and general rules.
- CDC tests specific expectations of individual consumers.
- Provider tests verify internal provider logic and rules.
- Integration tests verify components working together in an environment with real dependencies.

CDC should not be treated as a replacement for API documentation or all integration testing.

## 3. How CDC Works

### 3.1. Consumer Side: Defining Expectations

The consumer starts from a real need. For example, an order detail screen calls:

~~~http
GET /orders/ORD-42
Accept: application/json
Authorization: Bearer <token>
~~~

The consumer needs a success response with order ID, status, and total amount. An example response could be:

~~~json
{
  "id": "ORD-42",
  "status": "PAID",
  "total": {
    "amount": 125000,
    "currency": "VND"
  }
}
~~~

The contract should describe the parts the consumer actually uses and meaningful rules. If the consumer only displays `id`, `status`, and `total`, do not assume unrelated fields must have fixed values. If the consumer needs `currency` to format money, that field must be explicitly expressed in expectations.

Consumer tests typically run against a mock provider created or configured by the contract tool. The mock provider returns responses matching the declared interaction. The consumer verifies it sends the right request and processes the response as expected.

The output of this step is a contract that can be shared with the provider. It proves the consumer was tested against a described interaction; it does not yet prove the real provider satisfies that interaction.

### 3.2. Provider Side: Verifying the Contract

The provider retrieves the published contract and runs those interactions against the provider implementation. Verification tools typically:

1. Set up the required state for an interaction.
2. Send the request or supply the message per the contract.
3. Receive the response or processing outcome from the real provider in the verification environment.
4. Compare the result against contract expectations.
5. Record which interactions passed or failed.

For example, the provider needs order `ORD-42` in `PAID` status before verifying the order detail response. This state can be created via a provider-state setup or dedicated fixture for the test environment.

Provider verification answers the question: "Does the current provider implementation satisfy the contract published by the consumer?" It does not prove every business flow or every provider variant is correct.

### 3.3. Sharing and Storing Results

In multi-team environments, contracts and verification results are usually stored in an accessible location, such as a contract broker or CI artifact repository. Traceable metadata includes:

- Consumer version or identifier.
- Provider version or identifier.
- Contract version.
- Branch, commit, or build that produced the result.
- Verification status and execution timestamp.
- Relevant environment or configuration.

Storing results lets teams know which version combinations have been verified compatible. Without version metadata, an old passing result could be mistaken for evidence on a new build.

## 4. Lifecycle of a Consumer-Driven Contract

~~~mermaid
flowchart TD
    A[Consumer identifies needed interaction] --> B[Write test with mock provider]
    B --> C[Generate and publish contract]
    C --> D[Provider retrieves contract]
    D --> E[Set up provider state]
    E --> F[Run provider verification]
    F --> G{Contract passed?}
    G -->|Yes| H[Store result by version]
    G -->|No| I[Investigate mismatch]
    I --> J[Agree on fix to consumer, provider, or contract]
    J --> B
    H --> K[Check pre-deployment compatibility]
    K --> L[Monitor post-release integration]
~~~

Steps can be automated in pipelines:

1. The consumer changes code or expectations and runs consumer contract tests.
2. A new contract is generated, validated, and published with version metadata.
3. The provider runs verification against supported consumer contracts.
4. Results are saved and the compatibility matrix is updated.
5. The pipeline or release process checks the version combination planned for deployment.
6. After deployment, teams monitor real-world errors and update contracts as needs change.

Provider verification does not have to run on every environment or at every step. Teams should place checks where they provide early enough feedback before incompatible versions enter service.

## 5. When Should CDC Be Chosen?

CDC is typically valuable when one or more of the following conditions apply:

- Consumers and providers are owned by different teams.
- Both sides deploy or release independently.
- One provider serves multiple consumers with differing needs.
- Inter-service integrations frequently cause compatibility failures.
- Full end-to-end environments are expensive, slow, or hard to keep stable.
- Teams need to know before deploying whether a new provider version is compatible with active consumers.
- APIs or messages represent critical contracts across service boundaries.

CDC is especially helpful in microservices architectures or distributed systems with multiple independent consumers. It can also apply to asynchronous communication, such as a producer emitting events and consumers processing events, provided teams have a way to describe and verify message contracts.

### 5.1. When May CDC Be Unnecessary?

CDC can add overhead if:

- Components are always developed and released together.
- There is only a simple single consumer and single provider, and direct integration tests are already fast and reliable.
- Interfaces are still changing constantly without stable boundaries for describing expectations.
- An external provider cannot verify contracts and the team lacks a test environment or alternative compatibility checks.
- The system lacks the capability to manage contract versions, results, and compatibility status.
- The cost of maintaining contracts outweighs the risk it reduces.

Do not adopt CDC just because the organization uses microservices. Identify a specific compatibility problem and evaluate whether contracts provide useful evidence.

## 6. Designing Good Contracts

### 6.1. Describe Only What the Consumer Actually Needs

An overly broad contract binds the provider to unnecessary details. If a consumer uses only a few fields, the contract should assert only the relevant fields and rules.

For example, if the consumer only needs `id`, `status`, and `total`, do not require every internal provider metadata field to be present or have fixed values. Nor should contracts assert JSON field ordering unless order carries protocol meaning.

Conversely, never omit truly important constraints. If the consumer needs `currency` to interpret `amount`, or needs `status` to belong to a specific set of values, those expectations must be explicitly stated.

### 6.2. Distinguish Required, Optional, and Unused Fields

The contract should accurately express:

- Fields that must be present.
- Fields that may be absent or null.
- Required data types and formats.
- Values or conditions the consumer can process.
- Fields the consumer does not depend on and need not constrain.

Distinguish "field absent," "field is null," and "field is empty" if the API defines them differently. This is a common source of compatibility failures.

### 6.3. Validate Semantics, Not Just Structure

A response can match a JSON schema while carrying wrong business meaning. For example:

- `status` is a string type but returns a status the consumer does not understand.
- `total.amount` is a number but is calculated incorrectly.
- A timestamp matches the format but uses the wrong time zone convention.
- The API returns `200` while the body indicates the transaction has not completed.

The contract needs to capture semantic rules the consumer relies on. However, complex business rules should receive deeper coverage in provider tests and integration tests rather than turning the contract into a duplicate of the entire business specification.

### 6.4. Include Error Responses When Needed

Consumers often need to handle cases such as:

- Resource not found.
- Invalid request data.
- Unauthorized access.
- Conflicts or invalid state.
- Rate limits.
- Service temporarily unavailable.

Not every consumer needs every error case. Choose responses the consumer actually handles or must guard against. For structured errors, the contract should specify the status code, error code, or data fields the consumer relies on.

## 7. Provider State and Test Data

**Provider state** describes the initial state a provider needs in order to execute a contract interaction. Examples: "order ORD-42 exists and is paid," "customer is active," or "product SKU has inventory."

Provider verification needs to prepare state independently for each interaction or interaction group. This keeps results repeatable and avoids dependence on execution order.

Principles for designing provider state:

- Describe necessary business preconditions, not unrelated internal implementation details.
- Create isolated, reproducible, and cleanable data.
- Do not depend on production data or real accounts.
- Do not assume a previous interaction created state for the next interaction.
- Control time, IDs, random data, and external dependencies.
- Ensure data contains no unnecessary personal information or secrets.

If provider state setup becomes overly complex, that may indicate the provider is hard to test or the contract covers too much behavior. Teams should consider building fixtures, test data builders, or dedicated state-setup APIs for the verification environment.

## 8. Managing Contract Changes and Compatibility

API changes do not always break compatibility. Teams must evaluate impact based on how consumers use the interface.

| Change | Common Compatibility Risk | How to Handle |
|---|---|---|
| Add optional response field | Usually compatible if consumers ignore unknown fields and schema permits | Verify consumers do not require closed structures; check serializers and schemas |
| Remove or rename used field | Can prevent consumers from parsing the response | Treat as breaking; provide a transition period or new version |
| Change data type | Can cause parse failures or alter meaning | Check all affected consumers; avoid direct type changes without a migration path |
| Add enum value | Consumers may fail to handle new values if assuming a closed set | Design consumers to handle unrecognized values; verify contract expectations |
| Change field meaning while keeping type | Easily causes semantic bugs missed by schemas | Treat as contract change; document semantics and test affected consumers |
| Change error code or error structure | Consumers may take the wrong handling branch | Verify error responses and update contracts before release |
| Change authentication or permissions | Can lock consumers out or inadvertently open access | Check header/credential contracts and add security and integration tests |

Do not assume every additive change is safe. A consumer may enforce strict schemas, decode enums against fixed sets, or rely on implicit behavior. Compatibility must be verified against real consumers and their data-processing behavior.

### 8.1. New Consumers and Legacy Consumers

Providers often need to support multiple consumer versions simultaneously during rollout. A new consumer may require a new field while an older consumer remains active. Before removing fields or altering behavior, the provider must know which consumers still depend on them.

A safe workflow typically includes:

1. Add new capabilities in a compatible manner.
2. Deploy the provider supporting both old and new behavior.
3. Update consumers to use the new capability.
4. Verify all still-supported consumer versions.
5. Monitor usage of the old capability.
6. Remove the old behavior only when no supported consumer depends on it and a clear migration plan exists.

### 8.2. Compatibility Matrix

With multiple consumers and providers, teams need to know which versions have been verified. A contract broker or CI system can store a matrix containing:

- Consumer and version or commit.
- Provider and version or build.
- Contract tested.
- Provider verification outcome.
- Environment, timestamp, and deployment status.
- Versions still under support.

The matrix helps answer: "Has this provider build been verified against all consumers that need support?" A passing result for one consumer is not enough to conclude the provider is compatible with all others.

## 9. Integrating CDC into CI/CD

CDC can be integrated as pipeline steps.

### 9.1. Consumer-Side Pipeline

- Run unit tests and consumer tests.
- Spin up a mock provider matching declared interactions.
- Verify the consumer sends valid requests and handles responses properly.
- Generate a versioned contract.
- Publish the contract with build or commit metadata.

If the consumer changes how it calls the API, the new contract must be published for provider verification. If only internal logic changes without affecting communication, the contract may remain unchanged.

### 9.2. Provider-Side Pipeline

- Fetch currently supported consumer contracts.
- Prepare provider state for each interaction.
- Run provider verification on the current build.
- Store results tied to provider and contract versions.
- Fail the build if critical expectations are unmet.

The provider must verify contracts of relevant consumers, not just one arbitrarily chosen application. In multi-consumer systems, define how supported versions are selected and how expired contracts are handled.

### 9.3. Pre-Deployment Gates

Before deploying a provider or consumer, the pipeline can inspect the compatibility matrix for the planned version combination. This prevents deploying a new provider while an active consumer is incompatible.

Clearly define:

- Which consumer versions must remain supported.
- Which verification results count as still valid.
- When a contract expires or can be retired.
- How to handle a consumer that cannot upgrade immediately.
- Who has authority to approve exceptions and residual risk.

Do not reuse an old passing result for a new build if source code, configuration, or contracts changed in ways affecting communication.

## 10. CDC for Asynchronous Communication and Messaging

CDC is not limited to HTTP request/response. In event-driven systems, producers emit messages and consumers subscribe to or process them. Contracts can describe:

- Event name or type.
- Schema and required fields.
- Meaning of each field.
- Important metadata, keys, partitions, or headers.
- Schema compatibility rules.
- Behavior when a consumer receives a new event version.
- Rules for duplicate handling, ordering, or retries if part of the communication contract.

For example, a producer emits `OrderPaid` with `orderId`, `paidAt`, and `amount`. An invoicing consumer needs `orderId` and `paidAt`; a revenue analytics consumer additionally needs `amount` and `currency`. Each consumer's contract can describe the data slice it depends on.

For asynchronous messages, provider verification must check that the producer can emit valid messages and consumers can process the contract. Add integration tests with a real or equivalent broker to verify routing, serialization, acknowledgements, retries, and configuration. CDC alone does not prove full message transport behavior.

## 11. Limitations of CDC

CDC focuses on communication at the boundary, so it cannot replace other forms of testing:

- **Does not prove all business logic is correct:** contracts only verify described interactions. Providers still need unit tests and business logic tests.
- **Does not prove production infrastructure works:** DNS, networking, TLS, secrets, permissions, configuration, and environment capacity must be tested separately.
- **Does not replace end-to-end testing:** flows spanning multiple services, UIs, and user workflows still require appropriate testing.
- **Does not automatically prove performance or load capacity:** dedicated performance and load tests are needed.
- **Does not replace security testing:** contracts may describe auth or permission responses, yet do not prove the system resists attacks.
- **Does not guarantee consumers handle all valid data:** consumer tests and provider verification must be designed with meaningful values, states, and edge cases.
- **Does not eliminate version governance:** stale contracts or missing metadata can yield false compatibility conclusions.

CDC is one layer of evidence within a testing strategy. Combine it with unit tests, schema validation, integration tests, end-to-end tests, non-functional testing, and monitoring.

## 12. Practical Example: Customer Profile Service

A platform has three consumers calling the Customer Profile API: a web app, a mobile app, and a customer care service. The provider wants to change how display names are stored and add a `preferredLanguage` field.

**Step 1 — Identify expectations:** The web app needs `customerId`, `displayName`, and profile status. The mobile app additionally needs `preferredLanguage`. The customer care service needs `customerId` and verification status.

**Step 2 — Create contracts:** each consumer describes its requests and the response fields it uses. Contracts do not require internal fields or provider metadata to remain fixed if the consumer does not depend on them.

**Step 3 — Verify provider:** the provider prepares representative profile states and runs the contracts. If the provider renames `displayName` to `name` without keeping the old field, verification detects that the web and mobile apps still require `displayName`.

**Step 4 — Plan transition:** the provider can add the new field first, roll out consumer updates in waves, monitor consumers still using the old field, and remove the old field only after supported versions have migrated.

**Step 5 — Supplement testing:** teams still run integration tests with the data store and security tests for profile access permissions. CDC protects each consumer's communication expectations while other checks verify data, security, and overall behavior.

## 13. Practical CDC Adoption Workflow

1. **Identify boundaries:** list consumers, providers, APIs, or message channels.
2. **Identify compatibility problems:** examine integration failures, independent changes, environment wait times, and consumer count.
3. **Evaluate fit:** weigh benefits against the cost of creating, storing, verifying, and managing contracts.
4. **Pick critical interactions:** start from flows consumers genuinely depend on, including critical error responses.
5. **Design minimal contracts:** describe requests, responses, data, and semantics that need protection; avoid over-constraining.
6. **Write consumer tests:** verify the consumer interacts accurately with the mock provider and generates contracts.
7. **Set up provider verification:** prepare provider state, run interactions against the provider implementation, and save results.
8. **Integrate into pipelines:** publish contracts, verify versions, and check compatibility before deployment.
9. **Manage changes:** update contracts when consumer expectations change; agree on roadmaps for breaking changes.
10. **Review effectiveness:** track compatibility bugs, feedback speed, maintenance cost, and post-release escapes.

Start with a service boundary that has clear compatibility pain. Once value is demonstrated, expand to other consumers/providers based on risk and need.

## 14. Common Pitfalls

- **Treating consumer tests with a mock provider as proof the provider works properly:** provider verification is needed to confirm the real implementation meets the contract.
- **Describing every provider capability in the contract:** produces large, brittle contracts that fail to reflect real consumer needs.
- **Checking only JSON structure:** misses semantics, status values, and critical error behavior.
- **Using environment-dependent provider state data:** yields non-repeatable, hard-to-diagnose results.
- **Verifying only the latest consumer:** risks breaking older consumers still under support.
- **Failing to tie results to versions:** allows stale passing results to be misapplied to new builds.
- **Assuming all additive changes are safe:** consumers may enforce strict enums or schemas.
- **Using CDC instead of integration tests:** misses network configuration, brokers, databases, authentication, and environment setup.
- **Having no retirement process for old contracts:** creates maintenance burden and clutters the compatibility matrix.
- **Unclear ownership:** consumers and providers are unsure who updates contracts, fixes failures, or approves exceptions.

## 15. Pre-Adoption CDC Checklist

- [ ] Clear consumer/provider boundaries exist.
- [ ] There are compatibility challenges or independent release needs that CDC addresses.
- [ ] Consumers can identify the interactions and data they actually need.
- [ ] Contracts describe requests, responses, errors, and important semantics.
- [ ] Consumer tests run against a mock provider and produce traceable contracts.
- [ ] Provider verification runs against the provider implementation with reproducible provider state.
- [ ] Results are linked to consumer, provider, and contract versions.
- [ ] Supported consumers are included in compatibility verification.
- [ ] Processes exist for changing, expiring, and retiring contracts.
- [ ] Integration tests and other checks cover risks outside CDC's scope.
- [ ] Pipelines enforce clear conditions to block deployment or handle exceptions.
- [ ] Contract owners and failure-handling workflows are established.

## Conclusion

Consumer-driven contract testing is appropriate when consumers and providers have clear boundaries, change independently, and need compatibility protection. Consumers describe the interactions they truly need; providers verify their implementations satisfy those expectations; pipelines store versioned results to inform deployment decisions. Contracts should remain small, behavior-focused, and managed alongside the service lifecycle. CDC complements unit tests, schema validation, integration tests, and end-to-end tests; choosing to adopt it should be grounded in the actual risks and benefits of each boundary.
