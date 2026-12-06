# Client Application

**Chapter:** System Components  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

In OAuth 2.0, the **Client application (OAuth Client)** is the application that requests access and uses an access token to call a protected resource. A Client can be a website with a backend, a JavaScript application running in the browser, a mobile application, or a backend service. The Client is not necessarily the end user and is **not** the Authorization Server (AS) or Resource Server (RS).

When the AS issues an **opaque access token**, the Client receives a secret string but **cannot read permission information from the contents of the string**. The Client's job is to request the right permissions, protect the token, and send it to the right API. The Resource Server is responsible for verifying the token's validity, typically using **OAuth 2.0 Token Introspection (RFC 7662)**, and then deciding whether to grant access to the resource.

This lesson focuses on secure Client design across the entire lifecycle of using an opaque token: registering the client, choosing a grant, receiving the token, storing it, calling APIs, refreshing, handling errors, and limiting damage when a token is leaked.

## 1. Position and Responsibilities of the Client Application

Consider the order management application `orders-web`. An employee logs in via the Authorization Server, the application requests the `orders:read` permission, and then calls `orders-api`. The participating parties have different responsibilities:

| Component | Example | Primary Role |
|---|---|---|
| **Resource Owner** | Employee | The user or principal who holds authority over the resource; can authenticate and approve access requests. |
| **Client application** | `orders-web` | Requests tokens according to an allowed grant, safeguards credentials, and uses the access token to call the API. |
| **Authorization Server** | `auth.example.test` | Authenticates, checks grants and policies, issues tokens, and manages validity and the introspection endpoint. |
| **Resource Server** | `orders-api` | Protects resources; verifies the token, audience, scope, and checks business permissions. |

The Client **does not decide on its own that a token is active** simply because the application was able to store the token. Nor can the Client grant itself additional scopes by modifying the HTTP request sent to the API. The authoritative authorization information resides at the AS and is checked by the RS when processing the request.

### Minimum Contract of the Client

1. **Identify the right AS** and use configured endpoints or discover them via trusted metadata.
2. **Choose an appropriate grant** based on the nature of the application and whether a user is involved.
3. **Request minimum permissions** by scope and target resource, then respect the permissions the AS actually grants.
4. **Keep the token secret** according to the protection capabilities of the execution environment.
5. **Send the token to the right API** over a protected channel; do not expose the token via URLs, logs, or third parties.
6. **Manage expiration and errors**; request a new token when needed, and do not reuse credentials that are no longer valid.

## 2. Client Classification: Public and Confidential

OAuth 2.0 distinguishes Clients based on their ability to keep **the Client's own authentication credentials** secret.

| Type / Deployment | Can keep client credentials secure? | Typically suitable flow | Notes |
|---|---|---|---|
| **Web application with a backend** | Yes, if the secret/key exists only and is protected on the server. | Authorization Code + PKCE; authenticates the Client at the token endpoint. | The backend can hold the token and use a session cookie for the browser. |
| **SPA running entirely in the browser** | No. JavaScript code and configuration distributed to the user can be read. | Authorization Code + PKCE for public clients. | XSS can steal or use the token in the application context; do not embed a client secret. |
| **Native/mobile application** | A secret embedded in the application package cannot be considered secret. | Authorization Code + PKCE via the system browser following native apps guidance. | Requires secure redirects, secure storage, and session protection on the device. |
| **Backend service-to-service** | Usually yes, if secrets or keys are managed properly. | Client Credentials if there is no user, or another allowed grant. | The token may represent the Client and does not necessarily have a `sub` that is a user. |

**`client_id` is a public identifier, not a password.** A confidential client needs an authentication mechanism allowed by the AS, such as a client secret or private-key JWT; the key/secret must be stored in an environment that can be protected. A public client cannot increase its security level simply by hard-coding a `client_secret`.

An application with both a frontend and a backend needs to determine **which component is the actual OAuth Client**, where the callback is handled, and where the token is held. For example, the Backend for Frontend (BFF) model keeps tokens on the backend while the browser only holds a session cookie; this differs from an SPA calling the token endpoint and Resource Server directly.

## 3. How Is a Client Registered and Permission-Restricted?

Before receiving a token, a Client is typically registered with the AS. Configuration information may include:

- **`client_id`** and client authentication method (if confidential).
- **Registered `redirect_uri`** to receive the Authorization Code response, according to the AS's exact matching policy.
- **Allowed grant/response types**, such as `authorization_code` or `client_credentials`.
- **Requestable scopes and resources**; the Client is not automatically entitled to every API in the system.
- **Trusted issuer and endpoints**: authorization endpoint, token endpoint, along with related metadata.
- **Token policy**: lifetime, conditions for issuing refresh tokens, PKCE, sender-constraining, session limits.

