# Calling External Services

## 1. Calling External Services in Application Integration

An application rarely operates in isolation. It frequently needs to exchange data with payment systems, identity services, shipping platforms, CRMs, ERPs, notification systems, data services, or applications operated by partners. Calling these systems forms the integration boundary between the current application and the external environment.

In a Domain-Specific Language (DSL) for application integration, **external service invocation** is the capability to describe and execute a request to another system, receive a response or track an asynchronous result, and bring that data and state back into an internal process.

Example of an order integration DSL:

~~~text
service payment_gateway {
    protocol = http
    base_url = "https://payments.example"
    authentication = oauth2("payment-client")
}

task "authorize-payment" {
    call payment_gateway.post(
        "/v1/authorizations",
        body = {
            orderId = order.id,
            amount = order.total.amount,
            currency = order.total.currency
        }
    )
    timeout = 3s
}
~~~

This example only illustrates the syntax idea. A real DSL must clearly define endpoint resolution, authentication, request serialization, response validation, error handling, timeouts, retries, access permissions, and how results are recorded.

Calling an external service is not just sending an HTTP request. It is an operation across different trust and reliability boundaries. The calling system does not fully control the state, performance, data, or release schedule of the called system. Therefore, the DSL must provide an integration contract that is verifiable, observable, and operable.

## 2. Why Model Service Calls?

If every call is scattered across code, rules for endpoints, authentication, timeouts, and error handling easily become duplicated or inconsistent. An integration DSL can consolidate these decisions into structured declarations.

Key benefits:

- Describe services, operations, and exchanged data using business-aligned concepts.
- Separate process logic from HTTP client or SDK details.
- Reuse endpoint configurations, authentication, and connection policies.
- Validate requests and responses against schemas.
- Standardize timeouts, retries, circuit breakers, and rate limits.
- Manage API versions and compatibility.
- Control access permissions to services and data.
- Track calls through logs, metrics, and distributed traces.
- Support mocks, sandboxes, and contract testing.

For example, multiple workflows may share the customer service. Instead of each workflow building URLs, headers, and error handling on its own, the DSL can reference a centrally managed service definition.

### 2.1. Separating Business Intent from Protocol

A process may need to check delivery status. The business intent is to retrieve the status of a shipment by tracking number. The implementation could be REST, GraphQL, gRPC, or a message query. If the DSL ties all logic directly to an HTTP library, changing the protocol makes the workflow dependent on the implementation.

An operation can be expressed at the domain level:

~~~text
shipment = shipping.lookup(tracking_number)
~~~

The underlying adapter is responsible for translating that operation into the appropriate request for the partner's system.

### 2.2. Do Not Hide Important Semantics

Abstraction must not lose information about timeouts, consistency, idempotency, or errors. The DSL should surface properties that affect operational behavior and cost, even while hiding socket or HTTP header details.

## 3. Types of Communication with External Services

Not every system provides the same protocol. A DSL needs a model flexible enough to integrate multiple communication styles.

### 3.1. REST and HTTP APIs

REST APIs typically exchange resources or operations over HTTP methods and URLs:

- GET to read a resource.
- POST to create a resource or perform an operation.
- PUT to replace a resource representation per contract.
- PATCH to perform a partial update.
- DELETE to request deleting or cancelling a resource.

HTTP status codes, headers, and bodies together form the response. Clients must adhere to the semantics of the specific API rather than relying solely on the method.

### 3.2. GraphQL

GraphQL typically exposes a single endpoint where clients send queries or mutations describing the data to fetch or change. Mapping must handle schemas, variables, selection sets, field-level errors, and cases where the HTTP response succeeds while the GraphQL payload contains `errors`.

### 3.3. gRPC

gRPC uses service contracts and message types, typically defined with Protocol Buffers. It supports unary calls and streaming. Clients must understand deadlines, status codes, metadata, channel lifecycles, and protobuf schema compatibility.

### 3.4. SOAP and XML Services

Some enterprise systems still use SOAP, WSDL, and XML schemas. Adapters must handle namespaces, envelopes, faults, certificates, and specific serialization rules.

### 3.5. Message Brokers

Instead of calling directly and waiting for a response, an application can send messages to a queue or topic. Producers and consumers communicate indirectly via a broker. Delivery semantics, message keys, schemas, acknowledgements, retries, and dead-letter handling must be defined.

### 3.6. Webhooks

A webhook is a callback from an external service into the application's endpoint when an event occurs. The application must verify signatures, check timestamps, deduplicate events, and respond quickly before performing long-running work.

### 3.7. File Transfer

Some integrations use SFTP, object storage, or scheduled file exchanges. The DSL can describe destinations, formats, checksums, encryption, naming conventions, and import/export states.

### 3.8. Database Links or Connectors

Some systems integrate via connectors or database queries. This is a particularly sensitive boundary because clients can access data directly. Permissions, schemas, and transaction boundaries must be restricted.

### 3.9. Choosing a Protocol

| Need | Commonly suitable integration style |
|---|---|
| Reading or manipulating resources over HTTP | REST |
| Client selects queried data structure | GraphQL |
| Service-to-service communication with strict contracts | gRPC |
| Enterprise systems using XML contracts | SOAP |
| Decoupled and asynchronous processing | Message broker |
| Receiving notifications when events occur | Webhook |
| Exchanging batches or large files | File transfer |

The final choice also depends on partner capabilities, latency, throughput, security, and operational requirements.

## 4. Declaring Services in a DSL

A service definition describes how the application connects to an external system.

### 4.1. Service Information

Common properties:

- Logical name of the service.
- Protocol or transport.
- Base endpoint.
- API version.
- Authentication scheme.
- Request/response schemas.
- Default timeout.
- Connection pool.
- Retry and circuit breaker policies.
- TLS and certificate policies.
- Rate limits.
- Environment bindings.

