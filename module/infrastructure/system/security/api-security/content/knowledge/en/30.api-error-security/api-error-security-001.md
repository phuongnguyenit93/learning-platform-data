# Stable Error Codes and Minimal Messages

An error response is part of the API contract and is also a channel that can leak information. When a request fails, the client needs to know which category the error belongs to in order to fix input data, re-authenticate, handle conflicts, or retry later. However, the response should not expose stack traces, SQL statements, internal hostnames, sensitive account states, or policy details that an attacker could use to probe the system.

Secure design requires separating two goals: **a stable error code for machine processing** and **a minimal, safe message for human readers**. An error code is an intentional public identifier managed as part of the API contract. A message concisely explains what the caller needs to know and the appropriate action to take, without recounting internal exceptions. Technical details for investigation are recorded in controlled logs/audits and linked to the response using a correlation ID.

## 1. Why Do Error Codes Need to Be Stable?

Clients often need to distinguish between multiple errors that share the same HTTP status. For example, `409 Conflict` may occur when an order is already closed, a reference code is duplicated, or an object's version has changed. If the client must parse the message string, a change in wording or language can break its logic.

A stable error code helps:

- SDKs and frontends handle errors using clear branching logic.
- Clients remain independent of wording or display language.
- The server improve messages without changing the semantics of the code.
- Monitoring group errors accurately across multiple versions.
- Support and operations cross-reference error codes with documentation, logs, and runbooks.
- The API change its implementation or framework without exposing exception classes.

Example:

```json
{
  "status": 409,
  "code": "ORDER_STATE_CONFLICT",
  "message": "The order cannot be changed in its current state."
}
```

Clients should use `code` to decide whether to display guidance or reload the order state. `message` is only for display and can be localized.

## 2. Distinguishing HTTP Status, Error Code, and Message

These three components have distinct roles:

| Component | Role | Example |
|---|---|---|
| HTTP status | Describes the outcome at the protocol level | `401`, `403`, `409`, `422`, `429`, `500` |
| Error code | Identifies the public cause per the API contract | `AUTHENTICATION_REQUIRED`, `ORDER_STATE_CONFLICT` |
| Message/detail | Concise explanation for humans | `The order cannot be changed in its current state.` |

Do not use messages as error codes, such as `"Invalid password"`, `"User does not exist"`, or `"Database timeout at db-prod-02"`. Wording can change; hostnames and technical causes can be sensitive.

Do not return HTTP `200 OK` for all errors with `{ "success": false }` in the body. Proxies, browsers, SDKs, monitoring, and retry policies rely on the HTTP status. Error codes add detail to the status; they do not replace the status.

## 3. Error Code Naming Conventions

An error code should be machine-readable, easily searchable, and implementation-independent. `UPPER_SNAKE_CASE` with domain-based namespaces can be used:

```text
AUTHENTICATION_REQUIRED
ACCESS_DENIED
RESOURCE_NOT_FOUND
VALIDATION_FAILED
ORDER_STATE_CONFLICT
IDEMPOTENCY_KEY_CONFLICT
QUOTA_EXCEEDED
INTERNAL_ERROR
```

Conventions should specify:

- Use only ASCII characters and a consistent format.
- Do not include class names, package names, SQL states, table names, or server names.
- Do not embed dynamic data such as user ID, email, tenant ID, or request values.
- Do not reuse an old code for a different meaning.
- Do not create a separate code for every minor message variation if clients do not need to distinguish them.
- Assign an owner and documentation for every published code.

Codes can be organized by domain such as `AUTH_*`, `ORDER_*`, `PAYMENT_*`, or `FILE_*`. Prefixes are a convention, not an access control mechanism. Do not put secret information into a code just because the code is considered machine-readable.

### Codes Should Describe What the Client Can Act On

A useful code distinguishes between different actions. Example:

| Code | What can the client do? |
|---|---|
| `VALIDATION_FAILED` | Fix the request according to the published field errors |
| `AUTHENTICATION_REQUIRED` | Log in or provide valid credentials |
| `ACCESS_DENIED` | Stop the operation or request permission through a valid workflow |
| `ORDER_STATE_CONFLICT` | Reload the latest state and resolve the conflict |
| `QUOTA_EXCEEDED` | Wait for reset or adjust the plan per the contract |
| `DEPENDENCY_UNAVAILABLE` | May retry with backoff if the operation is safe |

