# Web storage: storage areas, lifecycle, and security boundaries

## 1. What is Web Storage?

The **Web Storage API** provides two key-value storage areas for JavaScript in the browser: `localStorage` and `sessionStorage`. Both store keys and values as strings, are isolated by origin, and expose a simple, synchronous API.

Example:

```js
localStorage.setItem("theme", "dark");

const theme = localStorage.getItem("theme");
console.log(theme); // "dark"
```

Data in `localStorage` typically persists across page reloads and browser sessions until the user or application deletes it. `sessionStorage` is tied to the page session of a top-level browsing context; data is typically lost when the tab or window closes.

Web Storage is useful for UI preferences, temporary state, and small non-sensitive data. It is not a transactional database, it is not a secret vault, and it should not be used to store session tokens or critical authentication data.

This lesson belongs to the **Storage** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The topic connects Web Storage with other browser storage areas, data lifecycle, origin, Same-Origin Policy (SOP), XSS, cookies, quotas, and data deletion/partitioning mechanisms.

After this lesson, you will be able to:

- Distinguish `localStorage` and `sessionStorage` by scope and lifecycle.
- Explain which origins can read or write a storage area.
- Safely use the `getItem`, `setItem`, `removeItem`, and `clear` methods.
- Store structured data using JSON and validate data after reading it.
- Understand storage events, cross-tab synchronization, and race conditions.
- Compare Web Storage with cookies, IndexedDB, Cache Storage, and other storage areas.
- Recognize quotas, eviction, private browsing, and storage partitioning.
- Evaluate XSS, CSRF, and sensitive data risks in browser storage.
- Practice verifying localStorage/sessionStorage using DevTools and two local origins.

## 2. Map of storage areas in the browser

A browser does not have a single storage area. Each API serves a different purpose and has its own rules regarding scope, lifecycle, accessibility, and synchronization.

| Mechanism | Commonly stored data | Primary scope | Characteristics |
|---|---|---|---|
| `localStorage` | Preferences, small state | Origin | String key-value, synchronous, typically persists across browser sessions |
| `sessionStorage` | State for a single tab/page session | Origin + top-level browsing context | String key-value, synchronous, separate page session |
| Cookies | Session identifiers, preferences the server needs to read | Domain/Path and cookie attributes | Automatically sent by the browser on matching requests; supports Secure, HttpOnly, SameSite |
| IndexedDB | Structured data, large objects, offline data | Origin/storage partition | Asynchronous API, transactions, structured clone |
| Cache Storage | Request/Response cache | Origin/storage partition | Commonly used with Service Workers and offline strategies |
| OPFS (Origin Private File System) | Application-private files, binary data | Origin/storage partition | Private file system managed by the browser; support varies |
| JavaScript memory | Current state, objects being processed | Document/worker runtime | Lost when runtime terminates; not persistent storage |

**Web Storage** in this lesson focuses on `localStorage` and `sessionStorage`. The other APIs are included in the map to avoid mistakenly assuming that all browser data shares the same lifecycle or security model.

### 2.1. Web Storage is not a cookie

Cookies can be automatically sent by the browser to the server on matching requests. Web Storage is not automatically attached to HTTP requests; JavaScript must explicitly read and send the data if the application needs it.

Cookies have attributes such as `HttpOnly`, `Secure`, `SameSite`, `Domain`, and `Path`. Web Storage has no `HttpOnly` mechanism: same-origin scripts can read data in storage.

Therefore:

- Cookies are suitable for certain server-managed session identifiers when configured securely.
- Web Storage is suitable for small, non-sensitive client-side data.
- Do not move sensitive tokens into localStorage solely to avoid CSRF; XSS can read and exfiltrate those tokens.

### 2.2. IndexedDB and Cache Storage

IndexedDB is suited for structured data, larger volumes, and asynchronous operations. It supports object stores, indexes, and transactions. Applications can store offline data, drafts, or queryable data.

Cache Storage stores Request/Response pairs and is commonly used by Service Workers to support offline functionality and optimize resource loading. Caches can contain sensitive responses if the application caches incorrectly; versioning, invalidation, and private data controls are required.

### 2.3. Browser memory and persistent storage

State in JavaScript memory is lost when the document/worker is destroyed. It is appropriate for in-flight data, but does not survive a reload unless the application reconstructs it from another source.

