# DevTools exposure: what data is exposed in the browser and how to reduce risk

## 1. What is DevTools exposure?

**DevTools exposure** refers to the fact that data, source code, and application state delivered to the browser can be observed by anyone controlling the browser through its developer tools. DevTools typically allows inspecting requests/responses, JavaScript bundles, source maps, the DOM, cookies, Web Storage, IndexedDB, Cache Storage, and service worker activity.

For example, a user logs in to:

~~~text
https://app.example.test
~~~

The application fetches their profile via the Fetch API, saves some preferences in `localStorage`, and caches responses for offline mode. When the user opens DevTools, they can inspect requests, responses, stored data, and running code. This is normal browser capability: once data has been sent to or stored on the device, whoever controls the device can inspect it.

DevTools exposure does not automatically mean the website has a remote vulnerability. It becomes a security issue when an application sends secrets, excessive personal data, or unneeded privileges to the client; writes sensitive data into logs; lets source maps or bundles leak internal information; or relies on frontend checks to protect resources.

Core principle: **any data the browser needs to process can be inspected and modified by the user on their device**. Minification, obfuscation, hiding UI buttons, or blocking DevTools keyboard shortcuts do not create a security boundary.

This lesson belongs to the **Storage security** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The module analyzes boundaries between the browser, origin, cookies, and web applications, while practicing Same-Origin Policy, CORS, XSS, CSRF, CSP, Trusted Types, and security headers. This lesson focuses on how data stored or processed in the browser can be observed via DevTools, how to identify where data appears, and measures to reduce exposure in production.

### Learning outcomes

After this lesson, learners can:

1. Explain the threat model of DevTools exposure and distinguish local inspection from remote attacks.
2. Inspect requests, responses, headers, and payloads in the Network panel.
3. Identify sensitive data in the Console, Sources, source maps, and frontend bundles.
4. Inspect cookies, `localStorage`, `sessionStorage`, IndexedDB, Cache Storage, and service workers.
5. Understand the limits of `HttpOnly`, `Secure`, `SameSite`, and client-side data encryption.
6. Identify secrets, tokens, PII, and internal data exposed to the frontend.
7. Explain why client-side validation and authorization cannot be the sole enforcement layer.
8. Design safe logging, redaction, source maps, and production builds.
9. Assess risks from XSS, browser extensions, shared devices, and accessed profiles.
10. Use DevTools to audit and verify exposure-reduction measures.

## 2. Threat model: who can view data in DevTools?

DevTools is a local debugging interface provided by the browser. Anyone controlling the device and profile can open DevTools, inspect page data, and perform debugging actions allowed by the browser.

Scenarios to distinguish:

| Scenario | Observation capability | Security implication |
| --- | --- | --- |
| User inspecting their own website session | Can inspect client-side code, requests, responses, and storage | Normal behavior; data sent to the client must not be treated as secret from the user themselves. |
| Someone else using a shared/logged-in machine or profile | Can open the browser and view remaining stored data | Requires session protection, device locking, logout, and per-user data cleanup. |
| Same-origin XSS | Scripts can read the DOM and much of the storage accessible to JavaScript | Severe remote risk; minimize client-stored data and defend against XSS. |
| Over-privileged browser extension | Can read or modify page content depending on extension permissions | Manage extensions, permissions, and device policies. |
| Malware or device administrator | Can observe data at the device/browser level | Websites cannot fully protect against an already-compromised device. |
| External website with no privilege on the origin | Restricted by SOP/CORS and browser security boundaries | Cannot arbitrarily open DevTools or read another origin's storage. |

DevTools is not a web API that another website can call to extract data. An untrusted website does not inherently gain access to another tab's DevTools panels. Evaluate risk based on the capabilities of the person controlling the browser, extensions, malware, or scripts running in the origin.

### 2.1. Data sent to the client is no longer secret from the client

If the server sends a JSON response containing a balance, email, admin role, or profile details, the browser must receive that data for the app to use it. The user can view the response in Network or through running code.

Never send data just to hide a field in the UI. If a user is not authorized to see that data, the server should not return it in that user's response.

### 2.2. DevTools does not bypass all origin boundaries

DevTools is opened by the person controlling the browser and provides debugging over the current tab. JavaScript running on another origin remains constrained by SOP and browser limits. Do not confuse the capabilities of a local debugging interface with the privileges of a remote website.

## 3. Network panel: what can requests and responses reveal?

The Network panel allows observing requests generated by the page, including Fetch/XHR, documents, scripts, images, fonts, WebSockets, and other resources.

