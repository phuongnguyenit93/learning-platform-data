# Tokens in Memory, Cookies, and Web Storage by Threat Model

Browser applications have several options for holding login state and OAuth tokens: JavaScript memory, cookies, sessionStorage, localStorage, and IndexedDB. Each option differs in how the browser transmits data, how long it persists, and its attack surface. No storage location is completely safe if same-origin code is compromised; the right decision starts by defining what an attacker can do, how long tokens need to live, and which component needs to use them.

In OAuth 2.0, an access token is sent to the Resource Server to access APIs; a refresh token is sent to the Authorization Server to obtain new access tokens. With OpenID Connect (OIDC), an ID token conveys the user authentication result to the client. These tokens serve distinct purposes and must be protected according to their roles. In particular, web storage must not be treated as a secret vault merely because its contents are not visible in the UI.

For browser applications, two common architectures are an SPA holding tokens in the browser and a Backend for Frontend (BFF) holding tokens on the server while issuing only an opaque session cookie to the browser. A BFF can reduce the likelihood of JavaScript reading OAuth tokens, but it requires securing cookies and defending against CSRF. An SPA keeping tokens in memory avoids long-term credential persistence, though JavaScript compromised by XSS can still read or use tokens in runtime. The choice depends on the threat model, data sensitivity, offline requirements, and operational capacity.

This content applies to browser applications in general, combining OAuth 2.0, OIDC, and web security mechanisms. It does not depend on Java, Spring, or Spring Security.

## 1. Define the Threat Model Before Choosing Storage

Identify what needs protection, what capabilities an attacker may achieve, and the consequences if credentials are exposed.

### 1.1. Assets to Protect

- Access token: grants API calls within the issued audience, scope, and lifetime.
- Refresh token: can mint new access tokens and typically carries a longer lifetime.
- ID token: contains assertions about the OIDC authentication session; do not use in place of an access token.
- Session cookie: allows the browser to continue using an authenticated application session.
- PKCE verifier, state, and nonce: data bound to the login transaction; integrity and accurate transaction binding must be preserved.
- Personal data, business content, and tenant information in browser storage.
- CSRF state, session metadata, and application login details.

### 1.2. Attacker Capabilities to Consider

| Attacker Capability | Primary Risk | Controls to Consider |
| --- | --- | --- |
| Execute JavaScript in the origin via XSS | Read web storage data, access runtime variables, send requests as the user. | Prevent XSS, CSP, Trusted Types, output encoding, reduce token privileges and lifetimes. |
| Send cross-site requests causing the browser to attach cookies automatically | CSRF on state-changing endpoints. | SameSite, CSRF tokens, Origin/Fetch Metadata checks, and request design. |
| Control a third-party dependency or script | Read DOM, runtime tokens, or application data. | Minimize third-party scripts, pin/review versions, CSP, Subresource Integrity where appropriate. |
| Have access to the device's browser profile/storage | Read persistent data, unprotected cookies, or backups. | Secure the device, profile, OS account, and minimize persistent data. |
| Control an extension with broad permissions | Read or manipulate pages and data depending on extension permissions. | Recommend clean profiles; manage extensions on corporate devices. |
| Observe URLs, history, referrers, or logs | Leak tokens/codes if credentials appear in URLs or telemetry. | Do not put tokens in URLs; apply redaction and log limits. |
| Control unencrypted networks or spoofed endpoints | Steal/modify credentials in transit. | HTTPS, issuer/endpoint validation, HSTS, and certificate verification. |

Not every attacker can bypass the browser sandbox or read all data. However, once an attacker executes JavaScript in the same origin, many client-side storage mechanisms cannot prevent the attacker from exercising the active session's privileges. Therefore, XSS prevention must be combined with privilege reduction, short lifetimes, and revocation capability.

### 1.3. Two Architectural Decision Questions

1. Does browser-side JavaScript truly need to hold an access token directly to call APIs?
2. Can OAuth tokens be kept on the backend while the browser uses only a session cookie?

