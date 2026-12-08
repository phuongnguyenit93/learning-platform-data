# Returning Stack Traces, Tokens, or Topology in Errors

When an API fails, the response is often sent to the client before operators have full details to investigate. If the application returns raw stack traces, exception text, access tokens, SQL statements, file paths, or internal service addresses, a routine error turns into an information source for attackers. Those details help infer frameworks, libraries, directory layouts, table names, hostnames, ports, service accounts, or how authentication works.

**Error information disclosure** is the exposure of internal information through error responses, headers, redirects, logs, or diagnostic channels that the recipient is not authorized to see. Frequently leaked items include stack traces, tokens/cookies, secrets, topology, internal hostnames, private IP ranges, filesystem paths, SQL, runtime configs, and exception messages echoing input data.

An API must separate two goals: the client receives a stable error contract sufficient to understand why the request failed and how to react; operations receives controlled internal diagnostics for investigation. Public responses must never act as a raw dump for logs or exceptions.

In API Security, failures can occur in authentication, authorization, validation, business workflows, databases, downstream services, or infrastructure. Each layer should return appropriate information while obeying the same rule: disclose only what the caller needs, never expose credentials or internal architecture, and include a correlation ID linking the response to internal events.

After reading this lesson, you will be able to:

- Identify sensitive information commonly leaked through error responses and headers.
- Distinguish safe client-facing messages from internal diagnostics.
- Design an error contract with stable error codes, proper status codes, and correlation IDs.
- Use centralized exception handling in Spring Boot without returning stack traces.
- Redact tokens, cookies, secrets, and personal data from responses, logs, and traces.
- Prevent exposing topology, dependencies, filesystem paths, SQL, and software versions.
- Handle authentication/authorization errors without aiding account enumeration.
- Write tests verifying responses omit internal details across failure scenarios.

## 1. Why is returning overly detailed errors an anti-pattern?

Attackers rarely need a full exploit on their very first request. They can send malformed inputs, invalid tokens, nonexistent IDs, or requests to unknown routes simply to observe differences in responses. Each difference reveals pieces of system architecture and state.

Dangerous response example:

~~~text
org.springframework.dao.InvalidDataAccessResourceUsageException:
PreparedStatementCallback; bad SQL grammar
[select * from customer_account where tenant_id = 17 and id = ?]
at com.example.billing.repository.CustomerRepository.findById(...)
at com.example.billing.service.CustomerService.getCustomer(...)
Caused by: org.postgresql.util.PSQLException:
ERROR: relation "customer_account" does not exist
Host: db-prod-03.internal.example
~~~

The response above reveals:

- The framework and database driver.
- Internal package, class, and method names.
- Table names and data structure.
- The production database hostname.
- The failure type and exact code location.

Attackers can use these details to tailor payloads, probe other endpoints, or target specific technologies. If the response also echoes request headers or context, the risk escalates sharply.

### 1.1. Types of information that should not be returned to callers

| Information type | Example | Risk |
|---|---|---|
| Stack trace | Class, package, line number, call chain | Technology fingerprinting and code mapping |
| Exception message | SQL, hostname, file path, raw input | Exposes schema, infrastructure, or input data |
| Credentials | Bearer token, refresh token, cookie, API key | Session hijacking or API calls as the caller |
| Secret/key material | Private key, webhook secret, database password | Forgery, decryption, or system access |
| Network topology | Internal IP, hostname, port, service name | Aids lateral movement and SSRF targeting |
| Filesystem details | Absolute path, mount, username, temp directory | Reconnaissance and path-exploitation aid |
| Runtime/config | Profile, environment variable, feature flag, config value | Reveals trust boundaries and weak configs |
| Database details | Query, table, column, constraint name | Aids injection and data model discovery |
| Identity details | Account existence, lock status, internal roles | Account enumeration and privilege mapping |
| Dependency details | Library versions, upstream URLs, vendor responses | Fingerprinting and targeting known CVEs |

