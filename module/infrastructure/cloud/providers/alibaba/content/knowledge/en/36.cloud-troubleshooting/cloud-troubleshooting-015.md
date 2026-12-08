# Collecting Request IDs and Preparing Support Cases

A **Spring Boot** application on Alibaba Cloud occasionally encounters errors that operations teams cannot resolve from a bare "403 Forbidden" or "InternalError" line alone. For example, Java calling **Object Storage Service (OSS)** to download an invoice receives `AccessDenied`, a pipeline calling **Elastic Compute Service (ECS) OpenAPI** is denied editing a Security Group, or an **RDS** backup task fails. The cloud provider needs the specific call's **Request ID** to trace internal handling systems. Sending only a cropped HTTP 500 screenshot or truncated stack trace wastes multiple support round-trips.

Conversely, **not every error produces a Request ID**. When DNS, TCP, or TLS fails before the server handles the request, the client receives no ID from Alibaba Cloud. An **Application Real-Time Monitoring Service (ARMS)** `traceId`, `slb_xtrace` in ALB logs, or an application-generated ID are also **not OpenAPI/OSS Request IDs by default**. You must clearly distinguish who issues each identifier and where to look it up.

This lesson belongs to the **Troubleshooting** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, following the journey of building and running Alibaba Cloud workloads across accounts/RAM, VPC, ECS, OSS, and RDS through containers, serverless, event integration, security, monitoring, and cost management. It walks through collecting Request IDs from **Console, OpenAPI Explorer, CLI, Java SDK, and OSS**, correlating **ARMS/SLS/ActionTrail**, assembling a timestamped evidence package, and submitting a **support ticket** with sensitive data properly redacted.

**Safety rule:** Never share AccessKeys, STS tokens, Authorization/Cookie headers, active signed URLs, private keys, DB passwords, raw HAR/packet captures, or customer PII over unapproved channels. Only access accounts, resources, logs, and requests you are authorized for, and never perform destructive actions solely to trigger a Request ID.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish **Alibaba Cloud RequestId**, `x-oss-request-id`, `x-acs-request-id`, `traceId`, `spanId`, application request IDs, ALB trace fields, and ActionTrail event IDs.
2. Capture Request IDs on success and failure from **OpenAPI, CLI, Console DevTools, Java SDK, and OSS HTTP responses**.
3. Recognize when no Request ID exists due to DNS/TCP/TLS failures, timeouts, or client-side validation, and collect substitute evidence instead.
4. Record exact HTTP/service-specific error codes, operations, Region, endpoints, principals, resource IDs, UTC timestamps, and retry attempts.
5. Use **OpenAPI Troubleshoot**, ActionTrail, ARMS, and SLS to narrow down root causes before contacting support.
6. Correlate **appRequestId → traceId → cloud API RequestId** accurately within system boundaries.
7. Implement structured logging and a correlation filter in Spring Boot without leaking tokens or user data.
8. Draft a support ticket containing impact, expected/actual behavior, steps to reproduce, time window, evidence, and specific questions.
9. Redact screenshots, CLI outputs, HAR files, and logs before sharing while preserving raw evidence under restricted retention.
10. Verify fixes using health checks, SLIs, and business tests rather than relying solely on "ticket closed" status.

## 2. What a Request ID Does and Where Its Limits Lie

A **Request ID** is an identifier emitted by the API handling system to locate a single call. It is a **lookup key**, not a root-cause explanation. On its own, a lone ID does not tell support:
- Which command ran, against which **product, API version, or Region**?
- Did the call succeed or fail? What were the HTTP code, `Code`, and `Message`?
- Which **RAM role/STS principal** or permission scope made the call?
- Which resource, account, VPC, cluster, or bucket was targeted?
- Did the error happen once or thousands of times over 10 minutes?
- Did retries trigger subsequent successes or duplicate side effects?
- Were live end users affected or only a staging environment?

An effective case combines **RequestId + code + timestamp + operation + account/Region/resource + impact + evidence**. Never assume all Alibaba Cloud services share the same UUID format or trace retention period.

## 3. Distinguishing Identifier Types

| Identifier | Issuer | Where to Look It Up | Is It a Cloud Request ID? |
|---|---|---|---|
| `RequestId`/`requestId` in OpenAPI JSON | Alibaba Cloud API | OpenAPI Troubleshoot, audit/service logs | **Yes** |
| `x-acs-request-id` in response headers | Certain OpenAPI gateways | API headers/diagnostics | **Yes, when returned** |
| `x-oss-request-id` / OSS XML `RequestId` | OSS | OSS diagnostics/real-time logs/support | **OSS Request ID** |
| `x-oss-ec` / `EC` | OSS | Fine-grained OSS error diagnosis | **No** (error subcode) |
| `traceId` / `spanId` | OpenTelemetry/ARMS instrumentation | Distributed traces and correlated logs | **No** |
| `X-App-Request-Id` | Java app or internal gateway | Application logs | **No** |
| `slb_xtrace` | ALB Standard tracing if enabled | SLS ALB access logs | **Not by default** |
| `eventId` | ActionTrail | Audit event records | **Not by default** |
| Pod UID / K8s event UID | ACK/Kubernetes | Cluster events/audit | **No** |
| Ticket ID | Support portal | Support case tracking | **No** |

A single user action hitting a Java API can emit **one `appRequestId`, one distributed `traceId`, multiple `spanId`s, several OSS Request IDs, and an ECS API `RequestId`**. Never slap a single label everywhere and treat your own string as the cloud provider's ID.

### 3.1. One Incident Often Produces Multiple Request IDs

When 500 requests fail over 5 minutes, collect **3–5 representative IDs**: the first failure, common failures, distinct error codes, and one healthy comparison call if helpful. Record the **time window and error rate**. Preserve complete, uncropped IDs in secure tickets; never truncate Request IDs or replace them with self-assigned strings.

## 4. Minimum Evidence Package

| Field | Illustrative Example | Meaning |
|---|---|---|
| Incident ID | `INC-2026-1129-07` | Internal cross-reference |
| Product & operation | `ECS ModifySecurityGroupAttribute` | Exact service and API |
| Region / endpoint | `cn-hangzhou` / `ecs.cn-hangzhou.aliyuncs.com` | Exact lookup target |
| Resource ID | Instance/SG/ALB/RDS/bucket ID | Affected resource |
| Cloud RequestId | `<ID_FROM_SERVICE>` | Note exact extraction source |
| Status / Code | `403 / Forbidden.RAM` | Error classification |
| Message | Redacted excerpt | Diagnostic clue |
| Principal | RAM role/principal type | Share only over authorized channels |
| UTC timestamp | `2026-11-29T02:15:23.310Z` | Exact event matching |
| Time window | `02:15–02:27 UTC` | Incident span |
| App ID / trace ID | `APP-1` / `TRACE-1` | Links logs and call chains |
| Expected / actual | Update SG description / received 403 | Expected vs. observed behavior |
| Recent changes | Deployed v2 / edited policy 10 min ago | Hypothesis to check |
| Business impact | 18% pipeline jobs fail, orders unaffected | Guides prioritization |
| Evidence refs | SLS log, screenshot, sanitized JSON | Verification material |
| Owner / contact | Platform team / on-call | Coordination and sign-off |

**Timezones:** Vietnam uses UTC+07:00, so **09:15 local time = 02:15 UTC** on the same date. Always write ISO 8601 timestamps with explicit timezone—never say "9 AM today," as SLS, ARMS, and browsers may render different local zones.

## 5. Initial Triage Workflow

~~~mermaid
flowchart TD
    A["Receive error / customer impact"] --> B["Record UTC + product + resource + region"]
    B --> C{"HTTP response received from Alibaba API?"}
    C -->|"Yes"| D["Capture RequestId: body/header/SDK"]
    C -->|"No"| E["Record client exception + DNS/TCP/TLS evidence"]
    D --> F["Code, Message, status, attempt/retry"]
    E --> F
    F --> G["OpenAPI Troubleshoot / OSS docs / ActionTrail / SLS/ARMS"]
    G --> H{"Root cause and safe fix identified?"}
    H -->|"Yes"| I["Apply controlled fix + verify business impact"]
    H -->|"No"| J["Sanitize evidence + submit support ticket"]
    J --> K["Follow up, enrich evidence, verify outcome"]
