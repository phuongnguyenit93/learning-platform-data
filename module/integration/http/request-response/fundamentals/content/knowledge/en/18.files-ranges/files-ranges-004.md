# Serving File Downloads with Content-Type and Content-Disposition

An API can store a file cleanly and still create a frustrating download experience: a PDF renders as garbled characters, a CSV loses accents in its name, an image opens inline instead of prompting to save, or JavaScript fails to read the filename from the response. Most of these issues stem from how the server builds the **HTTP response**, particularly two fields:

- **`Content-Type`**: which **media type** is the returned content, such as `application/pdf` or `image/png`?
- **`Content-Disposition`**: should the client **handle the content** for direct display (`inline`) or as an attachment (`attachment`), and what suggested filename should be used when saving?

The two fields complement each other without replacing one another. `Content-Type: application/pdf` does not force a browser to download a file, and `Content-Disposition: attachment` does not prove the bytes are actually a PDF. Neither **grants access permissions**; authorization, data validation, caching, and connection handling must be designed separately.

This lesson sits in the **Files and Ranges** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module's goal is to understand the HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections, while practicing caching, redirects, content negotiation, and transport errors. This lesson uses **download responses** to tie those concepts to sending files safely and compatibly.

After this lesson, you will be able to:

- Read a file download response and identify **status, Content-Type, Content-Disposition, Content-Length**, and body.
- Distinguish `inline`, `attachment`, `filename`, and `filename*` under HTTP semantics.
- Return Unicode filenames with an **ASCII fallback** following RFC 6266 and RFC 8187 rules.
- Know when to use `application/octet-stream`, specific media types, charsets, `Content-Encoding`, and `X-Content-Type-Options`.
- Design full downloads, HEAD, conditional GET, byte ranges (`206`/`416`), streaming, and caching.
- Build download responses in Java Spring Boot, inspect them with `curl`, and configure CORS for frontends.
- Avoid ID-based file leaks, path traversal, header injection, content sniffing, and duplicate downloads across redirects/retries.

## 1. Anatomy of a Download HTTP Response

Suppose a user calls:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Accept: application/pdf

```

The server may return a successful response:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
Content-Length: 102400
Cache-Control: private, max-age=0
X-Content-Type-Options: nosniff

[102400 bytes of actual PDF data]
```

This is a **logical illustration**: the bracketed line is not literally 102,400 bytes. HTTP/1.1 on the wire uses CRLF to separate lines, and `Content-Length` must match the exact number of content bytes sent when present.

| Component | Meaning | What must NOT be inferred |
|---|---|---|
| `200 OK` | GET request succeeded; response carries the resource representation. | Does not by itself prove the client finished saving to disk. |
| `Content-Type: application/pdf` | Server declares the representation is a PDF. | Does not prove the file is clean or structurally valid PDF if unverified. |
| `Content-Disposition: attachment` | Suggests treating the content as an attachment. | Does not guarantee every client opens a Save dialog. |
| `filename="report.pdf"` | Suggested filename. | Not an absolute path or mandatory filename on the client machine. |
| `Content-Length: 102400` | Byte length of the **response content** per HTTP when present. | Not a character count, and not necessarily the original file size prior to content coding. |
| `Cache-Control: private, max-age=0` | Only private caches may store per rules, and the response is immediately stale. | Not equivalent to `no-store` or forbidding the client from saving the file. |
| `X-Content-Type-Options: nosniff` | Signal reducing certain unwanted browser media-type sniffing behaviors. | Does not replace validation or block every dangerous content type outright. |

### 1.1. Flow from URI to File

```mermaid
flowchart TD
    A["Client: GET /files/f-42/download"] --> B["Router / Controller"]
    B --> C{"Authenticated and authorized for f-42?"}
    C -- "No" --> D["401 / 403 / 404 per policy"]
    C -- "Yes" --> E["Resolve ID to server-controlled storage key"]
    E --> F{"File exists and allowed to be served?"}
    F -- "No" --> G["404 / 410 or appropriate error"]
    F -- "Yes" --> H["Determine media type, display name, validator, cache policy"]
    H --> I{"Conditional request or Range?"}
    I --> J["200 / 206 / 304 / 416 per conditions"]
    J --> K["Send consistent headers and stream bytes if body applies"]
```

Processing order may vary by server, gateway, and framework. The diagram emphasizes that **reading the file, authorizing access, selecting the response, and transmitting bytes** are distinct responsibilities. A request may also be rejected by a CDN or ingress before reaching the controller.

### 1.2. Downloads Differ from Post-Upload Creation Responses

A successful upload usually uses `POST`/`PUT` and returns a final status like `201 Created` or `204 No Content`. That does **not** require an upload response to carry file bytes or `Content-Disposition: attachment`.

A typical API flow:

```text
POST /v1/files             → 201 Created, Location: /v1/files/f-42
GET  /v1/files/f-42        → 200 OK, JSON metadata
GET  /v1/files/f-42/download → 200 OK, file bytes + download headers
```

This is a **hypothetical API design**, not a mandatory HTTP URL pattern. Renaming an endpoint does not automatically switch a server between JSON and bytes: inspect the status, `Content-Type`, and actual contract.

## 2. `Content-Type`: Media Type of the **Representation Being Sent**

`Content-Type` describes the media type of the response representation. Examples:

| Returned content | Potential `Content-Type` | Notes |
|---|---|---|
| Verified PDF | `application/pdf` | Browser may render or download depending on disposition/policy. |
| PNG image | `image/png` | Can display directly if client supports it. |
| JPEG image | `image/jpeg` | Do not infer from `.jpg` suffix without verifying content. |
| ZIP archive | `application/zip` | ZIP is a file format; it does not imply HTTP `Content-Encoding: gzip`. |
| UTF-8 CSV | `text/csv; charset=utf-8` | Charset applies to how **text content** is encoded. |
| UTF-8 plain text | `text/plain; charset=utf-8` | Prevents browsers from guessing encoding from bytes. |
| Unknown type or generic binary file | `application/octet-stream` | Often paired with `attachment` when proposing a download. |

**There is no single `Content-Type` reserved solely for a "download" operation.** The same PDF bytes should normally be described as `application/pdf` whether the response uses `inline` or `attachment`. `application/octet-stream` is a generic fallback when the type is unknown or withheld per contract; it does not make the payload safe.

