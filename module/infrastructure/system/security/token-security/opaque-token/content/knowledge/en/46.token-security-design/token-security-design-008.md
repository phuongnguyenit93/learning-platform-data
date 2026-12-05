# Designing Revocation

**Chapter:** Token Security Design  
**Lesson:** Designing Revocation  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
**Language:** Vietnamese

In OAuth 2.0, tokens can be revoked before expiration due to user logout, administrator account suspension, refresh token theft, OAuth client compromise, scope changes, or access no longer being appropriate. With **opaque access tokens**, the Authorization Server (AS) typically holds token state server-side and the Resource Server (RS) checks via introspection. This establishes a solid foundation for centralized revocation, yet the design decision still must answer: does the RS check status on every request or use a cache? When the AS or event bus fails, how long does the system tolerate stale positives? Revoke one token or the entire grant/family? How to prove every RS and region has received the deny state?

**Designing revocation** is not just choosing an endpoint. It is a decision about consistency, freshness, availability, latency, AS capacity, blast radius, and operations. A system needing near-instant revocation for payouts/admin may use online introspection with a very short cache or cache bypass on sensitive routes, combined with push invalidation. A low-risk read API may use a positive cache with a finite TTL and accept an approved revocation lag. Relying solely on short expiry shrinks the exposed-token window yet cannot satisfy immediate revocation requirements.

This lesson belongs to the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module: understanding opaque access tokens in OAuth 2.0, distinguishing them from JWTs, how the RS verifies validity via introspection, and managing scope, audience, expiry, revocation, caching, and resilience. The focus here is selecting and combining revocation mechanisms suited to each threat model.

> **Design principle:** Define the maximum acceptable revocation delay upfront (revocation enforcement SLO). Then choose the authoritative state source, deny distribution mechanism, cache freshness, and failure policy to prove every access path honors the SLO. Never claim “instant revoke” merely because the AS recorded a revoked status.

**Illustrative context:** AS auth-primary issues opaque tokens for orders-api, billing-api, and reports-api; services run across multiple regions. Service names, audiences, timestamps, TTLs, events, and tokens in the lesson are all synthesized examples. SPECIAL_NOTE is empty; there are no additional constraints.

## Learning objectives

1. Distinguish token revocation, expiry, grant/session/client disablement, and authorization denial.
2. Understand the roles of RFC 7009 Token Revocation and RFC 7662 Token Introspection.
3. Compare online introspection, positive caching, push invalidation, denylists, and short-lived token strategies.
4. Choose revocation scope: single access token, refresh token, token family, grant, subject, client, or resource.
5. Quantify revoke lag from AS commit to every RS denying.
6. Design cache TTLs, tombstones, event versions, and stale-fill protection.
7. Choose fail-closed behavior when AS, Redis, event bus, or a region is unavailable.
8. Ensure audience/scope/sender bindings are verified independently of active status.
9. Plan rollouts, concurrency testing, multi-region verification, and incident response.
10. Build an architecture decision record (ADR) explaining tradeoffs and acceptance criteria.

---

## 1. What problem does revocation solve?

An access token typically has an expiry. However, expiry only bounds natural lifetime; it does not adequately cover events requiring early access termination.

Common scenarios requiring revocation:

- User logs out of a device/session.
- User changes password or is locked out on suspected compromise.
- Administrator revokes consent or access permissions.
- Refresh token is stolen or reuse is detected.
- OAuth client secret/private key is exposed.
- Token was issued with wrong audience, scope, or lifetime.
- Employee leaves the organization or workload is decommissioned.
- AS detects a fraud/risk signal and wants to block an active token.
- Client is no longer allowed to call a resource server.
- Incident response must block an exfiltrated bearer credential.

### 1.1. Expiry is not revocation

Expiry is a time condition set at token issuance. Revocation is an early state transition prior to expiry driven by policy or incident. A token can expire without being revoked; a token can also be revoked immediately after issuance.

If access token TTL is 5 minutes, an attacker can use an exposed token during the remaining window without a revocation mechanism or sender constraint. Short TTLs shrink the exposure window yet do not create an immediate deny state by themselves.

### 1.2. Revocation does not automatically stop an already-accepted request

A request may already have:
- completed authentication prior to revocation;
- created a transaction not yet committed;
- enqueued a background job;
- opened a WebSocket or stream;
- triggered downstream side effects.

The design must define the revocation boundary: reject new requests, revalidate before commit, cancel jobs, or close long-lived connections. Do not claim revocation halted all activity if only new requests are blocked.

### 1.3. Revocation is part of the authorization lifecycle

Active token status does not mean every action is permitted. The RS must still verify issuer, audience, expiry, scope, client/subject policy, tenant/resource authorization, and sender constraints. Revocation only answers whether the token is still accepted per AS state.

## 2. RFC 7009 and RFC 7662: two different pieces

| Mechanism | Standard | Role | Primary result |
| --- | --- | --- | --- |
| Token Revocation | RFC 7009 | Authorized client asks AS to revoke a token | Endpoint processes request per RFC semantics |
| Token Introspection | RFC 7662 | RS queries AS for token status | JSON response with boolean active |
| Cache invalidation | Internal design | Clears or overrides positive cache | RS stops using stale active results |
| Grant/family disablement | AS-specific lifecycle | Blocks related group of tokens | Scope per implementation/policy |
| Client/account disablement | AS/IdP policy | Prevents new issuance and revokes related rights | Must handle already-issued tokens |

### 2.1. RFC 7009: revoke request

