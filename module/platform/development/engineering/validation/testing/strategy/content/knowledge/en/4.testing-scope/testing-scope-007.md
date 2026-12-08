# Identifying Components Tested Directly vs. Components Validated via Contracts

In a system composed of multiple services, libraries, and external platforms, the testing team must clearly determine which parts require direct testing and which should be verified through communication contracts. This decision focuses testing on logic the team owns while controlling risks at boundaries between components.

Testing a component directly means actively verifying the behavior of that component itself within what the team can control: inputs, state, processing, outputs, and error cases. Validating via contracts means verifying that communicating parties adhere to agreed rules for interfaces and observable behavior, such as message structure, data types, response codes, field semantics, and error handling.

This is a decision about testing scope and responsibility. A good contract helps verify compatibility between components, yet does not by itself prove the entire integrated system works properly. For critical risks that contracts cannot describe or verify, the team still needs integration testing, testing in test environments, or selective end-to-end checks.

## 1. Understanding Component Boundaries in a System

A component is a unit with relatively clear responsibilities in the architecture, such as a class, module, library, service, integration adapter, database, or external system. A component typically collaborates with other components through interfaces:

- Calling functions or methods within the same process.
- Sending HTTP/gRPC requests and receiving responses.
- Sending or receiving messages via queues or event streams.
- Reading and writing data through a database or storage layer.
- Calling third-party provider APIs.

The testing boundary is the point at which the team defines the responsibilities of the component under test and how collaborators are represented. In a unit test, the boundary may surround a single class or function. In service testing, the boundary may surround an API and the internal components the team wants to verify together.

Three roles must be distinguished:

- **Component under test (SUT — System Under Test):** the component whose behavior the test aims to draw conclusions about.
- **Collaborator:** a component used by the SUT to complete its work, such as a data store, pricing service, or payment gateway.
- **Contract:** the set of rules communicating parties must follow. A contract can describe the structure, protocol, and semantics of interactions.

For example, `CheckoutService` may be the SUT. It calls `InventoryClient` to reserve stock and `PaymentClient` to create payments. The team can directly test order total calculation and state transition rules inside `CheckoutService`, while verifying that requests sent to the inventory service and payment gateway conform to their respective contracts.

## 2. When Should a Component Be Tested Directly?

Prioritize direct testing when the team owns the source code, controls deployment, or needs to validate the component's internal logic. Common questions include:

- Given the same inputs and initial state, does the component produce the right result?
- Are business rules, calculations, decisions, and state transitions accurate?
- Are boundary values, invalid data, and exception cases handled properly?
- When collaborators fail, does the component preserve data invariants and exhibit proper recovery behavior?
- Do changes in the component break previously validated behaviors?

Direct testing usually fits:

1. **Team-owned business logic:** price calculation, discount application, eligibility checks, application-level authorization, and state transitions.
2. **Orchestration rules:** service call ordering, retry decisions, timeout handling, duplicate prevention, and transaction compensation.
3. **Team-written adapters or converters:** mapping internal models to external requests, parsing responses, and translating errors into application error types.
4. **Internal data processing:** validation, normalization, transformation, filtering, and invariant checks.
5. **Integrations with infrastructure controlled by the team:** queries, transactions, migrations, or storage behaviors needing verification against real technology in a test environment.

Direct testing does not necessarily mean testing every implementation detail. Verify observable behavior and key invariants. If tests depend too heavily on internal structure, refactoring code can break tests even when behavior remains correct.

## 3. When Should Verification Happen via Contracts?

Contract verification fits when a component communicates with another party across a defined interface, especially when the team does not own or control the other party's implementation. The goal is to confirm both sides understand the interface the same way.

Commonly suitable situations include:

- Services owned and independently released by another team.
- Third-party provider APIs such as payment, identity, shipping, or notifications.
- Messages exchanged over brokers, event buses, or queues between services.
- Libraries or platforms integrated via a public, versioned interface.
- Multiple applications or services needing compatibility with the same schema or protocol.