Not every technical detail is a secret. Still, public responses must fit the caller's needs; unnecessary details belong in internal channels.

### 1.2. Error information disclosure compounds other vulnerabilities

A stack trace alone may not grant privilege escalation. However, combined with SSRF, path traversal, SQL injection, broken access control, or dependency flaws, internal details drastically lower exploitation effort.

Example:

1. An endpoint taking a URL returns a DNS error containing an internal hostname and IP.
2. The attacker learns a metadata service or admin endpoint exists.
3. They adjust input to steer requests toward the newly discovered network segment.
4. If egress policies and SSRF validation are weak, the initial error enables unauthorized access.

Thus, error handling is part of defense-in-depth. It does not replace authentication, authorization, input validation, or network segmentation, yet it reduces intelligence available to attackers.

## 2. Error responses and internal diagnostics serve different purposes

A well-designed handler produces two representations from a single failure:

- **Client-facing error:** HTTP status, stable error code, brief message, correlation ID, and actionable guidance.
- **Internal diagnostic event:** exception type, stack trace when needed, service/route, verified actor context, dependency, trace ID, and reason code; stored in an access-controlled internal system.

Example client response:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/internal-error",
  "title": "Internal server error",
  "status": 500,
  "code": "INTERNAL_ERROR",
  "detail": "The request could not be completed.",
  "instance": "/api/orders",
  "requestId": "req-7f31"
}
~~~

In internal logs, the same request can emit an event containing exception class, stack trace, downstream service alias, and database operation name. That event is never sent back to the caller and is protected as sensitive data.

### 2.1. Reveal only what the caller needs to know

Callers typically need:

- Whether the request failed.
- Which failure category occurred: invalid input, unauthenticated, unauthorized, conflict, or transient failure.
- Whether they can fix input or retry.
- An error code for programmatic handling and support lookup.
- A request/correlation ID to reference with support.

Callers typically do not need:

- Application class or method names.
- Stack traces or line numbers.
- SQL queries or table names.
- Internal hostnames, private IPs, or service ports.
- Token or cookie contents.
- Secrets, internal key IDs, or secret store paths.
- Verbatim exception messages from databases, HTTP clients, or parsers.

### 2.2. Do not turn safe messages into useless messages

Generic errors do not mean every failure returns the same status and identical message. The API still needs a clear contract:

- 400 Bad Request: request violates input contract.
- 401 Unauthorized: missing or invalid credentials; may include appropriate WWW-Authenticate.
- 403 Forbidden: authenticated caller lacks permission, when policy does not hide resource existence.
- 404 Not Found: resource does not exist or is intentionally hidden to avoid confirming existence.
- 409 Conflict: current state conflicts with the requested operation.
- 413 Content Too Large: request exceeds size limits.
- 415 Unsupported Media Type: media type is unsupported.
- 429 Too Many Requests: rate limit exceeded; may provide Retry-After.
- 500 Internal Server Error: unexpected server-side error.
- 502/503/504: gateway error, service unavailable, or timeout depending on the API's role.

Messages can be concise yet meaningful for client handling. Never return 500 for ordinary validation errors; equally, never return internal internals just to explain a 500.

## 3. Designing a stable error contract

An API should define a consistent error format, versioned or maintained cleanly. RFC 9457 Problem Details for HTTP APIs provides a standard schema with fields like type, title, status, detail, and instance. Extension fields like code and requestId can be added.

Example:

~~~json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Request validation failed",
  "status": 400,
  "code": "VALIDATION_ERROR",
  "detail": "One or more fields are invalid.",
  "requestId": "req-93ac",
  "errors": [
    {
      "field": "quantity",
      "code": "OUT_OF_RANGE",
      "message": "Quantity must be between 1 and 20."
    }
  ]
}
~~~

Include only field names and validation reasons helpful to the client. Never echo raw values if they could hold passwords, tokens, personal data, or sensitive payloads. Never dump the full rejected object into errors.

