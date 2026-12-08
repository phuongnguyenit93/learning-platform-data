# Web Platform Security Model

> **Topic:** The big picture of the web platform security model. This lesson falls under **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**: understanding the boundaries between the browser, origin, cookies, and web applications; thereby explaining Same-Origin Policy (SOP), CORS, isolation mechanisms, and coordinated defenses against XSS, CSRF, and clickjacking.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **origin**, **site**, **cookie** scope, and **secure context**; determine whether URLs share the same security boundary.
2. Explain that the browser permits **sending requests**, **embedding resources**, **navigation**, and **reading data** under different rules.
3. Describe the roles of SOP, CORS, preflight, storage, and document isolation; recognize that CORS does not replace authentication and authorization.
4. Analyze why XSS, CSRF, and clickjacking bypass or exploit different boundaries.
5. Select appropriate defenses: escaping, CSP, Trusted Types, CSRF tokens, SameSite, Origin checks, `frame-ancestors`, and security headers.
6. Verify actual behavior using DevTools, distinguishing whether a network request was sent from whether JavaScript is permitted to read the response.

## 1. The Browser Is Where Trust Boundaries Are Enforced

A web page typically receives HTML, CSS, JavaScript, images, and data from multiple servers. The browser must simultaneously support linking, embedding content, and exchanging data between applications, without arbitrarily granting one application permission to read another application's private data.

The **Web platform security model** is the set of rules the browser uses to determine: **which piece of code is running in which context, which resources it may act upon, and under what conditions**. In this model, the server decides user identity, login sessions, business logic, and permissions; the browser enforces constraints on web code and data on the client side.

A helpful perspective:

```mermaid
flowchart TB
    U["User"] --> B["Browser"]
    B --> A["Document + JavaScript<br/>https://app.example.com"]
    B --> P["Document + JavaScript<br/>https://partner.example"]
    A -- "fetch / form / navigation" --> S["API Server"]
    P -- "Network request may be sent" --> S
    A -. "SOP restricts DOM reading / access" .- P
    S -- "AuthN/AuthZ + CORS headers" --> B
```

Two questions must be kept separate:

- **Was the request sent to the server?** Certain cross-origin requests, image embedding, script loading, or form submissions can still happen.
- **Is JavaScript allowed to read the response or manipulate the target document?** SOP and related mechanisms can block read access even after the server has received and processed the request.

Therefore, **not seeing data in JavaScript** does not prove that **the server was unaffected**.

### Components and Responsibilities

| Component | Role in security | Cannot guarantee on its own |
|---|---|---|
| **Document origin** | Identifies the context in which page code runs; basis of SOP | User business permissions |
| **Browser** | Enforces SOP, CORS, CSP, cookie policy, and various isolation mechanisms | Protection against malicious code already running validly within the origin |
| **Server/API** | Authentication, authorization, input validation, session management, returning security headers | Forcing browser clients to comply with CORS |
| **Cookie/login session** | Maintains state and can be automatically sent per cookie rules | Comprehensive CSRF/XSS protection |
| **HTTPS transport** | Protects transport, authenticates server via TLS | Safe handling of HTML/JS content |
| **Third-party code and libraries** | Provides features, widgets, or integrations | Automatic isolation if loaded via `<script src>` into the host page |

**Design principle:** do not collapse "code running in the browser," "code permitted to read data," and "user permitted to perform an action" into a single permission concept.

## 2. Origin, Site, and Cookies: Three Different Scopes

### 2.1. Origin: Scheme + Host + Port

For standard HTTP(S) URLs, the origin is the triple:

**`origin = (scheme, host, port)`**

For example, the origin of `https://shop.example.com:443/account?tab=orders` is `(https, shop.example.com, 443)`. Path, query string, and fragment do not determine the origin; default ports are normalized, so `https://shop.example.com` and `https://shop.example.com:443` have the same origin.

| URL A | URL B | Same origin? | Explanation |
|---|---|---|---|
| `https://app.example.com/a` | `https://app.example.com/b?x=1` | Yes | Differs only in path and query |
| `https://app.example.com` | `https://app.example.com:443` | Yes | Same default HTTPS port |
| `https://app.example.com` | `http://app.example.com` | No | Different scheme |
| `https://app.example.com` | `https://api.example.com` | No | Different host/subdomain |
| `http://localhost:3000` | `http://localhost:4000` | No | Different port |
| `https://app.example.com` | `https://app.example.com:8443` | No | Different port |

