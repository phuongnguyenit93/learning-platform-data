# Providing Error Troubleshooting Context Without Leaking Internal Information

## 1. Why Must an API Error Be Both Helpful and Secure?

A partner system sends an order creation request:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: Bearer <token>
Idempotency-Key: partner-a-order-42

{
  "externalOrderId": "P-42",
  "customerId": "cus_8",
  "quantity": 0
}
~~~

Suppose the system rejects it because **quantity** must be greater than or equal to 1. Two styles of responses are both bad.

**Too little information:**

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{"error":"Something went wrong"}
~~~

The caller cannot tell whether JSON was malformed, access was denied, or which value needs fixing. They might retry the exact same request dozens of times and add pointless load.

**Too much information:**

~~~text
500 Internal Server Error
OrderService.java:214
SQL: SELECT * FROM customer_private WHERE tenant_id = 'tenant-b'
jdbc:postgresql://db-prod-internal:5432/orders
Database user: orders_admin
JWT claims: [...]
Exception: org.example.InternalValidationException
~~~

This style of response can reveal **hostnames, database schemas, other tenant identifiers, source code paths, authentication material, and implementation details**. It neither helps the client fix `quantity` nor avoids security risk.

A better response:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-Id: req_8f42
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/validation",
  "title": "Invalid input data",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "requestId": "req_8f42",
  "errors": [
    {
      "path": "/quantity",
      "code": "MIN_VALUE",
      "message": "quantity must be greater than or equal to 1."
    }
  ]
}
~~~

Here, the client learns **the error category**, **the field to fix**, **the violated rule**, and **an incident lookup ID**. The response never needs to reveal which controller handled it, which database table was queried, or private data of other entities.

In the **INTEGRATION_API_FUNDAMENTALS** module, APIs are designed as **communication contracts between systems**, spanning request-response, HTTP, and data models through errors, versioning, security, reliability, and performance. This lesson belongs to the **Designing Errors as Part of the Contract** chapter and centers on one key decision:

> **Publish enough context so callers know how to act; keep sensitive diagnostic data inside protected operational boundaries.**

**After this lesson**, learners can determine which error information should be returned to clients, use HTTP statuses and stable error codes, design Problem Details, scope error details by authorization, correlate responses with internal logs, prevent leaks via gateways/stack traces, and test both security and compatibility of error contracts.

## 2. Two Audiences, Two Different Information Needs

When an error occurs, two parties typically need information:

1. **Caller/SDK/application user:** needs to decide whether to **fix the request, re-authenticate, wait, safely retry, look up the result, or contact support**.
2. **Operations/backend team:** needs to investigate **the failing component, root cause, stack trace, dependencies, request path, DB queries, traces, timing, and observability data** within a permission-controlled environment.

These two needs should not be served with the exact same response payload.

| Content | Public Error Response | Controlled Internal Log/Trace |
| --- | --- | --- |
| HTTP status | Yes | Yes |
| Stable error code | Yes | Yes |
| Contract-level remediation guidance | Yes, if safe | Yes |
| Path to faulty input field | Yes when caller is authorized and field is non-sensitive | Yes, per policy |
| Correlation/request ID | Yes | Yes |
| Stack trace/exception class | **No** | Possibly, with proper access control and retention |
| SQL query, DB table, internal hostname | **No** | Only if genuinely needed, with sensitive data minimized |
| API key, token, session cookie, password | **No** | **Never log raw** |
| Another tenant's/user's data | **No** | Only authorized personnel, on a least-privilege basis |
| Downstream raw response/body | Typically **no** | Can store safe metadata; do not log full bodies by default |

**Design principle:** Treat error responses as a **versioned public interface**, while internal logs are a **separate diagnostic channel** governed by different security policies and access controls.

### 2.1. Helpful Context Does Not Mean Exposing Implementation Causes

Clients need to know **"this order key was already used for a different intent,"** not **the name of the PostgreSQL unique index**. Clients need to know **"service temporarily unavailable, you may look up operation status,"** not the cluster hostname and internal HTTP client exception snippet.

### 2.2. Safe Information Also Depends on Who Is Calling

An authenticated user permitted to edit an order can view an error saying **the `quantity` field is invalid**. Someone without access to the order should not necessarily learn whether the order exists, what state it is in, or how much stock is available.

Accordingly, deciding **which error details may appear** must be based on **authentication context, resource scope, operation type, and data disclosure policy**, not solely exception severity.

## 3. From Technical Exceptions to Actionable Contracts

A good error contract answers five questions:

1. **What happened at the public level?** HTTP status and error type.
2. **Which request was affected?** Disclosable request/operation identifier.
3. **What should the caller do?** Fix fields, obtain permissions, re-read resource, slow down, retry with controls, or reconcile.
4. **Is retrying safe?** Distinguish definite input errors from uncertain outcomes after timeouts.
5. **If self-recovery fails, how do we look it up?** Support reference ID and documentation guidance.

Example decision table:

| Scenario | Context Worth Publishing | Reasonable Action |
| --- | --- | --- |
| Malformed JSON syntax | 400 + **MALFORMED_JSON**, short description | Fix syntax |
| Unsupported Content-Type | 415 + **UNSUPPORTED_MEDIA_TYPE**, supported formats if safe | Change serializer/header |
| `quantity` out of range | 422/400 + **VALIDATION_FAILED**, path + constraint | Fix value |
| Duplicate `externalOrderId` within same tenant | 409 + appropriate conflict code | Reconcile existing order |
| Stale `If-Match` | 412 + **PRECONDITION_FAILED** | Re-read ETag before updating |
| Insufficient permission | 403 or 404 per policy | Use proper account/permissions, do not probe resources |
| Quota exceeded | 429; optionally `Retry-After` | Reduce request frequency |
| Server temporarily overloaded | 503 + safe generic error code | Bounded retry if operation is safe |
| Downstream timeout after write command | Transient error or pending/unknown status per contract | Look up operation, do not create new intent |
| Unexpected internal error | 500 + **INTERNAL_ERROR** + `requestId` | Send reference ID to support |

**Note:** These are generally sound design choices, not a mandatory status table for all APIs. An API may use 400 instead of 422 for validation if published consistently. Never claim all 500/503/504 errors are safe to retry for a non-idempotent POST.

## 4. Classify Errors by Boundary, Not Exception Name

A system can throw exceptions in many places:

~~~mermaid
flowchart TD
    C["Caller"] --> G["Gateway / authentication / quota"]
    G --> P["Parse HTTP / JSON"]
    P --> V["Schema validation"]
    V --> D["Domain logic and resource authorization"]
    D --> DB["Database / transaction"]
    D --> X["Downstream service"]
    DB --> M["Public error mapper"]
    X --> M
    V --> M
    P --> M
    G --> M
    M --> R["HTTP status + problem type/code + requestId"]
    M --> L["Access-controlled internal logs/traces"]
~~~

Exception names like **DatabaseTimeoutException**, **SQLException**, or **NullPointerException** are implementation details; **never turn them directly into public error codes**. The same technical error can carry different contract meanings depending on context:

- A DB unique violation on **externalOrderId** can map to **409 Conflict** when it is a known business conflict.
- An exhausted DB connection pool can result in **503** or **500** depending on context, never translated to 409.
- A downstream returning **INSUFFICIENT_STOCK** is a definite business outcome once authenticated and trusted.
- A downstream timeout during a write leaves the outcome **unknown**, and must never be rewritten as "stock not reserved."

### 4.1. Never Use Raw Exception Messages as `detail`

Unsafe pattern:

~~~javascript
// Illustrative code — DO NOT USE.
catch (error) {
  return jsonResponse(500, {
    error: error.message,
    stack: error.stack
  });
}
~~~

**error.message** can contain queries, internal paths, user info, or downstream headers. **error.stack** can reveal class names, libraries, file paths, deployment versions, and infrastructure topology.

A safer design maps **classified error types** to **permitted public codes and messages**, writing technical details into a secure internal channel.

### 4.2. Unknown Errors Must Fall Back Safely

Do not try to derive a unique title from every exception class. When no explicit mapping exists, return **500 Internal Server Error** with a stable generic code like **INTERNAL_ERROR** and provide `requestId` for support. Never emit codes like **NULL_POINTER_EXCEPTION** or messages like "connection to db-primary-02 refused" just to give clients "more detail."

## 5. Problem Details per RFC 9457

**RFC 9457 — Problem Details for HTTP APIs** provides a structured format to describe errors in HTTP responses, typically using media type **application/problem+json**.

An example:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation",
  "title": "Invalid input data",
  "status": 422,
  "detail": "One or more fields do not satisfy validation rules.",
  "instance": "/problem-occurrences/req_8f42",
  "code": "VALIDATION_FAILED",
  "requestId": "req_8f42",
  "errors": [
    {
      "path": "/quantity",
      "code": "MIN_VALUE",
      "message": "Value must be greater than or equal to 1."
    }
  ]
}
~~~

### 5.1. Standard Members and Meaning

| Member | Role | Precaution When Publishing |
| --- | --- | --- |
| **type** | URI reference identifying the problem category; defaults to **about:blank** if omitted | Do not point URIs to internal hosts; type should have stable semantics |
| **title** | Short, human-readable summary of **the problem type** | Do not embed per-occurrence sensitive info in title |
| **status** | Advisory HTTP status code of the problem in the body | Ensure consistency with actual HTTP status; clients should prioritize response status |
| **detail** | Specific explanation for **this error occurrence**, aimed at humans | Never inject stack traces, PII, SQL, hostnames, or raw downstream messages |
| **instance** | URI reference identifying **one problem occurrence** | Never include internal log URLs, tokens, or sensitive user IDs |

RFC 9457 allows **extension members** to add domain-relevant data. Above, **code**, **requestId**, and **errors** are extensions **defined by the API contract**, not universal standard mandates.

When using **type: about:blank**, the problem type follows HTTP status semantics; you do not need to mint a separate doc URI for every trivial case. When defining custom types, keep **URIs stable** and explain meaning and handling in accessible documentation.

### 5.2. Do Not Turn `type`/`instance` URLs into Leak Shortcuts

Avoid:

~~~text
type: http://internal-errors.service.cluster.local/java/NullPointerException
instance: /home/production/app/src/OrderController.java:227
~~~

Instead use a **public problem type** or **about:blank**, omitting **instance** if unnecessary. If **instance** supports lookup, it does not bypass log permissions. Any incident detail endpoint, if offered, must still enforce authentication and authorization.

### 5.3. Human-Readable Is Not Machine-Readable

Clients should never write:

~~~javascript
if (problem.detail.includes("insufficient stock")) {
  // auto-retry...
}
~~~

The wording of **detail** can change when edited or translated. Application logic must rely on **HTTP status + published type/code semantics**, plus stable supplemental fields like **retryAfter** or **operationId** when needed.

### 5.4. Problem Details Does Not Automatically Enforce Security

A Problem Details-compliant body can still leak data if **detail** contains SQL or **errors[].rejectedValue** echoes a password. **The standard defines structure; controlling what gets disclosed remains the API's security responsibility.**

## 6. Designing a Stable Public Error Code Set

An error code set needs clear recognizability and stable semantics so clients can act reliably.

| Example Error Code | Typical Status | Public Meaning |
| --- | --- | --- |
| **MALFORMED_JSON** | 400 | Unable to parse JSON syntax |
| **UNSUPPORTED_MEDIA_TYPE** | 415 | Request content is not a supported format |
| **VALIDATION_FAILED** | 422 or 400 | One or more input fields are invalid |
| **RESOURCE_NOT_FOUND** | 404 | No resource available to the caller per contract |
| **ACCESS_DENIED** | 403 | Caller is not permitted to perform the operation |
| **EXTERNAL_ORDER_ID_CONFLICT** | 409 | External ID is already bound to another intent/resource |
| **PRECONDITION_FAILED** | 412 | HTTP validator/precondition was not met |
| **RATE_LIMIT_EXCEEDED** | 429 | Rate/cost access limit exceeded |
| **SERVICE_UNAVAILABLE** | 503 | Service is temporarily unable to accept/serve |
| **INTERNAL_ERROR** | 500 | Internal error without exposing implementation cause |

### 6.1. Keep Implementation Technologies Out of Public Codes

**ORDER_ALREADY_EXISTS** is far better than **POSTGRES_UNIQUE_VIOLATION_23505** for duplicate orders. If you migrate from PostgreSQL to another datastore, business semantics stay intact and clients need zero changes.

### 6.2. Do Not Create a Separate Code for Every Line of Code

If thousands of public codes exist without distinct client actions, integration becomes unmaintainable. Create **distinct type/code values only when they convey different semantics or require different actions**. Conversely, collapsing everything into **BAD_REQUEST** strips away actionable handling.

A practical convention:

- **Stable category**: VALIDATION_FAILED, CONFLICT, RATE_LIMIT_EXCEEDED...
- **Structured reason**: `errors[].code`, `path`, or `subtype` if needed.
- **Message**: friendly, localizable, and free of internal details.

### 6.3. HTTP Status Does Not Replace Business Codes

**409 Conflict** can arise on the exact same operation due to **duplicate externalOrderId**, **order state forbidding edits**, or **reservation already consumed**. Clients need **distinct stable error codes** when recovery differs across those scenarios.

Likewise, **500** should not be fragmented into dozens of public codes tied to SQL/stack traces; detailed diagnostics belong in controlled internal logs.

## 7. Validation Errors: Show How to Fix Without Echoing Sensitive Data

A useful validation response can indicate **field**, **rule**, and sometimes **bounds**:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation",
  "title": "Invalid data",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "path": "/items/0/quantity",
      "code": "MIN_VALUE",
      "message": "quantity must be greater than or equal to 1."
    },
    {
      "path": "/externalOrderId",
      "code": "REQUIRED",
      "message": "externalOrderId is a required field."
    }
  ]
}
~~~

**errors[].path** in this example uses JSON Pointer-like syntax targeting members **inside the request body**, distinct from endpoint URLs. Property names **errors**, **path**, and **code** are **conventions of the example API**, not mandatory RFC 9457 fields.

### 7.1. Only Include `rejectedValue` After Evaluating Safety

Risky structure:

~~~json
{
  "errors": [
    {
      "path": "/password",
      "rejectedValue": "SuperSecretPassword",
      "message": "Password is too weak"
    }
  ]
}
~~~