Data stored using browser APIs can outlive the runtime, but remains subject to user deletion, quotas, privacy policies, private browsing modes, and browser eviction rules. Do not treat any client-side storage as the sole persistent store for critical business data.

## 3. Origin as the boundary of Web Storage

### 3.1. An origin consists of scheme, host, and port

A standard origin is defined by three components:

- **Scheme:** `http` or `https`.
- **Host:** hostname or IP address.
- **Port:** effective port.

Paths are not part of the origin. For example:

```text
https://app.example.com/profile
https://app.example.com/settings
```

These two URLs are same-origin and share the same localStorage. However, the following URLs are different origins:

```text
http://app.example.com
https://app.example.com
https://app.example.com:8443
https://admin.example.com
```

HTTP and HTTPS have separate storage areas. A different port or hostname also creates a different origin.

### 3.2. localStorage is shared across same-origin documents

Tabs/windows with the same origin typically access the same localStorage area:

```js
// Tab A
localStorage.setItem("app:theme", "dark");

// Tab B, same origin
console.log(localStorage.getItem("app:theme")); // "dark"
```

Paths do not create security boundaries. `https://app.example.com/account` and `https://app.example.com/help` share localStorage. If multiple applications run on the same origin, they need to namespace their keys and coordinate data conventions.

Do not use key namespacing as an access control mechanism. Any script executing in the same origin can still read or delete another application's keys.

### 3.3. sessionStorage has an additional browsing context boundary

`sessionStorage` is isolated by origin and top-level browsing context. Two independent tabs with the same origin have separate sessionStorage:

```js
// Tab A
sessionStorage.setItem("draft-step", "2");

// Tab B, same origin but separate tab
console.log(sessionStorage.getItem("draft-step")); // null
```

A same-origin iframe inside the same top-level tab can share the sessionStorage area corresponding to that origin within the page session.

If a new tab/window is opened with an opener, the browser typically initializes the new tab's sessionStorage with an initial copy from the opener. Afterward, the two tabs have independent storage areas; changes in one tab do not automatically synchronize to the other. Use `noopener` when you do not want the new window to receive an initial copy of sessionStorage.

### 3.4. Opaque origins and sandboxes

Documents with an opaque origin, such as certain sandboxed iframes missing `allow-same-origin`, do not have a tuple origin for using Web Storage. Accessing `localStorage` or `sessionStorage` may throw a `SecurityError`.

Example:

```html
<iframe src="/preview.html" sandbox="allow-scripts"></iframe>
```

Even though the initial URL has the same host as the parent, the sandbox can force the child document into an opaque origin. Do not assume storage works just because the URL path looks similar.

For special URLs such as `file:`, storage behavior can vary across browsers. Use HTTP localhost or HTTPS for labs and real applications; do not rely on file URL behavior as a security contract.

## 4. How do localStorage and sessionStorage differ?

| Property | localStorage | sessionStorage |
|---|---|---|
| Scope | Origin | Origin + top-level browsing context |
| Shared across independent tabs | Yes, if same origin and not otherwise partitioned | No; each page session is separate |
| Survives reload | Yes | Yes |
| Survives closing tab | Typically yes | Page session ends; browser may restore session via session restore feature |
| Survives closing browser | Typically yes | Typically no, except for session restore behavior provided by the browser |
| Synchronous API | Yes | Yes |
| Data type | String key/value | String key/value |
| Multi-operation transactions | No | No |
| Readable by same-origin XSS | Yes | Yes |

### 4.1. localStorage lifecycle

localStorage typically persists across:

- Navigating to another page of the same origin.
- Document reload.
- Closing and reopening the tab.
- Closing and reopening the browser.

Data may be deleted when the user clears site data, the application calls remove/clear, the browser applies privacy policies, or a private browsing environment ends. Some browsers also limit or alter persistence based on settings.

Use localStorage for data that can be reconstructed or re-entered by the user. Do not use it as the sole source of truth for orders, payments, access permissions, or server data that requires consistency guarantees.

### 4.2. sessionStorage lifecycle

sessionStorage persists for the page session of a top-level browsing context:

- Reloading or restoring the page within the same tab typically retains the data.
- Navigating within the same tab does not automatically clear the data.
- Other tabs have their own separate sessionStorage.
- A new tab opened from an opener may receive an initial copy, then operate independently.
- Closing the tab/page session typically ends that storage area; browser session restore may restore state.

