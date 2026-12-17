# Sensitive Data in Browser Storage, URLs, and Client-Side Resources

## 1. A Vulnerability Can Exist Right After an API Returns 200 OK

Suppose an account management app has an authentication API that returns an access token and user info. The frontend reads the token from the response, saves it into `localStorage` for convenience, and logs the user object to `console.log` while debugging. When navigating to the profile page, the app appends the email and recovery code into the URL query string, then embeds a third-party analytics script. The user logs out, yet records in storage, caches, or previously opened URLs are never cleaned up per policy.

In that scenario, **the API may already enforce HTTPS and proper authentication**, yet data remains exposed **on the client side**. The leak does not necessarily live in a SQL query or an erroneous HTTP response; it can arise when **the browser retains, copies, puts into URLs, displays, or forwards sensitive data**.

This lesson belongs to the **Browser Security** chapter of the **DEVSECOPS_SAST_DAST** module. The module teaches how to distinguish **SAST** (source code analysis with Semgrep/CodeQL) from **DAST** (testing running apps with OWASP ZAP), read and verify findings, handle false positives, and integrate checks into CI/CD. For client-side data, SAST locates dangerous storage and propagation calls; DAST paired with browser tests observes **what values actually appear in URLs, network traffic, cookies, storage, and downloaded assets**.

### Learning Objectives

After this lesson, learners will be able to:

1. Classify sensitive data and browser retention surfaces: **JavaScript heap, DOM, Web Storage, IndexedDB, Cache Storage, HTTP cache, cookies, URLs, and navigation history**.
2. Explain why **in-memory state, `sessionStorage`, `localStorage`, and `HttpOnly` cookies** offer different protection properties—never treating any single store as a silver bullet.
3. Identify information leak paths via **query/path/fragment, `Referer`, links/redirects, analytics, static assets, source maps, Service Workers, and third-party scripts**.
4. Design frontends/backends that minimize lifetime and copies of sensitive data, protect tokens, and apply proper cache policies.
5. Build safe staging checks using browser developer tools, OWASP ZAP, and automated tests with synthetic data.
6. Triage **verified leaks**, false positives, coverage gaps, and risks outside automated scanners' visibility.
7. Integrate client-side exposure checks into CI/CD, archive redacted reports, and build regression tests for critical cases.

## 2. Identifying Which Data Must Be Protected in the Browser

Not every datum in a browser is a secret. Sensitivity depends on identifiability, access privileges, validity window, API contracts, and data protection policies.

| Category | Examples | Risk If Placed in Wrong Surface |
|---|---|---|
| **Credentials and tokens** | Passwords, OTPs, access/refresh tokens, session IDs, recovery codes, API keys | Session/account takeover or unauthorized credential reuse. |
| **Personal data** | Email, phone, address, health info, government IDs | Privacy exposure, tracking, or re-identification. |
| **Access-controlled data** | Invoices, balances, HR records, other-tenant documents | Exposure across roles, objects, or tenants. |
| **Internal metadata** | Admin URLs, private configs, stack traces, build keys | Helps infer system internals or leaks secrets. |
| **Inferred data** | Order IDs tied to a user, medical status, internal pricing | Can become sensitive when combined with other data. |
| **Non-sensitive info** | Theme, UI language, public display modes | Permitted client-side per policy; still evaluate integrity. |

### 2.1. Data Sources Extend Beyond Password Inputs

Sensitive data can enter from:

- Login, password change, MFA, and profile forms.
- Post-auth JSON API responses, including **fields never rendered in the UI**.
- Post-login callback URLs, invite links, password resets, or deep links.
- Tokens stored/refreshed by auth SDKs.
- Data passed via `postMessage`, `BroadcastChannel`, Web Workers, or Service Workers.
- Runtime config scripts, pre-rendered HTML (SSR/hydration), static assets, or JavaScript bundles.
- Offline/PWA apps storing prior responses, files, or messages.

SAST must trace **source → transformation → storage/transmission/display**. DAST must verify a runtime path **actually carries sensitive values in the tested context**.

## 3. Map of Client-Side Data Regions

```mermaid
flowchart TD
    A["Form / API response / auth callback"] --> B["JavaScript runtime and DOM"]
    B --> M["Variables, state, closures, heap"]
    B --> U["URL / history / navigation"]
    B --> W["localStorage / sessionStorage"]
    B --> I["IndexedDB / Cache Storage / Service Worker"]
    B --> C["Cookies / HTTP cache"]
    B --> S["Console / telemetry / third-party script"]
    U --> N["Server logs, analytics, links, Referer per policy"]
    I --> O["Offline resources and stored data"]
    C --> R["Subsequent requests / cache"]
```

This diagram illustrates **paths data can traverse**, not that every app uses all of them. Each location has its own lifecycle, scope, and controls.

### 3.1. Comparing Storage Locations

| Storage Location | Typical Lifecycle / Properties | Risks and Limits |
|---|---|---|
| **JS variables / React state** | Lives in heap while page/app runs; may linger via closures, components, library caches. | Same-origin scripts can access if code exposes references; XSS can exploit data/API access. |
| **DOM and HTML attributes** | Lives while node remains on page; visible in Elements/DOM snapshots. | Data placed in `data-*`, hidden inputs, or rendered HTML remains present on client. |
| **`sessionStorage`** | Scoped to origin and tab context; survives reloads and sometimes tab restoration. | Readable by same-origin JS; not guaranteed wiped on tab close or logout. |
| **`localStorage`** | Scoped to origin and persists across browser sessions unless cleared. | Accessible to same-origin scripts; long-lived tokens expand exposure window. |
| **IndexedDB** | Browser database storing sizable objects/blobs across sessions. | Can retain PII, files, or stale responses; requires user-scoped lifecycle and cleanup. |
| **Cache Storage API** | Managed by pages/Service Workers; stores request/response pairs. | Private JSON responses can be cached if code writes them there. |
| **HTTP cache** | Browser and shared caches honor HTTP caching directives depending on response type. | Sensitive responses may be kept or reloaded from cache if policy is missing/wrong. |
| **Cookies** | Scoped by domain/path/expiry and flags; sent per cookie rules. | Non-`HttpOnly` readable by JS; `HttpOnly` still auto-sent by browser on matching requests. |
| **URL, history, and referrer** | Appears in address bar, history, bookmarks, logs, analytics, navigation. | Query/path propagate widely across systems; fragments behave differently yet are no secret vault. |

**No single option is “always safest” for every data type.** For session credentials, a BFF architecture with `HttpOnly` cookies typically reduces holding tokens in JavaScript, yet still demands CSRF, XSS, and server-side authorization defenses. For intentional offline data, IndexedDB/Cache Storage may be needed alongside explicit per-user retention/cleanup policies.

## 4. Sensitive Data in JavaScript Memory and the DOM

### 4.1. What Does “Memory-Only” Actually Help With?

An app may hold access tokens strictly in memory to avoid persisting them in `localStorage`. This **reduces long-lived copies** and limits post-tab-close token recovery, yet does not create secret memory immune to scripts:

- Legitimate JS or XSS running in the origin can abuse APIs/DOM/state within script capabilities.
- Tokens can linger inside closures, state-management caches, debuggers, or uncollected objects.
- Browsers/tabs may restore or keep pages in **back-forward cache (BFCache)** depending on browser/version; never rely on navigation to erase data.
- JavaScript cannot guarantee zeroing every memory byte; `variable = null` merely drops a language-level reference.

**Principle:** hold data in memory **at the right place, duration, and necessity**—never declare memory-only immune to XSS.

### 4.2. Never Send Unneeded Data Down to the Browser

An API returns:

```json
{
  "id": "user-test-17",
  "displayName": "Test Account",
  "email": "lab-user@example.test",
  "passwordHash": "<internal-value>",
  "resetToken": "<internal-value>"
}
```

Even if the frontend renders only `displayName`, **the response transmitted all remaining fields to the client**. Fix this via allowlisted backend DTOs/response contracts, not by hiding fields in the UI or CSS.

Minimal public response example:

```json
{
  "id": "user-test-17",
  "displayName": "Test Account"
}
```

These values are **synthetic data**, representing no real credentials. Pair with **object/tenant authorization**: a slim DTO will not fix an API returning the wrong user's record.

### 4.3. Hidden Inputs, DOM Attributes, and Hydration Data Are Not Safe Storage

```html
<!-- UNSAFE example: sensitive values remain in the DOM. -->
<input type="hidden" id="session-token" value="LAB_ONLY_TOKEN">
<div id="app" data-reset-code="LAB_ONLY_RESET_CODE"></div>
```

`type="hidden"` hides only visual rendering. Values remain readable by JavaScript, DOM inspectors, browser extensions, or third-party scripts on the page. Likewise, JSON embedded in SSR/SPA hydration scripts is still **client-received data**, even if unrendered on screen.

Better practice: **never render secrets into HTML**, fetch only authorized public data, and perform sensitive operations via authenticated backend calls.

### 4.4. `console.log` and Error-Tracking Tools

```javascript
// Unsafe: request objects may contain passwords, OTPs, or tokens.
console.debug("login payload", loginRequest);
console.info("profile response", profileResponse);
// Telemetry SDKs may automatically capture breadcrumbs or HTTP traces.
```

Console logs appear in DevTools, extensions, remote debuggers, or captured SDK traces. Avoid logging full sensitive objects. Structured logging **still leaks** if fields are not allowlisted. All error-capture, session-replay, and analytics SDKs need explicit data-scrubbing policies.

## 5. Web Storage: `localStorage` and `sessionStorage`

### 5.1. Key Technical Characteristics

**`localStorage`** and **`sessionStorage`** belong to the Web Storage API, storing key/value strings accessible to same-origin JavaScript per browser policy. They do not encrypt or shield credentials from scripts running in that origin.

- `localStorage` persists across tab closes and browser restarts until cleared or evicted by browser policy.
- `sessionStorage` is bound to a tab/browsing context and origin; reloads preserve it, and tab duplication/restoration can defeat assumptions that “closing the tab deletes everything.”
- Both can be read/written by authorized same-origin scripts; neither offers an `HttpOnly` equivalent.
- Both can be affected by private mode, storage partitioning, quotas, and user settings; never rely on those differences as primary security controls.

### 5.2. Risky Token Pattern

```javascript
// Intentionally UNSAFE: persisting access/refresh tokens.
localStorage.setItem("access_token", loginResult.accessToken);
localStorage.setItem("refresh_token", loginResult.refreshToken);

// Value can be read by any same-origin script.
const token = localStorage.getItem("access_token");
```

An XSS flaw, compromised JS dependency, or third-party script running on the page can **access** these values depending on execution context. Renaming keys to random strings, Base64-encoding, or encrypting with a key embedded in JS **never protects secrets** from same-origin code.

Reduce risk by design: where suitable, use **Backend-for-Frontend (BFF) + `HttpOnly` session cookies**, or keep tokens in short-lived channels tailored to the client type. Evaluate token lifetime, rotation, CSP, XSS hardening, and logout holistically rather than just swapping storage APIs.

### 5.3. When Is Web Storage Appropriate?

Theme preference example:

```javascript
// Non-sensitive data, acceptable to store if app policy permits.
localStorage.setItem("preferred-theme", "dark");
const theme = localStorage.getItem("preferred-theme") ?? "light";
```

Even for non-sensitive data, **never trust values read back from storage** for authorization or security decisions: clients can tamper with them. The backend must determine roles, tenants, and permissions from verified server sources.

## 6. IndexedDB, Cache Storage, Service Workers, and Offline Mode

### 6.1. IndexedDB Easily Becomes a Business-Data Replica

Applications may persist:

- Search histories, user profiles, or offline documents.
- Unsubmitted form drafts potentially containing PII.
- Synced JSON responses updated upon reconnect.
- Outbound mutation queues awaiting network recovery.

If User A logs out and User B logs in on the same profile, the app must prevent B from reading A's copies from IndexedDB. Simply **deleting the access token** does not wipe object stores.

Designs must partition cached data by **user/tenant and schema version**, restrict which data is available offline, and run cleanup routines on account switch, logout, or revocation. On shared devices, consider disallowing offline storage of sensitive data altogether.

### 6.2. Cache Storage Can Retain HTTP Responses

A Service Worker might do:

```javascript
// INTENTIONALLY RISKY: example to avoid for private responses.
self.addEventListener("fetch", event => {
  if (event.request.url.includes("/api/profile")) {
    event.respondWith(
      caches.open("app-cache").then(async cache => {
        const response = await fetch(event.request);
        await cache.put(event.request, response.clone());
        return response;
      })
    );
  }
});
```

If `/api/profile` contains A's private data, that cached copy can survive A's logout unless lifecycle cleanup runs. Service Workers and offline strategies must evaluate **request credentials, URL keys, user context, and eviction policies**.

**Preferred approach:** never cache private responses unless offline support is explicitly approved; use network-only for sensitive endpoints and re-test across account switches. Never assume `Cache-Control: no-store` automatically clears entries JavaScript explicitly wrote into Cache Storage; developers must manage Service Worker caches directly.

### 6.3. Steps to Verify PWA/Offline Behavior

1. Log in as User A on staging fixtures; open screens holding synthetic private data.
2. Inspect Application/Storage and Service Worker panels to see what was cached.
3. Log out; confirm the app evicts A's data from caches required by policy.
4. Log in as User B **in the same test profile**; open supported screens and offline mode.
5. Verify B sees none of A's private data in UI, caches, or offline requests.
6. Correlate logs/traffic with account switches rather than judging by “screen looked blank.”

Never clear app caches during test setup if the goal is catching stale data left from a prior session.

## 7. Session Cookies: `HttpOnly`, `Secure`, and `SameSite`

### 7.1. Why `HttpOnly` Cookies Differ from `localStorage`

**`HttpOnly`** blocks page JavaScript from reading cookie values directly via APIs like `document.cookie`. When the backend manages tokens/sessions server-side and the browser holds only an `HttpOnly` cookie, page scripts do not need raw session tokens to call APIs.

