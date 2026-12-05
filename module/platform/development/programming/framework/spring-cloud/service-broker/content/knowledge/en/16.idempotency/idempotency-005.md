# Linking Request Identity to Business Operations Without Replacing `instance_id`

## Context

A service broker conforming to the Open Service Broker API (OSB API) receives many requests from the Platform to provision, update, or deprovision service instances, or to create and delete service bindings. When timeouts, retries, asynchronous processing, or multiple broker replicas are involved, operations teams need to know which HTTP request triggered a business change. At the same time, the broker must accurately identify the resource and ensure repeated requests do not create duplicate side effects.

The OSB API defines the optional **X-Broker-API-Request-Identity** header for the Platform to attach an identifier to a request as it travels through the system. This header is useful for logging and request tracing. It identifies **a single HTTP request**, whereas **instance_id** identifies a **service instance** in the OSB lifecycle. The two identifiers serve different purposes and cannot replace each other.

A single business operation can span multiple HTTP requests. For example, the Platform sends a PUT provision, the broker returns `202 Accepted`, and then the Platform sends multiple GET `last_operation` requests for polling. Each request may carry a different request identity, yet all of them still relate to the same `instance_id` and the same operation. If the broker uses the request identity as the service instance key, every poll or retry could be mistaken for a new resource.

In the `SPRING_CLOUD_SERVICE_BROKER` module, request identity needs to be linked to the service instance, binding, and operation for idempotency, auditing, and tracing, while keeping intact the business identifiers prescribed by the OSB API.

## 1. Distinguishing Types of Identifiers

The broker must distinguish at least five types of identifiers:

| Identifier | Where It Appears | Target Identified | Lifecycle |
|---|---|---|---|
| **instance_id** | Path of provision/update/deprovision | OSB service instance | Across the entire instance lifecycle |
| **binding_id** | Path of create/delete binding | A binding belonging to an instance | Across the entire binding lifecycle |
| **operation ID** | Async response and `last_operation` query | An asynchronous operation | From operation acceptance through completion/retention |
| **X-Broker-API-Request-Identity** | HTTP request/response header | A single HTTP request | Per request invocation and trace policy |
| **X-Broker-API-Originating-Identity** | HTTP request header | Platform user initiating the action | Per user/action, if supported by the Platform |

In addition, the application may have a `trace_id`, `span_id`, internal request ID, or custom idempotency key. These values must be clearly named and managed so they are not confused with identifiers supplied by the OSB API or the Platform.

### `instance_id` Is the Resource Identifier

Example:

~~~http
PUT /v2/service_instances/db-orders-42?accepts_incomplete=true
X-Broker-API-Version: 2.17
~~~

`db-orders-42` is the instance ID used by the Platform to reference the same service instance in subsequent operations. The broker uses this ID in its business lookup key, combined with the Platform scope if the broker serves multiple Platforms.

When the Platform retries provision for the same instance, the broker must still look up the same instance ID. On update or deprovision, the path continues using that ID. The request identity of each call does not change the identity of the resource.

### Request Identity Is the Request Identifier

Example:

~~~http
PUT /v2/service_instances/db-orders-42?accepts_incomplete=true HTTP/1.1
X-Broker-API-Version: 2.17
X-Broker-API-Request-Identity: 7c0c1f7e-3b9c-4a67-a64e-32b3c0e98e2a
Content-Type: application/json
~~~

The header value helps the broker correlate logs and traces with the request sent by the Platform. It does not identify the service instance, contains no plan ID, and is not an authentication credential.

## 2. Meaning of `X-Broker-API-Request-Identity`

The OSB API allows the Platform to support request identity. If a Platform supports this feature, the Platform must send `X-Broker-API-Request-Identity` on every OSB API request. The value must be a non-empty string; a GUID is recommended. A distinct value may be generated for each request. The broker may include this value in logs and should return the corresponding header in the response.

This is an optional feature on the Platform side. Therefore:

- The broker must not assume every Platform sends this header.
- Support depends on the Platform and the OSB API revision/profile integrated by both parties; verify this in the actual deployment contract.
- When the header is absent, the broker still processes the request normally per the OSB API contract.
- When the header is present, the broker should record it and propagate it across logs/traces associated with processing that request.
- The response should echo back the exact request identity value received, per the OSB API contract.
- Do not generate a different value and overwrite the header sent by the Platform.

