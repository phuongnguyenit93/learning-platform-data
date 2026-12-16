# Designing for Observable Behavior Without Arbitrarily Exposing Internals

> **Testability** — Lesson from module **VALIDATION_TESTING_FUNDAMENTALS**. A testable system must let testers establish required conditions, trigger behavior, observe results, and determine causes of discrepancies. That does not mean exposing every internal field, database structure, algorithm, or security mechanism. Good design clarifies **behavioral contracts at appropriate boundaries**, provides intentional observability, and creates dependency substitution points so testing can succeed while preserving system encapsulation.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the relationship between testability, encapsulation, and behavioral contracts.
2. Distinguish information that must be observed to verify behavior from internal implementation details that need not be exposed.
3. Design APIs, interfaces, and messages with clear results, errors, and states.
4. Create intentional observation points via responses, events, logs, metrics, traces, and audits.
5. Design test seams and dependency injection to substitute dependencies in tests.
6. Make time, random data, and asynchronous tasks controllable and reproducible.
7. Provide test data setup and restoration mechanisms with clear scope, permissions, and lifecycles.
8. Avoid exposing internal endpoints, fields, or privileges solely for testing.
9. Evaluate security, privacy, and durability risks of test-supporting mechanisms.
10. Embed testability requirements into specifications, design, reviews, and acceptance criteria.

## 1. Opening Scenario: Wanting to Test Does Not Mean Seeing Everything Inside

A payment service receives a request to create a transaction. Once accepted, the API returns a reference code and `PROCESSING` status. A worker handles results from the payment gateway, then updates the transaction status.

Testers want to verify these behaviors:

- Valid requests are accepted.
- Amounts and currencies are handled accurately.
- Transactions are not duplicated when clients retry.
- When the gateway confirms success, status transitions to `PAID`.
- When the gateway declines, the transaction transitions to an appropriate status.
- Users cannot view transactions belonging to other accounts.

If the system returns only a generic message like “Request received”, testers struggle to know whether the request was saved, which transaction was created, or how to determine the final outcome. If the system exposes all database tables, access tokens, internal keys, stack traces, and all intermediate states, testability might increase in a dangerous way: external users gain extra information and an unnecessary attack surface.

Design must address both requirements:

1. Testers need a clear enough contract to know supported behaviors, observable states, and how errors are represented.
2. The system needs to keep implementation details, sensitive data, and security mechanisms within proper permission boundaries.

For example, the API can return:

~~~text
HTTP 202 Accepted
{
  "transaction_id": "txn-test-4821",
  "status": "PROCESSING",
  "status_url": "/transactions/txn-test-4821"
}
~~~

Then an authorized status-query API returns the current status. Internal logs and traces use a correlation ID to track workers and callbacks. Testers can verify the flow without reading every table directly or accessing secret keys.

That is the meaning of **designing for observable behavior without arbitrarily exposing internals**.

## 2. Testability, Encapsulation, and Behavioral Contracts

### 2.1. What Is Testability?

**Testability** is the degree to which a system, component, or requirement effectively permits setting up conditions, executing tests, observing results, and determining discrepancies.

A system with good testability typically allows:

- Creating or selecting required initial states.
- Supplying controlled inputs and configurations.
- Triggering behavior through appropriate interfaces.
- Observing important results and side effects.
- Distinguishing success, failure, and in-progress states.
- Reproducing tests with deterministic data and versions.
- Isolating tests from unrelated dependencies.
- Gathering evidence to investigate failures.
- Restoring state after execution.

Testability is not merely whether code is easy to unit test. It also depends on specifications, architecture, interfaces, data, environments, permissions, and operability.

### 2.2. What Is Encapsulation?

**Encapsulation** is the principle of keeping internal state and implementation details inside a component, allowing external access only through well-designed interfaces.

For example, an `OrderService` might store orders across multiple tables, use caching, emit events, and call an inventory service. Callers do not need to know individual table names or SQL statement order. They need a clear business contract:

- What data an order-creation request needs.
- Which conditions are accepted.
- When an order is considered created.
- Which order ID and status are returned.
- Which business errors can occur.
- Which orders the caller is allowed to view or modify.

Encapsulation reduces coupling between components and enables changing implementations without breaking callers.

### 2.3. Behavioral Contracts

A behavioral contract describes how a component interacts with the outside:

- Valid and invalid inputs.
- Preconditions and required permissions.
- Observable results.
- States and state transitions.
- Errors and error codes.
- Guaranteed side effects.
- Consistency and completion timing.
- Limits, timeouts, and retry rules.
- Forbidden behaviors.

