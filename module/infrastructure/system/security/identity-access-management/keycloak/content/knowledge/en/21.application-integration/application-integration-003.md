# SPA with Authorization Code and PKCE

A single-page application (SPA) runs most of its UI logic in the browser. When an SPA logs in with Keycloak, the application's JavaScript code and configuration can all be inspected by the user. Therefore, an SPA acting directly as an OAuth client is considered a **public client**, incapable of protecting a client secret like a backend.

Authorization Code combined with **Proof Key for Code Exchange (PKCE)** binds the authorization code exchange step to the initiated transaction. The user logs in at Keycloak; the SPA receives a short-lived code and exchanges it for tokens using a random value kept exclusively for that transaction.

This lesson uses the example `learning-spa` calling `learning-api`. The content applies to browser applications across multiple ecosystems, independent of Java or Spring.

## 1. Correctly Identifying the Components

| Component | Example | Responsibility |
|---|---|---|
| SPA / public client | `https://app.example.org` | Initiates login, handles callback, manages tokens in the active session |
| Keycloak | `https://identity.example.org`, realm `platform-prod` | Authenticates users, manages SSO, issues codes and tokens |
| Resource server | `https://api.example.org` | Verifies access tokens and checks permissions on data |
| Browser | SPA execution environment | Navigation, JavaScript execution, and enforcing same-origin/CORS policies |

`client_id=learning-spa` is a public identifier, not a password. The fact that a caller knows the client ID does not prove the caller is a trusted copy of the SPA. Security of the flow relies on protocol bindings, registered callbacks, PKCE, HTTPS, and API enforcement.

Do not place a client secret into a `.env` file that a build tool bundles into output. Even if named `SECRET`, any value downloaded to the browser can be observed.

RFC 9700 requires public clients to use PKCE to prevent authorization code abuse or injection; see [OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.1.1).

## 2. How Does PKCE Bind the Code to the Transaction?

The SPA generates a high-entropy random string called `code_verifier`, unique to each login initiation. From it, it derives:

```text
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
code_challenge_method = S256
```

The SPA sends the challenge in the authorization request. When Keycloak issues the code, the code is bound to that challenge. After callback, the SPA sends the code and verifier to the token endpoint; Keycloak recomputes the challenge and issues tokens only if the check succeeds.

