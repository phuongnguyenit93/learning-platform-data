# Safe Fallbacks

## 1. Context: Authorization Server Temporarily Unresponsive

Suppose **Tasks API** is an OAuth 2.0 **Resource Server (RS)** protecting data with **opaque access tokens**. Each request carrying a Bearer token must verify token state via the **Authorization Server (AS)** or a **previously verified and still-valid introspection result**.

```http
GET /api/tasks/42 HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_DEMO_ACCESS_TOKEN
```

Normally, the RS calls the introspection endpoint per RFC 7662:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credential>
Content-Type: application/x-www-form-urlencoded

token=opq_DEMO_ACCESS_TOKEN&token_type_hint=access_token
```

The AS may return:

```json
{
  "active": true,
  "sub": "user-42",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "exp": 1893456000
}
```

But if the AS suffers connection errors, overloads, returns HTTP 5xx, or times out, the RS receives no fresh evidence that the token is still valid. The question is:

> **Can a fallback keep the API serving requests without opening a bypass around authentication?**

Answer: **the default must be fail closed**. You may consider using a **previously verified introspection snapshot**, if and only if it **remains within approved time limits, audience, issuer, token type, sender proof, and revocation policies**. Without a valid snapshot, **never create an authenticated principal**.

A safe fallback **is not** `permitAll()`, not "treat all tokens as active when the AS fails", and not "temporarily skip scope checks for users who logged in before".

This lesson belongs to the **Remote call resilience** chapter, topic **Safe Fallbacks**, in the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The module's goal is understanding opaque access tokens in OAuth 2.0, how verification differs from JWTs, and safely designing introspection, audience, scope, expiration, revocation, caching, and resilience.

## 2. Learning Objectives

After this lesson, the reader can:

1. Precisely define **fallback**, **fail closed**, **fail open**, **positive cache**, **negative cache**, and **degraded mode** in OAuth authentication.
2. Distinguish the AS returning **`active=false`** from the AS **being unable to respond reliably**.
3. Build a decision tree covering fresh token verification, cache hits, and dependency outages.
4. Know **when fallback is strictly forbidden**, even under availability pressure.
5. Set conditions for using cached verified metadata without extending tokens past `exp`.
6. Preserve issuer/audience/type/scope/tenant/object authorization and sender binding during fallback.
7. Understand the relationship between positive-cache TTL, revocation propagation, and security SLOs.
8. Select route-level fallback policies matching operation sensitivity.
9. Design circuit breakers, timeouts, retry budgets, bulkheads, and backpressure **without granting unauthorized access**.
10. Prevent token resurrection races after revocation and avoid cache keys mixing issuers/tenants.
11. Identify limits of failover across AS endpoints or regions.
12. Integrate Spring Security 6.x with a fallback component producing clearly classified outcomes.
13. Test using a mock AS, time manipulation, concurrency, revocation events, and chaos scenarios.
14. Write an AS outage runbook that keeps on-call from disabling authentication.
15. Quantify acceptance criteria and audit security–availability trade-off decisions.

**Illustrative versions:** Java 17+, Spring Boot 3.x, Spring Security 6.x, **Servlet/MVC**. Spring APIs/constructors vary across versions; illustrative code must be compiled/tested against pinned dependencies. For WebFlux, use the corresponding reactive introspection/filter chain, avoiding blocking the event loop with synchronous HTTP calls.

## 3. Easily Confused Concepts

| Concept | Meaning | Grants new permissions? |
|---|---|---|
| **Direct introspection** | RS queries AS during the request and gets a valid result. | Only if `active=true` and RS policies pass. |
| **Positive cache hit** | RS reuses a **previously verified** active result within TTL. | Possibly, within approved permissions and lifetime. |
| **Negative cache hit** | RS remembers AS returned `active=false`. | **No**, only for fast rejection. |
| **Fallback on AS outage** | RS shifts to a backup trusted source or cached evidence. | Only if that source holds evidence meeting security policy. |
| **Fail closed** | Insufficient valid evidence → deny protected operation. | **No**. |
| **Fail open** | Unable to verify → let through. | **Yes, unsafe**. |
| **Fail fresh** | Operation demands recent online verification, refusing cached snapshots during outage. | No when AS is unavailable. |
| **Degraded mode** | Shed functionality, cap load, or serve only public/safe routes. | Never self-elevate permissions. |
| **Circuit breaker** | Stop calling a failing dependency to reduce cascades. | Does **not** itself allow requests. |
| **Retry** | Bounded re-attempts calling the AS. | Does not waive verification rules. |
| **Revocation staleness budget** | Max tolerated window accepting stale `active=true` after AS state changes. | A risk cap, not an instant guarantee. |

**A positive cache hit is itself already a mechanism limiting AS calls.** During an outage, using that entry is only safe if policy already **permits the entry to stay valid until a pre-established deadline**, never silently "adding 30 extra minutes" because the AS failed.

## 4. Why Authentication Fallback Differs from Ordinary Service Fallbacks

With a product catalog, if a recommendation service fails you can return "no suggestions" or stale data. With **authentication**, however, a dependency fault is not merely a UX hiccup:

- A stolen opaque bearer token may already have been **revoked** by the AS.
- The AS may have disabled the Client/grant/subject without the RS knowing yet.
- The token may be **expired** or not meant for this API.
- Cached metadata may contain scopes/tenants that were since altered.
- An AS HTTP 401 may indicate **wrong RS introspection credentials** due to rotation, not an invalid user token.

Therefore, in fallback you must never equate "heard no objection" with "permitted". **Valid evidence must have verifiable provenance, scope, age, and revocation conditions.**

### 4.1. Availability and security are not two simple on/off switches

A system can stay operational during an AS outage by:

- Keeping announced **public health/status routes** up.
- Using an **unexpired verified positive cache** for low-sensitivity read operations per policy.
- Rejecting **write/admin/financial operations** that require fresh verification.
- Rate limiting and load shedding so the HTTP server continues serving authorized portions.
- Returning clear service-unavailable errors instead of forcing every user to re-login when the AS is broken.

These are **separate policies**, not a `security.enabled=false` flag.

## 5. Invariants of Safe Fallbacks

1. **No privilege escalation:** a cached principal must never gain extra scopes/roles/tenants beyond verified metadata.
2. **Never authenticate unknown tokens:** a token never introspected active and lacking a matching verified snapshot **creates no principal**.
3. **Never resurrect invalid tokens:** if the AS returned confirmed `active=false` or an authoritative revoke event arrived, never let an old snapshot pass.
4. **Never exceed expiry:** if `now >= exp` or the cache deadline passed, reject; an outage does not lengthen `exp`.
5. **Never cross trust domains:** use cached evidence only for the matching issuer, recipient/audience, and client/tenant policy.
6. **Never drop sender binding:** DPoP/mTLS-bound tokens must have their proof verified for the **current request**.
7. **Never skip authorization:** scope, route, ownership, and object permissions still execute.
8. **Never fabricate `active=false` from errors:** AS timeouts differ from confirmed inactive and need separate telemetry.
9. **Never mix AS credentials:** failover to another endpoint must stay within the trusted issuer group with valid dedicated caller auth.
10. **Never let test workarounds become production policy:** local test fallbacks must never be enabled globally in prod.
11. **Never extend TTL during an outage:** budgets must be fixed **before** the dependency fails.
12. **Never expose sensitive data:** public errors, logs, and metrics must exclude raw bearer tokens, secrets, and full introspection responses.

If any mandatory invariant cannot be proven, **deny**.

## 6. Fallback Decision Tree for a Request

```mermaid
flowchart TD
    A[Protected API nhận Bearer token T] --> B{Có token hợp lệ về transport?}
    B -->|Không / malformed| X[Authentication deny]
    B -->|Có| C{Có thông tin revoke/deny có thẩm quyền?}
    C -->|Có| X
    C -->|Không| D{Có verified positive snapshot còn hợp lệ?}
    D -->|Có| E{Route chấp nhận snapshot và các ràng buộc đều đạt?}
    E -->|Có| F[Tiếp tục scope và object authorization]
    E -->|Không| G{Trusted AS sẵn sàng?}
    D -->|Không| G
    G -->|Có| H[Gọi introspection qua HTTPS]
    G -->|Circuit open / outage| I{Có verified snapshot được policy cho phép fallback?}
    I -->|Có| F
    I -->|Không| U[Không thể xác minh: fail closed]
    H --> J{Kết quả AS?}
    J -->|active=false| X
    J -->|active=true| K{Metadata đạt policy?}
    K -->|Có| L[Lưu snapshot với TTL bounded]
    L --> F
    K -->|Không| X
    J -->|Transport/protocol failure| I
    F --> M{Route scope, tenant, object policy đạt?}
    M -->|Có| P[Permit request]
    M -->|Không| Y[Authorization deny]
```

This diagram shows **policy logic**, not the exact Spring filter order. A cache hit may be served before calling the AS per cache policy; if an operation requires fresh verification, skip the cache. Along the failure path, **fallback never skips metadata checks**.

### 6.1. An important detail about ordering

If this very request just received **`active=false`** from the AS (or knows the token was revoked from a trusted source), **do not** fall back to a cached `active=true`. Fallback is strictly for **inability to verify due to classifiable dependency faults**, never to override a fresh negative verdict.

### 6.2. What if both a cache hit and a revocation event occur?

A system with invalidation/tombstones must give priority to the authoritative revoke state. A cache hit cannot override a tombstone with a newer version. Without strong consistency guarantees, bound TTLs tightly and consider fail-fresh for sensitive operations.

## 7. Classifying Introspection Outcomes Accurately

| Situation | AS HTTP result | Token-state evidence present? | Fallback policy |
|---|---|---|---|
| Active verified | 200, JSON `active=true`. | Yes, metadata checks remain. | May store bounded snapshot; route policy governs use. |
| Inactive confirmed | 200, JSON `active=false`. | Yes, verdict is inactive for caller. | **Forbidden to use old positive snapshot** to override. |
| JSON `active` is string or missing. | 200 malformed response. | Insufficient. | Fail closed; policy might allow a valid existing snapshot, though protocol errors often make risk policies block fallback. |
| Wrong RS Client authentication. | AS 401/403. | No trustworthy introspection result. | Fail closed; by default do not treat as transient network outage. |
| AS rate-limited. | AS 429. | No token state. | Degrade/limit; controlled fallback if verified snapshot is unexpired. |
| AS internal error. | AS 500/502/503. | No token state. | Bounded fallback only when all conditions pass; else deny. |
| DNS/connect/read timeout. | No usable HTTP result. | No. | Bounded fallback per policy or deny. |
| Invalid TLS hostname/cert. | Transport trust failure. | No. | **Block**; never trust-all. Strict policies should not trigger auto-fallback here. |
| Redirect to another host. | HTTP 301/302/307/308. | No. | Never follow automatically with token/secret; treat as config/trust issue. |
| Issuer/audience mismatch. | 200 `active=true` but resource policy fails. | Has metadata, invalid for this RS. | **Never fall back** using old results for the wrong resource. |
| Insufficient scope. | 200 `active=true` insufficient scope. | Token active, lacks permission. | Never inflate scope; authorization denial. |
| Cached snapshot expired. | No fresh AS call needed to know TTL ended. | No longer policy-accepted evidence. | **Do not use**. |

**Very important:** Even though RS credential errors, TLS failures, invalid JSON, and AS 5xx must all block unverified new tokens, **each carries a different risk level**. Production policies may block fallback entirely on **trust/integrity failures**, allowing bounded caching only on classified **availability** outages.

## 8. Distinguishing Fail Closed, Fail Open, and Bounded Cached Fallback

### 8.1. Fail closed

```text
if (tokenValidationEvidenceUnavailable):
    rejectProtectedRequest()
```

This is the **safe default**. It may return HTTP 503 for dependency unavailable under a configured error contract, though Spring defaults do not necessarily return 503 on their own.

### 8.2. Fail open — anti-pattern

```java
// KHÔNG DÙNG: cấp quyền khi AS không phản hồi
try {
    return delegate.introspect(token);
} catch (Exception ignored) {
    return authenticatedPrincipalWithAllAuthorities();
}
```

This turns an AS outage into an open door for junk, revoked, or stolen tokens.

### 8.3. Bounded cached fallback

```text
if AS is unavailable:
    snapshot = verifiedStore.find(rawToken, trustedContext)
    if snapshot exists and
       snapshot.isWithinPreviouslyApprovedDeadline(now) and
       snapshot.matchesIssuerAudienceAndTenant() and
       not snapshot.isKnownRevoked() and
       routePolicy.allowsCachedVerification() and
       senderProofIsValidForCurrentRequest():
        use snapshot's ORIGINAL verified principal/authorities
    else:
        fail closed
