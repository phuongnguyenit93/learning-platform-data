# Bearer token: securing requests from the browser

A bearer token is a credential that anyone possessing it can present to access resources according to granted permissions. In web applications, clients typically send an access token in the HTTP `Authorization` header with the `Bearer` scheme. The server verifies the token, expiration, audience, scope, and resource permissions before processing the request.

The most important point of the bearer model is that **whoever obtains the token can use it within the scope of its permissions**. A token leaked through XSS, logs, URLs, extensions, DevTools, or storage can be used to impersonate the user until it expires or is revoked. Therefore, bearer token design must cover token issuance, storage, transmission, refresh, permission scoping, revocation, and incident handling.

This lesson belongs to the **Authentication browser** chapter, on the topic **Bearer token**, within the scope of **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**: analyzing security boundaries between browser, origin, cookies, and web applications to understand Same-Origin Policy, CORS, and isolation mechanisms; practicing defenses against XSS, CSRF, clickjacking with CSP, Trusted Types, security headers, and verifying actual behavior.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain bearer tokens and why possessing a token means being able to present it for access.
2. Distinguish access tokens, refresh tokens, ID tokens, and session cookies.
3. Describe the OAuth Authorization Code flow with PKCE for browser-based public clients.
4. Distinguish opaque tokens from JWTs and understand the limits of decoding JWTs on the client.
5. Send access tokens via the `Authorization` header using the Fetch API.
6. Evaluate risks when storing tokens in `localStorage`, `sessionStorage`, IndexedDB, memory, or cookies.
7. Explain the impact of XSS, CSRF, CORS, and redirects on bearer credentials.
8. Design short-lived access tokens, refresh token rotation, revocation, and logout.
9. Compare an SPA calling APIs directly with the Backend for Frontend (BFF) model.
10. Inspect token flows using DevTools without exposing real credentials.

## 2. What is a bearer token?

A bearer token is a type of access credential. The client sends the token to a resource server to prove the request has an issued credential. The server verifies the token and decides whether to allow the action.

Common header:

```http
GET /api/profile HTTP/1.1
Host: api.example.test
Authorization: Bearer demo-access-token
```

The name Bearer indicates that the presenter of the token is treated as authorized to use the token per server policy. The server cannot tell whether the sender is the original user solely from the fact that they hold the token string.

### A bearer token is not necessarily a JWT

Bearer describes how the credential is presented, not the token format. A token can be:

- **Opaque token:** a random string without directly readable claims; the resource server looks up or introspects the token.
- **JWT access token:** a token with structured signed claims; the resource server verifies the signature and claims per profile/policy.

Do not assume a token is a JWT simply because it has three dot-separated parts. Likewise, do not treat opaque tokens as less secure; both have trade-offs regarding validation, revocation, caching, and operations.

### Bearer token differs from API key

An API key typically identifies an application, project, or integrating client. An access token typically represents permissions granted in a specific session/delegation and may be bound to a subject, audience, scope, and lifetime. Naming does not dictate semantics; inspect the issuing system's contract.

### Bearer token differs from session cookie

| Characteristic | Bearer token | Session cookie |
| --- | --- | --- |
| Sending mechanism | The application typically adds the `Authorization` header itself. | The browser automatically sends cookies matching URL and cookie policies. |
| JavaScript readability | If stored in JS-accessible storage/memory, same-origin scripts can access it. | `HttpOnly` cookies cannot be read via `document.cookie`. |
| CSRF | Application-attached headers are not automatically added by browsers to cross-site requests. | Cookies are ambient credentials and therefore require CSRF controls. |
| XSS | XSS can steal the token or use application code to call APIs. | `HttpOnly` restricts reading the cookie, but XSS can still execute requests within the session. |
| Scope | By issuer/audience/scope and API policy. | By Domain/host, Path, Secure, SameSite, and server session. |

No single option is automatically safe across all architectures. The decision depends on whether an SPA calls APIs directly or the browser operates via a BFF, offline requirements, identity systems, and server control capabilities.

## 3. Distinguishing access token, refresh token, and ID token

These tokens frequently appear in OAuth 2.0 and OpenID Connect (OIDC), but serve different purposes.

| Type | Purpose | Where used |
| --- | --- | --- |
| Access token | Grants access to a resource server per authorized permissions. | Sent to APIs/resource servers. |
| Refresh token | Requests new access tokens without requiring the user to log in again immediately. | Sent to authorization server/token endpoint. |
| ID token | Carries user authentication details for the OIDC client. | Used by OIDC client to confirm the login event and identity claims per OIDC. |

Do not send an ID token to an API as if it were an access token, unless the API has a specific contract specifying that. A resource server needs to receive the type of access credential intended for its own audience.

### Access token

An access token typically has:

- A relatively short lifetime.
- An audience identifying the resource server or resource group.
- Scopes/permissions limiting actions.
- Subject or client context per the token-issuing system.
- Issuer and verification metadata if using JWT.

