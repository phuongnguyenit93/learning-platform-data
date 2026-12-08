# Consistent Status Codes Aligned with Security Outcomes

HTTP status codes are part of the API contract. They tell the client whether a request succeeded, requires authentication, was denied, is invalid, conflicts with current state, or is temporarily unable to be processed. In `SECURITY_API_SECURITY` design, status codes also directly affect how clients retry, how systems log incidents, and how much information an API reveals about resources.

A well-protected API requires security designed per endpoint, data object, and business flow. Consequently, HTTP outcomes must accurately reflect authentication, authorization, validation, and resource-abuse controls. Returning `200 OK` for a denied action, mixing up `401` and `403`, or leaking resource existence through inconsistent `404` responses weakens the contract and can introduce additional risk.

## 1. Status Codes Are Part of the Security Boundary

Clients typically rely on status codes to decide what to do next:

- Upon receiving `401`, the client may prompt the user to log in or refresh credentials.
- Upon receiving `403`, the client understands the current identity is not allowed to perform the action.
- Upon receiving `404`, the client may stop accessing the resource or display a not-found state.
- Upon receiving `409`, the client may reload the latest state and ask the user to resolve the conflict.
- Upon receiving `429` or `503`, the client may wait before retrying.
- Upon receiving `5xx`, operations teams need to investigate server-side or dependency errors.

If an API returns the wrong code, clients may retry unauthorized operations, skip authentication handling, display inaccurate data, or trigger unintended side effects. Status codes do not replace authorization, validation, or rate limiting; they must faithfully reflect the decisions of those controls.

Request evaluation should follow a deliberate order:

1. Determine whether the route and method exist and are supported.
2. Authenticate identity and verify credential validity.
3. Determine tenant scope, actor, and referenced resources.
4. Check object-, action-, and field-level permissions.
5. Validate structure, input data, and workflow preconditions.
6. Execute the operation and return a status code matching the actual outcome.

The exact execution order may vary depending on framework and information-hiding policy. For example, an API may intentionally return `404` for out-of-scope resources to avoid disclosing their existence. What matters is that endpoints of the same type apply a consistent convention.

## 2. Distinguishing 401, 403, and 404

These three codes are the most frequently confused in authenticated and authorized APIs.

| Status | Meaning | Common Scenarios |
|---|---|---|
| `401 Unauthorized` | Request lacks valid credentials or credentials are not accepted | No token sent, expired token, invalid token signature |
| `403 Forbidden` | Server understands the request identity but denies the action per policy | Logged-in user lacks permission to approve invoices |
| `404 Not Found` | Resource not found or out-of-scope resource intentionally concealed | Non-existent ID or object caller is not allowed to know about |

The name `Unauthorized` for `401` can be misleading. In HTTP semantics, it is an authentication-related response: the client needs to supply valid authentication credentials. `403 Forbidden` is appropriate when the server has identified the actor, but the actor is not permitted to perform the action.

### 2.1. When to Return 401

Use `401` when a request lacks required credentials or supplies invalid credentials, such as:

- No access token on an endpoint requiring login.
- Expired token, invalid signature, wrong issuer/audience, or revoked token.
- Invalid API key or unacceptable authentication credentials.
- Credentials that do not satisfy the authentication scheme required by the endpoint.

With HTTP authentication, a `401` response should include a `WWW-Authenticate` header indicating the appropriate authentication scheme. For example, an API using Bearer tokens might return:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Content-Type: application/problem+json
Cache-Control: no-store
```

Do not include the received token, secret keys, signature verification details, or sensitive internal causes in the response. A message such as `Authentication required` or `The access token is invalid or expired` is usually sufficient for clients. If the API uses OAuth 2.0 Bearer Tokens, follow the protocol's error conventions; for example, an invalid token typically results in `401`, while a valid token lacking required scopes may result in `403` with an appropriate challenge.

### 2.2. When to Return 403

Use `403` when the identity is authenticated, but policy forbids the action. Examples:

- A standard user calling an administrative endpoint.
- A support agent who can read invoices attempting to issue a refund.
- An actor attempting to modify `role`, `balance`, or `verifiedAt` fields.
- An approver attempting to approve a transaction they created themselves, violating separation of duties.
- A valid service identity lacking permission to call a target service function.

Example:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store
```