### 2.1. Media Type Differs from Filename

Suppose a file is named `portrait.png` yet its bytes are HTML:

```http
HTTP/1.1 200 OK
Content-Type: image/png
Content-Disposition: attachment; filename="portrait.png"

[HTML bytes, not a PNG image]
```

This is a **logical response illustrating conflicting data**, not a pattern to implement. The server must not take a caller-declared file extension and blindly attach a matching media type without inspection. Risks include downloading the wrong type, content sniffing, dangerous file processing, or unintended rendering.

Separate:

1. **Original filename** supplied by the client at upload.
2. **Stored content type** verified and attached to the object in storage.
3. **Download display name** normalized/chosen by the server.
4. **Storage key** managed solely by the server.

The display name can remain `report.pdf` while the storage key is an unrelated ID such as `objects/2026/11/f-42`.

### 2.2. Charsets Apply to Text, Not Every File Byte

When returning CSV:

```http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="orders.csv"

id,total
o-1,150
```

This short body is illustrative and omits framing. `charset=utf-8` tells the client how to decode the text bytes. For PDF/PNG/ZIP, never add `charset=utf-8` trying to "specify Vietnamese in the filename"; **content charset and header filename parameter encoding are two separate things**.

If CSV data will be opened by users in spreadsheet apps, consider **CSV formula injection**: values starting with `=`, `+`, `-`, or `@` may be interpreted as formulas depending on the application. This is a **CSV content** issue and cannot be solved solely with `Content-Disposition`.

### 2.3. `Content-Encoding` Is Not `Content-Type`

These two fields have distinct roles:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Encoding: gzip
Vary: Accept-Encoding

[content gzip-encoded per HTTP contract]
```

- `Content-Type` describes the representation type **after decoding content coding** under HTTP semantics.
- `Content-Encoding: gzip` signals that the representation was encoded with gzip as a **content coding**.
- `Content-Length`, if present, must count the **encoded content bytes transmitted**, not the post-decompression text byte count.
- A `.zip` file served with `Content-Type: application/zip` normally **does not** add `Content-Encoding: gzip` merely because it is a compressed file format.

When supporting Range, be especially careful: byte ranges apply to the **selected representation**, which may be the content-coded form. To resume a file by original byte offset, client and server must agree on representation and validator; one side counting compressed bytes while the other counts decompressed bytes corrupts data.

### 2.4. `nosniff` Is Defense-in-Depth

A response can include:

```http
X-Content-Type-Options: nosniff

```

This field helps browsers restrict certain **content-type sniffing** behaviors (especially in script/style contexts and related handling). However, do not assume it guarantees dangerous files will always download or that all browsers behave identically. Validate media types, restrict upload types, configure dedicated file-serving hostnames, and apply independent defenses.

## 3. `Content-Disposition`: `inline` or `attachment`?

RFC 6266 describes `Content-Disposition` in HTTP responses. The two most common disposition types:

| Value | Server's intent | What the client can do |
|---|---|---|
| `inline` | Handle content as a representation displayable in the current context. | Open PDF/image/text directly if capable and permitted by policy. |
| `attachment` | Suggest handling content as an attachment to save/download. | Prompt to save using the name in `filename` or `filename*` if present. |

### 3.1. `inline` PDF Example

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: inline

[actual PDF bytes]
```

A browser with a PDF viewer can open the document directly in a tab. Yet `inline` does not force every client to display it; handling depends on the user agent, user preferences, security policies, and actual content type.

### 3.2. `attachment` PDF Example

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="guide.pdf"

[actual PDF bytes]
```

Browsers typically suggest downloading the file, though the server **does not have absolute control over the final path and filename on the user's machine**. The user can rename it, the downloader can enforce its own policy, or a script can choose a different path.

### 3.3. When `Content-Disposition` Is Omitted

`Content-Disposition` is supplementary metadata, not mandatory for every response with a body. When absent:

- Browsers may render images/PDF/text based on `Content-Type` and native support.
- Downloaders may pick a name from the URL, other metadata, or internal rules.
- API clients may simply read bytes, having no concept of a Save dialog.

Thus, **missing `Content-Disposition` does not mean an HTTP response is malformed**, though dedicated download endpoints should set the header deliberately for more predictable behavior.

### 3.4. Disposition Does Not Replace Content Negotiation

A client can send `Accept: application/pdf` indicating it wants a PDF. The server can return PDF with either `inline` or `attachment`. If the client accepts only JSON while the server selects PDF, check the endpoint's negotiation mechanism; in some cases `406 Not Acceptable` may apply.

`Accept` governs the **response representation type**, while `Content-Disposition` governs how to present that representation. They operate on different axes.

## 4. Naming Downloads: `filename` and `filename*`

### 4.1. `filename`: Standard Suggested Name

```http
Content-Disposition: attachment; filename="report-2026.pdf"

```

`filename` is the parameter holding the suggested filename. If the value contains spaces or semicolons, use proper quoted-string/escaping syntax; never split blindly on every `;`.

Example:

```http
Content-Disposition: attachment; filename="quarter;final.pdf"

```

The semicolon **inside double quotes** belongs to the filename. A naive parser using `split(";")` will misread the structure.

### 4.2. Unicode in Responses: Use `filename*` per Standard

RFC 6266 allows `filename*` using extended parameter syntax (RFC 5987, updated by RFC 8187). Example:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf

```

Here:

- `filename="bao-cao.pdf"` is the **ASCII fallback**, suitable for clients that do not support extended parameters.
- `filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf` represents the Unicode name **`báo-cáo.pdf`** using percent-encoded UTF-8 bytes.
- For clients understanding both, RFC 6266 recommends **preferring `filename*`** when both are present.

In `UTF-8''...`, the charset is `UTF-8`; the language tag after the first single quote may be empty, followed by the encoded value. Do not mistake this for encoding the PDF data itself: it **encodes only the header's filename parameter**.

### 4.3. Note: `multipart/form-data` Upload Rules Differ from Downloads

In a **multipart request part**, you typically see:

```text
Content-Disposition: form-data; name="file"; filename="bao-cao.pdf"
```