The client should not infer permissions from token contents and make decisions on behalf of the server. The server must always verify the token and authorization at the resource.

### Refresh token

A refresh token is high-value because it can mint new access tokens. If stolen, an attacker can maintain access longer than a single access token's lifetime.

Refresh tokens need stricter protection:

- Send only to the defined authorization server/token endpoint.
- Do not place in URLs, logs, analytics, or unnecessary message payloads.
- Use rotation and reuse detection if supported by the authorization server.
- Provide revocation mechanisms per session, device, or grant.
- Set appropriate lifetimes and inactivity/absolute lifetime policies.

Do not use a refresh token as an access token to a resource API.

### ID token

An ID token in OIDC is an assertion about the authentication event and subject meant for the client. The client needs to verify it per the OIDC flow, including issuer, audience, signature, and claims such as `nonce` when used. An SPA should not treat decoding the payload as verification.

### Do not cache token responses

The token endpoint should return responses containing tokens with cache-prevention directives, per OAuth token response requirements:

`http
HTTP/1.1 200 OK
Cache-Control: no-store
Pragma: no-cache
Content-Type: application/json
`

The client should also avoid writing token responses into HTTP cache, Cache Storage, service worker cache, or telemetry. Keep credentials only in a token management component with a clear lifecycle.

## 4. The browser is a public client

A JavaScript application running in a browser cannot keep a client secret the way a server application can. Users can view bundles, source maps, requests, runtime state, and downloaded configuration. Therefore, an SPA is a public client.

Do not embed a client secret in:

- JavaScript bundles.
- Environment variables built into the frontend.
- HTML or meta tags.
- `localStorage`/`sessionStorage`.
- Browser requests assuming the user cannot observe them.

A `client_id` value is usually not a secret. A client secret placed in an SPA does not become secret merely by being minified or obfuscated.

### Authorization Code Flow with PKCE

For browser-based public clients, use Authorization Code Flow with Proof Key for Code Exchange (PKCE), following current OAuth/OIDC provider guidance.

High-level flow:

```mermaid
sequenceDiagram
    participant U as User
    participant SPA as Browser SPA
    participant AS as Authorization Server
    participant API as Resource API
    U->>SPA: Initiate login
    SPA->>SPA: Generate PKCE verifier and challenge
    SPA->>AS: Authorization request + state + challenge
    AS->>U: Authenticate and consent if needed
    U->>AS: Complete authentication
    AS-->>SPA: Redirect to callback with authorization code
    SPA->>AS: Exchange code + verifier at token endpoint
    AS-->>SPA: Access token (and refresh token if issued)
    SPA->>API: Request with Bearer access token
    API-->>SPA: Resource response
```

PKCE binds the authorization code to a verifier created by the client at the start of the flow. If the code is intercepted in transit, another party cannot exchange it without the corresponding verifier.

PKCE does not encrypt the access token, does not protect tokens from XSS after issuance, and does not turn an SPA into a confidential client.

### State and nonce

- **state** links the authorization response to the login attempt initiated by the client, helping prevent request forgery and callback confusion.
- **nonce** in OIDC links the ID token to the authentication request, helping detect an ID token replayed in an unexpected context.
- **PKCE verifier/challenge** protects the authorization code from being exchanged by a party without the verifier.

Values must be generated with sufficient randomness, checked accurately at the callback, and bound to the login transaction. Do not reuse a static state or verifier across sessions.

### Redirect URI

The authorization server must validate the redirect URI against a registered list. Clients should not allow users to put an arbitrary URL into `returnUrl`/`redirect_uri` parameters.

Callbacks should:

- Use HTTPS in production.
- Have an exact registered route.
- Process code/state once and clear temporary data from the URL upon completion if the flow requires.
- Avoid logging authorization codes, tokens, or queries containing credentials.
- Avoid loading unnecessary third-party scripts on the callback page.

### Do not use implicit flow for new SPAs

Implicit flow returns the access token directly over the front channel and exposes the token via URL fragments/browser context. Modern OAuth guidelines prefer Authorization Code with PKCE for public clients. Do not pick implicit flow for a new application merely because it looks simpler.

## 5. Opaque and JWT access tokens

### Opaque token

An opaque token is typically a random string without self-describing claims. The resource server can:

1. Look up the token in a datastore/session store.
2. Call the authorization server's introspection endpoint.
3. Verify active status, expiry, subject, client, and scope per contract.

The advantage is centralized revocation and state updates without waiting for JWT expiration. On the flip side, validation may require network/store lookups and designing caching/introspection availability.

### JWT access token

A JWT typically has header, payload, and signature. The payload contains claims such as issuer, subject, audience, expiry, and scope/permissions depending on the profile.

JWT is a verifiable signature format, not an automatically secure token. A successfully decoded JWT only shows that the client can read JSON; it does not prove the token was signed by a trusted issuer, is unexpired, or is meant for the current API.

