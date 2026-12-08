# Third-party tracking: tracking users across multiple websites

## 1. What is third-party tracking?

**Third-party tracking** is the collection, correlation, or inference of a user's activity by an organization or service as the user interacts with multiple different websites or applications. A tracking service is typically embedded into a page via ads, analytics, pixels, scripts, iframes, SDKs, or requests sent to a domain different from the website currently open.

For example, a user reads an article on a news site, views a product on an online store, and then opens another website. If all three websites load resources from the same ad network or analytics provider, that service can receive signals such as visit timing, URL, referrer, IP address, user agent, cookies, or other identifiers. When these signals can be linked, the service can build a cross-website behavioral profile.

Third-party tracking does not rely solely on cookies. It can combine multiple techniques: tracking pixels, third-party JavaScript, fingerprinting, link decoration, redirect/bounce tracking, storage, cookie synchronization, and server-sent data.

**Principle:** A website may need external services to deliver content or measure metrics, but each external component can receive data about the user and the open page. Know which components are loaded, what data is sent, what purposes are permitted, and how users control it.

This article belongs to the **Privacy** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The module analyzes security boundaries between the browser, origin, cookie, and web application; this lesson focuses on how cross-site tracking interacts with cookies, storage partitioning, the Same-Origin Policy, browser privacy controls, and data-minimization mitigations.

After this lesson, you will be able to:

- Distinguish first-party, third-party, same-origin, same-site, and cross-site.
- Explain how cookies, pixels, scripts, iframes, and storage are used for tracking.
- Identify fingerprinting, link decoration, bounce tracking, and CNAME cloaking.
- Analyze why third-party JavaScript can hold powerful privileges inside the embedding page.
- Understand `SameSite`, third-party cookie blocking, and partitioned cookies.
- Explain storage partitioning and the limits of anti-tracking controls.
- Distinguish privacy risks from CSRF, XSS, and CORS.
- Use CSP, SRI, `Referrer-Policy`, and dependency controls to reduce unnecessary tracking.
- Design analytics around data minimization and clear consent.
- Practice observing requests from a local tracker using DevTools.

## 2. First-party, third-party, origin, and site

These terms are often used interchangeably, yet they describe different boundaries.

### 2.1. Origin

An origin typically consists of scheme, host, and port. Two URLs are same-origin when all three components match:

```text
https://shop.example.com/products
https://shop.example.com/account
```

The two URLs above are same-origin because the path is not part of the origin. The following URLs are different origins:

```text
http://shop.example.com
https://shop.example.com
https://shop.example.com:8443
https://cdn.example.com
```

Origin is the key boundary for the Same-Origin Policy and JavaScript access to the DOM and storage.

### 2.2. Site and same-site

The site concept used in cookies and many privacy mechanisms is typically based on scheme and registrable domain (usually eTLD+1, computed via the Public Suffix List). Port does not participate in determining site; subdomains can belong to the same site.

Illustrative examples:

| URL A | URL B | Common relationship |
|---|---|---|
| `https://shop.example.com` | `https://news.example.com` | Same-site, different origin |
| `https://shop.example.com` | `https://shop.example.com:8443` | Same-site, different origin |
| `https://shop.example.com` | `http://shop.example.com` | Cross-site under schemeful same-site |
| `https://shop.example.com` | `https://shop-example.net` | Cross-site |

Browsers apply details according to standards and versions. When checking cookies, examine origin, site, scheme, and request context together.

### 2.3. First-party and third-party depend on context

In the context of a top-level page `https://shop.example.com`:

- Requests to `shop.example.com` are typically first-party.
- Requests to `analytics.vendor.net` are typically third-party/cross-site.
- Requests to `cdn.example.com` are cross-origin yet may still be same-site.
- An iframe of `accounts.example.net` can be third-party even if the same organization owns both websites.

"Third-party" is also used to refer to an independent organization providing a service. Clarify whether you mean a business third party or the cross-site context handled by the browser. The two concepts are related but not identical.

### 2.4. Example of a page with multiple data recipients

```mermaid
flowchart TD
    U["User opens shop.example.com"]
    P["First-party page"]
    A["Analytics vendor"]
    D["Ad network"]
    C["Chat widget"]
    I["Identity provider"]

    U --> P
    P -->|"page request"| A
    P -->|"ad request"| D
    P -->|"iframe/script"| C
    P -->|"login frame"| I
```

Each request can expose part of the data. When multiple websites integrate the same vendor, the vendor can link activity across sites if a sufficiently strong identifier or signal remains available.

## 3. Why do websites integrate trackers?

Tracking can serve legitimate purposes or cause harm depending on design, transparency, collected data, and usage.

Common purposes:

- **Analytics:** measuring page views, navigation paths, errors, and feature effectiveness.
- **Advertising:** delivering ads and measuring conversions.
- **Attribution:** identifying which campaign or channel led a user to an action.
- **Fraud prevention:** detecting bots, spam, or fraudulent behavior.
- **Personalization:** remembering choices and recommending content.
- **Social integration:** embedding share buttons, videos, or content from other platforms.
- **Customer support:** chat widgets, assistance, and logging interaction sessions.

A stated purpose does not automatically justify collecting any data. For instance, counting page views may require only aggregated events rather than storing full URLs, email addresses, form contents, or cross-website identifiers.

Distinguish data necessary to deliver a feature from data collected for advertising, profiling, or sharing with other parties.

## 4. Third-party cookies

### 4.1. How are cookies sent with requests?

Cookies are data stored by the browser according to attributes such as `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, expiry, and partition key if applicable. When a matching request is sent, the browser may automatically attach the cookie in the `Cookie` header.

For example, a shop page embeds an image from a vendor:

```html
<img src="https://tracker.vendor.net/pixel.gif?event=product-view"
     alt="">
