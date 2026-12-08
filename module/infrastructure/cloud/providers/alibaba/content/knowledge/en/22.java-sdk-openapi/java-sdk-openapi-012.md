# Request ID, Safe Logging, and Credential Redaction

## 1. Context and Learning Objectives

When a Spring Boot application calls Alibaba Cloud through the Java SDK to query ECS, manage VPCs, perform OSS operations, or inspect resources, a `403`, timeout, or parameter error often surfaces only at the application layer. If you merely log `API failed`, operations teams struggle to tell which request failed. Conversely, if you enable full HTTP request/response logging to debug errors, the application may expose AccessKeys, STS tokens, signatures, signed URLs, or user data.

This lesson belongs to the **SDK and OpenAPI for Java** chapter in the **CLOUD_PROVIDERS_ALIBABA** module. The focus is designing OpenAPI call traceability in Java while protecting credential security. After completing this lesson, you will be able to:

- Distinguish the `RequestId` returned by Alibaba Cloud, the application's internal correlation ID, and the observability system's trace ID.
- Extract `RequestId` on success and business error paths, and understand why timeouts may have no `RequestId`.
- Design structured logs that record only the fields needed for incident investigation; avoid logging raw requests, responses, or exceptions containing unsanitized data.
- Identify credentials in headers, URLs, bodies, configurations, and exceptions, and redact/remove them before logging.
- Use `RequestId` to investigate incidents via OpenAPI Troubleshoot, correlate audit logs when needed, and test against information leakage.

The examples use **Alibaba Cloud Java SDK V2.0 (Tea SDK)** and the ECS `DescribeInstances` API. Standalone OSS SDKs, API Gateway, and other products may use different object types or header names; always check the documentation for the product you are integrating.

## 2. What Is `RequestId` Used For?

`RequestId` is an identifier assigned by Alibaba Cloud to a single OpenAPI request execution. It helps locate a request inside the provider's systems when investigating errors. In many OpenAPIs, this field sits in `RequestId` of the response body; depending on the API, it may also appear in the HTTP header `x-acs-request-id`. Other products, such as OSS or API Gateway, follow their own header conventions, so you should not hardcode logic expecting a single header name across all products.

Do not equate `RequestId` with other identifiers:

| Identifier | Who creates it? | Scope and usage |
| --- | --- | --- |
| Alibaba Cloud `requestId` | Alibaba Cloud service handling OpenAPI | Look up a single request on the provider side; may only appear when a service response is received. |
| `callId` or `correlationId` | Java application | Link logs of a business operation across the SDK call step, even when no response is received. |
| `traceId` / `spanId` | Distributed tracing system | Link processing spans across a distributed system; does not replace the provider's `RequestId`. |
| `clientToken` or idempotency key, if supported by API | API-calling application | Prevent duplicate operations on retry; serves a different goal than tracing and is not supported by every API. |

For example, a "list ECS instances" operation might have `callId=78e…` in the application and `requestId=EB2D…` on Alibaba Cloud. When the SDK retries automatically, a single `callId` may span multiple send attempts, and each attempt accepted by the server can have a different `RequestId`. The final response does not necessarily let you retrieve every `RequestId` from earlier attempts.

```mermaid
sequenceDiagram
    participant U as Calling Application
    participant A as Java/Spring Boot
    participant C as Alibaba Cloud OpenAPI
    U->>A: Business request (correlationId)
    A->>A: Generate callId, start timer
    A->>C: SDK: DescribeInstances
    alt Success or business error with response
        C-->>A: Response/error + RequestId
        A->>A: Log callId + RequestId + outcome
    else Network error, no response received
        A->>A: Log callId + error category; RequestId=unavailable
    end
    A-->>U: Result or safe error
```

**Important limitation:** `RequestId` is diagnostic data, not proof that a change completed or proof of caller identity. For resource create/update/delete operations, you must still verify the actual resource state and the API's idempotency mechanism.

## 3. Collecting `RequestId` Across SDK Call Outcomes

### 3.1. Success

For Java SDK V2.0 response models that contain a `RequestId` field, you can read it through the `body` object:

```java
DescribeInstancesResponse response = client.describeInstances(request);
String requestId = response.getBody().getRequestId();
```

Note that response structures are **generated per OpenAPI**. When using another operation, inspect the corresponding `*Response` and `*ResponseBody` classes instead of assuming every API has identical methods. Do not print the entire `response.getBody().toMap()`, `response.toString()`, or serialized JSON just to inspect a single field; other response objects may carry sensitive data.

### 3.2. Business Errors (`TeaException`)

