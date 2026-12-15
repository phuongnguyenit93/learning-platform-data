# Risks of Storing Tokens in localStorage and sessionStorage

> **Module:** SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)  
> **Chapter:** Storage and Transport  
> **Scope:** Risks of storing bearer tokens in the browser and how to choose a storage mechanism; protocol-level web/JWT security knowledge independent of Java, Spring, or any specific framework.

A web application may store an access token or refresh token in **localStorage** or **sessionStorage** for subsequent requests. This is convenient because JavaScript can read the token, but that readability creates a major risk: any JavaScript running in the same origin as the application can read the token and exfiltrate it.

JWTs are commonly used as **bearer tokens**: anyone holding the token can attempt to use it at the corresponding resource server. If a token is stolen, an attacker does not need the user's password or the issuer's private signing key. They can replay the token until it expires, is revoked, or is blocked by a sender-binding mechanism.

What must be evaluated is not just which storage API holds the token. You must examine **who can read it, how long the token lives, how broad its permissions are, where the token is sent, and how the system responds in the event of XSS or device loss**.

## 1. How Do localStorage and sessionStorage Work?

### 1.1. localStorage

**localStorage** is a browser-side key/value storage area scoped to an origin. JavaScript running in that origin can read and write data through the Storage API.

Characteristics:

- Data generally persists across page reloads, tab closures, and browser restarts.
- Pages from the same origin within the same browser profile can share the local storage area.
- Data does not expire automatically over time like a cookie with an expiry attribute; the application must remove or replace it manually.
- Data is stored on the client side and can be read by same-origin scripts.
- There is no attribute equivalent to **HttpOnly** to prevent JavaScript from reading values.

Illustrative example:

~~~javascript
localStorage.setItem("access_token", token);
const token = localStorage.getItem("access_token");
localStorage.removeItem("access_token");
~~~

This example only illustrates the API; it is not a recommendation to store bearer tokens in `localStorage`.

### 1.2. sessionStorage

**sessionStorage** is also a browser-side key/value store, but it is partitioned by origin and **top-level browsing context** (typically a tab). Data generally persists across reloads and navigation within the tab, and is cleared when the tab session ends.

Characteristics:

- Each tab has its own session storage area; other tabs generally do not share updates.
- Reloading the page does not clear the data.
- Closing the tab or ending the browsing context usually clears the data.
- When opening a new page with **window.opener**, session storage may initially be copied from the opener; the two areas are independent afterward. Do not rely on the assumption that "opening a new tab always starts with empty storage."
- Same-origin JavaScript can still read the data; `sessionStorage` has no `HttpOnly` attribute.

Illustrative example:

~~~javascript
sessionStorage.setItem("access_token", token);
const token = sessionStorage.getItem("access_token");
sessionStorage.removeItem("access_token");
~~~

### 1.3. Quick Comparison

| Property | localStorage | sessionStorage |
|---|---|---|
| Scope | Origin within browser profile | Origin within top-level browsing context |
| Shared across tabs | Generally yes | Generally no; each tab has its own area |
| Persists across reload | Yes | Yes |
| Persists across tab close | Yes | Generally no |
| Persists across browser restart | Generally yes | No, once browsing context ends |
| Readable by same-origin JavaScript? | Yes | Yes |
| Has HttpOnly? | No | No |
| Automatically expires per JWT `exp` claim? | No | No |
| Prevents XSS from reading tokens? | No | No |

The main difference lies in lifetime and sharing scope. **sessionStorage does not become a safe secret store against XSS** merely because data typically disappears when the tab closes.

## 2. Threat Model: Why Can Same-Origin JavaScript Read Tokens?

### 2.1. Same-Origin Policy Does Not Protect Against Scripts Running Inside the Origin

Browsers use origins (scheme, host, and port) to isolate web resources. The Same-Origin Policy restricts pages at other origins from reading an application's data.

However, if malicious code executes inside the application's origin, it runs in a context with privileges equivalent to the application's legitimate scripts. Therefore, it can call **localStorage.getItem()** or **sessionStorage.getItem()** to extract tokens.