```

If the browser holds a matching cookie for `tracker.vendor.net` and policy permits cookies in a third-party context, the request can send that cookie. The vendor can link the request to prior visits that used the same cookie.

A cookie does not need to be read by JavaScript to be sent automatically. The `HttpOnly` attribute prevents scripts from reading the cookie via JavaScript APIs, but does not stop the browser from sending the cookie to the matching server.

### 4.2. SameSite

The `SameSite` attribute controls whether the browser sends cookies in certain cross-site contexts:

| Value | General behavior |
|---|---|
| `Strict` | Sent only in same-site contexts; also restricts certain cross-site navigations |
| `Lax` | Permits cookies in same-site contexts and certain safe top-level cross-site navigations |
| `None` | Allows sending in cross-site contexts if other conditions are met; requires `Secure` |

Example cookie used for a flow requiring cross-site delivery:

```http
Set-Cookie: session_hint=value; SameSite=None; Secure; HttpOnly; Path=/
```

`SameSite` is not the sole switch governing third-party cookies. Browsers can still block third-party cookies based on settings, privacy modes, anti-tracking policies, or specific contexts even when `SameSite=None; Secure` is set.

When `SameSite` is omitted, modern browsers typically apply a default close to `Lax`; details and compatibility behaviors may vary. Declare cookie intent explicitly rather than relying on defaults.

### 4.3. Third-party cookie blocking

Many browsers restrict or block cookies in third-party contexts. Depending on the browser and settings, a cookie may be:

- Not sent in third-party requests.
- Not stored when the server returns `Set-Cookie` in a third-party context.
- Stored but partitioned by top-level site.
- Accessible only after a conditional permission mechanism.
- Cleared over time or under bounce-tracking mitigations.

Consequently, the same website can behave differently across browsers, standard profiles, and private modes. Applications should not rely on third-party cookies as durable identifiers or mandatory prerequisites for login to work.

### 4.4. Cookie partitioning and CHIPS

Some browsers support cookies with the `Partitioned` attribute under the CHIPS (Cookies Having Independent Partitioned State) model. The cookie is stored in a partition tied to the top-level site, rather than sharing one third-party cookie across every website.

Example:

```http
Set-Cookie: widget_state=abc; Secure; SameSite=None; Partitioned; Path=/
```

If the widget is embedded in `shop.example.com` and `news.example.net`, the browser can create two separate partitions for the same widget. A cookie in the shop partition does not automatically become a cookie in the news partition.

A partitioned cookie is still a cookie and still needs protection with `Secure`, bounded lifetimes, minimal data, and server-side validation. Support, policies, and specific conditions vary across browsers.

### 4.5. Cookie attributes do not solve all tracking

- `HttpOnly` restricts JavaScript from reading cookies, not servers from receiving them.
- `Secure` requires cookie transmission over a secure channel per browser rules.
- `SameSite` reduces certain cross-site requests, but does not prevent all tracking techniques.
- `Domain`/`Path` limit the scope of cookie transmission, not a security boundary between same-origin scripts.
- `Partitioned` separates cookies by top-level site, but does not prevent fingerprinting or tracking via server-side data.

## 5. Pixel and beacon tracking

### 5.1. Tracking pixels

A tracking pixel is usually a tiny image request, sometimes a 1×1 transparent image. It can be embedded in HTML:

```html
<img
  src="https://metrics.vendor.net/p.gif?event=page-view&campaign=spring"
  width="1"
  height="1"
  alt="">
```

When the browser loads the image, the vendor receives the request along with network metadata and browser-permitted headers. Query parameters can carry a campaign ID, page category, or correlation token.

A pixel does not require executing JavaScript and typically does not need CORS to send the request. The Same-Origin Policy primarily restricts scripts from reading responses; it does not block all cross-origin requests initiated via images, forms, or navigations.

### 5.2. Navigator.sendBeacon

`navigator.sendBeacon()` allows sending a small payload without blocking navigation, commonly used for analytics as a page is about to unload:

```js
function reportPageExit() {
  const payload = JSON.stringify({
    event: "page-exit",
    path: location.pathname
  });

  navigator.sendBeacon(
    "https://metrics.example.net/collect",
    new Blob([payload], { type: "application/json" })
  );
}

window.addEventListener("pagehide", reportPageExit);
```

`sendBeacon` does not expose a response body to scripts. Cross-origin requests still remain subject to browser rules on credentials, content type, CORS/preflight, and relevant privacy policies. Do not include sensitive data or full URLs with token-bearing queries in analytics payloads.

### 5.3. Referrer and request metadata

When the browser loads a resource, the request can carry a `Referer` header per `Referrer-Policy`. Modern defaults generally trim path/query details on cross-origin transitions, though page or element configurations can alter the result.

Example:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

A stricter policy can be set if the application does not need to send a referrer:

```http
Referrer-Policy: no-referrer
```

Beyond referrer, servers can receive source IP, timing, method, path, certain client hint headers, and TLS/network details at the infrastructure layer. These values can aid operations yet also help identify users.

## 6. Third-party JavaScript and iframes

### 6.1. Third-party scripts execute in the embedding page's origin

This is a critical boundary. When a page loads a classic script:

```html
<script src="https://cdn.vendor.net/analytics.js"></script>
```

JavaScript in that file typically executes in the realm of the document that embeds it. It inherits the page origin's privileges and can access the page's DOM and any storage/cookies readable by page JavaScript.

The script can:

- Read the title, URL, and DOM content displayed on the page.
- Read `localStorage`/`sessionStorage` of the page's origin.
- Observe user actions by registering event listeners.
- Exfiltrate data to the vendor's endpoints.
- Modify the DOM or inject additional scripts.
- Call same-origin APIs with the page's privileges, depending on the application's authentication and CSRF protections.

`HttpOnly` cookies cannot be read via `document.cookie`, yet the browser can still automatically send cookies when the script issues matching requests to that origin. Therefore, embedding a script is a decision to grant execution privileges to the vendor inside the page.

### 6.2. Iframes have their own origin boundary

An iframe loads a document from another origin:

```html
<iframe
  src="https://widget.vendor.net/embed"
  title="Support widget">
