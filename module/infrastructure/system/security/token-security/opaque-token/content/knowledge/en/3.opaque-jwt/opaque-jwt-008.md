# When to Choose JWTs

In **OAuth 2.0**, the Authorization Server (AS) issues an **access token** so a client can call APIs at a Resource Server (RS). An access token can be an **opaque token** (a non-self-describing string) or a **JWT access token** (usually a signed JWT containing structured claims). Both can be used under the `Authorization: Bearer <token>` mechanism; **Bearer** refers to how the token is presented, while **opaque/JWT** refers to the representation format and how the RS verifies the token.

**Choose JWT when the Resource Server needs to verify tokens locally, has high latency and availability requirements, and the system accepts that an issued token may remain valid until expiration unless an additional revocation mechanism is built.** Conversely, when centralized token status queries, fast revocation, or avoiding placing client-visible metadata inside the token are needed, **opaque tokens combined with introspection** are usually the more favorable choice.

This is not an absolute rule. The decision depends on API sensitivity, call frequency, signing-key operational capability, revocation requirements, trust boundaries, and resource permission-checking policies.

## 1. The nature of a JWT access token

A typical JWT access token is issued in **JSON Web Signature (JWS)** format with three base64url-encoded parts separated by dots:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

Example of *decoded illustrative* header and payload contents; **not a token with a valid signature**:

```json
{
  "header": {
    "alg": "RS256",
    "kid": "signing-key-07",
    "typ": "at+jwt"
  },
  "payload": {
    "iss": "https://auth.example.test",
    "sub": "user-123",
    "aud": "orders-api",
    "client_id": "sales-portal",
    "scope": "orders.read",
    "iat": 1795000000,
    "exp": 1795000600,
    "jti": "token-id-example-8c2"
  }
}
```

The time and identity values in the example are illustrative only. In a JWT access token designed per **RFC 9068**, `typ` may be `at+jwt` to distinguish it from other JWT types. Real implementations must follow the exact profile and contract between the AS and RS.

- **`iss` (issuer)**: the party that issued the token; the RS accepts only configured trusted issuers.
- **`aud` (audience)**: the API/resource the token is intended for; `orders-api` does not automatically have the right to accept tokens intended for `billing-api`.
- **`exp`, `iat`, `nbf`**: timestamps related to validity, if present per profile; the RS must use a reliable clock and reasonable bounded skew.
- **`scope`**: granted permissions (e.g., `orders.read`); scope does not yet replace checking read permission on each individual order.
- **`sub`, `client_id`**: subject and client information, to be interpreted properly per grant and AS policy.
- **`kid`**: hint to select a trusted verification key; not an invitation for the RS to fetch keys from an arbitrary URL self-declared by the token.

Signed JWTs are usually **not confidentially encrypted**: clients and parties obtaining the token can read the payload even without being able to forge a signature. A JWT can be encrypted using JWE in another design, yet that adds complexity and does not remove token-protection requirements.

An opaque access token usually has only a value like `opq_V4Zk7...`; the RS cannot deduce issuer, scope, audience, or `exp` from that string on its own. The RS usually calls **OAuth 2.0 Token Introspection (RFC 7662)** on the AS to receive trusted information about the token's status and permissions.

## 2. Core criteria favoring JWT

### 2.1. Resource Server needs to verify tokens without calling the AS on every request

With a validly signed JWT, the RS can verify using the AS's public key (or an appropriately configured key mechanism), then check claims and authorize locally. This is especially useful when:

- The API has high traffic and low latency is a critical requirement.
- Many microservices need independent verification, without wanting a shared network dependency on the introspection endpoint.
- The system runs across multiple regions or has components that occasionally lose connectivity to the AS yet must still process valid requests.
- Attributes needed for verification are relatively stable during the token's short lifetime.

**Limitation:** offline signature verification proves the token was issued by the holder of the signing key and the payload was not altered; **it does not prove the token was not revoked after issuance**. The RS must still check `exp`, `aud`, `iss`, scope, and resource permissions.

### 2.2. A token revocation delay window is acceptable

Suppose a JWT is issued at 10:00, expires at 10:10, yet is revoked by the AS at 10:02. If the RS only verifies signatures and claims, the token **may continue to be accepted until 10:10**. To stop it immediately, the system must have an additional mechanism, such as a blocked `jti` list, online session/permission checks, or invalidation signals pushed to the RS.

Therefore, JWT makes sense when a **maximum exposure time equal to the token lifetime** is judged acceptable, or the operational cost of a fast-revocation mechanism has been explicitly designed and accepted.

