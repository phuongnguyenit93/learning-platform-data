# Hiding Stack Traces, SQL Queries, Tokens, and Internal Details in REST API Errors

## 1. Problem: APIs Must Report Helpful Errors Without Leaking Secrets

When a REST API encounters an error, the client needs to know **whether the request was processed, what went wrong, and what to do next**. Operations teams, meanwhile, need technical details to investigate. Satisfying both needs does not mean returning raw exceptions or internal logs to the outside world.

Consider an order-management API:

```http
GET /api/orders/ord-123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <client-supplied-token>
```

Suppose the database is interrupted. A **dangerous** approach is returning the driver's raw message:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: text/plain

org.example.persistence.DatabaseException:
  SQL failed: SELECT * FROM internal_orders WHERE customer_id = ?
  at com.example.internal.orders.OrderRepository.load(OrderRepository.java:87)
  database host: db-primary.internal.example
  connection properties: <internal-details>
```

This information does not help the client fix the request. It exposes table names, class names, source paths, and infrastructure identifiers. If the exception carries parameter values, cookies, service keys, or tokens, the error can cause **credential and customer data leaks**.

A safer public response:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-7df82

{
  "type": "https://docs.example.test/problems/internal-error",
  "title": "Internal Server Error",
  "status": 500,
  "detail": "The system cannot process the request right now. Please try again later.",
  "code": "INTERNAL_ERROR",
  "requestId": "req-7df82"
}
```

`requestId` is a secret-free correlation identifier enabling support to locate details **in controlled operational channels**. This is an illustrative example; `docs.example.test` must be replaced with the product's public error docs or `about:blank`.

This lesson belongs to the **API Errors** chapter of the **INTEGRATION_API_REST** module, where learners design REST APIs from resources, URIs, HTTP methods, and status codes through data contracts, authentication, authorization, OpenAPI, idempotency, and testing with Java/Spring or equivalent platforms. **SPECIAL_NOTE is empty**, so the lesson covers this exact scope.

### After this lesson, you can

1. Distinguish internal diagnostic data from error info permitted to be returned to clients.
2. Spot leakage paths for **stack traces, SQL, tokens, infrastructure details, and personal data** across responses, headers, logs, traces, and gateways.
3. Design unified errors using HTTP statuses and **Problem Details** without copying raw exceptions verbatim.
4. Configure safe error responses in **Spring Boot/Spring MVC**, including validation and database failures.
5. Write automated tests proving public errors contain zero secrets while preserving investigation via request IDs.

## 2. Why Are Exception Messages Not API Contracts?

Exceptions are **language/framework-internal structures**; they can hold class names, line numbers, parameters, service calls, connections, and debug state. An API contract is an **external interface** that must remain stable, carry clear semantics, and obey information-disclosure policies.

For example, two completely different failures can map to the same safe 500 response:

- `SQLException` because the database is temporarily unreachable.
- `NullPointerException` in code due to an unforeseen programming bug.

Clients cannot fix either one by altering the request body. Returning raw exception names couples clients to volatile implementation details and gives attackers system reconnaissance data.

Conversely, an anticipated business failure like “shipped order cannot be cancelled” **should have a stable error code** and HTTP `409 Conflict`, yet still needs to disclose neither database constraints nor stack traces.

### 2.1. Public and internal boundaries

```mermaid
flowchart LR
    C[Client] --> E[API Gateway / Security filters]
    E --> H[Controller / Service]
    H --> D[(Database / PSP / Broker)]
    H --> M[Error mapping]
    M -->|Status + public code + safe detail + requestId| C
    H -->|Sanitized events| L[(Restricted logs / traces)]
    E -->|Sanitized access logs| L
    L --> O[Authorized Support / SRE / Security]
```

**Architectural rule:** the API returns **just enough information to use and recover from errors per contract**. Logs/tracing store **controlled diagnostic info** with dedicated access controls, retention, and secret-redaction measures. There is no default reason to expose stack traces, raw SQL, passwords, tokens, or internal hosts publicly.

## 3. Classifying Data That Must Be Hidden

| Category | Easily leaked examples | Impact | Handling rule |
| --- | --- | --- | --- |
| **Stack traces** | Packages, classes, methods, filenames, line numbers, framework versions | Exposes code structure and libraries | Never emit stack traces in public bodies, headers, or HTML error pages |
| **SQL/queries** | `SELECT`, `UPDATE`, table/column names, bind values, internal constraints | Exposes data model and real data | Map DB exceptions to public errors; restrict SQL logging as well |
| **Tokens and credentials** | `Authorization`, JWTs, API keys, session cookies, `Set-Cookie`, secrets, passwords | Account takeover if still valid | Strictly exclude from responses/logs/traces; use allowlists when logging |
| **Infrastructure addresses** | Hostnames, private IPs, service discovery, ports, DB URLs, buckets | Exposes topology and internal resources | Use public error messages, strip connection strings |
| **Internal paths** | Server file paths, module names, source paths, stack contexts | Helps fingerprint components and environment | Never reflect raw OS/framework errors |
| **Customer information** | Emails, phone numbers, addresses, financial IDs, order contents | Security and privacy breach | Return only authorized fields; mask in logs and error extensions |
| **Provider details** | Payment tenant names, PSP endpoints, internal error payloads, webhook secrets | Exposes third-party integrations and resources | Translate to public error codes, store controlled diagnostics |
| **Input validation values** | `rejectedValue` holding passwords/tokens, raw upload bodies | Leaks sensitive client-sent data | Return only permitted field names and rules, never raw sensitive values |

