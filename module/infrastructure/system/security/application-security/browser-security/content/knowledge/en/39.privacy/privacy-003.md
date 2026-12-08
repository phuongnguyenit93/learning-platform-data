# First-party context: understanding first-party context in the browser

**Chapter:** Privacy  
**Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyze security boundaries between the browser, origin, cookie, and web application to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practice defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

**First-party context** describes the situation in which a website is visited directly as the primary site in a browser tab or window. When that same website is embedded inside another website's page, it operates in a third-party context. The browser uses this context to enforce rules around cookies, storage, tracking prevention, and data access.

The first-party concept is not synonymous with same-origin. Two subdomains can have different origins yet still belong to the same site; a resource may be same-origin with an iframe while that iframe runs in a third-party context because the top-level site is a different website. This is a critical distinction when designing sessions, embedded login, analytics, widgets, and authentication flows.

First-party context is also not a badge certifying that a website is secure or privacy-respecting. A directly opened website can still track users, over-collect data, suffer from XSS, or leak data. The goal of this lesson is to understand how the browser classifies contexts, what data is shared across contexts, and how to design cookies/storage to reduce unintended tracking.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish origin, site, top-level site, first-party context, and third-party context.
2. Explain schemeful same-site and why same-site does not mean same-origin.
3. Analyze cookies by host, `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, and `Partitioned`.
4. Distinguish first-party cookies, third-party cookies, and partitioned cookies (CHIPS).
5. Describe how browsers partition storage by top-level site and the limits of this mechanism.
6. Understand the role of the Storage Access API when embedded content needs access to unpartitioned state.
7. Identify tracking via cookies, storage, URL decoration, redirect/bounce, and fingerprinting.
8. Design sessions, embedded widgets, analytics, and logins following the data minimization principle.
9. Combine SOP, CORS, CSRF, CSP, Permissions Policy, and Referrer Policy to protect embedded contexts.
10. Verify cookie/storage behavior in the browser using a localhost lab and a test matrix.

## 2. Concepts to keep separate

### 2.1. Origin is the tuple of scheme, host, and port

An origin is defined by scheme, host, and port. Examples:

| URL | Origin | Relationship |
| --- | --- | --- |
| `https://shop.example.test` | `https://shop.example.test:443` (default port) | Origin A |
| `https://shop.example.test/account` | `https://shop.example.test:443` | Same origin A |
| `https://shop.example.test:8443` | `https://shop.example.test:8443` | Different origin due to port |
| `http://shop.example.test` | `http://shop.example.test:80` | Different origin due to scheme |
| `https://api.example.test` | `https://api.example.test:443` | Different origin due to host |

SOP uses origin to restrict scripts from accessing the DOM, storage, and responses of another origin. CORS can allow JavaScript to read certain cross-origin HTTP responses; `postMessage` is an explicit communication API between browsing contexts and still requires validating origin/source as well as the message schema.

### 2.2. Site and schemeful same-site

In the context of cookies and many privacy mechanisms, browsers also evaluate **site**. For standard hostnames, site is typically derived from the scheme and registrable domain (usually eTLD+1 per the Public Suffix List). Port does not participate in site calculation.

Example with `https://example.test`:

- `https://shop.example.test` and `https://id.example.test` are cross-origin yet typically same-site.
- `https://example.test:8443` differs in origin due to port yet remains same-site.
- `http://shop.example.test` and `https://id.example.test` belong to different schemeful sites because the scheme differs.
- `https://other.test` is cross-site.

This is a practical explanation. Special hostnames such as `localhost`, IP literals, and public suffixes follow dedicated rules; do not compute eTLD+1 manually by taking the last two labels of a hostname. Browsers may also apply differing policy details across certain APIs.

### 2.3. Top-level site and browsing context

The **top-level site** is the site of the primary navigation page currently displayed in the tab. An iframe or subresource is evaluated in relation to this top-level site.

Example:

```text
Top-level page: https://news.example.test
  ├── script: https://news.example.test/app.js
  ├── iframe: https://login.identity.test/widget
  └── image: https://metrics.vendor.test/pixel

Top-level page: https://identity.test
  └── document: https://identity.test
```

When a user opens `identity.test` directly, the identity site is in a first-party context. When `identity.test` is embedded inside `news.example.test`, it is in a third-party context relative to that top-level site. A page can contain resources from many sites; a resource does not automatically become first-party just because it is loaded by a trusted website.

### 2.4. First-party context is not first-party data

Two concepts are frequently conflated:

- **First-party context:** how the browser classifies a site when it is the primary page or accessed within the same-site context.
- **First-party data:** data an organization collects directly from user interactions with its own service, as defined by product definitions and policies.
- **Third-party context/data:** the context or data associated with another site/party during embedding, advertising, analytics, or integrations.

Data collected by a website itself in a first-party context can still be sensitive and requires defined purposes, access controls, retention limits, and transparent notices. The browser does not judge the legality or ethics of tracking solely based on context.

## 3. Distinguishing first-party and third-party contexts

### 3.1. Direct access and embedded content

A site is first-party when the user navigates directly to it and it becomes the top-level site. When the same site appears inside an iframe, image, script, or request of a different top-level site, it may be handled in a third-party context.

Examples:

| Action | Context of `identity.test` |
| --- | --- |
| User opens `https://identity.test/login` in a tab | First-party |
| `shop.test` embeds `https://identity.test/widget` in an iframe | Third-party |
| `shop.test` loads an image from `identity.test` | Third-party request |
| `identity.test` performs a top-level redirect to `shop.test` | After navigation, `shop.test` is the top-level site |

Top-level navigation to another site changes the top-level site. Browsers may handle cookies in top-level navigations differently from cookies in iframe/subresource requests.

### 3.2. Same-site requests are not always first-party context

`https://shop.example.test` and `https://id.example.test` are typically same-site yet cross-origin. An iframe from `id.example.test` embedded in `shop.example.test` may still be considered same-site for `SameSite` cookies, while SOP still treats the two origins as distinct. Conversely, an iframe `https://identity.other.test` is cross-site relative to the main page.

