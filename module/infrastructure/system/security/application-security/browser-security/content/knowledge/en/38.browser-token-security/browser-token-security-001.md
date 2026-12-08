# Access Tokens in the Browser

## 1. What Is an Access Token?

An access token is a credential that a client sends to a resource server to prove that a request is authorized to perform an operation or access a resource within the granted scope. In web applications, the browser typically sends the access token via an HTTP header:

```http
Authorization: Bearer ACCESS_TOKEN
```

With a bearer token, any party that possesses the token can use it according to the granted permissions. Therefore, an access token must be treated as a secret that grants access. If a token is copied into logs, URLs, analytics, or stolen by malicious JavaScript, an attacker can use the token from another device until the token expires or is revoked by the system's mechanism.

An access token can be an opaque string issued by the authorization server or a structured JWT. The client should not assume every access token is a JWT, nor should it decode a JWT itself and treat the contents as proof of authentication. The resource server is responsible for verifying the token, signature, issuer, audience, expiration, and access permissions.

In the browser, protecting an access token is harder than on a traditional server because JavaScript running in the same environment can access application data. XSS can read tokens from storage or use the page's permissions to call APIs on behalf of the user. An HttpOnly cookie restricts JavaScript's ability to read the cookie, but introduces CSRF challenges if the cookie is automatically sent with requests.

This lesson focuses on how browser applications receive, store, use, refresh, and clear access tokens; and compares a self-managed token SPA with the Backend for Frontend (BFF) architecture.

After this lesson, you will be able to:

- Explain bearer access tokens and the permission scope a token represents.
- Distinguish between an access token, an ID token, and a refresh token.
- Choose a BFF or SPA OAuth architecture suited to the threat model.
- Evaluate the risks of memory, localStorage, sessionStorage, IndexedDB, and cookies.
- Use the Authorization Code Flow with PKCE for public browser clients.
- Send tokens to the right resource server and control audience/scope.
- Mitigate the risks of XSS, CSRF, token leakage, and replay.
- Handle expiry, refresh rotation, logout, and revocation.
- Test the token lifecycle using DevTools and API tests.

## 2. Access Token, ID Token, and Refresh Token

The three token types serve different purposes:

| Type | Purpose | Where Used |
| --- | --- | --- |
| Access token | Grants permission to call a resource/API within a specific scope. | Sent to the resource server via the designed mechanism, typically the Authorization header. |
| ID token | Carries user authentication information for the client in OpenID Connect. | Validated by the client per OIDC to determine the login result and subject information. |
| Refresh token | Exchanged for a new access token when the access token expires. | Sent to the authorization server, not to ordinary resource APIs. |

Do not send an ID token in place of an access token to an API. An ID token is issued to the client for the client's audience; the resource server may reject it due to the wrong audience and wrong purpose.

A refresh token typically has a longer lifetime than an access token and carries high value. If a browser SPA holds a refresh token, XSS can steal the token or use the application as a proxy to refresh the session. Many systems should keep refresh tokens on the backend/BFF rather than exposing them to JavaScript.

### 2.1 Access Tokens Are Not Session Cookies

An access token is typically attached to requests explicitly by the client. A cookie can be sent automatically by the browser according to domain, path, SameSite, and other attributes. The two mechanisms have different threat models:

- A bearer token in an Authorization header is not automatically attached by the browser to every cross-site request.
- Session cookies can be automatically sent by the browser, so CSRF protection is required.
- JavaScript can read tokens in localStorage or memory if running in the same origin.
- A cookie with `HttpOnly` cannot be read directly via `document.cookie`, but XSS can still perform actions within the logged-in session.

No storage choice eliminates all risks. You need to choose an architecture based on your ability to control XSS, CSRF, backend infrastructure, and user experience.

## 3. Bearer Tokens and Access Permissions

A bearer token has the property "whoever holds the token can use the token." The server usually does not require the client to prove possession of a separate private key when sending the token. Therefore, protecting the secret and limiting the token's scope are critical.

An access token should have:

- A short lifetime appropriate to the risk and user experience.
- An audience pointing only to the intended resource server.
- Minimum scopes/permissions needed for the functionality.
- A trusted issuer and clear format/validation.
- A revocation mechanism or impact mitigation when exposed, if required by the system.

For example, a token with the `orders:read` permission for the orders API should not be accepted at the user administration API. The resource server must check permissions on every request; hiding buttons in the UI is not authorization.

### 3.1 JWTs Are Not Automatically Safer Than Opaque Tokens

A JWT can carry claims and have its signature verified by the resource server without needing introspection on every request. An opaque token typically requires a lookup or introspection to determine its state. Both can be stolen and replayed if they are bearer tokens.

The browser client should not rely on the JWT structure to decide access permissions. The token format may change without changing the API contract. Treat the access token as an opaque string and let the server validate it.

### 3.2 Do Not Decode and Trust Claims Yourself

Reading a JWT payload by Base64URL decoding does not verify the signature, issuer, audience, or expiration. Claims are only trustworthy after the component responsible for verifying the token has checked them. The client may read certain claims to support the UI if the contract permits, but must not use that as a security boundary.

## 4. The Browser Is a Public Client

An SPA running in the browser cannot keep a long-lived client secret. The JavaScript bundle, network requests, and runtime can all be inspected by the user or an attacker. Putting `client_secret` in a frontend build environment variable does not make it a secret; the value still ends up bundled and downloaded to the browser.

In OAuth 2.0, an SPA is typically registered as a **public client** and uses the Authorization Code Flow with Proof Key for Code Exchange (PKCE). PKCE binds the authorization code to a client-generated verifier, reducing the risk of the code being intercepted on redirect and exchanged for a token by another client.

Do not use the Implicit Flow for new applications. This flow delivers the access token directly via the front-channel and carries higher leakage/replay risks; Authorization Code + PKCE is the modern choice for public browser clients.

