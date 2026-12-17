# Consistent Status Codes by Error Category

HTTP status codes are the first signal that clients, proxies, monitoring, and operators use to understand the outcome of a request. If the same business error returns `400` at one time, `404` at another, and `500` elsewhere, clients struggle to decide whether to fix the request, re-authenticate, retry, or report an error to the user. Monitoring also struggles to distinguish client errors, access-policy rejections, dependency outages, and internal bugs.

**Consistent status codes by error category** means mapping each defined application outcome category to an appropriate, stable HTTP status used uniformly across all endpoints. Status codes must reflect protocol semantics; response bodies provide machine-readable error codes and safe information for handling. Internal details such as stack traces, SQL, class names, hostnames, tokens, or sensitive data must not be placed in responses.

Within the input/output security control module, error mapping is also a security boundary. Parse, validation, authentication, authorization, conflict, rate-limit, and dependency errors must be categorized before logging or returning a response. Never let arbitrary exceptions decide status codes via an unpredictable default handler.

## 1. Status Codes Are Part of the API Contract

HTTP status codes belong to groups with distinct meanings:

| Group | General Meaning | Typical Client Handling |
|---|---|---|
| `2xx` | Request processed successfully | Read representation or confirm operation |
| `3xx` | Redirection needed or possible | Handle `Location` and redirect policy |
| `4xx` | Request cannot be processed as sent due to request, identity, permission, or resource state issues | Fix request, authenticate, check permissions, or wait for suitable conditions |
| `5xx` | Server or gateway could not complete request due to server/dependency failure | May retry per policy, report error, or switch to fallback |

Status codes are not the place for all business details. For example, `409 Conflict` indicates the request conflicts with the resource's current state; the response body can provide a specific error code such as `ORDER_ALREADY_CLOSED`. Clients should not have to parse natural-language sentences or stack traces to decide what action to take.

### 1.1. Do Not Return `200 OK` for Every Outcome

An API might return HTTP `200` with a body `{ "success": false }` for validation errors, permission errors, and server errors alike. This causes clients, caches, gateways, tracing, and monitoring to misinterpret outcomes. Retry tools may treat errors as successes; error-rate dashboards also fail to count accurately.

Use the corresponding HTTP status code, then use a stable error code in the body to distinguish details. For legacy protocols with custom contracts, document them clearly and plan migration; do not invent custom semantics that clients cannot anticipate.

### 1.2. The Same Error Category Must Share the Same Semantics

If two endpoints both encounter `UNAUTHENTICATED`, both should return compatible statuses and error response structures. Do not let controllers arbitrarily choose among `400`, `401`, and `403`. Define an error taxonomy at the application layer, then use a centralized mapper to translate domain/application errors into HTTP responses.

## 2. Status Code Mapping Table by Error Category

The following table provides a practical baseline for HTTP APIs. Endpoints may need adjustments for resource-specific semantics, but variations must be documented and consistent.

| Error Category | Typical Appropriate Status | Example |
|---|---|---|
| Malformed request syntax, unparseable JSON/XML, invalid header/request | `400 Bad Request` | JSON missing a brace, query parameter violating grammar |
| Unauthenticated or invalid credentials | `401 Unauthorized` | Missing/expired bearer token |
| Authenticated but insufficient permission | `403 Forbidden` | Principal lacks permission to edit document |
| Resource does not exist or not disclosed per policy | `404 Not Found` | ID not found within access scope |
| Method not supported by resource | `405 Method Not Allowed` | Calling `DELETE` on an endpoint supporting only `GET` |
| Representation unacceptable per negotiation | `406 Not Acceptable` | No response representation matches `Accept` |
| Conflict with current state | `409 Conflict` | Creating a duplicate unique-key resource or invalid state transition |
| Resource permanently gone | `410 Gone` | Endpoint/resource removed per contract |
| Precondition failed | `412 Precondition Failed` | `If-Match` does not match current ETag |
| Body exceeds limit | `413 Content Too Large` | Upload or JSON body too large |
| Media type unsupported by endpoint | `415 Unsupported Media Type` | Sending XML to an endpoint accepting only JSON |
| Content parseable but instruction semantically unprocessable | `422 Unprocessable Content` | Valid JSON where fields/values violate validation rules |
| Too many requests in a time window | `429 Too Many Requests` | Rate limit per principal or client |
| Unexpected application error | `500 Internal Server Error` | Bug, violated invariant, or unclassified error |
| Gateway received invalid response from upstream | `502 Bad Gateway` | Upstream closed connection or returned malformed protocol response |
| Service temporarily unavailable | `503 Service Unavailable` | Overload, maintenance, or essential dependency paused |
| Gateway did not receive timely response from upstream | `504 Gateway Timeout` | Upstream exceeded gateway timeout |

