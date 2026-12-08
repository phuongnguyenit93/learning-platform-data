# The nosniff Header: Preventing Browsers from Guessing MIME Types

**Chapter:** Security headers  
**Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyzes security boundaries between the browser, origin, cookies, and web applications to understand Same-Origin Policy (SOP), CORS, and isolation mechanisms; practices defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

`X-Content-Type-Options: nosniff` is an HTTP response header that instructs the browser to respect the MIME type declared by the server rather than guessing a different content type in contexts defined by the specification. This header is especially important for JavaScript and CSS: when a response includes `nosniff`, the browser enforces strict MIME checking and blocks scripts or stylesheets if `Content-Type` is not an allowed type for that request.

If a server returns a JavaScript file with `Content-Type: text/plain`, while a page loads the file using a `<script src>` tag, the browser can refuse to execute the file when the response carries `X-Content-Type-Options: nosniff`. This helps prevent certain MIME confusion scenarios, such as user-uploaded files being served with an inappropriate content type and interpreted by the browser as executable code or active content.

`nosniff` does not fix incorrect MIME types, does not sanitize HTML, does not replace CSP, and does not guarantee that all content types cannot be interpreted differently. The server must still send the accurate `Content-Type` for every response, isolate user content from the application origin when necessary, and test real file-loading flows.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain MIME types and why browsers sometimes attempt to guess content types.
2. Describe the role of `X-Content-Type-Options: nosniff` and its scope of impact.
3. Configure accurate `Content-Type` headers for JavaScript, CSS, HTML, JSON, images, fonts, and downloads.
4. Understand strict MIME checking for script and style request destinations.
5. Identify risks when a server serves uploads, static assets, or APIs with inaccurate MIME types.
6. Verify headers using `curl`, DevTools, browser tests, and integration tests.
7. Design a test matrix proving valid-MIME files load and wrong-MIME files are blocked in their corresponding contexts.
8. Combine `nosniff` with CSP, `Content-Disposition`, origin separation, and related security headers.

## 2. What is a MIME type?

A MIME type (media type) describes the format of HTTP response content. Servers typically send it via the `Content-Type` header. Examples:

| Content | Common Content-Type |
| --- | --- |
| HTML | `text/html; charset=utf-8` |
| JavaScript | `text/javascript` |
| CSS | `text/css` |
| JSON | `application/json` |
| PNG | `image/png` |
| JPEG | `image/jpeg` |
| SVG | `image/svg+xml` |
| WOFF2 font | `font/woff2` |
| PDF | `application/pdf` |
| Plain text | `text/plain; charset=utf-8` |
| Unknown binary data | `application/octet-stream` |

A MIME type takes the form `type/subtype`, optionally followed by parameters such as `charset`. Browsers combine this information with the request destination, context, response payload, and web platform rules to decide how to handle the data.

For example, the same byte sequence can be served as different types:

- `text/plain`: displayed as plain text.
- `text/html`: parsed as an HTML document.
- `application/json`: processed as JSON in APIs or downloads.
- `application/octet-stream`: typically denotes generic binary data rather than a specific display format.

Declaring the MIME type is the server's responsibility. File extensions like `.js`, `.css`, or `.png` are helpful signals when configuring static servers, but they do not replace the response header.

### 2.1. What is MIME sniffing?

MIME sniffing is the process where a browser inspects a portion of a response's bytes to guess its content type when server-supplied metadata is missing, ambiguous, or in contexts where sniffing is allowed. This historical behavior helped display web content when servers had incomplete MIME configurations, but it also introduces security risk if content is interpreted as a more dangerous type than intended.

For instance, an application lets users upload text files, but the server returns an incorrect `Content-Type`. If the browser sniffs the payload as HTML in a context capable of parsing documents, user-controlled data can become active markup. Exact risk depends on response type, browser, how the URL is opened, and origin/cookie policies.

Never rely on the browser "probably figuring it out" from file contents. Declare accurate MIME types and use `nosniff` so the browser does not switch to a different interpretation in protected contexts.

### 2.2. Why can MIME confusion become a security issue?

An uploaded file may be stored and served back over HTTP. If the server sends the wrong MIME type, the browser may process the content differently from the application's intent.

Example risk path:

```mermaid
flowchart TD
  A["User uploads content"] --> B["Server stores file"]
  B --> C["Static server returns wrong or missing Content-Type"]
  C --> D["Browser interprets response according to context"]
  D --> E["Content unintentionally parsed as HTML/script/style"]
  E --> F["May lead to script execution or spoofed UI"]
  G["Accurate Content-Type + nosniff"] --> H["Reduces MIME confusion in supported contexts"]
  H --> I["Combine origin isolation, CSP, and download policy"]
```

This is a risk category concerning how browsers interpret responses. It differs from a user downloading a malicious file to disk and opening it with a desktop app; `nosniff` is not an antivirus and does not scan files.

## 3. The X-Content-Type-Options Header

### 3.1. Syntax

The value used is `nosniff`:

```http
X-Content-Type-Options: nosniff
```

This is a response header. The server sends it with responses for resources needing protection, such as HTML documents, JavaScript, CSS, API responses, or uploaded files. It can be configured at the application, web server, reverse proxy, or CDN, though you must inspect the final response received by the browser.

There are no `true`, `false`, or `on` values to toggle it. Use the exact token `nosniff`. Do not send the header repeatedly; configuring it at multiple layers can produce duplicate headers or make the configuration source hard to identify.

### 3.2. What does the header do?

In specified contexts, `nosniff` prevents the browser from MIME-sniffing the response and requires the MIME type to match the request type. Key checks include:

- For a **script** request destination, the browser blocks responses whose MIME type is not a recognized JavaScript MIME type.
- For a **style** request destination, the browser blocks stylesheet responses if the MIME type is not `text/css` under strict MIME checking.
- Some browsers also apply additional protections preventing cross-origin HTML/XML/JSON responses from being read as other data types; details vary by browser and mechanisms such as CORB. Do not extrapolate this into a guarantee that every response type is blocked from sniffing in all contexts.

Therefore, testing `nosniff` should focus on actual responses and request destinations. Merely seeing the header in the Network tab does not prove the browser enforced it properly.

### 3.3. What nosniff does not do

`nosniff` does not:

- inspect whether a file contains malware;
- sanitize or escape HTML;
- block legitimate JavaScript on a page;
- replace CSP `script-src` or `style-src`;
- replace CORS, CORP, COEP, or SOP;
- convert an incorrect MIME type into the correct one;
- guarantee an uploaded file is downloaded instead of displayed;
- prevent users from downloading and opening a file in another application.

Treat it as a control over how browsers interpret responses, used alongside accurate MIME configuration and content delivery policies.

## 4. Strict MIME checking for scripts and stylesheets

### 4.1. JavaScript

Example of a valid JavaScript response:

```http
HTTP/1.1 200 OK
Content-Type: text/javascript
X-Content-Type-Options: nosniff

console.log("script loaded");
```

When a page loads the file via:

```html
<script src="/assets/app.js"></script>
```

the browser sees a `script` request destination. The `text/javascript` MIME type is valid, so the file can execute if other policies such as CSP permit it.

Example of an invalid response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
X-Content-Type-Options: nosniff

console.log("script loaded");
```

Even though the body looks like JavaScript, the browser must refuse to execute this response as a script due to the incompatible MIME type. Console typically logs a strict MIME type checking error.

### 4.2. CSS

Stylesheets should be served with `Content-Type: text/css`:

```http
HTTP/1.1 200 OK
Content-Type: text/css
X-Content-Type-Options: nosniff

