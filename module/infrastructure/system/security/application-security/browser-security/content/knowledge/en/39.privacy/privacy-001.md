# Browser privacy

> **Chapter:** Privacy  
> **Topic:** Browser privacy  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyze the security boundaries between the browser, origin, cookie, and web application to understand the Same-Origin Policy, CORS, and isolation mechanisms. Practice defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

## Learning Objectives

After this lesson, you will be able to:

1. Identify the types of data a browser and website can collect during a browsing session.
2. Explain tracking via cookies, storage, URL decoration, referrer, and browser fingerprinting.
3. Distinguish first-party context, third-party context, origin, site, and storage partition.
4. Assess the privacy impact of cookies, `localStorage`, IndexedDB, Cache Storage, and Service Workers.
5. Understand the limitations of private browsing, VPNs, tracking protection, and opt-out signals.
6. Configure appropriate privacy headers, cookie attributes, and Permissions Policy.
7. Design permission prompts, storage, and analytics following the principle of data minimization.
8. Inspect the browser information surface that a page can observe without sending data externally.

## 1. What is browser privacy?

Browser privacy is the ability to control data that is generated, stored, shared, and observed while a user visits websites. This data can help a website maintain login state, remember preferences, or provide functionality; at the same time, it can be used to track behavior, link multiple browsing sessions, or infer device characteristics.

A website typically sees many more signals than the content a user actively inputs. For example: IP address on the server side, request timing, URL and referrer, cookies sent by the browser, screen dimensions, language, timezone, API capabilities, and permission states. Some signals only appear when the user grants permission or when the page invokes the corresponding API.

Privacy is not merely anonymity. Users may want to stay signed in to an account without being tracked across other websites; want to allow the camera during a call without allowing the website to use the microphone; or want to clear the history and data of one site without deleting data for other sites.

### 1.1. Participating parties

| Party | Data that can be observed or processed |
|---|---|
| First-party website | Requests, site cookies, user-entered data, in-page interactions, and permitted storage |
| Third-party script | Data that scripts running in the page are allowed to read, along with requests they initiate |
| Third-party embedded service | Requests from iframes, pixels, fonts, videos, or widgets; cookies and storage depend on browser policy |
| Browser | Cookies, storage, permissions, history, cache, site isolation, and tracking protection mechanisms |
| Network/ISP | Connection metadata such as destination IP, timing, and data volume; HTTPS content is encrypted in transit |
| Website server/CDN | Source IP seen at the connection endpoint, headers, URLs, request timing, and data sent to the server |
| Extensions or software on the device | Can observe or modify content depending on granted permissions and device-level control |

Not every party sees the same data. The Same-Origin Policy restricts scripts from reading data across origins; cookie policies and storage partitioning restrict certain cross-site state; HTTPS protects content in transit but does not conceal all network metadata.

### 1.2. Origin, site, and third-party context

An origin is defined by scheme, hostname, and port. Site is a broader concept used in mechanisms such as `SameSite` cookies; modern browsers typically determine a schemeful site based on scheme and registrable domain. Therefore, two subdomains can have different origins yet belong to the same site.

Examples:

| URL A | URL B | Same origin? | Same site? |
|---|---|---:|---:|
| https://shop.example.test | https://shop.example.test/cart | Yes | Yes |
| https://shop.example.test | https://api.example.test | No | Usually yes |
| https://shop.example.test | https://shop.example.net | No | No |
| https://shop.example.test | http://shop.example.test | No | No in the schemeful-site model |

First-party and third-party depend on the top-level site context. An analytics service embedded across multiple websites may operate in a third-party context; when the user visits that service's domain directly, it becomes a top-level/first-party context.

Do not infer that two URLs on the same site can read each other's storage. The Same-Origin Policy is still based on origin, whereas cookies and certain privacy policies use the site concept.

## 2. Data a browser can expose

### 2.1. Request metadata

Each request to a server can carry:

- Source IP seen by the server or reverse proxy.
- Request timing, frequency, size, and ordering.
- Method, path, query string, and certain request headers.
- Cookies matching the domain, path, `SameSite`, `Secure`, and browser conditions.
- `User-Agent` or User-Agent Client Hints if sent by the browser.
- Referrer according to the `Referrer-Policy`.

HTTPS encrypts the path, query, headers, and body between the browser and the TLS termination point; however, DNS lookups, destination IP address, connection timing, and connection size can still leak partial metadata depending on infrastructure and protocol. A CDN or reverse proxy terminating TLS can inspect the full request.

### 2.2. JavaScript-observable surface

Scripts inside a page can observe attributes such as:

```js
const browserSurface = {
  language: navigator.language,
  languages: navigator.languages,
  platform: navigator.platform,
  userAgent: navigator.userAgent,
  hardwareConcurrency: navigator.hardwareConcurrency,
  deviceMemory: navigator.deviceMemory,
  screen: {
    width: screen.width,
    height: screen.height,
    colorDepth: screen.colorDepth,
  },
  timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
};

console.table(browserSurface);
```

This is an example of the observable surface, not a list of properties that always exist or are always accurate. Browsers may reduce granularity, return standardized values, omit properties, or alter them based on privacy mode. Do not use these values as unique identifiers or for access-control decisions.

Some APIs such as geolocation, camera, microphone, clipboard, or notifications require permissions, user activation, or secure context conditions. The presence of an API on the `navigator` object does not mean the website has been granted permission to use it.

## 3. Tracking via cookies and third-party requests

Cookies are designed to help websites maintain state such as sessions, preferences, and authentication. Tracking can leverage first-party or third-party cookies to link requests across multiple visits.

### 3.1. First-party cookies

First-party cookies are set in the context of the website the user is currently visiting. They can be used for login sessions, shopping carts, or language preferences. Cookies can still track behavior within that same site across multiple pages and multiple sessions.

Important attributes:

| Attribute | Effect |
|---|---|
| Secure | Only sends the cookie over an appropriate secure channel such as HTTPS |
| HttpOnly | Prevents JavaScript from reading the cookie via `document.cookie` |
| SameSite=Strict/Lax/None | Controls when the cookie is sent in same-site/cross-site contexts |
| Domain | Specifies the host or domain receiving the cookie; avoid broadening unless necessary |
| Path | Limits the path for which the browser sends the cookie; not a strong security boundary |
| Max-Age / Expires | Limits the lifetime |
| Partitioned | Requests that the cookie be partitioned by top-level site in browsers supporting CHIPS |

