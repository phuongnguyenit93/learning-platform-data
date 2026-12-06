# Accepting Tokens After Revocation

## 1. Scenario: the user revoked yet requests still succeed

A user logs in on two devices. Device A is lost; the user chooses to log out of that device or revoke the grant. The Authorization Server (AS) processes the revocation request successfully. However, a Resource Server (RS) still holds an `active=true` cache entry for the old access token. Whoever holds the token continues sending Bearer requests and the API keeps returning data.

Example:

```text
12:00:00  AS commits revocation of opaque token T1
12:00:00  Revocation endpoint returns HTTP 200
12:00:01  RS cache still contains T1 -> active=true
12:00:02  Attacker replays Bearer T1 to GET /api/orders
12:00:02  RS accepts cached principal -> HTTP 200
12:00:30  Positive cache entry finally expires
12:00:31  RS introspects T1 -> active=false -> HTTP 401
```

The bug lies in the gap between **authoritative state at the AS** and **fresh authentication decisions at the RS**. A successful revocation request does not automatically erase caches across every pod, gateway, and region. If an RS validates JWTs offline, valid signatures do not change automatically when the AS revokes a token either.

The lesson **"Accepting Tokens After Revocation"** belongs to the **"Token Anti-Patterns"** chapter of module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. The module focuses on opaque access tokens in OAuth 2.0, distinguishing them from JWTs, introspection, scope, audience, expiration, revocation, caching, and fault tolerance.

**Objective:** identify why a revoked token continues to be accepted, pinpoint where stale state is retained, bound the time a token can remain accepted after revocation, and design verifiable validation/revocation mechanisms.

> **Principle:** Revocation is meaningful only when every relevant enforcement point stops accepting the token within the committed timeframe. Never infer "revoked system-wide" merely from HTTP 200 on the revocation endpoint or from deleting one cache entry on a single pod.

## 2. What is the anti-pattern?

**Accepting tokens after revocation** is the behavior where a Client, gateway, or Resource Server continues sending/accepting an access token after the AS has marked the token or grant inactive, exceeding the system's permitted propagation/cache window.

It can appear in many forms:

- Clients keep sending old Bearer tokens after logout/revocation.
- The RS returns a cached `active=true` principal without checking hard expiry or invalidation.
- One pod receives a revocation event while another pod misses it.
- Replica introspection returns stale state after the primary committed revocation.
- An in-flight `active=true` introspection response arrives late and rewrites the cache after revocation.
- An API gateway or sidecar continues trusting the token even though backend RSs updated policies.
- Offline JWTs are accepted until `exp` even though the user/grant was revoked.
- Old refresh tokens keep issuing new access tokens because the refresh-token family was not revoked.

**Not every request using an old token is a bug.** In a system with a published propagation window, a token may still be accepted during a short approved interval. The anti-pattern is having **no bound, no measurement, or exceeding the committed bound**.

## 3. Distinguishing revoke request, revoke state, and enforcement

| Concept | Meaning | Evidence |
| --- | --- | --- |
| Revoke request | Client asks AS to revoke token/grant | Request to revocation endpoint |
| Revoke accepted | AS processes request per RFC/policy | AS response, typically HTTP 200 |
| Authoritative revoked state | Token/grant is no longer active at the authoritative state store | AS token/grant state |
| Propagation | Revoke state reaches replicas, event consumers, caches, and RSs | Version/lag/invalidation telemetry |
| Enforcement | RS/gateway denies new authentications using that token | Protected request rejected |

These milestones are not equivalent. An endpoint may have received the request before state committed; state may have committed before replicas updated; replicas may have updated before RS caches invalidated; an RS may reject new requests while a previously authenticated transaction is still running.

**Never report "revocation complete" when only the revoke request succeeded.** Explicitly define which state constitutes completion for each API/risk tier.

## 4. Why are Bearer tokens still dangerous after revocation?

Bearer tokens are credentials operating on the rule **whoever possesses the token can use it** (unless sender-constraining such as DPoP or mTLS is properly verified).

If a token leaks via logs, browser storage, crash dumps, proxies, lost devices, or malware, someone else can replay the token for as long as it remains accepted.

Possible consequences include:

- Reading personal or tenant data.
- Modifying resources, executing transactions, or performing admin actions.
- Continuing API calls after user logout/account disablement.
- Retaining access even though the Client deleted local tokens.
- Using refresh tokens to mint new access tokens after the old access token was revoked.
- Crossing service boundaries if audience validation is flawed.

**Deleting tokens from the Client does not revoke copies held by attackers.** Client-side logout and server-side revocation are two distinct actions.

## 5. Access token state lifecycle

A simple model:

```mermaid
stateDiagram-v2
    [*] --> Issued
    Issued --> Active: AS makes token usable
    Active --> Revoked: revoke token or grant
    Active --> Expired: exp reached
    Active --> Inactive: AS policy invalidates token
    Revoked --> Inactive
    Expired --> Inactive
    Inactive --> [*]
```

This is a **conceptual model**, not a mandatory state machine for every AS. `active` is the introspection verdict per AS state and policy. A token can be inactive because it is revoked, expired, unknown, invalid, grant-disabled, or for another reason; the RS typically does not receive sensitive details.

**Revoked and expired differ:**

- **Expired:** the expiration time has arrived per `exp`/AS policy.
- **Revoked:** the AS actively invalidated the token or grant before expiration.
- **Inactive:** general result indicating the token is not currently considered active.

A token can be revoked first and reach `exp` later. The RS does not need to distinguish internal reasons if policy requires rejecting all inactive states.

## 6. RFC 7009: what does the revocation endpoint do?

**RFC 7009 — OAuth 2.0 Token Revocation** defines an endpoint for Clients to ask the AS to revoke tokens. Requests usually send the token and may indicate `token_type_hint`.

Illustrative example:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

token=<url-encoded-token>&token_type_hint=access_token
```

This is an illustrative example; Client authentication mechanisms depend on Client type and AS configuration. Never put real tokens in logs, shell history, or tickets.

Key points to remember:

- Clients must call the revocation endpoint of the right AS.
- The AS authenticates the Client per applicable policy.
- The AS revokes the specified token if valid and within revocable scope.
- If a token is already invalid/nonexistent, the AS usually still returns success to avoid leaking token state to callers.
- If `token_type_hint` is wrong, the AS may try other token types; the hint is not proof of token type.
- Revoking a refresh token can affect related access tokens under the same grant depending on AS behavior.

**HTTP 200 does not mean every RS cache was invalidated.** It reflects the revocation endpoint response per protocol, not proof of end-to-end propagation.

## 7. RFC 7662: introspection confirms whether a token is still active

An RS can call **RFC 7662 Token Introspection** to ask the AS about a token:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-client-credentials>

token=<url-encoded-token>
```

