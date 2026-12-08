# Web Document in the Web Security Model

## 1. What Is a Web Document?

A **web document** is a document that the browser loads and represents in a browsing context, typically starting from an HTML response. When the browser parses HTML, it creates a `Document` object and a **DOM (Document Object Model)** tree so JavaScript can read or modify page content. A document can also embed CSS, images, scripts, and other documents via `iframe`.

In web application security, the document is an important boundary: code running inside a document is governed by the browser according to the document's **origin**, isolation policies, and capabilities granted by the application. Understanding this boundary is foundational to explaining Same-Origin Policy (SOP), CORS, XSS, CSRF, clickjacking, CSP, Trusted Types, and security headers.

Conceptual diagram:

```text
URL + HTTP response
  ├─ Response headers (CSP, cookie, frame-ancestors, ...)
  └─ HTML ──parser──> Document / DOM
                       │
                       ├─ Window: JavaScript execution environment
                       ├─ Origin: access boundary between documents
                       ├─ Resources: CSS, images, scripts, fetch, ...
                       └─ iframe ──> Another Document (possibly cross-origin)
```

**Lesson objectives:** distinguish `Document`, `Window`, DOM, and origin; predict which documents can access one another; understand the limits of SOP/CORS; and choose appropriate defenses when a document handles untrusted data or content.

## 2. Components and Lifecycle of a Document

| Concept | Role | Security significance |
| --- | --- | --- |
| **Document** | Represents the loaded document, containing the DOM and APIs like `querySelector`, `createElement`. | Scripts are permitted to manipulate the DOM of documents they have access to. |
| **Window** | Global environment for a document's scripts; provides `location`, `history`, `parent`, `top`. | Holding a reference to another window does not equate to permission to read that window's DOM. |
| **Browsing context** | Region displaying a document: a top-level tab/window or a nested `iframe`. | Each `iframe` can host a document with its own origin. |
| **DOM** | Node tree built from HTML and mutated at runtime. | Inserting untrusted data into HTML/JavaScript execution contexts can cause XSS. |
| **HTTP response** | Contains body content and headers returned by the server. | Many policies, such as CSP `frame-ancestors`, must be delivered via response headers. |

Typical lifecycle:

1. The user navigates to a URL; the browser requests the resource, handles redirects, and receives the response.
2. The browser determines the loaded document's origin, applies policies from response headers, and parses HTML to build the DOM.
3. Allowed scripts execute in the document's environment. Scripts can call DOM APIs, issue network requests, or communicate with other documents according to security rules.
4. When navigating to another page, a new document is loaded; origin and permissions must be evaluated against the **new document**. Never assume an `iframe` or window retains its original origin after navigation.

Example:

```html
<!doctype html>
<html lang="en">
  <head><meta charset="utf-8"><title>Profile Page</title></head>
  <body>
    <h1 id="title">User Profile</h1>
    <script>
      // Runs in the Window environment of the current document.
      document.querySelector("#title").textContent = "Profile loaded";
      console.log(location.origin);
    </script>
  </body>
</html>
```

This script has permission to modify `#title` because it runs inside this document itself. If the script is replaced with a JavaScript file loaded from a third-party server via `<script src="...">`, that script **still runs with the privileges of the embedding document**, rather than being automatically isolated by the origin where the file is stored. This is why third-party scripts must be controlled and XSS prevented.

## 3. Origin and Site: Two Non-Interchangeable Concepts

For standard HTTP(S) URLs, **origin** is defined by the tuple:

```text
origin = (scheme, host, port)
Example: https://app.example.com:443
```

The default port for HTTPS is `443` and for HTTP is `80`. Therefore `https://app.example.com` and `https://app.example.com:443` share the same origin. Path, query string, and fragment do not participate in determining the origin.

Suppose the current document has origin `https://app.example.com`:

| Target URL | Same origin? | Explanation |
| --- | --- | --- |
| `https://app.example.com/profile` | Yes | Same scheme, host, and port. |
| `https://api.example.com/data` | No | Different host, even though under the same registrable domain. |
| `http://app.example.com/` | No | HTTP scheme differs from HTTPS. |
| `https://app.example.com:8443/` | No | Different port. |
| `https://example.net/` | No | Different host. |

**Site** is a concept heavily used in cookie and CSRF-protection contexts. Under modern browsers' *schemeful same-site* calculation, site is based on the scheme and registrable domain (e.g., `example.com`); subdomains and ports generally do not change the site. Thus:

- `https://app.example.com` and `https://api.example.com`: **cross-origin, same-site**.
- `https://app.example.com` and `http://app.example.com`: **cross-origin, cross-site** due to different schemes.
- `https://app.example.com` and `https://example.net`: **cross-origin, cross-site**.

Do not use "same-site" to conclude two pages may read each other's DOM. **SOP evaluates origin; `SameSite` cookies evaluate site.**

Some documents have special origins:

- `about:blank` and `iframe srcdoc` normally inherit the origin from the document that created/embedded them; they should not be treated by default as isolated zones.
- A document at a `data:` URL typically receives an **opaque origin** (a unique origin not equal to the origin of the page that created it).
- An `iframe` with `sandbox` lacking `allow-same-origin` is also assigned an opaque origin. When serialized as a string, an opaque origin typically appears as `"null"`; this is **not** a trusted domain name.

Origin is not cookie scope. Cookies follow their own rules by domain, path, `Secure`, `HttpOnly`, and `SameSite`; ports are not used to partition cookies. Conversely, `localStorage` is fundamentally separated by origin. Thus, two applications running on the same host on two different ports can be cross-origin yet still require care regarding cookies sent to that host.

## 4. How Does the Same-Origin Policy Protect Documents?

The **Same-Origin Policy (SOP)** is the browser's default isolation mechanism, restricting a document's ability to read and manipulate data of another document or network response belonging to a different origin.

For example, `https://app.example.com` embeds:

```html
<iframe id="reports" src="https://reports.example.net/"></iframe>
```

Code running in the parent document can hold a reference to `iframe.contentWindow` to use certain permitted cross-window APIs. However, it **cannot read the DOM** of the document inside the cross-origin `iframe`:

```javascript
const frame = document.querySelector("#reports");

// Once the iframe has loaded a cross-origin document:
console.log(frame.contentDocument); // null

// Attempting to read contents via Window may throw SecurityError.
console.log(frame.contentWindow.document.body.textContent);
```

This also applies in reverse: the document inside a cross-origin `iframe` cannot freely read the parent DOM. SOP does not mean "every cross-origin interaction is forbidden":

| Activity | General behavior |
| --- | --- |
| Read/modify DOM of a same-origin document | Generally allowed, unless additional isolation mechanisms exist. |
| Read/modify DOM of a cross-origin document | Restricted by SOP. |
| Embed images, stylesheets, certain scripts, or `iframe` from another origin | Many forms are allowed by default, though CSP, CORS, CORP, or embedding policies can restrict them. |
| Submit forms or certain cross-origin requests | Can occur; the server must still authenticate and defend against CSRF. |
| Read cross-origin `fetch`/XHR response bodies | Requires server permission via CORS (or a specifically designed mechanism). |
| Exchange data between two cross-origin windows | Can use `postMessage` with sender verification. |

A common point of confusion: SOP protects **reading data from the browser**, not turning the server into an authorization system. An attacker can still send HTTP requests outside a browser; the server side must enforce permission checks on every endpoint.

### How Does SOP Differ from CORS?

SOP establishes the default restriction. **Cross-Origin Resource Sharing (CORS)** is an HTTP header protocol allowing a server to declare which origins are permitted by browser JavaScript to **read cross-origin responses**.

Suppose the frontend at `https://app.example.com` calls an API at `https://api.example.com`:

```javascript
fetch("https://api.example.com/me", {
  credentials: "include"
}).then(response => response.json());
```

For a request carrying credentials, a valid response for frontend JavaScript to read typically requires headers such as:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

The server cannot use `Access-Control-Allow-Origin: *` for responses read with `credentials: "include"`. The browser may send a *preflight* (`OPTIONS`) request before requests outside the "simple" category, but **not every cross-origin request triggers a preflight**. Whether a request is sent or cookies are attached still depends on credential and cookie rules; CORS does not replace authentication, authorization, or CSRF protection.

## 5. Iframe, Sandbox, and Trust Boundaries

An `iframe` embeds one document inside another. This is a useful way to separate third-party UI, but the granted permissions must be defined precisely:

```html
<!-- By default, sandbox blocks scripts and many other capabilities;
     the embedded content also receives an opaque origin. -->
<iframe
  title="Content preview"
  sandbox=""
  srcdoc="<h1>Preview Content</h1>">
</iframe>
```

