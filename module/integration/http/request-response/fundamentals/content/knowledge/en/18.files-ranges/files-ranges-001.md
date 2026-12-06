# Uploading Files Using Raw Binary Content and multipart/form-data

When an application sends a file to a server, there are two very common ways to structure the HTTP request: **placing the file's bytes directly into the request content (raw binary)**, or **packaging the file along with other fields as parts of a `multipart/form-data` body**. Both approaches transfer data over HTTP, but they differ significantly in body structure, data identification, client/server parsing, size limits, and API contract.

For example, a photo-sync application might use `PUT /v1/files/f-42` with the entire image content as the body. Meanwhile, a profile creation form typically sends `avatar`, `displayName`, and `description` simultaneously using `multipart/form-data`. Choosing the wrong approach can result in `400 Bad Request` due to a missing boundary, `415 Unsupported Media Type` due to the wrong media type, or the server reading the entire multipart package as if it were raw file bytes.

This lesson belongs to the **Files and Ranges** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. Within the HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections, understanding both upload approaches helps design requests properly, handle responses, caching/redirects, content negotiation, and transport errors, while also laying the groundwork for learning byte-range downloads (*Range*) and large file transfers.

After this lesson, you will be able to:

- Distinguish a **raw binary body** from a **multipart body containing multiple parts**.
- Read `Content-Type`, `Content-Length`, `Content-Disposition`, `boundary`, part headers, and the multipart closing delimiter accurately.
- Use `curl --data-binary`/`--upload-file` or `curl -F`, as well as `fetch` with `FormData`.
- Design Java/Spring Boot APIs that receive files via input streams or `MultipartFile` without arbitrarily storing client-supplied filenames.
- Apply size limits, authentication, authorization, content validation, error handling, and safe retries.

## 1. Both Are Uploads, Yet the Body Can Have Two Structures

HTTP has a **method**, **target URI**, **request fields**, and **content**. `Content-Type` describes the media type of the content. It does not replace the method or URL; the server must determine which endpoint handles which content type based on its contract.

| Criterion | Raw binary body | `multipart/form-data` |
|---|---|---|
| Overall structure | The body is typically the bytes of a single file/representation. | The body consists of **multiple parts** separated by a boundary. |
| Request-level `Content-Type` | Usually `application/octet-stream` or a specific type such as `image/png`. | `multipart/form-data; boundary=...`. |
| Filename and metadata | Usually in the path, query, or separate headers/API metadata. | Can appear in `filename` of `Content-Disposition` on a file part. |
| Other descriptive fields | Must be defined separately: query/headers/metadata resource or another request. | Can include additional parts such as text, JSON, or other files. |
| Server-side parser | Reads the content byte stream. | Multipart parser splits parts and exposes files/fields. |
| Size | Content equals the file bytes (if no representation transformation). | Total content equals file bytes **plus part overhead**. |
| Use cases | Replacing file content at an explicit URI, binary streams, direct uploads. | HTML forms, uploading an avatar with descriptive fields, multiple files in one request. |

```mermaid
flowchart TD
    A[Client wants to upload] --> B{What does the body need to carry?}
    B -->|A single file byte stream| C[Raw binary content]
    B -->|File plus form fields or multiple files| D[multipart/form-data]
    C --> E[Endpoint reads InputStream / raw body]
    D --> F[Multipart parser splits parts]
    E --> G[Authenticate, authorize, validate size and content]
    F --> G
    G --> H[Store safely and return final HTTP response]
```

**Crucial distinction:** a server cannot use `@RequestBody byte[]` and expect it to automatically understand that it contains multipart `file`, `description`, and `tags` fields. Conversely, if a client sends raw PDF bytes to an endpoint that only accepts multipart, the parser will not find a part named `file`.

## 2. Raw Binary Upload: The Body Is the File Bytes

### 2.1. A Minimal 3-Byte Request

Suppose the file `hello.txt` contains exactly three ASCII bytes `ABC`. A client can replace the resource content at URI `/v1/files/f-42` with:

```http
PUT /v1/files/f-42 HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Content-Length: 3

ABC
```

In this example:

- `PUT` requests creating or replacing the state of the target resource according to the endpoint's semantics.
- `/v1/files/f-42` identifies the resource, **not** a filename inside the body.
- `Content-Type: application/octet-stream` indicates the content consists of generic data bytes; the server may require a more specific type.
- `Content-Length: 3` means **3 bytes**, not 3 "Unicode characters" in general.
- The body after the blank line is **`ABC`**, with no boundary or part headers.

If the resource is newly created successfully via PUT, the server may return **`201 Created`**; if the existing resource content is replaced successfully, the server may return **`200 OK`** or **`204 No Content`** depending on the response. An example of a successful replacement:

```http
HTTP/1.1 204 No Content

```

`204` is a final response **containing no response content**. If the implementation uses an ETag mechanism, the client can use the validator to make subsequent modifications conditional, though the server must not issue a validator for a successful PUT in a way that contradicts HTTP rules regarding representation transformations.

> When viewing HTTP blocks as plain text, remember that HTTP/1.1 on the wire uses CRLF between lines. The three-byte example above is a complete illustration of content byte count; HTTP tools will frame the request according to actual wire rules.

### 2.2. Why `application/octet-stream` Is Not the Name of Every File

`application/octet-stream` is a generic binary media type used when a specific type is unknown or not declared. However, if the API contract supports a well-defined type, the client can send:

```http
PUT /v1/images/i-7 HTTP/1.1
Host: api.example.test
Content-Type: image/png

[actual PNG bytes, not shown here]
```

This is a **logical snippet omitting framing**, not a complete byte stream. `Content-Type: image/png` is merely the **sender's declaration**. The server still needs to verify the actual content type, safety, and endpoint policy; renaming `virus.exe` to `image.png` or sending an `image/png` header does not turn the data into a PNG image.

If the client sends a media type not supported by the endpoint, the server may return **`415 Unsupported Media Type`**. If the media type is appropriate but the file is corrupted or violates business rules, the appropriate status may be `400` or `422` per the contract, not necessarily `415`.

