# Cookies and local storage

> **Chapter:** Cookies, tracking, and analytics  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — learn privacy protection across the entire personal data lifecycle, from purpose specification and collection minimization to transparent notice, data subject rights, sharing, retention, deletion, and privacy impact assessment under Privacy by Design principles.

## 1. Learning objectives

After this lesson, learners can:

1. Explain what cookies, `localStorage`, and `sessionStorage` are, who can read them, when data is sent to the server, and how long they persist.
2. Distinguish cookies used for **login sessions/essential functionality** from technologies used for **measurement, personalization, tracking, and advertising**.
3. Configure important cookie attributes: `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, `Max-Age`/`Expires`, and the `__Host-` prefix.
4. Choose an appropriate storage location for the purpose, while identifying risks of XSS, CSRF, identifier leakage, and cross-context tracking.
5. Design workflows for minimal collection, privacy choices, recording/withdrawing choices, retention limits, and data deletion in both the browser and server-side systems.
6. Inspect storage and data transmission behavior using browser developer tools, including cases where consent is changed.

## 2. What are cookies and web storage?

On the web, a single HTTP request does not automatically retain the state of a previous request. Browsers provide multiple state storage mechanisms, among which **cookies** and **Web Storage** are commonly used.

A **cookie** is a name–value pair accompanied by scope, expiration, and sending policy attributes. Servers typically set cookies via the `Set-Cookie` header of an HTTP response; JavaScript can also set certain cookies via `document.cookie`. When a browser sends a request matching the scope, it may automatically attach valid cookies to the `Cookie` header, depending on browser policy, context, and configuration.

**`localStorage`** is a string-based key–value store read and written by JavaScript within the **origin** of a page. Its data is **not automatically attached to HTTP requests**. It generally persists across closing and reopening tabs and the browser, though persistence is not guaranteed permanently: users, browsers, or storage policies may delete or restrict the data.

**`sessionStorage`** has a programming interface similar to `localStorage`, but its scope is tied to the **origin and the tab/window session**. Data generally persists across page reloads in the same tab and typically ends when the tab session ends; session restoration or tab duplication behavior may differ across browsers.

**Key point:** both cookies and Web Storage are **browser-side data storage technologies**. They are not by default "merely technical data": unique identifiers, choice histories, or values linked to a user can be **personal data** in the context of use.

### 2.1. Activity flow diagram

```mermaid
flowchart LR
    U["User"] --> B["Browser / website"]
    S["Application server"] -- "Set-Cookie in response" --> B
    B -- "Cookies automatically sent when eligible" --> S
    B -- "JavaScript writes/reads" --> L["localStorage / sessionStorage"]
    L -. "Not automatically included in HTTP requests" .-> S
    B -- "JavaScript actively sends data via API" --> S
    S --> A["Session store, analytics, server-side data"]
```

The diagram distinguishes two mechanisms:

- Cookies are **automatically considered for sending** by the browser based on URL, attributes, policies, and request context.
- `localStorage`/**`sessionStorage`** have no mechanism to automatically send data to the server; JavaScript code can **actively read and send** them, including third-party code embedded directly into the page.

### 2.2. Origin and site are not the same

An **origin** consists of the triple: **scheme + host + port**, for example `https://app.example.com:443`. Two pages with different origins do not have access to the same `localStorage` via standard APIs; `https://app.example.com` and `https://www.example.com` are two different origins.

**Site** is used in the context of cookies and `SameSite`, typically considering the scheme together with the *registrable domain*. For example, `https://app.example.com` and `https://api.example.com` can be **same-site** yet **cross-origin**. Meanwhile, `https://shop.example.com` and `https://ads.other-example.net` are two different sites.

Do not equate "same-origin" (which restricts Web Storage access) with "same-site" (part of cookie-sending logic). Iframe scenarios, browser policies, CORS, and storage partitioning mechanisms add further restrictions.

## 3. Comparing cookies, localStorage, and sessionStorage

