# Background Scripts: Background Service Workers in Manifest V3 Extensions

In a browser extension, a background script handles events independent of whether the user currently has a popup or a specific extension page open. With Manifest V3, Chrome uses an **extension service worker** as the background context. The service worker is started by the browser when there is an event to handle and can be terminated when idle; it is not a continuously running process.

Unlike Manifest V2 background pages, an extension service worker has no DOM, no `window`, and cannot rely on global variables to store long-term state. It registers event listeners at the top level, handles messages, alarms, tab/action events, and eligible network events, and persists state needed across restarts in `chrome.storage` or IndexedDB.

This lesson belongs to the **Browser extension** chapter, under the topic **Background script**, within **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**: analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practicing defense against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real behavior.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish legacy background pages from Manifest V3 extension service workers.
2. Explain event-driven lifecycles, cold starts, and why a worker can be terminated.
3. Declare a background service worker in the manifest.
4. Register event listeners synchronously at the top level so the browser can wake the worker.
5. Persist long-term state using `chrome.storage` or IndexedDB.
6. Use `chrome.alarms` instead of timers that must survive worker restarts.
7. Design secure message passing between popup, content scripts, and the background worker.
8. Verify message sender, tab, frame, origin, and schema.
9. Apply `permissions`, `host_permissions`, and `activeTab` following the principle of least privilege.
10. Understand network privilege differences between extension service workers and content scripts.
11. Protect the extension from XSS, code injection, untrusted data, and secret exposure.
12. Debug and test cold starts, alarms, messages, and storage using DevTools.

## 2. Background Scripts in Manifest V3

An extension typically has multiple execution contexts:

| Context | Responsibility | Security Characteristics |
| --- | --- | --- |
| Popup | Short-lived UI when the user clicks the icon | Can close at any time; do not use to hold long-term state. |
| Options page | Extension configuration | Extension page with manifest permissions; protect forms and configuration data. |
| Content script | Read/interact with web page DOM | Runs in an isolated world but shares the DOM with the page; page data is untrusted. |
| Background service worker | Coordinate events, messages, storage, APIs, and network | Holds extension privileges but has no DOM/`window`; lifecycle managed by browser. |
| Offscreen document | Perform specific tasks requiring a DOM when API permits | Extension document with its own lifecycle and creation reason; not an arbitrary substitute for background workers. |

### Manifest V2 and Manifest V3

Manifest V2 commonly used background pages or event pages. Manifest V3 moves Chrome's background logic to an extension service worker.

| Characteristic | Legacy Background Page | MV3 Extension Service Worker |
| --- | --- | --- |
| Runtime | Longer-lived page/context | Event-driven, can stop and restart |
| DOM | Background page has a DOM | No DOM or `window` |
| Global variables | Persist for the page lifetime | Exist only within a single worker instance |
| Timers | Timers follow page lifecycle | Must not rely on timers to keep the worker alive |
| Persistent state | Could rely on page state (discouraged for important data) | Use storage/IndexedDB |
| Network | Per extension and browser permissions | Per extension permissions and service worker APIs |

Do not port a background page verbatim to MV3. Code must be designed to handle an event independently, read persisted state when needed, and write results before the event finishes.

## 3. Declaring a Background Service Worker

Manifest V3 declares the worker in `background.service_worker`:

```json
{
  "manifest_version": 3,
  "name": "Browser Security Lab",
  "version": "1.0.0",
  "description": "Extension demonstrating a background service worker",
  "permissions": [
    "storage",
    "alarms",
    "activeTab",
    "scripting"
  ],
  "host_permissions": [
    "https://api.example.test/*"
  ],
  "background": {
    "service_worker": "service-worker.js"
  },
  "action": {
    "default_title": "Check current page"
  },
  "content_scripts": [
    {
      "matches": [
        "https://app.example.test/*"
      ],
      "js": [
        "content.js"
      ],
      "run_at": "document_idle"
    }
  ]
}
```

This is a minimal manifest for learning. Production extension permissions must be restricted to required features; never copy broad host permissions into production.

### service_worker Path

- Relative path to a JavaScript file inside the extension package.
- The file must be bundled with the extension.
- Do not load the worker file from a remote host.
- The worker can use JavaScript modules if declared with a module configuration supported by the target browser.
- Do not use dynamic imports or remote code loading mechanisms as a way to update extension logic.

Example module declaration in Chrome:

```json
{
  "manifest_version": 3,
  "name": "Module Worker Example",
  "version": "1.0.0",
  "background": {
    "service_worker": "service-worker.js",
    "type": "module"
  }
}
```

