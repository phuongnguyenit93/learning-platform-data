# Storage test

## Lesson objectives

After this lesson, you will be able to:

- Plan tests for browser-side storage areas: cookies, `localStorage`, `sessionStorage`, IndexedDB, and Cache Storage.
- Verify that data is partitioned by origin, browsing context, or top-level site according to the mechanism and target browser.
- Test access permissions, lifetime, cross-tab synchronization, quota, eviction, and persistence.
- Detect tokens or sensitive data stored where same-origin JavaScript can read them.
- Test logout, account switching, session revocation, and offline data cleanup.
- Use Playwright with isolated browser contexts to build repeatable, isolated storage tests.
- Distinguish browser storage behavior from HTTP caches, service workers, and server-side storage.

## 1. Why test storage?

Web applications store state in the browser to maintain login sessions, remember preferences, support offline usage, reduce requests, and synchronize across tabs. Each API has its own scope, lifecycle, limits, and security rules. A storage bug can cause a previous account's data to appear after switching users, allow tokens to be read when XSS occurs, leave the application using stale state, or cause unsynced offline data loss.

Storage testing must verify actual browser behavior, not merely check `setItem()` calls or IndexedDB schemas. For example, a test might confirm that an application clears `localStorage` on logout while overlooking IndexedDB, Cache Storage, or cookies. A service worker might continue serving responses from Cache Storage after a session cookie has been revoked. A third-party iframe might receive a storage area partitioned by top-level site, differing from opening that same origin at top-level.

Start by asking what data is stored, who can read it, how long it lives, when it must be cleared, and under what conditions the browser can automatically evict or partition it.

## 2. Classification of storage areas

| Mechanism | Primary scope | Lifecycle and characteristics | What to test |
| --- | --- | --- | --- |
| Cookie | By domain/host, path, attributes, and browser site/partition policy. | Can persist until expiration; session cookies follow browser session lifetime, though session restoration varies by browser. | `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, `Partitioned`, expiration, and request context. |
| `localStorage` | Origin; in some third-party contexts also subject to storage partitioning. | Usually persists across browser restarts until cleared or evicted by the browser. Synchronous, blocking API. | Origin isolation, XSS exposure, quota, cross-tab `storage` events, and logout cleanup. |
| `sessionStorage` | Origin within a top-level browsing context/tab. | Usually ends when the tab/window closes; a new tab opened from an opener may receive an initial copy per browser rules. | Tab isolation, reload, opener copy behavior, and data remaining after navigation. |
| IndexedDB | Origin; may be partitioned in third-party contexts. | Asynchronous database supporting object stores, indexes, and transactions; data can persist long-term. | Schema upgrades, transactions, version conflicts, quota, sensitive data, and cleanup. |
| Cache Storage | Storage managed by the app/service worker by origin and storage partition. | Retains `Request`/`Response` entries written by code until deleted or evicted by the browser. | Cache keys, private data, logout, versioning, and differences from HTTP cache. |
| Storage Buckets / OPFS | Origin/bucket-based storage APIs depending on browser support. | Designed for large application data or files; quota and support depend on the browser. | Support matrix, quota, cleanup, persistence, and isolation. |

Cookies are primarily used for the browser to attach credentials to requests; Web Storage and IndexedDB are directly readable by same-origin JavaScript. Cache Storage stores responses actively managed by the application. These mechanisms are not interchangeable and are not cleared by a single command.

## 3. Threat model and security invariants

Before writing tests, identify the data and behaviors that must be protected.

| Data/behavior | Risk | Invariant to test |
| --- | --- | --- |
| Access/refresh tokens | Same-origin script or XSS reads and exfiltrates tokens. | Sensitive tokens are not stored in Web Storage/DOM; auth cookies use appropriate attributes if the architecture selects cookies. |
| Profile and account data | User B sees User A's data after logout/login. | Private data is deleted or partitioned by account; the server always re-verifies permissions on reload. |
| Cache API | Service worker returns cached private responses. | Private routes are not placed in Cache Storage without an approved offline design. |
| Third-party widget | Widget reads state of the same origin at top-level or on another site. | Storage is partitioned/blocked per browser policy; the app does not rely on unguaranteed third-party state. |
| Offline drafts | Unsynced data is lost or read by another user. | Drafts are bound to an account with clear retention and account-switch handling. |
| Session cookies | Cookies are sent to the wrong host/path/site or read by JavaScript. | Cookies are sent only in intended contexts and cannot be read by scripts when `HttpOnly` is required. |
| Persistent data | Browser performs eviction or quota fills up. | Application handles quota errors, syncing, and recovery without corrupting state. |

A good invariant describes an observable outcome. For example: “After User A logs out and User B logs in within the same browser profile, no API or cache displays User A's data.” This invariant requires checking both application-managed storage and server-side authorization.

## 4. Origin, site, and partitioning

`localStorage`, `sessionStorage`, and IndexedDB are generally accessed by origin. An origin consists of scheme, host, and port. Two URLs with the same hostname but different schemes or ports are still different origins.

Cookies use domain/host, path, Secure, SameSite, and separate cookie rules; the concept of site is not the same as origin. Storage partitioning can also isolate third-party data by top-level site.

Example test environment:

```text
https://app.example.test
  └── Main application

