# Authorization Code

**Chapter:** OAuth 2.0 Model  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

**Authorization Code** is an OAuth 2.0 authorization flow in which an application (OAuth Client) sends a user to the Authorization Server to authenticate and consent to an access scope, then receives a **short-lived, single-use authorization code**. The client exchanges the code at the token endpoint to obtain an access token. In modern designs, this flow should be paired with **Proof Key for Code Exchange (PKCE)** to bind the authorization code to the exact request that initiated the flow.

Key point for the opaque token module: **Authorization Code is a way to *obtain* an access token; an opaque token is a way to *represent* an access token**. After the code is exchanged, the Authorization Server may issue an opaque access token or a self-contained access token like a JWT. The Resource Server verifying an opaque token via **introspection** is a subsequent step, independent of which flow the Client used to receive the token.

## 1. What problem does Authorization Code solve?

Consider an order management application needing to call `orders-api` on an employee's behalf. If the application asks the user to give it their password directly, the application can see the login credentials and has difficulty supporting multi-factor authentication or centralized authentication policies. If the access token is returned directly via the browser's redirect URL, the token risks appearing in unintended places such as browser history, logs, or redirect handling.

Authorization Code solves this with **two legs having distinct roles**:

1. **Browser leg (front channel):** The Client directs the user to the Authorization Server. After login/consent, the Authorization Server redirects the browser back to the Client with a **code**, not an access token.
2. **Token exchange leg (token endpoint):** The Client sends the code along with PKCE proof and, for confidential clients, client authentication credentials. The Authorization Server verifies before returning the access token.

The code is still sensitive information: an attacker who obtains the code could try exchanging it for a token. Therefore, the design requires **single-use, short-lived codes bound to the client/redirect URI, PKCE, and `state` verification**. This flow significantly reduces putting access tokens through redirect URLs, though it does not automatically protect the token from all subsequent forms of theft.

### Distinguishing commonly confused values

| Value | What is it used for? | Who usually receives and uses it? |
|---|---|---|
| **Authorization code** | Temporary proof to exchange for tokens; short-lived, single-use. | Client receives via redirect then sends to token endpoint. |
| **Access token** | Represents granted permissions to call resources; has lifetime and permission limits. | Client sends to Resource Server. |
| **Opaque access token** | String-form access token not self-revealing claims; AS manages authoritative state. | Client passes as a bearer token; RS typically calls introspection. |
| **Refresh token** | Request a new access token per AS policy; may not be issued. | Client stores and uses at token endpoint, never sent to APIs. |
| **ID token (OpenID Connect)** | User identity authentication information per OIDC. | OIDC Client verifies and uses per OIDC protocol; do not use in place of access token to call APIs. |

OAuth 2.0 is primarily **access delegation**. To standardize *login* functionality and user identity, the **OpenID Connect (OIDC)** layer is typically used on top of OAuth 2.0.

## 2. Roles and communication channels

| Role | Example | Responsibility |
|---|---|---|
| Resource Owner | Employee using the system. | Logs in and, when prompted, approves access permissions. |
| Client | Web backend, mobile app, or SPA. | Initiates flow, stores transaction state, exchanges code for token, and calls APIs. |
| Authorization Server (AS) | `auth.example.test` | Authenticates user, validates requests, issues codes and tokens, manages permissions/tokens. |
| Resource Server (RS) | `orders-api` | Only accepts tokens matching the endpoint's resource and permissions; enforces business policy. |

A **confidential client** can keep client credentials safe, typically an application with a backend. A **public client** such as a mobile app or JavaScript running in a browser cannot reliably keep a client secret confidential. Both can use Authorization Code with PKCE, but how the client authenticates and how tokens are stored differ.

The next example uses a **web application with a backend** as the Client to clearly illustrate the server-side code exchange leg. For SPAs or mobile apps, the client still uses PKCE but **never embeds a client secret in code running on the user's device**.