Therefore, when debugging a request, ask separately:

1. Are the two URLs same-origin?
2. Are the two URLs same-site under schemeful site rules?
3. Is the resource a top-level document or an embedded subresource?
4. Which `SameSite`, partitioning, and browser cookie policies apply?
5. Under which origin and top-level site is storage being accessed?

Do not use a single "same-site" answer to infer that CORS, DOM access, cookie scope, and storage access all behave identically.

### 3.3. Redirects and bounce tracking

Some tracking systems navigate users through an intermediary domain and back to the landing page. The intermediary domain may attempt to create or read state while it briefly acts as the top-level site, then link information via URL parameters or redirect chains. This is commonly known as bounce tracking.

Browsers may apply tracking prevention to purge or restrict state for domains exhibiting bounce behavior. Handling depends on the browser and version; applications should not rely on intermediary redirects to persist user identifiers across websites.

Safe design: use purposeful redirects, exact callback URI allowlists, strip unnecessary parameters, do not place long-lived tokens in URLs, and avoid redirect chains across multiple trackers.

### 3.4. Ancestor chains in nested iframes

It is not only the immediate parent frame that affects context. With nested iframes, the browser may examine the entire ancestor chain when determining `site-for-cookies` and certain state-access rights. For example, `widget.example.test` sits inside an iframe of `portal.example.test`, which is itself embedded inside `host.other.test`; the full browsing context tree can cause requests to be treated as cross-site. Do not deduce `SameSite` solely from the child iframe URL and the top-level URL while ignoring intermediate ancestors.

When debugging, record the full chain top-level document → parent iframe → child iframe, along with the scheme/site of each node. Test both nested iframes and direct top-level navigation; ancestor policies, `sandbox`, and Permissions Policy can also constrain a child frame's capabilities.

## 4. Cookies in first-party and third-party contexts

### 4.1. Cookies are sent based on domain, path, and context

Cookies are not partitioned by port like origins. Cookies are selected based on domain/host, path, `Secure`, expiry, and `SameSite` rules; browsers also apply separate third-party cookie policies. Consequently, two applications on different ports of the same host can share cookies if domain/path match, even though they are two distinct origins.

If the `Domain` attribute is omitted, the cookie is a host-only cookie and is sent only to the host that created it. If `Domain=example.test` is specified, the cookie can be sent to matching subdomains. The `Path` attribute restricts request paths but is not a strong security boundary between applications on the same host.

First-party cookies are typically set when the user is on the issuing site. Third-party cookies can be set/read when that site is embedded inside another top-level site. Browsers may block, partition, or restrict third-party cookies according to settings and tracking prevention.

### 4.2. SameSite and schemeful site

`SameSite` determines whether a cookie is sent in certain cross-site requests:

| Value | General behavior | When to use |
| --- | --- | --- |
| `Strict` | Sent only in same-site contexts | Sensitive sessions that need not accompany navigations from external sites |
| `Lax` | Sent in same-site contexts and certain top-level safe cross-site navigations | Common choice for first-party sessions |
| `None` | Allows sending in cross-site contexts if other conditions hold | Embedded integrations genuinely requiring cross-site cookies; must pair with `Secure` |

`SameSite` is evaluated by site, not origin. Subdomains with the same scheme and registrable domain can be same-site even though they are cross-origin. Details such as top-level navigation, HTTP method, and redirect chains affect the outcome; test in real browsers instead of guessing from an isolated URL.

`SameSite` is a CSRF mitigation layer, not a substitute for CSRF tokens and authorization. A same-site request from a compromised subdomain can still carry cookies to the main application. Nor should you set `SameSite=None` merely to fix an embedded login error without a clear cross-site requirement.

### 4.3. First-party session cookies

For primary application sessions, prefer host-only cookies with `Secure`, `HttpOnly`, `Path=/`, and an appropriate `SameSite` attribute. The `__Host-` prefix enforces `Secure`, `Path=/`, and no `Domain` in browsers supporting the prefix.

Example response header for a session:

```http
Set-Cookie: __Host-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

The server must generate random session IDs, rotate them after login or privilege changes, enforce idle/absolute expiration, revoke on logout, and protect the session store. Do not place long-lived access tokens in URLs or `localStorage` merely to share them across subdomains.

If a product requires cross-site callbacks such as certain SSO or payment flows, evaluate the exact request method and navigation. Use `SameSite=None; Secure` only when needed, combined with `state`/`nonce` against login CSRF and redirect URI allowlists.

### 4.4. Broad domains expand blast radius

A cookie with `Domain=example.test` can be sent to many subdomains. If a legacy subdomain, tenant host, or marketing service is compromised, a domain-wide cookie widens the impact. For primary sessions, prefer host-only cookies and the `__Host-` prefix.

Cookies are not isolated by port. If multiple applications of differing trust levels run on the same hostname on different ports, they can collide over cookies sharing domain/path/name. Separate hostnames/origins by trust boundary and do not use cookies as the sole access-control mechanism.

### 4.5. First-party cookies still require protection

First-party cookies can be stolen or abused via XSS, session fixation, CSRF, log leaks, malicious browser extensions, or server compromise. `HttpOnly` reduces JavaScript's ability to read cookies, but does not stop XSS from making authenticated requests under the user's session. `Secure` protects transmission over insecure transport; `SameSite` reduces certain cross-site requests; no attribute replaces server-side authorization.

Do not use cookies to store plaintext sensitive data. Store an opaque identifier and keep sensitive state on the server. Avoid embedding mutable PII, roles, or permissions directly in cookies without proper integrity/rotation controls.

### 4.6. Third-party cookies and CHIPS/Partitioned cookies

Traditional third-party cookies can allow a provider to receive the same identifier when embedded across multiple top-level sites. This is a common mechanism for cross-site tracking. Browsers currently apply varying policies: default blocking, privacy-mode restrictions, requiring user choice, or applying additional tracking prevention. Do not assume every browser follows the same timeline or cookie-blocking behavior.

CHIPS (Cookies Having Independent Partitioned State) allows certain cross-site cookies to be partitioned by top-level site. A cookie marked `Partitioned` can hold separate state when the same embedded provider appears on different websites. Example header:

```http
Set-Cookie: __Host-widget-session=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=None; Partitioned
```

A partitioned cookie still belongs to the embedded site, but its state is separated by top-level site. It is useful for widgets needing per-embedding-website sessions, such as a shopping cart or support session on a partner site. It does not create a shared cross-site identifier, nor does it turn a widget into trusted code.

CHIPS requires browser support and appropriate policies. `Partitioned` is not a way to re-enable unrestricted third-party cookies. Check compatibility and fallbacks; if unsupported, the design must still operate safely when the cookie is not sent.

### 4.7. `document.cookie` does not reveal the full cookie jar

JavaScript can only read cookies without `HttpOnly` that match the host/path/context. Not seeing a cookie in `document.cookie` may be caused by `HttpOnly`, `SameSite`, third-party blocking, partitioning, expiry, or domain/path mismatch. Absence in `document.cookie` does not mean the server definitely will not receive the cookie; conversely, seeing a cookie in script does not prove the server will receive it on every request.

Use DevTools → Application/Storage → Cookies and Network request headers to distinguish stored cookies from cookies actually transmitted. Do not log cookie values in the console or share screenshots containing session IDs.

## 5. Storage and partitioning by top-level site

### 5.1. Origin storage and top-level context

APIs such as `localStorage`, IndexedDB, Cache Storage, and Service Workers are commonly described as origin-scoped. However, in third-party contexts, browsers can partition or restrict state by top-level site so an embedded origin cannot use the same storage identifier across all websites embedding it.

A practical mental model is that the storage key may include both the frame's origin and the main page's top-level site. For example, the same `widget.vendor.test` embedded on `shop.example.test` and `news.example.test` may receive two separate storage areas. When the user opens `widget.vendor.test` directly at the top level, the browser may use a different first-party area.

This is a browser privacy direction, not a universal compatibility assumption across every API/browser/version. Partitioning policies, quotas, eviction, and persistence may differ. Applications must not rely on third-party storage to hold sessions or synchronize state across websites.

### 5.2. Types of state to review

| API/state | Used for | Privacy/security questions |
| --- | --- | --- |
| `localStorage` | Key/value state persisting across sessions | Does it need to be stored in an embedded context? Can XSS read it? |
| `sessionStorage` | Per-tab/session state | Is it being used as a long-lived identifier? |
| IndexedDB | Structured/offline data | Is it partitioned by top-level site? Does it contain personal data needing purge? |
| Cache Storage | App-managed responses | Are responses cached per user/tenant? |
| Service Worker | Intercepts requests within scope | Are scope and storage context appropriate? Are sensitive responses cached? |
| HTTP cache/network state | Cached responses and connection states | Does the browser apply network partitioning by top-level site? |
| BroadcastChannel | Messaging across matching origin/storage partition contexts | Could it unintentionally broadcast data across unwanted contexts? |

Do not lump everything together as "browser storage." Each API has its own scope, partitioning, and lifecycle. Consult API documentation and the browser support matrix before relying on specific behavior.

### 5.3. Storage partitioning reduces cross-site linkability

When a browser partitions storage by top-level site, the same embedded provider cannot easily read the same local state when embedded across different websites. This reduces certain forms of tracking based on shared cookie/storage identifiers.

Partitioning does not eliminate all tracking vectors. A provider can still receive requests and observe IP/network metadata, user agent hints, referrers (if policy allows), URL parameters, access timing, or fingerprinting signals. First-party websites can also collect identifiers themselves and share data server-side. Partitioning is a privacy layer, not anonymity.

### 5.4. First-party data can still leak

State stored in a first-party context can be read by same-origin scripts, extensions, malware, users sharing a device, or via a compromised backend. XSS can read `localStorage`/IndexedDB and call APIs under the current session. Cache Storage can retain personalized responses if a Service Worker caches improperly.

For sessions and sensitive data, prefer server-side storage and `HttpOnly` cookies. Store only necessary data client-side, avoid storing long-lived secrets, set TTLs, and clear on logout/account switch. Protect the DOM with CSP/Trusted Types and validate all inputs rendered into the UI.

## 6. When embedded content needs state: Storage Access API and FedCM

### 6.1. Do not re-open third-party state by default

An embedded widget may need to know whether the user is signed in with a provider. Previously, many systems relied on third-party cookies shared across websites. Browser tracking prevention and third-party cookie restrictions make that flow unreliable.

Before requesting access to unpartitioned state, evaluate whether the widget truly needs to recognize the same account across multiple top-level sites. Alternatives include:

- Separate sessions per top-level site using partitioned cookies (CHIPS).
- Protected top-level redirect/popup flows with `state` and `nonce`.
- Short-lived capability tokens issued by the backend for the specific purpose.
- FedCM for browser-supported federated login use cases.
- Server-to-server APIs for data that does not require browser cookies.

Do not request unpartitioned state access solely to preserve an analytics identifier or link tracking histories across websites.

### 6.2. Storage Access API

The Storage Access API enables an embedded document to request access to certain first-party state—typically unpartitioned cookies—according to browser policy. Common APIs are `document.hasStorageAccess()` and `document.requestStorageAccess()`.

Access requests may depend on user activation, prior first-party interaction history with the embedded site, browser settings, Permissions Policy, sandboxing, and user decisions. The API may be denied or unsupported; the application must have a working fallback that does not require this permission.

Illustrative example:

```javascript
async function checkEmbeddedCookieAccess() {
  if (!document.hasStorageAccess) {
    return { supported: false, access: false };
  }

  return {
    supported: true,
    access: await document.hasStorageAccess()
  };
}

async function requestEmbeddedCookieAccess() {
  if (!document.requestStorageAccess) {
    throw new Error("Storage Access API is unavailable");
  }

  // Call from a user interaction handler, e.g., button click.
  await document.requestStorageAccess();
  return document.hasStorageAccess();
}

