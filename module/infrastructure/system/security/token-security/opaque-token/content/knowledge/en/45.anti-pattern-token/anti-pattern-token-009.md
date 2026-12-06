# Swallowing Authorization Server Errors

> **Chapter:** Token Anti-Patterns  
> **Lesson:** Swallowing Authorization Server Errors  
> **Scope:** OAuth 2.0 opaque access tokens, RFC 7662 Token Introspection, Resource Server (RS), Authorization Server (AS), Spring Security, HTTP error semantics, fail-closed, retry/cache/resilience, and production operations.
>
> **Objective:** Identify and eliminate the anti-pattern of turning introspection incidents into fake token errors, granting access when the AS cannot verify tokens, or swallowing errors so clients/operators cannot see the true state. Properly classify `active:false`, AS caller failures, rate limits, server errors, timeouts, and protocol failures; preserve security boundaries while returning an operable error contract.

## 1. Anti-pattern: what is swallowing Authorization Server errors?

Opaque access tokens are typically verified by a Resource Server calling the Authorization Server's introspection endpoint. When the AS does not respond, some implementations try to "keep the API running" by:

- Catching every exception and returning `401 invalid_token`.
- Returning `200 OK` with a default principal on AS timeout.
- Swallowing the error, returning an empty principal, or bypassing the filter.
- Returning `403 insufficient_scope` for all AS errors.
- Retrying infinitely until the AS recovers.
- Using cached `active:true` past expiration or after revocation.
- Logging "invalid token" even though the AS returned 503.
- Returning a generic error without metrics/logs to distinguish the cause.

This is an anti-pattern because **token state and AS reachability are two different events**. When the AS cannot reply, the RS does not know whether the token is active or inactive. Calling it an invalid token breaks semantics; letting the request proceed breaks the authorization boundary.

## 2. Why must introspection errors be properly classified?

An opaque-token request has at least three outcome layers:

1. **Token result:** did the AS confirm the token active or inactive?
2. **Dependency result:** did the RS reach the AS and receive a contract-compliant response?
3. **Resource authorization result:** does the authenticated principal have the right issuer, audience, scope, tenant, owner, and ACL for the operation?

Examples:
- AS returns HTTP 200, `active:false`: the token is unusable for that caller/context.
- AS returns HTTP 503: the AS is currently unable to serve; there is no verdict yet that the token is invalid.
- AS returns HTTP 200, `active:true`, yet lacks `orders:write`: the token is active yet the request lacks permission.
- AS returns HTTP 200, `active:true`, right scope yet audience is Billing: Orders RS must deny.

Collapsing all of these into a single `authenticated` boolean loses information required for security and operations.

## 3. Introspection flow and where errors can arise

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Resource Server
    participant Cache as L1/L2 Cache
    participant A as Authorization Server
    participant P as Protected API

    C->>R: Authorization: Bearer token
    R->>Cache: Lookup token + trusted context
    alt Fresh verified cache hit
        Cache-->>R: Cached introspection result
    else Cache miss
        R->>A: POST /introspect + RS caller authentication
        alt Valid active token
            A-->>R: 200 active=true + metadata
        else Inactive token
            A-->>R: 200 active=false
        else Dependency failure
            A-->>R: 429 / 5xx / timeout / TLS error
        end
    end
    R->>R: Validate issuer, audience, expiry, scope
    R->>R: Validate tenant, owner, ACL
    alt Authorized
        R->>P: Execute protected operation
        P-->>C: Business response
    else Denied or unverifiable
        R-->>C: Correct sanitized error
    end
