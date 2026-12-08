# IndexedDB: structured data storage in the browser

Web applications often need to retain data after the user reloads the page or loses connectivity. For instance, an editor might save drafts, a task management app might store a list pending synchronization, and an offline app needs to keep data and resources to continue working when the network is unavailable.

IndexedDB is an asynchronous, object-oriented database built into the browser. It stores structured records by origin and supports object stores, indexes, transactions, key-based queries, and data representable via structured clone. IndexedDB is suitable for structured application data and larger volumes than what should be stored in `localStorage`.

However, browser data can be deleted when the user clears site data, when the browser performs best-effort eviction under storage pressure, or when the browsing environment changes. IndexedDB is also not a secret vault: JavaScript capable of running in the same origin, such as XSS code, can read the data the application stores there.

This lesson focuses on IndexedDB while situating it within the Storage APIs ecosystem: Cache API, quotas, eviction, and protecting sensitive data.

## Learning objectives

After this lesson, you will be able to:

- Explain IndexedDB and choose it for structured data.
- Distinguish IndexedDB from `localStorage`, Cache API, and HTTP cache.
- Design databases, object stores, keys, indexes, and transactions.
- Create or upgrade schemas using `versionchange` transactions.
- Asynchronously read, write, delete, and iterate records.
- Handle transaction lifecycles, errors, blocked upgrades, and connection version changes.
- Estimate quotas, request persistent storage, and handle `QuotaExceededError`.
- Explain eviction and the limitations of offline storage.
- Use Cache API for suitable resources and manage cache versions.
- Recognize risks when storing tokens, personal information, or sensitive data.
- Design logout, account switching, data minimization, and secure synchronization.
- Test IndexedDB and Cache Storage using DevTools.

## 1. Browser storage and where IndexedDB fits

Browsers provide multiple storage mechanisms. They differ in data types, APIs, limits, and use cases.

| Mechanism | Suitable data | Characteristics |
|---|---|---|
| Cookies | Session identifiers and certain state sent with requests | Can be automatically sent to the server; requires appropriate Secure, HttpOnly, SameSite, and Path/Domain configuration |
| localStorage | Small configs, simple strings | Synchronous, stores strings only, easily blocks main thread on heavy operations |
| sessionStorage | Small per-tab/session state | Synchronous, typically ends when tab closes |
| IndexedDB | Structured records, offline data, sync queues | Asynchronous, transactions, indexes, and structured clone |
| Cache API | Request/Response pairs to cache, usually app shell and static assets | Explicitly managed by the application or service worker |
| Origin Private File System (OPFS) | Large files, binary data, and file operations | Private per-origin storage with file-oriented APIs |

No single mechanism fits every type of data. An offline application might use IndexedDB for records and Cache API for JavaScript, CSS, fonts, or static images. Both still belong to the origin's stored data and remain subject to quotas, eviction, or site data clearing.

### 1.1 What problems does IndexedDB solve?

IndexedDB is suitable when an application needs to:

- Store many records instead of a few configuration strings.
- Look up records by key or index.
- Write multiple changes within a single transaction.
- Work asynchronously to avoid blocking the UI.
- Store objects, arrays, Dates, Blobs, ArrayBuffers, and values supporting structured clone.
- Build offline capabilities or synchronize data when connectivity returns.

For example, a note-taking app can store each note as a record with `id`, `title`, `body`, and `updatedAt`. The app can query notes by update time instead of reading and parsing one massive JSON string in `localStorage`.

### 1.2 IndexedDB is not a database server

IndexedDB stores data in the browser. It does not replace a server database with backups, centralized access control, and multi-device synchronization.

If critical data must persist across devices or requires auditing, the server should remain the authoritative data source. IndexedDB can serve as a cache or a working copy on the device.

## 2. IndexedDB data model

IndexedDB involves several core concepts:

- **Database**: a database identified by name within an origin.
- **Object store**: a container holding records, similar to a collection or table.
- **Key**: a value identifying a record.
- **Key path**: a property on an object used as its key.
- **Index**: a secondary structure to look up records by a property.
- **Transaction**: an atomic scope for read/write operations.
- **Cursor**: a way to iterate records ordered by key or index.

High-level diagram:

~~~text
Origin: https://app.example.test
        |
        +-- Database: notes-app (version 2)
              |
              +-- Object store: notes
              |      keyPath: id
              |      indexes:
              |        - by-updatedAt
              |        - by-category
              |
              +-- Object store: syncQueue
              |      keyPath: operationId
              |
              +-- Object store: settings
                     keyPath: key
~~~

Database and object store names are scoped to an origin. Another origin cannot arbitrarily open this origin's databases under SOP.

### 2.1 Database

Open a database with `indexedDB.open(name, version)`:

~~~js
const request = indexedDB.open("notes-app", 1);
~~~

The version parameter is a positive integer. When the version is higher than the current version or the database does not yet exist, the browser fires the `upgradeneeded` event so the application can create or modify the schema.

If no version is passed, the application opens the existing database without requesting a schema upgrade.

### 2.2 Object store

An object store holds records by key. Keys can be supplied by the application or generated automatically by IndexedDB using `autoIncrement`.

Example using a key path:

~~~js
const store = db.createObjectStore("notes", {
  keyPath: "id",
  autoIncrement: true
});
~~~

With this configuration, the application can write an object without an `id` and let IndexedDB generate incrementing keys. If using a key path without `autoIncrement`, the record must contain a valid key property before writing.

Do not use `autoIncrement` as a security identifier or predictable ID for granting access to server-side resources. Keys are solely local storage keys.

### 2.3 Index

Indexes allow looking up records by a property without scanning the entire object store:

~~~js
store.createIndex("by-updatedAt", "updatedAt");
store.createIndex("by-category", "category");
~~~

An index can be marked unique:

~~~js
store.createIndex("by-email", "email", {
  unique: true
});
~~~

If a new record violates a unique index, the write operation may fail with `ConstraintError`.

Indexes consume extra space and must be updated when records change. Only create indexes for queries the application genuinely needs.

### 2.4 Keys and structured clone

IndexedDB uses the structured clone algorithm to copy data into and out of storage. Common supported types include string, number, Date, ArrayBuffer, Blob, typed arrays, arrays, and suitably structured objects.

Not every JavaScript value can be stored. For example, functions and DOM nodes are not ordinarily structured-cloneable. Store plain data and reconstruct runtime objects upon reading.

Do not store an object reference and expect in-memory mutations to automatically update the stored record. To persist changes, perform a `put()` or `add()` operation in a new transaction.

## 3. Creating a database and upgrading schemas

IndexedDB schemas are created or modified inside a `versionchange` transaction, typically via the `upgradeneeded` event.

Example creating a database and object store:

~~~js
function openNotesDatabase() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open("notes-app", 1);

    request.onupgradeneeded = event => {
      const db = event.target.result;

      if (!db.objectStoreNames.contains("notes")) {
        const notes = db.createObjectStore("notes", {
          keyPath: "id",
          autoIncrement: true
        });

        notes.createIndex("by-updatedAt", "updatedAt");
        notes.createIndex("by-category", "category");
      }
    };

    request.onsuccess = () => {
      const db = request.result;

      db.onversionchange = () => {
        db.close();
      };

      resolve(db);
    };

    request.onerror = () => {
      reject(request.error);
    };

    request.onblocked = () => {
      console.warn("Database upgrade is blocked by another connection");
    };
  });
}
~~~

`openNotesDatabase()` returns a Promise so the rest of the application can use `await`.

### 3.1 Why are versions needed?

Suppose the initial version only had the `notes` object store. Later the app needs to add `syncQueue`. You can increment the database version and create the new store:

~~~js
const request = indexedDB.open("notes-app", 2);

request.onupgradeneeded = event => {
  const db = event.target.result;

  if (!db.objectStoreNames.contains("syncQueue")) {
    db.createObjectStore("syncQueue", {
      keyPath: "operationId"
    });
  }
};
~~~

Schema modifications occur inside the `versionchange` transaction. This is where object stores are created or deleted, indexes are created, and necessary data migrations are performed.

Do not perform long network requests inside `upgradeneeded`. An upgrade transaction must complete within IndexedDB's transaction lifecycle. If a migration requires data from the server, fetch the data beforehand and then open a transaction to write.

### 3.2 Blocked and versionchange

If tab A holds an open connection to database version 1 and tab B requests opening version 2, the browser may wait for tab A to close its connection. Tab B fires the `blocked` event.

The older connection receives `versionchange`. The application should close the connection so the other tab can upgrade:

~~~js
db.onversionchange = () => {
  db.close();
  notifyUserToReload();
};
~~~

`notifyUserToReload()` is an application-defined UI function. Without closing old connections, the upgrade can stall and other tabs cannot use the new schema.

This is why multi-tab applications must manage connection lifecycles carefully.

## 4. Transactions: the unit of reading and writing

All IndexedDB operations take place within a transaction. A transaction specifies which object stores may be accessed and the operation mode.

Two common modes:

| Mode | Purpose | Example |
|---|---|---|
| `readonly` | Read records only | Look up a note, list records |
| `readwrite` | Read and modify records | Add, update, or delete notes |

A transaction is atomic: if a transaction is aborted, changes within that transaction are not partially committed.

### 4.1 Writing records

Example adding or replacing a note by key:

~~~js
function saveNote(db, note) {
  return new Promise((resolve, reject) => {
    const tx = db.transaction("notes", "readwrite");
    const store = tx.objectStore("notes");

    store.put({
      ...note,
      updatedAt: Date.now()
    });

    tx.oncomplete = () => resolve();
    tx.onabort = () => {
      reject(tx.error || new Error("Transaction aborted"));
    };
  });
}
~~~

`put()` inserts a new record or replaces an existing record with the same key. `add()` only inserts and fails if the key already exists.

Wait for transaction completion rather than just waiting for the `put()` request to succeed. An individual request can succeed while the transaction subsequently aborts due to another error.

### 4.2 Reading records

~~~js
function readNote(db, id) {
  return new Promise((resolve, reject) => {
    const tx = db.transaction("notes", "readonly");
    const request = tx.objectStore("notes").get(id);

    request.onsuccess = () => {
      resolve(request.result);
    };

    request.onerror = () => {
      reject(request.error);
    };
  });
}
~~~

If no record exists with that key, `result` is typically `undefined`.

### 4.3 Deleting records

~~~js
function deleteNote(db, id) {
  return new Promise((resolve, reject) => {
    const tx = db.transaction("notes", "readwrite");

    tx.objectStore("notes").delete(id);

    tx.oncomplete = () => resolve();
    tx.onabort = () => {
      reject(tx.error || new Error("Delete transaction aborted"));
    };
  });
}
~~~

Deleting a record does not delete indexes or related records in other stores. If the application needs to delete related data, do so within a single transaction covering all necessary object stores.

### 4.4 Do not await network requests inside a transaction

IndexedDB transactions are short-lived. When no requests remain pending and the event loop yields control, the transaction can auto-commit. Therefore, do not write code like:

~~~js
const tx = db.transaction("notes", "readwrite");
const response = await fetch("/api/notes/42");
const note = await response.json();
tx.objectStore("notes").put(note);
~~~

After `await fetch()` finishes, the transaction may already be inactive or committed. The subsequent `put()` call may throw `TransactionInactiveError`.

Fetch network data first, then open a new transaction:

~~~js
const response = await fetch("/api/notes/42");
if (!response.ok) {
  throw new Error("Cannot load note");
}

const note = await response.json();
await saveNote(db, note);
~~~

Keep transactions short and perform only IndexedDB operations within their lifetime.

### 4.5 Grouping multiple operations in one transaction

If you need to update a note and remove an item from the sync queue, use one transaction spanning both stores:

~~~js
const tx = db.transaction(
  ["notes", "syncQueue"],
  "readwrite"
);

tx.objectStore("notes").put(updatedNote);
tx.objectStore("syncQueue").delete(operationId);
~~~

Both operations commit together. If the transaction aborts, both changes are rolled back.

## 5. Querying with keys, indexes, and cursors

### 5.1 get and getAll

`get(key)` reads one record by key. `getAll()` returns multiple matching records, though it should not be used to load an entire large database into RAM.

~~~js
const tx = db.transaction("notes", "readonly");
const request = tx.objectStore("notes").getAll();
~~~

You can pass an `IDBKeyRange` to limit the key range:

~~~js
const range = IDBKeyRange.bound(10, 100);
const request = store.getAll(range);
~~~

Limit the number of records when data is large.

### 5.2 Querying through an index

~~~js
const tx = db.transaction("notes", "readonly");
const index = tx.objectStore("notes").index("by-category");
const request = index.getAll("work");
~~~

Indexes are useful for querying by `category`, `updatedAt`, or selective properties.

### 5.3 Cursors

Cursors allow iterating record by record in key or index order:

~~~js
function listNotesByDate(db) {
  return new Promise((resolve, reject) => {
    const tx = db.transaction("notes", "readonly");
    const index = tx.objectStore("notes").index("by-updatedAt");
    const results = [];

    const request = index.openCursor(null, "prev");

    request.onsuccess = event => {
      const cursor = event.target.result;

      if (!cursor) {
        resolve(results);
        return;
      }

      results.push(cursor.value);
      cursor.continue();
    };

    request.onerror = () => reject(request.error);
  });
}
~~~

Cursors are suitable when iterating large datasets record by record or processing in batches. However, do not keep a transaction open for long doing work unrelated to the database.

## 6. Error handling and data integrity

IndexedDB has several types of errors. Applications should handle errors at both the request and transaction levels.