https://api.example.test
  └── Cross-origin API that is same-schemeful-site with app

https://shop.example.test
  └── Top-level site A, embedding widget.vendor.test

https://news.other.test
  └── Top-level site B, embedding the same widget.vendor.test

https://widget.vendor.test
  └── Third-party iframe to test partitioning
```

`app.example.test` and `api.example.test` are cross-origin yet usually same-schemeful-site. `shop.example.test` and `news.other.test` are two different sites. Use HTTPS and valid certificates to test `Secure` cookies, `SameSite=None`, and APIs requiring a secure context.

Do not use a result from `localhost` to generalize cookie/partitioning behavior across all production domains. `localhost` receives special handling for secure contexts. Use dedicated test hostnames that never point to production, and record the browser/version along with privacy settings.

## 5. Setting up an isolated test environment

Each test needs controllable storage state. Playwright browser contexts are useful for isolating cookies and storage across tests.

Guidelines:

- Create a new context for independent tests; do not share sessions between unrelated tests.
- Use mock users, tenants, markers, and data.
- Pin hostnames, HTTPS certificates, and browser versions in CI.
- Disable service workers for tests unrelated to service workers; enable them explicitly for Cache Storage/offline tests.
- Avoid running tests in parallel if they share accounts or mutable resources.
- Clean up databases, files, caches, user fixtures, and jobs after tests.
- Never use production profiles or real cookies/tokens.

Example creating contexts:

```ts
import { test, expect } from "@playwright/test";