Under RFC 7578, RFC 5987-style `filename*` **is not used in `multipart/form-data`**. Yet in an **HTTP download response**, `filename*` is a standard mechanism for suggesting Unicode names.

| Context | `name` | `filename` | `filename*` |
|---|---|---|---|
| `multipart/form-data` request part | Required to identify the form field. | Caller-supplied filename, if any. | **Not used** per RFC 7578. |
| Response `Content-Disposition: attachment` | Not a form field parameter. | Suggested download name; include a safe fallback when using Unicode. | Supported per RFC 6266/RFC 8187. |
| Response `Content-Disposition: inline` | Not a form field. | Can suggest a name when saving. | Can support encoded names. |

**Do not reuse a multipart upload parser as-is for download responses** if it misapplies `filename*` rules.

### 4.4. Do Not Arbitrarily Percent-Decode Standard `filename`

Suppose a server returns:

```http
Content-Disposition: attachment; filename="sales%20Q4.pdf"

```

Not every user agent decodes `%20` into a space inside standard **`filename`**. Behavior varies across clients, whereas `filename*` has well-defined encoding rules for responses. Avoid generating conflicting values or encoding/decoding multiple times in ways that make filenames unpredictable.

### 4.5. Avoid Duplicate Parameters and Malformed Headers

Example **not to generate**:

```text
Content-Disposition: attachment; filename="one.pdf"; filename="two.pdf"
```

A field with **multiple parameters of the same name** is invalid per RFC 6266. Clients may try different recovery strategies, but servers should emit a **valid, consistent** header with one `filename` and (if needed) one `filename*`.

Especially for names containing quotes, backslashes, control characters, or Unicode, use a maintained **HTTP header builder** rather than concatenating strings manually.

## 5. Display Filename Is Not a Storage Path

An upload server might have recorded metadata `originalFilename="../../secret.txt"`. Reflecting that verbatim into `Content-Disposition` increases header injection risk and sends a dangerous filename to clients.

### 5.1. Separating Three Layers of Identity

| Concept | Example | Who is responsible? |
|---|---|---|
| `originalFilename` | `báo cáo tháng.pdf` | Caller-supplied; **untrusted**. |
| `storageKey` | `objects/f-42/e78b...` | Server-generated; used to locate data and enforce access control. |
| `downloadFilename` | `bao-cao-thang.pdf` or sanitized Unicode name | Server-selected after validation to suggest to the client. |

A storage object may have ID `f-42` while its download name is `report.pdf`. **Never use the filename as an authorization key**: two users may both name a file `report.pdf` while being authorized for completely different objects.

### 5.2. Normalizing Filenames for Safe Downloads

When constructing a suggested filename:

1. Never trust `/` or `\` path separators or directory segments in caller-supplied names.
2. Strip control characters, `CR/LF` newlines, and characters unsafe for supported OSes/clients.
3. Limit length and avoid reserved system names or unusual leading/trailing dots/spaces where risky.
4. Consider Unicode normalization and visually confusable characters in display names.
5. Use an extension matching the **verified format**, never blindly trusting the original name.
6. Let a header builder quote/encode the name for the **response context**.
7. Provide an ASCII fallback if broad user-agent compatibility is needed.

**You cannot secure this merely by stripping `../`**: across different OSes, alternative path forms and encodings can recreate the same vulnerability. The foundational fix is **never using external filenames to access the filesystem** and never treating suggested filenames as client paths.

### 5.3. Header Injection and Response Splitting

Never build responses via concatenation like this:

```java
// UNSAFE if callerName has not been validated/escaped.
response.setHeader(
        "Content-Disposition",
        "attachment; filename=\"" + callerName + "\"");
```

A name containing quotes, backslashes, or `\r\n` can break header syntax; on vulnerable stacks, this risks header injection or response splitting. Use a header builder library, cap and sanitize names before building the field, and avoid printing sensitive raw filenames into logs or public error messages.

## 6. `Content-Length`, Streaming, and HTTP Versions

### 6.1. `Content-Length` Counts Bytes, Not Characters

For a text file with exactly three ASCII bytes `ABC`:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Disposition: attachment; filename="a.txt"
Content-Length: 3

ABC
```

`3` is **three content bytes**, not because the filename has three characters. A Vietnamese string can occupy more UTF-8 bytes than visible characters.

If the response uses **gzip content coding**, `Content-Length` (if sent) must count the **encoded content bytes** transmitted. If the response is streamed with unknown upfront length, the server may **omit `Content-Length`** and use valid framing for that HTTP version.

### 6.2. Streaming Reduces Memory Pressure

For large files, servers should avoid:

```java
// Can allocate huge RAM for large files:
byte[] allBytes = Files.readAllBytes(path);
```

Instead, use a `Resource`/file stream, response streaming, or the HTTP server's optimized file-sending mechanism. Even when streaming, you still need:

- Authentication and authorization **before** sending data.
- Verifying the file exists, is readable, matches the object, and metadata is ready before committing the response.
- Bounded buffers and limits on concurrent connections/downloads.
- Handling client disconnects, timeouts, disk I/O errors, and cleanup.
- Never attempting to return a JSON error response after part of the response body has already been sent: headers/status are already committed.

### 6.3. HTTP/1.1 vs. HTTP/2/HTTP/3

| Feature | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Response status | Status line `HTTP/1.1 200 OK` | Pseudo-header `:status: 200` | Pseudo-header `:status: 200` |
| Response fields | Text lines with CRLF | Header block encoded with HPACK | Header block encoded with QPACK |
| Content | Byte stream framed per HTTP/1.1 | DATA frames on a stream | DATA frames on a QUIC stream |
| When length is unknown | Can use `Transfer-Encoding: chunked` where appropriate | Does not use HTTP/1.1 chunked transfer coding | Does not use HTTP/1.1 chunked transfer coding |
| `Content-Type`/`Content-Disposition` | Preserves general HTTP semantics | Preserves semantics | Preserves semantics |

**A DATA frame's length does not equal the file size.** A download response can span many frames. HTTP/2 and HTTP/3 do not use `Transfer-Encoding: chunked`; framing and stream termination are managed by the protocol.

### 6.4. `HEAD` to Inspect Metadata Before Downloading

A client can send:

```http
HEAD /v1/files/f-42/download HTTP/1.1
Host: api.example.test

```

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
Content-Length: 102400
ETag: "file-v7"

```

With HEAD, the server **sends no response content**; metadata should match the selected GET response per HTTP rules, except where fields may be omitted. If `Content-Length` appears in HEAD, its value must reflect the content byte count **that an equivalent GET for the same selected representation would send**, not HEAD's own body size (which is absent).

HEAD is useful for discovering media type, validator, suggested filename, and declared length, though it does not guarantee the client will still be authorized during a future GET if state or permissions change.

## 7. Partial Downloads with `Range` and `206 Partial Content`

For large downloads or partial resumption, a client can send `Range` with GET. This mechanism **does not alter the meaning of `Content-Type` or `Content-Disposition`**, yet it changes the **status, response byte slice, and range metadata**.

### 7.1. A Simple Byte Range

Client requests the first 100 bytes of a 1,000-byte representation:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=0-99

```

Server may respond:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="large.bin"
Accept-Ranges: bytes
Content-Range: bytes 0-99/1000
Content-Length: 100

[100 actual bytes of the selected representation]
```

The bracketed body line is a **note**, not literally 100 bytes. In a real response, the content must contain the exact declared byte slice.

| Field | Role |
|---|---|
| `Range: bytes=0-99` | Client requests byte offsets 0 through 99, inclusive. |
| `206 Partial Content` | Server successfully returns part of the selected representation. |
| `Content-Range: bytes 0-99/1000` | Returned range and total representation length of 1,000 bytes. |
| `Content-Length: 100` | Response content contains exactly 100 bytes in this example. |
| `Content-Disposition: attachment; filename="large.bin"` | Still hints presentation and filename; **does not define offsets**. |

`Range` is defined for GET; servers may **ignore `Range`** and return `200 OK` with the entire representation when unsupported or declined per HTTP. `Accept-Ranges: bytes` signals byte-range support, though clients must rely on the **actual response status**.

### 7.2. Unsatisfiable Range: `416`

If a resource has only 1,000 bytes and the client requests:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=2000-2999

```

The server may return:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

`Content-Range: bytes */1000` states the current length of the representation when a range cannot be satisfied. This error **is not caused by a bad `filename`**. The client must recheck the size and validator before continuing the download.

### 7.3. Multiple Ranges: `multipart/byteranges`, Not `multipart/form-data`

A request:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=0-9,50-59

```

if served with multiple ranges, can produce a response with **`Content-Type: multipart/byteranges; boundary=...`**. Each part typically carries `Content-Range` and may carry `Content-Type` describing the representation:

```text
HTTP/1.1 206 Partial Content
Content-Type: multipart/byteranges; boundary=RangeBoundary42

--RangeBoundary42
Content-Type: application/octet-stream
Content-Range: bytes 0-9/1000

[first 10 bytes]
--RangeBoundary42
Content-Type: application/octet-stream
Content-Range: bytes 50-59/1000

[next 10 bytes]
--RangeBoundary42--
```

This is a **structural simulation**, not exact byte output. `multipart/byteranges` uses boundaries to encapsulate **multiple slices of a downloaded representation**; it **does not** use `Content-Disposition: form-data; name="file"` like a `multipart/form-data` upload request. Downloaders requesting multiple ranges must parse multipart parts.

### 7.4. `If-Range` and Validators

A file may change between two download attempts. Clients should tie resumption to an appropriate validator:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=1000-
If-Range: "file-v7"

```

If the `If-Range` validator still matches, the server can serve the range; otherwise, the server can **ignore `Range` and return the full selected representation with `200 OK`**. With ETags, `If-Range` requires strong comparison; a weak ETag must never be treated as equivalent to a strong validator.

**Never concatenate bytes from two different file versions** just because they share the name `report.pdf`. Safe resumption requires the same representation, consistent content coding, and an accurate validator.

## 8. Conditional GET, ETag, and `304 Not Modified`

If a file has not changed, a client or cache can avoid re-downloading the body using a conditional request:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
If-None-Match: "file-v7"

```

If the validator matches and other conditions hold, the server can return:

```http
HTTP/1.1 304 Not Modified
ETag: "file-v7"
Cache-Control: private, max-age=300

```

`304` **carries no response content**. The cache/client reuses its stored representation per caching rules and updates necessary metadata. Never attach a PDF body to a `304` as if it were a `200`.

### 8.1. ETag Represents the Selected Representation

When serving the same resource in multiple encodings or formats, the validator and `Vary` must match the representation the client actually receives. For example, `Accept-Encoding: gzip` may select bytes differing from the identity representation; never reuse an incorrect strong validator that causes clients to splice incompatible bytes.

`Last-Modified` and `If-Modified-Since` provide complementary date-based validation, though ETags are usually more reliable for exact version comparison. Using `If-Match` when overwriting a file on the server is a **precondition for an update operation**, not a way to specify a download filename.

### 8.2. ETags Do Not Authenticate Users

Knowing an ETag does not mean a client is authorized to download the file. For private files, the server must authenticate and authorize GET, HEAD, and Range requests consistently per policy, not only the initial GET. Furthermore, ETags, cache metadata, and logs can leak a resource's existence or state if the API is inconsistently designed.

## 9. `Cache-Control`, `Vary`, and Private Data

`Content-Disposition: attachment` **does not prevent caching**. A file response can be cached whenever HTTP rules permit, regardless of whether browsers prompt to save it.

### 9.1. Public Files

A public asset with an immutable versioned URI can be distributed via a CDN:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="manual-v3.pdf"
Cache-Control: public, max-age=86400
ETag: "manual-v3"

```

These values are illustrative. If this URI is **truly public and non-sensitive**, public caching can be beneficial. Use versioned URLs or clear invalidation workflows when updating content.

### 9.2. Account-Scoped Private Files

For invoices or personal documents:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice.pdf"
Cache-Control: no-store

```

`no-store` instructs caches not to store the request/response per HTTP rules, suitable when storage must be restricted. `private` forbids shared caches from storing the response while still permitting private caches per remaining rules. Choose policy based on sensitivity and UX; **never assume `attachment` protects data on a CDN**.

Requests carrying `Authorization` follow special rules for shared caches; never mark responses containing user files as `Cache-Control: public` without verifying all security implications.

### 9.3. `Vary` with Content Negotiation

If an endpoint can return PDF or CSV based on `Accept`:

```http
GET /v1/reports/r-42/export HTTP/1.1
Host: api.example.test
Accept: text/csv

