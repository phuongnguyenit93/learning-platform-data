# Consistent error envelope

A secure API needs an error contract just as consistent as its success response contract. When a request fails, the client needs to know whether it was rejected due to invalid data, missing authentication, insufficient permissions, a state conflict, rate limits, or a temporary service error. If each endpoint returns a different structure, clients struggle to handle errors properly; if error responses contain stack traces, SQL statements, internal service names, or sensitive data, the system inadvertently opens another information leakage channel.

An **error envelope** is a standardized response structure for errors. It provides stable fields for clients to classify and handle errors while keeping detailed technical information in internal logs. A well-designed envelope unifies how errors are represented across endpoints, uses semantically accurate HTTP status codes, includes machine-readable error codes, provides a correlation ID for lookup, and discloses only information the caller is permitted to know.

For HTTP APIs, RFC 9457 Problem Details (`application/problem+json`) can serve as the foundation. APIs can add extension members such as `code`, `traceId`, or a list of validation errors, provided the schema is published and kept stable.

## 1. Why is a unified error envelope needed?

Suppose the same validation error causes different endpoints to return different structures:

```json
{ "error": "Invalid input" }
```

```json
{ "message": "quantity must be positive", "status": 400 }
```

```json
{ "success": false, "errors": [{ "field": "quantity" }] }
```

Clients must write custom logic for each endpoint and can easily miss cases. An SDK cannot easily determine which field holds the error code, which field is merely a user-facing message, and when retrying is appropriate.

A unified error envelope helps:

- Clients and SDKs classify errors using status codes and stable error codes.
- UIs display appropriate messages without parsing exception strings.
- Clients know which errors require fixing the request, which require re-authenticating, and which can be retried.
- Support and operations look up requests using a correlation/trace ID.
- Gateways, backends, and services return errors following one consistent contract.
- APIs avoid placing implementation details or sensitive data into responses.

An envelope only standardizes how errors are expressed. It does not replace authorization, validation, logging, or incident response mechanisms.

## 2. Choose RFC 9457 Problem Details as the foundation

RFC 9457 defines the Problem Details format for HTTP APIs. Responses typically use the `application/problem+json` media type and include standard members:

| Member | Meaning | Notes |
|---|---|---|
| `type` | URI identifying the problem type | Should be stable; may point to documentation explaining the error |
| `title` | Short summary of the problem type | Should not change per occurrence unnecessarily |
| `status` | HTTP status code described in the body | Must be consistent with the actual HTTP response status code |
| `detail` | Explanation of the specific occurrence | Must contain only content safe to send to the caller |
| `instance` | URI-reference identifying the specific occurrence | Do not place secrets or sensitive data here |

Standard members may be omitted depending on the case. When `type` is absent, it defaults to `about:blank`; `title` is then typically the short phrase corresponding to the status. RFC 9457 also allows extension members so APIs can include their own structured data.

