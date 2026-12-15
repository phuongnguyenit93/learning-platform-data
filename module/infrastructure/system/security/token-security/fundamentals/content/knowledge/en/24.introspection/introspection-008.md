# Timeout and Fallback in OAuth 2.0 Token Introspection

A payment API receives `Authorization: Bearer <access-token>` from a client. The API uses **OAuth 2.0 Token Introspection (RFC 7662)** to ask the authorization server (AS) whether the access token is still valid, which audience it was issued for, and what scopes it holds. Normally, the answer arrives quickly. Yet if the network path to the AS stalls, a TLS handshake hangs, or the introspection service is overloaded, how must the resource server (RS) decide while a user waits to create a payment?

Two convenient-sounding yet dangerous reactions:

- "When the AS times out, let it through to avoid disruption": expired or revoked tokens may continue to be accepted.
- "AS timeout means the token is wrong": the RS equates **unverifiable** with **known invalid**, triggering unnecessary client refreshes/logins and masking infrastructure incidents.

**Timeout and fallback** is the discipline of bounding the time spent on introspection and choosing behavior when no trustworthy verdict arrives. Fallback does not mean skipping checks; it must be a **pre-designed, bounded, and approved alternative verification method** or **safe functional degradation**.

This lesson belongs to the **Introspection** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Related topics include AS–RS–client trust boundaries, JWT/opaque tokens, access and refresh tokens, OAuth 2.0/OIDC, issuer, audience, scope, issuance, validation, storage, revocation, and defending against token theft/replay.

> **Principle:** when introspection **fails to return a trustworthy result**, the RS does not know whether the token is active or inactive. The default for endpoints requiring authorization is **fail closed** — do not execute the privileged action. Fall back only when alternative evidence **fully satisfies policy**, and never turn a timeout into `active=true`.

## 1. Review: What Is Token Introspection's Job?

Under **RFC 7662**, an AS-authorized party can query the introspection endpoint about a token's current state and metadata. In the typical model:

1. The OAuth client receives an access token from a valid grant.
2. The client presents the access token to the RS.
3. The RS authenticates to the introspection endpoint over HTTPS, sending the token to check.
4. The AS returns JSON with required `active` plus optional metadata.
5. The RS further verifies audience, scope, token type, sender binding, and resource authorization.

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant RS as payments-api
    participant AS as Authorization Server
    participant P as Resource Policy

    C->>RS: POST /payments + Bearer T
    RS->>AS: POST /introspect token=T, RS authenticated
    AS-->>RS: 200 active=true, aud=payments-api, scope=payments:create
    RS->>P: Check token context and permission on payment
    P-->>RS: Allow or deny
    RS-->>C: API result
```

### 1.1. Request Example

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <authenticated-resource-server-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

This is an illustrative request. In real requests, `token` must be form-encoded; `token_type_hint` is an optional hint and does not prove the token's type. RS–AS authentication credentials must also match registration, e.g., client secret, `private_key_jwt`, or mTLS depending on the AS. Never pass raw tokens in URLs/queries or logs.

Active token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "client_id": "checkout-web",
  "aud": "payments-api",
  "scope": "payments:create",
  "token_type": "Bearer",
  "exp": 1893456600,
  "iat": 1893456000
}
```

Inactive token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"active":false}
```

**Both can carry HTTP 200.** Never write `if (httpStatus == 200) allow()`. The `active` field in a trusted response indicates AS token state; the RS must still check **all policy-required attributes**.

### 1.2. `active=true` Differs from "Allowed"

An active token can still be rejected by the RS because of:

| Check | Question | Failure Example |
| --- | --- | --- |
| `iss` | Which AS minted the token? | Unfamiliar issuer |
| `aud` | Which RS is the token for? | `aud=orders-api` sent to `payments-api` |
| `scope` | Does it grant permission for this action? | Missing `payments:create` |
| `exp`/`nbf` | Is the token within valid time bounds? | Already expired |
| Token type/profile | Is this an access token accepted by RS? | Using OIDC ID token or refresh token as bearer API token |
| Sender binding | Does sender hold the bound key/cert? | Invalid DPoP proof or mTLS certificate |
| Resource authorization | Does subject/tenant own the object? | Order belongs to someone else |

Fields outside `active` may be **omitted by the AS** per RFC 7662. If policy mandates audience yet the response omits `aud`, the RS must have an **equivalent AS-guaranteed binding for that exact RS identity** or **fail closed**, never assuming the token works for every API.

## 2. Three Outcomes to Distinguish, Not a Single Boolean

```text
IntrospectionOutcome =
    ACTIVE(verifiedMetadata)
  | INACTIVE
  | UNAVAILABLE(reason)
```

| Outcome | Evidence | Security Decision |
| --- | --- | --- |
| **ACTIVE** | AS returned `active=true` over trusted channel, metadata verified | May proceed to scope/authorization; not an automatic allow |
| **INACTIVE** | AS reliably returned `active=false` | Reject token |
| **UNAVAILABLE** | Timeout, AS error, connection/TLS/JSON anomaly, RS lacks introspect permission | No conclusion; fail closed or fallback per pre-designed policy |

Never convert `UNAVAILABLE` into `INACTIVE` in caches, nor treat an HTTP connection success with broken JSON as `ACTIVE`.

### 2.1. Why Doesn't `active=false` State the Exact Cause?

Per RFC 7662, the AS can return `active=false` for tokens that do not exist, have expired, were revoked, are outside the caller's query permission, or are withheld by policy. The RS need not—and may not be allowed to—know the exact reason.

**Never return messages like "user X's token was revoked at Y" solely from `active=false`**; avoid creating an oracle leaking token status. Internal audits may record deeper details per access controls.

### 2.2. A Timeout Does Not Prove Token Revocation

```text
10:00  User revokes payment permission
10:01  payments-api calls introspection with Token T
10:01  AS does not respond

Cannot determine with certainty:
    T is still active
    or T became inactive

Known only:
    Insufficient verification evidence at decision time
```

The standard action for a payment operation is **do not create the payment**. A cache entry still fresh under security policy can serve as prior verified evidence, provided the post-revocation stale window is understood.

## 3. Timeouts Exist at Multiple Layers

```text
HTTP client
  |
  +-- Waiting on connection pool
  +-- DNS lookup
  +-- TCP connect
  +-- TLS handshake
  +-- Write request
  +-- Wait for response headers
  +-- Read response body / parse JSON
  |
  +-- Per-attempt deadline
  +-- Overall introspection budget
  +-- Caller/API request deadline
```

| Timeout Type | What Is Waiting | If Unbounded |
| --- | --- | --- |
| Pool acquisition | Available HTTP connection | Requests/workers pile up in queues |
| DNS | Resolving AS endpoint address | Slow lookups, failures, or lost routes |
| Connect | TCP connection | Dead AS node hangs caller |
| TLS handshake | TLS negotiation and peer verification | Stalls before request is even sent |
| Write | Sending form body/token | Blocked I/O |
| Read | AS processing and sending response | Slow grant DB, response never arrives |
| Per-attempt | One HTTP call | Library extends beyond SLO |
| **Overall budget** | All attempts and backoff | Retries exceed API deadline |

**Trust failures are not ordinary timeouts.** Invalid TLS certificates, hostname mismatches, or redirects to unknown hosts must be treated as **channel security incidents**, never "fixed" by disabling TLS validation or falling back to HTTP.

### 3.1. Choosing Budgets Aligned with API SLOs

Illustrative example for an API with a **500 ms** response deadline:

```text
Total API deadline:             500 ms
Introspection overall budget:   250 ms
  Pool wait:                     20 ms
  Connect / TLS:                 80 ms
  Response / parse:             150 ms