~~~

In the **first 5 minutes**:
1. Record UTC timestamps, service, Region, and app correlation ID/`RequestId` if present.
2. Assess **blast radius**, success rate, API error codes, and recovery options.
3. Preserve logs/traces before log rotation, short retention, or Pod restarts erase them.
4. Do not enable full SDK HTTP "all headers + body" debug logging across production by default.
5. For severe outages, execute internal incident runbooks/rollbacks **in parallel** with evidence collection—never wait on a support ticket before stabilizing production.

## 6. OpenAPI RequestId in Success and Error Responses

Alibaba Cloud OpenAPI responses generally include `RequestId` in JSON (casing varies slightly by API), and some gateways also set `x-acs-request-id` in headers. Example with **all IDs replaced by placeholders**:

~~~json
{
  "RequestId": "EXAMPLE-ID-FROM-SERVICE",
  "HostId": "ecs.cn-hangzhou.aliyuncs.com",
  "Code": "Forbidden.RAM",
  "Message": "User is not authorized for this operation",
  "Recommend": "https://api.alibabacloud.com/troubleshoot"
}
~~~

- `RequestId`: provider-assigned request identifier.
- `Code`: machine-readable error code for lookup.
- `HostId`: handling endpoint if returned by the API.
- `Message`: may disclose resource/role names; redact before broad sharing.
- `Recommend`: official diagnostic link.
- `AccessDeniedDetail`: for RAM errors, may contain `AuthAction`, `AuthPrincipalType`, `NoPermissionType`, and `EncodedDiagnosticMessage`; keep inside secure channels.

A bare HTTP `403` does not reveal which permission failed. Inspect `Forbidden.RAM` and `AuthAction`—never grant account-wide `AdministratorAccess` just as a shortcut.

## 7. Capturing Request IDs from the Alibaba Cloud Console

If an error popup shows a **Request ID**, copy it verbatim alongside the UTC timestamp. Otherwise:

1. Open the Console and select the exact **Region, product, and resource**.
2. Open **F12 → Network** in an authorized browser before reproducing the action.
3. Filter Fetch/XHR traffic; OpenAPI docs often cite `api.json?`, though console screens vary.
4. Click the failing request at the exact error timestamp and inspect **Response/Preview/Headers**.
5. Copy `RequestId`/`requestId` from JSON or `x-acs-request-id` from headers if present.
6. Note `action/operation`, HTTP status, endpoint, UTC timestamp, and resource ID.
7. Save screenshots/evidence **after redacting tokens and sensitive headers**.

**Never export a raw HAR** directly into chat or tickets without sanitization: HAR files frequently capture Cookies, Authorization headers, CSRF tokens, signed URLs, and personal data in payloads. Store raw artifacts in a restricted internal vault and attach sanitized copies to approved support channels.

### 7.1. When No RequestId Appears

- Browser CORS, DNS, or TLS errors occur before any API response arrives.
- Console screens may call a BFF/proxy that nests `RequestId` inside the JSON body or surfaces it only in UI alerts.
- Not all response headers emit `x-acs-request-id`.
- To isolate service-side behavior safely, test via **OpenAPI Explorer** with read-only APIs or in a sandbox—never create/delete production resources merely to probe.

## 8. OpenAPI Explorer, Troubleshoot, and Self-Diagnosis

**OpenAPI Explorer** lets you select services, operations, and parameters, returning `RequestId` and `Code/Message`. **OpenAPI Troubleshoot** looks up specific `RequestId`s and error codes for supported products.

Workflow:
1. Pick the exact Region, endpoint, API version, and operation.
2. For an active failure, **look up the original RequestId first** instead of re-running destructive operations.
3. Review diagnostic output: `AuthAction`, principal type, required permissions, quotas, resource existence, or parameter validation.
4. If a `Recommend` URL is returned, confirm it points to the official domain and strip any private parameters before sharing.
5. If a test call is required, execute a read-only operation or use an authorized sandbox and record the **new** RequestId separately.
6. If Troubleshoot returns "not found" or unsupported, keep the original ID, timestamp, and payload anyway—do not conclude the service never received the request based solely on Troubleshoot lookup.

Per August 2026 Alibaba Cloud OpenAPI docs, `RequestId` lookups apply across Console, Explorer, SDKs, CLI, and Terraform provider errors. Remember these tools may be pointed at **different accounts or regions** if misconfigured—verify identity and region before concluding.

## 9. Alibaba Cloud CLI and ID-Less Client Errors

Example **read-only** CLI call using a least-privilege profile:

~~~bash
# Adjust Region as appropriate; run only against authorized accounts.
aliyun ecs DescribeInstances \
  --region cn-hangzhou \
  --RegionId cn-hangzhou
~~~

Successful output typically includes `RequestId`. If rejected, CLI prints error fields such as:

~~~text
ERROR: SDK.ServerError
ErrorCode: Forbidden.RAM
RequestId: <ID_FROM_RESPONSE>
Message: User not authorized to operate on the specified resource
~~~

Key precautions:
- CLI debug/verbose modes can print raw HTTP parameters, credentials, and bodies.
- Never share `~/.aliyun/config.json`, environment variables holding `ALIBABA_CLOUD_ACCESS_KEY_SECRET`, or STS tokens.
- `DescribeInstances` can return extensive resource metadata; share only relevant excerpts.
- If the CLI fails on DNS/TLS/token refresh **before reaching the API**, no operation `RequestId` exists.
- Store redacted outputs in your restricted evidence repository tagged with **CLI profile, Region, and UTC**.

## 10. Alibaba Cloud Java SDK V2: Extracting RequestId from TeaException

Alibaba Cloud OpenAPI Java examples use `com.aliyun.tea.TeaException` with `getRequestId()` and `getCode()`. This Java 17 helper wraps an SDK `Callable`:

~~~java
import com.aliyun.tea.TeaException;
import java.util.concurrent.Callable;
import java.util.logging.Logger;

public final class CloudApiEvidence {
    private static final Logger LOG =
        Logger.getLogger(CloudApiEvidence.class.getName());

    private CloudApiEvidence() {}

    public static <T> T execute(Callable<T> apiCall) throws Exception {
        try {
            return apiCall.call();
        } catch (TeaException e) {
            LOG.warning(() -> "cloud_api_failed requestId="
                + compact(e.getRequestId())
                + " errorCode=" + compact(e.getCode()));
            throw e;
        }
    }

    private static String compact(String input) {
        if (input == null || input.isBlank()) return "unavailable";
        String safe = input.replaceAll("[^A-Za-z0-9._:-]", "_");
        return safe.substring(0, Math.min(safe.length(), 160));
    }
}
~~~

Callers can run `CloudApiEvidence.execute(() -> client.describeInstancesWithOptions(request, runtime))` once SDK clients and requests are initialized. **Never log raw `e.getData()`, request bodies, or tokens** in production; exception maps may disclose account/role identifiers, diagnostic payloads, and resource metadata. If a wrapper translates `TeaException` into a generic exception, preserve the `RequestId` and error code before losing the cause.

### 10.1. When `TeaException` Has No ID

- `UnknownHostException`, `ConnectException`, or TLS handshake failure before provider processing.
- Client-side serialization or parameter validation failures.
- Credential provider/STS failures before the main API call.
- Dropped HTTP responses or read timeouts that the client cannot parse.
- Upstream proxy errors before reaching Alibaba Cloud.

Record the client exception class, endpoint host, UTC timestamp, timeout, attempt count, `appRequestId`, and network path. **Never invent a fake UUID and label it `providerRequestId`.**

