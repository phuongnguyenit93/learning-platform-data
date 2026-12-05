# Designing the Introspection Mechanism

> **Chapter:** Token Security Design  
> **Lesson:** Designing the Introspection Mechanism  
> **Scope:** OAuth 2.0 opaque access tokens, RFC 7662 Token Introspection, Resource Server (RS), Authorization Server (AS), caching, gateways, push revocation, replicated state, Spring Security, and distributed systems operations.
>
> **Objective:** Choose a mechanism for the RS to verify opaque tokens aligned with the system's latency, throughput, availability, and revocation requirements. Know when to call introspection synchronously, when to use bounded caching, when a hybrid or centralized gateway is needed, and why push events/replicated state are only safe when explicit verification, freshness, and reconciliation mechanisms exist.

## 1. The design problem: opaque tokens require a trusted verification source

An opaque access token is a credential that the RS cannot verify by reading a payload and checking a signature as with a JWT. The token is typically a reference string pointing to state managed by the AS.

When a client sends:

```http
GET /api/orders/123
Authorization: Bearer <opaque-access-token>
```

The RS must have a trusted source to know:
- Is the token active?
- Which subject/client does the token belong to?
- Which issuer/registration issued the token?
- Does the audience/resource include this API?
- Which scopes/authorities are granted?
- When does the token expire?
- Has the grant/session been revoked?
- Has the sender constraint (if any) been proven?

RFC 7662 provides the introspection protocol for a protected resource to query the AS. The RFC does not mandate a single architecture for caching, gateways, or push distribution. That is a system design decision.

## 2. Introspection is not just picking an HTTP endpoint

When saying “design the introspection mechanism”, you must choose all of:
1. **Verification path:** do requests go directly from RS to AS, through a gateway, or read replicated verified state?
2. **Freshness policy:** how long is a verification result reused?
3. **Revocation propagation:** how quickly do token state changes reach the RS?
4. **Failure policy:** when the AS/cache/event stream is unavailable, how are requests handled?
5. **Trust boundary:** who may query the AS, who may write cache/state, and may downstream services trust identity assertions?
6. **Capacity model:** how many lookups/s, bursts, and retries can the AS handle?
7. **Operational ownership:** who operates the AS, cache, gateway, event bus, keys, and alerts?

Choosing the right transport with the wrong freshness or trust boundary still produces an insecure system.

## 3. Common models

<badge color="info">Four main architectural groups</badge>

1. **Remote synchronous:** each cache miss/required request calls AS introspection directly.
2. **Local cache + remote fallback:** RS caches verified results with a short TTL; calls AS on miss/expiration.
3. **Centralized gateway introspection:** API gateway performs authentication/introspection and passes protected identity context to backends.
4. **Push/replicated state:** AS emits token/grant state events for RS or a state service to synchronize; requests read local state, with pull/reconciliation as the verification source.

Models can be combined. For example, cache + synchronous fallback is hybrid; push revocation events can invalidate caches while retaining pull introspection on cache misses.

## 4. Model A: remote synchronous introspection

Basic flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Resource Server
    participant A as Authorization Server
    C->>R: Bearer opaque token
    R->>A: Authenticated POST /introspect
    A-->>R: active + token metadata
    R->>R: Validate issuer/audience/expiry/scope
    R->>R: Apply tenant and object authorization
    R-->>C: Protected response or deny
```

The RS calls the AS for every request (or every authentication attempt) and uses the response directly. Without caching, every request requires fresh verification from the AS.

**Advantages**
- Freshness close to the AS source of truth.
- Revocation can take effect quickly after the AS updates state, depending on AS consistency.
- Centralized token-state logic.
- Easy to explain the audit trail: which AS was queried and which response was received for a request.

**Costs**
- Adds network latency to the request path.
- AS becomes a runtime dependency of every RS.
- AS must handle traffic nearly equal to protected request volume.
- An AS outage can make protected APIs unavailable.
- Pools, timeouts, retries, and cross-region latency must be managed.

Remote synchronous fits when fast revocation matters, request rates are manageable, and AS has sufficient availability/capacity.

## 5. Model B: caching introspection results in the RS

The RS calls the AS on cache miss, then holds a verified projection for a TTL:

```mermaid
flowchart TD
    A[Bearer token arrives] --> B[Build trusted cache key]
    B --> C{Fresh verified entry?}
    C -->|Yes| D[Use cached projection]
    C -->|No| E[Call AS introspection]
    E --> F{Valid response?}
    F -->|active true| G[Validate profile and store bounded entry]
    F -->|active false| H[Deny token]
    F -->|Dependency failure| I[Unknown state: fail closed]
    G --> D
    D --> J[Scope, tenant and object authorization]
    H --> K[401 token invalid]
    I --> L[502/503/504 by API contract]
    J --> M[Protected response or authorization deny]
```

Caching helps reduce:
- AS request volume.
- Median/p95/p99 latency after cache warm-up.
- Impact of AS latency on the request path within the freshness window.

However, caching reduces freshness. If a token is revoked right after a successful introspection, the RS may continue accepting the old projection until the cache expires or is invalidated.

Therefore, cache TTL is a **security policy**, not merely a performance setting.

## 6. Model C: centralized gateway performing introspection

The gateway receives the Bearer token, calls the AS or caches the result, and then decides whether to forward the request.

Backends may receive:
- Original Bearer token to re-verify themselves.
- A trusted identity assertion/header signed by the gateway or protected by mTLS.
- An internal token with a dedicated audience for the backend.
- A combination of gateway authentication and backend authorization.

**Advantages**
- Centralizes HTTP clients, caches, retries, and telemetry.
- Backend services have fewer AS caller credentials to configure.
- Common policies can be governed at one point.
- Reduces the number of RSs calling the AS directly.

**Risks**
- Gateway becomes a critical dependency and bottleneck.
- Backends may trust forged headers if the gateway fails to strip client-supplied identity headers.
- Identity assertions could be replayed or used with the wrong audience.
- Gateway authentication does not replace object-level authorization inside the backend.
- A gateway decision may lack sufficient tenant/owner/business policy context.
- Backends could be reached bypassing the gateway if network policies do not block it.

A gateway fits when the platform has a strong gateway, trust propagation is explicitly designed, and backends still check domain authorization.

## 7. Model D: push/replicated token state

The AS can emit events when tokens/grants/sessions are revoked or changed. A state service/RS consumer receives events and updates local state/caches.

Illustrative flow:

```mermaid
flowchart LR
    A[Authorization Server] --> E[Durable event stream]
    E --> C[Consumer / state projector]
    C --> R1[RS region A state]
    C --> R2[RS region B state]
    R1 --> Q1[Local verification lookup]
    R2 --> Q2[Local verification lookup]
    A --> P[Periodic pull reconciliation]
    P --> C