The Client must verify the AS configuration instead of taking an arbitrary token endpoint or redirect target from user parameters. For a Client interacting simultaneously with multiple ASes, it is necessary to bind the authorization transaction to a specific issuer to prevent authorization server confusion (**AS mix-up**).

### Scope Differs from Audience

- **`scope`** describes the range of permissions granted, such as `orders:read` or `orders:write`.
- **`audience`** identifies which Resource Server the token is intended for. A token with scope `orders:read` but intended for `reports-api` must not be used at `orders-api`.

The Client can request the target resource using `resource` if the AS supports **RFC 8707 Resource Indicators**, for example `resource=https://orders.example.test`. Do not assume that a custom-named `audience` parameter is supported by all Authorization Servers.

**The scope the Client requests is not necessarily equal to the scope the AS grants.** The Client needs to read the `scope` field in the token response when returned, operate according to the granted permissions, and handle insufficient-permission cases.

## 4. Typical Flow: Client Obtaining an Opaque Token via Authorization Code + PKCE

For applications with users and redirects, **Authorization Code + PKCE (S256)** is a common flow. The example below uses a web backend that holds the token on the server side.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant B as Trình duyệt
    participant C as Client backend (orders-web)
    participant AS as Authorization Server
    participant RS as Resource Server (orders-api)
    U->>B: Mở chức năng đơn hàng
    B->>C: Yêu cầu bắt đầu đăng nhập/cấp quyền
    C->>C: Tạo state, code_verifier, code_challenge S256
    C-->>B: Redirect tới authorization endpoint
    B->>AS: /authorize với state và code_challenge
    AS->>U: Xác thực và yêu cầu chấp thuận nếu cần
    AS-->>B: Redirect callback?code=...&state=...
    B->>C: Gọi callback
    C->>C: Kiểm state và issuer/giao dịch
    C->>AS: POST /token: code + code_verifier + xác thực client
    AS-->>C: opaque access_token + token_type + expires_in
    C->>RS: GET /orders với Authorization: Bearer token
    RS->>AS: POST /introspect (xác thực RS)
    AS-->>RS: active, scope, aud, exp...
    RS->>RS: Kiểm token và quyền nghiệp vụ
    RS-->>C: Trả dữ liệu nếu được phép
    C-->>B: Hiển thị dữ liệu theo session ứng dụng
```

**Step 1 — Client creates an authorization transaction.** The Client generates a random `state`, binds it to the session, and stores the value to verify the callback. The Client creates a new `code_verifier` and computes `code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))` using the `S256` method. `state` and PKCE complement each other: `state` helps bind the response to the transaction; PKCE binds the code to the Client that initiated the request.

**Step 2 — Redirect to the Authorization Server.** The browser is redirected to the authorization endpoint over HTTPS. The request contains `response_type=code`, `client_id`, a valid callback, scope, `state`, and the PKCE challenge. The AS handles user authentication, policy, and consent when needed.

**Step 3 — Receive and verify the callback.** The AS redirects back to the Client with `code` and `state`. The Client must verify `state`, the validity of the transaction/issuer, and process the code once. If `state` is wrong or the callback is anomalous, the Client stops before exchanging the code.

**Step 4 — Exchange the code for a token.** The backend sends the code along with `code_verifier` to the token endpoint over HTTPS and authenticates the Client according to its registration. The AS checks that the code is unexpired/unused, matches the Client, redirect URI, PKCE, and policy, and then issues the token.

**Step 5 — Use the token at the API.** The backend sends the opaque access token to the right RS in the `Authorization` header. The RS introspects the token and checks permissions; the Client does not need to know the internal token storage structure inside the AS.

### HTTP Example on the Client Side

The authorization request is formatted for readability; the values `STATE_EXAMPLE` and `CHALLENGE_EXAMPLE` are placeholders:

```http
GET /oauth2/authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&scope=orders%3Aread&state=STATE_EXAMPLE&code_challenge=CHALLENGE_EXAMPLE&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