Per RFC 7636, the verifier is 43–128 characters from the allowed character set. One approach is generating 32 random bytes using a cryptographic random number generator and encoding them as unpadded base64url. Do not use timestamps, `Math.random()`, or a fixed verifier. See the [PKCE specification](https://www.rfc-editor.org/rfc/rfc7636.html#section-4).

| Value | Where It Is Sent | Nature |
|---|---|---|
| `code_challenge` | Authorization request | Value derived from the verifier |
| `code_verifier` | Token request during code exchange | Specific to the transaction; must avoid exposure |
| Authorization code | Callback, then token request | Short-lived, usable per transaction bindings |
| Access token | Sent to authorized APIs | Proof of access requiring protection |

Knowing the challenge is insufficient to deduce a high-entropy verifier. An attacker obtaining only the code without the verifier cannot exchange the code for tokens in a properly implemented flow.

PKCE is not a business authorization mechanism and does not turn a public client into a confidential client. Nor does it fully protect when malicious JavaScript is already running in the same origin and can read or control the application session itself.

## 3. End-to-End Login Flow

```mermaid
sequenceDiagram
    participant U as User / Browser
    participant S as SPA
    participant K as Keycloak
    participant A as learning-api
    U->>S: Open application
    S->>S: Generate verifier, challenge, and transaction data
    S->>K: Redirect authorization request: code + S256
    K->>U: Login, MFA, or SSO per configuration
    K-->>S: Redirect back to callback with code and state
    S->>S: Validate callback transaction
    S->>K: POST code + verifier + redirect_uri
    K->>K: Validate code, PKCE, and bindings
    K-->>S: Tokens per grant and configuration
    S->>A: Request with access token
    A->>A: Verify token and authorize
    A-->>S: Business result
```

### 3.1. Starting Login via Navigation

The authorization endpoint serves the browser-based login flow. An SPA typically navigates the page to this endpoint; do not `fetch()` a login page and collect user passwords directly on the user's behalf.

An illustrative authorization request:

```text
GET /realms/platform-prod/protocol/openid-connect/auth
    ?client_id=learning-spa
    &redirect_uri=https%3A%2F%2Fapp.example.org%2Foidc%2Fcallback
    &response_type=code
    &scope=openid%20profile
    &state=<RANDOM_STATE>
    &nonce=<RANDOM_NONCE>
    &code_challenge=<S256_CHALLENGE>
    &code_challenge_method=S256
```

Line breaks are for readability only; the actual request is constructed using proper URL encoding. `openid` makes this an OpenID Connect request, while other profile scopes should only be added when needed by the application.

### 3.2. Callback and Code Exchange Step

Example callback in query mode:

```text
https://app.example.org/oidc/callback?code=<CODE>&state=<STATE>
```

The specific response mode depends on configuration and library; do not write a parser relying solely on this illustrative URL shape if the library uses a different mode.

After verifying the callback belongs to a pending transaction, the SPA sends the corresponding request to the token endpoint:

```http
POST /realms/platform-prod/protocol/openid-connect/token HTTP/1.1
Host: identity.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=learning-spa&code=<CODE>&redirect_uri=https%3A%2F%2Fapp.example.org%2Foidc%2Fcallback&code_verifier=<VERIFIER>
```

The SPA does not send a client secret. The redirect URI must match the transaction used when requesting the code; codes and verifiers cannot be arbitrarily reused. Binding the code to client and redirect URI belongs to the [Authorization Code Grant](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.1).

Do not treat a token request timeout as a reason to endlessly resend the code. The server may have already processed the first attempt even if the client missed the response. When a transaction cannot complete, the application must clear the pending state and allow starting a new transaction in a controlled way.

## 4. State, Nonce, and PKCE Have Related Yet Distinct Roles

| Mechanism | Role in Integration Design |
|---|---|
| `state` | Binds the callback to the browser's pending request state |
| `nonce` | Binds the ID Token to the initiated OIDC request when used |
| PKCE | Binds code exchange to the transaction's verifier |
| Pre-registered Redirect URI | Restricts where authorization responses are sent |

Do not bypass the library's `state` or `nonce` checks merely because PKCE is enabled. An integration must follow the CSRF defense and response-checking design of the library/protocol it uses. `state` and `nonce` must never be statically reused across users or logins. The roles of OIDC parameters are detailed in [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest).

Transaction data must be tied to the exact tab or user agent that started it, have an expiration, and be single-use. If the application supports multiple concurrent login transactions, prevent a later transaction from overwriting an earlier transaction's verifier/nonce.

The "post-login return page" value must also be validated. Only accept internal paths or an allowed target list; do not turn `returnTo` into an open redirect to a caller-chosen URL.

## 5. Keycloak Client Configuration for an SPA

A target configuration for the example:

| Property | Value or Requirement |
|---|---|
| Client ID | `learning-spa` |
| Protocol | OpenID Connect |
| Client authentication | Off, so the client is public |
| Standard Flow | Enabled for Authorization Code |
| Implicit Flow | Not enabled for the flow in this lesson |
| Direct Access Grants | Not needed for the flow in this lesson |
| Valid Redirect URIs | `https://app.example.org/oidc/callback` |
| Web Origins | `https://app.example.org` |
| PKCE | Client sends S256 and server is configured to require S256 |
| Post logout redirect URI | Registered return destination, e.g. `https://app.example.org/` |

Exact option locations and labels depend on the version. In Keycloak 26.2.5, advanced settings include **Proof Key for Code Exchange Code Challenge Method**; select `S256` to enforce the requirement. Do not rely solely on whether the current library sends PKCE: verify that requests missing or sending an invalid PKCE challenge are also rejected by the server. See [OIDC client and PKCE configuration](https://www.keycloak.org/docs/26.2.5/server_admin/index.html#_oidc_clients).

### 5.1. Redirect URI and Origin Are Different

A Redirect URI is the full callback address, including the path. An Origin is the tuple of scheme, host, and port, without a path.

```text
Redirect URI: https://app.example.org/oidc/callback
Origin:       https://app.example.org
```

Overly broad wildcard configurations make it hard to control where responses can go. Separate development and production environments; localhost callbacks should not become a shared production target without a clear operational reason.

The application must actually serve the callback. For an SPA hosted as static files, the server must return the application entrypoint for the appropriate callback route instead of returning a 404. Then the OIDC library processes the response before the application router changes the URL or navigates further.

### 5.2. CORS Is Not Authorization

A client's Web Origins govern browser requests to Keycloak per the integration. Separate APIs must also configure appropriate CORS for the SPA origin and the `Authorization` header when called cross-origin.

Allowing an origin does not grant permission to read data. CORS is a browser mechanism; non-browser callers can still send HTTP requests. APIs must verify tokens and permissions in every case.

## 6. Example Using keycloak-js

The official `keycloak-js` library supports OIDC flows for browser applications. Use an appropriate library rather than writing callbacks, transaction stores, and token lifecycles from scratch.

The example below targets a project with a JavaScript bundler and modules, using bearer access tokens. It illustrates integration and does not provide a complete product error-handling UI.

```javascript
import Keycloak from 'keycloak-js';

const keycloak = new Keycloak({
  url: 'https://identity.example.org',
  realm: 'platform-prod',
  clientId: 'learning-spa'
});

const authenticated = await keycloak.init({
  onLoad: 'login-required',
  flow: 'standard',
  pkceMethod: 'S256',
  redirectUri: 'https://app.example.org/oidc/callback'
});

if (!authenticated) {
  throw new Error('No valid login session');
}

// Initialize router/UI after the adapter processes the callback.

export async function loadMyCourses() {
  await keycloak.updateToken(30);

  const accessToken = keycloak.token;
  if (!accessToken) {
    throw new Error('No access token available to call API');
  }

  const response = await fetch('https://api.example.org/me/courses', {
    credentials: 'omit',
    redirect: 'error',
    headers: {
      Accept: 'application/json',
      Authorization: `Bearer ${accessToken}`
    }
  });

  if (!response.ok) {
    throw new Error(`API returned error ${response.status}`);
  }

  return response.json();
}
```

`updateToken(30)` instructs the adapter to check and refresh if the token's remaining lifetime falls below the 30-second threshold. This value is a client-side example and does not change token lifetimes on the server. If refresh fails, the example stops before calling the API; a production application should display status and coordinate controlled re-login.

Initialize the adapter once for the application's lifecycle, before the router. Do not instantiate a new instance on every render or API request. Parameters and usage are documented in the [Keycloak JavaScript adapter](https://www.keycloak.org/securing-apps/javascript-adapter).

Do not attach a bearer-token interceptor to every hostname. Send tokens only to authorized APIs. An image-loading URL, analytics service, or user-entered destination must never receive the application's tokens.

## 7. Distinguishing Access Token, ID Token, and Refresh Token

| Token | Purpose | Usage in the Example |
|---|---|---|
| Access token | Accesses a resource server per scope and audience | Sent via `Authorization: Bearer` to `learning-api` |
| ID Token | Information about the OIDC authentication result for the client | Used per the application's OIDC contract |
| Refresh token | Requests new tokens when issued and still valid | Managed by the adapter when calling the token endpoint |

Do not use the ID Token in place of an access token to call an API merely because it contains the user's name or subject. The API requires the token type and audience matching its contract.

The `openid` claim or a profile scope does not automatically give the access token the `learning-api` audience. Token issuance configuration must include the right API audience via an appropriate mechanism; the API must also validate the audience rather than accepting every token from the same realm.

Information decoded in the frontend can help display names or customize UI. It does not replace server-side checks. Nor should you write a base64 decode function and treat the entire OIDC verification process as complete.

## 8. Browser Token Management and Refresh

### 8.1. Keeping Tokens in the Active Session

In the example model, keep access tokens and refresh tokens in memory managed by the adapter. Do not add durable persistence in `localStorage`, URLs, or logs merely to avoid re-login on page reload.

Keeping tokens in memory reduces lingering traces after the page closes, though it does not prevent malicious JavaScript running in the page from using the session. `sessionStorage`, IndexedDB, or encryption using a key managed by the same JavaScript does not create a token store immune to XSS.

PKCE protects the code exchange step. To reduce risks from malicious code in the origin, the application also needs content injection controls, dependency hygiene, third-party script control, and an appropriate Content Security Policy. Browser client risks and models are analyzed in [RFC 10017](https://www.rfc-editor.org/rfc/rfc10017.html).

If requirements forbid keeping API tokens in the browser, consider an architecture where a backend holds the tokens, such as a BFF. That is an architectural change with corresponding cookie/session and CSRF responsibilities, not a toggle flag on a public SPA client.

### 8.2. Refresh Tokens Need Replay Protection

PKCE does not replace refresh token protection. RFC 9700 requires public client refresh tokens to be sender-constrained or use rotation. Server configuration and library support must be compatible with the chosen mechanism. See [Refresh Token Protection](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14).

When using rotation, the client must use the newest token and avoid competing refresh paths unexpectedly reusing an old token. In Keycloak, the `Revoke Refresh Token` option is a configuration setting to evaluate alongside reuse policies and session lifetimes of the deployed version.

Do not share raw refresh tokens across tabs using a custom mechanism without designing boundaries and synchronization. A change aimed at improving multi-tab UX can widen where tokens are read and introduce refresh races.

### 8.3. Do Not Retry Infinitely on API Errors

An API returning `401` may result from an expired token, wrong issuer/audience, or misconfigured validation. Repeated refreshing cannot fix a wrong audience. An API returning `403` usually requires investigating permissions, not forcing repeated re-logins.

If retrying after a refresh, cap retry counts and consider request idempotency. Do not automatically resend a payment or data-write operation just because a clear response was not received.

## 9. SSO, Iframes, and Logout Must Be Handled as Separate Flows

An SPA may choose to require immediate login or check whether the user already has an SSO session. A silent check via iframe depends on browser cookie and tracking protection policies; it should not be treated as a guarantee that login or logout will always synchronize instantaneously.

Define clear behavior when silent checks are unavailable: display an unauthenticated state or navigate to login per UX design, avoiding redirect loops.

Logout has two sides: clearing application state and ending the session at the identity provider via the appropriate flow. Merely clearing token variables in the frontend may leave the Keycloak SSO session intact; logging in again immediately afterward may succeed via SSO without prompting for a password.

The post-logout return destination must be registered and validated. Do not assume logging out at Keycloak immediately invalidates all previously issued access tokens at APIs performing local JWT verification. Token lifespans and the API's state-checking mechanisms determine this boundary.

## 10. Keep the Callback Area Clean

An authorization code is not an access token, yet it remains sensitive data for an in-progress transaction. Avoid letting the callback URL get recorded verbatim in analytics systems, error reporting, or logs containing query strings before the library processes it.

The library must finalize the transaction once, clean response parameters as designed, and navigate to a valid application destination. Do not let a page refresh trigger repeated exchanges of an old code.

Never accept an issuer, authorization endpoint, or token endpoint from the callback query string and send the verifier there. Those endpoints must come from trusted configuration or discovery of the designated issuer.

The callback page should minimize third-party scripts and behaviors that expose URLs. When deploying behind a reverse proxy, match the real public scheme/host with Keycloak's configuration to avoid wrong-origin redirects or HTTP/HTTPS loops.

## 11. The API Remains the Authorization Boundary

After successful login, `learning-api` must verify the access token appropriately, including issuer, audience, expiration, and integrity. The API then checks the action against the exact resource, tenant, and current data.

The frontend can hide buttons when a user lacks a role to improve UX. Users can still craft HTTP requests directly, so hiding a button does not protect an endpoint.

An API should not return an HTML login page redirect for a standard bearer request. It should return structured authentication/authorization errors per its contract so the SPA can orchestrate the login experience. This also helps distinguish session errors from permission or CORS errors.

## 12. Scenarios to Verify During Deployment

| Scenario | Result to Observe |
|---|---|
| Normal login | Uses `response_type=code`, S256 challenge, exchanges code with matching verifier |
| Missing challenge or disallowed method | Server rejects per configured PKCE requirements |
| Wrong verifier | Token endpoint does not issue tokens for that code |
| State mismatch or callback without pending transaction | Application does not accept it as a valid session |
| Reused code | Cannot be used to mint tokens repeatedly at will |
| Wrong or unlisted Redirect URI | Response is not sent to unauthorized targets |
| Reload at callback | Does not endlessly retry code exchange; router handles properly |
| Access token near expiration | Controlled refresh before API request |
| Refresh fails | Does not continue calling APIs in an assumed logged-in state |
| Third-party cookies blocked | Designed fallback UX occurs without loops |
| Token with wrong audience | API rejects even though frontend logged in successfully |
| User directly calls UI-hidden endpoint | API still enforces permissions properly |

When troubleshooting, inspect request metadata and events in Keycloak, but do not copy tokens or verifiers into support tickets. If exporting network captures for analysis, strip credentials, cookies, codes, and tokens before sharing.

An integration meets requirements when the SPA acts as a true public client, every transaction uses PKCE S256 with unique random data, callbacks are bound, and tokens are sent only to proper destinations. Login results must then pair with independent API checks to protect data and business actions.