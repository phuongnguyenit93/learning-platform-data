# Offline data

## 1. What is offline data in a web application?

**Offline data** is application data stored in the browser so users can continue viewing or preparing work when the network is slow, disconnected, or the server is temporarily unreachable. A Service Worker typically orchestrates resource fetching and request responses; Cache Storage stores Request/Response pairs; IndexedDB stores structured data, drafts, and queues of operations awaiting sync.

For example, a retail app might cache HTML/CSS/JavaScript so the UI can open without connectivity, save a public product catalog for offline browsing, and keep draft orders in IndexedDB to submit once connectivity returns. These three categories of data have different requirements for freshness, privacy, integrity, and conflict handling.

Offline does not make the browser the authoritative source of truth. Local data can be stale, modified by the user, deleted due to quota/eviction, or no longer appropriate for the current account. The server must still authenticate and check permissions when receiving sync operations. The application must clearly show which data is offline, when it was last updated, and which operations have not yet been confirmed by the server.

This lesson focuses on designing the offline data lifecycle with Service Workers, Cache Storage, and IndexedDB; choosing caching strategies; versioning updates; handling quotas; protecting private data; and syncing changes when connectivity returns.

### Learning outcomes

After this lesson, learners will be able to:

1. Distinguish the roles of Service Workers, Cache Storage, and IndexedDB.
2. Select caching strategies by data type and freshness requirements.
3. Design safe cache versioning, activation, and cleanup.
4. Build an offline shell and fallback without accidentally caching account data.
5. Store drafts/mutation queues in IndexedDB.
6. Re-sync using Background Sync when supported and fall back when unsupported.
7. Handle idempotency, retries, conflicts, and stale data.
8. Manage quotas, eviction, persistence, and connectivity state.
9. Design logout, account switching, and retention for offline data.
10. Test offline/online flows with DevTools and a test matrix.

## 2. Three core components and their boundaries

### 2.1. Service Worker orchestrates requests

A Service Worker is a script running in an isolated worker environment that can receive events such as `install`, `activate`, `fetch`, `message`, and `sync` (depending on browser support). It can intercept requests within its registered scope and return responses from the network, Cache Storage, or a fallback.

A Service Worker is not a hidden tab running continuously. The browser can terminate the worker when idle and restart it when a new event arrives. Therefore, do not rely on global variables inside the Service Worker to hold long-lived state; data that must survive worker termination must be stored in Cache Storage or IndexedDB.

A Service Worker is registered per origin and scope. HTTPS is normally required; `localhost` is treated as a trusted environment for development. Both the script file and scope must lie within the origin's permitted range. A service worker at `/app/sw.js` defaults to scope `/app/`, unless the server permits a broader scope via the `Service-Worker-Allowed` header.

### 2.2. Cache Storage stores responses

Cache Storage stores Request/Response pairs by cache name:

```js
const cache = await caches.open("public-assets-v3");
await cache.put(
  "/assets/logo.svg",
  new Response("<svg></svg>", {
    headers: { "Content-Type": "image/svg+xml" }
  })
);

const cached = await cache.match("/assets/logo.svg");
```

In real applications, you typically cache responses fetched from the network and use `response.clone()` because a body stream can only be consumed once:

```js
async function fetchAndCache(request) {
  const response = await fetch(request);
  if (response.ok) {
    const cache = await caches.open("public-assets-v3");
    await cache.put(request, response.clone());
  }
  return response;
}
```

Cache Storage suits assets, app shells, and responses with application-managed caching policies. It does not automatically expire entries according to an assumed TTL. You must proactively delete entries, bump cache versions, or inspect metadata.

### 2.3. IndexedDB stores structured data

IndexedDB is an asynchronous database suited for records, drafts, offline data, and outboxes awaiting sync. For example, a draft might contain:

```js
const draftRecord = {
  id: "draft-123",
  accountKey: "account-opaque-7",
  updatedAt: 1790000000000,
  status: "pending",
  payload: {
    title: "Work note",
    body: "Draft content"
  }
};
```

Here `accountKey` is only a client-side data partitioning key, not proof of authentication. The server must verify identity and permissions when receiving the payload.

### 2.4. Choosing the right storage