Illustrative response when token is active:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "web-orders",
  "sub": "user-17",
  "aud": ["https://orders.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

After revocation:

```json
{
  "active": false
}
```

Per RFC 7662, `active` is the required boolean representing token status; other metadata depends on the AS and token. The RS must verify the response came from a trusted AS and apply the resource's own audience/scope/time policies.

**`active=true` does not automatically grant access to every API.** The RS must still check resource/audience, scope, expiry if provided by contract, tenant/object authorization, and sender-binding if applicable.

**`active=false` must lead to rejecting the token**, never retaining an old principal as if the AS had returned `active=true`.

## 8. Timeline: where can revocation be delayed?

A revocation request passes through multiple components:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client/Admin
    participant A as Authorization Server
    participant D as Authoritative token store
    participant R as Read replica
    participant K as RS cache
    participant S as Resource Server
    C->>A: POST /revoke(T1)
    A->>D: Commit revoked state
    D-->>A: Commit acknowledged
    A-->>C: HTTP 200
    D->>R: Replicate revocation
    Note over R: Replication may lag
    S->>K: Lookup T1
    K-->>S: Cached active=true
    S-->>C: Protected request may still succeed
    R-->>S: Future introspection returns active=false
    S->>K: Invalidate/update entry
```

Points causing stale acceptance:

1. AS returns response before committing state (implementation bug).
2. Read replica or regional replica has not yet received the revocation.
3. Long positive cache TTL.
4. Cache invalidation event is lost or delayed.
5. Stale in-flight introspection response arrives after invalidation.
6. A gateway/sidecar maintains an independent cache.
7. An old pod has not received new config/policies.
8. Client retries or job queues keep sending old tokens.

**No single TTL guarantees the revoke SLO** if replication lag, event delivery, or late-loader races are unbounded.

## 9. Revocation staleness: measuring how long tokens remain accepted

Define two timestamps:

```text
t_commit      = authoritative AS commit time for revocation
t_last_accept = last NEW authentication accepted by any in-scope RS

revocation_staleness = max(0, t_last_accept - t_commit)
```

For example, a standard read API has an internal 5-second SLO:

```text
AS commit revoke:                12:00:00.000
Last RS pod accepts new request: 12:00:03.200
Observed staleness:              3.2 seconds
SLO:                             <= 5 seconds
Result:                          PASS
```

This is a **system-chosen SLO example**, not a mandatory deadline in RFC 7009 or RFC 7662. A money-transfer/admin API may require stronger online checks; a low-risk read API may accept another window once its threat model is approved.

**Measure across every pod/region that can receive traffic**, not just a single request through a load balancer. Synchronize clocks or use authoritative timestamps/sequences to avoid clock-offset distortion.

## 10. Caching positives for too long is a common cause

Suppose the RS caches `active=true` introspection results for 60 seconds:

```text
12:00:00  Cache stores active=true, TTL=60s
12:00:05  AS commits revoke
12:00:06  RS serves cached active=true
12:00:59  RS may still serve cached active=true
12:01:00  Cache expires; next introspection sees inactive
```

If the revocation SLO is 5 seconds, a 60-second TTL fails even if AS replication is instantaneous.

A simple design bound:

```text
positive_cache_ttl <= approved_revocation_staleness_budget
```

Yet this helps only if AS state/read paths update within bounded time, caches are not overwritten by late loaders, and all RSs/gateways share the same budget.

**Never use expire-after-access for positive revocation caches if hits extend entry age.** A continuously replayed token could keep a stale snapshot alive longer than intended by policy. Prefer hard maximum age measured from authoritative verification, while also checking token expiration on every request.

If the AS returns `exp`, positive cache TTL must not exceed the remaining lifetime of the token:

\[
TTL_{positive} \leq \min(TTL_{configured}, \max(0, exp-now))
\]

RFC 7662 does not require every introspection response to include `exp`; if the RS requires this claim, it must be part of the **AS–RS contract**. Missing required claims must reject per policy rather than inventing an arbitrarily long expiration.

## 11. Cache invalidation must cover everywhere principals are held

A system may contain multiple independent caches:

| Cache location | Risk on revocation |
| --- | --- |
| RS local Caffeine | Each pod holds separate state |
| Shared Redis/L2 | Stale replicas/regions or key namespaces |
| API gateway | Gateway lets requests pass before reaching RS |
| Sidecar/auth proxy | Principal cache exists outside the application |
| Browser/BFF session | Client keeps sending old access tokens |
| Service-to-service token cache | Worker holds old tokens in memory |
| Authorization decision cache | Old decisions reused after revocation |

**Clearing one cache does not clear all caches.** Inventories must identify owners, TTLs, key namespaces, invalidation paths, and failure behavior when the event bus breaks for every tier.

Token introspection caches and business authorization caches are distinct. For instance, a token may stay active while the user lost ownership of an order; a cached decision saying "user-17 owns order-42" can be stale even when token introspection is completely fresh.

## 12. Cache keys must identify the exact token and trust context

Never use `sub`, `client_id`, or `username` as the cache key for introspection results. The same subject can hold multiple tokens with different scopes, audiences, expiries, and revocation states.

Example:

```text
T1: sub=user-17, aud=orders, scope=orders.read
T2: sub=user-17, aud=billing, scope=billing.read
T3: sub=user-17, aud=orders, scope=orders.write, revoked
```

If the cache key were just `user-17`, requests with `T3` could accidentally retrieve the `T1` or `T2` principal.

A design can use HMAC over the token and trusted namespace:

```text
cache_key = HMAC-SHA-256(
  secret,
  trusted_issuer_alias || trusted_resource_alias || raw_token
)
```

HMAC avoids placing raw Bearer tokens in keys/logs/metrics; **it does not verify a token is active**. The secret must be managed/rotated, and namespaces must come from deployment trust configs, not Client-supplied headers/queries.

Never use raw tokens as metric labels, trace attributes, or log fields. Hashes/HMAC digests remain linkable data; retain them only with an approved purpose and retention policy.

## 13. In-flight introspection responses can resurrect revoked tokens in cache

A dangerous race:

```mermaid
sequenceDiagram
    autonumber
    participant R as RS cache loader
    participant A as AS
    participant E as Revoke event consumer
    R->>A: Introspect T1
    Note over A: Reads active=true before revoke
    A-->>R: Delayed active=true response
    E->>R: Revoke T1; invalidate cache
    R->>R: Cache entry removed
    R->>R: Delayed response completes
    R->>R: Loader inserts active=true again
    Note over R: Stale principal resurrected
```

Simply calling `invalidate(key)` is insufficient if an in-flight loader can finish afterward and write the result back.

Architectural solutions can include:

- Cache generations/versions or fencing tokens: loaders may write only if the generation is still current.
- Tombstones/deny markers for revoked tokens, taking precedence over positive caches.
- Invalidation events with versions/sequences, idempotency, and ordering policies.
- Rechecking state after a loader finishes if competing invalidations occurred.
- Bounded in-flight calls and timeouts to shrink race windows.

**Tombstones must have lifetimes and cleanup policies** covering at least the period tokens remain sendable, without growing memory unboundedly. Without a reliable event/version protocol, design conservative TTL/freshness bounds and measure in practice.

## 14. Event-driven revocation: faster than polling yet requires reliability

The AS can emit events when tokens/grants are revoked:

```json
{
  "event_type": "token_revoked",
  "issuer": "https://auth.example.test",
  "token_reference": "hmac-reference",
  "grant_version": 42,
  "occurred_at": "2026-12-05T05:00:00Z"
}
```

This is an **illustrative event schema**, not an RFC 7009/7662 format. Never publish raw access tokens onto a message broker. Use key-managed token references, or grant/user versions if semantics fit.

Consumers need:

- Authenticated producers and appropriate TLS/mTLS.
- Durable delivery/outbox so events are not lost after DB commits.
- Idempotent processing for duplicate events.
- Ordering/version checks so old events do not overwrite newer state.
- Retries and dead-letter handling with alerts.
- Replay/reconciliation after consumer outages.
- Multi-region fan-out and consumer lag observability.
- Tombstones/fencing to prevent late-loader resurrection.

**Event invalidation is a propagation optimization, not a substitute for introspection/validation contracts.** If consumers lose events, the system must have reconciliation or bounded fallbacks.

## 15. When the AS or revocation channel fails: where to fail closed?

Distinguish:

| Situation | Cache state | Safe behavior |
| --- | --- | --- |
| AS returns `active:false` | Miss | Reject token |
| AS timeout | Miss | Do not create principal; fail closed |
| AS 5xx/429 | Miss | Do not fake inactive/active; bounded retry/circuit |
| AS timeout | Positive entry still within approved TTL | May use snapshot per policy and revocation budget |
| AS timeout | Positive entry past hard TTL/expired | Reject or return dependency-unavailable per contract |
| Revoke event consumer lag | Positive entry may be stale | Alert; do not claim revoke SLO met |
| JWKS outage with JWT | Trusted key still cached | May verify per key policy |
| JWKS outage, unknown JWT `kid` | No trusted key | Reject, never skip signature checks |

**Fail closed** does not mean every failure must return the same HTTP status. Invalid tokens are typically 401; unverifiable dependencies may need a 503 error mapping per API contract. Never tell Clients a token expired when the AS actually timed out.

If policy allows using positive caches during an AS outage, document explicitly:

- Hard maximum snapshot age.
- `exp` guard on every request.
- Maximum revocation SLO in failure mode.
- Event/replica lag assumptions.
- Endpoint/risk tiers permitted to use snapshots.
- Rejection behavior once snapshots expire.

**Never implement infinite `stale-if-error`** for token authentication.

## 16. Offline JWT validation also suffers from post-revocation token acceptance

A JWT with a valid signature does not become invalid automatically when the AS revokes the token. Offline RSs can keep accepting it until `exp` without an additional state mechanism.

| Mechanism | Revocation behavior | Tradeoff |
| --- | --- | --- |
| Short-lived JWT | Wait for token to expire naturally | Revoke window can equal remaining lifetime |
| `jti` denylist | RS looks up revoked token ID | Requires state, propagation, and caching |
| JWT introspection | Query AS for status | Reintroduces remote dependency |
| Grant/account version | Compare current version | Requires lookup/version propagation |
| Push invalidation | Events sent to RS | Requires reliable delivery/reconciliation |
| Signing-key revocation | Stop trusting compromised key | Huge blast radius, affects all tokens signed by key |

**Do not claim "instant JWT logout"** if you only check signatures and `exp`. If 5-second revocation is required, you need a mechanism achieving 5 seconds in your failure model, not merely picking a 10-minute lifetime.

Do not put a `revoked=false` claim inside a JWT expecting it to update after revocation; a signed JWT is an immutable snapshot. To get fresh state, the RS must consult an updated source or wait for expiration.

## 17. Refresh tokens: revoking the access token while leaving the refresh token alive is insufficient

A Client can use a refresh token to request new access tokens:

```text
Refresh token R1
  -> AS /token
  -> access token T2
  -> access token T3
```

If only `T1` is revoked while `R1` remains active, Clients or attackers holding `R1` can request other tokens. With refresh-token rotation:

- Each refresh can issue a new refresh token.
- The token family/grant may need revocation upon replay detection.
- Device/session logout must target the right grant/session family.
- The AS must block old refresh tokens from being replayed after rotation/revocation.
- Clients must update refresh tokens atomically per contract.

**Revoking an access token does not prove the refresh token was revoked.** Define revocation scope: token-specific, grant, session, device, Client, or the entire credential family.

Never confuse refresh tokens with access tokens: refresh tokens are sent only to the designated token endpoint, never to Resource Servers.

## 18. Client-side logout does not revoke tokens at the AS

A logout action might only:

- Delete the access token from Client memory/storage.
- Delete local sessions/cookies.
- Redirect to the login page.

Without calling the revocation endpoint or server-side session/grant revocation, token copies on other devices can remain usable until expiration or another control blocks them.

A logout flow needs to define:

1. Destroy the local session and prevent the Client from issuing new requests with the old token.
2. Call the revocation endpoint for tokens/grants per policy.
3. Handle responses and network errors explicitly.
4. Delete local tokens even if the revoke request errors, while recording that server-side revocation is unconfirmed.
5. If back-channel logout/session events exist, handle propagation and replay.
6. Never log tokens in analytics or logout telemetry.

**A UI displaying "Logged out" is not proof that all token copies are invalidated.** For high-security logouts, confirm server-side state or show pending/retry states per UX policy.

## 19. DPoP and mTLS: reduce replay, do not replace revocation

Sender-constrained tokens make stolen tokens hard to use without possessing the key/certificate:

- **DPoP (RFC 9449):** access tokens bind to a public-key thumbprint; every request needs a matching DPoP proof.
- **mTLS-bound tokens (RFC 8705):** tokens bind to the Client's certificate; RS/gateway verifies certificate binding.

Yet sender-constraining **does not automatically revoke tokens**:

- Compromised key holders can still use the token.
- A properly signed request must still be rejected after revocation per policy.
- DPoP replay caches, nonces, and proof validation must keep running on every request.
- mTLS peer certificates must be checked on the current connection.
- Positive introspection caches must never cache "proof valid" for subsequent requests.

**A valid proof does not turn a revoked token into an active one.** Token state and sender proof are two independent conditions.

## 20. Scope and audience must still be checked after revoke-aware authentication

Even when the RS knows a token is active, requests still need the right resource and permissions:

```text
Token T1:
  active = true
  aud = https://orders.example.test
  scope = orders.read

GET /api/orders/42:
  audience matches
  scope orders.read
  tenant and owner checks pass
  -> allow

POST /api/orders/42/refund:
  scope orders.write missing
  -> 403
```

If a token is revoked, reject before granting a principal. If a token is active yet wrong-audience or lacking scope, also reject per policy.

**Revocation does not replace authorization.** An active token does not mean the user still owns the resource, belongs to the tenant, or holds admin rights.

## 21. Spring Security 6: opaque authentication must pass through a trusted introspector

With Spring Security Resource Server, opaque Bearer tokens flow through `BearerTokenAuthenticationFilter`, authentication providers, and `OpaqueTokenIntrospector`.

Configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersSecurityConfiguration {
  @Bean
  SecurityFilterChain ordersApi(
      HttpSecurity http,
      OpaqueTokenIntrospector introspector) throws Exception {
    return http
        .securityMatcher("/api/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque.introspector(introspector)))
        .build();
  }
}
```

This is an **illustrative Spring Security 6 Servlet API template**. Disabling CSRF suits only stateless Bearer APIs without cookie sessions. `securityMatcher` covers only `/api/**`; the application must have a fallback chain protecting remaining URLs.

`OpaqueTokenIntrospector` must delegate to a trusted configured AS. When the AS returns inactive, the introspector must deny authentication; never synthesize principals from token strings or stale cached claims.

**Spring Security does not automatically guarantee custom caches are revocation-aware.** If adding a cache decorator, the application itself is responsible for hard TTLs, invalidation, race handling, and testing.

## 22. Positive caching: bound snapshot age and check `exp` on every use

A positive cache can reduce introspection QPS, yet a cache entry is only a **point-in-time verified state snapshot**.

Pseudocode example:

```text
introspect(rawToken):
    key = HMAC(trustedIssuer + trustedResource, rawToken)

    entry = positiveCache.get(key)
    if entry exists:
        if now < entry.hardDeadline
           AND now < entry.tokenExpiry
           AND NOT revokedTombstone.exists(key):
            return entry.principal
        positiveCache.invalidate(key)

    principal = trustedAS.introspect(rawToken)
    if delegate rejects inactive/error:
        do not create positive entry

    validate issuer, audience, required expiry contract
    deadline = min(now + configuredMaxTTL, tokenExpiry)
    store positive snapshot with generation/fencing
    return principal
```

Conditions:

- Cache only after delegate introspection succeeds and policy checks pass.
- Never cache AS timeouts, 5xx, caller authentication failures, or malformed responses as active/inactive tokens.
- Never cache `active:false` as a principal.
- Check hard deadline and token expiry **on every cache hit**.
- TTL must stay within the approved revocation staleness budget.
- Invalidations/tombstones must override positive entries.
- Keys must separate token, issuer, and resource contexts.

If the AS contract omits expiry yet the RS requires hard expiry, require reliable metadata from the AS contract or do not positive-cache; never fabricate expirations.

## 23. Caffeine: example positive cache with a hard deadline

The snippet below assumes an AS–RS contract requiring `exp` and an existing HMAC key factory. It illustrates **hard deadlines**; defending against revoke-vs-load races requires adding generation/fencing or tombstones as in Section 13.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.function.Function;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

final class PositiveCacheIntrospector implements OpaqueTokenIntrospector {
  private record Entry(
      OAuth2AuthenticatedPrincipal principal,
      Instant expiry,
      Instant hardDeadline) {}

  private final OpaqueTokenIntrospector delegate;
  private final Function<String, String> hmacKey;
  private final Clock clock;
  private final Duration maxTtl;
  private final Cache<String, Entry> cache;

  PositiveCacheIntrospector(
      OpaqueTokenIntrospector delegate,
      Function<String, String> hmacKey,
      Clock clock,
      Duration maxTtl) {
    this.delegate = delegate;
    this.hmacKey = hmacKey;
    this.clock = clock;
    this.maxTtl = maxTtl;
    this.cache = Caffeine.newBuilder()
        .maximumSize(50_000)
        .expireAfterWrite(maxTtl)
        .build();
  }

  @Override
  public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
    String key = hmacKey.apply(rawToken);
    Entry entry = cache.getIfPresent(key);
    Instant now = clock.instant();

    if (entry != null
        && entry.hardDeadline().isAfter(now)
        && entry.expiry().isAfter(now)) {
      return entry.principal();
    }
    if (entry != null) cache.invalidate(key);

    OAuth2AuthenticatedPrincipal principal = delegate.introspect(rawToken);
    Instant expiry = parseRequiredExpiry(principal.getAttribute("exp"));
    now = clock.instant();
    if (!expiry.isAfter(now)) {
      throw new BadOpaqueTokenException("Access token is expired");
    }

    Instant deadline = min(now.plus(maxTtl), expiry);
    cache.put(key, new Entry(principal, expiry, deadline));
    return principal;
  }

  void invalidate(String hmacTokenKey) {
    cache.invalidate(hmacTokenKey);
  }

  private static Instant min(Instant a, Instant b) {
    return a.isBefore(b) ? a : b;
  }

  private static Instant parseRequiredExpiry(Object value) {
    if (value instanceof Instant instant) return instant;
    if (value instanceof Number number) {
      return Instant.ofEpochSecond(number.longValue());
    }
    throw new BadOpaqueTokenException("Required exp claim is missing");
  }
}
```

**Snippet limitations:** this is an educational sample requiring API/import adjustments for your Spring/Caffeine version; the `Number` parser illustrates `NumericDate` integer seconds. This code **does not yet implement issuer/audience validators**, so applications must add policy checks before caching and trust metadata only from configured ASs/issuers. This cache **lacks fencing for in-flight loaders**, is not distributed, and omits tombstones. Do not use the raw sample as proof that revoke SLOs are met. `invalidate` accepts an HMAC key, not a raw token; key factories and secret lifecycles must be implemented separately.

## 24. Invalidation APIs must take precedence over positive caches

When a revoke event arrives:

```text
onRevoked(tokenReference, generation):
    write tombstone(tokenReference, generation)
    invalidate positive cache entry
    reject any loader result with older generation
    publish invalidation outcome metric