| Criterion | Cookie | `localStorage` | `sessionStorage` |
|---|---|---|---|
| Scope | Host/domain, path, same-site policy, and browser restrictions | By origin; may be subject to partitioning depending on context | By origin and tab session |
| Creation/reading | Server via HTTP header; JavaScript via `document.cookie` if allowed | JavaScript via `localStorage` | JavaScript via `sessionStorage` |
| Automatically sent in HTTP requests | **Possible**, when the request meets conditions | **No** | **No** |
| Prevent JavaScript from reading value | `HttpOnly` for cookies with this attribute | No `HttpOnly`-equivalent flag | No `HttpOnly`-equivalent flag |
| Lifetime | Session or `Max-Age`/`Expires`; also depends on browser | No built-in TTL; persists until deleted/revoked/restricted | Typically tied to tab session |
| Typical capacity | Small, around a few KB per cookie; actual limits vary | Typically larger than cookies; quotas vary by browser | Similar, subject to quotas and browser limits |
| Suitable for | Authentication sessions, certain preferences needed by the server | Non-sensitive UI preferences, small caches with application-level expiration | Temporary, non-sensitive per-tab UI state |
| Notable risks | Tracking, CSRF, overly broad sending, misconfigured scope/attributes | XSS reading data, long persistence, external scripts reading/sending | XSS, tab-scope confusion, data persisting within session |

**Capacity and lifetime are not hard guarantees.** The rule of roughly 4 KB for cookies or a few MB for Web Storage is only a common estimate. You must test on target browsers and environments, and handle `QuotaExceededError` or cases where the API is blocked. Do not use these stores for large or critical data without a recovery plan.

### 3.1. Types of data that should and should not be stored

| Need | Potentially suitable option | Privacy and security notes |
|---|---|---|
| Maintain web login session | Session cookie with appropriately configured `HttpOnly; Secure; SameSite` | Server-side authorization, CSRF protection, session lifecycle, logout, and session ID rotation are still required |
| Remember light/dark mode | `localStorage` or non-sensitive cookie | No need to tie to a user identifier if stored only locally |
| Selected filter tab during a work session | `sessionStorage` or in-memory state | Do not store sensitive data or secrets |
| Visit counts for analytics | Use only mechanisms approved for the purpose and legal basis | Minimize identification, limit duration, and respect user choices |
| Store passwords, OTPs, private keys | **Do not store in any of the three mechanisms** | Avoid placing secrets in common client-side stores |
| Store account access/refresh tokens | Avoid placing in Web Storage by default | Evaluate authentication architecture; XSS can read Web Storage, while cookies have CSRF and other risks |
| Store health records, detailed financial information | Usually unsuitable for common client storage | Requires purpose, limits, security, server-side controls, and risk assessment |

**`localStorage` is not "safe just because it stays on the user's machine."** JavaScript executing within the page's origin can read the data and send it over the network if permitted; this includes certain third-party scripts embedded directly by the website.

## 4. Cookie lifecycle: from creation to expiration

### 4.1. Creating cookies via HTTP