### What does the resource server need to verify?

Depending on the token profile and issuer contract, the resource server needs to verify:

- Signature using a trusted key and an allowlisted algorithm.
- Exact issuer.
- Audience containing the expected resource server.
- Expiration `exp` and time constraints such as `nbf` if present.
- Token type/profile matching the accepted credential type.
- Sufficient scope/permission for the endpoint/action.
- Additional required claims such as client, tenant, or authorization context.

Do not accept an algorithm chosen by the token outside the allowlist. Do not trust a claim merely because it appears in the payload.

### Server-side JWT verification example

Node.js example using the `jose` library:

```js
const { jwtVerify, createRemoteJWKSet } = require('jose');

const jwks = createRemoteJWKSet(
  new URL('https://issuer.example.test/.well-known/jwks.json')
);

async function verifyAccessToken(token) {
  const result = await jwtVerify(token, jwks, {
    issuer: 'https://issuer.example.test/',
    audience: 'https://api.example.test',
    algorithms: ['RS256']
  });

  const claims = result.payload;
  if (typeof claims.exp !== 'number') {
    throw new Error('Access token must contain exp.');
  }

  return claims;
}
```

This is an illustrative example. Algorithm, issuer, audience, key source, and profile must match the authorization server's actual configuration. If the issuer uses another algorithm, configure the allowlist accordingly; do not remove the allowlist to accept all algorithms.

After verifying the token, the API must still check scopes/permissions and access rights on the specific resource. A valid signature does not mean the user has permission for every endpoint.

### JWKS and key rotation

JWTs may use `kid` in the header to specify a key ID. The resource server fetches public keys from a trusted JWKS endpoint, caches them per policy, and handles key rotation:

- Fetch JWKS only from the configured issuer; never pull key URLs arbitrarily from the token.
- Handle unknown `kid` values via controlled JWKS refresh.
- Do not fetch JWKS on every request if safe caching is possible.
- Plan a transition window when the issuer rotates keys.
- Do not retain old keys indefinitely once revoked.

## 6. Sending Bearer tokens with Fetch

Applications typically attach the access token to the `Authorization` header themselves:

```js
async function getProfile(accessToken) {
  const response = await fetch('/api/profile', {
    method: 'GET',
    headers: {
      Authorization: 'Bearer ' + accessToken,
      Accept: 'application/json'
    },
    cache: 'no-store'
  });

  if (response.status === 401) {
    throw new Error('Authentication required.');
  }

  if (response.status === 403) {
    throw new Error('Insufficient permission.');
  }

  if (!response.ok) {
    throw new Error('Profile request failed.');
  }

  return response.json();
}
```

The token in this example is a hypothetical parameter supplied from an in-memory token manager. Do not hardcode tokens, print tokens to the console, or put them in URLs.

### Authorization header

Header format:

```http
Authorization: Bearer <access-token>
```

The header must be sent over HTTPS. TLS protects the token in transit to a valid server, but does not stop XSS, overly privileged extensions, misconfigured endpoints/logs, or a compromised destination server.

### Do not send tokens in URLs

Do not use:

```http
GET /api/profile?access_token=secret-value
```

Tokens in URLs can appear in browser history, reverse proxy/server logs, monitoring, analytics, copied links, and `Referer` depending on policy. Use the `Authorization` header per API contract.

Do not place tokens in:

- Query strings or paths.
- Fragments for link sharing.
- HTML data attributes.
- Error messages or telemetry.
- Console logs, screenshots, or bug reports.

### Do not automatically attach tokens to every host

The token manager should check the target URL before adding `Authorization`. Avoid a global wrapper that automatically attaches tokens to every request, including third-party URLs.

Allowlist example:

```js
function isTrustedApiUrl(input) {
  const url = new URL(input, window.location.href);
  return url.origin === 'https://api.example.test';
}

async function fetchWithAccessToken(input, accessToken, init = {}) {
  if (!isTrustedApiUrl(input)) {
    throw new Error('Refusing to send access token to this origin.');
  }

  const headers = new Headers(init.headers);
  headers.set('Authorization', 'Bearer ' + accessToken);

  return fetch(input, {
    ...init,
    headers,
    redirect: 'error'
  });
}
```

The example sets `redirect: 'error'` so the API request fails if the endpoint unexpectedly returns a redirect. If the API contract permits redirects, design and test them explicitly. Do not treat `redirect: 'error'` as a substitute for host validation or authorization.

## 7. Redirects and token exposure risks

When Fetch follows a redirect to another origin, the browser applies redirect rules for credential headers. The `Authorization` header is stripped when switching to another origin to avoid sending the original origin's credentials to the target host.

Do not rely on this behavior to permit arbitrary redirects:

- The initial request is still sent.
- Redirects can change method/body depending on status code.
- Cookies are re-evaluated against the target URL and cookie policy.
- Non-browser HTTP clients may behave differently.
- A same-origin redirect may still violate the API contract.

