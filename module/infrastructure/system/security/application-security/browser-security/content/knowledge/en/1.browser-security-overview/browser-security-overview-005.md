# Trust Boundaries in the Browser

## 1. Why Understanding Trust Boundaries Matters

The browser continuously processes data arriving from multiple parties: application code, APIs, third-party pages, advertisements, downloaded files, and user-submitted content. Each party has a different privilege level and trust level. A **trust boundary** is the point where data, commands, or access rights cross from one control domain into another. At that point, the system must decide which party is allowed to **send**, **read**, **execute**, **embed**, **store**, or **use the user's identity**.

In web application security, the browser is an important policy enforcement component, yet it cannot replace server-side checks. For instance, the **Same-Origin Policy (SOP)** generally prevents JavaScript from one origin from reading data at another origin; it does not by default prevent submitting forms or loading images to that origin. This distinction explains why applications still need **CSRF** defenses, why configuring **CORS** is not an authentication mechanism, and why **XSS** can break trust right inside a valid origin.

After this lesson, learners will be able to:

- Correctly identify **origin**, **site**, **browsing context**, cookie scope, and the data regions protected by the browser.
- Diagram data flows across trust boundaries in a web application with APIs, iframes, and third parties.
- Explain which boundaries are enforced by SOP, CORS, cookies, sandboxing, CSP, or security headers, and which must still be controlled on the server side.
- Identify where XSS, CSRF, clickjacking, and `postMessage` bugs arise, and choose appropriate defensive measures.
- Verify conclusions using DevTools, Network, Console, and controlled experiments.

## 2. Mental Model: Data, Privileges, and Actors

To evaluate a web flow, answer four questions in order:

1. **Who is acting?** JavaScript running in which page, an iframe, a worker, the browser sending requests automatically, or the server itself?
2. **What is the protected asset?** The DOM, API responses, session cookies, storage, camera, or a data-modifying operation?
3. **What is the specific action?** Sending a request, reading a response, executing a script, stealing a cookie, embedding a page, or changing account state?
4. **Who makes the authorization decision?** The browser via SOP/sandbox/CSP, the user via device permissions, or the server via authentication/authorization and CSRF checks?

For example, a frontend at `https://app.example.test` calls an API at `https://api.example.test`:

```mermaid
flowchart LR
    U["User"] --> A["Application Page<br/>app.example.test"]
    N["Untrusted Data<br/>forms, URLs, APIs, third parties"] --> A
    A -->|"fetch: request"| B["API<br/>api.example.test"]
    B -->|"CORS decides if JS reads response"| A
    A <-->|"Validated postMessage"| W["Payment Iframe<br/>pay.vendor.test"]
    E["Untrusted Page<br/>evil.test"] -->|"forms, images, navigation"| B
    E -->|"attempts to embed iframe"| A
```

The diagram reveals multiple independent boundaries: page ↔ API is an **origin boundary**; external content ↔ DOM is a **data/execution boundary**; browser ↔ session cookie is an **identity boundary**; parent page ↔ iframe is a **document boundary**; external page ↔ user interaction is a **UI boundary**. Strong protection at one boundary does not automatically protect another.

### Trust Boundaries Are Not Equivalent to URL Paths

Two paths `/public` and `/admin` on the same `https://app.example.test` belong to the same origin. JavaScript running on one path generally has the ability to interact with same-origin resources and DOM under browser policy. If applications with different trust levels need separation, separating routes or directories alone is not enough; you may need **separate origins**, separate server privileges, and explicit communication policies.

Likewise, data returned from the application's own server does not automatically become safe to inject into HTML. Content created by other users remains untrusted data, even when loaded from the application's official API.

## 3. Origin, Site, and Isolation Scopes

### 3.1. Origin Is the Triple Scheme, Host, Port

For typical web URLs, **origin** is defined by `(scheme, host, port)`. Default ports are normalized: `https://shop.example.test` and `https://shop.example.test:443` have the same origin. Changing the protocol, host, or port generally creates a different origin.

