# Deleting storage data: controlling scope, quota, and recoverability

Web applications store data in many places inside the browser: `localStorage`, `sessionStorage`, IndexedDB, Cache Storage, cookies, service workers, and the Origin Private File System (OPFS). When users log out, request account deletion, switch environments, or need corrupted data resolved, deletion must target the right data types and the right scope. Clearing `localStorage` does not automatically delete cookies, IndexedDB, or caches; deleting caches also does not guarantee a service worker has been unregistered.

This lesson focuses on inventorying and deleting storage data in a controlled manner. Learners will practice inspecting data via DevTools, measuring quotas, requesting persistence, simulating write errors, and building backup/recovery procedures. Client-side deletion APIs only remove data within the origin/permission scope allowed by the browser; they are not a guarantee of physically secure erasure on the device.

This lesson belongs to the **Storage** chapter, under the topic **Deleting storage data**, within the scope of **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**: analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, security headers, and verifying real-world behavior.

## 1. Learning objectives

After this lesson, learners will be able to:

1. List where web applications can store data and identify the corresponding deletion APIs.
2. Distinguish deleting a single key, deleting a database, deleting Cache Storage, deleting cookies, and clearing all site data.
3. Use DevTools to inspect usage, databases, caches, cookies, and service workers.
4. Read quota/usage via the Storage API and handle `QuotaExceededError`.
5. Understand `persist()`/`persisted()` and the limitations of persistent storage.
6. Handle open databases causing IndexedDB deletion to become blocked.
7. Design backups, migrations, and recovery before deleting data or upgrading schemas.
8. Use `Clear-Site-Data` with the right scope and understand its impact on subdomains.
9. Build deletion workflows for logout or account deletion without relying solely on client-side JavaScript.

## 2. Map of data types in the browser

Before deleting, you must determine where data lives. APIs have different lifecycles and scopes:

| Storage location | API/tool | Example data | How to delete |
| --- | --- | --- | --- |
| Local Storage | `localStorage` | UI preferences, status flags, small string data | `removeItem()` or `clear()` |
| Session Storage | `sessionStorage` | Temporary per-tab/browsing-context state | `removeItem()` or `clear()` |
| IndexedDB | `indexedDB` | Records, offline data, sync queues | `deleteDatabase()` or delete records/object stores |
| Cache Storage | `caches` | Responses cached by app/service worker | `caches.delete()` or delete specific cache |
| Cookies | `document.cookie`, `Set-Cookie` | Session IDs, server-side preferences | Expire cookie with matching name/path/domain; `HttpOnly` must be handled by server |
| Service worker registration | `navigator.serviceWorker` | Worker controlling pages and handling offline | `registration.unregister()` |
| OPFS | `navigator.storage.getDirectory()` | Origin-private data files | `removeEntry()` or delete app-managed files/directories |
| HTTP cache | Browser/network cache | Cacheable HTTP resources | Browser controls or `Clear-Site-Data` `cache` |

These locations are not a single store. For example:

- `localStorage.clear()` does not delete IndexedDB.
- `caches.delete()` does not clear the browser's HTTP cache.
- Deleting Cache Storage does not automatically unregister service workers.
- `document.cookie` cannot delete cookies with the `HttpOnly` attribute.
- Deleting client-side data does not invalidate server-side sessions.

**Principle:** inventory data by feature and owner before calling deletion APIs. Do not use a sweeping command when the application only needs to remove a single data group.

## 3. Deletion scope: key, origin, site, and profile

### Deleting a single key

When only one setting or data item is no longer valid, delete that exact key:

```js
localStorage.removeItem('ui.theme');
sessionStorage.removeItem('checkout.draft');
```

This is the right choice when other data in the same storage must be preserved.

### Deleting an entire storage area

```js
localStorage.clear();
sessionStorage.clear();
```

`clear()` deletes every key in the current origin's storage area (and the current session storage context for `sessionStorage`). Do not call `clear()` if the application has multiple features sharing a storage area without namespacing conventions.

### Deleting origin data

Browser DevTools and `Clear-Site-Data` can clear multiple data types attached to an origin. Exact scope depends on the browser and directives. Distinguish origin from site: two subdomains can be same-site yet remain two different origins.