| Data type | Typically suitable storage | Reason |
| --- | --- | --- |
| Offline HTML shell, CSS, JS, icons | Cache Storage | Request/Response resources, typically versioned with releases |
| Public images/docs for offline viewing | Cache Storage | Can be cached by URL with a clear policy |
| Business records needing search/sorting | IndexedDB | Structured data, transactional queries and updates |
| Unsubmitted drafts | IndexedDB | Requires more durable persistence than memory and sync state management |
| Mutations awaiting server confirmation | IndexedDB outbox | Can retry after worker termination or browser offline periods |
| Session secrets/access tokens | Exclude from offline cache/outbox | Increases credential exposure and replay risk |
| Temporary loading state | Memory | Does not need to persist across app launches |

A Service Worker cannot use `localStorage` or the DOM like a page script. Use IndexedDB, Cache Storage, and messaging between page/worker to share needed state.

## 3. Define offline requirements before caching

Do not enable offline caching for all data merely because the browser provides the Cache API. Classify data using four questions:

1. What does the user need to do while offline: view, search, compose, or submit changes?
2. Is the data public, personal, or secret?
3. How stale can the data be while remaining useful?
4. When connectivity returns, are changes merged, overwritten, or resolved by the user?

### 3.1. Data classification

| Category | Example | Offline behavior |
| --- | --- | --- |
| App shell | CSS, JavaScript, icons, offline page | Precache, used to open the interface |
| Public reference data | Catalogs, public guides | Cache with expiration/freshness and display update timestamp |
| User-specific read data | Account order list | Cache only if business allows; partition by user and clear on logout |
| Draft | Unsubmitted form content | Store in IndexedDB; clearly indicate it is not yet server-confirmed |
| Pending mutation | Create note, update order | Outbox with idempotency and conflict handling |
| Secret/authentication | Passwords, refresh tokens, session credentials | Do not place in Cache Storage or offline outbox |

### 3.2. Set freshness requirements

Offline data can always be stale. For each record type, define:

- `fetchedAt`: last fetched from server.
- `expiresAt` or `maxAge`: threshold after which the app treats data as stale.
- `serverVersion` or `ETag`: version returned by the server.
- `updatedAt`: timestamp when the user edited the local copy.
- `syncState`: `clean`, `pending`, `conflict`, or `failed`.

Do not use the client clock as security proof. `Date.now()` is useful for UX/retention, yet users can alter the clock. Decisions accepting mutations, pricing, and permissions must be made on the server.

### 3.3. Offline status must be explicit

The interface should distinguish:

- Online with fresh data.
- Online while displaying a stale cached copy.
- Offline and viewing only the most recently stored copy.
- Local changes awaiting synchronization.
- Sync failed or conflicted requiring user action.

Do not display "Saved" when it was only written to IndexedDB. Use accurate messaging such as "Saved on device — pending sync" until the server confirms.

## 4. Common caching strategies

### 4.1. Cache-first

Read from cache first; if absent, fetch from network and store the new copy.

```js
async function cacheFirst(request, cacheName) {
  const cache = await caches.open(cacheName);
  const cached = await cache.match(request);
  if (cached) return cached;

  const response = await fetch(request);
  if (response.ok) {
    await cache.put(request, response.clone());
  }
  return response;
}
```

Suitable for assets with content-hashed names or immutable versions. For frequently changing data, cache-first can return stale copies indefinitely without an invalidation mechanism.

### 4.2. Network-first

Try the network first; if the network fails, use the cache:

```js
async function networkFirst(request, cacheName) {
  const cache = await caches.open(cacheName);

  try {
    const response = await fetch(request);
    if (response.ok) {
      await cache.put(request, response.clone());
    }
    return response;
  } catch {
    const cached = await cache.match(request);
    if (cached) return cached;
    throw new Error("No network and no suitable cached copy available.");
  }
}
```

Suitable for data needing fresher copies while retaining a fallback. Note that `fetch()` does not reject just because the server returns HTTP 404 or 500; check `response.ok` and cache only policy-compliant responses.

### 4.3. Stale-while-revalidate

Return cached content immediately if present, while updating in the background:

```js
async function staleWhileRevalidate(request, cacheName) {
  const cache = await caches.open(cacheName);
  const cached = await cache.match(request);

  const refresh = fetch(request).then(async response => {
    if (response.ok) {
      await cache.put(request, response.clone());
    }
    return response;
  });

  if (cached) {
    // Return content without waiting for refresh; refresh errors are handled separately.
    refresh.catch(() => {});
    return cached;
  }

  return refresh;
}
```

