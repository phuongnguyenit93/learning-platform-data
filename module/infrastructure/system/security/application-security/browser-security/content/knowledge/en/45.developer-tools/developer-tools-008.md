# Clearing Sensitive Data Using Developer Tools

## 1. Why Know How to Clear Sensitive Data?

During web application development and testing, browsers may retain far more data than what is visible on the page: login session cookies, tokens, user details, form data, `IndexedDB` records, Cache Storage, HTTP cache responses, Console logs, and request/response contents in the Network panel. Some data is stored intentionally by the application; other data is kept by the browser, service workers, or monitoring tools to support operation.

When sharing test machines, switching accounts, handling incidents, or preparing an environment for handoff, leftover data can leak information or cause subsequent test runs to accidentally reuse stale state. Developer Tools lets you inspect and clear many types of data per origin while also verifying what the application actually deleted.

However, clearing actions in DevTools have specific scopes. Clearing the request list in Network clears only what is displayed in the panel; it does not revoke sent requests, delete server logs, or automatically clear cookies or `IndexedDB`. Clearing site data also does not delete copies of data residing on the backend, analytics, proxies, backups, or logging systems.

This lesson guides you through identifying where data is stored, choosing the right clearing action, and verifying the result. Practice in a local/staging environment with dummy data. If investigating a security incident, follow evidence-preservation procedures before clearing related logs or state.

After this lesson, you can:

- Distinguish data shown in DevTools panels from data stored by the browser.
- Clear Network logs and Console output within the right scope.
- Clear cookies, `localStorage`, `sessionStorage`, and `IndexedDB` by origin.
- Clear Cache Storage and manage Service Workers.
- Distinguish site data from HTTP cache, history, downloads, and saved passwords.
- Use Application → Storage to inspect and clear site data.
- Verify the application does not recreate sensitive data after deletion.
- Design logout and account-switch flows that clear client state properly.
- Recognize data that persists in server-side systems after browser deletion.

## 2. Identifying Where Data Resides

Before clearing, classify the data. Each location has different actions and scope:

| Storage / Display Location | Examples | Tool / Action |
| --- | --- | --- |
| Network panel | Request URLs, headers, payloads, response previews | Clear network log; close DevTools; avoid exporting HARs containing secrets |
| Console panel | Logs, objects, tokens accidentally printed | Clear console; disable Preserve log; fix logging source |
| Cookies | Session IDs, refresh cookies, preferences | Application → Storage → Cookies |
| Web Storage | `localStorage`, `sessionStorage` | Application → Local Storage/Session Storage or Clear site data |
| IndexedDB | Business caches, offline records, user profiles | Application → IndexedDB or Clear site data |
| Cache Storage | Responses cached by service worker/app | Application → Cache Storage |
| Service Worker | Script controlling requests/offline behavior | Application → Service Workers → Unregister |
| HTTP cache | CSS, JS, images, and cacheable responses | Network → Disable cache / Empty cache and hard reload or browser settings |
| Browser history/downloads | Visited URLs, downloaded filenames | Browser history/downloads UI or privacy settings |
| Backend/observability | Account records, API logs, APM traces | API/admin workflows and system retention controls |

### 2.1 One Piece of Data Can Have Multiple Copies

For example, an access token may exist in JavaScript memory, `localStorage`, request `Authorization` headers, Console logs, and APM traces if logged improperly. Clearing `localStorage` does not remove the token variable currently sitting in the active tab's memory. Clearing the Network panel does not revoke the token on the backend.

Start by asking: what data needs deletion, where is it stored, who has access, and which systems may have received a copy? The answers determine the scope of action.

### 2.2 Origin and Storage Scope

Web Storage, `IndexedDB`, and many storage APIs are scoped by origin, typically consisting of scheme, host, and port. For example:

```text
https://app.example.test
https://app.example.test:8443
http://app.example.test
https://files.example.test
```