### 2.3. Where Do Identifiers, Filenames, and Metadata Live?

A raw body **has no embedded metadata fields**. The API must specify where other information resides:

```http
PUT /v1/users/u-42/avatar HTTP/1.1
Host: api.example.test
Content-Type: image/jpeg
If-Match: "avatar-v6"

[JPEG image bytes]
```

The example above is a **logical snippet** that omits `Content-Length`/framing. The resource is user `u-42`'s avatar, the media type is described by the header, and `If-Match` is an HTTP precondition to prevent accidentally overwriting another version.

If the application needs an original filename or description, it can:

- Use a separate metadata endpoint/resource.
- Define application-level fields/queries for short, non-sensitive data.
- Use multipart instead of raw when multiple fields must be sent together.
- Use a contract that creates a resource via POST first, then PUTs bytes to the returned URL.

Do not prepend JSON metadata to the start of a raw byte stream and guess where the JSON ends unless that is **an explicitly documented custom payload format**. Standard systems will not understand such concatenation automatically.

### 2.4. `PUT` vs. `POST` When Sending Raw Binary

**Both PUT and POST can carry binary content.** The main difference is **method semantics**, not "PUT is raw, POST is multipart."

| Design | Intent | Notes |
|---|---|---|
| `PUT /v1/files/f-42` + raw bytes | Client knows the URI and wants to create/replace the target resource. | PUT is idempotent in its **intended effect**; requires authorization and precondition checks. |
| `POST /v1/files` + raw bytes | Server generates a new ID or processes bytes per contract. | POST is not idempotent by default; consider deduplication mechanisms when retries are needed. |
| `POST /v1/files` + multipart | Server receives a file and form metadata, creating a new resource. | Common for HTML forms, though not mandatory for POST. |
| `PUT /v1/files/f-42` + multipart | API replaces/updates using a multi-part body per contract. | Can be designed, but semantics must be clearly documented. |

Note that a `PUT` request can fail with `412 Precondition Failed` when `If-Match` does not match, regardless of whether the body is raw or multipart. **Media type does not determine idempotency.**

## 3. `multipart/form-data`: A Body Composed of Parts

### 3.1. Why Is Multipart Needed?

A profile creation form might contain these fields:

- `displayName`: display name as text;
- `avatar`: bytes of a JPEG image;
- `note`: an introduction;
- `attachments`: one or more files.

Rather than asking clients to invent a custom format to concatenate these items, `multipart/form-data` uses the MIME multipart format with a **boundary** declared in the request `Content-Type`. Each part has its **own headers** (at minimum `Content-Disposition` per form-data usage) and its own content.

### 3.2. Reading a Multipart Body Line by Line

The following example illustrates only the **MIME structure inside the body**. In a complete HTTP/1.1 transmission, the client must also frame it with an appropriate `Content-Length` or valid framing mechanism; line breaks in multipart on the wire use CRLF.

**Request headers declaring the boundary:**

```http
POST /v1/profiles HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=DemoBoundary42

```

**Corresponding body:**

```text
--DemoBoundary42
Content-Disposition: form-data; name="displayName"

An
--DemoBoundary42
Content-Disposition: form-data; name="avatar"; filename="photo.txt"
Content-Type: text/plain

ABC
--DemoBoundary42
Content-Disposition: form-data; name="note"

Test avatar image
--DemoBoundary42--
```

This is a **text and text-file example so it can be inspected easily**. With a real JPEG image, the part's content contains binary bytes, not the literal characters `ABC`.

| Line / component | Role |
|---|---|
| `Content-Type: multipart/form-data; boundary=DemoBoundary42` | Specifies how to split parts for the **entire request**. |
| `--DemoBoundary42` | Opening delimiter for a part: `--` prefix + boundary. |
| `Content-Disposition: form-data; name="displayName"` | Form part named `displayName`. |
| Blank line | Separates the **part headers** from the **part content**. |
| `name="avatar"; filename="photo.txt"` | Part is field `avatar` with a client-declared filename. |
| `Content-Type: text/plain` inside a part | Media type **of that specific part**, not of the entire request. |
| `--DemoBoundary42--` | **Closing** delimiter signaling the end of the multipart body. |

It is important to distinguish:

1. **Request-level `Content-Type`**: `multipart/form-data; boundary=...`.
2. **Part-level `Content-Type`**: e.g., `image/png` or `text/plain`.
3. **Part-level `Content-Disposition`**: `form-data`, `name`, and optionally `filename`.

`boundary` must match the actual delimiters. An arbitrary string in the header that does not appear properly in the body will prevent the multipart parser from splitting the parts.

### 3.3. Boundary Syntax and Termination

With `boundary=DemoBoundary42`, the part-opening delimiter is `--DemoBoundary42`, and the closing delimiter is `--DemoBoundary42--`. **The leading `--` on the delimiter line is not part of the `boundary` parameter value.**

The boundary must be chosen so that it **does not accidentally appear as a valid delimiter within the content**. HTTP/form client libraries usually generate suitable boundaries and handle escaping/packaging. Manually concatenating strings is error-prone with CRLF, hyphens, or boundary values.

If the boundary contains characters that require quoting under parameter syntax, the client must use valid `Content-Type` syntax. Do not guess the boundary by splitting on `=` while ignoring quoted values.

### 3.4. `Content-Disposition`: Field Name and Filename

In `multipart/form-data`, each part must have `Content-Disposition: form-data` with a `name` parameter. A part containing a file usually has `filename`, for example:

```text
Content-Disposition: form-data; name="files"; filename="report.pdf"
Content-Type: application/pdf
```

Meaning:

- `name="files"`: field name in the **form/API contract**.
- `filename="report.pdf"`: filename **supplied by the client**, usually only for display or metadata storage.
- `Content-Type: application/pdf`: media type **declared for the part**.

Never trust `filename` to construct paths directly on the server. A malicious client could declare `filename="../../config.yml"` or use Unicode characters, path separators, reserved names, or excessively long strings. The server should generate its **own storage key**, sanitize/normalize the display name, cap its length, and strip path components.