Business + response reserve:    250 ms
```

These **are not RFC-prescribed numbers**. Configurations vary by network conditions, p95/p99 introspection latency, TLS connection reuse, and AS replica count. However, a **2-second connect timeout** will never meet a 500 ms API SLO.

### 3.2. Per-Attempt Timeout Differs from Overall Deadline

Suppose the budget is 250 ms and attempt one takes 220 ms. Another retry taking 150 ms exceeds the budget. Rule:

```text
remainingBudget = min(
    requestDeadline - now,
    configuredIntrospectionBudget - elapsed
)

if remainingBudget <= minimumUsefulAttemptBudget:
    return UNAVAILABLE
```

Retry only while **budget remains** and the error appears transient. Never set `maxRetries=3` with each retry resetting a fresh 250 ms timer, turning one verification into a 1-second stall.

### 3.3. Canceling I/O When Requests Expire

When the client cancels or the deadline passes:

- Do not initiate new introspection attempts or retries.
- Cancel in-flight HTTP calls; release connections and concurrency slots.
- Late responses must never authorize an already-ended request.
- Never push work into a silent background queue to "authorize later."
- Emit per-stage timeout metrics **without logging bearer tokens**.

Calling `Future.get(timeout)` without canceling the underlying HTTP task can leak sockets and threads long after the API already returned `503`.

## 4. Fail Closed and Appropriate HTTP Responses

**Fail closed** means **not executing a privileged action without sufficient evidence**. It **does not mean always returning `401 invalid_token`** for every AS problem.

| Scenario | Typical API Response Code | Explanation |
| --- | --- | --- |
| Missing required bearer token | `401 Unauthorized` with Bearer challenge | No credential provided |
| Introspection returns `active=false` | `401`, `invalid_token` per RFC 6750 | Token rejected |
| Active token with wrong audience/type | `401`/`invalid_token` as appropriate | Token invalid at this RS |
| Active token at right RS lacking scope | `403`/`insufficient_scope` | Valid token with insufficient permissions |
| Active token, valid scope, wrong owner/tenant | `403` or `404` per policy | Business authorization denied |
| **AS timeout/5xx, no fresh evidence** | **`503 Service Unavailable`** or dependency error | Cannot verify now; do not execute |
| RS credential to call AS is wrong | `503`/internal dependency error to API caller | Alert ops; do not claim user token is invalid |

Illustrative response:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 3

{
  "type": "https://api.example.test/problems/auth-dependency-unavailable",
  "title": "Authorization verification temporarily unavailable",
  "status": 503,
  "requestId": "req-a91f"
}
```

`Retry-After: 3` is an example policy value only. Never leak AS internals, raw tokens, user grants/consents, or secrets in the body.

### 4.1. Why Avoid Returning `invalid_token` When Unknown?

Clients may interpret `401`/`invalid_token` as a cue to refresh, re-authenticate, or wipe sessions. During an AS outage, the resulting refresh/login wave compounds the failure. **`503`** accurately signals a temporary dependency interruption so clients back off instead of concluding their tokens were revoked.

### 4.2. Ensure Zero Side Effects

On an endpoint like `POST /payments`, authentication and authorization must run **before creating the payment**. If the request receives `503`, no new payment record may exist from code executing ahead of the authorization filter. Systems also need **idempotency keys** and clear transaction states so clients can retry safely after transient network failures.

### 4.3. Dangerous Fail-Open Example

```java
// WRONG: timeouts cause every bearer token to be accepted.
try {
    return introspection.isActive(token);
} catch (Exception ex) {
    return true;
}
```

Expired, forged, wrong-audience, or revoked tokens all get accepted simply because the AS failed to answer. **This is an authorization bypass**, not resilience.

## 5. From HTTP/Transport to Outcome

| AS/Transport Outcome | Meaning | Retry? |
| --- | --- | --- |
| HTTPS 200, JSON `{"active":true,...}` | Valid introspection response; check metadata | No |
| HTTPS 200, JSON `{"active":false}` | Token inactive/undisclosed | **No** |
| HTTPS 200, JSON missing `active` | Malformed response or contract violation | Do not treat as active |
| HTTPS 200, `"active":"true"` | Invalid non-boolean type | Do not coerce truthy |
| HTTP `401`/`403` from introspection endpoint | RS client authentication/authorization issue | Do not retry endlessly with same bad credentials |
| HTTP `400`/`invalid_request` | Bad form body/method/contract | Fix configuration, do not retry verbatim |
| HTTP `429`/`Retry-After` | AS rate limiting | Very limited retry if budget and policy permit |
| HTTP `500`/`502`/`503`/`504` | Temporary AS/gateway error | Short bounded retry, circuit-protected |
| DNS/TCP/connect/read timeout | No reliable conclusion | Bounded retry or unavailable |
| Invalid TLS cert/hostname | Untrusted peer | Never downgrade to HTTP/disable TLS |
| Oversized or malformed JSON | Cannot parse per contract | Fail closed, alert |
| Caller/API deadline expired | Request ended | Cancel HTTP, do not retry |

**Never equate HTTP 401 at the introspection endpoint with an HTTP 401 sent by the RS to an OAuth client.** One indicates the RS failed to authenticate to the AS; the other indicates the client's access token was rejected at the RS.

## 6. Fallback: Classifying by Source of Evidence

| Option | Usability Level | Mandatory Constraints |
| --- | --- | --- |
| **Fail closed, no fallback** | Default for protected endpoints, especially high-risk | Do not execute, return dependency error |
| **Fresh introspection cache** | When policy accepts revocation lag within TTL | Verified entries, exact issuer/RS/token, TTL never past `exp` |
| **Backup introspection node** | Within same AS/trust domain with adequate grant sync | HTTPS/auth, pinned endpoint, bounded replication/revocation lag |
| **Local JWT verification** | Only when RS was designed from the start to trust a **JWT access token profile** | Verify crypto/`iss`/`aud`/`typ`/`exp`/scope/binding; accept revocation gap |
| **Degrade non-privileged features** | When independent public data exists | Never return private data, zero side effects |
| **Bounded stale-grace** | Risk-approved exception for low-sensitivity features | Hard short TTL, barred for high-risk, never past `exp`, audited |
| **Allow-all/accept token string** | **Unacceptable** | Authentication bypass |

### 6.1. Implementable Decision Order

```text
Is endpoint truly public? -> Can serve public independently
If token required:
    Fresh cache entry from prior trusted check?
        -> still verify audience/scope/binding/business policy
    Designed local JWT access-token validator matching profile?
        -> verify fully; use only if revocation policy permits
    Token requires introspection?
        -> call AS within deadline, circuit + concurrency limits
    AS returns active=true?
        -> verify metadata, then check business authorization
    AS returns active=false?
        -> reject token
    AS unavailable?
        -> fail closed / 503 / degrade to public
        -> stale-grace only under explicit policy exception
```

**Not every RS has an offline JWT path**, especially when only opaque tokens are used or endpoints demand near-real-time revocation. Never "fall back to decoding JWT" simply because a token string contains dots.

