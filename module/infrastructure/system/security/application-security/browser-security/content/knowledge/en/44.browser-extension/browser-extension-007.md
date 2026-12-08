# Malicious Extensions

## Learning Objectives

After this lesson, you will be able to:

- Explain why a browser extension can become an entry point for compromise even when installed from an official store.
- Read a manifest and evaluate requested permissions against an extension's actual functionality.
- Identify data harvesting, page content modification, search hijacking, and suspicious network communication.
- Inspect an extension in the browser and gather initial evidence.
- Reduce risks for users, organizations, and extension development teams.
- Execute response steps when an extension exhibits malicious indicators.

## 1. What Is a Malicious Extension?

A malicious extension is a browser add-on that abuses granted privileges to perform harmful actions or exceed the purposes the user agreed to. Such behavior may appear right upon installation, occur only on certain websites, begin after an update, or trigger conditionally based on time, logged-in accounts, or network locations.

Not every extension with extensive permissions is malware. A tab manager may need permission to read tab information; a password manager may need to interact with login forms; an ad blocker may need permission to observe or filter network requests. Risk arises when permissions and behaviors do not match stated functionality, data is transmitted somewhere without valid justification, or the extension covertly alters user experiences and decisions.

An extension can become malicious in several ways:

- A developer intentionally publishes a product that harvests data, hijacks search, or injects ads.
- A developer account is compromised, and attackers push a malicious update.
- A legitimate extension is sold or transferred, and the new owner changes how data is handled.
- Dependencies, build tools, or release pipelines are compromised.
- An extension spoofs the brand, name, and icon of a popular product to deceive users.
- An initially useful extension gradually expands data collection without clear explanation.

Therefore, evaluating an extension requires examining publisher identity, permissions, source code or observed behavior, update history, and data flows.

## 2. Why Do Extensions Hold Special Privileges?

An extension runs inside a browser-managed environment. It can contain multiple components with different privileges and contexts:

- **Content scripts** run on permitted pages matching rules in the manifest. They usually run in a dedicated isolated world, yet still see and manipulate the page's DOM.
- **Background scripts or extension service workers** handle events, manage state, and call extension APIs. In Chrome Manifest V3, the background is typically a service worker that can stop when idle and restart on events.
- **Popups, options pages, and extension pages** are interfaces provided by the extension. They can use extension APIs per declared permissions.
- **Web-accessible resources** are files explicitly exposed by the extension for web pages to load under declared rules. Unnecessary private data or internal code should not be placed here.
- **Native messaging hosts** are programs installed on the machine that the extension can communicate with if configured by the user or administrator. The native program's capabilities depend on the program itself and can reach beyond the browser.

Extensions do not automatically have full privileges on every page. Actual capabilities depend on the manifest, user-granted permissions, site access configuration, browser APIs, and the execution context of the code. However, when granted appropriate permissions, an extension operates in a highly sensitive position: between the user and the web applications they trust.

### 2.1. Isolated World Does Not Mean DOM Isolation

Content scripts usually have a separate JavaScript global scope and do not directly share JavaScript variables with page code. This mechanism helps limit websites from reading or modifying internal extension variables.

However, the DOM remains a shared surface. A content script can read or modify elements displayed by the page, observe forms, add buttons, rewrite links, or monitor interaction events. The web page can also alter the DOM to influence data read by the content script.

Consequently:

- The isolated world partially isolates the JavaScript environment; it does not hide DOM content.
- Data obtained from the DOM must never be considered trustworthy.
- Never pass strings extracted from pages into `innerHTML` or execution sinks.
- Do not send sensitive data from content scripts to the background unless the feature genuinely requires it.
- Never let a message from a content script arbitrarily instruct the background to call privileged APIs.

### 2.2. Extension Permissions and Origin Boundaries

The Same-Origin Policy continues to protect websites according to browser rules, but extensions can be granted APIs or host permissions allowing certain actions beyond what ordinary page JavaScript can perform. These are conditional privileges, not a wholesale removal of the Same-Origin Policy.

For example, a content script permitted to run on `https://portal.example` can read that page's DOM. An extension with the `cookies` permission and appropriate host permissions can query cookies for granted hosts through extension APIs. An extension with `scripting` and host access or `activeTab` can inject scripts into tabs within allowed scopes.

Do not assume an extension can read every cookie or all data across every website. Inspect exact permissions, specific hosts, grant timing, and the actual APIs used.

### 2.3. Extensions vs. Web Application Defenses

A malicious extension is an actor executing inside the browser with permissions the user has granted. Website defenses remain essential, though each has a distinct scope:

| Mechanism | Primary Protection | Limitation Against a Privileged Extension |
|---|---|---|
| CORS | Controls whether JavaScript from one origin can read responses from another origin | Extensions with host permissions and privileged contexts can make requests per browser permission rules; CORS is not user authentication |
| CSRF tokens and SameSite cookies | Reduces ability of external websites to forge unwanted authenticated requests | An extension active on a granted page can interact with the DOM and user flows; server-side CSRF checks must still remain |
| CSP and Trusted Types | Restricts script sources and prevents untrusted data from entering dangerous DOM sinks | Does not revoke extension permissions and does not hide DOM content from permitted content scripts |
| `frame-ancestors` or `X-Frame-Options` | Prevents websites from being embedded in frames per policy | Does not stop a permitted extension from modifying an open page's DOM or adding UI overlays |
| Security headers | Hardens how browsers handle content, referrers, and certain page capabilities | Does not replace control over extension installation, permissions, and lifecycle |

