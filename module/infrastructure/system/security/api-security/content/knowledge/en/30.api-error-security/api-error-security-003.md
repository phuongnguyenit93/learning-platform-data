# Semantically Distinguishing 401, 403, 404, and 429

HTTP status codes are part of the API contract. Clients use them to decide whether to re-authenticate, request permissions, stop accessing a resource, or wait before sending the next request. Monitoring, gateways, SDKs, and support systems also rely on statuses to classify incidents. If an API misuses 401, 403, 404, or 429, clients may retry incorrectly, resource information may leak, or security errors may be obscured in logs.

In API security design across endpoints, objects, and workflows, these four statuses represent four distinct questions:

- **401 Unauthorized:** the request lacks valid credentials to authenticate the caller.
- **403 Forbidden:** the server understood the request but refuses to fulfill it under access policy.
- **404 Not Found:** the route/resource was not found, or the server intentionally does not disclose whether the resource exists.
- **429 Too Many Requests:** the client has sent too many requests in a given time window or exceeded an applied rate limit.

Status codes must reflect the actual cause at the HTTP/API layer. Do not use a single code for all errors, and do not include internal details in the response just to explain more accurately.

## 1. Quick Comparison

| Status | Question to answer | Typical scenario | What the client should normally do |
|---|---|---|---|
| 401 | Can credentials authenticate the caller? | Missing token, expired token, invalid credential signature | Log in/re-authenticate or obtain new credentials |
| 403 | Is the caller permitted to perform this action? | Authenticated but missing function permission or scope | Stop the action; request access via a valid workflow |
| 404 | Is the route or resource provided in this context? | Wrong route, non-existent object, object concealed because caller lacks permission | Check URL/reference; do not probe IDs to find objects |
| 429 | Has the caller exceeded rate/quota limits? | Rate limit exceeded by user, token, tenant, API client, or IP | Wait per Retry-After if present, then retry in a controlled manner |

Although 401 is named "Unauthorized" in English, in HTTP semantics it generally denotes an authentication issue. 403 is what denotes that the caller was identified but denied by permissions or policy. This is the most common point of confusion when designing APIs.

## 2. Status Selection Decision Tree

Before returning an error, determine how far the request progressed in the pipeline:

~~~mermaid
flowchart TD
    A[Receive API request] --> B{Route and method exist?}
    B -->|No| N[404 Not Found]
    B -->|Yes| C{Credential valid?}
    C -->|No or missing| U[401 + WWW-Authenticate]
    C -->|Yes| D{Rate limit exceeded?}
    D -->|Yes| R[429 + optional Retry-After]
    D -->|No| E{Function permission granted?}
    E -->|No| F[403 Forbidden]
    E -->|Yes| G{Object visible and accessible?}
    G -->|Not found or concealed| N
    G -->|Exists but visible, action denied| F
    G -->|Allowed| H[Validate workflow and execute]
~~~

This is a reference order, not a mandatory sequence for every gateway. For example, rate limiting against credential stuffing may run before authentication; tenant-based rate limiting typically requires identifying the principal/tenant first. Object lookups can also be performed via tenant-scoped queries so out-of-scope objects are never exposed. What matters is that every branch has consistent rules and creates no data-leaking side channels.

## 3. 401 Unauthorized: Caller Not Authenticated

Return 401 when a request requires authentication, yet credentials are missing, invalid, or no longer valid. The server lacks a trustworthy basis to identify the principal as required by the endpoint.

Common scenarios:

- The request omits an access token or required credential.
- A Bearer token has an invalid signature, issuer, or audience.
- The token is expired or not yet valid.
- The API key does not exist, is revoked, or is invalid.
- The session has expired or credentials are no longer accepted.
- A request signature or HTTP-layer identity is rejected. If mTLS is rejected during the TLS handshake, the connection may close before the server can send an HTTP status.

