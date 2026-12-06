# Client

## Learning Objectives

After this lesson, you can:

- Identify the **Client** role in OAuth 2.0, distinguishing it from Resource Owner, Authorization Server, and Resource Server.
- Classify **public client** and **confidential client** based on the ability to keep authentication credentials secret.
- Explain how a Client receives, stores, uses, and renews an **opaque access token** without needing to read the token's contents.
- Choose the appropriate authorization flow; understand the roles of authorization code, PKCE, redirect URI, scope, and audience.
- Handle expired, revoked, under-privileged tokens, or system errors without weakening security mechanisms.

## 1. Who is the Client in OAuth 2.0?

In OAuth 2.0, the **Client** is an application that requests access to protected resources and uses granted permissions to call the **Resource Server**. A Client can be a web application, mobile application, backend service, or scheduled program.

Example: An order management application needs to display a user's purchase history. The application acts as the **Client**; the order API is the **Resource Server**; the token-issuing system is the **Authorization Server**. When the user is the data owner and allows the application access, they act as the **Resource Owner**.

| Role | Core question | Example |
|---|---|---|
| Resource Owner | Who has the authority to grant permissions on the resource? | User who owns the order data. |
| Client | Which application requests and uses access permissions? | Order management website or app. |
| Authorization Server (AS) | Who issues access tokens and manages granted permissions? | Organization's OAuth service. |
| Resource Server (RS) | Who receives tokens and protects the resource? | Order API. |

**A Client is not necessarily a browser**: a backend service sending automated requests is also an OAuth Client. Likewise, a Client does not always represent a user; in the **client credentials** flow, an application can access resources under its own identity.

**OAuth 2.0 is an access delegation framework**, not automatically a login protocol. If user identity authentication is needed for the Client, **OpenID Connect (OIDC)** is typically used as a layer on top of OAuth 2.0.

## 2. What does the Client do and not do?

From the perspective of a system using **opaque access tokens**, the Client has the main duties:

1. Register with the AS with an appropriate configuration, having a **client_id** identifier and information such as redirect URI, Client authentication method, and allowed grant types.
2. Initiate the authorization request flow, requesting **scope** and target resource when needed.
3. Receive the access token through an OAuth flow permitted by the AS.
4. Protect the token during storage, network transmission, and when calling the Resource Server.
5. Track the communicated expiration, proactively request a new token, or ask the user to re-authorize according to policy.
6. Handle responses from the RS and AS, such as invalid token, insufficient scope, or re-authentication requests.

The Resource Server is the component that decides whether an API request is allowed. With opaque tokens, the RS can call **token introspection** on the AS to obtain **active** status, scope, audience, and necessary metadata. **The Client must not guess validity from the shape of an opaque token**; a token that looks properly formatted can still be expired, revoked, or not intended for the called API.

~~~mermaid
flowchart LR
    RO["Resource Owner<br/>Người dùng"] -->|"Ủy quyền khi cần"| AS["Authorization Server"]
    C["Client<br/>Ứng dụng"] -->|"Xin cấp quyền / nhận token"| AS
    C -->|"Gọi API với Bearer token"| RS["Resource Server<br/>API"]
    RS -->|"Introspection nếu áp dụng"| AS
~~~

In a product, the same system may operate in multiple roles: an application's backend may be both a **Client** when calling external APIs and a **Resource Server** when providing APIs to other applications. Roles must be distinguished **per interaction**, rather than assuming each software component has only one role.

## 3. Public Client and Confidential Client

OAuth classifies Clients by **their ability to protect Client credentials**, not merely by labels like "web," "mobile," or "backend."

| Characteristic | Public Client | Confidential Client |
|---|---|---|
| Can protect a long-lived client secret? | Cannot be guaranteed; code or data can be read by users or attackers. | Can protect credentials within a controlled server environment. |
| Common examples | Single-page application (SPA) running in a browser; mobile/native apps distributed to users. | Web backend running on a server; server-to-server services. |
| How identity is proven at the token endpoint | Does not rely on a secret embedded in the app; authorization code + PKCE protects the code exchange. | Authenticates the Client via a method allowed by the AS, e.g., client_secret_basic or private_key_jwt. |
| Characteristic risks | Token leakage via malicious JavaScript, device compromise, or insecure storage. | Secret/private key leakage from configs, logs, pipelines, or servers. |