**CORS is not a trust barrier against extensions.** CORS primarily determines whether page JavaScript may read cross-origin responses. Extension service workers or backgrounds with appropriate host permissions can call endpoints per the extension permission model; content scripts may be subject to page-context network rules depending on browser and API. Thus, never use CORS in place of server-side authentication, authorization, and validation.

**CSRF must still be defended on the server.** Extensions can interact with open websites, read anti-CSRF tokens placed in the DOM if visible to the page, or trigger actions within their privilege scope. Servers still need to validate session-bound tokens, check `Origin` or `Referer` where appropriate, configure `SameSite` cookies, and require extra confirmation for high-risk actions. CORS alone is not an anti-CSRF defense.

**XSS and extensions are distinct vectors affecting the DOM.** Web applications need output encoding, safe DOM APIs, CSP, and Trusted Types to mitigate XSS. These measures protect against web-content script injection, yet they do not conceal the DOM from content scripts granted access. Operations teams must still govern installed extensions and trusted publishers.

**Clickjacking defenses do not block all fake UI.** CSP `frame-ancestors` or `X-Frame-Options` prevents unauthorized framing. An extension with DOM access can still inject overlays, fake buttons, or spoofed alerts directly on an open tab. Users and organizations must control extensions alongside hardening websites.

When investigating, treat security headers as one protection layer for web applications, and extension permissions as a separate capability layer granted by the browser. No single header replaces restricting extensions by ID, publisher, permissions, and website scope.

## 3. Threat Model and Lifecycle of Malicious Extensions

### 3.1. Assets That Can Be Affected

An extension with overly broad permissions or malicious logic can target:

| Asset | Example Impact |
|---|---|
| Page data | Reading email contents, documents, customer records, or form data |
| Credentials | Harvesting data users enter into login forms or payment pages |
| Login sessions | Abusing cookie privileges or accessible session data |
| Browsing history | Profiling interests, searches, and user activity |
| Tabs and navigation | Tracking URLs, altering home pages, changing search engines, or redirecting |
| Clipboard | Reading copied data if permitted by corresponding permissions and APIs |
| Downloads | Monitoring, altering, or triggering downloads within API limits |
| Network requests | Observing or modifying requests per granted permissions |
| Local device | Communicating with installed native programs via native messaging |
| Workflows | Injecting spoofed UI, fake buttons, or misleading content |

An extension does not need to steal raw passwords to cause damage. Harvesting internal URLs, document contents, customer information, displayed verification codes, or poorly stored tokens can also lead to data breaches and account takeover.

### 3.2. Common Attack Stages

~~~mermaid
flowchart TD
    A["Developer or supply chain compromised"] --> B["Extension published"]
    B --> C["User installs and grants permissions"]
    C --> D["Content script and background operate"]
    D --> E["Read or modify DOM"]
    D --> F["Call granted APIs"]
    E --> G["Harvest or alter data"]
    F --> G
    G --> H["Exfiltrate data or manipulate page"]
    H --> I["Persist via updates or configuration"]
~~~

This is a generalized model. Not every malicious extension executes all stages. Some only hijack search engines; others monitor only a group of websites; some wait for an update or server configuration before activating.

### 3.3. Types of Malicious Behavior

**Page data harvesting.** The extension reads DOM content, form fields, account info, or documents opened by the user. Data may be filtered by keywords, domain, or page type before exfiltration.

**Credential and session theft.** The extension monitors login forms, autofilled data, or cookies within its granted permissions. The `HttpOnly` attribute prevents ordinary page JavaScript from reading cookies, but it is not an absolute shield against extensions holding `cookies` and matching host permissions.

**Content injection and user deception.** The extension swaps payment buttons, injects fake forms, replaces payout addresses, adds ads, or displays fake warnings. Because content appears inside familiar websites, users may struggle to distinguish it.

**Search and navigation hijacking.** The extension alters the new-tab page, default search engine, home page, or routes traffic through an intermediary service. Goals can include affiliate link monetization, query harvesting, or steering users to phishing sites.

**Behavioral tracking.** The extension logs URLs, visit timestamps, search queries, interactions, and environment details. Data may be used for advertising, profiling, or resale.

**Network request abuse.** Depending on APIs and permissions, the extension can observe request metadata, block requests, or modify requests via browser-supported mechanisms. Behavior can leak metadata, alter content, or route users through unintended endpoints.

**Fetching configuration and altering behavior.** Extensions can receive configuration data from a server to decide which domains to monitor, when to activate, or what content to display. In Chrome Manifest V3, policies forbid remotely hosted executable code; this rule does not eliminate the risk of malicious code already bundled in the extension or local logic controlled by remote data.

**Resource and device abuse.** The extension can generate abnormal network traffic, slow the browser, consume CPU, or communicate with native programs. Specific capabilities depend on granted permissions and installed local components.

## 4. Reading Permissions to Assess Risk

The manifest shows which permissions and website scopes an extension requests. This is the starting point of an assessment, not the final conclusion. Inspect `permissions`, `optional_permissions`, `host_permissions`, `optional_host_permissions`, `content_scripts`, `background`, `web_accessible_resources`, and related declarations.

### 4.1. Permissions Requiring Close Scrutiny