### 4.1 No Client Secret in an SPA

Example of an incorrect configuration:

```javascript
// Wrong: this value is bundled into the frontend bundle.
const oauthConfig = {
  clientId: "browser-app",
  clientSecret: "not-a-secret-in-a-browser"
};
```

The Client ID is typically public information. The client secret must reside on a confidential client running on a backend, where secrets can be protected. If the SPA needs a backend to handle tokens, consider a BFF.

### 4.2 Redirect URIs Must Be Registered Exactly

The authorization server must match the redirect URI according to registration rules and not accept arbitrary wildcards. A hijacked redirect URI or one allowing an open redirect can cause the authorization code/token to be sent elsewhere.

Use HTTPS for production redirect URIs, validate callback routes, and avoid putting tokens in the URL query. For local development, use a dedicated redirect URI configured for the development environment.

## 5. Two Common Architectures: SPA and BFF

There are two common models.

### 5.1 SPA Holding the Access Token

In this model, the browser SPA performs OAuth Authorization Code + PKCE, receives the access token, and calls the API directly:

```mermaid
sequenceDiagram
    participant U as User
    participant SPA as Browser SPA
    participant AS as Authorization Server
    participant API as Resource API
    U->>SPA: Clicks login
    SPA->>AS: Authorization request + code_challenge
    AS-->>SPA: Redirect with authorization code
    SPA->>AS: Code + code_verifier
    AS-->>SPA: Access token
    SPA->>API: Authorization: Bearer token
    API-->>SPA: API response
```

The advantage is a simpler architecture where the browser calls the API directly and does not need a backend proxy for every request. The disadvantage is that the token exists in the JavaScript environment, so XSS can steal the token or use the application's permissions.

If choosing the SPA token model, prioritize keeping the access token in memory, using short-lived tokens, narrow scope/audience, strict CSP, and dependency hygiene. Avoid storing long-lived refresh tokens in JavaScript if a suitable backend option exists.

### 5.2 Backend for Frontend (BFF)

In a BFF, the browser only holds an application session cookie. The backend handles OAuth, stores access/refresh tokens server-side, and calls the resource API on behalf of the browser:

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant F as BFF
    participant AS as Authorization Server
    participant API as Resource API
    B->>F: Opens login
    F->>AS: Authorization Code + PKCE
    AS-->>F: Redirect with code
    F->>AS: Exchanges code for tokens
    AS-->>F: Access/refresh token
    F-->>B: HttpOnly session cookie
    B->>F: Request with session cookie
    F->>API: Authorization: Bearer access token
    API-->>F: API response
    F-->>B: Response for UI
```

A BFF reduces the presence of access tokens in JavaScript and helps the backend manage refresh tokens, audience, scope, and logout. In return, the backend must operate sessions, protect against CSRF, secure session cookies, and control API proxies.

A BFF does not make XSS disappear. XSS can still call BFF endpoints using the current session and perform actions within the user's permissions. However, stealing credentials for remote reuse is harder when the session cookie has `HttpOnly` and access/refresh tokens exist only on the backend.

### 5.3 Choosing an Architecture Based on Threat Model

| Criterion | SPA Holding Token | BFF |
| --- | --- | --- |
| Access token in JavaScript | Yes | Not needed |
| Refresh token in browser | Possible, but high risk | No |
| Credential held by browser | Access token | Session cookie |
| CSRF | Lower with manually attached Bearer header; cookie-based endpoints still need review | Must design CSRF protection for cookie-authenticated requests |
| XSS | Can read token if stored in storage; can use token in memory | Cannot read HttpOnly cookie/backend token, but can still act via BFF |
| Backend | May not need a dedicated BFF | Requires a BFF and session store |
| Refresh management | Complex in the browser | Centrally managed by the backend |

No architecture is automatically secure if the implementation is weak. For applications handling sensitive data or needing long-lived refresh tokens, a BFF generally helps reduce credential exposure in the browser.

## 6. OAuth Authorization Code Flow with PKCE

A public SPA client should use the Authorization Code Flow with PKCE. On each authorization, the client generates a random `code_verifier` and computes a `code_challenge` from the verifier using SHA-256.

Key parameters:

| Parameter | Role |
| --- | --- |
| `response_type=code` | Requests an authorization code. |
| `client_id` | Identifies the public client. |
| `redirect_uri` | Registered callback URI. |
| `scope` | Permission scope being requested. |
| `state` | Binds the request/callback and prevents login CSRF. |
| `code_challenge` | Challenge value sent in the authorization request. |
| `code_challenge_method=S256` | Specifies that the challenge uses SHA-256. |
| `nonce` | Used in OpenID Connect to bind the ID token to the authentication request. |

### 6.1 Generating Code Verifier and Challenge

Illustrative example in the browser:

```javascript
function base64UrlEncode(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary)
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/g, "");
}

function randomVerifier() {
  const bytes = crypto.getRandomValues(new Uint8Array(32));
  return base64UrlEncode(bytes);
}

async function createCodeChallenge(verifier) {
  const data = new TextEncoder().encode(verifier);
  const digest = await crypto.subtle.digest("SHA-256", data);
  return base64UrlEncode(new Uint8Array(digest));
}