are treated as different origins. Clearing data for one origin does not mean another origin's data was cleared. Some browsers also partition storage by top-level site or context; third-party data may live in a separate partition.

## 3. Preparation Before Clearing

Before taking action:

1. Confirm you are in the right browser profile and right origin.
2. Identify whether this is local/staging or production.
3. Note the data types and targets to clear.
4. If bug reproduction is needed, save request IDs and non-sensitive metadata before clearing.
5. Do not copy tokens, cookies, or passwords into tickets/chats as evidence.
6. Check whether other tabs or service workers are actively rewriting data.

### 3.1 Use Dummy Data When Testing

Create test accounts and unprivileged canary values, such as `DEVTOOLS_CANARY_42`. Do not put real access tokens, session cookies, or customer data into labs. You can verify clearing operations by searching for the canary string in storage and confirming it is gone afterward.

### 3.2 Notes on Shared Profiles

Browser profiles can contain data from many websites and accounts. Avoid using buttons that wipe all browsing data if the goal is only to clear data for a single origin. On shared machines, prefer dedicated test profiles and clear teardown procedures.

## 4. Clearing the Request List in the Network Panel

The Network panel displays requests captured during a DevTools session. Each entry can contain URLs, request headers, cookies, query strings, request payloads, response bodies, timings, and initiators.

### 4.1 Clear Network Log

In Chrome DevTools:

1. Open DevTools with F12 or Ctrl+Shift+I.
2. Select the **Network** tab.
3. Stop or complete the operation under test if you need to keep metadata for analysis.
4. Click the Clear network log button (the clear icon on the Network toolbar).
5. Confirm the current request list is empty.

This clears entries currently shown in the Network panel. It does not delete data already sent to the server, browser storage, cookies, caches, or server access logs.

### 4.2 Preserve Log

The **Preserve log** option keeps requests when the page navigates or reloads. If enabled, old requests can continue appearing after navigation, making testers think data was not cleared.

- Turn off Preserve log when starting a clean observation session.
- Clear the network log before reproducing.
- Recheck after navigation to distinguish new requests from retained entries.

### 4.3 Disable Cache Is Not Clearing Cache

The **Disable cache** checkbox in the Network panel causes the browser to bypass the HTTP cache while DevTools is open according to browser behavior. It is useful for testing fresh resource loading, but it does not clear all stored caches.

To clear the HTTP cache, use Empty cache and hard reload or browser privacy settings. Deletion methods and scope may vary by browser version.

### 4.4 HAR Exports Can Contain Sensitive Data

HAR exports can include URLs, queries, request/response headers, cookies, and payloads. Do not share raw HAR files without inspecting and stripping sensitive data. Enable sanitization options when supported by the tool, then still review the exported file before sending.

## 5. Clearing Content in the Console

The Console commonly shows application logs, warnings, exceptions, objects, and values printed by developers. If code accidentally runs `console.log(token)` or prints an entire request object, secrets can appear here.

### 5.1 Clear Console

1. Select the **Console** tab.
2. Click Clear console or use the browser's shortcut.
3. Turn off **Preserve log** if you do not want logs to persist across navigations.
4. Reload or repeat the action to observe fresh logs.

Clear Console clears only the content displayed in the panel. It does not fix source code, delete logs sent to telemetry, or delete data stored by the application in storage.

### 5.2 The `console.clear()` Statement

In JavaScript, `console.clear()` requests clearing the Console:

```javascript
console.clear();
```

This is a UI helper for debugging, not a secure secret-erasure mechanism. Browsers may retain logs when Preserve log is on or per DevTools-specific behavior.

### 5.3 Preventing Sensitive Data from Reappearing

Do not log:

- Passwords, OTPs, access/refresh tokens, or session IDs.
- `Cookie` headers, `Authorization` headers, and private keys.
- Full request/response objects when they may contain credentials.
- Form bodies or unnecessary personal profiles.

Instead, log request IDs, route templates, status codes, durations, and error codes. Redaction must happen before logs are forwarded to collectors/APM.