Synthetic example:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <SYNTHETIC_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<SYNTHETIC_OPAQUE_TOKEN>&token_type_hint=access_token
```

- token is a required parameter.
- token_type_hint is optional; it only hints where the AS should look, without proving token type.
- Client must be authenticated/authorized per AS contract.
- Endpoint must be called over TLS.
- Never pass tokens in URL queries and never log form bodies/Authorization headers.

RFC 7009 defines a token revocation endpoint; there is no uniform bulk revoke API across all ASs. Revoking a grant/family/client may require AS administrative APIs or separate workflows.

### 2.2. HTTP 200 does not prove a token existed

RFC 7009 designs responses to limit token probing. A valid request can receive HTTP 200 even when the token does not exist or was already revoked. Thus HTTP 200 does not prove:
- the token was previously active;
- the right grant/family was revoked;
- all replicas see the new state;
- RS caches have been cleared;
- all regions have stopped accepting the token.

Check status through audit/admin channels and verify at the RS.

### 2.3. RFC 7662: RS checks status

RS calls introspection using an AS-authorized caller identity. Active response:

```json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "orders-web",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893456900
}
```

Inactive response:

```json
{"active": false}
```

active:false can indicate the token does not exist, expired, was revoked, or is not permitted to be disclosed to the caller per AS policy. Do not treat it as a single reason code. HTTP 503/timeout is a dependency error, not an inactive verdict.

### 2.4. RFC 7009 and RFC 7662 must be tested together

A revoke endpoint might return HTTP 200 while an introspection replica still returns active true due to propagation lag or wrong issuer. Conversely, active false might appear because the token expired before the incident occurred. Combine:
- revoke request reference;
- AS authoritative state transition;
- introspection using the right RS caller;
- cache/event propagation;
- protected endpoint probes.

## 3. Core revocation strategies

No single strategy is optimal for every API. Patterns can be combined by risk tier.

| Strategy | How it works | Revoke freshness | Costs/tradeoffs |
| --- | --- | --- | --- |
| Online introspection per request | RS queries AS before accepting request | Close to AS state, depends on consistency | Latency/QPS and AS availability |
| Short-term positive cache | Caches active true for TTL | At most near TTL without push invalidation | Cuts AS load, accepts stale window |
| Push invalidation | AS emits events on revoke to clear cache | Fast when events are delivered | Event system, ordering, replay, observability |
| Local denylist/tombstone | RS checks revoke markers before accepting | Fast when markers are distributed | Storage/replication and key management |
| Short-lived access token | Relies on short expiry, controlled refresh | Bounded by TTL | No immediate revocation, more re-auth/refresh |
| Revoke grant/family/client | Transitions state of credential group | Per AS/RS propagation | Larger blast radius |
| Hybrid risk-tier | Combines caching, events, online checks by route | Per policy per tier | Higher complexity, needs governance |

### 3.1. Online introspection on every request

RS calls AS for each protected request. AS checks authoritative token state or via storage consistency contracts and returns the active verdict.

Advantages:
- revocation takes effect quickly after AS state commit;
- no need to maintain long positive caches;
- easy to update centralized scope/grant state.

Disadvantages:
- increases network round trips;
- AS becomes a request-path dependency;
- introspection QPS approaches protected request QPS;
- AS outages can affect entire RS availability;
- requires connection pooling, deadlines, circuit breakers, and capacity planning.

Online introspection does not guarantee instant revocation if AS reads stale replicas or requests were authenticated before revocation.

### 3.2. Short-term positive cache

RS caches active true results for a bounded TTL. On cache hits, RS avoids calling AS.

Advantages:
- lowers latency and AS QPS;
- tolerates minor network fluctuations within the cache freshness window;
- fits low/medium-risk routes.

Disadvantages:
- revoked tokens may remain accepted until TTL expires;
- cache invalidation/replica lag can widen the window beyond expectations;
- stale-fill races can write back old active results.

TTL must be an absolute deadline, never sliding on each cache hit. Never cache timeouts/503 as active or inactive.

### 3.3. Push invalidation

AS emits events when tokens/grants are revoked. RS consumers evict positive caches or write tombstones.

Advantages:
- lowers revoke lag compared to waiting for TTL;
- avoids introspection on every request;
- can fan out across multiple RSs/regions.

Disadvantages:
- event bus becomes a new dependency;
- events can be delayed, duplicated, out of order, or lost;
- consumer lag/dead-letter queues need monitoring;
- stale-fill races need versioning/fencing;
- events must be authenticated and replay-safe.

Push invalidation typically requires positive cache TTL as a safety bound when events fail to arrive. Events are not an OAuth standard; schemas and delivery semantics are internal contracts.

### 3.4. RS-side denylist/tombstone

RS stores revoked token/grant references and rejects before consulting positive cache. For opaque tokens, references can be HMAC digests namespaced by issuer/resource; never use raw tokens in Redis keys/logs.

Denylists help when:
- fast emergency blocking is needed;
- invalidation events are pushed from the control plane;
- a specific token must be blocked immediately on a specific route/region.

Risks:
- markers lost/evicted/expired too early;
- cache restore resurrects positive state;
- key namespaces fail to isolate audience/caller;
- denylist poisoned if events are unauthenticated;
- cross-region consistency unverified.

### 3.5. Short-lived token strategy

Short token TTL reduces usable time after exposure. Yet tokens remain active until expiry unless the RS has a way to check fresh status. Short TTL is **exposure window reduction**, not a full replacement for revocation.

Useful when:
- tokens have narrow scopes/audiences;
- refresh tokens are protected and rotated;
- routes can tolerate a revoke lag equal to TTL;
- AS does not need online introspection per request.

### 3.6. Hybrid risk-tier strategy

An often sensible design:
- read-only low-risk: short positive cache + push invalidation;
- sensitive data: shorter TTL, mandatory invalidation, periodic revalidation;
- payout/admin/credential changes: online introspection or authoritative freshness check, step-up, and sender constraint;
- emergency incident: bypass cache/disable positive cache per policy, revoke family/grant, and probe every RS.

Tiers must be approved by security/product owners; never infer them solely from HTTP method.

## 4. Criteria for choosing a strategy

Before selecting a cache TTL or event bus, define measurable criteria.

### 4.1. Revocation enforcement SLO

The SLO should specify maximum time from AS committing revoked state until every RS in the blast radius rejects the token. Illustrative examples:
- low-risk read: max 30 seconds;
- sensitive data: max 5 seconds;
- admin/payout: needs fresh authoritative decision on the request path or a proven equivalent mechanism.

These are not RFC-mandated values. Security/product owners must accept them based on impact, threat model, and availability budget.

### 4.2. Risk and blast radius

Consider:
- does the scope read data or mutate state?
- is the audience one API or multiple resources?
- does the subject/client have admin, payment, or tenant-wide privileges?
- does the token have a sender constraint?
- does an attacker hold a refresh token/client credential to mint new tokens?
- can a single token be revoked precisely or must the whole grant/family be revoked?
- can the token be used across multiple regions or long-lived connections?

### 4.3. Availability and dependency budget

Online introspection puts the AS on the request path. When the AS is unavailable, RS must choose between rejecting requests and using fresh cached evidence per policy. Plan capacity for:
- protected QPS and cache miss rate;
- AS introspection QPS;
- DB lookup/replica capacity;
- network latency and connection pools;
- retry budget, circuit breakers, and timeouts;
- regional failover behavior.

### 4.4. Consistency model

Choose explicitly:
- **Strong/authoritative check:** RS gets verdicts from AS state with suitable consistency guarantees.
- **Bounded staleness:** cache has an absolute TTL and maximum age.
- **Eventual propagation:** event invalidation can lag/lose messages, requiring TTL safety bounds and monitoring.
- **Emergency deny override:** tombstones/denylists take precedence over positive cache.

Never describe a system as “strongly consistent” merely because it uses Redis or an event bus. Define write/read consistency, replica lag, and partition behavior.

### 4.5. Operations maturity

Push invalidation works well only with:
- event schema/version owner;
- authenticated publisher/consumer;
- durable delivery or replay;
- idempotency/out-of-order handling;
- DLQs and alerts;
- regional inventory;
- runbooks and periodic drills.

If the organization cannot operate these controls yet, a short positive TTL with online fallback may be simpler and easier to prove.

## 5. Choosing the right revoke scope

Revoking the right target stops attackers without causing overly wide outages.

| Scope | Breadth | When to consider | Consequences |
| --- | --- | --- | --- |
| Single access token | One credential | Specific token exposed/mis-issued | Least impact if accurately identified |
| Single refresh token | One refresh credential | Refresh token exposed | May affect access tokens on same grant per AS behavior |
| Token family | Refresh/access tokens sharing lineage | Refresh reuse or device session compromise | User/device must re-authenticate |
| Authorization grant/consent | Permissions granted by user/client | Consent withdrawn, grant compromise | Multiple related tokens may become inactive |
| Subject sessions/grants | One user identity | Account compromise/offboarding | May log out multiple devices/clients |
| OAuth client | One client/workload | Client secret/private key exposed | May block issuance for many users |
| Resource/audience policy | One API/resource | Resource stops trusting client/issuer | Token stays active at AS yet RS rejects |
| Issuer/key epoch | Very wide scope | AS verifier key compromise or state corruption | Emergency response, large blast radius |

### 5.1. Access token and refresh token

RFC 7009 makes different recommendations:
- When revoking a **refresh token**, the AS **SHOULD** revoke access tokens based on the same authorization grant if the AS supports that relationship.
- When revoking an **access token**, the AS **MAY** revoke related refresh tokens of the same grant.

These are SHOULD/MAY in the RFC and must not be interpreted as uniform mandatory behavior across every AS. Record actual AS behavior in contracts and test suites.

### 5.2. Refresh-token family

If AS uses rotation, each refresh mints a successor token. When reuse of an old refresh token is detected, the entire family/session may have to be revoked because it is uncertain which copy belongs to the legitimate client. Family models need:
- authoritative family ID/lineage;
- atomic rotation;
- reuse detection;
- family revoke state;
- propagation to access tokens issued from the family;
- re-authentication/recovery flows.

### 5.3. Grant and consent

A grant is the authorization source for one or more tokens. Revoking a grant can block new issuance and render dependent tokens inactive, depending on AS implementation. Do not assume revoking an access token automatically revokes the grant. When users withdraw consent, inspect refresh tokens, sessions, and client/device states too.

### 5.4. Subject/client disablement

Disabling a user or OAuth client may block new token issuance while already-issued tokens remain active unless the AS binds state checks into introspection. The RS/AS contract must clarify:
- does introspection check account status every time?
- does client disablement make old tokens inactive?
- propagation to replicas/caches;
- whether offline-issued or exchanged tokens are linked in lineage.

### 5.5. Revoke one token or revoke all?

Choose narrowly when token identity and blast radius are clear. Choose broadly when refresh credentials/clients/accounts are compromised, lineage is untrusted, or the full token set cannot be proven. Record decision, approval, impact, and recovery plan.

## 6. Decision matrix by use case

| Use case | Risk | Suggested pattern | Cache policy | Failure policy |
| --- | --- | --- | --- | --- |
| Public catalog read | Low | Introspection + short positive cache | Finite TTL per SLO | Cache miss + AS down: reject protected request |
| User profile read | Medium | Positive cache + push invalidation | Short TTL, subject/grant events | Never exceed max age |
| Orders read | Medium | Cache + event invalidation | Context-scoped, absolute TTL | Fail closed when cache expires |
| Billing statement | High | Online check or very short cache + events | Tight freshness | AS unavailable: fail closed |
| Payment approval | Very high | Authoritative check + step-up + sender constraint | Bypass positive cache or strong freshness guarantee | Reject without fresh evidence |
| Admin credential change | Very high | Online introspection/fresh policy | No stale positive | Fail closed |
| Batch report export | High | Recheck at start and before key side effects | Job authorization deadline | Cancel/re-authorize on revocation |
| Background worker | Per data | Workload identity or token exchange | Do not retain user tokens long | Check current grant at execution |

Risk labels are illustrative only. Domain authorization, data classification, and side-effect consequences must also be evaluated.

### 6.1. Examples: Orders, Billing, and Reports

- Orders orders:read: may tolerate short caching if push invalidation and max age are measured.
- Billing billing:read: sensitive data, choose tighter freshness and alerted event delivery.
- Billing payments:approve: online/fresh authorization, step-up, idempotency, and sender constraint; do not rely on long positive caching.
- Reports export: authorization checked at job creation and rechecked before writing/exporting data if long-running.

### 6.2. Do not classify solely by HTTP method

GET can return PII or financial records; POST might only create a harmless task. Risk depends on resource, scope, tenant, subject, volume, side effects, and data classification.

## 7. Quantifying revoke lag and cache freshness

Measure the time from **AS committing revocation** until **all access paths in the blast radius deny**.

### 7.1. Latency components

An event-driven path may consist of:

\[
T_{\text{event-path}} =
T_{\text{AS-commit-visible}} +
T_{\text{event-delivery}} +
T_{\text{consumer}} +
T_{\text{cache-eviction}} +
T_{\text{verification}}
\]

If an event is lost or a consumer fails to process, fallback TTL governs. A conservative design bound can be:

\[
T_{\text{enforcement}} \leq
\max(T_{\text{event-path}}, T_{\text{remaining-positive-TTL}} + T_{\text{AS-visibility}})
+ T_{\text{in-flight-boundary}}
\]

This is a decomposition model for design and measurement, not an automatic guarantee. T_in-flight-boundary depends on whether the system rechecks before commit/cancels jobs/closes streams.

### 7.2. Online introspection

When introspecting AS on every request:
- token revocation becomes visible only once AS authoritative state is visible;
- a request that received active true immediately before revocation may proceed;
- replica read lag lengthens the stale window;
- new requests after state visibility must receive inactive per contract.

Define consistency points and in-flight request semantics explicitly.

### 7.3. Positive cache

Without event invalidation, worst-case stale acceptance approximates **remaining positive TTL at revocation time** plus AS visibility/clock/replication margins. Do not use configured TTL as proof if cache hits refresh TTL or L1 hydration resets deadlines.

### 7.4. Push invalidation

Measure:
- AS commit → event publish;
- publish → each consumer receive;
- receive → cache evict/tombstone;
- last positive cache hit;
- first protected endpoint deny;
- max lag by region/RS.

Low p50 event delivery is insufficient; p95/p99/max and DLQ/partition behaviors are needed.

### 7.5. Absolute deadline

Cache entries can hold:
- verified_at;
- cache_until;
- token expiry;
- issuer/caller/audience/policy version;
- state/event version.

Compute deadline:

\[
cacheUntil = \min(tokenExpiry,\ verifiedAt + maxPositiveAge)
\]

Hits must never reset cacheUntil. L1 hydration from L2 must preserve the original absolute deadline.

### 7.6. Clock skew and time sources

- Use monitored clock synchronization.
- Apply policy-approved clock skew allowances.
- Do not rely solely on wall-clock timestamps to resolve event ordering.
- Prefer AS-issued monotonic generations/versions for fencing.
- Log AS commit times and RS observation times with clear clock sources.

## 8. Failure policy: when revocation dependencies fail

| Scenario | Safe behavior | What to measure |
| --- | --- | --- |
| AS healthy, token active | Allow after audience/scope/proof checks | Introspection latency |
| AS healthy, token inactive | Reject | Inactive count |
| AS timeout, cache miss | Fail closed | AS unavailable |
| AS timeout, cache still fresh | Use only if route policy permits | Cache age/risk tier |
| AS timeout, cache expired | Fail closed | Stale attempt |
| Event bus down | TTL fallback or disable positive cache per SLO | Consumer lag/partition |
| Redis down, L1 fresh | Use L1 within max age if policy permits | L1 age |
| Redis down, L1 miss | Online introspection if AS healthy; otherwise fail closed | Fallback rate |
| Regional replica stale | Route to authoritative endpoint or fail closed | Replica lag |
| Tombstone store unavailable | Never ignore known deny states; fail closed if freshness unproven | Deny lookup failure |
| KMS/HMAC key unavailable | Never bypass verifier | Key service error |
| Malformed introspection response | Reject/protocol error | Parse failures |

### 8.1. Do not confuse dependency errors with inactive

- active false: AS returned an inactive verdict.
- HTTP 401/403 from introspection: likely RS caller authentication/authorization error.
- HTTP 429: rate limit.
- HTTP 5xx/timeout/TLS failure: AS dependency/protocol unavailable.
- JSON missing active or wrong type: malformed response.

Never cache dependency errors as token verdicts. Never convert 503 into active false in audits because doing so hides operational failures.

### 8.2. Fail-closed does not mean every endpoint must go down

Fail-closed applies to protected operations requiring token evidence. Health/readiness endpoints, public static assets, or non-sensitive fallbacks can have separate policies. Separate protected routes from public routes cleanly; never broaden permit-all to “fix” an AS outage.

### 8.3. Circuit breakers and retry budgets

- Timeouts must be smaller than the remaining request deadline.
- Retries are bounded, with jitter and retry budgets.
- Never retry revoke/introspection continuously while AS is overloaded.
- Circuit breakers protect AS without granting principals.
- Half-open probes must not use real raw tokens or log credentials.
- Rate-limit callers by client/service identity.

## 9. Push invalidation: event contract and propagation

Push invalidation lets the RS learn about revocations earlier than TTL. This is an **internal mechanism**, not an endpoint or event schema standardized by RFC 7009/7662.

### 9.1. Sample event

```json
{
  "event_type": "oauth.revocation.committed",
  "event_id": "evt-2030-00042",
  "issuer_alias": "auth-primary",
  "scope_type": "token",
  "resource_group": "orders-api",
  "reference_id": "as-internal-record-9182",
  "state_version": 184,
  "committed_at": "2030-01-01T00:00:00Z"
}
```

Never put raw access tokens, refresh tokens, client secrets, or token strings into events. reference_id must be an internal identifier with suitable ACLs/retention; if events need token-specific cache lookup, use a contracted keyed reference protected as sensitive metadata.

### 9.2. Event authentication

- Publisher is an authenticated AS/control-plane workload identity.
- Use mTLS, signed events, or authenticated broker channels per platform.
- Consumers verify issuer namespace, event type, schema version, and resource scope.
- Reject invalid events; never allow clients to send public invalidation headers.
- Audit publisher/consumer identities and event outcomes.
- Never log full events if references can link users/tokens.

### 9.3. Idempotency and ordering

Events can be duplicated or arrive out of order. Consumers should:
- deduplicate by event ID;
- keep monotonic state_version/revocation generation;
- apply revocations idempotently;
- prevent old events from overwriting newer state;
- persist consumer offsets/checkpoints;
- replay events after restarts;
- alert on dead-letter queues/consumer lag.

### 9.4. Tombstone precedence

A tombstone is a deny marker taking precedence over positive cache. When RS receives a revoke event:
1. write tombstone/version;
2. invalidate L1/L2 positive entries;
3. reject requests whose reference matches the tombstone;
4. retain the tombstone long enough to exceed max positive TTL, replication lag, and replay windows;
5. retire the tombstone only after state converges and policy permits.

If tombstones expire early, old cache snapshots can restore active true. Tombstones must survive restarts/restores or be rebuilt from authoritative revocation state.

### 9.5. Stale-fill race

Dangerous scenario:
1. Request A misses cache and calls introspection.
2. AS returns active true prior to revocation commit.
3. AS commits revocation and event reaches RS.
4. RS writes tombstone/evicts positive cache.
5. Request A completes late and writes active true back.

Version/fencing is needed on cache writes:
- cache fill records the version observed from AS;
- tombstones hold a newer generation;
- compare-and-set permits writes only if the version is unrevoked;
- or reject any fill started prior to the invalidation watermark;
- L1/L2 preserve absolute deadlines and monotonic state.

Do not rely solely on cache delete operations; deletes do not stop an in-flight request from writing the entry back.

### 9.6. Event delivery failure

When the event bus partitions or consumer lag breaches SLO:
- mark region/service revocation_degraded;
- alert on-call;
- use TTL fallback if the bound remains within SLO;
- on high-risk routes, bypass positive cache/use online introspection;
- fail closed if fresh evidence is missing;
- reconcile consumers from snapshots/authoritative state;
- probe every RS/region before returning to normal mode.

## 10. Denylist, tombstone, and cache key

Denylists are one way to apply emergency denies at the RS. They do not replace authoritative AS revocation; they are an extra enforcement layer.

### 10.1. Cache keys require context

One token can be introspected with different caller/resource contexts. Keys should namespace by:
- issuer/AS;
- RS caller identity;
- audience/resource;
- token profile or policy version;
- keyed token reference.

Never use raw tokens as Redis keys. Never use a single token-to-principal cache entry across all resources.

### 10.2. HMAC reference

RS can derive HMAC references using a dedicated key:
- HMAC(K_rs_cache, token) as the lookup key;
- never reuse AS verifier keys;
- keys reside in a secret manager;
- versioned with a rotation plan;
- never log digests or put them in metric labels.

When rotating HMAC keys, old/new cache namespaces must drain controllably. New references cannot be computed from old digests; incoming tokens are only present on current requests or when clients resend them.

### 10.3. Bloom filter

Bloom filters can lower lookup costs for large denylists, yet have false positives: valid tokens could be rejected. They have no false negatives if built/read properly without sync bugs, yet stale snapshots, lost updates, or implementation bugs can still miss revocations. Use only as an optimization; final decisions need exact state or appropriate fail-closed behavior.

### 10.4. Tombstone retention

Retention must exceed:
- maximum positive cache TTL;
- L1/L2 propagation bound;
- replica lag bound;
- event replay/restore window;
- clock skew allowance;
- token lifetime if caches could be restored from snapshots.

If you cannot prove all positive entries have expired, retain deny markers or rebuild from authoritative state. Never expire tombstones merely to save memory without policy.

### 10.5. Negative cache

Caching active false can reduce introspection load for junk tokens, yet must be bounded:
- short TTL;
- issuer/caller/audience namespace;
- rate limits against cache pollution;
- never cache AS 503/timeout/401 caller errors as inactive;
- do not allow attackers to create unbounded cardinality via random token spray.

Positive caches and negative caches have different risks; policies must not be conflated.

## 11. Opaque tokens and JWTs: revocation tradeoffs

| Aspect | Opaque access token | JWT access token local validation |
| --- | --- | --- |
| Token state | AS holds state/reference | Claims reside in token |
| RS validation | Typically introspection | Typically verifies signature/claims |
| Centralized revocation | Visible via introspection after propagation | Difficult if RS only verifies offline |
| Runtime dependency | AS/network on online introspection | Can validate offline with keys |
| Cache | Caches introspection metadata | Caches JWKS/keys/decisions per policy |
| Emergency deny | AS state + invalidation/tombstones | Denylist/version/short TTL or online checks |
| Privacy | Claims not directly exposed in token | Claims readable if JWT is only signed, not encrypted |
| Operational tradeoff | Central state and AS capacity | Revocation state must be added if immediate deny needed |

### 11.1. Opaque does not mean instant revocation

Opaque tokens enable centralized state control by the AS. Yet if the RS caches active true, reads stale replicas, or misses events, tokens can still be accepted during the stale window. Revocation freshness results from AS consistency + RS validation + cache/event design.

### 11.2. JWTs can be revoked, but require state or expiry

JWTs do not invalidate themselves merely because the issuer wants to revoke. If the RS checks only signatures and exp, issued JWTs stay valid until expiry. Additions include:
- denylist by jti/token reference;
- user/session token versions;
- online introspection;
- key/issuer epoch invalidation;
- short TTL + refresh-token control.

Each addition introduces state, dependencies, or blast radius. Avoid claiming JWTs “cannot be revoked”; more accurately, **offline signature validation alone does not know fresh revocation state**.

### 11.3. Opaque or JWT: choose by requirements

Choose opaque when centralized state, token metadata privacy, and revocation visibility via introspection are needed; accept AS dependency/caching design. Choose JWT when local validation, fewer network dependencies, and self-contained claims are needed; if fast revocation is needed, design deny/version mechanisms and accept state lookups or TTL windows.

### 11.4. Do not use token format to replace authorization design

Whether opaque or JWT, the RS must still verify:
- issuer;
- audience/resource;
- expiry/not-before;
- scope/authority;
- client/subject status per contract;
- tenant/resource-level authorization;
- sender constraint (mTLS/DPoP) if any;
- anti-replay and business policy.

## 12. Resource Server and Spring Security integration

Spring Security supports opaque token resource servers via introspection. Revocation behavior depends on how the introspector, cache wrapper, and failure handling are configured.

### 12.1. Introspection configuration

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: ${RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
```