**Even a partial token string remains sensitive.** Do not assume masking the last four characters makes every credential safe. The safest policy is never collecting tokens in the first place; if tracing genuinely needs an identifier, use a one-way fingerprint with proper key management and access controls.

### 3.1. Leaks do not live only inside JSON

Surfaces to audit:

- **Response bodies:** JSON, XML, HTML error pages, text/plain, default servlet container error pages.
- **Response headers:** debug headers, `Server`, `X-Powered-By`, `Location` with private hosts, overly verbose `WWW-Authenticate` details, custom headers injecting exceptions.
- **Logs and distributed tracing:** raw URLs/query strings, request/response bodies, `Authorization`, cookies, MDC/baggage, span attributes.
- **Gateways, WAFs, CDNs, and meshes:** custom error pages, request samples, access logs, traffic mirrors, dashboards, or metric tags carrying sensitive data.
- **Support tools:** tickets, alert emails, screenshots, error reports, exception trackers, session replay tools.

A controller with a safe `@ExceptionHandler` still leaves a vulnerability if a gateway or security filter returns unredacted debug HTML. Verify the **actual end-to-end request path**, not just controller unit tests.

### 3.2. Do not trust “seemingly harmless” messages

All of these can leak info when concatenated into responses:

```text
ex.getMessage()
ex.toString()
Throwable.printStackTrace()
BindingResult.getFieldError().getRejectedValue()
DataAccessException.getMostSpecificCause().getMessage()
HttpClientException.getResponseBodyAsString()
```

The danger is **using unapproved data as public content**, regardless of the method name. A message may look harmless today yet include SQL bind values after a driver upgrade; therefore never build an API contract on raw exception prose.

## 4. Designing a Public Error Contract

### 4.1. Using HTTP status codes with proper semantics

Hiding sensitive details **does not mean every error returns 500**. Clients still need accurate HTTP codes to decide whether to fix the request, re-authenticate, resolve a conflict, or retry:

| HTTP status | When to use | Safe public info to include |
| --- | --- | --- |
| `400 Bad Request` | Invalid input syntax or parameters | Valid field names and fix guidance; never echo raw body |
| `401 Unauthorized` | Missing or invalid authentication | Auth instructions; `WWW-Authenticate` challenge if required by protocol |
| `403 Forbidden` | Authenticated but disallowed | Generic permission denial; avoid enumerating sensitive resources |
| `404 Not Found` | Not found or deliberately hidden resource | `RESOURCE_NOT_FOUND` code; never expose database queries |
| `405 Method Not Allowed` | Resource does not support the HTTP method | Must include `Allow` header listing supported methods |
| `409 Conflict` | Business state conflict | Public code like `ORDER_STATE_CONFLICT`, optionally allowed actions |
| `412 Precondition Failed` | HTTP conditional request failed | Guidance to reload representation/ETag if suitable |
| `415 Unsupported Media Type` | Unsupported body format | Publicly supported media types |
| `422 Unprocessable Content` | Valid syntax, violates processing rules per contract | Safe field names and validation codes |
| `429 Too Many Requests` | Rate limit exceeded | `Retry-After` when guidance can be offered |
| `500 Internal Server Error` | Unexpected server failure | Generic notice and `requestId`, zero internal details |
| `502 Bad Gateway` | Gateway received invalid upstream response | Generic notice; never dump upstream payloads |
| `503 Service Unavailable` | Service temporarily unavailable | May add `Retry-After`; never disclose DB/hostnames |
| `504 Gateway Timeout` | Gateway timed out waiting on upstream | Generic notice; retry only if safe/idempotent |

**Retry warning:** receiving `500` or `504` **does not prove** a POST operation went unprocessed. For order/payment requests with side effects, clients must retry using the **same idempotency key**, or look up status. Hiding error details must never make business outcomes ambiguous.

### 4.2. Problem Details per RFC 9457

A common format is **Problem Details** with media type `application/problem+json`. Standard fields:

- `type`: URI identifying the problem type; can be a stable public documentation URI or `about:blank`.
- `title`: short, stable, human-oriented summary.
- `status`: HTTP status code (body info must align with status line).
- `detail`: safe explanation for **this specific case**, never a stack trace.
- `instance`: URI identifying the specific occurrence if helpful and safe; **optional**.

Extension fields like `code`, `requestId`, `errors`, and `retryable` can be added once designed and published. Never embed arbitrary exception properties.

Business conflict example:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-2d403

{
  "type": "https://docs.example.test/problems/order-state-conflict",
  "title": "Action cannot be performed",
  "status": 409,
  "detail": "The order is no longer in a cancellable state.",
  "code": "ORDER_STATE_CONFLICT",
  "requestId": "req-2d403"
}
```

This is **intentional disclosure**: for someone authorized to view the order, knowing it cannot be cancelled helps correct the action. For an unauthorized caller, that same message could reveal the order exists. Therefore **authorization must run before returning business details**, and policy may return a generic `404` to prevent resource enumeration.

### 4.3. Allowlist for public error fields

Recommended field allowlist for public APIs:

| Field | Disclosable? | Condition |
| --- | --- | --- |
| `code` | Yes | Stable code catalog; never derived from exception/SQL constraint names |
| `title` | Yes | Approved strings, i18n-capable |
| `detail` | Yes | Safe strings or message templates using **controlled** parameters |
| `requestId` | Yes | Opaque ID containing zero tokens or PII |
| `fieldErrors[].field` | Conditional | Only field names from the public schema; never arbitrary parser paths |
| `fieldErrors[].message` | Conditional | Rule code or safe concise notice |
| `instance` | Conditional | Never contains access tokens, sensitive query strings, emails, or unauthorized IDs |
| `exception`, `stackTrace`, `sql`, `query`, `internalHost` | No | Reserved for controlled internal diagnostics |
| `token`, `password`, `secret`, `cookie`, `authorization` | No | Never stored in extensions, logs, or traces |

An **allowlist** approach is far more reliable than serializing an entire exception and scrubbing sensitive patterns with regexes. Regexes miss encoded tokens, key variations, multiline data, and newly added fields.

## 5. Error Mapping Rules: Stable, Useful, and Properly Scoped

### 5.1. Classify errors before handling

```mermaid
flowchart TD
    A[Receive exception or failure result] --> B{Client permitted to access resource?}
    B -->|No| C[401/403 or 404 per policy]
    B -->|Yes| D{Defined business error?}
    D -->|Yes| E[4xx with public code and approved message]
    D -->|No| F{Dependency/resource temporarily unavailable?}
    F -->|Yes| G[Appropriate 5xx, generic detail, and retry guidance]
    F -->|No| H[Generic 500 + requestId]
    E --> I[Safe response]
    G --> I
    H --> I
    C --> I