body { color: teal; }
```

Page loads:

```html
<link rel="stylesheet" href="/assets/site.css">
```

If the server returns `text/plain` or any MIME type other than `text/css` alongside `nosniff`, the browser blocks the stylesheet. This can cause the UI to lose styling; fix the MIME mapping at the static server or CDN.

### 4.3. Valid JavaScript MIME types

Browsers accept a set of JavaScript MIME types defined by the web platform, including the modern `text/javascript` and several legacy MIME types. For new deployments, prefer `text/javascript` for consistency. Never invent custom MIME types for script files.

If a server serves JavaScript with `text/plain`, `text/html`, or `application/octet-stream`, fix the server configuration instead of removing `nosniff`. When a script response is blocked, check the URL, redirects, actual response, `Content-Type`, and headers emitted by the CDN/proxy.

## 5. Accurate Content-Type for other response types

### 5.1. JSON APIs

APIs returning JSON should declare:

```http
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
```

Clients using `fetch()` can read the response and parse it with `response.json()`. `nosniff` does not replace schema validation, authorization, or output encoding. When JSON is rendered into the DOM, still use safe sinks; JSON data may contain user-controlled content.

Do not serve JSON with `text/html` just to make browser viewing easier. Nor should you serve HTML as `application/json` expecting `nosniff` to make it harmless data.

### 5.2. HTML documents

HTML pages require `Content-Type: text/html; charset=utf-8`. The `nosniff` header should be sent with HTML responses, though it is not an HTML sanitizer and does not replace CSP. If the application renders user content, context-appropriate encoding/sanitization is still required.

### 5.3. Images, fonts, and media

Static servers must map file extensions or storage metadata to the appropriate MIME type. Examples:

- PNG: `image/png`.
- JPEG: `image/jpeg`.
- WebP: `image/webp`.
- SVG: `image/svg+xml`.
- WOFF2: `font/woff2`.
- MP4: `video/mp4`.

Do not serve every asset as `text/plain` or `application/octet-stream` just to avoid managing MIME mappings. Wrong MIME types can prevent assets from loading or displaying properly; `nosniff` makes such misconfigurations surface clearly.

### 5.4. File downloads and user-uploaded content

This area requires attention because user-controlled content can include HTML, SVG, or other active formats.

If the business requirement is only for users to download the file, consider:

```http
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="user-file.bin"
X-Content-Type-Options: nosniff
```

`Content-Disposition: attachment` instructs the browser to handle the response as a downloadable file rather than rendering it inline normally. `application/octet-stream` is a generic MIME type for binary data. Combining it with `nosniff` helps prevent browsers from misinterpreting the response.

If the product needs image previews, validate the format using a trusted parser, enforce size limits, decode, and re-encode to an allowed raster format. Do not trust client-sent file extensions or `Content-Type`. SVGs can contain active elements; do not render user-uploaded SVGs inline on the application origin without dedicated handling design.

### 5.5. Uploads should not be served from a sensitive application origin

A strong control is serving user files from a separate origin that does not share authentication cookies with the main application. If users can upload HTML or SVG, opening them directly on the same origin as the app can lead to stored XSS or UI spoofing even if the response includes `nosniff`.

Separate origins, use `attachment` downloads where appropriate, validate/re-encode files, and apply a dedicated CSP for previewed content. `nosniff` is a defense-in-depth layer, not the sole defense for serving untrusted files.

## 6. Configuring the header in applications and web servers

### 6.1. Node.js HTTP server

Example helper to attach the header to responses:

```javascript
function setSecurityHeaders(res) {
  res.setHeader("X-Content-Type-Options", "nosniff");
}

function sendJson(res, status, data) {
  setSecurityHeaders(res);
  res.statusCode = status;
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.end(JSON.stringify(data));
}
```

Centralizing headers avoids missing endpoints, though you must still check special routes, static files, redirects, and error responses. Do not overwrite a `Content-Type` already determined by static middleware with a generic value.

### 6.2. Express

Global middleware can be added:

```javascript
app.use((req, res, next) => {
  res.setHeader("X-Content-Type-Options", "nosniff");
  next();
});
```

Place this middleware before routes and static middleware so the header is present on responses. Check error-handling middleware, download routes, and proxies/CDNs to ensure the header is not dropped. Static middleware must still emit the right MIME type per file.

### 6.3. Nginx

Configuration example:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    add_header X-Content-Type-Options "nosniff" always;

    location /assets/ {
        root /srv/app/public;
    }
}
```

The `always` keyword ensures the header is added even on status codes outside `add_header`'s default set. Note Nginx `add_header` inheritance rules across contexts: an `add_header` in a nested `location` can alter inheritance from the `server` block depending on configuration/version. Test the live response after reloading.

### 6.4. CDNs, reverse proxies, and multi-layer configuration

An application may add headers at the app, ingress, reverse proxy, and CDN. Avoid configuring different values in multiple places or emitting duplicate headers. Designate one primary layer as responsible, then inspect final responses from both the edge and origin.

Do not test only the homepage. Static assets may be served separately by a CDN; uploaded files may route through a storage gateway; APIs and error responses may use separate middleware. Inventory by response type and route.

## 7. Combining nosniff with other protections