RFC 7578 notes filename encoding considerations, including possible percent-encoding and inconsistent behavior across clients. In particular, the RFC 5987 `filename*` extension parameter **is not used in `multipart/form-data` per RFC 7578**; do not build a new parser assuming all browsers will send it.

### 3.5. Text Parts, JSON Parts, and Multiple Files

A multipart body can carry plain text data or other parts such as JSON:

```text
--DemoBoundary42
Content-Disposition: form-data; name="metadata"
Content-Type: application/json

{"title":"Report","category":"quarterly"}
--DemoBoundary42
Content-Disposition: form-data; name="file"; filename="report.pdf"
Content-Type: application/pdf

[actual PDF bytes]
--DemoBoundary42--
```

This remains a **body illustration**, not a complete byte stream. When a JSON part has `Content-Type: application/json`, the application needs a parser and contract for that part; not every framework binds text parts and file parts the same way.

**Multiple files in one field** are typically represented by **multiple parts with the same `name`**, such as two parts both having `name="files"` with different `filename` values. RFC 7578 allows duplicate part names; part order may be meaningful to the application and should not be automatically collapsed in a way that drops elements. Naming a field `files[]` is a **convention of certain frameworks/clients**, not a requirement of MIME or HTTP.

### 3.6. Text Charsets and Some Specification Limits

For a text part, `Content-Type: text/plain; charset=UTF-8` can help the server interpret the bytes. RFC 7578 also describes the `_charset_` mechanism for certain scenarios setting the default charset of text parts.

Do not assume "every text part is definitely UTF-8" unless the client and server have an explicit contract, and do not use `Content-Transfer-Encoding: base64` as a default requirement for uploads over HTTP. Under RFC 7578, `Content-Transfer-Encoding` is considered **deprecated** in the context of HTTP supporting 8-bit/binary byte transmission.

## 4. Comparing Actual Bytes and Request Size

For a 3-byte raw upload:

```text
Content-Type: application/octet-stream
Body = ABC
=> request content = 3 bytes
```

For multipart containing one `ABC` file part, **request content is no longer just 3 bytes**. It includes:

```text
--DemoBoundary42
Content-Disposition: form-data; name="file"; filename="hello.txt"
Content-Type: text/plain

ABC
--DemoBoundary42--
```

The delimiters, `Content-Disposition`, part `Content-Type`, CRLFs, and file bytes all count toward the **total body size**. Therefore:

- A **5 MiB per-file** limit differs from a **6 MiB total-request** limit.
- Two 4 MiB files exceed a 6 MiB total even though each file is under 5 MiB.
- If a 5 MiB file hits the exact per-file threshold, the multipart body is usually **larger than 5 MiB** because of overhead.
- If the server checks `Content-Length`, it must account for **total framed content bytes**, not just the file size returned by Java's `MultipartFile.getSize()`.

HTTP `Content-Length`, when present, is the **byte length of the request content** of the encoded/transmitted body—not character count and not item count. If a client sends HTTP/1.1 using `Transfer-Encoding: chunked`, total content may become known incrementally while reading. With HTTP/2 and HTTP/3, content is carried by DATA frames instead of HTTP/1.1 chunked transfer coding.

**The server must enforce limits on bytes actually received while streaming**, rather than trusting only the caller-declared `Content-Length`. Compressed content can expand into very large data upon decompression, so limits are needed for both **pre- and post-decoding** data, nesting depth, part count, and internal item count.

## 5. `curl`: Sending Raw Binary and Multipart Correctly

The commands below illustrate with `./report.pdf` or `./avatar.png` present on the local practice machine and a test server at `http://localhost:8080`. If the file or endpoint does not exist yet, the command may fail; the goal is to understand the **generated request**, not to claim a hypothetical API is already deployed. Use only test tokens and redact credentials if sharing traces.

### 5.1. Raw Binary with `--data-binary`

```bash
curl --http1.1 -i -v \
  -X PUT \
  -H 'Content-Type: application/pdf' \
  --data-binary @./report.pdf \
  'http://localhost:8080/v1/files/f-42'
```

`--data-binary @./report.pdf` tells curl to read the **raw bytes of the file** and send them directly as content. `-X PUT` sets the method to PUT; if you only use `--data-binary` without specifying a method, curl typically chooses POST.

The request body is the PDF bytes, **with no** boundary or `Content-Disposition`. The server must expose an endpoint accepting `application/pdf` or corresponding raw bytes. If the endpoint only accepts `multipart/form-data`, the same body may be rejected with `415`.

**Do not use `-d "$(cat file)"` or pass binary bytes via shell strings** to upload binary data. `NUL` bytes, newlines, encoding, or shell limits can alter the data.

### 5.2. Raw Binary with `--upload-file`

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: application/pdf' \
  --upload-file ./report.pdf \
  'http://localhost:8080/v1/files/f-42'
```

With HTTP URLs, `--upload-file` (or `-T`) typically uses **PUT** to send the file content. The difference from `--data-binary` lies in how curl configures the upload and streaming, not in any new "upload" media type in HTTP.

Inspect the trace to verify the method, `Content-Type`, `Content-Length` or framing, and final response. Do not assume every POST file-creation endpoint accepts PUT.

### 5.3. Multipart with `-F`/`--form`

```bash
curl --http1.1 -i -v \
  -F 'description=Quarterly report' \
  -F 'file=@./report.pdf;type=application/pdf' \
  'http://localhost:8080/v1/files'
```

`-F` instructs curl to build a **`multipart/form-data`** request. It automatically generates the boundary, each part, and `Content-Disposition`. `file=@./report.pdf` means **read the file from disk as a file part**; `type=application/pdf` attaches the media type to the **file part**. `description=...` is a text form part.

Do not manually add:

```text
Content-Type: multipart/form-data
```

while omitting `boundary`. Manually setting a request-level `Content-Type` that does not match the boundary curl actually sends will prevent the server from parsing it. Usually, let `curl -F` generate the appropriate header.

### 5.4. Multiple Files in the Same Field

```bash
curl --http1.1 -i \
  -F 'files=@./report-a.pdf;type=application/pdf' \
  -F 'files=@./report-b.pdf;type=application/pdf' \
  -F 'category=finance' \
  'http://localhost:8080/v1/files/batch'
