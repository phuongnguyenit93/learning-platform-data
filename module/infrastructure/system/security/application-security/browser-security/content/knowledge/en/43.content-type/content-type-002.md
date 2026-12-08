# Content sniffing

> **Chapter:** Content type  
> **Lesson:** Content sniffing — how browsers detect content types and defend against MIME confusion  
> **Module scope:** **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** — analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, security headers, and empirical behavior verification.

## Learning Objectives

After this lesson, you can:

1. Explain MIME types and the role of HTTP `Content-Type`.
2. Distinguish server-declared media types from browser-performed content sniffing.
3. Describe scenarios where browsers need to infer content types by request destination.
4. Configure `X-Content-Type-Options: nosniff` appropriately and understand its limitations.
5. Distinguish MIME types for HTML, JavaScript, CSS, JSON, images, fonts, and binaries.
6. Analyze risks of MIME confusion, stored XSS, script execution, and polyglot files.
7. Design secure upload, download, and static hosting workflows.
8. Combine MIME policy with CSP, CORS, `Content-Disposition`, and origin isolation.
9. Inspect response headers and browser behavior using DevTools.
10. Build a content-type handling checklist for web applications.

## 1. What is content sniffing?

When a browser receives an HTTP response, it needs to know whether the body is HTML, JavaScript, CSS, JSON, an image, a font, video, or binary data. This information determines how the browser decodes, renders, or executes the content.

The server typically declares the content type using the `Content-Type` header. Example:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html>
<html lang="en">
  <title>Sample Page</title>
  <p>Hello</p>
