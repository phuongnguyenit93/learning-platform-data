# Extension Security: Protecting Browser Extensions

## 1. What Is Extension Security?

**Extension security** is the practice of designing, implementing, distributing, and operating browser extensions so that access to web pages, user data, and browser APIs is always restricted to its intended purpose. A browser extension can read or modify page content, observe tabs, store data, send requests to servers, and interact with the operating system through granted APIs. These capabilities make extensions useful, while also meaning that a buggy or compromised extension can have broad impact.

An extension typically consists of a manifest, extension pages such as popup/options, a background service worker, content scripts, and bundled resources. These components run in different environments and have different privileges. The boundaries between the extension, web pages, external servers, and native applications must be clearly defined.

For example, an extension that helps manage orders may need to read an admin page's content to extract order IDs. If the extension requests permission to read all websites, stores session tokens in synced storage, and loads JavaScript from a CDN, a flaw in a vendor or publisher account can expose data far beyond the feature's scope.

**Principle:** request only minimum permissions, keep executable logic within the reviewed extension package, validate every message crossing component boundaries, and treat data from web pages as untrusted input. Do not treat installing an extension from a store as proof that it is safe.

This article belongs to the **Browser extension** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The content connects extension security with origins, DOM, storage, cookies, CSP, messaging, supply chain, and browser security boundaries.

After this lesson, you will be able to:

- Describe the components of an extension and the trust boundaries between them.
- Distinguish between an extension page, a content script isolated world, and a page main world.
- Design a manifest with minimal permissions and host permissions.
- Use activeTab or optional permissions when access is only needed upon user action.
- Validate message sender, origin, frame, and schema.
- Avoid DOM injection, XSS, and postMessage abuse.
- Store data with the proper scope and avoid exposing secrets in extension storage.
- Understand extension CSP and restrictions on executing remote code.
- Control web-accessible resources and external messaging.
- Manage dependencies, updates, publisher accounts, and native messaging.
- Test extensions in a local environment and handle release incidents.

## 2. The Browser Extension Security Model

An extension is not an ordinary website. The browser grants an extension certain privileged APIs via its manifest and permission grants. Extension components also do not share the same execution environment.

Common components:

| Component | Role | Security Boundary |
|---|---|---|
| Manifest | Declares version, entry points, permissions, and resources | Serves as the extension's privilege and configuration declaration |
| Extension page | Popup, options, side panel, or internal page | Runs in the extension origin |
| Background service worker | Handles events and background tasks | Can use extension APIs according to permissions |
| Content script | Interacts with the DOM of permitted pages | Runs in an isolated world but shares the DOM with the page |
| Page main world | The website's JavaScript | Must not be considered a trusted environment |
| Remote server | API or service the extension connects to | May receive data and return untrusted content |
| Native host | Local application via Native Messaging | May have higher OS privileges than the extension |

A simplified diagram:

```mermaid
flowchart TD
    U["User"]
    P["Web page: main world"]
    C["Content script: isolated world"]
    B["Extension service worker"]
    E["Extension page: popup/options"]
    R["Remote API"]
    N["Native host (if any)"]

    U --> P
    E -->|"user action / runtime message"| B
    C <-->|"Shared DOM; isolated JS globals"| P
    C <-->|"runtime messaging"| B
    B <-->|"HTTPS request"| R
    B <-->|"Native Messaging"| N
```

An extension can read page data through a content script or the scripting API when permissions allow. Some extension pages can send cross-origin requests to granted hosts. The browser enforces permissions and origins, but the extension must still verify data, sender identity, and business-level authorization.

### 2.1. Threat Model

Common threat sources:

- A malicious website attempting to send forged data or DOM to a content script.
- XSS on a website altering the DOM that the extension reads.
- Forged or schema-invalid messages passing through postMessage/runtime messaging.
- An extension having a malicious dependency added or its publisher account compromised.
- Overly broad permissions exposing data across many websites.
- Tokens or sensitive data stored in inappropriate storage.
- An extension page having XSS and an attacker seizing extension API privileges.
- A native host handling messages unsafely.
- A new update introducing unwanted behavior.
- Logs, telemetry, or analytics sending page data externally.

Identify the assets to protect, which actors can interact, which APIs grant privileges, and what data leaves the browser before implementing.

### 2.2. Extension Permissions Are Not User Application Authorization

A host permission may allow an extension to access an origin via browser APIs. It does not prove the user is authorized to read every record on that server. If the extension calls business APIs, the server must still authenticate the session and enforce authorization for every operation.

Do not use an extension ID, tab ID, or storage key as proof that the user has been granted business-level authorization.

## 3. Manifest and the Principle of Least Privilege

The manifest declares what permissions the extension needs and which components the browser launches. With Manifest V3, for example, an extension that operates only on a specific portal page:

```json
{
  "manifest_version": 3,
  "name": "Portal Helper",
  "version": "1.0.0",
  "permissions": [
    "storage"
  ],
  "host_permissions": [
    "https://portal.example.com/*"
  ],
  "background": {
    "service_worker": "service-worker.js"
  },
  "content_scripts": [
    {
      "matches": [
        "https://portal.example.com/*"
      ],
      "js": [
        "content.js"
      ],
      "run_at": "document_idle"
    }
  ],
  "action": {
    "default_title": "Portal Helper"
  },
  "content_security_policy": {
    "extension_pages": "script-src 'self'; object-src 'self';"
  }
}
```

