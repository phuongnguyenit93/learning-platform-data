# Token Caching and Refresh in Service-to-Service Communication

## 1. Why Must Access Token Caching and Refresh Be Managed?

In a multi-microservice system, one service may call another API hundreds or thousands of times per minute. If every call asked the Authorization Server (AS) to issue an access token, the application would suffer higher latency, load on the token endpoint, and outage risk when the AS experiences disruption. Therefore, components performing **service-to-service** communication typically need a **token manager**: reusing still-valid access tokens, acquiring new tokens at the right time, and preventing concurrent requests from triggering excessive token issuances.

For example, `billing-service` calls `ledger-api` using the OAuth 2.0 Client Credentials Grant:

- The AS issues an access token for audience `api://ledger` with scope `ledger:entry:create` and a 10-minute lifetime.
- Eligible requests can reuse the same access token while it remains permitted for use.
- Before the token expires, Billing requests a **new access token** using the service's own credentials.
- If Ledger rejects an expired or revoked token, Billing evicts the invalid token from cache and performs a single controlled retry.

Key point: **token caching** optimizes token acquisition and reuse, whereas **refresh** maintains access when an old token can no longer be used. Refreshing does not grant extra permissions; the new access token must still satisfy policies for issuer, audience, scope, tenant, and caller permissions.

This lesson focuses on token security architecture: distinguishing JWTs and opaque tokens; access tokens and refresh tokens; OAuth 2.0/OIDC; computing lifetimes, protecting credentials, revoking tokens, and preventing replay or cross-service token misuse.

## 2. Distinguishing Easily Confused Concepts

| Term | What Is It? | Used to Call Business APIs? |
| --- | --- | --- |
| **Access token** | Credential permitting calls to a resource server within granted permission bounds | Yes, if issuer, audience, scope, expiry, and policy all align |
| **Refresh token** | Credential used at the AS token endpoint to request a new access token under a supported grant | No; never sent to resource servers |
| **Client credential** | Client secret, private key assertion, mTLS certificate, or workload proof authenticating a service with the AS | No; used only at the proper authentication endpoint/channel |
| **JWT access token** | Access token formatted as a JWT with claims and signature/protections defined by a profile | Yes, after the resource server validates the JWT |
| **Opaque access token** | Token string whose claims cannot be decoded by resource servers via a public format | Yes, when introspection/trusted verification confirms validity |
| **Cached access token** | Previously received access token temporarily stored for reuse | Yes, if still valid and used in the exact matching context |
| **Token refresh** | Act of acquiring a new access token; via refresh-token grant or service re-authentication | Depends on grant type and AS policy |
| **Token revocation** | Mechanism invalidating a token or credential ahead of schedule per policy | Can render an unexpired cached token invalid |

**Two “refresh” mechanisms to clearly distinguish:**

1. **Re-acquire / renew for Client Credentials Grant:** the service re-authenticates with the AS using client credentials to request a **new access token** via `grant_type=client_credentials`. RFC 6749 Section 4.4.3 states that the AS **SHOULD NOT** issue a refresh token for client credentials. This is the common default for machine-to-machine calls.
2. **Refresh Token Grant:** an OAuth client **that has been issued a valid refresh token** sends `grant_type=refresh_token` to obtain a new access token, typically in user-delegated flows or cases allowed by the AS/profile. May be accompanied by refresh-token rotation. **Never assume client credentials will receive a refresh token.**

OIDC **ID tokens** are for OIDC clients verifying login sessions; never use ID tokens as access tokens to call microservices. A JWT with a valid signature can still be the wrong token type or have the wrong audience.

## 3. Token Manager Architecture in Service-to-Service

```mermaid
flowchart LR
    A[Billing service] -->|Needs to call Ledger| M[Token manager]
    M -->|Lookup cache by context| C[(Token cache)]
    M -->|Cache miss / needs renewal| AS[Authorization Server]
    AS -->|Access token and lifetime| M
    M -->|Valid access token| A
    A -->|Authorization: Bearer token| R[Ledger API]
    R -.->|401 invalid_token| A
    A -.->|Invalidate matching token| M
```

**The token manager** should be a dedicated component rather than having each HTTP handler store global variables and call the token endpoint directly:

- Build **cache keys** properly scoped by issuer, client, audience, scope, tenant, and key/certificate binding.
- Return tokens that still have safe remaining validity.
- When a token is missing or nearing expiration, request a new token using a **grant supported by the AS**.
- Coalesce concurrent refresh calls for the same cache key (*single-flight*).
- Handle cache invalidation when credentials rotate or an API rejects a token as invalid.
- Keep client credentials, refresh tokens, and access tokens confidential; never leak them into logs, URLs, or unrelated services.