Contracts can be expressed through API specifications, acceptance criteria, interfaces, event schemas, business documentation, or test contracts.

### 2.4. Testability Does Not Mean Exposing Internals

| Needs Clarification for Testing | Usually Need Not Be Exposed to Callers |
| --- | --- |
| Business states like `PENDING`, `PAID`, `REJECTED` | Table names and internal index structures |
| Stable error codes per contract | Stack traces and source file paths |
| Transaction reference ID | Secret keys, internal tokens, and credentials |
| Access permission rules | Hash storage methods or secret structures |
| Guaranteed business events | Class names, private methods, and internal helper call order |
| Completion timing or conditions | Sensitive infrastructure configuration |
| Correlation ID usable for support | Log payloads containing unnecessary personal data |

The key point is distinguishing **intentional observability** from **implementation exposure**. Testers need sufficient evidence to verify the contract, not every internal detail.

## 3. Defining Behavioral Boundaries to Test

### 3.1. Start from the Caller's Perspective

For each component, identify who the callers are:

- End users via UI.
- Clients via API.
- Another service.
- Workers or message consumers.
- Administrators.
- Testers or operations tools.

Each group has different permissions and observation needs. Do not provide the exact same level of detail to every caller.

Examples:
- Customers can view order status and order ID.
- Support staff can view additional processing history per permissions.
- Testers can use sandboxes or fixtures in permitted environments.
- Developers can view internal traces under technical permissions.
- Nobody outside secret-management mechanisms reads payment keys.

### 3.2. Define Public Behavior

Describe behavior in business language rather than code structure.

Unclear:
> Function A calls B and then updates field `x` in table `y`.

Clearer:
> When a valid order is confirmed, the system creates an order in `PENDING_PAYMENT` state and returns a unique order ID. If inventory is insufficient, the system rejects order creation and does not reserve stock.

This description allows the implementation to change while tests continue verifying behavior.

### 3.3. Identify State Ownership Boundaries

Know which component is responsible for state:

- Order service owns order status.
- Payment service owns transaction status.
- Inventory service owns quantities and reservations.
- Identity service owns accounts and credentials.

A test should not infer the entire system's state from one field in one service. When state spans multiple bounded contexts, query contracts or events are needed to observe outcomes.

### 3.4. Identify What Remains Internal Detail

Things that should normally remain internal:
- Class and module decomposition.
- Private function names.
- Table schemas subject to change.
- Specific caching strategies.
- Internal helper call counts.
- Worker selection algorithms.
- Inter-layer retry details if not part of the contract.
- Network configurations or credentials.

If tests must access these details directly to verify user behavior, observation boundaries may be poorly designed.

## 4. Clarifying Inputs, Outputs, and States

### 4.1. Inputs with Clear Schemas

A testable interface needs to specify:
- Required and optional fields.
- Data types.
- Units and formats.
- Value domains.
- Null/empty rules.
- Defaulting rules.
- Normalization rules.
- Permission and tenant conditions.

Order creation API example:

~~~text
CreateOrderRequest:
    customer_id: identifier
    items:
        - product_id: identifier
          quantity: positive_integer
    currency: supported_currency
    idempotency_key: opaque_identifier
~~~

Clear schemas let testers craft valid and invalid data intentionally. If an API accepts loosely typed fields or guesses defaults, results become unpredictable.

### 4.2. Semantic Outputs

Responses should distinguish:
- Request completed.
- Request accepted and still processing.
- Request rejected due to business rules.
- Request failed due to technical errors.
- Indeterminate result.

Example:

| Status | Meaning | What Caller Can Do |
| --- | --- | --- |
| `CREATED` | Order created per contract | Query order or continue flow |
| `PROCESSING` | Task accepted and in progress | Track status |
| `REJECTED` | Failed business conditions | Fix data or stop |
| `FAILED` | Determined error during processing | Handle error per contract |
| `UNKNOWN` | Final outcome not yet determined | Reconcile before retrying |

Do not use a generic “success” response for both request acceptance and business completion if callers need to distinguish the two moments.

### 4.3. States Must Have Transition Rules

A clear state model helps tests determine:
- Which states can serve as starting points.
- Which events can trigger transitions.
- Which transitions are rejected.
- Which final states can be observed.
- Which side effects accompany them.

Example:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROCESSING: Accepted for processing
    PROCESSING --> PAID: Confirmed successful
    PROCESSING --> REJECTED: Gateway declined
    PROCESSING --> UNKNOWN: Confirmation lost
    UNKNOWN --> PAID: Reconciliation succeeded
    UNKNOWN --> REJECTED: Reconciliation declined