This is an illustrative example for Chrome Manifest V3. Firefox and other browsers may support Manifest V3 with differences in APIs, background models, and policies. Check the documentation of the target browser.

### 3.1. permissions and host_permissions

The two declaration groups serve different purposes:

- `permissions`: access permissions for browser APIs such as storage, scripting, tabs, or downloads.
- `host_permissions`: access permissions for specific websites/origins for APIs that require host access.

Some APIs like `tabs` allow reading sensitive tab properties such as URL or title. If you only need to operate on the current tab after the user clicks the extension, consider `activeTab` instead of broad permissions.

Do not declare a permission just because "it might be needed later." Every permission needs a purpose, an owner, and a way to test it.

### 3.2. activeTab

`activeTab` grants temporary access to the current tab after an explicit user action such as clicking the extension's action button. It fits tools that only analyze a page when the user actively requests it.

Example manifest:

```json
{
  "manifest_version": 3,
  "name": "On-demand Page Inspector",
  "version": "1.0.0",
  "permissions": [
    "activeTab",
    "scripting"
  ],
  "background": {
    "service_worker": "service-worker.js"
  },
  "action": {
    "default_title": "Inspect this page"
  }
}
```

The service worker only injects a function to read non-sensitive information after the action click:

```js
chrome.action.onClicked.addListener(async (tab) => {
  if (!tab.id) return;

  const results = await chrome.scripting.executeScript({
    target: { tabId: tab.id },
    func: () => ({
      title: document.title,
      path: location.pathname
    })
  });

  console.log("Page summary:", results[0]?.result);
});
```

This snippet illustrates an action triggered by a user gesture. Do not send the entire DOM, URL query, form values, or tokens to a server if the feature does not need them. The API may fail to inject into certain special browser pages or restricted pages.

### 3.3. Optional Permissions

If the extension only needs to access a website after the user enables a feature, use optional permissions to request access when needed:

```json
{
  "manifest_version": 3,
  "name": "Optional Site Access",
  "version": "1.0.0",
  "optional_host_permissions": [
    "https://portal.example.com/*"
  ],
  "action": {
    "default_title": "Enable portal support"
  }
}
```

Example requesting permission when the user clicks a button on an extension page:

```js
enableButton.addEventListener("click", async () => {
  const granted = await chrome.permissions.request({
    origins: ["https://portal.example.com/*"]
  });

  if (granted) {
    status.textContent = "Permission granted for portal.";
  } else {
    status.textContent = "User has not granted permission.";
  }
});
```

Permission requests must be triggered from an appropriate user action. Clearly explain what the permission allows the extension to do and provide baseline functionality when the user declines.

### 3.4. Overly Broad Host Permissions

Patterns like `https://*/*` or `<all_urls>` can grant the extension access across a very large scope. If the extension reads content on every page, a minor bug in message handling can expose data from email, banking, admin consoles, or internal applications.

Host permissions are granted per origin; the path portion in a host permission pattern does not create a per-route permission boundary. Use specific origins to restrict websites, then use `content_scripts.matches` or extension logic to limit the routes to process. If the feature needs multiple websites, consider requesting permission per website when the user enables the feature.

### 3.5. Permission Review

For each permission, document:

| Question | Example |
|---|---|
| Which feature needs the permission? | Read the title of the currently open tab |
| Which component uses the permission? | Background service worker |
| Can a narrower permission be used? | activeTab instead of tabs |
| When is the permission used? | After clicking the action |
| What data is read/sent? | Title and route name |
| What happens if the permission is denied? | Disable the page analysis feature |

## 4. Content Scripts and the Isolated World

### 4.1. Where Do Content Scripts Run?

Content scripts typically run in an **isolated world**. They have a separate global scope from the page's JavaScript. Variables or functions in the page main world do not automatically become variables in the content script, and vice versa.

However, both environments interact with the document's DOM. The page can modify elements, attributes, text, and events that the content script reads. Therefore, the isolated world partially protects the JavaScript environment, but the DOM remains an untrusted data channel.

Example of a content script reading content:

```js
const title = document.querySelector("h1")?.textContent ?? "";

chrome.runtime.sendMessage({
  type: "PAGE_TITLE",
  payload: {
    title: title.slice(0, 200)
  }
});
```

The page can modify the `h1` content before the content script reads it. If the background uses the title to decide a sensitive action, it must treat it as page-controlled data and verify it in an authoritative place.

### 4.2. Do Not Trust the DOM as Business Data

The DOM may contain:

- Content entered by other users.
- Data altered by XSS.
- Forged attributes injected by the page.
- Hidden inputs or dynamically created elements.
- Text that looks like an order ID but is not verified by the server.

A content script can read the DOM to assist the UI, but do not use DOM values as access permissions, payment amounts, identity, or transaction status without backend verification.

### 4.3. Main World

Some APIs allow injecting code into the page main world. When running in the main world, code shares the JavaScript environment with the website and can have functions overridden, prototypes altered, or behavior observed by the page.

