# Storage cleanup

## Lesson objectives

After this lesson, you can:

- Identify which data needs to be cleaned up upon logout, account switching, tenant switching, storage expiration, or user data deletion requests.
- Select the right APIs to clear cookies, `localStorage`, `sessionStorage`, IndexedDB, and the Cache API within the scope owned by the application.
- Handle cases where data is still held by other tabs, open IndexedDB connections, or service workers.
- Verify data cleanup using DevTools and application behavior after signing back in.
- Recognize the limits of browser-side data deletion and coordinate with the server to terminate sessions and revoke access.

## 1. Why a cleanup policy is needed

Data in the browser can persist beyond a single page load. `localStorage`, IndexedDB, and the Cache API typically survive closing and reopening tabs or restarting the browser. Cookies can be automatically sent in requests matching domain, path, `SameSite` attributes, and browser partitioning rules. An application can therefore continue holding a previous user's information after they log out or switch to another account.

This creates several practical risks:

- The next user on the same device sees the previous account's name, profile, drafts, or business data.
- An older tab continues displaying data loaded before the login session ended.
- A service worker returns stale cached copies or private data while the application is offline.
- Tokens or session identifiers remain in storage regardless of whether the server has revoked the session.
- Data past its retention period continues consuming quota and being processed.

Storage cleanup is part of the data lifecycle. The application must define which data is allowed to exist, who owns it, which conditions end its useful life, and which component is responsible for deleting it. A single `clear()` call cannot replace that policy because APIs differ in scope, lifecycle, and access permissions.

Clearing storage also does not replace server-side authorization checks. If the server still accepts an old session, a user can issue valid requests again even after the UI deleted local data. Conversely, revoking a session on the server does not automatically delete profile copies or drafts saved in IndexedDB.

## 2. Identify the scope of each storage area

Before writing cleanup logic, list the areas the application actually uses. The table below describes common scopes; browsers may apply additional storage partitioning for certain embedded contexts.

| Storage area | Scope and lifecycle | Appropriate cleanup method |
| --- | --- | --- |
| Cookie | Sent by domain, path, `Secure`, `SameSite`, and related attributes. Cookies can be host-only, have `Domain`, or be partitioned. | Server sends an expired `Set-Cookie` with matching name, domain, and path. JavaScript can manipulate only non-`HttpOnly` cookies. |
| `localStorage` | Per origin; same-origin tabs can share data. Typically persists across closing tabs and restarting the browser. | Delete application-owned keys via `removeItem()`. |
| `sessionStorage` | Per origin and top-level browsing context, typically corresponding to each tab. Persists across navigations within the tab and ends when the tab or window closes. | Delete current-session keys via `removeItem()`. Do not treat closing a tab as a complete logout flow. |
| IndexedDB | Per context storage key; typically shared among same-origin pages in the same partition. Data persists long-term. | Delete per-account records inside a transaction, or delete an application-dedicated database via `indexedDB.deleteDatabase()`. |
| Cache API | Stores `Request`/`Response` pairs in the context's Cache Storage. Cache names are set by the app; service workers often manage caches. | Delete specifically application-owned caches via `caches.delete()`. |
| HTTP cache | Managed by the browser per HTTP caching headers and browser policies. | Set appropriate `Cache-Control`; consider `Clear-Site-Data` when a broad reset is required. |
| JavaScript memory | Framework state, variables, workers, and objects still referenced in the page. | Reset state, cancel tasks, message workers, and release app-managed references. No API guarantees immediate overwriting of every byte in RAM. |

Cookies have an important distinction: the cookie name alone is insufficient to identify the cookie to delete. Two cookies with the same name but different domains or paths can be distinct cookies. `HttpOnly` cookies do not appear in `document.cookie`, so JavaScript cannot delete them. Authentication session cookies should be terminated by the server with a matching `Set-Cookie` response.

For cookies with the `Partitioned` attribute, data is also bound to the top-level site's partition key. When testing cleanup, test inside the exact embedded context and partition where the cookie was created.

Origin is also the security boundary for most Web Storage and IndexedDB. A page cannot use JavaScript to delete another origin's storage. For embedded third-party content, the browser may partition storage by top-level site. Therefore, acting on the parent page's storage does not mean data belonging to a third-party iframe's partition has been deleted.

## 3. Build an event-driven cleanup policy

Not every event needs to delete every kind of data. Classify data into shared public data, account-private data, temporary data, and authentication data. Then define actions for each event.

