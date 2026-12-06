# Guiding Callers to Handle New and Unrecognized Error Codes

An active API evolves over time. The server may add validation rules, return new business error codes, or use HTTP status codes that older client versions have never encountered. If the caller accepts only a fixed list of error codes, a minor server change can cause the program to crash, show misleading messages, or repeat operations with side effects.

In the **Designing Errors as Part of the Contract** chapter of the **INTEGRATION_API_FUNDAMENTALS** module, the goal is to design APIs as stable communication contracts between systems. This lesson focuses on **caller (client/consumer) adaptability** when encountering new or unrecognized error codes: interpreting HTTP status and business error codes, deciding when retries are allowed, handling unexpected payloads, and publishing compatibility policies.

## 1. Why Must Clients Prepare for Unknown Errors?

Suppose an application calls an API to confirm an order. Initially, the API returns:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Order cannot be confirmed",
  "status": 422,
  "code": "ORDER_ADDRESS_REQUIRED",
  "detail": "The order does not have a delivery address yet."
}
~~~

The client was programmed to recognize **ORDER_ADDRESS_REQUIRED** and prompt the user to enter an address. Later, the server adds a delivery-zone check:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Order cannot be confirmed",
  "status": 422,
  "code": "DELIVERY_REGION_UNSUPPORTED",
  "detail": "The delivery location is not yet supported."
}
~~~

**DELIVERY_REGION_UNSUPPORTED** is a new code. Older clients might not know how to provide specific guidance, yet they still know from **HTTP 422** that the request cannot be processed with the current data. The appropriate fallback behavior is to **stop the operation, show a safe message, and let the user edit or contact support**. An unknown code must never be treated as success, nor should the same data be resent automatically.

Clients should treat the set of application error codes as **extensible** over time, even when the server documents all known codes at release time. A new error code is only truly compatible with older clients when clients have proper fallback rules and the server preserves stable semantics across error layers.

## 2. Distinguishing Three Information Layers in an Error

An error response typically contains multiple layers serving different purposes:

| Layer | Examples | What Does the Caller Use It For? |
| --- | --- | --- |
| **HTTP status** | **409**, **422**, **429**, **503** | Determine the situation category and fallback behavior |
| **Problem type and application code** | **type** URI, **code: "DELIVERY_REGION_UNSUPPORTED"** | Apply specialized handling branches when the client knows the code |
| **Messages and diagnostic data** | **title**, **detail**, **invalid-params**, **request_id** | Display appropriately, log, and assist troubleshooting |

**HTTP status** is the primary protocol signal the client can use even when the body cannot be read. **Application error codes** add precision—for example, distinguishing "missing address" from "unsupported region" even when both fall under 422.

With **Problem Details** (RFC 9457, media type **application/problem+json**):

- **type** identifies the problem category. Clients can use this stable URI to recognize known problem types without needing to dereference the URL during request handling.
- **title** is a short human-readable description; **detail** explains the specific occurrence.
- **status** in the body mirrors the HTTP status associated with the problem and is advisory; **the actual HTTP status line remains the authoritative basis for HTTP handling** if the two disagree.
- **instance** identifies a specific occurrence of the problem; helpful for tracing.
- **code**, **request_id**, or **invalid-params** are only **extension fields** when the API chooses to publish them. RFC 9457 does not require servers to include a **code** field.

**Do not drive program logic from text wording in detail or title.** Those strings may be translated, reworded, or omitted. Clients must branch only on stably defined **code** or **type** values and apply fallback rules when encountering unknown values.

## 3. Decision Order When Receiving an Error Response

A resilient client should follow this sequence:

1. **Check whether an HTTP response was received.** Timeouts, DNS failures, or connection drops may have no HTTP status; these are transport errors requiring separate handling.
2. **Read the actual HTTP status.** Distinguish request errors, insufficient permissions, conflicts, overload, or server errors without needing to parse JSON to know the request was rejected.
3. **Check Content-Type and attempt to parse the body within safe limits.** Do not assume every error is valid JSON.
4. **Identify known application codes or problem types**, using them only when consistent with the HTTP status and contract.
5. **Apply fallback behavior based on HTTP status/status class** when the application code is new, missing, or unreadable.
6. **Decide whether to retry** based on HTTP status, operation safety, preconditions, idempotency policy, and retry limits.
7. **Record signals for operations** (HTTP status, error code if available, correlation ID) while protecting sensitive data.