**Never echo passwords/tokens/PII** in errors. A safer response:

~~~json
{
  "errors": [
    {
      "path": "/password",
      "code": "PASSWORD_POLICY_NOT_MET",
      "message": "Value does not satisfy the published policy."
    }
  ]
}
~~~

Even seemingly benign values like **email**, **phoneNumber**, **externalOrderId**, or **sku** can constitute personal or proprietary business data depending on context. By default, **there is no need to echo invalid input values** in error responses; the client already possesses what it sent.

### 7.2. Do Not Let Field Paths Expose Secret Schemas

An error referencing **/internalRiskScore** or **/tenantOther/paymentAccount** can be inappropriate if callers should not know those fields exist. Only list fields **belonging to the public schema that the caller is authorized to access**.

### 7.3. Cap Returned Error Counts

For a body with thousands of items, returning **tens of thousands of errors** wastes resources and increases disclosure risks. Publish a clear policy:

- Return at most **N errors** in a stable order.
- Include an extension field **truncated: true** when the list is capped.
- Omit actual rejected data values.
- Enforce byte limits on error responses and validation runtime.

Example:

~~~json
{
  "type": "https://api.example.test/problems/validation",
  "title": "Invalid data",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "truncated": true,
  "errors": [
    {"path": "/items/0/quantity", "code": "MIN_VALUE"}
  ]
}
~~~

**truncated** is a contract extension. The number N depends on load, UX, and product constraints; there is no single universal limit.

## 8. Authentication and Authorization Errors: Never Turn Responses into Data-Probing Oracles

### 8.1. 401, 403, and 404 Say Different Things

| Scenario | Typically Appropriate Code | What Is Disclosed |
| --- | --- | --- |
| Missing/invalid authentication credentials | **401 Unauthorized** | Valid authentication required; may include challenge |
| Caller authenticated but unauthorized | **403 Forbidden** | Current permissions are insufficient, without explaining hidden data |
| Resource does not exist or existence is intentionally hidden from unauthorized caller | **404 Not Found** | No resource representation can be provided per policy |

Under HTTP semantics, servers may use **404** to conceal the existence of resources a caller lacks permission to know about. This is a **policy choice**, not a rule that every 403 must become 404.

### 8.2. Do Not Leak "Valid ID, Wrong Tenant"

Suppose user A requests:

~~~http
GET /v1/orders/ord_private_b HTTP/1.1
Authorization: Bearer <user-a-token>
~~~

Risky message:

~~~json
{
  "code": "ORDER_BELONGS_TO_ANOTHER_TENANT",
  "ownerTenant": "tenant-b",
  "ownerEmail": "owner-b@example.test"
}
~~~

This confirms the ID exists, reveals who owns it, and invites further probing. An existence-hiding contract can respond:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "code": "RESOURCE_NOT_FOUND",
  "requestId": "req_73ac"
}
~~~

**Do not distinguish nonexistent resources from hidden resources** in public payloads when policy requires concealment. Backends can still log the internal event category for unauthorized access investigation under logging rules.

### 8.3. Not Just Content; Other Differences Can Leak Too

Returning the same JSON body is insufficient if the system:

- Returns 404 for nonexistent IDs vs. 403 for IDs belonging to another tenant.
- Exhibits markedly different response times exploitable via timing probes.
- Emits **Content-Length**, **ETag**, **Location**, or headers hinting at existence on only one branch.
- Returns different error codes or messages for registered vs. unregistered emails on an API requiring enumeration resistance.
- Responds with differing captcha/quota/validation behaviors exploitable to enumerate users.

Eliminating every timing signal in distributed systems is impossible, yet you must **assess enumeration risks**, normalize observable behavior where sensible, and enforce rate limiting and monitoring.

### 8.4. 401 and `WWW-Authenticate`

For endpoints using HTTP authentication, **401** pairs with an authentication challenge, typically via **WWW-Authenticate**. Example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "code": "AUTHENTICATION_REQUIRED"
}
~~~

Challenge metadata tells clients which authentication scheme to use, not **raw tokens, signing key secrets, database users, or full auth configurations**.

### 8.5. Evaluation Order Can Affect Disclosure

If an API returns detailed field validation errors for a resource to an unauthenticated caller, it can leak resource schema or existence. Standardize the rule **authenticate/authorize before exposing resource-dependent details**, while gateways may still enforce body size, syntax, and traffic protections up front.

No single execution order fits every endpoint, yet **public detail level must respect caller permissions**.

## 9. 5xx Errors: Publish Recoverability, Not Stack Traces

An internal error can originate from the DB, network, code, internal quotas, or config. Public responses must be **stable and minimal on sensitive details**.

Example:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
X-Request-Id: req_bd77
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Internal Server Error",
  "status": 500,
  "code": "INTERNAL_ERROR",
  "requestId": "req_bd77",
  "detail": "Unable to complete the request. Please use the reference ID when contacting support."
}
~~~

The client can record **req_bd77** for support lookup, and should never see:

- Exception classes and stack frames.
- SQL statements, schemas, table names, or vendor driver error codes.
- Internal service URLs, private IPs, pod/container names, or cluster topology.
- Bucket names/filesystem paths and secret environment variables.
- Full request bodies or access tokens.
- Security settings, signing keys, or connection usernames/passwords.
- Unvetted raw error messages from external providers.

### 9.1. Not All 5xx Errors Are Equally Retryable

| Signal | HTTP-Layer Meaning | Safe Conclusion |
| --- | --- | --- |
| **500** | Internal server error | Insufficient evidence whether commit occurred |
| **502** | Gateway received invalid upstream response | Does not prove upstream never processed it |
| **503** | Service temporarily unavailable | Can retry with controls if operation is safe |
| **504** | Gateway timed out waiting for upstream | Upstream may have committed before or after timeout |

For order-creation/payment POSTs, **500/502/503/504 or dropped responses do not prove the operation did not happen**. The public error contract can guide clients to **look up by operationId/business key or retry with the same Idempotency-Key** when supported.

### 9.2. Do Not Name Internal Dependencies Unnecessarily

Unsafe:

~~~json
{
  "status": 503,
  "detail": "Redis cache redis-master.prod.svc.cluster.local:6379 is down"
}
~~~

Better:

~~~json
{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "code": "SERVICE_TEMPORARILY_UNAVAILABLE",
  "requestId": "req_a102"
}
~~~

If callers need to distinguish **wait intervals** or **operation lookup paths**, provide contract-level signals, not real internal component names.

## 10. Downstream Errors: Preserve Semantics Without Forwarding Raw Responses

Suppose Order API calls Inventory Service. Inventory returns an error body:

~~~text
HTTP/1.1 500 Internal Server Error
X-Internal-Service: inventory-pod-7
X-Debug-Query: SELECT ... FROM stock_for_tenant_b
{"exception":"InventoryDaoException","stack":"..."}
~~~

**Never forward this raw error body or headers to callers** just because "passing along the root cause seems helpful." It can leak internals or another dependent system's details.

### 10.1. Distinguish Trusted Business Errors from Technical Failures

