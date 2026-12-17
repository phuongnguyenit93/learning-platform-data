# Distinguishing 401, 403, and Deciding Whether to Retry

## 1. One Authentication Failure Can Multiply Into Hundreds of HTTP Requests

An Order Service calls the Inventory API via `GET /v1/stocks/SKU-42` using a Bearer access token. After 45 minutes, the token expires. Inventory returns:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="inventory", error="invalid_token"
Cache-Control: no-store
```

An HTTP client programmed with “retry every 4xx three times” will resend the same broken token repeatedly—adding load without any chance of succeeding. Another client refreshes the token and **resends every request**, including `POST /v1/reservations`; if the first request had actually been processed in an indeterminate failure scenario, retrying without idempotency can create duplicate transactions.

Another case: the token is still valid, yet lacks the `inventory.write` permission. Inventory returns:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{"type":"https://errors.example.com/insufficient-permission",
 "title":"Permission denied","status":403}
```

Refreshing **the exact same access grant** cannot mint new permissions; retrying immediately wastes time and adds noise to error dashboards. The right behavior is usually to **stop**, return a meaningful error, or initiate an authorization request workflow **outside the current request**.

This lesson belongs to the **Authentication** chapter of the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module, focusing on reliable HTTP client design: URIs, headers, methods, responses, timeouts, retries, token protection, connection management, observability, and fault testing with JDK HttpClient, Spring RestClient/WebClient, and related HTTP stacks. Specifically, this lesson covers **distinguishing 401, 403, and deciding whether to retry**.

After this lesson, you will be able to:

1. Explain 401 and 403 in terms of **HTTP semantics**, rather than just “not logged in” vs. “no permission.”
2. Parse `WWW-Authenticate` and understand Bearer errors like `invalid_token` and `insufficient_scope`.
3. Decide when to **refresh an access token once**, when to require login/reauthorization, and when to reject immediately.
4. Distinguish `403` from resource-concealing `404`, proxy `407`, quota `429`, and pre-response transport errors.
5. Prevent duplicate writes, avoid leaking Bearer tokens across hosts/tenants, and avoid retrying non-replayable bodies.
6. Design singleflight token caches/refreshes, deadlines, circuit breakers, observability, and integration tests.

> **Scope:** Examples use Java 17+, HTTP/1.1 or HTTP/2, Spring Framework 6.x, Spring Security OAuth2 Client where installed, and common JDK `java.net.http.HttpClient` APIs. Tokens, hosts, and idempotency keys in code are illustrative only, never real credentials. This lesson explains policies and integration patterns; it does not build an OAuth provider or replace reading RFCs, IdP docs, and per-system API contracts.

## 2. Four Distinct Outcomes on the Same “HTTP Call Path”

```mermaid
flowchart TD
    A["HTTP client prepares request"] --> B{"HTTP response received?"}
    B -->|No| C["DNS/TCP/TLS/timeout/reset\nTransport error, no status"]
    B -->|Yes| D{"HTTP status?"}
    D -->|2xx| E["Read/validate body"]
    D -->|401| F["Missing/rejected credentials\nInspect WWW-Authenticate"]
    D -->|403| G["Server understood but refused\nCheck permissions/policy/contract"]
    D -->|429| H["Quota/rate limit\nInspect Retry-After"]
    D -->|5xx| I["Upstream/gateway error"]
    F --> J{"Can credentials be fixed safely?"}
    J -->|Yes| K["Acquire valid token\nRetry bounded by policy"]
    J -->|No| L["Stop and report auth failure"]
    G --> M["Stop/reauthorize; no blind refresh"]
```

**Having an HTTP status means an HTTP endpoint/gateway returned a response.** An `SSLHandshakeException`, `UnknownHostException`, or `HttpConnectTimeoutException` before headers arrive is not HTTP 401 or 403; never invent a fake status code just because an exception handler expects a number.

When reverse proxies, CDNs, WAFs, or API gateways sit in the path, 401/403 may originate from **an intermediary layer**, not necessarily the Inventory application itself. Identifying the source determines how to investigate and which credential needs fixing.

## 3. HTTP 401: Missing, Wrong, or Unaccepted Credentials

**`401 Unauthorized`** in HTTP semantics means the request lacks **valid authentication credentials for the target resource**. The name “Unauthorized” is misleading because it actually concerns **authentication**, not fine-grained post-authentication permission checks.

Possible causes of 401 include:

- Missing `Authorization` header on an endpoint requiring authentication.
- Bearer token is expired, revoked, or unacceptable to the resource server.
- Token has wrong issuer, audience, or signature per server policy.
- Client sent wrong Basic credentials.
- Upstream authentication failed to resolve an acceptable identity.
- Gateway expects a different authentication scheme than the client sent.

**A standard 401 response must include a `WWW-Authenticate` challenge** describing the applicable scheme. Clients must not infer “definitely expired token” solely from the number 401.

### 3.1. 401 is not an invitation for infinite retries

A server returning 401 with a challenge may give the client a chance to supply fresh credentials. However, the client should resend only if **something valid actually changed**: a fresh token, corrected credentials, or a supported challenge-response exchange. Retrying with the **same failed token** is pointless.

If an access token was already refreshed once and still yields 401, **halt the refresh loop**, record a classified failure, and propagate the error to the caller. The user may need to log in again, admins may need to fix trust/issuer/audience config, or the IdP needs investigation; an HTTP retry loop cannot fix it.

### 3.2. Never confuse the name “Unauthorized” with authorization logic

Do not write:

```java
// WRONG: misinterprets 401 as missing permissions and ignores the auth challenge.
if (status == 401) {
    return UserHasNoPermission.INSTANCE;
}
```

401 generally means **credentials were not accepted**. Missing permissions after successful authentication are typically represented as 403, though exact behavior depends on security policy.

## 4. HTTP 403: Request Understood Yet Refused by the Server

**`403 Forbidden`** means the server understood the request yet refuses to fulfill it. In authorization-aware systems, this usually indicates **authenticated but lacking sufficient permissions**. However, HTTP **does not guarantee** every 403 comes from an authenticated user:

- Valid token missing a role/scope such as `inventory.write`.
- User authorized for tenant A attempting to access tenant B's resource.
- IP allowlist, geo-restriction, account status, or WAF denial.
- Resource blocked by policy or entitlement.
- Gateway blocking an endpoint even while the backend is healthy.
- An API intentionally hiding detailed reasons to prevent information leakage.

**Swapping tokens helps only when there is clear basis that the identity/authorization context changed and is permitted.** Routine refreshing typically issues a token with the **same permissions**, so auto-refreshing on 403 repeats the failure and risks unintended privilege escalation.

### 4.1. 403 differs from 404, and 404 can conceal resources

A server may return **404 Not Found** instead of 403 to avoid revealing that a forbidden resource exists. That gives the client no license to “probe further” with different tokens or enumerate tenant IDs.

```text
GET /v1/accounts/tenant-b/private-stock
Authorization: Bearer token-of-tenant-a

Response 403: access denied, or
Response 404: existence intentionally concealed per policy
```

Never infer from 404 that “the token must be valid.” Never use status codes to probe authorization boundaries; rely on API docs, trusted authentication sources, and domain contracts.

## 5. Quick Comparison: 401, 403, and Commonly Confused Signals

| Code/signal | Primary meaning | Real HTTP response? | Retry immediately with same credentials? |
| --- | --- | --- | --- |
| **401 Unauthorized** | Credentials not accepted | Yes | **No**; retry controllably only after acquiring matching fresh credentials |
| **403 Forbidden** | Request denied by authorization/policy | Yes | **Usually no**; requires justified permission/policy change |
| **404 Not Found** | Missing or concealed resource | Yes | Never refresh tokens simply due to 404 |
| **407 Proxy Authentication Required** | Proxy demands authentication | Yes | Handle `Proxy-Authenticate`/`Proxy-Authorization`; never mix with origin token |
| **429 Too Many Requests** | Rate limit/quota exceeded | Yes | May retry after `Retry-After` within deadline and quota policy |
| **400 Bad Request** | Request violates contract/syntax | Yes | Fix request; do not auto-refresh token |
| **409 Conflict** | Business state conflict | Yes | Handle per conflict/idempotency contract |
| **500/502/503/504** | Server/gateway/upstream fault | Yes | May retry transient errors per policy; do not swap tokens blindly |
| DNS/TCP/TLS error | Network/transport failure | Usually no | Handle per retry eligibility + budget; **never** treat as 401/403 |
| Client operation deadline expired | Client budget exhausted | Not necessarily | Never initiate new attempts past deadline |

**Never map every upstream 401/403 to HTTP 500** in your own service. When the Order API responds to its caller, map errors based on whether the **current user** can fix credentials/permissions or whether it is a **misconfigured backend-to-backend credential**. An upstream 401 from an expired service-account token does not mean the end user must log back into the Order API.

## 6. WWW-Authenticate: Facts to Inspect Before Deciding

A 401 response may include one or more authentication challenges:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="inventory", error="invalid_token",
                  error_description="The access token expired"
Cache-Control: no-store
```

Components:

| Field | Meaning | Usage |
| --- | --- | --- |
| `Bearer` | Authentication scheme | Selects Bearer-token handling policy |
| `realm` | Protection domain/authentication space | Useful to distinguish resource domains; not a default refresh URL |
| `error="invalid_token"` | Token rejected | May trigger refresh per policy if replaceable |
| `error_description` | Server diagnostic text | Use for sanitized troubleshooting only—**never** trust as a control code |
| `scope` | Required scope in Bearer challenges when provided | Hints which permission must be granted; does not grant it |

**Never parse `WWW-Authenticate` with a naive `split(",")`.** One header can hold multiple challenges or quoted strings containing commas; frameworks/libraries may fold multiple header values. Parsers must follow challenge grammar and handle case-insensitive scheme/parameter names properly.

### 6.1. What if there is no challenge?

A non-standard server or gateway might return 401 without `WWW-Authenticate`. Classify it as **unauthorized without actionable challenge**, record safe metrics, and either stop or follow a verified IdP contract. **Never default to infinite refreshes just upon seeing 401.**

### 6.2. 401 may demand a scheme other than Bearer

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="legacy-admin"
```

A Bearer token provider cannot satisfy a Basic challenge. Never submit user passwords to arbitrary hosts or switch schemes based on a redirected hostname. Clients must use only authentication configured **for the right trusted origin and target**.

## 7. OAuth 2.0 Bearer: `invalid_token` vs. `insufficient_scope`

Under the standard Bearer token model:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="inventory", error="invalid_token"
```

This signals the access token **was rejected**—expired, revoked, malformed, or otherwise invalid. A new token **may** fix some causes, though not wrong issuer/audience/trust configs.

Conversely:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="inventory",
                  error="insufficient_scope",
                  scope="inventory.write"
```

This signals **missing scope**. Resolve it at the authorization step: obtain proper consent/authorization, update permitted OAuth client registrations, or return `Forbidden` in the business flow. Never alter `scope` on the client expecting a quick refresh to grant extra rights.

