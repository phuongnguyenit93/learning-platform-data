# Centralized and Tested Exception Mapping

## Goals and Scope

Applications often raise many types of exceptions across different layers: request parsers, validation, authentication, authorization, domain services, databases, message brokers, file processors, and external services. If each controller catches exceptions and builds its own responses, the same error can return different statuses and content across endpoints. One handler might return a stack trace, another a SQL message, and a third might turn an error into `200 OK`. These inconsistencies frustrate clients, leak internal information, and create uneven security handling paths.

Centralized exception mapping is the design of a single point at the protocol boundary to translate internal errors into public responses per the API contract. The mapping layer decides the status code, error code, schema, allowed headers, and permissible level of disclosure. Investigative details are written to controlled internal logs, linked to the response via a correlation ID.

This lesson belongs to the **Error handling** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain focuses on designing controls for untrusted data entering and leaving the application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, and JSON contexts, while preventing injection and data leakage via APIs, logs, and shells. Within exception mapping, error messages, field paths, exception details, and response headers are all outputs that must be controlled.

Core principles:

- Map errors at a centralized boundary; controllers/services do not craft arbitrary error responses.
- Classify errors using stable types or internal codes, never by searching strings inside exception messages.
- Expose only approved statuses, error codes, and details; never return stack traces, SQL, paths, hostnames, tokens, or raw input.
- Unrecognized errors must become generic server errors, never returning raw exceptions to clients.
- Preserve proper HTTP semantics and API contracts; do not collapse all errors into `400` or `200`.
- Test mappings, response schemas, headers, log redaction, and fallback paths.

## 1. Why Is Centralized Exception Mapping Needed?

A multi-layered application can raise errors from diverse sources. Each layer knows its technical details, yet should not unilaterally decide how errors are exposed publicly:

| Error Source | Internal Example | How the API Should Interpret It |
| --- | --- | --- |
| HTTP/parser | Malformed JSON, broken multipart, oversized body | Request invalid or too large. |
| Input validation | Wrong field type, missing required field, out-of-range value | Validation error with a stable code. |
| Authentication | Missing, expired, or invalid credentials | Authentication required or invalid credentials. |
| Authorization | Principal lacks permission for action/resource | Access denied, or 404 if policy hides existence. |
| Domain | Disallowed workflow state, revision conflict | Conflict or defined business error. |
| Persistence | Unique constraint, database unavailable, timeout | Controlled conflict or service unavailable depending on cause. |
| Upstream | External service returned error or failed to respond | Bad gateway, service unavailable, or gateway timeout. |
| Unexpected | Null dereference, bug, invariant violation | Generic internal server error. |

Centralized mapping helps:

- Maintain a uniform error schema across the entire API.
- Prevent internal exceptions from accidentally becoming response bodies.
- Ensure status codes and headers conform to HTTP semantics.
- Attach correlation IDs so support can look up details in logs.
- Update security policies in one place and test them systematically.
- Reduce duplicated try/catch blocks and prevent controllers from handling errors inconsistently.

Exception mapping does not replace validation, authorization, transactions, or retry policies. It only interprets an error that has already occurred at the response boundary; it does not make a failed operation safe if business logic already performed partial side effects.

## 2. Distinguishing Internal Exceptions from Public Error Contracts

An exception is a runtime representation of an error. It may contain class names, stack traces, SQL, file paths, upstream URLs, raw input, bucket names, or sensitive data. An API error contract is a structure intentionally designed for clients.

Do not serialize exceptions directly:

```ts
// Don't do this: the exception may contain internal details or secrets.
response.status(500).json(error);

// Don't do this: the message may come from drivers, libraries, or input.
response.status(400).json({ message: error.message });
```

Instead, the mapping builds a response DTO containing only allowlisted fields:

```json
{
  "type": "about:blank",
  "title": "Request could not be completed",
  "status": 422,
  "code": "validation_failed",
  "requestId": "req_7f2c9b"
}
```

This example uses the Problem Details format (`application/problem+json`). An API may use its own envelope, but the schema must be stable and must not depend directly on exception objects.

### 2.1. What May Be Exposed Publicly

Information generally appropriate for responses:

