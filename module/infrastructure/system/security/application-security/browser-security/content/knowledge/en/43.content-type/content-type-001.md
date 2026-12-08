# MIME type

## Lesson Objectives

After this lesson, you can:

- Explain how a MIME type (media type) describes the format of an HTTP representation.
- Read the `type/subtype` structure and parameters such as `charset` or `boundary`.
- Distinguish `Content-Type`, `Accept`, `Content-Encoding`, and file extensions.
- Understand why browsers may perform MIME sniffing and how `X-Content-Type-Options: nosniff` restricts some of those behaviors.
- Identify risks of MIME confusion, polyglot files, active HTML/SVG, and uploads with forged `Content-Type` headers.
- Serve JSON, HTML, scripts, images, and downloadable files with appropriate MIME types and security headers.
- Test actual MIME types using DevTools and inspect both headers and byte contents.

## 1. What is a MIME type?

A MIME type, now standardly referred to as a media type, describes the data format of a representation. In HTTP, the server typically sends the media type via the `Content-Type` response header to tell the client whether the body content is HTML, JSON, an image, JavaScript, PDF, or another type of data.

Example:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html>
<html lang="en">
  <title>Home</title>
</html>
```

The browser uses the media type together with the usage context to choose how to process the representation: parse HTML, decode an image, execute a script, display a PDF, or download binary data. MIME types are therefore part of the security boundary between data and content that the browser can interpret or execute.

If a server sends the wrong content type, the browser may render the data unexpectedly or, in certain contexts, identify the content by inspecting its bytes (MIME sniffing). Attackers can exploit inconsistencies between file extensions, headers, and actual contents to turn a file intended as passive data into active content such as HTML or script.

## 2. Media type structure

A media type has the basic structure:

```text
type/subtype; parameter=value
```

Where:

- `type` is the general category, for example `text`, `image`, `audio`, `video`, `application`, or `font`.
- `subtype` specifies the exact format, for example `html`, `plain`, `jpeg`, `png`, `json`, `pdf`, or `zip`.
- `parameter` provides additional information about the representation, for example `charset=utf-8` or `boundary=...`.

Example:

```http
Content-Type: text/plain; charset=utf-8
Content-Type: application/json
Content-Type: multipart/form-data; boundary=----browser-form-boundary
Content-Type: image/svg+xml
```

Type names, subtype names, and parameter names are case-insensitive according to media type rules. How parameter values are interpreted depends on each parameter; do not assume all values are case-insensitive. In practice, use consistent lowercase notation for type, subtype, and parameter names. Parameter values may need to be quoted if they contain special characters or spaces according to HTTP syntax.

### 2.1. Common MIME types

| Content | Common media type | Security notes |
| --- | --- | --- |
| HTML | `text/html` | Browser parses it into a document; do not serve untrusted content under the application origin. |
| Plain text | `text/plain` | Suitable for logs or text content; must still be encoded when inserted into application HTML. |
| CSS | `text/css` | Use the correct type for stylesheets; `nosniff` matters for style destination requests. |
| JavaScript | `text/javascript` | Only allow trusted script sources; a correct MIME type does not prove the script is safe. |
| JSON | `application/json` | Use for JSON APIs; do not return private JSON under `text/html`. |
| XML | `application/xml` | XML parsers must be configured securely to avoid external entities if the library permits them. |
| JPEG | `image/jpeg` | The header does not prove the bytes are a valid JPEG image. |
| PNG | `image/png` | Validate image content on the server when receiving untrusted files. |
| SVG | `image/svg+xml` | SVG is an XML format capable of containing active content; treat it as risky content. |
| PDF | `application/pdf` | Can contain active/interactive behavior; consider attachment disposition or an isolated viewer. |
| ZIP | `application/zip` | Extraction must limit size, entries, depth, and paths. |
| Generic binary | `application/octet-stream` | Indicates binary data; does not guarantee the file is safe or that the browser cannot open it. |
| WebAssembly | `application/wasm` | Use the correct type when loading WebAssembly modules. |

This list is not exhaustive. When choosing a type for a specific format, consult the media type registry and the format's specification. Do not invent arbitrary subtypes if a registered and widely supported type already exists.

### 2.2. Charset

Some text-based media types can specify a character encoding:

```http
Content-Type: text/html; charset=utf-8
Content-Type: text/css; charset=utf-8
Content-Type: text/plain; charset=utf-8
```

UTF-8 is the right choice for most modern web content. For HTML, declaring the charset in the HTTP header helps the browser know how to decode early; a `<meta charset="utf-8">` tag can be included as a supplement in the document.

JSON exchanged between modern systems is encoded in UTF-8. `application/json` typically does not need a `charset` parameter; do not use a different charset to create an expectation that the browser will decode JSON in a custom way.

Charset is not a secret encryption mechanism. It only defines how bytes are interpreted into characters. Choosing the wrong charset can cause rendering bugs, parser errors, or discrepancies during content inspection.

### 2.3. Structured syntax suffix

Some subtypes use suffixes such as `+json` or `+xml` to indicate the underlying syntax. For example:

```http
Content-Type: application/problem+json
Content-Type: application/ld+json
Content-Type: image/svg+xml
```

`application/problem+json` is a JSON format with its own defined structure; `application/ld+json` is commonly used for JSON-LD. The suffix helps clients recognize the underlying syntax, but does not mean all subtypes share the same business semantics or trust level.

## 3. Distinguishing Content-Type, Accept, and Content-Encoding

These three headers relate to data representation, but each serves a different role:

| Header | Typical direction | Meaning |
| --- | --- | --- |
| `Content-Type` | Request or response | Media type of the body being sent. |
| `Accept` | Request | Media types the client can process or prefers to receive. |
| `Content-Encoding` | Request or response | Content coding applied to the representation, such as `gzip` or `br`. |

Example browser request:

```http
GET /api/profile HTTP/1.1
Host: app.example.com
Accept: application/json
Accept-Encoding: gzip, br
```

Server response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: br
Vary: Accept-Encoding

{"displayName":"Lan"}
```

