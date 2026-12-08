# Extension Permissions: Permission Model and the Principle of Least Privilege

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why browser extensions need permissions and which boundaries permissions protect.
2. Distinguish API permissions in `permissions` from website access permissions in `host_permissions`.
3. Distinguish required permissions, optional permissions, and temporarily granted permissions.
4. Design `activeTab` to access only the tab actively selected by the user.
5. Read and restrict host match patterns, avoiding granting access to all websites when unnecessary.
6. Assess the risks of sensitive permissions such as `tabs`, `cookies`, `history`, `downloads`, `debugger`, and `nativeMessaging`.
7. Control content scripts, extension service workers, and messaging between pages and extensions.
8. Handle users granting, denying, revoking, or modifying permissions at runtime.
9. Understand the differences between extension permissions, site permissions, CORS, and browser permissions.
10. Test extension permissions using DevTools, the extension management page, and a test matrix.

> **Context:** The Browser Security module analyzes the security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; it also practices defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, and security headers. Browser extensions can receive privileges to read tabs, access websites, observe requests, or communicate with native applications. Permissions are a critical privilege boundary; the right permissions must be granted for the right websites at the right time.

## 1. Why Do Extensions Need Permissions?

A browser extension is software running inside the browser that can be granted capabilities beyond those of an ordinary website. Depending on the platform and permissions, an extension can:

- Read or modify web page content.
- Inject content scripts into permitted websites.
- Read tab URLs, titles, or metadata.
- Observe or modify certain network requests.
- Manage downloads, bookmarks, or history.
- Read cookies for granted hosts.
- Store data in extension storage.
- Communicate with native programs via Native Messaging.
- Change proxy or browser configuration within allowed APIs.

If an extension is compromised, contains malicious code, or is granted overly broad permissions, the impact can spread across many websites the user visits. The permission model allows the browser to require capability declarations and gives users an opportunity to review them.

### Permissions Are Not a Single Allow Button

Extension permissions typically consist of multiple layers:

1. API permission: allows calling a group of browser APIs.
2. Host permission: allows the extension to access specific websites or origins.
3. Temporary grant: temporary permission created by a user action, such as `activeTab`.
4. Site permission: website permissions for camera, microphone, location, or notifications; this is a separate mechanism.
5. Enterprise policy: administrative policies that can allow, block, or configure extensions.

An API may require both an API permission and a host permission. Having host permission does not mean the extension automatically gets every API; having an API permission also does not mean the extension can read every website.

## 2. Manifest V3 and Where Permissions Are Declared

An extension declares metadata, permissions, and entry points in `manifest.json`. With Chrome Manifest V3, a basic structure can look like this:

    {
      "manifest_version": 3,
      "name": "Example Tab Helper",
      "version": "1.0.0",
      "description": "Operate on a tab after user request",
      "permissions": [
        "activeTab",
        "scripting",
        "storage"
      ],
      "background": {
        "service_worker": "service-worker.js"
      },
      "action": {
        "default_title": "Inspect current tab"
      }
    }

This example does not declare permanent `host_permissions`. The extension uses `activeTab` to request temporary access to the tab the user actively triggers, `scripting` to run scripts when permitted, and `storage` to store extension data.

### permissions

The `permissions` field declares permissions to use browser APIs, for example:

    "permissions": [
      "storage",
      "downloads",
      "notifications"
    ]

Specific permissions and how browsers display warnings can differ across Chrome, Firefox, Edge, and other platforms.

### host_permissions

The `host_permissions` field declares the websites the extension needs to access:

    "host_permissions": [
      "https://portal.example.test/*"
    ]

Host permissions may be needed to read data from a website, call certain APIs on a host, or run content scripts according to configuration. It does not automatically grant access to websites outside the declared scope or not granted by the user.

### content_scripts.matches

A content script can declare patterns for websites where it should run:

    "content_scripts": [
      {
        "matches": [
          "https://portal.example.test/*"
        ],
        "js": ["content.js"],
        "run_at": "document_idle"
      }
    ]

`matches` determines where the content script is injected. It is part of the host access design and must be reviewed alongside `host_permissions`, `optional_host_permissions`, and browser behavior.

### optional_permissions and optional_host_permissions

Permissions not needed for every user or every session should be considered for on-demand grants:

    {
      "manifest_version": 3,
      "name": "Optional Export Helper",
      "version": "1.0.0",
      "permissions": [
        "storage"
      ],
      "optional_permissions": [
        "downloads"
      ],
      "optional_host_permissions": [
        "https://reports.example.test/*"
      ]
    }

The extension can request additional permissions when the user enables the corresponding feature. The user may decline; the feature must have a clear fallback.

## 3. API Permissions and Host Permissions Differ

These are two commonly confused concepts.

