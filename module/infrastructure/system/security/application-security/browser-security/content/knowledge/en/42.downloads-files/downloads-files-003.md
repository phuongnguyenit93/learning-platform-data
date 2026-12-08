# Content-Type: controlling how browsers interpret and download files

## 1. Why is Content-Type important?

When a browser receives an HTTP response, it needs to know whether the content inside is HTML, CSS, JavaScript, JSON, an image, a PDF, or another format. The `Content-Type` header provides the media type describing the representation sent by the server. Browsers and intermediaries can use this information to select a parser, renderer, charset handling, and download behavior.

If the server declares an incorrect `Content-Type` or omits it, the browser may have to guess the content type. MIME sniffing exists for compatibility with legacy websites, but it can cause data meant to be plain text or a downloadable file to be interpreted as active content. A user-uploaded file might contain HTML or SVG; if the server returns that file with an inappropriate content type and lets the browser display it inline, the content could run within an origin that has access to application data.

`Content-Type` is therefore part of the security boundary between data and code executable by the browser. It must work alongside upload validation, the `X-Content-Type-Options: nosniff` header, `Content-Disposition`, and a file storage/distribution strategy.

After this lesson, you can:

- Explain media types and the components of the `Content-Type` header.
- Distinguish request and response `Content-Type`.
- Describe MIME sniffing and the limits of `nosniff`.
- Choose an appropriate `Content-Type` for file downloads.
- Distinguish `Content-Type` from `Content-Disposition`.
- Handle filenames safely in download responses.
- Inspect uploaded files using multiple signals instead of trusting client-declared MIME types.
- Prevent HTML, SVG, or active content from being served from sensitive origins.
- Configure servers, reverse proxies, and object storage to return consistent metadata.
- Test actual behavior in DevTools.

## 2. Media types and Content-Type structure

A media type has the general form:

```http
Content-Type: type/subtype; parameter=value
```

Examples:

```http
Content-Type: text/html; charset=utf-8
Content-Type: application/json
Content-Type: image/png
Content-Type: application/pdf
Content-Type: application/octet-stream
```

| Component | Meaning | Example |
| --- | --- | --- |
| Type | High-level media type group. | `text`, `image`, `application`, `audio`. |
| Subtype | Specific format within the group. | `html`, `png`, `json`, `pdf`. |
| Parameter | Additional information for the representation. | `charset=utf-8`, `boundary=...`. |

Media types are registered and standardized in the MIME/IANA ecosystem. Type/subtype names are case-insensitive per media type rules, though consistent lowercase should be used for readability and comparison.

### 2.1 Common media types

| Content | Common media type |
| --- | --- |
| HTML | `text/html` |
| CSS | `text/css` |
| JavaScript | `text/javascript` |
| JSON | `application/json` |
| XML | `application/xml` or specialized media type |
| Plain text | `text/plain` |
| PNG | `image/png` |
| JPEG | `image/jpeg` |
| SVG | `image/svg+xml` |
| PDF | `application/pdf` |
| ZIP | `application/zip` |
| Unknown binary | `application/octet-stream` |

This list is not a substitute table for file identification. The same extension can be misused for different content; one format can also have multiple variants.

### 2.2 Structured syntax suffixes

Some media types use suffixes to describe general syntax:

- `application/problem+json` is a JSON format following Problem Details structure.
- `application/ld+json` is JSON-LD.
- `image/svg+xml` uses XML syntax.

Suffixes help software recognize syntax or format families, but they do not automatically prove data is safe. JSON can still contain untrusted data; SVG can contain active features and must be treated like web content.

## 3. Request and response Content-Type

`Content-Type` describes the representation in the current message body. It does not define what the client is permitted to send, nor does it confirm that the content is valid.

### 3.1 Request Content-Type

When a browser sends JSON:

```http
POST /api/orders HTTP/1.1
Content-Type: application/json

{"itemId":"item-123","quantity":2}
```

The server may use the header to choose a JSON parser. However, the client declares the header itself; an attacker can send a non-JSON body or deliberately cause the parser to process malicious data. The server must parse safely, limit size, and validate the schema.

When uploading files via multipart:

```http
POST /upload HTTP/1.1
Content-Type: multipart/form-data; boundary=----form-boundary
```

Each part may have its own `Content-Type` sent by the client. That header is untrusted metadata.