RS caller credentials must live in a secret manager/config injection, never hardcoded in repos. Ensure actuator/env, startup logs, and config dumps do not expose them.

### 12.2. Illustrative filter chain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/health/**").permitAll()
            .requestMatchers("/admin/**").hasAuthority("SCOPE_admin")
            .requestMatchers("/billing/**").hasAuthority("SCOPE_billing:read")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth -> oauth
            .opaqueToken(Customizer.withDefaults())
        )
        .build();
}
```

This is a DSL illustration; authorities/scope mappings and public endpoints must match your Spring Security version and application policy. permitAll is solely for defined public endpoints; never use it to work around an AS outage.

### 12.3. Cache wrapper

If wrapping OpaqueTokenIntrospector with a cache:
- cache only valid, schema-compliant, active true responses;
- cacheUntil is min(exp, verifiedAt + maxPositiveAge);
- namespace keys by issuer/caller/audience/policy;
- revoke events write tombstones before evicting positives;
- cache misses call the delegate;
- timeouts/503/401 caller errors never turn into inactive tokens;
- cache hits still enforce audience/scope/sender-proof checks;
- high-risk routes may bypass caching.

Pseudocode:

```text
introspect(token, requestContext):
    key = hmacCacheKey(token, requestContext)
    if tombstoneStore.contains(key):
        reject("revoked")

    entry = positiveCache.get(key)
    if entry != null and now < entry.cacheUntil:
        return validateResourcePolicy(entry.metadata, requestContext)

    result = trustedAsIntrospector.introspect(token)
    requireValidSchema(result)
    if result.active is false:
        reject("inactive")
    if result.active is not true:
        reject("protocol_error")

    metadata = validateIssuerAudienceExpiryScope(result, requestContext)
    cacheUntil = min(metadata.exp, now + maxPositiveAge)
    positiveCache.putIfNoNewerTombstone(key, metadata, cacheUntil)
    return metadata
