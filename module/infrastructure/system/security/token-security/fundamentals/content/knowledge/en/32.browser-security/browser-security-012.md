# Never Embed Client Secrets in JavaScript

> **Chapter:** Browser security
> **Scope:** Token security fundamentals — understanding the trust model between browsers, OAuth 2.0/OIDC, authorization servers, and APIs; protecting the token lifecycle from issuance through expiration or revocation.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why **browsers cannot keep secrets on behalf of an application** and distinguish `client_id` from `client_secret`.
2. Identify ways secrets accidentally enter JavaScript, bundles, source maps, public configuration, and browser requests.
3. Choose between **SPA public client + Authorization Code/PKCE**, **Backend for Frontend (BFF)**, and **backend confidential client**.
4. Explain the roles of access tokens, refresh tokens, JWT/opaque tokens, scopes, and audiences in the chosen architecture.
5. Audit, remediate, and respond when a `client_secret` or token signing key has been exposed.

## 2. Foundational Mindset: Who Can Keep a Secret?

A web application spans at least three trust domains:

- **The user's browser:** executes application-supplied JavaScript, yet the user and software on the user's machine can inspect, copy, and modify code, requests, and responses. Every byte delivered to the browser must be treated as observable.
- **Organization-operated backend:** can hold credentials outside direct user access, enforce access controls, and communicate server-to-server.
- **Authorization Server (AS) / Identity Provider (IdP):** authenticates users, accepts valid OAuth/OIDC requests, and issues tokens per policy.

In OAuth 2.0, a **public client** is a client *incapable of reliably protecting its own credentials*, such as an SPA running in a browser or a mobile app installed on a user's device. A **confidential client** is capable of protecting credentials, typically a backend operating on trusted servers. This classification rests on secret-keeping capability, not on whether the app logs in end users.

| Component | Meaning | Can Appear in Public JavaScript? |
| --- | --- | --- |
| `client_id` | Application identifier registered with the AS; **not a password** | **Yes**; public clients must send `client_id` |
| `client_secret` | Secret credential authenticating a **confidential client** to the AS | **No** |
| Private key for client auth or JWT signing | Private key held strictly by its owner; e.g., `private_key_jwt`, token signing keys | **No** |
| Public key / JWKS | Public key used for signature verification | **Yes**, if it is genuinely the public key |
| Access token | Credential presented by the holder to access an API | May temporarily exist in an SPA, yet **highly sensitive**; minimize theft exposure |
| Refresh token | Credential used to obtain new access tokens; typically longer-lived | Strictly minimize in the browser; prefer server-side storage or AS-supported protections |
| API key | System-issued key; may be a public identifier or an access-granting credential | If it is a **secret credential**, **no**; check the API's actual policy |

**Core rule:** anything embedded in HTML, JavaScript, CSS, browser-loaded config, or responses readable by JavaScript can never be treated as a server-side secret.

## 3. Why Embedding `client_secret` in JavaScript Is a Security Flaw

Suppose a team registers an OAuth app with `client_id = shop-web` and a `client_secret`. Placing both in frontend code:

```javascript
// WRONG: this code is downloaded and executed on the user's machine.
const clientId = "shop-web";
const clientSecret = "super-secret-value";

await fetch("https://id.example.test/oauth2/token", {
  method: "POST",
  headers: { "Content-Type": "application/x-www-form-urlencoded" },
  body: new URLSearchParams({
    grant_type: "client_credentials",
    client_id: clientId,
    client_secret: clientSecret,
  }),
});
```

Any user or attacker can:

1. Open **Developer Tools → Sources/Network** to inspect bundles or requests.
2. Download publicly hosted JavaScript files from CDNs or static hosting and extract literals, init configs, and transformed strings.
3. Read **source maps** or **build-time** substituted variables if deployed publicly.
4. Copy requests sent to the token endpoint, including credentials in the body or `Authorization: Basic ...` header.

No XSS exploit is needed to read a publicly distributed secret. **Minification, obfuscation, Base64, client-side encryption with a key in the frontend, and environment-variable hiding do not create a trust boundary.**

Common mistake:

```javascript
// Still WRONG for an SPA: build tools inline these values into the bundle.
const secret = import.meta.env.VITE_OAUTH_CLIENT_SECRET;
const otherSecret = process.env.REACT_APP_OAUTH_CLIENT_SECRET;
```

