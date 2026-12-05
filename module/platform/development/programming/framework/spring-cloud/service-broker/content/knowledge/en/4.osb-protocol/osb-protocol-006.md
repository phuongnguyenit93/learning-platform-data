# X-Broker-API-Request-Identity and Request Correlation

In a system using Spring Cloud Service Broker, a single user action can pass through multiple components: Cloud Foundry or Kubernetes, an API gateway, the service broker, queues, and resource-provisioning workers. When a request is slow, fails, or is retried, operations teams need an identifier to locate all logs and traces belonging to that exact request.

The Open Service Broker API (OSB API) defines the `X-Broker-API-Request-Identity` header for this purpose. The header carries the identifier of a request from the platform to the broker. The broker may log this value and should return the same value in the response. Distinguish it from `X-Broker-API-Originating-Identity`, which describes the user who initiated the action. The two headers answer different questions: which request is being processed, and who requested that action.

## 1. What Problem Does Request Identity Solve?

A service broker handles many kinds of OSB API requests, such as reading the catalog, provisioning, updating, deprovisioning, creating or deleting bindings, and polling `last_operation`. A single operation can produce log entries across multiple layers. If logs only record the endpoint name and service instance, correlating log lines for a specific request becomes difficult, especially when multiple platforms call the broker concurrently.

`X-Broker-API-Request-Identity` provides a correlation value sent by the platform. The broker uses it to tie together logs and processing traces for the request, then echoes that value back so the platform can match the response to the original request.

For example, two platforms call provision nearly simultaneously:

| Platform | Service Instance | Request Identity |
|---|---|---|
| Cloud Foundry production | `db-prod-17` | `req-7d1a...` |
| Kubernetes staging | `db-stage-08` | `req-9b42...` |

When searching for `req-7d1a...` in logs, operators can filter the request from gateway intake, broker catalog/plan checks, and service provisioning through to the broker's response. Request identity does not replace the service instance ID or operation ID; it adds an observability key for a single HTTP call.

## 2. OSB API Rules

The OSB API describes `X-Broker-API-Request-Identity` in its HTTP headers section. It is a capability that a platform may choose to support:

- Platforms **MAY** support the request identity feature. If supported, the platform **MUST** send this header on every OSB API request to the broker.
- The header value **MUST** be a non-empty string representing the request identifier.
- The specific value **MAY** be unique per request sent to the broker. Using a GUID/UUID is **RECOMMENDED**.
- The broker **MAY** log this value in logs generated while processing the request.
- The broker **SHOULD** include the `X-Broker-API-Request-Identity` header in the corresponding response.

The keywords MUST, SHOULD, MAY, and RECOMMENDED follow the RFC 2119 conventions used by the OSB API. Whether a platform supports this feature is optional; therefore, the broker must accept requests without this header when the platform does not implement the request identity feature. When the header is present, the broker should preserve the valid value for echoing and logging.

The header has a simple format:

```http
X-Broker-API-Request-Identity: 550e8400-e29b-41d4-a716-446655440000
```

The value is a non-empty identifier string. Unlike originating identity, request identity does not require a `platform value` structure, does not require Base64, and does not contain JSON under this header's rules. The broker should treat it as an opaque value: store and propagate it for correlation without parsing internal components of the UUID or platform-chosen string.

## 3. Distinguishing Common Headers and Identifiers

The headers and IDs below often appear in the same OSB API flow but serve distinct purposes:

| Component | What Does It Identify? | Rules and Usage |
|---|---|---|
| `X-Broker-API-Version` | OSB API version used by the platform | Mandatory request header; broker checks version compatibility |
| `X-Broker-API-Originating-Identity` | Platform user whose action triggered the request | Platform may support it; when user-initiated, header carries user info; format includes platform name and Base64-encoded JSON |
| `X-Broker-API-Request-Identity` | A specific HTTP request from the platform | Platform may support it; if supported, sent on every OSB API request; non-empty string, UUID recommended; broker should echo in response |
| `service_instance_id` | Service instance managed by the platform | Resource identifier in URLs and broker data; may appear across multiple requests |
| `operation` | Asynchronous task being polled by the platform | Operation identifier in the `last_operation` flow; not the request identity of the current poll |
| `traceparent` | Trace and span per W3C Trace Context | Used for distributed tracing if components support it; independent of the OSB request identity header |
| Idempotency key | A business request needing safe repeat handling | Mechanism or key designed by the system; not identical by default to request identity |

