# Authorization Grant Flows

## 1. What problem do authorization grant flows solve?

Suppose a task management application wants to call the API `https://api.example.com/v1/tasks` on a user's behalf. The API needs to know **whether this request has been granted access**, yet the application should not collect and forward the user's password to the API. **OAuth 2.0** provides a mechanism for an application (Client) to receive an **access token** from an **Authorization Server (AS)** and then present that token to a **Resource Server (RS)**.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, we focus on the case where the AS issues an **opaque access token**: a token string not directly interpreted by the RS to deduce identity or permissions. The RS can use **token introspection** to ask the AS about status and metadata, then decide on its own whether to allow or deny API access based on **scope, audience, expiration, and business policy**.

Two processes must be separated:

1. **Authorization and token issuance (authorization/grant flow):** the Client goes through an OAuth flow to request a token at the AS.
2. **Token usage and verification (resource access):** the Client sends the access token to the RS; the RS verifies the token and checks access policies.

The **opaque or JWT** format is a choice of representation and verification method for the access token, **not a type of authorization grant**. The same Authorization Code flow can issue an opaque access token or a JWT access token depending on AS configuration.

> OAuth 2.0 is primarily an **access delegation** framework. If an application also needs to authenticate users and obtain standardized login information, that need is usually addressed by **OpenID Connect (OIDC)**; an OIDC **ID token** does not replace an access token when calling APIs.

## 2. Roles, endpoints, and data flowing through the flow

| Concept | Role in the flow | Example |
|---|---|---|
| **Resource Owner** | Entity with authority to grant access to resources; usually a user in interactive flows. | User who owns the tasks. |
| **Client** | Application requesting permissions, receiving access tokens, and calling APIs. | `tasks-web` or a backend service. |
| **User Agent** | Browser/interactive system the user uses to go through the authorization step. | Browser opening the AS login page. |
| **Authorization Server (AS)** | Verifies authorization conditions, issues tokens, and may provide introspection/revocation. | `https://auth.example.com`. |
| **Resource Server (RS)** | Provides protected resources and decides whether to serve requests. | `https://api.example.com`. |
| **Authorization Endpoint** | Where the user agent is directed to initiate the authorization step of an interactive flow. | `GET /oauth2/authorize`. |
| **Token Endpoint** | Where the Client exchanges an authorization code or valid grant to receive an access token. | `POST /oauth2/token`. |
| **Introspection Endpoint** | Where an authorized RS requests verification of a token's status/metadata. | `POST /oauth2/introspect`. |
| **Revocation Endpoint** | Where an authorized client requests the AS to revoke a token per AS policy. | `POST /oauth2/revoke`. |

The path names above are illustrative only; real systems must obtain exact endpoints from AS configuration or metadata.

### Values to distinguish

- **Authorization grant:** proof/mechanism the Client uses to request an access token, such as an authorization code or `client_credentials`. It is not an access token to send to the RS.
- **Authorization code:** short-lived, single-use code exchanged by the Client at the token endpoint. A code is not an access token and must not be put in the API's `Authorization: Bearer` header.
- **Access token:** authorization credential for the Client to call the RS. An illustrative opaque token like `opq_M7T9V3_example` is only an example string; permissions must not be read from its characters.
- **Refresh token:** credential for the Client to request a new access token at the **AS**, when issued. Never use a refresh token to call the RS.
- **Scope:** permission range, such as `tasks:read` or `tasks:write`; does not automatically mean permission to access every record.
- **Audience (aud):** target API/resource where the token is permitted to be used. Scope describes *type of permission*; audience describes *where the token is used*.
- **Client authentication:** the AS authenticating a confidential client, such as via mTLS or client credentials; distinct from a user logging in.
- **Token lifetime/expiration:** validity period enforced by the AS; tokens can also be revoked before expiration.

## 3. Choosing the appropriate authorization grant flow

