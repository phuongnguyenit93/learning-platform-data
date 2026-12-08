# Defining Contracts at Service and Partner Boundaries

When software components communicate with each other, each side needs to clearly understand what the other can send, what it will receive, what actions it performs, and how it responds when problems occur. These expectations form a contract at a service boundary or a partner integration boundary. If the contract is ambiguous, a change can break the calling system, cause data to be misinterpreted, create duplicate transactions, or disrupt a business workflow even while each individual service still runs normally.

Defining contracts is a critical step in a testing strategy because it turns expectations between parties into verifiable conditions. Teams need to define contracts covering data structure, business semantics, protocols, errors, security, ordering and timing of processing, and operational limits. The contract is then used as the basis for API testing, contract testing, integration testing, and compatibility testing before release.

## 1. What Is an API Contract and Why Must It Be Clearly Defined?

An API contract is the set of rules agreed upon by a provider and a consumer when exchanging data across an interface. An API may use HTTP/REST, RPC, GraphQL, queue-based messaging, webhooks, file protocols, or a library interface. A contract describes both the form of the exchange and the meaning of the behavior.

A good contract answers the following questions:

- What operations can the caller perform, and under what conditions?
- What structure, types, formats, and constraints apply to input data?
- What data does the provider return, with what meaning and status?
- What errors can occur, and how should the caller handle them?
- How must requests be authenticated, authorized, and data-protected?
- Are there guarantees around ordering, idempotency, response time, or consistency?
- How are version changes communicated and transitioned?

A contract is not merely documentation describing endpoints or JSON schemas. Two systems can exchange structurally valid data and still misinterpret its meaning. For example, an `amount` field may be an integer where one side interprets it as dong and the other interprets it as cents; a `createdAt` field may contain a timestamp without specifying the time zone; a `SUCCESS` status may mean either that the request was accepted or that the transaction is complete. These semantic discrepancies often cause more severe failures than syntax errors.

### Benefits of a Clear Contract

- **Reduces implicit dependencies:** consumers do not need to infer behavior from the provider's source code.
- **Detects breaking changes early:** changes to schemas, statuses, or rules can be checked before deployment.
- **Enables independent development:** teams can build and test against an agreed contract.
- **Improves diagnosability:** errors are categorized and interpreted consistently across parties.
- **Supports partner integration:** responsibilities, limits, security, and incident handling processes are defined upfront.
- **Establishes a foundation for automation:** schema validation, contract tests, and compatibility checks can run in CI.

## 2. Identifying Boundaries and Participating Parties

Before writing a contract, identify which boundary is being described and who is responsible on each side. A large system can have many types of boundaries: between modules within the same application, between internal services, between the platform and external providers, or between the product and customers integrating with the API.

### Distinguishing Provider and Consumer

- **Provider:** publishes the interface, receives requests or events, executes the behavior, and returns results according to the contract.
- **Consumer:** sends requests or receives events, relying on the contract to handle results and error scenarios.
- **Contract owner:** is responsible for maintaining content, approving changes, and coordinating across parties. In some organizations, this responsibility is shared.
- **Operations side:** maintains environments, authentication, monitoring, resource limits, and response procedures when an integration encounters an incident.

A service can be both a provider and a consumer. For example, an order service provides a lookup API for the customer UI while simultaneously consuming a provider's payment API. Therefore, interactions should be mapped per direction rather than viewing a service as a single block.

### Mapping Interaction Flows Before Defining Contracts

For each critical business flow, record:

- The component initiating the interaction and the receiving component.
- The protocol or transport mechanism.
- The data sent and the response received.
- The component responsible for authentication, authorization, and data validation.
- The state stored on each side and the authoritative source of truth.
- How timeouts, retries, errors, and late responses are handled.
- The impact if one side stops operating or changes versions.

For example, a payment flow might consist of the UI calling the order service, the order service calling the payment gateway, the payment gateway sending a webhook, and then the order service updating its state and emitting an event to the warehouse. Each arrow is a boundary that needs a contract definition. A webhook is a separate interaction, even though it belongs to the same payment business flow.