```

One Java exception does not always correspond to the exact same HTTP status in every context. For instance, `DataIntegrityViolationException` might be a duplicate unique key from a known **business conflict**, or a bug / corrupt internal state. Never automatically map **every** integrity failure to `409` with the raw constraint name; map based on the operation and **established business rules**.

### 5.2. Public error code catalog

Maintain a catalog such as:

| Public code | HTTP | Disclosable description |
| --- | ---: | --- |
| `INVALID_REQUEST` | 400 | Invalid request syntax/data |
| `AUTHENTICATION_REQUIRED` | 401 | Authentication required |
| `ACCESS_DENIED` | 403 | Insufficient permissions |
| `RESOURCE_NOT_FOUND` | 404 | Resource not found |
| `ORDER_STATE_CONFLICT` | 409 | Current state disallows the operation |
| `VERSION_PRECONDITION_FAILED` | 412 | Resource version no longer matches |
| `RATE_LIMITED` | 429 | Call limit exceeded |
| `INTERNAL_ERROR` | 500 | Unidentified system error |
| `UPSTREAM_UNAVAILABLE` | 503/502 | Dependent service temporarily unresponsive |

`code` must describe the **public error category**, never an exception class name like `Postgres23505UniqueKeyException` or table name `order_payment_details`. The contract should declare whether `code` is globally unique across the API and state the versioning policy for changes.

### 5.3. Never forward third-party responses verbatim

A payment gateway might return messages containing merchant IDs, account details, or internal system descriptions. A public API must not forward a PSP's raw body on 4xx/5xx. Instead:

1. Check if the third-party error code is documented and mappable to a public code.
2. Return only approved codes/explanations, such as `PAYMENT_NOT_AUTHORIZED`.
3. Record a **normalized operation ID** for internal reconciliation without exposing payment secrets in responses.
4. On timeouts where payment state is unknown, return an **in-progress state** or lookup endpoint; never assert payment failed without proof.

## 6. Spring Boot: Configuring Safe Default Error Responses

With **Spring Boot 3.x / Spring MVC 6** and Java 17+, errors traverse multiple layers: servlet container, Spring MVC, Spring Security, application services, and API gateways. These settings reduce debug info from Spring Boot's default error path:

```yaml
server:
  error:
    include-exception: false
    include-message: never
    include-stacktrace: never
    include-binding-errors: never
spring:
  mvc:
    problemdetails:
      enabled: true
```

This is a **recommended configuration**, which must be verified on your Spring Boot version and actual application responses. `spring.mvc.problemdetails.enabled` enables framework Problem Details support for many MVC exceptions; it **does not automatically guarantee** that custom exception handlers, filters, gateways, and third parties leak nothing.

**Never set `include-stacktrace: on_param` or `include-message: on_param` in public environments.** Allowing client-controlled debug parameters lets internet requests trigger sensitive output. Nor is disabling the Whitelabel Error Page sufficient on its own; containers/servers can still emit other error pages.

### 6.1. What to check beyond config files?

- Is a production profile **overriding** safe defaults from a shared profile or environment variables?
- Does any `@RestControllerAdvice` pass `ex.getMessage()` into `detail` or return `ResponseEntity.status(500).body(ex)`?
- Are there custom `ErrorAttributes`, `/error` handlers, servlet filters, or team-written error controllers?
- Are there GraphQL/gRPC-to-HTTP error translators or proxies forwarding raw upstream bodies?
- Do missing routes, wrong media types, unsupported HTTP methods, and JSON parse errors return **accurate codes** instead of being turned into 500 by a catch-all?
- When the Spring app is stopped, what pages do the reverse proxy and container serve? Do they leak paths, stack traces, server banners, or error details?

Config lines are only the **baseline defense**. Public disclosure policies must hold uniformly across the entire request path.

## 7. Spring MVC: Safely Mapping Exceptions to Problem Details

The example below uses Java 17+, Spring Boot 3, and Spring MVC 6. It illustrates two error classes:

- **Expected business error**: `OrderStateConflictException`, mapped to `409` with a fixed safe message.
- **Database infrastructure error**: `DataAccessException`, mapped to `500`, returning a generic message and logging only selected diagnostic properties to controlled logs.

The code intentionally **does not serialize exceptions** and **never puts `ex.getMessage()` into responses**.

```java
package example.api;

import java.net.URI;
import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataAccessException;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.context.request.WebRequest;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;

@RestControllerAdvice
public class SafeApiErrorHandler extends ResponseEntityExceptionHandler {

    private static final Logger log =
            LoggerFactory.getLogger(SafeApiErrorHandler.class);