### Deleting data in the browser profile

Users can clear site data from browser settings. This is a user-controlled operation that can affect multiple applications sharing the same hostname or cookie domain. Guide users to select the right site and scope, avoiding telling them to wipe all history/profiles when unnecessary.

## 4. Deleting Local Storage and Session Storage

Web Storage only stores string key/value pairs. JSON objects are normally serialized before storing and parsed when reading.

### Deleting one item or all data

```js
// Delete a single key
localStorage.removeItem('profile.cache');

// Delete all localStorage for the current origin
localStorage.clear();

// Delete sessionStorage for the current browsing context
sessionStorage.clear();
```

### Using namespaces to avoid accidental deletion

If multiple modules share `localStorage`, establish a prefix convention:

```js
const APP_PREFIX = 'browser-security:';

function removeAppLocalStorage() {
  const keys = [];

  for (let index = 0; index < localStorage.length; index += 1) {
    const key = localStorage.key(index);
    if (key && key.startsWith(APP_PREFIX)) {
      keys.push(key);
    }
  }

  for (const key of keys) {
    localStorage.removeItem(key);
  }
}
```

Collecting the key list before deleting avoids index shifts while iterating storage. Prefixes also ensure a module only deletes data it owns.

### Security limitations

Local Storage and Session Storage are not secret vaults. Same-origin JavaScript, including scripts injected via XSS, can read data inside them. Do not store session tokens or high-value authentication data in `localStorage` if the architecture can use appropriate `HttpOnly` cookies.

Deleting `localStorage` does not revoke tokens that were already copied earlier. The server must have mechanisms to revoke sessions/tokens and verify status on subsequent requests.

## 5. Deleting IndexedDB

IndexedDB is an asynchronous database that can contain multiple object stores and indexes. Distinguish:

- Deleting a single record with `objectStore.delete(key)`.
- Deleting an object store inside a transaction/version upgrade.
- Deleting an entire database with `indexedDB.deleteDatabase(name)`.

### Deleting a database

```js
function deleteDatabase(databaseName) {
  return new Promise((resolve, reject) => {
    const request = indexedDB.deleteDatabase(databaseName);

    request.onsuccess = () => resolve();
    request.onerror = () => reject(request.error);
    request.onblocked = () => {
      console.warn('Database is currently open in another tab or context.');
    };
  });
}

deleteDatabase('browser-security-cache')
  .then(() => console.log('Database deleted'))
  .catch((error) => console.error('Unable to delete database:', error));
```

### Why can deleteDatabase become blocked?

If another tab, worker, or context still holds an open database connection, deletion may emit `blocked` and wait for those connections to close. Applications should handle `versionchange` on every connection:

```js
const openRequest = indexedDB.open('browser-security-cache', 1);

openRequest.onsuccess = () => {
  const db = openRequest.result;

  db.onversionchange = () => {
    db.close();
    console.log('Closed connection to allow database migration/deletion.');
  };
};
```

Upon receiving `versionchange`, an open tab should close its connection and notify the user if a reload is needed. Ignoring it allows an old tab to hold the database in a state that prevents other tabs from upgrading versions or deleting it.

`onblocked` is a signal to update the UI and wait for other contexts to close connections. Do not assume `onsuccess` runs immediately after calling `deleteDatabase()`.

### Listing databases for inspection

Some browsers support `indexedDB.databases()`:

```js
if (typeof indexedDB.databases === 'function') {
  const databases = await indexedDB.databases();
  console.table(databases);
} else {
  console.log('Browser does not support listing IndexedDB databases.');
}
```

Do not assume this API is available across every browser/webview. Applications should know the database names they created rather than depending on enumeration to delete everything.

### Deleting records instead of the database

If you only need to delete one user's data or a group of records, use transactions and specific object stores. Deleting the entire database can destroy offline data, unsynced queues, or migration state needed by other features.

## 6. Deleting Cache Storage and service workers

Cache Storage holds application-created Request/Response pairs, commonly used for offline support and service workers.

### Listing and deleting caches

