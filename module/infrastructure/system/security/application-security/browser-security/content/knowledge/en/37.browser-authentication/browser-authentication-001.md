# Browser authentication

## Learning Objectives

After this lesson, you will be able to:

- Explain how the browser participates in the authentication process and distinguish authentication from authorization.
- Compare session cookies, HTTP authentication, bearer tokens, OAuth 2.0/OpenID Connect, and passkeys/WebAuthn.
- Choose a method for maintaining login state suitable for a website, SPA, or Backend for Frontend (BFF) architecture.
- Protect login, callback, refresh, logout flows, and requests using credentials.
- Identify the impact of XSS, CSRF, CORS, SameSite, and third-party cookie policies on authentication.
- Test authentication state using DevTools and build a security checklist for web applications.

## 1. What is browser authentication?

Browser authentication is the process by which a web application verifies who the person using the browser is and maintains the logged-in state across requests or navigations. The browser provides the credential input UI, manages cookies, stores certain credentials, performs WebAuthn, and sends requests to the server. The final authentication decision must be verified on an authoritative server component.

A web page can display a username or hide a login button, but those UI changes do not prove that the next request is allowed. Users can modify JavaScript, call APIs directly, or alter data in the browser. The server must verify credentials and session state on every protected request.

Two concepts to distinguish:

- **Authentication:** verifying the identity of a user or client. For example, a logging-in user proves control of an account with a password and a passkey.
- **Authorization:** deciding which actions that identity is allowed to perform on which resources. For example, a logged-in user is only allowed to view their own profile or documents belonging to their tenant.

Successful login does not imply administrative privileges. A valid session only confirms identity and session state; each API still needs to enforce authorization checks by resource, action, and tenant.

## 2. Components in the authentication model

A web application typically has the following components:

| Component | Role |
| --- | --- |
| Browser UI | Collects login credentials, displays status, and initiates authentication actions. |
| Browser credential store | May store saved passwords, passkeys, or login credentials that the user allows the browser to manage. |
| Frontend JavaScript | Calls login endpoints, handles callbacks, updates the UI, and calls APIs. This code runs in the application's origin and can therefore be affected by XSS. |
| Authentication server / Identity Provider (IdP) | Verifies passwords, passkeys, MFA, or federated credentials; issues authentication results. |
| Session/token service | Maintains sessions or issues/verifies tokens. |
| Application API | Verifies sessions/tokens and checks permissions before returning data or performing changes. |

General flow:

```mermaid
sequenceDiagram
  participant U as User
  participant B as Browser
  participant A as Auth server / IdP
  participant API as Application API
  U->>B: Enter credentials or use passkey
  B->>A: Send authentication request
  A->>A: Verify credentials and policy
  A-->>B: Login result / authorization code
  B->>A: Complete callback or create session
  A-->>B: Session cookie or token result
  B->>API: Request with credentials
  API->>API: Verify session/token and permissions
  API-->>B: Authorized data
```

This is a high-level diagram. In a BFF architecture, the browser typically receives only the application's session cookie; the BFF keeps access tokens/refresh tokens on the server side. In a pure SPA, JavaScript may directly receive the access token and send it in the `Authorization` header. The two approaches have different attack surfaces and operational requirements.

## 3. Session cookie: the common model for websites

### 3.1. How does a session work?

In the traditional session model, the server creates a random session after successful authentication. The browser holds the session identifier in a cookie and sends the cookie on matching requests. The server uses that identifier to look up the session state in server-side storage.

Example login response:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=opaque-random-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json
```

The cookie value should be an unpredictable random identifier that does not directly contain passwords, roles, personal data, or session information that can be decoded without the server. The server holds information such as user ID, creation time, expiration time, revocation status, and required attributes.

When the browser calls a same-origin API, the cookie is sent according to cookie rules. The server looks up the session, checks whether the session is still valid, and then identifies the principal to apply authorization.

### 3.2. Security cookie attributes

| Attribute | Effect |
| --- | --- |
| `Secure` | Sends the cookie only over secure connections such as HTTPS. Production should use HTTPS for the entire site. |
| `HttpOnly` | Prevents JavaScript from reading the cookie via `document.cookie`. XSS can still send same-origin requests using the automatically attached cookie, but cannot directly read this cookie's value. |
| `SameSite=Strict` | Restricts sending the cookie in cross-site contexts; may affect some navigation flows from external websites. |
| `SameSite=Lax` | Allows the cookie in certain safe top-level navigations while restricting many other cross-site requests. This is a common choice for session cookies. |
| `SameSite=None` | Allows sending in cross-site contexts if the cookie has `Secure`; still subject to browser third-party cookie blocking/partitioning policies. |
| `Path` | Restricts the request paths to which the cookie is sent. `Path` is not a strong security boundary between applications on the same host. |
| `Domain` | Expands cookie scope to the domain and matching subdomains. Omit `Domain` to create a host-only cookie if sharing is not needed. |
| `Max-Age` / `Expires` | Defines the cookie lifetime in the browser. The server-side session still needs its own expiration and revocation rules. |

For a session cookie of an application running on a single host, the `__Host-` prefix can be used:

```http
Set-Cookie: __Host-session=opaque-random-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

