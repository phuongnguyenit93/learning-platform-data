# Host Permissions

## 1. What Is a Host Permission?

A **host permission** is a privilege granted by the browser to an extension to interact with URLs belonging to a declared host or group of hosts. Depending on the API and extension type, this permission can allow the extension to read or modify page content, perform cross-origin requests from extension contexts, access host cookies when paired with the corresponding permission, or observe URL-related events.

In browser extensions, website access permissions are a critical security boundary. An extension can be helpful when reading the current page's content to translate, assist with form filling, or check accessibility. However, if an extension is granted overly broad permissions, bugs in the extension or a compromised extension can expose data from many websites the user visits.

With Chrome Manifest V3, the manifest separates API permissions in the `permissions` field, host access declared in `host_permissions`, and host access that can be requested later in `optional_host_permissions`. Declaring permissions in the manifest does not automatically mean every website is currently permitted by the user: users can restrict site access, and the extension must handle denied or revoked states.

Host permission is not an authentication mechanism for websites, does not prove a user has privileges on a web account, and does not make the extension unconditionally trusted. It only allows the extension to perform certain browser operations within the granted host scope; the server must still authenticate and authorize every request as usual.

This lesson focuses on declaring and narrowing host permissions, match patterns, static and optional permissions, runtime permission requests, content scripts, cross-origin fetch, permission warnings, and testing under the principle of least privilege.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish API permissions, host permissions, and content script match patterns.
2. Declare `host_permissions` and `optional_host_permissions` in Manifest V3.
3. Read and restrict match patterns by scheme, host, and path.
4. Understand why paths in host permission patterns do not restrict permissions to a single endpoint.
5. Request permissions upon user action using `chrome.permissions.request()`.
6. Check and revoke permissions using the Permissions API.
7. Distinguish `activeTab` from long-term host permissions.
8. Understand the limits of the content script isolated world and cross-origin fetch.
9. Design secure message passing between content scripts and the service worker.
10. Test site access, file access, incognito, and permission removal.

## 2. Permission Types in Extensions

### 2.1. API Permissions

API permissions allow an extension to call a group of browser APIs. For example:

- `storage`: use extension storage.
- `scripting`: inject or execute scripts via the scripting API.
- `tabs`: access certain sensitive tab properties such as URL/title when appropriately permitted.
- `cookies`: use the Cookies API; manipulating a host's cookies also requires the corresponding host permission.
- `webRequest`: observe certain network requests under the current API and permission model.

API permissions and host permissions answer two different questions: which APIs can the extension call, and which hosts are those APIs allowed to act upon?

### 2.2. Host Permissions

Host permissions specify the hosts or URL patterns the extension is allowed to access via APIs that require host access. Example:

```json
{
  "manifest_version": 3,
  "name": "Portal helper",
  "version": "1.0.0",
  "permissions": ["storage", "scripting"],
  "host_permissions": [
    "https://portal.example.com/*"
  ],
  "background": {
    "service_worker": "service-worker.js"
  },
  "action": {}
}
```

This example declares permission for the HTTPS host `portal.example.com`. The extension must not extrapolate that permission to `admin.example.com`, `api.example.com`, or HTTP merely because they share the same registrable domain.

### 2.3. Optional Host Permissions

If the extension only needs to access a website after the user enables the corresponding feature, use `optional_host_permissions`:

```json
{
  "manifest_version": 3,
  "name": "Optional site helper",
  "version": "1.0.0",
  "permissions": ["storage"],
  "optional_host_permissions": [
    "https://docs.example.net/*"
  ],
  "action": {}
}
```

The extension can request permission at runtime after an explicit user action. The user may decline; the extension must continue operating in a mode without that permission.

### 2.4. Content Script Match Patterns

`content_scripts.matches` determines which URLs the browser considers for automatic content script injection:

```json
{
  "content_scripts": [
    {
      "matches": [
        "https://portal.example.com/*"
      ],
      "js": ["content.js"],
      "run_at": "document_idle"
    }
  ]
}
```