### 4.2. Illustrative Service Declaration

~~~text
service "customer-directory" {
    protocol = http
    base_url = env("CUSTOMER_API_URL")
    api_version = "v2"
    authentication = workload_identity("customer-reader")
    timeout = 2s
    tls = required
}
~~~

The base URL comes from environment configuration or service discovery. Never embed credentials in URLs or DSL source.

### 4.3. Service Aliases

Workflows should call services by logical name rather than repeating hosts:

~~~text
customer = customer_directory.get_customer(customer_id)
~~~

Aliases allow switching endpoints across development, staging, and production without editing business logic.

### 4.4. Service Catalog

A large system may have a catalog defining services, owners, purposes, operations, data classifications, SLAs, and operational contacts. The DSL can reference the catalog so the compiler checks names and contracts.

### 4.5. Environment Binding

~~~text
environment "development" {
    bind customer_directory -> "https://customer-dev.example"
}

environment "production" {
    bind customer_directory -> "https://customer.example"
}
~~~

Bindings must be controlled so a workflow running in production cannot accidentally call a test endpoint or vice versa.

### 4.6. Service Ownership

Each service definition should have an owner or responsible team. When an endpoint or contract changes, the integration team needs to know who has approval authority and who receives alerts.

## 5. Operation Contracts

A service definition specifies where to connect; an operation contract describes a specific action.

### 5.1. Operation Name

Operation names should reflect domain meaning, such as `lookupCustomer`, `authorizePayment`, or `createShipment`. Names should not merely be a generic HTTP method when a clearer business name can be provided.

### 5.2. Input Schema

The input schema defines fields, types, required/optional flags, constraints, and the meaning of each value.

### 5.3. Output Schema

The output schema defines the success response and possible return variants. Do not treat every response as a single object if the API has multiple outcome states.

### 5.4. Error Contract

Operations should describe error codes, error categories, retryability, and appropriate actions. Free-form messages are not a stable contract.

### 5.5. Side-Effect Declarations

Read operations typically carry different risks than operations that create transactions or delete resources. The DSL can mark operations as read-only, idempotent, mutating, or irreversible to apply appropriate policies.

### 5.6. Example Contract

~~~text
operation "authorize-payment" {
    service = payment_gateway
    method = POST
    path = "/v1/authorizations"

    input {
        order_id: String required
        amount: Money required
        payment_method: PaymentMethod required
    }

    output PaymentAuthorization

    errors {
        INSUFFICIENT_FUNDS
        INVALID_PAYMENT_METHOD
        RATE_LIMITED retryable
        TEMPORARY_UNAVAILABLE retryable
    }
}
~~~

This is illustrative syntax. Contracts should be validated against OpenAPI, protobuf, or the partner's official schema if available.

## 6. Constructing Requests

A request typically consists of an endpoint, method, path parameters, query parameters, headers, and a body.

### 6.1. Path Parameters

Path parameters identify resources:

~~~text
GET /v2/customers/{customerId}
~~~

Values must be URI-encoded. Never concatenate untrusted data directly into URLs.

### 6.2. Query Parameters

Query parameters are typically used for filtering, pagination, sorting, or projection:

~~~text
GET /v2/orders?status=PAID&limit=50
~~~

The DSL must handle encoding, repeated keys, and rules for null values or empty collections.

### 6.3. Headers

Headers may carry content type, accept, correlation ID, idempotency key, conditional request headers, and metadata per contract. Never put secrets into arbitrary headers or log all headers indiscriminately.

### 6.4. Request Body

The body may be JSON, XML, protobuf, or binary. The serializer must follow the API's schema and content type.

### 6.5. Request Composition

Requests should be constructed from typed inputs or DTOs. Directly converting an internal object into a payload can accidentally send disallowed fields.

### 6.6. Pre-Send Validation

Validate required fields, ranges, formats, enums, and invariants before making network calls. This avoids sending requests guaranteed to fail and reports errors right where configuration occurs.

### 6.7. Request Size

Limit body size, element counts, and nested object depth. Oversized payloads can increase memory usage and latency or be rejected by gateways.

## 7. Endpoints, DNS, and Service Discovery

Endpoints can be static or dynamically resolved.

### 7.1. Static Endpoints

Static endpoints suit small systems or partners with stable addresses. Manage them in environment configuration rather than scattering URLs across multiple workflows.

### 7.2. Service Discovery

In cloud or microservice environments, instance addresses can change. Service discovery locates active endpoints through a registry or orchestration platform.

### 7.3. DNS

DNS resolves hostnames to IP addresses. Consider TTLs, caching, split-horizon DNS, and behavior when records change.

### 7.4. Load Balancing

Requests may be distributed through a load balancer. Clients must understand connection reuse, health checks, retries, and session affinity if the service requires it.

### 7.5. Endpoint Allowlists

For user-configured endpoints, allowlist appropriate hosts or domains. Do not allow the DSL to arbitrarily call internal addresses or metadata endpoints, as this can introduce SSRF.

### 7.6. Proxies

Proxies can be used for egress control, auditing, or connecting over private networks. Configure TLS and certificate validation properly, and prevent proxies from becoming places where secrets are logged.

### 7.7. Multi-Region

Regional endpoints can reduce latency and improve availability. Determine whether data is allowed to cross regions, how regions are selected, and failover behavior.

## 8. Authentication and Authorization

Calling an external service requires proving the caller's identity and being authorized to perform the operation.

### 8.1. API Keys

An API key is a simple credential, usually sent in a header. Scope, rotation, expiry, and access permissions must be restricted. Avoid embedding keys in source or query strings whenever possible.