### 2.3. Necessary claims are non-sensitive and reasonably sized

A JWT can carry issuer, audience, client, scope, and relevant claims for the RS to verify without introspection. However, payloads are usually readable; prefer **minimal claims**, without embedding passwords, secret keys, addresses, detailed personal profiles, or sensitive business data.

Overly long tokens increase HTTP header size on every request and may hit proxy/gateway limits. A JWT should not become a copy of an entire user profile. If access decisions depend on rapidly changing data, the API still needs to query or check the latest permissions.

### 2.4. The operations team has strong control over the signing-key lifecycle

The local-verification advantage is only safe when there are:

- Mechanisms for key generation, **private key** protection, and key rotation.
- Reliable **public key** distribution, usually via the configured issuer's JWKS.
- JWKS caching policies, handling unrecognized `kid`, JWKS outages, and revoked keys.
- Checks for allowed signing algorithms, issuer, audience, expiration, token type, and scope at **every RS**.
- Incident-response procedures for compromised signing keys and key-transition plans for RSs.

Without the capability to enforce those checks consistently, using opaque tokens with a centrally controlled introspection module may be simpler from a policy-governance standpoint.

## 3. Decision table: JWT or opaque?

| Need or condition | Leaning choice | Rationale and trade-offs |
| --- | --- | --- |
| High-traffic API, very latency-sensitive | **JWT** | Local signature verification; still must load/cache keys and check permissions. |
| Many RSs across different network regions | **JWT** | Minimizes AS network dependency on the main processing path. |
| Need near-real-time revocation status | **Opaque** | Introspection can reflect `active: false` early; cache must be very short or invalidated. |
| Token holds metadata that should not be exposed to the client | **Opaque** | Client sees a meaningless string; AS returns metadata privately to authorized RSs. |
| Claims stable over a short token lifecycle | **JWT** | RS can rely on trusted claims after signature verification. |
| User/tenant permissions change continuously | **Needs dynamic permission checks** | Neither type alone replaces authorization decisions at API call time. |
| No good key-management/rotation infrastructure | **Lean toward opaque** | Reduces components needing JWT signature verification, yet raises HA and introspection-protection duties. |
| AS/introspection frequently unavailable | **JWT may fit** | Local verification keeps service running if RS already has valid keys; still needs revocation and key-rotation policies. |
| Mandatory rule that revoked tokens must stop immediately | **Opaque or online revocation architecture** | Self-verifying JWT alone cannot meet this; cached opaque is not instantaneous without invalidation either. |
| Multiple APIs, each needing different scope/audience | **Both** | Must issue tokens for the right resource and check audience/scope in every case. |

These are **design tendencies**, not rigid rules. Opaque tokens can also perform well with sensible caching; JWTs can also support fast revocation if the system adds online checks, though doing so reduces independence from the AS.

## 4. Flowchart for selecting an approach

```mermaid
flowchart TD
    A["Bắt đầu: access token cho API"] --> B{"Cần dừng token bị thu hồi gần như ngay lập tức?"}
    B -- "Có" --> C["Ưu tiên xác minh trạng thái trực tuyến: opaque + introspection hoặc JWT + cơ chế thu hồi"]
    B -- "Không" --> D{"RS cần xác minh cục bộ với tải cao, độ trễ thấp hoặc mạng AS không ổn định?"}
    D -- "Có" --> E{"Có thể vận hành khóa ký, xác minh claim và token ngắn hạn?"}
    E -- "Có" --> F["JWT access token là ứng viên mạnh"]
    E -- "Không" --> G["Cân nhắc opaque với introspection HA và cache có kiểm soát"]
    D -- "Không" --> H{"Cần hạn chế lộ metadata hoặc quản trị trạng thái tập trung?"}
    H -- "Có" --> G
    H -- "Không" --> I["Cả hai khả thi: đo latency, chi phí, độ trễ thu hồi và mức phức tạp"]
    C --> J["Xác định SLO thu hồi, TTL cache, độ sẵn sàng và phân quyền động"]
    F --> J
    G --> J
    I --> J
```

The flowchart helps ask questions in the right order: **risk level while a token remains accepted**, **verification method**, and then **operational capability**. One should not start merely from technology preference or assuming “JWT is more modern”.

## 5. Mandatory conditions when choosing JWT: the Resource Server must verify thoroughly

Reading a JWT payload by base64url decoding **is not verification**. An attacker can craft a string with a valid-looking payload. The RS grants access only after a trusted cryptographic library verifies the signature and the system checks all relevant conditions.

