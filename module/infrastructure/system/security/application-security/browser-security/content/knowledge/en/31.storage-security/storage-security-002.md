# Sensitive data in the browser

## 1. Why does data in the browser need protection?

Web applications frequently store data directly in the browser to maintain login state, remember preferences, support offline usage, or improve speed. Common storage locations include cookies, `localStorage`, `sessionStorage`, IndexedDB, Cache Storage, and running JavaScript memory.

These storage areas reside in an environment that page JavaScript can access according to browser rules. If the application has a Cross-Site Scripting (XSS) vulnerability, malicious code running in the same origin can read or alter data that the application trusts. Therefore, sensitive data in the browser must be designed according to a threat model, kept to a minimum, and given a clear lifecycle.

For example, storing a long-lived access token in `localStorage` is convenient for an application making API calls. However, any script able to run in that origin, including script injected via XSS or a compromised third-party dependency, can read the token and send it externally. The token can continue to be used after the tab closes, until it expires or is revoked by the server.

Another option is to keep a session identifier in a cookie with appropriate `HttpOnly`, `Secure`, and `SameSite` attributes. JavaScript cannot directly read an `HttpOnly` cookie, reducing the chance of session theft via an XSS payload that only reads storage. However, XSS can still perform actions on behalf of the user within the open session. Cookies also require CSRF protection and accurate scope configuration.

This lesson focuses on what data should be stored in the browser, which attackers can reach the data, how XSS changes the risk, how far client-side encryption protects, and how to collect, use, expire, and delete data safely.

### Learning outcomes

After this lesson, learners can:

1. Build a threat model for data stored in the browser.
2. Compare cookies, Web Storage, IndexedDB, Cache Storage, and memory.
3. Explain why XSS can read or use same-origin data.
4. Choose a storage location based on sensitivity, lifetime, and access requirements.
5. Understand the limits of client-side encryption, Web Crypto, and non-extractable keys.
6. Apply data minimization and limit data retention time.
7. Design logout, revocation, expiry, and deletion for both the browser and the server.
8. Inspect sensitive data using DevTools and safe simulated XSS scenarios.

## 2. Threat model for client-side data

Before choosing a storage API, identify the assets to protect, who might attack, what capabilities they have, and the impact if the data is exposed.

### 2.1. Assets to protect

Examples of data that may appear in the browser:

- Session identifiers, access tokens, refresh tokens, and authentication credentials.
- Personal information: name, email, phone number, address, location.
- Financial data, orders, invoices, and payment information.
- Private content, documents, messages, and work data.
- Encryption keys, recovery secrets, and account recovery data.
- Device identifiers, activity history, and analytics data.
- Unsubmitted form contents, offline data, and drafts.

Not all data has the same sensitivity level. A theme preference can be stored long-term in `localStorage`; a refresh token or medical data should not be treated like a UI preference.

### 2.2. Adversaries and capabilities

| Adversary/scenario | Typical capabilities | Consequence |
| --- | --- | --- |
| XSS in the application's origin | Read Web Storage/IndexedDB, access the DOM, call APIs, use data at runtime | Data exposure, session hijacking, or acting on behalf of the user |
| Compromised third-party dependency or script | Execute JavaScript inside the page if loaded and run | Access data that the origin grants to scripts |
| Malicious website on another origin | Restricted by SOP; may attempt CSRF, resource embedding, or integration flow abuse | Unintended requests if the application lacks protection |
| Shared device user | Reopen a browser profile or tab that is still logged in | View remaining stored data, use an unended session |
| Malware or over-privileged extension | Read/control the browser or system depending on privileges | Can bypass storage API boundaries |
| Physical access or profile backup | Copy profile data, caches, or browser files | Exposure of locally stored data |
| Operational/logging errors | Write tokens, sensitive URLs, or payloads to logs | Data persists outside the intended storage area |

A threat model must state its assumptions explicitly. SOP isolates an origin from other websites, but does not isolate data from scripts allowed to run within the same origin. Malicious code running in the origin generally has permissions close to the application's own over the DOM and APIs accessible to the page.

### 2.3. Protection scope of browser storage

Browsers provide several boundaries:

- Storage is typically partitioned by origin or storage key according to browser rules.
- Cookies have domain/path/secure/samesite attributes and automatic sending rules.
- `HttpOnly` prevents JavaScript from reading the cookie.
- SOP restricts JavaScript from other origins from accessing storage.
- Browsers may encrypt profile data on disk or use OS-level protections, depending on the platform.

