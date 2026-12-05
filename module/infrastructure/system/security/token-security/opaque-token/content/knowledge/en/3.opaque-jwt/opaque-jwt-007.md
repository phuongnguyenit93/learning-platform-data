# When to Choose Opaque Tokens

In an OAuth 2.0 system, **opaque access tokens** are usually a good fit when a team wants the **Authorization Server (AS) to remain the authoritative source deciding token state**, while the **Resource Server (RS)** checks validity through a trusted interface, typically **token introspection**. This choice is useful when the system needs to revoke tokens before expiration, wants to limit metadata exposed directly in the token string, and can operate online verification infrastructure with accounted-for latency and fault tolerance.

**JWT access tokens** are usually more advantageous when many RSs need to verify tokens locally, with low latency and low dependency on the AS on each request. However, checking signatures and expiration does not automatically reflect a revocation command that just occurred at the AS.

This lesson belongs to the **Opaque and JWT** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The goal is to **make evidence-based architectural decisions**: when to choose opaque, when JWT fits better, and if opaque is chosen, how `scope`, `audience`, expiration, revocation, caching, and fault tolerance must be designed.

> **Core principle:** Choose opaque because its *verification and state-control model* fits system requirements; do not choose it just because the token looks short, unreadable, or because you assume opaque is automatically safer than JWT.

## 1. First, clarify what is being compared

An **opaque token** is an access token from which the RS **cannot extract trustworthy metadata directly from the token string itself**. The AS may store a record about the subject, client, scope, audience, expiration, and revocation status. The RS checks this information via the AS or an agreed-upon trusted verification mechanism. An opaque token may be a hard-to-guess random string or have an internal structure that the RS does not interpret.

**JWT (JSON Web Token)** is a structured token format. When JWT is used as an access token and local verification is permitted, the RS reads claims and **verifies the signature along with conditions** such as issuer, audience, expiration, allowed algorithms, matching keys, and token profile. **Decoding the payload** is not equivalent to verification.

The two concepts are not mutually exclusive: a JWT-formatted access token **can also be introspected**, and some systems use multiple token formats for different RSs. In this lesson, the practical comparison is:

- **Option A — Opaque + introspection:** The RS usually queries the AS for token state and metadata, optionally caching results per policy.
- **Option B — JWT + local verification:** The RS usually verifies signatures and claims using configured keys/policies without calling the AS each time. If early revocation visibility is needed, a state mechanism must be added.

### Example of the same access permission

