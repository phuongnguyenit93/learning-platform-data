# XSS and the Limitations of Each Token Storage Option

## 1. How Does XSS Affect Tokens?

Cross-Site Scripting (XSS) occurs when an attacker causes untrusted JavaScript code to execute within an application's origin. Malicious code running in the same origin typically shares the same privileges as legitimate page scripts: reading the DOM, accessing data readable by the page, calling same-origin APIs, and interacting with browser APIs granted to the page.

If an access token or refresh token is stored somewhere accessible to JavaScript, XSS can read and exfiltrate the token. Yet even when tokens are stored in `HttpOnly` cookies, XSS can still perform actions under the active session by issuing requests from the browser. Therefore, two risks must be distinguished:

- **Token exfiltration:** malicious code reads the token value and sends it to the attacker's server. The attacker can continue using the token outside the browser until it expires or is revoked.
- **Authenticated action:** malicious code uses the victim's own browser to call APIs via existing cookies/sessions. Even without reading an `HttpOnly` cookie, malicious code can trigger unauthorized actions and read responses accessible to same-origin JavaScript.

A validly signed JWT does not prevent theft or replay. The signature only helps the recipient verify integrity and origin using a trusted key. If an attacker obtains a bearer token, they can use it within the audience, scope, and lifetime permitted by the token.

Consequently, no storage choice automatically turns an XSS-vulnerable application into a secure one. You must combine XSS prevention, session/token architecture selection, privilege restrictions, and credential lifecycle management.

## 2. What Can XSS Do in a Browser?

When malicious JavaScript executes inside an application's origin, it can:

1. Read `localStorage`, `sessionStorage`, `IndexedDB`, and JavaScript data accessible to the page.
2. Read tokens stored in global variables, closures, or application state if an access path exists; even without direct reads, it can invoke token-using functionality.
3. Send same-origin requests; the browser automatically attaches matching cookies.
4. Read responses from same-origin APIs, or from other origins if CORS policy permits.
5. Read DOM content, forms, displayed content, and other sensitive data already loaded by the page.
6. Alter the UI, render fake forms, steal user credentials, or manipulate operations before submission.
7. Maintain malicious activity while the page stays open, or establish persistence if the application allows suitable storage/script mechanisms.

XSS can cause damage even when tokens cannot be extracted. For instance, malicious code can invoke a funds-transfer endpoint under the active session, change a shipping address, or read personal data and exfiltrate it.

### Stored, Reflected, and DOM-Based XSS

| XSS Type | How It Occurs | Example |
| --- | --- | --- |
| Stored XSS | Malicious payload is saved on the server or data store and later displayed to users | Comments containing unsafely handled HTML/script |
| Reflected XSS | Payload from a request is reflected into the response without context-appropriate encoding | Query value inserted directly into HTML |
| DOM-based XSS | Client-side JavaScript passes untrusted data into a dangerous DOM sink | Reading `location`/`hash` and assigning to `innerHTML` |

Regarding token storage, all three types can produce the same outcome: JavaScript running in the origin can access data and execute requests as the application.

## 3. Comparing Token Storage Options

Do not ask merely "where is the safest place for a token?" Consider whether JavaScript can read the token, whether the browser sends it automatically on requests, how long data persists, and how the application can restrict privileges.

| Option | Directly Readable by Same-Origin JavaScript? | Automatically Sent by Browser with Requests? | Key Limitations |
| --- | --- | --- | --- |
| `localStorage` | Yes | No | XSS can read and exfiltrate tokens; data persists across browser restarts |
| `sessionStorage` | Yes | No | XSS can read tokens in the tab; shorter lifetime than `localStorage` yet creates no XSS boundary |
| `IndexedDB` | Yes, via async API | No | Same-origin XSS can query database; not a secret store |
| JavaScript memory | Accessible or usable via page code | No | Reduces long-term storage, yet active XSS can use the current session |
| `HttpOnly` Cookie | Not readable via `document.cookie` | Yes, per domain/path/SameSite and cookie rules | Reduces direct theft; increases CSRF protection requirements |
| Backend-for-Frontend (BFF) | Browser does not hold upstream access/refresh tokens | Browser sends session cookie to BFF | Reduces token exfiltration; XSS can still call BFF under user session |
| Web Worker/Service Worker | Private worker state not directly readable if properly isolated | Worker can issue requests under granted permissions | Not an absolute boundary against XSS; malicious scripts can call worker APIs exposed by the app |