Backend header example:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<opaque-test-session-id>; Secure; HttpOnly; Path=/; SameSite=Lax
Cache-Control: no-store
```

This is an **illustrative header**: the `__Host-` prefix imposes strict constraints (`Secure`, `Path=/`, no `Domain`), enforced by supporting browsers. Real session values must be randomly generated/managed by design—never use static example strings.

| Attribute | Meaning | Does Not Solve Automatically |
|---|---|---|
| `HttpOnly` | Page JS cannot read cookie via `document.cookie`. | XSS can still act on the user's behalf in-session or read authorized responses. |
| `Secure` | Browser sends cookie only over channels deemed secure per cookie rules. | Does not stop XSS or response data leaks. |
| `SameSite` | Controls cookie sending in specific cross-site contexts. | Does not replace comprehensive anti-CSRF defenses per threat model. |
| `Path` | Scopes request paths receiving cookie. | Not a security access boundary between same-origin apps. |
| `Domain` | Sets host/subdomain scope for cookie. | Broad domains risk sharing cookies across subdomains. |
| `Max-Age`/`Expires` | Browser-side cookie lifetime. | Server-side logout and invalidation remain essential. |

### 7.2. Cookies Still Attach Automatically to Requests

`HttpOnly` **does not stop browsers from sending cookies**. For cookie-authenticated state changes, apply proper CSRF protections: anti-CSRF tokens, `Origin`/`Referer` checks per policy, `SameSite`, clean HTTP method/endpoint design, and framework controls. CORS **does not replace** CSRF protection for all requests; certain cross-origin requests still reach servers even when scripts cannot read responses.

### 7.3. Logout: Clearing Cookies and Server State

Proper logout typically requires:

- Server-side session/token invalidation per policy, not client-side deletion alone.
- Clearing/expiring cookies matching exact `Path`/`Domain` attributes.
- Purging prior account state and cached data per product requirements.
- Reviewing sibling devices/sessions and active tokens per architecture; self-contained access tokens may stay valid until expiry unless revocation mechanisms exist.

Calling `localStorage.clear()` or `location.reload()` alone never invalidates backend sessions.

## 8. URLs Are Not Secret Storage

A URL can be copied into **history, bookmarks, screenshots, browser sync, reverse proxy/server logs, analytics tools, crash reports, or shared links**. For path and query components, URLs can also appear in `Referer` headers during outbound navigations or resource loads, subject to **`Referrer-Policy`** and browser rules.

### 8.1. Comparing Path, Query, and Fragment

| Component | Illustrative Example | Key Facts |
|---|---|---|
| Path | `/accounts/email-test@example.test` | Sent in request URL to server; easily lands in logs and route metrics. |
| Query | `/reset?code=LAB_ONLY_CODE` | Sent to server; appears in history, logs, and referrers per policy. |
| Fragment | `/callback#access_token=LAB_ONLY_TOKEN` | Fragments **are omitted from standard HTTP request targets** and browser `Referer` headers; however, page JS, history, extensions, and screenshots can still read/display them. |
| Userinfo | `https://user:pass@example.test/` | Never embed credentials in URLs; client/browser handling and blocking vary. |

**Never claim fragments auto-send to servers or appear in HTTP `Referer`.** Equally, never treat fragments as secret vaults: page scripts can read `location.hash`, third-party scripts on the page can access it, and apps can accidentally forward it to telemetry.

### 8.2. Flawed URL Design

```javascript
// UNSAFE example: placing PII/credentials into query strings.
const url = new URL("/reports/view", location.origin);
url.searchParams.set("email", currentUser.email);
url.searchParams.set("sessionToken", authToken);
location.assign(url.toString());
```

Even over HTTPS, query strings pass through servers, proxies, logging pipelines, and analytics. HTTPS protects data **in transit**, not from browser history, analytics, or server logs.

### 8.3. Safer URL Alternatives

- Use **non-sensitive resource IDs/slugs** in URLs while the server checks user/object authorization.
- When operations require sensitive parameters, transmit them in HTTPS request bodies; avoid logging/caching sensitive bodies.
- Never place passwords, session tokens, API keys, or unnecessary PII into paths/queries.
- For invite/recovery links carrying one-time tokens, enforce short lifetimes, tight scopes, and single use; scrub from referrers/caches/logs.
- Consider an exchange step that trades a one-time link token server-side into a session/operation, then redirects to a token-free URL.

Switching `/user/email@example.test` to `/user/12345` does not make an API safe if IDs are guessable and server authorization is missing.

### 8.4. `Referrer-Policy` and Third-Party Resource Loads

Sensitive pages can specify:

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
```

`no-referrer` instructs browsers to omit `Referer` headers on outbound navigations/requests from that context. Other policies—such as `strict-origin-when-cross-origin`—share varying URL granularity; **verify the active policy and real browser behavior**. `Referrer-Policy` **never removes query parameters from the initial destination server's logs**, never wipes browser history, and never blocks page scripts from reading `location.href`.

Pages using analytics, chat widgets, CDN fonts, or tracking pixels require auditing because **requests sent to third parties** and **third-party scripts executing inside the page** represent two separate data surfaces.

## 9. OIDC/OAuth Callbacks and Tokens in URLs

In OIDC logins using Authorization Code + PKCE, authorization servers normally redirect to the callback with a **short-lived authorization code** and `state`. This is a standard protocol step—**not every query containing `code` is a bug**. Still, authorization codes are sensitive values requiring tight lifetimes and careful logging.

### 9.1. Condensed Callback Example

```http
HTTP/1.1 302 Found
Location: https://staging.example.test/auth/callback?code=<redacted-code>&state=<redacted-state>
Cache-Control: no-store
```

The client or BFF must verify `state`, execute the code exchange with PKCE and client auth, avoid logging codes/tokens, and prevent third-party assets from seeing the full callback URL.

Once processed and permitted by logic, the app may **navigate or rewrite browser history** to keep the code out of the address bar:

```javascript
// Illustrative: only after callback is processed and state verified.
const cleanUrl = new URL("/app", window.location.origin);
window.history.replaceState(null, "", cleanUrl.pathname);
```

Calling `replaceState` **does not revoke codes/tokens, does not erase previously written logs, and does not replace PKCE/`state` validation**. IdP/client SDKs often manage callbacks internally; avoid adding this arbitrarily if it breaks SDK state.

### 9.2. Why Implicit-Style Access Tokens in Fragments Should Be Avoided

Access tokens returned directly to the browser in URL fragments are accessible to JavaScript and components on the page, even though fragments stay out of standard HTTP requests. Modern apps should prefer **Authorization Code + PKCE** matched to client type and IdP security guidance rather than putting tokens into URLs for “convenience.”

**Never use ID tokens as API access tokens** merely because both look like JWTs. Never pass tokens in queries/strings across pages; design sessions/tokens around clear trust boundaries.

## 10. Data Crossing Scripts, Iframes, and Browser Messaging APIs

### 10.1. Third-Party Scripts Run with Page Privileges

An embedded script:

```html
<!-- Illustrates script inclusion point; URL uses example domain. -->
<script src="https://analytics.example.test/track.js"></script>
```

Once executed in the page's context, it can interact with the DOM and Web APIs available to the page under active policies. **CORS does not isolate third-party scripts running inside your page into untrusted sandboxes unable to read page data.** Allowing a script is a critical trust decision.

Mitigations:

- Minimize external scripts; use vetted dependencies and sources.
- Enforce practical CSPs restricting script origins and avoiding unnecessary inline scripts.
- For suitable static scripts, consider **Subresource Integrity (SRI)** with version pinning; SRI does not verify business-level trustworthiness of the code itself.
- Remove unneeded PII/credentials from DOM and global state.
- Restrict telemetry and session replay with masking, consent, and retention controls.
- Inspect actual outbound vendor requests and fields rather than trusting “analytics only collects page views.”

### 10.2. `postMessage` Must Validate Origins and Targets

```javascript
// UNSAFE if message holds sensitive data:
otherWindow.postMessage({ token: accessToken }, "*");
```

For legitimate messages, send **minimal data**, specify an exact `targetOrigin`, and verify both `event.origin` and `event.source` on receipt per design:

```javascript
const trustedOrigin = "https://widget.staging.example.test";
otherWindow.postMessage({ event: "ready", version: 1 }, trustedOrigin);