A **client_id** helps the AS identify the registered application; it is **not a secret** and by itself **does not authenticate the Client**. Placing a **client_secret** in JavaScript code, mobile apps, or installation packages does not turn that application into a confidential client. Secrets can be extracted from the distributed environment.

### Distinguishing two common web architectures

**SPA directly acting as Client:** Code in the browser participates in the authorization code + PKCE flow and can receive access tokens. XSS controls, token storage locations, token lifecycle, and API calling patterns must be managed. Never embed a client secret into an SPA.

**Backend for Frontend (BFF):** A trusted backend is the OAuth Client, handling tokens on the server side. The browser communicates with the BFF using an application session, usually via a secure cookie; the BFF uses the access token to call APIs. This approach limits exposing OAuth tokens to browser-side code, but requires proper session, cookie, CSRF, and backend protection design.

Architecture cannot be chosen solely on "opaque vs. JWT"; the Client runtime environment, attack surface, data sensitivity, and operations must be considered.

## 4. Client Registration: configurations to understand

Before receiving tokens, a Client typically must be known to the AS via static or dynamic registration. Key attributes include:

| Attribute | Practical meaning |
|---|---|
| **client_id** | Client identifier when communicating with the AS. |
| **redirect_uri** | Endpoint receiving the response after authorization in redirect-based flows; must be registered and strictly validated per policy. |
| **grant_types** | Mechanisms the Client is allowed to use, e.g., authorization_code or client_credentials. |
| **response_types** | Response type from the authorization endpoint, such as code. |
| **token_endpoint_auth_method** | Method the Client uses to authenticate at the token endpoint; public clients may not use secret-based Client authentication. |
| **Allowed scopes** | Set of permissions the Client can request, though actual granted permissions are decided by the AS and policy. |
| **Target resource/audience** | API where the token is intended to be used; declaration method depends on the AS and supported extensions. |

**Scope** describes operation permissions, such as **orders:read**. **Audience** describes where the token is allowed to be used, such as **orders-api**. The Client must request tokens with least privilege and use them for the right target resource. The Resource Server is the party enforcing audience and scope checks when accepting tokens.

A standard way for a Client to specify the target resource, **if supported by the AS**, is the **resource** parameter per [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707). Some providers use a custom **audience** parameter; this should not be assumed to be a mandatory OAuth 2.0 parameter across all ASs.

## 5. Authorization Code + PKCE: How does the Client receive an opaque access token?

For applications with user interaction, the **authorization code flow combined with PKCE** is the recommended standard choice in modern OAuth. PKCE (Proof Key for Code Exchange) binds the authorization code exchange to the Client that initiated the request, reducing the risk of an intercepted code being used unlawfully.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant B as Trình duyệt
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Muốn xem đơn hàng
    C->>C: Tạo code_verifier, code_challenge và state
    C->>B: Chuyển tới authorization endpoint
    B->>AS: client_id, scope, redirect_uri, PKCE challenge, state
    AS->>U: Xác thực và xin chấp thuận khi cần
    AS-->>B: Redirect về Client với code và state
    B-->>C: Chuyển authorization code
    C->>C: Kiểm tra state / ngữ cảnh luồng
    C->>AS: Đổi code + code_verifier (và xác thực Client nếu cần)
    AS-->>C: opaque access token, thời hạn, metadata
    C->>RS: Authorization: Bearer <opaque_token>
    RS->>AS: Introspection nếu RS triển khai
    AS-->>RS: Trạng thái token và quyền được phép tiết lộ
    RS-->>C: Kết quả API theo chính sách truy cập
~~~

### Step 1 — Initiate the authorization request

The Client generates a sufficiently strong random **code_verifier** and computes **code_challenge** using the **S256** method. The Client also creates and binds an unpredictable **state** to the authorization transaction, then redirects the user's browser to the authorization endpoint.