- HTTP status and stable error codes such as `validation_failed`, `access_denied`, or `resource_conflict`.
- Short, generic messages written specifically for API consumers.
- Allowlisted field paths and reason codes for validation errors.
- Guidance for fixing the request if it does not expose internal rules or sensitive data.
- Request/correlation ID for support lookup.
- Required standard headers such as `WWW-Authenticate`, `Allow`, or `Retry-After`.

### 2.2. What Must Not Be Exposed Publicly

- Stack traces, full exception classes, or local variables.
- SQL queries, internal table/column names, constraint names, or connection strings.
- Absolute paths, hostnames, internal IPs, bucket names, or network topology.
- Access tokens, refresh tokens, cookies, session IDs, passwords, API keys, or secrets.
- Raw request bodies, file contents, personal data, or full headers.
- Internal upstream URLs, response bodies from other services, or cloud metadata.
- Framework debug pages, dependency versions, or unnecessary build paths.

Do not put these details into `detail`, `message`, custom headers, or response trailers. Renaming a field from `stackTrace` to `debugInfo` does not make the data any safer.

## 3. Designing an Internal Error Taxonomy

Mapping is easy to test when the application has a clear set of internal errors. Use classes/types or error code enums defined within the application; never rely on exception message strings.

Example taxonomy:

| Internal Error Group | Illustrative Internal Code | Meaning |
| --- | --- | --- |
| Request syntax | `MalformedRequest` | Unable to parse request per contract. |
| Request size | `PayloadTooLarge` | Body or file exceeds limit. |
| Unsupported format | `UnsupportedMediaType` | Media type or format not supported. |
| Validation | `ValidationFailure` | Data parsed cleanly but violates schema/rules. |
| Authentication | `Unauthenticated` | Lacks valid credentials. |
| Authorization | `AccessDenied` | Principal is not permitted to perform the action. |
| Hidden resource | `ResourceNotVisible` | Policy forbids revealing whether the resource exists. |
| Domain conflict | `StateConflict` | Operation conflicts with current state. |
| Rate limit | `RateLimitExceeded` | Allowed quota/rate exceeded. |
| Dependency unavailable | `DependencyUnavailable` | Dependency temporarily unavailable. |
| Dependency timeout | `DependencyTimeout` | Dependency exceeded deadline. |
| Unexpected | Unrecognized exception | Unexpected error requiring internal investigation. |

Public error codes do not need to match internal class names. Maintain a separate mapping so classes can be refactored without breaking the API contract.

### 3.1. Use Strongly Typed Exceptions

TypeScript example:

```ts
type AppErrorCode =
  | "VALIDATION_FAILED"
  | "UNAUTHENTICATED"
  | "ACCESS_DENIED"
  | "RESOURCE_NOT_VISIBLE"
  | "STATE_CONFLICT"
  | "PAYLOAD_TOO_LARGE"
  | "UNSUPPORTED_MEDIA_TYPE"
  | "RATE_LIMITED"
  | "DEPENDENCY_UNAVAILABLE";

class AppError extends Error {
  constructor(
    public readonly code: AppErrorCode,
    public readonly safeDetails?: SafeValidationDetail[]
  ) {
    super(code);
    this.name = "AppError";
  }
}
```

`safeDetails` must be data validated against its own schema; never pass raw input or exception messages into it. In large systems, dedicated subclasses can enforce that each error category declares its required properties.

Do not allow lower layers to arbitrarily construct `AppError` with client-supplied status codes. The domain layer should emit typed business errors; the HTTP mapping layer is responsible for translating them into statuses.

### 3.2. Do Not Classify by Exception Message

Avoid:

```ts
if (error.message.includes("duplicate key")) {
  return response.status(409).end();
}
```

Messages can change across library versions, locales, or input data; attackers can sometimes influence message text. Use error types, allowlisted constraint codes, or database-driver-specific adapters. If the cause cannot be identified with certainty, map to a generic error and retain details in internal logs.

## 4. Mapping Table from Errors to HTTP Responses

Mapping must align with the API contract and HTTP semantics. A central table makes reviewing every branch straightforward:

| Internal Error | Suggested Status | Public Error Code | Notes |
| --- | ---: | --- | --- |
| Request malformed | 400 | `invalid_request` | Unable to parse request syntax or structure. |
| Payload too large | 413 | `request_too_large` | Stop reading/writing and clean up temporary resources. |
| Unsupported media type | 415 | `unsupported_media_type` | May state supported media types for the endpoint. |
| Validation failure | 400 or 422 | `validation_failed` | Choose consistently per the API contract. |
| Unauthenticated | 401 | `authentication_required` | Must include `WWW-Authenticate` challenge matching scheme. |
| Access denied | 403 | `access_denied` | Use when revealing resource existence is acceptable. |
| Resource not visible | 404 | `resource_not_found` | Use when policy requires hiding existence. |
| State conflict | 409 | `resource_conflict` | E.g., revision or workflow conflict. |
| Rate limit | 429 | `rate_limited` | May include `Retry-After` if appropriate. |
| Dependency unavailable | 503 | `service_unavailable` | Retry only when the operation is safe. |
| Dependency timeout at gateway | 504 | `upstream_timeout` | Do not mention hostname/upstream URL. |
| Invalid upstream response | 502 | `bad_gateway` | Public body contains no raw upstream response. |
| Unexpected exception | 500 | `internal_error` | Generic response with request ID. |

There is no single mandatory status for every domain error. For example, business quotas might use `409` or `413` depending on API semantics; what matters is documenting and applying it consistently. Do not map every database error to 409 or every exception to 400.

### 4.1. 401, 403, and 404

- `401 Unauthorized`: missing or lacking valid credentials; response must include an appropriate `WWW-Authenticate` challenge.
- `403 Forbidden`: principal is authenticated, yet policy denies the action; use when resource existence may be disclosed.
- `404 Not Found`: resource does not exist, or the server chooses not to reveal that a forbidden resource exists.

For private resources, `ResourceNotVisible` can map to 404 to prevent enumeration. That policy must be consistent across GET, update, delete, search, export, and download. Do not use 404 as a substitute for authorization; server-side permission checks must still run.

### 4.2. 400 vs. 422

The API must choose a clear convention:

- `400` can be used for invalid requests in general, including schema validation if that is the existing contract.
- `422` is commonly used when syntax/media type is understood yet content cannot be processed per API rules.

Do not let one endpoint use 400 and another use 422 for the same validation type without reason. Client SDKs, monitoring, and retry policies depend on a stable contract.

## 5. Central Exception Handler at the HTTP Boundary

The centralized handler should run after the framework parses the request and before the response is sent. It catches the exception, classifies it by type/code, creates a public error DTO, logs per policy, and returns a response with the proper media type.

Overview flow:

```text
Controller / route / middleware
            │
            ▼
       Exception thrown
            │
            ▼
Central exception mapper
    ┌───────┼───────────┐
    ▼       ▼           ▼
Classify  Safe DTO   Internal log
    │       │           │
    └───────┴───────────┘
            │
            ▼
HTTP status + headers + serialized body
```

The mapper should not contain business logic or query databases. It only interprets errors already produced at the appropriate layer. If further lookups are needed to determine permissions or resource state, that logic belongs in the service/authorization layer and must run before an exception reaches the mapper.

### 5.1. Centralized Mapping Example in TypeScript