Suppose the base page is `https://shop.example.test`:

| URL to compare | Same origin? | Explanation |
| --- | --- | --- |
| `https://shop.example.test/cart` | Yes | Differs only in path. |
| `https://shop.example.test:443/pay` | Yes | `443` is the default port for HTTPS. |
| `https://shop.example.test:8443` | No | Different port. |
| `https://api.example.test` | No | Different subdomain/host. |
| `http://shop.example.test` | No | Different scheme. |
| `https://example.test` | No | Different host. |

SOP uses origin as the basis for controlling many operations between documents. Reading the DOM of a cross-origin iframe, accessing `localStorage`, and reading responses via `fetch` are generally restricted by origin, though explicit exceptions and allowance mechanisms exist.

Some URLs do not have an origin in the regular triple form. For example, `data:` documents typically carry an **opaque origin**; sandboxed documents without `allow-same-origin` also typically carry a distinct origin that cannot match normal URL origins. `blob:` usually inherits the origin of the environment that created it. Do not infer the privileges of `about:blank`, `file:`, or sandboxed documents solely from the displayed URL string: the document's creation context and browser rules matter too.

### 3.2. Site Is Often Broader Than Origin

In the **schemeful same-site** model, the *site* of an HTTP(S) URL is typically determined from its **scheme** and **registrable domain** (based on the Public Suffix List). For example, `https://shop.example.test` and `https://api.example.test` are cross-origin yet share the site `https://example.test`. Meanwhile, `http://shop.example.test` is cross-site relative to the HTTPS version under schemeful same-site.

| Two addresses | Origin relationship | Site relationship (schemeful) |
| --- | --- | --- |
| `https://app.example.test` ↔ `https://api.example.test` | Cross-origin | Same-site |
| `https://app.example.test` ↔ `https://app.example.test:8443` | Cross-origin | Same-site |
| `https://app.example.test` ↔ `http://app.example.test` | Cross-origin | Cross-site |
| `https://app.example.test` ↔ `https://other.test` | Cross-origin | Cross-site |

This distinction is especially important:

- **CORS** governs whether JavaScript can read **cross-origin** responses.
- Cookie **`SameSite`** primarily evaluates **same-site/cross-site** context, not "same origin" in the port-inclusive sense.
- A compromised subdomain can be **same-site** with the main application while still being **cross-origin**. Thus `SameSite` does not replace permission checks, CSRF tokens, or securing individual subdomains.

### 3.3. Storage and Identity Boundaries Do Not Fully Overlap

| Object | Primary scope/boundary | What to note |
| --- | --- | --- |
| Document DOM and JavaScript | Origin, iframe policies, and document | Scripts loaded from a CDN via standard `<script src>` **run with the embedding page's privileges**. |
| `localStorage`, IndexedDB | Primarily by origin; browsers may add partitioning depending on context | Not shared by default between cross-origin `app` and `api`. |
| Cookie | Host/`Domain`, `Path`, `Secure`, `SameSite`, and other attributes | Cookies are not isolated by port; `Path` is not a strong security isolation mechanism. |
| API Session | Authentication, authorization, and state on the **server** | SOP does not decide whether a user is authorized to modify an account. |
| Service worker | Origin and registration scope | A service worker can handle requests within its permitted scope; compromised scripts pose a persistent risk. |
| Iframe | Origin, `sandbox`, CSP, and feature policies | Can display cross-origin content without implying permission to read its DOM. |

Modern browsers also implement various forms of **storage partitioning** keyed by top-level site to reduce cross-site tracking. Specifics differ across browsers and modes; never rely on a specific partitioning behavior as a substitute for application authentication and authorization design.

## 4. Same-Origin Policy: Blocking Read Access, Not Every Request

SOP is the core principle restricting one origin from directly reading or manipulating protected data of another origin. It **does not mean** all cross-origin interactions are forbidden.

