# Browser security boundary

The browser is a complex execution environment where multiple websites, iframes, scripts, workers, and extensions can operate together within a single session. Each component can come from a different source and carry a different level of trust. The browser security boundary is the set of boundaries that the browser and the application use to restrict reading data, executing code, sending information, accessing devices, and interacting between documents.

Understanding these boundaries properly helps design secure web applications. An origin can be protected by the Same-Origin Policy (SOP), yet cookies have their own domain and path scope. CORS can allow JavaScript to read cross-origin responses, yet it does not replace authentication, authorization, or CSRF defense. An iframe sandbox can create an isolated environment, yet permissions granted via tokens and origin configuration still determine the ability to interact. CSP restricts content behavior, while process sandboxing and site isolation protect at other architectural layers.

This lesson belongs to the module <code>SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY</code>, focusing on the boundary between the browser, origin, cookies, and web application; from there, understanding SOP, CORS, isolation mechanisms, and how to defend against XSS, CSRF, and clickjacking using CSP, Trusted Types, and security headers.

## Objectives

After this lesson, you can:

- Distinguish between browser process, renderer process, site, origin, browsing context, and storage boundary.
- Explain the role of the Same-Origin Policy, CORS, and cross-origin communication channels.
- Determine the actual scope of cookies, storage, service workers, and partitioning.
- Evaluate iframe sandbox, postMessage, COOP, COEP, CORP, and Permissions Policy.
- Analyze how XSS, CSRF, and clickjacking affect security boundaries.
- Build a threat model and test matrix for applications with multiple origins, iframes, APIs, and third-party content.

## 1. Browser security architecture model

The browser is both an application for displaying content and an execution environment for untrusted code. A web page can load JavaScript, images, fonts, iframes, and data from multiple servers. Each script can affect the DOM within its granted permissions, send requests, and use certain browser APIs.

Modern browsers typically use a multi-process architecture. Process separation details vary across products and versions, but common components can be conceptualized as follows:

| Component | General role | Boundary to understand |
|---|---|---|
| Browser process | Manages windows, tabs, navigation, permissions, and coordinates components | High-privilege layer; vulnerabilities here can affect the entire browser |
| Renderer process | Parses HTML/CSS, runs JavaScript, and renders pages | Runs untrusted web content; usually restricted by a sandbox |
| Network service/process | Handles connections, resource loading, and related network policies | Controls requests, responses, and many web security rules |
| GPU process | Assists with graphics rendering | Has its own process boundary depending on the browser |
| Utility processes | Handles tasks such as media decoding or background services | Limits impact when a component encounters a bug |
| Extension processes/contexts | Runs extensions and extension APIs | May have higher privileges than regular web pages |

This is a conceptual model. You should not assume every browser always has the exact same number of processes or task division. Some browsers may share a renderer across multiple documents of the same site, separate renderers by site, or apply other strategies depending on resources and configuration.

### The renderer is not a trust zone

HTML and JavaScript from websites must be treated as untrusted input, even when the website belongs to your organization. The renderer processes this content within the permissions granted by the browser. The renderer sandbox helps restrict access to the operating system and privileged resources if web code is exploited.

Process sandboxing and the Same-Origin Policy solve two different layers:

- Process sandboxing limits a process's capabilities toward the operating system and external resources.
- SOP restricts a document or script from accessing data of another origin.
- Site isolation is an architectural strategy that separates content from different sites into separate processes when supported and applied by the browser.
- CSP restricts the behaviors that content within a document is allowed to perform.

A page with XSS can still execute code in the application's origin and read data that the origin is allowed to access. The renderer sandbox does not automatically prevent malicious scripts from reading the DOM or same-origin data. Therefore, XSS defenses must be combined with other boundaries.

### Site isolation

Site isolation is an architectural mechanism that reduces the ability of content from different sites to share an execution region where they could access each other. In supported browsers, a cross-site iframe or tab may be placed in a different renderer process. This helps mitigate the impact of certain renderer bugs and limits data leakage through memory channels.

