# Building a Consistent Error Structure for Both Humans and Programs

## 1. Error Messages Are Also Part of the API Contract

When two systems integrate over an API, success cases are usually well documented: endpoints, HTTP methods, input payloads, and return payloads. However, a contract is only truly usable when it also specifies **how failure cases are represented**. If every endpoint returns the same error in a different shape, clients must write many branching handlers, users see confusing messages, and operations teams struggle to trace incidents.

Suppose a partner system calls `POST /v1/orders` to create an order:

- The user needs to know "Product quantity must be greater than 0" to fix the form.
- The program needs to know this is a data error with code **INVALID_ORDER_INPUT**, and should not resend the exact same request.
- Operations staff need a **requestId** to locate logs without asking the partner to send tokens, customer details, or the full payload.
- Gateways and monitoring tools need to receive the proper **HTTP 422**, rather than HTTP 200 with `success: false` in the body.

A good **error contract** serves all these parties simultaneously. This lesson focuses on designing **a shared error structure** with a stable part for machine processing and a clear part for human comprehension, in the context of APIs as communication contracts between independent systems.

## 2. Two Layers of Information: For Machines and for Humans

| Need | Data to Use | Why? |
| --- | --- | --- |
| Distinguish success from failure at the HTTP layer | Actual **HTTP status** | Understood directly by clients, gateways, proxies, and observability systems |
| Identify error type across multiple endpoints | Stable **type** and/or **code** | Independent of language or message wording |
| Decide whether to refresh token, fix data, reload state, or retry | **status**, **code**, HTTP headers, and published retry policy | Enables predictable integration behavior |
| Display user-friendly messages | **title**, **detail**, **errors[].message** | Can be written clearly, localized, and reworded |
| Highlight faulty input fields | **errors[].pointer** | Client maps errors to the exact form control or JSON field |
| Correlate incidents between client and server | **requestId**, optionally **traceId** | Supports log lookup and service call tracing |

**Core principle:** Programs should never infer actions from the `detail` string or match localized text. Messages can be edited or localized; **published error codes and semantics** are the basis for writing logic.

An error response generally returns **HTTP 4xx** when the request or client-side conditions do not satisfy the contract, and **HTTP 5xx** when the service side cannot process it. The JSON structure adds detail; it does not replace HTTP semantics. For instance, returning `200 OK` and setting `"error": true` can mislead monitoring systems into thinking the operation succeeded.

## 3. Using Problem Details as the Base Structure

**RFC 9457 – Problem Details for HTTP APIs** defines an error representation with media type **`application/problem+json`**. Instead of inventing custom variants like `errorMessage`, `messageError`, or `reason`, an API can adopt the standard fields as a foundation and add extensions for integration needs.

### 3.1. Standard Fields

| Member | Type | Meaning and Recommended Convention |
| --- | --- | --- |
| `type` | URI reference | Identifies the error type; should use a stable URI with documentation for partners. If omitted, defaults to `about:blank`. |
| `title` | String | Short name of the error type for human readers. Should remain stable per error type, except for localization. |
| `status` | Number | Associated HTTP code; when present, must match the actual response status code. |
| `detail` | String | Explains this specific error occurrence and, if appropriate, how the user can fix it. |
| `instance` | URI reference | Identifies a specific occurrence of the error; does not have to be a publicly dereferenceable URL. |

RFC 9457 does not require every response to include all five fields. However, **an API system can establish stricter conventions**: for example, requiring `type`, `title`, `status`, and `code` on all errors with a body to reduce the variations clients must handle.

Example base structure:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Request-Id: req-7c91

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "Order has already been handed over for shipping and cannot be cancelled.",
  "instance": "/problem-occurrences/req-7c91",
  "code": "ORDER_CANNOT_BE_CANCELLED",
  "requestId": "req-7c91"
}
~~~

`https://api.example.com/problems/order-state-conflict` is an **illustrative URI** for an error type; in real deployments, the provider must own the domain and maintain corresponding documentation. `X-Request-Id` is a system convention header, not a mandatory RFC 9457 header.