| Action from `https://app.example.test` to another origin | Usually allowed by browser? | Distinction to keep in mind |
| --- | --- | --- |
| Submitting an HTML form or navigating to another URL | Yes, subject to other policies | Being able to **send** does not prove the sender is allowed to modify data. |
| Displaying images, stylesheets, scripts from another origin | Usually yes | Standard scripts run in the **embedding page's origin**; they are not sandboxed merely by loading from another host. |
| Embedding a cross-origin iframe | Usually yes, unless forbidden by CSP/X-Frame-Options | The parent page generally cannot read or modify the DOM inside the iframe. |
| `fetch`/XHR to a cross-origin API | Can be sent; reading response is governed by CORS | A request may reach the server even if JavaScript later gets a CORS error. |
| Reading cross-origin `iframe.contentWindow.document` | No | Only a very limited set of cross-origin properties/operations is allowed. |
| Drawing a cross-origin image onto canvas and reading pixels | Restricted unless properly permitted | The canvas can be marked *tainted*. |

**Scenario:** An attack page creates `<form action="https://bank.example.test/transfer" method="POST">`. SOP is not an authorization check for money transfers; the browser can submit the form. Whether cookies are sent depends on `SameSite` and other rules. Regardless, the server must verify identity, action permissions, and CSRF protections for state-changing requests.

### 4.1. CORS Is a Controlled Exception for Read Access

**Cross-Origin Resource Sharing (CORS)** is a protocol using HTTP headers for a server to allow the browser to expose responses to JavaScript from another origin. For example, frontend `https://app.example.test` needs to read JSON from `https://api.example.test`:

```http
GET /v1/profile HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
```

If the API intentionally allows that origin, the response may contain:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json
```

On the frontend side, if the application actually needs to send cross-origin cookies, `fetch` must configure credentials:

```js
const response = await fetch("https://api.example.test/v1/profile", {
  credentials: "include",
});
if (!response.ok) throw new Error("Failed to load profile");
const profile = await response.json();
```

`credentials: "include"` only tells the browser it is **permitted to consider** sending credentials; cookies still depend on host/domain scope, `Secure`, `SameSite`, browser cookie policies, and request context. For credentialed responses, the server must not use `Access-Control-Allow-Origin: *`; it must allow a specific origin and return `Access-Control-Allow-Credentials: true` when appropriate. If reflecting `Origin` dynamically from an allowlist, `Vary: Origin` helps caches distinguish response versions.

Some cross-origin requests are **preflighted** by the browser with `OPTIONS` to ask whether the method and headers are allowed. However, not every request triggers a preflight. For instance, standard HTML forms can send types of requests without CORS. **Preflight is not authentication, CORS is not CSRF defense, and CORS configuration does not replace API authorization.**

### 4.2. Interpreting "CORS Error" Outcomes Correctly

When Console reports a CORS error, the cause is usually that JavaScript was not permitted to read the response due to missing or mismatched allowance headers. The server **may have already received and processed the request**. Being "unable to read the answer" does not undo the impact of a data-modifying request. When investigating, inspect the **Network** tab, server-side logs, and request type; never deduce that a request was never sent solely from a Console error.

## 5. Data → Executable Code Boundary: XSS

SOP trusts JavaScript running inside an application's origin according to that origin's permission model. If attacker-controlled data is interpreted as code inside that very origin, **XSS** causes malicious code to run with the legitimate page's privileges. Thus the most critical boundary sometimes lies **within a single origin**, right where data enters an HTML or JavaScript parser.

Unsafe example:

```js
const searchTerm = new URLSearchParams(location.search).get("q") ?? "";
document.querySelector("#result").innerHTML = `Results: ${searchTerm}`;
```

If `q` contains executable markup, `innerHTML` turns data into active HTML structure. Input sources can be query strings, URL hashes, `postMessage`, API responses, profile fields, or any externally controlled content. This is **DOM-based XSS** when client-side code performs the unsafe operation; XSS also appears in reflected and stored forms depending on the payload's path.

How to display plain-text strings:

```js
const searchTerm = new URLSearchParams(location.search).get("q") ?? "";
document.querySelector("#result").textContent = `Results: ${searchTerm}`;
```

When a subset of user-entered HTML must be supported, use a maintained and explicitly configured **HTML sanitizer**, rather than writing custom regex filters. Output encoding must be **context-aware**: HTML text, attributes, URLs, JavaScript, and CSS each have different rules. Avoid executable sinks like `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `eval`, `new Function`, and creating handlers from strings unless genuinely necessary.