```

Two `-F 'files=...'` options create two parts sharing `name="files"`. If the backend declares an array/list parameter `files`, it can process both depending on the framework. This is not a raw body consisting of two files concatenated without a delimiter.

### 5.5. JSON Metadata in Multipart

```bash
curl --http1.1 -i \
  -F 'metadata={"title":"Report","category":"finance"};type=application/json' \
  -F 'file=@./report.pdf;type=application/pdf' \
  'http://localhost:8080/v1/files/with-metadata'
```

`metadata` here is a **JSON part** with `Content-Type: application/json`. A controller can bind that part separately to a DTO. This differs from:

```http
POST /v1/files/with-metadata HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"metadata":{},"file":"..."}
```

The JSON request below is **a different media type** and is only supported if the API defines how files are encoded inside JSON (e.g., base64 or a URI reference). Base64 increases size and parsing overhead; it does not appear automatically just because there is a field named `file`.

### 5.6. A Common Source of Confusion: `--form` vs. `--data-binary`

| Invocation | Body curl generates | What the endpoint must support |
|---|---|---|
| `--data-binary @./report.pdf` | Raw PDF bytes. | `application/pdf` or raw byte contract. |
| `-F 'file=@./report.pdf'` | Multipart body containing file part `file`. | `multipart/form-data`. |
| `-F 'file=<./report.pdf'` | File is read as a **field value**, not a file upload part with `filename` in the same way `@` does. | Form field semantics of the API; not a file part by default. |
| `-F 'description=Hello'` | Text form part. | Field name `description`. |

To know what the server actually receives, inspect the **request-level `Content-Type`**, part headers (if any), and the endpoint's handler configuration. Do not just look at the filename on the client machine.

## 6. Browsers: `FormData` and `fetch`

On the web, browsers provide `FormData` to construct multipart bodies. JavaScript example:

```javascript
const fileInput = document.querySelector("#avatar");
const file = fileInput.files?.[0];
if (!file) {
  throw new Error("No file selected");
}

const form = new FormData();
form.append("displayName", "An");
form.append("avatar", file, file.name);

const response = await fetch("/v1/profiles", {
  method: "POST",
  body: form
});

if (!response.ok) {
  throw new Error("Upload failed: " + response.status);
}
```

**Do not manually set `Content-Type: multipart/form-data` when sending `FormData` with `fetch`.** The browser needs to generate the boundary and append it to the header; writing a generic header without a boundary causes the request header and body to mismatch.

To send raw bytes from the browser when the API supports it:

```javascript
const fileInput = document.querySelector("#avatar");
const file = fileInput.files?.[0];
if (!file) throw new Error("No file selected");

const response = await fetch("/v1/users/u-42/avatar", {
  method: "PUT",
  headers: { "Content-Type": file.type || "application/octet-stream" },
  body: file
});

if (!response.ok) throw new Error("Upload failed: " + response.status);
```

Here the body is the `File` object, which the browser transmits as byte content; there is no `name="avatar"` part. `file.type` is a client-side property, **not reliable proof of the file's actual type**.

### 6.1. CORS and Credentials

When a website at `https://app.example.test` uploads to `https://api.example.test`, this is a **cross-origin** request. The browser may perform a CORS preflight depending on the method and actual headers, such as `PUT`, `Authorization`, or media types not in the CORS-safelisted group.

`multipart/form-data` does not automatically prove that the request is allowed to read a cross-origin response or is exempt from CSRF. With session cookies, the backend must check permissions and apply appropriate CSRF protection rather than relying solely on CORS. `curl` can send the same request, yet **does not enforce browser CORS policy**.

If the application uses a bearer token in `Authorization`, transmit it over HTTPS and configure CORS/preflight properly; do not place tokens into filenames, URL queries, or public metadata.

## 7. Java/Spring Boot: Receiving a Raw Body

For raw uploads, a Spring MVC endpoint can receive request content as a stream instead of forcing the entire file into a `byte[]`. For large files, **streaming** generally avoids holding the whole content on the heap.

Example illustrating reading up to **10 MiB** based on actual received bytes:

```java
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.io.InputStream;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/v1/files")
class RawFileController {
    private static final long MAX_BYTES = 10L * 1024 * 1024;
    private final FileStorage storage;

    RawFileController(FileStorage storage) {
        this.storage = storage;
    }

    @PutMapping(path = "/{fileId}",
                consumes = "application/octet-stream")
    ResponseEntity<Void> replace(
            @PathVariable String fileId,
            HttpServletRequest request) throws IOException {

        // Assumes authentication/authorization already checked before calling storage.
        try (InputStream in = request.getInputStream()) {
            storage.replaceFromStream(fileId, in, MAX_BYTES);
        } catch (FileLimitExceededException ex) {
            throw new ResponseStatusException(
                    HttpStatus.PAYLOAD_TOO_LARGE,
                    "File exceeds the allowed size");
        }
        return ResponseEntity.noContent().build();
    }
}
```

`FileStorage` and `FileLimitExceededException` are **application-defined components**, not built-in Spring classes. `replaceFromStream` must **count bytes while reading**, verify the file type, and write to a safe staging area, replacing the target resource only once the upload is complete and valid. If the limit is exceeded or the transfer is interrupted mid-way, abort the session and clean up temporary data; never let a partial file become a completed resource.

Bounded reading logic in the storage layer can follow this pattern:

```java
long total = 0;
byte[] buffer = new byte[8192];
int n;
while ((n = input.read(buffer)) != -1) {
    if (n > maxBytes - total) {
        throw new FileLimitExceededException();
    }
    total += n;
    // Write exactly n bytes to a staging object/temp file; do not buffer everything in RAM.
}
// Publish the object only after all checks pass.
```

This is **Java pseudocode for the stream-processing portion**, where `input`, `maxBytes`, the output destination, and the exception are provided by the storage layer. A real implementation must combine transactional/atomic moves, checksums, access control, cleanup, and race-condition protection.