Match patterns in `content_scripts` specify where the browser injects static content scripts and form part of the site access declaration for that injection. `host_permissions` declares host access needed by extension contexts and APIs, such as the service worker performing cross-origin fetches. The two fields serve different roles: declaring only `host_permissions` does not automatically inject content scripts; declaring only `content_scripts.matches` also does not substitute for host permissions needed for requests from the extension service worker. The manifest above includes both because the example both injects into the portal and needs host access for the extension context.

## 3. Match Patterns: Scheme, Host, and Path

Extension match patterns generally take the form:

```text
<scheme>://<host>/<path>
```

Parts defining the scope:

- Scheme: e.g., `http`, `https`, or `*` within supported schemes.
- Host: exact domain name, wildcard `*`, or subdomain wildcard such as `*.example.com`.
- Path: URL path described in the pattern; the meaning of path differs between host permissions and content script matching.

### 3.1. Pattern Examples

| Pattern | General Scope |
| --- | --- |
| `https://portal.example.com/*` | Specific HTTPS host |
| `https://*.example.com/*` | HTTPS on `example.com` and matching subdomains |
| `*://portal.example.com/*` | HTTP and HTTPS for that host |
| `http://portal.example.com/*` | HTTP only, unencrypted |
| `<all_urls>` | Very broad URL scope per browser match-pattern support |

The pattern `https://*.example.com/*` typically includes both `example.com` and subdomains like `app.example.com` and `docs.example.com`. This is broader than a specific host. If only `portal.example.com` is needed, declare that exact host.

### 3.2. Host Permission Paths Are Not Endpoint Restrictions

This is a common source of security bugs: with host permissions, the path part of a match pattern does not narrow permission down to a specific HTTP route. Example:

```json
{
  "host_permissions": [
    "https://portal.example.com/reports/*"
  ]
}
```

Do not assume the extension only has access to `/reports/`. Host permissions apply at the host level; a path is syntactically required in the pattern, but it does not create an authorization boundary per endpoint. If you need to restrict operations by URL/path, you must check the URL in code and design corresponding permission scopes.

Conversely, paths in `content_scripts.matches` are meaningful for URL matching to decide where to inject content scripts. Even so, do not treat path matching as access control for server data.

### 3.3. Scheme Wildcard

`*` in the scheme usually represents supported web schemes such as HTTP and HTTPS; do not assume it means any arbitrary scheme. If the extension handles login data or sensitive pages, prefer specific HTTPS patterns. Allowing HTTP can make the extension operate over unencrypted connections and increase the risk of content tampering.

### 3.4. Wildcard Host and Subdomains

Permission for `https://*.example.com/*` can cover many subdomains with differing trust levels. An old subdomain, a user-controlled tenant, or a staging app can become a weak point to attack the extension. Do not request access to the entire parent domain if the feature only needs one stable host.

### 3.5. Ports and URL Scope

Match patterns do not treat ports as a separate component in the host field like an origin tuple. Do not design permissions assuming `https://example.com:8443/*` will restrict host access strictly to that port. If local development or multiple environments must be supported, configure patterns explicitly and test on the target browser.

### 3.6. File URLs and Browser-Internal Pages

Access to `file://` must be handled separately. Even if the extension declares file match patterns, users typically must enable an option allowing the extension access to file URLs on the extension management page. Browsers also block certain internal pages like `chrome://`, extension web stores, and other special pages; host permissions do not bypass these restrictions.

## 4. Host Permissions and User-Visible Privileges

### 4.1. Permission Warnings

When installing or updating an extension, the browser may display permission warnings based on API permissions and host access. Broad host scopes can cause users to see warnings such as reading/changing data on many websites.

Warnings inform users so they can evaluate the privileges an extension requests. Never attempt to hide permissions or add broad permissions just in case they are needed in the future.

### 4.2. Requested, Granted, and Withheld

Distinguish three states:

- Requested: the extension declares the permission in the manifest.
- Granted: the browser/user has granted the permission under the permission model.
- Withheld: the host permission is declared but currently not enabled for certain sites or restricted by site access controls.