With module workers, use static imports from packaged files. If supporting multiple browsers, check each browser's manifest schema and module service worker support; do not assume all extension APIs behave identically to Chrome.

## 4. Lifecycle: Event-Driven Worker Wakeups

An extension service worker does not run continuously. The browser can start the worker when:

- The extension is installed, updated, or the browser starts.
- The user clicks the extension action.
- A popup or extension page sends a message.
- A content script sends a message.
- An alarm fires.
- Another registered extension API event occurs.

After finishing work, the worker can be terminated. Chrome has lifecycle limits depending on version and activity type; under normal configuration, a worker can be stopped after an idle period of around 30 seconds, and long-running events/API calls also have limits. Design under the principle that the worker can stop at any moment after an event finishes, rather than relying on a fixed timeout threshold.

### Cold Start

A cold start occurs when the browser creates a new service worker instance to handle an event. All global variables are re-initialized:

```js
let requestCount = 0;

chrome.runtime.onMessage.addListener((message) => {
  requestCount += 1;
  console.log('Requests in this worker instance:', requestCount);
});
```

`requestCount` reflects only the message count in the current instance. When the worker is terminated and restarted, it resets to 0. Do not use global variables to store user preferences, tokens, job progress, or state that must survive restarts.

### Event Listeners Must Be Registered at the Top Level

Register listeners immediately when the worker is evaluated:

```js
chrome.runtime.onInstalled.addListener((details) => {
  console.log('Extension installed or updated:', details.reason);
});

chrome.runtime.onStartup.addListener(() => {
  console.log('Browser started');
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === 'refresh-status') {
    void refreshStatus();
  }
});
```

Do not wait for a Promise, fetch, or asynchronous callback before registering listeners. If a listener is registered late after the worker wakes up for an event, the browser may fail to find a handler for that event.

### Do Not Keep the Worker Alive with Loops

Avoid:

- `setInterval` for infinite polling.
- Background loops solely to keep the extension active.
- Promises that never settle.
- Ports/message connections held open just to prevent termination.
- Timers assuming the worker will remain alive until a specific time.

Handle the event, save progress, and finish. If periodic work is needed, use `chrome.alarms`. If a task is long, split it into steps that can resume after the worker restarts.

## 5. Registering Events and Initializing the Extension

### onInstalled

`onInstalled` fires when the extension is installed, updated, or the browser updates. `details.reason` distinguishes:

- `install`: extension newly installed.
- `update`: extension updated.
- `chrome_update`: browser updated.
- `shared_module_update`: when a shared module updates in relevant models.

Example creating an alarm on install/update:

```js
const STATUS_ALARM = 'refresh-status';

chrome.runtime.onInstalled.addListener((details) => {
  if (details.reason === 'install') {
    chrome.storage.local.set({
      preferences: {
        enabled: true
      }
    });
  }

  ensureStatusAlarm();
});

function ensureStatusAlarm() {
  chrome.alarms.get(STATUS_ALARM, (existing) => {
    if (!existing) {
      chrome.alarms.create(STATUS_ALARM, {
        periodInMinutes: 30
      });
    }
  });
}
```

This example uses callbacks to illustrate API event compatibility. In real code, verify API signatures and Promise support for the supported browsers/versions.

### onStartup

`onStartup` fires when the profile/browser starts. It can be used to re-verify alarms or sync necessary metadata:

```js
chrome.runtime.onStartup.addListener(() => {
  ensureStatusAlarm();
});
```

Do not assume every alarm definitely survives every restart or browser/version change. Check existing alarms and recreate them if needed.

### Idempotent Initialization

Initialization should be idempotent: invoking it multiple times does not create duplicate alarms, duplicate listeners, or overwrite default data unexpectedly.

- Use fixed alarm names.
- Check existing state before creating.
- Create default preferences only when absent.
- Do not wipe user settings in `onStartup`.
- Handle updates/migrations based on a version stored in storage.

## 6. Persisting State Across Worker Restarts

The background service worker has no `localStorage` and no `window`. Use extension storage APIs or IndexedDB depending on data type.

### chrome.storage.local

Stores data locally within the profile:

```js
async function savePreferences(preferences) {
  await chrome.storage.local.set({
    preferences
  });
}

async function loadPreferences() {
  const result = await chrome.storage.local.get('preferences');
  return result.preferences ?? {
    enabled: true
  };
}
```

Suitable for configuration, extension state, and data that must survive worker restarts. This storage is not a secret vault; do not store passwords, session cookies, or access tokens without an explicit protection design.

### chrome.storage.session

`storage.session` keeps data in memory for the browser session and persists across worker restarts during that session. It suits temporary state that should not be written to disk, and is cleared when the corresponding browser session/extension lifecycle ends.

