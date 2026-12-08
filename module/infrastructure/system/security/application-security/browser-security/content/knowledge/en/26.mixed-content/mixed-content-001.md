# Active mixed content: detecting and blocking HTTP resources in HTTPS pages

**Chapter:** Mixed content  
**Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyze the security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practice defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and real-world behavior verification.

**Active mixed content** occurs when a page loaded securely over HTTPS requests an insecure resource or connection over HTTP/WS, and that resource can affect the structure, executable code, or data of the page. Typical examples are an HTTPS page loading JavaScript from an HTTP URL, loading an insecure stylesheet, embedding an HTTP iframe, or calling an API with `fetch("http://...")`.

Browsers treat these requests as risky because anyone capable of intercepting unencrypted network traffic can modify the response before it reaches the browser. If the response is JavaScript, an attacker can replace the code executed in the context of the HTTPS page. If the response is an iframe, the attacker can replace the entire content of the child document. If the request is an API call or WebSocket, the data and exchanged behavior can be read or modified in transit.

Modern browsers typically **block active mixed content**. Certain types of content that are less likely to directly alter page behavior, such as images, audio, or video, may be automatically upgraded from HTTP to HTTPS under current mixed content rules. However, automatic upgrading does not guarantee that the resource exists over HTTPS. The proper fix is still to migrate all URLs and endpoints to HTTPS, check redirects, and remove insecure dependencies.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain mixed content and why an HTTPS page should not load resources over HTTP.
2. Identify active/blockable mixed content such as scripts, stylesheets, iframes, fetch/XHR, workers, and WebSockets.
3. Distinguish active mixed content from the group of content that browsers can auto-upgrade, such as images, audio, and video.
4. Explain why SOP, CORS, and `mode: "no-cors"` do not allow bypassing mixed content protection.
5. Find insecure requests in DevTools, response redirects, CSS, JavaScript, and configuration data.
6. Fix URLs, endpoints, dependencies, and server configurations so that the entire flow uses HTTPS.
7. Use `upgrade-insecure-requests` and HSTS in their proper roles during the migration process.
8. Design a test matrix and browser lab to prove that active mixed content is blocked or has been eliminated.

## 2. What is mixed content?

An HTTPS document is loaded by the browser over a TLS connection. This connection protects the confidentiality and integrity of data between the browser and the server within the scope of the authenticated TLS session. If that document continues to load resources over plain HTTP, the HTTP resources do not have equivalent TLS protection.

Example:

```html
<!-- Main document is loaded over HTTPS -->
<script src="http://cdn.example.test/app.js"></script>
<link rel="stylesheet" href="http://cdn.example.test/site.css">
<iframe src="http://legacy.example.test/account"></iframe>
```

Even though the address bar shows HTTPS, the subrequests above still go over HTTP. If the browser allows an insecure script to run, an on-path attacker can replace the JavaScript content. When the script runs, it usually has the privileges of the document that loaded it—that is, the page's HTTPS origin—and can manipulate the DOM, read data that same-origin scripts are allowed to read, or send requests on behalf of the page.

Mixed content is a protection mechanism enforced by the browser. The server cannot ask the browser to bypass it by adding CORS headers or changing HTML attributes. The browser checks the request's scheme and context before allowing the resource to be loaded/displayed according to platform rules.

### 2.1. Threat model

Suppose a banking page `https://bank.example.test` loads a script from `http://assets.example.test/widget.js`.

1. The user connects securely to `bank.example.test`.
2. The page's HTML requests the script over HTTP.
3. An attacker capable of intercepting network traffic on the path to `assets.example.test` replaces the JavaScript response.
4. If the browser lets the script run, the replaced code can execute in the context of `bank.example.test`.
5. The code can alter page content or call APIs using the user's session.

TLS on the main document does not protect an independent HTTP request. Therefore, a single insecure active resource can undermine the benefits of HTTPS across the entire page.

### 2.2. Request flow diagram

```mermaid
flowchart TD
  A["Browser loads document over HTTPS"] --> B["HTML/JS creates resource request"]
  B --> C{"Request scheme"}
  C -->|"HTTPS"| D["TLS protects request and response"]
  C -->|"HTTP / WS"| E["Mixed content check"]
  E --> F{"Request type"}
  F -->|"Active / blockable"| G["Browser blocks"]
  F -->|"Upgradeable content"| H["Browser may upgrade HTTP to HTTPS"]
  H --> I{"HTTPS endpoint exists and is valid?"}
  I -->|"Yes"| J["Load over HTTPS"]
  I -->|"No"| K["Request fails"]
  G --> L["Fix URLs, endpoints, and dependencies"]
  K --> L
```

### 2.3. Mixed content only occurs in a secure document context