A contract should specify what the caller is allowed to send, what the provider must return, and the meaning of each case. Depending on the interface, a contract may include:

- Addresses, methods, operation names, or message types.
- Field names, data types, formats, required fields, and optional fields.
- Validation rules and value constraints.
- Status codes, response structures, and error semantics.
- Authentication mechanisms, access permissions, and required headers.
- Versioning compatibility rules, extension fields, and handling of unknown data.
- Operation semantics such as safe retries (idempotency), message ordering, delivery acknowledgments, or retry behavior if agreed upon by parties.

Contracts can be expressed using OpenAPI for HTTP APIs, AsyncAPI or schemas for asynchronous messages, IDLs for gRPC, data schemas, interface documentation, or contract test suites. Documentation is useful only when kept synchronized with actual behavior and backed by verification mechanisms.

## 4. Distinguishing Contract Testing from Testing with Mocks

Mocks, stubs, and fakes are test doubles used to control collaborators during a test. They help produce deterministic responses, simulate failures, and verify how the SUT reacts. However, a mock returning what the test expects does not prove the real service will return that data.

For example, tests for `CheckoutService` might use a mock `PaymentClient` to simulate successful, declined, or timed-out payments. This test reveals how `CheckoutService` handles each scenario. It does not verify whether the payment provider's API actually uses those exact field names, response codes, or error rules.

Contract testing adds evidence at the communication boundary:

- **Consumer side:** defines the interactions the consumer actually needs and verifies that the client sends requests and reads responses according to the contract.
- **Provider side:** verifies that the provider's version can satisfy the interactions and rules published in the contract.

In consumer-driven contract testing, the consumer records the critical interactions it depends on. The contract is shared with the provider; the provider runs contract verification tests against its own version. This catches breaking changes before parties deploy independently.

Mocks can be generated from contracts to test consumers. However, tests that only verify mocks match the contract do not prove the real provider complies. Provider-side verification is needed—or, if provider access is unavailable, clearly state limitations and add appropriate checks.

## 5. Selecting Scope by Ownership and Risk

Do not decide based solely on "internal" versus "external" labels. Consider ownership, controllability, criticality, and the type of evidence required.

| Question | If the answer is yes | Typically suitable testing direction |
| --- | --- | --- |
| Does the team own and can it modify the component's logic? | Can define internal behavior and fix discrepancies when found | Test logic and boundary cases directly |
| Does the component talk to another party via a stable interface? | Can define requirements and commitments at the boundary | Verify contracts on consumer and provider sides where possible |
| Does the team lack control over the provider's implementation? | Cannot inspect internals or modify the provider's code | Test contract usage, adapters, and sandbox interactions when needed |
| Does risk depend on multiple components acting together? | Individual contracts cannot prove combined flows | Add selective integration or end-to-end tests |
| Does infrastructure have semantics not fully captured by API contracts? | Potential risks around transactions, ordering, durability, or consistency | Integration test with real infrastructure in a test environment |

You can follow this process to define scope:

1. **Map components:** list components participating in the business flow, owners, interfaces, and dependencies.
2. **Select components holding responsibility:** identify where logic or decisions requiring verification live. These components are direct test objects.
3. **Define communication boundaries:** for each collaborator, record protocol, schema, version, and critical semantics.
4. **Assess control:** determine whether the team can run provider code, change configs, access a sandbox, or rely only on public documentation.
5. **Link risks to evidence:** choose direct tests for owned logic, contract tests for communication, and integration tests for cross-boundary risks.
6. **Explicitly note unverified areas:** list interfaces lacking contracts, unverified providers, or behaviors tested only in simulated environments.

## 6. Example: Splitting Testing Scope for a Checkout Flow

Suppose an online store has the following components:

- `CheckoutService`: calculates totals, orchestrates ordering, and updates order status.
- `PaymentAdapter`: converts internal payment models into payment gateway requests.
- `Payment Provider`: payment service operated by an external company.
- `OrderRepository`: saves orders and transaction states in a team-managed database.
- `Notification Provider`: email or messaging service operated by a vendor.

Scope can be divided as follows:

| Component | Ownership | Direct testing | Contract or integration verification |
| --- | --- | --- | --- |
| `CheckoutService` | Store team | Pricing, promo application, state transitions, success/failure/timeout handling, retry decisions | Use test-double clients to simulate defined responses; verify client contracts separately |
| `PaymentAdapter` | Store team | Mapping amount, currency, order ID, idempotency key; parsing responses and translating errors | Verify requests/responses against Payment Provider contract; use sandbox for critical flows if available |
| `Payment Provider` | Third party | Do not directly test the provider's internal logic | Verify against public docs/contracts; sandbox or limited integration checks; monitor operational changes and errors |
| `OrderRepository` and database | Store team controls code and test environment | Test query logic, mappings, and storage rules | Integration test with a real database to verify transactions, constraints, migrations, and consistency |
| `Notification Provider` | Third party | Directly test the notification adapter and how the app handles errors | Verify schema, auth, response codes, and delivery semantics per contract; sandbox for flow checks if risk requires |

For instance, when `Payment Provider` returns a timeout, `CheckoutService` must preserve an undetermined transaction state and avoid blindly creating a new payment. This decision can be tested directly using a mock client. At the same time, the contract must clarify request identification, safe retries, response codes, and status polling if supported by the provider. A sandbox test can verify the real flow, though sandbox limits relative to production must still be documented.

For `OrderRepository`, a mock can confirm `CheckoutService` calls save. Yet a mock cannot prove the database properly enforces transactions or constraints. Because the team controls the database environment, integration testing with real technology is required for those risks.

## 7. Example of API Contract Content

Suppose the application needs to call a payment creation operation. An illustrative contract might specify:

```yaml
operation: createPayment
method: POST
path: /payments
request:
  headers:
    Idempotency-Key: required string
  body:
    orderId: required string
    amount: required integer
    currency: required string
responses:
  201:
    body:
      paymentId: required string
      status: required enum [pending, authorized]
  400:
    meaning: request is invalid
  409:
    meaning: request conflicts with an existing operation
  503:
    meaning: provider is temporarily unavailable
```

This is only a format example, not an actual contract of a specific provider. In practice, both sides must agree on currency units, rounding rules, status representations, meanings of each error code, and conditions for retrying requests.

A contract test suite should verify at least:

- Valid requests contain all required fields with accurate types and formats.
- Invalid or missing fields are handled according to agreed rules.
- Success responses have the right structure and semantics.
- Error responses map accurately without losing information required for handling.
- Extension fields or fields unknown to the consumer are handled compatibly per rules.
- Duplicate submissions, timeouts, and status queries conform to committed semantics if part of the contract.

Schema checks alone verify data types but do not always verify business semantics. For instance, `amount` being an integer does not specify whether the unit is dollars or cents. Contracts must describe units and interpretation rules.

## 8. Contracts for Asynchronous Communication

With queues and events, senders and receivers do not call each other directly yet still depend on message structure and semantics. Event contracts should define:

- Event name and schema version.
- Identifier fields, emission timestamps, and related entities.
- Required fields, data types, units, and compatibility rules.
- Meaning of each status and event emission conditions.
- Rules for duplicate event handling, ordering, retries, and dead-letter error messages if committed by the system.

For example, `OrderPaid` might contain `eventId`, `orderId`, `paidAt`, `amount`, and `currency`. Consumers must verify they accept the right schema and process events per agreed semantics. Producers must verify emitted messages conform to the contract. If event ordering or at-least-once delivery is a platform characteristic, the team also needs to test duplicate and out-of-order handling on the consumer side.