const verifier = randomVerifier();
const challenge = await createCodeChallenge(verifier);
```

This example illustrates the verifier/challenge relationship; production applications should use a vetted OAuth/OIDC client library to handle redirects, state, token responses, issuer validation, and protocol errors. Do not write the entire OAuth protocol from scratch when a suitable library is available.

### 6.2 Protecting State and Callback

`state` must be randomly generated, bound to the current login transaction, and verified upon callback. Do not accept a callback simply because the `code` query parameter is present. Check state, issuer/authorization server, redirect context, and process the transaction once.

With OpenID Connect, validate `nonce` in the ID token according to the OIDC library. `state` and `nonce` serve different purposes; they are not interchangeable.

### 6.3 PKCE Does Not Encrypt the Access Token

PKCE protects the authorization code during the authorization flow. It does not turn the access token into a proof-of-possession token and does not prevent an attacker from using a stolen bearer access token. Once the token is issued, it must still be protected in the browser and when calling APIs.

## 7. Receiving the Access Token and Calling APIs

After the token endpoint returns the access token, the client must only send the token to the intended resource server. With a Bearer token:

```javascript
async function getOrders(accessToken) {
  const response = await fetch("https://api.example.com/orders", {
    method: "GET",
    headers: {
      Authorization: "Bearer " + accessToken,
      Accept: "application/json"
    }
  });

  if (response.status === 401) {
    throw new Error("Authentication is missing or invalid");
  }

  if (response.status === 403) {
    throw new Error("The account is not authorized for this action");
  }

  if (!response.ok) {
    throw new Error("API request failed: " + response.status);
  }

  return response.json();
}
```

Do not attach the token to every request using a global interceptor without checking the URL. A configuration bug could send the token to an analytics host, image server, or untrusted API.

### 7.1 Send Tokens Only to the Correct Origin/Resource

If using an HTTP client wrapper, verify the origin before attaching Authorization:

```javascript
const API_ORIGIN = "https://api.example.com";

async function apiFetch(path, accessToken, options = {}) {
  const url = new URL(path, API_ORIGIN);

  if (url.origin !== API_ORIGIN) {
    throw new Error("Refusing to send token to an unexpected origin");
  }

  const headers = new Headers(options.headers);
  headers.set("Authorization", "Bearer " + accessToken);

  return fetch(url, { ...options, headers });
}
```

In real applications, validate the URL after normalization and check redirect behavior as required. Never allow untrusted data to determine the API origin to which the token will be sent.

### 7.2 Do Not Put Tokens in URLs

Avoid passing access tokens via:

- Query string: URLs can appear in browser history, server/proxy logs, and analytics.
- Fragment: can be read by same-page scripts and easily leaked via redirect handling bugs.
- Path segment: may be logged or stored in telemetry.
- HTML attributes, DOM text, or `data-*` attributes.

Place the token in the Authorization header or keep the token on the backend using a BFF. Do not send tokens in query parameters even when the endpoint uses HTTPS.

## 8. Choosing Where to Store Access Tokens

For an SPA that calls APIs directly, the access token needs to reside somewhere so the client can attach it to requests. Each option has trade-offs regarding readability by JavaScript, lifetime, sharing scope, and behavior across reloads.

| Storage Location | Readable by Same-Origin JavaScript? | Persists Across Reload? | Main Risks |
| --- | --- | --- | --- |
| Application memory | Yes | No, typically lost when page context is destroyed | XSS can read or use the token in the current runtime. |
| `sessionStorage` | Yes | Yes within the same tab/session per browser behavior | Readable by XSS; data can persist on reload and is isolated per tab/origin. |
| `localStorage` | Yes | Yes, until deleted | Readable by XSS; token persists long-term and can be stolen in a later compromise. |
| IndexedDB | Yes via JavaScript API | Yes | Same-origin XSS can read data or call APIs using the credential. |
| `HttpOnly` cookie | Not directly readable by JavaScript | Yes per cookie lifetime | Browser sends cookie automatically; requires CSRF protection and domain/path protection. |
| Backend session (BFF) | Browser only holds session cookie | Yes per session policy | Reduces token exposure; BFF must prevent CSRF and XSS can still act via the session. |

### 8.1 Memory Is a Suitable Option for SPAs Needing Browser-Side Tokens

Keeping the access token in memory reduces its lifetime after the page context is destroyed. The token is not automatically written to browser storage and does not appear in browser history.

However, memory does not defend against XSS running in the same page. A malicious script can read variables if it has an access path, hook functions, or call APIs through the application. Thus, memory only reduces the chance of retrieving the token after the page is closed/reloaded; it does not protect an active session from XSS.

### 8.2 localStorage and IndexedDB Carry Persistence Risks

`localStorage` and `IndexedDB` are convenient for restoring state after a reload, but any JavaScript running in the same origin can access data with the page's permissions. XSS can read the token and exfiltrate it.

Encrypting the token before storing it does not fully solve the problem if the decryption key is also kept in JavaScript or usable by the same origin. An attacker can invoke the decryption logic directly or use the application as an oracle to use the credential.

### 8.3 sessionStorage Is Not Secret Storage

`sessionStorage` is scoped to the tab/session and is typically cleared when the tab closes. It reduces persistence compared to localStorage in some flows, but can still be read by same-origin JavaScript. Do not treat sessionStorage as an XSS defense.

### 8.4 HttpOnly Cookies Reduce Theft Risk but Create a CSRF Surface

A cookie with `HttpOnly` does not appear in `document.cookie`, but the browser still sends it according to cookie rules. If the cookie is used as a bearer credential for an API, another website can attempt to trigger requests that cause the browser to send the cookie automatically.

Therefore, cookie authentication requires `Secure`, `HttpOnly`, an appropriate `SameSite`, narrow Domain/Path scope, and CSRF tokens or appropriate Origin/Fetch Metadata checks. Cookies cannot be used as secure token storage while ignoring CSRF.

### 8.5 There Is No Universal Secure Storage API for Access Tokens

Browsers do not provide a general secret store that application JavaScript can read to call APIs while completely preventing XSS from using it. Web Crypto can create non-extractable keys, but XSS can still invoke sign/decrypt operations using that key if same-origin code has permission to use it.

For a bearer access token, if the token must be sent verbatim in an Authorization header, any storage location requires considering runtime readability and usage. A BFF architecture that avoids placing access tokens in the browser is generally a more effective way to reduce exposure.

## 9. Example of Keeping an Access Token in Memory

A simple module can hold the token in a closure:

```javascript
function createTokenStore() {
  let accessToken = null;

  return {
    set(token) {
      accessToken = token;
    },
    get() {
      return accessToken;
    },
    clear() {
      accessToken = null;
    }
  };
}