### 8.2. OAuth 2.0

OAuth 2.0 allows clients to obtain access tokens via an appropriate grant. Service-to-service communication typically uses client credentials or workload federation depending on the platform. Tokens need the right audience, scope, and expiry.

### 8.3. OpenID Connect

OIDC adds an identity authentication layer on top of OAuth 2.0. An ID token describes user/client identity in a context; an access token is used to access a resource server. Do not mistakenly use an ID token in place of an access token.

### 8.4. Mutual TLS

mTLS requires both client and server to authenticate with certificates. It is useful for service-to-service communication in controlled networks. Issuance, renewal, trust chains, and revocation must be managed.

### 8.5. Workload Identity

Workload identity lets applications use platform-issued identities instead of storing long-lived access keys. The DSL can reference an identity alias while the runtime verifies the actual identity.

### 8.6. Secret References

If an API key or client secret is needed, the DSL should hold only a secret reference. The runtime resolves it from a secret manager using workload identity and least privilege.

### 8.7. Token Refresh

Access tokens expire. Clients must refresh or acquire new tokens according to the protocol. If multiple requests detect an expired token concurrently, coordinate the refresh to avoid a token refresh storm.

### 8.8. Scope and Audience

Tokens should carry only the necessary scopes and audiences. Broadly scoped tokens or wrong audiences can be abused on other services.

### 8.9. Per-Operation Authorization

Holding a valid credential does not mean permission to call every operation. Permissions should be restricted by service, resource, tenant, and action.

## 9. TLS and Transport Protection

Requests and responses can carry personal data, credentials, or business information.

### 9.1. TLS

TLS encrypts data in transit and authenticates the server via a certificate chain. Clients must enable certificate validation and hostname verification.

### 9.2. Certificate Trust

Never disable certificate checks just to work around environment errors. If using a private CA, configure the trust store properly and manage the certificate lifecycle.

### 9.3. mTLS Certificate Lifecycle

Client certificates must be issued, distributed, renewed, and revoked. An expired certificate can cause all calls to fail.

### 9.4. Data Minimization

Send only fields necessary for the operation. Do not send the entire customer profile if the service only needs a customer ID and country code.

### 9.5. Sensitive Payloads

Do not log request bodies, response bodies, or sensitive headers by default. Use redaction based on schema and sensitivity labels.

### 9.6. Encryption Does Not Replace Authorization

TLS protects the transport channel, not proof that the caller is permitted to access the data. Authentication and authorization must still be checked.

## 10. Timeouts and Deadlines

Network calls can be slow or fail to return a response. Timeouts limit wait time so resources are not held indefinitely.

### 10.1. Connection Timeout

Limits the time spent establishing a connection to the endpoint.

### 10.2. Read or Response Timeout

Limits the time spent waiting for response data after the request is sent.

### 10.3. Overall Request Timeout

Limits the total call duration, potentially covering resolution, connection, writing, and reading depending on the client.

### 10.4. Workflow Deadline

A workflow deadline covers waiting time, retries, and subsequent processing. Do not set per-request timeouts independently while ignoring the overall deadline.

### 10.5. Timeout Propagation

If service A calls B and B calls C, the remaining deadline should be propagated downward. If each layer sets a timeout longer than its caller's, requests can keep running after the caller has given up.

### 10.6. Timeout Does Not Cancel Side Effects

A client timeout only means the client stopped waiting. The server may still be processing or may have already committed. For transaction-creating operations, use an idempotency key and status lookup.

## 11. Handling Responses

Responses may contain success data, errors, metadata, or incomplete states.

### 11.1. HTTP Status

Clients must distinguish success, redirect, client error, and server error statuses. However, status codes must be interpreted per API contract; some APIs return a 2xx status with a business rejection inside the body.

### 11.2. Content Type

Check `Content-Type` before parsing the body. Never assume every response is JSON.

### 11.3. Schema Validation

Parse into a DTO or typed response and validate the schema. If the response is missing required fields or has mismatched types, treat it as a contract/data error.

### 11.4. Empty Responses

Some valid operations return 204 No Content or an empty body. The DSL must support void outputs or optional responses.

### 11.5. Partial Responses

APIs may return partial data or permission-dependent fields. Do not automatically treat missing fields as null or default values.

### 11.6. Response Metadata

Headers may contain pagination cursors, rate limits, request IDs, retry-after hints, or versions. Adapters must preserve metadata needed by the workflow.

### 11.7. Large Responses

For large responses, streaming parsers reduce memory usage. Limit maximum size and close response bodies to release connections.

## 12. Error Mapping

Errors from external systems should be translated into a structured internal error model.

### 12.1. Transport Errors

Examples include DNS failures, connection refused, TLS handshake failures, or socket resets. These typically occur before receiving a business response.

### 12.2. Protocol Errors

Examples include unexpected statuses, malformed responses, wrong content types, or schema mismatches.

### 12.3. Authentication Errors

Expired credentials, wrong audiences, invalid certificates, or rejected tokens.

### 12.4. Authorization Errors

The caller is authenticated but lacks permission to perform the operation.

### 12.5. Business Errors

Examples include insufficient funds, inventory unavailable, or account suspended. These are business outcomes that must be represented as explicit variants.

### 12.6. Error Normalization

An adapter can normalize errors:

~~~text
ExternalError {
    category
    code
    retryable
    retry_after
    correlation_id
    safe_message
}
~~~

Do not collapse all errors into one generic exception, or the workflow will be unable to choose retries, fallbacks, or compensation properly.

### 12.7. Preserve Cause

Preserve technical causes for investigation without exposing secrets or sensitive payloads in public messages. Exception causes can be stored in protected internal logs.