An API request can expose:

- URLs, paths, query strings, and internal hostnames if the frontend calls the wrong endpoint.
- Request headers, including certain authentication metadata.
- Request bodies such as emails, phone numbers, form contents, or transaction data.
- Response headers, cache policies, CORS, and security headers.
- Response bodies such as profile JSON, user lists, and order details.
- Redirect chains, timing, initiators, and network status.
- Cookies sent in requests and cookies set in responses.

Example:

~~~js
const response = await fetch("/api/profile");
const profile = await response.json();
renderProfile(profile);
~~~

If the response returns:

~~~json
{
  "id": "user-123",
  "displayName": "An",
  "email": "an@example.test",
  "role": "admin",
  "internalFlags": ["manual-review"]
}
~~~

then those fields have already arrived at the browser and can be inspected in Network. Hiding `role` or `internalFlags` via CSS does not make them secret.

### 3.1. Request bodies and query strings

Sensitive data should not be placed in URL query parameters unnecessarily. URLs can appear in browser history, server/proxy logs, analytics, referrers, and the Network panel.

For sensitive data, use appropriate methods and bodies, TLS, and proper caching policies. However, POST bodies also appear in DevTools for whoever controls the browser; switching from GET to POST does not hide data from the client.

### 3.2. Least-privilege responses

APIs should return only the fields that the screen and business logic actually require. Do not return entire database records expecting the frontend to discard unused fields.

For example, a user-list endpoint for a role that does not need to see financial information should not include financial fields in the response. Authorization must be enforced on the server per resource and action.

### 3.3. Headers and credentials

The Network panel can display request/response headers depending on the browser and settings. Avoid placing long-lived access tokens or secrets in query strings, custom debug headers, or unnecessary response headers.

`HttpOnly` cookies cannot be read by page JavaScript via `document.cookie`, yet the person controlling the browser can inspect cookies in the browser's management/debugging UI. `HttpOnly` defends against certain script-based reading paths; it does not make cookies secret from the device owner.

## 4. Console panel: logs can become a leak channel

The Console is helpful for debugging, but production logs may contain data that should never be persisted or displayed.

Dangerous examples:

~~~js
console.log("Login response:", response);
console.log("Access token:", accessToken);
console.log("User profile:", profile);
console.error("Payment failed", {
  cardNumber,
  billingAddress,
  sessionId
});
~~~

Logs can be viewed in DevTools, retained across navigations if **Preserve log** is enabled, collected by observability tools, or captured in support screenshots/recordings.

### 4.1. Do not log secrets or entire objects

Prefer logging event codes, statuses, and non-sensitive identifiers. If a correlation ID is needed, generate an ID that grants no access and never use tokens/session IDs as correlation keys.

Example:

~~~js
console.info("payment.status", {
  orderReference: "ORD-TEST-42",
  state: "pending"
});
~~~

Never put access tokens, refresh tokens, cookies, passwords, OTPs, private keys, or full payment details into the console.

### 4.2. Redaction must happen before logs are sent

If logs are forwarded to monitoring/analytics, redaction must occur before data leaves the client or before the collector stores it. Do not merely mask data in a dashboard after it has already been transmitted.

Design a field allowlist for telemetry. Avoid serializing entire request/response objects because objects may contain headers, credentials, or personal data.

### 4.3. Stack traces and error messages

Stack traces can reveal module names, source paths, internal routes, or application structure. Overly detailed error messages can expose SQL, table names, internal endpoints, or authentication state.

Users need messages clear enough to act on errors; detailed diagnostics should stay controlled in server logs with appropriate access controls and retention.

## 5. Sources panel: JavaScript bundles are not places to hide secrets

The Sources panel displays scripts and resources loaded by the browser. Users can view bundles, search strings, set breakpoints, step through code, and inspect variables in the execution context.

Frontend example:

~~~js
const API_KEY = "sk_example_fake_value";
const INTERNAL_ENDPOINT = "https://internal.example.test/admin";
~~~

Values compiled into bundles can be found via Sources, Search, or downloading the JavaScript file. Minification only makes code harder to read; it does not encrypt or protect secrets.

### 5.1. Environment variables in frontend builds

Environment variables with prefixes meant for frontend bundlers are typically replaced with string literals at build time. For example:

~~~js
const analyticsKey = import.meta.env.VITE_ANALYTICS_KEY;
~~~

or:

~~~js
const apiUrl = process.env.NEXT_PUBLIC_API_URL;
~~~