If the answer to the second question is yes, a BFF usually narrows the token exposure surface. If the SPA must call APIs directly, choose a storage approach that minimizes token lifetime and protects runtime state, while recognizing that XSS can still issue requests on the user's behalf.

## 2. JavaScript Memory (In-Memory Storage)

In-memory storage keeps tokens in variables, module state, or application memory while the page is running. Tokens are not proactively written to localStorage, sessionStorage, or IndexedDB.

### 2.1. Advantages

- Tokens are usually lost when the tab/app context closes or the page reloads.
- Does not automatically persist across browser restarts like localStorage.
- Not automatically attached by the browser to every same-domain request like cookies.
- Can reduce how long tokens remain on shared devices.
- Fits SPAs that must call APIs directly while avoiding persistent refresh tokens in web storage.

### 2.2. Limitations

- XSS can still read variables or call APIs using the token in runtime.
- XSS does not even need to exfiltrate the token if it only needs to send requests from the compromised page.
- Page reloads can wipe the token and require re-acquiring the session.
- Multiple tabs do not automatically share token state; a secure coordination mechanism is needed.
- Some libraries or debugging tools may inadvertently capture tokens in logs or snapshots.

In-memory storage reduces credential persistence, not security isolation from same-origin JavaScript. If an attacker can run code inside the application, they can typically use the application's privileges while that code executes.

### 2.3. When Is It Suitable?

Suitable for SPAs that must call APIs directly, do not need tokens to survive tab closure, and can accept re-authenticating or re-acquiring tokens on reload. A controlled refresh strategy is required, such as single-flight refresh and rotation per AS capabilities. Avoid storing long-lived refresh tokens in global variables accessible to arbitrary modules.

## 3. sessionStorage

sessionStorage stores data per origin and browsing context (typically a tab). Data persists across reloads within that tab and is normally cleared when the tab/window closes. Same-origin JavaScript can read and write to it.

### 3.1. Advantages

- State is generally isolated per tab, reducing accidental sharing across independent tabs.
- Data does not linger as long as localStorage after a tab closes.
- Can be useful for temporary transaction state or non-sensitive tab-bound data.

### 3.2. Risks

- Same-origin XSS can read all sessionStorage values stored by the application.
- Lacks an HttpOnly attribute to prevent JavaScript from reading tokens.
- Data persists across reloads, so it is not transient per-request memory.
- Opening or duplicating tabs may copy initial state depending on browser behavior.
- Should not be relied upon as a security boundary between same-origin applications.

sessionStorage does not automatically prevent CSRF in the way cookies do not automatically prevent XSS. Because JavaScript must read the token to attach an Authorization header, XSS can extract the token or send requests on behalf of the user.

## 4. localStorage

localStorage stores persistent data per origin. Data typically survives browser close/reopen and is shared across tabs of the same origin.

### 4.1. Risks with Tokens

- Same-origin JavaScript can read tokens directly.
- XSS can extract access tokens/refresh tokens and exfiltrate them.
- Tokens can persist for a long time on shared devices or unlocked browser profiles.
- Multiple tabs may refresh the same token concurrently and create race conditions if uncoordinated.
- Data may be backed up, synced, or restored according to browser/profile policies.

localStorage has no HttpOnly flag. There is no way to place a token in localStorage and instruct the browser to block same-origin JavaScript from reading it. Encrypting tokens with a key inside the same JavaScript bundle also fails to create a reliable boundary against XSS, because an attacker can extract the key or invoke the decryption logic.

### 4.2. When Should It Be Avoided?

Avoid storing refresh tokens or long-lived credentials in localStorage, especially for applications handling sensitive data. If persistent session data must be stored for product requirements, assess XSS risks, browser profiles, shared devices, logout, backups, and revocation delays. Prefer storing non-sensitive data; consider a BFF or secure backend session whenever possible.