For sensitive session cookies, host-only cookies with `Secure`, `HttpOnly`, and an appropriate `SameSite` attribute are generally preferred. The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` in supporting browsers; it helps mitigate the risk of cookies being set from a subdomain.

### 3.2. Third-party cookies

Third-party cookies are sent in requests when the cookie domain differs from the open top-level site. A tracking service can use the same identifier across multiple websites if the browser permits it and the cookie policy conditions are satisfied.

Modern browsers deploy multiple measures to restrict third-party tracking: blocking third-party cookies, partitioning storage/cookies, limiting lifetimes, or requiring user interaction. Exact behavior varies by browser, version, settings, privacy mode, and compatibility exceptions. Do not assume third-party cookies always work or are completely blocked on every device.

If an integration depends on third-party cookies, test it on target browsers and prepare an intentional fallback flow. Do not work around blocked cookies by silently switching to fingerprinting.

### 3.3. Partitioned cookies and CHIPS

CHIPS (Cookies Having Independent Partitioned State) allows cookies marked `Partitioned` to be stored separately by top-level site. An embedded service can maintain state within each website embedding it without sharing a single global cross-site cookie.

Illustrative example:

```http
Set-Cookie: widget_session=opaque-value; Secure; HttpOnly; SameSite=None; Partitioned; Path=/
```

Partitioned cookies require `Secure` and typically use `SameSite=None` to be sent in an embedded cross-site context. Browser support and implementation details must be verified. Partitioning reduces the ability to link users across multiple top-level sites, but does not by itself make a widget trustworthy or replace authorization.

### 3.4. Redirect tracking and link decoration

Websites may attach campaign codes or click identifiers to URLs, such as ad parameters, referral codes, or link IDs. When a user passes through multiple redirects, those parameters can be forwarded and appear in logs, analytics, or referrers.

Risk mitigation measures:

- Keep only necessary parameters and strip them once attribution is complete.
- Do not place email addresses, phone numbers, session IDs, or sensitive data in URLs.
- Do not forward the entire query string to external domains.
- Use an allowlist for redirect destinations.
- Redact identifiers from logs and analytics when retention is unnecessary.

## 4. Browser fingerprinting

Fingerprinting is a technique that combines multiple device and browser attributes to generate a signal capable of distinguishing one browser from many others. It can operate without storing long-lived cookies.

Signals that may be combined:

- User-Agent, platform, and browser feature support.
- Language, locale, and timezone.
- Screen size, color depth, and device scale.
- Hardware concurrency and memory hints.
- Canvas, WebGL, audio rendering, and font lists.
- Differences in APIs, timing, and how the browser renders content.

A single attribute rarely identifies a user well on its own. Combining multiple attributes can make the fingerprint more distinctive; those values can change after updates, installing fonts, changing monitors, using remote desktop, or enabling privacy protections.

### 4.1. A fingerprint is not an immutable identifier

Fingerprints can change across browser versions or devices. Browsers may reduce entropy by standardizing User-Agent strings, restricting Client Hints, reducing API precision, adding noise, or requiring permissions. Some defenses make many users share more similar fingerprints, reducing distinguishability.

Do not use fingerprints to replace authentication, session cookies, or controlled risk signals. If used for fraud prevention, evaluate accuracy, false positives, retention periods, processing purposes, and user impact.

### 4.2. Canvas, WebGL, and font enumeration

Canvas or WebGL can produce different outputs depending on the OS, GPU, driver, fonts, and browser. Font enumeration or text measurement can also contribute to a fingerprint. Browsers may restrict certain APIs, standardize output, or reduce direct access.

Websites should not run covert fingerprinting simply because APIs are available. If there is a fraud-prevention requirement, use minimal signals, be transparent about the purpose, limit retention time, and provide a review mechanism when decisions affect user accounts.

### 4.3. User-Agent and Client Hints

Traditional User-Agent strings can expose browser and platform information, but are increasingly reduced in granularity to limit fingerprinting. User-Agent Client Hints provide certain information through a structured mechanism; high-entropy hints may require a server request and browser policy permission.

Do not parse the User-Agent string to infer identity or make security decisions. Use feature detection and check API capabilities directly; if Client Hints are needed for compatibility, request only the fields genuinely required.

## 5. Storage, partitioning, and persistent browser data

Websites can store data in multiple locations. Deleting cookies does not necessarily delete `localStorage`, IndexedDB, Cache Storage, or Service Worker registrations. A privacy review must inventory all storage locations and their lifecycles.

| Mechanism | Typically stored data | Scope and notes |
|---|---|---|
| Cookie | Session ID, preferences, feature flags | Automatically sent by the browser per domain/path/SameSite; may be restricted or partitioned |
| localStorage | Preferences, application state, client data | Per origin; readable by same-origin JavaScript; typically persists across sessions |
| sessionStorage | Temporary per-tab state | Per origin and browsing context; typically cleared when the tab closes |
| IndexedDB | Structured data, offline data | Per origin; can persist long-term and occupy large storage |
| Cache Storage | Requests/responses stored by app or Service Worker | Per origin/storage bucket and browser policy; may retain stale content |
| Service Worker registration | Worker script and scope | Can continue controlling clients in scope until unregistered or clients leave |
| HTTP cache | Cacheable responses | Managed by the browser per HTTP caching rules; distinct from Cache Storage |

### 5.1. Storage partitioning

Browsers can partition storage for embedded third parties by top-level site. The same widget embedded in two different websites may receive two separate storage areas, reducing the ability to use a shared ID to track users across sites.

Partition keys and partition scope vary across APIs and browsers. Do not assume all storage types share the same partitioning model. Test actual behavior across the browsers, versions, and embed contexts your product supports.

### 5.2. Storage Access API

Some embedded services need access to existing first-party state in a third-party context, such as a login widget. The Storage Access API provides a mechanism for an embedded document to request access to unpartitioned cookies/storage under browser-permitted conditions.

This API is not a way to bypass tracking protection. Browsers may require a user gesture, prior interaction, or user permission; the request may be denied. Provide a clear explanatory experience and a fallback flow if the user does not grant access.

### 5.3. Offline data and Service Workers

Service Workers along with Cache Storage are useful for offline experiences, but can retain data after a user logs out or switches accounts. Determine:

- Which responses are cached and why.
- Whether the cache contains personal data, session-dependent responses, or account content.
- How the cache is namespaced per application/session.
- Whether logout and account switching delete the right sensitive caches.
- Whether an old worker continues serving cached content after a deployment.

Do not cache access tokens, refresh tokens, or sensitive responses shared across multiple accounts. If personal offline data is required, design per-user/session partitioning, encrypt where appropriate, and delete under strict control; remember that client-side data can still be read by same-origin scripts.

### 5.4. Clearing site data and deletion control

Applications can proactively delete data they own:

```js
localStorage.removeItem('ui-preference');
sessionStorage.clear();

const databaseNames = await indexedDB.databases();
for (const database of databaseNames) {
  if (database.name?.startsWith('my-app-')) {
    indexedDB.deleteDatabase(database.name);
  }
}

