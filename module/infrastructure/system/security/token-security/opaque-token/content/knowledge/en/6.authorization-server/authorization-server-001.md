# Role of the Authorization Server

## 1. What is an Authorization Server and what problem does it solve?

In OAuth 2.0, the **Authorization Server (AS)** is the component responsible for **issuing an access token to a Client after determining that the required authorization conditions have been met**. The access token allows the Client to access protected resources at a **Resource Server (RS)** with the scope of permissions and lifetime permitted by the system. With appropriate grants, the AS may also issue a refresh token so the Client can request a new access token.

For example, an order management application needs to read data from `orders-api`. Instead of handing the user's login credentials to the application, OAuth 2.0 allows the application to request authorization through the AS. The AS manages authorization and token issuance; `orders-api` receives the token, verifies it, and decides whether a specific request to read an order is allowed.

This is an important separation of responsibilities:

- **The AS decides whether to issue a token, to which Client, under what conditions, and with what scope.** The AS manages the necessary information about tokens, authorization grants, and revocation capability.
- **The RS decides whether to accept a token in each request**, while also enforcing access permissions on specific resources.
- **The Client uses the token within the granted scope**, must protect the token, and sends it to the correct RS.
- **The Resource Owner** (typically a user) can authorize the application to access their resources in applicable flows; with `client_credentials`, there is no step where a user directly grants permission.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, the AS is especially important because **an opaque access token usually does not carry information that the RS can verify locally on its own**. The AS can provide a **token introspection endpoint**, allowing the RS to query the token's status and metadata according to OAuth 2.0 Token Introspection (RFC 7662). Therefore, how the AS manages tokens directly impacts **scope, audience, lifetime, revocation, caching, and API stability**.

> **Key point:** The AS is the authority for **issuing and managing tokens**; the RS is the place for **verifying and enforcing access decisions on each API request**. A valid token does not automatically authorize every operation on all data.

## 2. The four OAuth 2.0 roles and trust boundaries

| Role | Typical responsibility | Example in an order system |
| --- | --- | --- |
| **Resource Owner** | Entity that can grant access to a protected resource | User who wants the order management app to read their data |
| **Client** | Application requesting authorization, obtaining tokens, and calling APIs | Dashboard application |
| **Authorization Server (AS)** | Verifies grant conditions, authenticates parties per applicable flow, issues and manages tokens | `https://auth.example.test` |
| **Resource Server (RS)** | Protects APIs, verifies tokens, and checks permissions on resources | `https://orders-api.example.test` |

The AS and RS can reside in the same product or be deployed in different services. They are **logical roles**, not a requirement that "each role must have a separate server".

Do not conflate three concepts:

1. **Authentication:** verifying who a subject is. The AS often needs to authenticate the user or the Client in certain flows; the AS may delegate the user authentication step to another identity system.
2. **Authorization:** determining what resource access capabilities are granted to the Client and with what limits. This is the central role of OAuth 2.0 and the AS.
3. **Resource authorization:** evaluating a specific request, for example whether user A is allowed to view order number 42. The RS needs this policy even when the access token is already valid.

**OAuth 2.0 is an authorization framework, not by itself a login protocol.** If an application needs to know and verify a user's identity for sign-in, **OpenID Connect (OIDC)** adds the appropriate protocol and `ID token`. Do not use an API access token as proof of login instead of an ID token when designing with OIDC.

## 3. What functions does the Authorization Server perform?

The AS has responsibilities spanning the entire process from authorization to end of lifecycle:

| Function | What the AS must handle | Relation to opaque tokens |
| --- | --- | --- |
| **Client registration and management** | Identifying Clients, configuring `redirect_uri`, Client authentication methods, and allowed requested permissions | Associating the opaque token with the issued Client |
| **Grant validation** | Confirming grant type, user/granted permissions, policies, and security conditions | Not issuing a token merely because the Client knows the name of a scope |
| **Access token issuance** | Generating secure tokens and binding scope, audience, lifetime, issuer, Client/subject as appropriate | Generating an unpredictable opaque string and maintaining reliable verification |
| **Refresh token issuance and management** | Issuing only when policy allows, limiting lifetime, supporting rotation/reuse detection | Refresh tokens must not be sent to the RS |
| **Introspection** | Answering whether a token is still active for authorized RSs | Endpoint returns `active` and metadata permitted for disclosure |
| **Token/grant revocation** | Invalidating tokens or permissions before expiration | Subsequent introspection reflects the change per policy and sync latency |
| **Policy governance** | Controlling Clients, scopes, audiences/resources, session length, granting and withdrawing permissions | Preventing tokens from being issued for the wrong target or with excessive permissions |
| **Security, audit, and operations** | Protecting endpoints, secrets, state, and keys if any; measuring errors and latency | The AS may sit on the verification path of many RS requests |

An AS may additionally implement metadata discovery, dynamic client registration, or other extensions. **Not every endpoint or extension feature is mandatory in every OAuth 2.0 deployment**.

## 4. Endpoints of the Authorization Server

Different endpoints serve different duties. Distinguishing them clearly helps prevent Clients from sending tokens or secrets to the wrong place.

| Endpoint | Typical caller | Purpose | Notes |
| --- | --- | --- | --- |
| **Authorization endpoint** | Browser/user agent in user-involved flows | Starts the authorization code flow, authenticates the user, and handles consent when needed | `state`, `redirect_uri`, and PKCE must be handled properly |
| **Token endpoint** | Client | Exchanges an authorization code, refresh token, or corresponding grant for tokens | Authenticates Client by Client type; protected by TLS |
| **Introspection endpoint** (RFC 7662) | RS or party authorized by the AS | Queries whether a token is still active and retrieves token attributes | Authenticate and authorize the introspecting party; `active: false` does not disclose the reason |
| **Revocation endpoint** (RFC 7009) | Authorized Client | Requests the AS to terminate token validity | Policy must be applied to related tokens |
| **Metadata endpoint** (RFC 8414, if present) | Client/RS | Publishes OAuth Authorization Server configuration | Only trust metadata from a configured/verified issuer |
| **JWKS endpoint** (if deploying signed tokens/JWTs) | RS/Client needing signature verification | Publishes public keys for verification | Not required merely because the AS issues opaque tokens |

In a normal OAuth 2.0 flow, **the Client does not call introspection on behalf of the RS to prove by itself that a token can be used on any API**, and the RS **does not call the token endpoint to renew an access token on its own**. Renewal belongs to the interaction between the Client and the AS.

## 5. Example: Authorization Code Flow combined with PKCE

An interactive application with a user that wants to obtain the `orders.read` permission can use **Authorization Code + PKCE**. The AS handles authorization and token issuance:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant A as Authorization Server
    participant R as Resource Server
    U->>C: Chọn kết nối tài khoản
    C->>A: Redirect /authorize với state và code_challenge
    A->>U: Xác thực và hỏi cấp quyền khi cần
    U-->>A: Hoàn thành theo chính sách
    A-->>C: Redirect với authorization code và state
    C->>A: POST /token: code và code_verifier
    A->>A: Kiểm tra code, PKCE, Client và grant
    A-->>C: Access token và metadata, có thể có refresh token
    C->>R: GET /orders + Authorization: Bearer token
    R->>A: Introspection nếu access token opaque và RS dùng cơ chế này
    A-->>R: active, scope, aud, exp... khi được phép
    R->>R: Kiểm tra quyền trên tài nguyên
    R-->>C: Dữ liệu được phép hoặc lỗi phù hợp