Mixed content is evaluated when a secure document (typically HTTPS) requests insecure content. An HTTP page loading an HTTP script is not mixed content under this definition, because the initial document was not protected by HTTPS in the first place. However, HTTP pages still carry other eavesdropping and content-tampering risks.

An HTTPS iframe inside an HTTP page can create its own secure context; requests made by the HTTPS document inside the frame must still follow the mixed content rules of that document. When debugging, identify which document initiates the request and the scheme of each frame, rather than looking only at the top-level URL.

## 3. Active mixed content and the upgradeable group

Older terminology often divided mixed content into **active** and **passive/display**. Modern specifications typically use the concepts **blockable mixed content** and **upgradable mixed content**. In practice, this lesson uses "active mixed content" to refer to the group of resources capable of directly affecting page content or behavior and typically blocked by browsers.

### 3.1. Active or blockable mixed content

Common examples:

| Request type | Example | Typical behavior in modern browsers |
| --- | --- | --- |
| JavaScript | `<script src="http://...">` | Blocked |
| Stylesheet | `<link rel="stylesheet" href="http://...">` | Blocked |
| Iframe/child document | `<iframe src="http://...">` | Blocked |
| Fetch/XHR | `fetch("http://...")`, `XMLHttpRequest` | Blocked |
| Worker | `new Worker("http://...")`, `importScripts()` | Blocked per secure-context/mixed-content rules |
| Unencrypted WebSocket | `ws://...` from an HTTPS page | Blocked |
| Font | `@font-face` loading fonts over HTTP | Blocked |
| Plugin/object | `<object>` or `<embed>` over HTTP | Blocked or unsupported |

The exact list depends on the request type, browser, and version. When evaluating a case, inspect the request destination, console messages, and specification/browser behavior rather than relying solely on the tag name.

### 3.2. Content that can be automatically upgraded

Certain types of content that are less likely to alter document logic have their scheme upgraded by the browser from HTTP to HTTPS. Common examples:

- Images via `img src`, `srcset`, or CSS images.
- Audio and video in specified contexts.

For example, the page has:

```html
<img src="http://images.example.test/banner.jpg" alt="Banner">
```

The browser may try loading `https://images.example.test/banner.jpg` instead of making the HTTP request. If the image server does not support HTTPS, the image will fail to load. The browser should not fall back to HTTP because doing so would remove the protection.

Do not rely on automatic upgrading to keep HTTP URLs in source code. Fix URLs explicitly to HTTPS and verify that the HTTPS endpoint actually serves the correct content.

### 3.3. Navigation is not synonymous with mixed content

A link `<a href="http://...">` clicked by the user to perform a top-level navigation to an HTTP website is generally not treated as an active resource embedded into the current document. This is a **navigation downgrade** and still carries risk: the user leaves HTTPS, and the destination page can be modified in transit.

Similarly, form submission from HTTPS to HTTP is an insecure data transfer flow that needs to be redesigned, but not every navigation/form action should be equated with the mixed content blocking rules for scripts/iframes. Use HTTPS for both navigation targets and form-receiving endpoints.


## 4. Mixed content cannot be bypassed using SOP, CORS, or Fetch mode

Mixed content, SOP, and CORS are distinct mechanisms running at different stages:

| Mechanism | Main question | Does it allow HTTP subresources in HTTPS? |
| --- | --- | --- |
| Mixed content check | Is a secure document allowed to load this insecure request? | Decides to block or upgrade depending on request type |
| SOP | Is a script from this origin allowed to read the DOM/data of another origin? | No. SOP does not make HTTP secure |
| CORS | Does the server allow JavaScript to read the cross-origin response? | No. CORS does not bypass the mixed content check |
| Fetch mode `no-cors` | Does the request run in opaque response mode? | No. `no-cors` does not bypass mixed content |
| CSP `connect-src` | Which endpoints is the page allowed to connect to? | Can restrict further; does not replace mixed content protection |

For example, even if an HTTP server returns:

```http
Access-Control-Allow-Origin: https://app.example.test
```

a request from an HTTPS page can still be blocked by the browser due to mixed content before CORS allows JavaScript to read the response. CORS headers do not encrypt the request and do not protect the response from an on-path attacker.

Similarly, `fetch(url, { mode: "no-cors" })` is not a way to evade the check. `no-cors` restricts JavaScript's ability to read the response; it does not grant permission to send active mixed content from a secure context.

### 4.1. WebSocket: use WSS

An HTTPS page must establish WebSocket connections securely using `wss://`:

```javascript
const socket = new WebSocket("wss://api.example.test/events");
```

Do not use `ws://` from an HTTPS page. Unencrypted WebSockets can be intercepted and tampered with in transit and are treated by browsers as mixed content. Configure TLS on the WebSocket endpoint or reverse proxy and update the URL in the client.

### 4.2. Workers and modules

Workers created from a secure document must comply with secure-context and mixed-content rules. Use an HTTPS URL or a same-origin relative URL:

```javascript
const worker = new Worker("/workers/search-worker.js");
```

If a worker imports additional scripts, inspect the entire dependency chain as well. A secure worker script that calls `importScripts()` to an HTTP URL still creates an insecure request.

### 4.3. Redirects from HTTPS to HTTP

A request that starts with HTTPS can still become mixed content if the server redirects to an HTTP URL. For example:

```http
GET https://cdn.example.test/app.js
HTTP/1.1 302 Found
Location: http://legacy.example.test/app.js
```

The browser checks the target URL after the redirect and may block the request. Therefore, do not just search for HTTP URLs in HTML; inspect redirect chains across CDNs, object storage, API gateways, and third-party services.

## 5. Finding mixed content in DevTools and the codebase

### 5.1. Console

Open the HTTPS page and check the Console. Browsers typically log a message like:

```text
Mixed Content: The page at 'https://app.example.test/' was loaded over HTTPS,
but requested an insecure resource 'http://legacy.example.test/app.js'.
This request has been blocked; the content must be served over HTTPS.
```

The message usually states the page URL, the resource URL, and the action the browser took (blocked or upgraded). Exact wording varies by browser/version.

Distinguish mixed content warnings from other errors:

- **Mixed Content:** an HTTP request originating from a secure document.
- **CORS error:** the request passed the mixed content check and was restricted from reading the response.
- **TLS/certificate error:** the URL uses HTTPS, but the certificate or handshake is invalid.
- **CSP violation:** the request was blocked by a CSP policy, which may coexist with mixed content.
- **Network error/404:** the endpoint is unreachable or the resource does not exist.

A single request may encounter multiple issues. Fix the first cause in the chain and reload to observe any remaining errors.

### 5.2. Network panel

In DevTools → Network:

1. Reload the page with cache disabled.
2. Filter by `http://` or search for requests with an insecure scheme.
3. Inspect the Initiator to locate the script, stylesheet, or document creating the request.
4. Inspect the redirect chain and final URL.
5. Check whether the request was blocked before receiving a response or received a redirect.
6. Distinguish requests upgraded to HTTPS from requests that were blocked.
7. Record the URL, resource type, initiator, browser/version, and outcome.

Some browsers display blocked requests with a special status such as `(blocked:mixed-content)`. Do not rely solely on the status label because presentation differs across browsers.

### 5.3. Finding insecure URLs in source

Search for common patterns in HTML, JavaScript, CSS, and configuration:

- `http://` strings in `src`, `href`, `poster`, `srcset`, `@import`, and `url()`.
- `fetch`, `XMLHttpRequest`, `EventSource`, WebSocket, or Worker constructing URLs dynamically.
- URLs fetched from APIs, CMS, databases, feature flags, or environment variables.
- Third-party scripts, analytics, chat, video, and payment widgets.
- URLs inside indirectly imported CSS or stylesheets served from CDNs.
- Redirects from HTTPS endpoints to HTTP hosts.

You cannot rely solely on searching for the string `http://`: URLs can be concatenated at runtime, decoded from config, or returned by the server via redirects. Combine static search with browser runtime observation.

### 5.4. Assessing initiator and ownership

For each HTTP request, identify:

- The route or component generating the request.
- The team owning the source code or service.
- Whether an official HTTPS endpoint exists.
- Whether it can be replaced with a same-origin proxy or a first-party asset.
- Whether the request is actually needed or is an unused legacy dependency.

Do not automatically change every `http://` string to `https://` with a repository-wide replace. Some URLs may be documentation examples, navigation links, internal webhooks, or endpoints that do not support TLS. Fix each dependency individually and verify the actual response.

## 6. How to fix active mixed content

### 6.1. Switch resource URLs to HTTPS

Prefer explicit HTTPS URLs:

```html
<script src="https://cdn.example.test/app.js"></script>
<link rel="stylesheet" href="https://cdn.example.test/site.css">
<iframe src="https://portal.example.test/widget"></iframe>
```

If the resource is same-origin, use a relative URL:

```html
<script src="/assets/app.js"></script>
<link rel="stylesheet" href="/assets/site.css">
```

Relative URLs inherit the document's scheme; when the page runs over HTTPS, the request also uses HTTPS. For external resources, verify that the host supports TLS and has a valid certificate.

### 6.2. Update APIs, WebSockets, and dynamic endpoints

Use HTTPS/WSS for all endpoints:

```javascript
const apiBase = "https://api.example.test";
const eventsUrl = "wss://api.example.test/events";

const profile = await fetch(apiBase + "/v1/profile");
const socket = new WebSocket(eventsUrl);
```

If a URL comes from configuration or an API, validate its scheme before using it. You can parse the URL and allow only `https:` or `wss:` depending on the connection type. Do not use a single shared allowlist for every destination; scripts, APIs, WebSockets, and navigation have different requirements.