Do not return 401 merely because the caller lacks permission for an action. If credentials authenticate successfully but permissions are insufficient, consider 403 or 404 according to the object concealment policy.

### 3.1. 401 Must Include WWW-Authenticate

Per HTTP semantics, a 401 response must contain at least one WWW-Authenticate header with a challenge applicable to the resource. For an API using Bearer tokens, for example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Cache-Control: no-store
Content-Type: application/problem+json
~~~

When a token is invalid, an API following OAuth 2.0 Bearer Token Usage can return an appropriate error:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api", error="invalid_token"
Cache-Control: no-store
Content-Type: application/problem+json
~~~

Do not include tokens, signatures, secrets, or internal verification details in the header. Clients need to know that the credentials were rejected and which authentication scheme applies, not which key or check failed.

### 3.2. Distinguishing Missing, Expired, and Invalid Credentials

An API can use the same 401 status for these cases, while error codes in Problem Details must remain stable and avoid leaking sensitive information. Example:

| Scenario | Status | Suggested public error code |
|---|---:|---|
| Missing credential | 401 | authentication_required |
| Expired credential | 401 | invalid_token or credential_expired if permitted by contract |
| Invalid token signature | 401 | invalid_token |
| Revoked API key | 401 | invalid_credential |

Do not return overly detailed distinguishing messages if that helps attackers probe credentials. For login, a generic message such as "Invalid credentials" can be used for both non-existent usernames and wrong passwords. Login rate limiting is a separate control and can return 429 when the caller exceeds thresholds.

### 3.3. 401 Is Not a Way to Request Elevated Permissions

If an access token is valid but lacks scope, RFC 6750 defines the insufficient_scope case, which typically uses 403. Do not force the client to re-login repeatedly if the account was never granted the permission. The client needs to know the action was denied by policy so it can stop or go through a permission-request workflow.

### 3.4. 401 Response Example

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api", error="invalid_token"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "detail": "A valid access token is required.",
  "code": "authentication_required",
  "traceId": "tr_7f2a91"
}
~~~

traceId is an API-defined extension used to look up internal logs. Do not include the received token, raw JWT claims, or detailed cryptographic reasons in the response.

## 4. 403 Forbidden: Caller Authenticated, Action Denied

403 indicates that the server understood the request but refuses to perform it. In APIs, the typical case is an authenticated principal who does not meet the required permissions or policy.

Examples:

- A user lacks the USER_ROLE_MANAGE function permission.
- An API client has a read scope but calls a write endpoint.
- A logged-in employee is not permitted to approve refunds.
- A principal is blocked by policy due to account status or workflow state.
- A caller is allowed to access the system but cannot use administrative functions.

### 4.1. Distinguishing Function Authorization and Object Authorization

Function authorization answers: "Is the principal allowed to invoke this type of action?"

Object authorization answers: "Is the principal allowed to perform this action on this specific object?"

Example:

| Check | Result | Typical status |
|---|---|---:|
| User lacks INVOICE_EXPORT permission | Not allowed to call export function | 403 |
| User has export permission, but invoice belongs to another tenant | Not allowed to access object; existence may be concealed | 404 or 403 per policy |
| User has read permission for invoice, but not edit permission | Can read, cannot update | 403 |
| User has refund permission, but transaction is not in an allowed state | Workflow precondition not met | Typically 409 or contract-appropriate code, not 403 by default |

Do not turn every business error into 403. For instance, a locked invoice or an already captured payment may be a state conflict (409 Conflict), even when the caller has full permissions. Authorization and business state are two different questions.

### 4.2. How Much Should 403 Explain?

The response should indicate the action was denied at a level sufficient for the client to handle, without exposing:

- Internal role or permission lists.
- Names of users who have approval rights.
- Structure of other tenants or objects.
- Anti-fraud rules and risk thresholds.
- Unpublished system protection policies.

Example:

~~~http
HTTP/1.1 403 Forbidden
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/forbidden",
  "title": "Forbidden",
  "status": 403,
  "detail": "You are not allowed to perform this action.",
  "code": "action_not_permitted",
  "traceId": "tr_2d0c51"
}
~~~

If using OAuth Bearer and a token is valid with insufficient scope, the API can use an appropriate challenge/error such as insufficient_scope per the contract and RFC 6750. Do not return administrative scope lists or permissions of other users.

### 4.3. Do Not Use 401 to Mask Authorization Errors

If every request lacking permissions returns 401, clients may clear sessions, prompt for re-login, or refresh tokens pointlessly. This creates poor user experience and obscures authorization errors in monitoring. Use 401 for authentication failures; use 403 for permission/policy denials when a 404 concealment policy does not apply.

## 5. 404 Not Found: Resource Not Found or Intentionally Concealed

404 is commonly used when a route or resource does not exist. HTTP also permits the server to use 404 when it does not wish to disclose whether an access-denied resource exists.

Scenarios:

- The path or endpoint does not exist.
- The object ID does not map to a resource.
- The resource was deleted or is no longer available.
- The object exists, but policy requires concealing it from unauthorized callers.
- The object lies outside tenant scope and the API does not want to disclose existence.

### 5.1. 403 or 404 for Unauthorized Objects?

This is a security policy decision, not a rule based solely on the database.

**Return 403** when the API may publicly acknowledge the object's existence and needs to clarify that the caller was denied permission. For example, an administrator knows an invoice exists but lacks permission to approve it.

**Return 404** when revealing whether an object exists creates an enumeration or data leakage risk. For example, a user of tenant A sends an invoice ID belonging to tenant B. The API can return the same 404 as when the ID does not exist.

Choose a consistent policy for each resource type and action. Do not let a GET endpoint conceal with 404 while a DELETE endpoint returns 403 for the exact same object if that discrepancy unintentionally discloses existence.

### 5.2. Preventing IDOR/BOLA When Using 404

Returning 404 does not automatically fix Broken Object Level Authorization. The server must still check the object against the authenticated principal and tenant.

A safer approach is scoping the query from the start:

~~~java
Invoice invoice = invoiceRepository
    .findByIdAndTenantId(invoiceId, principal.tenantId())
    .orElseThrow(ResourceNotFoundException::new);

if (!invoicePolicy.canRead(principal, invoice)) {
    // If policy requires concealment, return the same type of 404.
    throw new ResourceNotFoundException();
}
~~~

This is an abridged example. In a real system, tenantId must come from a verified security context/membership; never take it directly from query parameters or request bodies. If policy chooses 403 for existing, disclosable objects, the corresponding exception can be thrown. Tenant-scoped queries help avoid accidentally fetching cross-tenant objects prior to checks.

### 5.3. Reducing Probing Through Responses

When using 404 to conceal objects:

- Use the same status and error code for non-existent and concealed objects.
- Do not write object_exists_but_forbidden in public responses.
- Do not include the object's owner, tenant, or metadata in the body.
- Avoid noticeable differences in headers, content length, or cache behavior.
- Consider timing side channels if queries for existing and non-existent objects follow vastly different execution paths.
- Do not allow bulk lookups to return per-ID results in a way that reveals out-of-scope objects.

It is impossible to guarantee identical processing times for every request in real systems. The goal is to avoid easily exploitable differences and refrain from exposing unnecessary information.

### 5.4. Be Careful with Caching of 404

404 responses can be cached under HTTP caching rules. For responses depending on principal, tenant, or current permissions, shared caches can cause one user's result to be served to another user or retain stale results after permissions change.

For authentication/authorization errors or 404 concealment of sensitive resources, consider Cache-Control: no-store. If caching is needed, define cache keys, private/shared behavior, Vary, and TTL accurately according to the authorization context. Do not let CDNs cache dynamic 404s by URL while ignoring identity.

