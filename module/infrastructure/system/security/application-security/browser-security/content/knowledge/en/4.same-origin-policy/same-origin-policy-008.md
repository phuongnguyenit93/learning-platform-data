# Limitations of the Same-Origin Policy (SOP)

## 1. Problem statement: what does SOP protect and where does it stop?

The **Same-Origin Policy (SOP)** is a foundational browser isolation boundary: code running inside a document belonging to one origin generally cannot arbitrarily read the DOM or protected data of a document belonging to another origin. For standard HTTP(S) URLs, an origin is defined by **scheme, host, port**.

For example:

- `https://shop.example.test` and `https://shop.example.test/cart`: same origin.
- `https://shop.example.test` and `https://api.example.test`: cross-origin due to different host.
- `http://localhost:3000` and `http://localhost:4000`: cross-origin due to different port.
- `http://shop.example.test` and `https://shop.example.test`: cross-origin due to different scheme.

If you only remember "SOP forbids one website from accessing another website", you will misunderstand many security behaviors. SOP **is not a network firewall, authentication mechanism, authorization control, XSS filter, or anti-CSRF solution**. Certain cross-origin interactions are intentionally allowed by browsers because the web needs links, forms, images, stylesheets, scripts, and iframes from multiple sources.

The **"Limitations of SOP"** lesson belongs to the **Same-origin policy** chapter of module `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`. Within web application security, understanding exact limitations helps design CORS, cookies, CSP, Trusted Types, iframe sandboxes, and security headers deliberately, while identifying what **must be decided by the backend**.

### Learning objectives

After this lesson, you should be able to:

1. Distinguish **sending requests**, **embedding resources**, **reading responses**, **reading DOM**, **executing scripts**, and **mutating server state**.
2. Point out concrete examples proving SOP does not block all cross-origin activity.
3. Explain why **CSRF**, **clickjacking**, **XSS**, or indirect information leaks can still occur even when SOP is working properly.
4. Understand controlled exceptions such as **CORS** and **`postMessage`**, along with sender verification responsibilities.
5. Analyze complementary defense layers: `SameSite` cookies, CSRF tokens, CSP, Trusted Types, `frame-ancestors`, CORP, COOP, COEP, and backend permission checks.
6. Observe real behavior using DevTools and local experiments, avoiding drawing conclusions from a single Console error line.

## 2. Boundary map: SOP is not the answer to every action

The following diagram illustrates typical flows in an e-commerce application:

~~~mermaid
flowchart LR
    U["User"] --> A["Frontend<br/>https://shop.example.test"]
    A -->| "fetch()" | B["API<br/>https://api.example.test"]
    X["External page<br/>https://outside.test"] -->| "form / link / image" | B
    A -->| "iframe" | P["Payment<br/>https://pay.vendor.test"]
    A -->| "script src" | S["Third-party script<br/>https://cdn.vendor.test"]
    P <-->| "postMessage" | A
    D["User data<br/>review / URL / JSON"] --> A
~~~

There are at least **five distinct boundaries** in the diagram:

| Boundary | Security question | Primary controller |
| --- | --- | --- |
| Frontend ↔ cross-origin API response | Can JavaScript read the response? | SOP and CORS in browser; backend configures CORS. |
| External page → request to API | Is the request sent? If it arrives, is it executed? | Browser has certain sending limits; **backend** enforces auth, CSRF, authorization. |
| Frontend ↔ iframe | Can they read each other's DOM? Can it be embedded? | SOP, iframe sandbox, CSP `frame-ancestors`, `postMessage` protocol. |
| CDN script → frontend execution environment | With whose privileges does the script run? | Classic scripts usually run in **the embedding page's** origin; CSP/SRI and dependency management. |
| User data → DOM, HTML, JavaScript | Is data turned into executable code? | Safe DOM APIs, encoding/sanitization, CSP, Trusted Types. |

Saying "cross-origin" is only the first step of analysis. You must ask specifically **what action**, **what resource**, **what permission**, and **who is responsible for blocking it**.

### 2.1. Matrix: "What does SOP normally block?"

| Action from `https://app.example.test` to `https://other.test` | Typical outcome | Limitation or other mechanism |
| --- | --- | --- |
| Read `iframe.contentWindow.document` | **Blocked** if iframe is cross-origin | A few narrow cross-origin operations remain allowed on `WindowProxy`. |
| Read JSON response via `fetch` | **Restricted by CORS** | Request may have been sent; CORS is the protocol for conditional reading. |
| Read `localStorage` of another origin | **No direct access** | Storage/partitioning policies may apply additionally. |
| Submit a cross-origin `<form>` | **Usually permitted** | Easily involves CSRF; server must validate requests. |
| Navigate via link or `location` | **Usually permitted**, depending on context/policy | Navigation does not grant permission to read the target document afterward. |
| Load cross-origin images, CSS, scripts, media | **Usually permitted** | Specific restrictions apply per resource type, CORS, CORP, CSP, and MIME. |
| Embed a cross-origin iframe | **Usually permitted** | Embedded party may refuse via `frame-ancestors` or `X-Frame-Options`. |
| Exchange messages between two windows | **Allowed via `postMessage`** | Parties must verify origin, source, and payload. |
| Send data to external URLs via web mechanisms | **Possible** | SOP is not a system to stop data exfiltration by legitimately running scripts. |
| Call API from a non-browser client | **Not bound by browser SOP** | Protect APIs with authentication, authorization, and server controls. |