| Mechanism | Role | Relationship to nosniff |
| --- | --- | --- |
| CSP `script-src` / `style-src` | Controls sources and loading/execution of scripts and styles | Complements allowed-content control; does not fix MIME mapping |
| `Content-Disposition: attachment` | Suggests downloading file instead of inline rendering | Useful for user files not requiring preview |
| Origin isolation | Separates untrusted content from app cookies and privileges | Limits impact if active files are opened |
| CORP / COEP | Controls certain cross-origin embedding and cross-origin isolation requirements | Separate policy from MIME checking |
| CORS | Controls cross-origin JavaScript read access to responses | Does not replace `nosniff` and does not fix MIME types |
| Output encoding / sanitizer | Protects when rendering data into HTML/DOM | Handles content prior to sinks; `nosniff` does not do this |
| `X-Frame-Options` / CSP `frame-ancestors` | Controls whether a page can be framed | Clickjacking protection, not MIME checking |

For example, CSP `script-src` restricts where scripts can be loaded from, while `nosniff` checks the MIME type of script responses. A script from an allowlisted host served as `text/plain` must still be rejected by strict MIME checking. Conversely, a JavaScript response with the right MIME type does not imply the source is trustworthy; CSP and supply-chain controls remain necessary.

## 8. Test matrix for the nosniff header

Testing should verify both the header and browser behavior. Confirming the server emits `X-Content-Type-Options: nosniff` is not enough; you must prove accurate MIME types are declared and wrong-MIME script/style requests are rejected.

| ID | Request/response | Expected result |
| --- | --- | --- |
| NS-01 | HTML document with `text/html` and `nosniff` | Page renders normally |
| NS-02 | JavaScript with `text/javascript` and `nosniff` | Script loads and executes if CSP allows |
| NS-03 | JavaScript returning `text/plain` and `nosniff` | Browser blocks script due to strict MIME checking |
| NS-04 | CSS returning `text/css` and `nosniff` | Stylesheet is applied |
| NS-05 | CSS returning `text/plain` and `nosniff` | Browser blocks stylesheet |
| NS-06 | JSON API returning `application/json` and `nosniff` | Fetch reads and parses JSON normally |
| NS-07 | JSON API returning wrong MIME | Client/test catches contract violation; do not assume `nosniff` fixes response |
| NS-08 | HTML upload served as `attachment` + `octet-stream` + `nosniff` | Browser handles as download per `Content-Disposition` |
| NS-09 | SVG/HTML upload opened inline on app origin | Architecture must reject or isolate; do not treat `nosniff` as sufficient |
| NS-10 | Static file via CDN | Header and MIME mapping match defined policy |
| NS-11 | Redirect to asset | Final response has accurate `Content-Type` and `nosniff` |
| NS-12 | 404/500 HTML response | Includes `nosniff` if policy applies; `Content-Type` remains accurate |
| NS-13 | File extension mismatches content | Server rejects or normalizes in upload pipeline; does not trust extension |
| NS-14 | Different target browsers | Script/style strict MIME behavior verified across support matrix |
| NS-15 | CSP blocks script source despite valid MIME | Script remains blocked by CSP; proves layers operate independently |

### 8.1. Checking headers with curl

Retrieve response headers for each resource type:

```bash
curl -sS -D - -o /dev/null https://app.example.test/
curl -sS -D - -o /dev/null https://app.example.test/assets/app.js
curl -sS -D - -o /dev/null https://app.example.test/assets/site.css
curl -sS -D - -o /dev/null https://app.example.test/api/profile
curl -sS -D - -o /dev/null https://app.example.test/uploads/file
```

For each response, check:

- `X-Content-Type-Options` has a single value `nosniff`.
- `Content-Type` matches the actual data type.
- Redirects and final responses include expected headers.
- Static assets, APIs, downloads, and error responses are not missed.
- Headers behind CDN/proxy match the origin-configured policy.

`curl` does not simulate browser MIME checking. It only verifies response headers and bodies; browser testing remains mandatory.

### 8.2. Checking with DevTools

In Network:

1. Select a script or stylesheet request.
2. Open Response Headers and confirm `Content-Type` and `X-Content-Type-Options`.
3. Check the request destination in the request details if shown by DevTools.
4. Open Console to observe strict MIME type checking errors when the server returns the wrong type.
5. Verify that valid-MIME scripts/styles continue working and wrong-MIME files are not applied.
6. If an asset is blocked, check CSP, mixed content, CORS, network errors, and response status before attributing it to `nosniff`.