const cacheNames = await caches.keys();
await Promise.all(
  cacheNames
    .filter((name) => name.startsWith('my-app-'))
    .map((name) => caches.delete(name))
);
```

This example deletes only databases/caches with the application's prefix; do not wipe all origin data if the origin is shared by multiple applications. The `indexedDB.databases()` API is not uniformly supported across all browsers; implement a fallback using an application-managed list of database names.

Clearing client data does not replace revoking sessions/tokens on the server. If a credential has been copied, clearing `localStorage` only removes the copy stored in the current browser.

## 6. Permissions and sensitive APIs

Browsers use permissions to control access to certain data or hardware capabilities. Permissions are typically tied to origin, API type, and user decision; some APIs also require user activation or a secure context.

Examples of sensitive APIs:

- Geolocation: device location.
- Camera and microphone: video/audio.
- Notifications: displaying notifications.
- Clipboard: reading or writing the clipboard.
- Screen capture: screen sharing.
- Bluetooth, USB, Serial, and HID: accessing peripheral devices in supporting browsers.
- Sensor APIs: motion, orientation, or device signals.

### 6.1. Permissions do not always have the same state

The Permissions API can return `granted`, `denied`, or `prompt`, though support for individual permission names varies by browser. Querying a permission does not necessarily trigger a prompt; invoking the actual API may require a user gesture and separate conditions.

Example:

```js
async function inspectGeolocationPermission() {
  if (!navigator.permissions?.query) {
    return 'unsupported';
  }

  try {
    const status = await navigator.permissions.query({
      name: 'geolocation',
    });
    return status.state;
  } catch {
    return 'unknown';
  }
}
```

Do not treat `unsupported` or `unknown` as `denied`. Distinguish between a browser not supporting the query, an API blocked by policy, permission being denied, and the user not having decided yet.

### 6.2. Requesting permissions at the right time

- Explain which permission the feature needs and what the data will be used for.
- Only invoke the API when the user actively initiates the corresponding feature.
- Do not request a broad bundle of permissions immediately on page load.
- If the user declines, provide a way to continue without the permission whenever possible.
- Stop camera/microphone tracks and stop location tracking when the feature finishes.
- Do not continue collecting after the user closes the dialog or leaves the screen.

Example of stopping the camera:

```js
let cameraStream;

async function startCamera() {
  cameraStream = await navigator.mediaDevices.getUserMedia({
    video: true,
    audio: false,
  });
}

function stopCamera() {
  cameraStream?.getTracks().forEach((track) => track.stop());
  cameraStream = null;
}
```

A granted permission does not mean the user consented to indefinite collection. Feature-level consent and browser permissions are two concepts that must be handled explicitly.

### 6.3. Permissions Policy

A website can restrict certain APIs using the `Permissions-Policy` response header. For example, for a page that does not need camera, microphone, or geolocation:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

For iframes, the top-level document can delegate permission to a specific origin using the header and the `allow` attribute when truly needed. Do not use broad allowlists such as `*` when only one service is trusted.

Permissions Policy limits API usage inside a document/iframe; it does not replace obtaining user permission and is not a backend data authorization mechanism.

## 7. Referrer, URLs, and privacy headers

### 7.1. Referrers can leak information

When a user navigates or loads resources from another page, the browser may send a `Referer` header to the destination. Depending on `Referrer-Policy`, the header may contain the full URL, only the origin, or be omitted.

Query strings may contain search terms, campaign codes, email addresses, or identifiers. If a full URL is sent via `Referer` to third-party images, analytics, or external links, that data can leave the originating site.

### 7.2. Choosing a Referrer-Policy

Common values:

| Policy | Behavior |
|---|---|
| no-referrer | Never send `Referer` |
| same-origin | Only send `Referer` for same-origin requests |
| strict-origin | Only send origin; omit when downgrading from HTTPS to HTTP |
| strict-origin-when-cross-origin | Send full URL for same-origin, only origin for secure cross-origin; omit on downgrade |
| origin | Send only origin |

Example:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

For authentication callbacks, pages containing sensitive data, or payment flows, `no-referrer` can be used to reduce URL leakage. Select the policy based on product requirements and test its impact on analytics or legitimate integrations.

### 7.3. Coordinating privacy and security headers

A baseline configuration can include:

```http
Cache-Control: no-store
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: camera=(), microphone=(), geolocation=()
X-Content-Type-Options: nosniff
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

This is a starting point, not a policy to copy verbatim for every application. CSP must be tailored to the actual script, style, image, font, connect, and frame origins. `Cache-Control: no-store` suits sensitive responses; avoid applying it blindly to all static assets, as that can degrade performance.

These headers serve different roles:

- CSP reduces the ability to load/execute unauthorized content and helps mitigate XSS.
- `Referrer-Policy` limits the URL exposed to destinations.
- `Permissions-Policy` restricts certain sensitive APIs.
- `Cache-Control` controls response caching.
- `X-Content-Type-Options` reduces MIME sniffing risks.