```

**Step 1 — Requesting authorization:** The Client redirects the user to the authorization endpoint with `client_id`, `redirect_uri`, `response_type=code`, `scope`, `state`, and appropriate PKCE parameters. The AS verifies the Client, redirect URI, allowed scope, and other conditions.

**Step 2 — Authentication/consent:** The AS authenticates the user according to policy and may require a consent screen. The consent screen **does not have to appear on every request**: the AS may apply a saved decision, administrative policy, or other conditions. This does not mean the Client grants permissions to itself.

**Step 3 — Issuing the authorization code:** The AS sends a short-lived code back to the allowed redirect URI. The Client verifies `state` and sends the code and `code_verifier` to the token endpoint. PKCE helps prevent others from exploiting a stolen authorization code; the AS verifies the corresponding challenge. For a confidential Client, the AS also authenticates the Client using the registered method.

**Step 4 — Issuing the token:** The AS re-evaluates the grant conditions and issues the access token. The token should be limited to minimal scope, target audience, and an appropriate lifetime. The AS may issue a refresh token if policy and Client type allow.

**Step 5 — Calling the RS:** The Client includes the access token in `Authorization: Bearer ...` over HTTPS. The RS verifies the token and checks data permissions; the AS provides introspection information if the architecture uses that mechanism.

An **authorization code is not an access token**; the Client must not use the code to call the RS. Nor may the Client assume that having a token grants every permission the user has ever had on the system.

### When there is no user: Client Credentials

For a service calling a service using the application's own permissions, the Client can request a token with `grant_type=client_credentials`. The AS authenticates the Client, applies policy, and issues an access token representing the Client's permissions. **There is no user consent step** in this grant and a user identity should not be arbitrarily attached to the token. Refresh tokens are typically not used for this grant; the Client can request a new access token using the `client_credentials` grant itself.

## 6. How does the AS issue opaque access tokens?

An **opaque access token** is a value from which the RS cannot rely on the visible content to infer claims and status on its own. A common design is for the AS to generate a **secret, high-entropy reference string**, store the corresponding state/metadata, and issue this string to the Client.

Example token endpoint response (illustrative only):

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "otk_example_random_reference",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

The string `otk_example_random_reference` is only a placeholder; **it is not a standard token structure**. The `otk_` prefix cannot validate a token and does not prove which issuer the token belongs to. In a real system, the AS must use a cryptographic random number generator, ensure the token is unpredictable, and limit the information the token reveals. With a bearer token, anyone holding the token can use it within the scope it permits if there is no additional sender constraint.

The AS typically manages attributes such as:

| Attribute | Question to answer | Illustrative example |
| --- | --- | --- |
| **Token reference** | Find the right token record via a secure lookup method | Internal lookup key/protected fingerprint |
| **Issuer** | Which AS issued and is responsible for it? | `https://auth.example.test` |
| **Client** | Which application was the token issued to? | `orders-dashboard` |
| **Subject** (when present) | Which subject is involved? | `user-123` |
| **Scope** | Which group of operations is permitted? | `orders.read` |
| **Audience/resource** | Which RS is allowed to receive the token? | `https://orders-api.example.test` |
| **Expiration** | Until when is the token valid? | `exp` or internal expiration timestamp |
| **State/revocation** | Has the token or grant been terminated? | `revoked_at`, session/grant status |
| **Binding** (if any) | Is the token bound to a Client/sender key? | Sender-constrained token mechanism |

Example of a **hypothetical internal schema** at the AS:

```json
{
  "token_lookup_key": "protected-lookup-digest",
  "client_id": "orders-dashboard",
  "subject": "user-123",
  "issuer": "https://auth.example.test",
  "scope": ["orders.read"],
  "audience": ["https://orders-api.example.test"],
  "expires_at": "2026-12-05T03:00:00Z",
  "revoked_at": null,
  "grant_ref": "grant-42"
}
```

This is not a mandatory schema under OAuth 2.0 or RFC 7662. The AS can use a database, distributed state store, or another storage method; raw tokens should not appear in logs and telemetry. If generating a fingerprint/token key for tracking, ensure the key generation method, storage permissions, and internal access meet security requirements.