Example validation error response:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Request validation failed",
  "status": 422,
  "detail": "One or more fields do not satisfy the request rules.",
  "instance": "/api/v1/orders",
  "code": "VALIDATION_FAILED",
  "traceId": "01JQ7N8W6M5Y4K3P2R1S0T9U8V",
  "errors": [
    {
      "pointer": "/items/0/quantity",
      "code": "must_be_positive",
      "message": "Quantity must be greater than zero."
    }
  ]
}
```

`code`, `traceId`, and `errors` in the example are API-defined extension members, not mandatory RFC 9457 members. Document them in OpenAPI or the API contract. Do not use ad-hoc extensions where each endpoint invents different field names.

## 3. Distinguish HTTP status from application error code

HTTP status codes describe the request outcome at the protocol level. Application error codes describe the specific business cause more precisely.

For example, several different errors can share `409 Conflict`:

- `ORDER_ALREADY_CANCELLED`
- `DUPLICATE_EXTERNAL_REFERENCE`
- `INVENTORY_RESERVATION_CONFLICT`

Clients can use the status for general handling and `code` to decide detailed behavior. Do not embed error codes into the `title` string or force clients to parse `detail`.

Error codes should be:

- Stable across API versions within the published contract scope.
- Machine-readable, such as `ORDER_STATE_CONFLICT`.
- Free of secret information, internal IDs, or attacker-controlled content.
- Documented with their meaning, status, retryability, and client handling guidance.
- Independent of Java exception names or database structure.

Avoid returning class names such as `DataIntegrityViolationException` or SQL codes as application error codes. Those are implementation details that can change and can disclose internal information.

## 4. Envelope conventions across the entire API

A practical convention might include these fields:

| Field | Required by internal contract? | Purpose |
|---|---|---|
| `type` | Yes | Identify problem type |
| `title` | Yes | Summarize the error |
| `status` | Yes | Repeat the HTTP status in the body |
| `detail` | Depends on error | Safe explanation for the caller |
| `instance` | Depends on contract | Identify the specific error occurrence |
| `code` | Recommended | Stable code for the client |
| `traceId` | Recommended | Internal log/trace lookup |
| `errors` | Validation errors only | List of errors per field/parameter |

Not every error must include `errors`. An authentication error does not need a field list; a system error must not return `exception`, `stackTrace`, or `sql`.

Clearly specify:

- Error media type is `application/problem+json`.
- Field names, data types, absence/null rules, and length limits.
- Error codes and their corresponding status codes.
- Language of `title`, `detail`, and `errors[].message`.
- How clients pass `traceId` when contacting support.
- Which extension members are allowed for each error category.

Do not return a success-like envelope such as `{ "success": false }` with HTTP `200 OK` for all errors. Clients, proxies, caches, monitoring, and retry logic rely on the actual HTTP status code. The body cannot override the semantics of the status line.

## 5. Choose semantically accurate HTTP status codes

Status codes should reflect the cause at the HTTP level and be applied consistently:

| Status | When to use | Example |
|---|---|---|
| `400 Bad Request` | Malformed syntax or unparseable request | Broken JSON, malformed query |
| `401 Unauthorized` | Missing or invalid credentials | Missing, expired, or invalidly signed bearer token |
| `403 Forbidden` | Authenticated but not permitted | Lacks functional permission or denied by policy |
| `404 Not Found` | Resource not found or intentionally concealed | ID does not exist; out-of-scope object per policy |
| `405 Method Not Allowed` | Method unsupported on resource | Sending `DELETE` to a route supporting only `GET` |
| `406 Not Acceptable` | Cannot produce representation accepted by client | Client accepts only an unsupported media type |
| `409 Conflict` | Conflicts with current state | Order already cancelled or duplicate reference |
| `412 Precondition Failed` | Request precondition not met | `If-Match` does not match current ETag |
| `413 Content Too Large` | Request body exceeds limit | Upload too large |
| `415 Unsupported Media Type` | Unsupported Content-Type | Sending XML to a JSON-only endpoint |
| `422 Unprocessable Content` | Valid syntax, yet content violates processing rules | Negative quantity or business-invalid field |
| `429 Too Many Requests` | Rate limit or contracted quota exceeded | Calling API too fast or quota exhausted |
| `500 Internal Server Error` | Unexpected server error | Unhandled exception |
| `502 Bad Gateway` | Gateway received invalid response from upstream | Backend returned protocol-invalid response |
| `503 Service Unavailable` | Service temporarily unavailable | Maintenance or overload |
| `504 Gateway Timeout` | Gateway did not receive timely response from upstream | Backend timed out |

Some APIs use `400` for validation errors instead of `422`. What matters is choosing a clear convention, publishing it in the contract, and applying it consistently. Do not use `200` for business errors merely to avoid exception handling.

### 401 and 403 are not the same

`401` relates to authentication: the client must supply valid credentials. The response usually requires a `WWW-Authenticate` header matching the authentication scheme used. `403` means the server understands the identity yet refuses the action. Do not return detailed information that helps attackers infer roles, policies, or sensitive resources.

### 404 can be used to conceal objects

In some systems, returning `404` for objects outside the caller's scope prevents disclosing whether the object exists. If adopting this approach, apply it consistently and avoid letting bodies, timing, or metadata reveal differences.

## 6. Do not let the body contradict the HTTP response

If the status line is `HTTP/1.1 403 Forbidden`, the `status` member inside Problem Details must also be `403`. Do not return a body with `status: 200` merely because a middleware layer constructed the envelope before the gateway altered the status.

Gateways, reverse proxies, and applications must coordinate to keep status and body synchronized. If a gateway blocks a request before it reaches the backend, the gateway should also use the same error contract or a compatible one. Do not let the backend return `application/problem+json` while the gateway returns unexpected HTML or plain text for the same error group.

When an upstream service already returns a valid Problem Details payload, the gateway may forward it in a controlled manner if the contract and trust boundary permit. Never blindly forward upstream bodies containing stack traces, hostnames, tokens, or internal data. For infrastructure errors, the gateway should generate a safe public error and record details in internal logs.

## 7. Design structured validation errors

Validation errors typically need to indicate which field or parameter is invalid so the client can fix the request. Use an extension list with a stable schema:

```json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Request validation failed",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "pointer": "/customer/email",
      "code": "invalid_format",
      "message": "Enter a valid email address."
    },
    {
      "pointer": "/items/0/quantity",
      "code": "must_be_positive",
      "message": "Quantity must be greater than zero."
    }
  ]
}
```

`pointer` can use JSON Pointer to reference a field in a JSON body. For query/path parameters, `location` and `name` can be used, such as `{ "location": "query", "name": "page", "code": "must_be_non_negative" }`. Do not mix both representations without documenting the schema.

Validation responses should not echo back the full invalid value submitted by the client. For example, do not return passwords, tokens, card numbers, or personal data in `rejectedValue`. Messages should guide correction without revealing sensitive internal rules or values stored in the system.

A request with many errors can return at most a capped number of errors to avoid oversized responses. If needed, group errors by field or return only the first errors in a deterministic order. Do not let a large body produce hundreds of thousands of error entries.

## 8. Error codes must be independent of internal exceptions

Do not put raw library exception names or messages into responses. Map internal exceptions to public API errors:

| Internal exception/condition | Public error code | HTTP |
|---|---|---:|
| JSON parser failure | `MALFORMED_REQUEST` | 400 |
| Invalid token | `AUTHENTICATION_REQUIRED` | 401 |
| Policy denial | `ACCESS_DENIED` | 403 |
| Object not found in scope | `RESOURCE_NOT_FOUND` | 404 |
| Optimistic lock conflict | `RESOURCE_VERSION_CONFLICT` | 409 |
| Validation failure | `VALIDATION_FAILED` | 422 |
| Quota exhausted | `QUOTA_EXCEEDED` | 429 |
| Dependency timeout | `DEPENDENCY_TIMEOUT` | 504 or status fitting service role |
| Unexpected exception | `INTERNAL_ERROR` | 500 |

Mapping must be based on known error types and context, not solely on message strings. A `DataIntegrityViolationException` might be an expected duplicate-data error, yet it could also be a constraint error caused by a bug. Do not turn every database exception into `409` without distinguishing the cause.

## 9. Do not disclose internal information in error responses

Error responses are API output and are subject to the same output filtering principles as successful responses. Do not send clients:

- Stack traces, class names, Java packages, or framework names.
- SQL queries, table/column names, constraints, and database details.
- File paths, deployment directories, hostnames, internal IPs, or service topology.
- Access tokens, API keys, cookies, session IDs, or secrets.
- Downstream exception contents containing sensitive data.
- Full payloads, passwords, card numbers, MFA codes, or unnecessary personal data.
- Policy details that could help attackers probe permissions or bypass controls.

Example unsafe response:

```json
{
  "error": "org.springframework.dao.DataIntegrityViolationException",
  "message": "duplicate key value violates unique constraint users_email_key",
  "sql": "insert into users ...",
  "stackTrace": "at com.company.user.UserRepository.save(...) ..."
}
```

Safer response:

```json
{
  "type": "https://api.example.com/problems/conflict",
  "title": "Resource conflict",
  "status": 409,
  "code": "EMAIL_ALREADY_REGISTERED",
  "detail": "An account with this email address already exists.",
  "traceId": "01JQ7N8W6M5Y4K3P2R1S0T9U8V"
}
```

The second message still requires reviewing enumeration policy. For login or registration endpoints, confirming an email already exists can facilitate account enumeration; depending on the threat model, the API can return a more generic message.

## 10. Separate public information from internal information

An exception can contain details useful for developers that are unsafe for callers. Separate the two streams:

| Channel | Appropriate content |
|---|---|
| HTTP error response | Status, problem type, error code, safe message, trace ID |
| Application logs | Exception, stack trace, dependency, controlled technical cause |
| Security audit | Actor, action, resource, policy decision, timestamp, and correlation ID |
| Metrics | Normalized error code/status, route template, service, and latency |
| Traces | Error span, dependency, timing, and secret-filtered metadata |

Do not log raw request bodies or full headers merely to preserve context. When logging payloads is required for investigation, mask sensitive data and apply appropriate access controls and retention. Internal logs are also assets that must be protected.

## 11. Correlation IDs and trace IDs

Clients need an identifier to provide to support when encountering an error. `traceId` or `requestId` connects the response to internal logs and distributed traces. This identifier should be an opaque value containing no usernames, emails, tenant secrets, or sensitive business meaning.

Key principles:

- A trusted gateway or service generates a request ID if the request lacks a valid one.
- If accepting client-sent IDs, enforce length/character limits, normalize them, and prevent log injection.
- Use W3C Trace Context (`traceparent`) when tracing across multiple services.
- Do not use correlation IDs as credentials, session IDs, or proof of authorization.
- Return the same trace ID in response headers and the error envelope if the contract specifies.
- Record the ID in structured logs for fast lookup.

Example:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
X-Request-Id: 01JQ7N8W6M5Y4K3P2R1S0T9U8V

{
  "type": "https://api.example.com/problems/internal-error",
  "title": "Internal Server Error",
  "status": 500,
  "code": "INTERNAL_ERROR",
  "detail": "The request could not be completed.",
  "traceId": "01JQ7N8W6M5Y4K3P2R1S0T9U8V"
}
```