## 11. OSS: Request IDs in Headers, XML, SDK, and Logs

Primary collection points for **OSS**:

| Location | Field Name | Notes |
|---|---|---|
| HTTP response header | `x-oss-request-id` | Server Request ID, including most error responses |
| HTTP response header | `x-oss-ec` | Error subcode (**not** a Request ID) |
| XML error body | `RequestId`, `Code`, `Message`, `HostId`, `EC` | Keep the full `RequestId` |
| Java OSS SDK | `OSSException.getRequestId()` | OSS service-side rejection |
| Java OSS result | `PutObjectResult.getRequestId()` | Successful upload call |
| OSS real-time logs | `request_id` | Depends on logging enablement, indexing, and retention |
| Browser Network | Response Headers | Grab headers from the exact failing object request |
| `ossutil` output | Request ID when exposed | Match exact command and object |

Illustrative OSS error response:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/xml
x-oss-request-id: EXAMPLE-OSS-ID
x-oss-ec: 0003-EXAMPLE

<Error>
  <Code>AccessDenied</Code>
  <Message>Access denied</Message>
  <RequestId>EXAMPLE-OSS-ID</RequestId>
  <HostId>example.oss-cn-hangzhou.aliyuncs.com</HostId>
  <EC>0003-EXAMPLE</EC>
</Error>
~~~

**`EC` codes can evolve—never hardcode them as a stable API contract.** `RequestId` is the primary key for support lookup. For OSS 403s, also capture bucket/Region, key or prefix (**masked if containing PII**), operation, HTTP method, KMS/bucket policy context, UTC timestamp, and `x-oss-ec`.

### 11.1. Browser and `curl`

In a browser: F12 → Network → select the exact failing object request → Response Headers → `x-oss-request-id`. For public sandbox objects:

~~~bash
# Only for PUBLIC or authorized test objects; never paste active signed URLs.
curl -sS -D - -o /dev/null \
  'https://example-bucket.oss-cn-hangzhou.aliyuncs.com/public/test.txt'
~~~

**`GET`/`HEAD` are distinct operations from `PUT`**: running a new `GET` will not reproduce the `RequestId` of an earlier failed `PUT`. Never paste live presigned URLs into chats, tickets, shell histories, or screenshots.

### 11.2. Java OSS SDK: Success and Failure

~~~java
import com.aliyun.oss.OSS;
import com.aliyun.oss.OSSException;
import com.aliyun.oss.ClientException;
import com.aliyun.oss.model.PutObjectResult;
import java.io.ByteArrayInputStream;
import java.util.logging.Logger;

public final class OssEvidence {
    private static final Logger LOG =
        Logger.getLogger(OssEvidence.class.getName());

    public static String putSandbox(
        OSS client, String bucket, String key, byte[] bytes) {

        try {
            PutObjectResult result = client.putObject(
                bucket, key, new ByteArrayInputStream(bytes));
            LOG.info("oss_put_ok requestId=" + result.getRequestId());
            return result.getRequestId();
        } catch (OSSException e) {
            LOG.warning("oss_put_rejected requestId=" + e.getRequestId()
                + " errorCode=" + e.getErrorCode());
            throw e;
        } catch (ClientException e) {
            LOG.warning("oss_transport_error providerRequestId=unavailable"
                + " exception=" + e.getClass().getSimpleName());
            throw e;
        }
    }
}
~~~

**Run on sandboxes only**: this writes an object and must never be invoked on production buckets just to "grab an ID." Configure clients and RAM role/STS credentials externally; never hardcode AccessKeys. `OSSException` captures server error responses, whereas `ClientException` covers client/transport faults that may lack a Request ID. Align imports with your project's OSS SDK version.

## 12. When No Provider Request ID Exists: Build an Evidence Envelope

~~~yaml
# Internal reporting template, NOT an Alibaba Cloud API object.
incidentId: "INC-EXAMPLE"
product: "OSS"
operation: "GetObject"
region: "cn-hangzhou"
endpointHost: "example.oss-cn-hangzhou.aliyuncs.com"
attemptTimeUtc: "2026-11-29T02:15:23.310Z"
appRequestId: "APP-0001"
providerRequestId: null
exceptionClass: "java.net.SocketTimeoutException"
stage: "read timeout; receipt status unknown"
clientTimeoutMs: 5000
retryAttempt: 2
evidenceRef: "restricted/INC-EXAMPLE/attempt-2"
~~~

Never write "the server never received it" solely because a timeout happened. A request may **already have executed server-side while the response dropped**. Before retrying resource creation, data updates, or payments, verify **idempotency tokens, resource state, and API semantics**.

| Error | Has Request ID? | Substitute Evidence |
|---|---|---|
| DNS NXDOMAIN/timeout | Usually no | Resolver, hostname, UTC timestamp, VPC DNS setup |
| TCP refused/timeout | Usually no | Target IP/port, SG/NACL/routes, SYN/RST metadata |
| TLS handshake/cert failure | Usually no | SNI, CA chain, hostname, TLS version, exception |
| Provider HTTP 403/5xx | Usually yes | RequestId, Code, Message, attempt number |
| Read timeout after sending | Uncertain | Timings, client correlation ID, side-effect reconciliation |
| Proxy/WAF rejection | Possibly proxy-specific ID | Product, matched rule, upstream stage |
| SDK serialization failure | No | SDK version, sanitized input schema/parameters |

## 13. Retries Can Generate Multiple Request IDs for One Business Action

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant A as Java order-api
    participant O as OSS API
    U->>A: GET invoice - appId=APP-1
    A->>O: Attempt 1
    O-->>A: HTTP 503, requestId=OSS-1
    A->>O: Attempt 2
    Note over A,O: Connection reset, no ID received
    A->>O: Attempt 3
    O-->>A: HTTP 200, requestId=OSS-3
    A-->>U: HTTP 200
~~~

One user call **APP-1** can span `OSS-1`, `unavailable`, and `OSS-3`. To investigate the 503, support needs **`OSS-1`**, not just the final successful ID. When an SDK retries internally, earlier attempt IDs may not surface on the final exception—document **visibility limited** honestly rather than claiming the server never saw earlier attempts.

Each attempt event should log `appRequestId, traceId, cloudService, operation, region, attempt, providerRequestId, status, errorCode, UTC`. Never automatically retry non-idempotent operations after a timeout without checking side effects.

## 14. ActionTrail: Auditing Events Against RequestId

**ActionTrail** records audit events for supported cloud control-plane actions. For ECS Security Group changes, RAM edits, or RDS configuration changes, audit events typically capture **actor, source IP, operation, timestamp, and `responseElements`**. August 28, 2026 Alibaba Cloud OpenAPI docs show querying `LookupEvents` with lookup attributes for request tracking (for example, illustrating `EventId` with the request identifier).

**Caveats:**
- ActionTrail `eventId` and API `RequestId` are not guaranteed identical across every product or event type.
- Not all data-plane operations (e.g., object GETs) appear in the same control-plane stream.
- Calls that never reached the service emit no audit event.
- Region, permissions, trail configuration, and retention govern lookup visibility.
- Query audit logs with a least-privilege role—never grant full admin merely to inspect one failure.

Once located, verify **principal, operation, `errorCode`, time, and resource**, and archive the reference. For RAM `AccessDeniedDetail`, transmit diagnostics solely via secure support channels.

## 15. ARMS `traceId` and SLS Logs: Stitching the Java Call Path

**ARMS Application Monitoring** records traces/spans when its agent or OpenTelemetry instrumentation is active, while **Simple Log Service (SLS)** stores logs. Correlation structure:

~~~text
INC-001 (UTC 02:15:23)
  ├─ appRequestId: APP-1
  ├─ ARMS traceId: TRACE-1
  │    ├─ Span: HTTP GET /invoices/123
  │    ├─ Span: RDS query
  │    └─ Span: OSS GetObject  →  OSS RequestId: OSS-1
  └─ SLS logs: APP-1 + TRACE-1 + OSS-1