The resource server—such as Ledger API—must still **independently authenticate and authorize**: checking issuer, signature/introspection, audience, expiry, scope, and other constraints. Having a token in cache does not prove Ledger will still accept it.

## 4. Cache Keys Must Isolate Security Contexts

Suppose Billing is authorized to call Ledger to post entries and Inventory to read stock. Both tokens might be issued by the same AS for the same `client_id`, yet have different audiences and scopes. If the cache keys solely by `clientId`, the application can easily send Ledger's token to Inventory by mistake.

A cache key can include:

```text
TokenCacheKey = (
  authorizationServer / issuer,
  tokenEndpointIdentity,
  clientId + credentialVersion,
  grantType / delegatedPrincipal (if applicable),
  tenant / securityContext,
  resource / expectedAudience,
  canonicalScopeSet,
  tokenBindingKeyOrCertificateId (if applicable)
)
```

**Explanation:**

- **Issuer / AS:** tokens from a test environment must not be used in production; issuers cannot be inferred from similar hostnames.
- **Client / principal:** each workload has its own permissions and credential lifecycle. A token on behalf of Alice must never be used for Bob.
- **Audience/resource:** Ledger and Inventory must maintain separate token boundaries unless the AS intentionally issues multi-audience tokens and policy permits it.
- **Scope:** a `ledger:read` token does not satisfy `ledger:write`. If policy allows a broader-scoped token to serve a narrower operation, compute the permission set deliberately rather than grabbing a “close enough” token at random.
- **Tenant:** tokens intended for tenant A must never be used for tenant B. Tenants must be verified via policy, not arbitrary input.
- **Sender constraint:** tokens bound to a DPoP key or mTLS certificate can only be used with that exact bound key/certificate.

Scope sets should be **canonicalized** (deduplicated, deterministically sorted) when constructing cache keys, without altering the AS-defined meaning of scope claims. With RFC 8707 `resource`, use the canonical identifier/URI per the AS contract; never assume the request `resource` always equals the emitted `aud` value.

**Incorrect example:**

```java
Map<String, String> tokenCache; // keyed only by clientId
String token = tokenCache.get("billing-prod");
sendTokenToEveryService(token);  // wrong audience/scope
```

**Proper design direction:**

```text
tokenFor(client="billing-prod",
         audience="api://ledger",
         scopes=["ledger:entry:create"],
         tenant="tenant-01")

tokenFor(client="billing-prod",
         audience="api://inventory",
         scopes=["inventory:read"],
         tenant="tenant-01")
```

Both calls must be managed as two distinct token-issuance contexts.

## 5. Calculating Token Lifetime: Don't Wait Until the Exact `exp` Second

### 5.1. From Response Duration and Claims

Typical token endpoint response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<token-value>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "ledger:entry:create"
}
```

`expires_in=600` indicates the lifetime in seconds from the AS response. If the access token is a JWT, the payload may include `exp`, `nbf`, and `iat`. Services **must not treat self-decoded JWT payloads as trusted proof**; tokens must be validated at the resource server, and the token manager may only read `exp` as an additional cap under a trusted issuer format/contract. For opaque tokens, the client cannot infer `exp` from the token string.

A practical strategy uses the **earliest deadline** between the AS-reported duration and the verified/contractually guaranteed token expiry:

```text
now = timestamp when token response was received
expiryFromResponse = now + expires_in
expiryFromVerifiedToken = JWT exp (if available and trusted)

absoluteExpiry = min(expiryFromResponse, expiryFromVerifiedToken)
usableUntil = absoluteExpiry - safetyMargin - perKeyJitter
```

If only `expires_in` is known, use it as the baseline and apply the safety margin; clients do not need to decode JWTs. If the AS returns an abnormally short lifetime or invalid parameters, treat it as a configuration/issuance error rather than continuing with a negatively bounded token.

### 5.2. Why Is a Safety Margin Needed?

Suppose a token is issued with a 10-minute lifetime:

- At second `0`, Billing receives the token.
- At minute `9:10`, Billing prepares a request that must traverse networks, load balancers, and brief queues.
- Waiting until minute `10:00` to renew risks the request arriving at Ledger after expiration and being rejected.

Therefore, Billing can consider the token due for renewal around minute `9:00` or earlier depending on real latency. An example **60-second margin** for a 600-second TTL is illustrative only; for a 30-second TTL, a 60-second margin would keep the token perpetually “about to expire”. Tune based on TTL, clock skew, network latency, and operational needs.

```mermaid
flowchart LR
  A[Receive token t=0] --> B[Use cache during safe window]
  B --> C[Refresh threshold before exp]
  C --> D[New token issued]
  D --> E[Cache continues serving]