| Permission Type | Example | What Does It Allow? |
| --- | --- | --- |
| API permission | storage | Call extension data storage APIs |
| API permission | downloads | Use download management APIs per browser grant |
| API permission | tabs | Access certain sensitive tab information |
| Host permission | https://portal.example.test/* | Access hosts within the granted pattern scope |
| Host permission | https://*.example.test/* | Access matching hosts under the declared domain |
| Temporary grant | activeTab | Temporarily grant host access for the tab the user just selected |

### Having API Permission but Missing Host Permission

An extension might have `scripting` without `host_permissions` or `activeTab` for the target tab. In that case, injecting a script into the tab may be denied.

### Having Host Permission but Missing API Permission

An extension might be allowed to access a host yet still lack the API permission needed to use specialized APIs such as `downloads` or `cookies`.

### Host Permission Is Not Website Ownership

Host permission is only a privilege granted by the browser to the extension within the browser environment. It does not give the extension the right to bypass server authentication, authorization, or policies. The server must still verify sessions, tokens, and access rights for every request.

## 4. Required and Optional Permissions

### Required Permissions

Required permissions are declared upfront when the extension is installed or updated. Users may see permission warnings or notices depending on the browser UI.

Declare a required permission only if the core functionality truly cannot operate without it.

### Optional Permissions

Optional permissions are requested only when the user enables the feature requiring them. For example:

- A tab management extension only needs `downloads` when the user enables saving reports.
- An extension working with a portal only needs host permission when the user connects that portal.
- An extension does not need to read the clipboard in every session; request `clipboardRead` only for a dedicated paste feature if the browser supports it and there is a clear reason.

### Benefits of Optional Permissions

- Reduces permissions granted at install time.
- Users understand why the extension needs a permission at the time of use.
- Reduces impact if the extension is compromised before the user enables the feature.
- Permissions can be revoked when no longer needed.

Optional permissions are not automatically safe. The extension must still explain the purpose, handle user denial, and avoid repeated nagging prompts.

### Users Can Restrict Site Access

Some browsers offer options such as allowing the extension access only when clicked, only on specific websites, or on all websites. When host permissions are withheld, the extension must not assume access is granted merely because the pattern appears in the manifest. Check permission status and handle user grants via the browser UI.

The extension must not re-enable site access on its own after the user has restricted it. Options, menu names, and how browsers store grants vary by platform/version; test on the target browser.

### No Warning Does Not Mean a Harmless Permission

The browser might not display a separate install warning for certain permissions or host patterns. That does not mean the accessed data is non-sensitive. Internal reviews must still assess the impact of permissions like `tabs`, `history`, `clipboard`, `cookies`, and host access.

## 5. activeTab: Temporary Permission Based on User Action

`activeTab` gives the extension temporary access to the currently active tab after an explicit user action, such as clicking the extension action button or invoking a user-triggered command.

Example:

    {
      "manifest_version": 3,
      "name": "Selected Tab Inspector",
      "version": "1.0.0",
      "permissions": [
        "activeTab",
        "scripting"
      ],
      "action": {
        "default_title": "Read page title"
      },
      "background": {
        "service_worker": "service-worker.js"
      }
    }

In `service-worker.js`:

    chrome.action.onClicked.addListener(async (tab) => {
      if (!tab.id) return;

      const results = await chrome.scripting.executeScript({
        target: { tabId: tab.id },
        func: () => ({
          title: document.title,
          url: location.href
        })
      });

      console.log(results);
    });

### activeTab Reduces Long-Term Privileges

Instead of requesting permission to read all websites, the extension receives a temporary grant only when the user actively selects a tab. This fits:

- Tools that extract info from the current page.
- On-demand content readers.
- Capture or analysis tools for the currently open tab.
- Extensions that only run when the user clicks a button.

### Limitations of activeTab

- Not a permanent permission for all tabs.
- Access can expire when the tab closes or navigates to a different origin, per browser rules.
- Does not grant access to all websites at all times.
- Does not replace other API permissions if an API requires them.
- Does not turn specially browser-protected pages into arbitrarily scriptable pages.

Exact behavior may vary by browser and trigger type. Check the target platform's documentation.

## 6. Host Match Patterns

Host permissions and content scripts typically use match patterns:

    https://portal.example.test/*

A pattern generally consists of scheme, host, and path.

### Examples

| Pattern | Scope |
| --- | --- |
| https://portal.example.test/* | HTTPS on host portal.example.test |
| https://*.example.test/* | HTTPS on the domain and matching subdomains |
| http://localhost/* | HTTP localhost for development environments |
| http://*/* | Very broad over HTTP |
| https://*/* | Very broad over HTTPS |
| &lt;all_urls&gt; | Very broad scope across schemes supported by the browser for this pattern |

A wildcard pattern does not mean the extension can access internal browser pages, other extension pages, or browser-protected pages. Some hosts/schemes require the user to toggle a separate permission, such as file URLs.

### Avoid &lt;all_urls&gt;