Site isolation is a browser implementation detail, not an API that applications can use to replace SOP. Do not rely on two sites residing in two separate processes to grant permissions or conclude that data is fully isolated. Applications must still use SOP, CORS, CSP, sandboxing, and proper authentication.

## 2. Origin, site, and browsing context

### Origin is the boundary of SOP

For a typical web URL, an origin consists of three components:

1. Scheme, for example <code>https</code>.
2. Host, for example <code>app.example.test</code>.
3. Effective port, for example <code>443</code> or <code>8443</code>.

Two URLs share the same origin when their scheme, host, and port match after normalization. Path, query, and fragment do not participate in the comparison.

| URL A | URL B | Relationship |
|---|---|---|
| <code>https://app.example.test/a</code> | <code>https://app.example.test/b</code> | Same origin |
| <code>https://app.example.test</code> | <code>http://app.example.test</code> | Different origin |
| <code>https://app.example.test</code> | <code>https://admin.example.test</code> | Different origin |
| <code>https://app.example.test</code> | <code>https://app.example.test:8443</code> | Different origin |
| <code>https://app.example.test</code> | <code>https://app.example.test:443</code> | Same origin after default port normalization |

Use the URL API to parse URLs instead of splitting strings with regex or comparing substrings:

~~~js
const url = new URL("https://app.example.test:443/account?id=7");

console.log(url.origin);   // https://app.example.test
console.log(url.protocol); // https:
console.log(url.hostname); // app.example.test
console.log(url.port);     // empty because it is the default port
~~~

Some documents have an opaque origin, such as a sandboxed document without <code>allow-same-origin</code> or a <code>data:</code> document. When serialized, an opaque origin typically appears as <code>null</code>. Do not use the string <code>null</code> as a trusted allowlist entry because many different opaque origins can be represented the same way.

### Site and schemeful site

Site is often used by browsers in policies such as SameSite cookies and certain anti-tracking mechanisms. A schemeful site considers the scheme together with the registrable domain according to the Public Suffix List. Therefore:

- <code>https://app.example.test</code> and <code>https://admin.example.test</code> have different origins but are usually the same site.
- <code>https://app.example.test</code> and <code>http://app.example.test</code> have different origins and different schemeful sites.
- <code>https://example.test</code> and <code>https://example.test.attacker.invalid</code> have different hosts and different sites.

Do not use the term "same domain" as a substitute for "same origin" or "same site". These three concepts serve different purposes.

### Browsing context and window relationships

A browsing context is an environment containing a document being displayed or executed, such as a tab, iframe, or popup. A document can have relationships with another document via:

- Parent page and child iframe.
- A window opened with <code>window.open()</code> and the opener window.
- Tabs or windows with the same origin.
- Workers created by the document.
- A service worker controlling a set of URLs within its scope.

SOP controls operations between windows. For example, a window may hold a reference to <code>window.opener</code>, yet reading the DOM of a cross-origin window is restricted. Certain navigation or window-closing properties have specific behaviors; do not infer that holding a Window reference means having permission to read content.

## 3. Same-Origin Policy and CORS

### How does SOP protect data?

SOP restricts a script from one origin from reading or manipulating data of another origin. Commonly protected areas include:

- The DOM of a cross-origin document.
- <code>localStorage</code> and many origin-bound storage APIs.
- Certain Window and iframe properties.
- Network response results that JavaScript wants to read.
- Resources or APIs with dedicated cross-origin policies.

SOP does not block all cross-origin requests. A page can submit forms, load images, navigate, or perform certain requests to another origin. Sending a request and reading a response are two different permissions.

### CORS grants controlled response-reading permission

CORS is a mechanism where a server uses HTTP response headers to tell the browser which origins are allowed to read cross-origin responses from JavaScript.

For example:

~~~http
Access-Control-Allow-Origin: https://portal.example.test
Vary: Origin
~~~

If the request includes credentials, the server needs specific configuration and must satisfy the credentials rules:

