# Same-origin storage

> **Chapter:** Storage security  
> **Module:** Application Security — Browser Security (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`)

Browsers provide several client-side state storage mechanisms: `localStorage`, `sessionStorage`, IndexedDB, Cache Storage, cookies, and communication channels such as BroadcastChannel. These mechanisms have different sharing scopes. A page on a different origin cannot arbitrarily read an application's `localStorage` data, but the actual boundaries also depend on the storage type, browsing context, and the browser's partitioning policies.

The key distinction is between **origin**, **site**, and **storage key**. Origin defines the traditional same-origin access boundary; site is used in decisions such as SameSite and certain anti-tracking mechanisms; a storage key may include both the origin and the top-level site to isolate the state of the same origin when it is embedded under different websites. Therefore, two documents with the same origin are not guaranteed to always share a single storage bucket across every embedded context in modern browsers.

This lesson focuses on storage scope, the difference between same-origin and same-site, how browsers partition third-party state, and how to test those boundaries. Partitioning results can vary by browser, version, privacy mode, and user permissions; you should measure on target browsers rather than assuming uniform behavior.

## 1. Learning objectives

After this lesson, you can:

1. Explain the origin tuple and distinguish an origin from a site.
2. Describe the scope of `localStorage`, `sessionStorage`, IndexedDB, and Cache Storage.
3. Distinguish web origin storage from cookie scope.
4. Explain why third-party storage may be partitioned by top-level site.
5. Identify the differences between partitioning, blocking, and the Storage Access API.
6. Test storage across tabs, same-origin iframes, cross-origin iframes, and different top-level sites.
7. Understand the limits of BroadcastChannel, workers, and service workers in a partitioned storage context.
8. Assess XSS risks when storing tokens or sensitive data in browser storage.
9. Distinguish storage partitioning from cross-origin isolation (COOP/COEP).
10. Build a security checklist and test suite for browser storage.

## 2. Three concepts to distinguish: origin, site, and storage key

A traditional **origin** is the tuple of scheme, host, and port:

```text
scheme + host + port
```

For example, the following URLs do not share the same origin:

| URL | Reason |
| --- | --- |
| `https://app.example.test` | Base origin |
| `http://app.example.test` | Different scheme |
| `https://app.example.test:8443` | Different port |
| `https://widget.example.test` | Different host |
| `https://other.test` | Different site |

**Site** is commonly understood as a schemeful site: scheme plus registrable domain (eTLD+1), according to the Public Suffix List. Thus, `https://app.example.test` and `https://widget.example.test` are two different origins but can be the same site; `http://app.example.test` and `https://app.example.test` have different schemeful sites.

**Storage key** is the concept a browser uses to identify a shared state bucket. In addition to the origin, the browser may include the top-level site or other contextual information in the key. Exact details are a matter of standards and browser implementations; applications should not assume a storage key always consists only of the origin.

## 3. Same-origin does not mean same-site

Two same-origin pages share the same scheme, host, and port. They are generally permitted to access the same `localStorage` and IndexedDB area if they reside in the same storage partition.

Two same-site pages may differ in subdomain or port, so they are still cross-origin. For example:

- `https://app.example.test` and `https://widget.example.test`: different origins, usually the same site.
- `https://app.example.test` and `https://app.example.test:8443`: different origins; the schemeful site can still be the same site because port is not part of the site definition.
- `https://app.example.test` and `https://other.test`: different origins and different sites.

SOP uses origin to restrict DOM access and many APIs. SameSite cookies use the site concept. Storage partitioning can use the top-level site together with the origin to isolate state. Do not use the term “same-site” to conclude that two pages are allowed to read the same `localStorage`.

## 4. Scope of localStorage

`localStorage` stores string key/value pairs and persists across closing and reopening tabs, depending on storage policies and user settings. Under the traditional model, it is bound to the origin:

- Same scheme, host, and port can access the same storage area.
- Different scheme, host, or port results in a different storage area.
- Tabs of the same origin generally observe each other's changes.
- Same-origin iframes can use that origin's storage area if the browser permits access in the current partition.

Example:

```js
localStorage.setItem("theme", "dark");
const theme = localStorage.getItem("theme");
console.log(theme);
```

`localStorage` is a synchronous API. Do not store large data or perform heavy operations on the UI thread, as this can slow down the page. In browsers with storage partitioning, the localStorage of an origin embedded in a third-party context may live in a different partition from the localStorage when that origin is top-level. Some modes may also block or restrict third-party storage.

## 5. Scope of sessionStorage

`sessionStorage` is scoped by origin and top-level browsing context (typically corresponding to a page session/tab). Same-origin documents within the same tab, including same-origin iframes, can share the session storage area of that page session. Different tabs typically have separate areas.

```js
sessionStorage.setItem("checkout-step", "shipping");
console.log(sessionStorage.getItem("checkout-step"));
```

When a new window is opened with an opener relationship, the browser may initialize the new window's sessionStorage with a copy of the state from the window that opened it. After creation, the two page sessions are independent; changes in one window do not automatically synchronize to the other.

Do not use sessionStorage as a secret vault. Same-origin JavaScript can read the data, and XSS in the origin can exfiltrate it. “Session” in the API name refers to the page session lifecycle; it does not mean the data is protected like an HttpOnly session cookie.

## 6. IndexedDB

IndexedDB is an asynchronous client-side database suitable for structured data, indexes, and larger capacity than localStorage. Databases are bound to the context's storage key; under the traditional model, the base scope is the origin, whereas modern partitioning can isolate third-party data by top-level site.

Example of opening a database:

```js
const request = indexedDB.open("app-data", 1);

request.onupgradeneeded = () => {
  const db = request.result;
  if (!db.objectStoreNames.contains("settings")) {
    db.createObjectStore("settings", { keyPath: "key" });
  }
};

request.onsuccess = () => {
  const db = request.result;
  const tx = db.transaction("settings", "readwrite");
  tx.objectStore("settings").put({ key: "theme", value: "dark" });
};
```

IndexedDB is not a safe storage area against XSS. Scripts running in the origin can access the database according to the context's permissions. Do not store refresh tokens, unprotected private keys, or long-lived sensitive data just because IndexedDB has structure and a more complex API than localStorage.

## 7. Cache Storage and Service Worker

Cache Storage is an API that allows applications to store Request/Response pairs for offline use or resource loading optimization. It differs from the HTTP cache managed automatically by the browser: Cache Storage is manipulated via JavaScript and is typically bound to the context's storage key.

```js
const cache = await caches.open("app-shell-v3");
await cache.put("/offline.html", new Response("<h1>Offline</h1>", {
  headers: { "Content-Type": "text/html; charset=utf-8" }
}));
```

A Service Worker has registration and scope by origin/path, but storage and worker usage in third-party contexts are also subject to the browser's storage key/partitioning rules. Do not assume a service worker registered in a top-level context will have the same state when the same origin is embedded under a different top-level site.

Cache Storage can contain sensitive responses. Avoid caching API responses containing account data without an explicit caching, logout, and invalidation strategy. When logging out or switching users, clear related caches and do not rely on the browser to clean up data in time automatically.

## 8. Cookies do not follow the origin tuple like localStorage

Cookies are a case that needs to be distinguished separately. Cookies are sent based on domain/host, path, Secure, SameSite, and other attributes; port does not create a cookie boundary the way an origin does.

| Attribute | Scope |
| --- | --- |
| Host-only cookie (no Domain) | Only the host that set the cookie |
| `Domain=example.test` | Can be sent to the domain and matching subdomains |
| `Path=/account` | Restricts matching request paths; not a strong security boundary |
| `Secure` | Only sent over secure transport according to cookie rules |
| `HttpOnly` | Prevents JavaScript from reading the cookie via `document.cookie` |
| `SameSite` | Controls sending cookies according to site context |

Two applications on different ports of the same host can still receive the same matching cookie because cookies are not partitioned by port. Conversely, localStorage for the two ports belongs to two different origin areas. This is a clear example showing that cookie scope is not origin scope.

## 9. Cookie partitioning and CHIPS

Cookies can be partitioned by top-level site using Partitioned Cookies (CHIPS), using the `Partitioned` attribute together with `Secure`:

```http
Set-Cookie: widget_session=opaque; Secure; HttpOnly; SameSite=None; Partitioned; Path=/
```

Partitioned cookies are stored keyed by the top-level site context alongside standard cookie information. The same widget origin embedded under two different top-level sites can receive two separate cookie partitions. This allows the widget to maintain some embedded state without sharing that cookie across all websites.

CHIPS does not mean all cookies are automatically partitioned; it is a distinct cookie mechanism with explicit attributes and browser support that must be verified. Partitioned cookies also do not replace authentication, authorization, or CSRF protection.

## 10. Third-party storage partitioning

When an origin is embedded inside another website, the browser may treat it as a third-party context. To limit cross-site user tracking, the browser may partition or restrict the state of this context.

For example, `https://widget.example.net` is embedded in:

- `https://shop.example.org`
- `https://news.example.com`

If storage is partitioned by top-level site, the widget gets a separate bucket in each parent page. A value created when the widget is embedded in shop will not necessarily appear when the widget is embedded in news, even though the iframe URL and widget origin are identical.

Browsers may implement different strategies: partition storage, block third-party access, require user interaction/permission, or support APIs to request access to unpartitioned state. Behavior varies by browser, version, settings, privacy mode, and storage type.

## 11. Storage key model with top-level site

To visualize partitioning, a conceptual model can be used:

```text
Storage key ≈ origin + top-level site (+ other context components)
```

This is an explanatory model, not a single standard formula across all browsers/APIs. It helps explain two cases:

1. Origin A opened top-level: the bucket has origin A and top-level site A.
2. Origin A embedded in top-level site B: the bucket has origin A and top-level site B.

If the browser partitions storage, these two buckets are different. Therefore, the iframe may see its own storage rather than data written when A was top-level.

Partitioning by top-level site is different from SOP. SOP answers whether a script from one origin may access a document from another origin; partitioning determines which state bucket the current context is using.

## 12. Same-site cross-origin vs. cross-site iframes

To test partitioning, you need to distinguish:

| Top-level page | Embedded frame | Relationship |
| --- | --- | --- |
| `https://app.example.test` | `https://widget.example.test` | Cross-origin, usually same-site |
| `https://app.example.test` | `https://widget.other.test` | Cross-origin, cross-site |
| `https://app.example.test` | `http://app.example.test` | Different origin and different schemeful site |

Two subdomains with the same registrable domain and same scheme are usually same-site, yet still cross-origin. A browser may partition third-party state by top-level site, so a same-site iframe may be handled differently from a cross-site iframe. Do not use a test with only two different ports to draw conclusions about third-party partitioning: different ports create cross-origin contexts but do not create a different top-level site.

## 13. BroadcastChannel and communication channels

BroadcastChannel allows eligible contexts to communicate by channel name without holding direct references to each other:

```js
const channel = new BroadcastChannel("app-events");
channel.postMessage({ type: "THEME_CHANGED", theme: "dark" });

channel.addEventListener("message", (event) => {
  console.log("Received:", event.data);
});
```

Joining a channel is restricted by origin and, in browsers with partitioning, may also be restricted by storage key. Therefore, two same-origin contexts opened under different top-level sites do not necessarily see the same channel in all browsers.

Do not treat BroadcastChannel as a security bus. Any eligible context within the same scope can send messages; always validate schemas and never transmit tokens or secrets. For cross-origin parent/iframe communication, use `postMessage` with origin/source and schema checks rather than assuming BroadcastChannel bypasses SOP.

## 14. Storage Access API

Some embedded services need access to their own first-party cookies or state when running in a third-party context, such as a sign-in widget or commenting system. The Storage Access API provides a mechanism for a frame to request access to unpartitioned state under browser-defined conditions.

Illustrative example:

```js
async function requestUnpartitionedAccess() {
  if (!document.hasStorageAccess || !document.requestStorageAccess) {
    return { supported: false };
  }

  if (await document.hasStorageAccess()) {
    return { supported: true, granted: true };
  }

  try {
    await document.requestStorageAccess();
    return { supported: true, granted: true };
  } catch (error) {
    return { supported: true, granted: false, error: error.name };
  }
}
```

In practice, browsers may require user activation, prior top-level interaction with the site, permissions, or other conditions. Call the API after an explicit user action and handle denial cases. The API does not guarantee every browser will grant access, nor is it a way to bypass privacy policies.

Do not request Storage Access just to avoid a partition-aware design. If a widget can operate with partitioned state, that is usually the option with fewer privacy dependencies.

## 15. Storage partitioning is not CORS

CORS determines whether cross-origin JavaScript is allowed to read a response. Storage partitioning determines which storage bucket a context uses or whether it is permitted to access third-party state.

| Mechanism | Question |
| --- | --- |
| SOP | May a script access the DOM/data of another origin? |
| CORS | Does the server allow another origin to read the response? |
| SameSite | Should the cookie be sent in this site context? |
| Storage partitioning | Which state partition is this context using? |
| Storage Access API | Can a frame request access to some unpartitioned state? |

Adding `Access-Control-Allow-Origin: *` does not share an iframe's localStorage with the top-level context. Conversely, two contexts sharing a storage bucket does not automatically grant permission to read cross-origin API responses.

## 16. Security risks of storing data client-side

Storage APIs are not secret vaults. Scripts running within an origin can read the data that the origin is permitted to access. If an application has DOM XSS, an attacker can read localStorage, sessionStorage, and IndexedDB, and exfiltrate the data.

Principles:

- Do not store long-lived access tokens/refresh tokens in localStorage if a more secure session cookie can be used.
- Authentication cookies should consider `Secure`, `HttpOnly`, `SameSite`, host-only scope, and an appropriate lifetime.
- Do not store passwords, private keys, or sensitive data just because storage has a large quota.
- Treat data in IndexedDB/Cache Storage as data accessible to same-origin scripts.
- Do not trust storage data when reading it back; validate schemas and enforce permissions on the server.
- Delete related data upon logout, account switch, or session revocation.

Encrypting data in localStorage/IndexedDB with a key that same-origin JavaScript can obtain does not protect the data against XSS running in that origin. Encryption at rest can help in certain threat models, but it does not replace preventing malicious scripts from obtaining runtime access.

## 17. Stored data can be evicted or limited

Browsers can enforce quota limits, evict data under storage pressure, delete storage when users clear site data, or apply privacy policies. Private browsing may have different lifecycles and limits. Do not assume client-side data persists forever or is always written successfully.

You can check approximate storage usage:

```js
if (navigator.storage?.estimate) {
  const { usage, quota } = await navigator.storage.estimate();
  console.log({ usage, quota });
}
```

Applications should handle quota errors, transaction aborts, missing data, and the ability to resynchronize from the server. Client-side storage should be treated as a cache or convenience state when data is recoverable; critical business data requires an authoritative server-side source of truth.

## 18. Cross-origin isolation does not change the storage boundary

Cross-origin isolation is typically configured using COOP and COEP in a secure context to isolate the browsing context and enable capabilities such as `SharedArrayBuffer`. Its status can be checked with:

```js
console.log({
  isolated: self.crossOriginIsolated,
  sharedArrayBuffer: typeof SharedArrayBuffer
});
```

`crossOriginIsolated === true` does not disable SOP, does not allow reading another origin's localStorage, and does not merge all storage partitions into one shared bucket. It also does not automatically disable third-party storage partitioning.

When testing storage, test origin/partitioning independently of COOP/COEP. You can enable cross-origin isolation and repeat the tests; storage boundaries must still adhere to the origin and storage partition enforced by the browser.

## 19. Inspecting storage in DevTools

DevTools typically includes an Application or Storage panel to inspect:

- Local Storage by origin.
- Session Storage by tab/context.
- IndexedDB databases and object stores.
- Cache Storage entries.
- Cookies by host/domain/path/partition key if displayed by the browser.
- Service Worker registrations and related caches.

When debugging iframes, select the correct frame execution context in the Console. The top-level page Console and the iframe Console may access different storage areas. Record the URL, origin, top-level site, browser/version, privacy mode, and permission state.

Do not rely solely on the DevTools UI to draw conclusions about partitioning: different browsers display partition keys or third-party state differently. Combine DevTools inspection with JavaScript tests running inside each context.

## 20. Lab A — Testing origin scoping

Run two lab pages on the same hostname but different ports, for example:

- `http://localhost:8000`
- `http://localhost:8001`

On the first page:

```js
localStorage.setItem("origin-probe", "from-port-8000");
console.log(localStorage.getItem("origin-probe"));
```

On the second page:

```js
console.log(localStorage.getItem("origin-probe"));
```

**Expected:** The two ports are two different origins, so localStorage is not shared. Repeat with an IndexedDB database of the same name and observe that each origin has a separate database. Changing the scheme or hostname also creates a different origin.

## 21. Lab B — Same-origin iframe and sessionStorage

Create a same-origin parent and child, embedding the child via an iframe. From the parent, write a key to localStorage and sessionStorage; from the child, read them back:

```js
// Parent
localStorage.setItem("frame-probe", "shared-origin");
sessionStorage.setItem("tab-probe", "same-page-session");
const frame = document.querySelector("#same-origin-frame");
frame.contentWindow.postMessage({ type: "READ_PROBE" }, location.origin);
```

In the child, read both keys and send the result back to the parent using `postMessage` with an exact `targetOrigin`. Then open the same URL in a new tab and compare `sessionStorage`.

**Expected:** A same-origin frame within the same page session can share the corresponding localStorage and sessionStorage areas. A new tab has its own sessionStorage; if opened with an opener, the browser may initialize an initial copy.

## 22. Lab C — Third-party storage partitioning

Prepare two different lab sites, for example:

- Top-level A: `https://site-a.test`
- Top-level B: `https://site-b.test`
- Widget: `https://widget.test`

1. Open `widget.test` directly at top-level and write `localStorage.setItem("partition-probe", "top-level-A")`.
2. Open `site-b.test` with an iframe pointing to `widget.test`.
3. Inside the iframe, read `partition-probe` and write a different value.
4. Reopen `widget.test` at top-level and check the top-level value.
5. Repeat with the widget embedded under `site-a.test` and `site-b.test`.

**Expected:** A browser with partitioning may give the iframe a separate bucket keyed by top-level site, or block third-party storage. Some environments/configurations may yield different results. Record the browser/version explicitly and distinguish between an “empty bucket”, a “separate partition”, and a “blocked API”.

## 23. Lab D — Same-site cross-origin vs. cross-site

Create `https://app.example.test` and `https://widget.example.test` with the same scheme/registrable domain; then create a different top-level site such as `https://host.other.test`. Use the same widget origin inside an iframe under each parent and read the marker.

**Expected:** App and widget are cross-origin but usually same-site. The widget embedded under `other.test` is third-party cross-site. Compare the results to see that the origin boundary and top-level-site partitioning are two different axes. Do not use two different ports as a test of site partitioning.

## 24. Lab E — Cookie scope and Partitioned cookies

On the widget server, test two cookies:

```http
Set-Cookie: host_session=one; Secure; HttpOnly; SameSite=None; Path=/
Set-Cookie: partition_session=two; Secure; HttpOnly; SameSite=None; Partitioned; Path=/
```

Embed the widget under two different lab top-level sites. Inspect cookies in requests to the widget server and observe DevTools.

**Expected:** Standard cookies may be blocked or handled according to third-party cookie policy; a cookie with `Partitioned` is designed to be isolated by top-level site in supporting browsers. Results depend on browser and settings. Do not use real cookies or real accounts in the lab.

## 25. Lab F — Cross-origin isolation does not open storage

Create two lab origins and configure the response of one page with:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

In the Console, check:

```js
console.log(self.crossOriginIsolated);
console.log(typeof SharedArrayBuffer);
console.log(localStorage.getItem("origin-probe"));
```

Repeat the storage check across another origin and an iframe. **Expected:** `crossOriginIsolated` can be `true` if all requirements are met, but it does not grant permission to read cross-origin storage and does not merge partitions. If `false`, check secure context, COOP/COEP, and blocked resources.

## 26. Storage Access API and blocked state

In the third-party lab, check support and status:

```js
const supported =
  typeof document.hasStorageAccess === "function" &&
  typeof document.requestStorageAccess === "function";

console.log({ supported });
if (supported) {
  console.log("Has access:", await document.hasStorageAccess());
}
```

If testing a permission request, attach it to a button clicked by the user and handle rejection. Do not call it automatically in a loop or right on page load. Browsers may require prior interaction, user activation, or other conditions.

## 27. Common design mistakes

| Mistake | Why it is wrong | How to handle |
| --- | --- | --- |
| Assuming same-site means same-origin | Subdomains/ports can have different origins | Compare scheme, host, and port |
| Assuming localStorage is always partitioned only by origin | Third-party contexts may be partitioned by top-level site | Test the storage key on target browsers |
| Using two ports to test cross-site partitioning | Different ports create cross-origin, not a new site | Use two different lab registrable domains |
| Assuming cookies follow the origin tuple | Cookies are not partitioned by port and have Domain/Path rules | Review cookie scope separately |
| Storing refresh tokens in localStorage | Same-origin XSS can read the token | Prefer appropriate HttpOnly/Secure cookies and secure session design |
| Treating IndexedDB as a secret vault | Same-origin scripts can access the database | Do not store secrets just because storage is structured |
| Relying on third-party cookie blocking for access control | Browser policies change and are not authorization | Enforce authentication/authorization on the server |
| Calling Storage Access API automatically | May be denied by the browser and hurt UX | Request only upon meaningful user action |
| Assuming crossOriginIsolated opens storage access | COOP/COEP do not alter SOP/storage keys | Test isolation and storage as separate concerns |
| Caching sensitive responses without invalidation | Stale data may persist after logout/user switch | Design cache lifecycle and delete data intentionally |

## 28. Browser storage review checklist

- [ ] Origin, site, and storage key are distinguished in the design.
- [ ] It is documented which data is stored in localStorage, sessionStorage, IndexedDB, Cache Storage, and cookies.
- [ ] It is not assumed that two same-origin contexts always share one bucket when one is a third-party iframe.
- [ ] localStorage and IndexedDB are tested in both top-level and third-party contexts.
- [ ] sessionStorage is tested per tab/page session and for opener behavior.
- [ ] Same-site cross-origin is distinguished from cross-site.
- [ ] Host-only, Domain, Path, Secure, HttpOnly, and SameSite cookie attributes are reviewed.
- [ ] Partitioned cookies are used only with a clear understanding of top-level-site partitioning and browser support.
- [ ] BroadcastChannel/workers/service workers are evaluated under the active storage partition.
- [ ] Storage Access API is used only when needed, with user interaction and appropriate fallback.
- [ ] Long-lived credentials or secrets are not stored in JavaScript-accessible storage.
- [ ] Quota, eviction, transaction failure, and private browsing are handled.
- [ ] Caches containing account data have expiry, invalidation, and logout cleanup.
- [ ] Cross-origin isolation is evaluated separately from storage partitioning.
- [ ] Tested across supported browsers/versions and privacy modes.
- [ ] Test results record top-level site, origin, frame tree, and user permissions.

## 29. Self-check questions

1. What components make up an origin?
2. How does same-site differ from same-origin?
3. How does `localStorage` differ from `sessionStorage` in scope and lifecycle?
4. How are IndexedDB and Cache Storage affected by storage keys?
5. Why is a cookie not an origin-tuple storage API?
6. What does third-party storage partitioning change when the same widget is embedded under two sites?
7. How does partitioning differ from blocking?
8. What need does the Storage Access API address, and why is it not always granted?
9. Why can XSS read `localStorage` and IndexedDB?
10. Does `crossOriginIsolated` change cross-origin storage access permissions?
11. Why must two sites with different registrable domains be used when testing site partitioning?
12. What information should be recorded so a storage test is reproducible?

## 30. Key takeaways

Browser-side storage has multiple scopes. `localStorage` and IndexedDB traditionally bind to the origin; `sessionStorage` also binds to the page session/tab; Cache Storage and related APIs can be subject to the browser's storage key. Cookies use host/domain/path rules and SameSite, not the origin tuple. In third-party contexts, modern browsers may partition or block state by top-level site.

Distinguish same-origin from same-site, test with appropriate lab origins/sites, and record browser/version details. Do not store secrets in storage readable by same-origin JavaScript; design logout, cache invalidation, and fallbacks for blocked storage. **Cross-origin isolation does not open cross-origin storage access: SOP, storage partitioning, cookie policy, and COOP/COEP enforce different boundaries.**