Some URLs have an **opaque origin** (an origin not compared as a normal triple), such as `data:` documents and iframes with `sandbox` without `allow-same-origin`. `about:blank` or `blob:` follow specific origin inheritance/association rules depending on the context that created them. With `file:`, behavior can depend on the browser; **do not rely on opening local files directly to draw conclusions about SOP for applications deployed over HTTP(S)**.

Creating clear boundaries with separate origins is foundational for architectures such as `app.example.com` (frontend), `api.example.com` (API), and `admin.example.com` (administration). Yet placing components on different subdomains **is not automatically secure enough**: shared cookies, CORS settings, script inclusion, or application bugs can still bridge those trust zones.

### 2.2. Site: Basis of SameSite and Certain Isolation Mechanisms

In modern cookie contexts, **site** is typically determined under *schemeful site*: the scheme and **registrable domain** (effective registered domain determined via the Public Suffix List), excluding port. For example:

- `https://shop.example.com` and `https://api.example.com`: **cross-origin yet same-site**.
- `https://shop.example.com` and `http://shop.example.com`: **cross-site** under schemeful same-site.
- `https://shop.example.com` and `https://payment.other-example.com`: **cross-site**.

Do not mechanically derive "site" by taking the last two host labels: public suffixes like `co.uk` exist. For `localhost` and IP addresses, site determination has special cases; when designing tests, record the exact URLs and browser behavior used.

**Same-origin** and **same-site** answer different questions. Two subdomains may be same-site for applying `SameSite` yet still blocked by SOP from reading each other's DOM. Therefore **SameSite is not another version of SOP**.

### 2.3. Cookies Have Their Own Scope

Cookies can be governed by `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, lifetime, and browser cookie-blocking/partitioning policies. Cookies are **not separated by port** like origins.

Example response from `https://app.example.com`:

```http
Set-Cookie: session=RANDOM_OPAQUE_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

This is a **host-only cookie** when `Domain` is omitted: the cookie is sent to the exact host that set it, following applicable rules. If `Domain=example.com` is used, the cookie can be sent to multiple eligible subdomains; this scope is broader and increases the impact of a compromised subdomain. `Path` only specifies cookie-sending scope, **not a security isolation boundary equivalent to SOP**.

| Attribute | Primary risk mitigated | Limitation to remember |
|---|---|---|
| `Secure` | Sends cookie only over secure connections per browser rules | Does not stop malicious code running in the origin from sending requests |
| `HttpOnly` | Blocks JavaScript from reading the cookie via `document.cookie` | XSS can still manipulate the page and call APIs using the active session |
| `SameSite=Strict` | Restricts sending cookies in cross-site contexts more tightly | May break login/link flows originating from other sites |
| `SameSite=Lax` | Restricts cookies in many cross-site requests while still supporting certain safe top-level navigations | Does not replace CSRF tokens, especially for same-site attacks |
| `SameSite=None; Secure` | Allows certain cross-site cookie cases if browser policy permits | May be restricted by third-party cookie policies; increases CSRF surface |
| `__Host-` prefix | Requires `Secure`, `Path=/`, and no `Domain` in supporting browsers | Does not replace authorization or XSS prevention |

Depending on browser version and privacy policies, the browser may also **block or partition third-party cookies and storage**. Do not assume third-party cookies always work across all browsers.

## 3. Same-Origin Policy: Limiting Read Access and Manipulation

**SOP** is the principle enforced by the browser to prevent code from origin A from arbitrarily accessing sensitive data of origin B. SOP applies across many APIs with specific exceptions and rules; it is not a "switch that blocks every cross-origin request."

For example, page `https://evil.example` attempts:

```js
const frame = document.querySelector('iframe');
console.log(frame.contentWindow.document.body.innerText);
```

If the iframe loads `https://bank.example`, the DOM access above is typically blocked because the origins differ. However, certain limited operations on `Window` are still permitted; in particular, windows can communicate via `postMessage` when handled according to proper rules.

### 3.1. Distinguishing Browser Actions