```js
async function listCacheNames() {
  const names = await caches.keys();
  console.table(names);
  return names;
}

async function deleteCache(cacheName) {
  return caches.delete(cacheName);
}

async function deleteAppCaches(prefix) {
  const names = await caches.keys();
  const ownedNames = names.filter((name) => name.startsWith(prefix));

  const results = await Promise.all(
    ownedNames.map((name) => caches.delete(name))
  );

  return results;
}
```

`caches.delete(name)` returns a boolean indicating whether the cache was deleted. Only delete caches managed by your application; prefixes/versions help avoid deleting caches of other same-origin modules.

### Deleting cache does not unregister the service worker

A service worker registration is a separate resource:

```js
async function unregisterAppWorkers() {
  const registrations =
    await navigator.serviceWorker.getRegistrations();

  const results = await Promise.all(
    registrations.map((registration) => registration.unregister())
  );

  return results;
}
```

`unregister()` requests removing the registration; running workers or workers currently controlling clients can persist until associated clients close or navigate away. Furthermore, a service worker can re-register if the app still executes registration code.

When offline data needs removal, coordinate:

1. Stop flows that create new caches or switch the application into cleanup mode.
2. Delete the right Cache Storage namespace.
3. Unregister the worker if the feature is no longer needed.
4. Close tabs/reload as guided if an old worker still controls the page.
5. Re-verify after page load to confirm data is not recreated.

### HTTP cache differs from Cache Storage

Cache Storage is accessed by the application via the Cache API. The HTTP cache is managed by the browser based on HTTP headers and caching policies. Deleting caches with `caches.delete()` does not clear the HTTP cache. To inspect the HTTP cache, use DevTools Network or browser controls; servers can use `Cache-Control` to control freshness/revalidation.

## 7. Deleting cookies

Cookies are managed by the browser via attributes such as `name`, `domain`, `path`, expiry, `Secure`, `SameSite`, and potentially partitioning. Deleting a cookie requires matching the scope in which it was created.

### Cookies are not localStorage

`document.cookie` only lets JavaScript read/write cookies that are not `HttpOnly` and are permitted in the current context. It cannot read or delete `HttpOnly` cookies.

### Expiring cookies on the client

Example for a cookie created with `Path=/`:

```js
document.cookie =
  'ui-preference=; Max-Age=0; Path=/; SameSite=Lax; Secure';
```

If the original cookie had a specific `Domain`, a different `Path`, or a `Partitioned` attribute, delete it with the matching scope. Cookies with the same name but different `Path`/`Domain` can be distinct cookies.

Do not specify `Domain` arbitrarily when deleting. Host-only cookies and `Domain` cookies have different scopes.

### HttpOnly cookies must be revoked by the server

To delete an `HttpOnly` session cookie, the server sends a new `Set-Cookie` with the same name and scope, setting an expired lifetime:

```http
Set-Cookie: session=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
```

Cookie name, `Path`, and `Domain` must match the original cookie. At the same time, the server must invalidate the corresponding session; expiring the cookie in the browser does not revoke the server-side session if a token/session ID was already copied.

### Logout in the proper order

A secure logout workflow typically:

1. Server authenticates the logout request and invalidates the session/token server-side.
2. Server sends expired cookies with scopes matching the session cookies.
3. Application deletes client-side data belonging to the current session by namespace.
4. Deletes caches containing private data and handles service workers as designed.
5. Navigates to the logged-out page and verifies back/forward cache does not expose old session UI.

Never treat calling `localStorage.clear()` as a complete logout.

## 8. Deleting OPFS data

Origin Private File System (OPFS) provides an origin-private file area via the Storage API. If an application uses OPFS, include it in your inventory and dedicated cleanup.

Example deleting a file in the root directory:

```js
async function deleteOpfsFile(fileName) {
  const root = await navigator.storage.getDirectory();
  await root.removeEntry(fileName);
}
```

Deleting a subdirectory and its contents:

```js
async function deleteOpfsDirectory(directoryName) {
  const root = await navigator.storage.getDirectory();
  await root.removeEntry(directoryName, { recursive: true });
}
```

OPFS APIs and uniform support must be verified on target browsers. Only delete files/directories belonging to your application's namespace; do not wipe the entire root if other apps or modules store data that must be retained.

## 9. Clear-Site-Data: asking the browser to delete data via response

The `Clear-Site-Data` header allows the server to ask the browser to clear specific types of data associated with the origin returning the response. This header is often useful for logout, security incidents, or application reset workflows.

