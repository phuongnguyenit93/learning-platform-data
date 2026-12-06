# Classifying Syntax, Authentication, Authorization, Business, and Infrastructure Errors

## Why Classify Errors in an API Contract?

An API is a communication contract between systems that can be developed, deployed, and operated independently. When a request fails, the caller needs to know **what went wrong, who can fix it, and whether the request should be resent**. Returning only a generic message like "An error occurred" makes it difficult for the client to decide the next step, while returning the wrong HTTP status code can cause the client to retry pointlessly, mask incidents, or process data incorrectly.

In integration API design, there are five error categories that must be clearly identified:

1. **Syntax/request structure errors**: the client sends data that the API cannot parse or that does not conform to the published input format.
2. **Authentication errors**: the API cannot verify a trusted identity for the caller.
3. **Authorization errors**: the identity is authenticated, but is not permitted to perform the operation.
4. **Business errors**: the request is understandable, but violates rules, conditions, or states of the business domain.
5. **Infrastructure/system errors**: the API or a dependent component cannot complete processing as committed.

These five categories explain **the cause and how to handle it**; HTTP status codes represent the outcome at the protocol layer. There is no strict one-to-one mapping between error categories and HTTP status codes. Therefore, a good error contract needs **HTTP status**, **a stable business error code**, and **structured error content**.

## 1. Quick Classification Map

| Error Category | Identifying Signs | Common HTTP Statuses | Party Able to Resolve | Should Auto-Retry? |
| --- | --- | --- | --- | --- |
| Syntax/structure | Malformed JSON, unreadable data types, missing required structure | 400; sometimes 415 or 422 depending on the case | Client fixes request | No, if the request remains unchanged |
| Authentication | Missing, expired, or invalid credentials | 401 | Client obtains/reissues credentials | Only after authentication is resolved |
| Authorization | Authenticated but lacking permission on resource/operation | 403; sometimes 404 to hide resource existence | Permission owner/administrator | No, if permissions do not change |
| Business | Violates domain rules, limits, states, or causes data conflicts | 409, 422; sometimes 404, 412 | Client fixes data or adjusts workflow | Only when business conditions change |
| Infrastructure/system | Server error, gateway, downstream service, overload, or timeout | 500, 502, 503, 504 | API provider/dependent system | Conditionally, with safe retry controls |

**Note:** 4xx generally indicates the request needs modification or different conditions to succeed; 5xx indicates the server could not process the request at that time. However, **retryability cannot be inferred solely from the leading digit of the status code**: a 409 conflict might clear after re-reading state, while a 500 could occur after a transaction has already been committed.

## 2. Distinguishing Each Error Type

### 2.1. Syntax and Request Structure Errors

This category arises before business intent can be executed: invalid JSON body, unreadable envelope structure, missing required parameters, or data types not matching the API's required format.

For example, an order submission endpoint expects a JSON body:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"productId": "p-21", "quantity": 2,}
~~~

The trailing comma makes the JSON invalid. The API should return **400 Bad Request** with enough information to fix the request, rather than returning 500 or executing order-creation logic. If the client sends XML while the endpoint only accepts JSON, **415 Unsupported Media Type** expresses the issue more accurately than 400. If the HTTP method is not supported on the resource, the relevant status is **405 Method Not Allowed**, typically accompanied by an **Allow** header.

Three levels should be distinguished:

- **Unparseable**: corrupted JSON, typically 400.
- **Valid JSON but wrong communication structure**: a required property is missing or has the wrong type; can consistently use 400, or 422 if explicitly defined by the contract.
- **Valid structure but semantically invalid**: such as a negative quantity, typically 422 in APIs with a policy separating data validation errors from syntax errors.

The key point is to **publish and consistently enforce** the boundary between 400 and 422. Clients should not have to guess from text messages.

### 2.2. Authentication Errors: "Who Are You?"

Authentication verifies the caller's identity, for example via bearer token, API key, or another agreed-upon mechanism. A request missing a token, carrying a token with an invalid signature, or using an expired token typically results in **401 Unauthorized**. Although the status name is "Unauthorized", in HTTP it is used to indicate **the absence of valid authentication credentials**.

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="integration-api"
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "code": "AUTHENTICATION_REQUIRED",
  "detail": "Valid authentication credentials are required to access the API."
}
~~~

