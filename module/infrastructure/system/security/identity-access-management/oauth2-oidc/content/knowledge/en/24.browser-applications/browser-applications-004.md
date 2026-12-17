# XSS and the Limits of All Browser-Side Token Storage Mechanisms

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, we distinguish OAuth 2.0 used for authorization from OpenID Connect (OIDC) used for authentication, and then explore authorization codes, PKCE, scopes, access tokens, ID tokens, session management, consent, refresh, and revocation. This lesson focuses on Cross-Site Scripting (XSS) risks for browser-based applications and the limitations of client-side token storage approaches.

These principles apply across all languages, frameworks, and platforms. A critical rule is that once untrusted JavaScript executes within an application's origin, it can usually interact with the data and permissions available to that application. No JavaScript storage location provides absolute protection for tokens against a compromised origin with code execution.

## What Is XSS and Why Does It Affect OAuth/OIDC?

XSS occurs when an application includes untrusted data in a page in a way that causes the browser to interpret that data as executable code. An attacker can cause JavaScript to run inside the application's legitimate origin. The browser then grants the malicious code the same origin privileges as the application's own code: the script can read data accessible to JavaScript, manipulate the UI, and issue requests in the user's context.

Three common types of XSS:

- **Reflected XSS:** malicious data in a request is immediately echoed into the page without safe handling, such as search queries or error messages.
- **Stored XSS:** malicious data is persisted in the system and later displayed to other users, such as comments, display names, or support content.
- **DOM-based XSS:** client-side JavaScript reads data from an untrusted source such as a URL fragment, query string, or `postMessage`, and passes it into a dangerous DOM sink.

In OAuth/OIDC applications, XSS can expose access tokens, refresh tokens, session information, user data, or login transaction codes. Even when a token cannot be read directly, malicious code can invoke application functions or send API requests within the current session. Therefore, merely blocking raw token extraction does not necessarily prevent unauthorized actions.

A bearer access token can be used by any party holding it within its granted permissions and lifetime. A refresh token is typically even more sensitive because it can be used to obtain new access tokens. An ID token contains authentication claims meant for the OIDC client; ID tokens must not be used to call APIs, yet leaking an ID token can still disclose claims and aid impersonation if the application mishandles login flows. Session cookies can also be abused to act on the user's behalf.

## What Can XSS Do with Tokens and Sessions?

When a malicious script executes within the application's origin, impacts can include:

1. Reading tokens from `localStorage`, `sessionStorage`, IndexedDB, JavaScript variables, application state, or the DOM if the application places tokens there.
2. Reading in-memory access tokens if held within the same JavaScript context or exposed via callable APIs.
3. Sending API requests using stolen tokens, or calling application functions that already use the token without needing to exfiltrate it.
4. Reading personal data displayed on screen or fetched by the application, altering page content, and tricking the user into entering further information.
5. Using refresh tokens or session cookies, if accessible or usable, to maintain prolonged access or perform actions within the active session.

XSS may run only briefly, yet that is enough to steal data or perform actions. Removing the malicious script from the page afterward does not revoke tokens that were already copied. You must remediate the XSS flaw and assess/revoke any credentials or sessions that may have been affected.

## Comparing Browser Token Storage Approaches

Each storage option differs in persistence, JavaScript readability, and convenience. The following table assumes the application and script share the same origin; malicious extensions, device malware, compromised browsers, or users with profile access introduce additional risks beyond XSS.

| Storage Method | Advantages | Limitations Under XSS | Prudent Usage |
|---|---|---|---|
| Variables in JavaScript memory | Does not persist automatically once the page or context is destroyed; reduces durable storage time. | Same-context scripts can read variables or call APIs using the token. XSS can still send requests as the user. | Keep access tokens only as long as needed; limit references and clear on logout/session expiry. |
| `sessionStorage` | Typically lives for the tab's lifecycle and is isolated by origin and browsing context. | Same-origin JavaScript in that tab can read it; XSS in that tab can steal tokens. | Do not treat as a secret vault; avoid storing long-lived refresh tokens. |
| `localStorage` | Easy to use and persists across page reloads, suited for non-sensitive persistent data. | Same-origin JavaScript can read it; XSS can extract and exfiltrate tokens. Data persists after closing the tab. | Avoid storing access tokens and refresh tokens; store only non-sensitive data. |
| IndexedDB | Stores structured data and larger volumes than Web Storage. | Same-origin JavaScript can access the database; XSS can read sensitive data if tokens are stored there. | Do not treat IndexedDB as a safe zone for tokens against XSS. |
| `HttpOnly` Cookie | Regular JavaScript cannot read cookie values; `Secure` restricts transmission to HTTPS. | The browser automatically attaches matching cookies to requests; XSS can still call endpoints using the cookie session and perform actions. Cookies can suffer CSRF if poorly designed. | Use for session cookies with `HttpOnly`, `Secure`, appropriate `SameSite`, reasonable lifetimes, and CSRF controls. |
| Web Worker holding token in memory | Separates tokens from main-thread variables and restricts messaging APIs. | Not a strong security boundary. XSS can invoke exposed worker messages/APIs or ask the worker to act on its behalf. | Treat only as an exposure-reduction measure; keep worker APIs minimal and avoid returning raw tokens unnecessarily. |
| Backend for Frontend (BFF) holding tokens | OAuth tokens stay on the backend; the browser holds only a session cookie. JavaScript never receives access/refresh tokens. | XSS can still send requests through the BFF in the user's session and perform permitted actions. Automatic cookie transmission creates CSRF risk. | Combine secure cookies, CSRF protection, server-side authorization checks, session limits, and re-authentication for sensitive actions. |