Example synchronous response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
X-Broker-API-Request-Identity: 7c0c1f7e-3b9c-4a67-a64e-32b3c0e98e2a

{
  "dashboard_url": "https://console.example.com/services/db-orders-42"
}
~~~

If the Platform does not send a request identity, the broker need not pretend that a self-generated value is a Platform-supplied ID. The broker can generate an `internal_request_id` for internal observability, but must record the origin of that value separately.

### Not an Idempotency Key

`X-Broker-API-Request-Identity` identifies a request as it traverses the system. It is not defined by the OSB API as an idempotency key for a service instance or operation.

Do not use this header as:

- The primary key of a service instance.
- The unique key of a binding.
- An operation ID.
- The unique key of a business request across all retries.
- Proof of Platform or user authentication.
- Tenant authorization information.

The Platform can generate a new request identity on retry. Even if the Platform resends the same value, the broker should not rely solely on the header to decide whether a request shares the same business intent. Idempotency must rely on resource identifiers, operation type, and normalized business data.

## 3. Distinguishing Request Identity from Originating Identity

The OSB API also includes the `X-Broker-API-Originating-Identity` header. The two headers have similar names but different meanings:

| Header | Question Answered | Primary Purpose |
|---|---|---|
| X-Broker-API-Request-Identity | Which request is this? | Correlation, logging, and tracing |
| X-Broker-API-Originating-Identity | Which Platform user initiated the action? | Auditing and authorization by user identity |

Originating identity is formatted with the Platform name and a Base64-encoded JSON value specified by the Platform. Illustrative example:

~~~http
X-Broker-API-Originating-Identity: cloudfoundry eyJ1c2VyX2lkIjoiYXV0aC11c2VyLTQyIn0=
X-Broker-API-Request-Identity: 7c0c1f7e-3b9c-4a67-a64e-32b3c0e98e2a
~~~

The Base64 value here is an illustrative example only. The broker must decode according to the integrated Platform's profile, validate the structure, and handle the data per security policy.

Do not use request identity in place of originating identity when user auditing is required. A request may be generated by Platform automation without being tied to an end user; in that case, request identity may still exist while originating identity is absent.

Likewise, do not use originating identity in place of instance ID. A user can create many service instances and many bindings; user identity only indicates who initiated the action, not which specific resource is targeted.

## 4. Linking Requests to Business Entities

An HTTP request needs to be linked to the resource and operation it acts upon. The relationship can be modeled as:

~~~text
Platform
  |
  +-- ServiceInstance(instance_id)
        |
        +-- Operation(operation_id)
        |     |
        |     +-- RequestIdentity(req-001)  PUT provision
        |     +-- RequestIdentity(req-002)  GET last_operation
        |     +-- RequestIdentity(req-003)  GET last_operation
        |
        +-- Binding(binding_id)
              |
              +-- Operation(operation_id)
                    |
                    +-- RequestIdentity(req-004)  PUT binding
                    +-- RequestIdentity(req-005)  DELETE binding
~~~

This relationship shows that one operation can be observed across multiple requests, while one instance can have multiple operations over its lifecycle. Request identity is a correlation attribute of an invocation; operation ID is the work identifier; instance ID is the resource identifier.

### Example Asynchronous Provision Flow

1. The Platform sends PUT for `instance_id=db-orders-42` with request identity `req-001`.
2. The broker validates, creates operation `op-7001`, persists the instance in `PROVISIONING`, and returns `202`.
3. A worker proceeds to call the provider.
4. The Platform sends GET `last_operation` with request identity `req-002`.
5. The Platform polls again with request identity `req-003`.
6. Both polling requests query `op-7001` of `db-orders-42`.
7. The worker completes, and the Platform receives state `succeeded`.

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant B as Broker API
    participant DB as Operation DB
    participant W as Worker
    participant PR as Provider

    P->>B: PUT instance_id=db-orders-42, request-id=req-001
    B->>DB: Create instance + operation op-7001
    B-->>P: 202 operation=op-7001, echo req-001
    W->>DB: Load op-7001
    W->>PR: Provision resource
    P->>B: GET last_operation op-7001, request-id=req-002
    B->>DB: Read op-7001
    B-->>P: in progress, echo req-002
    PR-->>W: Resource ready
    W->>DB: Mark op-7001 succeeded
    P->>B: GET last_operation op-7001, request-id=req-003
    B->>DB: Read op-7001
    B-->>P: succeeded, echo req-003