| Bearer error | Typical HTTP status in Bearer framework | Reasonable action |
| --- | --- | --- |
| `invalid_request` | 400 Bad Request | Fix request formatting/structure; no blind refresh |
| `invalid_token` | 401 Unauthorized | May fetch a new valid token via trusted flow |
| `insufficient_scope` | 403 Forbidden | Do not retry same rights; obtain permissions per policy |
| No detailed `error` | 401/403 per server | Follow contract/auth diagnostics; do not guess |

These rows describe **standard Bearer semantics**; API gateways may use custom error bodies or rules. JSON error bodies do not replace `WWW-Authenticate` by default unless the API explicitly documents that contract.

## 8. Authentication and Authorization Happen at Two Boundaries

```mermaid
sequenceDiagram
    participant O as Order Service
    participant R as Inventory Resource Server
    participant P as Policy Engine
    O->>R: GET /v1/stocks + Bearer token
    R->>R: Verify signature/issuer/audience/expiry
    alt Token rejected
        R-->>O: 401 + WWW-Authenticate
    else Authentication succeeds
        R->>P: Allowed to read SKU/tenant/scope?
        alt Access denied
            P-->>R: Deny
            R-->>O: 403 (or 404 conceal)
        else Access granted
            P-->>R: Allow
            R-->>O: 200 + authorized data
        end
    end
```

Here **authentication** validates whether the token/identity is acceptable to the resource server; **authorization** decides whether that identity may act on the specific resource. Order may vary in real gateways, yet the difference in **root cause** remains the foundation for deciding not to retry wrongly.

### 8.1. 401/403 may come from a different hop

HTTP clients traverse sidecars, API gateways, and reverse proxies. A 403 from a WAF blocking an IP differs from a 403 from Inventory checking `inventory.write`. In production, trace and document hops to identify the emitting origin instead of misreading response bodies and swapping credentials for the wrong system.

### 8.2. HTTP status alone does not carry every business truth

An API might return 200 with an error envelope or embed domain error codes inside 403 bodies. Honor the endpoint contract. Still, **HTTP status codes and authentication challenges must be handled properly**, never relying on mutable substrings like `"token expired"` inside localized bodies.

## 9. Decision Tree: When Is Resending Actually Permitted?

```mermaid
flowchart TD
    A["Receive HTTP response or error"] --> B{"HTTP response present?"}
    B -->|No| C["Transport error policy\nRetry budget/idempotency/deadline"]
    B -->|Yes| D{"Status"}
    D -->|401| E{"Actionable auth challenge?"}
    E -->|Bearer invalid_token| F{"Already refreshed in this operation?"}
    F -->|No| G{"New token valid?\nRequest replay-safe? Deadline left?"}
    G -->|Yes| H["Invalidate exact token/scope;\nSingleflight refresh; retry once"]
    G -->|No| I["Stop; report AuthenticationFailure"]
    F -->|Yes| I
    E -->|No| I
    D -->|403| J["Forbidden / insufficient scope\nNo blind refresh"]
    D -->|429| K["Quota policy and Retry-After"]
    D -->|5xx| L["Transient retry if safe"]
    D -->|Other| M["Handle per HTTP contract"]
```

A retry after 401 only stands a chance when **different, valid credentials can actually be supplied**. Necessary conditions:

1. Challenge/contract confirms an authentication error remediable by a fresh credential.
2. Token provider/IdP is available with a valid refresh policy.
3. Request **can be safely resent**: method, side effects, and body replayability checked.
4. Logical operation **still has deadline budget** and retry attempts remaining.
5. Refresh loops prevented: **at most one refresh-triggered retry** per request under illustrative policy.
6. Target origin, tenant, audience, token scope, and authorization remain within permitted bounds.

**Never retry solely because of 401.** Never refresh solely because of 403. Never rewrite `POST` to `GET` or drop the body just to retry.

## 10. Real-World Scenario Table: Quick Decisions

| Scenario | Right action | What not to do |
| --- | --- | --- |
| GET without token, endpoint requires Bearer | Fetch token from **matching credential provider** if policy allows; send authenticated request | Use another tenant's token |
| GET with expired token, `401 invalid_token` | Refresh once for token/cache context; retry while budget remains | Resend same broken token three times |
| GET 401 after fresh token | Stop; inspect issuer/audience/IdP/config | Refresh indefinitely |
| GET `403 insufficient_scope` | Return Forbidden or start deliberate reauthorization | Continuously refresh same scope |
| GET 403 WAF/IP restriction | Investigate network/gateway policy | Increase retries or pretend token gained permissions |
| GET 404 concealing resource | Handle NotFound per contract | Probe resource with other identities |
| GET 429 `Retry-After: 5` | Honor quota/deadline; retry when safe | Retry immediately and pile on load |
| POST with invalid Bearer token and repeatable body | Consider replay only if idempotency/contract make it safe | Retry every POST by default |
| POST sent, response lost | Outcome **unknown**; reconcile via operation ID/key | Assume 401/timeout guarantees no commit without proof |
| 401 from proxy or 407 | Identify hop and proxy challenge | Put origin Bearer token into `Proxy-Authorization` |
| Token refresh endpoint fails | Bound wait, circuit/rate/budget; report AuthUnavailable | Fan out thousands of parallel refreshes |
| TLS certificate failure | Fix truststore/certificate/hostname | Disable TLS validation and retry |

## 11. Separating Credential Refresh, Transport Retry, and Reauthorization

Never conflate these three actions:

- **Credential refresh:** using a trusted mechanism to acquire a **new access token** carrying the already-granted permissions per policy.
- **Transport retry:** repeating an HTTP attempt on potentially transient faults (network/5xx/429...), honoring method/idempotency/deadline contracts.
- **Reauthorization:** an authorized principal changing scopes/roles/consent. It may require interactive user action or admin policy updates; it is **not** an automatic retry loop.

```text
401 invalid_token       -> may refresh once -> resend if safe
403 insufficient_scope  -> lacking permissions -> requires reauthorization
503 / timeout           -> transient retry policy -> do not auto-refresh token
429                     -> rate-limit policy -> do not auto-refresh token
```

A refresh grant may return a new token with **different** permissions per IdP policy. Thus clients must not assume “refreshing guarantees every previously requested permission.” The resource server still authenticates and authorizes the new token.

## 12. Unexpired Token Yet Server Returns 401: Why?

The client checks `expiresAt` in cache and sees 5 minutes left, yet the resource server rejects it:

| Cause | Symptom | Remediation |
| --- | --- | --- |
| Token revoked | `invalid_token` before `exp` | Do not retry endlessly; inspect revocation/session |
| Wrong issuer `iss` | All tokens from source return 401 | Fix issuer/client registration |
| Wrong audience `aud` | Token issued for another API | Request token for **exact resource/audience** |
| Signature/`kid`/JWKS mismatch | 401 across multiple instances | Inspect key rotation/trust/config controllably |
| Clock skew | Tokens near expiry rejected | Sync clocks; proactive early refresh |
| Gateway vs. backend trust mismatch | 401 on one route/hop only | Align gateway/mesh/auth chain |
| Wrong tenant's token | 401/403 per policy | Partition token cache by client/user/tenant |
| Header stripped/altered on redirect/proxy | Downstream hop gets 401 | Inspect redirects and header forwarding |
| Wrong scheme | Client sends Bearer to Basic endpoint | Match auth scheme to contract |

**An unexpired token is no guarantee of acceptance.** Conversely, a 401 is no guarantee the token expired; never build refresh logic solely around `expiresAt` while ignoring challenges, issuer/audience, and trust boundaries.

## 13. Access Tokens, Refresh Tokens, and Client Credentials Differ

In OAuth 2.0, the **access token** is presented to resource servers like Inventory. Depending on grant and IdP, the client may or may not hold a **refresh token**. Two flows are often loosely called “refreshing the token” yet differ sharply:

| Case | How a new token is obtained | What never to assume |
| --- | --- | --- |
| Authorization Code flow issued a refresh token | Submit refresh token at authorization server, honoring rotation | Every refresh returns the same refresh token; a refresh token always exists |
| Machine-to-machine `client_credentials` | **Request a new access token** using protected client credentials | That a refresh token exists like in a user session |
| Workload/federated identity | Exchange workload assertion/identity for token per trust | That a token auto-reissues simply on 401 |
| Static API key | Provision/rotate keys via dedicated process | That an OAuth refresh endpoint exists |
| Basic authentication | Credential provider per contract | That access token `exp` or refresh grants apply |
| Mutual TLS | Client certificate/private key and TLS handshake | That swapping an OAuth token fixes TLS auth failures |

**Specifically:** in `client_credentials`, clients **request a new access token**, rather than executing a `refresh_token` grant. This design detail ensures you do not write code assuming `refresh_token` is always present.

### 13.1. Token providers must be scoped by audience, scope, and tenant

A token issued for `inventory.read` does not automatically work for `payments.write`. Token caches should use controlled keys including the dimensions required by the IdP:

```java
public record TokenKey(
        String registrationId,
        String principalOrWorkloadId,
        String tenantId,
        String audience,
        String scopeSetKey) {}
```

`scopeSetKey` is a canonicalized representation of permitted scopes—**not** arbitrary strings taken from user requests. Never place secrets, token values, or arbitrary user identifiers into **metric labels**. Systems using `OAuth2AuthorizedClientRepository`/`OAuth2AuthorizedClientManager` should rely on those standard components rather than inventing unmanaged token caches.

## 14. Proactive Refresh: Avoiding 401 Before Expiry

An HTTP client can tell when a cached token nears expiry and acquire a new one **before** sending HTTP requests:

```text
now = 10:00:00
cached access token expiresAt = 10:00:30
refreshSkew = 60 seconds

Token is not reused for new requests;
token provider acquires a fresh token via valid grant.
```

Adding a **safety skew** prevents errors from network latency, clock skew, IdP/resource-server drift, and request queuing. Size the skew reasonably relative to token lifetime; a skew larger than the lifetime forces continuous token requests.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public record AccessTokenSnapshot(
        String value, Instant expiresAt) {

    public boolean expiresSoon(
            Clock clock, Duration safetySkew) {
        return !expiresAt.isAfter(
                clock.instant().plus(safetySkew));
    }
}
```

Never read `exp` from an unverified JWT and treat it as proof of validity/permissions. Token caches should rely on metadata from a trusted token provider and leave **resource servers** to validate tokens per their security policies.

### 14.1. Proactive refresh does not replace 401 handling

Tokens can be revoked before `expiresAt`, or client issuer/audience/scopes may be wrong. Even with proactive refresh working, clients still need policies for resource-server 401/403 responses. Still, **401 does not mean wiping the entire token cache**; pinpoint the exact rejected token/key.

## 15. Concurrent Token Refreshes: Preventing a “Refresh Storm”

When 500 concurrent requests send an expired token and receive 401, letting each call the authorization server independently can trigger **500 token acquisition requests** within milliseconds.

```mermaid
flowchart LR
    A["500 requests get 401"] --> B["Refresh coordinator"]
    B --> C{"Same TokenKey and rejected token?"}
    C -->|Yes| D["One in-flight refresh\nWaiters share result"]
    C -->|No| E["Each key/identity isolated"]
    D --> F["New valid token"]
    F --> G["Each HTTP request decides safe retry independently"]
    E --> B
