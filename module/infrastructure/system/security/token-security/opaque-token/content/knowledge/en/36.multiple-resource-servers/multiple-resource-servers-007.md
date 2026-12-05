# Caching Across Resource Servers

**Chapter:** Multiple Resource Servers  
**Lesson:** Caching Across Resource Servers  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
**Language:** English

In OAuth 2.0, an **opaque access token** is typically an unguessable string that a Resource Server (RS) cannot decode on its own to learn the subject, scope, audience, expiry, or revocation status. The RS verifies it via **OAuth 2.0 Token Introspection (RFC 7662)** at the Authorization Server (AS). When a system has multiple RS instances, multiple services, or multiple deployment regions, the question arises: **should a shared cache be used for introspection results?**

The issue is not simply “putting Redis between pods.” Two deployment types have very different levels of safety:

- **Multiple replicas of the same Resource Server**: for example, five pods of the Orders API sharing the same issuer, introspection caller, audience, token profile, and validation policy. A shared cache *can be appropriate* if the key, TTL, and data protection are properly designed.
- **Different Resource Servers**: for example, Orders, Billing, and Reports querying the same AS. Even if the token string is identical, **the AS may expose different metadata to each introspection caller**; audience, scope, sender binding, permissions on individual resources, and policy versions also differ. A global “token → active + principal” cache is **usually unsafe**.

The goal of this lesson is to design how to **share bounded active-token evidence** across RS instances when appropriate, while preserving issuer, audience, caller authorization, scope, revocation, caching TTL, mTLS/DPoP proof, and fault tolerance. This is part of the module studying opaque tokens versus JWTs and how an RS validates tokens via introspection.

> **Core principle:** there is no “system-wide active cache” that is valid by default for every Resource Server. An `active:true` result may only be reused **within the trust context that the AS verified and permitted**, up to the exact deadline; it **does not transfer permissions** from one RS to another and does not replace authorization for the current request.

**Technical scope:** the illustrative code snippets use Spring Boot 3.x, Spring Security 6.x, Java 17+, Redis, and RFC 7662; some classes/constructors may differ by version. You must verify against actual dependencies/Javadoc and must not treat the examples as production-ready scaffolding without running tests.

## Learning Objectives

1. Understand the difference between caching across **multiple pods of the same RS** and caching **across RSs with different audiences/policies**.
2. Recognize that an **AS introspection caller** can be a security boundary, not just a username/password for making an HTTP call.
3. Realize that `active:true` does not by itself prove the right audience, sufficient scopes, or permission on a specific object.
4. Evaluate local L1, shared Redis L2, per-RS namespaces, gateway/broker, and no-cache.
5. Design cache keys using **HMAC of the token + issuer + RS caller + audience + profile + policy version**, without exposing raw tokens.
6. Compute and preserve absolute TTLs across cache tiers so an active token cannot be “revived” when hopping across pods/regions.
7. Handle revocation events, AS replica lag, stale snapshots, asynchrony, and races between invalidation and cache fill.
8. Defend against cache poisoning, cross-tenant/issuer/resource confusion, PII leaks, and privilege escalation.
9. Perform mTLS/DPoP proof validation **per request** even when introspection status is cached.
10. Write a Spring Security/Redis adapter with fail-closed checks, concurrency testing, fault injection, and measurable operations.

---

## 1. The Problem: One Token, Multiple Resource Servers

A hypothetical company has three APIs:

| Resource Server | Audience issued by AS | Typical scopes | Characteristics |
| --- | --- | --- | --- |
| **Orders API** | `orders-api` | `orders:read`, `orders:write` | User/tenant/order ownership |
| **Billing API** | `billing-api` | `payments:read`, `payments:approve` | Sensitive transactions; may require mTLS-bound tokens |
| **Reports API** | `reports-api` | `reports:read` | Workload Client Credentials, quotas, and data visibility |

All three call `https://auth.example.test/oauth2/introspect`. However, **each RS has its own introspection caller identity**, authorized by the AS to view token metadata for its resource. Sharing the same AS **does not** make every token usable across all three APIs.

```mermaid
flowchart TB
    CLIENT["OAuth Clients"] --> O["Orders API"]
    CLIENT --> B["Billing API"]
    CLIENT --> R["Reports API"]

    O --> OC["Caller: orders-rs"]
    B --> BC["Caller: billing-rs"]
    R --> RC["Caller: reports-rs"]
    OC --> AS["Authorization Server Introspection"]
    BC --> AS
    RC --> AS
    AS --> DB[("Token + Grant State")]

    O -. "tenant/order policy" .-> OD["Orders Domain"]
    B -. "transaction + mTLS proof" .-> BD["Billing Domain"]
    R -. "workload quota" .-> RD["Reports Domain"]
```

If you create a simple Redis key:

```text
token:<opaque-token> -> {active:true, sub:"user-42", scope:"orders:read"}
```

and let all three RSs read it, at least four risks emerge:

1. **Credential leak:** the raw bearer token sits in Redis keys/dumps/logs.
2. **Audience confusion:** Billing could treat Orders’ verdict as evidence that the token is valid for Billing.
3. **Caller-specific privacy leak:** the AS only revealed `sub`/scope to Orders, yet Billing reads it back from the cache without being authorized by the AS.
4. **Policy confusion:** scopes/authorities mapped for Orders could be interpreted as permissions at Reports/Billing.

### 1.1. The Same Token String Does Not Mean the Same “Evidence”

For a given RS, “token T is active” must be read together with its context:

```text
(token=T,
 trusted issuer=AS-A,
 introspection caller=orders-rs,
 expected audience=orders-api,
 token profile=bearer,
 validation policy=v7,
 observed at=t0,
 cache deadline=t0+5s)
```

**Omitting any part that affects authorization** from the cache namespace can cause two verdicts that should differ to share a single entry.

## 2. Distinguishing "Multiple Replicas" from "Different RSs"

This is the architectural decision question to answer before even choosing Redis.

### 2.1. Multiple Instances of the Same Orders API

```text
orders-pod-1 ─┐
orders-pod-2 ─┼── Shared Redis namespace orders:v7
orders-pod-3 ─┘
               └── AS introspection với caller orders-rs
```

If all three pods share **the same AS trust configuration, the same audience, the same caller authorization, and the same token profile and mapping policy**, sharing a **verified active snapshot** within its TTL is feasible. You still must protect Redis, TTLs, revocation, and guard against concurrent stale writes.

### 2.2. Orders and Billing Are Different Resource Servers

```text
Orders:  AS caller orders-rs, aud=orders-api
Billing: AS caller billing-rs, aud=billing-api
```

**Do not** share `principalCache[T]`, even if the AS issuer is the same. The two services may share **the same underlying Redis cluster** but must have **logical/physical isolation**: separate key namespaces, access controls, and serialized metadata. Billing must verify mTLS proof; Orders has no right to view Billing token details.

### 2.3. Same Host/Process Does Not Make Two RSs One

A gateway may host multiple route/resource profiles within the same JVM. If `/api/orders/**` and `/api/billing/**` have different trust/policies, they remain **two security contexts**. You must not use a cache keyed only by the token string just because they are in the “same application.”

### 2.4. Same Resource, Different Policy Rollout

Orders v7 and Orders v8 may map scopes differently, require different `exp/nbf` handling, or have rotated AS caller credentials. During parallel rollouts, separate `policyVersion` to avoid serving snapshots validated under old rules.

## 3. OAuth/RFC 7662: Introspection Is an Authorized Relationship

The RS calls:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <ORDERS_RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_OPAQUE_TOKEN>&token_type_hint=access_token
```

The AS may return:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "scoped-subject-42",
  "exp": 1893456900
}
```

In RFC 7662, `active` **is a required field**, of boolean type; `scope`, `client_id`, `sub`, `aud`, `iss`, `exp`, and other metadata are **optional per the standard**, though an AS–RS contract may require them.

### 3.1. Introspection Caller Identity Matters

The AS must authenticate and authorize the caller of the introspection endpoint. The AS may restrict:

- Which callers may query tokens of which clients/issuers/tenants.
- Which audiences of a token a caller is allowed to see.
- Which metadata fields are returned: `sub`, `username`, `client_id`, `scope`, `cnf`…
- Tokens of another audience will receive `active:false` or a restricted response per AS policy.

If Orders’ cache holds metadata that the AS **does not allow Billing to see**, Billing reading it from Redis **bypasses authorization at the introspection endpoint**. A cache must never grant new visibility into data.

### 3.2. HTTP 200 Does Not Equal Active

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

That is a successfully processed introspection request, and **the token is not active**. Do not store this response in a positive cache and create a principal.

### 3.3. AS Errors Are Not Token Verdicts

```text
AS HTTP 401 do RS caller auth thất bại -> misconfiguration/trust issue
AS HTTP 429                        -> AS unavailable/throttled
AS HTTP 503/timeout                -> chưa xác minh được
AS HTTP 200 active:false          -> verified inactive
AS HTTP 200 active:true           -> candidate positive result
```

A shared cache **must not turn 503 into `active:true`**, nor write a fake negative verdict `active:false` simply because the AS timed out.

## 4. Active, Audience, Scope, Expiry, and Authorization Remain Separate

A token with `active:true` only indicates that the AS considers the token active under the contract at verification time. It does not by itself state that a request to Orders is allowed.

Example token:

```json
{
  "active": true,
  "aud": ["billing-api"],
  "scope": "payments:approve",
  "exp": 1893456900
}
```

For Billing, the token may match the audience. For Orders, even if a shared cache shows `active:true`, it **must reject the wrong audience** and must not map `payments:approve` to `orders:write`.

### 4.1. Layers That Must All Pass

```mermaid
flowchart TD
    REQ["Request to Orders"] --> TRUST["Trusted issuer + RS caller context"]
    TRUST --> V{"Fresh verified active evidence?"}
    V -->|Miss| AS["AS introspection"]
    V -->|Hit| META["Recheck expiresAt + context"]
    AS --> META
    META --> AUD{"Expected audience present?"}
    AUD -->|No| DENY["Reject"]
    AUD -->|Yes| SCOPE{"Required scope granted?"}
    SCOPE -->|No| DENY
    SCOPE -->|Yes| BIND{"Sender proof required & valid?"}
    BIND -->|No| DENY
    BIND -->|Yes| OBJ{"Tenant/owner/object policy?"}
    OBJ -->|No| DENY
    OBJ -->|Yes| OK["Authorized"]
```

The checks do not necessarily execute in the exact code order of the diagram, but **no check may be skipped** because of a cache hit.

### 4.2. Scope Becomes an Authority Only Within the RS Context

Spring Security typically maps `scope=orders:read` to `SCOPE_orders:read`. However, a token may contain scopes for multiple resources; do not copy all authorities from another service’s cached principal. Construct resource-scoped authorities from **verified scopes intersected with an allowlist** for that specific RS.

### 4.3. Business Policy Must Not Be Co-Cached with Token State

`SCOPE_orders:read` permits **the action type** of reading orders; it does not automatically permit reading `order-123` belonging to another tenant. Object authorization must verify subject/tenant/owner against the business source of truth at the appropriate time.

## 5. Four Common Cache Topologies

### 5.1. Option A — Local Cache Only Inside Each RS Instance

```text
Orders pod-1 -> local Caffeine -> AS
Orders pod-2 -> local Caffeine -> AS
Billing pod-1 -> local Caffeine -> AS
Reports pod-1 -> local Caffeine -> AS
```

**Pros:** fast hits, low network overhead, simple security partitioning. **Cons:** many cold misses across pods, invalidation may not reach every pod, no cache sharing when scaling horizontally.

### 5.2. Option B — Shared Redis L2 for Replicas of One RS

```mermaid
flowchart LR
    subgraph Orders
        P1["orders-pod-1 L1"] --> REDIS[("L2 Redis orders namespace")]
        P2["orders-pod-2 L1"] --> REDIS
        P3["orders-pod-3 L1"] --> REDIS
    end
    REDIS --> MISS["L2 miss -> authorized introspection caller"]
    MISS --> AS["Authorization Server"]
```

**Pros:** reuses repeated tokens across multiple pods, one L2 invalidation point. **Cons:** Redis becomes a dependency, adds consistency/security concerns, L1 invalidation still needs solving. With multiple L1 pods, **do not reset TTL when reading from Redis**.

### 5.3. Option C — Same Redis Cluster with Separate Namespaces/ACLs per RS

```text
Redis cluster:
  keyspace/orders/v7/*   -> only orders-rs (caller identity orders-rs)
  keyspace/billing/v12/* -> only billing-rs
  keyspace/reports/v3/*  -> only reports-rs

No cross-reading of cached principals/projections.
```

**This is usually a more practical choice than a “common global cache.”** You can leverage one infrastructure cluster while keeping introspection caller/audience/policy boundaries intact, with Redis ACLs and, if needed, separate databases/clusters for sensitive workloads.

### 5.4. Option D — Centralized Introspection Broker

```mermaid
flowchart TD
    O["Orders RS"] --> BROKER["Trusted introspection broker"]
    B["Billing RS"] --> BROKER
    R["Reports RS"] --> BROKER
    BROKER --> AS["Authorization Server"]
    BROKER --> CACHE[("Per-caller scoped cache")]
    BROKER --> AUTHZ["Authorize RS caller + audience + metadata projection"]
```

A broker can reduce duplicated logic across RSs, but it then becomes **a security-sensitive service** that must:

1. Authenticate the RS caller on every request.
2. Check which token types/audiences the caller is allowed to introspect.
3. Return only metadata matching the caller’s permissions; never take Orders’ principal and return it to Billing.
4. Keep cache entries separated by caller/policy or **explicitly prove projection equivalence**.
5. Limit raw token exposure, enforce TLS/mTLS, rate-limit, audit, and contain blast radius.
6. Provide HA, SLOs, replay handling, stale policy, and fail-closed behavior.

Do not build a broker just to “have one giant cache” and drop authorization; that moves risk from the AS to a harder-to-control trust boundary.

## 6. Choosing a Topology with a Decision Matrix