A `__Host-` cookie must be set from a secure origin, have `Path=/`, and must not have a `Domain` attribute. This rule helps prevent subdomains from setting a cookie with the same name and a broader scope. If the application needs a cookie shared across multiple subdomains, a different design must be chosen and the risks of a broad domain scope must be evaluated.

### 3.3. Session lifecycle management

The server needs to manage sessions according to clear rules:

- Generate a new session ID after successful login; do not upgrade a user-controlled session ID from an anonymous state to an authenticated state.
- Rotate the session ID after login, password change, or significant privilege changes to reduce session fixation.
- Apply both idle timeout and absolute lifetime based on the application's sensitivity.
- Revoke sessions upon logout, password reset, risk detection, or administrative account lockout per policy.
- Limit concurrent sessions if business requirements dictate, and provide a way to view/revoke logged-in devices.
- Do not log session IDs or intact cookies in logs, analytics, or error reports.

Deleting the cookie in the browser does not automatically revoke the session on the server. Conversely, revoking the session on the server invalidates the old cookie even if it still exists in the browser. Logout needs to perform both actions.

### 3.4. Password login and login forms

Login forms should submit passwords over HTTPS using the POST method. Use semantic autocomplete so password managers and browsers recognize the fields accurately:

```html
<form method="post" action="/login">
  <label for="username">Email or username</label>
  <input
    id="username"
    name="username"
    type="text"
    autocomplete="username"
    required
  >

  <label for="password">Password</label>
  <input
    id="password"
    name="password"
    type="password"
    autocomplete="current-password"
    required
  >

  <button type="submit">Log in</button>
</form>
```

For password change or creation forms, use `autocomplete="new-password"`. Do not disable password managers or pasting just to force users to type manually; those measures often reduce the ability to use strong and unique passwords.

The server must handle passwords securely: store passwords as a dedicated slow hash such as Argon2id (or an appropriate algorithm per platform), using a unique salt per password and appropriate cost parameters. Do not use reversible encryption or store plaintext. Do not log passwords in logs, traces, analytics, or error messages. Apply rate limiting and credential stuffing detection; login error messages should avoid revealing whether an account exists. Password reset workflows require random, short-lived, single-use tokens and must revoke sessions per policy after a reset. Login forms also need to be evaluated for login CSRF: an attacker can force a victim to log into an attacker-controlled account, causing the victim to inadvertently enter data into that account. Use transaction tokens/pre-auth sessions and validate `Origin` or Fetch Metadata according to an appropriate policy.

The browser can save and autofill passwords, but autofill does not replace server-side authentication. The application also should not read saved passwords from the password manager on its own or put passwords into Web Storage to maintain login state.

### 3.5. Cookies and Fetch credentials mode

The Fetch API has a `credentials` property that controls sending credentials such as cookies in requests and handling `Set-Cookie` in responses:

| Value | Behavior |
| --- | --- |
| `omit` | Do not send credentials and do not process credentials from the response for this request. |
| `same-origin` | Only send credentials for same-origin requests. This is the Fetch API default. |
| `include` | Allows sending credentials even on cross-origin requests; cookies remain subject to `SameSite`, Secure, third-party cookie blocking, and storage partitioning. |

Example cross-origin request with cookies:

```js
const response = await fetch("https://api.example.net/me", {
  credentials: "include"
});
```

The API must configure CORS with `Access-Control-Allow-Credentials: true` and `Access-Control-Allow-Origin` set to a specific origin; the wildcard `*` cannot be used for responses with credentials. With XHR, the corresponding mechanism is `withCredentials = true`. These configurations only control credentials and the browser's response-reading permissions; the server still needs to verify the session, authorization, and CSRF.