Event schema testing does not by itself verify that the broker durably stores messages, routes configurations properly, or guarantees expected ordering. Platform-dependent properties must be verified with appropriate integration tests.

## 9. Limitations of Contract Verification

Contracts create clear, automatically verifiable boundaries, but they only cover what is explicitly specified. Key limitations include:

- **Does not prove provider internal logic:** contracts show the provider satisfies the published interface, not that internal algorithms are optimal or bug-free.
- **Does not prove entire cross-system flows:** individual APIs may comply with contracts while multi-call chains still fail due to configuration, ordering, or shared state.
- **Does not cover all operational conditions:** latency, network drops, rate limits, certificate expirations, deployment regions, and infrastructure failures may need dedicated tests.
- **Does not guarantee production data matches test data:** real data may differ in scale, distribution, and edge cases.
- **Can become stale:** outdated contracts or contracts unverified in release pipelines create a false sense of security.
- **Can lack semantics:** type-valid schemas can still misinterpret units, time zones, statuses, or business rules.

For third-party providers, teams usually cannot run provider-side test suites on production systems. Instead, combine official documentation, adapter tests, sandboxes, version compatibility checks, monitoring, and change-handling processes. Reports must clearly state what was verified directly and what relies on provider commitments.

## 10. Common Mistakes When Dividing Scope

- **Directly testing unowned parts:** attempting to test internal third-party service logic without source code or control, leading to claims beyond evidence.
- **Using only mocks and calling it contract testing:** mocks returning team-defined responses do not prove the real provider conforms to the interface.
- **Checking only schemas:** ignoring field semantics, error rules, versioning, and retry behavior.
- **Skipping the team's own adapters:** assuming having a provider contract suffices while consumer mapping and error-handling code can still be buggy.
- **Skipping real infrastructure tests:** mocking databases or brokers and concluding transactions, durability, and ordering are verified.
- **Repeating the exact same test at every layer:** increasing runtime and maintenance cost without adding new evidence.
- **Failing to state limitations:** reporting "integration succeeded" when running only against mocks or sandboxes without stating conditions.

To avoid these mistakes, each test should clearly answer which component is the SUT, which collaborators are substituted, which contract is verified, which environment is used, and which risks remain uncovered.

## 11. Scope Definition Checklist

Before finalizing a testing strategy for a flow, check:

- [ ] Components and their owners are listed.
- [ ] The component responsible for each business rule is identified.
- [ ] Components for direct testing and behaviors to verify are selected.
- [ ] Communication boundaries and corresponding contracts are defined.
- [ ] Mock-based tests are distinguished from genuine contract tests.
- [ ] Verification methods for consumer and provider sides are defined.
- [ ] Integration tests are added for risks not expressible via contracts.
- [ ] Limitations of sandboxes, mocks, documentation, and environments are recorded.
- [ ] A mechanism exists to detect breaking contract changes before deployment.

## 12. Key Takeaways

- Direct testing suits logic and behaviors owned or controlled by the team.
- Contract verification suits communication boundaries between components, especially when another team or third party manages the provider.
- Mocks control collaborators in consumer tests; they do not automatically prove the real provider complies with the contract.
- Contracts must describe both structure and critical semantics such as errors, units, statuses, idempotency, and versioning.
- Integration testing remains necessary for cross-component risks or dependencies on real infrastructure.
- Testing scope must clearly state existing evidence and unverified parts.

## Self-Check Questions

1. Distinguish between component under test, collaborator, and communication contract.
2. Why does testing `CheckoutService` with a mock `PaymentClient` not prove the external payment gateway complies with the API?
3. Another service is owned and independently released by an internal team. How would you combine direct testing and contract testing?
4. When is integration testing with a real database or broker needed even when interface contracts exist?
5. Choose a business flow in your system and list components, owners, behaviors to test directly, and contracts to verify.
6. If a third-party provider only supplies a sandbox and API documentation, what evidence limitations must the test report state?