The words "usually" and "typical" matter greatly: CSP, Fetch Metadata, mixed content, sandboxing, cookie policies, and browser or network blocking mechanisms can add restrictions. You cannot conclude a request type always succeeds merely because SOP does not block it.

## 3. Limitation one: SOP does not prevent all cross-origin requests

The web needs the ability to link to other pages, submit forms, load images, and embed resources. Therefore, browsers provide many paths to **initiate requests** without requiring JavaScript to hold permission to read the response.

For example, an external page contains a form:

~~~html
<form action="https://account.example.test/profile" method="POST">
  <input type="hidden" name="displayName" value="Changed">
  <button type="submit">Submit</button>
</form>
~~~

If the user triggers the form, the browser can send a POST to `account.example.test`. The creator of the external page **cannot thereby read the response**, yet if the endpoint lacks protection, the request can mutate state on the server.

This is why **SOP is not an anti-CSRF mechanism**.

### 3.1. Sending a request and reading a response are two separate decisions

Suppose page `http://localhost:3000` runs:

~~~js
fetch("http://localhost:4000/status")
  .then((response) => response.json())
  .then(console.log)
  .catch(console.error);
~~~

If the API does not permit origin 3000 via CORS, the browser typically reports an error reading the response. However, for a standard GET request, **the port 4000 server may still have received and processed the request**.

Do not infer:

> "Console reports a CORS error, so the server never saw the request."

That conclusion lacks sufficient evidence. Inspect the **Network** tab, request type, preflight, and backend logs.

### 3.2. "Simple" requests and preflight

CORS uses a **preflight** mechanism for certain cross-origin requests: the browser sends `OPTIONS` to ask the server whether the method/headers are accepted. However, not every request triggers a preflight. Requests meeting specific conditions on method, headers, and content type can proceed immediately without preflight.

For instance, HTML forms with `application/x-www-form-urlencoded` or `multipart/form-data` can generally initiate cross-origin POSTs without requiring CORS to be sent.

Therefore:

- **Having a preflight** is not proof the request is authenticated.
- **Lacking a preflight** is not a vulnerability in itself; it is the web's intended design.
- **Blocking a response via CORS** does not mean state mutation was blocked.
- **Backend** must authenticate the user, verify permissions, and apply CSRF defenses suited to the session mechanism in use.

### 3.3. CSRF: automatically sent cookies are part of the problem

If an application uses session cookies, the browser can automatically attach cookies when sending requests that satisfy cookie policy. An external page can exploit the ability to **initiate requests accompanied by session credentials** if the endpoint lacks defenses.

Common defense layers:

1. State-changing endpoints use appropriate methods; **GET must never perform sensitive business mutations**.
2. For cookie-based sessions, use **CSRF tokens** or an equivalent defense model validated on the server.
3. Validate `Origin`/`Referer` or Fetch Metadata headers suited to the endpoint type; define clear policy when headers are absent.
4. Set appropriate `SameSite`, `Secure`, `HttpOnly`, and `Domain`/`Path` scopes on cookies.
5. Enforce **authentication**, **authorization**, ownership, and business constraints on every request.

**Scenario example:** Endpoint `POST /change-email` only checks the session cookie and accepts the new email from a form. SOP is not enough to prove the user intended to change their email. The API needs CSRF checks and may require re-authentication for sensitive actions.

## 4. Limitation two: SOP permits many forms of cross-origin embedding

A page can display content from another source without being allowed to read the internal data of that content.

~~~html
<img src="https://images.vendor.test/banner.png" alt="Banner">

<link rel="stylesheet" href="https://cdn.vendor.test/site.css">

<iframe
  src="https://payment.vendor.test/checkout"
  title="Checkout"
></iframe>
~~~

The ability to **display/embed** and the permission to **read via JavaScript** are not synonymous.

| Embedded resource | What is usually allowed | What remains restricted |
| --- | --- | --- |
| Cross-origin image | Display image on page | Reading pixels from canvas if the image makes the canvas `tainted` and lacks valid CORS. |
| Cross-origin stylesheet | Apply styles | Directly reading `cssRules` of a cross-origin stylesheet may be blocked by CSSOM protection. |
| Cross-origin iframe | Display external document | Direct access to DOM, cookies, storage, and many frame properties. |
| Classic `<script src>` | Load and execute script if policies permit | **Not** isolated to the origin of the host serving the script; this is a separate risk. |