| Error or event | Common cause | Handling |
|---|---|---|
| `QuotaExceededError` | Insufficient quota to write data | Clean up rebuildable cache data, reduce payload, and inform the user |
| `ConstraintError` | Duplicate key or unique index violation | Validate data and record creation policies |
| `DataError` | Invalid key or data | Validate before writing |
| `TransactionInactiveError` | Using a transaction after its lifetime ended | Open a new transaction and avoid awaiting network inside |
| `AbortError` | Transaction was canceled | Inspect prior cause and apply bounded retry if appropriate |
| `VersionError` | Requested opening a version lower than existing database | Synchronize application and schema versions |
| `blocked` | Older connection not closed when upgrade needed | Handle `versionchange` and prompt old tabs to close connections |

Do not swallow all errors silently. If a write fails while the UI still reports "saved", users may lose content on reload.

### 6.1 Validating data before storing

IndexedDB does not replace business validation. Check:

- Data types and size limits.
- Required fields.
- Valid enum values.
- Relationships between records.
- Schema version and data format.
- Record ownership per logged-in user.

Data read from IndexedDB must also be treated as untrusted data. Users can modify site data via DevTools or extensions; data may also be stale, corrupted, or created by a different application version.

## 7. Quota: how do browsers limit capacity?

Browser storage does not have unlimited capacity. Browsers manage quotas per origin or storage bucket depending on browser architecture and policies.

Quota depends on:

- Browser and version.
- Operating system and device storage capacity.
- Normal versus private browsing mode.
- Total storage used by the origin or storage group.
- Browser storage management policies.
- Remaining free space on the device.

Do not hardcode a universal quota number for all users. Figures in a single browser's documentation can change across versions, devices, and storage types.

### 7.1 Estimating usage and quota

The Storage Manager API provides `navigator.storage.estimate()`:

~~~js
async function inspectStorage() {
  if (!navigator.storage?.estimate) {
    return null;
  }

  const estimate = await navigator.storage.estimate();

  return {
    usage: estimate.usage,
    quota: estimate.quota,
    usageDetails: estimate.usageDetails
  };
}

inspectStorage().then(result => {
  console.log(result);
});
~~~

`usage` and `quota` are estimated values in bytes. `usageDetails` may provide a breakdown such as IndexedDB or Cache Storage in some browsers, though not all browsers return complete details.

Do not present the estimate as a guarantee that the application can write exactly `quota - usage` more bytes. These are estimated figures and can change immediately after querying.

### 7.2 Handling QuotaExceededError

A write operation may fail due to exceeding quota:

~~~js
try {
  await saveLargeDataset(db, dataset);
} catch (error) {
  if (error?.name === "QuotaExceededError") {
    await removeRebuildableCache();
    showStorageLimitMessage();
  } else {
    throw error;
  }
}
~~~

`saveLargeDataset`, `removeRebuildableCache`, and `showStorageLimitMessage` are application-defined functions.

When quota is exceeded:

1. Stop infinite retries.
2. Identify which data can be reconstructed from the server.
3. Delete old caches or expired data per policy.
4. Reduce data size or store only what is necessary.
5. Retry once if there is a clear reason.
6. If it still fails, notify the user and preserve unsynced data in the safest possible location.

Do not delete unsynced user data just to free space without a recovery policy.

## 8. Persistent storage and eviction

### 8.1 Best-effort storage

By default, most browser storage operates under a best-effort model. The browser attempts to retain data, but may delete an origin's data under disk pressure or per storage management policies.

Eviction typically affects origin data such as IndexedDB, Cache API, and related storage mechanisms. Exact deletion order and scope vary across browsers.

This means:

- IndexedDB is not a backup.
- Cache API is not a sole data store.
- Offline applications need synchronization and recovery strategies.
- Unsynced data must be prioritized for protection.
- Never promise users that data will remain permanently on the device.

### 8.2 Requesting persistent storage

An application can ask the browser whether to grant persistent storage for the origin:

~~~js
async function requestPersistentStorage() {
  if (!navigator.storage?.persist) {
    return false;
  }

  return navigator.storage.persist();
}
~~~

The result is a boolean. The browser decides whether to grant it based on heuristics and its own policies. Some browsers may automatically grant or deny it without showing an explicit prompt.

You can check the current status:

~~~js
const isPersistent = await navigator.storage.persisted();
console.log({ isPersistent });
~~~

Persistent storage helps reduce the risk of automatic browser eviction of origin data under supported conditions. It does not prevent the user from explicitly clearing site data, does not protect against device failure, and does not replace server backups.

Only request persistent storage when the application has a clear reason, such as user-created offline data that must be retained for later sync. Do not request it merely to increase quota for reloadable asset caches.

### 8.3 Eviction is not the same as application cache cleanup

There are two distinct activities:

- **Application cleanup**: the application proactively deletes old caches, expired records, or rebuildable data.
- **Browser eviction**: the browser reclaims storage data based on quota policies and disk pressure.

The application controls its own cleanup. It does not fully control when browser eviction occurs.

### 8.4 Do not assume IndexedDB survives after the user clears site data