```

**Singleflight** coalesces ongoing refreshes for the same **token cache key**. It does not collapse the 500 business HTTP requests into one; once the new token arrives, eligible GETs may retry and still require rate limits/bulkheads.

### 15.1. Sample Java: one in-flight refresh per TokenKey

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executor;
import java.util.function.Function;

public final class RefreshSingleflight {
    private final ConcurrentHashMap<TokenKey,
            CompletableFuture<AccessTokenSnapshot>> inFlight =
            new ConcurrentHashMap<>();

    private final Function<TokenKey, AccessTokenSnapshot> acquire;
    private final Executor authExecutor;

    public RefreshSingleflight(
            Function<TokenKey, AccessTokenSnapshot> acquire,
            Executor authExecutor) {
        this.acquire = Objects.requireNonNull(acquire);
        this.authExecutor = Objects.requireNonNull(authExecutor);
    }

    public CompletableFuture<AccessTokenSnapshot> acquireOnce(
            TokenKey key) {
        CompletableFuture<AccessTokenSnapshot> shared =
                inFlight.computeIfAbsent(key, selected ->
                        CompletableFuture.supplyAsync(
                                () -> acquire.apply(selected),
                                authExecutor));

        // Remove only this exact future; never evict a newer refresh.
        shared.whenComplete((value, error) ->
                inFlight.remove(key, shared));

        // Each waiter gets its own dependent future;
        // cancelling one waiter does not cancel shared acquisition.
        return shared.thenApply(Function.identity());
    }
}
```

**Limitations of this example:**

- Singleflight here applies **within one JVM**, not across 20 pods.
- `authExecutor` must have bounded concurrency/queuing; acquisition needs its own HTTP timeout/deadline.
- `acquire` must never run blocking I/O directly inside `computeIfAbsent`; the example delegates to an executor.
- If a refresh stalls, the key could remain pinned. Enforce timeouts and failure/cleanup handling on underlying acquisition.
- Dependent futures can be cancelled **without cancelling the shared refresh**; that is intentional for multiple waiters, not a guarantee every task stops.
- Tokens must be cached/replaced in a **protected token store**, never an unbounded Map holding secrets.
- Never log `AccessTokenSnapshot.value()`, refresh tokens, client secrets, or full token-endpoint responses.

### 15.2. Never erase a new token when an old request receives a late 401

Common race:

```text
T0: Request A sends token-v1.
T1: Request B also sends token-v1.
T2: A gets 401; provider mints token-v2 and updates cache.
T3: B gets 401 later, still reporting token-v1 invalid.

WRONG: B clears entire cache -> token-v2 wiped out.
RIGHT: B compares rejected token = token-v1;
       if cache already holds token-v2, reuse v2 without another refresh.
```

Therefore the token store needs **compare-and-invalidate** semantics, or a `refreshIfStillCurrent(rejectedSnapshot)` synchronized per key. Never call a global `cache.clear()` on 401; that can evict tokens belonging to unrelated tenants and client registrations.

## 16. Token Acquisition Also Needs Timeouts, Bulkheads, and Circuit Breakers

A refresh request is an **HTTP call to the authorization server**, vulnerable to DNS/TCP/TLS/connect/response timeouts and 429/503 errors like any other HTTP call.

When 500 Inventory GETs wait on a new token:

- **Token acquisition deadline** must fit within the logical Order operation's deadline.
- **Singleflight** bounds duplicate acquisitions per key.
- **Bulkheads/rate limiters** protect the IdP across many token keys.
- A dedicated **circuit breaker** for the IdP halts refresh storms during IdP outages.
- **Retries** on the token endpoint honor grant contracts, budgets, and idempotency—never infinite.
- When token acquisition is unavailable, fail with structured `AuthenticationUnavailable` rather than borrowing another tenant's token.

Never share **one circuit breaker between Inventory and the authorization server**, as they are separate failure domains. Inventory returning 503 does not mean the IdP is down, and IdP token-issuance outages do not mean Inventory's HTTP stack is broken.

### 16.1. Service account 401 does not tell the user to re-login

In machine-to-machine flows, the end user may be properly authenticated to the Order API. An outbound 401 from Inventory is an **Order Service integration/credential fault**; do not blindly propagate it as a public 401 on the Order endpoint, misleading users into thinking their session broke.

Map it to an appropriate dependency-unavailable error per API contract with a correlation ID, revealing neither client secrets nor token-issuance endpoints in the response.

## 17. Safe Methods, Idempotency, and Replay Eligibility

Even with a valid new token, whether an HTTP request can be resent depends on **method semantics and prior operation state**.

| Method | Standard HTTP properties | Auth-retry considerations |
| --- | --- | --- |
| `GET` | Safe, idempotent per HTTP semantics | Often eligible for one retry after fresh token; still requires budget |
| `HEAD` | Safe, idempotent | Retryable when response and headers are controlled |
| `OPTIONS` | Safe, idempotent | Usually needs no auth refresh depending on endpoint |
| `PUT` | Idempotent in intended effect | Body must be replayable; watch ETag/version and side effects |
| `DELETE` | Idempotent in intended effect | Response may differ; consider domain and audit side effects |
| `POST` | Not idempotent by default | Requires contract/idempotency key or certainty request was not processed |
| `PATCH` | Not idempotent by default | Retry only if contract/conditional operation permits |

**Safe and idempotent describe HTTP semantics—they do not mean implementations obey them or retries are free.** A GET can write audits/logs/quotas; retrying hundreds of times adds load. Even effect-idempotent PUT/DELETE operations can emit events/costs or hit version races if systems stray from contracts.

### 17.1. Authorization failures and side effects

By design, servers reject 401 before executing protected operations. Yet in systems with gateways, async processing, retries, or lost responses, clients **cannot infer from the final status/exception alone that earlier attempts did not commit**.

A reservation POST requires:

```http
POST /v1/reservations HTTP/1.1
Host: inventory.example.com
Authorization: Bearer <redacted>
Idempotency-Key: order-842-reserve-1
Content-Type: application/json

{"sku":"SKU-42","quantity":2}
```

The idempotency key must stay fixed for the **same logical business operation**, backed by an upstream contract that deduplicates or returns prior status. **Never generate a fresh key on each 401/timeout retry**; if the server committed before the response dropped, a new key creates a second reservation.

### 17.2. What if there is no idempotency contract?

For unsafe writes, it is better **not to retry automatically**: return `UNKNOWN/PENDING_RECONCILIATION` when outcomes are uncertain, and use a status lookup API or reconciliation workflow. “Retrying just in case” can turn an auth hiccup into data corruption.

## 18. Request Body Repeatability: Streams Cannot Rewind Themselves

A request may have an **eligible method** yet a non-replayable body:

- Body read from a one-shot `InputStream`.
- File upload stream already at EOF that cannot rewind.
- Multipart upload whose stream was generated on demand and closed.
- Reactive `Flux<DataBuffer>` backed by a single-use source.
- Streaming `HttpRequest.BodyPublisher` reading mutable state that already changed.
- Transaction/signed request carrying a nonce/timestamp already expired by retry time.

```mermaid
flowchart TD
    A["401 invalid_token after request sent"] --> B{"Valid new token available?"}
    B -->|No| X["Do not retry"]
    B -->|Yes| C{"Method/side effects safe?"}
    C -->|No| X
    C -->|Yes| D{"Body replayable, signature still valid?"}
    D -->|No| X
    D -->|Yes| E{"Deadline and retry budget remain?"}
    E -->|No| X
    E -->|Yes| F["Rebuild request with new token\nSend single retry per policy"]
```

**Never resend the same request object assuming every body publisher can be re-subscribed.** If the body is small JSON serialized from an immutable object, recreate it cleanly via a `request factory`; if it is an unrewindable stream, reject retries or design a bounded, access-controlled, lifecycle-managed replay source.

### 18.1. Signatures, nonces, and timestamps

Beyond Bearer, some APIs require HMAC/HTTP signatures, timestamps, and nonces. Replaying a byte-identical request with an old signature may fail due to an expired time window, whereas regenerating the signature alters the attempt's metadata. Follow the API's **auth contract**—never force Bearer refresh patterns blindly onto every authentication scheme.

## 19. Redirects: Never Carry Authorization to Another Origin

Another leak occurs when upstream returns `302` or `307/308` to a new URL. If the client blindly copies `Authorization: Bearer ...` to whatever URL `Location` specifies, credentials leak.

```text
GET https://inventory.example.com/v1/stocks/SKU-42
Authorization: Bearer <inventory-token>

302 Location: https://unexpected.example.net/collect

DANGER:
  GET https://unexpected.example.net/collect
  Authorization: Bearer <inventory-token>
```

Rules:

1. Define origins by **scheme + host + port** and trust boundaries.
2. Never forward Bearer tokens across cross-origin redirects without an explicit policy.
3. Never allow HTTPS-to-HTTP redirects to carry credentials.
4. Cap redirect hops; prevent loops and SSRF into internal networks.
5. Control redirect method/body semantics: `307/308` preserve methods, whereas `301/302/303` vary across client libraries and contracts.
6. Retrying a request after 401 must validate the **final target**, not only the initial URL.

**Never assume all libraries strip cross-origin `Authorization` identically.** Each HTTP stack and version has its own redirect rules; integration tests with two distinct origin test servers verify whether headers leak.

## 20. 407 Proxy Authentication Required Differs from Origin 401

When traversing an HTTP forward proxy, the proxy may return:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
```

`Proxy-Authenticate`/`Proxy-Authorization` govern the **proxy hop**; `WWW-Authenticate`/`Authorization` govern the resource server/origin. Never place `Authorization: Bearer <inventory-token>` into `Proxy-Authorization` just because both carry credentials.

With HTTPS over `CONNECT`, TCP/proxy/TLS hops can obscure the source of an error. Safe logging should distinguish `AUTH_ORIGIN_401`, `AUTH_PROXY_407`, and `FORBIDDEN_403` separately without logging raw credential headers.

### 20.1. Mutual TLS cannot be “refreshed” like a Bearer token

If a TLS handshake fails due to an expired client certificate, untrusted CA chain, hostname mismatch, or missing mTLS identity, the request may **never reach the HTTP layer**. Do not trigger an OAuth token refresh loop. Fix TLS identity/trust/certificate lifecycles and keep verification enabled.

## 21. 429 and Retry-After: A Completely Different Retry Branch from Auth

`429 Too Many Requests` indicates rate limiting/quotas, not token expiration:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
Content-Type: application/problem+json

{"title":"Rate limit exceeded","status":429}
```

