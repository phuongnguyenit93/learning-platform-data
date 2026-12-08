# Data Read Isolation — How the Same-Origin Policy Isolates Data Read Access

> **Chapter:** Same-origin policy  
> **Focus:** Distinguishing permissions to **send requests**, **display resources**, and **read data content** across origins. Explains why browsers need this boundary, how it works with the DOM, Fetch/CORS, cookies, storage, and canvas, as well as how to verify and add defenses for web applications.

## 1. Why is data read isolation necessary?

Imagine a user is logged into `https://bank.example.com` and simultaneously opens `https://news.example.net`. The news page may contain JavaScript completely controlled by a third party. If that code could freely read the DOM, API responses, or session information of the bank page, simply opening the news page could expose financial data.

Browsers must run multiple websites inside a single application while maintaining **trust boundaries** between them. One of the foundational mechanisms is the **Same-Origin Policy (SOP)**: scripts in one origin are generally restricted from reading documents and protected data belonging to another origin.

In the **Data read isolation** topic, the most important keyword is **read**:

- A page can **send** certain cross-origin requests, yet its script may **not be allowed to read** the response body.
- A page can **display** an iframe or image from another origin, yet its script may **not be allowed to read** the iframe's DOM or the image's pixels when drawn onto a canvas.
- A browser can **attach cookies** to requests according to cookie policies, while another page's script **cannot read** those cookie values through JavaScript APIs.

Therefore, asking “Can page A access page B?” is not precise enough. You must ask: **What action is A performing on which type of data belonging to B, and which mechanism governs that action?**

## 2. What boundary is an origin?

For standard HTTP(S) URLs, an origin is defined by the tuple:

```text
origin = scheme + hostname + port
Example: https://app.example.com:443
```

An origin does not include the path, query string, or fragment. The default port for HTTPS is `443`, and for HTTP is `80`.

| URL compared against `https://app.example.com/account` | Same origin? | Explanation |
| --- | --- | --- |
| `https://app.example.com/orders` | Yes | Same scheme, hostname, and effective port |
| `https://app.example.com:443/orders` | Yes | `:443` is the default HTTPS port |
| `http://app.example.com/account` | No | Different scheme |
| `https://api.example.com/account` | No | Different hostname |
| `https://app.example.com:8443/account` | No | Different port |
| `https://app.example.com/account?tab=history` | Yes | Query does not participate in determining origin |

**Site** is not synonymous with **origin**. In the *schemeful same-site* model, `https://app.example.com` and `https://api.example.com` can be same-site (same scheme and registrable domain `example.com`) yet **cross-origin**. `SameSite` cookies primarily evaluate the site relationship; SOP primarily evaluates the origin relationship. A same-site subdomain is not automatically allowed to read the DOM or `localStorage` of another subdomain.

Some documents have an **opaque origin**, which cannot be represented by a normal tuple. A common example is a document in an `iframe sandbox` without `allow-same-origin`. An opaque origin is not considered same-origin with the parent page merely because the content was embedded from the same host.

Special URLs have their own rules: `about:blank` and `srcdoc` usually inherit the origin from the creating/embedding context under appropriate conditions; `data:` usually creates an opaque origin; `blob:` is usually tied to the origin of the environment that created it. Do not infer read access solely from the URL string in the address bar.

## 3. Sending, embedding, and reading are three different things

| Action | Example | SOP and related policies |
| --- | --- | --- |
| **Send a request** | A form submitting `POST` or `fetch` to another host | Some cross-origin requests are sent; may require preflight and face other restrictions |
| **Read a response in script** | `fetch(...).then(r => r.json())` | Usually must satisfy CORS if the response is cross-origin |
| **Display a resource** | `<img>`, `<iframe>`, `<script src>` | Many resource types can be embedded cross-origin, depending on specific policies |
| **Read an iframe DOM** | `iframe.contentWindow.document` | SOP blocks when the iframe is cross-origin |
| **Read canvas pixels** | `canvas.toDataURL()` after drawing a cross-origin image | The canvas can become *tainted* if the image has not been granted cross-origin read permission |
| **Read stored data** | `localStorage`, IndexedDB, `document.cookie` | Bound by origin, cookie scope, and corresponding partitioning/protection mechanisms |

