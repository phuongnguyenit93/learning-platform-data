# Origin Changes During Redirects

**Chapter:** Origin  
**Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — browser application security, origin, cookies, Same-Origin Policy (SOP), CORS, and isolation mechanisms.

When the browser visits `https://app.example.com/start` and receives HTTP `302 Location: https://login.example.net/sign-in`, **the final URL has a different origin from the initial URL**. However, the statement "origin changes on redirect" must be applied to the exact subject: *the new document's origin* can change after navigation; *the origin of JavaScript calling `fetch`* remains the origin of the document hosting the script; and *the origin of the endpoint at the end of the chain* is a property of the accessed URL. Confusing these three ideas leads to CORS errors, granting wrong permissions to iframes, unexpected cookie transmission, and open redirect vulnerabilities.

This lesson progresses from the URL model to practical observation in DevTools, then applies those concepts to designing defenses for XSS, CSRF, clickjacking, and login flows.

## 1. Objectives and Running Example

After this lesson, you will be able to:

1. Compute the origin of each URL in an HTTP redirect chain and explain when the origin of the **active document** actually changes.
2. Distinguish HTTP navigation, iframe navigation, `fetch`/XHR, and resource loading when the final destination is cross-origin.
3. Predict how SOP, CORS, cookies, `Origin`/`Referer`, and response read permissions are affected.
4. Identify risks of open redirects, insecure HTTP downgrades, and credential leakage.
5. Verify behavior using Network/Console tools instead of guessing from the initial URL.

The running example uses three endpoints:

- `https://app.example.com`: application hosting the JavaScript code.
- `https://auth.example.net`: login service.
- `https://api.example.com`: API used by the application.

**Scenario A — navigation:** a user opens `https://app.example.com/login`, and the server returns `302` to `https://auth.example.net/sign-in`. The browser loads and activates a **new document** at the login service's origin.

**Scenario B — fetch:** a script running on `https://app.example.com` calls `fetch("/profile")`; the server returns `302` to `https://api.example.com/me`. The script still belongs to `https://app.example.com`. To read the target API's data, the outcome must satisfy Fetch/CORS conditions and credential policies.

## 2. Foundations Review: Origin Is the Scheme + Host + Port Tuple

For HTTP(S) URLs, a standard origin is defined by:

```text
origin = (scheme, hostname, port)
```

Path, query, and fragment **are not part of the origin**. The default port for HTTPS is 443, and for HTTP is 80.

| URL | Origin | Compared to `https://app.example.com` |
| --- | --- | --- |
| `https://app.example.com/a` | `https://app.example.com` | Same origin |
| `https://app.example.com:443/b?x=1` | `https://app.example.com` | Same origin |
| `https://app.example.com:8443/a` | `https://app.example.com:8443` | Different port |
| `http://app.example.com/a` | `http://app.example.com` | Different scheme |
| `https://api.example.com/a` | `https://api.example.com` | Different hostname |
| `https://auth.example.net/a` | `https://auth.example.net` | Different hostname and site |

**Origin differs from site:** `https://app.example.com` and `https://api.example.com` are typically **cross-origin yet same-site** under *schemeful site* calculation based on scheme and registrable domain. CORS generally checks origin; `SameSite` cookies check site relationship. Port does not make a URL a different site.

Cases like `data:`, sandboxed documents, or certain special documents can have an **opaque origin**. This lesson uses HTTP(S) to explain the common rules, noting exceptions where needed.

## 3. What Does an HTTP Redirect Actually Do?

The server responds with a redirect status code (typically in the 3xx range) along with a `Location` header:

```http
GET /login HTTP/1.1
Host: app.example.com

HTTP/1.1 302 Found
Location: https://auth.example.net/sign-in
Cache-Control: no-store
```

The browser decides whether to follow the redirect based on request type, redirect mode, CORS, and applicable security policies. If permitted, it sends a request to the new URL. A chain can have multiple hops:

```mermaid
flowchart LR
  A["GET app.example.com/login<br/>Origin A"] -->|"302 Location"| B["auth.example.net/authorize<br/>Origin B"]
  B -->|"303 Location"| C["app.example.com/callback<br/>Origin A"]
  C -->|"200 HTML"| D["Final Document<br/>Origin A"]
```

