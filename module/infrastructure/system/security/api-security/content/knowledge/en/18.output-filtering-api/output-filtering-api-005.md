# Do not expose stack traces, SQL, or service topology

An API can authenticate and authorize properly yet still disclose internal information through error responses. For example, a malformed request causes the server to return a stack trace containing source code paths; a failed query exposes a SQL statement, table name, or database host; a downstream failure returns an internal service hostname, Kubernetes namespace name, or framework version. These details help outsiders understand the deployment structure and look for the next weakness.

Output filtering is the control of data that the API sends externally, including successful responses, error responses, headers, metadata, file exports, and diagnostic information. For errors, the server must return enough information for the client to understand how to handle them while keeping technical details on controlled internal observability channels.

In module `SECURITY_API_SECURITY`, API security is designed per endpoint, data object, and business flow. Therefore, you cannot filter only the fields of successful responses and let the exception handler return raw messages from the framework or database. Every response path must have a clear contract, consistent error classification, and information bounded by the recipient.

## Learning objectives

After this lesson, learners can:

- Identify information leakage via stack traces, SQL errors, hostnames, headers, and deployment metadata.
- Distinguish error information needed by clients from diagnostics intended only for operations.
- Design a stable error contract using Problem Details or an equivalent schema.
- Map exceptions to HTTP statuses and business error codes without exposing exception messages.
- Configure Spring so it does not return stack traces, SQL, source paths, or downstream details.
- Record controlled internal logs/traces while redacting secrets and personal data.
- Test responses, headers, validation errors, GraphQL/gRPC, and uncommon error paths.

## 1. What does output filtering cover?

An API's output is not just the JSON body. Information can leak through many channels:

| Channel | Examples of exposed information | Risk |
|---|---|---|
| Error body | Stack trace, class name, file path, SQL statement | Discloses implementation and data structure |
| Error message | Database host, table name, internal URL, provider exception | Helps probe topology and dependencies |
| HTTP headers | `Server`, `X-Powered-By`, debug headers, proxy metadata | Exposes server, framework, or infrastructure |
| Validation response | Rejected input values, internal constraints, regexes, or entity names | Leaks user data and implementation rules |
| Health/debug endpoints | Environment variables, detailed connection statuses, bean/configuration lists | Discloses system state and configuration |
| GraphQL/gRPC errors | Resolver path, exception detail, stack, or metadata | Exposes processing paths and backend services |
| Files/exports | Logs, reports, or files containing internal IDs and operational notes | Leaks data outside primary responses |
| Redirects/URLs | Internal hostnames or callback addresses | Discloses topology or network targets |

Output filtering must apply to both successful and error responses. This lesson focuses on three categories of information commonly exposed in API errors: stack traces, SQL/database details, and service topology.

## 2. Why should technical details not be returned to clients?

### 2.1. Stack traces expose implementation

Stack traces commonly contain:

- Package, class, method, and framework names in use.
- Source paths or build directories on the server.
- Module, library, and version names, plus call order.
- Controller, service, repository, or middleware names.
- Portions of exception data that may contain input or business information.

Once attackers know the framework and version, they can focus on finding corresponding vulnerabilities. Paths such as `/opt/apps/customer-api/releases/2026-11/...` can also reveal deployment practices, service names, and directory layouts.

Stack traces are valuable for developers and operators, yet unnecessary for end users to handle errors. Record them in protected internal logs/traces and return a public error code with a correlation ID.

### 2.2. SQL errors expose schemas and data

Messages from a database can contain:

- SQL statements, schema, table, column, and constraint names.
- Database engine, driver version, or dialect.
- Hostname, port, database name, and connection username.
- Query parameter values, sometimes containing emails, tokens, or personal data.
- Constraint details that help infer data structure and record state.

For example, a unique constraint error can reveal the table name `customer_payment_methods` and column `provider_reference`. A SQL syntax error can expose column names or query fragments constructed by the application. Clients usually only need to know that data conflicts or the request is invalid; they do not need to know the database runs PostgreSQL or its internal constraint names.

### 2.3. Service topology exposes internal paths

Topology can leak through error messages, headers, and dependency responses:

- `http://payment-service.prod.svc.cluster.local:8080`.
- Namespace, pod, node, cloud account, or internal load balancer names.
- Queue, topic, database, cache, and service discovery record names.
- Provider names, internal API paths, and protocol versions.
- Call graphs across gateways, services, workers, and databases.

This information can help attackers map the system, identify privilege concentration points, or target poorly protected services. Do not return raw error messages from HTTP clients, message brokers, or downstream services.

### 2.4. Error details can become an oracle

Two overly detailed differing responses can let attackers infer whether a resource exists, whether an account is valid, which field is constrained, or the current business state. For example, a response saying "email exists in another tenant" leaks data; a response saying "user does not exist" distinct from "wrong password" can assist enumeration.

Design consistent messages according to the threat model. When concealing an object's existence is required, return the same `404` response for both non-existent objects and unauthorized views. However, that decision must be consistent and must not break semantics for legitimate clients.

## 3. Principles for designing secure error responses

### 3.1. Return useful information, not implementation details

A good error response tells the client:

- At what level the request failed: syntax, validation, authentication, authorization, conflict, quota, or system error.
- A stable error code for clients to handle programmatically.
- A short message containing no sensitive data or internal component names.
- A correlation ID or request ID for support to locate internal logs.
- Safe remediation guidance if the client can resolve it, such as fixing a field or retrying after a specified time.

Do not return:

- Stack traces, exception classes, cause chains, or source paths.
- SQL statements, bind parameters, or internal table/column/constraint names.
- Internal hostnames, IPs, ports, URLs, namespaces, or service discovery data.
- Access tokens, API keys, cookies, session IDs, or secrets.
- Environment variables, database configurations, filesystem paths, or command lines.
- Raw request payloads or rejected sensitive field values.

### 3.2. Use stable error codes

Clients should rely on error codes rather than parsing message strings. For example:

| Code | Meaning for clients | Handling example |
|---|---|---|
| `VALIDATION_FAILED` | One or more fields are invalid | Display per-field errors and ask for correction |
| `AUTHENTICATION_REQUIRED` | Missing or unverified credentials | Redirect to the appropriate login flow |
| `ACCESS_DENIED` | Principal is not permitted to perform the action | Stop the operation and display an appropriate message |
| `RESOURCE_NOT_FOUND` | Resource does not exist or is hidden from view per policy | Display a not-found state |
| `STATE_CONFLICT` | Operation is incompatible with the current state | Reload data or request another action |
| `RATE_LIMIT_EXCEEDED` | Request/quota limit exceeded | Respect `Retry-After` |
| `DEPENDENCY_UNAVAILABLE` | Dependency temporarily unavailable | Retry with backoff if the operation is safe |
| `INTERNAL_ERROR` | Unexpected error | Display a generic message and provide the correlation ID |

Do not put exception names or constraint names into `code`. Codes should be versioned as part of the API contract; messages can be localized or updated without breaking clients.

### 3.3. Use Problem Details

For HTTP APIs, the RFC 9457 Problem Details format (`application/problem+json`) can be used. Example safe response:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Request-ID: req_01JEXAMPLE