| Permission or Declaration | Related Capability | Review Question |
|---|---|---|
| `"&lt;all_urls&gt;"` in host permissions or match patterns | Expands operational scope across many websites | Why does a utility serving one website need access to all websites? |
| `tabs` | Reads tab metadata like URL or title within API limits | Does the feature need to know which pages the user has open? |
| `scripting` | Injects JavaScript or CSS into pages under permission conditions | Which pages does the extension modify, when, and why? |
| `cookies` | Queries or modifies cookies for granted hosts | Is there a clear reason to manipulate cookies? |
| `history` | Accesses browsing history via corresponding APIs | Does the feature genuinely require browsing history? |
| `webRequest` | Observes network request info per browser limits and permissions | Which requests must the extension observe? Is it collecting excess data? |
| `declarativeNetRequest` | Applies declarative rules to block or alter requests | Do the rules match the feature and have clear justification? |
| `downloads` | Monitors and controls downloads within API limits | Does it need to manage downloads or merely display info? |
| `clipboardRead` | Reads clipboard via granted API | Is the user clearly notified when clipboard data is read? |
| `nativeMessaging` | Exchanges data with an installed native program | What is the native program, who installed it, and what OS privileges does it hold? |
| `debugger` | Uses debugging protocol to control or observe tabs | Why would a routine utility need such broad privileges? |
| `management` | Queries or manages other extensions via supported APIs | Is there an explicit administrative feature expected by users? |
| `storage` | Stores extension data | What kind of data does the extension store—does it include tokens or PII? |

Key points to get right:

- The `tabs` permission does not automatically grant permission to read the full DOM of every page. Reading page content depends on content scripts, host permissions, `scripting`, or other temporary grants.
- `storage` is the extension's storage API; it does not automatically grant access to read a website's `localStorage`. However, the extension can store sensitive data it collected itself.
- `activeTab` usually grants temporary access to a tab after an explicit user action. Scope and duration depend on the browser and API.
- `host_permissions` limits which hosts the extension can access using APIs requiring host access. `content_scripts.matches` specifies pages into which content scripts are automatically injected.
- `optional_permissions` and `optional_host_permissions` allow requesting additional permissions at runtime. Therefore, inspecting the manifest at install time may not reflect all permissions requested later.
- Permission names and implementations can differ among Chrome, Edge, Firefox, and WebExtensions-compatible browsers. Always check documentation for the browser in use.

### 4.2. Evaluating Permissions Against Functionality

Place every permission alongside a specific feature. Example:

| Stated Functionality | Reasonable Permissions | Red Flags Requiring Explanation |
|---|---|---|
| Only recolors UI on a single website | Host permission restricted to that site; permissions needed for content script | Accessing all websites, reading history, or clipboard |
| Filter-based ad blocking | Request-filtering permissions matching browser APIs | Reading login form contents or full browsing history |
| Tab management | `tabs` or equivalent browser permission | Reading cookies and injecting scripts into every page |
| Form autofill | Restricted host permissions, needed storage permissions | Sending full page contents to undisclosed servers |
| Syncing settings | `storage` and documented service connections | Sending unrelated URLs, page contents, or clipboard data |
| Supporting internal apps | Host permissions restricted to internal domains | Internet-wide access without justification |

Broad permissions can have valid reasons, but developers must justify them. If a feature can work with narrower permissions, prefer narrower ones and request additional permissions only when needed.

### 4.3. Sample Manifest for Analysis

The manifest below intentionally declares a broad scope. It illustrates an inspection surface, not standalone proof that an extension is malware.

~~~json
{
  "manifest_version": 3,
  "name": "Example needing careful review",
  "version": "1.0.0",
  "permissions": [
    "tabs",
    "scripting",
    "storage"
  ],
  "host_permissions": [
    "<all_urls>"
  ],
  "background": {
    "service_worker": "background.js"
  },
  "content_scripts": [
    {
      "matches": ["<all_urls>"],
      "js": ["content.js"],
      "run_at": "document_idle"
    }
  ]
}
~~~

When encountering a similar manifest, answer:

1. What problem does the product claim to solve?
2. Why does it need to run a content script on every website?
3. Can `"<all_urls>"` be replaced with a narrower list of domains?
4. Do `tabs` and `scripting` serve the described functionality?
5. What data is read, stored, and sent externally?
6. Can users enable access per website or only upon clicking a button?
7. Does the privacy policy clearly state purposes, retention periods, and data recipients?

Never conclude based solely on permission count. Cross-reference permissions with source code, UI, documentation, network behavior, and release history.

## 5. Indicators of a Suspicious Extension

No single indicator suffices to conclude an extension is malicious. Combine multiple pieces of evidence and weigh legitimate product functionality.

### 5.1. Origin and Publishing Indicators

- Name, icon, or description mimics a well-known product under a different publisher.
- Publisher lacks a credible website, documentation, privacy policy, or support channel.
- Install counts, reviews, or activity history are inconsistent with product claims.
- Unusual changes in extension name or publisher.
- New updates request broader permissions without explaining new features.
- A long-dormant extension suddenly ships a release with major changes.
- Documentation describes a simple feature while permissions show broad access capabilities.

Store reviews and install counts are reference signals only. They can be manipulated, do not prove source code is safe, and do not replace permission audits.

### 5.2. Browser Behavior Indicators

- Default search engine, home page, or new-tab page changes unexpectedly.
- Web pages show ads, banners, buttons, or forms that were not there previously.
- Links are rewritten or redirected through unfamiliar domains.
- The browser opens new tabs or downloads files without corresponding user actions.
- A website works normally only after disabling the extension.
- The extension re-enables itself, cannot be removed, or is reinstalled by administrative policy.
- Browser slowdown, abnormal CPU, or network traffic spikes after installing a utility.
- Users receive login, authentication, or transaction alerts they did not initiate.

