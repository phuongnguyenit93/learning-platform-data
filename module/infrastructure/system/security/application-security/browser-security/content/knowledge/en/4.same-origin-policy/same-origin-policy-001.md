# Same-Origin Policy

## 1. What problem does the Same-Origin Policy solve?

The **Same-Origin Policy (SOP)** is a set of security rules enforced by browsers to restrict documents and JavaScript code from one **origin** from directly accessing data belonging to **another origin**. Its core goal is to prevent untrusted web pages from reading sensitive data that the browser is displaying or has received from another application.

Suppose a user is logged into `https://bank.example` and later opens `https://untrusted.example`. The second page can run JavaScript in its tab. Without SOP, this script could attempt to read the DOM of the bank page, responses from the account API, or data stored in the browser, regardless of the two pages being managed by two different entities. SOP establishes a boundary so that such read operations cannot be performed simply because they run on the same computer.

However, **SOP does not mean "blocking every connection to other websites"**. The web needs to allow hyperlinks, image loading, form submissions, resource embedding, and connections across multiple systems. Some cross-origin requests are still sent; the restriction usually lies in **JavaScript's ability to read the result** or access browser interfaces afterward.

In the `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` module, SOP is the foundation for understanding CORS, cookie boundaries, iframe isolation, and why defenses against XSS, CSRF, and clickjacking must work together. This lesson focuses on accurately distinguishing: **who is running the code, which origin a resource belongs to, what actions the browser allows, and what the server must still check**.

### Learning outcomes

After this lesson, learners will be able to:

1. Compute the origin of a URL, and distinguish origin from site, host, domain, and path.
2. Predict access permissions for the DOM, `fetch`, storage, cookies, and iframes when two documents are same-origin or cross-origin.
3. Explain why an HTTP request reaches the server yet JavaScript still receives a CORS/SOP error.
4. Distinguish legitimate cross-origin communication mechanisms (`postMessage`, CORS) from dangerous bypass patterns.
5. Verify hypotheses using Network, Console, Application/Storage, and a repeatable experiment.

## 2. How is an origin determined?

For standard HTTP(S) URLs, an **origin** is defined by the tuple:

```text
origin = (scheme, host, port)
```

- **Scheme**: the protocol, such as `http` or `https`.
- **Host**: the hostname, such as `app.example.com`.
- **Port**: the network port, such as `443` or `8080`. When omitted, HTTP and HTTPS have default ports of 80 and 443, respectively.

Two URLs are *same-origin* only when all three corresponding components match. The path (`/profile`), query string (`?id=1`), and fragment (`#section`) do **not** participate in origin comparison.

Using `https://app.example.com/dashboard` as a reference:

| URL compared | Same origin? | Explanation |
| --- | --- | --- |
| `https://app.example.com/settings` | Yes | Only the path differs |
| `https://app.example.com/settings?tab=2` | Yes | Only the path/query differs |
| `https://app.example.com:443/settings` | Yes | `443` is the default port for HTTPS |
| `https://app.example.com:8443/settings` | No | Different port |
| `http://app.example.com/dashboard` | No | Different scheme |
| `https://api.example.com/dashboard` | No | Different host |
| `https://example.com/dashboard` | No | Different host, even though they share part of the domain name |

**Do not use "sharing the same nominal root domain" to conclude same-origin.** `app.example.com` and `api.example.com` are two different origins.

### Origin differs from site

In cookie security, the concept of **site** is usually defined by *schemeful site*: scheme plus registrable domain (based on the Public Suffix List). For example, `https://app.example.com` and `https://api.example.com` are **cross-origin but usually same-site**. Meanwhile, `http://app.example.com` and `https://app.example.com` differ in scheme, so they are considered cross-site in the schemeful same-site model.

| Relationship | Common mechanism | Question to ask |
| --- | --- | --- |
| Same-origin / cross-origin | SOP, CORS, Web Storage, many DOM APIs | Is JavaScript allowed to read data from another origin? |
| Same-site / cross-site | `SameSite` cookies, some Fetch Metadata signals | Will cookies be sent in this context? |
| Cookie scope | `Domain`, `Path`, `Secure`, `HttpOnly` | Which cookies match the target URL and browser context? |

For `localhost`, IP addresses, certain special-use domains, and non-HTTP(S) URLs, separate rules apply; do not infer site by manually slicing the last two parts of a hostname. When evaluating in practice, record the exact URL and origin the browser actually uses.

