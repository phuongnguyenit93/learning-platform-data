# Classifying SDK Exceptions, HTTP Statuses, and Service Business Errors

When a Java application calls Alibaba Cloud OpenAPI, a failed request may be caused by configuration and Java code, the HTTP transport path, authentication mechanisms, or business rules of ECS, VPC, RDS, or another service. If you lump all of these into a single generic error and retry, the application can easily create duplicate requests, increase load, obscure the root cause, and prolong incident resolution.

This lesson belongs to the **SDK and OpenAPI for Java** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. It focuses on how to classify and handle errors when integrating Alibaba Cloud into Java applications, especially **Alibaba Cloud SDK V2.0 (Darabonba/Tea, product-generated OpenAPI clients)**. The concepts apply when building management features for ECS, OSS, VPC, databases, containers, or serverless, though specialized SDKs may use their own exception models. When working with OSS SDK for Java 2.0 or the asynchronous SDK, always check that specific SDK's documentation before applying class names from examples verbatim.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **errors occurring before an HTTP response**, **HTTP statuses**, **service error codes**, and **resource business states**.
2. Identify how SDK V2.0 Java represents errors via `TeaException`, `TeaUnretryableException`, and input/configuration validation errors.
3. Read diagnostic information accurately: HTTP status, `Code`, `Message`, `RequestId`, API name, region (`RegionId`), endpoint, and call timestamp/duration.
4. Choose the appropriate remediation: fixing configuration, adjusting RAM policies, correcting input data, rate limiting, conditional retry, or reconciling resource state.
5. Design logging, application-layer error classification, and tests for key failure branches without leaking sensitive information.

## 2. Which Layers Does an OpenAPI Request Pass Through?

For example, a Java service calls the `DescribeInstances` API to list ECS instances in the `cn-hangzhou` region.

~~~mermaid
flowchart TD
    A["Java Application"] --> B["SDK: build request, authenticate, sign, and validate input"]
    B --> C["Network / DNS / TLS / HTTP"]
    C --> D["Alibaba Cloud OpenAPI endpoint"]
    D --> E["ECS / VPC / RDS Service ..."]
    B -. "Bad config, missing credentials, validation" .-> F["Application / SDK-side error"]
    C -. "Timeout, DNS, TLS, connection dropped" .-> G["Transport error; may have no HTTP response"]
    D -. "HTTP 4xx / 5xx + Code, Message, RequestId" .-> H["Server-returned API error"]
    E -. "Insufficient quota, invalid state, resource conflict" .-> H
    E --> I["HTTP 2xx: request accepted or processed successfully"]
    I --> J["May require continued tracking of task / resource state"]
~~~

An error must be viewed across **multiple axes**, because they do not always map one-to-one:

- **Origin layer** indicates whether the failure occurred in the application, transport, or service.
- **HTTP status** describes the outcome at the HTTP protocol layer, if a response was actually received.
- **Service error code** describes the detailed reason according to the contract of an API or product; for example, authorization failure, invalid parameter, rate limit, or resource state.
- **Business outcome** indicates whether the infrastructure management request actually reached the desired state. An HTTP 200/202 does not guarantee that an asynchronous operation has completed.

| Error group | Typical symptoms | HTTP response present? | Primary remediation |
|---|---|---|---|
| Input validation or Java/SDK configuration | Missing credentials, wrong RegionId, endpoint cannot be resolved, validation, library version mismatch | Usually no | Fix configuration/code and inspect runtime environment |
| Network transport | DNS failure, connect/read timeout, TLS error, proxy, connection dropped | Possibly no | Check network/endpoint/timeouts; assess safety before retrying |
| API rejected request | HTTP 400/401/403/404/409/429 and a specific `Code` | Usually yes | Read error code, fix parameters, permissions, quota, or call rate |
| Temporary service outage | HTTP 500/502/503/504 | Usually yes | Bounded backoff and retry if the operation is safe |
| Task has not reached target state | Creation API returns success, but ECS/RDS is still `Creating`, `Starting`, or processing asynchronously | Yes, usually 2xx | Poll state via the appropriate API with a workflow-level timeout |