```

Tombstones or deny markers should be checked before returning cached principals. If deleting an entry does not stop a late loader from writing results back, stale active state can reappear.

If events are duplicated, process idempotently. If events arrive out of order, versions/sequences must stop old state from overwriting new state. If event consumers disconnect, provide replay/reconciliation or keep cache TTLs conservative enough.

**Never rely solely on in-memory callbacks on a single pod.** Revoke events must reach every instance that can serve requests, or shared state must be checked with appropriate consistency.

## 25. Spring integration test: revoke event causes subsequent requests to be denied

A useful test:

```java
@SpringBootTest
@AutoConfigureMockMvc
class RevocationEnforcementTest {
  @Autowired MockMvc mockMvc;
  @Autowired RevocationAwareIntrospector introspector;
  @Autowired RevocationTestEvents testEvents;

  @Test
  void requestAfterRevocationIsRejected() throws Exception {
    mockMvc.perform(get("/api/orders/42")
            .header("Authorization", "Bearer synthetic-T1"))
        .andExpect(status().isOk());

    testEvents.revoke("synthetic-T1");
    introspector.awaitInvalidationForTest("synthetic-T1");

    mockMvc.perform(get("/api/orders/42")
            .header("Authorization", "Bearer synthetic-T1"))
        .andExpect(status().isUnauthorized());
  }
}
```

This is a **test skeleton**: `RevocationAwareIntrospector`, `RevocationTestEvents`, and `awaitInvalidationForTest` are application-specific fixtures. In production, never put raw tokens in events; tests can map synthetic tokens to internal HMAC references.

Additional checks:

- Controllers/services do not execute when post-revoke requests are rejected.
- AS introspection or tombstone paths are genuinely invoked.
- No stale loader rewrites a positive entry.
- Every RS pod/region rejects within SLO.
- Unrelated token `U` continues working.
- Never use `@WithMockUser` or JWT/opaque test post-processors to replace the Bearer filter path when testing revocation.

## 26. Controlling in-flight requests and already-authenticated transactions

Revocation typically stops **new authentications** after state takes effect. It does not automatically abort every previously authenticated request or running transaction.

Example:

```text
12:00:00.000 Request A authenticates T1
12:00:00.010 Request A begins refund transaction
12:00:00.020 AS commits revoke T1
12:00:00.030 Request B with T1 arrives -> must be rejected per SLO
12:00:01.000 Request A attempts transaction commit
```

The system must decide whether Request A may complete. For high-risk operations, grant/account/authorization versions can be re-checked at commit time or via transaction guards. For regular APIs, requests authenticated prior to revocation may finish per policy.

**Do not promise "revocation instantly cancels all running requests" if the architecture lacks cancellation/commit guards.** Clearly state whether the SLO applies to new authentications, transaction commits, or both.

## 27. Error semantics: inactive tokens vs. unavailable dependencies

| Situation | Authentication outcome | Common HTTP behavior |
| --- | --- | --- |
| AS introspection returns `active:false` | Token inactive | `401 invalid_token` |
| Token expired | Token expired | `401 invalid_token` |
| Token active yet missing scope | Authenticated, unauthorized | `403 insufficient_scope` |
| Token active yet wrong audience | Not meant for this RS | `401 invalid_token` or equivalent contract |
| AS timeout when lookup needed | Unverifiable | Fail closed; map dependency error per API contract |
| Revoke event consumer lag exceeds SLO | Revocation propagation degraded | Alert/incident; do not falsely report success |

**Never turn timeouts into `active:false`** because it hides AS failures and can make Clients refresh continuously. Also never turn timeouts into `active:true` or infinite `stale-if-error`.

Public error responses should be neutral, revealing neither whether the token exists, who revoked it, which grant was revoked, nor internal AS states.

## 28. Observability: measure end-to-end revocation, not just HTTP 200 counts

Suggested metric taxonomy (application-defined names):

```text
oauth_as_revocation_requests_total{client_profile, result}
oauth_as_revocation_commits_total{issuer_profile, scope}
oauth_rs_introspection_requests_total{resource_server, outcome}
oauth_rs_token_rejections_total{resource_server, reason_class}
oauth_rs_revocation_events_total{resource_server, outcome}
oauth_rs_revocation_consumer_lag_seconds{resource_server, region}
oauth_rs_policy_version{resource_server, region, version}
oauth_rs_new_accepts_after_revoke_total{resource_server, region}
```

Never put raw tokens, subjects, emails, refresh tokens, or raw HMAC keys into labels. Use bounded profile labels and controlled request/correlation IDs.

Dashboards should place side-by-side:

- Revoke requests and authoritative commits.
- AS replication lag.
- Event outbox/consumer lag, retries, and dead-letter counts.
- Positive cache TTL/age and invalidation counts.
- Last accepted request after revocation from synthetic probes.
- RS 401 invalid-token, 403 insufficient-scope, and dependency-unavailable rates.
- JWT denylist/JWKS freshness if a JWT path exists.

**The "revocation endpoint HTTP 200" metric is not enforcement SLO.** The critical SLI is the time from authoritative revoke commit to the last time an RS accepts a new authentication with that token.

## 29. Illustrative PromQL for revoke lag and stale acceptance

If the application emits histogram `oauth_rs_revocation_staleness_seconds` from synthetic end-to-end probes:

```promql
histogram_quantile(
  0.99,
  sum by (le, resource_server, region) (
    rate(oauth_rs_revocation_staleness_seconds_bucket[15m])
  )
)
```

Count new requests still accepted after a token reference already has a revoke tombstone:

```promql
sum by (resource_server, region) (
  increase(oauth_rs_new_accepts_after_revoke_total[5m])
)
```

These are **application-defined metrics**, not built into Spring. Instrument where the RS knows the token reference/tombstone version and authentication outcome; never log raw tokens to create labels.

Alert for consumer lag:

```promql
max by (resource_server, region) (
  oauth_rs_revocation_consumer_lag_seconds
) > 2
```

The 2-second threshold is illustrative only; set based on revoke SLO, topology, and failure model. If the series does not exist, set a separate missing-telemetry/NoData alert. Never interpret a missing metric as zero lag.

## 30. Setting revocation SLOs by risk tier

Not every API carries the same risk level:

| Risk tier | Example | Possible mechanisms |
| --- | --- | --- |
| Low | Reading low-sensitivity content | Short opaque cache TTL, bounded staleness |
| Medium | Reading profiles/orders | Introspection + invalidation events + object authorization |
| High | Credential changes, admin | Online state/version checks, short cache or no positive caching |
| Very high | Money transfers/refunds | Authoritative authorization/revocation guard at commit |

These are design suggestions, not a mandatory standard classification. Security owners must sign off on:

- Revoke SLO for new authentications.
- SLO for running transaction commits.
- Failure mode when AS/event bus/replicas are down.
- Maximum cache age and token lifetime.
- Behavior when state cannot be verified.
- Owners, alert routes, and escalation.

**Never pick TTLs solely for nice latency.** TTLs must be derived from security budgets first, then performance optimized within those bounds.

## 31. Test matrix: revoked tokens must stop working

| ID | Scenario | Expected |
| --- | --- | --- |
| V01 | Revoke access token, primary introspection reads new state | `active:false`, RS rejects |
| V02 | Unknown token | No principal created |
| V03 | Expired token | Reject even without revoke event |
| V04 | Revoke grant/session | All scoped access tokens invalidated per AS policy |
| V05 | Revoke only `T1`, independent token `U` | `U` still works |
| V06 | HTTP 200 from RFC 7009 | Do not infer all RSs invalidated |
| V07 | RS positive cache still within TTL | Staleness does not exceed SLO |
| V08 | Cache entry hits hard deadline | Do not return cached principal |
| V09 | Token `exp` sooner than cache TTL | TTL bounded by remaining time |
| V10 | `active:false` after cache miss | Do not positive-cache |
| V11 | AS timeout | Do not issue new principal |
| V12 | AS 5xx/429 | Do not fake `active:false` or `active:true` |
| V13 | Wrong AS caller credentials | Classify dependency/caller error, do not call token expired |
| V14 | Replica lag after revocation | Measure lag and do not claim SLO met |
| V15 | Revoke event arrives before loader completes | Stale loader does not resurrect positive entry |
| V16 | Duplicate revoke event | Idempotent processing |
| V17 | Out-of-order events | Versions prevent old state overwriting new state |
| V18 | Consumer outage then replay | Reconciliation restores tombstones |
| V19 | One pod misses event | Synthetic probe catches stale pod |
| V20 | Gateway has separate cache | Gateway rejects within same SLO |
| V21 | Sidecar cache still holds principal | Does not bypass RS policy |
| V22 | In-flight request authenticated before revoke | Behavior matches transaction policy |
| V23 | Refund transaction commits after revoke | Online guard/check if risk policy requires |
| V24 | Refresh token stays active after access-token revoke | Test grant/family policy |
| V25 | Refresh token family revoked | Cannot mint new access tokens |
| V26 | Client logout clears only local storage | Server-side token still active until revoked |
| V27 | Offline JWT revoked before `exp` | Denylist/online state or documented residual window |
| V28 | JWT `jti` has denylist entry | RS rejects |
| V29 | Valid JWT signature yet wrong `aud` | RS rejects |
| V30 | Valid DPoP proof yet token revoked | RS rejects |
| V31 | Matching mTLS certificate yet token revoked | RS rejects |
| V32 | Raw token appears in logs | Privacy/security test fails |
| V33 | Cache key by `sub` | Token-confusion test fails |
| V34 | Cache key by HMAC and trusted issuer/resource | No mixing tokens/contexts |
| V35 | Revocation SLO 5s, observed lag 3s | PASS if all failure assumptions hold |
| V36 | Revocation SLO 5s, observed lag 7s | FAIL, alert/incident |
| V37 | Missing metric series due to scrape down | Do not conclude zero lag |
| V38 | Cold pod starts after revocation | Does not accept stale token |
| V39 | AS fails over to old replica | Failure-mode SLO measured |
| V40 | Revoked token still returns 200 past SLO cutoff | Critical security failure |

This matrix is a starting point. Add tests matching actual grant types, audiences, regions, token bindings, and business risks; mark cases `NOT APPLICABLE` explicitly rather than silently skipping them.

## 32. Unit tests: expiry guard and cache invalidation

Test wrappers using a fake clock, avoiding `Thread.sleep`:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.concurrent.atomic.AtomicReference;

final class TestClock extends Clock {
  private final AtomicReference<Instant> now;
  TestClock(Instant start) { this.now = new AtomicReference<>(start); }
  void advance(Duration duration) {
    now.updateAndGet(value -> value.plus(duration));
  }
  @Override public Instant instant() { return now.get(); }
  @Override public ZoneId getZone() { return ZoneOffset.UTC; }
  @Override public Clock withZone(ZoneId zone) { return this; }
}
```