Example HTTPS response from an application server:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=opaque_random_session_id; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
Content-Type: application/json
```

In this example:

- `__Host-session` is the session cookie name. The actual value must be an **unpredictable random session ID** issued by the server, not an email, sequential ID, or password.
- `Secure` requires the cookie to be sent over HTTPS connections within the applicable scope. It does not replace TLS for all other flows.
- `HttpOnly` prevents JavaScript from accessing the cookie value via `document.cookie`; the browser can still send the cookie in HTTP requests.
- `SameSite=Lax` restricts certain cases of sending cookies from cross-site contexts. It helps mitigate CSRF but **does not replace** CSRF protections for state-changing operations.
- `Path=/` indicates the path scope; `Path` is not a security authorization boundary.
- `Max-Age=1800` requests a lifetime of 1,800 seconds (30 minutes) in the browser. Server-side expiration must also be managed.
- The `__Host-` prefix requires the cookie to be created from a secure context, have `Secure`, `Path=/`, and **not declare `Domain`**. This prefix helps prevent extending the cookie to other hosts in supporting browsers.

The server typically maintains an additional session record linked to the session ID and user permissions in a managed store. A cookie does not necessarily carry the entire user profile; an **opaque random session ID** is usually only a reference to server-side state.

### 4.2. Session cookies and persistent cookies

- **Session cookie:** does not declare `Max-Age` or `Expires`, and is typically kept until the browser session ends; some browsers may restore sessions after a restart.
- **Persistent cookie:** has `Max-Age` or `Expires`, and may persist across multiple browser sessions until it expires or is deleted/restricted.
- **`Max-Age`** expresses a relative lifetime in seconds and is generally preferred over `Expires` when both are present.
- **`Expires`** uses a timestamp; clock skew and browser behavior mean it should not be treated as the sole mechanism for expiring a security session.

**Privacy design:** cookie lifetimes should be determined by purpose. Cookies used for short sessions should not be kept indefinitely; cookies serving analytics must have an appropriate retention period, a clear renewal policy, and management of related server-side data.

### 4.3. Host-only cookies, Domain, and Path

If `Domain` is not set, a cookie is typically **host-only**, applying only to the host that set it.

If `Domain=example.com` is set, the cookie may be sent to `example.com` and eligible subdomains such as `app.example.com`. This expansion can create additional access paths or risks if subdomains are managed by different teams.

`Path=/billing` causes the cookie to be sent only for URLs matching the path scope; however, **`Path` must not be used as a permission isolation mechanism between applications on the same host**. Separate origins/hosts and proper server-side authorization are required where trust boundaries exist.

### 4.4. SameSite and cross-site cookies

| Value | General meaning | Note |
|---|---|---|
| `SameSite=Strict` | Restricts sending cookies in requests originating from another site | May affect navigation flows into logged-in pages |
| `SameSite=Lax` | Allows certain top-level cross-site navigations using safe methods, while blocking many other cross-site cases | Do not treat as the sole CSRF control; do not use GET for state-changing operations |
| `SameSite=None` | Allows the cookie to be considered for sending in cross-site contexts | Must be accompanied by `Secure`; actual sending is still subject to browser blocking/partitioning policies |

Third-party cookies were historically widely used to track activity across websites. However, the ability to send/read cross-site cookies **varies by browser, privacy settings, browsing mode, and partitioning technologies**. Do not build systems on the assumption that every browser will accept third-party cookies.

Some browsers support **partitioned cookies** for controlled embedding purposes, using attributes such as `Partitioned`. This is a mechanism that scopes cookies by top-level site in supporting contexts, **not a license to track users without notice or an appropriate legal basis for processing**. Verify actual support and behavior rather than relying on a single header value.

### 4.5. Deleting cookies

Example of a server expiring a session cookie:

```http
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
```

Deletion must specify the exact **name, host/domain, and path** used at creation; cookies with the same name but a different `Path` or `Domain` may still remain. At the same time, the server must **invalidate the session server-side**, because deleting a cookie copy in one browser does not revoke a session ID that has been copied or an active session on another device.

`HttpOnly` cookies typically must be deleted via a server `Set-Cookie` response; JavaScript cannot read or manipulate their values like ordinary cookies.

## 5. Using localStorage properly

### 5.1. Basic JavaScript interface

Example of storing a **non-sensitive** UI preference:

```javascript
const KEY = "ui.theme";

function saveTheme(theme) {
  if (!["light", "dark", "system"].includes(theme)) {
    throw new Error("Unsupported theme");
  }
  try {
    localStorage.setItem(KEY, theme);
  } catch {
    // Storage may be blocked or quota may be exceeded.
    // The application should still work using in-memory selection.
  }
}

function readTheme() {
  try {
    const value = localStorage.getItem(KEY);
    return ["light", "dark", "system"].includes(value)
      ? value
      : "system";
  } catch {
    return "system";
  }
}

function clearTheme() {
  try {
    localStorage.removeItem(KEY);
  } catch {
    // Depending on app requirements: log error without sensitive details.
  }
}
```

Key methods:

- `setItem(key, value)`: stores a string; objects must be explicitly serialized, e.g., with `JSON.stringify`.
- `getItem(key)`: reads a string or `null` if absent.
- `removeItem(key)`: deletes a specific application key.
- `clear()`: deletes **every key** for the origin in the corresponding store; use with caution as it can delete data belonging to other features on the same origin.

Web Storage **has no built-in TTL attribute**. If data should only live for seven days, the application must store a timestamp and check it on every read; also note that the browser may delete the data earlier.

### 5.2. Example of application-enforced expiration

```javascript
const PREF_KEY = "dashboard.filters.v1";
const MAX_AGE_MS = 7 * 24 * 60 * 60 * 1000;

function writeFilters(filters) {
  const record = {
    expiresAt: Date.now() + MAX_AGE_MS,
    value: filters
  };
  try {
    localStorage.setItem(PREF_KEY, JSON.stringify(record));
  } catch {
    // Do not depend entirely on storage for the application to function.
  }
}