These boundaries are useful, but they do not turn the browser into a secret vault against XSS, malware, or anyone with access to the profile. Design under the assumption that data the application's JavaScript can read can also be read by a malicious same-origin script.

## 3. Where the browser can store data

### 3.1. Quick comparison

| Storage location | Characteristics | Accessible to XSS? | Suitable for |
| --- | --- | --- | --- |
| JavaScript memory | Lives in the current runtime; typically lost when page/context ends | Can be read or used when XSS runs in the page | Short-lived data needed during the session |
| `sessionStorage` | String key/value scoped by origin and page session/tab | Yes | Temporary preferences, non-sensitive state |
| `localStorage` | String key/value scoped by origin, persists across reloads | Yes | Theme, language, UI preferences |
| IndexedDB | Asynchronous database supporting objects and large data | Yes, if same-origin scripts are allowed access | Classified application data caches, controlled offline data |
| Cache Storage | Stores Request/Response pairs, often used with a service worker | Yes, via same-origin APIs and service workers | Assets and responses aligned with cache policy |
| HTTP cache | Browser caches responses per HTTP caching semantics | XSS cannot necessarily list arbitrary cache entries directly, but cached responses may be reused by the app/service worker | Resources with clear cache policies; sensitive responses need tight control |
| `HttpOnly` cookie | Browser attaches automatically per cookie rules; unreadable by JavaScript | Not directly readable; XSS can still use the session to send requests | Server-managed session identifiers |

No option is automatically safe solely because of its API name or storage mechanism. Sensitivity, JavaScript accessibility, request transmission behavior, lifetime, and deletion mechanisms determine the risk level.

### 3.2. JavaScript memory

Keeping data in runtime variables avoids persisting it to Web Storage or IndexedDB:

```js
let accessToken = null;

async function signIn() {
  const result = await authenticate();
  accessToken = result.accessToken;
}
```

Data is typically lost when the page reloads or the context ends. However, XSS running in the same page can read global variables, hook functions, call APIs on behalf of the app, or capture data at the moment it is used. Module-scoped variables are not a security boundary against same-origin malicious code.

Memory can be appropriate for short-lived data needed within a session, but references should be cleared when no longer needed, active flows stopped, and sensitive values never written to the console or telemetry.

### 3.3. `sessionStorage`

`sessionStorage` provides a synchronous key/value API:

```js
sessionStorage.setItem("activeTab", "orders");

const activeTab = sessionStorage.getItem("activeTab");

sessionStorage.removeItem("activeTab");
```

Data is partitioned by origin and page session, typically bound to a tab. It persists across reloads within the page session and is generally cleared when the tab/session ends. Behavior with duplicated tabs or openers can have browser-specific details; do not use `sessionStorage` as a guarantee that data is definitely wiped immediately when the user closes a tab.

It is suitable for temporary non-sensitive UI state. Avoid storing passwords, bearer tokens, recovery codes, or highly sensitive personal data.

### 3.4. `localStorage`

`localStorage` stores string key/value pairs per origin and persists across multiple page visits:

```js
localStorage.setItem("theme", "dark");

const theme = localStorage.getItem("theme");

localStorage.removeItem("theme");
```

The API is synchronous, so operating on large data can block the main thread. Data can persist long-term until deleted, evicted by the browser, or cleared by the user via site data deletion.

`localStorage` is easy to use, but any same-origin JavaScript can access it. Do not store long-lived bearer tokens, refresh tokens, passwords, or secrets simply on the grounds that the data resides on the user's machine.

### 3.5. IndexedDB

IndexedDB is an asynchronous database in the browser that supports storing objects and structured data:

```js
const request = indexedDB.open("app-cache", 1);

request.onupgradeneeded = () => {
  const db = request.result;
  if (!db.objectStoreNames.contains("preferences")) {
    db.createObjectStore("preferences", { keyPath: "key" });
  }
};

request.onsuccess = () => {
  const db = request.result;
  const transaction = db.transaction("preferences", "readwrite");
  transaction.objectStore("preferences").put({
    key: "layout",
    value: "compact"
  });
};
```

IndexedDB is suitable for caches or structured offline data, but it is not a secret area. Same-origin JavaScript can open the database and read object stores that the application is allowed to access. If storing copies of personal data, there must be retention, business authorization, per-account deletion, and cleanup on user logout.

Browsers apply quotas and eviction policies to storage. IndexedDB is not an unconditionally permanent store: the browser may limit capacity or delete data under certain conditions, especially under storage pressure. Applications must handle quota errors, lost data, and resynchronization from the server when needed; do not treat client storage as the sole authoritative record.