```

A valid cache hit can avoid a remote call. Yet on a cache miss when the AS errors, the RS must never infer an active state from "not receiving an answer".

## 4. RFC 7662: `active:false` is a valid response

RFC 7662 defines introspection responses as having an `active` member. For tokens that are inactive/unusable for the caller, the AS may return HTTP 200 with:

```json
{
  "active": false
}
```

This is not a connection error. The AS answered according to protocol and indicated the token is not active for the querying resource server.

Do not assume `active:false` always means the token was revoked. It could be unknown, expired, revoked, not yet valid, or disallowed in the caller/resource context. The RS usually does not need to expose detailed internal causes to the client.

## 5. RFC 7662: AS call errors are not `active:false`

Distinct cases:

| Upstream situation | Meaning | Conclusion about token |
| --- | --- | --- |
| HTTP 200, `active:true` | Introspection succeeded | Token active per response |
| HTTP 200, `active:false` | Introspection succeeded | Token inactive for caller |
| HTTP 400 | Invalid request/missing parameter per AS contract | No conclusion that token is invalid |
| HTTP 401 | RS caller authentication failed or bad credential | No conclusion that end-user token is invalid |
| HTTP 403 | RS caller not permitted to introspect | No conclusion that end-user token is invalid |
| HTTP 429 | AS rate limit/quota | No conclusion that token is invalid |
| HTTP 5xx | AS/service dependency failure | No conclusion that token is invalid |
| Connect/read timeout | No timely result received | Unknown/unverifiable |
| TLS/DNS/network failure | Could not establish dependency call | Unknown/unverifiable |
| Malformed response | Violates response contract | Unknown/unverifiable |

Exact AS HTTP statuses can vary by implementation/profile. This table is an operational taxonomy; never rely solely on status codes if the AS contract defines custom error bodies/headers. In particular, RS caller 401 must never become end-user invalid token.

## 6. RFC 6750: distinguishing invalid token vs. insufficient scope

On the API Resource Server, Bearer token error semantics must distinguish:

- **`invalid_token`**: token is invalid, expired, revoked, or unusable after RS verification.
- **`insufficient_scope`**: token is authenticated yet lacks required permissions for the resource/operation.
- **`invalid_request`**: request uses malformed/invalid Bearer authentication per RFC 6750.

An AS dependency failure proves neither that the token is invalid nor that scopes are missing. Therefore, never automatically map AS timeout/503 to `401 invalid_token` or `403 insufficient_scope`.

For infrastructure failures, the API can return `502`, `503`, or `504` per its error contract, with a sanitized body. Choose exact statuses per gateway/API conventions and test end-to-end; never return upstream internal responses or AS details to clients.

## 7. Anti-pattern: mapping every introspection exception to 401

Wrong example:

```java
try {
    return introspector.introspect(token);
} catch (Exception ex) {
    throw new InvalidBearerTokenException("Invalid token");
}
```

This code conflates:
- AS returned inactive.
- AS caller secret expired.
- AS 429 quota.
- AS 503.
- Network timeout.
- TLS trust failure.
- Malformed JSON.
- Programming/configuration bugs.

Consequences:
1. Clients think their token expired and refresh.
2. Many clients refresh together, adding load to the AS.
3. Operators do not see the AS outage or credential rotation failure.
4. Availability dashboards misreport auth failures.
5. Incident response focuses on users/sessions instead of the dependency.
6. Retry/refresh storms can prolong the outage.

Emit `invalid_token` only when the RS has evidence the token is unusable, such as an AS response `active:false` or trusted expiry/validation policies deciding to deny.

## 8. Anti-pattern: mapping every error to 403

`403 Forbidden` normally expresses that an authenticated principal lacks sufficient rights for the resource. If the AS timed out, the RS does not yet have a verified principal.

Returning 403 for an AS outage causes:
- Clients may not refresh/retry even though the dependency will recover.
- Security dashboards misreport insufficient scope.
- Support asks to grant extra scopes for the wrong reason.
- Authorization-denial analytics get polluted.
- Client retry policies fail to handle dependency failures properly.

Use 403 for scope/authorization denials after authentication succeeds; use the dependency error contract for introspection failures where token state cannot be determined.

## 9. Severe anti-pattern: failing open when the AS does not respond

Wrong example:

```java
try {
    return introspector.introspect(token);
} catch (RuntimeException unavailable) {
    return defaultAuthenticatedPrincipal();
}
```

Or equivalent configurations:
- AS timeout -> `permitAll`.
- AS 5xx -> assume `active:true`.
- Cannot parse response -> principal with default scopes.
- Cache miss -> trust client-sent claims.
- Circuit breaker OPEN -> bypass Bearer filter.

Consequences can include unauthenticated access, cross-tenant data exposure, privilege escalation, and untrustworthy audits.

**Without a verified result, there is no access.** Without a positive cache entry still valid per policy, the RS must deny processing the protected operation and report an appropriate dependency failure.

## 10. Distinguishing fail closed from "return 401 for everything"

Fail closed means granting no access when verification is impossible. It **does not require** telling the client the token is invalid.

| Verification outcome | Authentication decision | Illustrative public response |
| --- | --- | --- |
| Missing/malformed Bearer token | Not authenticated | 400/401 per RFC 6750/request contract |
| AS returns `active:false` | Authentication denied | `401 invalid_token` |
| AS active, insufficient scope | Authenticated, unauthorized | `403 insufficient_scope` |
| AS timeout/503, no fresh cache | Unverifiable; deny operation | 503/504 per dependency contract |
| AS caller 401/403 | Dependency/configuration failure | 502/503 or internal service error contract |
| AS response malformed | Dependency protocol failure | 502/503 per API contract |
| Wrong audience | Authentication/profile validation denied | 401 or 403 per published policy |
| Tenant/owner ACL deny | Authenticated yet unauthorized | 403 or 404 per resource-disclosure policy |

Response statuses are part of the API contract. Regardless of which status is chosen, **never return protected data or execute side effects before verification/authorization**.

## 11. Classifying exceptions before mapping to HTTP

An internal taxonomy can be:

```text
TOKEN_INACTIVE
TOKEN_PROFILE_INVALID
INSUFFICIENT_SCOPE
TENANT_OR_OWNER_DENIED

AS_CALLER_AUTH_FAILURE
AS_CALLER_FORBIDDEN
AS_RATE_LIMITED
AS_SERVER_FAILURE
AS_TIMEOUT
AS_CONNECT_FAILURE
AS_TLS_FAILURE
AS_PROTOCOL_FAILURE

LOCAL_CONFIGURATION_FAILURE
LOCAL_RESOURCE_EXHAUSTED
UNEXPECTED_INTERNAL_FAILURE
```

Each category needs:
- Clear source exception/status.
- Clear security decision (deny/unknown).
- Public response mapping.
- Retryability.
- Bounded metrics label.
- Logging/redaction policy.
- Owner/runbook.

Never use free-form exception messages as categories or metric labels. An enum/typed exception keeps code and dashboards consistent.

## 12. Spring Security: do not assume all exceptions share the same semantics

Spring Security Resource Server handles Bearer tokens via a filter/provider/introspector pipeline. When the opaque introspector throws an exception, public behavior depends on:
- Spring Security version.
- Introspector implementation (Spring default vs. custom).
- Whether exception types/causes are preserved or wrapped.
- Authentication failure handler/entry point.
- `ExceptionTranslationFilter` and controller advice.
- Whether a gateway rewrites statuses/bodies.

Do not assume all versions map `OAuth2IntrospectionException`, `AuthenticationServiceException`, and `BadOpaqueTokenException` identically. Read the behavior of your version and write integration tests over **real HTTP requests through the filter chain**.

If the framework turns an AS timeout into `401 invalid_token`, intentional error mapping is required to separate dependency failures. Do not replace it with custom code that swallows exceptions.

## 13. Preserving root cause and category

An adapter can classify upstream errors into typed exceptions:

```java
final class IntrospectionDependencyException
        extends AuthenticationServiceException {

    private final IntrospectionFailureKind kind;

    IntrospectionDependencyException(
            IntrospectionFailureKind kind,
            String message,
            Throwable cause) {
        super(message, cause);
        this.kind = kind;
    }

    IntrospectionFailureKind kind() {
        return this.kind;
    }
}