The AS must not **issue an access token for any scope or audience merely because the Client puts that name into the request**. It must restrict based on Client permissions, the grant, the user, and AS policy.

## 7. Token introspection: the AS acts as the authoritative source of state

With opaque access tokens, the RS often verifies tokens using **OAuth 2.0 Token Introspection (RFC 7662)**. The RS calls the AS's pre-configured endpoint over HTTPS and authenticates itself using the method required by the AS.

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=otk_example_random_reference&token_type_hint=access_token
```

If the token is still active and the RS is allowed to know the information, the AS may return:

```json
{
  "active": true,
  "client_id": "orders-dashboard",
  "sub": "user-123",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

If the token is not active for the introspecting party, the AS typically only needs to return:

```json
{
  "active": false
}
```

According to RFC 7662, **`active` is a required field of a successful introspection response**; fields such as `scope`, `client_id`, `sub`, `aud`, `exp`, and `iss` are supplemental information depending on token type and policy. The AS must protect the introspection endpoint to avoid leaking token information, restricting who can query and what data is returned.

**`active: false` does not state the exact cause.** It can indicate the token does not exist, has expired, has been revoked, or is not permitted to be considered active in the query context. The RS should not guess the reason and return sensitive data to the Client. The AS can store the detailed reason in a protected internal audit log.

When the AS returns `HTTP 200` with `{"active": false}`, it means introspection succeeded operationally but **the token is not active**. Conversely, if the endpoint times out or returns `5xx`, the RS **has not been able to verify the token**; infrastructure errors must not be interpreted as `active: true`.

### State evaluation logic at the AS

Pseudocode illustrating how the AS can make the decision:

```text
function introspect(token, authenticated_caller, now):
    require authenticated_caller được phép introspect
    record = lookup_token_securely(token)

    if record không tồn tại:
        return { active: false }
    if token/grant/client đã bị thu hồi hoặc bị khóa theo chính sách:
        return { active: false }
    if record.not_before tồn tại và now < record.not_before:
        return { active: false }
    if now >= record.expires_at:
        return { active: false }
    if authenticated_caller không được phép biết token này hoạt động:
        return { active: false }

    return {
        active: true,
        ...metadata được phép tiết lộ cho caller
    }
```

This is an illustrative model; the AS needs to enforce issuer, Client, grant, token type, tenant, audience, and sender constraint policies when applicable. **The definition of `active` and metadata published by the AS must align with the RS security contract**. Do not assume that `active: true` replaces audience, scope, and record-level permission checks at the RS.

## 8. Scope and audience: the AS limits permission scope upon token issuance

The AS helps enforce the principle of **least privilege** from the moment a token is issued:

| Constraint | What must the AS do? | What must the RS do? |
| --- | --- | --- |
| **Scope** | Do not issue scopes exceeding what is permitted for the Client/grant | Check scope for the API operation, e.g., `orders.read` |
| **Audience/resource** | Bind the token to the intended RS when supported by the system | Reject tokens issued for other APIs |
| **Time** | Set a bounded lifetime, handle not-before/expiration | Do not accept expired tokens |
| **Client/subject** | Record the subject/Client matching the grant | Check context and object-level authorization |
| **Revocation** | Terminate permissions and reflect status to the verification mechanism | Recognize changes according to TTL/cache/policy |

For example, a Client is only granted `orders.read` for `orders-api`. If the Client also requests `orders.write` or wants to switch the audience to `billing-api`, the AS must **evaluate and restrict or reject** according to policy. RFC 8707 describes Resource Indicators so the Client can specify the intended resource when supported by the AS; how an AS expresses audience to an RS may vary across products.

Suppose introspection returns `active: true`, `scope=orders.read`, and the audience matches the API. When the Client calls `GET /orders/42`, the RS still must check whether the user or Client has permission to view order 42. **Scope does not replace permissions on a specific record.**

If the RS–AS contract requires a mandatory audience and the introspection response is missing `aud`, the RS must treat that as **insufficient valid evidence**, rather than implicitly assuming the token works for every RS. Required claims must be agreed upon beforehand, without "defaulting to open access" when metadata is incomplete.

## 9. The AS manages token lifetime, renewal, and revocation

### 9.1. Access token lifetime

The AS chooses a lifetime based on sensitivity, Client type, experience requirements, network, and system policy. For example, a 15-minute access token can help reduce the abuse window if exposed, but the Client will have to obtain new tokens more frequently. **There is no single fixed TTL suitable for all systems**.

With opaque tokens, expiration state can be calculated from metadata managed by the AS. The AS returns `active: false` when the token is no longer valid per endpoint policy. Cleaning up expired token records from the database is a separate operational task; **not cleaning up a record does not mean the token is still valid**.

### 9.2. Refresh tokens and renewal

The AS may issue a refresh token so the Client can request a new access token with `grant_type=refresh_token` at the token endpoint. The AS must verify that the refresh token belongs to the right Client, is still valid, the grant remains valid, sender-constraining bindings (if any) hold, and the new scope does not exceed the granted permissions. Refresh tokens **must not be sent to the RS**.

For public Clients, modern OAuth security recommendations require appropriate replay detection/prevention measures, typically via **refresh token rotation** or **sender-constrained refresh tokens**. With rotation, a new token replaces the old token; reusing an old token can trigger rejection and revocation of the token family/grant per policy. The AS needs atomic state updates to prevent two concurrent requests from consuming the same refresh token.

### 9.3. Revocation

The AS needs a mechanism to terminate the validity of an access token, refresh token, or grant when policy requires: user withdraws consent, Client is blocked, account is disabled, or token leakage is suspected. **RFC 7009** defines the revocation endpoint for Clients to request token revocation; the level of support and impact on related tokens depend on the AS.

A distinguishing aspect of opaque tokens is that the AS can reflect revocation in introspection as soon as the authoritative state has changed and becomes visible to the introspection layer. However, if the RS is holding a **cached `active: true`**, the token can still be accepted by the RS until the cache expires or is invalidated; **revocation at the AS does not guarantee every RS blocks immediately**.

### 9.4. Token lifecycle at the AS

```mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành
    Issued --> Active: Đến thời điểm được dùng
    Active --> Expired: Hết hạn
    Active --> Revoked: Thu hồi token hoặc grant
    Issued --> Revoked: Thu hồi trước khi dùng
    Issued --> Expired: Hết hạn trước khi dùng
    Expired --> [*]
    Revoked --> [*]
```

This is a logical diagram; the AS is not required to store the labels `Issued`, `Active`, `Expired`, `Revoked` in the database. **Expiration is a time-based condition; revocation is a state/policy change**. A token can be both expired and revoked, and internal status can be derived rather than stored as a single enum.

## 10. How do the AS and RS coordinate through introspection caching?

If the RS calls the AS for every API request, introspection can become a significant cost in latency and AS load. The RS can cache introspection results for a short period, provided it adheres to safety limits.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant K as Cache introspection tại RS
    participant A as Authorization Server
    C->>R: Gọi API với opaque token
    R->>K: Tra metadata đã xác minh
    alt Cache hit còn hạn
        K-->>R: active + metadata
    else Cache miss hoặc hết TTL
        R->>A: POST /introspect
        A-->>R: active + metadata theo quyền của RS
        R->>K: Lưu bản dương với TTL giới hạn
    end
    R->>R: Kiểm tra scope, audience và quyền dữ liệu
    R-->>C: Phản hồi API
```

A cache policy can cap the TTL:

```text
positive_cache_ttl = min(
    max_ttl_theo_chính_sách,
    thời_gian_còn_lại_trước_exp,
    các_giới_hạn_khác
)
```

If the AS does not return `exp`, the RS needs another sufficiently reliable contract to control TTL; when evidence is lacking, apply a conservative policy or do not cache. **TTL must not extend the lifespan of an access token**. Negative caching of `active: false`, if used, needs an appropriate TTL to avoid delaying recognition of new states in some systems.

For example, the AS revokes a token at 10:00:05, but the RS just cached `active: true` at 10:00:00 with a 30-second TTL. The RS may continue using stale metadata for some time after revocation. If the security requirement is "every RS rejects within at most 10 seconds", a 30-second TTL **does not satisfy** it without invalidation or supplemental mechanisms; even a 10-second TTL must leave budget for network synchronization, clock skew, and multi-tier systems.

The AS may emit reliable revocation events so RSs evict cache entries earlier, but authentication, delivery, and recovery after missed events must be designed. This approach is an optional architectural choice, not a mandatory requirement of RFC 7662.

## 11. What happens when the Authorization Server is unavailable?

With opaque access tokens requiring remote introspection, **the AS can lie on the hot path of the API on RS cache misses**. This creates a significant dependency on latency and availability.

| Scenario | Safe RS behavior | Consequences to handle at AS/infrastructure |
| --- | --- | --- |
| AS returns `active: false` | Reject the token, typically `401` | Do not disclose sensitive status reasons |
| AS returns `active: true`, token has sufficient bindings | Proceed to check data permissions | May cache within allowed TTL |
| Valid token but missing scope/record permission | Reject the operation, typically `403` | AS policy does not replace RS authorization |
| Introspection timeout/`5xx` and no valid cache | **Do not grant unverified access**; may report `503` per API contract | Alert on outage and control retries |
| Positive cache still valid, policy permits use | May accept cached entry after checking permissions | Stale risk must remain within committed budget |
| Positive cache expired, AS still failing | Do not self-extend cache | Design AS redundancy and clear error responses |

The AS should have **SLOs** for latency, availability, introspection throughput, and revocation propagation time. On the RS, bounded timeouts, connection pools, valid caching, concurrency limits, and backoff/jitter can be used to avoid a **retry storm**. Retries must be bounded; never replace a network error with `active: true`.

With locally verified JWT access tokens, the RS typically does not need the AS on every request once trusted verification keys are cached. In exchange, early revocation may require a denylist or additional state-checking mechanisms. JWT is a **token format**, OAuth 2.0 is an **authorization model**; an AS can issue both opaque and JWT tokens by design.

## 12. Protecting the Authorization Server as a critical security component

The AS must not only be protocol-compliant but also operationally secure because mistakes here can affect many APIs simultaneously.

### 12.1. Protecting tokens and communication

- Use **TLS** for the token endpoint, introspection, revocation, and communications carrying sensitive data. Do not pass bearer tokens or refresh tokens in URLs/logs.
- **Authenticate Clients according to Client type and grant**; do not embed `client_secret` in an SPA or mobile app and treat it as a confidential Client.
- Protect the authorization code flow with **PKCE**, validate `redirect_uri`, and bind `state` to the appropriate request session. Do not accept arbitrary redirects supplied by the Client.
- Generate opaque tokens with **high entropy**, avoiding predictable, sequential tokens or ones carrying readable sensitive data.
- Limit scope, audience, and lifetime; apply **sender-constrained tokens** (e.g., mTLS/DPoP when appropriate) if higher protection than ordinary bearer tokens is required.
- Apply authentication and authorization to introspection; do not let any party read subject metadata merely by knowing a token.

### 12.2. Protecting state and consistency

- Make revocation updates and refresh token rotation **atomic**; prevent parallel issuance of two invalid replacement tokens against policy.
- Monitor state synchronization across AS instances/regions; reduce **replication lag** risks where one introspection node returns stale results.
- Do not automatically allow tokens when the state store or introspection fails.
- Protect the secret store, token store, token fingerprints, audit logs, and Client configurations from unauthorized read/write.
- Manage token/grant lifetimes and expiration cleanup mechanisms according to retention policy.

### 12.3. Observability, operations, and audit

Metrics to monitor:

| Metric | How to use | What to avoid |
| --- | --- | --- |
| Token issuance rate, errors by grant type | Detect load spikes, misconfigured Clients, or rejected grants | Do not log raw tokens |
| Token endpoint p50/p95/p99 | Measure token issuance and renewal speed | Do not put refresh tokens into tracing |
| Introspection RPS, latency, errors/timeouts | Measure capacity to serve multiple RSs | Do not use token values as metric labels |
| Aggregate `active: true/false` ratio | Observe trends in valid and inactive tokens | Do not disclose sensitive reasons to the Client |
| Revocation propagation delay | Measure time from AS revocation to RS rejection | Do not measure only when the AS writes to the database |
| Refresh-token reuse detection | Alert on replay or races between Clients | Do not assume every reuse is an attack |
| Introspection cache hit/miss at RS | Balance AS load, latency, and revocation delay limits | Do not increase TTL while ignoring security requirements |

Internal audit logs should record issuance events, revocations, related grants/Clients, and protected correlation IDs; avoid storing raw access tokens or refresh tokens. If event correlation by token is needed, consider an internal fingerprint/HMAC with restricted key and access permissions, combined with retention limits and personal data protection policies.

## 13. Reference architecture with opaque access tokens

A common deployment design:

```mermaid
flowchart LR
    U[Người dùng] --> C[Client]
    C -->|Đề nghị cấp quyền, token và refresh| A[Authorization Server]
    A -->|Trạng thái token và grant| D[(Kho trạng thái có thẩm quyền)]
    C -->|Bearer opaque access token| R[Resource Server]
    R -->|Tra cache introspection| K[(Cache RS)]
    R -->|Introspection khi cần| A
    R -->|Kiểm tra quyền dữ liệu| B[(Cơ sở dữ liệu nghiệp vụ)]
    A -->|Thu hồi và chính sách| D
```

The **token issuance** path is Client ↔ AS; the **resource access** path is Client ↔ RS; the **opaque token verification** path is RS ↔ AS (when introspection is chosen). Each interaction must explicitly specify who authenticates, what data is exchanged, cache lifetimes, and failure behavior.

### A concrete design decision

Suppose a system has three APIs: `orders-api`, `billing-api`, and `admin-api`:

1. **The AS issues a token for `orders-api`** with `aud=https://orders-api.example.test` and `scope=orders.read`. The token cannot implicitly be used for `billing-api`.
2. **The `orders-api` RS introspects** and receives `active: true`. It still must check whether the user has permission to view the requested order.
3. **An administrator revokes permissions at 14:00**. The AS updates grant/token state; new introspection calls reflect the change.
4. **A 15-second RS cache TTL** creates a delay before revocation is noticed; the system must compare this against security limits and actual synchronization time.
5. **If the AS fails**, an RS without a valid cache must fail closed; at the same time return an error type that helps the Client distinguish infrastructure outages from expired tokens when possible.

The TTL parameters are illustrative only. The AS alone cannot guarantee that every RS detects revocation immediately; that requirement needs an **end-to-end** contract and testing covering cache, network, synchronization, and RS handling.

## 14. Design and testing checklist for the AS role

| Scenario | What to verify |
| --- | --- |
| Client requests scope exceeding permissions | AS limits or rejects, does not silently over-grant |
| Client requests token for unauthorized audience | AS rejects or applies strict policy; RS also checks audience |
| Authorization Code Flow + PKCE | Verify redirect URI, code, verifier, Client, and grant before issuing token |
| Client Credentials | Token represents the Client per policy, does not arbitrarily attach a user |
| New opaque token | RS introspects validly, receives allowed metadata, checks permissions |
| Non-existent, expired, or revoked token | AS returns `active: false` to authorized introspecting party in that context |
| Unauthenticated/unauthorized introspection caller | AS does not disclose sensitive metadata and handles auth errors properly |
| Grant/token revocation | Subsequent introspection reflects status; measure propagation delay to each RS |
| RS cache still holds `active: true` | Does not extend beyond TTL/`exp`; record actual revocation delay |
| AS timeout or state store failure | RS does not allow requests lacking evidence; metrics and alerts operate |
| Refresh token rotation | Old token invalidated, reuse handled per policy, atomic updates |
| Multi-instance AS/RS system | Regions do not tolerate stale state beyond security limits |
| JWT access token (if any) | Signature verification, issuer, audience, lifetime, keys, and revocation clearly configured |

Testing should separate **protocol correctness**, **authorization correctness**, and **failure behavior**. For example, introspection returning schema-valid JSON does not prove the system will block a token within the required time limit after an administrator revokes it.

## 15. Common misconceptions

1. **"The Authorization Server is the data API."** No. The AS issues/manages tokens; the RS serves resources and enforces access permissions.
2. **"Whatever scope the Client requests, the AS must grant."** No. The AS must apply grant, Client, and subject permission policies.
3. **"The AS only issues tokens and has nothing to do with revocation."** No. The AS typically manages state/revocation and provides mechanisms like introspection.
4. **"`active: true` is enough to call any API."** No. The RS still must check audience, scope, and data permissions.
5. **"An opaque token can be decoded to read scope like a JWT."** No. The RS needs a trusted verification source; introspection is one common approach.
6. **"HTTP 200 from introspection means the token is valid."** No. An `active: false` response can still accompany HTTP 200.
7. **"Revoking at the AS causes every RS to block immediately."** Not if the RS caches metadata or distributed state has not yet synchronized.
8. **"If the AS times out, let requests pass to preserve uptime."** No. Without sufficient valid evidence, access must not be granted.
9. **"OAuth 2.0 and JWT are two competing protocols."** No. OAuth 2.0 describes authorization, while JWT is a token format that can be used in an OAuth system.
10. **"A valid token is also proof of user login."** Not by default. OIDC addresses the identity authentication problem when needed.

## 16. Self-check questions

1. How do the Authorization Server and Resource Server differ in responsibility when a Client calls an API?
2. Why must the AS check Client, grant, scope, and audience before issuing an opaque access token?
3. In Authorization Code + PKCE, how does the AS's role differ between the authorization endpoint and the token endpoint?
4. Why cannot an opaque access token tell the RS its `exp` or `scope` by inspecting the token content itself?
5. What does introspection returning HTTP 200 with `{"active": false}` mean? How does it differ from a timeout?
6. If the AS revokes a token while the RS caches `active: true` for 30 seconds, who is responsible for ensuring a revocation target of at most 10 seconds?
7. When the AS issues a token with the right `scope=orders.read` and right audience, what else must the RS check before returning order number 42?
8. What states and limits must the AS manage so that refresh token rotation prevents or detects replay?
9. Why must introspection design account for p99 latency, cache hits, number of RSs, and AS outages?
10. When a Client uses `client_credentials`, why should the Client's token not be treated as representing a specific user?

**Takeaway:** In OAuth 2.0, the **Authorization Server** is the hub for **evaluating authorization conditions, issuing, and managing tokens**. With **opaque access tokens**, the AS is usually the authoritative source on **validity, lifetime, scope, audience, and revocation**, queried by the RS via **introspection**. However, the **Resource Server** must still verify token bindings and **authorize access to specific resources**. A secure design requires combining the AS, RS, and Client under a shared contract covering **token lifecycle, caching, revocation, monitoring, and fail-closed error handling when valid evidence is missing**.