~~~http
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Wildcard <code>*</code> is invalid when a response needs to be exposed with credentials. CORS does not authenticate the user, does not authorize operations, and does not replace CSRF protection.

| Mechanism | Role | What must not be inferred |
|---|---|---|
| SOP | Restricts scripts from reading cross-origin data | Does not mean all cross-origin requests are blocked |
| CORS | Allows an origin to read responses per server headers | Does not prove the user is logged in or authorized to perform the action |
| CSRF token | Verifies sensitive requests carry anti-forgery proof | Does not replace server-side authorization |
| SameSite cookie | Restricts certain ways cookies are sent in cross-site contexts | Not a complete authorization mechanism |

### Preflight and simple requests

For certain cross-origin requests, the browser sends a preflight <code>OPTIONS</code> request to ask the server whether the intended method and headers are allowed. If the preflight fails, the browser does not send the main request along that flow.

Simple requests can be sent without a preflight. Even though JavaScript cannot read the response due to CORS, the server may still have received the request. Therefore, endpoints with side effects still require authentication, authorization, CSRF protection, and server-side data validation.

## 4. Cookies have their own boundaries

Cookies do not follow the same rules as origins. Cookie scope depends on domain/host, path, Secure, HttpOnly, SameSite, expiration, and other attributes.

### Host-only and Domain cookies

A cookie without a Domain attribute is typically host-only and is sent only to the host that set it. A cookie with <code>Domain=example.test</code> can be sent to that domain and matching subdomains.

Cookies are not isolated by port. Two applications on two different ports of the same host can receive the same cookie if the domain/path attributes and request context match. Therefore, do not use different ports as a cookie isolation measure.

### Important attributes

| Attribute | Effect | Limitation |
|---|---|---|
| <code>Secure</code> | Sends the cookie only over secure connections per browser rules | Does not by itself prevent XSS from reading the cookie if it lacks HttpOnly |
| <code>HttpOnly</code> | Prevents JavaScript from reading the cookie via <code>document.cookie</code> | The browser can still send the cookie in requests |
| <code>SameSite=Strict</code> | Restricts cookies more strictly in same-site contexts | May affect navigation flows from other sites |
| <code>SameSite=Lax</code> | Allows certain safe top-level navigations per browser rules | Does not replace CSRF tokens for all requests |
| <code>SameSite=None; Secure</code> | Allows cookies in certain cross-site contexts if other conditions are met | Third-party cookie blocking policies may still apply |
| <code>Domain</code> | Expands cookie scope to matching domain/subdomains | Increases the range of hosts that can receive the cookie |
| <code>Path</code> | Restricts request paths that send the cookie | Not a reliable security boundary between applications |

Example session cookie:

~~~http
Set-Cookie: __Host-session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The <code>__Host-</code> prefix requires the cookie to have Secure, Path=/, and no Domain according to browser support rules. This binds the cookie to the host that set it and prevents subdomains from setting a cookie with the same name in the usual way. This prefix does not replace server-side session controls.

### SameSite and CSRF

CSRF occurs when the browser automatically sends authentication credentials (usually cookies) in a request the user did not intend to perform. SameSite helps reduce certain cross-site requests carrying cookies, yet applications still need to protect state-changing operations.

For sensitive endpoints:

- Use CSRF tokens appropriate for the application architecture.
- Check Origin or Referer when possible and according to a clear policy.
- Do not use GET to perform state-changing operations.
- Verify server-side authorization for each operation.
- Configure SameSite appropriately for login, SSO, and navigation flows.

Do not treat CORS as an anti-CSRF measure. A cross-site form can send a request even if the sending page's script cannot read the response.

## 5. Storage and partitioning

Browser storage has multiple different scopes. Not all data types share the same key or boundary.