### localStorage

`localStorage` stores data per origin and persists across tab/browser close and reopen cycles until deleted. It is convenient for SPAs needing to preserve login state across reloads, yet all JavaScript running in the same origin can read the data.

If access tokens or refresh tokens are stored here, XSS can read and exfiltrate them. Refresh tokens typically carry higher value because they can mint new access tokens; storing long-lived refresh tokens in `localStorage` amplifies XSS impact.

`localStorage` does not auto-send tokens with requests, so it lacks cookie-style automatic CSRF behavior. However, that provides no protection against XSS: malicious scripts can read the token and manually add an `Authorization` header, or invoke APIs via application code.

### sessionStorage

`sessionStorage` is typically tied to a browsing context/tab and has a shorter lifetime than `localStorage`. Closing the tab usually ends that storage session. Yet data remains readable by same-origin JavaScript, so XSS inside the tab can steal the token or use it to call APIs.

The fact that tokens do not linger after tab closure can reduce exposure duration, but it does not make tokens safe while the page is active. `sessionStorage` is not an XSS mitigation.

### IndexedDB

`IndexedDB` is a client-side database supporting structured data and larger capacities than Web Storage. It is not secure storage. Same-origin JavaScript can open the database and read data if it knows the schema or discovers object stores.

Putting tokens into `IndexedDB` does not block XSS access. Malicious code can enumerate databases, call application APIs to retrieve data, or wait for token usage. `IndexedDB` suits controlled offline application data, not storing bearer credentials against same-origin malicious code.

### JavaScript Memory

Keeping access tokens in memory instead of persistent storage ensures tokens vanish when the page/app is closed or reloaded, unless re-acquired via another mechanism. This shortens token residency on the device and avoids leaving tokens in `localStorage`/`IndexedDB`.

However, memory is not a secret zone against XSS. Malicious code executing in the same page can invoke request-sending functions, hook APIs, or access state if the app exposes reference paths. Even with tokens held inside closures, XSS can still drive the application while the session is active.

Memory storage works better when paired with short-lived access tokens, Authorization Code + PKCE, and a carefully designed refresh strategy. Do not assume merely moving tokens out of `localStorage` solves XSS.

### HttpOnly Cookies

Cookies with the `HttpOnly` attribute cannot be read by JavaScript via `document.cookie`. Combined with `Secure` and appropriate `SameSite`, cookies can reduce direct exfiltration of tokens/session identifiers and curb certain cross-site requests.

Yet browsers send cookies automatically with matching requests. If XSS runs in the application origin, it can still dispatch same-origin requests using the active session cookie. `HttpOnly` protects the cookie value from direct reading; it does not prevent malicious code from using the session.

Cookie-based authentication must also defend against CSRF because browsers attach cookies automatically. Choose `SameSite`, CSRF tokens, `Origin`/`Referer` checks, and controls fitting the architecture.

### Backend-for-Frontend (BFF)

With a BFF, the browser holds a session cookie (typically an opaque session identifier) while access/refresh tokens are stored and used server-side. The BFF calls downstream APIs using the corresponding access token.

Benefits:

- Browser JavaScript has no upstream access/refresh tokens to read directly.
- OAuth tokens never pass through Web Storage or the DOM.
- The server can centralize refresh, rotation, revocation, and token exchange.
- The browser only needs a session cookie with proper protective attributes.

Limitations:

- XSS can still send requests to the BFF using the active `HttpOnly` cookie.
- If the BFF permits sensitive operations without CSRF/authorization checks, malicious code can execute them.
- The BFF becomes a critical security component requiring session, CSRF, origin, rate-limit, and downstream authorization management.
- A session cookie stolen via other channels can still be abused until expiration or revocation.