In Chrome, users can choose to grant extension access when clicking the icon, on specific websites, or on all websites. The UI can change across versions. Extensions must not assume that declaring `host_permissions` in the manifest guarantees ongoing permission to read the current page.

### 4.3. Permissions Can Be Revoked

Users can change site access in extension settings. Extensions can also remove their own optional permissions. Therefore, operations requiring host access must check availability and handle errors/permission denials. Never hold an indefinite JavaScript flag like `hasPermission=true` assuming permissions never change.

## 5. Static Host Permissions and Runtime Requests

### 5.1. Static Permissions

Use `host_permissions` when the extension needs host access upfront to provide core functionality. Keep the list short and explain it clearly in the onboarding UI.

### 5.2. Requesting Optional Permissions on User Action

Example where a user enables support for a documentation site:

```js
async function enableDocsIntegration() {
  const originPattern = "https://docs.example.net/*";

  const granted = await chrome.permissions.request({
    origins: [originPattern]
  });

  if (!granted) {
    return { enabled: false, reason: "permission-denied" };
  }

  return { enabled: true };
}
```

`chrome.permissions.request()` must be called within an appropriate user gesture, such as a button click handler. The requested pattern must be listed in the declared `optional_host_permissions`. Do not try to enable permissions on all hosts when the extension starts.

### 5.3. Checking Permissions Before Operations

```js
async function canAccessDocsHost() {
  return chrome.permissions.contains({
    origins: ["https://docs.example.net/*"]
  });
}

async function openDocsFeature() {
  if (!(await canAccessDocsHost())) {
    return { ok: false, reason: "permission-required" };
  }

  return { ok: true };
}
```

This is a check at the time of operation. Specific APIs may have their own host access conditions; handle errors when calling the API, because permissions can change between the check and usage.

### 5.4. Removing Optional Permissions

```js
async function disableDocsIntegration() {
  const removed = await chrome.permissions.remove({
    origins: ["https://docs.example.net/*"]
  });

  return { removed };
}
```

When the user disables a feature, remove the optional host permission if no longer needed. At the same time, clean up extension data stored for that integration per the retention policy. Removing a host permission does not automatically delete data already read or saved in `chrome.storage`.

### 5.5. Listing Current Permissions

```js
async function getCurrentPermissions() {
  return chrome.permissions.getAll();
}
```

Do not log the entire permission list or unnecessary user data. Use the result to update UI, diagnose permission errors, and verify configuration; still handle failed API calls.

## 6. activeTab: Temporary Permission Based on User Action

`activeTab` lets an extension receive temporary access to the current tab after an explicit user action, such as clicking the action button or invoking an extension context menu item. This permission usually persists until the tab navigates to a different origin or closes; details depend on the API/browser.

Manifest example:

```json
{
  "manifest_version": 3,
  "name": "One-tab reader",
  "version": "1.0.0",
  "permissions": ["activeTab", "scripting"],
  "action": {}
}
```

Example injecting a script after the user clicks the extension:

```js
chrome.action.onClicked.addListener(async tab => {
  if (!tab.id) return;

  await chrome.scripting.executeScript({
    target: { tabId: tab.id },
    files: ["read-current-page.js"]
  });
});
```

`activeTab` suits features that operate only on pages the user actively selects. It is not permission to read all tabs in the background, does not grant long-term permission across all visits to a host, and does not replace `host_permissions` when the extension needs recurring host access or APIs requiring permanent host permissions.

## 7. Host Permissions and Content Scripts

### 7.1. Content Scripts Run in an Isolated World

Content scripts have a JavaScript environment isolated from the page script's global variables. However, content scripts still interact with the page's DOM. They can read text, attributes, and form fields, and modify nodes within browser-permitted boundaries.

The isolated world does not make the DOM trustworthy data. Pages can modify the DOM at any time, create fake elements, alter attributes, or send misleading messages. Never use DOM content as proof of identity or access rights.

### 7.2. Static Content Scripts

```json
{
  "content_scripts": [
    {
      "matches": ["https://portal.example.com/*"],
      "js": ["content.js"],
      "run_at": "document_idle"
    }
  ]
}
```