Do not treat this table as a substitute for understanding the endpoint. Choose statuses according to HTTP semantics and resource contracts, then keep the mapping stable across versions.

## 3. Distinguishing Commonly Confused 4xx Errors

### 3.1. `400 Bad Request`: Request Invalid at Basic Syntax or Structure Layer

Use `400` when the server cannot understand or process the request according to request-level grammar/contract. Examples:

- Malformed JSON/XML or unparseable body.
- Malformed headers or query parameters.
- Missing protocol/endpoint-level required fields if the API defines that as a request error.
- Invalid request target or encoding.

Do not use `400` for every error. If the media type is unsupported, `415` describes it more accurately. If the body parses cleanly but values cannot be processed per content semantics, `422` may fit better. If the principal lacks permission, return `403` or `404` per policy instead of `400`.

### 3.2. `401 Unauthorized` and `403 Forbidden`

The name `401 Unauthorized` is easily misunderstood: this status is used when a request lacks or has invalid credentials and requires authentication. A `401` response must include an appropriate `WWW-Authenticate` challenge matching the authentication scheme per HTTP semantics.

`403 Forbidden` is used when the server understands the request but refuses to fulfill it because the authenticated principal lacks permission. Do not ask the client to sign in again if re-authenticating cannot resolve the permission issue.

Examples:

- Missing bearer token or expired token: `401`.
- Valid token lacking `document:write` scope: `403`.
- Authenticated user not belonging to the resource-owning tenant: can return `404` if policy hides resource existence; if the resource is known and only permission is missing, `403` is usually clearer.

Do not expose excessive information about resources or internal permissions in responses. Whether returning `403` or `404`, the body should use a stable error code and safe message.

### 3.3. `404 Not Found` and `405 Method Not Allowed`

`404` indicates the server cannot find a matching representation/resource or chooses not to disclose its existence. `405` indicates the method is recognized but not supported by the resource. With `405`, the server must send an `Allow` header listing the supported methods.

Do not return `404` for every routing failure if the endpoint exists and the method is invalid. Conversely, if security policy intentionally hides cross-tenant resources, `404` may be used for both non-existent resources and resources the principal is not permitted to know about.

### 3.4. `409 Conflict` and `412 Precondition Failed`

`409` describes a conflict with the current state of the resource or operation. For example, a client tries to transition a closed order into processing, or create an already existing username.

`412` is appropriate when a request carries an HTTP precondition such as `If-Match` or `If-Unmodified-Since` that evaluates to false. For example, a client sends an outdated ETag when updating a newer version of a resource.

If the API uses optimistic concurrency with ETags, use `If-Match` and return `412` when the precondition fails. If the API does not use HTTP preconditions yet business state forbids the operation, `409` is usually clearer.

### 3.5. `422 Unprocessable Content` and Validation

`422` fits when the server understands the content type and request syntax, yet cannot process the content per its semantics. For example, JSON parses cleanly, but `startDate` is later than `endDate`, quantity exceeds a quota, or a combination of fields is invalid.

Some APIs choose to return `400` for all validation errors to simplify the contract. That is acceptable if documented and applied consistently. Do not mix the two conventions across endpoints without justification.

Do not return unnecessary internal validator details or schema implementations. Filtered field errors may be returned, such as `field`, `code`, and a safe guidance message; avoid echoing full input or secrets.

## 4. Distinguishing 5xx Errors and Dependency Errors

### 4.1. `500 Internal Server Error`

Use `500` for unexpected errors that the server cannot classify more accurately. Examples include bugs, violated invariants, unhandled exceptions, or response serialization failures.

Do not pass raw exception messages into responses. Clients only need a public error code and correlation ID. Internal logs may contain controlled stack traces, but must not record passwords, tokens, cookies, sensitive raw bodies, or unnecessary personal data.

### 4.2. `502 Bad Gateway`

A gateway or reverse proxy returns `502` when receiving an invalid or unusable response from an upstream. For example, the upstream resets the connection, sends malformed protocol data, or fails to complete a handshake as expected by the gateway.

If an application directly calls an in-process or downstream dependency, that failure can map to `500`, `503`, or a business status depending on the contract. Do not automatically use `502` at every layer merely because another service was involved; `502` carries gateway semantics.

### 4.3. `503 Service Unavailable`

Use `503` when the server is temporarily unable to serve requests, such as during maintenance, overload, or when an essential dependency is unavailable. Include `Retry-After` if the server knows an appropriate time or duration for the client to retry.