## 4. HTTP authentication

HTTP defines authentication mechanisms such as Basic and Digest. With HTTP Basic, the server returns a `WWW-Authenticate` challenge; the browser may display a dialog prompting for username/password and send credentials in the `Authorization` header on subsequent requests.

Example challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="Internal tools"
```

The subsequent request looks like:

```http
GET /reports HTTP/1.1
Authorization: Basic dXNlcjpwYXNzd29yZA==
```

The Basic value is simply Base64 of the `username:password` string, not encryption. HTTPS must be used to protect credentials in transit. Basic authentication also has drawbacks regarding logout experience, credential management, and MFA integration; it should not be treated on its own as complete session management.

Digest authentication avoids sending passwords in Basic form but has compatibility limitations and does not replace modern authentication systems. For new web applications, session cookies, OIDC, or passkeys are generally more suitable. Do not deploy an HTTP authentication mechanism without evaluating credential caching behavior and logout capabilities of target browsers.

## 5. Token-based authentication

### 5.1. Bearer token

With a bearer token, anyone possessing the token can use it according to the granted permissions and lifetime. An SPA can send an access token via header:

```js
const response = await fetch("https://api.example.com/me", {
  headers: {
    Authorization: `Bearer ${accessToken}`
  }
});
```

The server must verify the signature or look up the token according to the chosen mechanism, checking issuer/audience, expiration, scope/permission, and revocation status if supported by the system. Do not accept a token merely because its payload looks like valid JSON.

For cross-origin requests, `Authorization` is not a CORS-safelisted header. The browser typically sends an `OPTIONS` preflight; the API needs to allow the appropriate origin and header via CORS. CORS only determines whether JavaScript is allowed to read the response; it does not replace token verification or authorization.

### 5.2. JWT is not secret data

A JWT typically has three Base64URL-encoded parts: header, payload, and signature. In a standard signed JWT, the payload can be read by anyone holding the token. Do not place passwords, secrets, or unnecessary personal data in claims. A signature helps detect token tampering; it does not encrypt the payload.

When verifying a JWT, the server needs to check the allowed algorithm, signature, `iss`, `aud`, `exp`, `nbf` if present, and required claims per policy. Do not select an algorithm based on a value provided by an untrusted token without an allowlist. For JWTs containing permissions, consider the time until permission revocation takes effect and the token lifetime; self-contained tokens are generally hard to revoke immediately without a denylist, introspection, or short lifetimes.

### 5.3. Where to store tokens?

No token storage location is immune to XSS. Choose an architecture based on the likelihood and consequences of unauthorized JavaScript execution in the origin.

| Storage method | Characteristics and risks |
| --- | --- |
| JavaScript memory | The token disappears when the context is destroyed/reloaded, reducing long-term persistence. Running XSS can still read the token or call APIs on behalf of the user. |
| `localStorage` | Easy to use and persists across reloads, but any same-origin JavaScript can read it; tokens can persist long-term on shared devices. Long-lived refresh tokens should not be stored here. |
| `sessionStorage` | Typically bound to the tab/browsing context and cleared when the context ends; same-origin JavaScript can still read it. Does not protect against XSS. |
| IndexedDB | Supports structured data and asynchronous access, but same-origin JavaScript can access it; not an XSS-proof secret vault. |
| HttpOnly cookie | JavaScript cannot read the cookie value, but the browser automatically sends the cookie according to scope and policy. Requires CSRF protection and server-side session management. |
| BFF holding tokens server-side | The browser holds a BFF session cookie; access/refresh tokens are stored on the server side. Reduces the ability of JavaScript to extract OAuth tokens, but still requires XSS and CSRF defenses because XSS can call the BFF using the user's session. |

If using an SPA directly with OAuth tokens, it is generally best to keep the access token in memory and use refresh token rotation or an appropriate sender-constrained mechanism per the IdP's guidance. If the product has a backend, the BFF pattern generally reduces the credentials accessible from JavaScript. Do not store client secrets or long-lived private keys in the frontend bundle; any user can download and analyze the bundle.

## 6. OAuth 2.0 and OpenID Connect in the browser

OAuth 2.0 is a resource access authorization framework. OpenID Connect (OIDC) adds an identity authentication layer on top of OAuth 2.0 and provides an ID Token. Therefore, when an application needs to authenticate users via an Identity Provider, OIDC is typically the appropriate protocol.

### 6.1. Authorization Code Flow with PKCE

For browser public client applications, the commonly recommended flow is Authorization Code Flow with PKCE. An SPA cannot keep a client secret secure because the code runs on the user's device.

High-level steps:

1. The SPA or BFF transaction manager generates `state`, `nonce` (when using OIDC), and a PKCE `code_verifier`/`code_challenge` pair using a cryptographic random number generator, then binds them to the pending login transaction.
2. The browser redirects the user to the IdP's authorization endpoint, sending `client_id`, `redirect_uri`, `response_type=code`, `scope`, `state`, `nonce`, and `code_challenge`.
3. The user authenticates with the IdP and grants the requested permissions.
4. The IdP redirects back to the registered `redirect_uri` with the authorization code and `state`.
5. The application compares `state` with the value stored for the login transaction; if it does not match, abort the flow.
6. The client/BFF exchanges the code at the token endpoint along with `code_verifier`; the IdP verifies PKCE.
7. For OIDC, the application verifies the ID Token, including signature, issuer, audience, expiration, nonce, and related checks.
8. The application creates a local session or maintains tokens according to the chosen architecture.

```mermaid
sequenceDiagram
  participant B as Browser / App
  participant I as Identity Provider
  participant R as Application / BFF
  B->>B: Generate state, nonce, code_verifier
  B->>I: Authorization request + code_challenge
  I->>I: Authenticate user
  I-->>B: Redirect with code + state
  B->>B: Verify state
  B->>R: Send code / callback
  R->>I: Token request + code_verifier
  I-->>R: ID token / access token
  R->>R: Verify token and create session
  R-->>B: Session cookie
