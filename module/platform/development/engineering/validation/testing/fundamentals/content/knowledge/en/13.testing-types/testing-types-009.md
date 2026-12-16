# Contract Testing Between Providers and Consumers

## Learning Objectives

After this lesson, learners can:

1. Explain what a communication contract is and why agreements between an interface provider and consumer must be verified.
2. Distinguish contract testing from component, integration, system, API, and end-to-end testing.
3. Identify the roles of consumer, provider, contract, interaction, provider state, and contract verification.
4. Design contract examples for synchronous APIs and asynchronous messages/events.
5. Detect compatibility-breaking changes, evaluate versioning, and integrate contract checks into CI/CD pipelines.
6. Understand the limits of contract testing and combine it with other test levels based on risk.

## 1. Why Do Two Systems Need an Agreed Contract?

A retail application may call an inventory service to check and reserve stock before creating an order. The retail app team expects the inventory service to return an `availableQuantity` field. Meanwhile, the inventory team renames the field to `available` thinking it reads cleaner. Both teams run their own unit/isolated tests and see green builds, yet when the two versions connect, the retail app fails to parse the data as expected.

This is a communication boundary failure. The consumer must know what data to send; the provider must know what to accept and return. Both sides must align on:

- Endpoint address, method, and communication format.
- Required fields, optional fields, data types, and valid values.
- Business meaning of each field and status.
- Status codes, error structures, and exception handling.
- Authentication, identification, versioning, and compatibility rules.
- Handling of timeouts, retries, duplicate messages, or out-of-order events.

**Contract testing** checks whether providers and consumers adhere to the communication agreement they depend upon. The goal is catching boundary mismatches early, before bugs only surface when deploying the full system.

Contracts may take the form of API docs, event schemas, protocol specs, or machine-readable, executable interaction suites. Value does not come from sharing a schema file on paper; what matters is testing the interactions actually used and ensuring changes on one side do not break the other.

## 2. Running Scenario: Order Service Consuming Inventory Service

Let us use a hypothetical e-commerce system:

- **Order Service** is the **consumer**, checking and reserving product quantities before confirming orders.
- **Inventory Service** is the **provider**, managing sellable quantities and handling reservation requests.
- Both services communicate via HTTP API.

Illustrative business rules:

| Code | Rule |
| --- | --- |
| BR-01 | A reservation request must include product SKU, a positive integer quantity, and a request identifier. |
| BR-02 | Reserve stock only if the product exists and available quantity covers the requested amount at processing time. |
| BR-03 | Successful reservation returns a unique reservation ID and reserved quantity. |
| BR-04 | If stock is insufficient, provider returns out-of-stock per contract; do not create partial reservations if policy forbids it. |
| BR-05 | Resubmitting the same request identifier must not create duplicate reservations. |

This example separates three questions:

1. Does Order Service send properly formatted requests and handle responses as it expects?
2. Does Inventory Service fulfill the agreed requests and responses?
3. When both services run together in an integration environment, does the full reservation-and-ordering flow behave properly?

Contract testing focuses on the first two questions at the communication boundary. The third question still requires appropriate integration or system testing.

## 3. Components of a Contract

### 3.1. Consumer and Provider

- **Consumer:** the component calling an API, subscribing to events, or reading data from an interface exposed by another component.
- **Provider:** the component implementing the interface and responsible for honoring committed interactions.

A single service can act as both consumer and provider. For example, Order Service consumes the Inventory API while providing an order-lookup API to the web app.

Never assign roles solely by team name or product name. Determine roles per interface and communication direction. For a given API, the sender of requests is the consumer and the receiver returning responses is the provider.

### 3.2. Contract and Interaction

A **contract** is the agreement on how two parties communicate. An **interaction** is a concrete exchange case captured in the contract, usually comprising:

- State or preconditions required on the provider side before receiving the request.
- Request sent by the consumer.
- Response or message expected by the consumer.
- Relevant fields, types, headers, status codes, and meaningful content.

A useful contract does not need to document every capability of the provider. It should accurately describe the interactions the consumer actually relies upon, including happy paths and key error paths.

### 3.3. Provider State