```

**Clock skew:** AS, client, and resource server clocks may not align perfectly; `exp/nbf` checks at the resource server should apply a small, controlled skew allowance. Reliable NTP synchronization remains essential. Never use a “30-minute clock skew allowance” to mask broken clocks.

**Jitter:** if 100 replicas all acquire tokens simultaneously and all refresh at exact second 540, the AS can face traffic spikes. Add slight variance to refresh thresholds across instances or cache keys, combined with single-flight/backoff. Jitter must never push usage past the expiration timestamp.

### 5.3. Do Not Confuse Cache Lifetime with Access Rights

**Cache TTL is not the final decision on authorization.** A token may have been revoked by the AS, the client disabled, audience policies changed, or backend policies updated. If revocation/introspection/denylist mechanisms exist, the resource server can reject a token before expiration. The token manager must handle those rejections.

## 6. Two Ways to Acquire a New Token

### 6.1. Client Credentials: Acquiring a New Access Token with Service Credentials

This is the standard case when a service calls another service under its own workload permissions.

```http
POST /oauth2/token HTTP/1.1
Host: login.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials-redacted>

grant_type=client_credentials&
scope=ledger%3Aentry%3Acreate&
resource=https%3A%2F%2Fapi.example.test%2Fledger
```

Line breaks are for readability; real form bodies must be properly encoded. `resource` is a Resource Indicator per RFC 8707, used only if supported by the AS.

When the token nears expiration, Billing calls the **same grant type** again to obtain a fresh token, with policy re-evaluated by the AS. No refresh token is needed (or typically present). If the client secret has been revoked or the client disabled, the AS must reject; never keep using stale tokens indefinitely to “work around errors”.

### 6.2. Refresh Token Grant: Only When the AS Actually Issues a Refresh Token

In architectures where a service acts as a confidential client on behalf of a user (e.g., a BFF) or under another profile, the AS may issue a refresh token alongside the access token. The client then uses:

```http
POST /oauth2/token HTTP/1.1
Host: login.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication-redacted>

grant_type=refresh_token&
refresh_token=<previous-refresh-token>&
scope=orders%3Aread
```

The AS checks client authentication, grant validity, whether the refresh token is still valid and belongs to that client, scope bounds, and current policies. Never send refresh tokens to the Orders API or Ledger API.

**Refresh token rotation:** the AS may issue a new refresh token and invalidate the previous refresh token. The client must persist the **new token atomically** before dependent operations use it; concurrent threads for the same principal must never redeem the same refresh token simultaneously in a way that triggers replay detection or overwrites new state with old values.

Never handle `invalid_grant` by retrying endlessly with the same refresh token. It may have expired, been revoked, already been consumed by rotation, or belong to another client. In user flows, user re-authentication/re-consent may be needed. In client credentials, revert to requesting an access token via client authentication rather than inventing a refresh token.

### 6.3. Decision Table

| Context | When Access Token Nears Expiration | Notes |
| --- | --- | --- |
| Standard `client_credentials` of Billing | Call token endpoint again with client credentials | AS normally does not issue refresh tokens for this grant |
| Confidential client issued a valid refresh token | Use `grant_type=refresh_token` per policy | Requires rotation, secure storage, `invalid_grant` handling |
| Delegated token exchange | Request/exchange a new token for target audience if AS permits | Do not turn old tokens into refresh tokens; valid authorization basis must still hold |
| Workload identity federation | Fetch fresh platform assertion, then request/exchange access token via supported protocol | Never cache platform assertions indefinitely or reuse across wrong audiences |
| Token rejected by resource server | Invalidate exact cached token; consider controlled re-acquisition | Never retry infinitely; never escalate scopes |

## 7. Safe Caching Algorithm and Concurrency Handling

### 7.1. Core Workflow

```mermaid
flowchart TD
  R[Request needs token for context K] --> L{Cached K still safe to use?}
  L -->|Yes| U[Return cached access token]
  L -->|No| F{Refresh for same K already in flight?}
  F -->|Yes| W[Wait on single-flight result]
  F -->|No| A[Only one caller requests new token from AS]
  A --> V{AS returns valid token?}
  V -->|Yes| S[Store new cache entry under K]
  V -->|No| E[Return error / bounded retry]
  S --> U
  W --> C{Refresh succeeded?}
  C -->|Yes| U
  C -->|No| E
