# Never Expose Stack Traces, Paths, SQL, or Secrets

## 1. Why Are Error Messages an Attack Surface?

API error responses are data crossing the trust boundary. When handling errors, frameworks, database drivers, filesystems, or HTTP libraries may generate far more detail than the client needs to know.

Returning raw exception messages or stack traces in a response can expose:

- Package names, class names, frameworks, library versions, and source code structure.
- Absolute paths, OS usernames, deploy directories, mount points, or internal filenames.
- SQL statements, tables/columns, constraints, schemas, database vendors, and query data.
- Hostnames, private IPs, ports, service topology, buckets, or internal endpoints.
- Access tokens, API keys, cookies, passwords, connection strings, signed URLs, or secrets embedded in exceptions.
- Personal data, payloads, identifiers, or information belonging to other tenants.

This information helps attackers fingerprint technologies, tailor payloads, map system structure, and find deeper exploitation paths. A stack trace can turn a routine validation error into a source code map; a SQL error can reveal table names and query construction; an HTTP client exception can print a full URL containing a token.

The goal of secure error handling is to give the client a stable result sufficient to fix the request or decide on retries, while keeping technical diagnostics in controlled log/trace systems. **Never include raw exceptions, internal data, or secrets in public responses.**

## 2. Classifying Information in Errors

Before designing an error contract, classify the data that may appear:

| Information | Example | Should it be returned to the client? |
|---|---|---|
| Stable error code | INVALID_REQUEST, ORDER_CONFLICT | Yes |
| HTTP status | 400, 401, 403, 404, 409, 429, 500 | Yes |
| Safe input correction guidance | Field items must have at least one element | Yes, if it does not expose data |
| Request/correlation ID | Random ID for log lookup | Yes |
| Exception/class name | NullPointerException, SQLException | No |
| Stack trace | File, method, line number | No |
| SQL and DB metadata | SELECT..., table name, constraint, SQLSTATE | No |
| Filesystem path | C:\app\secrets\..., /srv/private/... | No |
| Internal host/port | db-prod-03:5432 | No |
| Credential/secret | Bearer token, API key, password | No |
| Raw request/response body | Full payload, customer data | Do not return verbatim |
| Internal policy detail | Role name, rule, ACL, or allowlist | Generally no |

Some data may be returned in an authenticated administrative context, yet still requires a separate contract, explicit access controls, and redaction. Do not use a single shared error handler to send the same amount of information to public clients, internal services, and operators.

## 3. Principles of Secure Error Response Design

A secure error response should have these properties:

1. **Stable:** clients rely on code and status, not exception messages.
2. **Minimal:** contains only the information needed to handle the error.
3. **Non-sensitive:** contains no stacks, SQL, paths, internal hosts, or secrets.
4. **Traceable:** includes a request ID/correlation ID for operations to locate logs.
5. **Consistent:** the same error type has the same structure across endpoints.
6. **Semantically accurate HTTP:** status and headers reflect the actual error.
7. **Bounded:** validation error lists, message lengths, and field counts cannot be abused to generate oversized responses.

Do not use exception contents as an API contract. Exceptions are implementation details and can change across frameworks, drivers, databases, or library versions. The API contract should define error codes owned by the application.

## 4. Error Response Structure

You can use Problem Details per RFC 9457 or a documented custom envelope. Problem Details defines common fields:

- type: URI identifying the problem type.
- title: short, stable description of the problem type.
- status: HTTP status.
- detail: safe explanation for the specific occurrence.
- instance: occurrence identifier.

Applications can add extensions such as code, traceId, or errors. Example:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store
~~~

~~~json
{
  "type": "https://api.example.com/problems/validation",
  "title": "Invalid request",
  "status": 400,
  "detail": "One or more fields do not meet requirements.",
  "instance": "urn:request:01J8Q6F3P2",
  "code": "VALIDATION_FAILED",
  "traceId": "01J8Q6F3P2",
  "errors": [
    {
      "field": "items",
      "code": "MIN_ITEMS",
      "message": "At least one item is required."
    }
  ]
}
~~~

This is an illustrative structure. If an API already has a standard envelope, continue using that contract; do not change formats just to match the example. What matters is that fields have clear meaning and carry no internal data.

Do not put the full raw URL into instance if the query string might contain tokens or personal data. Use an opaque occurrence URI like urn:request:<id> or a path stripped of query strings and sensitive information.