Sources that can introduce unwanted code into the origin:

- Stored XSS: user-submitted content is saved and later rendered unsafely.
- Reflected or DOM-based XSS: input data enters the DOM in a way that allows script execution.
- Compromised client-side libraries or dependencies.
- Compromised or tampered third-party scripts.
- Tag managers, widgets, analytics, or embedded scripts permitted to execute on the page.
- Compromised deployment accounts, CDNs, or frontend release pipelines.

An attacker does not need to control the API server if they can already execute JavaScript in the origin holding the token.

### 2.2. Token Theft Flow

~~~mermaid
flowchart TD
    A[User logs in] --> B[App receives bearer token]
    B --> C[Stores token in localStorage/sessionStorage]
    D[XSS or compromised same-origin script] --> E[Reads Storage API]
    C --> E
    E --> F[Sends token to attacker infrastructure]
    F --> G[Attacker replays token]
    G --> H[Resource server receives bearer token]
    H --> I{Token still valid and unblocked?}
    I -->|Yes| J[Request may be accepted]
    I -->|No| K[Rejected]
~~~

The diagram illustrates theft and replay. A token can be used from another device if it is a bearer token and no sender constraint is verified.

### 2.3. XSS Can Act Even Without Exfiltrating the Token

Token theft and session abuse are related but distinct risks:

- A malicious script can read the token and send it to an attacker server for later use.
- A malicious script can also call APIs directly inside the page, using the token from memory or letting the browser send requests automatically.
- Thus, preventing token exfiltration does not automatically stop an attacker from performing actions while XSS is running.

A measure that only makes the token harder to read without preventing script execution may reduce one form of theft, but it does not eliminate the full impact of XSS.

## 3. Specific Risks of Storing JWTs in localStorage

### 3.1. Tokens Persist Long-Term and Are Easily Forgotten

`localStorage` persists across page visits and usually across browser restarts. If the application fails to delete the token at the right time, it may remain after:

- The user believes they logged out, but logout logic only navigated away.
- Another account logs in on the same browser profile.
- A computer is shared or lent out.
- A device is lost, sold, or no longer managed.
- An application changes domains while data remains in the old origin.

If a refresh token or long-lived access token resides in `localStorage`, the window in which an attacker can exploit it after theft is typically larger.

### 3.2. Every Same-Origin Script Has Access

`localStorage` does not distinguish between application scripts and third-party scripts allowed to run on the page. A compromised analytics script or dependency can have read access to the same storage area.

Merely loading scripts from a CDN or well-known vendor does not guarantee the script is always safe. Vendor agreements, version pinning, Subresource Integrity where appropriate, dependency controls, and script minimization all matter.

### 3.3. Easy to Create Multiple Copies of the Token

An application may inadvertently copy tokens into:

- Debug logs or telemetry.
- Frontend state persistence or caches.
- Error-tracking tools that capture objects/requests.
- Export/import data or browser backups.
- URLs, query strings, or fragments during callback handling.
- Clipboard or debug notices.

Once a token has been copied to multiple places, deleting one key in `localStorage` does not revoke those copies.

### 3.4. localStorage Does Not Automatically Sync with JWT Expiration

The **exp** claim is interpreted only by the resource server or by client logic that checks it per policy. The browser does not automatically delete a `localStorage` key when `exp` arrives. The application must manage token state and clear data upon logout, expiration, or account switching.

Do not rely on client-side token deletion as the sole revocation mechanism. An attacker may have already copied the token; the resource server still needs to verify expiration and status per contract.

## 4. Specific Risks of Storing JWTs in sessionStorage

### 4.1. Shorter Lifetime Does Not Mean XSS-Proof

`sessionStorage` typically ends when the tab closes, which can reduce how long a token lingers on the device compared to `localStorage`. However, while the tab remains open, same-origin scripts can still read the token.

If XSS occurs while the user is logged in, an attacker can:

- Read and exfiltrate the token.
- Call APIs immediately within the session.
- Alter the UI to trick the user into performing actions.
- Steal data displayed on the page.

Closing the tab afterward does not erase the copy of the token the attacker already took.

### 4.2. sessionStorage Persists Across Reloads

Some teams assume `sessionStorage` exists only in transient memory and disappears on refresh. This is incorrect: reloading the page does not end the tab session. The token can still be read again after the page reloads.

### 4.3. New Tabs and Opener

When opening a new browsing context with an opener, `sessionStorage` may initially be populated with a copy from the opener. The two areas separate afterward, but the token may have already appeared in the new tab.

If an application opens external windows/tabs, consider **noopener** to avoid unnecessary opener relationships. This mitigates certain window-related risks, not token protection against same-origin XSS.

### 4.4. Do Not Treat sessionStorage as a "Secure Login Session"

`sessionStorage` does not:

- Prevent same-origin scripts from reading tokens.
- Block malware or extensions with browser access.
- Revoke tokens that have already been copied.
- Replace checks for `exp`, `issuer`, `audience`, or `scope`.
- Protect refresh tokens from replay if an attacker has already obtained them.

It only changes browser-side sharing scope and storage lifetime.

## 5. Consequences When a Bearer Token Is Stolen

### 5.1. Token Replay

An attacker can resend the token in the `Authorization` header to the appropriate resource server. If the token has not expired and the server lacks revocation/sender-binding mechanisms, the request may be accepted.

Risk depends on:

- Whether the token is an access token or refresh token.
- Granted audience and scopes.
- Lifetime and freshness.
- Whether there is a sender constraint such as mTLS or DPoP.
- Whether the resource server checks revocation/introspection or only verifies offline.
- Whether the action requires additional confirmation or per-transaction replay protection.

### 5.2. Impact Scope by Token Type

| Exposed Token | Potential Impact |
|---|---|
| Short-lived access token | Call APIs within granted scope/audience while still valid |
| Broadly scoped or long-lived access token | Greater impact, more resources or longer exploitation window |
| Refresh token | Can obtain new access tokens; scope depends on grant, rotation, and reuse detection |
| ID token | Exposes identity/authentication data; does not inherently grant permission to call resource APIs |
| Password reset token | Can complete recovery request if still valid and unused |
| Email verification token | Can verify address if token remains valid and meets requirements |

Do not treat all JWTs as access tokens. Evaluate according to the exact profile and purpose.

### 5.3. Clearing Storage Does Not Revoke a Stolen Token

Client-side logout may delete tokens in the browser, but an attacker may have already copied the token externally. Server-side mechanisms matching the risk are required:

- Short-lived access tokens.
- Token/grant/session revocation or introspection.
- Denylist by `jti` when appropriate.
- Refresh token rotation and reuse detection.
- Sender-constrained tokens where deployable.
- Re-authentication or additional confirmation for sensitive actions.

## 6. Comparison with Other Storage Options

No single storage option is ideal for every architecture. Compare them based on JavaScript readability, CSRF, XSS, lifetime, and where tokens reside.

| Mechanism | JavaScript Reads Token? | Automatically Sent with Requests? | Primary Risk |
|---|---|---|---|
| localStorage | Yes | No; app typically attaches to Authorization header | XSS can read and exfiltrate; persists long-term |
| sessionStorage | Yes | No; app typically attaches to Authorization header | XSS can read and exfiltrate within tab |
| In-memory JavaScript | Yes, if script can access variables/runtime | Not automatically | XSS can still read or use token during session; lost when context ends |
| Non-HttpOnly Cookie | Yes | Browser sends automatically per cookie rules | XSS can read cookie; also subject to CSRF |
| HttpOnly, Secure Cookie | JavaScript cannot read via normal APIs | Yes, per domain/path/SameSite/secure rules | Reduces exfiltration via JS but needs CSRF defense; XSS can still make requests in session |
| BFF holding tokens server-side | Browser does not hold OAuth tokens; typically holds only session cookie | Browser sends session cookie to BFF | Must protect session cookie and BFF endpoints; CSRF still needs handling |