~~~

These states and transitions are examples. Real systems must clearly define which states are public, who can query them, and which transition conditions are permitted.

### 4.4. Classifiable and Actionable Errors

A testable error should include:
- Stable error code.
- Classification as business or technical error.
- Related field or resource if safe.
- Remediation guidance or retryability if appropriate.
- Correlation/reference ID to aid investigation.

Example:

~~~text
{
  "error": {
    "code": "INSUFFICIENT_INVENTORY",
    "message": "Insufficient product quantity",
    "reference_id": "req-8f21"
  }
}
~~~

Do not return stack traces, queries, internal paths, tokens, or personal data in responses to normal callers.

## 5. Intentional Observability: Sufficient Evidence at the Right Boundaries

Testability requires observability. The system must allow determining what happened, when, and to which entity.

### 5.1. Direct Responses or Results

For synchronous operations, responses are typically the first observation channel:
- Status code.
- Resource ID.
- Business status.
- Result payload.
- Error code.
- Reference ID.

Responses should only include data the caller is permitted to know. If extra diagnostic info is needed, use authorized internal channels.

### 5.2. Status Query APIs

For asynchronous tasks, provide an authorized way to query status by ID or reference.

Example:

~~~text
GET /transactions/{transaction_id}

Response:
{
  "transaction_id": "txn-test-4821",
  "status": "PAID",
  "updated_at": "2026-12-14T10:15:30Z"
}
~~~

Status query APIs keep tests from reading databases directly. They also establish a contract usable by clients and integrating systems.

Ensure:
- Callers only read resources within their permission scope.
- Statuses have clear semantics.
- Final updates have time bounds or SLAs if required.
- Unnecessary internal fields are omitted.

### 5.3. Domain Events

Business events can express meaningful occurrences:
- `OrderCreated`.
- `PaymentAuthorized`.
- `PaymentRejected`.
- `ShipmentDispatched`.
- `AccountLocked`.

Event schemas should define:
- Event type and version.
- Entity ID.
- Occurred timestamp.
- Correlation/causation ID if needed.
- Contracted payload.
- Duplicate and ordering rules.
- Permissions and data scope.

Do not put secrets or unnecessary personal data into events. Events should also avoid exposing table names or private service structures.

### 5.4. Structured Logs

Logs are useful when structured with filterable fields:
- Timestamp.
- Service and version.
- Severity.
- Request/correlation ID.
- Operation.
- Outcome.
- Error code.
- Duration.
- Controlled resource reference.

Logs should not contain:
- Passwords.
- Access tokens.
- Secrets.
- Full card details.
- Unnecessary personal content.
- Sensitive payloads disallowed from storage.

Internal logs can hold richer detail than public responses, yet still require access control, masking, retention, and audits.

### 5.5. Metrics and Traces

**Metrics** support observing trends and aggregate numbers:
- Request count.
- Error rate.
- Latency.
- Pending job count.
- Retry rate.
- Transactions in anomalous states.

**Distributed traces** track a request across multiple services. Correlation IDs or trace IDs link steps without exposing full implementation details to callers.

Metrics should not use personal IDs as high-cardinality labels. Traces and logs must sanitize sensitive data before storage or sharing.

### 5.6. Audit Trails

Audit trails record changes requiring traceability:
- Who acted.
- What action was taken.
- On which target.
- At what time.
- With what outcome.
- Request source or related reference.

Audits fit sensitive actions such as permission changes, approvals, refunds, and administration. Audits are not necessarily public APIs; viewers must have proper permissions.

## 6. Designing Test Seams Without Breaking Encapsulation

A **test seam** is a boundary allowing tests to swap, control, or observe a dependency without directly modifying a component's internal logic.

### 6.1. Interfaces and Dependency Inversion

Instead of letting business logic instantiate concrete clients directly, depend on an interface describing required behavior.

~~~text
PaymentService
      |
      v
PaymentGatewayPort
      |
      +---- RealGatewayAdapter
      |
      +---- SandboxGatewayAdapter
      |
      +---- FakeGatewayForTest
~~~

In production, the app uses the real adapter. In tests, a fake or mock can be injected. Business logic does not need to know specific HTTP libraries or SDKs.

Benefits:
- Isolating dependencies.
- Controlled error and timeout testing.
- Avoiding external system calls in unit tests.
- Swapping providers with minimal impact on business logic.

Do not create an interface for every class just to increase abstraction count. Interfaces should represent boundaries or capabilities with genuine reasons for substitution, control, or independent management.

### 6.2. Dependency Injection