{
  "type": "https://api.example.com/problems/state-conflict",
  "title": "Request conflicts with the current state",
  "status": 409,
  "detail": "The order cannot be cancelled in its current state.",
  "instance": "/api/orders/ord-1001/cancel",
  "code": "STATE_CONFLICT",
  "requestId": "req_01JEXAMPLE"
}
```

`type`, `title`, `status`, `detail`, and `instance` follow Problem Details semantics. Extensions such as `code` or `requestId` must be defined in the contract. `instance` should be a relative URI or safe identifier; do not put internal hosts, queries containing secrets, or file paths into it.

Do not put exception messages into `detail`. Detail should describe what the client needs to know, not how the server failed internally.

## 4. Map exceptions to HTTP statuses

Do not let the framework pick status codes arbitrarily from raw exceptions or return `200` for all errors. Define explicit mappings for known error types and a safe fallback for unexpected errors.

| Situation | Common HTTP status | Public information |
|---|---|---|
| Request cannot be parsed or is malformed | `400 Bad Request` | Error code and safe syntax description |
| Missing or invalid credentials | `401 Unauthorized` | Generic auth failure message; add appropriate `WWW-Authenticate` |
| Valid principal lacks permission | `403 Forbidden` | Unauthorized message; do not mention internal policies |
| Resource does not exist or is concealed | `404 Not Found` | Not-found message per contract |
| Method not supported | `405 Method Not Allowed` | `Allow` header per HTTP semantics |
| Duplicate or business state conflict | `409 Conflict` | Stable conflict code and appropriate handling |
| Payload too large | `413 Content Too Large` | Public limit if possible |
| Unsupported media type | `415 Unsupported Media Type` | Supported content types |
| Business validation failed | `422 Unprocessable Content` or `400` per contract | Field path and safe error code |
| Rate limit exceeded | `429 Too Many Requests` | `Retry-After` if determinable |
| Temporary dependency failure or service overloaded | `503 Service Unavailable` | Generic message and safe retry guidance |
| Unexpected error | `500 Internal Server Error` | Generic message, correlation ID |

`401` and `403` have distinct meanings; `404` is sometimes used to hide resource existence. Choose statuses according to HTTP semantics, security policy, and client contracts. Do not use `500` for known validation errors because clients will mistake them for server failures.

## 5. Do not return stack traces or exception messages

### 5.1. Separate public errors from internal diagnostics

An exception can carry details useful to developers that are unsuitable for clients. Transform it into a safe public error object:

```text
try:
    executeUseCase()
catch knownValidationError:
    logDiagnostic(knownValidationError, requestContext)
    return publicProblem(422, "VALIDATION_FAILED")
catch knownBusinessConflict:
    logDiagnostic(knownBusinessConflict, requestContext)
    return publicProblem(409, "STATE_CONFLICT")
catch unexpectedError:
    requestId = logAndCreateCorrelationId(unexpectedError)
    return publicProblem(500, "INTERNAL_ERROR", requestId)