### 3.2 Response Content-Type

Server returning JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff

{"ok":true}
```

The browser or HTTP client uses the media type to choose how to handle the response. If the server returns JSON but declares `text/html`, the browser may interpret the response unexpectedly in certain contexts.

### 3.3 Do not use Content-Type instead of validation

A header does not prove the body matches the format. For example:

- A request declares `image/png` while the body is HTML.
- A file named `report.pdf` has ZIP or JavaScript content.
- A response declares `application/json` while the body is malformed or violates the schema.

The server must verify content with an appropriate parser/decoder, validate structure, and handle errors. Never decide upload permissions based solely on browser-sent MIME types.

## 4. What is MIME sniffing?

MIME sniffing is the process where a browser infers content type from response bytes, headers, and loading context. This mechanism appeared to support legacy servers that omitted or misdeclared `Content-Type`.

For instance, a server returns content with HTML markers while declaring `text/plain` or sending no `Content-Type`. Depending on context and browser algorithms, the browser might identify the content from bytes instead of trusting only the header.

MIME sniffing helps compatibility, but it creates risk if user-controlled data gets interpreted by the browser as HTML or active content.

### 4.1 Why does sniffing create risk?

Suppose an application lets users upload text files and stores them at:

```text
https://app.example.com/uploads/user-file
```

An attacker uploads HTML content while declaring the filename as `notes.txt`. If the server serves the file from the application origin and the browser interprets the content as HTML, scripts in the file can run on the same origin as the application. Consequences can include reading data accessible to the page or sending requests on behalf of the user.

Risk does not come only from extensions. Actual content, response `Content-Type`, how the browser opens the file, and the serving origin all play a role.

### 4.2 Sniffing depends on context

Browsers do not apply a single sniffing algorithm to every request. Handling can differ between:

- Navigating to a URL.
- Loading a resource via `script`.
- Loading a stylesheet.
- `fetch` or XHR.
- Displaying images, audio, or video.
- Downloading a file with `Content-Disposition: attachment`.

Do not infer navigation behavior solely from strict MIME checking rules for scripts/styles. Test the exact browser, request destination, and actual application headers.

## 5. X-Content-Type-Options: nosniff

The header:

```http
X-Content-Type-Options: nosniff
```

instructs the browser not to sniff MIME types in contexts where standards/browsers apply strict MIME checking. In particular, modern browsers block using responses with mismatched MIME types as scripts or stylesheets in their respective requests.

### 5.1 What does nosniff help with?

- Reduces the risk of text responses being interpreted as scripts/styles when loaded as those resources.
- Forces the server to declare accurate `Content-Type` for scripts and stylesheets.
- Mitigates certain classes of MIME confusion attacks.

### 5.2 What does nosniff NOT do?

- Does not validate uploaded file bytes.
- Does not turn malicious HTML or SVG into safe files.
- Does not replace `Content-Disposition: attachment`.
- Does not replace CSP, output encoding, or authorization.
- Does not guarantee every navigation is forced into a download.
- Does not stop XSS already running in a page.

Deploy `nosniff` as a default defense layer while still setting accurate `Content-Type` and explicitly deciding which files may be displayed inline.

## 6. Content-Type and Content-Disposition

These two headers answer two different questions:

| Header | Question |
| --- | --- |
| Content-Type | What format is the content? |
| Content-Disposition | Should the browser display the content inline or prompt to download it? |

Example:

```http
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
X-Content-Type-Options: nosniff
```

`Content-Type` describes PDF. `Content-Disposition: attachment` instructs the browser to handle the response as an attachment to download in supporting browsers.

### 6.1 inline and attachment

- `inline` allows the browser to display content if it supports that media type.
- `attachment` asks the browser to download the content instead of rendering inline.

Do not treat `application/octet-stream` as the only way to force a download. Use `Content-Disposition` to clearly express disposition.

### 6.2 application/octet-stream

`application/octet-stream` is a generic media type for binary data with no specific format or where you do not want to declare a detailed format. Browsers tend to download this type of content, though exact behavior depends on `Content-Disposition` and the browser.

Do not mechanically switch every response to `octet-stream`. Doing so can break legitimate previews, hinder clients, and fail to address the server storing malicious files. Choose types based on verified content and display policies.

## 7. Choosing Content-Type for downloads

When serving file downloads, the server should determine the media type from trusted metadata generated after upload/validation—not merely from the extension of a user-submitted filename.

Examples:

| Verified file | Content-Type | Suggested disposition |
| --- | --- | --- |
| PDF | `application/pdf` | `attachment` if preview is unnecessary |
| PNG | `image/png` | `attachment` for downloads; `inline` only when deemed safe |
| CSV | `text/csv; charset=utf-8` | Usually `attachment` |
| Plain text | `text/plain; charset=utf-8` | `attachment` if it is a user-uploaded document |
| ZIP | `application/zip` | `attachment` |
| Unknown format | `application/octet-stream` | `attachment` |
| User-uploaded HTML | Never serve inline from application origin | Download or serve from a separate origin per policy |

### 7.1 Do not let extensions decide alone

If a file is named `photo.png` but the bytes are not PNG, the server must not return `image/png` just because of the extension. Only after the server verifies the content is PNG can trusted metadata be used to build response headers.

### 7.2 Unidentified file formats

If a format cannot be recognized, you can return `application/octet-stream` with `Content-Disposition: attachment`. However, the application still needs policies on size, storage, malware scanning, and download permissions. An unknown MIME does not mean the file is harmless.

## 8. Filename in Content-Disposition

Simple example:

```http
Content-Disposition: attachment; filename="report.pdf"
```

`filename` is used by the browser as a filename hint. This value must never be treated as a server-trusted path.

### 8.1 filename and filename*

RFC 6266 defines the `filename` and `filename*` parameters. `filename` is broadly compatible with ASCII names; `filename*` supports RFC 5987 encoding, often useful for UTF-8 names:

```http
Content-Disposition: attachment;
 filename="report.pdf";
 filename*=UTF-8''b%C3%A1o-c%C3%A1o-th%C3%A1ng-11.pdf