The response can state `You are not allowed to perform this action`. Do not expose internal role names, policy expressions, other users' permission lists, or IAM configuration details that the client does not need to know.

Do not return `401` simply because an actor lacks permissions. If a client interprets `401` as a prompt to re-authenticate, it may repeat login flows even though its credentials are completely valid. This creates a poor user experience and unnecessary load on the authentication system.

### 2.3. When to Use 404 to Conceal Objects

In Broken Object Level Authorization (BOLA) flaws, a client can swap IDs to enumerate other users' resources. If an API returns `403` for existing IDs and `404` for non-existent IDs, an attacker can distinguish the two cases and gather intelligence about system data.

A common policy is to return the same `404 Not Found` for both cases:

- The object does not exist.
- The object exists, but the actor is not permitted to know about or access it.

Example:

```http
GET /api/invoices/8b1f...

HTTP/1.1 404 Not Found
Content-Type: application/problem+json
```

This concealment policy suits private resources such as invoices, personal profiles, orders, or internal files. However, not every endpoint needs concealment. For administrative functions or resources whose existence is already public, `403` may be clearer and more appropriate.

When choosing `404` for concealment, maintain consistency between non-existent and out-of-scope objects across:

- Status code and response structure.
- Error messages and headers that might leak information.
- Processing flows, queries, and side effects.
- Reasonable response timings, avoiding large discrepancies that could serve as an enumeration oracle.

It is not possible to guarantee identical timing across both branches in every system. Avoid glaring differences, skip unnecessary queries or secondary operations, and test endpoints holding sensitive data for enumeration signals.

## 3. Status Codes for Request Validation and Formatting

Input errors should be categorized so clients know whether to fix the request content or change how it is transmitted.

| Status | When to Use | Example |
|---|---|---|
| `400 Bad Request` | Malformed syntax or unparseable request | Corrupted JSON, malformed query parameter |
| `413 Content Too Large` | Body exceeds allowed size limit | Oversized upload request |
| `415 Unsupported Media Type` | Content-Type not supported by the endpoint | Sending XML to a JSON-only endpoint |
| `422 Unprocessable Content` | Valid syntax, but data violates processing rules | Invalid email format, end date before start date |

An API may choose `400` for many validation errors according to its published contract. If separating `400` for syntax errors and `422` for semantic errors, apply that convention uniformly across the entire API. Do not let the same error return `400` in one place and `422` in another just because requests pass through different controllers.

Example of a syntactically valid JSON request whose values violate rules:

```http
POST /api/reservations
Content-Type: application/json

{
  "startDate": "2026-12-20",
  "endDate": "2026-12-10"
}
```

The response can be `422 Unprocessable Content` indicating that the `endDate` field needs adjustment. Do not echo back the entire payload if it contains personal information, tokens, private notes, or sensitive data.

### 3.1. Validation Must Not Replace Authorization

A structurally valid request can still be unauthorized. For example, `tenantId` may be a valid UUID that the actor is not allowed to select; `ownerId` may exist outside the caller's scope; `role` may be a valid enum value that the user is not allowed to change.

Distinguish clearly:

- Malformed data or general rule violations: typically `400` or `422` per contract.
- Data referencing an out-of-scope object: apply `403` or `404` policy to protect the object.
- Field is type-valid but actor lacks write permission: `403`, or reject the whole request per field-level policy.
- Current state prohibits the operation: typically `409`.

Do not use `422` to mask every security error. If an actor submits `role: ADMIN` and the system returns a validation error `role is not editable`, the response might inadvertently reveal privileged fields or allow schema probing. Explicitly define whether the API ignores disallowed fields, rejects the entire request, or returns a permission error; that choice must be consistent and must not leak internal information.

## 4. Status Codes for State Conflicts and Update Preconditions

### 4.1. 409 Conflict