```

You do not need to log the entire exception at every layer if that creates duplicate logs. Pick a boundary responsible for recording full diagnostics; lower layers can attach structured context. Ensure exceptions are not swallowed and errors still reach the error handler.

### 5.2. Avoid returning `exception.getMessage()`

Do not do the following:

```java
@ExceptionHandler(Exception.class)
ResponseEntity<Map<String, String>> handle(Exception ex) {
    return ResponseEntity.internalServerError()
        .body(Map.of("error", ex.getMessage()));
}
```

`ex.getMessage()` can contain SQL, hostnames, file paths, input values, or provider messages. A safer approach is to log the exception internally and return a generic error code:

```java
@ExceptionHandler(Exception.class)
ResponseEntity<ProblemDetail> handleUnexpected(
        Exception ex,
        HttpServletRequest request) {
    String requestId = requestIdFromTrustedContext(request);
    log.error("Unhandled API error requestId={}", requestId, ex);

    ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.INTERNAL_SERVER_ERROR);
    problem.setTitle("Internal server error");
    problem.setDetail("The request could not be completed.");
    problem.setProperty("code", "INTERNAL_ERROR");
    problem.setProperty("requestId", requestId);

    return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
        .contentType(MediaType.APPLICATION_PROBLEM_JSON)
        .body(problem);
}
```

This is a condensed Spring MVC example. `requestIdFromTrustedContext` must obtain an ID generated or verified by middleware; do not reflect an arbitrary client header verbatim. Loggers must be configured with redaction and restricted access.

### 5.3. Never include stack traces in responses even for debugging

A development profile may display extra details to developers in a controlled local environment, yet there should be no configuration path easily enabled by mistake in production. Production requires safe defaults in both code and configuration; do not depend on an environment variable whose absence turns stack traces on.

When production debugging is needed, use access-controlled logs/traces with retention limits and auditing. Temporary diagnostics for a single request or canary group can be enabled through controlled operational mechanisms, while public responses must still adhere to the safe error contract.

## 6. Do not expose SQL or database details

### 6.1. Map database exceptions to business errors

Database exceptions should be interpreted at the repository/service layer. For example:

- Unique constraint conflicts can become `409` if clients can handle duplicate scenarios.
- Foreign key conflicts can be state or validation errors depending on business logic.
- Connection timeouts or database unavailability can become `503`.
- SQL syntax errors or mapping bugs should not be returned as user errors; they are usually `500` and require internal investigation.

Do not return constraint names, table names, detailed SQLSTATEs, or SQL statements to clients. If stable error codes are needed, map database conditions to business codes defined by the API.

### 6.2. Mapping example in Spring

```java
@ExceptionHandler(DataIntegrityViolationException.class)
ResponseEntity<ProblemDetail> handleIntegrityViolation(
        DataIntegrityViolationException ex) {
    // Log diagnostics at the internal boundary; do not put ex.getMessage() in the response.
    log.warn("Data integrity conflict", ex);

    ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.CONFLICT);
    problem.setTitle("Resource conflict");
    problem.setDetail("The requested change conflicts with existing data.");
    problem.setProperty("code", "DATA_CONFLICT");
    return ResponseEntity.status(HttpStatus.CONFLICT).body(problem);
}
```

This example is appropriate only when the application knows these integrity violations represent conflicts reportable to the client. In production, distinguish specific constraints on the server via vendor codes/exceptions and map them to suitable business codes. Do not turn every integrity error into the same response if some errors indicate bugs or corrupted data requiring high-severity alerts.

### 6.3. Do not log SQL and bind values indiscriminately

SQL logs can be helpful during development, yet production requires control because bind values can contain personal data, tokens, or payment details. If query diagnostics are needed:

- Prefer query fingerprints, operation names, or repository methods rather than raw SQL containing data.
- Mask or omit sensitive bind parameters.
- Never log passwords, access tokens, API keys, or payment credentials.
- Restrict read permissions and retention on database logs.
- Use tracing/metrics to observe latency and query counts without logging full content.

Parameterized queries remain mandatory to prevent SQL injection; output filtering does not replace prepared statements and validation.

## 7. Do not expose service topology or infrastructure details

### 7.1. Normalize downstream errors

If an API calls `payment-service` and receives an error such as:

```text
Connection refused to http://payment-service.prod.svc.cluster.local:8080
```

Do not forward this string verbatim to the client. The service can return:

```json
{
  "type": "https://api.example.com/problems/dependency-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "DEPENDENCY_UNAVAILABLE",
  "requestId": "req_01JEXAMPLE"
}
```

Details about specific dependencies, hostnames, ports, timeouts, retries, and trace spans belong on internal operational channels. If the client needs to know whether an operation is retryable, return standard guidance such as `Retry-After` or a temporary dependency error code.

### 7.2. Audit HTTP headers

Headers that can expose technology or topology:

- `Server` and `X-Powered-By`.
- Debug, profiling, or framework-specific headers.
- Internal headers such as `X-Upstream-Service`, `X-Backend-Host`, or proxy routing metadata.
- Cookies containing environment names, internal hosts, or deployment details.
- Error headers forwarded verbatim from downstream by a proxy.

Disable or normalize unnecessary headers at the application, reverse proxy, and API gateway. Do not rely on hiding version headers as vulnerability protection; still update dependencies and maintain secure configuration.

### 7.3. Protect health, metrics, and debug endpoints

Public health endpoints should return only the minimal status needed by load balancers, such as `UP` or `DOWN`. Dependency details, connection pools, queues, environments, build info, and metrics should be placed behind authentication/network policies and exposed only to operational systems.

Do not expose actuator `env`, `configprops`, `beans`, `mappings`, `heapdump`, `threaddump`, or similar endpoints to the Internet without strict controls. Enable only necessary endpoints, restrict network access, require authentication and authorization, and separate liveness/readiness from deep diagnostics.

### 7.4. Do not let URLs or redirects expose internal hosts

Do not return raw callback URLs, proxy targets, or URLs from HTTP client exceptions. When the API returns links, construct them strictly from configured public base URLs and permitted resources. Avoid building public URLs by trusting arbitrary `Host` or `X-Forwarded-Host` request headers unless proxies normalize them.

## 8. Validation errors and sensitive input data

Validation responses should help clients fix requests without exposing rejected values or overly detailed internal rules.

Example safe response:

```json
{
  "type": "https://api.example.com/problems/validation-failed",
  "title": "Request validation failed",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "field": "quantity",
      "code": "OUT_OF_RANGE",
      "message": "Quantity must be within the allowed range."
    }
  ]
}
```

Do not include `rejectedValue` in responses by default. That value could be a password, email, token, card number, or personal content. Do not return regexes, DTO class names, entity names, or internal constraint names. Field paths should be public field names in the API contract, not database column names.

For sensitive data, messages must be consistent. For instance, login must not state "email exists but password is incorrect"; account recovery must not confirm whether a phone number is registered if doing so creates an enumeration risk.

## 9. Correlation IDs and safe diagnostics

### 9.1. Correlation IDs help locate errors without exposing them

Each request should have a request ID or trace ID to link the response to internal logs/traces. Clients may send a correlation ID, yet the server must validate its format, limit length/characters, or generate a new ID. Do not treat a client-sent ID as proof of identity or access rights.

Example:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
X-Request-ID: req_01JEXAMPLE

{
  "type": "https://api.example.com/problems/internal-error",
  "title": "Internal server error",
  "status": 500,
  "code": "INTERNAL_ERROR",
  "requestId": "req_01JEXAMPLE"
}
```

