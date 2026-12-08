# nosniff

> **Chapter:** Content type  
> **Topic:** nosniff  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms. Practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, security headers, and empirical behavior verification.

## Learning Objectives

After this lesson, you can:

1. Explain MIME types and why browsers may sniff response content.
2. Describe the effect of the `X-Content-Type-Options: nosniff` response header.
3. Distinguish MIME types for HTML, JavaScript, CSS, JSON, images, and downloads.
4. Understand how browsers apply strict MIME checking to scripts and stylesheets.
5. Configure `Content-Type` and `nosniff` consistently across servers, CDNs, and object storage.
6. Serve uploaded files safely, preventing untrusted content from being interpreted as active content.
7. Diagnose MIME type errors in DevTools and response headers.
8. Test behavior with a local lab and recognize the limitations of `nosniff`.

## 1. What is a MIME type?

A MIME type describes the data type of a representation. In an HTTP response, the server typically sends the `Content-Type` header so the browser knows whether the body is HTML, JavaScript, CSS, JSON, an image, audio, video, or another format.

Example:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html>
<html lang="en">...</html>
```

Some common MIME types:

| Content | Common Content-Type |
|---|---|
| HTML | `text/html; charset=utf-8` |
| JavaScript | `text/javascript` |
| CSS | `text/css` |
| JSON | `application/json` |
| XML | `application/xml` or specialized XML type |
| Plain text | `text/plain; charset=utf-8` |
| PNG | `image/png` |
| JPEG | `image/jpeg` |
| SVG | `image/svg+xml` |
| PDF | `application/pdf` |
| WebAssembly | `application/wasm` |
| Unknown binary | `application/octet-stream` |

MIME type is metadata provided by the server. The browser uses it together with the request destination, Fetch/HTML rules, and security checks to decide how to process the body. File extensions alone are insufficient to determine content safety: a file with a `.jpg` extension can still contain HTML or invalid image data.

### 1.1. Request and response Content-Type

The two headers serve different purposes:

- Request `Content-Type` describes the format of the body the client is sending, such as JSON or `multipart/form-data`.
- Response `Content-Type` describes the format of the body the server is returning, such as `application/json` or `text/html`.

`X-Content-Type-Options: nosniff` is a response header. It directs the browser not to guess certain response types in order to process them as scripts or stylesheets when the MIME type is inappropriate. It does not validate request MIME types and does not replace server-side upload data validation.

### 1.2. MIME type must match actual content

If the server returns JavaScript but declares `text/plain`, the browser may refuse to execute it depending on request type and strict MIME checks. If the server returns JSON but declares `text/html`, the browser may interpret the body as HTML when a user navigates directly to the URL.

Always set `Content-Type` based on the actual representation, not solely on the filename or client-sent values. For unknown data, `application/octet-stream` is a better choice than guessing HTML or JavaScript.

## 2. What is MIME sniffing?

MIME sniffing is the process where the browser analyzes part of a response's content to guess the data type when `Content-Type` is missing, ambiguous, or inappropriate for the context. Sniffing historically helped compatibility with older servers that sent incorrect MIME types or omitted the header.

However, guessing can create unexpected security boundaries. A response that the application considers plain text or binary may be interpreted by the browser as HTML or script if served in the right context.

Example risk:

1. A user uploads a file containing HTML, and the server saves it under a name that looks like an image or text.
2. The server serves the file with an incorrect or missing `Content-Type`.
3. An attacker tricks a victim into opening the file URL on the same origin as the application.
4. The browser may interpret the content dangerously if MIME handling and other controls do not block it.

The exact impact depends on the browser, MIME type, request destination, how the file is navigated to, and other security controls. Not every response missing `Content-Type` automatically executes as script.

## 3. X-Content-Type-Options: nosniff

This header has the form:

```http
X-Content-Type-Options: nosniff
```

The `nosniff` value instructs the browser not to use MIME sniffing to turn a response with an inappropriate MIME type into a script or stylesheet resource in standardized cases. It helps reduce the risk of untrusted content being executed merely because the browser guessed the wrong response type.

Set the header on responses served by the application, especially:

- JavaScript and CSS.
- JSON/API responses.
- Uploaded files or user-supplied content.
- Pages and endpoints that can be navigated to or embedded.
- Static assets distributed via CDNs or object storage.

A common response configuration:

```http
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
```

The header must be sent on the actual response received by the browser. Configuring it on the application server while a CDN strips it, or leaving an upload route without the header, still leaves a gap.

### 3.1. nosniff is not a general-purpose content filter

`nosniff` does not:

- Check whether a file is genuinely an image, PDF, or JSON.
- Sanitize HTML or prevent XSS inside valid HTML.
- Block all navigations to responses with dangerous MIME types.
- Prevent same-origin JavaScript from reading responses it has permission to access.
- Replace CSP, sandboxing, CORS, CORP, or authorization.
- Revoke already uploaded files or fix wrong MIME types at the source.

If a user navigates directly to a `text/html` response, the browser still renders HTML according to `Content-Type`. `nosniff` does not convert HTML into `text/plain`.

### 3.2. Scope of strict checking

Modern browsers apply strict MIME checks to scripts and stylesheets. For responses with `X-Content-Type-Options: nosniff`, the browser blocks script/style requests when the MIME type does not belong to the appropriate set for that destination. JavaScript modules always enforce strict MIME checking under module script rules; stylesheets also have dedicated MIME rules.

Behavioral details may vary by request type, browser version, and supported standards. Never rely on an older browser potentially sniffing and executing a wrong-MIME response. Declare the right MIME type and inspect Console/Network in target browsers.

## 4. nosniff with JavaScript and CSS

### 4.1. JavaScript

JavaScript responses require an appropriate JavaScript MIME type, commonly `text/javascript`. Example:

```http
Content-Type: text/javascript; charset=utf-8
X-Content-Type-Options: nosniff
```

If a script URL returns `text/plain` or `text/html`, the browser may block the script due to strict MIME checking. The Console typically displays an invalid MIME type or strict MIME type checking message.

Do not serve JavaScript under `text/plain` merely because the content is text. Do not set `application/json` for `.js` files expecting the browser to treat them as scripts.

### 4.2. CSS

Stylesheets should be served with:

```http
Content-Type: text/css; charset=utf-8
X-Content-Type-Options: nosniff
```

If `link rel=stylesheet` receives a `text/plain` response, the browser may refuse to apply the stylesheet. This is a common issue when static servers or CDNs assign MIME types from wrong extensions.

### 4.3. Script modules and imports

Module scripts always enforce strict MIME type checking. Both the entry module and imported modules must be served with valid JavaScript MIME types. Adding `nosniff` provides defense-in-depth and clarifies behavior; it does not replace configuring accurate `Content-Type` headers across the entire module graph.

If a module imported from a CDN returns `text/html` due to a redirect to an error or login page, the browser will refuse to parse the module. Check the final response, redirect chain, `Content-Type`, and status rather than checking only the URL in source code.

## 5. JSON, HTML, and other responses

### 5.1. JSON

JSON APIs should return:

```http
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
Cache-Control: no-store
```

`nosniff` helps prevent browsers from handling wrong-MIME responses as scripts/styles in applicable contexts. It does not by itself solve CSRF, JSON data exposure, authorization, or legacy JSON hijacking techniques. APIs still require authentication, authorization, CORS/CSRF policies, and proper serialization.

Do not return JSON with `Content-Type: text/html`. If an API returns an HTML error page for a request expecting JSON, the client must inspect status and content type rather than blindly parsing the body as JSON.

### 5.2. HTML

HTML pages must be declared as `text/html`. `nosniff` can be sent alongside other security headers, but it does not stop browsers from rendering HTML as HTML.

If HTML contains user-controlled data, apply context-aware output encoding, avoid DOM XSS, and deploy an appropriate CSP. `nosniff` does not replace XSS defenses.

### 5.3. Plain text and binary

Plain text should return `text/plain; charset=utf-8`. Unknown binary data should use `application/octet-stream` and generally consider `Content-Disposition: attachment` so the browser downloads rather than displaying inline.

`Content-Disposition` controls whether a response is presented inline or as an attachment; it is not a MIME validator. Browsers still require the right `Content-Type` and applications must still validate file content.

## 6. Safe file uploads and downloads

User-uploaded files are untrusted data, even when filenames have familiar extensions. Attackers can rename extensions, spoof `Content-Type` in multipart requests, or craft polyglot files interpreted differently by multiple parsers.

### 6.1. Do not trust client-supplied Content-Type

In `multipart/form-data`, each file part can carry a `filename` and `Content-Type` declared by the browser/client. Those values are helpful for UX but do not prove the actual format.

The server should:

1. Limit file size, count, and allowed file types.
2. Check extensions against an allowlist after normalizing the name.
3. Inspect file signatures/magic bytes with an appropriate parser.
4. Parse or decode the file using an updated library with resource limits.
5. Re-encode images into supported formats if the workflow allows.
6. Store files outside the web root or in object storage with separate access permissions.
7. Generate random storage names instead of directly using user-supplied filenames.
8. When serving files, assign `Content-Type` independently from the verified type.

Magic bytes are not absolute proof either: polyglot files or parser differentials can bypass a simple check. Combine allowlists, parsers, resource limits, and format-appropriate processing pipelines.

### 6.2. Serving user-supplied files

If a file does not need to render inside the browser, prefer downloading:

```http
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="download.bin"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
```

Filenames in `Content-Disposition` must be encoded according to relevant standards; never concatenate raw user data. When Unicode filenames are needed, the server should use `filename*` syntax per RFC 6266 and tested libraries/frameworks.

If the application needs to display images inline, allow only verified image formats, decode and re-encode where appropriate, and return accurate MIME types such as `image/png` or `image/jpeg`. Never allow untrusted HTML/SVG to execute on the same origin as the application simply because the file ends in `.svg` or `.html`.

### 6.3. Isolate origins for untrusted content

One way to reduce impact is serving user content from a separate site/origin that does not share session cookies with the main application. For example, the app lives at `app.example.com` and uploaded content at `user-content.example.net`. Separating registrable domains typically establishes stronger cookie/site boundaries than merely using another subdomain on the same site.

If active content such as HTML must be served, consider:

- Using a separate domain without the application's authentication cookies.
- Using `Content-Disposition: attachment` when rendering is unnecessary.
- Using a strict CSP `sandbox` for content that must be viewed in an iframe.
- Disallowing scripts, form submissions, or top-level navigation unless needed.
- Not granting CORS credentials or access to application APIs for the upload content origin.

A separate origin reduces the risk of shared cookies and same-origin access, but it does not replace file inspection, CSP, authorization, and download controls.

### 6.4. SVG, HTML, and active formats

SVG can contain scripts, event handlers, external references, or interactive content when opened as a document. HTML is obviously active content. PDF and several other formats can also carry interactive features.

Never treat SVG/HTML as passive images or static data solely based on file extensions. If you only need images, rasterize/re-encode them into PNG/JPEG/WebP through a trusted pipeline. If preserving the original format is necessary, serve as an `attachment` or from an isolated origin with appropriate policies.

## 7. nosniff does not replace other mechanisms

Different headers and browser controls answer different questions:

| Mechanism | Question it answers |
|---|---|
| `Content-Type` | What data type is this representation declared to be? |
| `X-Content-Type-Options: nosniff` | May the browser sniff to treat the response as script/style when MIME is inappropriate? |
| CSP | What content types and from which sources is the page allowed to load/run? |
| Same-Origin Policy | To what extent can scripts from this origin read data from another origin? |
| CORS | Does the server permit cross-origin JavaScript to read the response? |
| CORP/COEP | Is the resource allowed to be embedded or participate in cross-origin isolation? |
| `Content-Disposition` | Should the browser display inline or suggest downloading? |
| Authentication/authorization | Who is permitted to access the resource? |

### 7.1. nosniff is not CORS

A response with `Content-Type: application/json` and `nosniff` still does not automatically allow JavaScript from another origin to read its body. CORS determines cross-origin read permissions via Fetch/XHR; `nosniff` does not add `Access-Control-Allow-Origin` and does not bypass the Same-Origin Policy.

Conversely, CORS allowing a response to be read does not make an incorrect MIME type safe. Both must be configured for their intended purposes.

### 7.2. nosniff is not CSP

CSP can restrict script sources and block inline scripts according to policy. `nosniff` governs part of MIME interpretation for script/style requests. Use CSP and `nosniff` together while ensuring `Content-Type` is accurate.

If an HTML page has XSS inside valid content, `nosniff` does not strip scripts that the browser already processes as HTML. Context-aware output encoding, sanitization, Trusted Types where appropriate, and CSP are required.

### 7.3. nosniff is not an antivirus or file validator

The header does not scan for malware, does not parse files, and does not guarantee a file matches its extension. Malicious files can still be downloaded, stored, or exploited by applications opening them. Upload pipelines require scanning/validation appropriate for the content type and threat model.

## 8. Configuring Content-Type and nosniff consistently

### 8.1. Application servers

Set headers in shared middleware or response helpers so every static, API, and upload route receives the proper policy. For dynamic responses, determine `Content-Type` before writing the body; avoid setting common headers while missing error or redirect routes.

Node.js example:

```js
function sendJson(res, status, data) {
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'X-Content-Type-Options': 'nosniff',
    'Cache-Control': 'no-store',
  });
  res.end(JSON.stringify(data));
}