| Event | Recommended actions | Points to verify |
| --- | --- | --- |
| Logout | Revoke session on the server; expire auth cookies; delete account-private state, keys, records, and caches; notify other tabs. | Private APIs must reject the old session; old pages must not continue showing sensitive data. |
| Account switch | Complete logout of the old account before initializing the new account's state; delete or isolate old data. | Account A's caches must never appear in Account B's UI. |
| Tenant or organization switch | Clear state bound to the old tenant or use isolated namespaces with authorization checks. | Never share a single cache key across tenants if responses hold private data. |
| Data expiration | Delete records past retention policy; run in batches if datasets are large. | Check `expiresAt` both on read and during cleanup jobs. |
| User requests account or data deletion | Send deletion request to the server and connected processing systems; clean up app-owned local copies. | Clearing local storage does not prove data was deleted from servers, backups, or third-party providers. |
| Application reset | Clear strictly the data areas owned by the app and reinitialize defaults. | Do not delete data of other same-origin apps or shared data outside the requested scope. |

Name keys, databases, and caches with clear namespaces, such as `portal:user-profile`, `portal-user-data-v3`, and `portal-user-api-v2`. When multiple accounts or tenants exist, records should carry an owner identifier. For long-lived data, store expiration timestamps or schema versions so the app can proactively purge stale data.

Avoid calling `localStorage.clear()` or wiping all of Cache Storage in an origin hosting multiple modules. Those operations can wipe shared configurations, language preferences, other modules' data, or static asset caches needed for the app to run. Prefer deleting specifically the keys, records, databases, or caches owned by the module.

## 4. Deleting Web Storage by key

For `localStorage` and `sessionStorage`, maintain lists of keys owned by each module. Example:

```js
const ACCOUNT_LOCAL_KEYS = [
  "portal:user-profile",
  "portal:user-preferences",
  "portal:last-private-view"
];

const ACCOUNT_SESSION_KEYS = [
  "portal:temporary-form",
  "portal:pending-navigation"
];

function clearAccountWebStorage() {
  const failures = [];

  try {
    for (const key of ACCOUNT_LOCAL_KEYS) {
      localStorage.removeItem(key);
    }
  } catch (error) {
    failures.push({ area: "localStorage", error });
  }

  try {
    for (const key of ACCOUNT_SESSION_KEYS) {
      sessionStorage.removeItem(key);
    }
  } catch (error) {
    failures.push({ area: "sessionStorage", error });
  }

  return failures;
}
```

This example catches errors per area so the application can record that cleanup was incomplete. Storage access can fail in restricted contexts or when browsers apply privacy policies. Never ignore errors and report to the user that all data was deleted.

`sessionStorage` typically represents only the current tab. If a user logs out in one tab, other tabs can still hold loaded state and data. Coordinate across tabs as in Section 7, and require the server to re-authenticate every request needing access.

## 5. Deleting IndexedDB and handling open connections

IndexedDB typically holds structured data such as profiles, drafts, sync queues, or offline datasets. There are two main cleanup approaches:

- If a database is shared across accounts or modules, delete records belonging to the current account inside a transaction filtering by owner ID.
- If a database holds only data private to one application or business domain, the entire database can be deleted via `indexedDB.deleteDatabase(name)`.

Example deleting an application-dedicated database:

```js
function deleteDatabase(name) {
  return new Promise((resolve, reject) => {
    const request = indexedDB.deleteDatabase(name);

    request.onsuccess = () => resolve();
    request.onerror = () => {
      reject(request.error || new Error(`Cannot delete database: ${name}`));
    };
    request.onblocked = () => {
      // Display status: another tab is still holding a database connection.
      console.warn(`Database deletion is blocked: ${name}`);
    };
  });
}

async function clearAccountDatabase() {
  await deleteDatabase("portal-user-data-v3");
}
```

Deletion can fire a `blocked` event if another tab or worker still holds a database connection open. In that case, the request has not finished. Applications should close connections upon receiving `versionchange`:

```js
const request = indexedDB.open("portal-user-data-v3");

request.onsuccess = () => {
  const db = request.result;
  db.onversionchange = () => {
    db.close();
  };
};
```

When database deletion is blocked, the UI can ask remaining tabs to close connections or automatically transition them to a signed-out state. Never assume `deleteDatabase()` finished simply because it was called; await `onsuccess` and handle `onerror`/`onblocked`.