export const tokenStore = createTokenStore();
```

After the OAuth client receives the token, the application can call `tokenStore.set(accessToken)`. When calling an API, retrieve the token via `get()`; on logout or session expiration, call `clear()`.

This is a way to organize state, not a security boundary against XSS. If an attacker executes JavaScript in the same origin, they can call exported functions, hook requests, or perform actions on behalf of the user.

### 9.1 Avoid Attaching Tokens to the DOM or Global Objects

Do not put tokens into:

- `window.accessToken`.
- `document.body.dataset`.
- hidden inputs or meta tags.
- server-rendered HTML templates.
- debug/devtools state sent to telemetry.

Global variables make code convenient to access but widen the surface for accidental token leakage. Keeping the token in module scope and only exposing necessary functions helps reduce programming mistakes, though it does not stop same-origin XSS.

### 9.2 Do Not Log Tokens

Do not write tokens to `console.log`, exceptions, tracing, analytics, session replay, or bug reports. When debugging, only log status indicators like `tokenPresent`, expiry bucket, or request correlation ID; never log token values, refresh tokens, or authorization headers.

## 10. XSS Is a Major Threat to Tokens in the Browser

Cross-Site Scripting (XSS) occurs when an attacker causes untrusted JavaScript to run in the application's origin. At that point, the malicious script can operate with the page's permissions and access any data that legitimate JavaScript can access.

Depending on how the token is stored:

- `localStorage`/`sessionStorage`/IndexedDB: scripts can read the token and send it to an attacker endpoint.
- Memory: scripts can access variables via existing code paths, hook APIs, or make requests on behalf of the user.
- HttpOnly cookie: scripts cannot read the cookie directly, but can send same-origin requests and read responses the page is allowed to read.
- BFF: scripts cannot extract the backend access token via the HttpOnly cookie, but can still perform actions through BFF endpoints in the current session.

### 10.1 Why Does HttpOnly Not Block All Impacts of XSS?

HttpOnly prevents JavaScript from reading the cookie value via the cookie API. It does not prevent JavaScript from calling `fetch("/api/transfer", ...)`; the browser still attaches the matching cookie automatically. XSS can read responses, alter the UI, or perform sensitive operations within the session's permissions.

HttpOnly helps reduce the ability to take the credential out of the browser for remote replay. It does not make a page with XSS safe.

### 10.2 Mitigating XSS Risk

- Encode output according to the exact HTML/attribute/URL/JavaScript context.
- Avoid passing untrusted data into `innerHTML`, `document.write`, or dangerous DOM sinks.
- Use framework auto-escaping and vetted sanitizers when rich HTML is needed.
- Deploy CSP with nonces/hashes, avoiding `unsafe-inline` and `unsafe-eval` where possible.
- Use Trusted Types to control certain DOM injection sinks in supported browsers.
- Minimize dependencies, pin versions, and control third-party scripts.
- Protect templates, build pipelines, and publishing permissions.

Do not put tokens into the DOM and expect CSP to protect them. CSP reduces certain script execution paths, but does not replace safe output handling.

## 11. CSRF and Access Tokens in the Browser

Cross-Site Request Forgery (CSRF) exploits the browser's automatic sending of credentials, usually cookies, when a user visits a malicious website. The attacker tries to make the browser send requests to an application where the user is logged in.

If an SPA stores the access token in memory and only attaches it manually via `Authorization: Bearer`, an ordinary cross-site form cannot know and add that token. This reduces CSRF for APIs that only accept bearer headers. However, do not consider the entire application immune to CSRF:

- Session cookie or refresh cookie endpoints can still be vulnerable to CSRF.
- APIs accepting cookies alongside Bearer headers can reopen a CSRF surface.
- CORS misconfigurations can allow attackers to read responses or send complex requests.
- State-changing endpoints via GET or form POST still need proper design.

### 11.1 Cookie Authentication Requires CSRF Protection

With a BFF, the browser sends session cookies automatically. Use one or more defenses appropriate to the threat model:

- CSRF token bound to the session and validated on state-changing requests.
- `Origin` or `Referer` checks against an exact allowlist when appropriate.
- Fetch Metadata (`Sec-Fetch-Site`, `Sec-Fetch-Mode`, `Sec-Fetch-Dest`) as an additional defense layer.
- `SameSite=Lax` or `Strict` if login/navigation flows permit.
- Never use GET to perform state-changing operations.

SameSite is a mitigation layer, not a reason to skip CSRF design. Cross-site flows such as OAuth callbacks or special integrations may require dedicated cookie configurations and CSRF checks.

### 11.2 Do Not Confuse CORS with CSRF Protection

CORS primarily controls whether JavaScript in another origin is allowed to read the response. A simple request can still be sent to the server even though the browser blocks the attacker from reading the response. Therefore, configuring CORS alone is not enough to prevent CSRF.

## 12. CORS When an SPA Calls a Resource API

If the SPA and API are on different origins, the browser enforces CORS. When sending an `Authorization` header, the request typically requires a preflight because it is not a CORS-safelisted request header.

Example API allowing a frontend:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, PATCH, DELETE, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type
Vary: Origin
```

The server must handle OPTIONS preflight requests appropriately and allow only the necessary origins, methods, and headers.

### 12.1 Do Not Open Wildcards Arbitrarily

For APIs containing user data, use an exact origin allowlist instead of `Access-Control-Allow-Origin: *`. Wildcards do not allow credentialed CORS responses; if using cookie credentials, the server must return the specific origin and `Access-Control-Allow-Credentials: true`.