function readFilters() {
  try {
    const raw = localStorage.getItem(PREF_KEY);
    if (!raw) return null;

    const record = JSON.parse(raw);
    if (
      typeof record.expiresAt !== "number" ||
      record.expiresAt <= Date.now()
    ) {
      localStorage.removeItem(PREF_KEY);
      return null;
    }
    return record.value;
  } catch {
    // Malformed schema data or storage unavailable.
    return null;
  }
}
```

This is **application-layer TTL logic**, which does not guarantee the browser will delete the key at the exact expiration time. For personal data, checking only when the user returns may not satisfy scheduled deletion requirements: choose an appropriate storage solution and corresponding deletion workflow.

### 5.3. What is sessionStorage for?

```javascript
// Temporary state for a UI step, containing no secrets.
sessionStorage.setItem("wizard.step", "2");

const step = sessionStorage.getItem("wizard.step") ?? "1";

sessionStorage.removeItem("wizard.step");
```

`sessionStorage` can help preserve multi-step page state across reloads. It **does not automatically disappear after logout time** if the tab remains open and the application does not clear it. Nor should it be used to store passwords or tokens just because its name contains the word "session."

### 5.4. Difference between same-site and same-origin

Consider three URLs:

- `https://app.example.com`
- `https://api.example.com`
- `https://app.example.com/settings`

The first two are **cross-origin**, so they do not directly share `localStorage` via standard APIs. The first and third are **same-origin**, so they can share `localStorage` keys despite different paths. There is no attribute like `Path=/settings` to partition `localStorage` by directory.

Therefore, if multiple applications without a shared trust boundary run on the **same origin**, they can collide on key names or read data stored by another application. Separating services by URL path **does not create read isolation for Web Storage**.

## 6. Security risks to understand

### 6.1. XSS and Web Storage

**Cross-site scripting (XSS)** occurs when untrusted JavaScript code executes in the page's context. If it happens, that code can read `localStorage`, `sessionStorage`, and non-`HttpOnly` cookies accessible to the page, and exfiltrate the data.

For example, if a website keeps an access token in `localStorage`: if XSS occurs, the token can be stolen and used outside the browser. An `HttpOnly` cookie can **prevent JavaScript from directly reading the cookie value**, but **does not block all impacts of XSS**: malicious code can still interact with the page or send requests to which the browser attaches the cookie.

Appropriate controls include: context-aware output encoding/escaping, avoiding injection of untrusted HTML, auditing dependencies, using Content Security Policy as defense in depth, reducing session privileges/lifetimes, and designing appropriate authentication mechanisms. No single cookie flag replaces XSS protection.

### 6.2. CSRF and automatically sent cookies

**Cross-site request forgery (CSRF)** exploits the fact that a browser may automatically send authentication cookies in requests to a target website, tricking a user into triggering an unintended action.

To reduce the risk:

- Choose `SameSite` appropriately, but do not rely solely on this attribute.
- Use anti-CSRF tokens or an equivalent mechanism appropriate to the architecture.
- Validate `Origin`/`Referer` where appropriate; do not treat this as a standalone solution for all cases.
- Do not use GET requests for updates, deletions, or transactions with side effects.
- Configure CORS and credential-sending modes deliberately.

**Trade-off:** storing tokens in Web Storage avoids automatic cookie sending, but carries the risk of being read via XSS; `HttpOnly` cookies reduce the risk of JavaScript reading the value, but require handling CSRF and session management. The choice must be based on authentication architecture, threat model, and operational processes.

### 6.3. Cookies should not contain passwords or profile data

An encrypted or signed cookie can still expose **metadata**, is repeated on every HTTP request, and resides on the device. If an application puts detailed personal data directly in a cookie, it increases the surface area for leakage through logs, proxies, browsers, and third-party systems. Reduce cookie values to a minimal session ID in most web applications.

**Do not put sensitive tokens in URLs.** URLs can enter browser history, referrers, access logs, and analytics tools. If a system uses one-time authentication codes in links, manage short lifetimes, purpose, revocation, and avoid unnecessary logging or collection.

### 6.4. What can third-party scripts see?

An analytics library embedded via a traditional `<script>` tag typically runs in the **origin context of the embedding page**. If the website grants JavaScript execution permissions to that code, the library can read the `localStorage` keys that the page's JavaScript can read, unless other design and controls restrict this behavior.

Conversely, content running inside a **cross-origin iframe** has different access restrictions and may be subject to separate blocking/partitioning policies. Do not assume that "code loaded from another domain cannot read the website's localStorage"; what matters is **which context the code executes in**.

## 7. Cookies, tracking, and analytics

### 7.1. Different purposes