Users can delete all origin data in browser settings. This action can remove IndexedDB, Cache Storage, `localStorage`, cookies, and related data.

If the application needs to preserve data across devices or after a browser reset, sync to the server and provide recovery mechanisms.

## 9. Cache API: storing Requests and Responses

The Cache API is part of the Cache Storage API. It allows applications to store Request/Response pairs for reuse, typically via a service worker.

Example caching the app shell:

~~~js
const CACHE_NAME = "app-shell-v3";
const APP_ASSETS = [
  "/",
  "/index.html",
  "/assets/app.css",
  "/assets/app.js"
];

async function installAppCache() {
  const cache = await caches.open(CACHE_NAME);
  await cache.addAll(APP_ASSETS);
}
~~~

A service worker can call this function in its `install` event:

~~~js
self.addEventListener("install", event => {
  event.waitUntil(installAppCache());
});
~~~

The Cache API stores Response bodies and metadata keyed by Request. Applications can use `cache.match()`, `cache.put()`, `cache.delete()`, and `caches.delete()` to manage caches.

### 9.1 Cache API differs from IndexedDB

| Characteristic | IndexedDB | Cache API |
|---|---|---|
| Model | Keyed records and object stores | Request/Response |
| Querying | Keys, indexes, ranges, cursors | Match by request and CacheQueryOptions |
| Transactions | Has transactions | No multi-item transactions like IndexedDB |
| Best suited for | Structured application data | Reusable HTTP resources |
| Expiration management | Designed by application | Designed by application |
| Quota | Part of browser storage | Shares the origin's quota ecosystem |

The Cache API is not the browser's HTTP cache. The HTTP cache is managed by the browser according to HTTP caching semantics; the Cache API is storage explicitly manipulated by the application.

An important point: the Cache API does not automatically obey HTTP caching headers such as `Cache-Control: no-store` the way the HTTP cache does. If code calls `cache.put()` to store a response, the application itself is responsible for deciding whether to store it, its lifetime, and how to delete it.

### 9.2 Cache API does not expire entries by age automatically

The Cache API does not provide a global per-entry TTL. Applications must implement their own versioning strategy or expiration metadata.

Example deleting older cache versions when a service worker activates:

~~~js
const CURRENT_CACHE = "app-shell-v3";

self.addEventListener("activate", event => {
  event.waitUntil(
    caches.keys().then(names =>
      Promise.all(
        names
          .filter(name =>
            name.startsWith("app-shell-") &&
            name !== CURRENT_CACHE
          )
          .map(name => caches.delete(name))
      )
    )
  );
});
~~~

Only delete caches owned by your application, using a distinct prefix. Do not wipe all of Cache Storage if the origin may contain caches from other modules or applications.

### 9.3 Do not arbitrarily cache sensitive data

Avoid storing responses containing:

- Personal account pages.
- Profile data, personally identifiable information.
- Financial or payment results.
- Medical content or sensitive data.
- Responses containing tokens or session secrets.
- Logged-in user-dependent data without an explicit cache policy.

The Cache API is persistent browser storage. A cached response can remain after logout or session expiration if the application fails to delete it. If caching personalized responses is mandatory, you must design account/session-scoped keys, lifetimes, invalidation, logout cleanup, and account-switching handling.

Do not rely on `Cache-Control: no-store` to prevent application code from calling the Cache API to store responses. Audit `cache.put()` and `cache.add()` logic directly.

## 10. Protecting sensitive data in IndexedDB and Cache Storage

IndexedDB and the Cache API belong to origin storage. The Same-Origin Policy prevents other origins from reading data directly, but any JavaScript permitted to execute within the origin can access the storage that the application can use.

This is a critical security point: IndexedDB is not a vault and not an XSS boundary.

### 10.1 XSS can read locally stored data

If an attacker executes JavaScript in the application's origin, that code can:

- Open the application's IndexedDB databases.
- Read records and indexes.
- Access Cache Storage.
- Read cached data within the same origin.
- Exfiltrate data if CSP and other controls do not block it.

Therefore, do not store secrets merely because they reside in IndexedDB rather than `localStorage`. Both can be read by same-origin code if XSS occurs.

### 10.2 Do not store long-lived access tokens or refresh tokens in IndexedDB

If tokens are stored in IndexedDB, XSS scripts can read and exfiltrate them. Prefer authentication architectures using session cookies configured with appropriate `HttpOnly`, `Secure`, and `SameSite` attributes, combined with CSRF protection and server-side controls.

Not every system uses cookie sessions, so if client-side token storage is unavoidable, evaluate short lifetimes, narrow scopes, rotation, revocation, and XSS impact. Encrypting tokens with a key accessible to same-origin JavaScript does not solve an XSS scenario running in that same context.

