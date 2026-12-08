# Content Scripts

## Lesson Objectives

After this lesson, you will be able to:

- Explain what a content script is and distinguish the isolated world from the web page's JavaScript world.
- Understand why JavaScript globals are isolated while the DOM remains a shared surface between extension and page.
- Declare content scripts in the manifest, choosing appropriate `matches`, `run_at`, and frame scopes.
- Design data exchange between content scripts, the extension service worker, and web pages.
- Identify risks of DOM XSS, forged messages, untrusted DOM data, and privilege escalation via extension messaging.
- Apply the principle of least privilege to host permissions, extension APIs, storage, and script injection.
- Test content scripts across multiple origins, frames, navigation states, and malicious page scenarios.

## 1. What Is a Content Script?

A content script is JavaScript injected by a browser extension into a web page matching the extension's rules. It can read and modify the page's DOM, observe events, add supporting UI, or extract data the extension needs to process. A content script is the bridge between the extension and the currently open web document.

For example, an extension that helps users mark external links can have a content script find `a` tags, check `href`, add an icon, or attach event listeners. When selections need to be saved, the script sends a message to the extension service worker to perform operations using extension APIs.

An extension typically has these components:

| Component | Role | Trust Level and Privileges |
| --- | --- | --- |
| Web page | Content and JavaScript provided by the website. | Untrusted from the extension's perspective; may suffer from XSS or intentionally craft fake data/DOM. |
| Content script | Runs in the page context but usually has its own isolated world. | Code shipped by the extension with read/write DOM access; extension API access is restricted by the browser. |
| Extension service worker (Manifest V3) | Handles messages, coordinates APIs, background events, and document-less tasks. | Holds extension permissions granted in manifest; has no tab DOM. |
| Extension page/popup/options | UI owned by the extension. | Runs in the extension origin and uses granted APIs. |
| Browser extension APIs | Provides `tabs`, `storage`, `scripting`, `permissions`, `downloads`, and other capabilities. | Each API requires appropriate permissions; grant only what is truly needed. |

A content script is not an isolated standalone app. It executes on a website's page and interacts with a DOM controlled by that website. Therefore, secure design must distinguish extension-created data from data controllable by the web page.

## 2. Isolated World: Separate JavaScript, Shared DOM

An isolated world is a mechanism that gives content scripts a separate JavaScript environment from the web page. Global variables, functions, and prototypes of the content script are not automatically shared with JavaScript running in the page world. A web page cannot simply read local variables of a content script by accessing `window`.

However, both worlds interact with the same document and DOM. If a content script adds nodes, alters attributes, or attaches data to the DOM, the page can observe those changes. Conversely, the page can modify nodes, replace text, dispatch events, or alter attributes that the content script reads.

```mermaid
flowchart TB
  subgraph BrowserTab[Browser tab]
    subgraph PageWorld[Page JavaScript world]
      P[Website scripts]
      PD[Shared DOM]
    end
    subgraph IsolatedWorld[Extension isolated world]
      C[Content script]
      CG[Private JS globals]
    end
    P <--> PD
    C <--> PD
    C <--> CG
  end
  C <-->|runtime messaging| SW[Extension service worker]
```

Key points to remember:

- JavaScript variables of the two worlds are isolated, but the DOM is a shared communication surface.
- Content in the DOM does not automatically become trusted data just because the content script reads it.
- The page can create or spoof nodes, attributes, forms, custom events, and UI states.
- Extensions should not place tokens, secrets, or internal data in attributes, text nodes, or hidden inputs because page scripts can read the DOM.
- The isolated world reduces conflicts and certain direct variable tampering risks, but it is not a complete sandbox for logic handling untrusted data.

### 2.1. Example of Two JavaScript Worlds

Content script:

```js
// content.js — runs in the isolated world
const extensionPrivateState = {
  featureEnabled: true
};

window.addEventListener("DOMContentLoaded", () => {
  console.log("Content script initialized");
});
```

Website:

```js
// page.js — runs in the page world
console.log(window.extensionPrivateState); // undefined
```

The variable `extensionPrivateState` does not automatically appear on the page world's `window`. However, if the content script writes that value to `document.documentElement.dataset`, the page can read the attribute. Do not use the DOM as a secret store or credential transmission channel.

## 3. Declaring Content Scripts in Manifest V3