test("storage state is isolated between browser contexts", async ({ browser }) => {
  const contextA = await browser.newContext();
  const contextB = await browser.newContext();

  const pageA = await contextA.newPage();
  const pageB = await contextB.newPage();

  await pageA.goto("https://app.example.test/storage-lab");
  await pageB.goto("https://app.example.test/storage-lab");

  await pageA.evaluate(() => localStorage.setItem("test-marker", "context-a"));
  const valueInB = await pageB.evaluate(() => localStorage.getItem("test-marker"));

  expect(valueInB).toBeNull();

  await contextA.close();
  await contextB.close();
});
```

Two contexts have separate browser storage even when accessing the same origin. Do not confuse context isolation with two tabs in the same context being isolated; tabs within the same context typically share cookies and `localStorage` for an origin.

## 6. Testing localStorage

`localStorage` is a synchronous key/value store scoped by origin. It suits preferences or low-sensitivity data that must survive reloads, but any JavaScript running in the same origin can read it. If the application has XSS, an attacker can usually read `localStorage`.

### 6.1. Testing origin isolation

Test writing a marker on origin A and confirming origin B cannot read it:

```ts
test("localStorage is isolated by origin", async ({ page }) => {
  await page.goto("https://app.example.test/storage-lab");
  await page.evaluate(() => localStorage.setItem("origin-marker", "app-only"));

  await page.goto("https://attacker.test/storage-lab");
  const value = await page.evaluate(() => localStorage.getItem("origin-marker"));

  expect(value).toBeNull();
});
```

Do not test only two hosts. Supplement with same-host different-port or HTTP/HTTPS tests to verify all three origin components. The environment must configure stable hostnames and ports.

### 6.2. Testing for sensitive data

Applications should not store passwords, session tokens, or long-lived refresh tokens in `localStorage` unless the threat model accepts the corresponding XSS risk. Tests can iterate keys/values in a test profile to detect known sensitive key names or markers, but must never log full storage contents into CI reports.

Example inspecting the key list:

```ts
test("authentication secrets are not stored in localStorage", async ({ page }) => {
  await page.goto("https://app.example.test/account");

  const keys = await page.evaluate(() =>
    Array.from({ length: localStorage.length }, (_, index) =>
      localStorage.key(index)
    ).filter((key): key is string => key !== null)
  );

  expect(keys).not.toContain("access_token");
  expect(keys).not.toContain("refresh_token");
  expect(keys).not.toContain("session_secret");
});
```

This is a regression test based on the application's naming conventions, not absolute proof that no secrets exist. Tokens could be stored under different keys, encoded, or placed in IndexedDB. Review schemas and storage write sites alongside code review.

### 6.3. Testing cross-tab storage events

When one document modifies `localStorage`, other same-origin documents within the appropriate storage scope can receive a `storage` event. The document making the change does not receive that event. A test can open two pages in the same browser context:

```ts
test("localStorage changes notify another same-origin tab", async ({ context }) => {
  const pageA = await context.newPage();
  const pageB = await context.newPage();
  await pageA.goto("https://app.example.test/storage-lab");
  await pageB.goto("https://app.example.test/storage-lab");

  const eventPromise = pageB.evaluate(() => new Promise<string>((resolve) => {
    window.addEventListener("storage", (event) => {
      if (event.key === "theme") resolve(String(event.newValue));
    }, { once: true });
  }));

  await pageA.evaluate(() => localStorage.setItem("theme", "dark"));
  expect(await eventPromise).toBe("dark");
});
```

Storage events are neither an authentication mechanism nor a transactional sync guarantee. Never transmit tokens through events. If using events to synchronize logout, every tab must still verify its session with the server and clear its own state.

## 7. Testing sessionStorage

`sessionStorage` is partitioned by origin and top-level browsing context. It persists across reloads of the same tab, but is usually not shared like `localStorage` across independent tabs. When a tab is opened with an opener, the browser may initialize the new tab with an initial copy of `sessionStorage`; afterward the two copies mutate independently.

Tests should verify:

- Values persist across reloads in the same tab.
- Independent tabs do not see `sessionStorage` values from another tab.
- Tabs opened from an opener exhibit initial-copy behavior matching the target browser.
- Cross-origin navigation does not let the destination page read the previous origin's `sessionStorage`.
- Sensitive data is not retained longer than necessary.

Example testing independent tabs:

```ts
test("sessionStorage is not shared with an independent tab", async ({ context }) => {
  const pageA = await context.newPage();
  await pageA.goto("https://app.example.test/storage-lab");
  await pageA.evaluate(() => sessionStorage.setItem("tab-marker", "tab-a"));

  const pageB = await context.newPage();
  await pageB.goto("https://app.example.test/storage-lab");
  const value = await pageB.evaluate(() => sessionStorage.getItem("tab-marker"));

  expect(value).toBeNull();
});
```

Do not use `sessionStorage` as a secret token store against XSS. Same-origin JavaScript in the tab can still read it. The word “session” also does not equate to a server-side authenticated session.

## 8. Testing cookies

Cookies have their own rules and are commonly sent automatically by the browser with requests. Inspect `Set-Cookie` from the server, metadata in the browser context, and actual requests.

### 8.1. Cookie attributes

For session cookies, a common configuration is:

```http
Set-Cookie: __Host-session=opaque-test-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

The `__Host-` prefix requires the cookie to be set from a secure origin, have `Path=/`, and omit the `Domain` attribute. Browsers reject cookies that violate these prefix rules. `SameSite` must be chosen according to the application flow; SSO or embedded use cases may require a different design.

Playwright example inspecting metadata without printing cookie values:

```ts
test("session cookie has secure attributes", async ({ page, context }) => {
  await page.goto("https://app.example.test/login");
  await page.getByLabel("Username").fill("storage-test-user");
  await page.getByLabel("Password").fill("test-password");
  await page.getByRole("button", { name: "Sign in" }).click();

  const cookies = await context.cookies("https://app.example.test");
  const session = cookies.find((cookie) => cookie.name === "__Host-session");

  expect(session).toBeDefined();
  expect(session?.secure).toBe(true);
  expect(session?.httpOnly).toBe(true);
  expect(session?.path).toBe("/");
  expect(session?.sameSite).toBe("Lax");
});
```

Do not log the `cookies` object because it contains cookie values. If the application uses `SameSite=None`, also check `Secure` and test the exact third-party context. Browser privacy settings may still restrict third-party cookies.

### 8.2. Cookies sent per request context

Test cookies in these scenarios:

- Same-origin requests.
- Cross-origin but same-site requests between subdomains.
- Top-level navigations from another site.
- Cross-site form POSTs.
- Cross-origin fetches with `credentials: "include"`.
- Third-party iframes and `Partitioned` cookies if the product supports CHIPS.

`document.cookie` does not show `HttpOnly` cookies; that does not mean the browser stops sending them. Use a test endpoint that returns only a boolean indicating whether the cookie was present, or inspect requests in the test runner without saving values into reports.

### 8.3. Logout and session revocation

Logout must revoke the session on the server and expire the cookie using the exact domain/path that created it. Deleting the cookie on the client without revoking the session server-side is insufficient. Conversely, revoking the server session while the UI retains cached data can still expose stale information on screen.

Tests should verify:

- Session cookies are deleted/expired after logout.
- Subsequent requests using the old cookie are rejected by the server.
- Other tabs receive a logout signal and clear local state.
- User B does not see User A's data in the same browser profile.
- Back/Forward restoration does not display stale data without revalidating.

## 9. Testing IndexedDB

IndexedDB is an origin-scoped asynchronous database suitable for structured data, indexes, and larger data volumes than Web Storage. Transactions provide consistency, though code must handle errors, version upgrades, and aborted transactions.

### 9.1. Testing persistence and origin isolation

A basic test can create a database, write a marker, reload, and read it back:

```ts
test("IndexedDB data persists across reload for the same origin", async ({ page }) => {
  await page.goto("https://app.example.test/storage-lab");

  await page.evaluate(async () => {
    const openRequest = indexedDB.open("storage-test", 1);
    const db = await new Promise<IDBDatabase>((resolve, reject) => {
      openRequest.onupgradeneeded = () => {
        openRequest.result.createObjectStore("settings");
      };
      openRequest.onsuccess = () => resolve(openRequest.result);
      openRequest.onerror = () => reject(openRequest.error);
    });

    await new Promise<void>((resolve, reject) => {
      const transaction = db.transaction("settings", "readwrite");
      transaction.objectStore("settings").put("dark", "theme");
      transaction.oncomplete = () => resolve();
      transaction.onabort = () => reject(transaction.error);
      transaction.onerror = () => reject(transaction.error);
    });
    db.close();
  });

  await page.reload();
  const value = await page.evaluate(async () => {
    const request = indexedDB.open("storage-test", 1);
    const db = await new Promise<IDBDatabase>((resolve, reject) => {
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });

    const result = await new Promise<unknown>((resolve, reject) => {
      const transaction = db.transaction("settings", "readonly");
      const getRequest = transaction.objectStore("settings").get("theme");
      getRequest.onsuccess = () => resolve(getRequest.result);
      getRequest.onerror = () => reject(getRequest.error);
    });
    db.close();
    return result;
  });

  expect(value).toBe("dark");
});
```

This example illustrates opening the database and running transactions; production code must close databases when unused, handle `versionchange`, `blocked`, `abort`, and quota errors. Do not share a fixed database name across parallel tests that write data simultaneously.

### 9.2. Version upgrades and multiple tabs

When incrementing the database version, the browser dispatches `versionchange` to older connections. If an older tab does not close its connection, the upgrade in the new tab can become `blocked`. Tests should open two same-origin pages:

1. Page A opens database version 1 and keeps the connection open.
2. Page B requests opening version 2.
3. Confirm Page A receives `versionchange`.
4. Close the connection in Page A.
5. Confirm the upgrade completes in Page B.

Applications should handle `db.onversionchange` to close old connections and notify the user to reload/update if needed. Do not automatically delete the database simply because an upgrade is blocked; unsynced data could be lost.

### 9.3. Transactions and integrity

Test the following cases:

- Multiple operations within one transaction commit or abort together as expected.
- Quota errors or exceptions do not leave transactions in a half-written state.
- Schema upgrades do not lose data that should be preserved.
- Unique indexes reject duplicate entries.
- Per-account data is properly partitioned/namespaced.
- Logout deletes or invalidates private records per policy.

Do not assume IndexedDB is a safe place to store tokens simply because the API is asynchronous or less visible than `localStorage`. Same-origin JavaScript can query the database.

## 10. Testing Cache Storage and Service Workers

Cache Storage allows a service worker or page to store `Request`/`Response` pairs by cache name. This is application-managed caching; it differs from the browser HTTP cache. A response with `Cache-Control: no-store` can still be explicitly stored into Cache Storage by code calling `cache.put()`.

### 10.1. Verifying private responses are not cached