Example:

```http
Clear-Site-Data: "cache", "cookies", "storage"
```

Common directives:

| Directive | General scope |
| --- | --- |
| "cache" | Requests clearing HTTP caches related to the origin per browser support. |
| "cookies" | Clears cookies within the related domain scope; can affect subdomains and other apps sharing the registered domain. |
| "storage" | Clears origin storage data such as DOM storage, IndexedDB, Cache Storage, and browser-supported types. |
| "*" | Requests clearing all data categories supported by the browser in this mechanism. |

Support and exact scope may vary across browsers. The header must be sent from a secure context/HTTPS for the browser to process it per specification. Check target browser documentation and test in staging before enabling broadly.

### Be cautious with the cookies directive

`"cookies"` can affect cookies belonging to the registered domain and subdomains, not just a single app on one origin. If `app.example.com`, `auth.example.com`, and `shop.example.com` share domain cookies or have related cookies, clearing cookies can log users out of multiple services.

Only use this directive after evaluating domain-wide impact. If logging out a single app, the server can expire the exact session cookie by scope instead of clearing cookies broadly.

### Clear-Site-Data does not replace server-side deletion

The header asks the browser to clean up local data. It does not automatically delete records in server databases, revoke sessions in the backend, or guarantee deletion of copies exported or synced to other devices.

If account deletion is needed, the server must perform backend data deletion workflows per product and legal policies; `Clear-Site-Data` only handles browser data within supported scope.

## 10. Checking quota and usage via the Storage API

Browsers allocate storage capacity under their own policies. There is no fixed quota applicable to every browser, device, profile, or origin.

`navigator.storage.estimate()` returns estimated usage and quota:

```js
async function inspectStorageUsage() {
  if (!navigator.storage?.estimate) {
    return { supported: false };
  }

  const estimate = await navigator.storage.estimate();

  return {
    supported: true,
    usage: estimate.usage ?? 0,
    quota: estimate.quota ?? 0,
    usageDetails: estimate.usageDetails ?? null
  };
}

console.log(await inspectStorageUsage());
```

Meaning:

- `usage`: estimated storage currently used.
- `quota`: estimated limit currently allocated by the browser to the origin/storage bucket.
- `usageDetails`: breakdown by storage type if provided by the browser; may be absent or incomplete.

These are estimated metrics. Browsers may include overhead, round values, or adjust quotas based on device disk space and management policies.

### Calculating usage ratio

```js
async function getStorageRatio() {
  const { usage = 0, quota = 0 } =
    await navigator.storage.estimate();

  return {
    usage,
    quota,
    ratio: quota > 0 ? usage / quota : null
  };
}
```

Do not display the ratio as an exact guarantee of remaining bytes. Use it for early warnings and preparing cleanup, not as a replacement for error handling when writing.

## 11. QuotaExceededError and safe write strategies

When storage is full or the browser refuses additional capacity, write operations can fail. A common error name is `QuotaExceededError`, though specific APIs may surface errors via exceptions, request errors, or transaction aborts.

Example with `localStorage`:

```js
function saveDraft(key, value) {
  try {
    localStorage.setItem(key, value);
    return { ok: true };
  } catch (error) {
    if (error.name === 'QuotaExceededError') {
      return { ok: false, reason: 'quota-exceeded' };
    }

    throw error;
  }
}
```

With IndexedDB, listen to `error`/`abort` on both requests and transactions. Do not rely solely on an application promise wrapper if that wrapper could mask transaction errors.

### When approaching quota limits

An appropriate strategy:

1. Distinguish rebuildable cache data from user data.
2. Delete old caches or unused cache versions.
3. Compress/reduce data size if appropriate.
4. Split writes into small transactions that can retry safely.
5. Keep drafts or backups before replacing critical data.
6. Clearly inform users if they need to free space or export data.

Do not automatically delete user data to free quota without an appropriate policy and confirmation. Caches are usually rebuildable; unsynced offline records may be unrecoverable.

## 12. Persistence: requesting durable storage

The Storage API has two key methods:

- `navigator.storage.persisted()` checks whether the origin/storage bucket is currently marked persistent.
- `navigator.storage.persist()` asks the browser to grant persistent storage.