Abbreviated decision flow:

~~~mermaid
flowchart TD
    A[Receive API call result] --> B{HTTP response present?}
    B -->|No| C[Network error or timeout: evaluate retry safety]
    B -->|Yes| D{Which HTTP status class?}
    D -->|2xx| E[Verify success contract]
    D -->|4xx| F[Identify application error code]
    D -->|5xx| G[Evaluate transient error and conditional retry]
    D -->|Other| H[Handle per HTTP semantics and client policy]
    F -->|Known| I[Specialized handling]
    F -->|Unknown or invalid body| J[Safe fallback by HTTP status]
    G --> K{Is repeating safe?}
    K -->|Yes| L[Bounded retry, backoff, and jitter]
    K -->|No or unknown| M[Check outcome, avoid blind resend]
~~~

**Fallback does not mean retry.** For most unknown 4xx errors, the right action is to stop, reload state, or ask the user to fix data. For certain 5xx errors, bounded retries may be appropriate if the operation permits safe retries.

## 4. Default Behavior by HTTP Status

### 4.1. Caller Handling Matrix

| HTTP Status | Typical Meaning | What Should the Client Do? | Auto-Retry? |
| --- | --- | --- | --- |
| **400 Bad Request** | Request structure/input violates contract | Inspect client-built request, surface error as needed | No, not with the same request |
| **401 Unauthorized** | Missing or invalid authentication credentials | Run authentication/token refresh flow if supported | Only controlled retry after re-authentication |
| **403 Forbidden** | Operation not permitted | Stop, report missing permission or request proper access | No, not by repeating |
| **404 Not Found** | Resource not found or not disclosed to caller | Verify ID, URI, and data state | No, not with the same request |
| **409 Conflict** | State or business rule conflict | Re-read resource, reconcile state, re-evaluate action | Not blindly |
| **412 Precondition Failed** | HTTP precondition such as **If-Match** failed | Fetch fresh representation/ETag, review update intent | Do not resend old condition |
| **422 Unprocessable Content** | Syntactically valid data failing processing rules | Show data errors, allow edits or request support | No, not with unchanged data |
| **429 Too Many Requests** | Rate limit exceeded | Respect **Retry-After** if present; reduce request pace | Conditionally, bounded with backoff |
| **500 Internal Server Error** | Server internal error | Report temporary failure, record correlation ID | Only if operation is safe to repeat |
| **502 / 503 / 504** | Gateway error, service unavailable, or gateway timeout | Throttle down, re-check state when needed | Only if operation is safe to repeat |

**408 Request Timeout** can also be retryable under certain conditions; the client must consider how far the request was processed and whether resending is safe. For **503 Service Unavailable**, a **Retry-After** header may indicate how long to wait; for **429**, this header is also commonly used.

The suggestions in this table are a **starting policy**, not a substitute for an API's specific contract. For example, with **409**, one endpoint may let the client fetch a new version and re-decide; another may require completing a prerequisite business workflow first.

### 4.2. What If Even the HTTP Status Code Is Unrecognized by the Client?

In addition to new application codes, a client may encounter an **HTTP status code it was not explicitly programmed for**. Per HTTP semantics, the client can use the **leading digit (hundreds place)** to understand the response class:

| Class | Fallback Interpretation |
| --- | --- |
| **1xx** | Informational response; HTTP stack handles per protocol |
| **2xx** | Success at the HTTP layer; still validate body schema/meaning |
| **3xx** | Redirection-related response; follow client redirect policy |
| **4xx** | Request or access condition error; do not treat as success and do not auto-retry identically |
| **5xx** | Server or intermediary failure; may consider safe retry |

RFC 9110 specifies that when encountering an **unrecognized** status code, a client must understand its class from the first digit, may treat it as equivalent to the **x00** code of that class, and **must not cache responses with unrecognized status codes**. This is an HTTP-level fallback; it does not mean every 4xx code has the exact same root cause as 400, or that every 5xx code can be retried.