## 5. IndexedDB and Persistent Browser Stores

IndexedDB is an asynchronous per-origin database capable of storing large amounts of data across browser sessions. It is not a secret vault protected from same-origin JavaScript.

| Characteristic | IndexedDB |
| --- | --- |
| API | Asynchronous, suited for structured data. |
| Scope | Origin and browser profile. |
| Persistence | Persistent until deleted, evicted, or profile removal. |
| JavaScript Access | Yes; same-origin scripts can read data accessible to the app. |
| Token Protection from XSS | No; XSS can call IndexedDB APIs or application logic to retrieve tokens. |

IndexedDB can be useful for offline data explicitly designed for client-side storage, but it should not be called a “secure token vault”. Encrypting data before saving only helps when the key is protected outside the JavaScript environment controlled by an attacker; if both the key and data are accessible from runtime, XSS can still use them.

## 6. Cookies: Browser-Managed Automatic Credential Transmission

Cookies behave differently from web storage: the browser automatically sends matching cookies based on domain/path and SameSite rules whenever requests are made. This is advantageous for session cookies, yet it creates a CSRF attack surface.

### 6.1. Key Cookie Attributes

| Attribute | Effect | Notes |
| --- | --- | --- |
| **Secure** | Sends cookie only over HTTPS connections. | Enable for production session cookies. |
| **HttpOnly** | Prevents JavaScript from reading the cookie via document.cookie. | Does not prevent XSS from issuing requests to which the browser attaches the cookie. |
| **SameSite=Strict** | Restricts sending cookies in many cross-site contexts. | May impact navigation flows returning from an identity provider. |
| **SameSite=Lax** | Allows certain safe top-level cross-site navigations, restricts many other cross-site requests. | Usually a balanced choice for session cookies; test callbacks carefully. |
| **SameSite=None** | Allows cookies in cross-site contexts. | Must pair with Secure; requires strong CSRF protection and clear architectural justification. |
| **Path** | Limits URL paths to which the browser sends the cookie. | Not a reliable security boundary between applications on the same host. |
| **Domain** | Expands cookie scope to matching domains/subdomains. | Avoid setting a broad Domain if unnecessary. |
| **Max-Age / Expires** | Sets cookie lifetime. | Browser cookie expiration does not replace server-side timeouts. |

Session cookie example:

~~~http
Set-Cookie: __Host-app_session=OPAQUE_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The __Host- prefix requires the cookie to have Secure, Path=/, and no Domain attribute. This scopes the cookie strictly to the host. The cookie value should be an opaque session identifier, not an access token or refresh token unless the architecture has a specific rationale and dedicated safeguards.

### 6.2. HttpOnly Does Not Stop XSS Completely

HttpOnly prevents JavaScript from reading the cookie directly. However, if XSS executes in the page, an attacker can still call same-origin endpoints; the browser automatically attaches cookies per cookie rules. Thus, HttpOnly reduces raw cookie theft, but does not prevent attackers from driving the session while XSS is active.

### 6.3. Session Cookies Differ from OAuth Token Cookies

With a BFF, the cookie typically holds a random session ID rather than OAuth tokens. The backend uses the session ID to look up tokens in a server-side store. If the cookie is stolen, an attacker can hijack the browser session; however, tokens never need to enter JavaScript or web storage.

Cookies holding access tokens can work in certain designs, but the browser automatically sends them to matching domains/paths, requiring handling of CSRF, audience, cookie scope, and token leakage. Do not use cookies as a way to merely make every token “HttpOnly” without evaluating the threat model.

## 7. Comparing Storage Options