Only use the main world when you must interact with a JavaScript API that the isolated world cannot access. Keep the snippet short, do not include secrets, and treat all data exchanged with the page as untrusted.

### 4.4. Do Not Expose Secrets via the DOM

Do not place extension tokens, API keys, or sensitive data in:

- Element `data-*` attributes.
- Hidden inputs or comments in the DOM.
- Window global variables.
- Script tags or inline JSON readable by the page.
- URL queries or fragments.
- Messages broadcast to all frames.

The page can read the DOM and values the extension writes into it. If results must be displayed, include only the minimum data the page actually needs.

## 5. Messaging Between Content Script and Service Worker

Messaging is a critical boundary. A content script can send messages to the background service worker using the runtime API. The service worker must verify the sender and schema before processing.

### 5.1. Verifying the Sender

Example of a service worker accepting messages only from a content script on the expected origin and top frame:

```js
chrome.runtime.onMessage.addListener(
  (message, sender, sendResponse) => {
    if (sender.id !== chrome.runtime.id) return;

    if (!sender.tab || sender.frameId !== 0) return;

    let senderUrl;
    try {
      senderUrl = new URL(sender.url || sender.tab.url);
    } catch {
      return;
    }

    if (senderUrl.origin !== "https://portal.example.com") return;

    if (
      message === null ||
      typeof message !== "object" ||
      message.type !== "PAGE_TITLE"
    ) {
      return;
    }

    const title = message.payload?.title;

    if (typeof title !== "string" || title.length > 200) {
      return;
    }

    sendResponse({
      ok: true,
      acceptedLength: title.length
    });
  }
);
```

This check demonstrates verifying sender ID, tab, frame, and origin. Real-world applications must also validate every field, enforce size limits, check action permissions, and avoid performing sensitive actions based solely on a message from a content script.

`sender.url` and `sender.tab.url` may differ depending on the message/frame type. If the extension supports iframes, clearly define which frames are allowed and verify origin/frame as required.

### 5.2. Validate Schema and Restrict Messages

Do not accept arbitrary objects and forward them to APIs or the filesystem. Define specific message types, data types, length limits, and valid value sets.

For example, only accept record IDs matching a defined format:

```js
function parseRecordRequest(message) {
  if (!message || typeof message !== "object") {
    return null;
  }

  if (message.type !== "GET_RECORD_STATUS") {
    return null;
  }

  const recordId = message.payload?.recordId;

  if (
    typeof recordId !== "string" ||
    !/^[A-Z0-9-]{1,32}$/.test(recordId)
  ) {
    return null;
  }

  return { recordId };
}
```

Schema validation does not prove the sender is authorized to read the record. The backend must still check the user/session and authorization.

### 5.3. Do Not Use Messages as Generic Commands

Avoid designing messages like:

```json
{
  "type": "EXECUTE",
  "command": "..."
}
```

or accepting arbitrary URLs/paths and having the background fetch or open files on demand. Design messages around narrow business actions such as `GET_VISIBLE_ORDER_SUMMARY` or `SAVE_USER_PREFERENCE`, then validate each parameter.

### 5.4. postMessage Between Page and Content Script

If you must build a bridge between the page main world and a content script, the page can send forged messages. Verify source, origin, and schema:

```js
const trustedPageOrigin = "https://portal.example.com";

window.addEventListener("message", (event) => {
  if (event.source !== window) return;
  if (event.origin !== trustedPageOrigin) return;

  const data = event.data;

  if (
    data === null ||
    typeof data !== "object" ||
    data.channel !== "portal-helper" ||
    data.type !== "REQUEST_STATUS"
  ) {
    return;
  }

  // Data is still untrusted; only process allowlisted fields.
  chrome.runtime.sendMessage({
    type: "GET_VISIBLE_STATUS",
    payload: {
      itemId: String(data.itemId || "").slice(0, 32)
    }
  });
});
```

Checking `event.origin` helps identify the origin of the document sending the message. Checking `event.source` helps restrict to the exact window. However, legitimate scripts on the page can also send messages; these checks do not turn the payload into trusted business data.

### 5.5. External Messaging

If the extension does not need to communicate with other extensions or external websites, do not enable external messaging. When using `onMessageExternal` or `onConnectExternal`, allowlist specific extension IDs/origins, validate schemas, and limit actions.

Do not accept every sender simply because the message arrived via a browser API. External messaging opens an additional attack surface that requires separate review.

## 6. Storage and Secret Management

### 6.1. Storage Areas

Chrome extensions have multiple storage areas with different lifecycles and sync capabilities:

| Storage | Characteristics | When to Use |
|---|---|---|
| `storage.local` | Stored on device, persists across browser restarts | Non-sensitive preferences or caches |
| `storage.sync` | Can sync across devices via browser account | Small non-sensitive settings |
| `storage.session` | Temporary state during the browser extension session | Short-term cache, temporary state |
| `storage.managed` | Values provisioned by organization administrators | Enterprise policies |

APIs and capabilities can vary by browser/version. Do not assume all storage areas have the same protection level or access scope.

### 6.2. Extension Storage Is Not a Secret Vault