| Action | Typical cross-origin behavior | Conditions and notes |
|---|---|---|
| Navigation via links | Usually allowed | Subject to navigation restrictions, sandboxing, browser policies |
| Embedding images via `<img>` | Usually loads | Cannot by default read pixels via canvas; canvas can become *tainted* |
| Loading scripts via `<script src>` | Can load and execute if allowed | **Script runs with the privileges of the embedding document**, not sandboxed by the script source host |
| Embedding iframes | Possible, if target page permits | DOM between the two origins is restricted; `frame-ancestors` can forbid embedding |
| Submitting a form to another origin | Possible | Can cause state changes on the server; requires CSRF defense |
| `fetch()` to another origin's API | Can issue request per Fetch/CORS rules | JavaScript reads the response only when allowed; some requests require preflight |
| Reading another origin's `localStorage` / `IndexedDB` | No direct access | Storage partitioning mechanisms may apply additionally |
| `postMessage` | Allowed to send messages across windows | Receiver must validate `origin`, sender source, and data structure |

**A very common point of confusion:** loading an external library via `<script src="https://cdn.example/...">` does not create an isolated origin for that library. When running inside `https://app.example.com`, the script can manipulate that page's DOM and data. If low-trust content needs isolation, consider an iframe on a separate origin with `sandbox` and minimal message passing.

### 3.2. Intentional Exchange With `postMessage`

```js
const frame = document.querySelector('#partner-frame');
const PARTNER_ORIGIN = 'https://partner.example';

frame.contentWindow.postMessage({ type: 'PING' }, PARTNER_ORIGIN);

window.addEventListener('message', (event) => {
  if (event.origin !== PARTNER_ORIGIN) return;
  if (event.source !== frame.contentWindow) return;

  const data = event.data;
  if (!data || data.type !== 'RESULT' || typeof data.ok !== 'boolean') {
    return;
  }

  // Process only fields whose types and meanings have been validated.
  console.log('Partner result:', data.ok);
});
```

`event.origin` indicates the sender's origin **at the time of sending**; `event.source` helps verify the exact expected window. Specify an explicit `targetOrigin` when sending, and do not treat all data from message events as trusted commands. **Never use `'*'` as `targetOrigin` when sending sensitive data.**

## 4. CORS: Controlled Cross-Origin Resource Read Access

**Cross-Origin Resource Sharing (CORS)** is the mechanism by which a server declares which origins are permitted to read responses through CORS-compliant web APIs. The browser is the party enforcing that check.

Suppose the frontend runs at `https://app.example.com`:

```js
const response = await fetch('https://api.example.com/profile');
const profile = await response.json();
```

This is **cross-origin** because the hosts differ. If the API does not return appropriate CORS headers, JavaScript cannot read the response this way. That **does not mean the GET request was definitely not sent to the API**.

### 4.1. CORS Responses

For an allowed frontend, the API may return:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Content-Type: application/json

{"displayName":"Lan"}
```

`Access-Control-Allow-Origin` only declares **read permission via CORS**. `Vary: Origin` is needed when responses vary by `Origin` and are cached by intermediaries, to avoid serving the wrong header variant to another origin.

If the API uses cookies or HTTP authentication cross-origin, JavaScript needs to request the appropriate credentials mode (such as `credentials: 'include'`), the server must return `Access-Control-Allow-Credentials: true`, and `Access-Control-Allow-Origin` must be the specific allowed origin. Combining `Access-Control-Allow-Origin: *` with a credentialed response **is not accepted by browsers**; cookies must still satisfy `SameSite` rules and privacy policies.

### 4.2. What Is a Preflight?

For requests outside the CORS-safelisted group, the browser typically sends an `OPTIONS` preflight first to ask the server about permitted methods and headers. For example:

```js
await fetch('https://api.example.com/orders', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ itemId: 42 })
});
```

Because `Content-Type: application/json` is not in the safelisted content types, a preflight typically occurs:

```http
OPTIONS /orders HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
```

An allowing server can respond with:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type
Vary: Origin
```

If the preflight fails, the browser does not send **the actual request intended after the preflight**. However, **not every cross-origin request has a preflight**. Forms, simple requests, or embedding certain resource types can still reach the server without this step.

### 4.3. Limitations of CORS