```

**Single-flight** ensures multiple requests missing a token for the **same cache key** share a single in-progress token request. For instance, if 50 HTTP requests hit Billing simultaneously when the cache expires, only one request contacts the AS while the other 49 await the result instead of firing 50 AS calls. Waiting must enforce timeouts, bounded queues, and proper cancellation.

### 7.2. Quick-Read Pseudocode

```text
function getAccessToken(key):
    current = cache.get(key)
    if current != null and now() < current.usableUntil:
        return current.value

    return singleFlight(key, function:
        again = cache.get(key)
        if again != null and now() < again.usableUntil:
            return again.value

        response = requestAccessToken(key, configuredGrantAndCredential)
        validateTokenResponse(response, key)

        newEntry = buildEntry(
            token=response.accessToken,
            expiry=earliestTrustedExpiry(response),
            usableUntil=expiry - margin - jitter
        )

        if now() >= newEntry.usableUntil:
            fail "Token lifetime too short or invalid"

        cache.put(key, newEntry)
        return newEntry.value
    )
```

Re-checking the cache **inside single-flight** prevents redundant issuance when another request finishes refreshing right before this caller acquires the refresh slot. Never allow empty cache entries, malformed tokens, or responses missing minimum required fields to be stored as valid tokens.

### 7.3. Illustrative Java Single-Flight Design

This Java example assumes a `TokenEndpoint` handling HTTP/TLS, client authentication, response validation, and lifetime calculation. The code illustrates **concurrency coordination structure**, not a complete OAuth client:

```java
record TokenKey(
    String issuer,
    String clientId,
    String audience,
    String normalizedScopes,
    String tenant,
    String credentialVersion,
    String bindingKeyId
) {}

record TokenEntry(String value, Instant usableUntil) {
    boolean usable(Instant now) {
        return now.isBefore(usableUntil);
    }
}

interface TokenEndpoint {
    // Must enforce timeouts, TLS server verification, response validation,
    // and compute usableUntil from expires_in/exp, margin, and jitter.
    TokenEntry obtain(TokenKey key);
}

class ServiceTokenCache {
    private final Clock clock;
    private final TokenEndpoint tokenEndpoint;
    private final ConcurrentHashMap<TokenKey, TokenEntry> cache =
        new ConcurrentHashMap<>();
    private final ConcurrentHashMap<TokenKey,
        CompletableFuture<TokenEntry>> inFlight =
        new ConcurrentHashMap<>();

    ServiceTokenCache(Clock clock, TokenEndpoint tokenEndpoint) {
        this.clock = clock;
        this.tokenEndpoint = tokenEndpoint;
    }

    String tokenFor(TokenKey key) {
        TokenEntry existing = cache.get(key);
        if (existing != null && existing.usable(clock.instant())) {
            return existing.value();
        }

        CompletableFuture<TokenEntry> mine = new CompletableFuture<>();
        CompletableFuture<TokenEntry> future = inFlight.putIfAbsent(key, mine);
        if (future == null) {
            future = mine;
            try {
                // Re-check to avoid redundant issuance if a prior refresh just completed.
                TokenEntry latest = cache.get(key);
                if (latest == null || !latest.usable(clock.instant())) {
                    latest = tokenEndpoint.obtain(key);
                    if (latest == null || !latest.usable(clock.instant())) {
                        throw new IllegalStateException("Unusable access token");
                    }
                    cache.put(key, latest);
                }
                mine.complete(latest);
            } catch (Throwable failure) {
                mine.completeExceptionally(failure);
            } finally {
                inFlight.remove(key, mine);
            }
        }

        return future.join().value();
    }

