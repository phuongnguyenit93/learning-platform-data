# Extension Messaging

> **Chapter:** Browser extension  
> **Topic:** Extension messaging  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing security boundaries between the browser, origins, cookies, and web applications to understand Same-Origin Policy, CORS, and isolation mechanisms. Practicing defense against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real behavior.

## Learning Objectives

After this lesson, you will be able to:

1. Describe the contexts in a browser extension and the boundaries between them.
2. Choose correctly between `runtime.sendMessage`, `tabs.sendMessage`, `runtime.connect`, and `tabs.connect`.
3. Design request/response envelopes with versioning, request IDs, and error contracts.
4. Handle asynchronous responses, timeouts, disconnects, and retries.
5. Verify sender, tab, frame, origin, and schema before processing a message.
6. Prevent content scripts or web pages from turning an extension into a confused deputy.
7. Manage Ports and temporary state in Manifest V3 service workers.
8. Test messaging using a minimal local extension.

## 1. What Is Extension Messaging?

A browser extension typically consists of multiple components running in different contexts:

- **Popup/action UI:** small interface opened from the extension icon.
- **Options page:** extension configuration page.
- **Content script:** script injected into a web page to read or modify the DOM per granted permissions.
- **Background service worker:** background component of Manifest V3 that receives events and coordinates work.
- **Extension page/tab:** page owned by the extension, which may contain dedicated UI or tools.
- **Offscreen document:** background document created when the extension needs certain DOM capabilities that a service worker lacks.

These contexts do not directly share a JavaScript global scope or DOM. The popup cannot access variables inside a content script; the service worker also does not have the tab's document. Extension messaging provides the data transport channel between contexts.

Common architecture:

```mermaid
flowchart LR
  P[Popup / Options page] -->|runtime.sendMessage| W[MV3 Service Worker]
  C[Content script] -->|runtime.sendMessage| W
  W -->|runtime.sendMessage| P
  P -->|tabs.sendMessage| C
  T[Web page DOM] <-->|Controlled DOM bridge| C
  P <-->|runtime.connect / Port| W
  C <-->|runtime.connect / Port| W
```

The service worker can act as a broker to verify permissions, read storage, or call extension APIs. Content scripts act as adapters between the web page and the extension. Limit data crossing each channel and send only what the recipient truly needs.

## 2. Choosing the Right Messaging API

The Chrome Extensions API typically uses the `chrome.*` namespace. Browsers supporting WebExtensions may provide `browser.*` with minor Promise/callback differences; if cross-browser compatibility is needed, check a compatibility matrix or use an appropriate polyfill.

| API | Communication Style | When to Use |
|---|---|---|
| `chrome.runtime.sendMessage()` | Single request, single response | Popup/content script sending a command or data to extension listeners |
| `chrome.tabs.sendMessage(tabId, message)` | Single request, single response | Extension UI/service worker sending a message to a content script in a tab |
| `chrome.runtime.connect()` | Bidirectional Port channel | Extension context needing to exchange multiple messages with the service worker |
| `chrome.tabs.connect(tabId)` | Port channel to content script | Extension needing repeated communication with a content script in a tab |
| `window.postMessage()` | Channel between window/page and content script | Use only when a bridge with page scripts is needed; validate strictly and treat payload as untrusted |

### 2.1. runtime.sendMessage

From a popup or content script, call:

```js
const response = await chrome.runtime.sendMessage({
  version: 1,
  type: 'PREFERENCE_GET',
  requestId: crypto.randomUUID(),
});
```

The message is delivered to listeners in the extension, typically the service worker or an eligible extension page. `runtime.sendMessage()` is not a general API for a popup to target an arbitrary content script in a tab; use `tabs.sendMessage()` for that destination.

### 2.2. tabs.sendMessage

Popup or service worker sending to a content script in a tab:

```js
const [tab] = await chrome.tabs.query({
  active: true,
  currentWindow: true,
});

if (!tab?.id) {
  throw new Error('No active tab');
}

const response = await chrome.tabs.sendMessage(tab.id, {
  version: 1,
  type: 'PAGE_TITLE_GET',
  requestId: crypto.randomUUID(),
});
```

If the content script is not injected, the tab is closed, or the target frame does not exist, the request may reject with an error like "Receiving end does not exist". The UI must handle this error and show appropriate guidance rather than assuming every tab has a listener.

You can specify `frameId` or `documentId` in supported APIs/versions when targeting a specific frame or document. By default, sending to a tab can reach listeners in multiple frames; handler design and access checks must account for iframes.

### 2.3. runtime.connect and tabs.connect

Ports suit flows requiring multiple messages over the same connection:

```js
const port = chrome.runtime.connect({
  name: 'settings-channel-v1',
});

port.onMessage.addListener((message) => {
  console.log('Received:', message);
});

port.onDisconnect.addListener(() => {
  console.log('Port disconnected');
});

port.postMessage({
  version: 1,
  type: 'PING',
  requestId: crypto.randomUUID(),
});
```

`runtime.connect()` connects an extension context to a `runtime.onConnect` listener. `tabs.connect(tabId)` opens a Port targeting a content script in a tab. A Port provides `postMessage`, `onMessage`, and `onDisconnect`; the application must define its own request/response and correlation protocol.

Ports do not automatically provide authentication, authorization, retries, or durable persistence. A connection closes when either endpoint unloads, the tab/frame closes, or the extension context stops.

## 3. One-Time Messages vs. Long-Lived Ports

### 3.1. When to Use One-Time Messages

Use `sendMessage()` when operations are short, have clear results, and do not need a persistent connection:

- Reading a preference.
- Asking a content script to get the current page title.
- Sending a simple event.
- Asking the service worker to open a tab or perform an allowlisted operation.

Advantages include a concise API, simple lifecycle, and no manual Port management. Each message should have a specific type, small payload, and clear response contract.

### 3.2. When to Use Ports

Ports are useful when you need to:

- Stream multiple status events.
- Track progress of a long-running task.
- Sync multiple updates during a UI session.
- Maintain continuous bidirectional communication between popup/content script and service worker.

Do not hold a Port open merely to replace event listeners or simple polling. Every Port consumes resources and disconnects when its context closes. For popups, closing the popup destroys its Port; important tasks should be managed by the service worker and storage rather than depending on the popup remaining open.

### 3.3. Ports Are Not Permanent Background Processes

In Manifest V3, the background is an extension service worker. The browser can suspend/terminate the worker when there is no work left to process. A Port should not be treated as a guarantee that the worker stays alive forever or that messages will be processed after a browser restart.

When a Port disconnects:

- Stop associated timers and listeners.
- Remove references to the closed Port.
- Notify the UI if a task was interrupted.
- Reconnect only when still needed and with explicit retry conditions.
- If a task must continue after the worker stops, save state to `chrome.storage` or an appropriate backend.

## 4. Designing the Message Protocol

Messages should be small data transfer objects (DTOs) with explicit schemas. Do not send DOM nodes, functions, complex class instances, objects containing credentials, or the entire page state when only a few fields are needed.

### 4.1. Request Envelope

A simple envelope:

```json
{
  "version": 1,
  "type": "PREFERENCE_GET",
  "requestId": "8e5c9d3a-...",
  "payload": {}
}
```

Fields:

| Field | Role |
|---|---|
| `version` | Protocol version |
| `type` | Allowlisted command name |
| `requestId` | ID to correlate request and response |
| `payload` | Data conforming to the message type's schema |

### 4.2. Response Envelope

```json
{
  "version": 1,
  "requestId": "8e5c9d3a-...",
  "ok": true,
  "data": {
    "displayMode": "compact"
  }
}
```

Error responses should have stable codes and messages containing no stack traces or secrets:

```json
{
  "version": 1,
  "requestId": "8e5c9d3a-...",
  "ok": false,
  "error": {
    "code": "INVALID_REQUEST",
    "message": "The message is not supported."
  }
}
```

Do not return raw exceptions, tokens, cookies, internal paths, or sensitive data in error messages. Log details in an appropriately privileged extension context and redact payloads before logging.

### 4.3. Versioning and Compatibility

When changing the protocol, increment the version or add fields in a backward-compatible way. Receivers must reject unsupported versions with a clear error. Never silently interpret old messages under a new schema if semantics changed.

Name types after specific actions such as `PREFERENCE_GET`, `PAGE_TITLE_GET`, or `TAB_CAPTURE_REQUEST`. Avoid generic APIs like `EXECUTE`, `RUN_CODE`, `FETCH_ANY_URL`, or `CALL_METHOD`, as they excessively broaden the sender's privileges.

### 4.4. Serialization

Message passing should carry only data serializable by the target browser and API. Chrome and WebExtensions browsers may differ in serialization details; therefore, prefer JSON-compatible values: strings, numbers, booleans, `null`, arrays, and plain objects.

Do not rely on functions, DOM nodes, `Error` instances, `Map`/`Set`, prototypes, or special objects surviving message transport intact. For large binary data, use suitable APIs like `Blob`/`ArrayBuffer` where supported by the browser, or save the data in storage and pass a reference key. Limit payload size to avoid saturating the service worker.

## 5. Handling Asynchronous Responses