The `sandbox` attribute selectively re-enables capabilities only as `allow-*` tokens are added, such as `allow-scripts` or `allow-forms`. Granting `allow-same-origin` prevents the content from being forced into an opaque origin. **Never combine `allow-scripts` with `allow-same-origin` for untrusted same-origin content**: the content can regain broad privileges and undermine the sandbox's purpose.

Distinguish the two directions of control:

- **The embedding page** decides whether to use `sandbox` and which iframe capabilities are granted.
- **The embedded page** can use the response header `Content-Security-Policy: frame-ancestors ...` to decide which origins are allowed to embed it, thereby mitigating clickjacking.

If data must be received from a cross-origin document, design explicit messages with origin verification. Do not disable origin restrictions just to "make the iframe work".

## 6. Controlled Communication with postMessage

`window.postMessage` allows sending data between a parent document, an `iframe`, or another cross-origin window. The sender specifies an exact **`targetOrigin`**; the receiver verifies `event.origin`, `event.source`, and data structure.

Example with a parent document at `http://localhost:3000` and an iframe at `http://localhost:4000` (two different origins due to different ports):

**Parent page** (`http://localhost:3000/index.html`):

```html
<iframe id="child" src="http://localhost:4000/child.html"></iframe>
<script>
  const child = document.querySelector("#child");

  child.addEventListener("load", () => {
    // Do not read cross-origin DOM; send a message with an explicit target.
    child.contentWindow.postMessage(
      { type: "PING", id: "request-1" },
      "http://localhost:4000"
    );
  });

  window.addEventListener("message", (event) => {
    if (event.origin !== "http://localhost:4000") return;
    if (event.source !== child.contentWindow) return;
    if (event.data?.type !== "PONG" || event.data.id !== "request-1") return;
    console.log("Received valid response from iframe");
  });
</script>
```

**Iframe page** (`http://localhost:4000/child.html`):

```html
<script>
  window.addEventListener("message", (event) => {
    if (event.origin !== "http://localhost:3000") return;
    if (event.source !== window.parent) return;
    if (event.data?.type !== "PING" || typeof event.data.id !== "string") return;

    event.source.postMessage(
      { type: "PONG", id: event.data.id },
      event.origin
    );
  });
</script>
```

The example uses fixed hostnames/ports for local verification. In real applications, the list of permitted origins must come from a trusted configuration. Never validate using substring matching (such as `origin.includes("example.com")`) because `example.com.attacker.test` would also match. Never use `"*"` as `targetOrigin` when messages contain sensitive data, and never insert `event.data` directly into `innerHTML`.

## 7. When a Document Handles Untrusted Data

The document boundary becomes especially critical when HTML, URL parameters, API responses, or external messages are inserted into the DOM.

### XSS: Data Becomes Executable Code

Here is an **unsafe** way to insert URL data:

```javascript
const name = new URLSearchParams(location.search).get("name") ?? "friend";
document.querySelector("#welcome").innerHTML = "Hello, " + name;
```

An attacker can control `name` to inject unwanted markup or event-handler attributes. Replace it with an API that creates a **text node**:

```javascript
const name = new URLSearchParams(location.search).get("name") ?? "friend";
document.querySelector("#welcome").textContent = "Hello, " + name;
```

When business requirements genuinely require allowing user-supplied HTML, use a well-maintained HTML sanitizer with an explicit policy — never write your own sanitizer using regex. Also watch other "sinks" such as `insertAdjacentHTML`, `document.write`, HTML event handlers, and `javascript:` URLs.

**Content Security Policy (CSP)** helps restrict allowed script sources and reduce the impact of certain injection bugs. **Trusted Types** (in supported browsers) can require data passed into DOM XSS sinks to go through a trusted type creation policy. Both are complementary defense layers, not replacements for output encoding and context-aware data handling.

### CSRF: The Browser Carries Authentication State

A document at another origin can trigger certain requests to the application; the browser may automatically attach cookies according to cookie rules. If a state-changing endpoint relies solely on cookies and lacks CSRF protection, logged-in users risk being forced to perform unintended actions.

Layered defenses: set `Secure`, `HttpOnly`, and `SameSite=Lax` or `Strict` on session cookies depending on flows; verify CSRF tokens or appropriate `Origin` signals on state-changing requests; never mutate data via GET; always verify permissions on the server. `HttpOnly` reduces the risk of scripts reading cookies, **but does not by itself prevent the browser from sending cookies**.