## 3. Full Authorization Code + PKCE flow

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant B as Trình duyệt
    participant C as OAuth Client (backend)
    participant AS as Authorization Server
    participant RS as Resource Server (orders-api)
    U->>B: Mở trang đơn hàng
    B->>C: Bắt đầu yêu cầu cấp quyền
    C->>C: Tạo state, code_verifier và code_challenge
    C-->>B: Redirect đến /authorize (scope, state, challenge)
    B->>AS: GET /authorize
    AS->>U: Đăng nhập và xác nhận quyền nếu cần
    AS-->>B: Redirect về callback?code=...&state=...
    B->>C: Gọi callback có code và state
    C->>C: Đối chiếu state và giao dịch đã tạo
    C->>AS: POST /token với code, code_verifier, xác thực client
    AS->>AS: Kiểm code, redirect_uri, client và PKCE
    AS-->>C: access_token (ví dụ opaque), expires_in, scope
    C->>RS: GET /orders + Bearer access_token
    RS->>AS: Introspect opaque access token
    AS-->>RS: active, aud, scope, exp, sub...
    RS->>RS: Kiểm quyền và chính sách nghiệp vụ
    RS-->>C: Dữ liệu đơn hàng nếu được phép
    C-->>B: Kết quả ứng dụng
```

**Important handoff point:** the browser only carries the authorization code back to the callback; tokens are exchanged via the token endpoint over an HTTPS connection. In the backend model, the Client keeps the access token on the server side. In the SPA model, JavaScript code may receive the token directly from the token endpoint; PKCE does not automatically make the token "invisible" to the application's JavaScript.

## 4. Step-by-step controlled implementation

### Step 0: Client registration and configuration

Before running the flow, the Client must be registered with the AS:

- `client_id` identifies the Client; **not a secret**.
- One or more exact registered `redirect_uri` values, e.g. `https://app.example.test/oauth/callback`.
- List of allowed grant/response types; here `authorization_code` and `response_type=code`.
- Client authentication method at the token endpoint: client secret, private key, or another mechanism if a confidential client; public clients normally do not have this secret.
- Configuration of `authorization`, `token` endpoints, trusted issuer, and AS scope/audience policies.

Do not construct endpoints by arbitrarily concatenating user input strings. For systems supporting discovery, the Client can use verified AS metadata to configure endpoints. The Client must not accept an arbitrary redirect URI merely because the URL looks like a valid domain.

### Step 1: Generate state and PKCE for *each authorization turn*

The Client generates:

- **`state`:** an unpredictable random string bound to the session or authorization transaction. After redirect, the Client compares it against the stored value to defend against flow forgery and callback confusion.
- **`code_verifier`:** a random string with sufficient entropy, **43 to 128 characters** long from the allowed character set of RFC 7636; retained solely by the Client for use during code exchange.
- **`code_challenge`:** result derived from the verifier, typically `BASE64URL(SHA256(ASCII(code_verifier)))`, stripping `=` padding characters. The method is **`S256`**.

```text
code_verifier   = chuỗi bí mật ngẫu nhiên riêng cho giao dịch
code_challenge  = BASE64URL(SHA256(ASCII(code_verifier)))
challenge_method = S256
```

Do not reuse a fixed `code_verifier` across transactions. For a web backend, store the verifier and state in a **server-side session** or a protected state store. Never log the verifier, authorization code, access token, or client secret.

### Step 2: Direct the user to the authorization endpoint

Example request formatted for readability:

```http
GET /oauth2/authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&scope=orders%3Aread&state=RANDOM_STATE&code_challenge=BASE64URL_SHA256_VERIFIER&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

| Parameter | Meaning |
|---|---|
| `response_type=code` | Requests the Authorization Code flow. |
| `client_id` | Client registered at the AS. |
| `redirect_uri` | Callback registered and verified by the AS. |
| `scope=orders:read` | Access permissions requested by the Client; AS may issue a narrower scope. |
| `state` | Binds the response to the initiating transaction; verified on return. |
| `code_challenge`, `code_challenge_method=S256` | Binds the code to the Client's private verifier. |

Values `RANDOM_STATE` and `BASE64URL_SHA256_VERIFIER` are illustrative placeholders only; in production, fresh valid values must be generated for every transaction.

**Audience is not `scope` by default.** OAuth 2.0 defines scope, whereas how tokens are requested for a target API depends on the AS contract; if the AS supports **Resource Indicators (RFC 8707)**, the Client can send the `resource` parameter, e.g., `https://orders.example.test`, to specify the target resource. Do not blindly append `audience` to every URL assuming it is a universal OAuth 2.0 parameter.