```

Reuse only **pre-existing evidence still accepted by policy**, never turning missing evidence into new permissions.

### 8.4. Fail fresh

For operations like revoking credentials, transferring funds, or changing IAM, the system may demand **fresh online verification** per request. During an AS outage, **deny/service unavailable**, even if a cached snapshot still has a few seconds of TTL left. This is an **action-based security policy**, not a Spring Security default.

## 9. When Is Fallback Strictly Forbidden?

A hard-stop table, overriding any availability argument:

| Condition | Conclusion |
|---|---|
| Missing Bearer token on protected route. | Reject. |
| Token parse failure, malformed/ambiguous request. | Reject. |
| AS just returned confirmed `active=false`. | Reject. |
| Token known revoked via trusted AS commit/event. | Reject, never use old entry. |
| `exp` passed or cache deadline expired. | Reject. |
| Snapshot lacks issuer/audience evidence per contract. | Reject. |
| Snapshot from AS-B while route trusts only AS-A. | Reject. |
| Snapshot for Billing while operation is on Tasks. | Reject. |
| Current scope/role insufficient. | Reject authorization. |
| Sender-bound proof invalid/missing. | Reject authentication. |
| Object/tenant ownership fails. | Reject authorization. |
| Route has **fresh-required** policy. | Never use cached fallback. |
| Cache shows integrity/version/tombstone conflict. | Reject. |
| Credential/protocol/TLS integrity suspected compromised. | Never switch to "allow all"; incident policy may disable fallback. |

Note: learning `active=false` from the AS does not tell you the exact reason (unknown/expired/revoked/caller policy). Yet it is **sufficient to deny access**.

## 10. What Must a Verified Snapshot Contain?

Never cache just a Boolean `active=true` and blindly grant access. Provenance and metadata are needed to check policies.

Illustrative logical structure:

```json
{
  "result": "ACTIVE_VERIFIED",
  "trusted_issuer_id": "auth-main",
  "recipient": "tasks-resource-server",
  "audiences": ["https://tasks-api.example.com"],
  "subject_type": "user",
  "subject_id": "user-42",
  "client_id": "tasks-web",
  "scopes": ["tasks:read"],
  "token_type": "access_token",
  "token_expires_at": "2030-01-01T00:00:00Z",
  "verified_at": "2029-12-31T23:59:50Z",
  "cache_not_after": "2029-12-31T23:59:55Z",
  "source": "AS_INTROSPECTION",
  "grant_epoch": 12
}
```

This is an **illustrative custom schema**, not an RFC 7662 standard or built-in Spring structure.

Roles of the fields:

- **Provenance:** which AS/recipient/trust domain produced the result?
- **Audience/issuer:** does it apply to the RS handling this request?
- **Principal/scopes:** exact verified permissions, never inflated.
- **`token_expires_at`:** never use past token expiration.
- **`verified_at`:** age of the evidence; supports security audits.
- **`cache_not_after`:** absolute cutoff for policy-permitted reuse, even during outages.
- **Grant/token version:** supports tombstones/invalidation when the AS provides them.
- **Sender binding:** must be checked **every request**, rather than storing `cnf` and skipping proofs.

### 10.1. Do not assume the AS returns all these standardized fields

RFC 7662 defines `active` and optional metadata. If the RS needs `aud`, `exp`, or `token_type`, establish a **contract with the AS or equivalent trusted binding**. Never invent metadata when the AS omits it.

### 10.2. Is caching the principal always safe?

A cached `OAuth2AuthenticatedPrincipal` may contain PII and unneeded attributes. Store minimal data, protect caches with ACLs/TLS/encryption-at-rest per threat model, set retention, and avoid embedding unverified object permissions into principals.

### 10.3. Never cache principals directly across applications

A Java in-process object is not automatically compatible with Redis serializers or different Spring versions. For distributed caches, use an explicit, versioned, integrity-protected schema, deserialize strictly, and validate policies before constructing principals.

## 11. TTL: Bounding Fallback Lifetime Before an Outage Occurs

Suppose:

```text
Token exp:              10:05:00
Last successful check:  10:00:00
Max verified-cache TTL: 5 seconds
Current time:           10:00:03

Allowed cache deadline = 10:00:05
At 10:00:03: có thể dùng nếu policy cho phép.
At 10:00:06: không được dùng, dù AS vẫn outage.
```

An illustrative upper bound:

\[
T_{\mathrm{cache\_not\_after}} \le
\min\!\left(T_{\mathrm{token\_exp}},
T_{\mathrm{verified\_at}} + T_{\mathrm{policy\_TTL}},
T_{\mathrm{revocation\_budget\_deadline}}\right)
\]

**Not a mandatory RFC formula**; it is one way to express guardrails. Revocation staleness is an **end-to-end property**; TTL is one of several components.

### 11.1. Never allow "TTL expired, extend it on AS outage"

```text
BAD:
  cache_expires_at = now + 5s whenever AS timeout

GOOD:
  cache_expires_at = fixed deadline from previous successful verification
  AS timeout does not move deadline
```

If every failed request resets the TTL, a revoked bearer token can remain accepted indefinitely during an outage.

### 11.2. Clocks and clock skew

- `exp` per token profiles is usually epoch seconds in introspection metadata.
- RS nodes must sync clocks using NTP or equivalent.
- Some caches support monotonic deadlines for local elapsed-time TTLs; when comparing wall-clock timestamps, still check expiry properly.
- Never add unbounded grace periods to mask clock skew.
- In multi-region setups, prevent drifted nodes from stretching fallbacks.

### 11.3. Tokens without `exp`?

If the AS omits `exp`, a short cache TTL still needs a trustworthy maximum-validity policy/contract, never assuming the token lives forever. For sensitive operations, choose fail-fresh if no safe upper bound can be determined.

## 12. Revocation SLOs Govern Fallback TTLs

Suppose the system requires: **a revoked token must be rejected by all RS instances within 5 seconds after the authoritative AS commit**.

```text
10:00:00 RS introspect T => active=true, cache TTL 4s.
10:00:01 AS commit revoke T.
10:00:02 AS event invalidation đang transit.
10:00:03 RS có thể còn dùng cache nếu event chưa đến.
10:00:04 Cache deadline -> RS không dùng snapshot cũ nữa.
```

With a 30-second cache TTL, even with an invalidation mechanism, a dropped event leaves the token active for 30 seconds, violating the 5-second requirement.

### 12.1. Multi-layer lag

Effective revocation time includes at least:

```text
AS authoritative revoke commit
  -> AS store/cache/replica visibility
  -> event publication/transport if any
  -> RS cache invalidation or TTL expiry
  -> time of RS final authorization decision
```

**Measuring only HTTP 200 on `/revoke` does not prove the RS blocked the token**.

### 12.2. "Instant" guarantees cannot rely on positive caching alone

If **zero staleness** after revocation commit is required, an RS trusting cached positive evidence without strong consistency cannot meet it. Design online/strong-consistency verification, pre-decision version checks, or accept reduced availability when the AS is unreachable.

### 12.3. Fallback policies and emergency incidents

During suspected widespread credential compromise, the Security team may **temporarily disable cached fallbacks** system-wide or for a client/tenant, switching to **fresh required** to reduce risk. This policy needs governance, rollout, access controls, and auditing—never a Client-controlled header.

## 13. Risk Tiers: Not Every Endpoint Gets the Same Fallback Policy

| Route/operation (illustrative) | Sensitivity | Suggested policy during AS outage |
|---|---|---|
| Properly designed public `GET /actuator/health`. | Low, exposes no user data. | No bearer dependency; restrict health details. |
| `GET /api/catalog/public`. | Low if genuinely public. | May serve independently; never open extra routes. |
| `GET /api/tasks/me`. | Contains user data. | May consider bounded verified cache per threat model. |
| `GET /api/tasks/{id}`. | Potentially tenant-sensitive. | Needs object policy; cache only while unexpired and approved. |
| `POST /api/tasks`. | Creates data. | Consider fresh-only or very short bounded cache per product needs. |
| `DELETE /api/tasks/{id}`. | Destructive operation. | Typically prefer **fresh verification required**. |
| `POST /api/users/{id}/change-password`. | High sensitivity. | **Fail fresh**; extra verification per security policy. |
| `POST /api/admin/rotate-keys`. | Very high privilege. | **No cached-bearer fallback**. |
| `POST /api/payments/transfer`. | Financial risk. | **Fail fresh**, may require step-up/transaction authorization. |
| `POST /oauth2/revoke` at AS. | Controls token state. | Must not be guarded merely by an arbitrary RS cache. |

These decisions are **architectural examples, not industry-wide mandates**. Sensitivity must be evaluated against real data, business invariants, attacker models, and legal/compliance obligations.

### 13.1. A pitfall with method/path policies

Classifying all `GET`s as low risk leaves an endpoint like `GET /api/export-all-customers` critically exposed. Never assign policies by HTTP verb alone.

### 13.2. Authorization must protect at the object level

An active token with `SCOPE_tasks:read` still must not read another tenant's task. Cached introspection **does not cache arbitrary object permissions**; ownership/tenant checks must still run in the business layer.

### 13.3. Use a route-aware authorization layer

`OpaqueTokenIntrospector` receives only the token and typically **does not know which route is being called**. Do not hack `HttpServletRequest`/`ThreadLocal` into the introspector to toggle global cached fallback unpredictably. Instead, build an explicit verified-evidence policy and enforce route-level **freshness requirements** in Spring's authorization manager/method layer, or split into distinct `SecurityFilterChain`/introspectors with controlled routing.

## 14. Cache Key Trustworthiness: Token Strings Lack Context

A cache mechanism must prevent mixing trust domains:

```text
Token T, AS-A, recipient Tasks  -> verified scope=tasks:read
Token T, AS-B, recipient Billing -> unknown/different metadata

Không được cache key chỉ là T nếu hai context khác nhau.
```

One option:

```text
key = HMAC_SHA256(
    serverSideCacheKey,
    issuerPartition + "|" +
    resourceServerRecipient + "|" +
    tokenKind + "|" +
    rawOpaqueToken
)
```

**This is pseudocode**, requiring unambiguous field boundary encoding, key rotation, and key-scoping.

### 14.1. Why use HMAC instead of raw tokens?

A raw Bearer token is a credential; if Redis keys or cache diagnostics leak, attackers can replay it directly. HMAC with a protected key reduces the risk of recovering raw tokens from cache keys, yet **does not replace cache access controls**, and the digest remains a linkable identifier.

### 14.2. Namespacing with multiple tenants

A multi-tenant RS must establish trusted issuer/tenant/recipient policy bindings before looking up the cache. Never allow a Client to supply an arbitrary namespace to look up another tenant's cached principal.

### 14.3. Distinguish tokens from sessions

Never use only `sub=user-42` as a cache key. One user can hold multiple access tokens with different scopes, audiences, expirations, and revocation states. Caching `active=true` by user ID can wrongly grant privileges to a fresh or revoked token.

### 14.4. Syncing TTL between L1 and L2

If using L1 local + L2 Redis, deadlines across tiers must not extend each other. Never assign a fresh 5s TTL when promoting an entry from L2 to L1 if only 1s of original validity remains.

## 15. Negative Caching Is Not Authentication Fallback

Negative caching records `active=false` for **fast denial**, never to grant access:

```text
AS HTTP 200 active=false   => có thể cache DENY ngắn.
AS HTTP 5xx/timeout        => không cache như confirmed inactive.
AS HTTP 401 caller-auth    => không cache như token invalid.
```

### 15.1. Why classify?

If an AS outage lasts 30 seconds and the RS caches every timeout as `active=false` for 10 minutes, legitimate users remain locked out after AS recovery while dashboards falsely report a "token revocation spike".

### 15.2. Negative caching must be bounded

Attackers can send millions of distinct bogus token strings; creating a negative cache entry for each causes memory/Redis DoS. Enforce size bounds, admission/rate limits, short TTLs, and avoid logging raw tokens.

### 15.3. Never override confirmed denial with a cached allow

When the AS returns `active=false` for T, **do not fall back to a cached `active=true`** assuming the AS is glitching. That is a **valid protocol verdict**, not a dependency outage. If AS replication inconsistency causes false negatives, fix AS consistency rather than letting the RS admit tokens from stale results.

## 16. Retries: Improving Verification, Not Elevating Access

Retries can soften the impact of brief glitches, yet also worsen outages if unbounded.

| Result | Retry? | Reason |
|---|---|---|
| `active=false`. | No. | Authoritative negative token verdict. |
| Verified `active=true`. | No. | Verdict obtained; proceed to authorization. |
| AS HTTP 401/403 caller-auth. | Do not retry identically. | Wrong secret/permission/config. |
| AS HTTP 429. | May use backoff if latency budget permits. | Avoid thundering herds. |
| AS HTTP 500/502/503. | May do bounded retries after jitter. | Transient availability failure. |
| Connect timeout/refused. | May do bounded retries to trusted host. | Never route to untrusted AS. |
| TLS cert/hostname mismatch. | Never with TLS disabled. | Trust boundaries must never drop. |
| Malformed `active` JSON. | Never indefinitely. | Protocol bug/integration fault. |
| Wrong `aud`/scope. | Never to gain access. | Resource policy will not change on retry. |

### 16.1. Total waiting time

If each request timeout is 2 seconds, 3 retries can burn at least 6 seconds before even counting backoff. Enforce an **overall authentication deadline**, not just per-attempt read timeouts.

### 16.2. Client retries after API errors

If the RS returns 503 during an AS outage, the OAuth Client should not continuously refresh tokens, since the AS token endpoint may also be down. Use exponential backoff + jitter + request idempotency and cap concurrency.

### 16.3. Single-flight when many requests share a token

If 500 requests hit a cache miss on the same T, coalesce one in-flight introspection by **token digest + trusted context**. Still enforce max waiter counts and total budgets so one hot token cannot pin all threads.

## 17. Circuit Breakers: Fallback Still Needs Evidence

A circuit breaker may have states:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure threshold theo rolling window
    OPEN --> HALF_OPEN: Hết recovery wait / policy
    HALF_OPEN --> CLOSED: Probe thành công
    HALF_OPEN --> OPEN: Probe lỗi
```