```

When both are sent, browsers supporting `filename*` typically prioritize that value. Use standard framework libraries to generate `Content-Disposition` instead of concatenating strings.

### 8.2 Do not trust user-sent filenames

Filenames can contain:

- Directory separators like `/` or `\`.
- Control characters or CR/LF.
- Names confusingly mimicking other extensions.
- Excessively long names or hard-to-display Unicode.
- Bidi characters that reverse display direction.

Create a safe download name on the server: strip path components, control characters, and separators; limit length; choose the extension from the verified format; and encode the header using a trusted library.

### 8.3 Filenames are not storage locations

Never use a request filename as a filesystem path. Generate a random storage key or internal ID, and store the original filename as sanitized metadata. Upon download, check authorization and build `Content-Disposition` from the safe display name.

## 9. File uploads: client-declared Content-Type is untrusted

In multipart uploads, browsers usually send the filename and `Content-Type` of each part:

```http
Content-Disposition: form-data; name="file"; filename="avatar.png"
Content-Type: image/png

...file bytes...
```

An attacker can craft a request declaring any MIME type. Therefore:

- Do not trust `Content-Type` in multipart.
- Do not trust extensions.
- Do not trust filenames.
- Do not trust the `accept` attribute on file inputs; it only assists the file picker UI.
- Do not trust client-sent `Content-Length` as the sole resource limit.

The server must inspect bytes and process files in a dedicated pipeline.

## 10. File upload verification pipeline

A secure upload pipeline generally includes:

1. Authenticating the user and verifying upload permissions on the right resource.
2. Limiting size, file count, rate, and total quota.
3. Saving temporarily into an isolated area, never directly public.
4. Inspecting the filename and stripping path/control characters.
5. Identifying the format using magic bytes and an appropriate parser/decoder.
6. Parsing the entire structure per format; rejecting malformed or limit-exceeding files.
7. Scanning for malware or applying Content Disarm and Reconstruction (CDR) where appropriate.
8. Re-encoding images/media to a standard format if the use case allows.
9. Storing verified metadata and an internal storage key.
10. Publishing only after the pipeline finishes; serving via an authorized download handler.

### 10.1 Magic bytes are only one signal

Magic bytes are leading bytes or characteristic structures helping identify a format. For instance, PNG has a fixed signature; PDFs usually start with `%PDF-`.

However, checking the first few bytes does not prove a file is valid or safe. A file can be a polyglot, data can hide payloads elsewhere, or parsers can have vulnerabilities. Combine signatures with real parsing, resource limits, and structural validation.

### 10.2 Extension allowlists and MIME allowlists

Extension/MIME allowlists help narrow accepted file types, but content must still be inspected. For example, an avatar feature might accept only PNG/JPEG/WebP that decode cleanly; disallow SVG unless required and backed by a safe processing pipeline.

### 10.3 Parser and archive limits

Compressed files can expand to many times their uploaded size. PDFs, images, and media can exploit parser bugs or exhaust CPU/memory.

Set limits on:

- Upload size and decompressed size.
- Number of entries in an archive.
- Directory depth and compression ratio.
- Parse time, pixel count, and image dimensions.
- Memory and CPU of processing workers.
- Accepted nested file types.

Never extract archives directly into a public directory or to unnormalized entry paths.

## 11. Serving user-uploaded files

Separate file storage from the application's web root or static asset directory. Use random storage keys and a download route that checks permissions.

For untrusted files:

- Prefer `Content-Disposition: attachment`.
- Set a verified `Content-Type`; if unknown, use `application/octet-stream`.
- Add `X-Content-Type-Options: nosniff`.
- Avoid serving user-uploaded HTML/SVG inline from an origin holding application sessions.
- Consider serving untrusted content from a separate registrable domain/site without shared application cookies.
- Use appropriate CSP/sandboxing if the product provides preview functionality.

### 11.1 Separate origin for untrusted content

If the product needs HTML or SVG previews, consider a separate origin without the main application's cookies/session. Do not simply use a subdomain with a broad cookie `Domain`; host-only cookies and site boundaries must be clearly designed.

A separate origin reduces privileges uploaded content can reach, though sandboxing, CSP, authorization, and download policies are still required. Active content does not become safe merely by residing on a different subdomain if cookies or trust relationships are shared.

### 11.2 Image previews

For raster images, the server can decode and re-encode to strip metadata or anomalous structures, then serve a supported format. SVG is XML capable of containing active content; do not handle it like PNG/JPEG. If SVG is unnecessary, exclude it from the allowlist or rasterize it through a specialized pipeline.

## 12. Secure download example with Express

Illustrative example using metadata verified by the upload pipeline. The `content-disposition` library handles filename encoding and quoting:

```javascript
import contentDisposition from "content-disposition";

