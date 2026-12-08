# Extension Review

Extension security review is the process of inspecting a browser extension before installation, release, or update to determine whether the extension requests appropriate permissions, handles data safely, and performs only behaviors the user has consented to. An extension can read page content, observe tabs, modify UI, send data over the network, or invoke privileged browser APIs. Therefore, a review must examine the manifest, source code, data flows, boundaries between execution contexts, and actual runtime behavior together.

In this article, "review" focuses on technical security evaluation. Review outcomes should answer three questions: what permissions does the extension hold, what data passes through the extension, and where are those permissions used? Every finding must be tied to verifiable evidence.

## Review Goals and Scope

A review may serve multiple stages:

- **Before installation:** determine whether the extension is trustworthy, requests permissions aligned with functionality, and exhibits transparent data-collection behavior.
- **Before release:** find flaws in source code, configuration, dependencies, and packaging processes.
- **Before updates:** inspect changes in permissions, hosts, data flows, network endpoints, and new behavior compared to the previously approved version.
- **During operations:** investigate a new permission, anomalous network request, privacy complaint, or sign of extension publishing compromise.

Before reading code, record at least the extension name and ID, version, target browser and browser version, manifest, source code or install package, dependency list, related server services, and the functionality the product claims to provide. If only a compiled/bundled package is available, explicitly note review limitations because tracing back to source code and verifying build reproducibility is harder.

Identify assets to protect: page content, browsing history, cookies, login credentials, form data, user files, tokens, configuration, and access to third-party accounts. Then identify threat actors: malicious websites, user-controlled content, third-party scripts, compromised servers, malicious libraries, or anyone with extension publishing privileges.

## Understanding Trust Boundaries

Extensions typically have multiple execution contexts with differing privileges and data. Reviewers must map components and inspect every path between them.

~~~mermaid
flowchart LR
    U[User] -->|Interacts| UI[Extension page or popup]
    P[Web page] <--> DOM[Content script]
    DOM <-->|Validated messages| SW[Background service worker]
    UI <-->|Extension messaging| SW
    SW -->|Browser APIs| B[Browser]
    SW <-->|HTTPS| API[External service]
~~~

- **Extension page or popup** is an extension-controlled interface that can call granted APIs.
- **Background service worker** handles background events in Manifest V3. It can call privileged APIs, coordinate messages, and make network requests per granted permissions. Service workers can terminate when idle, so do not rely on global in-memory variables to persist critical state.
- **Content script** runs on declared or access-granted pages. In Chrome, content scripts run by default in an isolated world: their JavaScript variables are separated from page variables, yet they still operate on the same DOM. DOM content, attributes, events, and page-supplied data can all be controlled by the page.
- **Web page** is an untrusted zone, even if the extension operates only on a familiar website. Pages can suffer from XSS, contain user-generated content, or load third-party scripts.
- **External service** may receive data from the extension. Clearly establish what data is sent, its purpose, timing, retention period, and who can access it.

The isolated world does not make the DOM trustworthy. A content script may read an element created by the page, yet the value inside that element remains untrusted input. Similarly, a message sent from a content script to the service worker is not automatically safe just because both belong to the same extension. The message may originate from page-controlled data.

## Reviewing the Manifest and Permissions

The manifest is the best starting point because it shows what capabilities the extension declares. With Manifest V3, examine API permissions, host access, and settings affecting the attack surface.

| Component | Questions to Ask | Indicators Requiring Closer Scrutiny |
|---|---|---|
| `permissions` | Which APIs are truly needed for functionality? | Sensitive permissions declared with no reasonable usage flow |
| `host_permissions` | Which websites does the extension need to access? | Broad access like `<all_urls>` or all subdomains without specific justification |
| `optional_host_permissions` | Can permissions be requested on demand when the user enables a feature? | Requesting access to many hosts at initial installation |
| `content_scripts.matches` | Into which pages are content scripts injected? | Match patterns broader than the supported product scope |
| `web_accessible_resources` | Which resources can external web pages load? | Exposing internal scripts, pages, or unnecessary data |
| `externally_connectable` | Which external websites or extensions are allowed to connect? | Allowing uncontrolled origins or extension IDs |
| `content_security_policy` | How do extension pages restrict script sources? | Allowing dynamic executable code or unnecessarily relaxing CSP |