Do not use `&lt;all_urls&gt;` just to avoid specifying websites. It can give the extension access to large amounts of browsing data and produce alarming install warnings.

If a feature only needs one portal:

    "host_permissions": [
      "https://portal.example.test/*"
    ]

If multiple portals are needed:

    "host_permissions": [
      "https://crm.example.test/*",
      "https://reports.example.test/*"
    ]

Do not declare `*.example.test` if only two specific hosts are needed.

### Scheme and Wildcard

Allow only the required schemes. If the website always uses HTTPS, do not add HTTP. For wildcard subdomains, determine whether both the apex domain and all subdomains truly belong to the same trust boundary.

### Path in Host Permissions

Path can help describe match patterns for content scripts, but host access grants may be managed by the browser at the origin/host level rather than as granular per-route authorization. Do not treat path patterns as a mechanism to protect business data. The server must still enforce permissions on every endpoint.

## 7. Common Sensitive Permissions

Permission names and warnings may vary by browser/version. The table below describes general risks, not an exhaustive list of all APIs.

| Permission/API | Capabilities Opened | Risk if Granted Too Broadly |
| --- | --- | --- |
| tabs | Read sensitive tab metadata like URL/title when appropriately permitted | Exposes activity history and page information |
| history | Read or manage browsing history | Tracking private activity |
| cookies | Read/write cookies for granted hosts | Session hijacking or reading auth state if cookies are accessible |
| webRequest | Observe certain requests and metadata per API/policy | Exposes URLs, headers, or network metadata |
| declarativeNetRequest | Apply rules to block/redirect/modify requests within browser limits | Unexpectedly blocking or altering network flows |
| downloads | Monitor or manage downloads | Exposes filenames, URLs, and download activity |
| clipboardRead | Read clipboard per browser permissions and conditions | Exposes passwords or content the user recently copied |
| clipboardWrite | Write content to clipboard | Overwrites user data or facilitates phishing |
| debugger | Attach debugger to target for deep observation/control | Reads page data and performs sensitive actions |
| nativeMessaging | Communicate with native host on the machine | Opens a path to data and actions outside the browser |
| proxy | Configure proxy within API scope | Alters traffic routing |
| management | Manage or observe other extensions per API | Exposes installed software and alters extension configuration |
| webNavigation | Observe navigation events | Tracks visited pages and navigation behavior |
| notifications | Display notifications | Spoofs alerts or causes annoyance |
| identity | Use platform auth/identity APIs | Misconfiguration can leak tokens or login flows |

### tabs Does Not Equal Host Permission

The `tabs` permission primarily opens access to reading sensitive properties like a tab's URL, title, or favicon. To inject scripts or read the DOM, the extension also needs appropriate access such as `activeTab` or host permissions alongside `scripting`/content scripts.

Do not declare `tabs` if you only need `tab.id` or to listen to non-sensitive events that the browser permits without that permission.

### cookies Requires Host Permission

The `cookies` API typically requires the `cookies` permission together with host permissions for the relevant domains. Do not request `cookies` across all websites if you only need to handle cookies for a specific service.

`HttpOnly` cookies cannot be read directly by page JavaScript, but an extension with appropriate `cookies` and host permissions may be able to read them through browser APIs. This is why extension permissions must be treated as high-privilege grants.

### webRequest and declarativeNetRequest

In Chrome Manifest V3, the ability to use `webRequest` for observing requests is restricted compared to Manifest V2; blocking requests is generally moved to `declarativeNetRequest`. There are exceptions or differences depending on enterprise policies and browsers.

Do not design a cross-browser extension assuming every platform has the same request-blocking permissions. Identify target browsers/versions and supported APIs before implementing.

### debugger and nativeMessaging

These are high-impact permissions. Use them only when core functionality genuinely requires debugging control or communicating with a native app. Verify the native host source, file/process permissions, input validation, and separate update mechanisms.

## 8. Extension Permissions vs. Site Permissions

Extension permissions do not replace website permissions for device or browser features.

For example:

- An extension having host permission for a website does not mean that website is allowed to use the camera.
- An extension calling `getUserMedia` is still subject to secure context and the browser/user consent mechanisms for its execution context.
- Extension permissions do not automatically grant geolocation or notification permissions to a website.
- Extension permissions do not eliminate OS or browser permission prompts.

### Distinguishing the Layers

| Mechanism | Subject | Example |
| --- | --- | --- |
| Extension API permission | Extension | downloads, storage, cookies |
| Extension host permission | Extension toward website | https://portal.example.test/* |
| Website permission | Origin/document | camera, microphone, location |
| OS permission | Application/browser on the OS | Camera, microphone, notifications |
| Server authorization | User/session on backend | Which tenant's reports can be downloaded |

Do not infer permissions at one layer from permissions granted at another layer.

## 9. Content Scripts and Execution Boundaries

Content scripts run inside matched pages but usually have a separate isolated world for their JavaScript environment. Variables and functions in a content script are not automatically shared with page JavaScript.