```ts
type PublicError = {
  type: string;
  title: string;
  status: number;
  code: string;
  requestId: string;
  errors?: Array<{ field: string; reason: string }>;
};

function mapError(error: unknown, requestId: string) {
  if (error instanceof AppError) {
    switch (error.code) {
      case "VALIDATION_FAILED":
        return {
          status: 422,
          headers: {},
          body: {
            type: "about:blank",
            title: "Request validation failed",
            status: 422,
            code: "validation_failed",
            requestId,
            errors: mapSafeValidationDetails(error.safeDetails)
          } satisfies PublicError
        };

      case "UNAUTHENTICATED":
        return {
          status: 401,
          headers: { "WWW-Authenticate": 'Bearer realm="api"' },
          body: {
            type: "about:blank",
            title: "Authentication required",
            status: 401,
            code: "authentication_required",
            requestId
          } satisfies PublicError
        };

      case "ACCESS_DENIED":
        return publicProblem(403, "access_denied", requestId);
      case "RESOURCE_NOT_VISIBLE":
        return publicProblem(404, "resource_not_found", requestId);
      case "STATE_CONFLICT":
        return publicProblem(409, "resource_conflict", requestId);
      case "PAYLOAD_TOO_LARGE":
        return publicProblem(413, "request_too_large", requestId);
      case "UNSUPPORTED_MEDIA_TYPE":
        return publicProblem(415, "unsupported_media_type", requestId);
      case "RATE_LIMITED":
        return publicProblem(429, "rate_limited", requestId);
      case "DEPENDENCY_UNAVAILABLE":
        return publicProblem(503, "service_unavailable", requestId);
    }
  }

  return publicProblem(500, "internal_error", requestId);
}

function publicProblem(status: number, code: string, requestId: string) {
  const titles: Record<string, string> = {
    access_denied: "Access denied",
    resource_not_found: "Resource not found",
    resource_conflict: "Resource conflict",
    request_too_large: "Request is too large",
    unsupported_media_type: "Unsupported media type",
    rate_limited: "Too many requests",
    service_unavailable: "Service temporarily unavailable",
    internal_error: "Internal server error"
  };

  return {
    status,
    headers: {},
    body: {
      type: "about:blank",
      title: titles[code] ?? "Request could not be completed",
      status,
      code,
      requestId
    }
  };
}
```

This is a condensed example; production code needs exhaustive switches so TypeScript raises a compile error when a new error code lacks a mapping. `mapSafeValidationDetails` accepts only allowlisted field paths/reason codes and limits error counts and field path lengths. Never put raw values or `error.message` into the response.

### 5.2. Handler Sending Response and Logging Separately

```ts
async function centralErrorHandler(error, req, res, next) {
  if (res.headersSent) {
    return next(error);
  }

  const requestId = req.requestId;
  const mapped = mapError(error, requestId);

  logMappedFailure({
    requestId,
    route: req.route?.path ?? "unmatched",
    method: req.method,
    status: mapped.status,
    publicCode: mapped.body.code,
    internalCode: safeInternalCode(error)
  }, error);

  return res
    .status(mapped.status)
    .set("Cache-Control", "no-store")
    .set(mapped.headers)
    .type("application/problem+json")
    .json(mapped.body);
}
```

This snippet illustrates an Express-style middleware. `logMappedFailure` must use an allowlist logger schema, redaction, and length limits; `safeInternalCode` maps to a finite set of codes. Do not serialize entire requests or exception objects uncontrolled. If response headers have already been sent, you cannot replace them with error JSON; the framework must close the stream/connection safely and record the error.

### 5.3. Mapping Must Fail Closed

If an exception is unrecognized, the mapper must return a generic 500 response. Never fall back to `error.message`, `error.toString()`, or object serialization.

If the mapper itself throws an error, a minimal fallback handler is required that does not depend on the mapper or complex serializers. The fallback must not expose the second exception; it returns only status 500 and a generic error code if a response can still be sent.

## 6. Framework-Specific Mapping

Frameworks provide different extension points, yet the principles remain unchanged: one authoritative handler, an allowlisted public DTO, safe fallback, and testing through the real HTTP stack.

### 6.1. Express/Node.js

- Register error middleware after routes.
- Error middleware must have all four parameters `(err, req, res, next)` so the framework recognizes it.
- Check `res.headersSent`; never send a body twice.
- Use `next(err)` once a stream/response has started and let the framework/connection policy handle it.
- Do not enable development error handlers in production.
- JSON/multipart parser errors must be mapped through an adapter checking type/code; never return raw parser messages.

### 6.2. Spring Boot

In Spring, `@RestControllerAdvice` and `@ExceptionHandler` can centralize mapping exceptions to `ResponseEntity` or Problem Detail. Ensure:

- Map specific exceptions before general exceptions.
- Use custom-defined DTOs/Problem Details; never return `Throwable`.
- Handle validation exceptions using bounded field paths and error codes.
- Do not place raw `BindingResult` or sensitive rejected values into responses.
- Verify security filter chain behavior; some authentication/authorization errors happen before controller advice and require separate entry points/access-denied handlers sharing the same public error contract.