These symptoms can also stem from other software, browser settings, account sync, or website bugs. Isolate the relevant extension by comparing behavior with the extension enabled vs. disabled in a test browser profile or safe environment.

### 5.3. Source Code and Data-Flow Indicators

When authorized to inspect source code or an extension package, watch for:

- Content scripts declared for far more websites than the feature requires.
- Code reading form fields, page contents, or clipboard data in bulk without clear reason.
- Messages from content scripts treated by the background as trusted commands without verifying command type and sender.
- Page data sent to domains absent from documentation or privacy policies.
- URLs, queries, page content, or account details appended to query strings or network payloads.
- Multiple layers of encryption, obfuscation, or unexplained remote configuration loading. Obfuscation is not automatically malicious, but warrants closer inspection.
- Code altering search engines, home pages, proxies, or website contents outside stated functionality.
- Extensions storing sensitive data long-term or syncing data beyond needs.
- Web-accessible resources exposing unneeded data.
- `nativeMessaging` used without explaining the native program.

Finding `fetch`, `WebSocket`, `XMLHttpRequest`, `chrome.cookies`, or `chrome.scripting` is insufficient to conclude malware exists. These APIs have many legitimate uses. The critical questions are what data is processed, by whom, under what privileges, where it is sent, and why.

## 6. Procedure for Inspecting an Extension

### 6.1. Step 1: Record Identity

Open the browser's extension management page:

- Chrome: `chrome://extensions`
- Microsoft Edge: `edge://extensions`
- Firefox: `about:addons`

Enable developer mode if needed to view IDs or technical details. Record:

- Extension name and ID.
- Publisher.
- Current version.
- Install timestamp or when the user noticed anomalies.
- Installation source and associated browser profile.
- Enabled/disabled status, permissions, and site access.
- Whether the extension was installed via organization policy.

Do not publicly share screenshots containing internal URLs, emails, customer names, or account data. When submitting evidence to the security team, use organization-approved channels.

### 6.2. Step 2: Map Functionality to Permissions

Read the store listing, documentation, privacy policy, and permissions on the extension details page. Group permissions into three categories:

- **Essential:** directly serves core functionality.
- **Potentially needed:** needed only in certain flows or when the user actively enables a feature.
- **Unexplained:** has no clear link to stated functionality.

For unexplained permissions, seek justification in documentation or ask the developer. If no convincing answer exists, do not install or temporarily disable the extension per organization procedure.

### 6.3. Step 3: Check Browser Changes

Check default search engine, home page, new-tab page, notification permissions, proxy settings, and the extension list. See which extension may be controlling those settings. Some browsers display an indicator showing when a setting is managed by an extension.

Do not rely solely on the extension name in the UI. Verify the ID, as multiple extensions can use nearly identical names.

### 6.4. Step 4: Observe Network Behavior

If authorized for technical inspection:

1. Use a test profile or analysis machine; avoid testing on real accounts.
2. Open DevTools and observe Network while reproducing normal functionality.
3. Inspect destination domains, send timing, frequency, initiator, and data types in requests.
4. Look for requests generated when opening a website, typing data, or switching tabs.
5. Cross-reference endpoints against documentation and privacy policies.
6. Record suspicious requests with timestamps, redacted URLs, and extension version.

In Chrome, `chrome://extensions` may provide links to inspect the service worker or extension views while components are active. Firefox provides extension debugging tools at `about:debugging`. Names and visibility vary by browser version.

A request to a third-party domain is not inherently malicious. Analytics, syncing, or update services may require external connections. Inspect outbound data and the endpoint's purpose.

### 6.5. Step 5: Inspect Package and Source Code

If authorized and holding a trusted source copy:

- Verify the package belongs to the exact extension ID, publisher, and version.
- Compare against official releases or repositories.
- Read the manifest first, then trace entry points like content scripts, background service worker, and message listeners.
- Locate where DOM, form fields, cookies, clipboard, history, and tab info are read.
- Locate network calls, storage writes, URL modifications, or page content edits.
- Check dependencies and diffs across versions.

Do not download packages from unknown sources just to analyze them on a work machine. Never test-install suspected malicious extensions on profiles containing real data. If dynamic analysis is needed, use an isolated virtual machine or test environment with an evidence-collection procedure.

## 7. Defenses for Users

### 7.1. Before Installing

- Install only extensions with genuinely needed functionality.
- Check publisher name, website, privacy policy, and update history.
- Read permissions and site access; ask whether each permission relates to functionality.
- Scrutinize extensions requesting access to all websites, cookies, history, clipboard, debugger, or native messaging.
- Do not rely solely on install counts, verified badges, or reviews.
- Avoid installing extension files from websites, ads, forums, or unknown links.
- Do not install an extension merely because a web page demands it to view content or claim a reward.

### 7.2. While Using

- Limit site access to necessary websites; select "On click" when supported by functionality.
- Disable or remove extensions no longer in use.
- Check the extension management page after browser notices of permission changes or major updates.
- Use separate browser profiles for sensitive work if allowed by the organization.
- Do not grant native messaging, debugger, or clipboard permissions to utilities without clear justification.
- Keep browsers and operating systems updated.
- Enable multi-factor authentication and login alerts on important accounts.

Site access modes limit website activity scope, but do not remove all other extension permissions. Read the full permission list.

### 7.3. Protecting Accounts When Compromise Is Suspected

If an extension may have read login data or sessions:

- Use a clean device and browser profile to access accounts.
- Change passwords if credentials may have been harvested.
- Sign out active sessions or revoke active sessions from account management pages.
- Revoke tokens, API keys, or OAuth grants that may have been exposed.
- Enable or check MFA and review login history.
- Check email forwarding rules, trusted devices, recovery methods, and transaction activity.
- Contact the security team if work accounts, customer data, or internal systems may be affected.

Changing a password does not always invalidate all issued sessions or tokens. Revoke related sessions and credentials as supported by each service.

## 8. Controls for Organizations

Organizations often manage many devices, browser profiles, and policy-installed extensions. A malicious extension can create widespread risk if deployed centrally or if users share profiles between work and personal tasks.

Recommended controls:

**Approved extension catalog.** Record ID, name, publisher, version, functionality, business owner, approved permissions, and last review date.

**Installation policies.** Use browser administrative policies to allow only approved extensions, block disallowed extensions, or restrict installation sources. Policy names and configuration depend on browser and version.

**Change management.** Re-evaluate when an extension changes publisher, increases permissions, updates its privacy policy, or pushes functional changes.

**Data partitioning.** Restrict extensions on profiles used to access financial, administrative, customer-data, or production systems. Do not allow unneeded extensions for privileged accounts.

**Monitoring.** Track extension lists, IDs, versions, install sources, permissions, and policy changes across managed devices. Correlate with endpoint, DNS, proxy, EDR, or appropriate telemetry logs to detect anomalous endpoints.

**Exception process.** If a business unit needs a new extension, require stating functionality, accessed data, permissions, publisher, and usage duration. Approvals should specify an owner and re-review date.

**Centralized response.** Prepare ways to disable or block extensions by ID, identify affected devices, gather evidence, and notify data owners.

An allowlist must be reviewed periodically. A previously safe extension can still suffer a publisher account takeover or change after an update.

## 9. Guidance for Secure Extension Developers

Developers are responsible for minimizing required permissions, limiting data, and securing release pipelines. An extension with legitimate functionality can still create risk if permissions are overly broad or message handling lacks validation.

### 9.1. Apply the Principle of Least Privilege

- Declare only APIs needed for actual functionality.
- Restrict host permissions to specific domains.
- Use optional permissions when access is needed only for secondary features.
- Request permissions when the user activates the relevant feature, with a clear explanation.
- Prefer `activeTab` when tab access is needed only after an explicit user action and APIs support it.
- Do not declare `"<all_urls>"` merely to avoid designing permission scopes.
- Avoid `debugger`, `nativeMessaging`, `clipboardRead`, and `cookies` unless clearly required by the product.

Example requesting additional host permission after user action:

~~~javascript
const granted = await chrome.permissions.request({
  origins: ["https://portal.example.com/*"]
});

if (granted) {
  // Enable only the feature needing access to portal.example.com.
} else {
  // Explain which feature cannot operate yet.
}
~~~

Permission requests must be tied to an appropriate user gesture and follow browser rules. Do not repeatedly prompt when the user declines.

### 9.2. Validate Messages Between Content Scripts and Background

Content scripts handle data from pages, so the background must not treat every message as trustworthy. Limit message types, authenticate senders, validate data structures, and permit only necessary actions.

Illustrative example:

~~~javascript
const ALLOWED_MESSAGE_TYPES = new Set([
  "GET_FEATURE_STATUS"
]);

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (sender.id !== chrome.runtime.id) {
    return;
  }

  if (!message || !ALLOWED_MESSAGE_TYPES.has(message.type)) {
    return;
  }

  if (message.type === "GET_FEATURE_STATUS") {
    sendResponse({ enabled: true });
  }
});
~~~

This is a baseline check and does not replace specific context validation. For sensitive actions, check allowed tab, frame, URL or origin, data types and sizes, user state, and required permissions. Never build a generic message handler letting content scripts pass arbitrary API names or arguments for the background to execute.

If the extension supports messages from other extensions, restrict `externally_connectable` and verify senders against an allowlist. Never accept administrative commands merely because a message is structurally valid.

### 9.3. Handle DOM and Untrusted Data

- Treat page content, HTML attributes, URLs, and content script messages as untrusted data.
- Use `textContent` when only displaying plain text.
- Avoid `innerHTML` with data sourced from pages or servers.
- Check scheme and host before opening URLs.
- Never pass page data into `eval`, `Function`, executable template engines, or equivalent APIs.
- Limit what data types are sent back to the background.
- Never log form contents, tokens, or cookies to the console.

### 9.4. Protect Data and Connections

- Collect as little data as possible.
- Clearly state purpose, data types, recipients, and retention periods.
- Transmit data over HTTPS and validate endpoints.
- Do not embed shared service tokens or long-lived secret keys in extension code; distributed extension packages are not secret vaults.
- Do not store passwords or sensitive tokens in `storage.sync` or `storage.local` without proper protection design.
- Provide data deletion mechanisms and handle privacy requests.
- Enforce backend access controls by user, scope, and purpose.
- Do not treat data sent by an extension as trustworthy merely because it came from a known extension ID.

### 9.5. Protect Supply Chain and Releases

- Enable strong MFA on publisher accounts and source repository accounts.
- Limit who holds publishing and administrative permissions.
- Use lockfiles, controlled dependency versions, and library reviews.
- Scan dependencies and inspect unexpected changes in builds.
- Separate development, testing, and release environments.
- Build release packages from a controlled CI pipeline.
- Retain source code, commits, artifacts, approvers, and released versions.
- Monitor permissions and behavior post-release.
- Maintain a revocation or patch-release plan if an account, dependency, or package is compromised.