**Terminology note:** many Alibaba Cloud documents refer to 4xx errors as *client-side errors* or *business errors*. That means the request was rejected due to caller/application-side constraints; it **does not mean** that a Java exception on the client always corresponds to an HTTP 4xx.

## 3. Reading HTTP Statuses in Context

An HTTP status is a three-digit code returned by the server/gateway. In Alibaba Cloud OpenAPIs, the general convention is 2xx for HTTP-layer success, 4xx for request/permission/quota issues, and 5xx for service-side errors. Exact semantics still depend on each individual API.

| HTTP status | Common interpretation | What to do before retrying |
|---|---|---|
| **200, 201, 204** | HTTP request succeeded; 204 has no body | Inspect payload and business state, if applicable |
| **202** | Request accepted for processing; may not be finished yet | Track operation/job/resource per API documentation |
| **400 Bad Request** | Missing or invalid parameter, malformed data, certain business constraints | Read `Code`/`Message`, fix input |
| **401 Unauthorized** | Credentials invalid or rejected, depending on the API | Verify credential source, token expiration, and signing mechanism |
| **403 Forbidden** | Insufficient RAM permissions, blocked by policy, or service not activated | Identify Action, Resource, policy/conditions; grant least-privilege permissions |
| **404 Not Found** | Wrong API/endpoint or resource does not exist; meaning depends on the service | Check RegionId, endpoint, resource ID, and API name |
| **408 Request Timeout** | Server timed out waiting for the request | Check whether the request might already have been processed before resending |
| **409 Conflict** | Operation/state conflict, if the API uses this status code | Read `Code`; wait for state transition or fix business flow |
| **429 Too Many Requests** | Rate limited / throttled | Reduce concurrency/QPS, apply backoff and `Retry-After` if present |
| **500 Internal Server Error** | Internal service error | Bounded retry when safe; record `RequestId` |
| **502/503/504** | Upstream gateway error, service temporarily unavailable, or gateway timeout | Limit retries, monitor health, and reconcile operations with side effects |

Three important rules:

1. **Do not infer the business error from the HTTP status alone.** Two errors with HTTP 400 may require completely different actions, such as `InvalidParameter` versus `QuotaExceeded` (code names are illustrative and depend on the actual API).
2. **Do not infer the HTTP status from the exception class name.** `TeaException` in SDK V2.0 typically carries API response errors; extract the HTTP status from the SDK-provided metadata when available, and combine it with the business error code.
3. **Do not treat HTTP 2xx as the final outcome for all resource management operations.** For example, creating an ECS instance may be accepted while the VM is still initializing; the application must observe resource state before concluding it is ready.

## 4. Structure of Service-Returned Errors

An OpenAPI error response may look like the following; this is a **simulated example to explain the fields**, not a guarantee that every product returns the exact same JSON schema:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{
  "Code": "Forbidden.RAM",
  "Message": "The RAM identity is not authorized to perform this action.",
  "RequestId": "EXAMPLE-REQ-4D97-A6E3"
}
~~~

In practice, field names, casing, and body structure may vary across RPC/ROA styles, API versions, or gateways. Some services also provide `HostId`, `Recommend`, or additional details.

| Component | Question it answers | How to use |
|---|---|---|
| HTTP status | How did the server evaluate the HTTP request? | Group into 2xx/4xx/5xx and choose initial handling branch |
| `Code` / `code` | Why did the service reject it? | Cross-reference the error table of the **specific API/product**, decide whether to retry |
| `Message` / `message` | How does the service explain the error? | Controlled internal display to aid investigation; avoid branching business logic on message strings |
| `RequestId` | Which request did the server tag? | Look up in OpenAPI Diagnostics or provide to Alibaba Cloud Support |
| `HostId` / endpoint | Which access path handled the request? | Cross-check region and endpoint during diagnosis |
| `Recommend` / extra details | Does the server offer a remediation hint? | Consult for diagnosis when this field is present |