| Criterion | Local L1 | Shared L2 per-RS | Common broker | Global token-only cache |
| --- | --- | --- | --- | --- |
| Same-RS replicas | Suitable | Suitable if well protected | Possible, but adds a hop | **Not recommended** |
| Orders/Billing/Reports different audiences | Isolated caches | Separate keyspace/ACL | Must authorize each caller | **Unsafe** |
| AS response per caller | Naturally separated | Separate namespaces required | Projection check required | **Metadata leak** |
| Want to reduce cold misses across pods | Limited | Beneficial | Beneficial | Does not justify risk |
| Very tight revoke SLA | Short TTL/invalidation | More complex due to L1+L2 | Broker must maintain consistency | Hard to control |
| Need easy audit/service independence | Good | Fairly good | Centralized but broad privilege | Poor |
| Redis outage | Unaffected if L1-only | Needs valid fallback | Broker is affected | Failure paths hard to isolate |
| Privacy minimization | Easy to control | Needs ACL/encryption | Needs per-caller response | **Hard to control** |

**Safe default:** start with a local cache or a shared cache **only among replicas sharing the same security contract**; expand to a broker only when there is a clear operational and security governance requirement. Never treat a token-only verdict as system-wide truth.

## 7. Design the Trust Context Before Designing the Key

Define a `TrustContext` from **server-side trusted configuration**, never directly from HTTP headers or unverified parts of the token.

```text
TrustContext:
    environment       = prod
    issuer_id         = as-primary
    as_endpoint_alias = primary-introspection
    rs_caller_id      = orders-rs
    resource          = orders-api
    token_profile     = bearer-only
    schema_version    = v3
    validation_policy = orders-v7
```

### 7.1. Do You Really Need Tenant in the Key?

**If the AS introspection response depends on tenant/caller context**, the verified tenant may be a required component of the cache namespace. However, if “tenant” is merely sent by the client via `X-Tenant-ID`, it **must not** be used as evidence for a scoped active verdict.

You can design:
- **Token-status cache** depending only on AS caller/issuer/resource and containing no domain tenant decision.
- **Membership cache** separated by subject + authoritative tenant, with its own TTL/invalidation.
- **Authorization** checking the object’s tenant at the request layer.

Separating these three is usually less risky than stuffing everything into a cached `Authentication(ALLOW)`.

### 7.2. Opaque Token Issuer Does Not Self-Contain `iss`

You cannot decode an arbitrary opaque token to obtain a trusted issuer. If the system has multiple ASs, selection must come from server-side route/config/client registration mapping or a **trusted token routing protocol** designed by the AS/RS. Do not probe every AS and casually spray raw tokens everywhere.

### 7.3. Each AS/RS Caller May See Different Metadata

If the AS applies **data minimization per caller**, the cache key must distinguish callers. At the same time, the cache value must only contain fields that caller is authorized to use; a good Redis ACL **does not replace** application-level authorization checks.

## 8. Cache Key: Use HMAC and Domain Separation

**Do not** place the raw bearer token into a Redis key:

```text
WRONG:
    oauth:token:<RAW_OPAQUE_ACCESS_TOKEN>
```

A good cache key consists of a **trusted context namespace** and a **keyed digest** of the raw token.

```text
key =
  "oauth:introspect:active:v3:" +
  environment + ":" + issuer_id + ":" +
  rs_caller_id + ":" + audience + ":" +
  token_profile + ":" + policy_version + ":" +
  BASE64URL(HMAC_SHA256(cache_key_secret, raw_token))
```

### 8.1. Why HMAC Instead of Raw Token or Plain Hash?

- A raw token is a **bearer credential**; logging Redis key listings can compromise API security.
- Plain SHA-256 hides the token directly but still allows **cross-service linkability**, and does not defend against guessing for low-entropy tokens as well as an internal secret.
- HMAC-SHA256 using a dedicated secret reduces reverse-inference/comparison of tokens across domains if domain/key separation is applied properly.
- Do not derive the HMAC secret from the introspection caller password out of “convenience,” because their rotation and trust purposes differ.

### 8.2. Do Not Put Token Digests into Metrics

Even an HMAC fingerprint remains a **stable correlation identifier** within the key scope. Do not use it as a Prometheus label or tracing baggage. Only log safe outcomes and route groups.

### 8.3. Cache HMAC Secret Rotation

When rotating the secret K1→K2, old keys become unreachable. The simplest approach: **increment the key namespace and flush the old namespace safely**, accepting cache cold misses. If dual-reading keys is desired, it must have a very strict lifecycle/TTL and must not extend expiry; never use dual-key fallback indefinitely.

### 8.4. Redis Hash-Slots and Key Names

In Redis Cluster, `{...}` hash tags can affect key distribution. Do not force all tokens into a single slot via a constant prefix just to “make debugging easy.” Design key distribution appropriate for load, without **weakening token secrecy or isolation**.

## 9. Cache Value: Minimal Verified Evidence, Not the Raw AS Response

An entry can represent:

```json
{
  "schema_version": 3,
  "issuer_id": "as-primary",
  "rs_caller_id": "orders-rs",
  "audience": "orders-api",
  "token_profile": "bearer-only",
  "policy_version": "orders-v7",
  "verified_at": "2030-01-01T00:00:00Z",
  "cache_until": "2030-01-01T00:00:05Z",
  "token_expires_at": "2030-01-01T00:10:00Z",
  "subject_ref": "scoped-subject-42",
  "scopes": ["orders:read"]
}
```

**Do not store**:
- `raw_token` or `Authorization: Bearer …`;
- AS `client_secret` or private key;
- full introspection JSON with unnecessary email/username/jti/PII;
- `active` from an AS response whose schema has not been validated;
- final authorization decision `ALLOW order-123` as token validity;
- unverified tenant or “ROLE_ADMIN” from a client header.

### 9.1. Positive-Only Cache Type

If the system caches **only verified active entries**, define a schema/type that prevents representing token errors via an ambiguous boolean. `active:false` and “AS unavailable” should be **distinct outcomes**, not part of the same positive cache data type.

### 9.2. Minimal Metadata Must Still Be Sufficient for Verification

If the RS requires `aud`, `exp`, and `cnf`, do not omit them just to “optimize payload size.” For mTLS/DPoP-bound tokens, the cache may retain binding metadata, but the **request proof verifier** must still run on every request.

### 9.3. Do Not Trust All Data in Redis Unconditionally

A shared cache is **a trust boundary**. If anyone with Redis write access can fabricate an active entry, they can cause the RS to grant an `Authentication` even though the AS never verified it. You need:
- least-privilege Redis RBAC/ACL and network isolation;
- TLS, encryption at rest/backup controls;
- schema validation and trusted key namespaces;
- if the threat model includes Redis writer compromise: **value integrity protection** (MAC/signature with a key held only by the verifier), or do not use Redis as sufficient evidence to grant access;
- access review/incident response for anyone permitted to modify cached authentication state.

## 10. Expiry/TTL: Do Not Let the Cache Outlive the Token

**RFC 7662 allows caching under appropriate policy, but a response with `exp` must not be cached past that token’s expiration.** Every entry must have a TTL bounded by the **smallest** limit.

Suppose:

- `exp`: absolute token expiry, Unix seconds on the wire.
- `verified_at`: when the RS received the verdict from the AS.
- `ttl_as`: AS–RS cache contract limit when present.
- `ttl_rs`: RS cache policy limit.
- `ttl_risk`: resource’s revocation exposure limit.
- `margin`: safety buffer for clock skew, network latency, and uncertainty.

\[
TTL_{\text{effective}}
= \max\left(0,\min\left(
TTL_{\text{as}}, TTL_{\text{rs}}, TTL_{\text{risk}},
exp-now-margin
\right)\right)
\]

If no `ttl_as` exists in the contract, do not invent one as a number; you must still have `ttl_rs/risk` and the `exp` bound.

### 10.1. TTL Example

```text
now               = 12:00:00 UTC
token expires     = 12:00:08 UTC
AS allowed TTL    = 10 seconds
RS max TTL        = 5 seconds
risk max TTL      = 3 seconds
clock margin      = 1 second

effective TTL = min(10,5,3,7) = 3 seconds
cache_until  = 12:00:03 UTC
```

Do not reset the TTL when a second request hits the cache at 12:00:02. If the token is revoked at 12:00:01, the cache may remain stale until 12:00:03 under that policy.

### 10.2. Missing `exp`

`exp` is **optional per RFC 7662**, but if the RS contract requires expiry for caching:
- a response missing `exp` → **do not create a positive cache entry**;
- if RS policy requires `exp` to validate the token → reject;
- only apply a very short non-`exp` TTL **when the AS–RS contract provides another guaranteed bound and has been reviewed**.

Never treat missing `exp` as “active forever.”

### 10.3. Do Not Confuse Seconds and Milliseconds

```java
// RFC 7662 exp: NumericDate seconds
Instant tokenExpiresAt = Instant.ofEpochSecond(1893456900L);

// SAI nếu tưởng số trên là JavaScript milliseconds:
Instant wrong = Instant.ofEpochMilli(1893456900L);
```

An AS-backed Java adapter may normalize `exp` to `Instant`; verify the actual type/schema in integration tests.

## 11. Local L1 + Redis L2: Preserve Absolute Time

A two-tier system is prone to the bug where “stale cache gets granted extra TTL.”

```mermaid
sequenceDiagram
    participant P1 as Orders Pod A
    participant L2 as Shared Redis L2
    participant P2 as Orders Pod B
    participant AS as Authorization Server

    P1->>AS: Introspect T at 10:00:00
    AS-->>P1: active=true
    P1->>L2: SET positive(T), cacheUntil=10:00:05, TTL=5s
    P2->>L2: GET T at 10:00:04
    L2-->>P2: cacheUntil=10:00:05
    Note over P2: L1 TTL <= 1 second (not new 5 seconds)
    P2->>P2: Local cache hit at 10:00:06
    Note over P2: Expired evidence -> reject/re-introspect
```

### 11.1. Principle

**`cache_until` is the absolute deadline of the original verification.** The L2 tier must not grant extra time to L1. The L1 tier must not extend on read hit. The L1 TTL must be:

\[
TTL_{\mathrm{L1}} \leq
\min(TTL_{\mathrm{localMax}}, cacheUntil-now, exp-now-margin)
\]

### 11.2. Use Wall Clock and Monotonic Clock Appropriately

- `Instant`/Unix time to compare `exp` and `cacheUntil` across hosts.
- Caffeine’s monotonic ticker for in-JVM entry countdowns.
- On every cache hit, still check **absolute expiry** and context; cache backend eviction may not have removed the record yet.
- Synchronize NTP and choose the safety margin from measured skew/latency.

### 11.3. Redis TTL Is Housekeeping, Not Sole Proof

Redis TTL helps auto-delete entries, but the RS **should not** rely solely on Redis having evicted on time. Deserialize and check `now < cacheUntil`, `now < exp`, and schema/policy version on every L2 hit.

### 11.4. Do Not Use Sliding `expireAfterAccess` for Active Verdicts

If each hit resets a 5s TTL, a continuously used token could be considered active forever even after AS revocation. Use a fixed deadline computed from AS verification time, never reset on cache access.

## 12. Do Not Conflate Token Expiry, Membership, and Authorization Decisions

A token with `scope=orders:read` may remain active until 13:00, yet:

- The user is removed from the tenant at 12:10.
- The order changes owner at 12:15.
- RS policy requires extra approval at 12:20.

An `active:true` cache **does not address** these changes. If the system wants to cache membership/ownership, that is **a separate cache** with its own TTL/invalidation/versioning and may need checking at the transaction boundary.

### 12.1. Distinguish Three Cache Types

| Cache | Source of truth | Appropriate key | Invalidation |
| --- | --- | --- | --- |
| Token active evidence | AS state | Issuer/RS/audience/HMAC(token)/policy | Expiry, revoke, AS consistency |
| Tenant membership | Trusted Directory | Issuer+subject+tenant+policy | Suspension, membership revision |
| Object authorization | Domain DB/policy | Actor+action+object+policy | Owner/status/policy/data changes |

**Do not copy a cached `Authentication(ALLOW)` across all orders just because the token key is the same.**

### 12.2. How Is JWT Different?

A signed JWT can have its signature verified locally by the RS using public keys/JWKS, yet **a JWKS cache is not a token revocation cache**. A JWT with a valid `exp` and signature may still need token-status/invalidation if the problem requires early revocation. Thus choosing JWT does not eliminate revocation or domain authorization; it only changes the normal validation path.

## 13. Revocation Across Multiple RSs: There Is No “Active Forever”

When the AS revokes token T, each RS’s cache may still hold `active:true` from earlier. Sharing Redis makes deleting in **one place** easier, but does not automatically clear every pod’s L1 cache.

```mermaid
sequenceDiagram
    autonumber
    participant CL as Client
    participant P1 as Orders Pod A
    participant L2 as Shared Redis
    participant P2 as Orders Pod B
    participant AS as Authorization Server

    CL->>P1: Bearer T
    P1->>AS: Introspect T
    AS-->>P1: active=true, exp
    P1->>L2: Cache active until 10:00:05
    P2->>L2: L2 hit T
    L2-->>P2: Active evidence until 10:00:05
    Note over P2: Optional L1 hit ≤ remaining TTL
    AS->>AS: Revoke T at 10:00:02
    CL->>P2: Bearer T at 10:00:03
    Note over P2: Stale evidence may be used within approved window
    P2-->>CL: Authorization still checks scope/object
    CL->>P2: Bearer T at 10:00:06
    P2->>AS: Fresh introspection
    AS-->>P2: active=false
    P2-->>CL: Reject
```

### 13.1. Actual Revocation Lag

There are at least three sources of delay:

1. **AS state/replica lag:** an AS replica returns stale active after a revoke commits.
2. **L2 Redis cache:** cached entry remains within its allowed TTL.
3. **L1 local cache on each pod/region:** may retain evidence until its initial deadline.

If an implementer calls one of those bounds “at most 5 seconds” but forgets a 60-second AS replica lag, the revocation commitment will fail.