Dependency injection supplies dependencies from outside a component instead of having the component construct hidden dependencies itself.

Example:

~~~text
OrderService(
    repository,
    inventory_port,
    clock,
    event_publisher
)
~~~

Tests can inject:
- Fake repository.
- Inventory stub.
- Fixed clock.
- In-memory event publisher.

This enables controlling inputs and side effects. In production, the composition root is responsible for supplying real implementations.

Do not let public APIs allow end users to pass arbitrary implementations or internal configs. Injection is an application-assembly boundary mechanism protected by architecture and deployment permissions.

### 6.3. Adapters for External Services

Placing integration logic inside adapters helps:
- Normalize provider responses.
- Map external errors into stable internal errors.
- Swap sandboxes or fakes in tests.
- Keep business logic independent of specific SDKs.
- Observe sanitized requests/responses.

Adapter tests must verify mapping against contracts or sandboxes; business-service unit tests can use fake ports.

### 6.4. Pure Functions and Deterministic Logic

Pure logic takes inputs and returns results without depending on global state or side effects.

Example:

~~~text
calculate_discount(subtotal, rate, maximum_discount)
    -> discount_amount
~~~

Pure functions are easy to test because:
- Inputs are clear.
- Results are deterministic.
- No database or network is needed.
- Many values can be parameterized.
- Boundary values are easy to check.

Placing pure calculation logic appropriately helps separate rules from I/O. However, not all business logic can or should be turned into pure functions.

## 7. Making Time, Randomness, and IDs Controllable

### 7.1. Clock Abstraction

Code calling the OS clock directly makes expiration, scheduling, or retry tests hard to reproduce.

A `Clock` interface can be provided:
- Production clock reads system time.
- Test clock returns a fixed timestamp or advances in controlled steps.

Example:

~~~text
service = SubscriptionService(clock = fixed_clock("2026-12-14T10:00:00Z"))

result = service.is_expired(subscription_with_expiry_at_10_00)

assert result == true
~~~

Tests do not need to wait in real time. At the same time, expected results can be verified right at boundary timestamps.

### 7.2. Randomness and Seeds

If the system uses randomness to generate codes or select variants:
- Allow injecting a random source at the appropriate layer.
- Record seeds when test generators create data.
- Use deterministic sources in tests.
- Do not hard-code random behavior in production solely for tests.
- Do not weaken entropy or security of real tokens.

Random seeds in tests help reproduce results; they must never replace secure token generation in production.

### 7.3. IDs and Correlation

Random IDs can make reports harder to read and trace. You can:
- Inject an ID generator in unit tests.
- Prefix IDs by test run.
- Log actual IDs in test reports.
- Use correlation IDs to link requests, events, and logs.

Do not expose ID generation algorithms or info that helps guess sensitive IDs. Public IDs need anti-enumeration policies and proper authorization.

## 8. Designing State Preparation and Restoration Capabilities

### 8.1. How Should Tests Create State?

This can be supported via:
- Business APIs.
- Factories or fixtures.
- Seed data.
- Sandboxes.
- Test environment snapshots.
- Internal setup tools with restricted permissions.

Prefer business paths when the goal is to test the state-creation workflow itself. When state is merely a precondition, controlled fixtures save time.

### 8.2. Setup Mechanisms Are Not Backdoors

A test-only endpoint creating `ADMIN` users or flipping orders directly to `PAID` can bypass business rules and create vulnerabilities if misdeployed.

If test-support tools are needed:
- Enable only in permitted environments.
- Enforce dedicated authentication and authorization.
- Scope to specific tenants and resources.
- Write audit records.
- Disallow public network access if unnecessary.
- Maintain operation allowlists.
- Never access production.
- Assign version and ownership.
- Provide clear disable mechanisms.

Test tools should help construct valid data or simulate dependencies, not turn into shortcuts bypassing product controls.

### 8.3. Scoped Reset and Cleanup

Testability rises when tests can restore data. Yet resetting an entire shared environment can break another team's data.

Prefer:
- Attaching owner/test run IDs.
- Using isolated namespaces.
- Cleaning only resources owned by the test.
- Idempotent cleanup.
- Verifying post-cleanup state.
- Blocking resets in production via technical policies.

### 8.4. Fixtures and Immutable State

Shared baseline data should be stable or read-only. Mutable data should be created per test or worker.

A good fixture documents:
- Version.
- State and relationships.
- Ownership.
- Reset method.
- Fields allowed to change.

## 9. Designing for Asynchronous and Distributed Systems

### 9.1. Observable Intermediate States