A BFF is often a strong choice when avoiding OAuth bearer tokens in browser JavaScript, though it does not replace XSS prevention.

## 4. What Does HttpOnly Mitigate and What Does It Not?

`HttpOnly` is a cookie attribute. It instructs the browser to block scripts from accessing the cookie through APIs such as `document.cookie`. It reduces the likelihood of stealing cookie values via XSS.

Example session cookie:

~~~http
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Meaning:

- `Secure`: sends the cookie only over secure HTTPS connections, subject to browser-defined special rules for local environments.
- `HttpOnly`: blocks JavaScript from reading the cookie via `document.cookie`.
- `SameSite=Lax`: restricts sending cookies in certain cross-site contexts; evaluate real login/redirect flows.
- `__Host-` prefix: requires `Secure`, `Path=/`, and no `Domain` attribute, scoping the cookie to the host.

Cookies should have lifetimes aligned with the session lifecycle. Do not set excessively long `Max-Age`/`Expires` values just to avoid re-login; enforce idle timeouts, absolute lifetimes, and server-side session revocation.

### Scenario Where HttpOnly Is Still Abused by XSS

Suppose an application uses an `HttpOnly` cookie and has an endpoint:

~~~http
POST /api/transfers HTTP/1.1
Host: app.example
Content-Type: application/json

{"to":"attacker-account","amount":1000}
~~~

If XSS executes on `app.example`, the script cannot read the cookie value, yet it can send a `fetch` to `/api/transfers`. The browser attaches the matching cookie automatically. If the endpoint lacks CSRF controls and business authorization checks, the transaction can succeed.

`HttpOnly` therefore helps mitigate token theft, but does not prevent authenticated actions, data exfiltration from script-readable responses, or UI manipulation.

## 5. Cookies and CSRF: Trade-offs to Address

CSRF happens when a user's browser is tricked into sending a request to a site where they are logged in, and the authentication cookie is attached automatically. Because cookies auto-send, cookie-based APIs need CSRF defenses.

### SameSite

| Value | General Behavior | Notes |
| --- | --- | --- |
| `Strict` | Cookie sent only in same-site contexts | Stronger protection on some cross-site flows, yet may affect navigation from external sites and login flows |
| `Lax` | Cookie sent in most same-site contexts and certain safe top-level navigations | Common balanced default; does not replace full CSRF defenses |
| `None` | Allows cookies in cross-site contexts if browser `Secure` requirements are met | Necessary for some cross-site architectures, yet demands stricter CSRF defenses |

`SameSite` relies on the browser's concept of a site, which is not identical to origin. Two distinct subdomains may be considered same-site; therefore, do not rely on `SameSite` as the sole defense for multi-subdomain applications.

### Additional CSRF Defenses

For cookie-authenticated state-changing requests, consider combining:

1. Synchronizer CSRF tokens or session-bound signed double-submit tokens.
2. `Origin` verification; use `Referer` as a fallback signal where appropriate.
3. Fetch Metadata headers such as `Sec-Fetch-Site` to reject unexpected cross-site requests.
4. Requiring custom headers for APIs with exact CORS configuration; never combine arbitrary origins with credentials.
5. Never using `GET` for state-changing actions.
6. Authorization checks and additional confirmation for sensitive transactions.

CORS is not a standalone CSRF defense. CORS mainly controls whether JavaScript at another origin can read responses; some cross-site requests can still be sent without reading responses.

CSRF tokens are not an XSS prevention mechanism either. If XSS runs in the same origin, it can often read the CSRF token from the DOM or call the token-issuing endpoint and use it. XSS prevention and CSRF protection must be implemented in parallel.

## 6. BFF vs. SPA Holding Tokens Directly

Two common architectures:

~~~mermaid
flowchart TD
    subgraph SPA["SPA holding tokens in browser"]
      A["Browser JavaScript"] --> B["localStorage / memory"]
      B --> C["Access token"]
      C --> D["Resource API"]
    end
    subgraph BFF["BFF holding tokens server-side"]
      E["Browser"] --> F["HttpOnly session cookie"]
      F --> G["BFF server"]
      G --> H["Server-side token store"]
      H --> I["Access token"]
      I --> J["Resource API"]
    end