However, the DOM is a shared resource. A content script reading/writing the DOM can encounter page-controlled data and be affected by malicious content in the DOM.

### Isolated World Does Not Mean Trusted DOM

Content script example:

    const title = document.querySelector("h1")?.textContent;

The `title` value is controlled by the website. Do not use it as a command, privileged selector, target URL, or safe HTML without validation.

### Avoid innerHTML

Do not insert data from the page into HTML:

    resultPanel.innerHTML = pageProvidedText;

Prefer:

    resultPanel.textContent = pageProvidedText;

If markup must be created, use DOM APIs and control each node's values. Trusted Types and CSP can help mitigate DOM XSS, but they do not replace input validation and secure message design.

### MAIN World

Some APIs allow running scripts in the `MAIN` world to interact with the page's JavaScript. The `MAIN` world shares the environment with the page and is exposed to page scripts. Do not place secrets or privileged extension APIs in the `MAIN` world; do not trust data returned from it.

Use the `MAIN` world only when integration with the page runtime is required and you have clearly identified what data the page can modify.

### Extension CSP and Page CSP

Extension pages/service workers have their own CSP defined by the manifest and platform restrictions. Content scripts have a different execution world from page scripts; the extension's CSP is not a complete sandbox for the DOM that the content script interacts with.

Do not use `eval` or remote hosted code. With Manifest V3, the extension package must contain executable code under platform policies; loading JavaScript from a server and executing it is generally prohibited or strictly restricted.

## 10. Messaging Between Content Script and Extension

Content scripts typically send messages to the service worker/background to request privileged actions.

Example:

    chrome.runtime.sendMessage({
      type: "GET_SETTINGS"
    });

Service worker receiving the message:

    chrome.runtime.onMessage.addListener(
      (message, sender, sendResponse) => {
        if (sender.id !== chrome.runtime.id) {
          return;
        }

        if (message?.type === "GET_SETTINGS") {
          sendResponse({ theme: "system" });
        }
      }
    );

This is only an illustrative skeleton. In real applications, you must verify the sender, tab, frame, and message schema according to the request type.

### Do Not Treat Messages as Trusted Just Because They Come from a Content Script

The page can manipulate the DOM that the content script reads. A buggy content script can send invalid data to the service worker. If the service worker has `downloads`, `cookies`, or `tabs` permissions, messages can turn into privileged commands.

### Verify the Sender

Depending on the message type, verify:

- Does `sender.id` match the extension ID?
- Does `sender.url` or `sender.origin` belong to the expected website?
- Is `sender.tab.id` the tab the user just selected?
- Is `sender.frameId` allowed to send that command type?
- Is the message type in the allowlist?
- Do fields have valid types, lengths, and formats?

Do not check only `sender.id` if messages can arrive from multiple content scripts/frames within the same extension.

### Use Schemas and Command Allowlists

Example:

    function isValidExportRequest(message) {
      return (
        message &&
        message.type === "EXPORT_TEXT" &&
        typeof message.text === "string" &&
        message.text.length <= 100000
      );
    }

Do not create generic message APIs like `EXECUTE`, `FETCH_ANY_URL`, or `RUN_SCRIPT` for content scripts. Each command should have a narrow purpose and minimum privileges.

### Do Not Let Pages Directly Invoke Privileged Messages

If an extension exposes a `window.postMessage` bridge to a page, the page can send forged messages. The bridge must verify origin, schema, and action allowlist, and must not return sensitive data. Do not treat `event.source` or a hardcoded secret in the page as sufficient authentication.

## 11. Extension Service Worker and Privileged Capabilities

In Manifest V3, Chrome's background logic typically runs in an extension service worker. The service worker can be woken up by the browser when events arrive and terminated when idle.

This affects how permissions are designed:

- Do not assume global state always persists.
- Store needed state in appropriate storage.
- Handle events and messages idempotently whenever possible.
- Do not store long-lived secrets in global variables and treat that as protection.
- Perform privileged actions only after verifying the request source.

### The Service Worker Concentrates Privileges

If a content script only reads the DOM while the service worker has `cookies`, `downloads`, and broad host access, the service worker is a sensitive choke point. Keep its API surface small, commands explicit, and never arbitrarily forward URLs or page data.

### Do Not Fetch Arbitrary URLs from Messages

Avoid:

    chrome.runtime.onMessage.addListener((message) => {
      if (message.type === "FETCH") {
        return fetch(message.url);
      }
    });

Such a message can turn the extension into a confused deputy, using the extension's host permissions or credentials to fetch page-controlled URLs.

Instead, allowlist hosts and endpoints, and check scheme/host/path, method, redirects, and response content. Do not send credentials to arbitrary URLs.

## 12. Requesting Optional Permissions at Runtime