## 3. Visualizing security boundaries in the browser

```mermaid
flowchart LR
    U["Logged-in user"] --> B["Browser"]
    B --> A["Document A<br/>https://app.example.com"]
    B --> X["Document X<br/>https://untrusted.example"]
    A -->|"Same origin"| D["DOM / Web Storage of A"]
    X -.->|"SOP blocks direct reading"| D
    X -->|"Some requests are still sent"| S["Server app.example.com"]
    A -->|"fetch / XHR"| S
    S -->|"CORS controls cross-origin read access"| X
```

The diagram intentionally distinguishes two steps:

1. **Is the request sent to the server?** This depends on the request type, how it is initiated, CSP, preflight, cookie policy, and other browser restrictions.
2. **Is JavaScript code allowed to read the returned content?** For cross-origin `fetch`/`XMLHttpRequest`, SOP restricts read access by default; the server can conditionally delegate it via **CORS**.

For example, just because a malicious page cannot read an account JSON response does not mean it cannot trigger a request to the API. This is why **CSRF must be defended on the server side** if an endpoint relies on automatically sent credentials.

## 4. What types of access does SOP protect?

There is no single SOP check applied identically to every API. Each group of resources and interfaces has specific rules.

### 4.1. DOM and windows/iframes

A same-origin iframe usually allows the parent page to access the child document's DOM:

```html
<iframe id="same" src="/embedded.html"></iframe>
```

```js
const frame = document.querySelector("#same");
frame.addEventListener("load", () => {
  console.log(frame.contentWindow.document.title);
});
```

If `src` is changed to `https://other.example/page`, reading `frame.contentWindow.document` or elements inside it is usually blocked by the browser with a security error:

```js
const frame = document.querySelector("#external");
try {
  console.log(frame.contentWindow.document.body.textContent);
} catch (error) {
  console.error(error.name); // Usually "SecurityError"
}
```

JavaScript on page A also cannot freely read the DOM of a popup from origin B via `window.open`. Even so, two cross-origin windows are not completely disconnected: a limited set of operations on `Window`/`Location` objects may still be allowed, such as exchanging messages via `postMessage` or navigating under conditions permitted by the browser. **Holding a reference to another window does not mean you can read the document inside that window.**

### 4.2. `fetch` and `XMLHttpRequest`

Suppose JavaScript runs at `https://app.example.com`:

```js
// Same origin: usually able to read the response if other conditions are met.
const profile = await fetch("/api/profile");
console.log(await profile.json());

// Cross-origin: the browser applies CORS rules to decide read access.
const external = await fetch("https://api.example.com/profile");
console.log(await external.json());
```

The second call is **not automatically allowed to be read** just because the API returns HTTP 200. If the server does not send appropriate CORS headers, `fetch` can reject with a `TypeError`, and the Console typically logs a CORS policy error. Network may still record that the HTTP request was sent and the response arrived at the browser.

Switching to `mode: "no-cors"` is not a way to bypass controls. When a request is valid under this mode, JavaScript receives an **opaque response**, unable to read status/body/headers like a normal response:

```js
const result = await fetch("https://api.example.com/public-data", {
  mode: "no-cors"
});
console.log(result.type); // "opaque" in the cross-origin no-cors case
// Cannot use result.json() to read hidden JSON data.
```

Note: `no-cors` also restricts the methods and headers that JavaScript is allowed to set.

### 4.3. Web Storage and browser-side data interfaces

Mechanisms such as `localStorage` and IndexedDB are isolated by **origin**, and may also undergo additional *storage partitioning* in modern contexts. A page at `https://sub.example.com` cannot arbitrarily open `localStorage` of `https://example.com`, even though both pages may be same-site.

```js
// Running at https://app.example.com
localStorage.setItem("ui-theme", "dark");
console.log(localStorage.getItem("ui-theme")); // "dark"

// Running at https://api.example.com:
// localStorage.getItem("ui-theme") belongs to a different storage space.
```

**Cookies do not use the exact same scoping model as Web Storage.** Cookies have `Domain`, `Path`, `Secure`, `SameSite`, and `HttpOnly` attributes and their own request-sending rules. A cookie set with `Domain=example.com` may be sent to multiple matching subdomains even though those subdomains are **cross-origin**. Therefore, SOP does not replace a secure cookie strategy.