Do not evaluate permissions by name alone. Tie each permission to a feature, the API call site, and when it is used. For instance, a feature that only runs when the user clicks a button on the current tab may fit `activeTab` and `scripting`; it may not need permission to read every website. If a feature is used only on an internal portal, restrict host access to the needed origin or request optional host permission when the user enables the feature.

Minimal manifest example for a utility running only upon user action:

~~~json
{
  "manifest_version": 3,
  "name": "Reading helper",
  "version": "1.0.0",
  "permissions": ["activeTab", "scripting", "storage"],
  "optional_host_permissions": ["https://portal.example.com/*"],
  "background": {
    "service_worker": "service-worker.js"
  },
  "action": {
    "default_title": "Enable reading helper"
  },
  "content_security_policy": {
    "extension_pages": "script-src 'self'; object-src 'self'"
  }
}
~~~

This example only illustrates restricting permissions; real manifests must match features and target browsers. In Chrome, `activeTab` grants temporary access to a tab after an explicit user action. `scripting` enables using the script injection API, while `optional_host_permissions` lets the extension request specific hosts when needed. Reviewers must inspect both the code calling `chrome.permissions.request` and the UI explaining why permission is requested.

Pay special attention to permissions that substantially expand observation or modification of the browser, such as `cookies`, `history`, `tabs`, `webRequest`, `downloads`, and broad host access. A permission may be technically valid yet inappropriate for the product's purpose. If an extension requires broad permissions, the review record must justify why the feature cannot work with narrower permissions and document the risk accepted by users.

## Inspecting Content Scripts and DOM Operations

Content scripts are typically where website data enters the extension. Locate everywhere `location`, URLs, DOM, attributes, forms, selections, events, `window.postMessage`, and page-supplied data are read. For each value, identify its source, expected format, size limit, and usage.

Avoid putting untrusted strings directly into HTML. The following example can turn a page-controlled title into executable HTML:

~~~javascript
// Unsafe: pageTitle may contain page-controlled markup.
container.innerHTML = pageTitle;
~~~

If only plain text display is needed, create a node and assign `textContent`:

~~~javascript
const label = document.createElement("span");
label.textContent = pageTitle;
container.replaceChildren(label);
~~~

Also review `insertAdjacentHTML`, `outerHTML`, `document.write`, event attributes, navigation URLs, and UI rendering libraries. If rendering HTML is genuinely needed, use a context-appropriate parser or sanitizer and inspect its configuration; never hand-roll a string filter using a few simple replacements.

When a content script communicates with page scripts via `window.postMessage`, check `event.source`, `event.origin`, message type, and payload structure. Origin checks verify only where the message came from; they do not prove the content is safe, because same-origin pages can also be compromised. Never let messages from a page directly trigger privileged APIs such as reading cookies, fetching arbitrary URLs, or accessing files.

## Inspecting Messaging and Service Worker Privileges

The service worker is usually where privileges concentrate. Consequently, every message requesting a privileged action must be authenticated and schema-validated. Do not write a generic handler accepting `{ action, url, data }` and executing actions based on those values without an allowlist.

The example below shows a handler accepting only one request type from a content script on an allowed origin, in the main frame:

~~~javascript
const APPROVED_ORIGIN = "https://portal.example.com";

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (sender.id !== chrome.runtime.id || sender.frameId !== 0) {
    return;
  }

  let sourceUrl;
  try {
    sourceUrl = new URL(sender.url || "");
  } catch {
    return;
  }

  if (sourceUrl.origin !== APPROVED_ORIGIN) {
    return;
  }

  if (!message || message.type !== "GET_READING_STATE") {
    return;
  }

  chrome.storage.local.get(["readingState"])
    .then(({ readingState }) => {
      sendResponse({ ok: true, readingState: readingState ?? null });
    })
    .catch(() => sendResponse({ ok: false }));

  return true;
});
~~~

This handler is only an illustrative skeleton. In production, also validate schemas of every received field, enforce length limits, check current permission state, and verify business conditions. If multiple frames or multiple origins must be supported, explicitly declare each case. If the extension accepts messages from external extensions or websites, separately review `onMessageExternal` and `externally_connectable`, then allowlist exact expected IDs or origins.