    // Application-defined business exception; returned messages come
    // from a public catalog, never directly from the exception.
    @ExceptionHandler(OrderStateConflictException.class)
    public ResponseEntity<ProblemDetail> orderConflict(
            OrderStateConflictException ex) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                "The order is no longer in a state that allows this action.");
        problem.setTitle("Action cannot be performed");
        problem.setType(URI.create(
                "https://docs.example.test/problems/order-state-conflict"));
        problem.setProperty("code", "ORDER_STATE_CONFLICT");

        return ResponseEntity.status(HttpStatus.CONFLICT)
                .cacheControl(CacheControl.noStore())
                .body(problem);
    }

    @ExceptionHandler(DataAccessException.class)
    public ResponseEntity<ProblemDetail> databaseFailure(
            DataAccessException ex) {

        String incidentId = UUID.randomUUID().toString();

        // Safe log: omit exception message, SQL, or bind values.
        log.error("database_failure incidentId={} exceptionType={}",
                incidentId, ex.getClass().getSimpleName());

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.INTERNAL_SERVER_ERROR,
                "The system cannot process the request right now. Please try again later.");
        problem.setTitle("Internal Server Error");
        problem.setType(URI.create(
                "https://docs.example.test/problems/internal-error"));
        problem.setProperty("code", "INTERNAL_ERROR");
        problem.setProperty("requestId", incidentId);

        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                .cacheControl(CacheControl.noStore())
                .header("X-Request-ID", incidentId)
                .body(problem);
    }

    @Override
    protected ResponseEntity<Object> handleMethodArgumentNotValid(
            MethodArgumentNotValidException ex,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.BAD_REQUEST,
                "Request data is invalid.");
        problem.setTitle("Invalid Request");
        problem.setProperty("code", "INVALID_REQUEST");

        // Never return getRejectedValue(), raw binding result, or
        // free-form messages from exceptions/validators.
        return handleExceptionInternal(ex, problem, headers, status, request);
    }
}
```

`OrderStateConflictException` is an **application-defined business exception** that must exist in the real project. The snippet focuses on error handling and omits controllers, databases, and security config.

**Why extend `ResponseEntityExceptionHandler`?** Spring MVC already maps many HTTP/framework exceptions. Keeping the framework's handling prevents a custom catch-all from accidentally turning `405` into `500` or dropping `Allow`; the validation override delegates to `handleExceptionInternal` to flow through the proper response pipeline.

### 7.1. Beware of catch-all `Exception.class`

A handler like:

```java
@ExceptionHandler(Exception.class)
public ResponseEntity<?> error(Exception ex) {
    return ResponseEntity.status(500).body(ex.getMessage());
}
```

has **two bugs**:

1. Returns the raw message outside.
2. Sweeps valid framework HTTP errors into `500`, such as routing, method, or media-type errors, if caught by this handler.

If the system needs a general fallback, ensure it handles only **unrecognized failures**, emits a stable body, and is tested against all key statuses. For framework errors, prefer Spring MVC's standard extension hooks. For failures occurring **before DispatcherServlet** (e.g., Spring Security filters, reverse proxies), configure dedicated handlers at those layers.

The `databaseFailure` snippet returns generic `500` for unclassified DB failures. When business logic explicitly recognizes a specific unique constraint and knows the request conflicts, it can map to `409` with a **public code**. Never copy raw constraint names or SQL into `detail`.

### 7.2. Limiting diagnostic content directly in Java

Avoid:

```java
// Wrong: client receives implementation info and exception data.
return ResponseEntity.internalServerError()
        .body(Map.of("error", ex.toString(), "stack", ex.getStackTrace()));
```

Prefer:

```java
// Idea: select from an approved catalog.
ProblemDetail p = ProblemDetail.forStatusAndDetail(
        HttpStatus.INTERNAL_SERVER_ERROR,
        "The request could not be completed. Please try again later.");
p.setProperty("code", "INTERNAL_ERROR");
return ResponseEntity.status(500).body(p);
```

Internal logs should also avoid blindly doing `log.error("failed", ex)` on every request because **exception messages and nested causes can hold SQL parameters, tokens, or third-party payloads**. When stack traces are needed for troubleshooting, send them only to protected sinks after evaluating allowed data collection, using sampling, access controls, retention, and explicit filters.

## 8. Validation: Return Fix Criteria, Never Echo Sensitive Data

When a request fails validation, the client needs to know **which field failed and which rule was violated**, without needing the server to echo back the submitted value.

Example request:

```http
POST /api/users HTTP/1.1
Content-Type: application/json

{
  "email": "person@example.test",
  "password": "<secret-value>",
  "age": -1
}
```

A **dangerous response** contains:

```json
{
  "field": "password",
  "rejectedValue": "<secret-value>",
  "exception": "Invalid password: <secret-value>"
}
```

A **much better response**:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://docs.example.test/problems/invalid-request",
  "title": "Invalid Request",
  "status": 400,
  "detail": "One or more data fields are invalid.",
  "code": "INVALID_REQUEST",
  "errors": [
    {"field": "age", "code": "MIN_VALUE"},
    {"field": "password", "code": "PASSWORD_POLICY"}
  ]
}
```

The `PASSWORD_POLICY` code can accompany public guidance on length or complexity if policy allows; there is never a need to return the password value or full rule engine details. Field names in `errors[].field` must be checked against the **public schema**, especially when derived from nested property paths produced by validation libraries.

### 8.1. Fields can be sensitive even when not named password