enum IntrospectionFailureKind {
    CALLER_AUTH,
    RATE_LIMITED,
    SERVER_ERROR,
    TIMEOUT,
    CONNECTIVITY,
    TLS,
    PROTOCOL
}
```

This is a **custom application type**, not a built-in Spring class. Preserve the cause for operator diagnosis in restricted logs, while keeping public messages free of internal URLs, response bodies, tokens, or secrets.

Do not wrap every error into the same `AuthenticationException` losing the category. Also never let raw free-form exception messages become public responses.

## 14. Error-classifying adapters must rely on transport evidence

Pseudo-implementation:

```java
try {
    return delegate.introspect(token);
} catch (OAuth2IntrospectionException ex) {
    Throwable cause = rootCause(ex);

    if (isTimeout(cause)) {
        throw dependency(TIMEOUT, ex);
    }
    if (isTlsFailure(cause)) {
        throw dependency(TLS, ex);
    }
    if (isConnectionFailure(cause)) {
        throw dependency(CONNECTIVITY, ex);
    }
    if (isUpstreamRateLimit(cause)) {
        throw dependency(RATE_LIMITED, ex);
    }
    if (isUpstreamServerError(cause)) {
        throw dependency(SERVER_ERROR, ex);
    }
    if (isMalformedResponse(cause)) {
        throw dependency(PROTOCOL, ex);
    }

    throw classifyKnownFailureOrPropagate(ex);
}
```

This is **pseudocode**, not a drop-in implementation. Default introspectors wrap HTTP statuses/causes differently across Spring Security and HTTP client versions. If the adapter cannot distinguish safely, keep status unknown and fail closed; do not guess it is an invalid token.

Do not classify based on message strings when typed HTTP exceptions/status metadata are available. Never expose root causes to clients.

## 15. Mapping dependency errors to HTTP via an intentional failure handler

Public contract can be:
- Inactive/profile-invalid token: `401 Bearer invalid_token`.
- Insufficient scope: `403 Bearer insufficient_scope`.
- AS unavailable/timeout: 503/504 per API contract.
- RS-to-AS credential/config error: 502/503 plus operational alert.
- Unexpected internal failure: generic 500.

In Spring Security, a custom `AuthenticationEntryPoint` or `AuthenticationFailureHandler` can participate in mapping, yet **you must verify the exception type survives until the handler**. If the framework already converted a dependency exception into an invalid-token exception, changing only the entry point is insufficient; version-appropriate adapter/provider integration is needed to preserve the category.

Illustrative skeleton:

```java
final class DependencyAwareBearerEntryPoint
        implements AuthenticationEntryPoint {

    private final AuthenticationEntryPoint bearerEntryPoint;

    @Override
    public void commence(
            HttpServletRequest request,
            HttpServletResponse response,
            AuthenticationException exception) throws IOException {

        IntrospectionDependencyException dependency =
            findCause(exception, IntrospectionDependencyException.class);

        if (dependency != null) {
            response.setStatus(statusFor(dependency.kind()));
            response.setContentType("application/json");
            response.getWriter().write(
                "{\"error\":\"authentication_service_unavailable\"}");
            return;
        }

        bearerEntryPoint.commence(request, response, exception);
    }
}
```

The skeleton needs constructors, helper methods, imports, and actual policy mapping. Never hardcode 503 for all errors if the API contract distinguishes timeout (504), upstream protocol error (502), or internal config error (503). Bodies must be sanitized; never return AS responses/causes.

## 16. Keeping Bearer challenges accurate for token failures

For invalid tokens, RFC 6750 defines Bearer challenge semantics. For example, a 401 response can carry:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
```

For insufficient scope, challenges can describe the needed scope per policy. Do not expose sensitive internal scopes/claims in challenges unnecessarily.

For AS dependency outages, do not fake an `invalid_token` challenge when the RS does not know whether the token is invalid. Public 503/504 responses need not emit `Bearer invalid_token`; APIs can provide `Retry-After` if a reliable retry-after policy exists.

Never forward the AS introspection endpoint's raw `WWW-Authenticate` to the API client; that challenge was meant for the RS caller, not the end-user bearer token.

## 17. Do not confuse the two Authorization headers

Two credential headers can exist across two hops:

```text
Client -> Resource Server:
  Authorization: Bearer <access-token>

Resource Server -> Authorization Server:
  Authorization: Basic <introspection-client-credentials>
  Content-Type: application/x-www-form-urlencoded
  token=<access-token>
```

AS HTTP 401 can mean the **RS introspection client** failed to authenticate. This is not an end-user access token 401. Never forward Basic challenges or client credential details to end users.

Logs/proxies/APMs must redact both headers and form bodies containing tokens. Never share a single 401 metric outcome across both hops.

## 18. Retries: retry only transient errors and with a budget

A retry policy can classify:

| Outcome | Retry? | Reason |
| --- | --- | --- |
| HTTP 200 `active:false` | No | Valid token verdict |
| Invalid/malformed Bearer request | No | Client must fix request |
| AS caller 401/403 | No | Credential/policy config needs fixing |
| AS 429 | Conditional | Follow `Retry-After`/quota, bounded |
| AS 5xx | Conditional | Transient only, sufficient deadline remaining |
| Connect/read timeout | Conditional | Retrying can add load |
| TLS trust/hostname failure | No | Security/config error, do not blindly retry |
| Malformed response | Usually no | Protocol/contract issue |
| Local pool exhausted | Usually do not retry immediately | Admission/backpressure issue |

Retries never turn an unknown token into active. If attempts exhaust the budget, return a dependency failure and fail closed.

## 19. Anti-pattern: infinite retries or overly dense synchronous retries

Wrong example:

```java
while (true) {
    try {
        return introspector.introspect(token);
    } catch (Exception ignored) {
        // keep trying
    }
}
```

Or retrying 10 times immediately on every error. When the AS is overloaded, every request creates more requests, prolonging the outage.

Use:
- Low max attempts, perhaps 1–2 retries depending on latency budget.
- Exponential backoff.
- Jitter to avoid synchronizing clients.
- Overall deadline for the entire logical request.
- Retries only for permitted failure categories.
- Retry budgets/global caps.
- No retries for `active:false`, caller 401/403, TLS trust errors, or protocol bugs.

Retry counts and backoffs must match AS quotas, API deadlines, and SLOs; never copy a one-size-fits-all number into production.

## 20. Retry amplification: calculating real AS load

If each logical lookup allows up to 3 HTTP attempts and the AS is failing, an RS receiving 1,000 lookups/s can generate nearly 3,000 outbound attempts/s before counting other pods.

\[
\lambda_{\text{AS}} =
\lambda_{\text{logical misses}}
\times E[\text{attempts per miss}]
\]

For example, 800 misses/s averaging 1.4 attempts/miss:

\[
800 \times 1.4 = 1,120\ \text{AS attempts/s}
\]

This is the AS load, not client request count. Monitor attempts/lookup, retry counts, 429/5xx, and queues. If the retry ratio climbs alongside error ratios, lower retry fan-out and apply bulkheads before the AS collapses completely.

## 21. Circuit breakers are not "fallback authenticated"

A circuit breaker can:
- Stop repeatedly calling a failing dependency.
- Stay open during a recovery window.
- Allow a few half-open probes.
- Reduce pressure and help the AS recover.

A circuit breaker must **never** return a default principal or treat tokens as active. When OPEN:
- Fresh verified cache entries may be used only if still within approved TTL/`exp`/revocation budgets.
- Cache misses/expired entries cannot be verified, so deny the protected operation.
- Return the dependency error contract.
- Emit breaker states/metrics and proper alerts.

Never use fallback-allow for authentication. A safe fallback can be a still-valid cached verified result, yet must be policy-approved and hard-bounded.

## 22. Bulkheads and bounded concurrency

If all requests share an unbounded AS HTTP pool, a slow AS can exhaust RS threads, sockets, and memory.

Design:
- Bounded connection pools.
- Bounded in-flight introspection calls.
- Bounded queue/acquire timeouts.
- Per-AS/caller concurrency budgets.
- Overall request deadlines.
- Cancellation propagation if the client disconnects.
- Metrics for active/pending/rejected/timeouts.

When a bulkhead is full, the RS must fail closed and return an overload/dependency error; never bypass the Bearer filter. Bulkhead rejection is a local capacity signal, not an invalid token.

## 23. Timeouts: never wait on the AS forever

Set timeouts for:
- Connection pool acquire.
- DNS/connect.
- TLS handshake.
- Response/read.
- Total logical introspection operation.
- Overall API request deadline.

For example, if the API p99 budget is 300ms, introspection cannot block for 10 seconds before failing. Reserve budget for authorization, DB, and response.

Timeouts must terminate the operation; never let a future/background request keep writing to cache after the caller timed out or the token was revoked. Cancellation/late-response handling must be tested.

## 24. Anti-pattern: serving stale cache to mask an AS outage

Caching positive introspection responses can cut AS load and weather brief outages within an **approved freshness budget**. However, never:
- Use cache entries past `exp`.
- Extend TTLs on every hit (sliding expiry beyond absolute validity).
- Use `stale-if-error` indefinitely.
- Reuse entries across differing issuer/resource-server caller/tenant contexts.
- Restore pre-revocation snapshots.
- Let in-flight active responses overwrite newer revoke fences.

Cache TTLs must be capped by expiry and revocation/claim freshness policies. When no fresh verified state remains, AS outages lead to denial.

## 25. Distinguishing stale caches from verified caches

A positive cache entry requires at minimum:
- Issuer/trust registration.
- Resource-server/introspection caller context.
- Token fingerprint using a managed HMAC key.
- Minimal principal/claims projection.
- Scope/audience/profile.
- `validatedAt` and absolute `notAfter`.
- Policy/cache schema version.
- Revocation generation/fence if supported by the system.
- Source/validation metadata for auditing.

Avoid caching raw bearer tokens in keys whenever possible; never record fingerprints in metric labels. When copying L2 to L1, preserve absolute `notAfter`/`validatedAt` rather than starting a fresh TTL.

## 26. Cache outages must not become AS successes

When Redis/L2 fails:
- Fresh L1 entries may be used per policy.
- L1 misses may call the AS if capacity/deadline permit.
- If AS misses also fail, fail closed.
- Never fall back to local `active=true`.
- Never use stale L2 snapshots.
- Emit cache dependency error and AS fallback attempt metrics.
- Limit concurrency so a cache outage does not cause an AS stampede.

If an AS outage coincides with a cache outage, the protected API may become unavailable. That is degraded availability to solve via resilience/capacity planning, not by skipping token verification.

## 27. Local configuration errors must be detected early