### 5.1. CSP and Trusted Types Strengthen Defenses

**Content Security Policy (CSP)** lets responses specify which sources and resource types may be loaded or executed. Illustrative example for an HTML page managing its own scripts:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{NONCE_PER_RESPONSE}'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'
```

The nonce must be generated randomly and unpredictably **for every HTML response**, and placed on trusted `<script nonce="...">` tags. Production policies must audit all scripts, connections, styles, and assets used by the application. CSP helps mitigate XSS impact but does not excuse improper input handling; a weak or misconfigured CSP may fail to block malicious code.

**Trusted Types** helps restrict passing arbitrary strings into certain sensitive DOM sinks. On supporting browsers, you can reinforce with:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types appSanitizer
```

The application must then create and use appropriate Trusted Types policies for the relevant sinks. If HTML needs to be rendered, the policy must genuinely **sanitize** the content, not merely change the string's type wrapper. Trusted Types support varies across browsers; safe APIs, context-aware encoding/sanitizing, and testing remain mandatory.

### 5.2. What Privileges Do Third-Party Scripts Have?

```html
<script src="https://cdn.vendor.test/widget.js"></script>
```

This type of script executes in **the embedding page's environment**, typically able to read the DOM and perform actions with the JavaScript privileges of `https://app.example.test`. A cross-origin CDN host does **not** isolate the script. Load scripts only from genuinely trusted sources, minimize dependencies, monitor changes, consider Subresource Integrity (SRI) for suitable static assets, and apply CSP. If low-trust components need isolation, use a cross-origin iframe with a minimal, carefully validated data exchange interface.

## 6. Identity Boundary: Cookies, SameSite, and CSRF

Session cookies are typically sent automatically by the browser when a request matches conditions, regardless of which page originated the script or form generating the request. This is a form of **ambient authority**: the party creating the request is not necessarily authorized to demand the operation. **CSRF** exploits the gap between "the browser can send cookies" and "the user actually intended to perform the action."

Example session cookie on an API host:

```http
Set-Cookie: __Host-session=OPAQUE_VALUE; Secure; HttpOnly; Path=/; SameSite=Lax
```

- `Secure` restricts the cookie to secure connection contexts per browser rules.
- `HttpOnly` prevents JavaScript from accessing the cookie via `document.cookie`; it does **not** stop XSS from calling APIs under the logged-in session.
- `SameSite=Lax` generally reduces sending cookies on cross-site requests that are not safe-method top-level navigations. Cases still exist where cookies are sent on top-level `GET` navigations; `GET` must never perform critical state changes. Specific rules also depend on how the cookie was set and the browser.
- `SameSite=Strict` is more restrictive but can disrupt login or navigation flows from external sites; `SameSite=None` requires `Secure` and may be needed in legitimate cross-site integrations.
- The `__Host-` prefix requires the cookie to have `Secure`, `Path=/`, and **no `Domain`** in supporting browsers, keeping the cookie bound to the exact host. Do not assign `Domain=.example.test` to a cookie bearing this prefix.

Defense pattern for state-changing operations:

1. Design `GET`, `HEAD`, and safe methods not to alter business state.
2. Use a **CSRF token** bound to the user's session or appropriate authentication context; the server must validate the token for protected requests.
3. Check `Origin`/`Referer` headers per policy and intentionally handle missing headers; do not treat them as sole authentication evidence in all contexts.
4. Configure `SameSite`, `Secure`, `HttpOnly`, and narrow cookie scope as an additional protection layer.
5. Re-authenticate and **re-authorize on the server** for each action; do not trust hidden buttons, "internal" paths, or frontend-only checks.