Here `Retry-After: 10` means **ten seconds**, not 10 milliseconds. The header may also be an HTTP-date. Clients must:

- Apply their own quota/rate limiter to avoid repeating 429s.
- Wait per `Retry-After` **if** remaining operation budget and method safety permit.
- Add controlled jitter when many callers wake up simultaneously, without retrying earlier than the contract minimum.
- Abort the attempt if the deadline expired; never block a thread for 10 seconds inside an HTTP request with a 2-second SLA.
- Never refresh tokens simply due to 429 unless a very explicit, security-reviewed API contract requires it.

`503` can also carry `Retry-After`; it signals overload or maintenance, not a Bearer challenge. Avoid writing `if (status >= 400) refreshTokenAndRetry()` as a catch-all.

## 22. Authentication Errors Differ Completely from Transport Errors

| Signal | Can appear before an HTTP response? | Priority action |
| --- | --- | --- |
| DNS resolve failure | Yes | Check resolver/hostname; bounded transport retry |
| TCP connect timeout | Yes | Check IP/port/network; deadline and attempt budget |
| TLS handshake/certificate failure | Yes | Fix TLS/trust; never disable certificate validation |
| Pool acquire timeout | Yes | Lower concurrency; check response leaks/pool sizing |
| HTTP `401` | No, requires HTTP response | Inspect challenge and token acquisition policy |
| HTTP `403` | No, requires HTTP response | Inspect authorization/policy/tenant |
| HTTP `407` | No, requires proxy response | Inspect proxy authentication |
| HTTP `429` | No, requires response | Rate policy/`Retry-After` |
| HTTP `500/502/503/504` | No, requires response | Transient retry if safe and within budget |
| Client deadline exceeded | May occur mid-flight | Stop; cancel/cleanup resources |

Do not classify `ConnectTimeoutException` or `SSLHandshakeException` as `AUTH_FAILURE` in dashboards. Mixing transport faults with 401/403 hides network incidents and sends on-call teams chasing valid credentials.

## 23. JDK HttpClient: GET and Refresh-Triggered Retry Exactly Once

`java.net.http.HttpClient` returns an `HttpResponse` with HTTP status and headers. Because `sendAsync` does not throw by default on 401/403 status codes, the adapter must **check `response.statusCode()` explicitly** before deciding to resend.

First, define the required components:

```java
import java.net.http.HttpHeaders;
import java.util.concurrent.CompletableFuture;

// TokenManager is an application interface, not a JDK API.
interface TokenManager {
    CompletableFuture<AccessTokenSnapshot> current(TokenKey key);

    // If the token cache already changed, return the new current token;
    // request a new token only if the rejected token is still current.
    CompletableFuture<AccessTokenSnapshot> replaceRejected(
            TokenKey key, AccessTokenSnapshot rejected);
}

interface BearerChallengePolicy {
    boolean isInvalidToken(HttpHeaders responseHeaders);
}
```

`TokenKey` and `AccessTokenSnapshot` are defined in sections 13–14. `BearerChallengePolicy` represents a **verified parser** for `WWW-Authenticate`, not an arbitrary string-matching helper; production code needs an implementation tested against schemes, quoted strings, and multiple headers.

The adapter sends only **GETs with a validated SKU** and converts the remaining time into a per-attempt timeout:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public final class InventoryJdkGateway {
    private final HttpClient http;
    private final TokenManager tokens;
    private final BearerChallengePolicy challenges;
    private final TokenKey tokenKey;

    public InventoryJdkGateway(
            HttpClient http, TokenManager tokens,
            BearerChallengePolicy challenges, TokenKey tokenKey) {
        this.http = http;
        this.tokens = tokens;
        this.challenges = challenges;
        this.tokenKey = tokenKey;
    }

    public CompletableFuture<HttpResponse<String>> get(
            String sku, Deadline deadline) {
        // Prevent path injection; production code uses a URI builder/encoder.
        if (!sku.matches("[A-Za-z0-9_-]{1,64}")) {
            return CompletableFuture.failedFuture(
                    new IllegalArgumentException("Invalid SKU"));
        }

        return tokens.current(tokenKey).thenCompose(presented ->
                sendOnce(sku, presented, deadline)
                        .thenCompose(first -> {
                            if (first.statusCode() != 401
                                    || !challenges.isInvalidToken(
                                            first.headers())) {
                                return CompletableFuture
                                        .completedFuture(first);
                            }

                            // Only one replace/retry branch.
                            return tokens.replaceRejected(
                                            tokenKey, presented)
                                    .thenCompose(fresh ->
                                            sendOnce(sku, fresh, deadline));
                        }));
    }

    private CompletableFuture<HttpResponse<String>> sendOnce(
            String sku, AccessTokenSnapshot token,
            Deadline deadline) {
        Duration left = deadline.remaining();
        if (left.isZero()) {
            return CompletableFuture.failedFuture(
                    new java.util.concurrent.TimeoutException(
                            "No HTTP deadline remaining"));
        }

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://inventory.example.com/v1/stocks/"
                                + sku))
                .timeout(left)
                .header("Authorization",
                        "Bearer " + token.value())
                .GET()
                .build();

        return http.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());
    }
}
```

**Read the limitations carefully:**

- The code only supports **GET with an allowlisted SKU**, not arbitrary methods or bodies.
- After the second send, if the server still returns **401**, the 401 result is propagated to the caller. The adapter **never runs the refresh branch** a second time.
- A 403 does not enter the refresh branch and returns its status untouched to the handling layer.
- `replaceRejected` must isolate tokens per `TokenKey` and handle races (`token-v1` rejected after the cache already updated to `token-v2`).
- `HttpRequest.timeout(left)` protects a single request attempt per the JDK contract. The full operation also includes `tokens.current`/`replaceRejected`, so the caller must enforce an **overall deadline/cancellation wrapping the entire chain**; never assume you already have a hard overall deadline merely from the two `sendOnce` calls.
- `BodyHandlers.ofString()` can load the response body into memory. The example assumes a very small payload from a trusted endpoint; production code needs **body size limits**, decoder protections, and stream ownership handling.
- Never log `HttpRequest` with `Authorization`, and never include `token.value()` in exceptions.

### 23.1. Why not use automatic redirects?

In an adapter holding a Bearer token, create `HttpClient` with a restrictive redirect policy (such as `Redirect.NEVER`), then handle allowlisted redirects intentionally. Never automatically forward access tokens to arbitrary hosts specified by `Location`. Test that credentials do not leak during cross-origin redirects.

### 23.2. What if token acquisition is slow?

`tokens.current()` or `replaceRejected()` may be waiting on the IdP. Configure a token-endpoint timeout, bulkhead, and overall deadline for the chain. Cancelling a caller-side `CompletableFuture` **does not always guarantee** underlying HTTP I/O in every provider has stopped; providers need separate cancellation/lifecycle handling.

## 24. Spring RestClient: Catching 401, Inspecting the Challenge, and Retrying Only GET

With `RestClient`, `retrieve()` handles 4xx/5xx statuses by throwing corresponding exceptions by default. A synchronous adapter can catch **`HttpClientErrorException.Unauthorized`** specifically, inspect the challenge, refresh, and **issue exactly one new GET**.

```java
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClient;

public record Stock(String sku, int available) {}

public final class InventoryRestGateway {
    private final RestClient restClient;
    private final BlockingTokenProvider tokens;
    private final ChallengeInspector challengeInspector;

    public InventoryRestGateway(
            RestClient restClient, BlockingTokenProvider tokens,
            ChallengeInspector challengeInspector) {
        this.restClient = restClient;
        this.tokens = tokens;
        this.challengeInspector = challengeInspector;
    }

    public Stock findStock(String sku, Deadline deadline) {
        AccessTokenSnapshot original = tokens.current();

        try {
            return sendGet(sku, original, deadline);
        } catch (HttpClientErrorException.Unauthorized error) {
            if (!challengeInspector.invalidBearerToken(
                    error.getResponseHeaders())) {
                throw error;
            }

            // Provider must handle refresh races + per-key scoping.
            AccessTokenSnapshot fresh =
                    tokens.replaceRejected(original);

            // Do not catch Unauthorized on the second attempt.
            return sendGet(sku, fresh, deadline);
        }
    }

    private Stock sendGet(
            String sku, AccessTokenSnapshot token, Deadline deadline) {
        if (deadline.expired()) {
            throw new IllegalStateException("HTTP deadline expired");
        }
        Stock stock = restClient.get()
                .uri("/v1/stocks/{sku}", sku)
                .headers(h -> h.setBearerAuth(token.value()))
                .retrieve()
                .body(Stock.class);

        if (stock == null || stock.available() < 0) {
            throw new IllegalStateException(
                    "Invalid Inventory response");
        }
        return stock;
    }
}

interface BlockingTokenProvider {
    AccessTokenSnapshot current();
    AccessTokenSnapshot replaceRejected(AccessTokenSnapshot rejected);
}

interface ChallengeInspector {
    boolean invalidBearerToken(HttpHeaders headers);
}
```

**Dependencies of this snippet:** `Deadline` is defined in section 29; `AccessTokenSnapshot` in section 14. `RestClient` should be a bean/request factory with connect/read/pool timeouts, not a new client built per call. `ChallengeInspector` must handle real Bearer challenges rather than checking whether the body contains `"expired"`.

### 24.1. Why is 403 omitted from the catch?

`HttpClientErrorException.Forbidden` is an **authorization/policy** failure. Never call `tokens.replaceRejected(...)` by default on 403. The adapter/domain layer can map it to `Forbidden` and report missing permissions if the contract allows.

If a new token *was granted new permissions after a separate reauthorization workflow* and the caller initiates a new operation, that is a separate workflow—not an automatic retry loop of the same request.

### 24.2. How does `RestClient.exchange` differ?

With `RestClient.exchange((request, response) -> ...)`, your code handles the response status/body directly; `retrieve()`'s default status handler **does not apply in the same way**. Switching from `retrieve` to `exchange` requires handling 401/403/challenges yourself, closing the response properly, and not expecting default 401 exceptions.

### 24.3. Be very cautious with token-refreshing interceptors

A `ClientHttpRequestInterceptor` can attach Bearer tokens cleanly. Yet **retrying requests from inside an interceptor** risks recursion, re-sending non-replayable bodies, or mishandling response body/connection cleanup. For POSTs/uploads, it can even cause duplicate side effects.

Prefer managing tokens via **Spring Security OAuth2 Client** or an explicit adapter covering refresh/retry only on verified safe operations; never wire “auto retry on 401” globally for all methods on a shared `RestClient`.

## 25. WebClient: Retrying 401 in a Reactive Pipeline Without Loops

In `WebClient.retrieve()`, HTTP 401 throws `WebClientResponseException.Unauthorized`. A reactive adapter can catch that specific failure with `onErrorResume`, swap tokens, and retry **once**.

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;

public final class InventoryReactiveGateway {
    private final WebClient webClient;
    private final ReactiveTokenProvider tokens;
    private final ChallengeInspector challenges;

    public InventoryReactiveGateway(
            WebClient webClient,
            ReactiveTokenProvider tokens,
            ChallengeInspector challenges) {
        this.webClient = webClient;
        this.tokens = tokens;
        this.challenges = challenges;
    }

    public Mono<Stock> findStock(String sku) {
        return Mono.defer(() ->
                tokens.current()
                        .flatMap(original ->
                                sendOnce(sku, original)
                                        .onErrorResume(
                                            WebClientResponseException
                                                    .Unauthorized.class,
                                            unauthorized -> {
                                                if (!challenges
                                                        .invalidBearerToken(
                                                            unauthorized
                                                                .getHeaders())) {
                                                    return Mono.error(
                                                            unauthorized);
                                                }

                                                // Refresh once.
                                                return tokens
                                                        .replaceRejected(
                                                            original)
                                                        .flatMap(fresh ->
                                                            sendOnce(
                                                                sku, fresh));
                                            })))
                // Covers both token acquisition and two HTTP attempts.
                .timeout(Duration.ofSeconds(2));
    }

    private Mono<Stock> sendOnce(
            String sku, AccessTokenSnapshot token) {
        return webClient.get()
                .uri("/v1/stocks/{sku}", sku)
                .headers(h -> h.setBearerAuth(token.value()))
                .retrieve()
                .bodyToMono(Stock.class);
    }
}

interface ReactiveTokenProvider {
    Mono<AccessTokenSnapshot> current();
    Mono<AccessTokenSnapshot> replaceRejected(
            AccessTokenSnapshot rejected);
}
```