document.querySelector("#enable-account-widget").addEventListener(
  "click",
  async () => {
    try {
      const access = await requestEmbeddedCookieAccess();
      document.querySelector("#status").textContent =
        access ? "Cookie access granted" : "Cookie access not available";
    } catch {
      document.querySelector("#status").textContent =
        "Cookie access was denied; continue in partitioned mode";
    }
  }
);
```

Do not call the request automatically when the iframe loads. Explain why the widget needs access, let the user actively click a button, handle denials gracefully, and do not lock core features if access is not granted. If the iframe is sandboxed, check appropriate tokens such as `allow-storage-access-by-user-activation`; do not drop sandboxing broadly just to make the API work.

The Storage Access API and its extensions evolve across browsers and specifications. Check target browser documentation to learn which state is granted and what conditions apply; do not extrapolate cookie access into permission to read all origin storage.

### 6.3. FedCM for identity federation

Federated Credential Management (FedCM) is a browser-mediated API for certain identity federation flows. Its goal is to reduce relying parties' dependence on third-party cookies to recognize an identity provider login session. The browser coordinates the UI and credential exchange per policy.

FedCM is not a general-purpose API for accessing third-party cookies, does not replace application authorization, and does not automatically make every identity provider compatible. For SSO use cases, evaluate FedCM alongside redirect-based OAuth/OIDC flows, `state`/`nonce`, PKCE, issuer/audience validation, and redirect URI allowlists.

### 6.4. Fallbacks must preserve privilege boundaries

If third-party cookies or the Storage Access API are unavailable, the widget should show a signed-out state and prompt the user to open the provider at top-level or use a supported authentication flow. Do not use fingerprinting, URL decoration, or bounce redirects to bypass browser privacy controls.

If issuing a token to an iframe, scope the token's audience, permissions, expiry, and resources tightly; pass it via a secure mechanism such as `postMessage` with exact origin checks or backend exchange rather than appending long-lived tokens to query strings.

## 7. Tracking vectors in first-party and third-party contexts

### 7.1. Cookie and storage identifiers

Third-party cookies or unpartitioned storage can allow a provider to recognize the same browser when embedded across multiple top-level sites. Partitioning and cookie restrictions reduce some of these linkage paths.

First-party sites can still generate their own IDs, link accounts, log behavior, and transmit data to the backend. When multiple websites owned by the same organization share a backend or login provider, data can be linked server-side even if the browser partitions storage. Privacy reviews must inspect server-side flows as well, not just cookies.

### 7.2. URL decoration and link decoration

A site can append a click ID or tracking parameter to links pointing to another site. The destination site can read the parameter and store it in first-party cookies or storage. Example:

```text
https://shop.example.test/product?campaign_id=abc123&click_id=xyz789
```

Parameters may be needed for attribution or checkout, yet can also carry identifiers that link cross-site activity. Limit data in URLs, use short-lived purpose-bound IDs, avoid putting PII/tokens in queries, remove parameters from the address bar after processing if unneeded, and apply appropriate retention.

### 7.3. Referrer and network metadata

Requests can send `Referer` containing the source URL according to `Referrer-Policy`. Source URLs sometimes contain search terms, user IDs, or sensitive queries. IP addresses, TLS/network metadata, user agents, and client hints can also assist in linking requests.

Set an appropriate `Referrer-Policy`, such as `strict-origin-when-cross-origin` or stricter for pages with sensitive URLs. Avoid putting secrets in URLs; use POST bodies or server-side state for sensitive data. Do not treat referrer policy as network anonymity.

### 7.4. Fingerprinting

Fingerprinting combines signals such as fonts, screen size, timezone, locale, rendering, device capabilities, audio/video support, and browser behavior to distinguish browsers. Some APIs have reduced entropy or require permissions, yet fingerprinting can still combine multiple sources.

Reduce collection of device/browser details unless required for functionality. Never use a device fingerprint as the sole authentication factor. Provide clear privacy choices, bound retention, and avoid linking fingerprints to accounts outside declared purposes.

### 7.5. First-party tracking still requires boundaries

When a site collects analytics in a first-party context, define the exact purpose, required events, identifying data, retention duration, data recipients, and how users exercise choice. Avoid collecting full URLs, form inputs, messages, session replays, or device details unless genuinely required.

Do not treat "first-party" as justification for unbounded collection. Minimize data on the client, strip sensitive fields before sending, enforce backend retention and access controls, and do not share identifiers with other parties outside stated purposes.

## 8. Designing applications to protect first-party contexts

### 8.1. Choose proper host/origin boundaries

Place sessions and sensitive data on separate hostnames with clear trust boundaries. Prefer host-only cookies for authenticated applications. Avoid broad `Domain` attributes to share sessions across subdomains that do not share the same trust level.

If cross-origin communication is needed, use authenticated/authorized APIs and specific CORS allowlists. Do not use `document.domain` to relax same-origin; this API is deprecated and weakens origin boundaries.

### 8.2. Cookies and CSRF

For session cookies:

- Use `Secure`, `HttpOnly`, and an appropriate `SameSite`.
- Prefer host-only; use `__Host-` when requirements are satisfied.
- Rotate sessions after authentication or privilege changes.
- Revoke server-side on logout, account switch, or session compromise.
- Protect state-changing requests with CSRF tokens and authorization checks.
- Do not rely solely on `SameSite`, because a same-site subdomain may still be untrusted.

If cross-site cookies are needed for an embedded widget, evaluate partitioned cookies first. Request unpartitioned access only when the use case truly requires it and a fallback exists.

### 8.3. CORS and postMessage

CORS enables JavaScript to read responses from another origin when the server returns a matching policy. CORS does not grant arbitrary cookie access, authenticate peers, or replace authorization.

For iframes/`postMessage`:

- Validate `event.origin` with exact comparison against an allowlist.
- Validate `event.source` if binding to a specific iframe/window.
- Validate schema, size, and message type.
- Do not use `targetOrigin: "*"` when sending tokens or sensitive data.
- Do not treat origin as user identity; tokens/sessions and authorization remain necessary.

Example:

```javascript
const trustedOrigin = "https://widget.partner.example";