For bearer APIs, `redirect: 'error'` is usually best if the endpoint is expected to return data directly. The server should return `401`/`403` JSON instead of redirecting to an HTML login page. The frontend can actively navigate the user after receiving an authentication error.

## 8. CORS and Bearer tokens

CORS controls whether the browser lets JavaScript read cross-origin responses according to resource-sharing policy. CORS is not an authentication mechanism and does not replace API authorization.

When an SPA calls an API cross-origin and adds the `Authorization` header, the request typically requires a CORS preflight because `Authorization` is not a CORS-safelisted request header.

### Preflight example

The browser may send:

```http
OPTIONS /api/profile HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
```

The server must allow the origin, method, and header per policy:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Authorization, Content-Type
Vary: Origin
```

Actual responses must be configured for the application's exact endpoint and policy. Do not reflect every `Origin` without verifying an allowlist.

### CORS does not protect tokens from same-origin XSS

If XSS executes in the SPA's origin, malicious scripts can read tokens accessible to the SPA and send requests with the page's privileges. CORS does not prevent same-origin scripts from using those tokens. CORS mainly governs response-reading permissions across origins; it is not an XSS defense layer.

### CORS does not replace authorization

A non-browser client is not bound by CORS the way browser JavaScript is. The API must verify tokens and permissions on the server for every request, regardless of the `Origin` header value.

### Credentials and Authorization are two different concepts

Fetch credentials mode controls browser-managed credentials such as cookies, TLS client certificates, and HTTP authentication per Fetch rules. The `Authorization` header added manually by the application is a separate request header and can trigger preflight.

Example request using only a bearer header:

```js
await fetch('https://api.example.test/data', {
  mode: 'cors',
  credentials: 'omit',
  headers: {
    Authorization: 'Bearer ' + accessToken
  }
});
```

If an API requires cookies alongside a bearer header, intentionally design credentials mode, CORS allowlists, and cookie attributes. Do not use a wildcard origin with a credentialed CORS response.

## 9. Storing Bearer tokens in the browser

No storage turns a bearer token into an absolute secret against malicious code running in the same origin. Choosing a storage strategy must be based on threat model, token lifetime, frontend architecture, and feasibility of using a BFF.

### localStorage

Pros:

- Easy to use and persists across reloads/tabs.
- Suitable capacity for certain client data.

Risks:

- Same-origin JavaScript can read the token.
- XSS can steal the token and exfiltrate it.
- Tokens can remain after logout if cleanup is incomplete.
- Data is easily observed in DevTools or browser profiles.

Do not store refresh tokens or long-lived access tokens in `localStorage` if a better architecture is available. Namespacing or encrypting with a key stored in the same storage does not solve XSS risk.

### sessionStorage

`sessionStorage` is bound to a browsing context and typically lives per tab. It reduces persistence duration compared to `localStorage` in some cases, but same-origin scripts can still read it. XSS in the tab can steal the token.

Do not treat `sessionStorage` as a defense against XSS or device malware.

### JavaScript memory

Keeping access tokens in memory reduces token persistence across reloads and limits extracting tokens from storage after the browser closes. However:

- Active XSS can read variables if it has references or tampers with code.
- XSS can call APIs via the application without extracting the token.
- Reloading loses the token and requires an appropriate re-issuance flow.
- In-memory state does not handle server-side logout/revocation by itself.

Memory is generally a better option than Web Storage for short-lived access tokens in SPAs, though it is not a security boundary against malicious scripts.

### IndexedDB

IndexedDB is also accessible to same-origin scripts. Storing tokens in IndexedDB provides no special protection against XSS. Use IndexedDB for structured offline data when needed, but avoid using it as a secret vault for bearer credentials.

### HttpOnly cookie

`HttpOnly` cookies cannot be read by JavaScript via `document.cookie`. The server sets the cookie and the browser attaches it automatically per cookie policy. This reduces direct script theft of tokens/sessions, though cookies are ambient credentials and require CSRF protection.

Session cookies can use attributes:

```http
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` in supporting browsers. Host-only cookies help restrict host scope. Choose `SameSite` based on the application's login and cross-site navigation flows.

### Comparison of options

| Storage method | Resists direct reading by same-origin JS | Persists across reloads | Main risk |
| --- | --- | --- | --- |
| localStorage | No | Yes | XSS can read and exfiltrate the token. |
| sessionStorage | No | Usually within the same tab session | XSS in the tab can read it. |
| Memory | Not guaranteed | No | XSS can still read/use the token while the app runs. |
| IndexedDB | No | Yes | Same-origin XSS can access it. |
| HttpOnly cookie | Yes against `document.cookie` | Yes per expiry/session | CSRF; XSS can still perform requests in the session. |
| BFF server-side session | Browser holds only an `HttpOnly` session cookie | Yes per session | Requires CSRF controls and server session protection. |

## 10. SPA calling APIs directly vs. using a BFF

### SPA calling resource APIs directly

In this model:

1. The browser performs the OAuth/OIDC flow with the authorization server.
2. The SPA receives the access token via a public-client flow.
3. The SPA keeps the access token in memory or a designed mechanism.
4. The SPA adds the `Authorization` header to API requests.

The advantage is a direct architecture and APIs that can serve multiple clients. The drawback is that tokens reside in the browser's JavaScript environment and require strict control of XSS, dependencies, token lifecycle, and CORS.

### Backend for Frontend (BFF)

A BFF is a dedicated backend serving the frontend. The browser holds an `HttpOnly` session cookie; the BFF stores access/refresh tokens on the server side and calls resource APIs on behalf of the user.

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as BFF
    participant A as Authorization Server
    participant R as Resource API
    B->>F: Request with session cookie
    F->>F: Verify session and CSRF policy
    F->>R: Request with Bearer access token
    R-->>F: API response
    F-->>B: Controlled response
```