app.get("/files/:fileId/download", requireUser, async (req, res, next) => {
  try {
    const file = await findFileById(req.params.fileId);

    if (!file || !canReadFile(req.user, file)) {
      return res.sendStatus(404);
    }

    const allowedTypes = new Set([
      "application/pdf",
      "image/png",
      "image/jpeg",
      "text/csv; charset=utf-8",
      "application/zip"
    ]);

    const mediaType = allowedTypes.has(file.verifiedContentType)
      ? file.verifiedContentType
      : "application/octet-stream";

    res.setHeader("Content-Type", mediaType);
    res.setHeader("X-Content-Type-Options", "nosniff");
    res.setHeader(
      "Content-Disposition",
      contentDisposition(file.safeDownloadName, { type: "attachment" })
    );
    res.setHeader("Cache-Control", "private, no-store");

    const stream = await openPrivateStorageStream(file.storageKey);
    stream.on("error", next);
    stream.pipe(res);
  } catch (error) {
    next(error);
  }
});
```

`findFileById`, `canReadFile`, and `openPrivateStorageStream` represent the application's data layer. They must use internal IDs, check permissions server-side, and never build paths from user input.

### 12.1 Do not let users choose response Content-Type

Do not accept queries like `?contentType=text/html` and reflect them directly into the response. `Content-Type` must come from verified metadata and server policy.

### 12.2 Handling stream errors

If a storage stream fails after the response has sent headers/body, you cannot change the status code to a normal JSON response. Log the error with a request ID, avoid logging URLs containing secrets or storage credentials, close the stream properly, and let middleware handle it according to response state.

## 13. Nginx and reverse proxy configuration

You can add `nosniff` by default at the web server layer:

```nginx
add_header X-Content-Type-Options "nosniff" always;
```

`always` ensures the header is added even on many error responses. Check inheritance configuration and `location` blocks to make sure the header is not dropped on a specific route.

### 13.1 default_type does not replace accurate metadata

Nginx has `default_type` for responses whose type it cannot determine from mappings. The default value is typically `application/octet-stream`. This is useful as a fallback, but it does not replace setting accurate types for HTML, CSS, JavaScript, JSON, and verified downloads.

### 13.2 Inspecting MIME mappings

Static servers typically infer media types from extensions via file mappings. If a file has a wrong extension or users can control extensions, mappings can produce response `Content-Type` headers that do not match the bytes. For uploaded files, use a download handler backed by verified metadata instead of public static mappings.

### 13.3 Preventing overwritten headers

Inspect the final response after CDNs/proxies. Upstream may return one `Content-Type`, a proxy may alter or strip it, and a CDN may serve stale metadata. Test the response the browser actually receives, not just configuration at a single layer.

## 14. Object storage and CDNs

Object storage typically stores `Content-Type` and `Content-Disposition` metadata with the object. On upload, metadata might be copied from the client request if the backend does not enforce control. On download, a CDN may replay that metadata.

Safe workflow:

- The backend receives the file and verifies its format.
- The backend sets `Content-Type` metadata based on verification results.
- Set `Content-Disposition: attachment` for untrusted files.
- Set `nosniff` at supporting response layers.
- Restrict object read/write permissions and signed URL lifetimes.
- Inspect cache keys and response header overrides on the CDN.

### 14.1 Upload metadata must not be trusted by default

An object can be uploaded with `text/html` metadata even though its bytes are a different file, or vice versa. If a public/static bucket serves it directly, the browser can receive that metadata without going through the application's download handler.

Never let clients pick `Content-Type` metadata when uploading to a public bucket. The backend must verify, write fresh metadata, and publish the object only after processing.

### 14.2 Caching and metadata updates

When modifying an object's `Content-Type` or `Content-Disposition`, stale CDN caches may continue returning previous headers. Invalidate caches or version objects properly, and confirm the new response at the edge.

## 15. Charsets and text content

For text, charset describes how to decode bytes into characters. Examples:

```http
Content-Type: text/html; charset=utf-8
Content-Type: text/plain; charset=utf-8
Content-Type: text/csv; charset=utf-8
```

UTF-8 is the common choice for modern web content. The server must ensure bytes are actually encoded in the declared charset. Declaring UTF-8 while sending bytes in another encoding can cause rendering glitches or parser disagreements.

### 15.1 Do not arbitrarily attach charset to binary

PNG, JPEG, PDF, and ZIP are binary formats; do not append `charset=utf-8` to their media types. Charset is meaningful for text-based representations.

### 15.2 CSV and spreadsheet formulas

`Content-Type: text/csv` only describes the interchange format. It does not stop spreadsheets from interpreting cells starting with `=`, `+`, `-`, or `@` as formulas when a user opens the file. When exporting untrusted data for spreadsheets, handle CSV/formula injection separately; `Content-Type` does not solve this issue.

## 16. JSON APIs and accurate MIME types

JSON responses should use:

```http
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
```

Never return JSON as `text/html` to leverage browser rendering. Do not serve sensitive JSON data as HTML or JSONP merely to support legacy clients.

### 16.1 JSON is not HTML

An API returning JSON should be consumed via `fetch`/HTTP clients and parsed as JSON. If JSON content includes user-controlled strings, the frontend must still encode them when rendering into HTML/DOM. An accurate media type does not stop DOM XSS caused by unsafe client insertion.

### 16.2 Do not treat Content-Type as CORS or authorization

Declaring `application/json` neither permits nor forbids another origin from reading the response. CORS and authorization are separate layers. APIs must validate credentials and permissions; browsers enforce CORS on cross-origin response sharing.

## 17. Files requiring caution when previewed inline

| Format | Characteristics | Recommendation |
| --- | --- | --- |
| HTML | Active content, scripts, and forms. | Do not serve inline from main origin if user-uploaded. |
| SVG | XML capable of containing scripts/links and active content depending on context. | Do not treat as a raster image; sanitize/rasterize or isolate origin. |
| XML | Implementation-dependent parsers and features; may support external entities in server parsers. | Use safe parsers, disable external entities when unneeded. |
| PDF | Browsers have built-in viewers and active features depending on the viewer. | Use `attachment` or preview in an appropriate sandbox/origin. |
| JavaScript | Can be executed by the browser as a script. | Never serve uploaded files under script MIME from application origin. |
| CSS | Can load resources and affect the page if applied as a stylesheet. | Do not allow uploading CSS for use in trusted pages. |
| Archive | May contain path traversal or archive bombs on extraction. | Inspect entries, sizes, paths, and quotas before extraction. |
| HTML disguised as image | Headers/extensions mismatch bytes. | Verify bytes and never serve inline based on extension. |

## 18. Testing Content-Type in DevTools

Open DevTools → Network and select the download/upload request:

1. Confirm the response URL and status.
2. Inspect Response Headers: `Content-Type`, `Content-Disposition`, and `X-Content-Type-Options`.
3. Inspect the multipart request's `Content-Type` and remember that value is client-declared.
4. View Preview/Response to see which bytes the browser is receiving.
5. Verify whether responses behind CDNs/proxies keep the right headers.
6. Test valid files, mismatched-extension files, and unrecognized files.
7. Open the file URL directly and compare navigation with an `attachment` download.
8. Test target browsers to confirm actual download/preview behavior.

### 18.1 Test matrix

| Case | Bytes | Response header | Disposition | Expected result |
| --- | --- | --- | --- | --- |
| T1 | Valid PDF | `application/pdf` + nosniff | attachment | Browser downloads PDF. |
| T2 | Valid PNG | `image/png` + nosniff | attachment | Browser downloads PNG. |
| T3 | Uploaded HTML | `application/octet-stream` + nosniff | attachment | Browser downloads file, does not render HTML on app origin. |
| T4 | Uploaded HTML | `text/html` | inline | Never use this configuration for untrusted content; verify risk in isolated lab. |
| T5 | Non-PNG bytes | `image/png` metadata | inline | Pipeline must reject or fix metadata before publishing. |
| T6 | Unknown file | `application/octet-stream` + nosniff | attachment | Downloaded as binary. |
| T7 | HTML file declared `text/plain` | `text/plain` + nosniff | inline | Do not assume safety; test navigation/sniffing on target browsers. |
| T8 | Script bytes | `text/plain` | script request | Modern browsers must apply strict MIME checking for scripts and block mismatch. |

### 18.2 Observing Console

When a script or stylesheet has an improper MIME type, the browser may emit a strict MIME type checking message. Record the browser/version, request destination, and response headers. Do not conclude from a single console message that all navigation/file downloads are similarly protected.

## 19. Lab: Content-Type and nosniff

Run the lab locally with dummy content. Do not use production websites or real user files.

### 19.1 Creating a test HTTP server

Create `server.mjs`:

```javascript
import http from "node:http";