With HTTP authentication schemes, a 401 response should include **WWW-Authenticate** to describe how to satisfy the authentication challenge. The client may obtain a new token via an approved flow and resend the request, but should not loop infinitely with the same invalid token.

Do not include tokens, API keys, credential contents, detailed signature verification failure reasons, or sensitive data in error bodies and logs. If authentication is handled by a gateway, the gateway and the API must align on the error format returned to the client.

### 2.3. Authorization Errors: "What Are You Allowed to Do?"

Authorization takes place after identity has been established. For example, an integration account is allowed to read invoices but not issue refunds, or can access customer data for organization A but has no permission for organization B.

When identity is valid but permissions are insufficient, **403 Forbidden** is typically used:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/permission-denied",
  "title": "Permission denied",
  "status": 403,
  "code": "PERMISSION_DENIED",
  "detail": "The caller does not have permission to perform this operation."
}
~~~

When the existence of a resource is sensitive information, the API may return **404 Not Found** instead of 403 to avoid confirming that the resource exists. This resource-hiding rule must be consistent with the security model; do not leak permissions, customer identifiers, or cross-tenant data through error messages.

Do not use 401 when a token is valid but lacks permissions, as the client might misunderstand and keep refreshing the token. Do not use 403 to express an ordinary business rule such as "order has already shipped and cannot be cancelled"; that is a business state conflict.

### 2.4. Business Errors: "Is the Request Valid in the Current State?"

In this category, the API understands the request and access conditions are satisfied, but the request violates a business domain rule. Some scenarios:

- **422 Unprocessable Content**: syntactically valid data whose values violate semantic constraints, such as quantity needing to be greater than 0 or end date needing to be after start date.
- **409 Conflict**: the operation conflicts with the current state, such as modifying unit price on an already-paid order, or a resource having been updated by another session.
- **412 Precondition Failed**: an HTTP precondition such as **If-Match** is no longer satisfied, commonly seen when using ETags to prevent lost updates.
- **404 Not Found**: the referenced entity does not exist or cannot be disclosed to the caller.

For example, the client attempts to cancel an order already handed over to the carrier:

~~~http
POST /v1/orders/ord-123/cancel HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Request-Id: req-7b2e

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "Order has already been handed over for shipping and cannot be cancelled.",
  "instance": "/errors/occurrences/req-7b2e",
  "code": "ORDER_CANNOT_BE_CANCELLED",
  "traceId": "req-7b2e",
  "retryable": false
}
~~~

The part after the first blank line in the example is the illustrative response for the preceding request. **409 does not mean the system is broken**; the API checked and rejected it according to the rules. The client should update the displayed state, prompt the user to choose another action, or reload the order before deciding.

Business errors should describe the **violated condition** and, when safe, **the corrective action**. Codes like **ORDER_CANNOT_BE_CANCELLED** must have stable semantics; do not use natural-language **detail** text for automated branching logic, as wording can change by language or version.

### 2.5. Infrastructure and System Errors: "Can the Service Process This?"

This category includes unhandled programming errors, unavailable databases, disrupted downstream services, gateways receiving invalid responses, system overload, or timeouts.

| HTTP Status | When Appropriate | Implication for Client |
| --- | --- | --- |
| **500 Internal Server Error** | Server encountered an unexpected condition with no more specific status | Record trace ID; may retry with controls if operation is safe |
| **502 Bad Gateway** | Gateway/proxy received an invalid response from upstream | Possible dependency incident; avoid aggressive retries |
| **503 Service Unavailable** | Service is temporarily overloaded, in maintenance, or not ready | May retry after suggested duration |
| **504 Gateway Timeout** | Gateway/proxy did not receive a timely upstream response | Unknown whether the upstream operation completed |

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 30
X-Request-Id: req-8a10

{
  "type": "https://api.example.com/problems/service-temporarily-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "DEPENDENCY_UNAVAILABLE",
  "detail": "The service is temporarily unable to process the request.",
  "traceId": "req-8a10",
  "retryable": true
}
~~~