Public prefixes like `VITE_`, `REACT_APP_`, and `NEXT_PUBLIC_` indicate values intended for inclusion in the client bundle. An environment variable remains secret only when **read solely by the server-side runtime** and never serialized into browser responses.

**Consequences depend on the privileges attached to the credential:**

- If the AS permits `client_credentials`, an attacker can impersonate the application and mint tokens with server-level client permissions.
- If the client uses the secret when exchanging authorization codes, leaking it destroys confidential client authentication. However, **having the client secret alone does not bypass user login, the authorization code, or the PKCE verifier**.
- If a **JWT signing key** or client-authentication private key leaks, impact can be far worse: depending on configuration, attackers may forge tokens/messages or impersonate the client.
- If access or refresh tokens also leak, they can be replayed within their lifetimes and scopes—a separate risk from `client_secret` exposure.

## 4. Three Proper Architectures and When to Use Each

### 4.1. SPA as a Public Client: Authorization Code + PKCE

For a pure browser-based SPA, register it as a **public client** and use **OAuth 2.0 Authorization Code Flow with PKCE (S256)**. The SPA knows only `client_id`, redirect URI, authorization/token endpoints, and permitted scopes. Never embed or send `client_secret` from the frontend.

```mermaid
sequenceDiagram
    participant U as Browser / SPA
    participant AS as Authorization Server
    participant API as Resource Server / API
    U->>U: Generate code_verifier, code_challenge, state
    U->>AS: Authorization request (client_id, scope, redirect_uri, state, challenge)
    AS->>U: Login / consent, redirect with code + state
    U->>U: Verify state, retrieve temporarily stored code_verifier
    U->>AS: Token request (code, redirect_uri, client_id, code_verifier)
    AS->>AS: Verify code + PKCE + client policy
    AS-->>U: Access token (and other tokens if permitted)
    U->>API: Authorization: Bearer access_token
    API->>API: Validate token, issuer, audience, expiry, permissions
    API-->>U: Authorized data
```

**What does PKCE solve?** The SPA generates a high-entropy `code_verifier` and sends only `code_challenge` during login. When exchanging `code` for tokens, it presents `code_verifier`. If another party intercepts the authorization code without the verifier, they cannot redeem it for tokens. PKCE **does not turn an SPA into a confidential client**, does not hide tokens from malicious JavaScript/XSS, and does not replace `state` verification or strict redirect URI configuration.

Short illustrative snippet for **initiating login** without embedding a client secret:

```javascript
// Runs on frontend; these values are public identifiers/config.
const clientId = "shop-spa";
const redirectUri = "https://shop.example.test/callback";
const authorizationEndpoint = "https://id.example.test/oauth2/authorize";

function base64url(bytes) {
  return btoa(String.fromCharCode(...bytes))
    .replaceAll("+", "-")
    .replaceAll("/", "_")
    .replace(/=+$/, "");
}

const verifier = base64url(crypto.getRandomValues(new Uint8Array(32)));
const digest = await crypto.subtle.digest(
  "SHA-256",
  new TextEncoder().encode(verifier)
);
const challenge = base64url(new Uint8Array(digest));
const state = base64url(crypto.getRandomValues(new Uint8Array(32)));

sessionStorage.setItem("oauth:pkce", verifier);
sessionStorage.setItem("oauth:state", state);

const url = new URL(authorizationEndpoint);
url.search = new URLSearchParams({
  response_type: "code",
  client_id: clientId,
  redirect_uri: redirectUri,
  scope: "api.read",
  state,
  code_challenge: challenge,
  code_challenge_method: "S256",
}).toString();

location.assign(url.toString());
```

At `/callback`, the app must match the returned `state` against the stored temporary value, check for OAuth errors, and exchange only a valid `code`:

```javascript
const params = new URLSearchParams(location.search);
const expectedState = sessionStorage.getItem("oauth:state");
const verifier = sessionStorage.getItem("oauth:pkce");
const code = params.get("code");

if (
  params.has("error") ||
  !code ||
  !verifier ||
  !expectedState ||
  params.get("state") !== expectedState
) {
  throw new Error("Invalid OAuth callback");
}

// Single-use; remove even if token request fails.
sessionStorage.removeItem("oauth:state");
sessionStorage.removeItem("oauth:pkce");

const tokenResponse = await fetch("https://id.example.test/oauth2/token", {
  method: "POST",
  headers: { "Content-Type": "application/x-www-form-urlencoded" },
  body: new URLSearchParams({
    grant_type: "authorization_code",
    client_id: "shop-spa",
    code,
    redirect_uri: "https://shop.example.test/callback",
    code_verifier: verifier,
  }),
});

if (!tokenResponse.ok) throw new Error("Token exchange failed");
const tokens = await tokenResponse.json();
history.replaceState({}, "", "/callback");
// Hold access token in memory and send in Authorization header when calling APIs;
// never write tokens to console, URLs, telemetry, or persistent storage.
```