| Flow (grant) | Suitable scenario | User interaction? | Security notes |
|---|---|---|---|
| **Authorization Code + PKCE** | Web, mobile, desktop apps logging in via browser and requesting user-delegated permissions. | Usually yes, unless the AS already has a session or pre-existing approval mechanism. | Prefer PKCE with `S256`; validate `state`/session binding; avoid leaking codes and tokens. |
| **Client Credentials** | Backend services calling APIs using the application's own permissions, not representing a specific user. | No. | Use a client with secure authentication; never put client secrets in browser JavaScript. |
| **Device Authorization Grant** (RFC 8628) | TVs, CLIs, or input-constrained devices; user authorizes via another device. | Yes on another device. | Use `device_code`/`user_code`, poll at specified intervals; do not confuse them with access tokens. |
| **Refresh Token Grant** | Exchange a valid refresh token for a new access token without immediately requiring re-authorization. | Usually no. | Available only when the AS issues refresh tokens; control storage and rotation by client type. |

**Avoid using two legacy patterns for new applications:**

- **Implicit Grant:** returns access tokens via the front channel (browser); OAuth 2.0 Security Best Current Practice recommends against using it.
- **Resource Owner Password Credentials Grant:** Client receives the user's password directly; OAuth 2.0 Security Best Current Practice requires not using it.

In a real system, the AS may support multiple grants; Clients must be configured with the exact allowed flow types, redirect URIs, scopes, and target resources.

## 4. Authorization Code + PKCE flow: step by step

This is the typical flow when a user allows an application to access an API. Assumed example:

- AS: `https://auth.example.com`.
- Client: application `tasks-web` at `https://app.example.com`.
- Registered Redirect URI: `https://app.example.com/callback`.
- RS: `https://api.example.com`.
- Requested permission: `tasks:read`.

### 4.1. Diagram of the full flow

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant B as Trình duyệt
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Yêu cầu kết nối dữ liệu công việc
    C->>C: Tạo state, code_verifier, code_challenge
    C-->>B: Chuyển hướng đến authorization endpoint
    B->>AS: response_type=code, scope, state, code_challenge
    AS->>U: Xác thực và xin chấp thuận nếu cần
    U-->>AS: Hoàn tất bước cấp quyền
    AS-->>B: Redirect với authorization code và state
    B->>C: Gọi redirect_uri kèm code, state
    C->>C: Kiểm tra state, lấy code_verifier đã lưu
    C->>AS: Đổi code + code_verifier tại token endpoint
    AS-->>C: Opaque access token (có thể có refresh token)
    C->>RS: GET /v1/tasks với Bearer access token
    RS->>AS: Introspection (RS xác thực)
    AS-->>RS: active, scope, aud, exp, ...
    RS->>RS: Kiểm tra quyền API và tài nguyên
    RS-->>C: Trả kết quả hoặc lỗi truy cập