```

This is pseudocode, not a compilable class. putIfNoNewerTombstone needs versioning/fencing to prevent stale-fill races.

### 12.4. SecurityContext and principal

Never put raw tokens into principals, attributes, MDC, sessions, or toString(). Never log Authorization headers or introspection request bodies. On introspector errors, create no default authenticated principal; return dependency/protocol errors per policy.

### 12.5. Audience and scope

active true is insufficient. RS must check the audience intended for its resource and the scopes/authorities required by the route. Never trust scopes just because the token string has a prefix or a cache key matches. On scope changes/revocations, AS state and metadata caches need appropriate freshness/invalidation.

### 12.6. DPoP/mTLS-bound tokens

If introspection returns cnf, the RS must verify proof/certificate binding on **every request** per protocol. Never cache a previous request's proof result and apply it to another request. Revoked token status and sender proof are two independent decisions.

## 13. Token lifecycle and revocation consistency

Revocation design must model tokens, refresh-token families, and authorization grants as related stateful objects.

### 13.1. Access token state

A simple state model:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: issue
    ACTIVE --> REVOKED: revoke / grant disabled
    ACTIVE --> EXPIRED: exp reached
    REVOKED --> [*]
    EXPIRED --> [*]
```

There is no transition from REVOKED back to ACTIVE. If re-granting access is needed, AS issues a new token after authorization/re-authentication. Never “unrevoke” an old raw token by editing cache state.

### 13.2. Refresh-token rotation and family

```mermaid
flowchart LR
    R1["Refresh token R1"] -->|"rotate"| R2["Refresh token R2"]
    R2 -->|"rotate"| R3["Refresh token R3"]
    R1 -. "reuse detected" .-> F["Revoke family"]
    R2 --> F
    R3 --> F
    F --> A["Invalidate access tokens linked to family per AS policy"]
```

Refresh family revocation requires atomicity/consistency to avoid concurrent refreshes minting new tokens after the family was revoked. AS must verify family status inside the refresh transaction and guard against races between disablement/revocation and token issuance.

### 13.3. Transactional outbox