Embedding types may also be governed by CSP, CORS per resource type, CORP, COEP, MIME type, `nosniff`, browser policies, and server policies. One cannot rely on SOP blocking DOM access to assume all external content is harmless.

### 4.1. An iframe blocked from DOM reading can still enable clickjacking

An attacking page can try embedding a payment or admin page inside an iframe, then overlay UI elements to trick the user into clicking a real button inside. The attacker **does not need to read the iframe's DOM** to cause **clickjacking**; they exploit UI layout, user interaction, and the fact that the page allows embedding.

Defense belongs on **the response of the page needing protection**:

~~~http
Content-Security-Policy: frame-ancestors 'none'
~~~

Or allow a specific parent:

~~~http
Content-Security-Policy: frame-ancestors 'self' https://trusted-portal.example.test
~~~

`frame-ancestors` restricts **who may embed the current page**. Do not confuse it with `frame-src`, which restricts **where the current page may embed content from**.

`X-Frame-Options: DENY` or `SAMEORIGIN` can add compatibility for suitable cases. Business action controls still belong on the backend, even when a page is protected against framing.

### 4.2. Iframe sandbox adds boundaries SOP does not express

Example of a low-trust widget:

~~~html
<iframe
  src="https://widget.vendor.test/preview"
  sandbox="allow-scripts"
  referrerpolicy="no-referrer"
  title="Widget preview"
></iframe>
~~~

`sandbox` restricts an iframe's capabilities. Without `allow-same-origin`, sandboxed content usually has an **opaque origin**, providing stronger restriction than checking URL host alone.

Grant only necessary `allow-*` tokens. In particular, using `allow-scripts` together with `allow-same-origin` for **same-origin** content can defeat sandbox isolation, because the content may find ways to remove the sandbox and reload. For untrusted content, use a separate origin and a narrow, validated `postMessage` protocol.

### 4.3. Third-party scripts are not sandboxed by SOP

A dangerous misconception:

~~~html
<script src="https://cdn.vendor.test/analytics.js"></script>
~~~

A classic script loaded from a CDN normally executes **in the origin and JavaScript environment of the embedding page**. If the script is replaced with malicious code, it can read/modify the DOM and perform actions permitted to the application's own scripts. SOP does not create a "safe zone" merely because `src` is a cross-origin URL.

Complementary measures:

- Load scripts only from sources that are genuinely needed and appropriately trusted.
- Use CSP `script-src` with a strict policy; consider nonces/hashes where appropriate.
- Use **Subresource Integrity (SRI)** for static resources whose exact version you need to verify; also handle CORS requirements for cross-origin sources when needed.
- Minimize dependencies, control updates, and use cross-origin iframes to isolate low-trust widgets.
- Do not treat **Trusted Types** as an isolation mechanism for external scripts: it protects certain DOM sinks, without changing the origin of running scripts.

## 5. Limitation three: SOP offers no protection once malicious code runs in the same origin

SOP treats scripts running in a document of `https://app.example.test` as code holding that environment's privileges under active policies. If the application feeds untrusted data into HTML or script sinks, **XSS** can cause attacker-controlled code to run **right inside the legitimate origin**.

Buggy example:

~~~js
const username = new URLSearchParams(location.search).get("name") ?? "";
document.querySelector("#welcome").innerHTML =
  "Hello, " + username;
~~~

`innerHTML` parses the string as HTML; data from the URL query can create unintended markup or handlers. SOP **does not** help distinguish "developer-written script" from "XSS-injected script" once both reside inside the same execution environment.

Safe handling when only displaying text:

~~~js
const username = new URLSearchParams(location.search).get("name") ?? "";
document.querySelector("#welcome").textContent =
  "Hello, " + username;
~~~

Necessary measures:

- Use **text**-accepting DOM APIs such as `textContent` when HTML is not needed.
- If HTML input is truly required, use a maintained, strictly configured **sanitizer**, plus context-aware encoding when rendering.
- Avoid dangerous sinks such as `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `eval`, or executable code constructed from untrusted strings.
- Use **CSP** as an impact-reduction layer, e.g., restricting script sources and inline execution.
- Consider **Trusted Types** on supporting browsers to curb passing unchecked strings into DOM injection sinks.

Illustrative policy configuration example:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; object-src 'none'; base-uri 'none'
~~~

The nonce must be generated randomly and unpredictably for **each HTML response** and attached to authorized scripts. Policies must be designed and tested to match the application's actual resources. Configuring CSP does not replace fixing XSS at the source.

Trusted Types can reinforce the data/HTML boundary:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types appPolicy
~~~

This is merely a policy illustration: the application must define a policy matching required functionality and **actually sanitize data** if accepting HTML. Trusted Types is not supported identically by default across all browsers.

### 5.1. Why is `HttpOnly` not enough when XSS exists?

`HttpOnly` cookies prevent cookie access via `document.cookie`, yet XSS running in the legitimate origin can still perform actions normally permitted to the frontend, such as calling APIs in the user's session, reading same-origin DOM or responses, or altering the UI to deceive users.

Therefore, "having `HttpOnly` and having SOP" does not render XSS harmless. You must prevent data from turning into executable code and enforce business permissions on the server.

## 6. Limitation four: CORS opens controlled reads but is not an authorization mechanism

CORS (**Cross-Origin Resource Sharing**) adds a mechanism allowing browsers to provide cross-origin responses to JavaScript of server-approved origins.

Suppose a page at `https://app.example.test` wants to read API `https://api.example.test`:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
~~~