Java SDK V2.0 uses `com.aliyun.tea.TeaException` for errors returned by the service, such as invalid RAM permissions, missing parameters, or resource conflicts. Available information typically includes:

- `getCode()`: API error code, such as `Forbidden.RAM` or `InvalidParameter`.
- `getMessage()`: error message, often including the Request ID, but it may contain input data or internal details and therefore **must not be logged verbatim** into broadly shared logs.
- `getData()`: returned error details; may contain `RequestId`, `Recommend`, `AccessDeniedDetail`, and extra metadata. Do not log the entire map directly.
- `getRequestId()`: a direct ID accessor illustrated in current OpenAPI documentation; when working with a specific SDK version, check available methods or extract the `RequestId` field from the error data.

Once you catch the exception, extract only the fields needed for logging: error category, normalized error code, and safe IDs. `AccessDeniedDetail` may contain account identity/permission details and encoded diagnostic messages; forward it only to diagnostic tools or support teams via authorized channels when truly needed.

### 3.3. Connection Errors (`TeaUnretryableException`)

`TeaUnretryableException` typically occurs on connection failures, DNS failures, or prolonged timeouts after SDK retries are exhausted. When the client has not received a response from the server, **you cannot fabricate a valid `RequestId`**. Log `requestId=unavailable` alongside `callId`, operation, error type, duration, and timestamp to investigate network, endpoint, timeout, or retry policy issues.

Some documentation introduces `getLastRequest()` to inspect the final attempt, but this object can contain URLs, headers, and request details. **Never serialize or push the `lastRequest` object into the logging system**; inspect it only locally with appropriate authorization and extract only allowlisted fields.

## 4. Designing Safe Logs with an Allowlist

Structured logging enables reliable field-based queries without relying on free-text searches. A minimal log record for each OpenAPI call can contain:

| Field | Example | Rule |
| --- | --- | --- |
| `timestamp` | `2026-11-29T03:10:00Z` | Use UTC with an explicit timezone indicator. |
| `cloud` / `product` | `alibaba` / `ecs` | Values from an allowlist. |
| `operation` | `DescribeInstances` | API name, without mixing in parameter values. |
| `region` | `cn-hangzhou` | Log only when compliant with policy and after value validation. |
| `callId` / `traceId` | UUID / trace ID | Used to correlate application logs. |
| `requestId` | API-returned UUID or `unavailable` | Log only the ID, not the raw response. |
| `outcome` / `errorCode` | `success`, `business_error`, `transport_error` / `Forbidden.RAM` | Normalize codes; do not copy full error messages. |
| `durationMs` | `184` | Elapsed time from before the call until outcome. |

Not every system needs all fields simultaneously. Prefer an **explicit field-level allowlist**; include `resourceId`, `accountId`, `userId`, or IP addresses only when there is a defined operational purpose, retention policy, and access control. Even a non-password identifier may be internal information unsuitable for broad logs.

Example of a good log record (illustrative identifiers, not an actual call output):

```json
{
  "timestamp": "2026-11-29T03:10:00Z",
  "cloud": "alibaba",
  "product": "ecs",
  "operation": "DescribeInstances",
  "callId": "f2d97e5a-e7b6-4450-8cc6-b54bec19d2a1",
  "requestId": "EB2D2E3C-DE2D-5ABD-8F40-7FA3E6D31AF4",
  "outcome": "business_error",
  "errorCode": "Forbidden.RAM",
  "durationMs": 184
}
```

Examples **not to use** in production applications:

```java
// May leak credentials and response payloads.
log.debug("request={}", request);
log.debug("response={}", response);
log.error("Alibaba API failed; config={}; error={}", config, exception, exception);
log.debug("HTTP headers={}, url={}, body={}", headers, url, body);
```

Reason: many `toString()` implementations and HTTP loggers serialize objects into strings, causing tokens or signatures to appear in logs even when developers never explicitly reference secret fields. Logs may be forwarded to SLS, analytics systems, or alerting channels with broader access than the origin application.

## 5. Java SDK V2.0 Example: Logging Success, Business Errors, and Network Errors

This example uses ECS `DescribeInstances` to illustrate **how to log**, without modifying resources. Required dependencies: SDK `com.aliyun:alibabacloud_ecs20140526`, compatible credentials library, `tea`, and SLF4J (typically provided by Spring Boot). Obtain compatible versions from the documentation or OpenAPI Explorer code samples; do not pin unverified arbitrary versions.

Credentials are read by the SDK via the credential provider chain, without hardcoding AccessKeys in code:

```java
import com.aliyun.credentials.Client; // Credential client; distinct from ECS Client
import com.aliyun.teaopenapi.models.Config;

com.aliyun.credentials.Client credentials = new Client();
Config config = new Config()
        .setCredential(credentials)
        .setEndpoint("ecs.cn-hangzhou.aliyuncs.com");
com.aliyun.ecs20140526.Client ecs =
        new com.aliyun.ecs20140526.Client(config);
```

When deploying on ECS or compatible platforms, prefer RAM roles and short-lived STS credentials. Grant exact ECS read permissions following least privilege, and ensure endpoint and region match. **Do not log the `credentials` or `config` objects.**

The following class logs in a consistent structure. The method only reads the ECS instance list; `callId` is created at the start of the call. The example uses `getData()` to selectively control the `RequestId` field and avoid logging the full exception:

```java
import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;
import com.aliyun.tea.TeaException;
import com.aliyun.tea.TeaUnretryableException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

public final class EcsRequestLogger {
    private static final Logger LOG = LoggerFactory.getLogger(EcsRequestLogger.class);

    private final com.aliyun.ecs20140526.Client ecs;

    public EcsRequestLogger(com.aliyun.ecs20140526.Client ecs) {
        this.ecs = ecs;
    }

    public DescribeInstancesResponse describeInstances(String regionId) throws Exception {
        String callId = UUID.randomUUID().toString();
        long start = System.nanoTime();

        try {
            DescribeInstancesRequest request = new DescribeInstancesRequest()
                    .setRegionId(regionId);
            DescribeInstancesResponse response = ecs.describeInstances(request);
            String requestId = response.getBody() == null
                    ? "unavailable"
                    : safeId(response.getBody().getRequestId());

            LOG.info("cloud=alibaba product=ecs operation=DescribeInstances "
                            + "outcome=success callId={} requestId={} durationMs={}",
                    callId, requestId, elapsedMs(start));
            return response;

        } catch (TeaUnretryableException ex) {
            // Response receipt is uncertain: do not fabricate a RequestId.
            LOG.warn("cloud=alibaba product=ecs operation=DescribeInstances "
                            + "outcome=transport_error callId={} requestId=unavailable durationMs={}",
                    callId, elapsedMs(start));
            throw ex;

        } catch (TeaException ex) {
            // Select only ID and error code; never log ex.getData(),
            // ex.getMessage(), or ex itself to normal logs.
            LOG.warn("cloud=alibaba product=ecs operation=DescribeInstances "
                            + "outcome=business_error callId={} requestId={} errorCode={} durationMs={}",
                    callId, requestIdFrom(ex), safeErrorCode(ex.getCode()), elapsedMs(start));
            throw ex;
        }
    }

    private static long elapsedMs(long start) {
        return TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - start);
    }

    private static String requestIdFrom(TeaException ex) {
        Map<String, ?> data = ex.getData();
        if (data == null) return "unavailable";
        Object id = data.containsKey("RequestId")
                ? data.get("RequestId") : data.get("requestId");
        return safeId(id);
    }

    private static String safeId(Object value) {
        if (!(value instanceof String)) return "unavailable";
        String id = (String) value;
        // Allow only common RequestId characters and cap length.
        return id.matches("[A-Za-z0-9_-]{8,128}") ? id : "unavailable";
    }

    private static String safeErrorCode(String value) {
        if (value == null) return "unknown";
        return value.matches("[A-Za-z0-9._-]{1,100}") ? value : "unknown";
    }
}
```

**Scope of the example:** `throws Exception` lets the upper business layer decide whether to recover or return an error. When building a REST API, the top-level error handler should return a safe message such as `Unable to query ECS; reference ID: <callId>`, while avoiding automatically exposing raw `TeaException`/stack traces in HTTP responses or global exception-handler logs. In a real application, retrieve `correlationId` from the existing request context or tracing setup rather than generating a new ID in every layer.

The example illustrates a standalone call; internal retries performed by the SDK are not broken down in detail. `safeId` only enforces formatting before logging—it **does not** verify the authenticity or trustworthiness of the ID. On SDK versions that provide `TeaException#getRequestId()`, you can read that field directly instead of inspecting the map; always test against your actual dependency version.

## 6. Redacting Credentials: What to Remove and Where?

### 6.1. Information Classification