~~~

Do not change the operation ID to match the request identity of each polling call. Doing so prevents the Platform from tracking a single operation across multiple requests.

## 5. Idempotency Must Be Tied to Business Intent

Idempotency means that a repeated business intent produces no unexpected effects. The broker needs to define idempotency keys based on the resource type and operation.

Example business keys:

| Operation | Resource Scope Key | Data to Compare |
|---|---|---|
| Provision | `platform_id` + `instance_id` | `service_id`, `plan_id`, normalized parameters |
| Update | `platform_id` + `instance_id` + operation/type or revision | target plan, parameters, meaningful previous values |
| Deprovision | `platform_id` + `instance_id` | `service_id`, `plan_id`, and instance state |
| Create binding | `platform_id` + `instance_id` + `binding_id` | app/resource identity, parameters, and permissions |
| Delete binding | `platform_id` + `instance_id` + `binding_id` | Binding state and revocation operation |

The request identity can be saved alongside the invocation record for tracing, but it does not replace the keys above.

### Repeated Provision

If two PUTs with the same `instance_id` have the same service, plan, and normalized parameters, the broker can recognize this as a retry of the same intent and return the existing result per the contract. If the instance ID is the same but the plan or parameters differ, the broker must treat it as a conflict or invalid request according to the current state; do not create a second instance.

### Repeated Update

Two PATCHes with the same request payload may be a retry of one update, whereas two different PATCHes on the same instance represent two different business intents. The broker must serialize operations modifying the same instance, using operation/fingerprint or revision to distinguish them and prevent an older worker from overwriting newer state.

### Repeated Binding

Repeated PUT binding with the same binding ID and the same consumer/parameters must be handled idempotently. If the binding ID already belongs to a different consumer or permissions, the broker must not return credentials from the old binding to the new request.

### Repeated Deprovision and Delete Binding

Repeated DELETEs must follow the specific status codes and semantics of the OSB API. Request identity only helps trace each DELETE call; it does not determine whether the resource exists or has already been deleted.

## 6. Request Fingerprints and Idempotency Keys

When no standard idempotency key is sent by the Platform in an OSB API request, the broker can compute a fingerprint from normalized business content. A fingerprint is not a request identity.

Example fingerprint for provision:

~~~text
fingerprint = SHA-256(
    platform_id
    + instance_id
    + service_id
    + plan_id
    + canonical_json(parameters)
)
~~~

Normalization steps:

1. Determine the platform scope from authenticated credentials/configuration.
2. Read the instance ID from the path.
3. Normalize service ID and plan ID according to the broker's comparison rules.
4. Normalize JSON parameters in a way independent of key ordering.
5. Exclude fields that do not affect business intent if the contract allows.
6. Generate the hash and persist it alongside the operation or request record.

Do not include raw passwords or secrets in the fingerprint in a way that could expose values through logs or metrics. If parameters contain secrets, consider performing canonicalization inside a protected processing boundary and hashing with HMAC using an internal key instead of a plain hash.

### Platform-Extended Idempotency Keys

A specific Platform or integration may agree on an additional header such as `Idempotency-Key`. This is an extension outside the OSB API's `X-Broker-API-Request-Identity` header. Use it only when both sides agree on:

- Header name and format.
- Uniqueness scope of the key: per Platform, endpoint, instance, or operation.
- Retention lifetime of the key and result.
- Behavior when the same key is used with a different payload.
- How the key is handled when the Platform retries after a timeout.

Do not assume `X-Broker-API-Request-Identity` is an `Idempotency-Key`. Without an extension agreement, use instance/binding identity combined with request fingerprinting and operation state to achieve idempotency.

## 7. Data Model Linking Requests, Instances, and Operations

Do not use a single `request_id` column in the `service_instance` table and overwrite it on every new request. That loses request history, fails to represent polling, and can cause the latest request to be mistaken for the request that created the instance.

A reference model:

~~~sql
CREATE TABLE service_instance (
    platform_id       VARCHAR(128) NOT NULL,
    instance_id       VARCHAR(128) NOT NULL,
    service_id        VARCHAR(128) NOT NULL,
    plan_id           VARCHAR(128) NOT NULL,
    lifecycle_state   VARCHAR(32) NOT NULL,
    current_operation_id VARCHAR(128),
    version           BIGINT NOT NULL DEFAULT 0,
    created_at        TIMESTAMP NOT NULL,
    updated_at        TIMESTAMP NOT NULL,
    PRIMARY KEY (platform_id, instance_id)
);

CREATE TABLE service_operation (
    operation_id        VARCHAR(128) PRIMARY KEY,
    platform_id         VARCHAR(128) NOT NULL,
    instance_id         VARCHAR(128) NOT NULL,
    operation_type      VARCHAR(32) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    state               VARCHAR(24) NOT NULL,
    created_at          TIMESTAMP NOT NULL,
    completed_at        TIMESTAMP
);

CREATE TABLE broker_request (
    internal_request_id VARCHAR(128) PRIMARY KEY,
    platform_id         VARCHAR(128) NOT NULL,
    request_identity    VARCHAR(256),
    instance_id         VARCHAR(128),
    binding_id          VARCHAR(128),
    operation_id        VARCHAR(128),
    http_method         VARCHAR(16) NOT NULL,
    route_template      VARCHAR(256) NOT NULL,
    received_at         TIMESTAMP NOT NULL,
    response_status     INTEGER,
    trace_id            VARCHAR(128)
);
~~~

This is an illustrative schema; foreign keys, indexes, retention, and partitioning should be added according to deployment scale. `internal_request_id` is an internal key generated by the broker for each received request. `request_identity` stores the raw header value if present. Do not place a unique constraint on `request_identity` unless the broker has a guarantee that every Platform always sends a unique value and never reuses it; the specification allows values to be unique per request and recommends GUIDs, but the broker should avoid over-relying on that assumption.

Useful indexes:

- `(platform_id, instance_id)` on `service_instance` for resource lookups.
- `(platform_id, instance_id, created_at)` on `service_operation` to fetch operation history.
- `operation_id` on `broker_request` to find all requests related to an operation.
- `request_identity` for log/tracing lookups when the Platform supplies the header.
- `(platform_id, instance_id, binding_id)` for binding records.

If you want to ensure the same request identity is not attached to two requests within a time window, apply a separate policy after confirming Platform capabilities. Do not use that constraint as the sole condition for business idempotency.

## 8. Capturing and Echoing Request Identity in Spring

In Spring Boot, `X-Broker-API-Request-Identity` can be read at the HTTP boundary using a filter or interceptor. Header reading should be centralized in one place so all OSB endpoints share the same handling.

An illustrative Servlet filter:

~~~java
public class RequestIdentityFilter extends OncePerRequestFilter {

    static final String HEADER = "X-Broker-API-Request-Identity";
    static final String ATTRIBUTE = "brokerRequestIdentity";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String requestIdentity = request.getHeader(HEADER);
        if (requestIdentity != null && requestIdentity.isBlank()) {
            response.sendError(
                    HttpServletResponse.SC_BAD_REQUEST,
                    "X-Broker-API-Request-Identity must not be empty");
            return;
        }

        request.setAttribute(ATTRIBUTE, requestIdentity);
        try {
            if (requestIdentity != null) {
                response.setHeader(HEADER, requestIdentity);
            }
            chain.doFilter(request, response);
        } finally {
            // Clear request-scoped logging context here if one was added.
        }
    }
}
~~~

This is an architectural example. In a real implementation:

- Apply the filter only to OSB API routes.
- Do not alter authentication/authorization filters.
- Enforce header length limits and reject invalid characters per HTTP server policy.
- Do not place unvalidated values into log formats or response headers.
- Use `OncePerRequestFilter` appropriately for the Servlet stack; WebFlux requires a `WebFilter` and Reactor Context.
- If Spring Cloud Open Service Broker already configures an interceptor handling request identity, do not register a second interceptor that echoes duplicate headers.

Spring Cloud Open Service Broker includes a `RequestIdentityInterceptor` component in versions that provide this support. The interceptor reads the header from the request and sets the same value on the response header. Check the documentation and auto-configuration of the dependency version you are using; do not assume all older versions share the exact same behavior.

### Do Not Overwrite Response Headers Yourself