**Watch out for same-site yet cross-origin:** `https://legacy.example.test` and `https://api.example.test` are same-site. If `legacy` has XSS or is compromised, `SameSite` may not block requests from it to the API. Thus threat modeling must account for subdomains managed by other teams, customer-hosted content, and legacy systems.

## 7. Boundaries Between Windows and Iframes

### 7.1. `postMessage` Is a Communication Port, Not a Trust Guarantee

SOP restricts cross-origin DOM reading yet allows documents to exchange messages via `window.postMessage`. The receiver must independently verify the **sender's origin**, **exact window source**, and **data structure** before processing.

Example parent page `https://app.example.test` receiving a result from payment iframe `https://pay.vendor.test`:

```js
const paymentFrame = document.querySelector("#payment-frame");
const paymentOrigin = "https://pay.vendor.test";

window.addEventListener("message", (event) => {
  if (event.origin !== paymentOrigin) return;
  if (event.source !== paymentFrame.contentWindow) return;

  const data = event.data;
  if (!data || typeof data !== "object") return;
  if (data.type !== "payment-status") return;
  if (typeof data.transactionId !== "string") return;

  // Use the message only as a signal to update UI.
  // The server must verify payment status with the provider.
  refreshPaymentStatusFromServer(data.transactionId);
});
```

When sending messages, specify the exact target origin:

```js
paymentFrame.contentWindow.postMessage(
  { type: "initialize-payment", orderId: "order-123" },
  "https://pay.vendor.test"
);
```

Avoid `targetOrigin: "*"` for sensitive data; never accept arbitrary `event.origin` values, never compare origins with ambiguous string checks like `includes("example.test")`, and never treat a client message as proof of completed payment. For opaque origin/sandboxed documents, `event.origin` may be the string `"null"`; do not allow all `"null"` messages because many unrelated sources can carry that value.

### 7.2. Iframe Sandbox Restricts Capabilities of Embedded Content

A cross-origin iframe is already subject to SOP by default, yet it can still run scripts, open interactive flows, or request permissions depending on policy. The `sandbox` attribute adds restrictions, which can then be selectively relaxed as needed:

```html
<iframe
  src="https://widget.vendor.test/preview"
  sandbox="allow-scripts"
  referrerpolicy="no-referrer"
  title="Content preview"
></iframe>
```

Without granting `allow-same-origin`, sandboxed content normally receives an opaque origin, even when the underlying URL has an explicit host. Grant only the `allow-*` tokens genuinely required. In particular, combining `allow-scripts` and `allow-same-origin` on a **same-origin** iframe can defeat isolation, as the content may attempt to remove the sandbox attribute and reload itself. Place lower-trust content on a separate origin and build a strict `postMessage` contract.

The iframe `allow` attribute and **Permissions-Policy** govern capabilities like camera or microphone; this is a **feature** boundary, not an authentication mechanism or substitute for origin isolation.

### 7.3. Clickjacking and UI Boundaries

**Clickjacking** occurs when an attack page embeds or overlays a legitimate UI to trick users into clicking functionality they did not intend to use. The server owning the page must control who has permission to **embed its page**, for example:

```http
Content-Security-Policy: frame-ancestors 'none'
```