### 6.1. In-Memory Tokens

An application can keep access tokens in runtime memory rather than persistent storage. On reload or tab close, the token is typically lost and the application must re-acquire it per the designed flow.

Advantages:

- Reduces long-term persistence in browser storage.
- Avoids leaving tokens sitting in `localStorage` after the user closes the browser.
- Can scope lifetime to the runtime/page session.

Limitations:

- Active XSS can still read the token or call APIs on the user's behalf.
- Tokens can leak via logs, telemetry, or debug state if handled improperly.
- Reloads may require re-authentication or token re-acquisition.
- Does not solve refresh tokens on its own; refresh credentials still require separate storage and protection.

In-memory is a persistence-reduction measure, not a security boundary against XSS.

### 6.2. HttpOnly Cookies

Cookies with the **HttpOnly** attribute cannot be read by JavaScript via **document.cookie**. **Secure** cookies are only sent over secure HTTPS channels; **SameSite** controls certain cross-site cookie transmission contexts.

Example session cookie:

~~~http
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

This example illustrates a host-only cookie configuration. The **__Host-** prefix requires the cookie to be set with `Secure`, `Path=/`, and no `Domain` attribute. The value should be an opaque session identifier, rather than stuffing entire JWTs or sensitive data into cookies by default.

Advantages:

- JavaScript cannot read `HttpOnly` cookie values through normal APIs.
- The browser automatically manages sending cookies according to domain, path, secure, and SameSite rules.
- Can back a server-side session that holds access/refresh tokens on the backend.

Limitations:

- Cookies are sent automatically by the browser, so CSRF must be evaluated.
- XSS can still send same-origin requests within the session even without reading the cookie.
- Cookies need proper domain/path/SameSite configuration and session fixation protection.
- Do not confuse `HttpOnly` with immunity to all XSS impacts.

### 6.3. Backend-for-Frontend (BFF)

With a BFF architecture, the browser holds a session cookie; the backend holds OAuth access/refresh tokens and calls resource servers on the browser's behalf.

~~~mermaid
flowchart LR
    B[Browser] -->|HttpOnly session cookie| F[BFF]
    F -->|Access token on backend| R[Resource API]
    F -->|Protected refresh token| A[Authorization Server]
    A -->|New token| F
    R -->|Result| F
    F -->|Needed data| B
~~~

Benefits:

- The browser does not need to store OAuth bearer tokens in `localStorage`/`sessionStorage`.
- Refresh tokens stay on the backend with proper access control and storage.
- The BFF can restrict which APIs the browser can invoke and enforce centralized policy.

Costs and risks:

- The BFF must protect session cookies, CSRF, session lifecycle, and backend token stores.
- The BFF becomes a component requiring availability, monitoring, and scaling.
- XSS can still call BFF endpoints that the user is authorized to invoke.
- Requires CORS, origin, request validation, and per-operation authorization controls.

A BFF reduces exposure of bearer tokens to JavaScript; it does not make an application immune to XSS or authorization bugs.

## 7. Cookies and CSRF: Trade-offs to Understand Properly

### 7.1. Why Do Cookies Carry CSRF Risk?

Browsers may automatically attach matching cookies to requests. If an attacker causes a browser to send a request to the application, the session cookie may be sent along with the request even though the attacker cannot read the cookie.

This is a key distinction:

- `localStorage` tokens are typically attached explicitly by JavaScript to the `Authorization` header; a cross-site page cannot read another origin's `localStorage` under the Same-Origin Policy.
- Cookies are sent automatically by the browser per cookie rules, requiring CSRF controls.

Do not conclude `localStorage` is safer overall simply because it is not sent automatically; XSS can read the token directly.

### 7.2. CSRF Countermeasures

Depending on architecture and risk level, combine:

- **SameSite=Lax** or **Strict** cookies when application flows permit.
- Server-validated CSRF tokens for state-changing requests.
- **Origin** and/or **Referer** checks per policy.
- Never using GET for state-changing actions.
- Validating appropriate content types and request structures.
- Restricting CORS; never arbitrarily reflecting `Origin` and never enabling credentials for untrusted origins.
- Using host-only, `Secure`, `HttpOnly` cookies with an appropriate `Path`.

`SameSite` is one layer of defense, not a standalone CSRF solution for all flows. Test actual behavior across browsers, subdomains, and navigation flows.

### 7.3. HttpOnly Does Not Stop XSS Actions

If XSS runs on the page, the script may be unable to read an `HttpOnly` cookie, yet it can still issue same-origin requests to which the browser will automatically attach the cookie. Therefore:

- `HttpOnly` helps reduce the risk of an attacker exfiltrating cookies/session secrets.
- It does not stop an attacker from acting inside the current session.
- Combine XSS prevention, CSRF protection, authorization, and step-up confirmation for sensitive actions.

## 8. Measures to Reduce XSS and Token Exposure

### 8.1. Prevent XSS at the Source

- Context-appropriately encode output for HTML, attributes, JavaScript, CSS, or URLs.
- Prefer safe DOM APIs; avoid passing untrusted data into the HTML parser.
- Sanitize HTML if the product genuinely needs to display user-supplied HTML.
- Avoid **eval**, **Function**, inline scripts, and dangerous sinks when unnecessary.
- Validate input on the server; note that validation does not replace output encoding.
- Keep dependencies updated and control third-party script sources.

### 8.2. Content Security Policy

CSP can restrict script sources and mitigate the impact of certain XSS forms:

- Use nonces or hashes for legitimate scripts instead of broad allowlists.
- Avoid **unsafe-inline** and **unsafe-eval** wherever possible.
- Restrict **script-src**, **object-src**, **base-uri**, and related directives.
- Use **frame-ancestors** to control embedding when appropriate.
- Start in report-only mode to observe impact, then roll out enforcement.

CSP is defense-in-depth. Misconfigured CSP or overly broad allowlists can still allow malicious scripts.

### 8.3. Trusted Types and DOM Controls

Trusted Types can help restrict passing untrusted strings into certain DOM injection sinks in supporting browsers. Combine with safe DOM APIs and code reviews to reduce DOM-based XSS.

### 8.4. Reduce Token Privileges and Lifetime

- Grant only the minimum scopes needed for each API.
- Use narrow audiences; do not use a single access token for all resources unnecessarily.
- Keep access token lifetimes short relative to risk.
- Do not store long-lived refresh tokens in `localStorage`/`sessionStorage` if a safer architectural option exists.
- Apply refresh token rotation and reuse detection per RFC 9700 when using refresh tokens for public clients.
- Consider sender-constrained tokens such as DPoP or mTLS when the client and resource server support them.
- Require re-authentication or step-up authentication for sensitive actions.

Short-lived tokens shrink the replay window, but they do not prevent an attacker from using the token while it remains valid.

## 9. Rules for Storing and Transmitting Tokens

### 9.1. Do Not Put Tokens in URLs

Avoid placing bearer tokens in query strings or URL fragments unless required by a standard flow. URLs can appear in:

- Browser history.
- Access logs, proxy logs, and analytics.
- Referrer headers under certain conditions.
- Screenshots, clipboard, or user support systems.

Prefer passing access tokens in the `Authorization` header per protocol or using properly configured session cookies. For OAuth authorization responses, follow the corresponding flow and anti-leakage rules for `code`/`state`/`nonce`.

### 9.2. Do Not Log Tokens

Do not write full access tokens, refresh tokens, session cookies, or authorization headers into:

- Console logs and debug traces.
- Error monitoring.
- Analytics.
- Request/response captures.
- Support tickets or chat.

If event correlation is needed, use a request ID, contract ID, or a fingerprint designed not to expose credentials. Do not log raw tokens expecting to scrub them later.

### 9.3. Clear and Replace Tokens Properly Across Their Lifecycle

Applications must:

- Remove tokens from storage on logout and account switching.
- Never reuse the previous user's token for a subsequent user on the same browser profile.
- Handle token expiration per server time and client policy.
- Clear copies in memory/state/caches when no longer needed.
- Never treat deleting `localStorage`/`sessionStorage` as server-side revocation.
- Coordinate refresh token rotation synchronously to avoid reusing stale tokens.

If logout must invalidate the session immediately, invoke the appropriate server-side logout/revocation mechanism; browser-side clearing is only one part.

### 9.4. Does Encrypting Tokens Before Storage Solve It?

Normally, encrypting a token in JavaScript before saving to `localStorage` does not establish a reliable security boundary against XSS:

- If the decryption key resides in the same JavaScript bundle or storage, a malicious script can extract the key.
- If the application exposes a decryption API, a malicious script can call that API.
- If the token is decrypted in runtime to attach to requests, XSS can abuse that same runtime.

Web Crypto and non-extractable keys can be useful for certain key designs, but they do not protect a session from malicious scripts able to invoke permitted cryptographic operations. Do not treat "encrypt then store in `localStorage`" as a replacement for `HttpOnly`/BFF or XSS prevention.

## 10. Choosing an Architecture by Application Type

| Architecture | Design Approach to Consider | Points Requiring Protection |
|---|---|---|
| SPA calling APIs directly | Short-lived access tokens in memory; Authorization Code + PKCE; avoid storing long-lived refresh tokens in browser storage | XSS, token replay, refresh rotation, scope/audience |
| Web app with backend/BFF | Backend holds access/refresh tokens; browser holds HttpOnly/Secure/SameSite session cookie | CSRF, session fixation, session theft, BFF authorization |
| Multi-tab application | Avoid sharing long-lived tokens via `localStorage` if unnecessary; design deliberate session/token coordination | Synchronized logout, race conditions, token rotation |
| Shared devices | Prefer short sessions, server-side logout, and no persistent credential storage | Leftover data after logout, browser profiles, caches |
| Sensitive applications | Short token lifetimes, narrow audience/scope, sender constraints, and step-up for critical actions | Replay, XSS, revocation, and auditing |

These are design directions, not mandatory recipes. Decisions must be based on the threat model, authorization server/resource server capabilities, and product experience.

### 10.1. SPAs Using Authorization Code + PKCE

For browser applications acting as public clients:

- Use Authorization Code Flow with PKCE per OAuth security best practices.
- Do not embed a client secret in JavaScript; a secret in a bundle is no longer secret.
- Validate exact redirect URIs and protect `state`/`nonce` per flow.
- Store short-lived access tokens in memory if the app needs to call APIs directly.
- Plan for refresh tokens: sender-constrained or rotation/reuse detection per RFC 9700.
- Evaluate a BFF if you want to keep OAuth tokens outside the browser.

PKCE protects the authorization code against certain interception/injection attacks; it does not stop XSS from reading tokens once issued to JavaScript.

### 10.2. BFF and Session Cookies

With a BFF:

- The backend performs the OAuth flow and keeps tokens server-side.
- The browser receives an opaque session identifier via an `HttpOnly`, `Secure` cookie.
- The BFF exposes only the endpoints needed by the frontend.
- Each BFF endpoint enforces authorization by user, client, resource, and action.
- Apply CSRF protection and `Origin` checks.
- Rotate session IDs after login or authentication level changes.
- Destroy the session server-side on logout or incident.

Do not turn broad-privileged APIs into a generic proxy without authorization. The BFF must not become a "confused deputy" for arbitrary browser requests.

## 11. localStorage/sessionStorage Assessment Checklist

**Storage**

- [ ] Clearly identify which token type is stored: access, refresh, ID, or business token.
- [ ] Document the lifetime and permissions of each token.
- [ ] Assess whether the token truly needs to survive reloads or span multiple tabs.
- [ ] Do not treat `sessionStorage` as safe against XSS.
- [ ] Avoid storing long-lived refresh tokens in `localStorage`/`sessionStorage` if a better alternative exists.
- [ ] Clear tokens on logout, expiration, and account switching.