</iframe>
```

The document inside the iframe has its own origin. The Same-Origin Policy prevents the parent from reading a cross-origin iframe's DOM and vice versa. Both sides can communicate via `postMessage` when intentionally designed.

The iframe can still send requests to the vendor, and the browser can handle the iframe's cookies/storage under third-party policies. Iframes provide a better boundary than loading a script directly, though that does not mean every behavior inside the frame is harmless.

### 6.3. postMessage must validate origins

Example of parent sending a message:

```js
const frame = document.querySelector("#support-frame");

frame.contentWindow.postMessage(
  { type: "OPEN_HELP", topic: "billing" },
  "https://widget.vendor.net"
);
```

Inside the iframe, validate origin and schema:

```js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://shop.example.com") return;
  if (event.source !== window.parent) return;

  const message = event.data;

  if (
    message === null ||
    typeof message !== "object" ||
    message.type !== "OPEN_HELP"
  ) {
    return;
  }

  // Handle validated message.
});
```

Do not use `"*"` as `targetOrigin` for sensitive data. Do not trust a message solely because it arrived from an embedded frame; check origin, source, schema, size, and action authorization.

### 6.4. Direct scripts vs. iframes: comparison

| Embedding method | Privileges of external code | Primary boundary |
|---|---|---|
| Classic script | Runs in the embedding document's realm | Same JavaScript privileges as the page origin |
| Module script | Runs in the document's module graph; module fetch obeys CORS | Still holds the page realm's privileges upon execution |
| Cross-origin iframe | Document has its own origin | SOP isolates DOM; communication via permitted APIs |
| Image/pixel | Does not execute JavaScript | Sends requests and may expose metadata |
| Server-side integration | Code runs on the application's server | Vendor receives only data proactively sent by the server; browser does not call vendor directly per event |

Do not pick a script merely for quick integration. Evaluate the privilege level granted, the data received by the vendor, and the feasibility of using an iframe or server-side aggregation instead.

## 7. Tracking techniques without third-party cookies

### 7.1. Fingerprinting

Browser fingerprinting combines browser and device characteristics to generate a probabilistic identification signal. Signals may include:

- User agent or client hints.
- Screen size, viewport, and pixel ratio.
- Language, timezone, and locale settings.
- Fonts, canvas rendering, and WebGL capabilities.
- Audio processing characteristics.
- Hardware concurrency or device memory when exposed.
- Browser-supported APIs, codecs, and features.
- Timing characteristics or interaction behavior.

An individual attribute is rarely identifying on its own. Combined, the set can become rare and carry higher entropy.

Fingerprints are not immutable IDs: browser updates, device changes, privacy defenses, or virtualized environments can alter them. Still, tracking can use fingerprints to link sessions without cookies.

### 7.2. Canvas and WebGL fingerprinting

A page can draw shapes or render a scene and read back the output to observe differences across GPUs, drivers, fonts, and graphics pipelines. Subtle differences can contribute to a fingerprint.

Browsers may standardize, restrict, or add noise to certain APIs. Do not build device fingerprinting for "fraud protection" without a clear purpose, legal basis, retention limits, and a privacy impact assessment.

### 7.3. Audio fingerprinting

Some techniques generate or process audio signals and measure output differences across browser/hardware environments. This is a potential source of identifying signals, though results depend on browser, device, and privacy controls.

Do not confuse fingerprinting with granting microphone permission. Certain measurements can use the Web Audio API without recording from the microphone; exact permissions and API limits depend on the feature.

### 7.4. Link decoration

Link decoration appends identifiers or campaign parameters to URLs:

```text
https://shop.example.com/product/42?click_id=abc123
https://news.example.net/article?ref=abc123
```

The identifier can link a click from one site to another. When a user clicks the link, redirects or navigations carry the parameter to the next domain. The parameter can end up in logs, analytics, history, or referrers.

Never place access tokens, session secrets, email addresses, or personal data directly in URLs. Query strings can appear in history, server logs, monitoring, and referrers if policy allows.

### 7.5. Bounce tracking

Bounce tracking uses an intermediary domain in a navigation flow. The user clicks a link, passes through a tracker domain, and is redirected to the final destination. The tracker can record the visit, create/update storage in its own first-party context, or chain click identifiers.

Conceptual example:

```mermaid
flowchart LR
    A["news.example"] -->|"link with click id"| T["redirect.vendor"]
    T -->|"log and redirect"| B["shop.example"]