Do not create overly detailed codes that expose internal states, such as `USER_EXISTS_BUT_DISABLED_AND_MFA_PENDING`, if clients do not need to know those states. Use a generic code when detailed distinctions could facilitate enumeration.

## 4. Error Codes Are Part of the Public API Contract

Once a code is used by clients, it becomes a contract. Changing a code can break handling in SDKs, mobile apps, partner integrations, and dashboards.

Manage error codes just like API fields:

- Maintain a formal catalog containing the code, HTTP status, meaning, and handling guidance.
- Specify which endpoints or functional groups each code applies to.
- Specify whether the client should retry or fix the request.
- Preserve the semantics of codes across refactors.
- Use OpenAPI extensions or API documentation to publish significant errors.
- Have contract tests to detect unregistered codes or unintended status changes.
- Have a deprecation process if a code must be replaced.

Do not use Java exception names as public codes. `AccessDeniedException` may be thrown in many scenarios, while the API may need a generic `ACCESS_DENIED` code; a single database exception may also represent multiple different business causes.

## 5. What Is a Minimal Message?

A minimal message provides the exact information the caller needs to understand the outcome and choose the next step. It does not include every detail the server knows.

Safe example:

```json
{
  "code": "VALIDATION_FAILED",
  "message": "One or more fields are invalid. Review the errors and try again."
}
```

Unsafe example:

```json
{
  "code": "DB_ERROR",
  "message": "SQLState 23505 at db-prod-03, table users, constraint users_email_key; query was INSERT INTO ..."
}
```

Public messages should not contain:

- Stack traces, class/package names, framework names, or file paths.
- SQL queries, table/column names, constraints, or database structure.
- Hostnames, private IPs, ports, cluster names, queues, topics, or internal services.
- Tokens, API keys, cookies, session IDs, secrets, or authentication header contents.
- Passwords, MFA codes, reset tokens, or sensitive rejected values.
- Full payloads, unnecessary personal data, or information from other tenants.
- Fraud detection rule details, risk scores, or anti-abuse logic.

Internal details can be recorded in secure logs with appropriate access controls and retention. Do not move them into the response just to help users self-debug.

## 6. Do Not Expose Account or Resource Existence

A common mistake is returning different messages for each account state in login, registration, or password recovery flows:

```text
Email does not exist.
Wrong password.
Account is locked.
Account is awaiting MFA verification.
```

Attackers can use these differences to enumerate valid accounts or determine a user's security state. For sensitive flows, use a generic response with the same status, code, and message for cases that need to be concealed:

```json
{
  "code": "AUTHENTICATION_FAILED",
  "message": "The supplied credentials could not be verified."
}
```

For password recovery email requests, return a message that does not confirm whether the account exists:

```json
{
  "code": "RECOVERY_REQUEST_ACCEPTED",
  "message": "If an eligible account exists, instructions will be sent."
}
```

Not every endpoint needs to hide resource existence. For example, an internal admin API may need to distinguish `RESOURCE_NOT_FOUND` and `ACCESS_DENIED` for authorized operators. Choose the level of information based on the threat model, audience, and enumeration risk; do not apply a single blanket rule without context.

### Align Status, Code, Message, and Side Behavior

Using the same message while returning different statuses can still create a side channel. Consider all of the following:

- HTTP status and error code.
- Body length, headers, and redirects.
- Whether response times differ noticeably.
- Whether email/SMS or side effects occur only in one case.
- Whether rate limits and lockouts differ based on whether the account exists.

It is not necessary to make response times strictly identical in every system, but avoid easily measurable differences without reason. Rate limiting and monitoring help reduce bulk enumeration.

## 7. Choose the Appropriate Detail Level per Error Category

Not every message needs to be equally generic. Validation errors typically need to identify the field so the client can fix it; authentication and account state errors may require less detail; server errors must be minimal.