**`RequestId` only exists when a server-side endpoint generated it.** For DNS errors, pre-send configuration failures, or timeouts before any response is received, there may be no `RequestId`. Do not fabricate a placeholder ID to substitute for it. The application should attach its own `correlationId`/`traceId` to correlate logs when no server `RequestId` is available.

If HTTP 403 occurs when calling `DescribeInstances`, a sensible diagnostic sequence is: confirm the exact RAM identity the application is using, record the API name/RegionId, and check policies for the `ecs:DescribeInstances` action and any condition constraints. For HTTP 404, distinguish between "wrong endpoint/API" and "resource not found" based on the service `Code`.

## 5. Exceptions in Alibaba Cloud SDK V2.0 for Java

SDK V2.0 based on Tea typically classifies errors into two main groups in the official Java documentation:

### 5.1. `TeaException`: Error Responses from OpenAPI

`com.aliyun.tea.TeaException` typically appears when the service returned a business error, such as missing permissions or invalid parameters. Key properties to use:

- `getCode()`: detailed error code returned by OpenAPI;
- `getMessage()`: error description; SDK documentation notes the message may include the RequestId;
- `getData()`: `Map<String, Object>` containing detailed data from the error response;
- `getStatusCode()`: HTTP status when the SDK/library populated this value; **may be null** in certain situations or library versions.

Do not treat `getCode()` as an HTTP status. For instance, the code can be `InvalidParameter` while the HTTP status is `400`. Do not assume `getData().get("RequestId")` is always present; guard against nulls and structural differences when designing the logging layer.

### 5.2. `TeaUnretryableException`: Transport Errors That Cannot Complete After Attempts

`com.aliyun.tea.TeaUnretryableException` relates to network failures, such as inability to reach the endpoint or timeouts after configured retry attempts are exhausted. The SDK provides `getMessage()` and `getLastRequest()` to aid investigation.

A transport error **does not prove the server never executed the request**: connection loss while waiting for the response can happen after the server already recorded a resource create/delete command. Especially for APIs with side effects, reconcile state or use an idempotency token if supported by the API before deciding to resend.

### 5.3. Input Validation, Dependency, and Configuration Errors

Beyond the two groups above, applications may encounter validation errors (e.g., `ValidateException` in generated SDKs that support it), credential configuration failures, DNS/TLS errors in underlying libraries, or `NoSuchMethodError` caused by dependency version conflicts. These are signals to inspect **context and root cause**; do not blindly collapse everything into `TeaException` or treat every error as an HTTP error.

How to avoid confusion across SDK generations:

| SDK family | Familiar exception names | What to remember |
|---|---|---|
| **SDK V2.0 Java (Tea/OpenAPI)** | `TeaException`, `TeaUnretryableException` | Primary focus of this lesson; uses `RuntimeOptions` for per-request timeout/retry |
| **SDK Java V1.0/Classic** | `com.aliyuncs.exceptions.ClientException`, `ServerException` | Classification, configuration APIs, and metadata access differ from SDK V2.0 |
| **Specialized SDKs, async SDK** | Library/product dependent | Check each SDK's error contract; e.g., OSS Java 2.0 has its own retry mechanism and error types |

## 6. Java Example: Calling ECS and Recording Complete Error Context

This example uses SDK **V2.0** for ECS and the default credentials provider chain. The code assumes the project declares appropriate dependencies for `com.aliyun:ecs20140526`, Tea/OpenAPI, and Credentials; obtain compatible versions and generated snippets from OpenAPI Explorer for the API in use.

~~~java
import com.aliyun.credentials.Client; // Provider chain
import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;
import com.aliyun.tea.TeaException;
import com.aliyun.tea.TeaUnretryableException;
import com.aliyun.teaopenapi.models.Config;
import com.aliyun.teautil.models.RuntimeOptions;

import java.util.Map;