- **CORS is not authentication and authorization.** The API must verify sessions/tokens and permissions on every operation, even when requests come from an "allowed" origin.
- **CORS does not stop non-browser programs from calling the API.** An HTTP client can forge `Origin` or omit `Origin`; servers must never treat this header as proof of user identity.
- `mode: 'no-cors'` is not a shortcut to read blocked data: JavaScript normally receives an **opaque response** whose body cannot be read.
- Do not arbitrarily reflect any received `Origin` into `Access-Control-Allow-Origin`, especially alongside `Access-Control-Allow-Credentials: true`; verify against an exact allowlist.
- If the server makes state changes simply because cookies were automatically sent, **CORS cannot stop CSRF**.
- A "CORS error" message in the Console is a symptom of read-access control; check the **Network tab** and server logs to see which preflight/requests were actually sent.

## 5. Secure Contexts, HTTPS, and Isolation

### 5.1. HTTPS Protects Transport, Not Application Logic

HTTPS uses TLS to prevent eavesdropping and tampering in transit, while authenticating the server via certificates. Many sensitive web features require a **secure context**. Nevertheless, an HTTPS origin can still suffer from XSS, CSRF, or broken authorization.

Certain local development origins such as `http://localhost` are treated by browsers as **potentially trustworthy** for many secure-context features. This does not turn HTTP over public networks into a secure connection.

**Mixed content** occurs when an HTTPS page tries to load insecure HTTP resources; browsers may upgrade or block them depending on resource type and policy. The goal is to prevent insecure content from weakening an HTTPS page. Check subresource URLs, WebSockets, and API calls when deploying.

**HTTP Strict Transport Security (HSTS)** via `Strict-Transport-Security` instructs browsers to prefer HTTPS for the host for the configured duration (after receiving a valid header over HTTPS, or via preloading). Do not enable `includeSubDomains` or register for preload if related subdomains are not yet ready for HTTPS.

### 5.2. Isolation Between Documents and Processes

- **Iframe sandbox** reduces privileges of embedded documents, e.g., restricting scripts, forms, popups, or same-origin treatment unless granted. Grant only the `allow-...` tokens truly needed. Combining `allow-scripts` and `allow-same-origin` for a document sharing the embedding page's origin can undermine the purpose of the sandbox.
- **Site Isolation** and browser-implemented process separation mechanisms help limit the impact of certain vulnerabilities, especially side-channel scenarios. Details vary across browsers; **do not treat a process ID as a specified application boundary replacing SOP**.
- **Storage partitioning** and third-party storage policies may key storage by top-level site to limit cross-site tracking/intrusion. Specific behavior should be tested on supported browsers.
- **COOP** (`Cross-Origin-Opener-Policy`), **COEP** (`Cross-Origin-Embedder-Policy`), and **CORP** (`Cross-Origin-Resource-Policy`) govern window relationships, resource embedding, and isolation capabilities. Some applications need COOP/COEP configured to achieve *cross-origin isolated* state for specialized APIs. They can break popups, federated logins, images, or third-party SDKs if enabled without evaluation.

Isolation mechanisms support defense in depth; they do not fix trusting untrusted input or skipping server-side authorization checks.

## 6. Three Classic Attacks Exploiting Three Different Weaknesses

### 6.1. XSS: Malicious Code Runs **Inside a Trusted Origin**

Suppose an application renders comments by assigning user input directly into HTML:

```js
// Unsafe if comment is unsanitized data:
document.querySelector('#comment').innerHTML = comment;
```

An attacker can cause the browser to interpret the content as dangerous markup/script within the application's origin. **SOP cannot save a page once malicious code is running with the privileges of that origin itself.**

For content that only needs to be shown as plain text:

```js
document.querySelector('#comment').textContent = comment;
```

When user-submitted HTML must be supported, use a **context-appropriate, actively maintained sanitizer** and avoid *dangerous sinks*. For server-generated HTML, use **context-aware output encoding** (HTML text, attributes, URLs, JavaScript, and CSS each have distinct rules) and auto-escaping template frameworks; do not build filters out of simple regexes.