### 6.3. ASP.NET Core

In ASP.NET Core, use centralized exception-handling middleware and generate `ProblemDetails` via corresponding services/configuration. Ensure:

- Configure the exception handler for production and disable the developer exception page.
- Map exception types/codes explicitly to statuses and error codes.
- Do not put exception details into `ProblemDetails.Detail` for clients.
- Validation/model-binding errors must have a stable schema, with allowlisted field paths and reason codes.
- Authentication/authorization middleware must follow the same response convention as the exception handler.

### 6.4. Go HTTP Handlers

In Go, `net/http` does not use exceptions like some runtimes; handlers typically return errors or use middleware wrappers. Create a single `writeAPIError` helper and require handlers to pass internal errors to it. Avoid `http.Error(w, err.Error(), 500)` for arbitrary errors.

For panic recovery middleware, log internal details and return a generic 500 response if headers have not been sent. If a panic occurs after the response starts, close/abort the connection as supported by the server; never attempt to append another JSON document mid-body.

## 7. Validation Errors and User-Controlled Data

Validation errors are where raw input is most easily reflected by accident. For example, a validator may expose `value`, `rejectedValue`, the original object, or a message containing user-submitted strings.

Responses should return:

- Field paths from the defined schema.
- Finite reason codes such as `required`, `invalid_format`, `out_of_range`.
- Optionally static client-facing messages.
- Bounded maximum error counts and field path lengths.

Do not return:

- Raw rejected values.
- Internal regexes or full validation rules if those rules are sensitive information.
- Exception messages from parsers/validators.
- Internal class/property names or file paths.
- Unbounded error lists caused by requests containing thousands of fields.

Example response:

```json
{
  "type": "about:blank",
  "title": "Request validation failed",
  "status": 422,
  "code": "validation_failed",
  "requestId": "req_7f2c9b",
  "errors": [
    { "field": "email", "reason": "invalid_format" },
    { "field": "quantity", "reason": "out_of_range" }
  ]
}
```

A JSON serializer must generate the response; do not concatenate strings or HTML-escape the entire JSON. If the same error is rendered on an HTML page, templates must encode field paths/messages for the HTML context. A JSON error contract is not automatically safe when placed into the DOM via `innerHTML`.

## 8. Handling Database and Dependency Errors

Exceptions from databases or external services often carry technical details unsuitable for public exposure. Infrastructure-layer adapters are needed to translate recognized errors into typed application errors.

### 8.1. Databases

- Unique constraints: map to conflict only when the constraint corresponds to a public business rule.
- Foreign keys or other constraints: do not return table/constraint names; may map to validation/conflict or generic error depending on semantics.
- Connection unavailable: map to dependency unavailable/service unavailable.
- Query timeout: map per timeout policy; never disclose queries or database hosts.
- Permission/configuration errors: typically internal operational errors, not client request errors.

Do not map all SQL exceptions to 409. Never use substrings in driver messages to guess error types; use allowlisted error codes/constraint identifiers per database adapter.

### 8.2. Upstream Services

Do not return raw upstream response bodies or headers. External services may return HTML debug pages, stack traces, internal URLs, or personal data.

Adapters should:

- Classify timeouts, unavailability, invalid responses, and business rejections.
- Preserve internal/upstream statuses in controlled logs if needed.
- Select public statuses per gateway role and API contract.
- Bound upstream bodies/headers before parsing/logging.
- Never retry automatically if operations are non-idempotent or lack idempotency keys.

### 8.3. Retries Do Not Belong in Exception Mappers

The mapper should not perform retries itself. Retry policies belong in services/clients calling dependencies, where it is known whether an operation is safe to retry. Once retries are exhausted and the error persists, the mapper only interprets the final result. Do not turn timeouts into 500 if the contract calls for 503/504, nor promise clients they can safely retry when side effects are uncertain.

## 9. Logging, Correlation IDs, and Redaction

Public responses and internal logs serve different goals. Responses need minimal, stable information; logs need sufficient detail for investigation while remaining protected.

Structured logs should record:

- Request/correlation ID.
- Route template, method, and status.
- Public error code and mapped internal reason code.
- Exception class or stack trace in protected internal sinks, when needed.
- Allowlisted service/dependency identifier.
- Duration, retry count, and outcome.