Understand clearly:

- **CLOSED:** call the AS normally.
- **OPEN:** stop calling the AS until policy allows probing; never infer tokens active.
- **HALF_OPEN:** allow a small number of probes to check recovery.
- **AS returning `active=false`:** is a **valid protocol result**, never treated as an **availability failure** to trip the circuit.
- **AS timeout/5xx:** may count as dependency failures.
- **AS 401 caller auth:** a config/security failure; alert and potentially halt rather than endlessly retrying.
- **TLS trust error:** needs incident/config remediation, never falling back to HTTP/anonymous.

### 17.1. Breakers do not replace cache policies

```text
Circuit OPEN + verified cached result còn hạn + allowed route:
    có thể dùng snapshot sau đầy đủ checks.

Circuit OPEN + no cached result:
    fail closed.

Circuit OPEN + revoked token:
    reject.

Circuit OPEN + route fresh-required:
    fail closed.
```

### 17.2. Breaker scope

Partition by **trusted AS cluster/issuer**, never sharing one breaker so an AS-A outage blocks AS-B when both domains are independent. Yet keep partitions bounded so untrusted tenant labels cannot spawn infinite breaker instances.

### 17.3. Timeouts during half-open

Probes need bounded concurrency and deadlines; never use real user tokens as "random health probes" and write responses/metadata into logs. Synthetic AS health probes may follow contract, yet a successful health probe never proves all user tokens are valid.

## 18. Bulkhead, Backpressure, and Load Shedding

Even a fail-closed system can self-inflict an outage if each request waits too long on the AS.

### 18.1. Bulkhead

Cap concurrent introspection calls, e.g., with a semaphore or bounded HTTP connection pool. Requests exceeding capacity reject fast **without granting a principal**, instead of tying up more threads.

### 18.2. Queues and timeouts

If the RS has 400 servlet threads and the AS slows down, 400 unauthenticated requests can pin threads for long periods. Use bounded queues/waits, rate limiting, and deadlines across edge/RS/HTTP client.

### 18.3. Load shedding and responses

Shedding requests under overload may return 429 or 503 per contract. Not every shed request is `invalid_token`; telemetry must separate capacity exhaustion from token state.

### 18.4. Quotas by verified caller?

Before authentication, the RS cannot trust user identity. Apply IP/network/risk rate limits mindful of IP spoofing/NAT and dedicated policy. Post-verification, apply per-client/subject rate limits; never put raw tokens in metric labels.

### 18.5. Protecting the AS itself

RS instances can enforce breakers/retry limits; the AS needs client-level quotas, introspection throughput capacity, TLS/authentication enforcement, and anti-abuse controls. Never let a Client with bogus tokens drive unbounded DB lookups.

## 19. Trusted Failover Differs from "Trying Another AS"

If an AS exposes multiple replicas for the same issuer:

```text
https://introspect-a.auth.example.com
https://introspect-b.auth.example.com
```

The RS may select a backup endpoint **only when**:

1. Both endpoints belong to a pre-configured **trusted issuer/AS group**.
2. Caller credentials are accepted and managed by the AS within that domain.
3. TLS/hostname verification and egress allowlists hold.
4. Token state/replicas/`active` semantics are consistent per SLO.
5. No auto-following redirects to hosts outside the registry.
6. Never treating `active=false` from endpoint A as a reason to "query B until one says true".
7. Retries/failover fit within the overall deadline without causing duplicate storms.

### 19.1. Dangerous failover in multi-issuer environments

A token from issuer A must never be sent to issuer B just because A is experiencing an outage. Opaque token strings do not prove their issuer; routing must rely on **trusted context**.

### 19.2. Backup AS replication lag

If the backup replica lags behind revocation commits, endpoint B may return `active=true` for a revoked token. Therefore "having a backup AS" does not automatically guarantee safe fallback; measure consistency and invalidate caches.

### 19.3. DNS and regional routing

Service discovery can shift traffic to another AS replica automatically. Check truststores, certificates, AS caller authorization, endpoint metadata disclosure, privacy, and commit visibility. Never assume "same domain" guarantees synchronized state.

## 20. Invalidations and Tombstones Prevent Token Resurrection

A common race condition:

```text
T0: RS bắt đầu introspect T, nhận state version 7 ở replica cũ.
T1: AS commit revoke T, state version 8.
T2: Revoke event đến RS cache, xóa key T.
T3: Introspection từ T0 trả active=true (version 7).
T4: RS ghi active=true vào cache sau khi đã xóa.
```

**Merely deleting the key upon revocation is insufficient**. Prevent older snapshot versions from overwriting newer tombstones using versions/CAS, epochs, fencing tokens, or an equivalently consistent architecture.

### 20.1. Example version update rule

```text
if token_revoked_tombstone.version >= incoming_snapshot.version:
    do not cache incoming_snapshot
    do not authorize with incoming_snapshot

if incoming_snapshot.timestamp exceeds allowed age:
    do not cache/authorize
```

Be careful: does every AS provide a standard `version` field in RFC 7662? **No.** This is an internal/extension feature when designed and accurately supplied by the AS.

### 20.2. Never allow stale positive caches after a known revocation

If the RS received an authoritative revoke event for token T, never use the older positive entry just because cache TTL remains. Tombstone/revoke state must win.

### 20.3. Never write the access token itself into revoke events/logs

Revoke events can carry a protected digest or context-bound opaque internal ID, avoiding broadcasting raw bearer tokens across messaging buses to every consumer. Event integrity/access control and data retention matter.

## 21. Sender-Constrained Tokens: Fallbacks Never Skip Per-Request Proofs

With pure **Bearer tokens**, whoever holds the string can use it while active. With **DPoP/mTLS-bound access tokens**, the RS must verify proof of possession:

- **DPoP:** proof signature, `htm`/`htu`, `iat`, `jti`/nonce, `ath`, and key binding per RFC 9449.
- **mTLS:** certificate/key binding per RFC 8705 and proxy trust boundaries.
- **Replay controls:** never rely solely on cached `cnf` metadata while skipping the current request's proof.

A cached introspection result proves the token was previously active; it **does not verify** the new request's DPoP proof or mTLS certificate. Fallback is only allowed when **both conditions** hold: token state evidence is fresh enough per policy **and** the sender proof is valid.

## 22. Scope and Object Authorization in Degraded Mode

Example token T verified with:

```json
{
  "active": true,
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "sub": "user-42",
  "exp": 1893456000
}
```

During an AS outage, if T holds a valid snapshot:

- `GET /api/tasks/42` may pass **authentication** if the route permits cached fallback.
- `DELETE /api/tasks/42` requiring `tasks:delete` must still return **403**.
- `GET /api/tasks/task-owned-by-user-99` must still be rejected by business authorization.
- `GET /api/billing/invoices` must be rejected due to wrong audience/resource.
- `POST /api/admin/change-role` may demand fresh verification and refuse cached fallbacks.

**Fallbacks must never turn `SCOPE_tasks:read` into `ROLE_ADMIN`, invent new scopes, or waive object/tenant rights to "reduce load".**

## 23. Threat Model: Attackers May Intentionally Trigger Outages to Reuse Old Tokens

A fail-open system hands attackers a clear target: **make the AS unavailable**, then present revoked, expired, or invalid tokens.

Attack scenario:

1. Attacker steals bearer token T.
2. Token owner detects it and revokes T at the AS.
3. Attacker triggers or exploits an AS/RS network outage.
4. RS switches on "temporary accept all" or extends positive TTL indefinitely.
5. Attacker continues calling protected APIs.

### 23.1. Intentional risk when using cached fallback

Even a **bounded** verified cache has a staleness window: if the AS revokes at t1, the RS may remain unaware until TTL/event arrival. Never describe fallback as "an absolute guarantee against revoked tokens"; it is a **bounded trade-off**.

### 23.2. Security acceptance must be approved

Policies should document:

- Which routes permit cached fallback.
- Maximum TTL and expiration upper bound.
- Revocation SLO and security impact if breached.
- Trusted AS/recipient/tenant sources.
- Who is authorized to toggle the policy in production.
- Alerts, monitoring, rollback, and periodic reviews.
- Incident overrides switching to fresh-only when token-theft risk rises.

### 23.3. A config flag `fallback.enabled=true` is not self-securing

A custom YAML variable is only configuration data. It does not implement verified-cache trust, revocation protections, sender bindings, or authorization. Without code enforcing invariants and tests, that flag can become a **bypass path**.

## 24. SLOs and SLIs: Measuring Whether Fallback Is Truly Safe

| Metric | How measured | What it detects |
|---|---|---|
| `introspection_success_rate` | AS verified results / attempts. | Dependency health. |
| `introspection_dependency_error_rate` | Classified timeout/5xx/TLS/caller auth errors. | Outage vs. broken config. |
| `introspection_latency_p95_p99` | Outbound request duration per trusted AS. | When breakers/bulkheads are needed. |
| `verified_fallback_total` | Count of valid snapshots used in degraded mode. | Degree of reliance on caches. |
| `fallback_denied_total` | Absent/expired snapshot/trust mismatch/fresh-only route. | Insufficient evidence. |
| `fallback_snapshot_age_seconds` | Age of permitted snapshots. | Actual staleness. |
| `fallback_deadline_remaining_seconds` | Time left until policy deadline. | Near-expiry risk. |
| `known_revoke_bypass_total` | Must always be 0; test/alert if positive snapshot overrides tombstone. | Critical vulnerability. |
| `revocation_effective_delay_seconds` | AS commit → final RS denial. | Meeting revocation SLO? |
| `breaker_open_seconds` | Duration each AS breaker stays open. | Dependencies and overload. |
| `bulkhead_rejected_total` | Requests unable to wait on introspection. | Capacity/DoS. |
| `authz_denied_total{rule_class}` | Post-authentication scope/object/tenant denials. | Keep authn distinct from authz. |

Avoid attaching raw tokens, `sub`, emails, full IPs, or HMAC fingerprints to metric labels. For security events needing correlation, store in protected audits with appropriate access controls and retention.

### 24.1. Do not mislead dashboards with 401 statuses

AS HTTP 401 due to a wrong RS Client secret differs from Resource Server HTTP 401 `invalid_token` returned to the Client. Separate `as_http_status` and `rs_http_status` by outcome source.

### 24.2. Revocation propagation tests must run under outage conditions

A practical test approach: issue T, verify/cache, revoke at AS, sever RS→AS connectivity, and observe when RS instances start rejecting T per policy. If TTL exceeds SLO, the architecture fails even if filters handle HTTP statuses cleanly.

### 24.3. Budgets are not just averages

A p99 latency spike, retry storm, or single-region lag can breach the SLO even when averages look fine. Measure by region/trusted issuer/risk tier and peak workload.

## 25. Spring Boot Opaque Resource Server Configuration

A Servlet Resource Server can configure `application.yml`:

```yaml
spring:
  application:
    name: tasks-resource-server
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}
```

These are **Spring Boot built-in properties** for opaque introspection in standard Boot 3.x releases. They **do not automatically create caches, circuit breakers, TTL fallbacks, or route-level fresh-only policies**.

