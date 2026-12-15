# Using Local Storage Without Considering XSS

Storing access tokens or refresh tokens in `localStorage` seems convenient because an application can read the token back after a page reload. However, `localStorage` is directly accessible to JavaScript of the same origin. If the application has a Cross-Site Scripting (XSS) vulnerability, malicious code running in that origin can read and exfiltrate the tokens. An attacker can then use those tokens as Bearer credentials until they expire, are revoked, or are blocked by additional binding mechanisms.

This lesson belongs to the **Common Errors** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It explains the risks of storing tokens in browser storage, how to choose an appropriate BFF or SPA model, the role of `HttpOnly`, `Secure`, and `SameSite` cookies, XSS/CSRF defenses, refresh token lifecycles, and how to test storage architectures.

## 1. Where Does the Problem Lie?

`localStorage` is a per-origin key/value store. JavaScript running on the page can call `localStorage.getItem()` to read data. This works well for non-sensitive UI data, but makes `localStorage` unsuitable for holding access-granting secrets such as access tokens or refresh tokens when the application faces XSS risk.

An XSS bug can arise from:

- Rendering untrusted HTML via `innerHTML` or similar APIs without proper sanitization.
- Displaying user-supplied content without context-aware output encoding.
- Using templates or frameworks in ways that bypass default escaping mechanisms.
- Compromised third-party libraries, tag managers, analytics, or dependencies.
- Admin pages, support pages, or less-tested sub-routes sharing the same origin as the main application.

If malicious script executes in the application's origin, the Same-Origin Policy does not prevent that script from reading `localStorage` of that same origin. An attacker does not need to break TLS encryption or forge a JWT signature; they only need to get the browser to execute JavaScript under the page's authority.

## 2. Attack Chain: XSS Leading to Token Theft

A common scenario:

1. The user logs in and receives an access token and refresh token.
2. The SPA saves the tokens into `localStorage` for reuse after page reloads.
3. The application renders untrusted content and has an XSS vulnerability.
4. An attacker causes JavaScript code to run in the application's origin.
5. The script reads the tokens from `localStorage` and sends them to an attacker-controlled server.
6. The attacker replays the tokens to call APIs from a different device or network.

~~~mermaid
flowchart TD
    A["User logs in"] --> B["SPA receives access/refresh token"]
    B --> C["Tokens stored in localStorage"]
    D["Untrusted data enters DOM"] --> E["XSS vulnerability"]
    E --> F["Malicious JavaScript runs same-origin"]
    C --> F
    F --> G["Reads tokens and exfiltrates them"]
    G --> H["Attacker replays Bearer token"]
    H --> I["API may accept until token expires or is revoked"]
~~~

The token can still have a valid signature, issuer, audience, and timestamp. Therefore, the Resource Server cannot rely solely on standard JWT checks to know the token was stolen. This is why it is necessary to reduce token readability, limit lifetimes, support revocation, and monitor anomalous usage.

## 3. What Does `localStorage` Actually Protect?

| Property | `localStorage` |
| --- | --- |
| Access scope | Same-origin JavaScript can read/write |
| Persistence | Typically persists across browser closes/reopens until cleared |
| Automatically sent in HTTP requests | No; applications usually attach tokens manually to headers |
| Protection against same-origin XSS | No |
| Built-in encryption protection | No built-in secret encryption mechanism |
| Prevents token replay if copied | No |

Encrypting tokens before writing them to `localStorage` usually does not solve the problem if the decryption key also resides in JavaScript or is accessible from the same origin. When XSS runs in the same context, the script can invoke the same decryption function or read the key used by the application.

`sessionStorage` and IndexedDB are also not safe places to store secrets against XSS. They have different lifecycles and APIs, yet same-origin JavaScript can still access their data. Moving tokens from `localStorage` to `sessionStorage` can shorten persistence after closing a tab, but does not eliminate a malicious script's ability to read tokens while the page is active.

## 4. Comparing Token Storage Options