The name `sessionStorage` does not mean the data is managed by a server session or automatically tied to an account. It is still client-side data that can be read and modified by same-origin scripts.

## 5. Operating on Web Storage

### 5.1. Basic methods

| Method | Meaning |
|---|---|
| `setItem(key, value)` | Writes or replaces the value for a key |
| `getItem(key)` | Reads the value; returns `null` if the key does not exist |
| `removeItem(key)` | Deletes a key |
| `clear()` | Deletes all keys in the current storage area |
| `key(index)` | Gets the key name at position index |
| `length` | Number of keys currently stored |

Example:

```js
const storage = window.localStorage;

storage.setItem("app:theme", "dark");
const theme = storage.getItem("app:theme");

storage.removeItem("app:theme");
```

Use the official methods instead of property syntax like `localStorage.theme`. Property access can collide with object property names and cause unpredictable behavior. Web Storage is a synchronous API, so read/write operations run directly on the main thread; avoid storing large payloads or calling it repeatedly inside UI loops. For large data and frequent operations, consider asynchronous IndexedDB.

### 5.2. Web Storage only stores strings

Values are converted to strings. Passing an object directly typically results in `"[object Object]"`:

```js
localStorage.setItem("preferences", { theme: "dark" });

console.log(localStorage.getItem("preferences"));
// "[object Object]"
```

Use JSON when you need to store structured data:

```js
const preferences = {
  theme: "dark",
  compactMode: true
};

localStorage.setItem(
  "app:preferences:v1",
  JSON.stringify(preferences)
);
```

When reading it back, parse the JSON and validate the schema:

```js
function readPreferences() {
  try {
    const raw = window.localStorage.getItem("app:preferences:v1");

    if (raw === null) {
      return { theme: "system", compactMode: false };
    }

    const value = JSON.parse(raw);

    if (
      value === null ||
      typeof value !== "object" ||
      Array.isArray(value)
    ) {
      throw new TypeError("Preferences must be an object");
    }

    const theme = ["light", "dark", "system"].includes(value.theme)
      ? value.theme
      : "system";

    return {
      theme,
      compactMode: value.compactMode === true
    };
  } catch {
    return { theme: "system", compactMode: false };
  }
}
```

Successful JSON parsing does not mean the data is trustworthy. Data can be modified via DevTools, extensions, XSS scripts, or older application versions. Validate types, enums, length limits, and schemas before use.

### 5.3. Error handling when reading and writing

Storage access can fail due to browser policy, opaque origins, user settings, or quotas. The `window.localStorage` getter itself can also throw a `SecurityError`, so catch errors around both retrieving the storage object and performing operations.

```js
function savePreference(key, value) {
  try {
    window.localStorage.setItem(key, value);
    return true;
  } catch (error) {
    if (error.name === "QuotaExceededError") {
      console.warn("Storage quota exceeded.");
    } else if (error.name === "SecurityError") {
      console.warn("Browser blocked storage access.");
    } else {
      console.warn("Unable to save data.");
    }
    return false;
  }
}
```

Do not wipe the entire storage just to handle quota exhaustion if other applications on the same origin may store data there. Delete keys belonging to your application's namespace, inform the user which data will be removed, and provide appropriate fallbacks.

### 5.4. Deleting namespaced data

`clear()` deletes every key in the current origin's storage area, including keys created by other modules or applications on the same origin. It is usually better to delete only keys belonging to your application's namespace:

```js
const APP_KEYS = [
  "app:preferences:v1",
  "app:draft:v2",
  "app:last-page"
];

function clearAppStorage() {
  for (const key of APP_KEYS) {
    localStorage.removeItem(key);
    sessionStorage.removeItem(key);
  }
}
```

Namespacing helps prevent accidentally deleting another application's data. It does not create an access boundary between same-origin scripts.

## 6. Storage events and cross-tab synchronization

### 6.1. localStorage dispatches storage events in other documents

When one document modifies localStorage, other documents using the same storage area can receive the `storage` event. The document that made the change does not receive its own event.

Example:

```js
window.addEventListener("storage", (event) => {
  if (event.key !== "app:theme") return;

  console.log("Theme changed in another document:", event.newValue);
});
```

Useful properties:

| Property | Meaning |
|---|---|
| `event.key` | The changed key; `null` if clear was called |
| `event.oldValue` | Value before the change |
| `event.newValue` | New value; `null` if the key was removed or cleared |
| `event.url` | URL of the document that made the change |
| `event.storageArea` | The corresponding Storage object |