Unit tests should prove:

1. First active token call invokes delegate strictly once.
2. Second call within hard TTL returns verified positive entry.
3. Revoke invalidation deletes/marks entry and next request does not return stale principal.
4. Once time reaches `exp`, token is rejected even before Caffeine evicts.
5. Once hard TTL expires, token must be re-introspected.
6. AS timeout does not create a positive entry.
7. `active:false` does not create a positive entry.
8. Wrong issuer/audience/missing required expiry is not cached.
9. Tokens `T1` and `T2` sharing a subject have distinct cache keys.
10. Stale in-flight loaders cannot overwrite newer tombstones/generations.

If using Caffeine, a fake application clock does not automatically drive Caffeine's eviction ticker. Inject a separate fake ticker to test eviction timers while keeping independent hard `exp` guards.

**A unit test calling the introspector directly does not prove the Spring filter chain uses the wrapper.** Integration tests with real `Authorization` headers are required.

## 33. Integration tests: checking every RS instance after revocation

An end-to-end test can:

1. Create synthetic opaque token `T1` with valid audience and scope.
2. Send requests through every RS pod to warm positive caches.
3. Revoke `T1` at the AS authoritative endpoint and record commit timestamp.
4. Wait for the revoke event/invalidation path per protocol.
5. Send new requests directly to every pod/region, avoiding testing only through one load balancer endpoint.
6. Record the last timestamp any pod returns success for `T1`.
7. Compute revocation staleness and compare against the SLO.
8. Verify unaffected token `U` still works.
9. Verify no controller/business side effects run once the token is rejected.
10. Repeat when event bus/replicas/JWKS/AS experience failure modes in the threat model.