`Content-Type` describes the data after decoding the content encoding; `Content-Encoding` indicates how to decode the representation. Do not set `Content-Type: gzip` simply because the body is compressed with gzip. The media type can still be `application/json` while `Content-Encoding: gzip`.

If a response varies by `Accept`, the server may need `Vary: Accept` so caches distinguish representations. If a response varies by `Accept-Encoding`, `Vary: Accept-Encoding` is required. Cache keys must reflect the headers that actually affect the content.

## 4. Content-Type in requests

### 4.1. JSON requests

When sending JSON with Fetch, declare `Content-Type: application/json`:

```js
const response = await fetch("/api/profile", {
  method: "PATCH",
  credentials: "same-origin",
  headers: {
    "Content-Type": "application/json",
    "Accept": "application/json"
  },
  body: JSON.stringify({ displayName: "Lan" })
});
```

The server must check the media type before parsing the body and enforce body size limits. Do not check only the header: a client can declare JSON while sending non-JSON bytes. The parser must handle syntax errors, and schema validation must check structure, data types, allowed fields, and length limits.

### 4.2. Form URL encoded

Traditional forms can send data as `application/x-www-form-urlencoded`:

```http
POST /login HTTP/1.1
Content-Type: application/x-www-form-urlencoded

username=lan&password=example
```

The server must protect the login endpoint with HTTPS, rate limiting, and appropriate authentication controls. `Content-Type` only describes how the form body is encoded; it does not prove that the request came from a legitimate UI or an authorized user.

### 4.3. Multipart form data

File uploads via HTML forms or Fetch commonly use `multipart/form-data` with a boundary separating parts:

```http
POST /api/upload HTTP/1.1
Content-Type: multipart/form-data; boundary=----form-boundary

------form-boundary
Content-Disposition: form-data; name="description"

Profile picture
------form-boundary
Content-Disposition: form-data; name="file"; filename="avatar.png"
Content-Type: image/png

...file bytes...
------form-boundary--
```