With localStorage, same-origin tabs can receive the event. This is a signal for UI synchronization, not a reliable message bus or a transaction locking mechanism.

### 6.2. sessionStorage events have a narrower scope

The `storage` event for sessionStorage is only dispatched to other documents sharing the same session storage area within the same top-level browsing context, such as a same-origin iframe. It cannot be used to synchronize sessionStorage between two independent tabs.

If synchronization across multiple tabs is needed, localStorage events or BroadcastChannel may be more suitable. Regardless of the mechanism used, only send non-sensitive state signals and authenticate/validate data before processing it.

### 6.3. Avoiding race conditions

The Web Storage API is synchronous and has no transactions for read-modify-write sequences. Two tabs can read the same stale value, both update it, and overwrite each other's results.

Example:

```js
const count = Number(localStorage.getItem("app:count") || 0);
localStorage.setItem("app:count", String(count + 1));
```

This code does not guarantee an accurate counter when multiple tabs update concurrently. If you need transactions, indexes, queries, or multi-client synchronization, use IndexedDB or let the server manage consistent state.

### 6.4. Do not use storage events to transmit secrets

Storage events can contain `oldValue`/`newValue`. Do not write access tokens, OTPs, passwords, session secrets, or private data into keys just to notify other tabs.

Events originate from a shared storage area; the application must validate keys, schemas, and values. Do not insert event contents directly into HTML or execute them as code.

## 7. Quotas, eviction, and persistence

### 7.1. Quota is not a universal constant across all browsers

Browsers impose storage limits based on the API, origin, device, available disk space, and implementation policies. You should not assume a fixed number applies to every browser or every storage type.

When a write exceeds the limit, Web Storage may throw `QuotaExceededError`. Applications should store small data, handle errors, and avoid using localStorage as a database for files or large objects.

### 7.2. Estimating storage space

The Storage Manager API can provide estimated usage information:

```js
async function inspectStorage() {
  if (!navigator.storage?.estimate) {
    return null;
  }

  const estimate = await navigator.storage.estimate();

  return {
    usageBytes: estimate.usage,
    quotaBytes: estimate.quota
  };
}

console.log(await inspectStorage());
```

These numbers are browser estimates for the origin's storage, not an exact standalone measurement for localStorage. Do not use quota estimates to decide whether a specific payload can be written without catching errors.

### 7.3. Persistent storage

Some browsers support requesting persistent mode for an origin:

```js
async function requestPersistentStorage() {
  if (!navigator.storage?.persist) {
    return false;
  }

  return navigator.storage.persist();
}
```

The browser may grant or deny the request based on policy, engagement levels, and other signals. `persist()` is not a device permission, does not prevent the user from deleting data, and does not turn Web Storage into a backed-up database.

### 7.4. Eviction and data deletion

It is necessary to distinguish:

- **Explicit deletion:** the user clears browsing/site data or the application deletes keys.
- **Private browsing:** data may only exist for the private session and be deleted when the session ends.
- **Quota/eviction:** the browser may clean up certain data according to capacity policies and storage types.
- **Storage partitioning:** third-party data may be separated by top-level site.
- **Device/browser policy:** enterprise settings or privacy modes may restrict storage.

localStorage is generally preserved across normal browser sessions, but there is no guarantee of permanent retention. Provide fallbacks and synchronize critical business data with the server where appropriate.

## 8. Storage partitioning and third-party contexts

### 8.1. Third-party storage can be partitioned

Browsers increasingly restrict third parties from tracking users across multiple websites. Some browsers partition storage by top-level site.

For example, the same widget at `https://widget.example.net` embedded on two websites:

```text
https://shop.example.com
https://news.example.org
```

In a browser that applies partitioning, the widget may receive a separate storage area for each top-level site. Data created when embedded in shop will not necessarily appear when embedded in news.

### 8.2. Origin remains the foundation; partitioning may add a key component

Origin is the fundamental boundary of Web Storage. Privacy partitioning may add the top-level site to the storage key of third-party contexts. Exact enforcement varies by browser, version, privacy mode, and API.

Do not assume a third-party iframe always shares global localStorage across every website. Test on target browsers and design widgets so they do not depend on cross-site tracking capabilities.

### 8.3. Storage Access API is not a universal shortcut