An `runtime.onMessage` listener may need to read storage or call async APIs. In Chrome, the widely compatible callback pattern calls `sendResponse()` upon completion and synchronously returns `true` to keep the message channel open:

```js
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message?.version !== 1 || message.type !== 'PREFERENCE_GET') {
    return;
  }

  chrome.storage.local.get('displayMode')
    .then((values) => {
      sendResponse({
        version: 1,
        requestId: message.requestId,
        ok: true,
        data: {
          displayMode: values.displayMode ?? 'compact',
        },
      });
    })
    .catch(() => {
      sendResponse({
        version: 1,
        requestId: message.requestId,
        ok: false,
        error: {
          code: 'STORAGE_UNAVAILABLE',
          message: 'Could not read the preference.',
        },
      });
    });

  return true;
});
```

`return true` must be returned synchronously from the listener to signal that the response will be sent asynchronously. Do not await a Promise before returning `true`.

Some browsers/API versions support returning a Promise directly from listeners; support varies. If the extension must run cross-browser, use patterns confirmed by target browsers' compatibility docs or a tested wrapper.

### 5.1. Only One Listener Should Be Responsible for Responding

If multiple `onMessage` listeners exist, listener registration order must not be relied upon as a routing contract. In Chrome, the first response sent wins; other listeners may lose the chance to reply. Centralize dispatch through a single router or ensure each message type has exactly one responsible handler.

### 5.2. Caller-Side Timeouts

Never assume a listener always responds. Tabs can close, the service worker can stop, or handlers can error. Enforce a caller-side timeout:

```js
function withTimeout(promise, milliseconds) {
  let timer;
  return Promise.race([
    promise,
    new Promise((_, reject) => {
      timer = setTimeout(() => reject(new Error('Message timed out')), milliseconds);
    }),
  ]).finally(() => clearTimeout(timer));
}

const response = await withTimeout(
  chrome.runtime.sendMessage({
    version: 1,
    type: 'PREFERENCE_GET',
    requestId: crypto.randomUUID(),
  }),
  5000
);
```

A timeout does not reliably cancel work already running on the receiver; if retrying, account for idempotency and request IDs. Use request IDs to detect duplicate requests if handlers perform side effects.

## 6. Verifying Sender and Message Before Processing

Extension messaging is a trust boundary. Do not process a message merely because it has a valid type or comes from a context bearing the same extension ID.

Every handler must verify:

1. Is the sender an extension context, content script, or external sender?
2. Which tab, frame, and document did the message come from?
3. Is the frame's URL/origin in the allowlist?
4. Is the message type supported?
5. Does the payload match the schema, data types, lengths, and size limits?
6. Is the sender permitted to perform this exact operation on the specific resource?

### 6.1. sender Metadata

The listener receives a `sender` object containing browser-supplied metadata, which may include:

| Field | Meaning |
|---|---|
| `sender.id` | ID of the extension sending the message, if sender is an extension |
| `sender.url` | URL of the document sending the message |
| `sender.origin` | Sender's origin in supported browsers/APIs |
| `sender.tab` | Tab info if the message came from a tab |
| `sender.frameId` | Frame ID; top-level frame is typically 0 |
| `sender.documentId` | Document ID in supported browsers/API versions |

Fields may vary by sender type and browser. Never replace browser-provided metadata with origin, `tabId`, or `frameId` self-reported by the message payload.

### 6.2. Allowlist-Based Schema Validation

Do not use a generic handler taking arbitrary method names or URLs. Use a dispatcher with predefined message types and payloads:

```js
function isRecord(value) {
  return value !== null &&
    typeof value === 'object' &&
    !Array.isArray(value);
}

function isPageTitleRequest(message) {
  return isRecord(message) &&
    message.version === 1 &&
    message.type === 'PAGE_TITLE_GET' &&
    typeof message.requestId === 'string' &&
    message.requestId.length <= 80;
}

function isTrustedPageSender(sender) {
  if (sender.id !== chrome.runtime.id) return false;
  if (!sender.tab || sender.frameId !== 0) return false;
  if (typeof sender.url !== 'string') return false;

  try {
    return new URL(sender.url).origin === 'http://localhost:8080';
  } catch {
    return false;
  }
}
```

The origin check above is an example for a localhost lab. Production must use exact HTTPS origins and a clearly configured allowlist. If messages are allowed from multiple frames, define which frames may read data and why; never omit checks merely to support iframes.

### 6.3. Content Scripts Are a Lower-Privilege Context

Content scripts run in an isolated world so page JavaScript globals cannot directly access internal content script variables. Even so, content scripts work with a page-controlled DOM. Attackers can craft fake DOM, alter text/attributes, trigger events, or manipulate data read by the content script.