This snippet illustrates the mechanism; production applications should use a **vetted OAuth/OIDC SDK** handling callbacks, errors, multi-tab sync, renewal, token-endpoint CORS, and ID token/`nonce` validation for OIDC. Holding the PKCE verifier temporarily in `sessionStorage` avoids persistence beyond the tab session, yet malicious JavaScript can still read it under XSS. Access tokens present in an SPA require XSS defenses and short lifetimes.

### 4.2. BFF: Browser Holds Session Cookie, Backend Holds Tokens and Secrets

To keep tokens out of JavaScript, consider a **Backend for Frontend (BFF)**. The browser logs in through the backend. The BFF is a confidential client: it manages `client_secret` (if required by the AS), exchanges authorization codes, stores tokens server-side, and establishes a cookie-backed session.

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as BFF / Backend
    participant AS as Authorization Server
    participant R as Resource Server
    B->>F: GET /login
    F->>AS: Authorization request (code + PKCE/state per config)
    AS-->>B: Redirect to BFF callback with code
    B->>F: GET /login/oauth2/code/app?code=...&state=...
    F->>AS: Exchange code for tokens, authenticate client on server
    AS-->>F: Access token / refresh token
    F-->>B: Set-Cookie: session=...; HttpOnly; Secure; SameSite=Lax
    B->>F: GET /api/orders with session cookie
    F->>R: Bearer access token from server store
    R-->>F: Authorized result
    F-->>B: Filtered JSON response
```

Note these boundaries:

- **HttpOnly** cookies prevent JavaScript from reading the session cookie directly; **Secure** requires HTTPS; **SameSite** restricts certain cross-site cookie sends. Cookie sessions still require **CSRF** defenses, especially for state-changing requests.
- The BFF must authenticate users, enforce authorization per endpoint, and protect sessions; blindly adding an unrestricted forwarding proxy creates an **open proxy**.
- The BFF must store `client_secret` and refresh tokens in secure server-side storage without logging them. Never return them to the browser in JSON, HTML, or runtime configs.

Example Spring Boot configuration for a **backend confidential client**:

```yaml
# application.yml — deploy solely on server, never expose to frontend.
spring:
  security:
    oauth2:
      client:
        registration:
          shop-bff:
            client-id: shop-bff
            client-secret: ${OAUTH_CLIENT_SECRET}
            client-authentication-method: client_secret_basic
            authorization-grant-type: authorization_code
            scope: openid, profile
        provider:
          shop-bff:
            issuer-uri: https://id.example.test