Example:

```js
async function requestPersistentStorage() {
  if (!navigator.storage?.persisted ||
      !navigator.storage?.persist) {
    return { supported: false, persisted: false };
  }

  const before = await navigator.storage.persisted();
  const granted = before || await navigator.storage.persist();
  const after = await navigator.storage.persisted();

  return {
    supported: true,
    wasPersistent: before,
    requestGranted: granted,
    isPersistent: after
  };
}

console.log(await requestPersistentStorage());
```

Browsers decide automatically based on user engagement, settings, device space, and internal policies. `persist()` may return `false`; applications cannot force the browser to grant persistent storage.

### Persistent does not mean undeletable

Persistent storage primarily protects data from automatic eviction due to disk pressure. It does not prevent:

- Users clearing site data in browser settings.
- Users deleting data via DevTools.
- Applications calling deletion APIs.
- Browser profiles being deleted or devices reset.
- Data loss due to hardware failure, software bugs, or failed synchronization.

Therefore, persistence does not replace backups, exports, or synchronization of critical data.

## 13. Eviction and recovery

Browsers may reclaim an origin's storage data to free disk space, especially for non-persistent storage. Conditions and algorithms depend on the browser, OS, remaining disk space, usage frequency, and persistence status.

### Classify data before storing

| Data type | Example | Recovery method |
| --- | --- | --- |
| Rebuildable cache | Images, public API responses, bundles | Re-download from server/CDN. |
| Temporary data | Temporary search history, UI filters | Re-initialize or ask user to re-enter. |
| Unsynced user data | Drafts, offline queues | Backup/export or server sync; clear warnings needed. |
| Authoritative data | Profiles, orders, account permissions | Fetch again from backend after authentication. |
| Credentials/sessions | Session cookies, tokens | Recover via secure login/refresh flows; never arbitrarily back up credentials. |

### Recovery does not start by deleting everything

When an application detects corrupted data:

1. Identify the storage type and schema version.
2. Check whether data can be read or exported.
3. Back up readable portions before a destructive reset.
4. Delete only the corrupted namespace/database/cache.
5. Re-initialize the new schema/cache.
6. Re-sync from server or import the backup.
7. Log recovery status without logging sensitive data.

If an IndexedDB migration fails, do not immediately delete a database containing unsynced offline data. Provide a recovery path or prompt the user to export first.

### Design rebuildable data

- Use versioned cache names to delete old caches after new caches work.
- Keep critical data in a backend with proper backups.
- Provide export/import for user-created offline data if the product needs it.
- Use transactions for consistent updates.
- Design idempotent retries for synchronization.
- Do not treat browser storage as the sole copy of critical data.

## 14. Inspecting and deleting data with DevTools

DevTools helps identify which data exists and verify deletion operations. Tab names vary by browser; the instructions below describe common Chromium DevTools.

### Application -> Storage

Open DevTools -> **Application** -> **Storage**:

- Inspect storage types managed by the browser for the origin.
- Check the usage/quota section if provided by the DevTools version.
- Select **Clear site data** to delete supported data categories.
- Verify checkboxes before confirming, as the operation may delete IndexedDB, Local and session storage, Cache Storage, cookies, or service workers depending on browser/version.

**Clear site data** is destructive. In labs, use a test origin. In production, do not tell users to clear all site data if only one item needs clearing.

### Checking each storage area

| DevTools panel | What to check |
| --- | --- |
| Local Storage | Key/value, origin, leftover data after logout. |
| Session Storage | Per-tab/browsing-context data. |
| IndexedDB | Databases, object stores, records, and schema version. |
| Cache Storage | Cache names, stored requests/responses. |
| Cookies | Name, Domain, Path, Expires, Secure, HttpOnly, SameSite. |
| Service Workers | Registrations, scopes, statuses, clients controlled by workers. |
| Storage/Quota | Usage, quota, and persistence if displayed by browser. |

### Network

Open Network and inspect:

- `Set-Cookie` responses on logout.
- `Clear-Site-Data` header if used by the server.
- Requests/responses after deletion to detect whether a service worker or the app recreates data.
- Cache status and response headers to distinguish HTTP cache from Cache Storage.

### Application -> Service Workers