```

**Front channel** is the part of requests/redirects passing through the user agent; **back channel** is direct, protected communication between the Client and token endpoint, or between the RS and introspection endpoint. Never send client secrets or `code_verifier` in redirect URLs.

### 4.2. Preparing PKCE and state

Before redirecting, the Client generates data specific to **each authorization session**:

1. Generate a random `code_verifier` with sufficient entropy; store temporarily only at the Client and bind to the pending request.
2. Compute `code_challenge = BASE64URL(SHA256(code_verifier))`, choosing `code_challenge_method=S256`.
3. Generate an unpredictable `state` and bind it to the browser/session context to match upon return. Specific CSRF defenses also depend on application design.
4. Choose least-privilege scopes and target resource. If the AS supports **Resource Indicators** (RFC 8707), the Client can send `resource` to specify the target API.

PKCE prevents someone who intercepts an **authorization code** from exchanging it for a token without the corresponding `code_verifier`. PKCE **does not replace** response authentication/verification and secure session management.

### 4.3. Redirecting to the Authorization Endpoint

The Client constructs an authorization request as follows (values shortened for readability):

```http
GET /oauth2/authorize?response_type=code&client_id=tasks-web&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&scope=tasks%3Aread&state=st_9hZ_example&code_challenge=ch_QwExample&code_challenge_method=S256&resource=https%3A%2F%2Fapi.example.com HTTP/1.1
Host: auth.example.com
```

Here `code_challenge=ch_QwExample` is only an illustrative placeholder, **not a valid SHA-256 output**. In real code it must be computed accurately from `code_verifier`. The `resource` parameter is optional, sent only when supported by the AS; `redirect_uri` must match registration and AS validation policy.

The AS receives the request, identifies the Client, verifies the redirect URI and scope policy, then authenticates the user and obtains consent if needed. Not every invocation shows a login or consent screen: the AS may already hold an authenticated session or previously approved permissions.

### 4.4. AS returns the Authorization Code via redirect

If authorization succeeds, the AS redirects the user agent to the registered redirect URI:

```http
HTTP/1.1 302 Found
Location: https://app.example.com/callback?code=ac_H2k_example&state=st_9hZ_example
```

The Client **must match `state`** against the value belonging to the initiated request and handle errors/mismatches. An authorization code has a short lifetime, is single-use, and is bound by the AS to the Client and redirect URI per protocol requirements. Do not store codes in logs, analytics, or uncontrolled public URLs.

### 4.5. Exchanging the code for an opaque access token

The Client sends a request over HTTPS to the token endpoint:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=ac_H2k_example&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&client_id=tasks-web&code_verifier=cv_original_example
```

The example assumes the Client is a **public client**, so it uses no static client secret. A **confidential client** must authenticate at the token endpoint using the method required by the AS, in addition to the grant's required parameters. The `code_verifier` value is the original string created in step 4.2, not the challenge.

The AS verifies code validity and single-use status, client binding, redirect URI, PKCE result, and other conditions. If valid, the AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_M7T9V3_example",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "tasks:read",
  "refresh_token": "rt_B8p_example"
}
```

`access_token` is an **opaque token**: the Client does not rely on the string's content to determine permissions. `expires_in=300` indicates the communicated lifetime in **seconds**; `refresh_token` is optional and may not be issued by the AS. If the AS only permitted `tasks:read`, the Client must not assume it has `tasks:write`.

### 4.6. Client calls the API and RS introspects the token

The Client calls the API:

```http
GET /v1/tasks HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_M7T9V3_example
```

With the verification model for opaque tokens via introspection, the RS sends the token to a trusted AS endpoint; the RS uses an appropriate authentication method:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <thong-tin-xac-thuc-rieng-cua-RS>
Content-Type: application/x-www-form-urlencoded

token=opq_M7T9V3_example&token_type_hint=access_token
```

The AS may return metadata such as:

```json
{
  "active": true,
  "scope": "tasks:read",
  "client_id": "tasks-web",
  "sub": "user-42",
  "aud": "https://api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "iat": 1893455700,
  "token_type": "Bearer"
}
```

In this response, `exp` and `iat` are **Unix timestamps in seconds**, used as standalone example values. Fields other than `active` may be optional depending on the AS and metadata-sharing policy; the RS must not assume all ASs return the exact fields or value types shown in the example.

The RS must perform **authorization checks** before returning data:

1. Only accept results from a trusted AS, over a secure connection and authentication mechanism; `active` must be Boolean `true`.
2. Check that **audience** includes its own API; when the AS provides issuer, match issuer against trusted configuration. If the contract requires a field that the AS does not provide, treat this as an integration/policy error rather than silently ignoring it.
3. Check expiration and limit cache duration; verify scope contains `tasks:read`.
4. Check whether the user/principal has permission to access **the specific task** per application policy.

When `active=false`, the token must not be accepted; the RS cannot reliably deduce the reason from this value (unknown token, expired, revoked, or not permitted to know information). `active=true` also does not mean the Client may call **every** API.