Advantages:

- The browser does not need direct access to access/refresh tokens.
- Tokens are held in a server-side session/token store.
- The BFF can centralize refresh, revocation, and scope policies.
- Reduces the risk of tokens being extracted directly from Web Storage.

In return, the BFF requires operating a backend, managing sessions, CSRF protection, scaling, and server-side token protection. XSS can still send requests through the browser within the active session if XSS defenses and permission checks are lacking.

### BFF cookies need CSRF protection

Because the browser automatically sends session cookies, a BFF requires:

- Appropriate `Secure`, `HttpOnly`, `SameSite` cookies.
- CSRF tokens for state-changing requests when needed.
- `Origin`/`Referer` validation per appropriate policy.
- Disallowing GET for state-changing actions.
- Backend authorization checks for every action.

`SameSite` is a risk-reduction layer and should not be the sole defense in every architecture.

## 11. XSS and Bearer tokens

XSS is one of the most severe risks for SPAs holding tokens in JavaScript-accessible storage.

If XSS executes in the application's origin, scripts can:

- Read tokens from `localStorage`/`sessionStorage`/IndexedDB.
- Access variables or state holding tokens if a reference path exists.
- Call APIs through the application's wrappers.
- Read API responses and exfiltrate data.
- Tamper with the UI to trick users into performing actions.

### Reducing XSS likelihood

- Use `textContent` when displaying untrusted text.
- Avoid `innerHTML`, `document.write`, `eval`, and unnecessary DOM execution sinks.
- Output encode appropriately for HTML/attribute/URL/JavaScript contexts.
- Use a strict CSP, nonces/hashes for scripts, and restrict script sources.
- Use Trusted Types to control DOM XSS sinks in supporting browsers.
- Control dependencies, tag managers, and third-party scripts.
- Do not put access tokens in DOM attributes, URLs, or error reports.

### CSP is not a token vault

CSP can reduce unauthorized script execution and restrict certain connection channels. It does not protect tokens from all legitimate scripts or XSS that bypasses the policy. Do not rely on CSP instead of minimizing sensitive data in the browser.

### Trusted Types

Trusted Types help require data entering certain dangerous DOM sinks to pass through controlled policies. It helps mitigate DOM XSS, but does not stop legitimate scripts from reading `localStorage` or calling APIs with tokens.

## 12. CSRF and Bearer tokens

CSRF exploits the browser automatically attaching credentials to unintended requests. Session cookies are ambient credentials, so cross-site requests can carry cookies if cookie policy permits.

With an SPA manually adding the `Authorization` header from memory, the browser does not automatically add bearer tokens to standard cross-site forms or image requests. This makes the bearer header model less susceptible to cookie-style CSRF.

However:

- If tokens are stored in cookies, requests can revert to the ambient credential model.
- If the application has parallel cookie-authenticated endpoints, those endpoints still need CSRF controls.
- XSS can read tokens or invoke requests through the application.
- CORS does not replace CSRF protection.
- Do not let GET change state.

If using BFF/session cookies, implement CSRF tokens or equivalent controls, appropriate `SameSite`, and `Origin`/`Referer` validation per threat model.

## 13. Access token lifetime, refresh, and rotation

Short-lived access tokens limit the exposure window when a token is leaked. Exact lifetimes must balance UX, sensitivity, and refresh/revocation capabilities; there is no single correct number for every product.

### Refresh flow

When an access token expires:

1. The client receives `401` per the API contract.
2. The client calls the refresh endpoint/token endpoint per the designed flow.
3. The authorization server verifies the refresh token and policy.
4. The server issues a new access token; if rotation is enabled, the old refresh token is replaced with a new one.
5. The client updates the token in memory and safely retries the request once.

Do not refresh on every `403`. `403` typically indicates a valid token with insufficient permissions; refreshing does not automatically grant more scopes.

### Refresh token rotation