By default, `storage.session` is not accessible to content scripts; do not change its access level without a specific need.

### chrome.storage.sync

`storage.sync` can sync configuration data across browser profiles with sync enabled and has quota/size limits. Do not use it for large data, sensitive data, or state requiring strong consistency.

### chrome.storage.managed

`storage.managed` contains policies provisioned by an organization's administrator for enterprise extensions. It is an admin-controlled configuration source; the extension cannot arbitrarily write to it.

### Storage Comparison

| API | Survives Worker Restart | Survives Browser Restart | Purpose |
| --- | --- | --- | --- |
| Global variable | No | No | Temporary in-instance cache. |
| `storage.session` | Yes within browser session | No | Temporary per-session state. |
| `storage.local` | Yes | Yes | Local settings and state. |
| `storage.sync` | Yes | Yes, per sync/account | Small settings needing sync. |
| `storage.managed` | Per admin policy | Per admin policy | Read-only enterprise configuration. |
| IndexedDB | Yes | Yes | Structured or larger data. |

### Restricting Storage Access

Extension storage can be accessed from multiple contexts. For data only the background/extension pages need, restrict the access level if supported by the API/browser:

```js
chrome.storage.local.setAccessLevel({
  accessLevel: 'TRUSTED_CONTEXTS'
});
```

Configure this early in the lifecycle and check browser support. Do not open storage to content scripts unnecessarily; content scripts interact with web pages and may handle untrusted data.

### Storage Changes

You can listen for changes:

```js
chrome.storage.onChanged.addListener((changes, areaName) => {
  if (areaName === 'local' && changes.preferences) {
    console.log('Preferences changed');
  }
});
```

Log only needed metadata; never log values containing secrets or personal data.

### IndexedDB

IndexedDB can be used from the service worker to store structured data, job queues, or extension-managed caches. It is asynchronous and better suited for large/complex data than storing a small object in `storage.local`.

IndexedDB does not automatically resolve cross-context conflicts. Use transactions, schema versions, and proper migration handling.

## 7. Alarms Instead of Background Timers

Because the service worker can be stopped, `setInterval` is not a reliable scheduler:

```js
// Do not use as a long-term background schedule:
setInterval(refreshStatus, 30 * 60 * 1000);
```

Use `chrome.alarms`:

```js
const STATUS_ALARM = 'refresh-status';

function scheduleStatusRefresh() {
  chrome.alarms.create(STATUS_ALARM, {
    delayInMinutes: 1,
    periodInMinutes: 30
  });
}

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name !== STATUS_ALARM) return;

  void refreshStatus().catch((error) => {
    console.error('Status refresh failed:', error);
  });
});
```

Alarms wake the service worker when due and fit periodic tasks. Execution timing can be delayed by browser/device state; do not use alarms as precision clocks for transactions or security.

### Do Not Use Alarms as the Sole Security Deadline

If a token/session expires, the server must check expiry when a request arrives. Do not rely on an alarm to revoke at the exact second. Alarms only support housekeeping or state syncing; server-side expiry is authoritative.

### Long Tasks Need Checkpoints

If a task has multiple steps:

1. Read job state from storage.
2. Execute one bounded step.
3. Save checkpoint and results.
4. If work remains, schedule an alarm/queue for the next step.
5. When the worker wakes, resume from the checkpoint.

Design operations idempotently so worker restarts or redelivered events do not cause duplicate requests or duplicate writes.

## 8. Message Passing Between Contexts

Popup, options page, content scripts, and background worker can exchange messages using runtime messaging.

| API | When to Use |
| --- | --- |
| `chrome.runtime.sendMessage` | Send a single message to listeners in the extension. |
| `chrome.tabs.sendMessage` | Send a message to a content script in a specific tab/frame. |
| `chrome.runtime.onMessage` | Receive a one-time message. |
| `chrome.runtime.connect` | Open a Port for exchanging multiple messages. |
| `chrome.runtime.onConnect` | Receive a Port from another context. |

Message passing is a critical trust boundary: content scripts can read web-page-controlled data and send it to the background. The background has broader extension privileges, so it must verify every message.

### Message Schema

Design messages with explicit types and minimal data:

```js
{
  type: 'GET_STATUS',
  requestId: 'req-123'
}
```

Do not accept a free-form message and dynamically execute API names, function names, or code supplied by the sender.

### Verifying the Sender

In `onMessage`, `sender` can provide browser-supplied metadata:

- `sender.id`: extension ID of the sender.
- `sender.url`: URL of the context sending the message.
- `sender.origin`: origin when available.
- `sender.tab`: tab info if the message comes from a tab.
- `sender.frameId`: frame sending the message.