```

CSV response:

```http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="report.csv"
Vary: Accept

```

If the server genuinely selects a representation based on `Accept`, `Vary: Accept` helps caches distinguish variants. If it selects content coding via `Accept-Encoding`, `Vary: Accept-Encoding` may also be needed. **`Vary` identifies request fields that influenced response selection**, not a user-authentication mechanism.

### 9.4. Never Put Secrets in Filenames or URLs

Do not embed tokens, passwords, or private data in suggested filenames unnecessarily: those names can appear in download history, OS notifications, or client logs. Likewise, signed download URLs need tight scope/TTL limits and log/referrer protection, because the URL acts as a bearer credential per its contract.

## 10. Download Security: Authorization, Paths, and Dangerous Content

### 10.1. Authorize by Object, Not by Filename

Suppose user A calls:

```http
GET /v1/files/f-99/download HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED

```

The server must verify whether user A has permission for **file ID `f-99`**. Having the filename `public.pdf` or `Accept: application/pdf` grants no permission.

An unauthorized resource may result in `403 Forbidden`, or `404 Not Found` if the API hides resource existence; missing or invalid credentials typically yield `401 Unauthorized` with an appropriate `WWW-Authenticate` challenge.

### 10.2. Prevent Path Traversal When Resolving IDs

**Never** do:

```java
// UNSAFE: caller controls id/filename and it is used directly as a path.
Path path = storageRoot.resolve(request.getParameter("filename"));
return new FileSystemResource(path);
```

Callers can attempt `../`, encodings, or path separators. Good design:

1. Accept a **resource ID** per contract.
2. Authenticate the principal and **authorize access to the resource ID**.
3. Look up server-controlled metadata/storage key.
4. Open the file only inside the permitted repository, guarding against traversal/symlink races per environment.
5. Select verified media type and download filename from sanitized metadata.
6. Only then construct the response and begin streaming.

Even with object storage, keys and buckets must remain strictly server-controlled; never accept arbitrary client-supplied `bucket`/`key` values and skip authorization.

### 10.3. Serving Active Content

A user-uploaded file may be HTML, SVG containing script, or a format executable by a viewer application. If served directly under the **same origin holding application cookies/privileges**, browsers can face XSS or unintended content interpretation risks.

Defense layers can include:

- Blocking/checking disallowed file types at upload time.
- Verifying content before publishing.
- Returning a verified `Content-Type` and using `attachment` for types you do not want rendered directly.
- Adding `X-Content-Type-Options: nosniff`, plus CSP/sandboxing where appropriate.
- Considering a **separate download domain/origin** that shares no privileged cookies.
- Restricting file access per account/tenant policy.

**No single header guarantees absolute safety.** `attachment` does not turn malicious content into trusted content; it only changes the client handling hint.

### 10.4. Signed URLs and Redirects to Object Storage

An API can return a redirect to a short-lived signed URL in object storage. That offloads byte transfer from the app, provided you:

- Check authorization **before issuing the URL**.
- Restrict the URL's lifetime, method, object, and scope.
- Never forward app `Authorization`/cookies to another origin when following redirects.
- Handle `Content-Type`/`Content-Disposition` on the **final storage response**, never assuming redirect response headers carry over automatically.
- Control logging, referrer leakage, and cache policy for signed URLs.

When a signed URL serves a file, the display filename may be set by the object storage's response or by provider-contracted response override parameters—**never append arbitrary query parameters freely** without checking signature validity.

## 11. Browsers and CORS: Can JavaScript Read the Filename?

Browsers handle a **navigation download** differently from a JavaScript application using `fetch` to manage the download itself.

### 11.1. Direct Navigation

A link to `/v1/files/f-42/download` may cause the browser to open a PDF or prompt to save based on `Content-Type`, `Content-Disposition`, and user settings. The browser may pick a name from the response, URL, or download rules; **there is no guarantee it always uses `filename` verbatim**.

### 11.2. Cross-Origin `fetch` and Hidden Response Headers

Frontend at `https://app.example.test` calls an API at `https://api.example.test`:

```javascript
const response = await fetch(
  "https://api.example.test/v1/files/f-42/download",
  { credentials: "include" }
);

if (!response.ok) {
  throw new Error("HTTP " + response.status);
}

const disposition = response.headers.get("content-disposition");
console.log(disposition);
```

If the response header exists on the wire yet `disposition` is `null`, CORS likely did not **expose** `Content-Disposition`. This field is not a standard CORS-safelisted response header name.

The server can return:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Expose-Headers: Content-Disposition
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"

```

This is an **illustrative response header snippet**, without a body. When using credentialed CORS, configure a specific origin and appropriate credentials settings; never combine wildcard `*` with incompatible credential rules. **Exposing the header does not authorize downloading the file**: the server still needs independent authentication/authorization.

### 11.3. Never Parse Filenames Manually with `split`

Do not write:

```javascript
// Error-prone with quoted-strings, semicolons, filename*, or escapes.
const name = disposition.split("filename=")[1];
```

Parsing `Content-Disposition` requires handling quoted-strings, parameters, and `filename*`. If you control the API, a simpler option is returning the server-verified download name **in separate JSON metadata** or using a tested parser library. If the frontend builds a `Blob`/object URL to trigger a download, manage bytes, object URL lifetime, and filename policies carefully.

### 11.4. CORS Is Not an Authentication Mechanism

`curl` and non-browser clients are not bound by browser JavaScript CORS restrictions. Omitting `Access-Control-Expose-Headers` may stop frontend scripts from seeing the filename, yet **does not protect the resource** from unauthorized access. Private files still require credentials, object permissions, TLS, and cache policies.

## 12. `curl`: Inspecting Downloads and Response Headers

The following examples target a hypothetical endpoint `http://localhost:8080` controlled by the learner. Output files are test data; never put real tokens in shared logs or traces.

### 12.1. Print Headers, Save Body to a Client-Chosen Filename