The API may return:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
~~~

When genuinely using and allowing cross-origin cookies/credentials, the client can write:

~~~js
fetch("https://api.example.test/v1/orders", {
  credentials: "include"
});
~~~

And the API must respond under appropriate conditions, for example:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Whether cookies are sent still depends on `Domain`/host, `SameSite`, `Secure`, and browser cookie policies. `credentials: "include"` does not force the browser to bypass those rules.

### 6.1. What CORS does not do

1. **Does not authenticate the caller.** A non-browser client can forge an `Origin` header or omit it; SOP/CORS does not protect APIs from clients freely sending HTTP.
2. **Does not decide which orders a user may read.** Business permissions must still be checked on the backend.
3. **Does not prevent CSRF** in all scenarios. Forms or certain requests can be sent cross-origin without needing to read responses.
4. **Does not automatically stop requests from reaching the server** when JavaScript encounters a CORS error.
5. **Does not restrict execution of embedded scripts** by script-source origin rules.
6. **Does not guarantee that an allowlisted origin remains trustworthy at all times**: the origin could suffer XSS or compromise.

### 6.2. Misconfigured CORS can break the read boundary

Anti-pattern example:

~~~http
Access-Control-Allow-Origin: https://untrusted.test
Access-Control-Allow-Credentials: true
~~~

If `untrusted.test` is not a trusted origin and the API returns sensitive data via cookies, this policy can allow JavaScript from that origin to read responses using session credentials under permitting cookie/browser conditions. Likewise, **reflecting any `Origin` header** without an allowlist creates an overly permissive configuration.

Avoid naive checks:

~~~js
// Unsafe: an attacker can use api.example.test.attacker.test
if (origin.includes("example.test")) {
  allowCors(origin);
}
~~~

Replace with an allowlist of **full origins**:

~~~js
const allowedOrigins = new Set([
  "https://app.example.test",
  "https://admin.example.test"
]);

if (allowedOrigins.has(requestOrigin)) {
  // Configure CORS appropriately for the resource and authentication method.
}
~~~

Pay attention to both scheme and port; `https://app.example.test:8443` is a different origin from `https://app.example.test`.

### 6.3. `mode: "no-cors"` is not "disabling security"

Another misconception is trying to fix CORS errors with:

~~~js
const response = await fetch("https://api.example.test/private", {
  mode: "no-cors"
});

console.log(response.type); // Typically: "opaque"
~~~

For standard cross-origin `no-cors` requests, JavaScript receives only an **opaque response**, unable to read the body or most response information. `no-cors` also restricts certain method/header choices code can use; it is not a shortcut to read SOP-blocked JSON.

## 7. Limitation five: origin is not synonymous with site or cookie scope

Origin is defined by `scheme + host + port`. In the **schemeful same-site** model, a site for HTTP(S) URLs is typically based on the scheme and **registrable domain** according to the Public Suffix List.

| Addresses A ↔ B | Origin relationship | Site relationship |
| --- | --- | --- |
| `https://app.example.test` ↔ `https://api.example.test` | Cross-origin | Same-site |
| `https://app.example.test` ↔ `https://app.example.test:8443` | Cross-origin | Same-site |
| `https://app.example.test` ↔ `http://app.example.test` | Cross-origin | Cross-site under schemeful model |
| `https://app.example.test` ↔ `https://other.test` | Cross-origin | Cross-site |

Cookies are not completely isolated by the origin tuple:

- Cookies evaluate host/`Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, and other policies.
- **Port is not a separate boundary for cookies**. Two services on the same host on different ports can relate to the same matching cookie.
- `localStorage` and IndexedDB are in principle bound to origins, though modern browsers also enforce context-based partitioning.
- `SameSite` evaluates the **site** relationship, not simply origin comparison.

Session cookie example:

~~~http
Set-Cookie: __Host-session=opaqueValue; Secure; HttpOnly; Path=/; SameSite=Lax
~~~

The `__Host-` prefix in supporting browsers requires `Secure`, `Path=/`, and no `Domain`, helping keep the cookie scoped to the originating host. It does not replace authentication or anti-CSRF controls.

### 7.1. Cross-origin subdomains can still be same-site

Suppose:

- Main app: `https://app.example.test`.
- API: `https://api.example.test`.
- Legacy subdomain: `https://legacy.example.test`.

All three URLs are cross-origin to one another yet may be same-site. If `legacy` is compromised, relying solely on `SameSite=Lax` or `SameSite=Strict` may not exclude requests from that subdomain to the API; they may be treated as same-site.