Policies should distinguish extension pages from content scripts:

- Extension page: verify `sender.id` matches the current extension and `sender.url` belongs to the extension origin.
- Content script: verify `sender.id`, appropriate tab/frame, and `sender.url` belonging to a host supported by the extension.
- External extension/web page: accept only with a clear use case, `externally_connectable` configuration, and dedicated sender verification.

Do not assume `sender.tab.url` always exists. Do not accept `sender.url` merely because it contains a hostname substring; parse the URL and match the exact origin.

### Asynchronous Listeners

Example using the `sendResponse` callback:

```js
chrome.runtime.onMessage.addListener(
  (message, sender, sendResponse) => {
    if (message?.type !== 'GET_STATUS') {
      return;
    }

    if (sender.id !== chrome.runtime.id) {
      return;
    }

    readStatus()
      .then((status) => {
        sendResponse({
          ok: true,
          status
        });
      })
      .catch(() => {
        sendResponse({
          ok: false,
          error: 'STATUS_UNAVAILABLE'
        });
      });

    return true;
  }
);
```

`return true` keeps the message response channel open so `sendResponse` can be called after the Promise settles in browser/API implementations using callback semantics. Some browsers support returning a Promise directly; choose the pattern according to the target browser and API documentation.

### Payload Validation

Example validating a message from a content script:

```js
function isAllowedContentSender(sender) {
  if (sender.id !== chrome.runtime.id) return false;
  if (!sender.tab || sender.frameId !== 0) return false;
  if (!sender.url) return false;

  try {
    const url = new URL(sender.url);
    return url.origin === 'https://app.example.test';
  } catch {
    return false;
  }
}

function isPageStatusMessage(message) {
  return message !== null &&
    typeof message === 'object' &&
    message.type === 'GET_STATUS';
}
```

After validating the sender, still validate every field and enforce message size limits. A valid sender does not mean a trustworthy payload; DOM content read by a content script is still controlled by the website.

## 9. Minimal Background Worker Example

File `service-worker.js`:

```js
const STATUS_ALARM = 'refresh-status';
const ALLOWED_PAGE_ORIGIN = 'https://app.example.test';

chrome.runtime.onInstalled.addListener(() => {
  ensureStatusAlarm();
});

chrome.runtime.onStartup.addListener(() => {
  ensureStatusAlarm();
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === STATUS_ALARM) {
    refreshStatus().catch(() => {
      console.error('Status refresh failed');
    });
  }
});

chrome.runtime.onMessage.addListener(
  (message, sender, sendResponse) => {
    if (!isAllowedContentSender(sender)) return;
    if (!isPageStatusMessage(message)) return;

    readStatus()
      .then((status) => {
        sendResponse({ ok: true, status });
      })
      .catch(() => {
        sendResponse({
          ok: false,
          error: 'STATUS_UNAVAILABLE'
        });
      });

    return true;
  }
);

chrome.action.onClicked.addListener((tab) => {
  if (!tab.id) return;

  chrome.tabs.sendMessage(tab.id, {
    type: 'RUN_PAGE_CHECK'
  }).catch(() => {
    // Tab may not have a content script or may have navigated.
  });
});

function ensureStatusAlarm() {
  chrome.alarms.get(STATUS_ALARM, (alarm) => {
    if (!alarm) {
      chrome.alarms.create(STATUS_ALARM, {
        periodInMinutes: 30
      });
    }
  });
}

function isAllowedContentSender(sender) {
  if (sender.id !== chrome.runtime.id) return false;
  if (!sender.tab || sender.frameId !== 0 || !sender.url) {
    return false;
  }

  try {
    return new URL(sender.url).origin === ALLOWED_PAGE_ORIGIN;
  } catch {
    return false;
  }
}

function isPageStatusMessage(message) {
  return message !== null &&
    typeof message === 'object' &&
    message.type === 'GET_STATUS';
}

async function readStatus() {
  const result = await chrome.storage.local.get('lastStatus');
  return result.lastStatus ?? null;
}

async function refreshStatus() {
  // Placeholder: fetch only data allowed by the extension's host permissions.
  const status = {
    checkedAt: Date.now(),
    state: 'ok'
  };

  await chrome.storage.local.set({
    lastStatus: status
  });
}
```

This example demonstrates event-driven structure and sender verification. Production requires adding error handling, schema validation, appropriate rate limiting, data controls, and specific permission policies.

### Corresponding Content Script

```js
chrome.runtime.onMessage.addListener((message) => {
  if (message?.type !== 'RUN_PAGE_CHECK') return;

  chrome.runtime.sendMessage({
    type: 'GET_STATUS'
  }).then((response) => {
    console.log('Background response:', response);
  }).catch(() => {
    console.warn('Background worker unavailable');
  });
});
```