## 8. Privacy signals and user choices

### 8.1. Global Privacy Control

Global Privacy Control (GPC) is an opt-out signal that browsers or extensions can send, typically via the `Sec-GPC: 1` HTTP request header; some environments also expose a corresponding JavaScript property. This signal is designed to express a preference not to sell or share personal data under applicable legal frameworks.

The server must understand the legal obligations and policies applicable to the user and handle the signal accordingly. Do not treat GPC as proof that the user declined every type of cookie or all data processing; legal scope and implementation details vary.

### 8.2. Do Not Track

Do Not Track (DNT) was historically used to express a preference against tracking via the `DNT: 1` header or JavaScript property. DNT lacks uniform support and enforcement; many services do not treat it as a binding requirement.

Do not use DNT as a substitute for consent management or GPC. If the product supports DNT, document clearly what the system does upon receiving the signal.

### 8.3. Consent and preference centers

A cookie banner does not automatically make data collection valid. Consent design should:

- Categorize purposes: strictly necessary, analytics, advertising, personalization, or optional functionality.
- Not enable non-essential tracking before a valid choice is made if regulations require prior consent.
- Make declining as easy as accepting.
- Record the notice version, timestamp, purposes, and choices at the necessary level.
- Allow users to change or withdraw their choices.
- Avoid dark patterns that pressure users into consenting.
- Separate consent for sensitive features from browser permissions.

## 9. Private browsing, tracking protection, and anonymity limits

### 9.1. Private/Incognito mode

Private browsing typically isolates the session from regular browsing data and clears part of the session data when the last private window closes. Exact behavior depends on the browser. During a private session, websites can still see requests, the IP at the server, data actively submitted by the user, and certain fingerprint signals.

Private browsing does not mean:

- Hiding your IP from the website or network operator.
- Hiding activity from an employer/school managing the device or network.
- Blocking all fingerprinting.
- Preventing malware or permitted extensions from observing.
- Automatically adding end-to-end encryption beyond HTTPS.

### 9.2. VPNs and proxies

A VPN can replace the source IP seen by the website with the VPN endpoint's IP, but the VPN provider can observe connection metadata and browser fingerprints can still link sessions. A VPN does not clear cookies, `localStorage`, or signed-in accounts.

Browser privacy proxies can reduce network information visible to websites, though effectiveness depends on architecture and configuration. Do not advertise VPNs as absolute anonymity solutions.

### 9.3. Tracking protection and extensions

Browsers may block known trackers, restrict third-party cookies, partition storage, or reduce the fingerprinting surface. Privacy extensions can block requests or modify content, though extensions themselves may have permission to read page data. Only install extensions from trusted sources and review the permissions they request.

Tracking protection can break certain login, payment, or embedded widget flows that rely on third-party state. Applications should favor top-level redirects, first-party BFF/sessions, or appropriate partitioned APIs; do not tell users to disable all protections as the default solution.

## 10. Designing browser privacy into applications

Privacy must be built into the architecture from the start rather than bolting on a banner after the product already collects data.

### 10.1. Data minimization

- Collect only the data fields needed for the feature or stated purpose.
- Avoid fingerprinting when feature detection or account data is sufficient.
- Limit retention periods and automatically purge data no longer needed.
- Do not send sensitive data in URLs, referrers, or analytics events.
- Do not include tokens/session identifiers in logs, crash reports, or third-party telemetry.
- Separate identifying data from analytics events whenever possible.
- Use aggregated data or pseudonymous identifiers with bounded retention.

Pseudonymization reduces direct identifiability but does not equal anonymization. If data can be re-linked to a user via a mapping table or auxiliary signals, it must still be handled as personal data under relevant policies and laws.

### 10.2. Third-party scripts

Third-party scripts running in a document generally have the same privileges as the page's first-party JavaScript regarding the DOM and readable page data. A compromised analytics tag or chat widget can read forms, URLs, and storage accessible to same-origin scripts.

Controls:

- Minimize the number of third-party scripts and keep only essential integrations.
- Use CSP to restrict script/connect/frame sources.
- Use Subresource Integrity for cross-origin static resources where appropriate.
- Do not place secrets or tokens in the DOM or global JavaScript objects.
- Avoid loading uncontrolled tag managers from sources allowed to swap scripts arbitrarily.
- Review each vendor's permissions, data flows, and retention.

### 10.3. Cookies and sessions