`token`, `authorizationCode`, `refreshToken`, `clientSecret`, `otp`, `cardNumber`, `cvv`, and `sessionCookie` are obvious examples; however, `comment`, `document`, `metadata`, `searchQuery`, `phone`, `address`, and `filename` can also hold sensitive user- or system-supplied data.

Therefore:

- Avoid echoing the **full request body** in error responses.
- Avoid logging raw bodies/query strings to access logs and APMs by default.
- For failing fields, publish **fixed rule codes** and public field names.
- For customer-facing fix hints, use static prose or templates with approved parameters (such as `min=1`, `max=100`), never interpolating arbitrary input.

## 9. SQL and Database Errors: Map Without Exposing Schemas

A database exception can contain:

- Database/schema/table/column names or unique constraint names.
- SQL statements, stored procedure names, syntax error offsets.
- Bind parameters (email addresses, customer IDs, tokens, or business payloads).
- Hostnames, database usernames, JDBC URLs, query plans, and driver details.

For example, a client registers an account with a duplicate email. If the contract states email collisions are reported, return:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://docs.example.test/problems/account-conflict",
  "title": "Cannot create account",
  "status": 409,
  "detail": "Registration information conflicts with an existing account.",
  "code": "ACCOUNT_CONFLICT"
}
```

However, **account recovery or login** APIs often need to prevent **account enumeration**, so messages intentionally avoid confirming whether an email exists. Security policy per flow—not SQL constraints—governs the public message.

### 9.1. Never assume every SQL failure is the client's fault

| DB scenario | API handling to consider | What must NOT be returned |
| --- | --- | --- |
| Business-mapped unique conflict | `409` with stable public code | Unique index name, email/SQL values |
| Optimistic lock failure | `409`, or `412` when HTTP `If-Match` precondition fails | Entity/JPA class name, UPDATE SQL |
| DB out of connections / pool exhausted | `500`/`503` per design and recoverability | JDBC URL, hostname, credentials |
| SQL syntax bug | Generic `500` | SQL statement, error offset, stack trace |
| Migration missing table/column | Generic `500`, alert operations | Schema, internal migration ID |
| Query timeout | Appropriate 5xx, conditional retry guidance | Query plan or bind values |

SQL may need to be logged for **performance tuning**; when doing so, audit logging settings across ORMs, JDBC proxies, slow query logs, and database services. Even when logging query templates, protect SQL literals and parameters. Never leave debug/trace modes containing bind values enabled in public environments without strict controls.

### 9.2. Separating root cause from client response code

```text
Internal cause:
    DataIntegrityViolationException
      -> unique constraint "ux_orders_idempotency_scope"

Application policy:
    same idempotency key + same payload -> return previous result
    same idempotency key + different payload -> 409 IDEMPOTENCY_CONFLICT

Public response:
    409 + code="IDEMPOTENCY_CONFLICT" + safe detail
```

Never blindly catch every unique constraint and return `409`: a key collision can stem from a **legitimate retry**, where the API must **return the already-processed result**. This ties directly into REST API idempotency design.

## 10. Tokens, Cookies, and Credentials in Errors

Credentials can surface when clients send requests, gateways verify tokens, servers call upstreams, or HTTP libraries log failures. Protect **ingress, processing, and logging paths** alike.

### 10.1. Core rules

- Never place values of `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, `X-API-Key`, access/refresh tokens, client secrets, or passwords in `detail`, `instance`, `type`, custom headers, or tracing baggage.
- Never pass credentials in query strings/URLs, as URLs frequently land in access logs, browser histories, referers, and monitoring reports.
- On auth errors, return 401/403 with approved prose; never say “JWT signature expected secret XYZ”.
- `WWW-Authenticate` may be required by the authentication scheme in use, yet challenge values must follow **protocol specs and safe disclosure policies**. Never embed tokens or secret failure reasons inside it.
- Never put real tokens in test fixtures, documentation examples, screenshots, or tickets; use synthetic values incapable of signing in.

### 10.2. Example 401 response

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Valid authentication credentials are required.",
  "code": "AUTHENTICATION_REQUIRED"
}
```

`WWW-Authenticate` here illustrates a Bearer challenge; real apps must configure their exact OAuth 2.0/Bearer token profile. Standard protocol error codes like `invalid_token` may appear when specified, yet never return **raw tokens, signing keys, sensitive claims, or stack traces**.

**Note:** when a system reports “token expired”, clients can sometimes refresh. Never echo the original token or decode full JWT claims inside the error body to assist debugging. If refresh fails, follow the standard re-authentication flow.

## 11. Spring Security, API Gateways, and Out-of-Controller Errors

In Spring Security, authentication failures are typically handled by `AuthenticationEntryPoint` and authorization failures by `AccessDeniedHandler`. These can fire **before a request reaches a controller**, so `@RestControllerAdvice` is not the only layer involved.

**Conceptual** configuration for a bearer-token API:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/public/**").permitAll()
            .anyRequest().authenticated())
        .exceptionHandling(errors -> errors
            .authenticationEntryPoint(safeAuthenticationEntryPoint)
            .accessDeniedHandler(safeAccessDeniedHandler));
    return http.build();
}
```

`safeAuthenticationEntryPoint` and `safeAccessDeniedHandler` are beans that must emit safe JSON responses **and** challenges matching the authentication mechanism; the snippet above is a skeleton, not a complete security config. With OAuth2 Resource Server, combine default bearer handling and custom policies carefully so mandatory headers are never lost.

### 11.1. Writing filter responses safely

Handlers must:

1. Select the appropriate status (`401` or `403`) and set `Content-Type: application/problem+json`.
2. Send bodies from **approved templates**, never `AuthenticationException.getMessage()` or `AccessDeniedException.getMessage()`.
3. Preserve `WWW-Authenticate` when a challenge is required.
4. Never echo tokens, usernames, detailed auth causes, or sensitive URL queries.
5. Include a request ID generated and propagated safely across layers.

Never catch `AccessDeniedException` and turn it into `500`; that both violates the contract and distorts monitoring.

### 11.2. Gateways, WAFs, CDNs, reverse proxies

When a gateway times out or an upstream drops, proxies can generate HTML/JSON error pages on their own. Enforce the same policy across every hop:

| Layer | Error types | What must be verified |
| --- | --- | --- |
| Gateway | 502/503/504 | Zero upstream URLs, private hostnames, or proxy stack traces |
| WAF | Blocked requests, rate limits | Never expose detection rules or internal config; accurate status |
| Reverse proxy | Missing routes, unsupported methods | Never expose server banners, file paths, or default HTML pages |
| CDN | Error caching | Appropriate TTL/cache keys; never cache errors holding another user's info |
| Service mesh | Retries/circuit breakers | Never forward raw upstream exceptions; avoid non-idempotent retries |

`Server`, `Via`, `X-Powered-By`, or version headers may leak depending on layer policies. Inspect actual received headers, while remembering **hiding banners does not replace patching or access control**. Pay special attention when CDNs or gateways cache `500`/`403` under keys omitting user identity: that can expose another user's response or cause widespread outages. Error responses carrying personal context need proper cache rules, such as `Cache-Control: no-store`.

## 12. Safe Logging and Tracing: Investigate Without Collecting Secrets

Hiding data from responses is **half the problem**. If controllers omit tokens while access logs, APM agents, or exception trackers still capture raw tokens, secrets are copied into secondary stores readable by unauthorized staff.

### 12.1. Which fields to record?

A structured error log record might look like:

```json
{
  "timestamp": "2026-11-18T10:20:30Z",
  "level": "ERROR",
  "event": "api_request_failed",
  "requestId": "req-7df82",
  "traceId": "trace-15f0",
  "routeTemplate": "/api/orders/{orderId}",
  "httpMethod": "GET",
  "httpStatus": 500,
  "publicErrorCode": "INTERNAL_ERROR",
  "internalFailureCategory": "DATABASE_UNAVAILABLE",
  "durationMs": 842
}
```

The example uses a **route template** instead of the raw URL `/api/orders/<id>` or query string, minimizing personal data and preventing unbounded metric cardinality. `internalFailureCategory` stays solely inside access-controlled internal monitoring; public responses send only `INTERNAL_ERROR`.

Diagnostic data normally sufficient for initial triage:

- Timestamp, environment, service, deployment version, and region.
- Normalized **opaque** `requestId` or `traceId`.
- Method, **route template**, HTTP status, public error code.
- Classified cause category, latency, dependency category, and retry status.
- Never store `Authorization`, cookies, bodies, query strings, or exception messages by default.

**Client-sent request IDs are not implicitly trustworthy.** If accepting `X-Request-ID`, validate length, character set, and usage to prevent log injection or cardinality abuse; consider replacing with a gateway-generated ID. Never let a token or email serve as a `requestId`.

### 12.2. Allowlists beat blacklists

Instead of:

```text
log(request.headers, request.body, exception)
then remove "password" and "token" with regex
```

implement:

```text
safeEvent = {
    requestId: generatedOrValidatedRequestId,
    routeTemplate: matchedPublicRouteTemplate,
    method: request.method,
    status: response.status,
    errorCode: approvedErrorCode,
    durationMs: elapsedTime
}
log(safeEvent)
```

**Avoiding collecting sensitive data upfront** cuts risk far more effectively than trying to scrub secrets after they enter log pipelines. If additional fields are required during an incident, use field-level allowlists, short expiry, formal approval, and access auditing.

### 12.3. Classifying diagnostic storage locations

| Storage | Suitable data | Controls required |
| --- | --- | --- |
| API response | Public code, safe detail, opaque requestId | Zero secrets, appropriate cache policy |
| Access log | Route template, status, latency, requestId | Never log raw Authorization/Cookie/query/body |
| Application log | Event category, service state, dependency type | Structured logging, role-based access, retention |
| Distributed trace | Span name, duration, sanitized attributes | Never insert tokens/PII into spans/baggage |
| Incident forensic store | Evidence strictly needed for approved investigations | Tight access control, auditing, encryption, TTL, and PII handling |

Fields like `db.statement`, `http.request.header.authorization`, `url.full`, `http.request.body`, and `exception.message` can be auto-collected by **instrumentation** or libraries. Inspect exporter and agent configs—not just `logger.info()` calls in application code.

### 12.4. Operational signals to monitor

- 4xx/5xx rates by **route template and method**, without raw IDs in labels.
- Recovery time and 502/503/504 frequency by dependency category.
- `INTERNAL_ERROR` spikes after deployments, with request IDs linked to logs.
- Validation errors by **public field code**, avoiding logging rejected values.
- 401/403/429 counts and anomaly trends, without logging credentials.
- Automated checks for **secret exposure** across responses, logs, and traces.

For investigating a failing request, the workflow should be: user provides `requestId` → support checks sanitized events → if escalation is needed, authorized engineers access deeper diagnostics. Never ask users to send access tokens or passwords to support.

## 13. Testing Error Contract Security

Proper testing goes beyond `status == 500`; it must prove responses **contain zero secrets** while retaining mandatory protocol metadata.

### 13.1. Test matrix