A test can open the application and enumerate cache names and request keys:

```ts
test("private API responses are not stored in Cache Storage", async ({ page }) => {
  await page.goto("https://app.example.test/account");

  const privateEntries = await page.evaluate(async () => {
    const names = await caches.keys();
    const matches: string[] = [];

    for (const name of names) {
      const cache = await caches.open(name);
      const requests = await cache.keys();
      for (const request of requests) {
        if (new URL(request.url).pathname.startsWith("/api/private/")) {
          matches.push(request.url);
        }
      }
    }
    return matches;
  });

  expect(privateEntries).toEqual([]);
});
```

If the application has an approved offline design for personal data, replace the assertion with specific checks for account partitioning, encryption, retention, and logout cleanup. Do not assume all private APIs are allowed to be cached merely because a service worker exists.

### 10.2. Cache versions and cleanup

On deployment, service workers typically create a new cache version and delete old caches during `activate`. Tests must verify:

- The new cache version is created after activation.
- Old caches are deleted according to the allowlist/version policy.
- Caches belonging to other origins or other apps are not deleted.
- Private responses are not added to static caches.
- Waiting workers activate according to the expected lifecycle.
- Offline fallbacks do not mistakenly serve responses from another user or tenant.

### 10.3. Logout

Logout must clean up application-managed caches containing per-user data. Account-specific cache names can be deleted while avoiding unnecessary deletion of shared static caches. If multiple tabs share a service worker, broadcast a logout signal instructing each tab to clear its state; the server must still revoke the session.

## 11. Storage partitioning and third-party contexts

Browsers may partition or restrict storage in third-party contexts to reduce tracking. The same `widget.vendor.test` may receive separate storage when embedded under `shop.example.test` versus `news.other.test`. Exact behavior depends on browser, version, API, and privacy settings.

### 11.1. Test design

1. Create a new browser context.
2. Open top-level site A and embed `widget.vendor.test`.
3. Inside the iframe, write a benign marker to the storage API under test.
4. Navigate the top-level page to site B and embed the same widget origin.
5. Check whether the marker is present.
6. Record whether the browser partitions, blocks, or allows shared state.

Do not use two separate browser contexts for the two top-level sites if the goal is to test partitioning by top-level site within the same profile; separate contexts isolate storage on their own and can invalidate the test.

### 11.2. Cookie partitioning and CHIPS

Cookies with the `Partitioned` attribute (CHIPS) allow third-party cookies to be partitioned by top-level site in supporting browsers. Tests should verify cookies are sent within their corresponding partition and are not shared across top-level sites outside the design.

Do not treat CHIPS as a universal solution for all third-party state. Check browser support, `Secure`, cookie configuration, and business requirements. If a browser lacks support, mark the test `unsupported` rather than treating it as passing.

### 11.3. Storage Access API

Certain embedded use cases require access to first-party state. The Storage Access API lets an iframe request access subject to browser rules, user activation, and privacy policies. Tests should cover both granted and denied cases, prompts, and user gesture requirements. Do not auto-grant permissions just to make tests pass; the application must have a fallback when the user declines.

## 12. Quota, eviction, and persistent storage

Browsers limit storage capacity by origin, bucket, profile, or internal policy. There is no single fixed quota figure applicable to every browser, device, and privacy mode.

### 12.1. Observing quota

`navigator.storage.estimate()` returns estimated `usage` and `quota` when the API is supported:

```js
const estimate = await navigator.storage.estimate();
console.log({
  usage: estimate.usage,
  quota: estimate.quota
});
```

Values may be rounded, vary over time, and do not guarantee that the remaining capacity will actually be granted on the next write. Never use estimate results for authorization or capacity guarantees. Avoid sending detailed storage metrics in telemetry unless needed, as they can contribute to fingerprinting.

### 12.2. Handling QuotaExceededError

Tests should not attempt to write data until the disk fills or exhaust the real browser profile quota. Instead:

- Use a storage adapter that can simulate quota errors in unit/integration tests.
- Set a small application-level quota in fixtures and verify code stops before the limit.
- Use small fixture data, cap total bytes, and clean up after tests.
- Confirm aborted transactions do not leave inconsistent state.
- Confirm the UI reports the error and allows retry/export/cleanup per policy.

Error handling example:

```js
async function saveDraft(store, draft) {
  try {
    await store.put(draft);
    return { ok: true };
  } catch (error) {
    if (error?.name === "QuotaExceededError") {
      return { ok: false, reason: "storage-full" };
    }
    throw error;
  }
}
```