</html>
```

**Content sniffing** is the process by which a browser infers the content type from the response bytes or request context when needed. The browser may examine file signatures, initial structure, or characteristics of the body to decide how to handle it.

This inference helps maintain compatibility with legacy servers or responses with missing or inaccurate MIME types. However, if the browser interprets content differently than the server intended, data assumed to be plain text or an image may be treated as HTML/script. This discrepancy creates **MIME confusion** and can lead to XSS or unintended content execution.

### 1.1. What is a MIME type?

A MIME type (media type) describes the representation type using a `type/subtype` structure, optionally accompanied by parameters:

```text
type/subtype; parameter=value
```

Examples:

| Content-Type | Meaning |
|---|---|
| `text/html; charset=utf-8` | HTML document |
| `text/plain; charset=utf-8` | Plain text |
| `text/css` | CSS stylesheet |
| `text/javascript` | JavaScript |
| `application/json` | JSON |
| `image/png` | PNG image |
| `image/jpeg` | JPEG image |
| `image/svg+xml` | SVG document |
| `application/pdf` | PDF |
| `application/octet-stream` | Generic binary data |

A MIME type name does not by itself verify that the actual bytes match the format. If a server declares `image/png` while the body is HTML, browsers and intermediaries may process it differently depending on context and policy. Therefore, the server must inspect the content before labeling the response.

### 1.2. Content-Type and Content-Encoding are two different things

- `Content-Type` describes the representation type after decoding the content coding.
- `Content-Encoding` describes the coding applied to the representation, such as `gzip` or `br`.

Example:

```http
Content-Type: application/json; charset=utf-8
Content-Encoding: br
```

The browser decodes Brotli first, then processes the body as JSON. Do not declare `Content-Type: application/gzip` just because a response is compressed with gzip; the MIME type must still describe the underlying content.

### 1.3. MIME type is not an extension

File extensions such as `.png`, `.jpg`, `.html`, and `.js` are merely naming indicators. They do not prove that the file's bytes belong to that format.

A file named `avatar.png` can contain HTML, SVG, or arbitrary data. If a server trusts a client-supplied extension and responds with the corresponding MIME type, an attacker can exploit this to inject active content into the display pipeline.

Distinguish between:

- Filename/extension: metadata set by the user or system.
- MIME type: the representation label sent by the server.
- File signature/magic bytes: format markers inside the bytes.
- Parser validation: checking actual structure using an appropriate parser.

No single check alone is sufficient to confirm every uploaded file is safe.

## 2. Why do browsers perform content sniffing?

The web has a long history of servers declaring inaccurate or missing MIME types. Browsers need compatibility with those websites, so certain request types have dedicated content-detection rules.

However, handling depends on the **request destination**: navigating to a document, loading a script, stylesheet, image, font, media, or fetching data do not necessarily follow the same rules.

### 2.1. Context affects interpretation

The exact same byte sequence can be processed differently depending on how it is loaded:

- Navigating to a URL can create a document for the browser to render.
- `<script src>` requires a resource with an appropriate JavaScript MIME type.
- `<link rel="stylesheet">` requires a CSS stylesheet.
- `<img>` requires image data decoded as an image.
- Fetch/XHR delivers bytes to JavaScript; the application can parse them according to its API.

Consequently, you cannot conclude that browsers will always sniff every response or always trust `Content-Type`. Behavior must be evaluated per request type and specific standard/browser.

### 2.2. Sniffing can create misinterpretation boundaries

Suppose an application allows uploading text files and stores them on the same origin as the main page. The server returns:

```http
Content-Type: text/plain
```

If a browser or context interprets those bytes differently from the application's intent, the content can become active content. Conditions such as misdeclared MIME responses, missing `nosniff`, overly broad static hosting rules, or polyglot content increase this risk.

Do not design security around the assumption that browsers will always keep content as text simply because the filename ends in `.txt` or the server sets an inconsistent header.

### 2.3. Content sniffing and XSS

MIME confusion can facilitate multiple forms of XSS:

- **Stored XSS via upload:** an attacker uploads HTML/SVG content and a victim opens the URL on a trusted origin.
- **MIME confusion:** the server declares a content type that mismatches the body, and the browser handles it unexpectedly.
- **Script/style confusion:** an endpoint returns non-JavaScript/CSS bytes that get used in a script or stylesheet context.
- **Content-type bypass:** the application relies on file extensions or client-supplied `Content-Type` to decide whether content is safe.

Accurate MIME types and `nosniff` are important defense layers, but they do not replace output encoding, sanitization, CSP, or origin isolation for user-controlled content.

## 3. X-Content-Type-Options: nosniff

`X-Content-Type-Options` is a response header that tells the browser to enforce strict MIME checking for certain request types. The standardized value is `nosniff`.

Example:

```http
X-Content-Type-Options: nosniff
```

### 3.1. What does nosniff do?

In modern browsers implementing Fetch/MIME sniffing rules, `nosniff` is particularly critical for requests whose destination is `script` or `stylesheet`:

- For script requests, the browser checks whether the response has an appropriate JavaScript MIME type. If the MIME type is invalid, the browser blocks execution.
- For stylesheet requests, the browser requires an appropriate CSS MIME type, typically `text/css`; if incorrect, the stylesheet is blocked.
- The browser logs a MIME error message in Console/DevTools to aid diagnosis.

For example, if the server returns JavaScript bytes but declares:

```http
Content-Type: text/plain
X-Content-Type-Options: nosniff
```

When the resource is loaded as a script, the browser blocks execution because the MIME type is not an accepted JavaScript MIME type.

### 3.2. nosniff is not an off switch for all sniffing

Do not interpret `nosniff` as a guarantee that the browser will never infer content types in any context. Exact rules depend on the request destination and browser implementation; the header primarily enforces strict MIME checking for scripts and stylesheets.

It also does not:

- Verify whether an uploaded file actually matches its declared format.
- Turn an HTML upload into plain text in every navigation.
- Prevent legitimate loaded and executed JavaScript from reading the DOM.
- Replace CSP, output encoding, sanitization, or origin isolation.
- Erase content already cached or stored in application storage.

For user-uploaded files, you must still validate content, assign an appropriate MIME type, decide on inline vs. download, and consider serving from a separate origin.

### 3.3. Where should nosniff be sent?

It can be applied across all web responses if the application already declares accurate MIME types. At a minimum, apply it consistently to:

- JavaScript and CSS.
- JSON/API responses.
- File uploads/downloads.
- Static assets.
- HTML documents and routes serving user-controlled content.

Example response configuration:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
Cache-Control: no-store
```

Set the header at the application server, reverse proxy, or CDN under a unified policy. After deployment, inspect actual responses because proxies or edge rules may overwrite or strip headers.

## 4. Declaring accurate MIME types for each content type

The MIME type should reflect the bytes the server actually sends. Do not choose a MIME type based solely on the URL extension, client-sent request headers, or form data.

### 4.1. HTML

Use:

```http
Content-Type: text/html; charset=utf-8
X-Content-Type-Options: nosniff
```

HTML is active content: the browser parses markup, builds a DOM, and may execute scripts according to policy. If HTML content comes from users, do not serve it as a trusted same-origin page without proper sanitization and isolation design.

### 4.2. JavaScript

Use a browser-recognized JavaScript MIME type, most commonly:

```http
Content-Type: text/javascript; charset=utf-8
X-Content-Type-Options: nosniff
```

If a server returns a JavaScript file with `text/plain`, `application/octet-stream`, or a non-JavaScript MIME type, the browser may block the script when strict MIME checking applies. Fix the response header where the file is served instead of removing `nosniff` to make the script run.

Do not use `application/json` or `text/html` to serve JavaScript simply because the body is text.

### 4.3. CSS

Use:

```http
Content-Type: text/css; charset=utf-8
X-Content-Type-Options: nosniff
```

If a stylesheet returns a MIME type other than `text/css`, the browser may reject the stylesheet. Inspect the URL, response headers, CDN metadata, and Console rather than deleting `nosniff`.

### 4.4. JSON

Use:

```http
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
```

JSON is a data format, not an HTML document. Clients should parse it with `response.json()` or an appropriate JSON parser; do not insert JSON strings into `innerHTML`.

Do not return API JSON under `text/html` merely to avoid client errors. If the API returns personal data, set an appropriate cache policy such as `Cache-Control: no-store` or `private, no-cache` based on your threat model.

### 4.5. Images and SVG

Use the MIME type matching the format:

```http
Content-Type: image/png
X-Content-Type-Options: nosniff
```

`image/svg+xml` is SVG, an XML-based format capable of containing active content in certain usage scenarios. Do not treat uploaded SVGs as harmless bitmap images.

If you only need to display uploaded images, decode and re-encode them into PNG/JPEG/WebP using a trusted image library, strip unnecessary metadata, and serve the processed output. If SVGs must be kept, sanitize them with an appropriate parser/library, restrict features, and serve them under a secure origin architecture.

### 4.6. Binaries and documents

For data lacking a specific MIME type or when you do not want the browser to render inline, `application/octet-stream` is typically the generic choice. PDFs can use `application/pdf`; fonts, audio, and video require their corresponding MIME types.

Combine with `Content-Disposition: attachment` if the goal is file download. MIME type and disposition answer two distinct questions: what type of data it is, and whether the browser is advised to display it inline or download it.

## 5. Content sniffing across request destinations

A response is not handled identically everywhere. Understand the request destination before diagnosing MIME errors or choosing headers.

### 5.1. Script destination

Example:

```html
<script src="/assets/app.js"></script>
```

The browser expects JavaScript. With `nosniff`, responses without a recognized JavaScript MIME type are blocked. For module scripts, browsers inherently enforce strict MIME checking under module loading rules.

Do not serve user uploads from a URL that can be embedded as a script. Never allow an attacker to control the response body or MIME type of an endpoint used as a script.

### 5.2. Style destination

Example:

```html
<link rel="stylesheet" href="/assets/site.css">
```

The browser requires CSS. If the response returns `text/plain` or an HTML error page while the URL ends in `.css`, the stylesheet may be blocked when strict MIME checking applies.

Check the status code as well. Some CDN/authentication errors return an HTML login page for a CSS URL; the real issue lies in routing, session handling, or deployment, not a reason to weaken MIME policy.

### 5.3. Image destination

Example:

```html
<img src="/uploads/avatar.png" alt="Profile picture">
```

The browser decodes the content as an image according to image destination rules. Even so, upload validation must verify the real format and process safely. Do not assume that content embeddable via `<img>` is safe if opened directly as a document or used in another context.

SVG in particular warrants scrutiny because it can be navigated to as a document and has capabilities beyond bitmap images.

### 5.4. Navigation/document destination

When a user opens a URL directly or clicks a link, the browser may create a document. Navigation handling has its own rules and should not be inferred solely from `<script>` or `<img>` behavior.

`nosniff` does not replace setting the proper `Content-Type` for a document. If you want users to download user-supplied content, use `Content-Disposition: attachment`, an appropriate MIME type, and an isolated origin where needed.

### 5.5. Fetch/XHR destination