```

`OAUTH_CLIENT_SECRET` must be injected into the **backend process** via a secret manager or protected platform secrets, with restricted read access and periodic rotation. This example assumes the IdP supports discovery/OIDC and matching confidential client registration. Never copy this config into public files or inject secrets into `NEXT_PUBLIC_...` or `VITE_...` variables.

### 4.3. Server-to-Server Calls: Confidential Client

When a backend or worker needs to call an API **on behalf of the application itself** (not a user), OAuth **Client Credentials Grant** fits if supported by the AS/API. Only the backend sends `client_secret` or stronger client authentication to the token endpoint. The API validates the access token and enforces exact scopes/audiences.

Never use `client_credentials` directly inside an SPA to act on a user's behalf. Never issue a broad-privilege service token to the browser merely to call an API that requires authentication.

| Requirement | Suitable Client/Flow | Where Does the Secret Live? | Key Controls |
| --- | --- | --- | --- |
| Pure SPA login and API calls | Public client + Authorization Code/PKCE | No `client_secret` | XSS, callbacks, CORS, scope/audience, token lifetime |
| Web app keeping tokens out of JS | BFF/confidential client + Authorization Code (PKCE where applicable) | Backend/secret manager | Session cookies, CSRF, authorization, server token storage |
| Backend calling service APIs | Confidential client + Client Credentials | Backend/secret manager | Service account privileges, key rotation, audience-bound tokens |
| Mobile/native app | Public client + Authorization Code/PKCE | Do not embed `client_secret` in app | System browser redirects, platform secure storage |

## 5. Connecting This to the Token Lifecycle

Avoiding embedded `client_secret` solves **client credential protection**, yet token architecture still requires independent control layers:

**Issuance:** The AS identifies the client, flow, user (if any), scope, and audience. Public clients use `client_id` + PKCE; confidential clients use appropriate server-side client authentication. Request only needed scopes.

**Transmission:** Access tokens are commonly bearer credentials: anyone holding a valid token can invoke permitted resources unless additional bindings like sender constraints apply. Use HTTPS; prefer the `Authorization: Bearer ...` header; avoid putting tokens into query strings, logs, links, or analytics.

**API validation:** APIs must verify tokens are issued by a trusted AS, unexpired, match **issuer (`iss`)**, **audience (`aud`)**, required permissions/scopes, and other constraints. Never treat `client_id` or the mere presence of a JWT string as proof of authorization.

- For **JWT access tokens**, the API verifies the signature using trusted keys/JWKS, allowed algorithms, expiry, and claims. APIs never accept an arbitrary secret from the browser to "validate a JWT."
- For **opaque access tokens**, the API typically uses introspection or server-side lookup to check active status and permissions.
- **ID tokens (OIDC)** convey authentication details to the OIDC client; never use an ID token instead of an access token to call APIs. OIDC clients must validate ID tokens, `nonce` when required, audience, and issuer per spec/library.
- **Refresh tokens** obtain fresh access tokens; if issued to browser-based public clients, the AS must apply protections such as **refresh token rotation** or sender-constraining alongside appropriate lifetimes/policies. A BFF can keep refresh tokens server-side.

**Expiration and revocation:** Access tokens should be short-lived. On signs of compromise, revoke/suspend refresh tokens or sessions and enforce revocation/introspection/denylists if supported; self-contained JWTs remain valid until expiry if APIs verify signatures offline only.

**Replay defense:** PKCE protects authorization code redemption; `state` prevents mismatched callbacks; HTTPS protects transport; token rotation, DPoP, or mTLS (where supported) mitigate certain replay risks. These address distinct threat layers and never make a publicly shipped `client_secret` safe.

## 6. Accompanying Browser Controls

Keeping secrets out of JS is foundational; the controls below reduce token/session theft risk:

- **XSS prevention:** contextually encode/escape outputs, avoid injecting untrusted HTML, audit dependencies, deploy a strict CSP, and consider Trusted Types. CSP reduces script execution paths but **cannot protect a secret already bundled into frontend code**.
- **CORS:** configure explicit allowed origins for token endpoints/APIs and avoid overly permissive credentialed access. CORS limits browser cross-origin response reads, **not client secret theft**; non-browser HTTP clients still issue requests freely.
- **Sessions/CSRF in BFFs:** `HttpOnly; Secure; SameSite` cookies suited to context, CSRF tokens or Origin/Referer checks on state changes, session fixation defense, timeouts, and logout.
- **Redirect URIs:** register exact allowed URIs; avoid broad wildcards or open redirects on login/callback. Validate `state`; with OIDC, enforce `nonce` and verify ID tokens via vetted libraries.
- **Least privilege:** separate read/write scopes; never issue admin/service tokens to user interfaces; scope tokens to dedicated API audiences where feasible.
- **Minimize exposure:** keep secrets/tokens out of logs, error reports, URLs, debug screenshots, public source maps containing sensitive config, analytics, repositories, or public responses.

## 7. Real-World Scenario and Remediation

An e-commerce SPA needs to call a shipping API secured with OAuth `client_credentials` and scope `shipping.write`. Developers place `client_secret` in `VITE_SHIPPING_SECRET` and call the token endpoint from the browser. An attacker downloads the bundle, reads the secret, requests a `shipping.write` token, and submits forged requests.

Proper remediation:

1. Move operations requiring service credentials to a backend endpoint, e.g., `POST /api/shipments`.
2. The backend **authenticates the user** and verifies authorization to create a shipment for that specific order before requesting or reusing the service access token.
3. Store credentials in the backend's secret manager; have the AS issue tokens with minimal scope/audience; enforce rate limits, auditing, and idempotency on the backend as needed.
4. **Revoke/rotate the exposed client secret**, and audit active tokens and usage history. Removing the secret from the latest bundle is insufficient because older builds can persist in CDNs, caches, source maps, releases, and git history.

In a live incident, follow the sequence: **isolate access → revoke/rotate credentials → inspect tokens, logs, and anomalous activity → fix architecture → deploy and monitor**. Coordinate with AS/API owners because secret rotation will break backends still using the old credential. Never paste real secrets into tickets, logs, or public channels.

## 8. Pre-Release Review Checklist

- [ ] No `client_secret`, secret API keys, or private/JWT signing keys in frontend source, HTML, public JSON, bundles, source maps, or network responses.
- [ ] Clients properly classified as public vs. confidential; SPAs use Authorization Code + **PKCE S256**, never implicit flow or browser-side `client_credentials`.
- [ ] `client_id` treated as a public identifier; AS never relies on a publicly distributed client secret to authenticate an SPA.
- [ ] Redirect URIs strictly registered; callbacks validate `state`; OIDC verifies `nonce` and ID tokens via vetted libraries.
- [ ] Backends keep secrets in a secret manager/private runtime config; secrets never use public env-var prefixes.
- [ ] APIs validate access tokens: signature or introspection, issuer, audience, expiry, scope/permissions; ID tokens separated from access tokens.
- [ ] Browser token storage minimized; XSS mitigated; BFFs protect session cookies and enforce CSRF defenses.
- [ ] Procedures exist to rotate/revoke credentials and respond if secrets/tokens were ever published.

## 9. Knowledge Check

**1. "Putting the secret in Vite's `.env` is safe because `.env` isn't committed to Git, right?"**

No. If client code reads `import.meta.env.VITE_...`, the bundler embeds the value into the public bundle. Not committing avoids source-repo leaks, not browser distribution.

**2. "`client_id` also appears in DevTools; doesn't that expose OAuth?"**

No. `client_id` is an intentionally public identifier. OAuth protects flows via redirect URIs, PKCE, user authentication/consent, AS policies, and keeping truly secret credentials confidential.

**3. "Now that we use PKCE, can we keep `client_secret` in the SPA?"**

No. PKCE prevents exchanging an intercepted authorization code without the verifier; it does not protect a client secret. The SPA remains a public client.

**4. "Are HTTPS, CORS, and minification enough to hide a secret?"**

No. HTTPS protects transit from third parties on the network; CORS restricts browser cross-origin reads; minification only hinders casual reading. End users still receive and can inspect everything sent to their own client.

**5. "Why is a BFF better when refresh tokens need strong protection?"**

A BFF holds refresh and access tokens server-side, issuing only an `HttpOnly` session cookie to the browser. In return, the BFF must implement proper session management, authorization, and CSRF defenses.

**6. "We accidentally published a secret, then deleted it in the newest commit. Are we done?"**

No. The secret may remain in build artifacts, CDNs, caches, and git history, and may have already been copied. Rotate/revoke it and investigate activity within that credential's permission scope.

## 10. Applied Exercise

You review a pull request containing:

```typescript
const oauth = {
  clientId: import.meta.env.VITE_CLIENT_ID,
  clientSecret: import.meta.env.VITE_CLIENT_SECRET,
  tokenUrl: "https://id.example.test/oauth2/token",
};

export async function loadOrders() {
  // Frontend requests a token via client_credentials, then calls /orders.
}
```

Describe: (a) which values may reside on the frontend, (b) how an attacker retrieves the secret, (c) why encrypting the string inside the bundle does not fix it, (d) an alternative architecture diagram for viewing user orders vs. backend-to-backend order synchronization, and (e) the response workflow if a build with the secret was already shipped.

**Suggested answer:** `clientId`/endpoints can be public; `clientSecret` must be removed from the frontend. User order viewing should use an SPA public client + PKCE with an API validating token/scope/audience, or a session-backed BFF. Backend synchronization uses a confidential client with server-side `client_credentials`. An exposed secret must be rotated/revoked, tokens/logs audited, and a clean build redeployed.

---

**Key takeaway:** In token security, `client_secret` is **authentication proof of a confidential client**. JavaScript executing in a browser can never protect that proof. OAuth design must start from **trust boundaries**, then decide client type, flow, token storage, claim validation, and revocation mechanisms.