| Purpose group | Examples | Privacy questions |
|---|---|---|
| **Essential functionality** | Login session, load balancing, security, storing privacy choices | Is it truly necessary and minimal for the functionality requested by the user? |
| **User preferences** | Language, display mode, UI configuration | Can the choice be stored locally without attaching an identifier? |
| **Analytics/measurement** | View counts, action flows, traffic sources, conversion evaluation | Are long-lived identifiers or individual-level data needed? |
| **Personalization** | Content recommendations, remembering usage behavior | Have data scope and the ability to object/withdraw been transparently disclosed? |
| **Advertising/retargeting** | Campaign effectiveness measurement, cross-site tracking | Is there an appropriate legal basis, recipient control, and ability to restrict tracking? |

A cookie's name **does not determine its purpose**. One cookie may only store a theme; another may contain a tracking ID that persists for months. `localStorage` can also hold a unique analytics ID read by a script and sent over the network; not being sent automatically via HTTP **does not make tracking via localStorage less sensitive in terms of purpose**.

### 7.2. First-party and third-party

**First-party** describes the context of the website the user is visiting and technologies tied to that context. **Third-party** typically refers to embedded technologies or services belonging to another party that may participate in data processing.

However, **classification by domain name is not sufficient to draw privacy conclusions**. An analytics identifier set by the website itself (first-party) can still be used to track broad behavior; a third party can process server-collected data even without setting a third-party cookie.

Browser protections against third-party cookies can vary by product, version, privacy mode, and user policy. Therefore, analytics products should not rely solely on cross-site cookies. And fingerprinting techniques must not be used to bypass user privacy choices.

### 7.3. Tracking does not live only in cookies

Tracking can occur via:

- IDs stored in `localStorage` or IndexedDB.
- SDKs sending events from a page or app to an analytics server.
- Tracking pixels and URLs with campaign parameters.
- IP addresses, user-agents, and browser information.
- Combining multiple signals to identify or link a device (*fingerprinting*).
- Server-side analysis of behavior collected on the client side.

Therefore, **deleting cookies does not automatically stop tracking** if an analytics script still sends events, the server still retains identifiers, or other channels continue collecting. Privacy management must cover **all collection mechanisms and sharing flows**.

## 8. Designing choice and consent

Data processing requires a **specific purpose and an appropriate basis under applicable law**. For certain technologies that store or read information on a device, or for analytics/advertising, an organization may need to obtain prior consent; exemptions for strictly necessary functionality and details on consent standards depend on local law.

There is no universal global legal rule that every cookie requires a banner, nor a rule that replacing cookies with `localStorage` avoids obligations. Obligations generally relate to **purpose, type of information, device access behavior, and receiving systems**.

### 8.1. Recommended Privacy by Design flow

```mermaid
flowchart TD
    A["User visits website"] --> B["Load essential functions, do not enable optional tracking"]
    B --> C["Read valid privacy choice if available"]
    C --> D{"Valid choice already exists?"}
    D -- "No" --> E["Explain purposes and allow selection"]
    E --> F["Save choice and notice version"]
    D -- "Yes" --> G["Apply the exact choice"]
    F --> G
    G --> H{"Is analytics permitted?"}
    H -- "Yes" --> I["Initialize approved analytics"]
    H -- "No" --> J["Do not initialize or send optional analytics"]
    I --> K["Allow viewing/editing/withdrawing choice"]
    J --> K
    K --> L["On change: stop processing, clean up data as appropriate, update server"]
```

Design principles:

1. **Transparency before choice:** explain purpose categories, data types, partners, retention periods, and how to change choices.
2. **Separate by purpose:** essential functionality differs from analytics, marketing, and personalization. Do not bundle all optional purposes into an unclear single choice.
3. **No early activation:** if an activity requires prior consent, do not load the SDK/write IDs/send events before a valid choice is made.
4. **Allow refusal/withdrawal:** design easy re-access to privacy settings and enforce across relevant collection sources.
5. **Minimal state storage:** store only enough information to apply the choice; do not turn the choice record into a new tracking ID.
6. **Scoped data cleanup:** delete cookies/storage for stopped purposes where appropriate and handle data already stored on servers or with recipients according to policy, obligations, and user requests.
7. **Version-based review:** when the list of partners or purposes changes significantly, evaluate whether to re-display notice or request a new choice.

### 8.2. Code example: initialize analytics only when permitted