### 5.5. Do Not Use 404 for All Backend Errors

Database timeouts, unavailable services, or query errors do not mean an object does not exist. Mapping infrastructure errors to 404 misleads clients and hides outages in monitoring. Use 500, 502, 503, or 504 depending on the cause and contract.

## 6. 429 Too Many Requests: Rate Limit Exceeded

429 is used when a client sends too many requests within a time window or exceeds applied rate limits. Limits can be based on IP, API key, user, tenant, subscription, endpoint, action, or shared resources.

Examples:

- Sending OTPs beyond the allowed count.
- Calling a search API too fast.
- Creating export jobs exceeding concurrent quotas.
- Calling a login endpoint at an abnormal frequency.
- An API client exceeding its plan quota.
- Sending too many requests to a CPU-intensive endpoint.

### 6.1. 429 vs. 403 and 503

| Scenario | Appropriate status | Explanation |
|---|---|---|
| Caller lacks permission to call endpoint | 403 | Permission issue, not request rate |
| Caller exceeds user/token/tenant rate limit | 429 | Caller exceeded request limits |
| Entire service overloaded or under maintenance | 503 | Service capacity is unavailable |
| Upstream does not respond in time | 504 | Gateway/proxy timed out waiting for upstream |
| Upstream returns invalid response | 502 | Gateway received an error response from upstream |

Do not return 429 for every overload error. If the system lacks global capacity and cannot serve requests across many callers, 503 usually describes it better. Conversely, if a single tenant exceeds its quota while the service operates normally, 429 is more appropriate.

### 6.2. Retry-After

A 429 response can contain Retry-After to indicate when the client should try again. The value can be a number of seconds to wait or an HTTP-date per HTTP semantics.

Example:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/rate-limit-exceeded",
  "title": "Too many requests",
  "status": 429,
  "detail": "The request limit has been reached. Try again later.",
  "code": "rate_limit_exceeded",
  "traceId": "tr_81b4f0"
}
~~~

Retry-After is not mandatory in every 429 response. If the system cannot predict the reset time, it can omit this header or provide a conservative wait time. Do not include internal thresholds, classification keys, or information about other callers in the response.

### 6.3. Designing Multi-Dimensional Rate Limits

A rate limiter relying solely on IP is usually insufficient:

- Many legitimate users may share NAT or corporate proxies.
- Attackers can distribute requests across many IPs.
- A leaked API key can be used from multiple sources.
- One tenant can generate heavy load even if each individual user stays below thresholds.
- Endpoints with different costs require different quotas.

Combine limits by principal, tenant, API client, endpoint/action, IP/network, and global capacity. For anonymous endpoints, IP/network signals can be used alongside additional controls. Do not allow a single IP to permanently lock out a victim's account by sending requests on their behalf.

### 6.4. Burst, Sustained Rate, and Concurrency

Rate limits can control multiple characteristics:

- **Burst:** number of requests allowed in a very short period.
- **Sustained rate:** average rate over a longer window.
- **Concurrency:** number of operations running simultaneously.
- **Quota:** total usage within a billing cycle or term.
- **Cost budget:** relative cost of an endpoint or query.

429 generally suits request rate or quota limits. If a workflow hits a state conflict because a prior operation has not finished, 409 may fit better. If a request is too expensive due to an oversized payload/query, 413 or 400/422 may fit depending on the cause; do not use 429 in place of validation.

### 6.5. Client-Side Retries Must Be Controlled

Clients should:

- Respect Retry-After if present.
- Use exponential backoff and jitter when retrying.
- Set a maximum retry count and overall deadline.
- Avoid retrying continuously in an unbounded loop.
- Avoid retrying 401 with the same invalid credentials.
- Avoid retrying 403/404 as transient errors.
- For write requests, use an idempotency key if supported by the API before automatically retrying after a timeout/429.