### 6.2. When Might Stale-Grace Be Considered?

For example, an organization accepts brief potential use of revoked permissions on a low-sensitivity read endpoint, but only when:

1. A prior **`active=true` response was verified with complete metadata**.
2. The token has **not passed `exp`**, and matches issuer, audience, scope, and sender constraints.
3. The grace window is **measured and strictly bounded**, never extending across repeated outages.
4. The exception has **risk owner approval**, metrics, audits, an emergency kill switch, and an allowlisted endpoint list.
5. Excluded are payments, admin actions, permission changes, sensitive exports, and high-impact business operations.

**Never enable stale-grace by default.** A positive cache **whose TTL has expired** is no longer fresh enough under policy; availability pressure alone does not make it "fresh." Prefer HA introspection and caching within valid TTLs.

## 7. Introspection Caching: Performance vs. Revocation Freshness

### 7.1. Positive Cache

```text
t=00:00  RS introspects Token T: active=true, exp=00:10
t=00:01  User revokes T at AS
t=00:02  RS uses cached T within 120s TTL
```

The RS may **not yet know** the token was revoked. Positive caching reduces latency while creating a staleness window; that trade-off must be documented and tested. For high-risk APIs, the AS/RS may mandate **per-request online checks** or sufficiently reliable revocation events instead of long caches.

### 7.2. TTL Capped by Expiry and Policy

```text
positiveCacheTtl = min(
    policyMaxTtl,
    max(0, tokenExp - now - clockSkewMargin),
    additionalGrantFreshnessLimitIfDefined
)

if no trustworthy token expiry / no bounded contract:
    avoid positive caching (or ultra-short TTL per policy)
```

Never cache `active=true` past `exp` or known grant expirations. `expires_in` from a **device code** or **refresh token** is not the lifetime for sizing access token caches.

RFC 7662 notes that introspection info is sensitive, commonly returning `Cache-Control: no-store` for HTTP. Even if an **application-level security cache** is designed, it still requires its own policy, bounded TTL, and storage protection; never treat HTTP cache headers as permission to cache anywhere.

### 7.3. Negative Cache

Short caching of `active=false` can curb junk-token floods, yet:

- **Never cache timeouts/5xx/malformed responses as `active=false`**.
- Cap capacity so attackers cannot allocate a cache entry per random token string.
- Never let the cache expose token enumeration or user identifiers.
- Watch AS replication state: temporary false-negatives when tokens are newly issued or changing state.
- Bound TTL and do not treat inactive verdicts as immutable unless contracted.

### 7.4. Cache Keys Must Include Trust Context

**Wrong:**

```text
cache[rawToken] = {active:true, scope:"admin:write"}
```

If an RS serves multiple issuers, tenants, or resources, keying solely by token string causes **cross-issuer/RS pollution**. A better logical key:

```text
cacheKey = HMAC(cacheKeySecret,
  encodeUnambiguously(
    expectedIssuerId,
    resourceServerIdentity,
    introspectionConfigVersion,
    tokenTypeProfile,
    rawTokenBytes
  )
)
```

An HMAC keyed fingerprint avoids exposing raw tokens as cache keys or uncontrolled correlatable log identifiers. Protect the key and cached metadata. Cache entries need access controls, TTLs, eviction, and no bearer credential leakage via telemetry.

If introspection output depends on RS/caller identity or the AS restricts metadata by caller permission, **the cache must partition by that caller/RS**. For DPoP/mTLS, **sender proofs must be verified on every request**, never reusing old proof results for new access.

### 7.5. Caching Metadata Is Not Caching All-Object Permissions

`active=true, aud=payments-api, scope=payments:create` **does not** permit creating every payment:

- Which user/tenant owns the order?
- Does the amount exceed limits?
- Is the order already paid or canceled?
- Does the payment intent have a valid idempotency key?
- Was the user locked or their role recently removed?

**Never cache a generic `ALLOW` verdict per token across all endpoints and objects.** Token metadata and business authorization are separate layers.

## 8. Retries, Circuit Breakers, Bulkheads, and Single-Flight

### 8.1. Bounded Retries

Consider retrying only potentially transient errors like timeouts, `502`/`503`, or `429` (when budget and policy permit). Never retry:

- `active=false`.
- Introspection `401`/`403` with the same invalid RS credentials.
- `invalid_request` from malformed form/contract.
- TLS hostname/certificate verification failures.
- Canceled caller or expired overall deadline.

Illustrative example:

```text
Introspection overall budget: 250ms
Max attempts: 2
Attempt 1: <=150ms
If transient response and budget remains:
    small jitter + attempt 2 <= remaining budget
Otherwise:
    UNAVAILABLE
```

**RFC 7662 mandates no specific retry/timeout numbers.** Systems with tight SLOs may allow **zero retries on the critical path**, relying instead on fresh caches and HA ASs.

### 8.2. Circuit Breaker

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Timeouts/5xx exceed threshold
    Open --> HalfOpen: Cooldown elapsed
    HalfOpen --> Closed: Probe succeeds
    HalfOpen --> Open: Probe fails
```

When **Open**, the RS fails fast with dependency unavailable instead of slamming thousands of requests into a struggling AS. Half-open caps probe counts; avoid thundering herds when multiple RS replicas recover together.

**Never open a circuit because `active=false` spikes**: an attacker sending garbage tokens makes the AS return inactive properly, not fail. Circuits track genuine dependency failures, not token validation rejections.

### 8.3. Bulkhead / Concurrency Limit

Cap in-flight introspection requests, connection-pool wait times, and queue depth. When full, do not queue endlessly. **UNAVAILABLE/fail closed** prevents the RS from crashing via thread/socket exhaustion during AS slowdowns.

### 8.4. Single-Flight

If 100 concurrent requests present Token T on a cache miss, coalesce them into **one in-flight introspection call** per token/trust context, with remaining requests waiting within budget. Ensure:

- Key by issuer, RS identity, and profile—not just raw token.
- Bound waiters and timeouts; never retain shared results indefinitely.
- Never let one canceled waiter abort the shared call while valid waiters remain.
- For each request, **still enforce owner/tenant/business authorization individually**.

## 9. Java Pseudocode: Three Outcomes at the RS

The classes below are **illustrative abstractions**, not built-in Spring Security APIs. The goal is avoiding a `boolean isValid()` method that obscures the difference between inactive and unavailable.

```java
sealed interface IntrospectionOutcome {
    record Active(VerifiedTokenMetadata token)
        implements IntrospectionOutcome {}
    record Inactive() implements IntrospectionOutcome {}
    record Unavailable(String safeReason)
        implements IntrospectionOutcome {}
}