**CSP (Content Security Policy)** reduces the likelihood of executing scripts outside policy, loading dangerous resources, or unauthorized page embedding. A starting example to tune to reality:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-RANDOM_EACH_RESPONSE'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'
```

Nonces must be sufficiently random, **fresh for every HTTP response**, and placed on legitimate `<script nonce="...">` tags. Do not put a static nonce in source code and expect CSP to protect you. You can deploy `Content-Security-Policy-Report-Only` to log violations before enforcement, though Report-Only policies **do not block**.

**Trusted Types** can require sensitive HTML/script-creation APIs to accept objects created by an approved policy, helping control data flows into DOM XSS sinks. Example policy:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

Enforcement and support for Trusted Types vary across browsers; applications must still apply safe escaping/sanitizing where needed. **CSP and Trusted Types are supporting layers, not replacements for safe data handling.**

### 6.2. CSRF: The Browser Automatically Carries Session Credentials

Suppose a user is logged into `https://bank.example`. A malicious page on another site can try to trigger a state-changing request to the bank. If the browser automatically attaches the session cookie and the server checks only the cookie, the action risks executing with the user's privileges.

To defend state-changing operations:

1. Use a **CSRF token** bound to a valid session/context, unpredictable, and checked on the server; if using double-submit cookie, ensure proper token binding/verification.
2. Verify the request's `Origin` (or `Referer` under a designed and tested fallback policy) against trusted sources; explicitly handle missing-header cases.
3. Configure cookies with `SameSite=Lax`/`Strict` per business flows; `Secure` and `HttpOnly` where appropriate.
4. Optionally use **Fetch Metadata** (`Sec-Fetch-Site`, `Sec-Fetch-Mode`, `Sec-Fetch-Dest`) to add policies rejecting unwanted cross-site requests.
5. Never use `GET` to perform state-changing operations, and always authenticate/authorize on the server.

**Same-site is not necessarily safe:** a weak subdomain can send requests classified as same-site to a critical subdomain. Therefore, SameSite alone does not replace CSRF checks and trust boundaries between subdomains.

### 6.3. Clickjacking: Tricking Users Into Acting on the Real Page

A malicious site can try placing a real admin or checkout page inside an iframe and overlaying UI elements so users accidentally click actions they cannot clearly see.

Prioritize anti-embedding policy in the **HTTP response of the protected page itself**:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

`frame-ancestors 'none'` forbids all ancestors from embedding the page; if legitimate embedding is required, configure an explicit list of permitted origins. `X-Frame-Options` supports older browsers, though it is less expressive than CSP. `frame-ancestors` must be delivered via an HTTP header to take effect; do not expect it to work from `<meta http-equiv>`.

Protecting critical actions with server-side confirmation/validation remains necessary; do not rely solely on iframe blocking.

### Matrix of Weaknesses and Defenses

| Attack | What the attacker exploits | Primary defenses | Common misconception |
|---|---|---|---|
| **XSS** | Untrusted data enters HTML/JS context; code runs in a valid origin | Context-aware encoding, safe DOM APIs, sanitizer, CSP, Trusted Types | “SOP will block malicious scripts on my own page” |
| **CSRF** | Browser automatically sends cookies/credentials on some requests | CSRF tokens, Origin checks, SameSite, Fetch Metadata, server authorization | “We have CORS so CSRF is impossible” |
| **Clickjacking** | Embedding the real page to deceive user actions | CSP `frame-ancestors`, `X-Frame-Options`, appropriate confirmations | “SOP blocks iframes, so anti-embedding isn't needed” |
| **Data theft via integrations** | Overly broad CORS, unvalidated postMessage, external scripts running in the same origin | Origin allowlist, message validation, script restrictions, iframe sandbox | “Scripts loaded from a CDN only have privileges on the CDN” |

## 7. Security Headers: Assigning the Right Role to Each Mechanism