If a database contains both public and private data, deleting the entire database on logout can wipe shared data. Instead, delete account-bound object stores or records inside a transaction. Deletion should be designed alongside the schema rather than relying on a full wipe merely for convenience.

## 6. Cleaning up Cache API and service-worker-managed data

The Cache API stores responses by cache name. Applications should name caches by purpose and version, such as `portal-static-v4` for static assets and `portal-user-api-v2` for private data. On logout, delete only caches containing account data:

```js
async function clearAccountCaches() {
  if (!("caches" in window)) return [];

  const failures = [];
  let names;
  try {
    names = await caches.keys();
  } catch (error) {
    return [{ area: "CacheStorage", error }];
  }
  const accountCaches = names.filter((name) =>
    name.startsWith("portal-user-")
  );

  await Promise.all(accountCaches.map(async (name) => {
    try {
      await caches.delete(name);
    } catch (error) {
      failures.push({ cache: name, error });
    }
  }));

  return failures;
}
```

A service worker can continue running after pages have navigated away or closed. If the service worker still contains logic that writes private responses back into cache, data can reappear immediately after cleanup. Therefore:

- Do not cache responses containing sensitive info or session-dependent responses without an explicitly designed offline requirement.
- Use an allowlist for cacheable URLs; avoid caching every request merely because it succeeded.
- On logout, message the service worker to stop syncing for the old account and delete private caches it manages.
- When switching accounts, ensure cache keys and cached data are separated by account or tenant.
- Unregister a service worker only when you genuinely want to remove the app's worker mechanism. Unregistering a worker does not automatically replace deleting caches the app created.

`Cache-Control: no-store` on sensitive responses helps control the HTTP cache, yet does not stop service worker code from explicitly calling `cache.put()` to store responses. Cache API policies must be enforced inside service worker code.

## 7. Coordinating logout across server and multiple tabs

A reliable logout flow must terminate the session on the server before or alongside local cleanup. The server must revoke the session or refresh token per the authentication design, then send expired cookies. Example for a host-only cookie with the `__Host-` prefix:

```http
Set-Cookie: __Host-session=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
```

The response must use the exact name, domain, and path of the cookie to delete. For `__Host-` cookies, `Secure` and `Path=/` are prefix requirements and `Domain` must be omitted. If the application uses cookies with other attributes, the server must send an expired cookie matching the original cookie's scope. JavaScript cannot read or delete `HttpOnly` cookies.

A client-side logout flow can call a CSRF-protected endpoint, then clean up app-owned areas:

```js
async function logout() {
  const response = await fetch("/api/logout", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "X-CSRF-Token": getCsrfToken()
    }
  });

  if (!response.ok) {
    throw new Error("The server did not confirm logout.");
  }

  notifyOtherTabsOfLogout();
  const storageFailures = clearAccountWebStorage();
  const cacheFailures = await clearAccountCaches();
  const databaseFailures = [];
  try {
    await clearAccountDatabase();
  } catch (error) {
    databaseFailures.push(error);
  }

  resetInMemoryAccountState();

  if (storageFailures.length || cacheFailures.length || databaseFailures.length) {
    reportCleanupFailure({ storageFailures, cacheFailures, databaseFailures });
  }

  window.location.replace("/login");
}
```

This is an integration skeleton; `getCsrfToken()`, `notifyOtherTabsOfLogout()`, `resetInMemoryAccountState()`, and `reportCleanupFailure()` must be implemented for the application. If IndexedDB cleanup fails or is blocked, the system must surface/track that status. Private routes and APIs must still validate the session on the server even when client-side cleanup is incomplete.

`BroadcastChannel` can be used to notify same-origin tabs on logout:

```js
const authChannel = new BroadcastChannel("portal-auth");

authChannel.addEventListener("message", ({ data }) => {
  if (data?.type !== "logout") return;

  closeAccountDatabaseConnections();
  resetInMemoryAccountState();
  window.location.replace("/login");
});

function notifyOtherTabsOfLogout() {
  authChannel.postMessage({ type: "logout" });
}
```

Tabs receiving the message must close IndexedDB connections, cancel requests or sync tasks tied to the old account, clear displayed state, and navigate to the login page. For browsers without `BroadcastChannel`, the `storage` event can serve as a fallback. Regardless of mechanism, this is only UI synchronization across tabs; the server remains the authority deciding whether requests are permitted.

For pages containing sensitive data, configure appropriate cache headers—typically `Cache-Control: no-store`—and re-verify authentication state upon navigation or restoration from back-forward cache. Deleting local state does not guarantee rendered content disappears from every snapshot, log, or browser memory buffer.