Therefore:

- Treat data read from the DOM as untrusted input.
- Do not treat a DOM button or custom event as proof that the user confirmed a privileged operation.
- Do not let content scripts decide permissions to read cookies, history, tabs, or call sensitive APIs.
- The service worker must re-verify permissions and resources on the privileged side.
- Send back to the page only data needed for display, never tokens or secrets.

## 7. Confused Deputy and Privilege Boundaries

Confused deputy occurs when a high-privilege component performs an action requested by a less-trusted component without verifying whether the request is permitted.

Example:

1. An extension has host permissions to call internal APIs or read tabs.
2. A content script reads a value from the DOM or receives a message from the page.
3. A malicious page crafts data causing the content script to send a request like `FETCH_URL`.
4. The service worker performs the fetch using the extension's privileges without restricting the destination.
5. The attacker abuses the extension as a proxy to access resources the page is not allowed to read.

Do not create generic privileged APIs such as:

```js
// Unsafe: caller can pick an arbitrary URL.
chrome.runtime.sendMessage({
  type: 'FETCH_URL',
  payload: { url: userControlledUrl },
});
```

Instead, create business-specific operations and allowlist resources:

```js
const API_ORIGIN = 'https://api.example.test';

async function getCurrentAccountSummary() {
  const response = await fetch(
    API_ORIGIN + '/v1/account/summary',
    { credentials: 'omit' }
  );

  if (!response.ok) {
    throw new Error('Account summary unavailable');
  }

  return response.json();
}
```

This is only an example of a fixed destination. The extension must still have proper authorization, handle credentials securely, and verify which message senders are allowed to request the operation.

### 7.1. Commands to Avoid

- `EXECUTE_SCRIPT` with source code supplied by the message.
- `FETCH_URL` to arbitrary URLs or permitting arbitrary schemes.
- `READ_ALL_TABS` when the feature only needs the active tab.
- `GET_COOKIES` without binding domain and purpose.
- `OPEN_URL` accepting un-allowlisted destinations.
- `STORAGE_SET` allowing arbitrary key writes across any namespace.

Define narrow capabilities, check the sender, and validate parameters in the service worker. Extension manifest permissions are the maximum privileges granted by the browser; the message protocol must further constrain privileges to what is needed.

### 7.2. Do Not Trust Webpage Bridge Messages

Page scripts can use `window.postMessage()` to send data to content scripts:

```js
window.postMessage({
  source: 'page-widget',
  type: 'REQUEST_EXTENSION_ACTION',
  payload: { action: '...' },
}, window.location.origin);
```

The content script can listen for `message` events and verify:

```js
window.addEventListener('message', (event) => {
  if (event.source !== window) return;
  if (event.origin !== window.location.origin) return;
  if (!isAllowedPageMessage(event.data)) return;

  // Process only public, schema-bounded data.
});
```

Checking `source` and `origin` eliminates some messages from other frames, but it does not authenticate which script inside the same page sent the message. A malicious same-origin script can forge a schema-valid payload. Therefore, bridges should expose only non-privileged functions; never allow `postMessage` to directly trigger sensitive extension privileges.

## 8. External Messaging

Extensions can let other extensions or allowlisted websites send messages via `onMessageExternal`/`onConnectExternal`. Configuring `externally_connectable` in the manifest specifies which external parties may connect.

Example manifest permitting only one website:

```json
{
  "externally_connectable": {
    "matches": [
      "https://portal.example.test/*"
    ]
  }
}
```

Do not use broad wildcards without a specific requirement. For external messages:

- Verify `sender.id` if the sender is another extension.
- Verify `sender.origin` or parse `sender.url` to confirm an allowlisted website.
- Validate type and payload just like internal messages.
- Expose only a narrow set of functions.
- Never return secrets, tokens, or unrelated user data.
- Enforce rate limits and payload size limits if endpoints can be called frequently.

External messaging does not automatically turn a website into a trusted extension context. An allowed page remains an untrusted data source; authorization for every action must be verified independently.

### 8.1. Allowlisting Extension IDs

If only one other extension is allowed to connect, declare its specific ID:

```json
{
  "externally_connectable": {
    "ids": [
      "abcdefghijklmnopabcdefghijklmnop"
    ]
  }
}
```

Do not use this sample ID in production. Obtain the real ID from the extension distribution process and verify the sender at runtime. An allowlisted extension must still only be allowed to call commands permitted by the exposed protocol.

## 9. Port Lifecycle and Manifest V3 Service Workers

### 9.1. Service Workers Can Be Stopped