The browser considers injecting the script only on URLs matching `matches` and under the active site access/permission model. `exclude_matches`, `include_globs`, or `exclude_globs` can refine the injection scope; these filters do not replace server-side authorization.

### 7.3. Dynamic Injection

If scripts need to be injected after an action or when toggling a feature, use `chrome.scripting`:

```js
async function injectReader(tabId) {
  await chrome.scripting.executeScript({
    target: { tabId },
    files: ["reader.js"]
  });
}
```

Dynamic injection requires the `scripting` permission and valid host access or a corresponding `activeTab` grant. Always handle errors when the tab does not exist, the page cannot be injected, or the user has not granted site access.

### 7.4. Host Permissions Do Not Make Content Scripts More Trustworthy

Content scripts can read sensitive data on the pages they are injected into. Therefore, inject only reviewed code, restrict hosts, and minimize collected data. Never fetch executable code from external servers and `eval` it inside a content script. Do not send the entire DOM to a backend if the feature only needs one specific field.

## 8. Cross-Origin Fetch from Extensions

### 8.1. Extension Service Workers and Extension Pages

In Chrome extensions, the extension service worker or extension pages can perform certain cross-origin requests to hosts granted permission. The manifest needs the corresponding host permission; requests must still abide by HTTPS, server auth, and other network restrictions.

```js
async function fetchPortalSummary() {
  const response = await fetch(
    "https://portal.example.com/api/summary",
    { credentials: "include" }
  );

  if (!response.ok) {
    throw new Error("Could not fetch portal data.");
  }

  return response.json();
}
```

This example assumes the extension has host permission for the portal and the user has a valid session/cookie. Do not log cookies, access tokens, or sensitive responses.

### 8.2. Content Script Fetches Follow Page Context

`fetch()` from a content script executes in the page's web context with respect to origin/CORS. Do not assume the extension's host permissions automatically bypass CORS for fetches executed directly from a content script.

If an extension-origin request is needed, the content script can send a message to the service worker. The service worker must verify the sender and perform only permitted actions:

```js
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message?.type !== "load-portal-summary") return;

  const senderUrl = sender.url ? new URL(sender.url) : null;
  if (
    !senderUrl ||
    senderUrl.origin !== "https://portal.example.com"
  ) {
    sendResponse({ ok: false, error: "untrusted-sender" });
    return;
  }

  fetch("https://portal.example.com/api/summary", {
    credentials: "include"
  })
    .then(response => {
      if (!response.ok) throw new Error("request-failed");
      return response.json();
    })
    .then(data => sendResponse({ ok: true, data }))
    .catch(() => sendResponse({ ok: false, error: "request-failed" }));

  return true;
});
```

This illustrative example must be adapted to actual message flows. `credentials: "include"` is needed only when the API relies on portal cookies; the browser still applies cookie policies such as SameSite and third-party cookie restrictions. Do not treat every message from a content script as trustworthy just because `sender.id` is the extension ID; the web page can affect the DOM read by the content script, and message payloads can contain forged data.

## 9. Designing Secure Message Passing

### 9.1. Verifying the Sender

When the service worker receives a message, verify at minimum:

- Whether `sender.id` matches the extension ID if the API/message channel could receive external sources.
- Whether `sender.url` belongs to an allowed origin.
- Whether `sender.tab` and `frameId` fit the feature.
- Whether the message type is in the allowlist.
- Whether the payload matches the schema, size, and data types.
- Whether operations requiring a user gesture have matching state/transactions.

Do not rely solely on `message.url` or `message.origin` self-reported by the content script in the payload; those fields are sender-controlled. Use the browser-provided `sender` metadata.

### 9.2. Do Not Turn the Service Worker into a Confused Deputy

If the service worker holds broad host permissions and accepts messages like `{url: "https://any-host/..."}`, it can become a proxy helping content scripts or web pages send requests to arbitrary hosts. Avoid generic message APIs accepting free-form URLs.

Design messages around specific capabilities, such as `getCurrentPortalSummary`, where the service worker constructs the fixed URL and verifies the sender. If an ID or path must be passed, validate against a grammar/allowlist and never allow control over scheme/host.