window.addEventListener("message", event => {
  if (event.origin !== trustedOrigin) return;
  if (event.source !== widgetFrame.contentWindow) return;

  const data = event.data;
  if (
    data === null ||
    typeof data !== "object" ||
    data.type !== "widget.ready" ||
    data.version !== 1
  ) {
    return;
  }

  // Handle message only after origin, source, and schema checks pass.
});
```

### 8.4. CSP, framing, and Permissions Policy

Use CSP to restrict script and frame sources. If embedding is not needed, set `frame-ancestors 'none'`; if allowed only for specific portals, allowlist origins explicitly. For iframes requiring camera, microphone, or storage access, grant minimal features via `Permissions-Policy` and the `allow` attribute; avoid wildcards for uncontrolled origins.

Example baseline headers to tailor per application:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'self'
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

CSP does not replace cookie policies or storage partitioning. Permissions Policy does not automatically grant user permissions. Verify response headers and browser behavior after every change.

### 8.5. Data minimization and retention

Maintain an inventory for cookies, `localStorage`, IndexedDB, Cache Storage, URL parameters, and analytics events. For each item, document purpose, data owner, retention limit, deletion mechanism, recipients, and user controls. Purge state on account logout, tenant switch, and permission revocation; remember that server-side identifiers and browser storage require separate cleanup.

### 8.6. Fetch Metadata to distinguish request contexts

Browsers can send Fetch Metadata headers such as `Sec-Fetch-Site`, `Sec-Fetch-Mode`, `Sec-Fetch-Dest`, and `Sec-Fetch-User`. `Sec-Fetch-Site` typically indicates whether a request is `same-origin`, `same-site`, `cross-site`, or `none` (e.g., certain user-initiated top-level navigations). Servers can use these headers as an additional signal to reject inappropriate cross-site requests to sensitive endpoints.

For example, a server policy might reject `cross-site` requests to state-changing endpoints unless the endpoint serves a legitimate cross-site flow. However, Fetch Metadata does not replace authentication, authorization, or CSRF tokens; provide fallback behavior for clients that do not send these headers and maintain explicit allowlists for SSO/payment endpoints requiring cross-site requests.

## 9. Implementation examples

### 9.1. First-party session cookie

Server issues a host-only session cookie:

```http
Set-Cookie: __Host-session=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Do not declare `Domain`, do not store personal data in the cookie, and do not use the session ID as analytics data. The backend must validate the session on every request, rotate the ID on privilege changes, and revoke on logout.

### 9.2. Embedded widget with partitioned cookies

A widget needing separate state per embedding website can use CHIPS where supported by browsers:

```http
Set-Cookie: __Host-widget-state=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=None; Partitioned; Max-Age=3600
```

When the same widget is embedded on two different top-level sites, the browser can store two distinct values. The widget must operate safely when cookies are not sent or when the browser does not support partitioned cookies.

### 9.3. Fetch with credentials does not unlock third-party cookies

```javascript
const response = await fetch("https://api.example.test/profile", {
  method: "GET",
  credentials: "include"
});
```

`credentials: "include"` allows `fetch` to send credentials under browser and CORS rules. It does not bypass `SameSite`, third-party cookie blocking, storage partitioning, or user permissions. The server must return a specific CORS policy, such as an exact `Access-Control-Allow-Origin` and `Access-Control-Allow-Credentials: true`; never use a wildcard origin with credentials.

### 9.4. CORS response for a specific embedded origin

```http
Access-Control-Allow-Origin: https://portal.partner.example
Access-Control-Allow-Credentials: true
Vary: Origin
```

The server must validate `Origin` against an allowlist before responding. CORS only permits JavaScript to read the response; it does not grant authorization to account data and does not guarantee third-party cookies will be sent by the browser.

## 10. Localhost lab: observing first-party and third-party contexts

This lab uses a single Node server accessed via two different loopback hostnames:

- Top-level page: `http://localhost:8080`
- Embedded provider: `http://127.0.0.1:8080`

The two hostnames have different origins and different sites in this lab. An iframe from the IP address is embedded inside the `localhost` page, creating a third-party context. When opening the IP address directly at the top level, the provider becomes first-party. Cookie/storage behavior also depends on the browser, version, and privacy settings.

### 10.1. Create the server file

Create `server.mjs`:

```javascript
import { createServer } from "node:http";

const parentPage = [
  "<!doctype html>",
  '<html lang="vi"><head><meta charset="utf-8"><title>First-party context lab</title></head>',
  "<body>",
  "<h1>Top-level site: localhost</h1>",
  '<p id="cookie-state"></p>',
  '<iframe title="Cross-site embedded provider" src="http://127.0.0.1:8080/embed" width="700" height="420"></iframe>',
  '<p><a href="http://127.0.0.1:8080/check" target="_blank" rel="noopener">Open provider as top-level site</a></p>',
  "<script>",
  'document.querySelector("#cookie-state").textContent = "localhost document.cookie: " + document.cookie;',
  "</script>",
  "</body></html>"
].join("\n");

const embeddedPage = [
  "<!doctype html>",
  '<html lang="vi"><head><meta charset="utf-8"><title>Embedded provider</title></head>',
  "<body>",
  "<h2>Provider embedded under localhost</h2>",
  '<p id="cookie-state"></p><p id="storage-state"></p><p id="access-state"></p>',
  '<button id="request-access">Request storage access</button>',
  "<script>",
  'const cookieState = document.querySelector("#cookie-state");',
  'const storageState = document.querySelector("#storage-state");',
  'const accessState = document.querySelector("#access-state");',
  'localStorage.setItem("context-probe", "written-while-embedded");',
  'cookieState.textContent = "document.cookie: " + document.cookie;',
  'storageState.textContent = "localStorage probe: " + localStorage.getItem("context-probe");',
  "async function showAccess() {",
  '  if (!document.hasStorageAccess) { accessState.textContent = "Storage Access API unavailable"; return; }',
  '  accessState.textContent = "hasStorageAccess: " + await document.hasStorageAccess();',
  "}",
  "showAccess();",
  'document.querySelector("#request-access").addEventListener("click", async () => {',
  "  try {",
  '    if (!document.requestStorageAccess) throw new Error("requestStorageAccess unavailable");',
  "    await document.requestStorageAccess();",
  "    await showAccess();",
  "  } catch (error) {",
  '    accessState.textContent = "Access not granted: " + error.name;',
  "  }",
  "});",
  "</script>",
  "</body></html>"
].join("\n");

const checkPage = [
  "<!doctype html>",
  '<html lang="vi"><head><meta charset="utf-8"><title>Provider first-party check</title></head>',
  "<body>",
  "<h1>Provider as top-level site</h1>",
  '<p id="cookie-state"></p><p id="storage-state"></p>',
  "<script>",
  'document.querySelector("#cookie-state").textContent = "127.0.0.1 document.cookie: " + document.cookie;',
  'document.querySelector("#storage-state").textContent = "localStorage probe: " + (localStorage.getItem("context-probe") || "(no value in this context)");',
  "</script>",
  "</body></html>"
].join("\n");

const server = createServer((request, response) => {
  const url = new URL(request.url, "http://localhost:8080");

  if (request.method !== "GET") {
    response.writeHead(405);
    response.end("Method not allowed");
    return;
  }

  if (url.pathname === "/") {
    response.setHeader("Set-Cookie",
      "fp_probe=localhost-first-party; Path=/; SameSite=Lax; Max-Age=3600");
    response.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    response.end(parentPage);
    return;
  }

  if (url.pathname === "/embed") {
    response.setHeader("Set-Cookie", [
      "tp_probe=unpartitioned-demo; Path=/; SameSite=None; Secure; Max-Age=3600",
      "__Host-chips_probe=partitioned-demo; Path=/; SameSite=None; Secure; Partitioned; Max-Age=3600"
    ]);
    response.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    response.end(embeddedPage);
    return;
  }

  if (url.pathname === "/check") {
    response.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    response.end(checkPage);
    return;
  }

  response.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
  response.end("Not found");
});

server.listen(8080, "0.0.0.0", () => {
  console.log("Open http://localhost:8080");
});
```

### 10.2. Run the lab

In the directory containing the file:

```bash
node server.mjs
```

Open `http://localhost:8080`. The main page embeds the provider from `http://127.0.0.1:8080/embed`. The two URLs have different hostnames and are therefore cross-origin; the IP address and `localhost` hostname are also two distinct sites in this test setup.

### 10.3. Observe cookies and storage

1. Note the `fp_probe` cookie on the top-level `localhost` page.
2. Inside the iframe, observe `document.cookie`, `localStorage probe`, and the `hasStorageAccess` status.
3. If supported by the browser, click **Request storage access** and observe the result; the browser may deny it if user interaction/policy conditions are not met.
4. Open the **Open provider as top-level site** link. The provider is now in a first-party context at the IP address.
5. Compare the cookie and `localStorage` probe in the top-level provider with the values observed while embedded.
6. Open DevTools → Application/Storage → Cookies and inspect `tp_probe` and `__Host-chips_probe`; check the Partition Key column if displayed by the browser.
7. Open Network and inspect `Set-Cookie` responses as well as `Cookie` request headers. Browsers may store a cookie yet not send it in a third-party context.

### 10.4. Interpreting the results

- If `tp_probe` does not appear in the iframe, the browser may have blocked unpartitioned third-party cookies.
- If `__Host-chips_probe` appears, the browser may support partitioned cookies; check the partition key to confirm the context.
- If the `localStorage` probe on the top-level provider lacks the value written while embedded, the browser may be partitioning storage by top-level site.
- If the probe appears in both places, the browser/configuration may not partition that API in the test scenario; do not extrapolate that all browsers behave that way.
- The Storage Access API may not be granted in the lab if the provider lacks prior first-party interaction or the browser requires additional conditions. This is not a defect of every third-party context.

The lab does not prove every detail of browser privacy policy. Use it to observe differences across host/origin, top-level site, cookies, and storage; test across additional browsers and versions.

### 10.5. Clean up the lab

Stop the Node server with Ctrl+C. Clear cookies and site data for `localhost` and `127.0.0.1` in DevTools/site settings, then close the tabs. Do not use loopback hostnames or demo cookies in production.

## 11. First-party context test matrix

Run across the browsers and privacy modes in your product's support matrix. Record browser/version, top-level URL, embedded URL, cookie attributes, storage APIs, permission states, and request outcomes. Do not record real cookie values, session IDs, or identifiers in test reports.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| FP-01 | Same URL opened directly at top level | Site operates in a first-party context |
| FP-02 | Same site embedded inside another site's iframe | Browser applies third-party context policy |
| FP-03 | Two subdomains with matching scheme and registrable domain | Can be same-site yet still cross-origin |
| FP-04 | Same hostname but different port | Different origins; cookies are not partitioned by port |
| FP-05 | Same hostname but different scheme | Different origins and different schemeful sites |
| FP-06 | Host-only cookie | Sent only to the host that created it |
| FP-07 | Cookie with broad `Domain` attribute | Sent to matching subdomains; assess blast radius |
| FP-08 | `SameSite=Strict` cookie in cross-site navigation | Not sent in cross-site context |
| FP-09 | `SameSite=Lax` cookie in top-level safe navigation | Sent per browser's `Lax` rules |
| FP-10 | `SameSite=None; Secure` cookie in iframe | Outcome depends on third-party cookie policy |
| FP-11 | Session cookie with `Secure`, `HttpOnly`, and `__Host-` | Scripts cannot read cookie; host-only per prefix |
| FP-12 | Third-party cookies blocked by browser | Embedded widget falls back without relying on cookies |
| FP-13 | CHIPS/Partitioned cookie across two top-level sites | State is partitioned by top-level site if browser supports it |
| FP-14 | `localStorage` written in cross-site iframe | Verify whether state is partitioned by top-level site |
| FP-15 | IndexedDB/Cache Storage in embedded context | Verify separate partitioning, quota, and persistence |
| FP-16 | Storage Access API unsupported | Widget transitions to a safe fallback |
| FP-17 | Storage Access API denied | Does not lock core functionality or bypass policy |
| FP-18 | Storage Access API called from user action | Browser enforces user activation and active policy |
| FP-19 | Sandboxed iframe lacking appropriate storage access token | Access request restricted per policy |
| FP-20 | CORS fetch with `credentials: include` | Reads response only when CORS is valid; cookies still follow browser policy |
| FP-21 | `postMessage` from origin outside allowlist | Message is rejected |
| FP-22 | URL containing click ID or token | Secrets are absent; tracking parameters are bounded |
| FP-23 | Referrer from page with sensitive query | Policy does not unexpectedly leak full URL |
| FP-24 | Redirect through intermediary domain | Callback allowlist, `state`/`nonce`, and redirect chain are controlled |
| FP-25 | Logout/account switch | Server-side session and necessary browser state are revoked/purged |
| FP-26 | Same-origin XSS | Threat model confirms scripts can access non-`HttpOnly` state |
| FP-27 | Browser with third-party cookie blocking enabled | Application still completes core flow |
| FP-28 | Browser tracking prevention purges state | Application handles expired session and prompts re-authentication safely |
| FP-29 | Embedded widget inside nested iframe with cross-site ancestor | Cookie/site context is evaluated against ancestor chain and browser policy |
| FP-30 | Sensitive endpoint receives `Sec-Fetch-Site=cross-site` | Server enforces Fetch Metadata policy while still verifying CSRF/authorization |