```

Some browsers detect bounce trackers and purge state or restrict access after suspicious redirects. Exact rules vary; applications should not rely on redirect domains to maintain persistent user identifiers across websites.

### 7.6. CNAME cloaking

A website may create a subdomain such as `metrics.shop.example.com` and configure a DNS CNAME pointing to a vendor's infrastructure. Requests appear on the surface like a first-party subdomain, even though they are operated by a tracking provider.

CNAME cloaking can weaken filters that rely solely on third-party hostnames. Browsers and privacy tools may use additional DNS checks, response behavior, or heuristics to detect it. Operationally, verify who controls the subdomain, TLS, logs, data, and configuration change rights.

### 7.7. ETag, cache, and side channels

HTTP cache validators such as `ETag` are designed to optimize caching. If a server assigns a unique value per client and reuses it across requests, `ETag` can become a linkable signal. Browser cache partitioning and privacy defenses can mitigate some cases.

Other techniques can combine IP, timing, cache behavior, redirects, or application-supplied identifiers. Not every cache or request metadata item is tracking; what matters is purpose, uniqueness, retention duration, and data linkability.

### 7.8. Server-side tracking

Applications can send events from the backend to analytics/advertising vendors. The browser does not necessarily call the vendor directly; the server sends data after receiving client events or processing business logic.

Server-side tracking can reduce the number of third-party scripts in the browser, but does not automatically make tracking more private. The backend can still transmit hashed emails, account IDs, IPs, events, and purchase metadata. Equivalent data minimization, pseudonymization, retention limits, and vendor governance remain necessary.

## 8. Storage partitioning and browser anti-tracking

### 8.1. What is partitioning?

Storage partitioning splits certain state by multiple keys, usually including the embedded origin and the open top-level site. The goal is to prevent the same third-party origin from using a shared storage area to track users across multiple websites.

For example, widget `https://widget.vendor.net` is embedded in two pages:

```text
https://shop.example.com
https://news.example.org
```

In a browser enforcing partitioning, the widget's storage inside `shop` can be isolated from its storage inside `news`. The vendor cannot assume a shared `localStorage`/cookie state across both contexts.

### 8.2. Types of state that can be partitioned or restricted

Depending on the browser, policies may apply to:

- Third-party cookies.
- `localStorage`/`sessionStorage` in embedded contexts.
- IndexedDB.
- Cache Storage and HTTP cache.
- Service Worker registrations.
- `BroadcastChannel` or related communication mechanisms.
- Certain storage access or identification APIs.

Not every browser partitions every API in the same way. Consult target browser documentation and test in real contexts.

### 8.3. Storage Access API

Some browsers provide the Storage Access API so an embedded document can request access to first-party state/cookies under certain conditions. The API may require user activation, prior interaction history, permissions, or specific policies.

Example checking support:

```js
if (document.hasStorageAccess) {
  const alreadyAllowed = await document.hasStorageAccess();
  console.log("Storage access granted:", alreadyAllowed);
}
```

To request permission, some browsers support `document.requestStorageAccess()` under qualifying conditions. Do not call it repeatedly to nag users; explain why the widget needs access and provide a fallback if denied.

### 8.4. Anti-tracking does not equal anonymity

Browsers can block cookies, partition storage, trim referrers, limit fingerprinting APIs, or purge bounce-tracker state. These measures make tracking harder but do not guarantee anonymity.

A website still knows when a user is logged in to a first-party account. The server still sees request metadata. If a user actively logs into the same account across multiple sites owned by the same organization, data can still be correlated by account ID.

### 8.5. Do not assume all browsers behave identically

The same flow can produce different results due to:

- Browser engine and version.
- Third-party cookie settings.
- Private/incognito mode.
- Tracking protection level.
- Extensions or enterprise policies.
- User interaction with the embedded site.
- Partitioning and granted exceptions.
- Top-level, iframe, or redirect context.

Test against a browser support matrix. Do not treat a single DevTools test as proof that all users experience the same behavior.

## 9. Tracking, Same-Origin Policy, CORS, and CSRF

These mechanisms address different questions.

### 9.1. SOP restricts cross-origin data reading

The Same-Origin Policy restricts scripts from one origin from reading the DOM or data of another origin. For example, JavaScript on `shop.example.com` cannot freely read the document inside a `bank.example.net` iframe.

SOP does not block all cross-origin requests. Browsers can still load images, scripts, stylesheets, submit forms, or navigate according to specific rules. Thus, a pixel can send a request to a tracker even though scripts on the page cannot read the pixel's response.

### 9.2. CORS controls response read access

CORS allows a server to declare which origins' JavaScript may read cross-origin responses. CORS is not a general filter preventing the browser from sending requests.

For example, a tracker can receive an image or beacon request even though the page cannot read the response. Therefore, "no `Access-Control-Allow-Origin`" does not mean the tracker never received the request.

### 9.3. CSRF involves automatically sent credentials

CSRF occurs when the browser automatically attaches credentials (usually cookies) to a request, causing the server to perform an unintended action. Third-party tracking and CSRF can both involve cross-site requests/cookies, yet their goals differ.

- Tracking collects or links behavior.
- CSRF abuses automatically sent credentials to perform actions.
- `SameSite` and CSRF tokens help mitigate CSRF.
- Blocking third-party cookies may reduce some tracking/credential flows, but does not replace CSRF defenses.

### 9.4. Third-party scripts can increase XSS/supply-chain risk

If a vendor script runs in the page origin, it can access much of the data that page JavaScript is allowed to read. A compromised vendor or malicious update can have an impact similar to a compromised first-party script.

That is why script inventories, CSP, SRI, vendor reviews, data minimization, and preferring iframes for sandboxed content are needed.

## 10. Impact on privacy and application security

Tracking can create multiple risks:

- **Cross-site profiling:** linking behavior across multiple websites.
- **Sensitive inference:** inferring interests, health, finances, location, or habits from URLs/events.
- **Data leakage:** query strings, DOM content, or form data sent to vendors unexpectedly.
- **Account correlation:** linking anonymous activity to logged-in accounts.
- **Supply-chain compromise:** vendor scripts or tag managers being compromised.
- **Cache/data mix-up:** caching personalized responses under the wrong key, leaking data between users.
- **Consent mismatch:** tags firing before user choice or after consent withdrawal.
- **Retention risk:** data kept too long or shared with multiple parties without a clear purpose.

Tracking is not inherently a security vulnerability by itself. It is a privacy and data governance concern, but it can introduce security vulnerabilities when third-party code is granted overly broad privileges or sensitive data is transmitted externally.