Some browsers provide the Storage Access API for embedded documents to request access to certain unpartitioned storage/cookie state under specific conditions. The API may require user activation, permissions, or specific policy conditions.

Do not use this API to bypass user privacy decisions. If an application needs login inside an iframe, consider a redirect/top-level sign-in architecture or browser-supported flows and explain them clearly to the user.

## 9. Security boundaries: XSS, CSRF, and sensitive data

### 9.1. XSS can read and modify Web Storage

Web Storage has no `HttpOnly`. If an attacker executes JavaScript within the application's origin via XSS, that script can read, modify, or delete localStorage/sessionStorage:

```js
// Risk illustration: same-origin script can read the key.
const draft = localStorage.getItem("app:draft:v2");
console.log(draft);
```

If access tokens or sensitive data are stored in localStorage, XSS can steal them. Moving the data to sessionStorage does not solve the issue: same-origin scripts can still read it while the page is active.

Defensive measures:

- Avoid storing credentials, refresh tokens, session secrets, or sensitive personal data in Web Storage.
- Fix XSS source-to-sink flows using output encoding and safe DOM APIs.
- Use CSP and Trusted Types as appropriate mitigation layers.
- Restrict privileges of third-party scripts and dependencies.
- Only store non-sensitive UI data that can be reconstructed or re-entered by the user.

CSP does not prevent a valid same-origin script from reading localStorage once that script is running. Therefore, preventing XSS and minimizing sensitive client-side stored data are dual parallel requirements.

### 9.2. Web Storage and CSRF

Web Storage is not automatically sent by the browser with requests like cookies are. Thus, data in localStorage does not have the same kind of CSRF exposure caused by automatic cookie attachment.

However, that does not turn Web Storage into a secure authentication solution. If JavaScript reads a token from storage and attaches it to requests, XSS can steal the token or make requests on behalf of the user. `HttpOnly` cookies reduce the ability of scripts to read session identifiers, though cookie-based authentication still requires CSRF defenses such as `SameSite`, CSRF tokens, and appropriate request origin checks.

### 9.3. Do not store passwords, OTPs, or long-lived tokens

Do not store the following data in localStorage/sessionStorage:

- Passwords or PINs.
- OTPs, recovery codes, or single-use verification codes.
- Access tokens/refresh tokens with broad scopes or long lifetimes.
- Session identifiers that need protection from JavaScript.
- Payment information or sensitive health data.
- Secret contents that same-origin scripts must not be allowed to read.

If the product needs persistent login, prefer server-side session designs with properly configured cookies, such as `Secure`, `HttpOnly`, and `SameSite`, and implement corresponding CSRF protection.

### 9.4. Data in storage is always untrusted input

Users can modify storage via DevTools, extensions, XSS scripts, or another application version. Do not use localStorage values to decide admin privileges, product prices, payment status, or resource access permissions.

The server must verify all data affecting authorization, financial values, or business state. Client-side validation only improves UX; it does not replace server-side checks.

## 10. Secure storage design

### 10.1. Store only what is truly necessary

Before adding a key, determine:

- Can the data be reconstructed from the server?
- Does it contain credentials or sensitive data?
- Does it need to survive reloads?
- Does it need to be shared across tabs?
- Does it need queries/transactions, or is it just a small preference?
- How will the application react if the user deletes the data?

If you only need a UI preference, localStorage is appropriate. If you only need per-tab state, sessionStorage or memory may suffice. If you need multiple records and transactions, consider IndexedDB.

### 10.2. Versioned keys and migration

Use versioned keys to evolve schemas in a controlled manner:

```js
const KEY = "app:preferences:v2";

function writePreferences(value) {
  const safeValue = {
    theme: ["light", "dark", "system"].includes(value.theme)
      ? value.theme
      : "system",
    compactMode: value.compactMode === true
  };

  localStorage.setItem(KEY, JSON.stringify(safeValue));
}
```

When the schema changes, read the old version, validate it, and migrate in a controlled manner. Do not parse and arbitrarily merge objects into application configs or prototypes.

### 10.3. Do not rely on clear() for secure logout

If the application needs to log out:

1. Send a logout request to the server to invalidate the session if required by the architecture.
2. Clear cookies/sessions via server mechanisms.
3. Delete UI/cache keys belonging to the application namespace.
4. Stop running tasks and navigate to the logged-out state.
5. If tab synchronization is needed, broadcast a logout signal containing no secrets.