function sendJavaScript(res, source) {
  res.writeHead(200, {
    'Content-Type': 'text/javascript; charset=utf-8',
    'X-Content-Type-Options': 'nosniff',
    'Cache-Control': 'public, max-age=300',
  });
  res.end(source);
}
```

### 8.2. Nginx and Apache

Nginx can add the header in the appropriate `server`/`location` block:

```nginx
add_header X-Content-Type-Options "nosniff" always;
```

Apache with `mod_headers` can use:

```apache
Header always set X-Content-Type-Options "nosniff"
```

Check inheritance and configuration order. A `location` block or proxy may replace or override headers; verify the actual response on every route.

### 8.3. CDN and object storage

CDNs/object storage may automatically assign `Content-Type` based on object metadata or file extensions. When uploading artifacts, ensure metadata is accurate and the `nosniff` header is attached at the origin or edge. Verify:

- Responses from the origin.
- Responses through the CDN/edge.
- Redirect and error responses.
- File uploads/downloads.
- Static assets with unusual extensions or custom MIME mappings.

Do not inspect only source configs. The browser sees the final response after redirects and proxies, so that is what must be verified.

## 9. Diagnosing MIME type errors

When the browser fails to load a script or stylesheet, open DevTools → Network and Console:

1. Select the failing resource request.
2. Check the status code and redirect chain.
3. Inspect the actual response `Content-Type`.
4. Check whether `X-Content-Type-Options` is `nosniff`.
5. Inspect whether the response body is a login page, error page, or proxy HTML instead of the asset.
6. Verify whether the MIME type is appropriate for a script/style destination.
7. Check CDN/static server mappings and build artifact paths.

Common messages include strict MIME type checking, invalid MIME type, or stylesheet not loaded because its MIME type is not `text/css`. Do not fix these by removing `nosniff` before finding why the server returned the wrong `Content-Type`.

### 9.1. Common errors

| Symptom | Cause | Fix |
|---|---|---|
| JS blocked with `text/plain` | Static server assigned wrong MIME type | Fix MIME mapping to `text/javascript` |
| JS receives `text/html` | Asset URL redirected to login/404 HTML | Fix route, auth/static hosting, and redirect |
| CSS blocked | Response is not `text/css` | Fix `Content-Type` or URL |
| JSON endpoint displays HTML | Error middleware returned HTML for API | Standardize API error responses and `Content-Type` |
| Uploaded HTML rendered same-origin | Untrusted file served inline on main domain | Use `attachment` or isolated origin, validation, and CSP |
| Header present on API but missing on static assets | Middleware not applied to CDN/static routes | Configure at edge/static host and verify responses |
| Behavior differs across browsers | MIME checking and sniffing vary by request/browser | Declare right MIME, `nosniff`, and test target browsers |

## 10. Practice: nosniff with Node.js

This lab creates endpoints with valid and invalid MIME types so you can observe response headers, Console messages, and script/style behavior. Wrong-MIME routes with `nosniff` must be blocked by browsers under strict script/style checks; a route without `nosniff` is included to compare browser behavior, not as a production configuration sample.

### Step 1 — Create `nosniff-lab.cjs`

```js
const http = require('node:http');