Client calls the API:

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_p8Fs62Gk5mTn...
```

If this is an opaque token, the Orders API must not deduce `sub`, `scope`, or `exp` solely from the string `opq_p8Fs62Gk5mTn...`. It must verify via the AS or a trusted mechanism.

If the access token is a JWT, the RS can read the claims, yet **must only trust and use them after checking signature, algorithm, key, issuer, audience, expiration, and applicable constraints**.

In both cases, the RS must still decide whether that person or application is permitted to view **that specific order `ord-42`**. Token format does not replace business authorization.

## 2. Six questions deciding whether to choose opaque

Before deciding, the design team should answer six questions:

| Design question | Signal favoring opaque | Signal favoring locally verified JWT |
|---|---|---|
| **1. How urgently is early invalidation needed?** | Revoking tokens before `exp` is a frequent requirement, needing state change at the source and RS re-checks within a predefined bound | Acceptable for short-lived access tokens to stay valid until `exp`, or a separate revocation mechanism exists |
| **2. Is online verification permitted?** | RS has reliable connectivity to AS/introspection; latency and availability are acceptable | RS must continue verifying during network partitions, at the edge/offline, or when AS is unreachable |
| **3. How sensitive is the metadata?** | Want to limit exposing claims in the token to the holder, disclosing metadata only to authorized RSs | Claims are minimal and safe for the holder to read, or another protection mechanism exists |
| **4. What are traffic volume and RS count?** | Able to provision operational resources for introspection/cache; want centralized state logic | Very high traffic needing low-cost local checks across many RSs |
| **5. Where do you want complexity to sit?** | Ready to operate AS, state store, introspection, cache, and failure policies | Ready to manage keys, key rotation, signatures, claims, and token profiles at each RS |
| **6. Do access permissions change frequently?** | Want AS to reflect *token state* promptly or update metadata per checking contract | Permissions in the token are fairly stable until expiration; emergency changes use another mechanism |

No single question decides the whole architecture on its own. In particular, “immediate revocation” needs quantification: **revocation at the AS** and **the RS stopping token acceptance** may happen at different times if caching is present.

## 3. Cases where opaque should be prioritized

### 3.1. Early revocation is a critical part of the product

An administrative system may need to invalidate access tokens when:

- An employee leaves or an account is locked.
- A user actively terminates a login session.
- Security detects a leaked token.
- An OAuth Client is disabled.
- Permissions or session state are updated at the AS and the system requires reflecting changes per the checking contract.

With opaque tokens, the AS can record a `revoked` state or remove the token binding. The next introspection can return:

```json
{
  "active": false
}
```

The RS must reject the token when receiving `active: false`. **How fast revocation takes effect** depends on whether the RS introspects immediately or continues using an `active: true` result still in cache.

**Example:** Policy states “a revoked token must stop being usable at the API within at most 15 seconds”. Opaque + introspection can satisfy this **if** the AS updates state promptly, positive cache TTL does not exceed the calculated limit, the RS does not serve stale beyond expiration, and sync latency has been accounted for. Simply picking opaque **does not automatically guarantee** the 15-second mark.

Local JWTs can also meet early revocation requirements if designed with an added revocation list, state checks, session locking, or equivalent mechanism. In that case, JWT's “no state query needed” advantage diminishes; comparisons should evaluate the **complete solution**.

### 3.2. Avoiding spreading metadata inside access tokens

Payloads of **signed-only** JWTs can usually be decoded and read by whoever holds the token. Embedding too much data like email, internal groups, sensitive permissions, or organizational info lets those values appear in clients, proxies, debug environments, or logs if the token leaks.

Opaque tokens let the RS fetch necessary info from the AS over an authenticated channel, for example:

```json
{
  "active": true,
  "sub": "user-123",
  "client_id": "portal-web",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000
}
```

In this model, **the client holding the token cannot read trustworthy metadata directly from the token**, while the AS controls what metadata is returned to the RS. This is a data-exposure reduction benefit, **not whole-system encryption**: the AS must still protect its data store, introspection responses, query permissions, and logs; a stolen bearer token can still be used if not yet invalidated.

If a token needs to carry claims while protecting confidentiality from intermediaries, an encrypted token under an appropriate model can be considered. That is a different design, with its own key-management and implementation costs.

### 3.3. Wanting a centralized source to manage token state

In systems with many apps and APIs, a platform team may want the AS to serve as the central control point for:

- Which client a token was issued to.
- Which session/subject the token belongs to.
- Which resource server the token is permitted to reach.
- Whether the token has expired, been revoked, or been invalidated by a policy.

Resource Servers receive metadata via introspection and implement **the same verification contract**, avoiding scattering token-state logic across many APIs. This is useful when an organization has a centralized identity team and can run a reliable AS.

Even so, **token state** and **business authorization** are two separate concerns. Even when the AS returns `active: true` and `orders:read`, the Orders API still checks permission to view the order against Orders API data. Opaque does not automatically synchronize business permission databases.

### 3.4. Limiting data inside the access token and keeping interpretation at the AS

A reference-style token allows changing internal metadata schemas, revocation workflows, and storage mechanisms without the client needing to know. This helps when client apps are fragmented across many versions or cannot be trusted to handle internal claims.

However, the **introspection contract between AS and RS must remain stable**. If `aud`, `scope`, or `sub` changes meaning between versions without coordination, the RS can make wrong decisions even while the token remains opaque.

## 4. Cases where opaque may not be the right choice

### 4.1. Resource Server must verify when unable to reach the AS

For example, an API running on an edge device, a network-segmented internal system, or a service needing to verify access tokens for extended periods **without an online channel to the AS**.

Introspection-based opaque tokens hit a problem: when cache expires or a token has never been checked, the RS lacks fresh evidence to accept the token. Stretching TTL or allowing stale cache increases the chance of accepting revoked tokens.

Locally verified JWTs may fit better if the RS already holds trusted verification keys and policies checking issuer, audience, and expiration, while the system **accepts the corresponding revocation delay**. JWT does not eliminate infrastructure dependencies completely: key distribution/rotation and policy sync still require operations.

### 4.2. Very low latency and extremely high verification traffic requirements

Introspection usually incurs a network round trip, consuming connections, CPU, throughput, and AS state store capacity. At high API request volumes, without caching or optimization, verification latency can become a bottleneck.

JWT allows the RS to verify locally, generally reducing network dependency on the request path. Note that signature verification still has CPU and key-management costs; “JWT is always faster” is not true for every system. With caching and nearby connectivity, opaque can meet real-world requirements.

### 4.3. AS lacks operational readiness or introspection is not hardened

Choosing opaque when the AS lacks a stable introspection endpoint, RS authentication, load limits, or good monitoring can make every API depend on a single point of failure.

Options include upgrading AS infrastructure, building caching and fault-tolerance plans, or choosing local JWT if requirements fit. Token verification should not depend on an unprotected endpoint lacking an SLA or scalability.

### 4.4. Need to use tokens across multiple independent network regions

Multi-geography systems or multiple independent clusters can struggle to guarantee connectivity and token-store consistency. Opaque remains usable if distributed introspection and revocation synchronization are rigorously engineered, though operational cost rises. When clusters need local verification independent of the network, JWT can have a clearer advantage.

## 5. Comparing security and operational consequences

| Criterion | Opaque + introspection | JWT access token + local verification |
|---|---|---|
| **Trust model** | RS trusts authenticated AS/introspection for status and metadata | RS trusts signature, keys, issuer, audience, and verified claims |
| **Info readable from string** | Not self-describing for RS; contents may be looked up at AS | Signed JWT payload is usually readable; signing does not encrypt |
| **Early revocation** | AS can return `active: false` on a fresh check | Signature verification alone does not detect revocation; requires extra mechanisms |
| **State freshness** | Bounded by introspection/cache timing and AS synchronization | Typically follows claims in token until `exp`, unless checking external state |
| **Verification latency** | May need network round trip; cache reduces cost | Mainly local verification cost, does not necessarily call AS |
| **When AS fails** | Cache misses usually cannot verify; requires fail-closed and error policy | Can verify existing tokens when local keys/policies still apply |
| **Operations** | AS, introspection, state store, caching, timeouts, rate limits | Profile-compliant issuance, signing, key distribution/rotation, claim checks |
| **Token size** | Reference tokens are usually short, though not guaranteed by opaque | JWTs with many claims/signatures can be longer; depends on profile |
| **Record-level authorization** | RS still checks | RS still checks |
| **Bearer token theft prevention** | Not built-in; needs TLS, storage protection, or sender constraint | Not built-in; needs similar measures |

**There is no absolute answer.** If a system uses JWTs yet calls introspection on every request to check revocation, online cost can resemble opaque. If a system uses opaque and caches state for many hours, actual “fast revocation” can fall short of expectations.

## 6. Verification flow once opaque is chosen

Suppose the Orders API receives an opaque access token issued for audience `https://api.example.com/orders`.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Orders API (Resource Server)
    participant K as Introspection Cache
    participant A as Authorization Server
    C->>R: GET /orders/ord-42 + Bearer opaque token
    R->>K: Tìm metadata hợp lệ theo token + ngữ cảnh
    alt Cache hit còn hạn
        K-->>R: Metadata đã xác minh
    else Cache miss/hết hạn
        R->>A: POST /introspect (xác thực RS)
        A-->>R: active + metadata được phép
        R->>K: Cache theo chính sách nếu phù hợp
    end
    R->>R: Kiểm tra active, issuer, aud, scope, exp
    R->>R: Kiểm tra quyền trên ord-42
    R-->>C: Cho phép hoặc từ chối
