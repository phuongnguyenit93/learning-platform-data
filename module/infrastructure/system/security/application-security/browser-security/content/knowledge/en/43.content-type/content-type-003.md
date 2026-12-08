# Secure MIME Headers

A **MIME type** tells the browser what kind of content a response contains so it can choose the appropriate handling: render HTML, decode an image, apply a stylesheet, execute JavaScript, or download a file. If the server declares the wrong type or omits `Content-Type`, the browser may have to guess the format from the response bytes. This process is called **MIME sniffing**. In some contexts, an incorrect guess can cause user-uploaded data to be interpreted as HTML or script, leading to XSS.

The **X-Content-Type-Options: nosniff** header instructs the browser not to perform MIME sniffing in standardized cases for scripts and stylesheets: if the declared MIME type does not match the requested resource type, the browser blocks loading that resource. This is an important defense layer, though it does not automatically fix an incorrect `Content-Type` and is not a switch that turns off all forms of sniffing for every navigation or download.

A secure application must set the right MIME type on the server, send `nosniff`, validate uploaded files, isolate untrusted content from origins holding login cookies, and use an appropriate `Content-Disposition` for file downloads. CORS does not replace these measures: CORS controls whether scripts can read responses cross-origin; it does not determine whether the browser should interpret a file as HTML, CSS, or JavaScript.