Do not treat a standalone screenshot of headers as complete proof. Record URL, status, MIME type, `nosniff`, browser/version, and rendering/execution outcome.

### 8.3. Integration tests for the response contract

Responses can be verified with a server-side test runner:

```javascript
const response = await fetch("http://localhost:3000/assets/app.js");

assert.equal(response.status, 200);
assert.equal(
  response.headers.get("x-content-type-options"),
  "nosniff"
);
assert.match(
  response.headers.get("content-type") || "",
  /^text\/javascript\b/i
);
```

For stylesheets, change the MIME assertion to `text/css`. For JSON endpoints, assert `application/json`. These tests validate the server contract; browser automation is still needed to prove strict MIME behavior.

## 9. Lab: verifying strict MIME checking in the browser

The lab uses built-in Node.js modules and runs at `http://localhost:3000`. The test page loads one valid-MIME script, one wrong-MIME script, one valid-MIME stylesheet, one wrong-MIME stylesheet, and calls a JSON endpoint.

Expected observations:

- The `text/javascript` script loads and updates its marker.
- The `text/plain` script is blocked due to `nosniff`.
- The `text/css` CSS is applied.
- The `text/plain` CSS is blocked.
- The `application/json` JSON is still fetched and parsed.
- The file download uses `application/octet-stream` and `Content-Disposition: attachment`.

### 9.1. Create the server

Create `nosniff-lab.mjs`:

```javascript
import { createServer } from "node:http";

function send(res, status, contentType, body, extraHeaders = {}) {
  res.writeHead(status, {
    "Content-Type": contentType,
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-store",
    ...extraHeaders
  });
  res.end(body);
}

const page = `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>nosniff lab</title>
  <link rel="stylesheet" href="/assets/good.css">
  <link rel="stylesheet" href="/assets/wrong.css">
</head>
<body>
  <h1>Header nosniff lab</h1>

  <h2>JavaScript</h2>
  <p id="goodScript">Good script: not loaded</p>
  <p id="wrongScript">Wrong MIME script: not loaded</p>
  <script src="/assets/good.js"></script>
  <script src="/assets/wrong.js"></script>

  <h2>Stylesheet</h2>
  <p id="goodStyle">Good CSS should add a green border.</p>
  <p id="wrongStyle">Wrong MIME CSS should not add a red border.</p>

  <h2>JSON API</h2>
  <pre id="apiState">Loading...</pre>

  <p><a href="/download">Download sample binary file</a></p>

  <script>
    fetch("/api/data")
      .then(response => {
        if (!response.ok) throw new Error("API request failed");
        return response.json();
      })
      .then(data => {
        document.querySelector("#apiState").textContent =
          JSON.stringify(data, null, 2);
      })
      .catch(error => {
        document.querySelector("#apiState").textContent = error.message;
      });
  </script>
</body>
</html>`;

const server = createServer((req, res) => {
  if (req.method === "GET" && req.url === "/") {
    return send(res, 200, "text/html; charset=utf-8", page);
  }

  if (req.method === "GET" && req.url === "/assets/good.js") {
    return send(res, 200, "text/javascript; charset=utf-8",
      'document.querySelector("#goodScript").textContent = "Good script: executed";');
  }

  if (req.method === "GET" && req.url === "/assets/wrong.js") {
    return send(res, 200, "text/plain; charset=utf-8",
      'document.querySelector("#wrongScript").textContent = "Wrong MIME script: executed";');
  }

  if (req.method === "GET" && req.url === "/assets/good.css") {
    return send(res, 200, "text/css; charset=utf-8",
      "#goodStyle { border: 3px solid green; padding: 8px; }");
  }

  if (req.method === "GET" && req.url === "/assets/wrong.css") {
    return send(res, 200, "text/plain; charset=utf-8",
      "#wrongStyle { border: 8px solid red; padding: 8px; }");
  }

  if (req.method === "GET" && req.url === "/api/data") {
    return send(res, 200, "application/json; charset=utf-8",
      JSON.stringify({ status: "ok", message: "JSON response served with nosniff" }));
  }

  if (req.method === "GET" && req.url === "/download") {
    return send(res, 200, "application/octet-stream",
      Buffer.from("Sample user download\n", "utf8"), {
        "Content-Disposition": 'attachment; filename="sample.bin"'
      });
  }

  return send(res, 404, "text/plain; charset=utf-8", "Not found");
});

server.listen(3000, () => {
  console.log("Open http://localhost:3000");
});
```