| Storage Location | Readable by JavaScript? | Automatically Sent with Requests? | Survives Reload? | Notable Risks |
| --- | --- | --- | --- | --- |
| JavaScript memory | Yes | No | Usually no | XSS can read/use runtime tokens. |
| sessionStorage | Yes | No | Yes, within current tab | Readable by XSS; survives reloads. |
| localStorage | Yes | No | Yes, persistent | XSS steals tokens; long-lived; shared across tabs. |
| IndexedDB | Yes | No | Yes, persistent | Accessible by XSS; not a secure vault. |
| HttpOnly Cookie | Not readable via normal JS | Yes, per cookie rules | Per expiry/session | CSRF and session hijacking; XSS can still use the session. |
| BFF session cookie | Opaque cookie not readable by JS | Yes | Per session policy | Requires CSRF protection; backend must protect the token store. |

No option eliminates all risks. Decisions must consider who can read the credential, when it is automatically sent, how long it persists, and how it can be revoked.

## 8. BFF (Backend for Frontend) Architecture

A BFF is a dedicated backend serving a browser application. The browser holds an opaque session cookie; the BFF holds access tokens and refresh tokens server-side. When the browser calls an API, the BFF resolves the session, retrieves the appropriate token, and calls the Resource Server.

~~~mermaid
flowchart LR
    B[Browser] -->|Opaque session cookie| F[BFF]
    F --> S[(Server-side session/token store)]
    F -->|Access token| R[Resource Server]
    R --> F
    F --> B
    A[Authorization Server / OP] <-->|Authorization Code + PKCE / token| F
~~~

### 8.1. Advantages

- OAuth tokens do not need to appear in the JavaScript runtime.
- Refresh tokens can be stored in a server-side secret/session store.
- The browser only holds an opaque session identifier that is easy to revoke on the backend.
- Access token audiences/scopes can be tailored per downstream API.
- Reduces direct token exfiltration via XSS; XSS can still manipulate the app and send requests through the BFF while the session is active.

### 8.2. Risks and Requirements

- Cookies are sent automatically by the browser, so the BFF needs CSRF protection for state-changing requests.
- The session store must be protected, with timeouts, rotation, and revocation capabilities.
- The backend must protect refresh tokens, access tokens, client credentials, and secret managers.
- Do not create arbitrary proxy endpoints letting the browser forward requests to user-supplied URLs; prevent SSRF and confused deputy attacks.
- Enforce permissions at both the BFF and Resource Server; do not treat the BFF as an excuse to skip authorization.
- Clearly define logout, token revocation, and session synchronization across multiple instances.

### 8.3. When to Consider a BFF?

A BFF is generally suitable when data is sensitive, refresh tokens are long-lived, the application requires centralized session control, or the organization has backend operational capability. A pure SPA can work when APIs must be called directly from the browser, provided token presence in runtime is accepted and XSS defenses are hardened.

## 9. Direct SPA Calling APIs

An SPA is a public client: users can inspect the JavaScript code and configuration downloaded to the browser. Do not embed shared client secrets in the bundle. With OIDC/OAuth, use the Authorization Code Flow with PKCE; avoid the Implicit Flow for new applications.

A viable pattern:

1. Generate state, nonce, and PKCE verifier/challenge for the login transaction.
2. Redirect the user to the trusted issuer's authorization endpoint.
3. Handle the callback and validate state; verify the ID token if using OIDC.
4. Exchange the authorization code with the PKCE verifier.
5. Keep the access token in memory if the app must call APIs directly.
6. Refresh only per policy and AS-supported mechanisms; synchronize refreshes across tabs.
7. Clear local state on logout and perform revocation/session termination per design.

PKCE protects the authorization code from being exchanged by parties lacking the verifier. State binds the callback to the initiated transaction; nonce binds the ID token to the OIDC request. These mechanisms do not replace CSRF protection for general application endpoints and do not protect JavaScript from XSS.

### 9.1. Refresh Tokens in the Browser

If the AS issues refresh tokens to public clients, follow the OAuth Security Best Current Practice: refresh tokens must be sender-constrained or use rotation with reuse detection. Verify AS support, absolute/idle lifetime policies, and concurrency handling.

