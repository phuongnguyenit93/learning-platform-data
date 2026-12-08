# Evaluating Compatible and Breaking Contract Changes

An API contract describes how one system provides capabilities to another system: endpoints, methods, data, types, statuses, validation rules, errors, and committed behavior. When a contract changes, one side may be updated before the other. If a change prevents an existing consumer from continuing to operate as committed, it is a breaking change.

Compatibility evaluation must be performed before modifying an API, event schema, or inter-service interface. Teams must identify who the consumers are, who the provider is, which contract is in use, which versions are in scope, and how deployment proceeds. A seemingly small source code change, such as renaming a field or tightening validation rules, can still break a running integration.

This lesson presents how to classify changes, evaluate impact, verify via contract testing, and organize releases so parties have time for a safe transition.

## 1. Understanding Contracts and Compatibility Dimensions

An API contract is a communication agreement between a provider and a consumer. A contract may be described using OpenAPI, JSON Schema, AsyncAPI, protobuf, WSDL, technical documentation, or conventions agreed upon between teams. Wherever it is stored, the contract must reflect both structure and behavior.

A contract typically specifies:

- **Address and protocol:** base URL, path, HTTP method, RPC method, topic, or queue.
- **Data structure:** field names, types, formats, constraints, required fields, and optional fields.
- **Request rules:** headers, parameters, authentication, authorization, ordering, and validity conditions.
- **Response rules:** status codes, schemas, headers, body, and how results are represented.
- **Error behavior:** error types, error codes, retries, timeouts, and retryable conditions.
- **Business semantics:** field meanings, units of measurement, states, event ordering, and operation effects.
- **Operational properties:** rate limits, payload sizes, response times, and versioning policy.

Compatibility does not have just one meaning. You must specify which side needs to continue operating:

- **Backward compatibility:** a new provider version still satisfies older consumers following the previous contract.
- **Forward compatibility:** current consumers can handle data or responses produced by a new provider within expected bounds, such as ignoring unrecognized fields.
- **Cross-version compatibility:** two different versions can communicate during a transition period.
- **Source compatibility:** consumer source code can compile or update without modifying calls made under the public contract.
- **Binary compatibility:** already-compiled programs continue linking or running with a new library as committed.
- **Wire compatibility:** serialized messages can still be read and understood according to the protocol.

A web API can be wire-compatible yet still break semantics. For example, an `amount` field remains a number, but the unit changes from dong to thousands of dong. The schema does not change, yet the consumer miscalculates. Therefore, evaluation must inspect structure, behavior, and data meaning together.

## 2. Identifying Consumers, Providers, and Usage Scope

Before classifying changes, map the affected parties. A provider may have multiple consumers: web apps, mobile apps, internal services, partners, batch jobs, reporting systems, or self-integrating customers.

Answer:

1. Who is calling the API or consuming the events?
2. Which versions, endpoints, fields, or behaviors are consumers using?
3. Are consumers updated simultaneously with the provider?
4. Are there external consumers whose deployment schedules the team does not control?
5. Are older application versions still in active use?
6. Is the contract used in SDKs, public documentation, code examples, or sandbox environments?
7. Are there custom requirements by customer, region, or service tier?

Do not rely solely on traffic logs over a short window to conclude an API has no consumers left. Scheduled jobs, low-frequency integrations, paused customers, or legacy apps may only call seasonally or on specific events.

Combine multiple sources:

- API catalog and ownership records.
- Gateway logs, telemetry, and per-client usage data.
- Lists of active SDKs or application versions.
- Contracts, integration docs, and customer records.
- Consumer source code and deployment configurations.
- Consumer-driven contract tests and test history.

Record the scope and timestamp of your evidence. If consumers cannot be fully identified, treat that as a change risk and plan a controlled transition.

## 3. Distinguishing Compatible and Breaking Changes

A change is generally considered compatible when valid existing consumers can continue sending requests, reading responses, and receiving committed behavior. However, the conclusion depends on the specific contract and how consumers use the API.

### 3.1. Typically Compatible Changes

Certain changes can usually be compatible if they follow the contract's rules:

- Adding an optional field to a response, if consumers ignore unrecognized fields.
- Adding a new endpoint or operation without modifying existing endpoints.
- Adding a default value whose meaning matches current behavior.
- Adding a new error code if consumers are designed to handle unknown codes safely.
- Raising a limit when consumers do not rely on the old limit as part of behavior.
- Adding new capabilities without changing the results of existing requests.