### 12.8. Unknown Outcomes

If a request was sent but the client does not know whether the server processed it, represent an `unknown` state. Do not arbitrarily convert `unknown` into `failed`.

## 13. Retries and Resilience When Calling Services

External dependencies can become temporarily unavailable. Resilience policies limit the impact on the application.

### 13.1. Conditional Retries

Only retry recoverable errors. Do not retry validation, permission, or business rejections unless the contract specifies a concrete reason.

### 13.2. Backoff and Jitter

Exponential backoff increases wait times between attempts. Jitter spreads out retry timing to reduce synchronized load spikes.

### 13.3. Idempotency

Operations with side effects need an idempotency key or deduplication mechanism. Never retry a payment creation or order creation call without a way to avoid duplicate transactions.

### 13.4. Circuit Breakers

A circuit breaker temporarily halts calls to a dependency when errors cross a threshold:

- Closed: allows requests.
- Open: fails requests fast during a cooldown period.
- Half-open: allows a few probes to confirm whether the dependency has recovered.

### 13.5. Bulkheads

Limit workers, connections, or concurrency per dependency so a slow service cannot exhaust the application's resources.

### 13.6. Rate Limiting

Throttle call rates per client, tenant, or operation. Respect partner quotas and `Retry-After` headers.

### 13.7. Fallbacks

Fallbacks can use caches, backup data, or alternative business branches. Document that data may be stale and when fallbacks are permitted.

### 13.8. Retry Budgets

Cap total retry volume to avoid amplifying load when a dependency degrades. Budgets can be managed at the service or workflow level.

### 13.9. Do Not Mask Errors

A successful fallback must not hide the fact that the primary dependency is failing. Record metrics and degradation status so operators know the system is running in degraded mode.

## 14. Idempotency and Side Effects

Service calls may read data or cause changes that cannot be arbitrarily repeated.

### 14.1. Read Operations

GET is typically designed for reading, though it can still consume quota or trigger audits. Retries are generally safer, yet must still respect rate limits and deadlines.

### 14.2. Mutating Operations

POST, payment, reservation, or creation operations can cause side effects. They need a stable idempotency key per logical operation.

### 14.3. Idempotency Key Lifecycle

The key must be generated before the first attempt and kept identical across retries. The server must store results or states by key for a sufficiently long retention period.

### 14.4. Operation Status Lookup

If a response is lost, the client can query the operation ID to determine whether it completed, is in progress, or was never received.

### 14.5. Exactly-Once Effects

Never promise that a network call will be sent exactly once in every situation. Typically, at-least-once delivery is combined with idempotency, deduplication, and reconciliation to achieve an effectively-once business outcome.

### 14.6. Compensation

If multiple services have caused side effects and a later step fails, the workflow may need compensation such as cancelling a reservation or issuing a refund. Compensation is a new operation that also requires timeouts, idempotency, and auditing.

## 15. Synchronous and Asynchronous Calls

Not every call should block an active request until a final result is ready.

### 15.1. Synchronous Calls

The caller sends a request and waits for the response in the same processing flow. Suitable when the dependency responds quickly and the result is needed immediately.

### 15.2. Asynchronous Requests

The caller submits a request, receives an operation ID or acknowledgement, and continues other work. Results are retrieved later or delivered via callback.

### 15.3. Polling

The client periodically queries operation status. Backoff, an overall timeout, and a maximum poll count are required.

### 15.4. Callbacks

The external service calls a callback URL when the operation finishes. The endpoint must authenticate the caller, verify correlation IDs, deduplicate, and protect against replays.

### 15.5. Webhooks

Webhooks are typically event pushes. Receivers should verify signatures or equivalent authentication, check timestamps, store event IDs, and return acknowledgements quickly.

### 15.6. Queue-Based Integration

Producers send messages to a broker and consumers process them later. This decouples the lifetimes of caller and provider, but requires managing duplicates, ordering, retries, and DLQs.

### 15.7. Choosing Sync vs. Async

| Criterion | Synchronous | Asynchronous |
|---|---|---|
| Result needed immediately | Suitable | Requires waiting or polling |
| Long processing time | Prone to timeouts | More suitable |
| Temporal coupling | High | Lower |
| Status tracking | Via response | Requires operation ID/events |
| Operational complexity | Usually lower | Requires state and reconciliation |

## 16. Pagination, Filtering, and Batching

APIs often cap the number of returned records or operations per request.

### 16.1. Offset Pagination

The client passes offset and limit. Easy to understand, but can skip or duplicate records if data changes between pages.

### 16.2. Cursor Pagination

The server returns a cursor to fetch the next page. Cursors are usually more stable for changing datasets, but must be preserved verbatim and handled per contract.

### 16.3. Page Termination

The client must know when to stop: no next cursor, empty page, total count reached, or server signals end-of-stream.

### 16.4. Filtering and Sorting

The DSL should express filters with typed structures rather than arbitrary query string concatenation. Allowed filter/sort fields must be validated to prevent data exposure or expensive queries.

### 16.5. Batch APIs

Batching reduces network round trips, but requires handling partial success, size limits, and per-item results.

### 16.6. Concurrency During Pagination

Do not fetch multiple pages in parallel if cursors or order depend on previous pages. Independent partitions can be fetched concurrently per contract.

## 17. Streaming and Long-Lived Connections

Some protocols hold connections open to stream multiple messages or continuous data.

### 17.1. Server-Sent Events

SSE lets servers push events one-way to clients over HTTP. Clients must handle reconnects, event IDs, and duplicates.

### 17.2. WebSockets

WebSockets support bidirectional communication over long-lived connections. Heartbeats, reconnects, authentication renewal, and backpressure are required.