```

The RS must not blindly accept every token with `active: true`. Necessary checks:

1. **Verification source:** introspection calls the exact configured AS over TLS with RS authenticated; isolate issuer/tenant when multiple trust domains exist.
2. **Status:** accept only `active` as boolean `true`; reject `active: false`.
3. **Audience:** token must target this specific API; a token belonging to the Billing API must not call the Orders API.
4. **Scope:** endpoint `GET /orders/{id}` requires `orders:read`; split scopes and match exactly.
5. **Time constraints:** if metadata has `exp`/`nbf` per contract, handle time units and clock skew properly; cache must not exceed known expiration.
6. **Business permission:** is the identified user or client actually permitted to view `ord-42`?

### Introspection example

```http
POST /introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_p8Fs62Gk5mTn...&token_type_hint=access_token
```

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

This is illustrative data. Under **RFC 7662**, `active` is the core field; other metadata is optional and disclosed by the AS per policy. In real deployments, **the AS–RS contract must require enough fields for the RS to enforce policy**. Without evidence of required audience or scope, the RS must not guess to allow access.

An introspection endpoint may use an RS authentication method other than HTTP Basic, such as mTLS, depending on configuration. Do not put real tokens/credentials in documentation, logs, or URLs; protect both introspection requests and responses.

## 7. Designing revocation and caching: the most critical decision point

Suppose an opaque token has `exp` at 10:30. The AS is requested to revoke the token at **10:02:05**; earlier, the RS introspected and cached `active: true` at **10:02:00** with a **60-second** TTL.

```text
10:02:00   RS introspect token -> active: true
           RS cache đến 10:03:00