~~~

**ARMS does not automatically attach OSS Request IDs to every span.** Your SDK logging or instrumentation must capture the real ID. ARMS Java offers **MDC** injection of trace IDs into Logback/Log4j/Log4j2, linking with SLS when the agent, edition, and Logstore are properly configured. If traces are missing:
1. Verify sampling rates, agent health, supported frameworks, and trace propagation.
2. Verify SLS Project/Logstore/Region, ingestion status, and retention.
3. Verify MDC log pattern formatting and SLS field indexes.
4. Never interpret "zero logs" as "the request never happened."

## 16. ALB Request Logs vs. Cloud API RequestIds

For **Application Load Balancer**:
- When calling **OpenAPI to edit listeners or server groups**, capture the **OpenAPI `RequestId`** from the API response.
- When tracing **HTTP user traffic**, inspect SLS ALB access logs: `status`, `upstream_status`, `request_uri`, `host`, `upstream_addr`, and `request_time`.
- Some ALB **Standard Edition** setups log `slb_xtrace`; field support varies by edition and configuration, and it is not an OpenAPI Request ID.
- ALB access logs **exclude pre-HTTP connection drops** such as failed TCP/TLS handshakes.
- Logs exist **only from the moment access logging was enabled**; enabling it today cannot recover yesterday's traffic.

| Scenario | Primary Evidence |
|---|---|
| OpenAPI edit to ALB listener returns `Forbidden.RAM` | API RequestId + Code/operation/principal |
| User GET via ALB returns 502 | ALB `status/upstream_status`, Host/path, app ID/ARMS trace |
| TLS handshake fails pre-HTTP | Client TLS logs, cert/SNI checks, network timing |
| Java API slow despite Healthy ALB | ALB latency/target, ARMS spans, RDS/OSS backend metrics |
| Empty ALB SLS Logstore | Check logging enablement, UTC window, Region, and TCP/TLS drops |

**Never make a fresh `DescribeLoadBalancerAttribute` call just to grab a RequestId and attach it to a prior user HTTP 502.**

## 17. Searching SLS Across the Exact Region, Logstore, and Time Window

SLS supports filtering on indexed fields—for instance, `request_id` in **OSS real-time logs**:

~~~text
request_id: EXAMPLE-OSS-ID
~~~

Or in **ALB access logs**:

~~~text
status:502 and request_uri:/api/orders
~~~

Adjust queries to match your actual Logstore schema and **field-level indexes**. If nothing shows up:
1. Verify **SLS Project, Logstore, and Region**.
2. Confirm ingestion was active during the incident window.
3. Switch the time picker to exact **UTC**, widening ±15 minutes if client clock skew is suspected.
4. Check exact field casing (`request_id`, `RequestId`, `traceId`, `status`, `upstream_status`).
5. Verify index definitions, ingestion lag, query filters, retention, and RBAC permissions.
6. Never conclude from "0 results" that the provider never saw the request.
7. Share redacted excerpts or summary queries rather than exporting entire customer-traffic logs.

Streaming ALB access logs to SLS incurs **ingestion, storage, and query costs**. Avoid leaving verbose debug logs active permanently after resolving a transient bug.

## 18. Generating an Application Request ID in Spring Boot

Create an internal **application correlation ID** in Java to link user requests and outbound cloud calls—never name your own ID `providerRequestId`. Spring Boot 3 / Jakarta Servlet example:

~~~java
package example.support;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public final class AppCorrelationFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(HttpServletRequest request,
                                    HttpServletResponse response,
                                    FilterChain chain)
            throws ServletException, IOException {
        String appId = UUID.randomUUID().toString();
        String previous = MDC.get("appRequestId");
        MDC.put("appRequestId", appId);
        response.setHeader("X-App-Request-Id", appId);
        try {
            chain.doFilter(request, response);
        } finally {
            if (previous == null) {
                MDC.remove("appRequestId");
            } else {
                MDC.put("appRequestId", previous);
            }
        }
    }
}
~~~

This generates an **internal** ID and returns it to callers so users can report "I hit an error with `X-App-Request-Id`." Never blindly trust arbitrary `X-Request-ID` headers sent from the public Internet; if an internal gateway manages correlation headers, accept/propagate them strictly within your trust boundary after input validation.

**Limitation:** MDC relies on `ThreadLocal`; `@Async`, `CompletableFuture`, WebFlux, Reactor, or RocketMQ workers execute on separate threads and **do not inherit MDC automatically**. Use proper framework context propagation or OTel instrumentation. An app ID also does not replace W3C `traceparent` headers and span trees.

### 18.1. Logging One Event per Cloud Call

~~~json
{
  "timeUtc": "2026-11-29T02:15:23.310Z",
  "service": "order-api",
  "environment": "prod",
  "releaseVersion": "v2026-11-29",
  "appRequestId": "APP-1",
  "traceId": "TRACE-1",
  "cloudService": "OSS",
  "cloudOperation": "GetObject",
  "region": "cn-hangzhou",
  "attempt": 1,
  "providerRequestId": "OSS-1",
  "httpStatus": 403,
  "cloudErrorCode": "AccessDenied",
  "elapsedMs": 92
}
~~~

IDs are illustrative. Omit query parameters, credentials, object keys exposing customer names, file contents, HTTP bodies, and full error dumps. On public APIs, expose only `X-App-Request-Id` and standardized error codes—never return stack traces or RAM diagnostic strings.

## 19. Mapping One App ID to Multiple Provider IDs

~~~mermaid
flowchart TD
    IN["Inbound HTTP - appRequestId APP-1"] --> TRACE["ARMS traceId TRACE-1"]
    TRACE --> ECS["SDK ECS Describe - RequestId ECS-1"]
    TRACE --> OSS["SDK OSS Get - attempt 1 RequestId OSS-1"]
    OSS --> RET["Retry attempt 2 - no response ID"]
    RET --> OK["Attempt 3 - RequestId OSS-3"]
    TRACE --> RDS["RDS JDBC query - SQL exception / trace span"]
    TRACE --> LOG["SLS structured events"]
~~~

An **RDS JDBC/MySQL protocol exception** is not an **RDS OpenAPI error**: SQL errors like `SQLState=23000`, `CommunicationsException`, or `Lock wait timeout` normally carry no OpenAPI `RequestId`. Capture **`SQLState`, vendor error code, DB instance ID, connection endpoint, UTC timestamp, masked SQL/query digest, and `traceId`**—never fabricate a cloud RequestId onto JDBC exceptions.

During rollbacks or retries, a single business transaction can emit logs across RDS, OSS, and queues at staggered timestamps. Correlate via `appRequestId`, `traceId`, and your **business idempotency key**—never misuse a Request ID as an idempotency key.

## 20. Per-Product Collection Matrix

| Product / Scenario | Primary Identifier | Accompanying Evidence |
|---|---|---|
| ECS / OpenAPI | JSON `RequestId` / `TeaException` / CLI | Operation, Region, instance/SG ID, Code, RAM principal |
| RAM / STS | API RequestId, `AccessDeniedDetail` if present | `AuthAction`, resource scope, role/principal (**never send STS tokens**) |
| RDS control-plane | API RequestId | Instance ID/Region, job/backup ID, engine/version |
| RDS JDBC / data-plane | `SQLState`/vendor code, `traceId` | DB endpoint, UTC, timeout, Hikari pool/slow-query data |
| OSS GET/PUT/COPY | `x-oss-request-id` or OSS XML/SDK | Bucket, Region, operation, EC, metadata/versioning/KMS |
| ALB control-plane | API RequestId | Listener/server group, operation, account/Region |
| ALB HTTP user traffic | ALB SLS `slb_xtrace` (if enabled) + app correlation ID | `status/upstream_status`, host/path/backend/latency |
| ACK control-plane | Cloud API RequestId where present | Cluster ID, operation, namespace |
| ACK Kubernetes errors | K8s resource UID/events, audit records | `kubectl describe`/events, Pod/container/Ingress |
| SAE / Function Compute | API response RequestId where present | App/function version, Region, invoke/deployment timestamps |
| VPC / EIP / NAT | Change-operation API RequestId | VPC/vSwitch/route/ACL/ENI IDs and network timing |
| Security products | API RequestId or policy/alert event ID | Matched rule/version, action, anonymized traffic |
| Terraform / CLI | Provider/API RequestId when surfaced | Provider version, resource address, plan/action |
| Billing | Order/bill line ID or support case ID; API RequestId if any | Account (via ticket), product/item, invoice period |

