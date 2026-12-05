# User Authentication

**Chapter:** Authorization Server  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

In an OAuth 2.0 system, the **Authorization Server (AS)** is where authorization requests are received, relevant conditions are verified, and tokens are issued. When an access request needs to represent a **user**, the AS typically has to determine who that person is through a **login (user authentication)** process or a still-valid login session. The user authentication result is an important input for the AS to grant authorization; logging in by itself does not mean the Client already has permission to call every API.

With **opaque access tokens**, this distinction is crucial: the user logs in at the AS, the Client receives a token through a valid grant, and the **Resource Server (RS)** verifies the token via **introspection** and enforces access permissions. This lesson explains the role of the login process in that architecture, from SSO sessions, MFA, and protecting cookies and redirects to token issuance, revocation, and error handling.

## 1. Three different questions: who logs in, who is authorized, and is the token still valid?

Suppose an employee opens the `orders-web` application and wants to view orders through `orders-api`. Three questions arise at three layers:

| Question | Primarily responsible component | Outcome |
|---|---|---|
| **Who is the user and have they authenticated strongly enough?** | The AS or an identity authentication system trusted by the AS. | Identity and authentication context, e.g., login session, authentication time/methods. |
| **Which resources is the Client authorized to access?** | The AS, based on grant, client, subject, and policy. | An authorization code or token with appropriate scope, audience, and lifetime. |
| **Is this API request permitted?** | The RS, based on token verification results and business permissions. | Allowing or denying access to a specific resource. |

**Authentication** confirms identity or the assurance level of a session. **Authorization** determines access permissions. The two concepts often appear sequentially but do not replace each other: a validly logged-in user may still **not be granted** `orders:write`; a token with `orders:read` also does not implicitly allow viewing every order in the organization.

### Is OAuth 2.0 a login protocol?

**OAuth 2.0 is an authorization framework**, and does not by itself define a standardized login outcome for a Client to verify user identity. To implement sign-in using a standard identity protocol, **OpenID Connect (OIDC)** is typically used on top of OAuth 2.0. OIDC adds the **ID token** and rules for authentication and identity verification.

In this lesson, the AS performs the user authentication step to serve an OAuth 2.0 authorization request. If `orders-web` itself wants to implement a "Sign in with company account" feature, it needs to follow OIDC or an equivalent identity authentication contract; **do not use receiving an access token or being able to call an API as proof of user login identity for the Client**.

**An ID token is not an access token.** An ID token is meant for an OIDC Client; an access token is meant for an RS. An access token can be an opaque string; a typical OIDC ID token is a JWT with its own content and verification rules.

## 2. Who participates in the login process?

| Component | Example | What it is permitted to know or perform |
|---|---|---|
| **User (Resource Owner)** | Order management employee. | Presents authentication credentials and approves authorization when needed. |
| **User Agent** | System browser. | Navigates between the Client and AS; holds session cookies per origin per browser policy. |
| **Client application** | `orders-web`. | Starts Authorization Code + PKCE flow, checks callback, and exchanges code for token. |
| **Authorization Server** | `auth.example.test`. | Authenticates or trusts authentication results, manages AS sessions, decides grants, and issues tokens. |
| **Identity Provider (IdP)** | Enterprise identity system, if present. | Performs authentication on behalf of the AS under a trust relationship and identity federation protocol. |
| **Resource Server** | `orders-api`. | Verifies tokens and data permissions; does not collect user passwords to verify tokens. |

An AS can authenticate passwords/passkeys itself, or delegate authentication to an IdP via OIDC/SAML. When using an external IdP, the AS must verify returned messages and identities according to the **configured trust relationship**, avoiding accepting account names from arbitrary query parameters or headers.

In a system with SSO, the **login session at the AS** and the **Client session** are two different sessions. Each session has its own cookies, lifetime, logout behavior, and protection responsibilities.

## 3. Login flow when the Client uses Authorization Code + PKCE