### 3.6. Cache Storage and service workers

Cache Storage is commonly used to store assets or responses for offline experiences:

```js
const cache = await caches.open("static-v1");
await cache.addAll([
  "/assets/app.css",
  "/assets/app.js",
  "/offline.html"
]);
```

A service worker can access caches within the scope granted by the browser. If responses containing private data or APIs returning account details are cached, the data may remain after logout or user switching on the same device.

Do not cache every response mechanically. Define which responses are public and which are private, whether cache keys are properly bound to the user context, and how user-specific caches are deleted or invalidated upon logout.

Cache Storage is an API managed by the application/service worker; it differs from the HTTP cache managed automatically by the browser according to response headers. Clearing Cache Storage does not clear the HTTP cache, and vice versa.

### 3.7. HTTP cache and private responses

Even if the application does not call the Cache API, browsers or intermediary caches can still store responses according to HTTP caching semantics. For responses containing sensitive data, the server must set an appropriate cache policy. For example:

```http
Cache-Control: no-store
```

`no-store` instructs caches not to store the response. `private` only restricts shared caches; the user's private browser cache can still store the response if other directives allow it. For private responses that need controlled reuse, choose a policy based on the threat model and check CDNs/reverse proxies as well. Do not rely on clearing Web Storage on logout to handle responses that have already entered the HTTP cache.

`no-store` also does not prevent users from taking screenshots, copying content, or an over-privileged extension/malware from collecting data while the response is displayed.

### 3.8. Cookies

Cookies differ from Web Storage in that the browser can automatically send cookies based on domain, path, scheme, SameSite, and other request attributes. Cookies can be set by the server:

```http
Set-Cookie: __Host-session=RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

- `HttpOnly`: JavaScript cannot read the cookie via `document.cookie`.
- `Secure`: the browser only sends the cookie over a secure connection.
- `SameSite=Lax`: restricts the cookie in many cross-site requests; the actual choice must fit login flows and CSRF requirements.
- `Path=/`: the cookie applies across all paths of the host.
- Prefix `__Host-`: requires `Secure`, `Path=/`, and no `Domain`, helping restrict the cookie to the host that created it.

An `HttpOnly` cookie reduces the chance of session identifier theft via JavaScript. However, if XSS runs inside an authenticated page, the script can still send same-origin requests and the browser automatically attaches the cookie. Therefore, XSS prevention, CSRF tokens, or appropriate Origin/Fetch Metadata checks are still needed for state-changing actions.

`Path` is not a security boundary between applications on the same host. Avoid using `Domain=.example.com` if the cookie does not need to be shared across subdomains; host-only cookies usually have a narrower scope.

## 4. How does XSS change storage risk?

### 4.1. XSS can read same-origin data

If a page has XSS, injected code can access the storage APIs that normal JavaScript of that origin is permitted to use:

```js
// Risk illustration: reading data stored in the origin.
const profile = localStorage.getItem("profile");
const cached = sessionStorage.getItem("draft");
```

IndexedDB and Cache Storage are not immune either. Same-origin scripts can open databases, read object stores, or call the Cache API within the permissions of the document/service worker.

Therefore, switching from `localStorage` to IndexedDB does not solve the root issue of XSS being able to read the data.

### 4.2. XSS can use data without reading the secret

Even when the session identifier is in an `HttpOnly` cookie, XSS can still perform actions using the user's session:

```js
// Illustration: same-origin code sends a request; the browser attaches the cookie automatically.
fetch("/api/account/email", {
  method: "POST",
  headers: {
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ email: "attacker@example.test" })
});
```

If the server lacks appropriate CSRF/origin checks, re-authentication for sensitive actions, or business verification, the request can be processed under the active session. An `HttpOnly` cookie protects reading the cookie value; it does not stop XSS from operating the application.

### 4.3. Third-party scripts are also in the threat model

Analytics, chat widgets, tag managers, A/B testing, and CDN libraries can execute JavaScript in the document. If a script is granted execution privileges in the origin, it can generally access the DOM and Web Storage just like application scripts.

Reduce risk by:

- Reducing the number of third-party scripts and the privileges they are granted.
- Using CSP to restrict script sources, combined with appropriate nonces/hashes.
- Using Subresource Integrity (SRI) for external assets where appropriate.
- Not placing sensitive data in global objects or DOM attributes.
- Isolating untrusted applications/hosts onto separate origins when architecture permits.
- Reviewing dependencies, versions, and update procedures.

### 4.4. Protecting storage must go hand in hand with XSS prevention

Key defense layers include context-aware output encoding, avoiding HTML injection, using safe DOM APIs such as `textContent`, vetted sanitizers when rich HTML is genuinely required, CSP, Trusted Types where appropriate, and dependency controls. These layers reduce the likelihood that malicious script can run; storage design reduces the impact if one defense layer fails.

## 5. Choosing where to store data by sensitivity

### 5.1. Decision table

| Data | Typically suitable option | Avoid |
| --- | --- | --- |
| Theme, language, layout | `localStorage` or non-sensitive cookie | No complex encryption needed |
| Tab state, temporary filters | `sessionStorage` or memory | Do not store tokens alongside UI objects |
| Session identifier | Server-managed `HttpOnly; Secure; SameSite` cookie | Putting session ID in `localStorage` |
| Long-lived refresh token | BFF/session cookie design; if forced to use client OAuth, evaluate threat model and rotation mechanisms | Storing long-lived refresh tokens in Web Storage |
| Short-lived access token | Prefer keeping in memory when architecture requires a client token; consider BFF so the browser does not hold bearer tokens | Storing long-lived bearer tokens in `localStorage` |
| Non-sensitive offline data | IndexedDB/Cache Storage with expiry and quota handling | Unbounded storage without deletion/user partitioning |
| Private data needed offline | Store only with clear requirement, minimize fields, evaluate encryption and XSS risk | Assuming client-side encryption stops XSS |
| Passwords, recovery secrets | Do not store after completing authentication tasks | Storing in Web Storage, IndexedDB, or logs |

This table is a design guide, not a rigid rule for every application. Consider data type, lifetime, browser support, offline flows, and impact if the profile is accessed.

### 5.2. Prefer BFF and session cookies when appropriate

For web applications requiring login, a Backend for Frontend (BFF) architecture can keep access/refresh tokens on the server. The browser only receives a random, narrowly scoped session cookie:

```http
Set-Cookie: __Host-session=OPAQUE_RANDOM_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