Do not apply OSS RequestId rules to ALB HTTP traffic or RDS SQL queries. **Identifier type dictates where you look.**

## 21. Preliminary Cause Triage Before Opening a Ticket

| Error Code / Symptom | First Causes to Check | Evidence |
|---|---|---|
| `Forbidden.RAM` | Wrong role, action, resource, or condition | RequestId, `AuthAction`, role policy, UTC |
| `InvalidParameter` | Bad value, Region, format, or API version | Operation, sanitized params, RequestId |
| `ResourceNotFound` | Wrong ID, wrong Region, deleted object | Region, resource ID, operation, timestamp |
| `QuotaExceeded` / `Throttling` | Account quota, QPS, rate limits | Code, usage stats, retry rate, sample RequestIds |
| OSS `AccessDenied` | RAM/bucket policy, ACL, KMS, signature, object owner | `x-oss-request-id`, `EC`, bucket/key scope |
| OSS `SignatureDoesNotMatch` | Canonical request, clock skew, V4 region, signed headers | RequestId/EC, masked signing config, clock check |
| Service-side HTTP 5xx | Provider/service issue or dependency | RequestId, UTC window, Region, retry counts |
| TLS handshake failure | Endpoint, CA/SNI, TLS protocol, network | Client logs, cert metadata (no provider ID) |
| ECS timeout | SG/routes/DNS/SNAT/port, client timeout | Network stage, source/dest, packet metadata |
| ALB 502/503 | Target, route, protocol, backend status, QPS | ALB logs + app trace (not OpenAPI RequestId) |
| ACK Pod CrashLoop | Image/env/secret, OOM, readiness probe | Pod UID/events/logs, release revision |
| RDS SQL deadlock | Contending transactions, indexes, queries | `SQLState`/vendor error, DB metrics/traces |
| Cost anomaly | Billing line item, usage burst, discount mismatch | Bill/usage IDs, time window, exact account |

Before submitting a ticket, document **every check already completed and its result** so Support does not ask you to repeat basic checks. Clearly separate **facts**, **hypotheses**, and **actions** (e.g., "RAM policy changed 10 minutes earlier" is a fact; "that policy caused the 403" is a hypothesis).

## 22. Defining Business Impact and Severity

A strong ticket states **measured impact**, not subjective urgency:

- Percentage of failing requests, affected accounts/tenants, and exact start time.
- Specific app/API, Region/AZ/instance/cluster.
- Production vs. staging, and whether workarounds/failovers exist.
- Blocked business capabilities: orders, payments, invoicing, login, deploys, or monitoring.
- Suspected data loss or corruption? **Escalate data-safety incidents separately** from latency issues.
- Map severity to your **actual support plan criteria**—never label a ticket "P0" expecting an SLA tier the account has not purchased.

Illustrative statement: "From 02:15Z to 02:27Z, roughly 38% of production invoice downloads in Region A returned OSS 403; order creation remained healthy; no data loss observed; temporary fallback serves cached copies." These numbers are **purely a teaching scenario**.

### 22.1. Never Wait on Support During an SLO Breach

When customers are impacted, execute internal incident response immediately—shed load, roll back, trip circuit breakers, or fail over per runbook while protecting against duplicate writes. A support ticket is a **diagnostic escalation channel**, not a substitute for operating your service.

## 23. Complete Support Ticket Template

~~~text
TITLE:
[OSS][prod][cn-hangzhou] Intermittent AccessDenied on GetObject

ENVIRONMENT:
Alibaba Cloud product: OSS
Account / Organization: [provide only in secure ticket field]
Region: cn-hangzhou
Resource: [bucket / affected prefix redacted]
Client: Java 17, Spring Boot 3.x, OSS SDK version [actual version]
Network path: ACK pod -> VPC/private OSS endpoint (verified)

IMPACT:
Start UTC: 2026-11-29T02:15:00Z
End UTC / ongoing: 2026-11-29T02:27:00Z
Observed error rate: 38% of invoice downloads (example)
Business effect: invoices unavailable, order creation unaffected
Workaround: limited internal retry with backoff, no public exposure

EXPECTED:
Authorized role can read an existing invoice object.

ACTUAL:
HTTP 403, Code=AccessDenied, EC=[actual EC]
Alibaba Cloud request IDs:
- [ID 1 from x-oss-request-id, 2026-11-29T02:15:23Z]
- [ID 2 from OSSException.getRequestId(), timestamp]
Successful comparison request ID: [ID 3, if safe/relevant]

REPRODUCTION:
1. Use authorized application role from workload in Region.
2. Call OSS GetObject on a sandbox-safe representative object.
3. Observe error. Do not include access credentials or signed URL.

RECENT CHANGES:
- 02:05Z: RAM policy adjusted (change ticket ID)
- 02:12Z: Java deployment v2 completed (release ID)

CHECKS COMPLETED:
- Verified bucket Region and endpoint
- Verified object existence, KMS key state, SDK v4 signing
- Compared failing and successful roles
- Checked application trace + SLS log timestamps

EVIDENCE:
- redacted-error-response.json
- request-id-timeline.txt
- traces-links.txt (secure access)
- redacted-configuration-diff.txt

QUESTIONS FOR SUPPORT:
1. Which authorization condition rejected these specific RequestIds?
2. Is there any regional service-side event during the UTC window?
3. Which supported remediation can avoid weakening bucket policy?

CONTACT / UPDATE:
On-call team, next status checkpoint, ticket/incident reference.
~~~

This is an **illustrative template** with zero live IDs. For ECS/RDS/ALB cases, adapt every field and reproduction step accordingly—never paste `OSS GetObject` into unrelated tickets. **Never paste confidential secrets just to fill out every box.**

## 24. Reproduction Must Be Minimal, Authorized, and Non-Destructive

An effective reproduction guarantees:

1. Same **product, Region, endpoint, API version, and operation**.
2. Same identity/permission conditions—prefer an equivalent sandbox role over production credentials.
3. Target **sandbox or read-only resources** wherever possible.
4. Capture expected vs. actual, HTTP status, RequestId, and UTC timestamp.
5. Change **one variable at a time** to isolate cause.
6. If reproduction strictly touches production data, clearly explain why **reproducing safely is not feasible** without risk.
7. Never execute `DeleteObject`, `ReleaseInstance`, `DropDatabase`, or `ModifySecurityGroup` in production merely to prove an error.
8. Never paste `curl` commands containing raw `Authorization`, tokens, or signed URLs.
9. Never disable TLS validation or open `0.0.0.0/0` SGs as a shortcut.
10. Record the **RequestId of each attempt** separately rather than substituting a fresh ID for an old error.

### 24.1. Using `curl` Properly

~~~bash
# Read-only request against an authorized public/test object.
curl -sS -D - -o /dev/null \
  -w 'http=%{http_code} duration=%{time_total}\n' \
  'https://example-bucket.oss-cn-hangzhou.aliyuncs.com/public/test.txt'
~~~

This tests only an unauthenticated `GET` against a **sample URL**; it neither reproduces failed authenticated `PUT`/`COPY`/`DELETE` calls nor proves production recovery.

## 25. Incident Timeline: Verifiable Milestones