Tests must verify the application does not claim “saved” when writes fail. For critical drafts, retain contents in memory until writes succeed or clearly inform the user.

### 12.3. Eviction and persist()

Browsers can evict best-effort data when storage runs low or per storage management policies. `navigator.storage.persist()` can request persistent storage; the browser decides per policy and may return `false`. `persisted()` reports the current status if supported.

Do not assume persistent storage is always granted or prevents all user-initiated clearing. Tests must cover both granted and denied branches, and the application must still function when storage is evictable. Critical data should sync to the server or have appropriate export/recovery mechanisms.

## 13. Clearing storage and logout

Logout is a crucial boundary between two identities sharing the same browser profile. Clearing `localStorage` does not automatically clear `sessionStorage`, IndexedDB, Cache Storage, cookies, or state in JavaScript memory.

A logout flow may need to:

1. Revoke the session on the server.
2. Expire session cookies with the exact domain/path/attributes.
3. Clear tokens and auth state from memory.
4. Clear application-managed `localStorage`/`sessionStorage` keys.
5. Delete private records in IndexedDB or mark data inaccessible.
6. Clear Cache Storage entries containing per-user data.
7. Signal other tabs to clear state and navigate to login.
8. Verify APIs reject the old session and User A's data does not appear for User B.

Do not blindly wipe all origin storage if the application holds unsynced offline data that needs to be preserved. Classify data by account, retention, and recoverability before cleanup.

### 13.1. Storage events and BroadcastChannel

The `storage` event notifies other same-origin documents of `localStorage` changes per browser rules. `BroadcastChannel` enables message exchange across same-origin contexts. Both are UI synchronization mechanisms, not authentication sources.

Example sending a tokenless logout signal:

```js
const authChannel = new BroadcastChannel("app-auth");

function notifyLogout() {
  authChannel.postMessage({ type: "logout" });
}

authChannel.addEventListener("message", ({ data }) => {
  if (data?.type !== "logout") return;
  clearInMemoryUserState();
  clearPrivateAppStorage();
  window.location.replace("/login");
});
```

Each tab must still call the server or navigate to a session verification endpoint. Do not transmit access tokens, cookies, or profile data over `BroadcastChannel`.

## 14. Clear-Site-Data and origin-wide clearing

The `Clear-Site-Data` response header can instruct the browser to clear specific types of origin-related data, such as cache, cookies, or storage, per supported directives. Exact behavior and support must be verified on target browsers; do not use this header instead of server-side logout/revocation.

Illustrative configuration example:

```http
Clear-Site-Data: "cache", "cookies", "storage"
```

This header has a broad impact on origin data. Use it only when the product understands which data will be erased, which subdomains/cookie scopes are affected, and the potential loss of offline data. Test in a dedicated profile; do not emit this header in production to experiment. Inspect actual responses, browser support, and all storage areas after browser processing.

`Clear-Site-Data` does not replace deleting sessions in the database, revoking refresh tokens, or invalidating CDN/server caches. Nor does it clear data on other origins.

## 15. Testing storage with Playwright

Playwright can control pages, browser contexts, and cookies. Use `page.evaluate()` to execute code in the proper browser origin when inspecting Web Storage, IndexedDB, or the Cache API. Do not use direct API requests alone to infer browser storage policies.

### 15.1. Seeding localStorage before the app starts

```ts
test("application handles a stored preference", async ({ page }) => {
  await page.addInitScript(({ origin, key, value }) => {
    if (location.origin === origin) {
      localStorage.setItem(key, value);
    }
  }, {
    origin: "https://app.example.test",
    key: "theme",
    value: "dark"
  });

  await page.goto("https://app.example.test/settings");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
});
```

`addInitScript` runs before page scripts on matching navigations. Scope it by origin so data is not seeded into iframes or other hosts. Never seed real session tokens; use fixture state without production privileges.

### 15.2. Inspecting cookies without exposing values

```ts
const cookies = await context.cookies("https://app.example.test");
const summary = cookies.map(({ name, secure, httpOnly, sameSite, path }) => ({
  name,
  secure,
  httpOnly,
  sameSite,
  path
}));
expect(summary.some((cookie) => cookie.name === "__Host-session" && cookie.httpOnly && cookie.secure)).toBe(true);
```

Include only necessary metadata in assertions. Never call `console.log(cookies)` or attach cookie values to reports.

### 15.3. IndexedDB and Cache Storage