`409 Conflict` is appropriate when a request is valid but cannot be completed because it conflicts with the resource's current state or business rules.

Examples:

- Approving an already cancelled invoice.
- Paying for an already paid order.
- Creating a username or business code already in use, if the contract models this as a resource conflict.
- Reusing the same idempotency key with a payload different from the original request.
- Two concurrent operations attempting to transition a resource into incompatible states.

Example response:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "State conflict",
  "status": 409,
  "detail": "The invoice cannot be approved in its current state."
}
```

Only disclose the current state if the actor is permitted to know that information. If a resource is concealed under a BOLA policy, do not use `409` in a way that reveals the object exists.

### 4.2. 412 Precondition Failed and 428 Precondition Required

When an API supports conditional updates, `ETag` and `If-Match` help prevent overwriting newer changes:

```http
GET /api/invoices/4812
```

```http
HTTP/1.1 200 OK
ETag: "invoice-v7"
```

The client sends the version it read when updating:

```http
PATCH /api/invoices/4812
If-Match: "invoice-v7"
Content-Type: application/json

{
  "memo": "Updated note"
}
```

If the resource has already changed to another version, the server returns `412 Precondition Failed`. If the API requires clients to supply a precondition and the client omits it, it can return `428 Precondition Required`. These two codes help clients distinguish data version conflicts from requests missing update preconditions.

ETags do not replace authorization. The server must still verify the actor has permission on the object and field before writing. For sensitive resources, ensure ETags do not become an information disclosure channel or enable improper caching.

## 5. Status Codes for Methods, Content, and Resources

Several codes help clients recognize improper API usage:

- `404 Not Found`: route or resource not found, or object concealed per policy.
- `405 Method Not Allowed`: route exists, but does not support the submitted HTTP method. The response should include an `Allow` header listing supported methods.
- `406 Not Acceptable`: the server cannot produce a representation matching the media types in `Accept`, if the API performs content negotiation.
- `415 Unsupported Media Type`: submitted body format is not supported.
- `413 Content Too Large`: request size exceeds limits.

Size limits are part of resource protection. For instance, an upload API should limit file size, total request size, batch item count, and JSON nesting depth. Returning `413` for oversized requests signals clients to reduce payload size. Do not buffer the entire body into memory before checking limits; enforce limits early at the gateway, web server, and appropriate application layers.

Do not return `405` simply because an actor lacks permission. A supported method that the actor is not permitted to invoke is usually `403` or `404` per concealment policy. `405` describes endpoint capabilities, not caller permissions.

## 6. Status Codes for Rate Limits and Service Disruptions

### 6.1. 429 Too Many Requests

Use `429` when a client or actor exceeds applied rate or quantity limits. Examples:

- Too many login or OTP verification attempts.
- Calling a search API too rapidly.
- Creating too many resources within a time window.
- Exceeding export or upload quotas.
- Attempting a sensitive operation too many times.

The response can include `Retry-After` to indicate when or how long the client should wait before resending:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store
```

Do not disclose detailed anti-abuse thresholds if that information helps attackers tune evasion behavior. Legitimate clients only need to know the request was rate-limited and when they can try again. For login or OTP flows, avoid differing responses that reveal whether an account exists.

Rate limits can be applied per IP, API key, user, tenant, route, or action type. Do not rely solely on IP, as many legitimate users may share NAT while attackers can distribute traffic across sources. For sensitive actions, combine quotas, concurrency limits, cooldowns, and business controls.

### 6.2. Distinguishing 429 and 503

`429` indicates the request was throttled by client/actor policy or quota. `503 Service Unavailable` indicates the service is temporarily unable to handle requests due to overload, maintenance, or an unavailable dependency.

| Scenario | Appropriate Status |
|---|---|
| A user exceeds their API rate limit | `429` |
| A tenant exhausts its contractual quota | `429` or a clearly specified business error; keep one uniform convention |
| The API is under maintenance or experiencing system-wide overload | `503` |
| A dependency is unresponsive and the API cannot complete the request | Typically `503`, depending on the dependency's role |
| Gateway receives an invalid response from upstream | `502 Bad Gateway` |
| Gateway times out waiting for upstream | `504 Gateway Timeout` |