## 5. Mapping Exceptions to HTTP Statuses

Do not return status 500 for every error, nor turn every exception into 400. Map according to known causes:

| Scenario | Commonly used status | Safe response |
|---|---:|---|
| Invalid request syntax/framing | 400 | INVALID_REQUEST |
| Missing or invalid credentials | 401 | UNAUTHENTICATED and appropriate WWW-Authenticate |
| Authenticated but lacking permission | 403 | FORBIDDEN |
| Resource does not exist | 404 | RESOURCE_NOT_FOUND |
| Intentionally concealing inaccessible resource | 404 | Same response as non-existent case |
| State conflict / unique business rule | 409 | RESOURCE_CONFLICT |
| Body too large | 413 | REQUEST_TOO_LARGE |
| Unsupported media type | 415 | UNSUPPORTED_MEDIA_TYPE |
| Syntactically valid content with semantic error | 422 if chosen by contract | VALIDATION_FAILED |
| Rate/quota exceeded | 429 | RATE_LIMITED and Retry-After if known |
| Unexpected application error | 500 | INTERNAL_ERROR |
| Invalid upstream response | 502 | UPSTREAM_FAILURE |
| Service temporarily unavailable | 503 | SERVICE_UNAVAILABLE, Retry-After if available |
| Upstream timeout | 504 | UPSTREAM_TIMEOUT |

The status must reflect the semantics of the endpoint and protocol in use. For instance, 422 is not mandatory for every API; some contracts use 400 for validation. Choose a consistent rule and document it.

### 5.1 401 and 403

401 is for requests missing credentials or having invalid credentials. For HTTP authentication schemes, the response needs an appropriate WWW-Authenticate challenge. Do not return detailed reasons like invalid token signature, locked user, or non-existent account if doing so enables user enumeration.

403 is for an authenticated principal not permitted to perform the action. Do not expose role names, policy rules, or object owners if the client is not authorized to see that information.

### 5.2 404 for Resource Concealment

In some APIs, returning 404 for both non-existent resources and resources the caller is not allowed to know exist helps reduce enumeration. Apply this only when appropriate for the threat model and keep responses/statuses/timing relatively consistent. Do not turn every authorization error into 404, as that hinders clients and obscures policy failures.

### 5.3 429 and Transient Errors

429 can include Retry-After if the system knows an appropriate retry time. Do not return internal quotas, rate limiter algorithms, or thresholds of other tenants. 503/504 should only be retried according to the contract and idempotency; responses must not contain upstream hostnames or stacks.

## 6. Do Not Return Stack Traces or Exception Messages

The following responses are unsafe:

~~~json
{
  "error": "java.lang.NullPointerException at com.company.payment.PaymentService.java:184",
  "stackTrace": "at org.springframework..."
}
~~~

~~~json
{
  "message": "Connection refused to db-prod-03.internal:5432"
}
~~~

~~~json
{
  "error": "SQLSyntaxErrorException: select * from customer where..."
}
~~~

Responses should use neutral messages:

~~~json
{
  "code": "INTERNAL_ERROR",
  "message": "An error occurred while processing the request.",
  "traceId": "01J8Q6F3P2"
}
~~~

Do not call exception.getMessage() to build messages for clients. Library messages may contain attacker-supplied input, SQL, URLs, paths, or secrets. Also do not serialize entire exception objects; some frameworks automatically output stacks, cause chains, suppressed exceptions, or internal properties.

## 7. Do Not Expose Filesystem Paths or Deployment Information

Absolute paths can expose:

- Usernames or accounts running the process.
- Deploy directory structures and source trees.
- Application, module, container image, or mount names.
- Locations of configuration files, keys, logs, uploads, and backups.
- Operating system or runtime layout.

Unsafe example:

~~~text
FileNotFoundException:
/srv/apps/payment-service/releases/2026-11/config/prod-secrets.yml
~~~

The client only needs to know that the resource/file was not found or the operation failed. You can return code FILE_NOT_FOUND or RESOURCE_NOT_AVAILABLE per the contract. If a user-supplied filename is permitted for display, return the validated/redacted name, never the actual path.

Do not include stack traces with source paths or line numbers in HTML error pages, JSON responses, response headers, or redirects. Check error pages generated by reverse proxies, ingress controllers, load balancers, and CDNs as well; the application may be secure while the edge still leaks server banners or internal upstreams.