The browser automatically sends the cookie to the BFF; the BFF verifies the session and calls downstream APIs using tokens kept server-side. This design reduces the exposure of long-lived bearer tokens in JavaScript storage.

Automatically sent cookies carry CSRF risk, so the BFF needs appropriate CSRF defenses: anti-CSRF tokens, policy-based `Origin`/`Referer` checks, Fetch Metadata, and `SameSite` as an additional layer. Rotate sessions after login or privilege changes, enforce idle/absolute expiration, and revoke sessions server-side on logout.

### 5.3. If the application must keep tokens on the client

Some SPAs call resource servers directly. In that case, limit the impact:

- Use short-lived access tokens with minimal scope.
- Prefer keeping access tokens in memory if the application model permits.
- Do not store long-lived refresh tokens in `localStorage` merely for convenient session recovery.
- Use Authorization Code + PKCE as guided by the identity provider.
- Implement refresh token rotation/reuse detection if supported by the provider.
- Keep tokens out of logs, URLs, crash reports, analytics, and error telemetry.
- Provide server/provider-side revocation and session compromise handling.

Memory does not stop XSS from using a token while the token is in runtime. It primarily reduces lifetime and readability after reload/profile access compared to persistent storage.

## 6. Client-side data encryption and its limits

### 6.1. Encryption at rest does not automatically solve XSS

An application can encrypt data before writing it to IndexedDB or Web Storage. This can protect the stored copy if an attacker only obtains the database files without the key. However, if the application automatically retrieves the key from the same origin and decrypts the data on page load, XSS can execute while the application is unlocked.

For example, if the key is stored next to the ciphertext in `localStorage`, anyone who obtains both can decrypt offline. If the key is a non-extractable `CryptoKey` in IndexedDB, JavaScript cannot export the raw key, yet same-origin XSS can still obtain the key object if accessible and ask Web Crypto to perform decryption on its behalf.

Client-side encryption is useful when the threat model includes accessing stored data without the ability to execute code in the unlocked origin. It does not guarantee protection against malicious script actively running in the application session.

### 6.2. Web Crypto API

The Web Crypto API provides cryptographic primitives such as AES-GCM, HMAC, ECDSA, and key derivation/import/export functions. Do not design custom algorithms or encryption modes. When encryption is needed, use standard algorithms, random IVs/nonces per specification, deliberate key management, and reviewed libraries/designs.

Illustrative example of encrypting a buffer with AES-GCM using a key supplied from a separate key management process:

```js
async function encryptWithKey(key, plaintext) {
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const encoded = new TextEncoder().encode(plaintext);

  const ciphertext = await crypto.subtle.encrypt(
    { name: "AES-GCM", iv },
    key,
    encoded
  );

  return {
    iv: Array.from(iv),
    ciphertext: Array.from(new Uint8Array(ciphertext))
  };
}
```

This example only illustrates the encryption operation. Applications must ensure each encryption with the same AES-GCM key uses a unique IV; never hardcode IVs and never reuse IVs. Store version/algorithm metadata, handle authentication errors on decryption, and maintain a key rotation process.

### 6.3. Non-extractable keys do not defeat active XSS

A non-extractable key can be generated:

```js
const key = await crypto.subtle.generateKey(
  {
    name: "AES-GCM",
    length: 256
  },
  false,
  ["encrypt", "decrypt"]
);
```

The `extractable: false` parameter prevents exporting the raw key via key export APIs. However, if XSS can invoke code in the origin, it can instruct the application to use the key to decrypt data the application is permitted to decrypt, or read the plaintext after decryption.

Do not treat a non-extractable `CryptoKey` as an absolute secure vault. Permission to use a key and permission to read plaintext are two different problems.

### 6.4. Password-derived keys

If the user enters a passphrase to unlock offline data, the application can derive a key from the password and a salt using an appropriate KDF. The salt must be random and unique per dataset; the KDF must be configured to be sufficiently expensive to slow brute-force attacks. Web Crypto supports PBKDF2; KDF selection must consider browser support and current cryptographic guidance.

This model can protect data stored on disk when someone obtaining the data lacks the passphrase. However, if XSS runs while the user enters the passphrase or while the data is unlocked, the script can steal the passphrase, invoke decryption operations, or read the plaintext. Do not store the passphrase or derived key alongside the ciphertext if the goal is protection against profile copying.

### 6.5. Encryption does not replace data minimization

The best way to reduce impact is often not storing sensitive data if the feature does not need it. If you only need to display a name, do not store the entire profile. If you only need an order status, do not cache the entire account response. If data is only needed for a few minutes, do not keep it indefinitely.

## 7. Data minimization and data classification

### 7.1. Collect for a specific purpose

Before storing, ask:

- Does the feature genuinely need this data on the client?
- Can the data be fetched from the server when needed instead of keeping a copy?
- Can only a non-sensitive identifier be stored instead of the whole record?
- Can the data be processed in memory and then discarded?
- Can precision, number of fields, or number of records be reduced?

### 7.2. Classification by sensitivity level

A simple classification:

| Level | Examples | Handling approach |
| --- | --- | --- |
| Public | Default theme, public listings | Can be cached per policy |
| Low-sensitivity internal | UI preferences, tab state | Appropriate Web Storage if needed |
| Personal | Name, email, order history | Minimize fields, limit retention, avoid unnecessary caching |
| Sensitive | Precise location, private documents, financial details | Store only when necessary; protect access and retention time |
| Authentication secrets | Passwords, refresh tokens, session secrets, recovery codes | Avoid Web Storage; use appropriate session/secret design |

Classification must align with the organization's business purposes and regulatory requirements. A field that seems low-sensitivity can become sensitive when combined with other data.

### 7.3. Avoid putting secrets in URLs and the DOM

Do not place tokens or authentication details in query strings or fragments:

```text
https://app.example.com/callback?access_token=SECRET
```

URLs can appear in history, server/proxy logs, analytics, screenshots, or `Referer` depending on policy. Use standard authentication flows and transmit credentials over appropriate channels.

Also avoid placing secrets in `data-*` attributes, hidden inputs, HTML comments, or global JavaScript objects unnecessarily. Hidden fields are only hidden visually in the UI; JavaScript and anyone with DOM access can still read them.

### 7.4. Logging and telemetry

Do not log sensitive data to:

- `console.log()` in production.
- Error messages or stack traces containing request headers/bodies.
- Analytics events, replay tools, or session recordings.
- URLs, query strings, and referrers.
- Crash reports or diagnostic bundles.
- Service worker and background sync logs.

Mask/redact data before sending telemetry. Apply retention policies and access controls to logs just as you do for primary storage.

## 8. Secure lifecycle of data in the browser

A good design explicitly defines when data is created, where it is stored, how it is used, its lifetime, how it is revoked, and how it is deleted.

### 8.1. Create — create only necessary data

- Store only the fields that the feature requires.
- Do not store passwords or secrets after authentication is complete.
- Bind explicit owner/account context to offline data.
- Record metadata such as schema version, `createdAt`, and `expiresAt` when needed.
- Do not store personal data in storage before user consent if the purpose requires consent.