This example sends a message with no page data because the background only needs to read stored state. If a feature requires the title or URL, extend the schema carefully, cap lengths, and send only truly needed fields; never let a content script pass arbitrary URLs for the background to fetch without an allowlist.

## 10. Extension Permissions and Host Permissions

The background worker can access APIs according to manifest permissions. Each permission increases the extension's privileges and impacts install warnings or privacy.

### permissions

Common permissions:

| Permission | Used For |
| --- | --- |
| `storage` | `chrome.storage` |
| `alarms` | Scheduling events with alarms |
| `tabs` | Reading sensitive tab properties like URL/title/favIconUrl; not needed just to send a message to a tab |
| `activeTab` | Temporary permission for a tab after an eligible user gesture |
| `scripting` | Injecting scripts/CSS per tab/host permissions |
| `notifications` | Displaying notifications |
| `contextMenus` | Creating context menus |
| `webNavigation` | Observing navigation events per permission |
| `declarativeNetRequest` | Network request rules per declared API and permissions |

Request a permission only when a feature needs it. Do not add `tabs`, `history`, `webRequest`, or broad permissions just for debugging convenience.

### host_permissions

Host permissions grant the extension access to specific origins/hosts via eligible extension APIs and cross-origin requests in the extension context:

```json
{
  "host_permissions": [
    "https://api.example.test/*"
  ]
}
```

Do not use `<all_urls>` if only one API host is needed. In Chrome, the path portion of a host permission match pattern does not restrict access by path; permissions are granted by scheme/host. If you only want to call specific endpoints, still validate origin, path, and method with an allowlist in code before fetching.

### activeTab and scripting

If the extension only needs to act on a tab after the user clicks the icon, `activeTab` combined with `scripting` can reduce standing privileges:

```js
chrome.action.onClicked.addListener(async (tab) => {
  if (!tab.id) return;

  await chrome.scripting.executeScript({
    target: {
      tabId: tab.id
    },
    files: ['page-check.js']
  });
});
```

Check temporary permissions, target frames, and restricted pages like browser internal pages. Do not try to inject into `chrome://`, the Chrome Web Store, or origins prohibited by the browser.

### Optional Permissions

For features needed by only some users, consider `optional_permissions` and `optional_host_permissions` and request them when the user actively enables the feature. Clearly explain which websites the extension needs to access and why.

## 11. Background Fetch, CORS, and Origin Boundaries

The extension service worker and content scripts have different network privileges:

- Content scripts run in the page context and are subject to the page's web platform restrictions for cross-origin requests.
- The extension service worker can make requests to hosts declared in `host_permissions` under extension/browser rules.
- Host permissions do not automatically grant privileges to regular websites or content scripts.
- API servers still require authentication, authorization, rate limiting, and input validation.

Example fetch from the extension service worker:

```js
async function fetchPublicStatus() {
  const response = await fetch(
    'https://api.example.test/v1/status',
    {
      method: 'GET',
      credentials: 'omit',
      headers: {
        'Accept': 'application/json'
      }
    }
  );

  if (!response.ok) {
    throw new Error('STATUS_REQUEST_FAILED');
  }

  return response.json();
}
```

The host `https://api.example.test/*` must be in the appropriate `host_permissions`. `credentials: 'omit'` avoids sending ambient cookies for the API in this request. If the API needs credentials, design dedicated authentication and never hardcode secrets in the extension package.

### CORS Is Not Authorization

CORS is a browser mechanism controlling whether JavaScript can read cross-origin responses. It does not prove a request is authorized at the business level. The server must still authenticate the user and check permissions on every resource.

An extension with host permissions can have network capabilities that page scripts lack. Therefore, do not turn the background worker into an open proxy: messages from content scripts must not specify arbitrary URLs for the worker to fetch on their behalf.

### URL Allowlist

If the worker needs to call multiple endpoints, parse the URL and check origin/path/method:

```js
function isAllowedApiUrl(value) {
  try {
    const url = new URL(value);
    return url.origin === 'https://api.example.test' &&
      url.pathname.startsWith('/v1/public/');
  } catch {
    return false;
  }
}
```

Do not check using substrings like `includes('example.test')`; forged hostnames can contain that string. Check origin, path, method, and redirect behavior as required. If the API does not need redirects, reject redirects or verify the final URL against policy.

## 12. Content Scripts, Isolated World, and Untrusted Data

Content scripts usually run in an isolated world: their JavaScript global scope is separate from page scripts, though both access the same DOM. The isolated world reduces variable collisions and certain direct tampering, but it does not make the DOM trusted data.