### 9.3. Controlling Returned Data

Return only fields needed by the UI. Do not send access tokens, cookies, internal headers, or entire response objects if the content script only needs one value. Do not write private responses to the console or extension storage unless required by the feature with explicit retention/cleanup.

## 10. Cookies API and Host Permissions

The Cookies API requires the `cookies` permission together with the host permission corresponding to the cookie URL. Host permission does not automatically grant cookie access without the API permission; conversely, the `cookies` permission does not automatically allow reading cookies for every host.

```json
{
  "permissions": ["cookies"],
  "host_permissions": [
    "https://portal.example.com/*"
  ]
}
```

```js
async function readPortalCookies() {
  return chrome.cookies.getAll({
    url: "https://portal.example.com/"
  });
}
```

Cookies may contain session identifiers or credentials. Read cookies only if the feature truly needs them; avoid reading `HttpOnly` cookies merely because the API technically allows it. Do not send cookies to an extension server or save them in storage. If the goal is merely determining login state, prefer official APIs or status endpoints provided by the website.

## 11. Broad Permissions and Restricted Areas

### 11.1. all_urls

`<all_urls>` is a very broad permission. It can give the extension the ability to interact with many websites unrelated to its core feature. Use it only when functionality genuinely needs to work on every site, such as a global accessibility tool actively enabled by the user; explain the reason clearly and provide a toggle to disable it.

### 11.2. Subdomain Wildcards

`https://*.example.com/*` can include subdomains operated by other teams, staging environments, or customer-controlled tenants. Assess who can publish content on those subdomains and whether the extension could read sensitive data there.

### 11.3. Browser-Internal Pages

Host permissions do not grant access to every URL. Internal browser pages, settings pages, the Chrome Web Store, and other extension pages are typically restricted. Never instruct users to disable browser security to bypass these restrictions.

### 11.4. File URLs

If an extension needs to access local files, it needs a matching pattern and explicit user permission via the "Allow access to file URLs" setting or equivalent. This is a sensitive permission because local files can contain personal documents. Request it only when the use case cannot be served by a file picker or a less-privileged flow.

### 11.5. Incognito

Users may need to enable the extension for incognito separately. Do not assume host permissions in a regular profile automatically apply in incognito. If the extension supports incognito, choose an appropriate data handling mode, avoid unexpectedly saving private data into shared storage, and explain clearly to users.

## 12. Least Privilege and Permission UX

Good design requests permissions only when a feature needs them.

### 12.1. Prefer Specific Hosts

If a feature only operates on `portal.example.com`, request that exact host. Avoid declaring `*://*/*` or `<all_urls>` and filtering URLs in JavaScript; the permission prompt still reflects the broad scope requested by the extension.

### 12.2. Request Permissions per Feature

If an extension has multiple independent integrations, use optional host permissions for each integration. The UI should describe:

- Which website the extension will access.
- Which data will be read or modified.
- Why the feature needs the permission.
- When the permission is used.
- How to disable the feature and revoke the permission.

Do not request permissions at startup just to avoid asking later. Request them right before the user-initiated action requires them.

### 12.3. Handle Denials Gracefully

If the user declines, keep the parts of the extension that do not need that permission working. Show brief guidance and a retry button when the user actively wants to enable the feature. Do not nag with repeated prompts, pressure users, or disable the entire extension if an optional integration is declined.

### 12.4. Revoke Permissions and Delete Data

When the user disables an integration, revoke the host permission and clean up unneeded extension data. Removing a host permission does not automatically delete data saved in `chrome.storage`, the extension's IndexedDB, or the backend. Separate retention and cleanup policies are required.

## 13. Complete Manifest Example Following Least Privilege

```json
{
  "manifest_version": 3,
  "name": "Portal assistant",
  "version": "1.0.0",
  "permissions": [
    "storage",
    "scripting"
  ],
  "host_permissions": [
    "https://portal.example.com/*"
  ],
  "optional_host_permissions": [
    "https://docs.example.net/*"
  ],
  "background": {
    "service_worker": "service-worker.js"
  },
  "action": {
    "default_title": "Portal assistant"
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
  ]
}
```