Do not log passwords, tokens, cookies, secrets, raw file bytes, or full request bodies. Redact before serialization; bound message/field/stack trace sizes and neutralize control characters. Do not put raw exception messages into responses simply because logs already store them.

### 9.1. Correlation IDs

Correlation IDs help support look up errors without disclosing internal details. IDs must:

- Be server-generated or validated for grammar/length before accepting from a trusted proxy.
- Contain no PII, tokens, or permission-bearing info.
- Be attached to logs, traces, and responses under a uniform convention.
- Never be treated as session IDs or credentials.

Do not trust an arbitrary `X-Request-ID` header from the Internet as an identity. When accepting request IDs from an edge proxy, trust them only when the request originates from an authenticated proxy that overwrites client-supplied values.

### 9.2. Logging Failures

Do not let logger errors leak exceptions or cause recursive errors inside the error handler. Diagnostic logs can be best-effort while emitting metrics for dropped events. Mandatory audit/security events require dedicated durability/failure policies; never drop them silently simply because a logger encounters issues.

## 10. Content Negotiation and Output Encoding

Exception mapping typically produces JSON responses, yet the same error might be returned to browsers, API clients, or service-to-service consumers. Content negotiation must be bounded:

- Support only published media types, such as `application/problem+json` for APIs.
- Never reflect arbitrary `Accept` headers into `Content-Type`.
- For HTML endpoints, use fixed error pages/templates and encode all dynamic values.
- Do not include stack traces or raw exceptions in HTML comments, hidden fields, or bootstrap scripts.
- Set `Cache-Control: no-store` for responses containing authentication state, permissions, or sensitive data when appropriate.

Output encoding depends on the sink. A JSON serializer protects JSON syntax; it does not protect against a client putting error messages into `innerHTML`. HTML templates must encode for the HTML context. Header values must be set using header APIs and validated against CR/LF. Never use a single global escape function for all responses.

### 10.1. Safe Headers

Only the mapper/adapter should be allowed to attach standard headers from a defined list:

| Header | When Used | Controls Needed |
| --- | --- | --- |
| `WWW-Authenticate` | 401 | Challenge matching the authentication scheme; no internal secrets/configs. |
| `Allow` | 405 | Allowed methods from route config. |
| `Retry-After` | 429/503 when appropriate | Numeric delay or HTTP date generated from server policy. |
| `Cache-Control` | Errors containing personal/auth state | Prevent unintended shared caching. |
| `X-Request-ID` or equivalent | Correlation | Server-validated/generated ID; not a credential. |

Do not derive header names/values from exception messages or request input. Prevent CR/LF injection; use framework header APIs instead of raw string concatenation.

## 11. Mapping Precedence and Overlapping Errors

An exception can wrap another exception. For instance, a service throws `AppError` with a database driver error in `cause`; or middleware wraps a parser error in a generic error. Mapping requires precedence rules:

1. Recognize protocol/parser errors with clear types/codes.
2. Recognize defined application/domain errors.
3. Recognize dependency errors already translated by adapters.
4. Map all unrecognized errors to 500.

Do not arbitrarily traverse `cause` and map an inner database error directly to a public response if the outer exception represents a different error. Unwrap only defined wrappers and check specific types.

### 11.1. Avoid Catch-Alls That Lose Semantics

Avoid:

```ts
try {
  await performOperation();
} catch {
  return response.status(400).json({ code: "invalid_request" });
}
```

This turns database errors, bugs, or dependency outages into client errors. Clients may skip retrying, operators lose signals, and statuses no longer reflect root causes.

Instead, let errors propagate to the centralized mapper or translate known errors into specific types inside adapters.

### 11.2. Never Send Responses Twice

The handler must handle cases where headers/bodies are already sent:

- For ordinary JSON requests/responses, mapping occurs before sending the body.
- For streaming/downloads, mid-stream errors cannot be converted to a JSON response; abort the stream/connection and log.
- Never call `res.json()` after headers are sent.
- Never continue writing sensitive data or stack traces into an already open response.

## 12. Testing Exception Mapping