Or allowing a known parent page:

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.test
```

`frame-ancestors` controls **who may embed the current page**; `frame-src` controls **where the current page may embed content from**. The two directives serve different purposes. `X-Frame-Options: DENY` or `SAMEORIGIN` can serve as a compatibility layer for applications that do not need embedding; CSP `frame-ancestors` is more flexible for configuring a list of permitted origins.

When opening tabs or windows to untrusted destinations, consider `rel="noopener"` on `target="_blank"` links or equivalent APIs to limit `window.opener` access and reduce **tabnabbing** risk.

## 8. Boundary Between Web Pages and Browser Capabilities

An origin does not gain permission to use the user's camera, microphone, or location by default merely because the user is logged in. Sensitive APIs typically depend on a **secure context (usually HTTPS)**, user consent, and/or policies set by the parent page. These permissions form a protective layer distinct from SOP and server-side session checks.

For example, a response can restrict features on the page and its iframes:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

Some applications require these capabilities for real features; in such cases grant the minimum needed and verify behavior in target browsers. Having been granted camera permission does not entitle the frontend to call arbitrary sensitive endpoints, and vice versa.

### Headers Supporting Different Boundaries

| Mechanism | Primary boundary | Role and limitations |
| --- | --- | --- |
| **CSP `script-src`** | Data and resources → scripts | Reduces unwanted execution sources, assists XSS defense; does not replace safe data handling. |
| **CSP `frame-ancestors`** | External pages → embedded UI | Prevents clickjacking by restricting allowed ancestors. |
| **CORS headers** | Other origins → JS response read access | Does not authenticate callers, does not replace CSRF tokens. |
| **Cookie attributes** | Requests → session identity | Restricts how cookies are sent/read; does not check business permissions itself. |
| **`X-Content-Type-Options: nosniff`** | Downloaded content → browser interpretation | Reduces risk of MIME type misinterpretation for relevant resource types. |
| **`Referrer-Policy`** | Navigation/requests → referrer information | Reduces leaking URLs or traffic sources elsewhere. |
| **`Permissions-Policy`** | Document/iframe → browser APIs | Restricts certain sensitive capabilities. |
| **COOP, COEP, CORP** | Document/resources ↔ cross-origin contexts | Adds isolation and restricts embedding/loading resources; requires integration compatibility checks. |

### What Do COOP, COEP, and CORP Solve?

These advanced mechanisms are used when an application needs stronger cross-origin isolation or relies on APIs requiring **cross-origin isolation**:

- **Cross-Origin-Opener-Policy (COOP)** affects relationships between top-level pages and other windows/tabs across browsing context groups.
- **Cross-Origin-Embedder-Policy (COEP)** requires embedded cross-origin resources to comply with an explicit allowance policy, such as via CORS or CORP under `require-corp` mode.
- **Cross-Origin-Resource-Policy (CORP)** lets a resource declare the embedding/loading scope across modes such as `same-origin`, `same-site`, or `cross-origin` in CORP-checked contexts.

For example, an application requiring enhanced isolation may evaluate:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

These headers can break popups, federated login flows, CDN assets, or existing widgets if the other side lacks support. Deploy only after inventorying integrations and testing thoroughly; they do **not** replace CSP against XSS, CSRF tokens, or API authorization.

## 9. Case Study: Application With an API and Payment Service

Suppose an e-commerce system has these components:

| Component | Origin | Trust level and desired permissions |
| --- | --- | --- |
| Customer frontend | `https://shop.example.test` | Displays data and calls authorized APIs. |
| Backend API | `https://api.example.test` | Checks sessions, authorization, CSRF, and returns data. |
| Admin site | `https://admin.example.test` | Higher privileges; should have separate account protections and origin. |
| Payment iframe | `https://pay.vendor.test` | Exchanges only necessary data via a designed protocol. |
| Product review content | Data stored in API | **Untrusted** merely because it came from JSON returned by the API. |
| External site | `https://evil.test` | Must not read API responses or trigger unintended actions. |

A purchase journey crosses multiple boundaries:

1. The buyer views reviews. The frontend must insert review text into the DOM as **plain text** or sanitized HTML so another user's input does not become a script.
2. The frontend calls a cross-origin API. The API only permits origins that genuinely need to **read responses** via CORS; permission to view orders must be verified by identity and ownership on the server.
3. The buyer clicks place order. The API checks session, CSRF, and prices/inventory on the server; never treat totals sent from the client as business truth.
4. The frontend opens a cross-origin payment iframe. Both sides exchange messages checking `origin`, `source`, and schema. Messages from the iframe act solely as a signal for the frontend to fetch server-verified status.
5. The API and admin site do not allow arbitrary pages to embed sensitive UIs; set appropriate `frame-ancestors`. The admin site needs server-side permission enforcement even if the frontend hides privileged actions.