### 3.1. Stable error codes, flexible messages

Clients should branch on code or type rather than parsing prose messages. Examples:

| Code | Meaning |
|---|---|
| VALIDATION_ERROR | Input fails contract requirements |
| AUTHENTICATION_REQUIRED | Valid credentials are missing |
| INVALID_CREDENTIAL | Supplied credentials are invalid |
| ACCESS_DENIED | Not permitted to execute the action |
| RESOURCE_NOT_FOUND | Resource does not exist or is not disclosed |
| STATE_CONFLICT | Operation conflicts with current state |
| RATE_LIMITED | Request limit exceeded |
| DEPENDENCY_UNAVAILABLE | Required dependency is unavailable |
| INTERNAL_ERROR | Unexpected failure |

Never use codes that expose internal implementation details like POSTGRES_TABLE_MISSING, JWT_KEY_ALIAS_NOT_FOUND, or PAYMENT_DB_NODE_3_DOWN. Specific reasons belong in internal diagnostics.

### 3.2. Correlation IDs and request IDs

Every request should carry an ID allowing support and operators to correlate responses with logs/traces. IDs must:

- Never contain tokens, user emails, account numbers, or arbitrary caller-supplied data.
- Have bounded length and format.
- Be generated at the edge/service or validated before accepting external IDs.
- Never be used as credentials or authorization inputs.
- Propagate across services along trust boundaries.

If a caller supplies X-Request-Id, it may be recorded as externalRequestId after validation while the server generates its own internal requestId. Never trust correlation IDs to identify actors or tenants.

### 3.3. Keep sensitive raw URLs out of instance

The instance field can be a URI reference identifying the request. If the path/query contains emails, reset codes, tokens, or sensitive object identifiers, do not reflect the raw URI. Use route templates or sanitized paths such as /api/users/{userId}/reset-password.

## 4. Stack traces and exception messages

Stack traces can expose:

- Internal packages/classes/methods.
- Source/build agent paths or deployment directories.
- Frameworks, libraries, and exact versions.
- Database, table, constraint, or query names.
- Downstream URLs/hostnames.
- Exception text containing caller-supplied inputs.

This data is meant for developers/operators. Never serialize exceptions directly into HTTP responses.

### 4.1. Common anti-patterns

~~~java
@ExceptionHandler(Exception.class)
ResponseEntity<String> handle(Exception ex) {
    return ResponseEntity.internalServerError()
            .body(ex.getMessage() + "\n" + stackTraceToString(ex));
}
~~~

This snippet returns the raw exception message and full stack trace. It leaks sensitive details from both application failures and dependency failures.

Another anti-pattern:

~~~java
catch (SQLException ex) {
    return ResponseEntity.badRequest()
            .body("SQL failed: " + ex.getMessage());
}
~~~

A database error is not an input contract violation that callers can fix by reading SQL. Return an appropriate server error and record internal diagnostics.

### 4.2. Categorizing exceptions

Do not lump every exception into one vague message if safe categorization is possible:

| Exception category | Client response | Internal diagnostic |
|---|---|---|
| Expected validation | 400, safe field/code | Constraint, validator, and redacted field context |
| Authentication | 401 or contract equivalent | Credential failure reason, non-sensitive issuer/key metadata |
| Authorization | 403 or 404 per policy | Actor, action, object/tenant reference, and decision |
| Business conflict | 409 | Current state and rejected transition |
| Rate limit | 429 | Limit profile, key scope, and counter context |
| Dependency timeout | 502/503/504 per role | Dependency alias, timeout, trace, and retry context |
| Unexpected exception | 500 | Exception type, stack trace, service version, and trace ID |

Never pass exception messages straight to client responses merely because the exception is expected. Even validation errors can include raw values or internal property names; construct messages from allowlisted error codes and metadata.

## 5. Tokens, cookies, and secrets must never be reflected

Tokens and secrets can appear in:

- Authorization headers.
- Cookie/session headers.
- Query strings or form bodies.
- OAuth callback parameters.
- Refresh/access token responses.
- Exception messages from HTTP clients or token parsers.
- Request/response logging.
- Trace baggage or diagnostic contexts.

### 5.1. Never echo rejected credentials

Never return a rejected token to help a client debug. Never put tokens into error details, response headers, redirect URLs, or validation messages. When a token is invalid, the client only needs to know the credential was rejected and how to obtain a new one per contract.

Safe response example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/invalid-credential",
  "title": "Authentication failed",
  "status": 401,
  "code": "INVALID_CREDENTIAL",
  "detail": "The supplied credentials are not valid.",
  "requestId": "req-12ab"
}
~~~

Never include the token, internal kid, secret reference, or granular causes like signature matched old compromised key in public responses.

### 5.2. Never write secrets to logs or traces

Redaction must cover:

- Authorization and Proxy-Authorization.
- Cookie and Set-Cookie.
- Access/refresh tokens and API keys.
- Passwords, OTPs, and recovery codes.
- Private keys, webhook signing secrets, and database credentials.
- Signed URLs carrying query tokens or temporary credentials.

Use a field allowlist for logging instead of serializing entire requests and trying to scrub secrets afterward. Inspect structured attributes, nested exceptions, HTTP client wire logs, APM traces, and error reporting services.

### 5.3. Never put secrets in URLs

URLs regularly appear in access logs, browser histories, proxy logs, referrers, and monitoring. Avoid sending access tokens or API keys in query strings. When an upstream API forces signed URLs, restrict lifetime, scope, and permissions; never reflect the full URL in error responses or logs.

## 6. Topology, internal hostnames, and filesystem paths

Error messages can inadvertently reveal how components connect:

- db-primary-02.internal, redis-session-1, kafka-broker-3.
- Private IPs, ports, subnets, or Kubernetes namespaces.
- Internal service URLs, cluster DNS names, and ingress backends.
- Absolute paths such as /var/app/secrets or /opt/service/config.
- Volume names, mount points, container users, or temp upload directories.
- Cloud regions, account IDs, metadata endpoints, or bucket names.

Topology information helps attackers pick targets and map internal paths. Keep these details out of public responses.

### 6.1. Do not rely on obscurity as the sole control

Hiding hostnames or paths does not replace network segmentation, authentication, authorization, and egress policies. Nevertheless, there is no reason to disclose topology to callers without a valid need. Keep topology inside internal inventories and controlled diagnostics.

### 6.2. Errors from downstream services

HTTP clients or SDKs can throw exceptions embedding upstream URLs, hostnames, response bodies, or headers. Never relay those payloads verbatim to clients:

~~~java
catch (WebClientResponseException ex) {
    return ResponseEntity.status(ex.getStatusCode())
            .body(ex.getResponseBodyAsString());
}
~~~

This snippet can reflect provider responses, including stack traces, internal IDs, or third-party data. Map downstream errors to your API's own error codes and log redacted diagnostics internally.

### 6.3. Headers should not leak stacks/frameworks

Audit headers such as:

- Server.
- X-Powered-By.
- Debug or build version headers.
- Proxy/upstream headers exposing internal hostnames.
- Trace/debug headers exposing service topology.

Not every version header creates a critical flaw, yet expose only what clients genuinely need. Never emit headers like X-Backend-Node: order-api-pod-17.internal on public responses.

## 7. Account enumeration and error message differences

Authentication and account-recovery failures can reveal whether a user exists via:

- Different messages for nonexistent email versus wrong password.
- Different status codes.
- Different response lengths or JSON shapes.
- Noticeably different response times.
- Different headers or redirects.
- OTP/reset flows sending notifications only when an account exists.

Insecure example:

~~~json
{"error":"No account exists for alice@example.com"}
~~~

Safer response:

~~~json
{
  "code": "AUTHENTICATION_FAILED",
  "detail": "The supplied credentials could not be verified.",
  "requestId": "req-3d11"
}
~~~