| Mechanism | General scope | Points to note |
|---|---|---|
| <code>localStorage</code> | Origin | Different scheme, host, or port creates a separate storage area |
| <code>sessionStorage</code> | Origin and top-level browsing context | Tabs may have separate session storage |
| IndexedDB | Origin, may be subject to browser partitioning | Third-party data may be partitioned or restricted |
| Cache Storage | Origin and storage context | Must check partitioning and lifecycle |
| Service worker | Origin and scope path | Worker only controls URLs matching its scope and permissions |
| Cookie | Host/domain, path, and cookie attributes | Not isolated by port; SameSite evaluates site context |
| HTTP cache | By cache key and browser policy | Subject to cache partitioning and Vary |

### Third-party storage partitioning

When a page embeds content from another domain, the browser may partition third-party storage by top-level site or apply privacy restrictions. This helps reduce the ability to track users across multiple websites.

For example, the same widget at <code>https://widget.example.test</code> embedded in two different top-level sites might not see the same storage area. Exact behavior depends on the browser, version, and storage mechanism.

If an application relies on logging in inside an iframe or sharing state across sites, test on real browsers. Design safe fallbacks such as top-level navigation or user-initiated login flows instead of assuming third-party storage is always available.

### Service workers

A service worker is a background script bound to an origin and scope. It can intercept fetch events for URLs within its controlled scope, manage caches, and support offline functionality. It does not have permission to arbitrarily read data of another origin.

Points to verify:

- Register the service worker in a secure context.
- Scope does not exceed the permitted range.
- Cache does not retain sensitive responses after logout or account switching.
- Updates and activation do not unexpectedly retain old logic.
- Do not trust cached data as proof that the user is still authorized.
- Clear or refresh data appropriately upon logout and permission changes.

A service worker can serve responses from cache; the server must still check authorization for protected requests when online. Do not let previous account data leak when a browser profile is shared.

## 6. Iframes, sandboxing, and cross-origin communication

An iframe creates a separate browsing context. By default, the iframe document still has an origin based on its URL. If it is cross-origin with the parent page, SOP restricts reading the DOM and data.

### Sandbox

The <code>sandbox</code> attribute applies restrictions to iframe content. Certain permissions can be re-granted via tokens:

~~~html
<iframe
  src="https://preview.example.test/document"
  sandbox="allow-scripts"
  title="Isolated preview">
</iframe>
~~~

Without <code>allow-same-origin</code>, a sandboxed document typically receives an opaque origin. Some common tokens:

| Token | Permission granted |
|---|---|
| <code>allow-scripts</code> | Allows scripts inside the iframe to run |
| <code>allow-same-origin</code> | Preserves the document's real origin instead of turning it into an opaque origin |
| <code>allow-forms</code> | Allows form submission |
| <code>allow-popups</code> | Allows opening popups |
| <code>allow-downloads</code> | Allows certain download operations |
| <code>allow-top-navigation</code> | Allows top-level navigation according to token scope |

Grant minimal permissions. Combining <code>allow-scripts</code> and <code>allow-same-origin</code> for untrusted content that shares the parent page's origin can significantly reduce sandbox effectiveness; the content may find ways to remove the sandbox attribute in certain configurations. For file previews or user-supplied HTML, use a separate origin and strict sandboxing.

### postMessage

When cross-origin communication is needed, use <code>window.postMessage()</code> instead of direct DOM access. The sender should specify a concrete target origin:

~~~js
const frame = document.querySelector("#trusted-frame");

frame.contentWindow.postMessage(
  { type: "REQUEST_STATUS", requestId: "test-001" },
  "https://portal.example.test"
);
~~~

The receiver must verify origin, source, and schema:

~~~js
const expectedOrigin = "https://app.example.test";
const expectedSource = window.parent;

window.addEventListener("message", (event) => {
  if (event.origin !== expectedOrigin) return;
  if (event.source !== expectedSource) return;

  const data = event.data;
  if (!data || typeof data !== "object" || Array.isArray(data)) return;
  if (data.type !== "SET_THEME") return;
  if (data.theme !== "light" && data.theme !== "dark") return;

  applyTheme(data.theme);
});
~~~