Even these changes require checking client code generation, strict validators, and schema rules. A consumer generated from a schema might reject unknown fields, even if another client ignores them.

### 3.2. Typically Breaking Changes

The following changes typically carry breaking risk:

- Removing or renaming an endpoint, operation, topic, or field.
- Changing a data type or format in a way consumers cannot process.
- Adding a required field to a request that old consumers do not send.
- Allowing a previously always-present response field to become null or absent.
- Changing status codes or error structures that consumers rely on.
- Tightening validation, size limits, or format rules so previously valid requests are rejected.
- Changing semantics, units, time zones, ordering, or status meanings.
- Changing authentication mechanisms, permissions, or token scopes.
- Changing event ordering or delivery guarantees that consumers depend on.
- Reducing committed rate limits or timeouts.

The following table provides an initial classification example:

| Change | Preliminary Assessment | What to Verify |
|---|---|---|
| Add optional response field | Usually compatible | Do consumers and SDKs ignore unknown fields? |
| Remove response field | Usually breaking | Are any consumers reading that field? |
| Add required request field | Breaking for old consumers | Is there a default value or transition period? |
| Change string to integer | Usually breaking | Is there a safe, agreed migration? |
| Add enum value | Conditional | Do consumers handle unknown values? |
| Change error code 404 to 200 with a different body | Potentially breaking | Do consumers rely on status codes and error handling? |
| Tighten input length limit | Conditional or breaking | Does current valid data exceed the new limit? |
| Change unit of a numeric field | Semantically breaking | Can consumers recognize and convert it? |
| Add new endpoint | Usually compatible | Does it affect routing, permissions, or shared limits? |

Do not label a change compatible merely because the schema still validates. Evaluate against actual consumers and behavioral commitments.

## 4. Evaluating Request and Response Changes

Requests and responses have opposite interaction directions. A change considered safe for the sender is not necessarily safe for the receiver.

### 4.1. Request Changes

The provider receives requests from consumers. When a required field is added, old consumers may omit that field and get rejected. When a field is renamed, consumers keep sending the old name, and the provider can no longer read the value.

Changes to inspect:

- Adding an optional field with a default value.
- Changing optional to required.
- Changing types, formats, units, or limits.
- Changing validation rules.
- Changing the meaning of missing, null, or empty fields.
- Changing headers, authentication, or idempotency keys.

A JSON field can have three distinct states: omitted, present with null, or present with an empty value. Consumers and providers must agree on the meaning of each state.

Previous request example:

~~~json
{
  "customerId": "C-100",
  "quantity": 2
}
~~~

The new version wants to require currency:

~~~json
{
  "customerId": "C-100",
  "quantity": 2,
  "currency": "VND"
}
~~~

If the provider immediately rejects requests missing currency, legacy consumers will fail. A transition can be deployed where the provider temporarily uses an agreed default value, tracks consumers still omitting the field, asks consumers to update, and only makes the field required in a new contract version.

### 4.2. Response Changes

Consumers receive responses from the provider. When a field is removed, changes type, or changes nullability, client code may crash or misprocess data.

Old response example:

~~~json
{
  "orderId": "O-250",
  "status": "PAID",
  "total": 150000
}
~~~

If the new version changes total into an object:

~~~json
{
  "orderId": "O-250",
  "status": "PAID",
  "total": {
    "value": 150000,
    "currency": "VND"
  }
}
~~~

This change may improve the data model, yet old consumers expecting total as a number will fail to read it. One transition option is to add a new field `totalAmount` or `money`, keep the old field during a deprecation window, and publish a removal plan.

When adding a response field, check whether consumers use strict parsers. When adding an enum or status field, consumers need safe default behavior for unknown values, such as logging them without taking risky actions.

## 5. Evaluating Schema and Data Semantic Changes

Schemas describe data structure, while contracts also contain rules about data meaning and lifecycle.

Key questions:

- Did the field name, type, length, or format change?
- Did the field change from required to optional or vice versa?
- Do null, empty, and absent values share the same meaning?
- Did units, time zones, precision, or rounding rules change?
- Were enum values added, removed, or renamed?
- Can old data be read by the new version?
- Can new data be processed by old consumers?
- Does conversion lose information or alter meaning?

### 5.1. Enum Changes

Adding an enum value can break consumers that use exhaustive switch statements or parsers accepting only a known list.

For example, order statuses previously included only:

~~~json
{
  "status": "PENDING"
}
~~~

Then the provider adds `REFUND_PENDING`. An old consumer may fall into an unsafe default branch or fail during deserialization.

Design consumers with a branch that handles unknown values, and consider introducing new values along an announced timeline. Never assume adding an enum value is always compatible.

### 5.2. Type and Format Changes

Changing integers to strings, timestamps to local dates, decimal precision, or currency units can all affect consumers. Define canonical formats, time zones, units, and conversion rules.

For timestamps, prefer representations with explicit time zones or a clear UTC convention. For monetary amounts, avoid relying on binary floating-point numbers when financial precision is required; the contract must specify units and representation.

### 5.3. Event Schema Compatibility

In event-driven systems, consumers may process events generated by earlier or newer versions. Determine:

- Do consumers ignore unknown fields?
- Does the provider preserve field numbers or tags per serialization rules?
- Are deleted field numbers ever reused?
- Do consumers handle late-arriving or out-of-order events?
- Can events be replayed after the schema has changed?
- Is there a schema registry and compatibility policy?

With Protocol Buffers, do not reuse deleted field numbers; reserve removed field numbers and names to avoid conflicts as schemas evolve. With JSON Schema or Avro, compatibility checks depend on dialect, reader/writer schemas, and registry settings; apply the exact rules of the deployed system.

## 6. Evaluating Behavior, Error, and Security Changes

A contract can preserve its structure while still changing behavior in a way that breaks consumers.

Examples:

- An endpoint that previously returned synchronously now returns `202 Accepted` and requires polling.
- An API that previously sorted results chronologically no longer guarantees ordering.
- An operation that was previously idempotent now creates side effects on retries.
- Validation errors that previously returned `400` now return `422` or change the body structure.
- A token that previously granted read access now requires an additional scope.
- An API that previously allowed broad filtering now restricts query fields or page sizes.
- A webhook that previously sent once may now redeliver multiple times or change retry intervals.

Compatibility evaluation must examine error conditions as well. Consumers may rely on status codes, error codes, event ordering, or response timing to drive workflows.

Security changes can also be intentional breaking changes. For example, retiring weak authentication mechanisms or tightening permissions can stop legacy consumers from working, yet remain necessary to reduce risk. In such cases, teams must plan credential, scope, or certificate migrations, notify integrators, and establish a cutoff date for the old mechanism.

Never keep a vulnerability open solely to preserve compatibility. Assess security risk, obligations, and migration options, then decide on a conditional release, new version, or appropriate retirement date.

## 7. Using Contract Testing to Verify Compatibility

Contract testing verifies that providers and consumers adhere to agreed communication assumptions. It helps detect mismatches at service boundaries before defects appear in end-to-end tests or production.

Two common approaches:

- **Provider-driven contract:** the provider publishes a schema or specification as the authoritative source; tests verify the implementation conforms to that contract.
- **Consumer-driven contract:** the consumer records the interactions and assumptions it actually needs; the provider runs tests to verify it still satisfies registered consumers.

Both approaches can work together. A public specification helps teams understand the API; consumer contract tests uncover practical assumptions not fully captured in docs.

A contract testing workflow may include:

1. Store the current contract and identify the baseline version.
2. Make changes to the schema or implementation.
3. Run diff tools to detect structural changes.
4. Classify changes by request, response, schema, and behavior.
5. Run provider contract tests.
6. Run consumer contract tests for critical consumers.
7. Test error cases, enums, nulls, optional fields, and boundaries.
8. Save the diff report, test results, and approval decision.

For example, with OpenAPI, a diff tool may report that a response field was removed or a new request field became required. That output is a signal to review, not a substitute for semantic analysis. The tool does not always know whether a consumer depends on that field or whether a unit change corrupts business results.

### 7.1. Consumer Contract Test Example

Suppose an order consumer needs to receive `orderId`, `status`, and `total`. The consumer contract can describe the minimum the consumer needs:

~~~json
{
  "orderId": "O-250",
  "status": "PAID",
  "total": 150000
}
~~~

The contract test should verify the provider still returns the required fields with the right types and semantics. If the provider adds `paymentMethod`, the consumer can ignore the new field. If the provider changes `total` into an object, the test fails and prompts the team to evaluate the change.

### 7.2. Limitations of Contract Tests

Contract tests do not prove all end-to-end business logic is correct. They can verify described structures and interactions, yet do not always catch:

- Incorrect calculation formulas that remain schema-valid.
- Data returned belonging to the wrong customer.
- Performance failing under load.
- Incorrect event ordering if omitted from the contract.
- Unregistered consumers or consumers without contract tests.
- Real-world behavior differing from the test environment.

Therefore, combine contract tests with integration tests, functional tests, security checks, and appropriate monitoring.

## 8. Applying Versioning and Deprecation Strategies

When breaking changes cannot be avoided, teams must select how to manage versioning and transitions.

### 8.1. API Versioning

Common approaches:

- **URL versioning:** `/v1/orders`, `/v2/orders`.
- **Header versioning:** the client sends a header specifying the version.
- **Media type versioning:** using content negotiation to select the representation.
- **Versionless evolution:** adding fields and behaviors according to published compatibility rules.

No single approach suits every API. URL versioning is easy to observe and route; headers or media types keep URLs stable but require clear tooling and processes. What matters is defining how versions are chosen, support durations, notification procedures, and maintenance policies.

Do not create a new version for every minor change. If every addition spawns `/v2`, operational costs and the number of versions to support grow rapidly. Conversely, forcing a single version despite breaking contract changes can break consumers unexpectedly.

### 8.2. Deprecation and Sunset

Deprecation announces that part of an API is no longer recommended or will be removed in the future. Sunset is the milestone or date when that part of the API stops being served under published policy.

A deprecation plan should include:

- The deprecated element or behavior.
- Reason and impact.
- Replacement API or usage pattern.
- Notice start date.
- End-of-support or sunset milestone.
- Migration guide and code examples.
- How remaining consumer usage is tracked.
- Support channels and points of contact.
- Exception process for consumers unable to migrate in time.

Notices can appear in documentation, response headers, or integration dashboards. If using standard headers such as `Deprecation` or `Sunset`, follow the format and semantics defined for those headers.

### 8.3. Transition Period

A common roadmap:

1. Publish the new contract and migration guide.
2. Provider supports old and new ways in parallel.
3. Consumers update and run contract tests.
4. Monitor telemetry to confirm consumers have migrated.
5. Remind consumers still using the old version.
6. Stop accepting new requests on the old API per plan.
7. Remove the old version once sunset criteria are met.

Do not shut down an old API just because most traffic has moved. Verify remaining consumers, contractual obligations, and infrequent jobs. External partners may require longer notice windows and separate sign-off processes.

## 9. Deploying Changes Safely with Expand-and-Contract

Expand-and-contract is a technique for deploying schema or API changes in multiple steps so old and new versions can coexist during a transition period.

For example, renaming `customerName` to `displayName`:

**Step 1 – Expand:** add `displayName` while continuing to support `customerName`. The provider can read both, define clear precedence rules, and write data in a way that preserves compatibility.

**Step 2 – Migrate:** update consumers to read `displayName`; migrate data or dual-write if needed. Track which consumers still use the old field.

**Step 3 – Verify:** run contract tests for both old and new consumers; check data, logs, and telemetry. Confirm no dependencies remain on the old field within the defined scope.

**Step 4 – Contract:** after the transition period and once conditions are satisfied, remove `customerName` in the announced version or sunset milestone.

This process must be carefully designed if data is written by multiple application versions or involves irreversible migrations. Determine rollback feasibility, how both fields stay synchronized, and the authoritative source of truth during dual-write.

## 10. Managing Breaking Changes in Event Systems and Libraries

Synchronous APIs are not the only kind of contract. Event schemas, message queues, SDKs, and shared libraries also have dependent consumers.

For event-driven systems, consider:

- Will old consumers ignore added optional fields?
- Can new consumers read old events?
- Can old producers supply enough data for new consumers?
- Will enum or event-order changes break consumers?
- Must old schemas be retained to replay events?
- Is the registry enforcing backward, forward, or full compatibility?

For libraries or SDKs, check source and binary compatibility, method signature changes, constructors, exceptions, visibility, dependencies, and default behaviors. Changing a public method may require a major version bump under the project's Semantic Versioning policy, though a version label alone does not prove all consumers are compatible.

For shared database schemas, consider deployment ordering between applications and schema migrations. Old application instances may keep reading old columns while new instances write new columns; migrations must therefore remain compatible during the transition.

## 11. Impact Assessment and Change Approval

Before approving a contract change, compile an impact profile. The profile should show what is changing, who is affected, which risks increase, what evidence exists, and what the migration plan is.

An assessment matrix:

| Item | Questions to Answer | Evidence |
|---|---|---|
| Structure | Which fields, types, endpoints, enums, or schemas change? | Contract diff |
| Semantics | Do units, meanings, statuses, or business rules change? | Specifications and business review |
| Consumers | Who uses the changed portion? | Consumer catalog, telemetry, and contracts |
| Compatibility | Will old and new consumers continue working? | Contract tests and integration tests |
| Security | Do permissions, tokens, scopes, or sensitive data change? | Security review and authorization tests |
| Operations | Do timeouts, retries, rate limits, or event ordering change? | Error, load testing, and operational docs |
| Deployment | Is there a parallel run, rollback, or migration phase? | Rollout plan and migration tests |
| Communication | Who needs notice, how far in advance, and via which channels? | Deprecation plan and guides |
| Approval | Who accepts the risk and release conditions? | Decision with accountable owner |

A breaking change can be acceptable with a clear justification, such as fixing a security vulnerability, removing incorrect behavior, or delivering an agreed business change. However, the decision must account for transition time, affected customers, and the cost of maintaining old versions.

## 12. Example: Changing the Order Service API Contract

Suppose `GET /orders/{id}` currently returns:

~~~json
{
  "id": "O-250",
  "status": "PAID",
  "total": 150000
}
~~~

The team wants to improve the currency model by returning `total` as an object:

~~~json
{
  "id": "O-250",
  "status": "PAID",
  "total": {
    "amount": 150000,
    "currency": "VND"
  }
}
~~~

This change represents money more clearly, yet breaks legacy consumers reading `total` as a number. The team conducts an assessment:

1. Identify consumers reading `total`, including web apps, mobile apps, reporting, and partners.
2. Inspect SDKs and contract tests to identify data-type assumptions.
3. Classify this as a breaking change in the response schema.
4. Decide to create a new API version or add a new field during a transition period.
5. Update consumers group by group and run contract tests.
6. Monitor telemetry to see whether legacy consumers are still using the old field.
7. Publish deprecation and sunset dates.
8. Remove the old field only after transition criteria are met and approved.

A transitional response might look like:

~~~json
{
  "id": "O-250",
  "status": "PAID",
  "total": 150000,
  "money": {
    "amount": 150000,
    "currency": "VND"
  }
}
~~~

During this phase, both fields must follow consistent rules. Teams need to define which field is authoritative, how mismatches are handled, and when `total` will stop being returned. Without that control, consumers could receive two conflicting values and make incorrect decisions.

## 13. Contract Compatibility Evaluation Checklist

Before merging or releasing an API change, check:

- Have the provider, consumers, and active versions been identified?
- Does the source contract have a clear version and owner?
- Has the change been classified across request, response, schema, behavior, and semantics?
- Did required, optional, null, enum, type, format, or constraint rules change?
- Did status codes, error structures, authentication, permissions, retries, or timeouts change?
- Can consumers handle unknown fields or values?
- Did units, time zones, ordering, idempotency, or semantics change?
- Do provider and consumer contract tests cover key assumptions?
- Have integration tests or behavioral checks run in an appropriate environment?
- Is there a versioning, deprecation, sunset, and migration guide plan?
- Have parallel execution and rollback paths been tested?
- Can telemetry identify consumers still using the old contract?
- Have the accountable owner and risk acceptance decision been documented?

The following diagram summarizes the contract change evaluation and handling workflow:

~~~mermaid
flowchart TD
    A["Propose API or schema change"] --> B["Identify provider, consumers, and baseline"]
    B --> C["Analyze structure, behavior, and semantics"]
    C --> D["Run diff and contract tests"]
    D --> E{"Breaking change?"}
    E -->|No| F["Verify regression and approve"]
    E -->|Yes| G["Choose versioning or transition path"]
    G --> H["Expand: support old and new ways"]
    H --> I["Migrate consumers and monitor usage"]
    I --> J["Verify: check contracts and data"]
    J --> K{"Sunset criteria met?"}
    K -->|Not yet| I
    K -->|Yes| L["Contract: remove old contract"]
    F --> M["Release and monitor"]
    L --> M
~~~

Contract compatibility evaluation helps teams predict impact before consumers are disrupted. A change should only be considered safe when structure, behavior, and semantics still satisfy consumers within the defined scope. When breaking changes are necessary, versioning, deprecation, contract testing, and a transition path enable controlled updates, preserve evidence, and reduce release risk.