### 10.3 Client-side encryption has limitations

The Web Crypto API can encrypt data before storing it. This helps in certain protection models when the device or storage copy is accessed outside the application, provided keys are managed properly.

If the decryption key is stored in IndexedDB or directly retrievable from the JavaScript runtime, XSS can retrieve the key or call the decryption API. Do not claim that client-side encryption automatically protects data from XSS.

Even when using a `CryptoKey` with `extractable: false`, this property only prevents exporting the raw key material via export APIs. If same-origin malicious code can obtain the key handle or invoke the encryption/decryption flow on behalf of the app, it can still use the key without reading the key bytes. Therefore, non-extractable keys do not independently create an XSS boundary.

For sensitive data, define the threat model:

- Protecting against other users on the same device?
- Protecting data copies on disk?
- Protecting when a device is lost?
- Protecting against malicious same-origin code?
- Protecting data when the user logs out?

Each goal requires a different solution. OS disk encryption, browser profile protection, server-side authorization, and XSS prevention serve distinct roles.

### 10.4 Data minimization

Only store fields needed for offline functionality or user experience. For example:

- Store drafts needing sync rather than the entire account profile.
- Store IDs and necessary metadata instead of authentication tokens.
- Do not retain sensitive data longer than needed.
- Do not log sensitive data to the console.
- Avoid caching personal responses without explicit lifetimes.

Data that is not stored cannot leak from that storage.

## 11. Logout and account switching

Applications supporting multiple accounts on the same browser profile must have a clear policy for local data.

When a user logs out, decide:

- Delete sensitive data of the current account?
- Retain unsynced drafts and prompt the user?
- Delete cached responses containing personal data?
- Keep the app shell and static assets?
- When another account logs in, could old data become visible?

### 11.1 Namespace data by account

Keys or an `accountId` field can be used to partition data by user. However, this is only data organization, not an authorization boundary. The server must still verify permissions when syncing or retrieving data.

Do not trust an `accountId` retrieved from IndexedDB as proof that the user is authorized to read that record.

### 11.2 Cleaning up data on logout

An application can delete sensitive records in IndexedDB via transactions and remove account-specific caches:

~~~js
async function clearPrivateClientData(db, privateCacheName) {
  await new Promise((resolve, reject) => {
    const tx = db.transaction(
      ["privateRecords", "syncQueue"],
      "readwrite"
    );

    tx.objectStore("privateRecords").clear();
    tx.objectStore("syncQueue").clear();

    tx.oncomplete = resolve;
    tx.onabort = () => {
      reject(tx.error || new Error("Logout cleanup aborted"));
    };
  });

  await caches.delete(privateCacheName);
}
~~~

This is an illustrative example. Only delete stores and caches owned by the application. If unsynced offline operations must be preserved, do not clear the queue without a business decision or data preservation mechanism.

### 11.3 Deleting a database

You can request database deletion with `indexedDB.deleteDatabase(name)`:

~~~js
function deleteNotesDatabase() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.deleteDatabase("notes-app");

    request.onsuccess = () => resolve();
    request.onerror = () => reject(request.error);
    request.onblocked = () => {
      console.warn("Close other tabs before deleting the database");
    };
  });
}
~~~

Other tabs holding the database open can block the deletion. Close connections upon receiving `versionchange` and coordinate across tabs.

Deleting records or databases does not guarantee physical secure erasure on SSDs or devices. The browser manages internal storage; web applications cannot control hardware-level physical erasure.

## 12. Offline-first and data synchronization

IndexedDB is often used as a local working copy for offline applications.

A simple model:

~~~text
User edits data
        |
        v
Write to IndexedDB
        |
        v
Enqueue operation into syncQueue
        |
        v
Network available?
   |          |
  No         Yes
   |          |
Keep queue    Send request to server
              |
              v
        Server authenticates and saves
              |
              v
        Delete synced operation
~~~

### 12.1 Write locally first, sync later

Applications can write changes to IndexedDB so the UI responds immediately. Afterward, a worker or the app syncs the queue when online.

Each operation should have an idempotency key or unique ID so the server can handle retries without creating duplicate records. Do not trust local data as valid solely because the transaction committed.

### 12.2 Handling conflicts

If the same record is edited on two devices, the application needs a conflict resolution policy:

- Last-write-wins based on server timestamps.
- Version or revision numbers.
- Field-level merging.
- Keeping conflict copies for the user to choose.
- Custom business rules.

Client timestamps can be inaccurate or tampered with. For critical data, the server should determine ordering or validate versions.

### 12.3 Unsynced data and eviction

If browser eviction deletes IndexedDB before the queue syncs, users can lose local changes. Therefore:

- Sync promptly when connectivity is available.
- Display "unsynced" status indicators.
- Implement bounded retries with backoff.
- Consider persistent storage when user-created offline data has high value.
- Do not promise offline data is kept forever.
- For critical data, provide backup or export mechanisms.

## 13. Safely managing the Cache API in a service worker

Service workers typically use the Cache API to serve the app shell and rebuildable assets.

Example cache-first strategy for static assets:

~~~js
const STATIC_CACHE = "static-v4";

self.addEventListener("fetch", event => {
  const request = event.request;
  const url = new URL(request.url);

  if (
    request.method !== "GET" ||
    url.origin !== self.location.origin ||
    !url.pathname.startsWith("/assets/")
  ) {
    return;
  }

  event.respondWith((async () => {
    const cache = await caches.open(STATIC_CACHE);
    const cached = await cache.match(request);

    if (cached) {
      return cached;
    }

    const response = await fetch(request);

    if (response.ok && response.type === "basic") {
      await cache.put(request, response.clone());
    }

    return response;
  })());
});
~~~

This example caches only same-origin GET requests under `/assets/`. This is a simple allowlist for static assets; real applications must consider query strings, content versioning, response headers, network errors, and update strategies.

Do not apply the same cache-first strategy to account endpoints or APIs containing personal data.

### 13.1 Choosing a strategy by data type

| Request type | Suggested strategy | Notes |
|---|---|---|
| App shell, versioned CSS, JS | Cache-first or precache | Rebuildable from server |
| Static images, fonts | Cache-first with versioning/cleanup | Limit storage size |
| Public, infrequently changing APIs | Stale-while-revalidate or network-first | Set lifetimes and invalidation |
| Personal account APIs | Usually network-first or no cache | Avoid stale data leaking across account switches |
| Tokens, session secrets | Do not store in Cache API | Use appropriate authentication mechanisms |
| User-created offline data | IndexedDB + sync queue | Have backups and eviction policies |

### 13.2 Opaque responses

Cross-origin no-CORS requests can return opaque responses. Applications cannot read the status, headers, or body of an opaque response through normal means. Caching opaque responses can consume quota without allowing the app to inspect the content.

Only cache opaque responses when the source and use case have been evaluated. Prefer inspectable CORS responses when you need to verify status, content type, and response properties.

## 14. Common misconceptions

### 14.1 Thinking IndexedDB is encrypted because it resides in the browser

IndexedDB offers no API-level application encryption guarantees. Data protection depends on the OS, profile, device, and threat model.

### 14.2 Thinking IndexedDB data cannot be read by XSS

Same-origin JavaScript can open databases and read records. Minimize sensitive data and prevent XSS using CSP, Trusted Types, output encoding, and safe DOM APIs.

### 14.3 Thinking transactions can wait indefinitely

Transactions are short-lived. Waiting on network requests or long tasks can make transactions inactive or auto-commit. Separate network work and database work into distinct steps.

### 14.4 Thinking quota is a fixed number

Quotas vary by browser, device, and available space. Use the Storage Manager API to estimate and handle write failures.

### 14.5 Thinking persist() prevents users from deleting data

Persistent storage only affects automatic browser eviction within supported browser limits. Users can still clear site data, and devices can still fail.

### 14.6 Thinking the Cache API automatically respects Cache-Control

The Cache API is explicit application storage and does not automatically enforce HTTP caching headers like the HTTP cache does. Code must decide whether to store a response.

### 14.7 Thinking logout automatically clears Cache Storage

Logout does not automatically clear IndexedDB or the Cache API. Applications must clean up data they own according to account policies.

### 14.8 Thinking deleting a database is secure erase

The database deletion API does not guarantee physical overwriting of storage blocks. Never promise hardware-level secure erasure from JavaScript.

## 15. Practice exercises

Perform these on an HTTPS website or localhost you control. Use mock data; do not store real tokens or personal information.

### Exercise 1: Create a database and object store

Create database `notes-lab`, object store `notes` with `keyPath: "id"`, `autoIncrement`, and index `by-updatedAt`. Add three records, read by key, and iterate via the index.

### Exercise 2: Upgrade schema

Open database version 2 and add object store `syncQueue`. Open two tabs, keep a connection open in the first tab, and attempt the upgrade in the second tab. Observe `blocked` and `versionchange`; close the old connection to finish.

### Exercise 3: Transactions and rollback

Create a transaction writing to two object stores. Intentionally trigger a unique constraint error in one request. Observe the transaction abort and verify prior changes were not partially committed.

### Exercise 4: Quota and persistent storage

Call `navigator.storage.estimate()` to record usage/quota. Call `navigator.storage.persist()` and `navigator.storage.persisted()`. Compare results in a normal profile and a private profile if supported by the browser.

