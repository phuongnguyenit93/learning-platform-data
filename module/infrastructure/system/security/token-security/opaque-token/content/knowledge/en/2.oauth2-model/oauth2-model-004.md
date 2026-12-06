# Authorization Server

## 1. Where does the Authorization Server sit in OAuth 2.0?

The **Authorization Server (AS)** is the component in OAuth 2.0 that **issues access tokens to a client after processing the appropriate authorization**. When an API uses **opaque access tokens**, the AS also typically retains token state and provides a mechanism for the **Resource Server (RS)** to check validity via **token introspection**.

Example: an order management application needs to call `GET /orders/123` on behalf of a user. The Authorization Server identifies the application, user, and granted permissions; it issues a token with scope `orders.read` and audience directed toward the Orders API. The Orders API receives the token, checks it with the AS, and then decides on its own whether the user is allowed to view order 123.

OAuth 2.0 has four fundamental roles:

| Role | Responsibility | Example |
| --- | --- | --- |
| **Resource Owner** | Entity with authority to grant access to resources, usually a user | Owner of the order data |
| **Client** | Application requesting access and using tokens | Sales web application |
| **Authorization Server** | Handles authorization, authenticates parties when needed, issues and manages tokens | `auth.example.com` |
| **Resource Server** | API containing protected resources and enforcing access checks | `orders-api.example.com` |

The AS and RS may be operated by the same organization but have **different responsibilities and trust boundaries**. The Resource Server must not treat an opaque string as valid merely because it has a familiar shape; the AS does not necessarily know detailed business rules such as "does the user own this order?".

**Authorization Server is not synonymous with Identity Provider (IdP).** An AS may rely on an IdP to authenticate users. OAuth 2.0 defines the access delegation mechanism; if the client needs to know the logged-in identity, OpenID Connect (OIDC) adds an ID token and user authentication rules. **An access token is meant for calling a Resource Server, not as proof of login for the client.**

## 2. What is the AS responsible for?

In a system issuing **opaque access tokens**, the AS typically performs these functional groups:

| Function | What does the AS need to do? | What must the RS still do? |
| --- | --- | --- |
| **Client registration and identification** | Manage `client_id`, redirect URIs, allowed grants, client authentication methods | Do not infer a token is valid solely from the client name |
| **Authentication and authorization consent** | Authenticate users when the grant requires it; obtain consent or apply organizational authorization policies | Check permissions on actual resources |
| **Token issuance** | Determine subject, client, scope, audience, lifetime; generate and store tokens | Accept tokens per the Bearer standard or appropriate mechanism |
| **Validity tracking** | Check whether a token exists, is expired, revoked, or blocked | Verify introspection results or another trusted mechanism |
| **Introspection** | Provide status and metadata permitted for disclosure to the RS | Check `active`, audience, scope, and related conditions |
| **Revocation** | Allow invalidating tokens per policy; handle related refresh tokens/sessions | Do not continue using cached results beyond permitted limits |
| **Operations, auditing** | Protect secrets, log events, apply rate limits, and detect anomalies | Protect tokens, client/API logs, and fail-safe denial decisions |

Not every AS is required to implement **introspection** or **revocation**: these endpoints are specified in extension standards and must be supported/configured in the specific product. Nor is there an OAuth 2.0 requirement that every AS must issue tokens in the same format.

## 3. Internal architecture of an Authorization Server

A design typically has the following logical components:

~~~mermaid
flowchart TD
    C[Client] --> A[Authorization Endpoint]
    C --> T[Token Endpoint]
    A --> L[Đăng nhập / Consent / Policy]
    T --> P[Kiểm tra grant và client]
    L --> G[Token Service]
    P --> G
    G --> S[(Token Store)]
    R[Resource Server] --> I[Introspection Endpoint]
    I --> P
    I --> S
    C --> V[Revocation Endpoint]
    V --> P
    V --> S
~~~

These components are **logical roles**, which can reside in a single application, multiple services, or a dedicated IAM product:

- **Authorization endpoint** handles browser-based authorization requests when applicable, e.g. `/oauth2/authorize`; checks client, redirect URI, user authentication, consent, and creates an authorization code.
- **Token endpoint** (e.g. `/oauth2/token`) receives a code, refresh token, or other grant, verifies the proof, and issues tokens.
- **Client registry** stores registered metadata: client type, exact redirect URIs, allowed grant/response types, client authentication method, and scope and resource limits.
- **Policy/consent engine** decides what scope of permissions may be granted for each client, user, and API.
- **Token service + token store** creates unpredictable tokens, stores grant metadata and state, and provides secure lookup.
- **Introspection endpoint** (RFC 7662) returns status and appropriate metadata to authorized querying Resource Servers.
- **Revocation endpoint** (RFC 7009) processes token revocation requests if implemented.
- **Audit/monitoring** records issuance, revocation, and verification failure events in a way that does not disclose tokens/secrets.

In deployment, the AS needs backup, recovery, secret encryption, and state synchronization mechanisms. With opaque reference tokens, **the Token Store is a direct dependency of the validity-checking path**.

## 4. Authorization Code + PKCE flow: AS issues tokens for user applications

For user-login applications, **Authorization Code grant combined with PKCE (Proof Key for Code Exchange)** is the common flow recommended by modern OAuth security guidelines.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant AS as Authorization Server
    participant RS as Orders API
    U->>C: Yêu cầu xem đơn hàng
    C->>C: Tạo state, code_verifier và code_challenge
    C->>AS: /authorize: client_id, redirect_uri, scope, state, PKCE
    AS->>U: Xác thực, hiển thị consent khi cần
    U-->>AS: Hoàn tất xác thực và ủy quyền
    AS-->>C: Redirect với authorization code và state
    C->>AS: /token: code, redirect_uri, code_verifier (+ client auth khi cần)
    AS->>AS: Kiểm tra code dùng một lần, PKCE, client, grant
    AS-->>C: Opaque access token (+ refresh token nếu cấp)
    C->>RS: Authorization: Bearer token
    RS->>AS: Token introspection
    AS-->>RS: active + scope + audience + metadata
    RS-->>C: Kết quả sau kiểm tra quyền API và dữ liệu
~~~

### Step 1: Client constructs the authorization request

The Client generates a `code_verifier` with sufficient entropy and computes:

~~~text
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
code_challenge_method = S256
~~~

The Client must retain `code_verifier` to use when exchanging the code; the AS only sees `code_challenge` in the initial request. `state` is an anti-redirect-forgery/CSRF value generated by the client and matched when receiving the callback. Do not confuse `state` with `code_verifier`: they serve different purposes.

Illustrative request (wrapped):

~~~http
GET /oauth2/authorize?response_type=code
  &client_id=shop-web
  &redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback
  &scope=orders.read
  &state=<random-state>
  &code_challenge=<base64url-sha256-challenge>
  &code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
~~~

In actual HTTP, the entire query string sits on **one URL line**; the line breaks above are only for readability. The Authorization Server must verify `client_id`, registered `redirect_uri`, grant type, requested scope, and other policy conditions. If **resource indicators** (RFC 8707) are allowed, the request may also specify the target resource using the `resource` parameter.

### Step 2: AS processes login and authorization

The AS may authenticate the user directly or federate with an external IdP, then determine the permissions allowed to be granted. Consent may appear or be replaced by organizational policy in appropriate cases.

The AS **does not automatically grant every scope the client requests**. Granted permissions must remain within the bounds of the client, user, and resource policy. The authorization code must be short-lived, **single-use**, and bound to the client, redirect URI, and PKCE of the initial request.

### Step 3: Client exchanges the code for a token

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=<single-use-code>&
redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback&
client_id=shop-web&
code_verifier=<original-random-verifier>
~~~

The example shows a **public client** with PKCE; in the case of a **confidential client**, the AS also requires client authentication per its registered method (e.g., private_key_jwt or a client secret in an environment able to keep secrets). PKCE **does not replace client authentication** for confidential clients.

The AS checks that the code is valid/unused/unexpired, bound to the right client and redirect URI, and matches the challenge against the verifier. If successful, the AS marks the code as used and issues tokens:

~~~json
{
  "access_token": "vAq3Rq...opaque-random-value",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
~~~

This is an illustrative response: `expires_in: 900` is 900 seconds and does not mean all tokens live for 15 minutes. The AS **may** additionally issue a `refresh_token` if the client type, grant, and policy permit. The token value in the example is not usable in practice.

**The Client must not use the access token to infer login identity on its own.** The Client uses the token to call the RS; the RS verifies the token via the mechanism agreed with the AS.

## 5. Other grants the AS must handle differently

OAuth 2.0 does not mean every token represents a user.

| Grant or scenario | Who is authorized? | What does the AS need to check? | Key note |
| --- | --- | --- | --- |
| **Authorization Code + PKCE** | User delegates permissions to client | Code, PKCE, client, redirect URI, scope, consent/policy | Suitable for user-interactive applications |
| **Client Credentials** | Client accesses on its own behalf | Client authentication, permitted grant, allowed scope/resource | Do not assume the token has an end-user |
| **Refresh Token** | Renews previously granted permissions | Valid refresh token, client binding, session/grant state, rotation policy | A new access token can be issued with controlled permissions or lifetime |

Example for an internal service using client credentials:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <encoded-confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
~~~

The AS authenticates the service and issues a token for the Inventory API with the appropriate audience. With this grant, `sub` may represent the client/service depending on the contract; the RS **must not assume `user_id` is always present**.

The implicit and Resource Owner Password Credentials flows carry significant risks and are not recommended for new OAuth 2.0 designs under OAuth 2.0 Security BCP (RFC 9700). New designs should choose a supported grant fitting the scenario and adhere to corresponding security guidelines.

## 6. How does the AS issue opaque access tokens?

An opaque token is a string that the Resource Server **cannot reliably self-interpret** into access permission claims. A common model is a **reference token**: a random string serving as a lookup key to state at the AS.

The process may include:

1. Determine the approved grant, client, subject (if any), and actually granted scope and audience.
2. Determine the lifetime and token constraints such as token type, revocability, and sender-constraining if used.
3. Generate the token from a **CSPRNG**, e.g., 32 random bytes (about 256 bits of entropy), then Base64url-encode for safe transport.
4. Write the record into the Token Store using a secure index; an **HMAC of the token** can be stored instead of the raw token to limit damage if data is exposed.
5. Return the token in a successful response over HTTPS; do not place the token in URLs or logs.

Pseudocode:

~~~text
handle = BASE64URL(CSPRNG(32 bytes))
lookup_key = HMAC_SHA256(as_lookup_secret, handle)

store[lookup_key] = {
  client_id: "shop-web",
  subject_id: "user-42",
  grant_id: "grant-7",
  scope: ["orders.read"],
  audience: ["https://api.example.com/orders"],
  issued_at: now,
  expires_at: now + 900 seconds,
  revoked_at: null,
  token_type: "Bearer"
}

return { access_token: handle, token_type: "Bearer", expires_in: 900 }
~~~

This is an **illustrative design**, not a mandatory OAuth 2.0 structure. Components such as lifetime, token storage method, revocation capability, token format, and endpoints are implementation choices that must be aligned with RSs.

Note: an "opaque" token **is not necessarily encrypted**. Its security significance lies primarily in unpredictability, how the token is protected in transit/storage, the verification mechanism, and accompanying permission policies. When it is a **Bearer token**, anyone holding the token string can present it for access while the token remains accepted; risk can be reduced with short-lived tokens or **sender-constrained tokens** such as mTLS/DPoP when supported system-wide.

### Does the AS choose opaque or JWT access tokens?

The AS can issue **opaque reference tokens** or **signed JWT access tokens**. The choice changes how the RS validates and how the AS operates, even though the AS's authorization responsibilities remain the same:

| AS Decision | Opaque reference token | Self-contained JWT access token |
| --- | --- | --- |
| Issuance format | Generate unpredictable string and store state for lookup | Create claims, sign with AS key; manage keys and publish appropriate verification keys |
| How RS typically verifies | Introspection or trusted state-lookup mechanism | Verify signature, issuer, audience, expiration, and required claims |
| Early revocation | AS changes state; RS sees it when lookup/cache refreshes | If RS only checks offline, early revocation requires additional mechanisms |
| Load on AS | Increases with introspection requests if uncached | Fewer online lookup requests when RS has verification keys |
| Metadata inside token string | Usually no data for RS to read | Claims are readable; signing **does not encrypt** the payload |

JWTs can also be supported by the AS for introspection; there is no mandatory rule that every JWT must be verified offline. The AS must publish a clear **token contract** for each Resource Server to prevent an RS from decoding or trusting fields of an opaque token it has no authority to interpret.

### Why should the AS manage tokens by grant?

One grant can spawn multiple access tokens through re-issuance or refreshes. If only `token -> active` is stored, revoking an entire session or handling a reused refresh token becomes hard to control. Linking tokens to a `grant_id` or "token family" helps the AS enforce policies:

- Revoke a single access token individually.
- Revoke all tokens associated with a grant/session.
- Revoke or rotate refresh tokens, detect replay, and restrict further issuance.
- Track denial reasons or anomalous activity in audits.

Revocation scope is a **specific policy rule**; it must not be assumed that revoking one access token automatically blocks every refresh token.

## 7. AS responds to introspection for the Resource Server

When an RS receives an opaque access token, it typically sends a **token introspection** request to the AS per **RFC 7662**. This is **server-to-server** communication; the AS must protect the endpoint with appropriate authentication/authorization and TLS.

Example request:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <encoded-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

`token_type_hint` is an optional hint parameter; it does not make a token valid. The AS authenticates the identity of the client performing introspection and checks whether it **is permitted to know this token's status**. An RS must not arbitrarily query sensitive metadata of tokens issued for other APIs unless policy permits.

### How does the AS determine `active`?

With a reference token model, the AS typically performs logic equivalent to:

~~~text
function introspect(token, caller):
    require authenticated_and_authorized(caller)
    record = tokenStore.find(HMAC_SHA256(as_lookup_secret, token))

    if record missing:
        return { active: false }
    if record.revoked_at != null:
        return { active: false }
    if now >= record.expires_at:
        return { active: false }
    if grant_or_client_has_been_disabled(record):
        return { active: false }
    if not caller_may_introspect_this_token(caller, record):
        return { active: false }

    return allowed_metadata_for_caller(record)
~~~

Individual systems may have additional conditions such as `not_before`, unactivated tokens, or client constraints. The pseudocode only illustrates how an AS **can** implement it; RFC 7662 does not mandate every internal criterion named as above.

Example response:

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "exp": 1893456000,
  "iat": 1893455100
}
~~~