For example, `https://shop.example.com` can embed an image from `https://cdn.example.net/logo.png`. The fact that the image appears on screen **does not prove** that the shop page's JavaScript has permission to read every byte of that image. Similarly, an iframe can be displayed while the DOM inside remains protected by SOP.

Architecturally, SOP should be understood as a **data access policy for web contexts**. Process sandboxing and site isolation provide a separate layer of protection at the engine/OS level. One should never deduce that because two pages run in the same or different processes, JavaScript is allowed to bypass SOP.

## 4. DOM and Window: seeing an iframe does not mean being able to read it

Suppose page `https://shop.example.com` embeds `https://account.example.net`:

```html
<iframe
  id="account"
  src="https://account.example.net/profile"
  title="Customer account"
></iframe>
```

The parent page's JavaScript can obtain a reference object to the iframe's window, but cannot arbitrarily access sensitive properties:

```js
const frame = document.querySelector("#account");

try {
  console.log(frame.contentWindow.document.body.textContent);
} catch (error) {
  console.error(error.name); // Usually SecurityError
}
```

**Explanation:** `contentWindow` is a reference to the window object; it **does not** grant cross-origin DOM read permission. The browser only allows a restricted set of operations on a cross-origin window, such as using `postMessage` according to the API's rules. Reading `window.location.href` of a cross-origin window is also usually restricted; certain navigation/write operations follow different rules and also depend on navigation conditions.

SOP also restricts the reverse direction: scripts in a cross-origin iframe cannot read the parent page's DOM on their own. If the iframe has `sandbox`, permissions can be narrowed further, such as preventing scripts from running or forcing the document into an opaque origin.

### Intentional data exchange with `postMessage`

When you need to share **a subset** of data between a parent page and an iframe, design a message protocol instead of trying to "turn off SOP":

```js
// In the parent page: https://shop.example.com
const frame = document.querySelector("#account");
const partnerOrigin = "https://account.example.net";

frame.addEventListener("load", () => {
  frame.contentWindow.postMessage(
    { type: "REQUEST_DISPLAY_NAME" },
    partnerOrigin
  );
});

window.addEventListener("message", (event) => {
  if (event.origin !== partnerOrigin) return;
  if (event.source !== frame.contentWindow) return;
  if (!event.data || event.data.type !== "DISPLAY_NAME") return;
  if (typeof event.data.value !== "string") return;

  document.querySelector("#display-name").textContent = event.data.value;
});
```

This example assumes the child document actually uses the origin `https://account.example.net`; it must check the parent page's origin and verify permissions before returning data. **Do not use `targetOrigin: "*"` when sending sensitive data.** Also do not check origins using error-prone suffix string comparisons such as `endsWith("example.net")`, because a spoofed host can contain that string.

For iframes carrying an opaque origin, `event.origin` may be `"null"`. Do not treat every message arriving from `"null"` as trustworthy: many unrelated documents can also have an opaque origin. When communication with such an iframe is necessary, design a source-verification mechanism/protocol appropriate to the sensitivity of the data.

## 5. Fetch and CORS: the request went out, yet the response still cannot be read

Suppose page `https://app.example.com` calls the API `https://api.example.com/private`:

```js
async function loadPrivateData() {
  const response = await fetch("https://api.example.com/private");
  return response.json();
}

loadPrivateData()
  .then(console.log)
  .catch((error) => console.error("Cannot read response:", error));
```