| UTC Time | Event | Source | Confidence |
|---|---|---|---|
| 02:05:10 | RAM policy v3 applied | ActionTrail/change ticket | Confirmed |
| 02:12:30 | Java v2 deployed | CI/CD commit/release ID | Confirmed |
| 02:15:23 | OSS 403 RequestId A | OSS response/SDK | Confirmed |
| 02:15:23 | App request APP-1 failed | SLS/ARMS | Confirmed |
| 02:16:00 | 5xx climbed to 38% | ARMS metrics | Confirmed |
| 02:20:00 | Suspected IAM role change | On-call hypothesis | **Unconfirmed** |
| 02:27:00 | Policy rolled back per change approval | Audit | Confirmed |
| 02:29:00 | SLIs recovered | ARMS/SLS, synthetic check | Confirmed |

Timestamps are **hypothetical**. Track **timezones, clock sources, and skew**—a 7-minute clock drift on one node breaks cross-system ID correlation. Never erase failed checks or intermediate changes; keep an accurate record of every intervention and operator.

## 26. Redaction: Provide Enough Data to Diagnose Without Leaking Secrets

| Data Type | Pre-Submission Handling |
|---|---|
| **AccessKey ID/Secret, STS token, SessionToken** | **Never send**; revoke/rotate immediately if leaked |
| HTTP `Authorization` / Cookie / Set-Cookie | Strip value and replace with `[REDACTED]` |
| Presigned URL / query signature | Send masked host/path only; drop query/token |
| DB password / JDBC URL with credentials | Keep DB type/host as needed; strip user/password |
| Customer names, emails, phones, payments | Remove or anonymize per privacy policy |
| OSS object keys containing PII | Retain non-sensitive prefix or pseudonymize |
| Full account UID / sensitive resource IDs | Submit **only inside authenticated ticket fields** when required, never public chats |
| `x-oss-request-id` header / OpenAPI `RequestId` | Provide **in full inside secure tickets** |
| RAM `AccessDeniedDetail` / encoded diagnostics | Share only per support instructions via approved secure channels |
| Code snippets | Strip credentials, sensitive private endpoints, customer payloads |
| HAR / pcap captures | Store originals in restricted vault; share reviewed **sanitized** copies only |
| SLS / ARMS direct links | Verify access permissions and expiration; never share public token URLs |

A simple auditable rule: **extract targeted metadata first** rather than dumping everything and hoping recipients skip secrets. When raw artifacts are genuinely necessary, use approved encrypted upload channels with retention limits, access logs, and scheduled deletion.

### 26.1. Redaction Must Preceding Screenshots Safely

Covering tokens in an image editor must **permanently erase/flatten** pixels rather than drawing semi-transparent or recoverable layers. Never share SVG/PDF exports containing hidden raw text layers. For HAR/JSON exports, scrub fields **in the exported file data itself**, not merely in an IDE display fold.

## 27. Submitting Tickets Through Official Channels

Per Alibaba Cloud After Sales Support docs (updated June 2, 2026):

1. Sign in to the **Alibaba Cloud Console** with an account authorized to manage tickets.
2. In the navigation bar, go to **Tickets → Submit Ticket** (exact menu labels vary slightly).
3. Select the exact **product and issue category**, describe impact, and populate required fields.
4. Paste complete Request IDs with extraction sources, UTC timestamps, Region, and error Codes/Messages.
5. Attach **redacted evidence** while retaining raw artifacts internally per policy.
6. Include safe steps to reproduce, checks already attempted, and targeted questions.
7. After submission, record the **ticket ID** in your incident log and assign an on-call owner to track updates.

**Every support plan includes ticket submission**, while phone, web chat, and TAM access depend on support tier (current docs cover expanded channels under Enterprise plans). Never promise fixed response times or higher-tier SLAs on accounts without verified entitlement. During outages, invoke escalation channels **matching your support plan** alongside internal incident management.

### 27.1. Submitting a Ticket Does Not Mean Granting Admin Access

Support may request supplemental diagnostics. Grant access only after verifying identity, scope, expiration, and approval—never paste passwords or AccessKeys into tickets. If requested to send encoded diagnostics, share the **exact documented field** over secure channels rather than pasting raw IAM policies containing sensitive info.

## 28. Managing Tickets Effectively After Submission

Multi-round tickets stay productive when structured consistently:

- **Known facts:** Request IDs, timestamps, error codes, and metric trends.
- **Hypotheses:** IAM conditions, endpoint mismatches, regional quotas—explicitly flagged as unproven.
- **Actions taken:** every change with UTC time, owner, change ID, and outcome.
- **Requested action:** specific checks needed from Alibaba Cloud (request chain, quota, auth evaluation, or product guidance).
- **Next update:** internal status owner and checkpoint time.
- **Escalation:** driven by business impact and support tier, referencing the single ticket ID to avoid duplicates.
- **Closure criteria:** API succeeds, SLIs hold, business tests pass, and zero data inconsistencies remain.

Never mark an issue "fixed" based on a single lucky request. For intermittent errors, verify over a sufficient **observation window** and sample size. Support confirmation addresses only the cloud/infrastructure cause; your engineering team remains responsible for **idempotency, lost messages, payments, and data reconciliation**.

## 29. Case Study A: OSS 403 Causing Java Backend HTTP 500

**Hypothetical scenario:** `POST /invoices` generates PDFs and uploads to OSS via Java SDK; 38% of requests fail after a RAM role edit.

**Observations:**
1. Spring Boot logs `appRequestId=APP-91` and trace `TRACE-91`.
2. OSS SDK `OSSException` yields `getRequestId()=OSS-91` and `getErrorCode()=AccessDenied`.
3. OSS response header `x-oss-ec` points to the exact denial reason.
4. Security team inspects role ARN/principal, bucket policy, and KMS permissions **via internal RBAC** without sharing tokens.
5. Search OSS diagnostics/real-time logs for `request_id=OSS-91` where logging is active.
6. Cross-check ActionTrail around the RAM policy update and identify impacted environments.
7. Restore least-privilege action/resource conditions instead of granting full bucket access.

**Support package (if unresolved):** OSS RequestId, EC, masked bucket/Region/prefix, `PutObject`, SDK version, role type, UTC window, policy change ID, sanitized error, and impact metrics.

**Verification:** sandbox upload succeeds, production order/invoice success rates recover, zero duplicate invoice objects exist, and **RCA** documents the exact missing permission rather than writing "fixed OSS."

## 30. Case Study B: ECS `Forbidden.RAM` in CI/CD

**Hypothetical scenario:** a CI pipeline updating a sandbox ECS Security Group description fails with HTTP 403.

**Observations:**
1. `ModifySecurityGroupAttribute` returns `Code=Forbidden.RAM` and RequestId `ECS-91`.
2. `TeaException.getRequestId()` surfaces the exact same value when parsed by the SDK.
3. Looking up the RequestId in OpenAPI Troubleshoot identifies the missing `AuthAction` or mismatched resource condition.
4. ActionTrail reflects the exact calling user/role at that timestamp.
5. Testing manually under a personal account **does not prove** the automation role is healthy.
6. Security team grants least-privilege permission scoped to the target SG ID/resource group without assigning `AdministratorAccess`.
7. Re-run the sandbox pipeline, recording the new RequestId and updated policy version.

**Support package (if unclear):** ECS operation/Region, RequestId, `Forbidden.RAM`, principal type, redacted `AccessDeniedDetail`, policy version, exact UTC timestamp, and deployment impact—never raw STS tokens or full CI env dumps.

## 31. Case Study C: ALB 502 and Client Timeouts Without a Cloud RequestId

**Hypothetical scenario:** Java API `GET /orders` intermittently returns 502 behind ALB. Users only see `X-App-Request-Id=APP-220`. ALB access logs show `status=502`, `upstream_status=-`, request time, and backend address; no OpenAPI RequestId exists for **data-plane traffic**.