Chrome Manifest V3 restricts loading remotely hosted executable code and requires executable logic to reside within the extension package per applicable policies. Developers must verify current documentation for each store and browser. Complying with remote-code restrictions does not automatically prove an extension is safe; malicious code can still be bundled directly inside the artifact.

### 9.6. Extension Policies and Content Protection

- Use appropriate CSP for extension pages and do not relax policies just to run arbitrary code.
- Do not expose resources via `web_accessible_resources` unnecessarily.
- Restrict `externally_connectable` to websites that genuinely need to communicate.
- Use declared network rules within appropriate scopes and review changes.
- Scrutinize every path from page data to privileged APIs.
- Never allow a content script to ask the background to read cookies, history, or other data via an unvalidated message.

## 10. Responding When a Malicious Extension Is Detected

Response goals are to stop ongoing data collection, protect accounts, determine impact scope, and preserve necessary evidence.

### 10.1. For Individual Users

1. **Stop using the suspicious extension.** If evidence preservation is not needed, disable the extension on the management page. If the device belongs to an organization or an investigation is underway, contact IT/security before uninstalling.
2. **Record details.** Save ID, name, version, publisher, permissions, detection time, and appropriate screenshots. Redact URLs, emails, and private data.
3. **Remove the extension if instructed.** If the extension re-enables itself or cannot be uninstalled, check administrative policies and contact support.
4. **Protect accounts.** Use a clean device to change passwords, revoke sessions, revoke tokens, and check login activity.
5. **Review browser changes.** Restore altered search engine, home page, new-tab, and permissions.
6. **Inspect the device.** Run appropriate endpoint protection tools and check native programs if the extension used native messaging.
7. **Post-incident monitoring.** Check logins, transactions, email forwarding, and security alerts over an appropriate timeframe.

### 10.2. For Organizations

- Open an incident and assign an incident handler.
- Collect ID, version, artifact hash if available, device, browser profile, and install/update timestamps.
- Determine whether the extension was policy-installed or user-installed.
- Block or disable the extension by ID via administrative policy.
- Search for other devices running the same ID or version.
- Preserve endpoint, proxy, DNS, browser, and authentication logs per retention policies.
- Identify websites, accounts, data, and tokens that may have been accessed.
- Revoke affected sessions and credentials; coordinate with application owners to assess impact.
- Inspect native programs or system changes if indicators show the extension invoked local components.
- Notify data owners, legal, or privacy teams per organizational procedures.
- Monitor for clean updates and re-allow only after review.

Do not wipe logs or remove all traces before investigators identify data to retain. On personal devices, uninstalling is usually practical; on devices involved in a security incident, follow the organization's investigation sequence.

### 10.3. Scoping Impact

Use these questions to bound impact:

- Across how many devices and browser profiles was the extension installed?
- Which version exhibited suspicious behavior? When did that update start?
- Which domains was the extension permitted to access?
- Were privileged accounts or internal websites open during that time?
- What data could appear in the DOM or form fields?
- Did the extension hold `cookies`, `history`, `clipboardRead`, `webRequest`, `debugger`, or `nativeMessaging` permissions?
- Which external endpoints were contacted and what data was transmitted?
- Are there signs of settings changes, redirects, extra software installed, or unauthorized access?
- Do OAuth grants, API keys, login sessions, or other access keys need revocation?

Impact assessment must be evidence-based. Having permission to read a data type does not prove that data was exfiltrated; conversely, seeing no request during one inspection does not prove data was never sent.

## 11. Safe Inspection Practice

The following labs use illustrative manifests and a test environment. Never install untrusted extensions on real profiles, never enter real passwords, and never transmit personal data during testing.

### Lab 1: Extension Permission Inventory

**Objective:** Learn to locate ID, version, permissions, and site access.

**Steps:**

1. Open the browser's extension management page.
2. Select an extension approved by your organization or trusted personally.
3. Record ID, version, publisher, and permissions.
4. Open site access settings and identify domains the extension is allowed to access.
5. Compare permissions against stated functionality.
6. Note at least one essential permission and one permission needing further explanation.

**Expected Result:** An inventory table containing identity, functionality, permissions, website scope, and notes. Do not conclude an extension is malicious solely for having one broad permission.

### Lab 2: Sample Manifest Assessment

**Objective:** Analyze the permission surface without executing the extension.

Use the illustrative manifest in section 4.3 and fill out the table:

| Field | Value | Meaning | Risk to Verify |
|---|---|---|---|
| `manifest_version` | 3 | Manifest version | Not a safety indicator |
| `permissions` | `tabs`, `scripting`, `storage` | Requested extension APIs | Cross-check against functionality |
| `host_permissions` | `"&lt;all_urls&gt;"` | Broad host scope | Requires clear justification |
| `content_scripts.matches` | `"&lt;all_urls&gt;"` | Content script can run on all matching websites | Risk of wide-scale DOM read/edit |
| `background.service_worker` | `background.js` | Background event handler component | Check message handlers and network requests |

**Question:** If the extension only recolors the UI on one website, which fields must be narrowed? Which functionality can use temporary permissions instead of long-term host permissions?

### Lab 3: Observing Behavioral Changes

**Objective:** Distinguish website behavior from extension-caused behavior.

1. Choose a test website containing no real data.
2. Observe the page with the extension enabled.
3. Record changes to content, URLs, tabs, and network requests.
4. Disable the extension and reload the website.
5. Compare results and repeat in a clean test profile if needed.
6. Document reproduction conditions, timestamps, and extension version.