This is an **illustrative architectural pattern**, using `startApprovedAnalytics` and `stopApprovedAnalytics` as product-implemented integration points. Storing choices in `localStorage` is only one part of the workflow; if there are obligations to store proof, notices, or sync with a server, those must be added appropriately.

```javascript
const CONSENT_KEY = "privacy.choice.v1";
const NOTICE_VERSION = "2026-01";

function readChoice() {
  try {
    const raw = localStorage.getItem(CONSENT_KEY);
    if (!raw) return null;
    const choice = JSON.parse(raw);

    if (
      choice.noticeVersion !== NOTICE_VERSION ||
      typeof choice.analytics !== "boolean"
    ) {
      return null;
    }
    return choice;
  } catch {
    return null;
  }
}

function saveChoice(analyticsAllowed) {
  const choice = {
    noticeVersion: NOTICE_VERSION,
    analytics: Boolean(analyticsAllowed),
    updatedAt: new Date().toISOString()
  };
  try {
    localStorage.setItem(CONSENT_KEY, JSON.stringify(choice));
  } catch {
    // Do not infer "consent" when the choice cannot be saved.
    // An appropriate fallback is needed so the user can still exercise their choice.
  }
  applyChoice(choice);
}

function applyChoice(choice) {
  if (choice && choice.analytics === true) {
    startApprovedAnalytics(); // run only the approved SDK
  } else {
    stopApprovedAnalytics();  // must genuinely stop sending events
  }
}

// On application initialization:
applyChoice(readChoice());

// When the user chooses:
document.querySelector("#allow-analytics")
  .addEventListener("click", () => saveChoice(true));
document.querySelector("#reject-analytics")
  .addEventListener("click", () => saveChoice(false));
```

**Mandatory notes for real-world implementation:**

- Optional SDK code **must not execute or collect before** the choice check, if the activity requires prior consent. The example assumes `startApprovedAnalytics` loads the SDK only when needed.
- Upon withdrawal, `stopApprovedAnalytics` must genuinely stop collection, handle existing analytics cookies/IDs, and stop sending data from other channels (including server mechanisms if in scope). Not every library supports stopping/clearing, so specific capabilities must be reviewed.
- If saving the choice fails, **do not enable analytics by default**. There must be a fallback sufficient for the user to make and maintain their choice.
- `NOTICE_VERSION` must reflect the actual notice version and choice state. The date `2026-01` is only an example token, implying no legal requirement.
- If the user uses multiple devices or is logged in, server-side synchronization/updating of choices may be needed according to permissions and policy. A `localStorage` key on one device does not control all system-wide processing flows.
- "No more cookies" does not mean "historical data deleted." Determine the scope of consent withdrawal/data deletion requirements under applicable law, processing agreements, and retention policies.

### 8.3. Governance questions to answer

- Is it truly necessary to store a **stable ID** to count visits, or can aggregated counts, shorter timeframes, or data-minimization methods be used?
- If an analytics partner is added, do data flows, access rights, and deletion responsibilities change?
- Can an **opt-out choice** be exercised while core functionality still works?
- Where are choices stored, who has access, and after how long are they reviewed?
- Through what process can users view, change, or request deletion of data linked to them?
- Has the organization considered a **privacy impact assessment** for large-scale, sensitive, or multi-source tracking?

## 9. Designing retention, deletion, and synchronization

Browser-side data can be actively deleted, expire automatically, or become inaccessible. However, data already **sent to the server** lives in a different lifecycle.

| Component | Action at end of purpose | Limitations to note |
|---|---|---|
| Session cookie | Expire cookie and invalidate server session | Deleting the cookie in one browser does not revoke an exposed copy of the session ID |
| Analytics cookie | Stop writing/sending and delete the exact purpose-specific cookie | Same-name cookies with different path/domain or belonging to partners may exist |
| `localStorage` | Delete the exact application key or namespace | Deleting on one origin/browser does not delete data on other origins/devices |
| `sessionStorage` | Clear on flow completion/logout if needed | Closing a tab does not replace server-side data management |
| Server-side event log | Limit retention, access rights, and delete/anonymize per procedure | Logs, indexes, snapshots, backups, and vendors have different retention schedules |
| Analytics SDK/partner | Stop sending, revoke identifiers, and coordinate related requests | Data already sent does not disappear just because the client deleted cookies |

**Delete the exact keys.** Avoid calling `localStorage.clear()` indiscriminately if independent features share an origin. Likewise, a website's JavaScript cannot delete all `HttpOnly` cookies or all data a partner has stored on its own origin.