Do not store long-lived API keys, passwords, broadly scoped refresh tokens, or private keys in storage merely because it belongs to the extension origin. Storage can be read by privileged extension code, obtained via profile compromise, debug tooling, or an extension page with XSS.

`storage.sync` can also sync data across accounts and multiple devices. Do not store sensitive data in sync storage without an appropriate protection design.

If tokens are required, prefer short-lived, narrowly scoped, revocable tokens; keep them server-side when possible. Do not embed administrative secrets in the extension package because users can unpack the package.

### 6.3. Restricting Storage Access

If the browser supports it, restrict storage areas to trusted extension contexts only:

```js
await chrome.storage.local.setAccessLevel({
  accessLevel: "TRUSTED_CONTEXTS"
});
```

This API may differ across browsers and versions. Check compatibility before relying on it. Even when content scripts are restricted, an extension page with XSS is still a trusted context and can access the data.

### 6.4. Controlled State Storage

- Store only necessary fields.
- Do not store full page DOMs or request headers.
- Set retention and cleanup policies.
- Validate schemas when reading legacy data.
- Handle cases where storage has been modified or is incompatible.
- Do not use storage values as authorization.
- Separate preferences from tokens/credentials.
- Provide explicit sign-out/revoke actions.

Example of validating a preferences schema:

```js
async function loadPreferences() {
  const stored = await chrome.storage.local.get("preferences");
  const value = stored.preferences;

  if (
    !value ||
    typeof value !== "object" ||
    typeof value.showBadge !== "boolean"
  ) {
    return { showBadge: true };
  }

  return {
    showBadge: value.showBadge
  };
}
```

## 7. Extension CSP and Remote Code

### 7.1. CSP for Extension Pages

Manifest V3 provides a Content Security Policy for extension pages. For example:

```json
{
  "content_security_policy": {
    "extension_pages": "script-src 'self'; object-src 'self';"
  }
}
```

The policy restricts script execution sources in extension pages. Bundle reviewed code and avoid relaxing the policy unnecessarily.

### 7.2. Do Not Load Remote Executable Code

Do not fetch JavaScript from a CDN or server and execute it inside the extension:

```js
// Unsafe: remote code execution in extension.
const response = await fetch("https://cdn.example.net/extension-code.js");
const source = await response.text();
new Function(source)();
```

Also do not use `eval()` or equivalent techniques to execute strings received from a server. Manifest V3 requires executable logic to reside within the extension package under applicable policies; remote hosted code and dynamic evaluation are not safe ways to update an extension.

Data such as JSON or configuration with a clear schema can be fetched from a server, but never turn that data into source code. Validate the data, limit its size, and do not interpret strings as commands.

### 7.3. Do Not Use Untrusted Dynamic HTML

Extension pages can have strong privileges. If a page has DOM XSS, an attacker can abuse extension APIs that ordinary web pages do not have.

Do not pass data from tabs, servers, or storage into `innerHTML`. Use `textContent`, safe DOM APIs, and escaped templates. Avoid inline event handlers and keep CSP strict.

### 7.4. CSP Does Not Replace Validation

CSP helps restrict script sources and certain forms of injection, but it does not fix authorization logic, message validation, or data flows. If an extension allows a legitimate script to send entire tab contents to a server, CSP will not prevent that behavior when the endpoint is already allowlisted.

## 8. Web-Accessible Resources

### 8.1. What Are Exposed Resources?

An extension may need to allow websites to load certain resources such as icons, images, or helper pages. Manifest V3 uses `web_accessible_resources` to declare which resources can be accessed from web pages and which origins are allowed to request them.

Example exposing only an icon to a specific portal:

```json
{
  "web_accessible_resources": [
    {
      "resources": [
        "images/status-icon.svg"
      ],
      "matches": [
        "https://portal.example.com/*"
      ]
    }
  ]
}
```

Do not expose entire extension directories or files containing internal configuration if unnecessary.

### 8.2. Security Impact

Web-accessible resources can be accessed by pages according to browser rules. This can reveal extension structure, create a fingerprinting surface, or allow pages to interact with resources unexpectedly.

Expose only necessary resources, limit match patterns, and review every added file. Do not treat hard-to-guess resource URLs as an authorization mechanism.

## 9. Host Permissions and Cross-Origin Requests

### 9.1. Host Permissions Grant Access to the Extension

An extension page or service worker may need to call APIs on external domains. Host permissions allow the extension to use certain cross-origin APIs under browser policy.

Example manifest declaring a specific API:

```json
{
  "host_permissions": [
    "https://api.example.net/*"
  ],
  "permissions": [
    "storage"
  ],
  "background": {
    "service_worker": "service-worker.js"
  }
}
```

Sending a request from the service worker:

```js
async function loadSummary() {
  const response = await fetch(
    "https://api.example.net/v1/summary",
    {
      method: "GET",
      credentials: "omit",
      headers: {
        "Accept": "application/json"
      }
    }
  );

  if (!response.ok) {
    throw new Error("API request failed");
  }

  return response.json();
}
```

This example uses `credentials: "omit"` when the API does not need website cookies. If the API requires authentication, use a well-designed token/session mechanism and ensure the server verifies authorization.