const page = [
  '<!doctype html>',
  '<html lang="en"><head><meta charset="utf-8">',
  '<meta name="viewport" content="width=device-width, initial-scale=1">',
  '<title>nosniff lab</title></head><body>',
  '<h1>X-Content-Type-Options: nosniff lab</h1>',
  '<p>Test scripts with valid/invalid Content-Type and nosniff enabled/disabled.</p>',
  '<button id="good" type="button">Load correct JavaScript MIME</button>',
  '<button id="bad-nosniff" type="button">Load text/plain with nosniff</button>',
  '<button id="bad-no-header" type="button">Load text/plain without nosniff</button>',
  '<button id="json" type="button">Fetch JSON response</button>',
  '<pre id="output"></pre>',
  '<script src="/app.js" defer></script>',
  '</body></html>',
].join('\n');

const appJs = [
  "const output = document.querySelector('#output');",
  'function loadScript(path) {',
  '  const script = document.createElement("script");',
  '  script.src = path;',
  '  script.onload = () => { output.textContent += "\\nLoaded: " + path; };',
  '  script.onerror = () => { output.textContent += "\\nBlocked/failed: " + path; };',
  '  document.head.append(script);',
  '}',
  "document.querySelector('#good').addEventListener('click', () => loadScript('/assets/good.js'));",
  "document.querySelector('#bad-nosniff').addEventListener('click', () => loadScript('/assets/wrong-nosniff.js'));",
  "document.querySelector('#bad-no-header').addEventListener('click', () => loadScript('/assets/wrong-no-header.js'));",
  "document.querySelector('#json').addEventListener('click', async () => {",
  '  const response = await fetch("/api/data");',
  '  output.textContent = JSON.stringify({',
  '    status: response.status,',
  '    contentType: response.headers.get("content-type"),',
  '    nosniff: response.headers.get("x-content-type-options"),',
  '    body: await response.json(),',
  '  }, null, 2);',
  '});',
].join('\n');