Because the two URLs have different hostnames, the request is **cross-origin**. Under CORS, the API can permit scripts at `app.example.com` to read the response using headers:

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
```

If the response lacks an allowing CORS policy and does not satisfy the applicable conditions, the `fetch` Promise can reject with a `TypeError`-style error and the Console reports a CORS violation. Failure in JavaScript is **insufficient** to conclude the server never received the request; you must inspect network and server logs.

### Four cases to distinguish

| Case | Is the request sent? | Can script read the body? |
| --- | --- | --- |
| Same-origin `fetch`, server returns valid response | Normally yes | Yes, unless restricted separately |
| Cross-origin `fetch`, server allows valid CORS | Yes, when relevant checks succeed | Yes |
| Cross-origin `fetch`, server does not allow CORS | Depends on request type: may have been sent; preflight may block the actual request | No |
| Cross-origin `fetch` with `mode: "no-cors"` | Can be sent within the limits of this mode | Cannot read opaque response content |

`mode: "no-cors"` is **not** a trick to disable CORS. For example:

```js
const response = await fetch("https://cdn.example.net/data.txt", {
  mode: "no-cors",
});

console.log(response.type);   // "opaque"
console.log(response.status); // 0, real HTTP status is hidden
// Cannot use this response to read the real body.
```

An opaque response intentionally hides status, headers, and body from JavaScript, even though the browser downloaded the resource for an allowed purpose. When using `no-cors`, methods and headers may be restricted; you cannot arbitrarily send every kind of request as with CORS.

### Preflight does not equal authorization

Some cross-origin requests require a prior `OPTIONS` check (*preflight*), such as when using `Content-Type: application/json` with the `POST` method:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type
```

The server can reject the preflight so that the actual request is not sent. However, preflight only serves the browser's resource-sharing check; it **does not replace** login, object access checks, or server-side state-change controls.

For requests with credentials, you may need `fetch(url, { credentials: "include" })`, the `Access-Control-Allow-Credentials: true` header, and an `Access-Control-Allow-Origin` value specifying the exact allowed origin (not `*`). Cookies must still meet `SameSite`, `Secure`, and browser policies. The server must check permissions before returning data, regardless of how CORS is configured.

## 6. Cookies and web storage: same login site does not mean same read access

### Cookies are sent by cookie scope, not JavaScript's SOP

Cookies have their own attributes such as `Domain`, `Path`, `Secure`, `HttpOnly`, and `SameSite`. Unlike origins, **standard cookies do not distinguish ports**. Therefore, two applications on the same host `localhost` at ports `8000` and `8001` are **two different origins** yet can share certain cookies according to host/path scope.

For example, a session cookie set by the server:

```http
Set-Cookie: __Host-session=opaque-session-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

- `HttpOnly` prevents JavaScript from reading the cookie value via `document.cookie`, even for same-origin scripts; the browser can still attach the cookie to matching requests.
- `Secure` restricts the cookie to secure transport contexts; `SameSite` partially governs cookie-sending behavior based on **site** relationship.
- The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` in supporting browsers, helping narrow the ability of other hosts to overwrite the cookie.

Setting `SameSite=Lax` does not create cross-origin read permissions and does not guarantee the elimination of all CSRF scenarios. Same-site subdomains can be cross-origin, so the server still needs CSRF checks where required and must validate permissions on every sensitive request.

### `localStorage` and IndexedDB

APIs such as `localStorage` and IndexedDB are fundamentally organized by origin, so a script at `https://shop.example.com` cannot directly open `localStorage` of `https://api.example.com`. Some browsers also partition storage by top-level site, especially in third-party contexts, further tightening restrictions.

Do not store sensitive secrets in `localStorage` assuming "SOP completely protects them." If the application suffers from **XSS**, malicious script running **inside that same origin** can typically read the data that legitimate scripts can read. `HttpOnly` on session cookies helps reduce the chance of cookie values leaking via JavaScript, though XSS can still call same-origin APIs on behalf of the user.

## 7. Images can be displayed, yet canvas may not read pixels

A cross-origin image tag can usually be rendered:

```html
<img src="https://cdn.example.net/photo.png" alt="Product image">
```

However, when an image without cross-origin read permission is drawn onto a canvas, the canvas becomes **origin-unclean** (commonly called *tainted*):