Run tests inside a page on the application origin to invoke `indexedDB.open()` and `caches.keys()`. For Cache Storage, check request keys to detect private routes. For IndexedDB, inspect schemas and marker records; avoid dumping entire records containing personal data.

### 15.4. Testing logout and account switching

An end-to-end scenario:

1. Log in as User A in a context.
2. Create fixture marker data in `localStorage`, IndexedDB, and Cache Storage.
3. Open a second tab in the same context and verify User A's state is shared where designed.
4. Log out User A.
5. Verify the session is revoked and private storage is cleaned up per policy.
6. Log in as User B in the same context.
7. Revisit routes and confirm only User B's data appears.
8. Check Back/Forward and offline mode to confirm User A's data is not displayed.

Tests should assert server/database state or call a test endpoint to verify authorization. Keys disappearing from `localStorage` do not prove User A's data was removed from IndexedDB, Cache Storage, or the server.

## 16. Storage test matrix

| Category | Scenario | Expected result |
| --- | --- | --- |
| localStorage | Same origin, reload, another tab | Data persists per design; same-origin tabs receive events when another tab writes. |
| localStorage | Different scheme/host/port | Other origins cannot read the data. |
| localStorage | XSS threat review | No sensitive tokens/secrets directly readable. |
| sessionStorage | Reload in same tab | Data persists within the tab's session. |
| sessionStorage | Independent tab | State is not shared beyond opener-copy behavior tested separately. |
| Cookie | Secure/HttpOnly/SameSite | Browser sends cookies only in valid request contexts; JS cannot read HttpOnly cookies. |
| Cookie | Logout/revoke | Cookie expires and server rejects the old session. |
| IndexedDB | Reload and transactions | Valid records persist; transactions commit/abort consistently. |
| IndexedDB | Multi-tab version upgrade | Old connection handles `versionchange`; upgrade does not hang indefinitely. |
| Cache Storage | Static assets | Only public/allowlisted resources are cached. |
| Cache Storage | Private APIs | Not stored with `cache.put()` or returned to another user outside policy. |
| Partitioning | Same widget on two top-level sites | Block/partition/share outcome matches browser support and privacy policy. |
| Quota | Write exceeding app quota | App handles error cleanly and does not report false save success. |
| Persistence | `persist()` granted/denied | App functions properly in both branches. |
| Eviction | Best-effort data evicted | App recovers/syncs or prompts safe reload. |
| Logout | A → logout → B | None of A's private data remains in tabs, caches, or managed storage. |
| Clear-Site-Data | Tested on dedicated profile | Browser clears requested data types per support. |

## 17. Cross-browser and privacy testing

Storage behavior can differ across engines, versions, private modes, tracking protection, and user settings. Run the core suite on browsers supported by the product and record feature-specific results.

| Category | Chromium | Firefox | WebKit/Safari | How to report |
| --- | --- | --- | --- | --- |
| Web Storage/IndexedDB | Required | Required | Required | Check isolation, persistence, and transactions. |
| Cookie flags | Required | Required | Required | Record request context and privacy settings. |
| Third-party storage | Per version/policy | Per version/policy | Per version/policy | Distinguish blocked, partitioned, and granted access. |
| CHIPS/Partitioned cookies | Feature-specific | Feature-specific | Feature-specific | Mark `unsupported` if browser lacks support. |
| Storage Access API | Feature-specific | Feature-specific | Feature-specific | Test both user grant and deny. |
| Persistent storage | Per browser policy | Per browser policy | Per browser policy | Do not assume `persist()` always returns true. |
| Cache Storage/service worker | Required if app uses | Required if app uses | Required if app uses | Test lifecycle and cleanup. |

Do not lump `unsupported` or `skipped` into `passed`. If a browser does not support an API, record the version, reason, and application fallback. Private browsing may change quota, persistence, and data lifetime; test it separately if the product claims support for that mode.

## 18. Avoiding destructive tests and false positives

Storage tests can cause side effects if they write huge volumes of data, accidentally wipe a profile, or run in parallel on the same account. Use small application quotas and mock adapters rather than filling real browser storage.

Principles:

- Do not write in infinite loops to discover real quotas.
- Do not clear site data from real user profiles.
- Do not use production accounts to test logout or eviction.
- Do not assume `navigator.storage.estimate()` returns exact quotas.
- Do not conclude storage events have synchronized server state.
- Do not treat `Cache-Control` as preventing Cache Storage from manually storing responses.
- Do not treat `HttpOnly` as protecting data from all scripts; it only prevents JavaScript from reading cookies.
- Do not assume storage partitioning is identical across all browsers/versions.
- Do not log records, cookies, tokens, or draft contents into test output.
- Do not use retries to mask race conditions in IndexedDB upgrades or logout.