This lesson belongs to the **Content type** chapter in the **Browser Security** module (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`). The content analyzes boundaries between the browser, origin, response headers, and web applications; focusing on MIME types, MIME sniffing, `X-Content-Type-Options`, script/style strict MIME checks, uploads/downloads, SVG, polyglot files, and verification with DevTools.

## 1. Learning Objectives

After this lesson, you can:

1. Explain MIME types and the role of `Content-Type` in HTTP responses.
2. Distinguish `Content-Type`, `Accept`, and `Content-Encoding`.
3. Identify MIME sniffing and situations where browsers must guess content types.
4. Explain `X-Content-Type-Options: nosniff` and its scope of application.
5. Choose appropriate MIME types for HTML, JavaScript, CSS, JSON, SVG, images, and binary downloads.
6. Distinguish strict MIME checking for scripts/styles from how browsers handle navigations and downloads.
7. Explain why uploaded files and client-supplied `Content-Type` values are untrustworthy.
8. Analyze XSS risks when HTML/SVG files are served on the same origin as the application.
9. Combine `nosniff`, `Content-Disposition`, CSP, and separate origins to serve untrusted files.
10. Use a Node.js lab to verify valid/invalid MIME responses and observe the browser blocking scripts/stylesheets.

## 2. What is a MIME type?

A MIME type (media type) describes the format of a representation transmitted in HTTP. The basic structure is `type/subtype`, optionally with parameters:

~~~http
Content-Type: text/html; charset=utf-8
~~~

In this example:

- `text` is the type.
- `html` is the subtype.
- `charset=utf-8` is a parameter describing character encoding.

The MIME type essence is the normalized `type/subtype` pair excluding parameters. Browsers and web APIs use the MIME type essence to compare content types.

### 2.1. Common MIME types

| Content | Common MIME type | Notes |
| --- | --- | --- |
| HTML | `text/html; charset=utf-8` | Browser parses it into an HTML document |
| JavaScript | `text/javascript` | Current standard JavaScript MIME type |
| CSS | `text/css` | Stylesheets require a CSS MIME type |
| JSON | `application/json` | JSON APIs should return the accurate media type |
| XML | `application/xml` | Generic XML; specialized subtypes exist |
| SVG | `image/svg+xml` | SVG is an XML-based image and can contain active content when opened as a document |
| PNG | `image/png` | Raster image |
| JPEG | `image/jpeg` | Raster image |
| WebP | `image/webp` | Raster image |
| WOFF | `font/woff` | Web Open Font Format |
| WOFF2 | `font/woff2` | Web Open Font Format 2 |
| Plain text | `text/plain; charset=utf-8` | Text not treated as HTML by the browser under the declared MIME |
| Binary file | `application/octet-stream` | Generic type for binary data, commonly paired with `attachment` for downloads |

Some legacy systems still use `application/javascript`. Browsers generally support many legacy JavaScript MIME types, but when creating new responses, use `text/javascript` per the current media type registration.

### 2.2. Content-Type describes the body, not the compression

`Content-Type` and `Content-Encoding` serve different roles:

~~~http
Content-Type: application/json
Content-Encoding: gzip
~~~

`Content-Type` states that the representation is JSON. `Content-Encoding` states that the representation bytes have been compressed with gzip. The browser decodes the content coding and then processes the content according to its media type.

Do not declare `Content-Type: application/gzip` simply because a response is gzip-compressed if the decompressed content is JSON. `Content-Type` must describe the representation format, whereas `Content-Encoding` describes the transfer encoding transformation.

### 2.3. Request and response Content-Type

`Content-Type` in a request describes the body sent by the client:

~~~http
POST /api/users HTTP/1.1
Content-Type: application/json

{"displayName":"An"}
~~~

`Content-Type` in a response describes the body returned by the server:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{"id":"u-101","displayName":"An"}
~~~

The `Accept` header is a hint about which media types the client can receive:

~~~http
GET /api/catalog HTTP/1.1
Accept: application/json
~~~

`Accept` does not prove that the actual response body is JSON. The server must still return an accurate `Content-Type`. If the server generates different representations based on `Accept`, caches may need `Vary: Accept`.

### 2.4. MIME types and charset

For `text/html` or `text/plain`, `charset` helps the browser decode bytes into characters. For HTML, declare UTF-8 explicitly:

~~~http
Content-Type: text/html; charset=utf-8
~~~

For JSON, data exchanged between systems must use UTF-8; the media type is `application/json`. Do not use a `charset` parameter as a substitute for properly encoding the body in UTF-8.

The `boundary` parameter in `multipart/form-data` is another case:

~~~http
Content-Type: multipart/form-data; boundary=----BrowserBoundary123
~~~

The server needs a multipart parser that understands boundaries and enforces size/part limits. Do not manually split multipart payloads with string splitting or trust client-sent `Content-Type` without checking body structure.

## 3. How does MIME sniffing work?

MIME sniffing is the process by which a user agent inspects response bytes to guess the content type, usually when `Content-Type` is missing, ambiguous, or when a specific context calls for compatibility handling.

For example, an upload endpoint returns:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain

<!doctype html>
<html>
  <script>document.body.dataset.executed = "yes";</script>
</html>
~~~

If the browser or a processing layer interprets the content differently from what the server intended, it could be parsed as HTML. The impact depends on the request type, browser, declared MIME type, protective headers, and how the response is opened.

### 3.1. Browsers do not sniff identically in all contexts

Browsers process MIME types according to destination and relevant standards. Distinguish between:

- Navigation to a URL: the browser creates a document and processes it according to the response MIME type and document sniffing rules.
- Script request: the browser checks whether the response has an appropriate JavaScript MIME type; `nosniff` strictly blocks mismatches.
- Stylesheet request: the browser checks the CSS MIME type; `nosniff` blocks responses other than `text/css`.
- Image request: the browser decodes according to image decoders and supported content types.
- Fetch/XHR: JavaScript receives the response body via API; `nosniff` does not turn every fetch into a general-purpose content validator.
- Download: `Content-Disposition` and browser download policies influence how the file is handled; do not rely on `nosniff` as the sole mechanism.

Do not describe MIME sniffing as a single algorithm applied uniformly to every request type. For assurance, declare the accurate type, enable `nosniff`, and test the exact destination your application uses.

### 3.2. Why can MIME sniffing create XSS?

Suppose an application stores user-uploaded files and serves them from the same origin:

~~~text
https://app.example.com/
https://app.example.com/uploads/avatar-or-document
~~~

If a file actually contains HTML while the server returns an inappropriate MIME type or omits `Content-Type`, the browser may interpret the file unexpectedly in some contexts. If the file is opened as a document on an origin holding a session cookie, scripts inside the file can execute with the application's origin and interact with endpoints accessible to the signed-in user.

`HttpOnly` cookies prevent scripts from directly reading the cookie value, but they do not stop same-origin scripts from sending requests with cookies automatically attached by the browser. Serving untrusted files on the same origin is therefore an architectural risk.

### 3.3. MIME sniffing is not just about HTML

A misinterpreted response can:

- Be applied as a stylesheet or script if MIME policy and request context allow it.
- Be opened as a document rather than downloaded.
- Cause parsers to process bytes as an unexpected format.
- Create discrepancies between how CDNs, proxies, antivirus tools, and browsers classify a file.

Polyglot files can be valid for multiple parsers or contain structures that cause tools to classify them differently. Checking only an extension or a single magic number is not enough to prove the content is safe.

## 4. X-Content-Type-Options: nosniff

Header:

~~~http
X-Content-Type-Options: nosniff
~~~

This response header instructs the browser not to sniff MIME types in standardized scenarios and to enforce strict MIME checking for scripts/styles. When the destination is `script`, the response must have a recognized JavaScript MIME type; when the destination is `style`, the response must have `text/css`. If they do not match, the browser blocks the resource rather than attempting to interpret it.

### 4.1. Correct JavaScript example

~~~http
HTTP/1.1 200 OK
Content-Type: text/javascript
X-Content-Type-Options: nosniff

export const version = "1.0";
~~~

The MIME type matches JavaScript and `nosniff` is enabled.

### 4.2. Wrong JavaScript MIME example

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
X-Content-Type-Options: nosniff

console.log("This is JavaScript bytes with a wrong media type");
~~~

If this response is loaded as a script, the browser blocks it because the MIME type is not a JavaScript MIME type. The header does not rewrite the response into `text/javascript`; it makes configuration errors clearly visible.

### 4.3. CSS also requires an accurate MIME type

~~~http
HTTP/1.1 200 OK
Content-Type: text/css; charset=utf-8
X-Content-Type-Options: nosniff

body { color: #123; }
~~~

If a stylesheet is returned as `text/plain` or `application/octet-stream`, the browser blocks it when `nosniff` is applied to the style destination.

### 4.4. Scope of nosniff

Do not interpret `nosniff` as "the browser will never sniff any response." The prominent and reliably testable rule is strict MIME checking for scripts and stylesheets. How browsers handle navigations, downloads, and certain other resource types still depends on standards, request destinations, and implementations.

`nosniff` also does not:

- Replace an accurate `Content-Type`.
- Verify whether an uploaded file's content is safe.
- Prevent XSS in HTML intentionally served as `text/html`.
- Replace `Content-Disposition: attachment` for downloadable files.
- Isolate user files from origins holding session cookies.
- Replace CSP, output encoding, sanitization, or permission checks.
- Replace CORS or CORP.

### 4.5. Where to place nosniff?

Add the header to responses served by the application, especially:

- HTML documents.
- JavaScript and CSS.
- JSON/API responses.
- File uploads/downloads.
- Preview pages and endpoints returning user-controlled content.

It can be configured in application middleware, a reverse proxy, or a web server. Verify that the header is actually present on the final response from the CDN/proxy to the browser; an intermediary layer may strip or overwrite headers.

## 5. Choosing Content-Type and headers by content type

### 5.1. HTML documents

~~~http
Content-Type: text/html; charset=utf-8
X-Content-Type-Options: nosniff
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'
~~~

HTML is parsed by the browser as a document. If HTML contains user-controlled data, it must be encoded for the exact output context and sanitized when markup is permitted. `nosniff` does not make HTML declared as `text/html` harmless.

### 5.2. JavaScript

~~~http
Content-Type: text/javascript
X-Content-Type-Options: nosniff
~~~

Use the current JavaScript MIME type. Do not return JavaScript as `text/plain` or `application/octet-stream` expecting the browser to figure it out. For module scripts, browsers perform strict MIME checking; configure it properly on the server from the start.

### 5.3. CSS

~~~http
Content-Type: text/css; charset=utf-8
X-Content-Type-Options: nosniff
~~~

Do not use `text/plain` for stylesheets. CSS can be loaded from a CDN, but ensure accurate MIME types and proper cache policies.

### 5.4. JSON APIs

~~~http
Content-Type: application/json
X-Content-Type-Options: nosniff
Cache-Control: no-store
~~~

JSON APIs should return `application/json`. If the response contains personal data or tokens, cache policy must be designed specifically; `nosniff` does not stop browsers from caching responses.

Do not return sensitive JSON under `text/html`. Do not use JSONP to bypass CORS for private data; JSONP turns the response into JavaScript embeddable via a `<script>` element.

### 5.5. SVG

~~~http
Content-Type: image/svg+xml
X-Content-Type-Options: nosniff
~~~

SVG is an XML-based vector format capable of containing scripts, event handlers, external references, or interactive content when opened as a document or embedded in an appropriate context. Some image contexts such as `<img>` restrict scripts, but you should not conclude that all ways of opening or embedding SVG are safe.

For user-uploaded SVGs:

- Do not serve them inline on an origin holding a login session without thorough sanitization and evaluation.
- Prefer converting to raster images if the product only needs to display pictures.
- If SVGs must be kept, sanitize with a dedicated parser/library and inspect external references.
- Serve from a separate origin without the application's login cookies.
- For downloads, use `Content-Disposition: attachment` and `nosniff`.

### 5.6. Raster images

Declare `image/png`, `image/jpeg`, or `image/webp` accurately according to the actual format. Read files with a safe decoder; consider re-encoding to strip metadata or unnecessary structures. Do not trust the `.png` extension or browser-sent `Content-Type`.

### 5.7. Unknown files

If the server cannot identify an allowed format, it can return `application/octet-stream` along with `Content-Disposition: attachment`. Do not use `octet-stream` to try serving scripts or styles; browsers may block it due to strict MIME checking, and downloads require a clear UX.

### 5.8. Sample Content-Type by endpoint

| Endpoint | Recommended response headers | Notes |
| --- | --- | --- |
| `/index.html` | `text/html; charset=utf-8` + `nosniff` | CSP and output encoding are still needed |
| `/assets/app.js` | `text/javascript` + `nosniff` | Do not return `text/plain` |
| `/assets/site.css` | `text/css` + `nosniff` | CSS MIME must be accurate |
| `/api/profile` | `application/json` + `nosniff` + `private`/`no-store` | User-specific data |
| `/images/logo.png` | `image/png` + `nosniff` | Verify actual format |
| `/uploads/file` | `application/octet-stream` + `attachment` + `nosniff` | Do not inline untrusted content |
| `/uploads/vector.svg` | `image/svg+xml` on separate origin or `attachment` | Sanitize or convert |

## 6. File uploads: do not trust client MIME types

Browsers usually send a `Content-Type` for each part of a multipart upload:

~~~http
POST /upload HTTP/1.1
Content-Type: multipart/form-data; boundary=----BrowserBoundary123

------BrowserBoundary123
Content-Disposition: form-data; name="file"; filename="photo.png"
Content-Type: image/png

...file bytes...
------BrowserBoundary123--
~~~

The filename and the part's `Content-Type` are controlled by the client. An attacker can change the filename to `report.png` and declare `image/png` while the actual content is HTML, SVG, or other data.

### 6.1. Upload processing workflow

1. Authenticate the uploader and check write permissions on the resource.
2. Limit total request size, file size, part count, and processing time.
3. Allowlist only the file types the feature actually requires.
4. Check the extension after normalizing the filename, but do not treat the extension as proof of format.
5. Analyze the content using an appropriate parser/decoder; check magic bytes and file structure.
6. For images, consider decoding and re-encoding into a supported raster format.
7. For PDF/Office/media, consider antivirus or sandbox scanning based on your threat model.
8. Store the file under a random server-generated name; do not directly use the client-supplied path.
9. Store the server-determined MIME type metadata, rather than reusing the client-declared value.
10. Serve the file from a separate origin or via a download endpoint with secure headers.

~~~mermaid
flowchart TD
    A["Client sends untrusted file and metadata"] --> B["Limit request, file size, and part count"]
    B --> C["Allowlist + parser/decoder + structure check"]
    C --> D{"Supported and valid format?"}
    D -->|No| E["Reject upload"]
    D -->|Yes| F["Re-encode or scan if appropriate"]
    F --> G["Store outside web root with server-generated name"]
    G --> H{"Distribution method"}
    H -->|Display content| I["Separate origin + verified Content-Type + nosniff"]
    H -->|Download| J["octet-stream + attachment + nosniff"]
    I --> K["Check permissions and response policy"]
    J --> K
~~~

### 6.2. Magic bytes are helpful but insufficient

Magic bytes are leading file signatures that help identify certain formats. However:

- Files can contain multiple formats or polyglot structures.
- Parsers may have vulnerabilities when processing malformed files.
- Some formats lack simple signatures.
- Content may contain active elements even when the file type is valid.

Combine signature checks with parsers/decoders, allowlists, resource limits, and secure serving. Never rely on a single MIME-guessing function as a security boundary.

### 6.3. Store files outside the web root

Do not allow uploaded files to automatically become static files under the web root. Create separate storage and serve only through a handler that checks authorization. The handler must select `Content-Type` from server-verified metadata and decide `inline` vs. `attachment` by file type.

If a file belongs to a specific user, the download endpoint must check authorization every time. Hard-to-guess URLs or random filenames do not replace permission checks.

## 7. Content-Disposition and safe downloads

`Content-Disposition` controls how a response is presented, typically `inline` or `attachment`.

### 7.1. attachment

~~~http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="report.bin"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
~~~

`attachment` instructs the browser to treat the response as a downloadable file in supporting browsers. `filename` suggests a file name; the server must strip CR/LF, path separators, and dangerous characters from the filename before constructing the header.

### 7.2. filename and filename*

For filenames with Unicode characters, provide `filename*` per RFC 8187 along with a fallback `filename`:

~~~http
Content-Disposition: attachment; filename="report.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf
~~~

Never concatenate client-sent strings directly into headers. Encode/validate per standard and prevent response splitting.

### 7.3. attachment does not replace origin isolation

`Content-Disposition: attachment` reduces the likelihood of the browser opening the file inline when a user visits the URL. However, users can download the file and open it with another application; nor does the header replace isolating files from trusted origins, checking download permissions, and scanning content.

For user-controlled HTML/SVG files, it is best to serve from a separate origin that lacks application session cookies. If the feature requires previews, use an isolated viewer, a sandboxed iframe, and a strict CSP; never embed untrusted content directly into the application's DOM.

### 7.4. A separate origin must come with proper cookie scoping

A different subdomain is a different origin, but it does not necessarily isolate cookies. If the application sets cookies with `Domain=.example.com`, the browser can send those cookies to multiple subdomains within the same domain. Consequently, `user-content.example.com` could still receive cookies scoped to all of `example.com`.

Prefer serving untrusted content on a separate site/registrable domain that shares no cookies with the application. For application session cookies, prefer host-only cookies; the `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute. CSRF protection is still required on application endpoints because content on another site can issue cross-site requests under browser-permitted conditions.

## 8. SVG, HTML, and polyglot files

### 8.1. Uploaded HTML is active content

If a user uploads an HTML file and the application opens it at:

~~~text
https://app.example.com/uploads/document.html
~~~

the browser creates a document on the `app.example.com` origin. Scripts inside the document can access the DOM, call same-origin endpoints, and use credentials automatically sent by the browser. `HttpOnly` cookies do not block those requests.

Setting `Content-Type: text/plain` is not a strong enough isolation measure if a browser or another tool handles the content in a different context. Use a separate origin, `attachment`, or a well-designed sandboxed viewer.

### 8.2. SVG requires context-aware handling

SVG can be used as an image, a document, or an embedded resource. Browsers restrict some capabilities when SVG is loaded via `<img>`, whereas when opened directly or embedded via `<object>`/`<iframe>`, behavior and active content capabilities differ.

Do not allow user-uploaded SVGs to execute on the application origin simply because the file has the `image/svg+xml` MIME type. The correct MIME type helps the browser choose a parser; it does not prove the content is safe.

### 8.3. Polyglot files

A polyglot is a file crafted to be recognized/parsed as multiple formats. A file may pass extension checks or a simple detector while being interpreted differently by a browser or another parser.

Defenses:

- Allow only necessary formats.
- Use dedicated parsers/decoders.
- Re-encode when possible.
- Never serve untrusted content inline on the app origin.
- Set server-side `Content-Type` and `nosniff`.
- Use `attachment` for downloads.
- Test with real browsers and the parsers in your processing pipeline.

## 9. CORS, CORP, and MIME types solve different problems

These headers often appear together, yet serve different goals:

| Mechanism | Question it answers | What it does NOT solve |
| --- | --- | --- |
| `Content-Type` | What format is this body declared to be? | Whether content is safe or the user is authorized |
| `X-Content-Type-Options: nosniff` | Must the browser block script/style if MIME is wrong? | Does not disable all sniffing, does not sanitize files |
| CORS | May cross-origin JavaScript read the response? | Does not replace MIME checking or authorization |
| CORP | May the resource be embedded by cross-origin/cross-site contexts? | Does not identify whether content is HTML/JS/image |
| CSP | Which resources may the document load/execute and how are scripts restricted? | Does not fix wrong `Content-Type` or make uploads safe |
| `Content-Disposition` | Should the browser display inline or download? | Does not replace file inspection or origin isolation |

For instance, a JavaScript file embedded via `<script>` can be loaded from another origin without CORS in the standard classic script case. Therefore, "CORS is enabled" does not mean browsers cannot load or execute a resource with the wrong MIME type.

## 10. Safe configuration in applications and reverse proxies

### 10.1. Basic Node.js middleware

Example illustrating HTML, JSON, and JavaScript responses:

~~~js
import { createServer } from 'node:http';

const server = createServer((request, response) => {
  if (request.url === '/') {
    response.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'X-Content-Type-Options': 'nosniff',
      'Content-Security-Policy': "default-src 'self'; object-src 'none'; base-uri 'self'",
    });
    response.end('<!doctype html><html><body><h1>Safe MIME</h1></body></html>');
    return;
  }

  if (request.url === '/api/status') {
    response.writeHead(200, {
      'Content-Type': 'application/json',
      'X-Content-Type-Options': 'nosniff',
      'Cache-Control': 'no-store',
    });
    response.end(JSON.stringify({ status: 'ok' }));
    return;
  }

  if (request.url === '/assets/app.js') {
    response.writeHead(200, {
      'Content-Type': 'text/javascript',
      'X-Content-Type-Options': 'nosniff',
    });
    response.end('console.log("JavaScript MIME is correct");');
    return;
  }

  response.writeHead(404, {
    'Content-Type': 'text/plain; charset=utf-8',
    'X-Content-Type-Options': 'nosniff',
  });
  response.end('Not found');
});