With rotation, on each successful refresh, the authorization server issues a new refresh token and invalidates the old one. If an old token is reused, the server can detect reuse and revoke the token family/session per policy.

Rotation must handle race conditions:

- Two tabs refreshing the same token concurrently can cause one request to use an already-rotated token.
- Use single-flight/mutex or cross-tab coordination mechanisms when the architecture requires it.
- Do not broadcast tokens over `BroadcastChannel` or storage events unnecessarily.
- When reuse is detected, require re-login per policy instead of retrying endlessly.

### Client-side single-flight refresh example

This is an illustrative skeleton for a token manager holding tokens in memory:

```js
let refreshPromise = null;

async function refreshAccessToken() {
  if (!refreshPromise) {
    refreshPromise = performRefresh()
      .finally(() => {
        refreshPromise = null;
      });
  }

  return refreshPromise;
}
```

Single-flight prevents multiple requests within the same runtime from refreshing concurrently. It does not automatically synchronize across tabs or devices; separate design is required if refresh token rotation can race across contexts.

### Retrying requests after refresh

Only retry automatically when the request can be safely replayed and the API contract allows it. For POST/PUT or state-changing operations, use idempotency keys or verify outcomes before retrying.

Do not loop refreshes indefinitely. If refresh fails or the session is revoked, clear appropriate local state and prompt for re-login.

## 14. Logout, revocation, and token compromise incidents

Logout that only deletes tokens from memory does not guarantee tokens have been revoked. If a token remains valid, anyone who copied it can keep using it until it expires or the server rejects it.

### Logout in an SPA calling APIs directly

1. Call the revoke endpoint if supported by the authorization server and an appropriate token is held.
2. Delete access tokens/refresh tokens from memory.
3. Clear user data in memory and storage per policy.
4. Reset application state and navigate to the login page.
5. Synchronize logout state across tabs without sending tokens over broadcast channels.

If refresh tokens are stored server-side or in cookies, the server must invalidate the session/token family per design.

### Logout in a BFF

1. The BFF invalidates the server-side session.
2. The BFF revokes refresh/access tokens if supported by the system and required by policy.
3. The BFF returns an expired `Set-Cookie` with the exact cookie scope.
4. The browser resets UI and client data.

### Revocation limits with JWT

JWT access tokens can often be verified locally without querying the authorization server. Therefore, revoking at the issuer does not necessarily make all resource servers stop accepting the JWT immediately, unless the system has a denylist/introspection/version check or equivalent mechanism.

Short access token lifetimes, narrow audiences, and minimal scopes help limit impact. If immediate revocation is needed, choose an architecture supporting centralized status checks or revoke-aware validation.

### When token compromise is suspected

- Revoke affected sessions/grants/token families.
- Rotate refresh tokens and related credentials per incident policy.
- Inspect API/authorization server logs using request IDs, subjects, and timestamps; avoid logging raw tokens.
- Identify the leak vector: XSS, logs, URLs, extensions, browser storage, or intermediaries.
- Purge token copies from telemetry/logs where feasible and per retention procedures.
- Fix the root cause before issuing new credentials.

## 15. Handling 401, 403, and API errors

Clients need to distinguish authentication errors from permission errors:

| HTTP status | Common meaning | Client action |
| --- | --- | --- |
| `401 Unauthorized` | Missing valid credentials, expired token, or unaccepted token. | Attempt refresh once per policy or prompt for login. |
| `403 Forbidden` | Valid credentials, but insufficient permissions for the action/resource. | Show permission message; do not refresh infinitely. |
| `429 Too Many Requests` | Rate limit exceeded. | Respect `Retry-After` and back off. |
| `5xx` | Server/upstream error. | Controlled retry if the request is safe. |

APIs can use `WWW-Authenticate` to describe challenges/errors per Bearer token semantics. Example:

`http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
`

For a valid token lacking required scope, the server can return `403` and `insufficient_scope` details per policy. Do not include tokens, signatures, sensitive claims, or internal details in error responses.

### Do not infer token expiration from every 401

`401` can result from wrong audience, issuer, signature, revocation, or missing credentials. APIs should return stable error codes per contract without leaking sensitive verification details to the client.

### Avoiding refresh loops

- Refresh only under clear conditions.
- Never refresh a request to the refresh endpoint itself.
- Limit to one retry per request.
- If refresh fails, terminate the client session.
- Use request IDs/correlation IDs for diagnostics.
- Never log the `Authorization` header.

## 16. Inspecting Bearer tokens with DevTools

DevTools is a tool for verifying request flows and storage in testing environments. Real tokens are secrets; never copy production tokens into tickets, chats, screenshots, or log files.

### Network panel

Open DevTools → **Network**:

- Select the API request.
- Check Request Headers and confirm `Authorization` uses the `Bearer` scheme in the lab.
- Verify the request URL does not contain `access_token` or `refresh_token`.
- Check `401`/`403` statuses and response contracts.
- Check redirect chains if the endpoint returns `3xx`.
- For cross-origin APIs, inspect `OPTIONS` preflight and CORS response headers.