If a test fails, distinguish application bugs, fixture bugs, quota/environment issues, browser support, and privacy settings. Save browser/version along with minimal reproduction steps.

## 19. Reporting results

Each finding should include:

- Storage API and relevant origins/top-level sites.
- Browser engine/version, OS, and privacy mode.
- Build/commit, environment, and test fixture.
- Mock account/tenant and pre-test state.
- Reproduction steps, expected result, and actual result.
- Sanitized key/record markers without secret values.
- Request/server authorization results if applicable.
- Distinction among `blocked`, `partitioned`, `evicted`, `quota exceeded`, and `unsupported`.
- Impact, remediation guidance, and regression test.

Do not attach database dumps, cookie jars, `storageState` JSONs, real IndexedDB records, or traces containing credentials. Playwright `storageState` can contain cookies and `localStorage`; treat this file as secret, restrict access, and delete it after testing. Never commit real account storage state to repositories.

## 20. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Clearing only `localStorage` on logout | Cookies, IndexedDB, Cache Storage, or in-memory state remain. | Maintain a storage inventory and clean up per account; revoke session server-side. |
| Storing tokens in `localStorage` | Same-origin XSS can read and exfiltrate tokens. | Avoid storing long-lived credentials in Web Storage; evaluate HttpOnly cookies and threat model. |
| Thinking `sessionStorage` is an auth session | Data belongs only to the tab context and does not prove the server session is valid. | Verify sessions with the server; use storage for appropriate UI state. |
| Trusting `HttpOnly` to protect all data | Scripts can still make requests with cookies and read responses if same-origin. | Combine XSS defense, CSRF defense, authorization, and cookie policies. |
| Thinking `no-store` stops Cache Storage | Service worker can still write responses manually via the Cache API. | Inspect fetch handlers and cache allowlists. |
| Using two separate contexts to test partitioning | Tests prove context isolation rather than partitioning by top-level site. | Use the same context, change top-level sites, and embed the same third-party origin. |
| Assuming fixed quotas | Tests are flaky across devices/browsers. | Check application quotas and simulate `QuotaExceededError`. |
| Treating `persist()` as a zero-loss guarantee | Browsers may deny it or users may clear storage. | Implement sync/recovery and handle the denied branch. |
| Deleting the database when an upgrade is blocked | May lose unsynced data. | Handle `versionchange`, close connections, and prompt reload. |
| Logging entire `storageState` | Leaks cookies, tokens, and personal data in artifacts. | Use mock fixtures, assert only necessary metadata, and protect artifacts. |

## 21. Practice exercise

Build a staging app with login, preferences, offline drafts, and a service worker. Use two test accounts A/B, two test top-level sites, and marker data.

1. Create isolated Playwright browser contexts and prove `localStorage` is isolated across contexts.
2. Verify `localStorage` by origin and `sessionStorage` by tab.
3. Open two same-origin tabs, test `storage` events and tokenless logout synchronization.
4. Check session cookies for `Secure`, `HttpOnly`, `SameSite`, and appropriate prefixes; verify the server revokes sessions after logout.
5. Write/read a marker in IndexedDB; test transaction abort and version upgrade while another tab holds a connection.
6. Verify Cache Storage contains only public assets and does not store private API responses.
7. Embed the same widget origin under two top-level sites within the same context; record whether storage is blocked, partitioned, or shared by the browser.
8. Simulate quota errors using an adapter or small application threshold; confirm UI does not falsely report save success when writes fail.
9. Test both granted and denied branches of `navigator.storage.persist()` if supported by the browser.
10. Log in as A, create data in each storage area, log out, log in as B, and confirm none of A's private data remains visible.
11. Test Back/Forward and offline mode to ensure caches do not serve stale data.
12. Run the suite on Chromium, Firefox, and WebKit; explicitly mark `passed`, `failed`, `skipped`, and `unsupported`.
13. Export a sanitized report containing no cookies, tokens, database dumps, or real `storageState`.

Complete the exercise when you have demonstrated that each storage API has its intended scope and lifecycle, sensitive data cannot leak via JavaScript or cache, quota/errors are handled safely, and logout/account switching never leaks data between two users.