IntrospectionOutcome evaluateToken(
    String rawToken,
    TrustedResourceContext context,
    Deadline requestDeadline
) {
    TrustedIntrospectionConfig cfg = registry.requireFor(
        context.expectedIssuer(), context.resourceServerId()
    );

    // Cache must be populated only from verified AS responses.
    Optional<VerifiedTokenMetadata> cached =
        cache.getFreshPositive(cfg.id(), context, rawToken);
    if (cached.isPresent()) {
        return new IntrospectionOutcome.Active(cached.get());
    }
    if (cache.hasFreshNegative(cfg.id(), context, rawToken)) {
        return new IntrospectionOutcome.Inactive();
    }

    Duration budget = requestDeadline.remaining()
        .min(cfg.maxIntrospectionBudget());
    if (budget.compareTo(cfg.minimumUsefulBudget()) < 0) {
        return new IntrospectionOutcome.Unavailable("deadline");
    }
    if (!circuitBreaker.allowCall(cfg.id())
            || !bulkhead.tryAcquire(cfg.id())) {
        return new IntrospectionOutcome.Unavailable("dependency_busy");
    }

    try {
        // POST to fixed HTTPS endpoint, RS client auth,
        // overall timeout, body-size limit, no raw token logging.
        IntrospectionResponse response = introspectionClient.call(
            cfg, rawToken, budget
        );
        if (response.explicitlyInactive()) {
            circuitBreaker.recordSuccess(cfg.id());
            cache.putShortNegativeIfAllowed(cfg, context, rawToken);
            return new IntrospectionOutcome.Inactive();
        }

        VerifiedTokenMetadata verified = tokenPolicy.verifyMetadata(
            cfg, context, response
        );
        circuitBreaker.recordSuccess(cfg.id());
        cache.putPositiveWithinExpiry(cfg, context, rawToken, verified);
        return new IntrospectionOutcome.Active(verified);
    } catch (IntrospectionTimeout | TemporaryDependencyFailure ex) {
        circuitBreaker.recordFailure(cfg.id());
        return new IntrospectionOutcome.Unavailable("dependency_timeout");
    } catch (MalformedResponse | UntrustedTlsPeer ex) {
        alerts.raise(cfg.id(), ex.getClass().getSimpleName());
        return new IntrospectionOutcome.Unavailable("untrusted_response");
    } finally {
        bulkhead.release(cfg.id());
    }
}
```

**This code is intentionally pseudocode**, omitting full HTTP client mechanics, negative-cache invalidation, client authentication, retries, single-flight, locks/atomics, and metrics. In production, distinguish **invalid metadata due to bad token** from **malformed responses/trust failures**, never letting a generic exception treat the token as active.

### 9.1. Resource Server Using the Outcome to Decide

```java
ApiResponse createPayment(
    String rawToken,
    PaymentRequest payment,
    TrustedResourceContext context,
    Deadline deadline
) {
    IntrospectionOutcome result =
        evaluator.evaluateToken(rawToken, context, deadline);

    if (result instanceof IntrospectionOutcome.Inactive) {
        return unauthorizedBearer("invalid_token");
    }
    if (result instanceof IntrospectionOutcome.Unavailable) {
        // Zero side effects when verification cannot complete.
        return serviceUnavailable("Authorization temporarily unavailable");
    }

    VerifiedTokenMetadata token =
        ((IntrospectionOutcome.Active) result).token();

    if (!token.audiences().contains("payments-api")) {
        return unauthorizedBearer("invalid_token");
    }
    if (!token.scopes().contains("payments:create")) {
        return forbiddenBearer("insufficient_scope");
    }
    senderProofVerifier.requireValidForRequest(token);
    if (!paymentPolicy.canCreate(
            token.subject(), token.tenant(), payment)) {
        return forbidden("payment_not_authorized");
    }

    return paymentService.createIdempotently(payment, token.subject());
}
```

In real designs, authorization middleware/filters check tokens/proofs **before business handlers run**, ensuring no alternate code path bypasses checks. `senderProofVerifier` needs the HTTP method, URI, DPoP proof, or connection certificate, never relying solely on cached metadata.

## 10. Java Pseudocode: HTTP Client with Overall Deadline

```java
IntrospectionResponse introspectWithBudget(
    String rawToken,
    TrustedIntrospectionConfig cfg,
    Deadline overallDeadline
) {
    RetryBudget retry = RetryBudget.atMost(2);

    while (retry.hasAttempt()) {
        Duration remaining = overallDeadline.remaining();
        if (remaining.isZero() || remaining.isNegative()) {
            throw new IntrospectionTimeout();
        }

        try {
            HttpResponse http = secureHttp.postForm(
                cfg.fixedHttpsEndpoint(),
                formFields("token", rawToken, "token_type_hint", "access_token"),
                cfg.resourceServerClientAuthentication(),
                cfg.trustedTlsConfiguration(),
                cfg.connectTimeout().min(remaining),
                cfg.readTimeout().min(remaining),
                remaining
            );
            if (http.status() == 200) {
                return parser.parseStrictly(
                    http.body(), cfg.maxResponseBytes()
                );
            }
            if (http.status() == 401 || http.status() == 403) {
                throw new IntrospectionClientAuthFailure();
            }
            if (http.status() == 400) {
                throw new IntrospectionRequestContractFailure();
            }
            if (http.status() == 429 || http.status() >= 500) {
                if (!retry.canWaitAndRetry(
                        overallDeadline, http.retryAfter())) {
                    throw new TemporaryDependencyFailure();
                }
                retry.waitWithJitterWithinDeadline(http.retryAfter());
                continue;
            }
            throw new UnexpectedIntrospectionStatus(http.status());
        } catch (ConnectTimeout | ReadTimeout timeout) {
            if (!retry.canWaitAndRetry(overallDeadline, null)) {
                throw new IntrospectionTimeout();
            }
            retry.waitWithJitterWithinDeadline(null);
        }
    }
    throw new TemporaryDependencyFailure();
}
```

**What this pseudocode does not automatically guarantee:**

1. The HTTPS endpoint **must be fixed from a trusted AS/issuer**, never taken from an unverified JWT `iss` or user query (SSRF, token exfiltration).
2. The RS must authenticate per AS contract; never forward credentials to another host on HTTP 302.
3. TLS certificate, hostname, and trust chain must be verified; **never downgrade to HTTP** on TLS errors.
4. The overall deadline spans pool acquisition, connect, TLS, read, retries, and jitter; never reset it from scratch on each retry.
5. The HTTP client must cancel I/O when the caller cancels, avoiding orphaned background requests.
6. The parser enforces content/JSON size limits and boolean `active`, never coercing strings to truthy.
7. `Retry-After`, if honored, applies only per policy and never past the deadline.
8. Never retry client auth errors (`401`/`403`), bad requests (`400`), or `active=false` responses as network errors.
9. Never log `Authorization` headers, raw bearer tokens, form bodies, or sensitive responses.

## 11. JWT Access Tokens: Is Local Verification Fallback Truly Safe?

A **JWT access token** can be verified offline by the RS if AS and RS designed that trust model beforehand. It is a **verifier distinct from introspection**, not an emergency privilege invented during an AS timeout.

### 11.1. Mandatory Conditions

The RS must know in advance:

- **Trusted issuer:** `iss` must exactly match a trusted configured issuer.
- **Trusted signing keys:** JWKS/keys originate from verified issuer registration, not arbitrary URLs in the token.
- **Allowed algorithms:** JOSE `alg` is allowlisted and signature valid, preventing algorithm confusion.
- **Token type/profile:** JWT is an access token matching an accepted RS profile (e.g., RFC 9068), not an OIDC ID token, client assertion, or DPoP proof.
- **Audience and scope:** `aud` contains the RS's logical resource and `scope` permits the specific action.
- **Lifetime:** `exp` has not passed; `nbf`/`iat`/clock skew enforced per policy.
- **Sender constraint:** `cnf`, DPoP, or mTLS enforced if the token is sender-bound.
- **Revocation policy:** business tolerates offline JWT revocation lag or supplements with state checks.

**Not every JWT uses `typ=at+jwt`** if an organization supports legacy profiles; in that case, maintain **explicit validators and policies per profile** rather than disabling type checking to "support JWT."

### 11.2. Selection Flowchart

```mermaid
flowchart TD
    A["RS receives bearer token"] --> B{"JWT access token profile configured?"}
    B -->|No| C["Use introspection / suitable fresh cache"]
    B -->|Yes| D{"Token matches valid profile/issuer/alg/key?"}
    D -->|No| REJECT["Reject token"]
    D -->|Yes| E{"Signature + aud + exp + scope + binding valid?"}
    E -->|No| REJECT
    E -->|Yes| F{"Endpoint requires online revocation check?"}
    F -->|Yes| C
    F -->|No| G["Proceed to business authorization"]
    C --> H{"AS/cached proof yields trusted verdict?"}
    H -->|Yes| I["Check metadata and resource authorization"]
    H -->|No| UNAVAIL["Fail closed / 503"]