**Provider state** describes the data state or conditions needed on the provider before verifying an interaction. Examples:

- Product `SKU-100` exists with 8 units available.
- Product `SKU-200` exists with only 1 unit left.
- Product `SKU-404` does not exist.
- Request ID `REQ-900` was already processed previously.

Provider states enable repeatable checks. During verification, the provider must prepare the exact state prior to each interaction rather than relying on leftover state from earlier runs.

### 3.4. Consumer Expectation

A consumer expectation captures what the consumer genuinely needs from the provider. For instance, Order Service may only care about:

- Reservation ID.
- Product SKU.
- Reserved quantity.
- Reservation status.

If the provider returns a dozen extra internal fields Order Service ignores, those fields need not become rigid dependencies in a consumer-driven contract. However, mandatory fields dictated by shared policies or security constraints must still be checked against authoritative sources.

## 4. HTTP Contract Example Between Order Service and Inventory Service

### 4.1. Successful Interaction

Suppose the provider exposes a reservation endpoint:

~~~http
POST /v1/reservations
Content-Type: application/json
X-Request-Id: REQ-1001

{
  "sku": "SKU-100",
  "quantity": 2
}
~~~

When the product exists with enough stock, the provider returns:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "RSV-7001",
  "sku": "SKU-100",
  "reservedQuantity": 2,
  "status": "RESERVED"
}
~~~

The consumer depends on:

- Request using `POST` and the exact contract path.
- Body containing SKU and quantity.
- Success response containing reservation ID, SKU, quantity, and status.
- Provider-confirmed quantity aligning with the request.
- `RESERVED` status signifying the reservation was recorded per rules.

Checking valid JSON syntax alone is insufficient. For example, a response containing `reservedQuantity` with a negative value or wrong status still violates the semantic contract.

### 4.2. Out-of-Stock Interaction

When `SKU-200` has only one unit remaining while the consumer requests two, the illustrative contract specifies:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "errorCode": "INSUFFICIENT_STOCK",
  "message": "Requested quantity is not available",
  "sku": "SKU-200",
  "availableQuantity": 1
}
~~~

The consumer relies on a stable error code to decide behavior—such as aborting order confirmation and showing a clear message. Human-readable `message` text or logs may vary or get localized; branching consumer logic on prose strings makes contracts fragile. Use stable error codes or structured error fields.

### 4.3. Invalid Data Interaction

If quantity is zero or negative, the provider may return a validation error per contract:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "errorCode": "INVALID_QUANTITY",
  "field": "quantity"
}
~~~

Contracts must clarify which status codes denote malformed data vs. business rule violations, and which codes consumers handle. Avoid letting one side emit `400` while the other expects only `422` without agreement.

## 5. Consumer-Driven Contract Testing

### 5.1. Core Idea

**Consumer-driven contract testing (CDCT)** starts from consumer needs. The consumer describes the interactions it needs the provider to support; these interactions are saved as a contract and verified against the provider.

General workflow:

1. Consumer defines the requests/responses it actually uses.
2. Consumer generates a contract from its expectations and corresponding provider states.
3. Contract is published to a shared location accessible by both teams, tagged with version or build metadata.
4. Provider executes verification proving its implementation satisfies every interaction.
5. Verification results are published so consumers and deployment pipelines can check compatibility.

~~~mermaid
sequenceDiagram
    participant C as Order Service (Consumer)
    participant B as Contract Broker / Registry
    participant P as Inventory Service (Provider)
    C->>C: Define expected requests and responses
    C->>B: Publish contract tagged with consumer version
    P->>B: Fetch contracts to verify
    P->>P: Set up provider state
    P->>P: Replay interactions and assert responses
    P->>B: Publish verification results
    B-->>C: Report which provider versions are compatible
~~~

This diagram illustrates a typical flow using a contract broker or registry. Small teams can store contracts in version control and run verification in CI without hosting a dedicated broker. Tooling varies by stack; the core rule is binding contracts and verification outcomes to exact consumer/provider versions.

### 5.2. Why Start from the Consumer?

Providers often expose more fields and capabilities than any one consumer needs. If a contract locks down the provider's entire implementation, unrelated internal refactoring can falsely break consumers.