### 13.2. Estimation Framework

```text
AS commit revoke at t0
AS regional replicas converge at t1
Last RS cached-positive evidence expires at t2
All RS observe deny by t3

Actual measured enforcement lag = t3 - t0.
```

Do not add the three TTLs as a general formula when they can overlap; measure **end-to-end** from commit to deny across all RSs/regions. You need p95/p99/max and outliers.

### 13.3. Revoke SLA Must Be Decided Before TTL

If the requirement is “a token loses validity within 1 second,” a 30-second L2 TTL contradicts it unless there is a **reliable, acknowledged** invalidation mechanism and policy accepts the residual window. For payments/privileged access, consider a very low TTL or per-request introspection, combined with strong AS state consistency.

## 14. Invalidation Events: Useful but Not Sufficient Alone

The AS or a service may emit an event:

```json
{
  "event_type": "oauth.token.revoked",
  "issuer": "as-primary",
  "token_reference": "non-secret-authoritative-reference",
  "state_version": 44,
  "committed_at": "2030-01-01T00:00:02Z"
}
```

This is an **illustrative internal event**, not a required format of RFC 7009 or RFC 7662. Do not publish raw bearer tokens onto a message bus for use as cache keys.

### 14.1. Do Not Assume Token Reference Equals Cache Key

The AS token store may use a token ID or lookup digest different from the HMAC used by the RS. To invalidate, there must be a compatible mechanism:
- The AS/broker provides a **revocation reference** that the RS safely maps to entries.
- The RS maintains a reference index with ACLs, TTL, and no raw tokens.
- Or purge the entire namespace/policy batch, accepting cache cold misses.
- Or rely solely on bounded TTL when targeted invalidation is unavailable and the SLA permits.

**Do not use the plain token in events/Redis keys** to “make lookup easy.”

### 14.2. Event Delivery Is Not Absolute

Things that can happen:
- Event arrives late in one region.
- Event is lost, duplicated, or arrives out of order.
- A new pod bootstraps after the event and reads back a stale L2 entry.
- Redis is invalidated, but L1 has not received it.
- AS replica has not updated yet, so a new request writes cached active back.
- An account/grant is revoked in bulk rather than just token T.

An independent TTL is the **final bound** when push invalidation fails. Every event handler should be idempotent, with lag monitoring and a playbook for lost events.

### 14.3. Versioning/Fencing for State

If the AS supports an **authoritative monotonic version** for a token/grant, the cache or broker can use `state_version` to stop an older record from overwriting a newer revocation decision. However, **RFC 7662 does not require returning `state_version`**; do not fabricate a local version and treat it as the latest AS evidence.

With concurrent revocation events and fills, design compare-version/CAS or a **revocation tombstone** if a reliable token/grant ID exists. A bare Redis DELETE is insufficient against a late-arriving stale AS response.

## 15. Classic Race: Invalidate Then Stale Fill “Resurrects” the Token

Scenario:

```mermaid
sequenceDiagram
    participant R as Orders Pod A
    participant AS as Authorization Server
    participant E as Revocation Event
    participant REDIS as Redis Shared Cache

    R->>AS: Start introspection T
    Note over AS: Replica reads old active=true
    AS-->>R: Delayed active=true response
    E->>REDIS: DEL cache(T) after revoke
    Note over REDIS: Entry absent
    R->>REDIS: SET active=true, TTL=5s
    Note over REDIS: Token appears active again after invalidation
```

**Problem name:** stale cache fill after invalidation. It occurs when a response was read before revocation but written to the cache after the revocation event or from a stale AS replica.

### 15.1. Mitigations by Assurance Level

- **Short TTL:** limits the wrong window, but does not guarantee zero stale reads.
- **AS read consistency:** ensures introspection after revocation does not return active from an old replica.
- **Versioned state/tombstone:** writes a revoke marker with a trustworthy version/committed time; CAS rejects stale fills.
- **Cache-fill fencing:** a load writes to the cache only if the current generation/version has not changed since the load started.
- **Revocation notification + acknowledgement:** fan out to L1/L2, monitor convergence, and have a revoke-SLA fallback if events are lost.

### 15.2. Fencing Does Not Replace Authoritative AS State

A `generation++` in Redis only detects concurrent writes **that it knows about**. If a stale AS returns active without a version or an event is lost, clients can still receive a stale verdict. You need a commitment from the AS on state ordering or sufficiently tight TTL/risk SLOs.

### 15.3. Do Not Restore Revoked Tokens via L2 Backup

A Redis snapshot/restore can bring back previously invalidated `active:true` entries. After a restore, you must:
- remove stale entries by `cache_until`/`exp`;
- verify generation/policy/schema and revocation tombstones;
- usually **flush the positive token cache** instead of restoring cached authentication states of uncertain freshness;
- never treat a Redis backup as an authoritative token store.

## 16. Multi-Level Cache: Common Consistency Mistakes

### 16.1. L1 Still Holds Entry Even Though L2 Was Deleted

An L2 DEL does not automatically remove L1 Caffeine entries. You need pub/sub/invalidation to all pods or an L1 TTL shorter than the revoke SLA; otherwise claiming “Redis has been invalidated” can mislead operators.

### 16.2. L1 Populated from L2 Near Expiry

Pod B receives L2 cached evidence with 0.2 seconds left and sets an L1 TTL of 5 seconds. That is **TTL extension**. You must preserve `cache_until` and compute `remainingTTL`, or skip local caching when remaining time is too short.

### 16.3. L2 Outage Between Read and Write

Never populate an entry from a Redis error and assume active. On cache miss/error, **call the AS** within the allowed deadline; if the AS is also unavailable, fail closed.

### 16.4. AS Caller Credential Rotation

Cache hits can mask a pod still using an old caller secret. During rotation, test a **cache miss** to the AS from every pod/region to confirm the new credential actually works. Do not rely on a high hit ratio to declare a rollout successful.

### 16.5. Policy Changes on Half the Pods

If v7 and v8 run simultaneously, cache namespaces must be separated by **policy version**; or entries must be re-validated against the current policy. Never deploy v8 and reuse a cached `ROLE_ADMIN` mapped under v7.

### 16.6. Cache Payload Schema Evolution

`schema_version` must be explicit; when fields/units change (e.g., `exp` Unix seconds vs milliseconds), an old pod must not misinterpret the new payload. Change the namespace or ensure a backward-compatible parser with strict validation and tests.

## 17. Cache Poisoning and Redis Write Permissions

A shared Redis holding “verified active evidence” becomes a **security-critical datastore**. If one service can `SET` into another service’s keyspace, it can forge `active:true`.

**Threat model questions to ask:**
- Which services/pods have Redis write permissions? Is a single shared account used for the whole cluster?
- Can a client supply a key prefix/tenant namespace?
- Can a compromised Orders pod internally write to Billing keys?
- Can the Redis server/backup/operator modify cached metadata undetected?
- Is PII encrypted/retention-limited?
- Can a cached entry be replayed after invalidation or rollback?

### 17.1. Least-Privilege Permissions

- Redis ACLs with per-RS identities and restricted key patterns.
- Network/mesh policies blocking services outside the trust domain from reaching the cache.
- TLS for Redis traffic, secrets from a secret manager, rotation/revocation.
- Never use a shared `default` Redis account for Orders/Billing/Reports.
- Separate read/write/admin; do not allow an RS arbitrary `FLUSHALL` unless needed.
- Protect Redis logs, snapshots, backups, and APM.
- Per-resource quotas/rate limits so one RS cannot evict another RS’s entire cache.

### 17.2. Value Integrity Protection

If Redis is treated as an environment **where an untrusted writer could alter data**, simply seeing `active:true` in Redis is insufficient. You need:
- encryption/authenticated encryption or a MAC/signature over a canonical cache envelope;
- keys belonging only to the trust domain authorized to issue verified evidence;
- replay protection via deadline/generation/version if a revoke SLA requires it;
- or **do not use Redis to decide authentication success** and introspect the AS again.

**Note:** a MAC does not help if the RS itself is compromised and holds the MAC key; trust must still rest on endpoint/host hardening, identity separation, AS authority, and other controls.

### 17.3. Token HMAC Key Is Not the Value Integrity MAC

Two different purposes:
- Token HMAC → protects cache key lookup.
- Payload MAC/authenticated encryption → detects modified entries.

Use purpose-separated keys; do not assume an HMAC key makes Redis values trustworthy.

## 18. Privacy and Data Minimization Across Services

An AS may return sensitive metadata: `sub`, `username`, `client_id`, `scope`, `jti`, organization IDs, token binding. A shared cache increases the number of places data can be accessed.

### 18.1. Avoid Cross-RS PII Leakage

Orders needs `sub` to check ownership; Billing may only need workload/transaction identity. The AS does not necessarily allow Billing to read `sub` or out-of-audience scopes. If Billing reads Orders’ Redis value, that is **metadata disclosure**, even if Billing does not grant wrong permissions.

### 18.2. Do Not Use the Entire AS JSON as the Cache Value

Retain only fields needed by the RS, with a schema allowlist. Do not store email, phone, username, refresh-token family, raw token, user consent record, or client secret “just in case we need it later.”

### 18.3. Even an HMAC Token Fingerprint Is Linkable

A stable digest can allow correlation across requests; do not put it into Prometheus labels, logs, or external tracing. The HMAC key should have domain separation per RS/issuer and appropriate key retention.

### 18.4. Redis Encryption Does Not Replace AS Caller Authorization

Data encrypted in Redis that an unauthorized caller can still read and decrypt remains a leak. You must **isolate authorization per caller**, not rely solely on encryption at rest.

## 19. Sender-Constrained Tokens: Cache State, Not Request Proof

**mTLS-bound token (RFC 8705):**

```json
{
  "active": true,
  "aud": ["billing-api"],
  "scope": "payments:approve",
  "cnf": {"x5t#S256": "BASE64URL_SHA256_DER_CERT"}
}
```

**DPoP-bound token (RFC 9449):**

```json
{
  "active": true,
  "aud": ["reports-api"],
  "scope": "reports:read",
  "cnf": {"jkt": "BASE64URL_RFC7638_JWK_THUMBPRINT"}
}
```

On **every request**, you must verify:
- mTLS: the TLS client certificate was actually verified at an appropriate ingress and its thumbprint matches `cnf.x5t#S256`.
- DPoP: proof signature/JWK, `cnf.jkt`, `htm`, `htu`, `iat`, `jti` replay prevention, `ath`, and nonce when required.

### 19.1. `introspect(String token)` Has No HTTP Request Proof

Spring Security’s `OpaqueTokenIntrospector` receives only the token string. A cache inside the introspector **cannot know on its own** the cert/DPoP proof of the current request. When using bound tokens, you must have a request-level verifier and coordinate binding metadata safely. Never attach a cached `proof_verified=true` and reuse it across requests.

### 19.2. Redis Must Not Cache "DPoP Proof Passed" Across Requests

A proof binds `htm`/`htu`/`ath` and `jti` to a request; a proof used on an earlier request does not prove a later request is valid. The replay store/nonce policy must also operate on introspection cache hits.

### 19.3. Trust Across a Gateway

If TLS terminates at a gateway, only trust a certificate assertion over an **authenticated gateway→RS channel with sanitized headers**. Never read a public client-supplied `X-Client-Cert` header and treat a “bound token” as accepted.

## 20. Implementation Example: Spring Security + Per-RS Redis Cache

This section illustrates **shared caching among Orders API pods**, not “Orders and Billing reading a single active principal.” These assumptions must be verified before use:

- The AS-backed `OpaqueTokenIntrospector` actually uses RFC 7662 and **only returns a principal when active=true**.
- Orders has a fixed issuer `https://auth.example.test` and audience `orders-api` from trusted config.
- All Orders pods use introspection caller `orders-rs` with the same AS authorization contract.
- Scopes are issued by the AS as an RFC 7662 string or a collection normalized by the adapter per contract.
- Tokens must have a non-expired `exp`, valid issuer/audience, and **Bearer-only** profile; tokens with `cnf` are rejected in this example.
- Redis is protected by TLS/ACLs; each RS has its own namespace/credentials. Values are also MACed to detect tampering within the example model’s scope.
- Positive cache TTL is the minimum of the AS contract limit, RS policy, risk policy, and expiry margin.
- **Do not** use the Redis cache to return `Authentication(ALLOW)` for an Orders object; route/service authorization still runs.

### 20.1. Dependencies

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
  </dependency>
</dependencies>
```

Spring Boot’s Redis starter typically pulls in a Redis client and Spring Data Redis; Jackson is used to serialize the typed record. If the application uses custom dependency management, verify compatible versions. Do not simply add Redis and assume Spring Security enables introspection caching.

### 20.2. AS and Redis Configuration

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${OAUTH2_RS_INTROSPECTION_SECRET}

  data:
    redis:
      host: redis.orders.internal.example.test
      port: 6379
      ssl:
        enabled: true
      username: orders-token-cache
      password: ${ORDERS_REDIS_PASSWORD}

app:
  security:
    introspection:
      expected-issuer: https://auth.example.test
      expected-audience: orders-api
      caller-id: orders-rs
      token-profile: bearer-only
      policy-version: orders-v7
      positive-cache-max-ttl: 5s
      clock-safety-margin: 1s
```

**`app.security.introspection.*` is a custom namespace**, requiring typed `@ConfigurationProperties` or actual bean wiring. Specific Redis property paths and TLS trust configuration must be checked against your Spring Boot version. Secrets must come from a secret manager/secured environment; do not commit literals.

### 20.3. Trust Policy

Redis key format:

```text
oauth2:itx:active:orders:v3:
  <HMAC(context)>
  :
  <HMAC(raw_token)>
```

Where context includes issuer, RS caller, audience, token profile, and policy version. No raw token appears in the key. The value has a **dedicated MAC** and an absolute deadline, not just a Redis TTL timestamp.

## 21. Java: Cached Active Evidence Data Type

A record representing **verified active only**, created after delegate + validation, holding no false/unknown state.