### One Incident, Multiple Defense Layers

If a legacy subdomain is compromised, it may still be **same-site** with the API. `SameSite=Lax` is not enough to eliminate the risk of unwanted requests. If the main frontend suffers XSS, CSRF tokens may be accessed or used by malicious code running in the valid origin depending on design. Therefore never look for a "single header that solves everything": reduce XSS likelihood, narrow session scope, validate CSRF on relevant flows, enforce strict server authorization, and monitor sensitive events.

## 10. Hands-On Boundary Verification in the Browser

The following tests should be conducted in a local or staging environment you control. You can use `http://localhost:3000` for the frontend and `http://localhost:4000` for the API. These two addresses are **cross-origin because their ports differ**, despite sharing a hostname. This is an experiment about **origin/CORS**, not a demonstration of two different sites.

### Test A — Request Can Be Sent Yet Response Cannot Be Read

1. Have the API on port 4000 return simple JSON **without** `Access-Control-Allow-Origin`.
2. Open the page on port 3000 and run in Console:

   ```js
   fetch("http://localhost:4000/profile")
     .then((r) => r.text())
     .then(console.log)
     .catch(console.error);
   ```

3. Observe Console reporting a CORS error, then open the **Network** tab to check whether the request was sent to the API.
4. Configure the API to return `Access-Control-Allow-Origin: http://localhost:3000` and re-run. If the API allows it, JavaScript can now read the response. Do not change backend authentication or permissions just to test CORS.

**Conclusion to prove:** CORS controls whether JavaScript reads cross-origin responses; an already-sent request is not automatically rolled back when a CORS error occurs. Command-line tools like `curl` can inspect headers but **do not enforce SOP/CORS like a browser**.

### Test B — Cookies and the Same-Site Boundary

1. In a test environment, set a session cookie with `Secure`, `HttpOnly`, `SameSite`, and appropriate host scope.
2. In DevTools → **Application/Storage → Cookies**, inspect the attributes; in Network observe which cookies actually accompany requests.
3. Compare **same-origin**, **cross-origin yet same-site**, and **cross-site** requests; note method, navigation context, `fetch` `credentials`, and browser policies.
4. Verify that a data-modifying endpoint still rejects requests with missing/invalid CSRF tokens or lacking permissions, even when the request carries a session cookie.

**Conclusion to prove:** Cookie scope, credential sending policy, and response read access are three separate decisions. Do not treat cookie behavior in one browser as a guarantee across all browsers.

### Test C — Display Data and XSS

1. Create a `<div id="result"></div>` element and a test value containing HTML characters, such as the string `"<b>hello</b>"`.
2. Assign that value to `textContent` and observe: the string renders as plain text.
3. In the test environment, compare with `innerHTML`: the string may be parsed into HTML tags. Never feed untrusted content into HTML sinks in real applications.
4. Check CSP in **Network → Response Headers** and identify violations, if any, in the Console tab.

**Conclusion to prove:** The difference between **data** and **meaningful code/markup** lies in the consuming API, not which host returned the string.

### Test D — Iframes, `postMessage`, and Clickjacking

1. Embed a cross-origin test page in an iframe and try reading `iframe.contentWindow.document`; observe SOP restrictions.
2. Set up `postMessage` with a specific `targetOrigin` and validate `event.origin`, `event.source`, and `event.data` on the receiving side. Send a malformed schema message to verify it is ignored.
3. On the embedded page's response, enable `Content-Security-Policy: frame-ancestors 'none'`. Reload the parent page and verify the browser refuses embedding.
4. If the application uses `sandbox`, try relaxing individual tokens in a controlled environment and document why each permission is necessary.

**Conclusion to prove:** SOP protects DOM reads, `postMessage` is a conditional communication channel, `sandbox` reduces iframe capabilities, and `frame-ancestors` controls embedding permission from the protected page's side.

## 11. Mechanism Selection Matrix by Boundary