**XSS and Scripts**

- [ ] Output encoding and safe DOM APIs are in place.
- [ ] Dependencies, third-party scripts, and tag managers are controlled.
- [ ] Appropriate CSP is deployed, restricting inline/eval.
- [ ] Trusted Types considered and DOM-based XSS tested.
- [ ] Tokens are not logged to console, analytics, telemetry, or error reports.

**Transport and Verification**

- [ ] Bearer tokens are not placed in URLs.
- [ ] Tokens are sent only to the correct audience/resource.
- [ ] HTTPS is used and headers/cookies are protected end-to-end.
- [ ] Access tokens have minimal lifetime and scope.
- [ ] Revocation, replay, and refresh token rotation are properly handled.

**Alternative Architectures**

- [ ] In-memory tokens and their limitations against XSS have been evaluated.
- [ ] BFF/server-side token storage has been evaluated where appropriate.
- [ ] If cookies are used, `HttpOnly`, `Secure`, `SameSite`, and CSRF protection are in place.
- [ ] Tested logout, multiple tabs, reloads, new tabs, and browser restarts.
- [ ] Incident response procedure exists for stolen tokens.

## 12. Practical Security Test Suite

| ID | Test | Expected Result |
|---|---|---|
| S01 | Inject test XSS in an isolated environment and inspect `localStorage` | Confirms same-origin script can read value; test demonstrates risk |
| S02 | Repeat with `sessionStorage` | Confirms same-origin script can still read token |
| S03 | Reload tab with `sessionStorage` | Token persists within the same tab session |
| S04 | Open a new tab with `opener` | Verify browser behavior for copying session storage |
| S05 | Close tab and open a new tab | Verify session storage lifecycle per browser |
| S06 | Restart browser with `localStorage` | Verify data persists per browser policy |
| S07 | Log out and log in as another user | No leftover token or state from previous user |
| S08 | Inspect `HttpOnly` cookie | JavaScript cannot read cookie via `document.cookie` |
| S09 | Test XSS with BFF cookie | Script can call endpoints within session; authorization must still restrict |
| S10 | Send cross-site request to state-changing endpoint | CSRF protection blocks invalid request |
| S11 | Search for tokens in URLs, logs, and telemetry | No raw credentials found |
| S12 | Replay stolen access token in test environment | Server blocks per `exp`/revocation/sender constraint policy |
| S13 | Refresh token rotation and resend old token | Reuse detection handles per policy |
| S14 | CSP report/enforcement | Out-of-policy scripts are blocked or reported per configuration |

Only conduct XSS testing in authorized environments, using dummy tokens and test accounts. Do not put production tokens into a test harness or send real tokens to test endpoints.

**Key takeaway:** Both `localStorage` and `sessionStorage` allow same-origin JavaScript to read data. `sessionStorage` has tab scope and a shorter lifetime, yet it does not stop XSS. For bearer tokens, the primary risk is the token being copied and replayed. Minimize long-lived tokens in the browser, prevent XSS, restrict permissions and lifetimes, consider a BFF with `HttpOnly` cookies, and handle CSRF and revocation properly.

## References

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer tokens and token leakage/replay risks.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth access tokens and refresh tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): Protecting public clients, refresh token rotation, and sender-constrained tokens.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): PKCE.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): Sender-constrained access tokens via mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): Binding tokens with proof-of-possession.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): Cookies and HTTP state management attributes.
- [OWASP HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): Risks and recommendations for browser storage.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): XSS prevention.
- [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF prevention.
- [OWASP Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html): CSP and XSS mitigation.
- [MDN — Window.localStorage](https://developer.mozilla.org/docs/Web/API/Window/localStorage): Scope and lifetime of `localStorage`.
- [MDN — Window.sessionStorage](https://developer.mozilla.org/docs/Web/API/Window/sessionStorage): Browsing context scope and lifetime of `sessionStorage`.