```

**Advantages**
- Request path can be local and fast.
- Reduces synchronous dependency calls to the AS.
- Revocation events can invalidate multiple caches/regions.
- Useful when request volume is high or the AS cannot serve one introspection call per request.

**Costs/risks**
- Events can be delayed, lost, duplicated, or arrive out of order.
- Consumers can lag or go offline.
- Local state may lack newly issued tokens.
- Event schemas/versions and replay must be managed.
- Multi-region propagation creates revocation delay.
- RS must verify provenance, integrity, and tenant/issuer context of the state.

Push state does not automatically equal introspection. Use it only with an authoritative event contract, durable delivery, replay, reconciliation, freshness limits, and fail-closed behavior when state is too stale.

## 8. Quick comparison of the models

| Criterion | Remote synchronous | RS cache + fallback | Central gateway | Push/replicated state |
| --- | --- | --- | --- | --- |
| Request latency | Higher due to remote call | Low on cache hit | Depends on gateway/cache | Low when local state is fresh |
| AS load | High | Reduced by cache hits | Centralized, may reduce duplication | Lower on the request path |
| Revocation freshness | Close to AS state | Bounded by TTL/invalidation | Per gateway cache/events | Per propagation lag |
| AS outage | Requests needing introspection affected | Fresh cache can serve within budget | Gateway still depends on AS/cache | Can continue if replica is fresh |
| Complexity | Low-medium | Medium | Medium-high | High |
| Multi-region | Cross-region remote call | Local cache + fallback | Gateway topology | Event replication/reconciliation |
| Failure modes | AS/network/pool | AS + cache + stale entry | Gateway + trust propagation | Event lag/loss/state drift |
| Best fit | Fast revocation, moderate load | Most APIs needing balance | Platforms with standardized gateways | High load, local latency, mature event platform |

There is no universally best model. The decision depends on the freshness/revocation budget, latency SLO, AS capacity, topology, and operational maturity.

## 9. Start from revocation requirements, not from Redis

Ask:
- After revocation, at most how long may an RS continue accepting the token?
- Must revocation take effect synchronously across all regions?
- Is it acceptable for an already in-flight request to finish after revocation?
- What is the maximum token lifetime?
- How long may caches be used during an AS outage?
- Do revocation events have a propagation SLA and replay?
- If the event stream lags, must local state stop being used?
- Are there token/session/grant revocations by user/client/tenant?

Without answers to these questions, a TTL or push architecture cannot be chosen responsibly.

## 10. Defining the revocation visibility budget

Let:
- \(B_r\): maximum acceptable delay from revocation to RS rejection.
- \(T_c\): maximum positive cache TTL.
- \(T_p\): maximum event propagation delay.
- \(T_d\): detection/reconciliation delay.
- \(T_s\): state/cache update delay.

With pull-only caching, approximately \(B_r \leq T_c + T_d + T_s\) depending on cache invalidation and consistency. With push invalidation, approximately \(B_r \leq T_p + T_s\), though if events can be lost, fallback reconciliation/freshness timeouts are needed.

This is an architectural budget to measure, not an automatic RFC guarantee. Set alerts when propagation exceeds the budget and fail closed when state exceeds maximum age.

## 11. Freshness budgets must also account for token expiry

Positive cache TTL must not exceed:
- Configured maximum freshness window.
- Remaining time until exp.
- Other claim/policy freshness limits.
- Resource's revocation budget.
- Sender-binding/session policies if applicable.

Example:

\[
TTL_{\text{effective}} =
\min(TTL_{\text{configured}}, exp-now, B_r)
\]

This formula is a design framework; add safety margins for clock skew, processing delay, and invalidation propagation. Do not reset TTL when copying from L2 cache to L1.

## 12. Caching cannot provide immediate revocation without invalidation

Suppose:
- 10:00:00 RS introspects token, receives active.
- 10:00:01 AS revokes token.
- 10:00:02 RS receives another request and uses positive cache with 30 seconds of TTL left.

The RS can accept the token even though the AS revoked it. If revoke-to-deny must be under 2 seconds, a 30-second TTL fails to meet it.

Ways to reduce lag:
- Lower positive TTL.
- Push invalidation with durable/replay semantics.
- Use a revoke epoch/fence in the cache.
- Query online for sensitive operations.
- Shorter token lifetimes (shrinks the final window, does not replace revocation).
- Separate resources with different risk/freshness requirements.

Do not claim “having a cache and a revoke endpoint” equals immediate revocation.

## 13. Choose by operation risk class

Not every endpoint has the same freshness requirements:

| Operation | Suggested freshness |
| --- | --- |
| Public catalog read for logged-in user | Short cache may be acceptable if policy permits |
| Personal data read | Cache must respect tenant/owner context and revoke budget |
| Profile update | Freshness and session revocation must be clear |
| Funds transfer/permission change | May require online verification or stronger transaction authorization |
| Admin/security settings | Fresh verification, MFA/step-up, and strict policy |
| Logout/revoke management | Needs fast revoke state updates and invalidation |
| Long-running job | Re-check state before sensitive actions or at checkpoints |

These are risk-based suggestions, not RFC rules. An active token does not automatically authorize object-level actions; the backend must still verify owner/ACL/business policies.

## 14. Do not confuse introspection freshness with authorization freshness

Introspection returns token metadata at the time the AS processes it. However, authorization can change independently:
- User is removed from a tenant.
- Role/group membership changes.
- Resource ownership changes.
- Account is suspended.
- Consent is withdrawn.
- Policy version changes.
- Client registration is disabled.

If the RS caches the entire principal/authorities for too long, it can retain stale permissions even while the token remains active. Decide which claims belong to the token snapshot, which must come from domain authorization sources, and the freshness budget of each source.

## 15. Identify the threat model and trust boundaries before choosing

Scenarios to evaluate:
- Stolen/replayed Bearer tokens.
- Exposed RS introspection client secret.
- Spoofed AS endpoint/issuer or broken DNS/TLS.
- Cache key collisions/context confusion.
- Cross-tenant cache reuse.
- Event injection/replay/out-of-order delivery.
- Gateway header spoofing.
- Stale replicas after a region partition.
- Log/APM token leakage.
- Internal services bypassing the gateway.

Each architecture has a different attack surface. Choose based on the threat model and existing controls, not solely latency benchmarks.

## 16. Spring Security: remote opaque introspection is a straightforward baseline

For a Servlet Resource Server, opaque token configuration can be declared in `SecurityFilterChain`:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/health").permitAll()
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()))
        .build();
}
```