### Step 3: AS authenticates and returns the authorization code

The AS authenticates the user per policy (password, SSO, MFA, etc.), verifies Client, redirect URI, and access permissions; it may present a consent screen. On success, the AS redirects the browser to the callback URL:

```http
HTTP/1.1 302 Found
Location: https://app.example.test/oauth/callback?code=CODE_9x7y2&state=RANDOM_STATE
```

The Client must match `state` against the value bound to the session/transaction just created. If mismatched, missing, or already used, **abort the flow and do not exchange the code**. For Clients communicating with multiple ASs, defend against **authorization server mix-up** by binding the transaction to the exact AS/issuer and verifying issuer info per supported protocol, e.g., RFC 9207.

An authorization code is a temporary secret. The callback should avoid placing the code in HTML bodies, logs, analytics, or third-party requests; after processing, redirect to a clean URL to reduce the risk of leaking the code via history, links, or referrers.

### Step 4: Client exchanges code at the token endpoint

The backend sends an HTTP POST to the configured endpoint. Example of a confidential client using HTTP Basic for client authentication and sending `code_verifier` in the form body:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-client-duoc-ma-hoa-base64>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_9x7y2&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&code_verifier=VERIFIER_DA_LUU
```

The example uses placeholders, not an executable `code_verifier` / `code_challenge` pair. **The AS must recompute the challenge** from the verifier and compare it with the challenge bound to the original code; simultaneously verifying client, redirect URI, code expiration, and whether the code has already been used.

In a public client, the request normally includes `client_id` in the body but **does not use an embedded client secret**. PKCE **does not replace** client authentication for confidential clients; and a client secret **does not replace** PKCE.

If all checks succeed, the AS may return an opaque access token:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_tk_R7nQ8b5Kp2x9...",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

Here `access_token` is opaque: the Client cannot decode the string itself to read `scope`, `sub`, `aud`, or `exp`. `expires_in=600` indicates the validity duration in seconds from when the response was generated. The AS may issue a `refresh_token` per policy, though it is **not mandatory** simply because the Client used Authorization Code.

The token response must be transmitted over HTTPS and protected from inappropriate caching. Clients must not display bearer tokens in URLs, logs, or analytics data. When using a web backend, tokens can be stored server-side while the browser uses a protected session cookie; the application must still defend against CSRF/XSS per its deployment model.

### Step 5: Call the API using the access token

The Client sends the opaque token to the Resource Server via the Authorization header:

```http
GET /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_tk_R7nQ8b5Kp2x9...
```

The Resource Server **does not check a "JWT signature"** because this string is not a JWT. Instead, per system policy, the RS asks the AS via **token introspection** (RFC 7662):

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opa_tk_R7nQ8b5Kp2x9...&token_type_hint=access_token
```

An illustrative response when the token is active:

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

The `active` field is central to introspection; the remaining fields depend on the AS and contract with the RS. The RS needs to:

1. Only accept `active: true` from a trusted introspection endpoint; `active: false` means do not accept the token.
2. Check that the token is unexpired, satisfies `audience` constraints for `orders-api`, and has scope `orders:read`. If policy mandates `aud` and the response lacks it, never assume the token is meant for this API.
3. Check business permissions: whether the user has permission to view **the specific order**; scope does not replace data-level authorization.

**The Client receives the access token, while the Resource Server is responsible for verifying the token.** Do not treat the Client having completed the Authorization Code flow as sufficient proof for the RS to trust every subsequent request.

## 5. PKCE, state, and client authentication protect against different risks