server.listen(3000, () => {
  console.log('Open http://localhost:3000');
});
~~~

In real frameworks, configure headers centrally in middleware or response policies. However, download endpoints, static assets, APIs, and upload previews may need distinct `Content-Type`/`Content-Disposition` headers; do not overwrite all responses with the same MIME type.

### 10.2. Reverse proxies

Example Nginx configuration adding `nosniff`:

~~~nginx
add_header X-Content-Type-Options "nosniff" always;
~~~

`always` ensures the header is added on response status codes supported by the directive, including certain error/redirect responses. Check configuration scopes to avoid duplicate headers or overriding upstream headers.

When using Nginx static file mapping, check `mime.types` and `default_type`. Never set `default_type text/html` for all files; misconfiguration can cause binary/script files to be interpreted as HTML.

### 10.3. Do not guess MIME from extensions and blindly trust it

Extensions can assist policy selection, but you must rely on the file type verified during upload. For instance, if a file is named `.png` yet the parser confirms it is HTML, do not serve it as `image/png` simply because of the extension.

Store server-determined metadata:

~~~js
const storedFile = {
  storageKey: generatedRandomName,
  verifiedMediaType: 'image/png',
  originalName: sanitizedDisplayName,
};
~~~

On download, retrieve `verifiedMediaType` from server-side metadata and enforce inline/attachment policy. Never read back the client-sent `Content-Type` to construct the response.