const server = http.createServer((req, res) => {
  if (req.url === "/wrong-type") {
    res.writeHead(200, {
      "Content-Type": "text/plain"
    });
    res.end("<h1>HTML bytes with a text/plain label</h1>");
    return;
  }

  if (req.url === "/download") {
    res.writeHead(200, {
      "Content-Type": "application/octet-stream",
      "Content-Disposition": "attachment; filename=\"demo.txt\"",
      "X-Content-Type-Options": "nosniff"
    });
    res.end("Demo download content");
    return;
  }

  if (req.url === "/json") {
    res.writeHead(200, {
      "Content-Type": "application/json; charset=utf-8",
      "X-Content-Type-Options": "nosniff"
    });
    res.end(JSON.stringify({ ok: true }));
    return;
  }

  res.writeHead(404, {
    "Content-Type": "text/plain; charset=utf-8",
    "X-Content-Type-Options": "nosniff"
  });
  res.end("Not found");
});

server.listen(8080, "127.0.0.1", () => {
  console.log("Open http://127.0.0.1:8080");
});
```

Run:

```bash
node server.mjs
```

### 19.2 Observing responses

Open:

- `http://127.0.0.1:8080/wrong-type`
- `http://127.0.0.1:8080/download`
- `http://127.0.0.1:8080/json`