### 17.3. gRPC Streaming

gRPC supports client-streaming, server-streaming, and bidirectional streaming. Flow control, cancellation, and stream termination states must be defined.

### 17.4. Backpressure

Slow consumers should not cause buffers to grow unboundedly. Queue limits, pause/resume, or rejecting data according to semantics are needed.

### 17.5. Reconnection

Reconnecting does not mean earlier messages were unprocessed. Sequence numbers, cursors, or deduplication are needed to recover accurately.

## 18. API Contracts and Schemas

Sustainable integration requires clear contracts between providers and consumers.

### 18.1. OpenAPI

OpenAPI describes HTTP paths, methods, parameters, request/response schemas, authentication, and response codes. A DSL can import or reference OpenAPI specs to validate operations.

### 18.2. Protocol Buffers

Protobuf describes messages and services for gRPC. Field numbers, reserved fields, and compatibility rules must be respected when evolving schemas.

### 18.3. JSON Schema

JSON Schema describes JSON structure and constraints. Agree on the dialect and how formats, references, and unknown properties are handled.

### 18.4. WSDL and XML Schema

SOAP contracts can be described with WSDL and XSD. Adapters must preserve namespaces and fault semantics.

### 18.5. Contract-First vs. Code-First

- Contract-first: define the schema/API first, then generate code or adapters.
- Code-first: define the API in code, then generate the contract.

Contract-first lets multiple teams review schemas independently. Code-first can be convenient inside a single codebase, provided published contracts are controlled.

### 18.6. Schema Compatibility

Adding optional fields is usually more compatible than adding required fields or changing types. However, actual compatibility depends on reader/writer behavior and validator strictness.

### 18.7. Consumer-Driven Contracts

Consumer-driven contracts record the parts of an API that consumers actually rely on. Providers can run checks to catch breaking changes before releasing.

### 18.8. Contract Drift

If documentation, generated clients, and server implementations fall out of sync, integrations can fail even when client code has not changed. Version and verify contracts in the development pipeline.

## 19. Adapters and Integration Architecture

Domain logic should not depend directly on a specific HTTP client or SDK.

### 19.1. Ports and Adapters

The application or domain layer defines an interface describing its need:

~~~text
PaymentPort.authorize(command) -> AuthorizationResult
~~~

An external adapter implements that interface using REST, gRPC, or a vendor SDK.

### 19.2. Hexagonal Architecture

The domain sits at the center; inbound and outbound adapters connect the domain to APIs, databases, queues, and UIs. External calls go through outbound ports.

~~~text
Workflow / Application
         |
         v
   Payment Port
         |
         v
   REST Adapter
         |
         v
   Payment Provider
~~~

### 19.3. Anti-Corruption Layer

Adapters can translate partner models and terminology into internal domain concepts. This prevents external changes or complexity from leaking into the domain model.

### 19.4. Vendor-Specific Behavior

If provider A uses status `AUTHORIZED` while provider B uses `APPROVED`, the adapter normalizes them to a unified internal status while keeping original metadata for investigation.

### 19.5. Adapter Testing

Domain logic can be tested with fake ports. Adapters are tested separately against provider contracts or sandboxes.

## 20. Data Mapping at Service Boundaries

Each service may use its own schema and semantics.

### 20.1. Request Mapping

Convert domain commands into request DTOs, sending only fields allowed by the contract.

### 20.2. Response Mapping

Convert response DTOs into domain results or domain events. Avoid passing raw provider objects throughout the application unnecessarily.

### 20.3. Units and Currency

Partners may use minor units (e.g., cents) while the domain uses `Decimal`. Mapping must specify scale, currency exponent, and rounding policies.

### 20.4. Time Mapping

APIs may return UTC timestamps, epoch milliseconds, or local times. Conversions must be explicit about timezone and precision.

### 20.5. Enum Mapping

Unknown provider values can be retained as an `Unknown` variant or routed to an error channel. Never silently map to a default state if doing so alters business meaning.

### 20.6. Correlation Metadata

Preserve request IDs, operation IDs, and provider references to link requests, responses, webhooks, and logs.

## 21. Security When Calling External Services

External calls are boundaries where data leaves the system or untrusted payloads arrive.

### 21.1. Least Privilege

Credentials should only have permissions needed for specific operations and resources. An integration that only reads delivery status does not need permission to create or cancel shipments.

### 21.2. Secret Management

Store API keys, client secrets, and certificate private keys in a secret manager or equivalent protection. The DSL holds references; the runtime resolves them by identity.

### 21.3. SSRF

If users can declare arbitrary URLs, they may trick the server into calling localhost, private networks, or metadata endpoints. Use allowlists, validate DNS/IPs after resolution, and block disallowed addresses.

### 21.4. Redirect Policy

Never automatically forward credentials to another host when following redirects. Validate redirect targets and limit redirect counts.

### 21.5. Request Signing

Some APIs require request signing. Canonicalization of method, path, timestamp, and body must match the contract exactly. Do not hand-roll signature formats if the provider offers an SDK or spec.

### 21.6. Replay Protection

Webhooks or signed requests require timestamps, nonces, or event IDs to mitigate replays. Receivers must store processed markers for an appropriate window.

### 21.7. Input Validation

External responses are still untrusted data. Validate schema, size, encoding, and content before using them.

### 21.8. XML External Entities

When parsing XML from providers, disable unnecessary external entity and external DTD features to prevent XXE and unintended resource access.

### 21.9. Logging and Privacy

Never log tokens, passwords, payment data, or full personal payloads. Apply redaction and retention policies.

### 21.10. Egress Control

Only allow workloads to call required destinations. Network policies can add allowlists at the infrastructure or application layer.

## 22. Observability and Correlation