| Error category | Appropriate public information | Information kept internal |
|---|---|---|
| Validation | Field path, code, and safe fix guidance | Sensitive rejected values, parser internals |
| Authentication | Valid credentials required or credentials rejected | Token validation details, sensitive account state |
| Authorization | Action not permitted | Policy expressions, internal role mapping, object existence if concealed |
| Not found | Resource not found within public scope | Internal distinction between non-existent and unauthorized if concealed |
| Business conflict | State does not allow the operation | Internal notes or fraud/risk state |
| Rate/quota | Limit reached and retry time if published | Internal anti-abuse thresholds, risk score |
| Dependency/system | Service temporarily unable to complete request | Hostname, IP, stack trace, dependency topology |

## 8. HTTP Status and Error Code Should Go Together

Reference mapping:

| HTTP status | Example error code | Minimal message |
|---:|---|---|
| `400` | `MALFORMED_REQUEST` | `The request could not be parsed.` |
| `401` | `AUTHENTICATION_REQUIRED` | `Valid authentication is required.` |
| `403` | `ACCESS_DENIED` | `You are not allowed to perform this action.` |
| `404` | `RESOURCE_NOT_FOUND` | `The requested resource was not found.` |
| `409` | `RESOURCE_STATE_CONFLICT` | `The resource cannot be changed in its current state.` |
| `412` | `PRECONDITION_FAILED` | `The resource has changed. Retrieve the latest version and retry.` |
| `413` | `REQUEST_TOO_LARGE` | `The request exceeds the allowed size.` |
| `415` | `UNSUPPORTED_MEDIA_TYPE` | `The request media type is not supported.` |
| `422` | `VALIDATION_FAILED` | `One or more fields are invalid.` |
| `429` | `RATE_LIMIT_EXCEEDED` | `Too many requests. Try again later.` |
| `500` | `INTERNAL_ERROR` | `The request could not be completed.` |
| `503` | `SERVICE_UNAVAILABLE` | `The service is temporarily unavailable.` |

Actual mappings must follow the API contract. For example, validation may use `400` or `422` depending on convention. Do not change the status just to make the error code look reasonable; the status must preserve HTTP semantics.

`401` typically requires a `WWW-Authenticate` header appropriate for the authentication scheme. `405` requires `Allow`. `429` or `503` can use `Retry-After` when the server knows when to retry. Protocol headers should not be replaced by JSON fields.

## 9. Validation Messages Must Not Echo Sensitive Data

Validation responses should tell the client which field failed and what type of error occurred, without returning the value the user submitted.

Example:

```json
{
  "status": 422,
  "code": "VALIDATION_FAILED",
  "message": "One or more fields are invalid.",
  "errors": [
    {
      "field": "quantity",
      "code": "MUST_BE_POSITIVE",
      "message": "Quantity must be greater than zero."
    }
  ]
}
```

Avoid returning:

```json
{
  "field": "password",
  "rejectedValue": "P@ssw0rd-secret",
  "message": "Password P@ssw0rd-secret failed policy check"
}
```

Principles:

- Do not return `rejectedValue` for passwords, tokens, secrets, payment data, or sensitive PII.
- Do not reflect the entire request body into the message.
- Limit the number of returned errors and the length of each message.
- Use field/rule-based error codes instead of validator exception text.
- Do not expose regexes, internal policies, or anti-fraud thresholds if doing so helps bypass controls.
- For fields that are not allowed to be updated, consider returning a generic error instead of listing modifiable internal attributes.

## 10. Error Responses Using RFC 9457 Problem Details

For HTTP APIs, RFC 9457 Problem Details can be used as the baseline format. Standard members include `type`, `title`, `status`, `detail`, and `instance`; the API can add extensions such as `code`, `traceId`, or `errors`.

Example:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "The order cannot be changed in its current state.",
  "code": "ORDER_STATE_CONFLICT",
  "traceId": "01JQ7N8W6M5Y4K3P2R1S0T9U8V"
}
```

`code` and `traceId` are API-defined extensions. Keep the schema consistent and publish it in OpenAPI. `detail` must be safe; do not put raw exception messages here. `instance` should not contain query strings with tokens or sensitive information.

Not every error is required to have an `errors` list. For `500` errors, a generic message is sufficient; cause details belong in internal logs.

## 11. Mapping Internal Exceptions to Public Codes

Do not let frameworks or libraries decide the error response on their own. Create an explicit mapping layer from known exceptions to registered statuses, codes, and messages.

Example:

```java
public record PublicApiError(
    HttpStatus status,
    String code,
    String message
) {}