```

### 11.3. What Must Never Be Done

```java
// WRONG: seeing 3 segments is treated as a valid JWT.
if (introspectionTimeout) {
    return rawToken.split("\\.").length == 3;
}
```

**Base64URL decoding checks no signature.** A forged JWT can carry `{"scope":"admin:*","aud":"payments-api"}` in its payload; anyone can craft that string if a validator merely parses JSON.

Another bug:

```java
// WRONG: trusting attacker-supplied jku to select key.
URL keyUrl = jwt.header().getJku();
PublicKey key = downloadFromArbitraryUrl(keyUrl);
return verifySignature(jwt, key);
```

This causes SSRF or lets an attacker supply their own public key to sign forged tokens. **Key resolvers** must restrict issuers/JWKS and `kid` to registered/trusted key sets; `kid` is only a lookup hint.

### 11.4. Offline Verification Java Pseudocode

```java
VerifiedAccessToken verifyConfiguredJwtAccessToken(
    String rawToken,
    TrustedJwtAccessTokenProfile profile
) {
    SignedJwt jwt = strictJoseParser.requireSignedJwt(rawToken);

    josePolicy.requireAllowedAlgorithm(
        jwt.header(), profile.allowedAlgorithms()
    );
    josePolicy.requireAcceptedTokenType(
        jwt.header(), profile.accessTokenTypes()
    );
    PublicKey key = keyRegistry.forTrustedIssuerAndKid(
        profile.issuer(), jwt.header().keyId()
    );
    signatureVerifier.requireValid(jwt, key);

    VerifiedClaims claims = accessClaimsValidator.requireValid(
        jwt.claims(),
        profile.issuer(),
        profile.resourceServerAudience(),
        clock.instant()
    );
    return new VerifiedAccessToken(claims);
}
```

This is **pseudocode**, omitting full skew, `cnf`, and profile-specific claim validation. If sender-bound, the RS must verify DPoP/mTLS request proofs separately. Crucially, `verifyConfiguredJwtAccessToken` confirms only **validity within what can be verified offline**, not that **the AS has not revoked the grant**.

### 11.5. Revocation Gap of Offline JWTs

```text
09:00  AS issues JWT T, exp=09:15
09:05  Admin revokes grant
09:06  Introspection endpoint times out
09:07  RS verifies only JWT signature/exp
```

If the RS allows offline JWTs without denylists/online revocation, T **may continue working until `exp`**. If the payment API's policy demands near-instant revocation, valid signature/expiry **are still insufficient**, and the RS must **fail closed** when online state is unreachable.

Never call this "fallback confirmed `active=true`": it is **a different level of evidence** requiring its own risk acceptance.

## 12. Opaque Tokens: No Way to Self-Decode Out of a Timeout

An opaque token may be a random string understood only by the AS:

```text
access_token = "Yq5u-...opaque...F9"
```

The RS **cannot** learn subject, audience, scope, expiry, or revocation by:

- Parsing prefixes, regexes, or Base64.
- Measuring string length or entropy.
- Comparing against JWT formats.
- Trusting client-sent `X-User-ID` or `X-Scope` headers.
- Calling an introspection endpoint for an issuer guessed from the token text.

If the RS requires online introspection without a fresh cache/trusted backup, **timeouts must fail closed**.

### 12.1. Can an Internal Service Verify Opaque Tokens Against a DB Replica?

Possible if it is an **officially designed verifier** with equivalent state access and AS rules. Verify:

- Are token handles stored via HMAC/hash or secure references?
- Does the replica hold current status, scopes, issuer, client, resource binding, and expiry?
- Are revocations and consent changes replicated within SLA?
- Is caller/RS identity verified before returning metadata?
- Are DB snapshots/caches protected against cross-tenant reads?

**Never query an arbitrary table and infer active just because "a row exists."** The row might be a revoked grant, consumed token, refresh token rather than access token, or audit history.

### 12.2. Introspection Redundancy Within the Same AS

Illustrative diagram:

```text
payments-api
  |
  +-- Introspection AS region-A
  |
  +-- When region-A unavailable:
        Introspection AS region-B
        (fixed endpoint, same AS issuer, same policy,
         trusted RS client authentication, bounded revoke lag)