Do not return `503` for business or validation errors. Clients may retry and generate extra load if the status is misused. If a non-essential dependency fails yet the request can still complete partially per contract, handle it with an appropriate fallback rather than automatically returning `503`.

### 4.4. `504 Gateway Timeout`

`504` is a timeout when a gateway/proxy does not receive a timely response from an upstream. Timeouts at an application server not acting as a gateway may need different mappings per the API contract. Regardless of status, a timeout does not prove the upstream operation did not occur: a client retrying a write operation can create duplicates without an idempotency strategy.

## 5. Structured, Stable Error Responses

The status code indicates the outcome category; the response body needs a stable schema so clients can handle details. A standard choice is Problem Details for HTTP APIs (RFC 9457), commonly using media type `application/problem+json`.

Validation response example:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
```

```json
{
  "type": "https://api.example.test/problems/validation-error",
  "title": "Request content is not valid",
  "status": 422,
  "detail": "One or more fields do not satisfy the request rules.",
  "instance": "/v1/orders",
  "code": "VALIDATION_FAILED",
  "requestId": "8b6c4a34-3e30-4a87-b9e8-4b4f0d5e3d11",
  "errors": [
    { "field": "quantity", "code": "OUT_OF_RANGE" }
  ]
}
```

The `type`, `title`, `status`, `detail`, and `instance` fields are standard Problem Details members; `code`, `requestId`, and `errors` are API-defined extensions. `detail` should not contain stack traces, SQL, internal paths, or raw input. `requestId` must be generated/validated per internal policy and never used as a credential.

### 5.1. Do Not Let the Body Contradict the Status Line

If the HTTP response is `422`, the `status` field in Problem Details must also be `422`. Never return HTTP `200` with a body `status: 500`, or HTTP `500` with a body stating the request was invalid. Clients, caches, and monitoring must observe the same outcome.

### 5.2. Stable Error Codes, Mutable Messages

Clients should rely on `code` values like `VALIDATION_FAILED`, `UNAUTHENTICATED`, `RESOURCE_CONFLICT`, or `RATE_LIMITED`, not on prose wording that may be translated or edited. Error codes must be documented and never reused for a different meaning.

User-facing messages may vary by language. Internal operational messages may be more detailed, but must appear only in protected logs/traces.

### 5.3. Do Not Echo Dangerous Data

When returning validation errors, do not reflect full input into `detail` or `errors`. A field may contain passwords, tokens, HTML, newlines, or very large payloads. Return only allowlisted field names, error codes, and necessary corrective guidance. If a value must be displayed, apply context-appropriate client encoding and bound its length.

## 6. Headers Accompanying Status Codes

Certain statuses require or commonly need additional headers:

| Status | Header | Purpose |
|---:|---|---|
| `401` | `WWW-Authenticate` | Indicates appropriate authentication challenge/scheme |
| `405` | `Allow` | Lists methods supported by the resource |
| `412` | `ETag`/precondition metadata if appropriate | Helps clients fetch the latest version and perform controlled retries |
| `429` | `Retry-After` when determinable | Suggests when the client can try again |
| `503` | `Retry-After` when appropriate | Indicates expected duration of temporary service pause |
| Error responses in general | `Content-Type: application/problem+json` | Declares Problem Details format |

Do not send retry headers for every error. `Retry-After` must align with the rate-limit window or expected service recovery time. If clients retry too early, the system may remain overloaded.

## 7. Centralized Error Mapping in the Application

Do not let every controller write `res.status(...)` for every exception. Define error types at the application/domain layer, then map them centrally to HTTP.

TypeScript example:

```ts
type AppErrorCode =
  | 'INVALID_REQUEST'
  | 'UNAUTHENTICATED'
  | 'FORBIDDEN'
  | 'NOT_FOUND'
  | 'CONFLICT'
  | 'PRECONDITION_FAILED'
  | 'UNPROCESSABLE_CONTENT'
  | 'RATE_LIMITED'
  | 'DEPENDENCY_UNAVAILABLE'
  | 'INTERNAL_ERROR';

type ErrorMapping = {
  status: number;
  publicCode: string;
  title: string;
};