Clients give the trace ID to support; only authorized personnel can look up the corresponding logs and internal details.

## 12. Localization and message presentation

`title` and `detail` are intended for humans, whereas `type` and `code` are intended for machines. Clients must not rely on the `detail` string to drive logic because its text can be localized or refined.

If the API supports multiple languages, specify how language selection works via `Accept-Language` and how cache variation is reflected. Error codes must remain unchanged across languages. Example:

```json
{
  "status": 422,
  "code": "VALIDATION_FAILED",
  "title": "Dữ liệu gửi lên chưa hợp lệ",
  "detail": "Vui lòng kiểm tra các trường được liệt kê trong errors."
}
```

Do not translate or alter error codes by language. If responses are cached per language, configure `Vary: Accept-Language` and an appropriate cache policy. For errors containing personal data or authentication details, `Cache-Control: no-store` should typically be used.

## 13. Retry guidance and HTTP headers to preserve

Clients need to distinguish retryable errors from errors requiring changes to the request or permissions. Not every `5xx` error is safe to retry if the operation has side effects and lacks idempotency.

| Situation | Guidance for clients |
|---|---|
| `400`, `422` | Fix the request; do not retry unchanged |
| `401` | Refresh or supply valid credentials per the authentication scheme |
| `403` | Do not retry automatically; requires appropriate permissions or support workflow |
| `404` | Check the URI/ID or access scope per contract |
| `409` | Fetch latest state or resolve the business conflict |
| `412` | Obtain a fresh representation/ETag before retrying |
| `429` | Respect `Retry-After` and published limits |
| `502`, `503`, `504` | May retry with backoff if the operation is safe/idempotent or uses an idempotency key |
| `500` | Do not retry continuously; use backoff and the trace ID if the contract allows |