## 11. Reducing third-party tracking in applications

### 11.1. Inventory all external dependencies

List all:

- Scripts, modules, and tag managers.
- Image/pixel/beacon endpoints.
- Iframes, videos, maps, chats, and social widgets.
- Fonts, CDNs, analytics, and ad endpoints.
- SDKs loaded from packages or bundles.
- DNS CNAMEs and vendor-operated subdomains.
- Server-side event integrations.

For each vendor, record the purpose, data received, processing location, retention period, internal owner, disable switch, and fallback when the vendor is unavailable.

### 11.2. Data minimization

Send only necessary events. For example, view analytics can use route templates or page categories rather than full URLs containing email addresses, search terms, or tokens.

Before sending events, strip:

- Access tokens, session IDs, and sensitive query parameters.
- Emails, phone numbers, and identifying fields when unnecessary.
- Form contents or free-form user text.
- Unnecessary headers or metadata.
- Stable user IDs if only aggregate statistics are needed.

Pseudonymization is not anonymization. A hashed email can still link users and can be matched against auxiliary datasets if the value space is small.

### 11.3. Consent and preferences

When features or applicable laws require consent, ensure:

- Users are informed of purposes and vendor categories.
- Non-essential tags do not execute before a valid choice is made.
- Choices can be changed or withdrawn.
- Consent state is enforced consistently across page loads, SPA navigations, and background events.
- Consent is not treated as blanket approval for unrelated purposes.
- Declining does not break core functionality that does not depend on trackers.

Legal obligations depend on jurisdiction, data types, purposes, and party roles. Teams should work with privacy/legal teams to determine specific requirements.

### 11.4. Carefully evaluate self-hosting or proxying analytics

Self-hosting scripts can reduce direct requests to vendors, but does not remove risk if the code still collects and forwards the same data. A proxy server can also receive IPs and event metadata.

Evaluate the complete data flow: browser → application server → analytics processor. Self-hosting only changes where requests pass through; it does not automatically make data first-party-only or anonymous.

### 11.5. Prefer aggregate and privacy-preserving metrics

Whenever possible, use aggregated statistics, sampling, bounded retention, reduced timestamp granularity, and omit stable identifiers. Retain event-level data only when genuinely necessary and authorized.

Do not collect everything simply because you can. Define the metric first, then select the minimal data needed to compute it.

## 12. Security controls when embedding third-party resources

### 12.1. Content Security Policy

CSP allows restricting resource origins. Illustrative policy:

```http
Content-Security-Policy:
  default-src 'self';
  script-src 'self' 'nonce-random-value';
  img-src 'self' data:;
  connect-src 'self' https://api.example.net;
  frame-src https://support.example.net;
  object-src 'none';
  base-uri 'self';
```

CSP must be tailored to the application's actual resources. Avoid broadening allowlists with wildcards unnecessarily. Use nonces/hashes for appropriate scripts instead of broadly allowing all scripts from a shared domain.

Relevant directives:

| Directive | Restriction |
|---|---|
| `script-src` | Scripts permitted to load/execute |
| `img-src` | Images and pixels |
| `connect-src` | fetch, XHR, WebSocket, EventSource, `sendBeacon`, and related connections |
| `frame-src` | Embedded iframe sources |
| `worker-src` | Worker and service worker scripts |
| `object-src` | Plugin/object resources |
| `frame-ancestors` | Who is allowed to embed your page |

CSP can block a tracker if its endpoint is not in the allowlist. However, a policy is effective only when properly deployed without overly broad directives or bypasses via trusted scripts.

### 12.2. Subresource Integrity

SRI lets the browser verify the hash of external script/style resources:

```html
<script
  src="https://cdn.example.net/library-4.2.1.min.js"
  integrity="sha384-BASE64_HASH_FROM_RELEASE"
  crossorigin="anonymous"></script>
```

The hash must be generated from the exact release file. If the content changes, the browser refuses to load it. SRI suits versioned, immutable static resources; it is impractical for continuously changing URLs or tag managers that dynamically generate scripts.

SRI does not prevent a verified script from collecting data after execution. It helps detect when fetched content differs from the hash the application accepted.

### 12.3. Sandboxing iframes

Iframes can use the `sandbox` attribute to reduce privileges:

```html
<iframe
  src="https://widget.vendor.net/embed"
  sandbox="allow-scripts allow-forms"
  referrerpolicy="no-referrer"
  title="External widget">
</iframe>
```

Grant only the sandbox tokens needed. Combining `allow-scripts` and `allow-same-origin` on a same-origin iframe can substantially weaken sandboxing; understand the impact before using it.

Sandboxing does not replace message validation, CSP, or reviewing outbound data.

### 12.4. Referrer-Policy

Reduce URL data sent to other sites:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

Or if no referrer is needed:

```http
Referrer-Policy: no-referrer
```

Do not put secrets in URLs in the first place. `Referrer-Policy` reduces only one leakage channel; URLs can still appear in history, logs, or the website's own telemetry.

### 12.5. Permissions Policy

If an embed does not need camera, microphone, geolocation, or other powerful features, restrict them with `Permissions-Policy`:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

The policy limits certain device permissions for the document/frame. It does not stop pixels or scripts from sending analytics requests.

### 12.6. Controlling tag managers

Tag managers can add scripts without modifying application code. Therefore, container publish permissions are equivalent to code deployment privileges into the page.

- Restrict editors/publishers.
- Enable review and approval for changes.
- Use preview/staging environments.
- Track versions and maintain rollback capability.
- Document the vendor, trigger, and data sent by each tag.
- Do not allow tags to arbitrarily read sensitive forms or DOM content.
- Verify that CSP actually constrains newly added tags.

## 13. Designing applications to minimize tracking