| Data category | Examples | Handling in operational logs |
| --- | --- | --- |
| **Authentication secrets** | `AccessKeySecret`, `SecurityToken` (STS), `Authorization`, bearer tokens, passwords, private keys, session cookies | Do not log. Strip completely or replace with `[REDACTED]` before reaching the logger. |
| **Signing material and signed URLs** | `Signature`, `x-acs-security-token`, presigned URLs, canonical requests, queries containing credentials | Never log verbatim, even at DEBUG or inside exceptions. |
| **Authentication identifiers** | `AccessKeyId`, principal/account ID, role name | Omit by default; log only when required for audit with explicit access controls and masking rules. |
| **Business / personal data** | Phone numbers, emails, SMS contents, OSS object names, request or response bodies | Omit by default; if needed, select minimal fields, mask, or hash per data policy. |
| **Diagnostic metadata** | Product name, operation, duration, outcome category, error code, `RequestId`, `callId` | Allowed after normalization and length capping. |

For example, a record containing `Authorization: ACS3-HMAC-SHA256 Credential=... Signature=...` can expose authentication material. Similarly, a presigned OSS URL grants access while valid; removing `AccessKeySecret` from configuration is insufficient if that URL appears in access logs.

### 6.2. Applying Redaction/Removal Across Multiple Layers

1. **At the source:** use credential providers/roles instead of hardcoded secrets. Never pass secrets in log messages, exception messages, or business URL parameters.
2. **At the SDK/HTTP client layer:** disable raw body/header logging in production; if temporarily enabled for investigation, apply filtering before logs are emitted. Check interceptors, proxies, APM agents, and request capture tools as well.
3. **At the application logger:** log fields from an allowlist. For nested structures, mask keys inside DTOs/maps **before** serialization; do not rely solely on regexes running after log strings are already formatted.
4. **At the log collection pipeline:** add leak filters/detectors as an extra defense layer, and restrict read access, retention periods, and export capabilities. Never treat pipeline redaction as a substitute for source-level control.
5. **At error responses and alerts:** include only safe messages and reference IDs; webhooks, ChatOps, and error notifications can also leak secrets.

Illustrating field selection policy when normalizing a metadata map for logging:

```java
// Illustrating the allowlist principle: NEVER pass raw headers directly to the logger.
Map<String, Object> logFields = new java.util.LinkedHashMap<>();
logFields.put("operation", "DescribeInstances");
logFields.put("requestId", safeRequestIdFromResponse); // Normalized value
logFields.put("durationMs", durationMs);
logFields.put("outcome", "success");
// Do NOT add Authorization, x-acs-security-token, AccessKeyId, URL, or body.
```

If business requirements mandate showing the trailing portion of an identifier, define a dedicated masking rule—such as `LTAI********XY` for an AccessKey **identifier** after it has been approved for logging. Never apply "keep last 4 characters" to an AccessKey Secret or STS token: those must be removed completely from logs.

## 7. Incident Response Workflow in Practice

Suppose an ECS management service encounters an error while querying `DescribeInstances` in region `cn-hangzhou`.