In particular, APIs or proxies may emit non-standard codes. Clients should log the actual received value for diagnostics, keep fallback behavior conservative, and avoid dangerous automated workflows based on guesswork.

## 5. New Application Error Codes: "Recognize First, Fall Back Second"

Suppose a client already implements:

| HTTP | Recognized **code** | Specialized Action |
| --- | --- | --- |
| 422 | **ORDER_ADDRESS_REQUIRED** | Direct user to the address field |
| 409 | **ORDER_ALREADY_SHIPPED** | Reload order, disable cancellation |
| 429 | **RATE_LIMIT_EXCEEDED** | Lower request sending rate |

After the server adds **DELIVERY_REGION_UNSUPPORTED** under HTTP 422, older client versions lack a specialized branch. The client **must not throw simply because an enum does not match** and lose the ability to surface the error. Instead:

~~~text
HTTP 422 + ORDER_ADDRESS_REQUIRED       -> Guide user to add an address
HTTP 422 + DELIVERY_REGION_UNSUPPORTED  -> Unknown data error: allow edit/support
HTTP 422 + missing code                 -> Same fallback for data errors
HTTP 503 + new code                     -> Treat as temporary per HTTP 503, evaluate safe retry
~~~

**Application error codes should be treated as extensible identifier strings**, not a closed enum where clients can assume they know all future values.

Two practical rules:

1. **Specialized branches must also verify HTTP context.** If you receive **code: "ORDER_ADDRESS_REQUIRED"** with HTTP **503**, prioritize handling the protocol/server failure per 503 rather than opening the address form as if business validation succeeded.
2. **Default branches must represent behavior clearly.** For example, use **UNKNOWN_CLIENT_ERROR** or **UNKNOWN_SERVER_ERROR** in the client's internal model rather than coercing an unknown code into **ORDER_ADDRESS_REQUIRED** and giving wrong instructions.

Labels like **UNKNOWN_CLIENT_ERROR** and **UNKNOWN_SERVER_ERROR** are **client-side internal classifications**, not values servers are required to return.

### 5.1. Application Codes and Problem Type URIs

An API can use both standard **type** from Problem Details and an extension **code**. For example:

~~~json
{
  "type": "https://api.example.test/problems/order-validation",
  "title": "Order validation failed",
  "status": 422,
  "code": "DELIVERY_REGION_UNSUPPORTED",
  "detail": "The delivery location is not yet supported."
}
~~~

**type** can group order validation errors, while **code** distinguishes specific reasons. Some APIs use only **type** as the branching key without a **code**. Clients must follow the **specific contract**, never assuming an extension field always exists or has identical semantics across all APIs.

For Problem Details, **type** may be omitted; the default when absent is **about:blank**. When encountering a new type, the client still uses the HTTP status to pick safe handling while preserving the actual error type in diagnostic logs.

## 6. When Error Responses Do Not Match the Expected Structure

In practice, errors may originate from a reverse proxy, gateway, CDN, or security layer before reaching the application. Callers may receive:

- An HTML page under HTTP 502 instead of **application/problem+json**.
- An empty body under HTTP 503.
- Valid JSON missing **code**, **type**, or **detail**.
- Unexpected **Content-Type** or truncated body, making JSON unparseable.
- A **status** inside the body that disagrees with the actual HTTP status.
- An error code field with an unexpected type, such as **code** being an object instead of a string.

These cases must be handled as **errors that still carry an HTTP status but lack a reliable machine-readable payload**, without crashing the client inside error-handling code.

### 6.1. Gateway Response Example

~~~http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html

<html><body>Upstream unavailable</body></html>
~~~

The client does not need to parse HTML to understand the error. The outcome can be normalized internally as:

~~~json
{
  "category": "server_error",
  "http_status": 502,
  "application_code": null,
  "retry_policy": "only_if_safe",
  "message_key": "service_temporarily_unavailable"
}
~~~

This is an **internal client error model** for application display and control flow; it is not a response the API is required to produce.

### 6.2. Safe Parser Rules

A client's error parser should:

- Use the HTTP response **status** as the primary source for behavior classification. Never trust a **status: 200** field inside a 500 error body.
- Only read known fields **after type validation**; for unknown error codes, preserve the value as a diagnostic string without mapping it to another action.
- Tolerate missing optional fields. Generate a generic message when **detail** is absent.
- Bound the body size read/logged; abnormally large error payloads should not exhaust memory.
- Never render raw HTML, stack traces, internal data, or untrusted content directly as HTML to users.
- Distinguish **no HTTP response** from **HTTP response received with a corrupted body**.

If the network layer returns a response with a valid HTTP status, failing to parse the error body **does not erase the semantics of the HTTP status**.

## 7. TypeScript Client Error Classification Example

The following snippet focuses on **classification and fallback**, without executing retries automatically. An outer caller decides retries using an operation-appropriate policy.

~~~typescript
type FailureKind =
  | "need_auth"
  | "forbidden"
  | "not_found"
  | "invalid_input"
  | "state_conflict"
  | "stale_version"
  | "rate_limited"
  | "server_error"
  | "other_client_error"
  | "other_http_error";

type ApiFailure = {
  kind: FailureKind;
  httpStatus: number;
  appCode?: string;
  problemType?: string;
  requestId?: string;
  retryAfter?: string | null;
};

function stringField(
  value: Record<string, unknown> | null,
  name: string
): string | undefined {
  const field = value?.[name];
  return typeof field === "string" ? field : undefined;
}

async function classifyHttpFailure(response: Response): Promise<ApiFailure> {
  const status = response.status; // Trust HTTP status, not body.status
  const contentType = response.headers.get("content-type") ?? "";
  let problem: Record<string, unknown> | null = null;

  if (contentType.toLowerCase().includes("application/problem+json")) {
    try {
      // Production: enforce a body size limit before or while reading.
      const parsed: unknown = await response.json();
      if (parsed !== null && typeof parsed === "object" && !Array.isArray(parsed)) {
        problem = parsed as Record<string, unknown>;
      }
    } catch {
      // Body may be empty, truncated, or invalid JSON.
    }
  }

  const appCode = stringField(problem, "code");
  const problemType = stringField(problem, "type");
  const requestId =
    response.headers.get("x-request-id") ??
    stringField(problem, "request_id");

  // Recognized application code routes to a specialized branch
  // only when the HTTP status matches the contract.
  let kind: FailureKind;
  if (status === 422 && appCode === "ORDER_ADDRESS_REQUIRED") {
    kind = "invalid_input";
  } else if (status === 409 && appCode === "ORDER_ALREADY_SHIPPED") {
    kind = "state_conflict";
  } else {
    // Fallback by HTTP status, including when appCode is a new value.
    if (status === 401) kind = "need_auth";
    else if (status === 403) kind = "forbidden";
    else if (status === 404) kind = "not_found";
    else if (status === 409) kind = "state_conflict";
    else if (status === 412) kind = "stale_version";
    else if (status === 422 || status === 400) kind = "invalid_input";
    else if (status === 429) kind = "rate_limited";
    else if (status >= 500 && status < 600) kind = "server_error";
    else if (status >= 400 && status < 500) kind = "other_client_error";
    else kind = "other_http_error";
  }

  return {
    kind,
    httpStatus: status,
    appCode,
    problemType,
    requestId,
    retryAfter: response.headers.get("retry-after")
  };
}
~~~

When the application handles **kind**, it can show tailored messages or guidance. For instance, **state_conflict** can prompt reloading the order, whereas **invalid_input** with an unknown code shows a generic message instead of guessing which field needs fixing.

**Example limitations:** **response.json()** may buffer the entire body in memory. In production, enforce a receive-size cap in the HTTP client via streaming or a bounded reader before parsing. The snippet also assumes the HTTP client handles redirects per its policy. **Timeouts/network drops** do not produce a **Response** object, so they must be handled in the exception branch of the API call.

Never try to "fix" a malformed body by guessing fields from HTML or searching substrings in **detail**; that is brittle and hard to maintain.

## 8. Retrying on Unknown Errors: Safety First, Retry Second

A new 5xx error might be a transient disruption, yet **not every request is safe to repeat**.