Variables exposed to the client are public data to anyone who downloads the bundle. Never put database passwords, private API keys, service-role tokens, or signing secrets into frontend build variables.

Certain public keys, such as publishable analytics/payment keys, are designed to appear on the client; even then, restrict domains, quotas, scopes, and server-side permissions according to the provider's guidance.

### 5.2. Minification and obfuscation are not security

Minification shrinks bundle size; obfuscation makes code harder to read. Neither stops users from downloading the file, running a debugger, or observing requests/responses.

Never place permission-control algorithms, business secrets, or sensitive data on the client assuming users will not understand the code. Security decisions must be enforced on the server.

## 6. Source maps and source metadata

Source maps map built/minified code back to original source files to aid debugging. If source maps are public, users can read the original source code or file paths and comments depending on the build configuration.

A bundle may contain:

~~~js
//# sourceMappingURL=app.js.map
~~~

If the map file contains `sourcesContent`, it can embed full source contents. Even without `sourcesContent`, the map can reveal filenames, directory structure, and mapping locations.

### 6.1. Source maps do not invent secrets

Source maps only expose what already existed in the source/build metadata. If the source had a hardcoded secret, the bundle typically already contains it; removing the map does not fix the underlying mistake.

Audit both bundles and maps. Remove secrets from source, rebuild, and rotate any secrets that were ever published.

### 6.2. Source map deployment options

| Deployment approach | Impact |
| --- | --- |
| Public source maps | Easy production debugging; anyone can download the source maps. |
| Private upload to error monitoring | Centralized debugging; requires protecting access controls and retention on that service. |
| Do not publish maps | Reduces readability of original source; still does not hide the running bundle. |
| Hidden source maps while `.map` files remain public | No reference comment in the bundle, yet `.map` files can still be fetched if the URL is known or guessed. |

Do not treat hidden source maps as private if `.map` files are still uploaded to a public CDN. When private maps are required, do not publish `.map` files publicly and upload them to a controlled monitoring system instead.

### 6.3. Comments, paths, and build metadata

Source maps or bundles can contain build machine paths, branch names, package names, feature flags, internal comments, and endpoint names. While not always secrets, these details can help attackers map out system architecture.

Inspect the actual production artifacts after build and before deployment, not just the bundler configuration.

## 7. Application panel: client-side stored data

The Application panel in browser DevTools typically provides an interface to inspect origin storage. Exact names and locations vary by browser/version.

Commonly inspectable areas:

- Cookies.
- Local Storage.
- Session Storage.
- IndexedDB.
- Cache Storage.
- Service worker registrations.
- Storage usage and additional storage types supported by the browser.

Anyone controlling the browser can inspect and in many cases edit or delete data here. Therefore, applications must treat client storage as untrusted for security decisions.

### 7.1. localStorage and sessionStorage

Example:

~~~js
localStorage.setItem("accessToken", "example-token");
sessionStorage.setItem("userRole", "admin");
~~~

These values can be viewed in the Application panel and read by same-origin JavaScript. If XSS occurs, malicious scripts can extract them.

Do not store long-lived access/refresh tokens or sensitive data in Web Storage merely for convenience. Never use client-side `userRole` to decide permissions; the server must verify roles and authorization.

### 7.2. IndexedDB

IndexedDB can store records, blobs, offline data, sync queues, and business caches. The Application panel lets users inspect databases/object stores in supporting browsers.

If a database holds profile data or private content, the profile user can observe it. Same-origin XSS can also read data via IndexedDB APIs under the origin's permissions.

Store only necessary data, partition by account, and clean up properly on logout/user switch. Encrypting IndexedDB data with a key obtainable by same-origin JavaScript does not defend against XSS running in the origin.

### 7.3. Cache Storage and service workers

Cache Storage can hold API responses or offline resources. If personal responses are cached, DevTools enables whoever controls the browser to inspect the cached contents and service worker code.

Do not cache sensitive responses unless offline functionality is required. For personal data, consider appropriate `Cache-Control`, per-user cache namespacing, and cleanup on logout. Service workers are not a secret zone isolated from the device user.

### 7.4. OPFS and other storage APIs

OPFS (Origin Private File System) is an origin-private file area, yet it still resides on the device and under browser/profile management. Browser DevTools may provide inspection capabilities, or applications can access it via the corresponding APIs.

Do not treat OPFS as a secret folder hidden from the device owner. Sensitive data still requires minimization, lifecycle control, and sound architectural protection.

## 8. Cookies in DevTools: HttpOnly does not mean hidden from the browser owner