Conceptual sequence:

```text
1. Nhận Authorization: Bearer <access_token> qua HTTPS.
2. Xác định đây là loại token API được phép chấp nhận.
3. Xác minh chữ ký với khóa tin cậy của issuer được cấu hình.
   - Chỉ chấp nhận thuật toán được cấu hình cho issuer.
   - Từ chối "alg": "none" và các cách nhầm lẫn thuật toán/khóa.
4. Kiểm tra iss, aud, exp, nbf (nếu có), loại token/typ theo profile.
5. Kiểm tra scope và các ràng buộc khác mà API yêu cầu.
6. Kiểm tra quyền thực tế với tài nguyên, tenant, người dùng hoặc service.
7. Nếu mọi điều kiện đều đạt: xử lý request; ngược lại từ chối.
```

Common pitfalls:

**Signing keys and algorithms.** The RS must use keys belonging to a trusted issuer, not automatically trust `jku`, `x5u`, or key-fetching URLs embedded in the token. `kid` only selects within the valid key set. Guard against confusion between asymmetric algorithms and HMAC; validate algorithms using an allowlist.

**Audience and issuer.** Even if signature verification succeeds, if `aud` does not contain the receiving API, **it must be rejected**. When multiple ASs are trusted, each issuer must be bound to its own key set and policy to avoid cross-issuer token confusion.

**Token type.** An OpenID Connect **ID token** must not be used by default as an access token. Under the RFC 9068 JWT access token profile, the RS needs to enforce the corresponding format, claim, and `typ` requirements to prevent confusing JWT types.

**Expiration.** Check that the token is unexpired and not used before its allowed time. Clock skew tolerance must be small and deliberate; do not accept a past `exp` or arbitrarily bypass expiration.

**Authorization.** For example, `scope=orders.read` still does not permit viewing orders of another tenant. Checking tenant, subject, resource ownership, and current-time policy is the RS's responsibility.

When a `kid` is not found, the RS may attempt a rate-limited JWKS refresh from the trusted source. If no matching key is still found, **verification must be rejected**; never skip signature checks because JWKS is failing.

## 6. Revocation: the decisive difference between the two models

Consider an access token issued at 09:00, expiring at 09:10. The AS records revocation at 09:03.

| How the RS verifies | Possible behavior at 09:04 | Revocation visibility limit |
| --- | --- | --- |
| JWT: checks signature, claims, and `exp` only | Token may still pass verification | Until token expiration, absent a revocation mechanism outside the JWT. |
| JWT + checking blocked `jti` at RS | Can be rejected if block data has updated | Depends on blocklist propagation delay and cache TTL. |
| Opaque + introspection whenever verification needed | AS can return `active: false`, RS rejects | Depends on AS state-update timing, network latency, and AS policy. |
| Opaque + 30-second introspection cache | Token may still be accepted if stale cache remains valid | Within the allowed cache window; reducible via short TTL or proactive invalidation. |

**JWT has no built-in immediate revocation mechanism solely from its signature.** One can shorten access token lifetime, use a revoked `jti` list, query permissions at a policy service, or use token exchange to issue short-lived JWTs. All increase complexity and may reintroduce part of the network dependency JWT aimed to avoid.

**Opaque does not guarantee immediate revocation on its own.** If the RS caches `active: true` for too long or runs a “use stale cache when AS fails” policy, a revoked token can still be accepted. Cache lifetimes and invalidation mechanisms must be built into security requirements from the design phase.

In both cases, if a user's access permissions are withdrawn while an access token remains valid, the API may need an **online authorization** check independent of verifying token validity.

## 7. Performance: measure total cost instead of counting one verification

With JWT, the RS must perform cryptographic computation (signature verification), parse the payload, and check claims. This work can happen locally, without calling the AS on every request if keys are validly cached.

With opaque tokens, introspection may add a network call to the AS, introspection client authentication, and policy checks. The RS can cache introspection results for a short TTL, yet caching increases revocation detection latency.

**Hypothetical load-calculation example**, not a benchmark:

- An RS cluster handles **2,000 requests/second**, each carrying an access token.
- If every request introspects with no cache, roughly **2,000 introspections/second** may occur.
- If most requests reuse a subset of tokens with a 95% cache hit rate, introspection count drops to about **100 calls/second**, assuming that cache model genuinely achieves this hit rate.
- With JWT and available public keys, verifications can happen locally; CPU cost, JWKS distribution/updates, and business permission checks still exist.