An extension can request optional permissions when the user enables a feature. Example:

    async function enableDownloads() {
      const granted = await chrome.permissions.request({
        permissions: ["downloads"]
      });

      if (!granted) {
        showMessage("You have not granted download permission.");
        return false;
      }

      enableExportFeature();
      return true;
    }

The `request` call must occur inside an appropriate user gesture per browser rules. Do not call it immediately upon installation or repeatedly when the user declines.

### Requesting Optional Host Permissions

Example:

    async function connectPortal() {
      const granted = await chrome.permissions.request({
        origins: [
          "https://portal.example.test/*"
        ]
      });

      if (!granted) {
        showMessage("No permission to access portal.");
        return;
      }

      connectToPortal();
    }

### Checking Existing Permissions

    const hasDownloads = await chrome.permissions.contains({
      permissions: ["downloads"]
    });

    const hasPortal = await chrome.permissions.contains({
      origins: ["https://portal.example.test/*"]
    });

Do not assume a permission request is always granted. Check status before calling APIs and handle errors if permissions are revoked mid-operation.

### Listening for Permission Changes

    chrome.permissions.onRemoved.addListener((removed) => {
      updateFeaturesAfterPermissionChange(removed);
    });

    chrome.permissions.onAdded.addListener((added) => {
      updateFeaturesAfterPermissionChange(added);
    });

Specific API names or support may vary by browser. Design features around actual runtime permission state, not just manifest configuration.

## 13. Permissions Can Be Revoked or Modified

Users can change site access or revoke optional permissions in the extension management page. The browser may also require re-confirmation when an extension updates with additional permissions.

The extension needs to:

- Check permissions before calling APIs.
- Catch permission denied errors.
- Update the UI when permissions are revoked.
- Stop polling or injecting scripts when access is no longer held.
- Delete temporary data that is no longer needed.
- Allow the user to re-enable the feature through an explicit action.

### Permission Removal and Stored Data

Revoking a permission does not necessarily delete data the extension previously stored. If data was collected while the permission was active, the extension needs its own retention and deletion policy.

Do not treat the user revoking a host permission as an automatic command deleting all logs or copies already sent to a server. Maintain an explicit data lifecycle process.

### Extension Updates and Permission Escalation

When a new version requests additional permissions, the browser may show a warning or require the user to re-approve depending on the platform. Do not add broad permissions in an update without explaining the new functionality.

## 14. Host Permissions, CORS, and Network Requests

Host permissions and CORS both relate to cross-origin interactions but serve different subjects.

| Mechanism | What Does It Control? |
| --- | --- |
| CORS | Whether the browser allows JavaScript of one origin to read a cross-origin response |
| Host permission | Which hosts the extension is allowed by the browser to access via corresponding extension APIs |
| Same-Origin Policy | Restricts interactions between origins per browser rules |
| Server authorization | Whether the request is allowed to access the resource |

### Host Permissions Do Not Bypass Server Authorization

An extension with host permissions still needs the server to accept a valid session/token and verify user privileges. Host permissions do not turn requests into admin requests.

### Extension Service Worker Fetch

In Chrome Manifest V3 extensions, the extension service worker can perform cross-origin fetches to hosts declared in `host_permissions` under extension platform rules. Content scripts and page scripts have different constraints; do not assume all fetches from every context are resolved identically by host permissions.

### Do Not Use Host Permissions to Collect Unauthorized Data

Permission is a grant from the browser to the extension, not consent from the website or data owner. Respect the target service's authentication, authorization, terms, and data policies.

## 15. Cross-Browser and Platform Differences

Chrome, Firefox, Edge, and Safari have similar APIs, though not completely identical:

- Namespace may be `chrome.*` or `browser.*`.
- Manifest V2/V3 and support timelines differ.
- `webRequest`, `declarativeNetRequest`, and blocking behavior differ.
- Permission warnings and site access UIs differ.
- `activeTab`, optional host permissions, and match patterns have differing details.
- Extension service worker/background lifecycles differ.
- Some APIs exist only on one platform or require polyfills.

### Do Not Assume Manifests Behave Identically Across Browsers

Determine:

1. Target browsers and minimum versions.
2. Supported manifest version.
3. Actual available APIs and permissions.
4. How the browser displays and revokes permissions.
5. Behavior when the extension is suspended/restarted.
6. Limits of site access, private browsing, and file URLs.

Use feature detection and proper adapters rather than merely checking the browser name.

### Private Browsing

Extensions may require the user to separately enable running in private/incognito mode. Do not assume an extension can access private browsing data just because it is installed.

If the feature does not need to run in private mode, keep it disabled by default. If needed, clearly explain what data may be accessed and stored.

### File URLs and Internal Browser Pages

Accessing file URLs usually requires the user to enable a separate option and comes with restrictions. Internal browser pages such as `chrome://` or the extension management page are typically protected and cannot be arbitrarily injected.

Do not attempt to bypass these restrictions using `debugger`, redirects, or other techniques.

## 16. Permission Warnings and User Experience