public final class ApiErrorCatalog {
    private ApiErrorCatalog() {}

    public static PublicApiError map(Exception ex) {
        if (ex instanceof OrderStateConflictException) {
            return new PublicApiError(
                HttpStatus.CONFLICT,
                "ORDER_STATE_CONFLICT",
                "The order cannot be changed in its current state."
            );
        }

        if (ex instanceof AccessDeniedException) {
            return new PublicApiError(
                HttpStatus.FORBIDDEN,
                "ACCESS_DENIED",
                "You are not allowed to perform this action."
            );
        }

        return new PublicApiError(
            HttpStatus.INTERNAL_SERVER_ERROR,
            "INTERNAL_ERROR",
            "The request could not be completed."
        );
    }
}
```

This is an illustrative example. In a real application, distinguish business, validation, authentication, authorization, and dependency exceptions; do not map every exception to `500` or every database exception to `409`. Do not use `ex.getMessage()` as a public message unless the exception is explicitly designed to be safe for callers.

### `@RestControllerAdvice` Example

```java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(OrderStateConflictException.class)
    ResponseEntity<ProblemDetail> handleConflict(
            OrderStateConflictException ex) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT,
            "The order cannot be changed in its current state."
        );
        problem.setType(URI.create(
            "https://api.example.com/problems/order-state-conflict"));
        problem.setTitle("Order state conflict");
        problem.setProperty("code", "ORDER_STATE_CONFLICT");
        problem.setProperty("traceId", currentTraceId());

        return ResponseEntity.status(HttpStatus.CONFLICT)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(problem);
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ProblemDetail> handleUnexpected(Exception ex) {
        String traceId = currentTraceId();
        log.error("Unhandled API error; traceId={}", traceId, ex);

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.INTERNAL_SERVER_ERROR,
            "The request could not be completed."
        );
        problem.setType(URI.create(
            "https://api.example.com/problems/internal-error"));
        problem.setTitle("Internal Server Error");
        problem.setProperty("code", "INTERNAL_ERROR");
        problem.setProperty("traceId", traceId);

        return ResponseEntity.internalServerError()
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(problem);
    }
}
```

The code uses Spring Framework 6/Spring Boot 3 with `ProblemDetail` support; corresponding imports and dependencies are required. `currentTraceId()` must come from server-managed tracing/MDC. Do not take the trace ID from the request body or use it as a credential. Errors from Spring Security filters occurring before the controller must also be handled via `AuthenticationEntryPoint` and `AccessDeniedHandler` to preserve the contract.

## 12. Do Not Return Downstream Exception Messages

A service may call a database, payment provider, identity provider, or internal service. Exceptions from dependencies may contain information not intended for the caller:

```text
Connection refused to payment-db-02.internal:5432
SQLState 08001
TLS certificate subject mismatch
Retry exhausted after 5 attempts
```

Do not forward downstream errors verbatim. The current service must classify errors according to its own contract:

| Internal error | Potential public code | Public message |
|---|---|---|
| Dependency timeout | `DEPENDENCY_TIMEOUT` | `The request could not be completed in time.` |
| Dependency unavailable | `SERVICE_UNAVAILABLE` | `The service is temporarily unavailable.` |
| Invalid upstream response | `UPSTREAM_RESPONSE_INVALID` | `The request could not be completed.` |
| Internal database error | `INTERNAL_ERROR` | `The request could not be completed.` |

Service names, hostnames, IPs, internal endpoints, and upstream error bodies are kept in controlled logs/traces. Do not let callers use error responses to map dependency topology or versions.

## 13. Separate Public Messages from Internal Diagnostics

An exception may require full details for developer investigation, while the response only needs minimal information. Separate the channels:

| Channel | Content |
|---|---|
| HTTP response | Status, error code, safe message, trace/request ID |
| Application log | Exception, stack trace, dependency, and secret-filtered technical cause |
| Security audit | Actor, action, resource, tenant, decision, and timestamp |
| Metrics | Error code, status, route template, service, and latency |
| Distributed trace | Standardized span/error attributes, without sensitive tokens/payloads |

Do not write raw `Authorization`, cookies, API keys, passwords, MFA codes, or full request bodies into logs. If data is needed for investigation, redact before logging, restrict read access, and set appropriate retention.

Internal logs can also be leaked or accessed unauthorizedly. "Not returning to the client" does not mean "anything can be logged."

## 14. Correlation IDs for Lookup Without Exposing Internals

Clients need a reference ID to send to support. The server can return `traceId` or `requestId` in the body/header:

```http
HTTP/1.1 500 Internal Server Error
X-Request-Id: 01JQ7N8W6M5Y4K3P2R1S0T9U8V
Content-Type: application/problem+json