Avoid storing long-lived refresh tokens in localStorage. If they must be kept in the browser, reduce lifetimes, protect storage/runtime, use rotation or sender constraints where supported, enforce single-flight refresh, and implement re-authentication flows. A BFF may be a better choice to avoid persistent credentials in the browser.

### 9.2. Multiple Tabs and Session Synchronization

Multiple tabs can simultaneously detect that an access token is about to expire. If every tab tries to refresh the same rotated refresh token at once, the AS may detect reuse and revoke the token family. Designate a single coordination point for refreshes:

- BFF/server-side session manages a centralized refresh token state.
- One tab/worker coordinates while other tabs wait for the result per design.
- Use Web Locks/BroadcastChannel or suitable synchronization primitives if supported by the browser.
- Do not broadcast raw refresh tokens/access tokens between tabs merely to simplify coordination.

You can broadcast “session changed” or “logout” events without sending credentials. Each tab clears its own state and transitions to the appropriate screen.

## 10. XSS: Shared Risk Across All JavaScript-Accessible Storage

Cross-Site Scripting (XSS) occurs when an attacker causes untrusted JavaScript code to run in the application's origin. The attacker can then access the DOM, call APIs, read web storage, and invoke APIs permitted to the page.

### 10.1. Common Sources of XSS

- Rendering user data as HTML without proper encoding/sanitization.
- Passing untrusted data into dangerous DOM sinks.
- Misconfigured template engines or markdown renderers.
- Compromised dependencies, analytics, or third-party scripts.
- Unvalidated rich text/URLs.
- Overly broad CSPs allowing arbitrary inline scripts or eval.

### 10.2. XSS Mitigation Measures

- Contextual output encoding for HTML, attributes, URLs, JavaScript, and CSS.
- Avoid passing untrusted data to HTML parsers or dangerous DOM sinks.
- Sanitize HTML using an allowlist when rich text is genuinely required.
- Use Content Security Policy with nonces/hashes; avoid unsafe-inline and unsafe-eval whenever possible.
- Use Trusted Types in supported browsers to guard DOM injection sinks.
- Limit third-party scripts, review permissions, and keep dependencies updated.
- Do not put tokens in global variables accessible more broadly than necessary.
- Do not log tokens or expose them via error pages, debug panels, or telemetry.
- Use narrow access token scopes/audiences and short lifetimes to limit impact.

No CSP or output encoding turns localStorage into a secret vault. XSS prevention is the primary defense for any data accessible to JavaScript.

### 10.3. HttpOnly Cookies Under XSS

HttpOnly prevents attackers from reading session cookies directly via JavaScript, yet attackers can still send requests from a compromised page. If the application has sensitive operations, require re-authentication/step-up, CSRF protection, and server-side policy checks. Never treat HttpOnly as a substitute for XSS prevention.

## 11. CSRF: Risk Specific to Cookies

Cross-Site Request Forgery (CSRF) exploits the browser's automatic transmission of cookies in requests to target websites. If a user is logged in, a malicious site can cause the browser to send requests to the application that the user did not intend to initiate.

### 11.1. Defenses

- Set SameSite appropriately; prefer Lax/Strict if application flows allow.
- Use CSRF tokens for state-changing requests when cookies act as credentials.
- Check Origin or Referer against an allowlist for sensitive endpoints.
- Use Fetch Metadata headers as an additional signal layer where appropriate.
- Do not perform state changes via GET.
- Configure CORS accurately; do not reflect arbitrary origins.
- For credentialed cross-origin requests, allow only trusted origins and understand SameSite=None implications.
- Verify CSRF tokens on the server; do not merely hide buttons or rely on JavaScript checks.

### 11.2. CORS Is Not CSRF Protection

CORS controls whether JavaScript from another origin can read responses and whether certain requests require preflight. CORS does not prevent all cross-site requests from being sent; form submissions and simple requests can still reach the server. Therefore, CSRF tokens cannot be replaced solely by configuring CORS.