### 11.1. Inspecting in DevTools

In Chromium DevTools:

1. Open Application → Storage to inspect cookies, `localStorage`, IndexedDB, Cache Storage, and Service Workers per origin.
2. Open Cookies and verify `Domain`, `Path`, `SameSite`, `Secure`, `HttpOnly`, `Partitioned`, and Partition Key if displayed.
3. Open Network and check `Set-Cookie`, `Cookie` request headers, `Origin`, `Referer`, and CORS responses.
4. Select the iframe in the Elements/Console context selector to run checks inside the right frame.
5. Use Clear site data to reset state before each test; remember to clear both hostnames in the lab.
6. Retest in clean profiles and different privacy modes.

Column names, third-party cookie warnings, and partition-key displays vary across browsers/versions. Do not draw conclusions from a single browser.

### 11.2. Automation

With Playwright, you can open top-level `localhost`, verify the iframe, and inspect the frame's DOM:

```javascript
await page.goto("http://localhost:8080");

const providerFrame = page.frameLocator(
  'iframe[src="http://127.0.0.1:8080/embed"]'
);

await expect(providerFrame.locator("#storage-state"))
  .toContainText("written-while-embedded");

const cookieState = await providerFrame.locator("#cookie-state").innerText();
expect(cookieState).toContain("document.cookie");

const providerPagePromise = page.waitForEvent("popup");
await page.getByRole("link", {
  name: "Open provider as top-level site"
}).click();

const providerPage = await providerPagePromise;
await expect(providerPage).toHaveURL(/127\.0\.0\.1:8080\/check/);
```

Cookie/storage outcomes vary across browser engines and test policies. Do not assert that third-party cookies are always blocked or `localStorage` is always partitioned if the test suite spans multiple browsers. Instead, record capability/behavior and test that the application falls back properly when state is absent.

## 12. Common misconceptions

**"First-party context means same-origin."** False. Two subdomains can be cross-origin yet same-site; first-party/third-party also depends on the top-level site and how the resource is embedded.

**"A same-site cookie means SOP allows DOM reading."** False. `SameSite` is a cookie rule; SOP uses origin. Two same-site subdomains can still be cross-origin.

**"Cookies are isolated by port."** False. Cookies do not have port scope like origins. Applications on different ports of the same host can share cookies matching domain/path.

**"First-party cookies are always safe."** False. Cookies remain vulnerable to XSS, CSRF, session fixation, log leaks, and server compromise. Use `Secure`, `HttpOnly`, `SameSite`, host-only, and authorization.

**"SameSite=Lax prevents all CSRF."** False. It mitigates certain cross-site requests; compromised same-site subdomains and certain flows still require CSRF tokens/authorization.

**"SameSite=None guarantees third-party cookies are sent."** False. Browsers can block third-party cookies or apply tracking prevention even when `SameSite=None; Secure` is set.

**"A partitioned cookie is a shared cross-site cookie."** False. CHIPS isolates state by top-level site so an embedded provider does not share one state identifier across every website.

**"Storage partitioning makes users anonymous."** False. IPs, URL parameters, referrers, fingerprinting, and server-side data can still correlate activity.

**"The Storage Access API always grants access if the user clicks a button."** False. Browsers may require first-party interaction history, permissions, user activation, or other conditions, and may still deny it.

**"CORS lets an embedded site read third-party cookies."** False. CORS controls reading HTTP responses; cookies remain governed by `SameSite`, credentials mode, partitioning, and browser privacy policy.

**"FedCM is a way to re-enable all third-party cookies."** False. FedCM supports certain browser-mediated identity federation flows; it is not a general cookie-access API.

**"First-party analytics don't need a privacy review."** False. First-party data can still be sensitive; it requires clear purpose, data minimization, retention limits, access control, and transparent notices.

## 13. Implementation checklist

Before releasing, confirm:

1. **Context map:** identify top-level site, embedded site, origin, and schemeful site for each flow.
2. **Trust boundary:** separate hostnames/origins by trust level; do not treat same-site subdomains as the same security principal.
3. **Session cookie:** host-only, `Secure`, `HttpOnly`, appropriate `SameSite`, and `__Host-` prefix where conditions are met.
4. **Domain scope:** do not use a broad `Domain` without a clear need and threat model.
5. **Cross-site cookie:** use `SameSite=None; Secure` only when the flow truly requires it.
6. **Partitioned state:** prefer CHIPS for widgets requiring per-top-level-site state.
7. **Browser compatibility:** test third-party cookie restrictions and partitioning across target browsers.
8. **Storage inventory:** list `localStorage`, IndexedDB, Cache Storage, Service Workers, HTTP cache, and `BroadcastChannel`.
9. **Sensitive state:** do not store long-lived secrets in JavaScript-readable storage; use server-side sessions and `HttpOnly` cookies.
10. **Storage Access API:** explain purpose, invoke from user activation, handle denials, and provide fallbacks.
11. **Identity flow:** evaluate FedCM/OIDC, `state`, `nonce`, PKCE, issuer/audience, and redirect URI allowlists.
12. **CORS:** allowlist specific origins; no wildcard with credentials; use `Vary: Origin` when responding dynamically by `Origin`.
13. **postMessage:** validate `origin`, `source`, schema, and `targetOrigin`.
14. **CSRF:** use tokens and server-side authorization; do not rely solely on `SameSite`.
15. **XSS:** CSP, Trusted Types, safe DOM, output encoding, and dependency controls.
16. **Framing:** `frame-ancestors` and `sandbox` only for necessary origins/features.
17. **Referrer:** do not put secrets in URLs; set appropriate `Referrer-Policy`.
18. **Tracking:** assess cookies, URL decoration, bounce tracking, referrers, fingerprinting, and server-side linking.
19. **Data minimization:** collect only required events/fields; redact before sending analytics.
20. **Retention:** set TTLs, purge on logout/account switch, and control data recipients.
21. **Testing:** test first-party, third-party, same-site cross-origin, browser privacy modes, and storage denials.
22. **Observability:** do not log cookie values, tokens, raw URLs containing PII, or unnecessary storage identifiers.
23. **Fallback:** main flow still works when third-party cookies/storage are blocked or cleared by the browser.

## 14. Self-check questions

**Question 1.** What determines first-party context?  
**Answer:** The site being visited directly as the top-level site; when that same site is embedded inside another top-level site, it may be in a third-party context.

**Question 2.** What components make up an origin?  
**Answer:** Scheme, host, and port.

**Question 3.** Is site the same as origin?  
**Answer:** No. Site is typically based on scheme and registrable domain; origin also distinguishes full host and port.

**Question 4.** Can two subdomains be same-site yet cross-origin?  
**Answer:** Yes, for example `shop.example.test` and `id.example.test` sharing the same scheme.

**Question 5.** Are cookies isolated by port?  
**Answer:** No. Cookie scope is based on domain/host, path, and cookie attributes; port is not a cookie boundary.

**Question 6.** What attribute does `SameSite=None` require?  
**Answer:** The cookie must include `Secure` under current browser requirements.

**Question 7.** What problem does CHIPS solve?  
**Answer:** It allows embedded cookies to be partitioned by top-level site so each embedding website has separate state.

**Question 8.** What does storage partitioning protect against?  
**Answer:** It reduces the ability of an embedded origin to use shared storage identifiers to link users across multiple top-level sites.

**Question 9.** What is the Storage Access API used for?  
**Answer:** Allowing an embedded document to request access to certain first-party state such as unpartitioned cookies per browser policy.

**Question 10.** Does `credentials: include` bypass third-party cookie blocking?  
**Answer:** No. The browser still enforces `SameSite`, cookie policies, partitioning, and permissions.

**Question 11.** Is FedCM a cookie-access API?  
**Answer:** No. It supports certain browser-mediated identity federation flows.

**Question 12.** Does first-party analytics require data minimization?  
**Answer:** Yes. First-party context does not exempt the responsibility to protect data and limit purposes.

**Question 13.** Does CORS authenticate users?  
**Answer:** No. CORS only controls whether the browser lets JavaScript read cross-origin responses; authentication/authorization remains the application's responsibility.

**Question 14.** Why use host-only cookies for sessions?  
**Answer:** To restrict the cookie to the issuing host, reducing the risk of session exposure through other subdomains.

**Question 15.** When the browser blocks third-party cookies, what should a widget do?  
**Answer:** Operate in partitioned/unauthenticated mode or use a supported top-level identity flow; do not bypass privacy controls via fingerprinting or bounce tracking.

## 15. Key takeaways

First-party context depends on which site is the top-level site; third-party context arises when a site is embedded or accessed under another top-level site. Origin and site are distinct concepts: SOP is based on origin, whereas `SameSite` and many privacy mechanisms evaluate site/top-level context.

Cookies are not isolated by port. First-party sessions should use host-only, `Secure`, `HttpOnly`, and appropriate `SameSite`; CHIPS/Partitioned cookies can provide per-top-level-site state for widgets. Storage partitioning reduces cross-site linkability but does not create anonymity and does not replace XSS protection, server-side authorization, or data minimization.

The Storage Access API and FedCM conditionally support certain embedded/identity use cases; always provide a fallback when the browser denies or does not support them. CORS, SOP, CSRF, CSP, `postMessage`, and Permissions Policy address separate boundaries and cannot substitute for one another.

**First-party context describes a site's position within the browsing context; access privileges and privacy must still be designed, verified, and bounded at every layer.**

### References

- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy).
- [MDN — SameSite cookies explained](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies).
- [MDN — Cookies: HTTP state management](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies).
- [MDN — CHIPS (Cookies Having Independent Partitioned State)](https://developer.mozilla.org/en-US/docs/Web/Privacy/Guides/Third-party_cookies/CHIPS).
- [MDN — Storage Access API](https://developer.mozilla.org/en-US/docs/Web/API/Storage_Access_API).
- [MDN — FedCM API](https://developer.mozilla.org/en-US/docs/Web/API/FedCM_API).
- [MDN — Fetch Metadata request headers](https://developer.mozilla.org/en-US/docs/Glossary/Fetch_metadata_request_header).
- [W3C — Storage Access API](https://privacycg.github.io/storage-access/).
- [W3C — Cookies: HTTP State Management Mechanism](https://httpwg.org/http-extensions/draft-ietf-httpbis-rfc6265bis.html).
- [WHATWG — HTML Standard: Web Storage](https://html.spec.whatwg.org/multipage/webstorage.html).
- [Chrome for Developers — CHIPS](https://developers.google.com/privacy-sandbox/cookies/chips).
- [WebKit — Tracking Prevention](https://webkit.org/tracking-prevention/).
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).