const errorMappings: Record<AppErrorCode, ErrorMapping> = {
  INVALID_REQUEST: { status: 400, publicCode: 'INVALID_REQUEST', title: 'Bad request' },
  UNAUTHENTICATED: { status: 401, publicCode: 'UNAUTHENTICATED', title: 'Authentication required' },
  FORBIDDEN: { status: 403, publicCode: 'FORBIDDEN', title: 'Forbidden' },
  NOT_FOUND: { status: 404, publicCode: 'NOT_FOUND', title: 'Not found' },
  CONFLICT: { status: 409, publicCode: 'CONFLICT', title: 'Conflict' },
  PRECONDITION_FAILED: { status: 412, publicCode: 'PRECONDITION_FAILED', title: 'Precondition failed' },
  UNPROCESSABLE_CONTENT: { status: 422, publicCode: 'UNPROCESSABLE_CONTENT', title: 'Unprocessable content' },
  RATE_LIMITED: { status: 429, publicCode: 'RATE_LIMITED', title: 'Too many requests' },
  DEPENDENCY_UNAVAILABLE: { status: 503, publicCode: 'DEPENDENCY_UNAVAILABLE', title: 'Service unavailable' },
  INTERNAL_ERROR: { status: 500, publicCode: 'INTERNAL_ERROR', title: 'Internal server error' }
};