### 25.1. Dependencies

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

To use Resilience4j or a caching library, add the corresponding dependencies and configure/wire them explicitly. Never assume `spring-boot-starter-oauth2-resource-server` includes a circuit breaker or distributed cache.

### 25.2. Custom policy configuration

```yaml
app:
  security:
    opaque:
      trusted-issuer: "https://auth.example.com"
      expected-audience: "https://tasks-api.example.com"
      normal-positive-cache-ttl: 3s
      max-degraded-snapshot-age: 3s
      revoke-staleness-budget: 5s
      connect-timeout: 500ms
      response-timeout: 800ms
      introspection-max-concurrency: 64
      allow-cached-fallback-for-low-risk-reads: true
      require-fresh-for-admin: true
```

**All `app.security.opaque.*` keys are custom**, not standard Spring Security properties. A Boolean named "allow cached fallback" **will not guarantee safe fallback** unless code enforces TTL, trust context, route policies, revoke events, and fail-closed rules.

Values are **illustrative discussion points**; 800ms timeouts, 3s TTLs, or concurrency 64 are not universal defaults for all systems.

### 25.3. Never give security flags an accept-all default

Avoid:

```yaml
app:
  security:
    opaque:
      expected-audience: "*"
      allow-on-introspection-error: true  # PHẢN VÍ DỤ
```

Good design **fails startup** if expected audience/trusted issuer/credentials are invalid or critical policies are missing.

## 26. Where to Place Fallback in Spring Security

```mermaid
flowchart TD
    REQ[HTTP Bearer request] --> CHAIN[SecurityFilterChain]
    CHAIN --> BF[BearerTokenAuthenticationFilter]
    BF --> PROVIDER[OpaqueTokenAuthenticationProvider]
    PROVIDER --> INTRO[Resilient OpaqueTokenIntrospector]
    INTRO --> VERIFIER[Typed remote verification client]
    VERIFIER --> AS[Trusted AS HTTPS introspection]
    INTRO --> CACHE[Verified snapshot store]
    INTRO --> REVOKE[Revoke index / tombstones]
    INTRO --> POLICY[Cache TTL / issuer / audience checks]
    INTRO -->|Verified principal only| AUTHZ[Request/method authorization]
    AUTHZ --> DOMAIN[Object & tenant authorization]
    INTRO -->|No valid evidence| DENY[Authentication failure / safe error]
```

An important design point: **`OpaqueTokenIntrospector` receives the token**, with no standard parameter for the HTTP route/method. If you want **fresh-only for admin operations**, it is usually easier to prove safety by:

- Separating a `SecurityFilterChain` with a **fresh introspector** for sensitive routes.
- Separating a cached introspector for routes permitting bounded snapshots.
- Or building a policy layer with guaranteed authenticated context and request action classification, never using untrusted HTTP headers to choose protection levels.

Never rely on ad-hoc `ThreadLocal` state inside the introspector to decide permissions by pathname, as it breaks easily with async execution and multiple filter chains.

## 27. Strongly Typed Outcomes: Active, Inactive, Unavailable, Integrity Failure

A dangerous mistake is catching every exception and then querying the cache:

```java
// PHẢN VÍ DỤ: mọi lỗi đều xem là lỗi mạng có thể fallback.
try {
    return delegate.introspect(rawToken);
} catch (RuntimeException any) {
    return cache.getOrAllow(rawToken);
}
```

That snippet can resurrect `active=false` tokens, mask trust failures, or let malformed schemas pass.

Instead, classify the **remote outcome before deciding fallback**.

### 27.1. Outcome model

```java
// Các kiểu minh họa Java 17, không phải class của Spring.

sealed interface RemoteOutcome
    permits VerifiedActive, VerifiedInactive,
            TemporarilyUnavailable, TrustOrProtocolFailure {}

record VerifiedActive(
    VerifiedSnapshot snapshot
) implements RemoteOutcome {}

record VerifiedInactive() implements RemoteOutcome {}

record TemporarilyUnavailable(
    String safeReasonClass
) implements RemoteOutcome {}

record TrustOrProtocolFailure(
    String safeReasonClass
) implements RemoteOutcome {}
```

In an implementation, `VerifiedActive` is constructed only after the AS returns schema-valid `active=true` and metadata satisfies trust policy. `VerifiedInactive` comes only from an **authoritative AS `active=false` response**. `TemporarilyUnavailable` covers classified timeouts/5xx/429s. `TrustOrProtocolFailure` includes TLS trust errors, redirects to unfamiliar hosts, JSON/schema errors, or AS caller auth misconfigurations per policy.

### 27.2. Responsibilities of the HTTP adapter

```text
TrustedRemoteVerifier.verify(token) -> RemoteOutcome

1. Gọi fixed/allowlisted HTTPS AS endpoint.
2. Authenticate RS introspection caller.
3. Giới hạn redirect/size/timeouts.
4. Parse HTTP status và JSON active Boolean chính xác.
5. Phân biệt active=false vs không thể xác minh.
6. Kiểm đúng issuer/audience/type/expiry contract.
7. Không in token, Basic secret hoặc response PII.
8. Không cấp principal trong nhánh unavailable/error.
```

**This is an internal interface/contract to implement**; `NimbusOpaqueTokenIntrospector` does not automatically expose all these outcome classes. When using a built-in introspector, the adapter must handle exceptions matching your pinned version and verify via integration tests, **never matching by exception message strings**.

### 27.3. Never downgrade trust errors to availability errors

An AS HTTP 401 may mean the RS client secret rotated; a TLS hostname mismatch may mean misconfiguration or MITM. Never lump them into "transient outage, trust cache" when strict policies forbid it.

## 28. Reference Design: Java Structure for Verified Cached Fallback

An **illustrative design** separating responsibilities for testability:

```java
import java.time.Instant;
import java.util.Optional;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

// Snapshot chỉ tồn tại sau một lần introspection active đã xác minh.
record VerifiedSnapshot(
    OAuth2AuthenticatedPrincipal principal,
    String trustedIssuer,
    String expectedAudience,
    Instant tokenExpiresAt,
    Instant verifiedAt,
    Instant cacheNotAfter,
    long stateVersion
) {}

interface VerifiedSnapshotStore {
    Optional<VerifiedSnapshot> find(String protectedKey);
    void put(String protectedKey, VerifiedSnapshot value);
    void invalidate(String protectedKey);
}

interface RevocationLedger {
    // Version/tombstone do AS hoặc control-plane tin cậy phát.
    boolean isKnownRevoked(String protectedKey, long snapshotVersion);
}

interface TokenKeyDeriver {
    // Trả protected HMAC digest có issuer/recipient context.
    String derive(String rawToken, String trustedIssuer, String recipient);
}

interface TrustedRemoteVerifier {
    // Transport đã phân loại chính xác result và trust/protocol failures.
    RemoteOutcome verify(String rawToken);
}
```

### 28.1. Why not store only `principal`?

Without `verifiedAt` and `cacheNotAfter`, code cannot tell whether an entry exceeded its staleness budget. Without issuer/recipient bindings, cache mix-ups occur. Without revocation versions/tombstones, stale writes can resurrect tokens.

### 28.2. A policy method should be easy to test independently

```java
import java.time.Clock;
import java.time.Instant;

final class SnapshotEligibility {

    private final Clock clock;
    private final RevocationLedger revocations;
    private final String trustedIssuer;
    private final String expectedAudience;

    SnapshotEligibility(
        Clock clock,
        RevocationLedger revocations,
        String trustedIssuer,
        String expectedAudience
    ) {
        this.clock = clock;
        this.revocations = revocations;
        this.trustedIssuer = trustedIssuer;
        this.expectedAudience = expectedAudience;
    }

    boolean canUse(
        String protectedKey,
        VerifiedSnapshot snapshot
    ) {
        Instant now = clock.instant();

        // Không dùng khi đã tới hạn token hay hạn cache.
        if (!now.isBefore(snapshot.tokenExpiresAt())) {
            return false;
        }
        if (!now.isBefore(snapshot.cacheNotAfter())) {
            return false;
        }

        if (!trustedIssuer.equals(snapshot.trustedIssuer())) {
            return false;
        }
        if (!expectedAudience.equals(snapshot.expectedAudience())) {
            return false;
        }

        if (revocations.isKnownRevoked(
            protectedKey,
            snapshot.stateVersion()
        )) {
            return false;
        }

        return true;
    }
}
```

**Limitations of the example:**

- `RevocationLedger.isKnownRevoked` with missing data or ledger outages does not prove the token is unrevoked. Ledger **freshness/consistency** must be part of the threat model. For critical operations, fail fresh.
- `expectedAudience` is the binding verified upon storage; still check exact membership from AS verified metadata.
- `principal`/authorities must reflect **verified, least-privilege** metadata.
- If a token lacks `exp`, use a separate trusted validity upper bound; never invent `Instant.MAX` for convenience.
- `Instant` uses wall-clock time; production must ensure clock synchronization, monotonic cache expiration, and skew policies.
- For sender-bound tokens, **per-request proofs** are verified outside the cache.
- Object/tenant permission tables must be checked on every operation, not only during introspection.

### 28.3. Fresh-only policies do not belong in global eligibility

`SnapshotEligibility` only answers "is the snapshot still valid within bounds?". Route policy must also answer **"does this operation permit cached evidence?"**. A snapshot eligible for GET must not automatically be used for DELETE/admin.

## 29. Reference Design: Fallback Algorithm Handling Confirmed Inactive Properly

Clean, reviewable pseudocode:

```text
function introspectWithSafeFallback(token, trustedContext, routePolicy):
    protectedKey = HMAC(token, trustedContext)

    if knownAuthoritativeRevoke(protectedKey):
        deny()

    if routePolicy.allowsCache:
        snapshot = verifiedStore.find(protectedKey)
        if snapshot is eligible and proofForCurrentRequestValid:
            return verifiedPrincipalWithOriginalAuthorities(snapshot)

    outcome = trustedRemoteVerifier.verify(token)

    if outcome is VerifiedInactive:
        verifiedStore.invalidate(protectedKey)
        denyInvalidToken()  // KHÔNG fallback

    if outcome is VerifiedActive:
        snapshot = outcome.snapshot
        ensureTrustedContextAndAudienceAndExp(snapshot)
        ensureNotKnownRevoked(snapshot.version)
        storeWithPreviouslyFixedDeadline(snapshot)
        return snapshot.principal

    if outcome is TrustOrProtocolFailure:
        // Policy nghiêm ngặt có thể chặn mọi fallback.
        failClosedWithSafeError()

    if outcome is TemporarilyUnavailable:
        if routePolicy.requiresFresh:
            failClosed()
        snapshot = verifiedStore.find(protectedKey)
        if snapshot is eligible and proofForCurrentRequestValid:
            return snapshot.principal  // Bounded fallback
        failClosed()

    failClosed()
```

### 29.1. Why look up cache both before and after the remote call?

When the cache holds a sound verified snapshot, we avoid calling the AS. When the cache missed yet a concurrent transaction just stored a snapshot before our remote call failed, rechecking the cache may be allowed per consistency policy. **However, never recheck after `active=false`**, and prevent stale writes/tombstone overwrites.

### 29.2. Do not let every exception fall into `TemporarilyUnavailable`

Typed classifiers must isolate malformed `active`, AS Client authentication 401/403s, unknown redirects, and TLS integrity failures. When unsure about classification, it is safer to **fail closed without cache fallback** than to guess.

### 29.3. Scope and issuer in cached evidence

Snapshots must hold accurate metadata, while route policy keeps checking `hasAuthority("SCOPE_tasks:read")` and business object authorization. Never let the introspector add extra authorities during fallback.

### 29.4. Validate snapshots upon retrieval

Even though `VerifiedSnapshotStore` is written only by trusted code, Redis metadata can corrupt or mismatch schemas. If `cacheNotAfter`, issuer/`aud`/`exp` is missing or the version fails to parse, **reject the snapshot** instead of defaulting to a fake safe state.

## 30. Integrating `OpaqueTokenIntrospector` with Typed Policies

A Spring Security integration can implement `OpaqueTokenIntrospector` as follows (reference model requiring the interfaces from Sections 27–28 and integration tests):