```

Failover reduces downtime only when:

1. Endpoint B is **preconfigured**, never suggested by raw tokens or HTTP redirects.
2. B belongs to an **AS-authorized trust domain** and properly authenticates the RS.
3. Same token/grant state or replication consistency is sufficiently fresh.
4. Total failover time **stays within deadline**.
5. The RS enforces circuit breakers/rate limits so shifting all load from A does not knock B down too.

**If B lags 30 seconds on revocation sync**, a recently revoked token can still evaluate active at B. This is a security SLA problem, not solved merely by observing `HTTP 200`.

### 12.3. Never Probe Multiple Issuers Until One Returns Active

An RS supporting AS-A and AS-B **must never send the raw bearer token to all introspection endpoints** just to find whichever returns `active=true`. Doing so leaks user/client tokens to unrelated providers.

Select the AS by **trusted route, tenant, client registration, or issuer binding**, never from an unverified decoded `iss` or caller-supplied query. If no trusted AS can be determined, **never introspect at an arbitrary host**.

## 13. Sender-Constrained Tokens Still Need Per-Request Proof

Introspection returning `active=true` does not make a token replay-proof. With plain bearer tokens, anyone holding the string can try presenting it to the matching audience while the token remains valid.

### 13.1. DPoP

**DPoP (RFC 9449)** binds access tokens to the sender's public key and requires a proof JWT matching method/URI, time, `jti`, `ath`, and nonce where applicable.

Even if introspection returns `cnf`/`jkt` confirmation data per profile, the RS must still:

1. Verify the DPoP proof signature with the caller's public key.
2. Check `htm` and `htu` match the current HTTP request.
3. Check `iat`, nonce, and `jti` anti-replay.
4. Check `ath`/token hash per profile when present.
5. Match thumbprint/binding against the token.

**Never cache "DPoP proof passed last time" and treat all subsequent requests as allowed.** Token metadata caching saves AS calls only; per-request proof is a separate pillar of the trust model.

### 13.2. mTLS-Bound Access Tokens

Under **RFC 8705**, tokens can be bound to certificates. The RS must verify connection/key possession at the TLS boundary and match the token's `cnf` against the verified certificate.

When a gateway terminates TLS, a client-supplied `X-Client-Cert` header from the Internet **is not evidence**. The gateway must verify the certificate and pass context over an authenticated internal channel, preventing direct backend calls with spoofed headers.

### 13.3. Timeouts Never Waive Sender Constraints

For example, if a token is freshly cached yet this request omits its DPoP proof: the RS still rejects. **An AS outage is no reason to skip DPoP/mTLS**, just as it is no reason to skip scope or tenant checks.

## 14. The Introspection Endpoint and OAuth Token Endpoint Are Separate Dependencies

An AS typically operates:

| Endpoint | Purpose | Must Not Infer |
| --- | --- | --- |
| `/authorize` | Login/consent, authorization responses | Does not prove `/introspect` is healthy |
| `/token` | Issue/refresh/exchange tokens | Does not mean introspection is available |
| `/introspect` | Token state and metadata for authorized callers | Does not issue new tokens |
| `/revoke` | Request credential/token/grant revocation per policy | Does not guarantee offline JWTs stop instantly |
| `/.well-known/...` | OP/AS metadata/discovery | Not an introspection status channel |

**Never use the refresh token grant to "check the current token."** Refresh token grants trigger a separate token-issuance transaction with different client bindings and privileges. When introspection times out, flooding `/token` with refreshes can overload it, and refresh token rotation/reuse detection can break token families on improper retries.

### 14.1. OAuth/OIDC and ID Tokens Do Not Replace Access Token Introspection

In OIDC:

- **ID tokens** prove an Authentication Event to the RP; `aud` is normally `client_id`.
- **Access tokens** target the RS/API with appropriate audience/scopes.
- **Refresh tokens** go to the AS `/token` endpoint to obtain new tokens under a grant.

**Never fall back from an opaque access token introspection timeout by verifying an ID token for the same user.** A valid ID token does not prove the client holds scope for `payments-api` or that the grant was not revoked. Likewise, an unexpired refresh token does not make an old access token active.

## 15. Token Lifecycle and State Changes During Outages

| Event | What Does AS Know? | What Does RS Know If Introspection Is Unavailable? |
| --- | --- | --- |
| Access token newly minted | Issuer/grant, audience, scope, expiry | Known only via suitable response/cache/JWT verification |
| Access token past `exp` | Expired by clock | If metadata fresh/JWT trusted, RS can self-reject |
| User revokes grant | Grant/token family invalid per policy | May be **unknown** with cache-only or offline JWTs |
| Refresh token rotated | Old token consumed; usable for replay detection | Does not indicate whether current access token is active or revoked |
| Consent withdrawn | AS stops new grants and applies revocation policy | Caches may be stale depending on propagation |
| Client disabled | AS stops new issuance / marks inactive per policy | Do not assume effect on issued tokens without contract |
| Sender key compromised | Sender credential at risk of misuse | Need sender proof, revocation/denylist/policy |

**There is no universal rule that "revoking a client secret instantly revokes all issued JWTs."** Disabling OAuth client authentication blocks minting new tokens, while existing JWT access tokens keep their `exp` and RS behavior.

### 15.1. Cache Freshness Is Part of Revocation Requirements

Suppose the business requirement is "after an admin revokes access, the RS must block within at most 5 seconds." Then:

- A 60-second positive cache TTL **cannot** meet a 5-second SLA without reliable invalidation.
- A 20-second secondary AS replication lag also breaks the SLA.
- A 15-minute offline JWT TTL without denylists/online checks cannot meet near-real-time revocation.
- You need push revocation events, online authorization/introspection, very short TTLs, or a different architecture.

**Revocation SLAs must be measured**, not merely documented as "tokens support revocation."

## 16. Protecting System Availability

### 16.1. Health Checks and Readiness

If every RS health probe calls introspection, an AS hiccup causes the load balancer to mark the entire RS fleet unhealthy simultaneously, even if public/business parts work. Separate:

- **Liveness:** RS process is alive; independent of every introspection call.
- **Readiness:** served endpoints can still meet commitments per dependency design.
- **Dependency health:** AS introspection latency/errors/circuit state measured separately.
- **Synthetic tests:** can use test tokens and safe paths **without logging raw credentials** or adding heavy load.

Never restart all RS pods just because the AS has an outage. Restarts flush fresh caches, close healthy connections, and trigger thundering herds.

### 16.2. Do Not Open the Circuit Because Invalid Tokens Spike

A spike in `active=false` may reflect an attacker probing junk tokens, **not an AS outage**. Opening the circuit on rising `active=false` blocks valid tokens from verification — an externally triggered denial of service.

Distinguish:

```text
Dependency failure signals:
  AS 5xx/429 per policy, timeouts, TLS/connect errors, malformed responses

Token invalid signals:
  AS properly returns 200 {"active":false}
  RS checks issuer/audience/scope/expiry and rejects
```

### 16.3. Never Queue API Requests Indefinitely

When introspection slows to 2 seconds, 500 concurrent requests can exhaust the HTTP worker pool. Bulkheads, short overall deadlines, circuit breakers, load shedding, and fresh cache policies keep the RS from crashing. A fast `503` is safer than hanging all requests until process failure.

## 17. Observability, Tracing, and Data Protection

| Metric/Log | Question to Answer |
| --- | --- |
| `introspection_requests_total{result}` | Share of `ACTIVE`/`INACTIVE`/`UNAVAILABLE`? |
| `introspection_latency_ms` or histogram | p50/p95/p99; are timeout budgets realistic? |
| `introspection_timeout_total{stage}` | Failing in pool/DNS/connect/TLS/read/overall? |
| `introspection_http_errors{status}` | 401/403 config error or AS 5xx/429? |
| `introspection_cache_hit_total{type}` | Fresh positive/negative hits, misses, stale rejections? |
| `introspection_cache_age_seconds` | Response freshness and stale risk? |
| `introspection_circuit_state` | Circuit CLOSED/OPEN/HALF_OPEN per issuer? |
| `introspection_bulkhead_reject_total` | Concurrency budget saturated? |
| `introspection_retry_total` | Retry amplification during AS errors? |
| `protected_api_auth_dependency_503_total` | Direct business impact of outage? |
| `token_revoke_propagation_lag_seconds` | Time from revoke to RS rejection? |
| `sender_proof_replay_rejected_total` | Issues with DPoP/mTLS/replay protections? |

**Never log:** raw access tokens, refresh tokens, ID tokens, client secrets, `Authorization` Basic headers, introspection bodies, or responses carrying sensitive user data. When correlation is required, use request IDs and HMAC token fingerprints in access-controlled, retention-bounded logs.

### 17.1. Separating RS and AS Latency

```text
API response latency
  = connection/pool wait
  + cache lookup
  + introspection HTTP/AS computation
  + sender proof validation
  + business authorization
  + resource DB/downstream
  + serialization