Fetch usually hands the response body to JavaScript. The application decides how to parse it via `response.json()`, `response.text()`, `response.blob()`, or `response.arrayBuffer()`.

Do not rely on `fetch()` succeeding as proof that the response has the right MIME type or is safe. Check the status, `Content-Type`, and schema; then parse the data according to the expected format. CORS only controls whether script is permitted to read a cross-origin response; it does not verify that the MIME/body is safe.

## 6. Risks from file uploads and user-controlled content

Upload endpoints are where MIME confusion easily surfaces because users control the filename, extension, metadata, and uploaded bytes. The `Content-Type` header inside a multipart request is also client-supplied and can be spoofed.

### 6.1. Do not trust client-supplied Content-Type

A multipart upload can contain:

```http
Content-Disposition: form-data; name="file"; filename="avatar.png"
Content-Type: image/png

<client-sent bytes>
```

The `image/png` value here does not prove the file is actually a PNG. An attacker can send HTML or SVG while declaring `image/png`, or rename the file to `.png`.

The server must determine the format independently using an allowlist, signature inspection, and parsing via an appropriate library. Client-side validation only aids UX and establishes no trust boundary.

### 6.2. Secure upload workflow

A practical pipeline may include:

1. Allow only the formats the business genuinely needs.
2. Limit size, file count, upload rate, and total quota.
3. Normalize the filename; do not use the client filename as the storage path.
4. Determine the file type from its bytes using a trusted library.
5. Parse/decode the file to verify its actual structure.
6. Reject files that fail the allowlist or have anomalous structure.
7. For images, consider decoding and re-encoding to strip unnecessary payloads/metadata.
8. Store files outside the webroot or in non-executable object storage.
9. Generate random storage keys and enforce authorization on download.
10. When serving, assign the server-verified `Content-Type` and appropriate security headers.

Magic bytes are a signal, not absolute proof. Polyglot files can be valid to multiple parsers or have compliant leading bytes while the remaining structure is malicious. Combine parser validation, allowlists, and safe serving practices.

### 6.3. SVG, HTML, and XML require special handling

SVG can contain markup, event handlers, and external resource references. HTML and XML can also trigger parsers or active features when opened by browsers as documents.

If the application only needs thumbnails, rasterize SVGs into bitmaps on the server using a trusted tool. If SVG/HTML previews must be permitted, use a dedicated sanitizer, strip unnecessary features, and serve from an isolated origin.

Do not treat the fact that a file renders inside `<img>` as proof that the same URL is safe when opened directly in a new tab.

### 6.4. File uploads should not share a trust boundary with the application

If a user uploads HTML and the file is served from the same origin as the main page, that document can inherit the application origin's privileges when opened directly. Depending on cookie scope and architecture, active content can interact with the application's resources or session.

Prefer serving user content from a separate site (a different registrable domain) that does not receive the application's login cookies. Do not set cookies with overly broad `Domain` attributes unless necessary; use host-only cookies for the application. Control CORS and resource access permissions on the upload origin.

A separate origin establishes an additional boundary for the DOM, storage, and same-origin access. It does not replace download authorization checks or content validation.

## 7. Serving files and safe downloads

When returning files to the browser, the server must decide the MIME type and disposition independently.

### 7.1. Content-Disposition: inline and attachment

- `inline`: gives the browser the option to display the content based on its MIME type and support.
- `attachment`: advises the browser to download the file instead of displaying it directly.