### 6.3. Fix redirects and CDNs

Configure CDNs, object storage, and API gateways to redirect to HTTPS destinations. Check:

- canonical URLs and destination origins;
- 301/302/307/308 redirects;
- signed URLs or URLs with query tokens;
- legacy hostname aliases;
- regional endpoints;
- asset manifests generated during the build;
- proxy headers such as `X-Forwarded-Proto` so the app does not generate HTTP URLs when the external request is HTTPS.

Never send sensitive tokens over an HTTP URL under any circumstances. If a legacy endpoint does not support HTTPS, upgrade the service, switch providers, or remove the dependency.

### 6.4. Remove unnecessary dependencies

If a widget or SDK only provides an HTTP endpoint, evaluate whether you can:

- remove the feature if it is no longer needed;
- replace it with a provider that supports HTTPS;
- self-host vetted and managed assets;
- put a controlled HTTPS proxy on the server side if architecturally and contractually appropriate;
- move the functionality to a first-party API.

Do not create an open proxy that accepts arbitrary URLs; that can turn the server into an SSRF proxy. Only proxy defined hosts/paths, validate sources, and restrict methods/responses.

### 6.5. Verify after fixing

After each change:

1. Clear cache or perform a hard reload.
2. Reopen key routes and authenticated states.
3. Verify the Console has no remaining active mixed content.
4. Confirm in Network that there are no blocked HTTP requests or redirects back to HTTP.
5. Verify that HTTPS endpoints have valid certificates and serve the expected content.
6. Run regression tests to catch HTTP URLs returning in subsequent builds.


## 7. CSP and HSTS in eliminating mixed content

### 7.1. CSP `upgrade-insecure-requests`

The `upgrade-insecure-requests` directive instructs the browser to rewrite insecure request URLs in a document to HTTPS before sending the request. This is a useful tool when migrating legacy systems with many HTTP URLs to HTTPS:

```http
Content-Security-Policy: upgrade-insecure-requests
```

For example, a page containing:

```html
<script src="http://cdn.example.test/app.js"></script>
<img src="http://images.example.test/logo.png" alt="Logo">
```

With this directive, the browser attempts to request the corresponding URLs over HTTPS. If the HTTPS endpoints work, the requests can succeed without immediately editing every HTML template. If the server does not support HTTPS or has a certificate error, the request fails; the browser should not fall back to HTTP and lose protection.

This directive is helpful as a migration support layer, but should not be an excuse to keep HTTP URLs in the codebase. Update URLs, configs, asset manifests, and origin endpoints; once the inventory is clean, you can keep the directive as an additional defense-in-depth measure if appropriate.

### 7.2. `upgrade-insecure-requests` is not an endpoint fix

- It does not install TLS on the server.
- It does not fix server-side redirect configuration or guarantee that the entire redirect chain ends at HTTPS; always inspect the final URL in Network.
- It does not guarantee that an external host supports HTTPS or has a valid certificate.
- It does not replace updating URLs dynamically generated by the application.
- It does not protect top-level navigation to HTTP in the way HSTS does.

Do not enable the directive and assume all mixed content is resolved. Inspect Network to confirm the upgraded URL, TLS handshake, and actual response.

### 7.3. `block-all-mixed-content` and modern browsers

The CSP directive `block-all-mixed-content` was previously used to instruct browsers to block mixed content, but it is now obsolete/unnecessary in modern browsers because blockable mixed content is already blocked by default. Do not rely on this directive as a primary protection mechanism. Focus on HTTPS URLs, `upgrade-insecure-requests` during migration, and browser testing.

### 7.4. HSTS: forcing browsers to use HTTPS for known hosts

HTTP Strict Transport Security (HSTS) allows a server to inform browsers that they must use HTTPS for subsequent visits to that host for a specified duration:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

- `max-age` specifies the duration (in seconds) the browser remembers the policy.
- `includeSubDomains` applies the policy to subdomains.
- `preload` is a signal related to the preload list program; adding the token to the header does not automatically place the domain on the preload list.

HSTS must be sent over an HTTPS response; browsers ignore HSTS headers received over insecure HTTP. Once a host is remembered, the browser automatically upgrades HTTP URLs for that host to HTTPS before sending requests. This reduces downgrade and SSL stripping risks.

HSTS only takes effect after the browser has received and remembered the header from a secure HTTPS connection, unless the domain is already in the browser's preload list. Therefore, the very first HTTP visit may not be protected if the browser has never received the policy; preload helps close this gap.

### 7.5. HSTS is scoped per host

HSTS does not automatically protect every third-party host the page uses. If `app.example.test` enables HSTS, the browser does not thereby automatically apply the policy to `cdn.vendor.test`. Another host is only protected if it sends HSTS itself or falls under a domain that has enabled `includeSubDomains` within the appropriate scope.