When a workflow calls across multiple systems, you need to correlate events into an observable trace.

### 22.1. Correlation ID

A correlation ID links steps belonging to the same business process. It can be passed via headers or message metadata per contract.

### 22.2. Trace Context

Distributed tracing uses trace IDs and span IDs to link calls across services. Never blindly trust or overwrite invalid trace contexts; validate and apply policy.

### 22.3. Structured Logging

Logs should record service alias, operation, endpoint template, status, duration, attempt, and correlation ID. Avoid logging raw URLs if query strings contain sensitive data.

### 22.4. Metrics

Useful metrics:

- Request count by operation and status.
- Error rate by category.
- Latency percentiles.
- Timeout rate.
- Retry count.
- Circuit breaker state.
- Rate limit responses.
- In-flight requests.
- Connection pool utilization.

### 22.5. High-Cardinality Labels

Do not use customer ID, request ID, or full URLs as metric labels because cardinality can explode. Put identifying values into traces or controlled logs.

### 22.6. Provider Request ID

Retain the request ID returned by the provider to support reconciliation and vendor support tickets.

### 22.7. Health and Readiness

Do not let a non-essential dependency take down overall application readiness. Classify critical dependencies and degraded modes per business requirements.

## 23. Performance and Connection Management

External calls typically have higher latency than in-memory or local database operations.

### 23.1. Connection Pooling

Reusing connections reduces handshakes and setup costs. Configure appropriate pool sizes, idle timeouts, max lifetimes, and concurrency limits.

### 23.2. Keep-Alive

HTTP keep-alive enables connection reuse. Coordinate client, proxy, and server timeouts to avoid using connections already closed by peers.

### 23.3. Async I/O

Async clients can handle many concurrent requests without dedicating a waiting thread per request. However, code must manage cancellation, backpressure, and error propagation.

### 23.4. Concurrency Limits

Limit concurrent requests per dependency to avoid overloading providers and the application.

### 23.5. Caching

Caching suits read data that can tolerate staleness within an acceptable window. Define TTL, invalidation, and consistency.

### 23.6. Request Coalescing

If multiple callers request the same data concurrently, requests can be coalesced into a single upstream call. Ensure permissions and tenant contexts are compatible.

### 23.7. Batching

Batch APIs reduce round trips but increase payloads and can return partial failures. Measure trade-offs against real workloads.

### 23.8. Compression

Compressing payloads reduces bandwidth at the cost of CPU and processing latency. Enable only when both sides support it and enforce safe decompression limits.

## 24. Rate Limits and Quotas

Providers may limit request rates per API key, tenant, or time window.

### 24.1. Quota Windows

Quotas may be measured per second, minute, day, or total usage. Clients must know the limits and reset behavior.

### 24.2. Response Metadata

Some APIs return remaining quota, reset time, or `Retry-After`. Adapters can translate these into internal metadata.

### 24.3. Client-Side Limiters

Client-side limiting helps avoid exceeding quotas. With multiple instances, local limiters may be insufficient; coordinate or partition quotas.

### 24.4. Fairness

One tenant must not consume the entire quota of a shared service. Allocate budgets by tenant or priority.

### 24.5. Backpressure

When quota is exhausted, workflows can wait, queue, or return a deferred status. Do not retry continuously without respecting reset times.

## 25. Testing External Integrations

Do not rely entirely on production services during every test run.

### 25.1. Unit Tests with Fake Adapters

Domain workflows can use fake port implementations to simulate responses and errors.

### 25.2. HTTP Stubs

A stub server returns predefined responses for specific requests. Method, path, headers, body, and timeout behavior can be verified.

### 25.3. Contract Tests

Consumers verify requests and responses against the contract; providers verify implementations match published contracts.

### 25.4. Sandboxes

Partner sandboxes test near-real integration flows. Sandboxes may differ from production in data, latency, quotas, or behavior.

### 25.5. Fault Injection

Simulate timeouts, connection resets, 429s, 500s, malformed responses, slow responses, and duplicate callbacks.

### 25.6. Security Tests

Verify that tokens do not appear in logs, redirects do not leak credentials, TLS validation is enabled, and disallowed endpoints are blocked.

### 25.7. Deterministic Tests

Use fake clocks, fake schedulers, and fixed random seeds to test timeouts, retries, and backoff without real waiting.

### 25.8. Test Data

Never use personal data or production credentials in fixtures. Use synthetic data and narrowly scoped test credentials.

### 25.9. Testing Provider Outages

Test how the application behaves when a dependency stops responding, recovers slowly, or returns intermittent errors.

## 26. Implementing HTTP Calls in Java

Java provides an HTTP Client in `java.net.http` since Java 11. The following examples illustrate creating a client and sending synchronous and asynchronous requests.

### 26.1. Creating a Client

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
~~~

The client can be reused rather than instantiated per request. Redirects are controlled explicitly to prevent sending credentials to unintended hosts.

### 26.2. Building a Request

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example/v1/customers/C-42"))
    .timeout(Duration.ofSeconds(3))
    .header("Accept", "application/json")
    .GET()
    .build();
~~~

In a real application, URIs should be built from validated endpoints and encoded path parameters. Never concatenate arbitrary data into URLs.

### 26.3. Sending the Request and Reading the Response

~~~java
import java.net.http.HttpResponse;

HttpResponse<String> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofString()
);

int status = response.statusCode();
String body = response.body();

if (status >= 200 && status < 300) {
    // Parse and validate the response body.
} else {
    // Map status and provider error into a typed error.
}
~~~

Do not assume every 2xx status indicates business success if the API carries error payloads or operation states. For large bodies, use streaming handlers instead of reading everything into a `String`.

### 26.4. Handling Interruption