If capturing evidence, replace tokens with dummy values or redact the entire header. Do not save HAR files containing real tokens.

### Application panel

Check:

- Whether Local Storage and Session Storage contain tokens.
- Whether IndexedDB stores credentials.
- Whether Cookies have proper `Secure`, `HttpOnly`, `SameSite`, Domain/Path.
- Whether service workers/caches store responses containing tokens or private data.

Do not print entire storage contents to the Console. Inspect only key names or masked metadata.

### Sources and Console

Look for places that could leak tokens:

- `localStorage`/`sessionStorage` access.
- `console.log` or telemetry logging tokens.
- URL/query builders attaching access tokens.
- Fetch wrappers adding `Authorization` for untrusted hosts.
- Error handlers serializing all request headers.
- Service workers processing requests containing `Authorization`.

Do not enable verbose logging in production if logs can contain credentials.

## 17. Lab: Bearer tokens in an SPA lab

Practice on `localhost` or HTTPS staging under your control. Use dummy tokens, lab accounts, and test APIs. Do not use production credentials or send tokens to external hosts.

### 17.1. Preparing the test API

Create a lab API with endpoints:

| Endpoint | Behavior |
| --- | --- |
| `GET /api/profile` | Requires a valid Bearer token, returns dummy profile. |
| `GET /api/admin` | Requires admin scope; regular tokens receive `403`. |
| `GET /api/expired` | Returns `401` simulating an expired token scenario. |
| `GET /api/redirect` | Returns `302` to another lab endpoint to test redirect policy. |

The API must verify tokens on the server. Never accept a user ID/role sent from the browser as proof of permissions.

### 17.2. Sending requests with a Bearer header

In the lab SPA Console:

```js
const fakeAccessToken = 'lab-token-not-a-real-credential';

const response = await fetch('/api/profile', {
  headers: {
    Authorization: 'Bearer ' + fakeAccessToken,
    Accept: 'application/json'
  },
  cache: 'no-store'
});

console.log('status:', response.status);
```

Observe Network and confirm the `Authorization` header was sent. The token is only a dummy string in the lab.

### 17.3. Testing 401 and 403

Call the expired endpoint and the admin-scoped endpoint. Verify the client distinguishes `401` from `403` and does not refresh endlessly when lacking permissions.

### 17.4. Testing redirect policy

Call the redirect endpoint with `redirect: 'error'`:

```js
try {
  await fetch('/api/redirect', {
    redirect: 'error',
    headers: {
      Authorization: 'Bearer ' + fakeAccessToken
    }
  });
} catch (error) {
  console.log('Redirect rejected:', error.name);
}
```

Observe Network to confirm the first request still reached the server, while Fetch did not follow the redirect. Do not test redirecting to external domains with real tokens.

### 17.5. Testing CORS preflight

If the SPA and API run on two different lab origins:

1. Send a request with the `Authorization` header.
2. Observe the `OPTIONS` preflight in Network.
3. Check `Access-Control-Allow-Origin`, `Allow-Methods`, and `Allow-Headers`.
4. Remove `Authorization` from the server's allowlist and observe the browser blocking the request per CORS.
5. Confirm the API still must verify the token server-side, even when the request does not come from a browser.

### 17.6. Auditing token storage locations

In the lab, check Local Storage, Session Storage, IndexedDB, and Cookies. If comparing storage locations, use dummy tokens only, then clear lab data.

Note:

- Same-origin scripts can read Web Storage.
- `HttpOnly` cookies do not appear via `document.cookie`.
- `HttpOnly` does not stop same-origin requests from using the cookie.
- In-memory tokens do not persist across reloads, yet still require XSS protection.

### 17.7. Practicing BFF

Create a lab BFF endpoint using an `HttpOnly` session cookie. The browser calls the BFF without attaching an access token itself; the BFF retrieves the token from the server-side session and calls the upstream API with an `Authorization` header.

Verify:

- The browser sees only the session cookie and never sees the upstream access token.
- The cookie has appropriate `Secure`/`HttpOnly`/`SameSite`.
- State-changing requests have CSRF controls.
- Logout invalidates the session on the server and expires the cookie.

### 17.8. Evidence to save

| Evidence | What to verify |
| --- | --- |
| Bearer request | `Authorization` header is present in lab requests. |
| URL hygiene | URLs do not contain access/refresh tokens. |
| 401/403 | Client distinguishes authentication and permission errors. |
| Redirect error | Fetch does not follow redirects outside contract. |
| CORS preflight | `Authorization` header triggers preflight when cross-origin. |
| Storage audit | Identify which storage locations contain tokens. |
| BFF | Browser does not receive upstream access tokens. |
| Logout | Session/tokens are revoked per policy and client resets state. |