Suitable for low-sensitivity public data where a stale copy remains useful, such as catalogs or guide articles. The UI should indicate data may be stale and update to the latest timestamp.

Do not use stale-while-revalidate by default for account balances, payment statuses, access permissions, sensitive data, or user-varying information. Never let a private response from a previous account appear when someone else logs in on the same profile.

### 4.4. Network-only and cache-only

- `network-only`: always call the server; suitable for sensitive data or actions requiring live decisions. When offline, show unavailable.
- `cache-only`: return only existing cached copies; suitable for offline shell assets or snapshot data accepted by UX.
- `fallback`: when the network fails, return an offline page or a controlled notice.

There is no single strategy for an entire application. You can select by request destination/path, but you need explicit route and method allowlists.

### 4.5. Selection table

| Need | Suggested strategy | Risks to handle |
| --- | --- | --- |
| Content-hashed assets | Cache-first | Retaining old cache versions too long |
| Navigations needing fresh content | Network-first + offline shell | Do not cache private pages indiscriminately |
| Rarely changing public docs | Stale-while-revalidate | Display timestamp/stale state |
| Private APIs or live permissions | Network-only | No data when offline |
| Offline app shell | Cache-only after install | Missing precache asset causes install failure |

## 5. Cache Storage does not automatically enforce all HTTP cache rules

The Cache API is an application-managed store. Do not assume the browser automatically applies `Cache-Control: max-age`, `no-store`, or freshness like a standard HTTP cache on every `Cache.put()` operation. The application decides which responses are written, when to refresh, and when to delete.

Therefore:

- Inspect request method and URL before caching.
- Cache only explicitly selected `GET` responses.
- Check `response.ok`, content type, and response source.
- Do not cache responses containing sessions, tokens, or private data by default.
- Do not cache opaque responses indiscriminately because JavaScript cannot read status/body to verify content.
- Maintain application-enforced versions, metadata, or TTLs.
- Delete old caches when data is no longer valid.

`Cache-Control: no-store` on a response is an important directive for HTTP caches and intermediaries, yet code explicitly writing via the Cache API must be governed separately. If the application sees `no-store`, respect that policy and do not insert the response into Cache Storage.

### 5.1. Pre-cache validation

Example helper accepting only same-origin GET responses and rejecting responses marked by the server not to store:

```js
function isCacheableResponse(request, response) {
  const url = new URL(request.url);

  if (request.method !== "GET") return false;
  if (url.origin !== self.location.origin) return false;
  if (!response || !response.ok) return false;
  if (response.type === "opaque") return false;

  const cacheControl = response.headers.get("Cache-Control") || "";
  if (/\bno-store\b/i.test(cacheControl)) return false;

  const contentType = response.headers.get("Content-Type") || "";
  if (!/^(text\/|application\/javascript|application\/json|image\/)/i.test(contentType)) {
    return false;
  }

  return true;
}
```

This is only a baseline. Route and data-type allowlists are generally safer than a broad content-type regex. For user-specific responses, make separate decisions regarding account isolation, cache keys, and cleanup.

## 6. Service Worker lifecycle and cache versioning

### 6.1. Install: preparing the app shell

During `install`, you can precache the files needed to open the app offline:

```js
const SHELL_CACHE = "app-shell-v4";
const SHELL_FILES = [
  "/offline.html",
  "/assets/app.4f21.css",
  "/assets/app.91ac.js",
  "/assets/logo.svg"
];

self.addEventListener("install", event => {
  event.waitUntil((async () => {
    const cache = await caches.open(SHELL_CACHE);
    await cache.addAll(SHELL_FILES);
  })());
});
```

`cache.addAll()` fails if any request fails to load or returns an invalid response. This can be desirable so a worker with an incomplete app shell does not activate. Verify paths, statuses, and deployment order.

### 6.2. Activate: cleaning up old cache versions

When a new worker activates, it can delete caches managed by the application itself:

```js
const CURRENT_CACHES = new Set([
  "app-shell-v4",
  "public-data-v2"
]);

self.addEventListener("activate", event => {
  event.waitUntil((async () => {
    const names = await caches.keys();

    await Promise.all(
      names
        .filter(name =>
          (name.startsWith("app-shell-") || name.startsWith("public-data-")) &&
          !CURRENT_CACHES.has(name)
        )
        .map(name => caches.delete(name))
    );

    await self.clients.claim();
  })());
});
```