| Header | Purpose | Conditional example |
|---|---|---|
| `Content-Security-Policy` | Restricts resource/script sources, embedding boundaries, and related features | `script-src 'self'; object-src 'none'; base-uri 'none'` |
| `Strict-Transport-Security` | Remembers requirement for HTTPS on eligible hosts | `max-age=31536000` |
| `X-Content-Type-Options` | Reduces MIME sniffing in protected contexts | `nosniff` |
| `Referrer-Policy` | Controls how much URL information is sent in `Referer` | `strict-origin-when-cross-origin` |
| `Permissions-Policy` | Controls permission to use certain browser features | `camera=(), microphone=()` |
| `Cross-Origin-Opener-Policy` | Regulates browsing context group relationships with openers | `same-origin` if popup flows allow |
| `Cross-Origin-Embedder-Policy` | Requires embedded resources to satisfy CORS/CORP per policy | `require-corp` when cross-origin isolation is needed |
| `Cross-Origin-Resource-Policy` | Specifies which origins/sites may embed a resource under no-CORS modes | `same-origin` for internal-only resources |
| `Cache-Control` | Limits unintended caching of sensitive data | `no-store` for responses genuinely containing secrets |
| `X-Frame-Options` | Anti-framing on legacy browsers | `DENY` when the page must not be embedded |

There is no single header bundle turned on everywhere that fits every system. For example, `COEP: require-corp` can block partner assets lacking CORS/CORP; `frame-ancestors 'none'` will break legitimate product iframes; overly loose CSP fails to protect, while overly strict CSP breaks active flows. Design based on **assets, integration points, and real threats**, then test.

## 8. Architecture Example: An E-Commerce Application

Suppose there are four zones:

- `https://www.shop.example`: public marketing site.
- `https://app.shop.example`: customer application.
- `https://api.shop.example`: orders and accounts API.
- `https://pay.partner.example`: payment partner.

Boundaries to define:

1. **Frontend ↔ API** is cross-origin yet can be same-site. The API allows the exact application origin via CORS, handles credentials intentionally, and still authenticates and authorizes every endpoint. If using session cookies, decide `Domain` scope and CSRF protection separately.
2. **Frontend ↔ payment partner** is cross-site. If embedded via iframe, restrict privileges with an appropriate sandbox and use `postMessage` checking `origin`, `source`, and data schema. Never trust arbitrary messages from an iframe.
3. **Admin and account pages** require XSS defenses at every display point, including product names, reviews, usernames, and messages from partners.
4. **Checkout pages and sensitive actions** require CSRF tokens, request validation, business verification, and clear framing policies.
5. **Third-party scripts** (analytics, chat widgets, tag managers) loaded directly can run inside the application's origin. Evaluate source, permissions, mutability, and constraints; when appropriate, isolate via an iframe and a message protocol.

Asking "is CORS configured?" only checks one dimension. A complete design review must also ask: **who authenticates the user, who grants permissions, what data crosses origins, which cookies are sent automatically, and which JavaScript is trusted to execute?**

## 9. Hands-On Behavior Observation With DevTools

This section describes tests on a **sample application you control**, such as a frontend at `http://localhost:3000` and an API at `http://localhost:4000`. These two URLs are cross-origin due to port; localhost is suitable for observing communication, though it does not replace testing HTTPS and cookies on real deployment domains.

### Experiment A — Request Reaches Server Yet JavaScript Cannot Read It

1. Have the API return JSON at `http://localhost:4000/data` **without** `Access-Control-Allow-Origin`.
2. Open the frontend at `http://localhost:3000`, enable DevTools → **Network** and **Console**.
3. In the frontend's Console, run:

```js
fetch('http://localhost:4000/data')
  .then((res) => res.json())
  .then(console.log)
  .catch(console.error);
```

4. Observe the CORS message in Console; simultaneously check the Network tab and API logs. For a simple GET request, the server may have **already received the request** even though JavaScript cannot read the result.
5. Have the API return `Access-Control-Allow-Origin: http://localhost:3000` and retry. Now code reads the JSON if related conditions are met.

**Observation conclusion:** CORS is a browser response-read-access control mechanism, not a firewall guaranteeing requests never leave.

### Experiment B — Identifying Preflight

1. From the same frontend, send a `POST` with `Content-Type: application/json` to an endpoint you control.
2. In Network, locate the `OPTIONS` request and inspect `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`.
3. When the server has not yet granted access, record the result. Then supply CORS headers for `OPTIONS` and the main response, and retry.
4. Compare with a simple GET. Note that preflights can be cached, so subsequent requests do not necessarily produce a new `OPTIONS` entry on every run.

**Observation conclusion:** preflight only appears under specific conditions; not seeing `OPTIONS` does not mean SOP/CORS is turned off.