- Use host-only cookies when subdomain sharing is unnecessary.
- Set `Secure`, `HttpOnly`, and `SameSite` according to the threat model.
- Avoid long cookie lifetimes unless "remember me" is required.
- Do not store unnecessary personal data in cookies.
- Issue a new session ID after login or authentication-level changes.
- Revoke sessions server-side on logout, password change, or suspected compromise.
- Do not rely on cookie flags instead of CSRF tokens, authorization, or XSS defenses.

### 10.4. Logging and analytics

Logs should support operations and security without over-collection:

- Redact query parameters containing tokens, email addresses, or identifiers.
- Do not log request bodies containing passwords, payment data, or sensitive content.
- Restrict log access and retention periods.
- Separate mandatory audit logs from marketing analytics.
- Log events with a stable schema rather than sending the entire DOM or form.
- Allow users to opt out of optional analytics under applicable policies.

### 10.5. Data-flow privacy review

For each feature, answer:

1. What data is generated or collected?
2. Which APIs or scripts read that data?
3. Which servers, vendors, or origins receive the data?
4. Are permissions or consent required?
5. Where is the data stored across cookies, storage, cache, or logs?
6. Who can read the data in the browser and on the server?
7. Upon logout, consent revocation, or account deletion, what data is removed?
8. Can the feature function with less data?

## 11. Lab: Browser privacy audit with Node.js

This lab creates a local page to observe part of the browser surface, inspect storage and permission states without triggering prompts, and observe the effect of privacy headers. The lab uses no third-party scripts, calls no trackers, and does not send browser fingerprints to the server.

You will inspect:

- Several `navigator`, `screen`, timezone, and browser privacy signal properties.
- `document.referrer` and `document.cookie` values.
- The difference between `HttpOnly` cookies and JavaScript-readable cookies.
- Writing and clearing test data in `localStorage` and `sessionStorage`.
- Permission states via the Permissions API if supported by the browser; querying does not invoke hardware APIs or actively prompt for permission.
- `CSP`, `Referrer-Policy`, `Permissions-Policy`, and `Cache-Control` on responses.

### Step 1 — Create `browser-privacy-lab.cjs`