public class ListEcsInstances {
    public static void main(String[] args) throws Exception {
        Config config = new Config()
                .setCredential(new Client())
                .setRegionId("cn-hangzhou");

        com.aliyun.ecs20140526.Client ecs =
                new com.aliyun.ecs20140526.Client(config);

        RuntimeOptions options = new RuntimeOptions();
        options.connectTimeout = 5_000; // ms
        options.readTimeout = 10_000;   // ms
        options.autoretry = true;       // Consider enabling for read APIs
        options.maxAttempts = 3;

        DescribeInstancesRequest request = new DescribeInstancesRequest()
                .setRegionId("cn-hangzhou");

        try {
            DescribeInstancesResponse response =
                    ecs.describeInstancesWithOptions(request, options);
            System.out.println("Received DescribeInstances result.");
            // Process response.body according to the generated API schema.

        } catch (TeaUnretryableException e) {
            // Usually a network/timeout failure after configured attempts.
            System.err.println("ECS transport failure: " + e.getClass().getSimpleName());
            // Use getLastRequest() for diagnostics only after redacting credentials,
            // authorization headers, tokens, and sensitive data.
            throw e;

        } catch (TeaException e) {
            Integer httpStatus = e.getStatusCode(); // May be null
            String serviceCode = e.getCode();
            Map<String, Object> details = e.getData();

            Object requestId = details == null ? null : details.get("RequestId");
            if (requestId == null && details != null) {
                requestId = details.get("requestId");
            }

            System.err.printf(
                    "ECS API error: status=%s, code=%s, requestId=%s%n",
                    httpStatus, serviceCode, requestId);

            // At the application layer: map serviceCode and HTTP status
            // to an internal failure category, then decide return/reconcile/retry.
            throw e;
        }
    }
}
~~~

**Limitations of the example:** `data` structure and whether `statusCode` is populated may vary across library versions and error types. Do not print `getLastRequest()` or all of `getData()` directly to production logs without stripping credentials, tokens, sensitive identifiers, and user data. If the application uses RAM roles/STS, verify that the provider chain works properly on ECS, ACK, or your deployment environment; never hardcode an AccessKey in source code.

At your application's own HTTP REST layer, map errors to a safe response, for example:

~~~json
{
  "error": "CLOUD_PERMISSION_DENIED",
  "message": "The application has not been granted permission to read the ECS instance list.",
  "correlationId": "local-trace-02",
  "retryable": false
}
~~~

This is the **Java application's own error contract**, not Alibaba Cloud's default schema. Keep `serviceCode` and `RequestId` in controlled logs for diagnostics while returning concise messages to end users.

## 7. Handling Matrix and Retry Policy

Classifying the error is not enough; you must choose the right recovery action. A sound policy must evaluate **error type, whether the operation has side effects, and certainty about server state**.

| Scenario | Auto retry? | Appropriate response |
|---|---|---|
| Validation, missing parameter, misconfigured endpoint | **No** | Fix request/configuration; alert early |
| Missing/expired credentials or RAM denied | **Do not loop blindly** | Refresh credentials via provider when appropriate, fix permissions/policies |
| Resource does not exist or hard quota exhausted | **No** unless a temporary signal exists | Verify resource ID/region, request quota increase, or adjust design |
| Throttling / HTTP 429 | **Conditional** | Slow down, exponential backoff with jitter, honor `Retry-After` if returned by service |
| Temporary HTTP 5xx | **Conditional** | Bounded retry count, use circuit breaker during sustained outages |
| Timeout on a read-only API | **Usually yes**, if request is safe | Bound attempts and overall deadline |
| Timeout when creating/deleting/modifying resources | **Only after ensuring idempotency or reconciling** | Inspect resource/job state before resending |
| HTTP 2xx but task is still running | **Do not mechanically retry creation command** | Poll status-describing API with a time limit |

Alibaba Cloud SDK V2.0 Java documentation states that the SDK retry mechanism targets **network errors** and **does not automatically retry business errors** such as invalid parameters or nonexistent resources. Retries are **disabled by default**; when enabled, they can be configured on `RuntimeOptions`. Therefore, applications still need a separate handler for throttling/5xx according to the API contract, while avoiding stacked retry loops.