### 8.2. Read — verify ownership and validity

- Verify that the data belongs to the current account.
- Validate schema and version; do not trust data merely because it resides in IndexedDB.
- Handle stale data, missing fields, or manually modified values.
- Do not pass values from storage into `innerHTML` or dynamic code execution.
- The server must still enforce authorization for sensitive actions.

Data in the browser can be modified by users, extensions, XSS, or developer tools. Never use local state as authoritative proof of authorization, amounts, or roles.

### 8.3. Update — controlled changes

- Update using explicit schema versions and migrations.
- Remove obsolete fields when no longer needed.
- Do not leave multiple cache copies holding data whose permissions have changed.
- When switching accounts, do not overwrite or mix two users' caches.
- When a session expires, disable private data reading flows.

### 8.4. Expire — true expiration

`localStorage` and IndexedDB do not automatically expire items based on an `expiresAt` field. The application must check the timestamp on read and clean up stale data:

```js
function readUnexpiredItem(key) {
  const raw = localStorage.getItem(key);
  if (!raw) return null;

  try {
    const item = JSON.parse(raw);

    if (!item || typeof item.expiresAt !== "number") {
      localStorage.removeItem(key);
      return null;
    }

    if (Date.now() >= item.expiresAt) {
      localStorage.removeItem(key);
      return null;
    }

    return item.value;
  } catch {
    localStorage.removeItem(key);
    return null;
  }
}
```

This example is for non-sensitive data. The client clock can be inaccurate or altered by the user; client-side expiry does not replace server-side expiration and revocation.

### 8.5. Logout — terminate the session and clean up data

Logout should be an ordered procedure:

1. Send a logout request to the server to revoke/invalidate the session if the model supports it.
2. The server clears the session cookie using `Set-Cookie` with matching scope attributes.
3. Stop camera, microphone, WebSockets, timers, and related background tasks.
4. Delete private data in `localStorage`, `sessionStorage`, IndexedDB, and Cache Storage by account namespace.
5. Clear in-memory state and navigate to an appropriate page.
6. Ensure back-forward cache or old tabs do not continue displaying private data without re-checking the session.

Do not simply delete the cookie on the client and consider the session revoked. If the server still accepts the old session identifier, anyone with a copy of the identifier can continue using the session until it expires.

### 8.6. Delete — remove all application-managed copies

Data may exist in multiple copies:

- Web Storage.
- IndexedDB.
- Cache Storage.
- Service worker caches.
- Tab memory.
- Downloads or user-saved files.
- Server-side sessions, caches, and synchronized replicas.

When deleting, determine the scope of data controlled by the application and delete by account/user context. Do not claim secure erase on the device unless the browser/OS/filesystem provides that guarantee. Removing a key in Web Storage does not prove that all physical copies or backups have vanished.

## 9. Pattern for managing non-sensitive data

The example below stores UI preferences with a schema version and expiration. It demonstrates validation, error handling, and cleanup; do not use it to store tokens or secrets.

```js
const UI_KEY = "ui-preferences-v1";
const UI_TTL_MS = 30 * 24 * 60 * 60 * 1000;

function saveUiPreferences(value) {
  const allowedThemes = new Set(["light", "dark", "system"]);

  if (!value || !allowedThemes.has(value.theme)) {
    throw new TypeError("Invalid theme");
  }

  const record = {
    version: 1,
    theme: value.theme,
    expiresAt: Date.now() + UI_TTL_MS
  };

  try {
    localStorage.setItem(UI_KEY, JSON.stringify(record));
  } catch (error) {
    // Storage may be blocked or out of quota.
    throw new Error("Unable to save UI preferences", { cause: error });
  }
}

function loadUiPreferences() {
  let raw;

  try {
    raw = localStorage.getItem(UI_KEY);
  } catch {
    return { theme: "system" };
  }

  if (!raw) return { theme: "system" };

  try {
    const record = JSON.parse(raw);
    const allowedThemes = new Set(["light", "dark", "system"]);

    if (
      record?.version !== 1 ||
      !allowedThemes.has(record.theme) ||
      typeof record.expiresAt !== "number" ||
      Date.now() >= record.expiresAt
    ) {
      localStorage.removeItem(UI_KEY);
      return { theme: "system" };
    }

    return { theme: record.theme };
  } catch {
    localStorage.removeItem(UI_KEY);
    return { theme: "system" };
  }
}

function clearUiPreferences() {
  try {
    localStorage.removeItem(UI_KEY);
  } catch {
    // UI preferences can fall back to default values in memory.
  }
}
```