Compare `Content-Type`, `Content-Disposition`, and browser behavior. The outcome of `/wrong-type` may depend on MIME sniffing and navigation context; do not use it as a defense mechanism.

### 19.3 Testing strict MIME checking for scripts

In a separate lab HTML page, create a script request pointing to an endpoint returning JavaScript bytes while declaring `text/plain` with `nosniff`. Observe the browser blocking the script due to MIME mismatch. Then switch the response to `text/javascript` and compare.

No malicious payload is needed in the lab; a harmless single line of JavaScript is enough to observe strict MIME checking.

## 20. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Trusting client-sent upload `Content-Type` | File bytes may not match declared type. | Detect via signatures and parse/validate content. |
| Checking only extensions | HTML files can carry `.png` or `.txt` names. | Combine extension allowlist, signatures, and parsers. |
| Serving uploads from main origin | Active content can execute with app privileges. | `attachment` or separate origin for untrusted content. |
| Omitting `nosniff` | Increases chance browser sniffs MIME in certain contexts. | Add `X-Content-Type-Options: nosniff`. |
| Thinking `nosniff` forces all files to download | Navigation is not turned into attachment by this header alone. | Use `Content-Disposition: attachment`. |
| Using `octet-stream` for every response | Clients lose accurate MIME metadata and behavior becomes unpredictable. | Use verified media type, fall back when unknown. |
| Concatenating filenames into headers | CR/LF, paths, and encoding can cause errors/header injection. | Use `Content-Disposition` library and safe filenames. |
| Letting clients set object storage metadata | CDN may serve wrong `Content-Type`. | Backend verifies and sets metadata before publishing. |
| Previewing SVG like raster images | SVG can contain active content. | Sanitize/rasterize or isolate origin. |
| Testing only local upstream | CDN/proxy may overwrite headers. | Inspect final response received by the browser. |