Preserve protocol-meaningful headers:

- `WWW-Authenticate` for authentication challenges on `401`.
- `Allow` on `405`.
- `Retry-After` when a retry time can be indicated.
- RateLimit headers per contract on `429`.
- `ETag` or version metadata when supporting conditional requests.

Do not place the contents of these headers only in the JSON body. Clients, proxies, and HTTP libraries read them from response headers.

## 14. Handling errors from downstream services

In multi-service architectures, errors can originate in dependencies. Do not forward a downstream error body verbatim to clients if it contains hostnames, stack traces, internal codes, or data from another trust boundary.

Gateways or intermediary services must:

1. Classify downstream errors: timeout, unavailable, invalid response, business rejection, or inter-service authentication failure.
2. Map them to public status codes and error codes fitting the current API's role.
3. Propagate trace/correlation context to link spans.
4. Preserve allowed public business errors when specified by the contract and after filtering their content.
5. Never expose credentials, internal URLs, cluster names, private IPs, or raw upstream bodies.
6. Never turn timeout errors into validation errors or `400`s that mislead clients into needlessly editing requests.

For example, if `orders-api` calls `inventory-service` and the dependency times out, the API can return `503` or `504` depending on architecture and contract. The body can use `DEPENDENCY_UNAVAILABLE` or `DEPENDENCY_TIMEOUT`; the internal service name stays in logs/traces and does not need to be sent to clients.