Cookies have several security attributes:

| Attribute | Primary protection |
| --- | --- |
| `HttpOnly` | Prevents page JavaScript from reading the cookie via `document.cookie`. |
| `Secure` | Restricts sending the cookie to secure transport per browser rules. |
| `SameSite` | Restricts certain cross-site cookie transmissions. |
| `Domain`/`Path` | Defines the host/path scope for sending the cookie. |
| `Max-Age`/`Expires` | Controls cookie storage lifetime. |

Session cookie example:

~~~http
Set-Cookie: session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Page JavaScript cannot read an `HttpOnly` cookie via `document.cookie`. However, the person controlling the browser can inspect cookies in the browser's cookie management UI/DevTools depending on the browser. This is expected behavior since the browser must manage cookies.

### 8.1. HttpOnly remains very important

`HttpOnly` reduces the risk of XSS directly stealing the session cookie value via JavaScript. However, XSS can still send same-origin requests; the browser attaches matching cookies automatically, and malicious scripts can read responses the user is permitted to view.

Thus, `HttpOnly` reduces cookie theft risk, but does not make an application immune to XSS or unauthorized actions.

### 8.2. Do not put cookies in logs

Never log full request headers if `Cookie` or `Authorization` is present. Redact at the middleware/observability pipeline and retain only necessary metadata. DevTools can show cookies on the user's machine; server logs must not amplify credential exposure.

## 9. DOM and runtime state

The Elements panel shows the DOM after JavaScript modifications. Sources/Debugger can pause at breakpoints and inspect variables, closures, or call stacks as supported by the debugger.

This demonstrates:

- Data rendered into the DOM can be observed by the user.
- Frontend state is not where authorization is enforced.
- Hidden fields, disabled buttons, and client-side route guards can be bypassed or altered.
- Values in JavaScript memory are not secrets against the person controlling the browser.
- Client-side validation helps UX, yet the server must still validate.

Example:

~~~js
if (currentUser.role === "admin") {
  showAdminButton();
}
~~~

Hiding the button is purely a UI control. Admin APIs must verify permissions on the server on every call, even if a request is crafted manually from the Console or another client.

### 9.1. Breakpoints and state tampering

Users can pause JavaScript, change variables in the debugger, or edit the DOM. Never treat client variables like `isAdmin`, `canDelete`, or `paymentApproved` as authoritative proof on the server.

The server must recompute state from trusted data and verify permissions before modifying resources.

### 9.2. Do not send data and merely hide it with CSS

If the frontend receives a full account list and only displays a subset, the user can still view the response or state. Filter data at the API by user, role, and resource scope.

## 10. Network, TLS, and payload visibility

HTTPS protects data in transit between client and endpoint using TLS. However, TLS terminates at the browser, where the application must decrypt responses to process them. DevTools operates inside the browser and can therefore view requests/responses after TLS decryption on the client.

This does not mean TLS is broken. TLS protects against network intermediaries; it does not hide data from the receiving client endpoint itself.

### 10.1. POST bodies still appear in DevTools

Using POST instead of GET can avoid some URL/history/referrer risks, yet the request body remains visible in the Network panel. Do not send secrets to the client if the client does not need them.

### 10.2. TLS does not replace authorization

If a user can invoke an endpoint through the browser, the server must verify the session, permissions, and data scope. TLS only secures the connection and authenticates the endpoint by certificate; it does not decide which records a user may view.

## 11. Client-side secrets: what must never enter bundles

Never place the following secrets in JavaScript, HTML, source maps, public JSON configs, or client-side storage:

- Database passwords or connection strings containing credentials.
- Private API keys or service account keys.
- Signing keys, private keys, or HMAC secrets.
- Service-role tokens with privileges exceeding the user's own.
- Long-lived access tokens/refresh tokens when a safer session mechanism can be used.
- Webhook, payment provider, or cloud account secrets.
- Internal credentials used between backend services.

Some values are designed to be public, such as OAuth client IDs or publishable keys. They are not secrets; nevertheless, restrict scopes and permissions on the server/provider.

### 11.1. Published secrets must be rotated

If a secret ever appeared in a production bundle or source map, consider it compromised. Removing it from source and rebuilding does not erase the old copy from CDN caches, mirrors, browser caches, or repository history.

Procedure:
1. Revoke or rotate the credential at the provider/server.
2. Check usage logs and blast radius.
3. Remove the secret from frontend code/config.
4. Build and deploy new artifacts.
5. Purge CDN/caches if appropriate.
6. Verify production bundles/source maps no longer contain the value.
7. Audit repository history and anywhere the artifact was shared.