- If Inventory returns a verified business outcome like **INSUFFICIENT_STOCK**, Order API can map it to an appropriate public error, such as **409**, if that condition is confirmed and authorized for disclosure.
- If Inventory returns 503 or times out, Order API can express **temporarily unable to confirm**, never rewriting it as "insufficient stock."
- If Inventory returns 200 with a schema-invalid body, Order API must treat it as an **unexpected downstream/integration failure**, neither copying the raw body nor trusting corrupt data.
- If a downstream error includes unexpected fields outside an allowlist, the mapping layer must strip them from the public response.

### 10.2. Mapping Errors Across Layers

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway
    participant O as Order API
    participant I as Inventory
    C->>G: POST /orders
    G->>O: Authenticated request
    O->>I: Reserve(SKU-42)
    I-->>O: Result/error with internal metadata
    O->>O: Classify per contract and permissions
    O->>O: Log internally with trace/operation ID
    O-->>G: Safe public problem response
    G-->>C: Preserve appropriate status, code, request ID
~~~

Gateways can emit 502/503/504 before the backend API ever has a chance to return Problem Details. Thus, the error contract must ensure **clients safely handle both standardized errors and intermediary-generated errors**.

### 10.3. Do Not Assign the Same Public Code to Every Dependency Failure

Check whether the distinction matters for client action. For example, **PAYMENT_DECLINED** (a confirmed business outcome) differs from **PAYMENT_RESULT_UNKNOWN** (timeout after sending a payment command). If the client retries an unknown payment as a brand-new payment, double billing can occur.

Still, there is no need to expose processor or acquirer names. Publish **PAYMENT_PENDING_RECONCILIATION** and a lookup operation ID while keeping provider details in internal logs.

## 11. Correlation IDs: Bridging Public Responses and Internal Investigations

An error response should include **a reference ID sufficient for lookup**, without exposing implementation details.

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
X-Request-Id: req_8f42

{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "code": "SERVICE_TEMPORARILY_UNAVAILABLE",
  "requestId": "req_8f42"
}
~~~

Internal logs might contain:

~~~json
{
  "timestamp": "2026-11-27T09:12:00Z",
  "service": "order-api",
  "event": "downstream_timeout",
  "requestId": "req_8f42",
  "traceId": "b7e91f52d6a44c32b4a0cb3d57e096ad",
  "operationId": "op_42",
  "downstreamKind": "inventory",
  "durationMs": 1800,
  "outcome": "unknown"
}
~~~

Operations finds **requestId**, then pivots to the matching trace or operation. Clients **must not automatically gain access to full logs** simply by possessing the reference ID.

### 11.1. Distinguishing Identifier Types

| Identifier | Purpose | Characteristics |
| --- | --- | --- |
| **requestId** | Distinguishes each HTTP attempt | Changes across retries |
| **traceId** | Links spans in distributed traces | Not a credential; carries no authentication proof |
| **correlationId** | Associates a multi-call business flow | Application convention; can span multiple traces |
| **operationId** | Looks up status and result of a business command | Should stay stable across retries of the same intent |
| **Idempotency-Key** | Identifies the same intent to prevent duplicate processing | Scope, TTL, and concurrency governed by contract |
| **business key** | Partner order ID, account, or transaction reference | Has its own uniqueness scope and access controls |

Never substitute a **new retry's requestId** for an **existing Idempotency-Key**. And never treat requestId/traceId as secrets granting access to someone else's data.

### 11.2. Public IDs Must Be Controlled

- Generate requestId at the gateway or backend per policy; avoid relying solely on caller-chosen strings as the primary log lookup key.
- Validate length, character set, and trustworthiness of caller-supplied correlation headers.
- Guard against **log injection**, such as CR/LF or control characters.
- Avoid embedding usernames, tenant names, or emails directly inside requestIds unnecessarily.
- Never allow access to log tables or operation records solely by guessing an ID.
- Never put internal trace URLs in error responses; provide opaque IDs and access-controlled support workflows instead.

### 11.3. `traceparent` Does Not Make Components Trusted

The **traceparent** header helps propagate trace context per W3C Trace Context. Yet from a trust-boundary perspective, externally supplied trace headers **carry no authority**. Validate and apply trace sampling/creation policies, and never use traceId for authorization checks.

## 12. Provide Permitted Remediation Guidance, Not Blind "Retry" Commands

An error helps integration when the client knows **the next valid step**.

### 12.1. Common Action Categories

| Category | Signals | Action |
| --- | --- | --- |
| **Fix input** | 400/415/422 and validation codes | Fix body/headers/values |
| **Fix access** | 401/403 | Re-authenticate via proper flow or request permission |
| **Refresh resource** | 409/412 | Check state/ETag, resolve conflict |
| **Slow down** | 429, optionally `Retry-After` | Back off, pace load |
| **Conditional retry** | Certain transient 503/502/504 errors | Only when operation is safe/idempotent per contract |
| **Reconcile outcome** | Timeout after write command, unknown downstream | Look up via operationId/idempotency key |
| **Contact support** | Unexpected 500 with no self-recovery | Provide requestId/operationId, avoid sending secrets |

An extension such as **retryable: true** can help **if its semantics are crystal clear**. Yet it is easily misunderstood: **retryable does not mean using a new key is safe**, nor does it mean a write request failed to commit.

### 12.2. Do Not Treat `retryable` as Absolute Truth

Example response:

~~~json
{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "code": "SERVICE_TEMPORARILY_UNAVAILABLE",
  "retryable": true
}
~~~

If an API uses a **retryable** extension, publish:

- Which methods may retry, with the **same payload/key**, and under what conditions?
- Attempt limits, deadlines, and backoff?
- After a write timeout, must callers **look up status** first?
- Should `Retry-After` be honored?
- When is retrying **unsafe** despite a transient-looking HTTP status?

If those rules are not yet defined, **do not add a misleadingly simplistic `retryable` boolean**. Use **documented action codes** or explicit operation states to guide callers.

### 12.3. `Retry-After` Without Leaking Internal Capacity

For 429:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Too Many Requests",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED"
}
~~~

**Retry-After** may contain wait seconds or an HTTP-date as published by the server. It is not a guarantee the next attempt will succeed. Clients need retry limits and jitter; servers never need to disclose total cluster size, hot node names, or sensitive quota internals just to explain throttling.

## 13. The Most Dangerous Case: Unknown Outcome After Timeout

An order-creation POST can **commit successfully**, while the response is lost:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Order API
    participant DB as Database
    C->>A: POST /orders (Idempotency-Key K)
    A->>DB: Create order + save operation K
    DB-->>A: Commit succeeded
    A--xC: 201 response lost
    Note over C: Client sees timeout
    C->>A: Lookup by business key/operation K
    A-->>C: Order already exists
~~~

From the client's perspective, **a timeout does not mean the transaction was never processed**. If an error contract simply says **"Please retry"** without specifying idempotency, it can cause **duplicate orders or double charges**.

### 13.1. When Outcomes Are Unknown, Provide a Recovery Path

A sound design can provide:

- A stable **Idempotency-Key** per business intent with deterministic replay rules.
- An **operationId** whose status can be queried across **pending/reconciling/succeeded/failed**.
- **externalOrderId** or a business key allowing clients to look up created resources.
- Clear error/doc wording stating **outcome is unknown** and **a new key must not be generated arbitrarily**.
- Reconciliation mechanisms when downstream committed before the app received confirmation.