## 5. Client Credentials flow: authorizing a service

For system tasks, such as `scheduler-service` needing to call `GET /v1/system-jobs`, no end-user is involved. The AS can issue a token based on the identity and permissions granted to **the client itself**.

```mermaid
sequenceDiagram
    participant C as Backend client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: POST /oauth2/token (client_credentials + client auth)
    AS->>AS: Xác thực client và xác định scope
    AS-->>C: Opaque access token
    C->>RS: Gọi API với Bearer token
    RS->>AS: Introspect access token
    AS-->>RS: active, client_id, scope, aud, exp
    RS->>RS: Kiểm tra quyền dành cho service
    RS-->>C: Kết quả hoặc lỗi phân quyền
```

Example request to the token endpoint using **HTTP Basic client authentication** (the string in the header is illustrative only):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <base64-client-id-va-secret>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=system-jobs%3Aread
```

The response may be:

```json
{
  "access_token": "opq_SVC71_example",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "system-jobs:read"
}
```

**Notes:**

- `client_credentials` is strictly for clients with an appropriate authentication method (normally **confidential clients**); never embed client secrets in public frontends.
- The token represents permissions of the **application/service**. Do not assume `sub` is a user or let the task claim user data ownership permissions.
- A refresh token is not normally needed in the Client Credentials flow: the client can authenticate and request a new access token when expired; RFC 6749 recommends **not issuing refresh tokens** in this grant.
- The issued opaque access token is still verified by the RS and checked for **scope, audience, and expiration** just like user-involved flows.

## 6. Device Authorization and Refresh Token: two related flows

### 6.1. Device Authorization Grant

For devices inconvenient for entering passwords (TVs, CLIs), the **Device Authorization Grant** (RFC 8628) separates where login is initiated from where the user confirms:

1. The Client on the device requests `device_code` and `user_code` from the **device authorization endpoint**.
2. The device displays the verification address (`verification_uri`) and `user_code` for the user to open on a phone/computer.
3. The user authenticates and consents at the AS on the secondary device.
4. The original Client **polls** the token endpoint per `interval`, handling responses such as `authorization_pending` or `slow_down` per the standard.
5. Once authorized, the Client receives an access token; if opaque, the RS still verifies via introspection per policy.

`device_code` and `user_code` **are not access tokens**. The design must defend against phishing by displaying the exact AS domain and protecting the verification process.

### 6.2. Refresh Token Grant

When an access token expires, the Client can use a refresh token **if issued by the AS**:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_B8p_example&client_id=tasks-web
```

The example assumes a public client per AS-supported mechanisms. Confidential clients must still authenticate appropriately, and the AS may require additional or modified parameters.

The AS checks the refresh token, client binding, permissions, and current policy; the AS may return a new opaque access token and a **new refresh token** if rotation is applied. A refresh token is powerful because it can obtain new tokens: protect it according to client type (secure storage, reasonable lifetime, token rotation, or sender constraining per applicable rules). **Never send refresh tokens to the RS.**

## 7. Scope, audience, and actual access permissions

Suppose a Client requests two permissions: `tasks:read` and `tasks:write`; the AS may approve only `tasks:read`. The final token must be checked against **the permissions actually granted**, not based on the list the Client initially requested.

| Check at RS | Question to answer | Example |
|---|---|---|
| **Status** | Does the AS confirm the token is active? | `active=true`. |
| **Issuer** | Does metadata come from a trusted AS? | `iss=https://auth.example.com` (if provided and required). |
| **Audience** | Is the token intended for this API? | `aud=https://api.example.com`. |
| **Scope** | Does the token have sufficient permission for the operation? | `tasks:read` for `GET /v1/tasks`. |
| **Subject** | Which client/user/service stands behind the request? | `client_id`, `sub` per grant type. |
| **Expiration** | Is the token still within its accepted time window? | `exp` still valid. |
| **Business permissions** | Does the principal have permission on the specific object? | Only read tasks belonging to permitted projects. |