When choosing an architecture, measure **p95/p99 latency, error rate, AS call count, signing/verifying CPU, cache hits, revocation detection time, and permission-update delay**. Do not assume JWT is always faster in every system: algorithms, hardware, caching, networking, and implementation all matter.

## 8. Availability and behavior when the Authorization Server fails

A key reason to choose JWT is that **the RS can keep verifying already-issued tokens** when the AS is temporarily unable to serve introspection, provided the RS still has suitable verification keys and the token still meets policy.

However, JWT is not completely independent of AS infrastructure:

- The RS needs new keys when the AS rotates keys. The JWKS cache must have bounds, a refresh mechanism, and a plan for encountering a new `kid`.
- If a signing key is compromised and needs urgent invalidation, the system must have a way to stop trusting that key; an overly long JWKS cache can slow response.
- When the RS has no matching key or hits a verification error, the system **must not** automatically accept an unverified JWT.
- Clients still need to contact the AS to obtain or refresh tokens; local verification at the RS does not make new tokens appear while the AS is down.

With opaque tokens, the RS must clearly define:

- Bounded timeouts and retries when introspection is slow/failing.
- Maximum duration valid cache can be used, and whether stale results are accepted when the AS is unavailable.
- Circuit breakers, rate limiting, multi-region setup, and monitoring to avoid overloading the AS.
- When **insufficient verification evidence exists**, deny access and optionally return `503 Service Unavailable` for verification-dependency outages, instead of allowing by default.

Switching from opaque to JWT to improve fault tolerance must be paired with a plan for **key management and revocation during security incidents**. If an API requires real-time permission state from a central database, service availability during disconnects remains limited even when the token is a JWT.

## 9. Scope, audience, and Bearer: never skip them after choosing JWT

Both formats require **purpose-matched** tokens:

| Case | Check to perform |
| --- | --- |
| `GET /orders/42` at `orders-api` | Token issued for `orders-api`, has `orders.read`, and subject has permission on order `42`. |
| `POST /orders` at `orders-api` | Token intended for `orders-api`, has `orders.write`, and subject can create orders in the corresponding tenant. |
| `GET /invoices/77` at `billing-api` | Token intended for `billing-api`, has `invoices.read`, and subject has permission on invoice `77`. |

If a JWT has a valid signature and unexpired `exp`, yet `aud` is only `orders-api`, `billing-api` must reject it. Do not use a single overly broad-audience access token merely to skip per-API permission management. **OAuth 2.0 Resource Indicators (RFC 8707)** can be used to request tokens for specific resources if supported by the AS.

A JWT access token can still be a **bearer token**: an attacker obtaining a valid token string can replay it. A signature does not prove the HTTP sender is the party to whom the token was issued. If strong anti-replay protection is required, consider **sender-constrained tokens** via DPoP or mTLS when all involved components support them.

## 10. Protecting data when tokens are read or logged

When choosing JWT, treat the payload as data **visible** to clients, devices, intermediate components with token access, and anyone who steals the token. Signed JWT protects **integrity**, not claim **confidentiality**.

Good practices for both JWT and opaque tokens:

1. Send tokens over **HTTPS**, in `Authorization: Bearer ...`; do not put tokens in URLs.
2. Do not store access tokens in logs, traces, exceptions, analytics, error reports, or source code.
3. Limit token scope via audience, scope, and expiration; do not attach broad permissions unnecessarily.
4. In browsers, defend against XSS and restrict third-party JavaScript; `localStorage` does not protect tokens from XSS. Consider a Backend-for-Frontend (BFF) holding access tokens server-side where appropriate.
5. Control redirects to avoid sending `Authorization` to unintended hosts.
6. Do not consider JWT or opaque tokens “harder to steal” simply because their token formats differ.

For JWT, add the principle **do not put PII or unnecessary detailed permissions into the payload**. For opaque tokens, the AS needs to protect the introspection endpoint and restrict metadata returned to each RS.

## 11. Concrete architectural scenarios

### Scenario A: High-traffic internal API cluster

A platform has many microservices across multiple regions, an AS issuing tokens for internal APIs, and services needing fast processing even when AS connectivity flickers. Permissions in tokens are relatively stable, tokens are short-lived, and the operations team has consistent JWKS, rotation, and audience/scope checking.

**JWT is a reasonable choice** because RSs can verify independently. Still, define how long tokens live, which permissions must be queried dynamically, and how to respond if signing keys or tokens leak.

### Scenario B: Payment API requiring very fast permission revocation