### 4.4. Resource loading, rendering, and readability

The web allows certain forms of cross-origin resource **embedding**:

| Action from page A to origin B | Typical behavior | Security point to remember |
| --- | --- | --- |
| `<img src="...">` | Can load and display the image | Pixels cannot be read via canvas by default |
| `<script src="...">` (classic script) | Can load the script and execute it in page A's context | Loading a script from an untrusted source into page A grants extensive execution privileges; CSP/SRI can help control this |
| `<link rel="stylesheet" href="...">` | Can apply the stylesheet | JavaScript may be restricted from reading cross-origin CSS rules |
| `<iframe src="...">` | Can display another page | SOP restricts DOM reading; `frame-ancestors` or X-Frame-Options on the target page can block embedding |
| `<form action="...">` | Can send requests to another origin | SOP does not prevent CSRF on its own |
| `fetch("...")` | Can send requests depending on conditions | Reading the response must satisfy CORS policy |

Each resource type may also be affected by CSP, MIME type, CORP, COEP, CORS, and other browser policies. The table above describes **common behavior**, not a guarantee that every request will succeed.

A very important example is a **"tainted" canvas**. An image from origin B can be displayed on page A, but if the image is not loaded via CORS properly, the browser usually prevents JavaScript at A from extracting pixels after drawing the image onto a canvas:

```js
const image = new Image();
image.onload = () => {
  const canvas = document.createElement("canvas");
  canvas.width = image.naturalWidth;
  canvas.height = image.naturalHeight;
  const context = canvas.getContext("2d");
  context.drawImage(image, 0, 0);

  try {
    console.log(canvas.toDataURL());
  } catch (error) {
    console.error(error.name); // SecurityError if the canvas is tainted
  }
};
image.src = "https://images.other.example/photo.png";
```

To legitimately read pixels from a cross-origin image, configure `image.crossOrigin` appropriately **before assigning `src`**, and the image server must return CORS headers accepting the page's origin; this cannot be fixed afterward by changing the canvas reading API.

## 5. Exceptions and special origins

The `(scheme, host, port)` definition is the most useful model for HTTP(S), but not every document has an origin in this form.

| Document source | Origin characteristics to note |
| --- | --- |
| `https://example.com/page` | Standard HTTP(S) origin |
| `about:blank` | In many cases inherits the origin of the context that created/navigated to it |
| `iframe srcdoc` | Usually inherits the parent page's origin when no sandbox alters it |
| `data:` | Usually assigned a distinct **opaque origin**, not treated as the origin of the page that created the URL |
| `blob:` | Usually tied to the origin of the environment that created the blob URL; has specific rules |
| `file:` | Origin handling may depend on the browser; do not use as a basis to accurately verify SOP |
| `iframe sandbox` without `allow-same-origin` | The document inside the sandbox is treated with an **opaque origin** |

An **opaque origin** is not equivalent to a hostname or normal HTTP(S) tuple; when serialized in certain headers/messages, the origin may appear as the string `null`. You should not trust `Origin: null` as a specific safe origin when designing a CORS allowlist.

For learning environments, prefer running applications over HTTP(S) on `localhost` rather than opening HTML files directly via `file://`.

### Do not use `document.domain` to "merge" two subdomains

Previously, some applications used `document.domain` to relax same-origin checks for DOM interaction between subdomains. This mechanism is **deprecated**, introduces additional risks, and does not apply uniformly to many modern APIs such as `localStorage` or `fetch`. Do not build new applications relying on this approach. Use `postMessage` for cross-window communication and controlled CORS for APIs.

## 6. When does CORS allow reading cross-origin responses?

SOP establishes a default restriction on read access; **Cross-Origin Resource Sharing (CORS)** is the protocol that allows a server to declare which origins the browser permits to read responses under appropriate conditions.

For example, a frontend at `https://app.example.com` calls an API at `https://api.example.com`:

```http
GET /profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
```

The API may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin

{"name":"An"}
```

Only when the request satisfies CORS rules is JavaScript at `app.example.com` allowed to read the JSON content. If the API varies its CORS response by `Origin`, `Vary: Origin` helps caches serve the correct response variant.

For cross-origin requests using credentials, both sides must be checked together:

```js
fetch("https://api.example.com/profile", {
  credentials: "include"
});
```

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

**Do not use `Access-Control-Allow-Origin: *` to let JavaScript read credentialed CORS responses.** Browsers reject combining the wildcard with credentials. Even with `credentials: "include"`, cookies remain subject to `SameSite`, `Secure`, `Domain`, `Path`, third-party cookie policies, and the request context.

### Preflight does not apply to every cross-origin request

For certain requests whose method/headers do not meet CORS-safelisted conditions, the browser may send an `OPTIONS` **preflight** before sending the main request:

```http
OPTIONS /profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type
```

The server only accepts if its policy matches, for example:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: PATCH
Access-Control-Allow-Headers: content-type
Vary: Origin
```

If preflight fails, the browser usually **does not send the main request**. A simple `GET` request or a traditional form submission can go over the network without a preflight. Therefore, you must check **whether the main request is present or absent** in Network to accurately describe what happened.

> **Responsibility boundary:** CORS partially determines JavaScript's read access to a response in the browser. CORS does not authenticate users, does not authorize actions, and does not protect APIs from HTTP clients outside the browser. The server must enforce business checks, authentication, and authorization on its own.

## 7. Valid data exchange between two cross-origin windows

For a parent page at `https://app.example.com` and an iframe at `https://help.example.net` to exchange messages, use **`window.postMessage`**.

Parent page:

```js
const iframe = document.querySelector("#help");
const expectedOrigin = "https://help.example.net";

window.addEventListener("message", (event) => {
  if (event.origin !== expectedOrigin) return;
  if (event.source !== iframe.contentWindow) return;
  if (!event.data || event.data.type !== "HELP_READY") return;

  console.log("Help iframe is ready");
});

// Once the iframe has loaded, send to the exact target origin:
iframe.addEventListener("load", () => {
  iframe.contentWindow.postMessage(
    { type: "SET_THEME", value: "dark" },
    expectedOrigin
  );
});
```

Iframe side:

```js
const allowedParent = "https://app.example.com";

window.addEventListener("message", (event) => {
  if (event.origin !== allowedParent) return;
  if (!event.data || event.data.type !== "SET_THEME") return;
  if (!["dark", "light"].includes(event.data.value)) return;

  document.documentElement.dataset.theme = event.data.value;
});

window.parent.postMessage({ type: "HELP_READY" }, allowedParent);
```

**Three checks to remember:** (1) validate `event.origin` against an exact allowlist, (2) whenever possible, verify `event.source` is the expected window, (3) validate the structure and values of `event.data` as untrusted input. The sender should specify a concrete `targetOrigin`, rather than `*`, if sensitive data is involved.

`postMessage` creates a well-defined communication channel **without granting arbitrary DOM read access**. If the iframe also has `sandbox`, design permissions and origins appropriately; some sandboxes lacking `allow-same-origin` give the document an opaque origin, affecting origin identification during communication.

## 8. Hands-on: observing SOP with two different-port origins

This experiment uses Node.js's built-in `node:http` module and requires no external libraries. Create a **`sop-lab.js` file in your own test directory** with the following content:

```js
const http = require("node:http");

const htmlA = `<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>Origin A</title>
<h1>Page A: http://localhost:3000</h1>
<p>Open Console and Network to inspect the results.</p>
<iframe id="foreign" src="http://localhost:4000/frame"></iframe>
<button id="read-frame">Read iframe B DOM</button>
<script>
  fetch("http://localhost:4000/data")
    .then(r => r.json())
    .then(data => console.log("No CORS - data:", data))
    .catch(err => console.log("No CORS - read blocked:", err.name));

  fetch("http://localhost:4000/cors")
    .then(r => r.json())
    .then(data => console.log("With CORS - data:", data))
    .catch(err => console.error("With CORS - error:", err));

  document.querySelector("#read-frame").onclick = () => {
    try {
      console.log(document.querySelector("#foreign")
        .contentWindow.document.body.textContent);
    } catch (err) {
      console.log("Cannot read iframe:", err.name);
    }
  };

  window.addEventListener("message", event => {
    if (event.origin !== "http://localhost:4000") return;
    if (event.source !== document.querySelector("#foreign").contentWindow) return;
    if (event.data && event.data.type === "READY") {
      console.log("postMessage from B:", event.data.type);
    }
  });