```java
import java.util.List;

// Không serialize raw bearer token vào record này.
record CachedActive(
    int schemaVersion,
    String issuer,
    String rsCaller,
    String audience,
    String tokenProfile,
    String policyVersion,
    String subject,
    String clientId,
    List<String> scopes,
    long tokenExpEpochSecond,
    long cacheUntilEpochMilli
) {}
```

### 21.1. Why Not Store `active: true` as a Boolean?

A `CachedActive` type should only be constructed on the **path that already verified active=true**. HTTP errors, `active:false`, and unknown responses **have no path to construct the record**. This reduces the chance of a boolean being set from a default/exception. Even so, the type does not replace **ACL/MAC/AS authorization**.

### 21.2. Fields Separated by Provenance

- `issuer`, `audience`, `tokenExpEpochSecond`, `scopes`, and `subject/clientId` come from AS metadata verified by the delegate and wrapper.
- `rsCaller`, `tokenProfile`, and `policyVersion` come from the RS’s trusted configuration.
- `cacheUntilEpochMilli` is calculated by the RS within AS/RS/risk/expiry bounds.
- `schemaVersion` checks parser/rollout compatibility, not AS token status.

Do not put email, username, `jti`, full claims JSON, grant family, or AS secrets into the entry. If `cnf` is needed for a bound profile, design a separate record/pipeline with proper proof validation.

## 22. Java: Redis-Backed `OpaqueTokenIntrospector` with HMAC Key and Signed Value

This is an in-depth logic example using **StringRedisTemplate**, **Jackson ObjectMapper**, and Java 17. The design focuses on safety when reusing the cache across *Orders replicas*. Every cache miss, malformed payload, or Redis outage falls back to the AS-backed delegate if the AS is reachable; if the AS also fails, **do not return a fabricated authenticated principal**.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.DateTimeException;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Base64;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class SharedRedisOrdersIntrospector
        implements OpaqueTokenIntrospector {

    private static final int SCHEMA = 3;
    private static final Set<String> RESOURCE_SCOPES =
        Set.of("orders:read", "orders:write");
    private static final Base64.Encoder ENCODER =
        Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder DECODER =
        Base64.getUrlDecoder();

    private final OpaqueTokenIntrospector asDelegate;
    private final StringRedisTemplate redis;
    private final ObjectMapper json;
    private final Clock clock;

    private final String issuer;
    private final String caller;
    private final String audience;
    private final String profile = "bearer-only";
    private final String policyVersion;
    private final Duration maxTtl;
    private final Duration margin;

    private final byte[] keyHmacSecret;
    private final byte[] valueMacSecret;
    private final String namespace;

    public SharedRedisOrdersIntrospector(
            OpaqueTokenIntrospector asDelegate,
            StringRedisTemplate redis,
            ObjectMapper json,
            Clock clock,
            String issuer,
            String caller,
            String audience,
            String policyVersion,
            Duration maxTtl,
            Duration margin,
            byte[] keyHmacSecret,
            byte[] valueMacSecret) {

        this.asDelegate = Objects.requireNonNull(asDelegate);
        this.redis = Objects.requireNonNull(redis);
        this.json = Objects.requireNonNull(json);
        this.clock = Objects.requireNonNull(clock);
        this.issuer = Objects.requireNonNull(issuer);
        this.caller = Objects.requireNonNull(caller);
        this.audience = Objects.requireNonNull(audience);
        this.policyVersion = Objects.requireNonNull(policyVersion);
        this.maxTtl = Objects.requireNonNull(maxTtl);
        this.margin = Objects.requireNonNull(margin);
        this.keyHmacSecret =
            Objects.requireNonNull(keyHmacSecret).clone();
        this.valueMacSecret =
            Objects.requireNonNull(valueMacSecret).clone();

        if (issuer.isBlank() || caller.isBlank()
                || audience.isBlank() || policyVersion.isBlank()
                || maxTtl.isNegative()
                || maxTtl.compareTo(Duration.ofHours(1)) > 0
                || margin.isNegative()
                || this.keyHmacSecret.length < 32
                || this.valueMacSecret.length < 32) {
            throw new IllegalArgumentException(
                "Invalid cache context, bounds, or keys");
        }

        // Domain-separate context và raw token HMAC.
        String context = String.join("\u0000",
            issuer, caller, audience, profile, policyVersion);
        this.namespace = "oauth2:itx:active:orders:v3:"
            + hmacBase64(this.keyHmacSecret,
                ("context\u0000" + context).getBytes(
                    StandardCharsets.UTF_8));
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        if (token == null || token.isBlank()
                || token.length() > 8192) {
            throw new BadOpaqueTokenException(
                "Invalid opaque access token");
        }

        String key = namespace + ":" +
            hmacBase64(keyHmacSecret,
                ("token\u0000" + token).getBytes(
                    StandardCharsets.UTF_8));

        // Cache read là optimization; lỗi Redis không tạo verdict.
        String stored = null;
        try {
            stored = redis.opsForValue().get(key);
        } catch (DataAccessException unavailable) {
            // Metric/log safe reason only, không log token/key.
            // Fallback: AS trực tiếp trong deadline của delegate.
        }

        CachedActive hit = decodeAndValidate(stored);
        if (hit != null) {
            return toPrincipal(hit);
        }

        // AS-backed delegate PHẢI xác minh active=true.
        // Throw khi active=false/AS unavailable/schema invalid.
        OAuth2AuthenticatedPrincipal verified =
            asDelegate.introspect(token);

        CachedActive fresh = validatedSnapshot(verified);

        // Chỉ lưu khi có thời hạn dương, không extend deadline.
        Instant now = clock.instant();
        Duration remaining = Duration.between(
            now, Instant.ofEpochMilli(
                fresh.cacheUntilEpochMilli()));

        if (!remaining.isNegative() && !remaining.isZero()) {
            try {
                String payload = encodeWithMac(fresh);
                redis.opsForValue().set(key, payload, remaining);
            } catch (DataAccessException cacheUnavailable) {
                // AS đã xác minh request hiện tại: vẫn có thể
                // dùng fresh principal, nhưng KHÔNG giả Redis hit.
            }
        }

        // Giữ token absolute expiry guard sau network I/O.
        if (!clock.instant().isBefore(
                Instant.ofEpochSecond(
                    fresh.tokenExpEpochSecond()))) {
            throw new BadOpaqueTokenException("Token expired");
        }

        return toPrincipal(fresh);
    }

    private CachedActive validatedSnapshot(
            OAuth2AuthenticatedPrincipal verified) {

        if (verified == null) {
            throw new BadOpaqueTokenException(
                "No verified AS principal");
        }

        String verifiedIssuer =
            stringOrNull(verified.getAttribute("iss"));

        if (!issuer.equals(verifiedIssuer)) {
            throw new BadOpaqueTokenException("Wrong issuer");
        }
        if (!audienceMatches(
                verified.getAttribute("aud"), audience)) {
            throw new BadOpaqueTokenException("Wrong audience");
        }
        if (verified.getAttribute("cnf") != null) {
            throw new BadOpaqueTokenException(
                "Sender-constrained token needs proof pipeline");
        }

        Instant exp = parseExpiry(
            verified.getAttribute("exp"));

        Instant now = clock.instant();
        if (exp == null || !now.isBefore(exp)) {
            throw new BadOpaqueTokenException(
                "Missing or expired token exp");
        }

        String subject =
            stringOrNull(verified.getAttribute("sub"));
        String clientId =
            stringOrNull(verified.getAttribute("client_id"));

        if (subject == null && clientId == null) {
            throw new BadOpaqueTokenException(
                "Principal identity missing");
        }

        Set<String> granted =
            parseScopes(verified.getAttribute("scope"));
        List<String> allowed = new ArrayList<>();

        for (String scope : RESOURCE_SCOPES) {
            if (granted.contains(scope)) {
                allowed.add(scope);
            }
        }

        Duration maxFromExpiry = Duration.between(
            now.plus(margin), exp);
        Duration ttl = maxFromExpiry.isNegative()
            ? Duration.ZERO : maxFromExpiry;
        if (ttl.compareTo(maxTtl) > 0) {
            ttl = maxTtl;
        }

        return new CachedActive(
            SCHEMA,
            issuer, caller, audience, profile, policyVersion,
            subject, clientId, List.copyOf(allowed),
            exp.getEpochSecond(), now.plus(ttl).toEpochMilli());
    }

    private CachedActive decodeAndValidate(String raw) {
        if (raw == null || raw.length() > 16384) {
            return null;
        }
        try {
            String[] parts = raw.split("\\.", -1);
            if (parts.length != 2) {
                return null;
            }

            byte[] bytes = DECODER.decode(parts[0]);
            byte[] actualMac = DECODER.decode(parts[1]);
            byte[] expectedMac = hmac(valueMacSecret, bytes);

            if (!MessageDigest.isEqual(
                    expectedMac, actualMac)) {
                return null;
            }

            CachedActive entry =
                json.readValue(bytes, CachedActive.class);

            return isUsable(entry) ? entry : null;
        } catch (IllegalArgumentException
                | JsonProcessingException invalid) {
            // Corrupt/foreign entry -> fresh AS lookup,
            // metric/alert cache-integrity failure.
            return null;
        }
    }

    private boolean isUsable(CachedActive entry) {
        if (entry == null || entry.schemaVersion() != SCHEMA
                || !issuer.equals(entry.issuer())
                || !caller.equals(entry.rsCaller())
                || !audience.equals(entry.audience())
                || !profile.equals(entry.tokenProfile())
                || !policyVersion.equals(entry.policyVersion())
                || entry.scopes() == null) {
            return false;
        }

        Instant now = clock.instant();
        try {
            Instant exp = Instant.ofEpochSecond(
                entry.tokenExpEpochSecond());
            Instant cacheUntil = Instant.ofEpochMilli(
                entry.cacheUntilEpochMilli());

            if (!now.isBefore(exp)
                    || !now.isBefore(cacheUntil)
                    || cacheUntil.isAfter(exp.minus(margin))) {
                return false;
            }

            String name = entry.subject() != null
                ? entry.subject() : entry.clientId();
            if (name == null || name.isBlank()) {
                return false;
            }
            for (String scope : entry.scopes()) {
                if (!RESOURCE_SCOPES.contains(scope)) {
                    return false;
                }
            }
            return true;
        } catch (DateTimeException | ArithmeticException bad) {
            return false;
        }
    }

    private OAuth2AuthenticatedPrincipal toPrincipal(
            CachedActive entry) {

        String name = entry.subject() != null
            ? entry.subject() : entry.clientId();

        Map<String, Object> attrs = new LinkedHashMap<>();
        attrs.put("iss", issuer);
        attrs.put("aud", List.of(audience));
        attrs.put("exp", Instant.ofEpochSecond(
            entry.tokenExpEpochSecond()));
        attrs.put("scope", String.join(" ", entry.scopes()));

        if (entry.subject() != null) {
            attrs.put("sub", entry.subject());
        }
        if (entry.clientId() != null) {
            attrs.put("client_id", entry.clientId());
        }

        List<GrantedAuthority> authorities = new ArrayList<>();
        for (String scope : entry.scopes()) {
            authorities.add(
                new SimpleGrantedAuthority("SCOPE_" + scope));
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
            name, attrs, authorities);
    }

    private String encodeWithMac(CachedActive entry) {
        try {
            byte[] jsonBytes = json.writeValueAsBytes(entry);
            return ENCODER.encodeToString(jsonBytes)
                + "."
                + ENCODER.encodeToString(
                    hmac(valueMacSecret, jsonBytes));
        } catch (JsonProcessingException error) {
            throw new IllegalStateException(
                "Cache serialization failed", error);
        }
    }

    private static String stringOrNull(Object raw) {
        return raw instanceof String text && !text.isBlank()
            ? text : null;
    }

    private static boolean audienceMatches(
            Object raw, String expected) {
        if (raw instanceof String value) {
            return expected.equals(value);
        }
        if (raw instanceof Collection<?> values) {
            return values.stream().anyMatch(
                v -> v instanceof String s && expected.equals(s));
        }
        return false;
    }

    private static Instant parseExpiry(Object raw) {
        try {
            if (raw instanceof Instant exp) {
                return exp;
            }
            if (raw instanceof Long seconds) {
                return Instant.ofEpochSecond(seconds);
            }
            if (raw instanceof Integer seconds) {
                return Instant.ofEpochSecond(seconds.longValue());
            }
        } catch (DateTimeException error) {
            throw new BadOpaqueTokenException(
                "Invalid token expiry");
        }
        return null;
    }

    private static Set<String> parseScopes(Object raw) {
        if (raw == null) {
            return Set.of();
        }
        Set<String> result = new LinkedHashSet<>();

        if (raw instanceof String text) {
            if (text.isBlank()) {
                return Set.of();
            }
            for (String part : text.trim().split(" +")) {
                checkScope(part);
                result.add(part);
            }
            return result;
        }

        if (raw instanceof Collection<?> values) {
            for (Object item : values) {
                if (!(item instanceof String scope)) {
                    throw new BadOpaqueTokenException(
                        "Malformed scopes");
                }
                checkScope(scope);
                result.add(scope);
            }
            return result;
        }

        throw new BadOpaqueTokenException(
            "Unsupported scope metadata");
    }

    private static void checkScope(String scope) {
        // Orders-specific naming convention, hẹp hơn
        // syntax scope-token tổng quát của RFC 6749.
        if (!scope.matches("[A-Za-z0-9:._-]+")) {
            throw new BadOpaqueTokenException(
                "Invalid scope name");
        }
    }

    private static String hmacBase64(
            byte[] secret, byte[] value) {
        return ENCODER.encodeToString(hmac(secret, value));
    }

    private static byte[] hmac(
            byte[] secret, byte[] value) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(
                secret, "HmacSHA256"));
            return mac.doFinal(value);
        } catch (GeneralSecurityException error) {
            throw new IllegalStateException(
                "HMAC engine unavailable", error);
        }
    }
}
```

### 22.1. Cache Hit Flow

1. The RS builds context from trusted config.
2. HMACs the raw token into a key; does not put the token into Redis.
3. Redis returns the signed value.
4. The RS checks MAC, schema, issuer/caller/audience/profile/policy, `exp`, and `cacheUntil`.
5. The RS builds a minimal principal and authorities from **allowlisted** scopes.
6. Route/method/object authorization **still runs**.

**Do not treat the MAC as proof that the AS has not revoked the token since the cache entry was created.** The MAC only detects value modification under the chosen key/trust model.

### 22.2. Cache Miss Flow

1. The RS calls the real AS-backed delegate.
2. The delegate must reject `active:false` and verification errors.
3. The wrapper checks issuer, audience, expiry, and scope/profile.
4. Creates `CachedActive` only with a valid positive TTL and minimal fields.
5. Redis `SET` with remaining TTL; skips caching if the token is about to expire.
6. If Redis is unavailable after the AS has just verified a valid token, the request **may proceed per policy**, but caching must not “pretend success” and must be monitored.

### 22.3. Items That Must Be Addressed for Real Production

The example provides the right flow at the **security model** level, but does not automatically solve all production hardening:

- **Cross-pod single-flight:** when multiple pods miss on the same key, multiple AS calls still occur. Explicit rate/limits or coordination are needed.
- **Invalidation race:** an active response returned before revocation can be written after the event. Versioned tombstones/fencing are needed if the SLA requires it.
- **L1 cache:** the example uses Redis L2 only and adds no L1; if added, preserve the absolute deadline.
- **Issuer/caller contract:** different RSs with distinct audiences/callers must have **separate beans and cache namespaces**, never sharing Orders policy.
- **HTTP timeouts/TLS:** the delegate needs realistic client configuration, TLS trust, 429/503 retry budgets, and credential rotation.
- **Redis size/keys:** the code caps long input tokens and signed value size on read, but key count/quotas/maxmemory/eviction config, JSON validation, and monitoring are still required.
- **Time overflow/clock health:** production should validate `exp` within realistic bounds before `Instant.plus`/`toEpochMilli`; reject malformed epochs. Unlisted exceptions could occur under extreme configurations.
- **Serialization MAC:** protects data against Redis modification but does not replace Redis ACLs or solve replay before the deadline.
- **Cache error semantics:** if serialization/MAC fails, fail closed or use the AS result under controlled application error handling; do not treat that error as “token expired.”
- **Sensitive data at rest:** MAC does not encrypt subject/client ID; if Redis/backup contents need confidentiality, use encryption/authenticated encryption and dedicated key management.

### 22.4. Concurrent Cache Fill During Revocation

Even the code above can still do this:
- AS returns active before revocation.
- AS revocation and Redis invalidation run.
- The old thread writes the active value back after invalidation.

The example **must not claim to meet an instant revoke SLA**. Tighter guarantees require AS/broker design for strong-consistent introspection, monotonic state versions + tombstones, or near-zero TTLs for risky endpoints.

## 23. Spring Security Bean Wiring and Filter Chain

For a custom `OpaqueTokenIntrospector` to take effect, register the bean properly and wire it into Orders’ `SecurityFilterChain`.

### 23.1. AS-Backed Delegate

Spring Security 6.x versions may provide a `NimbusOpaqueTokenIntrospector` constructor accepting URI/client-id/client-secret, though some versions change/deprecate implementations. Check the Javadoc of **the exact project version in use**.

```java
import java.time.Clock;
import java.time.Duration;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OrdersIntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector ordersIntrospector(
            StringRedisTemplate redis,
            ObjectMapper mapper,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String callerId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String callerSecret,
            @Value("${ORDERS_CACHE_KEY_HMAC_BASE64}")
            String keyB64,
            @Value("${ORDERS_CACHE_VALUE_MAC_BASE64}")
            String valueB64) {

        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(
                introspectionUri, callerId, callerSecret);

        byte[] keySecret =
            java.util.Base64.getDecoder().decode(keyB64);
        byte[] valueSecret =
            java.util.Base64.getDecoder().decode(valueB64);

        return new SharedRedisOrdersIntrospector(
            delegate, redis, mapper, Clock.systemUTC(),
            "https://auth.example.test",
            callerId,
            "orders-api",
            "orders-v7",
            Duration.ofSeconds(5),
            Duration.ofSeconds(1),
            keySecret,
            valueSecret);
    }
}
```

**Secrets:** provisioned via a secret manager, with sufficient entropy, purpose-separated, and tested key rotation. `callerSecret` is for RS→AS authentication; never reuse it as a cache HMAC/MAC key.

### 23.2. The Filter Chain Must Use the Right Bean

```java
@Bean
SecurityFilterChain ordersApi(
        HttpSecurity http,
        OpaqueTokenIntrospector ordersIntrospector)
        throws Exception {

    return http
        .securityMatcher("/api/orders/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque ->
                opaque.introspector(ordersIntrospector)))
        .build();
}
```

This is a method in a Spring configuration class with imports `HttpSecurity`, `SecurityFilterChain`, `HttpMethod`. If there are multiple `OpaqueTokenIntrospector` beans, use `@Qualifier`; if there are multiple `SecurityFilterChain`s, check ordering/matchers and default-deny. Do not let a broad `permitAll` chain match before protected routes.

### 23.3. Auto-Configuration May Back Off

When an application declares a custom `OpaqueTokenIntrospector` bean, Spring Boot may not create the default bean of the same type. Do not inject `OpaqueTokenIntrospector` itself into the custom bean’s constructor without distinguishing the delegate; that risks circular dependencies. Construct the delegate explicitly as shown and **integration-test real AS HTTP calls**.

### 23.4. Do Not Share an Orders Bean with Billing

Billing has a different caller/audience/policy/binding; it must have its own `BillingIntrospector`. **Do not** mutate Orders wrapper’s `expectedAudience` from an HTTP header per request—that is neither thread-safe nor free of SSRF/token-routing risk.

## 24. AS Caller Authorization and Centralized Broker

There is an advanced option: a **central introspection service** acting as a broker with AS access and its own cache. Treat it as an **Authorization Server-adjacent trusted component**, not a plain Redis proxy.

### 24.1. Broker Identifies the Caller Before Accepting the Token

```text
Caller Orders (mTLS authenticated)
    -> Broker sees verified caller=orders-rs
    -> Broker checks allowed aud=orders-api, token type
    -> Broker calls AS using permitted credential
    -> Broker limits metadata projection to Orders policy
    -> Broker caches by caller+audience+policy+HMAC(T)
    -> Broker returns scoped verified evidence