For example, the client sends:

~~~http
POST /v1/payments HTTP/1.1
Content-Type: application/json

{"order_id": "ord_901", "amount": 250000, "currency": "VND"}
~~~

The connection times out after the server may have already created the transaction. If the client immediately resends an equivalent payment request, there is a risk of creating a second transaction. In that case, the client must **query transaction status**, correlate request IDs, or use a contract **idempotency key** before repeating.

### 8.1. Identifying Operation Types

| Operation | Retry on Network Error / 5xx | Conditions |
| --- | --- | --- |
| Read-only **GET** | Usually possible | Apply timeouts, backoff, attempt caps, and server protection |
| Idempotent **PUT/DELETE** | Can be considered | Server follows contract, concurrency controls, and side-effect rules |
| **PATCH** | Not safe by default | Need to know if patch is idempotent, uses preconditions, or deduplication |
| Resource/transaction-creating **POST** | Not safe by default | Requires idempotency key, business key, or reliable result-lookup mechanism |
| Actions with external effects | Very cautious | Needs deduplication policy and real state verification |

HTTP-level idempotency describes **the intended server effect of multiple identical requests**; an operation can be state-idempotent while still writing logs/audit records, and an improperly implemented API can still trigger unintended side effects. Clients must rely on the contract and actual duplicate protection.

### 8.2. Retry-After, Backoff, Jitter, and Retry Limits

Example server overload:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/temporary-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "INVENTORY_SYNC_DELAYED"
}
~~~

Even if the client does not recognize **INVENTORY_SYNC_DELAYED**, it still handles **503** and reads **Retry-After: 30** as a suggestion to wait **30 seconds**. The **Retry-After** header can also carry an **HTTP-date**, not only seconds. Retrying must still:

1. Verify the operation is safe to resend.
2. Honor valid **Retry-After** values if compatible with client policy, while capping maximum wait time.
3. Use **exponential backoff** with **jitter** when no explicit guidance is given, preventing thundering herds.
4. Limit retry attempts, total elapsed time, and support cancellation; never loop indefinitely.
5. Respect **rate limits** and circuit breakers if used.
6. Avoid resending if the outcome of a side-effecting operation cannot be determined.

**Never auto-retry all 5xx errors**: errors may be permanent due to configuration, payload, or downstream dependencies, and retries can amplify outages. Error telemetry helps tune policies based on observation.

## 9. User Messages and System Logs

When a new error code appears, two audiences need different information.

**End users** need actionable high-level feedback:

- Unknown 4xx input errors: "Unable to process the submitted data. Please review your input or contact support."
- 409 or 412 conflict errors: "The data has changed. Please reload before continuing."
- 429 overload errors: "Too many requests. Please try again later."
- 5xx server errors: "The service is temporarily unavailable. Please try again later."

**Operations and support** need sufficient traces to diagnose without leaking secrets:

~~~json
{
  "service": "orders-api",
  "operation": "confirm_order",
  "http_status": 422,
  "application_code": "DELIVERY_REGION_UNSUPPORTED",
  "problem_type": "https://api.example.test/problems/invalid-order",
  "request_id": "req_73",
  "fallback_kind": "invalid_input"
}
~~~

Never log access tokens, passwords, sensitive payloads, payment card data, or full error bodies indiscriminately. If **request_id** is used, the client can include it in support tickets for log correlation. Never trust an arbitrary externally supplied **request_id** without proper validation controls.

Logging unknown errors reveals when the server expanded its contract or when a proxy returned an unexpected response. At high request volumes, emit metrics keyed by **error kind, HTTP status, operation** with cardinality controls; avoid using full messages or random IDs as metric labels.

## 10. What Should API Providers Publish So Clients Handle New Errors?

A solid error contract anticipates that error codes will grow over time. Providers should document:

| Element | What Must Be Published |
| --- | --- |
| **HTTP status** | Applicable scenarios, constraints, and meaning of each code |
| **Problem type or application code** | Stable identifier strings, scope, meaning, and distinctions between categories |
| **Body schema** | Required/optional fields, data types, and possibility of new fields appearing |
| **Recovery guidance** | Whether to fix the request, reload the resource, re-authenticate, or retry |
| **Retry policy** | Retry-After, backoff, limits, idempotency keys, timeout handling |
| **Displayable fields** | Human-readable strings, localization support, and data safety |
| **Compatibility** | Rules for adding codes, changing HTTP statuses, changing semantics, or deprecating old codes |
| **Examples** | Known errors, hypothetical new codes, and fallback when body does not match schema |

**Adding a new error code is not inherently a breaking change**, provided it remains within documented HTTP semantics and error structure and clients are instructed on handling unknown codes. However, changing an error previously returned as **409** to **200**, or introducing a new code while fundamentally changing recovery behavior, can be a breaking contract change even if the code name is valid.

Providers should also avoid returning **HTTP 200 OK** with **"success": false** or **"error_code"** in the body to represent normal request failures. That undermines the ability of clients, gateways, SDKs, and observability systems to rely on standard HTTP statuses; if an API has multi-item partial success results, it must publish a clear dedicated result structure.

### 10.1. SDK Design and Generated Client Code

If an SDK generates exception classes per application code, it must include a base **ApiError** or **UnknownApiError** carrying the HTTP status, string application code, and request ID. Never generate closed enums that fail deserialization on any new value.

When pattern matching against known enums, require a **default branch** for unknown values. When an error type is unrecognized, the SDK must still expose the **response status** and safe diagnostic metadata instead of discarding the error context.

### 10.2. Testing Resilience to New Error Codes

Do not test only currently documented error codes. Contract tests or consumer tests should proactively simulate the following responses:

| Test Case | Expected Result |
| --- | --- |
| **422** with unknown **code** | No crash; show fallback data error |
| **409** with unknown **type** | Recognize conflict; do not auto-resend action |
| **503** with new application code and **Retry-After** | Apply temporary error policy and retry only if safe |
| **502** with HTML from proxy | Do not attempt JSON parse; classify as server error |
| **500** with empty body | Able to display default message |
| **application/problem+json** missing **code** | Still classify by HTTP status |
| **code** is an object or number | No crash; ignore wrong-typed value |
| Body **status** differs from HTTP status | HTTP status governs classification |
| Unrecognized HTTP code in **4xx** class | Apply client error fallback; do not cache unrecognized response |
| Timeout after payment **POST** | Do not auto-create duplicate payment; use query/idempotency mechanism |

A good test also asserts **no unintended side effects**: no duplicate payments, no duplicate orders, no repeated emails from retries, and no sensitive data logged when unknown errors occur.

## 11. Applied Scenario

A shipping integration client previously recognized two error codes from the orders API: **ORDER_ADDRESS_REQUIRED** (HTTP 422) and **ORDER_ALREADY_SHIPPED** (HTTP 409). After the server launches new features, the client sequentially receives:

1. **422** with **code: "DELIVERY_REGION_UNSUPPORTED"**, with valid Problem Details.
2. **503** with **code: "INVENTORY_SYNC_DELAYED"** and **Retry-After: 30**.
3. **502** returning HTML from the gateway instead of JSON.
4. Timeout after sending **POST /v1/payments**, with no HTTP response received.
5. A new **4xx** HTTP status code not specifically handled by the client library.

Propose the behavior for each case: which signal does the client use to classify, what message can it display, when must it stop and request support, when can it retry, and what minimum information must it log? Specifically for the fourth case, explain why **no response does not mean no payment was created**.

**Suggested answers:** Case 1 keeps the **422** data-error fallback; Case 2 applies **503** temporary-error policy and retries only if safe; Case 3 uses status **502** without depending on the body; Case 4 verifies transaction outcome and idempotency mechanisms before resending; Case 5 falls back to the **4xx** class without assuming it is repeatable. All five scenarios must allow the client to keep operating within controlled boundaries and record the actual error code for analysis.

**Key takeaway:** Clients do not need to know every future error code in advance, but they must know **how to act safely when an error is unknown**. HTTP status provides general handling guidance; application codes and Problem Details add specialized handling when recognized. Clear fallbacks, fault-tolerant parsers, conditional retries, and compatibility contracts keep integration systems reliable as APIs evolve.