## 6. Clearing Data via Application → Storage

The **Application** tab is a convenient place to inspect many types of site data.

In Chrome DevTools:

1. Select **Application**.
2. Open the **Storage** group.
3. Inspect storage usage and active storage types.
4. Click **Clear site data** to clear browser-supported site data within the current scope.
5. Reload the page and check whether the application recreates the data.

Displayed items may vary by browser/version. Clear options typically cover cookies, local/session storage, `IndexedDB`, Cache Storage, and other site data types. HTTP cache, browser history, download history, saved passwords, and server-side data may require separate actions.

### 6.1 Selecting the Right Origin

The Application panel displays storage per origin or storage partition. Verify host, scheme, and port before clearing. If the app uses multiple subdomains, clearing `app.example.test` does not automatically clear `files.example.test`.

### 6.2 Rechecking After Clear Site Data

After clearing:

- Reopen Cookies, Local Storage, Session Storage, IndexedDB, and Cache Storage.
- Confirm target data is gone.
- Reload the page and watch Network to see whether the app calls APIs that restore state.
- Inspect Service Workers if offline caches still serve old content.

Clear site data is a broad action for the selected origin. It can log the user out, wipe offline data, or lose unsynced state. Perform it only when deletion scope is clear.

## 7. Clearing Cookies in the Application Panel

Cookies can hold session IDs, refresh credentials, CSRF tokens, or preferences. Under Application → Storage → Cookies:

1. Select the relevant origin/domain.
2. View the cookie list and attributes.
3. Select the target cookie.
4. Use Delete or Clear to remove selected/origin cookies.
5. Reload and check whether `Set-Cookie` responses recreate the cookie.

### 7.1 `HttpOnly` Cookies

`HttpOnly` stops JavaScript from accessing a cookie via `document.cookie`, but does not make the cookie invisible to all browser administration tools. DevTools can display and allow deleting cookies in the Application panel. This is a browser-side action; server sessions may remain valid if the backend has not revoked them.

### 7.2 Cookie Scope

Cookies are identified by attributes including name, domain/host, path, and partition context. A cookie with the same name can exist under a different path or scope. When checking for leftover cookies, review the entire list and attributes rather than searching by name alone.

### 7.3 Deleting Cookies Is Not Server-Side Logout

Deleting a cookie stops the browser from sending that value in subsequent requests. If the server still accepts the exposed session ID, an attacker can keep using a copy of the session. Secure logout requires a server-side endpoint to revoke/invalidate the session, followed by deleting cookies in the browser with the matching scope.

### 7.4 Cookies Can Be Recreated

After deletion, reloading or calling an API can receive a fresh `Set-Cookie`. If a cookie reappears, identify the request/response creating it and inspect login, refresh, or session-bootstrap flows.

## 8. Clearing `localStorage` and `sessionStorage`

In the Application panel:

1. Open **Local Storage** or **Session Storage**.
2. Select the origin.
3. View keys/values to delete.
4. Select a row to delete or use Clear all for that storage.
5. Reload and verify the application can no longer read old values.

### 8.1 Clearing via Console

In the Console of the exact origin:

```javascript
// Clear all localStorage for the current origin.
localStorage.clear();

// Clear all sessionStorage for the current tab/browsing context.
sessionStorage.clear();

// Delete only one key if you know the exact key to remove.
localStorage.removeItem("profile-cache");
sessionStorage.removeItem("draft-form");
```

These commands affect only the current origin's storage. Do not run them from a different tab expecting to clear the application origin's data. When removing a specific key, prefer `removeItem()` to preserve other data.

### 8.2 Differences Between `localStorage` and `sessionStorage`

| Property | `localStorage` | `sessionStorage` |
| --- | --- | --- |
| Scope | Origin | Origin and tab/top-level browsing context |
| Lifetime | Across reloads and usually across browser restarts | Usually ends when the tab/window closes |
| Cross-tab sharing | Tabs of the same origin can access the same storage area | Each tab has its own storage area; tabs opened with opener have special initialization rules |
| Deletion API | `clear()`, `removeItem()` | `clear()`, `removeItem()` |