Errors like a wrong introspection URI, missing secret, disabled caller registration, missing CA in truststore, or empty audience policy are usually not user token errors.

Practices:
- Validate required config at startup.
- Use secret managers and rotation procedures.
- Expose readiness/config versions under access control.
- Alert on AS caller 401/403.
- Do not retry config errors infinitely.
- Do not use broad global fallback credentials.
- Do not turn config errors into `invalid_token`.
- Run smoke tests after deployments/rotations.

Missing configs can mark the service not-ready or return 503; never accept protected requests and silently let them pass.

## 28. Protocol failures: malformed responses do not mean inactive tokens

Example response:

```json
{
  "scope": "orders:read"
}
```

The `active` field is missing. The RS must not assume `active=true`. Other cases:
- JSON parse errors/truncated bodies.
- `active` is not Boolean per contract.
- `scope`/`aud` has wrong types.
- `exp` has wrong units or parse overflow.
- Wrong response content type.
- Oversized body.
- Duplicate/ambiguous JSON fields depending on parser behavior.

These are protocol/AS failures. Fail closed, log sanitized diagnostics, emit `AS_PROTOCOL_FAILURE`, and alert AS/RS integration owners. Never tell clients "token expired" without knowing.

## 29. Error bodies must be sanitized and reveal no internals

Never return to clients:
- AS internal hostnames/IPs.
- Internal introspection endpoint paths.
- Caller registration/client IDs if sensitive.
- Basic credentials/secret versions.
- Raw AS response bodies.
- Exception stack traces.
- Token values/fingerprints.
- Database/Redis errors.
- Tenant membership details of other resources.

A stable body can look like:

```json
{
  "error": "authentication_service_unavailable",
  "message": "Authentication could not be completed. Retry later.",
  "request_id": "correlation-id"
}
```

`request_id` must be a server/gateway-managed correlation ID, not a token or credential. The body must not reveal token state when the AS has not verified it.

## 30. Client behavior: do not turn dependency outages into refresh storms

If the RS returns `401 invalid_token` on AS timeouts:
- SDKs may refresh access tokens.
- Many refresh calls hit the AS simultaneously.
- Refresh token rotation/reuse detection can trigger.
- Clients unnecessarily log users out or clear sessions.
- The AS becomes even more overloaded.

If the RS returns 503/504 per contract:
- Clients can retry requests with exponential backoff+jitter.
- Do not refresh tokens without evidence the token is invalid.
- Honor `Retry-After` if present.
- Do not retry non-idempotent operations without idempotency keys.
- Enforce maximum retry budgets and deadlines.
- Keep error telemetry keyed by request ID.

## 31. Client SDKs: classify responses before refreshing

Clients should handle:
- `401 invalid_token`: refresh/re-auth per client grant policy, with single-flight and bounded attempts.
- `403 insufficient_scope`: do not refresh repeatedly; requires scope/consent/authorization changes.
- `502/503/504` dependency errors: retry requests with backoff+jitter if operations are safe; do not refresh tokens by default.
- `429`: honor `Retry-After` and client quotas.
- Network timeouts: bounded retries, idempotency keys for writes.

With stable error bodies in the API contract, SDKs can recognize dependency unavailability without knowing AS internals. Never pass upstream internals to clients.

## 32. AS caller 401 after secret rotation: runbook

1. Classify upstream 401 on the RS->AS hop; do not record as user `invalid_token`.
2. Identify affected caller registrations/issuer groups.
3. Compare secret versions/config versions across RS pods.
4. Check AS client registration, authentication method, and permissions.
5. Check secret mount/reload semantics.
6. Check whether proxies strip/modify Basic `Authorization` headers.
7. Run a controlled test call with a synthetic token.
8. Never dump Basic headers/secrets into logs.
9. Never retry infinitely with the same credentials.
10. Keep failing closed until caller authentication is restored.
11. After fixing, run valid/inactive/AS-outage smoke tests.

Never ask users to refresh tokens because credentials between the RS and AS are broken.

## 33. AS 429/5xx/timeout: runbook

1. Inspect AS attempts/s and attempts per logical miss.
2. Separate AS 429, 5xx, connect timeouts, read timeouts, TLS, and protocol failures.
3. Inspect pool active/pending/acquire timeouts.
4. Inspect L1/L2 cache hits/misses, evictions, and cold starts.
5. Inspect retry budgets/backoff/jitter/circuit breakers.
6. Check AS quotas and token store DB/queues and deploy events if authorized.
7. Lower retry amplification and enforce bounded concurrency.
8. Use fresh caches only within approved TTL/`exp`/revocation budgets.
9. Fail closed on cache misses/expired entries.
10. When the AS recovers, verify attempts/lookup, p99, and revoke-to-deny.

Never map these errors to `active:false` or `invalid_token`.

## 34. Stale cache or masked revocation: runbook

1. Inspect positive entry age and remaining TTL.
2. Verify absolute `notAfter` was not reset during L2->L1 copy.
3. Verify issuer/RS caller/resource/tenant cache key context.
4. Inspect invalidation event lag and revoke fences.
5. Check whether in-flight active responses wrote caches after revocation.
6. Never restore pre-incident cache snapshots.
7. Perform scoped invalidation by namespace/policy.
8. Cap AS concurrency when purging caches to avoid stampedes.
9. Run controlled revoked-token tests across all RS regions.
10. If revoked/wrong-audience tokens were ALLOWED, handle as a security incident.

Never use infinite `stale-if-error` just to turn availability dashboards green.

## 35. Matrix of 40 test scenarios for the anti-pattern