Download example:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="download.bin"
X-Content-Type-Options: nosniff
```

For verified PDFs intended for inline viewing, the server can use `Content-Type: application/pdf` with `Content-Disposition: inline`. For untrusted user uploads, prefer `attachment` or previewing inside a sandbox/separate origin.

`attachment` is not a guarantee that the browser will never process the file differently after download or when the user opens it. Design both storage and file opening workflows safely.

### 7.2. Filename in Content-Disposition

Do not concatenate client-supplied filenames directly into response headers. Strip CR/LF, path separators, and control characters; use a standard library to encode the filename and support `filename*` when Unicode is needed.

Example:

```http
Content-Disposition: attachment; filename="report.pdf"; filename*=UTF-8''bao-cao.pdf
```

The filename is only a display label. Do not use it as a storage path, authorization key, or proof of format.

### 7.3. Headers for user-uploaded content

A download response can use:

```http
Content-Type: application/octet-stream
Content-Disposition: attachment
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
```

Choose the verified MIME type if the browser needs to preview a specific format. If the response is sensitive or access-controlled, the cache policy must align with session and authorization requirements.

### 7.4. Previewing untrusted content

If the product needs to preview user-supplied HTML/SVG/PDF or documents:

- Serve previews from a separate origin/site.
- Use an iframe with `sandbox` and minimal permissions.
- Add an appropriate CSP, potentially using `sandbox` and `default-src 'none'` for content needing no external resources.
- Do not grant `allow-same-origin` or `allow-scripts` unless functionally required.
- Do not send the application's session cookies to the preview origin.
- Restrict network access and resource sources.
- Provide a separate download route if users want the original file.

Example strict policy for a simple preview page:

```http
Content-Security-Policy: sandbox; default-src 'none'; img-src data: blob:
X-Content-Type-Options: nosniff
Referrer-Policy: no-referrer
```

CSP `sandbox` is an additional layer. Test with actual content because previews may require more specific directives.

## 8. Combining MIME policy with security headers

Accurate MIME types are the foundation; security headers provide additional processing boundaries for the browser.

### 8.1. Baseline headers

Example for a standard web response:

```http
Content-Type: text/html; charset=utf-8
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
```

`Content-Type` describes the document; `nosniff` enforces strict MIME handling for applicable request destinations; `Referrer-Policy` reduces the source URL information transmitted.

### 8.2. CSP reduces unintended execution

CSP can restrict sources for scripts, styles, frames, and connections:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

CSP does not fix wrong MIME types. `nosniff` does not replace CSP. Even if a script is allowed to load and has a valid MIME type, CSP still governs whether that script is permitted to execute.

### 8.3. CORS does not verify content

CORS controls whether JavaScript can read a response cross-origin. It does not prove that the response is safe JSON, an image, or a safe script; nor does it prevent requests from reaching the server.

If an API returns JSON, declare `application/json`, check authorization, and enable CORS only for allowed origins. Do not use `Access-Control-Allow-Origin: *` as a workaround for MIME confusion.

### 8.4. CORP and cross-origin resource loading

`Cross-Origin-Resource-Policy` (CORP) can restrict which contexts are allowed to load a response as a resource. It is useful for protecting sensitive resources from being embedded cross-origin in certain contexts.

Example:

```http
Cross-Origin-Resource-Policy: same-origin
```

CORP does not replace MIME types or `nosniff`, and it is not a defense against same-origin XSS. Only enable policies that match how the application actually shares images, fonts, or API resources.

## 9. Designing static hosting and file services

Static hosting often maps URL extensions to MIME types. Misconfiguration can cause browsers to receive responses with wrong MIME types or turn dynamic routes into places serving user-controlled content.

### 9.1. Use system-managed MIME maps

- Use MIME maps maintained by the framework, web server, or object storage.
- Keep maps consistent across development, staging, production, and CDN.
- Do not let clients supply arbitrary MIME types and write them straight to object metadata.
- Do not use extensions as the sole source of validation.
- For unsupported formats, reject or serve as a generic download.

### 9.2. Troubleshooting static hosting errors

A JavaScript file might return an HTML error page due to route rewrites, login redirects, or CDN fallbacks. The browser then reports a MIME mismatch when the script loads.

When investigating errors, check:

1. Is the request URL correct?
2. Is the status code 200, 301/302, or a 4xx/5xx error?
3. Is the actual response body JavaScript or an HTML error page?
4. Does the `Content-Type` header have the right MIME type?
5. Is the CDN serving stale cache or rewriting to `index.html`?
6. Is `nosniff` blocking a misdeclared MIME response as expected?

Never remove `nosniff` to hide a deployment error. Fix the route, response body, or MIME mapping at the source.

### 9.3. Do not serve user content from trusted asset paths

Prevent user uploads from writing into directories or URL prefixes used for the application's scripts, stylesheets, or HTML. Static assets must originate from trusted build/deploy pipelines with write permissions isolated from the upload service.

Use separate object storage/buckets, server-generated storage keys, and file-serving routes with explicit authorization.

## 10. MIME confusion and polyglot files

A polyglot is a file crafted so that multiple parsers can recognize or process the same byte sequence as different formats. For example, a file may contain valid structure for an image parser while also containing byte segments interpreted by an HTML parser.

### 10.1. Why extensions and magic bytes are not enough

- Extensions can be renamed.
- Multipart `Content-Type` is declared by the client.
- Magic bytes can be spoofed or only validate the start of the file.
- Some formats have flexible containers/metadata.
- Different parsers can accept different structures.

Parse with dedicated libraries and process according to the formats the product genuinely requires. For images, decoding and re-encoding typically eliminates many payload types and unnecessary metadata, though libraries must stay updated and resource-bounded.

### 10.2. Content-type confusion in download routes

If a route returns user-controlled content and the server chooses the MIME type from the extension, an attacker can trick the browser into opening the content as an active document.

Example of dangerous logic:

```text
mimeType = lookupMimeType(filenameFromUser)
return response(bodyFromUser, Content-Type = mimeType)
```

This logic trusts a client-controlled filename. Determine the MIME type from validated content and use a separate download route with `Content-Disposition: attachment` when inline rendering is unnecessary.

### 10.3. Do not use uploaded files to run application scripts

Do not allow uploads to write into directories containing JavaScript/CSS imported by the app or routes loadable via `<script>`. If users need to create themes or templates, process them through a moderation/sanitization pipeline and a separate sandbox.

Never allow users to set `Content-Type: text/javascript` or `text/html` in object metadata to control how browsers execute it. Serving metadata must be server-managed.

## 11. JSON, APIs, and content-type confusion

APIs typically return JSON, yet can be misconfigured to return `text/html`, `text/plain`, or `application/octet-stream`.

### 11.1. Return proper application/json

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
Cache-Control: no-store

{"ok":true,"count":3}
```