Before enabling `includeSubDomains` or submitting a real domain for preload, verify that all subdomains reliably support HTTPS. A legacy HTTP-only subdomain may become inaccessible once the policy is applied.

### 7.6. Coordinating CSP and HSTS

The two mechanisms address different parts of the problem:

| Mechanism | Effect |
| --- | --- |
| HTTPS on every endpoint | Encrypts and authenticates each host's connection |
| CSP `upgrade-insecure-requests` | Upgrades HTTP request URLs in a document to HTTPS |
| HSTS | Remembers the requirement to use HTTPS for a host and its subdomain scope |
| Mixed content blocking | Browser blocks remaining insecure active requests |
| DevTools/CI tests | Detects unconverted URLs, redirects, and dependencies |

Neither mechanism replaces fixing an endpoint that does not support TLS. A request whose scheme is upgraded when the server does not serve HTTPS will still fail.

## 8. Test matrix for active mixed content

Use the target browsers in your support matrix. Tests must distinguish blockable requests, upgradable content, redirects, CSP, and HSTS.

| ID | Scenario | Expected result |
| --- | --- | --- |
| MC-01 | HTTPS document loads a script over HTTP | Browser blocks active mixed content |
| MC-02 | HTTPS document loads a stylesheet over HTTP | Browser blocks stylesheet |
| MC-03 | HTTPS document embeds an HTTP iframe | Browser blocks frame document |
| MC-04 | HTTPS document makes a fetch/XHR call over HTTP | Browser blocks request |
| MC-05 | HTTPS document opens `ws://` | Browser blocks insecure connection |
| MC-06 | HTTPS document creates a Worker from an HTTP URL | Browser blocks worker request |
| MC-07 | HTTPS document loads an image over HTTP | Browser may auto-upgrade URL to HTTPS; does not fall back to HTTP |
| MC-08 | HTTPS document loads audio/video over HTTP | Browser may auto-upgrade URL to HTTPS per current rules |
| MC-09 | HTTPS resource redirects to HTTP | Browser blocks insecure target URL |
| MC-10 | HTTP request has a valid CORS `Access-Control-Allow-Origin` | Still blocked by mixed content check if it is a blockable request |
| MC-11 | Fetch uses `mode: "no-cors"` | Does not bypass mixed content protection |
| MC-12 | CSP `upgrade-insecure-requests`, HTTPS endpoint exists | Browser upgrades request to HTTPS and loads it |
| MC-13 | CSP `upgrade-insecure-requests`, HTTPS endpoint does not exist | Request fails over HTTPS; does not fall back to HTTP |
| MC-14 | HSTS has been remembered for the host | HTTP URL to that host is upgraded to HTTPS |
| MC-15 | First-party HSTS, but request goes to a third-party host | Does not automatically apply HSTS to the third-party host |
| MC-16 | HTTP URL generated dynamically from API/config | Runtime test detects and identifies the URL source |
| MC-17 | HTTPS resource has an invalid certificate | TLS/certificate error, distinct from mixed content |
| MC-18 | Route opened directly and via redirect | No active HTTP requests or redirects back to HTTP |
| MC-19 | CSS has `@import` or `url(http://...)` | Secondary requests are checked; active resources are blocked, upgradable resources may be upgraded |
| MC-20 | Multiple browsers/versions | Record block/upgrade behavior matching the support matrix |

### 8.1. Checking with curl

Use curl to inspect redirects and HSTS/CSP headers:

```bash
curl -sS -D - -o /dev/null https://app.example.test/
curl -sS -L -D - -o /dev/null https://app.example.test/assets/legacy.js
curl -sS -D - -o /dev/null http://app.example.test/
```

Note:

- `curl` does not enforce browser mixed content rules.
- `curl -L` helps observe redirect chains, but does not prove a browser will allow the request.
- HSTS is state stored by the browser; curl does not accurately simulate browser HSTS cache/preload behavior.
- Use browser tests to confirm that requests are actually blocked or upgraded.


## 9. Lab: observing active mixed content in the browser

The lab uses two distinct local hostnames:

- Main HTTPS page: `https://app.test:3443`.
- HTTP resource server: `http://legacy.test:3000`.

Use `.test` hostnames instead of `localhost` because browsers treat localhost/loopback as potentially trustworthy in certain secure-context checks. Using `https://localhost` loading from `http://localhost` can produce different results from a real HTTPS website.

The lab does not use real accounts or data. It includes demo scripts, stylesheets, iframes, and APIs served over HTTP; the goal is to observe the browser blocking active requests from an HTTPS document.

### 9.1. Prepare local hostnames and certificate

Node.js and `mkcert` are required.

1. Install `mkcert` following your operating system's instructions.
2. Open PowerShell with appropriate privileges to install the local CA into the trust store, then run:

```powershell
mkcert -install
mkcert -key-file dev-key.pem -cert-file dev-cert.pem app.test
```

3. Open the hosts file as Administrator:

```powershell
notepad C:\Windows\System32\drivers\etc\hosts
```

Add the line:

```text
127.0.0.1 app.test legacy.test
```

Save the hosts file. The certificate is generated for `app.test`; the `legacy.test` server only uses HTTP in the lab.

### 9.2. Create the server

Create `mixed-content-lab.mjs` in the same directory as `dev-key.pem` and `dev-cert.pem`:

```javascript
import { createServer as createHttpServer } from "node:http";
import { createServer as createHttpsServer } from "node:https";
import { readFileSync } from "node:fs";

const tlsOptions = {
  key: readFileSync("./dev-key.pem"),
  cert: readFileSync("./dev-cert.pem")
};

const page = `<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Active mixed content lab</title>
  <link rel="stylesheet" href="http://legacy.test:3000/active.css">
</head>
<body>
  <h1>Active mixed content lab</h1>
  <p id="scriptState">HTTP script: not loaded</p>
  <p id="styleState">HTTP stylesheet should add a red border.</p>

  <iframe
    title="HTTP child document"
    src="http://legacy.test:3000/frame"
    width="500"
    height="120"></iframe>

  <h2>HTTP fetch</h2>
  <pre id="apiState">Waiting for fetch...</pre>

  <script src="http://legacy.test:3000/active.js"></script>
  <script>
    fetch("http://legacy.test:3000/api/data")
      .then(response => response.json())
      .then(data => {
        document.querySelector("#apiState").textContent =
          JSON.stringify(data);
      })
      .catch(error => {
        document.querySelector("#apiState").textContent =
          "Fetch failed: " + error.message;
      });
  </script>
</body>
</html>`;

const legacyServer = createHttpServer((req, res) => {
  console.log("[HTTP legacy]", req.method, req.url);

  const headers = {
    "Cache-Control": "no-store",
    "Access-Control-Allow-Origin": "https://app.test:3443",
    "Vary": "Origin"
  };

  if (req.method === "GET" && req.url === "/active.js") {
    res.writeHead(200, {
      ...headers,
      "Content-Type": "text/javascript; charset=utf-8"
    });
    res.end(
      'document.querySelector("#scriptState").textContent = "HTTP script executed";'
    );
    return;
  }

  if (req.method === "GET" && req.url === "/active.css") {
    res.writeHead(200, {
      ...headers,
      "Content-Type": "text/css; charset=utf-8"
    });
    res.end("#styleState { border: 4px solid red; padding: 8px; }");
    return;
  }

  if (req.method === "GET" && req.url === "/frame") {
    res.writeHead(200, {
      ...headers,
      "Content-Type": "text/html; charset=utf-8"
    });
    res.end("<h2>HTTP iframe document loaded</h2>");
    return;
  }

  if (req.method === "GET" && req.url === "/api/data") {
    res.writeHead(200, {
      ...headers,
      "Content-Type": "application/json; charset=utf-8"
    });
    res.end(JSON.stringify({ status: "ok", source: "HTTP endpoint" }));
    return;
  }

  res.writeHead(404, {
    ...headers,
    "Content-Type": "text/plain; charset=utf-8"
  });
  res.end("Not found");
});

const appServer = createHttpsServer(tlsOptions, (req, res) => {
  if (req.method === "GET" && req.url === "/") {
    res.writeHead(200, {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store"
    });
    res.end(page);
    return;
  }

  res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
  res.end("Not found");
});

legacyServer.listen(3000, () => {
  console.log("HTTP resources: http://legacy.test:3000");
});

appServer.listen(3443, () => {
  console.log("HTTPS page: https://app.test:3443");
});
```

Run:

```bash
node mixed-content-lab.mjs
```

### 9.3. Observe the browser blocking active mixed content

Open `https://app.test:3443` in the browser:

1. The main page loads over HTTPS and displays its initial state.
2. `scriptState` remains **HTTP script: not loaded** because the HTTP script is blocked.
3. `styleState` has no red border because the HTTP stylesheet is blocked.
4. The HTTP iframe does not display the `/frame` content.
5. The fetch to the HTTP API fails and displays an error message.
6. The Console records mixed content warnings/blocks for the requests.

Open DevTools → Network to confirm URLs, Initiators, and blocked statuses. In the terminal, observe the `[HTTP legacy]` logs. Browsers often block active requests before sending them to the server, so some requests may not appear in the server logs. The API endpoint returns valid CORS headers yet is still blocked by the mixed content check; this demonstrates that CORS is not a way to bypass mixed content.

### 9.4. Check the HTTP server directly

Open the HTTP resource URLs in a separate tab to confirm the server is running:

- `http://legacy.test:3000/active.js`
- `http://legacy.test:3000/active.css`
- `http://legacy.test:3000/frame`
- `http://legacy.test:3000/api/data`