Check whether any worker has an active registration. Try unregistering in the lab, reload the page, and observe whether the app re-registers the worker. If it does, locate the worker registration bootstrap code and trigger conditions.

### Verify after deletion

Do not stop just because a Clear button reports success. Reload the page, re-check every storage area, and observe network requests. Data can be recreated by the app, worker, or APIs on the next load.

## 15. Comprehensive lab: quota, persistence, deletion, and recovery

Practice on a local/HTTPS origin you control. Use mock data only; never test clearing site data on production accounts or websites.

### 15.1. Create sample data

Open the Console:

```js
localStorage.setItem('lab.preference', 'dark');
sessionStorage.setItem('lab.tab-state', 'draft');

await new Promise((resolve, reject) => {
  const request = indexedDB.open('storage-lab', 1);

  request.onupgradeneeded = () => {
    request.result.createObjectStore('notes', {
      keyPath: 'id'
    });
  };

  request.onsuccess = () => {
    const db = request.result;
    const transaction = db.transaction('notes', 'readwrite');
    transaction.objectStore('notes').put({
      id: 'note-1',
      text: 'Test data'
    });
    transaction.oncomplete = () => {
      db.close();
      resolve();
    };
    transaction.onerror = () => reject(transaction.error);
  };

  request.onerror = () => reject(request.error);
});

const cache = await caches.open('storage-lab-v1');
await cache.put(
  '/lab-resource',
  new Response('cache demo')
);
```

Open the Application panel and confirm entries appear in Local Storage, Session Storage, IndexedDB, and Cache Storage.

### 15.2. Measure quota and persistence

```js
const estimate = await navigator.storage.estimate();
const persisted = navigator.storage.persisted
  ? await navigator.storage.persisted()
  : null;

console.log({
  usage: estimate.usage,
  quota: estimate.quota,
  usageDetails: estimate.usageDetails,
  persisted
});
```

Record the observed metrics. Try requesting persistence:

```js
const persistResult = navigator.storage.persist
  ? await navigator.storage.persist()
  : false;
console.log({ persistResult });
```

A `false` result is not a programming error; the browser has the right to deny the request.

### 15.3. Delete by namespace

```js
localStorage.removeItem('lab.preference');
sessionStorage.removeItem('lab.tab-state');
await caches.delete('storage-lab-v1');
```

Verify the keys and cache have disappeared. The `storage-lab` database still remains because the IndexedDB deletion API has not been called yet.

### 15.4. Delete IndexedDB and observe blocked

Close all database connections and run:

```js
await new Promise((resolve, reject) => {
  const request = indexedDB.deleteDatabase('storage-lab');

  request.onsuccess = () => resolve();
  request.onerror = () => reject(request.error);
  request.onblocked = () => {
    console.warn('Please close tabs/contexts holding the database.');
  };
});
```

Try opening the database in a second tab before deleting to observe the `blocked` event. Then close the connection in the second tab and confirm deletion completes.

### 15.5. Delete service workers if registered in the lab

```js
const registrations =
  await navigator.serviceWorker.getRegistrations();
console.table(
  registrations.map((registration) => ({
    scope: registration.scope,
    active: Boolean(registration.active)
  }))
);
```

In the lab, try unregistering the application's registration and reloading. Confirm the worker does not re-register automatically if the app has disabled that feature.

### 15.6. Test Clear-Site-Data

On an HTTPS response for a test reset route, the server sends:

```http
Clear-Site-Data: "cache", "storage"
```

Load the route using a test browser profile, then inspect the Application panel. If testing cookies, use only a lab domain that does not share cookies with other apps and note subdomain scope per browser.

### 15.7. Simulate recovery

Before deleting the sample database, export records to an in-memory object/JSON or test file. Delete the database, recreate the schema, and import the records. Verify data restores properly and the transaction completes.

Do not use exports containing real tokens/sessions or personal data. In real applications, backups require separate access controls and lifecycles.

### 15.8. Evidence to record