A common bug is AS committing a revoked token in the database while failing to publish the event; or publishing the event before DB commit and then rolling back the transaction. A transactional outbox ties state changes and event records inside the same database transaction:
1. Update token/grant state.
2. Insert outbox event in the same transaction.
3. Commit.
4. Publisher reads outbox and dispatches events with retries.
5. Idempotent consumers apply tombstones/invalidation.
6. Monitor outbox age, publish lag, and consumer lag.

Outboxes do not automatically guarantee end-to-end exactly-once delivery. Use at-least-once + idempotent consumers/versioning.

### 13.4. Revocation and token issuance races

If a client/grant is disabled concurrently with issuance:
- serialize/lock on grant/client state or use version checks;
- token issuance transactions must check the latest status;
- token records attach grant/client versions;
- revoke events carry higher generations than cache fills;
- never return new tokens if the transaction fails to commit or authorization state was revoked.

### 13.5. State retention

AS may need to retain revoked records/tombstones long enough to:
- return inactive on introspection;
- prevent token ID reuse/collisions;
- audit;
- propagate/replay;
- trace refresh family lineage;
- reconcile backups/restores.

Do not delete revoked records immediately after cache invalidation if deletion prevents AS from distinguishing unknown from revoked tokens in audits or breaks lineage lookups.

## 14. Multi-Resource Server and multi-region

A token can be used across multiple RSs or regions. Revocation must be defined per resource audience and topology.

### 14.1. Mandatory inventory

| Resource Server | Audience | Caller identity | Region |
| --- | --- | --- | --- |
| Orders | orders-api | orders-rs | ap-southeast-1, eu-west-1 |
| Billing | billing-api | billing-rs | ap-southeast-1, eu-west-1 |
| Reports | reports-api | reports-rs | ap-southeast-1, us-east-1 |

Probing with the Orders caller does not prove the Billing caller received the status. One region denying does not prove other regions deny.

### 14.2. Cache namespace by resource

The same token string can have different metadata visibility by RS caller. Cache keys require issuer + caller + audience + token reference + policy version. Never share caches between Billing and Orders without explicit authorization context.

### 14.3. Regional replication

Measure:
- AS primary commit timestamp/version;
- replica visibility lag;
- introspection results per region;
- event publish/consumer offsets;
- local L1/L2 deadlines;
- tombstone versions;
- failover target freshness.

In emergencies, do not route to stale replicas just to cut latency. Without fresh authoritative state, high-risk routes must fail closed.

### 14.4. Region partition

If a region loses the event bus:
- mark region degraded;
- retain known tombstone state;
- use TTL fallback only within SLO limits;
- perform online introspection over trusted routes if available;
- fail closed once evidence is too stale;
- replay events/snapshots when connectivity recovers;
- probe all pods before clearing the degraded flag.

### 14.5. Disaster recovery and restore

Backup/restore can reintroduce old positive caches. After a restore:
- rebuild deny state/tombstones from authoritative AS state or event snapshots;
- do not open protected traffic prior to reconciliation;
- ensure event offsets do not regress;
- test restore scenarios periodically;
- never treat Redis snapshots as the source of truth for active tokens.

## 15. Performance and capacity planning

Revocation strategy directly affects AS QPS, latency, and cost.

### 15.1. Introspection QPS

If:
- `Q` is protected request QPS;
- `h` is positive cache hit ratio;
- `r` is revalidation/refresh overhead per second;

then approximately:

\[
Q_{\text{introspection}} = Q(1-h) + r
\]

Online introspection on every request has `h = 0`, so AS QPS approximates protected request QPS. Cache hit ratios must never be optimized by letting stale evidence outlive the SLO.

### 15.2. Concurrent introspection

By Little's Law:

\[
N_{\text{in-flight}} \approx Q_{\text{introspection}} \times L
\]

Where L is average latency in seconds. If AS latency rises, in-flight request counts grow and connection pool/thread pressure can amplify. Use bounded connection pools, request timeouts, and bulkheads.

### 15.3. Cache hits are not free

Caching requires memory, serialization, network round-trips (if L2), key computation, invalidation, and tombstone storage. Measure:
- hit/miss by risk tier;
- cache age;
- entry counts/evictions;
- invalidation lag;
- stale positives rejected;
- AS QPS/latency;
- Redis p95/p99;
- memory and replication lag.

### 15.4. Retry amplification

If AS is overloaded, all RSs retrying simultaneously can cause a retry storm. Use exponential backoff + jitter, retry budgets, circuit breakers, concurrency limits, and staggered revalidation. Never retry indefinitely or turn dependency errors into active.

### 15.5. Token spray and negative caching

Attackers can send random tokens to trigger cache misses and overload AS. Use:
- per-client/per-IP/workload rate limits;
- max token input sizes;
- bounded negative cache TTL/cardinality;
- concurrency caps;
- low-cardinality abuse metrics;
- no raw token logging.

### 15.6. Do not optimize QPS with stale authorization

If AS QPS exceeds capacity, scale AS/DB, batch internal event processing, improve pooling, partition caches, or adjust SLOs with approval. Never silently lengthen TTLs on high-risk routes to make dashboards green.

## 16. Rolling out the revocation strategy

Deploy step-by-step to measure behavior before enabling full enforcement.

### 16.1. Phase 1 — Inventory and baseline

- Inventory AS, RS, audiences, regions, clients, and token families.
- Measure current introspection QPS/latency/errors/cache hits.
- Identify token lifetimes, refresh rotation, and current revoke behavior.
- Choose risk tiers and SLOs.
- Write ADR, owners, rollback, and incident runbooks.

### 16.2. Phase 2 — AS contract

- Define RFC 7009 endpoint/client auth.
- Define RFC 7662 caller permissions and response projections.
- Define access/refresh/grant/family/client revoke semantics.
- Define state consistency and replica behavior.
- Add audit/outbox/revocation versions.
- Test token issuance/revoke races.

### 16.3. Phase 3 — RS validation

- Configure trusted introspection.
- Verify issuer/audience/expiry/scope.
- Add bounded timeouts/circuit breakers.
- Cache positive metadata if policy permits.
- Add HMAC namespaced keys and tombstones.
- Separate AS unavailable from inactive.
- Keep fail-closed on protected routes when fresh evidence is missing.

### 16.4. Phase 4 — Event distribution

- Publish authenticated revocation events.
- Idempotent and version-aware consumers.
- Enable tombstone-before-evict.
- Monitor event lag/DLQ/region coverage.
- Test stale-fill races and restart/replay.
- TTL remains the safety bound if events are lost.

### 16.5. Phase 5 — Canary and progressive rollout

1. Run synthetic tokens on staging.
2. Canary one RS/region with safe logging.
3. Revoke test tokens and measure commit-to-deny.
4. Compare active state between primary/replicas.
5. Check cache hit/miss and AS capacity.
6. Expand gradually by audience/region.
7. Halt rollout if stale positives breach SLO or AS error budgets.
8. Enable high-risk enforcement only after test evidence passes.

### 16.6. Rollback

Rollback must preserve revocation safety:
- never revert to accept-all/default principals;
- never restore old positive cache snapshots;
- never disable tombstones without reconciliation;
- can bypass caches and introspect online if AS capacity allows;
- if AS is unavailable, fail closed on protected routes;
- keep event consumers running if they serve as deny sources;
- document degraded modes and owners.

## 17. Observability and auditing for revocation

Metrics must measure outcomes and lag without putting tokens into telemetry.

| Metric | Safe labels | Purpose |
| --- | --- | --- |
| oauth_revocation_requests_total | AS alias, result, scope type | Revoke attempts |
| oauth_revocation_confirmed_total | AS alias, scope type | Confirmed AS transitions |
| oauth_introspection_requests_total | RS alias, result | AS request volume |
| oauth_introspection_latency_seconds | RS alias, region | Latency distribution |
| oauth_introspection_unavailable_total | RS alias, reason enum | Dependency failures |
| oauth_positive_cache_hit_total | RS alias, risk tier | Cache efficiency |
| oauth_positive_cache_age_seconds | RS alias, region | Freshness |
| oauth_revocation_event_lag_seconds | region, consumer | Event propagation |
| oauth_revocation_tombstones | RS alias, cache tier | Active deny markers |
| oauth_stale_positive_rejected_total | RS alias, region | Fencing behavior |
| oauth_revoke_enforcement_lag_seconds | RS alias, region, risk tier | Commit-to-deny SLO |
| oauth_revocation_probe_failures_total | RS alias, region, reason | Verification |

Never use raw tokens, token hashes/HMACs, subjects, emails, jti, or client-supplied labels. Use issuer/RS aliases and bounded enums.

### 17.1. Required alerts