For password resets, return a general message stating that if the account qualifies, instructions will be sent via the registered channel. The system must still process correctly internally and avoid sending emails for nonexistent accounts.

### 7.1. Balancing security and UX

Not every API needs to conceal resource existence. An administrative API might explicitly require 404 or 403 per policy; a public API might return 404 for nonexistent IDs. Base decisions on the threat model and client contract.

When returning identical responses for nonexistent accounts and wrong passwords, inspect status, body, headers, and timing at an appropriate level. Avoid fragile millisecond timing assertions in regular unit tests due to CI noise; use dedicated testing and rate limiting to curb enumeration.

## 8. Spring Boot: safe centralized exception handling

Spring Boot provides @RestControllerAdvice to standardize error responses. Handlers should map exceptions to Problem Details or safe DTOs without returning raw exception objects.

Example:

~~~java
@RestControllerAdvice
class ApiExceptionHandler {

    private final RequestIdProvider requestIdProvider;
    private static final Logger log =
            LoggerFactory.getLogger(ApiExceptionHandler.class);

    @ExceptionHandler(InvalidOrderException.class)
    ResponseEntity<ProblemDetail> handleInvalidOrder(
            InvalidOrderException ex) {

        String requestId = requestIdProvider.currentRequestId();
        ProblemDetail problem = ProblemDetail.forStatus(
                HttpStatus.BAD_REQUEST);
        problem.setType(URI.create(
                "https://api.example.com/problems/invalid-order"));
        problem.setTitle("Invalid order request");
        problem.setDetail("The order request cannot be processed.");
        problem.setProperty("code", "INVALID_ORDER");
        problem.setProperty("requestId", requestId);

        log.atInfo()
                .addKeyValue("event_type", "api.request.rejected")
                .addKeyValue("request_id", requestId)
                .addKeyValue("reason_code", "INVALID_ORDER")
                .log("Order request rejected");

        return ResponseEntity.badRequest().body(problem);
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ProblemDetail> handleUnexpected(Exception ex) {
        String requestId = requestIdProvider.currentRequestId();

        log.atError()
                .addKeyValue("event_type", "api.unhandled_exception")
                .addKeyValue("request_id", requestId)
                .addKeyValue("exception_type", ex.getClass().getName())
                .setCause(ex)
                .log("Unhandled API exception");

        ProblemDetail problem = ProblemDetail.forStatus(
                HttpStatus.INTERNAL_SERVER_ERROR);
        problem.setType(URI.create(
                "https://api.example.com/problems/internal-error"));
        problem.setTitle("Internal server error");
        problem.setDetail("The request could not be completed.");
        problem.setProperty("code", "INTERNAL_ERROR");
        problem.setProperty("requestId", requestId);

        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                .body(problem);
    }
}
~~~

This is an illustrative skeleton. RequestIdProvider must return a validated or server-generated ID. Configure loggers so stack traces reach only controlled internal sinks. Never enable HTTP wire logging or full request-body logging in production without verified redaction.

### 8.1. Security exceptions from Spring Security

Authentication and authorization exceptions are typically handled inside the filter chain by AuthenticationEntryPoint and AccessDeniedHandler, often bypassing MVC @RestControllerAdvice. Standardize both layers:

- AuthenticationEntryPoint: returns 401 responses following the error contract.
- AccessDeniedHandler: returns 403 or policy-defined 404 responses.
- @RestControllerAdvice: handles controller/service exceptions.
- Gateway/WAF: maps edge errors to the same schema if clients expect one unified contract.

Never let the filter chain return an HTML login page or stack trace while controllers return JSON. Keep content type and error schema consistent per API contract.

### 8.2. Validation exceptions

MethodArgumentNotValidException, ConstraintViolationException, or binding exceptions can embed rejected values. Output only allowlisted field names, error codes, and safe messages. Never serialize raw FieldError objects when they include rejected values.

Example:

~~~java
List<Map<String, String>> errors = ex.getBindingResult()
        .getFieldErrors()
        .stream()
        .map(error -> Map.of(
                "field", safeFieldName(error.getField()),
                "code", safeValidationCode(error.getCode())))
        .toList();
~~~

Never expose error.getRejectedValue() in responses. safeFieldName and safeValidationCode should map through allowlists to avoid exposing internal property names or reflecting malicious input.

### 8.3. Never return raw upstream responses

For errors from RestClient/WebClient/Feign/SDKs, map status and reason codes to your internal contract. Expose only approved business phrasing, such as "Payment provider is temporarily unavailable." Never return raw upstream response bodies, request URLs, response headers, or verbatim exception messages.

## 9. Error handling in gateways and microservices

In multi-service architectures, every hop can emit different errors. If the gateway relays raw upstream responses, internal information crosses trust boundaries.

Safe pattern:

1. The failing service records an internal diagnostic event with a trace ID.
2. The service returns a public error code and necessary request ID/trace context.
3. The gateway validates response format, strips internal headers, and prevents sensitive body reflection.
4. The gateway returns a uniform contract to the caller.
5. Distributed traces link hops without storing tokens or sensitive payloads.

### 9.1. Keep internal error codes separate from public codes

Internal example:

~~~json
{
  "internalReason": "DB_CONNECTION_POOL_EXHAUSTED",
  "dependency": "orders-db-primary",
  "exceptionType": "SQLTransientConnectionException",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

The client receives only DEPENDENCY_UNAVAILABLE or INTERNAL_ERROR depending on contract. Never expose internal reasons as public codes if they reveal topology or implementation details.

### 9.2. Preserve correlation when mapping errors

When the gateway rewrites responses, preserve the authenticated/edge-created request ID or trace ID. Avoid replacing IDs arbitrarily at each hop so operators can trace events. If multiple IDs exist, clearly distinguish requestId, traceId, and upstreamRequestId.

### 9.3. Never propagate detailed errors through message queues

Dead-letter queues, retry topics, and event failure metadata are often considered internal, yet multiple consumers or operators can inspect them. Never stuff access tokens, full payloads, secrets, or raw exception dumps into message headers. Use error codes, event IDs, attempt counts, and references to controlled diagnostic records.

## 10. Logging diagnostics without creating new leaks

Keeping stack traces in internal logs helps debugging, yet logs themselves are high-risk data stores. Not every exception needs a full stack trace or payload logged.

### 10.1. Log according to severity and error type

| Error type | Suggested logging |
|---|---|
| Expected validation | INFO/WARN with reason code; stack trace usually unnecessary |
| Authentication failure | Security event with appropriate actor/client context; never log tokens |
| Authorization denial | Actor, action, normalized object/tenant reference, and decision |
| Business conflict | INFO with object/action/state code if audit requires |
| Dependency timeout | WARN/ERROR with dependency alias, timeout, trace ID |
| Unexpected exception | ERROR with exception type and stack trace in internal sink |
| Repeated attack pattern | Aggregated security alert; avoid logging full malicious payloads |

### 10.2. Redaction and allowlists

Never log full request/response objects by default. Apply field allowlists and redaction at loggers/exporters. Fields to scrub or mask include:

- Authorization, Cookie, Set-Cookie.
- Passwords, OTPs, refresh/access tokens.
- API keys, private keys, shared secrets.
- Signed URLs and query parameters carrying credentials.
- Personal data unnecessary for investigations.
- File contents, multipart bodies, and raw webhook payloads.

Library exception messages may embed URLs or inputs. Before logging, consider recording exception types/reason codes rather than full messages; protect stack traces with restricted access and retention.

### 10.3. Access control and retention

Enforce:

- RBAC on log viewers and APM tools.
- Auditing of log searches/exports.
- Encryption in transit and at rest.
- Retention policies per log category and purpose.
- Separation of production diagnostics from developer environments lacking need-to-know.
- Never pasting sensitive logs into public tickets or unapproved chats.
- Masking sensitive data in dashboards and alert notifications.

A clean HTTP response is undermined if Slack/email alerts dump raw exception messages or tokens. Audit the entire pipeline from application loggers to SIEM, APM, ticketing, and notifications.

## 11. Error responses and caching

Error responses can reflect authentication state or private data. Account for caching:

- Use Cache-Control: no-store on authentication, token, session, and sensitive errors.
- Prevent shared caches from storing actor-personalized responses without proper cache keys.
- Consider Vary when responses differ by Origin or relevant headers.
- Prevent reverse proxies from caching 401, 403, or responses carrying request-specific details outside policy.

Not every public error requires no-store; static responses can be cached when permitted by design. For identity-related or internal errors, default conservatively and test real CDN/gateway behavior.

## 12. Testing against error information disclosure

Tests must check more than status codes. Inspect response bodies, headers, redirects, logs, traces, and gateway outputs.

### 12.1. Negative tests per error type

| Scenario | Response verification |
|---|---|
| Malformed/expired JWT | No token, claims, key material, or parser stack trace |
| Wrong password | Does not distinguish existing accounts if anti-enumeration policy requires |
| Authorization denied | Does not reveal cross-tenant objects or internal policies |
| Validation failure | Does not echo passwords, tokens, raw rejected values, or nested objects |
| SQL/database error | No query, table, column, JDBC URL, host, or SQL exception |
| Downstream timeout | No upstream URL, IP, response body, or credentials |
| File parser error | No absolute paths, temp directories, or parser stack traces |
| SSRF blocked | No private IPs, DNS answers, or metadata service details |
| Rate limit | Required code and retry guidance without exposing internal counters/keys |
| Unexpected exception | Generic server error and request ID |

### 12.2. Testing with sensitive marker strings

Create dummy marker values for:

- Bearer tokens.
- Cookies/session IDs.
- Passwords/OTPs.
- API keys.
- Private hostnames and internal IPs.
- Filesystem paths.
- SQL fragments.
- Personal data.

Send these markers via headers/body/path/query in a test environment, trigger failure branches, and assert none appear in responses, headers, public logs, or unauthorized trace exports. Use only dummy credentials—never real secrets—to test redaction.

### 12.3. Testing every exception handler layer

Cover:

- Spring Security authentication entry point.
- Access denied handler.
- MVC controller advice.
- Validation/binding handlers.
- Gateway/WAF error mappings.
- HTTP client/downstream exception mappings.
- Async worker/dead-letter handling.
- Management/actuator error responses.

A safe controller advice handler does no good if a JWT error fails earlier in a filter and returns a stack trace. Test every boundary.

### 12.4. Account enumeration tests

Call login/reset flows with:

- Existing account with wrong password.
- Nonexistent account.
- Disabled/locked account.
- Pending-verification account.

Compare status, body shape, error code, redirects, and observable side effects. Check rate limits. Evaluate timing with dedicated multi-sample testing rather than brittle millisecond assertions inside unit tests.

## 13. Integration testing example with MockMvc

Example verifying internal errors omit stack traces:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class ErrorDisclosureIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void unexpectedExceptionReturnsSafeProblemDetail() throws Exception {
        mockMvc.perform(get("/test/force-internal-error"))
                .andExpect(status().isInternalServerError())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_PROBLEM_JSON))
                .andExpect(jsonPath("$.code").value("INTERNAL_ERROR"))
                .andExpect(jsonPath("$.requestId").isNotEmpty())
                .andExpect(content().string(
                        not(containsString("java.lang."))))
                .andExpect(content().string(
                        not(containsString("at com.example."))))
                .andExpect(content().string(
                        not(containsString("jdbc:"))));
    }
}
~~~