| # | Scenario | Result to prove |
| --- | --- | --- |
| 1 | AS returns HTTP 200 `active:true` | Proper authentication success |
| 2 | AS returns HTTP 200 `active:false` | `401 invalid_token`, no retry |
| 3 | AS HTTP 401 caller auth | Dependency failure, not user invalid |
| 4 | AS HTTP 403 caller permission | Dependency/config error |
| 5 | AS HTTP 429 | Rate-limit category, bounded retry |
| 6 | AS HTTP 503 | Dependency error, no principal |
| 7 | AS connect timeout | Unknown state, fail closed |
| 8 | AS read timeout | Unknown state, fail closed |
| 9 | TLS trust failure | No fallback, alert |
| 10 | Malformed introspection JSON | Protocol failure |
| 11 | Missing `active` member | Never default to active |
| 12 | `active` wrong type | Reject response |
| 13 | Missing scope after `active:true` | `403 insufficient_scope` |
| 14 | Wrong audience after `active:true` | Deny |
| 15 | Tenant mismatch | Deny, no protected side effects |
| 16 | Owner ACL deny | Deny, do not invoke business mutations |
| 17 | Catch Exception and return `invalid_token` | Test catches wrong mapping |
| 18 | Catch Exception and return 200 | Test catches fail-open |
| 19 | Catch Exception and empty principal | Test must deny |
| 20 | Circuit breaker OPEN | No default principal |
| 21 | Fresh positive cache | Accept only within bounds |
| 22 | Expired cache + AS down | Deny |
| 23 | Cache `stale-if-error` | Never accept outside policy |
| 24 | Cache hit after `exp` | Reject |
| 25 | L2->L1 copy | Preserves absolute `notAfter` |
| 26 | Revocation event before cache write | No stale resurrection |
| 27 | Retry `active:false` | Generates no retry |
| 28 | Retry AS 401 | Does not retry same credentials |
| 29 | Retry AS 503 | Bounded attempts/backoff |
| 30 | Multi-pod retry storm | Global AS budget holds |
| 31 | Bulkhead full | Local overload, no bypass |
| 32 | Pool acquire timeout | Dependency/local capacity error |
| 33 | AS caller secret rotation | Secret not logged, caller alert |
| 34 | Gateway rewrites 503 to 401 | End-to-end test fails |
| 35 | Gateway forwards Basic challenge | Redaction/contract test fails |
| 36 | Client receives 503 | No refresh storm |
| 37 | Client receives `401 invalid_token` | Bounded refresh behavior |
| 38 | Metrics taxonomy | Inactive separated from AS errors |
| 39 | Logs/traces | No raw tokens/secrets/PII |
| 40 | AS outage + no verified cache | Protected operations always fail closed |

The matrix should combine unit tests for classifiers, integration tests across the filter chain, AS HTTP stubs, cache integration, gateway E2E, and client SDK tests. Assert more than status codes: check `SecurityContext`, authorities, database side effects, retry attempts, and logs.

## 36. Code review checklist

- [ ] Never catch broad `Exception` and convert to `invalid_token`.
- [ ] `active:false` is separated from AS caller/transport/protocol errors.
- [ ] No default principal/`active=true`/fail-open fallbacks exist.
- [ ] Exception causes/categories are preserved for operations.
- [ ] HTTP mapping is intentional and integration-tested for your Spring Security version.
- [ ] `401 invalid_token` is used only when the token is verified unusable.
- [ ] `403 insufficient_scope` is used only after authentication succeeds.
- [ ] AS caller 401/403 is never confused with user token 401.
- [ ] Retries apply only to transient categories, with deadlines/budgets/backoff.
- [ ] Circuit breakers/bulkheads never bypass validation.
- [ ] Positive caches have hard `exp`/revocation freshness bounds.
- [ ] Stale caches are never used indefinitely.
- [ ] Logs/metrics/traces contain no bearer tokens/Basic secrets/PII.
- [ ] Gateways/clients do not rewrite dependency errors into invalid tokens.
- [ ] Negative tests confirm zero protected side effects on AS failures.

## 37. Production operations checklist

- [ ] Dashboards separate client->RS from RS->AS.
- [ ] Metrics exist for attempts/lookup, AS statuses, latency, retries, and pools.
- [ ] Alerts exist for AS caller 401/403, 429, 5xx, timeouts, and protocol failures.
- [ ] `active:false` ratio is tracked separately.
- [ ] Dependency, RS authn, and protected API SLOs exist.
- [ ] Runbooks exist for secret rotation, AS outages, stale caches, and retry storms.
- [ ] Synthetic valid/inactive/AS-unavailable probes exist.
- [ ] Redaction is tested across APM, proxies, and application logs.
- [ ] AS quota/concurrency budgets are shared/scoped across RS pods.
- [ ] Fail-closed tests exist when cache and AS fail simultaneously.
- [ ] Client SDK retry/refresh contracts exist.
- [ ] Incident owners/escalation paths exist with the AS platform.

## 38. Self-check questions

**1. Why is an AS timeout not `invalid_token`?**  
Because the RS has not received a verdict to conclude whether the token is active or inactive.

**2. Is RFC 7662 `active:false` an AS error?**  
No. It is a valid response for a token unusable to the caller.

**3. Why does AS HTTP 401 differ from API HTTP 401?**  
AS 401 may mean wrong RS caller credentials; API 401 may mean an invalid end-user bearer token.

**4. When is `403 insufficient_scope` returned?**  
After the token has been authenticated and lacks a required scope.

**5. Does failing closed require returning 401?**  
No. 502/503/504 can be returned per the dependency error contract while still denying protected operations.

**6. Why does mapping every exception to 401 cause a refresh storm?**  
Clients assume their tokens expired and call the token endpoint simultaneously.