### 3.1. Request Identity vs. Originating Identity

These two headers are easily confused because both contain the word Identity, yet they answer two different questions.

`X-Broker-API-Originating-Identity` tells which platform user initiated the action. The header format is:

```text
X-Broker-API-Originating-Identity: platform base64-json
```

For example, a Cloud Foundry platform might send:

```http
X-Broker-API-Originating-Identity: cloudfoundry eyJ1c2VyX2lkIjoiYXBwLXVzZXItMTIzIn0=
```

The part after the platform name is Base64-encoded JSON. JSON fields depend on the platform profile. For user-initiated requests, a platform supporting this feature must send the corresponding user details. For background tasks not tied to a user, such as the platform refreshing the catalog, the header may be absent.

By contrast, `X-Broker-API-Request-Identity` identifies only the request call. It does not indicate the user, role, tenant, or caller permissions. One user can make multiple distinct requests, each with its own request identity. A request can also have no specific user associated with it.

### 3.2. Request Identity vs. Idempotency

Request identity aids observability and log correlation. It does not guarantee idempotency by itself. The specification allows the value to be unique per request, and does not require platforms to keep the same value across retries. Consequently, the broker must not rely solely on this header as a duplicate-provisioning prevention key.

To handle idempotency, the broker must rely on resource identifiers and business state, such as the combination of platform instance, `service_instance_id`, operation type, and normalized request data. When the platform resends the same provision request, the broker must check the existing service instance and recorded outcome to decide whether to return the prior result or continue processing. Request identity can be stored alongside the operation record for tracing, but it does not replace an idempotency key.

### 3.3. Request Identity vs. Trace ID

`X-Broker-API-Request-Identity` is a header defined by the OSB API. `traceparent` belongs to W3C Trace Context and carries trace/span info so tracing libraries can link distributed spans. `X-Correlation-ID` is typically an application- or organization-specific convention.

A system may record request identity as a span or log entry attribute, such as `osb.request_identity`. If the platform and broker agree to share a single value for internal correlation IDs, document that convention explicitly. Never treat request identity as a trace ID, never overwrite `traceparent` with this value, and never assume external systems understand OSB headers.

## 4. Request and Response Examples

The platform sends an asynchronous provision request:

```http
PUT /v2/service_instances/db-prod-17?accepts_incomplete=true HTTP/1.1
Host: broker.example.com
Content-Type: application/json
X-Broker-API-Version: 2.17
X-Broker-API-Request-Identity: 550e8400-e29b-41d4-a716-446655440000
X-Broker-API-Originating-Identity: cloudfoundry eyJ1c2VyX2lkIjoiYXBwLXVzZXItMTIzIn0=
Authorization: Basic <broker-credentials>

{
  "service_id": "postgresql",
  "plan_id": "standard",
  "organization_guid": "org-42",
  "space_guid": "space-17"
}
```

The broker receives two separate identities: request identity to link logs for the call, and originating identity to know which user requested provisioning. The broker authenticates the platform via its configured mechanism; never use request identity in place of `Authorization`.

If the broker accepts asynchronous processing, the response may be:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
X-Broker-API-Request-Identity: 550e8400-e29b-41d4-a716-446655440000

{
  "operation": "provision-op-891"
}
```

The platform can use request identity to correlate the response with the provision request. The `operation` value in the body identifies the asynchronous task for the platform to poll `last_operation`. When the platform sends a new polling request, that polling request may carry a different request identity; the operation remains `provision-op-891` until the task completes.

## 5. Receiving and Propagating Request Identity in Spring Cloud

Spring Cloud Open Service Broker supports both Spring MVC and Spring WebFlux. The framework provides components to handle the request identity header and echo the same value back:

- With Spring MVC, `RequestIdentityInterceptor` reads `X-Broker-API-Request-Identity` from the request and sets the matching value on the response. `RequestIdentityWebMvcConfigurerAdapter` registers the header-echo configuration.
- With Spring WebFlux, the framework provides a corresponding web filter mechanism to handle request identity across reactive pipelines.
- The framework's built-in OSB controllers receive `requestIdentity` alongside common request fields. `BaseController.configureCommonRequestFields(...)` populates this value onto `ServiceBrokerRequest` or `AsyncServiceBrokerRequest`.

When using the standard starter and controllers, inspect the auto-configuration of the exact Spring Cloud Open Service Broker version in use before registering custom interceptors or filters. If the framework already echoes the header, registering another interceptor can produce duplicate headers or unwanted overwrites.

With custom controllers, you can read the header using `@RequestHeader` and pass it to the handler layer for logging or attaching to observability context:

```java
@RestController
@RequestMapping("/internal/diagnostics")
public class BrokerDiagnosticsController {