```js
const http = require('node:http');
const { randomBytes } = require('node:crypto');

const page = [
  '<!doctype html>',
  '<html lang="vi"><head><meta charset="utf-8">',
  '<meta name="viewport" content="width=device-width, initial-scale=1">',
  '<title>Browser privacy lab</title></head><body>',
  '<h1>Browser privacy audit</h1>',
  '<p>Lab chỉ đọc browser surface và dùng dữ liệu thử nghiệm local.</p>',
  '<button id="inspect" type="button">Inspect browser surface</button>',
  '<button id="storage-write" type="button">Write test storage</button>',
  '<button id="storage-read" type="button">Read test storage</button>',
  '<button id="storage-clear" type="button">Clear test storage</button>',
  '<button id="permission" type="button">Inspect permission state</button>',
  '<pre id="output"></pre>',
  '<script src="/app.js" defer></script>',
  '</body></html>',
].join('\n');

const appJs = [
  "const output = document.querySelector('#output');",
  "const TEST_KEY = 'browser-privacy-lab:test-value';",
  'function show(label, value) {',
  '  output.textContent += label + ": " + String(value) + "\\n";',
  '}',
  'function safeRead(read) {',
  '  try { return read(); } catch (error) { return error.name; }',
  '}',
  "document.querySelector('#inspect').addEventListener('click', () => {",
  '  output.textContent = "";',
  '  const surface = {',
  '    language: navigator.language,',
  '    languages: navigator.languages,',
  '    platform: navigator.platform,',
  '    userAgent: navigator.userAgent,',
  '    userAgentDataAvailable: Boolean(navigator.userAgentData),',
  '    hardwareConcurrency: navigator.hardwareConcurrency,',
  '    deviceMemory: navigator.deviceMemory,',
  '    cookieEnabled: navigator.cookieEnabled,',
  '    globalPrivacyControl: navigator.globalPrivacyControl,',
  '    doNotTrack: navigator.doNotTrack,',
  '    referrer: document.referrer || "(empty)",',
  '    documentCookie: document.cookie || "(empty or HttpOnly only)",',
  '    timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,',
  '    screen: {',
  '      width: screen.width,',
  '      height: screen.height,',
  '      colorDepth: screen.colorDepth,',
  '    },',
  '    localStorageAvailable: safeRead(() => { localStorage.getItem(TEST_KEY); return true; }),',
  '    sessionStorageAvailable: safeRead(() => { sessionStorage.getItem(TEST_KEY); return true; }),',
  '  };',
  '  show("Browser surface", JSON.stringify(surface, null, 2));',
  '});',
  "document.querySelector('#storage-write').addEventListener('click', () => {",
  '  try {',
  '    localStorage.setItem(TEST_KEY, "synthetic-local-value");',
  '    sessionStorage.setItem(TEST_KEY, "synthetic-session-value");',
  '    show("Storage", "Wrote synthetic values only.");',
  '  } catch (error) { show("Storage error", error.name); }',
  '});',
  "document.querySelector('#storage-read').addEventListener('click', () => {",
  '  show("localStorage test key", safeRead(() => localStorage.getItem(TEST_KEY)));',
  '  show("sessionStorage test key", safeRead(() => sessionStorage.getItem(TEST_KEY)));',
  '});',
  "document.querySelector('#storage-clear').addEventListener('click', () => {",
  '  try {',
  '    localStorage.removeItem(TEST_KEY);',
  '    sessionStorage.removeItem(TEST_KEY);',
  '    show("Storage", "Removed only the lab test key.");',
  '  } catch (error) { show("Storage error", error.name); }',
  '});',
  "document.querySelector('#permission').addEventListener('click', async () => {",
  '  if (!navigator.permissions?.query) {',
  '    show("Permissions API", "Unsupported");',
  '    return;',
  '  }',
  '  for (const name of ["geolocation", "notifications", "camera", "microphone"]) {',
  '    try {',
  '      const status = await navigator.permissions.query({ name });',
  '      show("Permission " + name, status.state);',
  '    } catch (error) {',
  '      show("Permission " + name, "Unknown/unsupported: " + error.name);',
  '    }',
  '  }',
  '  show("Permission note", "Query does not request device access or display a permission prompt.");',
  '});',
].join('\n');

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost:3000');
  const commonHeaders = {
    'Cache-Control': 'no-store',
    'Referrer-Policy': 'no-referrer',
    'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
    'Content-Security-Policy': "default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'; connect-src 'self'",
    'X-Content-Type-Options': 'nosniff',
  };

  if (req.method === 'GET' && url.pathname === '/') {
    res.writeHead(200, {
      ...commonHeaders,
      'Content-Type': 'text/html; charset=utf-8',
      // HTTP localhost lab omits Secure; production must use HTTPS and Secure.
      'Set-Cookie': 'privacy_lab_session=' + randomBytes(16).toString('hex') +
        '; Path=/; HttpOnly; SameSite=Lax; Max-Age=900',
    });
    return res.end(page);
  }

  if (req.method === 'GET' && url.pathname === '/app.js') {
    res.writeHead(200, {
      ...commonHeaders,
      'Content-Type': 'text/javascript; charset=utf-8',
    });
    return res.end(appJs);
  }

  res.writeHead(404, {
    ...commonHeaders,
    'Content-Type': 'text/plain; charset=utf-8',
  });
  res.end('Not found');
});

server.listen(3000, 'localhost', () => {
  console.log('Open http://localhost:3000');
});
```

### Step 2 — Run the lab

```sh
node browser-privacy-lab.cjs
```

Open `http://localhost:3000` in your browser. If port 3000 is already in use, change the port in the server and in the base URL passed to `new URL()`.

The `privacy_lab_session` cookie uses `HttpOnly; SameSite=Lax` to demonstrate that a session cookie cannot be read via `document.cookie`. Because the lab runs over HTTP on localhost, the demo cookie omits `Secure`; production must use HTTPS and set `Secure`.

### Step 3 — Observe the browser surface

1. Click **Inspect browser surface**.
2. Observe `language`, `platform`, `User-Agent`, screen dimensions, timezone, and privacy signals if provided by the browser.
3. Inspect `document.referrer`; a directly opened page normally has no referrer.
4. Inspect `document.cookie`; the `HttpOnly` session cookie does not appear in JavaScript.
5. Compare results between a standard profile and private browsing if desired; values may differ depending on browser policy.

The displayed fields are data observed within the current browser, not a complete fingerprint, and are not sent to the server.

### Step 4 — Test storage

1. Click **Write test storage** to write two synthetic values.
2. Click **Read test storage** to read them back.
3. Open DevTools → Application/Storage to inspect keys prefixed with `browser-privacy-lab`.
4. Click **Clear test storage** to remove only the lab's keys.

The lab does not delete storage from other applications. Remember that `localStorage` and `sessionStorage` can be read by same-origin JavaScript; do not put tokens or personal data into test keys.

### Step 5 — Check permissions without prompting

Click **Inspect permission state**. The lab only calls Permissions API `query`; it does not call geolocation, camera, or microphone and does not actively trigger a prompt. The browser may return `granted`, `denied`, `prompt`, or report `unsupported`/`unknown` depending on the API and policy.