Caller Billing:
    -> Different caller identity + audience + projection.
    -> Never read Orders cached principal directly.
```

### 24.2. Can a Broker Cache Share Raw Verification?

Only when there is a **formal proof** that the AS grant, active verdict, issuer, audience, and metadata projection are **identical and authorized** for the callers in that group, and the broker still enforces caller-specific authorization before returning data. This is rarely worth assuming implicitly; the default is **cache per security context**.

### 24.3. Broker Availability and Blast Radius

A broker becomes a central point:
- an outage can impact all RSs;
- key compromise allows tampering with cached authentication state across multiple services;
- a caller ACL bug can leak identity metadata;
- token spraying/timeouts/retry storms in one service can degrade other services.

You must have mTLS identity, AS authorization, per-caller quotas, circuit breakers, HA, auditing, no-token-logs, incident rotation, and fail-closed behavior.

## 25. Failure Taxonomy for Shared Cache and Authorization Server

A shared Redis cache is an **optimization**, not a token authority. When it fails, the system must still rely on the AS; when the AS also fails, it must not grant access on its own.

| Condition | Fresh token verdict available? | Safe decision |
| --- | --- | --- |
| Redis hit, valid MAC/namespace/deadline | Fresh evidence within TTL | Continue authz and proof checks |
| Redis miss | Not yet | Call AS introspection |
| Redis timeout, AS reachable | Not yet | Call AS directly within deadline |
| Redis timeout, AS timeout | No | Fail closed |
| Invalid Redis value MAC | Not from cache | Reject entry, call AS, and alert |
| Redis record policy v7 on RS v8 | Not under current policy | Ignore/revalidate |
| AS `active:false` | Verified inactive | Do not create principal |
| AS `active:true` with valid issuer/audience/exp | Candidate active | Validate then cache if TTL allows |
| AS HTTP 401 due to wrong caller secret | No | Alert misconfiguration; do not treat as inactive |
| AS HTTP 429/503 | Verification unavailable | Fail closed; do not fabricate negative verdict |
| Domain tenant deny | Token may be active | 403/404 per object authorization |

### 25.1. 401 vs 403 vs Outage

- Missing/expired/revoked token: typically HTTP **401** per RFC 6750.
- Active token with matching audience but missing scope: typically HTTP **403**/`insufficient_scope`.
- Ownership/tenant mismatch: 403 or 404 per API data-disclosure policy.
- AS unavailable: the RS **cannot verify** fresh tokens; a temporary response like 503 may be appropriate once exception handling is designed.

**Do not claim Spring Security automatically maps every exception from an HTTP introspector to 503.** Test actual exception translation; regardless of status code, business handlers must not run without authentication evidence.

### 25.2. Cache Integrity Errors Differ from Normal Cache Misses

MAC mismatches, malformed JSON, mixed schemas, and wrong contexts must all trigger metrics/alerts. You can discard the corrupted entry and **re-introspect at the AS**; never silently trust a cached payload. Do not log raw cache payloads because they may contain subject/client metadata.

## 26. Single-Flight and Token Spraying Across Pods

When a Redis entry expires, multiple pods can simultaneously miss and call the AS:

```text
100 requests with token T
10 Orders pods
Redis L2 cold

Without coordination: up to 100 AS calls during a burst.
Local single-flight: potentially up to 10 AS calls (one per pod).
Cross-pod coordination: could reduce further, at added complexity.
```

### 26.1. Local Single-Flight

You can use `Caffeine Cache.get(key, loader)` or an in-flight future map with expiry/bounds per pod to coalesce requests for the same key. It **does not** guarantee only one AS call across the entire Redis cluster.

### 26.2. Distributed Lock/Lease Is Not a Security Verdict

Redis `SET lock NX PX` can be used to coalesce refreshes, but you must handle:
- owner crash, lock TTL expiry, follower deadline;
- a stale owner still calling `SET` after its lease was superseded;
- token revocation/invalidation while the owner is introspecting;
- duplicate AS calls when the lock service fails;
- fencing/generation, bounded wait, and retries.

**Not holding a lock does not mean the token is active.** If waiting for a fresh entry fails, each RS can introspect on its own within budget; if unable to verify, fail closed.

### 26.3. Token Spraying Still Defeats Hit Ratio

An attacker sending 10,000 distinct random opaque strings → 10,000 keys → same-key single-flight is ineffective. You need `Authorization` size limits, pre-auth admission/rate limits, AS per-caller quotas, max in-flight caps, bounded retries, Redis size/memory limits, and overload protection.

### 26.4. Fair-Share

Orders traffic must not exhaust AS introspection capacity for Billing/Reports. The AS/broker can enforce caller quotas/fairness; each RS has its own deadline. Do not try “increasing cache TTL indefinitely to fight overload,” as that extends revoked-token exposure.

## 27. Redis Security, Environments, and Operations

### 27.1. Per-Resource-Server ACLs

```text
orders-rs:
  permitted key patterns: oauth2:itx:active:orders:*
  read/write only within permitted namespace

billing-rs:
  permitted key patterns: oauth2:itx:active:billing:*
  no Orders keys

reports-rs:
  permitted key patterns: oauth2:itx:active:reports:*
  no Billing/Orders keys
```

**Policy example**, not a preconfigured Redis ACL syntax. If the key namespace is HMAC-encoded as in Section 22’s code, design compatible actual prefixes/ACLs and test them. Do not use a shared `default` Redis account across all RSs.

### 27.2. Minimum Controls

- TLS for Redis clients/replication, ACLs, and network policy/mesh.
- Secrets managed via vault, rotation, and per-environment keys.
- Cache values verified with a MAC; if confidentiality is required, add encryption and backup protection.
- Reasonable TTL/maxmemory/eviction/size quotas per RS.
- Restrict `FLUSHALL`/`CONFIG`/`EVAL`/admin commands based on actual need.
- Prevent one RS from writing to another RS’s namespace.
- Audit policy/credential changes and suspected cross-service access.
- Data retention, Redis persistence/backups, and snapshot handling aligned with PII policy.

### 27.3. Early Cache Eviction Must Not Fail Open

When Redis `maxmemory` evicts an entry early, the next request must **introspect the AS**, not “treat it as active because the cache usually has this token.”

### 27.4. MAC Does Not Encrypt the Value

`sub` and `client_id` remain visible inside the Base64URL-encoded signed payload (only encoded, not encrypted). If they are sensitive PII, you need **authenticated encryption**/encrypted storage, access control, and dedicated retention. Never confuse Base64 with encryption.

### 27.5. Isolate Production and Staging

Do not share Redis namespaces or HMAC/MAC keys across prod/staging/dev. A test AS can mint synthetic tokens; a cache key colliding across the wrong trust context can leak test verdicts into production.

## 28. Multi-Region and Cross-Region Failover

Suppose Orders runs in Singapore and Frankfurt; each region has a local L1, a Redis L2 or replicated cache, and the AS has read replicas.

### 28.1. Absolute Timestamps Travel with the Entry

Even if an entry is created in Singapore at 10:00:00 and replicated to Frankfurt at 10:00:04, `cacheUntil=10:00:05` **must not change** to 10:00:09. Each region must check its clock, `exp`, and time margin.

### 28.2. Cross-Region Revocation Enforcement

```text
t0: revoke committed at AS primary
t1: AS replica Singapore sees revoked
t2: AS replica Frankfurt sees revoked
t3: Redis/L1 Singapore no longer serves active
t4: Redis/L1 Frankfurt no longer serves active

Measured global revoke enforcement lag:
  max(t3, t4) - t0, with tests in every region.