```java
import java.util.Optional;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

final class BoundedFallbackOpaqueTokenIntrospector
    implements OpaqueTokenIntrospector {

    private final TrustedRemoteVerifier remote;
    private final VerifiedSnapshotStore store;
    private final TokenKeyDeriver keys;
    private final SnapshotEligibility eligibility;
    private final String issuer;
    private final String recipient;

    BoundedFallbackOpaqueTokenIntrospector(
        TrustedRemoteVerifier remote,
        VerifiedSnapshotStore store,
        TokenKeyDeriver keys,
        SnapshotEligibility eligibility,
        String issuer,
        String recipient
    ) {
        this.remote = remote;
        this.store = store;
        this.keys = keys;
        this.eligibility = eligibility;
        this.issuer = issuer;
        this.recipient = recipient;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        String key = keys.derive(token, issuer, recipient);

        Optional<VerifiedSnapshot> cached = store.find(key);
        if (cached.isPresent() &&
            eligibility.canUse(key, cached.get())) {
            return cached.get().principal();
        }

        RemoteOutcome outcome = remote.verify(token);

        if (outcome instanceof VerifiedActive active) {
            VerifiedSnapshot s = active.snapshot();

            // Eligibility cũng phải kiểm snapshot vừa xác minh.
            if (!eligibility.canUse(key, s)) {
                throw new BadOpaqueTokenException(
                    "Token is not accepted by this resource"
                );
            }

            store.put(key, s);
            return s.principal();
        }

        if (outcome instanceof VerifiedInactive) {
            store.invalidate(key);
            throw new BadOpaqueTokenException(
                "Token is not active"
            );
        }

        if (outcome instanceof TemporarilyUnavailable) {
            // Có thể có snapshot mới do một request khác đã lưu.
            Optional<VerifiedSnapshot> second = store.find(key);
            if (second.isPresent() &&
                eligibility.canUse(key, second.get())) {
                return second.get().principal();
            }

            // Không tạo principal giả khi AS outage.
            throw new OAuth2IntrospectionException(
                "Token verification temporarily unavailable"
            );
        }

        // Trust/protocol failures không tự kích hoạt fallback.
        throw new OAuth2IntrospectionException(
            "Trusted token verification failed"
        );
    }
}
```

### 30.1. Reading the code's boundaries accurately

The code above **illustrates a bounded-cached introspector for routes approved for caching**. It **must not** be used as the application-wide default bean if admin/payment/write operations require fresh verification.

In addition to implementing the unimplemented interfaces above, production requires:

- **Enforcing deadlines** inside `TrustedRemoteVerifier` when constructing snapshots.
- Verifying exact issuer/audience/type/expiry rather than accepting any remote `active=true`.
- Ensuring `VerifiedSnapshotStore.put` is a **version-fenced atomic write** when the AS emits revoke events.
- Halting use of snapshots with known revoke tombstones or state conflicts.
- Enforcing sender-binding policy **on the current request**.
- Configuring failure mappings and safe HTTP responses (Spring defaults do not guarantee 503).
- Controlling HMAC key lifecycles, anti-DoS, cache resource caps, and concurrency.
- A mechanism to monitor/cancel fallback during integrity incidents.

**Never copy this code into production without completing those invariants and tests.** It is explanatory documentation, not a published security library.

### 30.2. A subtle race to solve during integration

If a snapshot gets stored right after a revoke event arrives between `eligibility.canUse` and `store.put`, a race still exists. Production must use **atomic fencing/CAS/versioning** rather than trusting a check-then-write, especially with distributed caches.

### 30.3. Why can't exceptions automatically guarantee 503?

`OAuth2IntrospectionException` traverses Spring Security/Servlet error handling depending on version/config. Final HTTP output depends on filters, authentication entry points, and exception mappings; if 503 is required, build an explicit mapping layer and test it. Throwing an exception with the text "temporarily unavailable" **does not automatically change the status code**.

### 30.4. No-cache operations need a distinct introspector

For admin/fresh-only paths, use an introspector that calls the AS and returns a verified principal solely from that request's remote call; **never read positive caches to grant access** during an AS outage. If the AS returns inactive or fails, fail closed.

## 31. `SecurityFilterChain` Separating Fresh-Only and Cached-Fallback Policies

Conceptual Spring Security 6.x Servlet wiring example:

```java
package example.tasks.security;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ResilienceSecurityChains {

    @Bean
    @Order(1)
    SecurityFilterChain criticalApi(
        HttpSecurity http,
        @Qualifier("freshIntrospector")
            OpaqueTokenIntrospector fresh
    ) throws Exception {
        http
            .securityMatcher("/api/admin/**", "/api/payments/**")
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS
            ))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/admin/**")
                    .hasAuthority("SCOPE_admin:write")
                .requestMatchers("/api/payments/**")
                    .hasAuthority("SCOPE_payments:execute")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> opaque.introspector(fresh))
            );
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain tasksReadApi(
        HttpSecurity http,
        @Qualifier("boundedFallbackIntrospector")
            OpaqueTokenIntrospector bounded
    ) throws Exception {
        http
            .securityMatcher("/api/tasks/**")
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS
            ))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:read")
                .anyRequest().denyAll() // writes không fallback
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> opaque.introspector(bounded))
            );
        return http.build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain fallbackDeny(HttpSecurity http)
        throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll()
        );
        return http.build();
    }
}
```

### 31.1. This is illustrative routing, not a complete production config

- The `OpaqueTokenIntrospector` beans must be defined properly elsewhere, with named qualifiers and clear dependency injection (no circular references).
- `csrf.disable()` is suitable only for Bearer-only APIs not relying on browser cookie/session auth; BFF apps with CSRF need a different policy.
- Public health/CORS preflight are omitted in this example and must be configured/separated per requirements.
- `/api/tasks/**` in this example only permits **GET**; writes are denied, not because "Tasks writes never happen" but because they need a separate **fresh chain**.
- When using object-level policies, enforce them at the service/method layer.
- Multiple chains require testing `@Order` and `securityMatcher` with negative tests so new routes are never exposed accidentally.
- API method availability varies across Spring Security releases; compile-test against yours.

### 31.2. Also test unauthenticated requests

A route matching no chain might remain unprotected by Spring Security if no fallback exists. Test direct requests to every API version/new path without tokens, with wrong audience, and with wrong scope.

### 31.3. Verify fallback truly does not apply to admin

Simulate an AS timeout with a verified snapshot for token T. `GET /api/tasks/me` may pass within TTL if domain policies hold, yet `POST /api/admin/change-role` must **deny/unavailable**, even if the token has admin scope and an unexpired snapshot, because of the fresh-only chain.

## 32. Custom HTTP Client: Timeouts and Transport Trust

A Spring Security 6.x implementation can use the framework-provided introspector with custom `RestOperations`:

```java
package example.tasks.security;

import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.web.client.RestOperations;

@Configuration
class IntrospectionHttpConfig {

    @Bean("freshIntrospector")
    OpaqueTokenIntrospector freshIntrospector(
        RestTemplateBuilder builder,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String secret
    ) {
        RestOperations rest = builder
            .basicAuthentication(clientId, secret)
            .setConnectTimeout(Duration.ofMillis(500))
            .setReadTimeout(Duration.ofMillis(800))
            .build();

        return new NimbusOpaqueTokenIntrospector(uri, rest);
    }
}
```

**Limitations:** Constructor/method names may change or be deprecated in other Spring versions. `basicAuthentication` does not cover every Client authentication profile such as mTLS/`private_key_jwt`; test interoperability/special-character encoding. This snippet creates no circuit breaker, pool sizing, response size limit, cache, exact audience check, or fallback on its own.

### 32.1. Never allow TLS failover to HTTP

If AS certificate validation fails, never retry `http://.../introspect` or disable hostname verification; raw bearer tokens and RS secrets would leak.

### 32.2. Never auto-follow redirects to unfamiliar hosts

The HTTP client must prevent automatically POSTing tokens to endpoints outside the trusted registry. "The AS returned 307" does not prove the new host is approved.

### 32.3. AS HTTP 401 when RS credentials are wrong

Stop retrying with the same credentials and never treat the user token as invalid. Fail closed, alert caller auth/config rotation; under strict cached-fallback policies, integrity/credential failures are normally grounds to block automatic fallback until root cause is confirmed.

## 33. Typed Verifier: Strict Parsing Before Creating `VerifiedActive`

```text
HTTP request to AS:
    POST trusted URL
    form token, optional token_type_hint
    authenticate RS caller over HTTPS

HTTP response:
    if 200:
        require JSON object
        require active is Boolean
        if active == false:
            return VerifiedInactive
        require resource-policy metadata / trusted binding
        validate issuer, aud, type, expiry
        construct least-privilege principal
        compute fixed cache deadline
        return VerifiedActive(snapshot)

    if 401/403:
        return TrustOrProtocolFailure(CALLER_AUTH_CONFIG)

    if 429/5xx/timeout:
        return TemporarilyUnavailable(typed reason)

    if TLS integrity/schema mismatch/untrusted redirect:
        return TrustOrProtocolFailure(typed reason)

    else:
        return TrustOrProtocolFailure(HTTP_PROTOCOL_ERROR)
```

### 33.1. `token_type_hint` is only a hint

Sending `token_type_hint=access_token` does not prove the token actually is an access token. If the AS accepts refresh/ID tokens and the RS skips checking token kind, token confusion can occur.

### 33.2. Never accept string `active="true"`

`active` in RFC 7662 is a Boolean. Returning HTTP 200 with strings `"true"`/`"false"`, number `1`, `null`, or missing `active` must be treated as a **protocol failure**, never silently coerced to verified active.

### 33.3. `exp` and optional introspection fields

Not every AS returns `exp`. If cache policy demands an upper bound yet the AS omits it, rely on another trusted contract/source or **do not cache for fallback**. Never assume "no `exp` = never expires".

### 33.4. Response authentication context

Proper TLS server verification combined with authenticated RS caller/AS permissions establishes trust; however, if proxies/debug interceptors alter responses, deployment-specific response schema/integrity checks are still required. Never trust a JSON `active=true` arriving from an untrusted host.

## 34. Testing Policies Using Simulated Time

A fallback test cannot merely assert "when the AS times out, the API still returns 200". It must verify **deadlines** and **trust**.

### 34.1. Testing with `Clock.fixed`

Suppose:

```text
snapshot:
  verified_at     = 2029-12-31T23:59:50Z
  cache_not_after = 2029-12-31T23:59:55Z
  token_exp       = 2030-01-01T00:00:00Z

At 23:59:54Z => eligible for low-risk route
At 23:59:55Z => not eligible
At 00:00:00Z => token expired
```

Instead of `Thread.sleep(6000)`, inject a `Clock` into `SnapshotEligibility` and use a fake clock.

### 34.2. Kotlin/Java-style pseudocode test

```text
given snapshot verified at T0, cache_deadline=T0+5s
and revocationLedger reports no known revoke
and trust context matches

when clock=T0+4s:
    eligibility.canUse == true

when clock=T0+5s:
    eligibility.canUse == false

when issuer mismatches:
    eligibility.canUse == false

when audience mismatches:
    eligibility.canUse == false

when revoke tombstone version >= snapshot version:
    eligibility.canUse == false
```

### 34.3. Do not test only `cache.get`

An entry existing in Redis does not prove it is still valid or permitted. Tests must traverse **policy validation** and confirm real HTTP requests create no principal when policy checks fail.

## 35. Integration Testing with a Mock Authorization Server

MockMvc `opaqueToken()` or `@WithMockUser` bypasses token authentication; they **do not exercise remote HTTP clients**. To test real fallback:

1. Start the Spring Boot app with a fake AS introspection endpoint injected via test config.
2. Send a **raw synthetic Bearer token** over HTTP.
3. Fake AS verifies `POST`, form token body, and RS caller credentials.
4. Fake AS returns active true/false/5xx/timeouts per test.
5. Verify cache state, breaker state, and RS HTTP responses.
6. Verify **the controller never runs** when denial is expected.
7. Test clocks/revocation events and route-level policies.

### 35.1. Scenario A — Fresh token during AS outage

```text
Given:
  AS timeout / breaker OPEN
  T-new không có verified positive snapshot

When:
  GET /api/tasks/me Bearer T-new

Then:
  Authentication DENIED / unavailable
  Controller NOT invoked
  No principal created
  No negative-cache entry "inactive" fabricated
```

### 35.2. Scenario B — Cached token still matching policy

```text
Given:
  T-known được AS verify active vào T0
  Snapshot issuer/aud/scope/expiry đúng
  cacheNotAfter = T0+3s
  no known revoke
  Route GET /api/tasks/me allows bounded snapshot

When:
  AS outage tại T0+1s

Then:
  Request có thể được cho phép nếu object policy đạt
  Metrics ghi VERIFIED_FALLBACK
  Snapshot deadline vẫn T0+3s, không bị gia hạn
```

### 35.3. Scenario C — Deadline expires during outage