## 11. Practice: verifying MIME and nosniff in the browser

This lab uses **Node.js 18 or higher** with no external packages. The server serves a control page and several responses with right/wrong MIME types to observe browser behavior.

The lab includes:

- Classic JavaScript with `text/javascript` MIME type and `nosniff`.
- Classic JavaScript with `text/plain` MIME type and `nosniff`; the browser must block it when used as a script.
- CSS with `text/css` MIME type and `nosniff`.
- CSS with `text/plain` MIME type and `nosniff`; the browser must block it when used as a stylesheet.
- A demo HTML upload opened inline on the same origin to show document script execution.
- A download demo using `application/octet-stream`, `attachment`, and `nosniff`.

Use only harmless demo content. The lab accepts no real file uploads and uses no cookies/sessions.

### 11.1. Create mime-lab.mjs

~~~js
import { createServer } from 'node:http';

const page = [
  '<!doctype html>',
  '<html lang="en"><head><meta charset="utf-8">',
  '<meta name="viewport" content="width=device-width, initial-scale=1">',
  '<title>MIME and nosniff lab</title>',
  '<style>',
  'body{font:16px system-ui,sans-serif;max-width:850px;margin:32px auto;padding:0 16px}',
  'button{padding:8px 12px;margin:4px}',
  'pre{white-space:pre-wrap;background:#f2f2f2;padding:12px}',
  '</style></head><body>',
  '<h1>MIME and nosniff lab</h1>',
  '<p>Observe DevTools Console and Network while loading each resource.</p>',
  '<p>',
  '<button id="good-script">Load correct JavaScript MIME</button>',
  '<button id="bad-script">Load wrong JavaScript MIME</button>',
  '<button id="good-style">Load correct CSS MIME</button>',
  '<button id="bad-style">Load wrong CSS MIME</button>',
  '</p>',
  '<p>',
  '<a href="/uploads/demo.html" target="_blank" rel="noopener">Open untrusted HTML inline</a>',
  '</p>',
  '<p>',
  '<a href="/downloads/demo.html">Download untrusted HTML as attachment</a>',
  '</p>',
  '<pre id="result">No resource loaded.</pre>',
  '<div id="sample">Sample element for stylesheet test.</div>',
  '<script>',
  'const result = document.querySelector("#result");',
  'function loadScript(path) {',
  '  const script = document.createElement("script");',
  '  script.async = true;',
  '  script.src = path;',
  '  script.onload = () => { result.textContent += "\\nLoaded: " + path; };',
  '  script.onerror = () => { result.textContent += "\\nBlocked or failed: " + path; };',
  '  document.head.append(script);',
  '}',
  'function loadStyle(path) {',
  '  const link = document.createElement("link");',
  '  link.rel = "stylesheet";',
  '  link.href = path;',
  '  link.onload = () => { result.textContent += "\\nLoaded: " + path; };',
  '  link.onerror = () => { result.textContent += "\\nBlocked or failed: " + path; };',
  '  document.head.append(link);',
  '}',
  'document.querySelector("#good-script").addEventListener("click", () => loadScript("/assets/good.js"));',
  'document.querySelector("#bad-script").addEventListener("click", () => loadScript("/assets/wrong.js"));',
  'document.querySelector("#good-style").addEventListener("click", () => loadStyle("/assets/good.css"));',
  'document.querySelector("#bad-style").addEventListener("click", () => loadStyle("/assets/wrong.css"));',
  '</script></body></html>',
].join('\n');