{
  "status": 500,
  "code": "INTERNAL_ERROR",
  "message": "The request could not be completed.",
  "traceId": "01JQ7N8W6M5Y4K3P2R1S0T9U8V"
}
```

A correlation ID should:

- Be opaque, without encoding user IDs, emails, tenant secrets, or business information.
- Be server-generated, or length/character-validated if accepting an ID from the client.
- Not grant access to logs or internal data without authorization.
- Be recorded in logs/traces for support lookup.
- Not replace session IDs, access tokens, or authorization context.

When receiving a client-sent request ID, avoid directly logging arbitrary strings containing control characters or log injection payloads. You can generate a separate internal ID and store an association with the sanitized external correlation value.

## 15. Localize Messages While Keeping Codes Unchanged

Error codes are for machines; messages are for humans. If an API supports multiple languages, it can return messages based on `Accept-Language`:

```json
{
  "code": "ORDER_STATE_CONFLICT",
  "message": "Đơn hàng không thể thay đổi ở trạng thái hiện tại."
}
```

In another language, the message can be translated while the code remains `ORDER_STATE_CONFLICT`. Clients should not compare message strings to decide execution flows.

Localization rules:

- Codes and semantics do not change by language.
- Messages are short, contain no secret data, and do not inject attacker-controlled content into HTML.
- Have a fallback language if a translation is unavailable.
- If caching responses by language, handle `Vary: Accept-Language` and caching policy appropriately.
- Do not use localized messages as metric keys; use stable codes.

## 16. How Should Clients Handle Error Codes?

Clients should prioritize the HTTP status and error code, then display the message. They should not retry every error or display the entire raw body.

| Category | Typically appropriate client behavior |
|---|---|
| `VALIDATION_FAILED` | Display field errors and prompt to fix input |
| `AUTHENTICATION_REQUIRED` | Refresh credentials or prompt for login |
| `ACCESS_DENIED` | Stop the operation; do not automatically retry |
| `RESOURCE_NOT_FOUND` | Display not-found state per contract |
| `*_CONFLICT` | Reload state and prompt user to resolve conflict |
| `RATE_LIMIT_EXCEEDED` | Respect `Retry-After`, use backoff |
| `SERVICE_UNAVAILABLE` | Retry with limits if the operation is idempotent/safe |
| `INTERNAL_ERROR` | Display a generic message and provide the trace ID to support |

Do not use `message.includes("timeout")` or `message.includes("invalid")` to decide retries. Messages can be translated or changed. Clients should also handle unknown codes with a safe fallback: display the filtered message or a generic message without crashing on new codes.

For write operations, retries require an idempotency key or mechanism to prevent duplicate side effects. `503` does not automatically mean the previous request was not processed; clients must rely on endpoint semantics and the idempotency contract.

## 17. Versioning and Error Code Lifecycle

A catalog can be managed using a table:

| Field | Example |
|---|---|
| Code | `ORDER_STATE_CONFLICT` |
| HTTP status | `409` |
| Domain/owner | Orders API / Commerce team |
| Meaning | Operation is invalid for the current order state |
| Retryable | Do not retry the exact request; retrieve latest state |
| Public message key | `errors.order.stateConflict` |
| Since | Initial API version or release |
| Lifecycle | Active / Deprecated |

When semantics must change, create a new code or version the contract according to compatibility rules. Do not silently change `ACCESS_DENIED` from a permission error to an expired-token error if clients behave differently for those two cases.

Adding a new code is generally more compatible than modifying/removing an old code if clients are expected to handle unknown codes. However, status changes, retry behavior, and message schema must still be evaluated. The catalog can be published as OpenAPI response examples or separate documentation.

## 18. Rate Limiting and Anti-Enumeration Error Messages

Error responses can be used to probe endpoints, users, tenants, object IDs, or policy states. Alongside minimal messages, combine:

- Rate limiting per principal, tenant, API key, and endpoint as appropriate.
- Limiting attempts for login, recovery, and identifier checks.
- Generic responses for states requiring protection against account/resource enumeration.
- Auditing attempts to probe multiple IDs or send failing requests in patterns.
- Not exposing policy thresholds, fraud scores, or rule engine details.
- Keeping status/body behavior consistent in cases where information must be concealed.

Do not rely solely on IP because many users may share an IP and attackers can rotate IPs. Rate limits must combine verified identity, tenant, endpoint, and risk signals.

## 19. Testing Error Codes and Minimal Messages

Tests should verify the public contract and ensure internal information does not appear:

| Test category | Test case |
|---|---|
| Stable code | Same business error returns the same code across compatible versions |
| Status mapping | HTTP status matches the error code catalog and body |
| Unknown code | Client handles new server codes safely |
| No stack trace | Response contains no stack trace, class/package, or file paths |
| No infrastructure leak | No SQL, hostnames, private IPs, queues/topics, or topology |
| No secrets | No tokens, cookies, API keys, passwords, or rejected secrets |
| Enumeration | Existing and non-existent accounts/resources return responses matching the threat model |
| Timing | No easily exploitable timing discrepancy between branches that must be concealed |
| Validation | Field path/code is clear without reflecting sensitive rejected values |
| Localization | Message changes by language while code remains unchanged |
| Correlation | Trace ID links to logs without granting log access |
| Retry | `Retry-After` and error code are appropriate; clients do not retry permanent errors |
| Downstream | Dependency errors are not forwarded verbatim |
| Security filters | `401`/`403` from filters use the same contract as controllers |
| Logging | Logs contain necessary diagnostics while redacting secrets and PII |

Example response check using Spring MockMvc:

```java
mockMvc.perform(get("/api/v1/orders/{id}", orderId))
    .andExpect(status().isConflict())
    .andExpect(content().contentTypeCompatibleWith(
        MediaType.APPLICATION_PROBLEM_JSON))
    .andExpect(jsonPath("$.code").value("ORDER_STATE_CONFLICT"))
    .andExpect(jsonPath("$.message").value(
        "The order cannot be changed in its current state."))
    .andExpect(jsonPath("$.stackTrace").doesNotExist())
    .andExpect(jsonPath("$.sql").doesNotExist());
