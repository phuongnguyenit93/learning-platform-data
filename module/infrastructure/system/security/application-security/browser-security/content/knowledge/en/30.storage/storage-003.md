# sessionStorage: temporary data storage by origin and tab session

**Chapter:** Storage  
**Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, security headers, and verifying real-world behavior.

`sessionStorage` is a Web Storage API that allows a document to store string key–value pairs scoped to **an origin and the page session of a top-level browsing context**. In typical usage, data is preserved when the user reloads or navigates within the same tab, but is not shared as a common store across independent tabs. When the tab or window closes, the page session typically ends and the corresponding data is discarded.

`sessionStorage` is suitable for temporary UI flow state, such as the current step of a wizard, active filters, unsent form state, or a non-sensitive correlation ID. It is not a secret store, not a server-side login session, and does not create a separate security boundary against same-origin JavaScript. If the application has XSS, malicious script running in that origin can read or modify data in `sessionStorage`.

This lesson focuses on the usage, lifecycle, and isolation boundaries of `sessionStorage`, while contrasting it with IndexedDB. A key distinction to make clear: `sessionStorage` is a synchronous API that only stores strings and has no transactions or structured clone; IndexedDB is an asynchronous data store supporting transactions and structured clone for structured data.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain how `sessionStorage` is partitioned by origin and top-level browsing context.
2. Distinguish the lifecycle of `sessionStorage` from `localStorage`, cookies, and IndexedDB.
3. Properly use `getItem`, `setItem`, `removeItem`, `clear`, `key`, and `length`.
4. Handle structured data using JSON without confusing it with structured clone.
5. Explain behavior when opening a new tab with an opener, reloading, navigating, and closing tabs.
6. Understand the `storage` event and its synchronization scope across documents.
7. Identify `SecurityError`, quotas, malformed data, and situations where storage is unavailable.
8. Evaluate risks of XSS, sensitive data, session fixation, and client-side data tampering.
9. Distinguish transactions, structured clone, and isolation in IndexedDB from `sessionStorage` mechanisms.
10. Test storage behavior using DevTools, browser tests, and multi-tab/iframe scenarios.

## 2. What scope does sessionStorage operate in?

### 2.1. Origin and page session

A `sessionStorage` storage area is bound to:

- **Origin:** consisting of scheme, host, and port. For example, `https://app.example.test` differs from `http://app.example.test` and differs from `https://app.example.test:8443`.
- **Top-level browsing context:** typically corresponding to the tab or window displaying the page.
- **Page session:** the lifetime of that tab/window. Reloading and navigating within the same tab typically preserves the page session.

Therefore, the same origin opened in two independent tabs typically has two separate `sessionStorage` areas. Changes in tab A do not automatically appear in tab B.

A same-origin page embedded in an iframe inside tab A can access the storage area belonging to that origin within tab A's page session. If there are multiple same-origin iframes in the same top-level browsing context, they can share the same session storage area for that origin. This rule remains constrained by the same-origin policy and browser partitioning mechanisms.

A cross-origin iframe has a storage area bound to its own origin within that browsing context; it cannot read the parent page's storage area. If the browser enforces third-party storage partitioning, storage scope may also be restricted by top-level site.

### 2.2. Partitioning diagram

```mermaid
flowchart TD
  A["Browser"] --> B["Tab A: top-level browsing context"]
  A --> C["Tab B: top-level browsing context"]
  B --> D["Origin https://app.example.test"]
  D --> E["sessionStorage area A"]
  D --> F["Same-origin iframe in Tab A"]
  F --> E
  C --> G["Origin https://app.example.test"]
  G --> H["sessionStorage area B"]
  E -. "Not directly shared" .-> H
```

Two tabs with the same URL can still have different session storage. The origin defines the boundary by website; the top-level browsing context defines the separate page session.

### 2.3. Quick comparison with localStorage and cookies

| Mechanism | Primary sharing scope | Lifecycle | Automatically sent with HTTP requests? |
| --- | --- | --- | --- |
| `sessionStorage` | Origin + top-level browsing context/page session | Typically ends when tab/window closes | No |
| `localStorage` | Origin, shared across tabs in the same storage partition | Persists long-term until deleted/evicted | No |
| Cookie | Domain/path and cookie attributes; browser applies SameSite/partitioning | Per expiry/session policy | Yes, if matching URL and attributes |
| IndexedDB | Origin and browser storage partition/context | Persists longer, until deleted/evicted | No |

Do not use this table to infer that storage is a strong security boundary. Web storage APIs remain affected by origin, browser profiles, private browsing, storage partitioning, quotas, and user policies.

### 2.4. When is data preserved or separated?