| Error-triggering scenario | Status or protocol requirement | Non-leakage verification |
| --- | --- | --- |
| Database unavailable | 500/503 per contract | No JDBC URL, private host, SQL, or table names |
| SQL syntax bug | 500 | No statement, class name, or stack trace |
| Recognized unique conflict | 409 per business logic | No unique constraint name or bind values |
| Malformed request JSON | 400 | No raw body, parser stack trace |
| Password/token validation | 400/422 per contract | No `rejectedValue`, raw password, or token |
| Missing token | 401, matching challenge | No internal auth-server info |
| Invalid or expired token | 401 per policy | Never echoes token, signing key, or sensitive JWT claims |
| Authenticated but lacking permission | 403 or 404 per policy | Does not reveal existence of unauthorized resources |
| Wrong HTTP method | 405 with `Allow` | Not turned into 500 by a catch-all |
| Wrong media type | 415 | Never dumps raw request or exception |
| Gateway upstream timeout | 504 | No hostname/path/upstream body |
| Rate limit | 429, `Retry-After` when applicable | Reveals no internal defense thresholds |
| Failure inside filter or gateway | Status matching the layer | No debug HTML, raw exception, or token |

Test **response bodies, headers, and gateway/CDN-substituted responses**. If data flows into logging/tracing during tests, verify allowed sinks too.

### 13.2. Spring MVC test using synthetic secret sentinels

A useful technique is throwing errors carrying a fake **sentinel** like `SYNTHETIC_TEST_SECRET_42` in the exception message. Tests assert that the sentinel never appears in responses, regardless of how exceptions are handled.

Minimal test for `SafeApiErrorHandler` from section 7:

```java
package example.api;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@WebMvcTest(controllers = SafeErrorContractTest.FailureController.class)
@Import(SafeApiErrorHandler.class)
class SafeErrorContractTest {

    @Autowired
    MockMvc mockMvc;

    @RestController
    static class FailureController {
        @GetMapping("/test/unsafe")
        String fail() {
            throw new DataIntegrityViolationException(
                    "SELECT * FROM internal_orders; SYNTHETIC_TEST_SECRET_42");
        }
    }

    @Test
    void databaseExceptionMustNotLeakToPublicResponse() throws Exception {
        MvcResult result = mockMvc.perform(get("/test/unsafe"))
                .andExpect(status().isInternalServerError())
                .andReturn();

        String body = result.getResponse().getContentAsString();
        assertThat(MediaType.parseMediaType(
                result.getResponse().getContentType())
                .isCompatibleWith(MediaType.APPLICATION_PROBLEM_JSON))
                .isTrue();
        assertThat(body)
                .contains("INTERNAL_ERROR")
                .doesNotContain("SYNTHETIC_TEST_SECRET_42")
                .doesNotContain("SELECT *")
                .doesNotContain("internal_orders")
                .doesNotContain("DataIntegrityViolationException");
    }
}
```

This is a test example for an app with Spring Boot Test, Java 17, and `SafeApiErrorHandler`; add matching dependencies and config in your project. **Never use real secrets**, even in tests. You can extend assertions to scan all response headers for sentinels. This test covers a **controller path**, not security filter, gateway, or logging exporter behavior.

### 13.3. Testing Spring Security errors and end-to-end paths

Add tests spanning the security chain and integration environment:

1. Send requests with no bearer token and invalid synthetic tokens; assert `401` responses omit tokens and carry proper challenges.
2. Send authenticated requests lacking permissions; check `403`/`404` per policy without leaking resource details.
3. Send `PUT` to a resource supporting only GET/POST; verify `405` and `Allow`.
4. Send malformed JSON and invalid inputs containing sentinels; verify responses and logs do not echo them.
5. Trigger upstream/gateway failures in a test environment; verify public error pages lack private hosts or upstream payloads.
6. Inspect emitted traces/spans and log samples in tests, confirming zero tokens, cookies, or raw request bodies appear.

A `MockMvc` test normally **bypasses** CDNs, ingresses, WAFs, or production API gateways. Therefore include at least one layer of end-to-end tests targeting errors emitted by those components.

### 13.4. Regression-proof contract tests

For every public error code, verify:

```text
status line matches body.status
Content-Type is expected
problem.type and code belong to public catalog
detail is approved and contains no exception-derived text
response body/headers contain no synthetic secrets
401 retains required WWW-Authenticate
405 retains required Allow
retry-related headers follow the documented policy
the same input class maps to the same public error code
```

Also test across locales, API versions, and debug settings so an obscure path cannot accidentally re-enable stack traces. If QA uses snapshot tests, ensure snapshots never hold real tokens or PII.

## 14. Operational Procedure When Suspecting Error Data Leakage

Suppose an endpoint is discovered returning raw `Authorization` headers or database details in responses. That is a security incident, not merely a JSON formatting bug.

Practical response steps:

1. **Scope the exposure:** which endpoint, deployment versions, secret/data types, and time window; check whether data remains in gateways, logs, CDNs, or alerts.
2. **Stop further leaks:** fix/lock down the leaking path, configure safe error handlers, disable public debug flags; consider restricting endpoint access under approved procedures.
3. **Protect exposed credentials:** revoke/rotate tokens, API keys, or secrets if potentially compromised; assess validity windows, permission scopes, and usage trails.
4. **Check secondary systems:** logs, traces, error trackers, tickets, proxy caches, report copies; execute deletion/redaction per retention and legal policies.
5. **Assess impact:** determine which data was actually externally observable; coordinate with security and data owners on any mandatory notifications.
6. **Remediate and prevent:** add sentinel regression tests, audit production configs, review coding guidelines and log permissions, and verify effectiveness post-deploy.
7. **Document:** incident ID, root cause, detection/remediation timestamps, owner, and action-item deadlines.