`localStorage.clear()` does not invalidate server-side sessions and may delete data belonging to other applications on the same origin.

### 10.4. Do not use client-side encryption to replace XSS boundaries

Encrypting data in localStorage does not protect secrets if same-origin JavaScript can obtain both the ciphertext and the decryption key. XSS can invoke the same decryption function or read the data after the application unlocks it.

Client-side encryption can be useful for specific protection models where keys are held outside the JavaScript origin, but it should not be used as a general fix for storing access tokens in localStorage.

## 11. Quick comparison for choosing an API

| Need | Commonly suitable choice | Notes |
|---|---|---|
| Theme, language, small preferences across sessions | localStorage | No secrets; can be deleted |
| Wizard/draft confined to one tab | sessionStorage | Not a server session; still readable by XSS |
| Server-managed session identifier | Properly configured cookie | Secure, HttpOnly, SameSite, and CSRF defense |
| Structured offline data | IndexedDB | Async, transactions; manage quota/migration |
| Request/response cache | Cache Storage | Versioning, invalidation, and avoid caching private responses |
| Large files/binary data | OPFS or suitable API | Support and quota depend on browser |
| In-flight UI state | JavaScript memory | Lost when runtime terminates |

Do not choose storage based solely on capacity. Consider who can read the data, when the browser sends it, how long it lives, and where the application needs to enforce consistency.

## 12. Local lab: observing localStorage and sessionStorage

The lab creates a small page to test writing/reading/deleting both storage types and observing storage events. Use localhost/loopback over HTTP; do not use file URLs because storage behavior on file URLs is not a stable foundation.

### 12.1. Create storage-lab.html

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Web Storage lab</title>
</head>
<body>
  <h1>Web Storage lab</h1>
  <p id="origin"></p>
  <p id="status" aria-live="polite"></p>

  <label>
    Value
    <input id="value" value="hello" maxlength="100">
  </label>

  <section>
    <h2>localStorage</h2>
    <button id="local-write">Write localStorage</button>
    <button id="local-read">Read localStorage</button>
    <button id="local-remove">Remove localStorage key</button>
  </section>

  <section>
    <h2>sessionStorage</h2>
    <button id="session-write">Write sessionStorage</button>
    <button id="session-read">Read sessionStorage</button>
    <button id="session-remove">Remove sessionStorage key</button>
  </section>

  <pre id="output"></pre>

  <script>
    const KEY = "storage-lab:message";
    const input = document.getElementById("value");
    const output = document.getElementById("output");
    const status = document.getElementById("status");

    document.getElementById("origin").textContent =
      "Origin: " + location.origin;

    function show(label, value) {
      output.textContent = label + ": " + String(value);
    }

    function runStorage(operation) {
      try {
        operation();
      } catch (error) {
        status.textContent = error.name + ": storage operation failed";
      }
    }

    document.getElementById("local-write").addEventListener("click", () => {
      runStorage(() => {
        localStorage.setItem(KEY, input.value);
        show("localStorage saved", input.value);
      });
    });

    document.getElementById("local-read").addEventListener("click", () => {
      runStorage(() => show("localStorage value", localStorage.getItem(KEY)));
    });

    document.getElementById("local-remove").addEventListener("click", () => {
      runStorage(() => {
        localStorage.removeItem(KEY);
        show("localStorage removed", KEY);
      });
    });

    document.getElementById("session-write").addEventListener("click", () => {
      runStorage(() => {
        sessionStorage.setItem(KEY, input.value);
        show("sessionStorage saved", input.value);
      });
    });

    document.getElementById("session-read").addEventListener("click", () => {
      runStorage(() => show("sessionStorage value", sessionStorage.getItem(KEY)));
    });

    document.getElementById("session-remove").addEventListener("click", () => {
      runStorage(() => {
        sessionStorage.removeItem(KEY);
        show("sessionStorage removed", KEY);
      });
    });

    window.addEventListener("storage", (event) => {
      if (event.key !== KEY && event.key !== null) return;

      status.textContent = [
        "Storage event from another document",
        "key: " + event.key,
        "oldValue: " + event.oldValue,
        "newValue: " + event.newValue,
        "url: " + event.url
      ].join(" | ");
    });
  </script>
</body>
</html>
```

### 12.2. Run the local server

Create `storage-lab-server.mjs`:

```js
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";

const html = await readFile(
  new URL("./storage-lab.html", import.meta.url)
);