    void invalidateIfCurrent(TokenKey key, String rejectedToken) {
        cache.computeIfPresent(key, (k, current) ->
            current.value().equals(rejectedToken) ? null : current
        );
    }
}
```

Here, `ConcurrentHashMap` and `CompletableFuture` are standard JDK classes requiring imports from `java.util.concurrent` along with `java.time`. This is explanatory only. Production implementations must add **deadlines/timeouts, cancellation, bounded pending requests, safe exception handling, concurrency monitoring, a credential manager, a trusted HTTP client, and refresh token handling if the grant uses one**.

Specifically, `invalidateIfCurrent` evicts the entry only if it still holds the rejected token: late-arriving failures carrying an old token will not mistakenly evict a **newer** access token just refreshed by another request. Never log access tokens when debugging this method.

## 8. Refresh Strategies: Lazy, Proactive, and Distributed Caches

### 8.1. Lazy Refresh (On Demand)

Acquire a new token only when a request actually needs one and the cached token is no longer within its safe validity window.

**Advantages:** simple, avoids requesting tokens when the service is idle. **Trade-off:** the first request after an idle period waits on the token endpoint. Usually a solid choice for low-load services or when ultra-low tail latency is not required.

### 8.2. Proactive Refresh (Background Refresh Ahead of Expiry)

The token manager proactively acquires a fresh access token within a threshold prior to expiration when keeping a hot cache entry warm is desirable.

**Advantages:** reduces latency on the first request as the old token nears expiration. **Trade-off:** may fetch tokens that go unused, increasing AS load; schedulers must shut down cleanly when workloads stop and avoid querying the AS in lockstep across every replica.

Choose margin and jitter based on actual TTL. Do not request new tokens just because “50% of TTL has passed” unless business latency justifies it. If new tokens return overly short TTLs, fix the issuance policy first rather than spinning in continuous refresh loops.

### 8.3. Per-Instance Cache vs. Shared Store?

| Model | Suitable For | Benefits | Risks / Costs |
| --- | --- | --- | --- |
| **In-memory per instance** | Standalone services or moderate replica counts | Simple, low latency, fewer infrastructure dependencies | Each replica holds its own token; cross-replica concurrent refreshes can still occur |
| **Distributed cache** | Many replicas, strict policy need to share tokens | Can reduce cluster-wide token issuance count | Tokens become centrally stored secrets; requires IAM/network/encryption/TTL and distributed locking |
| **Persistent secure store** | Primarily for refresh tokens or long-lived credentials that must survive restarts | Preserves required state across restarts; supports atomic rotation | Expands secret exposure surface; requires encryption and concurrency control |
| **No token caching** | Rare tasks, single-use tokens, or policies forbidding reuse | Minimal stored state | Higher latency and AS load; unsuitable for high-frequency calls |

**Redis is not mandatory for every service-to-service system.** In-memory caching is a sensible starting point. If using a distributed cache, entry TTLs must be **shorter than the safe token usability window**, keys must isolate contexts, cache data needs access controls and encryption at rest/in transit, endpoints must never be exposed publicly, and cross-replica concurrent refreshes must be controlled.

Any **distributed lock** must carry a TTL/lease and handle owner crashes. Never hold locks indefinitely or assume single-instance locks coordinate the entire cluster. When locking fails, fail closed or perform bounded refreshes per policy; never return expired tokens just to keep traffic flowing.

### 8.4. The Stale-While-Revalidate Problem

Some web caches serve stale data while refreshing in the background. For **access tokens**, do not apply that pattern past the valid expiration threshold. Serving expired or known-revoked tokens causes request failures and operational risk. If lower latency is desired, proactive refresh is a more controlled approach.

A token that has not yet reached `exp` but has passed `usableUntil` (inside the safety margin) might theoretically still be accepted by the AS/resource. Allowing a “stale token” inside that margin requires an explicit policy accounting for request processing time, and must never be permitted past `exp` or after invalidation/revocation.

## 9. Refresh Token Rotation: Special Handling When a Grant Uses Refresh Tokens

In flows carrying a refresh token, **that secret usually outlives access tokens and can mint new tokens**, so it must be tightly protected. When the AS enables rotation, each refresh can produce a pair:

```text
Before refresh:
  access_token = AT-1
  refresh_token = RT-1

Send RT-1 to AS (once, with client authentication if required)

Success response:
  access_token = AT-2
  refresh_token = RT-2

Atomic state commit:
  persist AT-2 + RT-2
  never reuse RT-1