Manifest V3 background service workers are event-driven and can be terminated by the browser when idle or upon exceeding runtime limits. Global variables persist only for the lifetime of the current worker instance.

Do not store important state solely in:

```js
// Not persistent across service worker terminations.
let currentUserSelection = null;
let pendingJobs = [];
```

Store recoverable data in `chrome.storage.local`, IndexedDB in the extension context, or an appropriate backend. When the worker restarts, restore state from storage and register event listeners at the top level so the browser can wake the worker.

### 9.2. Register Listeners at the Top Level

Register `runtime.onMessage`, `runtime.onConnect`, `alarms.onAlarm`, and required event listeners when the service worker is evaluated. Do not wait for an async Promise or delayed initialization function before registering listeners, because events may arrive before the listener exists.

### 9.3. Managing Ports

Example Port listener:

```js
chrome.runtime.onConnect.addListener((port) => {
  if (port.name !== 'settings-channel-v1') {
    port.disconnect();
    return;
  }

  if (port.sender?.id !== chrome.runtime.id) {
    port.disconnect();
    return;
  }

  port.onMessage.addListener((message) => {
    if (!isValidPortMessage(message)) {
      port.postMessage({
        version: 1,
        ok: false,
        error: { code: 'INVALID_MESSAGE' },
      });
      return;
    }

    // Dispatch allowlisted message type.
  });

  port.onDisconnect.addListener(() => {
    // Clean up subscriptions, timers, and references tied to this Port.
  });
});
```

In production code, also check the sender's URL, tab/frame, and permissions. The Port name only classifies the channel; it is not a credential or authorization mechanism.

### 9.4. Reconnection and Idempotency

When a Port disconnects, do not retry infinitely. Use bounded backoff and reconnect only when the UI/task still needs it. For write operations or side effects, use a request ID/idempotency key so the server or worker recognizes retries of the same operation.

Never assume a message sent right before worker termination was definitely processed. For important tasks, persist the job first, process it with recoverable states, and send completion events when the caller reconnects.

## 10. Request/Response Over Ports

A Port is purely a bidirectional message channel. If multiple concurrent requests are needed, use a request ID to match responses to the right Promise.

Caller-side example:

```js
function createPortClient(port) {
  const pending = new Map();

  port.onMessage.addListener((message) => {
    if (typeof message?.requestId !== 'string') return;

    const entry = pending.get(message.requestId);
    if (!entry) return;

    clearTimeout(entry.timer);
    pending.delete(message.requestId);
    entry.resolve(message);
  });

  port.onDisconnect.addListener(() => {
    for (const entry of pending.values()) {
      clearTimeout(entry.timer);
      entry.reject(new Error('Port disconnected'));
    }
    pending.clear();
  });

  function request(type, payload, timeoutMs = 5000) {
    const requestId = crypto.randomUUID();

    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        pending.delete(requestId);
        reject(new Error('Port request timed out'));
      }, timeoutMs);

      pending.set(requestId, { resolve, reject, timer });

      try {
        port.postMessage({
          version: 1,
          type,
          requestId,
          payload,
        });
      } catch (error) {
        clearTimeout(timer);
        pending.delete(requestId);
        reject(error);
      }
    });
  }

  return { request };
}
```

The receiver must echo the exact `requestId` in the response. Cap the number of pending requests to prevent one caller from creating excessive Promises and timers. When the Port disconnects, reject all pending requests and let the caller decide whether to retry.

Never automatically retry an operation with side effects without an idempotency key or status check mechanism. The caller cannot know whether the request was processed right before the Port closed.

## 11. Diagnosing Messaging Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Receiving end does not exist | Content script not injected, tab unsupported, or listener gone | Check URL match, reload tab, and inspect content script |
| Message port closed before response | Listener didn't reply, forgot `return true`, or context closed | Check async listener, `sendResponse`, and lifecycle |
| Port disconnects immediately after connect | Wrong Port name, receiver rejected, or tab/frame closed | Check `onConnect`, `port.sender`, and `onDisconnect` |
| Message arrives in wrong frame | `frameId`/`documentId` not specified or multiple frames have listeners | Log `sender.frameId` and check target frame |
| Response matched to wrong request | Missing `requestId` or single global variable used | Use a pending map keyed by `requestId` |
| Retry creates duplicate side effects | Caller didn't know first request ran | Use idempotency keys and persist processing state |
| Service worker loses state | State kept only in global variables | Persist state and restore on worker startup |
| Page message triggers privileged command | Trusted DOM/`window.postMessage` or content script as trusted caller | Verify sender, schema, and authorization in service worker |
| External message rejected | `externally_connectable` mismatch or sender not in allowlist | Check manifest, origin/extension ID, and response contract |