```mermaid
flowchart LR
    U[Customer Application] -->|Create order| O[Order Service]
    O -->|Payment request| P[Payment Provider]
    P -->|Result webhook| O
    O -->|Order paid event| W[Warehouse Service]
    U -->|Query status| O
```

### Defining Scope of Responsibility

The contract needs to clarify which side is responsible for each control. The provider typically validates data and access permissions before processing; the consumer must still send valid data and handle responses as specified. For webhooks, the provider must authenticate the origin and define the redelivery policy; the consumer must verify signatures, prevent duplicate processing, and manage late-arriving events.

Never assume that because one side has performed a check, the other side does not need to check. Trust boundaries must be protected on the receiving side, because data and requests can arrive from multiple sources or be altered in transit.

## 3. Essential Components of a Contract

An API contract should describe all aspects necessary for predictable behavior. Not every interface requires the same level of detail, but the following items are a useful starting point.

### Identification and Purpose

Record the interface name, version, business purpose, owner, consumers, and applicable environments. Clearly define the scope: whether this API is used to create a request, query a status, or confirm that a transaction has completed.

### Protocol and Exchange Format

Describe the protocol, methods, paths, headers, encoding, schemas, and transport mechanisms. For an HTTP API, state the method, path, content type, authentication scheme, and key status codes. For events, describe the event name, envelope, metadata, payload schema, and delivery mechanism.

### Input Data

Each field should specify:

- Name and business meaning.
- Data type, format, and unit.
- Whether it is required or optional; default value if any.
- Length limits, value ranges, precision, and rounding rules.
- Rules for null, empty strings, omitted fields, and unsupported fields.
- Validation, normalization, and encoding rules.
- Valid and invalid examples.

Distinguish between an omitted field and a field with a `null` value. One side may interpret an omitted field as "keep the current value," while `null` means "clear the value." If not clearly stated, partial updates can cause data loss.

### Output Data and Status Semantics

Describe the response schema, required fields, data types, units, ordering if meaningful, and relationships between fields. Clearly define business statuses. For example, `ACCEPTED` only confirms that the request was received; it does not necessarily mean the payment succeeded. If processing is asynchronous, the contract must indicate how to query or receive the final result.

### Error Behavior

The contract needs to specify the categories of errors that can occur, how errors are represented, stable error codes or types, actionable information that can be used for handling, and which cases are retryable. Callers should not be forced to parse free-form text messages to decide what action to take.

### Security and Privacy

Specify authentication mechanisms, required permissions, data scopes, tenant isolation rules, sensitive data, encryption requirements, message signatures, and retention policies. Do not include real tokens, secret keys, or personal data in contract examples.

### Operational Limits and Characteristics

Define payload size limits, record count limits, pagination, rate limits, timeouts, retries, expected throughput, response times, availability levels, and maintenance policies if they affect consumers. Clearly state whether commitments are targets, hard limits, or reference metrics.

## 4. Defining Contracts for Synchronous APIs

Synchronous APIs typically return a response within the same interaction. HTTP/REST is a common example, though the principles also apply to RPC and networked function-call interfaces.

### Methods and Operation Semantics

Do not just list endpoint names; describe the meaning and side effects of the operation. With HTTP, methods are typically used by convention:

| Method | Common Meaning | Points to Specify in the Contract |
|---|---|---|
| GET | Read a resource or data | Filter parameters, pagination, caching, read permissions, and consistency |
| POST | Create a resource or perform an operation | Creation rules, duplicate request handling, and response codes |
| PUT | Replace the entire representation of a resource | Meaning of omitted fields, idempotency, and concurrent updates |
| PATCH | Partially update a resource | Semantics of omitted fields, null, update operations, and conflicts |
| DELETE | Delete or mark a resource as deleted | Physical or logical deletion, result when the resource does not exist |

Do not infer the entire behavior from the method name alone. For example, a `POST /payments` API may create a payment request, yet also require an idempotency key so the caller can safely retry when no response is received.

### Status Codes and Response Structure

Define HTTP status codes and response schemas by scenario. For example:

```http
POST /v1/orders
Content-Type: application/json
Idempotency-Key: 7d2a-example-key

{
  "customerId": "C-1024",
  "currency": "VND",
  "items": [
    { "productId": "P-18", "quantity": 2 }
  ]
}
```

Response when the order is created:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "orderId": "O-9001",
  "status": "PENDING_PAYMENT",
  "currency": "VND",
  "totalAmount": 240000,
  "createdAt": "2026-11-16T09:30:00Z"
}
```

This example must be interpreted according to the contract: whether `totalAmount` is in dong or a smaller unit; `createdAt` uses UTC; `PENDING_PAYMENT` means the order has been created but payment has not yet been confirmed. Example values do not replace field definitions and business rules.

### Pagination, Filtering, and Sorting

For APIs that return lists, the contract should describe:

- How page numbers or cursors are passed.
- Default and maximum page sizes.
- Which fields may be filtered and the filter syntax.
- Supported sort fields and default ordering.
- How records changing while the client traverses pages are handled.
- Pagination metadata and termination conditions.

Cursor pagination can be more stable than offset pagination when data changes continuously, but the contract must describe whether the cursor expires and whether it is tied to a specific filter/sort. Clients should not rely on arbitrary ordering if the API does not guarantee order.

### Idempotency and Concurrent Updates

Idempotency means performing the same request multiple times produces the same business effect as performing it once, within a defined scope. This is especially important for operations such as creating payments, placing orders, or transferring funds when the client might time out and not know whether the server has processed the request.

The contract must specify:

- Which header or field carries the idempotency key.
- The uniqueness scope of the key and how long the key is retained.
- What happens when the same key is sent with a different payload.
- What result is returned when a duplicate request is received.
- How two concurrent requests with the same key are handled.

For concurrent updates, versions, ETags, or optimistic locking mechanisms can be used. The contract should describe how the client detects conflicts and what follow-up action to take, rather than silently overwriting data.

## 5. Defining Contracts for Asynchronous APIs and Events

In asynchronous communication, the sender usually does not receive the final business outcome in the same call. Messages may be queued, processed later, redelivered, or arrive out of order. The contract must describe these characteristics so the receiver can build appropriate handling.

### Event Envelope and Payload

An event typically has a common metadata section (envelope) and a business data section (payload). Metadata may include:

- `eventId`: unique identifier of the event.
- `eventType`: event type and schema version.
- `occurredAt`: timestamp when the event occurred.
- `producer`: system that emitted the event.
- `correlationId`: identifier of the related business flow.
- `aggregateId`: identifier of the business entity, if applicable.
- `payload`: data of the event.

Example:

```json
{
  "eventId": "EV-30021",
  "eventType": "payment.completed.v1",
  "occurredAt": "2026-11-16T09:32:10Z",
  "producer": "payment-service",
  "correlationId": "REQ-8812",
  "aggregateId": "O-9001",
  "payload": {
    "orderId": "O-9001",
    "paymentId": "PAY-501",
    "amount": 240000,
    "currency": "VND"
  }
}
```

The contract needs to define units, statuses, required fields, extensibility, and compatibility rules for the payload. `eventId` needs clear semantics so the consumer can recognize already-processed events; `occurredAt` is not necessarily the time the consumer received the message.

### Delivery, Ordering, and Duplicate Handling

Do not assume a message is delivered only once if the platform does not guarantee it. Many systems use at-least-once delivery, meaning a message may be redelivered. Consumers typically need idempotent processing by recording processed event markers or using a unique business key.

The contract needs to answer:

- Is delivery at-most-once, at-least-once, or subject to another guarantee?
- Is ordering guaranteed globally, per partition, per aggregate, or not guaranteed?
- What are the retry policy, backoff intervals, and maximum retry count?
- Where are unprocessable messages routed, such as a dead-letter queue?
- When does the consumer need to acknowledge the message?
- How are stale or late-arriving events handled?
- Is there a replay mechanism, and what must the consumer prepare for?

If two events `payment.completed` and `payment.refunded` arrive out of order, the consumer needs to use a version or business state to avoid moving a transaction from `REFUNDED` back to `PAID`. The contract should describe state invariants and how invalid event transitions are resolved.

### Partner Webhooks

A webhook is an HTTP request sent by a provider to a receiver's endpoint when an event occurs. A webhook contract must specify:

- Payload structure, event names, and schema versions.
- How to verify the sender's origin, such as HMAC signatures, timestamps, and replay protection.
- The deadline by which the receiver must return an acknowledgement response.
- Which response status codes are considered successful delivery.
- Retry policy, retry intervals, and redelivery window.
- Possibility of duplicate delivery, out-of-order delivery, and how to re-query events.
- How secrets are rotated and endpoint configuration changes are communicated.

The consumer should verify the signature before trusting the payload, check the timestamp against the allowed window, and process idempotently. The endpoint should typically acknowledge valid receipt quickly and enqueue the work internally; it should not hold the webhook connection open while executing heavy business logic if the partner's contract requires a fast response.

## 6. Defining Errors and Recovery

An error contract must help the caller distinguish errors caused by input, access permissions, resource state, limits, temporary service issues, or internal failures. The caller needs to know which errors are retryable, which require fixing the request, and which must be escalated to operations.

### Consistent Error Structure

An error structure can include a stable code, a human-readable message, actionable details, and a correlation ID. For example:

```json
{
  "error": {
    "code": "ORDER_VERSION_CONFLICT",
    "message": "The order has already been updated by another request.",
    "details": {
      "currentVersion": 8
    },
    "correlationId": "REQ-8812"
  }
}
```

Messages may change to become clearer, so clients should rely on the stable `code` rather than matching the `message` string. Do not return stack traces, query strings, secrets, or sensitive internal data in public responses.

### Error Classification and Retry Behavior

| Error Category | Example | Typically Appropriate Action |
|---|---|---|
| Invalid input | Missing required field, wrong format | Fix data; do not retry the same payload |
| Unauthenticated or unauthorized | Expired token, role not permitted | Refresh credentials or handle permissions; do not loop indefinitely |
| Not found or state conflict | Resource does not exist, version mismatch | Check state and make a business decision |
| Rate-limited | Rate limit or quota exceeded | Honor `Retry-After` or limit policy |
| Transient error | Timeout, dependent service unavailable | Bounded retry with backoff if the operation is safe |
| Unknown internal error | Unexpected server error | Record correlation ID, handle per policy, and avoid infinite retries |

Retrying is only safe when the contract clearly defines idempotency or when the operation produces no side effects. For non-idempotent operations, a timeout does not tell the client whether the server has already executed the operation. The client needs to query the status or use an idempotency key before resending.

### Timeouts, Retries, and Backoff

The contract or integration guide should specify reasonable connection and response timeouts, retry counts, wait intervals, jitter, and stop conditions. Simultaneous retries without waiting intervals can overload an already strained service even further. Exponential backoff with jitter generally helps spread out retry attempts, though specific values must fit the service's capacity and business deadlines.

If an API returns `429 Too Many Requests` or `503 Service Unavailable`, the contract may use `Retry-After` to guide when to retry. The caller must respect limits and not configure retry policies that exceed the provider's capacity.

## 7. Security, Identity, and Trust Boundaries

The contract must describe how parties identify each other, verify permissions, and protect data. Security should not simply be written generically as "use HTTPS"; it must specify who can call which operations and what data may be accessed.

### Authentication and Authorization

Distinguish authentication from authorization. Authentication determines who the caller is; authorization determines what that party is allowed to do with which resources. The contract must state the token, certificate, or signature mechanism, permission scopes, lifetimes, refresh flows, and revocation procedures if applicable.

For multi-tenant systems, define how the tenant is identified and ensure every query, operation, event, and cache maintains proper tenant isolation. Do not trust a `tenantId` sent directly by the client if the authenticated identity does not have permission for that tenant.

### Data Protection

Identify which fields are personal, financial, or confidential data; which fields are allowed to be returned; and which fields must be masked or omitted from logs. Specify encryption requirements in transit and at rest if within the contract's scope, retention periods, permitted usage, and rules for data deletion or export.

### Signatures and Replay Protection

For webhooks or callbacks, digital/HMAC signatures help verify that a message comes from a valid sender and has not been tampered with. To prevent replay attacks, the contract should specify timestamps, nonces or event IDs, accepted time windows, and key management procedures. Signature verification must be performed on the exact byte payload according to the agreed rules; normalizing JSON differently on each side can cause signature mismatches.

### Do Not Leak Sensitive Information

Error responses and logs must avoid exposing tokens, passwords, API keys, card details, personal data, or full payloads when unnecessary. Use correlation IDs to investigate across parties. If a partner needs evidence, provide only the minimum information permitted to be shared.

## 8. Non-Functional Contracts and Operational Limits

An API can be schema-valid yet unusable if responses are too slow, frequently throttled, or lack recovery mechanisms. Therefore, contracts at service and partner boundaries must record key operational characteristics.

| Topic | Content to Define | Testing or Evidence |
|---|---|---|
| Latency | P50/P95/P99 targets, timeouts, and load conditions | Performance testing and per-endpoint latency monitoring |
| Throughput | Number of requests or events within a time window | Load testing, burst testing, and scalability checks |
| Rate limit | Limits per key, user, tenant, or endpoint | Threshold testing, 429 responses, and Retry-After |
| Size | Payload, file, element count, and field length limits | Boundary size testing and oversized payload testing |
| Availability | Uptime targets, maintenance windows, and incident notices | Health check testing, failover, and monitoring |
| Consistency | Time for data to become consistent and authoritative source of truth | Read-after-write testing, delayed updates, and reconciliation |
| Recovery | RPO/RTO or recovery deadlines if committed | Backup/restore drills and integration recovery drills |
| Support | Contact channels, response times, and escalation process | Incident drills and verification of coordination workflows |

Do not put arbitrary numbers into the contract. Thresholds must be based on business needs, technical capability, expected load, and mutual agreement. Clearly distinguish service level objectives (SLOs), service level agreements (SLAs), and internal tracking metrics if the organization uses those terms.

## 9. Versioning and Compatibility

Contracts have a lifecycle. Providers may need to add fields, change rules, remove endpoints, or fix bugs. Consumers may also need time to deploy updates. Version management enables controlled change.

### Compatible vs. Breaking Changes

A backward-compatible change allows existing consumers to continue operating under the old contract within committed conditions. A breaking change means consumers may have to modify code or change behavior.

Common examples:

| Change | Potential Impact | What to Evaluate |
|---|---|---|
| Add an optional response field | Usually compatible if consumers ignore unknown fields | Whether clients use strict parsers |
| Add an enum value | Can break consumers assuming only old values exist | Whether clients handle unrecognized values |
| Rename or remove a field | Usually a breaking change | Which consumers are currently using that field |
| Change field type or unit | Can corrupt data without causing syntax errors | Type, unit, precision, and semantics |
| Change error code or status meaning | Can alter handling logic | Clients branching on codes and statuses |
| Change event ordering or delivery | Can break state handling | Consumers relying on ordering or single-delivery assumptions |

Adding a field is not always safe. A consumer may use strict deserialization or treat any new enum value as an error. Contracts should require consumers to handle unknown fields and values according to an agreed policy, or the provider should introduce a new version when compatibility cannot be guaranteed.

### Versioning Strategies

Common strategies include URL versioning like `/v1/orders`, version headers, schema versions for events, or contract-content versioning. No single approach fits every system. What matters is defining:

- How consumers select a version.
- How long a version is supported.
- How changes and deprecation deadlines are communicated.
- How old and new versions run in parallel.
- How in-flight data or pending events are migrated.
- Criteria for retiring an old version.

### Contract Change Process

1. Propose the change along with its business or technical rationale.
2. Identify affected consumers, providers, and integration flows.
3. Classify compatibility level and risk.
4. Update schemas, documentation, examples, and contract tests.
5. Run checks with relevant consumers/providers.
6. Communicate, deploy in a safe order, and monitor errors.
7. Retire the old version according to the agreed plan.

For breaking changes, deployment is usually safer when the provider supports both the old and new versions during a transition period. Consumers migrate to the new version, confirm migration via telemetry, and only then does the provider remove the old version once the deadline passes and no consumers remain.

## 10. Contract Testing Between Provider and Consumer

Contract testing verifies that a communicating party meets expectations defined at the boundary. The goal is to detect mismatches between parties without always running the entire integrated system.

### Provider Contract Testing

Provider tests verify that the providing service conforms to its published contract. Tests can send sample requests and verify response codes, schemas, required fields, error rules, security, and key behaviors.

For example, for an order lookup API, provider tests can verify:

- Existing orders return the expected structure and status.
- Non-existent orders return the error code defined by the contract.
- Unauthorized users cannot read orders belonging to another tenant.
- Currency and amount fields have the right units, types, and precision.
- Additional fields do not alter the meaning of existing fields.

### Consumer Contract Testing

Consumer tests verify how the consumer uses the provider and which expectations the consumer actually depends on. In consumer-driven contract testing, the consumer describes the required interactions and shares the expected contract with the provider. The provider runs verification to ensure those interactions remain supported.

Consumer tests should avoid locking down details outside the contract. If a consumer only needs `orderId` and `status`, it should not require the provider to return every unnecessary internal field. Small, focused contracts reduce coupling and make changes safer.

### Schema Compatibility Testing

Schema validation verifies that messages conform to the defined structure. However, schema validation does not fully prove business semantics. A `status` field may be a valid string type while carrying a value the consumer does not understand; a monetary amount may be a valid number in the wrong unit.

Therefore, combine:

- Schema and data type checks.
- Business rule and invariant checks.
- Error code and status checks.
- Cross-version compatibility checks.
- Behavior checks when data is missing, extra, null, or contains new values.

### When Is Integration Testing Needed?

Contract tests are typically faster and more isolated, but they do not verify full network behavior, configuration, real authentication, or distributed state. Integration tests are still needed for risks such as data transactions, retries, timeouts, serialization, queues, webhooks, and real dependencies. Selective E2E tests verify complete business flows.

| Test Type | What It Verifies | Main Limitation |
|---|---|---|
| Schema test | Message structure matches definition | Does not fully verify semantics and behavior |
| Consumer contract test | Provider supports interactions needed by consumer | Does not test all consumers or all operational conditions |
| Provider contract test | Provider satisfies published contract | Does not guarantee real deployment configuration and network |
| Integration test | Components collaborate in an integrated environment | Can be slow and harder to isolate root cause |
| E2E test | Complete business flow across multiple components | Expensive, environment-sensitive, and hard to diagnose |

## 11. Documenting Contracts So They Are Verifiable

Contracts should be stored in a readable, version-controlled format that tools can consume. For HTTP APIs, OpenAPI is commonly used to describe endpoints, schemas, security schemes, and responses. For events, AsyncAPI or a schema registry with formats such as JSON Schema, Avro, or Protobuf can be used depending on the system.

An API description should include:

- Name, purpose, owner, and version.
- Endpoints, methods, headers, and authentication mechanisms.
- Request/response schemas with required fields, optional fields, and examples.
- Status codes and error structures.
- Business semantics, units, statuses, and invariants.
- Limits, timeouts, retries, idempotency, and pagination.
- Compatibility rules and deprecation policy.
- Test cases or links to the contract test suite.

Documentation should not only be updated after code changes. For major changes, teams can use contract-first: agree on the contract upfront, review with consumers, generate mocks or stubs, and then develop provider and consumer in parallel. If implementing code-first, documentation must be auto-generated or updated from code while still requiring review of semantic changes.

### Simple Schema Example

```yaml
Order:
  type: object
  required:
    - orderId
    - status
    - currency
    - totalAmount
  properties:
    orderId:
      type: string
      description: Unique identifier of the order
    status:
      type: string
      enum:
        - PENDING_PAYMENT
        - PAID
        - CANCELLED
    currency:
      type: string
      description: ISO 4217 currency code
      example: VND
    totalAmount:
      type: integer
      minimum: 0
      description: Amount in the smallest unit defined for the currency