### What the Page Can Control

- Text/attribute contents in the DOM.
- Form fields and URLs.
- Events emitted from the DOM.
- Nodes read by the content script.
- Information written into the DOM or custom events by page scripts.

If a content script reads content and sends it to the background, the background must treat it as untrusted input.

### Do Not Use the DOM as a Secret Channel

Do not place API secrets, extension tokens, or privileged data in the DOM assuming page scripts cannot read them. Page scripts can observe/modify the DOM and trigger events.

### Main World Injection

Some extensions need to interact with the page JavaScript world. When injecting into the `MAIN` world, code runs in the same environment as page scripts and risks tampering by page scripts. Use it only when needed; keep privileged logic in the background and communicate via narrow message schemas.

### Do Not Put Page Data into HTML Sinks

Do not concatenate text read from the page into `innerHTML`. Use `textContent`, `createElement`, and safe APIs. Avoid `eval`, the `Function` constructor, and inline scripts.

## 13. Protecting Messages and Special Privileges

The background worker is a high-privilege context; message validation flaws can turn into a confused deputy — the extension using its privileges on behalf of an untrusted sender.

### Required Controls

1. Verify `sender.id`.
2. Verify `sender.url`/origin with a URL parser and exact allowlist.
3. Restrict `sender.tab` and `sender.frameId` if the feature is intended only for the main tab/frame.
4. Check message type against an allowlist.
5. Validate schema, data types, lengths, and enums.
6. Do not accept arbitrary URLs, paths, permissions, or function names.
7. Check user/session authorization before sensitive actions.
8. Rate-limit messages/actions if needed.
9. Return generic errors without leaking internal state.
10. Do not log tokens or sensitive page contents.

### Do Not Trust Data from Content Scripts

A content script may be injected into an attacker-controlled page. Even if `sender.id` matches the extension, the payload can contain HTML, URLs, text, or events created by the attacker's page. Sender verification and data validation are two separate steps.

### External Messaging

Declare `externally_connectable` only when integrating with external websites/extensions. Restrict specific `matches`/`ids`; never open it to all pages. In `onMessageExternal`, verify `sender.url`/`id` and authenticate requests per a dedicated protocol.

## 14. Extension Security Policy and Remote Code

Manifest V3 restricts extensions from loading and executing remote hosted code as a way to alter logic. Executable code must reside in the reviewed/released extension package.

Avoid:

- `eval()` and `new Function()`.
- Script sources from external CDNs/websites.
- Fetching JavaScript and inserting it into script elements.
- Using server configurations to dynamically generate arbitrary code.
- Executing web page contents as extension code.

Data or configurations can be fetched from a server, but data must never become executable code. Use schemas, allowlists, and validation.

### Content Security Policy

Extension pages have their own CSP defined by the manifest and browser. Keep policies strict, allowing only bundled scripts to run. Do not relax the policy to permit `unsafe-eval` or remote scripts just to make legacy libraries work; replace the library or adjust the build.

### Dependencies

- Bundle dependencies into the package.
- Track versions and vulnerabilities.
- Minimize dependencies in the background worker.
- Do not use unnecessary libraries that access storage/network.
- Review updates and release sources.

## 15. Alarms, Events, and Error Handling

Event handlers should have explicit error boundaries. An unhandled rejected Promise can cause tasks to fail silently and make debugging difficult.

Example:

```js
chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name !== 'refresh-status') return;

  refreshStatus().catch((error) => {
    console.error('refresh-status failed:', error);
    return recordFailure({
      code: 'STATUS_REFRESH_FAILED',
      at: Date.now()
    });
  });
});
```

Do not log error objects if they could contain request URLs, headers, or sensitive data. Normalize errors into codes and correlation IDs.

### Idempotency

The browser may redeliver events, the worker may restart mid-flow, or the user may click multiple times. Tasks should be idempotent:

- Attach an operation ID.
- Persist in-progress/completed state.
- Avoid creating duplicate records or notifications.
- Use server idempotency keys when calling APIs with side effects.
- Update checkpoints before the event ends.

### Retries

Retries require backoff and limits:

- Distinguish transient network errors from non-retryable 4xx errors.
- Limit retry attempts.
- Use alarms for deferred retries instead of long timers inside the worker.
- Do not retry sensitive actions without idempotency.
- Respect `Retry-After` when provided by the API.

## 16. Debugging Background Service Workers

### Opening Service Worker DevTools

In Chrome:

1. Open `chrome://extensions`.
2. Enable Developer mode.
3. Locate the extension under development.
4. Click the Inspect views / Service Worker link to open the worker's DevTools.
5. Inspect Console, Sources, and Network.