### 11.3. Limitations of SameSite

SameSite is based on the concept of a site, which is not strictly equivalent to an origin. Subdomains on the same site can fall under the same site context while belonging to different applications. If there are untrusted subdomains or user-controlled content, SameSite alone may be insufficient. Origin checks, CSRF tokens, and domain architecture remain critical.

## 12. OAuth/OIDC Redirects and State Protection

During browser login, protect the redirect transaction:

- Random, unpredictable state bound to the initiated session/transaction and verified on callback.
- PKCE verifier kept confidential within the client context; authorization code is only exchanged with the matching verifier.
- OIDC nonce verified in the ID token if sent in the authentication request.
- Redirect URIs must match registration and never become open redirects.
- Do not log authorization codes, states, verifiers, tokens, or sensitive callback URLs/analytics.
- Clean up the callback URL after processing to reduce the chance of credentials lingering in history/referrers.

State, nonce, and PKCE address different risks in the authorization flow. They do not replace CSRF tokens for normal application actions such as updating profiles, creating transactions, or deleting resources.

## 13. Tokens in URLs, History, and Referrers

Do not place access tokens, refresh tokens, or ID tokens in URL query strings or fragments. URLs can appear in:

- Browser history and bookmarks.
- Server/proxy access logs.
- Analytics and error tracking.
- Referer headers when navigating/loading resources per browser policy.
- Screenshots, clipboards, support transcripts, or shared links.

Authorization Code Flow with PKCE avoids putting access tokens directly in redirect URLs as the legacy Implicit Flow did. Authorization codes are still temporary credentials; callbacks must be processed promptly, validate state/PKCE, and avoid logging. Use an appropriate Referrer-Policy, such as no-referrer or a strict referrer policy, and remove sensitive query parameters from the URL after the callback.

## 14. Service Workers and Browser Extensions

Service workers can intercept requests within an origin's scope and maintain state/caches by design. They are not secure enclaves. If service worker code or same-origin scripts are compromised, attackers can observe requests, caches, or manipulate credentials granted to the application.

Principles:

- Do not store refresh tokens in Cache Storage.
- Do not cache sensitive responses without an explicit policy.
- Protect service worker scripts from XSS/supply-chain compromise.
- Restrict service worker scope and control updates carefully.
- Purge sensitive caches upon logout or session revocation.
- Do not use a service worker as a secret store inaccessible to other JavaScript.

Browser extensions can hold broad privileges depending on user-granted permissions. Web applications cannot control every extension on a device. In enterprise environments, extensions can be governed by device policy; for general users, reduce token lifetimes and privileges to limit impact if a profile is compromised.

## 15. Logout and Browser-Side Credential Cleanup

Logout must handle both local and server-side state:

1. Send a logout request to the backend if using a BFF/session cookie.
2. Backend invalidates the RP session and revokes refresh tokens/grants per policy.
3. Browser clears cookies via Set-Cookie with matching name/path/domain; for HttpOnly cookies, JavaScript cannot delete them directly.
4. SPA clears access tokens/ID tokens from memory and any storage used by the app.
5. Stop refresh loops, background requests, and related workers.
6. Broadcast a logout event to other tabs without leaking tokens.
7. Redirect to the logout/OP logout page if the user chooses to end SSO.

Deleting tokens in the browser does not invalidate copies already exfiltrated elsewhere. Revoking a refresh token does not necessarily invalidate already-issued JWT access tokens immediately if the Resource Server only checks signatures offline. Short access token lifetimes, introspection, denylists, or stateful checks are needed if immediate revocation is required.

## 16. Selection by Scenario