A request may be accepted before completion. The system should distinguish:
- `Accepted`.
- `Queued`.
- `Processing`.
- `Completed`.
- `Rejected`.
- `Failed`.
- `Unknown` or requiring reconciliation.

If an API always returns `200` with “success” even though the worker has not processed it yet, tests struggle to verify the final state.

### 9.2. Correlation and Causation IDs

Correlation IDs link logs/traces belonging to the same flow. Causation IDs indicate which event or request triggered the next event.

These IDs help:
- Track requests across multiple services.
- Identify which worker received which message.
- Link callbacks to transactions.
- Investigate duplicates and retries.
- Collect evidence without exposing internal structures.

Treat IDs as metadata, not authorization replacements. Knowing a transaction ID does not mean the caller has permission to view that transaction.

### 9.3. Verifiable Idempotency and Retries

For operations with side effects, contracts should define:
- Key identifying the logical operation.
- Uniqueness scope of the key.
- Retention window of the key.
- Behavior when resending the same key.
- Behavior when payload differs with the same key.
- How to query results if a response is lost.

Tests can verify one logical operation does not produce duplicate side effects via observable state and references.

### 9.4. Stable Event Schemas

Consumers and producers need to understand:
- Event type.
- Schema version.
- Payload fields.
- Ordering/duplicate semantics.
- Error handling.
- Retention and replay policies.

There is no need to expose internal class or table names. Events should describe meaningful business occurrences stable enough for integration and testing.

### 9.5. Synchronizing Tests Instead of Sleeping

Do not force tests to wait a fixed duration and guess the worker finished. Use:
- Status polling with explicit timeouts.
- Awaiting completion tokens.
- Test harnesses with synchronization points.
- Event notifications.
- Condition-based waits.

This reduces flakiness and clarifies completion conditions.

## 10. Usable Errors and Diagnostics

### 10.1. Stable Error Codes

Error codes should express contract meaning, not internal exceptions.

Examples:
- `INVALID_REQUEST`.
- `INSUFFICIENT_INVENTORY`.
- `PAYMENT_DECLINED`.
- `RESOURCE_NOT_FOUND`.
- `ACCESS_DENIED`.
- `RATE_LIMITED`.

The implementation can switch from one library to another while public error codes keep their semantics if the contract stays unchanged.

### 10.2. Distinguishing Business Errors from Technical Errors

Business errors:
- Insufficient inventory.
- Insufficient quota/limit.
- Insufficient account permissions.
- State disallows the operation.

Technical errors:
- Timeout.
- Connection refused.
- Dependency unavailable.
- Storage error.
- Worker unable to process.

Clear classification helps testers set expected results, retry behavior, and states to observe.

### 10.3. Reference IDs for Investigation

When returning an error response, include a reference ID so support teams can look up logs or traces.

Reference IDs must not grant direct data access. Authorized personnel still go through authentication and authorization.

### 10.4. Role-Based Diagnostic Detail

Provide tailored levels of detail:
- Users: clear message and reference ID.
- Support: business status and permitted history.
- Developers: authorized internal traces and logs.
- Testers: test reports, correlation, and sandbox references.
- Security/audit: governance trails per procedure.

Never put stack traces and secrets into responses simply because testers need to investigate.

## 11. Testing a Design's Testability

Testability is not just a subjective feeling. Designs can be assessed with questions and checks.

### 11.1. Can Required States Be Created?

- Can accounts be created in `ACTIVE` and `LOCKED` states?
- Can orders be created in `PENDING` and `DELIVERED` states?
- Can gateway timeouts be simulated before/after side effects?
- Can boundary data be created without directly editing production data?

If every state requires lengthy manual steps, tests become slow and hard to reproduce.

### 11.2. Can Behavior Be Triggered Across Stable Boundaries?

- Is there a supported API or UI?
- Is there a clear contract?
- Can features be called without relying on private helpers?
- Can dependencies be swapped at test boundaries?

### 11.3. Can Results Be Observed?

- Are business states exposed?
- Are reference IDs returned?
- Are error codes defined?
- Are events or audits available when needed?
- Are logs/traces linked by correlation?
- Can intermediate processing and completion be distinguished?

### 11.4. Can Tests Be Isolated and Restored?

- Do tests have isolated data?
- Is there a cleanup mechanism?
- Is there a sandbox reset?
- Can tests run in parallel?
- Can tests reproduce from the same baseline?
- Is cleanup safe and verified?

### 11.5. Can Discrepancies Be Diagnosed?

- Are actual results detailed enough?
- Are timestamps and build IDs recorded?
- Can requests be linked to logs?
- Can environment errors be separated from product defects?
- Can failures be reproduced without broad internal access?