Content scripts can be declared statically in the manifest or injected dynamically using `chrome.scripting` when the extension holds appropriate permissions.

Minimal manifest example:

```json
{
  "manifest_version": 3,
  "name": "Link helper",
  "version": "1.0.0",
  "permissions": ["storage"],
  "host_permissions": ["https://app.example.com/*"],
  "background": {
    "service_worker": "service-worker.js"
  },
  "content_scripts": [
    {
      "matches": ["https://app.example.com/*"],
      "js": ["content.js"],
      "run_at": "document_idle"
    }
  ]
}
```

This example only illustrates Manifest V3 structure. Specific permissions must be verified against APIs and browser support. `matches` determines pages where the content script is allowed to run; `host_permissions` grants host access for extension APIs needing host access. Do not widen to `<all_urls>` if the feature only needs a few websites.

### 3.1. `matches` and Website Scope

Match patterns restrict the URLs where a content script can run. Choose the narrowest scheme, host, and path that satisfy the functionality.

Example:

```json
{
  "matches": [
    "https://portal.example.com/account/*",
    "https://portal.example.com/reports/*"
  ]
}
```

If an extension only needs to support one internal application, there is no need to grant access across all subdomains or all websites. Wildcard hosts increase the number of pages that can interact with the extension and increase the amount of sensitive data the extension can observe.

### 3.2. `run_at`

`run_at` determines when the browser injects the content script into the document:

| Value | Timing | When to Use |
| --- | --- | --- |
| `document_start` | After the document is created, before the DOM is fully constructed and before some page scripts. | Need early observation or hooking before page logic runs; DOM nodes may not exist yet. |
| `document_end` | After the DOM is complete, before subresources like images/frames may finish loading. | Need basic DOM structure without waiting for page idle. |
| `document_idle` | Browser chooses a suitable time after document and most initial loading complete. Usually the default. | Suitable for most DOM reading/marking operations and reduces contention with rendering. |

Do not use `document_start` just out of thinking it is safer. If the script needs nodes, wait for the DOM or use `MutationObserver` for dynamically created content. If you need to intercept behavior before page scripts run, define a clear threat model and test on target browsers.

### 3.3. Frames and Iframes

By default, content scripts usually run in the main frame per configuration. `all_frames: true` can request running inside frames matching the pattern. Each frame has its own URL, DOM, and lifecycle; never assume child frames share the same origin or trust level as the parent frame.

Example:

```json
{
  "content_scripts": [
    {
      "matches": ["https://app.example.com/*"],
      "js": ["content.js"],
      "all_frames": true,
      "run_at": "document_idle"
    }
  ]
}
```

Enable `all_frames` only if the feature truly needs to interact with iframes. Certain frames such as `about:blank`, `srcdoc`, or frames with special URLs require separate fallback configuration and differ across browsers. Options such as `match_about_blank` or `match_origin_as_fallback` depend on version/engine; check the documentation of browsers the extension supports. Do not blindly broaden matches to handle non-matching frames.

If the extension only needs the main frame, the service worker should verify `sender.frameId === 0` before processing privileged messages. If child frames are needed, define allowed frame origins/URLs and which actions those frames may request.

## 4. Reading and Modifying the DOM Safely

Content scripts often handle website-provided data: titles, links, article content, account names, or form attributes. The page can change these values at any time. Treat the DOM as untrusted input.

### 4.1. Prefer Node Creation APIs and textContent

Example adding a label to a link:

```js
function addExternalLabel(anchor) {
  const label = document.createElement("span");
  label.className = "extension-external-label";
  label.textContent = "External link";
  anchor.append(label);
}

for (const anchor of document.querySelectorAll("a[href]")) {
  const target = new URL(anchor.href, location.href);
  if (target.origin !== location.origin) {
    addExternalLabel(anchor);
  }
}
```

`textContent` inserts data as text without parsing it as HTML. When creating nodes from page data, use `createElement`, assign text safely, and allow only necessary attributes.

### 4.2. Avoid HTML Injection