| Scenario | Typically Suitable Architecture | Points to Evaluate |
| --- | --- | --- |
| Sensitive business app with backend | BFF + HttpOnly session cookie | CSRF, server-side token store, session lifecycle, and backend operations. |
| Direct SPA calling APIs, short session | In-memory access token | XSS, refresh strategy, reloads, multi-tab coordination. |
| Browser app needing offline capability | Store non-sensitive offline data; avoid persistent refresh tokens if unneeded | XSS, device profile, encryption key lifecycle, and data sync. |
| Kiosk / shared machine | Short session, in-memory or BFF, strict idle timeout | Automatic logout, data wiping, no persistent tokens. |
| Administrative app | BFF or strictly controlled backend session | Step-up authentication, CSRF, auditing, and short lifetimes. |
| SPA needing long-lived refresh tokens | Consider moving to BFF; if browser-held, strict sender constraint/rotation and XSS controls | Reuse detection, race conditions, storage, and revocation. |

No comparison table replaces a threat model. A well-built SPA can be safer than a poorly implemented BFF; a BFF reduces token theft risk yet remains vulnerable to CSRF or session hijacking if cookies and server-side sessions are poorly configured.

## 17. Architecture Example: BFF Holding Tokens

An HR portal needs to call a profile API and a payroll API. The browser does not need to see access tokens for either API. The BFF holds tokens per session and returns only permitted data:

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant F as BFF
    participant AS as Authorization Server
    participant P as Profile API
    participant S as Payroll API

    U->>B: Open HR portal
    B->>F: Login request
    F->>AS: Authorization Code Flow + PKCE
    AS-->>F: Authorization code
    F->>AS: Exchange code and verify OIDC response
    AS-->>F: Access token / refresh token / ID token
    F-->>B: Set-Cookie opaque session (HttpOnly, Secure)
    B->>F: GET profile with cookie
    F->>F: Verify session and policy
    F->>P: Call Profile API with access token
    P-->>F: Permitted profile
    F-->>B: Return only necessary data
    B->>F: GET salary info with cookie
    F->>F: Check sensitive permissions / step-up
    F->>S: Call Payroll API with appropriate token
    S-->>F: Policy-compliant data
    F-->>B: Return permitted response
~~~

In this pattern, the browser still requires CSRF protection because cookies are sent automatically. XSS can still call the BFF on behalf of the user within an active session, so XSS prevention and server-side authorization remain necessary. The benefit is that OAuth tokens do not reside in localStorage/sessionStorage or regular JavaScript runtime.

## 18. Architecture Example: SPA Holding Access Token in Memory

An internal SPA calls APIs directly and does not need sessions to survive closing the tab. The client uses Authorization Code Flow with PKCE, verifies the OIDC response, keeps the access token in memory, and stores no persistent refresh token.

~~~mermaid
flowchart TD
    A[Browser SPA] --> B[Authorization Code + PKCE]
    B --> C[Authorization Server]
    C --> D[Token response]
    D --> E[Access token in-memory]
    E --> F[API request with Authorization Bearer]
    F --> G[Resource Server verifies token and policy]
    G --> H[Response]
    H --> A
    I[XSS prevention: CSP, encoding, Trusted Types, dependency review] --> A
    J[Short token lifetime + refresh coordination] --> E
~~~

If the application needs a refresh token, it must evaluate rotation/sender constraints, tab concurrency, and timeout handling. On reload, the in-memory token is lost; the application may need to re-authorize or use an AS-supported mechanism to obtain new tokens. Do not fix reloads by blindly moving refresh tokens into localStorage without assessing risk.