In this example, the request **passed through** Origin B, yet the final document loaded at Origin A. Therefore, **"whether the redirect chain crossed another origin"** and **"whether the final document differs in origin from the initial document"** are two separate questions.

### 3.1. Step-by-Step Resolution

Upon receiving `Location`, the browser resolves it relative to the URL of the **current step's response**; `Location` can be an absolute or relative URL.

| Current URL | `Location` | Next URL | Does Origin Change? |
| --- | --- | --- | --- |
| `https://app.example.com/start` | `/home` | `https://app.example.com/home` | No |
| `https://app.example.com/start` | `../login` | `https://app.example.com/login` | No |
| `https://app.example.com/start` | `https://api.example.com/data` | `https://api.example.com/data` | Yes |
| `https://app.example.com/start` | `//auth.example.net/login` | `https://auth.example.net/login` | Yes |
| `http://app.example.com/a` | `https://app.example.com/a` | `https://app.example.com/a` | Yes: scheme |
| `https://app.example.com/start` | `https://app.example.com:8443/x` | `https://app.example.com:8443/x` | Yes: port |

Not every 3xx means the browser moves to a new URL. For instance, `304 Not Modified` handles caching rather than redirecting to `Location`. Common navigation redirect flows use `301`, `302`, `303`, `307`, and `308`.

### 3.2. Redirect Status Codes Affect Both HTTP Method and Request Body

| Status | Typical Purpose | Impact on Method |
| --- | --- | --- |
| `301 Moved Permanently` | Permanent address move | For POST, browsers may rewrite to GET for web compatibility |
| `302 Found` | Temporary redirect | For POST, browsers typically rewrite to GET |
| `303 See Other` | After an action, go to a resource to view the result | Switches to GET (except HEAD) |
| `307 Temporary Redirect` | Temporary redirect preserving method | **Preserves method and body** |
| `308 Permanent Redirect` | Permanent redirect preserving method | **Preserves method and body** |

Easy-to-miss risk: a POST request containing sensitive data can **preserve its body** when following a `307/308` to another origin if that redirect/request is permitted. Do not design an endpoint that accepts credentials and arbitrarily redirects the body to a user-controlled URL. For the POST/Redirect/GET pattern, intentionally choose `303` where appropriate.

## 4. Three Types of "Origin" That Must Be Kept Separate

| Subject | What Happens When a Redirect Chain Goes from Origin A to B |
| --- | --- |
| **Top-level document** navigating | If a document at B is eventually loaded and activated, the new document has Origin B; the old document at A does not "turn into" B |
| **Document inside an iframe** | Only the iframe's document changes to match the final URL; the parent document retains its own origin |
| **Script calling `fetch`** | JavaScript continues executing inside Document A; the request/response target URL may transition to B |
| **Loaded subresources** (images, CSS, scripts) | The response URL may be at B; resource usage privileges depend on resource type and loading policy, with no blanket rule that the code "runs with Origin B" |
| **HTTP `Origin` request header** | Reflects the source context and Fetch rules; not simply equal to the target URL's origin or the `Location` URL's origin |

### 4.1. Top-Level Navigation: The New Document Gets the Final Target Origin

Before the redirect:

```javascript
// JavaScript executing in page https://app.example.com.
console.log(window.location.origin);
// "https://app.example.com"

window.location.assign("/login");
```

If `/login` returns `302` to `https://auth.example.net/sign-in` and the target page loads successfully, then **the new login page's script** sees:

```javascript
// Running in the new document of https://auth.example.net.
console.log(window.location.origin);
// "https://auth.example.net"
```

JavaScript from the old page **is not elevated to Origin B**. Navigation generally ends the old document's lifecycle and creates/activates a new document; exceptions like history traversal or BFCache do not change the principle that access permissions depend on the active document.

**SOP after navigation:** code on B cannot automatically read A's `localStorage` or A's live DOM. If the browser still holds windows with references to each other, interactions between them are also governed by SOP and opener-restriction mechanisms.

### 4.2. Iframe Redirect: Parent Page Does Not Change Origin

```html
<!-- Running at https://app.example.com -->
<iframe
  id="loginFrame"
  src="https://app.example.com/start-login"
  title="Login">
</iframe>
```