`Retry-After` may be sent with `503` if the server knows when clients should try again. Clients must not retry infinitely or immediately in lockstep; use exponential backoff, jitter, and attempt caps. For operations with side effects, only retry when idempotency or duplicate-prevention controls are in place.

## 7. Using 2xx Faithfully to Match Actual Outcomes

The `2xx` class indicates the request was processed successfully according to the method's semantics:

| Status | Common Meaning | Example |
|---|---|---|
| `200 OK` | Request succeeded with a representation or result | Reading a resource, updating with a returned body |
| `201 Created` | Resource created | Creating a new invoice; typically includes `Location` |
| `202 Accepted` | Request accepted for processing, work not yet complete | Starting an asynchronous export |
| `204 No Content` | Succeeded with no response body | Successful deletion or update returning no data |

Do not return `200 OK` with a body like `{ "success": false }` for authentication, authorization, or validation failures. Doing so breaks the HTTP contract and misleads clients and monitoring into thinking the request succeeded. Use the proper status code and a stable error schema.

With `202 Accepted`, make clear that acceptance for processing does not mean completion. You can return the operation resource URL in `Location` or the body. When a client polls that operation resource, the polling endpoint must still enforce authorization on the job, output data, and corresponding tenant. Never allow a job ID to act as a bearer secret replacing authorization.

`204 No Content` must not include a response body. If an operation was denied or skipped due to invalid state, do not return `204` simply to avoid explaining the error.

## 8. Standardizing Error Structures