</script>
</html>`;

http.createServer((_req, res) => {
  res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
  res.end(htmlA);
}).listen(3000, "localhost", () => {
  console.log("Page A: http://localhost:3000");
});

http.createServer((req, res) => {
  if (req.url === "/data" || req.url === "/cors") {
    const headers = { "Content-Type": "application/json; charset=utf-8" };
    if (req.url === "/cors") {
      headers["Access-Control-Allow-Origin"] = "http://localhost:3000";
      headers["Vary"] = "Origin";
    }
    res.writeHead(200, headers);
    res.end(JSON.stringify({ from: "origin B", path: req.url }));
    return;
  }

  res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
  res.end(`<!doctype html>
<meta charset="utf-8">
<h2>Iframe at http://localhost:4000</h2>
<script>
  window.parent.postMessage(
    { type: "READY" },
    "http://localhost:3000"
  );
</script>`);
}).listen(4000, "localhost", () => {
  console.log("Page/API B: http://localhost:4000");
});
```

Start it:

```bash
node sop-lab.js
```

Visit `http://localhost:3000`; open DevTools → **Network** and **Console**. If your environment has differences in how `localhost` resolves between IPv4/IPv6, use a consistent hostname for both origins; never mix `localhost` and `127.0.0.1` when verifying *port-only differences*.

### Observation matrix

| Test | Prediction | Evidence to collect |
| --- | --- | --- |
| `fetch("http://localhost:4000/data")` | The request may go through and the API returns JSON, but JS cannot read the response due to missing CORS headers | Network shows `GET /data`; Console shows CORS error and `catch` |
| `fetch("http://localhost:4000/cors")` | JS reads the JSON because the response grants permission to origin A | `Access-Control-Allow-Origin` on response; Console displays the data |
| Click button to read iframe B DOM | Accessing `contentWindow.document` is blocked by SOP | Console shows `SecurityError` or corresponding access error |
| iframe B calls `postMessage` | A receives the valid message after checking origin and source | Console logs `postMessage from B: READY` |
| Change allowed origin in CORS to a mismatched value | The request may still return 200, but JS cannot read the response | Compare Network and Console |

**Post-experiment questions:**

1. Why does `/data` return a response yet JavaScript execution enters `catch`?
2. If both servers use the same hostname but different ports, what is their origin relationship? Is their site relationship necessarily the same?
3. What happens if server B allows CORS for origin A, yet the endpoint still does not authenticate users?
4. Why can iframe B send a message while A still cannot directly read B's `document.body`?
5. When a request does not appear in Network, what additional causes should be checked: CSP, preflight, mixed content, URL errors, extensions, or network errors?

This experiment uses HTTP localhost to demonstrate SOP. It **does not** fully model `Secure` cookie policies, third-party cookie edge cases, or production HTTPS configurations.

## 9. Which attacks does SOP not protect against?

SOP is useful, but it does not create an absolute safe zone. It must be combined with other measures by risk type:

| Scenario | Why is SOP not enough? | Appropriate defense layer |
| --- | --- | --- |
| **XSS within the application's own origin** | Malicious script runs *inside the trusted origin*, so it can read the DOM and call APIs with that page's privileges | Safe rendering, contextual encoding, sanitization, CSP, Trusted Types when supported |
| **CSRF on cookie-authenticated endpoints** | Browsers can send cross-origin requests without the initiating script needing to read the response | Server-side CSRF tokens, appropriate `SameSite`, `Origin`/Fetch Metadata checks, authentication and authorization |
| **Clickjacking** | SOP does not prevent another page from displaying the application in an iframe on its own | `Content-Security-Policy: frame-ancestors ...`, consider `X-Frame-Options` |
| **APIs called directly outside a browser** | CORS is not a mechanism that blocks curl or other HTTP clients | Proper authentication, authorization, input validation, and rate limiting |
| **Loading third-party scripts into a trusted page** | Classic scripts loaded via `<script src>` can execute with the embedding page's privileges | Dependency control, CSP, Subresource Integrity (SRI) when applicable |
| **Side-channel leaks and indirect observation** | SOP generally blocks direct reads but does not eliminate all state/timing signals | Minimize information exposure, cache controls, proper resource isolation, evaluate XS-Leaks |

### Distinguishing four commonly confused policies

- **SOP:** restricts direct cross-origin data access and reading by default.
- **CORS:** server allows JavaScript on another origin to read HTTP responses under specified conditions.
- **CSP:** restricts script/resource sources and certain document behaviors; can prevent requests or execution even when origin checks pose no issue.
- **CORP/COEP/COOP:** policies governing resource loading, embedding, and browsing context isolation; used when stricter constraints on cross-origin interactions are needed.