const scriptBody = [
  "document.body.dataset.labScript = 'executed';",
  "document.querySelector('#output').textContent += '\\nScript body executed';",
].join('\n');

const cssBody = 'body { border-top: 4px solid #2563eb; }';

function send(res, status, headers, body = '') {
  res.writeHead(status, headers);
  res.end(body);
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost:3000');

  if (req.method === 'GET' && url.pathname === '/') {
    return send(res, 200, {
      'Content-Type': 'text/html; charset=utf-8',
      'X-Content-Type-Options': 'nosniff',
      'Content-Security-Policy': "default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
      'Cache-Control': 'no-store',
    }, page);
  }

  if (req.method === 'GET' && url.pathname === '/app.js') {
    return send(res, 200, {
      'Content-Type': 'text/javascript; charset=utf-8',
      'X-Content-Type-Options': 'nosniff',
      'Cache-Control': 'no-store',
    }, appJs);
  }

  if (req.method === 'GET' && url.pathname === '/assets/good.js') {
    return send(res, 200, {
      'Content-Type': 'text/javascript; charset=utf-8',
      'X-Content-Type-Options': 'nosniff',
    }, scriptBody);
  }

  if (req.method === 'GET' && url.pathname === '/assets/wrong-nosniff.js') {
    return send(res, 200, {
      'Content-Type': 'text/plain; charset=utf-8',
      'X-Content-Type-Options': 'nosniff',
    }, scriptBody);
  }

  if (req.method === 'GET' && url.pathname === '/assets/wrong-no-header.js') {
    return send(res, 200, {
      'Content-Type': 'text/plain; charset=utf-8',
    }, scriptBody);
  }

  if (req.method === 'GET' && url.pathname === '/assets/wrong.css') {
    return send(res, 200, {
      'Content-Type': 'text/plain; charset=utf-8',
      'X-Content-Type-Options': 'nosniff',
    }, cssBody);
  }

  if (req.method === 'GET' && url.pathname === '/api/data') {
    return send(res, 200, {
      'Content-Type': 'application/json; charset=utf-8',
      'X-Content-Type-Options': 'nosniff',
      'Cache-Control': 'no-store',
    }, JSON.stringify({ ok: true, type: 'application/json' }));
  }

  if (req.method === 'GET' && url.pathname === '/download/sample') {
    return send(res, 200, {
      'Content-Type': 'application/octet-stream',
      'Content-Disposition': 'attachment; filename="sample.txt"',
      'X-Content-Type-Options': 'nosniff',
      'Cache-Control': 'private, no-store',
    }, 'Synthetic download content. This is not an executable file.');
  }

  return send(res, 404, {
    'Content-Type': 'text/plain; charset=utf-8',
    'X-Content-Type-Options': 'nosniff',
  }, 'Not found');
});