Synchronous calls can be interrupted. Preserve the interrupt flag when translating exceptions or cancelling the operation per lifecycle:

~~~java
try {
    return client.send(request, HttpResponse.BodyHandlers.ofString());
} catch (InterruptedException error) {
    Thread.currentThread().interrupt();
    throw new ExternalCallCancelledException(error);
}
~~~

### 26.5. Async Calls

~~~java
var future = client.sendAsync(
    request,
    HttpResponse.BodyHandlers.ofString()
);

future.thenApply(response -> {
    if (response.statusCode() / 100 != 2) {
        throw new ExternalServiceException(response.statusCode());
    }
    return response.body();
});
~~~

In production applications, attach timeouts, cancellation, executor policies, and exception handling to completion stages. Do not let exceptions go unobserved inside an unhandled future.

### 26.6. Authentication Headers

~~~java
HttpRequest request = HttpRequest.newBuilder()
    .uri(endpoint)
    .header("Authorization", "Bearer " + accessToken)
    .header("Accept", "application/json")
    .GET()
    .build();
~~~

Tokens must be obtained from an appropriate credential provider, never hardcoded in source. Avoid logging request headers.

### 26.7. Deserializing Responses

After receiving the body, use a JSON binding library or generated client to construct a typed DTO. Validate the schema and map to a domain result before passing into the workflow.

## 27. Declaring Calls in a Workflow DSL

An integration DSL can provide operation declarations and invocation syntax inside workflows.

### 27.1. Service and Operation

~~~text
service "inventory" {
    protocol = http
    endpoint = env("INVENTORY_URL")
    authentication = workload_identity("inventory-client")

    operation "reserve" {
        method = POST
        path = "/v1/reservations"
        request = ReserveInventoryRequest
        response = InventoryReservation
        timeout = 2s
        idempotent = true
    }
}
~~~

### 27.2. Call in a Workflow

~~~text
workflow "fulfill-order" {
    task "reserve-stock" {
        result reservation = inventory.reserve({
            orderId = order.id,
            items = order.items,
            idempotencyKey = run.id + "/reserve-stock"
        })
    }
}
~~~

### 27.3. Typed Results

Results should have a typed `InventoryReservation` rather than an untyped map. The compiler can validate field paths used in subsequent steps.

### 27.4. Error Branches

~~~text
on inventory.reserve error {
    when INSUFFICIENT_STOCK -> transition "backorder"
    when RATE_LIMITED -> defer
    otherwise -> fail
}
~~~

### 27.5. Policy Inheritance

A service can set a default timeout while an operation overrides it for special requirements. Workflows can pass remaining deadlines. Merge rules must be explicit, and the compiler should warn when configurations exceed policy bounds.

### 27.6. Simulation Mode

In simulation, service adapters must be swapped for fakes or sandboxes. A workflow flag alone is insufficient if the runtime could still reach production endpoints.

## 28. API Versioning and Compatibility

External APIs can evolve independently of the calling application.

### 28.1. Version in URL

Some APIs use paths like `/v1` or `/v2`. Adapters should pin versions and never automatically jump to `latest` without verifying compatibility.

### 28.2. Version in Headers

Some providers use headers to select API versions. Record versions in service contracts and log appropriate metadata.

### 28.3. Additive Changes

Adding optional fields is usually less disruptive than changing types or removing fields. However, strict parsers may reject unknown new fields.

### 28.4. Deprecation

Providers may announce upcoming endpoint retirements. The service catalog should track deprecation dates and owners so integration teams can plan migrations.

### 28.5. Adapter per Version

You can maintain multiple adapter versions and translate them into the same internal domain contract. This isolates external API changes.

### 28.6. Compatibility Testing

Run contract tests against supported provider versions and test old/new payloads. Never conclude a contract is still compatible solely because an endpoint still returns 200.

## 29. Data Governance and Privacy

External integrations may transmit data across organizational or national borders.

### 29.1. Data Classification

Classify data before allowing external transmission: public, internal, confidential, personal, or restricted per organizational policy.

### 29.2. Purpose Limitation

Send only data needed for the operation's purpose. Do not send entire records if the provider only needs a few attributes.

### 29.3. Tenant Isolation

Prevent one tenant's data from appearing in another tenant's requests due to shared caches, contexts, or mappings.

### 29.4. Data Residency

Endpoint regions may determine where data is processed. Enforce policies based on data classification and contractual requirements.

### 29.5. Retention

Request/response logs and traces may contain sensitive data. Set retention, access controls, and deletion policies.

### 29.6. Auditing

Record service, operation, principal, tenant context, purpose, and access outcome at the necessary metadata level. Do not log raw secrets or unnecessary payloads.

## 30. Incident Management and Integration Operations

An integration needs an operational plan when providers fail or contracts change.

### 30.1. Service Owner

Document the team owning the integration, provider contacts, and escalation paths.

### 30.2. Runbooks

Runbooks describe how to diagnose DNS, TLS, authentication, quota, schema mismatch, and provider outages; how to enable fallbacks; and how to replay or reconcile operations.

### 30.3. Degraded Mode

If a non-essential dependency fails, the application can continue with cached data or reduced functionality. Clearly surface the degraded status.

### 30.4. Reconciliation

For operations with side effects, reconciliation jobs compare internal state against the provider to locate unknown, duplicate, or missed-update transactions.

### 30.5. Credential Rotation

Credential rotation requires coordination with the provider, phased rollout, and verification that no instances still use old keys. Avoid simultaneous swaps if an overlap period is needed.

### 30.6. Capacity Planning

Track request volume, quotas, latency, and concurrency. Forecast load before campaigns or tenant onboarding to avoid exceeding provider limits.