**Do not confuse SOP with `SameSite` cookies:** `SameSite` focuses on whether cookies accompany a request based on site context, not on granting DOM/response read access.

## 10. Real-world application scenario

Suppose a development team manages three services:

- `https://app.example.com`: frontend application.
- `https://api.example.com`: API using session cookies to fetch and update profiles.
- `https://help.example.net`: help documentation to be embedded in an iframe.

A sound design based on origin boundaries:

**Step 1 — Determine permissions:** `app.example.com` and `api.example.com` are cross-origin, so `fetch` requests from the app to the API must have CORS if JavaScript needs to read responses. The two subdomains may be same-site, but that does not bypass SOP.

**Step 2 — Grant response read access:** The API only returns `Access-Control-Allow-Origin` for genuinely trusted frontends. If requests use credentials, CORS configuration must satisfy the corresponding rules. In particular, the API must still authenticate and authorize every action.

**Step 3 — Protect state changes:** Add CSRF token checks for email-change actions, check `Origin`, and optionally appropriate Fetch Metadata. Do not rely on an unfamiliar page being unable to read the response, because write operations can still occur.

**Step 4 — Help iframe communication:** Do not attempt to directly access the DOM of `help.example.net`. Verify `event.origin`, `event.source`, and payloads in `postMessage`. The help page decides who may embed it via framing policies when needed.

**Step 5 — Restrict untrusted code:** The application page renders data using safe DOM APIs, deploys CSP, and considers Trusted Types. An XSS script running in `app.example.com` can wield extensive privileges regardless of SOP blocking external origins.

**Step 6 — Verify:** Maintain a matrix of successful requests, requests denied read access, actions rejected by the server, and allowed/blocked iframes. Document clearly which layer produces each outcome.

## 11. Checklist and self-assessment questions

### Checklist when analyzing bugs or designing new features

1. **Record the actual URLs and origins** of the initiating page, target resource, and every iframe/popup.
2. **Classify the operation**: navigation, form, `fetch`, XHR, script, image, iframe, DOM access, storage, or `postMessage`.
3. **Separate request sending capability from response read permission**. Check Network first, Console second.
4. If it is a cross-origin `fetch`, **inspect the request `Origin`, preflight (if any), response `Access-Control-Allow-*`**, and `Vary`.
5. If data involves cookies, **separately analyze** `Domain`, `Path`, `SameSite`, `Secure`, `HttpOnly`, credentials mode, and browser policies.
6. If communicating between iframes/popups, **use `postMessage` and verify origin/source/payload**.
7. If an action changes state, **enforce server-side authentication, authorization, and CSRF checks**.
8. Check CSP, framing policies, sandbox, and isolation headers when they may affect observed behavior.

### Quick self-check

**Q1.** Are `https://shop.example.com:443/cart` and `https://shop.example.com/account` the same origin?  
**Answer:** Yes, because HTTPS defaults to port 443, and only the path differs.

**Q2.** Are `https://shop.example.com` and `https://api.example.com` cross-origin or cross-site?  
**Answer:** Cross-origin; usually same-site when considering the schemeful site of the registrable domain `example.com`.

**Q3.** Does a `fetch` request blocked by CORS prove the server never received the request?  
**Answer:** No. A simple request may have already been sent and returned a response; a failed preflight case can block the main request. You must check Network.

**Q4.** Does adding `mode: "no-cors"` let you read JSON data from a cross-origin API?  
**Answer:** No. An opaque cross-origin response does not allow JavaScript to read the body.

**Q5.** Is relying on SOP sufficient to prevent CSRF?  
**Answer:** No. Intent must be validated on the server, because CSRF does not necessarily require reading the response.

**Q6.** How can a cross-origin iframe signal a "ready" state to its parent page?  
**Answer:** Use `postMessage` with a specific `targetOrigin`; the receiver validates `event.origin`, the sender source, and the data structure.

### Takeaway

**The Same-Origin Policy is a boundary restricting access between cross-origin web contexts, especially for directly reading the DOM, stored data, and responses.** It is not a firewall blocking every HTTP request. Mastering this boundary helps you design CORS properly, analyze cookies and CSRF accurately, understand iframe limitations, and place XSS, CSP, Trusted Types, and security headers in their right roles to protect web applications.