const harmlessScript = [
  'window.mimeLabScriptLoaded = true;',
  'document.documentElement.dataset.mimeLabScript = "loaded";',
  'console.info("Correct JavaScript MIME loaded.");',
].join('\n');

const wrongMimeScript = [
  'window.mimeLabWrongScriptLoaded = true;',
  'console.warn("This script should be blocked by nosniff.");',
].join('\n');

const goodCss = '#sample { color: green; font-weight: 700; }';
const wrongCss = '#sample { color: red; font-weight: 700; }';

const untrustedHtml = [
  '<!doctype html>',
  '<html lang="en"><head><meta charset="utf-8"><title>Uploaded demo</title></head>',
  '<body><h1>Demo upload document</h1>',
  '<p>This content is served inline on the same origin.</p>',
  '<script>',
  'document.body.dataset.inlineScript = "executed";',
  'document.body.insertAdjacentHTML("beforeend", "<p id=\\"execution\\">Inline script executed.</p>");',
  '</script></body></html>',
].join('\n');

const server = createServer((request, response) => {
  const url = new URL(request.url, 'http://localhost:3000');

  if (url.pathname === '/') {
    response.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'X-Content-Type-Options': 'nosniff',
      'Cache-Control': 'no-store',
    });
    response.end(page);
    return;
  }

  if (url.pathname === '/assets/good.js') {
    response.writeHead(200, {
      'Content-Type': 'text/javascript',
      'X-Content-Type-Options': 'nosniff',
      'Cache-Control': 'no-store',
    });
    response.end(harmlessScript);
    return;
  }

  if (url.pathname === '/assets/wrong.js') {
    response.writeHead(200, {
      'Content-Type': 'text/plain; charset=utf-8',
      'X-Content-Type-Options': 'nosniff',
      'Cache-Control': 'no-store',
    });
    response.end(wrongMimeScript);
    return;
  }

  if (url.pathname === '/assets/good.css') {
    response.writeHead(200, {
      'Content-Type': 'text/css; charset=utf-8',
      'X-Content-Type-Options': 'nosniff',
      'Cache-Control': 'no-store',
    });
    response.end(goodCss);
    return;
  }

  if (url.pathname === '/assets/wrong.css') {
    response.writeHead(200, {
      'Content-Type': 'text/plain; charset=utf-8',
      'X-Content-Type-Options': 'nosniff',
      'Cache-Control': 'no-store',
    });
    response.end(wrongCss);
    return;
  }

  if (url.pathname === '/uploads/demo.html') {
    response.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'X-Content-Type-Options': 'nosniff',
      'Cache-Control': 'no-store',
    });
    response.end(untrustedHtml);
    return;
  }

  if (url.pathname === '/downloads/demo.html') {
    response.writeHead(200, {
      'Content-Type': 'application/octet-stream',
      'X-Content-Type-Options': 'nosniff',
      'Content-Disposition': 'attachment; filename="demo.html"',
      'Cache-Control': 'private, no-store',
    });
    response.end(untrustedHtml);
    return;
  }

  response.writeHead(404, {
    'Content-Type': 'text/plain; charset=utf-8',
    'X-Content-Type-Options': 'nosniff',
  });
  response.end('Not found');
});