```

If two workers use `RT-1` concurrently, the AS may treat the second attempt as a replay. Depending on rotation/reuse-detection policies, the entire refresh token family may be revoked. Therefore, enforce **single-flight per principal + client + AS**, plus CAS/transactions if state lives in a shared store.

Crash recovery also matters: the AS receives `RT-1` and returns `RT-2`, yet the application crashes before persisting `RT-2`. After restarting, the application may only have the invalidated `RT-1`. Atomic distributed transactions across the AS and client database are generally unavailable without dedicated support; systems must define recovery policies, potentially requiring re-authorization.

**Scope limits:** refresh tokens must never be sent to downstream APIs, shared across arbitrary microservices, placed into queues/events, or logged. For standard client credentials, **never design refresh token rotation when the AS does not issue refresh tokens at all**.

## 10. Handling 401, 403, and Authorization Server Errors

### 10.1. At the Resource Server

| Response | Typical Interpretation | Safe Client Action |
| --- | --- | --- |
| `401 Unauthorized` + `invalid_token` | Token missing, malformed, expired, or rejected | Invalidate **the exact failing entry/token**, try fetching a new token once if policy allows |
| `401` due to wrong audience/issuer | Token not intended for this API or wrong AS | Fix cache key/config/policy; do not retry infinitely |
| `403 Forbidden` + `insufficient_scope` | Token valid but lacks required scope/permission | Check granted permissions, scopes, and policies; do not merely refresh with same scope |
| `403` due to resource/tenant permission | Caller not authorized to operate on this data | Stop operation; handle business authorization failure |
| `429 Too Many Requests` | API is rate-limiting | Bounded retry respecting `Retry-After` and idempotency if appropriate |
| `5xx` / timeout | API or network issue | Bounded retry respecting idempotency; do not assume the token is the cause |

A `401` does not always mean an expired token; it can stem from wrong issuer/audience, certificate binding, validator misconfiguration, or revocation. Never enter an infinite “see 401 -> swap token -> retry” loop. For operations with side effects, retrying business API calls must preserve idempotency or check prior request status.

### 10.2. At the Token Endpoint

| AS Error | Meaning | Handling |
| --- | --- | --- |
| `invalid_client` | Client authentication failed; secret/key/cert wrong or rejected | Check credentials, rotation, AS config; do not retry infinitely with the same secret |
| `unauthorized_client` | Client not authorized to use this grant | Check client registration and policy |
| `invalid_scope` | Requested scope invalid or exceeds granted privileges | Fix scope/grant configuration; never self-escalate permissions |
| `invalid_grant` | Typically invalid, expired, or already-used refresh token/authorization grant | Check rotation/state; may require user re-login in user flows |
| `unsupported_grant_type` | AS does not support requested grant | Verify OAuth flow and configuration |
| `429` / `5xx` / timeout | Transient error or overload | Backoff + jitter, reasonable circuit breakers/timeouts, concurrency limits |

An AS outage never permits an application to **self-mint access tokens**, bypass signature validation, or ignore audience checks. Fallback behavior when the AS is down must be predefined: continue using still-valid tokens *strictly within their safe window* per policy, or return an error; never “extend” lifetimes by mutating cache TTLs.

### 10.3. Bounded Retries

Example client rule:

```text
callResource(token):
    response = send(token)
    if response == 401 invalid_token and retryCount == 0:
        tokenCache.invalidateIfCurrent(cacheKey, token)
        replacement = tokenCache.getAccessToken(cacheKey)
        if replacement == token:
            stop with error
        retry once if request replay is safe
    else:
        return response
```

For state-creating `POST` calls, explicitly determine whether the request is safe to replay. Token refresh and **business request retry** are distinct flows: acquiring a new token does not guarantee the earlier `POST` was not already processed.

## 11. JWTs, Opaque Tokens, Introspection Caching, and Revocation

### 11.1. JWT Access Tokens

If the access token is a JWT, the resource server can verify signature, issuer, audience, and claims like `exp` and `nbf` without contacting the AS on every request (depending on the model). This lowers latency but means unexpired tokens **may continue to be accepted after client credentials are revoked**, unless session/revocation/denylist mechanisms or very short TTLs exist.

The client's token manager should not assume a JWT is unrevoked just because it has not expired; revocation is governed by AS/resource server policy. Never trust `exp` or `scope` from an unverified JWT payload to make API authorization decisions.

### 11.2. Opaque Access Tokens and Introspection

A resource server receiving an opaque token typically calls AS introspection (RFC 7662) to obtain `active`, audience, scope, and metadata. To reduce load, the **resource server** can cache **introspection results** for a very brief window per security policy; this is a separate cache from the **OAuth client's access-token cache**.

| Cache Type | Who Uses It? | What Does It Hold? | Purpose |
| --- | --- | --- | --- |
| Access-token cache | Billing (OAuth client) | Access token + issuance context and lifetime | Avoid requesting new tokens too frequently |
| Introspection-result cache | Ledger (resource server) | Verification outcome `active`, issuer/audience/scope/metadata | Avoid introspecting the same token on every request |
| JWKS/public-key cache | JWT verifier | Trusted public keys/metadata with rotation support | Avoid fetching JWKS constantly while still verifying JWTs |
| Refresh-token store | Client issued a refresh token by AS | Securely protected refresh token + version/rotation state | Request new access tokens via Refresh Token Grant |

Specifically, **positive introspection caching** introduces lag in detecting newly revoked tokens. Cache TTL must respect AS/profile limits and revocation latency tolerances; never exceed the token's `exp` or policy window. Negative caching also needs sensible TTLs to avoid permanently caching transient errors as `active=false`. Never turn an introspection timeout into “default `active=true`”.

### 11.3. Revocation and Permission Changes

Events such as service lockouts, tenant disablement, scope revocation, client secret compromise, signer key rotation, or security incidents can require early token invalidation. The AS may support OAuth 2.0 Token Revocation (RFC 7009) for applicable token types and profiles; with offline JWT validation, ensure resource servers either have mechanisms to detect changes or accept the delay until expiration.

**Cached tokens still require verification at the resource server.** Never treat “the client obtained the token before the incident” as permanent authorization.

## 12. Sender-Constrained Tokens and Key-Bound Caching

With bearer tokens, anyone obtaining the token can use it at a valid audience until it expires or is revoked. Token caches must protect memory access, logs, dumps, synchronization, and connections to services.

**Sender-constrained access tokens** can mitigate replay:

- **mTLS certificate-bound tokens** (RFC 8705): access tokens bound to a client certificate. The resource server checks certificate binding per contract. Cache keys must bind to the active **certificate/key**; a token bound to certificate A will not work on connections using certificate B.
- **DPoP-bound tokens** (RFC 9449): tokens bound to a public key. When calling an API, the client creates a proof for the appropriate HTTP method/URI and token; the resource server validates proof and binding. Cache keys must include the **DPoP key**, never sharing tokens across processes/instances that do not hold the exact key.

DPoP proofs carry lifetimes and anti-replay fields. **Never cache a DPoP proof and reuse it like an access token.** You can cache an access token bound to a DPoP key, yet proofs must be freshly generated per **each request** according to specifications and server nonce/replay policies.

When API Gateway termination or service meshes alter TLS connections, explicitly design authentication boundaries per hop. Never assume a token bound to a TLS client on an earlier hop remains valid on a later hop.

## 13. Java/Spring Design and Operational Scenarios

### 13.1. Conceptual Token Client Configuration

```yaml
# Pseudoconfig, not a verbatim configuration for a specific Spring release.
oauthClient:
  registration: billing-to-ledger
  clientId: billing-prod
  tokenEndpoint: https://login.example.test/oauth2/token
  authenticationMethod: client_secret_basic
  grantType: client_credentials
  credentialReference: secret-manager://prod/billing/oauth
  resource: https://api.example.test/ledger
  expectedAudience: api://ledger
  scopes:
    - ledger:entry:create