If the framework already echoes the header, a custom filter should not set another value. A response containing two values or duplicated concatenated values can make it hard for clients to determine the request identity. Run real HTTP tests to verify the response contains exactly one value.

## 9. Attaching Request Identity to Logs and Traces

The broker should record the request identity in structured logs alongside business identifiers:

~~~json
{
  "event": "osb.request.completed",
  "request_identity": "7c0c1f7e-3b9c-4a67-a64e-32b3c0e98e2a",
  "internal_request_id": "req-local-9001",
  "platform_id": "cf-prod",
  "instance_id": "db-orders-42",
  "operation_id": "provision-7f31a9",
  "http_method": "PUT",
  "route": "/v2/service_instances/{instance_id}",
  "status": 202
}
~~~

A worker log can retain the operation ID and internal trace context:

~~~json
{
  "event": "provider.provision.started",
  "operation_id": "provision-7f31a9",
  "instance_id": "db-orders-42",
  "provider_resource_ref": "resource-8821",
  "trace_id": "0af7651916cd43dd8448eb211c80319c"
}
~~~

A worker may run after the HTTP request has ended and in a different process. Do not rely on the initial request's MDC or `ThreadLocal` to propagate context to the worker. Persist the needed correlation metadata in the operation/outbox, then start a new trace/span when the worker executes and link to the original trace using span links or appropriate correlation attributes.

### Request Identity Does Not Replace Trace Context

`X-Broker-API-Request-Identity` is a request identifier defined by the OSB API. W3C Trace Context (`traceparent`, `tracestate`) or tracing frameworks manage traces/spans with separate purposes and semantics. A request identity can be recorded as a span attribute, but it does not automatically become a trace ID or span ID.

Do not use request identity as a high-cardinality metric label. Use it in logs or traces for detailed lookups; metrics should be grouped by endpoint, status, operation type, and provider.

## 10. Security and Reliability

Request identity is sent by the Platform via an HTTP header, so it must be treated as untrusted input rather than proof of authentication.

Principles:

- Authenticate the Platform using the agreed OSB mechanism before trusting the request.
- Do not use request identity to determine tenant or access permissions.
- Look up instances by authenticated platform scope and `instance_id` from the path.
- Disallow headers containing CR/LF or characters that could cause log injection.
- Limit header length to prevent memory/log abuse.
- Escape or encode values when writing structured logs.
- Do not log authorization headers, secrets, passwords, or credentials alongside it.
- Do not forward request identity to the provider as a user identity unless explicitly agreed.
- Retain request logs in line with audit/privacy policy.

If the Platform does not send the header, the broker can generate a random internal request ID for observability. The internal value should be clearly labeled `internal_request_id`, not named as if it were a Platform-supplied `X-Broker-API-Request-Identity`.

## 11. Handling Retries and Multiple Requests for One Business Operation

A retry may carry a different request identity from the first attempt. The broker must rely on business state:

~~~mermaid
flowchart TD
    A[Receive request + request identity] --> B[Authenticate Platform]
    B --> C[Resolve platform scope + resource ID]
    C --> D[Normalize business command]
    D --> E[Compute request fingerprint]
    E --> F{Matching operation/intent exists?}
    F -->|Same fingerprint running| G[Return existing operation]
    F -->|Same fingerprint finished| H[Return idempotent result]
    F -->|Same resource, conflicting payload| I[Conflict or serialize per policy]
    F -->|Valid new intent| J[Create new operation]
    G --> K[Log call-specific request identity]
    H --> K
    I --> K
    J --> K
~~~

Example:

| Call | `instance_id` | Request Identity | Operation ID | Result |
|---|---|---|---|---|
| Initial PUT | db-orders-42 | req-001 | op-7001 | 202 Accepted |
| PUT retry due to lost response | db-orders-42 | req-002 | op-7001 | Returns existing operation |
| GET last_operation | db-orders-42 | req-003 | op-7001 | in progress |
| GET last_operation | db-orders-42 | req-004 | op-7001 | succeeded |
| Subsequent PATCH changing plan | db-orders-42 | req-005 | op-7002 | New business operation |

Different request identities link to the same operation `op-7001` when they represent retries/polling of one business operation. A subsequent update is a new intent and gets a new operation ID, while still acting on the same `instance_id`.

## 12. Linking with Bindings and Asynchronous Operations