### 3.2. Purposeful Extension Fields

Problem Details allows adding **extension members**. A minimal extension set might be:

| Extension Field | Example Type | Function |
| --- | --- | --- |
| `code` | String | Stable code for clients, e.g., `ORDER_CANNOT_BE_CANCELLED` |
| `requestId` | String | ID to look up the incident in logs, generated once per request |
| `errors` | Array | List of specific errors at individual data fields |
| `retryable` *(optional)* | Boolean | API-defined retry hint; does not guarantee safe retries for all operations |

These are **conventions established by the API team**, not mandatory standard members of RFC 9457. Add fields only when clients or operations genuinely use them. If adding `retryable`, document that clients must still evaluate **idempotency, retry limits, and transaction state**; `retryable: true` does not mean resending `POST` arbitrarily is safe.

### 3.3. One Error Can Have Multiple Faulty Locations

For validation errors, a single generic `detail` is not enough: the client needs to know which property failed and which constraint was violated.

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-Id: req-208f

{
  "type": "https://api.example.com/problems/invalid-order-input",
  "title": "Invalid order input",
  "status": 422,
  "detail": "The order has 2 invalid data fields.",
  "code": "INVALID_ORDER_INPUT",
  "requestId": "req-208f",
  "errors": [
    {
      "pointer": "/items/0/quantity",
      "code": "MUST_BE_POSITIVE",
      "message": "Quantity must be greater than 0."
    },
    {
      "pointer": "/deliveryDate",
      "code": "DATE_IN_PAST",
      "message": "Delivery date cannot be in the past."
    }
  ]
}
~~~

Here, `errors` is an **API-defined array**; `pointer` uses **JSON Pointer** syntax per RFC 6901 to locate positions in the JSON request. For example, `/items/0/quantity` points to the `quantity` property of the first element in the `items` array. When referencing field names with special characters, JSON Pointer uses escape rules: `~1` for `/` and `~0` for `~`.

The API team should decide once on the rules: whether paths point only to body or also query/path, whether to use `pointer` or `field`, how whole-request errors are represented, and whether to return all errors or only the first error. If applying JSON Pointer to the body, use a separate field like `parameter` for query errors instead of mixing location semantics.

## 4. Designing a Stable Error Code Set

One HTTP status can cover many root causes. Two requests might both return 409, one because of a duplicate order ID and the other because the order state does not allow cancellation. Clients need **application codes** to decide the right message and behavior.

An error catalog should have at least these columns:

| HTTP Status | `code` | `type` (suffix) | Stable Meaning | Expected Handling |
| --- | --- | --- | --- | --- |
| 400 | `MALFORMED_JSON` | `malformed-request` | Body cannot be parsed | Fix request syntax |
| 401 | `AUTHENTICATION_REQUIRED` | `authentication-required` | Missing valid credentials | Re-authenticate via appropriate flow |
| 403 | `PERMISSION_DENIED` | `permission-denied` | Identity authenticated but lacks permission | Check granted permissions |
| 409 | `ORDER_CANNOT_BE_CANCELLED` | `order-state-conflict` | Order state does not allow cancellation | Reload order and choose another action |
| 422 | `INVALID_ORDER_INPUT` | `invalid-order-input` | Syntactically valid content violating data rules | Fix fields listed in `errors` |
| 429 | `RATE_LIMIT_EXCEEDED` | `rate-limit-exceeded` | Caller exceeded rate limit | Slow down, follow `Retry-After` if present |
| 503 | `DEPENDENCY_UNAVAILABLE` | `dependency-unavailable` | Dependent service temporarily unavailable | Retry with controls if safe |
| 500 | `INTERNAL_ERROR` | `internal-error` | Server encountered an unexpected error | Record `requestId`, report to operations |

Rules for managing the code set:

1. Name codes after **causes meaningful to the client**, avoiding non-actionable names like `ERROR_01`, `FAILED`, or `EXCEPTION`.
2. Preserve the **semantics** of a code when changing implementation details. Do not reuse `INVALID_ORDER_INPUT` to report a database connection error.
3. If multiple endpoints encounter genuinely identical errors, reuse the same `type/code`; if remediation differs, split codes clearly enough.
4. Register each code in documentation with status, occurrence conditions, data fields, retryability, and remediation.
5. When deprecating or changing a code's semantics, evaluate client impact and the API's version compatibility policy.

There is no need to invent a new top-level code for **every invalid input value**. For validation errors, you can use a request-level code `INVALID_ORDER_INPUT` and field-level codes like `MUST_BE_POSITIVE` inside `errors`; this scales much better than hundreds of top-level codes.

## 5. Consistency Rules Outside the JSON Body

An error contract also encompasses **the actual status and HTTP headers**. A clean JSON body is not enough if the protocol layer sends the wrong signals.

| Scenario | Protocol Rule | What Clients Must Note |
| --- | --- | --- |
| Missing or invalid authentication | **401 Unauthorized**, with **WWW-Authenticate** when using HTTP authentication challenges | Re-acquire credentials via approved mechanism; do not infinitely repeat old token |
| Authenticated but lacking permission | **403 Forbidden**; 404 may be used to hide resource existence per security design | Refreshing a token does not automatically grant extra permissions |
| Resource state conflict | **409 Conflict** | Re-read state or adjust business workflow |
| Update precondition no longer holds | **412 Precondition Failed**, e.g., when `If-Match` fails ETag check | Fetch latest version and resolve conflict |
| Rate limit exceeded | **429 Too Many Requests** | Respect **Retry-After** header if present and reduce frequency |
| Service temporarily unavailable | **503 Service Unavailable** | Can use **Retry-After** to suggest when to call again |
| Gateway timed out waiting for upstream | **504 Gateway Timeout** | Cannot assume the upstream request did not execute |

Example 503 response:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 30
X-Request-Id: req-91ab

{
  "type": "https://api.example.com/problems/dependency-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "The inventory service is temporarily unresponsive. Please try again later.",
  "code": "DEPENDENCY_UNAVAILABLE",
  "requestId": "req-91ab",
  "retryable": true
}
~~~

`Retry-After: 30` suggests waiting 30 seconds before calling again. Clients must still limit retry counts and total retry duration, applying backoff with jitter. For **non-idempotent POST operations such as order creation or payment**, connection loss can happen **after the server has already committed**. Therefore, clients must use an API-supported idempotency mechanism or query status before resending to avoid duplicate transactions.

**Content negotiation:** If the API standardizes on JSON Problem Details for errors with bodies, responses should send **`Content-Type: application/problem+json`**; clients must also be ready to handle empty bodies or gateways returning another format due to infrastructure failures. Applications should not assume every failure produces a schema-compliant JSON body.

## 6. Server-Side Implementation: A Single Error Mapping Point

If each controller builds error JSON manually, inconsistencies quickly emerge: one place uses `errorCode`, another uses `code`, one returns 400 for everything, and another leaks exception messages. A standard approach is a shared **error mapper** or **exception handler** at the HTTP layer, while allowing the business layer to emit domain-meaningful errors.

An illustrative processing flow:

~~~text
Request
  |
  v
HTTP / authentication / validation / business service
  |
  +-- Success -------------------------------> Success response
  |
  +-- Known error (Auth, Validation, Domain, Limit...)
  |       |
  |       v
  |    Lookup error catalog --> HTTP status + type + code + safe message
  |                                                |
  +-- Unexpected error ----------------------------+--> Shared error mapper
                                                       |
                                               Log with requestId
                                                       |
                                               Problem Details + HTTP headers
~~~

Pseudocode illustrating the idea:

~~~text
handleError(error, request):
    requestId = request.context.requestId
    definition = catalog.find(error.kind) ?? catalog.INTERNAL_ERROR

    problem = {
        type: definition.type,
        title: definition.title,
        status: definition.httpStatus,
        detail: safeHumanMessage(error, definition),
        code: definition.code,
        requestId: requestId
    }

    if error is ValidationError:
        problem.errors = toPublicFieldErrors(error.violations)

    headers = makeProtocolHeaders(definition, error)
    headers["Content-Type"] = "application/problem+json"
    headers["X-Request-Id"] = requestId

    logInternalError(requestId, error) // Server-side logging only, with data controls
    return response(definition.httpStatus, headers, problem)
~~~

Notice that **`safeHumanMessage` does not return raw `error.message` for every exception**. For controlled business errors, user-appropriate wording can be used. For 500 errors, a generic explanation should be returned while stack traces, SQL, internal paths, secrets, and personal data are handled safely inside internal observability systems.

There is no need to hide everything: if a request fails because `quantity = 0`, the client needs to know how to fix it. Balance **remediability** against **the boundary of information the caller is authorized to know**. For instance, do not return "Customer B's invoice exists, but you do not have access" if resource existence itself is sensitive.

## 7. How Clients Consume the Error Contract

Clients should inspect the **actual HTTP response status** first, followed by known **`type/code`** values. Display logic can use `detail` and field error lists. Upon encountering an unknown code or malformed body, the client must fall back gracefully instead of crashing.

~~~text
response = callApi(request)

if response.isSuccessful:
    processSuccess(response)
else:
    problem = parseProblemDetailsIfPossible(response)

    switch problem?.code:
        case "INVALID_ORDER_INPUT":
            showFieldErrors(problem.errors)
        case "AUTHENTICATION_REQUIRED":
            startApprovedAuthenticationFlow()
        case "ORDER_CANNOT_BE_CANCELLED":
            reloadOrderAndExplainState()
        case "DEPENDENCY_UNAVAILABLE":
            showTemporaryFailure()
            considerSafeRetry(response, request)
        default:
            showSafeGenericError(problem?.detail, response.status)

    recordClientDiagnostic(problem?.requestId, response.status)
~~~

Calls such as `considerSafeRetry` represent an **illustrative workflow**, not a rule to retry every 503. Specifically, the client must evaluate the HTTP method, idempotency key, operation side effects, and server policy.

**Display example:** On `INVALID_ORDER_INPUT`, the client attaches "Quantity must be greater than 0" to the quantity field and displays a summary banner. On `DEPENDENCY_UNAVAILABLE`, the client displays "Service temporarily disrupted" with appropriate retry guidance, instead of exposing infrastructure errors.

### Message Localization

An API can use the `Accept-Language` header or an agreed language configuration to return `title/detail/errors[].message` in Vietnamese or English. However, **`code`, `type`, `status`, and the meaning of `pointer` do not change with language**. A system may choose to return only English messages and let clients translate via `code`; that is also a valid contract if clearly published. Avoid letting clients branch on `detail === "Invalid order"`.

## 8. Describing with OpenAPI to Keep the Contract Testable

To ensure independent teams share the same error contract, define reusable schemas and attach responses to each operation in the API documentation. Abbreviated OpenAPI 3.1 example:

~~~yaml
openapi: 3.1.0
info:
  title: Order Integration API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Create an order
      responses:
        "201":
          description: Order created
        "422":
          $ref: "#/components/responses/InvalidOrderInput"
        "503":
          $ref: "#/components/responses/ServiceUnavailable"