Support teams use `requestId` to look up diagnostics in internal systems. There is no need to send stack traces or database errors for users to copy into support tickets.

### 9.2. Internal logs must be protected

Keeping diagnostics in logs does not mean logging everything. Logs should:

- Enforce role-based access control and audit who views them.
- Mask access tokens, cookies, API keys, passwords, authorization headers, and secrets.
- Minimize personal data and payloads; log reference IDs when sufficient.
- Normalize/sanitize data to prevent log injection via newlines or control characters.
- Have appropriate retention and deletion procedures.
- Separate application logs, security audits, and debug traces by purpose.

Do not log entire request bodies or headers merely for convenient debugging. For validation errors, logging field names and error codes may suffice; for downstream errors, log the logical service name and trace span ID internally without returning hostnames to clients.

### 9.3. Prevent log injection and forged information

Attackers can inject newlines or log-level-like strings into inputs to corrupt logs. Use structured logging, encode/sanitize client-controlled values, and do not concatenate raw strings into log lines. Client-supplied correlation IDs should be format-validated or replaced with server-generated IDs.

## 10. Spring Boot and Spring Security configuration examples

### 10.1. Disable stack traces in error responses

With Spring Boot, default production configuration should not include exception messages or stack traces in responses. Example configuration:

```yaml
server:
  error:
    include-message: never
    include-binding-errors: never
    include-stacktrace: never
    include-exception: false
```

These properties control Spring Boot's default error responses. If the application has `@ControllerAdvice`, custom error controllers, or gateways forwarding downstream errors, ensure those paths also follow the same policy. Do not rely solely on default settings.

### 10.2. Use `@RestControllerAdvice` as an error boundary

Condensed example:

```java
@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> handleValidation(
            MethodArgumentNotValidException ex) {
        ProblemDetail problem = ProblemDetail.forStatus(
            HttpStatus.UNPROCESSABLE_ENTITY);
        problem.setTitle("Request validation failed");
        problem.setDetail("One or more fields are invalid.");
        problem.setProperty("code", "VALIDATION_FAILED");
        problem.setProperty("errors", safeFieldErrors(ex));
        return ResponseEntity.unprocessableEntity().body(problem);
    }

    @ExceptionHandler(AccessDeniedException.class)
    ResponseEntity<ProblemDetail> handleAccessDenied() {
        ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.FORBIDDEN);
        problem.setTitle("Access denied");
        problem.setDetail("You are not allowed to perform this action.");
        problem.setProperty("code", "ACCESS_DENIED");
        return ResponseEntity.status(HttpStatus.FORBIDDEN).body(problem);
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ProblemDetail> handleUnexpected(Exception ex) {
        String requestId = RequestContext.currentRequestId();
        log.error("Unhandled API error requestId={}", requestId, ex);

        ProblemDetail problem = ProblemDetail.forStatus(
            HttpStatus.INTERNAL_SERVER_ERROR);
        problem.setTitle("Internal server error");
        problem.setDetail("The request could not be completed.");
        problem.setProperty("code", "INTERNAL_ERROR");
        problem.setProperty("requestId", requestId);
        return ResponseEntity.internalServerError().body(problem);
    }
}
```