```

`state`, `nonce`, and PKCE address different risks:

- `state` binds the callback to the login transaction initiated by the browser, helping prevent login CSRF and certain types of response injection.
- `nonce` binds the ID Token to the original OIDC request, helping detect replayed tokens or tokens injected into the wrong session.
- PKCE binds the authorization code to the client that initiated the transaction, reducing the risk of an intercepted code being exchanged by another client.

These values must be generated with a cryptographic random generator, bound to the specific transaction, expired appropriately, and used only once. Do not use `Math.random()` to generate state, nonce, verifiers, or session identifiers.

### 6.2. Redirect URI and callback

Register exact redirect URIs at the IdP. Avoid broad wildcards or redirects based on arbitrary URLs provided via query string. The callback needs to verify `state`, handle errors, reject already-used codes, and avoid logging codes/tokens. After processing the callback, redirect to an allowlisted internal URL to prevent open redirects.

If the callback uses a cross-site POST (`response_mode=form_post`), transaction cookies may be affected by `SameSite`. Design cookie/transaction state to fit the response mode and test across target browsers; do not downgrade all session cookies to `SameSite=None` just to fix the callback.

### 6.3. Avoid Implicit Flow and password grant

Implicit Flow was previously used for SPAs but is no longer a recommended choice for new applications. Authorization Code Flow with PKCE provides safer code handling. The Resource Owner Password Credentials grant (password grant) is also unsuitable for modern browser applications because it forces the application to handle the user's password directly and does not fully support interactive authentication flows such as MFA, passkeys, or federated login.

Do not hand-roll OAuth/OIDC protocols by manually assembling URLs and tokens. Use a maintained library, properly configure issuer, audience, redirect URI, and perform security checks according to the IdP's documentation.

## 7. Passkeys and Web Authentication (WebAuthn)

Passkeys allow users to authenticate using a cryptographic credential bound to a website, often synced across a device ecosystem or stored in an authenticator. WebAuthn is the browser API for registering and using public-key credentials. The private key is not sent to the website; the server stores the public key and verifies the signature during login.

WebAuthn requires a secure context (typically HTTPS; `localhost` is supported for development), and the credential is bound to a relying party ID (RP ID) valid for the current origin. The RP ID is typically the website's hostname or a valid parent domain per WebAuthn rules; an arbitrary RP ID on another domain cannot be used.

### 7.1. Passkey registration

High-level registration flow:

1. The user has an existing session or completes an appropriate identity verification step.
2. The server generates a short-lived random challenge bound to the user and the registration session.
3. The browser calls `navigator.credentials.create()` with `publicKey` options provided by the server.
4. The authenticator generates a key pair for the credential and returns an attestation object; the level of attestation verification depends on the application's policy.
5. The browser sends the result back to the server.
6. The server verifies the challenge, origin, RP ID hash, credential type, flags, and attestation policy if applicable; it then stores the credential ID and public key.

### 7.2. Signing in with a passkey

The authentication flow typically uses `navigator.credentials.get()`:

```js
const optionsResponse = await fetch("/api/webauthn/authentication-options", {
  method: "POST",
  credentials: "same-origin",
  headers: { "Content-Type": "application/json" }
});