Clients can verify the media type before parsing:

```js
const response = await fetch('/api/items');

if (!response.ok) {
  throw new Error('API request failed');
}

const contentType = response.headers.get('content-type') || '';
const mediaType = contentType.split(';', 1)[0].trim().toLowerCase();

const isJsonMediaType =
  mediaType === 'application/json' ||
  (mediaType.startsWith('application/') && mediaType.endsWith('+json'));

if (!isJsonMediaType) {
  throw new TypeError('Unexpected response media type');
}

const data = await response.json();
```

`application/problem+json` and `application/*+json` media types can be JSON-based formats. After parsing, you still must validate the schema and inspect the data before using it.

### 11.2. Do not insert JSON into HTML sinks

Do not pass JSON strings into `innerHTML`, `outerHTML`, or similar DOM sinks. Use `textContent` to display text or construct DOM nodes with a controlled structure.

If an API returns user-supplied content, encode it according to the rendering context. The `application/json` MIME type does not automatically make embedded strings safe when inserted into HTML.

### 11.3. Do not confuse CORS with MIME validation

Cross-origin Fetch requests may be blocked by CORS from allowing JavaScript to read the response, yet the server still receives the request. When CORS allows reading the response, the application must still check the status, `Content-Type`, schema, and data.

CORS does not verify that the response body is genuine JSON and does not replace `nosniff`.

## 12. Content sniffing, CSP, and related defenses

Each layer solves a different part of the problem:

| Mechanism | Role |
|---|---|
| `Content-Type` | Declares the representation type |
| `X-Content-Type-Options: nosniff` | Strict MIME checking for applicable request destinations |
| CSP | Restricts resource/document sources and behavior |
| CORS | Controls cross-origin response reading by JavaScript |
| CORP | Restricts loading resources from cross-origin contexts |
| `Content-Disposition` | Advises the browser to render inline or download |
| Origin isolation | Separates DOM, storage, and cookie privileges per site/origin |
| Upload validation | Inspects file format and structure before storing/serving |

No single header solves all MIME confusion. For instance, `nosniff` does not sanitize HTML uploads; CSP does not verify a file is a PNG; `Content-Disposition: attachment` does not replace authorization or file inspection.

## 13. Troubleshooting MIME mismatches

MIME errors are usually symptoms of a server returning the wrong response, misconfigured route rewrites, or inconsistent static asset configuration.

### 13.1. Script blocked due to MIME type

Console messages may indicate the browser refused to execute a script due to an invalid MIME type when `nosniff` is enabled.

Check:

- Does the response actually contain JavaScript bytes?
- Is `Content-Type` a JavaScript MIME type?
- Was it redirected to a login page or HTML error page?
- Is the CDN returning a stale cached response?
- Does the static host map the `.js` extension properly?

Fix the MIME mapping or route. Do not remove `nosniff` so the browser accepts a wrong-MIME response.

### 13.2. Stylesheet rejected

The browser may report that the stylesheet does not have a CSS MIME type. Check that the response header has `text/css`, the status code succeeded, and the body is CSS rather than an HTML error page.

If CSS is built into hashed filenames, verify that the manifest and deployed paths match. If the CDN returns `index.html` for all non-existent URLs, fix the fallback rule so missing assets return 404 instead of 200 HTML.

### 13.3. JSON parser errors

If `response.json()` fails:

1. Check the status code.
2. Check `Content-Type`.
3. Check whether the response body is JSON or an HTML login/error page.
4. Check charset and encoding.
5. Check whether the server prepended text/debug output before the JSON.

Do not fix this by parsing every response as text and calling `eval`. JSON must be parsed with a JSON parser and its schema must be validated.

### 13.4. Upload rendered as HTML

If an uploaded file opens as a document:

- Check `Content-Type` and `Content-Disposition`.
- Check whether the file is served from the same origin as the app.
- Check whether user-controlled metadata determines the MIME type.
- Check whether CDN/object storage overrides headers.
- Switch to attachment downloads or preview on an isolated origin.
- If it is an image, consider rasterizing/re-encoding.

Do not rely on filename extensions or the fact that an upload was accepted to conclude the content is safe.

## 14. Lab A — Observing MIME types and nosniff

Use a local server or staging environment you control. Create a harmless test JavaScript file:

```js
console.log('MIME test loaded');
```

1. Serve the file with `Content-Type: text/javascript`.
2. Add `X-Content-Type-Options: nosniff`.
3. Embed the file in a test page using `<script src>`.
4. Open DevTools → Network and verify the response headers.
5. Confirm the script runs and the log appears.
6. Change `Content-Type` to `text/plain` while keeping `nosniff`.
7. Reload the page and check the Console; the browser must reject the script due to the inappropriate MIME type.
8. Restore the accurate MIME type and verify the error disappears.

Expected outcome: observe `nosniff` enforcing strict MIME checks for the script destination.

## 15. Lab B — Testing stylesheet MIME

1. Create a simple stylesheet that changes the background color of a test area.
2. Serve the file with `Content-Type: text/css` and `nosniff`.
3. Use `<link rel="stylesheet">` to load the file.
4. Verify the stylesheet is applied.
5. Change the response to `text/plain` or return an HTML error page.
6. Reload and observe the browser rejecting the stylesheet.
7. Fix the MIME mapping and verify CSS works again.

Do not delete `nosniff` to make the stylesheet run. Fix the response type at the server/CDN.

## 16. Lab C — Safe file upload and download

Use a staging application with synthetic files and no real data.

1. Upload a valid PNG image.
2. Upload a text file renamed to `.png` declaring a fake multipart `Content-Type`.
3. Verify the server does not trust client-sent MIME types or extensions.
4. Check parser/signature validation and size limits.
5. Verify the server assigns `Content-Type` from validation results.
6. Download an untrusted file and inspect `Content-Disposition`, `nosniff`, and cache policy.
7. Verify the filename is safely encoded and cannot inject CR/LF into headers.
8. Verify the file URL is served from a dedicated upload origin/site if supported by the product.

Expected outcome: mismatched files are rejected or served as generic downloads; user content never executes as a trusted document.

## 17. Lab D — Testing static hosting and APIs

1. Open a JavaScript asset and a CSS asset from staging.
2. Verify status, body, `Content-Type`, and `X-Content-Type-Options`.
3. Request a non-existent asset URL and verify the server returns 404 rather than falling back to 200 HTML.
4. Call a JSON API and check `application/json; charset=utf-8`.
5. Test an HTML login/error response at an API URL and verify the client does not mistakenly parse it as JSON.
6. Verify the CDN does not override MIME types or strip `nosniff`.
7. Test a cross-origin request in a controlled environment and distinguish CORS errors from MIME errors.
8. Record results by browser/version.

Never upload malicious HTML/SVG to production systems. Use harmless test files and staging environments.