## 8. Do Not Expose SQL, Database Metadata, or Query Data

Database exceptions can contain:

- SQL statements or query fragments.
- Table, column, index, and constraint names.
- SQLSTATE, vendor error codes, and database versions.
- Hostname, database name, schema, or port.
- Bind parameter values or input data.
- Constraint information indicating that an email/username already exists.

Do not return these details to clients. For example, a unique constraint error should be translated into a business code like EMAIL_ALREADY_REGISTERED or RESOURCE_CONFLICT if it can be determined safely; do not return constraint names or SQL.

Do not use handling like:

~~~java
catch (SQLException ex) {
    return ResponseEntity.badRequest().body(ex.getMessage());
}
~~~

A database error is not a request error by default. Exhausted connection pools, unavailable databases, or SQL bugs are typically server/dependency errors; mapping them incorrectly to 400 can mask outages and prevent clients from knowing how to retry.

Only map known constraints to business errors. Unrecognized database errors must go through the generic internal error handler and controlled internal logging.

## 9. Do Not Expose Secrets in Error Paths

Secrets can appear in exceptions even when the application has no intention of returning them:

- URLs with userinfo or query tokens.
- Authorization headers, cookies, or API keys.
- Connection strings with usernames/passwords.
- Signed URLs with signatures and expiry.
- OAuth authorization codes, refresh tokens, or reset tokens.
- Request bodies containing passwords, payment data, or private keys.
- Cloud SDK exceptions containing credentials/provider metadata.

Redaction must be enforced across multiple layers:

1. Response mappers do not serialize raw exceptions/contexts.
2. Logger filters mask sensitive headers and fields.
3. HTTP clients do not log full URLs when queries contain secrets.
4. Tracing instrumentation does not capture Authorization/Cookie/body by default.
5. Error reporting/APM applies scrubbing before sending data externally.
6. Log storage has access control, encryption, and retention.

Do not merely replace known token strings. Use a log-permitted field allowlist or schema-based redaction for Authorization, Cookie, Set-Cookie, password, secret, token, client_secret, api_key, and domain-sensitive fields. Field names may vary across APIs.

If an exception message might contain secrets, avoid logging the verbatim message. Log the exception class, error category, correlation ID, and stack trace to a controlled sink; if full stack traces are needed, ensure log pipeline redaction takes effect before data leaves the process.

## 10. Distinguishing Client Responses from Internal Diagnostics

There should be two separate models:

| Client-facing error | Internal diagnostic |
|---|---|
| Stable error code | Exception class and cause chain |
| HTTP status | Controlled stack trace |
| Safe message | Categorized SQLSTATE/vendor code |
| Field-level validation code | Internal service/host/operation |
| Opaque request ID | Trace/span ID and deployment version |
| No secrets | Redacted data, no raw secrets stored |
| Framework-independent | May contain framework details for investigation |

Do not use the same exception object as both response DTO and log payload. Create a separate error response model containing only fields allowed for public exposure. Internal diagnostics can be richer, provided they comply with log protection policies and access controls.

## 11. Centralized Error Handling in Java/Spring

In Spring MVC, `@RestControllerAdvice` can be used to standardize errors. The example below illustrates the structure:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(OrderConflictException.class)
    ResponseEntity<ProblemDetail> handleConflict(
            OrderConflictException ex,
            HttpServletRequest request) {

        String requestId = requestIdOf(request);
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                "The resource state does not allow this operation."
        );
        problem.setType(URI.create(
                "https://api.example.com/problems/resource-conflict"
        ));
        problem.setTitle("Resource conflict");
        problem.setProperty("code", "RESOURCE_CONFLICT");
        problem.setProperty("traceId", requestId);
        problem.setInstance(URI.create("urn:request:" + requestId));

        return ResponseEntity.status(HttpStatus.CONFLICT)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .cacheControl(CacheControl.noStore())
                .body(problem);
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ProblemDetail> handleUnexpected(
            Exception ex,
            HttpServletRequest request) {

        String requestId = requestIdOf(request);
        logInternalFailure(requestId, ex);

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.INTERNAL_SERVER_ERROR,
                "An error occurred while processing the request."
        );
        problem.setType(URI.create(
                "https://api.example.com/problems/internal-error"
        ));
        problem.setTitle("Internal error");
        problem.setProperty("code", "INTERNAL_ERROR");
        problem.setProperty("traceId", requestId);
        problem.setInstance(URI.create("urn:request:" + requestId));

        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .cacheControl(CacheControl.noStore())
                .body(problem);
    }
}
~~~