~~~

| Criterion | SPA Holding Tokens Directly | BFF |
| --- | --- | --- |
| OAuth tokens in JavaScript | Usually present if browser calls APIs directly | No need to send upstream tokens to browser |
| XSS reads access token | Possible if token is in Web Storage or accessible state | Typically cannot read upstream tokens |
| XSS performs actions | Can call APIs using token | Can call BFF using session cookie |
| CSRF | Bearer token in `Authorization` header does not auto-send like cookies; still assess other endpoints | Requires CSRF defense for cookie-authenticated requests |
| Refresh token | Very sensitive if stored in browser; requires rotation and tight protection | BFF can store and refresh on the server |
| Operations | Fewer server components, but browser manages tokens | Must operate session store/BFF and protect server-side tokens |

A BFF lowers the risk of raw OAuth tokens being extracted from the browser, yet if the app has XSS, malicious code can still act under the user's session. For high-risk operations, enforce server-side authorization, re-authentication/step-up, and transaction confirmation per policy.

## 7. Preventing XSS at the Application Layer

Choosing where to store tokens is only part of the solution. XSS prevention must address where untrusted data enters HTML, DOM, scripts, URLs, and CSS.

### Context-Appropriate Encoding

- When inserting data into HTML text, apply HTML text encoding.
- When inserting into HTML attributes, apply attribute encoding and avoid dangerous attributes such as event handlers.
- When inserting into JavaScript, CSS, or URL contexts, apply context-specific encoding rules and avoid dynamic string concatenation.
- Prefer template/DOM APIs with auto-escaping.
- Do not use a single generic encode function across all contexts.

Input validation checks data against a schema, yet does not replace output encoding. Business-valid data can still contain characters requiring encoding upon display.

### Avoid Dangerous DOM Sinks

Never pass untrusted data directly into:

- `innerHTML`, `outerHTML`, or `document.write`.
- `eval`, `Function`, or APIs that execute strings as code.
- `setTimeout`/`setInterval` with string code arguments.
- Navigation or resource URLs without validating scheme/host.
- Event handler attributes like `onclick` constructed from strings.

Prefer `textContent`, `createElement`, `setAttribute` with controlled attribute names, and safe DOM APIs. If rich user-supplied HTML must be rendered, use a well-maintained sanitizer with an element/attribute allowlist; never hand-roll regex filters.

### Content Security Policy and Trusted Types

Content Security Policy (CSP) can constrain script sources, prefer nonces/hashes for allowed scripts, and reduce arbitrary inline script execution. CSP should roll out in phases: start in Report-Only, resolve legitimate violations, then switch to enforce.

Avoid relying on `unsafe-inline` or `unsafe-eval` without compelling justification. Trusted Types can help govern data entering DOM injection sinks by requiring values to be created through defined policies.

CSP and Trusted Types are supplementary defense layers. They do not guarantee an XSS-free application and do not replace encoding, sanitization, dependency controls, or code review.

### Control Third-Party Scripts

Analytics scripts, tag managers, ads, widgets, and client-side dependencies running on the page can read data accessible to the page. Minimize third-party scripts, pin versions, use Subresource Integrity where appropriate, control update permissions, and monitor dependency changes.

Do not place tokens in global JavaScript objects or data attributes merely for easy access across scripts. Minimize sensitive data present in the DOM and avoid putting credentials in logs, error reports, or telemetry.

## 8. Token Lifecycle Management to Mitigate XSS Impact

Even with proper storage choices, reduce token value and window of use:

- Short-lived access tokens, narrow audiences, and minimal scopes.
- Refresh tokens must be tightly protected; for public clients, apply refresh token rotation or sender-constraining per AS policy.
- Detect refresh token reuse and revoke the token family/session upon signs of compromise per policy.
- Support session/token revocation and server-side session invalidation.
- Never grant administrative privileges based solely on a claim unverified per profile.
- Require step-up/re-authentication for sensitive operations.
- Never log access tokens, refresh tokens, session cookies, or `Authorization` headers.
- Never place tokens in query strings, URL fragments, analytics events, or browser history.