Suppose `/start-login` returns `302` to `https://auth.example.net/sign-in`:

- The parent page remains at origin `https://app.example.com`.
- The iframe holds the final document at origin `https://auth.example.net`.
- Parent code cannot read `iframe.contentWindow.document.body` of Document B due to SOP.
- The `iframe.src` attribute value in HTML may still show the **initial** URL. Do not rely on that attribute to conclude the child document's final URL.
- To exchange state, both sides use `postMessage` with a specific `targetOrigin` and validate `event.origin`, `event.source`, and data types.

**Note on sandboxing:** if an iframe has `sandbox` **without** `allow-same-origin`, the final document can receive an *opaque origin* even if the final displayed URL is normal HTTPS. In that case, `event.origin` on messages from the iframe may be `"null"`. Do not infer a sandboxed document's origin solely from the redirected URL.

### 4.3. Fetch: Endpoint Changes Origin, JS Still Belongs to Initial Origin

Code in Page A:

```javascript
async function loadProfile() {
  try {
    const response = await fetch("/profile", {
      redirect: "follow" // Default value.
    });

    console.log(response.url);        // Final response URL, if permitted to read.
    console.log(response.redirected); // true if Fetch followed a redirect.
    console.log(await response.json());
  } catch (error) {
    console.error("Failed to read response:", error);
  }
}
```

The server at A may return:

```http
HTTP/1.1 302 Found
Location: https://api.example.com/me
```

If the redirect is followed and the final response satisfies CORS/Fetch conditions, JavaScript at A can read the data, and `response.url` reflects the final URL; **`window.location.origin` remains `https://app.example.com`**. If CORS does not allow it, `fetch` in normal mode fails on the JavaScript side. JavaScript failing to read the response **does not mean the request was never sent**.

`fetch` options to remember:

| Option | Meaning in a Redirect Chain |
| --- | --- |
| `redirect: "follow"` | Automatically follows permitted redirects; this is the default |
| `redirect: "error"` | Rejects with an error if a redirect is encountered; suitable when the app must not switch targets |
| `redirect: "manual"` | Browser may return `opaqueredirect` instead of exposing redirect details to JS; not a way to arbitrarily read `Location` |
| `mode: "cors"` | Allows attempting cross-origin requests, though JS response reading still requires CORS conditions |
| `mode: "same-origin"` | Restricts requests to same-origin; redirects to another origin are not allowed to proceed under this mode |
| `credentials: "include"` | Allows sending credentials per cookie/browser rules and requires CORS responses with appropriate credentials handling for JS to read |

The `redirect: "manual"` option does not turn the browser into an HTTP client without SOP. With `opaqueredirect`, JS cannot extract status/`Location` as if directly reading a standard 302 response. When an application **does not want** to automatically send data to an unexpected URL, actively validate target URLs or use `redirect: "error"`, instead of only checking `response.redirected` **after** the redirect has already happened.

## 5. CORS in Cross-Origin Redirect Chains

CORS answers: **Is JavaScript in Origin A allowed to read the response from Origin B?** CORS does not change the script's origin, does not open iframe DOM read access, and does not replace server authentication.

Suppose:

```text
Page running JS:         https://app.example.com
GET /download ─302──▶   https://cdn.example.net/file.json
Final response:          200 OK
```

For a CORS `fetch` following the redirect successfully, the final response needs an appropriate policy, for example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin

{"ok":true}
```

If JS sends cross-origin cookies via `credentials: "include"` and qualifying cookies are sent, the response must also satisfy CORS credentials policies, such as `Access-Control-Allow-Credentials: true` and an explicitly named origin; **do not use `Access-Control-Allow-Origin: *` for credentialed responses**.

### Do Not Treat Redirects as a Way to "Bypass CORS"

- A request that starts **same-origin** can redirect to **cross-origin**, causing CORS handling to apply along the path and on corresponding responses.
- Requests to an API can be sent before JS fails due to CORS when receiving the response.
- Requests requiring **preflight** have additional rules and browser compatibility differences when encountering redirects; test the actual route rather than assuming every redirect chain behaves like a simple GET.
- CORS is a **response-reading permission** mechanism, while permission to perform actions on the server requires authentication, authorization, and CSRF defenses.
- Do not widen an allowlist to all origins just to silence a CORS error caused by a misconfigured redirect target.

**Be careful with `no-cors`:** this is not a method to bypass CORS and read JSON. Cross-origin responses typically become `opaque`, and JS cannot read body/status normally. Whether the request reaches the server still needs evaluation for CSRF and side effects.

## 6. Cookies and the `Origin` Header During Redirects

### 6.1. Cookies Belong to Each Request URL

Each step in a redirect chain is a new request to a URL. The browser selects cookies matching **host/domain, path, Secure, SameSite, credentials mode, and cookie-blocking policies** at the moment that request is sent.

```text
A: https://app.example.com/login   --302-->   B: https://auth.example.net/sign-in
       cookies eligible for A                     cookies eligible for B