```

If API p99 rises due to pool acquisition, scaling the AS alone will not fix it. If the AS stalls on grant DB locks, raising timeouts hides symptoms while draining RS request pools.

## 18. Tailoring Fallback Policies by Sensitivity

| API Tier | Example | When Token Cannot Be Verified |
| --- | --- | --- |
| Public | Public docs, public health status | Can serve **without relying on tokens** |
| Read personal info | View private calendar | Fail closed by default; short fresh cache per policy |
| Export sensitive data | Export records or financial data | Fail closed, tight revocation freshness |
| Mutate business state | Create order, update contact info | Fail closed; idempotency and owner checks |
| Payments/refunds | `POST /payments`, refunds | Fail closed, no stale-grace by default |
| Privilege administration | Mint API keys, change roles | Fail closed, typically requires live authorization |

**Never equate GET with low risk**: a GET exporting all user data can be more sensitive than a POST updating a preference. Classify by confidentiality, integrity, and revocation impact, not HTTP method alone.

### 18.1. Degrading Features Properly

A dashboard has public and private widgets. When the token cannot be verified:

- Public widgets can render without user context.
- Private widgets must be withheld **at the backend**, not merely hiding a frontend button while still sending JSON data.
- Never serve another user's private cache because "the AS is down so use the last data."
- Inform the client that private features are temporarily unavailable.

This is **functional degradation**, not **token-check bypass fallback**.

## 19. Case Study: Checkout Using an Opaque Access Token

Illustrative system:

```text
AS issuer:            https://auth.example.test
RS:                   payments-api
OAuth client:         checkout-web
Access token format:  opaque
Audience:             payments-api
Scope:                payments:create
Introspection budget: 250 ms (example)
Positive cache TTL:   15 seconds (example)
API:                  POST /payments
```

### 19.1. Normal Flow

`checkout-web` obtains an access token from the AS and calls `POST /payments`. RS introspects and gets `active=true`, `aud=payments-api`, `scope=payments:create`. RS also checks subject/tenant/order/limits and idempotency key before creating the payment.

A 15-second metadata cache is valid **only if business/security policy allows it**; if online revocation is required on every payment, change the policy rather than caching solely for performance.

### 19.2. Inactive Token

The AS returns `{"active":false}`. The RS creates no payment and returns `401 invalid_token` per bearer contract. Do not retry introspection 10 times hoping inactive turns active.

### 19.3. Introspection Timeout Without Fresh Cache

```mermaid
sequenceDiagram
    participant C as checkout-web
    participant RS as payments-api
    participant AS as AS introspection

    C->>RS: POST /payments + opaque token + Idempotency-Key
    RS->>AS: POST /introspect within deadline
    Note over AS: Timeout / no trustworthy response
    RS->>RS: Outcome=UNAVAILABLE, do not create payment
    RS-->>C: 503 + requestId / Retry-After per policy
    Note over C: Bounded retry with same idempotency key