Do not assume closing a tab deletes all sensitive data. `localStorage` persists longer; `IndexedDB` and Cache Storage do not disappear when a tab closes either.

### 8.3 JavaScript Memory Can Still Hold Data

`localStorage.clear()` does not erase JavaScript variables already read earlier:

```javascript
const token = localStorage.getItem("access-token");
localStorage.clear();

// The token variable still exists in the current runtime's memory.
console.log(Boolean(token));
```

After logout, the application must clear in-memory state, stop timers/refresh loops, abort in-flight requests as appropriate, and navigate to a logged-out state. Reloading or closing the tab ends the current runtime, but does not revoke credentials on the server side.

## 9. Clearing `IndexedDB`

`IndexedDB` stores structured data and can contain offline records, drafts, API caches, or profiles. Under Application → IndexedDB:

1. Expand the origin's database.
2. Select the object store to inspect.
3. Browse records and locate target data.
4. Delete specific records if only certain items need removal.
5. Delete the database if you want to reset that database's entire state.
6. Reload and check whether the application creates new databases or records.

### 9.1 Deleting a Database via Console

```javascript
function deleteDatabase(name) {
  return new Promise((resolve, reject) => {
    const request = indexedDB.deleteDatabase(name);
    request.onsuccess = () => resolve();
    request.onerror = () => reject(request.error);
    request.onblocked = () => {
      console.warn("Close other tabs/connections before deleting", name);
    };
  });
}

await deleteDatabase("app-cache");
```

Database names must be taken from the Application panel or application documentation. Do not guess names and do not delete databases of other origins.

### 9.2 Blocked Deletion

`IndexedDB` may hold open connections from the current tab, other tabs, or workers. When unclosed connections exist, deletion can fire `blocked` and remain incomplete. Close related tabs/workers or have the application handle `versionchange` events to close connections.

Do not report deletion as successful merely because `deleteDatabase()` was called. Wait for `onsuccess`, handle `onerror`, and recheck the database list.

### 9.3 Deleting a Database Can Lose Unsynced Data

Offline apps may store changes not yet sent to the server in `IndexedDB`. Deleting the database can lose those changes. Before clearing, inspect sync status and recovery policy; use this action only when data can be regenerated or has already been handled.

## 10. Clearing Cache Storage

Cache Storage is commonly used by Service Workers or web apps to store responses for offline behavior. It differs from the browser's HTTP cache.

Under Application → Cache Storage:

1. Select a cache name.
2. Inspect stored requests/responses.
3. Delete specific entries or delete the cache.
4. Check remaining cache names.
5. Reload and see whether the service worker recreates caches.

### 10.1 Clearing Caches via Console

```javascript
async function clearAppCaches() {
  const names = await caches.keys();
  await Promise.all(names.map((name) => caches.delete(name)));
  return names;
}

const removedCacheNames = await clearAppCaches();
console.log("Deleted Cache Storage entries:", removedCacheNames.length);
```

This snippet deletes all Cache Storage caches for the current origin. Run it only in test profiles once you have confirmed offline data does not need to be retained. In real apps, delete specific cache names or use the app's versioned cache cleanup.

### 10.2 Clearing Cache Storage Does Not Clear HTTP Cache

A response can be stored in both Cache Storage and the HTTP cache simultaneously. Clearing one does not guarantee the other is empty. When investigating stale content, check Application → Cache Storage, Network cache behavior, and response headers such as `Cache-Control`.

## 11. Unregistering Service Workers

A Service Worker can intercept requests, return responses from Cache Storage, and remain active when no tab is visible. When clearing site data or changing caches, check workers:

1. Open Application → Service Workers.
2. Check registration, scope, and worker state.
3. Click **Unregister** if you want to remove the origin's registration in a test environment.
4. Reload the page to check whether the worker re-registers.