```

Host-only cookies of A do not automatically become cookies of B. Conversely, two subdomains of `example.com` can both receive a cookie set with `Domain=example.com` if other conditions pass, even though they are cross-origin. Port is not used to scope cookies. `HttpOnly` cookies cannot be read by JS via `document.cookie`, yet can still be sent on qualifying requests.

**SameSite checks site, not origin**. Redirects that alter the same-site/cross-site relationship can affect whether cookies are sent, especially in multi-hop navigation chains. Exact behavior also depends on method, navigation/subresource type, third-party cookie restrictions, and browser. Do not infer cookie presence merely from seeing "302."

For example, for a `fetch` from A to B, `credentials` defaults to `"same-origin"`, so B's cookies are generally not sent when the request transitions to a different origin. `credentials: "include"` permits considering cross-origin cookies under current policies, but does not override `SameSite` or third-party cookie blocking.

### 6.2. `Set-Cookie` on 3xx Responses

A server can issue `Set-Cookie` directly on an HTTP redirect response, and the browser can process that cookie if current rules allow. For example, a login service sets a state/session cookie and then redirects the user to the next page.

JavaScript cannot read `Set-Cookie` from a Fetch response like an ordinary header. When debugging cookies, inspect **Network → each hop → Response Headers / Cookies** and the browser's storage policies.

### 6.3. The `Origin` Header Is Not Simply the Hostname in `Location`

The `Origin` request header (when sent) indicates the initiating source according to browser/Fetch algorithms. It **differs** from:

- the origin of the URL the request is currently hitting;
- the origin of the final destination URL;
- the `Host` or `:authority` header used for request routing;
- the `Referer` header, which carries referrer information governed by `Referrer-Policy`.

Certain cross-origin redirect chains cause the request's origin to be considered **redirect-tainted**, and the browser may serialize `Origin: null`; additionally, some requests do not send `Origin`. Never write security rules assuming "`Origin` is always the final URL's origin" or treat `Origin: null` as a trusted sender.

For state-changing operations, the server should validate the request source per application policy, combining **session, CSRF tokens, and authorization**. `Origin`/`Referer` can assist anti-CSRF defenses, but are not a sole basis for granting business privileges.

## 7. Redirects Do Not Change Every Execution Context

A common trap:

```html
<!-- Page at https://app.example.com -->
<script src="https://app.example.com/assets/widget.js"></script>
```

If the script URL redirects to `https://cdn.example.net/widget.js`, then for a **classic script** loaded and permitted to run, the script executes in the **realm/origin of the embedding page** (`https://app.example.com`), **not automatically isolated under the CDN origin**. Module scripts, workers, fonts, images, and other resource types have their own loading/CORS rules; do not mechanically apply the classic-script conclusion to all of them.

Consequence: a server capable of redirecting a script URL to an untrusted source can alter code executing with the application's privileges if the browser and CSP allow loading it. Control script sources, redirect flows, dependencies, and CSP. To reduce privileges for third-party content, typically use an iframe on a separate origin with an appropriate `sandbox`; **embedding via `<script>` does not create a sandbox**.

Similarly, `history.pushState` only updates URLs within the valid same-origin scope of the existing document; it does not let a document change its origin without a real navigation. Meanwhile, JavaScript `window.location.assign(...)` triggers a similar navigation in terms of changing the destination document, even without an initial HTTP 302.

## 8. Lab: Redirecting from `localhost:3000` to `localhost:4000`

The following lab uses Node.js and two HTTP servers, with no external libraries required. It verifies three things:

1. An iframe created on Page A that redirects to B ⇒ the final iframe has Origin B, while the parent stays Origin A.
2. A Fetch initially calling a path on A that redirects to B ⇒ content is readable **only when** Response B permits CORS.
3. `response.redirected` and `response.url` describe the followed chain **when** Fetch succeeds; they do not change the origin of the script calling Fetch.

Two ports create **two different origins that remain on the same localhost site**. This is not a complete experiment on cross-site cookies or third-party cookie blocking.

Create the file `origin-redirect-lab.mjs`:

```javascript
import { createServer } from "node:http";

const appHtml = `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Origin A</title></head>
<body>
  <h1>App A: localhost:3000</h1>
  <p>Parent origin: <code id="origin"></code></p>
  <iframe id="frame" src="/go-frame" title="Redirect iframe"></iframe>
  <p><button id="inspect">Try reading iframe DOM</button></p>
  <p>Open DevTools → Console and Network to observe the 302 → 200 chain.</p>
  <script>
    document.querySelector("#origin").textContent = location.origin;
    const frame = document.querySelector("#frame");

    document.querySelector("#inspect").onclick = () => {
      try {
        console.log("Iframe DOM:", frame.contentWindow.document.body.textContent);
      } catch (error) {
        console.log("SOP blocked reading iframe DOM:", error.name);
      }
    };

    window.addEventListener("message", event => {
      if (event.source !== frame.contentWindow) return;
      if (event.origin !== "http://localhost:4000") return;
      if (event.data?.type !== "ready") return;
      console.log("Iframe final origin:", event.origin);
    });

    async function check(path) {
      try {
        const response = await fetch(path);
        console.log(path, {
          pageOrigin: location.origin,
          responseUrl: response.url,
          redirected: response.redirected,
          content: await response.text()
        });
      } catch (error) {
        console.log(path, "Fetch could not read:", error.name);
      }
    }

    check("/go-cors");
    check("/go-no-cors");
    fetch("/go-cors", { redirect: "error" })
      .catch(error => console.log("redirect:error:", error.name));
  </script>
</body>
</html>`;

const frameHtml = `<!doctype html>
<html lang="en">
<meta charset="utf-8">
<h2>Iframe B: localhost:4000</h2>
<p>This document was loaded after a redirect.</p>
<script>
  console.log("Iframe origin:", location.origin);
  parent.postMessage({ type: "ready" }, "http://localhost:3000");
</script>`;

function redirect(res, target) {
  res.writeHead(302, {
    Location: target,
    "Cache-Control": "no-store"
  });
  res.end();
}

createServer((req, res) => {
  console.log("[3000]", req.method, req.url);
  if (req.url === "/go-frame") {
    return redirect(res, "http://localhost:4000/frame");
  }
  if (req.url === "/go-cors") {
    return redirect(res, "http://localhost:4000/data-cors");
  }
  if (req.url === "/go-no-cors") {
    return redirect(res, "http://localhost:4000/data-no-cors");
  }
  res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
  res.end(appHtml);
}).listen(3000, () => console.log("App: http://localhost:3000"));

createServer((req, res) => {
  console.log("[4000]", req.method, req.url);
  if (req.url === "/frame") {
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    return res.end(frameHtml);
  }

  const headers = {
    "Content-Type": "text/plain; charset=utf-8",
    "Cache-Control": "no-store"
  };

  if (req.url === "/data-cors") {
    headers["Access-Control-Allow-Origin"] = "http://localhost:3000";
    headers["Vary"] = "Origin";
  }

  res.writeHead(200, headers);
  res.end("Data from origin B");
}).listen(4000, () => console.log("Remote: http://localhost:4000"));
```

Run:

```bash
node origin-redirect-lab.mjs
```

Open `http://localhost:3000`, then check **DevTools → Network** (enable **Preserve log** if needed to view redirects more clearly) and check Console.