window.addEventListener("message", event => {
  if (event.origin !== trustedOrigin || event.source !== otherWindow) {
    return;
  }
  // Process only approved non-secret message schemas.
  if (event.data?.event === "ready") {
    renderWidgetStatus();
  }
});
```

This is a **skeleton illustration**; `otherWindow` and `renderWidgetStatus` must be defined by the app. Never use `*` as `targetOrigin` for sensitive data. Validating `event.origin` properly still fails to protect you if the app transmits tokens in messages or the target window reference changed unexpectedly.

### 10.3. `BroadcastChannel`, Web Workers, and Iframes

Every messaging channel requires checking **who can join, which principal is logged in, and what data passes across**. A shared `BroadcastChannel` name can mix account-switch events across tabs in the same origin. Workers isolate compute tasks, not secrets against page-level threats. For iframes, evaluate `sandbox`, origin, `allow`, and `postMessage` contracts; never pass tokens in iframe URLs.

### 10.4. XSS Relates to Storage Exposure Without Equaling It

XSS can read JS/DOM data within script privileges, send authenticated requests, or read responses. **Moving tokens from `localStorage` into `HttpOnly` cookies closes one raw-token-reading vector**, yet does not render XSS harmless. Defenses must include output encoding, avoiding dangerous DOM sinks, safe framework templating, threat-modeled CSP, dependency reviews, and server-side authorization.

## 11. Client-Side Assets: JavaScript Bundles, Source Maps, and Static Files

### 11.1. Anything Sent to the Browser Is Inspectable

Frontend bundles, HTML, CSS, images, manifests, config JSON, and client assets are **accessible to any user or agent**. Never place real secrets inside:

- Build-time frontend environment variables baked into bundles.
- `window.__APP_CONFIG__` JS objects or HTML data/hydration blocks.
- JS comments, source maps, or published debug files.
- Public JSON files assumed “hidden because unlinked.”
- Filenames/paths embedding tokens or recovery codes.

```javascript
// INTENTIONALLY WRONG: backend secrets never belong in frontend bundles.
const paymentProviderSecret = "LAB_ONLY_NOT_A_REAL_SECRET";
const publicApiOrigin = "https://api.staging.example.test"; // Distinct: public URLs can be valid.
```

**Public API URLs are not inherently secrets.** Conversely, credentials, signing keys, private API keys, or long-lived tokens **cannot be protected** by minification or tree-shaking once shipped in browser-downloaded artifacts.

### 11.2. Source Maps: Useful for Debugging, Require Release Policy

Source maps map minified bundles back to readable source for debugging. If published openly, they can **expose code structure, paths, symbol names, or source content** depending on map type. That does not mean “source map = vulnerability” in every project; risk depends on content and public exposure.

Check:

1. Which source map format do staging/production builds emit?
2. Are `.map` files downloadable from public CDNs or web servers?
3. Do they contain internal data, paths, or literal real secrets?
4. Can error trackers ingest private source maps into an access-controlled store instead of public hosting?
5. Are secret-scanning guardrails run on build artifacts prior to deploy?

**Hiding source maps never secures a secret hardcoded inside a bundle.** Eliminate secrets from client code by design.

### 11.3. Manifests, Service Workers, and Precaching Lists

PWAs use asset manifests and precache lists. If build configs accidentally pull `/api/profile`, JSON reports, or user-specific files into precache lists, sensitive data can be persisted offline or exposed unexpectedly. Audit **file lists and cache strategies**, not only main HTML pages.

### 11.4. Downloads, Object URLs, and Clipboard

CSV/PDF exports, `Blob`s, `URL.createObjectURL`, copy-to-clipboard, and file downloads can also retain data after leaving a page:

- Restrict file downloads strictly to authorized users; never serve unguarded download URLs.
- Call `URL.revokeObjectURL` when object URLs are no longer needed to trim reference lifetimes; note this **does not revoke files already saved to disk**.
- Never auto-copy tokens/recovery codes to the clipboard without explicit business need.
- Control filenames/metadata and download exposure on shared computers.
- Never write sensitive files into public directories or client caches for debugging convenience.

## 12. HTTP Cache and BFCache: Limits of a Single Header

### 12.1. Sensitive Responses Need Appropriate Cache Policies

For private account resources or responses carrying sensitive data, servers can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Referrer-Policy: no-referrer
X-Content-Type-Options: nosniff

{"displayName":"Test Account","accountStatus":"active"}
```

`Cache-Control: no-store` instructs compliant HTTP caches not to store the response. It **differs from `no-cache`**, which allows storing while requiring revalidation before reuse. `private` primarily restricts shared caches; it does not equal `no-store`.

Do not slap `no-store` blindly on all public static assets: versioned JS/CSS are designed for long-term caching. Separate **user-data responses** from **public assets**.

### 12.2. Cache Storage and BFCache Cannot Be Concluded from HTTP Headers Alone

HTTP cache, Cache Storage API, and BFCache are **separate mechanisms**. A page carrying `no-store` must still be tested per target browser/version and config to see whether navigation history preserves/restores it; modern BFCache rules vary and evolve across browsers. Never claim “`no-store` always wipes all data on Back.”

For private content:

- Enforce server-side authorization on every re-issued request.
- Prevent UI from rendering stale User A content during User B's session, including after Back/Forward.
- Listen to appropriate lifecycle events to refresh/redact views on restore when required by design.
- Test in real browsers across account switch, logout, offline mode, and BFCache rather than inspecting headers alone.

### 12.3. Service Workers Can Outlive Tabs

Service Workers manage their own lifecycle and caches. Closing or reloading a tab does not remove registrations or caches. On logout, data policy may require clearing user-specific entries in Cache Storage/IndexedDB, unsubscribing push channels, or switching cache namespaces—while avoiding wiping public assets needed for valid offline behavior.