When using `FormData` with Fetch, do not manually set the `Content-Type` header because the browser must generate the boundary itself and include the exact value in the header:

```js
const form = new FormData();
form.append("description", "Profile picture");
form.append("file", fileInput.files[0]);

await fetch("/api/upload", {
  method: "POST",
  body: form,
  credentials: "same-origin"
});
```

The media type on each part, the filename, and the file extension sent by the client are all untrusted data. The server must never treat `Content-Type: image/png` inside a multipart request as proof that the file is actually a PNG.

## 5. Browser MIME sniffing

MIME sniffing is the process by which the browser inspects a portion of a response's bytes to guess its format when headers are missing, ambiguous, or in contexts where sniffing algorithms apply. Historically, this behavior existed for compatibility with legacy websites where servers frequently sent inaccurate MIME types.

A security issue arises when the server thinks the content is text or an image, but the browser identifies it as HTML or an executable format. For example, a user uploads a file containing HTML, and the server stores it with a `.txt` extension and returns an inaccurate header. If the browser sniffs it or processes it in another context, the content may be interpreted dangerously.

MIME sniffing is not the same as the browser simply looking at the file extension. The browser may inspect headers, leading bytes, the request destination, and resource-specific rules. Algorithms differ across document navigation, scripts, stylesheets, images, and other contexts.

### 5.1. MIME confusion

MIME confusion occurs when components disagree about the actual format:

```text
Filename:       avatar.png
Upload header:  Content-Type: image/png
Actual bytes:   HTML content
Server header:  Content-Type: text/plain
Browser:        may process differently depending on context and sniffing rules
```

Attackers can exploit this discrepancy to introduce active content where the application assumes passive data. The risk increases if the file is served from an origin that has cookies or access to the application's APIs.

### 5.2. Polyglot files

A polyglot file is a file that can be validly interpreted as multiple different formats or by multiple parsers. For example, a sequence of bytes might satisfy structural rules of an image while simultaneously containing content that another parser interprets differently. Checking only the leading magic bytes is not sufficient to prove the entire file is safe.

For uploaded files, multi-layered validation is required: business-allowed file types, actual signature/format, full parsing via an appropriate library, size, structure, and content. If possible, decode and re-encode images into a standard format to strip metadata or anomalous structures; however, this operation also requires up-to-date libraries and resource limits.

## 6. X-Content-Type-Options: nosniff

The server can send:

```http
X-Content-Type-Options: nosniff
```

This header instructs the browser to restrict MIME sniffing in standardized contexts. In particular, Fetch requires blocking certain `script` or `style` destination requests if the response MIME type is inappropriate. This helps prevent a text/HTML response from being used as a script or stylesheet merely through sniffing.

`nosniff` is a useful defense layer, but it does not mean the browser will never inspect content or that every document navigation will be blocked if the type is wrong. Exact behavior depends on the destination and the browser. Therefore:

- Return the correct `Content-Type` for every response.
- Send `X-Content-Type-Options: nosniff` as a default header for web content.
- Do not rely on `nosniff` to turn malicious HTML/SVG into harmless files.
- Do not serve untrusted files under the main origin just because `nosniff` has been added.
- Combine with CSP, sandboxing, `Content-Disposition: attachment`, and a separate origin where appropriate.

Example response for JavaScript:

```http
HTTP/1.1 200 OK
Content-Type: text/javascript; charset=utf-8
X-Content-Type-Options: nosniff

console.log("Application loaded.");
```

If the server returns JavaScript under `text/plain`, the browser may block it when loaded with a script destination under `nosniff`. Fixing the MIME type properly is the right solution; never remove `nosniff` just to mask a configuration error.

## 7. MIME types and XSS risks

MIME types do not create XSS on their own, but misconfiguration can cause untrusted content to be interpreted by the browser as HTML or script. Cases requiring special attention include:

- The server returns user-controlled content under `text/html`.
- Uploaded HTML/SVG files are opened inline on an origin that has an application session.
- An API returns JSON but declares `text/html`, causing the browser or downstream systems to handle it in the wrong context.
- An endpoint reflects user data in a response with an executable MIME type.
- A CDN or proxy alters `Content-Type` compared to the origin.

### 7.1. JSON APIs

APIs returning JSON should use:

```http
Content-Type: application/json
X-Content-Type-Options: nosniff
Cache-Control: no-store
```

Do not return JSON under `text/html` just to make the browser display it nicely. If JSON needs to be viewed in a browser, use a viewer or a dedicated developer page with proper output encoding.

When JavaScript reads JSON with Fetch, parse it via `response.json()` after checking the status and handling errors. Do not concatenate raw JSON strings directly into `innerHTML`. Valid JSON can still contain HTML strings or malicious content if the application renders it in the wrong context.

### 7.2. User-uploaded HTML and SVG

HTML and SVG can contain scripts, event handlers, external links, or active content depending on how the browser renders them. If downloading is needed, use `Content-Disposition: attachment` and consider a separate origin. If previewing is needed, use a sandbox or isolated renderer, an appropriate CSP, and format-specific sanitization.

Do not rely on a `.txt` or `.png` extension or a client-sent `image/png` header to conclude that a file cannot execute. The browser may process the file based on response headers, actual content, and how it is opened.

## 8. Upload validation: do not trust client-supplied MIME types

In a multipart upload, browsers typically send the file's `Content-Type` based on the OS, file extension, or available metadata. Users can modify the request using DevTools or HTTP tools. Therefore, this value is only a hint.

An upload pipeline should include the following steps:

1. Authenticate the sender and authorize the upload action for the target resource/tenant.
2. Limit request bytes, file count, individual file size, and total size.
3. Allowlist only the file types the business actually needs; reject unsupported types.
4. Check the normalized file extension, but do not use it as the sole criterion.
5. Verify magic bytes/file signatures and parse the content with an appropriate library.
6. For images, decode and re-encode when appropriate; strip unnecessary metadata.
7. Scan for malware or apply content disarm and reconstruction (CDR) for required file types.
8. Store in a quarantine or under a server-generated storage key; never use the client filename as a path.
9. Publish only after validation completes; serve from a separate origin or as an attachment.
10. Record verified metadata and the server-determined MIME type.

### 8.1. Why magic byte checks are still not enough

Magic bytes help identify formats, but they do not verify the entire file structure, guarantee parser safety, or detect every polyglot file. Some formats have multiple variants or lack fixed signatures. Therefore, combine signature checks with dedicated parsers, resource limits, and content validation.

Do not write custom parsers for complex formats just to determine MIME types. Use maintained, security-patched libraries and run them inside isolated workers with CPU, RAM, execution time, and size limits.

### 8.2. Filenames do not determine media types

Extensions are useful for UX and hinting which application should open a file, but they are not proof of format. `report.pdf` can contain HTML bytes; `avatar.jpg` might not be a JPEG. The server should store a random storage key and verified MIME type metadata separately. The download filename can be sanitized independently of the storage key.

## 9. Serving downloads with safe MIME types