```js
const img = new Image();
img.src = "https://cdn.example.net/photo.png";

img.onload = () => {
  const canvas = document.createElement("canvas");
  canvas.width = img.naturalWidth;
  canvas.height = img.naturalHeight;
  const context = canvas.getContext("2d");
  context.drawImage(img, 0, 0);

  try {
    console.log(canvas.toDataURL());
  } catch (error) {
    console.error(error.name); // Usually "SecurityError"
  }
};
```

This prevents an unfamiliar page from directly extracting pixels from a resource that was only permitted to be displayed. If the image owner **wants** to allow reading, the page can request the image in CORS mode using `img.crossOrigin = "anonymous"` **before setting `src`**, and the image server must return appropriate CORS headers such as `Access-Control-Allow-Origin`. Once the image is loaded validly via CORS, the canvas can remain origin-clean.

Data reading rules also appear in other APIs such as video, audio, and certain media-processing methods. Therefore, "the browser can load it" does not mean "JavaScript can extract all of its content."

## 8. A commonly misunderstood exception: CDN scripts run with the embedding document's privileges

Suppose a website includes:

```html
<script src="https://cdn.example.net/library.js"></script>
```

A script loaded from a CDN **executes in the environment of the embedding document**, meaning it is granted the JavaScript privileges of the host page's origin under the classic script model. This is not an isolated iframe running at the CDN's origin. If the script source is replaced, malicious code can manipulate the DOM or call APIs with the privileges of scripts on the host page.

Design consequences:

1. Only embed trusted scripts and control third-party dependencies.
2. Use **CSP** to restrict script sources/execution modes; consider **Subresource Integrity (SRI)** for static resources with fixed content when appropriate.
3. Avoid injecting HTML or JavaScript from uncontrolled data; use context-aware encoding, safe DOM APIs, and **Trusted Types** in supported environments.
4. For partner content requiring execution privilege isolation, consider a cross-origin iframe with an appropriate `sandbox`.

SOP helps isolate data **between origins**, but cannot distinguish a legitimate script from an injected malicious script when both execute under the privileges of **the same origin**. That is why XSS defense remains an essential part of browser security.

## 9. Data read isolation does not mean absolute secrecy

SOP blocks common **direct reading** paths, yet a system can still leak information in other ways:

- **CSRF:** state-changing requests can be sent in certain situations where the sending page cannot read the response. The server needs CSRF tokens or equivalent controls, permission checks, and must not use GET for state-changing actions.
- **XS-Leaks (cross-site leaks):** a website can infer information through indirect signals such as timing, load status, or navigation behavior if the application exposes observable differences. SOP does not automatically eliminate every inference channel.
- **XSS:** malicious code running in the victim's origin can read the data that the victim application itself is permitted to read.
- **Overly permissive CORS configuration:** if an API arbitrarily reflects `Origin` and allows credentials without checks, JavaScript in an untrusted origin may receive private data.
- **Applications sharing data too broadly:** for example `postMessage` without checking `event.origin` or an API returning sensitive data to unauthorized users.

Some supporting layers:

| Mechanism | How does it support the data read boundary? | Does not replace |
| --- | --- | --- |
| **CORS** | Allows/blocks scripts from reading cross-origin HTTP responses per server policy | API authentication and authorization |
| **CORP** (`Cross-Origin-Resource-Policy`) | Server restricts certain cases of embedding resources in `no-cors` mode from another origin/site | CORS or data permission checks |
| **COEP** (`Cross-Origin-Embedder-Policy`) | Document requires embedded cross-origin resources to satisfy appropriate rules | SOP or controlling all data sources |
| **COOP** (`Cross-Origin-Opener-Policy`) | Separates browsing context relationships between certain top-level windows | Server-side authorization |
| **CSP** (`Content-Security-Policy`) | Reduces dangerous code loading/execution paths and can block embedding via `frame-ancestors` | Output escaping, fixing XSS at the source |
| **`iframe sandbox`** | Narrows privileges of embedded documents, can assign an opaque origin | SOP, server policies |
| **Site Isolation** | Isolates site content at the process level when supported to reduce engine bug risk | JavaScript permission model or authentication |