The AS can use **Resource Indicators** (RFC 8707) so the Client specifies the target resource when requesting a token; if the AS represents audience in introspection, the RS checks it against its own resource. There is no general rule that matching a scope name alone allows a token to be used at every API.

Further distinction:

- **Authentication**: knowing/proving the identity of a user or client in a step of the protocol.
- **Authorization**: determining what a Client/principal is allowed to do on which resources.
- **Consent**: user agreement when required by the AS; does not replace internal data-access policies of the RS.

## 8. Intersection between authorization grant flows and opaque token lifecycle

### 8.1. Expiration, revocation, and introspection

Opaque tokens may be stored by the AS as **reference tokens** linked to server-side records (a common implementation). When the RS introspects, the AS evaluates the token's current status: unexpired, unrevoked, policy-compliant. However, not every opaque token is required to be implemented as a database record.

Tokens can expire per `expires_in`/`exp` or **be revoked early** (via mechanisms supported by the AS, e.g., RFC 7009). **Successful revocation on the AS side does not necessarily mean the RS knows immediately** if the RS retains cached introspection results.

### 8.2. Introspection caching: performance traded against status freshness

Calling introspection on every request increases latency and creates dependency on the AS. The RS can cache results per policy:

```text
TTL_cache = min(TTL_toi_da_theo_chinh_sach, exp - now)
```

The formula is illustrative when `exp` is valid. If `exp` is not provided by the AS, the RS needs another cautious caching policy. Never cache indefinitely; cache keys must isolate exact AS/tenant and token to avoid context confusion, while avoiding exposing raw tokens in logs or observability tools. Consider separate cache durations for `active=false`.

**Example:** the AS revokes a token at 10:02; the RS had cached `active=true` until 10:05. During that window, the RS may still accept the token if there is no early cache invalidation mechanism. TTL policy must reflect acceptable revocation latency.

### 8.3. When introspection is unavailable

The RS needs timeouts, retry limits, circuit breakers, or infrastructure redundancy depending on design. **Do not turn AS timeouts/5xx errors into `active=true`.** Without a reliable cached result, the safe behavior is rejecting the protected resource request (fail closed), typically returning a temporary service error such as `503`. Never confuse infrastructure failures with the AS returning `active=false`.

Common API outcomes:

- **`401 Unauthorized`**: no valid access token or token rejected; under Bearer, may include `WWW-Authenticate: Bearer error="invalid_token"` when appropriate.
- **`403 Forbidden`**: token accepted but insufficient scope/permissions; may use `insufficient_scope` error per RFC 6750.
- **`503 Service Unavailable`**: RS is temporarily unable to verify status due to service error; exact status code depends on the API contract.

### 8.4. Risks of Bearer tokens

Opaque tokens **are not automatically safe when stolen**: if it is a bearer token, whoever possesses it can attempt to use it while the token remains valid. Apply HTTPS, strictly protect token storage, never put tokens in query strings, logs, or URL referrers, and use minimal scopes/audiences and short-lived tokens. When stronger replay protection is needed, consider **sender-constrained access tokens** (e.g., mTLS or DPoP) if infrastructure supports them.

## 9. Opaque tokens and JWTs in the same flow

| Aspect | Opaque access token | JWT access token |
|---|---|---|
| **Authorization grant flow** | Can be issued from Authorization Code + PKCE or Client Credentials. | Can be issued from those exact same grants. |
| **Content to Client/RS** | Must not be interpreted by the token's internal structure. | Has claims format; for signed JWTs (JWS), RS can read the payload but must **verify signature and claims** before trusting. |
| **Verification at RS** | Usually queries AS via introspection, cacheable with controls. | Can verify locally if trust config and policy allow; may still need extra state checks. |
| **Early revocation** | AS can reflect `active=false` on fresh introspection; RS cache still adds delay. | If verifying JWT purely locally, extra mechanisms are needed to reflect immediate revocation. |
| **Infrastructure dependency** | Introspection availability/latency is part of RS design. | Requires managing keys, issuer, audience, expiration, algorithms, and verification policies. |