### 11.1 Unregister Does Not Automatically Clear All Caches

Unregistering a Service Worker should not be treated as clearing Cache Storage. Inspect and clear caches separately if the goal is removing offline data. Tabs already controlled by the worker may remain in their old state until reloaded/closed and the worker lifecycle finishes.

### 11.2 The Application May Re-Register the Worker

If app code still calls `navigator.serviceWorker.register()`, the worker can reappear after reload. To verify teardown, locate the registration source and confirm the app does not reinitialize it in the test environment.

### 11.3 Unregistering Workers via Console

```javascript
const registrations = await navigator.serviceWorker.getRegistrations();
const results = await Promise.all(
  registrations.map((registration) => registration.unregister())
);

console.log("Unregistered:", results.filter(Boolean).length);
```

This command affects registrations within the current origin's scope. It does not clear Cache Storage, `IndexedDB`, or cookies. Check the results and reload to verify.

## 12. Clearing the HTTP Cache

The HTTP cache stores responses per HTTP and browser caching rules. It typically holds CSS, JavaScript, images, fonts, or cacheable GET responses. This cache differs from Cache Storage managed by the application/service worker.

### 12.1 Empty Cache and Hard Reload

In Chrome, you can:

1. Open DevTools.
2. Click-and-hold or right-click the browser's Reload button.
3. Select **Empty cache and hard reload** if the option appears.

This is useful when testing fresh resource downloads. It does not delete cookies, `localStorage`, `IndexedDB`, or server logs.

### 12.2 Disable Cache

Network → **Disable cache** normally applies only while DevTools is open. It bypasses the HTTP cache on subsequent test loads, but does not mean cached data has been wiped from the profile.

### 12.3 Cache-Control

The server determines cacheability via response headers. For responses containing private information or credentials, consider:

```http
Cache-Control: no-store
```

`no-store` instructs caches not to store the response per HTTP caching semantics. It does not delete previously stored copies and does not replace clearing Cache Storage managed by JavaScript.

## 13. History, Downloads, and Browser Profile Data

Application → Storage does not manage all browser data. The following items may need actions in browser settings:

| Data | Common Management Location |
| --- | --- |
| Browsing history | History page or Clear browsing data |
| Download history | Downloads page |
| Downloaded files | Filesystem; delete files using OS tools |
| Saved passwords/passkeys | Password manager/browser settings |
| Autofill/form data | Privacy/autofill settings |
| Site permissions | Site settings |
| Cached images/files | Clear browsing data or browser cache controls |

Deleting download history does not delete downloaded files from the filesystem. Deleting files from the filesystem does not necessarily remove download history entries either. The two have different scopes.

### 13.1 Clear Browsing Data by Time Range

Browsers usually let you pick a time range such as last hour, last 24 hours, last 7 days, or all time, and choose which data types to delete. Read checkboxes carefully before confirming; selecting the wrong ones can wipe saved passwords, history, or data across many websites.

### 13.2 Dedicated Profiles for Testing

A dedicated browser profile helps isolate data between projects and accounts. When a test session finishes, you can clear site data or discard the test profile per environment policy. There is no need to use a personal profile to test logout, storage resets, or cookie scopes.

## 14. Server-Side Data Cannot Be Cleared with DevTools

DevTools manages only data that the browser profile or current page can observe or manipulate. Once a request reaches the server, copies may exist in:

- Business databases and object storage.
- Backend session stores, token stores, and caches.
- Access logs on web servers, reverse proxies, CDNs, and WAFs.
- APM traces, error reporting, analytics, and session replay.
- Message queues, event streams, data warehouses, and SIEMs.
- Snapshots, backups, archives, and exports.

Deleting cookies or `localStorage` does not erase these copies. Clearing Network logs does not recall sent requests either. To delete account data, use APIs or administrative workflows provided by the application; to delete logs, follow the logging system's retention policy and procedures.