After a valid callback, the backend exchanges the code:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-client-minh-hoa>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_EXAMPLE&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&code_verifier=VERIFIER_EXAMPLE
```

Example response from the AS:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_B8k2nX7qR9m1_example",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

`expires_in=600` indicates the lifetime in seconds as of the response, not a Unix epoch timestamp. Because the token is opaque, the Client **cannot extract `sub`, `aud`, or `exp` itself by decoding the token**. The Client uses response metadata to manage the lifecycle; the RS verifies validity through the AS's mechanism.

**PKCE does not make a bearer token impossible to steal.** It primarily protects the authorization code exchange. Protecting the access token after issuance still requires TLS, appropriate storage, and sometimes sender-constrained token mechanisms such as mTLS or DPoP.

## 5. Client Using an Opaque Token to Call an API

Suppose the Client has received the token and sends:

```http
GET /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_B8k2nX7qR9m1_example
```

**Bearer** means any party possessing the token can present the token to request access within the limits of its validity and policy. Therefore, the Client must avoid exposing the string via URL query parameters, local logs, unnecessary cookies containing raw tokens, or third-party analytics.

The RS typically sends the token to the AS's introspection endpoint to check its status. For example, an RS authorized to introspect receives:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

This is the **response between the RS and AS**, not data the Client reads on its own from the opaque token. Fields other than `active` depend on the introspection contract; the RS must enforce the API's policies, including audience, scope, expiration, and business permissions. `active: true` is a necessary condition but **not sufficient** to grant access.

### Should the Client Call Introspection Directly?

In the standard model, the **RS** is the party that calls introspection, because the RS needs to decide whether to accept the token when processing a request. The introspection endpoint must be authenticated and authorized by the AS; it must not be exposed as a public API for every browser to look up tokens.

The Client can read `expires_in` to know when it should refresh and read the `scope` of the token response when provided, but **does not conclude on its own that the token is still accepted** solely based on a TTL counter. A token can be revoked early, an account locked, or a policy changed. A Client having special permission to call introspection is only a custom configuration permitted by the AS, not a default requirement of an OAuth Client.

## 6. Where to Store Tokens Based on Client Architecture?

There is no single token storage location that is equally secure for every type of application. It is necessary to evaluate **who has permission to read the token** and **who can execute requests on behalf of the user**.

| Architecture | Common way to hold tokens | What needs protection |
|---|---|---|
| **Backend web / BFF** | Access token and refresh token (if any) are stored on the backend, bound to the session. | Server token store, access permissions, session fixation, CSRF, XSS, and logout. |
| **Pure frontend SPA** | Token in application memory when needed; other persistent storage forms must be risk-assessed. | JavaScript compromised by XSS can steal or use the token; `localStorage` does not protect against XSS on its own. |
| **Mobile/native application** | OS-protected credential store when available. | Compromised device, backups, debug logs, deeplinks/redirects, and screen lock. |
| **Backend service-to-service** | Secret/key retrieved from a secret manager; access token can be cached server-side until near expiration. | Secret rotation, service authorization, logs, egress, and token lifetime management. |

### For Web Backends and BFFs

The browser may only receive the application's **session cookie**, while the backend holds the OAuth token. The cookie should have `Secure`, `HttpOnly`, and `SameSite` according to an appropriate policy; the session needs CSRF protection and revocation capability. `HttpOnly` prevents JavaScript from directly reading the cookie, **but XSS can still send requests on behalf of the session**, so it does not replace XSS prevention, CSRF protection, or access control.

When the application logs out, delete the session and tokens stored on the Client side; if the token needs to be invalidated before expiration, request the AS to revoke the token according to supported protocols/policies. **Deleting a local session does not automatically revoke a bearer token at the AS**.

### For SPAs and Native Applications

A public client cannot protect a client secret embedded in code distributed to users. Use Authorization Code + PKCE; for native apps, prefer the system browser per OAuth Native Apps guidelines. Do not put access tokens in callback URLs, do not use tokens in links that may be recorded in history, and do not write tokens to logs.

In an SPA, keeping tokens in memory can reduce persistence after closing the page but **does not protect against active XSS**. Use CSP, safe output encoding, control dependency libraries, and limit application permissions. When risk is high, consider a BFF to reduce exposure of bearer tokens to browser JavaScript.

## 7. Client Managing Expiration, Refresh, and Revocation

The Client should have a centralized credential manager to avoid each screen reading/storing tokens differently.

### Calculating When to Refresh

If the AS returns `expires_in`, the Client records the time the response was received and calculates the expected expiration using a **monotonic clock when possible** or a platform-appropriate time-measuring mechanism. A short safety margin can be reserved to refresh before the token expires, avoiding token invalidation while a request is in flight.

For example, a token has `expires_in=600` seconds; the application can proactively request a new token about 30 seconds before expiration if AS policy and the grant allow it. **This is a Client-side strategy**, not an extension of the time the token is accepted by the AS.

### Refresh Tokens Are Not Always Issued

In Authorization Code, the AS may issue a refresh token depending on Client type, scope, and policy. If present, the Client sends the refresh token **only to the AS token endpoint**, never to the Resource Server. A refresh token is a sensitive credential that needs even stronger storage protection than a short-lived access token.

With public clients, appropriate refresh token protection mechanisms must be followed, such as **refresh token rotation** or sender-constraining per the AS profile/policy. If the AS rotates refresh tokens, the Client must replace the old token with the new token consistently and handle concurrent requests attempting to refresh at the same time.

A Client should use **single-flight refresh**: concurrent requests wait for a single refresh operation instead of reusing the old refresh token together. If refreshing returns `invalid_grant` because the token has expired or been revoked, discard the unusable token state and transition to an appropriate authorization flow; do not retry infinitely.

### Access Token Revoked Early

The Client might think the token is still valid according to `expires_in`, yet the RS still rejects it because the AS revoked it. This is the expected behavior of a stateful verification system. The Client must handle responses from the RS instead of relying solely on local TTL.

If the RS caches introspection, a revocation decision may take time to take effect until the cache expires or is invalidated. The Client **does not control** the freshness of the RS's cache; that is a security and operational decision between the RS and AS.

## 8. Handling Errors According to Where They Originate

| Situation | Meaning | What should the Client do? |
|---|---|---|
| Callback has wrong or missing `state`. | May be a forged callback or mismatched transaction. | Stop processing, do not exchange the code, clear the failed transaction, and log safely. |
| Token endpoint returns `invalid_grant`. | Code/refresh token is no longer valid or context binding failed. | Do not loop infinitely; re-initiate authorization when appropriate. |
| Token endpoint returns `invalid_client`. | Confidential client authentication failed. | Check server-side configuration/secret; do not expose the secret to the browser. |
| API returns `401` with `invalid_token` when RFC 6750 applies. | Token is missing or not accepted. | Refresh/re-initiate authorization per policy; retry only within limits. |
| API returns `403` or `insufficient_scope`. | Token may be valid but lacks permissions for the operation. | Notify insufficient permissions or request additional permissions via an appropriate flow; do not silently repeat the request. |
| Token endpoint temporarily unavailable or times out. | Unknown whether the transaction completed. | Use bounded timeouts and backoff, do not assume success; be careful when retrying requests that use one-time codes. |
| API returns `503` because introspection/AS is unavailable. | RS could not verify the token yet. | Display a temporary service error, retry per policy; do not treat it as proof the token is invalid. |

The Client should distinguish between **authentication errors**, **insufficient-permission errors**, and **infrastructure errors**. Repeatedly exchanging tokens on every `403` or deleting sessions when an API temporarily returns `503` can make the system unstable and create a confusing experience.

### Pseudocode for a Backend Client

```text
function call_orders_api(session):
    credentials = load_session_credentials(session)
    if credentials is absent:
        return redirect_to_authorization_code_flow()

    if access_token_near_expiry(credentials):
        credentials = refresh_once_for_session(credentials)
        if refresh_invalid:
            clear_credentials(session)
            return redirect_to_authorization_code_flow()
        if refresh_temporarily_failed:
            return temporary_service_error()

    response = http_get(
        "https://orders.example.test/orders",
        authorization = "Bearer " + credentials.access_token
    )

    if response.status == 401:
        # Có thể token đã bị thu hồi dù chưa hết expires_in.
        # Chỉ thử làm mới một lần nếu grant/chính sách cho phép.
        return handle_invalid_token_with_bounded_retry(session)
    if response.status == 403:
        return insufficient_permission()
    if response.status == 503:
        return temporary_service_error()
    return response