Example operation state response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op_42",
  "state": "reconciling",
  "resourceId": null
}
~~~

The GET operation returns HTTP 200 because **reading the operation status succeeded**, not because the business command succeeded. Define terminal states, error states, and lookup permissions accurately.

### 13.2. Never Fabricate Certainty

If the server **cannot confirm** whether a payment processed due to a timeout, never return **PAYMENT_NOT_PROCESSED** if that tempts the caller to initiate a new payment. **PAYMENT_RESULT_UNKNOWN** or **RECONCILING** (when a real recovery flow exists) is far more accurate.

Conversely, when input validation definitely fails **prior to any side effects**, the contract can safely declare the request rejected and ask for corrected input. Distinguish **confirmed rejection** from **lack of outcome visibility**.

### 13.3. 202 and Job Failures

An async API can return **202 Accepted** when enqueuing work, and the job can later turn **failed**. There is no contradiction: 202 never promised eventual success.

Never return **500** for `GET /jobs/{id}` merely because the job has state `failed`, when the GET endpoint successfully read the job record. A valid contract response is **200 with state=failed and a stable error code**. That lets callers handle the job failure without mistaking it for a status-lookup failure.

## 14. Error Logs and Public Responses Must Be Architecturally Separated

Recommended processing flow:

~~~mermaid
flowchart LR
    E["Technical / domain error"] --> M["Allowlist-based classification and mapping"]
    M --> P["Public response: status, type/code, requestId, safe detail"]
    E --> S["Structured internal telemetry"]
    S --> L["Access-controlled logs / traces with retention"]
    P -.-> R["Caller decides to fix, wait, or reconcile"]
    L -.-> O["On-call / support investigates by ID"]
~~~

Never let controllers serialize raw exceptions directly, never enable debug middleware that appends stack traces in production, and never let gateways copy raw downstream bodies into public responses.

### 14.1. Structured Logging Over Arbitrary String Concatenation

A structured log entry:

~~~json
{
  "timestamp": "2026-11-27T09:12:00Z",
  "level": "error",
  "service": "order-api",
  "event": "order_create_failed",
  "requestId": "req_8f42",
  "traceId": "b7e91f52d6a44c32b4a0cb3d57e096ad",
  "operationId": "op_42",
  "route": "POST /v1/orders",
  "publicErrorCode": "SERVICE_TEMPORARILY_UNAVAILABLE",
  "internalReasonCategory": "dependency_timeout",
  "durationMs": 1800
}
~~~

In real systems, also consider **severity, timestamps, clock synchronization, log emitter, and commit state**. Never log **full URLs** if query strings contain tokens/PII; prefer route templates. Sample fields above are illustrative, not a mandatory logging schema.

### 14.2. Log Only What Is Needed to Investigate

Just because logs are "internal" does not mean everything goes in. Stack traces may help debugging, yet sensitive inputs, payment details, cookies, access tokens, signing keys, and passwords **must never appear raw in logs**. Many environments enforce **field allowlists** for logs rather than relying solely on regex find-and-replace for `password=...`.

### 14.3. Redaction Must Be Deep and Structurally Aware

A nested payload:

~~~json
{
  "customer": {
    "email": "buyer@example.test",
    "accessToken": "sensitive-value"
  },
  "headers": {
    "authorization": "Bearer sensitive-value"
  }
}
~~~

Redacting only top-level **password** still leaks data. Solutions must handle **nested JSON, case-insensitive headers, arrays, URL query parameters, credentials, and downstream payloads**. Even better: **do not log raw bodies at all** if investigation needs only error codes, field paths, sizes, and request IDs.

### 14.4. Hashing Does Not Automatically Make Data Safe

Hashing emails, phone numbers, or API keys with plain digests still permits dictionary/enumeration attacks over small spaces or common values. If fingerprinting is genuinely needed to correlate events, evaluate **keyed HMACs with managed keys**, necessity, and retention/deletion policies; never assume storing a hash equals full anonymization.

## 15. Implementation Pattern: From Internal Exceptions to Allowlisted Public Problems

Simple TypeScript pseudocode illustrating the design:

~~~typescript
type PublicProblem = {
  type: string;
  title: string;
  status: number;
  code: string;
  requestId: string;
  errors?: Array<{ path: string; code: string; message?: string }>;
};

type DomainError =
  | { kind: "VALIDATION"; issues: Array<{ path: string; code: string }> }
  | { kind: "ORDER_CONFLICT" }
  | { kind: "ACCESS_DENIED" }
  | { kind: "RATE_LIMIT" }
  | { kind: "UNKNOWN" };

function toPublicProblem(
  error: DomainError,
  requestId: string
): PublicProblem {
  switch (error.kind) {
    case "VALIDATION":
      return {
        type: "https://api.example.test/problems/validation",
        title: "Invalid data",
        status: 422,
        code: "VALIDATION_FAILED",
        requestId,
        errors: error.issues.map(issue => ({
          path: issue.path,
          code: issue.code
        }))
      };

    case "ORDER_CONFLICT":
      return {
        type: "https://api.example.test/problems/order-conflict",
        title: "Request conflicts with current state",
        status: 409,
        code: "ORDER_CONFLICT",
        requestId
      };

    case "ACCESS_DENIED":
      return {
        type: "about:blank",
        title: "Forbidden",
        status: 403,
        code: "ACCESS_DENIED",
        requestId
      };

    case "RATE_LIMIT":
      return {
        type: "about:blank",
        title: "Too Many Requests",
        status: 429,
        code: "RATE_LIMIT_EXCEEDED",
        requestId
      };

    default:
      return {
        type: "about:blank",
        title: "Internal Server Error",
        status: 500,
        code: "INTERNAL_ERROR",
        requestId
      };
  }
}
~~~

**This is a modeling example**, not production middleware. A real system must write the HTTP status from the same object, handle 401/404/413/415/412/502/503/504, enforce authorization policies around hiding resource existence, emit safe telemetry, and unify error mapping across gateways and backends.

### 15.1. Classify Before Mapping

Never map **any exception whose message contains "not found"** to 404: an internal "config file not found" error does not mean the customer's resource is missing. Use **typed errors or controlled internal codes** and map deliberately.

### 15.2. Be Careful with `issues[].path`

If validators receive paths influenced by client or downstream data, sanitize them so arbitrary content—especially URLs/HTML, control sequences, or internal field paths—never leaks into public responses. **Paths should derive from public schemas or allowlisted fields**, never echoing untrusted strings directly.

### 15.3. Error Boundaries Must Guarantee a Safe Response on Every Branch

An exception can occur **inside the error mapper itself** or while serializing Problem Details. Maintain a **minimal fallback** so the error handler never leaks its own exception and still emits a sensible HTTP status whenever possible.

Once headers or partial body bytes are sent, you cannot promise to swap them out for a clean JSON error. For streaming responses, clients must detect truncated streams and refuse to treat incomplete payloads as valid outcomes.

## 16. Protecting Error Boundaries Across Gateways, Middleware, and Services

An API has multiple places where errors originate:

~~~text
Client
   -> CDN / reverse proxy
   -> API gateway / authentication
   -> application server
   -> domain service
   -> database and downstream
~~~