### 7.1. Can `@RequestBody byte[]` Be Used?

Yes. Spring can bind a raw body to `byte[]` when the endpoint and converter support it. However, if bodies can reach tens or hundreds of MiB, that approach easily allocates large amounts of RAM; bounded streaming or direct-to-storage is a more suitable design.

**Not every request going through `HttpServletRequest.getInputStream()` bypasses buffering in proxies or containers.** A CDN or ingress may already receive/spool the entire body; a byte counter in the service is still necessary, though it does not replace limits at earlier hops.

## 8. Java/Spring Boot: Receiving Multipart with `MultipartFile`

Spring MVC supports multipart binding when the multipart resolver/container is properly configured. Example:

```java
import java.io.IOException;
import java.net.URI;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

record UploadResult(String id, String originalName) {}

@RestController
@RequestMapping("/v1/files")
class MultipartFileController {
    private final FileStorage storage;

    MultipartFileController(FileStorage storage) {
        this.storage = storage;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<UploadResult> upload(
            @RequestPart("file") MultipartFile file,
            @RequestParam("description") String description)
            throws IOException {

        // Original filename is untrusted data; only store metadata
        // after normalizing it for display.
        String clientFilename = file.getOriginalFilename();
        UploadResult saved = storage.saveMultipart(
                file.getInputStream(),
                file.getSize(),
                file.getContentType(),
                clientFilename,
                description);
        return ResponseEntity
                .created(URI.create("/v1/files/" + saved.id()))
                .body(saved);
    }
}
```

`FileStorage` and `UploadResult` in the example represent the application contract. `getOriginalFilename()` may return `null` or values containing paths/unusual characters; the response `originalName` should reflect only a safely sanitized name. `getContentType()` reflects the **media type declared by the request**, not the result of verifying the file bytes.

**Must be added in a real application:** authentication/authorization, quota checks, real file-type verification, malware scanning, extension policy, metadata handling, temporary storage, and error handling. Never pass `file.getOriginalFilename()` directly as a path inside an upload directory.

### 8.1. Separate JSON Part with `@RequestPart`

If the client sends a JSON `metadata` part alongside a file part, the controller might look like:

```java
record FileMetadata(String title, String category) {}

@PostMapping(
    path = "/with-metadata",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE
)
ResponseEntity<UploadResult> uploadWithMetadata(
        @RequestPart("metadata") FileMetadata metadata,
        @RequestPart("file") MultipartFile file)
        throws IOException {
    // Apply appropriate validation to metadata and file.
    // Return response after saving the file per application rules.
    return storage.saveWithMetadata(metadata, file);
}
```

The snippet above illustrates a **method inside a controller that has `storage`**, not a standalone compilable class. The client must send the `metadata` part with the proper `Content-Type` (typically `application/json`) so the converter can deserialize it; a plain text field is not automatically equivalent to a JSON part with the right media type.

### 8.2. Configuring Multipart Limits

Spring Boot 3 example:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 12MB
```

These two limits **are different**: a file may be under 10 MB while the sum of all parts plus overhead exceeds 12 MB. They **do not automatically impose a general limit on raw `application/octet-stream` or JSON bodies**. Values like `MB` are interpreted by `DataSize` configuration according to Spring's rules; when publishing an API, state units explicitly and test using byte counts.

`MaxUploadSizeExceededException` may be thrown when multipart processing exceeds limits; a handler can map it to **`413 Content Too Large`**. However, a proxy, gateway, or servlet container may reject the body before the Spring controller or advice runs, so not every case is guaranteed to pass through an exception handler.

### 8.3. Memory and Temporary Storage

`MultipartFile` does not guarantee that the entire file always resides in RAM or always on disk; behavior depends on the multipart resolver, container, and threshold/temp-file configuration. Even after the framework splits the parts:

- Avoid calling `file.getBytes()` for large files unless you truly need all bytes in memory.
- Use `getInputStream()` or `transferTo` appropriately, combined with limit and permission controls.
- The file may exist only for the duration of the request; persist it to the target store before the request finishes.
- Failed temporary files must be cleaned up properly; never publish unvalidated files.

## 9. Status Codes: Why Did an Upload Fail?

| Status | Appropriate scenario | What the client should do |
|---|---|---|
| **`201 Created`** | Server successfully created a new file resource. | Read `Location`/ID and continue using the new URI. |
| **`200 OK`** | Upload succeeded and returns a representation/metadata. | Read the response per contract. |
| **`204 No Content`** | Replacement/update succeeded without returning content. | Do not attempt to parse a JSON body from `204`. |
| **`202 Accepted`** | Server accepted the request for asynchronous processing. | Poll/track status; **do not treat the file as finished yet**. |
| **`400 Bad Request`** | Invalid multipart boundary, unparseable body, malformed request. | Check framing, boundary, part names, and part syntax. |
| **`401 Unauthorized`** | Missing or invalid credentials. | Handle challenge/login; do not retry a bad token indefinitely. |
| **`403 Forbidden`** | Not authorized to upload to the resource/folder. | Verify permissions; do not forge headers to bypass access control. |
| **`404 Not Found`** | Target path/resource does not exist or is hidden. | Verify the URI. |
| **`409 Conflict`** | State conflict or resource already exists per contract. | Fetch current state, rename/change ID, or resolve conflict. |
| **`412 Precondition Failed`** | `If-Match`/HTTP precondition mismatch. | Re-read ETag and perform conditional update. |
| **`413 Content Too Large`** | Content exceeds a hop or application limit. | Reduce size or split upload per contract. |
| **`415 Unsupported Media Type`** | Request `Content-Type` is not supported. | Switch to raw/multipart per contract; do not merely rename the file. |
| **`422 Unprocessable Content`** | Content is understood, yet instructions cannot be processed (e.g., file violates business rules). | Fix data and inspect specific error code. |
| **`429 Too Many Requests`** | Rate limit/frequency quota exceeded. | Respect `Retry-After` when present. |
| **`503 Service Unavailable`** | Service temporarily unable to handle requests. | Retry with backoff, considering idempotency and prior side effects. |

Do not conflate `413` with `415`. A 100 MiB request with the right media type may return **413**, whereas a 1 KiB raw PDF sent to a multipart-only endpoint may return **415**. Similarly, `202 Accepted` **does not confirm that virus scanning or post-processing has finished**.

### 9.1. `Expect: 100-continue` for Large Uploads

With HTTP/1.1, a client can send headers with `Expect: 100-continue` and wait for an interim `100 Continue` response before sending the body. A server or gateway can return a final `413` or `401` early if it already knows the request cannot be accepted:

```http
POST /v1/files HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=DemoBoundary42
Content-Length: 104857600
Expect: 100-continue