In the Authorization Code flow, the Client typically **does not receive the user's password**. The browser is redirected to the AS; the AS authenticates and decides whether to allow the authorization transaction to continue.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant B as Trình duyệt
    participant C as Client (orders-web)
    participant AS as Authorization Server
    participant Store as Phiên/Token Store
    participant RS as Resource Server
    U->>B: Mở chức năng đơn hàng
    B->>C: Yêu cầu truy cập
    C->>C: Sinh state và PKCE verifier/challenge
    C-->>B: Redirect /authorize
    B->>AS: GET /authorize + state + code_challenge
    AS->>Store: Kiểm phiên đăng nhập của AS
    alt Chưa có phiên phù hợp hoặc cần xác thực lại
        AS-->>B: Hiển thị đăng nhập tại AS
        U->>B: Xác thực, MFA nếu được yêu cầu
        B->>AS: Gửi bằng chứng xác thực qua HTTPS
        AS->>AS: Xác minh danh tính và mức độ xác thực
        AS->>Store: Tạo/luân phiên phiên AS
        AS-->>B: Cookie phiên AS được bảo vệ
    else Phiên AS vẫn đáp ứng chính sách
        AS->>AS: Dùng phiên hiện có (SSO)
    end
    AS->>AS: Kiểm client, scope, audience, consent/chính sách
    AS-->>B: Redirect callback?code=...&state=...
    B->>C: Callback với code và state
    C->>C: Kiểm state, issuer và giao dịch
    C->>AS: POST /token với code, PKCE verifier, xác thực client nếu cần
    AS->>Store: Đổi code một lần, phát hành opaque token
    AS-->>C: access_token + expires_in + scope
    C->>RS: Authorization: Bearer opaque-token
    RS->>AS: POST /introspect + xác thực RS
    AS-->>RS: active, aud, scope, exp, sub...
    RS->>RS: Kiểm token và quyền nghiệp vụ
    RS-->>C: Trả dữ liệu nếu được phép
```

The diagram illustrates an AS that performs login itself. If the AS federates with an IdP, between the authentication request step and the AS session creation step there is an additional redirect to the IdP and verification of the returned result.

### Step 1 — Client initiates the authorization transaction

The Client prepares the request to the `authorization endpoint`, creates a random `state` bound to the transaction and a dedicated `code_verifier` for PKCE; then sends `code_challenge` with method `S256`. An illustrative request (the `STATE_DEMO` and `CHALLENGE_DEMO` values are not for real execution):

```http
GET /oauth2/authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&scope=orders%3Aread&state=STATE_DEMO&code_challenge=CHALLENGE_DEMO&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

The AS first verifies the Client, `redirect_uri`, allowed grant, and authorization request per policy. It **must not redirect to an arbitrary URI** provided by the caller. Next, the AS checks whether a suitable user session already exists to proceed or whether login must be required.

The `scope` parameter represents the scope the Client wants to request, **not yet the granted permissions**. If the AS supports Resource Indicators (RFC 8707), the Client can send `resource` to propose the target API; the final audience is an authorization decision on the AS side.

### Step 2 — AS decides whether to require login

Typical cases:

1. **No AS session yet:** display the login screen at the AS or redirect the user to a trusted IdP.
2. **Valid login session exists:** the AS can continue via SSO if the session satisfies policy and the request context.
3. **Session is too old or authentication level is insufficient:** require re-authentication or an additional authentication factor (step-up).
4. **Account locked/suspended, password change required, or risk detected:** block, require appropriate remediation, or deny authorization.

This decision must rely on **server state and policy**, not solely on whether the browser still holds a cookie. A cookie is a reference token pointing to a session, whereas the session may have expired or been revoked on the AS side.

In OIDC, the Client can use standard mechanisms like `max_age`, `prompt`, or `acr_values` when supported by the AS/OpenID Provider; they have OIDC-defined semantics. Do not assume every pure OAuth Authorization Server supports those parameters.

### Step 3 — Verifying login evidence

Depending on policy, the AS/IdP may support:

- **Passkey/WebAuthn (FIDO2):** uses public-key authentication bound to origin/RP ID, helping reduce phishing risks for passwords and OTP codes.
- **Password + MFA:** checks passwords via secure storage, then verifies an additional factor when required.
- **Federated SSO:** receives assertions/ID tokens from an IdP over a trusted channel and protocol, checking issuer, audience, signature, lifetime, and related bindings.
- **Risk-adaptive authentication:** requires an additional verification step when detecting unusual behavior, device changes, access to sensitive permissions, or account takeover risk.

Authentication strength must match the action to be performed. For example, logging in to read an order list may have a different policy from approving a financial transaction. This must be **defined and enforced**, not inferred from a scope name or assumed that a single password entry is always enough.

### Step 4 — AS creates user session and evaluates permissions

Upon successful authentication, the AS can create or rotate the login session, storing necessary information such as:

| Session attribute (illustrative) | Purpose |
|---|---|
| `session_id` | Unpredictable random identifier referencing the server session. |
| `subject_id` | Authenticated account/subject. |
| `authenticated_at` | Timestamp of the most recent authentication valid under policy. |
| `authentication_methods` | Authentication methods used; granularity depends on the system. |
| `created_at`, `idle_expires_at`, `absolute_expires_at` | Controlling session age and idle timeout. |
| `status` | Active, locked, or revoked session. |

After authentication, the AS still needs to check **whether the Client is permitted to request the scope/audience**, whether the user is permitted to grant those permissions, and whether a consent screen is required. The AS may deny or grant narrower permissions than requested. **A valid login session does not automatically create an access token with arbitrary scopes.**

### Step 5 — AS issues code, Client exchanges code and receives token

The AS issues a **short-lived, single-use authorization code** and redirects the browser back to the registered callback:

```http
HTTP/1.1 302 Found
Location: https://app.example.test/oauth/callback?code=CODE_DEMO&state=STATE_DEMO
```

The Client must match `state`, transaction, and appropriate issuer. Then the Client sends `code`, `code_verifier`, and client authentication credentials (if confidential) to the token endpoint over HTTPS. The AS verifies the code is unused, unexpired, belongs to the right client/redirect URI, and matches PKCE before issuing the token.

Example AS response after issuing an **opaque access token**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_DEMO_RANDOM_SECRET",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

Token and code values in the example are simulated. `expires_in` is measured in **seconds**, not a Unix epoch timestamp. The response may include a refresh token per policy, though **it is not mandatory**. If the Client uses OIDC, the AS/OpenID Provider may also issue an **ID token** per OIDC rules; the ID token serves identity authentication at the Client and does not replace the access token for calling APIs.

## 4. Protecting the login process at the Authorization Server

### 4.1. Do not let the Client directly collect user credentials

In the Authorization Code flow, the login page belongs to the AS or trusted IdP, **not a simulated form placed on the Client to capture passwords and forward them to the AS**. This approach enables the AS to manage MFA, account lockouts, passkeys, risk detection, and authentication methods uniformly without the Client needing to know passwords.

The AS should tightly control login domains, redirect contents, and third-party script/resource sources. When using a federated IdP, protect against issuer confusion and accept authentication results only from configured IdPs.

### 4.2. Storing and verifying passwords securely

If the AS directly manages passwords, **do not store plaintext passwords, do not use reversible encryption as the primary storage method, and do not use fast hashes without slow-down mechanisms**. Use a password hashing mechanism designed for this purpose such as **Argon2id**, with a unique random salt per password, appropriate cost parameters, and an upgrade plan as hardware evolves. Protect credential stores and password reset flows.

Do not write passwords, OTPs, recovery codes, or access tokens to logs. Error messages should avoid revealing whether an account exists, while still providing reasonable guidance for legitimate users.

### 4.3. Preventing password guessing and authentication abuse

The AS should apply controls based on account, access origin, and risk context: rate limiting, backoff delays, automated behavior detection, alerts, and anomaly checks. Do not limit solely by a single IP address since multiple users may share NAT; nor permanently lock an account merely because someone intentionally sends a flood of failed requests.

Entry points for **forgot password, changing MFA devices, registering passkeys, and account recovery** must be protected just like the login process; a weak recovery path can nullify all benefits of MFA.

### 4.4. MFA and step-up

MFA adds evidence to reduce account takeover risk when one factor is compromised. Phishing-resistant methods, such as appropriate passkey/WebAuthn, generally have advantages over OTP codes that can be phished. However, the choice of mechanism depends on threat model, devices, and recovery capability.

**Step-up authentication** requires the user to re-prove identity or increase authentication strength before a sensitive action. The AS must record the authentication result and timestamp for policy enforcement; if the RS needs a specific authentication level, that information must be conveyed via a **protected, mutually agreed contract**, rather than assuming an OAuth 2.0 introspection response always contains `acr` or `amr`.

## 5. Managing login sessions and SSO cookies

A common mistake is equating the **AS login session** with the **opaque access token**:

| Object | Who holds it? | Where is it used? | How does it become invalid? |
|---|---|---|---|
| **AS session cookie** | Browser for the AS origin. | Sent by browser to the AS when returning to login/authorization pages. | AS session expires, is revoked, or cookie is deleted. |
| **Client session** | Browser holds Client's session cookie; backend holds corresponding state. | From browser to Client. | Client invalidates its session, expires, or logs out per policy. |
| **Opaque access token** | Client keeps secret, sends to RS via Bearer or suitable mechanism. | Client → RS; RS queries AS via introspection. | Token expires/is revoked or no longer satisfies policy. |
| **Refresh token** | Client, if issued. | Client → AS token endpoint. | Expires, rotates, is revoked, or grant becomes invalid. |

### AS session cookie

Example cookie issued by the AS over HTTPS:

```http
HTTP/1.1 302 Found
Set-Cookie: __Host-as_session=SESSION_HANDLE_DEMO; Path=/; Secure; HttpOnly; SameSite=Lax
Location: /oauth2/authorize/continue
```

This is only an example of a cookie and internal route; **OAuth 2.0 does not mandate a `/login` or `/continue` endpoint**. The `__Host-` prefix requires `Secure`, `Path=/`, and **no `Domain`** on supporting browsers, helping restrict the cookie's scope. `HttpOnly` prevents JavaScript from reading the cookie value directly; `Secure` sends it only over HTTPS connections; `SameSite` mitigates some CSRF paths but does not replace purposeful CSRF protection.

Necessary measures:

1. **Unpredictable session identifier**, containing only a reference ID if possible; store sensitive state on the backend instead of putting everything in the cookie.
2. **Rotate session ID** after login or elevation of authentication level to prevent session fixation.
3. **Idle timeout and absolute timeout** suited to risk; verify server state on every request requiring authentication.
4. **CSRF protection** for state-changing operations, including sensitive actions within the login process.
5. **Server-side logout and revocation**, avoiding simply deleting the cookie while leaving the session active.

If cookies are used in special browser contexts (e.g., cross-site), evaluate SameSite policy, CSRF defenses, and modern browser cookie restrictions; do not automatically switch to `SameSite=None` to "fix" redirect errors while ignoring security risks.

### SSO does not mean authenticate once and use indefinitely

When a user already has an AS session, a second application can be granted access without re-entering a password. However, the AS must still check session time limits, account status, authentication level, and requirements of the new transaction. SSO only **reuses login evidence that remains suitable**. If a sensitive action is needed, re-authentication or MFA may be required.

## 6. Security boundaries of redirect, state, and PKCE

The Authorization Code flow passes through the browser in multiple steps, so it is important to understand what each mechanism protects:

| Mechanism | Where applied | Primary protection |
|---|---|---|
| **Registered `redirect_uri`** | Checked by AS when receiving request and exchanging code. | Restricts codes from being sent to invalid receivers. |
| **`state`** | Created by Client, stored per session/transaction, and matched at callback. | Links response to legitimate transaction, preventing CSRF/mismatch at callback. |
| **PKCE S256** | Client sends challenge at `/authorize`, verifier at `/token`. | Prevents exchanging an intercepted/stolen authorization code without the verifier. |
| **Client authentication** | Token endpoint, for confidential clients. | Proves OAuth Client identity; distinct from user authentication. |
| **Issuer binding** | Client when interacting with one or more ASs. | Prevents Authorization Server confusion and processing codes from the wrong issuer. |
| **Cookie + CSRF protection** | Login form and AS session. | Protects sessions, user actions, and sensitive operations at the AS. |

**PKCE does not replace `state` in all designs**: PKCE primarily binds the code to the request, while the Client still needs CSRF protection and transaction correlation according to the applicable architecture/profile. When using OIDC, `nonce` binds the ID token to the request in cases required by the protocol; do not treat `nonce` as a mandatory parameter for every OAuth 2.0 Authorization Code request.

The AS must handle redirects and input URLs very carefully to avoid **open redirect**. Do not copy arbitrary `returnUrl` addresses into `Location` without verification; do not put passwords or tokens in query strings. For callbacks containing authorization codes, the Client should process them and redirect to a clean URL, avoiding letting the code enter logs, history, or third-party resources.

## 7. Connecting login to opaque access token generation

After authenticating the user and approving the grant, the AS decides **what the token is allowed to represent**. A record on the AS side might hold:

```json
{
  "token_digest": "HASH_OR_HMAC_LOOKUP_EXAMPLE",
  "client_id": "orders-web",
  "subject_id": "employee-123",
  "grant_id": "grant-456",
  "scopes": ["orders:read"],
  "audiences": ["orders-api"],
  "issued_at": "2026-12-05T02:00:00Z",
  "expires_at": "2026-12-05T02:10:00Z",
  "revoked": false
}
```