Browsers enforce these mechanisms at different times and scopes; you should not enable a header merely because its name contains "cross-origin". You must understand the interactions and verify whether legitimate resource sources still work.

## 10. Hands-on experiment: two origins on the same machine

This experiment distinguishes **cross-origin DOM reading**, **intentional messaging**, **CORS errors**, and **opaque responses**, without needing external websites. Perform this only with test files you control.

### Step 1. Prepare two directories and two servers

Create two directories `parent` and `child`. Run two static HTTP servers in two terminal windows; for example, if Python is available:

```bash
python -m http.server 8000 --directory parent
```

```bash
python -m http.server 8001 --directory child
```

Both use `localhost`, but `http://localhost:8000` and `http://localhost:8001` are **two different origins because their ports differ**. Sample static servers normally do not return CORS headers allowing another origin to read responses.

### Step 2. Create `child/child.html`

```html
<!doctype html>
<html lang="en">
  <meta charset="utf-8">
  <title>Child on port 8001</title>
  <body>
    <h1 id="secret">Child's private content</h1>
    <button id="send">Send selected data</button>
    <script>
      document.querySelector("#send").addEventListener("click", () => {
        parent.postMessage(
          { type: "CHILD_MESSAGE", value: "Hello from child" },
          "http://localhost:8000"
        );
      });
    </script>
  </body>
</html>
```

### Step 3. Create `parent/index.html`

```html
<!doctype html>
<html lang="en">
  <meta charset="utf-8">
  <title>Parent on port 8000</title>
  <body>
    <h1>Data read isolation check</h1>
    <iframe
      id="child"
      title="Content on second origin"
      src="http://localhost:8001/child.html"
    ></iframe>
    <script>
      const frame = document.querySelector("#child");

      frame.addEventListener("load", () => {
        try {
          console.log(frame.contentWindow.document.querySelector("#secret").textContent);
        } catch (error) {
          console.log("DOM read blocked:", error.name);
        }
      });

      window.addEventListener("message", (event) => {
        if (event.origin !== "http://localhost:8001") return;
        if (event.source !== frame.contentWindow) return;
        if (!event.data || event.data.type !== "CHILD_MESSAGE") return;
        if (typeof event.data.value !== "string") return;
        console.log("Valid message:", event.data.value);
      });

      async function testFetch() {
        const url = "http://localhost:8001/child.html";
        try {
          const result = await fetch(url);
          console.log("Read response:", await result.text());
        } catch (error) {
          console.log("Cannot read due to CORS:", error.name);
        }

        const opaque = await fetch(url, { mode: "no-cors" });
        console.log("no-cors:", opaque.type, opaque.status);
      }

      testFetch();
    </script>
  </body>
</html>
```

### Step 4. Observe DevTools

Open `http://localhost:8000`, enable **Console** and **Network**, and click the button inside the iframe.

| Action | Expected result | Reason |
| --- | --- | --- |
| Parent reads `#secret` inside iframe | `SecurityError` or cross-origin block message | SOP prevents cross-origin DOM reading |
| Child sends `postMessage` via button click | Parent receives valid `CHILD_MESSAGE` | Communication is designed with source verification |
| Parent calls `fetch(url)` on port 8001 | JS cannot read response due to CORS | Static server does not send headers allowing origin 8000 |
| Parent calls `fetch(url, { mode: "no-cors" })` | Logs `opaque 0` | Request can load the resource, but response cannot be read |
| Network records request to port 8001 | Request and response may be visible even though Console reports CORS | Blocking read permission does not always mean blocking sending |

**Control variables:** if you switch the iframe to `http://localhost:8000` and serve the same content from the parent origin, DOM access may be allowed. If you modify the CORS header on the port 8001 server to allow the exact origin `http://localhost:8000`, the `fetch` case also changes. These are **two different policy changes**.