tokenCache:
  type: local-memory
  refreshAheadFraction: 0.10
  maximumSafetyMarginSeconds: 60
  singleFlightPerKey: true
  tokenRequestTimeoutMillis: 3000
  maximumRetryAttempts: 2
  jitterEnabled: true
```

All field names above are **illustrative to describe the contract**, not default Spring Security settings. In Spring Security, you can organize `OAuth2AuthorizedClientManager` with providers supporting `client_credentials` or `refresh_token` where appropriate, plus an OAuth2-integrated HTTP client. Verify how your actual framework version identifies authorized clients, stores tokens, refreshes, and handles 401s before finalizing production configuration.

If a resource request uses URI `https://api.example.test/ledger` while the returned token carries `aud=api://ledger`, that mapping is **defined by AS/policy**, not an inherent property of JWTs.

### 13.2. Illustrative Numerical Example

Suppose Billing has 10 instances, each making 100 requests/second to Ledger. The AS issues tokens with a 600-second TTL, per-instance in-memory caching, and a 60-second margin.

- Calling the token endpoint on **every business request** yields 1,000 token issuances/second, defeating access token reuse.
- When each instance caches properly and refreshes roughly every 540 seconds, steady-state token issuances drop to roughly 10/540 ≈ 0.019 issuances/second **in a simple, steady scenario**.
- In practice, restarts, AS errors, multiple audiences/scopes/tenants, and jitter occur; never treat these illustrative numbers as SLAs or capacity guarantees.

During simultaneous service restarts, a “cold cache” causes many instances to request new tokens at once; startup jitter, backoff, and AS rate limits can dampen spikes. If the number of cache contexts grows large, cap cache size/TTL to avoid unbounded memory growth.

### 13.3. Client Secret Rotation Incident

A secret rotation leaves several replicas running with the old secret. Symptoms: some token requests fail with `invalid_client`, while replicas still holding cached access tokens continue calling Ledger successfully. Once cached tokens expire, failures spread.

Investigation sequence:

1. Compare credential versions across replicas without printing secret values.
2. Check token endpoint error codes and the timestamp errors began.
3. Inspect the secret distribution system, secret manager access permissions, and client authentication method.
4. Update replicas to the right credential and verify a new token request succeeds.
5. After verification, revoke the old credential per rotation procedures; review tokens issued during the suspected window.
6. Monitor `401`, `invalid_client` rates, and token refresh latencies, avoiding aggressive retry storms.

A cached access token **does not guarantee rotation succeeded**; you must verify the ability to acquire **new** tokens.