| Model | Advantages | Risks / Limitations |
| --- | --- | --- |
| Access token in memory | Does not persist across page reloads; reduces persistent storage | XSS can still read or use the token while the application is running |
| Access/refresh token in `localStorage` | Easy to restore sessions after reload | Same-origin JavaScript and XSS can read tokens; tokens persist long-term |
| Token in `sessionStorage` | Data scoped to tab/session | Same-origin JavaScript can still read it; does not stop XSS |
| Token in IndexedDB | Supports structured data and async APIs | Still accessible by same-origin JavaScript |
| Token in `HttpOnly` cookie | JavaScript cannot read cookie directly | Browser sends cookies automatically; needs CSRF defense; XSS can still issue same-origin requests |
| BFF holding OAuth tokens server-side | Browser holds only a session cookie; access/refresh tokens never enter JavaScript | Requires operating backend sessions, CSRF protection, and server-side token management |

For web applications with a backend, **Backend-for-Frontend (BFF)** is typically the right choice to keep access tokens and refresh tokens out of browser JavaScript. The browser receives only a session cookie with security attributes; the BFF calls Resource Servers using tokens stored server-side.

For pure SPAs without a dedicated backend, keeping access tokens only in memory can reduce long-term persistence risk compared to `localStorage`, though it does not shield tokens from active XSS. Combine Authorization Code Flow with PKCE, XSS prevention, short token lifetimes, and carefully designed refresh mechanisms.

## 5. Recommended Model: BFF Keeping Tokens Server-Side

In the BFF model:

1. The browser redirects the user to the Authorization Server to log in.
2. The Authorization Server returns the authorization code to the BFF callback.
3. The BFF exchanges the code for tokens via a back channel, validates the response, and stores tokens in a server-side session/token store.
4. The browser receives only a random session cookie containing no access token or refresh token.
5. The browser calls the BFF; the BFF authenticates the session, checks CSRF, and calls the Resource Server using the access token.
6. When the access token expires, the BFF uses the server-side refresh token according to rotation policy.

~~~mermaid
sequenceDiagram
    participant Browser
    participant BFF
    participant AS as Authorization Server
    participant API as Resource Server
    Browser->>BFF: Start login
    BFF->>AS: Authorization Code + PKCE
    AS-->>BFF: Authorization code via callback
    BFF->>AS: Exchange code via HTTPS back channel
    AS-->>BFF: Access token + Refresh token
    BFF-->>Browser: HttpOnly, Secure session cookie
    Browser->>BFF: Request + session cookie + CSRF proof
    BFF->>BFF: Verify session and CSRF
    BFF->>API: Request + Bearer access token
    API-->>BFF: API response
    BFF-->>Browser: Application response
~~~

The primary benefit is that OAuth tokens are never placed in storage readable by browser JavaScript. The BFF must still protect session cookies, endpoints, CSRF, and the server-side token store. If XSS occurs, malicious scripts can still perform actions through the logged-in browser session, but extracting raw tokens for independent use on another device becomes much harder.

## 6. Configuring Session Cookies Properly

For a BFF session cookie, an illustrative configuration:

~~~http
Set-Cookie: __Host-app_session=<opaque-random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Meaning:

- `HttpOnly`: JavaScript cannot read the cookie via `document.cookie`.
- `Secure`: the browser sends the cookie only over HTTPS connections.
- `SameSite=Lax`: reduces automatic cookie transmission on certain cross-site requests; choose `Strict`/`Lax`/`None` based on login and integration flows.
- `Path=/`: the cookie is valid across the entire host.
- `__Host-` prefix: browsers require the cookie to have `Secure`, `Path=/`, and no `Domain` attribute, helping bind the cookie to the origin host.

Do not place access tokens or refresh tokens directly into a cookie simply because the cookie is `HttpOnly`. Prefer a cookie holding a random, unpredictable session ID; the BFF maps the session ID to tokens server-side. Session IDs should be rotated after login or significant privilege changes, with idle timeouts and absolute timeouts.