## 12. Running Example: Designing a Testable Ordering API

### 12.1. Unfavorable Design

An API receives requests yet:
- Always returns one generic message.
- Returns no order reference.
- Has no way to query status.
- Stores status only in an internal database.
- Returns stack traces in debug mode with no stable error code.
- Workers have no correlation IDs.
- Payment has no sandbox.
- Tests must access the database directly and edit status fields.

This design couples tests to implementation, obscures final states, and risks inadvertently bypassing business rules.

### 12.2. Behavioral-Contract Design

Order creation API:

~~~text
POST /orders
Request:
{
  "items": [
    { "product_id": "P-TEST-01", "quantity": 2 }
  ],
  "idempotency_key": "ORDER-RUN-014"
}

Response:
HTTP 202
{
  "order_id": "ORD-4821",
  "status": "PENDING_PAYMENT",
  "status_url": "/orders/ORD-4821"
}
~~~

Order query API:

~~~text
GET /orders/ORD-4821

Response:
{
  "order_id": "ORD-4821",
  "status": "PAID",
  "updated_at": "2026-12-14T10:15:30Z"
}
~~~

These responses are illustrative examples. Real contracts must define permissions, schemas, states, timeouts, and consistency.

### 12.3. Authorized Internal Observability

While callers only see order ID and status:
- Logs record correlation IDs.
- Traces connect order service, payment adapter, and worker.
- Metrics count orders in anomalous states.
- Audits record sensitive state transitions.
- Test sandboxes supply payment references.
- Test reports link build, environment, and test run.

Testers can investigate a flow via reference IDs and proper permissions without exposing the database schema.

### 12.4. Designable Test Cases

- Valid request creates one order reference.
- Repeated requests with the same idempotency key do not create duplicate logical orders.
- Out-of-stock products are rejected per contract.
- Successful sandbox payment converges order status to `PAID`.
- Payment timeout produces a reconciliation-needed status rather than claiming premature success.
- Unauthorized callers cannot read orders belonging to another tenant.
- Correlation IDs link requests, events, and worker logs.
- Test cleanup removes only resources belonging to the run.

### 12.5. What Remains Encapsulated?

Callers do not need to know:
- How many tables store orders.
- Which ORM the order service uses.
- Which queue library the worker uses.
- Private method names.
- How order summaries are cached.
- How internal retries are implemented.

Tests verify the contract; lower-level tests can verify implementation details appropriately without turning private details into public APIs.

## 13. Observation Boundaries and Information Protection

### 13.1. Classify Data Before Exposing

Data can be divided into:
- `Public`: data users are permitted to see.
- `Internal`: data used only inside the system or by authorized groups.
- `Confidential`: sensitive business or operational data.
- `Secret`: credentials, keys, tokens, or authentication data.

Classification tiers and labels depend on organizational policy. What matters is knowing which data may enter responses, events, logs, metrics, traces, and test artifacts.

### 13.2. Do Not Use Testability as an Excuse for Over-Privilege

Examples to avoid:
- Creating production endpoints allowing arbitrary order-status edits.
- Letting testers read every table with an admin account.
- Returning tokens or secrets in responses.
- Returning stack traces to every caller.
- Logging entire sensitive payloads.
- Disabling authorization to make testing easier.
- Using real customer data in public fixtures.

These shortcuts may make a test run fast, yet increase system risk.

### 13.3. Test Support Must Have Boundaries

If test-support endpoints or tools are needed:
- Deploy only in approved environments.
- Separate test-support permissions from user permissions.
- Authenticate callers.
- Restrict operations and resources.
- Write audit logs.
- Provide no security bypasses.
- Validate configuration so they are never enabled in production.
- Assign owners and maintenance lifecycles.

### 13.4. Masking and Synthetic Data

Logs/test reports should:
- Mask emails, phone numbers, or identifiers when full display is unneeded.
- Never store passwords, tokens, or secret keys.
- Use synthetic data.
- Enforce retention limits.
- Restrict artifact access.
- Delete test data per procedure.

Reproducing bugs does not require storing all sensitive data. Retain fields sufficient to identify conditions and correlations while protecting everything else.

## 14. Putting Testability into Requirements and Acceptance Criteria

### 14.1. Verifiable Requirements

Vague requirement:
> The system processes payments quickly and reliably.

More verifiable requirement:
> Upon receiving a valid payment request, the API returns a transaction reference and acceptance status. Authorized callers can query status by reference. If the result is indeterminate due to timeout, the system does not claim transaction success prior to confirmation or reconciliation.