`safeFieldErrors` should return only public field paths, error codes, and controlled messages. Do not return `FieldError.getRejectedValue()` or `getDefaultMessage()` verbatim if the message could contain data or internal constraint names. In real applications, include dedicated handlers for authentication errors, resource not found, conflicts, rate limits, and dependency failures; mapping precedence must be tested.

### 10.3. Do not let security exceptions turn into 500s

Spring Security has its own filter chain and exception handling for authentication/authorization. Configure `AuthenticationEntryPoint` for `401` and `AccessDeniedHandler` for `403`, using the same consistent error schema. `@ControllerAdvice` does not necessarily catch exceptions raised before requests reach a controller.

Example response contract:

```text
AuthenticationEntryPoint:
    return 401 + code AUTHENTICATION_REQUIRED
    set WWW-Authenticate according to scheme
    do not include token parsing details

AccessDeniedHandler:
    return 403 + code ACCESS_DENIED
    do not include role names or internal policy expressions
```

Do not return details such as "JWT signature invalid at key rotation index 3" or "role mapping failed in policy X". Clients need to know that credentials were not accepted or the action is not allowed; operators need traces to investigate.

## 11. Output filtering beyond REST JSON

### 11.1. GraphQL

GraphQL errors can contain `message`, `locations`, `path`, and `extensions`. Do not put exception messages or stack traces into `extensions`. Production should use stable error codes and hide resolver/internal service details. `path` can be helpful to clients, yet evaluate whether it reveals sensitive fields or internal structure.

### 11.2. gRPC

gRPC statuses and trailers can carry error details. Do not transmit raw exceptions, SQL errors, or hostnames in status descriptions or metadata. Map business errors to appropriate status codes alongside stable error codes in defined metadata, and keep diagnostics in internal traces.

### 11.3. WebSockets and streaming

Do not send exception stacks or internal URLs in error messages or close reasons. Use error codes and short messages per protocol. Once a stream has started, record the request/trace ID and close the stream according to published semantics; do not send partial error payloads containing internal data.

### 11.4. Files and exports

CSVs, PDFs, reports, and downloadable files are also output. Do not embed stack traces, SQL queries, local file paths, or debug metadata into files when file generation fails. If a file cannot be generated, return the API error contract and log diagnostics internally.

## 12. Testing for information leakage

Tests must inspect response bodies, headers, log boundaries, and errors raised by dependencies. Do not test only the happy path.

| Test group | Scenario | Expected outcome |
|---|---|---|
| Unexpected exception | Controller/service throws an unexpected exception | Returns generic 500 with request ID, no stack trace |
| SQL syntax/connection error | Database refuses connection or query fails | No SQL, host, port, schema, or driver details exposed |
| Constraint violation | Submit data causing unique/FK conflict | Returns appropriate business error code, no constraint/table name exposed |
| Downstream failure | HTTP client encounters connection refused or timeout | No internal URL, hostname, IP, or service namespace exposed |
| Validation | Submit malformed password/token/PII | Does not echo rejected values or raw payloads |
| Authentication | Invalid signature, expired, or wrong audience token | Generic error, no parser/JWK internals exposed |
| Authorization | User lacks permission on resource | No policy expressions, role mappings, or resource data exposed |
| Header inspection | Inspect `Server`, `X-Powered-By`, and debug headers | No unnecessary deployment metadata |
| Health/debug endpoints | Call actuator/debug from public network | Only minimal public endpoints; diagnostics protected |
| GraphQL/gRPC | Resolver or RPC throws exception | No stack, SQL, or internal topology in error details |
| Correlation ID | Client sends long, control-character, or spoofed ID | ID is validated/replaced; logs are not injected |
| Log redaction | Request contains API key, cookie, or bearer token | Secrets are masked or stripped from logs/traces |
| Error consistency | Same error type across controller, filter, and gateway | Status/code/schema consistent with contract |
| Resource enumeration | Compare non-existent object vs concealed object errors | Does not leak existence beyond chosen policy |