**Expected Result:** An extension enabled/disabled comparison table. Differences provide evidence for further investigation, not a final conclusion.

### Lab 4: Building a Risk Assessment Table

**Objective:** Make evidence-based decisions.

Score each factor as Low, Medium, High, or Unknown:

| Factor | Question |
|---|---|
| Identity | Are the publisher and ID verifiable? |
| Permissions | Do permissions match functionality? |
| Host scope | How many websites does the extension access? |
| Data | Does it collect sensitive data? |
| Network | Are endpoints and payloads explainable? |
| Updates | Are there abnormal permission or behavior changes? |
| Governance | Can it be controlled, disabled, and monitored? |

Conclude with one decision: approve, approve conditionally, request explanation, suspend, or block. Document evidence and the reviewer responsible for follow-up.

## 12. Common Misconceptions

**"Installed from an official store means guaranteed safe."** Stores have review processes and policy enforcement, yet malicious extensions, compromised publisher accounts, or problematic updates can still occur.

**"An extension with many installs is trustworthy."** Install counts and reviews do not prove source code, data flows, or current publisher integrity are safe.

**"The isolated world prevents extensions from reading website data."** The isolated world separates JavaScript environments, yet content scripts can still interact with the DOM within permitted scopes.

**"HttpOnly protects cookies against every extension."** `HttpOnly` mainly stops page JavaScript from reading cookies. Extensions with `cookies` and appropriate host permissions can use extension APIs to access cookies within granted scopes.

**"Having `tabs` permission means reading the full content of every tab."** `tabs` primarily relates to tab metadata; reading page content requires other permissions or mechanisms like content scripts, host permissions, `scripting`, or `activeTab`.

**"Manifest V3 eliminates malware."** MV3 changes architecture and restricts remotely hosted executable code in Chrome, yet malicious code can still reside inside the extension package or abuse granted APIs.

**"Seeing no suspicious requests means the extension is safe."** Behavior may trigger only on specific conditions, accounts, domains, times, or updates. A single observation does not prove safety.

**"Uninstalling the extension is enough."** If data or tokens were harvested, revoke sessions, rotate appropriate credentials, and inspect affected accounts, devices, and data.

**"Obfuscated code is definitely malware."** Some products optimize or protect source code via obfuscation. It is a signal to investigate further, not a standalone conclusion.

## 13. Assessment and Operations Checklist

### Before Approval

- [ ] Verify exact extension ID, publisher, and distribution source.
- [ ] Understand core functionality and data the extension needs to access.
- [ ] Map every permission to functionality.
- [ ] Inspect host permissions and content script match patterns.
- [ ] Evaluate sensitive permissions such as `cookies`, `history`, `clipboard`, `debugger`, and `nativeMessaging`.
- [ ] Read the privacy policy and service endpoints.
- [ ] Assign a business owner and re-review schedule.
- [ ] Test in an appropriate profile or device before broad rollout.

### During Operations

- [ ] Monitor ID, version, permissions, and publisher changes.
- [ ] Re-review upon major updates or new permission requests.
- [ ] Restrict site access as needed.
- [ ] Remove or disable unneeded extensions.
- [ ] Monitor changes to search engine, home page, new-tab, and proxy.
- [ ] Inspect network endpoints when anomalies appear.
- [ ] Maintain an allowlist and exception process.

### During an Incident

- [ ] Record ID, version, timestamps, and affected devices.
- [ ] Disable or block the extension per appropriate procedures.
- [ ] Scope affected devices, profiles, and accounts.
- [ ] Preserve logs and artifacts needed for investigation.
- [ ] Revoke potentially exposed sessions, tokens, and keys.
- [ ] Inspect account activity and browser modifications.
- [ ] Notify data owners and responsible teams.
- [ ] Monitor post-remediation and re-allow only after evaluation.

## 14. Self-Check Questions

### Question 1

An extension recolors the UI of one website yet declares `"&lt;all_urls&gt;"` in host permissions. What is the most appropriate conclusion?

A. Definitely malware.  
B. Permissions are broader than described functionality and must be explained or narrowed.  
C. This permission creates no risk because the extension runs in the browser.  
D. Just check the install count to decide.

**Answer: B.** Broad permissions are a signal requiring evaluation. Inspect functionality, code, and data flows before concluding.

### Question 2

What does the content script isolated world protect?

A. Hides the entire DOM from the extension.  
B. Partially separates the content script's JavaScript environment from page JavaScript.  
C. Prevents content scripts from reading any form fields.  
D. Automatically encrypts data sent by content scripts.

**Answer: B.** The DOM remains a shared surface, so content scripts can read or modify page content within granted scopes.

### Question 3

Does the `tabs` permission mean an extension can read the full content of every page?

A. Yes, in all browsers.  
B. No; reading page content also depends on content scripts, host permissions, `scripting`, or other permissions.  
C. Yes, but only in incognito mode.  
D. No, because this permission is only for changing the icon.

**Answer: B.** Distinguish tab metadata from page content access privileges.

### Question 4

Why does `HttpOnly` not protect cookies against all extensions?

A. Because `HttpOnly` applies only when websites use HTTP.  
B. Because extensions with `cookies` and appropriate host permissions can access cookies via extension APIs.  
C. Because all content scripts run in the same origin as the background.  
D. Because browsers do not support the `HttpOnly` attribute.

**Answer: B.** `HttpOnly` protects against normal page JavaScript, not against the extension permission model.

### Question 5

An update requests permission to access browsing history without explaining any new feature. What should be done?