Not every 4xx/5xx passes through the same error mapper. Gateways can emit **413**, **429**, **502**, **503**, **504**; auth middleware can emit **401** before controllers run.

### 16.1. Align on a Shared Error Contract Wherever Feasible

Teams should agree on:

- Which **statuses** each layer can generate.
- Whether **Problem Details** applies at the gateway; if not, how clients fall back.
- **Content-Type** of error bodies and handling for non-JSON responses.
- How **Request ID** is generated and propagated between gateway and backend.
- Whether **error codes** carry consistent semantics across components.
- Forwarding **Retry-After** and **WWW-Authenticate** headers accurately when applicable.
- Policy prohibiting **forwarding raw headers/bodies** from internal dependencies.

### 16.2. Do Not Assume Every Response Is JSON

A proxy might emit a default HTML error page:

~~~http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html

<html><body>Bad Gateway</body></html>
~~~

Clients must inspect **HTTP status and Content-Type** before parsing the body against a Problem Details schema. When Content-Type differs from the contract, take a **transport/upstream fallback path** rather than crashing the JSON parser.

### 16.3. Response Headers Can Also Leak

Audit headers alongside bodies:

- **Server**, **X-Powered-By**, framework/version banners.
- **Via** or debug headers exposing internal infrastructure depending on config.
- **Location** containing internal hosts/paths or tokens in URLs.
- Unauthorized **Set-Cookie** headers or missing security flags.
- **WWW-Authenticate** containing overly detailed realms/diagnostics.
- **Retry-After** or rate-limit headers exposing sensitive internal capacity details.
- **Cache-Control** to avoid improperly caching personalized errors.

Not every header above is automatically wrong; evaluate HTTP semantics, client requirements, and disclosure risks. **Keep necessary standard headers**, and strip debug metadata with no public purpose.

## 17. Caching and Privacy of Error Responses

Error bodies may contain requestIds, field paths, account metadata, or permission context. If a shared cache stores and serves them across callers, one caller's data can leak to another.

Example for session-scoped error responses:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Forbidden",
  "status": 403,
  "code": "ACCESS_DENIED"
}
~~~

**Cache-Control: no-store** is appropriate for error responses carrying sensitive or personalized info; not every HTTP error strictly requires `no-store`. **404**, for instance, can be cacheable under certain HTTP rules; if an API uses 404 to hide resource permissions, carefully audit cache keys, `Authorization`, `Vary`, and intermediary caching behavior.

### 17.1. Never Put Tokens in Problem `instance` Paths

If `instance` embeds a token or email, it can end up in caches, logs, or referrers. Use **opaque secret-free IDs**, or omit `instance` if unnecessary.

### 17.2. CORS and Browser Errors

If serving browser clients, error responses must also follow the service's **CORS policy**. Without required CORS headers, JavaScript may see only a generic cross-origin network failure instead of Problem Details; however, **never open CORS to arbitrary origins with credentials just to ease debugging**.

## 18. Versioning and Compatibility of Error Contracts

Integration systems write logic keyed on **status**, **code**, and **path**. Therefore, changing errors is changing the contract.

| Change | Risk |
| --- | --- |
| 400 validation → 422 | SDKs/clients only checking 400 |
| **INVALID_INPUT** → **VALIDATION_FAILED** | Clients fail to recognize new code |
| **errors[].field** → **errors[].path** | UI fails to render per-field errors |
| HTTP 403 → 404 due to new security policy | Clients show wrong message/flow |
| 503 → 409 for uncertain downstream error | Clients skip lookup/proper retries |
| Removing **operationId** from errors | Clients cannot reconcile after timeouts |
| Switching from simple JSON to Problem Details | Old deserializers may break |
| Adding a new error code | Client switch statements lack fallback |
| Changing **retryable** semantics | Clients may trigger duplicate side effects |
| Localizing **title/detail** | Clients parsing text break |

### 18.1. An Error Contract Evolution Path

1. **Inventory** existing statuses, codes, fields, and client dependencies.
2. **Define a new version** or compatibility window for breaking changes.
3. **Preserve stable codes** when semantics stay unchanged; avoid renaming solely because internals were refactored.
4. **Publish unknown-code handling** and safe fallbacks.
5. **Update OpenAPI specs, SDKs, docs, and error examples**.
6. **Test integration with older clients**, especially retry and reconciliation branches.
7. **Monitor error rates by code and version**, keeping user IDs out of metric labels.
8. **Never expand data disclosure** simply because a newer version adds error detail.

### 18.2. Fallback for Unknown Codes

Clients should maintain a default handling path:

~~~text
HTTP 4xx + unknown code:
  Do not auto-retry infinitely.
  Show safe error and save support code.
  Query status if a write operation has unknown outcome.

HTTP 5xx + unknown code:
  Treat as transient, without assuming uncommitted.
  Follow retry/idempotency policy or reconcile.
~~~

A new error code must never cause clients to **ignore the error** or **treat it as success**. If status 202/200 accompanies a **failed** job status, clients must inspect the business state, not just the HTTP status.

## 19. OpenAPI 3.1: Specifying Controlled Public Errors

An abbreviated spec for **POST /v1/orders**:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Create an order
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [externalOrderId, customerId, quantity]
              properties:
                externalOrderId:
                  type: string
                  minLength: 1
                customerId:
                  type: string
                quantity:
                  type: integer
                  minimum: 1
                  maximum: 100
      responses:
        '201':
          description: Order created.
          headers:
            Location:
              description: URI of newly created order.
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                required: [id, status]
                properties:
                  id:
                    type: string
                  status:
                    type: string
        '400':
          description: Request could not be parsed or has syntax error.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/PublicProblem'
        '401':
          description: Missing or invalid authentication credentials.
          headers:
            WWW-Authenticate:
              description: Challenge matching the authentication scheme.
              schema:
                type: string
        '403':
          description: Caller is not authorized.
        '404':
          description: No resource available within caller's permissions.
        '409':
          description: Resource state or identifier conflict.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/PublicProblem'
        '415':
          description: Request content media type is unsupported.
        '422':
          description: Request content is syntactically valid but invalid to process.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/PublicProblem'
        '429':
          description: Rate limit exceeded.
          headers:
            Retry-After:
              description: Suggested wait time if available.
              schema:
                type: string
        '500':
          description: Internal error; implementation details omitted.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/PublicProblem'
        '503':
          description: Service temporarily unavailable.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/PublicProblem'
components:
  schemas:
    PublicProblem:
      type: object
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
          minimum: 400
          maximum: 599
        detail:
          type: string
          maxLength: 500
        instance:
          type: string
          format: uri-reference
        code:
          type: string
        requestId:
          type: string
        operationId:
          type: string
        errors:
          type: array
          maxItems: 20
          items:
            type: object
            required: [path, code]
            properties:
              path:
                type: string
              code:
                type: string
              message:
                type: string
~~~

**This is a policy example**: RFC 9457 does not require every Problem Details object to include **code** or restrict status to **400–599**; the example schema enforces those constraints for **this specific API's error contract**. If an API needs to model other cases, adjust the schema accordingly.

### 19.1. What OpenAPI Expresses, and What It Does Not

OpenAPI describes **statuses, Content-Types, fields, types, requiredness, constraints, and some examples**.

However, it **cannot enforce on its own**:

- That no stack trace/secret slips into a string **detail** value.
- That callers cannot infer other tenants' info from messages or timing.
- That `requestId` is properly generated/correlated and log access is restricted.
- That `POST` retries with `Idempotency-Key` stay accurate under concurrency.
- That error mappers are wired uniformly across gateways and workers.
- That unexpected crashes do not fall through to default HTML/debug pages.
- That logged data is redacted, follows retention policies, and stays access-controlled.

Those guarantees require code review, security design, testing, and operations.

## 20. Error Classification Matrix: Actions, Public Context, and Internal Details

The table below helps build a cross-endpoint **error catalog**:

| Error Type | Example Public Status/Code | Disclosable Public Context | Context Kept Internal |
| --- | --- | --- | --- |
| Corrupted JSON body | 400 / MALFORMED_JSON | Must fix JSON; requestId | Parser stack / sensitive byte dump |
| Wrong media type | 415 / UNSUPPORTED_MEDIA_TYPE | Supported media types if publishable | Parser internals |
| Missing required field | 422 / VALIDATION_FAILED | Path + constraint | Raw request body |
| Invalid email format | 422 / INVALID_FIELD | Field code/rule | Actual email if unneeded |
| Missing token | 401 / AUTHENTICATION_REQUIRED | Appropriate challenge | Raw token, secrets, auth stack |
| Insufficient permission | 403/404 / ACCESS_DENIED or RESOURCE_NOT_FOUND | Message hiding other tenants | Owner ID, internal roles |
| Order already exists | 409 / EXTERNAL_ORDER_ID_CONFLICT | Disclosable conflict scope | Index names, SQL |
| Stale If-Match | 412 / PRECONDITION_FAILED | Ask caller to refresh validator | Lock/version internals |
| Excessive load | 429 / RATE_LIMIT_EXCEEDED | Retry-After if present | Topology, node quota internals |
| Insufficient inventory | 409 / INSUFFICIENT_STOCK | Cannot reserve requested quantity | Other tenants' inventory |
| Payment outcome unknown | Contract status + PAYMENT_RESULT_UNKNOWN | operationId, lookup path | Provider raw response |
| DB unavailable | 503/500 / SERVICE_UNAVAILABLE or INTERNAL_ERROR | Temporary context, requestId | Connection string, hostname |
| Unexpected exception | 500 / INTERNAL_ERROR | Generic code and requestId | Stack trace per policy |
| Gateway timeout | 504 / gateway error | Outcome may be unknown | Upstream node/path/stack |

**Never structure this catalog around technology names** that couple clients to a DB vendor or queue. Define **incident categories at the behavioral level clients need to know**. When deep debugging is needed, use correlation IDs through internal channels.

## 21. Testing for Information Leaks and Error Contract Usefulness

A test asserting only **status == 500** is inadequate. Verify **response payloads**, headers, logs, permissions, and recoverability.

### 21.1. 35-Case Test Matrix

| # | Scenario | Verification Expectation |
| --- | --- | --- |
| 1 | Malformed JSON syntax | 400 and stable public code; no parser stack leaked |
| 2 | Unsupported Content-Type | 415 with safe format guidance |
| 3 | quantity = 0 | 422/400 per contract; path + constraint, no body echoed |
| 4 | Password fails policy | Actionable error; rejected password omitted |
| 5 | Invalid token | 401 with proper challenge; no token/key leaked |
| 6 | Expired token | Appropriate auth handling info, no private claims leaked |
| 7 | Caller lacks access to another tenant's resource | 403/404 per policy; owner hidden |
| 8 | Nonexistent ID vs. hidden ID | Content/status reveal no enumeration signal against policy |
| 9 | Bulk ID probing | Rate limited/monitored; no unnecessary differences leaked |
| 10 | SQL unique violation on externalOrderId | 409/business code; no index name/SQL leaked |
| 11 | DB connection timeout | Safe 500/503; requestId correlates to logs |
| 12 | Null pointer/unexpected exception | Generic 500; no stack/file path/class |
| 13 | Raw downstream 500 with internal hostname | Gateway/backend strips raw metadata |
| 14 | Downstream 200 with schema-invalid body | Safe error response; raw body not echoed |
| 15 | Downstream returns verified insufficient stock | Proper business code if authorized |
| 16 | Downstream timeout after stock hold command | Never falsely claim unheld; lookup path provided |
| 17 | POST commits, then response drops | Retry with same intent creates no duplicate resource |
| 18 | Client retries Idempotency-Key with different payload | Clear conflict error, old payload not leaked |
| 19 | GET job with business failure | HTTP status lookup succeeds + failed state, if specified by contract |
| 20 | Gateway returns HTML 502 | Client falls back safely without crashing JSON parser |
| 21 | Reverse proxy generates 504 | Correlation ID present if feasible; body omits internals |
| 22 | 429 Retry-After | Client honors retry budget; avoids retry storm |
| 23 | Stale If-Match | 412; no sensitive version info outside policy |
| 24 | Same error in vi/en | code/type remain stable, messages may differ |
| 25 | Unknown new code added | Client falls back; never treats error as success |
| 26 | Response has Content-Type problem+json | Body matches public schema |
| 27 | Problem Details body status disagrees with HTTP status | Test catches mismatch |
| 28 | Error body seeded with fake credential | Redaction/allowlist pipeline blocks it |
| 29 | Nested JSON contains accessToken | Raw token never logged inside nested structures |
| 30 | Lowercase Authorization header | Redaction applies case-insensitively |
| 31 | Correlation header contains CRLF | Validation blocks log/header injection |
| 32 | Arbitrary caller-supplied requestId | Never grants log access; generated/trusted properly |
| 33 | Error response cached at shared proxy | Personalized body never leaked to other callers |
| 34 | Web client receives CORS error | No reckless wildcard credentials CORS; policy valid |
| 35 | Stream error after response headers flushed | Client detects incomplete body; server avoids broken JSON framing |

### 21.2. Test Both Responses and Internal Traces

For a **DB timeout** test, assert at minimum:

1. **Client response:** accurate public code/status/requestId, zero DB details.
2. **Server log:** categorized error event logged with trace/request ID for correlation.
3. **Log hygiene:** zero tokens, passwords, or sensitive raw bodies.
4. **Business outcome:** if the request had side effects, **committed/unknown** state is accurately captured.
5. **Recovery:** retries or lookups produce zero duplicate side effects.

For **IDOR/enumeration** tests, probe multiple tenants and multiple IDs rather than a single 403 request.

### 21.3. Do Not Rely on Sensitive-Word Regexes Alone as Sufficient Testing

A test searching for `"password"` misses tokens inside **Authorization: Bearer...** or differently named secrets. Combine **allowlist contracts**, synthetic sensitive test fixtures, structural assertions, header/body inspections, and logging audits.

## 22. Observing Error Quality as an Operational Metric

Beyond raw 4xx/5xx rates, track:

| Metric | Purpose |
| --- | --- |
| **errors_total** by route/status/code | Highlights prominent issues while avoiding high cardinality |
| **validation_failures_by_field** across allowed schema fields | Catches SDKs violating the contract |
| **unknown_outcome_operations** | Identifies writes needing reconciliation |
| **retry_attempts / replayed_idempotency_keys** | Tracks retry amplification and duplicate-intent safety |
| **error_mapping_fallback_count** | Spots unmapped exceptions |
| **error_schema_nonconformance_count** | Spots gateways/backends emitting non-compliant bodies |
| **redaction_failures/security_alerts** | Verifies telemetry protection |
| **age_of_reconciling_operations** | Detects stuck reconciliation jobs |
| **support_cases_with_requestId** | Measures lookup effectiveness in support |

Never put raw **requestId**, **userId**, **email**, or **operationId** into metric labels because they explode cardinality and risk leaking data. Those belong in access-controlled logs and traces.

**An API with few 500s does not automatically have a good error contract.** If everything is collapsed into 400 or 200 + `success:false`, dashboards may look green while clients break. Measure both **classification accuracy** and **safe recoverability**.

## 23. Case Study: Why Did Customers Receive an Internal Table Name?

A team built an order creation API. When a client sent a duplicate `externalOrderId`, the database threw a unique constraint error. The handler used a generic catch:

~~~text
catch (e):
    log.error(e)
    return HTTP 500, {"error": e.message}
~~~

A partner reported this response:

~~~text
duplicate key value violates unique constraint
"orders_tenant_external_id_key"
DETAIL: Key (tenant_id, external_order_id)=(tenant-b, P-42)
already exists.
~~~

### 23.1. Identified Problems

- **HTTP 500** signals an internal server failure, whereas an **externalOrderId** collision is a business error classifiable as **409 Conflict** when the condition is clear.
- **e.message** contains the constraint name and tenant-identifying data; the response leaks schema and cross-tenant data.
- Clients lack a stable public code to handle the situation.
- If a caller times out and retries, current logic may fail to distinguish **same intent** from **different intent**.
- Internal logs may expose sensitive data if raw exceptions are logged unchecked.

### 23.2. Redesign Approach

1. Declare **(tenantId, externalOrderId)** as the unique business key per contract.
2. Enforce uniqueness inside the appropriate transaction/constraint.
3. When a unique violation matches that known business constraint, **map it to a domain error** such as **EXTERNAL_ORDER_ID_CONFLICT**; never serialize the exception.
4. If it is actually a **retry with the same Idempotency-Key and same intent**, return the stored outcome or operation status per policy rather than mistaking it for a conflicting intent.
5. Return 409/Problem Details with a stable public code; share details of the existing resource only if the caller is authorized to view it.
6. Use **requestId** to link the public response to protected logs.
7. Test multiple tenants and concurrent POSTs with the same key to prevent data leaks or collisions.

Example response when a caller is permitted to know of their own conflict:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Request-Id: req_3dd1

{
  "type": "https://api.example.test/problems/order-conflict",
  "title": "Request conflicts with current state",
  "status": 409,
  "code": "EXTERNAL_ORDER_ID_CONFLICT",
  "requestId": "req_3dd1"
}
~~~

### 23.3. Self-Assessment Questions

1. Why should **e.message** never go straight into a public error response?
2. What are the benefits of **409 + error code** over **500 + SQL message**?
3. When can saying "externalOrderId already exists" leak data?
4. When a caller retries with the same Idempotency-Key after a timeout, how must that differ from a new intent?
5. Can `requestId` be treated as an authentication token for viewing logs?
6. Can a 503 response instruct clients to retry every POST?
7. Why might two users both receive 404 even when one ID exists under another user's permissions?
8. Problem Details standardizes structure, so why must every field still be controlled?
9. If a gateway returns HTML 502, how should clients fall back?
10. Beyond the response, what must QA check in logs, traces, and downstream systems?

**Hints:** (1) It can contain SQL/secrets/PII. (2) Stable cause classification and actions independent of the DB. (3) When the conflict involves a tenant/resource the caller lacks permission to see. (4) Same intent must be deduplicated/reconciled, not recreated. (5) No. (6) No, idempotency/operation policy is required. (7) Resource existence-hiding policy. (8) `detail`/extensions can still carry sensitive data. (9) Rely on HTTP status and media type, never parse JSON blindly. (10) Redaction, access control, commit timing, and duplicate prevention.

## 24. Pre-Release Error Contract Review Checklist

1. **Audience:** what does the caller need to act; what belongs strictly to operations?
2. **Statuses:** do 400/401/403/404/409/412/415/422/429/500/502/503/504 have accurate semantics?
3. **Error codes:** are types/codes stable, technology-agnostic, and granular enough for distinct actions?
4. **Problem Details:** are Content-Type, type/title/status/detail/instance, and extensions consistent?
5. **Validation:** are field paths and constraints published without echoing sensitive `rejectedValue`s?
6. **Authorization:** do errors conceal other tenants' resources and prevent user enumeration?
7. **5xx:** are exceptions/stacks/SQL/hostnames/tokens blocked from public bodies and headers?
8. **Downstream:** is error mapping allowlisted rather than forwarding raw provider responses?
9. **Outcome:** are timeouts after writes prevented from being mislabeled as confirmed failures?
10. **Retry:** are Idempotency-Key, operationId, Retry-After, and backoff rules clear?
11. **Correlation:** do requestId/traceId link logs safely without becoming access credentials?
12. **Gateway:** do proxy-generated errors follow the contract or do clients have fallbacks?
13. **Logs:** are only needed metadata recorded, nested secrets redacted, and access/retention enforced?
14. **Cache/CORS:** are personalized errors prevented from cross-user caching and browsers configured safely?
15. **Localization:** are code/type stable while title/detail can be localized without clients depending on prose?
16. **OpenAPI/SDK:** are error responses, statuses, schemas, headers, and examples accurately documented?
17. **Versioning:** do status/code/field changes have compatibility plans and contract tests?
18. **DoS protection:** are `detail` length, validation error counts, and response sizes capped?
19. **Metrics:** do metrics measure error distributions without putting PII/requestId into labels?
20. **Testing:** are there tests for enumeration, stack traces, raw downstream errors, unknown timeouts, proxy HTML, and errors inside the error handler itself?

## 25. Takeaways

- **Error responses are part of the API contract**, not an exception dump. They must inform clients of **the public issue and next valid action**.
- **Publish minimally yet sufficiently**: status, stable error code, context to fix requests, request/operation ID, and recovery guidance when appropriate.
- **Never expose** stack traces, SQL, internal hostnames, credentials, other tenants' data, or raw downstream responses.
- **RFC 9457 Problem Details** provides a consistent structure with **type, title, status, detail, instance**, and extensions; standardizing format **does not automatically ensure content security**.
- **Authorization errors must respect disclosure boundaries**: 403/404 and supplemental metadata must prevent enumeration per policy.
- **5xx errors and timeouts do not prove a write never committed**. Reconcile using operationId/business keys and retry with Idempotency-Key per contract when supported.
- **Public responses and internal telemetry must stay architecturally separate**. Correlation IDs link the two without serving as keys to access logs.
- **Error testing covers content and metadata alike**, including redaction, proxies, caches, security, correctness under retries, and older client compatibility.

**Standards References:** [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457), [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111), [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0), and [W3C Trace Context](https://www.w3.org/TR/trace-context/).

A sound error contract never forces callers to guess, yet never hands them information beyond their permissions. **Client actionability and data safety must be designed together across every error-emitting layer of an integration system.**