Consequently, you must evaluate trust levels across subdomains, hosts serving customer-controlled content, cookie scopes, and backend rules, beyond SOP comparisons.

### 7.2. Do not rely on `document.domain` to "relax" origin

`document.domain` is an old mechanism once used to relax host constraints between certain documents under the same domain zone. This mechanism is **deprecated**, has major limitations, and provides no general permission-sharing solution for `fetch`, storage, or modern isolation mechanisms.

New designs should use explicit origins, authorized APIs, and controlled `postMessage` communication. When forced to integrate with legacy systems, verify behavior on target browsers instead of treating `document.domain` as a security shortcut.

## 8. Limitation six: `postMessage` is an intentional exception; the receiver must validate

SOP prevents direct DOM access between most cross-origin documents, yet provides a communication channel via `window.postMessage`. This is a **permitted data-exchange mechanism**, not a guarantee that every message is safe.

For example, a parent page has a payment iframe:

~~~html
<iframe
  id="checkout"
  src="https://pay.vendor.test/checkout"
  title="Payment gateway"
></iframe>
~~~

Send a message to a specific target:

~~~js
const checkout = document.querySelector("#checkout");

checkout.contentWindow.postMessage(
  { type: "checkout-init", orderId: "order-123" },
  "https://pay.vendor.test"
);
~~~

Receive messages from the iframe:

~~~js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://pay.vendor.test") return;
  if (event.source !== checkout.contentWindow) return;

  const data = event.data;
  if (!data || typeof data !== "object") return;
  if (data.type !== "checkout-status") return;
  if (typeof data.orderId !== "string") return;

  // This is only a client-side signal.
  // The server must verify real status with the payment provider.
  refreshOrderStatusFromBackend(data.orderId);
});
~~~

Four limitations to remember:

1. **`postMessage` does not authenticate the sender automatically.** Check `event.origin` and, when appropriate, `event.source`.
2. **`event.data` is untrusted data.** Validate schema, types, length bounds, and business meaning.
3. **`targetOrigin: "*"`** can leak data if the target window navigates to another origin; use only when truly justified by design.
4. **`event.origin === "null"`** does not prove the same trusted special origin: distinct opaque origins can all serialize to `"null"`.

Any state involving payments, authorization, or critical transactions must be verified by the backend. Browser messages should carry only necessary data and signals.

### 8.1. Very limited rights on cross-origin `WindowProxy`

When holding a reference to a cross-origin window or iframe, JavaScript generally cannot read `document`, yet can perform certain limited operations depending on policy, such as sending messages or certain types of navigation. This is intentional behavior to support the web, not proof that the DOM has been exposed.

When opening another tab:

~~~html
<a
  href="https://external.example.test/"
  target="_blank"
  rel="noopener noreferrer"
>External page</a>
~~~

`noopener` helps sever the `window.opener` relationship to reduce attacks like tabnabbing. `noreferrer` reduces sending referrer information; both are not mandatory in every flow if they impact business tracking.

## 9. Limitation seven: indirect leak channels still exist

SOP usually blocks JavaScript from directly reading the body or DOM of another origin, yet **does not absolutely guarantee that every characteristic of a cross-origin resource is hidden**.

Variants studied under **Cross-Site Leaks (XS-Leaks)** can exploit observable differences between cases: whether a resource loads, how redirects behave, response timing, interaction state, or embedding behavior in certain browsers/contexts.

Threat model example:

1. An endpoint returns different responses depending on whether the user is logged in or owns a resource.
2. An external page cannot read the JSON due to SOP.
3. Yet through behaviors browsers allow observing, the external page can infer **one bit of information** from success/failure, timing, or load/embed behavior.
4. Repeating observations can lead to information leakage without ever directly reading response contents.

Feasibility depends heavily on the API, browser, and other policies. One should not infer from a conceptual example that every `load`/`error` signal allows reading cross-origin HTTP status or content.

### 9.1. Leak-reduction layers alongside SOP

| Measure | Primary effect | Limitation to understand |
| --- | --- | --- |
| `Cross-Origin-Resource-Policy` (CORP) | Lets a resource declare the scope within which it may be embedded/loaded in corresponding `no-cors` contexts | Does not replace authentication and is not a general API access controller. |
| `Cross-Origin-Opener-Policy` (COOP) | Controls relationships between top-level documents and other windows in a browsing context group | Can affect popups/federated login. |
| `Cross-Origin-Embedder-Policy` (COEP) | Imposes stricter conditions when embedding cross-origin resources, depending on mode | Can break incompatible CDNs, widgets, and iframes. |
| Fetch Metadata headers | Helps backend distinguish request contexts such as same-origin, same-site, cross-site | Requires server policies per endpoint and handling clients that omit headers. |
| `Cache-Control`, endpoint design | Reduces leaks via caching and sensitive responses | Does not eliminate all XS-Leaks on its own. |
| Redesigning sensitive behavior | Avoids exposing state differences via embeddable resources or incidental requests | Requires threat-model analysis and real-world verification. |