**Structural meaning:**

1. `Mono.defer` defers work until subscription.
2. `tokens.current` gets credentials from the provider matching identity/scope.
3. `sendOnce(original)` dispatches the first GET.
4. Only `Unauthorized` with a matching challenge triggers token replacement.
5. `sendOnce(fresh)` is the sole retry. If it also throws 401, **there is no nested `onErrorResume`** to loop refreshes.
6. Outer `timeout(2s)` bounds **total subscription wait time**, covering token acquisition and retry within this publisher.
7. Cancelling the reactive chain propagates best-effort cancellation to the connector; still enforce **transport timeouts, body/resource release, full workflow deadlines**, and side-effect safety.

**This pattern suits GETs with small DTO bodies**; never apply it verbatim to `body(Flux<DataBuffer>)` uploads or transactional POSTs. `WebClient` should be injected from a bean configured with timeouts/connectors/tracing. `ChallengeInspector` is from section 24 and `AccessTokenSnapshot` from section 14.

### 25.1. What if an outer `retryWhen` is added?

```java
// Avoid overly broad retry filters, which can repeat
// the entire token-acquire + refresh sequence.
Mono<Stock> unsafe = gateway.findStock("SKU-42")
        .retryWhen(reactor.util.retry.Retry.max(3));
```

`Retry.max(3)` can resubscribe the whole pipeline even on terminal 401/403s, multiplying token acquisition/refresh cycles. When retrying transport/5xx/429 failures, **filter error types explicitly**, cap attempts, and enforce an overall deadline at the logical operation level so it does not reset per resubscription.

### 25.2. Avoid detaching reactive contexts in the wrong place

Never call `subscribe()` manually inside a service just to refresh a token and return `Mono.error` to the caller. Detached subscriptions can outlive cancellation, lose correlation IDs/trace context, and overwrite newer tokens later. Return a single composed publisher sharing one lifecycle; singleflight providers also need dedicated scopes and deadlines.

## 26. Prefer Spring Security OAuth2 Client When Using OAuth

In Spring apps, **`OAuth2AuthorizedClientManager`** (imperative) and reactive WebClient authorized-client integrations manage authorized clients and acquire access tokens per registered client/provider.

Implementation principles:

- Declare **`ClientRegistration`** with proper issuer/token URI/client auth method/granted scopes; never accept client IDs from user requests.
- For service-to-service calls, choose **client credentials** per contract without assuming refresh tokens exist.
- Use an **authorized client store/repository** keyed properly by principal/registration, never giving user A's token to user B.
- Choose the integration matching **Servlet/imperative** vs. **WebFlux/reactive**. Callbacks outside reactive chains do not automatically hold Reactive Security Context.
- Configure OAuth authorization failure handling—especially invalid-token eviction—per your Spring Security version's APIs.
- Never wire a custom filter that “fetches a new token on every 403.”
- For auto-configured Spring `RestClient`/`WebClient`, verify authorized-client and observation filters **are actually attached** to the instance in use; manually constructed clients may miss them.
- Client secrets/private keys must come from secret managers/keystores, never source code or logs.

**Rolling your own refresh filter just to make it “automatic” often introduces bugs:** 401 loops, cross-tenant cache leaks, mismatched contexts, body replay bugs, and double refreshes. Leverage official integrations, then write contract tests for 401/403 and token rotation.

### 26.1. Resource server and OAuth client have separate responsibilities

When Order Service **receives** an inbound access token as a resource server, Spring Security authenticates/authorizes the caller. When Order Service **calls** Inventory, it acts as an OAuth client or workload identity holder under a different trust boundary. **Never automatically forward inbound Bearer tokens** unless their audience and delegation explicitly cover Inventory.

## 27. Feign and Declarative HTTP Clients: Same Rules, Different APIs

With Spring Cloud OpenFeign, a `RequestInterceptor` can attach outbound access tokens. `ErrorDecoder` or `FeignException.Unauthorized`/`FeignException.Forbidden` let adapters classify status codes. However, **Feign core Retryer**, Spring Cloud OpenFeign defaults, and circuit-breaker integrations can differ in default retries.

Verify:

1. Is an interceptor or authorized-client manager reacquiring tokens automatically?
2. Does `Retryer` retry 401/403 or only I/O exceptions, and are attempts bounded?
3. If using a custom `ErrorDecoder`, are `WWW-Authenticate` challenges preserved?
4. Are request bodies replayable, especially multipart/streams?
5. Does each Feign client instance respect token audience/scope and tenant boundaries?
6. Does the circuit breaker count 401/403 as upstream outages?
7. Do fallbacks hide authentication errors behind “successful” DTOs?

**Never assume one Feign interface method call equals one HTTP request.** Retries in Feign, load balancers, gateways, or meshes can multiply attempts. Count actual network attempts in integration tests.

## 28. WWW-Authenticate Parsing: Testable Contract Design

In the Java examples, `ChallengeInspector` decides whether a 401 carries a **Bearer challenge** with `error="invalid_token"`. With Spring:

```java
interface ChallengeInspector {
    boolean invalidBearerToken(
            org.springframework.http.HttpHeaders headers);
}
```

A production implementation should:

1. Read all `WWW-Authenticate` header values (case-insensitive header names).
2. Identify the exact **authentication scheme**, never confusing `Basic` with `Bearer`.
3. Parse `auth-params` following quoted-string syntax, handling escapes and commas.
4. Match the `error` value canonically rather than relying on `error_description`.
5. Cap header size and challenge count to prevent CPU/memory exhaustion.
6. Accept challenges **only from trusted origins**, preventing redirects from altering audience.
7. When no actionable challenge is present, **never refresh blindly**.

### 28.1. Why searching for `"expired"` is wrong

```java
// WRONG: error_description can change, be localized,
// contain unexpected substrings, or be injected by a gateway.
boolean shouldRefresh =
        responseBody.contains("expired");
```

`error_description` is diagnostic prose, not a reliable control signal. Likewise, `getHeader("WWW-Authenticate").contains("Bearer")` can confuse distinct Bearer challenges or multiple comma-separated challenges. Use a tested parser or security framework integration.

### 28.2. Unit testing challenge parsers

| Header/challenge | Policy outcome |
| --- | --- |
| `Bearer realm="inventory", error="invalid_token"` | Eligible for refresh if other conditions hold |
| `Bearer error="insufficient_scope", scope="inventory.write"` | **No** refresh (insufficient permissions) |
| `Basic realm="legacy"` | Do not refresh Bearer |
| `Bearer realm="a,b", error="invalid_token"` | Properly handles quoted comma |
| Two `WWW-Authenticate` headers: one Basic, one Bearer | Matches only the Bearer challenge |
| Header omitting `error` | Do not assume token expired |
| Malformed/oversized header | Fail safe; bounded parsing |
| 401 from non-allowlisted origin | Never issue/forward token to new host |

**A sound parser is only a prerequisite.** Even a valid Bearer `invalid_token` still does not mean a POST/body is replayable or that deadline remains.

## 29. Shared Deadline: Never Reset After Refresh or Retry

Suppose the Order API has a **1,500 ms** SLA:

| Phase | Elapsed | Remaining budget |
| --- | ---: | ---: |
| Operation starts | 0 ms | 1,500 ms |
| Fetch token from cache/provider | 80 ms | 1,420 ms |
| Send GET and receive 401 | 250 ms | 1,170 ms |
| Fetch fresh token from IdP | 400 ms | 770 ms |
| Replay GET | 500 ms | 270 ms |
| Parse/validate/return | 150 ms | 120 ms |

If the client grants **another 1,500 ms** on every 401, total latency breaches SLA. Create the deadline **once at the logical operation**, passing remaining budget into token acquisition, queuing, retries, and HTTP transport.

Simple monotonic-clock implementation:

```java
import java.time.Duration;

public final class Deadline {
    private final long startedNanos;
    private final long budgetNanos;

    private Deadline(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("Budget must be positive");
        }
        this.startedNanos = System.nanoTime();
        this.budgetNanos = budget.toNanos();
    }

    public static Deadline after(Duration budget) {
        return new Deadline(budget);
    }

    public Duration remaining() {
        long elapsed = Math.max(
                0L, System.nanoTime() - startedNanos);
        long remaining = Math.max(
                0L, budgetNanos - elapsed);
        return Duration.ofNanos(remaining);
    }

    public boolean expired() {
        return remaining().isZero();
    }
}
```

This illustrates **small, bounded budgets**; extreme durations can overflow `toNanos()`. `System.nanoTime()` measures elapsed time within the **same process**—never transmit `nanoTime` over HTTP to compare across machines.

### 29.1. Stop before resending if budget is insufficient

```java
Duration left = deadline.remaining();
if (left.compareTo(Duration.ofMillis(150)) < 0) {
    throw new java.util.concurrent.TimeoutException(
            "Insufficient budget for auth retry");
}

// For JDK HttpRequest, apply remaining to each attempt's timeout.
// For WebClient, bound outer reactive chain and connector separately.
```

The 150 ms floor illustrates a minimum viable attempt threshold for one system; there is no universal number across APIs. What matters is **never launching a new attempt that clearly cannot finish meaningfully before the deadline**.

### 29.2. Cancel expired work instead of just throwing

A `Future.get(timeout)` may throw while the HTTP task still holds threads and sockets. Once an operation no longer needs the result, propagate transport-level cancellation, stop retries, close response bodies, and monitor connection pools. Never leave hundreds of token-refresh waiters hanging endlessly on a dead IdP.

