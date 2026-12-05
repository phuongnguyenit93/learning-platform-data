# Statefulness Differences

> **Chapter:** Opaque and JWT  
> **Topic:** Statefulness differences  
> **Scope:** How an OAuth 2.0 access token is verified, when state changes are observed, and the consequences when a token is revoked, expires, or the authentication system fails.

## 1. What actually is the state of a token?

In an OAuth 2.0 system, an **access token** is presented by a client to a **Resource Server (RS)** to access an API. The **Authorization Server (AS)** is responsible for issuing tokens and managing grant information. When calling a token design *stateful* or *stateless*, one must first ask: **where does the verifier need to look up mutable state to decide whether to allow a request?**

There are at least three different layers of state:

| State layer | Examples | Can it change after the token is issued? |
| --- | --- | --- |
| **Token/grant state** | Token revoked; grant invalidated; account blocked per AS policy | Yes |
| **Facts packaged when issuing the token** | `sub`, `aud`, `scope`, `exp`, issuance time | Immutable for the specific token value already issued |
| **Business state at the RS** | Is the user still a member of the project? Does the order belong to this tenant? | Yes |

The decisive point does not lie in whether the token string is easy to read. An **opaque access token** is usually an unpredictable string used as a *reference* to state managed by the AS. A **JWT access token** is a structured token containing claims protected by a signature (usually JWS), allowing the RS to verify the signature and claims locally if it trusts the AS's keys.

From this arise two common patterns:

- **Opaque reference + introspection:** The RS calls the AS to ask for the token's current state, receives metadata such as `active`, `scope`, `aud`, `exp`, and then decides authorization itself. Verification typically **depends on remote state**.
- **Self-verifying JWT:** The RS checks the signature, issuer, audience, time, and scope from the JWT together with already-available trusted keys/metadata. Token verification on each request may **not need to call the AS**.

However, these are **common implementation patterns**, not rigid definitions of the tokens. A JWT can also be introspected or checked against a denylist; an opaque token can be verified through another mechanism if the design has an appropriate trust contract. **“JWT = stateless, opaque = stateful” is a misleading shorthand.**

## 2. Opaque reference token: state centralized at the Authorization Server

Consider an order management API. The AS issues an access token for the `storefront` application. The value the client holds is only a secret handle:

```text
access_token = 5iP3xV...q7dM    (minh họa; không có claim đọc trực tiếp)
```

The AS manages a record or equivalent mapping with attributes: `client_id`, subject, scope, audience, expiration time, revocation status, and other constraints if any. The RS must not infer permissions from the characters in the handle.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant S as Token State Store
    C->>RS: GET /orders + opaque access token
    RS->>AS: POST /introspect (RS đã xác thực)
    AS->>S: Tra cứu token và trạng thái
    S-->>AS: Scope, audience, expiry, revoked
    AS-->>RS: active: true + metadata được phép
    RS->>RS: Kiểm aud, scope, quyền trên đơn hàng
    RS-->>C: 200 hoặc lỗi truy cập
```

### Why is it called stateful?

With the reference token model, **the verification outcome depends on state that can be modified after issuance**. The AS can mark a token as revoked, update grant status, or apply account policy. The next lookup may return `active: false`, even though the client still sends the exact same old token string.

According to [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html), introspection is a protected HTTP POST in which the RS sends the token so the AS returns information such as:

```json
{
  "active": true,
  "client_id": "storefront",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893495600
}
```

When the token is inactive, the AS typically returns:

```json
{"active": false}
```

In RFC 7662, `active` is a required field; other fields depend on the AS. **HTTP 200 from introspection does not mean the token is valid**: the RS must read `active` and proceed to check the right audience, scope, expiration, as well as business policy. The RFC itself does not require every AS to store tokens in SQL; the AS may use a distributed store, cache, or another suitable lookup structure.

### Does “centralized” mean immediate revocation?

Not necessarily. If every request genuinely queries the AS and the AS retrieves the latest state, revocation can usually be seen on the next check. However, if the RS **caches** introspection responses, the `active: true` information may still be used until the cache expires or is invalidated.

Example:

```text
12:00:00  RS introspect token -> active=true; cache 30 giây
12:00:07  AS đánh dấu token revoked
12:00:08  RS dùng cache cũ -> vẫn có thể chấp nhận token
12:00:30  Cache hết hạn -> introspect lại -> active=false
```

This delay is a result of cache design, not a lack of revocation support at the AS.

## 3. JWT access token: issuance facts packaged inside the token

A JWT access token typically contains claims verifiable with the AS's signature:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "scope": "orders:read",
  "iat": 1893492000,
  "nbf": 1893492000,
  "exp": 1893495600,
  "jti": "2e2c..."
}
```