## 13. Exposure-Reducing Architecture: BFF and Allowlisted Responses

Pattern for web apps backed by a trusted web tier:

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant W as BFF / Web backend
    participant AS as Identity Provider
    participant API as Resource API
    B->>W: Initiate login
    W-->>B: Redirect to AS (state, PKCE per flow)
    B->>AS: Sign in with test account
    AS-->>B: Redirect authorization code
    B->>W: Callback code + state
    W->>AS: Back-channel code-for-token exchange
    AS-->>W: Policy-scoped tokens
    W-->>B: Secure + HttpOnly session cookie
    B->>W: GET /app/profile (cookie)
    W->>API: Call API using backend-held access token
    API-->>W: Authorized response data
    W-->>B: Minimal public DTO, no-store as needed
```

### 13.1. Architectural Benefits

- Browsers need not store raw access/refresh tokens in `localStorage` when the BFF manages them.
- The web backend validates sessions; API/resource servers still validate tokens and object-level permissions.
- `HttpOnly` cookies reduce direct JS reads of **cookie values**, though XSS/CSRF still need dedicated controls.
- The BFF maps responses to authorized DTOs, omitting internal entities/sensitive claims.
- Caches and URLs carry no unnecessary secrets.
- Logout invalidates backend sessions, resets client state, and clears authorized cached data.

Not every app requires a BFF. Mobile apps, pure SPAs, or offline-first apps have distinct threat models; what matters is **explicit, testable trust boundaries around tokens and sessions**.

### 13.2. Calling APIs via Session Cookie Example

```javascript
// Example browser call to same-origin BFF via session cookie.
const response = await fetch("/api/me", {
  method: "GET",
  credentials: "same-origin",
  headers: { "Accept": "application/json" }
});

if (!response.ok) {
  throw new Error("Unable to load public info.");
}

const { displayName } = await response.json();
renderDisplayName(displayName); // Hypothetical UI function.
```

This snippet **does not establish sessions or prevent CSRF by itself**. Cookie-authenticated state-changing requests need proper CSRF controls; the backend must enforce permissions and response DTO fields. Never enable `credentials: "include"` on cross-origin calls without an approved requirement and verified CORS config.

## 14. Detecting Issues with SAST: Semgrep and CodeQL

### 14.1. Paths to Search in Frontend Source

| Source | Storage / Sink to Review | Questions |
|---|---|---|
| Access token from login response | `localStorage.setItem`, `sessionStorage.setItem` | Must JS store the token? Is lifetime appropriate? |
| Passwords/OTPs from forms | Console, telemetry, DOM attributes | Are clear values logged or left behind needlessly? |
| PII from APIs | `location.href`, `URLSearchParams`, router params | Is PII placed into paths, queries, or analytics? |
| Account/profile objects | IndexedDB, Cache Storage, offline queues | Are excess fields stored, and cleared on account switch? |
| OAuth callbacks | Logs, error trackers, navigation URLs | Are codes/states logged, forwarded, or retained unnecessarily? |
| Build-time config | JS bundles, source maps, manifests | Are literal secrets or private internal URLs exposed? |
| Sensitive messages | `postMessage(..., "*")` or `BroadcastChannel` | Are origin/context and data schema controlled? |

Frontend SAST must also inspect **built bundles**, since build-time environment variables holding secrets can be inlined directly even when source code only references variable names.

### 14.2. Illustrative Semgrep Rule Flagging Credentials in `localStorage`

```yaml
# Educational rule catching a narrow pattern; test before using as CI gate.
rules:
  - id: demo.browser-sensitive-token-localstorage
    languages: [javascript, typescript]
    severity: WARNING
    message: "Review storing access/refresh tokens in localStorage."
    pattern-either:
      - pattern: localStorage.setItem("access_token", ...)
      - pattern: localStorage.setItem("refresh_token", ...)
      - pattern: window.localStorage.setItem("access_token", ...)
      - pattern: window.localStorage.setItem("refresh_token", ...)
```

This rule **matches only fixed key names and direct syntax**. It misses alternate key names, wrappers like `storageService.save`, IndexedDB, JS-readable cookies, state libraries, or tokens sent to analytics; it may also match hypothetical non-secret fixtures.

Therefore:

- Test the rule on a **positive/negative corpus** representing real frontend code.
- Triage by data sensitivity and context rather than treating every `localStorage.setItem` as a vulnerability.
- Supplement with rules/reviews covering URL queries, console logging, `postMessage`, caches, and build artifacts.
- Pin scanner/rule versions and log skipped/parser-error files to avoid coverage blind spots.

Example command from a practice repo containing the rule file:

```bash
# rules/browser-data.yml is illustrative; this lesson does not create it.
semgrep scan --config rules/browser-data.yml --json --output browser-sast.json src
```

### 14.3. Where Does CodeQL Help?

CodeQL for JavaScript/TypeScript can trace dataflows and dangerous API patterns **when matching queries/models exist**. Reviewers should check:

- Is the source actually sensitive data or public data?
- Does a path feed values into URLs, DOM, logs, storage, or network sinks?
- Do active models support paths through the project's framework/router/helpers?
- Does a “sanitizer” actually remove sensitivity or merely reformat it?
- Do build artifacts or Service Workers sit outside source roots/query coverage?

Never claim default CodeQL packs detect every client-side leak—especially leaks triggered by browser plugins, third-party scripts, CDN configs, or runtime analytics. Pair with build-artifact reviews and DAST.

## 15. DAST: Observing Browser Data Alongside OWASP ZAP

### 15.1. ZAP Strengths and Limitations

ZAP inspects **HTTP requests/responses** passing through its proxy, supporting passive checks and additional tests per version/add-on. For browser exposure, it reveals URLs, headers, cookie attributes, and response payloads. However, ZAP HTTP history **does not automatically inspect** `localStorage`, IndexedDB, JS heap, BFCache, or clipboards.

**Combine:** browser DevTools Application/Storage panels, test automation, CDN/Service Worker configs, SAST, and authenticated ZAP traffic.

| Surface | Key Observation | Useful Tooling |
|---|---|---|
| Cookie flags | `Set-Cookie` from entry points. | ZAP History, browser Network/Application. |
| Sensitive URLs | Paths/queries/redirects and navigations. | Browser history, ZAP History, URL assertions. |
| Referrer leaks | `Referer` header on outbound requests. | ZAP/Network with synthetic test URLs and referrer policy. |
| Storage | Retained keys/values/objects and lifetimes. | Browser Application tab, test automation; never export real data. |
| JS heap/DOM | Values in components/attributes/state. | Code review, DevTools, and tests using synthetic sentinels. |
| Offline caches | Cached responses and Service Worker lifecycles. | Browser Storage/Service Worker panels and tests. |
| Bundles/source maps | Build files downloadable from public origins/CDNs. | Artifact scans, ZAP/browser Network, asset inventories. |
| Third-party traffic | Network calls to scripts/analytics/CDNs. | Browser Network, ZAP within authorized observation scope. |

### 15.2. Scope and Preconditions Before Testing

1. Use strictly **staging** and explicitly approved synthetic accounts/data.
2. Identify roles/tenants and screens/flows containing data to check.
3. Configure test browser profiles and ZAP proxy/trust certificates properly—never disable TLS validation.
4. **Never active-scan** IdPs, analytics domains, or third-party providers without authorization.
5. Configure runners **never to log session tokens/raw PII** into reports, HARs, screenshots, or CI consoles.
6. Maintain a stop plan and post-test cleanup for tokens, caches, and downloaded files.
7. Verify baseline: browser runs under the right account, receiving real responses rather than 401/login redirects.

### 15.3. Single-Login Observation Workflow

1. Open a clean browser profile and log in as Account A via fixture.
2. Inspect login/callback responses and post-auth API calls in ZAP/Network; **never copy tokens into reports**.
3. Inspect cookie names/flags, storage **keys and value types**, IndexedDB object stores, Cache Storage, and Service Worker registrations.
4. Visit screens displaying synthetic PII; check URLs, history, and third-party/analytics requests.
5. Navigate routes, reload, hit Back/Forward, open a new tab, and check retained data against policy.
6. Log out of Account A; verify server session invalidation and client cleanup of private data.
7. Log in as Account B **in the exact same test profile**; verify none of A's data appears, including offline/Back.
8. Record findings using sentinel/case IDs, expected policies, and redacted evidence.

**Clean browser profiles per run** prevent cross-run noise. However, account-switch leakage checks must intentionally reuse the **same profile** across A → logout → B, or shared-device bugs go undetected.

## 16. Automated Playwright Testing: Keeping Tokens Out of Artifacts

The snippets below are **illustrative skeletons** requiring an installed Playwright/Test Runner project and staging fixtures. They do not run standalone and create no auxiliary files.

### 16.1. Checking Suspicious Storage Keys

```typescript
import { test, expect } from "@playwright/test";