1. **Locate the application log** by `callId` or `traceId`, noting the timestamp, product `ecs`, operation, region (if permitted), error type, and duration. Never send credentials configuration files to support personnel.
2. **If `TeaException`:** take the safely extracted `errorCode` and `requestId`. For instance, `Forbidden.RAM` points toward checking RAM permissions for that specific API. Use the ID to look up diagnostics in [OpenAPI Troubleshoot](https://next.api.alibabacloud.com/troubleshoot) or send it to Alibaba Cloud Support through official channels.
3. **If timeout/`TeaUnretryableException`:** rely on `callId`, traces, timestamps, endpoint, DNS, egress, proxy, timeout, and retry policy. Do not fabricate an ID for Alibaba Cloud diagnostics.
4. **Audit correlation:** if you need to know which account or role issued an action, check corresponding records in ActionTrail (if data exists) with appropriate permissions. Request IDs help correlate events, though exact searchability depends on the service and collected telemetry.
5. **Close the incident:** record root cause, required changes, and references in a secure ticketing system. Never copy secrets, full responses, or signed URLs into tickets.

Examples of interpreting symptoms:

| Symptom | First area to inspect |
| --- | --- |
| `Forbidden.RAM` with `RequestId` | RAM policies, API action, permission conditions, active role. |
| `InvalidParameter` with `RequestId` | Parameter names and constraints per API documentation; log **parameter name**, not sensitive values. |
| `TeaUnretryableException`, `requestId=unavailable` | Network connectivity, endpoint/region, DNS/proxy, timeouts, and retries. |
| API returned success but resource is not yet in expected state | Check operation asynchronicity, resource state, and idempotency; `RequestId` does not guarantee final state. |

## 8. Notes for Spring Boot Applications in Production

- **Cross-thread correlation:** place `callId`/trace ID into MDC or the tracing context, and clear MDC in `try/finally` at processing boundaries. When using `@Async`, Reactor, or executors, context does not propagate automatically across all mechanisms; configure propagation properly.
- **Log levels:** typically `INFO` for summarized success, `WARN` for handled failures, and `ERROR` for operationally impactful failures; avoid logging the same exception repeatedly at every layer. `DEBUG` must still obey secret-redaction rules.
- **Metrics:** use product, operation, outcome, and normalized `errorCode` to aggregate error rates and latency. Do not use `RequestId`, `callId`, or user IDs as metric labels due to extreme cardinality.
- **Access control and retention:** restrict log readers, retention policies, and permissions on destination SLS/OSS buckets. Consider encryption, access auditing, and deletion capabilities under organizational policy.
- **Real access control:** safe logging only reduces exposure risk; continue enforcing RAM roles/STS, least privilege, and key rotation/revocation when needed. If a secret is discovered in logs, handle it as a credential exposure incident: contain, revoke/rotate credentials, inspect for anomalous activity, and assess log distribution scope.

## 9. Hands-On Practice and Acceptance Criteria

Execute in a test environment with minimal RAM permissions, using a credential provider and never placing real AccessKeys into documentation examples. If you do not have an Alibaba Cloud account, use test doubles or mock the `Client`/service adapter layer to verify logging behavior without calling the cloud.

**Exercise A — Success:** execute a valid `DescribeInstances` call or simulate a response. Verify logs contain only `operation`, `callId`, `requestId`, `outcome`, and `durationMs`, with no request/response payloads or credential strings.

**Exercise B — Authorization error:** simulate a `TeaException` with code `Forbidden.RAM` and a `RequestId`. Verify `errorCode` and `requestId` are logged properly, and that `getMessage()`, `getData()`, and `AccessDeniedDetail` do not appear in full in logs. Ensure user-facing error responses do not expose raw exceptions.

**Exercise C — Network error:** simulate a timeout/`TeaUnretryableException`. Verify `callId` is present, `requestId=unavailable`, and no `lastRequest`, headers, or unsanitized URL strings are emitted.

**Exercise D — Anti-leak verification:** inject fake values such as `ALIBABA_CLOUD_ACCESS_KEY_SECRET=FAKE_SECRET_123`, `Authorization=FAKE_SIGNATURE`, and `x-acs-security-token=FAKE_TOKEN` into test fixtures across multiple sources (maps, headers, exceptions). Scan all log outputs and alerts for those fake strings; the expected result is **not found**. Use fake fixtures only; never put live credentials into tests.

Acceptance criteria:

- Individual calls can be traced by `callId`; when a response exists, the matching `RequestId` can be retrieved.
- Success, business error, and network error outcomes are logged accurately; no fabricated Request ID is assigned to timeouts.
- No secrets, signed URLs, unfiltered bodies/headers, raw exceptions, or `lastRequest` objects appear in logs or user-facing messages.
- Log fields are consistent, IDs are normalized, and metric cardinality does not blow up.
- Incidents can be investigated with `RequestId` using official diagnostic tools and least-privilege principles.

## 10. Self-Check Questions

1. Why should both `callId` and `RequestId` be logged, especially when the SDK enables retries?
2. After a timeout, can you conclude that Alibaba Cloud did not execute the operation? Why or why not?
3. Why can `log.error("{}", exception)` and `log.debug("{}", response.toMap())` cause data leaks?
4. If a `TeaException` contains `AccessDeniedDetail`, which fields should go directly into operational logs, and which should stay within restricted handling channels?
5. Should `RequestId` be added as a Prometheus metric label? Explain the impact on cardinality.

## 11. References

Official sources to cross-check against the SDK and service version in use:

1. Alibaba Cloud, [Get the RequestId of an API request](https://www.alibabacloud.com/help/en/openapi/support/how-to-get-requestid) — retrieving and diagnosing OpenAPI Request IDs.
2. Alibaba Cloud SDK, [Exception handling for Java SDK V2.0](https://www.alibabacloud.com/help/en/sdk/developer-reference/exception-handling) — `TeaException`, `TeaUnretryableException`, and handling guidance.
3. Alibaba Cloud ECS, [Use SDK for Java](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-sdk-for-java) — Java `DescribeInstances` example with request/response models.
4. Alibaba Cloud SDK, [Manage access credentials for Java SDK V2.0](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) — credential providers and client initialization.
5. Alibaba Cloud RAM, [Best practices for identity and access management](https://www.alibabacloud.com/help/en/ram/product-overview/best-practices-for-identity-and-access-control) — RAM roles/STS, protecting AccessKeys, and least privilege.
6. Alibaba Cloud OpenAPI, [Query OpenAPI logs](https://www.alibabacloud.com/help/en/openapi/query-logs) — querying events via ActionTrail and OpenAPI activity logs.