10:02:05   AS đánh dấu token bị thu hồi
10:02:15   Request mới tới RS -> cache vẫn còn hạn -> có thể được chấp nhận
10:03:00   Cache hết hạn
10:03:01   RS introspect lại -> active: false -> từ chối
```

In the example, **revocation detection delay is nearly 55 seconds**. The longer the TTL, the wider the risk window, unless there is proactive cache eviction. One must also include state-update delay from the AS to introspection nodes; do not promise hard bounds without operational mechanisms to satisfy them.

### Cache control conditions

- **Bound positive TTL:** one formula when `exp` is returned and trusted is `TTL = max(0, min(TTL_chính_sách, exp - now))`. Do not retain `active: true` past the known token expiration time.
- **Scope cache keys to context:** results can depend on AS, issuer, tenant, the RS/client allowed to introspect, and specific policies. Do not reuse a token's metadata across the wrong audience or tenant.
- **Protect secrets:** cache keys and cache entries are sensitive data; do not put raw bearer tokens into logs. Use an HMAC/secure fingerprint to build appropriate cache keys.
- **Do not turn errors into state:** timeouts, HTTP `5xx`, TLS errors, or RS authentication failures with the AS **do not** mean `active: false`. Distinguish them for proper logging and operational handling.
- **Do not extend TTL on failure:** when cached results expire, allowing stale usage is a **separate risk policy** that must be bounded and controlled; do not enable it by default just to raise uptime.
- **Check permissions at RS:** introspection cache only caches metadata/token state per contract; it does not grant permissions for every business record.

### When revocation requirements are stricter than normal TTL

Techniques suited to scale can be considered:

| Requirement | Implementation approach | What must be verified |
|---|---|---|
| Revocation within seconds | Very short TTL or introspection on every sensitive request | AS capacity, latency, SLA |
| High-traffic system still needing fast revocation | Short cache + cache invalidation events from AS | Latency, lost events, multi-region sync |
| Near-instant revocation at scale | Active state checking combined with distributed invalidation | Consistency, transport, and provable bounds |
| Cannot reach AS for extended periods | Re-evaluate short-lived JWT and accept revocation risk | Revocation delay tolerated by the business |

**Note:** Revoking a **refresh token** through its own mechanism does not necessarily automatically invalidate all already-issued access tokens; check AS policy and token relationships. One cannot deduce access token revocation behavior solely from a UI “logout” action.

## 8. Fault tolerance: choosing opaque means designing for when the AS is unavailable

Because introspection is an online dependency, when the AS fails or transport is disrupted, the RS needs deliberate behavior:

```mermaid
flowchart TD
    A["Yêu cầu API với opaque token"] --> B{"Cache kết quả còn hiệu lực?"}
    B -- Có --> C["Dùng metadata còn hạn; kiểm tra đầy đủ quyền"]
    B -- Không --> D["Gọi AS introspection với timeout"]
    D --> E{"Có kết quả hợp lệ?"}
    E -- "active: true" --> F["Kiểm tra audience, scope, quyền nghiệp vụ"]
    E -- "active: false" --> G["Từ chối token"]
    E -- "AS lỗi/timeout" --> H["Fail closed; trả lỗi dịch vụ phù hợp"]