~~~java
RuntimeOptions options = new RuntimeOptions();
options.autoretry = true;
options.maxAttempts = 3;
options.connectTimeout = 5_000;
options.readTimeout = 10_000;

// Apply this policy only to requests evaluated as safe to retry.
// Example: read-only query APIs.
~~~

`RuntimeOptions` applies to calls using that instance and typically takes precedence over client-level defaults. SDK V2.0 Java default timeouts are documented as 5,000 ms for connect timeout and 10,000 ms for read timeout; tune them to actual system latency, overall workflow time limits, and SLO targets.

If implementing **application-layer retries** for transient error codes, the algorithm should include:

1. **Maximum attempt count** and a **global deadline** to prevent infinite retries.
2. **Exponential backoff + jitter**, such as randomizing around 200 ms, 400 ms, and 800 ms with an appropriate ceiling, so multiple instances do not retry in lockstep.
3. **Explicit conditions by `Code` and API contract**—do not retry all 4xx responses.
4. **Idempotency token** if supported by the resource creation API, or **read-after-failure** to check state before repeating write operations.
5. **Rate limiting / circuit breaker** at the application layer, plus metrics for retry count, latency, and terminal error.

Do not assume that the SDK automatically retries 429 or every 5xx under the same rules; the documented policy for Java V2.0 targets network errors, and the behavior of APIs and other libraries must be verified separately.

## 8. Diagnostic Workflow in Real Applications

Suppose a Spring Boot service receives a request to "create ECS", but the Java tier reports a failure. You can follow this workflow.

### Step 1: Determine How Far the Request Traveled

- Did it fail immediately during `Config` initialization or credential retrieval? Check the default credential chain, environment variables, RAM role/STS, and dependency versions.
- Was there a DNS, TLS, proxy, or timeout failure? Inspect DNS/endpoint, VPC/NAT, security groups, firewall, TLS trust store, timeouts, and network link health.
- Was there an HTTP 4xx/5xx response? Record status, code, `RequestId`, and move to the next step.

**Never log the AccessKey secret or the entire signed request.** Do not run continuous retries just to "see if the error goes away."

### Step 2: Read the Service Error Code Before Tweaking Configuration

For example, HTTP 403 accompanied by a message denying permission to execute `ecs:DescribeInstances`. The right action is to identify the active RAM identity and associated policies. If HTTP 400 reports a missing required parameter, fix the request model; increasing timeouts will never solve that problem.

An HTTP 404 could mean a wrong RegionId/endpoint, a nonexistent API, or an invalid resource ID. Read the specific API's error documentation and match the context before deciding what to change.

### Step 3: Check Side Effects of the Failed Call

With `RunInstances`, RDS creation, or storage resource provisioning, a client-side timeout is insufficient to conclude the action did not take place. Query using the deduplication token or resource/operation identifier as supported by the API before considering a resend.

In multi-step workflows (such as creating VPC → vSwitch → ECS), parts that already succeeded must be recorded so the workflow can **resume** or **compensate**; do not blindly replay the entire sequence.

### Step 4: Collect Enough Context for Support

An incident record should include: `operation`, `product`, `regionId`, **endpoint** (without secrets), exception type, HTTP status if present, service code, `RequestId` if present, internal correlationId, attempt count, elapsed time, and idempotency/reconciliation state. Use metrics to count errors by `product/operation/errorCode`; avoid placing `RequestId` values into metric labels as that creates huge cardinality.

### Step 5: Look Up Using `RequestId`

If the response includes a `RequestId`, use **Alibaba Cloud OpenAPI Diagnostics** and the product's error code documentation; when escalating to support, provide `requestId`, region, API, timestamp, and a description stripped of sensitive information. If there is no `RequestId`, focus on connection/credential logs, internal traces, and failure timestamps.

## 9. Analysis of Typical Cases

### Case A: Unable to Obtain Credentials in an Application Running on ECS/ACK

**Symptom:** message similar to `unable to get credentials from any of the providers in the chain`, or the provider fails before sending the request.

