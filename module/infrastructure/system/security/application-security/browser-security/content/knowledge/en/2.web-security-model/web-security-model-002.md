# Web Origin: Identity and Access Boundaries in the Browser

## 1. Why Understand Web Origin?

Suppose you are logged into a banking application at `https://bank.example`, and then you open another page controlled by an attacker. Both pages run in the browser, but the attacker's page must not freely read your balance, session identifier, or the banking application's DOM contents. The browser needs a way to determine **which pages belong to the same trust boundary** in order to enforce this restriction.

A **web origin** is the fundamental security identity that the browser attaches to documents and many web resources. For standard HTTP(S) URLs, an origin is the tuple of **scheme + host + port**. Origins help the browser decide when scripts are allowed to read the DOM, read network responses, and access stored data.

In the web application security module, web origin is the link connecting core topics: **Same-Origin Policy (SOP)**, **CORS**, browser isolation mechanisms, cookies/CSRF, iframe and window communication, as well as XSS and clickjacking defenses using CSP, Trusted Types, and security headers.

After this lesson, you can:

1. Accurately determine when two URLs share the same origin, including default ports.
2. Distinguish **origin**, **site**, and **cookie scope**.
3. Predict access permissions across documents, iframes, storage, and APIs.
4. Identify special origins such as `data:`, `about:blank`, and sandboxed contexts.
5. Inspect real SOP/CORS behavior using Developer Tools and design safe origin checks.

## 2. Exact Definition: Scheme, Host, Port

For URLs using HTTP or HTTPS:

```text
https://app.example.com:8443/account?tab=info#profile
└https┘ └app.example.com┘ └8443┘
 scheme          host          port

origin = (https, app.example.com, 8443)
```

**Path, query string, and fragment do not participate in determining the origin.** Origin also does not depend on HTML content, user accounts, or sharing an IP address. Two domain names can point to the same server and still be different origins.

An origin is typically represented as a string like `https://app.example.com:8443`. For default ports, the representation usually omits the port:

- `http://example.com:80` is equivalent to `http://example.com`.
- `https://example.com:443` is equivalent to `https://example.com`.
- `https://example.com:8443` differs from `https://example.com`.

Consider a document currently open at `https://app.example.com/dashboard`:

| URL compared | Same origin? | Explanation |
| --- | --- | --- |
| `https://app.example.com/settings` | Yes | Only path differs. |
| `https://app.example.com:443/api` | Yes | `443` is the default port for HTTPS. |
| `https://app.example.com/?q=1#top` | Yes | Query and fragment do not change the origin. |
| `http://app.example.com/` | No | Different scheme. |
| `https://api.example.com/` | No | Different host. |
| `https://app.example.com:9443/` | No | Different port. |
| `https://example.com/` | No | Subdomain and apex domain are two different hosts. |
| `https://app.example.net/` | No | Different host. |

Origin parsing should use the platform's URL parser instead of manual string splitting:

```javascript
const current = new URL("https://app.example.com/dashboard");
const api = new URL("https://api.example.com/v1/me");
const settings = new URL("/settings", current);

console.log(current.origin);  // "https://app.example.com"
console.log(api.origin);      // "https://api.example.com"
console.log(settings.origin); // "https://app.example.com"
console.log(current.origin === api.origin);      // false
console.log(current.origin === settings.origin); // true
```

On an actual webpage, `window.location.origin` gives the origin of the current URL. However, for special origins (opaque origins), the result can be the string `"null"`: this string **does not represent a trusted domain**.

## 3. Origin, Site, and Cookies: Three Distinct Boundaries

Two concepts easily conflated:

- **Same-origin**: same scheme, host, and port. This is the basis of SOP and many storage APIs.
- **Same-site**: under the *schemeful same-site* model, same scheme and same *registrable domain* (determined using the Public Suffix List). Multiple subdomains can belong to the same site.

Example with `https://shop.example.com`:

| Other URL | Same-origin | Same-site | Reason |
| --- | --- | --- | --- |
| `https://shop.example.com/cart` | Yes | Yes | Same origin. |
| `https://api.example.com/orders` | No | Yes | Different host, same scheme and registrable domain `example.com`. |
| `http://shop.example.com/` | No | No | HTTP scheme differs from HTTPS. |
| `https://shop.example.com:8080/` | No | Yes | Different port; site generally ignores port. |
| `https://seller.example.net/` | No | No | Different registrable domain. |