This is an **illustrative internal record model**, not JSON embedded inside the opaque token, nor a schema required by RFC 7662. The AS can generate tokens with a CSPRNG of sufficient entropy and store a hash/HMAC digest for lookup. Tokens must be issued in a consistently verifiable state, avoiding returning the token string before the record is successfully persisted.

The AS must decide based on **actual granted permissions**, not merely copy the `scope` requested by the Client. Regarding audience, a token issued for `orders-api` must not be used cross-service at `payments-api`. Access token lifetime is determined by AS policy; a successful login does not mean issuing a non-expiring token.

### RS verifies the token after user login

The Client calls `orders-api`:

```http
GET /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_DEMO_RANDOM_SECRET
```

The RS sends the token to a trusted introspection endpoint, with RS authentication:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-RS-minh-hoa>
Content-Type: application/x-www-form-urlencoded

token=opa_DEMO_RANDOM_SECRET&token_type_hint=access_token
```

The AS may return:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "employee-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1796436600
}
```

Fields other than `active` depend on AS configuration and policy. `exp` is a Unix epoch timestamp (seconds), different from `expires_in` in the token response. The RS needs to verify:

1. The response comes from a trusted AS, the token has **`active: true`**, and is unexpired per policy.
2. The token has an **audience** matching the RS and a **scope** matching the requested operation.
3. The subject has permission on the **specific order**, e.g., belongs to the right organization/department and is not blocked by business rules.

A successful user login at the AS **does not replace** these three checks. If the token is revoked, subsequent introspection can return `{"active":false}`. If the AS times out, the RS must not interpret the timeout as a valid token.

## 8. Logout, account lockout, and state changes

Logout typically has multiple layers of state to handle:

| Event | AS session | Client session | Access/refresh token |
|---|---|---|---|
| User logs out from one Client. | May still exist, depending on logout scope and SSO policy. | Client must destroy its own session. | May need to revoke tokens held by the Client per security requirements. |
| User logs out from SSO/AS. | AS terminates the login session. | Not necessarily terminated automatically without a coordinated logout mechanism. | Already-issued tokens are not implicitly invalidated if the AS has not revoked them. |
| Administrator locks the account. | Policy needed to invalidate/block session use. | Cookie may remain until updated/destroyed. | AS must decide to revoke related tokens or make introspection re-evaluate state. |
| Access token expires. | AS session may still be active. | Client session may still be active. | Access token is expired; Client can request a new token via an allowed mechanism. |

**Token revocation** and **login session termination** are two related operations but are not automatically equivalent. To force a user to lose access quickly, a policy linking session, account, grant, and token state is needed; the RS only recognizes changes when it gets sufficiently fresh state information.

### Introspection caching affects account lockout

Suppose the RS caches `active: true` for an opaque token for 30 seconds. As soon as an administrator locks the account, the AS may revoke the token, but the RS might temporarily accept the cached result until the TTL expires or a cache invalidation signal arrives. Therefore, a requirement like "**locking an account must block the API immediately**" needs to be translated into concrete criteria for revocation latency and testing.

Cache bounds should respect token expiration, for example:

```text
effective_cache_ttl = min(
    configured_introspection_ttl,
    token_expiry - current_time
)
```

For particularly sensitive resources, it may be necessary to introspect every request, use an extremely short TTL, or design reliable invalidation. If the AS/IdP experiences an outage, **do not grant permission merely because state cannot be checked**; apply fail closed or a policy using **still-valid** cached results whose risks have been analyzed beforehand.

## 9. Distinguishing login errors from token errors

| Scenario | Where it occurs | Appropriate handling |
|---|---|---|
| Wrong password or wrong auth factor. | AS/IdP. | Error message does not disclose whether the account exists; apply attempt limits and security monitoring. |
| SSO session expired. | AS. | Require re-login; do not issue code based on a cookie lacking valid state. |
| MFA/step-up not completed per policy. | AS. | Deny or continue requesting authentication; do not automatically downgrade auth level. |
| User declines consent. | Authorization endpoint. | Return appropriate authorization error when a valid redirect exists, e.g., `access_denied`. |
| Callback has mismatched `state`. | Client. | Abort transaction and do not exchange code. |
| Authorization code expired, used, or wrong PKCE. | AS token endpoint. | Reject code exchange, typically `invalid_grant`; Client does not retry indefinitely. |
| Opaque token is no longer `active`. | RS via introspection. | Deny access, typically 401 with `WWW-Authenticate` rules per RFC 6750. |
| Token active but insufficient scope. | RS. | Typically 403, may use `insufficient_scope` per RFC 6750. |
| Introspection timeout/AS error. | RS–AS. | Do not infer token is valid; return appropriate dependency error (e.g., 503) and monitor incident. |