When serving files, the server must decide whether the browser should render inline or download. Example for an untrusted binary file:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="upload.bin"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
```

`application/octet-stream` is the generic type for binary data and is commonly used with `attachment`. However, it does not guarantee that the browser or OS will not open the file once the user explicitly chooses to do so. Nor does `nosniff` replace scanning, sandboxing, or origin separation.

For verified files meant to be displayed inline, use the accurate media type, such as `image/png` for PNG. For untrusted HTML/SVG, avoid inline serving on the primary origin. If the product requires previews, use a separate origin that does not share cookies, a sandboxed iframe, and a strict CSP.

### 9.1. Express examples

Example serving a JSON API:

```js
app.get("/api/profile", authenticateSession, (req, res) => {
  res.set({
    "Content-Type": "application/json; charset=utf-8",
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-store"
  });

  res.json({ displayName: req.user.displayName });
});
```

Example downloading an untrusted file:

```js
app.get("/files/:id/download", authenticateSession, async (req, res) => {
  const file = await fileRepository.findAuthorized(req.user, req.params.id);
  if (!file) return res.sendStatus(404);

  res.set({
    "Content-Type": "application/octet-stream",
    "Content-Disposition": makeSafeAttachmentHeader(file.downloadName),
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "private, no-store"
  });

  objectStorage.createReadStream(file.storageKey).pipe(res);
});
```

These are illustrative examples; `authenticateSession`, `findAuthorized`, `makeSafeAttachmentHeader`, and `objectStorage` must be implemented securely. You must handle stream errors, client aborts, file size limits, and tenant/resource permissions. Never concatenate an unvalidated filename directly into `Content-Disposition`.

## 10. Blob, File, and Data URLs in the browser

JavaScript can create a Blob with a `type`:

```js
const blob = new Blob(["hello"], {
  type: "text/plain"
});
```

The `blob.type` property is metadata supplied by code; the browser does not necessarily verify whether the bytes are actually text/plain. Similarly, `File.type` may be empty or guessed from the file extension in some environments. Do not use these properties as proof that an uploaded file is safe.

Data URLs can embed a media type directly:

```text
data:text/plain;charset=utf-8,Hello
data:image/png;base64,iVBORw0KGgo...
```

Data URLs constructed by an application from untrusted content must be evaluated by media type and context. Do not pass untrusted HTML or SVG into an `iframe`, `object`, `embed`, or navigation just because the URL starts with `data:`. CSP can restrict certain schemes in their corresponding directives; configure them as needed rather than broadly allowing `data:` in `script-src` or `object-src`.

When creating an Object URL from a Blob, revoke the URL when it is no longer needed to free resources. Revoking does not modify or verify the Blob's content.

## 11. MIME types, CORS, and cross-origin policies

CORS is not a MIME type verification mechanism. CORS determines which origins' JavaScript is allowed to read cross-origin responses. MIME types describe data and can affect how the browser handles responses according to destination.

Example of a cross-origin Fetch:

```js
const response = await fetch("https://api.example.net/data", {
  mode: "cors",
  headers: { Accept: "application/json" }
});