```

The pseudocode illustrates the decision order. In an actual implementation, it is necessary to prevent concurrent refreshes, enforce timeouts, control retries, avoid leaking tokens in logs, and avoid sending tokens during HTTP redirects to unfamiliar hosts. Do not let the HTTP client automatically forward the `Authorization` header to untrusted origins.

## 9. Choosing a Grant by Client and Purpose

| Use case | Grant to consider | Can an opaque token be used? |
|---|---|---|
| A user logs into a web app, SPA, or mobile app and consents for the Client to call an API. | **Authorization Code + PKCE**. | Yes; AS issues an opaque access token, RS introspects. |
| A backend needs to access an API using the application's identity, with no direct user. | **Client Credentials** for a confidential client. | Yes; the token represents the Client's permissions. |
| A Client needs to obtain a new access token without repeating user authentication. | **Refresh Token grant** if issued and permitted by the AS. | Yes; the new token can be opaque. |
| An application only wants to authenticate user identity according to a standard. | **OpenID Connect** over OAuth 2.0 when appropriate. | The access token can be opaque; the **ID token** is a credential for a different purpose. |

**Do not use an authorization code to call an API** and **do not send a refresh token or ID token instead of an access token to the RS**. An OAuth 2.0 grant determines how the Client receives a token; opaque/JWT is the AS's token format choice and the verification contract at the RS.

## 10. Common Mistakes on the Client

| Mistake | Consequence | How to avoid |
|---|---|---|
| Embedding a client secret in JavaScript or a mobile app package. | Secret is read and copied. | Treat SPA/native as public clients; use PKCE and configure the AS for the right Client type. |
| Skipping `state` check or allowing arbitrary redirect URIs. | Forged callbacks or misdirected redirects. | Bind the transaction to the session and registered redirect URIs. |
| Using a fixed PKCE verifier. | Loses protection for each code exchange. | Generate a new, random verifier for each transaction. |
| Decoding an opaque token like a JWT to extract permissions. | Wrong conclusions about the token; depends on an unguaranteed format. | Use the token response to manage the Client; let the RS verify via introspection. |
| Sending the same token to every API. | Credential exposure and using a token with the wrong audience. | Tie token requests to resource/audience and send only to the right trusted origin. |
| Storing access/refresh tokens in logs or URLs. | Bearer token exposure via history, proxies, telemetry. | Bearer header over HTTPS; filter secrets from logs and traces. |
| Treating `expires_in` as a guarantee the token is still valid. | Fails to handle revocation, account lockouts, or policy changes. | Respect `401`, control refreshes, and re-run the grant when needed. |
| Concurrent refreshes or continuous `invalid_grant` retries. | Refresh token reuse, session loss, or AS overload. | Single-flight, atomic replacement with the new token, bounded retries. |
| Treating `403` as equivalent to an expired token. | Loops requesting tokens without resolving missing permissions. | Distinguish authentication from authorization; display or request permissions properly. |
| Ignoring HTTPS, CSRF, or XSS because PKCE is used. | Tokens or sessions can still be hijacked. | Protect the entire path and execution environment. |

## 11. Applied Scenario: Web App and Orders API

A company has `orders-web` (web backend) and two APIs: `orders-api`, `payments-api`. Employees are only allowed to view orders belonging to their own unit.

1. The backend registers a confidential Client with the AS, configures an HTTPS callback, and uses Authorization Code + PKCE; the browser only receives a secure session cookie.
2. The Client requests `scope=orders:read` and the resource `orders-api` per the AS contract. The AS decides the actual scope, audience, and lifetime.
3. After callback and code exchange, the Client keeps the opaque access token on the backend. It sends the token in the Bearer header **only** when calling `orders-api`.
4. The RS introspects the token, requires `active: true`, checks `aud=orders-api`, `scope`, and expiration; then checks whether the order belongs to the employee's unit.
5. If the account is locked, the AS revokes the token. The Client may still hold the unexpired string, but the RS will reject it upon learning the new status; the Client handles `401` per policy.
6. If the Client needs to call `payments-api`, it must have a token intended for that service with appropriate permissions, rather than reusing the `orders-api` token by default.

**Self-check questions:**

- Can the Client determine whether a token is still active by decoding the opaque token? **No.** It is a string that does not self-provide meaningful claims.
- Is a token with `active: true` but `aud=payments-api` accepted by `orders-api`? **No.** The audience does not match.
- Can a Client using PKCE store the access token publicly because the code was protected? **No.** An exposed bearer token can still be used within its validity limits.
- Should a Client automatically re-authenticate when an API returns `503` due to a temporary introspection failure? **Not by default.** This may be a dependency error; appropriate fault-tolerance handling is needed.

## 12. Key Takeaways

- **OAuth Client** requests and uses access; **Authorization Server** issues tokens; **Resource Server** verifies tokens and access permissions.
- **Public clients cannot keep a client secret secure.** Authorization Code + PKCE is suitable for applications with users and redirects; Client Credentials is for situations where an application accesses resources under its own permissions when appropriate.
- With an **opaque access token**, the Client treats the token as a secret with no readable structure; the RS typically uses **introspection** to check `active`, audience, scope, and expiration.
- Client design must account from the start for token storage, protecting bearer credentials, refresh, logout, revocation, wrong audience, missing scope, and AS errors.
- Final security depends on **Client + AS + RS** together: a Client that protects tokens well still needs an RS that checks permissions; an RS with strict checks still cannot save a bearer token leaked by the Client.

### Standards References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