```text
Given:
  T-known snapshot cacheNotAfter = T0+3s
  AS vẫn outage tại T0+4s

Then:
  Request denied/unavailable
  Controller NOT called
  No update cacheNotAfter = T0+7s
```

### 35.4. Scenario D — Confirmed inactive overrides cache

```text
Given:
  T-known cached active=true
  Trusted AS later returns HTTP 200 {"active":false}

Then:
  Invalidate cached positive snapshot
  Reject T-known
  Do NOT use old active=true as fallback
```

### 35.5. Scenario E — Admin fresh-only

```text
Given:
  T-admin has cached verified active scope admin:write
  AS outage

When:
  POST /api/admin/change-role

Then:
  Fresh-only route rejects/unavailable
  Cached snapshot does not authorize admin action
```

## 36. Failure Taxonomy Tests by AS HTTP Status

| AS/transport response | Expected RS internal outcome | Fallback allowed? |
|---|---|---|
| HTTP 200 `active=true`. | `VerifiedActive`. | No fallback needed, use verified result. |
| HTTP 200 `active=false`. | `VerifiedInactive`. | **No**. |
| HTTP 200 `active="true"`. | `TrustOrProtocolFailure`. | No by default. |
| HTTP 401 RS Client credentials. | `TrustOrProtocolFailure`/caller auth error. | No by default. |
| HTTP 403 RS introspection permission. | `TrustOrProtocolFailure`. | No by default. |
| HTTP 429 throttled. | `TemporarilyUnavailable` per policy. | Only unexpired verified cache. |
| HTTP 500/502/503. | `TemporarilyUnavailable`. | Only unexpired verified cache. |
| TCP connect timeout. | `TemporarilyUnavailable`. | Only unexpired verified cache. |
| DNS failure. | `TemporarilyUnavailable` if trusted endpoint and policy permits. | Only unexpired verified cache. |
| TLS hostname mismatch. | `TrustOrProtocolFailure`. | No by default; never trust-all. |
| HTTP 307 to untrusted host. | `TrustOrProtocolFailure`. | No by default; never follow. |
| Oversized response. | `TrustOrProtocolFailure`. | No by default. |
| Expired cache hit. | Invalid. | **No**. |
| Known revoke tombstone. | `VerifiedInactive`/deny state. | **No**. |

These **custom** outcome classes are not built-in Spring Security APIs. Actual Spring exception mappings may vary; run integration tests on pinned versions.

## 37. Concurrent Request and Cache Invalidation Race Tests

### 37.1. Stale-write after revocation

```text
Test thread A:
    starts remote introspection at stateVersion=7
    waits before writing cache

Test thread B:
    AS commits revoke version=8
    delivers revoke tombstone, invalidates cache

Release thread A:
    attempts cache put active=true/version=7

Expected:
    Atomic version check refuses put
    No RS request can authenticate with stale snapshot
```

### 37.2. Testing across multiple RS nodes

If each RS keeps an L1 local cache, deleting Redis L2 alone does not purge L1 entries. Test invalidation events, TTL upper bounds, shard/node restarts, and network partitions.

### 37.3. Lost invalidation event

Simulate a queue dropping a revoke event. Once the token is revoked, TTL must still bound staleness within the accepted SLO if event delivery is not guaranteed.

### 37.4. Revoke tombstone retention

If tombstones are purged too early and a stale active snapshot gets rehydrated from a replica/backup, the token can resurrect. Retention/version epochs must fit token lifetimes and recovery threat models.

### 37.5. Multiple legitimate requests with the same token

Do not equate a Bearer token used multiple times with malicious replay; valid bearer tokens are routinely reused across requests within their lifetime. What matters are expiry/revocation/sender constraints and contextual anomalies.

## 38. Game Day: Simulating an AS Outage Without Disabling Authentication

A drill suitable for staging:

1. Issue synthetic opaque token T and verify active.
2. Send a fresh uncached request with T-unknown.
3. Sever the RS→AS network route or make mock AS return 503.
4. Confirm T-unknown is **denied**, creating no principal.
5. Confirm T-known is allowed for a low-risk route **only while `cacheNotAfter` has not passed**.
6. Confirm admin/fresh-only routes do not fall back.
7. Advance the fake clock past `cacheNotAfter`; confirm T-known is denied.
8. Restore the AS; verify normal requests track fresh token state.
9. Revoke T at the AS; confirm cache invalidation or TTL causes the RS to deny within SLO.
10. Verify dashboards log dependency outage, fallback allows, deny reasons, and latency.
11. Verify logs contain no raw Bearer tokens or RS Basic secrets.
12. Verify automated rollback/feature management never flips on `permitAll`.

**Never run game days with live tokens and a production AS without proper operational change approvals.** If executed in production, enforce blast-radius controls, change windows, synthetic probes, and incident readiness.

## 39. Case Study A — Team Enables `permitAll` During AS Outage

### 39.1. Context

Tasks RS depends on the AS. The AS suffers a 10-minute network outage, and protected API traffic returns errors. The team temporarily edits `SecurityFilterChain.anyRequest().permitAll()`.

### 39.2. Consequence

All protected routes become accessible without valid Bearer tokens; that is a **fail-open vulnerability**, not a safe fallback.

### 39.3. Fix

- Restore request authorization and fail closed.
- Apply rate limiting/circuit breakers to prevent thread exhaustion.
- If a pre-outage verified cache exists and policy permits, use bounded positive fallback for low-risk routes.
- Isolate fresh-only admin/write operations.
- Audit access logs to assess whether unauthenticated requests executed during the outage.

### 39.4. Lesson

Availability must never be restored by **removing authentication requirements**.

## 40. Case Study B — Adding 5 Minutes of TTL on Every AS Timeout

### 40.1. Context

A developer implements fallback:

```text
if AS.timeout:
    cache.setExpiry(T, now + 5 minutes)
    return cachedPrincipal
```

An AS outage lasts 2 hours; every request keeps renewing the cache, leaving a token revoked in the first hour accepted throughout.

### 40.2. Root cause

**Sliding TTL during outages** turns an old snapshot into non-expiring proof.

### 40.3. Fix

Set an **immutable `cacheNotAfter`** at the moment of successful introspection. Reusing a snapshot must never reset the deadline; clamp to token `exp` and the revocation budget. Once expired, fail closed.

### 40.4. Lesson

Bounded fallback must enforce a **fixed deadline derived from verified evidence**, not from when the dependency failed.

## 41. Case Study C — AS HTTP 401 Treated as Inactive Token

### 41.1. Context

The AS rotates Tasks RS's `client-secret`. An RS pod still holds the old secret. Every outbound `POST /introspect` gets AS HTTP 401.

### 41.2. Mistake

The system classifies all `401`s as `invalid_token`, negative-caches user access tokens for 15 minutes, and forces Clients to re-login.

### 41.3. Result

The AS never confirmed `active=false`; the fault was **RS introspection caller authentication**. Even after fixing the secret, valid tokens stay rejected due to erroneous negative caches.

### 41.4. Fix

- Separate **AS HTTP 401** from **RS HTTP 401**.
- Never negative-cache AS caller-auth errors as inactive tokens.
- Fail closed when AS has not verified tokens; never use `permitAll`.
- Follow proper secret-manager rotation/rollout procedures and test synthetic introspection.
- Alert on `CALLER_AUTH_ERROR` classification and monitor recovery.

### 41.5. Lesson

**A Resource Server authentication error when calling the AS is not proof that a user's Access Token was revoked.** Fallback policies require typed outcomes rather than matching colliding HTTP status codes.

## 42. Case Study D — Admin Request Slips Through Cache During AS Outage

### 42.1. Context

The application uses one `OpaqueTokenIntrospector` with cached fallback across all routes, including:

```http
POST /api/admin/grant-role HTTP/1.1
Authorization: Bearer opq_ADMIN_TOKEN
```

The admin token introspected `active=true` three seconds ago. An AS outage hits right after admin privileges were revoked; the RS continues using the snapshot.

### 42.2. Problem

For IAM privilege-granting operations, business policy may require **fresh verification** and current privileges from the authoritative source. A TTL-valid snapshot is insufficient for that policy.

### 42.3. Fix

Separate a **fresh-only `SecurityFilterChain`/introspector** for admin routes, refusing cached fallbacks when the AS is unavailable. Add method authorization and query actual privilege state from the authoritative IAM/policy store when actions demand strong consistency.

### 42.4. Lesson

**Having an unexpired snapshot** does not mean **every operation is permitted to fall back**. Security must be defined per action/data sensitivity.

## 43. Case Study E — Stale Replica Returns Active After Revocation

### 43.1. Context

The AS runs a primary DB and an introspection replica. After revocation:

```text
Primary: T.revoked=true, version 22
Replica: T.active=true, version 21 (replication lag)
```

The RS fails over to the backup AS replica. The backup returns `active=true` and the RS caches a new snapshot.

### 43.2. Impact

A just-revoked token remains accepted; if cached long, exposure extends beyond replication lag itself.

### 43.3. Fix

- The AS introspection contract must deliver authoritative revocation visibility within SLO.
- Use version/grant fencing or revoke tombstones when trusted version sources exist.
- Fail over across AS replicas only once consistency is verified.
- Keep TTLs short and measure commit→deny per region.
- For critical operations, consider targeting only the authoritative/fresh endpoint.

### 43.4. Lesson

**Switching endpoints to raise availability must never lower the trustworthiness of revocation state.**

## 44. Case Study F — Cache Key Lacks Issuer/Recipient

### 44.1. Context

A gateway shares Redis across Tasks and Billing with cache key:

```text
SHA256(rawToken)
```

Billing introspected T and saved `active=true`. Tasks uses the same key and fetches the cached entry, even though T was never issued for Tasks.

### 44.2. Risk

Cross-resource **token substitution** and metadata leakage. An opaque token active for Billing has no inherent authority for Tasks.

### 44.3. Fix

- HMAC digest incorporating trusted issuer/recipient/tenant context and a protected key.
- Cache policy verifies exact audience and permissions on the Resource Server.
- Never share principal objects across services/tenants.
- Test that Billing tokens cannot access Tasks, even when both hit cache.

### 44.4. Lesson

**Fallback must preserve trust boundaries**; "sharing caches for performance" can create bypasses.

## 45. Case Study G — TLS Error Handled as an Ordinary Outage

### 45.1. Context

The AS certificate rotated while the RS truststore was not updated. A developer enables "ignore certificate errors" or switches to HTTP so introspection keeps working.

### 45.2. Impact

The RS may send **raw bearer tokens and Client authentication credentials** to an unverified endpoint, opening MITM/exfiltration risks.

### 45.3. Fix

- Fail closed on TLS integrity failures.
- Fix the certificate chain/truststore and hostname configuration.
- Never auto-follow redirects to hosts outside the trust registry.
- Use out-of-band verified config rollouts and mTLS/client-auth reviews.
- If secret/token exposure is suspected, trigger incident response and rotate/revoke per policy.

### 45.4. Lesson

**Failover and fallback must never break the secure channel** to keep API uptime up.

## 46. Fallback Testing Matrix: 76 Scenarios

Tests must verify not only HTTP status, but also **authentication principals, controller side effects, AS call counts, snapshot deadlines, policy tiers, revoke events, and logging**.