### 14.1 Revoking Sessions and Tokens

Proper logout typically requires:

1. Calling the logout/revoke endpoint with the active session.
2. Backend invalidating the session or refresh token family per policy.
3. Backend sending expired cookies matching the exact name, path, and domain scope.
4. Frontend clearing tokens/state in memory and application-managed storage.
5. Frontend clearing caches holding private data and stopping background tasks.
6. Navigating to a logged-out page and confirming subsequent requests no longer use old credentials.

Clearing cookies only in DevTools can leave the server-side session valid. Clearing access tokens only in the browser still allows copied tokens to be used until they expire or are revoked.

### 14.2 Deleting User Data

Account data deletion requests must be processed on the backend per product/legal workflows. The backend may need to delete or anonymize data across databases, object storage, search indexes, and downstream systems; backups may follow separate retention cycles.

Do not use DevTools to assume a data deletion request is complete. Verify status through dedicated API/admin workflows and confirm processed data scope per policy.

### 14.3 Preserving Evidence During Incident Investigation

If investigating token leakage, account compromise, or anomalous behavior, do not rush to wipe logs or Network evidence. Record request IDs, timestamps, actors, and non-sensitive metadata per the incident process. Preserve logs in authorized systems, revoke credentials when needed, and restrict access to exposed data.

## 15. Designing Logout and Cleanup in the Application

DevTools is helpful for testing, but the application must have consistent cleanup logic. A logout flow should not delete one key while leaving other copies intact.

### 15.1 Deleting Application-Owned Keys

If the application uses a defined set of keys, delete each explicitly:

```javascript
function clearClientAuthState() {
  localStorage.removeItem("access-token");
  localStorage.removeItem("user-profile");
  sessionStorage.removeItem("oauth-state");
  sessionStorage.removeItem("pkce-verifier");
}
```

Key names are illustrative. The application must track its actual keys and avoid deleting data not owned by the module logging out.

### 15.2 Clearing Private Caches

If the app stores private responses in Cache Storage, use versioned cache names and delete the right cache:

```javascript
async function clearPrivateCache() {
  await caches.delete("private-api-v3");
}
```

Do not delete shared static caches unnecessarily; doing so can force the app to re-download all assets and harm offline experience.

### 15.3 Stopping Workers and Background Tasks

Logout should account for:

- Web Workers holding data in memory.
- Service Workers managing caches or background sync.
- Token refresh timers and polling.
- Open WebSockets/EventSources.
- In-flight requests and retry queues.
- `BroadcastChannel`/`storage` events across tabs.

Cross-tab logout notifications should transmit only event signals such as `LOGOUT`; never send tokens or cookies over the channel. Each tab must clear in-memory state and stop subsequent requests.

### 15.4 Cookies Must Be Cleared by the Server

JavaScript cannot delete `HttpOnly` cookies using `document.cookie`. The server should return expired `Set-Cookie` headers with the matching cookie name and appropriate scope. If cookies with the same name exist under different paths/domains, each must be handled properly.

## 16. Lab: Creating Canary Data and Clearing It with DevTools

Run the lab on a local/staging origin with dummy data. Do not use real credentials.

### 16.1 Creating Test Data

Open the Console on a local HTTPS or localhost page and run:

```javascript
localStorage.setItem("lab-secret", "DEVTOOLS_CANARY_42");
sessionStorage.setItem("lab-session", "DEVTOOLS_CANARY_42");

const dbRequest = indexedDB.open("devtools-lab", 1);
dbRequest.onupgradeneeded = () => {
  dbRequest.result.createObjectStore("records", { keyPath: "id" });
};
dbRequest.onsuccess = () => {
  const db = dbRequest.result;
  const tx = db.transaction("records", "readwrite");
  tx.objectStore("records").put({
    id: "sample-1",
    value: "DEVTOOLS_CANARY_42"
  });
  tx.oncomplete = () => db.close();
};

const cache = await caches.open("devtools-lab-cache");
await cache.put(
  "/lab-canary",
  new Response("DEVTOOLS_CANARY_42", {
    headers: { "Content-Type": "text/plain" }
  })
);
```