Never write raw tokens into test reports; use fixture IDs and correlation IDs. If the load balancer does not allow pod pinning, use protected test routes/instance identities or internal cluster probes.

## 34. Load and chaos tests: measuring under pressure

Testing revocation under normal conditions is insufficient. Test:

- Concurrent request bursts during revocation.
- One token continuously replayed across multiple pods.
- Many tokens revoked simultaneously (mass logout/incident).
- Rising AS replication lag.
- Event consumer restarts, retries, duplicates, and dead-lettering.
- Redis/Caffeine evictions or cache flushes.
- Rolling deploys bringing up cold-cache pods.
- Delayed in-flight introspection responses reproducing late-loader races.
- AS timeouts/429/5xx and network partitions.
- Regional failover during revocation.

Measure simultaneously **AS QPS, introspection latency, event lag, RS p95/p99, rejected/accepted-after-revoke counts, heap/GC, and business side effects**. Never disable validators or cut test load to make results look good.

## 35. Case study: high cache hit ratio yet revocation SLO fails

Hypothetical system:

```text
AS primary:             region A
AS read replica:        region B
RS:                     12 pods across 2 regions
Positive cache TTL:     30 seconds
Approved revoke SLO:    5 seconds
Observed replica lag:   up to 8 seconds
Global positive hit:    98.8%
```