- Revocation event consumer lag exceeds SLO.
- Region fails to ack events.
- Token reports active true after revocation was confirmed.
- Tombstones lost or positive cache resurrected.
- Rising AS 401/403 caller errors.
- Rising AS 429/5xx/timeouts.
- Circuit breaker open on high-risk routes.
- Revoke enforcement p99/max exceeds SLO.
- Refresh-token reuse detected.
- Probe failure in an RS/region.

### 17.2. Audit events

Audits should record:
- actor/role/approval;
- incident/request reference;
- issuer alias;
- revoke scope (token/family/grant/client/subject);
- AS state transition reference/version;
- commit timestamp;
- propagation/verification status;
- exceptions/compensating controls.

Never record raw tokens, refresh tokens, client secrets, DPoP proofs, or full introspection bodies. Internal record IDs must also be protected and retained per policy.

## 18. Anti-patterns in designing revocation

| Anti-pattern | Consequence | Remedy |
| --- | --- | --- |
| Assuming expiry equals revocation | Token remains usable before exp | AS state/introspection or TTL SLO |
| Calling RFC 7009 and closing incident | RS caches still accept | Verify AS and all RSs/regions |
| Assuming HTTP 200 means all RSs deny | False containment | Verify audits/state transitions |
| Positive cache without TTL | Stale tokens live forever | Absolute max age |
| Sliding TTL on every hit | Stale window stretches | Immutable cacheUntil |
| Caching 503 as inactive | Masks AS outages | Error taxonomy |
| AS outage fallback principal | Fail-open | Fail closed |
| Introspection without timeouts | Thread pools hang | Deadlines/bulkheads |
| Infinite retries | Retry storms | Budgets + jitter |
| Unauthenticated events | Poisoned deny state | mTLS/signatures/ACLs |
| Non-idempotent duplicate events | Corrupted state | Event IDs/idempotency |
| Unversioned out-of-order events | Active overwrites revoked | Fencing/versioning |
| Deleting caches without tombstones | Stale-fill resurrection | Tombstone precedence |
| Tombstones expiring early | Cache restores resurrect | Retention matching stale bound |
| Not checking replicas | Stale regions | Regional probes |
| Token-only cache keys | Cross-RS leaks | issuer/caller/audience namespaces |
| Shared Billing/Orders cache | Resource confusion | Context-scoped caches |
| Forgetting refresh families | Attackers mint new tokens | Revoke lineage/grants |
| Rotating client secrets assuming old tokens become inactive | Old tokens stay active | Revoke separately |
| Disabling client only blocks issuance | Already-issued tokens stay active | AS introspection checks |
| Revoking grant yet forgetting jobs | Side effects continue | Recheck/cancel |
| Forgetting WebSockets/SSE | Sessions survive revocation | Disconnect/revalidate |
| Bloom filter as sole authority | False positives/replication risks | Exact state/fail-safe |
| Logging tokens/HMAC digests | Credential/correlation exposure | Safe request IDs |
| Bypassing audience because active true | Token used on wrong resource | Audience validation |
| Caching DPoP proofs | Replays | Per-request proofs |
| Enabling permitAll during AS outages | Protected routes made public | Public allowlist |
| Restoring old Redis snapshots | Positive caches resurrected | Reconcile tombstones |
| Deleting revoked records early | Lost audits/lineage | Retention policies |
| Raising TTL to cut QPS | Revoke lag breaches SLO | Scale/optimize/ADR |

### 18.1. Review questions before approval

- What is the exact revoke SLO and from where is it measured?
- Where does authoritative state live? What is replica visibility?
- How long is positive caching at most? Are TTLs absolute?
- How are lost/duplicate/out-of-order events handled?
- Is the revoke scope token, refresh, family, grant, subject, or client?
- Which requests will AS outages reject?
- Are all RS callers/audiences/regions inventoried and probed?
- Do in-flight jobs/streams revalidate/cancel?
- Do metrics avoid raw tokens/fingerprints?
- Are restore, partition, and stale-fill race tests present?

## 19. Test strategy for revocation design

Tests must prove AS semantics, RS behavior, propagation across caches/events, and business side effects.

### 19.1. Unit tests

- Token state ACTIVE → REVOKED/EXPIRED; disallow REVOKED returning to ACTIVE.
- Revoke scope mappings for token/family/grant/client.
- Cache absolute deadlines and expiry bounds.
- Tombstone precedence.
- Event versioning/dedupe/idempotency.
- HMAC cache key namespaces.
- Error mapping: inactive vs. unavailable.
- Audience/scope policies.
- Per-request proof validation.

### 19.2. AS contract integration

- RFC 7009 access/refresh token revocation.
- HTTP 200 semantics for unknown/already-revoked tokens.
- RFC 7662 active true before, active false after revocation visibility.
- Caller authentication/authorization.
- Grant/family/client/account disablement behavior.
- Refresh reuse and concurrent refreshes.
- Outbox event publishing after transaction commit.

### 19.3. RS integration

- Spring Security opaque token filter chain.
- active false → no authenticated principal.
- active true yet wrong audience → reject.
- active true yet missing scope → authorization deny.
- AS timeout → dependency error/fail closed.
- Cache hits still enforce resource/sender policies.
- Revoke events invalidate L1/L2.
- Stale-fill responses do not overwrite tombstones.
- SecurityContext contains no raw tokens.

### 19.4. Distributed/chaos tests

- Event bus partitions; consumer restarts/duplicates/out-of-order.
- Redis outages/restarts/snapshot restores.
- AS primary/replica lag and multi-region failovers.
- KMS unavailable.
- High-QPS introspection and retry storms.
- Concurrent revocation/refresh/issuance.
- Long-running jobs/WebSockets.
- Clock skew and deadline boundaries.

### 19.5. Operational drill

1. Issue synthetic token.
2. Confirm token is active at Orders/Billing.
3. Warm caches across all pods.
4. Revoke token/grant.
5. Publish invalidation.
6. Measure commit-to-deny per RS/region.
7. Inject event delays/AS outages.
8. Verify fail-closed.
9. Verify no business side effects.
10. Store evidence containing no tokens.

### 19.6. Test evidence

Every test record includes test ID, build/version, AS/RS caller, region, fixture class, expected/actual, timestamps, and result. Never store raw tokens in JUnit failures, test reports, MockWebServer journals, or CI artifacts.

## 20. Matrix of 80 test scenarios for designing revocation

These are **test requirements**, not claims that 80 automated tests have already run. Each row needs an owner, test layer, synthetic fixture, and execution evidence.