### 9.2. Do Not Confuse Host Permissions with CORS or Authorization

Host permission is a privilege granted by the browser to the extension. It does not grant access to every user's data on the server and does not replace authentication.

CORS primarily controls whether web page JavaScript can read cross-origin responses. Extension APIs may have their own host permission rules, but the server must still verify identity and business authorization. Do not use the extension as a proxy to bypass API access controls.

### 9.3. Do Not Send Credentials Automatically When Unneeded

Set `credentials: "omit"` when the request does not require cookies. If using `include`, understand which cookies may be sent, SameSite/partitioning behavior, and browser credential policies. Do not send website session cookies to analytics servers or other APIs.

## 10. DOM, XSS, and Data from Pages

### 10.1. Page Data Is Untrusted Input

Content scripts reading the DOM may receive text created by the website or user-generated content. If that text is inserted into the extension popup or options page using `innerHTML`, malicious content can become DOM XSS in the extension origin.

Unsafe example:

```js
const pageText = document.querySelector(".customer-note")?.textContent;
result.innerHTML = pageText;
```

Safer example:

```js
const pageText = document.querySelector(".customer-note")?.textContent ?? "";
result.textContent = pageText;
```

If rich text is needed, use a reviewed sanitizer with a specific element/attribute allowlist. Avoid writing custom regex-based sanitizers.

### 10.2. Do Not Execute Code from the DOM

Do not read attributes like `data-command`, `onclick`, script text, or URLs from the DOM and execute them as commands. If the page needs to send data to the extension, accept only schema-validated values and do not expose an arbitrary execution API.

### 10.3. URL Validation

If the extension opens a URL provided by a page, parse it with `URL` and allowlist scheme/origin. Do not allow `javascript:`, `data:`, or unusual protocols when unnecessary.

Example allowing only HTTPS links from a set of domains:

```js
function isAllowedHelpUrl(value) {
  try {
    const url = new URL(value);

    return (
      url.protocol === "https:" &&
      ["docs.example.com", "support.example.com"].includes(url.hostname)
    );
  } catch {
    return false;
  }
}
```

Check the exact hostname; do not use string checks like `endsWith("example.com")` without verifying domain boundaries. If subdomains are needed, define explicit suffix rules.

### 10.4. Do Not Let the Extension Become a Confused Deputy

Confused deputy occurs when an extension has higher privileges than the page, receives commands from the page, and uses those privileges on behalf of the page without verifying intent/authorization.

For example, a page sends a message asking the extension to fetch an arbitrary URL using broad host permissions. If the extension performs the request with its own privileges, the page can abuse the extension to access resources the page is not allowed to read.

Restrict message APIs to specific tasks, verify origin, require user gestures for sensitive operations, and do not let pages choose arbitrary URLs.

## 11. External Messaging and Native Messaging

### 11.1. External Messaging

An extension can allow external websites or other extensions to send messages via external messaging APIs. Enable this only if the feature truly requires it.

- Declare an allowlist of website/extension IDs in the manifest when applicable.
- Check sender ID, sender origin, or URL per the browser API.
- Validate schemas and enforce size limits.
- Do not accept generic execution commands.
- Do not return sensitive data just because the sender knows the extension ID.
- Log necessary events without storing sensitive payloads.

### 11.2. Native Messaging

Native Messaging allows an extension to communicate with a native application installed on the machine. This is a critical boundary because the native host can access the filesystem, processes, devices, or OS resources with the user's privileges.

A secure design requires:

- Declaring only allowed extension IDs in the native host manifest.
- Validating JSON messages, data types, and sizes.
- Not concatenating message input into shell commands.
- Not executing files or paths provided by the extension/page unless allowlisted.
- Running the native host with minimum OS privileges.
- Not logging secrets or sensitive data.
- Verifying that every opened file resides inside an allowed directory.

Do not treat the native host as an unconditionally trusted process simply because it is invoked by the extension.

## 12. Supply Chain, Dependencies, and Updates

### 12.1. An Extension Package Is Distributed Software

An extension may depend on npm libraries, analytics SDKs, tags, or vendor-provided code. If a dependency is compromised, an attacker can inject code into the package and inherit the permissions the extension already holds.

Reduce risk by:

- Keeping dependencies minimal.
- Using lockfiles and reviewing version changes.
- Monitoring security advisories and patches.
- Avoiding unmaintained dependencies.
- Reviewing the source/build output of critical dependencies.
- Not loading executable code from remote servers.
- Using a controlled build pipeline with traceable artifacts.
- Inspecting the final package before release.

### 12.2. Publisher Account

A developer/store account can push updates to existing users. Protect publisher accounts with MFA, dedicated credentials, role-based access, and approval workflows.

Do not share passwords or signing keys in chat/logs. If the platform supports signing key management, protect keys in a dedicated system and maintain a recovery/revocation process.

### 12.3. Update Reviews

Every update should review:

- Have manifest permissions increased?
- Have host permissions broadened?
- Have new content scripts or web-accessible resources been added?
- Are there new dependencies or native messaging hosts?
- Has the data flow changed?
- Is additional page content or identifiers being sent externally?
- Have new execution paths from remote data been added?
- Has CSP or message validation been relaxed?