Do not choose a storage location based solely on whether data survives a page reload. Simultaneously consider JavaScript readability, automatic browser transmission, persistence duration, XSS impact, and user experience requirements.

## Common Token Management Patterns

### Keeping Access Tokens in Memory

An SPA can keep access tokens in application memory and send them in the `Authorization` header when calling APIs. This avoids writing tokens to persistent stores like Web Storage and generally shortens how long tokens remain on the device. Upon page reload, the application may need to re-run the token issuance flow or restore the session via another mechanism.

Keeping tokens in memory does not stop XSS. Malicious scripts can read state if reachable, intercept data flows, invoke API functions, or send requests through the application. Designing code to minimize token references can make direct extraction harder, but it cannot prevent actions within an active session.

Never place tokens in HTML attributes, DOM data attributes, URLs, fragments, query strings, browser history, error messages, or logs. Never broadcast tokens via global events or `postMessage` without a clear need and strict validation of origin, source, and received data.

### Using `HttpOnly` Session Cookies

An `HttpOnly` cookie prevents JavaScript from reading its value via standard browser APIs. A `Secure` cookie is sent only over HTTPS. `SameSite` restricts cookies from being sent in certain cross-site contexts. These attributes reduce several cookie theft and transmission paths, but do not stop XSS from making same-origin requests: the browser still attaches matching cookies when a script calls endpoints.

Because cookies are automatically sent by the browser, the application must evaluate CSRF. Use appropriate `SameSite`, anti-CSRF tokens, or `Origin`/`Referer` checks depending on the architecture and request type. Do not rely on CORS as a substitute for CSRF defense; CORS primarily controls whether JavaScript at another origin can read responses, not request authentication for endpoints.

Session cookies should have the narrowest possible `Domain` and `Path` scope, an appropriate lifetime, a secure name prefix where applicable, and be rotated after events such as login or privilege elevation. The server must be able to invalidate sessions upon logout or incident detection.

### Using a Backend for Frontend (BFF)

With a BFF, the backend executes the Authorization Code Flow with the authorization server and retains access tokens/refresh tokens on the server side. The browser receives only an application session cookie. When the SPA calls the BFF, the backend resolves the session, calls necessary APIs using the server-held tokens, and returns appropriate data to the browser.

This model avoids exposing OAuth tokens to browser JavaScript, reducing the risk of direct token theft via XSS. However, XSS can still manipulate the UI and issue requests to the BFF using the active session cookie. Consequently, a BFF requires:

- Session cookies with `HttpOnly`, `Secure`, appropriate `SameSite`, and reasonable lifetimes.
- CSRF defenses for state-changing requests.
- Backend permission checks and input validation for every action; never assume requests come from an untampered UI.
- Scoped and audience-restricted backend tokens, alongside protection for tokens in server-side memory, caches, and logs.
- Session termination and token revocation on logout, suspected hijacking, or expiration.
- Re-authentication or additional confirmation steps for high-impact actions where appropriate.

A BFF shifts the location of the OAuth client: the backend is the client communicating with the authorization server and can be a confidential client if it protects its credentials. The SPA is strictly the UI calling the BFF.

## Multi-Layered XSS Prevention

No single header or library eliminates all XSS. Defense must start with how data is handled and continue through browser configuration, frontend supply chain, and operational processes.

### Context-Aware Data Handling

- Encode output precisely for HTML, attribute, URL, CSS, or JavaScript contexts. Do not use one generic encoding function everywhere.
- Prefer node-creation and text-assignment APIs such as `textContent` when displaying plain text. Avoid passing untrusted data into DOM sinks that interpret HTML or code, such as `innerHTML`, `outerHTML`, `document.write`, `eval`, or string-to-code constructors.
- When user-generated HTML must be rendered, use a well-maintained HTML sanitizer configured with a minimal allowlist. Encoding and sanitization solve different contexts and are not interchangeable.
- Validate URLs before placing them in navigation attributes or resource loaders. Allow only required schemes and destinations; do not concatenate URLs from untrusted data.
- Avoid string concatenation to construct inline scripts, event handlers, or CSS. Use safe framework bindings/templates and understand which APIs bypass default escaping.

### Content Security Policy and Browser Mechanisms

Content Security Policy (CSP) lets you restrict script sources, connections, frames, and resources. A strict CSP can use nonces or hashes for allowed scripts, tighten `script-src`, set `object-src 'none'`, `base-uri 'self'`, and restrict framing via `frame-ancestors`. Actual configuration must match the resources used by the application; avoid relaxing policies with broad wildcards or options that weaken enforcement such as uncontrolled inline scripts.