Do not concatenate DOM content or page data into `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, or `new Function`.

Unsafe example:

```js
const title = document.querySelector("h1")?.textContent ?? "";
container.innerHTML = `<p>Title: ${title}</p>`;
```

Safer example:

```js
const title = document.querySelector("h1")?.textContent ?? "";
const paragraph = document.createElement("p");
paragraph.textContent = `Title: ${title}`;
container.replaceChildren(paragraph);
```

If rendering HTML is genuinely required, use a maintained sanitizer with an explicit allowlist configuration. Do not treat the isolated world as an excuse to ignore DOM XSS; a content script can still introduce vulnerabilities in extension UI or modify the page in dangerous ways.

### 4.3. Validate URLs Before Use

Do not take `href` from the DOM and pass it directly to privileged APIs or open tabs without parsing and allowlisting scheme/host. Pages can craft `javascript:`, `data:`, or URLs impersonating trusted domains.

```js
function getAllowedHttpUrl(value) {
  try {
    const url = new URL(value, location.href);
    if (url.protocol !== "https:" && url.protocol !== "http:") {
      return null;
    }
    return url;
  } catch {
    return null;
  }
}
```

If business logic supports only certain domains, verify `url.origin` against a specific allowlist. Do not use string checks like `href.includes("example.com")`, because `https://example.com.attacker.test/` also contains that substring.

### 4.4. The DOM Can Change After Reading

SPA pages frequently replace the DOM on internal navigation or data updates. A node can be replaced after the content script inspects it. For important actions, re-read needed values right before sending a request and verify them in the service worker/server. Do not rely on a stale DOM check as proof of current permissions or state.

`MutationObserver` is useful for detecting new nodes, but it does not prove a node is valid. Debounce callbacks, scope observation narrowly, and avoid recursive handling when the extension itself mutates the DOM.

## 5. Exchanging Messages with the Extension Service Worker

Content scripts should not perform all privileged operations themselves. The common pattern is sending a message to the service worker; the service worker checks sender, schema, permissions, and context before calling extension APIs.

Content script example:

```js
const pageTitle = document.title.slice(0, 200);

chrome.runtime.sendMessage({
  type: "SAVE_PAGE_TITLE",
  title: pageTitle
}).then((result) => {
  if (!result?.ok) {
    console.warn("Could not save page title");
  }
});
```

Service worker:

```js
const ALLOWED_ORIGINS = new Set([
  "https://app.example.com"
]);

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (sender.id !== chrome.runtime.id) return;
  if (!sender.tab || sender.frameId !== 0) return;

  let sourceOrigin;
  try {
    sourceOrigin = new URL(sender.url).origin;
  } catch {
    return;
  }

  if (!ALLOWED_ORIGINS.has(sourceOrigin)) return;
  if (!message || message.type !== "SAVE_PAGE_TITLE") return;
  if (typeof message.title !== "string") return;

  const title = message.title.trim().slice(0, 200);
  if (!title) {
    sendResponse({ ok: false });
    return;
  }

  void chrome.storage.local.set({ lastPageTitle: title })
    .then(() => sendResponse({ ok: true }))
    .catch(() => sendResponse({ ok: false }));

  return true;
});
```

This is a Chrome Manifest V3 example. APIs, Promise types, and `MessageSender` details may vary by browser/version. In production, verify `sender.id`, `sender.url`/origin, tab, and frame as required; do not take `tabId`, origin, or permissions from self-reported payload fields. If multiple frames must be allowed, use a dedicated allowlist per frame origin and action.

### 5.1. Message Payloads Are Untrusted Data

Even messages coming from the extension's own content script can contain data extracted from a website-controlled DOM. The service worker must:

- Check that `message` is an object matching the expected schema.
- Allowlist `type` and allowed fields; reject extra fields if the protocol requires strictness.
- Validate data types, lengths, item counts, and URL formats.
- Obtain tab/frame/origin directly from `sender`, never trusting metadata in the payload.
- Verify user permissions and extension state before operating.
- Never turn generic messages into arbitrary command-execution APIs.

Do not build handlers like `{ action: message.action, args: message.args }` that dynamically call privileged functions. Create narrow message types, such as `SAVE_PAGE_TITLE`, `GET_FEATURE_STATE`, or `OPEN_ALLOWED_HELP_PAGE`, each with its own schema and permissions.

### 5.2. Sender Verification Does Not Replace Authorization

Checking the sender identifies which extension context and page/frame sent the message. It does not prove the DOM data is authentic, that the user consented, or that the business operation is authorized. The service worker must still verify permissions, allowlists, user state, and business conditions before acting.