Automated tests can scan response bodies/headers for sensitive patterns such as ` at com.`, `.java:`, `SELECT `, `jdbc:`, `.svc.cluster.local`, `internal`, `password=`, or test hostnames. This is a heuristic to catch regressions, not a replacement for reviewing error mappings because those words may legitimately appear in business content.

For logs, test redaction at the appender/collector and verify tokens, passwords, and API keys do not appear in the final output. Never print real logs containing secrets into test output or CI artifacts.

## 13. Logging, metrics, and incident response

### 13.1. What to record internally

Depending on the error type, logs/traces can include:

- Request ID/trace ID and logical service name.
- Access-controlled exception type, stack trace, and cause chain.
- Endpoint template, method, status, and operation.
- Database error category/SQLSTATE or query fingerprint if needed.
- Logical dependency name, timeout, and span ID; avoid raw hosts/URLs unless needed.
- Principal ID, tenant ID, and resource ID at the level needed for investigation.
- Authorization outcomes and validation codes.

Even internal logs require redaction, access controls, and retention. Record only enough detail to investigate; do not log raw tokens, passwords, secrets, or full payloads.

### 13.2. Metrics to monitor

- 4xx/5xx rates by route and error code.
- Database errors, timeouts, and downstream failures by logical dependency.
- Rate of responses with unknown error codes.
- Number of times fallback handlers are triggered.
- Abnormal validation/authentication/authorization error rates.
- Unexpected accesses to health/debug endpoints.
- Log redaction rates and secret scanning alerts.

Do not use high-cardinality metric labels such as raw request IDs, user IDs, or full URLs. Use route templates, error codes, and logical service names.

### 13.3. When a leak is detected

1. Identify the responses, endpoints, timeframe, and client groups that received the information.
2. Classify the leaked information: stack trace, SQL/schema, credentials, PII, or topology.
3. If secrets or credentials were leaked, treat it as a credential compromise: revoke/rotate and audit usage.
4. Restrict or protect the leaking endpoint/debug route.
5. Inspect logs/tracing to determine scope while maintaining access controls and redaction rules.
6. Fix exception mappings, gateway/header policies, or downstream error normalization.
7. Add regression tests and monitor after deployment.

If topology was exposed, do not assume renaming hostnames is sufficient. Review authentication, authorization, network policies, and permissions of the exposed services.

## 14. Pre-release checklist

- [ ] All error responses have a stable schema and error codes; raw exception messages are not returned.
- [ ] Stack traces, source paths, class names, and cause chains do not appear in production responses.
- [ ] SQL statements, bind values, schemas/tables/columns/constraints, and database hosts are not exposed.
- [ ] Downstream errors are normalized; raw internal URLs, hostnames, IPs, or namespaces are not returned.
- [ ] Validation responses do not echo passwords, tokens, PII, or sensitive rejected values.
- [ ] `401`, `403`, `404`, `409`, `422`, `429`, `503`, and `500` are mapped according to a clear contract.
- [ ] `WWW-Authenticate`, `Retry-After`, and required protocol headers keep proper semantics; debug headers are removed.
- [ ] `Server`, `X-Powered-By`, and unnecessary deployment metadata are disabled/normalized.
- [ ] Health/debug/actuator/metrics endpoints are restricted by network and authentication.
- [ ] Correlation IDs are generated or validated; raw client headers are not trusted.
- [ ] Logs/traces hold needed diagnostics while being redacted, access-controlled, and retention-limited.
- [ ] GraphQL, gRPC, WebSocket, export, and file error paths are also filtered.
- [ ] Automated tests scan responses/headers and test log redaction.
- [ ] An incident procedure exists for when stack traces, SQL, credentials, or topology leak.

## Conclusion

Not exposing stack traces, SQL, or service topology is a requirement across the entire error handling and output pipeline. Clients need status codes, stable error codes, safe messages, and correlation IDs; developers/operators need diagnostics in protected internal logs and traces. Normalize exceptions at boundaries, map database and downstream errors to business errors, control headers and debug endpoints, sanitize validation data, and test every response path. This keeps the API easy for clients to handle without turning error responses into a map of internal structure.