This is a skeleton example; imports, logger, request ID filter, and validation handling must be implemented according to the Spring version in use. Points to preserve:

- Responses are constructed from application-controlled code/title/detail.
- Never return ex.getMessage(), ex.toString(), or stack traces.
- Request IDs are generated/validated at trusted middleware.
- Internal logs are redacted and access-controlled.
- Error responses carry appropriate Cache-Control.

Do not catch Exception too early in a controller and return 200 with an error object. Let the HTTP status match the outcome and maintain consistent exception mapping at the API boundary.

## 12. Handling Validation Errors Without Reflecting Dangerous Input

Validation errors should indicate the field and violated rule:

~~~json
{
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "field": "email",
      "code": "INVALID_FORMAT",
      "message": "The email address format is invalid."
    },
    {
      "field": "quantity",
      "code": "OUT_OF_RANGE",
      "message": "Quantity must be within the allowed limits."
    }
  ],
  "traceId": "01J8Q6F3P2"
}
~~~

Do not return rejectedValue from binding errors by default. The value could be a password, token, personal email, long HTML/script, or a payload crafted to cause log/response injection.

Rules:

- Return only field names belonging to the public API schema; do not return internal property names.
- Use stable validation codes; do not use validator class names as the contract.
- Limit the number of returned errors and message lengths.
- Do not echo raw input or full JSON paths if they may contain sensitive data.
- Do not return expected secrets, internal regexes, or sensitive policy thresholds.
- Do not over-differentiate login errors, to prevent user enumeration.

For nested fields, normalized JSON paths like items[0].quantity may be returned. Ensure paths do not come from attacker-controlled internal expressions/properties.

## 13. Do Not Leak Information in Authentication and Authorization Errors

Responses such as user does not exist, password is correct but account is locked, token signed by an invalid key, or tenant has 3 admins can help attackers probe identities and permissions.

Use generic messages per the contract:

- Login failed: report invalid credentials without confirming whether the user exists.
- Invalid token: return 401 with the appropriate challenge without mentioning internal key IDs or signing algorithms.
- Insufficient permissions: return 403 or 404 per the resource concealment policy.
- Invalid tenant: do not expose whether the tenant exists if the caller should not know.
- Account locked: disclose only through support channels or appropriate verification flows.

Do not expose role names, group memberships, policy expressions, or other users' permissions. Security audits still need to log the exact reason server-side, while public responses contain only approved codes.

## 14. Upstream Errors and API Gateway

A gateway may receive errors from internal services, reverse proxies, DNS, TLS, or dependencies. Do not forward raw upstream response bodies to public clients, as they may contain stack traces, hostnames, framework banners, or sensitive information.

The gateway should:

1. Classify upstream errors into defined public contract categories.
2. Assign appropriate statuses such as 502, 503, or 504.
3. Generate error codes and request IDs at the edge.
4. Store redacted upstream statuses/diagnostics in internal logs.
5. Do not forward Server, Via, internal trace headers, or debug headers unless necessary.
6. Preserve Retry-After only when semantics are verified and internal policies are not exposed.
7. Do not arbitrarily turn upstream authentication/authorization errors into 500.

If a service returns Problem Details, the gateway should forward only fields belonging to the public contract that have been validated. Do not trust response bodies from unverified upstreams or services outside the trust boundary.

## 15. Errors from Filesystem, Object Storage, and File Processing

Exceptions during upload/download/export can expose paths or storage keys:

- FileNotFoundException and NoSuchFileException.
- AccessDeniedException.
- Object storage SDK errors.
- Archive extraction or image/document parser exceptions.
- Temporary directories and container mounts.

The client only needs to know that the file was not found, access is denied, the format is unsupported, or the operation temporarily failed. Do not return bucket names, internal object keys, filesystem paths, mount paths, container IDs, or OS usernames.

If a file ID does not belong to the user/tenant, use the same response approach as the chosen resource concealment policy. Do not return that the file exists in another tenant's internal path, as that exposes the presence and location of data.

For archive/parser errors, do not return stacks or library names/versions. You can return UNSUPPORTED_FILE or INVALID_ARCHIVE; internal logs retain the parser type and request ID after redaction.