A practical workflow:

1. Map the data flow across the page, iframes, vendor scripts, and backend.
2. Classify events/data by sensitivity level.
3. Define measurement goals and required metrics.
4. Choose first-party or aggregate approaches when they meet the goals.
5. Enable only necessary vendors in the right contexts.
6. Configure consent/preferences as required.
7. Apply appropriate CSP, SRI, sandboxing, and `Referrer-Policy`.
8. Inspect actual requests in DevTools.
9. Test in browsers with third-party cookie blocking and storage partitioning.
10. Monitor vendor changes, endpoints, and retention post-release.

### 13.1. Example: analytics without full URLs

Avoid sending URLs containing sensitive queries:

```js
// Avoid: query may contain email, token, or search text.
sendAnalytics({
  url: location.href
});
```

Instead, map routes to predefined page names:

```js
const pageNames = {
  "/": "home",
  "/products": "product-list",
  "/checkout": "checkout"
};

sendAnalytics({
  page: pageNames[location.pathname] || "other"
});
```

Do not send raw paths if paths can contain account IDs, emails, or identifiers. Map routes to a schema and send only properties required for the metric.

### 13.2. Do not feed form data into tags automatically

Avoid letting tag managers automatically scrape all inputs or DOM text. If submit events are needed, construct an explicit payload containing only the event name and allowlisted attributes. Never send passwords, OTPs, payment data, or free-form user input.

### 13.3. Verify behavior after consent changes

When a user withdraws consent, the application must stop corresponding tags, block new events, handle identifiers per policy, and delete state if required by obligations or design. Merely hiding the banner does not stop already-running scripts.

## 14. Local lab: observing third-party requests

The lab uses two distinct loopback hosts to represent two different sites in a local environment:

- Main page: `http://localhost:8080`.
- Simulated tracker: `http://127.0.0.1:8081`.

These two hosts are cross-site and cross-origin. The lab demonstrates classic scripts, pixels, iframes, and cookies in an embedded context. The browser may block third-party cookies; that is a valid outcome to observe.

Run this lab only locally under your control. The demo page sends synthetic title/path values to the local tracker to observe requests; never use real URLs or personal data.

### 14.1. Create `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Local third-party tracking lab</title>
</head>
<body>
  <h1>Third-party tracking lab</h1>
  <p id="status">Đang tải tài nguyên demo...</p>
  <p>Host page: <strong id="page-origin"></strong></p>

  <h2>Classic script</h2>
  <p id="script-result">Tracker script chưa chạy.</p>

  <h2>Image pixel</h2>
  <img
    id="tracker-pixel"
    src="http://127.0.0.1:8081/pixel?event=page-view"
    width="1"
    height="1"
    alt="">

  <h2>Cross-site iframe</h2>
  <iframe
    src="http://127.0.0.1:8081/frame"
    title="Local tracker frame"
    width="320"
    height="100"
    referrerpolicy="origin"></iframe>

  <h2>Quan sát</h2>
  <p>Hãy xem Network tab và terminal chạy tracker server để biết request nào đã tới server.</p>

  <script>
    document.getElementById("page-origin").textContent = location.origin;
  </script>

  <!-- Script tải từ tracker nhưng chạy trong page realm của host page. -->
  <script src="http://127.0.0.1:8081/tracker.js"></script>
</body>
</html>
```

### 14.2. Create `tracker.js`

```js
const result = document.getElementById("script-result");

result.textContent =
  "Third-party script đã chạy trong page origin: " + location.origin;

console.info("Tracker script context:", {
  pageOrigin: location.origin,
  title: document.title,
  path: location.pathname
});

// Chỉ gửi dữ liệu giả lập tới tracker local để quan sát request.
function reportPageView() {
  const beacon = new Image();
  beacon.src =
    "http://127.0.0.1:8081/collect?title=" +
    encodeURIComponent(document.title) +
    "&path=" +
    encodeURIComponent(location.pathname);
}

// Chờ response pixel trước khi gửi request tiếp theo để quan sát cookie nếu browser chấp nhận.
const pixel = document.getElementById("tracker-pixel");
if (pixel && !pixel.complete) {
  pixel.addEventListener("load", reportPageView, { once: true });
  pixel.addEventListener("error", reportPageView, { once: true });
} else {
  reportPageView();
}
```

This script is loaded from the tracker host yet executes in the context of the embedding page. In real applications, third-party scripts can read additional DOM/storage accessible to page JavaScript; the lab sends only synthetic title and pathname values.

### 14.3. Create `server.mjs`

```js
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";

const hostHtml = await readFile(
  new URL("./index.html", import.meta.url)
);
const trackerJs = await readFile(
  new URL("./tracker.js", import.meta.url)
);

const hostServer = createServer((req, res) => {
  if (req.url !== "/" && req.url !== "/index.html") {
    res.writeHead(404).end("Not found");
    return;
  }

  res.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store"
  });
  res.end(hostHtml);
});