Clear requirements help:
- Determine test inputs.
- Determine expected results.
- Determine observation points.
- Determine completion conditions.
- Determine retry rules.

### 14.2. Testability Acceptance Criteria

A feature may have criteria such as:
- Every request receives a correlation/reference ID.
- Public states are defined.
- Business errors have stable codes.
- Asynchronous tasks have a way to query results.
- Sandboxes exist for external side effects.
- Tests can create isolated data and clean it up.
- Logs contain no secrets.
- Status-query permissions are enforced.

Not every feature needs every criterion. Select according to architecture, risk, and testing objectives.

### 14.3. Including in Definition of Done

Before completing a change, the team can check:
- Input/output contracts are updated.
- Errors and states are defined.
- Test seams are provided at needed boundaries.
- Observability suffices for operations and testing.
- Test data can be created and cleaned up.
- No unnecessary internal data is exposed.
- Appropriate tests exist across levels.

### 14.4. Reviewing Testability in Design

Reviewers can ask:
1. Through which interface can testers trigger behavior?
2. On which contract are expected results based?
3. Is there a way to observe final state?
4. How is asynchronous task completion determined?
5. Can dependency failures be simulated?
6. Can time and randomness be controlled?
7. Can data be reset and isolated?
8. Do test-support mechanisms grant overly broad privileges?
9. Which internal details are becoming test dependencies?
10. If the implementation changes, which tests must change and why?

## 15. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Exposing database schemas to ease testing | Tests tightly coupled to implementation, hard to refactor | Provide state-observation APIs/contracts |
| Returning entire internal objects in responses | Leaks data and creates unintended contracts | Select fields by caller needs |
| Using stack traces as error contracts | Leaks internals, unstable tests | Use stable error codes and reference IDs |
| No way to query async tasks | Tests must sleep or read databases | Provide status resources or completion signals |
| Hard-coding clocks and randomness | Tests hard to reproduce | Inject clock/random sources at right boundaries |
| Creating test endpoints bypassing permissions | Creates vulnerabilities if misdeployed | Auth-protected, scoped, audited sandboxes/tools |
| Using admin accounts for every test | Fails to test proper authorization | Create role- and tenant-scoped identities |
| Mocking the entire system | Fails to verify real integration contracts | Combine unit, contract, and integration tests |
| Observing every private helper | Brittle tests on refactor | Observe behavior at meaningful boundaries |
| Missing correlation IDs | Hard to trace requests across services | Attach correlation IDs and keep authorized traces |
| Logging full payloads | Leaks secrets and personal data | Structured logging, masking, and data minimization |
| Cleaning the entire shared environment | Disrupts other teams | Namespaces and cleanup by owner/test run |
| Undefined errors and states | Ambiguous expected results | Standardize contracts and state models |
| Considering testability only at project end | Requires temporary hooks and costly refactors | Put criteria into requirement/design reviews |

## 16. Hands-On Exercise: Designing a Testable API While Keeping Internals Private

### Scenario

An application-processing service lets users submit applications, track status, and receive approval decisions. The workflow has these components:

- Application submission API.
- Database storing applications.
- Data-checking worker.
- External identity verification service.
- Approvers making decisions.
- Notification service sending alerts.

Hypothetical rules:
- Valid applications are accepted with a reference ID.
- Initial status is `SUBMITTED`.
- Worker can transition to `UNDER_REVIEW`.
- Final outcomes can be `APPROVED` or `REJECTED`.
- Users only view applications belonging to their own accounts.
- Identity verification data is sensitive.

### Tasks

1. Define the API contract needed to test application submission.
2. Propose states and how to query asynchronous status.
3. Choose information to include in public responses.
4. Propose logs, traces, events, or audits for investigating the flow.
5. Design a test seam to swap the identity verification service.
6. Specify how to control time or workers during tests.
7. State setup/cleanup mechanisms for test applications.
8. Identify internal or sensitive info that must not be exposed.
9. Design access-control tests between two users.
10. Write a short set of testability acceptance criteria.

### Analysis Hints

**1. Submission contract**

- Request schema and required fields.
- Reference ID in response.
- `SUBMITTED` status.
- Stable validation error codes.
- Application ownership rules.

**2. Asynchronous status**

Provide an authorized reference-lookup API. Public statuses may include `SUBMITTED`, `UNDER_REVIEW`, `APPROVED`, and `REJECTED`; clearly define transitions and update timestamps.

**3. Public responses**

Return only reference, status, timestamps, and user-permitted information. Do not return internal verification details, anti-fraud scores, or provider credentials.

**4. Observability**