```

Example tests must match the application's actual Problem Details schema; if `detail` is used instead of `message`, verify the field according to the contract. Beyond unit tests, include integration/contract tests through the gateway and security filters.

## 20. Checklist for Stable Error Codes and Minimal Messages

- [ ] HTTP statuses are used semantically and are not replaced with `200` for errors.
- [ ] Every significant public error has a stable error code, an owner, and documentation.
- [ ] Codes do not contain exception names, SQL states, hostnames, or sensitive dynamic data.
- [ ] Old codes are not reused for different semantics.
- [ ] Messages contain only the information the caller needs to understand and act.
- [ ] Stack traces, SQL, topology, tokens, cookies, secrets, or sensitive rejected values are never returned.
- [ ] Login/recovery/resource lookup flows prevent enumeration per the threat model.
- [ ] Status, code, message, headers, and side effects do not create unintended information leaks.
- [ ] Validation responses state only necessary fields/codes, bounding error count and length.
- [ ] Internal exceptions are mapped through a catalog; dependency messages are not forwarded.
- [ ] Logs/audits/traces are separated from public responses and redacted/access-controlled.
- [ ] Correlation IDs are opaque, internally searchable, and not used as credentials.
- [ ] Messages can be localized without changing the code.
- [ ] Clients handle unknown codes and retry according to the status/code/idempotency contract.
- [ ] The error catalog is versioned, documented in the API contract, and covered by contract tests.

## Conclusion

Stable error codes enable clients and operations systems to classify errors without depending on wording or internal exceptions. Minimal messages help callers understand the next step without exposing stack traces, database structures, topology, or sensitive account and resource states. Manage codes as part of the public API contract, map exceptions through an explicit catalog, keep diagnostics in controlled logs/audits, and use correlation IDs to link the two sides. When combined with semantically accurate HTTP statuses, anti-enumeration controls, safe validation responses, and contract testing, the API remains both easy to integrate and resilient against information leakage.