server.listen(3000, () => {
  console.log('Open http://localhost:3000');
});
~~~

### 11.2. Run the lab

~~~bash
node mime-lab.mjs
~~~

Open `http://localhost:3000` in a modern browser.

### 11.3. Test JavaScript MIME

1. Click **Load correct JavaScript MIME**.
2. Open Console and verify the message `Correct JavaScript MIME loaded.`.
3. In Network, select `/assets/good.js` and view `Content-Type: text/javascript` along with `X-Content-Type-Options: nosniff`.
4. Click **Load wrong JavaScript MIME**.
5. The browser must block the script because the response declares `text/plain`; Console typically shows a strict MIME type checking error.

### 11.4. Test CSS MIME

1. Click **Load correct CSS MIME**; the sample element turns green.
2. Click **Load wrong CSS MIME**; the browser blocks the stylesheet declaring `text/plain` when `nosniff` is applied.
3. View Console and response headers in Network.

### 11.5. Compare inline HTML and attachment

1. Open **Open untrusted HTML inline**.
2. The demo page displays `Inline script executed.`; inspect the DOM attribute `data-inline-script` in DevTools.
3. Return to the lab page and select **Download untrusted HTML as attachment**.
4. The browser downloads the file instead of rendering it inline according to `Content-Disposition` behavior.
5. Open the downloaded file in a text editor to inspect its content.