CDCT focuses strictly on what consumers actually depend on. For example, Order Service uses `reservationId` and `status`, ignoring internal warehouse notes. If the provider alters an unused field, this consumer's contract remains intact.

However, consumer-driven does not mean consumers dictate every business rule unilaterally. Providers must still uphold global requirements, security controls, limits, and organization-wide semantics.

### 5.3. Consumer Tests Do Not Replace Provider Verification

A consumer can spin up a mock server from the contract and see all its tests PASS. That proves the consumer sends and parses payloads consistent with the mock contract—not that the real provider implements the contract accurately.

Provider verification runs the contracted interactions against the real provider implementation under matching provider states, comparing actual responses to the contract. Both sides must participate:

- Consumer tests verify expectations and how the interface is consumed.
- Provider verification confirms the implementation delivers the published expectations.

Running consumer tests alone lets mocks stay green while the real provider renames fields or error codes. Running only provider-written tests risks overlooking how consumers actually call the API.

## 6. Provider Verification: Setup and Execution

### 6.1. Preparing Provider State

Each interaction needs clear input preconditions. Examples:

| Provider State | Seeded Data | Interaction |
| --- | --- | --- |
| SKU-100 has 8 units | Product exists, available quantity = 8 | Reserve 2 units successfully |
| SKU-200 has 1 unit | Product exists, available quantity = 1 | Request for 2 units rejected |
| SKU-404 does not exist | No product record exists | Reservation rejected with agreed error code |
| REQ-1001 already processed | Request ID linked to prior reservation | Resubmit same ID, return prior result |

State setup must be isolated and repeatable. If an interaction mutates stock quantities, subsequent setup must reset data cleanly. Never let one interaction's side effects alter the expectations of the next.

### 6.2. Verifying Requests and Responses

Provider verification typically checks:

- Request accepted per HTTP method, path, headers, and schema.
- Response carries expected status code and structure.
- Required fields exist with matching types.
- Values satisfy defined conditions or matchers.
- Error codes and business states align.
- Provider preserves contract semantics.

Do not over-constrain dynamic values allowed to vary. For example, reservation IDs may change on each run; the contract should assert a non-empty string or valid pattern rather than hardcoding `RSV-7001`. Conversely, SKU and reserved quantity should match request rules strictly.

### 6.3. Provider State Is Not a Test Hack

Provider state should set up genuine business state recognized by the provider. Avoid setups that stub out canned responses matching the contract while bypassing actual provider logic. If every provider state merely returns hardcoded responses, verification tests nothing about the real implementation.

You can use fixtures, factories, test-admin hooks, or seed scripts in test environments—provided they:

- Never touch production data.
- Reset or isolate cleanly between interactions.
- Do not bypass the provider logic under test.
- Never expose secrets or personal data.

## 7. Contract Testing for Asynchronous APIs and Events

Communication is not always synchronous HTTP request/response. Systems also exchange data via message brokers, event buses, queues, or webhooks.

### 7.1. Event Contracts

Example event emitted by Inventory Service when stock is reserved:

~~~json
{
  "eventType": "StockReserved",
  "eventVersion": 1,
  "eventId": "EVT-501",
  "occurredAt": "2026-12-14T10:00:00+07:00",
  "data": {
    "reservationId": "RSV-7001",
    "sku": "SKU-100",
    "quantity": 2
  }
}
~~~

Consumers need to know:

- Event name and version.
- Event identifier and timestamp fields.
- Payload structure, field types, and required attributes.
- Meaning and units of each field.
- Whether consumers may receive duplicate or out-of-order events.
- Compatibility rules when adding, removing, or modifying fields.

Event contract tests verify that the publisher emits compliant structure and semantics, and that the consumer parses, deserializes, and handles payloads per contract. With message queues, note that events may arrive at least once, get redelivered, or arrive late; consumers typically must handle idempotency.

### 7.2. Distinguishing Schema from Semantics

A schema confirms `quantity` is an integer, yet schema alone does not prove `quantity` is positive, does not exceed reserved stock, or carries accurate business meaning.

Examples:

- Schema: `quantity` is an integer.
- Semantic rule: `quantity` must be greater than 0.
- Correlation rule: `quantity` in the event must match the successfully reserved quantity.
- Identity rule: duplicate `eventId` must not trigger duplicate business effects.

Good contract testing covers the semantics consumers genuinely depend on, not merely checking whether JSON/XML/Avro/Protobuf parses.

### 7.3. Webhooks Are Contract Interfaces Too

When a payment gateway sends webhooks to Order Service, the gateway is the webhook provider and Order Service is the consumer. The contract must clarify:

- Payment event structure.
- Transaction ID, order ID, status, and timestamp.
- Signature or origin verification rules.
- Response/acknowledgment codes expected from the consumer.
- Behavior on duplicate, out-of-order, or retried webhooks after timeouts.

Contract tests check payloads and consumer parsing/reconciliation, while actual signature cryptography, certificates, and transport security require dedicated complementary testing.

## 8. Contract Changes and Compatibility

### 8.1. Breaking vs. Non-Breaking Changes

A change breaks consumers if previously valid interactions stop working. Examples:

| Change | Compatibility Risk |
| --- | --- |
| Deleting a required field used by consumer | **Breaking** |
| Renaming a response field | **Breaking** for consumers relying on old name |
| Changing `quantity` type from number to string | **Breaking** for consumers expecting numeric type |
| Changing meaning of `status` while keeping field name | **Semantically breaking** despite identical schema |
| Adding an optional field ignored by old consumers | Usually non-breaking if consumers tolerate extra fields |
| Adding a new enum value | Can break consumers assuming a closed value set |
| Changing an error code handled by consumer | Potentially breaking |
| Raising quantity limits without changing structure | Needs semantic and business policy review |

Never rely solely on schema validity to declare a change compatible. Consumers may encode assumptions about values, ordering, state, or business rules.

### 8.2. Safe Change Rollout Strategy

A common rollout sequence:

1. Add the new field as optional or with safe defaults.
2. Deploy consumers capable of reading both old and new formats.
3. Deploy the provider emitting the new field.
4. Monitor consumer adoption until migration completes.
5. Remove the legacy field only when no active consumers depend on it and removal is approved.

This is the expand-and-contract pattern. Not every change fits it verbatim; semantic or policy shifts may require a new API version and explicit migration plan.

### 8.3. Consumer Versions and Provider Versions

Where multiple consumers exist, a new provider release may need to remain compatible with several live consumer versions. Thus, contract verification results must bind to:

- Consumer version or build generating the contract.
- Provider version or build verified.
- Corresponding branch, commit, or artifact.
- Verification status and timestamp.
- Relevant provider states and configurations.

Writing "contract passed" without identifying which contract, provider, and builds ran offers little value for release decisions.

## 9. Team Workflow for Contract Testing

### 9.1. Step 1 — Map Boundaries and Consumers

Inventory component interfaces. For each interface, identify:

- Who sends requests/messages?
- Who receives and processes them?
- Which fields or behaviors does the consumer use?
- What does the provider guarantee?
- Which interfaces carry high risk or frequent change?

One provider can serve multiple consumers, each depending on a different subset of interactions; never assume all consumers use the exact same contract.

### 9.2. Step 2 — Build Representative Interactions

Select interactions matching real usage and risks:

- Normal success.
- Invalid inputs.
- Resource not found.
- Insufficient stock or state conflicts.
- Timeouts, retries, and duplicate requests.
- Optional fields or key enum values.

No need to enumerate every input combination outside consumer use or risk, yet never omit error branches the consumer handles.

### 9.3. Step 3 — Consumer Generates Contracts

Consumer specifies expected requests and responses. Store contracts alongside source code or in a versioned registry. Consumer contract tests should run automatically so API usage changes immediately update contracts.

### 9.4. Step 4 — Provider Verifies Contracts

Provider fetches contracts and prepares provider states, then executes every interaction against its real implementation and compares results. When failures happen, diagnose whether:

- Provider introduced an incompatible change.
- Consumer wrote inaccurate or overly strict expectations.
- Provider state setup was wrong.
- Contract is stale and no longer reflects real usage.
- Verification environment failed.