Button names and locations may vary by Chrome version. If the worker is not running, trigger an event such as clicking the action or sending a message so the browser starts it.

### Testing Worker Restarts

1. Open the extension service worker DevTools.
2. Observe initialization and event logs.
3. Use the Stop button on the extensions page to terminate the worker during debugging.
4. Click the action or send a message to wake the worker.
5. Verify global variables are re-initialized.
6. Verify state saved in storage persists.

This verifies whether the code relies on the worker running continuously.

### Inspecting Storage

In DevTools, inspect extension storage/IndexedDB in supported contexts. You can inspect via console:

```js
await chrome.storage.local.get(null);
```

Run only on lab profiles. Never copy sensitive data from storage into issues, logs, or screenshots.

### Inspecting Messages

- Set breakpoints in `onMessage`.
- Check `sender.id`, `sender.url`, `sender.tab`, and `sender.frameId`.
- Verify whether the payload matches the schema.
- Try sending messages with invalid types or fields to confirm rejection.
- Check response/error handling in the popup/content script.

### Inspecting Network

- Observe requests from the extension service worker.
- Verify declared host permissions.
- Check redirects and final URLs.
- Check credentials mode.
- Confirm responses do not log secrets to the console.

## 17. Practice: Building a Background Worker Lab

Practice in a local extension controlled by the learner. Never install untrusted test extensions on a profile containing real accounts.

### 17.1. Create the Structure

```text
extension-lab/
  manifest.json
  service-worker.js
  content.js
  popup.html
  popup.js
```

Declare an MV3 manifest with `storage`, `alarms`, `activeTab`, `scripting`, and host permission for a lab API. Do not use `all_urls` if the lab only needs `app.example.test` and `api.example.test`.

### 17.2. Test Event Registration

Register `onInstalled`, `onStartup`, `alarms.onAlarm`, `runtime.onMessage`, and `action.onClicked` at the top level.

Expected:

- The worker is woken up by the browser on events.
- Listeners work even after the worker is terminated and restarted.
- Opening the popup is not required to receive alarms.

### 17.3. Test Global State

Add a global counter and increment it on every received message. Stop the worker, then send another message.

Expected: the counter resets to its initial value. This proves global variables are not persistent storage.

### 17.4. Test Storage

Save preferences into `storage.local`, restart the worker, and read them back.

Expected: preferences persist. Save a temporary value into `storage.session` and observe behavior when the worker restarts within the same browser session.

### 17.5. Test Alarms

Create a lab alarm with a period compliant with browser limits, log when the event is processed, and restart the worker.

Expected: the alarm wakes the worker; `setInterval` is not needed to keep the worker alive. Note that alarms can be delayed and are not real-time schedulers.

### 17.6. Test Message Senders

Send a message from a content script matched on `app.example.test`. Then test:

- A message with a type not in the allowlist.
- A payload missing fields.
- A payload with fields of wrong types.
- A message from a disallowed frame.
- A message from a different origin.

Expected: background rejects invalid messages and does not invoke privileged APIs.

### 17.7. Test Fetch Permissions

From the background worker, call the declared API host. Then try an undeclared host.

Expected: requests to granted hosts work per browser policy; requests to ungranted hosts are blocked or disallowed. Content scripts do not automatically inherit all host permissions of the worker.

### 17.8. Test Storage Access Level

If the browser supports `setAccessLevel`, restrict `storage.local` to trusted contexts only. Verify content scripts cannot read data meant only for the background.

Do not store real secrets in the lab.

### 17.9. Test Restarts and Error Recovery

Stop the worker midway through a simulated job, then trigger the next event to wake it. Read the checkpoint and resume the job.

Expected: committed progress is not lost and duplicate side effects are avoided.

### 17.10. Evidence to Retain

| Evidence | What to Verify |
| --- | --- |
| Manifest | `service_worker` properly declared and minimal permissions. |
| Event listeners | Listeners registered at top level. |
| Cold start | Worker restarts and global state resets. |
| Persistent state | `storage.local`/IndexedDB retains state across restarts. |
| Session state | `storage.session` retains state within browser session as designed. |
| Alarm | Events fire without timers keeping the worker alive. |
| Message validation | Invalid senders and payloads are rejected. |
| Host permissions | Fetches go only to granted hosts. |
| Storage access | Content scripts cannot read trusted-only storage. |
| Recovery | Jobs resume from checkpoints and avoid duplicate side effects. |