| Scenario to protect | Question to answer | Key measures |
| --- | --- | --- |
| API returning personal data | Which origin may **read** the response? Which user may **view** the record? | CORS allowlist for the browser side; authentication + authorization on the server. |
| Address update or checkout form | Did the request actually originate from a permitted flow? | CSRF token, appropriate Origin/Referer checks, SameSite, server-side permission and state validation. |
| User content displayed in DOM | Can data turn into HTML/script? | `textContent`, context-aware encoding/sanitization, CSP, Trusted Types if supported. |
| Analytics/CDN script integration | With what privileges does externally loaded code execute? | Minimize dependencies, control sources, SRI where appropriate, CSP or iframe isolation. |
| Payment iframe | Who may send messages and is the event trustworthy? | Validate `event.origin`, `source`, schema; verify result on the server. |
| Admin page embedded on unfamiliar site | Who may display the UI in an iframe? | CSP `frame-ancestors`, optionally supplemented with X-Frame-Options. |
| Low-trust widget | Which capabilities does embedded content need? | Separate origin, `sandbox`, Permissions-Policy, minimal message protocol. |
| App requiring cross-origin isolation | Are tab relationships and cross-origin assets permitted? | Evaluate COOP/COEP/CORP after compatibility testing. |

## 12. Misconceptions That Commonly Cause Design Flaws

1. **“Same domain means same origin.”** False when subdomains, schemes, or ports differ.
2. **“If it is same-site, SOP allows reading data.”** False; same-site and same-origin are two different comparisons.
3. **“CORS stops attackers from calling the API.”** False; CORS restricts browser JavaScript from reading responses. The backend must still verify permissions.
4. **“A CORS error means the server did not process the request.”** Not necessarily; check Network and server logs.
5. **“`HttpOnly` cookies make XSS harmless.”** False; malicious scripts can still act within the page's session in other ways.
6. **“Setting `SameSite` on cookies is enough against CSRF.”** Insufficient, especially with same-site flows, complex integrations, and evolving browser behaviors.
7. **“Scripts from a CDN are bounded by the CDN's origin.”** False for regular `<script src>`; the script runs inside the embedding page's origin.
8. **“Checking `data.type` in `postMessage` is enough.”** Insufficient; you must validate sender origin/source and data before acting.
9. **“CSP and sandboxing replace sanitization or authorization checks.”** No; they are supplementary control layers at different boundaries.
10. **“The `/admin` path and a `Path=/admin` cookie create a separate privilege zone.”** No; actual privileges must be enforced by the backend and appropriate isolation architecture.

## 13. Trust Boundary Analysis Workflow When Reviewing an Application

For each new feature, you can use the following practical checklist:

- [ ] List URLs/origins of the frontend, APIs, iframes, CDNs, and pages opened via popups.
- [ ] Point out data controlled by users, partners, or external origins and where it enters the DOM/JavaScript.
- [ ] Separate permissions for **sending requests**, **reading responses**, **executing scripts**, **reading cookies**, and **modifying data**.
- [ ] Identify which `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, and browser policies apply to cookies.
- [ ] For every state-changing API, check authentication, authorization, CSRF, and HTTP methods.
- [ ] Verify CORS against an exact allowlist, credentials, preflight, caching, and disallowed origins.
- [ ] Audit DOM sinks, encoding/sanitization, CSP, and where Trusted Types can be applied.
- [ ] Audit iframe `sandbox`, `frame-ancestors`, `postMessage`, and granted feature permissions.
- [ ] Test both valid and invalid cases in DevTools; capture evidence from Console, Network, response headers, and backend outcomes.

**Summary principle:** Trust boundaries in the browser are not merely "can page A call page B." Every flow must examine **who does what to which asset**, whether that privilege is decided by the browser or the server, and where data crossing a point can turn from **content** into **code or privileged actions**. Understanding these boundaries accurately is the foundation for using SOP, CORS, cookies, CSP, Trusted Types, iframe sandboxing, and security headers deliberately when defending against XSS, CSRF, and clickjacking.