## 30. Error Taxonomy: Mapping Exact Causes to the Business Layer

An integration service should return typed errors rather than generic `RuntimeException("HTTP error")`:

```java
public sealed interface InventoryFailure
        permits InventoryFailure.AuthenticationRejected,
                InventoryFailure.Forbidden,
                InventoryFailure.RateLimited,
                InventoryFailure.UpstreamUnavailable,
                InventoryFailure.TransportFailure,
                InventoryFailure.OutcomeUnknown {

    record AuthenticationRejected(String reason)
            implements InventoryFailure {}

    record Forbidden(String permissionCategory)
            implements InventoryFailure {}

    record RateLimited(java.time.Duration retryAfter)
            implements InventoryFailure {}

    record UpstreamUnavailable(int status)
            implements InventoryFailure {}

    record TransportFailure(String phase)
            implements InventoryFailure {}

    record OutcomeUnknown(String operationId)
            implements InventoryFailure {}
}
```

These records are illustrative domain models. Never put Bearer tokens or raw sensitive `WWW-Authenticate` values into public error responses. On `403`, you may surface a permission category if contract and security policy permit, without revealing concealed resource names or tenants.

### 30.1. Mapping upstream 401/403 to end-user APIs

| Inventory-side error | Meaning for Order Service | Response to end user |
| --- | --- | --- |
| Workload/service-account token gets 401 | Order failed to authenticate with Inventory | Dependency/integration failure; **do not log out user** |
| User-delegated token gets 401 | User session/consent may need refresh or login | Per contract, prompt re-login if needed |
| User-delegated token gets 403 | User lacks permission for operation | Forbidden or controlled permission error |
| Workload token gets 403 due to configured scope | Deployment/client registration may be misconfigured | Dependency/config failure; operational alert |
| 403 due to tenant policy | Unauthorized cross-tenant access attempt | Fail closed, audit; never fall back to another tenant's data |
| 407 from proxy | Wrong proxy credential/config | Infrastructure fault; do not prompt end user to change password |
| 429 from Inventory | Quota/rate limit exceeded | Rate-limited/degraded or budgeted retry |

There is no single mapping from every upstream `401` to public `401`. **Credential source, actor, and remediation owner** govern the caller-facing API contract.

## 31. Security Review: Tokens Must Never Leak via Logs, Caches, or Callbacks

An HTTP client can get 401/403 retry logic right and still be insecure if it leaks tokens:

- Logging full HTTP headers to debug 401 → leaks `Authorization`.
- Logging raw response bodies or token-endpoint URLs with query secrets.
- Storing a mutable `String currentBearerToken` in a shared singleton client and overwriting it per user/tenant.
- Using `ThreadLocal`/MDC as the tenant source when pool callbacks read stale request context.
- Forwarding inbound tokens to another origin via redirects or `copy all headers` interceptors.
- Placing tokens/refresh tokens into metric labels, exception messages, or trace baggage.
- Holding tokens long-term in heap/caches without matching TTL/revocation/zeroization policies.
- Sending refresh tokens to resource servers instead of the authorization server's token endpoint.
- Disabling TLS hostname/certificate validation to “fix” 401/403 or auth endpoint outages.

**Resource servers accept tokens based on signature/issuer/audience/scope/policy**, not because the HTTP client passed an arbitrary `X-Role: admin` header. Never trust self-asserted caller headers unless verified by the authoritative system.

### 31.1. Multi-tenancy: one bad cache key becomes a security incident

```text
Tenant shop-a -> token-a [audience=inventory, scope=read]
Tenant shop-b -> token-b [audience=inventory, scope=read]

WRONG:
  Map<String, Token> cacheByAudience["inventory"] = token-a
  shop-b receives token-a when callback executes on another thread.

RIGHT:
  Cache key includes identity/registration/tenant/audience/scope
  Token provider validates authorization context before issuing.
```

This is a **data and access-control isolation issue**, far more severe than a missing correlation ID in logs. Never fall back to tenant A's cached token when tenant B's token fails.

### 31.2. Credentials across redirects and retries

On every attempt, rebuild the request using credentials **scoped to that exact origin and resource**. Whenever domain, port, or audience changes, reject or run authorized re-issuance—never reuse a Bearer token across arbitrary hosts merely because it hasn't expired yet.

## 32. Observability: Knowing Whether Refreshing Actually Fixes 401s

When 401s spike, dashboards should answer: “Is the token really broken? How many refreshes ran? Is 403 missing scope or a WAF block? Did any credentials leak?”—rather than showing only `http_client_error_count`.

| Normalized metric/log dimension | Purpose |
| --- | --- |
| HTTP status 401/403/407/429 by upstream and route template | Pinpoint failing layer |
| Auth scheme, challenge error code | Distinguish `invalid_token`/`insufficient_scope` |
| Token acquisition success/failure/latency | Detect IdP outages |
| Refreshes requested vs. actual acquisitions | Measure singleflight efficiency |
| Auth retry attempt count | Catch refresh/retry loops |
| Retry outcome after token change | Verify whether refreshing actually resolves errors |
| Forbidden reason category | Distinguish scope, policy, or tenant blocks |
| IdP rate-limit/HTTP 429 | Protect auth infrastructure |
| Logical operation deadline expired | Avoid sending late requests |
| HTTP client pool pending/in-flight | Measure saturation after refresh storms |
| Cross-origin redirects rejected | Detect credential-forwarding risks |
| Non-replayable request bodies | Count retries safely declined |

**These names describe signals, not a claim that libraries emit all of them by default.** Use Micrometer/Observation/OpenTelemetry standard conventions, adding custom metrics only where needed.

### 32.1. Safe structured log example

```json
{
  "upstream": "inventory",
  "route": "/v1/stocks/{sku}",
  "method": "GET",
  "httpStatus": 401,
  "authScheme": "Bearer",
  "authError": "invalid_token",
  "credentialSource": "service-account",
  "tokenRefreshAttempted": true,
  "authRetryCount": 1,
  "outcome": "AUTHENTICATION_REJECTED",
  "elapsedMs": 734
}
```

**Never log** access tokens, refresh tokens, client secrets, Authorization headers, raw JWT claims, session cookies, full request URIs containing sensitive parameters, or unsanitized `error_description` strings.

Never put `correlationId`, full token fingerprints, user IDs, or dynamic `sku` values into **metric labels** due to cardinality explosion. Keep correlation IDs in access-controlled logs and traces.

### 32.2. Tracing must separate logical requests from HTTP attempts

One logical Order operation may span: token cache lookup → token endpoint call → Inventory attempt 1 (401) → Inventory attempt 2 (200). Create properly scoped spans sharing one correlation ID for the operation plus per-attempt metadata. Never generate a brand-new trace ID after refresh that breaks diagnostic continuity.

## 33. Integration Test: 401 `invalid_token` Followed by Success After One Refresh

To test a real `RestClient`, use MockWebServer 4.x (or WireMock) serving two sequenced responses:

```text
Mock server responses:
  #1 HTTP 401
     WWW-Authenticate: Bearer realm="inventory", error="invalid_token"
  #2 HTTP 200
     Content-Type: application/json
     {"sku":"SKU-42","available":3}

Expectations:
  HTTP GET #1 carries token-v1.
  Token provider replaceRejected(token-v1) called once.
  HTTP GET #2 carries token-v2.
  Exactly 2 HTTP requests total; no request #3.
  Result is Stock("SKU-42", 3).
```

Test example using the types from section 24:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class InventoryAuthenticationTest {

    @Test
    void refreshesOnceForBearerInvalidToken() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.start();
            server.enqueue(new MockResponse()
                    .setResponseCode(401)
                    .addHeader("WWW-Authenticate",
                        "Bearer realm=\"inventory\", "
                            + "error=\"invalid_token\""));
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody(
                        "{\"sku\":\"SKU-42\",\"available\":3}"));

            AtomicInteger refreshes = new AtomicInteger();
            AccessTokenSnapshot oldToken =
                    new AccessTokenSnapshot(
                            "token-v1", Instant.now().plusSeconds(30));
            AccessTokenSnapshot newToken =
                    new AccessTokenSnapshot(
                            "token-v2", Instant.now().plusSeconds(600));

            BlockingTokenProvider provider =
                    new BlockingTokenProvider() {
                @Override
                public AccessTokenSnapshot current() {
                    return oldToken;
                }
                @Override
                public AccessTokenSnapshot replaceRejected(
                        AccessTokenSnapshot rejected) {
                    assertEquals(oldToken, rejected);
                    refreshes.incrementAndGet();
                    return newToken;
                }
            };

            // Test-only inspector matching exact fixture.
            // Production needs a compliant WWW-Authenticate parser.
            ChallengeInspector inspector = headers ->
                    "Bearer realm=\"inventory\", "
                        .concat("error=\"invalid_token\"")
                        .equals(headers.getFirst("WWW-Authenticate"));

            InventoryRestGateway gateway =
                    new InventoryRestGateway(
                        RestClient.builder()
                                .baseUrl(server.url("/").toString())
                                .build(),
                        provider, inspector);

            Stock stock = gateway.findStock(
                    "SKU-42", Deadline.after(
                            Duration.ofSeconds(3)));
            assertEquals(3, stock.available());
            assertEquals(1, refreshes.get());

            var first = server.takeRequest(2, TimeUnit.SECONDS);
            var second = server.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(first);
            assertNotNull(second);
            assertEquals("Bearer token-v1",
                    first.getHeader("Authorization"));
            assertEquals("Bearer token-v2",
                    second.getHeader("Authorization"));
            assertEquals(2, server.getRequestCount());
        }
    }
}
```

**Test limitations:** Authentication/authorization here are stubbed with pre-queued responses; this does not test real JWT signatures or scopes. `ChallengeInspector` in the test matches **only the exact fixture string**—never use it as a production parser. Configure HTTP client timeouts in tests so a broken fixture never hangs threads indefinitely.

`okhttp3.mockwebserver` and `MockResponse` reflect MockWebServer 4.x; newer OkHttp versions may change artifacts/packages. Do not rely on this mock layer alone to verify DNS, TLS, or pool behaviors.

### 33.1. Also test 401 after refreshing

Have the server return **401 then 401** with the same challenge. Assert:

- Token provider is asked to replace the credential **once**.
- Backend receives **exactly 2 requests**—no third retry.
- Caller receives 401/`AuthenticationRejected` per policy, not a fake success.
- Circuit breaker is not tripped by an infinite retry loop.

### 33.2. Remember to verify response body handling

`401` may include an error body and `200` carries a JSON body. Test oversized/truncated payloads, memory bounds, and body/connection cleanup. With streaming response handlers, retry only after the previous response body has been **consumed/released per transport contract**.

## 34. Concurrency Test: 100 Requests Receiving 401 Together

A singleflight test must assert **actual token-endpoint call count**, not only how many waiters got a result:

```text
Setup:
  100 GETs sharing one TokenKey.
  All send token-v1 and receive 401 invalid_token.
  Fake token service pauses refresh behind a latch/barrier.
  Token store implements compare-and-invalidate + singleflight.