Token `T1` is revoked at AS primary. Region B still reads stale replicas for 8 seconds; RS caches retain positive snapshots for up to 30 seconds. New requests in region B continue being accepted far past the 5-second SLO.

A flawed proposal is raising TTL to push hit ratio to 99.5%. That lowers AS QPS yet widens stale positive exposure. **A high hit ratio cannot compensate for failing a revocation SLO.**

Remediation:

1. Confirm authoritative commit timestamp and last RS acceptance.
2. Inspect AS replica consistency/lag and read state from primary on revocation-sensitive paths.
3. Reduce hard positive TTL within approved budget.
4. Add durable invalidation events, tombstones/versions, and late-loader resurrection defenses.
5. Verify all regions/pods, gateways, and sidecars.
6. Re-run synthetic revoke probes under replica lag and event outages.
7. Verify token `U` still works without false-positive revocations.

Expected outcome:

```text
Before:
  positive hit ratio:       98.8%
  revoke staleness:         38 seconds
  SLO:                      5 seconds -> FAIL

After (illustrative):
  positive hit ratio:       94.2%
  revoke staleness:         2.1 seconds
  SLO:                      5 seconds -> PASS
```

The post-fix numbers are illustrative. **Lowering hit ratio can be the right decision** when it achieves security enforcement within latency/AS capacity limits.