The browser may display permission warnings during installation or updates. Warnings are part of security UX, though users often find it hard to evaluate technical permissions.

An extension should explain:

- Which feature needs the permission.
- Which websites will be accessed.
- What data will be read or modified.
- Whether data is sent to external servers.
- Where users can disable the feature or revoke the permission.

### Requesting Permissions at the Right Time

Good:

1. User enables the "Read portal content" feature.
2. Extension explains it needs access to `portal.example.test`.
3. Browser shows the permission prompt if needed.
4. Extension runs the feature only after permission is granted.

Bad:

1. Extension requests `&lt;all_urls&gt;`, `history`, `cookies`, `clipboard`, and `downloads` immediately upon install.
2. No explanation of which feature needs which permission.
3. User must accept everything just to use an unrelated feature.

### Do Not Pressure Users to Grant Permissions

If the user declines:

- Explain which feature is limited.
- Allow continued use of the rest of the extension.
- Do not show repeated prompts.
- Do not spoof browser dialogs.
- Do not alter permission scope automatically.

## 17. Permission Review and Least Privilege

Before releasing an extension, map each permission to the features and code paths that use it.

Example:

| Permission | Feature | Can a Narrower Permission Be Used? | Decision |
| --- | --- | --- | --- |
| storage | Save extension preferences | No website permission needed | Required |
| activeTab | Read tab after click | Can replace long-term host access | Required |
| scripting | Inject script on demand | Use only with activeTab | Required |
| downloads | Export files | Can be optional | Optional |
| history | No corresponding feature | No | Remove |
| cookies | No corresponding feature | No | Remove |
| &lt;all_urls&gt; | Only one portal needed | Use exact host pattern | Remove |

### Review Questions

For each permission, ask:

1. Which feature calls an API requiring this permission?
2. Can `activeTab` be used instead of long-term host permission?
3. Can an optional permission be used instead of required?
4. Can the host or scheme be restricted?
5. Does the permission expose URLs, cookies, page content, or clipboard data?
6. If the extension is compromised, what does this permission allow an attacker to do?
7. Can the functionality be performed on the server or via a narrower API?
8. Is the permission still used in the current codebase?

### Unused Permissions Must Be Removed

Redundant permissions still increase privileges if the extension is compromised and confuse users. Remove them from the manifest, code, and documentation. Do not keep permissions "just in case they're needed later."

## 18. Threat Model for Extension Permissions

Assets to protect:

- Session cookies and access tokens.
- Page content and user data.
- URLs, history, and tab info.
- Clipboard.
- Downloaded files.
- Browser and proxy settings.
- Data stored in extension storage.
- Native Messaging channel and local machine data.

### Adversaries and Untrusted Data Sources

- Malicious websites where the extension is permitted to run.
- Third-party ads or scripts inside websites.
- Attacker-controlled page DOM.
- Buggy content scripts.
- Compromised extension dependencies.
- Vulnerable native hosts.
- Forged messages or data sent from unexpected frames.
- Users accidentally granting overly broad host permissions.

### Risk Scenarios

| Scenario | Cause | Mitigation |
| --- | --- | --- |
| Reading data from all websites | Unnecessary `&lt;all_urls&gt;` | Exact host allowlist or `activeTab` |
| Reading session cookies | `cookies` + broad host permissions | Do not request `cookies` unless needed; restrict hosts |
| Extension tricked by page into fetching other URLs | Message handler accepts arbitrary URLs | Allowlist endpoints and validate redirects |
| XSS via page DOM | Content script uses `innerHTML` | `textContent`, sanitizer, and validation |
| Forged privileged command | Message lacks sender/schema validation | Validate sender, frame, command, and payload |
| Native host abuse | `nativeMessaging` lacks input validation | Schema, allowlist, and action restrictions |
| Unintended clipboard reading | `clipboardRead` granted permanently | Optional permission and user gesture |
| Unwanted downloads | `downloads` used automatically | User confirmation and narrow scope |
| Traffic redirection | Broad `proxy` permission | Grant `proxy` only when strictly required |
| Silent privilege creep | Updates add permissions without explanation | Release review and permission change notices |

## 19. Lab: Build an Extension Operating Only on the Selected Tab

This lab illustrates using `activeTab` and `scripting` instead of requesting permission to read all websites. Run it in a separate test directory and install only extensions you control.

### manifest.json

    {
      "manifest_version": 3,
      "name": "Selected Tab Title",
      "version": "1.0.0",
      "permissions": [
        "activeTab",
        "scripting"
      ],
      "action": {
        "default_title": "Read tab title"
      },
      "background": {
        "service_worker": "service-worker.js"
      }
    }

### service-worker.js

    chrome.action.onClicked.addListener(async (tab) => {
      if (!tab.id) return;

      try {
        const results = await chrome.scripting.executeScript({
          target: {
            tabId: tab.id
          },
          func: () => ({
            title: document.title,
            origin: location.origin
          })
        });

        console.log(results[0]?.result);
      } catch (error) {
        console.error("Cannot read current tab:", error);
      }
    });