```

The block above shows only **request headers before the body**. `100 Continue` **is not final success**; the server can still reject the request after parsing multipart or inspecting the file. The client must not wait forever for `100`, and the server must still count actual received bytes even when `Content-Length` is declared.

### 9.2. Problem Details to Help Clients Understand Errors

An API can return `application/problem+json` per RFC 9457:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/file-too-large",
  "title": "File exceeds upload limit",
  "status": 413,
  "detail": "Maximum file size for this endpoint is 10 MiB.",
  "code": "FILE_TOO_LARGE"
}
```

This is a **logical response** omitting framing details. `code` is an **API-defined extension**, not a mandatory RFC 9457 field. Do not reflect internal paths, tokens, cookies, or raw file data in errors returned to clients.

## 10. Security When Receiving Files: More Than Parsing Multipart

Uploaded files are **untrusted data**, even when the user is authenticated and the request has a valid `Content-Type`.

### 10.1. Filenames and Paths

Do not write:

```java
// UNSAFE: originalFilename is client-controlled.
Path target = uploadDirectory.resolve(file.getOriginalFilename());
Files.copy(file.getInputStream(), target);
```

Instead, you must:

1. Generate a server-side **ID/storage key** rather than relying directly on `filename`.
2. Store `originalFilename` as metadata **after normalizing it for display**, never using it to control paths.
3. Enforce quotas and access permissions per account/tenant.
4. Store in a non-executable location and avoid serving uploaded content under a privileged application hostname.
5. If processing archives, defend against **path traversal/Zip Slip**, huge decompressed files, and excessive entry counts.

There is no need to preserve the original filename in a public `Location` if the API already assigns a stable ID.

### 10.2. Verifying Actual Content Type and Processing Limits

`Content-Type: image/png` or a part's `Content-Type: application/pdf` is only a declaration. Actual verification can include:

- An allowlist of media types and extensions **appropriate for the use case**.
- File signatures/magic bytes, format structure, and parser readability checks.
- Malware scanning/quarantine when required by data type and risk level.
- Limits on **raw bytes**, **decoded bytes**, archive nesting depth, file/part count, and name/metadata sizes.
- Per-user/per-tenant storage quotas and protection against filling temp disks.
- Automatic cleanup of temporary, failed, or expired uploads.

**Do not rely solely on magic bytes:** polyglot files, malicious metadata, or valid-yet-dangerous content can still exist. When serving files back to users, set an appropriate `Content-Type`, a safe `Content-Disposition`, and `X-Content-Type-Options: nosniff` where applicable to limit content-type misinterpretation.

### 10.3. Authentication, Authorization, CSRF, and CORS

An upload API requires authentication if the resource is not public, plus authorization checks **on the specific target**: user A must not be able to replace user B's avatar merely by knowing the URI. The API must verify the tenant and permissions after authenticating the token/cookie; a self-asserted `X-User-Id` is not sufficient.

For web apps using session cookies, uploads can be **state-changing** operations and need CSRF protection according to an appropriate model. CORS is a rule governing how browsers share cross-origin responses, **not an authentication mechanism**. Cross-origin uploads using Bearer tokens or custom headers may require preflight; the server must handle preflight and actual requests consistently without bypassing authorization.

### 10.4. Writing Content Atomically Without Creating Partial Files

A resilient processing flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant T as Staging / Quarantine
    participant S as Permanent Storage
    C->>A: Upload raw or multipart
    Note over A: Authenticate, authorize, and check quota
    A->>T: Stream bytes under limit
    Note over T: Verify hash/format/scan per policy
    alt Content is valid and eligible
        T->>S: Publish/commit object
        A-->>C: 201 Created or 200/204
    else Content is invalid or exceeds limit
        A->>T: Clean up temp file
        A-->>C: 400/413/415/422...
    end