The **Retry-After: 30** header suggests waiting 30 seconds; the client still needs to cap retry attempts, apply exponential backoff with jitter, and bound total wait time. Especially for write operations like payments or order creation, **a timeout or connection loss does not prove the request was not processed**. Use **Idempotency-Key**, idempotent operations, or a result lookup API before retrying to avoid duplicate transactions.

**429 Too Many Requests** should be distinctly recognized as a rate/quota limit error. This is a usage contract limit or system protection mechanism, not equivalent to 503; the client needs to slow down and respect **Retry-After** if present. Also distinguish **408 Request Timeout** (the server timed out waiting for the client's request) from **504 Gateway Timeout** (the gateway timed out waiting for upstream).

## 3. Designing a Consistent Error Structure

A useful error response must serve two needs: **machines** must read stable handling rules, while **humans** need to understand the issue. The **RFC 9457 – Problem Details for HTTP APIs** standard provides the **application/problem+json** format as a starting point.

| Field | Role in the Contract |
| --- | --- |
| **type** | URI identifying the problem type; should have documentation describing semantics and handling |
| **title** | Short, human-readable name, usually stable per error type |
| **status** | Numeric HTTP code; when present, must match the actual response status |
| **detail** | Explanation for this specific occurrence; may be localized, not used as a handling key |
| **instance** | URI identifying the specific occurrence (if available) |
| **code** *(extension)* | Internal contract error code, e.g. **INVALID_QUANTITY**, stable for clients |
| **traceId** *(extension)* | Identifier linking the request to server-side logs/tracing |
| **errors** *(extension)* | List of per-field errors if the request has multiple violations |
| **retryable** *(extension)* | Supplementary hint; does not replace safe retry rules under HTTP and business semantics |

Extension fields such as **code**, **traceId**, and **errors** are not mandatory standard members of RFC 9457; the API development team must clearly document their names, types, value ranges, and how clients should interpret them. If no specialized error type exists yet, RFC allows using **about:blank** as the default type, though integration APIs should explicitly identify errors that clients need to handle specifically.

Example of multiple input field errors:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-order-input",
  "title": "Invalid order input",
  "status": 422,
  "detail": "Order data does not satisfy constraints.",
  "code": "INVALID_ORDER_INPUT",
  "errors": [
    {
      "pointer": "/quantity",
      "code": "MUST_BE_POSITIVE",
      "message": "Quantity must be greater than 0."
    },
    {
      "pointer": "/deliveryDate",
      "code": "INVALID_DELIVERY_DATE",
      "message": "Delivery date cannot be in the past."
    }
  ]
}
~~~

Here **pointer** represents field paths using JSON Pointer; that is an API design choice that must be documented. Returning multiple field errors in one response helps clients render form errors more effectively, while never disclosing data outside the caller's access permissions.

When designing an error contract, standardize:

- **HTTP status** so clients/gateways/caches/monitoring understand the outcome class.
- **type/code** so clients branch handling logic on a stable contract.
- **detail/errors** so users know what needs to be fixed.
- **traceId** for operations to trace incidents without leaking stack traces, database queries, secrets, or personal data.
- **Protocol headers** such as **WWW-Authenticate** for 401, **Retry-After** for 429/503, and **Allow** for 405 where applicable.

Do not return **200 OK** merely because the HTTP request reached the server and then bury the error inside a **success: false** property. That strips away HTTP semantics and causes monitoring tools or generic clients to mistake failures for successes. Similarly, do not lump every error into 400 or 500, as that loses information needed to decide remediation.

## 4. Workflow for Determining Error Category and Response

When a request fails, you can trace the following check order. This is a design mental model; actual evaluation order may vary to suit security and gateway architecture.

~~~text
Request arrives at API
  |
  +-- Unreadable syntax/format? --------------> 400 / 415 / appropriate 4xx code
  |
  +-- Missing or invalid authentication? -----> 401 (+ WWW-Authenticate)
  |
  +-- Lacking permission? --------------------> 403 (or 404 to hide resource)
  |
  +-- Violates business rules? ---------------> 422 / 409 / 412 / 404 depending on cause
  |
  +-- Incomplete due to system error? --------> 500 / 502 / 503 / 504 depending on failing layer
  |
  +-- Success --------------------------------> 2xx / 3xx matching contract