| # | Scenario | Mandatory assertion |
| --- | --- | --- |
| 1 | Access token active before revocation | Introspection active true |
| 2 | RFC 7009 access token revocation | AS processes per contract |
| 3 | Revoke unknown token | Does not leak token existence |
| 4 | Revoke already-inactive token | Idempotent observable behavior |
| 5 | Missing token parameter | Request rejected |
| 6 | Missing token_type_hint | AS lookup per contract |
| 7 | Wrong token_type_hint | Hint does not bypass validation |
| 8 | Unauthenticated revoke caller | Request not executed |
| 9 | Unauthorized revoke caller | Permission denied |
| 10 | HTTP 200 revoke response | Does not conclude all-RS deny |
| 11 | Introspection after revocation | active false after visibility bound |
| 12 | active false due to expiration | Not mistaken for revoke transition in audit |
| 13 | AS 503 after revocation | Recorded as unavailable, not inactive |
| 14 | AS 401 caller error | Caller credential issue classified |
| 15 | Missing active field | Protocol error/fail closed |
| 16 | Wrong type for active field | Reject malformed response |
| 17 | Revoke refresh token | Refresh token cannot refresh |
| 18 | Refresh revocation affects related access tokens | RFC SHOULD behavior verified |
| 19 | Access revocation affects related refresh tokens | RFC MAY behavior per AS policy |
| 20 | Revoke refresh family | No member can refresh |
| 21 | Refresh token reuse | Family revoked per policy |
| 22 | Concurrent refresh/revoke | No token minted after family revocation |
| 23 | Grant revocation | Related tokens inactive per contract |
| 24 | User session disablement | Grants/sessions handled |
| 25 | OAuth client disablement | New token issuance blocked |
| 26 | Old access token after client disablement | Introspection per AS contract |
| 27 | Client secret rotation | Issued tokens evaluated separately |
| 28 | Subject offboarding | Correct token/grant scope |
| 29 | Single-token revocation | Does not revoke unrelated tokens |
| 30 | Broad family revocation | Blast radius and recovery confirmed |
| 31 | Online introspection per request | AS QPS approximates protected QPS |
| 32 | Positive cache hit | Does not call AS while fresh |
| 33 | Positive TTL expires | Cache miss/re-introspect |
| 34 | Sliding TTL attempt | Absolute deadline does not reset |
| 35 | Token expires earlier than cache TTL | Cache deadline capped by exp |
| 36 | Cache miss + AS timeout | Fail closed |
| 37 | Fresh cache + AS timeout low-risk | Used only if policy permits |
| 38 | Expired cache + AS timeout | Reject |
| 39 | AS 429 | Bounded retry/backoff |
| 40 | Circuit breaker open | Grants no default principal |
| 41 | Push event published | Authenticated event |
| 42 | Invalid event signature/identity | Consumer rejects |
| 43 | Duplicate event | Idempotent apply |
| 44 | Out-of-order event | Version does not roll back state |
| 45 | Event consumer restart | Replay/checkpoint recovers |
| 46 | Event DLQ | Alert and reconcile |
| 47 | Event bus partition | TTL fallback/emergency mode |
| 48 | Tombstone before cache eviction | Deny precedence |
| 49 | Tombstone expires early | Stale resurrection test |
| 50 | Stale-fill race | Old positive response does not overwrite tombstone |
| 51 | L1 cache invalidation | Handled by all pods |
| 52 | L2 Redis invalidation | Correct namespace |
| 53 | Token-only cache key | Test must fail |
| 54 | Orders/Billing same token context | Proper cache isolation |
| 55 | Bloom filter false positive | Legitimate denial behavior defined |
| 56 | Bloom filter stale snapshot | Exact authority/fallback does not miss revocations |
| 57 | AS replica lag | Lag measured/bounded |
| 58 | Multi-region event delay | Region degraded/denied per SLO |
| 59 | Regional failover | Does not use stale replicas |
| 60 | Redis snapshot restore | Tombstones reconciled before traffic |
| 61 | Audience mismatch with active true | RS rejects |
| 62 | Missing scope with active true | Authorization deny |
| 63 | Wrong issuer | RS rejects |
| 64 | Expired token cache entry | Reject |
| 65 | Wrong DPoP proof | Reject even if token active |
| 66 | mTLS certificate mismatch | Reject even if token active |
| 67 | Proof replay across requests | Cached proofs never reused |
| 68 | Spring Security active false | No principal/401 per contract |
| 69 | Spring Security AS unavailable | Fail closed/dependency error |
| 70 | SecurityContext serialization | Stores no raw tokens |
| 71 | Background job after revocation | Cancel/re-authorize |
| 72 | Queue message replay | Current authorization checked |
| 73 | WebSocket/SSE revocation | Session disconnected/revalidated |
| 74 | In-flight transaction | Commit boundary checked |
| 75 | Payment/admin route | Fresh decision/step-up policy |
| 76 | Revoke enforcement SLO | Commit-to-deny stays within bound |
| 77 | High-QPS cache misses | AS capacity/error budget met |
| 78 | Retry storm | Retry budget/concurrency cap holds |
| 79 | Metrics/logs | No raw tokens/fingerprints |
| 80 | Full incident drill | All RSs/regions deny, no side effects |

### 20.1. Priority

**P0:** RFC revoke/introspection semantics, refresh-family containment, cache deadlines, stale-fill races, fail-closed, audience/scope, all-RS/region deny, no side effects.

**P1:** event replay/out-of-order, DR restores, jobs/streams, DPoP/mTLS, AS replica failovers, high-QPS/retry tests.

**P2:** scale extremes, extended outages, token spray, multi-hour incident drills. For payment/admin, risk owners may promote P1/P2 tests to P0.
## 21. Gherkin: selecting and enforcing revocation

```gherkin
Feature: Revocation policy for opaque access tokens

  Scenario: Revoke token qua AS và introspection
    Given AS đã cấp synthetic opaque token T cho orders-api
    And Orders introspection trả active true
    When client được phép gửi RFC 7009 revoke cho T
    And AS commit trạng thái revoked
    Then introspection caller của Orders trả active false
    And protected Orders request bị từ chối
    And không có business side effect

  Scenario: Positive cache có TTL hữu hạn
    Given RS cache active true cho token T
    And cacheUntil đã được thiết lập
    When token T không có invalidation event
    And cacheUntil đến hạn
    Then RS không dùng positive result cũ
    And RS introspect lại hoặc fail closed nếu AS unavailable

  Scenario: Push invalidation đến trước cache expiry
    Given RS có positive cache entry cho token T
    When AS phát authenticated revoke event với version mới
    Then consumer ghi tombstone trước khi evict positive cache
    And mọi request tiếp theo bị reject

  Scenario: Event duplicate và out-of-order
    Given consumer đã áp dụng revoke version 12
    When event duplicate version 12 và event cũ version 11 tới
    Then consumer xử lý idempotently
    And state không quay lại active

  Scenario: Stale-fill race
    Given request A bắt đầu introspection trước revoke
    And AS trả active true cũ
    When revoke event version mới được áp dụng
    And request A cố ghi cache sau đó
    Then fencing/tombstone chặn positive write
    And request B bị reject

  Scenario: AS unavailable khi cache miss
    Given RS không có fresh positive evidence
    And AS introspection timeout
    When client gọi protected endpoint
    Then RS fail closed
    And audit ghi dependency unavailable thay vì inactive

  Scenario: Revoke refresh-token family
    Given refresh-token family F có các access tokens liên quan
    When AS phát hiện refresh-token reuse và revoke F
    Then không thể refresh từ member nào của F
    And access tokens liên quan bị xử lý theo AS policy
    And mọi RS cache nhận deny state

  Scenario: Audience mismatch dù token active
    Given AS introspection trả active true cho billing-api
    When client dùng token tại orders-api
    Then Orders reject vì audience không phù hợp

  Scenario: Sender constraint không được cache
    Given token T active và có cnf binding
    And request A có proof hợp lệ
    When request B dùng proof sai hoặc thiếu
    Then request B bị reject
    And kết quả proof của request A không được tái sử dụng

  Scenario: Multi-region propagation lag
    Given AS đã commit revoke version V
    And region eu-west chưa nhận invalidation
    When propagation lag vượt SLO
    Then region được đánh dấu degraded
    And high-risk route fail closed hoặc introspect authoritative state
    And incident chưa được đánh dấu contained

  Scenario: Revoke và refresh race
    Given grant G đang được revoke
    And client đồng thời gửi refresh request
    When AS xử lý cả hai transaction
    Then không token mới nào được phát sau revoke commit
    And lineage/family state nhất quán

  Scenario: Rollback cache snapshot
    Given token T đã revoked và tombstone tồn tại
    When Redis snapshot cũ có positive entry được restore
    Then tombstone/version được reconcile trước protected traffic
    And token T không được active trở lại

  Scenario: High-risk payout
    Given token T active và có scope payments:approve
    When caller yêu cầu payout approval
    Then route áp dụng fresh decision/step-up/sender binding policy
    And AS outage không được fallback authenticated principal

  Scenario: Closeout incident
    Given AS trả HTTP 200 cho revoke request
    When incident commander xem trạng thái
    Then incident chưa CONTAINED
    Until mọi RS caller/audience/region và side effects đã được verify deny
```

Gherkin is a **behavioral specification**; step definitions, an AS test instance, RS/cache/event harnesses, synthetic fixtures, and probes are needed to turn it into executable tests.

## 22. Sample Architecture Decision Record (ADR)

Use an ADR to explain why a revocation pattern was chosen, its limits, and its acceptance evidence.

### 22.1. Template

```text
ADR ID:
Title: Revocation strategy for opaque access tokens
Status: Proposed | Accepted | Superseded
Owners: IAM / Security / Platform / Resource owners
Date:

Context:
- Token format and issuer:
- Resource servers and audiences:
- Risk tiers and data classification:
- Current token/refresh lifetimes:
- Current introspection QPS/latency:
- Required revoke enforcement SLO:
- Multi-region/replica topology:

Decision:
- Revoke scope model:
- RFC 7009 endpoint/client permissions:
- RFC 7662 caller/response contract:
- Online introspection or cache:
- Positive max age / absolute cache deadline:
- Push invalidation/event version:
- Tombstone/denylist retention:
- Failure policy when AS/event bus/cache is unavailable:
- High-risk route policy:
- In-flight job/session boundary:

Alternatives considered:
- Online introspection every request:
- Positive cache only:
- Push invalidation + TTL:
- Short-lived token only:
- JWT local validation + deny/version state:

Consequences:
- Latency and AS capacity:
- Maximum stale acceptance:
- Availability impact:
- Operational ownership:
- Blast radius and recovery:

Validation:
- RFC contract tests:
- Cache/event race tests:
- Multi-region probes:
- AS load/chaos tests:
- Revocation drill:
- Rollback plan:

Approval:
- Security owner:
- Product/data owner:
- SRE/platform owner:
```