If the extension calls a backend, the backend still needs to authenticate the user and authorize the resource. Do not trust that a request originating from the extension implies user authorization.

## 6. Communication Between Content Script and Page World

Sometimes a content script needs to communicate with the page's JavaScript, such as when a website exposes a JavaScript API that only exists in the page world. `window.postMessage`, DOM events, or another bridge can be used. This is an untrusted boundary: the page can send forged messages, read messages emitted by the extension, and manipulate event ordering.

Example of what a page script might send:

```js
window.postMessage({
  source: "example-page",
  type: "REQUEST_STATUS"
}, location.origin);
```

The content script can listen, but must treat the entire `event.data` as website input:

```js
window.addEventListener("message", (event) => {
  if (event.source !== window) return;
  if (event.origin !== location.origin) return;
  if (!event.data || event.data.type !== "REQUEST_STATUS") return;

  // Return only non-sensitive, allowlisted status.
  window.postMessage({
    source: "link-helper",
    type: "STATUS",
    enabled: true
  }, location.origin);
});
```

Checking `event.origin` and `event.source` is necessary, but does not authenticate the identity of a specific script within the same page origin. Any script running in that origin's page world can construct the same message. Do not use a `source` string like `example-page` as proof of trust.

Do not send tokens, cookies, private keys, internal extension data, or privileged operation results via `postMessage` if the page does not need to know them. If a bridge is required, expose only minimal operations and low-sensitivity data; verify each request in the service worker.

### 6.1. Do Not Trust CustomEvents

A page can dispatch a `CustomEvent` with the same name and detail used by a content script. Therefore, an event like `extension:save-settings` cannot be treated as a trusted command merely because its name has an extension prefix. If events must be used, validate schemas and never allow events to directly trigger privileged APIs.

### 6.2. Do Not Put Privileged Code in the MAIN World

Some injection APIs allow running scripts in the `MAIN` world to interact with page JavaScript variables. When running in the page world, code shares the environment with the website and can be tampered with by the page; it also lacks the extension API access available to the isolated world.

Use the `MAIN` world only when integration with page APIs is genuinely required. Pass minimal data, pass no secrets, do not assume page variables/functions are trustworthy, and route all privileged requests through validated messages in the service worker.

## 7. DOM XSS and Page-Controlled Data

Content scripts can become a source of XSS if they pass page data into HTML, URLs, CSS, or JavaScript unsafely. An extension can also amplify vulnerability impact by reading page data and sending it to a backend or opening external URLs.

Common untrusted data sources:

- `document.title`, `location.href`, text, and attributes in the DOM.
- Values of `input`, `textarea`, `select`, and forms.
- `href`, `src`, `data-*`, or website-generated attributes.
- Messages from `window.postMessage`, `CustomEvent`, or event handlers.
- Content from website APIs, even when rendered into the DOM.
- Data from iframes or cross-origin frames.

Defensive rules:

- Use `textContent`, `createElement`, and safe DOM APIs.
- Avoid `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `eval`, and `new Function`.
- Parse URLs with `URL`, check protocol/origin, and allowlist hosts.
- Do not dynamically create script tags or convert data strings into JavaScript.
- Do not use DOM attributes as credential stores or secret channels.
- Do not send the entire DOM/page text to the service worker or server when only a few fields are needed.
- Context-encode output if displaying data in extension pages.

Content scripts should not assume page data has been server-validated. Websites may suffer from XSS, APIs may return user-generated content, and users can use DevTools to edit the DOM. Server-side validation and authorization remain mandatory for business actions.

## 8. Permissions and the Principle of Least Privilege

Extension permissions dictate which websites and browser APIs an extension can interact with. Broad permissions increase the data the extension can observe and the blast radius if the extension is compromised.

Key concepts:

| Permission/Mechanism | Meaning | Safe Usage |
| --- | --- | --- |
| `host_permissions` | Allows extension to access certain hosts via APIs requiring host access. | Declare only truly needed origins/paths. |
| `content_scripts.matches` | Specifies URLs eligible to receive static content scripts. | Limit to specific websites and business routes. |
| `activeTab` | Grants temporary access to a tab after an eligible user action. | Prefer when the feature only runs upon clicking the extension button. |
| `optional_host_permissions` | Allows requesting additional host access when needed. | Explain purpose and request from explicit user actions. |
| `scripting` | Allows using the scripting API to inject scripts per granted permissions. | Inject only packaged files/code into permitted tabs. |
| `storage` | Allows using the extension storage API per browser support. | Restrict accessible contexts and avoid storing unnecessary secrets. |

Do not request `<all_urls>`, `tabs`, `webRequest`, `cookies`, or other broad permissions just to avoid redesigning. Some APIs may require dedicated permissions; check the exact requirements of the browser and feature.

### 8.1. Action-Based Permissions

If an extension only needs to annotate the current page after the user clicks its icon, `activeTab` and on-demand injection may be preferable to running a content script on every page. This reduces standing privileges and clarifies when the extension is allowed to interact.

When using optional permissions, explain what the extension will read or modify on the website. Do not request new permissions immediately at install time if the feature is not yet needed.

### 8.2. Content Scripts and Cross-Origin Fetch

Content scripts running on a page do not automatically gain arbitrary access to call any host. Requests from a content script are subject to the environment's and browser's constraints; cross-origin requests may require CORS or host permissions depending on the API. For operations needing extension host permissions, it is usually better to delegate to the service worker, which can use declared host permissions.

Do not use the service worker as an arbitrary proxy for URLs sent by the page. Allowlist origin, path, and method; cap response bytes; and never forward extension credentials to hosts outside the allowlist.

## 9. Storage and Sensitive Data

Extensions can use the storage API to save preferences, UI state, or data to sync. Content scripts should not be viewed as a place to keep long-lived secrets.

- Do not embed secret API keys, private keys, or client secrets in the extension bundle; the package can be unpacked and inspected.
- Do not store website session tokens just because a content script can read the DOM or non-HttpOnly cookies.
- Do not write credentials into the page's `localStorage` or DOM attributes.
- Store minimal data, with clear retention and cleanup policies.
- Partition data by account/profile and handle logout/account switching.
- If the browser supports storage access levels, restrict sensitive storage areas to trusted extension contexts; check compatibility before relying on this feature.
- Do not treat encryption using a key embedded in the extension as protection against someone who can read the package and runtime.

If a content script needs preferences, send/receive only necessary fields through the service worker. Avoid returning the entire storage object to every content script on every website.

## 10. Extension CSP and Script Injection

Extension pages have their own Content Security Policy governed by the manifest and browser. Manifest V3 strictly limits remotely executed code; extensions must not fetch JavaScript and execute it as their own code. Bundle required scripts with the extension, update via the release pipeline, and use vetted dependencies.

Example CSP for extension pages in Manifest V3:

```json
{
  "content_security_policy": {
    "extension_pages": "script-src 'self'; object-src 'self'"
  }
}
```

This is a minimal policy example; browsers have their own limits and manifest syntax. Do not add `unsafe-eval` or load remote code to bypass restrictions. Extension pages CSP and website CSP are two separate policies.

Content scripts run in an isolated world, but if an extension injects a `<script>` tag into the DOM to run in the page world, that script may be subject to the page's CSP and share JavaScript privileges with the page. Do not treat script injection as a secure way to call extension APIs.

### 10.1. Web-Accessible Resources

Extension resources declared as web-accessible can be loaded by websites according to declared match rules. Do not place secrets, private configurations, or user data in web-accessible resources. Expose only files genuinely needed for web pages to load, such as a UI asset or minimal bridge script.

## 11. UI Overlays and Clickjacking in Content Scripts

Content scripts sometimes add buttons, banners, or panels onto websites. The DOM is controlled by the page, so the page can move, obscure, or spoof those elements. Conversely, the extension can accidentally cover confirmation buttons, security notices, or important website content.

When creating UI:

- Use dedicated class/id namespaces to avoid CSS collisions.
- Do not spoof website branding, login boxes, or confirmation dialogs.
- Clearly distinguish extension-created elements and provide a way to close/disable them.
- Do not overlap extension buttons on top of payment, deletion, or sensitive confirmation buttons.
- Do not trust a node's position/visibility as proof that the user saw or clicked the right element.
- Handle focus, keyboard, and screen readers; do not steal focus without user request.

Shadow DOM can help isolate extension UI styles from page CSS, but it is not a security boundary. The page can still affect the host element, layout, and elements outside the shadow root; displayed data can still be read through the UI or accessibility tree.

## 12. Navigation, SPAs, and Lifecycle

Content scripts are typically re-created when a new document loads. In SPAs, routes can change via `history.pushState()` without creating a new document; the content script is not necessarily re-executed.

If the extension tracks routes:

- Listen for appropriate signals or observe DOM mutations.
- Do not monkey-patch `history.pushState` in the `MAIN` world without a clear requirement; doing so affects the page and can be tampered with.
- Debounce route handling to avoid duplicate runs.
- Clean up stale listeners, observers, and UI when no longer needed.
- Do not retain data from a previous route when the user switches to a different route or account.
- Re-check URL and permissions before sensitive actions after navigation.

Frames can be created/removed dynamically; tabs can navigate while messages are in flight. The service worker must handle cases where the sender tab/frame has disappeared or its URL changed. Do not rely on stale DOM state when performing asynchronous operations.

## 13. Example of a Secure Content Script Architecture

The following example shows a content script collecting only a short title on an allowlisted website, then sending a narrowly schema-defined message to the service worker. The service worker pulls sender info directly and saves only when origin/frame match.

`manifest.json`:

```json
{
  "manifest_version": 3,
  "name": "Page note helper",
  "version": "1.0.0",
  "permissions": ["storage"],
  "host_permissions": ["https://portal.example.com/*"],
  "background": {
    "service_worker": "service-worker.js"
  },
  "content_scripts": [
    {
      "matches": ["https://portal.example.com/*"],
      "js": ["content.js"],
      "run_at": "document_idle"
    }
  ]
}
```

`content.js`:

```js
function getPageTitle() {
  return String(document.title || "").trim().slice(0, 200);
}