| Action / Observation | Expected Result | Reason |
| --- | --- | --- |
| Main page displays `location.origin` | `http://localhost:3000` | Parent document remains at Origin A |
| Iframe's Network activity | `/go-frame` returns 302, then `http://localhost:4000/frame` returns 200 | Final URL of the iframe is B |
| Console from iframe | `http://localhost:4000` | Document is loaded and runs at B |
| Click **Try reading iframe DOM** | Exception, typically `SecurityError` | SOP blocks A from reading B's DOM |
| `fetch("/go-cors")` | Succeeds; `response.url` is on port 4000, `redirected === true` | B grants valid `Access-Control-Allow-Origin` |
| `fetch("/go-no-cors")` | Fetch fails in JS with CORS error; request still visible in Network/server log | CORS blocks response reading |
| `fetch("/go-cors", {redirect: "error"})` | Rejected upon hitting 302 | Redirect mode prevents automatic following |

**Controlled extensions:**

1. Change `/go-frame`'s `Location` to `/same-origin-page` and add an HTML page on the port 3000 server. When both parent and final iframe share the same origin, DOM permissions differ (unless restricted by sandboxing).
2. Add `sandbox="allow-scripts"` to the iframe redirecting to B. Expect `postMessage` from the iframe to carry `event.origin === "null"` because the sandbox forces an opaque origin; the parent page's Origin B check must be redesigned. Do not automatically accept all `"null"` messages.
3. Add `mode: "same-origin"` to `fetch("/go-cors")`. Observe the error when the redirect leaves the origin.
4. Try `redirect: "manual"` and inspect `response.type` and whether you can read `Location`. Contrast behavior with `redirect: "follow"`.
5. When done, stop Node with **Ctrl+C**. The lab runs solely locally and holds no real login credentials.

Do not "solve" CORS errors in the lab using `mode: "no-cors"` if the goal is to read the body; the result is typically an unusable `opaque` response.

## 9. Security Risks When Origin Transitions via Redirect

### 9.1. Open Redirect

An endpoint that lets users specify an arbitrary destination URL can be abused:

```text
https://app.example.com/redirect?next=https://attacker.example/phishing
```

The victim sees a link starting with a trusted domain, yet the browser ends up on an attacker-controlled page. Open redirects are even more dangerous when introduced into OAuth/OIDC flows or endpoints receiving/sending sensitive data.

Unsafe design example:

```javascript
// Server-side pseudocode; do not use in a real application.
const next = new URL(request.url).searchParams.get("next");
response.writeHead(302, { Location: next });
response.end();
```

Common defenses:

- Best: redirect by **internal route name** or a predefined destination table rather than accepting raw URLs.
- If accepting URLs is unavoidable, parse the URL with a standard parser; allow scheme, host, port, and path only **per an exact allowlist**. Guard against URL spoofing via userinfo, encoded characters, fake subdomains, unusual relative URLs, and alternative host representations.
- Never embed access tokens, session tokens, passwords, or secrets in redirect URLs. Note that `Referer` can leak URL information depending on policy.
- For OAuth/OIDC: validate `redirect_uri` against strict registration, use `state` and PKCE appropriately, and protect callbacks against open redirects; enforce app authentication and authorization on the server.

An API returning `302` to an untrusted URL does not automatically bypass SOP/CORS, yet it can direct requests to unwanted places or deceive users during navigation. **CORS is not an anti-phishing or open-redirect defense.**

### 9.2. Redirecting to a Weaker Scheme or Host

`https://app.example.com` redirecting to `http://app.example.com` **changes the origin** due to differing scheme and risks transmitting data over an unencrypted connection if the request proceeds. HSTS, mixed content blocking, and related policies may influence behavior in some scenarios; do not rely on them to justify actively issuing HTTPS → HTTP redirects.

Use HTTPS on all endpoints and validate redirect targets before sending the response. Do not assume redirecting from `https://app.example.com` to `https://auth.example.net` is safe solely because both use HTTPS: partner trust remains a matter of authorization, governance, and data handling.

### 9.3. CSRF and Redirects

An endpoint at A that performs a state change and then returns 302 must not be considered safe merely because the response redirects to B. If the browser can send the request to A with session cookies, the side effect may already have occurred **before** the redirect.

Defenses include validating CSRF tokens or appropriate origin constraints, `SameSite` cookies tailored to the flow, separating HTTP methods, never performing state-changing operations via GET, and checking authentication/authorization at the moment of the operation. `Origin`/`Referer` headers provide helpful signals, though missing/`null` cases must follow explicit policy rather than defaulting to allow.