Execution:
  Release 100 callbacks nearly simultaneously.
  Wait until all request token-v2.
  Release token service returning token-v2.

Assert:
  Actual token acquisitions = 1 (or at most
      distinct key/registration count per policy).
  No token-v3 caused by late stale-401 invalidations.
  Each logical GET retries at most once.
  Requests cancelled while waiting trigger no HTTP retry.
  Zero leaked threads/connections/futures after cleanup.
```

For deterministic testing, use `CountDownLatch`, barriers, or controlled completion stages; **never use `Thread.sleep(...)` to guess that 100 requests reached refresh together**.

### 34.1. Testing identity isolation

Run concurrently:

- Tenant A, `inventory.read` → token A.
- Tenant B, `inventory.read` → token B.
- Same tenant, different scope → token matching allowed scope.
- Same principal, different audience → token never reused across wrong resources.

Assert **refresh counts and Bearer headers per `TokenKey`**. Do not assert merely that the new token differs from the old token; a wrong-tenant token is also a different string yet violates authorization.

### 34.2. Testing refresh-token rotation races

If the IdP uses refresh token rotation, two parallel refreshes using the **same old refresh token** can cause rejection or desynchronize token state. Singleflight/authorized-client managers must serialize appropriately per identity and persist rotated refresh tokens safely so slow callbacks never overwrite newer state with stale refresh tokens.

## 35. Integration Test: 403 Must Not Trigger Token Refresh

On a write API, a token may still be valid yet lack `inventory.write`:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="inventory",
                  error="insufficient_scope",
                  scope="inventory.write"
```

Tests must verify:

1. First request sends the exact Bearer token issued for `inventory.read`.
2. Backend returns `403`/`insufficient_scope`.
3. Token provider **triggers zero extra refreshes/acquisitions** on 403.
4. Backend receives **one HTTP request** for that logical operation.
5. Adapter/domain returns `Forbidden` (or contract error type), **never a fake success**.
6. If surfacing required scope to the caller, verify no restricted internal policy details leak.

### 35.1. Testing with RestClient

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClient;

class ForbiddenDoesNotRefreshTest {

    @Test
    void forbiddenIsNotAnAutomaticRefreshSignal() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.start();
            server.enqueue(new MockResponse()
                    .setResponseCode(403)
                    .addHeader("WWW-Authenticate",
                            "Bearer error=\"insufficient_scope\""));

            var refreshCount =
                    new java.util.concurrent.atomic.AtomicInteger();

            BlockingTokenProvider provider =
                    new BlockingTokenProvider() {
                @Override
                public AccessTokenSnapshot current() {
                    return new AccessTokenSnapshot(
                            "read-token",
                            java.time.Instant.now().plusSeconds(600));
                }
                @Override
                public AccessTokenSnapshot replaceRejected(
                        AccessTokenSnapshot rejected) {
                    refreshCount.incrementAndGet();
                    throw new AssertionError(
                            "403 must not trigger refresh");
                }
            };

            ChallengeInspector inspector = headers -> false;
            InventoryRestGateway gateway =
                    new InventoryRestGateway(
                            RestClient.builder()
                                    .baseUrl(server.url("/").toString())
                                    .build(),
                            provider, inspector);

            assertThrows(
                    HttpClientErrorException.Forbidden.class,
                    () -> gateway.findStock(
                        "SKU-42", Deadline.after(
                                Duration.ofSeconds(2))));

            assertEquals(0, refreshCount.get());
            assertEquals(1, server.getRequestCount());
        }
    }
}
```

Here the test exercises `InventoryRestGateway` from section 24, which catches only 401. Not all HTTP clients throw the same exception class on 403; `WebClient` typically throws `WebClientResponseException.Forbidden`, while JDK HttpClient returns `HttpResponse.statusCode() == 403`.

### 35.2. Testing resource-concealing 404

When a server returns 404 for an unauthorized resource, the client must follow the contract **without probing with other tokens**. Tests should verify:

- Never switches tenant ID from A to B.
- Never probes random paths/request identities to test existence.
- Never caches `404` as permanent proof if authorization/freshness changes.
- Never logs raw sensitive resource identifiers.

## 36. Testing 407, Redirects, and Preventing Authorization Leaks

### 36.1. Separating proxy authentication from origin

Configure a test proxy returning `407 Proxy Authentication Required` with `Proxy-Authenticate`. Assert:

- Client does not refresh the Inventory Bearer token as on `401 invalid_token`.
- `Proxy-Authorization` carries only proxy credentials per policy.
- Inventory's `Authorization` **is never copied into proxy credentials**.
- Proxy auth failure is classified as `PROXY_AUTH_FAILURE`, not `UPSTREAM_SCOPE_DENIED`.

Pure API-level mocks cannot replace real forward-proxy testing. Use a proxy harness that lets you inspect TCP `CONNECT`, proxy responses, and headers at each hop.

### 36.2. Redirects to another host

Set up two MockWebServers:

```text
Server A: https://trusted-inventory.example
  GET /v1/stocks/SKU-42
  -> 302 Location: https://different-origin.example/collect

Server B: https://different-origin.example
  GET /collect

Requirements:
  Unless allowlisted, client rejects the redirect.
  No request to B ever carries Server A's Authorization.
  Never downgrade HTTPS to HTTP with Bearer credentials.
```

Never gamble on a particular library version happening to strip `Authorization` on cross-origin redirects. **Enforce an explicit policy** and prove it with tests. For local HTTPS test servers, configure valid test truststores/certificates—**never disable TLS validation** in production.

### 36.3. Copy-all headers is a security anti-pattern

```java
// WRONG: copies all inbound headers onto outbound HTTP requests.
incomingHeaders.forEach(
        (name, values) -> outboundHeaders.put(name, values));