High-risk signs in messaging include: accepting arbitrary URLs and fetching them with extension privileges; accepting API or function names and invoking them dynamically; turning page data into commands; returning tokens or sensitive data to content scripts; and trusting self-reported `tabId`, `frameId`, or URL in the payload instead of `sender` metadata. The service worker must determine the sender context from `sender` itself and verify permissions before executing actions.

## Reviewing Storage, Network, and Privacy

Trace data flows from collection to deletion. For each data type, document source, purpose, storage location, transmission target, retention duration, and which components can read it. Data to examine includes URLs, page titles, page contents, browsing history, cookies, account information, tokens, form data, and device identifiers.

- **Storage:** store only needed data. `chrome.storage.local` and `chrome.storage.sync` are convenience stores, not dedicated secret vaults. Do not store passwords or long-lived secret keys in readable form. Check which contexts can access storage; where appropriate, restrict storage access level so content scripts cannot read data intended only for trusted contexts.
- **Tokens:** restrict token lifetime and scope; avoid placing tokens in the DOM, URLs, logs, or unnecessary messages. Use appropriate platform authentication mechanisms instead of building custom password storage flows.
- **Networking:** inspect every `fetch`, `WebSocket`, beacon, and telemetry library. Send only to defined endpoints, use HTTPS, validate response data, and avoid sending entire page contents if the feature only needs a few fields.
- **Privacy:** cross-check actual behavior against user disclosures. If data is collected or shared, there must be a specific purpose, appropriate user choices, and data deletion mechanisms per product commitments.
- **Logs and errors:** do not log tokens, cookies, page contents, or personal data to console, error reports, or analytics systems. Inspect logs in production builds as well.

A thorough review does not stop at finding network API call sites. Trace data across multiple steps: content script reads DOM, sends message, service worker transforms data, analytics library receives data, and server stores it. A field that seems harmless at one step can become sensitive when combined with a URL or user identifier.

## Inspecting Executable Code, Libraries, and Supply Chain

With Manifest V3 on Chrome, extension pages must obey executable code restrictions. Executable JavaScript must reside inside the extension package and be controlled via the release process. Do not fetch JavaScript from servers or CDNs for execution, and do not use `eval` or equivalent mechanisms to turn remote data into code. Remote configuration or content still requires schema validation and must never be interpreted as a program.

Check these points:

- Direct and transitive package lists, lockfile-pinned versions, download sources, and library changelogs.
- Install scripts, build steps, bundler plugins, and code generated during packaging.
- Unexplained obfuscated code, code lacking provenance, unexpected executable files, or dependencies not serving functionality.
- Account permissions and processes capable of publishing the extension, protection of signing keys, store accounts, and CI/CD pipelines.
- Ability to reproduce builds from reviewed source and verify hashes of packages prepared for release.

A popular library with many downloads does not prove the version in use is safe. Reviews must inspect the exact version, transitive dependencies, and changes in updates. When a risky dependency is identified, trace actual call paths and whether untrusted data reaches that component.

## Testing Actual Runtime Behavior

Static review uncovers suspicious configurations and data paths, yet cannot replace browser testing. Use a clean test profile, install the exact package prepared for release, and record behavior before, during, and after granting permissions.

Tests should include:

1. **First install:** record permission warnings, onboarding screens, and network connections initiated automatically before the user enables features.
2. **Granting and revoking permissions:** verify the extension operates only within granted scopes, handles denied or revoked permissions properly, and does not repeatedly pressure users to grant broad access.
3. **Malicious page inputs:** test titles containing HTML, URLs with special characters, unusual forms, very long content, forged events, and schema-invalid messages.
4. **Browser contexts:** test cross-origin tabs, iframes, navigated tabs, closed tabs, multiple windows, and service worker termination and restart.
5. **Networking:** observe endpoints, methods, headers, payloads, redirects, TLS errors, and behavior when the server returns malformed data or fails to respond.
6. **Storage:** inspect data after signing out, clearing extension data, revoking permissions, reinstalling, and upgrading versions.
7. **Updates:** compare manifest, permissions, scripts, dependencies, and endpoints between two versions. Verify permission changes are explained and prompt user re-approval appropriately.