Delete only caches with prefixes owned by the application. Do not delete every cache on the origin because another same-origin app or module may manage its own caches. With multiple tabs, consider compatibility between old page shells and the new worker before cleaning up.

### 6.3. `skipWaiting()` and `clients.claim()`

`skipWaiting()` asks a new worker to bypass the waiting state; `clients.claim()` lets an active worker take control of eligible clients. They can speed up releases, yet carry the risk of the new worker controlling pages running old code.

Use them only when API contracts, cache schemas, and page versions are compatible. For major changes, display an "Update available" notice and ask the user to reload at a safe moment. Do not force reloads while the user is filling out a form or has unsynced mutations.

### 6.4. Versioning caches by content

Use cache names with versions or content hashes:

- `app-shell-v4` for the app shell.
- `public-catalog-v7` for public data.
- `private-drafts-v2` for draft schemas if separate caching is truly needed.

Bump the version when content or schema changes. For IndexedDB, use database versions and `onupgradeneeded` to migrate schemas. Do not treat cache versions as a security mechanism; they only manage lifecycle.

## 7. Orchestrating fetches in a Service Worker

A Service Worker can classify requests before selecting a strategy. A safe pattern should start by restricting method and origin:

```js
self.addEventListener("fetch", event => {
  const request = event.request;
  const url = new URL(request.url);

  if (request.method !== "GET") return;
  if (url.origin !== self.location.origin) return;

  if (url.pathname.startsWith("/assets/")) {
    event.respondWith(cacheFirst(request, "app-shell-v4"));
    return;
  }

  if (url.pathname === "/offline.html") {
    event.respondWith(
      caches.match("/offline.html")
        .then(response => response || fetch(request))
    );
  }
});
```

Do not intercept and cache every request by default. POST/PUT/PATCH/DELETE requests require dedicated business semantics, authentication, CSRF, and retry handling. The Cache API is also not a mutation queue; use IndexedDB for an outbox.

### 7.1. Navigation fallback

A navigation can try the network and return the offline shell if the fetch fails:

```js
async function navigationFallback(request) {
  try {
    return await fetch(request);
  } catch {
    const offlinePage = await caches.match("/offline.html");
    if (offlinePage) return offlinePage;

    return new Response("You are offline.", {
      status: 503,
      headers: { "Content-Type": "text/plain; charset=utf-8" }
    });
  }
}
```

Fall back only on network request errors. HTTP 404/500 are valid responses at the Fetch layer and do not automatically enter `catch`; if you want status-based fallback, design an explicit rule. Do not silently replace server error responses with an offline page, as that hides real failures.

### 7.2. Do not cache private navigations by default

Pages like `/account`, `/billing`, or `/admin` can contain private data. Even though navigation requests are GET, that does not mean the response is safe to store offline. You can keep these routes network-only, or implement dedicated snapshots with evaluated account partitioning, retention, cleanup, and authorization.

### 7.3. Cache invalidation after mutations

When the server confirms a mutation, invalidate related caches or update snapshots from the new response. Do not modify the cache as if the server accepted a request while it is still pending or rejected.

If a mutation occurs offline, store it in the outbox and mark the UI as pending. Once confirmed by the server, update local data with the new server version. If a conflict occurs, preserve the draft and ask for resolution instead of silently overwriting.
## 8. Storing offline changes in an IndexedDB outbox

Cache Storage is designed for GET responses; do not use it to queue POST/PUT/PATCH/DELETE requests. When a user creates or edits data offline, store the mutation in IndexedDB as a record with status and an idempotency key.

### 8.1. Outbox record structure

A record may include:

```js
const outboxRecord = {
  id: "local-op-uuid",
  accountKey: "opaque-account-key",
  operation: "update-note",
  endpoint: "/api/notes/123",
  method: "PATCH",
  idempotencyKey: "stable-operation-key",
  payload: { title: "New title" },
  createdAt: 1790000000000,
  attempts: 0,
  state: "pending"
};
```

Store only the payload needed to perform the operation. Do not store session cookies, access tokens, refresh tokens, or long-lived CSRF secrets inside the outbox. The browser automatically attaches same-origin cookies when the worker calls the endpoint; the server must still validate the session, check CSRF, and enforce authorization.

### 8.2. Writing mutations to IndexedDB

Minimal example opening the database and adding a record. In real applications, full schema migration and quota/error handling are required:

```js
function openOutboxDb() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open("offline-outbox", 1);

    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains("outbox")) {
        db.createObjectStore("outbox", { keyPath: "id" });
      }
    };

    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

async function enqueueMutation(record) {
  const db = await openOutboxDb();

  return new Promise((resolve, reject) => {
    const transaction = db.transaction("outbox", "readwrite");
    transaction.objectStore("outbox").add(record);

    transaction.oncomplete = () => {
      db.close();
      resolve();
    };
    transaction.onerror = () => {
      db.close();
      reject(transaction.error);
    };
    transaction.onabort = () => {
      db.close();
      reject(transaction.error || new Error("Outbox transaction aborted"));
    };
  });
}
```

Calling `enqueueMutation()` only confirms the record is saved locally. The UI must show "Pending sync", not report that the server accepted the operation.

### 8.3. Idempotency and retries

The network can drop after the server has processed a request but before the browser receives the response. On retry, the same operation might be sent twice. Send a stable `Idempotency-Key` per operation; the server should store results keyed by key and principal, and return the prior result on duplicate retries.

Do not generate a new key on every retry. Do not treat every HTTP status as success:

- `2xx`: server confirmed; mark the record complete and update local data from the server response.
- `401`: invalid session; pause the queue and prompt for login.
- `403`: permission or CSRF check failed; do not retry infinitely.
- `409` or `412`: possible conflict/version mismatch; move the record to a state requiring resolution.
- `429`, network errors, or `5xx`: retry with backoff, respecting `Retry-After` if present.
- `400`/`422`: invalid payload; mark as errored so the user can edit or discard it.

### 8.4. Background Sync and fallbacks

Background Sync lets an app register a one-off sync so the browser tries dispatching a `sync` event when conditions allow. Support for the API is uneven and browsers do not guarantee the worker will run at the exact desired time. Do not rely on Background Sync as a guaranteed scheduler.

Registration example:

```js
async function requestOutboxSync() {
  if (!("serviceWorker" in navigator)) return false;

  const registration = await navigator.serviceWorker.ready;

  if (!("sync" in registration)) {
    return false;
  }

  try {
    await registration.sync.register("flush-offline-outbox");
    return true;
  } catch {
    return false;
  }
}
```

If unsupported or registration fails, the app can try syncing when the page reopens, when the user clicks "Retry", or when the page receives the `online` event. `navigator.onLine` is only an approximate signal; an actual request is what confirms the server is reachable.

### 8.5. Principles for worker sync implementation

A handler can orchestrate outbox delivery:

```js
self.addEventListener("sync", event => {
  if (event.tag === "flush-offline-outbox") {
    event.waitUntil(flushOfflineOutbox());
  }
});
```

`flushOfflineOutbox()` should read pending records from IndexedDB, verify the current session/account via a same-origin endpoint, obtain a valid CSRF token when required by the architecture, and submit each mutation with its `Idempotency-Key`. Mark completed only after server confirmation. If the session is no longer valid, stop and wait for the user to log in; never replay an old account's queue under a new account's session.

## 9. Conflicts and data integrity

### 9.1. Why do conflicts happen?

While a device is offline, the user may edit the same record on another device or another process may update the data on the server. Once back online, the local copy is no longer the latest version.

Example:

- Device A edits the shipping address offline.
- Device B also edits that address online.
- Device A syncs its older copy later.

If the server accepts unconditional overwrites, a valid change can be lost.

### 9.2. Optimistic concurrency

Use a version or ETag so the server detects when a client is updating from an outdated version:

```http
GET /api/notes/123
ETag: "note-v18"
```

The client submits the mutation alongside the version it read:

```http
PATCH /api/notes/123
If-Match: "note-v18"
Content-Type: application/json
```

If the record changed, the server returns `412 Precondition Failed` or a contract conflict code. The client fetches the new version, shows the diff, and asks the user how to merge. Some data can merge automatically by field; monetary amounts, payment states, permissions, and legal data require strict server-side business rules.

### 9.3. Do not trust client timestamps

Device timestamps can be inaccurate or tampered with. Use server versions, sequences, or ETags as the basis for concurrency. Client timestamps remain helpful for sorting drafts and UX, but must never decide permissions, pricing, or authoritative transaction order.

### 9.4. Separate local drafts from server state

Track distinct states:

- `local-draft`: user is currently editing.
- `pending`: queued for submission.
- `synced`: confirmed by the server.
- `conflict`: rejected by the server because the version is no longer current.
- `failed`: error requiring action or unsendable payload.

Do not set the `synced` label merely because `fetch()` resolved. Check the status, parse the response, and handle the server contract.

## 10. Quota, eviction, and persistence

### 10.1. Storage space is limited

Browsers enforce quotas per origin/storage key, platform, and device conditions. When quota is exceeded, Cache Storage or IndexedDB operations can fail. Browsers can also evict data when storage is low or per their own policies.

Therefore, offline data is not a long-term backup. If data has business value, it should be syncable to the server and recoverable after the browser clears storage.

### 10.2. Estimating storage

The Storage Manager API can provide an estimate:

```js
async function inspectStorage() {
  if (!navigator.storage?.estimate) {
    return null;
  }

  const estimate = await navigator.storage.estimate();

  return {
    usageBytes: estimate.usage ?? 0,
    quotaBytes: estimate.quota ?? 0
  };
}
```

These are estimates, not a guarantee of available quota. Available space can change afterward; always catch errors when writing to Cache Storage/IndexedDB and provide fallback UX.

### 10.3. Requesting persistent storage

You can ask the browser to allow the origin to use persistent storage:

```js
async function requestPersistentStorage() {
  if (!navigator.storage?.persist) {
    return false;
  }

  try {
    return await navigator.storage.persist();
  } catch {
    return false;
  }
}
```

The browser can deny the request. `persist()` does not encrypt data, does not stop the user from clearing site data, and does not protect against XSS. Request persistence only when the app has a sound reason, such as user-authored offline data whose loss would cause harm.

### 10.4. Handling quota errors

- Cap file sizes and the number of cached entries.
- Delete old cache versions or expired public data.
- Prioritize unsynced drafts/outbox items appropriately.
- Do not silently delete pending user data to free space without notice.
- Allow users to re-fetch data from the server when online.
- Show a local save error if a transaction aborts or quota is exceeded.

If storage is full, the app must not pretend a draft was saved. Display confirmation only after the transaction completes successfully.

## 11. Protecting offline data and account boundaries

### 11.1. Private caching is a security decision

Same-origin Service Workers and Cache Storage can access data permitted to the origin. If an application caches responses containing profiles, invoices, or private information, another user on the same browser profile could see stale data if account switching does not clean up properly.

Prefer network-only for sensitive responses. If offline support is business-mandatory:

- Cache only minimal fields.
- Partition records/caches by account context.
- Verify the current account before reading or syncing.
- Enforce clear retention and cleanup.
- Do not cache responses containing tokens/session secrets.
- Do not use a client-side account key as authorization.

### 11.2. Account switching and logout

On logout or account switch:

1. Send a session revocation request to the server.
2. Stop running syncs and mark the old account's queue as paused.
3. Clear account-scoped private caches/drafts if required by policy.
4. Do not submit the old queue using the new account's cookies.
5. Stop background tasks and clear sensitive data from memory.
6. When the old account logs back in, resume the queue only after the server verifies the matching principal.

Do not silently delete a pending outbox if the user might lose authored content. Define a clear policy: retain local drafts, allow user export, or ask confirmation before deleting.

### 11.3. XSS can still read offline data

Cache Storage and IndexedDB are not a secret vault. Malicious scripts running same-origin can access data through APIs permitted to that origin. A Service Worker does not make offline data immune to XSS.

Defense requires combining:

- Output encoding and safe DOM APIs.
- Appropriate CSP/Trusted Types.
- Minimizing third-party scripts and using SRI when appropriate.
- Never storing long-lived credentials in Cache Storage/IndexedDB.
- Limiting offline data and retention.
- Server-side authorization for every mutation.

### 11.4. Client-side encryption has limits

Encrypting offline data can help when an attacker only copies raw storage without the key. However, if the app automatically retrieves the key and decrypts on page open, XSS can invoke the decrypt operation or read plaintext after decryption. A non-extractable CryptoKey prevents exporting the raw key, not a same-origin script from using a key the application has opened.

Do not use client-side encryption to replace data minimization, XSS controls, session protection, or server authorization.

### 11.5. The Service Worker script is a privileged component within the origin

A Service Worker can control in-scope requests. Protect the worker file from replacement by:

- Serving the script over HTTPS and restricting deployment permissions.
- Keeping the scope as narrow as possible.
- Never allowing user-uploaded content inside a scope capable of registering a worker.
- Avoiding loading worker logic from untrusted third-party sources.
- Reviewing worker and cache strategy changes as critical security code.
- Maintaining an update/rollback procedure when a new worker breaks offline behavior.

## 12. Practice: offline-capable app shell

This lab creates a simple page and a Service Worker. The page is opened first while online; the worker precaches the offline page and assets, then returns a fallback when navigation fails. The lab does not cache APIs or account data.

### 12.1. Create `index.html`

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Offline data lab</title>
  <link rel="stylesheet" href="/app.css">
</head>
<body>
  <h1>Offline data lab</h1>
  <p id="status">Loading application.</p>
  <button id="check" type="button">Check connection</button>
  <script src="/app.js"></script>
</body>
</html>
```

### 12.2. Create `app.css`

```css
body {
  max-width: 42rem;
  margin: 3rem auto;
  padding: 0 1rem;
  font: 16px/1.5 system-ui, sans-serif;
}

button {
  padding: 0.6rem 1rem;
}
```

### 12.3. Create `app.js`

```js
const status = document.querySelector("#status");

function renderConnection() {
  status.textContent = navigator.onLine
    ? "Browser reports online; actual request still needs confirmation."
    : "Browser reports offline.";
}

document.querySelector("#check").addEventListener("click", renderConnection);
window.addEventListener("online", renderConnection);
window.addEventListener("offline", renderConnection);
renderConnection();

if ("serviceWorker" in navigator && window.isSecureContext) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js")
      .catch(error => {
        status.textContent = "Could not register Service Worker: " + error.message;
      });
  });
}
```

### 12.4. Create `offline.html`

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Offline</title>
</head>
<body>
  <h1>You are offline</h1>
  <p>Could not load a new page. Please reconnect to continue.</p>
</body>
</html>
```

### 12.5. Create `sw.js`

```js
const SHELL_CACHE = "offline-lab-shell-v1";
const SHELL_FILES = [
  "/offline.html",
  "/app.css",
  "/app.js"
];

self.addEventListener("install", event => {
  event.waitUntil((async () => {
    const cache = await caches.open(SHELL_CACHE);
    await cache.addAll(SHELL_FILES);
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", event => {
  event.waitUntil((async () => {
    const names = await caches.keys();

    await Promise.all(
      names
        .filter(name =>
          name.startsWith("offline-lab-shell-") &&
          name !== SHELL_CACHE
        )
        .map(name => caches.delete(name))
    );

    await self.clients.claim();
  })());
});

self.addEventListener("fetch", event => {
  const request = event.request;
  const url = new URL(request.url);

  if (request.method !== "GET" || url.origin !== self.location.origin) {
    return;
  }

  if (url.pathname === "/app.css" || url.pathname === "/app.js") {
    event.respondWith((async () => {
      const cache = await caches.open(SHELL_CACHE);
      const cached = await cache.match(request);
      if (cached) return cached;

      const response = await fetch(request);
      if (response.ok) {
        await cache.put(request, response.clone());
      }
      return response;
    })());
    return;
  }

  if (request.mode === "navigate") {
    event.respondWith((async () => {
      try {
        return await fetch(request);
      } catch {
        return (await caches.match("/offline.html")) ||
          new Response("Offline", { status: 503 });
      }
    })());
  }
});
```

### 12.6. Run and verify

1. Serve the lab folder over HTTPS or `localhost`; do not open files directly via `file://`.
2. Open the page while online and verify the Service Worker is activated in DevTools → Application → Service Workers.
3. Reload once more to confirm the worker controls the page.
4. In DevTools → Network, enable Offline mode.
5. Navigate to a same-origin URL; the browser will display `offline.html` when the network fetch fails.
6. Reload `/app.css` and `/app.js`; they are served from Cache Storage.
7. Disable Offline and reload; the page loads from the network.
8. Bump the cache version name, update the worker file, and observe install/activate along with cleanup.
9. Verify Cache Storage contains only the app shell; no API responses or account data.

Note: the initial installation requires being online for precaching to succeed. Offline mode in DevTools is a simulation tool; it does not simulate all forms of connectivity loss, DNS failures, timeouts, or server 5xx responses.

## 13. Offline data test matrix