Run:

```bash
node nosniff-lab.mjs
```

### 9.2. Observe results

Open `http://localhost:3000` in the browser:

1. `goodScript` changes to `Good script: executed`.
2. `wrongScript` remains `Wrong MIME script: not loaded`.
3. `goodStyle` gets a green border.
4. `wrongStyle` does not get a red border.
5. The JSON endpoint displays the object in the API section.
6. Click the download link to download `sample.bin`.

Open DevTools → Network, select each request, and confirm:

| URL | Content-Type | X-Content-Type-Options | Result |
| --- | --- | --- | --- |
| `/assets/good.js` | `text/javascript` | `nosniff` | Script executed |
| `/assets/wrong.js` | `text/plain` | `nosniff` | Script blocked |
| `/assets/good.css` | `text/css` | `nosniff` | CSS applied |
| `/assets/wrong.css` | `text/plain` | `nosniff` | CSS blocked |
| `/api/data` | `application/json` | `nosniff` | JSON parsed successfully |
| `/download` | `application/octet-stream` | `nosniff` | File downloaded |

Console should show strict MIME type checking errors for the wrong-MIME script and stylesheet. Exact wording varies by browser.

### 9.3. Verify with curl

In another terminal:

```bash
curl -sS -D - -o /dev/null http://localhost:3000/assets/good.js
curl -sS -D - -o /dev/null http://localhost:3000/assets/wrong.js
curl -sS -D - -o /dev/null http://localhost:3000/assets/good.css
curl -sS -D - -o /dev/null http://localhost:3000/assets/wrong.css
curl -sS -D - -o /dev/null http://localhost:3000/api/data
curl -sS -D - -o /dev/null http://localhost:3000/download
```

Verify the headers in each response match the table above. `curl` does not execute scripts or CSS; only a browser demonstrates strict MIME checking.

### 9.4. Clean up the lab

Stop the server with Ctrl+C. The lab runs only on localhost, handles no real user data, and must not be exposed to the Internet. In real applications, fix MIME mappings and upload policies rather than intentionally serving wrong MIME types.

## 10. Common limitations and misconceptions

**"With `nosniff`, browsers cannot parse HTML from uploaded files."** False. If the server declares `Content-Type: text/html`, that is the proper MIME type for an HTML document; the browser still parses it as HTML. `nosniff` is not a sanitizer and does not neutralize active content served with a valid MIME type.

**"Only `nosniff` is needed, not `Content-Type`."** False. `nosniff` does not guess or repair the right MIME type for the application. The server must send accurate `Content-Type` headers per response.

**"Files ending in `.js` are definitely JavaScript."** False. Extensions can be wrong or user-supplied. The server must control asset builds and upload pipelines; never trust client-provided filenames or headers.

**"If a script is blocked, it must be due to `nosniff`."** False. CSP, CORS, mixed content, network errors, redirects, status codes, and other MIME policies can also prevent scripts from loading. Inspect response headers and Console.

**"`nosniff` replaces CSP."** False. `nosniff` checks MIME types in specific contexts; CSP controls sources and execution permissions for scripts, styles, and many resource types.

**"`nosniff` scans for malicious files."** False. The header does not analyze viruses, macros, exploits, or file contents. Dedicated upload scanning or file processing is needed if required by the business.

**"All files can just be served as `application/octet-stream`."** False. That breaks MIME semantics for images, fonts, CSS, JavaScript, and resources browsers must process. Choose accurate MIME types; use `octet-stream` for generic binary data or appropriate download flows.

**"The header on the homepage protects static assets and uploads too."** False. Each response may be served by a different layer. Assets, APIs, downloads, redirects, and error responses must be verified individually.

**"`nosniff` protects HTML uploads on the same origin."** False. If the response is declared `text/html`, the browser parses HTML. Use a separate origin, `Content-Disposition: attachment`, file validation/re-encoding, and dedicated preview CSPs.

### 10.1. Key example: valid MIME but still active content

Suppose a user uploads an HTML file containing user-controlled content. The server returns:

```http
Content-Type: text/html; charset=utf-8
X-Content-Type-Options: nosniff
```

The browser sees `text/html` and can parse it as an HTML document. This is not a MIME mismatch, so `nosniff` is not a mechanism that prevents that content from running. If the URL shares the application's origin, the content can run with that origin's privileges. Therefore, never serve untrusted HTML/SVG inline on an origin holding sessions and sensitive data.

## 11. Checklist for implementing the nosniff Header

Before release, confirm:

1. **Global header:** `X-Content-Type-Options: nosniff` is included on appropriate responses.
2. **MIME mapping:** JavaScript uses `text/javascript`, CSS uses `text/css`, JSON uses `application/json`, and other file types carry accurate MIME types.
3. **Static assets:** verify responses from static servers/CDNs, not only HTML responses.
4. **Script strict check:** valid-MIME scripts run; wrong-MIME scripts are blocked by the browser in `nosniff` tests.
5. **Style strict check:** valid `text/css` stylesheets apply; wrong-MIME stylesheets are blocked.
6. **API contract:** JSON endpoints carry the right `Content-Type` and clients parse per schema.
7. **Upload validation:** never trust client extensions, filenames, or `Content-Type`; validate contents with an appropriate parser.
8. **Download policy:** files not requiring preview are served with `Content-Disposition: attachment` and appropriate MIME types.
9. **Origin isolation:** user-generated HTML/SVG content is separated from sensitive application origins.
10. **CSP:** maintain CSP to control script/style sources; `nosniff` does not replace CSP.
11. **Errors/redirects:** inspect 3xx, 4xx, 5xx, login redirects, and final responses.
12. **Proxy/CDN:** verify headers and MIME types behind all deployment layers.
13. **Browser coverage:** test browsers/versions in the support matrix using Network and Console.
14. **Regression:** automate header and MIME mapping tests when changing build pipelines, static servers, or upload/download routes.

## 12. Self-check questions

**Question 1.** Which header enables `nosniff` mode?  
**Answer:** `X-Content-Type-Options: nosniff`.

**Question 2.** Which MIME type should JavaScript loaded by a `<script>` element have?  
**Answer:** Use `text/javascript` for new deployments; browsers also accept several legacy JavaScript MIME types.

**Question 3.** How is a script response with `Content-Type: text/plain` and `nosniff` handled?  
**Answer:** The browser blocks the response when the request destination is `script` due to strict MIME checking.

**Question 4.** Which MIME type do stylesheets require?  
**Answer:** `text/css`.

**Question 5.** Does `nosniff` automatically repair an incorrect `Content-Type`?  
**Answer:** No. The server must configure accurate MIME types.

**Question 6.** Is an HTML file served with `Content-Type: text/html` and `nosniff` converted to plain text?  
**Answer:** No. The browser still parses it as HTML; `nosniff` is not a sanitizer.

**Question 7.** Why should sensitive uploaded files be served from a separate origin?  
**Answer:** So active user-controlled content does not run inside the origin holding the main application's sessions/cookies and privileges.

**Question 8.** Does `nosniff` replace CSP `script-src`?  
**Answer:** No. `nosniff` checks MIME types in certain contexts; CSP controls sources and permissions for loading/executing resources.

## 13. Core Takeaways

`X-Content-Type-Options: nosniff` instructs browsers not to MIME-sniff in specified contexts and enforces strict MIME checking for script and style requests. JavaScript requires a valid MIME type and CSS requires `text/css`; responses with wrong MIME types are blocked rather than interpreted as the intended resource.

Deploy `nosniff` alongside accurate `Content-Type` headers, inspect responses behind CDNs/proxies, and test in real browsers. For user-uploaded files, combine format validation, re-encoding when appropriate, `Content-Disposition: attachment`, and separate origins for active content. **`nosniff` reduces MIME confusion; it does not sanitize content and does not replace CSP or upload security.**

### References

- [MDN — X-Content-Type-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Content-Type-Options).
- [MDN — MIME types](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/MIME_types).
- [WHATWG — Fetch Standard: X-Content-Type-Options](https://fetch.spec.whatwg.org/#x-content-type-options-header).
- [WHATWG — MIME Sniffing Standard](https://mimesniff.spec.whatwg.org/).
- [OWASP — HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html).
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).