If cross-site cookies are unavoidable, `SameSite=None; Secure` is typically required; carefully evaluate CSRF, CORS, third-party cookie restrictions, and browser policies. `SameSite` is a defense layer, not a standalone CSRF control.

## 7. Cookies and CSRF: Protecting Against XSS Does Not Mean Ignoring CSRF

Unlike Bearer tokens manually attached by JavaScript to the `Authorization` header, cookies are sent automatically by browsers according to domain/path/samesite rules. Thus, cookie sessions can introduce a Cross-Site Request Forgery (CSRF) surface.

Measures to combine:

1. Use session-bound anti-CSRF tokens or properly implemented double-submit cookie mechanisms.
2. Validate `Origin` and/or `Referer` on state-changing requests where appropriate.
3. Use `SameSite=Lax` or `Strict` if the flow permits; use `None` only when cross-site behavior is genuinely required.
4. Never use GET for state-changing actions.
5. Configure CORS with an explicit origin allowlist; never reflect arbitrary origins when credentials are enabled.
6. Verify the CSRF token at the BFF before calling Resource Servers for sensitive operations.

**CORS does not replace CSRF protection.** CORS primarily controls whether JavaScript can read cross-origin responses; certain cross-site requests can still be sent without JavaScript reading the response. `SameSite` also does not stop same-origin XSS scripts from making valid requests.

## 8. If an SPA Calls APIs Directly

Not every system can deploy a BFF immediately. For public-client SPAs:

- Use OAuth 2.0 Authorization Code Flow with PKCE (`S256`); never use the Implicit Flow for new applications.
- Verify `state`, `nonce` when required by the flow, issuer, and exact redirect URI.
- Keep access tokens in memory if possible; do not store long-lived refresh tokens in `localStorage`.
- If the Authorization Server permits issuing refresh tokens to browser public clients, enforce rotation, reuse detection, lifetime caps, and client binding per policy; understand that refresh tokens can still be used by XSS while scripts are executing.
- Consider DPoP or sender-constrained tokens if supported by the Authorization Server and Resource Server, but do not treat them as an XSS elimination mechanism.
- Use HTTPS for every endpoint, and never place tokens in URLs, query strings, fragments, logs, or analytics.
- On reload, if there is no session cookie or secure token-issuance mechanism, require the user to re-authenticate rather than persisting long-lived secrets in browser storage.

Example calling an API when the access token is kept only in memory:

~~~javascript
let accessToken = null;

export function setAccessToken(token) {
  accessToken = token;
}

export async function loadProfile() {
  if (!accessToken) {
    throw new Error("No active access token");
  }

  const response = await fetch("/api/profile", {
    headers: {
      Authorization: "Bearer " + accessToken
    }
  });

  if (!response.ok) {
    throw new Error("Profile request failed: " + response.status);
  }

  return response.json();
}
~~~

This example only illustrates keeping the access token in memory. It **does not** protect the token from XSS: malicious scripts can invoke application APIs, read state via integration paths, or abuse permissions of the active session. Combine XSS prevention with appropriate token lifecycles.

With a BFF, the frontend never receives tokens:

~~~javascript
export async function loadProfile(csrfToken) {
  const response = await fetch("/bff/profile", {
    method: "GET",
    credentials: "same-origin",
    headers: {
      "Accept": "application/json",
      "X-CSRF-Token": csrfToken
    }
  });

  if (!response.ok) {
    throw new Error("Profile request failed: " + response.status);
  }

  return response.json();
}
~~~

For non-state-changing GET requests, a CSRF token may be optional depending on policy; the example above illustrates passing the token when required by the BFF. POST/PUT/PATCH/DELETE requests must validate CSRF per application contract. The browser sends the session cookie automatically; JavaScript neither needs nor can read `HttpOnly` cookies.

## 9. Preventing XSS at the Application Layer

No storage choice replaces fixing XSS vulnerabilities. Apply defense in depth:

### Output Encoding and Sanitization