### 22.2. Illustrative decision example

**Orders read:** max 10-second positive cache + push invalidation. Event bus has durable delivery, tombstone versioning, and regional lag alerts. If events fail, TTL fallback stays within SLO.

**Billing statement:** shorter cache and mandatory event invalidation. When AS is unavailable and fresh evidence is lacking, reject protected requests.

**Payment approval:** online/fresh introspection or authorization decisions with equivalent consistency guarantees, step-up, and sender constraints. Never allow stale positives during AS outages. Revalidation must be checked before committing side effects.

TTL values here are examples only; real ADRs require latency/capacity data and approval.

## 23. Checklist before choosing and releasing a revocation design

### Token lifecycle and scope

- [ ] Expiry, token revocation, refresh revocation, family, grant, subject, and client disablement are distinguished.
- [ ] RFC 7009 SHOULD/MAY behaviors are documented in the AS contract.
- [ ] Which clients may revoke and which tokens is defined.
- [ ] Refresh rotation/reuse detection is designed.
- [ ] Revocation vs. token issuance/refresh races are handled.
- [ ] Revoked state cannot transition back to ACTIVE.

### RS validation and cache

- [ ] RFC 7662 caller identities are authenticated and authorized.
- [ ] RS checks issuer, audience, expiry, scope, and sender constraints.
- [ ] Positive cache has an absolute deadline and max age.
- [ ] Cache keys are namespaced by issuer/caller/audience/policy.
- [ ] Cache miss + AS unavailable fails closed.
- [ ] Dependency errors are never cached as active/inactive.
- [ ] High-risk routes have explicit freshness policies.

### Event/deny propagation

- [ ] Event publishers/consumers are authenticated.
- [ ] Event IDs/versions/idempotency are defined.
- [ ] Tombstones take precedence over positive caches.
- [ ] Stale-fill races are fenced.
- [ ] Consumer lag/DLQs/replay have alerts/runbooks.
- [ ] TTL fallback covers event loss.
- [ ] Tombstone retention is long enough.
- [ ] Multi-region/pod inventories and probes are complete.
- [ ] Restore/replay cannot resurrect positive caches.

### Availability/performance

- [ ] AS QPS/capacity is derived from protected QPS and cache hit ratios.
- [ ] Connection pools, timeouts, bulkheads, circuit breakers, and retry budgets are bounded.
- [ ] AS outage behavior is defined per risk tier.
- [ ] Redis/event bus/KMS/replica failures are tested.
- [ ] Revoke enforcement p95/p99/max falls within SLO.
- [ ] TTLs are not silently raised to cut load.

### Operations/security

- [ ] Audits contain no raw tokens/secrets/fingerprints.
- [ ] Metric labels are low-cardinality.
- [ ] Background jobs/queues/WebSockets/streams have revoke boundaries.
- [ ] Incident runbooks include revoke scopes and all-RS verification.
- [ ] Canaries, progressive rollouts, and rollbacks are rehearsed.
- [ ] ADR has owners, approvals, and evidence.
- [ ] Automated tests distinguish test requirements from executed tests.

## 24. Self-check questions

1. How does revocation differ from expiry?
2. Why do opaque tokens still need a revocation mechanism?
3. What roles do RFC 7009 and RFC 7662 play?
4. Why does HTTP 200 from the revoke endpoint not prove a token existed?
5. Why is active false not a single reason code?
6. How does HTTP 503 differ from active false?
7. When is online introspection appropriate?
8. How does online introspection affect AS QPS?
9. How does positive caching create a stale window?
10. Why must cache TTL be an absolute deadline?
11. How does push invalidation reduce revoke lag?
12. Why is push invalidation an internal contract rather than an RFC event?
13. How must duplicate/out-of-order events be handled?
14. What precedence do tombstones have?
15. When does a stale-fill race occur?
16. How do versioning/fencing prevent stale-fill?
17. How does a denylist differ from a positive cache?
18. What does a Bloom filter false positive mean?
19. Why should a Bloom filter not be the sole authority?
20. Do short-lived tokens replace immediate revocation?
21. When is revoking a single access token sufficient?
22. When must a refresh-token family be revoked?
23. What are the RFC 7009 SHOULD/MAY guidelines for related access/refresh tokens?
24. How does revoking a grant differ from revoking a token?
25. Does disabling a client make already-issued tokens inactive?
26. Why must refresh/revoke races be handled?
27. What bug does a transactional outbox solve?
28. Does an outbox guarantee end-to-end exactly-once delivery?
29. Why must every RS caller/audience/region be inventoried?
30. Which contexts must cache keys namespace by?
31. How does opaque token revocation differ from JWT offline validation?
32. How can a JWT be revoked?
33. Why is active true insufficient to authorize a request?
34. When must positive caching be bypassed?
35. How should AS unavailable with a cache miss be handled?
36. May an open circuit breaker grant a default principal?
37. Do in-flight transactions stop automatically when a token is revoked?
38. Which revoke boundaries do background jobs/streams need?
39. From which timestamp to which timestamp is the revoke enforcement SLO measured?
40. Why is p50 insufficient to confirm propagation?
41. By what formula is introspection QPS estimated?
42. How does Little's Law help estimate concurrency?
43. What risk does retry amplification pose?
44. Why not use raw tokens/HMAC digests as metric labels?
45. What is the purpose of event DLQ/consumer lag alerts?
46. Why can a cache restore bring stale tokens back to active?
47. What must a canary revocation drill measure?
48. When may an incident be marked contained?
49. Which decisions and tradeoffs must an ADR document?
50. Which criteria must pass before releasing a revocation strategy?

## 25. Takeaways

**Designing revocation is choosing the freshness and consistency the system can prove.** Opaque tokens allow the AS to hold centralized state and RSs to query via introspection, yet caches, replicas, event buses, in-flight requests, and multiple regions can create stale windows. A sound strategy pairs the right revoke scope with risk tiers, absolute TTLs, invalidation/tombstones, fail-closed semantics, and verification.

Principles to uphold:

- RFC 7009 requires revocation requests per contract; HTTP 200 does not prove every RS has denied.
- RFC 7662 active is a verdict at a point in time/caller context; dependency failures are not inactive.
- Revoking access, refresh, family, grant, subject, and client carries different blast radii.
- Positive caches need absolute deadlines; event invalidation needs idempotency, versioning, and tombstones.
- Online introspection reduces stale caches yet raises AS dependency/QPS; it does not automatically stop already-accepted requests.
- Short TTLs shrink the exposure window, not instant revocation.
- AS outages/cache misses must fail closed for protected operations.
- Audience, scope, expiry, and DPoP/mTLS proofs remain checked independently.
- Every RS caller/audience/region and long-running workload must be inside verification scope.
- Declare containment only when commit-to-deny and business side effects are verified against SLO.

```text
Choose risk tier
  -> Define revoke scope + enforcement SLO
  -> AS authoritative state + RFC 7009
  -> RS introspection via RFC 7662
  -> Online check OR bounded positive cache
  -> Authenticated push invalidation + tombstone
  -> Absolute TTL + stale-fill fencing
  -> Fail closed when fresh evidence is unavailable
  -> Probe every RS / audience / region
  -> Measure commit-to-deny + audit + review
```

**There is no “instant revoke” without measuring and verifying when every access path stops accepting the token.**

### Standards and reference materials

**OAuth and token revocation:**

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint and access/refresh token behavior.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active status, metadata, and caller authorization.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token, grant, client, and authorization lifecycle.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credential handling.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security recommendations.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession and replay resistance.
- [RFC 6819 — OAuth 2.0 Threat Model and Security Considerations](https://www.rfc-editor.org/rfc/rfc6819): threat model, read alongside RFC 9700.

**Framework and operations:**

- [Spring Security — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection integration.
- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): principal and SecurityContext.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth implementation security.
- [OWASP API Security Top 10](https://owasp.org/www-project-api-security/): API authorization risks.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret rotation and storage.
- [Google SRE Book — Managing Incidents](https://sre.google/sre-book/managing-incidents/): incident command and response.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): telemetry attributes and cardinality.

*Endpoints, issuers, clients, audiences, TTLs, events, tokens, and metrics in this lesson are synthetic examples. Verify revoke/family/consent semantics against your AS implementation and internal contracts. This STEP 4 lesson is design study material; it does not claim implementation, test execution, or completion of specialist Content QA at STEP 6.*