## 36. Incident runbook: token was revoked yet API still returns success

When synthetic probes or users report a revoked token can still call the API:

1. Identify the token/grant/cohort using synthetic references or protected correlation IDs; never ask users to send raw tokens in tickets.
2. Confirm the AS authoritative revoke commit time and revocation scope.
3. Check whether the token was refreshed into a new token.
4. Probe every RS pod/region, gateway, and sidecar; record the last successful new authentication.
5. Check positive cache age, hard TTL, token `exp` guards, and cache namespaces.
6. Check AS replica lag, event outbox/consumer lag, dead-letters, and invalidation versions.
7. Check whether in-flight loaders could rewrite active snapshots after the revoke event.
8. For JWTs, check denylists/online state/key status; if offline-signature only, determine the residual window.
9. Contain per policy: invalidate/tombstone, revoke grant/family, or disable affected callers/cohorts if needed.
10. Re-run probes across all instances and confirm unaffected token `U` still works.
11. Record observed staleness, SLO outcome, failure mode, and business side effects.
12. Add a regression test reproducing the exact root cause.

**If tokens stay accepted past the security SLO, handle as a security incident.** Do not wait for caches to expire naturally when safe containment is possible per incident policy.

## 37. Incident runbook: AS or event channel unavailable

When AS introspection times out or revoke event consumers lag:

1. Classify the failure: AS network, caller credentials, AS 429/5xx, database/replica, broker, or consumer.
2. Determine whether positive caches are still within hard TTL/revocation budgets.
3. Reject unverified new tokens; never assign inactive or active automatically to timeouts.
4. If policy allows positive snapshots during outages, use only entries within hard TTL/`exp` and eligible risk tiers.
5. Once budgets expire, fail closed or return dependency-unavailable per API contract.
6. Engage circuit breakers/bulkheads and bounded retries; avoid retry storms.
7. Verify event replay/reconciliation once the broker/consumer recovers.
8. Reconcile authoritative revoke state with RS tombstones/cache generations.
9. Probe both revoked and active tokens independently across all regions.
10. Close the incident only after consumer lag normalizes and revoke SLO passes synthetic tests.

**Never open fail-open system-wide to reduce 5xxs.** If an emergency exception is necessary, bound resources/operations, duration, owner, and approvals; document risk acceptance.

## 38. Production checklist before enabling revocation-aware caching

| Item | Required evidence |
| --- | --- |
| AS revoke semantics clear? | RFC 7009 contract and token/grant scope |
| Introspection response clear? | RFC 7662 contract, active semantics, issuer/audience |
| Cache TTL has security budget? | Revocation SLO and hard maximum age |
| Expiry checked on every hit? | Fake-clock boundary tests |
| Cache key identifies exact token? | Token-confusion tests, HMAC key management |
| Positive cache written only after validation? | Unit/contract tests |
| Inactive/errors create no principal? | AS 200 `active:false` and timeout/5xx tests |
| Invalidation takes precedence? | Tombstone/version/fencing tests |
| Late-loader race tested? | Barrier-controlled concurrency tests |
| Replica/event lag has telemetry? | Per-region lag and convergence dashboards |
| Multi-pod propagation tested? | Probe every instance/region |
| Gateway/sidecar caches inventoried? | Dependency map and tests |
| Refresh-token family policy clear? | Rotation/replay/revocation tests |
| JWT path has revocation strategy? | Denylist/online/TTL tests |
| DPoP/mTLS proof checked every request? | Sender-binding negative tests |
| In-flight transaction policy clear? | Commit guard or documented behavior |
| AS timeouts fail closed? | Fault injection and error mapping |
| Metrics leak no credentials? | Log/trace/metric redaction scans |
| SLO has owner and alert routes? | Security/SRE signoff |
| Runbooks and rollbacks rehearsed? | Incident exercise evidence |

## 39. Anti-patterns to avoid