### 11.1. Inspection Tools

- Open the browser's extension management page and check service worker errors.
- Open DevTools for the popup/options page to view its separate console.
- Open DevTools for the target tab to inspect content scripts and frames.
- Log message type, `requestId`, `sender.id`, `sender.tab.id`, and `frameId` when needed; never log tokens, cookies, or full page contents.
- Test whether the service worker stops and restarts between messages.
- Use target browsers to verify Promise/callback behavior and serialization.

Logs should be sufficient to trace a request across contexts without turning the extension into a store of user content. Use random request IDs, log message types and high-level outcomes, and redact sensitive payloads.

## 12. Practice: Extension Messaging with Manifest V3

This lab creates a local extension consisting of a popup, content script, and service worker. The popup sends a message to the content script to read the localhost page's title, and sends messages to the service worker to read/write a preference in extension storage.

The lab does not request permissions to read all tabs, cookies, or other websites' data. The content script is injected only on the localhost page served by the lab.

### Step 1 — Create the Directory Structure

Create two separate directories:

```text
extension-messaging-lab/
  manifest.json
  popup.html
  popup.js
  content.js
  service-worker.js

local-page/
  local-page.cjs
```

### Step 2 — Create the Local Page for the Content Script

In `local-page/local-page.cjs`:

```js
const http = require('node:http');

const html = [
  '<!doctype html>',
  '<html lang="en"><head><meta charset="utf-8">',
  '<meta name="viewport" content="width=device-width, initial-scale=1">',
  '<title>Local page for extension messaging</title></head><body>',
  '<h1>Extension messaging lab</h1>',
  '<p>This page only serves localhost to test content scripts.</p>',
  '<p id="status">No extension action yet.</p>',
  '</body></html>',
].join('\n');

const server = http.createServer((req, res) => {
  if (req.method !== 'GET' || req.url !== '/') {
    res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
    return res.end('Not found');
  }

  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
    'X-Content-Type-Options': 'nosniff',
  });
  res.end(html);
});

server.listen(8080, 'localhost', () => {
  console.log('Open http://localhost:8080');
});
```

### Step 3 — Create manifest.json

In `extension-messaging-lab/manifest.json`:

```json
{
  "manifest_version": 3,
  "name": "Extension Messaging Lab",
  "version": "1.0.0",
  "description": "Local-only example of popup, content script and service worker messaging.",
  "permissions": [
    "storage"
  ],
  "host_permissions": [
    "http://localhost:8080/*"
  ],
  "background": {
    "service_worker": "service-worker.js"
  },
  "action": {
    "default_popup": "popup.html"
  },
  "content_scripts": [
    {
      "matches": [
        "http://localhost:8080/*"
      ],
      "js": [
        "content.js"
      ],
      "run_at": "document_idle"
    }
  ]
}
```

The manifest grants only `storage` permission and host access for the lab's localhost page. Do not expand to `<all_urls>` unnecessarily.

### Step 4 — Create popup.html

In `extension-messaging-lab/popup.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Messaging lab</title>
</head>
<body>
  <h1>Messaging lab</h1>
  <button id="get-title" type="button">Get page title</button>
  <button id="get-preference" type="button">Get preference</button>
  <button id="set-preference" type="button">Set preference</button>
  <pre id="output"></pre>
  <script src="popup.js"></script>
</body>
</html>
```

Do not use inline scripts in the popup. Scripts are loaded from extension files to comply with extension page default CSP.

### Step 5 — Create content.js

In `extension-messaging-lab/content.js`:

```js
const POPUP_URL = chrome.runtime.getURL('popup.html');

function isValidRequest(message) {
  return message !== null &&
    typeof message === 'object' &&
    message.version === 1 &&
    message.type === 'PAGE_TITLE_GET' &&
    typeof message.requestId === 'string' &&
    message.requestId.length <= 80;
}

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (sender.id !== chrome.runtime.id) return;
  if (sender.url !== POPUP_URL) return;
  if (!isValidRequest(message)) return;

  sendResponse({
    version: 1,
    requestId: message.requestId,
    ok: true,
    data: {
      title: document.title,
    },
  });
});
```

The content script returns only the page title without reading forms, cookies, tokens, or arbitrary content. The sender must be the extension's own popup and the message must match the defined schema.

### Step 6 — Create service-worker.js

In `extension-messaging-lab/service-worker.js`:

```js
const POPUP_URL = chrome.runtime.getURL('popup.html');

function isPopupSender(sender) {
  return sender.id === chrome.runtime.id &&
    sender.url === POPUP_URL;
}

function isValidEnvelope(message) {
  return message !== null &&
    typeof message === 'object' &&
    message.version === 1 &&
    typeof message.type === 'string' &&
    typeof message.requestId === 'string' &&
    message.requestId.length <= 80;
}

function sendError(sendResponse, requestId, code) {
  sendResponse({
    version: 1,
    requestId,
    ok: false,
    error: {
      code,
      message: 'The request could not be completed.',
    },
  });
}

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (!isPopupSender(sender)) return;

  if (!isValidEnvelope(message)) {
    sendError(sendResponse, '', 'INVALID_MESSAGE');
    return;
  }

  if (message.type === 'PREFERENCE_GET') {
    chrome.storage.local.get('displayMode')
      .then((values) => {
        sendResponse({
          version: 1,
          requestId: message.requestId,
          ok: true,
          data: {
            displayMode: values.displayMode || 'compact',
          },
        });
      })
      .catch(() => sendError(
        sendResponse,
        message.requestId,
        'STORAGE_UNAVAILABLE'
      ));

    return true;
  }

  if (message.type === 'PREFERENCE_SET') {
    const displayMode = message.payload?.displayMode;
    if (!['compact', 'comfortable'].includes(displayMode)) {
      sendError(sendResponse, message.requestId, 'INVALID_PREFERENCE');
      return;
    }

    chrome.storage.local.set({ displayMode })
      .then(() => {
        sendResponse({
          version: 1,
          requestId: message.requestId,
          ok: true,
          data: { displayMode },
        });
      })
      .catch(() => sendError(
        sendResponse,
        message.requestId,
        'STORAGE_UNAVAILABLE'
      ));

    return true;
  }

  sendError(sendResponse, message.requestId, 'UNKNOWN_MESSAGE_TYPE');
});
```

The service worker accepts preference requests only from the extension's popup. It validates message type and allowlists preference values before writing to storage. Listeners are registered at the top level so the service worker can be woken up by the browser for events.

### Step 7 — Create popup.js

In `extension-messaging-lab/popup.js`:

```js
const output = document.querySelector('#output');

function show(value) {
  output.textContent = JSON.stringify(value, null, 2);
}

function requestId() {
  return crypto.randomUUID();
}

document.querySelector('#get-title').addEventListener('click', async () => {
  try {
    const [tab] = await chrome.tabs.query({
      active: true,
      currentWindow: true,
    });

    if (!tab?.id) throw new Error('No active tab');

    const response = await chrome.tabs.sendMessage(tab.id, {
      version: 1,
      type: 'PAGE_TITLE_GET',
      requestId: requestId(),
    });

    show(response);
  } catch (error) {
    show({
      ok: false,
      message: 'Open or reload http://localhost:8080 first.',
      detail: error.message,
    });
  }
});

document.querySelector('#get-preference').addEventListener('click', async () => {
  try {
    const response = await chrome.runtime.sendMessage({
      version: 1,
      type: 'PREFERENCE_GET',
      requestId: requestId(),
    });
    show(response);
  } catch (error) {
    show({ ok: false, message: error.message });
  }
});

document.querySelector('#set-preference').addEventListener('click', async () => {
  try {
    const response = await chrome.runtime.sendMessage({
      version: 1,
      type: 'PREFERENCE_SET',
      requestId: requestId(),
      payload: {
        displayMode: 'comfortable',
      },
    });
    show(response);
  } catch (error) {
    show({ ok: false, message: error.message });
  }
});
```

The popup uses `tabs.sendMessage` for the content script in the active tab and `runtime.sendMessage` for the service worker. Each request has a `requestId` to correlate responses.

### Step 8 — Run the Local Page and Install the Extension

Run in a terminal:

```sh
node local-page.cjs
```

Open `http://localhost:8080` to verify the local page.

In Chrome/Edge:

1. Open the extensions management page.
2. Enable Developer mode.
3. Click Load unpacked and select the `extension-messaging-lab` directory.
4. Reload the localhost tab after installing the extension so the content script is injected.
5. Open the extension popup.

### Step 9 — Test Each Channel

1. Click **Get page title**. Popup sends `tabs.sendMessage`; content script returns the page title.
2. Click **Get preference**. Popup sends `runtime.sendMessage`; service worker reads `chrome.storage.local` and returns `displayMode`.
3. Click **Set preference**. Service worker accepts only `compact` or `comfortable` and saves the value.
4. Close the popup, reopen it, and click Get preference to verify data persists after the popup closes.
5. Open a non-localhost tab and click Get page title. No content script receives the message; the popup should display a clear error.
6. Open the extension management page and inspect service worker DevTools to observe listeners/logs during interaction.

### Step 10 — Try Altering Messages