Example resource permitting only certain embedding scenarios:

~~~http
Cross-Origin-Resource-Policy: same-origin
~~~

Example page requiring cross-origin isolation can evaluate:

~~~http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
~~~

These headers must be compatibility-tested against real resources, login flows, popups, and widgets. They **do not** eliminate the need for CSRF, XSS, clickjacking defenses, or backend authorization.

### 9.2. The browser is not a firewall against API access

An API with secret data that relies solely on CORS/SOP will be unprotected when the client is:

- `curl` or an arbitrary HTTP program;
- a native application or another server;
- script running inside an API-permitted origin that suffers XSS;
- a client accessing from testing tools or services not bound by browser policies.

CORS is useful for controlling read permissions **inside a browser environment**, not trusted access control on the backend. APIs need identity verification, authorization, and rate/access limits as required.

## 10. Limitation eight: not every network channel follows the same CORS rules

Some browser communication mechanisms have their own protection models. **WebSocket** is an important example: WebSocket connections from a browser can send an `Origin` header during the handshake, yet do not follow the preflight/`Access-Control-Allow-Origin` mechanism of standard CORS `fetch`.

Client example:

~~~js
const ws = new WebSocket("wss://realtime.example.test/socket");

ws.addEventListener("open", () => {
  ws.send(JSON.stringify({ type: "subscribe", channel: "order-status" }));
});
~~~

If a WebSocket server uses cookies or authentication methods subject to cross-origin conditions, it must **check `Origin` against an allowlist** during the handshake where appropriate, authenticate the session, authorize each channel, and validate messages. You cannot simply configure CORS for HTTP endpoints and assume WebSockets are equivalently protected.

Other APIs such as WebRTC, BroadcastChannel, Service Workers, canvas, or Web Storage also have their own scopes and access conditions. Each surface must be evaluated under the policies that apply to it; do not assume SOP has a single global "switch" for all permissions.

### 10.1. DNS and connectivity do not define origin identity

Origin evaluates **the host in the URL**, not just the destination IP at connection time. Two different hostnames can point to the same IP yet remain cross-origin. Conversely, DNS can change a hostname's target IP over time; SOP itself is not designed as an internal network firewall policy.

When designing local/admin systems, add server- and network-level controls: authentication, `Host` validation where appropriate, restricted access to admin services, and policies for requests targeting private networks. Some browsers have mechanisms protecting private network requests, yet one should not rely on a specific browser feature to omit backend defenses.

## 11. Case study: e-commerce store with frontend, API, and partner widget

Suppose a system consists of:

| Component | Address | Security expectation |
| --- | --- | --- |
| Storefront | `https://shop.example.test` | Displays catalog and user orders. |
| API | `https://api.example.test` | Returns authorized data, processes orders. |
| Admin portal | `https://admin.example.test` | Only authorized staff may operate. |
| Review widget | `https://reviews.vendor.test` | Displays third-party content, limiting impact on the main page. |
| Payment gateway | `https://pay.vendor.test` | Exchanges messages and verifies transactions. |
| External page | `https://outside.test` | Must not read personal data or trigger unintended changes. |

### Scenario A: External page submits an address-change form

SOP prevents `outside.test` from reading `shop.example.test`'s DOM, yet the external page can submit a POST form to the API. If the request carries a session cookie and the API lacks CSRF tokens/appropriate origin checks, the change can still happen.

**Remediation:** CSRF token or equivalent defense, server-side permission and ownership checks, proper cookie configuration. CORS is not the primary answer for this scenario.

### Scenario B: Third-party widget is compromised

If `shop` embeds the widget using a classic `<script src>`, the script executes in the frontend environment. SOP does not isolate this code.

**Remediation:** limit dependencies, enforce integrity and load sources, strict CSP, or use a cross-origin iframe with sandboxing where possible. Control data entering the DOM to prevent XSS.

### Scenario C: Admin portal is framed inside a spoofed page

If `admin` permits embedding, an external page can attempt clickjacking, even without reading the iframe's DOM.

**Remediation:** appropriate `frame-ancestors`, optionally supplemented by `X-Frame-Options`. Admin endpoints still require server-side authorization.

### Scenario D: API grants overly permissive CORS

If the API allows arbitrary origins and permits credentials, data can be read by scripts on untrusted origins under matching cookie/browser conditions.

**Remediation:** exact origin allowlist, restrict credentials, never reflect unchecked `Origin`, authorize per record, and monitor configuration.

### Scenario E: Iframe sends "payment completed"

A `postMessage` from an iframe can be spoofed or contain bad data if the parent page does not validate origin and schema. Even a message from the right source is not itself proof of transaction settlement.

**Remediation:** check `event.origin`, `event.source`, schema; have the backend reconcile status from a trusted source.

## 12. Hands-on verification of real behavior