```

**Do not use regional averages to claim all RSs have revoked.** For sensitive resources, track max/outliers and partial failures.

### 28.3. Redis Failover/Restore

An old Redis backup can reintroduce `active:true` after a purge. When restoring a cache:
- enforce absolute deadlines and reject stale entries;
- verify schema/policy/MAC/issuer/caller;
- prefer flushing cached positive states unless freshness is guaranteed;
- never use a cache backup as a source of truth instead of the AS.

### 28.4. Stale Read Replicas at the AS

The Redis cache expires, yet an AS replica still returns stale active → the RS may cache it again. This is an **AS consistency issue**, not solved by L2 invalidation alone. You need authoritative revocation reads, versioning/fencing, or a measured TTL/availability policy trade-off.

## 29. Observability: Performance Alongside Revocation Correctness

A dashboard with a high cache hit ratio can still hide **stale actives**. You must monitor both speed and correctness together.

| Suggested metric | Safe labels | Purpose |
| --- | --- | --- |
| `oauth_introspection_cache_access_total` | service, tier, outcome | L1/L2 hits, misses, invalids |
| `oauth_introspection_cache_duration_seconds` | service, tier | Redis/L1 latency |
| `oauth_introspection_http_requests_total` | AS alias, caller alias, outcome | AS QPS, errors |
| `oauth_introspection_http_duration_seconds` | service, AS alias | p50/p95/p99 |
| `oauth_introspection_cache_mac_reject_total` | service, policy version | Corrupt/tampered evidence |
| `oauth_introspection_cache_context_reject_total` | service, reason enum | Wrong issuer/caller/audience |
| `oauth_introspection_stale_entry_total` | service, tier | Expired/deadline reads |
| `oauth_revocation_enforcement_lag_seconds` | service, region | Commit revoke → all RS deny |
| `oauth_invalidation_delivery_lag_seconds` | region, consumer | Event propagation |
| `oauth_introspection_inflight` | service/AS alias | Load/retry storms |
| `oauth_scope_deny_total` | route group | Authz continues on cache hit |
| `oauth_cache_schema_reject_total` | schema version, service | Version compatibility |

### 29.1. Safe Event Log

```json
{
  "event": "oauth.shared_introspection_cache",
  "resource_server": "orders",
  "cache_tier": "redis-l2",
  "outcome": "stale_entry_rejected",
  "reason": "cache_until_expired",
  "issuer_alias": "as-primary",
  "policy_version": "orders-v7",
  "request_id": "req-482"
}
```

Never use raw tokens, HMAC fingerprints, `sub`, `jti`, DPoP `jti`, email, tenant ID, or full Redis keys as metric labels; they create correlation/privacy risks and high cardinality.

### 29.2. AS Audits See Only Misses

If a token is used 100 times with 99 cache hits, the AS sees only one introspection. RS security audits should record the evidence type (`fresh_as` or `shared_cache_hit`), policy, and outcome using safe fields.

### 29.3. Metrics Should Have Owners and SLOs

- RS platform owner: latency/cache availability.
- AS owner: caller authentication, introspection QPS, replica consistency.
- Security owner: revocation lag, unauthorized cross-context reads, key rotation.
- Domain owner: scope/tenant/object policy.

A good performance metric does not compensate for an unmet security condition.

## 30. Unit Testing: TTL and Context Isolation

### 30.1. Simple TTL Function

```java
import java.time.Duration;
import java.time.Instant;

static Duration maxPositiveTtl(
        Instant now,
        Instant exp,
        Duration rsMax,
        Duration asMax,
        Duration riskMax,
        Duration margin) {

    if (now == null || exp == null
            || rsMax == null || asMax == null
            || riskMax == null || margin == null
            || rsMax.isNegative() || asMax.isNegative()
            || riskMax.isNegative() || margin.isNegative()) {
        throw new IllegalArgumentException("Invalid TTL policy");
    }

    Duration remaining =
        Duration.between(now.plus(margin), exp);
    if (remaining.isNegative() || remaining.isZero()) {
        return Duration.ZERO;
    }

    Duration ttl = rsMax.compareTo(asMax) <= 0
        ? rsMax : asMax;
    ttl = ttl.compareTo(riskMax) <= 0 ? ttl : riskMax;
    return ttl.compareTo(remaining) <= 0
        ? ttl : remaining;
}
```

If the AS does not publish a specific TTL, **do not invent one**; in a real application you can refactor it into an `Optional` AS limit and compute from the remaining bounds.

### 30.2. JUnit Boundary Tests

```java
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class SharedIntrospectionTtlTest {
    private static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");

    @Test
    void riskTtlCapsExpiryAndRs() {
        assertEquals(Duration.ofSeconds(3),
            maxPositiveTtl(
                NOW, NOW.plusSeconds(8),
                Duration.ofSeconds(5),
                Duration.ofSeconds(10),
                Duration.ofSeconds(3),
                Duration.ofSeconds(1)));
    }

    @Test
    void nearExpiryCapsTtl() {
        assertEquals(Duration.ofSeconds(1),
            maxPositiveTtl(
                NOW, NOW.plusSeconds(2),
                Duration.ofSeconds(30),
                Duration.ofSeconds(30),
                Duration.ofSeconds(30),
                Duration.ofSeconds(1)));
    }

    @Test
    void expiryBoundaryNeverCaches() {
        assertEquals(Duration.ZERO,
            maxPositiveTtl(
                NOW, NOW,
                Duration.ofSeconds(5),
                Duration.ofSeconds(5),
                Duration.ofSeconds(5),
                Duration.ofSeconds(1)));
    }

    @Test
    void zeroRiskTtlDisablesPositiveCache() {
        assertEquals(Duration.ZERO,
            maxPositiveTtl(
                NOW, NOW.plusSeconds(300),
                Duration.ofSeconds(5),
                Duration.ofSeconds(5),
                Duration.ZERO,
                Duration.ofSeconds(1)));
    }
}
```

This is **illustrative test code**; you need to place the utility/imports in the project and run CI; it does not claim to have compiled at STEP 4.

### 30.3. Context-Scoped HMAC Key Test

```text
Given same opaque token T:
  Orders issuer A, caller orders-rs, audience orders-api, policy v7 -> K1
  Billing issuer A, caller billing-rs, audience billing-api, v12 -> K2
  Orders issuer B, caller orders-rs, audience orders-api, v7 -> K3
  Orders issuer A, caller orders-rs, audience orders-api, v8 -> K4

Expect:
  K1, K2, K3, K4 are distinct with overwhelming probability.
  All Orders pods with same trusted config derive K1.
  None of K1..K4 contains the raw bearer token.
```

### 30.4. Signed Value Tests

- Valid MAC, context, deadline, and schema → hit.
- Modify `scope` or `audience` in JSON without re-signing → MAC mismatch, miss then AS.
- Replay cached value past `cacheUntil` → reject even if MAC is valid.
- Place Orders’ signed entry into Billing’s namespace → context mismatch.
- MAC key rotation → old entries are not accepted unconditionally.
- User sends `X-Issuer` → key namespace does not change based on the header.

## 31. Integration Tests: Two Orders Pods Sharing One Redis

Unit tests alone do not prove Redis, the AS HTTP client, and the Spring Security filter chain work properly. Use Testcontainers Redis, WireMock/MockWebServer, or an isolated test AS.

### 31.1. Test Setup

```text
AS test:
    token T active=true
    iss=https://auth.example.test
    aud=[orders-api], scope=orders:read
    exp=2030-01-01T00:10:00Z

Orders instance A:
    issuer AS-A, caller orders-rs, aud orders-api, policy v7

Orders instance B:
    same verified contract as A

Billing instance C:
    caller billing-rs, aud billing-api, policy v12

Redis test container:
    shared infrastructure, per-RS namespaces and access controls

Clock:
    fixed/controllable UTC with predictable deadlines
```

### 31.2. Same Resource Server, Valid Cache Hit

1. Pod A receives token T and calls the AS; the AS observes one introspection.
2. A writes signed `CachedActive` to Redis with an absolute `cacheUntil`.
3. Pod B receives **the same T** within TTL; reads Redis, verifies MAC/context/deadline, and creates the principal. The AS needs no additional call for B.
4. B still executes `hasAuthority("SCOPE_orders:read")` and order/tenant ownership policy.
5. Advance the clock past the deadline; B must not serve cached active and must re-introspect.
6. AS returns `active:false` after revocation; B rejects and does not positive-cache.

### 31.3. Two Different Resource Servers Do Not Share Verdicts

Billing receives T which has `aud=orders-api`:
- Billing derives a different context key from Orders, despite the same token string.
- Billing cannot read Orders’ `CachedActive` due to Redis ACLs.
- Billing calls the AS as caller `billing-rs` if trust routing allows.
- If the AS returns active true but `aud` does not contain `billing-api`, Billing rejects.
- Billing does not copy `SCOPE_orders:read` or `sub` metadata restricted by the AS to Orders.

### 31.4. Testing AS Caller Authorization

The AS HTTP stub must distinguish identities:
- `orders-rs` is authorized to introspect Orders tokens.
- `billing-rs` is authorized to introspect Billing tokens.
- Wrong caller credential → HTTP 401, not an inactive token verdict.
- Unauthorized caller asking about another token → HTTP 403/filtered response per AS policy, no metadata leak.
- Raw token and caller secret never appear in request URLs/logs/proxy traces.

### 31.5. Testing Cache Tampering and Rollback

- Modify `audience`/`scope` of cached JSON without re-signing → MAC reject.
- Replay signed value past `cacheUntil` → expired, AS lookup.
- Place Orders signed value into Billing context → context reject.
- Redis restore of an old backup → expired/schema/policy-invalid entries are rejected; revocations still within TTL must be handled per incident policy.
- Policy v7→v8 → different key and validation context.
- L1 receives value from L2 near deadline → does not reset TTL.
- Cache miss with AS down → fail closed.
- Redis down with AS reachable → fresh AS introspection within deadline.

### 31.6. MockMvc Through the Bearer Filter

```java
// PSEUDOCODE: cần MockMvc bật Spring Security filters,
// AS stub, Redis test container và Orders domain fixtures.

mockMvc.perform(get("/api/orders/123"))
    .andExpect(status().isUnauthorized());

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-read-token"))
    .andExpect(status().isOk());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-read-token"))
    .andExpect(status().isForbidden());

mockMvc.perform(get("/api/orders/other-tenant-order")
        .header("Authorization", "Bearer synthetic-read-token"))
    .andExpect(status().isForbidden());