## 16. Do Not Leak Information via Response Headers or HTML Error Pages

Check beyond the JSON body:

- Server/version banners.
- X-Powered-By.
- Debug/error detail headers.
- Reverse proxy upstream headers.
- Redirect Location containing internal hosts or tokens.
- Cookies set improperly during errors.
- HTML error pages containing stack traces, paths, or environment details.

Disable debug pages and detailed error endpoints in production. Configure custom error handling for CDNs, gateways, ingress controllers, load balancers, and applications. An edge-generated response is also a public API response.

For errors containing sensitive or principal-dependent data, consider Cache-Control: no-store to prevent shared caches from storing and serving responses to other users. Do not let CDNs cache 401/403/404 by a key lacking tenant or authorization context.

## 17. Correlation IDs and Traceability

Clients need a code to report incidents; operators need a code to find the right logs. Generate a random request ID at the edge/application and return it in the response:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: 01J8Q6F3P2
~~~

Rules:

- Do not use session IDs, tokens, or user IDs as request IDs.
- If the client sends a correlation ID, validate its format/length and store it separately; do not let clients choose internal IDs used as security keys.
- Generate a new internal ID if missing or malformed.
- Propagate across services using allowlisted headers/tracing contexts.
- Record request ID, route ID, service, status, and policy decision in structured logs.
- Do not put PII or secrets into trace baggage.

A request ID is not a secret and does not grant log access. Anyone holding the ID must still pass authentication/authorization to look up incidents.

## 18. Logging Exceptions Safely

Stack traces may be needed for debugging, but logs are also places where sensitive data is stored. Not all log sinks are trusted or have the same access permissions.

Design:

- Log to a controlled server-side sink; never embed stacks in responses.
- Use structured logging with error category, exception class, request ID, route, and deployment version.
- Log full stack traces only to sinks with restricted access and appropriate retention.
- Redact Authorization, Cookie, Set-Cookie, API keys, passwords, tokens, signed URLs, and connection strings.
- Do not log raw request bodies by default.
- For exceptions that may contain input, prefer logging the error category and a safe fingerprint instead of the verbatim message.
- Avoid logging the same exception multiple times across controllers, services, gateways, and global handlers.
- Rate-limit log volume so repeated errors do not cause log flooding or abnormal costs.

Do not log SQL bind parameters or full queries just for production debugging. If query diagnostics are needed, use database tracing mechanisms with clear permissions and redaction.

## 19. Timing and Side Channels Through Errors

Even when the response body is sanitized, differences in status, message, size, and timing can expose information:

- An existing user may return faster than a non-existent user.
- A registered email may return a different message than an unregistered email.
- A forbidden resource may return 403 while a non-existent resource returns 404.
- Database constraints can cause noticeably different response times.

Evaluate based on the threat model. For login, password reset, and account recovery, use generic responses and rate limiting to reduce enumeration. For resource concealment, consider unifying responses for inaccessible and non-existent resources. Do not try to make every endpoint have strictly identical timing if the cost is unreasonable; prioritize reducing obvious signals and limiting attempts.

Do not return result counts, constraint names, or internal statistics in errors if the caller is unauthorized.

## 20. Error Responses, Caching, and Content Negotiation

Errors can contain principal- or tenant-dependent information. Ensure caches do not share responses across users:

- Use Cache-Control: no-store for auth errors, validation errors with sensitive data, and internal errors.
- Do not cache errors by URL alone if the response depends on Authorization, cookies, or tenant.
- If caching is valid for public errors, define cache keys and Vary according to the headers affecting the response.
- Do not reflect arbitrary Accept or Content-Type into response headers.
- Choose error media types per the contract; do not return HTML debug pages to API clients.
- Ensure response compression does not leak secret content over jointly observable channels if an endpoint has compression side-channel risks.

CDNs/API gateways need separate cache policies for 4xx/5xx. Do not cache 404 or 500 errors for long periods by default if states can change or errors depend on the caller.

## 21. Testing Against Information Leakage

Error response testing needs to scan for sensitive patterns, not just compare statuses:

| Test group | Trigger | What to verify |
|---|---|---|
| Unexpected exception | Throw unexpected exception | Response has only generic code/message and request ID |
| Stack trace | Error in controller/service/database | No class, package, line number, or stack frame |
| Filesystem | Missing file / permission denied | No absolute path, mount, or OS user |
| SQL | Syntax/constraint/connection error | No SQL, table, column, constraint, or DB host |
| Secret | Exception containing mock token/password/API key | Does not appear in body/headers/public log sinks |
| URL | HTTP client error with signed URL/query token | Does not echo sensitive URL or query |
| Auth enumeration | Existing/non-existent user, locked account | Response does not expose state beyond contract |
| Authorization concealment | Missing object and inaccessible object | Consistent behavior per policy |
| Validation | Long password/token/HTML in invalid field | Does not echo rejected value; error count bounded |
| Upstream | Service returns stack/debug body | Gateway does not forward internal content |
| Proxy/edge | Error from CDN, ingress, load balancer | Error page has no internal banner/path/host |
| Cache | Two principals call same URL causing different errors | Does not receive another principal's cached response |
| Header | Error header/redirect contains CRLF or secret | No header injection or secret leak |
| Log | Check test logs/APM/traces | Redaction runs before data leaves the process |

### 21.1 Canary Secret Testing

In a test environment, create a fake canary string acting as a token or password and deliberately put it into exception messages and request headers. Call an endpoint that triggers an error, then scan response bodies, response headers, application logs, traces, and error reporting to verify the canary does not appear in public places or unauthorized sinks.

Do not use real credentials for redaction tests. Canaries must be synthetic data that can be revoked/deleted after testing.

### 21.2 End-to-End Path Testing

Call through CDN, WAF, gateway, ingress, and application just like production. Test upstreams directly in permitted environments to verify they also do not leak stacks/paths/SQL. A passing controller test does not prove that error pages generated by proxies or container runtimes are also safe.

## 22. Secure Exception Handling Workflow

For each API:

1. Define an error contract and a stable set of error codes.
2. Categorize expected, validation, authentication, authorization, business conflict, and unexpected errors.
3. Map each category to HTTP statuses/headers with accurate semantics.
4. Create separate response DTOs; do not serialize exceptions.
5. Use application-controlled messages and details; do not use exception.getMessage().
6. Strip stack traces, SQL, filesystem paths, hostnames, secrets, and sensitive data from responses.
7. Redact logs, traces, APM, and upstream diagnostics before storing/forwarding.
8. Generate an internal request ID and propagate it across hops.
9. Configure production error handling for frameworks, proxies, CDNs, and load balancers.
10. Set appropriate Cache-Control for principal/tenant-dependent errors.
11. Test expected and unexpected errors, canary secrets, and response headers.
12. Monitor error rates, error codes, redaction failures, and post-deployment changes.

## 23. Review Checklist

- [ ] A stable error contract exists with code, status, safe message, and request ID.
- [ ] Exceptions, cause chains, stack traces, or debug objects are not serialized to clients.
- [ ] exception.getMessage() is not returned directly.
- [ ] Filesystem paths, source paths, classes/packages, line numbers, or server banners are not exposed.
- [ ] SQL, bind parameters, tables/columns, constraints, database hosts, or internal schemas are not exposed.
- [ ] Authorization, cookies, API keys, passwords, signed URLs, connection strings, or tokens are not exposed.
- [ ] Validation responses do not echo rejected values or sensitive payloads.
- [ ] Authentication errors do not allow user/account enumeration beyond the contract.
- [ ] 401/403/404 are used consistently; resource concealment is intentional.
- [ ] Upstreams/gateways do not forward unvetted error bodies or debug headers.
- [ ] HTML error pages and errors generated by CDN/ingress/load balancers are hardened.
- [ ] Logs/traces/APM have redaction, access control, encryption, and retention.
- [ ] Request IDs are generated/validated safely and not used as credentials.
- [ ] Sensitive error responses have appropriate Cache-Control; shared caches do not mix principals/tenants.
- [ ] Tests cover stack traces, paths, SQL, secrets, URLs, auth enumeration, and upstream leakage.
- [ ] Canary tests scan responses, headers, logs, and traces.
- [ ] Monitoring and incident procedures exist for when secrets are detected in logs/responses.

Safe error messaging does not mean hiding every error behind a meaningless response. Clients still need statuses, error codes, and actionable guidance; operators need traceable diagnostics in protected systems. Separating these two purposes, standardizing exception mapping, and testing for leakage across the full path allow an API to deliver a clear error experience without turning operational failures into sources of leaked stack traces, paths, SQL, or secrets.