| Action | Typical behavior |
| --- | --- |
| Reload same tab | Preserves data |
| Navigate to same-origin route in same tab | Preserves data |
| Navigate to another origin and return in same tab | Previous origin's storage area usually remains in the page session |
| Open that origin in an independent tab | Separate storage area |
| Open new same-origin tab with opener | New tab may be initialized with an initial copy of opener's sessionStorage; afterward the two tabs are independent |
| Close tab/window | Page session ends; data is typically deleted |
| Browser restores session after crash/restart | Restoration behavior depends on browser; do not rely on it as durable storage |

When a new same-origin tab is created with an opener, the browser may initialize the new tab's session storage area with a copy of the data at the time of opening. Subsequent changes do not synchronize between the two tabs. `rel="noopener"` or `window.open` with `noopener` removes the opener relationship and avoids this initial copying mechanism according to browser behavior.


## 3. API and safe operations

### 3.1. Reading and writing key–value pairs

`sessionStorage` provides a `Storage` object with the following operations:

| API | Effect |
| --- | --- |
| `setItem(key, value)` | Writes a value for a key |
| `getItem(key)` | Reads a value; returns `null` if the key does not exist |
| `removeItem(key)` | Deletes a key |
| `clear()` | Deletes all keys in the current storage area |
| `key(index)` | Gets the key at position index; returns `null` if none |
| `length` | Number of keys currently stored |

Example:

```javascript
sessionStorage.setItem("checkout.step", "shipping");

const currentStep = sessionStorage.getItem("checkout.step");
console.log(currentStep); // "shipping"

sessionStorage.removeItem("checkout.step");
```

Use the methods instead of property access such as `sessionStorage.foo`. Property access can collide with built-in method/property names and make code harder to control. `setItem` and `getItem` clearly express storage operations and handle dynamic keys more easily.

You can iterate keys using `key(index)` combined with `length`, but should not rely on key order as a business ordering. If ordering is needed, store it as separate data.

### 3.2. Storage only stores strings

Web Storage stores keys and values as strings. If an object is passed directly:

```javascript
sessionStorage.setItem("profile", { name: "An" });
console.log(sessionStorage.getItem("profile")); // "[object Object]"
```

The object is converted to a string according to standard conversion rules, not cloned as an object. For simple JSON-structured data, serialize before writing and parse when reading:

```javascript
const draft = {
  step: 2,
  shippingMethod: "express",
  giftWrap: false
};

sessionStorage.setItem("checkout.draft.v1", JSON.stringify(draft));

const raw = sessionStorage.getItem("checkout.draft.v1");
const restored = raw === null ? null : JSON.parse(raw);
```

JSON is a text format, not structured clone. JSON does not preserve many data types such as `Date`, `Map`, `Set`, `undefined`, `BigInt`, or objects with circular references. `JSON.stringify` can fail on circular structures or BigInt; `JSON.parse` can throw `SyntaxError` if data is corrupted.

### 3.3. Parse data with validation

Storage data may be stale, edited in DevTools, or written by another application version. Do not parse and immediately trust the shape:

```javascript
function readCheckoutDraft() {
  const raw = sessionStorage.getItem("checkout.draft.v1");
  if (raw === null) return null;

  try {
    const value = JSON.parse(raw);

    if (
      value === null ||
      typeof value !== "object" ||
      !Number.isInteger(value.step) ||
      value.step < 0 ||
      value.step > 5 ||
      typeof value.shippingMethod !== "string"
    ) {
      return null;
    }

    return {
      step: value.step,
      shippingMethod: value.shippingMethod,
      giftWrap: value.giftWrap === true
    };
  } catch {
    return null;
  }
}
```

This example only illustrates structural validation. The server must still re-verify all data affecting prices, permissions, inventory, recipients, payments, or business state. Values stored by the browser are not trustworthy evidence.

### 3.4. Namespacing and versioning keys

Large applications may share an origin across multiple routes or micro-frontends. Use clear prefixes and versions:

- `app.checkout.draft.v1`
- `app.search.filters.v2`
- `app.onboarding.step.v1`

Do not call `clear()` if you only want to delete data for one feature; it deletes every key in the current storage area, potentially affecting other modules sharing the same origin and tab. Use `removeItem` for specific keys or iterate keys matching an agreed namespace.

When schemas change, bump the version or write validated migrations. If the data version is unrecognized, safely discard the old draft and ask the user to re-enter it when necessary.

### 3.5. Storage access can fail

Do not assume reading `window.sessionStorage` always succeeds. The browser can throw `SecurityError` when the origin is invalid/opaque or when browser policies disallow storage. Common examples are documents in a sandboxed iframe without `allow-same-origin` or certain storage-restricted environments.

Quotas can be limited; `setItem` can throw `QuotaExceededError`. Large data also causes synchronous operations to block the main thread. Use a wrapper with error handling:

```javascript
function safeWriteSessionValue(key, value) {
  try {
    window.sessionStorage.setItem(key, value);
    return true;
  } catch (error) {
    if (
      error instanceof DOMException &&
      (error.name === "QuotaExceededError" || error.name === "SecurityError")
    ) {
      return false;
    }
    throw error;
  }
}
```

If you retrieve the storage object outside the try block, errors accessing the getter can occur before the wrapper handles them. For code needing to run in restricted environments, retrieve the object inside the try block and provide an appropriate UI fallback:

```javascript
function getSessionStorageSafely() {
  try {
    return window.sessionStorage;
  } catch {
    return null;
  }
}
```

Do not fall back to writing sensitive data elsewhere just because session storage is unavailable. Determine whether the feature can continue without saving the draft or needs to inform the user.


## 4. Storage events and synchronization within the same page session

When a document modifies `sessionStorage`, the browser can dispatch a `storage` event to other documents sharing the same storage area. The event is not dispatched back to the window that performed the change.

For `sessionStorage`, the event delivery scope is same-origin browsing contexts within the same top-level browsing context, such as a same-origin iframe. The event is not dispatched to other independent tabs the way `localStorage` typically synchronizes across tabs.

Example:

```javascript
window.addEventListener("storage", event => {
  console.log("Changed key:", event.key);
  console.log("Old value:", event.oldValue);
  console.log("New value:", event.newValue);
  console.log("Changed document:", event.url);
});
```

Commonly used fields:

- `key`: the changed key; `null` when `clear()` is called.
- `oldValue`: the value before the change; `null` when a new key is created.
- `newValue`: the new value; `null` when the key is deleted or storage is cleared.
- `url`: URL of the document that made the change.
- `storageArea`: the storage area associated with the event.

Do not use this event as a general-purpose message bus. It only reflects storage changes within the scope shared by the browser; there is no cross-tab synchronization guarantee for `sessionStorage`. If independent tabs need to communicate, consider BroadcastChannel or server-side mechanisms with proper message validation and lifecycle handling.

## 5. Security boundaries and data isolation

### 5.1. Same-origin is the access boundary

JavaScript can only access a storage area when the document has a matching origin. A page on `https://attacker.example` cannot directly read `sessionStorage` of `https://app.example` merely by knowing the URL or key name.

However, any script running in the application's origin — including third-party scripts loaded onto the page, scripts injected via XSS, or compromised dependencies — can access that origin's storage area. `sessionStorage` does not create separate sandboxes among same-origin scripts.

### 5.2. XSS can read and modify data

If an attacker executes JavaScript in the application's origin, they can read data:

```javascript
const draft = sessionStorage.getItem("checkout.draft.v1");
```

They can also overwrite or delete data:

```javascript
sessionStorage.setItem("checkout.step", "payment");
sessionStorage.removeItem("app.profile.cache.v1");
```

Therefore:

- Do not store passwords, long-lived access tokens, refresh tokens, recovery codes, or sensitive payment data.
- Do not treat storage data as trusted; users can edit it via DevTools or scripts.
- Encode/validate data when rendering; data read from storage can still contain XSS payloads.
- Defend against XSS with output encoding, safe DOM APIs, CSP, and Trusted Types where appropriate.
- Use the server to authenticate and authorize all business operations.

### 5.3. sessionStorage is not automatically sent with requests

Unlike cookies, data in `sessionStorage` is not automatically attached by the browser to HTTP requests. The application only sends it if JavaScript explicitly reads it and places it into a URL, body, or header.

This means `sessionStorage` does not exhibit the same ambient credential behavior as cookies and does not automatically create a request-attached CSRF vector. However, if the application stores a CSRF token there and JavaScript attaches it manually, same-origin XSS can still read the token and make requests on behalf of the user. Design CSRF defenses according to the application's actual authentication mechanism.

### 5.4. Do not use client storage as a source of truth

For example, if a page stores product prices or user roles in `sessionStorage`, an attacker can modify the values before the next operation proceeds. The server must retrieve prices and permissions from trusted server-side data and re-verify them when receiving requests.

Storage is appropriate for holding UI state or temporary drafts. It does not replace databases, server sessions, business transactions, or audit logs.

### 5.5. Deleting data is not secure erase

`removeItem` and `clear()` remove keys from the storage area visible to the application. They do not guarantee physical overwriting across every copy, cache, backup, or browser profile recovery state. Therefore, do not store data where policy requires absolute secure erasure.

On logout, delete application keys and revoke the server-side session as designed. Do not rely solely on closing the tab to revoke account access.

### 5.6. Sandboxes and storage partitioning