This manifest restricts standing permissions to one host and declares one optional host for a documentation integration. If the feature only runs after the user clicks the action on the current tab, `activeTab` can be considered instead of standing host permissions, depending on the APIs and lifecycle needed.

## 14. Practice: Requesting Host Permission on User Action

The lab uses a Manifest V3 test extension. Do not use production accounts or grant `<all_urls>` just to complete the exercise.

### 14.1. Declare Optional Permission

In the manifest, declare:

```json
{
  "manifest_version": 3,
  "name": "Optional docs access lab",
  "version": "1.0.0",
  "permissions": ["storage"],
  "optional_host_permissions": [
    "https://docs.example.net/*"
  ],
  "action": {}
}
```

### 14.2. Create an Enable Integration Button

```html
<button id="enable-docs">Enable Docs integration</button>
<output id="status"></output>
<script src="popup.js"></script>
```

```js
const enableButton = document.querySelector("#enable-docs");
const status = document.querySelector("#status");

enableButton.addEventListener("click", async () => {
  try {
    const granted = await chrome.permissions.request({
      origins: ["https://docs.example.net/*"]
    });

    status.textContent = granted
      ? "Permission granted for Docs."
      : "You have not granted permission for Docs.";
  } catch {
    status.textContent = "Unable to request permission right now.";
  }
});
```

The request is called directly inside the click handler. The UI must not assume permission is granted until the API returns `true`.

### 14.3. Check and Remove

```js
async function checkDocsPermission() {
  return chrome.permissions.contains({
    origins: ["https://docs.example.net/*"]
  });
}

async function removeDocsPermission() {
  return chrome.permissions.remove({
    origins: ["https://docs.example.net/*"]
  });
}
```

Re-check permission right before executing an operation. After removal, verify the Docs feature transitions to disabled and integration-specific cached data is cleaned up per policy.

### 14.4. Observe the Permission UI

- Load the unpacked extension in a test browser profile.
- Open extension details and check site access.
- Choose access modes such as on click or on specific sites if offered by the browser.
- Try enabling the Docs integration and observe the permission prompt.
- Decline the permission; verify other features still work.
- Grant the permission and then revoke it from extension details; verify the extension detects the new state.

## 15. Host Permission Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| HOST-01 | Host permission for a single HTTPS host | Only the declared host is granted access |
| HOST-02 | Request to sibling subdomain | Not extrapolated from a specific host |
| HOST-03 | Pattern `https://*.example.com/*` | Subdomain scope is properly understood and tested |
| HOST-04 | Pattern with path `/reports/*` in `host_permissions` | Path is not treated as an endpoint restriction |
| HOST-05 | Content script matching specific path | Injects only on URLs matching content script pattern |
| HOST-06 | Scheme `*` | Only schemes supported by match patterns |
| HOST-07 | HTTP instead of HTTPS | Denied if only HTTPS is declared |
| HOST-08 | `<all_urls>` | Permission review flags broad scope |
| HOST-09 | Optional host permission not yet granted | Feature reports `permission-required` |
| HOST-10 | User grants optional permission | Feature operates within granted scope |
| HOST-11 | User declines request | Extension continues working without that permission |
| HOST-12 | User revokes permission in settings | Extension detects and handles lost access |
| HOST-13 | `permissions.contains()` before action | Result checked, yet API calls still handle errors |
| HOST-14 | `permissions.remove()` | Optional permission is revoked |
| HOST-15 | Request permission outside user gesture | Browser denies or disallows prompt per API contract |
| HOST-16 | `activeTab` after clicking action | Only temporary access on the activated tab |
| HOST-17 | Tab navigates to another origin | Does not assume `activeTab` still permits the new host |
| HOST-18 | Content script reads DOM | DOM data is still treated as untrusted |
| HOST-19 | Content script cross-origin fetch | Subject to page-origin/CORS context |
| HOST-20 | Service worker fetches granted host | Request properly uses extension host permission |
| HOST-21 | Message containing arbitrary URL | Service worker rejects hosts/schemes outside allowlist |
| HOST-22 | Message from unexpected frame | Sender tab/frame/url is verified |
| HOST-23 | Cookies API missing host permission | Host cookie access is denied |
| HOST-24 | Cookies API has host permission without `cookies` | API permission is still missing |
| HOST-25 | File URL access not enabled | Extension cannot access file URLs |
| HOST-26 | User enables file URL access | Only needed functionality is tested |
| HOST-27 | Browser internal page | Host permissions do not bypass browser limits |
| HOST-28 | Extension not enabled in incognito | Extension does not assume access in incognito |
| HOST-29 | Wildcard host includes untrusted tenant | Review catches overly broad trust scope |
| HOST-30 | Disable integration and revoke permission | Extension data for integration cleaned up per retention policy |