### 9.4. XSS and Clickjacking

Redirecting from A to B does not neutralize XSS inside Document A before navigation, nor does it protect Document B from B's own XSS. Executing untrusted JavaScript inside the main application remains a major risk: use output encoding, safe DOM APIs, CSP, and Trusted Types where supported. For untrusted content, consider a separate-origin iframe with `sandbox`.

For clickjacking, place CSP `frame-ancestors` on the **response of the document needing framing protection**, including the final URL received after redirects. `X-Frame-Options` can supplement compatibility, but does not replace a clearly designed embedding policy. `frame-src` on the parent page controls **which iframe targets the parent may embed**, which is the opposite direction of control.

## 10. Debugging Workflow for Post-Redirect Issues

When symptoms look like "cookies lost after login," "Fetch runs but fails CORS," or "an iframe used to allow DOM reads and now fails," check in order:

1. **Identify the context:** top-level navigation, iframe, Fetch/XHR, form submission, or script load? Do not apply one privilege model to all of them.
2. **Inspect every hop in Network:** URLs, 301/302/303/307/308, `Location`, scheme/host/port, method, and body; enable Preserve log if navigation clears prior logs.
3. **Compare origin at each hop:** starting URL, intermediate URLs, and final URL. Determine which origin belongs to a **document** versus merely a request URL.
4. **Check CORS:** mode, preflight, response headers on the exact endpoint, credentials mode, and Console errors. Do not conclude "the request was completely blocked" solely from a Fetch error.
5. **Check cookies:** which request carried which cookies, whether `Set-Cookie` appeared on 3xx, `SameSite/Secure/Domain/Path`, and browser cookie restrictions.
6. **Check headers and CSP:** `Origin`, `Referer`, redirect destination, `frame-ancestors`, `frame-src`, CSP, and sandbox policies; pay attention to the final URL.
7. **Check on the server:** authentication/authorization and CSRF for side-effect requests **even before the redirect**, plus logs recording only needed operational data without logging secret tokens.

### Self-Check Questions

**Question 1.** `https://app.example.com/a` returns `302 Location: /b`. Does the final document's origin change?  
**Answer:** No, assuming the final URL stays on the same scheme, host, and port and no special mechanism imposes a different origin.

**Question 2.** Page A calls `fetch("/data")`, `/data` redirects to `https://api.example.com/me`. The API returns 200 without appropriate CORS headers. Can we conclude the request never reached the API?  
**Answer:** No. A simple GET request may already have reached the API; JS is denied response reading due to CORS.

**Question 3.** An iframe starts at a URL same-origin with the parent page and then redirects to a different origin. Can the parent continue reading the iframe's DOM just because the initial `src` was same-origin?  
**Answer:** No. Access permissions evaluate the active final document and applicable policies; the initial `src` attribute grants no privileges.

**Question 4.** Is changing a redirect from `302` to `307` related to data leakage?  
**Answer:** Yes. `307` preserves method and body, so redirecting to an unintended origin can transmit the body there if the request is followed.

**Question 5.** Can `Origin: null` be treated as proof that a request came from a known logged-in origin?  
**Answer:** No. `null` has multiple causes, including certain opaque/redirect-tainted contexts; verify according to the application's security protocol.

## 11. Core Takeaways

**A redirect changes the target of a request or navigation; it does not arbitrarily transfer the privileges of currently executing JavaScript.** For navigation, the new document's origin binds to the final URL under the corresponding origin rules. For Fetch, JavaScript still belongs to the calling document; SOP/CORS limits response read permissions at the target origin. Cookies, the `Origin` header, HTTP methods, and bodies follow their own rules at each hop.

Secure design requires simultaneously **server-side authentication and authorization**, validating redirect URLs, preventing CSRF, isolating less-trusted content, and applying CSP/Trusted Types/security headers on the proper documents. When unsure of actual behavior, inspect **the entire redirect chain in Network**, the final URL, and each context's policies.

### Further Reading

- [MDN — HTTP Redirections](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections)
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy)
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
- [Fetch Standard (WHATWG)](https://fetch.spec.whatwg.org/)
- [MDN — Response.redirected](https://developer.mozilla.org/en-US/docs/Web/API/Response/redirected)