Real-world applications must handle disabled storage, quota exceeded, or tampered data. Do not store authentication data in this record and do not use client data as the basis for server decisions.

## 10. Per-account deletion and Cache Storage

### 10.1. Namespacing data

If the application supports multiple accounts in the same browser profile, separate offline data by account namespace:

```js
function userCacheName(userId) {
  // userId must be a verified stable identifier, not self-reported UI input.
  return "private-cache-" + encodeURIComponent(userId);
}
```

Namespacing helps locate and clean up the right account's data, but it is not an authorization mechanism. Same-origin malicious code can still access caches the origin is permitted to open. The server must authenticate every request; the client must not assume a `userId` in a cache key proves identity.

### 10.2. Cleaning up an account's Cache Storage

```js
async function clearUserCaches(userId) {
  const prefix = userCacheName(userId);
  const names = await caches.keys();

  await Promise.all(
    names
      .filter(name => name === prefix || name.startsWith(prefix + "-"))
      .map(name => caches.delete(name))
  );
}
```

Delete only caches managed by the application and namespaced by convention. Do not delete shared public caches unnecessarily; also do not assume deleting Cache Storage deletes IndexedDB or Web Storage.

### 10.3. Deleting IndexedDB

You can ask the browser to delete a database:

```js
function deleteDatabase(name) {
  return new Promise((resolve, reject) => {
    const request = indexedDB.deleteDatabase(name);

    request.onsuccess = () => resolve();
    request.onerror = () => reject(request.error);
    request.onblocked = () => {
      console.warn("Close tabs using the database and try again.");
    };
  });
}
```

If another tab holds an open connection, deletion can become blocked. Applications should close connections when not needed and handle the `versionchange` event to yield to migration or deletion.

## 11. Inspecting sensitive data with DevTools

### 11.1. Application panel

Open DevTools → Application (or Storage depending on the browser):

- Local Storage: check key/value pairs and whether tokens were accidentally stored.
- Session Storage: check whether temporary data persists after reload.
- IndexedDB: inspect databases, object stores, and records.
- Cookies: inspect `HttpOnly`, `Secure`, `SameSite`, Domain, Path, and expiry.
- Cache Storage: check whether API/private responses were cached.
- Network/HTTP cache: verify private responses have appropriate `Cache-Control`, such as `no-store`, and are not unexpectedly stored by CDNs/shared caches.
- Service Workers: inspect scope and cache lifecycle.

Do not take or share screenshots containing tokens, cookie values, personal information, or real account content.

### 11.2. Console

You can check which storage keys contain data:

```js
console.table(
  Object.keys(localStorage).map(key => ({
    key,
    length: localStorage.getItem(key)?.length ?? 0
  }))
);
```

This snippet lists only key names and value lengths; it does not print contents. For applications with sensitive data, use test accounts and delete lab data after inspection.

### 11.3. Network

Check:

- Whether tokens appear in query strings or fragments.
- Whether requests send cookies with the right scope.
- Whether private API responses have appropriate cache headers.
- Whether a service worker intercepts/caches sensitive responses.
- Whether logout revokes the session server-side and clears cookies.
- Whether responses inadvertently contain more data than the UI needs.

### 11.4. Controlled XSS exposure testing

In local/staging environments using dummy data, you can simulate a same-origin script reading Web Storage:

```js
const keys = Object.keys(localStorage);
console.log("Keys accessible by same-origin script:", keys);
```

Do not send data externally. The purpose is to confirm which storage a script in the origin can see and thereby assess the impact of XSS. For `HttpOnly` cookies, attempting to read `document.cookie` will not return that cookie, but you can verify in Network that same-origin requests still attach it automatically.