Never reflect arbitrary `Origin` values from the request into the response without checking an allowlist. CORS is a response-sharing policy, not authorization; the API must still validate tokens and check permissions.

### 12.2 The Authorization Header Does Not Make an API Automatically Secure

An attacker can obtain their own token and call the API from their own client. CORS does not prevent curl, server-to-server clients, or mobile apps from calling the API. The resource server must verify the token, audience, scope, ownership, and business authorization on every request.

## 13. Cookies in the BFF Architecture

In a BFF, the browser holds a backend-issued session identifier. The cookie should be a random opaque session ID; access tokens and refresh tokens are stored in the server-side session/token store.

Example response:

```http
Set-Cookie: __Host-session=RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

The __Host- prefix requires the cookie to have Secure, Path=/, and no Domain. This keeps the cookie host-only and reduces the risk of a subdomain setting a same-named cookie for the main host.

### 13.1 Cookie Attributes

| Attribute | Effect |
| --- | --- |
| Secure | Only sends the cookie over a secure HTTPS connection (localhost has separate development rules). |
| HttpOnly | Prevents JavaScript from reading the cookie via the cookie API. |
| SameSite=Lax | Reduces cookie sending in many cross-site requests, while still supporting certain top-level safe navigations. |
| SameSite=Strict | More strictly limits cross-site cookie sending; may affect navigation/login flows. |
| SameSite=None | Allows cookies in cross-site contexts; must be paired with Secure on modern browsers. |
| Path | Limits the path to which the browser sends the cookie; not a strong security boundary between apps on the same host. |
| Domain | Expands the cookie to domains/subdomains; avoid setting unless sharing is required. |

### 13.2 Do Not Store Access Tokens in Cookies Arbitrarily

If the browser automatically sends an access token via a cookie, cross-site requests can carry the token along. In that case, the API has a CSRF surface similar to cookie authentication. If designing a BFF, use the cookie as a session handle and let the backend hold the access token.

An HttpOnly cookie can still be replayed if obtained through another channel such as logs, backups, browser profile compromise, or server errors. Protect session IDs and backend tokens with access controls, TLS, rotation, and logging hygiene.

### 13.3 Session Fixation and Rotation

After login or privilege elevation, generate a new session ID and invalidate the old session to mitigate session fixation. Upon logout, expiration, or risk detection, the backend must invalidate the session server-side; merely clearing the cookie in the browser is insufficient if the session ID remains valid on the server.

## 14. Refreshing Access Tokens and Rotation

Access tokens usually have a short lifetime. When expired, the client can use a refresh token to obtain a new access token if the authorization server supports it and the client is permitted to use that mechanism.

Refresh tokens are high value because they can mint new access tokens. For browser SPAs, keeping long-lived refresh tokens in JavaScript increases the damage of XSS. Prefer keeping refresh tokens on a BFF if the application has a suitable backend.

### 14.1 Refresh Token Rotation

With refresh token rotation, each successful token exchange causes the authorization server to issue a new refresh token and invalidate the old token. If the old token is used again, the server can detect reuse and revoke the entire token family according to policy.

Flow:

```text
Browser/BFF has refresh token R1
             │
             ▼
Send R1 to authorization server
             │
             ▼
Server validates R1
             │
             ▼
Issue access token A2 + refresh token R2
             │
             ▼
Invalidate R1
             │
             ▼