Endpoints should use a consistent error format so clients can handle errors without parsing multiple schemas. A common choice is Problem Details for HTTP APIs (`application/problem+json`). Example:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
```

```json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Request validation failed",
  "status": 422,
  "detail": "One or more fields are invalid.",
  "instance": "/api/reservations",
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "field": "endDate",
      "code": "DATE_ORDER_INVALID",
      "message": "End date must be after start date."
    }
  ],
  "traceId": "01J..."
}
```

Standard properties typically include `type`, `title`, `status`, `detail`, and `instance`. An API may add extensions such as `code`, `errors`, or `traceId` for client and operational convenience. Extensions must have stable, documented meanings.

### 8.1. Safety Rules for Error Bodies

- `status` in the body must match the HTTP status on the response.
- `title` and `code` should be stable so clients can handle errors programmatically rather than matching prose text.
- `detail` must only disclose information the caller is permitted to know.
- Validation errors should only identify the field and rule to fix; never echo secrets submitted by the client.
- Never return stack traces, SQL queries, internal table/column names, filesystem paths, secrets, tokens, or raw exception messages.
- `instance` should not include query strings or sensitive client-supplied data.
- `traceId` is a log lookup identifier, not a credential, and must never grant access.
- Error responses containing personal or private data should carry appropriate cache headers, usually `Cache-Control: no-store`.

Do not let frameworks or reverse proxies return HTML error pages while the rest of the API returns JSON. Errors triggered before the request reaches the application—such as oversized bodies or nonexistent routes—must also be configured to return formats and headers conforming to the API contract.

## 9. Designing a Unified Error Mapping Table

Before implementation, agree on a mapping table between internal outcomes and HTTP status codes. Example:

| System Outcome | Suggested HTTP Status | Security Notes |
|---|---|---|
| Missing or invalid credentials | `401` | Include appropriate `WWW-Authenticate`; do not reveal token details |
| Authenticated actor lacks action/field permission | `403` | Only use when disclosing object existence is acceptable |
| Object not found or needs concealment | `404` | Do not distinguish absent objects from out-of-scope objects |
| Malformed request syntax | `400` | Do not echo sensitive payloads |
| Syntactically valid data violating rules | `422` | Safe field-level messages |
| Workflow or resource state conflict | `409` | Only reveal state if the actor is permitted to know it |
| `If-Match` condition no longer holds | `412` | Supports concurrent update handling |
| Required precondition missing | `428` | State the condition the client needs to send |
| Unsupported method | `405` | Include `Allow` |
| Unsupported Content-Type | `415` | Do not parse the body using a fallback format |
| Body too large | `413` | Enforce early to protect resources |
| Rate limit/quota exceeded | `429` | May include `Retry-After` |
| Service temporarily unavailable | `503` | May include `Retry-After`; avoid retry storms |
| Unexpected server error | `500` | Generic message; keep details in internal logs only |

This table is a starting convention, not a rigid mechanical mapping for every product. API owners must explicitly decide how specialized errors are handled and enforce them uniformly across controllers, services, gateways, and API documentation.

## 10. Implementation in an API Application

### 10.1. Decoupling Business Errors from HTTP Responses

Services should express outcomes or errors in business terms. The HTTP layer is responsible for mapping them to status codes and response schemas. This prevents individual services from returning inconsistent codes for the same error.

Illustrative example:

```java
public class InvoiceService {
    public Invoice getInvoice(UUID id, CurrentUser actor) {
        Invoice invoice = repository
            .findByIdAndTenantId(id, actor.tenantId())
            .orElseThrow(InvoiceNotFoundException::new);

        authorization.requireCanRead(actor, invoice);
        return invoice;
    }
}
```

If policy requires concealing out-of-scope objects, `InvoiceNotFoundException` can be used for both non-existent objects and objects the actor is not permitted to see. If the product chooses `403`, the service/policy should raise a distinct authorization exception. Do not let controllers perform ID checks differently from the service layer.

At the HTTP layer, a centralized exception handler can map errors:

```java
@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(InvoiceNotFoundException.class)
    ResponseEntity<ProblemDetail> handleNotFound() {
        ProblemDetail body = ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        body.setTitle("Resource not found");
        body.setDetail("The requested resource was not found.");
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .cacheControl(CacheControl.noStore())
            .body(body);
    }

    @ExceptionHandler(InvalidInvoiceStateException.class)
    ResponseEntity<ProblemDetail> handleConflict() {
        ProblemDetail body = ProblemDetail.forStatus(HttpStatus.CONFLICT);
        body.setTitle("State conflict");
        body.setDetail("The operation is not valid in the current state.");
        return ResponseEntity.status(HttpStatus.CONFLICT).body(body);
    }
}
```

This is a condensed example. Authentication errors are typically handled in the security filter chain via `AuthenticationEntryPoint`, and authorization errors via `AccessDeniedHandler`. Configure these components with the same Problem Details schema so requests blocked before reaching controllers still produce consistent responses. `@RestControllerAdvice` alone does not handle errors arising in filters, gateways, or web servers.

### 10.2. Never Use Status Codes to Replace Audit Logs

Status codes tell the client the protocol-level outcome. Security logs need to retain additional context for investigation:

- Resolved actor or service identity and tenant.
- Route, method, action, and resource type.
- Policy decision: allow, deny, or insufficient data to decide.
- Internal error code, correlation ID/trace ID, and timestamp.
- Rate limit bucket exceeded, if applicable, without exposing anti-abuse thresholds.

Never log access tokens, passwords, API keys, payment data, or full sensitive request bodies. Logs must also have read access controls, retention limits, and tamper protections. A `404` or `403` in a response does not explain the full internal reason; logs are where operational investigation details live.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Returning `200` for every response with `success=false` in the body | Clients, proxies, and monitoring misinterpret failures as successes | Use proper HTTP status codes |
| Using `401` for permission-denied errors | Clients prompt users to log in again despite valid tokens | Distinguish `401` and `403` |
| Returning `403` for any inaccessible object ID | Can leak that the object exists | Apply `404` concealment policy when appropriate |
| Returning `404` for both wrong routes and wrong methods | Clients cannot tell missing endpoints apart from unsupported methods | Use `405` when the route exists but the method is unsupported |
| Returning `500` for validation errors | Masks contract errors and triggers false operational alerts | Use `400`/`422` appropriately |
| Returning `400` for business state errors | Clients do not know a state conflict occurred | Use `409` when appropriate |
| Using `429` for system overload errors | Clients may apply the wrong retry policy | Distinguish client throttling from `503` service outages |
| Returning stack traces or exception messages | Leaks internal structure and details | Return safe responses; keep details in protected logs |
| Letting each controller define its own error schema | Clients must handle inconsistent variants | Standardize handlers and contracts |

Another common mistake is checking permissions after already triggering side effects—for example, writing to the database, sending an email, or calling a payment gateway before discovering the actor lacks authorization. At that point, returning `403` cannot undo the impact. Authorization must be evaluated before sensitive actions and within transactions or workflows that guarantee proper consistency.

## 12. Testing Consistency and Information Leakage

Status code testing must cover valid outcomes, permission denials, and error conditions. For each endpoint, build a test matrix across actors, objects, actions, fields, and states.

| Test Scenario | Expected Outcome |
|---|---|
| Missing token on an authenticated endpoint | `401` with an appropriate challenge |
| Expired or invalid-signature token | `401`; no token verification internals exposed |
| Authenticated user calling an unauthorized function | `403` or `404` per object policy |
| Non-existent ID vs. another user's ID | Indistinguishable responses if the endpoint uses concealment policy |
| Malformed JSON syntax | `400` |
| Valid JSON violating field rules | `422` or published validation convention |
| Invalid state transition | `409` |
| Stale ETag in `If-Match` | `412` |
| Unsupported HTTP method | `405` with `Allow` |
| Unsupported Content-Type | `415` |
| Oversized request body | `413` |
| Rate limit exceeded | `429` with appropriate retry guidance |
| Service temporarily unavailable | `503`, no sensitive dependency details leaked |
| Unexpected error | `500` with a generic message and trace ID |

Beyond status codes, verify that:

- Bodies share a uniform schema and `status` matches the HTTP status.
- `WWW-Authenticate`, `Allow`, `Retry-After`, `Content-Type`, and cache-control headers appear in the right cases.
- Responses contain no stack traces, tokens, SQL, restricted field data, or out-of-scope resource names.
- Denied branches perform no database writes, message publications, emails, or payment calls.
- Clients cannot exploit major body, header, or timing differences to enumerate sensitive objects.
- Retries after `429`, `503`, or timeouts do not cause duplicate side effects; sensitive operations enforce idempotency.
- Endpoints of the same type and API versions follow the same conventions.

Maintain contract tests for error responses, integration tests through security filters and controllers, and end-to-end tests at the gateway. Mapper unit tests alone are not enough to prove requests blocked at the authentication layer or reverse proxy return proper responses.

## 13. API Status Code Review Checklist

- [ ] `401` is used only for authentication/credential errors and includes an appropriate challenge.
- [ ] `403` indicates the actor is authenticated but lacks permission to perform the action.
- [ ] `404` object concealment policy is applied consistently without leaking resource existence via body, headers, or obvious timing differences.
- [ ] Syntax and validation errors are distinguished under a uniform `400`/`422` convention.
- [ ] Workflow conflicts and concurrent updates use `409`/`412` appropriately.
- [ ] `405`, `413`, and `415` accurately reflect method, size, and media type issues.
- [ ] `429` is used for client/quota limits; `503` is used for temporary service unavailability.
- [ ] `200`, `201`, `202`, and `204` accurately reflect operation completion status.
- [ ] Error bodies follow a stable schema without leaking stack traces, secrets, or unauthorized data.
- [ ] Authentication, retry, method, and cache headers are set appropriately.
- [ ] Security errors are logged sufficiently for investigation without recording sensitive data.
- [ ] Tests prove denied requests trigger no side effects and similar endpoints behave consistently.

Good status codes help clients and operations teams understand exactly what happened. When `401`, `403`, `404`, `409`, `422`, `429`, and other codes are used with proper semantics, backed by an explicit information-hiding policy and tested across all processing layers, the API becomes both easier to integrate and less prone to data leaks, improper retries, and unauthorized business processing.