test("disallowed token storage keys are absent per policy", async ({ page }) => {
  // Assumes fixture/login helper authenticated the test account cleanly.
  await page.goto("https://staging.example.test/app");

  const storageKeys = await page.evaluate(() => ({
    local: Object.keys(localStorage),
    session: Object.keys(sessionStorage)
  }));

  expect(storageKeys.local).not.toContain("access_token");
  expect(storageKeys.local).not.toContain("refresh_token");
  expect(storageKeys.session).not.toContain("refresh_token");
});
```

This test **checks only known key names**; it does not prove tokens do not exist under other keys, in IndexedDB, caches, or memory. Moreover, if policy allows temporary tokens in `sessionStorage`, assertions must reflect that threat model. **Never print storage values** so credentials never leak into CI logs.

### 16.2. Checking URLs Do Not Expose Sensitive Fields

```typescript
test("profile URL contains no credentials per policy", async ({ page }) => {
  await page.goto("https://staging.example.test/app/profile");
  const current = new URL(page.url());

  // Never conclude URL safety from checking just a few parameter names.
  expect(current.searchParams.has("password")).toBe(false);
  expect(current.searchParams.has("access_token")).toBe(false);
  expect(current.searchParams.has("sessionToken")).toBe(false);
});
```

This checks one specific page without covering every redirect or path. Extend using a **list of synthetic identifiers/canaries** across all observed browser URLs; log case names and pass/fail status, never raw secret-bearing URLs.

### 16.3. Checking Cache Headers and Cookie Attributes

```typescript
test("sensitive response carries expected cache policy and cookie flags", async ({
  page, context
}) => {
  // Assumes login fixture is configured.
  const response = await page.goto("https://staging.example.test/app/me");
  expect(response).not.toBeNull();

  const cacheControl = response!.headers()["cache-control"] ?? "";
  expect(cacheControl.toLowerCase()).toContain("no-store");

  const cookies = await context.cookies();
  const session = cookies.find(cookie => cookie.name === "__Host-session");
  expect(session).toBeDefined();
  expect(session?.httpOnly).toBe(true);
  expect(session?.secure).toBe(true);
  // Never print session.value or full cookie objects to logs.
});
```

This test is meaningful only when `/app/me` genuinely returns sensitive data and uses that cookie name; other apps differ. `page.goto` inspects the HTML document response rather than XHR API calls, so auditing specific JSON endpoints requires intercepting the **exact API response** rather than inferring from the page shell.

### 16.4. Testing Account Switches with Fixtures and Caches

An E2E flow should cover:

- A logs in → loads A's profile → confirms A's synthetic data renders.
- A logs out → tests verify old cookie/session can no longer read A's data per policy.
- B logs into the same browser context → none of A's private data appears in UI, API responses, or accessible IndexedDB/Cache Storage.
- Back/Forward/offline → does not resurrect A's content against policy.

For cached data, use **synthetic sentinels** and assert specific properties without dumping full response bodies. Browser automation may need helpers to inspect IndexedDB/Cache Storage according to app schema; avoid writing tests that search only for the key `token` and declare full data coverage.

## 17. Data-Lifecycle Test Matrix

| Case | Scenario | Locations to Inspect | Expected |
|---|---|---|---|
| C01 | Log in with test Account A. | Callback URLs, tokens/cookies, logs/network. | No secrets passed/stored outside approved contract. |
| C02 | Load profile with synthetic data. | Response body, DOM/HTML, state. | No internal/out-of-privilege fields returned. |
| C03 | Reload page. | `sessionStorage`, `localStorage`, caches. | Data lifecycle aligns with policy. |
| C04 | Close/reopen or restore tab. | `sessionStorage` and UI. | Never assume `sessionStorage` always clears; verify actual behavior. |
| C05 | Navigate to third-party resource. | `Referer`, request URLs/analytics. | No sensitive data sent in URLs or telemetry. |
| C06 | Send message to iframe/widget. | `postMessage`, `event.origin`. | Only approved fields sent to exact trusted origin. |
| C07 | Go offline in PWA-enabled app. | IndexedDB, Cache Storage, Service Worker. | No cross-user/tenant leaks or policy violations. |
| C08 | Log out A. | Cookies, server session, storage/caches. | Access revoked and required A-scoped client data cleared. |
| C09 | Log in as B in same profile. | UI, APIs, IndexedDB/caches/BFCache. | None of A's private data visible. |
| C10 | Navigate Back after logout. | History/BFCache and server read permissions. | No unauthorized display or server access to A's data. |
| C11 | Download test file. | Object URLs, filenames, browser downloads. | Authorized access; sensitive links/files not retained against policy. |
| C12 | Staging frontend build. | Bundles, `.map`, manifests, config JSON. | No real secrets in client artifacts. |
| C13 | Private API responses. | `Cache-Control`, browser/caches. | Appropriate cache policy; never treat headers as sole proof. |
| C14 | Analytics/session-replay scripts. | Network requests and SDK configs. | No passwords/tokens/PII sent beyond approved rules. |
| C15 | Authorized XSS check (if applicable). | DOM sinks/CSP/session. | No verified script injection; never substitute for storage checks. |

This matrix is a **design template**. In real tests, record `principal`, `tenant`, URL/operation, expected policy, timestamp, and build version. Not every app needs C01–C15, yet **skipping any active storage mechanism must be documented explicitly**.

## 18. Reading Findings: Real Leak, False Positive, or Uncovered?

### 18.1. Evidence Tiers

A finding can sit at three tiers:

1. **Static indicator:** source contains `localStorage.setItem("access_token", ...)`; requires verifying actual values and config.
2. **Runtime observation:** browser test observes synthetic credentials saved in storage or appearing in URLs/network after an action.
3. **Policy violation confirmed:** verified data path violates policy with confirmed role, lifecycle, receiver, and impact.

Simply spotting `access_token` in `localStorage` does not prove an active token was stolen, yet it is a **risk pattern requiring review** if policy forbids JS-readable token storage. Conversely, an API returning reset tokens in a public response can be severe even if the UI never stores the token.

### 18.2. Triage Examples

| Observation | Preliminary Classification | Action |
|---|---|---|
| SAST flags `localStorage.setItem("theme", "dark")` | Likely FP from overly broad rule. | Verify data is non-sensitive and refine rule. |
| SAST flags access token saved in `localStorage`; real app uses that key. | Risk requiring policy assessment. | Review token/XSS architecture, TTL, auth flow, and runtime data. |
| URL carries plaintext password after form submit. | **Verified exposure** if reproduced in scope. | Remove credential from URL, fix form/route, inspect logs/history. |
| Page sends PII in analytics request against policy. | **Verified leak** if payload/receiver confirmed. | Fix instrumentation/config; handle transmitted data. |
| After A logs out, B reads A's cached profile. | **Verified cross-user exposure**. | Isolate caches per account, add cleanup and regression tests. |
| ZAP shows no sensitive data while `localStorage` holds tokens. | **HTTP-only DAST coverage gap**. | Inspect via browser storage/test automation. |
| Scanner receives 401 and misses account pages. | **`NOT_COVERED`**. | Fix auth test context; never mark PASS. |
| Public source map contains no secrets/sensitive details per policy. | Needs review; likely non-vulnerability. | Check public exposure level and build policy. |
| Response carries `no-store`, yet Service Worker caches profile explicitly. | Likely **cache risk**. | Inspect Cache Storage strategy and logout policy. |

### 18.3. Distinguishing Statuses

- **`VERIFIED_LEAK`:** evidence confirms sensitive data reached an unauthorized location or recipient.
- **`POLICY_RISK`:** data stored/transmitted via risky surface without full impact proof or pending policy exception review.
- **`FALSE_POSITIVE`:** scanner misidentified data sensitivity or handling in the reviewed case.
- **`FALSE_NEGATIVE`:** verified defect missed by a rule/test whose scope should have caught it.
- **`NOT_COVERED`:** untested due to auth, browser version, storage mechanism, profile, route, or tooling.
- **`SCAN_ERROR`:** proxy/TLS/runner/tool error rendering results untrustworthy.
- **`RISK_ACCEPTED`:** real risk formally accepted with expiry per governance; distinct from false positive.

A scan reporting “0 findings” without login, browser storage inspection, or frontend build analysis **cannot prove client-side data exposure has been eliminated**.

## 19. Integrating Client Data Protection into CI/CD

### 19.1. Verification Tiers

```mermaid
flowchart TD
    A["Frontend/backend pull request"] --> B["Semgrep/CodeQL + secret scan"]
    B --> C["Unit tests: serializers, routes, token lifecycle"]
    C --> D["Build artifacts: bundles/maps/manifest review"]
    D --> E["Deploy staging with synthetic accounts & data"]
    E --> F["Browser E2E: A login/logout/B login"]
    F --> G["ZAP passive + Network/Storage assertions"]
    G --> H["Triage findings, coverage, and artifact redaction"]
    H --> I{"Policy met within tested scope?"}
    I -- "Yes" --> J["Release decision + regression record"]
    I -- "No" --> K["Fix source, config, cache, test coverage"]
    K --> A