These URLs can be accessed directly because the top-level tab uses HTTP. When the same resources are requested from an HTTPS page, the browser applies mixed content rules and blocks the active requests.

### 9.5. Clean up the lab

Stop the Node server with Ctrl+C. Remove the line `127.0.0.1 app.test legacy.test` from the hosts file if no longer needed; delete `dev-key.pem` and `dev-cert.pem` after finishing. You can uninstall the local CA with `mkcert -uninstall` if the CA was installed solely for this lab and is not used by other projects.

Do not use demo servers to serve real data or expose ports to a public network.


## 10. Common misconceptions

**"The main page uses HTTPS, so every subrequest is protected."** False. Each request has its own URL and connection; HTTP resources are not protected by the main document's TLS.

**"CORS allows HTTP requests if the server returns Access-Control-Allow-Origin."** False. Mixed content checking is an independent mechanism. CORS does not encrypt the request and does not bypass browser blocking of active mixed content.

**"Using Fetch `no-cors` bypasses mixed content."** False. Fetch mode only affects response readability; the browser still enforces mixed content rules.

**"The browser automatically upgrades every HTTP request to HTTPS."** False. Certain content types such as image/audio/video may be auto-upgraded. Scripts, stylesheets, iframes, fetch, and other active requests are typically blocked.

**"If images still appear, the page has no mixed content."** False. The browser may have auto-upgraded the image URLs to HTTPS. Inspect the actual URLs in Network and fix the source URLs to avoid relying on automatic behavior.

**"With `upgrade-insecure-requests`, there is no need to fix URLs."** False. The directive only helps upgrade requests during migration; endpoints must still support HTTPS and redirects must not revert to HTTP.

**"HSTS on the main domain protects external CDNs too."** False. HSTS is scoped to the host and subdomains covered by `includeSubDomains`; third-party hosts must have their own policy.

**"An HTTPS request that redirects to HTTP is still safe because the initial URL is HTTPS."** False. The browser checks the redirect destination; the final HTTP URL can be blocked as mixed content.

**"`localhost` always simulates a production HTTPS website."** False. Browsers give special secure-context treatment to localhost/loopback. Use test hostnames outside the exception or a staging environment with real TLS for realistic testing.

**"Enabling `block-all-mixed-content` is enough."** False. This directive is obsolete/unnecessary in modern browsers; you need to fix endpoints, URLs, and dependencies, then test in browsers.

**"Mixed content and certificate errors are the same error."** False. Mixed content is an insecure request from a secure document; a certificate error occurs when a request uses HTTPS but TLS/certificate validation fails.

## 11. Integrating mixed content testing into CI

### 11.1. Static search

You can search for HTTP URLs in source directories:

```bash
rg -n "http://" src public config
```

Results require manual review because they may contain documentation, navigation links, fixtures, or valid test data. Static search cannot find every URL constructed dynamically or returned via server redirects.

### 11.2. Browser automation

In Playwright or equivalent browser automation, open critical routes over HTTPS and collect console messages and request URLs. Illustrative example:

```javascript
const mixedContentMessages = [];
const insecureSubresources = [];

page.on("console", message => {
  if (/mixed content/i.test(message.text())) {
    mixedContentMessages.push(message.text());
  }
});

page.on("request", request => {
  const url = request.url();

  if (url.startsWith("http://")) {
    insecureSubresources.push({
      url,
      resourceType: request.resourceType(),
      isNavigation: request.isNavigationRequest()
    });
  }
});

await page.goto("https://app.example.test", {
  waitUntil: "networkidle"
});

expect(mixedContentMessages).toEqual([]);
expect(insecureSubresources).toEqual([]);
```

This is a test skeleton that should be adapted to your application. If the product has clickable HTTP navigation links, do not treat unclicked links as loaded subresources; the test should record actual requests and distinguish main-frame navigation from iframes/subresources. Browsers can block requests before emitting the request event, so Console messages and Network inspection remain essential evidence to collect.

### 11.3. Test across multiple application states

Run tests on:

- unauthenticated and authenticated pages;
- dashboard, editor, upload, download, and settings pages;
- feature flags toggled on/off;
- routes with widgets, analytics, chat, or video;
- login, logout, and session expiration redirects;
- error pages returned by the application and CDN.

HTTP URLs may only appear when a user opens a specific feature or loads data returned by an API. Testing only the homepage is insufficient.

### 11.4. Monitoring changes after release

Record browser/version, route, request URL, initiator, and release. When new mixed content appears:

1. Identify the source generating the URL.
2. Verify whether the host has an HTTPS endpoint.
3. Fix the dependency or configuration.
4. Re-run browser tests.
5. Monitor Console/Network in staging and production per your organization's monitoring policy.

Do not automatically allowlist or disable browser protections to make CI pass.