```bash
curl --http1.1 -D - \
  --output ./downloaded-report.pdf \
  'http://localhost:8080/v1/files/f-42/download'
```

`-D -` prints response headers; `--output`/`-o` specifies a **client-chosen** filename. This avoids depending on how `curl` interprets `filename`. Always inspect the HTTP status before assuming an existing output file succeeded.

### 12.2. Read Only Metadata Using HEAD

```bash
curl --http1.1 -I \
  'http://localhost:8080/v1/files/f-42/download'
```

`-I` sends HEAD. The server may return `Content-Type`, `Content-Disposition`, `Content-Length`, and `ETag` **without sending a body**. Not every custom endpoint supports HEAD as expected; verify routes and server behavior.

### 12.3. Download a Byte Range

```bash
curl --http1.1 -D - \
  -r 0-99 \
  -o ./first-100-bytes.bin \
  'http://localhost:8080/v1/files/f-42/download'
```

`-r 0-99` sends a `Range` request. Verify whether the server actually returns **`206 Partial Content`** with a matching `Content-Range`; if the server ignores Range and returns `200`, the output file may contain the **entire representation**, not just 100 bytes.

### 12.4. Avoid Blindly Trusting Server-Suggested Filenames

`curl` offers `-O` (use the URL's name) and `-J`/`--remote-header-name` (use the name from `Content-Disposition` where supported). Against an untrusted server, a suggested name can collide or endanger the local filesystem. In automated scripts, **setting an explicit `--output`** gives much tighter control over paths and overwrites.

### 12.5. Downloads Across Redirects

```bash
curl --http1.1 -L -D - \
  -o ./downloaded-report.pdf \
  'http://localhost:8080/v1/files/f-42/download'
```

`-L` tells curl to follow redirects. Inspect the **final response** and destination, especially when the API redirects to object storage. Never forward credentials or sensitive data to another origin without knowing client and server policies.

### 12.6. Never Save Error JSON as a PDF Without Checking Status

If the server returns:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{"title":"Forbidden","status":403}
```

that is **not a PDF file**, even if the request URL contains `/download` or you passed `--output report.pdf`. Clients must check status, media type, and errors before treating the payload as a successful file download.

## 13. Spring Boot: Generating Safe File Responses

### 13.1. Service Responsibilities, Not Just the Controller

A file-download endpoint typically needs to:

1. Accept the file ID from the path, **never a physical path chosen freely by the caller**.
2. Authenticate and authorize access by ID/tenant.
3. Resolve to a **server-controlled** storage path/key.
4. Retrieve the **verified media type** and **normalized download name**.
5. Confirm the resource is readable and compute size if appropriate.
6. Set `Content-Type`, `Content-Disposition`, cache policy, and other metadata.
7. Stream bytes via a resource/stream suited to the response lifecycle.

### 13.2. `ResponseEntity<Resource>` Example for a Stable File on Disk

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.CacheControl;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record DownloadAsset(
        Path serverControlledPath,
        String safeAsciiFilename,
        MediaType verifiedMediaType) {
}

@RestController
@RequestMapping("/v1/files")
class DownloadController {
    private final DownloadService service;

    DownloadController(DownloadService service) {
        this.service = service;
    }

    @GetMapping("/{id}/download")
    ResponseEntity<Resource> download(@PathVariable String id)
            throws IOException {

        // Service must authenticate/authorize the caller for id.
        // Never use id or client filename directly as a filesystem path.
        DownloadAsset asset = service.findAuthorizedAsset(id);

        Resource resource =
                new FileSystemResource(asset.serverControlledPath());

        ContentDisposition disposition = ContentDisposition
                .attachment()
                .filename(asset.safeAsciiFilename())
                .build();

        return ResponseEntity.ok()
                .contentType(asset.verifiedMediaType())
                .contentLength(Files.size(asset.serverControlledPath()))
                .header(HttpHeaders.CONTENT_DISPOSITION,
                        disposition.toString())
                .header("X-Content-Type-Options", "nosniff")
                .cacheControl(CacheControl.noStore())
                .body(resource);
    }
}
```

`DownloadService` is a **hypothetical application-implemented** component; the example focuses on constructing headers and the resource. The service must enforce access control and verify the path stays within the allowed repository. The file is assumed **stable/unchanging during transfer**, because computing `Files.size(...)` upfront while the file mutates mid-stream can cause `Content-Length` to mismatch actual sent bytes. Production code must handle missing files, symlinks, filesystem permissions, I/O errors, and resource state before committing the response.

**Do not treat `ResponseEntity<Resource>` as automatic security.** If the service returns an unchecked path or caller-controlled media type, the controller can still leak files. This snippet also omits Range, conditional GET, and ETag; add and test them separately as required.

### 13.3. Unicode Names with Spring `ContentDisposition`

Spring Framework provides a builder supporting charset-encoded filenames in appropriate versions, illustrated in intent below:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.http.ContentDisposition;

ContentDisposition disposition = ContentDisposition
        .attachment()
        .filename("báo-cáo.pdf", StandardCharsets.UTF_8)
        .build();
String headerValue = disposition.toString();
```

Inspect the actual header string produced by **your Spring version** (including fallback and `filename*`) and test with target clients. Never assume the same builder across all versions and contexts emits **identical header bytes**. When specific ASCII fallback compatibility is required, construct it per your download contract and RFC 6266/RFC 8187 after careful validation/escaping.

### 13.4. Large Files and `StreamingResponseBody`

Spring MVC offers `StreamingResponseBody` for writing bytes directly to the response output stream. Keep in mind:

- Once the response starts sending, you **cannot safely switch to a JSON error** for a mid-file read failure.
- Limit concurrent streams, set timeouts, and configure an appropriate executor.
- Set `Content-Length` only when the exact byte length of the selected representation is known.
- With Range, you must emit the right status, `Content-Range`, and **exact byte slice**, rather than naively skipping N bytes in an arbitrary stream when content coding is active.
- If relying on framework-managed Range support with `Resource`, test actual behavior for your version and `Resource` type; never assume every `InputStreamResource` is replayable or seekable.

For very large files, CDNs, object storage, or web-server sendfile/zero-copy mechanisms (where suitable) reduce application resource usage. Choose the solution based on architecture and infrastructure constraints, not file size alone.

### 13.5. Why Is `Resource` Often Better Than `byte[]`?

`ResponseEntity<byte[]>` can be convenient for small files because all bytes sit in RAM. For large files or high download concurrency, loading entire files into `byte[]` creates severe heap pressure. `Resource`/streaming avoids holding everything in memory, **though proxies can still buffer responses** depending on configuration; measure end-to-end.

## 14. Error Codes and Multi-Hop Observability

| Scenario | Status / symptom | Diagnostic action |
|---|---|---|
| Download succeeded, full file | `200 OK` | Inspect media type, disposition, length/stream, and bytes. |
| Returned a single byte slice | `206 Partial Content` | Verify `Content-Range` and validator. |
| File unchanged per conditional GET | `304 Not Modified` | No content; reuse valid cached copy. |
| Unsatisfiable range | `416 Range Not Satisfiable` | Inspect size and `Content-Range: bytes */SIZE`. |
| Unauthenticated or bad credentials | `401 Unauthorized` | Check `WWW-Authenticate`; do not treat body as a file. |
| Insufficient permission for object | `403 Forbidden` or `404` per policy | Verify object-level authorization. |
| ID/resource does not exist | `404 Not Found` | Check ID/routing and avoid leaking other files. |
| File known to be permanently removed | `410 Gone` if appropriate | Review resource lifecycle contract. |
| No representation matching `Accept` | `406 Not Acceptable` may occur | Inspect content negotiation and `Vary`. |
| Server file/storage read error | `500`/`503` or transport failure | Check whether failure happened before or after headers were committed. |
| CDN blocked request before backend | Status issued by CDN/proxy | Trace request ID; do not assume controller ran. |
| Timeout, TLS failure, or stream reset | May have **no HTTP status** | Check transport/TLS/proxy logs; do not guess `500`. |

### 14.1. Failures After Headers Are Sent

A tricky case: the server has already sent `HTTP/1.1 200 OK` and started streaming a file, then the disk fails at byte 50,000. You cannot retroactively switch to `500` with a valid JSON body once the status line and partial file have reached the client.

The client may observe **truncated content**, premature connection close, checksum failure, stream reset, or fewer bytes than declared in `Content-Length`. Hence, apply checksums/validators or data verification per requirements along with safe retry/range handling.

### 14.2. Logging Enough to Identify the Response Source

Example of **application-designed structured logging**:

```text
requestId=req-602
method=GET
target=/v1/files/f-42/download
fileId=f-42
authenticatedPrincipal=user-17
responseStatus=206
verifiedMediaType=application/pdf
disposition=attachment
selectedRange=0-1023
bytesActuallySent=1024
responseSource=origin
```

These fields are not a standardized HTTP field set. Log `bytesActuallySent` only if the system **actually measures sent bytes**, rather than copying `Content-Length`. Avoid logging tokens, sensitive signed URLs, private filenames, or file content; enforce proper log access control and retention.

## 15. Practice Scenarios with Answers

### Exercise 1 — Two Fields Appearing Together

A server returns `Content-Type: application/pdf` and `Content-Disposition: attachment; filename="a.pdf"`. Do both fields play the same role?

**Answer:** No. `Content-Type` describes the **PDF media type**; `Content-Disposition` suggests **downloading as an attachment** named `a.pdf`. Neither proves access permission or file safety.

### Exercise 2 — Does `inline` Force Every Browser to Display?

A server returns `Content-Type: image/png` and `Content-Disposition: inline`. Must every client render the image in a page?

**Answer:** No. `inline` is a hint; the user agent, environment, and policies determine whether to display or download. An API client may simply read bytes without any UI.

### Exercise 3 — Missing `Content-Disposition`

A `200` response has `Content-Type: application/pdf` without `Content-Disposition`. Is this a malformed HTTP message?

**Answer:** No. `Content-Disposition` is not required on every response. Still, download endpoints should set disposition/filename deliberately for predictable behavior.

### Exercise 4 — Unicode Name

A response has `Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf`. Which name should a client supporting `filename*` prefer?

**Answer:** **`báo-cáo.pdf`** per RFC 6266; `bao-cao.pdf` is the ASCII fallback for clients that do not understand `filename*`.

### Exercise 5 — Is Upload `filename*` Like Download?

A developer takes the download header `filename*=UTF-8''...` and demands every `multipart/form-data` upload include a similar parameter. Is that right?

**Answer:** No. `filename*` is a standard mechanism in **HTTP response `Content-Disposition`** per RFC 6266, whereas RFC 7578 **forbids** using that `filename*` parameter style in `multipart/form-data` request parts.

### Exercise 6 — `Content-Length` with UTF-8

A text file has four characters yet six UTF-8 bytes. If GET returns that exact file without content coding, should `Content-Length` be 4 or 6?

**Answer:** **6 bytes**, if the server sends `Content-Length` and the response body literally has six bytes. HTTP counts content bytes, not Unicode characters.

### Exercise 7 — Does `attachment` Prevent CDN Caching?

An API returns a personal invoice with `Content-Disposition: attachment` and `Cache-Control: public, max-age=3600`. Is that safe because the browser downloads the file?

**Answer:** No. `attachment` does not control caching or authorization. Private invoices need appropriate cache policies like `private` or `no-store` plus access-control checks; making sensitive responses public is a security risk.

### Exercise 8 — Range 0–99

A request sends `Range: bytes=0-99`, and the server returns `206` with `Content-Range: bytes 0-99/1000`. How many bytes should the response carry in this single-range case?

**Answer:** **100 bytes**. `Content-Disposition`, if present, only suggests the name/download handling and does not replace `Content-Range`.

### Exercise 9 — Range Out of Bounds

A representation has 1,000 bytes; the client requests `bytes=2000-2999`. What status may be appropriate?

**Answer:** **`416 Range Not Satisfiable`**, typically with `Content-Range: bytes */1000`; the server may also handle Range according to relevant HTTP rules. Do not call this a filename error.

### Exercise 10 — Two Byte Ranges

A server returns `Content-Type: multipart/byteranges; boundary=R` for `206`. Should each part be parsed as a form field with `Content-Disposition: form-data; name="file"`?

**Answer:** No. `multipart/byteranges` holds **byte slices of a representation**, each part having an appropriate `Content-Range`; it is completely different from `multipart/form-data` uploads.

### Exercise 11 — Client Reuses Cached File

A client repeats a GET with `If-None-Match: "v7"` and receives `304 Not Modified`. Can it read a PDF body directly from `304`?

**Answer:** No. `304` has no response content; the client/cache reuses the stored representation according to caching and authorization rules.

### Exercise 12 — `Content-Encoding` and Range

A client saved 1,000 bytes from an identity representation, then resumes with a request that returns a gzip representation. Can it immediately splice bytes at offset 1,000?

**Answer:** It should not. Byte ranges apply to the **selected representation**, and gzip produces different bytes from identity. Use a consistent representation/validator or re-download cleanly to avoid corrupting the file.

### Exercise 13 — JS Cannot Read Header

A cross-origin response has `Content-Disposition`, yet `fetch().headers.get("content-disposition")` returns `null`. What should be checked?

**Answer:** Whether the CORS response includes **`Access-Control-Expose-Headers: Content-Disposition`**, along with origin/credentials policies. Failing to read the header in script does not automatically mean the server omitted it.

### Exercise 14 — Dangerous Filename

A server uses raw `../../secret.pdf` from `MultipartFile.getOriginalFilename()` for storage and download. What is wrong?

**Answer:** The filename is caller-controlled and can cause path traversal and dangerous display names. Use a **server-side storage key** and a normalized/encoded download name.

### Exercise 15 — Real PDF or Just `.pdf` Extension?

An object contains HTML, yet the API relies on the name `report.pdf` to return `application/pdf`. Is this trustworthy?

**Answer:** No. Media types must be based on verified data types and storage policy, not merely caller-supplied extensions. Add defenses for active content such as `attachment`, `nosniff`, and separate origins where appropriate.

### Exercise 16 — Failure Mid-Stream

A server has sent `200 OK` and the first 20 KiB of a file, then hits a disk I/O error. Can it switch the status to `500` and emit error JSON mid-file?

**Answer:** That cannot be done validly once headers/status are committed. Clients may see a truncated download or stream error; the server must log the error, close the stream appropriately, and rely on retry/integrity design.

### Exercise 17 — Does HEAD Have a Body?

A client sends HEAD and receives `Content-Length: 102400`. Should the server follow with 102,400 file bytes?

**Answer:** No. A HEAD response has no content. `Content-Length`, if present, describes the content length **the corresponding GET would send**, not an actual body in HEAD.

### Exercise 18 — Redirected Download

An API returns `302 Found` to a signed URL in object storage. Does `Content-Disposition` on the `302` response guarantee the browser saves under that exact name after GETting the final URL?

**Answer:** No. Inspect the **final response** from the host actually serving the file bytes and how the client handles it. Signed URLs also require tight lifetimes/scopes and must not leak secrets or forward credentials blindly.

## 16. Download Endpoint Implementation Checklist

| Question | Desired outcome |
|---|---|
| Are resource ID and permissions checked before reading the file? | Object-level authorization; never trust caller-declared filenames. |
| Is the storage key separated from the display name? | Yes; never use filename directly as a filesystem path. |
| Does media type match the representation? | `Content-Type` based on verified format, not extension alone. |
| Is disposition chosen deliberately? | `inline` or `attachment` matching UX and safety level. |
| Is the download filename sanitized? | No path traversal/control chars/CRLF; header properly encoded/quoted. |
| Is Unicode compatible? | ASCII fallback `filename` and `filename*` per RFC 6266/RFC 8187 where needed. |
| Avoided mixing response `filename*` with multipart upload? | Yes; RFC 7578 has separate rules. |
| Is `Content-Length` accurate? | Present if length is known, matching actual content bytes; omitted rather than wrong if streaming unknown lengths. |
| Are `Content-Encoding` and Range consistent? | Validator/offsets tied to selected representation; no mismatched byte splicing. |
| Are HEAD and conditional GET supported cleanly? | HEAD has no body; `304` has no body; ETag/Last-Modified consistent. |
| Is Range supported if required by contract? | Returns `206`, `416`, and accurate `Content-Range`; knows when to return full `200`. |
| Are `multipart/byteranges` and `multipart/form-data` distinguished? | Parser and boundaries match the exact media type. |
| Does cache policy fit data sensitivity? | `public`/`private`/`no-store` chosen properly; never rely on `attachment` to block caching. |
| Does content negotiation include `Vary` when needed? | Yes, on `Accept`/`Accept-Encoding` whenever variants are selected. |
| Can browser fetch read `Content-Disposition` if needed? | CORS exposes header, without treating CORS as authorization. |
| Are active files protected? | Validation, `nosniff`, separate download origin/CSP as appropriate. |
| Are post-commit streaming errors handled? | Logging/tracing, integrity/retries, never injecting JSON mid-stream. |
| Tested end-to-end through proxies/CDNs? | Measured bytes, status, redirects, content coding, Range, and actual filenames. |

## Summary

**`Content-Type` states which media type the representation has; `Content-Disposition` advises the client how to handle the representation and suggests a filename.** `inline` typically suggests direct rendering, while `attachment` suggests downloading as an attachment. `filename` is the standard name; in **responses**, `filename*` enables Unicode names per RFC 6266/RFC 8187, whereas `multipart/form-data` request parts follow different rules under RFC 7578.

A solid download API does more than attach two headers. It must **authenticate and authorize per object**, choose verified media types, construct safe filenames, manage `Content-Length`/streaming, and handle `HEAD`, `Range`/`206`/`416`, `ETag`/`304`, caching, and redirects. If data could act as active content, add browser defense layers and avoid serving untrusted files from a privileged origin.

**Reference standards:** RFC 9110 (*HTTP Semantics*: representation, content, methods, range, conditional requests, status); RFC 9111 (*HTTP Caching*); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 6266 (*Use of the Content-Disposition Header Field in HTTP*); RFC 8187 (*Indicating Character Encoding and Language for HTTP Header Field Parameters*); RFC 7578 (*multipart/form-data*); RFC 9457 (*Problem Details for HTTP APIs*). For Spring Boot `ContentDisposition`/`Resource`, `curl`, browsers, and object storage/CDNs, test against the **exact deployed versions**.