### Clickjacking: The Document Is Placed in a Forged Frame

An attacker may try to embed a login page or action button in an iframe and overlay UI elements to trick users into clicking. The following response headers block framing if the application does not need to be framed:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

If the application must be embedded by certain origins, declare an explicit allowlist in `frame-ancestors`. This directive must be in an **HTTP response header**; it has no effect when placed inside a `<meta http-equiv>` tag.

## 8. Security Headers and Permissions Applied to a Document

A starting configuration for discussion (to be tuned to actual resources and flows):

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
X-Frame-Options: DENY
```

| Mechanism | Purpose in the document model | Notes |
| --- | --- | --- |
| **CSP** | Restricts script sources, resources, framing capability, and certain document behaviors. | Nonces must be freshly generated and unpredictable per response; do not copy `{RANDOM_PER_RESPONSE}` as a static value. |
| **Trusted Types** | Reduces passing arbitrary strings into certain XSS-prone DOM APIs. | Can use CSP `require-trusted-types-for 'script'` in supported browsers; requires compatibility testing and policy design. |
| **`frame-ancestors` / X-Frame-Options** | Specifies who is permitted to embed the document. | Mitigates clickjacking; `frame-ancestors` is the more flexible option. |
| **`X-Content-Type-Options: nosniff`** | Reduces incorrect MIME type interpretation in affected contexts. | The server must still return the correct `Content-Type`. |
| **`Referrer-Policy`** | Controls how much URL information is sent in `Referer`. | Do not treat URLs containing secret tokens as secure storage. |
| **Cookie attributes** | Controls how cookies are stored, read, and sent in requests. | Does not govern DOM access; belongs to cookie policy. |

Not every header suits every application. For instance, `frame-ancestors 'none'` will block legitimate product embedding flows; an overly strict CSP can break necessary resources. Policies should be deployed deliberately, tested in staging environments, and monitored for CSP warnings before broad enforcement.

## 9. Practice Exercise: Verifying Document Boundaries

Use two local web servers to serve the example from section 6 on ports `3000` and `4000` (both using `http://localhost`), then open DevTools on the parent page.

1. **Predict before running:** because the ports differ, do the two documents share an origin? Can the parent read `child.contentWindow.document.body`?
2. **Observe SOP:** once the iframe finishes loading, run `document.querySelector("#child").contentDocument` in the parent page console. The expected result is `null`; direct DOM access via `contentWindow.document` is restricted.
3. **Observe `postMessage`:** open the console and see `PONG` accepted when origin, source, and payload match. Try changing `targetOrigin` to a mismatched origin; the message will not be delivered as expected.
4. **Test trust assumptions:** modify the `event.origin` check to assume all sources are trusted and explain the risk yourself. Then restore the accurate validation check.
5. **Test intentional sandboxing:** add `sandbox="allow-scripts"` to the iframe. Because the iframe now has an opaque origin, `event.origin` of messages from the iframe no longer equals `http://localhost:4000`; the parent's validator will reject it. This is an intentional protective outcome, not a reason to remove origin validation.

**Self-check questions:**

- A script loaded from a cross-origin CDN but executed on your page runs with whose DOM privileges?
- Why does CORS allowing an API response to be read not mean that API checked user permissions?
- Why is DOM access still blocked between same-site yet cross-origin pages?
- Why can an `iframe srcdoc` without `sandbox` not be assumed by default to be a safe zone for untrusted HTML?
- When facing XSS, CSRF, and clickjacking, which mechanisms protect at the DOM, request, and document-embedding layers respectively?

## 10. Summary

**A web document is the unit of content and execution environment to which the browser binds an origin along with security policies.** `Document` represents the DOM, `Window` is the script execution environment, and an `iframe` introduces another document with its own boundary. SOP restricts cross-origin reading; CORS lets servers open network response read access in a controlled manner; `postMessage` supports cross-document messaging when origins are strictly verified.

Secure design starts by identifying **where data comes from, which document it enters, which scripts are allowed to run, and which actions require server authentication**. From that model, choose the right defense layers: safe DOM handling and CSP/Trusted Types for XSS; tokens and request checks alongside cookies for CSRF; `frame-ancestors` for clickjacking; and sandboxing plus `postMessage` validation for embedded content.