## 19. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Treating localStorage as a secret vault | XSS reads access/refresh tokens and exfiltrates them. | Avoid long-lived credentials; consider BFF or in-memory. |
| Treating sessionStorage as safe from XSS | Same-origin scripts can still read the data. | Prevent XSS; do not rely on storage APIs as security boundaries. |
| Treating in-memory as immune to XSS | Attackers can read or use tokens while the page runs. | CSP, encoding, reduce permissions/lifetimes, and protect dependencies. |
| Putting access tokens in cookies without CSRF defense | Browser automatically sends credentials in cross-site requests. | SameSite, CSRF tokens, Origin/Fetch Metadata, and no state-changing GETs. |
| Thinking HttpOnly prevents XSS from acting on the session | XSS can still call endpoints using automatically sent cookies. | Prevent XSS and enforce server-side authorization. |
| Using SameSite=None without Secure/CSRF controls | Cross-site cookies can be abused. | Enable only when needed; enforce Secure and full CSRF protection. |
| Storing refresh tokens in IndexedDB because it is “harder to read” | XSS still accesses same-origin IndexedDB. | Do not treat IndexedDB as a secure vault. |
| Broadcasting tokens across tabs | Credentials exposed to more contexts than necessary. | Broadcast state only; coordinate refresh safely. |
| Putting tokens/codes in URLs | Exposed via history, logs, referrers, and analytics. | Authorization Code + PKCE; keep tokens out of URLs. |
| Treating PKCE as defense against all CSRF | Other application endpoints remain vulnerable to CSRF. | Use state for authorization responses and CSRF tokens for app requests. |
| Treating CORS as CSRF protection | Cross-site requests can still be sent. | Enforce dedicated CSRF checks. |
| Not deleting server-side session on logout | Stolen cookies remain usable. | Invalidate backend session records and clear cookies. |
| Assuming revoking a refresh token immediately invalidates JWT access tokens | APIs may accept old tokens until exp. | Use short lifetimes, introspection, or stateful checks when needed. |

## 20. Implementation Checklist

**Threat Model and Architecture**

- [ ] Identify assets to protect: access tokens, refresh tokens, ID tokens, session cookies, and app data.
- [ ] Assess whether attackers can execute same-origin JavaScript, send CSRF, read browser profiles, or control dependencies.
- [ ] Consider a BFF if the browser does not need to hold OAuth tokens directly.
- [ ] Never embed client secrets in SPAs or browser applications.
- [ ] Choose storage based on lifetime, accessibility, and offline needs.

**Tokens and Storage**

- [ ] Do not store long-lived refresh tokens in localStorage when safer options exist.
- [ ] Do not treat sessionStorage/IndexedDB/in-memory as XSS boundaries.
- [ ] If an SPA holds tokens, prefer in-memory and narrow scopes/audiences/lifetimes.
- [ ] If public clients receive refresh tokens, use rotation/reuse detection or sender constraints per AS support.
- [ ] Never place access tokens, refresh tokens, ID tokens, or authorization codes in URLs/logs/analytics.
- [ ] Implement single-flight refresh and multi-tab handling.

**Cookies and CSRF**

- [ ] Session cookies use Secure, HttpOnly, and appropriate SameSite.
- [ ] Prefer host-only cookies; consider the __Host- prefix.
- [ ] Enforce CSRF token/Origin validation for state-changing actions.
- [ ] Never change state via GET.
- [ ] CORS allows only trusted origins; never treat CORS as CSRF protection.
- [ ] Delete cookies with matching attributes and invalidate server-side sessions on logout.

**XSS and Operations**

- [ ] Enforce contextual output encoding and allowlist sanitization.
- [ ] Use CSP with nonces/hashes; limit inline/eval.
- [ ] Review dependencies, third-party scripts, and service workers.
- [ ] Never log tokens, cookies, PKCE verifiers, device codes, or sensitive session data.
- [ ] Implement timeouts, session rotation, revocation, and auditing.
- [ ] Test XSS, CSRF, token theft, multi-tab refresh, logout, and revocation propagation.

Choosing token storage must follow the threat model. Web storage and JavaScript memory can all be read by same-origin code; HttpOnly cookies reduce JavaScript cookie reading, yet browsers send cookies automatically, requiring CSRF defense. For sensitive applications, a BFF holding OAuth tokens on the server and issuing opaque session cookies typically narrows the token exposure surface. Regardless of architecture, XSS prevention, token validation, server-side authorization, lifetime limits, and clear logout/revocation flows remain essential.