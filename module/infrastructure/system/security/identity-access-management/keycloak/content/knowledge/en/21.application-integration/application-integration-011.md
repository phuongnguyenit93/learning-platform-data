# Cookies, CORS, CSRF, and Threat-Model-Driven Token Storage

## Goals and Context

When integrating an application with Keycloak, the question "where should tokens be stored?" typically brings up cookies, CORS, and CSRF. Yet these mechanisms solve different parts of the problem. Moving tokens from localStorage into cookies may reduce JavaScript's ability to read credentials directly, while also requiring attention to the browser's automatic cookie transmission on requests.

Threat modeling guides architectural choices by identifying assets to protect, potential threat actors, credential flows, and residual risks after each control.

After this lesson, learners can:

- Distinguish origins from sites and recognize the impact of subdomains.
- Choose token/cookie patterns for SPAs, web servers, or BFFs.
- Explain what CORS controls and why it does not replace authentication or CSRF defense.
- Configure cookies and request flows according to specific risks.
- Verify Keycloak integration without loosening origins or weakening validation to work around browser errors.

Examples apply generally to web applications and APIs, independent of language or framework.

## 1. Trace the Credential Path Before Choosing Storage

Example system:

```text
Frontend: https://app.example.test
API: https://api.example.test
Keycloak: https://id.identity.test
```

There are two common models:

| Model | What Does the Browser Send When Calling Functions? | Who Holds OAuth Tokens? |
|---|---|---|
| SPA calling APIs directly | Access token in Authorization header | Browser runtime |
| Frontend calling BFF/web server | Application session cookie | Server keeps access/refresh tokens and calls APIs |

In addition, Keycloak maintains its own SSO cookie. That cookie serves the session at Keycloak; it should not be copied or broadly shared as the authentication cookie for every application.

A minimal threat model must answer:

1. If XSS occurs or a third-party script is compromised, which credentials can script read?
2. If a user visits a malicious cross-origin page, which requests can that page cause the browser to send automatically?
3. If a subdomain is compromised, which cookies and same-site policies still protect the application?
4. If a token is extracted from the browser or logs, where and for how long can an attacker use it?
5. If the BFF or session store is compromised, what is the blast radius of affected tokens?
6. Who is responsible for refreshing, revoking, and ending sessions?

Only after answering these questions should you decide whether a backend should hold tokens, browser memory suffices, or another storage mechanism fits real constraints.

## 2. Origin and Site Are Two Different Boundaries

**Origin** is typically defined by scheme, host, and port. **Site**, in modern same-site handling, is based on scheme and registrable domain, not strictly isolated per origin.

| URL Pair | Same Origin? | Same Site in Example? |
|---|---|---|
| `https://app.example.test/a` and `https://app.example.test/b` | Yes | Yes |
| `https://app.example.test` and `https://api.example.test` | No | Yes |
| `https://app.example.test` and `https://app.example.test:8443` | No | Yes |
| `https://app.example.test` and `https://id.identity.test` | No | No |

Practical consequences:

- Calling an API on a different subdomain from the frontend may require CORS even though both are same-site.
- SameSite cookies do not automatically block every request originating from another same-site subdomain.
- localStorage is partitioned by origin, not by application path.
- Cookies lack port-based isolation like origins; do not rely on distinct ports as a cookie security boundary between mutually untrusted applications.

Thus, `SameSite=Strict` does not mean "only scripts from the exact origin can use the session." If an organization lets users or third parties control a subdomain under the same registrable domain, include that subdomain in the threat model.

## 3. Evaluating Each Storage Option Across Attack Paths

| Credential Storage | Can Same-Origin JS Read It? | Does Browser Attach It Automatically? | Risks to Mitigate |
|---|---|---|---|
| In-memory SPA variable | Can be accessed or abused by malicious code running in the app | Not automatically like cookies; app adds header | XSS, page lifecycle, refresh, and leaks via app code |
| localStorage | Yes | Does not automatically add Authorization header | XSS, durable persistence, same-origin scripts, and user machine access |
| sessionStorage | Yes | Does not automatically add Authorization header | Still readable via XSS; session/tab scope is not a code-execution boundary |
| Non-HttpOnly cookie holding credential | Yes via cookie API within scope | Yes when cookie/request rules match | Combines credential-read risk and CSRF |
| HttpOnly cookie holding opaque session ID, tokens on server | Not directly readable by JavaScript | Yes when conditions match | CSRF, XSS abusing the session, server and session-store protection |