```

The diagram illustrates a **reference design**; not every API requires a malware scanner or the exact same status codes. If `202 Accepted` is used for asynchronous processing, the client must track **processing status** rather than assuming immediate publication.

### 10.5. Hashes/Checksums and Protecting Against In-Transit Corruption

HTTPS protects data **on TLS hops** from unauthorized third parties, but it does not replace verifying that file content matches the exact bytes the application intends to store. SHA-256 can be computed on both client and server, or HTTP integrity fields such as **`Content-Digest`** per RFC 9530 can be used if supported by components and specified in the contract.

The client **must not simply supply a hash string and have it treated as verified**. The backend must recompute the digest over the actually received bytes (or bytes clearly defined across content coding), compare them, and finalize the resource only after verification. Digests detect altered bytes; they **do not replace authentication or digital signatures** when origin authenticity is required.

## 11. Large File Uploads: Streaming, Timeouts, and Retries

### 11.1. Do Not Load All Data into RAM

When files can be large, `byte[]` or reading the entire request into a string creates heavy heap and GC pressure. Streaming reads chunk-by-chunk with a bounded buffer, yet you must still:

- Enforce **total received byte** limits at the proxy/connector and in storage.
- Limit **post-decompression bytes** if `Content-Encoding` is present.
- Handle timeouts, client disconnects, disk-full conditions, and cleanup.
- Never publish an object until validation is complete.
- Control concurrent uploads, rate limits, and quotas.

In HTTP/1.1, `Transfer-Encoding: chunked` is a way of **framing request content**, not a protocol for resuming uploads at a byte offset. HTTP/2 and HTTP/3 use DATA frames on streams and also do not include built-in **resumable upload** semantics.

### 11.2. What If the Network Drops Mid-Upload?

A client sends a multipart POST and gets a connection error before a final response. The server might have:

- Not received the full body and deleted the temporary data.
- Finished saving the file while the final response failed to reach the client.
- Saved bytes into staging and begun asynchronous processing.

Therefore, **do not blindly retry indefinitely** on a file-creating POST without a deduplication mechanism. A design may use an API-defined **idempotency key**, a client-generated resource ID with PUT, an upload-status query endpoint, or an upload session with offsets/part numbers and checksums.

`Range: bytes=...` is primarily for requesting **part of a representation when downloading with GET**. It **does not define** a protocol for sending parts of an upload. Similarly, attaching `Content-Range` to PUT does not create a universally interoperable "partial PUT"; chunked/resumable uploads require a dedicated protocol or endpoint contract.

### 11.3. Redirects and Replayable Upload Content

With `307 Temporary Redirect` or `308 Permanent Redirect`, HTTP requires **preserving the method** when following the redirect; resending a large body requires the client to have a replayable data source. With `303 See Other` after a resource-creating POST, the client typically performs a GET on the new URI to view the result.

Do not automatically forward bearer tokens, cookies, or private files to a **different origin** upon redirect without verifying the destination and policy. With a single-use stream, the client may be unable to replay the body; APIs and clients should handle redirects deliberately.

## 12. Verification Practices on Client and Server

A good test suite should run through the **real path** if a CDN/ingress is present, not just localhost. Scenarios to test:

| Test case | Raw binary | Multipart | What to verify |
|---|---|---|---|
| Small valid file | PUT/POST to right endpoint | File part with right name | Final 200/201/204; bytes stored accurately. |
| Empty body | 0 bytes | Empty file part or missing part | Clear contract handling: accepted or rejected. |
| Wrong request `Content-Type` | Send JSON to raw endpoint | Send raw to multipart endpoint | Usually `415` if media type unsupported. |
| Wrong or missing boundary | N/A | Send multipart body with mismatched header | Usually `400`/parser error; no partial file left behind. |
| File exceeding quota | Byte stream over limit | File part or total body over limit | Usually `413` and temp data cleaned up. |
| Multiple files in same field | Requires custom contract | Multiple `name="files"` parts | Part count, order, and metadata handled properly. |
| Malicious filename | Metadata per API | `filename="../../x"` | Cannot write outside upload area. |
| Spoofed media type | `Content-Type: image/png` with non-PNG bytes | Part `Content-Type` mismatches bytes | Validation independent of client claims. |
| Invalid token | Raw request | Multipart request | `401`/`403` per reason and file not published. |
| Mid-stream disconnect | Incomplete stream | Unterminated multipart | Temp data cleaned up; clear state. |
| Repeated identical request | PUT per contract/idempotency | POST risk of duplicates | Retry does not corrupt data or create unwanted duplicates. |

### 12.1. A Formula for Diagnosing a Failed Request

1. **Check method/URI:** does the endpoint expect raw `PUT` or multipart `POST`?
2. **Read request-level `Content-Type`:** binary type or `multipart/form-data; boundary=...`?
3. **If multipart, inspect parts:** does `name` match `@RequestPart`, is `filename` present/absent, are part media types and closing delimiter correct?
4. **Check bytes and framing:** `Content-Length`, streaming, total multipart size, per-file limit, and CDN/ingress/backend limits.
5. **Check security:** credentials, resource permissions, file signature, quota, and content policy.
6. **Read final status and response body:** `400`/`413`/`415`/`422`/`409`/`412` indicate different causes.
7. **Locate the error source:** a CDN/proxy may return an error before the Spring controller sees the request.
8. **If there is no status:** investigate DNS, TLS, timeouts, stream/connection resets, and check upload status before retrying.

### 12.2. What Should Logs Capture?

Example of **application-defined structured logging**:

```text
requestId=req-501
method=POST
target=/v1/files
requestContentType=multipart/form-data
partCount=2
receivedContentBytes=1049110
verifiedMediaType=application/pdf
storageObjectId=f-42
responseStatus=201
```

These values are illustrative only. Do not log full files, tokens, cookies, or unnecessary private filenames. If the application only sees the file after a proxy parses/buffers the request, **log at the appropriate hop** to identify which limit was hit. `verifiedMediaType` should appear only when the application has actually verified the format.

## 13. Practice Exercises and Answers

### Exercise 1 — Is the Body a File or Multipart?

Request:

```http
PUT /v1/files/f-42 HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Content-Length: 3