**Cookies are not partitioned by port like origins.** Cookie scope depends primarily on domain/host, path, scheme for `Secure`, `SameSite`, and browser policies:

```http
Set-Cookie: session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

A cookie without a `Domain` attribute in this example is **host-only**: it is sent to the host that set it according to cookie rules. If the server configures `Domain=example.com`, the cookie may be sent to matching subdomains, creating a broader scope. `HttpOnly` prevents JavaScript from reading the cookie via `document.cookie`, but does not prevent the browser from automatically attaching the cookie to matching requests.

Therefore:

- `https://app.example.com` and `https://api.example.com` are **same-site but cross-origin**. One must not infer from `SameSite` that they have permission to read each other's DOM.
- Two applications on the same host at different ports can be **cross-origin** while still both receiving certain cookies because cookies are not separated by port.
- `SameSite=Lax` or `Strict` are mitigations to reduce CSRF risk in appropriate situations; they do not replace authentication, authorization, or CSRF tokens when an application needs them.

## 4. What Does Origin Determine in the Browser?

The following diagram summarizes the permission regions:

```text
┌──────────────────────────────────┐    ┌──────────────────────────────────┐
│ https://app.example.com          │    │ https://api.example.com          │
│ Document A + Window + DOM        │    │ Document B / API                 │
│ localStorage / IndexedDB for A   │    │ data and policies of origin B    │
└───────────────┬──────────────────┘    └──────────────────────────────────┘
                │                                  ▲
                ├── Read DOM B ─────── SOP blocks ─┤
                ├── fetch API B ────── CORS decides response read access
                ├── postMessage ─────> data exchange with origin checks
                └── cookie ──────────> separate domain/site/credentials rules
```

| Capability | How origin relates | Notable conditions/exceptions |
| --- | --- | --- |
| Read or modify DOM of another window/iframe | SOP generally permits full access only between same-origin documents. | Cross-origin windows still expose a limited set of APIs, such as `postMessage`. |
| `fetch` or XHR to an API | Browser checks CORS before allowing JavaScript to read cross-origin responses. | The request may have already been sent even if the script cannot read the response. |
| `localStorage` and IndexedDB | Fundamentally partitioned by origin. | Browsers may apply additional restrictions or partitioning in third-party contexts. |
| Cookies | Based on domain/host, path, `Secure`, `SameSite`, and cookie policies. | Do not assume cookies are partitioned identically to DOM or `localStorage`. |
| Loading images, CSS, scripts, embedding iframes | Many forms of cross-origin embedding are allowed conditionally. | CSP, CORS, CORP, COEP, and per-resource restrictions can alter behavior. |
| Scripts embedded via `<script src>` | The script executes in the security context of the **embedding** document. | Third-party CDNs do not automatically sandbox scripts. |

**Important example:** the page `https://app.example.com` loads a library from `https://cdn.example.net/lib.js` via a `script` tag. When the library runs, it can manipulate the DOM and allowed APIs of `app.example.com`. Where the JavaScript file is hosted does not make the code inherit the CDN origin's privileges. Thus, a compromised script file or an XSS vulnerability can execute actions with the application's privileges.

The Same-Origin Policy is a **browser-side** restriction, not a server authorization mechanism. A non-browser client can still send HTTP requests; the backend must independently verify session, roles, and permissions for every resource.

## 5. Special Document Origins and Lifecycle Changes

Not every document carries an origin simply inferred directly from a visible URL:

| Case | Typical origin behavior | Security implication |
| --- | --- | --- |
| Standard HTTP(S) document | Tuple of scheme, host, port of the URL after navigation. | Same host with HTTP vs HTTPS has different origins. |
| `about:blank` created by another document | Typically inherits the origin of the document that created it. | Must not treat `about:blank` as automatically isolated. |
| `iframe srcdoc` | Typically inherits the embedding document's origin when no isolating sandbox is present. | Untrusted HTML in `srcdoc` requires appropriate sandboxing. |
| `data:text/html,...` | Typically receives its own **opaque origin**. | Cannot be assumed same-origin with the page containing the URL. |
| `blob:` | Typically carries the origin tied to the environment that created the blob URL. | Do not treat every `blob:` as an independent, safe origin. |
| `iframe sandbox` without `allow-same-origin` | Document is assigned an opaque origin. | Reduces access to same-origin data; certain APIs are restricted. |
| `file:` | Origin handling can vary by browser. | Use a local HTTP server for consistent testing. |