This experiment demonstrates that the right MIME type for HTML does not make user-supplied HTML content safe. In real applications, uploaded files need a separate origin, download permissions, and an appropriate verification/sanitization pipeline.

### 11.6. Inspect with curl

~~~bash
curl -i http://localhost:3000/assets/good.js
curl -i http://localhost:3000/assets/wrong.js
curl -I http://localhost:3000/downloads/demo.html
~~~

Compare `Content-Type`, `X-Content-Type-Options`, and `Content-Disposition` across routes.

### 11.7. Lab limitations

- The lab uses classic scripts with `nosniff` to test MIME types; browsers block script responses declaring `text/plain`. Exact Console output may vary across browsers.
- The HTML upload is harmless demo content, intentionally opened on the same origin to illustrate the security boundary.
- Download behavior may vary by browser, settings, and user; `Content-Disposition: attachment` is a download handling directive, not a guarantee that the file is safe when opened afterward.
- The lab accepts no real uploads, performs no malware scanning, does not sanitize SVG, and does not simulate a CDN/proxy.
- Do not use the lab to test credentials or production data.

## 12. Inspecting and troubleshooting MIME errors

### 12.1. DevTools Network

In DevTools → Network:

1. Select a script, stylesheet, document, or download request.
2. Inspect **Response Headers** and note `Content-Type`.
3. Verify `X-Content-Type-Options` has the value `nosniff`.
4. Check the Request URL and destination type.
5. Check Console for strict MIME type checking errors.
6. If served via a CDN, compare the origin response headers with the final response received by the browser.

Do not just look at the URL extension. A file ending in `.js` where the server returns `text/plain` is still a wrong-MIME response.

### 12.2. curl

Inspect response headers:

~~~bash
curl -I https://app.example.com/assets/app.js
curl -I https://app.example.com/api/profile
curl -I https://app.example.com/uploads/document
~~~

Fetch both body and headers when inspecting bytes/format:

~~~bash
curl -i https://app.example.com/api/data
~~~

`curl` does not execute JavaScript or apply browser MIME policies. Use it to inspect server responses; use a real browser to verify how resources are handled.

### 12.3. Common errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Console reports strict MIME type checking | Script/module returned a non-JavaScript MIME type | Return `text/javascript` and inspect proxy/CDN |
| Stylesheet blocked | CSS returned `text/plain` or `application/octet-stream` | Return `text/css` |
| JSON API interpreted as HTML | Server declared `text/html` or fallback route returned HTML | Return `application/json`; check `Accept` and routing |
| Uploaded file executes scripts when opened | File served inline on the app origin | Separate origin, use `attachment`, sanitize, or convert |
| `nosniff` missing | Middleware/proxy omitted it or CDN stripped header | Check the final response and configure all layers |
| Download opens inside browser | Missing/wrong `Content-Disposition` or user agent policy | Use `attachment`, check filename and real browser behavior |
| Font fails to load | Wrong MIME type or CORS/font policy error | Use `font/woff2` or matching MIME; check CORS for cross-origin fonts |
| SVG runs unintended content | SVG opened as document or via `<object>`/`<iframe>` | Sanitize, rasterize, separate origin, or use `attachment` |

## 13. Secure MIME implementation checklist