const publicKeyOptions = await optionsResponse.json();
publicKeyOptions.challenge = decodeBase64Url(publicKeyOptions.challenge);
publicKeyOptions.allowCredentials = publicKeyOptions.allowCredentials?.map(
  (item) => ({ ...item, id: decodeBase64Url(item.id) })
);

const assertion = await navigator.credentials.get({
  publicKey: publicKeyOptions
});

await fetch("/api/webauthn/authenticate", {
  method: "POST",
  credentials: "same-origin",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(encodeAssertion(assertion))
});
```

This code only illustrates data exchange; `decodeBase64Url()` and `encodeAssertion()` must properly convert binary fields according to the WebAuthn specification. Do not verify signatures on the frontend. The server must verify an unused challenge, the exact origin, the RP ID hash, the signature using the registered public key, the credential ID, and user presence/user verification flags per policy.

WebAuthn binds credentials to the origin and RP ID, providing better phishing resistance than traditional passwords. However, the server must still validate the result according to the standard and associate the credential with the right account. Challenges must be random, short-lived, stored server-side, and accepted only once. Do not reuse challenges across multiple login sessions.

### 7.3. MFA and user verification

Passkeys can use local verification via PIN, biometrics, or device unlock mechanisms. Depending on the authenticator, the `userVerified` flag indicates whether the user was verified at the authenticator. Applications need to define which actions require user verification or step-up authentication, such as changing payment information or adding a new login method.

SMS-based MFA can improve protection over passwords alone, but is vulnerable to SIM swapping and phishing. TOTP can also be phished in real time. Passkeys/WebAuthn offer stronger phishing resistance because credentials are bound to the RP ID/origin, though secure account recovery and backup device management workflows are still necessary.

## 8. CSRF and cookie-based authentication

CSRF occurs when the browser automatically sends credentials (typically cookies) to a target website while the request is initiated from another site. An attacker can cause the browser to send state-changing requests that the user did not intend to perform.

Several measures need to work together:

- Set session cookies to `SameSite=Lax` or `Strict` if product flows permit; use `Secure` and `HttpOnly`.
- Use CSRF tokens for state-changing requests according to an appropriate model. Tokens must be bound to the session and verified on the server side.
- Check `Origin` and/or Fetch Metadata such as `Sec-Fetch-Site` on the server for sensitive endpoints; handle clients that do not send headers according to a clear policy.
- Do not use GET for data-modifying operations.
- Require re-authentication or step-up authentication for high-risk actions.
- Do not treat CORS as a CSRF mitigation. CORS primarily determines whether cross-origin scripts can read the response; simple requests can still reach the server.

Example state-changing request with a CSRF token:

```js
await fetch("/api/profile/email", {
  method: "PATCH",
  credentials: "same-origin",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": csrfToken
  },
  body: JSON.stringify({ email: "new-address@example.com" })
});
```

The server must verify the token, session, permissions, and input data. Do not accept a request merely because it has an `X-CSRF-Token` header; compare it against a valid token bound to the session. Custom headers can cause cross-origin fetches to require preflight, but this is only a property of the request and does not replace server-side token verification.

## 9. XSS and credentials in the browser

XSS allows untrusted JavaScript code to run in the application's origin. When XSS occurs, an attacker can read data accessible to JavaScript, alter the UI, call APIs on behalf of the user, and steal tokens stored in Web Storage or memory. `HttpOnly` protects cookie values from direct reading, but does not prevent malicious scripts from making same-origin requests with cookies automatically attached.

Reduce XSS risk by:

- Contextually encoding output for HTML, attribute, URL, CSS, and JavaScript contexts.
- Avoiding `innerHTML`, `document.write`, `eval`, and execution sinks when safer APIs are available.
- Using Content Security Policy with nonces/hashes and restricting script sources.
- Considering Trusted Types for dangerous DOM sinks on supported browsers.
- Controlling dependencies, third-party scripts, and asset deployment permissions.
- Not storing refresh tokens or long-lived secrets in `localStorage`.
- Limiting token/session lifetimes and providing revocation procedures.

Do not claim that using HttpOnly cookies makes XSS harmless. XSS can still manipulate the UI and call APIs that the current user has permission to call. XSS prevention is a requirement independent of how sessions are stored.

## 10. Third-party cookies and login in iframes

Some applications embed login pages or authentication content from another domain inside an iframe. Third-party cookies are increasingly restricted or partitioned by browsers. Therefore, flows relying on an iframe always being able to read IdP cookies may not work reliably.

Design approaches to consider:

- Use a top-level redirect to the IdP and return to a registered callback.
- Use a popup when product UX requires it, verifying `postMessage` by exact origin and controlling opener/window references.
- Use a BFF to manage tokens server-side and keep a same-site session cookie for the application.
- If cross-site embedding is truly needed, evaluate the Storage Access API and partitioned storage mechanisms per browser support; do not assume the user will always grant access.
- Do not use `postMessage(..., "*")` to transfer tokens or authentication data. The receiver needs to verify `event.origin`, `event.source`, and the schema.

When using a popup, the callback needs to verify the exact window that opened the flow and check `state`. Do not accept an authorization code or token from just any window simply because the message has the right structure.

## 11. Logout, refresh, and credential revocation

Logout needs to terminate the server-side session and clear browser-side state. Example with a session cookie:

```js
async function logout() {
  const response = await fetch("/api/logout", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "X-CSRF-Token": readCsrfToken()
    }
  });

  if (!response.ok) {
    throw new Error("Logout was not confirmed by the server.");
  }

  clearInMemoryUserState();
  clearAccountSpecificCaches();
  window.location.replace("/login");
}
```

The server needs to revoke the session and send an expired cookie with the same name, path, and domain as the original cookie. For a `__Host-session` cookie, for example:

```http
Set-Cookie: __Host-session=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