Spring Boot can configure the introspection URI and client credentials via properties matching your version. Illustrative example:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://as.example.com/oauth2/introspect
          client-id: orders-resource-server
          client-secret: $ORDERS_RS_INTROSPECTION_SECRET
```

Property names and behaviors must be verified against the application's Spring Boot/Spring Security version. Secrets must come from a secret manager/environment injection; never commit them into YAML.

This is the remote introspection baseline. When adding caching, retries, or custom error mapping, preserve the delegate's clear semantics and test through the real filter chain.

## 17. Spring Security: custom OpaqueTokenIntrospector for a cache decorator

The standard introspector can be wrapped with a decorator to cache verified projections:

```java
final class CachingOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final VerifiedPrincipalCache cache;

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        CacheKey key = cache.keyForTrustedContext(token);

        OAuth2AuthenticatedPrincipal cached = cache.getFresh(key);
        if (cached != null) {
            return cached;
        }

        OAuth2AuthenticatedPrincipal verified =
            delegate.introspect(token);

        validateRequiredAttributes(verified);
        cache.putIfStillFresh(key, verified);
        return verified;
    }
}
```

This is a **skeleton**, not a complete production implementation. It still needs:
- Constructor/dependency injection.
- HMAC key derivation and canonical context.
- TTL derived from exp and freshness/revocation policies.
- Conditional writes/revocation fencing.
- Negative-cache policy.
- Serialization allowlist.
- Metrics/logging/redaction.
- Concurrency/single-flight.
- Error taxonomy preserving dependency failures.

Do not cache exceptions as principals. Do not cache raw tokens. If the delegate throws due to an AS outage, the decorator must propagate a typed dependency failure or preserve the cause for the handler to classify.

## 18. Spring Security: cache projections must preserve exact authorities

If the cache only stores attributes and omits authorities, authorization behavior may change between cache hits and misses. If the cache keeps authorities without a policy version, new role/scope mappings might not apply.

Define the projection:
- Stable principal name.
- Attribute allowlist.
- Authorities mapped from verified scopes/claims.
- Issuer/resource registration.
- Audience validation context.
- Expiry/notAfter.
- Mapper/policy version.
- Revocation fence.

When the mapper version changes, invalidate the namespace or re-project per policy; do not use stale authorities indefinitely.

## 19. Spring Security: do not let gateway and RS authenticate under conflicting policies

If the gateway has already introspected:
- The backend can re-verify the original Bearer token.
- Or the backend trusts an internal assertion/token issued by the gateway under a trust contract.
- Or the gateway only handles coarse authentication while the backend still introspects/authorizes.

Never both remove authentication at the backend and leave the backend reachable from the internet or untrusted internal networks.

If using identity headers:
- The gateway must strip identically named headers sent by clients.
- Assertions must be integrity-protected (signed tokens or mutually authenticated trusted channels).
- Include issuer, audience, expiry, request context, and an anti-replay strategy.
- The backend trusts gateway identity only per network/certificate/issuer allowlist.
- Never allow a service to forge `X-Authenticated-User` headers to bypass auth.
- Object/tenant/business authorization remains at the backend.

## 20. Gateway pattern: identity assertions have their own audience and lifetime

An internal identity assertion should:
- Be signed with a dedicated key belonging to the gateway/identity broker.
- Carry iss, aud, exp, subject, and minimal authorities.
- Have a dedicated token-use/profile, distinct from end-user access tokens.
- Have rotation/key discovery and revocation/short lifetime policies.
- Be accepted only by the specific backend audience.
- Omit the full introspection response or unnecessary PII.

If the assertion is a bearer token, it also carries replay risk. Use mTLS-bound tokens or a sender-constrained mechanism if required by the threat model.

## 21. Capacity planning: calculating AS lookup rate

Let:
- \(\lambda_r\): incoming protected requests/second.
- \(h\): effective positive cache hit ratio.
- \(\lambda_m\): introspection misses/second.
- \(a\): average HTTP attempts per miss (including retries).
- \(\lambda_a\): AS HTTP attempts/second.

Approximately:

\[
\lambda_m = \lambda_r(1-h)
\]

\[
\lambda_a = \lambda_m \times a
\]

Example:
- 4.000 requests/s.
- 90% cache hit ratio.
- 1,1 attempts/miss.

\[
\lambda_m = 4.000 \times 0,10 = 400
\]

\[
\lambda_a = 400 \times 1,1 = 440\ \text{AS attempts/s}
\]

Uncached remote synchronous has h=0, resulting in nearly 4.000 attempts/s before retries. Actual figures also depend on token reuse, single-flight, route mix, and AS behavior.

## 22. Capacity planning: bursts and cold starts matter more than averages

Do not size only for averages:
- Rolling restarts make L1 caches cold.
- Redis failovers spike miss rates.
- TTLs expire simultaneously.
- Batch jobs start at the same time.
- AS recovery triggers client retries.
- A hot issuer/tenant creates skew.
- Autoscaling adds pods with empty local caches.

Check:
- Peak misses/s.
- Burst duration.
- Max in-flight AS requests.
- Connection pool size.
- AS quotas/rate limits.
- Queue wait/acquire timeouts.
- Retry budget.
- Cold-start behavior.
- Cache stampede protection.

Load tests must simulate cold caches, slow/503 AS responses, and multiple pods recovering simultaneously; warm-cache benchmarks are insufficient.

## 23. Latency budget: sum cache, network, and authorization

A request path may consist of:

\[
T_{\text{request}} =
T_{\text{cache}} +
T_{\text{introspection}} +
T_{\text{profile}} +
T_{\text{authorization}} +
T_{\text{business}}
\]

Remote synchronous puts \(T_{\text{introspection}}\) on the critical path. Cache hits reduce this part yet still incur cache lookup and policy validation.

Measure p50/p95/p99 for:
- Cache lookup.
- AS connection/acquire.
- AS response.
- End-to-end introspector.
- Authorization policy.
- Protected API.

Do not use average latency for decisions; tail latency and timeout correlation typically determine user impact.

## 24. Multi-region: choosing where introspection and caches live

Patterns:
- RS calls AS in the same region.
- RS calls a global AS endpoint.
- Regional AS replicas read shared token state.
- Regional caches receive push invalidations.
- Regional gateway introspection.

Check:
- Do AS replicas have consistent token state?
- How long is cross-region revoke event lag?
- Could region failover serve stale state?
- Are cache namespaces/issuer registrations identical?
- Clock skew between regions?
- Secret/key rotation propagation?
- Could DNS/failover route to a different issuer?
- Does region partition default to fail closed?

If revocation must be global within 1 second, measure p99 propagation across all regions and test partitions. Do not infer it from event broker publish latency.

## 25. Token lifetime is an extra layer, not a substitute for introspection design

Short access token lifetimes limit how long a token persists if unrevoked. However:
- Short lifetime does not prevent replay while the token is active.
- Does not fix wrong audience.
- Does not fix AS outage/error mapping.
- Does not replace sender constraints.
- Does not clear stale caches if cache TTL exceeds exp.
- Refresh token/session lifecycles still need management.

Design TTL/cache/revocation together with token lifetime; do not pick a long cache just because tokens “expire soon” on security-sensitive operations.

## 26. Decision matrix: scoring by system constraints

Options can be scored with weights from 1–5:

| Criterion | Suggested weight | Remote sync | Cache + fallback | Gateway | Push state |
| --- | ---: | ---: | ---: | ---: | ---: |
| Revocation freshness | 5 | 5 | 2–4 | 2–4 | 3–5 |
| Request latency | 4 | 2 | 5 | 3–4 | 5 |
| AS load reduction | 3 | 1 | 4 | 3–4 | 5 |
| Operational simplicity | 3 | 4 | 3 | 3 | 1–2 |
| Multi-region scale | 3 | 2–3 | 3–4 | 3–4 | 4–5 |
| Dependency isolation | 4 | 1 | 3 | 2–3 | 4 |
| Event-platform dependency | 2 | 5 (none) | 4 | 4 | 1 |

These scores are only starting assumptions. Adjust based on:
- Required revoke-to-deny budget.
- API p99 SLO.
- AS throughput/availability.
- Expected cache hit ratio.
- Regions/tenants.
- Team operational maturity.
- Existing gateway/event platform.
- Security incident tolerance.

Do not sum scores mechanically if a hard security requirement fails. An option violating the revoke budget must be eliminated despite a high total score.

## 27. Elimination rules before scoring

Eliminate an option if:
- It cannot prove token issuer and audience.
- It fails open when the AS/replica is unavailable.
- Caches/events can resurrect revoked tokens.
- Gateway headers can be spoofed by clients.
- Backends have uncontrolled gateway bypass paths.
- Event state lacks provenance/reconciliation.
- Freshness exceeds budget without an owner/alert.
- There is no capacity budget for AS/cold-start/retries.
- Tokens/credentials cannot be redacted.
- Negative cases cannot be tested.

Hard security invariants are gates; a high latency score cannot compensate for a trust failure.

## 28. Decision example for a moderate-load internal API

Assumptions:
- 600 requests/s peak.
- One AS in the same region.
- 5-second revocation budget.
- 10-minute token lifetime.
- Most tokens reused multiple times.
- 250ms API p99 budget.
- Redis HA available.

A possible design:
1. RS local L1 + Redis L2 positive cache.
2. Maximum effective TTL of 2 seconds, hard-bounded by exp and revoke policy.
3. Push invalidation events on grant/token revocation.
4. Cache misses call AS synchronously with timeouts inside the API budget.
5. No fresh cache + AS unavailable returns a dependency error and fails closed.
6. Reconciliation checks event lag.
7. High-risk admin/money endpoints perform online introspection or re-check authorization.
8. Load test cold caches and AS outages.

This is only an example. A 2-second TTL only fits if measured event/clock/cache behavior proves a 5-second revoke-to-deny; otherwise lower the TTL or change the architecture.

## 29. Decision example for a multi-region, very high-traffic platform

Assumptions:
- Tens of thousands of requests/s.
- Many RS services and regions.
- AS introspection cannot serve every request.
- Durable event platform with replay and an operational owner.
- Revocation budgets defined by risk class.

Options:
1. AS emits authoritative revocation/change events.
2. Regional projectors update local verified state/tombstones.
3. Each region maintains a watermark and maximum state age.
4. Push events invalidate local caches.
5. Pull reconciliation cross-checks against the authoritative source.
6. Local verification runs only while the watermark is fresh.
7. If the watermark exceeds budget, route to pull introspection or fail closed.
8. High-risk actions require online verification/step-up.
9. Event schemas have versioning, integrity, and idempotent generation.
10. Test broker outages, region partitions, replay, and out-of-order delivery.

Do not use a best-effort event bus as the local auth source for every request without consistency controls.

## 30. ADR: recording the introspection architecture decision

An Architecture Decision Record should include:

```markdown
# ADR: Opaque token introspection strategy