Never delete one log line in a UI and assume a secret is safe: data may have replicated to multiple sinks. Conversely, preserve necessary forensic evidence per authorized policy so retention cleanup neither destroys auditability nor violates compliance obligations.

## 15. Practice Exercise: Designing Safe Errors for an Orders API

### 15.1. Prompt

A Spring Boot system exposes routes:

- `POST /api/orders`: creates an order; client sends `Idempotency-Key`.
- `GET /api/orders/{id}`: reads an order within the caller's permission scope.
- `PATCH /api/orders/{id}`: updates select fields when the order is in a valid state, using `If-Match`.

The app currently contains:

```java
@ExceptionHandler(Exception.class)
ResponseEntity<Object> failure(Exception ex) {
    return ResponseEntity.status(500).body(
        java.util.Map.of(
            "message", ex.getMessage(),
            "cause", ex.toString()));
}
```

In production, failures can include: malformed JSON, missing token, user unauthorized to view order, duplicate idempotency key with different payload, stale `If-Match`, database timeout, and gateway unable to reach upstream.

**Requirements:**

1. Identify at least **five risks** in the current handler, including data leakage and wrong HTTP statuses.
2. Map each scenario to HTTP status and public code, distinguishing controller, security filter, and gateway failures.
3. Design Problem Details for `500` containing zero stack traces, SQL, tokens, or private hosts while including `requestId`.
4. Propose incident logging rules: which fields are collected, which are forbidden?
5. Explain how to handle POST timeouts when it is unknown whether the order was created.
6. Write at least three tests using **synthetic secrets** proving safe responses. At least one test must traverse the gateway or security filters.

### 15.2. Reference solution guide

| Scenario | Suggested status | Public code and notes |
| --- | --- | --- |
| Unparseable JSON | 400 | `INVALID_REQUEST`, do not echo body |
| Missing valid token | 401 | `AUTHENTICATION_REQUIRED`, preserve proper challenge |
| Unauthorized to view order | 403 or 404 per policy | `ACCESS_DENIED` or `RESOURCE_NOT_FOUND`, reveal nothing about another user's order |
| Same idempotency key, different payload | 409 | `IDEMPOTENCY_CONFLICT`, do not print original request |
| PATCH with mismatched If-Match | 412 | `VERSION_PRECONDITION_FAILED`, do not print sensitive entity state |
| Database connection failure | 500/503 per contract | `INTERNAL_ERROR` or `SERVICE_UNAVAILABLE`, no host/SQL |
| Upstream unreachable via gateway | 502/503/504 depending on actual fault | Generic message and requestId |

**Five core risks:** (1) SQL/stack traces in `message`; (2) credentials or customer data in nested causes; (3) framework classes and infrastructure leaked via `toString`; (4) all 4xx failures turned into 500; (5) clients cannot tell whether to fix inputs, re-auth, or retry; (6) responses lack error codes and correlation IDs; (7) gateways may still leak data even after the controller is fixed.

**POST timeout:** if the client receives no response, the server may have committed order creation. The client retries using the **same `Idempotency-Key`** and payload, or queries the result via ID/operation URL if available. The server persists key + fingerprint + result durably to prevent creating two orders. Never advise retrying POST with a new key solely because 500/504 occurred.

**Minimum tests:** (a) Database exception holding `SYNTHETIC_TEST_SECRET_42` leaks nowhere in body/headers; (b) password/token validation has synthetic rejected values that do not appear in responses; (c) invalid synthetic token fails in Spring Security or gateway with the right status and zero echo. When a test telemetry sink exists, check logs/traces too.

## 16. Final Checklist

- [ ] Every API error returns an HTTP status matching the actual situation, never collapsing all failures into 500.
- [ ] `ProblemDetail` contains only approved public fields; never serializes Throwable, SQL exceptions, or upstream responses directly.
- [ ] `detail` and `title` never use raw `ex.getMessage()`, `ex.toString()`, or stack traces.
- [ ] Zero tokens, passwords, cookies, secrets, DB URLs, table/constraint names, private hosts, or unauthorized PII appear in bodies/headers.
- [ ] Validation returns only published field names and error codes; never returns sensitive `rejectedValue` data.
- [ ] Mappings preserve required protocol headers, especially `WWW-Authenticate` on 401 and `Allow` on 405.
- [ ] Spring Boot production blocks client-triggered stack traces/messages via debug parameters; final resolved configs are verified after profiles apply.
- [ ] Security entry points, access denied handlers, `/error`, gateways, WAFs, and CDNs enforce safe error policies.
- [ ] Logs/traces use allowlists, route templates, and controlled request IDs; minimize secrets at collection time.
- [ ] Access controls, retention, audits, and deletion/reconciliation workflows govern all diagnostic sinks.
- [ ] Tests use synthetic sentinels and verify response bodies/headers across paths from controllers to gateways.
- [ ] For POST operations with side effects, clients and servers maintain an idempotency contract so timeout recovery never duplicates work.

## 17. Conclusion

REST API errors must be **clear enough for clients** while **never becoming an exfiltration channel for internal data**. Stack traces, SQL queries, tokens, cookies, credentials, private hostnames, source paths, and sensitive data must not appear in public responses. Instead, return **accurate HTTP statuses**, Problem Details with **stable public codes**, safe prose, and a `requestId` to link investigations.

To achieve this in Java/Spring, govern the **entire error path**: controllers, validation, exception handlers, Spring Security, gateways, and proxies—while limiting what logs and traces collect. Ultimate assurance comes from **information allowlists, access control, production hardening, and testing with synthetic secrets**, not merely hiding a stack-trace page.