    private static final String REQUEST_IDENTITY_HEADER =
            "X-Broker-API-Request-Identity";

    private final BrokerDiagnosticsService diagnosticsService;

    public BrokerDiagnosticsController(BrokerDiagnosticsService diagnosticsService) {
        this.diagnosticsService = diagnosticsService;
    }

    @GetMapping
    public ResponseEntity<DiagnosticResponse> inspect(
            @RequestHeader(name = REQUEST_IDENTITY_HEADER, required = false)
            String requestIdentity) {

        DiagnosticResponse result = diagnosticsService.inspect(requestIdentity);
        return ResponseEntity.ok(result);
    }
}
```

This is an illustrative example showing how to bind the header to a controller parameter. The diagnostics endpoint is not a standard OSB endpoint. For actual OSB endpoints, let Spring Cloud Open Service Broker's controllers and auto-configuration manage response headers; if implementing custom endpoints, ensure the response echoes the exact valid value received.

### 5.1. Structured Logging

Place request identity in its own log field rather than concatenating it into an unstructured string. For example:

```json
{
  "event": "osb.provision.accepted",
  "requestIdentity": "550e8400-e29b-41d4-a716-446655440000",
  "platformInstanceId": "cf-prod-01",
  "serviceInstanceId": "db-prod-17",
  "operationId": "provision-op-891"
}
```

The `requestIdentity` field name in logs is an internal convention, not a new OSB header. Also log platform instance, endpoint, HTTP status, service instance, and operation ID so logs can be filtered across multiple dimensions. Never log Authorization headers, passwords, binding credentials, or full payloads containing secrets.

Request identity is caller-supplied data. Before writing it to logs, sanitize control characters to prevent log injection. Systems may also enforce header size limits according to operational policy and HTTP server limits. If custom limits are needed, align with the platform to avoid rejecting valid values.

## 6. Propagating Request Identity Across Asynchronous Processing

In a provision request with `accepts_incomplete=true`, the broker may return `202 Accepted` and push work onto a queue. The initial request identity should be stored as observability metadata on the operation or message so workers can log with the same correlation identifier.

Processing can be organized as follows:

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as Service Broker
    participant D as Operation Store
    participant Q as Message Queue
    participant W as Worker

    P->>B: PUT provision + Request-Identity
    B->>D: Persist operation and request identity
    B->>Q: Publish provision command with operation ID
    B-->>P: 202 + echo Request-Identity + operation
    Q->>W: Deliver job
    W->>D: Read operation metadata
    W->>W: Provision resource and log with request identity
    P->>B: GET last_operation + new Request-Identity
    B->>D: Read operation state
    B-->>P: State + echo polling Request-Identity
```

An operation record can store the following fields:

| Field | Meaning |
|---|---|
| `operation_id` | ID of the asynchronous job |
| `platform_instance_id` | Platform instance owning the operation |
| `service_instance_id` | Service instance being processed |
| `request_identity` | Request identity of the request that initiated the operation, for tracing |
| `status` | Status such as `IN_PROGRESS`, `SUCCEEDED`, or `FAILED` |
| `created_at`, `updated_at` | Timestamps for operations and auditing |

Workers must not rely on `ThreadLocal` or MDC from the original request thread. When work runs via an executor or message broker, the old thread may already have terminated. Persist metadata on the operation or message envelope and restore logging context inside the worker. With WebFlux, Reactor Context can carry data within a reactive chain, but crossing queues or separate processes still requires passing the data explicitly.