### DPoP and Sender-Constrained Tokens

DPoP or mTLS can reduce the value of a stolen token by binding it to the client's key/certificate. However, if XSS runs in the browser, it may attempt to invoke proof-signing functions exposed by the app or execute requests directly within the browser.

A non-extractable WebCrypto key makes exporting the raw private key harder, yet does not by itself prevent same-origin malicious code from calling signing APIs if exposed by the app. Sender constraints mitigate replay from another environment; they are not a cure for XSS.

## 9. Storage Options by Context

### SPA Calling APIs Directly

If the browser calls resource servers directly:

1. Prefer Authorization Code Flow with PKCE for public clients.
2. Keep access tokens in memory if UX and refresh strategy allow.
3. Avoid storing long-lived refresh tokens in `localStorage` or `sessionStorage`.
4. If the AS issues refresh tokens to public clients, comply with rotation or sender-constraining and reuse detection per RFC 9700.
5. Restrict access tokens by audience, scope, and lifetime.
6. Defend against XSS across the entire origin; never treat memory as a security boundary.

### Browser Application Using Session Cookies

If the server manages sessions:

1. Use session cookies with `Secure`, `HttpOnly`, and appropriate `SameSite`.
2. Prefer host-only cookies; consider the `__Host-` prefix with `Path=/` and no `Domain`.
3. Protect state-changing requests with CSRF tokens and origin/Fetch Metadata checks.
4. Rotate session identifiers after login or privilege changes.
5. Configure idle timeouts, absolute lifetimes, and server-side session revocation.
6. Still prevent XSS because malicious code can act via the session cookie.

### BFF

If the application must keep access/refresh tokens out of the browser:

1. Store OAuth tokens in a server-side token store.
2. Browser holds only a session cookie protected by `Secure`, `HttpOnly`, and `SameSite`.
3. BFF validates CSRF, `Origin`, permissions, audience, and scopes before calling downstream.
4. Never create an open proxy endpoint letting the browser pass arbitrary target URLs or tokens.
5. Scope tokens to specific resources and scopes; refresh/revoke server-side.
6. Treat XSS as an unauthorized-action risk under the session, even when raw tokens stay hidden.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `localStorage` as a safe place for JWTs | XSS can read and exfiltrate tokens | Choose architecture and storage per threat model; shorten lifetimes and scopes |
| Moving tokens to `sessionStorage` and assuming XSS is solved | XSS in the tab can still read tokens | Understand `sessionStorage` only limits lifetime/scope, not XSS |
| Hiding tokens in `IndexedDB` from JavaScript | Same-origin scripts can still access the database | Do not use `IndexedDB` as secure storage |
| Keeping tokens in memory and assuming closures provide absolute protection | XSS can still call token-using functions or read accessible state | Minimize token exposure and prevent XSS; consider BFF |
| Using `HttpOnly` without CSRF protection | Auto-sent cookies can be abused on requests | `SameSite`, CSRF tokens, `Origin`, and Fetch Metadata |
| Thinking `HttpOnly` blocks all XSS impact | XSS can still call APIs and read same-origin responses | Prevent XSS and enforce server-side authorization |
| Using `SameSite=None` without CSRF defenses | Cookies are sent in cross-site contexts | Add CSRF defenses and configure `Secure` |
| Allowing CORS for all origins with credentials | Untrusted origins can read sensitive responses | Exact origin allowlist; never use wildcard with credentials |
| Placing access/refresh tokens in URLs | Tokens can leak into history, logs, referrers, and telemetry | Transmit via `Authorization` header or protocol-safe mechanism |
| Thinking DPoP prevents XSS by itself | XSS can use signing/request capabilities inside the browser | View DPoP as replay mitigation; XSS prevention remains mandatory |
| Only encoding input without encoding output | Payloads can still become scripts in another context | Encode per exact output context and sanitize HTML when needed |
| Using custom regex to filter HTML | Misses syntax and parser edge cases | Use a maintained allowlist-based sanitizer |
| CSP with broad `unsafe-inline`/`unsafe-eval` | Reduces script injection containment | Use nonces/hashes, report-only then enforce |
| Letting third-party scripts read global tokens | Credential leakage via dependencies or tag managers | Reduce scripts, isolate, control supply chain, and avoid exposing tokens |