```

**Do not treat a single HTTP 403 as proof of a scope check.** POST could 403 due to CSRF (if enabled), ownership, or another security chain. To test missing write scope, keep the token active, audience/expiry valid, CSRF policy appropriate, and ensure business fixtures do not block earlier. `@WithMockUser` can bypass bearer introspection, so real tests with an `Authorization` header are required.

## 32. Test Matrix of 80 Cross-Resource-Server Cache Scenarios

Each row is a **test requirement**, not an already-executed test. Every ID should be mapped to unit/integration/chaos tests with test evidence stored in CI.

| # | Scenario | Expectation |
| ---: | --- | --- |
| 1 | Orders pods A/B with same issuer/caller/audience/policy | May share active evidence |
| 2 | Pod A caches T, pod B reads within TTL | B hits cache without calling AS |
| 3 | Pod B has different policy version | Different cache key/context |
| 4 | Pod B has different AS caller identity | Different cache key/context |
| 5 | Orders and Billing same AS, different audience | No principal sharing |
| 6 | Orders and Reports different scope policy | Do not copy authorities |
| 7 | Same opaque token string across issuers A/B | No cross-issuer hit |
| 8 | Active token with only `aud=billing-api` sent to Orders | Orders rejects |
| 9 | Multi-audience token containing Orders | Accept only if AS–RS contract allows |
| 10 | Token scope `orders:read` | Only `SCOPE_orders:read` |
| 11 | Token scope `orders:reader` | Does not match `orders:read` |
| 12 | Token scope `payroll:admin` at Orders | Do not add Payroll permissions |
| 13 | Delegate returns `ROLE_ADMIN` outside allowlist | Do not copy |
| 14 | Token has right scope but different tenant | Object/tenant policy denies |
| 15 | Token has right scope but different owner | Domain authorization denies |
| 16 | AS HTTP 200, `active:true` valid schema | Candidate for positive cache |
| 17 | AS HTTP 200, `active:false` | Do not positive-cache |
| 18 | AS HTTP 200 missing `active` | Reject |
| 19 | AS `active:"true"` as String | Schema reject |
| 20 | AS malformed JSON | Do not create active entry |
| 21 | AS HTTP 401 due to wrong caller secret | Alert; do not assume token inactive |
| 22 | AS HTTP 403 due to unauthorized caller | Do not leak token metadata |
| 23 | AS HTTP 429 | Verification unavailable |
| 24 | AS HTTP 503/timeout | Fail closed |
| 25 | Wrong AS TLS hostname | Reject connection |
| 26 | AS redirect to unknown host | Do not exfiltrate token/secret |
| 27 | Token issuer differs from trusted issuer | Reject |
| 28 | `iss` missing when contract requires it | Reject |
| 29 | `aud` missing when contract requires it | Reject |
| 30 | `exp` missing under Orders contract | Reject/no-cache per policy |
| 31 | `exp` in Unix seconds | Compute TTL accurately |
| 32 | `exp` interpreted as milliseconds | Test fails to catch the bug |
| 33 | `exp` equals now | Reject |
| 34 | `exp` before now | Reject |
| 35 | `exp` 8s left, margin 1s, risk 3s | Max TTL 3s |
| 36 | `exp` 2s left, margin 1s | Max TTL 1s |
| 37 | Redis still has entry but `cacheUntil` passed | Do not use stale entry |
| 38 | Token `exp` passed while Redis TTL remains | Do not use |
| 39 | L2 entry has 1s left and L1 inserts | L1 TTL does not reset to 5s |
| 40 | Continuous cache reads | No sliding expiration |
| 41 | Redis key contains raw bearer | Privacy test fails |
| 42 | Valid HMAC secret, same context | Stable key within RS |
| 43 | Invalid HMAC key length | Startup/key derivation rejects |
| 44 | HMAC fingerprint used as metric label | Privacy/cardinality test fails |
| 45 | Value contains unnecessary full AS PII | Projection test fails |
| 46 | JSON `scope` altered without re-signing | MAC rejects |
| 47 | JSON `audience` altered without re-signing | MAC rejects |
| 48 | Valid MAC but old policy version | Context rejects |
| 49 | Signed entry replayed after deadline | Reject/miss |
| 50 | Unsupported schema version | Reject/miss |
| 51 | Orders Redis ACL reads Billing keyspace | Access denied |
| 52 | Billing Redis ACL writes Orders keyspace | Access denied |
| 53 | Multiple RSs share a full-access Redis user | Security review fails |
| 54 | Untrusted Redis TLS | Reject |
| 55 | Redis down, AS reachable | Introspect AS |
| 56 | Redis down, AS also down | Fail closed |
| 57 | Redis write fails after AS active | Current request follows AS verdict and policy |
| 58 | Redis `maxmemory` eviction | Miss/AS lookup, no fail-open |
| 59 | 100 requests for same T in one pod | Local single-flight reduces AS calls |
| 60 | 100 requests for T across multiple pods | Measure duplicate cross-pod AS calls |
| 61 | 10,000 unique random tokens | Rate/concurrency limits |
| 62 | Repeated `active:false` retries | Test amplification prevention |
| 63 | Token revoked immediately after cached active | Revoke lag within SLA |
| 64 | Stale AS replica after revocation | Test detects stale active |
| 65 | Invalidation event lost | TTL still bounds exposure |
| 66 | Revocation event received twice | Idempotent invalidation |
| 67 | Delayed AS active response written after revoke | Test detects stale-fill race |
| 68 | Redis restore of stale positive snapshot | Reject/purge per runbook |
| 69 | L1 still active after L2 DEL | L1 deadline still bounds it |
| 70 | One region’s AS replica is slow | Global revoke lag measured across all regions |
| 71 | mTLS-bound token, wrong certificate | Per-request binding rejects |
| 72 | mTLS-bound token, missing certificate | Bound route rejects |
| 73 | DPoP-bound token, missing proof | Reject |
| 74 | DPoP wrong `ath` | Reject even on cache hit |
| 75 | DPoP `jti` replay across pods | Replay verifier rejects |
| 76 | Spoofed `X-Client-Cert` | Do not trust public header |
| 77 | Spoofed `X-Issuer` used to pick AS | No SSRF/exfiltration |
| 78 | `@WithMockUser` test passes while Bearer path broken | E2E catches the bug |
| 79 | Spring Security/Redis upgrade changes JSON/API | Regression tests detect |
| 80 | Incident purge across all regions | Verify RS deny after revocation |

### 32.1. Must Prove the Right Cause

Unit tests do not prove Redis/AS HTTP/filters. A single HTTP 403 integration test does not prove a scope matcher. A cache-miss chaos test does not prove revoke lag. Classify tests by **layer** and hold other conditions valid when testing one predicate.

### 32.2. Testing Races with Controlled Barriers

```text
1. AS stub chuẩn bị trả active=true, nhưng giữ response pending.
2. AS authoritative store commit revoke T.
3. Redis/L1 nhận invalidation event.
4. Release delayed active=true response từ bước 1.
5. Observe cache SET từ pod cũ.
6. Với design có version/tombstone: stale SET phải bị chặn.
7. Với design TTL-only: test phải ghi nhận residual stale risk.
```

Do not claim “instant revoke” with only Redis DELETE and no handling for stale fill/AS consistency.

## 33. Gherkin: Shared Cache Bounded by Trust Context

```gherkin
Feature: Chia sẻ opaque token introspection cache có phân quyền

  Scenario: Hai Orders pods tái sử dụng cache đúng context
    Given Orders A và B cùng issuer, caller, audience và policy
    And AS xác minh token T active với exp tương lai
    When A introspect T rồi B nhận T trong TTL
    Then B có thể đọc verified active evidence
    And B vẫn kiểm scope, tenant và object authorization

  Scenario: Billing không lấy principal của Orders
    Given Orders đã cache active metadata của token T
    And Billing dùng caller và audience riêng
    When Billing nhận T
    Then Billing không được đọc Orders cached principal
    And Billing phải có token evidence cho billing-api

  Scenario: Cache không dùng lẫn issuer
    Given T nằm trong AS A cache context
    When API trong AS B context gặp cùng T
    Then HMAC context namespace khác nhau
    And API không dùng verdict của A

  Scenario: Deadline không gia hạn khi cache giữa pods
    Given Redis có T với cacheUntil bằng 10:00:05
    And Pod B đọc Redis lúc 10:00:04
    When Pod B lưu vào L1
    Then L1 deadline không muộn hơn 10:00:05
    And request lúc 10:00:06 cần AS evidence mới

  Scenario: Redis value bị giả mạo
    Given Redis có signed active evidence
    And attacker sửa scope nhưng không ký lại MAC
    When Orders đọc entry
    Then MAC validation thất bại
    And Orders không tạo elevated authorities

  Scenario: Redis down, AS vẫn hoạt động
    Given Redis unavailable
    And AS introspection endpoint reachable
    When Orders nhận T
    Then Orders có thể xác minh trực tiếp với AS
    And chỉ token active đúng context mới được cấp principal

  Scenario: AS và Redis đều không khả dụng
    Given Redis cache miss hoặc timeout
    And AS không thể xác minh token
    When client gửi T tới protected API
    Then RS không tạo authenticated principal
    And business handler không chạy

  Scenario: Revoke race phải được kiểm
    Given AS có một active response bị trì hoãn
    And T đã revoked và cache invalidation đã chạy
    When delayed response cố ghi lại cached active
    Then test phải phát hiện stale fill hoặc kiểm fencing
    And hệ thống không hứa instant revoke khi chưa có evidence

  Scenario: DPoP proof sai trên cache hit
    Given AS metadata active của DPoP-bound token đã được cache
    And request mới có DPoP ath sai
    When RS xác minh request
    Then proof verifier vẫn từ chối

  Scenario: Token đúng scope nhưng sai tenant
    Given T cached active có SCOPE_orders:read
    And order thuộc tenant khác
    When client đọc order
    Then domain authorization từ chối

  Scenario: Logs không chứa bearer token
    Given Redis cache dùng HMAC token keys
    When request có cache hit hoặc miss
    Then logs và metrics chỉ chứa safe outcome/context labels
    And không chứa raw token, full principal hay HMAC fingerprint
```

The Gherkin above is a **behavioral specification**, not executable tests until backed by step definitions, an AS stub, Redis harness, clock control, and assertions.

## 34. Case Study: Orders, Billing, Reports, and Multiple Regions

**Illustrative assumptions:**

- AS `https://auth.example.test` supports RFC 7662 introspection and RFC 7009 revocation.
- Orders: 10 pods, `aud=orders-api`, caller `orders-rs`, shared Redis L2 + optional L1.
- Billing: 4 pods, `aud=billing-api`, caller `billing-rs`, mTLS-bound tokens and very short TTL/no-cache per risk policy.
- Reports: `aud=reports-api`, caller `reports-rs`, Client Credentials, separate cache namespace.
- RSs run in Singapore, Frankfurt, Virginia; AS token state is replicated under a consistency contract.

### 34.1. Orders Reduces AS Calls Under Control

An Orders token has `scope=orders:read` and a future `exp`. Pod A introspects and caches for 5 seconds; pod B reads the same entry via L2. B still checks `SCOPE_orders:read`, order ownership, and tenant. **Benefit:** lower QPS/latency; **trade-off:** Redis availability/security, revocation window, and invalidation complexity.

### 34.2. Billing Must Not Use Orders’ Cache

A Billing token has `payments:approve` and `cnf.x5t#S256`. If Billing trusts Orders’ cached active principal, it could bypass AS caller-specific authorization or mTLS proof. Solution: separate namespace + ACL + policy/version and request-level cert validation. A shared Redis cluster is **infrastructure**, not permission federation.

### 34.3. Multi-Audience Tokens Still Need Resource Checks

A token with `aud=[orders-api,reports-api]` may be valid at both RSs if the AS contract permits, yet each RS must still check **actual audience, scopes, caller metadata, and policy**. Never take Orders’ `SCOPE_orders:read` as permission to read Reports. Resource-specific tokens usually reduce blast radius; RFC 8707 provides Resource Indicators.

### 34.4. Revocation and Stale Fill

The AS revokes T and Redis invalidates, yet a pod receives an old active response from an AS replica and writes it back. If the revoke SLA is under 1 second, a 5-second TTL + Redis DEL alone **is insufficient**. You need AS consistency, version/tombstone/fencing, or TTL/no-cache suited to your risk appetite.

### 34.5. Redis Outage Does Not Mean AS Outage

A Redis AZ fails and Orders falls back to the AS. AS QPS spikes and could impact Billing; therefore capacity/quota/concurrency guards must be in place before rollout. When the AS is also unavailable, the RS fails closed; never grant access by default.

### 34.6. Backup Restore Must Not Revive Tokens

An old Redis backup may contain signed positive entries. Absolute deadlines eliminate expired entries, but an entry with remaining TTL for a revoked token can still be stale. Incident runbooks should purge cached actives when freshness evidence is missing; never treat a Redis backup as an authoritative token store.

### 34.7. Acceptance Criteria

- No cross-issuer/RS caller/audience/policy cache hits.
- Minimal cache payload, integrity-protected, proper ACLs.
- Absolute deadline never resets across pods/regions.
- Expired cache + AS outage always fails closed.
- Revoke lag measured in every region and meets the security SLO.
- mTLS/DPoP proof verified on every request.
- AS QPS/p99 improves without increasing unauthorized exposure beyond policy.
- No bearer tokens or caller secrets leaked in Redis/logs/metrics.

## 35. Anti-Patterns to Avoid When Multiple RSs Use a Cache

| Anti-pattern | Consequence | Mitigation |
| --- | --- | --- |
| Single `token → active` key for all RSs | Cross-resource token substitution | Context-scoped cache |
| Redis key containing raw bearer token | Credential leakage | HMAC + trusted namespace |
| Plain SHA-256 of token then logging digest | Cross-service correlation | Dedicated HMAC, never log digest |
| Sharing the same AS caller credentials across all RSs without reason | Metadata overexposure | Per-RS caller/authorization |
| Billing reading cached Orders principal | Caller-specific data leak | Separate ACL/namespace |
| Caching `active:true` without checking `aud` | Wrong audience accepted | Validate audience |
| Checking only scope, omitting issuer | Cross-AS confusion | Trusted issuer routing |
| Copying `ROLE_ADMIN` from another RS’s principal | Privilege escalation | Fresh scoped authority mapping |
| Caching full `Authentication(ALLOW)` | Bypasses tenant/object policy | Cache token evidence only |
| Skipping route/method authorization on L2 hit | Scope bypass | Authorize every request |
| Caching DPoP “proof passed” | Replay bypass | Per-request proof verifier |
| Having `cnf` but skipping cert/proof check | Sender binding downgrade | mTLS/DPoP pipeline |
| Using `X-Issuer` header to choose AS | SSRF/token exfiltration | Trusted registry |
| Using unverified `X-Tenant-ID` as cache trust key | Cache confusion | Separate domain verification |
| Using `expireAfterAccess` to refresh positive verdicts | Stale active extended indefinitely | Fixed absolute deadline |
| Setting L1 TTL to full 5s on L2→L1 read | Evidence extended across hops | Remaining TTL |
| Caching `exp` in milliseconds instead of seconds | Wrong expiry | Boundary tests |
| Caching responses missing `exp` indefinitely | Revocation/expiry risk | No-cache/strict contract |
| Treating HTTP 200 as `active:true` | Inactive token accepted | Parse boolean `active` |
| Turning AS HTTP 503 into `active:true` | Fail-open | Verification unavailable |
| Turning AS HTTP 503 into `active:false` | False inactive/outage masked | Separate errors |
| Skipping authentication when Redis is down | Unauthorized access | AS fallback or fail closed |
| Signed Redis value without checking `cacheUntil` | Old evidence replay | Absolute timestamp validation |
| Using only token-key HMAC without payload integrity protection | Redis writer cache poisoning | MAC/ACL/trust design |
| Giving every RS a Redis admin account | Cross-RS write/read | Per-RS ACL/least privilege |
| Caching AS JSON with unnecessary PII | Metadata privacy leak | Minimal projection |
| L1 retaining entries after L2 purge without bounded TTL | Revoke lag | L1 TTL/invalidation |
| Using only Redis DEL on revoke without handling stale fill | Revoked token gets re-cached | Fencing/AS consistency/TTL |
| Stale AS replica while only lowering Redis TTL | Cache keeps refilling wrong active | Fix AS state consistency |
| Restoring Redis backup and trusting all positive entries | Stale/revoked token resurrection | Purge/revalidate |
| Unbounded token spraying and retries | AS overload | Admission/rate/concurrency limits |
| Treating a Redis lock as proof the token is active | Authentication bypass | Mandatory AS verdict |
| Concluding safety from a single `@WithMockUser` test | Skips Bearer/Redis path | HTTP integration test |
| Testing 403 caused by CSRF and claiming scope denied | Wrong test cause | Isolate authorization predicate |
| Measuring only cache hit ratio | Misses revoke SLA violations | End-to-end security metrics |
| Not versioning schema/policy | Old/new pods misinterpret | Schema and policy namespaces |
| Rotating MAC key and disabling verification to avoid misses | Cache poisoning | Safe rotation/flush |
| Copying Redis cache between prod/staging | Trust/environment confusion | Environment isolation |

### 35.1. Common Thread Across Anti-Patterns

All of them conflate one of these boundaries:
1. **Token status ≠ permission on every RS.**
2. **AS introspection caller ≠ an arbitrary API client.**
3. **Redis cached evidence ≠ authoritative current AS state.**
4. **HMAC cache key ≠ integrity of every value.**
5. **Scope authorization ≠ owner/tenant authorization.**
6. **Cached binding metadata ≠ request proof.**
7. **Performance success ≠ revocation correctness.**