- `active` is the mandatory Boolean field of the response per RFC 7662.
- `scope` is a space-separated string of scopes, e.g., `orders.read orders.write`.
- `aud` can be a string or an array; `exp`/`iat` are Unix timestamps (seconds) when returned.
- Aside from `active`, metadata fields are **optional** per the RFC. The AS must align with the RS on representation and which fields are required by internal policy, especially audience and issuer.

Invalid, expired, revoked tokens, or tokens whose status should not be disclosed may return:

~~~json
{"active": false}
~~~

**HTTP 200 from the introspection endpoint does not mean the token is still valid:** even `{"active":false}` can be an HTTP 200 response. Conversely, timeouts, 5xx, RS authentication errors, or TLS failures are **endpoint call errors**, and must not be automatically turned into `active: true` or mistaken for a verified decision.

The AS only confirms **the token was issued and is currently active per AS policy**; the decision on whether a specific order object can be accessed still lies with the Orders API. With `active: true`, the RS proceeds to check audience, scope, expiration (if present), sender-constraining conditions, and business permissions.

## 8. AS issues scope and audience under the least-privilege principle

Two fields are often misunderstood:

| Concept | What does the AS decide? | What must the RS check? |
| --- | --- | --- |
| **Scope** | Which group of operations is the client granted, per grant and policy? | Which scope does the endpoint require; does the token have sufficient scope? |
| **Audience / resource** | Toward which Resource Server is the token issued? | Was the token issued specifically for this API? |
| **Subject / client** | To which principal and client was access granted? | Is the caller model right and is permission granted for the specific record? |

Example:

~~~text
Client muốn: scope = "orders.read orders.write"
Người dùng đồng ý: scope = "orders.read"
Chính sách AS giới hạn: scope = "orders.read"

Token được cấp:
  scope = "orders.read"
  aud   = "https://api.example.com/orders"
~~~

The Orders API may accept the token to view orders (if the user has permission) but must reject create/edit operations requiring `orders.write`. The Payments API must not accept that token merely because it was issued by **the same AS**.

Per RFC 8707, a client can declare a **resource indicator** via the `resource` parameter to help the AS issue a token for the exact target resource. The `aud` field is one way to represent audience in metadata/introspection; the actual audience-binding mechanism depends on the AS and RS contract. **Not every opaque token contains a directly readable `aud`.**