```

| Stage | Checks | Expected Evidence |
|---|---|---|
| PR/SAST | Token logging, storage keys, URL/DOM sinks, `postMessage`. | Rule ID, source/sink, false-positive triage. |
| Backend unit/API tests | DTO allowlists, no unexpected token/PII in URL/body, cache headers. | Status/schema/response-field assertions. |
| Build | Bundles/source maps/configs/manifests contain no real secrets. | Artifact version, secret scan, file exposure review. |
| Browser E2E | Account A→logout→B, reload, Back/Forward, offline per feature. | Case results using synthetic sentinels, zero logged secrets. |
| DAST/ZAP | HTTP headers, cookies, referrers/redirects, third-party network calls. | Redacted requests/responses and destination origins. |
| Observability/privacy | Analytics, replay, logs, artifact lifecycle. | Collected fields inventory, retention policy, owner. |
| Release | Verified leaks, gaps, risk acceptance. | Gate separating “passed” from “not covered.” |

### 19.2. Sample Pipeline Status Labels

```text
SOURCE_SAST_PASS       Rules ran across all defined source roots
BUILD_SECRET_FOUND     Secret indicator detected in bundle/map/config
STORAGE_POLICY_PASS    Storage contract tests passed
STORAGE_POLICY_FAIL    Sensitive data found outside allowed location/lifetime
URL_EXPOSURE_FOUND     Sensitive data observed in URL/network during tests
CACHE_ISOLATION_FAIL   Account B observed Account A's cached data
BROWSER_NOT_COVERED    Flow/storage/browser remained untested
DAST_AUTH_ERROR        Unable to reach protected flows
SCAN_ERROR             Tool, DNS, TLS, or artifact error
NEEDS_TRIAGE           Alert lacks sufficient evidence
```

These are **illustrative team-defined labels**, not standard ZAP/Semgrep/CodeQL enums. Always store **build ID, browser version, test case, account type, and feature flags** alongside results. Pipelines must never auto-convert `BROWSER_NOT_COVERED` to PASS.

### 19.3. Protecting the Testing Tools Themselves

Browser traces, HARs, screenshots, session videos, ZAP HTML/JSON reports, and CI logs **can capture sensitive data**. Therefore:

- Use short-lived test accounts/tokens, synthetic data, and least-privilege roles.
- Never archive raw cookies, token responses, authorization codes, or real customer records in artifacts.
- Restrict viewer permissions, set retention limits, and redact tickets before sharing.
- Never turn on blanket production request/response body logging for testing.
- Revoke test credentials, close browser profiles, and purge temporary data per policy.
- If a real token leaks into a report, handle it as a **credential exposure incident** with appropriate rotation/revocation.

## 20. Hands-On Exercise: A's Data Lingers in Browser When B Logs In

### 20.1. Scenario

A hypothetical staging app exhibits:

1. Login returns JSON with `accessToken`, `displayName`, and `email`.
2. Frontend stores `accessToken` in `localStorage` under key `session`.
3. `/app/profile` places email in `?email=...` so analytics recognizes the screen.
4. A Service Worker caches `/api/me` responses inside `profile-v1`.
5. On logout, frontend runs `localStorage.removeItem("session")` and navigates to `/login`.
6. Account B logs into the same browser profile; when offline or pressing Back, portions of A's profile still render.

All values are **synthetic test simulations**, not events on a live app.

### 20.2. Tasks

1. Identify **at least four locations** that can hold sensitive data in this scenario.
2. Why does renaming key `session` fail to stop XSS or same-origin scripts from reading the token?
3. Why does A's data survive in caches even after removing the token from `localStorage`?
4. Which paths can carry the email in `?email=`? Does `Referrer-Policy` block all of them?
5. Explain how to partition caches per user/tenant or avoid caching private responses.
6. Propose a session architecture exposing fewer raw tokens for web apps with a trusted backend.
7. Design an A → logout → B test confirming A's data is absent from UI/offline/caches per policy.
8. If ZAP raises no alerts, what conclusion holds for `localStorage`/Cache Storage?
9. If public source maps contain no secrets, what must be evaluated before logging a finding?
10. State one safeguard protecting DAST reports and browser test artifacts.

### 20.3. Reference Comparison

| Surface | Issue | Remediation Direction |
|---|---|---|
| `localStorage` `session` | JS-readable token that can outlive sessions. | Revisit token/session design; consider BFF + `HttpOnly` cookies. |
| URL query `email` | PII in history, logs, analytics/referrers per policy. | Use PII-free routes; send only approved non-PII metrics. |
| Cache Storage `profile-v1` | Private responses persist across user switches. | Network-only or user-isolated caches with logout cleanup. |
| UI/BFCache | May restore A's content after session switch. | Refresh/redact UI and enforce server authorization. |
| Logout | Deletes one key without clearing sessions/backend/caches. | Invalidate server sessions per policy and purge related stores. |
| ZAP sees only HTTP traffic | Does not inspect IndexedDB, memory, or offline caches. | Browser automation + storage inspection + SAST. |

### 20.4. Sample Finding Report

```yaml
# Educational schema example, not a ZAP config file.
finding:
  id: BROWSER-DATA-010
  environment: staging
  build_id: build-demo-17
  principal_before: user-A-test
  principal_after: user-B-test
  surface: "Service Worker Cache Storage"
  expected: "B must not see A's private profile"
  observed: "Offline UI displayed A's synthetic sentinel data"
  evidence: "case ID, redacted browser trace, cache inspection"
  classification: "verified cross-user exposure"
  remediation: "cache isolation/cleanup and response policy"
  owner: team-web