async function saveTitle() {
  const title = getPageTitle();
  if (!title) return;

  try {
    await chrome.runtime.sendMessage({
      type: "SAVE_PAGE_TITLE",
      title
    });
  } catch {
    // Service worker may be inactive or tab may have navigated.
  }
}

void saveTitle();
```

`service-worker.js`:

```js
const ALLOWED_ORIGIN = "https://portal.example.com";

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (sender.id !== chrome.runtime.id) return;
  if (!sender.tab || sender.frameId !== 0) return;

  let origin;
  try {
    origin = new URL(sender.url).origin;
  } catch {
    return;
  }

  if (origin !== ALLOWED_ORIGIN) return;
  if (message?.type !== "SAVE_PAGE_TITLE") return;
  if (typeof message.title !== "string") return;

  const title = message.title.trim().slice(0, 200);
  if (!title) {
    sendResponse({ ok: false });
    return;
  }

  void chrome.storage.local.set({ lastPageTitle: title })
    .then(() => sendResponse({ ok: true }))
    .catch(() => sendResponse({ ok: false }));

  return true;
});
```

This is an architectural example, not a complete data-saving feature. `document.title` is controlled by the website and may contain unwanted content; the service worker limits its length and stores it only as text. If the extension sends data to a server, it must notify users, limit data, authenticate with the backend, and apply a privacy policy. In a real application, also avoid overwriting a single shared value when multiple tabs are active; store per tab/document ID or let the user explicitly choose to save.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking isolated world makes DOM trustworthy | Page can create/modify nodes and data read by the content script. | Treat DOM as untrusted input; validate schema and URLs. |
| Putting page data into `innerHTML` | DOM XSS in extension UI or page. | Use `textContent`, `createElement`, and a sanitizer when HTML is truly needed. |
| Using `postMessage` as an authentication channel | Same-origin pages can forge messages. | Check origin/source, treat payload as untrusted, and send no secrets. |
| Service worker trusting `tabId` or origin from payload | Content script/page can request actions on other tabs/hosts. | Use browser-provided `sender.tab`, `sender.url`, and `sender.frameId`. |
| Messages with arbitrary actions | Content script becomes a proxy for privileged APIs. | Use a message type allowlist, strict schema, and per-action authorization. |
| Using `<all_urls>` for a narrow feature | Extension can read/touch more websites than needed. | Use narrow match patterns, `activeTab`, or optional host permissions. |
| Enabling `all_frames` without frame checks | Extension processes data from unexpected iframes. | Verify frame URL/origin and enable only when needed. |
| Injecting scripts into `MAIN` world to gain access | Code runs alongside page, easy to tamper with and loses isolated-world boundary. | Keep privileged logic in service worker/isolated world; narrow bridge when required. |
| Storing secrets in bundle or DOM | Websites or users can extract them. | Do not embed secrets; do not place internal data in DOM. |
| Assuming Shadow DOM is a sandbox | Host/layout and rendered content remain affected by the page. | Use Shadow DOM for style isolation, not as a trust boundary. |

## 15. Testing Content Scripts

Test on local extension builds and test websites. Do not use real account data or production hosts outside granted permission scopes.

| Scenario | How to Test | Expected Result |
| --- | --- | --- |
| Match pattern | Open an allowed page and a page outside the allowlist. | Content script runs only on declared URLs. |
| Isolated world | Create a global variable with the same name in page script and content script. | Variables are not shared between the two worlds. |
| DOM tampering | Website changes content/attributes after content script reads them. | Extension does not treat stale values as proof; critical actions are re-verified. |
| DOM XSS | Put fake HTML strings in title/text/attributes. | Extension UI renders as text, creating no executable nodes. |
| URL scheme | Put `javascript:`, `data:`, and fake domains in `href`. | URLs are rejected per protocol/origin allowlist. |
| Forged message | Page sends forged `postMessage` or `CustomEvent`. | Bridge neither executes privileged actions nor returns sensitive data. |
| Invalid runtime message | Send messages missing fields, wrong types, or oversized fields. | Service worker rejects messages and does not call APIs. |
| Sender/frame validation | Send from disallowed frames or different origins. | Service worker rejects based on sender metadata. |
| SPA navigation | Use `pushState`, change routes, and update DOM. | Content script handles routes properly without creating duplicate observers/listeners. |
| Frame lifecycle | Create and remove iframes, navigate frames. | Extension processes only permitted frames and cleans up state when frames disappear. |
| Permission scope | Revoke host permission or test out-of-scope tab. | Extension handles permission errors without trying to access out-of-allowlist hosts. |
| Service worker restart | Let worker terminate, then send a new message. | Content script handles Promise/rejections and worker re-initializes needed state. |

### 15.1. Observing with DevTools

In Chrome, open `chrome://extensions`, enable Developer mode, and open DevTools for the extension/service worker or content script from the corresponding extension/tab view. UI and DevTools attachment methods differ across browsers.