## 14. Cache and Refresh Testing Checklist

| Test | Condition | Expected Result |
| --- | --- | --- |
| T1 — Cache hit | Token within `usableUntil`, identical context | Reuses token, does not call AS |
| T2 — Cache miss | No token under corresponding key | Requests a new token with right audience/scope and caches it |
| T3 — Safe expiration | `now >= usableUntil` | Refreshes before token expires; never sends expired token |
| T4 — Different scope | Same client with `ledger:read` vs. `ledger:entry:create` | Two separate contexts/token entries per policy |
| T5 — Different audience | Ledger vs. Inventory | Never sends Ledger token to Inventory |
| T6 — Different tenant | Same client, different tenant | Never mixes tokens/identities across tenants |
| T7 — Concurrent requests | 100 concurrent requests hit cache miss on same key | Single-flight reduces token requests within the instance |
| T8 — Multiple replicas | Replicas expire around the same time | Jitter/backoff smooths load spikes; no refresh storm |
| T9 — `invalid_client` error | Secret or key revoked | Does not bypass AS or retry infinitely; reports error cleanly |
| T10 — 401 on old token | API rejects just-replaced token | Evicts exact old token; does not delete newly cached token |
| T11 — 403 insufficient scope | Token has right audience but lacks scope | Stops/checks policy; does not resolve via repeated refresh |
| T12 — Refresh token rotation | Two requests try to use old RT simultaneously | Only one refresh occurs; new RT stored atomically per system capability |
| T13 — AS unavailable | Cached token still valid vs. expired | Uses valid token per policy; fails closed once expired |
| T14 — Revoked JWT | JWT before `exp` yet flagged by revocation policy | Resource server rejects per actual mechanism |
| T15 — Opaque introspection | Introspection returns `active=false` | Resource server rejects; introspection cache does not retain stale active state past policy |
| T16 — DPoP/mTLS mismatch | Token bound to key A presented with key B | API rejects mismatched binding |
| T17 — Cache exposure | Enable HTTP debug, tracing, metrics | Never logs access tokens, refresh tokens, or client secrets |
| T18 — POST retry | Journal write request times out after backend processed it | Retries only if idempotency/business logic allows |

Tests should cover network errors between client and AS, token responses missing `access_token`/`token_type`, negative or tiny `expires_in`, cache key collisions, service restarts, and certificate changes. A cache that performs well can still be dangerous if it mixes audiences or leaks tokens.

## 15. Monitoring Effectiveness and Security

Track secret-free metrics:

- **Cache hit ratio** by service/cluster and cache type, never putting raw tokens in labels.
- **Token request rate**, latency, token endpoint errors, and single-flight wait duration.
- **Refresh storm**: concurrent refreshes per cache key; retried token requests.
- **`401 invalid_token`** and **`403 insufficient_scope`** broken down by API and route.
- **Credential rotation status** and count of replicas using permitted credential versions.
- **Remaining token lifetime** before sending requests; clock skew and expired-token rates.
- **Revocation/introspection cache freshness** if resource servers use introspection.

Log only minimal metadata such as trace ID, configured issuer, expected audience, non-sensitive client ID, cache hit/miss, refresh reason, rounded remaining lifetime, and request outcome. **Never log** access token values, refresh tokens, client assertions, secrets, private keys, or sensitive claim data. Never use tokens as Prometheus labels or expose cache debug keys on dashboards.

## 16. Summary of Principles and References

Effective token caching reduces AS load and latency without weakening authentication/authorization checks. A trustworthy design guarantees: **context-isolated cache keys**, **usability deadlines ahead of expiry**, **single-flight + jitter**, **refresh via the right grant**, **no infinite retries**, **distinguishing 401 from 403**, **protecting tokens as secrets**, and **resource servers always validating tokens at usage time**.

Specifically, in service-to-service calls using `client_credentials`, “refreshing an access token” normally means **requesting a new access token using workload credentials**; never confuse it with the **Refresh Token Grant**. In flows where the AS issues refresh tokens, handle rotation and safe state persistence. JWTs, opaque tokens, access tokens, and refresh tokens serve distinct verification purposes and storage boundaries.

Useful standards to consult during implementation:

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Section 4.4 Client Credentials, Section 6 Refreshing an Access Token, Section 5.1 token response.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transmitting access tokens over HTTP and `invalid_token` / `insufficient_scope` errors.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation requests per AS capabilities.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque tokens, `active` state, and metadata.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting tokens per target resource.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS authentication and certificate-bound tokens.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens and validating audiences/claims.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession for access tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting access/refresh tokens, rotation, and OAuth 2.0 best practices.