## 15. Implementation example with Spring Boot 3 and ProblemDetail

Spring Framework 6/Spring Boot 3 supports `ProblemDetail` for RFC 9457. A `@RestControllerAdvice` can map exceptions into a unified structure.

Example business error:

```java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(OrderStateConflictException.class)
    public ResponseEntity<ProblemDetail> handleOrderConflict(
            OrderStateConflictException ex,
            HttpServletRequest request) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT,
            "The order cannot be changed in its current state."
        );
        problem.setType(URI.create(
            "https://api.example.com/problems/order-state-conflict"));
        problem.setTitle("Order state conflict");
        problem.setInstance(URI.create(request.getRequestURI()));
        problem.setProperty("code", "ORDER_STATE_CONFLICT");
        problem.setProperty("traceId", currentTraceId());

        return ResponseEntity.status(HttpStatus.CONFLICT)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(problem);
    }
}
```

This is illustrative code; appropriate Spring imports and dependencies are required. `currentTraceId()` integrates with the application's tracing/MDC rather than reading sensitive or arbitrary trace IDs from the body. `request.getRequestURI()` should be used for `instance` only if the URI contains no query string or sensitive data; it can be replaced with a server-generated opaque occurrence URI.

### Handling validation errors

```java
@ExceptionHandler(MethodArgumentNotValidException.class)
public ResponseEntity<ProblemDetail> handleValidation(
        MethodArgumentNotValidException ex) {

    List<Map<String, String>> errors = ex.getBindingResult()
        .getFieldErrors()
        .stream()
        .map(error -> Map.of(
            "field", error.getField(),
            "code", "invalid_value",
            "message", "The supplied value is invalid."
        ))
        .toList();

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.UNPROCESSABLE_ENTITY,
        "One or more fields do not satisfy the request rules."
    );
    problem.setType(URI.create(
        "https://api.example.com/problems/validation-error"));
    problem.setTitle("Request validation failed");
    problem.setProperty("code", "VALIDATION_FAILED");
    problem.setProperty("traceId", currentTraceId());
    problem.setProperty("errors", errors);

    return ResponseEntity.unprocessableEntity()
        .contentType(MediaType.APPLICATION_PROBLEM_JSON)
        .body(problem);
}
```