const trackerServer = createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1:8081");

  if (url.pathname === "/tracker.js") {
    res.writeHead(200, {
      "Content-Type": "text/javascript; charset=utf-8",
      "Cache-Control": "no-store"
    });
    res.end(trackerJs);
    return;
  }

  if (url.pathname === "/pixel") {
    res.writeHead(200, {
      "Content-Type": "image/svg+xml",
      "Cache-Control": "no-store",
      "Set-Cookie":
        "tracker_demo=local-test; Path=/; SameSite=None; Secure; HttpOnly"
    });
    res.end(
      '<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"></svg>'
    );
    return;
  }

  if (url.pathname === "/frame") {
    res.writeHead(200, {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store",
      "Set-Cookie":
        "tracker_frame=local-test; Path=/; SameSite=None; Secure; HttpOnly"
    });
    res.end(
      "<!doctype html><html><body><p>Tracker iframe origin: " +
      "http://127.0.0.1:8081</p><p>Kiểm tra cookie ở request tiếp theo " +
      "trong terminal server.</p></body></html>"
    );
    return;
  }

  if (url.pathname === "/collect") {
    console.log("Tracker request:", {
      query: Object.fromEntries(url.searchParams.entries()),
      cookie: req.headers.cookie || "(no cookie sent)",
      referrer: req.headers.referer || "(no referrer)"
    });
    res.writeHead(204, { "Cache-Control": "no-store" });
    res.end();
    return;
  }

  console.log("Tracker resource request:", {
    path: url.pathname,
    cookie: req.headers.cookie || "(no cookie sent)"
  });
  res.writeHead(404).end("Not found");
});

hostServer.listen(8080, "127.0.0.1", () => {
  console.log("Host page: http://localhost:8080");
});

trackerServer.listen(8081, "127.0.0.1", () => {
  console.log("Tracker:   http://127.0.0.1:8081");
});
```

### 14.4. Run the lab

In the directory containing the three files, run:

```bash
node server.mjs
```

Open `http://localhost:8080`. If the browser cannot connect to `localhost` due to resolution, check whether `localhost` resolves to IPv4 or IPv6 and adjust the server's bind address in your local environment.

### 14.5. Observe requests

1. Open DevTools → Network and enable Preserve log.
2. Load the host page.
3. Filter requests by `127.0.0.1:8081`.
4. Observe requests to `tracker.js`, `pixel`, `frame`, and `collect`.
5. Check the Initiator column to see which resource initiated each request.
6. Open request headers to inspect `Referer` and `Cookie` if sent by the browser.
7. Check the server terminal to see which query, cookie, and referrer the tracker received.
8. Reload in a profile allowing third-party cookies and in a profile blocking them; compare the `Cookie` header.
9. Try blocking tracker requests via DevTools Request blocking or a privacy extension in the lab environment.
10. Clear site data for both hosts and rerun to observe cookie state.

If cookies do not appear, it may be due to third-party cookie blocking, cookie policy, or `Secure` cookie behavior in the local environment. `SameSite=None; Secure` is a condition required for cookies in cross-site contexts, but it does not force browsers to accept third-party cookies.

### 14.6. Test tracking-reduction controls

After observing the baseline, try:

- Removing the `<script>` tag and seeing whether the tracker can still read `title`/`path` from the page.
- Removing the pixel and seeing whether the `page-view` request still fires.
- Removing the iframe and checking frame requests.
- Adding a CSP allowing scripts, images, frames, and connections only to required origins; verify tracker resources are blocked.
- Trying a stricter `Referrer-Policy` and comparing the `Referer` header.
- Testing in a browser profile with tracking protection or third-party cookie blocking.
- Verifying the page continues to work when the tracker fails to load.

This lab does not simulate full fingerprinting, redirect tracking, CNAME cloaking, or every browser policy. It only demonstrates a subset of observable requests and script/iframe/cookie boundaries.

## 15. Third-party tracking review checklist

Before shipping a vendor or tracker to production:

1. **Purpose:** What is the specific purpose of the tracker?
2. **Owner:** Who owns the integration and who is responsible for reviewing it?
3. **Inventory:** Are all loaded scripts, pixels, iframes, SDKs, and endpoints known?
4. **Data:** Do requests send URLs, referrers, user IDs, emails, IPs, or DOM content?
5. **Cookie:** Are there third-party cookies? What are `SameSite`, `Secure`, `HttpOnly`, expiry, and partitioning?
6. **Storage:** Does the vendor use `localStorage`, IndexedDB, Cache Storage, or service workers?
7. **Script privilege:** Does the script run in the page realm or in its own iframe origin?
8. **CORS/SOP:** Does the application understand requests can be sent even when responses cannot be read?
9. **Consent:** Which tags require consent, and do they respect preference states?
10. **Retention:** How long is data retained, and can it be deleted?
11. **Sharing:** Does the vendor share data with subprocessors or other partners?
12. **CSP:** Is the allowlist minimal and tested?
13. **SRI:** Do external static scripts have integrity hashes where appropriate?
14. **Referrer:** Are URL/referrer leakages minimized?
15. **Sandbox:** Can embedded content use a sandboxed iframe instead of a direct script?
16. **Fallback:** Does the page work if the tracker is blocked or the vendor experiences an outage?
17. **Update:** Are tag manager changes, versions, and endpoint updates monitored?
18. **Testing:** Has it been tested across different browsers, private modes, cookie blocking, and storage partitioning?
19. **Data minimization:** Can aggregate events or route names be used instead of full URLs?
20. **Incident response:** Is there a quick way to disable the vendor if its script or account is compromised?

## 16. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Third-party tracking only uses cookies." | Pixels, scripts, iframes, fingerprinting, link decoration, and server-side events can also track. |
| "Cross-origin is always third-party." | Two subdomains can be cross-origin yet same-site. |
| "Without CORS headers, a tracker cannot receive requests." | CORS mainly controls reading responses; many cross-origin requests are still sent. |
| "HttpOnly prevents server tracking." | `HttpOnly` only stops JavaScript from reading cookies; the browser still sends matching cookies. |
| "SameSite=None guarantees third-party cookies work." | Browsers may block or partition cookies per privacy policy. |
| "Blocking third-party cookies means anonymity." | Fingerprinting, account logins, IPs, and server-side data can still link activity. |
| "A script loaded from a CDN runs in the CDN's origin." | Classic scripts normally run in the realm and privileges of the embedding document. |
| "A cross-origin iframe can read the parent DOM." | SOP restricts DOM access; communication requires APIs like `postMessage` with origin checks. |
| "Pixels don't run JavaScript, so they carry no privacy risk." | Pixels still send requests and can expose URLs, referrers, cookies, or metadata. |
| "Self-hosting analytics automatically makes data private." | Data flows, identifiers, and retention still determine the risk. |
| "Hashed emails are anonymous data." | Hashes can be matched and linked; they are typically only pseudonymous identifiers. |
| "CSP blocks all tracking." | CSP restricts sources and request types; data can still be sent to allowed endpoints or first-party servers. |
| "SRI prevents a script from collecting data." | SRI verifies content matches a hash; a valid script can still perform tracking. |
| "A consent banner means valid consent was obtained." | Actual tag execution, purposes, choices, and withdrawal mechanisms must be enforced as required. |
| "Storage partitioning blocks all correlation." | It restricts certain shared state; fingerprinting and account-level correlation still remain. |