OWASP recommends avoiding storing sensitive data or session identifiers in localStorage and stresses that XSS can read both localStorage and sessionStorage. See [HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html).

### 3.1. Memory Reduces Persistence, Not XSS

A token kept solely in memory does not linger in localStorage after closing or reloading the page. Yet malicious script running inside the application can still invoke API-calling functions, intercept workflows, or capture returned data.

Moving to IndexedDB likewise does not create a secret vault immune to same-origin JavaScript. Storage selection must evaluate the entire access model, not just the storage API name.

### 3.2. HttpOnly Reduces Cookie Reading, Not All Unauthorized Actions

If XSS exists on the application itself, malicious code can call same-origin endpoints and the browser will still send the session cookie. An attacker can execute operations or read data without ever needing to know the cookie value.

Therefore, while the BFF pattern removes OAuth tokens from the frontend, XSS defense, CSRF protection, authorization, and sensitive-action controls remain necessary. Changing storage does not substitute for fixing code-injection vulnerabilities.

### 3.3. Server-Side Tokens Create Centralized Protection Responsibility

The BFF holds refresh tokens for many users. The session store, backups, service permissions, and logs become high-value assets. Restrict access, secure connections and storage, manage keys/secrets, and maintain revocation procedures.

The BFF architecture pattern and its boundaries against malicious JavaScript are analyzed in [RFC 10017](https://www.ietf.org/ietf-ftp/rfc/rfc10017.html).

## 4. Cookies Must Be Designed for Their Exact Purpose

Example application session cookie:

```http
Set-Cookie: __Host-app-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Strict
```

Key attributes:

| Attribute | Effect | What Not to Assume |
|---|---|---|
| Secure | Restricts sending cookie to HTTPS | Does not prevent XSS or all CSRF paths |
| HttpOnly | Prevents JavaScript from reading directly via cookie APIs | Does not stop the browser from sending the cookie when scripts call endpoints |
| SameSite | Controls cookie sending in cross-site contexts | Not equivalent to business origin checks |
| No Domain attribute | Host-only cookie | Not a reason to omit CSRF checks |
| `__Host-` prefix | Requires Secure, Path=/, and no Domain | Does not authenticate users or authorize resources |

`SameSite=Lax` allows certain top-level safe-method navigations from other sites; `Strict` is more restrictive and can affect navigation flows. `None` permits cross-site contexts and requires `Secure` in modern browsers. See [MDN Set-Cookie documentation](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie).

Choose values based on actual flows, not habit:

- Application session cookies should have the narrowest scope meeting requirements.
- Correlation cookies for OIDC/SAML callbacks may have different lifecycles and needs than the primary session cookie.
- Callbacks via top-level GET vs. form POST can experience different SameSite behavior.
- When using Strict, verify login/callback transactions and intermediate redirects.
- Do not flip all cookies to None simply because a silent SSO feature is restricted by browsers.

Never open `Domain=.example.test` so "all apps share login." SSO should happen via Keycloak and designed protocols; broad application cookie sharing expands the trust surface across subdomains.

Cookie expiration also does not substitute for server-side session expiration. Sessions require idle timeouts, absolute timeouts, rotation after authentication, and proper termination/revocation mechanisms.

## 5. CORS Controls Browser Cross-Origin Interaction, Not API Permissions

When JavaScript from `https://app.example.test` calls `https://api.example.test`, the browser enforces CORS rules. The server can return headers specifying permitted origins, methods, and headers.

A CORS policy does not prove a request came from an authorized user. Non-browser clients can send requests unbound by browser CORS enforcement; APIs must still authenticate and authorize.

A form POST or simple request not requiring preflight can still reach the server even when script on an attacking origin cannot read the response. Hence, blocking response reads does not equate to blocking business side effects. See [OWASP CORS Security](https://cheatsheetseries.owasp.org/cheatsheets/CORS_Security_Cheat_Sheet.html).

### 5.1. Allow Only Exact Necessary Origins

Example policy for an SPA sending bearer access tokens to an API:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Authorization, Content-Type
Vary: Origin
```

This illustrates response headers, not a universal setting for every endpoint. The server must validate the origin against an allowlist before responding; never reflect arbitrary `Origin` values and treat that as access control.

Never check origins via substrings like "contains example.test." Match configured scheme, host, and port. An origin does not include the application's path.

### 5.2. Cross-Origin Cookies Require Explicit Credential Controls

If architecture genuinely requires a cross-origin frontend to call cookie-authenticated endpoints, fetch typically needs `credentials: 'include'`; the server must configure a specific origin and `Access-Control-Allow-Credentials: true` per contract.

Never combine credentialed CORS with `Access-Control-Allow-Origin: *` and expect browsers to allow reading responses. This rule is documented in [MDN CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS).

`Access-Control-Allow-Credentials: true` also does not force browsers to send cookies blocked by SameSite or third-party cookie policies. All control layers must satisfy their conditions.

### 5.3. Preflight Is Negotiation, Not a Login Step

Requests with an Authorization header or certain content types typically trigger an OPTIONS preflight. The CORS layer must handle OPTIONS per policy; preflights should not be redirected to the Keycloak login page.

Allowing preflight does not mean permitting the business request. The actual request must still pass authentication, CSRF if needed, and authorization. Never fix CORS errors by stripping API security middleware or opening every method and header.

## 6. CSRF Arises When the Browser Automatically Attaches Credentials for Actions

Suppose a malicious website causes a logged-in user's browser to send a POST to a cookie-authenticated API. If the server checks only that the cookie is valid and executes the action, the request can succeed even though the user never intentionally triggered it.

```mermaid
sequenceDiagram
    actor User as Logged-in user
    participant Evil as Attacker-controlled site
    participant Browser as Browser
    participant App as Cookie-based application
    User->>Evil: Visit malicious page
    Evil->>Browser: Trigger request to application
    Browser->>App: Request + cookie if eligible
    Note over App: Checking only the cookie cannot verify legitimate intent
    App-->>Browser: Side effect may occur even if response cannot be read
```

A fitting mechanism for server-session apps is a synchronizer CSRF token: the server creates a session-bound token; the frontend sends it per framework convention; the server verifies it before state-changing operations.

Alternative options such as signed double-submit cookies, custom headers paired with strict cross-origin policies, or Fetch Metadata must be applied under valid conditions. Never build a naive double-submit scheme comparing two values without considering cookie injection from another subdomain.

OWASP details these mechanisms and SameSite limitations in the [CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

Application principles:

- Protect all state-changing operations, including password changes, order creation, email updates, and local logout per contract.
- Never mutate data via GET solely for "convenience."
- Check Origin/Referer or Fetch Metadata per policy, with explicit behavior when headers are absent.
- Verify actual content types; never treat a JSON string sent inside `text/plain` as a valid JSON request.
- Never let an arbitrary URL parameter trick the frontend into triggering sensitive actions even with a valid CSRF token.

OIDC state/nonce protect parts of the login transaction; they do not automatically serve as CSRF tokens for every post-login business request. Nor does PKCE replace CSRF protection on a cookie-authenticated API.

## 7. Two Integration Patterns Requiring Different Controls

### 7.1. SPA Holding Tokens in Memory, Calling APIs via Header

```javascript
const response = await fetch('https://api.example.test/orders', {
  method: 'GET',
  credentials: 'omit',
  headers: {
    'Authorization': `Bearer ${accessTokenForOrdersApi}`,
    'Accept': 'application/json'
  }
});
```

This example intentionally avoids using cookies to authenticate the API. The access token must carry the right audience and remain valid; the API still verifies token, scopes/roles, and data permissions.

If an API accepts only bearer tokens explicitly attached by script, cross-origin sites normally lack that token to make forged calls. However, XSS and token-theft risks remain, and modifying the API to accept fallback cookies can open new CSRF paths.

`keycloak-js` documentation explains that access and refresh tokens are kept in memory and recommends against persisting those tokens durably. See [Keycloak JavaScript adapter](https://www.keycloak.org/securing-apps/javascript-adapter).

Design failed refreshes, page reloads, and SSO around browser capabilities. Never add localStorage solely to avoid handling login state without assessing durable credential-storage risks.

### 7.2. BFF Holding Tokens on Server, Browser Sending Cookie and CSRF Token

```javascript
await fetch('/bff/orders', {
  method: 'POST',
  credentials: 'same-origin',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': csrfTokenForCurrentSession
  },
  body: JSON.stringify({ productId: 'p-101', quantity: 1 })
});
```

The BFF validates the session, checks CSRF and request inputs, retrieves the session's access token, and calls the configured API. The frontend must not receive the refresh token through a side endpoint to "handle when needed."

A same-origin frontend/BFF pattern can reduce flows requiring CORS, yet does not eliminate CSRF or XSS. The BFF must also constrain proxy destinations so tokens are never sent to caller-specified URLs.

Code snippets only illustrate request shape, not complete implementations. Never use an assumed `csrfTokenForCurrentSession` string unless the server has a corresponding issuance, binding, and verification mechanism.

## 8. Distinguishing Settings Across Keycloak, Application, and API

| Configuration Location | Primary Responsibility |
|---|---|
| Keycloak client | Redirect URIs, client-related Web Origins, OIDC flows, and client authentication |
| Keycloak server/realm | SSO sessions, server-managed cookie/protocol policies, timeouts |
| Web app/BFF | Application session cookies, CSRF, callback correlation, token and session stores |
| API | API CORS, access token validation, scopes/roles, resource authorization |
| Reverse proxy/CDN | HTTPS, host/forwarded headers, caching, and preserving security headers |

Adding an origin in Keycloak does not configure CORS on an application-operated API. Likewise, adding a callback URL to Valid Redirect URIs does not authorize that origin to call every API.

Top-level navigation to a login page does not work like cross-origin `fetch`. If an API request gets redirected to login HTML and the browser reports a CORS error, inspect the API/session contract rather than opening wildcards to let `fetch` load the Keycloak screen.

Silent `check-sso` or Session Status iframe features can be restricted when browsers block third-party cookies. Design fallback behavior and test on target browsers; never treat broad cookie sharing or disabling browser protections as an integration fix.

## 9. Selecting Architecture by Assets and Residual Risks

| Priority / Constraint | Direction to Consider | Areas Still Requiring Protection |
|---|---|---|
| Minimize OAuth token exposure to JavaScript | BFF/server holds tokens, browser holds opaque session ID | CSRF, XSS abusing the session, token store, and proxying |
| Pure browser app without suitable backend | Public client, Code + PKCE, in-memory tokens per library | XSS, refresh, CORS, and API validation |
| Multiple subdomains with unequal trust | Deliberate origin/site separation and cookie scoping | Same-site requests, cookie injection, CORS allowlist |
| Highly sensitive workflows | Add step-up re-authentication/approval, narrow scopes, and resource controls | Never rely solely on where tokens are stored |
| Users on shared machines | Limit persistence, explicit logout, and short timeouts | Cached data, browser sessions, and local user permissions |

No single slogan like "cookies are safe, localStorage is unsafe" describes an entire system. Yet implementation simplicity is not a justification for ignoring library token-storage guidance or expanding credential exposure.

A decision record might state clearly:

```text
Assets: refresh tokens and order data.
Primary threats: malicious scripts, cross-site requests, untrusted subdomains.
Architecture: BFF same-origin with frontend.
Browser credential: host-only HttpOnly cookie holding session ID.
CSRF: session-bound framework mechanism + request origin validation.
OAuth tokens: protected server store, never returned to frontend.
Residual risk: XSS can still abuse the active session; server needs centralized protection.
```

This is a design documentation template, not Keycloak's default setup.

## 10. Verifying with Real Browsers and Requests

The table below lists proposed verification criteria; this lesson has not tested a specific deployment.

| Scenario | Expected Result |
|---|---|
| Permitted origin calls API | CORS responds properly and API proceeds with auth/authz |
| Disallowed origin | Browser blocked from reading response per policy; server still blocks unauthorized actions |
| Cross-site form POST to cookie endpoint | Blocked by CSRF defense unless valid |
| Same-site subdomain with different origin | Not automatically treated as trusted frontend |
| Credentialed request with wildcard origin | Not accepted as a valid cookie-flow configuration |
| OPTIONS preflight | Handled per CORS policy without creating sessions or bypassing real request checks |
| JavaScript attempts reading session cookie | HttpOnly prevents direct session cookie exposure |
| Simulated XSS in test environment | Recognizes residual session-abuse risk without falsely claiming HttpOnly solved XSS |
| OIDC/SAML callbacks across required redirect modes | Proper transaction correlation without weakening checks to function |
| Browser blocks third-party cookies | Designed limitation/fallback behavior triggers |
| Logout followed by reuse of old session ID | Server session is no longer usable per policy |
| Wrong-audience token or ID token sent to API | Rejected even when CORS permits the origin |

When debugging failures, pinpoint which layer made the decision: did the browser store/send the cookie, did preflight pass, could the response be read, was the credential valid, and did business permissions suffice? A CORS error in the console does not prove the server never received the request; nor does it prove the credential was valid.

Threat modeling is useful when it links every choice to a concrete attack path. Cookies govern how the browser carries sessions, CORS bounds cross-origin script interactions, CSRF protects action intent in auto-credentialed flows, and token storage architecture governs browser vs. server exposure. Those layers must work alongside API authentication and authorization to protect real data.