## 11. Test Case Suite

Suppose an application has access tokens and session cookies, and the API supports read/write operations plus a funds-transfer endpoint.

| Case | Expected Result |
| --- | --- |
| XSS attempts to read `localStorage` holding an access token | Simulation shows the token can be read; risk must be eliminated or mitigated architecturally |
| XSS attempts to read `sessionStorage`/`IndexedDB` | Same-origin data can be read; do not treat these stores as security boundaries |
| XSS runs while access token is in memory | Do not assume token safety; verify whether malicious code can call APIs via app code/state |
| XSS calls same-origin API when `HttpOnly` cookie is present | Request can carry cookie; server must enforce permissions and action controls |
| JavaScript reads `document.cookie` with `HttpOnly` cookie | Cannot read `HttpOnly` cookie value |
| State-changing request from cross-site with `SameSite=Lax` | Verify actual browser behavior and supplementary CSRF defenses |
| Cross-site request with `SameSite=None; Secure` | Cookie may be sent; CSRF defenses must block invalid requests |
| Request missing valid CSRF token | Reject state-changing operation |
| `Origin` outside allowlist | Reject request per policy |
| CORS wildcard combined with credentials | Configuration disallowed; verify configuration is rejected |
| Token appears in query string or logs | Tests must detect and eliminate leakage points |
| Invalid CSP nonce for inline script | Browser blocks script per policy |
| User payload rendered via `textContent` | Displayed as text, does not execute HTML/script |
| Rich HTML passed through allowlist sanitizer | Only permitted elements/attributes remain |
| Downstream token leaked but expired/revoked | Resource server rejects token |
| Access token with mismatched audience/scope | Resource server rejects despite valid signature |
| DPoP token replayed from client lacking matching key | Proof-of-possession validation fails |

XSS testing must run inside controlled test environments. Never use payloads affecting real accounts or production data. The objective is to confirm tokens are not exposed, unauthorized requests are blocked, and no privileges are granted prior to full server-side verification.

## 12. Key Takeaways

- XSS allows malicious code to run in the same origin; it can read Web Storage and use the active session to call APIs.
- `localStorage`, `sessionStorage`, and `IndexedDB` are all readable by same-origin JavaScript; none are secure storage against XSS.
- Memory reduces long-term persistence but does not stop XSS from acting within an active session.
- `HttpOnly` stops JavaScript from reading cookies directly, yet browsers still auto-send cookies; XSS can still perform authenticated actions.
- Cookie authentication requires CSRF defenses. `SameSite` helps but does not replace CSRF tokens, `Origin` checks, and server policy.
- A BFF holding access/refresh tokens server-side curbs browser token exfiltration; XSS can still invoke the BFF under the active session.
- Prevent XSS using context-aware output encoding, safe DOM APIs, proper sanitizers, CSP, Trusted Types, and third-party script controls.
- Short-lived access tokens, narrow scopes/audiences, refresh token rotation, sender constraints, and revocation shrink blast radius when credentials leak.
- Never put tokens in URLs, browser history, logs, or telemetry.
- No storage option replaces XSS prevention and server-side authorization checks.

### References

- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): context-aware encoding, sanitizers, and DOM sinks.
- [OWASP HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): security limitations of `localStorage` and `sessionStorage`.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): cookie flags and session lifecycle management.
- [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html): `SameSite`, CSRF tokens, `Origin`, and Fetch Metadata.
- [OWASP Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html): implementing CSP for defense in depth.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): cookies and cookie management attributes.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting OAuth tokens, refresh token rotation, and sender-constrained tokens.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): PKCE for OAuth public clients.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): binding access tokens to client keys.