## 18. Content sniffing review checklist

| Item | Question to answer |
|---|---|
| `Content-Type` | Does every response declare a MIME type matching its bytes? |
| Charset | Do text/HTML/JSON use clear and consistent UTF-8 charsets? |
| `Content-Encoding` | Is compression kept separate from MIME type? |
| `nosniff` | Do responses include `X-Content-Type-Options: nosniff`? |
| Script | Do JavaScript assets have a browser-recognized MIME type? |
| Stylesheet | Do CSS assets return `text/css`? |
| JSON | Do APIs return `application/json` or an appropriate `+json` media type? |
| Upload | Does the server ignore client-supplied MIME types and extensions during validation? |
| File parser | Are signatures checked and files parsed/decoded with appropriate libraries? |
| Polyglot | Are multi-format files or anomalous structures handled? |
| SVG/HTML | Is active content sanitized/rasterized and isolated? |
| Storage | Are uploads kept outside the webroot and prevented from writing to asset paths? |
| Origin | Is user content served from a separate site that does not receive app session cookies? |
| Download | Does `Content-Disposition` match inline vs. attachment requirements? |
| Filename | Are filenames encoded and stripped of CR/LF/path traversal characters? |
| Cache | Do sensitive files have appropriate cache policies? |
| CSP | Do previews have minimal sandbox/CSP? |
| CORS/CORP | Do cross-origin access and resource loading have appropriate allowlists? |
| CDN | Does the edge preserve `Content-Type` and security headers? |
| Testing | Have script, stylesheet, image, navigation, and fetch destinations been tested? |
| Monitoring | Are MIME mismatches logged and anomalous uploads detected? |

## 19. Self-check questions

**1.** What is content sniffing?  
**Answer:** The browser infers the content type from response bytes or request context when needed to determine how to handle the response.

**2.** Which header declares a response's MIME type?  
**Answer:** `Content-Type`.

**3.** How does `Content-Type` differ from `Content-Encoding`?  
**Answer:** `Content-Type` describes the representation; `Content-Encoding` describes codings such as gzip or Brotli applied to the representation.

**4.** Why should you not trust `Content-Type` in multipart uploads?  
**Answer:** The client controls that value and can declare something different from the actual bytes.

**5.** What is the primary effect of `X-Content-Type-Options: nosniff`?  
**Answer:** It instructs the browser to perform strict MIME checking, specifically blocking script/stylesheet requests with inappropriate MIME types.

**6.** Does `nosniff` disable all content sniffing across every navigation?  
**Answer:** No. Rules depend on the request destination; the header primarily enforces strict MIME checking for scripts and stylesheets.

**7.** What is the common MIME type for CSS?  
**Answer:** `text/css`.

**8.** What is the standard MIME type for JavaScript?  
**Answer:** `text/javascript`.

**9.** Why do SVG uploads require careful handling?  
**Answer:** SVG is an XML-based format and can contain active content when opened as a document.

**10.** What does `Content-Disposition: attachment` solve?  
**Answer:** It advises the browser to download the file instead of displaying it inline; it does not replace file validation or authorization.

**11.** Why should user uploads be served from a separate origin?  
**Answer:** So that user-controlled active content does not share a trust boundary with the application and its sessions.

**12.** Does CORS verify that a response body is genuine JSON?  
**Answer:** No. CORS controls cross-origin response reading; the application must still check `Content-Type`, parse, and validate the schema.

## Key Takeaways

**Content sniffing is the browser inferring content types when processing responses; MIME confusion arises when the browser's interpretation differs from the server's intent.** Always declare an accurate `Content-Type`, keep it separate from `Content-Encoding`, and send `X-Content-Type-Options: nosniff` so browsers enforce strict MIME checking for scripts and stylesheets.

Do not trust client-sent extensions or multipart `Content-Type` headers. Verify files using allowlists, signatures, and proper parsers; consider rasterizing images, sanitizing SVGs, and serving user content from a separate origin/site. Use `Content-Disposition: attachment` for downloads not needing inline display, CSP `sandbox` for previews, and inspect static hosting/CDNs to avoid returning HTML error pages under script/CSS URLs. `nosniff`, CSP, CORS, CORP, and origin isolation complement one another; no single mechanism replaces content validation, authorization, and real browser testing.