Do not trust a message solely because the origin is valid. One origin can host multiple pages or windows; verify both source and data. Do not use a message as proof of authorization for sensitive server-side operations.

With an opaque origin, <code>event.origin</code> may be <code>null</code>. Do not use this value alone as an allowlist. If the protocol needs to exchange data with opaque-origin content, design a capability channel with clear scope, lifecycle, and minimal data.

## 7. Security headers that create boundaries

Security headers add rules that the browser enforces when loading and rendering content. They do not replace server-side authentication or authorization.

### Content-Security-Policy

CSP restricts allowed resource sources and actions:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-random-per-response'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
~~~

Important directives:

- <code>default-src</code>: default source for many resource categories.
- <code>script-src</code>, <code>style-src</code>: sources for scripts and styles.
- <code>object-src 'none'</code>: blocks unnecessary plugin objects.
- <code>base-uri</code>: restricts the base URL.
- <code>frame-ancestors</code>: restricts origins allowed to embed the document.
- <code>connect-src</code>: restricts script-initiated connections.

Nonces must be randomly generated per response and attached precisely to allowed scripts/styles. Do not reuse static nonces or expose nonces where an attacker can read and use them.

### X-Frame-Options and frame-ancestors

Clickjacking occurs when an attacker embeds a legitimate page into a frame arranged to trick users into taking actions. CSP <code>frame-ancestors</code> is the modern mechanism to specify who is allowed to embed a document. <code>X-Frame-Options</code> remains useful for some older browsers:

~~~http
Content-Security-Policy: frame-ancestors 'self'
X-Frame-Options: SAMEORIGIN
~~~

Do not set conflicting headers across routes. If the application needs to be embedded by a partner, allow only the exact verified origin.

### COOP, COEP, and CORP

These headers control relationships between browsing contexts and cross-origin resource loading:

| Header | Role |
|---|---|
| <code>Cross-Origin-Opener-Policy (COOP)</code> | Controls opener relationships and whether a document shares a browsing context group with other windows |
| <code>Cross-Origin-Embedder-Policy (COEP)</code> | Requires cross-origin resources to be explicitly permitted via appropriate mechanisms before embedding |
| <code>Cross-Origin-Resource-Policy (CORP)</code> | Allows or restricts cross-origin/cross-site documents from loading a resource in certain no-cors contexts |

A common configuration to enable cross-origin isolation when the application meets all requirements:

~~~http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
~~~

COEP can cause cross-origin resources to be blocked if they do not satisfy appropriate CORS or CORP headers. Check CDNs, fonts, images, workers, and third-party libraries before rollout.

COOP/COEP can create a cross-origin isolated environment in supported browsers when relevant conditions are met. Do not treat sending the two headers as sufficient proof; verify <code>window.crossOriginIsolated</code> and the features the application needs.

### Permissions Policy

Permissions Policy restricts documents and iframes from using powerful features such as camera, microphone, geolocation, or fullscreen. For example:

~~~http
Permissions-Policy: camera=(), microphone=(), geolocation=(self)
~~~

Header configuration and the iframe <code>allow</code> attribute must be consistent with product requirements. Permissions Policy limits API usage in the document context; it does not replace browser permission prompts or operating system decisions.

### Referrer-Policy and X-Content-Type-Options

<code>Referrer-Policy</code> limits referrer information sent during navigation or resource loading. <code>X-Content-Type-Options: nosniff</code> instructs the browser to honor the MIME type in specified contexts, reducing content type misinterpretation risks.

~~~http
Referrer-Policy: strict-origin-when-cross-origin
X-Content-Type-Options: nosniff
~~~

These headers help protect data and prevent certain types of MIME confusion. They do not replace setting accurate Content-Type headers and handling uploads safely.

## 8. XSS, CSRF, and clickjacking from a boundary perspective

### XSS crosses trust boundaries within an origin

When XSS occurs, malicious script can execute within the application's origin. From SOP's perspective, that script can have permissions similar to the page's legitimate scripts. It can read the DOM, call APIs using the current session, access storage within permitted scope, or exfiltrate data if CSP allows.