An **opaque origin** is an origin that does not match a standard origin tuple. Its serialized value is typically `"null"`; **two different opaque origins can both serialize to `"null"` without thereby becoming same-origin**. This is also why `Origin: null` should not be accepted in a CORS policy simply because it looks like a fixed value.

An `iframe` can navigate from a trusted URL to another URL after loading. Any code using a `contentWindow` reference must assume the document inside may have changed; it must verify the origin of every message and not rely on the iframe's initial state.

The `document.domain` API was previously used to relax some restrictions between subdomains, but it is now deprecated and does not address modern security boundaries. New designs should use explicit communication APIs such as `postMessage` or backend APIs with proper CORS.

## 6. CORS: How APIs Allow Reading Data from Another Origin

Suppose the frontend at `https://app.example.com` needs to call an API at `https://api.example.com`. These two URLs are **cross-origin**. In the browser:

```javascript
const response = await fetch("https://api.example.com/account", {
  credentials: "include"
});
if (!response.ok) throw new Error("API request failed");
const account = await response.json();
```

For JavaScript at `app.example.com` to read the response of a credentialed request, the API can return:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

The server must determine allowed origins from an **exact allowlist**; never blindly reflect every `Origin` received. `Vary: Origin` is needed when the server returns `Access-Control-Allow-Origin` dynamically per request, so caches distinguish responses by origin.

### Preflight Is Not a Firewall

For certain requests, such as those using the `PUT` method or a `Content-Type: application/json` header, the browser may send a **CORS preflight** (OPTIONS) first:

```http
OPTIONS /account HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type
```

The API can respond with:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Content-Type
Access-Control-Allow-Credentials: true
Vary: Origin
```

However, many ordinary requests **do not require a preflight**. The browser may have already sent the request and the server may have processed its side effects even if the script is blocked from reading the response due to CORS. CORS is not a CSRF defense mechanism.

### Common CORS Misconfigurations

1. **Overly permissive allowance:** setting `Access-Control-Allow-Origin: *` for an API containing non-public data. Wildcards cannot be used when the browser reads responses in credentialed mode, yet even public APIs must consider the scope of returned data.
2. **Unconditional Origin reflection:** echoing back whatever `Origin` the client sends along with `Access-Control-Allow-Credentials: true`, defeating the intended access restriction.
3. **Flawed substring/suffix domain checks:** `origin.includes("example.com")` can accept `https://example.com.attacker.test`.
4. **Confusing CORS with authentication:** a server returning proper CORS headers does not mean the request is authorized.
5. **Allowing `Origin: null` unchecked:** distinct opaque origins can share the `"null"` serialization.

For sensitive endpoints, authenticate and authorize each request independently of CORS; if cookies are used, also check `SameSite` and appropriate CSRF protection methods.

## 7. Communicating Between Cross-Origin Documents with postMessage

Two cross-origin windows can hold references to each other when permitted, yet cannot arbitrarily read each other's DOM. `window.postMessage` provides a data exchange channel. The channel's security depends on **both sender and receiver**.

Suppose `https://app.example.com` embeds a login iframe at `https://login.example.net`:

**Parent document**:

```javascript
const iframe = document.querySelector("#login-frame");
const loginOrigin = "https://login.example.net";

iframe.addEventListener("load", () => {
  iframe.contentWindow.postMessage(
    { type: "REQUEST_STATUS", requestId: "status-1" },
    loginOrigin // specific targetOrigin, do not use "*" for sensitive data
  );
});

window.addEventListener("message", (event) => {
  if (event.origin !== loginOrigin) return;
  if (event.source !== iframe.contentWindow) return;
  if (event.data?.type !== "LOGIN_STATUS") return;
  if (event.data.requestId !== "status-1") return;
  if (typeof event.data.loggedIn !== "boolean") return;

  console.log("Verified status:", event.data.loggedIn);
});
```

**Document inside iframe**:

```javascript
window.addEventListener("message", (event) => {
  if (event.origin !== "https://app.example.com") return;
  if (event.source !== window.parent) return;
  if (event.data?.type !== "REQUEST_STATUS") return;
  if (typeof event.data.requestId !== "string") return;

  event.source.postMessage(
    {
      type: "LOGIN_STATUS",
      requestId: event.data.requestId,
      loggedIn: true // Illustrative data only; real status needs an authenticated source
    },
    event.origin
  );
});
```