## 12. Checklist for eliminating active mixed content

Before releasing, confirm:

1. **HTTPS documents:** all sensitive and public routes are served over HTTPS with valid TLS.
2. **Scripts:** no scripts or modules are loaded over HTTP.
3. **Stylesheets/fonts:** CSS, `@import`, fonts, and secondary URLs use HTTPS.
4. **Frames/objects:** iframes and embedded content use HTTPS, with appropriate framing policies.
5. **APIs:** fetch, XHR, EventSource, and dynamic endpoints use HTTPS.
6. **WebSockets/workers:** use WSS and secure worker scripts; check imported dependencies.
7. **Redirects:** no HTTPS responses redirect to HTTP.
8. **Dynamic URLs:** check URLs from APIs, CMS, configs, databases, and feature flags.
9. **Third parties:** verify vendors support HTTPS with valid certificates; remove unused dependencies.
10. **Passive content:** ensure images/audio/video are upgraded or loaded over HTTPS; do not rely on auto-upgrade.
11. **CSP:** use `upgrade-insecure-requests` during migration if appropriate; do not treat it as a substitute for fixing URLs.
12. **HSTS:** deploy per host; only enable `includeSubDomains`/preload when all subdomains are ready.
13. **DevTools:** Console has no remaining active mixed content; Network has no unintended HTTP subresources.
14. **CI:** static search and browser automation run on critical routes.
15. **Browser coverage:** test browsers/versions in the support matrix and real user environments.
16. **Origin trust:** do not serve untrusted content over HTTP or on sensitive origins; maintain origin separation for uploads/previews.
17. **Regression:** add checks when changing CDNs, SDKs, asset manifests, reverse proxies, or API gateways.

## 13. Self-check questions

**Question 1.** An HTTPS page loads JavaScript over HTTP. How do modern browsers typically handle it?  
**Answer:** Block the request as active/blockable mixed content.

**Question 2.** Why is HTTP JavaScript more dangerous than an HTTP image?  
**Answer:** JavaScript can execute within the page's origin context; images generally do not directly alter logic and may be auto-upgraded by the browser.

**Question 3.** Does a valid CORS header allow an HTTP fetch from an HTTPS page?  
**Answer:** No. Mixed content checking is independent of CORS.

**Question 4.** Does `mode: "no-cors"` bypass mixed content protection?  
**Answer:** No. It only restricts which responses a script can read.

**Question 5.** An HTTP image is automatically switched to HTTPS but fails to load. What are the possible causes?  
**Answer:** The browser upgraded the URL; the HTTPS endpoint does not exist, has a certificate error, or does not serve the corresponding resource.

**Question 6.** Does `upgrade-insecure-requests` automatically install TLS on a third-party host?  
**Answer:** No. It only upgrades the scheme; the host must still serve valid HTTPS.

**Question 7.** Does HSTS for `app.example.test` automatically protect `cdn.vendor.test`?  
**Answer:** No. HSTS applies per host and the declared subdomain scope.

**Question 8.** Can an HTTPS endpoint redirecting to HTTP cause mixed content?  
**Answer:** Yes. The browser checks the target URL after the redirect.

**Question 9.** Why should you avoid using localhost to test mixed content?  
**Answer:** Localhost/loopback may be treated by browsers as potentially trustworthy; results are not fully representative of real websites.

**Question 10.** Which tools confirm that the browser actually blocks active mixed content?  
**Answer:** Browser DevTools Console/Network and browser automation on an HTTPS page; curl only checks responses and redirects.

## 14. Key takeaways

Active mixed content is an insecure resource or connection requested from a secure document. Scripts, stylesheets, iframes, fetch/XHR, workers, fonts, and WebSockets are groups to inspect carefully; modern browsers typically block them. Less active content like images/audio/video may be automatically upgraded to HTTPS, but requests still fail if the HTTPS endpoint does not work.

SOP and CORS do not allow bypassing mixed content protection. Fix issues by migrating URLs, APIs, WebSockets, CDNs, and redirects to HTTPS; use `upgrade-insecure-requests` as a migration tool and HSTS for ready hosts; and verify with DevTools, a test matrix, and browser automation. **The goal is to eliminate active HTTP requests in secure documents, not merely to silence warnings with a directive.**

### References

- [MDN — Mixed content](https://developer.mozilla.org/en-US/docs/Web/Security/Mixed_content).
- [MDN — Blockable mixed content](https://developer.mozilla.org/en-US/docs/Web/Security/Mixed_content#blockable_content).
- [MDN — CSP upgrade-insecure-requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Security-Policy/upgrade-insecure-requests).
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security).
- [W3C — Mixed Content](https://www.w3.org/TR/mixed-content/).
- [W3C — Content Security Policy Level 3](https://www.w3.org/TR/CSP3/).
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html).