If the server returns 429 before executing the operation, the client still needs to rely on the contract to know whether the request was accepted. For write operations, responses need to clarify status and idempotency to avoid duplicate side effects.

## 7. Related Statuses to Avoid Misusing These Four Codes

401, 403, 404, and 429 do not cover every API error. Several other statuses often need to be distinguished:

| Status | Meaning | Example |
|---|---|---|
| 400 Bad Request | Request is syntactically or structurally invalid | Malformed JSON, invalid query parameter format |
| 405 Method Not Allowed | Method is not supported for the resource | Calling DELETE on a GET-only endpoint |
| 409 Conflict | Conflicts with current state | Payment already captured yet client sends capture again |
| 413 Content Too Large | Request body exceeds limit | Upload body larger than configured limit |
| 415 Unsupported Media Type | Content-Type is not supported | Sending XML to a JSON-only endpoint |
| 422 Unprocessable Content | Syntactically valid content that cannot be processed semantically | Invalid date range or domain rule violation |
| 500 Internal Server Error | Unexpected error inside the server | Unhandled exception |
| 502 Bad Gateway | Gateway received an invalid response from upstream | Upstream returned malformed payload/protocol |
| 503 Service Unavailable | Service is temporarily unable to serve | Maintenance or global overload |
| 504 Gateway Timeout | Gateway did not receive a timely response from upstream | Provider failed to respond before deadline |

Statuses must be chosen according to cause and HTTP semantics, not by whatever is easiest to write in an exception handler.

## 8. Standardizing Error Responses

Status codes indicate the result category at the HTTP layer. The response body provides a stable error code and just enough information for the client. RFC 9457 Problem Details with media type application/problem+json can be used.

Common standard fields:

- type: URI identifying the problem type.
- title: short description of the error type.
- status: corresponding HTTP status.
- detail: safe explanation specific to this occurrence.
- instance: URI/reference identifying the occurrence if needed.

Extensions such as code, traceId, or retryable can be added if specified by the contract. Do not put stack traces, SQL, secrets, access tokens, class names, internal hostnames, or anti-abuse rules into the body.

### 8.1. One Unified Envelope, Content per Status

403 example:

~~~json
{
  "type": "https://api.example.test/problems/forbidden",
  "title": "Forbidden",
  "status": 403,
  "detail": "You are not allowed to perform this action.",
  "code": "action_not_permitted",
  "traceId": "tr_2d0c51"
}
~~~

404 concealment example:

~~~json
{
  "type": "https://api.example.test/problems/not-found",
  "title": "Not Found",
  "status": 404,
  "detail": "The requested resource was not found.",
  "code": "resource_not_found",
  "traceId": "tr_4a0b17"
}
~~~

429 example:

~~~json
{
  "type": "https://api.example.test/problems/rate-limit-exceeded",
  "title": "Too many requests",
  "status": 429,
  "detail": "The request limit has been reached. Try again later.",
  "code": "rate_limit_exceeded",
  "traceId": "tr_81b4f0"
}
~~~

code should remain stable across versions; do not use free-form messages for client control logic. detail can be localized, yet clients should rely on status and code.

### 8.2. Do Not Let Body and Status Contradict

Do not return HTTP 200 with body status 401, or HTTP 403 while the body states status 404. Proxies, caches, SDKs, and monitoring rely on the real status. The body must reflect the same status; if using Problem Details, the status field must match the HTTP response.

### 8.3. Do Not Return Overly Detailed Errors

Do not return:

- "User exists but does not belong to this tenant."
- "This invoice ID belongs to merchant ABC."
- "Invalid token signature because key version K3 was revoked."
- "Rate limit triggered due to 17 requests in 4 seconds from IP X."
- "Role admin currently has permission Y."

These details can help attackers perform enumeration, probe policies, or tune automation. Use internal reason codes in logs/audits with appropriate access controls.

## 9. Caching, Headers, and Information Leakage via Errors