Perform the following tests only in **localhost or staging environments you control**. The goal is to observe mechanism boundaries, not to call endpoints of other systems without authorization.

### Test A — Distinguish "send" and "read"

Two simple servers are needed:

- Frontend: `http://localhost:3000`.
- API: `http://localhost:4000`.

Have the API expose `GET /hello` returning JSON, **initially without** `Access-Control-Allow-Origin`.

In the frontend page's Console:

~~~js
fetch("http://localhost:4000/hello")
  .then((r) => r.json())
  .then(console.log)
  .catch((e) => console.error("Read restricted:", e));
~~~

Observations:

1. Console may report a CORS error.
2. The **Network** tab and API logs can show the GET request still reached the API.
3. Add the header `Access-Control-Allow-Origin: http://localhost:3000` to the API and retry.
4. When CORS is valid and the response has no other errors, the script can read the JSON.

**What this proves:** SOP/CORS typically restricts JavaScript's permission to **read the response**, not a guarantee that the request never reached the server.

### Test B — `no-cors` and opaque response

Using the two local origins above, run:

~~~js
const result = await fetch("http://localhost:4000/hello", {
  mode: "no-cors"
});

console.log(result.type);   // Usually "opaque"
console.log(result.status); // Usually 0 for an opaque response
~~~

You cannot use `result.json()` to extract real JSON from an opaque response. If body reading fails, that is an intended limitation, **not** a "CORS bypass" measure.

### Test C — Cross-origin iframe and clickjacking defense

On frontend `http://localhost:3000`, embed test page `http://localhost:4000`:

~~~html
<iframe
  id="target"
  src="http://localhost:4000/"
  title="Demo page"
></iframe>
~~~

In the parent page's Console:

~~~js
const target = document.querySelector("#target");

try {
  console.log(target.contentWindow.document.title);
} catch (error) {
  console.log("Cannot read cross-origin DOM:", error.name);
}
~~~

Reading is expected to be denied due to differing ports.

Next, add this header on the **embedded page's response**:

~~~http
Content-Security-Policy: frame-ancestors 'none'
~~~

Reload and check Console/Network. Supporting browsers will refuse to embed the iframe.

**What this proves:** Blocking DOM reading via SOP and blocking **page embedding** via `frame-ancestors` are two separate types of defense.

### Test D — External script holds the embedding page's privileges

Create a harmless test script you control and include it in the test page:

~~~html
<script src="http://localhost:4000/demo.js"></script>
~~~

Script `demo.js`:

~~~js
console.log("Script from port 4000 server");
console.log("Execution environment origin:", location.origin);
document.body.dataset.demoScriptExecuted = "true";
~~~

If the page on port 3000 permits loading the script under active CSP/policies, the `location.origin` log will show **the embedding page's origin**, `http://localhost:3000`. The DOM on port 3000 is also modified.

**What this proves:** Loading a script from a cross-origin source does not automatically create an isolated execution sandbox for classic scripts.

### Test E — Securing messages

Create two test pages with an iframe and implement a `postMessage` flow. On the receiver side, start with:

~~~js
window.addEventListener("message", (event) => {
  if (event.origin !== "http://localhost:4000") return;
  if (event.data?.type !== "demo-ready") return;

  console.log("Valid message from demo iframe");
});
~~~

Then:

1. Send a message from the right origin with the right structure.
2. Send a message without a matching `type` to verify it is ignored.
3. Also validate `event.source` against the expected iframe reference.
4. Never use a message to perform sensitive data changes without backend verification.

**What this proves:** Cross-origin communication channels are intentional exceptions; deciding to trust or ignore a message is the receiver's responsibility.

### Recording results

For each test, build a table:

| Test | Did request appear in Network? | Could JavaScript read data? | Any relevant security header? | Conclusion |
| --- | --- | --- | --- | --- |
| A: `fetch` without CORS | Observe directly | Observe directly | `Access-Control-Allow-Origin` | Sending differs from reading. |
| B: `no-cors` | Observe directly | Observe directly | CORS mode | Opaque response. |
| C: iframe | Observe directly | Observe DOM directly | `frame-ancestors` | Embedding differs from reading. |
| D: external script | Observe directly | Inspect embedding page DOM | CSP `script-src` | Script is not sandboxed by source host. |
| E: `postMessage` | No HTTP request per message | Accepts only validated payloads | Does not replace origin/source check | Message channel requires validation. |

## 13. Choosing controls when SOP is insufficient