## 8. When to use Clear-Site-Data

Over HTTPS, `Clear-Site-Data` is an HTTP response header allowing the server to instruct the browser to clear specific groups of data bound to the site/origin. Example:

```http
Clear-Site-Data: "cache", "cookies", "storage"
```

This is a broad-scope reset measure, useful in certain logout flows or when purging stale data after an incident. Exact effects depend on directives and browser support. The `cookies` directive can affect cookies beyond a single module's cookies; the `storage` directive can wipe multiple client-side data types; the `cache` directive affects browser-managed caches. This header is not a tool for selecting individual keys or records.

Use it only when the site scope can tolerate a broad reset. If multiple unrelated apps share a domain or origin, this operation can sign users out of other apps or wipe data that needed to be kept. Test on target browsers and never treat the header as proof that server-side data was deleted.

## 9. Cleaning up expired data and retention limits

Do not wait until logout to clean up all data. For offline data or drafts, define retention lifetimes when creating records. For example, records can include `createdAt`, `updatedAt`, and `expiresAt`; the application checks `expiresAt` before displaying or syncing, then runs batched cleanup jobs.

When storage approaches limits, `navigator.storage.estimate()` can provide estimated usage and quota. `navigator.storage.persist()` can ask the browser to reduce automatic eviction in certain cases. Neither API is a cleanup API: persistence does not exempt the app from retention policies, and browser-initiated eviction does not replace application-driven deletion on demand.

Browser eviction under storage pressure is also not a guaranteed secure-deletion mechanism. Applications cannot rely on eviction to end sessions, revoke privileges, or fulfill data deletion requests. If data is stored in OPFS or another dedicated storage area, include that area in the cleanup inventory and use the corresponding APIs to delete app-owned entries.

## 10. Verifying with DevTools

Verify both stored data and actual application behavior. A test procedure can proceed as follows:

1. Log in as Account A and create a recognizable draft or test data.
2. Open the same application in two tabs. Inspect data in Application/Storage: Cookies, Local Storage, Session Storage, IndexedDB, and Cache Storage.
3. Log out in the first tab. Inspect the `/api/logout` response, expired cookies, and confirm subsequent requests to private APIs are rejected when presenting the old session.
4. Confirm the second tab received the logout notification, closed needed connections, and no longer displays A's data.
5. Reopen the app and log in as Account B. Confirm A's profile, drafts, API caches, and offline data do not appear.
6. Repeat while one tab still holds an open IndexedDB connection to confirm the UI handles `blocked` and reports completion only after the delete request succeeds.
7. Check service workers and Cache Storage after reloading or going offline to ensure the worker does not rewrite already-cleaned private data.

In DevTools, the Application panel typically allows inspecting and manually clearing site storage. This is a helpful diagnostic tool, yet manual clearing does not prove the application's logout workflow works properly. Test with real user flows while observing both Network and Storage.

## 11. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `localStorage.clear()` on logout | Deletes keys owned by other modules or apps on the same origin. | Maintain key lists and delete by namespace. |
| Assigning `document.cookie` to delete all cookies | Cannot delete `HttpOnly` cookies; cookies with other domains/paths persist. | Server sends expired `Set-Cookie` matching the original cookie's scope. |
| Treating `sessionStorage` as scoped to a single login session | Other tabs may still hold old state and data. | Synchronize multi-tab logout and re-authenticate on the server. |
| Calling `deleteDatabase()` and navigating immediately | Database may be blocked or encounter errors. | Await `onsuccess`, handle `onblocked`, and close connections in other tabs/workers. |
| Clearing Cache API without updating service worker | Worker may keep serving or rewriting private responses. | Design cache allowlists, logout messages, and offline testing. |
| Deleting client data only | Server session may remain valid or backend data still exists. | Revoke sessions on the server and run backend data deletion flows as needed. |
| Treating eviction or `persist()` as cleanup | Data may linger or be deleted at browser discretion. | Enforce retention and proactively delete according to the data lifecycle. |

Finally, browser-side cleanup is an application data management operation, not a forensic secure-erase guarantee. Applications do not control every copy in RAM, screenshots, user-downloaded files, extensions, network logs, synchronization systems, or server-side backups. The most effective way to reduce risk is to avoid storing unnecessary sensitive data, limit retention times, enforce permissions on the server, and delete the copies the application genuinely manages when the data lifecycle ends.