## 12. Test matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| STORE-01 | Simulated XSS reads `localStorage` | Identifies data readable by same-origin scripts |
| STORE-02 | Session cookie has `HttpOnly` | JavaScript cannot read the cookie value |
| STORE-03 | XSS sends same-origin request with session cookie | Server still enforces appropriate CSRF/origin checks and authorization |
| STORE-04 | Logout on one account | Session is revoked server-side and private data is cleared |
| STORE-05 | Different account logs in on same profile | Previous user's cache and IndexedDB are not displayed |
| STORE-06 | Local data expired | Application does not use expired records |
| STORE-07 | Storage JSON tampered or invalid schema | Application discards or safely migrates it |
| STORE-08 | Browser blocks storage or quota exceeded | Fallback and appropriate notification exist |
| STORE-09 | Service worker caches private response | Cache policy does not retain data after logout |
| STORE-10 | Data in URLs or logs | No tokens/secrets or sensitive fields appear |
| STORE-11 | Non-extractable CryptoKey with active XSS | Key is not assumed to stop XSS from requesting decryption |
| STORE-12 | Browser profile copied while app is locked | Encryption protects only if keys are not in the same copy |
| STORE-13 | User revokes session on server | Subsequent requests using the old session are rejected |
| STORE-14 | Cache/IndexedDB open in another tab during deletion | Deletion handles `blocked`/`versionchange` properly |
| STORE-15 | Storage contains redundant data | Only minimal fields required for the feature are stored |
| STORE-16 | Private data reloaded from server | Server authenticates and authorizes, not trusting client cache keys |

## 13. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| `localStorage` is safe because it stays on the user's machine | Same-origin scripts can read and modify the data |
| IndexedDB is safer than localStorage against XSS | Both can be accessed by same-origin JavaScript |
| `sessionStorage` is guaranteed to be wiped immediately on tab close | Lifecycle depends on browser/page session; do not rely on it as a guarantee to wipe secrets |
| `HttpOnly` cookies prevent XSS | They prevent direct cookie reading; XSS can still use the session to send requests |
| `SameSite` replaces CSRF tokens in all cases | SameSite is one defense layer; evaluate CSRF by architecture and browser |
| Encrypting data in localStorage is enough | If keys can be obtained or used in the same origin, XSS can get plaintext |
| Non-extractable CryptoKey defeats all XSS | It prevents key export; it does not stop malicious scripts from requesting crypto operations |
| Client data can serve as an authorization source | Client storage can be altered; the server must verify permissions |
| Logout only needs to clear localStorage | Must revoke the session, clear cookies/caches/databases, and stop related tasks |
| Deleting a key equals secure erase | Browser/OS may retain copies, journals, backups, or caches |
| Cache API only holds public assets | Service workers can store private responses if code permits |
| URL fragments are never exposed | Scripts, extensions, history, or telemetry can still access URLs; do not place secrets in URLs |
| Having HTTPS protects browser data from XSS | HTTPS protects data in transit; XSS is code running inside the origin |
| Storing less data makes the app inconvenient | Selective caching, time limits, and reloading when needed can be used |

## 14. Secure storage design checklist

- [ ] Inventory data and classify sensitivity levels.
- [ ] Define the threat model: XSS, third-party scripts, shared devices, malware, and profile backups.
- [ ] Store client data only when there is a clear purpose.
- [ ] Do not store passwords, recovery secrets, or long-lived refresh tokens in Web Storage.
- [ ] Prefer BFF and `HttpOnly; Secure; SameSite` session cookies when appropriate.
- [ ] Restrict cookies with host-only or `__Host-` when possible; avoid unnecessarily broad Domains.
- [ ] Protect cookie-authenticated requests with appropriate CSRF defenses.
- [ ] Use memory for short-lived data when architecture allows, while still treating XSS as an adversary.
- [ ] Set expiry on offline data and check expiry on read.
- [ ] Namespace caches by user/account and clean up on account switch.
- [ ] Do not cache private responses without an explicit requirement and policy.
- [ ] Inspect HTTP cache separately from Cache Storage; set `Cache-Control: no-store` for sensitive responses when appropriate.
- [ ] Do not put tokens/secrets in URLs, DOM attributes, console, or telemetry.
- [ ] Use Web Crypto only with standard algorithms and reviewed key management.
- [ ] Do not treat encryption at rest or non-extractable keys as an XSS defense.
- [ ] Implement server-side logout/revocation, scoped cookie deletion, and browser storage cleanup.
- [ ] Handle service workers, IndexedDB, Cache Storage, and other tabs during cleanup.
- [ ] Inspect via DevTools with dummy data; do not share secrets in screenshots.
- [ ] Verify the server always authenticates and authorizes actions rather than trusting client data.

### Key takeaways

**Browser storage is the origin's data area, not an XSS-proof secret vault.** Same-origin JavaScript can read Web Storage, IndexedDB, and Cache Storage; `HttpOnly` cookies prevent reading cookie values but do not prevent XSS from using the session to send requests. Client-side encryption can protect data copies when keys are kept independently and the application is locked, but it does not protect plaintext from actively running malicious scripts. Minimize stored data, choose storage by purpose, limit lifetime, protect sessions on the server, and design logout/revocation/deletion for every application-managed copy.