components:
  schemas:
    FieldError:
      type: object
      required: [pointer, code, message]
      properties:
        pointer:
          type: string
          description: JSON Pointer targeting the request body
        code:
          type: string
          example: MUST_BE_POSITIVE
        message:
          type: string
    Problem:
      type: object
      description: Problem Details convention with extensions for this API
      required: [type, title, status, code, requestId]
      properties:
        type:
          type: string
          description: URI identifying the error type
        title:
          type: string
        status:
          type: integer
          minimum: 400
          maximum: 599
        detail:
          type: string
        instance:
          type: string
        code:
          type: string
        requestId:
          type: string
        errors:
          type: array
          items:
            $ref: "#/components/schemas/FieldError"
  responses:
    InvalidOrderInput:
      description: Invalid order creation input
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
    ServiceUnavailable:
      description: Service temporarily unavailable
      headers:
        Retry-After:
          description: Suggested wait duration before retrying, if available
          schema:
            type: string
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
~~~

This is a **sample contract**, and does not yet declare every possible operation and response. In real projects, each endpoint must declare appropriate statuses and dedicated examples, and may use specialized schemas or tighter constraints per `code`. `required` in this schema is **a rule of the illustrative API**, not a mandatory requirement from RFC 9457.

## 9. Testing and Managing Changes to the Error Contract

When two systems are deployed independently, even a small change to an error response can break live clients. Contract tests should cover:

| Test Case | What to Verify |
| --- | --- |
| Invalid order input | HTTP status, `Content-Type`, `code`, `errors[].pointer`, and `errors[].code` match documentation |
| Missing token | Returns 401 and appropriate HTTP challenge; does not mistakenly return 403 |
| Insufficient permission | Returns 403 or 404 consistently per security policy |
| State conflict | Returns 409 and stable business code; does not degrade into 500 |
| Dependent service disruption | Returns appropriate 5xx; message contains no internal information |
| New error code, new JSON extension field | Older clients still read known fields and apply default handling |
| Response language change | Client logic still works because it does not depend on `detail` |
| Unexpected error | Includes `requestId`, log is traceable, no stack trace leaked |

Rules for maintaining compatibility:

1. **Adding optional fields** is usually safer than deleting or renaming fields that clients read; verify whether old clients tolerate unknown fields.
2. **Do not change the meaning of a published error code.** Switching a code from "fix data" to "retryable" can cause clients to behave incorrectly.
3. When changing the HTTP status or error classification of a case, evaluate whether it constitutes a **breaking contract change** for existing clients.
4. Ensure errors emitted by the API, framework, gateway, and authentication service follow the same conventions wherever controllable; publish fallback behavior when infrastructure emits a different format.
5. Monitor metrics by status and `code` to spot schema integration errors, permission issues, rate limits, and dependency outages; do not log sensitive payloads indiscriminately.

## 10. Practical Checklist

Before publishing an endpoint, designers can review:

- [ ] Actual HTTP status accurately reflects the outcome; failures are not wrapped in 200.
- [ ] Every error with a body uses a consistent media type and schema, such as `application/problem+json`.
- [ ] `type/code` have stable names and semantics, registered in the error catalog.
- [ ] `title/detail` are written for human readers and not used by clients as branching keys.
- [ ] Data errors include field paths and violation codes clear enough for clients to highlight form fields.
- [ ] Trace IDs are present without leaking credentials, stack traces, SQL, or another party's data.
- [ ] Relevant HTTP headers such as `WWW-Authenticate` and `Retry-After` are returned when appropriate.
- [ ] Clients handle unknown codes, empty bodies, or errors not matching the expected format.
- [ ] OpenAPI documentation, examples, and contract tests all describe the exact same error structure.
- [ ] Retry policies for write operations account for idempotency and the possibility that the request already completed.

## 11. Conclusion

Designing errors as part of the communication contract means **machines can decide actions via stable statuses and error codes**, **users understand and fix issues through clear messages**, and **operations staff can trace incidents via safe identifiers**. Using Problem Details as a foundation and standardizing error codes, HTTP headers, per-field errors, and compatibility rules makes integration APIs easier to adopt, more reliable, and easier to evolve across versions.

**References:** RFC 9457 (Problem Details for HTTP APIs), RFC 9110 (HTTP Semantics), RFC 6901 (JSON Pointer), RFC 6585 (Additional HTTP Status Codes, including 429), OpenAPI Specification 3.1.