Never merely rename variables or obfuscate a secret string.

## 12. Personal data and data minimization

DevTools reveals exactly what data reaches the client. Review responses using the minimization principle:

- Return only fields needed by the screen.
- Paginate large lists.
- Never return internal notes, moderation flags, or admin metadata to unauthorized users.
- Avoid sending PII in logs or telemetry unnecessarily.
- Never cache personal responses in shared caches.
- Set retention limits for offline data.
- Clear old data when a user logs out or switches accounts.
- Avoid keeping copies of sensitive data across multiple storage APIs.

Less data on the client reduces impact in the event of shared devices, malicious extensions, or XSS.

## 13. XSS and storage exposure

XSS running in the origin can exercise many of the privileges the application holds in that context. If data resides in `localStorage`, `sessionStorage`, IndexedDB, or the DOM, malicious scripts can read and exfiltrate it.

Lab risk illustration:

~~~js
const profile = localStorage.getItem("profile");
console.log(profile);
~~~

If XSS can run on the page, it can perform the exact same operation. `HttpOnly` cookies reduce direct cookie reading, yet XSS can still call same-origin APIs within the user's session.

### 13.1. Client-side encryption does not solve XSS by itself

If the application stores ciphertext alongside a decryption key in JavaScript or can invoke decryption APIs in the same origin, XSS can access the key or ask the app to decrypt. Local storage encryption can help against certain device threat models, but does not protect against malicious scripts running with the same privileges.

### 13.2. Risk-reduction layers

- Context-aware output encoding.
- Safe DOM APIs and avoiding dangerous sinks.
- Appropriate CSP, nonces/hashes, and restricted script sources.
- Trusted Types for DOM injection sinks in supporting browsers.
- Dependency and third-party script controls.
- `HttpOnly`/`Secure`/`SameSite` for session cookies.
- Server-side authorization and minimal token scopes.
- Limiting lifetime and scope of client data.

No single header replaces fixing source-to-sink XSS.

## 14. Browser extensions and shared devices

Extensions can request permissions to read page data, tabs, or requests. Actual privileges depend on the manifest, permissions, browser, and extension behavior. A compromised trusted extension or malicious extension can read content the user views.

On shared devices:
- Do not leave sessions active when others can access the profile.
- Use logout and server-side session revocation.
- Lock devices and profiles with appropriate OS/browser mechanisms.
- Do not store PII long-term in local storage unnecessarily.
- Clear site data per policy at the end of a shared session.
- Never enable DevTools remote debugging or uncontrolled remote ports on shared machines.

Websites cannot stop device owners from installing extensions or opening DevTools. Organizations can manage browser extensions via enterprise policies on managed devices.

### 14.1. Remote debugging and DevTools Protocol

Some browsers support remote debugging via a DevTools Protocol interface so external tools can control tabs, inspect the DOM, watch network traffic, and execute JavaScript. A debug endpoint holds broad privileges over the attached browser profile.

Never expose remote debugging ports to public or shared networks. Enable only when needed during development, bind strictly to loopback, protect the machine and profile, and disable when done. Never attach a profile containing production sessions to uncontrolled automation or debugging tools. Anyone who can reach the debug endpoint can operate the browser as the user controlling that profile.

## 15. Production logging and telemetry

Logging helps diagnose bugs, yet can create extra copies of sensitive data across the Console, monitoring SDKs, analytics, crash reports, and server logs.

Safe logging design:

1. Use a field allowlist schema.
2. Redact `Authorization`, `Cookie`, `Set-Cookie`, tokens, and personal data.
3. Do not serialize entire request/response objects.
4. Do not log form bodies by default.
5. Restrict access to logs and set retention limits.
6. Separate debug logs from audit events.
7. Never use secrets as trace IDs.
8. Review source maps and stack traces before sending to external services.

Example client-side redaction helper:

~~~js
function safeTelemetryEvent(event) {
  return {
    name: String(event.name).slice(0, 80),
    category: String(event.category || "ui").slice(0, 40),
    status: String(event.status || "unknown").slice(0, 40)
  };
}
~~~

This example retains only selected fields. For critical data, redaction is also needed on the server/collector because the client can be modified or bypass helpers.

## 16. Source map and production build checklist

Before release:

- Inspect JS/CSS bundles and runtime JSON files.
- Scan for secret patterns and forgotten test values.
- Check comments, paths, feature flags, and internal hostnames.
- Decide whether source maps are public or privately uploaded.
- Ensure private maps are not placed in public CDN directories.
- Protect access to error monitoring systems.
- Remove unnecessary `console.log`/debug code.
- Do not rely on minification/obfuscation to hide data.
- Check service workers and cache versions to avoid serving stale bundles.
- Rotate any secret that ever appeared in artifacts.

### 16.1. Inspect artifacts after build

Do not search only inside source files. An environment variable can be substituted into a literal by the bundler, a package may embed debug metadata into the bundle, or a source map may include `sourcesContent`.

Inspect the actual deployable artifacts, such as the `dist`/`build` directory, and run secret scanning with suitable pipeline tools. Scanners produce false positives; review findings and handle real secrets promptly.

### 16.2. Private source maps still require protection

If uploading source maps to error monitoring, restrict access permissions, retention periods, and project sharing. Source maps can expose internal logic and code structure even without credentials.

## 17. Do not use anti-debugging as a security control

Some websites try to detect DevTools by measuring window dimensions, inserting `debugger` statements, checking timing, or disabling the context menu. These techniques are easily bypassed and can break accessibility/debugging.

Do not use such techniques to protect secrets or authorization. Users can download bundles, modify JavaScript, disable breakpoints, or send requests outside the browser.

If content needs protection, check permissions on the server and send only data the user is authorized to receive.

### 17.1. DevTools detection causes false positives

Browser zoom, docked panels, small screens, and assistive tools alter viewport dimensions. Timing also varies by CPU, background tabs, and device. Relying on such signals to block users provides no security assurance.

### 17.2. Do not block users from inspecting their own data

DevTools is a browser feature. An application should not treat opening DevTools as evidence of an attack. Focus on protecting data and actions on the server, while maintaining reasonable debugging and operational support.

## 18. Client-side validation and authorization

Client-side validation helps users enter valid data and see errors early. However, users can modify the DOM, change state, call APIs directly, or replay requests.

Unsafe example:

~~~js
if (form.role.value === "admin") {
  submitAdminChange();
}
~~~

If the server trusts a `role` sent by the client, users can alter the value. The server must derive identity from the authenticated session/token, look up permissions server-side, and verify the specific resource/action.

### 18.1. Hidden fields are not trusted evidence

~~~html
<input type="hidden" name="price" value="100">
~~~

Users can modify hidden inputs before submitting. The server must calculate prices from server-side catalog/order state and never trust client-supplied `amount`/`role`/`owner` values when they determine privileges or transaction values.

### 18.2. Frontend route guards are only UX

A route guard can hide an admin page from the menu or redirect users lacking a role. APIs and backend routes still need authorization checks. Never treat obscure URLs or hidden buttons as protection layers.

## 19. Caches, logout, and leftover data

Data can persist in:
- HTTP cache.
- Cache Storage.
- IndexedDB.
- `localStorage`/`sessionStorage`.
- Service worker state.
- Console logs or monitoring buffers.
- Browser history/downloads depending on application behavior.

On logout:
1. Revoke the session/token server-side.
2. Expire cookies with matching `Domain`/`Path`; the server handles `HttpOnly` cookies.
3. Delete sensitive data in Web Storage and IndexedDB by user namespace.
4. Clear Cache Storage containing personal responses.
5. Synchronize logout state across tabs if needed.
6. Avoid deleting unsynced offline data without warning or a recovery plan.
7. Consider `Clear-Site-Data` for site-data reset flows if the deletion scope is appropriate.

`Clear-Site-Data` can wipe more data than a single key; evaluate its impact on subdomains and co-hosted applications on the same site. Client-side deletion does not replace server-side revocation.

## 20. DevTools and Clear-Site-Data