```

The schema above is only an abbreviated example. In a real contract, you must clearly define the unit of `totalAmount`, rounding rules, new enum values, state transitions, and conditions under which an order may not yet have a final total amount.

## 12. Defining Contracts with External Partners

Partner integrations carry additional risk because the two parties do not share control over source code, release schedules, infrastructure, and support processes. The contract must cover both technical aspects and operational and coordination responsibilities.

### Information to Agree Upon Before Integration

- Sandbox, staging, and production environments; how accounts and credentials are provisioned.
- Endpoints, IP allowlists, or network requirements if applicable.
- Authentication mechanisms, signatures, key rotation, and permission revocation.
- Schemas, request/response examples, and error code sets.
- Request limits, quotas, timeouts, and retry policies.
- How webhooks, duplicate events, out-of-order events, and replays are handled.
- Reconciliation procedures, handling ambiguous transaction outcomes, and reversals.
- Maintenance schedules, change notifications, versioning, and deprecation timelines.
- Support channels, incident priority levels, and response times.
- Data protection, retention, deletion, and breach notification requirements where applicable.

### Handling Ambiguous Outcomes

A common scenario occurs when a client sends a payment request, the partner processes it, but the response is lost. The client sees only a timeout and does not know whether the transaction succeeded or failed. The contract must specify how to query status by reference ID, use idempotency keys, run periodic reconciliation, or contact support. Do not automatically create a new transaction simply because no response was received.

### Partner Integration Testing

Before connecting to production, verify:

- Success cases, rejections, authentication errors, and invalid data.
- Timeouts at different stages and malformed responses.
- Retries, idempotency, duplicate webhooks, late webhooks, and out-of-order webhooks.
- Rate limits, quotas, large payloads, and traffic bursts.
- Certificates, signatures, token lifetimes, and secret rotation procedures.
- Reconciliation when the two sides' states diverge.
- Compatibility when the partner adds fields or changes versions.

Sandboxes do not always fully simulate production. Behaviors that cannot be tested in the sandbox must be documented, and monitoring, phased rollouts, or post-deployment verification checks should be added.

## 13. Monitoring and Maintaining Contracts Throughout Their Lifecycle

A contract should be treated as an owned asset. When an API changes, documentation, schemas, tests, examples, and consumer records must be updated in sync.

A management process may include:

1. Store contracts in version control or a managed registry.
2. Assign an owner and maintain a list of related consumers/providers.
3. Review contract changes like code reviews.
4. Run schema validation and contract tests in CI.
5. Check compatibility before release.
6. Track versions in use and consumers that have not yet migrated.
7. Communicate changes, migration deadlines, and retirements according to plan.
8. Periodically review endpoints, events, and fields that are no longer used.

### Observing Real Behavior

Logs, metrics, and traces should help identify the API version, consumer, error codes, latency, and correlation IDs without exposing sensitive data. These signals help detect consumers still calling old versions, rising error rates after a change, or a partner violating limits.

Track:

- Request success and failure rates by endpoint, version, and consumer.
- Latency percentiles and timeout counts.
- Retry rates, duplicate requests, and webhook redeliveries.
- Counts of schema errors or unrecognized enum values.
- Old version usage ratios and unmigrated consumers.
- Reconciliation discrepancies between systems.

## 14. End-to-End Example: Contract Between an Order Service and a Payment Partner

Suppose an order service integrates with a payment provider. The team needs to define contracts for both the payment creation API and the result webhook.

### Payment Request Contract

| Component | Rules to Agree Upon |
|---|---|
| Request | `orderId`, `amount`, `currency`, `returnUrl`, and idempotency key |
| Authentication | Service credentials or signing mechanism supported by both parties |
| Success on receipt | Return `paymentId` and `PENDING` status or redirect URL |
| Input errors | Stable error codes for invalid amount, currency, or order |
| Timeout | Client queries by reference ID or resends with the same idempotency key |
| Idempotency | Same key and same payload return the already-created transaction result; a different payload must follow conflict rules |

### Webhook Contract

| Component | Rules to Agree Upon |
|---|---|
| Event ID | Unique identifier to prevent duplicate processing |
| Event type | `payment.completed`, `payment.failed`, `payment.refunded` and schema version |
| Signature | Verify HMAC or signature mechanism per the partner's specification |
| Timestamp | When the event occurred and replay-protection window |
| Retry | Redelivery conditions, attempt count, and intervals between attempts |
| Ordering | Do not assume ordering if the partner does not commit to it; check state and version |
| Acknowledgement | Acknowledgement response confirming valid receipt within the specified time |

### Key Test Cases

1. Send a valid request and verify the initial status is `PENDING`.
2. Resend with the same idempotency key and payload; verify no new payment is created.
3. Send the same key with a different payload; verify the provider returns a conflict error per the contract.
4. Simulate a timeout after the provider has created the transaction; query status before deciding to resend.
5. Send the `payment.completed` webhook twice; verify the order transitions state only once.
6. Send the `payment.refunded` webhook before an older `payment.completed` event; verify the state does not regress.
7. Send a webhook with an invalid signature or an overly stale timestamp; verify it is rejected and does not modify data.
8. Simulate the partner being rate-limited or unavailable; verify retries, alerts, and reconciliation work properly.
9. Add a new field to the payload; verify the consumer handles it according to the unknown-fields policy.

### Evidence to Approve the Integration

Before release, the team needs agreed schemas and documentation, provider/consumer contract test results, integration test results for retries and webhooks, security verification, timeout/rate limit configurations, reconciliation procedures, and incident support channels. Risks that cannot be tested in the sandbox must be recorded along with monitoring measures or rollout limits.

## 15. Common Pitfalls When Defining Contracts

- **Describing only JSON structure:** a valid schema does not guarantee correct units, statuses, and business meaning.
- **Not distinguishing acceptance from completion:** an HTTP-level success response may only confirm that the request was received.
- **Ignoring null and missing fields:** these two states can carry different update meanings.
- **Assuming messages arrive once or in order:** queues and webhooks can deliver duplicates, delays, or out-of-order messages.
- **Retrying every error:** unsafe retries can create duplicate transactions or amplify load when a service is overloaded.
- **Using free-form messages as error codes:** wording changes can break client logic.
- **Adding enum values without checking consumers:** consumers may fail upon receiving new values.
- **Not identifying owners and consumers:** contract changes may never reach affected parties.
- **Testing only with mocks:** mocks may not reflect real serialization, authentication, configuration, and provider behavior.
- **Treating sandbox as equivalent to production:** some limits and incidents only appear in the real environment.
- **Having no version retirement process:** old consumers may continue relying on changed APIs.
- **Putting sensitive data into logs or examples:** documentation and operational signals must also comply with data protection policies.

## 16. Checklist Before Publishing or Changing a Contract

**Scope and Responsibility**

- Have the provider, consumers, owner, and related business flows been identified?
- Are trust boundaries and validation responsibilities clear on each side?
- Have the authoritative source of truth and business statuses been agreed upon?

**Schema and Semantics**

- Are required, optional, null, type, unit, and constraint details described?
- Do status codes and errors have stable, machine-processable meanings?
- Are synchronous, asynchronous, retry, ordering, and idempotency behaviors clear?

**Security and Operations**

- Are authentication, authorization, signatures, and replay protection defined?
- Have timeouts, rate limits, payload sizes, and throughput limits been agreed upon?
- Are logs, metrics, traces, reconciliation, and support workflows sufficient for operations?

**Compatibility and Testing**

- Is the change backward-compatible? Which consumers are affected?
- Are appropriate schema validation, consumer/provider contract tests, and integration tests in place?
- Have versions, migration deadlines, and deprecation dates been communicated?
- Are test evidence and sign-off for remaining risks documented?

## Conclusion

Contracts at service and partner boundaries define how parties exchange data, interpret business meaning, handle errors, and satisfy security and operational requirements. A complete contract must describe schemas, semantics, statuses, delivery, limits, versioning, and each party's responsibilities. When managed as an owned asset and verified through schema validation, contract tests, integration tests, and operational monitoring, contracts enable teams and partners to evolve more independently while preserving system compatibility and reliability.