An iframe with `sandbox` but without `allow-same-origin` typically has an opaque origin; accessing Web Storage may throw `SecurityError`. If a widget needs storage, grant minimal sandbox permissions and evaluate the risks of preserving the real origin.

Modern browsers may also partition storage in third-party contexts by top-level site to limit tracking. Therefore, do not assume a third-party iframe can use a single shared storage area across multiple websites. Partitioning behavior, access permissions, and exceptions are browser-dependent. Test on target browsers/versions and do not use third-party storage as a reliable data-sharing channel.

## 6. sessionStorage and IndexedDB: transactions, structured clone, isolation

Tasks involving browser storage often mention IndexedDB, transactions, and structured clone. These are important concepts, though they do not belong to the `sessionStorage` API.

| Property | sessionStorage | IndexedDB |
| --- | --- | --- |
| Data type | String key–value | Object stores with structured-cloned data |
| API | Synchronous | Asynchronous, based on requests/events and Promise wrappers |
| Transactions | No transaction API | Supports readonly/readwrite/versionchange transactions |
| Complex data | Manual serialization, usually JSON | Structured clone supports many data types |
| Querying | Read by key, iterate keys | Keys, indexes, and cursors |
| Best suited for | Temporary per-tab UI state | Large/structured data needing more durable storage |
| Isolation scope | Origin + top-level browsing context | Origin and storage partition/context per browser |

### 6.1. What is an IndexedDB transaction?

A transaction groups multiple read/write operations across one or more object stores. The main modes are:

- `readonly`: reads data without modifying it.
- `readwrite`: reads and writes data.
- `versionchange`: modifies the database schema, such as creating object stores or indexes inside `onupgradeneeded`.

Transactions are atomic: if a transaction commits, its changes are applied; if it aborts, its changes are rolled back. This prevents half-written states when multiple operations must succeed together.

Example:

```javascript
const transaction = db.transaction(
  ["drafts", "metadata"],
  "readwrite"
);

const drafts = transaction.objectStore("drafts");
const metadata = transaction.objectStore("metadata");

drafts.put({
  id: "checkout-1",
  step: 3,
  updatedAt: new Date()
});

metadata.put({
  key: "last-draft",
  value: "checkout-1"
});

transaction.oncomplete = () => {
  console.log("Both writes committed");
};

transaction.onabort = () => {
  console.error("Transaction aborted");
};

transaction.onerror = () => {
  console.error("Transaction error");
};
```

Both operations are inside the same transaction. If the transaction aborts, neither change is committed. This is a guarantee that `sessionStorage` does not provide across a sequence of multiple keys.

### 6.2. Transactions must be short-lived and bound to IndexedDB requests

IndexedDB transactions have a browser-managed lifecycle. When no requests remain pending and the event loop leaves the related callbacks, the transaction may become inactive/auto-commit. Do not hold a transaction open while waiting on the network or an unrelated Promise.

Anti-pattern example:

```javascript
const tx = db.transaction(["drafts"], "readwrite");
const store = tx.objectStore("drafts");

const response = await fetch("/api/validate");
const result = await response.json();

store.put(result);
```

While awaiting the network, the transaction may already have become inactive or committed. Perform network requests first, then open a new transaction to write:

```javascript
const response = await fetch("/api/validate");
const result = await response.json();

const tx = db.transaction(["drafts"], "readwrite");
tx.objectStore("drafts").put(result);
```

If multiple dependent steps are needed, structure them as IndexedDB requests within the same transaction and handle them inside request callbacks/events; do not use a transaction as a long-lived lock spanning an entire application workflow.

### 6.3. Structured clone differs from JSON serialization

IndexedDB uses the structured clone algorithm to copy data into the database. It supports many types that JSON cannot represent directly, such as `Date`, `Map`, `Set`, `ArrayBuffer`, typed arrays, `Blob`, and certain supported platform objects.

Structured clone cannot serialize everything. Functions, DOM nodes, and symbols cannot normally be cloned; prototype chains and custom class behavior are not preserved as live instances. Store plain data, validate types, and design clear schemas.

`sessionStorage` does not use structured clone. Passing an object to `setItem` converts the object to a string; storing structured data requires serialization, usually JSON, while accepting JSON's limitations.

### 6.4. IndexedDB isolation does not create an XSS boundary

IndexedDB is also partitioned by origin and may be subject to browser storage partitioning. Same-origin scripts can open databases and read/write object stores with that origin's privileges. If XSS runs in the application, IndexedDB data can also be accessed.

Transactions ensure data consistency across operations; they do not authenticate users and do not stop malicious same-origin scripts. Separating data by object store or database name also does not create separate security principals.


### 6.5. Opening a database and writing with transactions

Minimal example for schema version 1:

```javascript
function openCheckoutDatabase() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open("checkout-db", 1);

    request.onupgradeneeded = () => {
      const db = request.result;

      if (!db.objectStoreNames.contains("drafts")) {
        const store = db.createObjectStore("drafts", {
          keyPath: "id"
        });
        store.createIndex("updatedAt", "updatedAt");
      }
    };

    request.onsuccess = () => {
      const db = request.result;
      db.onversionchange = () => db.close();
      resolve(db);
    };

    request.onerror = () => reject(request.error);
    request.onblocked = () => {
      console.warn("Close older tabs using the previous database version");
    };
  });
}

function saveDraft(db, draft) {
  return new Promise((resolve, reject) => {
    const transaction = db.transaction(["drafts"], "readwrite");
    const record = {
      ...draft,
      updatedAt: new Date()
    };

    transaction.objectStore("drafts").put(record);
    transaction.oncomplete = () => resolve();
    transaction.onabort = () => {
      reject(transaction.error || new Error("Transaction aborted"));
    };
  });
}
```

Opening a database and updating schemas are asynchronous operations. `onupgradeneeded` runs when creating the database or bumping the version; this is where object stores and indexes are created. When a new version requires an upgrade, older tabs holding open connections can cause the request to become blocked. Close the connection upon receiving `versionchange` so another tab can upgrade the schema.

Each time you write a draft, open a new transaction, enqueue requests, and wait for `transaction.oncomplete` to know the commit succeeded. Do not treat calling `put` as proof that data has committed. If you need to know a record was durably saved, handle transaction completion and related errors.

### 6.6. Transaction scope and isolation

A transaction covers only the object stores listed when creating the transaction. Concurrent `readwrite` transactions on the same object store are coordinated by the browser to prevent concurrent writes from corrupting consistency. `readonly` transactions can run in parallel depending on the browser and scope. Do not use transactions as a global lock across all databases or as an access control mechanism.

An operation with multiple interdependent writes should be placed in the same transaction if they must succeed or fail together. Splitting them across multiple transactions risks leaving partial state if a later step fails.


## 7. Lab: observing sessionStorage across tabs, opener, and iframe

The lab uses an HTML file served over local HTTP. Use the same URL and origin for pages in the lab, such as `http://localhost:8080/session-storage-lab.html`. Do not open the file with `file://` because origin handling for file URLs is unsuitable for testing web storage boundaries.

The lab demonstrates four behaviors:

1. Reloading the same tab preserves data.
2. A new tab opened via `window.open` with an opener may receive an initial copy of session storage.
3. The two tabs subsequently operate independently without synchronizing changes.
4. A same-origin iframe in the current tab shares the storage area and receives `storage` events when the iframe modifies data.

### 7.1. Create the HTML file