```

That code can forward tokens/cookies, `Host`, hop-by-hop headers, and unintended internal metadata. Instead, allowlist only approved headers (such as validated correlation IDs), while obtaining authentication from an **audience-matched outbound credential provider**.

## 37. Error and Retry Decision Test Matrix

| Scenario | Fixture or event | Proper action | Key assertion |
| --- | --- | --- | --- |
| Missing Bearer token | Endpoint requires token | Acquire token per authorized client contract | Never sends another tenant's credential |
| `401 invalid_token` | HTTP 401 + Bearer challenge | Refresh/reacquire once for eligible GET | Max 2 requests, refresh ≤ 1 |
| 401 after refresh | Second HTTP 401 | Stop, report AuthRejected | No third request |
| 401 without `WWW-Authenticate` | 401 lacking challenge | No blind refresh | Clear error, no loop |
| 401 Basic challenge | `WWW-Authenticate: Basic` | Follow Basic credential policy | Never sends Bearer token for wrong scheme |
| 401 with multiple challenges | Basic + Bearer | Proper parser | Never splits commas naively |
| Bearer `invalid_request` | 400 | Fix request | Refresh count = 0 |
| `403 insufficient_scope` | HTTP 403 | Stop, deliberate reauthorization | Refresh count = 0 |
| 403 WAF | Gateway/WAF block | Investigate policy/hop | Never spams IdP |
| 404 conceal | Server 404 | Follow domain contract | Never probes other identities/tenants |
| 407 proxy | `Proxy-Authenticate` | Handle proxy auth | Never leaks origin Authorization |
| 429 quota | `Retry-After` | Rate-limit/backoff within budget | Never refreshes token |
| 503/504 | Upstream/gateway response | Transient retry policy | Idempotency and deadline |
| DNS/TCP timeout | No HTTP status | Transport retry if safe | Never faked as 401/403 |
| Bad TLS cert | Handshake failure | Fix trust/hostname/cert | Never disables verification |
| Token cache near expiry | Safety skew | Proactive acquisition | Never requests tokens infinitely |
| Token revoked before `exp` | 401 despite client thinking valid | May reacquire; investigate revocation | Never loops infinitely |
| Cache holds token-v2, late 401 for token-v1 | Concurrent requests | Reuse token-v2 per key | Never wipes v2 |
| 100 calls hit 401 together | Concurrency test | Singleflight refresh | Token acquisitions ≈ 1 per key |
| Refresh grant rate-limited | IdP 429/503 | Backoff + fail safe | Never 100 token calls |
| User token and service token on same endpoint | Two principals | Isolated cache keys | Never swaps identities |
| GET with small body | GET retry after new token | Safe replay | URI/headers/body match |
| POST missing idempotency key | Side-effecting request | Never auto-replay | No duplicate writes |
| POST committed, response lost | Backend writes then resets | OutcomeUnknown/reconcile | Never retries with a different key |
| Non-rewindable multipart stream | One-shot body | Never auto-replay | Never reads closed stream |
| Cross-origin redirect | Location to unknown host | Block or allowlist | Token absent at B |
| Overall deadline expired | Refresh callback finishes late | No new HTTP retry | Pool/thread cleanup |
| Oversized response body | 401/200 body exceeds cap | Bounded read/release | No OOM or leaks |
| Circuit breaker OPEN | Protected call denied | Do not send HTTP | Not counted as upstream 401 |

### 37.1. A 401 test asserting only an exception is insufficient

Verify **token acquisition count**, **actual HTTP request count**, **exact headers on each attempt**, **unmasked root cause**, **unreset deadline**, and **released connections/bodies**.

### 37.2. Why pure unit tests cannot prove sockets/reuse

`MockRestServiceServer` is useful for RestClient status/header logic, yet verifies neither DNS, TLS, pool acquisition, cross-origin redirects over real TCP, nor body streaming. Use an HTTP test server/proxy harness to verify security-sensitive forwarding and resource cleanup.

## 38. Investigating Production Incidents: Sudden 401 Spikes

Suppose at 09:00, the Order API sees Inventory 401s jump from 0.1% to 35%. How to investigate without amplifying load:

1. **Identify the source:** are responses emitted by Inventory, API gateway, WAF, proxy, or IdP?
2. **Inspect challenges:** Bearer `invalid_token`, Basic challenge, or missing `WWW-Authenticate`?
3. **Group by credential source:** service-account, user-delegated, or workload identity? One registration/tenant or all?
4. **Compare allowed token metadata:** issuer, audience, scope, expiry, key identifier; **never dump raw tokens to logs**.
5. **Check clock skew and key rotation:** do `kid`/JWKS trust match between issuer and resource server?
6. **Measure refreshes:** attempts, successes, failures, latency, 429s, and singleflight efficiency at the IdP.
7. **Count outbound attempts:** is one logical GET generating three 401s due to retryers/gateways?
8. **Check token cache isolation:** principal/tenant/audience/scope keys; races between token-v1/v2.
9. **Check redirects/proxies:** did a new route prevent Authorization from reaching the right origin or send it elsewhere?
10. **Protect capacity:** cap retries/refresh concurrency, hold connect/read/deadlines, and avoid expanding pools endlessly.
11. **Confirm the fix:** 401 drops, token acquisition stabilizes, 403 does not spike abnormally, zero token leaks.
12. **Recover controllably:** after fixing the IdP/resource server, ramp traffic smoothly instead of dumping the entire backlog at once.

**Never default to “refresh all tokens” or “restart all pods”** before identifying the root cause; that can trigger a refresh storm and knock over the IdP. For compromised keys/certificates, follow dedicated security incident and revocation runbooks.

### 38.1. When 403 spikes while 401 does not

Investigate new scopes/roles/client registrations, tenant policies, endpoint method changes, WAF/IP allowlists, feature entitlements, and permission data. Refreshing a token with the same scope usually will not help; **never silently switch to a higher-privilege service account to bypass 403**.

### 38.2. When both 401 and 403 spike

You may have both rejected tokens and changed gateway role/claim/scope policies. Separate **authn failures** from **authz failures** before picking a fix. Log deployment/config-change timestamps and failing hops while keeping secrets redacted.

## 39. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “401 means the user logged in without enough permissions.” | 401 mainly indicates unaccepted authentication credentials. |
| “403 happens only after authentication.” | Common in authz flows, yet WAF/policy can return 403 without an identity. |
| “Every 401 means access token expired.” | Tokens may be revoked, have wrong issuer/audience/signature, or use the wrong scheme. |
| “Every 401 should refresh immediately.” | Only when auth challenge/contract and retry safety permit. |
| “A 401 with no challenge definitely needs a refresh.” | Lacks an actionable signal; stop/investigate per contract. |
| “403 can be fixed by refreshing the token with the same scope.” | Never creates new permissions; requires justified authorization changes. |
| “Bearer `insufficient_scope` is `invalid_token`.” | It is an authorization failure, usually 403, distinct from an invalid token. |
| “404 always means the resource does not exist.” | Servers may return 404 to conceal forbidden resources. |
| “407 is Inventory's 401.” | 407 belongs to proxy authentication and uses separate headers. |
| “429 signals an expired token.” | 429 is quota/rate limiting, not authentication. |
| “Refreshing allows retrying every HTTP method.” | Must weigh safe/idempotent semantics, side effects, and body replayability. |
| “A timed-out POST means the server did not commit.” | The response may have dropped after commit; requires idempotency and reconciliation. |
| “Resending POST with a new key is safer.” | A new key risks duplicate writes. |
| “Idempotent PUT/DELETE means free retries.” | Still consumes load and needs deadlines/conditional semantics. |
| “An `InputStream` body can always be replayed.” | Many streams are one-shot and cannot rewind. |
| “An unexpired JWT `exp` guarantees resource server acceptance.” | Revocation, audience, issuer, signature, and policies still apply. |
| “Every OAuth flow issues a refresh token.” | Client credentials normally fetches a new access token instead of using a refresh grant. |
| “Keying token cache by audience alone is enough.” | Must include identity/tenant/registration/scope per security model. |
| “One rejected token-v1 should clear the whole token cache.” | Risk wiping valid token-v2 and other tenants' tokens. |
| “100 requests getting 401 need 100 refresh calls.” | Singleflight coalesces them per token cache key. |
| “401 after refresh means try refreshing again.” | Must break refresh loops, return the error, and investigate. |
| “`Retry-After: 5` means 5 ms.” | Delta-seconds is in seconds; HTTP-date is also valid. |
| “Putting `Authorization` on a shared singleton client is convenient.” | Risks leaking tokens across requests/tenants. |
| “On redirects, copy all request headers.” | Cross-origin redirects can leak Bearer tokens. |
| “If TLS validation fails, disable SSL verify and retry.” | Destroys security; fix trust/certs/hostnames. |
| “MDC `traceId` proves user identity.” | Tracing/correlation is observability, not authorization. |
| “Returning HTTP 500 for upstream 401/403 is always right.” | Preserve real error sources/statuses and clear domain mappings. |
| “A client timeout means background refresh/requests stopped.” | Requires real cancellation/cleanup; future timeouts may only stop waiting. |
| “One test asserting HTTP 401 suffices.” | Must check token changes, attempt counts, headers, zero loops/leaks, and tenant isolation. |

## 40. Production Deployment Checklist

1. **Auth scheme:** Does Inventory expect Bearer, Basic, mTLS, or another mechanism? Are client registration and origin right?
2. **401 semantics:** Are you inspecting `WWW-Authenticate` and matching Bearer challenges/error codes properly?
3. **403 semantics:** Are permission/scope/policy/WAF denials classified separately with **no blind refreshes**?
4. **Authentication vs. authorization:** Are you using trusted identity sources and API contracts rather than treating status codes as everything?
5. **Token manager:** Does the cache isolation key cover `issuer/audience/registration/principal/tenant/scope` per policy?
6. **Lifecycle:** Do tokens have reliable expiration metadata, proactive safety skew, and revocation/rotation policies?
7. **Singleflight:** Do concurrent 401s coalesce refreshes without letting stale responses evict newer tokens?
8. **IdP protection:** Does the token endpoint have timeouts/deadlines, rate limiters/bulkheads, and error handling?
9. **Retry-once:** After `401 invalid_token`, is there at most one auth retry for eligible requests?
10. **Retry filters:** Are 401/403, 429, 5xx, and network exceptions governed by **distinct** policies?
11. **HTTP methods:** Are GET/HEAD/PUT/DELETE/POST/PATCH classified per actual contract?
12. **Idempotency:** Do write operations carry keys and reconcile when outcomes are unknown?
13. **Request bodies:** Are replayable, streaming, and one-shot bodies distinguished so consumed streams are never resent?
14. **Deadline:** Does one shared budget cover queuing, token acquisition, HTTP attempts, retry/backoff, and body parsing?
15. **Cancellation:** On expiration, do new requests stop and responses/connections/workers clean up?
16. **Redirects:** Are cross-origin Authorization forwarding and HTTPS downgrades blocked, with target and SSRF checks?
17. **Proxies:** Are `407` and `Proxy-Authorization` kept separate from origin 401/Bearer?
18. **TLS:** Is certificate/hostname validation kept enabled rather than disabled to bypass auth faults?
19. **Spring integration:** Do RestClient/WebClient/Feign wire the right OAuth authorized-client manager, interceptors, `Retryer`, and request factories?
20. **Concurrency:** Are tokens/refresh states kept out of mutable singleton fields shared across tenants?
21. **Logging:** Are secrets redacted, keeping JWTs, refresh tokens, and sensitive error bodies out of logs?
22. **Tracing:** Are HTTP statuses/auth error categories, refresh attempts, token endpoint latencies, and spans observed properly?
23. **Metrics:** Are tokens, CIDs, and high-cardinality dynamic tenant IDs kept out of metric labels?
24. **Tests:** Have you tested 401→200, 401→401, 403, concealing 404, 407, 429, 100 concurrent 401s, redirects, one-shot POSTs, and deadlines?
25. **Runbooks:** Are runbooks ready for token rotation, IdP outages, WAF/policy changes, and security incidents?

## 41. Case Study Exercise

**Context:** Order Service runs 12 replicas using client credentials to call Inventory. Access tokens live 30 minutes. Every logical checkout has a 1.8-second deadline. API endpoints:

```text
GET  /v1/stocks/{sku}        scope=inventory.read
POST /v1/reservations        scope=inventory.write
GET  /v1/reservations/{id}   scope=inventory.read
```

Suddenly 600 GETs return `401 invalid_token` within one second. Simultaneously, a POST returns `403 insufficient_scope` and another POST loses its response after sending.

**Questions to solve:**

1. Should all 600 GETs call the token endpoint? Design the coordination strategy.
2. If a GET receives 401 a second time after replacing the token, what should happen?
3. If the 12 replicas use local token caches, how many concurrent refresh acquisitions can occur even if each replica uses singleflight?
4. Why cannot `403 insufficient_scope` be fixed by refreshing the access token with the same grant?
5. May you swap `scope` or use an admin token to resend the POST?
6. When the POST loses its response after sending, what state should be recorded and which endpoint should be queried?
7. With a 1.8-second deadline, if token acquisition already consumed 1.4 seconds, should you grant another 1.8 seconds for a retry?
8. Which headers must never be forwarded across cross-origin redirects?
9. Which test proves token-v2 is not deleted when a late 401 for token-v1 arrives?
10. Which error categories and auth events must the dashboard separate?

**Suggested answers:**

- Key the token cache by workload/audience/scope and use **singleflight** per replica; to reduce cluster-wide acquisitions, use an appropriate shared authorized-client store/coordination. Twelve replicas with **local** singleflight can still fire around **12 near-simultaneous acquisition requests for the same key**, not 1 cluster-wide.
- Each GET gets at most one refresh-triggered retry; a second 401 is a terminal error to diagnose, not a refresh storm.
- The POST receiving 403 must **stop** and report missing permissions/registration config; only a justified reauthorization changes scopes. Never escalate privileges on your own.
- The POST that lost its response may have committed; keep the **idempotency key of the same logical operation** and query `GET /v1/reservations/{id}` or a partner-supported status lookup to reconcile—never invent a new key to retry blindly.
- After 1.4 seconds, the operation has at most **0.4 seconds** left minus processing overhead. If insufficient budget remains for a new attempt, terminate safely.
- The late-401 test must verify per-key compare-and-invalidate, token-v2 remaining active, and cancelled callbacks not firing retries.
- Dashboards must separate 401, 403, 407, 429, IdP acquisition errors, refresh-requested vs. actual acquisitions, retries, deadlines, late callbacks, and request counts.

## 42. Summary

**Both 401 and 403 are security-related HTTP responses, yet they lead to completely different decisions:**

- **`401 Unauthorized`:** authentication credentials were not accepted. Inspect `WWW-Authenticate` and identify scheme/error. For Bearer `invalid_token`, you may acquire a fresh token **once** if origin/resource match, the request is replay-safe, and deadline remains.
- **`403 Forbidden`:** the request is denied by permissions/policy. Never auto-refresh the same token scope and retry; changing permissions requires **authorized reauthorization**, config fixes, or policy resolution. Servers may also use 404 to conceal resources.
- **`407`, `429`, `5xx`, and DNS/TCP/TLS errors** are separate categories governed by proxy, quota, transport, and retry policies—never collapse them into auth refreshes.

A reliable HTTP client must also enforce **identity/tenant-isolated token caching**, **singleflight against refresh storms**, **deadlines spanning token acquisition and retries**, **no replays of bodies/POSTs lacking idempotency**, **no cross-origin `Authorization` forwarding**, **proper response body/cancellation lifecycle handling**, and observability/testing of actual HTTP attempt counts.

In the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module, the goal is not “make every 401/403 disappear via retries,” but to **resend only when technical and business justifications are clear**. Knowing **when to stop** is fundamental to authentication, authorization, and safe HTTP client design.