- Escape data appropriately for HTML, attribute, URL, JavaScript, or CSS contexts.
- Rely on framework auto-escaping; avoid raw HTML rendering APIs when unnecessary.
- If user-supplied rich text/HTML must be allowed, use a maintained sanitizer configured with a strict allowlist.
- Avoid string concatenation to construct HTML or scripts.
- Never pass untrusted data into `innerHTML`, `outerHTML`, `document.write`, inline event handlers, or dangerous DOM sinks.

### Content Security Policy (CSP)

CSP is a mitigation layer when injection bugs occur. Example policy to tailor to your application:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{per-response-random}'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; require-trusted-types-for 'script'; trusted-types app
~~~

Nonces must be random, unpredictable, and generated per response; attach the nonce only to authorized scripts. Never add `unsafe-inline` or `unsafe-eval` casually. `require-trusted-types-for 'script'` and `trusted-types` help mitigate DOM XSS on browsers implementing Trusted Types; include fallbacks and compatibility testing.

Deploy CSP first in Report-Only mode to collect violations, refine the allowlist, and then enforce. Report endpoints must filter sensitive data and prevent abuse.

### Managing Dependencies and Third-Party Scripts

- Minimize third-party scripts permitted to run in the application's origin.
- Self-host scripts when appropriate; pin versions and update dependencies systematically.
- Use Subresource Integrity (SRI) for static cross-origin resources where feasible.
- Control tag managers, analytics, chat widgets, and customer support scripts.
- Separate sensitive applications from origins hosting untrusted content when architecture allows.

## 10. Refresh Tokens, Logout, and Session Revocation

If an application keeps a refresh token in browser storage, an XSS payload can steal it to obtain new access tokens. Short-lived access tokens are insufficient if an exposed refresh token can continue to be used.

Apply:

- Refresh token rotation and reuse detection per token family.
- Absolute lifetime and idle lifetime limits.
- Binding refresh tokens to client/session and sender-constrained mechanisms where appropriate.
- Revoking refresh token families when compromise is suspected.
- Never logging tokens or sending them to browser consoles, error tracking, or analytics.
- On logout, clear browser-side state and instruct the BFF/Authorization Server to terminate the session or revoke tokens per policy.

Deleting a value from `localStorage` only removes the copy in the current browser; it does not invalidate copies already exfiltrated. If token exfiltration is suspected, revoke tokens/refresh families or sessions at the authoritative server, verify propagation, and address remaining valid access tokens. For self-contained JWTs, immediate revocation may require denylists, introspection, session/version checks, or short access token lifetimes.

## 11. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| `localStorage` is safe because it is same-origin | XSS running in that origin can read that storage |
| Moving tokens to `sessionStorage` eliminates XSS risk | Same-origin JavaScript can still read it while the tab is active |
| Encrypting tokens before storing is enough | If decryption code/keys are accessible from the same origin, XSS can invoke them |
| `HttpOnly` cookies eliminate XSS | Cookies cannot be read directly, but XSS can still issue requests using the active session |
| `SameSite` cookies eliminate all CSRF | Flows must be evaluated and combined with anti-CSRF/Origin validation |
| CORS blocks all cross-site requests | CORS does not stop all requests from being sent and does not replace CSRF defense |
| Short-lived access tokens make refresh tokens safe | Stolen refresh tokens can still maintain access |
| Logging out by clearing `localStorage` revokes tokens | Copies elsewhere can still work |
| CSP fixes all XSS | CSP is a secondary defense layer; injection and DOM sinks must still be fixed |

## 12. Security Testing for Storage Architectures

Testing must cover browser behavior, BFF, Authorization Server, and Resource Server. Use test-only mock tokens, never real credentials.