Create `session-storage-lab.html` in the static directory of a local server:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>sessionStorage lab</title>
  <style>
    body { font: 16px system-ui, sans-serif; margin: 2rem; }
    section { border: 1px solid #aaa; padding: 1rem; margin: 1rem 0; }
    button { margin: .25rem; padding: .5rem; }
    pre { white-space: pre-wrap; background: #f4f4f4; padding: .75rem; }
    iframe { width: 100%; height: 180px; border: 1px solid #888; }
  </style>
</head>
<body>
  <h1>sessionStorage lab</h1>

  <section id="parent-ui">
    <h2>Parent tab</h2>
    <p>Current value: <strong id="parent-value"></strong></p>
    <button id="parent-write">Write from parent</button>
    <button id="open-copy">Open child with opener</button>
    <button id="open-noopener">Open child with noopener</button>
    <h3>Same-origin iframe</h3>
    <iframe title="Same-origin session storage frame" src="?role=frame"></iframe>
    <h3>Parent event log</h3>
    <pre id="parent-log"></pre>
  </section>

  <section id="child-ui" hidden>
    <h2>New tab</h2>
    <p>Initial value: <strong id="child-value"></strong></p>
    <button id="child-write">Write from child tab</button>
    <h3>Child event log</h3>
    <pre id="child-log"></pre>
  </section>

  <section id="frame-ui" hidden>
    <h2>Same-origin iframe</h2>
    <p>Current value: <strong id="frame-value"></strong></p>
    <button id="frame-write">Write from iframe</button>
    <h3>Iframe event log</h3>
    <pre id="frame-log"></pre>
  </section>

  <script>
    const role = new URLSearchParams(location.search).get("role") || "parent";
    const key = "lab.session.value";

    function logTo(elementId, message) {
      const element = document.getElementById(elementId);
      element.textContent += message + "\n";
    }

    function showValue(elementId) {
      document.getElementById(elementId).textContent =
        sessionStorage.getItem(key) || "(empty)";
    }

    function writeValue(value, elementId) {
      sessionStorage.setItem(key, value);
      showValue(elementId);
    }

    if (role === "parent") {
      document.getElementById("parent-ui").hidden = false;
      showValue("parent-value");

      document.getElementById("parent-write").addEventListener("click", () => {
        writeValue("parent-" + Date.now(), "parent-value");
      });

      document.getElementById("open-copy").addEventListener("click", () => {
        window.open(location.pathname + "?role=child", "_blank");
      });

      document.getElementById("open-noopener").addEventListener("click", () => {
        window.open(location.pathname + "?role=child", "_blank", "noopener");
      });

      window.addEventListener("storage", event => {
        logTo("parent-log", "storage event: " + event.key +
          " old=" + event.oldValue + " new=" + event.newValue);
        showValue("parent-value");
      });
    }

    if (role === "child") {
      document.getElementById("child-ui").hidden = false;
      showValue("child-value");

      document.getElementById("child-write").addEventListener("click", () => {
        writeValue("child-" + Date.now(), "child-value");
      });

      window.addEventListener("storage", event => {
        logTo("child-log", "storage event: " + event.key);
        showValue("child-value");
      });
    }

    if (role === "frame") {
      document.getElementById("frame-ui").hidden = false;
      showValue("frame-value");

      document.getElementById("frame-write").addEventListener("click", () => {
        writeValue("iframe-" + Date.now(), "frame-value");
      });

      window.addEventListener("storage", event => {
        logTo("frame-log", "storage event: " + event.key +
          " old=" + event.oldValue + " new=" + event.newValue);
        showValue("frame-value");
      });
    }
  </script>
</body>
</html>
```

### 7.2. Run the test

1. Serve the directory using a local static server, such as the project's existing dev server or a local HTTP server.
2. Open `http://localhost:8080/session-storage-lab.html`.
3. Click **Write from parent**, then reload the page. The parent value remains.
4. Click **Open child with opener**. The new tab may display the value that existed at the moment it was opened.
5. Return to the parent and write a new value. The child tab does not update automatically.
6. Write a value from the child. The parent does not update automatically and does not receive a `storage` event from the child tab.
7. Click **Write from iframe**. The parent receives the `storage` event and its displayed value updates because a same-origin iframe in the same top-level browsing context shares the storage area.
8. Click **Open child with noopener**. The new tab does not receive a storage copy via opener; the value is typically empty if nothing has been written in the new page session.
9. Open the URL directly in an independent tab to compare: that tab's storage area is separate.

Popups may be blocked by the browser if `window.open` does not originate directly from a user action. Click the corresponding button so the browser allows opening the tab.

### 7.3. Testing origin isolation

Open the same file from a different origin, such as another port `http://localhost:8081` if the server serves it there. A different port creates a different origin, so the storage area is not shared. Testing HTTPS and HTTP schemes on the same host also creates two distinct origins.

Do not rely on hostname alone to conclude two pages share storage. Origins must match scheme, host, and port; browsers may also enforce storage partitioning in third-party contexts.

### 7.4. Clean up the lab

Close the test tabs. Remove the lab file from the static directory if no longer needed. Do not put real data or authentication tokens into test keys.


## 8. Test matrix for sessionStorage and IndexedDB

Storage tests must run in a real browser because tab lifecycles, openers, iframes, permissions, and partitioning are browser behaviors. The matrix below combines API checks and isolation boundaries.

| ID | Scenario | Expected result |
| --- | --- | --- |
| ST-01 | Write a key and read it back in the same tab | Returns the exact string written |
| ST-02 | Read a non-existent key | Returns `null` |
| ST-03 | Reload the same tab | Value persists |
| ST-04 | Navigate same-origin in the same tab and return | Page session retains storage |
| ST-05 | Open URL in an independent tab | Separate storage area |
| ST-06 | Open tab with `window.open` having an opener | May receive initial copy from opener |
| ST-07 | Modify parent after child has opened | Does not auto-sync to child tab |
| ST-08 | Open tab with `noopener` | Does not copy storage via opener |
| ST-09 | Same-origin iframe writes a key | Parent receives `storage` event |
| ST-10 | Parent writes a key | Iframe sharing the storage area receives `storage` event |
| ST-11 | Independent tab modifies a key | Other tab does not receive `sessionStorage` event |
| ST-12 | Call `clear()` | Deletes all keys in current storage area; event has `key=null` in other documents sharing the area |
| ST-13 | Call `removeItem` on non-existent key | Throws no error |
| ST-14 | Corrupted JSON | Parse error handled via try/catch and fallback |
| ST-15 | Pass object to `setItem` | Value is converted to string, not structured clone |
| ST-16 | Origin differs by scheme or port | Cannot access the other origin's storage area |
| ST-17 | Sandboxed iframe with opaque origin | May throw `SecurityError`; app handles fallback |
| ST-18 | Storage blocked by browser policy or quota full | Error is handled; UI maintains fallback |
| ST-19 | Same-origin XSS runs | Script can read/modify session storage; verify no secrets exist |
| ST-20 | Close tab/window | Page session ends; do not rely on storage as durable data |
| IDB-01 | Two writes in the same readwrite transaction | Both commit or transaction aborts |
| IDB-02 | One request error causes transaction abort | No partial changes are committed |
| IDB-03 | Store `Date`, `Map`, `Blob` using IndexedDB | Structured clone preserves supported types |
| IDB-04 | Store function or DOM node using IndexedDB | Structured clone fails |
| IDB-05 | Old tab holds connection during schema upgrade | Upgrade may be blocked until old connection closes |

### 8.1. Inspecting with DevTools

In DevTools -> Application/Storage:

1. Select the right origin.
2. Open Session Storage and inspect key/value pairs for the current tab.
3. Open a new tab with the same URL and compare storage areas.
4. Reload the tab to confirm temporary data persists.
5. Open a same-origin iframe and verify changes from both sides.
6. Inspect IndexedDB separately to view databases, object stores, and records.
7. Edit values in DevTools to verify the application does not trust client data.

Panel names may differ across Chromium, Firefox, and WebKit. Storage data shown in DevTools can be edited by users; this behavior must be accounted for in the threat model.

### 8.2. Testing storage events

Log `key`, `oldValue`, `newValue`, `url`, and `storageArea` in the listener. Perform writes from a same-origin iframe and compare with writes from an independent tab.

Do not merely check that the listener was registered. Verify the correct browsing context receives the event, since `sessionStorage` has no cross-tab synchronization mechanism across independent tabs.

### 8.3. Testing IndexedDB transactions

To test atomicity, create a transaction writing to two object stores, then intentionally trigger a failing request or call `abort()`. Verify neither change is committed. Run another successful transaction and update the UI only after the `complete` event.

For structured clone, save and read back an object containing supported `Date`, `Map`, `Set`, `ArrayBuffer`, or `Blob` values; compare data types after reading. Try storing a function to confirm the unsupported operation fails.


## 9. Common misconceptions

**"sessionStorage is shared across all same-origin tabs."** False. It is partitioned by origin and top-level browsing context. Independent tabs typically have separate storage areas.

**"Reloading clears sessionStorage."** False. Reloading and navigating within the same tab typically preserve the page session and data.

**"Closing a tab guarantees data is physically erased."** This cannot be asserted. Closing a tab ends the page session according to the API model, but is not a guarantee of secure erasure from all copies or browser restore states.

**"A new tab always starts with empty storage."** Not quite accurate. A new tab opened with an opener may be initialized with a copy of the opener's `sessionStorage`. Afterward, the two tabs are independent; `noopener` removes the opener relationship and initial copying mechanism.

**"sessionStorage can store objects."** False. Web Storage only stores strings. Object data needs serialization, usually via JSON.

**"JSON.stringify is equivalent to structured clone."** False. JSON is a text representation with a limited set of data types; structured clone is the data-copying algorithm used by IndexedDB and certain other APIs.

**"sessionStorage has transactions."** False. Web Storage provides no transaction API. If multiple changes must be atomic, use IndexedDB transactions or design server-side workflows.

**"IndexedDB transactions prevent XSS."** False. Transactions ensure consistency of data operations; same-origin scripts can still access the database.

**"sessionStorage is secure because it is not automatically sent with HTTP requests."** False. Not being auto-sent like cookies does not make data secret. Same-origin XSS can read it; JavaScript can also send the data via requests itself.

**"CORS allows another origin to read sessionStorage."** False. CORS does not grant permission to read Web Storage. Storage access follows same-origin and browser partitioning rules.

**"Data in storage is trustworthy because the application itself wrote it."** False. Users, extensions, or same-origin scripts can modify the data. The server must validate all business-impacting values.

**"clear() only deletes keys of the calling module."** False. It deletes all keys in the current storage area. Use namespaces and `removeItem` when selective deletion is needed.

## 10. Checklist for using sessionStorage safely

Before shipping a feature to production, verify:

1. **Use case:** only store temporary per-tab UI state; do not use as a database or server session.
2. **Data classification:** do not store passwords, long-lived tokens, recovery codes, payment data, or secrets.
3. **Origin boundary:** understand scheme, host, and port; do not assume subdomains or different ports share storage.
4. **Tab lifecycle:** test reloads, navigation, new tabs with opener, new tabs with `noopener`, and closing tabs.
5. **Iframe:** check same-origin iframes, cross-origin iframes, and sandboxed opaque origins.
6. **String serialization:** serialize/parse explicitly; handle JSON parse failures and schema versions.
7. **Validation:** treat every value read from storage as untrusted data; validate before use.
8. **Namespace:** use prefixes and versioned keys to avoid collisions across routes or modules.
9. **Selective cleanup:** prefer `removeItem`; only call `clear` when owning the entire storage area.
10. **Error handling:** handle `SecurityError`, `QuotaExceededError`, and environments where storage is blocked.
11. **Performance:** avoid storing large payloads because Web Storage is synchronous and can block the main thread.
12. **XSS defense:** defend against XSS; do not render storage data directly into HTML sinks.
13. **Logout/expiry:** delete application keys and revoke server-side sessions; do not rely on closing tabs.
14. **Storage event:** do not use `sessionStorage` events to synchronize across independent tabs.
15. **IndexedDB:** use transactions for write groups requiring atomicity; wait for transaction `complete` before reporting save success.
16. **Structured clone:** verify supported data types; do not assume functions or DOM nodes can be stored.
17. **Isolation:** remember that same-origin `sessionStorage` and IndexedDB do not create separate sandboxes against XSS.
18. **Browser coverage:** test on target browsers/versions, private modes, and restricted storage policy environments.

## 11. Self-check questions

**Question 1.** What are the main factors by which `sessionStorage` is partitioned?  
**Answer:** Origin and top-level browsing context/page session.

**Question 2.** Do two independent same-origin tabs share `sessionStorage`?  
**Answer:** Typically no; each tab has its own storage area.

**Question 3.** Does reloading the same tab clear `sessionStorage`?  
**Answer:** No. Data usually persists within the page session.

**Question 4.** What can a new tab opened with an opener receive from the opener?  
**Answer:** An initial copy of `sessionStorage` at the time of opening; subsequent changes are independent.

**Question 5.** What data types does `sessionStorage` store?  
**Answer:** String keys and values.

**Question 6.** Why can you not pass an object directly to `setItem`?  
**Answer:** The value is converted to a string; Web Storage does not use structured clone.

**Question 7.** Does a `sessionStorage` `storage` event fire in another independent tab?  
**Answer:** No. It fires in other documents sharing the same storage area, such as a same-origin iframe in the same tab.

**Question 8.** Does `sessionStorage` have transactions?  
**Answer:** No. Transactions are a mechanism of IndexedDB.

**Question 9.** What does IndexedDB use structured clone for?  
**Answer:** Copying structured data into and out of the database with many supported data types, rather than just JSON strings.

**Question 10.** Why do transactions not prevent XSS?  
**Answer:** Transactions ensure consistency of data operations; malicious same-origin scripts can still access storage.

**Question 11.** When should you use IndexedDB instead of `sessionStorage`?  
**Answer:** When you need to store large/structured data, query by index, or group multiple operations requiring transactions.

**Question 12.** Should long-lived access tokens be stored in `sessionStorage`?  
**Answer:** No. Same-origin XSS can read the token; choose an appropriate authentication design and minimize token accessibility from JavaScript.

## 12. Key takeaways

`sessionStorage` is synchronous Web Storage that stores strings scoped by origin and the page session of a top-level browsing context. It is suited for temporary UI state within a single tab. Reloads typically retain data; independent tabs have separate storage areas; tabs opened with an opener may receive an initial copy; same-origin iframes in the same tab can share the storage area.

`sessionStorage` has no transactions and does not use structured clone. When structured data or multiple writes that must commit/abort together are needed, IndexedDB provides object stores, structured clone, and asynchronous transactions. Still, both remain subject to origin boundaries and cannot resist malicious scripts running in the same origin.

Do not store secrets or authoritative data in client storage. Validate all values, defend against XSS, handle errors/quotas, clean up data by namespace, and verify business logic on the server. **Choose storage according to the required lifecycle and consistency; do not mistake browser storage convenience for a security boundary.**

### References

- [MDN — Window.sessionStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/sessionStorage).
- [MDN — Web Storage API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Storage_API).
- [WHATWG — HTML Standard: Web Storage](https://html.spec.whatwg.org/multipage/webstorage.html).
- [MDN — IndexedDB API](https://developer.mozilla.org/en-US/docs/Web/API/IndexedDB_API).
- [MDN — Using IndexedDB](https://developer.mozilla.org/en-US/docs/Web/API/IndexedDB_API/Using_IndexedDB).
- [WHATWG — Structured Data: Structured Clone](https://html.spec.whatwg.org/multipage/structured-data.html#structured-clone).
- [MDN — StorageEvent](https://developer.mozilla.org/en-US/docs/Web/API/StorageEvent).
- [OWASP — HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html).