Never blindly edit contracts just to turn pipelines green without confirming the change aligns with policy.

### 9.5. Step 5 — Publish Results and Enforce in CI/CD

Pipelines can execute:

1. Consumer tests generating/publishing contracts.
2. Provider verification against all supported contracts.
3. Cross-version compatibility matrix checks.
4. Deployment gates permitting release only when required version pairs verify cleanly or carry approved exceptions.

Results must be stored and queryable. With a broker, pipelines can inspect compatibility matrices to verify a candidate provider build satisfies live consumers before deploying.

### 9.6. Illustrative Pipeline Diagram

~~~mermaid
flowchart TD
    A["Consumer changes API usage"] --> B["Run consumer contract tests"]
    B --> C{"Consumer expectations valid?"}
    C -->|"No"| D["Fix consumer tests or clarify requirements"]
    D --> B
    C -->|"Yes"| E["Publish contract"]
    E --> F["Provider fetches contract"]
    F --> G["Prepare provider state"]
    G --> H["Run provider verification"]
    H --> I{"All interactions pass?"}
    I -->|"No"| J["Investigate provider, contract, or state"]
    I -->|"Yes"| K["Publish compatibility results"]
    K --> L["Check version matrix before deployment"]
~~~

## 10. How Contract Testing Differs from Other Test Types

| Test Type | Primary Focus | What Contract Testing Adds |
| --- | --- | --- |
| Unit / component testing | Internal logic of one component | Checks how the component consumes or exposes interfaces to peers. |
| API testing | Endpoint behavior, status codes, data, and API rules | Focuses on interactions consumers actually rely on and verifies both sides. |
| Integration testing | Running components wired together in live interaction | Catches contract drift early without booting full stacks for every exchange. |
| System testing | End-to-end system behavior per requirements | Does not replace full user journey, real data, config, and dependency checks. |
| End-to-end testing | User flows spanning many components | Adds fast, focused verification right at communication boundaries. |
| Schema validation | Structural and data-type conformance | Contracts also cover interactions, semantics, states, and consumer/provider expectations. |

### 10.1. Contract Tests Are Not Mere Schema Checks

A schema may allow `status` to be any string. Yet a consumer might only recognize `RESERVED`, `RELEASED`, and `REJECTED`. If the provider emits `WAITING_FOR_STOCK`, the JSON passes schema validation while breaking the consumer.

Contracts should capture constraints consumers genuinely rely on: value sets, semantics, required fields, state conditions, and error behavior—without locking down irrelevant details that block provider evolution.

### 10.2. Passing Contract Tests Do Not Prove Full Integration Works

Contract verification can PASS while production still fails due to:

- Misconfigured DNS, networking, certificates, or firewalls.
- Invalid credentials or access permissions.
- Timeouts, load, rate limits, or latency unlike test environments.
- Real-world data violating assumptions.
- Cross-system workflow transaction bugs.
- A consumer omitted from the contract matrix.

Thus, combine contract testing with integration, system, security, performance testing, and post-deploy monitoring according to risk.

## 11. Common Pitfalls and Remedies

| Issue | Possible Cause | Remedy |
| --- | --- | --- |
| Consumer tests PASS yet real provider fails | Only mocks ran; no provider verification | Add contract verification against real provider implementation. |
| Overly brittle contract fails on unrelated changes | Consumer asserts every field or rigid dynamic values | Specify only real dependencies; use flexible matchers for dynamic values. |
| Overly loose contract misses semantic bugs | Only checks types or syntax schema | Add state rules, field invariants, and key error codes. |
| Flaky/non-repeatable provider verification | Shared or unreset provider state | Isolate data, set up cleanly, and reset after each interaction. |
| Green pipeline yet production consumer breaks | Missed live consumer version or stale contracts | Track version matrix and verify all supported consumers. |
| New enum value crashes old consumers | Consumers assume closed value sets | Design safe unknown-value handling or manage API versions. |
| Duplicate webhooks create duplicate orders | Contract omits event ID/idempotency | Add duplicate interaction tests and verify single business effect. |
| API change labeled compatible due to valid schema | Semantics changed without changing schema | Review business meaning and test real consumer usage. |
| Contracts edited just to turn CI green | Skipped analyzing why verification failed | Determine right vs. wrong change, approver, and impact first. |