- Correlation IDs across API and worker.
- Cross-service traces.
- Audits for approval decisions.
- Schema-versioned events.
- Logs with sensitive data masked.

**5. Test seam**

Define an identity verification port; inject the real adapter in production and fakes/mocks in unit/component tests. Maintain contract tests for the adapter against a sandbox.

**6. Worker control**

Use test queues or synchronization points; allow status waiting via polling with timeouts. Avoid fixed sleeps or accessing private queue internals from every test.

**7. Setup/cleanup**

Create isolated users and applications per test run ID; seed synthetic data; clean up applications, messages, and files by owner. Never delete other users' data.

**8. Information to keep private**

- Tokens, secrets, and credentials.
- Real identity documents.
- Internal risk-check results.
- Stack traces.
- Database schemas.
- Private algorithm details.

**9. Permission checks**

User A creates application A; User B creates application B. User A querying application B must be rejected per contract, and tests verify no application contents leak.

**10. Acceptance criteria**

- API returns reference and status per schema.
- Async status is queryable by the legitimate owner.
- Validation errors have stable codes.
- Correlation IDs exist to support investigation.
- Dependencies can be swapped in tests.
- Test data can be created, isolated, and cleaned up.
- No unnecessary secrets or sensitive data appear in responses/logs.
- Tests prove ownership-based access control.

## 17. Knowledge Self-Check

**Question 1.** Does testability require exposing all internal details?

**Answer:** No. Testability needs verifiable behavior and results at appropriate boundaries. Implementation details, secrets, and sensitive data must still be encapsulated and protected.

**Question 2.** How do behavioral contracts help testing?

**Answer:** They define inputs, results, states, errors, permissions, and side effects so testers can design stable expected results without relying on internal class or table names.

**Question 3.** Why are status query APIs useful for asynchronous tasks?

**Answer:** Because an acceptance response does not mean the task finished. A status API provides a contracted observation point to determine progress and final outcomes.

**Question 4.** What is a test seam?

**Answer:** A boundary allowing tests to replace, control, or observe dependencies without directly modifying a component's internal logic.

**Question 5.** How does dependency injection support testability?

**Answer:** It passes dependencies into a component from outside, allowing tests to inject fakes, mocks, or controllable clocks instead of real dependencies.

**Question 6.** Should stack traces be returned in API responses to make debugging easier for testers?

**Answer:** No. Responses should use stable error codes and reference IDs. Diagnostic details belong in authorized internal channels.

**Question 7.** Why shouldn't test endpoints arbitrarily flip production orders to `PAID`?

**Answer:** It can bypass business rules and create privilege-escalation paths. Test-support tools must enforce environment, permission, scope limits, and auditing.

**Question 8.** Do correlation IDs replace authorization?

**Answer:** No. Correlation IDs only help link requests/logs/traces; knowing an ID does not grant permission to view a resource.

**Question 9.** Why shouldn't external tests inspect every private method?

**Answer:** Because tests become tightly coupled to implementation and break easily on refactors even when public behavior has not changed. Test contracts at appropriate boundaries.

**Question 10.** When can a design be considered easily testable?

**Answer:** When state can be set up, behavior triggered, results observed, dependencies isolated, tests reproduced, and discrepancies diagnosed through mechanisms with clear permissions and scope.

## 18. Summary

Designing for observable behavior without arbitrarily exposing internals is a balance between testability and encapsulation:

- Behavioral contracts must describe inputs, outputs, states, errors, permissions, and side effects in business terms.
- Callers need to observe what is promised; they do not need table names, private methods, cache structures, or secrets.
- Responses, status resources, domain events, logs, metrics, traces, and audits are distinct observation channels; each needs the right audience and the right data.
- Test seams, interfaces, adapters, and dependency injection allow swapping dependencies without tying business logic to external systems.
- Clocks, random sources, and ID generators can be controlled at appropriate boundaries so tests are repeatable.
- Status query APIs, correlation IDs, idempotency, and synchronization points make asynchronous systems testable.
- Setup, fixtures, sandboxes, and cleanup need clear scope, permissions, ownership, and lifecycles.
- Test support must never become a backdoor; do not open admin permissions, arbitrary endpoints, or sensitive data merely for testing convenience.
- Testability must be considered from requirements and design, not postponed until automation hits roadblocks.
- Tests verify public behavior; lower-level tests may inspect implementation while still avoiding turning private details into external contracts.

**Practical principle:** expose exactly what callers need to know to use and verify behavior; give testers controlled observation and dependency-substitution points; keep state, sensitive data, and implementation details within protected boundaries. A good design makes behavior easy to verify without forcing the system to expose how it is built.