Maintain a **data inventory** per purpose: cookie/key name, origin or domain, forwarding destination, retention period, system owner, access rights, deletion method, and backups. This inventory supports fulfilling data subject rights and changing analytics platforms without missing data streams.

## 10. Practical verification with Developer Tools

A manual inspection workflow helps uncover discrepancies between design and actual website behavior.

1. Open the test website in a clean browser session; open Developer Tools and go to **Storage/Application** (section name varies by browser).
2. Inspect **Cookies**: name, domain, path, expiration, and `Secure`, `HttpOnly`, `SameSite` flags; note that only allowed cookies are visible via `document.cookie`.
3. Inspect **Local Storage** and **Session Storage** by origin. Ensure there are no passwords, access tokens, or unnecessary sensitive data.
4. In **Network**, observe `Set-Cookie` headers in responses and `Cookie` headers in requests; inspect requests sent to analytics and third-party systems.
5. Before optional analytics is approved, verify **no analytics events are sent** and no identifiers for that purpose are created.
6. Choose to allow analytics: verify the correct SDK, cookies/keys, events, retention/lifetimes, and endpoints are used.
7. Withdraw the choice: verify sending stops, appropriate cookies/keys are deleted, and server/partner data is handled per design requirements.
8. Reload the page, close/reopen tabs or browser, switch origins/subdomains, and test private mode to observe actual persistence behavior.
9. Verify logout revokes the server-side session and old requests no longer have access, even if the session ID was copied in the test environment.
10. Repeat across supported browsers, including cases where third-party cookies are restricted or storage is blocked.

**Do not use real personal information or live tokens in tests.** Use test accounts, dummy values, and dedicated test endpoints.

### 10.1. Suggested test case matrix

| Scenario | Expected result |
|---|---|
| First visit to page, no choice made yet | Only essential functionality operates; no optional analytics sent if prior consent is required |
| Select reject | No analytics ID created or sent; settings can be reopened |
| Select consent | Only selected purposes are enabled; lifetimes and recipients are accurate |
| Withdraw consent after data exists | Further sending stops, client is cleaned/adjusted, and server/partner data is handled per scope |
| Reload page | Active choice is reapplied; SDK is not triggered early |
| Open another tab on same origin | `localStorage` is typically shared; `sessionStorage` is tab-scoped |
| Open another subdomain | Cannot directly read `localStorage` of the old origin |
| Block third-party cookies | Core functionality still works appropriately; no hard dependency on cross-site tracking |
| Simulate XSS in a controlled test environment | No secrets stored in Web Storage; appropriate XSS and session protections in place |
| Logout | Server-side session invalidated; cookies expired; no unnecessary personal data retained |

## 11. Practical case study: e-commerce website

A website needs three capabilities:

1. Maintain a login session to view orders.
2. Remember the user's dark mode preference.
3. Measure product views and marketing campaigns.

**Design A — use localStorage for everything:** the website stores the access token, email, theme, and long-lived tracking ID in `localStorage`. This is easy to code, but increases the impact if malicious JavaScript is injected; the tracking ID and email can link behavior long-term. Using `localStorage` instead of cookies **does not change the nature of the tracking purpose**.

**Design B — separate by purpose and minimize:**

- Login session uses a session cookie with appropriate `Secure`, `HttpOnly`, `SameSite`, a random session ID, and server-side expiration/revocation. XSS defenses, CSRF protection, and server-side authorization are in place.
- Dark mode uses key `ui.theme=dark` in `localStorage`, without linking to an account ID unless synchronization is required.
- Analytics is enabled only after defining purpose, appropriate processing basis, and user choice if required. Prioritize aggregate metrics and limit persistent identifiers.
- Marketing is controlled separately from analytics if the two purposes differ, avoiding equating consent for "measurement" with consent for "advertising."
- The withdrawal workflow stops all related collection flows and handles existing IDs/data, rather than just calling `document.cookie` to delete one cookie.
- The product team maintains an inventory of technologies, receiving partners, retention periods, deletion channels, and risk assessments when changing SDKs.

**Expected outcome:** the system still delivers all three capabilities with only the necessary data, while reducing secret-leakage risks and enabling transparency, sharing control, and privacy rights.