Do not put `error.getRejectedValue()` into the response because it could be a password, token, or personal data. In real systems, map validator codes to stable error codes instead of using one generic code for all errors. If the API uses `400` for validation, use that status consistently with the contract.

### Handling unexpected errors

```java
@ExceptionHandler(Exception.class)
public ResponseEntity<ProblemDetail> handleUnexpected(
        Exception ex,
        HttpServletRequest request) {

    String traceId = currentTraceId();
    log.error("Unhandled API error; traceId={}", traceId, ex);

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.INTERNAL_SERVER_ERROR,
        "The request could not be completed."
    );
    problem.setType(URI.create(
        "https://api.example.com/problems/internal-error"));
    problem.setTitle("Internal Server Error");
    problem.setInstance(URI.create("/problems/" + traceId));
    problem.setProperty("code", "INTERNAL_ERROR");
    problem.setProperty("traceId", traceId);

    return ResponseEntity.internalServerError()
        .contentType(MediaType.APPLICATION_PROBLEM_JSON)
        .body(problem);
}
```

Internal logs retain the exception and stack trace; the response contains only safe information. In real implementations, ensure exception handlers do not swallow framework exceptions that need dedicated handling, do not log the same exception multiple times, and do not leave `traceId` empty when tracing is active.

## 16. Errors raised before the controller in Spring Security

Not every error passes through `@RestControllerAdvice`. Authentication filters, authorization filters, servlet containers, reverse proxies, or gateways can reject requests before the controller is invoked.

With Spring Security, configure `AuthenticationEntryPoint` for `401` responses and `AccessDeniedHandler` for `403` responses following the same error contract. Also check whether CSRF, CORS, request size, unsupported method, and gateway errors are normalized consistently.

If you configure only `@RestControllerAdvice`, responses from security filters may still return default bodies or HTML, making the API inconsistent. Test both requests blocked before the controller and requests that enter the controller before throwing exceptions.

## 17. API Gateways and edge-layer errors

Gateways can generate errors when routes do not exist, tokens are invalid, rate limits are exceeded, upstreams time out, or requests exceed size limits. If the backend uses Problem Details while the gateway returns a different JSON format, clients still have to handle multiple formats.

Align the following:

- Gateway and backend use the same naming convention for `type`, `code`, `traceId`, and error schema.
- Gateway generates a trace ID or forwards validated trace context.
- Gateway-originated errors use distinct types/codes rather than masquerading as backend business errors.
- Do not forward stack traces or raw error bodies from upstreams.
- Protocol status codes and headers are preserved properly.
- Health checks and infrastructure errors do not expose internal topology.

## 18. Error envelopes in other protocols

Not all APIs use HTTP JSON. If the system uses gRPC, GraphQL, or WebSockets, map errors using each protocol's native mechanism while keeping the same internal taxonomy.

| Protocol | Error mechanism | What to unify |
|---|---|---|
| REST/HTTP | Status codes and Problem Details | Status, type, code, trace ID, validation errors |
| gRPC | Status codes and status details/trailers | Map internal errors to canonical statuses; never put secrets into details |
| GraphQL | `errors` array and `extensions` | Stable error codes; no stack traces; handle partial data per contract |
| WebSocket | Application error messages or close codes | Clear message schema, error codes, and connection close behavior |
| Message API | Dead-letter, negative acknowledgment, or error events | Distinguish retryable errors, poison messages, and business errors |

Do not force every protocol into an identical JSON body. Unify the taxonomy, disclosure level, and traceability, then represent them according to each protocol's standard.

## 19. Testing the error contract

Tests must verify HTTP status, media type, body schema, headers, and prohibited content.