~~~

Not every request passes through every step. For example, an API may authenticate before parsing the body to avoid unnecessary information disclosure. What matters is that **the same root cause maps consistently**, is documented, and has test examples.

### End-to-End Scenario: Sales System Calling Order API

Suppose a partner sends **POST /v1/orders**:

| Scenario | Category | Recommended Response | Correct Caller Action |
| --- | --- | --- | --- |
| Corrupted JSON body | Syntax | 400 + **MALFORMED_JSON** | Fix JSON; do not repeat old request |
| Expired Bearer token | Authentication | 401 + **INVALID_TOKEN** | Request new token via authorized flow |
| Valid token without order creation permission | Authorization | 403 + **PERMISSION_DENIED** | Check granted permissions |
| Order quantity is 0 | Data/business | 422 + **INVALID_QUANTITY** | Change input value |
| Order already exists with unique business ID | Business conflict | 409 + **ORDER_ALREADY_EXISTS** | Check existing order and re-creation rules |
| Inventory service temporarily down | Infrastructure/dependency | 503 + **INVENTORY_SERVICE_UNAVAILABLE** | Wait and retry safely; use idempotency key if needed |

A common mistake is treating "failed to create order" as always a 500 error. In practice, **duplicate order** and **insufficient inventory** can be valid business outcomes, whereas **cannot connect to inventory service** is a system error. The same failed operation must enable the client to take different actions through the contract.

## 5. Impact on Security, Reliability, Performance, and Compatibility

**Security.** Always separate 401 and 403, and clearly decide when to use 404 to conceal resource existence. Do not return stack traces, table names, internal addresses, tokens, or another tenant's data. Log details server-side keyed by traceId, while the response provides only safe information for the caller.

**Reliability.** Base retry decisions on status, error type, and operation idempotency. For GET, retries are generally lower risk than for transaction-creating POSTs. For POST, design **Idempotency-Key** and a result lookup mechanism when connections drop. Set timeouts, retry limits, backoff, and jitter so a 503 incident is not amplified into a flood of new requests.

**Performance/Operations.** Track 4xx/5xx rates aggregated by **code**, route, and partner; distinguish 422 from schema integration bugs versus 503 from dependent services. Monitor latency, timeout frequency, and 429s to tune limits or detect incidents. Avoid logging entire sensitive payloads just for error investigation.

**Versioning and Compatibility.** Clients should handle by HTTP status group first, then by known **code**s; when encountering a new code, take a safe fallback action. Providers should keep **type/code** semantics stable, avoiding changing an error from 409 to 500 or removing an in-use code without compatibility impact analysis. Adding optional extension fields is usually easier to keep compatible than renaming or removing fields, though clients must still ignore unknown fields. API documentation should specify conditions, statuses, body structures, headers, retry rules, and examples for every foreseeable error.

### Design Self-Check List

1. Can failed requests be distinguished across **unreadable**, **unauthenticated**, **unauthorized**, **business violation**, and **service error**?
2. Do HTTP statuses accurately reflect root causes, consistently across endpoints and with gateway behavior?
3. Do clients have **stable code/type** values for machine handling alongside clear messages for user display?
4. Do clients know **when to fix the request, when to re-authenticate, when to request permissions, and when to retry**?
5. For timeouts or retries on write operations, are mechanisms in place to prevent duplicate data and query transaction status?
6. Do error responses, documentation, and logs provide observability without exposing sensitive information?

## 6. Takeaways

In integration APIs, errors are a formal part of the request–response contract. **400** generally indicates an unreadable/unparseable request; **401** indicates invalid identity; **403** indicates insufficient permissions; **409/422** describe conflicts or rule violations; **5xx** report service-side processing failures. Using accurate HTTP status codes, consistent error payloads, safe retry guidance, and stable error codes enables both systems to handle failures predictably even when deployed and upgraded independently.

**References:** RFC 9110 (HTTP Semantics), RFC 9457 (Problem Details for HTTP APIs), RFC 6585 (Additional HTTP Status Codes, including 429).