The payload above is illustrative only, **not a complete JWT**. In a signed JWT, claims are integrity-protected but normally **not encrypted**; anyone holding the JWT can still read the payload. The RS should not treat a JWT as a place to store secret data without a separate protection mechanism.

The RS needs to verify a **valid signature**, the algorithm configured for the issuer, the matching key, trusted `iss`, `aud` intended for the exact API, `exp`/`nbf`, token type, and required claims per contract (for example [RFC 9068](https://www.rfc-editor.org/rfc/rfc9068.html)). Then the RS checks scope and business permissions. The JWT library must enforce trusted configuration: do not let the token decide the algorithm/key or key-fetching URL from untrusted data.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders Resource Server
    participant K as Trusted key cache
    C->>RS: GET /orders + signed JWT access token
    RS->>K: Lấy khóa issuer phù hợp (đã cache)
    K-->>RS: Public key tin cậy
    RS->>RS: Kiểm chữ ký, iss, aud, exp, scope
    RS->>RS: Kiểm quyền trên đơn hàng
    RS-->>C: 200 hoặc lỗi truy cập
```

In this example, each request **does not need to query token state at the AS**. The RS can decide JWT validity based on the token, trusted public key, and current time.

**Consequence of stateless verification:** The AS cannot simply update a `revoked=true` record and expect every RS to automatically know the token has been revoked. If the RS only checks the signature and `exp`, a token with a valid signature will normally still be accepted until expiration, unless there is an additional mechanism updating the RS's decision.

> **Stateless only describes part of the request verification path.** The AS may still store users, grants, refresh tokens, signing keys, login history, and sessions; the RS may still need to read a database for business authorization. It does not mean “the entire system has no state”.

## 4. Direct comparison of the two state-checking approaches

| Question | Opaque reference + introspection | Locally verified JWT |
| --- | --- | --- |
| Where does authorization info live? | AS holds metadata/state; RS receives it via lookup. | Basic claims are locked into the token at issuance. |
| How does RS obtain validity status? | Calls AS or uses unexpired introspection cache. | Checks signature, key, time, and claims; does not necessarily ask AS. |
| Does RS immediately know if AS revokes early? | A new introspection can see it; cache can delay it. | No, if RS only uses stateless verification; requires denylist, introspection, revocation notice, or other policy. |
| Changing scope after issuance? | AS can change state/metadata depending on contract and policy. | Scope in old JWT does not change; requires a new token or an extra state-checking layer. |
| When AS/network has an outage? | Requests without valid cache usually cannot be verified. | Requests can still be verified if trusted keys and needed facts are available. |
| When token expires? | AS returns `active: false`; RS can also check `exp` if present. | RS checks `exp`/time itself, without needing AS. |
| Per-request latency | May incur a round trip to AS; caching reduces cost. | Usually local signature check; key caching reduces network dependency. |
| Operational cost | AS/introspection, token state store, caching, and redundancy. | Key/JWKS management, JWT lifecycle, claim constraints, and revocation strategy. |
| Metadata exposure in token string | Reference token need not reveal claims when inspecting the string. | Signed JWT payload is usually readable even though unmodifiable. |
| Access permission on business objects | RS still must check current permissions. | RS still must check current permissions. |

One should not conclude which model is “absolutely secure” solely from how state is stored. Both systems can achieve security goals with appropriate scope/audience constraints, validity periods, revocation, and error handling.

## 5. What does token revocation change?

Consider an access token issued at 09:00, expiring at 09:30. At 09:05, an administrator locks the account or the user logs out. The system must decide when the token remains valid.

### Case A: opaque reference introspection on every request

```text
09:00  Token được cấp, active=true, exp=09:30
09:05  AS thu hồi access token, active=false
09:06  RS introspect lại -> active=false -> từ chối
```

Visibility of the change lies in the **next state query**. If the AS uses a distributed data store, replication latency or data consistency must also be accounted for; if the RS uses caching, the cache TTL must be added.

### Case B: JWT verifying signature only

```text
09:00  JWT được ký, exp=09:30
09:05  AS vô hiệu hóa phiên hoặc refresh token
09:06  RS vẫn thấy chữ ký hợp lệ, aud đúng, exp chưa tới
09:30  JWT hết hạn -> RS từ chối
```

When the AS invalidates a **refresh token**, it prevents or restricts issuing new access tokens depending on policy, but **does not automatically modify already-signed JWT access tokens**. Old JWTs are rejected before `exp` only when the RS has a mechanism to learn about the revocation decision.

### Case C: JWT with an added denylist or introspection

```text
09:00  JWT được ký, jti=abc123
09:05  AS phát sự kiện thu hồi jti=abc123
09:06  RS nhận sự kiện / tra denylist -> từ chối JWT cũ
```

This restores revocation capability, but the RS has added **state** to the verification path. The JWT is still a JWT; what changed is the **authentication strategy**, not the format.

### Post-revocation exposure window

An approximate model to evaluate how long the system might still accept a revoked token:

```text
Opaque + cache:
  Cửa sổ trạng thái cũ <= TTL cache còn lại
  cộng độ trễ cập nhật/lan truyền của AS nếu có.

JWT chỉ kiểm tại chỗ:
  Cửa sổ trạng thái cũ <= thời gian sống còn lại của JWT
  (giả định không có cơ chế thu hồi khác).

JWT + denylist/phát sự kiện:
  Cửa sổ trạng thái cũ phụ thuộc độ trễ cập nhật denylist,
  thời hạn cache kết quả và tình trạng hệ thống phân phối.
```

These are **architectural estimates**, not absolute guarantees: clock skew, execution time, distributed caches, data failures, and grace period policies can alter the window. When there is a legal or security requirement for “revocation within N seconds”, it must be empirically tested under network failures, caching, and deployment regions.

## 6. Distinguishing token state from user and business state

A crucial point is that **“token is still active” does not mean “the subject is allowed to perform every operation”**.

For example, employee `user-42` holds a token with scope `orders:read` and audience `Orders API`. While the token is still unexpired:

1. An administrator removes the employee from the `finance` group.
2. The employee moves to another tenant.
3. An order's ownership is transferred to someone else.

If the JWT only contains the role, tenant, or scope at issuance time, those claims may be **stale** until the JWT expires or the RS checks fresh state. Opaque introspection also does not guarantee up-to-date data on its own if the AS holds an old copy of permissions, or if the RS caches a stale response.

Two decisions can be separated:

```text
1. Token authentication:
   Token có hợp lệ, đúng issuer/audience, chưa hết hạn,
   và đáp ứng ràng buộc của AS không?

2. Resource authorization:
   Chủ thể có quyền trên đối tượng cụ thể ngay lúc này không?
   (owner, tenant, ACL, role/relationship mới nhất...)
```

A system using stateless JWTs for authentication **can still be stateful for authorization** because the RS reads ACLs from its database whenever needed. Conversely, even if an opaque token is introspected on every request, the RS must still check tenant or resource permissions. Do not stuff rapidly changing object permissions into long-lived JWTs and treat them as fixed truth.

## 7. Caching determines state freshness

Caching is where performance meets freshness. It can exist at multiple layers:

| Cache | Purpose | Risk when data is stale |
| --- | --- | --- |
| **Introspection result at RS** | Reduce HTTP round trips to AS for opaque tokens or introspected JWTs. | Using stale `active: true`, scope, or audience after revocation/permission change. |
| **Token state/replica inside AS** | Reduce storage queries, scale introspection capacity. | AS returns state that has not yet synchronized. |
| **JWKS/public key at RS** | Verify JWT signatures locally without calling AS frequently. | Missing new keys/withdrawn keys; may reject new JWTs or keep trusting a key that should be removed. |
| **ACL/business permissions** | Reduce load on RS database. | Object or tenant permissions changed, yet RS still allows access. |
| **Denylist or session state** | Support revoking JWTs before expiration. | Revocation event has not arrived, or denylist replica is slow to update. |

### Choosing TTL for introspection

For an `active: true` response, the cache TTL should be bounded by the token's remaining validity time. An illustrative choice:

```text
ttl = max(0, min(configured_ttl, exp - now - safety_margin))
```

Where `exp` and `now` use the same unit of seconds. `safety_margin` helps avoid accepting data right near expiration. Do not use cache past `exp` to turn an expired token into an active one; the RS must still check expiration even on a cache hit.

Shorter TTLs generally stay closer to fresh state, but increase traffic to the AS. Longer TTLs can reduce per-request latency, but require accepting a slower revocation window or implementing reliable **invalidation**.

### Caching JWT signing keys differs from caching token validity

JWKS tells the RS **which public keys can be used to verify signatures**, not **a list of active JWTs**. When the AS revokes a single token, the RS having a fresh JWKS does not indicate which token was revoked. Conversely, removing a key from the trusted key set can affect large numbers of JWTs signed with that key, depending on how RSs update keys and the rotation policy.

To avoid service disruption during key rotation, the AS usually needs an **overlap period**: publish the new key early enough, keep allowing RSs to verify old tokens for an appropriate duration, and only then retire the old key as planned. In a private-key compromise incident, emergency key removal may be necessary while accepting broad impact; routine policy and incident response must be distinguished.

## 8. Fault tolerance: when verification components fail

Let us compare the impact when the AS or the network to the AS goes down:

### With opaque tokens requiring introspection

If the RS has no valid introspection information yet, it lacks sufficient evidence to let the request through. Appropriate behavior is usually **fail closed**: denying unverified access, optionally returning HTTP `503 Service Unavailable` to distinguish an internal authentication outage from an invalid client token.

A policy allowing cache use during an AS outage should only use **cache still valid under configured TTL and token expiration** for requests matching the risk level. Do not extend TTLs indefinitely, and do not infer `active: true` from a token that merely looks valid. For money-transfer or permission-changing endpoints, policy may require fresh introspection and deny when verification is unavailable.

Measures to reduce dependency include deploying redundant AS/token stores, bounded timeouts, connection pooling, circuit breakers, bounded retries, load balancing, short caching, and response-time monitoring.

### With locally verified JWTs

The RS can continue verifying JWTs during a temporary AS outage, **if the RS already holds trusted public keys and the token satisfies policy**. This is an important advantage for high-traffic APIs or multi-region systems.

Even so, JWT does not mean “keeps working even when everything breaks”: a token using a new `kid` whose key the RS has not yet fetched cannot be verified; requests needing ACLs, tenant state, or a denylist still depend on their respective services. If no matching key is available, the RS must reject the token instead of skipping the signature check.

| Outage | Opaque + introspection | Locally verified JWT |
| --- | --- | --- |
| AS unreachable | Valid cache may save some requests; unverified requests must fail closed. | Can continue if keys/claims and authorization data are already available. |
| AS changes revocation state while network is down | RS risks using stale cache until TTL expires; if no cache remains, rejects. | RS does not see revocation without an additional state channel. |
| JWT uses unknown `kid` | Not applicable if only looking up opaque handles. | Must fetch key from trusted source; if unavailable, do not accept. |
| Business authorization database fails | RS may lack conditions to allow even if token is active. | RS may lack conditions to allow even if JWT has valid signature. |

## 9. Hybrid patterns: token format does not lock in the state model

A real-world architecture may combine multiple mechanisms:

**JWT + introspection.** The RS receives a JWT but still introspects on every request or sensitive operations. Results can reflect centralized revocation. In return, the verification path depends on the AS just like a stateful system.

**JWT + `jti` denylist.** The RS verifies the signature and claims, then checks `jti` against a current denylist. This approach requires keeping denylist entries at least until the JWT expires (subject to clock and cache policies), synchronizing across RSs, and accounting for query failures.

**Short-lived JWT + stateful refresh token.** Access tokens live only a few minutes and are self-verified by the RS. The AS stores and manages refresh tokens/refresh grants to refuse issuing new access tokens after revocation. This **limits** the lifetime of old access tokens but does not immediately revoke those tokens themselves.

**Opaque + introspection cache.** The token remains a reference handle, but the RS avoids calling the AS on every request. The system has centralized state at the AS, yet decisions within a TTL window may rely on a temporary copy at the RS.

**Gateway verifies then forwards info to internal APIs.** A gateway can introspect opaque tokens or verify JWTs. Downstream APIs must only trust metadata forwarded by the gateway over a protected channel; client-sent identity headers must be stripped and trusted internal authentication used.

```mermaid
flowchart TD
    A[RS nhận access token] --> B{Dạng xác minh được cấu hình?}
    B -->|Introspection| C[AS trả trạng thái token]
    B -->|JWT tại chỗ| D[Kiểm chữ ký và claim]
    C --> E{Active và đúng aud, scope, hạn?}
    D --> F{Cần kiểm thu hồi động?}
    F -->|Có| G[Tra trạng thái hoặc denylist]
    F -->|Không| H[Tiếp tục theo claim đã ký]
    G --> E
    H --> E
    E -->|Không| I[Từ chối]
    E -->|Có| J[Kiểm quyền nghiệp vụ hiện tại]
    J -->|Cho phép| K[Xử lý request]
    J -->|Từ chối| I
```

Note: this is an **illustrative policy diagram**. In real implementation, each branch must have complete checks for issuer, audience, token type, time, algorithm/key, sender-constrained bindings if any, and clear error paths. Security cannot be determined merely by whether a token “looks like a JWT” or “looks random”.

## 10. Designing for business requirements

Suppose a platform has three APIs:

- **Catalog API:** reads public catalog or low-sensitivity data, very high traffic.
- **Orders API:** accesses each customer's orders, requiring owner/tenant verification.
- **Payments API:** creates payments, refunds, and high-risk operations, requiring bounded revocation time.

One design direction could be:

| API / criterion | Verification approach to consider | Mandatory conditions |
| --- | --- | --- |
| Catalog API needing very low latency and AS independence | Short-lived JWT access token, local signature verification | Right issuer/audience/scope, trusted keys, short expiry, and clear token policy. |
| Orders API needing session management, frequently changing owner permissions | Opaque introspection with short cache TTL **or** JWT + current ACL check | Check right audience/scope; verify owner/tenant at RS per resource. |
| Payments API needing fast revocation and high sensitivity | Near-real-time opaque introspection **or** JWT + strong revocation state | Limit cache/replica windows, fail closed, and perform extra business permission checks. |

This is not a prescriptive table dictating “which API must use which token type”. The choice must be based on measurable parameters: peak traffic, maximum acceptable revocation time, p95/p99 latency, AS SLA, multi-region synchronization, density of sensitive operations, and ability to operate caches/denylists.

A more concrete way to write a design requirement than “tokens must be revocable immediately” is:

> “After the system records a permission revocation command, transfer requests to all RSs must be rejected within 10 seconds under defined operating conditions; during times when state cannot be verified, transfers must not be allowed.”

From that requirement, the engineering team selects TTL, invalidation, consistency strategy, and failure testing. A 5-minute JWT with purely stateless verification does not meet the 10-second requirement; an opaque token cached for 60 seconds without invalidation does not meet it either. **What must be chosen is a state-observation model matching the requirement**, and only then the token format.

## 11. Self-check understanding

**Scenario 1.** The AS revokes an opaque token at 14:10. The RS cached `active: true` at 14:09:50 with a 30-second TTL. There is no cache eviction mechanism. At 14:10:05, can the RS still accept the token?

**Answer:** Yes, if the cached data is still valid under RS policy and other checks pass. This cache entry expires around 14:10:20, so revocation is not necessarily visible at 14:10:05.

**Scenario 2.** A user's JWT expires in 20 minutes. An admin removes the user's role after 2 minutes. The RS only checks the signature and the role inside the JWT. Consequence?

**Answer:** The RS may continue accepting the old role until the JWT expires. Current role state must be checked, or denylist/introspection, event invalidation, or shorter token lifetime applied depending on revocation goals.

**Scenario 3.** The AS has a 30-second outage. One RS checks JWTs locally with cached keys, while another RS introspects opaque tokens on each request. Which API can continue serving?

**Answer:** The JWT RS can continue verifying valid existing tokens if it does not need to call another failing service. The opaque RS without valid introspection cache must reject unverified requests. Both still need to check resource authorization.

**Scenario 4.** An RS introspects a JWT and receives `active: false`, while the signature, `aud`, and `exp` are all valid. Allow or reject?

**Answer:** Reject under policy requiring introspection: the `active: false` response means the AS does not consider the token active. A valid signature cannot override a revocation decision from a required state step.

**Scenario 5.** A user holds an opaque token, and the Orders API receives `active: true` with `aud` containing only the Payments API. Is reading orders allowed?

**Answer:** No. Active status does not replace checking audience, scope, and resource permissions.

## 12. Misconceptions to avoid

- **“JWT is always stateless.”** JWT is a format; a system can check a denylist, session, or introspection, making verification stateful.
- **“Opaque always calls the AS on every request.”** Many systems cache introspection responses, or AS/RS have another lookup mechanism by design.
- **“Opaque can revoke instantaneously everywhere.”** Caching and distributed data can delay enforcement of a revocation command.
- **“JWT expiration is enough to protect permission changes.”** Long-lived tokens can carry stale claims; sensitive or rapidly changing permissions need fresh state.
- **“JWT requires storing nothing on the server.”** The AS may still need to manage grants, refresh tokens, keys, and users; the RS still needs business permissions.
- **“Introspection reporting active means the request is allowed.”** The RS must still check audience, scope, expiration, token bindings, and resource permissions.
- **“If the AS fails, just let requests through.”** If required verification evidence is missing, a fail-closed policy must be applied, even when caches/redundant infrastructure exist.

## 13. Reference documents

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): access token concepts and AS/RS responsibilities.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active` status, metadata, endpoint protection requirements, and caching notes.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): mechanism and scope of revoking access/refresh tokens.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519.html): JWT format and registered claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html): design and configuration notes for verifying JWTs.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): claim profile, token type, and JWT access token checks.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): binding access tokens to intended resources.

**Thing to remember:** When comparing opaque and JWT on statefulness, ask **does the RS get its validity decision from the AS's current state or from claims signed at issuance time?** This answer predicts revocation latency, network dependency, caching strategy, and fault tolerance; token format is only one part of the design decision.