With multi-tenant setups or multiple ASs, the RS must check the exact configured **issuer**. Do not use a dynamic introspection endpoint taken from external parameters or an untrusted token value.

## 9. Expiration, refresh tokens, and revocation on the AS side

Tokens typically have logical states:

~~~mermaid
stateDiagram-v2
    [*] --> Active: AS phát hành
    Active --> Expired: Đến thời điểm hết hạn
    Active --> Revoked: Thu hồi theo chính sách
    Active --> Disabled: Grant / client không còn hiệu lực
    Expired --> [*]
    Revoked --> [*]
    Disabled --> [*]
~~~

**Natural expiration:** The Token Store can store `expires_at`. When a token expires, the AS returns `active: false` in introspection, even though the physical record might only be purged later.

**Refresh tokens:** When the grant allows, the client can use a refresh token to obtain a new access token without repeating the full user-interactive flow. The AS verifies the refresh token, grant state, client binding, and policy. For public clients, modern security guidelines require measures such as **refresh token rotation** or **sender-constraining** to detect/reduce replay risks. Rotation must safely handle when an old token is reused; the response may be revoking the entire token family depending on policy.

**Revocation per RFC 7009:** If a revocation endpoint is implemented, the AS allows the client to submit the token to be revoked over a protected connection after satisfying authentication/authorization conditions. Example:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<token-to-revoke>&token_type_hint=refresh_token
~~~

The request above illustrates a **confidential client**; public clients have other identification/binding mechanisms depending on the AS. Per RFC 7009, a success response can be identical whether the token was already revoked or does not exist, to avoid status disclosure. The revocation endpoint does not replace permission verification on the RS.

An important operational point: **the AS marking a token as revoked does not mean every RS stops accepting it immediately**. An RS that cached an `active: true` result may still accept the token until the cache TTL expires. The AS and RS must agree on a "maximum revocation latency" target, caching policy, and early cache-clearing mechanisms if needed.

## 10. AS and RS coordinate for both security and availability

Introspection creates a network dependency: if the RS must ask the AS on every request, RS performance and availability are affected by the AS, the Token Store, and the network between the two systems.

| Operational issue | How the AS handles it | How to coordinate with the RS |
| --- | --- | --- |
| **High load at introspection** | Scale endpoint, optimize token lookup, connection pooling, appropriate rate limits | Cache valid results with short TTL, coalesce multiple requests for the same token |
| **AS failure or connection loss** | Deploy HA, health checks, timeouts, monitoring, and failover | If no valid cached result exists, **do not grant access based on guesswork** |
| **Revocation not yet propagated** | Update state consistently; consider invalidation/events | Cache TTL bounded by `exp` and revocation target |
| **Slow or failing Token Store** | Efficient lookup indexes, consistent DB/replica operations, latency alerts | Set bounded timeouts/retries, do not retry infinitely |
| **Multiple network zones/tenants** | Define issuer, audience, verification paths, and data boundaries | Do not accept introspection results from an untrusted tenant's AS |
| **Token exposure incident** | Support revocation and monitor anomalous behavior | Do not log Bearer tokens, require HTTPS, consider sender-constrained tokens |

### Example cache limit

An RS might set a positive `active: true` cache for at most 30 seconds (strictly an **illustrative assumption**), and never cache past expiration time:

~~~text
ttl = max(0, min(
    max_introspection_cache_ttl,
    token_expiry - now - clock_safety_margin
))
~~~

If the AS returns different results depending on which RS calls introspection, the cache key must distinguish both the token **and the Resource Server context**. Do not share a result qualified for the Orders API with the Payments API. Timeout/5xx errors are not `active:false` and should not be cached as a token concluded to be invalid.

A **fail closed** strategy at the RS means when verification cannot be completed and no valid cache remains, the RS does not grant access. The API can return an appropriate infrastructure error (e.g., HTTP 503) to distinguish from an invalid token (typically 401) or insufficient scope (typically 403).

### Metrics to monitor