createServer((req, res) => {
  if (req.url !== "/" && req.url !== "/index.html") {
    res.writeHead(404).end("Not found");
    return;
  }

  res.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store"
  });
  res.end(html);
}).listen(8080, "0.0.0.0", () => {
  console.log("Open http://localhost:8080");
  console.log("Or http://127.0.0.1:8080");
});
```

Run:

```bash
node storage-lab-server.mjs
```

Open `http://localhost:8080`.

### 12.3. Test lifecycle and scope

1. Write a value to localStorage and sessionStorage.
2. Reload the same tab and read both keys again.
3. Open a new tab with the same origin and read again: localStorage can be shared; the new tab's sessionStorage is independent.
4. Try opening a new tab via a link with an opener to observe that initial sessionStorage may be copied; then modify each tab and confirm they do not synchronize.
5. Close the tab and reopen the same origin: localStorage usually remains; the old page session's sessionStorage ends.
6. Open two tabs with the same origin, write to localStorage in tab A, and observe the storage event in tab B. Tab A does not receive an event for its own operation.
7. Change the URL from localhost to 127.0.0.1 or change the port to create a different origin; storage is not shared across different origins.
8. In DevTools Application/Storage, inspect keys, values, and delete the lab key individually.

Results may be influenced by browser, session restore, private mode, and privacy partitioning. Record browser/version when comparing.

### 12.4. Testing storage events

Storage events are only sent to other documents sharing the same storage area. Try:

- Write localStorage in tab A; same-origin tab B receives the event.
- Write localStorage in tab A; tab A does not receive its own event.
- Write sessionStorage in tab A; independent tab B does not receive a sessionStorage event.
- If there is a same-origin iframe in tab A, modifying sessionStorage can generate an event in the iframe document within the same page session.

Do not use the event as proof that the sender is authenticated. A storage event merely reflects a change in a shared storage area.

### 12.5. Testing errors and private browsing

Try in a test environment:

- Block site data or change storage permissions in browser settings.
- Open a private/incognito window and write a non-sensitive value.
- Close the entire private session and reopen it to observe whether the data is retained.
- Test a sandboxed iframe missing `allow-same-origin` and see how storage access may throw `SecurityError`.
- Write a controlled large payload to observe quota errors; do not loop writes indefinitely.

Do not use personal data or real tokens in the lab.

## 13. Web Storage review checklist

Before using Web Storage in production, check:

1. **Purpose:** Does this data actually need to be stored on the client?
2. **Classification:** Does it include credentials, tokens, OTPs, passwords, or sensitive data?
3. **API:** Should you use localStorage, sessionStorage, IndexedDB, or memory?
4. **Origin:** Do same-origin pages share keys? Are there other applications on the same origin?
5. **Iframe:** Does the document have an opaque origin or experience storage partitioning?
6. **Lifecycle:** Could the data be deleted on tab close, clearing site data, private sessions, or eviction?
7. **Quota:** Are `SecurityError` and `QuotaExceededError` handled?
8. **Schema:** Is data parsed, validated, versioned, and size-limited?
9. **XSS:** If same-origin script executes, what data could be read or modified?
10. **CSRF:** Do you understand that Web Storage is not automatically sent with requests and cookies still need CSRF defenses?
11. **Events:** Are storage events handled without treating them as a trusted channel?
12. **Concurrency:** Is read-modify-write avoided when transactions or consistency are required?
13. **Cleanup:** Does logout clear the right namespace and invalidate the server-side session?
14. **Partitioning:** Does a third-party iframe depend on global storage?
15. **Testing:** Have you tested tabs, origins, iframes, private mode, and target browsers?

## 14. Common misconceptions