## 12. Contract Maintenance Checklist

### Defining Contracts

- [ ] Consumer and provider identified for every interface.
- [ ] Requests, responses, or messages clearly specified.
- [ ] Required/optional fields, types, units, and semantics defined.
- [ ] Error codes and key failure behaviors agreed upon.
- [ ] Provider states reproducible and repeatable.
- [ ] Interactions chosen based on real usage and risk.

### Verification

- [ ] Consumer tests verify how consumers use the contract.
- [ ] Provider verification runs against real provider implementation in test environments.
- [ ] State data isolated and cleanly reset.
- [ ] Dynamic values verified via suitable rules/matchers.
- [ ] Results tagged with exact consumer and provider versions.
- [ ] Error, retry, and duplicate-message interactions included.

### Change and Deployment

- [ ] Breaking changes assessed across both structure and semantics.
- [ ] Supported live consumer versions identified.
- [ ] Migration or versioning plan ready if needed.
- [ ] Pipelines verify compatibility prior to deployment.
- [ ] Contracts and outcomes archived, traceable, and owned.
- [ ] Contract test limitations covered by complementary test types.

## 13. Practice Exercises

### Exercise 1 — Identify Consumer and Provider

The order app sends stock reservation requests to the inventory service. The inventory service emits `StockReserved` events to the order service. Identify consumer/provider roles in both directions.

**Self-check hint:** For the reservation API, Order Service is consumer and Inventory Service is provider. For the `StockReserved` event, Inventory Service is publisher/provider of the event, and Order Service is the consumer receiving and processing it. Roles are defined per interface.

### Exercise 2 — Spot Contract-Breaking Changes

A consumer expects string `reservationId` and `status` equal to `RESERVED` or `REJECTED`. The provider renames `reservationId` to `reservationCode`, changes `status` to an integer, and adds a `description` field. Which changes risk breaking compatibility?

**Self-check hint:** Renaming `reservationId` and changing `status` type are breaking for consumers on the old contract. Adding `description` may be non-breaking if the consumer ignores unknown keys and policy allows it. Always check both semantics and real deserialization behavior.

### Exercise 3 — Distinguish Schema from Semantics

A response has valid JSON with integer `quantity: 2` and `status: "RESERVED"`, yet the request asked for 3 units. Does the contract pass? What rule should be added?

**Self-check hint:** Not necessarily. If partial reservation is allowed, rules must be explicit; if BR-02 requires full quantity or full rejection, this response violates the contract. Assert the relationship between requested quantity and `reservedQuantity`, not just schema types.

### Exercise 4 — Consumer Tests PASS, Provider Verification FAILS

The consumer uses a mock and receives expected responses. When provider verification runs against the real provider, the provider returns HTTP 500 on the happy-path interaction. Analyze next steps.

**Self-check hint:** Keep the FAIL result and evidence; inspect provider state, data, configuration, and implementation. Never alter the contract just to turn CI green. If the provider fails the agreed interaction, fix the provider—or negotiate an official contract update if requirements genuinely changed.

### Exercise 5 — Design a Webhook Interaction

A payment gateway sends `PaymentSucceeded` webhooks to Order Service. List at least five items the contract must cover.

**Self-check hint:** Event name/version; event ID; order ID and transaction ID; status and timestamp; signature/authentication; response/acknowledgment; duplicate handling; late/out-of-order events; semantics on successful payment. Prioritize what the consumer genuinely depends on plus authoritative security rules.

## Takeaways

Contract testing focuses on boundary agreements: **what the consumer sends, what the provider returns or emits, what provider states are needed, and what the data means in business terms**. Consumer tests capture expectations; provider verification validates implementations; outcomes must tie to exact versions and clean data states.

Contract testing uncovers cross-team drift early and reduces reliance on spinning up full environments for every boundary check. It does not prove networking, production configuration, or full user journeys work. Combine contracts with integration, system, and acceptance testing according to risk to assemble solid evidence for each quality claim.