**Assessment:** this is usually an authentication configuration issue in the application or environment. Action: verify the role attached to ECS/ACK, STS configuration, provider chain, and required metadata access. Do not treat it as an HTTP 403 from the target API without evidence the server received the request.

### Case B: HTTP 400 Due to Missing Request Parameter

**Symptom:** `TeaException`, HTTP status may be 400; code/message states a parameter is invalid or required.

**Action:** verify the request object against documentation for the exact API version. Add validation at the service layer before invoking the SDK. **Do not retry** the same payload.

### Case C: HTTP 403 Due to Missing RAM Permissions

**Symptom:** server returns 403 and describes the denied Action.

**Action:** inspect the role actually in use, its attached policies, resource scope, and conditions. Grant only the permissions needed for the required APIs; avoid solving this with broad administrative credentials.

### Case D: Throttled When Concurrently Listing Thousands of Resources

**Symptom:** API returns a throttling error code or HTTP 429 per product documentation.

**Action:** cap concurrent calling threads, use a queue/semaphore, cache read results where appropriate, and apply backoff with jitter. If the service publishes a QPS quota, pace calls accordingly. Do not trigger immediate retries across all workers, which worsens contention.

### Case E: Timeout When Creating an ECS Instance

**Symptom:** `TeaUnretryableException`/timeout; unknown whether the server created the instance.

**Action:** check whether an idempotency token can be used on that operation/API version; query the outcome via instance-describing or job-describing APIs; resend only after verifying it will not create duplicates. The actual resource state matters more than whether the client received the full response.

### Case F: HTTP 200 Yet Resource Is Not Ready

**Symptom:** management API call succeeded, but the resource is still being provisioned or transitioning states.

**Action:** use a status polling pattern with timeout and backoff, evaluating readiness criteria per service documentation. This is a **workflow state**, not an SDK transport failure.

## 10. Suggested Error Classification Layer Design in Java

You can standardize into the following application categories so services/controllers handle failures consistently:

~~~java
enum CloudFailureKind {
    LOCAL_CONFIGURATION,
    NETWORK_UNCERTAIN,
    AUTHENTICATION,
    AUTHORIZATION,
    INVALID_REQUEST,
    RESOURCE_STATE,
    THROTTLED,
    SERVICE_TEMPORARY,
    UNKNOWN_REMOTE
}
~~~

These categories are a **suggested internal model**, not an enum published by Alibaba Cloud. A practical classifier can prioritize:

1. **No HTTP response:** identify local/credential/transport causes; for timeouts, assign `NETWORK_UNCERTAIN`, especially for write operations.
2. **Service error code present:** match against a verified list of codes from the product—for example, specific codes indicating missing permissions, quota, busy resource, or throttling.
3. **HTTP status present but code unrecognized:** use 401/403/429/5xx as fallback signals, assigning `UNKNOWN_REMOTE` when information is insufficient; do not over-infer from message strings.
4. **HTTP 2xx present:** further classify the operation's business result and resource state if applicable.

Conceptual rule-mapping example:

| Signal | Suggested internal category | Application action |
|---|---|---|
| Cannot retrieve credentials from provider | `LOCAL_CONFIGURATION` | Fail fast, alert on deployment configuration |
| Timeout during resource creation, not yet reconciled | `NETWORK_UNCERTAIN` | Query state, block duplicate creation |
| HTTP 401 | `AUTHENTICATION` | Refresh auth via proper flow, verify signing setup |
| HTTP 403 or confirmed permission-denied code | `AUTHORIZATION` | Inspect RAM policies |
| HTTP 400 + invalid parameter code | `INVALID_REQUEST` | Return input/contract error to client |
| Resource busy or conflict code | `RESOURCE_STATE` | Wait for eligible state or report blocked operation |
| HTTP 429 or confirmed throttling code | `THROTTLED` | Backoff, reduce QPS |
| HTTP 503 or documented transient code | `SERVICE_TEMPORARY` | Bounded retry, monitor error rate |