Bindings also have their own identifiers. A PUT binding request creates a binding ID and credentials; a subsequent DELETE request uses the same binding ID to revoke them. The request identities of the PUT and DELETE are two independent correlation values.

Example:

~~~http
PUT /v2/service_instances/db-orders-42/service_bindings/api-17 HTTP/1.1
X-Broker-API-Version: 2.17
X-Broker-API-Request-Identity: req-bind-001
~~~

~~~http
DELETE /v2/service_instances/db-orders-42/service_bindings/api-17?service_id=postgres&plan_id=standard HTTP/1.1
X-Broker-API-Version: 2.17
X-Broker-API-Request-Identity: req-unbind-009
~~~

The broker preserves the binding ID in business data and logs each request identity in the request log table. When unbinding asynchronously, the revocation operation ID continues to be used for polling; the request identity of each GET `last_operation` only correlates that individual polling call.

## 13. Integrating with Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides abstractions for service instance and binding lifecycles. Request identity should be captured at the HTTP boundary and placed into a request-scoped context or logging context. The application service still receives separate business identifiers:

~~~java
public record RequestContext(
        String platformId,
        String requestIdentity,
        String internalRequestId,
        String traceId) {
}

public record ProvisionCommand(
        String instanceId,
        String serviceId,
        String planId,
        Map<String, Object> parameters,
        RequestContext requestContext) {
}
~~~

When the handler constructs a command, `instanceId` must come from the OSB path/request model; `requestIdentity` comes from the header; `operationId` is generated or loaded from the operation repository. Do not assign request identity to the instance ID field.

Example mapping at the application boundary:

~~~java
ProvisionResult provision(
        CreateServiceInstanceRequest request,
        RequestContext requestContext) {

    var command = new ProvisionCommand(
            request.getServiceInstanceId(),
            request.getServiceDefinitionId(),
            request.getPlanId(),
            request.getParameters(),
            requestContext);

    return provisioningService.execute(command);
}
~~~

This is a guiding example; exact method signatures and accessors depend on the installed framework version. If the framework does not expose `RequestContext` directly, use request attributes, interceptors, or Reactor Context to pass metadata to the application boundary.

### Layered Responsibilities

| Component | Responsibility |
|---|---|
| HTTP filter/interceptor | Read request identity, generate internal request ID if needed, echo header per policy |
| Authentication layer | Authenticate Platform and determine platform scope |
| OSB service implementation | Extract instance/binding ID and build command |
| Application service | Enforce idempotency and orchestrate business logic |
| Operation repository | Persist operation ID, fingerprint, and state |
| Request/audit repository | Persist request identity linked to instance/operation |
| Provider adapter | Execute side effects per operation; never treat request identity as resource ID |

Do not let the provider adapter depend directly on Servlet requests or WebFlux `ServerRequest`. Required metadata must be passed through a strongly typed command/context.

## 14. Testing

Tests must prove that request identity is properly linked without altering business identifiers.

| Scenario | Outcome to Verify |
|---|---|
| Request with valid request identity | Broker records the value and echoes it accurately in the response |
| Request without the header | Request still succeeds; an internal request ID may be generated separately |
| Empty header or exceeds length limit | Handled per validation policy without breaking logs/responses |
| Two requests with same instance ID, different request identities | Both resolve to the same instance |
| Provision retry with same payload | Does not create a second instance/provider resource |
| Provision retry with different payload | Conflict handled per idempotency policy |
| Polling `last_operation` multiple times | Same operation ID even when request identity differs each time |
| Originating identity differs from request identity | User audit and request trace are not conflated |
| Header contains CR/LF characters | No log injection or response splitting |
| Framework interceptor already echoes header | Response contains a single value, not duplicated |
| Multiple Platforms share the same instance ID | Platform scopes are isolated; no cross-access |
| Worker executes after request finishes | Operation context still retains required correlation metadata |

### Critical Test: Request Identity Does Not Replace `instance_id`

1. Send a PUT with path `instance_id=db-orders-42` and header `request-identity=req-A`.
2. Verify the broker creates exactly one instance record with ID `db-orders-42`.
3. Send a PUT retry with the same path but header `request-identity=req-B`.
4. Verify the broker looks up instance `db-orders-42` rather than creating instance `req-B`.
5. Verify both `req-A` and `req-B` can be linked to the same operation or idempotent result.
6. Call GET `last_operation` with request identity `req-C`.
7. Verify the operation ID does not change and the request log records `req-C` as a separate polling call.