The /test/force-internal-error endpoint must exist only in test profiles and never be exposed in production. Substring checks are supplemental; parse the JSON and assert an allowlist of properties to guarantee no unexpected fields appear.

### 13.1. Testing response headers

Verify:

- No debug/internal hostname headers.
- Server/X-Powered-By omit versions if policy requires stripping.
- No unexpected Set-Cookie headers in error flows.
- Appropriate Cache-Control directives.
- WWW-Authenticate contains no secrets.
- Request ID matches expected format.

### 13.2. Testing logs and traces

Use a test appender or log capture to confirm:

- Exception type/reason code is logged internally when expected.
- Token/password/cookie markers are absent.
- Request ID/trace ID matches the response.
- Logs exclude raw request bodies or upstream responses outside policy.
- Error events do not allow callers to inject newlines forging log records.

If stack traces remain in logs, tests must verify they appear solely in internal test sinks and never serialize into HTTP responses. Never store test artifacts containing dummy secrets in public places where they might be mistaken for real credentials.

## 14. Common anti-patterns and fixes

| Anti-pattern | Why it is dangerous | Fix |
|---|---|---|
| Returning ex.getMessage() | Message can contain SQL, paths, hosts, or input | Map exceptions to public error codes |
| Returning printStackTrace() | Exposes classes, line numbers, and dependencies | Keep stack traces in internal diagnostics only |
| Returning upstream response bodies | Exposes provider or internal service details | Map to your API's error contract |
| Echoing Authorization headers | Leaks bearer tokens | Never reflect credentials |
| Logging full requests | Tokens/PII/files get persisted | Structured allowlists and redaction |
| Different messages for existing vs missing users | Enables account enumeration | Uniform responses and rate limiting |
| Returning internal hostnames/IPs | Aids reconnaissance/SSRF | Use dependency aliases or generic details |
| Exposing actuator/config in public errors | Leaks profiles and runtime config | Restrict the management plane |
| Protecting only MVC handlers | Filters/gateways can still leak errors | Standardize every error boundary |
| Misconfigured error response caching | Leaks user/request-specific errors | Explicit cache policy, typically no-store for auth errors |
| Debug mode enabled in production | Exposes detailed diagnostics | Config validation and deployment gates |