## 17. Review questions

1. What is third-party tracking?
2. How do origin and site differ?
3. Why can two subdomains be cross-origin yet same-site?
4. Under what conditions are third-party cookies sent?
5. How do `SameSite` `Strict`, `Lax`, and `None` differ?
6. Does `HttpOnly` prevent the server from receiving cookies?
7. What problem do CHIPS/Partitioned cookies solve?
8. Why can a tracking pixel send a request without CORS?
9. In which origin does a classic third-party script execute?
10. How is a cross-origin iframe protected by SOP?
11. Why must `postMessage` validate `event.origin` and `event.source`?
12. What signals can fingerprinting combine?
13. How do link decoration and bounce tracking differ?
14. How does CNAME cloaking alter how a tracker appears?
15. What kind of correlation does storage partitioning restrict?
16. Does the Storage Access API automatically grant storage access?
17. How do the goals of tracking differ from CSRF and XSS?
18. What risks do CSP and SRI mitigate, and what are their limitations?
19. Why does server-side analytics still require data minimization?
20. What should be observed in DevTools when reviewing a tracker?

**Guided answers:** (1) Collecting/correlating activity across multiple websites or contexts. (2) Origin consists of scheme/host/port; site is typically based on scheme and registrable domain. (3) Ports/subdomains can differ in origin while the registrable domain and scheme remain the same. (4) The cookie matches domain/path/attributes and browser policy permits it in that context. (5) `Strict` restricts cross-site; `Lax` allows certain top-level safe navigations; `None` allows cross-site if `Secure` and policy allow. (6) No; `HttpOnly` only stops JavaScript from reading the cookie. (7) Separating cookie state by top-level site. (8) SOP/CORS do not block all requests; image requests can be sent without the page reading the response. (9) The realm of the embedding document. (10) SOP restricts DOM reads between the two origins. (11) To prevent forged messages or messages from unintended frames. (12) Browser/OS features, canvas, WebGL, timezone, locale, viewport, and other signals. (13) Link decoration puts an ID in the URL; bounce tracking uses an intermediary domain and redirects. (14) A first-party subdomain can point via DNS to a vendor. (15) Sharing third-party state across multiple top-level sites. (16) No; the API is conditional and may require user activation/permission. (17) Tracking links behavior; CSRF abuses auto-sent credentials; XSS executes unintended scripts. (18) CSP restricts resource sources/types; SRI checks static content integrity; neither replaces code/data-flow review. (19) The backend can still transmit identifiers and sensitive events to vendors. (20) Initiator, URL, headers, cookies, referrer, responses, storage, and requests when trackers are blocked.

## 18. References

- [W3C — SameSite Cookies](https://datatracker.ietf.org/doc/html/draft-ietf-httpbis-rfc6265bis): Cookie model and `SameSite` in HTTP.
- [MDN — Third-party cookies](https://developer.mozilla.org/en-US/docs/Web/Privacy/Guides/Third-party_cookies): Third-party cookies, privacy controls, and partitioning.
- [MDN — Cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Cookies): Cookie attributes and how browsers send cookies.
- [MDN — CHIPS](https://developer.mozilla.org/en-US/docs/Web/Privacy/Guides/Privacy_sandbox/Partitioned_cookies): Partitioned cookies and top-level site keys.
- [W3C — Storage Access API](https://privacycg.github.io/storage-access/): Mechanism for embedded documents to request storage access.
- [MDN — Storage partitioning](https://developer.mozilla.org/en-US/docs/Web/Privacy/Guides/State_Partitioning): Partitioning browser state in third-party contexts.
- [MDN — Web security](https://developer.mozilla.org/en-US/docs/Web/Security): SOP, CORS, and web security mechanisms.
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP): Restricting sources of scripts, images, frames, and connections.
- [MDN — Subresource Integrity](https://developer.mozilla.org/en-US/docs/Web/Security/Subresource_Integrity): Verifying external resources with cryptographic hashes.
- [MDN — Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Referrer-Policy): Controlling referrer information.
- [W3C — Web Application Security and Privacy](https://www.w3.org/TR/): Web standards related to privacy and security.
- [OWASP — Third Party JavaScript Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Third_Party_Javascript_Management_Cheat_Sheet.html): Managing third-party JavaScript risks.
- [OWASP — Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html): Implementing CSP and reducing script injection risks.

**Connection to the web security model:** Third-party tracking leverages requests, cookies, storage, scripts, iframes, and device signals to correlate activity. Origin/SOP restrict data read access, while site/`SameSite` and storage partitioning affect how state is shared in cross-site contexts. CORS does not prevent every request from being sent; `HttpOnly` does not prevent servers from receiving cookies; blocking cookies does not eliminate fingerprinting or server-side tracking. Control vendor scripts, minimize data, apply appropriate CSP/SRI/`Referrer-Policy`, and verify actual requests.