Each `last_operation` poll is a separate HTTP request. The polling request's request identity header should be echoed for the current request; `operation_id` continues to look up the original job. Do not overwrite the initial request identity stored on the operation with IDs from subsequent polls. To link all calls around one operation, store operation ID or trace ID as the linking key.

## 7. Security and Usage Boundaries

Request identity aids system observability, not authentication. Even an unguessable UUID does not prove the sender is a legitimate platform. The broker must still authenticate the platform via TLS, HTTP Basic, or another agreed mechanism, and verify resource access permissions based on authenticated identity and platform scope.

Operational principles:

- Never use request identity for authentication, authorization, tenant identification, or platform instance selection.
- Never assume the value is always a UUID; the specification recommends a GUID but permits platforms to choose any non-empty string.
- Treat the value as untrusted input. Enforce control-character sanitization, length limits, and proper escaping when logging.
- Never embed tokens, passwords, personal data, or secrets in request identity.
- Only echo received values that pass validation; never fabricate a new value and pass it off as the platform's request identity.
- Never use request identity as an idempotency key unless the platform and broker have an explicit agreement on stability across retries.
- Avoid putting high-cardinality request identities into metric labels. Use them in logs or traces; metrics should favor bounded-cardinality labels such as operation type, outcome, and platform type.

If the broker receives requests via a gateway, the gateway must preserve the header when forwarding. If the gateway replaces or generates a new request identity, establish clear conventions on which value is echoed and logged. Never allow external clients to set an internal header and treat it as gateway-verified.

## 8. Test Scenarios

Test request identity across both synchronous and asynchronous endpoints:

1. Send an OSB API request with a valid header and verify the broker receives the exact value.
2. Verify the response includes `X-Broker-API-Request-Identity` with the exact received value.
3. Send a request without the header and confirm the broker still processes it when the platform does not support the feature.
4. Send a request with distinct originating identity and request identity; confirm logs distinguish the initiator from the request ID.
5. Send two concurrent requests with different request identities and confirm logs are not mixed.
6. Execute an asynchronous provision; verify the worker reads the request identity persisted in the operation or message metadata.
7. Poll `last_operation` with a new request identity; verify the response echoes the new ID while the operation still points to the original job.
8. Send an empty value or control characters; confirm input validation and safe logging policies are enforced.
9. Retry a provision with a different request identity for the same service instance; verify idempotency still relies on business state and resource keys.
10. Verify Spring MVC and WebFlux configurations to ensure responses contain exactly one header value, even when requests go through async processing or redispatch.

## 9. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating request identity as originating identity | Logs mistake request ID for the acting user | Store the two headers in separate fields |
| Requiring every platform to send the header | Rejects platforms that do not support the optional feature | Require the header only when the platform commits to supporting it |
| Failing to echo the header in responses | Platform struggles to correlate responses with requests | Enable framework interceptors/filters or implement compliant echoing |
| Using request identity as an idempotency key | Retries with new IDs can create duplicate resources | Use resource-scoped keys and business state |
| Storing request identity only in MDC | Background workers lose context after the HTTP request ends | Persist metadata in the operation or message |
| Assuming the header is always a UUID | Rejects valid platform-chosen strings | Accept any non-empty string per the OSB contract |
| Registering the echo interceptor twice | Responses may contain duplicate headers | Check auto-configuration before adding custom interceptors |

## 10. Conclusion

`X-Broker-API-Request-Identity` is the identifier of an OSB API request, valuable for log correlation and distributed tracing. Platforms may support this feature; when supported, they must send the header on every OSB API request. Brokers may log it and should echo the value in responses. When working with Spring Cloud Open Service Broker, leverage the built-in interceptor or web filter, propagate request identity explicitly through processing contexts, and persist required metadata for asynchronous workers. Always distinguish request identity from originating identity, operation IDs, trace IDs, and idempotency keys so request tracking never compromises security or business state.

## References

- [Open Service Broker API Specification — Headers, Originating Identity and Request Identity](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#headers)
- [Spring Cloud Open Service Broker — RequestIdentityInterceptor](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/org/springframework/cloud/servicebroker/autoconfigure/web/servlet/RequestIdentityInterceptor.html)
- [Spring Cloud Open Service Broker — BaseController](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/org/springframework/cloud/servicebroker/controller/BaseController.html)