Centralized mapping must have automated tests across multiple layers. Unit tests on the mapping function are necessary but insufficient; integration tests must run through real middleware, authentication filters, controllers, and serializers.

### 12.1. Unit Tests for the Mapping Table

Create a test case for every error type:

| Input Exception | Expected Status | Public Code |
| --- | ---: | --- |
| `ValidationFailure` | 422 per contract | `validation_failed` |
| `Unauthenticated` | 401 | `authentication_required` |
| `AccessDenied` | 403 | `access_denied` |
| `ResourceNotVisible` | 404 | `resource_not_found` |
| `StateConflict` | 409 | `resource_conflict` |
| `PayloadTooLarge` | 413 | `request_too_large` |
| `UnsupportedMediaType` | 415 | `unsupported_media_type` |
| `RateLimitExceeded` | 429 | `rate_limited` |
| `DependencyUnavailable` | 503 | `service_unavailable` |
| `DependencyTimeout` at gateway | 504 | `upstream_timeout` |
| Unrecognized exception | 500 | `internal_error` |

Verify status, headers, body schema, content type, and cache policy. For 401, verify `WWW-Authenticate`; for 405, verify `Allow`; for 429/503, verify `Retry-After` when configured.

### 12.2. Information Non-Disclosure Tests

Create exception fixtures containing sensitive canaries in messages, stack traces, and causes:

```text
CANARY_SECRET_DO_NOT_RETURN
internal-db-host.example
/srv/app/private/config.yml
SELECT * FROM internal_users
```

Assert that responses contain none of the canary strings, no stack traces, no raw request bodies, and only defined public error codes. Simultaneously verify internal logs retain only policy-compliant details and have redacted secrets.

Never use real secrets in tests; use synthetic canaries.

### 12.3. Integration Tests Through the HTTP Stack

Test via real requests to a test server:

- Send malformed JSON and verify status/error schema.
- Send wrong-type or out-of-range fields and verify validation responses.
- Call endpoints with no credentials, bad credentials, and valid credentials lacking permissions.
- Access non-existent resources and unauthorized resources per the 403/404 policy.
- Trigger a domain conflict and verify 409.
- Trigger dependency timeout/unavailability using a mock server.
- Trigger an unexpected exception and verify the generic 500 response.
- Verify `Content-Type`, `Cache-Control`, correlation ID, and standard headers.
- Verify responses contain no framework debug pages in production configuration.

### 12.4. Exhaustive Mapping Tests

When adding a new error type, tests/builds should enforce updating the mapping. Use discriminated unions and exhaustive switches with `never` in TypeScript, enum coverage in Java, or table-driven tests in Go.

Tests should catch:

- New error codes missing a mapping.
- Two different error types accidentally mapping to the same public code/status unintentionally.
- Specific mappings shadowed by a generic catch-all.
- Response body status contradicting the status line.
- Fallback handler also throwing an exception.

### 12.5. Log and Side-Effect Tests

- Logger receives events with request ID, route template, public code, and internal reason code.
- Tokens/cookies/passwords/raw bodies do not appear in logs.
- Fields/messages/stack traces enforce byte limits and neutralize control characters.
- Logger outages do not cause response leaks or recursion.
- Errors after a response stream starts abort cleanly without appending extra JSON.
- Retries do not occur inside the mapper; service retries run only when operations have an idempotency policy.

## 13. Table-Driven Test Example

Example illustrating how to test a mapper independently of the framework:

```ts
describe("mapError", () => {
  const cases = [
    [new AppError("UNAUTHENTICATED"), 401, "authentication_required"],
    [new AppError("ACCESS_DENIED"), 403, "access_denied"],
    [new AppError("RESOURCE_NOT_VISIBLE"), 404, "resource_not_found"],
    [new AppError("STATE_CONFLICT"), 409, "resource_conflict"],
    [new Error("private database detail"), 500, "internal_error"]
  ] as const;

  test.each(cases)("maps error safely", (error, status, code) => {
    const mapped = mapError(error, "req_test_1");

    expect(mapped.status).toBe(status);
    expect(mapped.body.status).toBe(status);
    expect(mapped.body.code).toBe(code);
    expect(JSON.stringify(mapped.body)).not.toContain("private database detail");
  });
});
```