| Evidence | What to verify |
| --- | --- |
| Application panel before deletion | Sample data exists in the created storage areas. |
| Storage estimate | Shows usage/quota and persistence state if supported by browser. |
| Namespace deletion | Only lab keys/caches were deleted. |
| IndexedDB blocked | An open connection in another context can delay `deleteDatabase`. |
| Service worker | Unregistering and cache deletion are two separate operations. |
| Clear-Site-Data | Browser processes directives within supported scope. |
| Recovery | Sample data was exported, database recreated, and records imported successfully. |

## 16. Common mistakes

| Symptom | Possible cause | How to inspect |
| --- | --- | --- |
| `localStorage.clear()` called yet data remains | Data resides in IndexedDB, cookies, or Cache Storage | Inspect each storage area in Application. |
| Cache deleted yet offline still works | Service worker still running or HTTP cache still holds data | Check Service Workers and Network cache. |
| `deleteDatabase()` is blocked | Another tab/worker still holds an open connection | Handle `versionchange`, close all connections, and retry. |
| Cookie still exists | Wrong `Path`/`Domain` or `HttpOnly` cookie | Inspect cookie attributes and expire from server. |
| Storage usage does not drop immediately | Browser updates metrics asynchronously, other data remains, or overhead | Reload/re-measure and inspect each storage type. |
| `persist()` returns false | Browser denied persistent storage per policy | Treat as evictable storage; maintain backups. |
| Data write fails | Quota full or storage restricted | Catch `QuotaExceededError`/transaction abort and perform selective cleanup. |
| Data reappears after Clear-Site-Data | App/worker/API recreates data after reload | Monitor Network, service workers, and bootstrap flow. |
| Clearing whole site loses another module's data | Multiple features share one origin | Use namespaces and delete by owner where possible. |

## 17. Production checklist

| Item | Review question | Expected outcome |
| --- | --- | --- |
| Inventory | Have local/session storage, IDB, Cache API, cookies, workers, and OPFS been listed? | Clear owner and retention policy for each group. |
| Scope | Does deletion target a key, database, cache, cookie, or whole origin? | Minimum scope satisfying requirements. |
| Namespace | Do multiple modules share an origin/storage area? | Prefixes and database/cache names follow clear conventions. |
| IndexedDB | Are `versionchange`, `blocked`, `error`, and transaction `abort` handled? | Old connections do not stall migrations/deletions. |
| Service worker | Are cache deletion and unregistering distinguished? | Cleanup handles both per application lifecycle. |
| Cookies | Are cookies expired with exact name, `Path`, `Domain`, and `HttpOnly` handled server-side? | Session cookies revoked with matching scope. |
| Server session | Does logout invalidate sessions/tokens on the backend? | Credentials revoked server-side. |
| Quota | Are usage/quota measured and write errors caught? | Cache cleanup and controlled quota handling exist. |
| Persistence | Is persistent data assumed never to be lost? | Always have backup/recovery for critical data. |
| Recovery | Are export, migration, retry, and restore paths present? | Unsynced data can be recovered. |
| Clear-Site-Data | Do directives affect other cookies/subdomains? | Evaluate domain scope and browser support before enabling. |
| DevTools | Verified before/after deletion on target browsers? | Evidence from Application, Network, and Service Workers. |
| Privacy | Are credentials or excessive sensitive data stored in browser storage? | Minimal collection, proper encryption, and server-side controls. |

## 18. Self-check questions

1. Why does `localStorage.clear()` not delete all data saved by a website?
2. What is the difference between deleting a key, deleting an IndexedDB database, and `Clear-Site-Data`?
3. Why can `deleteDatabase()` be blocked and how should applications handle `versionchange`?
4. How does Cache Storage differ from the HTTP cache?
5. Why does deleting Cache Storage not equate to unregistering a service worker?
6. Why can JavaScript not delete `HttpOnly` cookies and what must the server do on logout?
7. What limitations apply to the usage/quota provided by `navigator.storage.estimate()`?
8. Does `persist()` guarantee data will never be deleted?
9. When encountering `QuotaExceededError`, why distinguish rebuildable caches from unsynced offline data?
10. How do you verify in DevTools that data was deleted and not recreated by a service worker or app?

**Completion criteria:** learners can accurately inventory storage areas, delete data at the smallest necessary scope, verify quota and persistence, properly handle IndexedDB `blocked` and `HttpOnly` cookies, use DevTools to verify before/after states, and provide backup/recovery for critical data before destructive operations.
