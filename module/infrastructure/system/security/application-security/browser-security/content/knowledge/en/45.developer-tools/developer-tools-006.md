# Browser Storage Inspection: Inspecting Data Stored in the Browser

## Learning Objectives

After this lesson, learners can:

1. Open the appropriate Application or Storage tool in DevTools to inspect a website's data.
2. Distinguish cookies, `localStorage`, `sessionStorage`, `IndexedDB`, Cache Storage, and the HTTP cache.
3. Explain origin scope, top-level site, and browser storage partitioning.
4. Read cookie attributes such as `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, `Expires`, and `Partitioned`.
5. Inspect Web Storage, IndexedDB, and Cache Storage data without accidentally exposing credentials.
6. Inspect service workers, offline caches, and per-frame data.
7. Understand quota, eviction, persistent storage, and data lifecycle.
8. Use Console and Network to cross-check stored data against requests/responses.
9. Assess risks of XSS, CSRF, token persistence, and residual sensitive data.
10. Clear storage selectively, test logout, and record findings safely.

> **Context:** The Browser Security module analyzes security boundaries between the browser, origin, cookies, and web applications to understand Same-Origin Policy, CORS, and isolation mechanisms; while practicing defenses against XSS, CSRF, and clickjacking using CSP, Trusted Types, and security headers. Browser storage inspection helps verify where data is actually stored, what access scope it has, how long it persists, and whether it can be exposed via scripts or requests.

## 1. Why Inspect Browser Storage?

Web applications commonly store state to maintain login sessions, UI preferences, offline data, API results, or user-entered content. Data can reside in multiple places with different lifecycles.

For example, an application might use:

- Cookies to send session identifiers in requests.
- `localStorage` to store UI preferences.
- `sessionStorage` to store state for a single tab.
- `IndexedDB` to store offline data or large drafts.
- Cache Storage to hold responses managed by a service worker.
- The HTTP cache to reuse resources according to cache headers.
- Origin Private File System (OPFS) to store origin-private files.

If you look only at cookies, a tester may miss tokens in `localStorage`, personal data in `IndexedDB`, or sensitive responses in Cache Storage.

### Questions to Answer During Inspection

1. Which storage type holds the data?
2. Which origin, tab, or top-level site does the storage belong to?
3. Which scripts can read the data?
4. Is the data sent automatically in requests?
5. Does the data persist across reloads, tab closure, logout, or browser restarts?
6. Is the data partitioned in third-party contexts?
7. When clearing data, do service workers and caches still retain copies?
8. Are any credentials or PII stored longer than necessary?

## 2. Opening Application or Storage in DevTools

In Chrome and Chromium-based browsers, the storage inspection area is typically under the **Application** tab in DevTools. Some browsers or versions may name it **Storage** or arrange it differently.

### Opening DevTools

1. Open the website to inspect in an authorized environment.
2. Open DevTools via the browser menu or corresponding shortcut.
3. Select the Application tab.
4. If the tab is not visible, open the tab overflow menu or More tools and select Application.
5. In the sidebar, expand Storage, Cookies, IndexedDB, Cache Storage, and Service Workers.

### Selecting the Right Frame and Origin

A page may embed iframes from multiple origins. Storage for the top-level document and storage for an iframe can differ.

Before reading data:

- Identify the URL and origin of the page being inspected.
- Identify which frame owns the data.
- Check the top-level site if the frame is third-party.
- Do not assume all entries in the sidebar belong to the same origin.
- Cross-check the origin shown in DevTools against the actual URL.

### UI Varies Across Browsers

Menu names, Clear site data button placement, and how cookie partitions and IndexedDB are displayed may vary across Chrome, Edge, Firefox, and Safari. Use storage concepts and security boundaries as your baseline, then map them to the target browser's UI.

## 3. Origin, Site, and Storage Key

To read storage accurately, you must distinguish origin from site.

### Origin

An origin is defined by scheme, host, and port:

    https://app.example.test:443

The URLs below have different origins:

    https://app.example.test
    http://app.example.test
    https://api.example.test
    https://app.example.test:8443

`localStorage` and `IndexedDB` are normally scoped by origin. Another origin cannot directly read the current origin's storage through ordinary JavaScript.

### Site

The concept of site is typically based on scheme and registrable domain according to browser/public suffix rules. Site is not synonymous with origin.

For example:

    https://app.example.test
    https://api.example.test

These are two different origins, yet usually the same site. `SameSite` cookies and several anti-tracking mechanisms use the site concept, whereas `localStorage` uses origin.

### Storage Key and Partitioning

Modern browsers can partition storage by storage key, not just a simple origin. In third-party contexts, the top-level site may be part of the key to prevent the same third party from sharing state across multiple websites.

Example with an iframe:

    Top-level site A
      └── iframe tracker.example

    Top-level site B
      └── iframe tracker.example

The browser can provide two isolated storage areas for `tracker.example` across the two different top-level sites. Details depend on the browser, API, and privacy policy.

### Do Not Infer Storage Access Solely from URLs

Two pages with the same origin but inside different partition contexts may not see the same state. Conversely, two different subdomains do not share `localStorage` merely because they share a registrable domain.

During testing, record the origin, top-level site, frame, and browser version.

## 4. Cookies in DevTools

Cookies are data stored by the browser and optionally sent with requests according to `Domain`, `Path`, `Secure`, `SameSite`, expiration, and other rules.

In Chrome DevTools:

1. Open Application.
2. Expand Storage → Cookies.
3. Select the relevant origin/host from the list.
4. Inspect each cookie and its attributes.
5. Cross-check against requests in Network.

Do not copy cookie values into reports, tickets, or chats. Session cookies are often credentials that can be abused if exposed.

### Attributes to Inspect

| Attribute | Meaning | Questions to Check |
| --- | --- | --- |
| Name | Cookie name | Does the name disclose sensitive data? |
| Value | Cookie value | Is it a session/token or PII? |
| Domain | Applicable host or domain | Does it need to be shared across subdomains? |
| Path | Request path attached to | Is the scope broader than needed? |
| Expires / Max-Age | Expiration timestamp or lifetime | Does the cookie persist longer than intended? |
| Secure | Sent only over secure connections per cookie rules | Is `Secure` enabled for auth cookies? |
| HttpOnly | Disallows JavaScript reading via `document.cookie` | Is `HttpOnly` enabled for session cookies? |
| SameSite | Restricts cookie sending in cross-site contexts | Is `Lax`, `Strict`, or `None` appropriate? |
| Partitioned | Cookie partitioned by top-level site in supported models | Is a partitioned cookie needed? |

### Host-Only vs. Domain Cookies

If a cookie omits the `Domain` attribute, it is usually host-only and sent only to the host that set it.

If a cookie sets:

    Domain=example.test

it may be sent to that domain and matching subdomains. Only broaden `Domain` when the application genuinely needs to share sessions across subdomains.

### Path Is Not a Strong Security Boundary

`Path` determines which request paths receive the cookie, but should not be relied upon to isolate data between applications on the same host. Applications on the same host can interact in other ways, and the server must enforce separate session/authorization checks.

### Secure

`Secure` restricts sending the cookie over insecure connections per cookie rules. It does not encrypt the cookie inside the browser profile and does not stop same-origin scripts from reading the cookie if `HttpOnly` is missing.

### HttpOnly

`HttpOnly` prevents page JavaScript from reading the cookie via `document.cookie`. The cookie is still sent automatically by the browser per cookie rules and can still be viewed in DevTools by anyone controlling the browser profile.

`HttpOnly` reduces the risk of cookie theft via XSS, though XSS can still send requests on the user's behalf within the active session.

### SameSite

- `Strict`: restricts sending cookies in cross-site contexts.
- `Lax`: permits certain safe top-level navigations per browser rules.
- `None`: allows cookies in cross-site contexts when `Secure` requirements are met.

`SameSite` helps mitigate CSRF, but does not replace CSRF tokens, `Origin`/`Referer` checks, or other controls suited to the threat model.

### Partitioned Cookies

Cookies with the `Partitioned` attribute (CHIPS) are partitioned by top-level site in supporting browsers. This lets a third-party service maintain separate state per embedding site.

Common example configuration:

    Set-Cookie: __Host-widget-session=opaque; Path=/; Secure; SameSite=None; Partitioned

Partitioned cookies are still cookies and still require checking `Secure`, host scope, lifetime, and purpose. For cookies used in third-party contexts, `SameSite=None` is typically declared alongside `Secure`; check specific requirements of target browsers. Do not assume all browsers behave identically.

### Cookie Prefixes

Certain prefixes impose additional requirements on cookies:

- `__Host-` requires `Secure`, `Path=/`, and no `Domain` attribute.
- `__Secure-` requires the cookie to have the `Secure` attribute.

Example:

    Set-Cookie: __Host-session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax

This is an illustrative session cookie configuration. Adjust `SameSite` and login flows to match actual architecture.

## 5. `document.cookie` and Inspection Limits

JavaScript can read cookies that lack `HttpOnly` and match the current document:

    console.log(document.cookie);

This command can leak credentials into Console history or screenshots. Do not run it on production accounts without justification and data-protection procedures.

### Why Doesn't `document.cookie` Show All Cookies?

- `HttpOnly` cookies cannot be read by JavaScript.
- Cookies not matching the current host/path do not appear.
- Expired cookies or cookies blocked by the browser are not returned.
- Partitioned cookies and third-party policies can affect visibility.

DevTools can display `HttpOnly` cookies that JavaScript cannot read. That does not mean page scripts have permission to read those cookies.

### Cookies Are Not `localStorage`

Cookies can be sent automatically in requests per domain/path/`SameSite` rules. `localStorage` is never automatically attached to HTTP requests; JavaScript must read it and explicitly send it.

This difference directly affects CSRF and XSS:

- Automatically sent session cookies create CSRF risk if endpoints lack defenses.
- Tokens in `localStorage` avoid some automatic-sending mechanisms, but are easily read by same-origin scripts during XSS.

## 6. `localStorage` Inspection

`localStorage` stores string key/value pairs and typically persists across reloads, tab closure, and browser profile restarts until cleared or evicted by the browser.

In DevTools:

1. Open Application → Storage → Local Storage.
2. Select the origin.
3. Inspect the key/value list, size, and edit/delete actions.
4. Identify which data belongs to the application, SDKs, or third-party libraries.

### Characteristics

- Normally scoped by origin.
- Data stored as strings.
- Synchronous API; large operations can block the main thread.
- Has no `HttpOnly`, `Secure`, or `SameSite` attributes like cookies.
- Same-origin JavaScript can read and write it.
- Not automatically sent with requests.

### Inspecting via Console

In a test environment:

    localStorage.setItem("demo-theme", "dark");
    localStorage.getItem("demo-theme");
    localStorage.removeItem("demo-theme");

Check entry count:

    localStorage.length;

List keys for test data:

    Array.from(
      { length: localStorage.length },
      (_, index) => localStorage.key(index)
    );

Do not dump all values into the Console or logs. Even keys can contain emails, account IDs, or personal data; inspect only needed metadata.

### Security Risks

Do not store passwords, long-lived refresh tokens, or unnecessary sensitive data in `localStorage`. Any JavaScript executing within the origin, including third-party scripts or XSS, can read this data.

`localStorage` has no automatic per-item expiration. Applications must manage versioning, lifetimes, and cleanup themselves.

### Storage Events

When another document sharing the same storage area modifies `localStorage`, related documents can receive a `storage` event. The document making the change does not receive the event for its own operation.

Example logging only the key name in a test environment:

    window.addEventListener("storage", (event) => {
      console.log("Storage key changed:", event.key);
    });

Do not log `oldValue`/`newValue` in environments with real data because they may contain tokens or PII.

## 7. `sessionStorage` Inspection

`sessionStorage` also stores string key/value pairs, but is tied to an origin and a top-level browsing context, typically corresponding to a tab.

In DevTools:

1. Open Application → Storage → Session Storage.
2. Select the tab's origin.
3. Inspect keys/values and lifecycle.
4. Open a new tab and compare state.
5. Close the tab and reopen to observe session data termination.

### Characteristics

- Partitioned by origin and browsing context.
- Usually persists across reloads within the same tab.
- Cleared when the tab/window closes per session lifecycle.
- Not automatically sent with requests.
- Same-origin JavaScript can read and write it.

### New Tabs and Opener

When a new browsing context is created with an opener, the browser may initialize `sessionStorage` with an initial copy from the opener per HTML specifications. Afterward, the two storage areas are independent; changes in one tab do not automatically sync to the other.

If a window is opened with `noopener` or in a context without an opener, initialization behavior differs. Do not assume every new tab starts with an empty `sessionStorage`.

### Using It Properly

`sessionStorage` suits temporary single-tab state such as wizard state or short-lived drafts. It is not a safe place to store secrets: same-origin XSS can still read it, and data can remain longer than expected while the tab stays open.

## 8. `IndexedDB` Inspection

`IndexedDB` is an asynchronous in-browser database suited for structured data and larger volumes than Web Storage.

In DevTools:

1. Open Application → Storage → IndexedDB.
2. Expand the database under the origin.
3. Inspect object stores and indexes.
4. Select an object store to browse records.
5. Check key paths, record counts, and data structures.
6. Use the refresh button if the app just changed schema or data.

### IndexedDB Components

| Component | Meaning |
| --- | --- |
| Database | Named and versioned database |
| Object store | Record store analogous to a table, though not an SQL table |
| Key | Record identifier |
| Key path | Property used as the key |
| Index | Lookup structure by property |
| Transaction | Scoped and moded group of read/write operations |

### Example Creating a Test Database

    const request = indexedDB.open("demo-notes", 1);

    request.onupgradeneeded = () => {
      const db = request.result;
      db.createObjectStore("notes", {
        keyPath: "id"
      });
    };

    request.onsuccess = () => {
      const db = request.result;
      const transaction = db.transaction(
        "notes",
        "readwrite"
      );
      transaction.objectStore("notes").put({
        id: "note-1",
        title: "Demo",
        body: "Test data only"
      });
    };

Do not run test-database creation snippets on a production origin without authorization; it creates persistent data in the profile.

### Inspecting Large Data

`IndexedDB` can hold Blobs, Files, nested objects, and offline data. DevTools may not display every byte or complex structure conveniently.

Do not export real records to attach to tickets without redaction. Records may contain tokens, PII, payment data, or sensitive content.

### Deleting Databases

Deleting a database in DevTools can cause the application to lose offline data, drafts, or unsynced queues. Perform this only on test profiles or after confirming the impact.

The application may also hold open database connections and block `versionchange` operations; DevTools may require closing connections or refreshing before deletion.

## 9. Cache Storage Inspection

Cache Storage is a response-storage API via the Cache API, commonly used by service workers to support offline functionality or network optimization.

It differs from the browser's HTTP cache:

| Cache Storage | HTTP cache |
| --- | --- |
| Managed by the application via Cache API | Managed by the browser per HTTP caching semantics |
| Commonly used by service workers | Driven by response headers like `Cache-Control`, `ETag`, `Vary` |
| May store responses based on app logic | May reuse responses per cache policy |
| Displayed under Application → Cache Storage | Inspected via Network and browser cache controls |

### Inspecting Cache Storage

1. Open Application → Cache Storage.
2. Select a cache name.
3. Inspect stored request URLs and response metadata.
4. Open necessary responses in a test environment.
5. Cross-check cache versions against the active service worker.
6. Confirm private responses are not cached or shared across wrong users.

### Caches Can Contain Sensitive Data

If a service worker caches personalized API responses, data can remain after logout or user switching if the app does not clear caches properly.

Do not cache sensitive responses under shared URLs without user/tenant separation. Consider both `Cache-Control` and service worker caching logic; HTTP cache headers do not automatically govern every entry created by the Cache API.

### Clearing Cache Storage

Clearing cache can stop offline applications from working until resources are re-fetched. Check whether the service worker immediately repopulates the cache after deletion.

### Disable Cache in Network Does Not Clear Cache Storage

The **Disable cache** option in the Network panel primarily disables using the browser's HTTP cache while DevTools is open. It does not delete Cache Storage entries created by the Cache API and does not replace clearing caches in the Application panel. When debugging offline behavior or service workers, inspect the HTTP cache, Cache Storage, and the active service worker controller separately.

## 10. Service Worker Inspection

A service worker is a script running in a separate environment that can handle `fetch` events, push notifications, background sync, and manage caches according to browser capabilities.

In DevTools:

1. Open Application → Service Workers.
2. Inspect the script URL, scope, and state.
3. Check whether the worker is `activated`, `waiting`, or `redundant`.
4. Use Update or Unregister in a test environment when needed.
5. Check options like "Bypass for network" or "Offline" if provided by the browser.
6. Cross-check Cache Storage against the worker version.

### Scope

Scope defines the range of URLs a service worker can control. Scope is not an authorization mechanism for server data.

### Unregister Does Not Clear Caches

Unregistering a service worker does not automatically delete all Cache Storage entries. Caches can persist until removed by the application or user.

Conversely, clearing caches does not necessarily unregister the service worker. When debugging offline behavior, inspect both states.

### Waiting Workers and Lifecycle

A new worker may stay in the `waiting` state until open clients stop using the old worker or `skipWaiting`/`clients.claim` mechanisms are applied. When investigating stale cache bugs, inspect the tab's controller and active worker rather than looking only at the new script file on the server.

## 11. OPFS and Other Storage Forms

Origin Private File System (OPFS) provides an origin-private file area in supporting browsers. It is commonly used for file-processing apps, large datasets, or in-browser database engines.

Example accessing the root directory:

    const root = await navigator.storage.getDirectory();

OPFS is not an arbitrary folder on disk where a website can browse everything. It is managed by the browser per origin/storage key and API permissions.
Accessing OPFS also requires a secure context in modern browsers.

### Storage Estimate

You can inspect storage usage estimates:

    const estimate = await navigator.storage.estimate();
    console.log({
      usage: estimate.usage,
      quota: estimate.quota
    });

The Storage API requires a secure context in modern browsers. Do not log user data details; `usage` and `quota` are browser estimates only.

### Persistent Storage

Applications can request persistent storage:

    const granted = await navigator.storage.persist();

Check status:

    const persisted = await navigator.storage.persisted();

The browser decides whether to grant it based on policy and usage signals. Persistent does not mean data is backed up, can never be lost, or is protected from XSS.

### Eviction

Browsers may evict storage data based on quota, disk pressure, profile policies, or user actions. Persistent storage may be better protected from certain automatic evictions, but can still be cleared by users or administrators.

Applications must sync critical data to the server by design, handle quota exceeded errors, and not assume browser storage is the sole copy.

## 12. Storage Partitioning and Third-Party Contexts

Browsers may partition third-party storage by top-level site to reduce cross-site tracking.

Example:

    https://shop.example.test
      └── iframe https://widget.vendor.test

    https://news.example.test
      └── iframe https://widget.vendor.test

The widget may receive separate storage partitions under the two parent pages. Third-party cookies, `localStorage`, `IndexedDB`, and other APIs have partitioning/permission rules that vary by browser.

### Inspecting in DevTools

- Identify the frame owning the storage.
- Identify the top-level site.
- Check whether cookies show a partition key column or `Partitioned` attribute if the UI supports it.
- Compare the same iframe across two different top-level sites.
- Test in a clean profile and target browser version.

### Do Not Confuse Partitioning with Same-Origin

Two contexts sharing the same iframe origin can still have different storage states due to top-level partitioning. Conversely, same-site but different-origin pages do not share `localStorage`.

### Storage Access API

Some browsers provide the Storage Access API so embedded third-party content can request access to unpartitioned storage under specific conditions. This API involves prompts, policies, and user-activation requirements that vary by browser.

Do not assume an iframe can always read third-party cookies or storage. Test actual behavior, granted permissions, and fallback when denied.

## 13. Storage and XSS Risks

Same-origin JavaScript can read `localStorage`, `sessionStorage`, `IndexedDB`, and Cache Storage accessible to the application. If XSS executes within the origin, an attacker can read data or perform actions on the user's behalf.

### Tokens in `localStorage`

Storing access tokens in `localStorage` exposes them to any same-origin script. XSS can exfiltrate the token.

Risk mitigation measures:

- Prevent XSS via context-aware output encoding and sanitization.
- Use CSP and Trusted Types where appropriate.
- Restrict third-party scripts.
- Avoid storing long-lived refresh tokens in Web Storage when safer architectural options exist.
- Consider a BFF and `HttpOnly`, `Secure`, `SameSite` session cookies.
- Limit token lifetimes and scopes.

A BFF does not eliminate XSS: malicious scripts can still send same-origin requests on the user's behalf in the active session. `HttpOnly` cookies prevent reading the cookie value, not all malicious actions.

### Web Storage Has No `HttpOnly`

You cannot attach `HttpOnly` to `localStorage` or `sessionStorage`. If data must be protected from page JavaScript, re-evaluate the storage architecture instead of trying to encrypt it using a key also residing in JavaScript.

### `IndexedDB` Is Not a Secret Area Either

`IndexedDB` can hold large or offline data, yet remains within the origin's authority. Same-origin XSS can call `IndexedDB` APIs and read records accessible to the application.

## 14. Storage and CSRF Risks

CSRF usually involves browser-automatically-sent credentials, especially session cookies. DevTools helps verify whether cookies are sent in requests.

### Inspecting Request Cookies

1. Open Network.
2. Perform a request to a sensitive endpoint in a test environment.
3. Select the request and check Cookies or Request Headers.
4. Check which cookies were sent and any exclusion reason if shown by the browser.
5. Cross-check `SameSite`, `Secure`, domain, and navigation context.

### Web Storage and CSRF

`localStorage`/`sessionStorage` values are not automatically sent by the browser in cross-site requests. However, if JavaScript reads a token from storage and attaches it to an `Authorization` header, requests have a different CSRF profile while still remaining exposed to XSS/token theft.

Do not conclude an application is immune to CSRF merely because tokens live in `localStorage`. Inspect endpoints, credentials, CORS, XSS, and how the client constructs requests.

### `SameSite` Cookies Do Not Replace All CSRF Defenses

`SameSite` can reduce cross-site requests carrying cookies, but you must also consider:

- Top-level navigation flows.
- `None; Secure` cookies.
- Same-site subdomains with different origins.
- Browser compatibility and legacy clients.
- Which HTTP methods endpoints accept.
- `Origin`/`Referer` validation and CSRF tokens.

## 15. Inspecting Data Across the Lifecycle

Storage inspection is not just reading values; you must verify when data is created, retained, and deleted.

### Reload

- `localStorage` usually persists.
- `sessionStorage` usually persists within the same tab.
- `IndexedDB` persists.
- Cache Storage persists.
- Cookies persist if unexpired and undeleted.
- Service workers continue following their own lifecycle.

### Tab Close

- `sessionStorage` for that browsing context ends.
- `localStorage`, `IndexedDB`, Cache Storage, and cookies usually persist.
- Service workers may remain or be woken by browser events.

### Logout

Check:

- Does the server revoke the session/token?
- Are session cookies expired/cleared with exact matching domain/path?
- Are tokens in `localStorage`/`sessionStorage` removed?
- Does `IndexedDB` still hold sensitive data?
- Does Cache Storage still hold personalized API responses?
- Does the service worker keep serving stale cached data?
- Are other tabs notified that the session ended?

A logout flow that deletes only cookies while leaving access tokens in `localStorage` or sensitive data in caches can create session residue.

### Clear Site Data

Clear site data can delete cookies, Web Storage, `IndexedDB`, Cache Storage, and other site data depending on the browser. It can cause loss of drafts, offline data, or unsynced state.

Use it only on test profiles or after confirming impact with the data owner.

## 16. Systematic Inspection Workflow

### Step 1 — Record the Environment

Record:

- Browser and version.
- Inspected URL/origin.
- Top-level site.
- Selected frame.
- Standard vs. private profile.
- Whether extensions or enterprise policies have an impact.

Do not record account IDs, cookie values, or tokens in notes.

### Step 2 — Inspect Each Storage Type

In order:

1. Cookies.
2. Local Storage.
3. Session Storage.
4. IndexedDB.
5. Cache Storage.
6. Service Workers.
7. OPFS or other storage if used by the application.

For each type, record keys/schema, purpose, lifetime, and sensitivity classification. Do not copy raw values unless necessary.

### Step 3 — Cross-Check with Network

1. Open Network and enable Preserve log when inspecting redirects/navigations.
2. Run login, data interaction, reload, and logout flows.
3. Inspect request `Cookie`, `Set-Cookie`, `Authorization`, and response cache headers.
4. Cross-check whether responses are placed into Cache Storage.
5. Check whether requests send Web Storage data in bodies/headers.

Preserve log retains requests across navigations within the DevTools session; HAR exports can contain URLs, headers, cookies, and bodies. Do not export real HARs without redaction.

### Step 4 — Verify Logout and Data Deletion

1. Record which storage types hold data before logout.
2. Perform logout.
3. Reload and attempt to access private routes.
4. Inspect remaining storage.
5. Open another tab of the same app and observe state synchronization.
6. Confirm the server rejects the revoked session.

### Step 5 — Check Partitioning

1. Use two test top-level sites.
2. Embed the same third-party iframe.
3. Observe storage and cookies in each context.
4. Test in a clean browser profile.
5. Record differences across browsers/versions.

## 17. Safe Console Inspection

The Console is useful for inspecting APIs, but can retain output in history, logs, or screenshots. Use test data and print only needed metadata.

### Check `localStorage` Entry Count

    console.log("localStorage entries:", localStorage.length);

### Check a Specific Test Key

    const demoValue = localStorage.getItem("demo-theme");
    console.log("demo-theme exists:", demoValue !== null);

Do not print values of keys that may contain tokens or PII.

### Check `sessionStorage`

    console.log("sessionStorage entries:", sessionStorage.length);

### Check `IndexedDB` Database Names

    if (indexedDB.databases) {
      const databases = await indexedDB.databases();
      console.log(
        databases.map((db) => ({
          name: db.name,
          version: db.version
        }))
      );
    }

The `databases()` API is not uniformly supported across all browsers. Do not print real object store records to the Console.

### Check Storage Estimate

    const estimate = await navigator.storage.estimate();
    console.log({
      usage: estimate.usage,
      quota: estimate.quota
    });

### Check Cookies from JavaScript

    console.log(
      "document.cookie is available:",
      typeof document.cookie === "string"
    );

Do not print `document.cookie`. Use Application → Cookies to inspect attributes; remember DevTools can display credential values.

## 18. Selective Data Deletion and Impact

DevTools usually offers deletion by storage type or Clear site data.

### Delete a Single `localStorage` Key

In a test environment:

    localStorage.removeItem("demo-theme");

### Clear All `localStorage` for the Origin

    localStorage.clear();

This affects all `localStorage` data for the current origin, not just the open app if multiple apps share the origin.

### Clear `sessionStorage`

    sessionStorage.clear();

Affects only the storage area of the current browsing context.

### Delete `IndexedDB`

You can delete a database in the Application panel or via the `deleteDatabase` API. Before deleting, check whether the app holds unsynced offline data or drafts.

### Clear Cache Storage

In the Console:

    const cacheNames = await caches.keys();
    console.log("Cache count:", cacheNames.length);

Delete a specific test cache:

    await caches.delete("app-cache-v1");

Do not delete all caches on a real profile without understanding the impact. A service worker may recreate caches on fetch or install.

### Delete Cookies

Deleting a cookie must match name, domain, and path; partitioned cookies also have a partition context. Use the Application panel to inspect the exact cookie and act intentionally.

### Clear Site Data

Clear site data is a broad action. It can delete cookies, storage, caches, and related data. Record pre-deletion state and perform it only in test environments or with explicit permission.

## 19. Privacy When Using DevTools

DevTools has privileges to display data that page JavaScript cannot read, such as `HttpOnly` cookies. Therefore, anyone operating DevTools must protect data just as when accessing sensitive systems.

Do not:

- Take screenshots with cookies/tokens/PII visible.
- Paste session cookies into the Console or chat.
- Export HARs containing `Authorization`/`Cookie` and send them raw.
- Share browser profiles or user data directories.
- Enable remote debugging on untrusted machines.
- Leave DevTools open on shared devices displaying real accounts.
- Run Console snippets of unknown origin to dump all storage.

If you need to share evidence:

- Use dummy or staging data.
- Mask values and retain only needed attribute names.
- Redact URL queries, `Authorization`, `Cookie`, and `Set-Cookie`.
- Keep only status, domain, attributes, and timestamps required for analysis.
- Delete temporary HARs/screenshots after completion per policy.

### Remote Debugging

Remote debugging protocols can allow clients to control the browser and read DOM, network, and storage. Do not expose remote debugging ports to public networks or untrusted processes.

## 20. Storage Security Testing

### Testing Token Persistence

1. Log in as a test user.
2. Inspect cookies and Web Storage.
3. Determine whether tokens/session identifiers are stored in `localStorage`, `sessionStorage`, or `IndexedDB`.
4. Log out.
5. Reload and verify whether old tokens are still sent.
6. Confirm the server rejects revoked/expired credentials.

### Testing `HttpOnly`

1. Inspect the session cookie in Application → Cookies.
2. Confirm `HttpOnly` is enabled.
3. Verify `document.cookie` does not return that cookie.
4. Verify requests still send the cookie per policy when the user uses the app.

### Testing `SameSite`/CSRF

1. Record `SameSite` and `Secure`.
2. Use a test environment with two sites.
3. Execute cross-site navigations and requests per test scenario.
4. Observe whether cookies are sent.
5. Inspect CSRF tokens or `Origin` validation on the server.

Do not conclude CSRF is mitigated solely from the `SameSite` attribute.

### Testing Cache Residue

1. Open private data as user A.
2. Check Cache Storage and HTTP cache behavior.
3. Log out user A.
4. Log in as user B in the same test profile.
5. Attempt to access cached data.
6. Confirm user A's responses are not displayed.

### Testing XSS Exposure

1. Use a lab page with test data.
2. Check whether storage holds unnecessary tokens or PII.
3. Assess which scripts within the origin can read storage.
4. Check CSP, Trusted Types, and the third-party script inventory.
5. Confirm sensitive data cannot be sent to unexpected endpoints.

## 21. Comprehensive Test Matrix

| Test Case | Action | Expected Result |
| --- | --- | --- |
| Origin boundary | Open two different origins | Web Storage is not shared automatically |
| Same site, different origin | Compare two subdomains | `localStorage` is isolated |
| Third-party partition | Embed same iframe on two top-level sites | Storage may be partitioned by the browser |
| `HttpOnly` cookie | Compare DevTools vs. `document.cookie` | DevTools can display; page JS cannot read |
| `Secure` cookie | Test request over test HTTP | `Secure` cookie is not sent per rules |
| `SameSite` cookie | Test cross-site navigation | Behavior matches `Lax`/`Strict`/`None` |
| Partitioned cookie | Inspect across two top-level sites | Different partition keys/states if browser supports |
| `localStorage` persistence | Reload tab | Data persists until cleared |
| `sessionStorage` | Reload same tab and open new tab | Same tab retains state; new tab has separate context per opener rules |
| `storage` event | Modify `localStorage` in another tab | Related documents receive event |
| `IndexedDB` | Create test database | Database/object store appears in DevTools |
| Cache Storage | Service worker caches test response | Entry appears in Cache Storage |
| HTTP cache | Reload resource with cache headers | Network shows cache behavior |
| Service worker unregister | Unregister worker | Cache Storage is not cleared by default |
| Logout | Clear session | Sensitive tokens/caches are no longer usable |
| Quota | Check estimate | Browser returns estimated usage/quota |
| Persistent storage | Call `persist()` | Browser decides whether to grant |
| Clear site data | Clear test data | Related storage is cleared per browser |
| HAR privacy | Export test request | Credentials and PII are redacted |
| Cache isolation | Switch users in same profile | Previous user's private responses are not visible |
| Storage XSS | Assess same-origin scripts | Web Storage/IndexedDB data assumed readable if XSS occurs |
| Console hygiene | Inspect keys/metadata | No raw tokens or PII printed |

## 22. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Inspecting only cookies | Misses tokens and data in Web Storage/IndexedDB/caches | Inspect all storage types |
| Confusing site with origin | Assumes subdomains share `localStorage` | Compare scheme, host, and port |
| Thinking `HttpOnly` hides cookies in DevTools | Misjudges inspection visibility | Distinguish DevTools from page JavaScript |
| Thinking `Secure` encrypts cookies in profile | Neglects on-device data protection | Use OS/profile security and shorten lifetimes |
| Storing long-lived refresh tokens in `localStorage` | XSS can read the token | Consider BFF/`HttpOnly` sessions and short-lived tokens |
| Thinking `sessionStorage` is always empty in new tabs | Overlooks opener copy behavior | Check `opener`/`noopener` and browsing context |
| Thinking deleting cookies is complete logout | Tokens or caches still remain | Clear/revoke all related credentials and caches |
| Thinking unregistering a service worker clears caches | Stale responses remain in Cache Storage | Inspect and clear each type separately |
| Confusing Cache Storage with HTTP cache | Misses caches managed by service workers | Inspect both Application and Network |
| Thinking Clear site data loses no data | Loses drafts/offline queues | Confirm sync and impact before clearing |
| Dumping all storage to Console | Exposes tokens/PII via logs and screenshots | Print only needed metadata |
| Exporting HARs raw | Cookies, `Authorization`, and queries exposed | Redact before sharing |
| Thinking storage partitioning is identical across browsers | Tests third-party behavior inaccurately | Record browser/version and top-level site |
| Thinking persistent storage can never be lost | Data lost when cleared by user/admin | Sync critical data and handle eviction |
| Using storage keys as authorization | IDOR or unauthorized access | Server enforces permissions on every request |

## 23. Reinforcement Questions

**Q1.** What scopes `localStorage`?

**Answer:** Typically the origin consisting of scheme, host, and port; browsers may also apply storage partitioning in third-party contexts.

**Q2.** How does `sessionStorage` differ from `localStorage`?

**Answer:** `sessionStorage` is bound to an origin and top-level browsing context, usually per tab; `localStorage` persists longer and is shared across same-origin documents within the same storage partition.

**Q3.** Why do `HttpOnly` cookies still appear in DevTools?

**Answer:** `HttpOnly` stops page JavaScript from reading the cookie via `document.cookie`, not DevTools of a user inspecting the browser profile from displaying attributes and values.

**Q4.** Does `SameSite` replace CSRF tokens?

**Answer:** No. `SameSite` reduces some cross-site requests carrying cookies, but navigations, subdomains, browsers, and endpoints must be evaluated; CSRF tokens/`Origin` validation may still be required.

**Q5.** How does Cache Storage differ from HTTP cache?

**Answer:** Cache Storage is managed by the application via the Cache API, typically by a service worker; the HTTP cache is managed by the browser per HTTP caching semantics and response headers.

**Q6.** Does unregistering a service worker delete Cache Storage?

**Answer:** Not by default. Caches must be checked and deleted separately.

**Q7.** Why must logout inspect `IndexedDB` and Cache Storage?

**Answer:** They can still retain personal data or cached responses after session cookies are cleared.

**Q8.** Does persistent storage guarantee data will never be deleted?

**Answer:** No. The browser may protect against some automatic evictions, but users or administrators can still delete data.

**Q9.** Should `document.cookie` be pasted into tickets?

**Answer:** No. Cookies can be credentials. Record only necessary metadata and redact values.

**Q10.** How does storage partitioning affect third-party iframes?

**Answer:** The same third-party origin may receive separate storage per top-level site, depending on the browser and API.

## 24. Summary

Browser storage inspection must cover cookies, `localStorage`, `sessionStorage`, `IndexedDB`, Cache Storage, HTTP cache, service workers, and areas like OPFS when used by the application. Each type has distinct scope, APIs, lifecycle, and transmission behavior. Origins are defined by scheme, host, and port; sites and storage keys can add top-level context to partition third-party data.

DevTools Application/Storage lets you inspect data and attributes that page JavaScript cannot necessarily read, especially `HttpOnly` cookies. Cross-check storage with Network, test logout, caching, and partitioning, and avoid printing raw values or exporting unredacted HARs.

Web Storage and `IndexedDB` are not secret areas against XSS. `HttpOnly` cookies reduce scripts' ability to read session values, but do not stop XSS from sending requests on the user's behalf. Cache Storage can retain personalized responses after logout if not managed properly. Clear site data, deleting databases, or deleting caches can lose offline data; perform these actions intentionally in test profiles or after confirming impact.

## References

1. [Chrome DevTools — Application panel](https://developer.chrome.com/docs/devtools/application): inspecting storage, cookies, IndexedDB, Cache Storage, and service workers.
2. [MDN — Web Storage API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Storage_API): `localStorage`, `sessionStorage`, and `storage` events.
3. [MDN — IndexedDB API](https://developer.mozilla.org/en-US/docs/Web/API/IndexedDB_API): in-browser databases and transactions.
4. [MDN — Cache API](https://developer.mozilla.org/en-US/docs/Web/API/Cache): Cache Storage and response caching.
5. [MDN — Service Worker API](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API): lifecycle and request interception.
6. [MDN — Cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Cookies): cookie attributes, scope, and security.
7. [MDN — Storage API](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API): quota, estimates, and persistent storage.
8. [WHATWG — HTML Standard: Web Storage](https://html.spec.whatwg.org/multipage/webstorage.html): `localStorage`/`sessionStorage` and `storage` event rules.
9. [W3C — Storage Standard](https://storage.spec.whatwg.org/): storage keys, buckets, and partitioning concepts.
10. [OWASP — HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): Web Storage risks and client-side data.