### 16.2 Confirming Data Exists

1. Application → Local Storage: find key `lab-secret`.
2. Application → Session Storage: find key `lab-session`.
3. Application → IndexedDB → `devtools-lab` → `records`: find record `sample-1`.
4. Application → Cache Storage → `devtools-lab-cache`: inspect entry `/lab-canary`.
5. Network and Console: observe lab requests/logs if generated.

### 16.3 Clearing Each Type

- Delete both Web Storage keys in the Application panel.
- Delete the `devtools-lab` database after closing connections.
- Delete the `devtools-lab-cache` cache.
- Clear Network logs and Console output.
- Reload and verify none of the items remain.

You can use the Console to verify:

```javascript
console.log(localStorage.getItem("lab-secret"));
console.log(sessionStorage.getItem("lab-session"));
console.log(await caches.keys());
```

Expected results are `null`, `null`, and a cache list without `devtools-lab-cache`. Check IndexedDB in the Application panel to confirm the database was deleted.

### 16.4 Testing Clear Site Data

Recreate the canary data, then use Application → Storage → Clear site data. Reload the page and recheck each storage type. If data reappears, locate the initialization code or service worker seeding the data.

## 17. Post-Deletion Verification Workflow

A clearing action is complete only after verifying the result and knowing whether data is recreated:

1. Identify origin and profile before clearing.
2. Clear the targeted storage/panel.
3. Reload or open a new tab in the same profile.
4. Verify the Application panel no longer contains target cookies/storage/caches.
5. Check Service Worker registrations and Cache Storage.
6. Watch Network to see whether APIs restore state or `Set-Cookie` sets fresh cookies.
7. Check Console to ensure old logs are not retained by Preserve log.
8. Log out/log in with another test account to confirm no state leaks between users.
9. If server-side deletion is required, verify through separate API/admin workflows.

### 17.1 Distinguishing Deleted Data from Recreated Data

If a key disappears immediately after Clear site data yet reappears after reload, the application may have fetched state from the backend or run initialization code. This does not necessarily mean clearing failed. Check the timestamp of reappearance, initiator, and related requests to find the regeneration source.

### 17.2 Checking Other Tabs

`localStorage` and certain cookies can be shared across tabs of the same origin. Another tab may rewrite data after the current tab cleared it. Close or reload test tabs, stop workers, and recheck once the environment stabilizes.

## 18. Common Misconceptions

| Misconception | Reality | How to Verify |
| --- | --- | --- |
| Clear Network log deletes requests from server | Clears only entries in the panel. | Check server logs/request IDs in authorized systems. |
| Clear Console deletes telemetry logs | Cleans only the Console UI. | Check loggers/collectors and source code. |
| Clearing `localStorage` clears tokens in memory | JavaScript variables remain in runtime. | Test logout state and reload/close tab. |
| Deleting cookies is complete logout | Server-side session may remain active. | Call revoke/logout and test old credentials in test env. |
| Unregistering a Service Worker clears Cache Storage | Cache Storage is a separate store. | Check Application → Cache Storage. |
| Disable cache clears HTTP cache | Usually only bypasses cache while DevTools is open. | Use Empty cache and hard reload or browser settings. |
| Clear site data deletes everything in browser | History, downloads, saved passwords, and server data may remain. | Check each location per goal. |
| Deleting download history deletes files | Files remain on the filesystem. | Check the downloads directory. |
| Clearing one origin clears subdomains too | Origins/storage partitions differ. | Check scheme, host, port, and partition. |
| Clearing browser data revokes leaked tokens | Copied tokens may still be usable. | Revoke tokens/sessions on the backend. |

## 19. Review Checklist for Clearing Sensitive Data