Mitigation measures:

- Encode output according to the exact HTML/attribute/URL/JavaScript context.
- Avoid inserting untrusted strings via <code>innerHTML</code>.
- Use safe DOM APIs and Trusted Types when appropriate.
- Use CSP nonces/hashes and remove unnecessary inline scripts.
- Set session cookies with HttpOnly, Secure, and appropriate SameSite.
- Do not store long-lived tokens in JavaScript-readable storage if the architecture offers a safer alternative.
- Enforce server-side authorization for every request.

HttpOnly can prevent scripts from directly reading cookie values, yet it does not prevent XSS from sending requests using that cookie or manipulating the UI within the user's session. Thus, secure cookies are a defense layer, not a fix for XSS.

### CSRF exploits how the browser sends cookies

CSRF takes advantage of the browser automatically attaching matching cookies to requests. SOP may prevent the attacking page from reading the response, yet it does not necessarily prevent the request from reaching the server. Defenses must be implemented on the server and in request design:

- CSRF tokens for state-changing operations.
- Origin/Referer checks per policy.
- Appropriate SameSite cookies.
- Do not use GET for data-modifying actions.
- Server-side authentication and authorization.

### Clickjacking exploits embedded interfaces

Clickjacking uses an iframe to place a real interface beneath a deceptive overlay. Restrict who can embed the page using <code>frame-ancestors</code> or compatible X-Frame-Options. For legitimate embedding flows, verify the parent origin and sensitive actions; do not rely solely on a client-side JavaScript check to make permission decisions.

## 9. Secure context, TLS, and trusted origins

Many powerful web APIs only work in a secure context. HTTPS helps protect confidentiality and integrity of data in transit, while enabling the browser to grant permissions and APIs such as service workers in normal environments.

A secure context does not mean a website is automatically trustworthy. An HTTPS page can still contain XSS, misconfigured CSP, or unauthorized API calls. TLS verifies the connection to the host via certificates; it does not prove application content is safe.

Points to check:

- Valid certificate, matching hostname, and verified trust chain.
- HTTP redirected to HTTPS by design.
- HSTS configured appropriately to reduce downgrade risks.
- No active mixed content or sensitive requests over HTTP.
- Session cookies have Secure.
- Redirects do not carry sensitive data to unintended origins.
- APIs only accept valid protocols and hosts.

Do not ignore certificate errors in production or use ignore-certificate-error options in routine security testing. If TLS error testing is required, create a dedicated CA and document the objective clearly.

## 10. Extensions and third-party content

Extensions may have permissions to read or modify pages, access tabs, requests, or data according to user-granted permissions. Extensions do not share the same permission model as website scripts. A web page should not trust an extension merely because it runs in the browser; a malicious or compromised extension can become part of the threat model.

Third-party content such as analytics, chat widgets, payment iframes, and tag managers can also alter trust boundaries. Each integration must be evaluated:

- Who owns the script or iframe?
- Does the script run in the application's origin or a separate origin?
- What data is sent to the vendor?
- Does the script have access to the DOM or storage?
- Are CORS, CSP, SRI, sandboxing, or postMessage required?
- How is the integration updated and revoked during an incident?

Prefer embedding untrusted content via a separate origin and sandboxing when appropriate. For scripts running directly in the application origin, evaluate carefully because scripts typically hold broad permissions in that document.

## 11. Building a threat model for browser boundaries

A threat model needs to identify assets, actors, boundaries, data flows, and the impact if a boundary is bypassed.

### Assets to protect

- Session cookies and authentication credentials.
- Account, profile, and transaction data.
- Application DOM and state.
- Access tokens, CSRF tokens, and API data.
- User-uploaded content or preview content.
- Data in localStorage, IndexedDB, and Cache Storage.
- Camera, microphone, clipboard, and geolocation permissions.
- Sensitive information sent via postMessage or iframes.

### Actors and trust levels