### Experiment C — Defending Against XSS and Framing

- Create a display area receiving `<img src=x onerror=alert(1)>` in a safe demo environment. Compare rendering via `innerHTML` and `textContent`; observe the effect of escaping and CSP. Do not use this payload against systems you do not own.
- Try embedding a demo page in an iframe; observe the difference when the response includes `Content-Security-Policy: frame-ancestors 'none'`. Use Network → **Headers** to confirm the header is on the **embedded page's response**, not the parent page.

### Result Recording Table

| Scenario | Request reaches server? | JavaScript reads content? | What to verify |
|---|---|---|---|
| Cross-origin GET, API grants no CORS | May reach | Not via normal Fetch/CORS | Network + server log |
| Cross-origin GET, proper CORS | May reach | Yes, if other conditions pass | `Origin` and ACAO |
| JSON POST rejected at preflight | `OPTIONS` may arrive; main POST blocked | No | Preflight response |
| Cross-origin iframe embedded | Loads when policy permits | Cannot arbitrarily read DOM | Console/SOP |
| Page rejects framing | Browser may load/check response | Not rendered inside iframe | `frame-ancestors`/XFO |

When reporting, save **source/destination URLs, scheme, host, port, method, request headers, response headers, status code, and observed outcome**. Never draw conclusions from a single Console line without checking the actual request.

## 10. Reasoning Workflow When Encountering a Browser Security Issue

When facing a page that "cannot call the API," "had a script injected," "isn't sending cookies," or "won't show an iframe," check in order:

1. **Identify context:** under which origin is the document/script running? What is the target origin and site? Are iframes, sandboxes, openers, or extensions involved?
2. **Identify operation:** navigation, resource load, sending a request, reading a body, DOM access, storage access, or page embedding?
3. **Identify credentials:** which host/domain/path does the cookie belong to; what are `SameSite`, `Secure`, `HttpOnly`, and third-party policies? Does `fetch` send credentials?
4. **Check browser policies:** do SOP, CORS/preflight, CSP, `frame-ancestors`, mixed content, COOP/COEP/CORP, or sandbox apply?
5. **Check server responsibilities:** are authentication, authorization, CSRF tokens, Origin/Fetch Metadata checks, validation, and output handling correct?
6. **Cross-check with evidence:** DevTools Network, Console, response headers, and server logs. Distinguish **blocked sending**, **blocked reading**, and **server business rejection**.

### Self-Check Questions

**1.** `https://app.example.com` and `https://api.example.com` are same-site yet cross-origin. Does the API need CORS for the frontend to read a normal `fetch()`?  
**Answer:** Yes. CORS evaluates cross-origin access permissions, not solely whether sites are same-site.

**2.** An API does not allow CORS. Is a cross-site form sending a POST to change an email still at risk of CSRF?  
**Answer:** Yes, if the request reaches the server with valid credentials and the server lacks CSRF protection. CORS does not guarantee blocking form submissions.

**3.** Is setting `HttpOnly` on cookies enough to stop XSS?  
**Answer:** No. `HttpOnly` restricts reading cookies via JavaScript, but XSS can manipulate the DOM, read page data, and call APIs using the existing session.

**4.** Is simply adding `Access-Control-Allow-Origin: *` appropriate for every API?  
**Answer:** No. You must determine whether data is public or sensitive, credential policies, and the allowed origins list; every endpoint must still enforce business authentication/authorization.

**5.** Why can a script loaded from a CDN be more dangerous than an iframe on a separate origin?  
**Answer:** A directly loaded script executes with the privileges of the embedding page; a cross-origin iframe is governed by SOP and can be restricted further with `sandbox`.

## Key Takeaways

**Browser security is a system of cooperating boundaries.** Origin limits read/manipulation rights; site participates in cookie policies; CORS grants cross-origin response read access; cookies and sessions govern credential delivery; CSP and Trusted Types reduce script injection risks; server-side tokens and checks defend against CSRF; `frame-ancestors` prevents clickjacking; HTTPS and additional headers protect transport and isolation.

When designing web applications, always ask three separate questions: **can the request be sent, what can JavaScript read, and does the server permit the user's action?** These three answers form a reliable analytical framework for deeper lessons on SOP, CORS, XSS, CSRF, and browser isolation.