**7. Why is retrying `active:false` wrong?**  
It is a valid token verdict, not a transient dependency failure.

**8. What must limit retries on AS 503?**  
Attempts, deadlines, backoff, jitter, retry budgets, and global concurrency.

**9. Can an OPEN circuit breaker fall back to `active=true`?**  
No. Only verified fresh caches per policy; otherwise fail closed.

**10. How can stale caches mask revocation?**  
The RS keeps using stale active state after the token was revoked.

**11. Why is returning 403 for an AS outage misleading?**  
It claims an authenticated principal lacked permissions, whereas the RS has not verified any principal.

**12. Why separate logical lookups from HTTP attempts?**  
One lookup can cache hit, single-flight, or make multiple retries; attempts reflect the actual load hitting the AS.

**13. Should the AS's `WWW-Authenticate` be forwarded to the client?**  
No; that may be a challenge for the RS caller, not the end-user token.

**14. What should a dependency error response body contain?**  
A stable error code and server-generated request ID, with no upstream details/credentials.

**15. If the AS caller secret is wrong, should clients refresh user tokens?**  
No. Fix the RS-to-AS registration/credentials.

**16. How must AS protocol responses missing `active` be handled?**  
Reject the response, classify as a protocol failure, and fail closed.

**17. Should health probes call introspection continuously?**  
No; that can generate load and amplify outages. Use separate dependency health/synthetic probe cadences.

**18. When should 502, 503, or 504 be used?**  
Per the API contract to express upstream/protocol failures, service unavailability, or timeouts; RFC 7662 does not mandate a specific public status mapping.

**19. How do you prove you do not fail open?**  
Fault-inject AS timeouts/503/cache misses and assert zero principals, DB reads/writes, or protected side effects.

**20. What is the core principle?**  
**Not knowing whether a token is active does not mean it is invalid; failing to reach the AS is never a reason to grant access. Classify errors accurately, return the right error contract, stay fail closed, and maintain safe observability to recover the AS.**

## 39. Observability: must see both HTTP hops

There are two distinct HTTP exchanges:

```text
Hop A: Client -> RS
  Bearer access token
  API status / WWW-Authenticate

Hop B: RS -> AS
  RS caller authentication
  POST introspection form with token
  AS HTTP status / active response
```

Dashboards must separate:
- Client-facing API 401/403/502/503/504.
- AS-facing HTTP 200 active/inactive, 400/401/403/429/5xx.
- Connect/read/TLS errors.
- Logical introspection lookups vs. actual HTTP attempts.
- Cache hits/misses/age/stale rejections.
- Authentication outcomes vs. post-authentication authorization outcomes.

Looking only at API 401s leaves operators unable to tell whether the AS returned inactive or RS caller credentials were rejected.

## 40. Minimum metrics for the error taxonomy

The following names are illustrative custom metrics:

```text
oauth_introspection_http_attempts_total
oauth_introspection_http_responses_total{outcome}
oauth_introspection_duration_seconds
oauth_introspection_inflight
oauth_introspection_pool_pending
oauth_introspection_retries_total{reason}
oauth_token_cache_accesses_total{layer,result}
oauth_token_cache_entry_age_seconds
oauth_authentication_results_total{result}
oauth_authorization_denials_total{reason}
oauth_dependency_failures_total{dependency,kind}
oauth_security_fail_open_total
```

Not every metric must be implemented, yet the taxonomy must separate inactive tokens from dependency errors, caller authentication from end-user tokens, scope denials from AS outages, stale cache rejections from normal misses, and retry attempts from logical requests.

If `oauth_security_fail_open_total` exists, it must increment when a detector catches any path bypassing validation; never create a metric hardcoded to zero without tests/oracles.

## 41. PromQL: AS dependency error ratio

Suppose a custom counter has outcomes `active`, `inactive`, `caller_401`, `caller_403`, `rate_limited`, `server_error`, `timeout`, `protocol_error`:

```promql
sum(rate(oauth_introspection_http_responses_total{
  outcome=~"caller_401|caller_403|rate_limited|server_error|timeout|protocol_error"
}[5m]))
/
clamp_min(sum(rate(oauth_introspection_http_responses_total[5m])), 1)
```

Separate inactive ratio:

```promql
sum(rate(oauth_introspection_http_responses_total{
  outcome="inactive"
}[5m]))
/
clamp_min(sum(rate(oauth_introspection_http_responses_total[5m])), 1)
```

Do not include `inactive` in the dependency error numerator when the AS returned a contract-compliant response. This is an example schema; metric labels must match actual instrumentation.

## 42. PromQL: retries per logical lookup

```promql
sum(rate(oauth_introspection_retries_total[5m]))
/
clamp_min(sum(rate(oauth_introspection_lookups_total[5m])), 1)
```

If the ratio climbs while AS 429/5xx rise, retry amplification may be occurring. Inspect attempts/lookup, cache misses, and AS quotas before increasing retry counts.

Do not count cache hits toward AS HTTP attempts. If single-flight coalesces multiple lookups into one call, logical lookup counts can exceed actual attempts; dashboards should explain this clearly.

## 43. Logs: record categories, not credentials

A safer structured log event:

```json
{
  "event": "oauth_introspection_failed",
  "service": "orders-resource-server",
  "issuer_group": "regional-a",
  "caller_registration": "orders-rs-prod",
  "outcome": "as_timeout",
  "upstream_status": null,
  "attempt": 1,
  "duration_ms": 180,
  "cache_layer": "miss",
  "trace_id": "restricted-correlation-id",
  "deployment_version": "2026.12.05.2"
}
```