In production, status values must be derived from an authenticated session/data source. `postMessage` only transports messages; **it does not authenticate users itself**. The receiver validates the exact `event.origin`, `event.source`, message type, and data types. Never pass `event.data` directly into `innerHTML`. When protection against stale messages or session confusion is needed, consider a correlation ID/nonce bound to the current request.

## 8. Attack Scenarios Tied to Origin

### 8.1 XSS: Executing Code with the Privileges of a Legitimate Origin

If an application inserts strings from a URL into the DOM using `innerHTML`, untrusted data can become executable markup. When XSS occurs, the attacker's code runs in the application's origin, able to read the DOM, call permitted APIs, and manipulate data the victim is authorized to access.

```javascript
const displayName = new URLSearchParams(location.search).get("name") ?? "";

// Unsafe if displayName is user-controlled:
// document.querySelector("#hello").innerHTML = displayName;

// Safer when only displaying text:
document.querySelector("#hello").textContent = displayName;
```

In addition to context-appropriate data handling, **Content Security Policy (CSP)** can be applied to restrict allowed scripts, and **Trusted Types** to govern dynamic HTML/script DOM injection points in supported browsers. These mechanisms help reduce XSS impact, not replace proper input/output controls.

### 8.2 CSRF: Another Origin Can Still Trigger Requests

An attacker's page cannot read a bank's DOM thanks to SOP, but it can try to make the browser submit forms/requests to state-changing endpoints. If session cookies are attached and the server lacks CSRF checks, unintended actions may still execute.

Defenses include: server-side authentication and authorization; appropriate CSRF tokens for state-changing actions; checking `Origin` or `Referer` per policy; appropriate `SameSite` cookies; never using GET for update operations. The `Origin` request header is **a browser-provided signal in applicable contexts**, not proof of user identity or a standalone defense.

### 8.3 Clickjacking: Embedding Documents in Deceptive Interfaces

SOP does not by itself prevent another origin from embedding a page in an iframe. If a sensitive page is overlaid or offset, a user can be tricked into clicking an action they do not recognize.

For pages that do not need to be embedded, the server can return:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

`frame-ancestors` specifies which ancestors are permitted to embed the document. This directive must be placed in an **HTTP response header**; it does not work when placed in a `meta` tag. If there is a legitimate embedding use case, declare the permitted origins rather than blocking everything.

### 8.4 Origin Validation and Subdomain Pitfalls

For example, a server intends to allow only frontend `https://app.example.com` but writes `requestOrigin.endsWith("example.com")`. Such a check can mistakenly accept `https://evil-example.com`. Instead, compare the **exact normalized origin** against a trusted allowlist.

Additionally, control over a subdomain affects the attack surface: if a subdomain is compromised, it remains cross-origin relative to the main application yet may be same-site and interact with overly broadly scoped cookies. Therefore, do not automatically trust all subdomains simply because they share a registrable domain.

## 9. Additional Isolation Mechanisms and Security Headers

Origin is the starting point, but complex applications may require multiple layers of isolation:

| Mechanism | Goal | Relationship to origin |
| --- | --- | --- |
| **SOP** | Restrict cross-origin DOM/data access. | Foundational origin-based policy. |
| **CORS** | Allow JavaScript to read cross-origin responses when permitted by the server. | Checks approved origins via HTTP headers. |
| **CSP** | Restrict script sources, resources, and behaviors; includes `frame-ancestors`. | Source lists can include `'self'` or specific origins. |
| **Trusted Types** | Restrict passing arbitrary strings into certain XSS-prone DOM sinks. | Controls JavaScript operations within the document. |
| **iframe sandbox** | Restrict embedded document capabilities; can create an opaque origin. | Omit `allow-same-origin` to isolate the embedded origin. |
| **CORP** | Let a resource decide which cross-origin/no-CORS contexts may load it. | Uses `Cross-Origin-Resource-Policy`, typically `same-origin`, `same-site`, or `cross-origin`. |
| **COEP** | Require embedded cross-origin resources to satisfy CORS/CORP or an appropriate mode. | Helps strengthen resource isolation. |
| **COOP** | Control browsing context relationships with other top-level windows. | Reduces cross-origin window coupling, e.g., via `window.opener`. |