In real tests, include all error codes, headers, validation details, and fallback cases. If `mapError` is async or takes framework context, use appropriate fixtures. Never test only part of the table.

## 14. Common Design Mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Every controller maps exceptions itself | Inconsistent statuses and bodies; easy to miss leaks. | Use a centralized handler at the HTTP boundary. |
| Returning `error.message` or serializing exceptions | Leaks SQL, paths, stacks, raw input, and secrets. | Allowlisted public DTO; unknown errors become generic 500. |
| Classifying by exception message substrings | Mapping depends on version/locale and can be influenced by input. | Internal types/codes or controlled adapters. |
| Catching all errors and returning 400 | Hides bugs/dependency failures and breaks client behavior. | Preserve semantics; unknown exceptions are 500. |
| Mapping every database error to 409 | Leaks details or masks operational failures. | Map only recognized constraints; handle others per policy. |
| Letting clients choose status/error code | Can spoof response semantics or produce invalid statuses. | Server maps statuses and codes. |
| Returning raw validation values | Leaks personal data/secrets and can cause UI injection. | Allowlisted field paths/reason codes; omit rejected values. |
| Inconsistent 401/403/404 | Resource/account enumeration. | Clear policy applied across all endpoints. |
| Forgetting `WWW-Authenticate` on 401 | Response violates HTTP semantics. | Add challenge matching authentication scheme. |
| Error handler sending a response twice | Corrupted response or writing to closed stream. | Check headersSent and abort streams cleanly. |
| Logger recording full exceptions/requests | Secret leakage and log flooding. | Structured logging, redaction, and limits. |
| Mapper retrying dependencies itself | Duplicate side effects or hung requests. | Retry in clients/services with idempotency policy. |
| Not testing fallbacks/unknown errors | New errors may leak details via default handler. | Test exhaustive mapping and generic fallback. |

## 15. Review Checklist

- [ ] An authoritative exception handler exists at the HTTP boundary.
- [ ] Internal error taxonomy uses stable types/codes; never classifies by message strings.
- [ ] Mapping table specifies status, public code, title, and headers for each error group.
- [ ] Unrecognized exceptions always map to a generic 500 response.
- [ ] Responses use an allowlisted DTO/Problem Details; exception objects are never serialized.
- [ ] Stack traces, SQL, paths, hostnames, upstream bodies, tokens, cookies, or raw input are never returned.
- [ ] Validation responses contain only validated, bounded field paths/reason codes.
- [ ] 401 includes `WWW-Authenticate`; 405 includes `Allow`; retry/cache headers are set per policy.
- [ ] 401/403/404 are selected according to authentication, authorization, and resource visibility policy.
- [ ] Status in the response body matches the HTTP status; content type is accurate.
- [ ] JSON is serialized via a serializer; HTML error pages encode per context.
- [ ] Correlation IDs are validated/generated by the server and never treated as credentials.
- [ ] Internal logs have redaction, access control, retention, and byte limits.
- [ ] Database/upstream errors pass through adapters; raw messages are never returned.
- [ ] Handlers check whether responses were already sent; streaming failures abort safely.
- [ ] Retry policy lives in services/clients with idempotency consideration; the mapper never retries.
- [ ] Unit tests cover all mappings and unknown fallbacks.
- [ ] Integration tests cover the HTTP stack, auth filters, serializers, and production config.
- [ ] Security tests confirm no canary secrets, stacks, SQL, paths, or raw requests leak.
- [ ] Tests cover log redaction, logger failures, header semantics, and response cache policies.

## Conclusion

Centralized exception mapping establishes a consistent error contract at the HTTP boundary and prevents internal details from leaking out of the API. Classify exceptions by stable types/codes, map each group to defined statuses and public error codes, return only allowlisted DTOs, and use a generic 500 response for unrecognized errors. Internal logs can preserve investigative details, provided they enforce redaction, access control, and limits. Testing must cover the mapping table, standard headers, validation details, unknown fallbacks, already-started responses, logs, and authentication/authorization paths. Whenever a new error type is added, builds/tests must enforce updating the mapping so no uncontrolled error path slips through.