ABC
```

Is this a single-part multipart request?

**Answer:** **No.** The body contains 3 raw bytes `ABC` directly, with no `boundary`, `Content-Disposition`, or multi-part structure.

### Exercise 2 — Part Name and Filename

In `Content-Disposition: form-data; name="avatar"; filename="photo.png"`, what roles do `avatar` and `photo.png` play?

**Answer:** `avatar` is the **form field name** that the API binds to; `photo.png` is the **client-declared filename**, not a path the server is allowed to write to directly.

### Exercise 3 — Why Shouldn't the Browser Set Multipart Content-Type Manually?

A client uses `FormData` yet manually sets `Content-Type: multipart/form-data` without a boundary. What can happen?

**Answer:** The body contains browser-generated delimiters, while the header fails to declare the matching boundary, preventing the server from **parsing the parts**. Let the browser set `Content-Type` automatically when using `FormData`.

### Exercise 4 — Same File, Why Different Sizes?

A 5 MiB PDF file is uploaded via multipart. Why can the request's total `Content-Length` exceed 5 MiB?

**Answer:** A multipart body includes the file bytes plus **delimiters, CRLFs, part headers**, and other form parts. Per-file limits differ from total multipart request limits.

### Exercise 5 — `--data-binary` vs. `-F`

What is the difference between `curl --data-binary @./report.pdf` and `curl -F 'file=@./report.pdf'`?

**Answer:** `--data-binary` sends the file's **raw bytes** as request content; `-F` constructs a **multipart body** with a file part named `file`, `Content-Disposition`, and a boundary.

### Exercise 6 — Multiple Files

A client sends two `-F 'files=@...'` options both named `files`. Can the server receive both files?

**Answer:** **Yes**, if the endpoint/framework is defined to accept a list of parts with the same name. RFC 7578 allows multiple parts with the same `name`; there is no need to concatenate file bytes into a single part.

### Exercise 7 — Is a JSON Body Containing Base64 Multipart?

A client sends `Content-Type: application/json` and `{"file":"SGVsbG8="}`. Is this a multipart upload?

**Answer:** **No.** This is JSON with a string value; interpreting that string as base64 requires an explicit API contract. It has no `multipart/form-data`, `boundary`, or file part. Base64 also increases size and processing cost.

### Exercise 8 — Spoofed JPEG File

A client sets `filename="avatar.jpg"` and part `Content-Type: image/jpeg`, yet the content is a different format. Should the server trust that it is a JPEG?

**Answer:** **No.** Both filename and media type are caller declarations. The server must inspect actual bytes/format and enforce content policies before storing or serving it back.

### Exercise 9 — `401` When the Request Format Is Valid

A multipart request has a valid boundary and schema, but the bearer token has expired. Should `415` be returned?

**Answer:** **Not merely because of an invalid token.** That is an authentication issue, typically `401 Unauthorized` with an appropriate challenge; `415` pertains to an unsupported request media type or content coding.

### Exercise 10 — File Too Large

A file is 8 MiB and the API limits files to 5 MiB each. `Content-Type` is valid, yet the server returns `413`. Is there a contradiction?

**Answer:** **No.** A valid `Content-Type` does not guarantee the content fits within quotas. `413 Content Too Large` is appropriate when request content exceeds what the server allows; per-file limits and total body limits must be distinguished.

### Exercise 11 — Interrupted Upload

A client sends a file-creating POST and the connection drops before the final response. Can it immediately resend the POST and be certain no duplicate is created?

**Answer:** No. The server may have already finished saving the file even though the client never saw the final status. You need an **idempotency key** rule, an upload-status check, or a dedicated URI with PUT under an appropriate contract before retrying.

### Exercise 12 — Does `Range` Replace Resumable Uploads?

A client sends `Range: bytes=0-999` in a multipart POST expecting the server to automatically store the "first part" of the file. Does HTTP define this out of the box?

**Answer:** No. `Range` is normally used to request **part of a representation on GET**; it does not automatically define chunked uploads. A dedicated upload session, offset, part ID contract, or resumable mechanism is required.

### Exercise 13 — Two Spring Endpoints

Endpoint A uses `@PutMapping(consumes="application/octet-stream")` and reads `HttpServletRequest.getInputStream()`. Endpoint B uses `@PostMapping(consumes="multipart/form-data")` and `@RequestPart("file") MultipartFile`. A client wants to upload an avatar along with `displayName` in one request; which style should be chosen?

**Answer:** **B** is usually more convenient because the client can send both the file and text/JSON fields as parts. A is only suitable if the application handles metadata elsewhere or in a separate request.

### Exercise 14 — Should You Rely on `getOriginalFilename()`?

A controller writes a file to disk using `uploadDir.resolve(file.getOriginalFilename())`. What is the issue?

**Answer:** The filename is caller-controlled and may contain path separators or special names, leading to **path traversal or unintended overwrites**. Generate storage names from a server-side ID and keep the normalized filename as metadata.

## 14. Upload Endpoint Design Checklist

| Question | Clear expectation |
|---|---|
| Does the endpoint accept raw or multipart? | Contract explicitly states `Content-Type` and request structure. |
| Do method and URI match semantics? | POST creates new resources, PUT replaces/creates at an identified URI per contract; retries/preconditions are designed. |
| If multipart, are parts documented? | Field names, part media types, multiple files, metadata, and limits are all clear. |
| Does the client let its library generate the boundary? | Yes; do not manually set `Content-Type` without a boundary. |
| Are content length and framing handled properly? | Measure actual bytes received; never concatenate headers and bodies with arbitrary strings. |
| Are file size and request size limited separately? | Limits exist for each file, total multipart body, part count, and raw/decoded bytes. |
| Are authentication and authorization enforced on the target object? | Yes; do not trust caller-declared user IDs or filenames. |
| Are filename and content type verified? | Server-generated storage key, format validation, safe metadata. |
| Are incomplete uploads cleaned up? | Staging/quarantine area, commit after validation, cleanup on error. |
| Are viruses or malicious archives handled? | Policies match risk level, protecting against zip bombs and path traversal. |
| Are browser CSRF/CORS policies correct? | Browser restrictions are distinguished from authorization. |
| Are large files backed by a streaming/resume strategy? | Byte limits, timeouts, upload status, and safe retries are in place. |
| Does the client distinguish final status codes? | `201`/`202`/`204` vs. `400`/`413`/`415`/`422`. |
| Tested through production-like CDN/proxies? | Yes, because requests may be rejected before reaching the controller. |

## Summary

**Raw binary upload** places the file bytes directly into the HTTP request content; **`multipart/form-data`** is a structured media type consisting of multiple parts separated by a **boundary**, where each part has **`Content-Disposition`** and optionally its **own `Content-Type`**. Request-level `Content-Type` and part-level `Content-Type` operate at **two different scopes**.

Reliable uploads require more than picking `--data-binary` or `-F`. Client and server must agree on **method, URI, media type, part names, byte limits, status codes, and retry behavior**, while the backend enforces authorization, real content-type verification, filename safety, quotas, and atomic storage. **`Range`, chunked framing, and multipart uploads do not automatically provide resumability**; partial or resumable uploads after disconnects require an application-level protocol.

**Reference standards:** RFC 7578 (*Returning Values from Forms: multipart/form-data*); RFC 9110 (*HTTP Semantics*: methods, content, status codes, `Range`, conditional requests); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 9457 (*Problem Details for HTTP APIs*); RFC 9530 (*Digest Fields*). When implementing with Spring Boot, browser `fetch`/`FormData`, `curl`, and CDNs/ingress, verify behavior against the **exact software versions** and actual API contract.