~~~http
GET /authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread&state=STATE_RANDOM&code_challenge=CHALLENGE_S256&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
~~~

This request is an illustrative example. The values **STATE_RANDOM** and **CHALLENGE_S256** must be freshly generated securely, not fixed strings. If the AS supports **resource indicators**, the Client can add the resource corresponding to the target API.

The AS authenticates the Resource Owner, applies authorization policies, and redirects back to the registered redirect URI with a short-lived **authorization code**. Issuing a token may require user consent, though not all cases always display a consent screen.

### Step 2 — Exchange the authorization code for a token

The Client verifies **state** matches the pending request, then sends the code and **code_verifier** to the token endpoint:

~~~http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_RECEIVED&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&client_id=orders-web&code_verifier=ORIGINAL_VERIFIER
~~~

The example illustrates a **public client** request pattern. Confidential clients must also authenticate in the exact way configured by the AS; do not copy this example for a confidential client while omitting the authentication step. PKCE can and should also be used with confidential clients when appropriate.

The token endpoint may return:

~~~json
{
  "access_token": "opq_Ud6wKc8XJ4rN1bQ0yT",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

This is an illustrative **opaque access token**. The Client only needs to keep the **access_token** value and know the **token_type**, **expires_in**, and granted scope. It **does not need to decode the token** to find user ID, audience, or expiration. Validity duration is returned by the AS via **expires_in** or another trusted mechanism; the Client does not infer it from the token string.

A **refresh token** may be issued depending on policy, Client type, and grant used; do not assume every response contains a refresh token. If using OIDC, the AS may additionally return an **ID token**, but an ID token must not be used in place of an access token to call a Resource Server.

### Step 3 — Use the token to call the API

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_Ud6wKc8XJ4rN1bQ0yT
~~~

At the Resource Server, the token is checked according to the API's mechanism. In an opaque token architecture, the RS typically calls the AS's **introspection endpoint** and verifies **active**, audience, scope, and other constraints. Then the RS checks permissions on **order 123**.

The Client only receives the API result or appropriate error. **The Client does not by default have permission to call the introspection endpoint**; this endpoint is typically reserved for Resource Servers or components authorized and authenticated by the AS. Verification logic on the RS side is a separate responsibility, and introspection credentials should never be placed in public applications.

## 6. Client Credentials: case without an interactive user

A scheduled synchronization service needs to call **inventory-api** under its own identity. When the Client can authenticate securely with the AS and the appropriate grant has been enabled, the **client_credentials** flow can be used:

~~~http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-client-da-duoc-ma-hoa-phu-hop>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread
~~~

The response may be an opaque access token issued to the service; the RS validates and checks permissions per its policy. In this flow **there is no user consent step**, and the token should not be interpreted as representing a specific user.

Client credentials **are only suitable for Clients that can protect credentials**, not for SPAs or publicly distributed mobile apps with embedded client secrets. OAuth has other token-issuing mechanisms, but grant selection must follow current requirements and security recommendations; avoid implementing implicit or Resource Owner Password Credentials flows for new applications.

## 7. Specifics of the Client when using opaque access tokens

An opaque access token may just be a random string. The Client must treat it as **a secret value that must be transmitted intact**.

| Situation | What the Client should do | Mistakes to avoid |
|---|---|---|
| Receiving token | Read **access_token**, **token_type**, **expires_in** fields in the trusted response. | Splitting the string or assuming JWT structure. |
| Storing token | Use storage appropriate to the app model and protect against unauthorized access. | Writing tokens into logs, analytics, URLs, console, or public storage. |
| Calling RS | Send via HTTP **Authorization: Bearer** over TLS. | Putting tokens in query strings or sending to the wrong target API. |
| Tracking expiration | Rely on TTL/token response and receipt time; prepare to re-request a token per rules. | Looking for an exp claim by decoding the opaque token. |
| Detecting revocation | Handle **invalid_token**/401 errors; request a new token or re-authorization when valid. | Assuming the token is still usable because it remains in memory. |
| Changing scope/audience | Request a new token issued for the right permissions and resource. | Self-adding permissions or reusing a token from another API. |

An important distinction: **Client caching of tokens** aims to reuse an unexpired access token; **RS caching of introspection results** aims to reduce verification calls to the AS. These two caches belong to different roles and carry different risks. The Client cannot decide on its own whether a token has been revoked just by looking at its local cache.

### When the Client encounters API errors

- **401 Unauthorized / invalid_token:** the token was not accepted by the RS or is no longer valid. The Client may attempt the flow to obtain a new token per granted policy, then retry the request **with limits** if safe; if that fails, ask the user to re-authorize or report an error.
- **403 Forbidden / insufficient_scope:** the token may be valid but lacks required permissions. Do not continuously repeat the same request with the same token; trigger an appropriate permission-request flow if permitted, or report insufficient permissions.
- **503 Service Unavailable, timeout, network error:** may be a temporary outage at the API or a dependent system. The Client applies timeouts, bounded retries, and backoff, while avoiding automatically replaying create/update operations that could cause side effects without idempotency mechanisms.
- **Token endpoint errors:** handle OAuth responses appropriately, do not use incomplete tokens, and do not log access/refresh tokens for debugging.

There is no rule that every 401 code should refresh tokens infinitely. The Client needs to avoid **refresh or login loops**, limit retry counts, and distinguish authentication failures from insufficient permissions.

## 8. Managing token lifecycle from the Client side

Suppose the AS issues a token with **expires_in = 600** seconds. The Client can record the time the response was received and schedule obtaining a new token a small buffer before expiration so in-flight requests do not fail. The buffer must be chosen based on clock behavior, latency, and actual policy; never extend validity on the client side once expired.

~~~text
Nhận access token tại thời điểm t0
  |
  |--- Gọi API khi token có thể sử dụng
  |
  |--- Gần hết thời hạn -> xin token mới nếu có cơ chế được cấp
  |
  |--- Refresh thành công -> thay token cũ, bảo vệ token mới
  |
  |--- Refresh thất bại hoặc bị từ chối -> dừng dùng token cũ,
  |                                   yêu cầu ủy quyền lại khi cần
  |
  +--- Người dùng đăng xuất -> xóa thông tin phiên/token phía Client,
                               kết hợp cơ chế vô hiệu hóa ở AS nếu áp dụng
~~~

If the AS issues a **refresh token**, the Client must protect it strictly because it can be used to obtain multiple access tokens. The AS may enforce **rotation**, sender constraints, lifetime limits, and policy-based revocation, especially for public clients. When refresh tokens are rotated, the Client must replace the old value with the new one and handle cases where an old refresh token is rejected. When multiple requests encounter an expiring token simultaneously, they should coordinate to avoid concurrent refresh calls causing conflicts.

**Logging out on the Client** (clearing local state) and **revocation at the AS** are two different actions. Deleting a token from Client memory does not guarantee a leaked token is invalidated at every RS. If the system provides a token revocation endpoint, the Client uses it according to the contract and granted permissions; the RS may still be affected by introspection caching.

## 9. Protecting the Client against common security errors

### Binding the authorization flow

- Use **authorization code + PKCE with S256**, especially for public clients; store code_verifier per transaction and do not expose it externally.
- Use **state** or an equivalent request-binding mechanism to protect redirects against CSRF and response confusion. Do not use static, predictable state values.
- Register and validate **redirect URI** per policy; avoid open redirects, uncontrolled wildcards, and callback path abuse.
- Only communicate with trusted AS endpoints. If the Client can use multiple ASs, it must mitigate the risk of mixing responses between ASs (**mix-up attack**) by design.
- For **native apps**, prefer the system browser and platform-appropriate secure redirect mechanisms; do not collect user passwords in custom embedded WebViews.

### Protecting access tokens and refresh tokens

- Always use **HTTPS/TLS** when calling the AS and RS; never send Bearer tokens in URLs, referrers, or analytics telemetry.
- Minimize **scope**, lifetime, and audience to actual needs; a token intended for orders-api must not be reused for payments-api.
- For browsers, mitigate XSS with data sanitization, appropriate CSP, and limiting third-party scripts. If using BFF/session cookies, set appropriate cookie attributes (**Secure**, **HttpOnly**, **SameSite** per flow) and apply appropriate CSRF protections.
- For backends, store secrets/keys in a secret manager or equivalent protection mechanism, control access permissions, and rotate when needed. Do not commit secrets to source code.
- Only request permissions that are truly necessary and clearly inform users when additional permissions need approval.

### Resource security is a shared responsibility

A Client can hide buttons the user is not allowed to click to improve experience, but **cannot replace the Resource Server in enforcing authorization**. For example, even if the Client only displays orders belonging to user-42, the API must still check whether user-42 is allowed to read the requested order. Scope and audience must also be verified independently by the RS.

## 10. Example architecture choices for Client types

### Scenario A — Mobile app viewing order history

A mobile app running on a user's device is a **public client**. It opens the system browser, uses authorization code + PKCE, receives an opaque access token with minimum permission **orders:read**, and calls orders-api. The app does not embed a client secret. Tokens are stored in platform-appropriate secure storage with session management; if refresh tokens are needed, they must follow the AS's protection/rotation policy.

The RS receives the token and introspects it with the trusted AS. Even if the token is active, the RS still verifies scope, audience, and order ownership. If the token is revoked, the RS returns an invalid-token error; the Client stops using that token and proceeds to re-authorize through the flow.

### Scenario B — Website with Backend for Frontend

The browser communicates with the application backend via a protected session cookie. The backend acts as a **confidential OAuth Client**, executes authorization code + PKCE, keeps the opaque access token server-side, and uses the token to call orders-api. The browser does not need to receive the API access token. The backend is responsible for session limits, cookies, CSRF, and logout state synchronization.

### Scenario C — Midnight product synchronization job

A scheduled backend job is a **confidential client** and can request a token via client credentials for **catalog:read**. There is no interactive Resource Owner. The token is issued for the exact API, kept in job memory when needed, and not written to logs. When the token is invalid, the job tries requesting a new token within limits; if the AS has an outage, the job stops or reschedules according to policy, rather than bypassing authentication errors.

## 11. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "The Client is the user." | The Client is **the application**; the user may be the Resource Owner. |
| "An application with a client_id is authenticated." | client_id is only **an identifier**; the authentication method depends on Client type and AS configuration. |
| "An SPA embedding client_secret is a confidential client." | A public secret in distributed code cannot be protected; SPAs are normally public clients. |
| "The Client must decode an opaque token to know expiration." | The Client relies on the token issuance response and error handling; the RS verifies tokens via a trusted mechanism. |
| "The Client calls introspection to decide for itself if the API allows access." | Authority to check and grant API access belongs to the RS; introspection typically requires trusted-component authentication. |
| "Sufficient scope grants access to all data." | The RS also checks audience and policies on specific objects. |
| "Deleting a token from the browser means the token is revoked." | Local deletion does not mean the token loses validity at the AS/RS. |
| "ID tokens are used instead of access tokens to call APIs." | ID tokens serve the OIDC Client; the RS requires an appropriate access token. |

## 12. Self-check questions

1. In an order management application, which components are the Client, AS, RS, and Resource Owner?
2. Why can a mobile application not keep a client secret as safely as a backend?
3. Which step of the authorization code flow does PKCE protect? What does **state** protect?
4. When receiving an opaque access token with **expires_in = 600**, how does the Client track usage time?
5. A token has scope **orders:read** but was issued for audience **payments-api**. What should the Client and RS do?
6. Why must the Client not determine order read permissions merely by hiding buttons in the UI?
7. If a refresh token is rejected and the RS repeatedly returns 401, how should the Client break the loop?
8. When should client credentials be used instead of authorization code + PKCE?

**Remember:** The Client is the application that **requests and uses access permissions**. In an opaque token system, the Client treats the token as an uninterpretable value, protects it in transit and storage, uses it for the right API, and manages its lifecycle. The Authorization Server decides token issuance/management, while the Resource Server verifies the token and enforces actual access permissions.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