DevTools helps inspect and clear storage in the current profile. The Application panel typically offers **Clear storage**/**Clear site data** depending on the browser. This action can wipe cookies, Web Storage, IndexedDB, Cache Storage, and service worker data depending on selections and browser.

`Clear-Site-Data` is a server-sent response header instructing the browser to clear specific groups of data:

~~~http
Clear-Site-Data: "cache", "cookies", "storage"
~~~

It does not delete data on other devices, server databases, user-downloaded files, or CDN caches. Browser support and exact scope depend on directives and versions.

When debugging DevTools exposure, use a test profile and dummy data. Do not click **Clear site data** on a production profile holding important data without verifying the scope.

## 21. Inspecting sensitive data in Network

An API review procedure:

1. Open DevTools → Network.
2. Enable **Preserve log** if you need to observe redirects/navigations.
3. Filter by **Fetch/XHR**.
4. Perform a representative action, such as opening a profile or order list.
5. Select the request and inspect Headers, Payload, Response, Cookies, and Initiator.
6. List unnecessary fields or exposed secrets.
7. Check cache headers and CORS.
8. Repeat with a different user role to confirm the server returns only permitted data.
9. Test calling the endpoint directly, not only through the UI.
10. Document findings using dummy data and exclude credentials from reports.

Specifically inspect responses when the user lacks privileges. Hiding a component in the UI while the response still contains admin data is an authorization/data-minimization flaw.

## 22. Inspecting storage in the Application panel

In a test profile:

1. Open DevTools → Application or Storage.
2. Select the exact origin.
3. Inspect Cookies and `HttpOnly`, `Secure`, `SameSite`, `Domain`, `Path` attributes.
4. Inspect `localStorage` and `sessionStorage`.
5. Open IndexedDB and inspect object stores/sample records.
6. Inspect Cache Storage and cached responses.
7. Inspect Service Workers, scope, active worker, and cache version.
8. If supported by the browser, inspect storage usage/OPFS.
9. Log out and verify sensitive data is deleted per design.
10. Use test data; avoid copying PII or tokens into tickets/screenshots.

Do not record full cookie values or responses in reports. Record field names, storage types, and findings at a level sufficient to fix the issue.

## 23. Practice A — Finding over-returned data in API responses

Create a lab endpoint returning a profile object with public fields and dummy internal fields:

~~~json
{
  "displayName": "Test User",
  "email": "test@example.test",
  "internalRiskNote": "LAB_ONLY",
  "adminFlag": true
}
~~~

Open the Network panel and call the endpoint with a standard user role. Determine whether `internalRiskNote`/`adminFlag` are returned even when the UI does not display them.

Update the API to return only authorized fields. Call the endpoint directly again and verify sensitive fields are gone from the response. Never use real user data.

## 24. Practice B — Auditing storage and cookies

In a lab origin, store dummy data in `localStorage`, IndexedDB, and Cache Storage. Create a test cookie with `HttpOnly`/`Secure` on HTTPS staging.

Open the Application panel and record:
- Which storage types retain data.
- Which data JavaScript can read.
- Which cookies have `HttpOnly`.
- Which data persists after reload.
- Which data is deleted on logout.

Compare `document.cookie` with DevTools' Cookies view to understand how `HttpOnly` protects against scripts while not hiding cookies from whoever controls the browser.

## 25. Practice C — Source maps and frontend bundles

Build a demo app with source maps in staging. Open the Sources panel and check:
- The minified bundle.
- The `sourceMappingURL` comment.
- Whether the `.map` file is accessible.
- Whether `sourcesContent` embeds original source.
- Which environment variables appear as literals.

Try building for production with private source map upload or without public maps. Inspect actual deployed artifacts, not just bundler config. Use dummy values; never put real secrets in the lab.

## 26. Practice D — Checking logs and client-side authorization

On a demo page:
1. Open Console and check whether logs contain tokens/PII.
2. Set a breakpoint at the UI role-check code.
3. Try modifying UI state or a hidden field with test data.
4. Send the request to the lab endpoint via the UI and inspect the server response.
5. Call the endpoint again as an unauthorized user.
6. Verify the server returns `401`/`403` or an appropriate rejection and returns no sensitive data.

The goal is to prove UI tampering cannot grant backend privileges. Never test against unauthorized accounts or systems.

## 27. DevTools exposure review checklist

- [ ] Inspect Network responses and return only fields the current user is permitted to receive.
- [ ] Never place secrets in JavaScript, HTML, runtime configs, or frontend environment variables.
- [ ] Distinguish public keys designed for clients from private credentials.
- [ ] Inspect production bundles and source maps after build.
- [ ] Never treat minification/obfuscation as security.
- [ ] Never publish source maps publicly if source code must remain private; protect maps in error monitoring.
- [ ] Never log passwords, OTPs, tokens, cookies, private keys, or unnecessary PII.
- [ ] Redact data before sending telemetry/monitoring.
- [ ] Never serialize entire request/response objects into logs.
- [ ] Inspect `localStorage`/`sessionStorage` and avoid storing long-lived secrets.
- [ ] Inspect IndexedDB, Cache Storage, and OPFS for sensitive data.
- [ ] Review cookie `HttpOnly`/`Secure`/`SameSite`; remember `HttpOnly` does not hide cookies from the browser owner.
- [ ] Never rely on client state, hidden fields, disabled buttons, or route guards to grant privileges.
- [ ] Enforce authentication/authorization on the server for every request.
- [ ] Defend against XSS using output encoding, safe DOM, CSP, and Trusted Types where appropriate.
- [ ] Understand `HttpOnly` reduces cookie reading by scripts, yet XSS can still call APIs in the session.
- [ ] Segregate data by user/tenant and clean up on logout/account switch.
- [ ] Revoke sessions/tokens server-side; delete cookies and client storage with matching scope.
- [ ] Verify service workers/caches do not retain personal responses beyond retention limits.
- [ ] Manage browser extensions on organizational devices when appropriate.
- [ ] Never use anti-debugging or blocking DevTools as a security layer.
- [ ] Use test profiles and dummy data during practice.
- [ ] Never include credential/PII values in screenshots or reports.

## 28. Common misconceptions

| Statement | Assessment | Explanation |
| --- | --- | --- |
| “If users cannot open DevTools, secrets are safe.” | **False** | Bundles and requests can still be downloaded, saved, or inspected by other means. |
| “Minifying JavaScript makes secrets unrecoverable.” | **False** | Minification only changes code formatting/representation. |
| “Source maps are private if the bundle omits the link to the map.” | **False** | `.map` files remain public if the server/CDN allows direct download. |
| “`HttpOnly` cookies cannot be viewed in DevTools.” | **False** | `HttpOnly` blocks page JavaScript; browser UIs can manage/display cookies. |
| “HTTPS prevents users from viewing Network payloads.” | **False** | TLS protects transit; the browser must decrypt data on the client. |
| “POST bodies are more secret than GET from whoever controls the browser.” | **False** | POST bodies remain visible in the Network panel. |
| “Hiding a field with CSS is enough to protect data.” | **False** | If the response already contains the field, the client can inspect it. |
| “`localStorage` encrypts or protects tokens from XSS.” | **False** | Same-origin JavaScript can read the data; XSS can do the same. |
| “Encrypting IndexedDB with a key in the bundle defeats XSS.” | **False** | Same-origin malicious scripts can access the key or ask the app to decrypt. |
| “The server can trust a role sent by the frontend.” | **False** | Client state can be altered; the server must verify permissions. |
| “DevTools exposure means the website was hacked remotely.” | **False** | Local inspection is a normal capability of whoever controls the browser. |
| “Another website can read all DevTools panels.” | **False** | Other websites remain bound by SOP and browser security boundaries. |
| “`HttpOnly` makes XSS unable to perform actions.” | **False** | XSS can call APIs and the browser sends matching cookies automatically. |
| “Removing source maps erases already-published secrets.” | **False** | Secrets may remain in bundles, caches, mirrors, or repository history. |
| “Blocking F12 or `debugger` statements prevents exfiltration.” | **False** | Users can use other tools or fetch resources directly. |
| “`Clear-Site-Data` revokes sessions across all devices.” | **False** | The header only affects browser data within its scope; the server must revoke sessions. |

## 29. Summary

DevTools clearly reveals the data an application has delivered to the browser: requests, responses, code, DOM, cookies, and storage. This is a normal capability of whoever controls the device. Risk arises when an application treats client data as secret, over-returns fields, leaves secrets in bundles/logs/storage, or relies on frontend checks to protect privileges.

`HttpOnly`, `Secure`, and `SameSite` serve distinct roles, yet do not make cookies secret from the browser owner. HTTPS protects data in transit, yet does not hide payloads from the Network panel. Minification, obfuscation, and anti-debugging do not replace server-side authorization, data minimization, and XSS prevention.

Three principles to remember:

1. **Treat the client as inspectable:** never send secrets or data the user is not authorized to view; audit Network responses, bundles, source maps, and storage.
2. **Protect each data layer:** redact logs, set proper cookie attributes, minimize storage, enforce cache retention and logout cleanup; `HttpOnly` reduces script-based cookie reading but does not stop all XSS actions.
3. **Enforce permissions on the server:** client-side validation and UI only support UX; the server must verify session, role, resource, and action on every request. Never rely on making DevTools harder to open.

When reviewing an application, ask: **Do Network responses contain extra fields, do bundles/source maps hold secrets or internal metadata, do Console/telemetry log PII/tokens, does storage retain data after logout, are cookies configured properly, and does the backend reject requests when the client tampers with state?** Answering these questions reduces data exposure and keeps security boundaries properly on the server.