| Test category | Test cases |
|---|---|
| Schema | Errors have exact `type`, `title`, `status`, `code`, and `traceId` per contract |
| Status | Body `status` matches actual HTTP status |
| Validation | Includes field/parameter error list; no sensitive rejected values |
| Authentication | `401` includes appropriate `WWW-Authenticate` and consistent envelope |
| Authorization | `403` or `404` per policy; does not disclose out-of-scope objects |
| Method/media | `405` preserves `Allow`; `415`/`406` return appropriate errors |
| Rate/quota | `429` preserves `Retry-After` and limit metadata per contract |
| Unexpected error | `500` has no stack trace, SQL, hostname, or class name |
| Gateway | Route, rate-limit, and upstream timeout errors follow the published schema |
| Localization | `code` stays unchanged when `title/detail` changes language |
| Correlation | `traceId` in body/header matches logs/traces and cannot act as a credential |
| Caching | Sensitive errors are not cached unintentionally |

Example check using Spring MockMvc:

```java
mockMvc.perform(post("/api/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"items\":[{\"quantity\":0}]}"))
    .andExpect(status().isUnprocessableEntity())
    .andExpect(content().contentTypeCompatibleWith(
        MediaType.APPLICATION_PROBLEM_JSON))
    .andExpect(jsonPath("$.type").value(
        "https://api.example.com/problems/validation-error"))
    .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"))
    .andExpect(jsonPath("$.errors").isArray())
    .andExpect(jsonPath("$.stackTrace").doesNotExist());
```

Real tests must configure the application's actual validation, security filters, and exception handlers. Contract tests across gateways and backends help detect schema drift when a service changes.

## 20. Versioning and backward compatibility of the error contract

Clients can depend on error codes and the `errors` structure. Therefore, changes to the error envelope must be managed just like API contract changes.

Typically, you can:

- Add optional extension members that older clients can ignore.
- Preserve the meaning and spelling of published error codes.
- Avoid changing an error's status code in ways that alter retry behavior without compatibility review.
- Avoid silently changing field data types or turning optional fields into required ones.
- Deprecate old error codes per versioning policy and notify clients.
- Use OpenAPI schemas and contract tests to detect unintended changes.

Clients should ignore unknown extension members rather than failing to parse the entire response, provided the contract permits it. Servers should likewise avoid removing fields or changing semantics without a migration path.

## 21. Checklist for designing a consistent error envelope

- [ ] All HTTP errors use a unified media type and schema, such as `application/problem+json`.
- [ ] `type`, `title`, `status`, `detail`, and `instance` are used with proper RFC 9457 semantics.
- [ ] Body `status` matches the HTTP status line.
- [ ] Application error codes are stable, machine-readable, and independent of internal exceptions.
- [ ] Validation errors are clearly structured, count-limited, and do not echo sensitive data.
- [ ] `401`, `403`, `404`, `409`, `422`, `429`, and `5xx` are mapped per published conventions.
- [ ] Protocol headers such as `WWW-Authenticate`, `Allow`, and `Retry-After` are preserved properly.
- [ ] Responses contain no stack traces, SQL, hostnames, tokens, secrets, or infrastructure details.
- [ ] Trace/correlation IDs support internal lookup without containing personal data or acting as credentials.
- [ ] Logs, audits, metrics, and traces retain controlled internal details.
- [ ] Gateways, security filters, controllers, and downstream mappings adhere to the contract.
- [ ] Retry guidance distinguishes retryable errors from errors requiring request/permission fixes.
- [ ] The error contract is documented in OpenAPI and tested for backward compatibility.

## Conclusion

A consistent error envelope helps APIs return errors that are structured, easy to handle, and safe. Use semantically accurate HTTP statuses, RFC 9457 Problem Details, stable application error codes, and trace IDs so clients and operations teams understand what happened. Validation errors must pinpoint fields per schema without echoing secrets; internal errors must be logged in a controlled manner rather than putting stack traces or infrastructure details into responses. When gateways, security filters, and backends all comply with a tested and versioned contract, clients can handle errors consistently without increasing information disclosure risks.