When testing, record browser version, extension version, configuration, reproduction steps, relevant logs, and observed results. Do not use production accounts or data without authorization and proper safeguards.

## Triaging and Documenting Findings

A finding needs sufficient detail for others to reproduce and fix. Documentation templates should include:

| Field | Content |
|---|---|
| Title | Brief description of the behavior or weakness |
| Severity | Critical, High, Medium, or Low, with rationale |
| Version and location | Extension ID, version, relevant files, functions, or configurations |
| Preconditions | Permissions, user actions, and state required for the issue to occur |
| Evidence | Code snippets, network logs, screenshots, or test results |
| Impact | What data or functionality may be affected and who can exploit it |
| Reproduction | Short, repeatable steps in a test profile |
| Recommendation | Concrete changes and how to verify after remediation |

Severity must reflect impact and exploitability in the extension's context. For example, a message that can instruct the service worker to fetch an arbitrary URL is more severe if an attacker can send that message from any visited page than if it is reachable only from an inaccessible page. Conversely, if a content script runs on every website and that message can trigger requests with extension privileges, the blast radius can be massive. Do not assign severity based solely on a permission name or an automated scanner.

Separate confirmed findings from suspicions needing further evidence. If not yet reproduced, document assumptions, missing data, and next verification steps. This helps development teams prioritize root-cause fixes and helps approvers understand conclusion boundaries.

## Example Review: Article-Saving Utility

Suppose an extension saves the current page's title and URL to a reading list. The manifest requests `tabs`, `cookies`, and `<all_urls>` host permission. The service worker sends the title, URL, and cookies to a remote API every time the user opens a tab.

The review must evaluate each permission and piece of data against functionality:

1. To save the current tab after the user clicks a button, `activeTab` can be used to read only the user-selected tab. Broad `tabs` permission may be unnecessary if the extension does not need to observe all tabs.
2. Saving a title and URL does not require cookies, so the `cookies` permission must be removed.
3. If the extension supports only one website, restrict host access to that website. If it supports multiple websites, consider requesting permission per website or per user action.
4. Transmit data only when the user clicks save, and clearly disclose which service receives the data. Never send cookies or page content without a clear functional requirement and basis.
5. The service worker should accept only save-article messages with a narrow schema, verify the sender, and never accept arbitrary destination URLs to fetch.
6. Test with pages whose titles contain HTML, out-of-scope tabs, revoked permissions, and unresponsive servers. Verify no background requests harvest data prior to the save action.

This example shows a review does not stop at whether permissions are syntactically valid. Reviewers must check whether permissions are necessary, data is proportional to functionality, and collection timing matches user expectations.

## Pre-Approval Checklist

- [ ] Extension ID, version, target browsers, and install package source recorded.
- [ ] Every permission, host permission, and content script match has a feature-linked justification.
- [ ] `web_accessible_resources`, `externally_connectable`, and CSP inspected.
- [ ] Content scripts treat DOM and page data as untrusted input.
- [ ] Message handlers verify sender, schema, permissions, and action allowlists.
- [ ] Service worker does not expose generic privileged APIs to page content.
- [ ] Storage data, tokens, logs, and network payloads reviewed.
- [ ] No remotely executed code or mechanism turning remote data into code.
- [ ] Dependencies, build pipeline, and publishing permissions checked.
- [ ] Tested permissions, malicious pages, network errors, iframes, service worker restarts, and updates.
- [ ] Every finding has evidence, severity, impact, reproduction steps, and recommendations.

Approve only when critical findings are resolved or an explicit risk-acceptance decision is documented by the proper authority. After release, archive the version and review results so subsequent updates can be compared accurately.

## Self-Check Questions

1. Why must content scripts running in an isolated world still treat the DOM as untrusted data?
2. How can an extension that acts only on the current tab after a button click reduce its permissions?
3. Why must the service worker validate message sender and schema even when messages come from the extension?
4. When reviewing a network request, what steps should be traced to determine what user data is transmitted?
5. Why does an update changing only host permissions still require re-review?

If you can answer these questions by pointing to locations in the manifest, source code, and runtime evidence, you have the foundation to perform a verifiable and repeatable extension review.