function toProblemDetails(error: AppError, requestId: string) {
  const mapping = errorMappings[error.code] ?? errorMappings.INTERNAL_ERROR;
  return {
    type: `https://api.example.test/problems/${mapping.publicCode.toLowerCase()}`,
    title: mapping.title,
    status: mapping.status,
    code: mapping.publicCode,
    requestId
  };
}
```

This is a simplified example. In a real application, the response builder must set `Content-Type` and required headers such as `WWW-Authenticate` for `401`, `Allow` for `405`, and `Retry-After` when appropriate. Never place arbitrary `error.message` or `error.stack` into the body. Unrecognized errors must fall back to `500` and be logged internally.

### 7.1. Keep Domain Errors HTTP-Independent

The domain layer should not depend directly on status codes. For example, the domain may raise `OrderAlreadyClosed`; the HTTP adapter maps it to `409`. If the same logic is invoked from a message consumer, CLI, or background job, it does not need to simulate an HTTP response.

Decoupling domain errors from transports keeps mappings consistent across REST, GraphQL adapters, webhooks, and internal APIs. Each transport may still have its own semantics, but must define a clear contract.

## 8. Do Not Leak Resources or Internal Details via Status Codes

Status codes can also disclose information. For example, returning `403` for an existing ID and `404` for a non-existent ID can help an attacker enumerate resources. If policy requires hiding cross-tenant resource existence, return the same `404` for both cases and ensure processing time creates no noticeable difference if the threat model warrants it.

Guidelines:

- Do not return `500` with stack traces or database/parser messages.
- Do not use differing statuses to reveal whether an email is registered if the product must prevent account enumeration.
- Do not return role details, internal permissions, or tenant names in `403` errors.
- Do not echo tokens, cookies, passwords, raw XML/JSON, or XSS payloads in error bodies.
- Use safe request/correlation IDs to aid log lookup; IDs must not contain arbitrary input.
- Internal logs must enforce appropriate permissions, retention, and redaction.

It is not always necessary to disguise `403` as `404`. Choose based on the threat model and document it so clients understand the behavior. What matters is avoiding accidental information disclosure through unintended differences.

## 9. Retries, Idempotency, and Status Codes

Clients frequently use status codes to decide on retries. Incorrect mappings can cause duplicate operations or trigger retry storms.

| Outcome | Default Retry? | Notes |
|---|---|---|
| `400`, `401`, `403`, `404`, `405`, `415`, `422` | Usually no | Client must fix request, credentials, permissions, or endpoint |
| `409` | Not automatically | May need to read fresh state or resolve conflict |
| `412` | Not with old representation | Fetch new ETag/version and construct a new request |
| `429` | Conditional | Follow `Retry-After` and backoff |
| `500` | Conditional | Retry only safe/idempotent operations or with an idempotency key |
| `502`, `503`, `504` | Conditional | Exponential backoff, jitter, retry cap; writes require idempotency |

A timeout does not prove the server did not execute the operation. For instance, a client sends a payment command, the upstream processes it, but the gateway times out before receiving the response. Retrying without an idempotency key or deduplication mechanism can create a duplicate transaction.

Define idempotency per operation and principal; do not substitute request IDs or correlation IDs if semantics do not match. Response statuses must be consistent so clients can apply safe retry policies.

## 10. Testing the Status Code Contract

Every endpoint should have tests for the success path and key error categories. Check the status line, headers, error body, and side effects; do not merely assert that the response failed.

| Test Case | Expected Outcome | Additional Checks |
|---|---|---|
| Malformed JSON | `400` | Business service not invoked, no partial data written |
| Unsupported Content-Type | `415` | Response contains stable error code |
| Missing/expired credentials | `401` | Appropriate `WWW-Authenticate` present; no token leaked |
| Principal lacks permission | `403` or `404` per policy | No side effects; out-of-scope resources not disclosed |
| Resource does not exist | `404` | Matches resource-hiding policy semantics if applicable |
| Unsupported method | `405` | `Allow` header present |
| Body too large | `413` | Rejected early before buffering entire payload |
| Parseable body with invalid fields | `422` or published `400` policy | Body does not echo raw input; field errors allowlisted |
| State conflict | `409` | Resource does not transition to invalid state |
| ETag mismatch | `412` | Data not written; appropriate metadata returned if needed |
| Rate limit | `429` | `Retry-After` or rate-limit metadata per contract |
| Unexpected error | `500` | Generic response, internal log contains request ID |
| Dependency unavailable | `503`/`502` per role | Retry policy and circuit breaker active |
| Gateway timeout | `504` at gateway | Verify idempotency before retrying write operations |

### 10.1. Cross-Endpoint Contract Testing

Create a shared test suite for the error handler to verify all endpoints return the correct Problem Details schema, content type, error code, and status. A test matrix or OpenAPI response definitions can be used to compare implementation against contract.

When adding a new error code, update the mapping, API documentation, client handling, and monitoring classification. Never let a new controller invent a different response envelope from the rest of the API.

### 10.2. Monitoring and Alerting

Track 4xx rates by error code and endpoint to detect client regressions, credential issues, or probing. Track 5xx by service/dependency, latency, timeouts, and saturation. Do not lump all 4xx errors into server errors; likewise, do not ignore 5xx simply because the response body includes a business `code`.

Alerts should be based on rates, impact, and trends rather than a single status occurrence. For example, a spike in `401` may indicate token expiry after a deploy; a spike in `429` may reflect aggressive client retries; a spike in `502/504` may indicate a dependency or network issue.

## 11. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Returning `200` for all errors | Clients/monitoring misread failures as success | Use HTTP statuses with proper semantics |
| Using `400` for all errors | Fails to distinguish validation, auth, conflict, and dependency failures | Central error taxonomy and mapper |
| Confusing `401` and `403` | Clients refresh tokens or re-login unnecessarily | `401` for authentication; `403` for authorization |
| Inconsistent `404`/`403` responses | Resource enumeration or client confusion | Define masking per threat model |
| Using `500` for validation errors | Noisy monitoring, incorrect client retries | Use appropriate 4xx classification |
| Returning `500` with stack traces | Leaks paths, SQL, dependencies, and internal data | Safe Problem Details, separate logs |
| Omitting `WWW-Authenticate`/`Allow` | Responses lack required HTTP semantics | Set headers per status |
| Unconditionally retrying all `5xx` | Duplicate writes and retry storms | Backoff, jitter, timeout budget, and idempotency |
| Echoing raw requests in validation errors | XSS, log/data leakage, or oversized responses | Return filtered and bounded fields/codes |
| Per-controller custom mappings | Inconsistent statuses/error envelopes | Central error taxonomy and adapters |

## 12. Implementation Checklist

- [ ] Every error type has a stable internal/public error code and documented HTTP mapping.
- [ ] `400`, `401`, `403`, `404`, `405`, `409`, `412`, `413`, `415`, `422`, `429` are used per proper semantics.
- [ ] Internal and dependency errors are distinguished among `500`, `502`, `503`, `504` by server/gateway role.
- [ ] `401` includes `WWW-Authenticate`; `405` includes `Allow`; `Retry-After` is used when appropriate.
- [ ] Status line and `status` field in Problem Details never contradict each other.
- [ ] Error responses use a stable schema, machine-readable codes, and contain no stack traces/raw input/secrets.
- [ ] Unknown exceptions fall back safely to `500` and are logged internally.
- [ ] `403`/`404` policies protecting resource and tenant information are applied consistently.
- [ ] Client retries rely on statuses, backoff, and idempotency; timeouts are not assumed to mean an operation did not run.
- [ ] Domain/application errors are decoupled from HTTP adapters when multiple transports exist.
- [ ] Contract tests verify statuses, headers, bodies, and side effects across endpoints.
- [ ] Monitoring categorizes 4xx/5xx by endpoint, error code, and dependency.
- [ ] Logs include safe request IDs without recording tokens, cookies, passwords, or sensitive payloads.

Consistent status codes help clients understand whether to fix requests, authenticate, check permissions, resolve conflicts, or retry after an outage. Define an error taxonomy, map centrally according to HTTP semantics, return structured Problem Details, and protect internal information. When status, headers, error code, and side effects all reflect the same outcome, the API is easier to integrate, easier to operate, and less prone to unintended retries or information leaks.