## 18. Common mistakes

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Token stolen from `localStorage` | XSS or same-origin scripts read storage | Minimize storing tokens in JS-accessible storage, prevent XSS, and consider BFF. |
| Using ID token to call APIs | Confusing OIDC ID token purpose with access token | Use an access token intended for the resource server's audience. |
| Decoding JWT and trusting claims | Missing signature/issuer/audience/expiry verification | Verify thoroughly at the resource server using a standard library. |
| Token sent to external hosts | Fetch wrapper attaches `Authorization` to all URLs | Allowlist origins before attaching tokens; use an appropriate redirect policy. |
| API returns HTML login instead of JSON | Auth middleware redirects when session expires | API returns `401`/`403` per contract; frontend handles navigation actively. |
| Refresh token reuse | Rotation race across tabs or copied token | Single-flight, appropriate tab coordination, and server-side reuse detection. |
| Refreshing on 403 | Confusing insufficient permission with expired token | Refresh per error contract; `403` usually requires authorization handling. |
| Logout yet token remains usable | Clearing tokens only on the client | Revoke server-side; understand JWT revocation limits. |
| Treating CORS as auth | Assuming blocking browsers blocks all clients | Authenticate and authorize at the API server. |
| Treating HttpOnly as complete XSS defense | Scripts cannot read cookies yet still call APIs in-session | Prevent XSS and check permissions/actions server-side. |
| Token in query string | Using URLs to pass credentials | Use `Authorization` header or server-side sessions. |
| Logs contain tokens | Logging full requests/headers/HAR | Redact `Authorization`, avoid storing tokens in telemetry. |

## 19. Production checklist

| Item | Review question | Expected outcome |
| --- | --- | --- |
| Client type | Is the SPA mistakenly treated as a confidential client? | Do not embed client secrets in the browser. |
| OAuth flow | Does the SPA use Authorization Code + PKCE? | State, verifier, and callback are properly validated. |
| Token purpose | Does the API receive an access token with the right audience? | Do not use ID tokens instead of access tokens. |
| Token format | Do opaque/JWT tokens have a clear verification contract? | Server checks active/signature, issuer, audience, expiry, and scope. |
| Lifetime | Do access tokens have minimal lifetimes and scopes? | Limit impact if leaked. |
| Storage | Are tokens in `localStorage`/`sessionStorage`/IndexedDB? | Justified by threat model; prefer memory or BFF where suitable. |
| Refresh | Do refresh tokens have rotation/reuse detection/revocation? | Refresh tokens are protected with a clear lifecycle. |
| Header | Is `Authorization` sent only to trusted API origins? | Do not attach tokens globally to arbitrary URLs. |
| Redirect | Do bearer API requests have unintended redirects? | Clear contract; use `redirect: 'error'` if endpoints must not redirect. |
| CORS | Are origins/methods/headers strictly allowlisted? | Preflight works; CORS does not replace auth. |
| XSS | Are CSP, Trusted Types, output encoding, and dependency controls present? | Reduce untrusted script execution in the origin. |
| CSRF | If using cookies/BFF, are CSRF controls present? | SameSite, tokens, and Origin validation per threat model. |
| Logout | Is server-side revocation and client state reset implemented? | Tokens/sessions are no longer accepted per policy. |
| Logging | Are `Authorization`, tokens, and codes logged? | Redaction across apps, proxies, APM, and support tooling. |
| Incident | Is there a revoke/rotate procedure when tokens leak? | Identify sessions, revoke, investigate, and fix the leak source. |
| Testing | Are 401/403, expired, CORS, redirect, refresh, and logout tested? | Evidence verified on target browsers. |

## 20. Self-check questions

1. Why is a bearer token considered a possession-based credential?
2. Must a bearer token be a JWT?
3. How do access tokens, refresh tokens, and ID tokens differ?
4. Why is an SPA a public client and unable to hold a client secret?
5. How does PKCE protect the authorization code and what does it not protect?
6. Which claims/properties of a JWT must a resource server verify?
7. Why does decoding a JWT in the browser not prove the token is valid?
8. Why does a cross-origin `Authorization` header typically trigger a CORS preflight?
9. How does CORS differ from authentication and authorization?
10. Why are `localStorage`/`sessionStorage` unsuitable for holding long-lived refresh tokens when XSS risk exists?
11. Which risks do `HttpOnly` cookies reduce and what CSRF requirements do they introduce?
12. How does a BFF change where access/refresh tokens are stored and how requests flow?
13. How does refresh token rotation handle reuse and race conditions?
14. Why is client-side logout insufficient to revoke bearer tokens?
15. How can you inspect the `Authorization` header in DevTools without leaking real tokens?

**Completion criteria:** learners can describe bearer tokens and OAuth/OIDC browser flows, distinguish opaque/JWT and token types, send access tokens via the `Authorization` header, choose suitable storage strategies, evaluate XSS/CSRF/CORS/redirects, design refresh/revocation/logout, and verify flows with DevTools in a lab environment.