### 30.7. Change Management

Changing endpoints, certificates, schemas, or auth schemes requires versioning, approvals, and rollback or forward-fix plans.

## 31. Common Mistakes

### 31.1. Hardcoding Endpoints and Credentials

URLs and tokens scattered in source make switching environments difficult and increase exposure risks. Use service catalogs, environment bindings, and secret references.

### 31.2. Calling Providers Directly Everywhere

Having domain logic depend on vendor SDKs or response types spreads provider changes everywhere. Use ports and adapters.

### 31.3. Missing Timeouts

Requests can tie up workers and connections indefinitely. Set appropriate connect, response, and overall deadlines.

### 31.4. Retrying Every Error

Validation and authorization errors do not self-heal. Classify errors and retry only when permitted by the contract.

### 31.5. Retrying Non-Idempotent Operations

A timeout after the server commits can create duplicate transactions. Use idempotency keys and status lookups.

### 31.6. Trusting Responses Without Validation

External payloads may violate schemas or contain malicious data. Parse, validate, and enforce size limits.

### 31.7. Disabling TLS Validation

Skipping certificate checks to fix temporary errors removes server authentication protection. Configure trust stores properly.

### 31.8. Following Redirects Unchecked

Credentials may be forwarded to another host. Inspect redirect targets and never send secrets to untrusted domains.

### 31.9. Logging Full Requests/Responses

Payloads may contain tokens or personal data. Use structured logging and redaction.

### 31.10. Ignoring Quotas

Applications can exceed rate limits and trigger retry storms. Use client-side limiters and respect `Retry-After`.

### 31.11. Handling Webhooks Without Deduplication

Providers may redeliver events. Use event IDs and inbox deduplication.

### 31.12. Treating Async Acknowledgements as Completion

HTTP 202 or message accepted usually only confirms receipt, not that the work finished. Track operation status.

### 31.13. Not Pinning API Versions

Provider contract changes can unexpectedly break workflows. Manage versions and contract compatibility tests.

### 31.14. Testing Only With Mocks

Mocks may not reflect real TLS, auth, quotas, or schemas. Supplement with contract tests and sandboxes.

### 31.15. Missing Reconciliation

Operations with unknown outcomes can cause internal state to drift from the provider. Query status or reconcile periodically.

### 31.16. Using One All-Powerful Credential

Broad credentials widen blast radius if compromised. Separate identities and scopes by service, operation, and environment.

## 32. External Service Integration Design Process

An implementation process may consist of:

1. **Define business goals.** Specify what the application needs to read, create, or change in external systems.
2. **Choose protocols.** REST, GraphQL, gRPC, SOAP, messaging, webhooks, or file transfer based on contracts and operational needs.
3. **Identify service owners.** Document provider, internal owner, SLA, quotas, and escalation path.
4. **Collect contracts.** Obtain OpenAPI, protobuf, WSDL, JSON Schema, or official documentation.
5. **Declare services and operations.** Define endpoints, methods, inputs, outputs, errors, and side-effect semantics.
6. **Design authentication.** Choose workload identity, OAuth, API keys, or mTLS with least-privilege scopes.
7. **Manage endpoints and secrets.** Use environment bindings, service discovery, and secret managers.
8. **Design request/response mapping.** Convert domain models to DTOs and back, validating schemas.
9. **Set timeouts and deadlines.** Coordinate with workflow latency budgets and downstream services.
10. **Design resilience.** Conditional retries, backoff, jitter, idempotency, circuit breakers, bulkheads, and rate limits.
11. **Choose sync or async.** Define operation IDs, polling, callbacks, webhooks, or queues for long processing.
12. **Protect data.** Apply TLS, allowlists, data minimization, tenant isolation, and redaction.
13. **Add observability.** Correlation IDs, traces, metrics, provider request IDs, and alerts.
14. **Test contracts and failures.** Use fakes, stubs, sandboxes, fault injection, and security tests.
15. **Prepare operations.** Establish runbooks, credential rotation, reconciliation, quota monitoring, and deprecation plans.

## 33. Self-Check Questions

1. What is external service invocation in the context of an application integration DSL?
2. Why should business intent be separated from specific protocols and HTTP clients?
3. How do REST, GraphQL, gRPC, SOAP, message brokers, and webhooks differ?
4. What properties should a service definition contain?
5. How should an operation contract describe inputs, outputs, errors, and side effects?
6. What roles do path parameters, query parameters, headers, and request bodies play?
7. What problems do service discovery and endpoint allowlists solve?
8. Distinguish API keys, OAuth access tokens, OIDC ID tokens, workload identity, and mTLS.
9. Why does TLS not replace authentication and authorization?
10. How do connection timeouts, response timeouts, and workflow deadlines differ?
11. How should responses be checked for status, content type, and schema?
12. How do transport errors, protocol errors, authentication errors, and business errors differ?
13. How do retries, circuit breakers, bulkheads, and rate limiting work together?
14. How do idempotency keys help resolve timeouts with unknown outcomes?
15. When should synchronous calls be used versus asynchronous integration?
16. What trade-offs exist among polling, callbacks, webhooks, and queues?
17. How do offset pagination and cursor pagination differ?
18. How do OpenAPI, Protobuf, JSON Schema, and WSDL support contract management?
19. How do ports, adapters, and anti-corruption layers isolate providers?
20. How can external integration introduce risks of SSRF, replay, mass data exposure, and tenant leakage?
21. How do correlation IDs, trace contexts, metrics, and provider request IDs aid investigation?
22. Why are contract testing and sandboxes needed alongside unit tests with mocks?
23. Design an operation that calls a payment provider, covering authentication, request mapping, timeouts, idempotency, error mapping, and reconciliation.