| # | Category | Scenario | Expectation |
|---|---|---|---|
| 1 | Token | Protected route without Bearer token. | 401/challenge; no principal created. |
| 2 | Token | Malformed Bearer header. | Reject; do not attempt cached fallback. |
| 3 | Token | Unknown token T-new, AS timeout. | Deny/unavailable, no cached principal. |
| 4 | Token | Token T-new, circuit breaker OPEN. | Deny, never fake active. |
| 5 | Token | AS returns HTTP 200 `active=false` for T. | Reject, no fallback to old positive entry. |
| 6 | Token | AS returns `active=true` with valid metadata. | Pass validation, continue authz. |
| 7 | Token | `active` returns String `"true"`. | Protocol failure, no coercion. |
| 8 | Token | `active` missing/null/number. | Protocol failure, fail closed. |
| 9 | Token | Token `exp` has passed. | Reject even if cache entry exists. |
| 10 | Token | Token before `nbf` per contract. | Reject. |
| 11 | Cache | T verified active and `cacheNotAfter` in future. | Usable on low-risk routes. |
| 12 | Cache | T has `cacheNotAfter` equal to `now`. | Reject; deadline is exclusive. |
| 13 | Cache | T has `cacheNotAfter` in the past. | Denied during AS outage. |
| 14 | Cache | Snapshot has `tokenExpiresAt` less than `now`. | Reject. |
| 15 | Cache | Snapshot lacks `exp` when policy requires expiry. | Disallow indefinite fallback. |
| 16 | Cache | AS timeout, code tries extending TTL. | Test catches and blocks sliding extension. |
| 17 | Cache | AS 5xx, cache unexpired and policy permits. | Usable; never escalate scopes. |
| 18 | Cache | AS outage, cache expired by 1 ms. | Deny, no arbitrary grace. |
| 19 | Cache | AS unavailable, snapshot never AS-verified. | Deny. |
| 20 | Cache | Snapshot built from mock auth principal in prod. | Reject trust provenance. |
| 21 | Cache | Snapshot corrupt/schema deserialize mismatch. | Reject, no default allow. |
| 22 | Cache | T active result from AS-A, request trusts AS-B. | Reject cross-issuer. |
| 23 | Cache | T active for Billing, request hits Tasks. | Reject wrong audience. |
| 24 | Cache | Cache key uses only `sub` instead of token digest. | Test catches token mixing. |
| 25 | Cache | Cache key stores raw bearer string. | Security review/test fails. |
| 26 | Cache | HMAC key rotation while cache holds entries. | No leakage, controlled invalidation. |
| 27 | Cache | L1 local TTL reset from L2 TTL. | Never extends original deadline. |
| 28 | Cache | Positive cache entry has revoke tombstone. | Tombstone wins, reject. |
| 29 | Cache | Negative-cache confirmed `active=false`. | Deny with bounded TTL/capacity. |
| 30 | Cache | AS timeout stored as confirmed inactive. | Test fails; fix taxonomy. |
| 31 | Cache | Random token flood balloons negative cache. | Bounded admission/size/rate limit. |
| 32 | Cache | Snapshot verified for token kind refresh. | RS rejects token-type confusion. |
| 33 | Revocation | AS commits revoke, RS positive cache active. | Measure last-deny within SLO. |
| 34 | Revocation | Stale active write after revoke tombstone. | Version/CAS/fencing rejects. |
| 35 | Revocation | Queue drops revoke event. | TTL still caps staleness. |
| 36 | Revocation | Slow multi-region revoke propagation. | Alert if SLO breached. |
| 37 | Revocation | Old AS replica returns active after revoke. | Consistency controls detect it. |
| 38 | Revocation | RS restart reloads old cached snapshot. | Reject if deadline/version stale. |
| 39 | Revocation | AS backup restore predates revocation. | Never resurrect tokens per recovery policy. |
| 40 | Revocation | Security incident flips on fresh-only. | Cached fallback stops being used. |
| 41 | Operation | Low-risk GET with eligible snapshot. | Permitted only after object/tenant checks. |
| 42 | Operation | GET for another tenant's task. | Object policy denies despite cache hit. |
| 43 | Operation | DELETE needs `tasks:delete`, T has only `tasks:read`. | 403; never widen scopes. |
| 44 | Operation | POST admin on AS timeout with cached token. | Fresh-only denies. |
| 45 | Operation | Financial transfer during AS outage. | Fresh-required/unavailable. |
| 46 | Operation | Truly public health route. | Serves without token without exposing other APIs. |
| 47 | Operation | New versioned route matches no API chain. | Fallback default-deny. |
| 48 | Operation | Browser BFF uses cookies yet copied `csrf.disable()`. | Security review/test blocks missing CSRF. |
| 49 | Trust | Active token with `aud` suffix `.attacker.test`. | Exact match rejects. |
| 50 | Trust | Untrusted token issuer. | Reject. |
| 51 | Trust | Multi-issuer picks URI from unverified header. | Never sends token to attacker host. |
| 52 | Trust | AS 307 redirects outside trust domain. | Never follows with token/secret. |
| 53 | Trust | AS certificate hostname mismatch. | Fail closed; never downgrade to HTTP. |
| 54 | Trust | DPoP-bound token lacks fresh proof. | Reject; cache never waives proof. |
| 55 | Trust | mTLS-bound token lacks cert binding. | Reject. |
| 56 | Dependency | AS HTTP 401 wrong RS Client credentials. | Caller-auth error; not confirmed inactive. |
| 57 | Dependency | AS HTTP 403 RS unauthorized to introspect. | Fail closed; alert permission. |
| 58 | Dependency | AS HTTP 429 with `Retry-After`. | Bounded backoff; no fail open. |
| 59 | Dependency | AS HTTP 5xx. | Circuit counts failure; bounded fallback or deny. |
| 60 | Dependency | AS HTTP 200 `active=false`. | Not counted as availability failure. |
| 61 | Dependency | DNS failure. | Policy handles, never tries untrusted AS. |
| 62 | Dependency | Connect/read timeout. | Bounded latency, verified-only fallback. |
| 63 | Dependency | AS returns malformed JSON. | Protocol error, no default allow. |
| 64 | Dependency | AS returns oversized response. | Response limit, fail closed. |
| 65 | Resilience | Circuit OPEN without cache. | Deny, no bypass. |
| 66 | Resilience | Circuit HALF_OPEN admits only bounded probes. | Prevents retry floods. |
| 67 | Resilience | Retry `active=false`. | Never retry confirmed inactive. |
| 68 | Resilience | 5xx retry exceeds overall deadline. | Deadline enforcement; request fails closed. |
| 69 | Resilience | 500 concurrent requests with same T. | Single-flight/bounded waiters. |
| 70 | Resilience | 500 requests with distinct tokens. | Bulkhead/rate limiting, no memory exhaustion. |
| 71 | Resilience | Connection pool exhausted. | Shed load/fail closed, no fallback privilege. |
| 72 | Observability | Fallback permit logs raw token. | Log redaction test fails. |
| 73 | Observability | Metric label is `sub` or token digest. | Reject high-cardinality/privacy leakage. |
| 74 | Observability | AS HTTP 401 lumped into RS `invalid_token`. | Misclassified metrics -> test fails. |
| 75 | Integration | MockMvc `opaqueToken()` passes while AS HTTP client broken. | Raw Bearer + mock AS test catches it. |
| 76 | E2E | Issue → cache → outage → expire/revoke → deny. | No token extension, meets revocation SLO. |

### 46.1. Mandatory assertions

**When denying:**

- No authenticated principal created from errors/expired caches.
- Controller/business mutations never execute.
- No side effects such as DB writes, payments, or role changes.
- No tokens/RS secrets printed in HTTP bodies, logs, or traces.
- `cacheNotAfter` is never reset.

**When bounded fallback permits:**

- Evidence exists of a snapshot verified by the right AS/issuer/recipient.
- Token `exp` and cache deadline have not passed.
- Sender proof (if required by profile) is verified for the current request.
- Exact audience, scope, tenant, and object policies pass.
- `VERIFIED_FALLBACK` metric and snapshot age recorded without sensitive identifiers.
- Operation sits within an allowlisted risk tier.

### 46.2. Do not use MockMvc helpers to prove fallback works

`spring-security-test` `opaqueToken()` injects a mock authentication, **bypassing remote introspection and caching**. Fallback tests must send a **raw synthetic Bearer header** against a real AS stub/HTTP client in the test environment.

## 47. Runbook: Production AS Introspection Outage

### Step 1 — Identify failure source

Collect request ID, route template, region, AS alias, HTTP status class, latency, and circuit state. Never paste raw Bearer tokens/Client secrets into tickets.

### Step 2 — Classify token vs. dependency outcomes

```text
AS HTTP 200 {"active":false} => confirmed inactive; không fallback.
AS HTTP 200 {"active":true}  => resource validation + authorization.
AS HTTP 401/403              => RS caller credentials/permissions.
AS 429/5xx/timeout           => availability failure theo classifier.
TLS trust / malformed JSON   => integrity/protocol issue, policy chặn.
```

### Step 3 — Check trusted AS endpoint and credentials

Check ConfigData/profile/env overrides, AS URI, TLS certificates, RS secret rotation, and authorization policy. Never use Client-supplied AS URLs or disable TLS checks.

### Step 4 — Inspect live cached evidence

Report eligible snapshot counts by issuer/recipient, max age, cache deadlines, `exp`, and revoke tombstones. Never print raw tokens/PII to count them.

### Step 5 — Confirm active fallback policy

Verify which low-risk routes allow bounded snapshots and which fresh-only routes do not. Never loosen permissions via `permitAll` or expose extra routes during an incident.

### Step 6 — Protect RS and AS capacity

Lower bounded concurrent introspection, rate-limit abuse, and adjust circuit breakers/connection pools per reviewed policy. Never raise retries to infinity.

### Step 7 — Special check for revocation incidents

If the AS outage coincides with a credential compromise/revocation incident, **disable cached fallback** per emergency policy if token-state freshness can no longer be trusted. All sensitive operations must fail fresh.

### Step 8 — Monitor SLOs

Track requests using verified fallback, snapshot age, cache deadlines, total dependency errors, error budgets, and effective revocation delay. Once a snapshot expires, **deny immediately** without extending.

### Step 9 — Recover AS

Verify HTTPS/token introspection with synthetic tokens, caller authentication, active/inactive responses, and latency. Allow bounded half-open probes; never turn AS health into "all tokens active".

### Step 10 — Return to normal mode

Confirm cache/trust states are valid and reconcile revoke events and versions/tombstones. If lost invalidation events are suspected, invalidate affected cache partitions instead of blindly reusing old entries.

### Step 11 — Check for sensitive data exposure

If HTTP logs/APMs captured raw bearer/Basic credentials or redirected to wrong hosts, execute the incident process: restrict access, revoke/rotate affected credentials, assess retention, and notify owners. Never promise backups are wiped before verifying.

### Step 12 — Postmortem

Document root cause (AS outage, network, config, caller auth, cache race, trust error), decisions, blast radius, revocation SLOs, missing tests, ownership, and new controls. Never write "token revoked" when only an AS timeout occurred.

## 48. Safe Fallback Architecture Checklist

1. Are introspection assurance levels and trusted ASes explicitly documented?
2. Does `active=false` always result in denial without falling back to an old snapshot?
3. Are AS network/429/5xx/timeouts classified separately from invalid tokens?
4. Are AS HTTP 401/403 caller credentials separated from Bearer invalid tokens?
5. Are TLS/redirect/schema integrity errors blocked per policy?
6. Is the default behavior when lacking sufficient evidence **fail closed**?
7. Is there any policy fabricating principals/allow-all during AS outages?
8. Are snapshots created solely from **verified active** responses with valid metadata?
9. Do snapshots carry trustworthy `verifiedAt`, `cacheNotAfter`, and `tokenExpiresAt`?
10. Can an outage reset/extend deadlines? If so, fix it.
11. Does TTL comply with the accepted revocation SLO?
12. Are AS replica/cache consistency verified during failover?
13. Do versions/tombstones/fencing prevent stale writes after revocation?
14. Do cache keys use protected digests and issuer/recipient contexts?
15. Are raw tokens kept out of Redis keys/logs/metrics?
16. Does negative caching store only confirmed inactive with bounded TTL/cardinality?
17. Does multi-tenant/issuer routing rely on trusted context?
18. Are exact audience/issuer/type and scopes checked from verified metadata?
19. Are sender-constrained token proofs checked on every request?
20. Do domain object ownership/tenant authorizations keep running during outages?
21. Do route-level critical operations demand fresh verification?
22. Are broad `permitAll`s or fallback chain bypasses eliminated?
23. Are timeouts, pool acquisitions, response sizes, and overall deadlines bounded?
24. Do retries avoid `active=false`/wrong scope/credential errors?
25. Does circuit breaker OPEN avoid meaning "skip authentication"?
26. Do bulkheads prevent AS outages from exhausting servlet threads?
27. Are admission/rate limits protecting against random-token floods?
28. Are public health/status routes isolated from protected APIs without leaking secrets?
29. Are logs/metrics free of raw Bearers, Basic credentials, and unneeded subjects/PII?
30. Are time tests written using fake clocks rather than long sleeps?
31. Are there raw Bearer + mock AS integration tests for 200/401/429/5xx/timeouts?
32. Are stale writes, lost invalidations, region failovers, and backup restores tested?
33. Are active tokens with right scope yet wrong audience/tenant/object tested?
34. Is admin fresh-only tested during an AS outage while snapshots remain unexpired?
35. Have SLOs and on-call runbooks undergone security review?
36. Is there an RBAC-controlled, audited emergency "disable fallback" switch?
37. Have YAML/env/profile precedence and secret rotation been tested?
38. Is an owner designated to approve per-operation risk tiers?

## 49. Common Misconceptions