- Change `type` to an unsupported value; the service worker must return `UNKNOWN_MESSAGE_TYPE`.
- Change `displayMode` to a value outside the allowlist; the service worker must return `INVALID_PREFERENCE`.
- Send a message missing `requestId` or with a wrong `version`; the handler must reject it.
- Try opening a page outside localhost; the content script is not injected due to restricted manifest matching.

The lab does not implement external messaging, a page bridge, or global tab reading permissions. Those require dedicated allowlists and threat models.

## 13. Extension Messaging Design Checklist

- [ ] Each context has a clear role: popup, content script, service worker, or external page.
- [ ] Choose `sendMessage` for simple requests and Port for genuinely needed bidirectional exchange.
- [ ] Use `tabs.sendMessage` to target content scripts in tabs; do not confuse with `runtime.sendMessage`.
- [ ] Messages have explicit `version`, `type`, `requestId`, and payload schema.
- [ ] Allow only message types present in an allowlist.
- [ ] Verify `sender.id`, `sender.url`/origin, tab, frame, and document when applicable.
- [ ] Do not trust self-reported `tabId`, origin, or permissions from the payload.
- [ ] Treat content scripts as contexts exposed to untrusted DOM/page data.
- [ ] Service worker independently verifies authorization for each privileged action.
- [ ] Do not expose unnecessary generic `FETCH_URL`, `EXECUTE_SCRIPT`, or `READ_ALL_TABS` commands.
- [ ] Do not let page `window.postMessage` directly trigger privileged operations.
- [ ] Open external messaging only to allowlisted origins/extension IDs.
- [ ] Keep async `onMessage` channels open properly; verify behavior on target browsers.
- [ ] Implement timeouts, handle missing receivers, `onDisconnect`, and serialization errors.
- [ ] Ports include `requestId`/correlation, pending request limits, and cleanup.
- [ ] Retries have backoff and idempotency for operations with side effects.
- [ ] Persistent state is stored outside service worker global variables.
- [ ] MV3 service worker event listeners are registered at the top level.
- [ ] Payloads and logs do not contain tokens, cookies, passwords, or unneeded page data.
- [ ] Manifest requests only permissions/host permissions needed by features.
- [ ] Tests cover frames, closed tabs, worker restarts, invalid schemas, and external senders.

## 14. Self-Check Questions

**1.** Why can't the popup directly access JavaScript variables inside a content script?  
**Answer:** They run in separate execution contexts; extension messaging is the data channel between them.

**2.** When do you use `runtime.sendMessage` and when do you use `tabs.sendMessage`?  
**Answer:** `runtime.sendMessage` sends to extension listeners; `tabs.sendMessage` targets a content script in a specific tab.

**3.** When should a Port be used?  
**Answer:** When needing to exchange multiple bidirectional messages or track progress over a connection; do not use Ports for every simple request.

**4.** What problem does `requestId` solve?  
**Answer:** Matching responses to the right requests, especially when multiple requests run concurrently or callers need to retry.

**5.** Why is a content script not an unconditionally trusted caller?  
**Answer:** It interacts with a page-controlled DOM and data; the page can manipulate inputs the content script reads or triggers.

**6.** What is confused deputy in extension messaging?  
**Answer:** A high-privilege service worker executes requests from a less-trusted page/content script without checking permissions and destinations.

**7.** Why is checking `event.origin` insufficient to trust `window.postMessage`?  
**Answer:** A malicious script in the same origin can send origin-valid messages; origin checks do not authenticate the specific script.

**8.** Why should important state not be held in global variables of an MV3 service worker?  
**Answer:** The browser can stop the worker; global variables are lost when the worker restarts.

**9.** What does `return true` mean in the `onMessage` callback pattern?  
**Answer:** Signals that the listener will call `sendResponse` asynchronously and keeps the message channel open.

**10.** Does a Port disconnect guarantee the request was not processed?  
**Answer:** No. The caller may not know whether the receiver processed it before disconnecting; request IDs and idempotency are needed for safe retries.

## Summary

Extension messaging connects popups, content scripts, service workers, and other contexts via one-time messages or bidirectional Ports. Protocols need explicit schemas/versions, request IDs, timeouts, and error contracts. Security depends on verifying senders and every operation: content scripts interact with untrusted DOM, webpage bridges can be spoofed by same-origin scripts, and service workers hold high privileges so confused deputy flaws must be avoided. In Manifest V3, service workers can be terminated; persistent state must be stored outside global variables and Ports must have clear lifecycle/reconnection handling. Grant least privilege, allowlist message types/resources, and test closed tabs/frames, worker restarts, invalid schemas, and external senders.