## 12. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "Cookies are only for advertising." | Cookies are also used for sessions, security, functionality, and user preferences. |
| "`localStorage` isn't sent over HTTP, so it can't track." | JavaScript or SDKs can read and actively send data; tracking depends on purpose and processing flows. |
| "`sessionStorage` is safe for storing tokens because it only lives in the tab." | JavaScript executing within the origin can still read it; XSS remains a risk. |
| "`HttpOnly` cookies make a page immune to XSS." | `HttpOnly` blocks reading cookies via JavaScript, but XSS can still interact with the page and send requests carrying the cookie. |
| "`SameSite=Lax` or `Strict` is enough to stop CSRF." | Safe action design, server-side controls, and appropriate anti-CSRF mechanisms are still needed. |
| "Deleting cookies means deleting all personal data." | Data already sent to servers/partners, logs, and copies must be handled separately. |
| "Our website's cookies are always accepted." | Blocking, partitioning, user choices, and browsers can alter behavior. |
| "Putting cookies in a banner is enough for compliance." | Requires purpose, legal basis, transparency, valid choice where needed, sharing/retention limits, and handling data subject rights. |
| "Setting a cookie to a hash makes the data anonymous." | Hashes or stable IDs can still be matched, linked, and used for identification in specific contexts. |

## 13. Cookie and Web Storage design checklist

- [ ] Defined the **purpose** of every cookie, `localStorage`/`sessionStorage` key, and related SDK flow.
- [ ] Distinguished essential functionality from analytics, personalization, marketing, and optional purposes.
- [ ] **Minimized collection**: no passwords, sensitive tokens, or unnecessary personal data in Web Storage.
- [ ] Session cookies have appropriate `Secure`, `HttpOnly`, `SameSite`, domain/path scope, and minimum required lifetime.
- [ ] Managed server-side session revocation, XSS/CSRF protection, and API authorization.
- [ ] Controlled third-party scripts; understood data read access by **execution context**, not just script source domain.
- [ ] Assessed whether a tracking technology requires consent or another legal basis in the applicable context.
- [ ] Optional technologies are not enabled before meeting choice/processing-basis requirements.
- [ ] Users can view and change choices; withdrawal takes effect across relevant collection channels.
- [ ] Defined TTLs, deletion methods across browsers/origins, and handling of data on servers, logs, and partners.
- [ ] Tested with DevTools across reject, allow, withdraw, logout, and storage-restriction modes.
- [ ] Maintained inventory documentation and considered a privacy impact assessment when tracking carries significant risk.

## 14. Self-check

**Q1.** An application stores the session ID in `localStorage` because "the browser doesn't automatically send it to the server." Does this eliminate all session hijacking risks?

**Hint:** No. If XSS exists, malicious JavaScript can read the session ID and exfiltrate it. Appropriate session design and XSS controls are required.

**Q2.** Why is `HttpOnly` useful for session cookies yet CSRF protection is still needed?

**Hint:** `HttpOnly` prevents JavaScript from reading the cookie value, but the browser can still automatically send the cookie in eligible requests; CSRF exploits this automatic sending.

**Q3.** An analytics SDK writes an ID to `localStorage` and sends events on page load. An organization deletes all marketing cookies when a user rejects. Has tracking stopped?

**Hint:** Not necessarily. The SDK may still read the `localStorage` ID and continue sending events. Both the SDK, ID stores, and data processed server-side/by partners must be controlled.

**Q4.** Can `https://app.example.com` read `localStorage` of `https://api.example.com` simply because both share "example.com"?

**Hint:** Not via standard Web Storage APIs. The two URLs are different **origins** due to different hosts. Cookie domain scoping and `SameSite` criteria are separate concepts.

**Q5.** When a user logs out, does `document.cookie = "session=; Max-Age=0"` guarantee all sessions are cleared?

**Hint:** No. The cookie may have a different path/domain or `HttpOnly`; more importantly, the server must invalidate the session and handle session IDs existing on other devices by design.

**Q6.** Should a single `consent=true` key be used for both analytics and advertising?

**Hint:** No, if these are distinct purposes with separate choices. Transparent purpose, choice validity, and notice version must be reflected.

### Key takeaway

**Cookies are a state storage mechanism that can automatically travel with HTTP requests; `localStorage`/`sessionStorage` are JavaScript data stores scoped by origin and corresponding session.** Neither mechanism automatically guarantees security, anonymity, or privacy compliance. The right choice starts with **purpose, minimal data, reader/recipient scope, lifetime, and deletability**, and only then the storage API. For tracking and analytics, manage **actual data flows, third-party technologies, and user choices** across the entire lifecycle.
