# Browser storage — Choosing and protecting where data is stored in the browser

A web application needs to preserve login state as users navigate across pages, cache data for reuse, and store UI preferences. Browsers provide several storage mechanisms: cookies, Web Storage, IndexedDB, Cache Storage, and JavaScript memory. They differ in how data is transmitted, access scope, and lifecycle. Choosing the wrong storage location can expose tokens via XSS, introduce CSRF vulnerabilities, or leave sensitive data persisted longer than intended.

This lesson belongs to the **Cookies and browser** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** course. Its contents connect browser storage with credentials, passwords, MFA, passkeys, tokens, sessions, identity federation, and account recovery. The focus is on understanding origin/site boundaries, selecting appropriate storage, protecting authentication data, and designing a secure storage lifecycle.

## 1. Learning outcomes

After this lesson, learners can:

- Distinguish cookies, localStorage, sessionStorage, IndexedDB, Cache Storage, and JavaScript memory.
- Explain the differences between origin, site, domain, and path, and how they affect data access.
- Evaluate suitable storage locations for session identifiers, access tokens, refresh tokens, personal data, and non-sensitive caches.
- Design cookies with appropriate `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, lifetime, and prefix settings.
- Analyze the impacts of XSS, CSRF, malware, extensions, shared browser profiles, and third-party contexts.
- Build logout/clear-site-data flows and handle leftover data after account revocation.
- Write test criteria proving sensitive data is not stored, transmitted, or retained outside policy.

## 2. What is browser storage?

**Browser storage** is the collection of mechanisms a web application can use to persist data on the browser side. Not every mechanism is a "secret vault"; many are built for application data and are readable by JavaScript running in the same origin.

| Mechanism | Lifecycle/scope | Readable by same-origin JavaScript? | Automatically sent with HTTP requests? |
| --- | --- | --- | --- |
| Cookie | By domain/path, expiration, and cookie policy | Yes, except `HttpOnly` cookies | Yes, if domain/path/SameSite/secure match |
| localStorage | Persists across sessions by origin until cleared | Yes | No |
| sessionStorage | Scoped by origin and browsing context/tab; typically cleared when the tab closes | Yes | No |
| IndexedDB | Asynchronous database scoped by origin, more durable storage | Yes | No |
| Cache Storage | Caches request/response pairs, typically managed by a Service Worker | Yes, per origin/service worker access | Not auto-sent like cookies; can be used by a Service Worker to respond to requests |
| JavaScript memory | Within the lifetime of the page/worker/context | Yes within that context | Not auto-sent; the application can attach it to requests |

Exact behaviors may be affected by private browsing modes, quotas, browser policies, partitioning, and user data clearing. Browser storage should not be treated as the sole durable store for critical state or as a safe place against malware running with user privileges.

## 3. Origin, site, and access scope

### 3.1. Origin

An origin is defined by the tuple **scheme, host, and port**. For example:

- `https://app.example.test` and `http://app.example.test` are different origins.
- `https://app.example.test` and `https://api.example.test` are different origins.
- `https://app.example.test:443` and `https://app.example.test:8443` are different origins.

Web Storage and IndexedDB are partitioned by origin. Under the same-origin policy, a script at `app.example.test` cannot directly read the localStorage of `api.example.test`.

### 3.2. Site and cookies

The concept of site in SameSite cookie policy is usually based on schemeful site and registrable domain (eTLD+1), unlike origin. Two subdomains can be different origins yet be treated as same-site in certain contexts. Therefore, same-site does not mean the same application or the same trust level.

Cookies have Domain/Path attributes determining which requests can carry them. Cookies are not bound by port the way Web Storage origins are. A cookie with a broad Domain like `.example.test` can be sent to many subdomains; if one subdomain is compromised, the impact radius may be larger than expected.

### 3.3. Boundaries do not equate to trust

The same-origin policy prevents scripts from another origin from directly reading data, yet XSS executing right inside the valid origin can read localStorage/IndexedDB and issue requests with the user's privileges. An HttpOnly cookie prevents scripts from reading the cookie value, yet XSS can still call APIs where the browser attaches the cookie automatically. Hence, no single storage property replaces XSS prevention and server-side access control.

## 4. Cookies: storage and automatic transmission mechanism

Cookies are name/value pairs with attributes created by a server or script. The browser can automatically send matching cookies in the `Cookie` header when a request satisfies domain, path, secure, and SameSite conditions.

Example response:

```http
Set-Cookie: __Host-session=opaque-random-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Example subsequent request:

```http
GET /account HTTP/1.1
Host: app.example.test
Cookie: __Host-session=opaque-random-id
```

The illustrative value is not an active session ID. For session cookies, use a random identifier carrying no personal data; the server looks up session state. Avoid embedding roles, emails, long-lived tokens, or sensitive data in a cookie simply because the cookie is signed.

### 4.1. Key attributes

| Attribute | Meaning | Recommendation for session cookies |
| --- | --- | --- |
| `Secure` | Sends the cookie only over a secure HTTPS channel | Enable in production |
| `HttpOnly` | Prevents JavaScript from reading the cookie via `document.cookie` | Enable for session identifiers |
| `SameSite` | Controls sending the cookie in certain cross-site contexts | Choose Strict/Lax/None based on flow and threat model |
| `Path` | Restricts request paths receiving the cookie | Typically `/` for app-wide sessions |
| `Domain` | Expands cookie scope to matching domains/subdomains | Omit if subdomain sharing is unnecessary |
| `Expires` / `Max-Age` | Browser-side cookie lifetime | Align with session policy; server must still check expiry/revocation |

**Note:** `HttpOnly` does not stop XSS from performing actions using the current session. It primarily stops scripts from directly reading the cookie value. `Secure` does not protect the cookie if the device or server is compromised. `SameSite` mitigates several forms of CSRF but does not replace all CSRF defenses.

### 4.2. SameSite

- **Strict:** the cookie is sent only in same-site contexts; stronger protection against many cross-site navigations, though it may interrupt certain external login/navigation flows.
- **Lax:** generally allows the cookie in certain safe top-level navigations such as GET; fits many web sessions, though not a complete shield.
- **None:** allows the cookie in cross-site contexts; requires `Secure` in modern browsers. Use only when architecture genuinely requires it, such as certain embedded/federated flows, paired with proper CSRF protection.

SameSite is evaluated by site rather than origin alone. A compromised subdomain may still be same-site with the main application. CSRF tokens, Origin/Referer checks, and subdomain privileges must also be considered.

### 4.3. Cookie prefixes

Prefixes enable browsers to enforce stricter constraints when accepting cookies:

- `__Secure-`: the cookie must be set from a secure context and have the Secure attribute.
- `__Host-`: the cookie must have Secure, Path=/, and no Domain; this scopes the cookie to the specific host.

Example:

```http
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Prefixes do not replace server-side verification. Verify target browser support and configure cookies properly; a cookie name does not make its value secret by itself.

### 4.4. Session cookies and persistent cookies

Session cookies typically omit explicit Expires/Max-Age and may be cleared when the browsing session ends; persistent cookies have a browser-side storage lifetime. However, a "session cookie" does not mean the server session never expires, and tab/browser session-restore behavior varies across browsers. The server must enforce idle timeout, absolute timeout, and revocation independently of cookie lifetime.

## 5. localStorage and sessionStorage

Web Storage offers a simple, synchronous API for JavaScript:

```js
localStorage.setItem("theme", "dark");
const theme = localStorage.getItem("theme");

sessionStorage.setItem("wizard-step", "2");
const step = sessionStorage.getItem("wizard-step");
```

### 5.1. localStorage

- Data persists across reloads and typically across closing/reopening the browser until deleted.
- Scoped by origin; tabs on the same origin share the same localStorage.
- Readable/writable by same-origin JavaScript.
- Not automatically sent in HTTP requests.

Suitable for UI preferences, non-sensitive state, and regenerable data. Long-lived access tokens/refresh tokens or authentication secrets should not be stored in localStorage when safer architectural choices exist.

### 5.2. sessionStorage

- Scoped by origin and browsing context/tab; tabs typically have separate sessionStorage areas.
- Data is generally cleared when the tab/browsing context closes.
- Readable/writable by same-origin JavaScript.
- Not automatically sent in requests.

sessionStorage reduces persistence duration compared to localStorage in many situations, yet remains vulnerable to XSS. A malicious script running in the tab can read tokens or sensitive data stored there.

### 5.3. Why not store tokens in Web Storage?

If XSS occurs, an attacker can run same-origin JavaScript and read localStorage/sessionStorage. A stolen bearer token can be used from another device until it expires or is revoked. CSP, Trusted Types, and output encoding help reduce XSS, but do not turn Web Storage into a secret vault.

If an application needs tokens in the browser, consider:

- Using a backend-for-frontend (BFF): the server holds OAuth tokens; the browser only holds a protected session cookie.
- If a BFF cannot be used, keeping short-lived access tokens in memory when appropriate and designing secure refresh/re-auth flows.
- Never storing long-lived refresh tokens in localStorage.
- Restricting third-party dependencies/scripts, hardening CSP, and controlling the supply chain.
- Having logout/revocation mechanisms and token-leak response procedures.