## 15. Error handling design checklist

- [ ] A stable error contract defines status, code, safe title/detail, and request ID.
- [ ] RFC 9457 Problem Details or an equivalent consistent schema is used.
- [ ] Stack traces, exception objects, and raw exception messages are never returned.
- [ ] SQL, database schemas, JDBC URLs, and constraint details are never returned.
- [ ] Bearer/refresh tokens, cookies, API keys, passwords, OTPs, and secrets are never returned.
- [ ] Internal hostnames, private IPs, ports, filesystem paths, and service topology are never returned.
- [ ] Upstream response bodies/headers and signed URLs are never reflected.
- [ ] Validation responses omit sensitive rejected values.
- [ ] Authentication errors do not aid account enumeration beyond defined policy.
- [ ] Security filters, MVC, gateways, async workers, and management endpoints enforce consistent error handling.
- [ ] Internal diagnostics enforce redaction, access controls, encryption, and retention.
- [ ] Correlation IDs carry no sensitive data and are never used as credentials.
- [ ] Logs/traces do not record full requests or responses by default.
- [ ] Error responses carry appropriate cache policies.
- [ ] CI tests verify response bodies, headers, logs, and traces across failure paths.
- [ ] Regression tests cover prior error-disclosure bugs.

## Conclusion

Returning stack traces, tokens, or topology in errors expands the intelligence attackers can harvest and can directly expose credentials. Separate client-facing errors from internal diagnostics: clients receive status, error code, safe guidance, and a request ID; operators inspect redacted diagnostic logs and traces inside access-controlled systems. Standardize exception handling across security filters, controllers, gateways, and workers; avoid reflecting upstream responses or rejected inputs; and test bodies, headers, logs, traces, and account-enumeration behavior. Solid error handling helps callers recover cleanly without turning API responses into a blueprint of your system.