| Risk | Primary control | Explanation |
|---|---|---|
| Attacker intercepts authorization code during redirect. | **PKCE S256** | Without the original `code_verifier`, the attacker can hardly exchange the code for a token. |
| Callback is injected into a browser for a different transaction. | **`state` + session binding** | Client matches the callback with the exact transaction it initiated. |
| Redirecting token/code to an untrusted domain. | **Exact `redirect_uri` validation** | AS only redirects to callbacks registered per policy. |
| Attacker impersonates confidential client at token endpoint. | **Client authentication** | AS verifies registered client identity and authentication method. |
| Client sends code to the wrong Authorization Server. | **Issuer/AS binding** | Transaction binds to the exact AS, preventing confusion across multiple ASs. |
| Old code is reused. | **Short-lived, single-use code** | AS rejects expired or already-exchanged codes. |
| Access token stolen after issuance. | **Bearer token protection, short lifetime, revocation, and sender-constraining when needed** | PKCE protects code exchange, not by default binding access tokens to a device. |

### PKCE in action with a self-verifiable example

RFC 7636 provides a test vector example for the `S256` method:

```text
code_verifier:
dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk

code_challenge (S256):
E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
```

The Client sends **challenge** in the `/authorize` request, then sends **verifier** at `/token`. The AS holds this binding and only issues tokens if the proof matches. The Client does not pass the verifier in the browser request to the authorization endpoint.

### Are `state` and `nonce` the same?

No. `state` belongs to OAuth 2.0's request/response correlation mechanism and helps protect callbacks against CSRF. `nonce` is primarily used in **OpenID Connect** to bind an ID token to an authentication request, limiting replay within the OIDC context. Authorization Code used for pure OAuth 2.0 **does not require `nonce`**, whereas when using OIDC, all corresponding OIDC rules must be followed.

## 6. Token lifecycle after Authorization Code

Authorization Code finishes at the moment the AS issues the token. From here, the system shifts to the problem of **managing the access token**:

| Concern | How it is handled with opaque access tokens |
|---|---|
| Expiration | AS manages expiration; RS relies on introspection status and expiration info if provided. |
| Revocation | AS invalidates the token; subsequent introspections may return `active: false`. |
| Scope | RS checks permissions actually granted by AS, not merely what the Client originally requested. |
| Audience | RS verifies token matches target API, avoiding use of another API's token. |
| Introspection cache | TTL must be bounded by token expiration and revocation policy; stale caches can delay revocation effect. |
| AS outage | RS does not assume a token is valid on introspection timeout; apply **fail closed** or a controlled unexpired-cache policy. |
| Token renewal | If AS issues a refresh token, Client uses it per AS policy; refresh tokens must not be sent to RS and must be strictly protected. |

Example: the AS issues an opaque access token living 10 minutes, and the RS caches `active: true` results for 20 seconds. If the AS revokes the token right after the result is cached, the RS may continue accepting the token for nearly 20 more seconds, unless a cache invalidation mechanism exists. Therefore, "immediate revocation" requirements must be specified as an acceptable revocation latency bound.

If the system issues refresh tokens to public clients, strong protections must be applied per policy and current security guidelines, such as **refresh token rotation** or sender-constrained tokens. Having a refresh token does not make old access tokens indefinitely trusted.

## 7. Errors that must be handled properly

OAuth Clients and Resource Servers should not lump every error into "invalid token":

| Stage | Scenario | Typical handling |
|---|---|---|
| Authorization endpoint | User denies permission; AS returns `error=access_denied` when safe to redirect. | Display access denied; do not automatically loop authorization requests infinitely. |
| Callback | `state` wrong, missing, or already used. | Abort transaction immediately; do not exchange code. |
| Token endpoint | Code expired, reused, wrong redirect URI, or mismatched `code_verifier`; usually `invalid_grant`. | Cancel transaction and restart login/authorization when appropriate. |
| Token endpoint | Confidential client authentication failed; usually `invalid_client`. | Check backend client configuration and secrets; never send secrets to browser. |
| Token endpoint | Invalid or disallowed scope; may be `invalid_scope`. | Fix authorization request per AS policy. |
| Introspection endpoint | AS returns `active: false`. | RS rejects token per bearer token policy, usually 401. |
| Introspection endpoint | Timeout, HTTP error, invalid JSON response, or RS denied introspection permission. | RS does not grant access by guesswork; return appropriate dependency error, e.g. 503. |
| Resource Server | Token is active but lacks scope or blocked by business policy. | Usually 403; return error per RFC 6750 and API policy. |