## 6. IndexedDB, Cache Storage, and Service Workers

### 6.1. IndexedDB

IndexedDB is an asynchronous database in the browser suited for structured data, offline data, or larger volumes than Web Storage. It can store objects/blobs and supports transactions.

IndexedDB remains origin-scoped and accessible to same-origin JavaScript. If XSS occurs, an attacker can read or modify data stored there by the application. Do not store private keys, refresh tokens, or long-lived secrets simply because IndexedDB is a database.

### 6.2. Cache Storage

Cache Storage stores Request/Response pairs commonly used with Service Workers to support offline functionality/performance. If cached responses contain private data or tokens, that data can persist after the user logs out or switches accounts.

- Only cache public data or private data covered by an explicit policy.
- Avoid caching responses containing credentials, reset links, financial data, or sensitive profiles unless necessary.
- Use appropriate Cache-Control headers and explicitly manage Service Worker caches.
- On logout/account switch, purge user-scoped caches if personal data was cached.
- Do not treat `Clear-Site-Data` as the sole mechanism; manage application-controlled caches directly.

### 6.3. Service Workers

A Service Worker can intercept network requests, cache responses, and run outside the page lifecycle. If a Service Worker script is replaced or has vulnerabilities, it can read/modify requests/responses within its controlled origin scope.

Managing Service Workers requires:

- Serving the script over HTTPS and controlling updates.
- Keeping scope narrow; do not allow untrusted scripts to control sensitive parts of the application.
- Not caching tokens or sensitive responses by default.
- Planning for Service Worker update/revocation during incidents.
- Testing offline behavior, logout, account switching, and data deletion.

## 7. What should be stored where?

There is no single best storage choice for every type of data. Choose based on sensitivity, lifetime, transmission method, and XSS/CSRF risks.

| Data | Typical appropriate location | Notes |
| --- | --- | --- |
| Web session ID | Secure + HttpOnly + SameSite cookie, server-side session store | Use random values; server manages expiry/revocation |
| OAuth access token | BFF/server-side if possible; short-lived memory in some SPAs | Do not log, no URLs, minimal scope/audience/TTL |
| Refresh token | Backend or client-appropriate secure storage | Strictly protected, rotation/reuse detection/revocation |
| UI preferences | localStorage or non-sensitive cookie | No secrets or unnecessary personal data |
| Temporary wizard state | sessionStorage or memory | May be lost when tab closes; never use as proof of privilege |
| Offline data | IndexedDB/Cache Storage per policy | Consider data remaining after logout and on shared devices |
| Public static assets | Cache Storage/browser cache | Cacheable with proper versioning and integrity |
| Private keys/passkeys | Platform authenticator/OS keystore/secure hardware | Never export keys into Web Storage |
| Passwords | Never stored client-side after submission | Use password managers; server stores dedicated password hashes |
| Reset tokens | Short-lived flow, not persisted in storage | Avoid logs/history/referrer; single-use and expiring |

### Quick decision rules

1. If data is a long-lived authentication secret, do not assume browser JavaScript storage is suitable.
2. If data needs to be sent automatically by the browser with requests, cookies may fit, provided CSRF is addressed.
3. If data does not need automatic transmission, Web Storage/IndexedDB avoids certain cookie-based CSRF risks but retains XSS risk.
4. If sensitive data must persist long-term, consider keeping it on the server and storing only a protected session handle in the browser.
5. If the app supports offline mode, explicitly define what is cached, who can read it on the device, and how it is wiped on logout.

## 8. How do XSS and CSRF affect storage?

### 8.1. XSS

Cross-site scripting occurs when untrusted content is injected into a page without safe handling, causing malicious scripts to execute in the application's origin.

Consequences by storage type:

- localStorage/sessionStorage: scripts can read tokens and data.
- IndexedDB: scripts can query or modify data within the origin scope.
- HttpOnly cookies: scripts cannot read the cookie directly, yet can send requests with the cookie via the browser and read responses absent other defenses.
- Cache/Service Worker: scripts can interact with data/caches within the origin's permission scope.

XSS prevention:

- Contextual output encoding and using safe DOM APIs.
- Avoiding `innerHTML` with untrusted data; using `textContent` when appropriate.
- Strict CSP, restricting inline/eval and third-party scripts.
- Trusted Types where supported by the ecosystem.
- Dependency control, template reviews, and XSS testing.
- Reducing the value of stealable tokens: BFF, short-lived tokens, sender constraints, and revocation.

### 8.2. CSRF