Do not log `Authorization` headers, raw tokens, token hashes, Basic secrets, form bodies, or full AS responses. Exception messages may contain URIs/bodies/user input; log only sanitized diagnostic codes and exception categories.

If investigating a specific token is necessary, use a permissioned, retention-limited, access-logged audit workflow; never use metric labels or debug logs as a token registry.

## 44. Tracing: separating introspector duration from AS HTTP duration

Illustrative span tree:

```text
HTTP GET /api/orders/{id}             SERVER
  bearer.resolve                      INTERNAL
  oauth.introspection                 INTERNAL
    cache.lookup                      INTERNAL
    HTTP POST /oauth/introspect       CLIENT
  authorization.scope                 INTERNAL
  authorization.tenant_acl            INTERNAL
  db.orders.select                    CLIENT/DB
```

An outer span around the introspector can include both cache and AS calls. The HTTP client span measures the remote call separately. Do not call the outer duration "AS latency".

Never attach tokens, subjects, emails, unbounded tenant IDs, request bodies, or Basic headers to span attributes. Sampled traces do not replace metrics for exact attempt rates.

## 45. Alert by failure category, not by one combined counter

| Alert | Meaning | Action |
| --- | --- | --- |
| AS caller 401/403 spike | RS credential/registration failure | Check secret rotation, caller permissions |
| AS 429 rise | Quota/rate limit | Reduce retries, inspect cache misses/capacity |
| AS 5xx/timeouts rise | Dependency outage/degradation | AS incident, bulkheads, fail closed |
| Protocol failures | AS contract/parser mismatch | Check versions/schemas/deployments |
| Inactive ratio spike | Token/client/issuer behavior changed | Investigate traffic, do not assume AS outage |
| Retry amplification | RS increases load during dependency failures | Lower retry budgets, backoff |
| Cache stale rejections | Cache age/policy issue | Check TTL, `exp`, invalidation |
| Unauthorized success | Security boundary may be broken | Critical incident/containment |

Alerts need minimum samples, durations, owners, runbooks, and dashboards. A single inactive token is normal; AS caller 401s can be critical as soon as a significant spike occurs.

## 46. SLOs and error budgets must not hide token outcomes

Maintain at least three separate SLOs:

- **AS dependency SLO:** share of HTTP introspection attempts returning valid responses within latency targets.
- **RS authentication SLO:** share of logical auth attempts properly classified within the latency budget.
- **Protected API SLO:** share of valid requests receiving correct outcomes within the latency budget.

Security invariants sit outside "meeting SLOs": unauthorized successes must be zero; expired/revoked cache acceptances must be zero per policy.

Inactive tokens are not AS availability errors. Yet if a client-visible API rejects an active token because the RS could not reach the AS, that is still user-visible availability impact. Report both dependency SLOs and API SLOs to avoid hiding impact.

## 47. Response contract for dependency failures

A stable response body can be:

```json
{
  "error": "authentication_service_unavailable",
  "message": "Authentication could not be completed. Retry later.",
  "request_id": "server-generated-correlation-id"
}
```

Choose HTTP 502/503/504 per API contract:
- 502 can represent upstream response/protocol failures.
- 503 can represent service dependency/capacity unavailability.
- 504 can represent timeouts waiting on upstream.
- 500 is for unexpected internal errors.

This is an API design choice; RFC 7662 does not prescribe which public status the RS must return when the AS fails. Never forward AS bodies, AS headers, or caller challenges.

## 48. Gateways must not rewrite dependency errors into `invalid_token`

Verify:
- Gateways do not turn all 5xx into 401.
- Gateways do not independently retry POST introspection outside RS retry budgets.
- Gateways do not forward AS Basic challenges to clients.
- Gateways do not cache 401/503 auth responses under keys lacking identity context.
- Gateways do not strip `WWW-Authenticate` on legitimate token failures.
- Gateways do not send Bearer tokens to upstream hosts outside the allowlist.
- API 503/504 responses preserve correlation IDs.
- Retrying non-idempotent business operations has an idempotency policy.

Proper RS mapping can still have its semantics broken by a gateway; end-to-end tests are required.
## 49. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): request/response, active state, protected-resource caller authentication.
- [RFC 7662 section 2.1 — Introspection Request](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.1): POST request and caller authentication.
- [RFC 7662 section 2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): active and metadata.
- [RFC 7662 section 4 — Implementation Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): caching/freshness tradeoff.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): `invalid_token`, `insufficient_scope`, and Bearer challenge.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revocation semantics.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth security recommendations.
- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector` and authentication.
- [Spring Security — Bearer Token Authentication](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): filter/provider and entry point behavior.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer and observations.
- [OpenTelemetry — HTTP Metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/): client/server duration metrics.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert rules and annotations.
- [Prometheus — Histograms](https://prometheus.io/docs/practices/histograms/): histogram buckets and quantiles.
- [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html): sanitized error handling.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): secrets/PII redaction.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and deny-by-default.
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/): overload control, load shedding and retries.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): error budgets and actionable alerts.

> **Takeaway:** **An unresponsive AS does not mean the token is invalid, and it absolutely never means the token is active.** `active:false` is a valid token result; AS caller 401/403, 429, 5xx, timeouts, TLS, and malformed responses are dependency/config/protocol failures needing separate classification. Never swallow exceptions, never map every error to 401/403, never fabricate default principals, never retry infinitely, and never use stale caches to mask outages. Return `401 invalid_token` only when the token is verified unusable; return `403 insufficient_scope` only when authenticated yet lacking permissions; AS errors must follow a dependency error contract such as 502/503/504. **Without verified fresh state, fail closed, execute zero protected side effects, and provide metrics/logs/traces safe enough for operators to restore the AS.**