With OAuth/OIDC, local logout and logout at the IdP are two separate operations. The application needs to decide whether to call the end-session endpoint, how to handle post-logout redirects, and how to revoke refresh tokens. Do not merely delete local cookies and claim that tokens at the IdP have been revoked.

If using refresh tokens, apply rotation and reuse detection per the IdP's capabilities. When an unauthorized refresh token reuse occurs, the server can revoke the token family or session according to policy. Short-lived access tokens help limit the exposure window if leaked; the system still needs to handle revoked permissions and failed refreshes.

Logging out in one tab should synchronize state with other tabs. `BroadcastChannel` or `storage` events can be used to tell other tabs to clear state and navigate. This is only UI synchronization; the server must still reject revoked sessions.

## 12. Security headers and caching for authentication pages

Login and callback pages frequently process sensitive data. Consider appropriate headers:

```http
Cache-Control: no-store
Referrer-Policy: strict-origin-when-cross-origin
X-Content-Type-Options: nosniff
Content-Security-Policy: default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; script-src 'self'
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

This is an illustrative configuration. CSP must be tailored to the IdP, CDN, inline scripts, and actual architecture; prefer nonces/hashes for necessary inline scripts. `frame-ancestors 'none'` is appropriate if the page is not meant to be embedded; if embedding is required, allowlist specific origins and evaluate clickjacking. HSTS `includeSubDomains` should only be enabled when all subdomains are HTTPS-ready.

Callbacks containing authorization codes, state, or error information should not be cached in shared caches. Avoid placing tokens in URL fragments/queries outside protocol requirements and do not send sensitive callback URLs to analytics. Clean up the URL after processing the code if the flow requires it, while ensuring server-side logs redact sensitive data.

## 13. Testing browser authentication

Use test accounts and staging/local environments. Do not use production tokens or passwords in DevTools, screenshots, or reports.

| Scenario | How to test | Expected result |
| --- | --- | --- |
| Session fixation | Record the session ID before login, then log in. | The server issues a new session ID after authentication. |
| Cookie attributes | Inspect `Set-Cookie` in Network/Application. | Session cookie has `Secure`, `HttpOnly`, `SameSite`, and appropriate host/path scope. |
| Session expiration | Wait for idle timeout or use an expired test session. | Private APIs reject the request and the frontend handles the expired login state. |
| Logout | Log out, then replay the old cookie in a lab environment. | Server rejects the old session; browser receives an expired cookie. |
| CSRF | Attempt a state-changing request from a different lab origin. | Server rejects requests lacking a valid token/Origin per policy. |
| XSS in test area | Insert a test payload into rendered content. | Payload is encoded/blocked; cannot read credentials or perform unauthorized actions. |
| Token storage | Inspect Local Storage, Session Storage, IndexedDB, and memory. | No long-lived secrets stored outside the approved design. |
| OIDC callback | Try wrong state, expired code, different redirect URI, and mismatched nonce. | Callback rejects invalid transactions. |
| PKCE | Try exchanging a code with a wrong verifier or an already-used code. | Token endpoint rejects the request. |
| WebAuthn | Try an old challenge, wrong origin, or credential not belonging to the user. | Server rejects invalid assertions. |
| Multi-tab logout | Open two tabs and log out in one tab. | The other tab resets its UI; APIs reject the revoked session. |
| Third-party cookies | Test the flow in a browser blocking third-party cookies. | Login flow has a top-level redirect fallback or compatible design. |

### 13.1. Observing with DevTools

In the Network tab, select login, callback, refresh, and logout requests. Inspect status, redirect chain, `Set-Cookie`, request cookies, `Authorization`, cache headers, and CORS errors. In Application/Storage, inspect cookies and Web Storage; remember that DevTools can display sensitive information that JavaScript cannot read, such as `HttpOnly` cookies.

In the Console, watch for WebAuthn, CORS, CSP, and JavaScript errors. For WebAuthn, verify the origin/RP ID used by the application and the challenge status in server logs. For OIDC, use redacted logs to correlate state/nonce per transaction without logging raw codes or tokens.

## 14. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only hiding content on the frontend after logout | Server-side session may still be valid. | Revoke the session on the server and require APIs to re-verify. |
| Storing long-lived refresh tokens in `localStorage` | XSS can read and exfiltrate tokens. | Prefer BFF/HttpOnly sessions or controlled token architectures with rotation. |
| Assuming HttpOnly cookies stop all XSS impact | Malicious scripts can still call APIs using automatically sent cookies. | XSS prevention, CSP/Trusted Types, and server-side authorization. |
| Using CORS for CSRF protection | Simple requests can still reach the server and cause side effects. | CSRF tokens, SameSite, Origin/Fetch Metadata, and permission checks. |
| Using JWTs without verifying `iss`, `aud`, `exp` | Tokens not meant for the API or expired tokens may still be accepted. | Verify the signature and all claims per policy. |
| Skipping `state` or PKCE in OIDC | Vulnerable to login CSRF, code injection, or code interception. | Use Authorization Code + PKCE and validate state/nonce. |
| Treating Base64URL-encoded JWT payloads as secret | Claims can be read by anyone holding the token. | Do not put secrets in payloads; use separate standard encryption if truly needed. |
| Trusting the browser to have verified a passkey instead of the server | Clients can send forged assertions or old challenges. | Server verifies challenge, origin, RP ID, signature, and credential. |
| Only deleting cookies on logout | Server sessions or refresh tokens may remain valid. | Revoke sessions/tokens and expire cookies. |
| Assuming iframe login always works | Third-party cookie blocking can drop IdP state. | Prefer top-level redirects/BFF and test on target browsers. |

## 15. Hands-on lab

Build a demo application with a login page, a private API, and two authentication methods for comparison. Use dummy accounts and a local/staging environment.

1. Implement a session cookie with appropriate `Secure`, `HttpOnly`, `SameSite`; generate a new session ID after login.
2. Protect an `/api/me` API with the session and enforce authorization checks on the server.
3. Add a logout endpoint to revoke the session and expire the cookie; attempt replaying the old cookie.
4. Create a demo SPA using Authorization Code + PKCE with a test IdP or sandbox environment. Verify state, nonce, redirect URI, and verifier.
5. Register and sign in using WebAuthn/passkey; test an expired challenge or invalid assertion.
6. Create a state-changing request and test CSRF tokens along with SameSite from a different-origin lab page.
7. Test XSS in rendered content within a test environment; observe the difference between HttpOnly cookies and tokens in Web Storage.
8. Open two tabs, log out in one tab, and verify state synchronization as well as server rejection of the old session.
9. Record cookie attributes, Network traces, and test results after redacting credentials.

Complete the lab when you can explain how the browser stores and sends credentials, where the server verifies identity and permissions, how to choose sessions/tokens/passkeys fitting the architecture, and which defense layers are needed to mitigate XSS, CSRF, token theft, and callback flaws.