## 36. Runbook for Deploying a Shared Introspection Cache

### 36.1. Before Choosing a Cache

1. List each Resource Server, issuer, introspection caller, audience, and scope policy.
2. Identify which pods **truly share the same security contract**; do not infer this from sharing a Redis cluster.
3. Read the AS–RS contract on caller authorization, metadata projection, token revocation, and caching permission.
4. Choose topology: local, L2 per-RS, or broker with caller isolation.
5. Finalize AS consistency, revoke SLA, expiry/clock margin, and cache TTL.
6. Define token profiles: Bearer-only, mTLS-bound, DPoP-bound; where proof verification runs.
7. Assign owners for cache infrastructure, AS, domain authorization, and incident process.
8. Finalize Redis ACLs, TLS, HMAC key/value MAC key, key rotation, and privacy retention.

### 36.2. During Development

1. Use trusted server config to build the cache context (issuer/caller/audience/profile/policy).
2. HMAC the raw token into the cache key; never log the key/digest.
3. Use an AS-backed `OpaqueTokenIntrospector` as the source checking `active`.
4. Validate fields/schema/issuer/audience/expiry and map scopes via an allowlist.
5. Build a minimal immutable snapshot; sign the value if the threat model requires integrity.
6. Compute absolute `cacheUntil` and Redis remaining TTL, with no sliding refresh.
7. On cache hit, validate MAC/schema/context/`exp`/`cacheUntil`.
8. Cache miss/corruption → AS introspection; AS unavailable → fail closed.
9. Never skip route/method/object policies or sender proofs.
10. Enforce deadlines, rate/concurrency limits, and bounded retries.

### 36.3. Before Production Rollout

1. Unit tests for TTL, epoch units, HMAC context, value integrity, and schema.
2. Redis Testcontainers tests for two pods of the same RS and Billing/Orders isolation.
3. AS HTTP contract tests for `active` true/false, caller 401/403, 429/503, TLS.
4. Spring MockMvc/E2E tests for Bearer filter and 401/403/tenant object policy.
5. Test revoke/invalidation race using deterministic barriers.
6. Test stale AS replicas, multi-region clocks, and L1/L2 deadline preservation.
7. Test Redis down + AS up, both down, write failure, and cache corruption.
8. Test mTLS/DPoP cert/proof mismatch on cache hit.
9. Test token spraying, single-flight, quotas, retry storms, and Redis memory bounds.
10. Verify logs/traces/metrics do not expose tokens, PII, or key material.
11. Measure revoke lag across all RSs/regions with synthetic test tokens.
12. Have a rollback plan to uncached introspection and an AS capacity plan.

### 36.4. Canary

- Enable on one group of Orders pods first.
- Compare `AS calls/sec`, p95/p99, Redis QPS, cache hit/miss, JVM heap.
- Check failure taxonomy so 401/403 never turns into 200.
- Run synthetic revoked/expired/wrong-audience tokens.
- Measure revoke enforcement lag before/after rollout, not just latency.
- As traffic ramps, monitor AS quotas and token spraying.
- Verify all pods share the same policy/keys with no cross-context Redis reads.

### 36.5. Incident: Token/Grant Requires Urgent Revocation

1. Revoke the token/grant at the authoritative AS via RFC 7009 or admin action.
2. Identify the scope of issuer, RS callers, audiences, and affected regions.
3. Invalidate relevant Redis keys/namespaces and L1 instances where a trusted mapping exists.
4. If complete invalidation cannot be proven, consider **disabling the positive cache** or flushing affected namespaces per the security runbook.
5. Verify AS replicas no longer return `active:true` for the revoked token.
6. Test from each RS/region (using appropriate synthetic/test tokens) to prove denial.
7. Never include raw victim bearer tokens in logs, dashboards, chat, or incident tickets.
8. Record timeline: revoke commit, event delivery, cache purge, actual deny per region.
9. Review stale-fill races, retry/caller config, and AS consistency; fix permanently.

### 36.6. Rollback

You can revert to **uncached introspection** if AS capacity suffices, keeping scope/audience/issuer/expiry validation intact. If HMAC/MAC key rotation or policy version changes, flush/separate the old cache; never disable MAC checks “to reduce misses.” Never roll back to old code that fails open on AS timeout.

## 37. Checklist Before Considering a Shared Cache Safe Enough

### AS and Introspection Contract

- [ ] Each RS has an explicit trusted issuer/AS endpoint.
- [ ] The introspection caller is authenticated and authorized by the AS.
- [ ] Caller-specific metadata projections are not transferred to another RS via cache.
- [ ] `active` must be boolean `true` to create positive evidence.
- [ ] `iss`/`aud`/`exp`/`scope` are validated per contract; missing fields never imply full access.
- [ ] AS replica/state consistency and revocation SLA are defined.

### Cache Topology and Isolation

- [ ] **Same-RS replicas** and **different RSs** are distinguished.
- [ ] No indiscriminate global `token→principal` cache exists.
- [ ] Cache namespace includes issuer/caller/audience/profile/policy.
- [ ] Redis ACLs/service users isolate keyspaces per RS.
- [ ] Prod/staging/dev have independent keys and data.
- [ ] Central broker (if any) authenticates/caller-authorizes and data-minimizes.

### TTL/Integrity/Confidentiality

- [ ] Raw token never appears in cache keys/values.
- [ ] HMAC key secret has sufficient entropy and differs from the AS caller password.
- [ ] Redis value MAC/ACLs match the threat model.
- [ ] Cache payload is minimal with no full AS PII.
- [ ] `cacheUntil` is an absolute deadline, never reset across L1/L2.
- [ ] TTL never exceeds `exp`, AS/RS/risk limits, or clock margin.
- [ ] Redis expiration is not trusted in place of an absolute deadline guard.
- [ ] MAC/schema/policy/context mismatch never produces an authenticated principal.
- [ ] Key rotation/policy rollout has an invalidation plan.
- [ ] Backup restore never restores stale authenticated state.

### Authorization and Sender Binding

- [ ] Cached `active:true` does not replace route/method scope checks.
- [ ] Scopes are mapped from AS-granted scopes; roles outside the RS are never copied.
- [ ] Tenant/owner/object authorization still executes.
- [ ] mTLS/DPoP proof is verified on **every request** per profile.
- [ ] Multi-audience tokens follow an AS–RS contract and do not auto-share permissions.
- [ ] Unknown/inactive/unavailable states are clearly classified without failing open.

### Resilience/Observability

- [ ] AS HTTP 429/503/timeout never fabricates a verdict.
- [ ] Redis down + AS up has a safe fallback if designed.
- [ ] Redis down + AS down fails closed.
- [ ] Token spraying is rate/concurrency limited.
- [ ] Local vs distributed single-flight scope is accurately described.
- [ ] Lost/delayed invalidation events remain bounded by TTL.
- [ ] Revoke race/stale fill is tested or documented as residual risk.
- [ ] Revoke lag is measured end-to-end across all RSs/regions.
- [ ] Logs/metrics/traces contain no raw tokens, `sub`/`jti`, or fingerprint labels.
- [ ] Canary, incident runbook, rollback, and regression tests are in place.

## 38. Self-Check Questions

1. How do opaque tokens differ from JWTs in how an RS verifies status?
2. Is `active:true` enough for a token to be accepted by every RS?
3. Why shouldn’t Orders and Billing share a cached principal despite sharing an AS?
4. At what trust boundaries do “same RS replicas” differ from “different resource servers”?
5. How can the introspection caller affect the metadata returned by the AS?
6. Why can `active:false` arrive with HTTP 200?
7. Are AS HTTP 429/503 responses equivalent to an inactive token?
8. When the AS omits `aud` and the RS requires an audience, how should it be handled?
9. Does scope `orders:read` permit reading every order?
10. From what metadata is `SCOPE_orders:read` derived?
11. If the delegate’s cached principal contains `ROLE_ADMIN` outside policy, should it be kept?
12. Name three cache topologies usable across multiple RSs.
13. When does a centralized introspection broker introduce additional risk?
14. Why is a global cache keyed only by raw token unsafe?
15. What does an HMAC token cache key protect, and what does it not protect?
16. How does a value integrity MAC differ from an HMAC token lookup key?
17. Why can’t Redis ACLs replace AS caller authorization?
18. When is encrypting Redis cache values needed in addition to a MAC?
19. Why should token HMAC fingerprints not be placed in metrics?
20. How does `cacheUntil` differ from `exp`?
21. How is TTL computed when AS=10s, RS=5s, risk=3s, exp remaining=8s, margin=1s?
22. What is wrong if L2 has 1 second left and L1 caches for 5 seconds?
23. Is Redis TTL eviction sufficient in place of checking an absolute deadline?
24. Why shouldn’t sliding expiration be used for active verdicts?
25. If a token is revoked right after cache fill, how long might the RS still accept it?
26. Why might lowering RS TTL not be effective when AS read replicas are stale?
27. How does “stale fill after invalidate” happen?
28. When are a revocation tombstone and monotonic state version needed?
29. Does RFC 7662 require `state_version` on tokens?
30. Why doesn’t Redis DELETE solve every revocation race?
31. Why can a Redis restore resurrect cached positive state?
32. Does local single-flight guarantee cross-pod single-flight?
33. Does a Redis distributed lock by itself prove a token is active?
34. How do you mitigate token-spraying cache misses with unique random tokens?
35. When Redis has an outage but the AS is healthy, what can the RS do?
36. When both Redis and the AS are down, why not issue a synthetic principal?
37. What must an mTLS-bound token compare `cnf.x5t#S256` against?
38. What must be checked for a DPoP proof on a cache hit?
39. Why can’t `introspect(String token)` by itself verify request proof?
40. When an AS caller uses mTLS, does the access token automatically become mTLS-bound?
41. Why shouldn’t a client-sent `X-Issuer` header be used to select the AS?
42. Should a multi-audience token share authorities across two RSs?
43. Does a `@WithMockUser` test prove the Redis introspection cache?
44. Does an HTTP 403 from CSRF prove a wrong scope?
45. Which metrics represent performance, and which represent security correctness?
46. Why is a high cache hit ratio insufficient to consider caching successful?
47. During HMAC/MAC key rotation, how should old entries be handled?
48. How do you measure global revoke lag across three regions?
49. When rolling back cached introspection, how do you preserve security policy?
50. When should you skip caching and introspect the AS on every request?

## 39. Key Takeaways

**Caching across multiple Resource Servers is a trust-boundary problem before it is a performance problem.** Two Orders replicas can share a verified `active:true` if issuer, AS caller, audience, profile, and policy are identical. Orders and Billing **must not arbitrarily share cached principals/authorities** just because they share an issuer or Redis cluster.

Invariants:

- The cache may store `active:true` only after **AS-backed introspection** and context validation; HTTP 200 alone is insufficient.
- Cache keys HMAC the token and **namespace by trust context**; never use raw tokens or client-selected issuers.
- Shared Redis data must be ACL/transport-protected, minimal in payload, and integrity-validated; a MAC does not encrypt PII.
- Evidence TTL is an absolute deadline capped by `exp`/AS/RS/risk policy; L2→L1 must never grant extra time.
- Revocation can leave cached actives stale. You must measure end-to-end lag and account for AS replica consistency, L1/L2, invalidation, and stale-fill races.
- Redis/AS unavailability must never turn into a fabricated authenticated principal. A fresh AS verdict can be used when Redis fails, but expired evidence + AS outage must fail closed.
- Cache hits must still check scope, method, tenant/object policy, and mTLS/DPoP request proof when required by the profile.
- A shared broker must authenticate and authorize each caller, never using a global token-only cache to bypass AS introspection authorization.

Condensed model:

```text
Request Bearer T
    -> trusted RS context (issuer + caller + audience + policy)
    -> HMAC-scoped Redis/L1 positive cache lookup
       -> fresh + integrity/context/exp/deadline valid? use evidence
       -> miss/invalid? AS RFC 7662 introspection
          -> active=true + verified metadata -> cache under bounded TTL
          -> active=false -> reject
          -> AS unavailable -> fail closed
    -> current request sender proof (mTLS/DPoP when required)
    -> Spring scope/route/method authorization
    -> tenant/object/domain policy
    -> protected operation
```

**Good optimization is not caching the most tokens—it is caching just long enough to reduce load without exceeding committed permission and revocation bounds.**

### Standards and References

**OAuth/token standards:**

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, caller authorization, metadata, and cache security considerations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token/grant revocation lifecycle.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, scopes, and grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token handling, `invalid_token`, `insufficient_scope`.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restrictions.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender constraint with certificates.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): binding/proof/`jti` replay prevention.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security recommendations.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): HTTP cache directives, `no-store`, and freshness semantics.

**Spring Security, Redis, and libraries:**

- [Spring Security Reference — Servlet OAuth2 Resource Server, Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, principals, and custom `OpaqueTokenIntrospector`.
- [Spring Security Reference — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): filters, providers, and `Authentication`.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): Spring scope authorities.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): resource server configuration/auto-configuration.
- [Spring Boot Reference — Spring Data Redis](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.redis): Redis connections, TLS, pooling, and configuration properties.
- [Spring Data Redis Reference](https://docs.spring.io/spring-data/redis/reference/): `StringRedisTemplate`, serialization, and Redis integration.
- [Redis Documentation — Access Control Lists](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/): per-user permissions and key patterns.
- [Redis Documentation — EXPIRE](https://redis.io/docs/latest/commands/expire/): key expiration, TTL behavior.
- [Caffeine GitHub](https://github.com/ben-manes/caffeine): local caching, per-key loads, and expiration.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): object authorization risks.

*The tokens, issuers, URIs, Redis keys, HMAC/MAC keys, TTLs, policy versions, Java code, metrics, and test scenarios in this lesson are technical examples. Before real deployment, you must confirm the AS–RS contract, the exact Spring/Redis versions, run integration/chaos/security tests, and perform specialist Content QA at STEP 6. This lesson is STEP 4 authored content and does not replace real test execution or production release.*