```

**Fail closed** here means **not permitting the protected action when valid verification evidence is missing**. That does not require every AS failure to return `401`: an invalid token and a failing AS are two different situations. The API can return `503 Service Unavailable` for temporary dependency errors, reserving `401 Unauthorized` for missing/invalid/expired tokens and `403 Forbidden` for certain valid tokens lacking permissions.

To reduce AS impact:

1. Apply reasonable introspection timeouts, bounded retries, and backoff where appropriate; avoid retry storms overloading the AS.
2. Use connection pooling, circuit breakers, concurrency limits, and rate limiting to protect both RS and AS.
3. Consider caching with TTL matched to business risk, with clear cache-miss policies.
4. Monitor introspection error rates, response times, cache hits, timeout probability, and rejection rates.
5. Plan for rotating RS authentication credentials with the AS, updating endpoints, and handling sync incidents.

If the application's SLA demands the RS operate completely independently from the AS for long durations, **locally verified JWTs may be a better fit**, provided the team accepts revocation limits and builds reliable key management.

## 9. Rules for choosing opaque in real-world scenarios

| Context | Suggested choice | Primary rationale and conditions |
|---|---|---|
| HR admin API; locking an account must affect access tokens quickly | **Lean toward opaque** | AS controls state; design TTL/revocation to business targets |
| Service gateway with many untrusted clients, avoiding exposing user info in access tokens | **Lean toward opaque** | Only authenticated RSs read metadata via introspection; still minimize data |
| Internal services with strong IAM team operating AS, moderate API count | **Lean toward opaque** | Centralizes verification/state; control introspection quality |
| Edge/partitioned-network API unable to call AS during verification | **Lean toward local JWT** | No introspection round trip needed; must manage keys and revocation limits |
| Globally distributed services with millions of requests/sec, ultra-low latency | **Consider local JWT** | Reduces network dependency; opaque remains viable if cache/introspection infra meets targets |
| Payment API with very fast revocation requirements and high traffic | **Design and measure before choosing** | Must combine state freshness, performance, monitoring, and per-transaction permissions |
| API issuing short-lived tokens, able to tolerate revocation delay within token lifetime | **Local JWT may suffice** | Cuts online verification cost if other constraints fit |

**Do not use industry labels to make rigid decisions.** “Banking” does not always mean opaque; “microservices” does not always mean JWT. The properties to measure are revocation requirements, connectivity, latency budget, data disclosure level, operational capability, and trust model.

## 10. Architectural decision example from real requirements

A document-management SaaS system has:

- 15 Resource Servers, including file, access-history, admin, and reporting APIs.
- Users can have access permissions emergency-revoked.
- RSs have stable internal connectivity to the AS across two deployment regions.
- Claims about departments, groups, and users should not sit directly in tokens held by clients.
- API p95 targets must include token-verification latency.

### Chosen option: opaque + introspection

**Rationale:** emergency revocation requirement, minimizing metadata distribution, and an already reliable AS platform. The AS issues opaque access tokens per audience; RSs are authorized to introspect using their own credentials.

**Minimal design:**

```text
Client
  |
  | Authorization: Bearer <opaque_access_token>
  v
Resource Server (Documents API)
  |-- Kiểm tra token qua cache còn hạn
  |-- Nếu miss: gọi introspection AS qua TLS + xác thực RS
  |-- Chỉ dùng metadata từ nguồn AS tin cậy
  |-- Kiểm tra active, issuer/tenant, aud, scope, thời hạn
  |-- Kiểm tra ACL trên tài liệu cụ thể
  v