## 21. Content-Type security checklist

- [ ] Responses carry accurate `Content-Type` matching verified bytes/metadata.
- [ ] Text responses include an appropriate charset, usually UTF-8.
- [ ] Binary files do not have inappropriate text charsets attached.
- [ ] Responses include `X-Content-Type-Options: nosniff`.
- [ ] Untrusted files use `Content-Disposition: attachment` per policy.
- [ ] Filenames are sanitized and encoded using standard libraries.
- [ ] `Content-Type` in multipart uploads is treated as untrusted input.
- [ ] Extensions, magic bytes, and parser validation are combined.
- [ ] Uploads are stored in isolation until scanning/validation finishes.
- [ ] Archive, image, and document parsers enforce resource limits.
- [ ] User-uploaded HTML/SVG is never served inline from the main application origin.
- [ ] Object storage metadata and CDN response headers have been verified.
- [ ] Authorization is checked prior to downloading.
- [ ] Cache policies match sensitive files.
- [ ] DevTools verified headers on the final response.
- [ ] MIME mismatches, `nosniff`, and `attachment` tested on target browsers.

## 22. Self-check questions

1. What does `Content-Type` describe in an HTTP message?
2. Can browser-sent request `Content-Type` be trusted?
3. Why does MIME sniffing exist and what risks does it introduce?
4. Which contexts does `X-Content-Type-Options: nosniff` protect?
5. Why does `nosniff` not replace `Content-Disposition: attachment`?
6. How does `Content-Type` differ from `Content-Disposition`?
7. Why does `application/octet-stream` not by itself prove a file is safe?
8. Why are extensions and magic bytes alone insufficient to validate a file?
9. Why should uploaded HTML/SVG not be served inline from the application origin?
10. What purpose does `filename*` serve?
11. What issues can Nginx `$uri`/MIME mapping cause with uploaded files?
12. Which headers should be checked in DevTools when investigating download issues?

## 23. Summary

`Content-Type` describes the media type of a representation so browsers and clients choose how to interpret its content. When the server omits or misdeclares it, MIME sniffing can create behavior different from the application's intent. `X-Content-Type-Options: nosniff` helps browsers apply strict MIME checking in contexts such as scripts and stylesheets, but it does not validate uploaded files and does not force all navigations to download.

When downloading files, use a `Content-Type` based on verified formats, `Content-Disposition: attachment` for untrusted content, and safely generated filenames. When uploading, never trust client-sent MIME types, extensions, or filenames; inspect signatures, parse structures, limit resources, scan, and store in isolation before publishing. HTML/SVG and active content should be isolated from the application origin or previewed only through a safe pipeline.

Verify the final response in the browser because proxies, CDNs, and object storage can alter metadata. `Content-Type`, `nosniff`, `Content-Disposition`, upload validation, authorization, and origin isolation work together to preserve the boundary between downloadable data and content the browser can execute.