### Practice Steps

1. Open the browser's extension management page.
2. Enable Developer mode if required by the browser.
3. Load unpacked extension from the lab directory.
4. Open a normal test website.
5. Click the extension icon.
6. Check the service worker console and the title/origin output.
7. Open an internal browser page or protected tab and observe the rejection error.
8. Navigate the tab to a different origin and try again with a new click action.
9. Open the manifest and verify there are no `&lt;all_urls&gt;` or broad `host_permissions`.

The lab does not read cookies, collect history, or send data to a server.

## 20. Testing Permissions with DevTools and Browser UI

### Step 1 — Inspect the Manifest

1. Open the extension source.
2. Inspect `manifest.json`.
3. List `permissions`, `optional_permissions`, `host_permissions`, and `optional_host_permissions`.
4. Check `content_scripts.matches`.
5. Look for `&lt;all_urls&gt;`, wildcard schemes, and file access.
6. Map each permission to an actual feature.

### Step 2 — Inspect Granted Permissions

1. Open the extension management page.
2. Check site access and granted permissions.
3. Try switching from "On all sites" to "On click" or specific sites if supported by the browser.
4. Verify private/incognito access is disabled if unneeded.
5. Revoke an optional permission and verify the extension handles it properly.

### Step 3 — Test activeTab

1. Install the lab extension.
2. Open a test website.
3. Do not click the extension and observe it does not inject automatically.
4. Click the action to grant temporary access.
5. Navigate to another origin.
6. Retry without clicking and verify the old grant is not assumed to remain valid.

### Step 4 — Test Messaging

1. Send a valid message from the content script.
2. Send a message with an invalid type.
3. Send a message with wrong field types or exceeding limits.
4. Send a message from a disallowed frame.
5. Verify the service worker rejects invalid commands.
6. Verify there are no generic commands executing arbitrary URLs or scripts.

### Step 5 — Test Network

1. Open the extension service worker DevTools.
2. Send a request to a granted host.
3. Try a host not in `host_permissions`.
4. Observe CORS, host permissions, and server authorization separately.
5. Verify redirects do not pass credentials to hosts outside the allowlist.

### Test Matrix

| Test Case | Condition | Expected Result |
| --- | --- | --- |
| API permission present | `storage` declared | Extension uses storage API |
| API permission missing | `downloads` not granted | Download feature restricted and UI notifies clearly |
| Exact host permission | Portal host granted | Extension accesses host within policy scope |
| Host permission missing | Different host | Request/injection blocked by browser per API |
| `activeTab` | User clicks action | Temporary grant for the selected tab |
| `activeTab` expired | Tab changes origin or closes | Extension does not assume old grant persists |
| Optional permission | User accepts | Related feature works |
| Optional permission denied | User declines | Feature falls back, no nagging prompts |
| Permission revoked | User revokes | Extension handles error and stops related feature |
| `&lt;all_urls&gt;` | Manifest review | Retained only with genuine justification and approval |
| `tabs` vs host | Only `tabs` present | Does not assume permission to read DOM of all tabs |
| `cookies` | Missing host permission | Cookie API cannot be used for out-of-scope hosts |
| Content script DOM | Page returns forged data | Extension treats it as untrusted input |
| Message schema | Invalid payload | Service worker rejects |
| Sender validation | Message from unexpected frame | Reject sensitive commands |
| `MAIN` world | Page modifies bridge data | Extension does not trust page data |
| Cross-origin fetch | Host permission/CORS differ | Context and policy clarified; server still enforces authorization |
| Private browsing | Permission not enabled | Extension does not run in private mode |
| File URL | File access not enabled | Does not inject into file URLs |
| Browser internal page | `chrome://` or protected page | Injection is denied |
| MV3 service worker | Worker suspended/restarted | State is restored and events handled properly |
| Permission update | Version adds permission | Browser prompts/displays changes per platform policy |

## 21. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Requesting `&lt;all_urls&gt;` for convenience | Extension has overly broad website scope | Exact host allowlist or `activeTab` |
| Confusing `permissions` with `host_permissions` | Missing declarations or over-privileging | Review APIs and hosts separately |
| Thinking `activeTab` is permanent | Using permission after tab changes context | Handle temporary grants per browser rules |
| Thinking `tabs` allows reading DOM on all websites | Ignoring host permission/scripting | Verify each permission layer |
| Using `cookies` across all hosts | Increases risk of session exposure | Grant host and `cookies` only when truly needed |
| Treating isolated world as making DOM trustworthy | DOM XSS or command injection | Validate page data and avoid `innerHTML` |
| Trusting all messages from content scripts | Page can indirectly drive privileged APIs | Validate sender, schema, and command allowlist |
| Letting service worker fetch arbitrary URLs | Confused deputy and credential leakage | Allowlist host/endpoint/method/redirects |
| Using `MAIN` world to hold secrets | Page can read or alter data | Never place secrets/privileged APIs in `MAIN` world |
| Thinking host permission replaces CORS | Confusing extension and page script contexts | Distinguish request contexts |
| Thinking host permission replaces server authorization | Unauthorized user data access | Backend checks every request |
| Requesting all permissions at install | Poor UX and large blast radius | Optional permissions per feature |
| Not handling revoked permissions | Extension errors or continues invalid actions | Check and listen for permission changes |
| Using MV2 APIs unchanged in MV3 | Extension breaks on target browser | Check manifest/APIs per version |
| Enabling private access by default | May read private activity unexpectedly | Keep off unless needed, explain before enabling |
| Not reviewing permissions at release | New version silently expands privileges | Permission diff and review before release |