### Step 6 — Inspect privacy headers

Open DevTools → Network and select the document and the `app.js` script. Verify:

- `Referrer-Policy` is `no-referrer`.
- `Permissions-Policy` restricts camera, microphone, and geolocation.
- `Content-Security-Policy` allows scripts only from same-origin and blocks objects/frames.
- `Cache-Control` is `no-store`.
- `Set-Cookie` has `HttpOnly` and `SameSite=Lax`.

The lab intentionally contains no analytics, third-party resources, beacons, or fingerprint-collection endpoints.

## 12. Browser privacy checklist

- [ ] Mapped the data observable by the browser, server, CDN, and third-party vendors.
- [ ] Distinguished origin from site and first-party from third-party context.
- [ ] Sensitive cookies use `Secure`, `HttpOnly`, `SameSite`, and minimal scope.
- [ ] No session IDs, emails, or personal data are placed in URLs.
- [ ] Third-party cookie behavior has been tested on target browsers.
- [ ] Embedded state uses partitioning/CHIPS or the Storage Access API appropriately when needed.
- [ ] `localStorage`, `sessionStorage`, IndexedDB, Cache Storage, and Service Workers have clear retention/cleanup rules.
- [ ] No tokens or personal responses are cached and shared across accounts.
- [ ] No covert fingerprinting; only minimal signals with a clear purpose are used.
- [ ] Sensitive APIs are invoked only when needed and after appropriate user interaction.
- [ ] Permissions are explained, provide a fallback when declined, and are stopped when the feature finishes.
- [ ] `Permissions-Policy` blocks unnecessary APIs and iframe allowlists target specific origins.
- [ ] `Referrer-Policy` reduces leakage of URLs and sensitive query parameters.
- [ ] `CSP`, `Cache-Control`, and `X-Content-Type-Options` are configured per response type.
- [ ] GPC/DNT are interpreted per applicable policy and legal obligations.
- [ ] Consent can be easily declined, changed, and withdrawn.
- [ ] Third-party scripts are inventoried, restricted via CSP, and reviewed for privileges.
- [ ] Logs/analytics redact tokens, query identifiers, and sensitive data.
- [ ] Processes exist to clear client data and revoke server-side sessions.
- [ ] Private browsing/VPNs are not advertised as absolute anonymity solutions.

## 13. Self-check questions

**1.** What does browser privacy protect?  
**Answer:** The ability to control data generated, stored, shared, and observed when a user visits websites; this encompasses storage, network metadata, permissions, and tracking.

**2.** How does an origin differ from a site?  
**Answer:** An origin consists of scheme, host, and port; site is a broader concept used in mechanisms like `SameSite` cookies and is typically based on scheme and registrable domain.

**3.** Are third-party cookies always blocked?  
**Answer:** No general claim can be made across all browsers. Policy depends on browser, version, settings, context, and compatibility exceptions.

**4.** What risk does storage partitioning reduce?  
**Answer:** It separates embedded third-party state by top-level site, reducing the ability to share a single identifier across multiple websites.

**5.** How does fingerprinting differ from cookie tracking?  
**Answer:** Fingerprinting combines browser/device attributes to distinguish clients and can operate without storing long-lived cookies.

**6.** Does private browsing hide your IP from websites?  
**Answer:** No. The website still sees the IP at the connection endpoint and can observe user-submitted data as well as certain browser signals.

**7.** How does `HttpOnly` protect a cookie?  
**Answer:** JavaScript cannot directly read the cookie via `document.cookie`, though the browser can still send the cookie in matching requests.

**8.** Does querying the Permissions API automatically open a prompt?  
**Answer:** Usually not; `query` reads the state if supported by the browser. Calling the actual hardware API may have separate conditions and prompts.

**9.** What does `Referrer-Policy` help with?  
**Answer:** It limits which parts of the source URL the browser sends to the destination, reducing leakage of paths and query strings.

**10.** Why is clearing `localStorage` insufficient for a secure logout?  
**Answer:** Copied tokens can still be used; sessions/tokens must be revoked on the server and related storage/caches cleaned up.

## Summary

Browser privacy is a set of controls over request data, cookies, storage, permissions, referrers, and signals that can create fingerprints. Understand the difference between origin and site, test third-party cookie/partitioning behavior on target browsers, restrict sensitive APIs, and minimize data stored or sent externally. Private browsing, VPNs, and tracking protection can reduce certain risks but do not guarantee absolute anonymity. Good design starts with data minimization, bounded retention, transparent consent, appropriate headers, and the ability to delete data and revoke sessions in both the browser and on the server.