const data = await response.json();
```

The API must return appropriate CORS headers and `Content-Type: application/json`. If the API returns an HTML error page while the client attempts to parse JSON, `response.json()` will throw an error; the client should not guess or render that HTML as trusted content.

With `mode: "no-cors"`, JavaScript receives an opaque response and cannot read the status, headers, or body normally. Do not use `no-cors` as a way to bypass CORS or inspect MIME types. If the browser loads cross-origin scripts or styles, MIME rules and `nosniff` can still affect response usage by destination.

A response with `Access-Control-Allow-Origin: *` does not become safe merely by having the right MIME type. Conversely, `Content-Type: application/json` does not automatically grant cross-origin read permissions. Configure CORS, MIME types, CSP, and authorization as independent layers.

## 12. Testing MIME types with DevTools

Create lab endpoints that return dummy content containing no malicious code or sensitive data. Cover correct, wrong, and missing header cases.

| Scenario | How to test | Expected result |
| --- | --- | --- |
| HTML correct type | Return HTML with `Content-Type: text/html; charset=utf-8`. | Browser parses it into a document as expected. |
| JSON correct type | Return JSON with `application/json`. | Fetch `response.json()` parses successfully. |
| JSON wrong type | Return the same JSON body under `text/html`. | Client should not rely on the wrong type; parsers and browsers may handle it differently by context. |
| Script wrong MIME with nosniff | Return a script body under `text/plain` with `X-Content-Type-Options: nosniff`. | Browser blocks using the response in a script destination per nosniff rules. |
| Stylesheet wrong MIME with nosniff | Return CSS under an inappropriate type. | Browser blocks the stylesheet per applicable nosniff rules. |
| Upload forged Content-Type | Send a text file with part header `image/png`. | Server detects the mismatch via content/parser checks and does not trust client headers. |
| Extension/byte mismatch | Name a file `.jpg` while its content is a text fixture. | Server determines type from content/validation and stores verified metadata. |
| SVG upload | Upload an SVG fixture containing untrusted content. | File is not served inline on the application origin; preview uses a sandbox or separate origin. |
| Multipart boundary | Upload with `FormData` without manually setting Content-Type. | Browser auto-generates the right boundary; server parses all parts properly. |
| CDN modifying headers | Compare origin response and CDN response. | `Content-Type` and `nosniff` remain consistent; no unexpected edge override rules. |

### 12.1. Observing the Network panel

In DevTools:

1. Select a request and inspect `Content-Type`, `Content-Encoding`, `Content-Disposition`, and `X-Content-Type-Options` in response headers.
2. Check the request's `Accept` header to see which representation the client expects.
3. Inspect Preview/Response to compare the content against the declared media type.
4. For uploads, inspect the request payload and the `Content-Type` of each multipart part.
5. Watch the Console for MIME mismatch errors or script/style blocking messages due to `nosniff`.
6. Compare headers at the origin and at the CDN/reverse proxy to spot modifications in transit.

DevTools Preview is only how the tool displays data, not proof that the browser will process the response identically in every context. Test with the actual destination: document navigation, script, stylesheet, image, or download.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using file extensions as proof of MIME | Files can contain content different from their name. | Check signatures, parse content, and store server-verified MIME types. |
| Trusting client-sent `Content-Type` | Attackers can declare dangerous files as images or documents. | Treat upload headers as untrusted input; validate across multiple layers. |
| Not sending `X-Content-Type-Options: nosniff` | Some contexts may sniff and process content unexpectedly. | Send `nosniff` and return accurate MIME types. |
| Assuming `nosniff` blocks all file execution | Document navigation or external apps opening files may still interpret content by context. | Separate origins, use attachments, sandboxing, CSP, and validation. |
| Serving uploaded SVG/HTML from main origin | Active content can run in an origin with app sessions/privileges. | Serve from a separate origin, use attachment disposition, or sandbox previews. |
| Setting `Content-Type: gzip` for compressed JSON | Clients misread media type and fail to decode the representation properly. | Use `Content-Type: application/json` alongside `Content-Encoding: gzip`. |
| Manually setting multipart Content-Type with FormData | Boundary may be missing or mismatch the body. | Let the browser generate the header and boundary automatically. |
| Treating Blob.type or File.type as file check results | Metadata may be supplied by code or guessed by the client system. | Verify bytes and parse files on the server. |
| Using CORS to handle MIME mismatches | CORS does not verify formats or prevent MIME confusion. | Configure CORS, Content-Type, and nosniff separately. |

## 14. Lab exercise

Build a small API with a JSON endpoint, an HTML-returning endpoint, an upload endpoint, and a download endpoint in a local/staging environment.

1. Return JSON with `application/json` and `X-Content-Type-Options: nosniff`; test with Fetch.
2. Create test script and stylesheet responses with valid MIME types, then intentionally change the types to observe `nosniff`.
3. Upload a fixture file with multipart header `image/png` but text content; verify the server does not trust client-declared MIME types.
4. Validate a legitimate image with a parser; store the server-verified MIME type instead of relying on the filename.
5. Upload SVG/HTML fixtures and confirm they are served from a separate origin or as attachments, not inline within the main application.
6. Use `FormData` and let the browser generate the multipart boundary; observe request headers.
7. Add a test or mock CDN/reverse proxy to verify `Content-Type` and `nosniff` are not overwritten.
8. Verify CSP, CORS, and `Content-Disposition` per endpoint.
9. Record the expected MIME type, actual MIME type, parser type, and accept/reject decision for each fixture.

The lab is complete when you can demonstrate that MIME type headers match content, the browser handles resources properly by destination, uploads do not trust client `Content-Type` headers, and untrusted HTML/SVG content cannot execute within the application origin.