Client stores new tokens per architecture
```

### 14.2 Avoiding Concurrent Refreshes

If multiple API requests receive 401 simultaneously and all trigger a refresh, one request might use the old refresh token after another request has already rotated successfully. With rotation, this can be interpreted as reuse and cause the session to be revoked.

Use single-flight refresh within each runtime: multiple requests wait on the same refresh promise instead of sending parallel refresh requests. Across multiple tabs, a proper coordination mechanism is needed, or let a BFF handle it centrally. Never broadcast refresh tokens over BroadcastChannel or postMessage.

### 14.3 Refresh Only on Actual Authentication Errors

Do not refresh indefinitely when the API returns 403 or business errors. 401 usually indicates missing/expired/invalid credentials; 403 usually indicates an authenticated identity that lacks permission. Follow the API contract and bound refresh attempts.

After a refresh fails, clear tokens from memory, transition the application to a login-required state, and avoid infinite request loops. For write requests, do not retry blindly if you do not know whether the server already executed the side effect; use an idempotency key or check state before retrying.

### 14.4 Do Not Put Refresh Tokens in URLs or Logs

Refresh tokens must not be placed in query strings, fragments, analytics, exceptions, or browser telemetry. The token endpoint should use HTTPS and token responses must not be cached.

## 15. Access Token Expiry and Timing

The client can receive expires_in or expiration time from the token response. Use information per the authorization server's contract; do not infer expiry from the token string if the format is not guaranteed.

Refreshing slightly before expiry can prevent requests from failing right when the token expires. The buffer should account for clock skew and latency, without refreshing too early or continuously.

### 15.1 Do Not Trust the Browser Clock as an Authority

The client machine's clock can be wrong or changed by the user. The browser uses time to decide when to refresh, but the resource server is the authority deciding whether the token is still valid.

If the client receives a JWT and reads the exp claim to schedule refreshes, use it only as a UX hint. Do not treat the client thinking a token is unexpired as proof the server will accept it.

### 15.2 Token Responses Should Not Be Cached

The authorization server should return appropriate cache headers, typically including:

```http
Cache-Control: no-store
Pragma: no-cache
```

Clients and proxies should not cache token responses. Avoid storing tokens in Service Worker caches, Cache Storage, or offline data caches.

## 16. Sender-Constrained Tokens and DPoP

A bearer token can be used by anyone who obtains it. Some systems support sender-constrained access tokens to bind the token to a client key.

**Demonstrating Proof of Possession (DPoP)** is an application-layer mechanism using a key pair so the client sends a signed proof with each request. The authorization server can issue a token bound to the public key; the resource server verifies the proof and the token's binding to that key.

A DPoP proof typically contains details such as the HTTP method, target URI, timestamp, unique identifier, and access token hash (ath) in requests to the resource server. The server checks the signature, key thumbprint, method/URI, time, nonce if applicable, and replay protection.

### 16.1 DPoP Is Not a Complete Anti-XSS Solution

The browser can store the private key in Web Crypto as non-extractable, but same-origin XSS can still invoke signing functions if the application exposes key operations or a worker as a signing oracle. DPoP makes a stolen token harder to use standalone; it does not prevent malicious scripts from acting within the active session.

DPoP is only effective when both the authorization server and resource server support and properly verify the protocol. Do not arbitrarily add custom proof headers and assume a bearer token has become sender-constrained.

### 16.2 Do Not Confuse DPoP with mTLS

mTLS typically relies on client certificates in the TLS stack and is better suited for client environments capable of managing certificates. Standard web browsers are not a convenient environment for SPAs to manage client certificates themselves. Choose a sender-constrained mechanism based on the capabilities of the platform and authorization server.

## 17. Logout, Revocation, and Clearing Tokens

Logout must be handled on both the browser and server sides:

1. Clear the access token in memory or storage used by the application.
2. Invalidate/revoke the refresh token per the authorization server's endpoint and policy if available.
3. With a BFF, invalidate the session server-side and send an expired cookie.
4. Clear sensitive state from application state and application-managed caches.
5. Navigate to a logged-out state and prevent in-flight requests from continuing to use old credentials.

Example of clearing a BFF cookie:

```http
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
```

The expired cookie must match the name, path, and domain scope of the original cookie. If the server-side session remains valid, an attacker with an exposed session ID can still use it; the backend must invalidate the record.

### 17.1 Clearing Tokens from the Browser Does Not Revoke Tokens Server-Side

If the access token is a self-contained JWT and the resource server only checks the signature and exp, clearing the token in the browser does not immediately invalidate it. A stolen token can still be used until expiry.

Ways to reduce the risk window:

- Short access token lifetimes.
- Refresh token rotation and reuse detection.
- Token introspection or revocation checks when the architecture requires rapid revocation.
- Denylists/session versions or per-user/device revocation mechanisms.
- Revoking refresh tokens to prevent issuing new access tokens.

Choose a mechanism based on scale and latency requirements. Do not claim logout has revoked all access tokens if the system lacks such a mechanism.

### 17.2 Logout Across Multiple Tabs

The application can signal logout status across tabs using BroadcastChannel or storage events. Only broadcast events like LOGOUT; do not send access tokens or refresh tokens over this channel.

Each tab must clear tokens in memory and stop subsequent requests. With a BFF, backend session invalidation is the source of truth; remaining open tabs must handle 401 responses after logout.

## 18. The Resource Server Must Verify Tokens

The browser is not the authority deciding whether an access token is valid. The resource server must verify the token on every request according to the token type and profile issued by the authorization server.

For JWT access tokens, checks typically include:

- Signature verified using a trusted key from the issuer/JWKS.
- Signing algorithm is in the configured allowlist; do not accept arbitrary algorithms declared by the token itself.
- iss matches the configured issuer.
- aud contains the receiving resource server.
- exp has not expired and nbf is active if present.
- Token type/profile matches the access token accepted by the API.
- Scope/role/permissions are sufficient for the endpoint.
- Subject/tenant/resource ownership satisfies business authorization.

For opaque tokens, the resource server can use introspection or a state lookup mechanism supported by the authorization server. Do not assume opaque tokens never expire or are always immediately revocable.

### 18.1 Audience and Scope Are Two Different Conditions

Audience identifies which resource server the token was issued for. Scope describes the permissions or types of actions granted within that resource.

For example, a token with scope orders:read but an audience of the user profile API must still be rejected by the orders API. Conversely, a token with the right audience but lacking the required scope must also not be permitted to perform the action.

### 18.2 Per-Resource Authorization

The orders:read scope does not automatically allow a user to read every order. The API still needs to check whether the user is permitted to view the specific order ID or belongs to that tenant. Do not rely on the browser only displaying valid IDs.

### 18.3 Do Not Accept Tokens from Other Resources

Do not use an access token with an audience for API A to call API B just because both belong to the same system. Each resource server must verify audience and issuer according to its own configuration. If multiple APIs need to be called, use the authorization server to request tokens appropriate for each resource/audience.

## 19. Is a Web Worker a Token Vault?

Some SPAs place tokens in a Dedicated Worker to reduce the token's presence in the main thread. The worker can hold the token in memory and only expose certain API operations via messages.

This can reduce accidental token exposure via global state or UI libraries, but it does not create an absolute security boundary. If XSS runs on the page and can send messages to the worker, the malicious script can instruct the worker to make requests or sign proofs on its behalf.

If using a worker:

- Only expose necessary operations; do not return raw tokens to the main thread.
- Validate message types, schemas, and origin/context per the worker model.
- Do not accept arbitrary URLs and attach tokens to requests.
- Restrict allowed API origins, methods, and paths.
- Do not treat a worker as a replacement for CSP, output encoding, or a BFF.

A worker helps organize access and reduce accidental exposure. It does not prevent XSS with control over the application from calling exposed worker functions.

## 20. Reducing Token Leakage via Caches, Logs, and Third-Party Code

Tokens can be leaked outside the primary storage path:

| Channel | Risk | Mitigation |
| --- | --- | --- |
| Browser console | Developers log tokens while debugging. | Do not log tokens or Authorization headers. |
| Server/proxy logs | Middleware logs request headers or URLs. | Redact Authorization, cookies, and token responses. |
| Analytics/session replay | Records DOM, forms, or network payloads. | Mask sensitive data and exclude auth routes/requests. |
| Error reporting | Exceptions contain URLs/headers/bodies with tokens. | Sanitize events before sending. |
| Service Worker/Cache Storage | Token responses or sensitive API responses are cached. | Do not cache token responses; design API caching intentionally. |
| Browser history/referrer | Token placed in URL. | Never put tokens in queries, fragments, or paths. |
| Third-party scripts | Third-party scripts running in the same origin can access JS tokens. | Minimize third-party scripts, pin SRI, CSP, and sandbox where appropriate. |
| Source maps/debug bundles | Secrets bundled or debug state exposed. | Do not put secrets in the frontend; control source maps and build artifacts. |

### 20.1 Token Responses and Sensitive API Responses

The token endpoint should return Cache-Control: no-store and Pragma: no-cache. API responses containing sensitive data need an appropriate cache policy; do not allow shared proxy caching by default.

Service Workers should not store access tokens, refresh tokens, or token endpoint responses in Cache Storage. If caching API responses for offline use, define which user owns the data, when to clear it on logout, and how to prevent another user on the same device from reading old data.

### 20.2 Referrer Policy Cannot Save a Token in a URL

Referrer-Policy can reduce URL details sent in the Referer header, but cannot remove the URL from history, server logs, analytics, or browser extensions. The right approach is not putting access tokens in URLs in the first place.

## 21. CSP and Protecting the SPA Runtime

Content Security Policy (CSP) helps restrict script sources allowed to execute by the browser. A nonce-based CSP might look like:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

Nonces must be randomly generated per response and attached consistently to allowed scripts. Do not reuse a static nonce in source code or build configurations.

### 21.1 CSP Is Not Token Storage

CSP does not encrypt JavaScript variables, does not prevent legitimate scripts from reading memory, and does not replace API access control. It reduces vectors for injecting untrusted scripts into the page. When XSS still executes in the origin, tokens in JavaScript can be read or used.

### 21.2 Trusted Types and DOM Sinks

Trusted Types can require certain DOM sinks like innerHTML to only accept values created through a controlled policy in supported browsers. It helps reduce DOM XSS, though it is not a direct token protection mechanism.

Combine CSP, Trusted Types, output encoding, appropriate sanitizers, and dependency reviews. Do not enable unsafe-eval just to make a legacy library run if the library can be replaced or reconfigured.

## 22. API Error Handling and Token Lifecycle

The client should distinguish authentication failures, authorization failures, and transient errors:

| HTTP Status | Common Interpretation | Client Action |
| --- | --- | --- |
| 401 | Missing, wrong, expired, or unacceptable token. | Attempt refresh once if contract permits; if it fails, require re-login. |
| 403 | Valid token but insufficient permissions or denied by policy. | Display access denied; do not repeatedly refresh looking for permissions. |
| 429 | Rate limited. | Respect Retry-After, back off, and limit retries. |
| 5xx/network error | Temporary server or connection error. | Bounded retries based on idempotency and request type. |

### 22.1 Refresh Only Once per Request

Upon receiving a 401, the client can refresh and retry the request once per the API contract. If the request still returns 401, end the session and prompt for login. Do not build an infinitely retrying interceptor, as it can cause loops, high load, and corrupt refresh rotation state.

### 22.2 Do Not Blindly Retry Side Effects

A POST request may have already been processed by the server before the response was lost. If the client refreshes and resends the POST, the operation might be executed twice. For operations requiring idempotency, use an idempotency key or an operation status check API.

### 22.3 Do Not Expose Tokens in Error Messages

Error UIs and telemetry should only contain error codes, request IDs, and non-sensitive details. Never display access tokens, refresh tokens, raw Authorization headers, or token responses to the user.

## 23. Testing Access Tokens in the Browser

Test in development/staging environments using test accounts and tokens. Do not paste production tokens into documentation, tickets, or chat.

### 23.1 Inspecting Network Requests

1. Open DevTools → Network.
2. Call an API requiring authentication.
3. Select the request and verify the Authorization header is sent to the right API origin.
4. Check that the token does not appear in the query string, path, or fragment.
5. Check redirects and subsequent requests to ensure tokens are not sent to other hosts.
6. Verify token responses are not cached.

### 23.2 Inspecting Storage

In DevTools → Application/Storage:

- SPA memory model: token does not appear in localStorage, sessionStorage, or IndexedDB if the architecture does not require it.
- BFF model: browser only holds the necessary session cookie; the cookie has Secure, HttpOnly, SameSite, and appropriate scope.
- No tokens in Cache Storage, Service Worker cache, URLs, or DOM.
- Logout clears client state and invalidates the session server-side.

### 23.3 Safely Testing XSS Impact

In a local lab, create a test page without real credentials and observe whether a same-origin script can read localStorage. Compare this with an HttpOnly cookie: JavaScript cannot read the cookie, yet can still call same-origin endpoints within the session.

Do not test token-exfiltration payloads or run tests on production websites. The goal is to verify the threat model and defenses in a test environment.

### 23.4 Testing CSRF for a BFF

Create another lab origin and attempt to send requests to state-changing endpoints:

- Requests missing a CSRF token must be rejected.
- Origins outside the allowlist must be rejected when the server enforces Origin validation.
- Inappropriate Fetch Metadata can be used as an additional signal.
- Legitimate requests from the application continue to work.

Do not conclude CSRF is blocked simply because the browser reports a CORS error; verify whether the server received and processed the request.

### 23.5 Testing Refresh and Logout

- Expired token: client refreshes per policy and retries the request only once.
- Refresh token rotation: parallel requests do not cause false reuse.
- Revoked refresh token: client terminates the session.
- Logout: BFF session is invalidated server-side or refresh token is revoked if supported.
- Multiple tabs: tabs receive logout state without exchanging tokens.

## 24. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting a client secret in an SPA | Secret can be extracted from the bundle. | Register as a public client; move the secret to the backend. |
| Storing long-lived tokens in localStorage | XSS can read and replay the token. | Prefer memory or BFF; reduce lifetime and scope. |
| Assuming HttpOnly blocks XSS | XSS can still call APIs in the session. | Prevent XSS with CSP, output encoding, Trusted Types, and dependency control. |
| Using cookies without CSRF protection | Browser automatically sends credentials in cross-site requests. | CSRF tokens, SameSite, Origin, and Fetch Metadata. |
| Using CORS as authorization | Non-browser clients still call the API; simple requests can still be sent. | Validate tokens and authorize on the resource server. |
| Sending tokens to all URLs via interceptor | Tokens can leak to untrusted hosts. | Allowlist API origins and restrict redirects. |
| Putting tokens in URLs | Exposed via history, logs, analytics, and referrers. | Use Authorization headers or BFF sessions. |
| Using an ID token to call APIs | Wrong token audience/purpose. | Use an access token intended for the resource server. |
| Trusting unverified JWT claims | Attackers can tamper with payloads or forge tokens. | Resource server verifies signature, issuer, audience, and expiry. |
| Infinite refresh on 401/403 | Loops and risk of refresh token reuse. | Single-flight, bounded retries, distinguish 401/403. |
| Only clearing tokens in the browser on logout | Stolen tokens can still be used. | Revoke refresh/session and use appropriate access token lifetimes. |
| Broadcasting tokens across tabs | Opens another channel for credential exposure. | Only broadcast logout/refresh-complete status, never broadcast tokens. |
| Caching token responses | Tokens may reside in caches/proxies/storage. | Cache-Control: no-store, do not store in Service Worker cache. |
| Thinking DPoP eliminates XSS | XSS can still invoke signing operations within the session. | Use DPoP as an anti-replay layer for stolen tokens while preventing XSS. |

## 25. Browser Access Token Review Checklist

- [ ] SPA is registered as a public client; no client secret in the frontend.
- [ ] OAuth uses Authorization Code Flow with PKCE S256.
- [ ] Redirect URIs are registered exactly and have no open redirects.
- [ ] state is verified; OIDC nonce is verified when using ID tokens.
- [ ] Access tokens are sent only to the intended resource server/origin.
- [ ] Tokens do not appear in URLs, DOM, logs, analytics, or telemetry.
- [ ] Token responses have Cache-Control: no-store and are not cached by Service Workers.
- [ ] SPA keeps access tokens in memory if tokens must stay browser-side; avoid long-lived refresh tokens in JS.
- [ ] BFF has been evaluated for apps with sensitive data or long-lived refresh tokens.
- [ ] BFF session cookies have Secure, HttpOnly, SameSite, and appropriate host-only scope.
- [ ] Cookie-authenticated endpoints have CSRF protection.
- [ ] CORS allowlist is exact; CORS is not used as authorization.
- [ ] CSP and Trusted Types are applied per compatibility.
- [ ] Resource server verifies signature/issuer/audience/expiry/scope and ownership.
- [ ] Refresh token rotation has reuse detection and single-flight handling.
- [ ] 401/403 are handled differently; retries are bounded.
- [ ] Logout clears client state and invalidates/revokes sessions or refresh tokens when supported.
- [ ] Access token lifetime and revocation strategy match the risk.
- [ ] Tokens or cookies are not logged; telemetry redacts credentials.
- [ ] XSS, CSRF, refresh, logout, and multi-tab flows have been tested in staging.

## 26. Self-Check Questions

1. How do access tokens, ID tokens, and refresh tokens differ in purpose?
2. Why is an SPA a public client and unable to keep a client secret?
3. How does PKCE protect the authorization code, and what does it not protect?
4. Why must bearer tokens be kept secret?
5. How does memory differ from localStorage and sessionStorage in persistence and XSS exposure?
6. Why does encrypting a token before storing it in localStorage not completely solve XSS?
7. How does a BFF reduce access token exposure and what additional protections does it require?
8. Why does HttpOnly not prevent XSS from making requests on behalf of the user?
9. Why do cookie-based APIs need CSRF protection?
10. How does CORS differ from authorization and CSRF protection?
11. How does audience differ from scope?
12. Why does refresh token rotation require handling concurrent requests?
13. What types of risk does DPoP reduce and why does it not eliminate XSS?
14. How does browser-side logout differ from server-side revocation?
15. Why do token responses and sensitive API responses require appropriate cache policies?

## 27. Summary

An access token is a credential granting permissions to a resource server. With bearer tokens, anyone possessing the token can use it within the granted scope; therefore, the browser must limit lifetime, audience, scope, and every channel that could leak the token. An SPA is a public client and should use the Authorization Code Flow with PKCE S256, without embedding client secrets in the frontend.

If an SPA manages tokens directly, memory typically reduces persistence compared to Web Storage but does not stop XSS running on the page. localStorage, sessionStorage, and IndexedDB are all readable by same-origin JavaScript. A BFF keeps access/refresh tokens on the backend and gives only an HttpOnly session cookie to the browser, reducing token exposure while requiring CSRF protection and proper session lifecycles. HttpOnly does not stop XSS from calling APIs in the session.

Send access tokens in the Authorization header to the right resource origin; never place tokens in URLs, DOM, logs, or caches. CORS only controls response sharing, whereas the resource server must verify tokens, audience, expiry, scope, and per-resource permissions. Refresh rotation, single-flight handling, logout/revocation, and CSP provide additional layers. No single storage choice eliminates all risks; the architecture must fit the application's data, backend, and threat model.