Error responses are also data that can be cached, logged, measured, or displayed to others.

### 9.1. Cache-Control

For 401, 403, and 404 dependent on authentication/authorization, consider Cache-Control: no-store to prevent browsers/proxies/CDNs from storing sensitive responses. Specifically, 404 concealment may depend on principal or tenant; shared caches must not serve a prior caller's result to a subsequent caller.

For 429, caching decisions must consider the rate-limit key. A 429 response for token A should not be cached and returned to token B solely because the URL is identical. Usually, no-store is the simplest choice for personalized rate-limit errors.

### 9.2. Security Headers

Retain required headers such as WWW-Authenticate for 401 and Retry-After for 429 when retry timing can be determined. Do not allow reverse proxies to strip challenges or overwrite statuses. For responses containing sensitive data, use appropriate cache policies and avoid placing credentials in URLs.

### 9.3. CORS and Error Responses

If browser clients need to read the error body, the CORS policy must allow valid origins and expose necessary headers like Retry-After if the client needs to read them. CORS does not replace authorization; do not reflect arbitrary Origins just so clients can see errors.

### 9.4. Logs and Traces

Logs should record:

- HTTP status and internal error code.
- Route template, method, and request/trace ID.
- Pseudonymized principal/tenant reference when needed.
- Authentication/authorization/rate limit decision.
- Policy version and node/region if meaningful.

Do not log raw tokens, cookies, API keys, passwords, sensitive bodies, or concealed resource details. Restrict log read access and retention as security data.

## 10. Status Mapping in Spring Security

In Spring applications, separate handling of authentication failures, authorization denials, object concealment, and rate limits instead of lumping everything into one exception handler.

### 10.1. AuthenticationEntryPoint for 401

Illustrative example:

~~~java
http.exceptionHandling(config -> config
    .authenticationEntryPoint((request, response, exception) -> {
        response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
        response.setHeader(
            HttpHeaders.WWW_AUTHENTICATE,
            "Bearer realm=\"api\"");
        response.setHeader(HttpHeaders.CACHE_CONTROL, "no-store");
        response.setContentType("application/problem+json");
        objectMapper.writeValue(
            response.getOutputStream(),
            problemBody(401, "authentication_required"));
    })
);
~~~

This snippet only illustrates mapping. Use challenges matching the implemented authentication scheme, ensure error response handling does not leak exceptions, and verify the actual filter chain. If using an OAuth Bearer resource server, leverage Spring Security's appropriate entry point/handler mechanisms to preserve proper Bearer token semantics.

### 10.2. AccessDeniedHandler for 403

~~~java
http.exceptionHandling(config -> config
    .accessDeniedHandler((request, response, exception) -> {
        response.setStatus(HttpServletResponse.SC_FORBIDDEN);
        response.setHeader(HttpHeaders.CACHE_CONTROL, "no-store");
        response.setContentType("application/problem+json");
        objectMapper.writeValue(
            response.getOutputStream(),
            problemBody(403, "action_not_permitted"));
    })
);
~~~

This handler processes function/policy denials at the security layer. Object-level policies may reside in the service/domain layer and require separate mapping to 403 or 404 per the concealment policy.

### 10.3. ResourceNotFound for 404

Do not catch every AccessDeniedException and convert it to 404. Use 404 concealment only where policy requires hiding existence, and apply it consistently to that resource.

~~~java
@GetMapping("/invoices/{id}")
InvoiceResponse getInvoice(
        @PathVariable UUID id,
        CurrentPrincipal principal) {

    Invoice invoice = repository
        .findByIdAndTenantId(id, principal.tenantId())
        .orElseThrow(ResourceNotFoundException::new);

    if (!invoicePolicy.canRead(principal, invoice)) {
        throw new ResourceNotFoundException();
    }

    return mapper.toResponse(invoice);
}
~~~