1. **Declare accurate Content-Type:** based on server-verified format, never solely on filename.
2. **Add nosniff:** send `X-Content-Type-Options: nosniff` on responses requiring protection.
3. **JavaScript:** use `text/javascript`.
4. **CSS:** use `text/css`.
5. **HTML:** use `text/html; charset=utf-8` and apply appropriate CSP/output encoding.
6. **JSON:** use `application/json`; never return sensitive JSON under `text/html`.
7. **Images/fonts:** use the exact MIME type matching the verified format.
8. **Binary downloads:** use `application/octet-stream` and `Content-Disposition: attachment` when appropriate.
9. **Upload validation:** allowlist, parser/decoder, resource limits, and server-generated filenames.
10. **Never trust client MIME:** multipart `Content-Type` and extensions are client-controlled.
11. **Isolate untrusted content:** serve user files from a separate origin lacking application session cookies.
12. **Handle SVG:** sanitize or rasterize; avoid opening inline on the app origin.
13. **Do not cache sensitive content:** select `Cache-Control: private`/`no-store` according to the data.
14. **Configure CDN/proxy:** preserve `Content-Type` and `nosniff`; avoid unsafe default types.
15. **Test destinations:** verify navigation, script, stylesheet, image, and download individually.
16. **Observe real browsers:** check Console, Network, and target browsers.

## 14. Misconceptions to avoid

| Misconception | Accurate understanding |
| --- | --- |
| “`nosniff` disables all MIME sniffing in browsers.” | It enforces strict MIME checking for scripts/styles in standardized cases; it is not a universal toggle for all navigations/downloads. |
| “With `nosniff`, `Content-Type` can be wrong.” | Wrong MIME can cause the browser to block the resource; the server must still declare accurately. |
| “CORS stops browsers from executing wrong-MIME files.” | CORS controls cross-origin read permissions; MIME checking is a separate mechanism. |
| “A `.png` file is an image.” | Extensions are client-controlled; inspect content using a parser/decoder. |
| “If the client sends `image/png`, that metadata can be saved.” | Multipart `Content-Type` is untrusted data; the server must determine the file type itself. |
| “SVG is an image so it has no scripts.” | SVG has active content in certain contexts; direct open/object/iframe differs from `<img>`. |
| “`Content-Disposition: attachment` makes a file safe.” | It requests a download; the file can still be dangerous when opened by a browser or another application. |
| “`text/plain` always guarantees content cannot run.” | Consider browser, destination, sniffing behavior, and where the file is opened; use origin isolation for untrusted content. |
| “`no-store` replaces `nosniff`.” | Cache policy and MIME handling solve two different problems. |
| “Magic bytes are enough to verify a file.” | Polyglot files, parser bugs, and active content require additional validation, transformation, and isolation. |

## 15. Self-assessment questions

**Q1.** How does `Content-Type` differ from `Accept`?

**Suggested answer:** `Content-Type` describes the actual request/response body; `Accept` is the list of media types the client wants to receive.

**Q2.** What is MIME sniffing?

**Suggested answer:** The browser guessing the content type from response bytes when metadata is missing, ambiguous, or in a context requiring sniffing under user agent rules.

**Q3.** What does `X-Content-Type-Options: nosniff` protect?

**Suggested answer:** It tightens MIME checking for scripts and stylesheets; the browser blocks the resource if the MIME type does not match the destination.

**Q4.** Why does `nosniff` not make uploaded HTML files safe?

**Suggested answer:** HTML declared as `text/html` is still parsed into a document; `nosniff` does not sanitize content or isolate files from the origin.

**Q5.** Why not trust `Content-Type` in multipart uploads?

**Suggested answer:** Clients can pick arbitrary filenames and `Content-Type` values; the server must verify content with allowlists and parsers/decoders.

**Q6.** Why is HTML upload on the same origin dangerous?

**Suggested answer:** When opened as a document, scripts can run in the application's origin and use the browser session to call same-origin endpoints.

**Q7.** What is the role of `Content-Disposition: attachment`?

**Suggested answer:** It tells the browser to download the response rather than display it inline per user agent behavior; it does not replace scanning, authorization, or origin isolation.

**Q8.** Why does SVG need special handling?

**Suggested answer:** SVG can contain active content; behavior depends on how it is opened or embedded.

**Q9.** Does CORS replace `nosniff`?

**Suggested answer:** No. CORS controls cross-origin JavaScript reading responses; `nosniff` checks MIME types for certain resource destinations.

**Q10.** What should you check when the browser reports strict MIME type checking?

**Suggested answer:** Check the destination, response `Content-Type`, `nosniff`, static server routes, and final headers after CDN/proxies.

## References

- WHATWG — [MIME Sniffing Standard](https://mimesniff.spec.whatwg.org/).
- WHATWG — [Fetch Standard: X-Content-Type-Options nosniff check](https://fetch.spec.whatwg.org/).
- IETF — [RFC 9239: Updates to ECMAScript Media Types](https://www.rfc-editor.org/rfc/rfc9239.html).
- IETF — [RFC 9110: HTTP Semantics, Content-Type and Content-Disposition](https://www.rfc-editor.org/rfc/rfc9110.html).
- IETF — [RFC 8187: Character Set and Language Encoding for HTTP Header Field Parameters](https://www.rfc-editor.org/rfc/rfc8187.html).
- MDN — [X-Content-Type-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Content-Type-Options).
- MDN — [MIME types](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/MIME_types).
- MDN — [Content-Type](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Type).
- OWASP — [File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).
- OWASP — [Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html).