- Latency and error rate of `/token`, `/introspect`, `/revoke`; be careful to separate invalid requests from server errors.
- Number of tokens issued, average lifetime, refresh token usage rate, refresh token reuse/replay.
- Introspection `active: false` rate, rejections due to client/issuer/audience mismatch.
- Token Store load, regional replication lag, revocation event backlog.
- Delay from AS revocation until RSs stop accepting the token, measured via controlled testing.

Log only **audit identifiers** or appropriately processed token fingerprints; do not output raw bearer tokens, client secrets, authorization codes, or refresh tokens into logs.

## 11. Common mistakes when designing an Authorization Server

| Mistake | Risk | Correct design |
| --- | --- | --- |
| Generating tokens from timestamps, emails, or sequential IDs | Tokens can be guessed | Use a CSPRNG with sufficient entropy |
| Granting all requested scopes | Client gets permissions beyond what is needed | Restrict by client registration, grant, user, resource, and policy |
| Not binding tokens to an audience | Token for API A is used at API B | Bind clear resource/audience and require RS verification |
| Allowing multiple clients to share a static secret | Hard to distinguish, revoke, audit | Register clients and manage credentials independently |
| Allowing loosely validated redirect URIs | Authorization code leakage | Register/match exact redirect URIs per standard policy |
| Not using PKCE for public client authorization codes | Vulnerable to exploitation if code is intercepted | Use PKCE S256 and single-use, short-lived codes |
| Public introspection without authentication/authorization | Exposes token status and metadata | Authenticate RS and limit returned data by caller |
| Automatically returning `active:true` when DB/introspection fails | Unauthorized access | Fail closed and operate HA |
| Caching valid tokens too long, ignoring revocation | Leaked tokens remain usable | Finite TTL, bounded by `exp`, invalidation mechanism when needed |
| Using access tokens as ID tokens or storing in URLs/logs | Purpose confusion and potential token leakage | Separate OAuth/OIDC cleanly, use HTTPS, and protect tokens |

The AS must prevent **token substitution** and context misuse through client binding, grant binding, resource/audience binding, and verification at appropriate endpoints. Scope checks by the RS cannot replace detailed data-level permission checks.

## 12. Complete design scenario: Orders API and Payments API

Suppose a system consists of an AS `https://auth.example.com`, a web app `shop-web`, Orders API, and Payments API:

1. The AS registers `shop-web` with allowed redirect URIs and Authorization Code + PKCE; restricts requestable permissions.
2. The Client requests `orders.read`, targeting `https://api.example.com/orders`. The user completes authorization.
3. The AS issues opaque token `A`, storing `scope=orders.read`, `aud=Orders API`, 15-minute lifetime, and active status.
4. The Client sends `A` to the Orders API. The API introspects with the AS, receives `active:true` and metadata, then checks permission to access the specific order before returning data.
5. If the client tries to call the Payments API using `A`, the Payments API must reject it due to audience mismatch, **even though the AS issued the token and it has not expired**.
6. When the user revokes permissions, the AS marks the related token/authorization inactive. New introspection returns `active:false`; previously cached RS entries may only be used within agreed limits.

An integration test suite should verify at least the following cases:

| Scenario | Expected result |
| --- | --- |
| Non-existent random token | Introspection returns `active:false` |
| Expired or revoked token | Introspection returns `active:false` |
| Unauthenticated RS or RS not authorized to query | AS rejects introspection or withholds data per policy |
| Token with read scope but API requires write scope | RS rejects (typically 403) |
| Orders API token used at Payments API | RS rejects due to wrong audience |
| Token has right scope/audience but caller does not own the order | RS rejects per business permissions |
| AS temporarily down, RS has no valid cache | RS denies access; returns appropriate infrastructure error |
| Token just revoked, RS still has positive cache | Can only continue being accepted within defined TTL and policy limits |

This is the boundary of responsibilities to remember when designing **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**: **the Authorization Server decides token issuance, status, and granted permissions; the Resource Server decides whether to accept the token for the current API and data operation.** With opaque tokens, introspection is a standardized way for the RS to query that status, carrying trade-offs in latency, caching, and fault tolerance.

## Reference Standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, authorization endpoint, token endpoint, and grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): passing Bearer tokens and Resource Server error handling rules.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): protecting the Authorization Code grant.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): how the RS asks the AS about token status.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation protocol.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): publishing AS endpoint metadata and capabilities.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): specifying the target Resource Server.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security guidelines.