In particular, **login errors at the AS** do not necessarily return the same HTTP codes and formats as **Bearer token errors at the RS**. The AS typically interacts with browsers, forms, and redirect protocols; the RS enforces API policies. Do not treat every 401 or 403 error as a signal to force the user to re-enter their password.

### Security monitoring and auditing

Useful operational signals include login success/failure rates, MFA failures, anomalous behavior, session state changes, denied authorization attempts, token endpoint/introspection latency, and revocation effective time. Use a **non-sensitive correlation ID** to link events between the AS and RS.

Do not log passwords, OTPs, session cookies, authorization codes, `code_verifier`, access tokens, or refresh tokens in logs/tracing. When displaying messages to users, avoid details that could be exploited to enumerate accounts or guess security configurations.

## 10. Complete design example: employee logs in and views orders

A system has Client `orders-web`, AS `auth.example.test`, and RS `orders-api` that must meet these requirements: employees use SSO, access orders by department, require MFA for sensitive operations, and locked accounts must lose access within a defined timeframe.

1. **Initialization:** Client uses Authorization Code + PKCE, generating a new `state` and verifier. AS checks client, redirect URI, and requested permissions.
2. **Login:** AS checks SSO session. If no session exists or policy is not met, AS routes to the login screen/IdP, authenticating the user and MFA when needed. After success, AS securely creates or rotates the session.
3. **Authorization evaluation:** AS grants `orders:read` only if the client and user are permitted, audience targets `orders-api`, with an appropriate token lifetime. AS issues an authorization code and Client exchanges it with matching PKCE.
4. **Opaque token issuance:** AS generates an unpredictable token value, saves authoritative state, and returns the token to the Client over HTTPS. A browser in a backend-hosted model may hold only an application session cookie.
5. **API call:** Client sends Bearer token to RS. RS introspects, checks `active`, audience, scope, and order ownership permissions. A successful login does not allow the user to view orders against policy.
6. **Protecting sensitive actions:** If approving a high-value order is needed, the system requires a higher authentication level via a designed flow and verifies it with reliable signals; not solely relying on the token having a scope named like "admin".
7. **Account lock/revocation:** AS invalidates related state; RS stops accepting upon receiving new state. The system tests the permission-blocking time limit, including introspection caching and AS outages.

**Self-check questions:**

- User just logged in at the AS—can the Client obtain their password from the OAuth callback? **No.** A normal callback carries an authorization code and transaction correlation info.
- There is a valid SSO session—must the AS skip MFA for every new transaction? **No.** The AS must evaluate authentication level and risk against the transaction's requirements.
- User logged out of SSO—is an unexpired opaque access token guaranteed to be rejected by the RS immediately? **Not guaranteed.** A revocation or token state evaluation policy is needed, accounting for cache.
- Introspection returns `active: true` but audience is `payments-api`—should `orders-api` allow it? **No.** The RS must check audience and permissions.
- Client wants to standardize user login results—is relying solely on an OAuth access token enough? **No.** Use OIDC or an identity authentication protocol designed for that purpose.

## 11. Takeaways

- **The AS authenticates users** via credentials, SSO sessions, IdP, or MFA per policy; **OAuth 2.0 grants authorization**, while **OIDC standardizes identity authentication for the Client**.
- The browser carries the Authorization Code transaction across redirects; the Client checks `state` and PKCE; the AS verifies the grant before issuing an opaque access token.
- **AS sessions, Client sessions, and opaque access tokens have separate lifecycles**. Deleting a cookie or logging out does not implicitly revoke every issued token.
- **Opaque tokens do not carry readable claims themselves**; the RS introspects the token and must check `active`, scope, audience, lifetime, and business permissions.
- Login security requires coordinating **password-guessing defenses, MFA/passkeys, cookie/CSRF protection, valid redirects, session rotation, monitoring, and revocation processes**.
- Introspection cache limits and fault-tolerance policies determine how quickly the RS recognizes that an account or token has been disabled.

### Standards and specifications

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