| Scenario | Expected Result |
| --- | --- |
| SPA login under memory-only design | No access/refresh tokens in `localStorage`, `sessionStorage`, or IndexedDB |
| Successful BFF login | Browser receives only a session cookie; tokens stay server-side |
| JavaScript calls `document.cookie` in BFF | Cannot read the `HttpOnly` session cookie |
| Browser sends request to BFF | Session cookie sent per `Secure`/`SameSite`/`Path`/host policy |
| State-changing request missing CSRF proof | BFF rejects |
| Request with disallowed `Origin` | BFF rejects per policy |
| XSS canary runs in test environment | Cannot read tokens from storage in non-browser-storage designs; CSP/sanitizer logs or blocks payload per policy |
| XSS canary calls BFF endpoint | Verifies real boundary: XSS can act within the session, requiring protection on sensitive actions and anomaly detection |
| Old refresh token reused after rotation | Authorization Server detects reuse and enforces token family policy |
| BFF logout | Server-side session invalidated; cookie cleared with matching attributes |
| Suspected token exfiltration | Revocation/containment verified at Authorization Server and Resource Server |
| CSP Report-Only receives violation | Report contains no tokens or sensitive data |

XSS tests should run against isolated fixtures and origins. Use canary payloads that never send real data out to the Internet; verify using a safe test signal. Never include real tokens in test payloads or reports.

## 13. Selection and Operations Checklist

- [ ] Assessed XSS across the entire origin, including admin pages and third-party scripts.
- [ ] Long-lived access/refresh tokens are not stored in `localStorage`.
- [ ] Preferred BFF when the application has a backend and must keep OAuth tokens out of JavaScript.
- [ ] If SPA calls APIs directly, uses Authorization Code + PKCE and limits tokens to memory where possible.
- [ ] Understood that memory-only storage still faces XSS risk while the app is running.
- [ ] When using cookies, enabled `HttpOnly`, `Secure`, `SameSite`, and proper host/path configuration.
- [ ] BFF enforces CSRF tokens or equivalent, verifies `Origin`, and avoids GET for mutations.
- [ ] CORS allows only necessary origins; credentials are never enabled with wildcard origins.
- [ ] Output encoding, sanitizers, CSP, and Trusted Types are applied where appropriate.
- [ ] Third-party scripts minimized, dependencies managed, and SRI used where feasible.
- [ ] Refresh tokens have rotation, reuse detection, lifetimes, and revocation policies.
- [ ] Logout invalidates server-side sessions/tokens per policy; clearing storage is only a client-side step.
- [ ] Logs, analytics, traces, and error reporting contain no tokens or Authorization headers.
- [ ] Integration tests cover XSS, CSRF, cookie attributes, refresh rotation, and logout.

## 14. Comprehensive Scenario

An SPA stores access tokens and refresh tokens in `localStorage` so users do not have to log in again after reloading. A profile page renders user-entered descriptions by assigning directly to `innerHTML`. An attacker submits content containing a script; when a support staff member opens the page, the script executes in the application's origin and reads the tokens.

Because the JWT signature remains valid, the API continues accepting the access token until it expires or is revoked. The attacker also holds the refresh token and can request new access tokens if the Authorization Server has not yet detected reuse or revoked the family.

Remediation approach:

1. Fix the DOM sink using proper output encoding or a sanitizer; add CSP and XSS testing.
2. Revoke the affected refresh token family and sessions; verify Resource Servers have received revocation state.
3. Assess issued access tokens, accessed API data, and compromise window.
4. Migrate architecture to a BFF if feasible; keep only `HttpOnly`, `Secure`, `SameSite` session cookies in the browser.
5. Add CSRF defense for the BFF and re-test mutation flows.
6. Add alerts for refresh token reuse, anomalous token usage, and sensitive access.

**Key takeaway:** `localStorage` is not a secret vault against same-origin JavaScript. Reducing token theft risk requires combining the right storage architecture, XSS prevention, CSRF defense for cookies, proper token lifetimes/rotation/revocation, and end-to-end testing from login to API calls.

## 15. Standard References

- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): modern OAuth 2.0 security guidance, including Authorization Code + PKCE and refresh token protection.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): roles of access tokens, refresh tokens, and authorization servers.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636.html): PKCE for public clients.
- [OWASP HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): security considerations for Web Storage and browser-side data.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): output encoding and XSS prevention.
- [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): cookies, `SameSite`, and CSRF defense.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session cookies, timeouts, rotation, and logout.