A configuration to consider for sensitive pages, depending on actual functionality:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
X-Frame-Options: DENY
```

This is only a **guiding example**, not a configuration to copy verbatim for every project. For instance, CSP `script-src 'self'` may not suit an application using inline scripts; deployment requires nonces/hashes or redesigning script loading. Applications needing to be framed must also adjust `frame-ancestors`.

When **cross-origin isolation** is needed for certain sensitive browser APIs, an application can set appropriate COOP and COEP, for example:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

This configuration may cause resources or popup login flows to stop working as before. Every script, image, iframe, and redirect must be evaluated; check `window.crossOriginIsolated` in a secure context to see whether the document meets the required state. **Cross-origin isolation is a complementary mechanism; it does not replace SOP, CORS, or backend authentication.**

## 10. Hands-on Practice Across Two Localhost Origins

You can use two local static HTTP servers to serve the pages:

- Page A: `http://localhost:3000/index.html`.
- Page B: `http://localhost:4000/child.html`.

Both addresses share the same scheme and host yet have **different ports**, so they are cross-origin. Open DevTools on Page A.

**Experiment 1 — Comparing URLs.** Paste into the Console:

```javascript
const a = new URL("http://localhost:3000/index.html");
const b = new URL("http://localhost:4000/child.html");
const c = new URL("http://localhost:3000/other?x=1");

console.table([
  { url: a.href, origin: a.origin },
  { url: b.href, origin: b.origin },
  { url: c.href, origin: c.origin }
]);
console.log(a.origin === b.origin); // false
console.log(a.origin === c.origin); // true
```

**Experiment 2 — DOM Boundary.** Page A has an iframe loading B:

```html
<iframe id="other-app" src="http://localhost:4000/child.html"></iframe>
```

After the iframe finishes loading, in A's Console:

```javascript
const frame = document.querySelector("#other-app");
console.log(frame.contentDocument); // null for cross-origin document

try {
  console.log(frame.contentWindow.document.body.textContent);
} catch (error) {
  console.log(error.name); // typically "SecurityError"
}
```

Observation: A can hold a reference to `contentWindow` but lacks permission to read B's entire DOM. You can try implementing `postMessage` yourself with proper `targetOrigin`/`event.origin` to exchange valid data without bypassing SOP.

**Experiment 3 — CORS and Response Checks.** In A's Console, call an HTTP endpoint on port `4000` (this endpoint must exist on your server):

```javascript
fetch("http://localhost:4000/data.json")
  .then(response => response.text())
  .then(console.log)
  .catch(error => console.error("Could not read response:", error));
```

In the **Network** tab, observe the request and response headers. If server B does not send an appropriate CORS header, the script in A is blocked from reading the response, even though Network may show that the request reached the server. Next, configure server B to send:

```http
Access-Control-Allow-Origin: http://localhost:3000
Vary: Origin
```

Reload and observe the change. This example uses default `fetch` (`credentials: "same-origin"`), which does not require cross-origin cookies.

**Experiment 4 — Distinguishing Same-Site and Same-Origin.** Compare `https://app.example.com` and `https://api.example.com`. Answer: are they same-site; can the app's scripts read the API by default; which hosts can a cookie with `Domain=example.com` apply to? Explain each layer separately instead of giving one blanket conclusion.

### Comprehension Check Questions

1. Why are `https://shop.example.com:443` and `https://shop.example.com` same-origin, whereas `http://shop.example.com` is cross-origin?
2. A cross-origin page can send a money-transfer request but cannot read the response: do SOP/CORS eliminate CSRF risk?
3. Is an `iframe srcdoc` containing user-supplied content automatically origin-isolated? Which mechanism should be used?
4. Why should all `Origin: null` values not be treated as a single trusted origin?
5. When receiving a `message`, what verification factors are missing if only `event.data.type` is checked?
6. In what scenarios can a misconfigured `Access-Control-Allow-Origin` leak data, and what must the backend still check?

## 11. Conclusion

**An origin is the scheme–host–port tuple** used to express the basic security identity of an HTTP(S) document in the browser. **Site** is a different boundary, typically used for cookie policies; **cookies** have their own scope and are not split by port like origins. Mastering these three concepts helps explain why SOP blocks cross-origin DOM reading without preventing all requests, CORS controls response read permission, and `postMessage` requires sender verification.

In secure application design, maintain server-side authentication/authorization and CSRF protection, specify exact origin allowlists when using CORS, handle DOM data safely to prevent XSS, and use sandboxing, CSP, Trusted Types, `frame-ancestors`, and appropriate security headers to protect documents. Every decision should be verified against actual browser behavior across different origins.