A. Accept because the extension was already installed.  
B. Delete logs to avoid warnings.  
C. Pause or request explanation, then re-evaluate permissions and changes.  
D. Check only the extension icon.

**Answer: C.** New permissions are changes requiring review, especially when permissions do not align with functionality.

### Question 6

Which indicator is most valuable when investigating outbound data transmission by an extension?

A. Only the presence of `fetch` in source code.  
B. Endpoint, timing, initiator, payload, and relation to data the extension accesses.  
C. Icon color.  
D. Number of files in the extension package.

**Answer: B.** Network APIs can be used legitimately; analyze data flows and purpose.

### Question 7

Chrome Manifest V3 restricts remotely executed code. What does that mean?

A. MV3 extensions cannot be malicious.  
B. All server data is prohibited.  
C. Executable code must obey packaging policies; malicious code can still reside inside the package or abuse granted logic.  
D. Extensions cannot connect to the Internet.

**Answer: C.** Remote code restrictions reduce one risk class, not prove extension logic is safe.

### Question 8

An organization discovers the same suspicious extension on multiple machines. Which action should be prioritized?

A. Ask each user individually to find and uninstall it themselves.  
B. Identify the ID and scope of impact, use administrative policy to block or disable it, and preserve needed evidence.  
C. Wipe all browser profiles immediately.  
D. Change only administrator passwords.

**Answer: B.** Centralized handling controls scope, preserves evidence, and coordinates credential revocation.

### Question 9

Why should the background not execute every command received from a content script?

A. Content scripts always belong to another process.  
B. Page content and messages can be influenced by websites; the background may hold higher privileges so it must validate sender, command type, and data.  
C. Message APIs are only for popup UI.  
D. The background cannot receive JSON data.

**Answer: B.** Message validation prevents turning content scripts into an arbitrary path to privileged APIs.

### Question 10

A user suspects an extension harvested session tokens. Is changing the password enough?

A. Always enough.  
B. Nothing needed if the extension was uninstalled.  
C. Evaluate and revoke affected sessions or tokens; changing the password can be part of remediation.  
D. Just clear browsing history.

**Answer: C.** Active tokens and sessions can persist independently of passwords.

### Question 11

An extension uses native messaging. What else must be verified?

A. Only the install count.  
B. Name, installation source, privileges, and behavior of the native program the extension communicates with.  
C. Only UI colors.  
D. No verification needed because native messaging is an official API.

**Answer: B.** Native hosts can execute local actions; the entire communication chain must be evaluated.

### Question 12

What does observing no abnormal requests during a single inspection prove?

A. The extension is definitely safe.  
B. The extension has no data access permissions.  
C. Only that during that inspection no abnormal requests were observed.  
D. The extension cannot function after an update.

**Answer: C.** Behavior can depend on conditions and timing; conclusions require multiple sources of evidence.

## 15. Key Terms to Remember

| Term | Meaning |
|---|---|
| Extension | Add-on extending functionality for a browser |
| Manifest | File declaring extension metadata, permissions, and components |
| Content script | Code running on permitted pages to interact with the DOM |
| Isolated world | Dedicated JavaScript environment of a content script |
| Background service worker | Event-handling background component in Chrome's Manifest V3 architecture |
| Host permission | Permission to access one or more websites per match patterns |
| Optional permission | Additional permission requested at runtime when needed |
| `activeTab` | Temporary access permission to a tab after user action per browser rules |
| Native messaging | Mechanism for communication between an extension and a native program on the device |
| Supply chain | Chain of tools, libraries, accounts, and processes creating/releasing software |
| Exfiltration | Unauthorized transfer of data out of an environment or organization |
| Least privilege | Granting only the minimum permissions needed for functionality |
| Artifact | Software package produced from a build and release process |
| Incident response | Process of detecting, containing, handling, and recovering after an incident |

## References

- Chrome for Developers — [Stay secure](https://developer.chrome.com/docs/extensions/develop/security-privacy/stay-secure): extension security guidance and risk-reduction practices.
- Chrome for Developers — [Declare permissions](https://developer.chrome.com/docs/extensions/develop/concepts/declare-permissions): declaring permissions, host permissions, and optional permissions.
- Chrome for Developers — [Content scripts](https://developer.chrome.com/docs/extensions/develop/concepts/content-scripts): how content scripts operate and interact with pages.
- Chrome for Developers — [Extension service workers](https://developer.chrome.com/docs/extensions/develop/concepts/service-workers): service worker lifecycle and event-handling model.
- Chrome for Developers — [Migrate to a service worker](https://developer.chrome.com/docs/extensions/develop/migrate/to-service-workers): background architecture differences in Manifest V3.
- Chrome for Developers — [Deal with remote hosted code violations](https://developer.chrome.com/docs/extensions/develop/migrate/remote-hosted-code): remote executable code restrictions in Manifest V3.
- Chrome Web Store — [Program policies](https://developer.chrome.com/docs/webstore/program-policies): policy requirements for extensions published on the Chrome Web Store.
- MDN Web Docs — [Permissions](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/manifest.json/permissions): description of WebExtensions permissions and implementation differences.
- MDN Web Docs — [Content scripts](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/Content_scripts): runtime environment and limits of content scripts.
- MITRE ATT&CK — [Browser Extensions (T1176)](https://attack.mitre.org/techniques/T1176/): description of adversary techniques abusing extensions to maintain or expand access.

APIs, permission names, and store policies can change by browser and version. When implementing or investigating in practice, consult the official documentation corresponding to the browser in use.