Store reviews and package signing help manage distribution, but they do not replace the development team's code review and threat modeling.

### 12.4. Rollback and Incident Response

Know how to halt or roll back an update, revoke backend tokens, disable API keys, notify users, and investigate data that may have been exfiltrated. Retain versions, release artifacts, changelogs, and release timestamps for traceability.

## 13. Extension Privacy and Telemetry

An extension can observe the content of pages or URLs a user opens. This is sensitive data even if the extension does not store passwords.

Before collecting telemetry:

- State clearly which events are sent and why.
- Do not send full URLs, queries, fragments, or page text by default.
- Do not collect form inputs, emails, tokens, or account content.
- Use route categories or aggregate events if they meet the goal.
- Limit retention and access permissions.
- Do not use sync storage for sensitive data.
- Inform users how to disable telemetry when appropriate.
- Verify actual endpoints using DevTools and server logs.

Do not use broad host permissions to build browsing history if the feature does not truly need it. Access to browsing history or tab URLs carries high privacy impact and must be clearly justified.

## 14. Downloads, Files, and Extension-Generated Data

Extensions can use the Downloads API or create Blob URLs to export data. Filenames and content must still be controlled:

- Do not use a page-provided filename as a path.
- Sanitize displayed filenames and check file extensions.
- Do not place untrusted HTML or active content into extension pages.
- Do not write files to arbitrary locations based on messages from websites.
- Verify content before sending it to a server or native host.
- Do not put private data into download URLs or query strings.

If the extension supports exports, generate filenames from allowlisted routes/categories or metadata. Storage keys and physical paths must be generated by an authoritative component.

## 15. Local Lab: Building a Least-Privilege MV3 Extension

This lab builds a simple extension that only injects a content script into a specific local page. The content script sends the page path to the service worker. The service worker verifies the extension sender, top frame, and origin before responding.

The lab does not call external servers, read cookies, or collect account data.

### 15.1. Create the Directory Structure

```text
extension-security-lab/
  manifest.json
  content.js
  service-worker.js
```

### 15.2. Create manifest.json

```json
{
  "manifest_version": 3,
  "name": "Extension Security Lab",
  "version": "1.0.0",
  "description": "A minimal local extension security exercise",
  "permissions": [],
  "host_permissions": [
    "http://127.0.0.1:8080/*"
  ],
  "background": {
    "service_worker": "service-worker.js"
  },
  "content_scripts": [
    {
      "matches": [
        "http://127.0.0.1:8080/*"
      ],
      "js": [
        "content.js"
      ],
      "run_at": "document_idle"
    }
  ],
  "action": {
    "default_title": "Extension Security Lab"
  },
  "content_security_policy": {
    "extension_pages": "script-src 'self'; object-src 'self';"
  }
}
```

Host permission is restricted to the loopback test site. Do not change it to all websites when testing.

### 15.3. Create content.js

```js
const pagePath = location.pathname;

chrome.runtime.sendMessage({
  type: "PAGE_INFO",
  payload: {
    path: pagePath
  }
}).then((reply) => {
  console.info("Extension worker response:", reply);
}).catch((error) => {
  console.error("Extension message failed:", error);
});
```

The content script sends only the one field needed for the lab. It does not send the full URL, query, fragment, DOM, or cookies.

### 15.4. Create service-worker.js

```js
chrome.runtime.onMessage.addListener(
  (message, sender, sendResponse) => {
    if (sender.id !== chrome.runtime.id) return;
    if (!sender.tab || sender.frameId !== 0) return;

    let sourceUrl;

    try {
      sourceUrl = new URL(sender.url || sender.tab.url);
    } catch {
      return;
    }

    if (sourceUrl.origin !== "http://127.0.0.1:8080") return;

    if (
      message === null ||
      typeof message !== "object" ||
      message.type !== "PAGE_INFO"
    ) {
      return;
    }

    const pagePath = message.payload?.path;

    if (
      typeof pagePath !== "string" ||
      pagePath.length > 256 ||
      !pagePath.startsWith("/") ||
      pagePath !== sourceUrl.pathname
    ) {
      return;
    }

    sendResponse({
      ok: true,
      path: pagePath
    });
  }
);
```

The service worker verifies the sender and data before responding. In a real extension, if the message triggers a business API, the backend must still authenticate the user and check access permissions.

### 15.5. Run the Local Page

Create a static HTML page in a separate test directory or use an existing static server to serve:

```text
http://127.0.0.1:8080/demo
```

The page only needs to display harmless content. Do not use real websites or URLs containing tokens for the lab.

### 15.6. Load the Extension

With a Chromium-based browser:

1. Open the browser's extensions management page.
2. Enable Developer mode.
3. Select Load unpacked.
4. Choose the `extension-security-lab` directory.
5. Open the local page `http://127.0.0.1:8080/demo`.
6. Open the tab's DevTools Console and observe the log from the content script.
7. Open the extension service worker inspection view to see background logs.
8. Reload the extension after modifying the manifest or code.

Menu names and locations may vary by browser/version. Do not load extensions from external websites.

### 15.7. Boundary Testing

Perform these checks:

- Open `http://127.0.0.1:8080/demo`: the content script is injected and the message receives a response.
- Open `http://localhost:8080/demo`: the extension does not inject because the host differs from the match pattern.
- Open any HTTPS website: the extension does not inject.
- Change `message.type` to another value in a test build: the service worker ignores it.
- Change the path in the payload so it does not match `sender.url`: the service worker ignores it.
- Open the local page inside an iframe: messages from non-top frames are ignored due to the `frameId` check.
- Inspect the manifest and verify there are no `tabs`, `history`, or `all_urls` permissions.
- Disable the extension and verify the local page still works normally.

### 15.8. Extended Lab: Optional Permission

If you want the extension to support an additional portal, move the host permission to `optional_host_permissions` and create a button in the extension popup to request permission with `chrome.permissions.request()`. Call the request only when the user clicks the button, explain the domain scope, and test the case where the user declines.

Do not request broader permissions just to avoid designing the permission flow.

## 16. Testing and Monitoring Extensions

### 16.1. Static Review

Check:

- Manifest permissions and host permissions.
- Content script match patterns.
- Extension pages CSP.
- `web_accessible_resources`.
- `externally_connectable`.
- Remote scripts, eval, and dynamic code.
- Dependencies and lockfiles.
- Native messaging manifests.
- APIs used to read tabs, history, clipboard, downloads, or webRequest.

### 16.2. Runtime Review

Use browser extension inspection and DevTools to observe:

- Console errors in extension pages, content scripts, and service worker.
- Network requests from the extension.
- Messages and sender metadata.
- Storage data.
- Permission grants/revocations.
- Tabs/frames where content scripts are injected.
- Update behavior and background worker restarts.

Do not export logs containing real URLs, cookies, page content, or tokens into public bug reports.

### 16.3. Negative Testing

A secure extension must reject invalid input. Test:

- Senders from different origins.
- Senders from disallowed iframes.
- Messages missing fields or with wrong types.
- Strings exceeding limits.
- URLs with unexpected schemes.
- Record IDs with invalid formats.
- Revoked permissions.
- API server returning 401/403/429.
- Storage containing legacy or schema-invalid data.
- Native host not responding or sending oversized messages.

### 16.4. Permission Regression

Compare the manifest across every release. If new permissions are added, require the reviewer to answer:

- Which feature needs this permission?
- Can `activeTab` or an optional permission be used?
- What new data becomes accessible?
- How is this explained to users?
- Can the permission be removed after the feature is retired?

## 17. Extension Security Review Checklist

Before releasing:

1. **Manifest:** Is the Manifest Version correct and are only necessary permissions declared?
2. **Host access:** Are specific origins used instead of `all_urls` wherever possible?
3. **User gesture:** Are `activeTab` or optional permissions used for action-triggered permissions?
4. **Content script:** Are isolated world boundaries and the fact that the DOM is untrusted input understood?
5. **Main world:** Is main world injection avoided unless necessary?
6. **Messaging:** Are sender ID, origin, tab, frame, and message schema verified?
7. **Confused deputy:** Are pages prevented from using extension permissions to access resources beyond the page's privileges?
8. **DOM:** Are `textContent`/auto-escaping used instead of `innerHTML` for untrusted data?
9. **URLs:** Are scheme and hostname allowlisted before opening or fetching?
10. **Storage:** Are long-lived secrets avoided and storage access restricted?
11. **CSP:** Is the extension CSP kept strict and remote executable code avoided?
12. **Web resources:** Are only required resources exposed with minimal match patterns?
13. **External messaging:** Is it disabled if unneeded, or are senders allowlisted?
14. **Native messaging:** Is input validated and the host run with least privilege?
15. **Supply chain:** Are lockfiles, dependency reviews, and controlled build artifacts in place?
16. **Publisher:** Are MFA and role-based publishing permissions enabled?
17. **Privacy:** Is unnecessary collection of URLs, page content, and cookies avoided?
18. **Telemetry:** Are fields, retention, and endpoints restricted?
19. **Updates:** Are permission/data-flow changes reviewed and a rollback plan in place?
20. **Testing:** Are negative tests present for origin, frame, message, and permission revocation?

## 18. Common Misconceptions

| Misconception | Reality |
|---|---|
| Extensions installed from a store are guaranteed safe. | Store review and package signing support distribution; code and publishers still need review. |
| Content script isolated world makes the DOM trustworthy. | JavaScript globals are separated, but the DOM is shared and can be modified by the page. |
| Host permission means the user is authorized to read every record. | The server must still authenticate and authorize by account/record. |
| `activeTab` grants permanent access. | It is tied to user action and the current tab according to browser policy. |
| Checking `message.type` alone is enough. | You must verify sender, origin/frame, schema, size, and action authorization. |
| Extension IDs are secret. | IDs are not secrets and not user authentication mechanisms. |
| `storage.local` is a secret vault. | Storage can be read by extension code or profile compromise; do not store long-lived secrets indiscriminately. |
| CSP prevents all data exfiltration. | CSP restricts sources; legitimate code can still send data to allowed endpoints. |
| Remote JSON and remote code are the same. | Schema-validated data can be processed; data must never be turned into executable code. |
| SRI or package signing replaces code review. | They support integrity; logic and data flows still require review. |
| Iframes and content scripts have the same privileges. | An iframe is a separate document; a content script runs in an isolated world while operating on the page DOM. |
| Native Messaging is just harmless IPC. | A native host can access OS resources with the process's privileges. |
| Without `tabs` permission, an extension cannot know any URLs. | Host permissions and other APIs can also provide page info within granted scopes. |
| UUID or tab ID is authorization. | IDs only identify; the server must check ownership and access rights. |
| Removing tokens from storage on logout is enough. | Tokens must be revoked server-side and related sessions/caches handled by design. |