## Context
- Resource servers:
- Issuers / AS registrations:
- Peak requests per second:
- Regions / tenants:
- API latency SLO:
- Revocation-to-deny budget:
- Token lifetime:
- Availability requirements:

## Options considered
- Remote synchronous introspection
- RS cache + remote fallback
- Centralized gateway
- Push / replicated state
- Hybrid by risk class

## Decision
- Selected pattern:
- Cache/freshness policy:
- Event/reconciliation policy:
- Failure behavior:
- Trusted caller and audience model:

## Consequences
- AS capacity:
- Request latency:
- Revocation visibility:
- Operational owners:
- Failure modes:
- Residual risks:

## Validation
- Load tests:
- Revocation tests:
- AS outage tests:
- Multi-region tests:
- Security approval:
```

ADRs must record assumptions and evidence. If AS capacity, token reuse, or revoke budgets change, revisit the decision rather than merely bumping the cache TTL.

## 31. Test matrix for introspection selection

| # | Scenario | Must prove |
| --- | --- | --- |
| 1 | Remote sync, active token | Correct caller/issuer/audience and allow |
| 2 | Remote sync, active false | Deny, do not treat as AS outage |
| 3 | AS timeout, no cache | Fail closed, dependency error |
| 4 | AS 401 caller auth | Classify as RS credential failure |
| 5 | AS 429/503 | Bounded retry, no fail open |
| 6 | Cache fresh positive | Hit within proper context |
| 7 | Cache expired | Remote introspection or deny when AS down |
| 8 | Cache entry past exp | Deny |
| 9 | Revoke during cache TTL | Deny within revoke budget |
| 10 | Duplicate invalidation event | Idempotent |
| 11 | Out-of-order event | Does not roll back revoke generation |
| 12 | Event stream lag | Watermark alerts/denies per policy |
| 13 | Lost event + reconciliation | State corrected |
| 14 | L1 cold start | No AS stampede |
| 15 | Redis unavailable | L1/AS fallback within budget |
| 16 | AS and cache both down | No principal/no protected side effects |
| 17 | Cross-RS cache lookup | No context reuse |
| 18 | Wrong audience | Deny |
| 19 | Cross-tenant request | Deny per membership/ACL |
| 20 | Gateway identity header spoof | Client header stripped/rejected |
| 21 | Direct backend bypass | Network/policy blocks bypass |
| 22 | Assertion wrong audience/expired | Backend rejects |
| 23 | DPoP/mTLS binding mismatch | Deny request proof |
| 24 | Multi-region partition | Freshness gate/fail closed |
| 25 | Secret/key rotation | Continuous caller/issuer trust |
| 26 | Policy mapper version change | Cache projection invalidated/rebuilt |
| 27 | Retry storm | Global attempt budget preserved |
| 28 | Full load + cold cache | AS pool/latency stays within budget |

Verify status, principal, authorities, side effects, cache state, event offsets, and AS attempts. Testing a single 200 response does not prove the architecture.

## 32. Step-by-step rollout and migration

1. Document ADR, owners, SLO, and revocation budget.
2. Register dedicated RS callers at the AS with least privilege.
3. Deploy the remote introspection baseline.
4. Test issuer/audience/scope/expiry/tenant and AS failure semantics.
5. Measure AS calls/s, latency, and token reuse.
6. Add versioned cache namespaces/schemas with hard-bounded TTL.
7. Canary cache and compare decisions against remote introspection in shadow mode if possible.
8. Add push invalidation after event contracts/replay/reconciliation are verified.
9. Test mixed-version/region behavior.
10. Ramp traffic only after passing positive/negative gates.
11. Maintain a rollback path compatible with already-issued tokens.
12. Record residual risks and operate dashboards/alerts.

Shadow comparisons must avoid sending raw tokens to unauthorized places. Never allow shadow paths to execute business side effects.

## 33. Runbook: AS introspection unavailable

1. Classify AS timeout/5xx, caller 401/403, 429, TLS, DNS, and protocol failures.
2. Check AS attempts/s, p99, pool pending, and retry ratio.
3. Check cache age, hit ratio, and remaining notAfter.
4. Use fresh verified caches only within the policy budget.
5. Cache misses/expired entries must create no principal.
6. Reduce retry amplification, open circuit breakers, and bound concurrency.
7. Check AS deployment, caller credentials, and network paths.
8. If gateway/push state is used, check freshness watermarks.
9. Never disable audience/tenant/scope validation to reduce errors.
10. Upon recovery, verify active/inactive, revoked-to-deny, and cache reconciliation.

## 34. Runbook: revocation propagation exceeds budget

1. Identify when the AS committed the revocation.
2. Trace event publish, broker offset, consumer apply, cache invalidation, and RS region.
3. Check event lag, duplicates, out-of-order events, and dead-letter queues.
4. Check cache entry age and in-flight writes.
5. Enable deny/online-check for affected issuers/resources if required by policy.
6. Reconcile authoritative revoke state.
7. Scoped-invalidate entries by generation/namespace.
8. Run synthetic revoked-token tests in all regions.
9. Record incident impact and actual revoke-to-deny duration.
10. Restore local verification only when watermarks and reconciliation pass.

Do not treat successful event publication as proof that all RSs have rejected the token.

## 35. Observability: metrics for the chosen mechanism

Suggested custom metrics:

```text
oauth_introspection_lookups_total{path,outcome}
oauth_introspection_http_attempts_total{issuer_group,outcome}
oauth_introspection_duration_seconds{path}
oauth_token_cache_requests_total{layer,result}
oauth_token_cache_entry_age_seconds
oauth_revocation_event_lag_seconds{region}
oauth_replica_watermark_age_seconds{region}
oauth_revocation_to_deny_seconds{region}
oauth_introspection_inflight
oauth_introspection_pool_pending
oauth_introspection_retry_attempts_total{reason}
oauth_gateway_authentication_results_total{outcome}
```

Labels must be bounded: never use tokens, subjects, emails, raw tenant IDs, or arbitrary issuer URLs as labels.

Monitor separately:
- Cache hit ratio.
- Logical lookups vs. HTTP attempts.
- AS p95/p99 and error categories.
- End-to-end revocation event lag.
- Oldest replica watermark.
- Unauthorized successes/security canaries.
- Multi-region consistency.
- Client-visible API availability.

## 36. Anti-patterns when choosing introspection

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Choosing TTL by latency benchmark | Revocation lag violates policy | Start from revoke budget |
| Cache key contains only token | Context/tenant confusion | HMAC + issuer/RS/audience/tenant |
| Positive cache without hard exp | Expired token stays active | Absolute notAfter |
| Infinite stale-if-error caching | AS outage turns into fail-open | Freshness cap, fail closed |
| Caching dependency exceptions as inactive | Token state misclassified | Typed outcomes |
| Gateway trusts X-User from client | Identity spoofing | Strip, signed assertion, mTLS |
| Backend drops auth because gateway exists | Bypass path | Network isolation + trust validation |
| Best-effort push events | Missed revocations | Durable replay + reconciliation |
| Replicas without watermarks | Unknown state staleness | Freshness gate |
| Old event overwrites newer revoke | Token resurrected | Monotonic generation/CAS |
| Infinite retries when AS is down | Retry storm | Budget/backoff/bulkhead |
| One policy for all endpoints | High-risk endpoints too stale | Risk-based verification |
| Testing only cache hits | Misses outages/races | Cold-cache/fault-injection tests |

## 37. Checklist for choosing the introspection mechanism

### Security and freshness
- [ ] Revoke-to-deny budgets exist by risk class.
- [ ] Issuer, RS caller, and audience allowlists exist.
- [ ] Scope/tenant/object authorization runs after introspection.
- [ ] Cache TTL is hard-bounded by exp and policy.
- [ ] Push state has provenance, integrity, sequence, and replay.
- [ ] Watermark/max state age and fail-closed rules exist.
- [ ] No fail-open when AS/cache/event state is unavailable.
- [ ] Sender constraints are verified on every request.

### Performance and availability
- [ ] Peak miss rate and AS attempts/s are measured.
- [ ] p95/p99 latency budget exists.
- [ ] Pools, timeouts, retry budgets, jitter, and bulkheads exist.
- [ ] Cold-start/cache stampede plans exist.
- [ ] AS capacity is verified via load tests.
- [ ] Multi-region/failover tests exist.
- [ ] Cache/event outages have clear degraded modes.

### Operations and governance
- [ ] ADR and owners exist for AS/cache/gateway/event projector.
- [ ] Dashboards/alerts exist for cache age, AS errors, and revoke lag.
- [ ] Reconciliation and disaster recovery exist.
- [ ] Secret/key rotation exists.
- [ ] Positive/negative and fault-injection test matrix exists.
- [ ] Client-facing error contract exists.
- [ ] Rollback path compatible with existing tokens exists.

## 38. Self-check questions

**1. Does RFC 7662 mandate caching or push events?**  
No. The RFC defines the introspection protocol; caching and event distribution are architectural choices.

**2. What advantage does remote synchronous have?**  
Freshness close to the source of truth and less cache consistency complexity, in exchange for latency and AS dependency.

**3. What does positive caching weaken?**  
Revocation freshness; the RS may accept tokens until the TTL expires or invalidation arrives.

**4. Why is cache TTL a security policy?**  
It determines the maximum window during which an RS can reuse an old active decision.

**5. Do push events automatically guarantee immediate revocation?**  
No. Durable delivery, propagation measurement, replay, and reconciliation are needed.

**6. How do invalidation events differ from full state projection?**  
Invalidation only clears caches; full projection enables local decisions but imposes stricter integrity/schema/freshness requirements.

**7. Why are watermarks needed?**  
So the RS knows whether a replica/event consumer is keeping up with the source or whether state is too stale.

**8. Which contexts should a cache key contain?**  
Token fingerprint, issuer, RS caller, audience/resource, and tenant/policy context if applicable.

**9. Can DPoP proof results be cached?**  
Do not reuse one request's proof for another request; proofs must be verified per request.

**10. Does gateway introspection replace object authorization?**  
No. Backends must still verify tenant, owner, ACL, and business rules.

**11. Why must backends prevent gateway bypass?**  
If backends are directly reachable, attackers can bypass gateway authentication.

**12. Do positive cache and negative cache share the same TTL?**  
No. Risks and semantics differ; negative caches typically need short TTLs or should not be used.

**13. When both AS and cache are down, how should requests be handled?**  
Without verified fresh state, fail closed and create no principal.

**14. Why must cold caches be capacity tested?**  
Cold starts can spike miss rates and AS attempts suddenly.

**15. Why is average latency insufficient?**  
Tail latency p95/p99 governs API SLOs and timeout behavior.

**16. Should one mechanism be used for every API?**  
Not necessarily; they can be classified by risk/freshness budgets.

**17. When is push/replicated state suitable?**  
When throughput/local latency matter and the event platform has durable replay, watermarks, reconciliation, and owners.

**18. When to choose remote synchronous?**  
When freshness is critical, the AS has ample capacity/availability, and remote latency stays within budget.

**19. Why is an ADR needed?**  
To preserve assumptions, alternatives, tradeoffs, owners, residual risks, and verification evidence.

**20. Core principle?**  
**Choose the introspection mechanism based on revocation budget, latency/availability SLOs, and trust boundaries. Caches, gateways, and push state only reduce remote call costs when issuer/audience/scope/tenant validation, freshness caps, failure semantics, and reconciliation paths remain intact. Without verified fresh state, grant no access.**

## 39. Hybrid model is often the balanced choice

A typical hybrid flow:
1. RS checks the local positive cache.
2. Cache hits are used only if context matches and the entry is within the freshness budget.
3. Cache misses/expired entries call AS introspection synchronously.
4. AS `active:false` produces a short negative outcome or no cache per policy.
5. AS dependency failures never become inactive; without a fresh verified entry, fail closed.
6. Push revocation events invalidate caches faster than TTL.
7. Background reconciliation detects event lag/loss.

Hybrid keeps the AS as the verification source on cache misses while cutting load/latency on cache hits. Complexity is higher than remote-only because cache correctness and invalidation races must be managed.

## 40. When to choose remote synchronous?

Choose remote synchronous when:
- Revocation visibility budgets are very tight and no sufficiently reliable event infrastructure exists.
- Request rates are moderate or AS has spare capacity.
- Cross-region latency is acceptable.
- AS availability meets the API's SLO.
- Token metadata/authorization state changes frequently and needs high freshness.
- The team wants to minimize cache consistency complexity.

Do not choose it if the AS cannot sustain request volume, AS outages cannot impact the API, or remote calls breach the p99 latency budget.

## 41. When to choose RS cache + remote fallback?

Choose cache + fallback when:
- The same token is used multiple times within the TTL.
- AS call latency/cost is significant.
- The revoke-to-deny window can be quantified.
- Trusted cache storage exists and contexts are properly isolated.
- Capacity plans cover cache misses, cold starts, and AS outages.
- Security owners accept the freshness window.

Do not choose positive caching if requirements mandate every request see revocations immediately without push invalidation or online checks.

## 42. When to choose a centralized gateway?

A gateway is advantageous when:
- Multiple backends share a single identity policy.
- The platform already has HA gateways, autoscaling, and observability.
- Trust propagation to backends is protected via mTLS/signed assertions or token exchange.
- Network policies block backends from bypassing the gateway.
- Backends still enforce their own domain authorization.
- The gateway team has ownership, on-call, and capacity budgets.

Do not pick a gateway merely to “avoid adding Spring Security” if backends remain directly reachable or must trust client-supplied headers.

## 43. When to choose push/replicated state?

Push/replication fits when:
- Throughput is very high and local read latency is critical.
- AS can emit authoritative, durable events.
- Event sequencing/versioning, replay, idempotent consumers, and reconciliation exist.
- Freshness watermarks/heartbeats let RS detect replica lag.
- Systems can fail closed when state is too old or consumers lose sync.
- Owners operate the event bus and state projectors 24/7.

Do not choose it if the event stream is best-effort, lacks replay, cannot detect lost events, or cannot verify replica provenance.

## 44. Should push revocation events be invalidation signals or full token state?

Two distinct options:

**Invalidation event**
- Event signals that a token/grant/session was revoked or generation incremented.
- RS deletes positive cache entries or records revoke tombstones.
- When principals/claims are needed, RS still calls the AS.
- Payloads carry less sensitive metadata.

**Full state projection**
- Event carries enough state/token metadata for RS to verify locally.
- Eliminates more remote introspection calls.
- Demands strict schema versioning, integrity, ordering, replay, retention, and reconciliation.
- Flawed projections can grant access across multiple RSs/regions.

Starting with invalidation is usually simpler. Use full projection only when throughput/freshness requirements genuinely demand it and the event platform guarantees the semantics.

## 45. Event delivery: at-least-once, duplicates, and ordering

Event consumers should assume:
- Messages can be delivered multiple times.
- Consumer restarts can replay events.
- Events can arrive out of order.
- Partitions/regions can lag.
- Event schemas can change versions.
- An event might be published while a projection has not yet committed.

Use event IDs/idempotency keys, entity generations/versions, and monotonic updates. Older events must never overwrite newer revocation states.

Do not assume broker acknowledgement means every RS region has applied the event. Measure end-to-end propagation to state stores/consumer watermarks.

## 46. Heartbeats and freshness watermarks for replicated state

A local replica must know how closely it is keeping up with the AS/event stream.

Monitor:
- Last successful event offset/sequence.
- Last heartbeat from the publisher.
- Last successful reconciliation.
- Oldest unapplied event age.
- Projection schema version.
- Per-issuer/tenant stream watermark.

If the watermark is too stale, local state lacks sufficient freshness to authenticate per policy. Then:
- Stop positive local decisions for the affected scope.
- Use pull introspection if still possible.
- If pull is also unavailable, fail closed.
- Alert owners and record degraded mode.

A replica whose “process is healthy” does not guarantee its data is fresh.

## 47. Pull reconciliation is a safety net, not optional

Push events can be lost due to publisher, broker, consumer, or projection bugs. Periodic reconciliation helps:
- Compare state/versions against the source of truth.
- Detect missing sequences.
- Rebuild projections after consumer bugs.
- Check token/grant revocations that have not reached a region.
- Verify disabled issuer/client registrations.

Reconciliation must have bounded load and never scan the entire token store uncontrollably. Partitioned cursors, change logs, or revocation generations can be used.

Without an authoritative pull/rebuild path, state drift can persist indefinitely unnoticed.

## 48. Designing cache keys to prevent context confusion

Do not key caches solely by token string or subject.

Cache keys must isolate at least:
- Token fingerprint via HMAC (do not log raw tokens).
- Issuer/trusted registration.
- RS/client registration calling introspection.
- Resource/audience context if results depend on resource.
- Tenant/security domain if AS semantics partition tenants.
- Policy/schema version if projections change.

Conceptual example:

```text
cacheKey = HMAC(
    cacheKeySecret,
    issuerId || resourceServerId || audience || tenantId || rawToken
)
```

Use delimiters/length-prefixed canonical encoding to prevent ambiguity; key secrets must have a rotation plan. Never use raw tokens as Redis keys that can appear in monitoring/debug output.

## 49. Cache projections: store the minimum required

Positive entries may contain:
- Verified `active=true`.
- Issuer/resource registration identity.
- Subject/principal identifier needed by the API.
- Audience/resource.
- Mapped scopes/authorities.
- Verified tenant context.
- `exp`/absolute `notAfter`.
- `validatedAt`.
- Policy/cache schema version.
- Revocation generation/fence.
- Sender-binding metadata if supported by the architecture.

Do not store the entire introspection body if the API only needs a few fields. Do not put PII or sensitive claims into unencrypted/uncontrolled caches.

## 50. Positive caches and negative caches carry different risks

**Positive cache**
- Reduces AS calls.
- May preserve permissions after revocation up to TTL/invalidation.
- Needs TTL shorter than expiry and revoke budget.
- Needs invalidation race handling.

**Negative cache**
- Reduces repeated introspection for inactive/unknown tokens.
- Can cause false denials if a newly issued token has not yet reached an AS replica/eventual-consistency store.
- May hold a token inactive after AS state changes depending on implementation-specific behavior.
- Should have a very short TTL or be omitted without a clear use case.

Do not use the same TTL for positive and negative entries. Never cache dependency failures as inactive results.

## 51. Cache stampedes and single-flight

When caches expire or Redis starts cold, multiple requests with the same token may call the AS concurrently.

Solutions:
- Single-flight/coalescing per cache key.
- Bounded concurrency and semaphores.
- Jittered TTLs to avoid synchronized expiration.
- Bounded pre-warming for hot tokens if safe.
- Request deadlines and cancellation.
- Admission control when AS error rates rise.

Single-flight must never share results across different issuer/audience/tenant contexts. A timed-out caller request should also not let a late response write a stale entry.

## 52. Cache invalidation races with in-flight introspection

Scenario:
1. RS begins introspection, AS returns active.
2. AS revokes the token and emits an invalidation event.
3. Consumer records a revoke fence.
4. Old active response arrives late and tries to write positive cache.

If cache writes do not verify generation/version, the stale active response can resurrect the token.

Required:
- Monotonic generations/revocation epochs.
- Compare-and-set or conditional cache writes.
- Check the latest revoke fence before committing.
- Event sequence ordering.
- Negative tests for the race.
- Absolute notAfter, never granting fresh TTL.

Without race-protection primitives, use safer invalidation strategies and shorten positive TTLs.

## 53. Multi-resource servers: caches must not mix audiences

A token can be introspected by multiple RSs with different visibility/metadata. The AS may apply caller-specific disclosure or resource-specific active semantics.

Therefore:
- Cache namespaces must include trusted AS registration and RS caller context.
- Validate audience/resource at each RS.
- Do not copy principal projections from Orders API to Billing API.
- Do not assume active for one RS means active for every resource.
- If the AS response has an aud array, check member/resource match per policy.
- Scope mappings may vary by API; map via resource-specific mappers.

An active token does not replace audience validation.

## 54. Multi-tenant: tenant context must come from a trusted source

Tenant can be determined from:
- Trusted issuer/AS registration.
- Verified token metadata.
- Server-allowlisted resource registration/host routing.
- Membership/tenant authorization sources.

Do not take tenant from untrusted headers and use it as a cache key/authz decision. If tenant context is unclear or conflicting, deny.

If the same token has rights in tenants A and B, policies must clearly express membership and resource access. Cache entries must not carry tenant A's authority into tenant B.

## 55. Sender-constrained tokens affect introspection choices

If a token has a sender constraint (such as mTLS-bound or DPoP):
- Introspection can return binding metadata like cnf.
- RS must verify the proof/certificate binding per protocol.
- Cached principals must never skip proof verification on subsequent requests.
- Caching an active token does not mean the current request holds a valid proof.
- Gateways must preserve/verify bindings at the right hops; never forward merely a boolean authenticated flag.
- If backends must verify proofs, they must receive sufficient trusted evidence or an internal token with clear semantics.

Do not cache one request's proof result for use on another request.

## 56. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): introspection request, response, active state, and implementation considerations.
- [RFC 7662 section 2.1 — Introspection Request](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.1): POST form and protected-resource authentication.
- [RFC 7662 section 2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): active, scope, audience, expiry metadata.
- [RFC 7662 section 4 — Implementation Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): response caching and security considerations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token revocation endpoint semantics.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer token usage and error semantics.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth security guidance.
- [RFC 8707 — OAuth 2.0 Resource Indicators](https://www.rfc-editor.org/rfc/rfc8707.html): resource-specific access token audience.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449.html): DPoP sender-constrained tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS binding.
- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): OpaqueTokenIntrospector and opaque resource server.
- [Spring Security — Servlet OAuth2 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): bearer filter/provider and configuration.
- [Spring Security — Multi-tenancy](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/multitenancy.html): trusted AuthenticationManagerResolver patterns.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): secure configuration injection.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default, least privilege, and object-level authorization.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle and rotation.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive credential redaction.
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/): load shedding, overload, and retries.
- [Google SRE Workbook — Canarying Releases](https://sre.google/workbook/canarying-releases/): staged rollout and comparison.

> **Takeaway:** **There is no single optimal introspection mechanism for every system.** Remote synchronous maximizes freshness yet shifts latency and availability onto the AS; caching cuts load yet introduces a revocation window; gateways centralize policy yet demand trust propagation and bypass prevention; push/replicated state eliminates remote calls yet requires event durability, watermarks, and reconciliation. Start from the revoke-to-deny budget, API p99, AS capacity, multi-region topology, and threat model. Every positive cache needs an absolute expiry/freshness bound; events need provenance, ordering, replay, and recovery; backends still check audience, tenant, scope, and object authorization. **When verified fresh state is unavailable, fail closed and execute no protected side effects.**