| Code | Scenario | Expected outcome |
| --- | --- | --- |
| OFF-01 | Install worker while online and precache succeeds | App shell is saved under the right cache version |
| OFF-02 | A precache file returns an error | Install fails; worker missing assets does not activate |
| OFF-03 | Open page offline after installation | Offline fallback is displayed |
| OFF-04 | Asset is in cache | Cache-first returns the stored copy |
| OFF-05 | New asset version is deployed | New worker/cache version is installed and cleaned up cleanly |
| OFF-06 | Network-first encounters network error | Returns cached copy if available; otherwise shows a clear error |
| OFF-07 | Server returns 500 | HTTP error response is not confused with network rejection |
| OFF-08 | Private API is called | Not cached by default |
| OFF-09 | Public data is stale | UI shows update timestamp and stale status |
| OFF-10 | Mutation is saved to outbox | UI shows pending, not server-confirmed |
| OFF-11 | Request retries after timeout | Idempotency key prevents duplicate operations |
| OFF-12 | Server returns 409/412 | Mutation moves to conflict, not silently overwritten |
| OFF-13 | Background Sync is unsupported | Foreground/manual retry still works |
| OFF-14 | Session expires while outbox is pending | Queue pauses; not submitted under another account |
| OFF-15 | Account switch on the same profile | Private caches/drafts do not leak between accounts |
| OFF-16 | Logout | Session revoked and offline data handled per policy |
| OFF-17 | Storage quota exceeded | Does not report saved if transaction fails |
| OFF-18 | Browser eviction | Application recovers data from server or notifies of cache loss |
| OFF-19 | User edits concurrently on another device | ETag/version detects conflict |
| OFF-20 | Same-origin XSS | Do not assume Cache Storage/IndexedDB protects plaintext |
| OFF-21 | navigator.onLine reports online but server is unreachable | Actual request determines error state |
| OFF-22 | New worker activates in a tab running old app | Contract/cache schema compatible or prompts safe reload |

## 14. Deployment workflow and checklist

### 14.1. Deployment workflow

1. Identify the offline use cases: reading data, authoring drafts, or syncing mutations.
2. Classify public, private, and secret data; eliminate unnecessary storage.
3. Choose Cache Storage for responses and IndexedDB for records/outboxes.
4. Select caching strategies by freshness and sensitivity.
5. Design cache/database versions, migrations, and cleanup.
6. Build an outbox with idempotency, retries, CSRF, and conflict handling.
7. Partition data by account; handle logout/account switching.
8. Handle quotas, eviction, and persistence requests.
9. Test online/offline, multiple tabs, multiple accounts, and worker updates.
10. Monitor sync errors, cache misses, stale data, and pending items after release.

### 14.2. Checklist

- [ ] Exactly identified which data needs offline capability.
- [ ] Do not cache every request by default.
- [ ] Cache only allowlisted same-origin GETs and validated responses.
- [ ] Do not cache credentials, tokens, or private responses without an explicit protection design.
- [ ] Use Cache Storage for responses and IndexedDB for structured data/outboxes.
- [ ] Version caches and delete only caches owned by the application.
- [ ] Do not use skipWaiting()/clients.claim() if page versions are not yet compatible.
- [ ] Display freshness and pending/conflict states in the UI.
- [ ] Use stable idempotency keys for mutation retries.
- [ ] Server validates session, CSRF, authorization, and version for every mutation.
- [ ] Background Sync has a foreground/manual fallback.
- [ ] Do not treat navigator.onLine as proof the server is reachable.
- [ ] Handle quota, eviction, persist denial, and transaction failures.
- [ ] Partition data by account and clean up on logout/account switching.
- [ ] Do not assume client-side encryption or Service Workers prevent XSS.
- [ ] Verify redirects, cache updates, and multiple tabs when releasing a new worker.
- [ ] Verify via DevTools Application, Network, and the offline/online matrix.

### Remember

**Offline data requires a clear policy for storage location, freshness, access control, and synchronization.** The Service Worker orchestrates requests; Cache Storage stores responses; IndexedDB stores records and outboxes. Cache-first fits immutable assets, network-first fits data needing freshness, and stale-while-revalidate should only be used for data where stale copies remain safe and useful. Offline mutations need idempotency, retries, and server-side conflict handling. The browser can evict storage, same-origin XSS can read offline data, and logout must address both sessions and account-scoped caches/drafts/queues. Always make clear whether local data is merely saved locally or confirmed by the server.