## 19. Review Questions

1. What assets does extension security protect?
2. What role does the manifest play in the extension permission model?
3. How do `permissions` and `host_permissions` differ?
4. When is `activeTab` more suitable than broad host permissions?
5. How does a content script isolated world differ from the page main world?
6. Why is the DOM still untrusted data even though content scripts have an isolated world?
7. What information from `sender` must a service worker verify?
8. Why should a message schema limit size and fields?
9. How does confused deputy occur when a page controls an extension?
10. How must `postMessage` verify `event.origin` and `event.source`?
11. Why is extension storage not a secret vault?
12. What specific risk does `storage.sync` carry?
13. What does extension pages CSP restrict?
14. Why does Manifest V3 restrict extensions from arbitrarily loading remote executable code?
15. How should `web_accessible_resources` be restricted?
16. How do host permissions differ from CORS and authorization?
17. What additional trust boundary does Native Messaging introduce?
18. How can a supply-chain attack affect an extension?
19. Why does store review not replace code review?
20. What negative tests are needed before release?

**Guidance Answers:** (1) Page data, credentials, storage, browser privileges, and native systems. (2) Declares components, permissions, and resources. (3) One group is API permissions, the other is host access. (4) When only operating on a tab after a user gesture. (5) The isolated world has its own JS globals; the main world shares the JS environment with the page. (6) The DOM is controlled by the page and can be modified. (7) Extension ID, tab, frame, URL/origin, and message type. (8) Prevents oversized inputs, wrong types, and command abuse. (9) The page abuses higher extension privileges to access resources beyond the page's permissions. (10) Verify the exact window and origin allowlist; the payload still requires validation. (11) Extension code or profile compromise can read storage. (12) Data can sync across accounts and multiple devices. (13) Script/object sources in extension pages. (14) To keep executable logic inside a package that can be reviewed and controlled. (15) Expose only necessary resources to specific origins. (16) Host permission is a browser grant; CORS is a response-reading policy; authorization is server-side business permission. (17) The extension communicates with an OS process. (18) A compromised dependency or publisher can inject malicious code into the package. (19) Stores do not fully understand each extension's threat model and data flows. (20) Invalid origin/frame, invalid schema, oversized messages, permission revocation, and backend denial.

## 20. References

- [Chrome for Developers — Extension security](https://developer.chrome.com/docs/extensions/develop/security-privacy/stay-secure): Security principles for Chrome extensions.
- [Chrome for Developers — Declare permissions](https://developer.chrome.com/docs/extensions/develop/concepts/declare-permissions): Permissions, host permissions, and optional permissions.
- [Chrome for Developers — Content scripts](https://developer.chrome.com/docs/extensions/develop/concepts/content-scripts): Isolated world, injection, and content script behavior.
- [Chrome for Developers — Message passing](https://developer.chrome.com/docs/extensions/develop/concepts/messaging): Runtime messaging and external messaging.
- [Chrome for Developers — Manifest V3](https://developer.chrome.com/docs/extensions/develop/migrate/what-is-mv3): Manifest V3 architecture and limitations.
- [Chrome for Developers — Extension service worker](https://developer.chrome.com/docs/extensions/develop/concepts/service-workers): Background service worker lifecycle.
- [Chrome for Developers — Storage API](https://developer.chrome.com/docs/extensions/reference/api/storage): Storage areas and access control.
- [Chrome for Developers — Content Security Policy](https://developer.chrome.com/docs/extensions/reference/manifest/content-security-policy): CSP for extension pages.
- [Chrome for Developers — Web accessible resources](https://developer.chrome.com/docs/extensions/reference/manifest/web-accessible-resources): Exposing resources to websites.
- [Chrome for Developers — Native Messaging](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging): Communicating with a native host.
- [MDN — Browser extensions](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions): WebExtensions architecture and browser differences.
- [MDN — WebExtensions security best practices](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/Security_best_practices): Protecting extensions and user data.
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): Avoiding DOM XSS when rendering data.
- [OWASP — Third Party JavaScript Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Third_Party_Javascript_Management_Cheat_Sheet.html): Managing dependencies and third-party code.

**Connection to the Web Security Model:** Extensions have higher privileges than ordinary pages while still interacting with origins, DOM, cookies, storage, and servers. The isolated world separates JavaScript globals rather than making the DOM trustworthy; host permissions do not replace authorization; CSP does not replace validation. Secure extension design requires minimal permissions, message sender/schema validation, controlled storage, bundled executable code, and a reviewed supply chain. All data obtained from websites must be treated as untrusted input.