The API processes high-value actions; business requirements demand invalidating tokens after account lockout or fraud events within a very short time. The AS has highly available introspection; the RS can restrict cache TTL or receive proactive invalidation.

**Opaque tokens usually fit better** to centralize active-state checking. Nevertheless, actual revocation latency must still be evaluated and transaction permissions checked right at execution time. JWT can meet this with a dedicated online state mechanism, yet loses its “verify locally only” advantage.

### Scenario C: Partner application calling multiple independent APIs

A partner needs access to `orders-api` and `billing-api` with different scopes. Choosing JWT or opaque **does not guarantee proper authorization**: the AS must issue tokens with appropriate audiences; each RS must verify the token's intended target and enforce specific permissions. If external parties should not view metadata, opaque tokens can reduce disclosure. If multiple RSs need local verification, JWT can be advantageous with a clear signing/verification contract.

### Scenario D: Combining external opaque with internal JWT

An API gateway receives an **opaque token** from an external app and introspects with the AS; afterward, a trusted component can use **token exchange** or an internal issuance service to issue a **short-lived, narrow-audience JWT** for internal services.

```mermaid
sequenceDiagram
    autonumber
    participant Client as Client bên ngoài
    participant GW as API Gateway
    participant AS as Authorization Server
    participant S as Internal Service
    Client->>GW: Bearer opaque token
    GW->>AS: Introspection / xác minh token
    AS-->>GW: active + metadata hợp lệ
    GW->>AS: Token exchange có xác thực (nếu được hỗ trợ)
    AS-->>GW: JWT nội bộ, audience=service
    GW->>S: Bearer JWT nội bộ
    S->>S: Xác minh chữ ký, issuer, audience, thời hạn, scope
    S-->>GW: Kết quả
    GW-->>Client: Kết quả
```

This is **one selectable architecture**, not a default OAuth 2.0 feature. The gateway must not turn client-supplied metadata into a trusted JWT on its own. Token exchange/internal issuance must be performed by an authorized, authenticated component with policies for downscoping, audience restriction, and TTL; downstream services must still verify tokens and permissions.

## 12. Checklist before deciding on JWT

Before adopting JWT access tokens over opaque tokens, be able to answer:

- **Latency:** Are p95/p99 requirements or traffic large enough for local verification to yield clear benefits? Have introspection load/cost and actual cache rates been measured?
- **Revocation:** What is the maximum time a revoked token may remain accepted? Can a JWT TTL meet it or is a denylist/online check needed?
- **Permissions:** Which permissions are stable enough during the token lifetime? Which must be checked in real time or per resource?
- **Audience:** Does every RS verify `aud`, `iss`, signature, `exp`, scope, and access token type per profile?
- **Signing keys:** Are private-key management, trusted JWKS, caching, rotation, emergency rotation, and key-compromise response in place?
- **Privacy:** Does the JWT contain data that must not be exposed to clients or creates risks if logged?
- **Availability:** When the AS, JWKS endpoint, or permission service fails, does the RS know how to reject safely and recover within bounds?
- **Client:** Is the token kept confidential, sent to the right API over HTTPS, and protected from replay via URLs, redirects, or logs?

If **low latency + distributed verification + stable claims + short-lived tokens + solid key management** all apply together, JWT is usually a well-grounded choice. If **centralized state + fast revocation + minimizing metadata exposure** take priority, opaque tokens with introspection are usually more suitable. A large system can use both at different trust boundaries, with consistent verification, audience, and authorization policies.

## 13. Self-check questions

1. Why can a JWT whose signature has been verified still be accepted by an API after the AS records revocation?
2. If an API cannot reach JWKS and encounters an unknown `kid`, may it skip signature verification? Why or why not?
3. Can a JWT containing `scope=orders.read` and audience `orders-api` be used for `billing-api`?
4. If access must stop immediately when an account is locked, is a 15-minute JWT enough without another mechanism?
5. When an API runs across multiple regions with high introspection latency, what conditions make JWT a reasonable choice?
6. Why does choosing opaque tokens also fail to solve immediate revocation on its own if the RS caches `active: true`?

**Standard references:** RFC 7519 (JSON Web Token), RFC 8725 (JSON Web Token Best Current Practices), RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens), RFC 6750 (OAuth 2.0 Bearer Token Usage), RFC 7662 (OAuth 2.0 Token Introspection), RFC 7009 (OAuth 2.0 Token Revocation), RFC 8707 (Resource Indicators for OAuth 2.0), RFC 9700 (Best Current Practice for OAuth 2.0 Security).