| Actor | Default trust level | Risk |
|---|---|---|
| Browser engine | User's execution infrastructure | Browser bugs, outdated versions, privacy settings |
| Main application | Controlled by organization but may have bugs | XSS, flawed authorization logic |
| Backend API | Trusted component by architecture | Incomplete permission and data validation |
| Third-party script | Trusted only within approved scope | Supply-chain compromise, data collection |
| External iframe | Separate origin, untrusted data | Forged messages, navigation, clickjacking |
| Extension | Permissions granted by user or organization | DOM and request interference |
| User | Can be deceived or act mistakenly | CSRF, clickjacking, phishing |

### Reference boundary diagram

~~~mermaid
flowchart TB
    subgraph Browser["Browser"]
        subgraph Main["Main application - origin A"]
            UI["DOM and JavaScript"]
            Store["Cookie / Storage"]
            SW["Service worker"]
        end
        subgraph Frame["Iframe - origin B"]
            Widget["Third-party content"]
        end
        Ext["Extension context"]
        Sandbox["Renderer sandbox / process boundary"]
    end
    API["Backend API"]
    Third["Third-party service"]
    UI --> Store
    UI -->|Fetch / CORS| API
    UI -->|Validated postMessage| Widget
    Widget -->|Verified message| UI
    UI -->|Request per CSP| Third
    Ext -. "Extension permissions" .-> UI
    Main -. "Isolated by browser" .-> Sandbox
~~~

The diagram illustrates logical zones for analysis. Browsers may organize processes and storage differently; do not infer from the diagram that each zone always corresponds to a separate process.

### Questions when building a threat model

1. What data can be read if a script executes in the main origin?
2. Which origins can send requests to the API and which origins can read responses?
3. Are cookies sent in iframes or cross-site navigations?
4. Do third-party scripts run in the main origin or a separate origin?
5. Do iframes have minimal sandbox tokens and verified postMessage protocols?
6. Can uploaded/preview content execute scripts or access cookies?
7. Where are CSRF tokens, Origin checks, and authorization enforced?
8. Which flows are affected by older browsers or browsers blocking third-party storage?
9. When a boundary fails, what data and functionality can be impacted?

## 12. Browser security boundary test matrix

Use the matrix below to test boundaries in an application with a frontend, APIs, iframes, and third-party content:

| ID | Boundary | Scenario | Expected result |
|---|---|---|---|
| BSB-01 | Origin | Different scheme, host, or port | SOP treats as a different origin |
| BSB-02 | SOP | Cross-origin page reads private DOM | Blocked |
| BSB-03 | CORS | Allowlisted origin reads API | Only permitted responses are exposed |
| BSB-04 | CORS | Unknown origin calls API with side effects | Server still requires authentication, authorization, and CSRF protection |
| BSB-05 | Cookie | Host-only cookie sent to another subdomain | Not sent to a different host |
| BSB-06 | Cookie | Domain cookie | Sent only to matching domain/subdomains |
| BSB-07 | Cookie | HttpOnly cookie | JavaScript cannot read cookie |
| BSB-08 | SameSite | Cross-site request | Cookie is sent according to attributes and browser policy |
| BSB-09 | Storage | Cross-origin localStorage | Cannot read the other origin's storage area |
| BSB-10 | Storage | Third-party iframe | Verify browser partitioning and restrictions |
| BSB-11 | Sandbox | Opaque-origin iframe | No direct DOM access |
| BSB-12 | postMessage | Untrusted origin or source | Listener rejects |
| BSB-13 | CSP | Inline script without nonce/hash | Blocked under enforced policy |
| BSB-14 | Clickjacking | Unknown origin embeds page | Blocked per frame-ancestors |
| BSB-15 | COOP/COEP | Cross-origin isolation enabled | Resources and opener obey policy |
| BSB-16 | Permissions Policy | Iframe requests ungranted permission | API is restricted |
| BSB-17 | Service worker | Scope outside intended range | Registration or control is restricted |
| BSB-18 | Secure context | HTTP calls secure-context-only API | Feature is not granted as on HTTPS |
| BSB-19 | Extension | Extension modifies DOM | Distinguished from application scripts |
| BSB-20 | Process isolation | Cross-site content | Do not rely on processes as an authorization boundary |