This test catches a common design bug where developers accidentally use the request identity header as the resource key.

## 15. Observability and Auditing

Logs and traces should contain enough fields to investigate a request without bloating metrics:

- `request_identity`: value from the Platform if present.
- `internal_request_id`: internal identifier for the received request.
- `trace_id` and `span_id`: tracing identifiers.
- `platform_id`: authenticated Platform scope.
- `instance_id` and `binding_id`: business resources.
- `operation_id`: asynchronous work item.
- `http_method`, `route_template`, and `status`.
- Normalized `originating_identity` or safe reference if policy permits.

Do not place request identity, instance ID, or tenant ID into unbounded-cardinality metric labels. Use metrics grouped by route, operation type, status class, and provider; use logs/traces to look up specific values.

Audit logs can record request identity alongside originating identity to answer two questions: which request was processed and who initiated the action. Audit log read permissions, retention, and masking must be governed by organizational data policy.

## 16. Common Design Mistakes

### Using Request Identity as Instance ID

Each retry or poll can have a new request identity, causing the broker to create multiple instance records for the same resource. Always take the instance ID from the OSB path.

### Using Request Identity as Operation ID

One operation can be observed across multiple requests. The operation ID must be created and persisted separately, with related request identities linked to it.

### Treating Request Identity as an Idempotency Key

The header serves request identification and tracing. Idempotency must rely on resource keys, operation types, fingerprints, and operation state.

### Treating Request Identity as User Identity

Request identity does not tell you who performed the action. Use originating identity and authenticated authorization mechanisms when user identity is needed.

### Requiring the Header Across All Platforms

The OSB API allows Platforms not to support this feature. The broker must not reject a request merely because the header is absent.

### Overwriting Headers or Duplicate Echoing

If the framework already echoes request identity, a custom interceptor can cause the response to contain multiple values. Have a single component responsible for echoing and verify with real HTTP tests.

### Passing Request Context via `ThreadLocal` to Workers

Workers may execute in a different thread/process after the HTTP request finishes. Persist required metadata in the operation/outbox and reconstruct a fresh context during background processing.

## 17. Implementation Checklist

- [ ] `instance_id` remains the service instance resource key per OSB API.
- [ ] `binding_id` remains the identifier for individual bindings within an instance.
- [ ] `operation_id` is persisted separately for asynchronous work.
- [ ] `X-Broker-API-Request-Identity` is used solely for request correlation/tracing.
- [ ] Broker accepts requests without request identity if the Platform does not support it.
- [ ] When the header is present, the broker logs and echoes the exact value per contract.
- [ ] `X-Broker-API-Originating-Identity` is handled separately for user identity/auditing.
- [ ] Request identity is never used as a credential, tenant key, or idempotency key.
- [ ] Retries are recognized by resource identity, operation state, and request fingerprint.
- [ ] Multiple polling requests can link to the same operation.
- [ ] Request logs link request identity, platform scope, instance/binding, and operation.
- [ ] Internal request IDs are clearly distinguished from Platform-supplied headers.
- [ ] Logs prevent injection and contain no secrets.
- [ ] Workers receive correlation metadata via operation/outbox rather than HTTP thread context.
- [ ] Integration tests verify request identity does not replace `instance_id`.

## Conclusion

`X-Broker-API-Request-Identity` identifies an HTTP request as it passes between the Platform and the Service Broker. `instance_id` remains the service instance identifier; `binding_id` identifies a binding; operation ID identifies asynchronous work; and originating identity describes the Platform user who initiated the action. The broker should persist request identity for logs, traces, and linking to instances/operations, while echoing the header when sent by the Platform. Idempotency must be implemented using resource identifiers, operation types, fingerprints, and business state. Keeping these IDs distinct ensures retries, polling, auditing, and asynchronous processing behave consistently without creating duplicate resources.

## References

- [Open Service Broker API specification — Request Identity](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#request-identity)
- [Spring Cloud Open Service Broker — RequestIdentityInterceptor API](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/org/springframework/cloud/servicebroker/autoconfigure/web/servlet/RequestIdentityInterceptor.html)