1. **HTTP 200 from the revoke endpoint means every RS blocked the token.** Wrong; the response does not prove propagation.
2. **Deleting local tokens is enough for logout.** Other token copies can keep working.
3. **Caching `active=true` for the full token lifetime.** Revocation can happen before `exp`.
4. **Using expire-after-access for positive state.** Hits can prolong stale snapshots.
5. **Invalidating only one pod.** Other pods/regions still hold cached entries.
6. **Deleting cache without tombstones/fencing.** Late loaders can write active state back.
7. **AS timeout means token inactive.** Conflates invalid tokens with dependency failures.
8. **AS timeout means using cached principals forever.** Fail open.
9. **Negative-caching all exceptions.** Hides outages and breaks client behavior.
10. **Cache keys by subject/client ID.** Mixes distinct tokens with different permissions and states.
11. **Logging raw Bearer tokens to debug revocation.** Leaks credentials.
12. **Revoking access tokens while leaving compromised refresh token families alive.** Attackers can mint new tokens.
13. **Revoking only one token without checking grant/session scope.** Sibling tokens may stay active.
14. **Treating JWT signatures as current active status.** Offline JWTs do not know about revocations.
15. **Claiming instant JWT logout while checking only `exp`.** A revocation window still exists.
16. **Revoking signing keys for a single token.** Breaks all tokens sharing that key.
17. **Valid DPoP/mTLS proof means the token cannot be revoked.** Binding and token state are independent conditions.
18. **Caching DPoP proofs for later requests.** Proofs must be verified per request.
19. **Skipping audience checks because the token is active.** The token may belong to another resource.
20. **Skipping scope checks because the token is active.** Authentication does not grant all permissions.
21. **Skipping object/tenant ownership after authentication.** Business authorization can still be stale.
22. **Measuring only revoke endpoint latency.** Must measure commit to last RS acceptance.
23. **Probing only once through a load balancer.** Can miss stale pods.
24. **Ignoring batch/queue/in-flight requests.** Old requests can commit after revocation.
25. **Event consumers without replay/reconciliation.** One outage can leave caches stale indefinitely.
26. **Duplicate or out-of-order events without versions.** Old state can overwrite new state.
27. **Raising TTL to boost hit ratio when revoke SLO fails.** Misguided performance optimization.
28. **Giving all APIs the same revoke SLO.** Risk tiers and transaction semantics differ.
29. **Using `@WithMockUser` to prove revocation filters work.** Tests bypass Bearer/introspection paths.
30. **Marking revocation complete based on one unit test.** Requires integration and distributed probes.

## 40. Self-check questions, exercises, and takeaways

### 40.1. Self-check questions

1. How is the "accepting tokens after revocation" anti-pattern defined?
2. Why are revoke request, authoritative revoke state, propagation, and enforcement four separate milestones?
3. What does HTTP 200 from RFC 7009 prove and what does it not prove?
4. What does RFC 7662 use the `active` field to represent?
5. Why does `active=true` not automatically grant access on every Resource Server?
6. How does a revoked token differ from an expired token?
7. Which layers can hold positive principals after revocation?
8. Why do long cache TTLs increase revocation staleness?
9. Why is expire-after-access dangerous for positive revocation caches?
10. Which boundaries must cap positive TTLs?
11. Does RFC 7662 require `exp` in every response?
12. Why must cache keys not use only `sub` or `client_id`?
13. What does an HMAC cache key help with and what does it not help with?
14. How can an in-flight introspection response resurrect a token?
15. Which race do tombstones, generations, and fencing solve?
16. Why does event-driven invalidation need idempotency, ordering, and replay?
17. How should AS timeouts be distinguished from `active=false`?
18. When may positive snapshots be used during an AS outage?
19. Does offline JWT validation know when the AS just revoked a token?
20. Which revocation options exist for JWTs?
21. Why is revoking an access token while keeping the refresh token still dangerous?
22. How does client-side logout differ from server-side revocation?
23. How do DPoP/mTLS reduce replay without replacing revocation?
24. Why must scope/audience/object authorization still be checked after introspection?
25. Between which two timestamps should revocation staleness be measured?
26. Why probe every pod/region rather than a single request through a load balancer?
27. Is a request authenticated before revocation automatically aborted?
28. When is an authorization guard needed at transaction commit?
29. Why does a high cache hit ratio not prove the revocation SLO is met?
30. Which evidence suffices to report revocation enforcement complete?

### 40.2. Exercise: designing revoke enforcement for `orders-api`

Assumptions:

```text
Authorization Server:
  opaque access token, RFC 7009 revoke, RFC 7662 introspection
  2 regions, primary + read replicas

Resource Server:
  orders-api, Spring Security 6, 8 pods
  audience=https://orders.example.test
  scopes=orders.read, orders.write
  Caffeine L1 positive cache candidate

Security requirements:
  normal read API revoke staleness <= 5 seconds
  refund/admin operations require online grant check at commit
  expired token never accepted
  fail closed when no trusted verification is available

Failure model:
  replica lag up to 3 seconds
  event consumer may restart
  network timeout and rolling deploy possible
```

**Submit 10 deliverables:**

1. **State diagram** from issuance through active/revoked/expired/inactive.
2. **Threat model** covering bearer replay, lost devices, stale caches, refresh-token replay, and gateway caches.
3. **Revocation contract** defining token/grant/session scope, RFC 7009 behavior, and AS commit semantics.
4. **Introspection contract** covering `active`, issuer, audience, scope, expiry, and caller authentication.
5. **Cache design** covering hard TTL, `exp` guards, HMAC keys, tombstones, fencing, and race handling.
6. **Spring Security implementation** using a trusted `OpaqueTokenIntrospector`, fail-closed errors, and route authorization.
7. **Unit/integration tests** for inactive, expired, timeout, invalidation, stale loaders, and post-revoke requests.
8. **Distributed probe plan** measuring commit->last RS acceptance across all pods/regions.
9. **Dashboard/runbook** monitoring revoke lag, event lag, cache age, AS errors, and accepted-after-revoke counts.
10. **Risk acceptance** for offline JWTs or operations unable to revoke instantaneously, with owner and expiry.

### 40.3. PASS criteria

- Revoke requests are distinguished from authoritative state and enforcement.
- Every positive cache has a hard maximum age that does not extend on access.
- Expiry guards are enforced on every request.
- Cache keys prevent token confusion and do not leak raw tokens.
- Invalidation takes precedence and blocks stale loader resurrection.
- AS timeouts/5xx are never turned into fake active/inactive token states.
- Refresh token/grant families are handled per policy.
- JWT revocation limitations are disclosed with supplementary controls where needed.
- Scope, audience, tenant/object, and sender-binding checks remain enforced.
- Revocation SLO is measured end-to-end across all instances/regions.
- Runbooks fail closed, with owners and test evidence.

### Takeaway

**Accepting tokens after revocation** is an anti-pattern occurring when Clients, gateways, or Resource Servers continue sending/accepting tokens past the propagation/cache budget after the AS revoked the token or grant. **RFC 7009 HTTP 200 does not prove all RSs stopped accepting the token**; RSs need RFC 7662 introspection or an equivalent state mechanism. Positive caches must enforce **hard TTLs within the revocation SLO and token `exp`**, checked on every request; invalidation events need durable delivery, idempotency, versioning/fencing, and late-loader resurrection defenses. **AS timeouts differ from `active=false`** and must never grant access or extend stale principals indefinitely. Revoking access tokens must consider refresh-token families; offline JWTs can still be accepted until `exp` without denylists/online checks/events. DPoP/mTLS reduce replay yet do not replace token-state checks. **Measure from authoritative revoke commit to the last time an RS accepts a new authentication**, across all pods/regions and failure modes. Never optimize hit ratio by widening stale windows; security enforcement precedes performance.