Deploy CSP in report-only mode first to discover legitimate blocked sources, then switch to enforcement mode. Monitor reports to detect violations and adjust policies carefully. CSP reduces exploitability for certain flaws but is not a substitute for fixing XSS bugs; allowed scripts or compromised same-origin endpoints can still be abused.

Additional measures:

- Use Subresource Integrity (SRI) for static resources loaded from external sources when appropriate, allowing the browser to verify content against an expected hash.
- Consider Trusted Types in supported browsers to guard data entering sensitive DOM sinks.
- Restrict third-party scripts on OAuth/OIDC callback pages and pages accessing sensitive data.
- Update libraries, audit dependencies, and control the build/release pipeline to reduce the risk of malicious code entering the bundle.
- Use an appropriate `Referrer-Policy` and keep tokens out of URLs. Limit third-party content that could receive referrers or navigation parameters.

### Protecting OAuth/OIDC Transactions

Authorization Code with PKCE protects codes from being exchanged by parties without `code_verifier`, but does not stop same-origin XSS from stealing the verifier or using tokens after exchange. Applications still need to:

- Generate a fresh `state`, `code_verifier`, and OIDC `nonce` per transaction; validate `state` before exchanging the code and `nonce` in the ID token.
- Register exact redirect URIs, prevent open redirects, and never log authorization codes.
- Use `S256`, least-privilege scopes, appropriate audiences, and short access token lifetimes as needed.
- Protect refresh tokens with rotation and reuse detection if supported by the authorization server; maintain revocation procedures for suspected token exposure.
- Validate access tokens at the resource server and ID tokens at the OIDC client according to each token's intended purpose.

## Responding When XSS May Have Exposed Tokens

When XSS is detected or unauthorized script execution is suspected, address both the XSS root cause and potentially impacted credentials:

1. Isolate or disable the injection point, remove malicious content, and fix input/output handling flaws. Temporarily suspend affected features if necessary to protect additional users.
2. Identify token types, users, clients, scopes, audiences, timestamps, and sessions that may have been accessed. Never record raw tokens in tickets or investigation logs.
3. Revoke affected refresh tokens or grants; terminate application sessions and require re-authentication where session hijacking is possible.
4. Assess issued access tokens. For self-contained JWTs, revoking at the authorization server does not automatically make resource servers reject them immediately; apply denylists, introspection, revocation events, or wait for expiration per policy.
5. Review API and login activity during the potentially impacted window; determine what data was read or what actions were executed.
6. Check for token copies in logs, telemetry, crash reports, and support systems; purge or restrict access per data retention procedures.
7. Deploy the fix, run XSS regression tests, and confirm old sessions/tokens are rejected before restoring access.

Changing a password does not automatically invalidate all access tokens or session cookies. Likewise, deleting tokens from `localStorage` on one device does not revoke copies already exfiltrated. Apply appropriate revocation and session termination mechanisms for each credential type.

## Example Architecture Selection for an Order Management App

An SPA displays a list of orders and lets users update order statuses. If the SPA keeps the access token in `localStorage`, an XSS flaw on the page can read the token and send it elsewhere. Moving the token to an in-memory variable eliminates persistent storage, but XSS can still call the API from the page and act as the user.

Moving to a BFF keeps the access token on the backend while the browser holds only an `HttpOnly` session cookie. Malicious scripts cannot read the cookie via JavaScript and cannot see the backend's access token. Still, XSS can send order-update requests to the BFF because the browser attaches the cookie automatically. The BFF must check permissions, defend against CSRF, and may require re-confirmation for sensitive operations. In both architectures, fixing XSS remains mandatory.

## Design and Testing Checklist

- Clearly classify which data are access tokens, refresh tokens, ID tokens, session cookies, and transaction info; do not lump them into a single credential category.
- Document where tokens are stored, who can read them, how long they live, when they are cleared, and how they are revoked.
- Do not store tokens in `localStorage`, `sessionStorage`, IndexedDB, the DOM, or URLs under the assumption that they are safe from XSS.
- If using cookies, enable `HttpOnly`, `Secure`, appropriate `SameSite`, and implement CSRF defenses.
- If using a BFF, keep OAuth tokens server-side, check permissions at the backend, and restrict which endpoints browser sessions can call.
- Apply contextual output encoding, avoid dangerous DOM sinks, sanitize user-generated HTML, and validate URLs.
- Deploy a strict CSP, SRI, Trusted Types, or additional controls as appropriate; monitor CSP violations.
- Test reflected, stored, and DOM-based XSS; test both token exfiltration and in-session API invocation.
- Test logout, refresh token revocation, session invalidation, and resource server behavior with revoked access tokens.
- Audit third-party scripts, dependencies, logs, telemetry, crash reports, and frontend release pipelines.

No browser-side token storage choice makes an application with XSS secure. Minimize sensitive data accessible to JavaScript, consider a BFF when OAuth tokens must be shielded from the frontend, and build layered defenses to prevent unauthorized script execution in the origin and limit what any script can do.