```

The client should not infinitely refresh/re-login on 503. It can display "Payments temporarily interrupted" and retry per policy. The RS must guarantee **zero side effects** when verification fails.

### 19.4. Cache Active Shortly Before Outage

If the RS introspected token T successfully at 10:01:55 with a 15-second cache TTL and the AS fails at 10:02:02, the entry stays fresh until 10:02:10. Under a policy permitting that cache, the RS **may** use the verified metadata and continue authorization. Yet if policy demands online revocation for high-value payments, that cache **is insufficient** and still returns 503.

### 19.5. User Revokes Right During Outage

The user revokes T at 10:02:00 while cache remains valid until 10:02:10. Under a 15-second TTL design, the RS may not yet know the new state. This stale window must be **quantified and approved**, never hidden under "caching improves uptime."

If 2-second revocation is required, a 15-second cache TTL fails the SLA without reliable invalidation.

### 19.6. Failover to AS Region B

AS region A dies; RS fails over to preconfigured region B. If B lags syncing grants/revocations, it may return `active=true` for a revoked token. Verify **replication freshness**, endpoint identity, client auth, budget, and circuit policy; never accept B merely because it returns HTTP 200.

## 20. Timeout and Fallback Test Matrix

| Case | Input / Event | Expected Result |
| --- | --- | --- |
| Valid active | `active=true`, valid issuer/aud/scope | Proceed to business auth |
| Valid inactive | `active=false` | Reject token, no retry |
| HTTP 200 missing `active` | Contract-violating JSON | Fail closed, do not treat as true |
| `active` as string | `"active":"true"` | Strict parser rejects |
| Active wrong audience | `aud=orders-api` at payments | Reject token |
| Active missing scope | Missing `payments:create` | Reject scope |
| Active yet expired | `now >= exp` | Reject |
| Active yet wrong owner | Another user's payment | Business authorization rejects |
| Introspection `401` | Wrong RS client secret | Do not conclude user token inactive; alert |
| Introspection `403` | RS lacks permission to introspect | Fail closed and fix policy |
| Introspection `400` | Bad form/method | Never retry identically |
| Introspection `429` | AS rate limiting | Bounded backoff; 503 if budget exhausted |
| AS `502/503/504` | Dependency outage | Bounded circuit/retries; fail closed |
| TCP connect timeout | Cannot connect to AS | Do not allow token |
| Response read timeout | Incomplete JSON received | `UNAVAILABLE` |
| DNS timeout | Cannot resolve AS | `UNAVAILABLE` |
| Connection pool exhausted | No free slot | Bounded wait, fail closed |
| TLS hostname mismatch | Wrong AS URL or cert | Never disable TLS |
| API deadline before AS | Caller cancels | Cancel HTTP call, stop processing |
| No retry budget left | Attempt 1 used nearly all budget | No attempt 2 |
| Malformed JSON | Bad response format/size | Fail closed |
| Redirect to external host | Introspection returns 302 | Do not forward token/secret |
| Issuer from unverified JWT | Token specifies attacker host | Do not call arbitrarily |
| Opaque token | Raw unparseable string | Never fall back to decoding |
| JWT access token trusted profile | Valid signature/issuer/aud/type/expiry | Offline verify per revocation policy |
| Forged JWT signature | Tampered payload | Reject |
| JWT wrong `typ` | ID token or client assertion | Reject token confusion |
| Different JWT issuer | Token from unfamiliar AS | Reject |
| JWT wrong audience | Token for another RS | Reject |
| JWT revoked yet unexpired | Offline local validator | Never claim live revocation knowledge; check policy |
| Fresh positive cache | Within TTL and before token `exp` | May use per policy |
| Stale positive cache | AS outage past TTL | Do not accept by default |
| Cache past `exp` | Overly long TTL config | Bounded by `exp` |
| AS omits expiry | `active=true` lacks `exp` | Do not cache long without basis |
| Negative cache `active=false` | Repeated junk tokens | Short/capacity-bounded cache |
| Cache timeout as inactive | AS experiencing outage | Never create negative entry from timeout |
| Cache key by token string only | Multi-tenant/issuer/RS | Test catches cross-context reuse |
| Scope cache across resources | Calendar token at payments | Reject |
| DPoP replay | Reused proof `jti` | Reject even if token cache fresh |
| mTLS sender mismatch | Cert differs from `cnf` | Reject |
| Circuit OPEN | AS outage | Do not flood AS; fail closed fast |
| HalfOpen | AS recovering | Cap probes, jitter |
| Bulkhead full | Many concurrent calls | Do not queue endlessly |
| 100 calls same token | Concurrent cache miss | Single-flight within trust context |
| Circuit tripped by inactive flood | Attacker sends junk tokens | Do not open circuit on `active=false` |
| Revoked within positive TTL | Freshly revoked token | Measure stale window, check SLA |
| Lagging AS replica | Secondary active vs. newer state | Failover policy does not promise false freshness |
| User logs out of RP | Session logout only | Do not assume all access tokens revoked |
| Refresh token revoked | Old access token | Behavior per AS grant policy, never guess |
| Public endpoint | AS unavailable | Token-independent public features still work |
| Private GET | Cannot verify token | Fail closed per policy |
| Payment POST | AS timeout | 503, transaction not created |
| Client retries payment | Uses idempotency key | No double-charge |
| Raw token in logs | HTTP debug enabled | Redaction test catches leak |

**How to test:** inject faults at connect/TLS/read layers, mock AS `429`/`5xx`/malformed JSON, test cache TTLs and revocation lag with fake clocks, and run multi-region integration tests with real DPoP/mTLS proofs. Unit tests mocking only `active=false` do not prove fail-closed resilience when the AS dies.

## 21. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Safe Replacement |
| --- | --- | --- |
| `catch timeout -> true` | Fail-open authentication | Outcome `UNAVAILABLE`, fail closed |
| Timeout mapped to `active=false` | Misdiagnosis, login/refresh storms | Separate `INACTIVE` and `UNAVAILABLE` |
| HTTP 200 = active | Ignores `active=false` | Parse JSON boolean and metadata |
| `active=true` = authorized | Wrong audience/scope/object | Dedicated RS authorization |
| 3 JWT segments = valid | Accepts forged/ID tokens | Full crypto/profile validator |
| Regex-decoding opaque tokens | Zero cryptographic/AS proof | Introspection/fresh cache/trusted verifier |
| Introspection URL from unverified `iss` | SSRF, token exfiltration | Pin trusted issuer/endpoint |
| Unbounded retries on AS errors | Retry storms, DoS | Overall deadline, jitter, circuit |
| No pool timeout | Exhausts workers/connections | Bulkhead and bounded pool waits |
| Timing out `Future` without canceling HTTP | Leaks background resources | Cancel I/O and clean up |
| Retrying `active=false` repeatedly | Wasted load | Inactive is a valid verdict |
| Positive cache past `exp` | Accepts expired tokens | TTL bounded by `exp` |
| Caching timeouts as negative | Pollution during outages | Never cache unknown as inactive |
| Keying cache by token string alone | Cross-AS/RS confusion | Keys include trust context |
| Unbounded stale-grace | Revoked tokens work forever | Prohibit by default, bounded exceptions |
| Opening circuit on many inactives | Attacker-induced DoS | Trip circuit on dependency errors |
| AS failover with unmeasured revoke lag | Broken freshness | Replication SLA |
| AS 401 turned into user 401 `invalid_token` | Blames client wrongly | 503/dependency alert as needed |
| Skipping DPoP/mTLS on cache hit | Bearer replay | Per-request proof check |
| Using ID token as access token | Wrong token purpose/aud | RS access-token validation |
| Public cache holding private data | Information leak | Degrade public parts separately |
| Active token skipping owner/tenant checks | BOLA/IDOR | Dynamic business authorization |
| Logging raw tokens to debug latency | Credential leak | Redaction/restricted HMAC fingerprints |

## 22. Production Checklist

1. **Trust bootstrap:** Does the RS get issuers/introspection endpoints from trusted config, never letting raw bearer tokens pick arbitrary hosts?
2. **RS authentication:** Do introspection requests use HTTPS, valid TLS hostnames/certs, proper client auth/authorization, and zero secret forwarding on redirects?
3. **Clear outcomes:** Are `ACTIVE`, `INACTIVE`, and `UNAVAILABLE` separated without converting timeouts to true/false?
4. **Validation:** Does `active=true` still enforce audience, scope, token type, expiry, sender proof, and business owner/tenant checks?
5. **Timeout budget:** Are DNS/pool/connect/TLS/read/overall request timeouts bounded within the API SLO?
6. **Cancel I/O:** Do caller cancellations or expired deadlines stop retries and free sockets/workers?
7. **Retry policy:** Retries limited to transient errors, bounded attempts, jitter, honoring `Retry-After`, never retrying inactive/auth/TLS trust failures?
8. **Circuit/bulkhead:** Concurrency capped, half-open probes bounded, `active=false` counts excluded from health failures?
9. **Positive cache:** Populated only from verified actives, TTL `<= exp` and freshness policy, auditing/monitoring revocation lag?
10. **Negative cache:** Only from trusted `active=false`, short TTL, bounded memory/entry count?
11. **Cache isolation:** Keys contain issuer/RS identity/config/token fingerprint; never shared across tenants/ASs or caching business decisions?
12. **Stale fallback:** Barred by default; if an exception exists, has risk owner, hard time limit, high-risk exclusions, and emergency kill switch?
13. **JWT fallback:** Restricted to pinned access token profiles verifying crypto/`iss`/`aud`/`typ`/`exp`/scope/`cnf` and accepted revocation trade-offs? Never decode opaque tokens?
14. **HA AS:** Secondary in same trust domain, authenticated, revocation replication within SLA, failover within deadline?
15. **Status mapping:** Inactive -> 401/`invalid_token` where appropriate; missing scope -> 403; unavailable -> dependency error/503 with zero side effects?
16. **Access vs. refresh/ID:** Refresh tokens and OIDC ID tokens rejected at introspection/RS APIs; separate revoke/rotation lifecycles?
17. **Sender security:** DPoP/mTLS verified per request, never bypassed via cache/fallback or untrusted gateway headers?
18. **Metrics and logs:** p95/p99 per timeout stage, cache age, circuits, retries, 503s, revoke lag tracked without logging tokens/secrets?
19. **Tests:** Injected network/AS/TLS failures, stale caches, JWT confusion, wrong audiences, user revocations, sender replays, and multi-instance races?

## Summary

**A timeout during token introspection proves neither that the token is dead nor alive**; it means the RS **failed to obtain fresh trustworthy evidence**. Under RFC 7662, `active=false` is a valid introspection verdict, whereas timeouts, AS `5xx`, TLS errors, or malformed JSON represent **indeterminate status**. For protected APIs, default to **fail closed**, returning an appropriate dependency error without executing the privileged action.

Safe fallback preserves **trust boundaries**: fresh introspection caches within accepted TTLs and revocation lag, backup introspection nodes of the same AS with adequate freshness, or local JWT access token validation **only when profile/issuer/keys/audience/type/expiry/sender bindings were pre-trusted and policy tolerates the revocation gap**. Never fall back by decoding opaque tokens, accepting any bearer string, skipping scope/tenant checks, or reading AS URLs from unverified tokens.

**Timeout budgets, bounded retries, jitter, circuit breakers, bulkheads, single-flight, cache isolation, and observability** reduce infrastructure coupling without weakening authorization. Keep the distinctions between an **active token**, a **token authorized for the operation**, and an **RS temporarily unable to verify** crystal clear in code, HTTP responses, logs, and tests.

**References:** RFC 7662 (OAuth 2.0 Token Introspection); RFC 6750 (OAuth 2.0 Bearer Token Usage); RFC 6749 (OAuth 2.0 Authorization Framework); RFC 7009 (OAuth 2.0 Token Revocation); RFC 7519 (JSON Web Token); RFC 8725 (JSON Web Token Best Current Practices); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 8705 (OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens); RFC 9449 (DPoP); RFC 9700 (Best Current Practice for OAuth 2.0 Security); OpenID Connect Core 1.0.