server.listen(3000, 'localhost', () => {
  console.log('Open http://localhost:3000');
});
```

### Step 2 — Run the lab

```sh
node nosniff-lab.cjs
```

Open `http://localhost:3000`. If port 3000 is already in use, change the port in the server and the base URL in `new URL()`.

### Step 3 — Compare scripts

1. Open DevTools → Network and Console.
2. Click **Load correct JavaScript MIME**; the script should load and execute.
3. Click **Load text/plain with nosniff**; the browser must block the script due to an invalid MIME type.
4. Click **Load text/plain without nosniff**; observe behavior and Console. The browser may sniff or still block depending on implementation/request rules. Never rely on either outcome for production configuration.
5. Compare `Content-Type` and `X-Content-Type-Options` responses across all three routes.

### Step 4 — JSON and download

1. Click **Fetch JSON response**; verify `application/json` and `nosniff`.
2. Open `/download/sample`; the browser receives `application/octet-stream` and `Content-Disposition: attachment`.
3. Inspect response headers in Network.
4. Open `/assets/wrong.css` directly or create a stylesheet link to that route to observe the CSS MIME check in Console.

The lab uses no user-uploaded files, executes no third-party scripts, and returns only synthetic content.

## 11. nosniff implementation checklist

- [ ] Every response has a `Content-Type` matching its actual representation.
- [ ] JavaScript uses a valid JavaScript MIME type.
- [ ] CSS uses `text/css`.
- [ ] JSON APIs use `application/json`.
- [ ] Static hosts/CDNs do not overwrite MIME mappings inaccurately.
- [ ] `X-Content-Type-Options: nosniff` is sent on responses requiring protection.
- [ ] Redirect/error routes do not silently return HTML in place of JS/CSS.
- [ ] File uploads do not trust client-supplied filenames or `Content-Type`.
- [ ] Uploads are validated with allowlists, parsers/signatures, and resource limits.
- [ ] User content is served as `attachment` or from an isolated origin when appropriate.
- [ ] Untrusted SVG/HTML does not run on the same origin as the application.
- [ ] Downloads use appropriate `Content-Disposition` and verified MIME types.
- [ ] CSP, CORS, and authorization are configured separately for their intended purposes.
- [ ] DevTools is used to inspect the final response after CDNs/redirects.
- [ ] Tests exist for wrong-MIME scripts/styles and static/error routes.