Do not generate unbounded large data to fill up the disk. Use small lab data and clean up after testing.

### Exercise 5: Cache API and version cleanup

Create two cache versions `static-v1` and `static-v2`. Store some mock assets, then write an `activate` handler that deletes only old caches matching the prefix owned by your application.

### Exercise 6: Inspecting sensitive data

Store a mock record containing a fake access token and observe readability from the same-origin Console. Delete the record, then redesign the schema to store only non-sensitive data needed for offline use. Explain why encrypting with a key available in JavaScript does not protect against XSS.

### Exercise 7: Logout and account switching

Create two mock accounts. Cache a personal response for account A, then log out and log into account B. Verify A's data does not appear in B's UI or cache lookups. Retain the static app shell if needed.

## 16. Review checklist for IndexedDB and browser storage

- [ ] Chosen IndexedDB for structured data and Cache API for appropriate Request/Response pairs.
- [ ] Schema has clear versioning and migrations.
- [ ] Object stores and indexes are created only for queries actually needed.
- [ ] Transactions are short-lived, without awaiting network inside transactions.
- [ ] Wait for transaction `complete` before reporting save success.
- [ ] Handle `blocked`, `versionchange`, `QuotaExceededError`, and `abort`.
- [ ] Do not hardcode quotas or promise permanent data retention.
- [ ] Use `navigator.storage.estimate()` when storage monitoring is needed.
- [ ] Only request `navigator.storage.persist()` when there is a clear justification.
- [ ] Have eviction, cleanup, and unsynced data synchronization strategies.
- [ ] Cache API only stores allowlisted sources and responses.
- [ ] Have versioning and cleanup for old caches.
- [ ] Do not rely on `Cache-Control` to stop Cache API code from storing responses.
- [ ] Do not store access tokens, refresh tokens, or long-lived secrets in IndexedDB/Cache Storage.
- [ ] Local data is assumed readable by same-origin XSS.
- [ ] Have data minimization, retention, and cleanup on logout/account switch.
- [ ] Server still handles authentication, authorization, and remains the authoritative data source.
- [ ] Have backup or export for non-rebuildable user data.
- [ ] Tested across target browsers and browsing modes.

## 17. Self-check questions

**1. What kind of data is IndexedDB suitable for?**

Structured data, multiple records, querying by key/index, and asynchronous transactional operations.

**2. What is an object store?**

A container storing records in a database, where each record is identified by a key.

**3. What is a versionchange transaction used for?**

Used when creating a database or upgrading its schema, such as adding object stores or indexes.

**4. Why should you not await fetch inside a transaction?**

Because transactions have a short lifecycle and may become inactive or commit when no IndexedDB requests remain pending.

**5. How do `get()` and `put()` differ?**

`get()` reads a record by key; `put()` inserts or replaces a record with the corresponding key.

**6. What does `navigator.storage.estimate()` provide?**

Provides estimated current usage and quota for the origin's storage; it is not a guarantee of remaining free space.

**7. Does `persist()` prevent users from deleting data?**

No. It only requests persistent storage mode to reduce the chance of automatic browser eviction within supported browser rules.

**8. How does the Cache API differ from the HTTP cache?**

The Cache API is explicit storage managed by the application via `CacheStorage`; the HTTP cache is managed by the browser according to HTTP caching semantics.

**9. Why should long-lived tokens not be stored in IndexedDB?**

Same-origin JavaScript, including XSS code, can read and exfiltrate the tokens. IndexedDB is not an XSS-resistant vault.

**10. What must logout do with browser storage?**

Clean up private data and account-owned caches per application policy, handle unsynced data, and ensure another account cannot see stale data.

## Key takeaways

IndexedDB is an asynchronous database for structured records; the Cache API stores Request/Response pairs to serve suitable resources. Both share browser storage quotas and can be evicted or cleared by users. Design short schemas and transactions, monitor capacity, sync critical data, cache only necessary resources, and treat all local data as readable by same-origin JavaScript. Never store long-lived secrets in client storage simply because a storage API seems convenient.

## References

- [MDN: IndexedDB API](https://developer.mozilla.org/en-US/docs/Web/API/IndexedDB_API)
- [MDN: Using IndexedDB](https://developer.mozilla.org/en-US/docs/Web/API/IndexedDB_API/Using_IndexedDB)
- [MDN: Storage API](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API)
- [MDN: Storage quotas and eviction criteria](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API/Storage_quotas_and_eviction_criteria)
- [MDN: Cache API](https://developer.mozilla.org/en-US/docs/Web/API/Cache)
- [MDN: CacheStorage](https://developer.mozilla.org/en-US/docs/Web/API/CacheStorage)
- [W3C: Indexed Database API](https://w3c.github.io/IndexedDB/)