- [ ] Identified the exact browser profile, origin, and storage partition.
- [ ] Network logs cleared if sensitive request metadata was displayed.
- [ ] Preserve log checked and turned off when navigation history is no longer needed.
- [ ] Console output cleared and source code does not log credentials.
- [ ] Cookies checked by name, domain/host, path, and partition.
- [ ] `HttpOnly` session cookies cleared via appropriate browser/server flow.
- [ ] `localStorage` and `sessionStorage` inspected.
- [ ] `IndexedDB` records/databases deleted and verified unblocked.
- [ ] Cache Storage cleared for the right caches.
- [ ] Service Workers unregistered if required by goal; caches handled separately.
- [ ] HTTP cache handled with the appropriate action.
- [ ] History, downloads, saved passwords, and filesystem files clearly distinguished.
- [ ] Application does not unexpectedly recreate data after reload.
- [ ] Logout revoked sessions/tokens on the server side.
- [ ] Backend/logging/backup deletion handled via separate processes when needed.
- [ ] Canary data no longer present in any checked browser location.

## 20. Self-Check Questions

1. How does Clear Network log differ from Clear site data?
2. Why can sent requests not be recalled by clearing the Network panel?
3. How does Preserve log affect observing requests after navigation?
4. Why can HAR exports contain credentials?
5. What does `HttpOnly` prevent JavaScript from doing, and what can DevTools do with cookies?
6. How do `localStorage` and `sessionStorage` differ in scope and lifecycle?
7. Why does clearing `localStorage` not remove token variables in memory?
8. In what situations can `IndexedDB` deletion be blocked?
9. How does Cache Storage differ from the HTTP cache?
10. Does unregistering a Service Worker automatically clear Cache Storage?
11. Why does deleting cookies not replace server-side session revocation?
12. Does Clear site data delete browser history and downloaded files?
13. What should be done when data reappears after reload?
14. Why should logs not be cleared while preserving incident evidence?

## 21. Summary

Developer Tools lets you inspect and clear many types of browser data per origin: cookies, `localStorage`, `sessionStorage`, `IndexedDB`, Cache Storage, and Service Worker state. Network and Console panels can also retain sensitive URLs, payloads, response previews, or logs in the debugging UI. Each action has its own scope: clearing panels does not clear browser storage; clearing Cache Storage does not clear the HTTP cache; unregistering a Service Worker does not guarantee caches were deleted.

Before clearing, confirm the exact profile, origin, data types, and risk of losing unsynced state. After clearing, reload and check whether data is recreated by code, service workers, or the backend. Use canary data in labs to verify without putting real credentials into test environments.

DevTools cannot delete copies on the backend, APM, CDN, SIEM, backups, or filesystem. Logout must revoke sessions/tokens on the server side, clear cookies with matching scope, and clean up client-side state. When handling incidents, preserve evidence per procedure before clearing. Effectively clearing sensitive data requires identifying exact storage locations, clearing the right layers, and verifying results across every related system.

## 22. References

- [Chrome DevTools: View and edit storage](https://developer.chrome.com/docs/devtools/storage/)
- [Chrome DevTools: Network panel](https://developer.chrome.com/docs/devtools/network/)
- [Chrome DevTools: Console overview](https://developer.chrome.com/docs/devtools/console/)
- [MDN: Storage.clear()](https://developer.mozilla.org/docs/Web/API/Storage/clear)
- [MDN: IndexedDB API](https://developer.mozilla.org/docs/Web/API/IndexedDB_API)
- [MDN: CacheStorage](https://developer.mozilla.org/docs/Web/API/CacheStorage)
- [MDN: ServiceWorkerRegistration.unregister()](https://developer.mozilla.org/docs/Web/API/ServiceWorkerRegistration/unregister)
- [MDN: HTTP caching](https://developer.mozilla.org/docs/Web/HTTP/Caching)
- [MDN: Clear-Site-Data header](https://developer.mozilla.org/docs/Web/HTTP/Headers/Clear-Site-Data)