| Threat or requirement | How does SOP help? | Layer needed in addition |
| --- | --- | --- |
| External origin wants to read API JSON | Usually blocks without valid CORS | Exact CORS allowlist, authentication, authorization. |
| External page submits data-changing form | Does not block all cross-origin form POSTs | CSRF token/equivalent defense, origin and permission checks on backend, `SameSite`. |
| External page embeds admin UI | Prevents cross-origin DOM read but not necessarily embedding | CSP `frame-ancestors`, optionally add `X-Frame-Options`. |
| User data turns into script | Does not distinguish malicious script once running inside origin | Safe DOM APIs, sanitize/encode, CSP, Trusted Types. |
| CDN serves malicious script | Does not isolate classic scripts | Dependency control, CSP, SRI, separate origin/iframe for low-trust widgets. |
| Parent/iframe exchange messages | Allows `postMessage` channel | Verify origin/source, schema, limit impact, server verification. |
| Information leak via indirect signals | Restricts many forms of direct reading | XS-Leaks analysis, CORP/COOP/COEP, Fetch Metadata, cache and endpoint controls. |
| API accessed by non-browser client | Does not enforce browser SOP | Authentication, authorization, rate/access limits on server/network. |
| WebSocket opened from another page | Does not enforce CORS like `fetch` | Appropriate `Origin` check, authentication, per-message/channel authorization. |

### 13.1. Quick reasoning workflow

~~~mermaid
flowchart TD
    A["Cross-origin flow present?"] --> B{"What is the primary action?"}
    B -->| "Read DOM / storage" | C["SOP and document policies"]
    B -->| "Read API response" | D["CORS + server auth/authorization"]
    B -->| "Send state-changing request" | E["CSRF + server auth/authorization"]
    B -->| "Embed UI" | F["frame-ancestors / sandbox"]
    B -->| "Load script / handle HTML" | G["CSP / SRI / encoding / Trusted Types"]
    B -->| "Send message" | H["postMessage origin + source + schema"]
    C --> I["Test actual behavior"]
    D --> I
    E --> I
    F --> I
    G --> I
    H --> I
~~~

## 14. Common misconceptions

1. **"SOP stops website A from sending requests to website B."** False as an absolute statement: many requests are sent, especially navigation, forms, and embedded resources.
2. **"Getting a CORS error means the request never reached the backend."** Not necessarily; check Network and server logs.
3. **"Enabling CORS for the frontend secures the API."** No; the API still needs authentication and authorization.
4. **"If you cannot read the iframe, clickjacking is impossible."** False; clickjacking does not require reading the iframe's DOM.
5. **"Code from a cross-origin CDN lacks the page's privileges."** False for classic scripts embedded into a document.
6. **"XSS is blocked by SOP because the malicious script came from another source."** False; once the script executes within the application's origin, the boundary has been breached.
7. **"`mode: no-cors` helps read APIs blocked by CORS."** False; responses are normally opaque.
8. **"`SameSite` and `Same-Origin` are the same comparison."** False; same-site evaluates a different boundary affecting how cookies are sent.
9. **"`postMessage` automatically guarantees messages are trustworthy."** False; the receiver must validate origin, source, and payload.
10. **"SOP blocks every information leak between two pages."** Not absolute; XS-Leaks exploit indirect signals under certain conditions.
11. **"CORS is enough to protect WebSockets."** False; WebSockets have their own handshake and control model.
12. **"Security headers alone remove the need for server-side permission checks."** False; headers primarily act as browser behavior controls.

## 15. Checklist when reviewing a web application

- [ ] List the frontend, API, iframes, script sources, WebSockets, popups, and the origin of each component.
- [ ] Distinguish **sending requests**, **reading responses**, **reading DOM**, **embedding pages**, **executing scripts**, **receiving messages**, and **mutating backend state**.
- [ ] For APIs, check authentication/authorization independently of CORS.
- [ ] For cookie-authenticated requests that mutate data, check CSRF, `Origin`/`Referer` or Fetch Metadata per design, and `SameSite`.
- [ ] For untrusted content, check DOM sinks, encoding/sanitization, CSP, and Trusted Types if supported.
- [ ] For third-party resources, assess what privileges scripts hold; apply CSP, SRI, or iframe isolation where appropriate.
- [ ] For iframes, distinguish `frame-src`, `frame-ancestors`, `sandbox`, and each origin's DOM rights.
- [ ] For `postMessage`, check `event.origin`, `event.source`, and payload structure; minimize sensitive data in messages.
- [ ] For WebSocket channels, check `Origin` and permissions on the server; do not assume CORS protects the handshake.
- [ ] For sensitive endpoints, consider XS-Leaks, CORP/COOP/COEP, caching, and mechanisms restricting out-of-context requests.
- [ ] Use DevTools and server logs to verify conclusions; do not infer from a single Console error.

**Academic conclusion:** SOP is an **important yet specifically scoped boundary**, primarily restricting access and read permissions across different origins. It does not block all cross-origin requests, does not prohibit embedding on its own, does not isolate classic scripts from CDNs, does not verify business permissions, and does not solve all indirect leaks. Proper browser security design places each threat at **its right boundary and with the right defense mechanism**: SOP/CORS for read access, CSRF and backend authorization for data mutation, CSP/Trusted Types for preventing data from becoming script, `frame-ancestors` for clickjacking, validated `postMessage` for cross-origin communication, and additional isolation policies when required by the threat model.