| Misconception | Accurate explanation |
|---|---|
| "AS timeout means token `active=false`." | No; no token-state verdict was received. |
| "With a circuit breaker, the API stays safe and running." | Breakers only protect dependencies; they grant no permissions. |
| "Fail closed means shutting down the entire service." | Public routes may stay up, while protected operations must not bypass checks. |
| "Fail open is a normal fallback when OAuth fails." | It lets junk/revoked tokens access data. |
| "A cached active token stays usable through a 1-hour outage." | Only within the approved deadline, `exp`, and revocation staleness budget. |
| "Extending TTL on every AS timeout improves resilience." | Can resurrect revoked/expired tokens indefinitely. |
| "Caching just `active=true` is enough." | Needs verified provenance, issuer/`aud`, scope, expiry, tenant, and policy context. |
| "AS HTTP 401 means the user token was revoked." | Could mean wrong RS Client credentials. |
| "RS may use cached allow after AS returns `active=false`." | No, confirmed inactive must win. |
| "Negative caching is a fallback to keep returning 200." | Negative caching only speeds up rejections. |
| "Successful circuit half-open probes mean all tokens are valid." | Only proves partial dependency availability. |
| "Increasing retries infinitely stabilizes the AS." | Causes retry storms/cascades and blows deadlines. |
| "Any backup AS with the same logo is trustworthy." | Must be in the trust registry with matching issuer/caller auth and consistency. |
| "The same raw token string can share caches across ASes." | Requires issuer/recipient/tenant isolation. |
| "Deleting the Redis key on revocation is enough." | In-flight stale writes can repopulate it; fencing/versioning is needed. |
| "`GET` is always low risk and safe for cached fallback." | A GET exporting all customers can be highly sensitive. |
| "A cached principal suffices to call another tenant's API." | Exact audience and object/tenant authorization are still required. |
| "`scope=tasks:read` can become `tasks:write` when degraded." | Fallback never escalates permissions. |
| "DPoP proof is checked once when caching a token." | Proof must be verified per request per profile. |
| "HTTP 503 from RS means invalid token." | Can mean AS dependency unavailable under custom error mapping. |
| "Spring Boot built-in auto-enables caching/circuit breakers." | Requires explicit config/code/dependencies and tests. |
| "A `fallback.enabled=true` flag is self-securing." | Without enforced invariants, it can become a bypass. |
| "MockMvc `opaqueToken()` proves AS outage fallback." | That helper fabricates a principal; raw Bearer integration tests are needed. |
| "Having a version field eliminates the need for TTL/SLOs." | Versions/tombstones can lag or drop; TTL remains a guardrail. |
| "During an incident, disable TLS verification to get introspection running again." | Never; breaks channel trust and leaks tokens/secrets. |

## 50. Self-Check Questions

**1.** When AS introspection times out and the RS has never verified token T, may a principal be created from T?  
**Answer:** No. There is no verified evidence; fail closed.

**2.** AS returns HTTP 200 `{"active":false}`, while the RS holds a positive snapshot for T. May it fall back?  
**Answer:** No. Confirmed inactive must take precedence and the old cache entry must be invalidated.

**3.** A positive snapshot has `cacheNotAfter=10:00:05`, and an AS outage occurs at 10:00:04. May it be used?  
**Answer:** Possibly on policy-permitted routes, provided token `exp`, issuer/`aud`, revocation checks, and all authorization checks pass.

**4.** If the next request arrives at 10:00:06 while the AS is still out, what happens?  
**Answer:** Do not use the expired snapshot; fail closed without extending TTL.

**5.** Why does even a TTL-bounded fallback still carry risk?  
**Answer:** The AS may revoke the token right after the RS caches active; the RS only learns once the cache expires or invalidation arrives. An accepted revocation staleness budget is required.

**6.** Does an OPEN circuit breaker mean the RS lets requests through protected APIs?  
**Answer:** No. It may only use a policy-valid verified snapshot or reject.

**7.** Why isn't `GET /api/export-customers` low-risk by default?  
**Answer:** The HTTP method GET does not indicate data/operation sensitivity; routes must be classified by real risk.

**8.** Can admin role-changing during an AS outage use a cached admin token?  
**Answer:** If policy requires fresh verification, no—even if the snapshot is unexpired.

**9.** Can an active token issued for Billing use Tasks's cache fallback?  
**Answer:** No. Exact audience/resource binding must match; never cross resources.

**10.** Does an AS HTTP 401 during introspection prove T expired?  
**Answer:** No; it may mean wrong RS caller secret/permissions, with no verdict on the user token.

**11.** Can you negative-cache AS HTTP 500 as `active=false`?  
**Answer:** No, that is a dependency error.

**12.** Why must cache keys include issuer/recipient context?  
**Answer:** To prevent mixing verified metadata and privileges across different ASes/RSes/tenants.

**13.** Is `sub=user-42` a good enough cache key for all of a user's access tokens?  
**Answer:** No; the same user can hold multiple tokens with different `aud`/scopes/expirations/revocation states.

**14.** If a DPoP-bound token hits a verified positive cache, must the new request's proof still be checked?  
**Answer:** Yes, proof/key/URI/method/replay policies still run on every request.

**15.** Why do negative caches need bounded cardinality?  
**Answer:** Attackers can flood millions of random tokens and exhaust memory.

**16.** An AS has two replicas and the backup holds stale active state after revocation. Is automatic failover safe?  
**Answer:** No. Trusted issuer binding and authoritative revocation consistency meeting SLO are required.

**17.** What do versions/tombstones accomplish in a cache?  
**Answer:** They prevent stale active snapshots from being written or accepted after a newer revocation version.

**18.** Should Spring fallback be enabled via `anyRequest().permitAll()`?  
**Answer:** Absolutely not; rely solely on verified evidence and route authorization.

**19.** Does Spring Security's `OpaqueTokenIntrospector` directly know the HTTP route/method?  
**Answer:** Its main contract takes only the token; separate chains/freshness policies explicitly rather than hacking request context inside the introspector.

**20.** Does a MockMvc `opaqueToken()` test prove cached fallback works?  
**Answer:** No; use raw synthetic Bearer tokens and mock AS/HTTP client integration tests.

**21.** Why is an overall deadline needed for retries?  
**Answer:** Per-attempt timeouts plus multiple retries/backoffs can hold servlet threads past the SLO.

**22.** When the AS TLS certificate is untrusted, should you fall back just like a normal 5xx?  
**Answer:** Strict policies block automatic fallback on integrity/trust failures; never disable TLS verification.

**23.** If the AS returns `active=true` without `exp`, can the RS cache it forever?  
**Answer:** No; a trusted maximum validity contract is needed, or else do not cache for fallback.

**24.** From where to where is the revocation SLO measured?  
**Answer:** From the authoritative AS commit until every RS in scope stops accepting the revoked token.

**25.** What is the most fundamental condition of a safe fallback?  
**Answer:** **Never create or expand privileges from uncertain states**: use only unexpired verified evidence matching trust/resource/route and revocation bounds; without sufficient evidence, fail closed.

## 51. Hands-On Labs

### 51.1. Lab A — Fail closed on cache miss

Set up a Spring Boot opaque RS and a mock AS returning timeouts. Send an unintrospected synthetic `T-new`. Verify the Controller does not run, no principal is created, outbound calls are bounded, and metrics record a dependency error.

### 51.2. Lab B — Bounded snapshot during AS outage

Fake AS returns active true, `aud` Tasks, scope `tasks:read`; save snapshot with deadline T0+3s. During AS outage at T0+1s, GET succeeds if object policy passes. At T0+4s, the same token must be denied.

### 51.3. Lab C — Never use snapshot when AS confirms inactive

With T cached active, have the mock AS return `active=false`. Assert invalidation and denial; never use the positive snapshot in any fallback branch.

### 51.4. Lab D — Fresh-only routes

Create two `SecurityFilterChain`s with separate introspectors. During an AS outage with `T-admin` cached, GET reads can pass bounded policy; POST admin remains denied/unavailable.

### 51.5. Lab E — Revocation race

Use latches/barriers to simulate a stale in-flight active result arriving after a revoke tombstone. Test that atomic CAS/version fencing blocks cache repopulation.

### 51.6. Lab F — Multi-region AS replica lag

Have a backup AS replica return `active=true` after a primary revoke commit. Measure detection, reject breaching the revoke SLO, and shift failover policy/fresh-only by risk.

### 51.7. Lab G — Circuit breaker and retry storm

Mock AS latency 2s with 300 concurrent requests. Bound pools/in-flight calls and retries, measure p95/p99/threads; verify no path creates an unverified principal.

### 51.8. Lab H — Integrity fault tests

Mock AS returns TLS hostname mismatch, 307 untrusted redirect, and malformed JSON. Verify RS never sends raw tokens to other hosts, never downgrades trust, and never returns an authenticated principal.

### 51.9. Lab I — Client handling

Simulate client handling 401 `invalid_token`, 403 `insufficient_scope`, and 503 dependency outage. Refresh only when appropriate using single-flight and a retry budget; avoid refresh storms while AS is down.

### 51.10. Lab J — Privacy-safe observability

Enable HTTP logging/tracing in a test with synthetic tokens. Assert logs/APM/metrics omit Bearers, Basic RS secrets, and full `sub`/PII; dashboards still separate AS inactive from AS outage and fallback allowed/denied.

## 52. Sample Policy Requiring Review Before Enabling Fallback

| Attribute | Example policy description (not a Spring default) |
|---|---|
| Trust domain | Only issuer `auth-main`, introspection endpoints on allowlist. |
| Token kind | Only OAuth2 access tokens; reject refresh/ID tokens. |
| Allowed recipients | `https://tasks-api.example.com`, exact audience match. |
| Allowed operations | Only approved GET Tasks reads; no admin/payments. |
| Verification source | AS HTTP introspection `active=true` with verified TLS/caller. |
| Evidence TTL | Max 3 seconds from successful verification, non-sliding. |
| Expiration bound | Never after token `exp` or trusted maximum validity. |
| Revoke guard | Known revoke/tombstone wins; propagation measured against SLO. |
| Eligible dependency errors | Classified AS timeouts/5xx/429; trust/protocol errors blocked. |
| Sender proof | Still verify DPoP/mTLS per request when profile demands. |
| Authorization | Full scope + tenant/object permissions still enforced. |
| Kill switch | Emergency switch to fresh-only, RBAC-gated and audited. |
| Logs | No raw tokens/Client secrets, low-cardinality outcomes. |
| Testing | Fake-clock unit, mock AS, multi-node/revoke, and chaos tests. |
| Review cadence | Security/SRE review whenever TTL, AS topology, or policy changes. |

The table's purpose is establishing a **verifiable security contract**, rather than a vague "enable fallback when AS fails". For ultra-high-risk systems, the right call may be **zero cached fallback**, strictly failing closed/fresh.

## 53. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, HTTP introspection request, metadata, and caller permissions.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer tokens, `invalid_token`, `insufficient_scope`, and transport risks.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/RS/Client, grants, scopes, and token lifecycles.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation and token/grant invalidation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): access token risks, refresh token rotation, sender constraints, and modern mitigations.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource audience scoping.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): difference between local JWT validation and opaque remote introspection.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication and sender binding.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender proof/replay validation.
- [Spring Security Reference — Servlet OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, Resource Server, and customizations.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `FilterChainProxy`, `SecurityFilterChain`, filter selection.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): request matchers/authorities.
- [Spring Security Reference — Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): Bearer credential processing and challenges.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): auto-configuration and Boot/Security integration.
- [Spring Boot Reference — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): ConfigData, profiles, environment/secret injection.
- [Resilience4j Documentation](https://resilience4j.readme.io/docs): circuit breakers, rate limiters, bulkheads, retries, time limiters; require proper wiring/testing of semantics, never granting access on their own.
- [OWASP Cheat Sheet Series — Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): authentication failure handling, controls, and logging considerations.

## 54. Key Principles to Remember

When **Remote Call Introspection** for an opaque access token hits an outage, three conclusions must remain completely separate:

1. **AS confirms `active=false`:** the token is rejected. **Deny**, never fall back to a cached allow.
2. **AS confirms `active=true`:** evidence exists that the token is active, yet the RS must still verify issuer/trust, audience, expiry, token type, scope, sender proof, and object permissions.
3. **Unverifiable due to AS timeout/429/5xx/network:** **fail closed** without a valid verified snapshot. Bounded cached fallback may be considered **only when policy is approved, the snapshot is within its fixed deadline, not known revoked, matches trust context, and the route permits it**.

Circuit breakers, retries, bulkheads, connection pooling, and failover are tools for protecting **availability** — never altering the meaning of **authentication**. A cached snapshot must never extend past `exp`, TTL, or the revocation SLO; fresh-only operations must reject when the AS cannot verify. **Safe fallback** preserves functionality within remaining valid security evidence—**never granting access when evidence vanishes**.