JWTs can leak data via their payload if signed without encryption; opaque tokens do not automatically guarantee narrow permissions or anti-theft protection. Both must be issued and checked under the same principles of **least privilege, audience restriction, and expiration**.

## 10. Common implementation mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sending authorization code to API as access token. | API has no valid authorization proof. | Exchange code at token endpoint first, then use `access_token`. |
| Keeping client secret in frontend. | Anyone reading the bundle/device can extract the secret. | Classify public/confidential clients and use appropriate authentication. |
| Not binding `state` and PKCE to the authorization session. | Increases risk of CSRF, code injection, or cross-session response confusion. | Generate fresh values per request, match redirect, and use the exact `code_verifier`. |
| Believing `active=true` is enough. | Tokens for other APIs or lacking permissions are still accepted. | Check audience, scope, issuer, and business permissions. |
| Using ID token or refresh token to call RS. | Protocol misuse and potential exposure of sensitive tokens. | Send access token via mechanism supported by RS. |
| Checking scope only at authorization request time. | Actually granted permissions may be narrower than what Client requested. | Check scopes at token/introspection and at each API. |
| Caching introspection for too long. | Slow detection of revocations or permission changes. | Short TTL per risk level, bounded by expiration, support cache invalidation when needed. |
| Letting requests pass when AS times out. | Protected resources accessed without verifying token. | Fail closed and return appropriate service error; optionally use valid unexpired cache per policy. |

## 11. Application scenarios and self-check

**Scenario 1.** An SPA needs to let users log in and consent to granting task read permissions. Which grant should be used?  
**Hint:** Authorization Code + PKCE; verify `state`, redirect URI, code exchange, and never store client secrets in the browser. If the system has a Backend-for-Frontend (BFF), tokens can be kept on the backend under an appropriate security design.

**Scenario 2.** A nightly service calls an API with no user logged in. Which grant should be used?  
**Hint:** Client Credentials with client authentication; AS issues a token with the service's own permissions. RS must not infer this token represents an end-user.

**Scenario 3.** Client requests `tasks:read tasks:write` but AS response only grants `tasks:read`. What happens when Client calls `POST /v1/tasks`?  
**Hint:** API checks actually granted scopes/permissions; if `tasks:write` is required, return an insufficient-permissions error (usually `403`).

**Scenario 4.** Token is introspected by AS as `active=true` and has `tasks:read`, yet `aud` only targets `https://billing.example.com`. May the task API accept it?  
**Hint:** No, when the task API requires audience `https://api.example.com`.

**Scenario 5.** Token was just revoked and AS already reflects `active=false`, yet RS still caches `active=true`. Why might the API still allow access?  
**Hint:** RS is using stale verification data; design must balance TTL, revocation latency, cache invalidation capability, and performance requirements.

**Scenario 6.** RS has not cached the token, and AS introspection times out. Can the token be treated as valid to maintain service availability?  
**Hint:** No. This is an unverified status error; handle fail-closed, potentially returning a temporary error instead of returning data.

## 12. Standards and further reading

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, Authorization Code, Client Credentials, Refresh Token.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): `code_verifier`, `code_challenge`, `S256`.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern security practices and grants to avoid.
- [RFC 8628 — OAuth 2.0 Device Authorization Grant](https://www.rfc-editor.org/rfc/rfc8628): input-constrained devices.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): specifying target resources when requesting permissions.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): carrying bearer tokens, API error handling.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying `active` and metadata at AS.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.

**Remember:** Grant flows determine **how the Client is issued an access token**; opaque tokens determine **how the RS needs to verify the token**; and **scope, audience, expiration, revocation, and resource permissions** determine **whether a specific API request is allowed**.