Check:

1. Does the content script appear in the expected frame and at the right `run_at` timing?
2. Are page world and isolated world consoles separated as expected?
3. Do extension DOM changes expose internal data or create unsafe nodes?
4. Do messages reaching the service worker have valid schemas, sender URLs, and frame IDs?
5. Does the service worker reject forged messages or messages from origins outside the allowlist?
6. Does the manifest request only necessary host/API permissions with no redundant wildcards?
7. Does the Network panel show unexpected requests or page data being transmitted?
8. After navigation/reload, are old observers, listeners, and UI properly cleaned up?

DevTools only assists observation. Message validation logic, URL allowlists, and permissions must be tested with automated tests suited to the extension codebase. Do not include tokens, cookies, or sensitive page contents in shared screenshots/logs.

## 16. Practice Exercise

Build a small Manifest V3 extension that runs only on `https://portal.example.com/*`, adds a UI label, and sends the page title to the service worker to store a test preference.

1. Declare a static content script with a narrow match pattern and `run_at: "document_idle"`.
2. Read the page title and display it using `textContent`; do not put DOM data into `innerHTML`.
3. Send a message with a fixed `type` and minimal schema to the service worker.
4. In the service worker, check `sender.id`, `sender.url`, `sender.tab`, `sender.frameId`, and schema before writing to storage.
5. Test messages with forged types, overly long titles, fake URLs, and messages from other frames; verify rejection.
6. Craft DOM containing fake HTML strings and `javascript:` links; verify the content script does not execute or open those URLs.
7. Send forged `postMessage` from the page world and verify the bridge does not leak extension data.
8. Test SPA navigation and iframes to verify lifecycle, match scope, and cleanup.
9. Review the manifest to remove unneeded permissions and document the rationale for each permission.
10. Record what data the extension reads, stores, and sends; remove unneeded fields.

You complete the exercise when you can demonstrate that the isolated world does not make the DOM trustworthy, messages are validated before calling privileged APIs, the content script runs only on allowed hosts/frames, and page data cannot trigger DOM XSS or arbitrary privileged actions.