Workflow:
1. Search Java/SLS logs for `appRequestId` and ARMS for `traceId` if traffic reached the app.
2. Search ALB access logs by Host/path/UTC time; inspect `status`, `upstream_status`, and `upstream_addr`.
3. If traffic never reached the backend, check target health, SGs, network, TLS, ports, and ALB backend protocol.
4. If the backend received requests and stalled, inspect JVM CPU/GC, Hikari pools, RDS slow SQL, and p95/p99.
5. Confirm ALB access logging was already enabled prior to failure; pre-HTTP handshake failures may leave zero logs.
6. When escalating to Alibaba Cloud Support for ALB behavior, send **ALB instance/listener/server group IDs, Region, UTC, client path/method, app correlation ID, SLS ALB log excerpts, and network evidence**.
7. Never issue a fresh `DescribeLoadBalancerAttribute` call just to attach its RequestId to an earlier user HTTP 502.

**Takeaway:** lacking a cloud RequestId does not render a case helpless; network/data-plane incidents rely on **UTC timestamps, endpoints, topology, metrics, and access logs**.

## 32. End-to-End Incident Runbook: Alert to Closure

~~~mermaid
flowchart TD
    A["Alert or customer failure report"] --> B["Assess impact and assign owner"]
    B --> C["Collect proper IDs + UTC timestamps"]
    C --> D["Correlate SDK/OSS/ALB/SLS/ARMS/ActionTrail"]
    D --> E{"Safe verified fix available?"}
    E -->|"Yes"| F["Apply change per runbook"]
    E -->|"No"| G["Redact + Submit Ticket"]
    G --> H["Support findings / additional diagnostics"]
    H --> F
    F --> I["Verify technical SLIs + business invariants"]
    I --> J{"Stable across observation window?"}
    J -->|"No"| D
    J -->|"Yes"| K["RCA / evidence retention / close incident"]
~~~

### Phase 1 — Preserve

- Capture `RequestId`/EC/`Code` before retrying, as stack traces or error bodies may rotate away.
- Snapshot metric status/error rates in UTC as source-of-truth impact data.
- Avoid restarting Pods or rotating logs before collecting baseline evidence, unless immediate SLO recovery demands it.

### Phase 2 — Diagnose

- Isolate whether failures sit at client/network, API authorization, provider response, proxy, Java/RDS, or business logic.
- Consult OpenAPI Troubleshoot, OSS docs, and ActionTrail where appropriate.
- Compare failing and succeeding calls sharing the same Region, role, and operation.

### Phase 3 — Contact & Mitigate

- If unresolved, open a ticket with targeted questions and zero secrets.
- Restore user SLOs via approved rollbacks, circuit breakers, or traffic shifts rather than ad-hoc IAM/SG edits.
- Record all internal mitigations in both the ticket and incident timeline.

### Phase 4 — Verify & Learn

- Test the exact operation end to end, confirming error rates, latency, and Java/ACK/ALB/RDS health recover.
- Audit DB/OSS/queue consistency for duplicates or dropped effects.
- Add regression tests for `RequestId` extraction, redaction, logging, and tracing.
- Complete the RCA with action owners, due dates, and evidence retention rules.

## 33. Sandbox Lab: Building and Handling a Support Evidence Package

**Scope:** authorized Alibaba Cloud sandbox account with a demo Spring Boot service connected to SLS/ARMS if available. Use zero real customer data, and never open fake production support tickets that consume support bandwidth.

### Part A — Generating OpenAPI Evidence

1. Pick a **read-only** API such as ECS `DescribeInstances` in a sandbox Region.
2. Record the success `RequestId`, operation, Region, and UTC timestamp.
3. Use an intentionally restricted sandbox role lacking `DescribeSecurityGroupAttribute` (if approved) to trigger and capture `Forbidden.RAM` + `RequestId`.
4. Look up the RequestId and code in OpenAPI Troubleshoot; archive redacted JSON/screenshots.
5. Check ActionTrail for matching actor/action/time, or note lookup limitations if absent.

### Part B — OSS

1. Use an isolated sandbox OSS bucket and non-sensitive test object.
2. Issue valid `GET`/`HEAD` requests and extract `x-oss-request-id` from response headers.
3. Configure a sandbox policy to emit a controlled `AccessDenied`; capture `OSSException.getRequestId()` and `getErrorCode()`.
4. Query OSS real-time logs by `request_id` if enabled (note non-retroactivity if disabled beforehand).
5. Distinguish `EC` from `RequestId`, and avoid substituting `GET` Request IDs for failed `PUT`s.

### Part C — Java/SLS/ARMS

1. Add the Spring Boot `X-App-Request-Id` correlation filter and MDC logging.
2. Emit structured cloud-call events recording `appRequestId, cloudService, operation, attempt, providerRequestId`.
3. Where ARMS is active, verify `traceId` correlation inside SLS logs.
4. Simulate a client timeout to a test endpoint and verify `providerRequestId=null` on transport timeout.
5. Simulate 3 retry attempts, retaining the first failure ID, final success ID, and marking unanswered attempts properly.

### Part D — Case Assembly and Security

1. Populate the Section 23 template using **mock data—do not actually submit a ticket without a real incident**.
2. Produce two copies: restricted original vs. shareable redacted package.
3. Verify the redacted version contains zero Authorization headers, Cookies, STS tokens, signatures, or PII object keys.
4. Include exact UTC windows, error codes, RequestIds, and impact metrics.
5. Define closure criteria using API + business SLIs rather than "support replied."
6. Clean up **only** sandbox resources under retention rules—never delete shared projects, buckets, or RDS instances.

**Pass Criteria:** accurate ID classification, honest reporting when provider IDs are absent, sufficient evidence to reproduce/narrow the fault, zero leaked secrets, clear timeline, and documented acceptance/cleanup.

## 34. Acceptance Test Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| S01 | Successful OpenAPI call with `RequestId` | Accurate ID and operation logged |
| S02 | OpenAPI `Forbidden.RAM` | Code, RequestId, UTC, and role captured |
| S03 | Console error popup with Request ID | Copied verbatim without truncation |
| S04 | Console Network lacks `api.json` | Inspect other API endpoints rather than assuming no call occurred |
| S05 | CLI `DescribeInstances` succeeds | Valid RequestId extracted from output |
| S06 | CLI fails DNS before HTTP | No fabricated provider RequestId |
| S07 | `TeaException.getRequestId()` | Logs ID and code without raw tokens or `e.getData()` |
| S08 | SDK wrapper strips exception cause | Refactored to preserve ID and code |
| S09 | OSS XML error with `RequestId`/`EC` | Request ID clearly distinguished from error code |
| S10 | Browser OSS `GET` has `x-oss-request-id` | Extracted from exact matching object request |
| S11 | OSS `PutObject` succeeds | `result.getRequestId()` logged |
| S12 | OSS client network failure | Logs exception class and `unavailable` |
| S13 | Subsequent `GET` succeeds after failed `PUT` | Never substitute `GET` ID for the failed `PUT` |
| S14 | SDK retries 503 then succeeds | Captures all surfaced attempt RequestIds |
| S15 | Read timeout after `PUT` request | Does not assume server skipped execution |
| S16 | RDS JDBC SQL exception | Captures `SQLState`/vendor code; no fake OpenAPI RequestId |
| S17 | ActionTrail contains matching audit event | Corroborates role/action/time; logs distinct `eventId` |
| S18 | ActionTrail event missing | Documents scope/retention limitations |
| S19 | ARMS `traceId` present | Kept distinct from `providerRequestId` |
| S20 | Spring filter generates app ID | Untrusted external client headers not blindly trusted |
| S21 | Async Java executor drops MDC | Context propagation tested or missing link flagged |
| S22 | ALB `slb_xtrace` present | Never treated as OpenAPI ID |
| S23 | ALB TLS handshake failure | Does not expect HTTP access log entry |
| S24 | SLS `request_id` query returns 0 | Checks Region, index, ingestion lag, and retention |
| S25 | Screenshot exposes AccessKey | Fails redaction security gate |
| S26 | HAR holds Cookies/Bearer tokens | Raw HAR blocked from sharing |
| S27 | Ticket missing Region/UTC | Package marked incomplete |
| S28 | Ticket asserts "P0" without impact | Requires quantified impact and plan-matched severity |
| S29 | Ticket lists RequestIds without timestamps | Time window and operations added |
| S30 | Ticket closed while 5xx stays elevated | Incident remains open |
| S31 | OSS `AccessDenied` case | Captures `EC`, RequestId, and bucket policy context |
| S32 | ECS RAM case | Captures `AuthAction`, principal, RequestId; no admin grant |
| S33 | ALB 502 case | Includes access logs, upstream, and trace despite no OpenAPI ID |
| S34 | Non-idempotent retry after timeout | Side-effect reconciliation mandatory |
| S35 | Sandbox cleanup | Removes only temporary test artifacts |