This example illustrates a concealment policy. If the API is allowed to disclose that the object exists, 403 can be returned when policy denies access. The tenant in principal must be verified from authentication/membership, not taken from the request.

### 10.4. RateLimitExceeded for 429

~~~java
@ExceptionHandler(RateLimitExceededException.class)
ResponseEntity<ProblemDetail> handleRateLimit(
        RateLimitExceededException exception) {

    ProblemDetail body = ProblemDetail.forStatusAndDetail(
        HttpStatus.TOO_MANY_REQUESTS,
        "The request limit has been reached. Try again later.");
    body.setType(URI.create(
        "https://api.example.test/problems/rate-limit-exceeded"));
    body.setProperty("code", "rate_limit_exceeded");

    return ResponseEntity.status(HttpStatus.TOO_MANY_REQUESTS)
        .header(HttpHeaders.RETRY_AFTER,
            Long.toString(exception.retryAfterSeconds()))
        .header(HttpHeaders.CACHE_CONTROL, "no-store")
        .body(body);
}
~~~

Only send Retry-After if a reasonable wait time is known. Do not return internal counters or bucket keys. The rate limiter must decide atomically and have an appropriate strategy when running across multiple instances.

## 11. Testing Status Codes and Security Behavior

Testing should verify not only the correct status, but also headers, body, caching, and absence of side effects when requests are rejected.

| Test group | Request/scenario | Expected outcome |
|---|---|---|
| Missing credential | Call auth-required endpoint without token | 401 and WWW-Authenticate |
| Invalid token | Token with wrong signature/audience or expired | 401; no verification details leaked |
| Insufficient scope | Valid token lacking required scope | 403 per contract; no re-login forced |
| Function denial | User lacks permission for action | 403 and no side effects |
| Object hidden | Non-existent ID and cross-tenant ID | Same 404/body policy if concealment is enabled |
| Object visible denial | Existing object allowed to be disclosed, action forbidden | 403 |
| BOLA | Swap object ID to another tenant | Cannot read/modify/delete out-of-scope object |
| Rate limit | Send requests above threshold | 429; accurate Retry-After if present |
| Service overload | Entire service lacks capacity | 503 instead of pretending it is caller's quota |
| Business conflict | Payment in non-capturable state | 409 or contract equivalent, not misclassified as 403 |
| Cache | Call same URL with two different principals | No cross-privilege cache reuse |
| Error body | Compare body status and HTTP status | Always consistent |
| Side effect | Request rejected with 401/403/404/429 | Denied business operation is not executed |
| Client retry | Client receives 429 and Retry-After | Waits properly, uses backoff, no infinite retry |
| Logging | Request contains token/PII | Logs contain no credentials or sensitive payloads |

### 11.1. Testing 404 Concealment

Create two cases:

1. Object ID does not exist.
2. Object exists, yet caller lacks permission to know or access it.

Compare status, error code, response schema, headers, and cache behavior. If policy requires concealment, the two cases must be equivalent across observable API properties. Also test list/search/bulk endpoints because attackers may use other endpoints to infer object existence.

### 11.2. Testing 429 and Concurrency

Send concurrent requests across multiple instances or multiple clients sharing a tenant to verify the limiter does not grant quota beyond tolerance. Check reset windows, clock skew, rate-limit store failover, and behavior on store timeout. A local limiter may exceed thresholds under distributed traffic; test against the actual deployment topology.

### 11.3. Testing 401 Challenges and SDK Behavior

Verify the gateway does not strip WWW-Authenticate, the client SDK distinguishes 401 from 403, and it refreshes tokens only when appropriate. An SDK should not loop refresh attempts indefinitely if the refresh token has been revoked.

## 12. Monitoring and Error Analysis

Track status rates by endpoint template, tenant/client tier, and time:

- Spikes in 401 may indicate expired credentials, misconfigured issuer, or credential stuffing.
- Increases in 403 may reflect policy changes, permission drift, or clients calling wrong functions.
- Increases in 404 on object endpoints may indicate enumeration, bad IDs, or routing errors.
- Increases in 429 may reflect abuse, overly low quota configuration, or improper client retries.