## 18. Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Listener misses events | Registered after async initialization | Register synchronously at top level; load state inside handlers. |
| Worker stops and loses state | Using global variables as persistent storage | Persist state in `chrome.storage`/IndexedDB. |
| Timers do not run when worker stops | Using `setInterval`/`setTimeout` for background schedules | Use `chrome.alarms`. |
| Alarm fires multiple times | Creating a new alarm on every startup without checking | Use a fixed name and check if the alarm already exists. |
| Message receives no response | Forgot `return true` with async callback or didn't call `sendResponse` | Use the proper async messaging pattern for the target browser. |
| Background performs unintended commands | Trusting content script or page messages | Validate sender, schema, allowlists, and permissions. |
| Extension becomes an open proxy | Worker fetches arbitrary URLs sent by content scripts | Allowlist specific endpoints/origins/paths/methods. |
| Content script reads secrets | Storage access level too permissive | Restrict to `TRUSTED_CONTEXTS` and avoid storing unneeded secrets. |
| CORS misunderstood | Thinking host permission is server-side authorization | APIs must still authenticate and authorize; CORS does not replace authorization. |
| DOM data causes flawed privileged actions | Trusting page content sent by content scripts | Treat DOM/messages as untrusted input and validate. |
| Worker uses DOM/`window` | Ported code from a background page | Move DOM operations to controlled content scripts/offscreen documents. |
| MV3 extension rejected for code | Loading remote scripts or using `eval` | Bundle reviewed code inside the extension package. |
| Job executes twice after restart | Missing checkpoints/idempotency | Save state and use operation IDs. |

## 19. Production Checklist

| Item | Review Question | Expected Outcome |
| --- | --- | --- |
| Manifest | Uses Manifest V3 and declares `service_worker` properly? | Worker resides inside extension package. |
| Lifecycle | Code survives cold starts/termination? | Does not rely on global state or a continuously alive worker. |
| Listeners | Event listeners registered at top level? | Browser finds handlers after restart. |
| Initialization | Initialization is idempotent? | No duplicate alarms/listeners/data created. |
| Persistent state | State saved in appropriate storage? | `storage.local`/IndexedDB; session state uses `storage.session`. |
| Secrets | Passwords/tokens stored in storage? | Avoid secrets; threat model and controls if unavoidable. |
| Storage access | Content scripts read storage unnecessarily? | Restricted to trusted contexts when supported. |
| Alarms | Periodic tasks use `chrome.alarms`? | Does not rely on timers inside worker. |
| Long jobs | Jobs have checkpoints and idempotency? | Resumes after restart without repeating side effects. |
| Messaging | Validates `sender.id`/`url`/`tab`/`frame`? | Only permitted contexts can send commands. |
| Payloads | Messages have schema, type, and size limits? | No arbitrary command execution. |
| Permissions | Manifest has redundant permissions? | Least privilege and optional permissions when appropriate. |
| Host permissions | Uses `all_urls` unnecessarily? | Allowlist only needed hosts/paths. |
| Network | Background fetch has URL allowlist and credentials policy? | Not an open proxy; separate API authorization. |
| Content scripts | DOM/page data treated as untrusted? | Safely validated and encoded. |
| Remote code | Uses `eval` or remote hosted code? | Code is bundled/reviewed in package. |
| CSP | Extension pages have strict policy? | No relaxing to `unsafe-eval`/remote scripts. |
| Logging | Logs tokens, cookies, page content, or full URLs? | Redacted and limited retention. |
| Debugging | Tested worker stop/restart and alarms? | Cold start and recovery verified. |
| Browser support | Checked API differences per browser/version? | Manifest/API compatibility tested. |

## 20. Self-Check Questions

1. How does a Manifest V2 background page differ from a Manifest V3 extension service worker?
2. Why is a background service worker not a continuously running process?
3. How do cold starts affect global variables?
4. Why should event listeners be registered synchronously at the top level?
5. When should you use `storage.local`, `storage.session`, `storage.sync`, and IndexedDB?
6. Why is `setInterval` unsuitable as a long-term background scheduler?
7. What limitations does `chrome.alarms` have compared to a real-time scheduler?
8. What confused deputy risk exists in message passing between content scripts and the background?
9. What do `sender.id`, `sender.url`, `sender.tab`, and `sender.frameId` help verify?
10. Why is a payload from a content script still untrusted data?
11. How does `activeTab` differ from `host_permissions`?
12. Why must background fetch not become an open proxy?
13. How do CORS and host permissions differ from authorization?
14. Why does Manifest V3 restrict remote hosted code and `eval`?
15. How can you test worker restarts, storage, and alarms using DevTools?

**Completion Criteria:** learners can declare and implement a Manifest V3 background service worker, register top-level event listeners, design state persistence and alarms, verify message senders/payloads, restrict permissions/host access, protect network and storage, and verify cold start, restart, and recovery with DevTools in a lab environment.