| Incorrect claim | Correct understanding |
|---|---|
| "localStorage is secure because only the browser stores it." | Same-origin scripts and XSS can read, modify, and delete the data. |
| "sessionStorage resists XSS." | Scripts in the same document can still access sessionStorage. |
| "Two pages on the same domain always share storage." | Origin uses scheme, host, and port; different subdomains or ports have separate storage. |
| "Paths create separate localStorage areas." | Paths are not part of the origin; paths on the same origin share localStorage. |
| "Web Storage is automatically sent to the server." | JavaScript must explicitly read and send it; cookies have their own automatic sending mechanism. |
| "localStorage is a transactional database." | It is a synchronous key-value API without multi-operation transactions. |
| "sessionStorage is always lost immediately on reload." | Reloading within the same page session usually preserves the data. |
| "A new tab always starts with empty sessionStorage." | A tab with an opener may receive an initial copy, then operate independently. |
| "clear() only deletes data for the current application." | clear() deletes all keys in the origin's storage area. |
| "Quotas are the same across all browsers." | Limits and eviction depend on browser, API, device, and policy. |
| "CORS protects localStorage." | SOP restricts access by origin; CORS does not grant Web Storage access permissions. |
| "Encrypting tokens in localStorage solves XSS." | Same-origin scripts can obtain the key or decrypted data if running inside the app. |
| "No storage event means no changes occurred." | Events are not fired in the document making the change and only reach contexts sharing the storage area. |
| "Private browsing stores data like normal sessions." | Private data usually has a separate lifecycle and may be deleted when the session ends. |

## 15. Review questions

1. Which storage areas does the Web Storage API include?
2. How does `localStorage` differ from `sessionStorage` in scope and lifecycle?
3. Which components define an origin?
4. Why do two paths on the same origin share `localStorage`?
5. Why do HTTP and HTTPS have different storage areas?
6. When a new tab is opened with an opener, how can `sessionStorage` be initialized?
7. Does Web Storage store objects directly or only strings?
8. Why must data be validated after `JSON.parse`?
9. Which documents receive a storage event, and does it fire in the document that made the change?
10. Why does read-modify-write on `localStorage` not guarantee transactions?
11. Under what circumstances can `QuotaExceededError` and `SecurityError` occur?
12. How does storage partitioning affect third-party iframes?
13. Why is `localStorage` unsuitable for storing sensitive access tokens?
14. What type of CSRF exposure does Web Storage reduce, yet what risk remains?
15. When should you choose IndexedDB or Cache Storage instead of Web Storage?

**Guided answers:** (1) `localStorage` and `sessionStorage`. (2) `localStorage` is shared across same-origin documents and typically persists across sessions; `sessionStorage` is bound to an origin along with a top-level browsing context/page session. (3) Scheme, host, and port. (4) Path is not part of the origin. (5) Scheme is part of the origin. (6) It may receive an initial copy from the opener and then operate independently. (7) String key/value; objects need serialization. (8) Data may be tampered with or not match the schema even if JSON is valid. (9) Other documents using the same storage area; the document making the change does not receive the event. (10) The API does not provide transactions or locks for operation sequences. (11) `QuotaExceededError` when exceeding quota; `SecurityError` when origin/policy forbids access. (12) Storage may be partitioned by top-level site. (13) Same-origin XSS can read the token. (14) Storage is not automatically sent with requests like cookies; however, XSS can read the token and send requests. (15) IndexedDB for structured data and transactions; Cache Storage for Request/Response and offline caching.

## 16. References

- [WHATWG — Web Storage](https://html.spec.whatwg.org/multipage/webstorage.html): Specification for localStorage, sessionStorage, and storage events.
- [MDN — Web Storage API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Storage_API): API overview and usage.
- [MDN — Window.localStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/localStorage): Origin scope, lifecycle, and exceptions.
- [MDN — Window.sessionStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/sessionStorage): Page session, tab, and opener behavior.
- [MDN — StorageEvent](https://developer.mozilla.org/en-US/docs/Web/API/StorageEvent): Storage event properties and scope.
- [MDN — Storage quotas and eviction criteria](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API/Storage_quotas_and_eviction_criteria): Quotas, persistence, and eviction.
- [MDN — Storage API](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API): Estimating and managing origin storage.
- [MDN — IndexedDB API](https://developer.mozilla.org/en-US/docs/Web/API/IndexedDB_API): Asynchronous client-side database.
- [MDN — Cache API](https://developer.mozilla.org/en-US/docs/Web/API/Cache): Storing Request/Response pairs.
- [OWASP — HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): Client-side storage risks and security recommendations.
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): Preventing script injection that could read same-origin data.

**Connection to the web security model:** Web Storage shares data by origin; `localStorage` typically survives browser sessions while `sessionStorage` is tied to a tab's page session. SOP determines which documents can access a storage area, but same-origin XSS can still read and modify the data. Cookies, IndexedDB, and Cache Storage have distinct lifecycles, transmission behaviors, and boundaries; choose APIs according to purpose, avoid storing secrets client-side, handle quota/eviction, and treat all data read from storage as untrusted input.