Do not lump all 4xx into a single metric. Likewise, do not treat every 401/403 as an attack; combine route, internal reason code, deployment version, and configuration changes.

Metrics should use endpoint templates rather than paths containing real IDs to avoid high cardinality and data leakage. Logs can contain request ID, pseudonymized principal reference, tenant reference, status, and policy reason. Do not put tokens, passwords, API keys, or sensitive object data into labels/metrics.

Useful alerts:

- Sharp rise in 401 after signing key rotation.
- Spike in 403 after permission policy changes.
- Increase in 404 on endpoints with sequential object IDs.
- Surge in 429 for a tenant or API client above baseline.
- 401 response missing WWW-Authenticate.
- 429 missing Retry-After on endpoints where wait time is predictable.
- Error body status mismatching HTTP status.

## 13. Common Mistakes

- **Using 401 for every error:** clients cannot distinguish authentication from authorization.
- **Using 403 when a token expires:** masks credential errors and prevents clients from refreshing properly.
- **Using 401 when scope is missing:** creates unnecessary re-login loops.
- **Using 404 as a substitute for authorization:** objects remain accessible via other endpoints if object policies are missing.
- **Returning 403 for cross-tenant objects when intending to conceal:** exposes that the resource exists.
- **Returning 404 for database errors:** masks outages and misleads clients.
- **Using 429 for global service overload:** confuses service capacity failures with caller rate limits.
- **Omitting Retry-After or unbounded client retries:** increases load while the limiter is protecting the system.
- **Returning detailed errors:** leaks roles, tenants, objects, tokens, or anti-abuse rules.
- **Caching errors by URL while ignoring principal:** causes leakage or retains stale decisions.
- **Mismatched HTTP status and body status:** proxies/SDKs/monitoring interpret inconsistently.
- **Not testing side effects:** a rejected request still executes business updates beforehand.
- **Using a single error handler for all exceptions:** business conflicts, validation, and infrastructure failures get mis-mapped.

## 14. Pre-Release Checklist

- [ ] 401 is used only when credentials are missing or unverified per the contract.
- [ ] Every 401 response includes an appropriate WWW-Authenticate challenge.
- [ ] 403 is used for function/policy denials when the API can publicly acknowledge the denial.
- [ ] Insufficient scope is not treated as a prompt to re-authenticate.
- [ ] 403/404 policies for objects are defined by resource type and threat model.
- [ ] 404 concealment is applied consistently across read, update, delete, search, and bulk endpoints.
- [ ] Object queries are scoped by verified tenant/principal context.
- [ ] 404 responses do not expose objects, owners, or tenants when concealment is needed.
- [ ] Cache policies do not share personalized error responses across principals.
- [ ] 429 is used only for applicable rate limits/quotas; global service overload is distinguished with 503.
- [ ] Retry-After is sent when wait time can be determined.
- [ ] Rate limits account for tenant, principal, client, endpoint/action, and global capacity appropriately.
- [ ] Client retries implement backoff, jitter, deadlines, and idempotency for writes.
- [ ] Error bodies use a stable schema, with matching HTTP status and body status.
- [ ] Responses contain no stack traces, secrets, tokens, or internal policies.
- [ ] Logs/metrics distinguish 401, 403, 404, and 429 without storing sensitive data.
- [ ] Tests cover authentication, scopes, BOLA, concealment, caching, rate limiting, and side effects.
- [ ] SDKs/gateways preserve challenge headers and Retry-After.

401, 403, 404, and 429 carry different meanings and lead to different client behaviors. When an API clearly distinguishes authentication, authorization, object visibility, and rate limiting—while controlling caching, response bodies, and side effects—status codes become a reliable part of the security contract rather than just numbers returned on failure.