**Note:** the classifier should not automatically "guess" using regexes matching any string containing `Invalid`, `Denied`, or `Quota`. Each product defines its own error codes; declare explicit mappings based on documentation and test them against corresponding mock responses.

## 11. Design Mistakes to Avoid

1. **Catching `Exception` and returning a generic HTTP 500 for every failure.** This hides data/permission errors and complicates operations. Log controlled context and map errors appropriately at the application layer.
2. **Retrying all 4xx errors.** Invalid parameters or missing permissions will not fix themselves on replay, wasting quota and creating noisy logs.
3. **Retrying write operations on timeout without reconciliation.** This can create duplicate resources or cause unintended state changes.
4. **Equating `Code` with HTTP status.** Service codes are specialized strings, typically not `400`/`403`.
5. **Assuming HTTP 200 means the resource is ready.** Cloud operations are often asynchronous.
6. **Logging entire requests/responses and credentials.** This risks leaking AccessKeys, tokens, personal data, and resource payloads.
7. **Branching with if/else solely on `Message`.** Messages can change; rely on documented error codes.
8. **Lumping OSS SDK, Classic SDK, SDK V2.0, and async SDK exceptions under the same exception assumptions.** Build adapters per specific library.

## 12. Hands-On Practice: Build a Small Error-Testing Suite

Set up a Java service calling `DescribeInstances` using least-privilege credentials and write tests with mock responses or adapter stubs. You do not need to intentionally trigger real failures on a production account.

| Test | Simulated data/scenario | Expected outcome |
|---|---|---|
| 1 | Credential provider finds no credentials | Classified as local configuration, no repeated calls |
| 2 | HTTP 400 + service code indicating invalid parameter | Classified as invalid request, retries = 0 |
| 3 | HTTP 403 + message indicating missing API permission | Classified as authorization, logs API and RegionId |
| 4 | HTTP 429 / throttling | Backoff, bounded attempts and QPS |
| 5 | Read timeout on `DescribeInstances` | Retries only within safe limits |
| 6 | Timeout when calling a resource-creation API | Reconciles and enforces idempotency before resending |
| 7 | HTTP 200 but resource is still `Creating` | Continues observing state, does not report completion yet |

**Acceptance criteria:** for each case, logs include `correlationId`, leak no secrets, assign a meaningful failure category, make the right retry decision, and prevent duplicate resource creation on connection loss. You can add metrics grouped by `product`, `operation`, `errorCode`, `httpStatus`, and retry count; keep `RequestId` in traces/logs for incident correlation.

## 13. References

- [Alibaba Cloud SDK — Exception handling for Java V2.0](https://www.alibabacloud.com/help/en/sdk/developer-reference/exception-handling): `TeaException`, `TeaUnretryableException`, and diagnostics with `RequestId`.
- [Alibaba Cloud OpenAPI Explorer — HTTP status codes](https://www.alibabacloud.com/help/en/openapi/developer-reference/http-status-codes): HTTP 2xx, 4xx, 5xx conventions and per-API dependencies.
- [Alibaba Cloud SDK — Retry mechanism for Java V2.0](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries): network error retries, `RuntimeOptions`, defaults, and attempt counts.
- [Alibaba Cloud SDK — Timeout mechanism for Java V2.0](https://www.alibabacloud.com/help/en/sdk/developer-reference/timeout-configuration): `connectTimeout`, `readTimeout`, and configuration precedence.
- [Alibaba Cloud SDK — Java SDK FAQ](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq): common credential, permission, endpoint, timeout, and dependency issues.
- [Alibaba Cloud ECS — Use SDK for Java](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-sdk-for-java): calling APIs with requests, `RuntimeOptions`, and exception handling.
- [Alibaba Cloud API Gateway — Error codes](https://www.alibabacloud.com/help/en/api-gateway/error-codes): illustrates the relationship between HTTP status and error codes; do not treat API Gateway's table as a universal catalog for all products.

**Operational takeaway:** classify accurately along **error origin → HTTP status (if present) → service code → business outcome**, then decide whether to fix input, adjust permissions, rate limit, retry, or reconcile resource state.