For each case, record browser/engine/version, source and destination URLs, cookie state, policy headers, action, expected result, actual result, and evidence. Run on a clean profile and record privacy settings when testing third-party storage or cookies.

## 13. Hands-on lab

Create a lab with origins you control:

- <code>https://app.example.test</code>: main application containing private markers.
- <code>https://api.example.test</code>: API with a CORS allowlist.
- <code>https://portal.example.test</code>: client permitted to read a response.
- <code>https://attacker.test</code>: untrusted test page.
- <code>https://preview.example.test</code>: sandboxed iframe containing mock content.

Use synthetic data. Do not use production cookies, tokens, or accounts.

### Part A: Origin and SOP

Place markers in the DOM and localStorage of the main application. From <code>attacker.test</code>, open the application in an iframe and attempt to read the markers. Confirm the operation is blocked by the browser. Repeat from the same origin to confirm the fixture works.

Try changing the scheme or port to observe origin changes. Record the full URLs and results.

### Part B: CORS and CSRF

Configure the API so only <code>portal.example.test</code> can read responses. Confirm the allowlisted origin can read responses and non-allowlisted origins cannot.

Create a mock state-changing endpoint. Send a request from a cross-site page and observe the server. Confirm the server requires a CSRF token or Origin check as designed. Do not conclude that CORS blocked the request merely because JavaScript could not read the response.

### Part C: Cookies and storage

Set a host-only cookie, a Domain cookie, and an HttpOnly cookie in the lab. Observe requests to each host. Try reading cookies via <code>document.cookie</code> to verify HttpOnly. Create a localStorage marker on the main origin and verify another origin cannot read it.

Repeat in a cross-site iframe and a profile with third-party cookie blocking policies if supported by the browser. Document differences clearly.

### Part D: Iframe, CSP, and clickjacking

Embed the preview page with sandbox granting only <code>allow-scripts</code>. Attempt to access the DOM from the parent page and inspect the opaque origin. Send postMessage from a valid origin and an invalid origin; the listener handles only valid messages.

Set <code>frame-ancestors 'self'</code> for the main application and attempt to embed it from <code>attacker.test</code>. Confirm the content is blocked. Create an inline script without a nonce to verify CSP enforcement.

### Part E: Threat model

Draw a diagram of origins, cookies, storage, iframes, and APIs. Mark where data can be read, where requests can be sent, and where authorization is needed. Select the three highest-impact risks and propose corresponding controls.

Complete a results table with columns: ID, browser, source/destination origin, boundary, action, expected, actual, evidence, and conclusion. Remove mock data after completion.

## 14. Key takeaways

- The browser security boundary consists of multiple layers: process sandbox, site isolation, origin, browsing context, cookies, storage, and API permissions.
- Process isolation is a browser implementation mechanism; it does not replace SOP or authorization.
- An origin consists of scheme, host, and port; site serves other policies such as SameSite.
- SOP restricts reading cross-origin data yet does not block all requests.
- CORS allows reading responses per server policy; it does not replace authentication, authorization, or CSRF protection.
- Cookies are not isolated by port; Domain, Path, Secure, HttpOnly, and SameSite serve different roles.
- Storage may be partitioned by top-level site; real browsers and embedding contexts must be tested.
- Iframe sandboxes need minimal permissions; postMessage must validate origin, source, and schema.
- CSP, Trusted Types, COOP, COEP, CORP, Permissions Policy, and frame-ancestors control different aspects of boundaries.
- XSS can run with the permissions of the affected origin; CSRF exploits how browsers send cookies; clickjacking exploits UI embedding.
- HTTPS and secure contexts enable many protection mechanisms yet do not prove an application is secure.
- Threat models must identify assets, actors, data flows, boundaries, and impact if a boundary is bypassed.