Results may vary due to extensions, CSP, browser policies, or server configuration; verify origins, response headers, and the Console directly rather than relying on a single error message. There is no need to disable browser protections to complete the experiment.

## 11. How to diagnose data-read errors in an application

When encountering a `SecurityError`, CORS error, or missing data, follow this order:

1. **Write down both URLs and origins.** Compare scheme, hostname, and port. Do not use a same-site relationship to conclude same-origin.
2. **Identify the failing operation.** Is it sending a request, reading a response, accessing an iframe's DOM, reading storage, reading canvas pixels, or opening a sensitive API?
3. **Cross-reference DevTools.** Network shows requests/responses/preflights; Console shows what the browser blocked; Elements shows iframe attributes; Application/Storage shows stored data in the current context.
4. **Check the resource owner's side.** Does the API response have valid CORS? Does the child document forbid embedding via `frame-ancestors`? Does the image have CORS if pixels need to be read?
5. **Separate browser policies from business permissions.** A `401`/`403` response from an API may be an authentication/authorization rejection; a CORS error is a separate layer and can sometimes mask the server's error payload.
6. **Choose the appropriate exchange mechanism.** Use `postMessage` for cross-origin documents, CORS for scripts reading cross-origin APIs, or a proxy/backend when architecture demands it—with full permission checks and data protection.

Do not "fix" issues by removing `HttpOnly`, reflecting every origin in CORS, using `mode: "no-cors"` expecting to read the body, or merging every feature under a single origin without considering the impact if XSS occurs.

## 12. Design problem: dashboard and partner iframe

An application has a dashboard at `https://portal.example.com`, an API at `https://api.example.com`, and a partner reporting iframe at `https://reports.partner.example`. The dashboard needs to display the user's name and summary score, while the iframe only needs the current report ID.

**Design aligned with data read boundaries:**

- The API requires authentication, checks permissions for each report, and only allows CORS from frontend origins that genuinely need it. The API being same-site with the dashboard does not make their origins identical.
- The dashboard only passes **the authorized report ID** to the iframe via `postMessage` with a specific `targetOrigin`; the iframe authenticates permissions with its own server and does not receive the dashboard's full session information.
- The dashboard verifies `event.origin`, `event.source`, and message format when receiving replies; data is rendered into `textContent`, never using `innerHTML` with untrusted strings.
- The dashboard's session cookies have appropriate `Secure`, `HttpOnly`, and `SameSite`; the server still has CSRF protection for state-changing actions.
- The page sets CSP to restrict script sources and allowed iframe sources; to prevent others from embedding the dashboard, the server uses `frame-ancestors`. Consider `iframe sandbox` for partner content, granting only minimal permissions.

If the partner needs additional data, **expanding the controlled sharing contract** is the proper design approach; you should not expose the entire DOM, storage, or API just to make widget integration easier.

## 13. Summary and self-check questions

**Data read isolation** is an accurate way to view the Same-Origin Policy: browsers allow the web to interact with and embed cross-origin resources in designed scenarios while maintaining data-read restrictions across origins. These boundaries appear in the DOM, HTTP responses, cookies/storage, and media content, with mechanisms for intentional sharing such as CORS or `postMessage`.

Test your reasoning:

1. Why can `http://localhost:8000` and `http://localhost:8001` be cross-origin yet still share cookies?
2. If a cross-origin request returns HTTP 200 in Network but `fetch` throws an error, what should you check first?
3. Why does `fetch(..., { mode: "no-cors" })` not help JavaScript read JSON from a cross-origin API?
4. Why does `<img>` display normally while `canvas.toDataURL()` can throw a `SecurityError`?
5. Why are CSP/Trusted Types and CSRF protection still necessary even when the browser enforces SOP properly?

Being able to answer these questions will help you pinpoint **which data boundary is being crossed**, choose the appropriate defense mechanism, and verify behavior in a real browser before deploying a web application into production.