Cho phép truy cập hoặc trả lỗi phù hợp
```

Sample deployment policy, **hypothetical values for analysis only**:

| Parameter | Example value | What to measure/verify |
|---|---|---|
| Access token lifetime | 10 minutes | Fits UX, risk, and refresh flow |
| Positive introspection cache TTL | Max 10 seconds, not exceeding `exp` | Is revocation detected within business limits after accounting for AS sync? |
| Introspection timeout | E.g., 300 ms on internal network | Is it realistic with connection and AS p95/p99? |
| When AS fails and cache expired | Grant no new access; return temporary service error | Impact on SLA and user experience |
| Monitoring | Cache hits, errors, latency, revocation detection time | Can SLOs be verified and incident root causes found? |

Those numbers **are not mandatory OAuth standards**. They must be validated via load testing, AS disconnect testing, and token revocation testing.

### Counter-example: if choosing local JWT

The team could issue 10-minute JWTs and verify locally at each RS. In return, if an account is locked at minute 2, a JWT with a valid signature and `exp` **may continue being accepted** until expiration unless the RS checks other state. For fast revocation, the team needs another checking mechanism, changing the initial latency and operational benefits.

Both options must still check audience, scope, tenant, and specific document ACLs.

## 11. Thinking errors when choosing

| Statement | Issue | Correction |
|---|---|---|
| “Opaque is more secure than JWT in every case.” | Ignores AS outages, long caches, stolen bearer tokens, and business permission checks | Evaluate the **entire verification system** |
| “Opaque allows instantaneous revocation.” | RS may be using cached `active: true` | Quantify revocation SLA and design TTL/invalidation |
| “If opaque cannot be read, nothing leaks.” | Token is still a secret to protect; AS/introspection hold sensitive metadata | TLS, RS authentication, disclosure limits, avoid logging tokens |
| “A JWT with a valid signature can call every API.” | Signature does not prove matching audience, scope, or data permissions | Check claims and authorize per request |
| “Once one RS introspects, every other RS can trust that token.” | Introspection status can depend on AS, audience, and caller permissions | Verify/scope per RS; do not share cache across wrong scopes |
| “If introspection errors, return `active: false`.” | Turns an infrastructure failure into a false conclusion about the token | Distinguish `active: false` from timeouts, `5xx`, and auth errors |
| “Opaque should be cached as long as possible.” | Widens the window accepting revoked tokens | Set TTL by risk, `exp`, and freshness requirements |
| “Scope is enough to decide permissions on every record.” | Scope is an operation range, not a license to access every object | Add ACL/ownership/ABAC at the RS |

## 12. Decision self-check exercises

**Scenario A.** An API runs on a device over an unstable network. The device needs to verify access tokens while disconnected from the AS for up to 30 minutes. Access tokens live only 5 minutes, and the business accepts the corresponding revocation wait time.

**Question:** Lean toward opaque or local JWT? **Suggested answer:** Local JWT fits better if the device holds verification keys and proper checking policies; opaque introspection cannot verify new tokens while the AS is unreachable, absent special mechanisms with their own risks.

**Scenario B.** An admin API needs to revoke tokens within at most 20 seconds. The team picks opaque, yet caches `active: true` for 5 minutes.

**Question:** Does the design meet the requirement? **Suggested answer:** No. A 5-minute cache can hold stale state far too long. Must reduce TTL, add reliable invalidation, or re-verify per policy and measure actual bounds.

**Scenario C.** A Client holds an opaque token issued for the Orders API, while the Billing API introspects and receives `active: true`.

**Question:** Should the Billing API allow it? **Suggested answer:** Must not allow based solely on `active`. Must check `aud` targeting Billing API, required scope, and business permissions. With an Orders API audience, the request is rejected.

**Scenario D.** A system uses JWTs yet has an online revocation-checking service for every request.

**Question:** Is this still a “fully local verification” solution? **Suggested answer:** No. The signature can be verified locally, yet the final decision depends on an online state check; cost, caching, and fault tolerance must be included in the comparison.

## 13. Checklist before finalizing an opaque architecture

- [ ] Clearly state reasons for choosing opaque: revocation, limiting metadata, centralizing state, or specific operational needs.
- [ ] Have a policy bounding **revocation detection time at the RS**, accounting for TTL, AS sync, and event-processing delay.
- [ ] Introspection endpoint has TLS, RS authentication/authorization, and protection against token guessing and traffic abuse.
- [ ] AS provides sufficient metadata for the RS to check `active`, audience, scope, issuer/tenant, and time per contract.
- [ ] RS enforces **business authorization on each resource**, in addition to token verification.
- [ ] Cache does not exceed known `exp`; cache keys isolate AS/tenant/context; raw bearer tokens are not logged.
- [ ] Timeouts, network errors, `5xx`, and AS credential errors have distinct handling, defaulting to deny when valid evidence is missing.
- [ ] Have monitoring and testing for load, AS disconnect, mid-flight revocation, wrong audience, and expired tokens.
- [ ] Compared a locally verified JWT solution against the same requirements to understand costs and limits of both options.

## Remember

**Choose opaque** when needing a **centralized source of token state**, wanting the AS to control what metadata the RS sees, requiring **early revocation**, and having the organizational capacity to operate introspection alongside caching and fault-tolerance mechanisms. **Choose locally verified JWT** when needing independent processing, minimal network latency, or environments that cannot depend on an online AS, provided the system accepts or separately solves early revocation.

Whichever type is chosen, **`active` or a valid signature does not replace audience, scope, and permission checks against the actual resource**. The right decision must be measured against business requirements, not inferred merely from the token's name.

**References:** [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068).