## 12. Self-check questions

**1.** What does `Content-Type` describe?  
**Answer:** The MIME type of the representation in an HTTP response or request body, depending on which header is examined.

**2.** What is MIME sniffing?  
**Answer:** The browser analyzing response content to guess the data type when MIME metadata is missing or unclear in supported contexts.

**3.** What is the primary effect of `X-Content-Type-Options: nosniff`?  
**Answer:** Preventing the browser from sniffing to treat a response as a script or stylesheet when the MIME type does not comply with strict checking rules.

**4.** Does `nosniff` turn a `text/html` response into `text/plain`?  
**Answer:** No. The browser still renders HTML as HTML when navigating to a response with `Content-Type: text/html`.

**5.** What MIME type should JavaScript be served with?  
**Answer:** A valid JavaScript MIME type, commonly `text/javascript`.

**6.** Why should you not trust `Content-Type` in multipart uploads?  
**Answer:** The client controls that value and can declare something different from the actual file content.

**7.** Does `nosniff` replace CSP?  
**Answer:** No. CSP restricts content sources and behavior; `nosniff` governs part of MIME interpretation.

**8.** Does `nosniff` replace CORS?  
**Answer:** No. CORS determines cross-origin response read permissions; `nosniff` grants no such permissions.

**9.** Why should user uploads be placed on a separate origin?  
**Answer:** To reduce the chance that untrusted content shares cookies and same-origin privileges with the main application.

**10.** If JS is blocked due to a `text/html` MIME type, what should you do?  
**Answer:** Check routes, redirects, error pages, static servers, and `Content-Type`; fix the actual response instead of removing `nosniff`.

## Summary

`X-Content-Type-Options: nosniff` helps prevent browsers from interpreting certain wrong-MIME responses as scripts or stylesheets in strict checking contexts. This header works effectively when the server declares an accurate `Content-Type` and sends it consistently through application servers, CDNs, and object storage. It does not sanitize HTML, validate file uploads, block every navigation, or replace CSP, CORS, or authorization. For user content, verify the format, serve via `attachment` or an isolated origin, and inspect the final response in target browsers.