Cross-site request forgery exploits the browser automatically sending cookies to a site when request conditions match. An attacker can trick a logged-in user into sending state-changing requests.

Measures:

- Appropriate cookie SameSite settings.
- CSRF tokens for state-changing requests.
- Origin/Referer validation per policy.
- Never using GET to modify data.
- Requiring re-authentication/step-up for sensitive actions.

Web Storage is not automatically attached to requests, reducing cookie-based auto-send CSRF, but tokens in Web Storage can be stolen via XSS. **One cannot conclude localStorage is safer than cookies in all cases**; the two mechanisms shift risk differently.

## 9. Cookies and tokens in a BFF architecture

A common web pattern is for the browser to communicate with a backend-for-frontend (BFF) via a session cookie, while the BFF keeps OAuth access/refresh tokens server-side:

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant F as BFF
    participant AS as Authorization Server
    participant API as Resource API
    U->>B: Log in
    B->>F: Start session
    F->>AS: Authorization Code + PKCE
    AS-->>F: Tokens per grant
    F-->>B: HttpOnly/Secure session cookie
    B->>F: Request with cookie
    F->>F: Verify session + CSRF
    F->>API: Send access token from server
    API-->>F: Data
    F-->>B: Response
```

Benefit: JavaScript in the browser does not need to read OAuth tokens. However, the BFF can still be driven by XSS through browser requests; because cookies are sent automatically, CSRF protection is required. The BFF must protect its token store, session store, TLS, and authorization. A BFF is not an absolute shield, but a way to reduce client-side exposure of long-lived tokens.

## 10. Logout and clearing browser storage

Logout must be handled on both client and server:

1. Send an authenticated, CSRF-protected logout request.
2. Server revokes the session, refresh tokens, or related tokens per policy.
3. Server sends `Set-Cookie` clearing the cookie with exact Domain/Path.
4. Client clears application data in localStorage/sessionStorage if stored.
5. Delete private data from IndexedDB and Cache Storage by user/session scope.
6. Clear in-memory state, close related channels/workers if needed, and navigate to a logged-out state.
7. If using SSO, execute the IdP/RP logout flow according to the scope selected by the user.

Clearing browser storage does not revoke tokens already copied elsewhere. Conversely, revoking server-side while leaving personal data in IndexedDB/cache on a shared device can still expose information to the next user.

### Clear-Site-Data

The `Clear-Site-Data` header can instruct the browser to wipe categories of origin data, such as cache/cookies/storage depending on directives and browser support. It is a supplementary tool, not a replacement for server-side revocation. It may wipe unrelated application data or miss data managed by custom application mechanisms; test thoroughly before broad adoption.

Illustrative example:

```http
Clear-Site-Data: "cache", "cookies", "storage"
```

Use only when genuinely intending to clear the corresponding origin data and after impact assessment. Consider subdomains, cookie domains, Service Workers, and UX.

## 11. Threats and controls

| Threat | Related storage/boundary | Controls |
| --- | --- | --- |
| XSS reading tokens | localStorage, sessionStorage, IndexedDB | Output encoding, CSP, Trusted Types, reduced token exposure, BFF |
| XSS abusing HttpOnly cookies | Cookies auto-sent on requests | CSRF protection, CSP/XSS defense, step-up, server-side authorization |
| CSRF | Cookies auto-sent cross-site | SameSite, CSRF tokens, Origin/Referer validation, POST for state changes |
| Cookie tossing/fixation | Domain/path and session ID | `__Host-` prefix, host-only cookies, rotate session ID, check duplicate cookies |
| Subdomain takeover | Broad Domain cookies, same-site context | Omit Domain unless needed, DNS/subdomain hygiene, split trust |
| Token leakage via URL/logs | Query strings, referrer, proxy logs | Authorization headers, log redaction, Referrer-Policy, no-store |
| Shared browser profile | Persistent storage, cache, cookies | Full logout, clear private data, short lifetimes, shared-device guidance |
| Service Worker compromise | Cache/request interception | Script control, narrow scope, safe updates, purge cache when needed |
| Third-party script compromise | Scripts executing in app origin | Minimize third-party scripts, CSP/SRI, dependency review |
| Stale data after logout | IndexedDB, Cache Storage, localStorage | User-scoped deletion, server revocation, test account switching |
| Malicious browser extension | DOM, storage, requests, and clipboard | Minimize client-side secrets, device management, alerts, and endpoint protection |

## 12. Real-world scenario: personal profile application

An application allows users to view profiles and download documents. Initially, the team stored access tokens in localStorage, used analytics cookies, and cached all GET responses to improve speed.

### Problems

- An XSS flaw on a comment page can read the access token and exfiltrate it.
- Cache Storage retains profile responses after the user logs out.
- A session cookie with a broad Domain allows a marketing subdomain to affect the cookie scope.
- Logout only clears localStorage while refresh tokens remain valid on the backend.
- The browser automatically sends cookies in some cross-site requests; the email-update endpoint lacks CSRF protection.

### Improved design

1. Move access/refresh tokens to a BFF if appropriate; the browser only keeps a host-only, Secure, HttpOnly session cookie with appropriate SameSite.
2. Protect all state-changing requests with CSRF tokens/Origin validation.
3. Only cache public resources; private profile responses use a no-cache policy or controlled private caching.
4. On logout, the server revokes sessions/refresh tokens; the client clears user-scoped storage/caches.
5. Narrow cookie Domain or use `__Host-` cookies to avoid unnecessary subdomain sharing.
6. Fix XSS via output encoding, CSP, dependency controls, and testing.

## 13. Browser storage design checklist

Before putting any data into browser storage, answer:

- Is the data a credential, token, private key, reset link, or sensitive information?
- Does same-origin script need to read this data?
- Does the browser need to automatically attach this data to requests?
- How long does the data persist and who else can reuse it on the device?
- If XSS occurs, what can an attacker obtain? If CSRF occurs, what can an attacker do?
- Could the data end up in backups, caches, history, crash reports, or extensions?
- How do logout, account switching, password resets, and session revocation delete/revoke the data?
- Do subdomains share the same trust level? Can cookie Domain be narrowed?
- Does the application handle browser privacy modes, partitioned storage, and third-party cookie policies?

## 14. Acceptance criteria and testing

| Scenario | Expected result |
| --- | --- |
| Session cookie created | Has Secure, HttpOnly, appropriate SameSite; host-only or `__Host-` when possible |
| JavaScript attempts to read session cookie | Cannot read HttpOnly value |
| Insecure HTTP request | Secure cookie is not sent |
| Cross-site state-changing request | Blocked by appropriate SameSite/CSRF/Origin policy |
| XSS script runs in origin | Cannot read long-lived OAuth tokens since tokens are not stored in Web Storage by design |
| localStorage/sessionStorage holds UI preferences | Contains no passwords, refresh tokens, or secrets |
| Logout on shared device | Server revokes session; browser clears cookies and stored private data |
| User A logs out then User B logs in | B does not see A's cached/IndexedDB data |
| Private profile response caching | Not served to another user after logout/account switch |
| Host-only cookie and subdomain | Subdomain cannot set/overwrite the main host's `__Host-` cookie per browser rules |
| Token appears in URL or logs | Stripped/redacted; does not leak via referrer/analytics |
| Service Worker update | Only controlled scripts activate; sensitive caches handled per policy |
| Clear-Site-Data enabled | Only clears selected data within expected scope; does not replace server-side revocation |
| Refresh token revoked | Cannot obtain a new access token regardless of whether browser storage was cleared |

### Operational metrics

Track confirmed CSRF/XSS bugs, tokens detected in logs/URLs, percentage of cookies missing protective attributes, unintended caching of sensitive responses, logout/storage-clear failures, and session revocation time. Never record raw cookie/token values or personal data to build metrics.

## 15. Self-check exercise

A public service portal has a web app and a BFF. The application stores language preferences, access tokens, unsent form drafts, and copies of some documents for offline support. Users may log in from public computers.

Tasks:

1. Choose the storage location for each data type: session cookie, access token, language preference, draft form, and offline documents.
2. Explain why HttpOnly cookies still need CSRF protection and why localStorage is unsuitable as a token secret vault.
3. Design the session cookie with appropriate attributes and justify the SameSite choice.
4. Describe logout on a public computer: server revocation, cookie deletion, clearing IndexedDB/Cache Storage, and SSO handling.
5. List the risks when a marketing subdomain and the main application share a cookie Domain.
6. Write at least five test cases demonstrating that the previous user's data does not appear when the next user logs in on the same browser profile.

**Grading hint:** A good answer must distinguish XSS and CSRF risks, understand that cookies are auto-sent whereas Web Storage is readable by JavaScript, and describe the post-logout data lifecycle and server-side revocation. No storage mechanism is automatically safe merely because of its name or API.

---

**Remember:** choose browser storage by **sensitivity, how data is accessed/sent, lifecycle, and threat model**. Session cookies need security attributes and CSRF protection; Web Storage/IndexedDB are easily read by same-origin scripts; Cache/Service Workers can retain data after logout. Minimize client-side secrets, protect the origin, revoke server-side, and wipe private data in lockstep with the account lifecycle.