```

Never place real tokens, emails, or personal content into report templates.

## 21. Common Misconceptions

**“HTTPS makes URLs and browser storage secret.”** False. HTTPS protects data in transit; history, logs, analytics, and running scripts can still read exposed values.

**“`sessionStorage` is safe because closing the tab wipes everything.”** Not always true. It stays JS-readable, survives reloads, and tab restoration can defeat expectations.

**“Keeping tokens only in memory prevents XSS abuse.”** False. Scripts running in the page can still reuse session access or issue authenticated requests.

**“`HttpOnly` cookies make XSS harmless.”** False. They block reading raw cookies via JS, not XSS calling APIs or reading DOM/responses.

**“CORS is a complete anti-CSRF defense.”** False. CORS mainly restricts cross-origin script reads and certain requests; CSRF requires its own defense model.

**“URL fragments automatically go to servers and appear in `Referer`.”** False. Fragments stay out of normal HTTP request targets and referrers; yet page scripts and history still see them.

**“Moving tokens from query to fragment removes all risk.”** False. Page scripts, extensions, and analytics can still read fragments, alongside other token-architecture risks.

**“Setting `no-store` makes browsers wipe all data after logout.”** False. HTTP cache, Service Worker Cache Storage, IndexedDB, BFCache, and server sessions are separate mechanisms.

**“Hiding a button or field in the UI means the client did not receive it.”** False. API responses, DOM, and hydration blocks may still carry unrendered fields.

**“Minifying bundles or hiding source maps protects API keys.”** False. Secrets shipped to clients must be treated as readable; JS obfuscation cannot secure private keys.

**“ZAP 0 alerts means `localStorage` and IndexedDB are safe.”** False. HTTP proxies do not inspect all browser memory/storage automatically.

**“Logout only needs to delete one key.”** False. Verify backend sessions, token lifecycles, caches, UI, multiple tabs, and per-user/tenant data.

## 22. Pre-Conclusion Checklist

| Item | Question |
|---|---|
| Data inventory | Listed tokens, PII, secrets, and access-controlled data? |
| Frontend responses | Do APIs return excess fields even when unrendered? |
| JS/DOM | Any sensitive data in global state, hidden inputs, hydration, or console logs? |
| Web Storage | Do `localStorage`/`sessionStorage` hold credentials or data beyond policy? |
| IndexedDB/PWA | Can private data survive logout or account switches? |
| Cache Storage/HTTP cache | Do private responses and Service Workers align with caching policy? |
| Cookies | Are `Secure`/`HttpOnly`/`SameSite`/`Domain`/`Path` and server invalidation correct? |
| URLs | Do paths/queries/fragments carry PII or tokens against policy? |
| Referrers and analytics | Tested actual outbound third-party requests and `Referer` headers? |
| Scripts/iframes | Reviewed CSP, third-party scripts, and `postMessage` targets/sources/origins? |
| Client artifacts | Checked bundles, maps, manifests, configs, and downloads for real secrets? |
| Logout/Back/Restore | Verified A → logout → B cannot see A's data in UI or caches? |
| SAST | Ran Semgrep/CodeQL across right source roots, rules, and build artifact scope? |
| DAST | Ran ZAP and browser tests with right accounts, browsers, flows, scope, and sessions? |
| Evidence | Redacted tokens, cookies, and PII from HARs, traces, screenshots, and logs? |
| Coverage | Checked every active mechanism or marked `NOT_COVERED` with rationale? |
| CI/CD | Defined regression tests, owners, rollback capability, and risk acceptance rules? |

## 23. Summary

**Sensitive data on the browser side does not live solely in HTTP responses.** It can persist in JavaScript state, the DOM, Web Storage, IndexedDB, Cache Storage, cookies, URLs, history, Service Workers, file downloads, or published JS bundles and source maps. Each store has its own **lifecycle and trust boundaries**, requiring end-to-end evaluation from source to storage, recipient, and revocation.

Effective defense starts by **never sending unnecessary data to clients**, keeping credentials/PII out of URLs, choosing sound session/token architectures, applying right-sized cookie and cache policies, minimizing third-party scripts, and purging user data on logout/account switch. **`HttpOnly`, CSP, `SameSite`, and `no-store` are defensive layers**, not substitutes for authorization, XSS/CSRF prevention, or per-user data isolation.

Within **DEVSECOPS_SAST_DAST**, **Semgrep/CodeQL** locate risky storage/URL/DOM sinks in source, while **OWASP ZAP and browser tests** verify runtime traffic, cookies, URLs, and caches in context. Trustworthy conclusions record **data policies, exact test cases, secret-redacted evidence, false positives/false negatives, and uncovered surfaces**. Integrating these checks into CI/CD reduces client-side leakage while preserving login, offline, and UX functionality.