## 22. Reinforcement Questions

**Question 1.** How do `permissions` and `host_permissions` differ?

**Answer:** `permissions` grants capabilities to use extension APIs; `host_permissions` specifies which websites the extension can access under browser policy.

**Question 2.** What does `activeTab` do?

**Answer:** Grants temporary host access for the tab the user actively selects, avoiding long-term access to all websites.

**Question 3.** Why should `&lt;all_urls&gt;` be avoided?

**Answer:** It expands website scope enormously, increasing data exposure risk and impact if the extension is compromised.

**Question 4.** Does the `tabs` permission equal permission to read the DOM of all tabs?

**Answer:** No. Reading the DOM or injecting scripts also requires host permissions or a temporary grant and appropriate APIs such as `scripting`.

**Question 5.** Is a content script running in an isolated world safe when reading the DOM?

**Answer:** Not automatically. The JavaScript environment is separated, but the DOM is still controlled by the page; DOM data must be treated as untrusted input.

**Question 6.** Why must messages from content scripts be validated?

**Answer:** Messages can carry page-controlled data. The privileged service worker must verify sender, frame, schema, and command.

**Question 7.** Does host permission replace CORS?

**Answer:** No. Host permissions apply to the extension context per API; CORS controls whether page JavaScript can read cross-origin responses.

**Question 8.** Does host permission replace server authorization?

**Answer:** No. The backend must still authenticate and authorize access to every resource.

**Question 9.** When should optional permissions be used?

**Answer:** When a feature only needs permissions at certain times or when actively enabled by the user; the extension can request permission upon an appropriate user gesture.

**Question 10.** What must an extension do when a permission is revoked?

**Answer:** Stop the feature depending on the permission, update the UI, handle errors, and avoid continuing requests/injections based on stale grants.

## 23. Summary

Extension permissions form the privilege boundary between the extension, the browser, websites, and user data. Distinguish API permissions, host permissions, temporary grants like `activeTab`, site permissions, and server authorization. Each layer answers a different question; one layer's permission cannot substitute for another's.

Prioritize least privilege: declare only truly needed APIs, restrict hosts and schemes, use optional permissions for optional features, and use `activeTab` when the user explicitly selects a tab. Avoid `&lt;all_urls&gt;`, `cookies`, `history`, `debugger`, `proxy`, or `nativeMessaging` unless functionally required. Revoked permissions must be handled as a normal runtime state.

Content scripts and the service worker form an important trust boundary. DOM and messages from pages must be treated as untrusted data; check sender, frame, schema, and command before taking privileged actions. Host permissions do not replace CORS or server-side authorization. Finally, review permissions on every release, explain permissions in user-friendly language, and test granted, denied, and revoked cases.

## References

1. [Chrome Extensions — Declare permissions](https://developer.chrome.com/docs/extensions/develop/concepts/declare-permissions): permissions, host permissions, and optional permissions.
2. [Chrome Extensions — activeTab](https://developer.chrome.com/docs/extensions/develop/concepts/activeTab): temporary permissions after user action.
3. [Chrome Extensions — Match patterns](https://developer.chrome.com/docs/extensions/develop/concepts/match-patterns): host match pattern syntax.
4. [Chrome Extensions — Content scripts](https://developer.chrome.com/docs/extensions/develop/concepts/content-scripts): content scripts, isolated world, and host access.
5. [Chrome Extensions — Message passing](https://developer.chrome.com/docs/extensions/develop/concepts/messaging): messaging between content scripts and extension contexts.
6. [Chrome Extensions — Network requests](https://developer.chrome.com/docs/extensions/develop/concepts/network-requests): host permissions and cross-origin requests in extensions.
7. [Chrome Extensions — Manifest V3 migration](https://developer.chrome.com/docs/extensions/develop/migrate/what-is-mv3): service workers and Manifest V3 architectural changes.
8. [MDN — permissions](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/manifest.json/permissions): WebExtensions permission model.
9. [MDN — optional_permissions](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/manifest.json/optional_permissions): optional permissions and runtime requests.