## 35. Production Pre-Escalation Checklist

- [ ] Product, endpoint, Region, account (via secure channel), and resource IDs identified.
- [ ] Exact UTC timestamps and start/end incident window recorded.
- [ ] API operation/method, HTTP status, `Code`, `Message`, and `EC` (for OSS) captured.
- [ ] `RequestId` extracted **from the exact failing response**, never from an unrelated new call.
- [ ] If no provider ID exists, unknown receipt stage and client/network evidence documented clearly.
- [ ] `appRequestId`, `traceId`, retries, and per-attempt relationships tracked.
- [ ] Failure rate, customer reach, business impact, and active workarounds quantified.
- [ ] OpenAPI Troubleshoot, OSS docs, and ActionTrail queried where authorized.
- [ ] SLS/ARMS Region, logging enablement, indexes, and retention verified.
- [ ] Logs, traces, headers, and screenshots scrubbed of tokens, signed URLs, passwords, and PII.
- [ ] Raw evidence archived under strict access control and retention policies.
- [ ] Reproduction authorized, sandbox/read-only where possible, and free of side effects.
- [ ] Known facts, hypotheses, and actions taken clearly separated.
- [ ] Last-known-good state and recent changes with commit/change ticket IDs attached.
- [ ] Ticket states specific diagnostic questions for Alibaba Cloud Support.
- [ ] Ticket filed under the right Console product/category and support tier.
- [ ] Assigned owner/on-call, next update checkpoint, and plan-appropriate escalation path.
- [ ] Fix verified via API/HTTP tests, error rate, latency, and business invariants.
- [ ] Closure includes RCA, prevention items, and artifact retention rather than merely "ticket answered."

## 36. Self-Check Questions

1. Why can't a lone `RequestId` replace business impact, Region, and UTC timestamps?
2. How does `x-oss-request-id` differ from `x-oss-ec`?
3. If SSL handshake fails before OSS processes a request, is there an OSS RequestId?
4. Where can you extract `RequestId` inside Console DevTools?
5. Which fields matter most inside an OpenAPI `Forbidden.RAM` response?
6. Why shouldn't you grant full admin when `AuthAction` reports a missing permission?
7. Which accessors does `TeaException` expose for troubleshooting?
8. How do `OSSException` and `ClientException` differ in returning server Request IDs?
9. Why must you never explain a failed `PUT` using the `RequestId` from a later `GET`?
10. How many provider RequestIds can one business operation generate during retries?
11. Why doesn't a read timeout prove a `PUT`/`Create` operation never executed server-side?
12. How does an ARMS `traceId` differ from an ECS `RequestId`?
13. Can `slb_xtrace` be used to look up a `ModifyListener` OpenAPI failure?
14. For an RDS JDBC `SQLException`, what fields should you capture instead of an OpenAPI RequestId?
15. When SLS returns zero logs, what potential causes must be checked?
16. Should your app trust an `X-App-Request-Id` header arriving directly from external Internet clients?
17. Why can MDC values vanish when Java execution switches to `@Async`?
18. Is an ActionTrail `eventId` automatically identical to every product's API `RequestId`?
19. Why must tickets always specify UTC rather than "9 AM"?
20. What data must be stripped from a HAR file before sharing it with support?
21. Why is drawing a translucent overlay over a token in a screenshot unsafe?
22. Which core sections must every strong support ticket include?
23. Are phone and web-chat support included automatically under Basic Support plans?
24. For an OSS 403 error, how do `EC` and RAM policies work together in diagnosis?
25. In an ALB 502 incident with no OpenAPI RequestId, what evidence should you send?
26. Why doesn't a ticket status of "resolved" guarantee the business incident is over?
27. What must you verify before retrying a resource-creation API after a read timeout?
28. How should you proceed if you lack permissions to view ActionTrail or SLS?
29. When should you escalate according to your support entitlement?
30. Which criteria justify closing an incident and archiving the RCA?

## 37. Official References

The links below point to primary Alibaba Cloud guides and logging/tracing standards aligned with 2026 documentation. **UI layouts, SDK/API versions, Regions, support-plan entitlements, retention, and billing can change**; verify against your live account configuration before operating.

### OpenAPI, Request IDs, and Support

- [OpenAPI Explorer — Get the RequestId of an API request](https://www.alibabacloud.com/help/en/openapi/support/how-to-get-requestid) — Console F12/Network, OpenAPI Explorer, Java SDK `TeaException`, CLI, ActionTrail, and Troubleshoot.
- [OpenAPI Explorer — Troubleshooting API calls](https://www.alibabacloud.com/help/en/openapi/troubleshooting) — looking up `Code`/`RequestId` and diagnostic recommendations.
- [Alibaba Cloud After Sales Support — How to request support](https://www.alibabacloud.com/help/en/after-sales-support/latest/how-do-i-request-support-from-alibaba-cloud) — Tickets → Submit Ticket and plan-based channels.
- [Alibaba Cloud ActionTrail documentation](https://www.alibabacloud.com/help/en/actiontrail/) — audit events and control-plane operation history.

### OSS RequestIds/Errors and Diagnosis

- [OSS — Error responses](https://www.alibabacloud.com/help/en/oss/user-guide/overview-14) — `x-oss-request-id`, `x-oss-ec`, `RequestId`, `EC`, and `RecommendDoc`.
- [OSS — Obtain a request ID](https://www.alibabacloud.com/help/en/oss/user-guide/obtain-request-ids) — browser, Java SDK, `ossutil`, and logs.
- [OSS — Monitoring, diagnosis and troubleshooting](https://www.alibabacloud.com/help/en/oss/user-guide/monitoring-diagnosis-and-troubleshooting) — linking server IDs/timestamps and request evidence.
- [Alibaba Cloud SLS documentation](https://www.alibabacloud.com/help/en/sls/) — log collection, queries, field indexes, and retention.

### ALB, ARMS, and Java Logging

- [ALB — Access logs](https://www.alibabacloud.com/help/en/slb/application-load-balancer/access-logs) — `status`, `upstream_status`, `slb_xtrace`, Logstores, and pre-HTTP gaps.
- [ARMS — Associate trace IDs with Java business logs](https://www.alibabacloud.com/help/en/arms/application-monitoring/use-cases/associate-trace-ids-with-business-logs-for-a-java-application) — MDC/agent/edition and SLS integration.
- [ARMS — Log analysis](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/log-analysis) — connecting ARMS traces with SLS logs.
- [ARMS — Trace query](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/trace-query) — searching by `traceId` and operation.
- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html) — logging frameworks and context.
- [W3C Trace Context](https://opentelemetry.io/docs/concepts/context-propagation/) — distinguishing `traceparent`/`traceId` from custom request IDs.

**Remember:** An **Alibaba Cloud Request ID** must come from **the response of the exact failing service and request**. When none exists, state honestly that **no provider RequestId was received**, and supply UTC timestamps, endpoint, error class, and network evidence. A strong support case combines **product/Region/operation, RequestId(s), Code, impact, reproduction, timeline, redacted evidence, and specific questions**. Even after support supplies a fix, operations teams must **verify SLIs, data integrity, and business flows** before closing the incident.