Never expose authorization codes, access tokens, refresh tokens, client secrets, or `code_verifier` in error messages. Logs need non-sensitive transaction correlation info, error categories, and latency levels, rather than actual token strings.

## 8. Common deployment choices

**Web application with backend (confidential client):** backend generates `state` and PKCE, handles callback, exchanges code using client authentication, and keeps tokens server-side. Browser uses a session cookie with appropriate protection attributes. This avoids delivering access tokens directly to JavaScript running in the browser, though the backend must still handle sessions, CSRF, XSS, and access control.

**Single Page Application (public client):** SPA can use Authorization Code + PKCE with a token endpoint supporting public clients and proper CORS policies. SPAs cannot keep a client secret in source code distributed to users. JavaScript code may receive the access token, so XSS risks and token storage methods must be examined carefully. A BFF (Backend for Frontend) pattern can move token holding to a backend if architecture permits.

**Mobile application (public client):** uses Authorization Code + PKCE via the system browser or recommended equivalent mechanism, then returns to the app via a registered redirect URI. Never enter passwords into arbitrary embedded WebViews or embed static client secrets in app packages.

**Service-to-service communication without a user:** normally uses the **Client Credentials** grant when appropriate; no need to build an Authorization Code flow with browser redirects. The resulting token from Client Credentials can still be opaque and the RS can still introspect it.

**Implicit flow:** legacy mechanism that can pass access tokens through the front channel; per modern OAuth security practices, Authorization Code + PKCE is the preferred choice for Clients able to use this flow.

## 9. End-to-end scenario: from issuing code to allowing order reads

Suppose Client `orders-web` needs to read a list of orders. A design meeting security requirements can proceed as follows:

1. Client generates a fresh `state` and PKCE `S256`, then requests `response_type=code` and `scope=orders:read` at a trusted AS. If the AS supports resource indicators, request a token intended for `orders-api`.
2. User authenticates at the AS. AS issues a short-lived code for the exact registered client and callback.
3. Client verifies `state`, exchanges the code with the verifier over HTTPS. AS rejects expired, reused, wrong-callback, or PKCE-mismatched codes.
4. AS issues an opaque access token with approved lifetime and scope. Client keeps it safe and sends the token in `Authorization: Bearer` when calling `orders-api`.
5. RS introspects the token; verifies `active`, `aud`, `scope`, expiration, and permissions on individual orders. A token intended for `payments-api` cannot be used to call `orders-api` even while `active: true`.
6. When an account is locked, AS invalidates related tokens. RS stops accepting them once it gets the new state, within the designed cache latency limit.

**Self-check question:** If an authorization code has already been successfully exchanged, can an attacker who captures that same code keep using it? **No:** the AS must reject code reuse. If an attacker steals the *access token* after the code was exchanged, does PKCE automatically block using that bearer token? **No:** corresponding access token protections and revocation measures are required.

## 10. Remember

- **Authorization Code + PKCE** is the standard authorization flow for applications with users and redirects; it does not imply a specific access token format.
- **Code, access token, refresh token, and ID token** have different purposes. Do not use a code to call APIs; do not use an ID token in place of an access token.
- **`state` protects callback binding**, **PKCE protects code exchange**, **client authentication authenticates confidential clients**, and **exact redirect URIs** prevent misdirected redirects. These measures complement one another.
- The Authorization Server can issue an **opaque access token** after the Client exchanges the code; **the Resource Server introspects the token** and then checks `active`, audience, scope, and business permissions.
- A complete design must account for token lifetime, revocation, introspection caching, AS failures, and bearer token theft risks.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207)