## 16. Common Pitfalls

| Misconception | Correct Understanding |
| --- | --- |
| Declaring host permission means the user has granted it | Site access can be withheld or restricted |
| Content script `matches` and `host_permissions` are the same field | They serve different manifest roles |
| Path in host permission restricts endpoints | Host permission applies at the host level; path is not an authorization boundary |
| `*.example.com` covers only `www` | Wildcard can include multiple subdomains and the apex host |
| `<all_urls>` is convenient so it should always be used | It is a broad permission, increasing blast radius if compromised |
| `activeTab` is a long-term permission | It is a temporary grant tied to a user action/tab |
| Content script fetches always use the extension's host permissions | Fetches in content scripts follow the page-origin/CORS context |
| Isolated world makes the DOM trustworthy | The page still controls the DOM and can craft fake data |
| If the service worker has host permissions it can accept any URL | Message handlers must limit capabilities and validate senders |
| Having `cookies` permission reads cookies on every host | Corresponding host permissions are required |
| Having host permission reads cookies | The `cookies` API permission is also required |
| Revoking permissions deletes saved data | Storage/cache must be cleaned up separately |
| CORS allows extensions to read the filesystem | CORS does not grant filesystem privileges |
| Extensions get file URL access automatically | Users usually must enable file access separately |
| Permission warnings are merely UX | They reflect the privilege scope users must evaluate |

## 17. Implementation Checklist

- [ ] Declare exact API permissions and host permissions needed by features.
- [ ] Prefer specific hosts, HTTPS, and minimal scopes.
- [ ] Use `<all_urls>` only with clear product justification.
- [ ] Understand which hosts a subdomain wildcard includes.
- [ ] Do not treat host permission paths as endpoint restrictions.
- [ ] Distinguish `content_scripts.matches` from `host_permissions`.
- [ ] Use `optional_host_permissions` for integrations enabled later.
- [ ] Call `permissions.request()` from user actions.
- [ ] Check permissions right before API calls and handle permission denials.
- [ ] Provide a way to revoke permissions and disable integrations.
- [ ] Consider `activeTab` for actions strictly on user-selected tabs.
- [ ] Do not assume content script fetches have extension-origin CORS privileges.
- [ ] Relay requests via the service worker using fixed capabilities and sender validation.
- [ ] Do not trust DOM data or message payloads controlled by the page.
- [ ] Use the Cookies API only when clearly needed, with both `cookies` and host permissions.
- [ ] Treat file URL access and incognito as separate permissions.
- [ ] Do not attempt to bypass browser-internal page limits.
- [ ] Clean up stored data when an integration is disabled or permissions revoked.
- [ ] Test granted, withheld, denied, and removed states.
- [ ] Test permission prompts and site access on target browsers.

### Key Takeaway

**Host permissions define which websites an extension can interact with; those privileges must be narrow, explicit, and revocable.** `host_permissions` serves host access for extension APIs, `optional_host_permissions` allows requesting later, and `content_scripts.matches` defines where to inject content scripts. Paths in host permissions do not restrict endpoints. `activeTab` provides temporary access after a user action. Content scripts must still treat the DOM as untrusted, and their fetches are subject to page-origin/CORS context. Request permissions at the right time, check actual runtime state, validate senders in message passing, and clean up data when permissions are revoked.
