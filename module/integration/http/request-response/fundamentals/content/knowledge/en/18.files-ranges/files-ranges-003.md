# Content-Disposition, Field Names, and Supplied Filenames

When a browser uploads a file, the server may see `Content-Disposition: form-data; name="avatar"; filename="portrait.png"`. When the server serves a report for download, the client may see `Content-Disposition: attachment; filename="report.pdf"` in the **response**. Both use the name **Content-Disposition**, yet they sit in **different positions**, serve different purposes, and follow rules that must not be conflated.

In a `multipart/form-data` request, `name` tells the application which **form field** the part belongs to, while `filename` is the **sender-declared filename**. In an HTTP response, `Content-Disposition` typically advises the browser whether to display content directly or treat it as an attachment, while suggesting a filename for saving. **In neither case is reading `filename` alone sufficient to trust the file's format, origin, access permissions, or path.**

This lesson belongs to the **Files and Ranges** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module aims to give a complete understanding of the HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections, including caching, redirects, content negotiation, and transport errors. This lesson focuses on the **semantics, syntax, encoding, and trust boundaries** of `Content-Disposition` in both directions of file transfer.

After this lesson, you will be able to:

- Recognize `Content-Disposition` in a **part header inside a multipart body** and in an **HTTP response header**.
- Explain `form-data`, `attachment`, `inline`, and the parameters `name`, `filename`, and `filename*` in their proper contexts.
- Distinguish **field name** from **filename**, **media type** from **presentation**, and **caller-declared name** from server-side **storage key**.
- Send uploads with custom declared filenames using `curl` or browser `FormData`; build safe download responses in Spring Boot.
- Handle Unicode filenames, quoted-string parameters, duplicate fields, and risks of path traversal, header injection, and content sniffing.
- Diagnose parser errors, media type mismatches, permission failures, and download display header issues.

## 1. Two Contexts for the Same Field Name

`Content-Disposition` appears in MIME documents and in HTTP. When reading a request–response trace, identify **where the field appears** before interpreting it.

| Location | Common form | Primary meaning |
|---|---|---|
| **Part header in a `multipart/form-data` request** | `Content-Disposition: form-data; name="avatar"; filename="a.png"` | This part belongs to field `avatar`; the caller declared filename `a.png`. |
| **HTTP response header** | `Content-Disposition: attachment; filename="a.png"` | Server suggests treating the response as an attachment and suggests a save filename. |
| **HTTP response header** | `Content-Disposition: inline` | Server suggests displaying the representation directly, if client and policy permit. |

Example upload request:

```http
POST /v1/avatars HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=FormBoundary42

```

This request's body has one part:

```text
--FormBoundary42
Content-Disposition: form-data; name="avatar"; filename="a.txt"
Content-Type: text/plain

ABC
--FormBoundary42--
```

Example download response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Disposition: attachment; filename="a.txt"
Content-Length: 3

ABC
```

In the response, `Content-Disposition` is an **HTTP response header**, not inside a multipart part. In the request, the `Content-Disposition: form-data` line appears **after the boundary** inside the body; it is **not** an outer request header.

**Keep in mind:** using the same `filename="a.txt"` string does not make the two messages alike. A multipart request identifies **form data being uploaded**; an attachment response conveys a **handling hint for downloaded content**.

### 1.1. Content-Type and Content-Disposition Answer Different Questions

`Content-Type` describes **what kind of representation/content it is**, whereas `Content-Disposition` describes **how to present it or which field it binds to**, depending on context.

Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"

```

This snippet shows **response headers only**, omitting framing and the full body. `application/pdf` states the media type; `attachment` suggests downloading as a file rather than forcing the client to open the PDF in a tab. Changing `attachment` to `inline` still leaves the **media type as PDF**.

In a multipart request:

```text
Content-Type: multipart/form-data; boundary=FormBoundary42

--FormBoundary42
Content-Disposition: form-data; name="file"; filename="report.pdf"
Content-Type: application/pdf

[actual PDF bytes]
--FormBoundary42--
```

`Content-Type: multipart/form-data` describes the **entire request body**. The part's `Content-Type: application/pdf` describes the **file part**. `Content-Disposition: form-data` describes the **field and sender-declared filename**. Never swap these layers.

## 2. Reading a `Content-Disposition` in Multipart Accurately

### 2.1. `form-data` Is the Part's Disposition Type

RFC 7578 requires each `multipart/form-data` part to have `Content-Disposition: form-data` and an appropriate `name` parameter:

```text
Content-Disposition: form-data; name="displayName"
```

Here the part represents the `displayName` field. It **may contain only text**, not necessarily a file. If a file is included, the part normally adds `filename`:

```text
Content-Disposition: form-data; name="avatar"; filename="photo.png"
```

`form-data` does **not** mean "always save this file to disk," and `filename` is not a file-creation command. The multipart parser uses this header to assign data to application fields.

### 2.2. Field Name `name` Is Part of the API Contract

Suppose a Spring Boot controller declares:

```java
@PostMapping(
    path = "/v1/avatars",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE
)
ResponseEntity<Void> upload(
        @RequestPart("avatar") MultipartFile file) {
    // Process after authentication and file validation.
    return ResponseEntity.noContent().build();
}
```

This is an **illustrative method**, assuming imports and the controller are declared appropriately. `@RequestPart("avatar")` looks for a part with `name="avatar"`, not `filename="avatar.png"`. If the client sends:

```text
Content-Disposition: form-data; name="file"; filename="avatar.png"
```

then the **field name does not match** the `avatar` contract, even though the filename looks plausible. The framework may report a missing required part, typically a request/binding error.

| Value in part | Who defines it? | Where is it used? |
|---|---|---|
| `name="avatar"` | Frontend/API contract, sent by caller | Binds to an endpoint field or parameter. |
| `filename="avatar.png"` | Sent by caller or browser | Suggested original filename metadata, **not a trusted storage key**. |
| `Content-Type: image/png` | Declared by caller for the part | Hint for parser/media-type validation, **not proof of content**. |
| Part bytes | Sent by caller | Actual data that must be bounded, validated, and safely stored. |

### 2.3. Quoted-Strings and Semicolons in Filenames

The `name` and `filename` parameters follow HTTP/MIME syntax; when a value contains delimiters, proper quoting is required.

For example:

```text
Content-Disposition: form-data; name="file"; filename="quarter;final.txt"
```

The `;` **inside quotes** belongs to the filename value, not a new parameter. Manually parsing with `header.split(";")` and taking the third element will break in these cases.

Inside a quoted-string, quotes and backslashes also follow specific escaping rules. Let a maintained MIME/multipart library parse `Content-Disposition`; never use naive regexes to split values coming from the Internet.

### 2.4. Case Sensitivity and Field Names

The HTTP field name `Content-Disposition` is handled case-insensitively per HTTP rules, whereas **the `name` parameter value is form data**. APIs should treat `avatar` and `Avatar` as two distinct field names unless the contract explicitly specifies normalization.

Do not apply "HTTP headers are case-insensitive" to **form field names inside a part**. Form field names belong to the payload, not to HTTP field names.

## 3. `filename` Is Caller-Supplied Data, Not Verified Fact

A browser or application can include a filename in `filename`. Yet the actual file does not necessarily have the path, extension, or data type implied by that string.

### 3.1. Clients Can Customize `filename`

`curl` example:

```bash
curl --http1.1 -i \
  -F 'avatar=@./photo-source.png;filename=profile.png;type=image/png' \
  'http://localhost:8080/v1/avatars'
```

`photo-source.png` is the file path **on the client machine**. `profile.png` is the name **declared in the part**. The two values can differ, and the server should never expect to know the real path on the client machine.

In a browser, `FormData.append` also lets you override the suggested filename:

```javascript
const fileInput = document.querySelector("#avatar");
const file = fileInput.files?.[0];
if (!file) throw new Error("No file selected");

const form = new FormData();
form.append("avatar", file, "profile.png");

const response = await fetch("/v1/avatars", {
  method: "POST",
  body: form
});
```

The browser builds `multipart/form-data`, generates a boundary, and sends a part `name="avatar"` with the supplied filename `profile.png`. Do not manually set `Content-Type: multipart/form-data` when sending `FormData`, because the browser must append the boundary itself.

### 3.2. `filename` Does Not Prove What the File Is

A caller can send:

```text
Content-Disposition: form-data; name="avatar"; filename="profile.png"
Content-Type: image/png

[actual bytes that are not PNG]
```

Both `filename` and part `Content-Type` are caller-controlled metadata. The server must check:

- Actual bytes and format structure, not just the extension.
- File size, post-decompression limits, and part count.
- Authorization to upload to the corresponding resource/tenant.
- Malware scanning/quarantine if required by policy.
- Safe storage key and safe file-serving location.

**Never make authorization or trusted content-type decisions solely from `filename`.** Many formats can carry actual content different from their name/extension.

### 3.3. `filename` Can Be Missing or Empty

| Part form | What can be known | What cannot be concluded |
|---|---|---|
| `name="description"`, no `filename` | A part that declares no filename. | Does not prove the content is strictly text. |
| `name="file"; filename=""` | Caller sent an empty filename. | Cannot conclude a valid file was selected. |
| `name="file"; filename="empty.txt"` with 0 bytes | A part with a filename and empty content. | Not equivalent to a missing part. |
| No part `name="file"` | The file field is absent. | Distinct from a present-but-empty part. |
| `name="file"; filename="../../x"` | Caller declared an unusual name/path. | Must never be used as a storage path. |

The API must specify whether the field is required, whether empty files are accepted, and how missing or empty filenames are handled. `MultipartFile.isEmpty()` must be interpreted alongside business rules, not as a universal substitute for checking missing parts.

### 3.4. Why Can a Filename Contain Path Separators?

Non-browser HTTP clients can craft arbitrary multipart bodies. One could declare:

```text
Content-Disposition: form-data; name="file"; filename="../../private/config.yml"
```

Some browsers may send only the basename for user-selected files, but the server **must not rely on that assumption** for security: any HTTP client can send whatever string the parser accepts.

The server must never do:

```java
// UNSAFE: filename is caller-controlled data.
Path target = uploadDir.resolve(file.getOriginalFilename());
Files.copy(file.getInputStream(), target);
```

This can cause path traversal, file overwrites, OS-reserved name issues, or encoding problems. The safe strategy is to **generate a server-side ID/storage key**, limit/normalize the display name, check permissions, and confine storage to an allowed area.

## 4. Multiple Parts with the Same `name` vs. Multiple Filenames

In `multipart/form-data`, **multiple parts can share the same field name**. For example, two files sent for the `files` field:

```text
--FormBoundary42
Content-Disposition: form-data; name="files"; filename="a.txt"
Content-Type: text/plain

AAA
--FormBoundary42
Content-Disposition: form-data; name="files"; filename="b.txt"
Content-Type: text/plain

BBB
--FormBoundary42--
```

These are **two distinct parts**: sharing `name="files"`, with two `filename` values and two separate payloads. The server can bind them to a `List<MultipartFile>` or array if supported by the contract and framework. Reading only the first or last part risks losing data.

### 4.1. Repeated Field Names That Are Not Files

```text
--FormBoundary42
Content-Disposition: form-data; name="tag"

java
--FormBoundary42
Content-Disposition: form-data; name="tag"

http
--FormBoundary42--
```

Two `tag` parts can be interpreted as a list of two values. Field names and part ordering may matter to the application; avoid collapsing them into a single-value-per-key map if the contract requires repeated data.

Conversely, for a **single-value** field like `visibility`, a request containing both `visibility=private` and `visibility=public` needs an explicit policy: reject duplicates or apply a documented rule. Differences in how proxies, WAFs, and backends handle duplicates can become security flaws.

### 4.2. `files[]` Is a Convention, Not an RFC Requirement

Some frameworks/web forms use `files[]` to hint at a list. However, RFC 7578 does not require a `[]` suffix. For an API expecting `name="files"`, clients must use the published field name, or the backend must explicitly support both variants.

Do not confuse `filename="a.txt"` and `filename="b.txt"` with creating **two form field names**; the field name remains `files`.

## 5. Unicode and Filename Encoding: Upload and Download Are **Not the Same**

This is an easy area to confuse when reading HTTP specs. There are **two distinct rule sets** to separate:

1. **`multipart/form-data` request parts** are governed by RFC 7578.
2. **HTTP response `Content-Disposition`** for download/inline is governed by RFC 6266.

### 5.1. In `multipart/form-data`: Do Not Use `filename*` per RFC 7578

RFC 7578 notes that filenames can appear in `filename`, including certain ways of representing non-ASCII characters such as **percent-encoding UTF-8 bytes** where appropriate.

For instance, a client might encounter:

```text
Content-Disposition: form-data; name="file"; filename="b%C3%A1o-c%C3%A1o.pdf"
```

This is only an **illustrative representation**. Not all browsers/frameworks send, receive, or decode Unicode filenames identically; applications must test real clients and establish clear policies.

**Important:** RFC 7578 states that **the `filename*` parameter defined in RFC 5987 is not used in `multipart/form-data`**. Therefore, do not write an upload parser assuming `filename*=UTF-8''...` is mandatory or standard for all parts. Unicode interpretation must rely on compatible parsers and contracts rather than copying download syntax onto uploads.

### 5.2. In HTTP Responses: `filename*` Is the Supported Mechanism

For **response `Content-Disposition`**, RFC 6266 allows both `filename` and `filename*`. `filename*` uses extended parameter encoding for non-ASCII characters (per RFC 5987, updated by RFC 8187).

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf

```

This shows only the **response header section**, omitting body/framing. `filename="bao-cao.pdf"` is an ASCII-only fallback name; `filename*` suggests the UTF-8 name **`báo-cáo.pdf`**. For clients supporting `filename*` per spec, when both parameters are present, the client **should prefer `filename*`** under RFC 6266 rules.

In `filename*=UTF-8''...`:

- `UTF-8` is the charset.
- Two single quotes after the charset delimit a possibly empty language tag from the encoded value.
- `%C3%A1` is the two percent-encoded UTF-8 bytes for `á`.
- This syntax is an **extended response parameter**, not raw Unicode placed arbitrarily inside a header.

### 5.3. Do Not Blindly Percent-Decode Every `filename`

A response containing:

```http
Content-Disposition: attachment; filename="sales%20Q4.pdf"
```

does not guarantee every client will interpret `%20` as a space. RFC 6266 notes interoperability issues across user agents regarding `%` in `filename`. To suggest Unicode or space-containing names reliably, the server should use properly encoded response headers and reasonable fallbacks rather than inventing ambiguous variants.

**On the upload-receiving server**, never repeatedly decode a client-sent filename: double decoding can turn an apparently harmless string into path separators or special characters. Normalizing for display is distinct from using a string as a path.

### 5.4. Comparison Table of Rules

| Context | `name` | `filename` | `filename*` |
|---|---|---|---|
| `multipart/form-data` request part | **Required** per RFC 7578 to identify the field. | Common on file parts, declared by caller. | **Not used** per RFC 7578. |
| HTTP response `Content-Disposition: attachment` | Not a parameter for identifying form fields. | Can serve as fallback filename. | **Supported** to suggest a charset/language-encoded name. |
| HTTP response `Content-Disposition: inline` | Not a form field. | Can be used per response and client semantics. | Can be used to suggest a name if the client saves the file. |

**Do not conflate the MIME multipart upload standard with the HTTP download standard** simply because both use a `Content-Disposition` field.

## 6. Response `Content-Disposition: inline` and `attachment`

### 6.1. `attachment`: Suggesting a Download

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report-2026.pdf"
Cache-Control: private, max-age=0

```

The server suggests the client treat the response as an **attachment** and proposes the name `report-2026.pdf`. The browser may display a download/save prompt according to its behavior and user preferences.

`Content-Disposition` does not verify that a filename is safe, nor does it replace `Content-Type`. An `attachment` response must still obey authentication/authorization and cache policies for the served data.

### 6.2. `inline`: Suggesting Display in the Current Context

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: inline

```

With clients capable of rendering PDFs, `inline` can open the document directly in a tab or viewer. However, **this is a disposition hint**, not a guarantee every client will display it—especially if the client lacks media-type support, enforces download policies, or has custom user settings.

`inline` differs from `attachment` in presentation intent; it does not change the `GET` method or turn a PDF into HTML.

### 6.3. What If `Content-Disposition` Is Absent?

Browsers and user agents decide how to handle the response based on `Content-Type`, content format, URL, configuration, and security policies. For example, `image/png` may be displayed directly. **Absence of `Content-Disposition` does not mean the response is an error.**

Never use `Content-Disposition` as an authorization mechanism: access permissions must be checked **before sending** sensitive files.

### 6.4. Filenames Can Come from URLs, Responses, and Client Environments

The actual filename a browser uses when saving can be influenced by `Content-Disposition`, the URL, a link's `download` attribute, the user agent, and user choice. Therefore, never promise that `filename` will **strictly** be the final filename on the user's machine.

If an application needs a deterministic filename for machine-to-machine workflows, return explicit **API metadata** rather than relying solely on UI download behavior.

## 7. Designing Safe Upload Filenames on the Backend

### 7.1. Three Distinct Identifiers to Keep Separate

Suppose a user uploads a file named `báo cáo cuối.pdf`. The server should distinguish:

| Identifier | Example | Source and role |
|---|---|---|
| **Caller-supplied name** | `báo cáo cuối.pdf` | Untrusted metadata from the part's `filename`. |
| **Storage key** | `uploads/2026/11/ab12cd34...` | Generated/controlled by the server; does not directly reuse the original name. |
| **Suggested download name** | `bao-cao-cuoi.pdf` or validated Unicode name | Metadata chosen by the server when constructing response `Content-Disposition`. |

If two users both upload `report.pdf`, the server can still store them under **two separate storage IDs** while keeping identical display names. Storage keys prevent overwrites and traversal, while display filenames must be sanitized for the UI.

### 7.2. Rules for Accepting Filenames from Requests

A useful pipeline:

1. Obtain the filename from a trusted multipart parser; **never split header strings manually with regex**.
2. Enforce length limits (in bytes/characters per policy) and strip control characters or characters unsuitable for the environment.
3. Handle `/` and `\` path separators; never trust directory components sent by the caller.
4. Normalize Unicode where needed and watch for visually identical strings causing name confusion.
5. Determine allowed extensions **after** verifying the actual format/content type.
6. Generate a server-side storage key (such as a UUID/ULID or system-managed ID).
7. Use the validated name as **display metadata**, never allowing it to control paths or ACLs.
8. Store files in a non-executable location with quotas, cleanup, and access controls.

Do not treat "stripping `../`" as sufficient: paths can use multiple separators, encodings, Unicode variants, and Windows/Unix reserved naming rules. The fundamental rule is **never use a caller-sent path to choose where a file is stored**.

### 7.3. Mismatched Extensions and Content Sniffing

A file named `invoice.pdf` with `Content-Type: application/pdf` whose bytes are actually HTML/script or another format can be dangerously interpreted by browsers if served without controls.

Mitigations depend on file type and application:

- Verify magic bytes and content structure; never check extensions alone.
- Use a file-type allowlist and scanning workflow proportionate to risk.
- Choose download `Content-Type` based on the verified type.
- Use `Content-Disposition: attachment` for files you do not want browsers to execute or render directly.
- Consider `X-Content-Type-Options: nosniff` where appropriate.
- Serve uploaded content from a separate host or origin if risk warrants it; enforce access permissions, CSP/sandboxing, and proper cookie policies.

**`attachment` and `nosniff` are defense-in-depth layers**, not substitutes for upload validation or absolute guarantees that malicious data cannot have impact across all clients.

### 7.4. Header Injection and Response Splitting

If a server builds:

```text
Content-Disposition: attachment; filename="<user-supplied value>"
```

by string concatenation without escaping and validation, quotes, CR/LF, or control characters can corrupt syntax, inject headers, or produce unintended responses.

**Never assemble headers directly from unvalidated caller input.** Use a supported HTTP header builder/parser, enforce filename length limits, and ensure proper quoting/encoding for the **response** context. For Unicode filenames, use an API that generates `filename*` properly along with a safe fallback when needed.

## 8. Spring Boot: From `MultipartFile` to Safe Metadata

### 8.1. Receiving the Right Part by `name`

Spring MVC example:

```java
import java.io.IOException;
import java.net.URI;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

record FileView(String id, String displayName) {}

@RestController
@RequestMapping("/v1/files")
class FileUploadController {
    private final FileStorage service;

    FileUploadController(FileStorage service) {
        this.service = service;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<FileView> upload(
            @RequestPart("file") MultipartFile file)
            throws IOException {

        String clientFilename = file.getOriginalFilename();
        FileView saved = service.save(
                file.getInputStream(),
                file.getSize(),
                file.getContentType(),
                clientFilename);

        return ResponseEntity
                .created(URI.create("/v1/files/" + saved.id()))
                .body(saved);
    }
}
```

`FileStorage` is a **hypothetical service** defined by the application. `save` must handle:

- Authentication/authorization and target resource access control.
- Byte limits, quotas, and preventing incomplete files from being stored.
- Media-type verification via bytes/file parser instead of trusting `getContentType()`.
- Server-side storage keys and sanitized display names.
- Transactions/quarantine/scanning/cleanup per policy.

`MultipartFile.getOriginalFilename()` can return `null` or dangerous strings; never pass it directly to `Paths.get(...)` or `Path.resolve(...)`. `getSize()` describes the file part per the parser; the total multipart request also includes boundaries/part headers and other fields.

### 8.2. Servers Must Not Use `name` as a User ID

Naming a part `userId`, `role`, or `tenantId` does not turn its value into an authenticated identity. For example:

```text
Content-Disposition: form-data; name="tenantId"

tenant-admin
```

That is still caller-supplied data. The application must determine the principal from authentication and verify permissions on the tenant/resource before saving files. Part `Content-Disposition` only describes form structure; it **grants no privileges**.

### 8.3. Multiple Files Sharing the Same Field Name

Within a controller backed by an appropriate service, a batch endpoint can use:

```java
@PostMapping(
    path = "/batch",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE
)
ResponseEntity<Void> uploadBatch(
        @RequestPart("files") java.util.List<MultipartFile> files)
        throws IOException {
    service.saveBatch(files);
    return ResponseEntity.noContent().build();
}
```

The parts share `name="files"` with different `filename` values. The service must cap the **file count**, individual file size, and total request size; if an atomic batch is required, partial errors across files must be handled per an explicit policy.

## 9. Spring Boot: Creating a Download Response with `Content-Disposition`

### 9.1. Returning an Attachment with a Simple ASCII Name

Example with `org.springframework.http.ContentDisposition`:

```java
import org.springframework.core.io.Resource;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class FileDownloadController {
    private final FileStorage service;

    FileDownloadController(FileStorage service) {
        this.service = service;
    }

    @GetMapping("/v1/files/{id}/download")
    ResponseEntity<Resource> download(
            @PathVariable String id) {
        // service.openReadableFile must verify caller permissions.
        DownloadedFile stored = service.openReadableFile(id);

        ContentDisposition disposition =
                ContentDisposition.attachment()
                        .filename("report-2026.pdf")
                        .build();

        return ResponseEntity.ok()
                .contentType(MediaType.APPLICATION_PDF)
                .header(HttpHeaders.CONTENT_DISPOSITION,
                        disposition.toString())
                .body(stored.resource());
    }
}
```

`FileStorage` and `DownloadedFile` are hypothetical application types. `stored.resource()` must back valid data with proper resource lifecycle management. Never hardcode `APPLICATION_PDF` for every file in production; always use a verified media type or a safe contracted type. Authentication/authorization must occur before serving data.

In the example, `ContentDisposition.attachment().filename(...)` **builds the header value more safely than manual string concatenation**. For Unicode names, Spring provides charset-aware overloads in supported versions, though the **exact `filename`/`filename*` output should be verified for your Spring version** and target browsers, especially if similar code is used in a multipart upload context.

### 9.2. Unicode Response with Fallback

A response constructed per RFC 6266 semantics might use:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf

```

`filename*` here is a **valid response parameter** suggesting `báo-cáo.pdf`; it does **not** mean the server should require `filename*` when receiving `multipart/form-data`. Ensure the ASCII fallback name is meaningful and does not cause issues for clients that ignore extended parameters.

### 9.3. Can Client-Supplied Filenames Be Used for Downloads?

You can use a **sanitized and validated version** as the suggested download name, never raw reflection:

```text
Upload filename: ../../bad"name\r\nX-Fake: yes
Download header: [generated directly from the string above]
```

This example shows a risky string, **not a valid header to copy and send**. Strip control characters, quote/encode per RFC, limit length, and prevent leaking internal paths. Keep the **stored `displayName`** (validated) separate from the **raw `clientFilename`**.

## 10. `curl`: Practicing Upload and Download in Proper Context

These commands use hypothetical files and endpoints **that you control** at `http://localhost:8080`. Do not upload private data or use real credentials in shared traces.

### 10.1. Uploading a File with a Custom Filename

```bash
curl --http1.1 -i -v \
  -F 'file=@./report-source.pdf;filename=public-report.pdf;type=application/pdf' \
  'http://localhost:8080/v1/files'
```

`curl -F` creates `multipart/form-data` and a boundary, with a part carrying `name="file"` and `filename="public-report.pdf"`. Do not set a request-level `Content-Type` manually without the boundary.

### 10.2. Sending a File Part and a Distinct Text Part

```bash
curl --http1.1 -i \
  -F 'displayName=Monthly Report' \
  -F 'file=@./report-source.pdf;filename=report.pdf;type=application/pdf' \
  'http://localhost:8080/v1/files'
```

`displayName` is a **text form field**. `file` is a **file part**. The server must not treat `displayName` as the file's filename just because it contains the word "Report"; the two serve distinct roles.

### 10.3. Preventing Values Starting with `@` from Being Treated as Files by curl

For literal user-entered data, `curl --form-string` can be useful:

```bash
curl --http1.1 -i \
  --form-string 'note=@literal-text-not-a-file' \
  -F 'file=@./a.txt;type=text/plain' \
  'http://localhost:8080/v1/files'
```

`--form-string` sends a **literal value**, avoiding `-F`'s `@`/`<` file-reference interpretation. It remains a form field inside multipart, not a raw request body.

### 10.4. Inspecting Download Responses Without Letting the Server Pick the Filename

```bash
curl --http1.1 -D - \
  -o ./downloaded-report.pdf \
  'http://localhost:8080/v1/files/f-42/download'
```

`-D -` prints response headers, while `-o` specifies an **explicit target path** on the test machine. This avoids relying on how the client interprets `Content-Disposition`. If the API serves private files, use proper authentication; the example intentionally omits tokens.

### 10.5. `curl -OJ` and Suggested Filenames

`curl` provides `-O` (use the name from the URL) and `-J`/`--remote-header-name` (use the filename from response `Content-Disposition` where applicable). However, **never automatically save a file from an untrusted server under the server-suggested name**. Validate the name, target directory, and overwrite risks; in automated pipelines, `--output` with an application-controlled path is much safer to manage.

Support for `filename*` can vary across curl versions; do not assume every client handles Unicode names identically to browsers. Test with the exact downloaders your system supports.

## 11. Browsers: Downloading Files and Accessing Response Headers

Browsers handle **direct navigation downloads** differently from JavaScript applications using `fetch` to manage downloads programmatically.

### 11.1. Navigating Directly to a Download URL

A link to:

```text
GET /v1/files/f-42/download
Response:
  Content-Type: application/pdf
  Content-Disposition: attachment; filename="report.pdf"
```

can prompt the browser to save the file. UI behavior depends on the user agent and user settings. Seeing `attachment` does not guarantee every client saves under that exact name.

### 11.2. JavaScript Reading `Content-Disposition` Across CORS

With same-origin `fetch`, scripts can read response headers via the API. With **cross-origin fetch**, certain response headers are hidden from JavaScript unless the server exposes them via CORS.

`Content-Disposition` **is not a CORS-safelisted response header name** by default. The server may need:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Content-Disposition
Content-Disposition: attachment; filename="report.pdf"

```

This is an **illustrative response headers snippet**. With credentialed CORS, configure `Access-Control-Allow-Credentials` and a specific origin per spec; never combine a wildcard with credentials. **Exposing the header does not grant file access**; the server must still authenticate and authorize before returning content.

Script code might call:

```javascript
const response = await fetch("https://api.example.test/v1/files/f-42/download", {
  credentials: "include"
});

if (!response.ok) throw new Error("HTTP " + response.status);

const disposition = response.headers.get("content-disposition");
console.log(disposition); // May be null if CORS does not expose the header.
```

This is an **inspection sample**, not full header parsing or download code. Do not extract filenames via `split("filename=")`; values can include quoted-strings, `filename*`, semicolons, and escapes.

### 11.3. Do Not Confuse CORS with Authorization

A sensitive download API does not become secure simply by omitting `Content-Disposition` from CORS exposure. CORS primarily restricts cross-origin JavaScript reading responses; non-browser clients can still call the API. Sensitive files require authentication, authorization, cache policies, and protected access links by design.

## 12. Response Status, Range, Caching, and Redirects

`Content-Disposition` does not replace status codes. Always read it alongside the other HTTP fields.

### 12.1. Success and Error Responses

| Scenario | Typical status | Role of `Content-Disposition` |
|---|---|---|
| Full file download | **`200 OK`** | May suggest `attachment` or `inline` and a download filename. |
| Partial representation download via Range | **`206 Partial Content`** | May still suggest a filename; `Content-Range` describes the returned byte slice. |
| File unchanged on conditional GET | **`304 Not Modified`** | Carries no body; cache uses metadata per HTTP rules. |
| Resource not found | **`404 Not Found`** | Does not turn an error into a successful download. |
| Unauthorized / forbidden | **`401`/`403`** | Never grants access just because a filename looks valid. |
| Unsatisfiable byte range | **`416 Range Not Satisfiable`** | Inspect `Content-Range` as appropriate; do not treat as a filename error. |
| File created after upload | **`201 Created`** | Creation responses do not require `attachment`. |

### 12.2. `Range` and `Content-Range` Differ from `Content-Disposition`

Suppose a client requests part of a file:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=0-99

```

A range-capable server may reply:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="large.bin"
Content-Range: bytes 0-99/1000
Content-Length: 100

[exact 100 bytes of the representation, not shown]
```

This illustrates a 100-byte response, so the bracketed note **is not a literal 100-byte body**. `Content-Range` answers **which slice of the representation is being received**, whereas `Content-Disposition` suggests **how to handle/name the file**. `Range` on GET does not automatically define resuming uploads from a byte offset.

### 12.3. Caching Does Not Use `filename` as Identity

HTTP caches evaluate the method, target URI, response cache directives, and request fields listed in `Vary` per caching rules. `filename` in `Content-Disposition` **is not an immutable resource identifier** and should not replace the URI as a cache key.

If a file is tied to a user/tenant or credentials, set `Cache-Control: private` or `no-store` as required and verify shared-cache rules. Never rely on `attachment` to stop a CDN from caching private data.

### 12.4. Redirects Can Change the Destination and Filename Context

A download endpoint may return `302`/`303`/`307`/`308` pointing to another URL. The client must inspect the **final destination** and final response to know which file is being downloaded; do not assume `Content-Disposition` from the redirect response becomes the filename of the post-redirect response.

When uploading, `307`/`308` redirects require preserving the method and may require replaying the multipart body. Never send files or credentials to a different origin without verifying policy.

## 13. Common Error Matrix and Investigation Steps

| Symptom | Likely cause to check | Resolution |
|---|---|---|
| Controller reports missing part `avatar` despite file sent | Client set `name="file"` instead of `avatar`. | Use the exact field name matching `@RequestPart`. |
| Uploaded file has a strange name or differs from client disk name | Caller modified `filename` or browser policy differs. | Treat as metadata; maintain a separate storage key. |
| Multipart fails to parse | `Content-Type` missing boundary, wrong delimiter, or bad CRLF. | Let a standard encoder generate body/headers. |
| Server accepts file with wrong media type | Caller-declared part `Content-Type` does not match bytes. | Inspect actual format, not only extension. |
| Upload returns `400` | Missing part, malformed multipart, or bad JSON part. | Check problem codes/logs at the parser layer. |
| Upload returns `415` | Endpoint expects raw while caller sends multipart, or vice versa. | Verify request-level `Content-Type`. |
| Upload returns `413` | Body or file exceeds CDN/container/app limit. | Distinguish per-file from total multipart size. |
| Filename contains `../` | Client supplied dangerous path. | Generate a server storage key; never use raw name as a path. |
| Download lacks expected Unicode name | Wrong `filename*` syntax, fallback, or unsupported client. | Check RFC 6266 and test real user agents. |
| JavaScript `fetch` reads `content-disposition` as `null` | CORS does not expose the header, or header is absent. | Check `Access-Control-Expose-Headers` and CORS policy. |
| Browser renders PDF instead of downloading | `inline` or missing `attachment`, plus browser settings. | Return `attachment` appropriately if download is desired. |
| Downloaded file overwrites or has dangerous name | Client trusted server-suggested filename blindly. | Clients must still sanitize, validate paths, and handle collisions. |
| No controller log despite `413` | Proxy/ingress/container blocked it earlier. | Trace by request ID across hops. |
| Client receives no HTTP status | TLS/timeout/connection reset. | Do not assume it is a filename error or guaranteed `500`. |

### 13.1. Workflow for Investigating a Filename Issue

1. Identify the **transfer direction**: upload request or download response.
2. If upload, inspect request-level `Content-Type`, boundary, and the relevant **part header**.
3. Verify `name` matches the contract and check part counts/duplicate names.
4. Treat `filename` and part `Content-Type` as **caller claims**, not verified facts.
5. Verify the storage key is generated independently and destination paths are confined to allowed directories.
6. If download, inspect `attachment`/`inline`, `filename`/`filename*`, and response media type.
7. If browser JavaScript cannot read the field, check CORS exposed headers.
8. Inspect the final status, response source, cache/redirects, and multi-hop logs; redact tokens/cookies/sensitive names when sharing.

## 14. Practice Scenarios and Answers

### Exercise 1 — Where Does `Content-Disposition` Live?

A request has `Content-Type: multipart/form-data; boundary=X`, and after delimiter `--X` appears `Content-Disposition: form-data; name="file"; filename="a.txt"`. Is that line an outer HTTP request header or a part header?

**Answer:** It is a **part header inside the body**. It identifies the field and filename of that part and does not replace the request-level `Content-Type`.

### Exercise 2 — `name` vs. `filename`

`Content-Disposition: form-data; name="avatar"; filename="portrait.png"`. Which value does Spring `@RequestPart("avatar")` rely on?

**Answer:** It relies on **`name="avatar"`**. `filename="portrait.png"` is the caller-declared filename, not the field name.

### Exercise 3 — Client Sends the Right File Under the Wrong `name`

The controller requires `@RequestPart("file")`; the client sends `name="document"; filename="file.pdf"`. Will the endpoint necessarily receive the file?

**Answer:** No. **The field name is `document`**, so it does not match the `file` part. Having `file` inside the filename does not rescue binding.

### Exercise 4 — Filename from Client Disk or Parameter?

`curl -F 'file=@./source.pdf;filename=public.pdf'` is sent. Which filename does the server see in the part?

**Answer:** The part normally declares `filename="public.pdf"`. `source.pdf` is the local path on the client machine, not a name the server is bound to store.

### Exercise 5 — Do Upload and Download Use `filename*` the Same Way?

Someone says "RFC 7578 requires multipart uploads to send `filename*` just like download responses." True or false?

**Answer:** False. **RFC 7578 forbids using `filename*` in `multipart/form-data`**. HTTP download responses under **RFC 6266** can use `filename*` to encode Unicode names.

### Exercise 6 — Reading a Unicode Name from a Response

`Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf`. Which name is preferred for clients supporting `filename*`?

**Answer:** **`báo-cáo.pdf`**. `bao-cao.pdf` is the ASCII fallback. The user agent still retains control based on its policies and settings.

### Exercise 7 — Quoted Filename with a Semicolon

`Content-Disposition: form-data; name="file"; filename="Q1;final.pdf"`. Can it be parsed by splitting on every semicolon?

**Answer:** No. The `;` inside the quoted-string is part of the **filename value**. Use a parser that understands quoted-strings and escaping.

### Exercise 8 — Empty File vs. Missing Field

One request omits the `file` part; another includes a `file` part with `filename="empty.txt"` and 0 bytes. Are they the same?

**Answer:** No. The first is **missing the part**; the second **has the part with empty content**. The contract decides whether empty files are accepted and how validation behaves.

### Exercise 9 — Duplicate Form Field Names

Two parts both have `name="files"` with `filename="a.txt"` and `filename="b.txt"`. Can the server receive a list of two files?

**Answer:** Yes, if the API/controller supports lists of parts sharing a name. Never silently keep only the last part when the contract expects multiple files.

### Exercise 10 — Unusual Path in `filename`

An upload part declares `filename="../../secret.txt"`. Should the file be saved with `uploadDir.resolve(filename)`?

**Answer:** No. `filename` is untrusted and can cause path traversal or overwrites. Generate a server-side storage key and use a sanitized name for display.

### Exercise 11 — Does `Content-Disposition` Verify File Type?

A file has `filename="avatar.png"` yet its bytes are not PNG. Based on the filename alone, may the server skip validation?

**Answer:** No. Filename and `Content-Type` are caller declarations; the server must validate actual content and allowed-type policies.

### Exercise 12 — Browser JS Cannot Read the Filename

A cross-origin response includes `Content-Disposition`, yet `response.headers.get("content-disposition")` returns `null`. Did the server omit the header?

**Answer:** Not necessarily. The header may exist yet **not be exposed via CORS to JavaScript**. Check `Access-Control-Expose-Headers: Content-Disposition` and credentials/origin rules.

### Exercise 13 — `inline` vs. `attachment`

A server returns a PDF with `Content-Disposition: inline`. Is the browser forced to download it as a file named `report.pdf`?

**Answer:** No. `inline` suggests direct presentation. If the server wants to suggest downloading, it can use `attachment` with a filename, though final behavior depends on the user agent and user.

### Exercise 14 — `Content-Disposition` and `Range`

A response has `206 Partial Content`, `Content-Range: bytes 0-99/1000`, and `Content-Disposition: attachment; filename="large.bin"`. Which header defines the byte slice?

**Answer:** **`Content-Range`** defines bytes 0–99 of the 1,000-byte representation; `Content-Disposition` suggests the filename/handling and does not define byte ranges.

### Exercise 15 — Filename and Access Permissions

A client sends a multipart part `name="tenant"; filename="admin.csv"`, and the backend grants admin access because it sees "admin." What is wrong?

**Answer:** Both `name` and `filename` can be freely set by the caller; **neither is proof of authentication or authorization**. Permissions must rely on the authenticated principal and resource policies.

### Exercise 16 — Is a Response Filename an Absolute Path?

A server sends `Content-Disposition: attachment; filename="../../internal/report.pdf"`. Should the browser save directly to that path?

**Answer:** No. Clients must treat suggested filenames as untrusted data, strip unsafe path components, and enforce their own save policies. Servers must also sanitize before sending.

## 15. `Content-Disposition` Design Checklist

| Question | Desired outcome |
|---|---|
| Have you distinguished request-part from response-header context? | Never mix up `form-data` rules with `attachment`/`inline`. |
| Does the multipart request have a valid boundary? | Request-level `Content-Type` matches delimiters in the body. |
| Does the part have a field name matching the contract? | `name` matches `@RequestPart`/`@RequestParam`, never confused with filename. |
| Are repeated field names handled? | Clear list/duplicate/validation rules and part-count limits. |
| Are missing and empty filenames distinguished? | Yes; never equate an empty file with a missing part. |
| Are quoted parameters parsed safely? | Use a MIME/HTTP parser, never manual `split(";")`. |
| Is Unicode handled appropriately for each context? | Requests per RFC 7578; responses `filename*` per RFC 6266/RFC 8187. |
| Is caller filename ever used as a path? | No; server-generated storage key and normalized display name. |
| Is the file type verified? | Never trust client-declared `filename`/`Content-Type` alone. |
| Does the download response have an accurate media type? | `Content-Type` reflects verified content; disposition only hints presentation. |
| Is the download filename properly escaped/encoded? | Suitable header builder, ASCII fallback when needed, no header injection. |
| Do private files have auth and cache policies? | Resource permissions, proper `Cache-Control`, never treat attachment as security. |
| Can cross-origin fetch read the header when needed? | CORS exposes `Content-Disposition` properly without dropping auth. |
| Are uploads/downloads bounded for size and retries? | Multipart/byte limits, `413` handling, `Range`/`206`, redirects, and error connections. |
| Tested against real clients? | Browser, curl, Spring, and proxies verified for filenames, Unicode, and headers. |

## Summary

**In a `multipart/form-data` request**, `Content-Disposition: form-data; name="..."` identifies the **form field name**, and `filename` (if present) is the **caller-declared filename**, not a permitted storage path. **In an HTTP response**, `Content-Disposition: attachment` or `inline` advises the client how to handle the content, while `filename`/`filename*` suggests a name when saving the file. **Response `filename*` rules must not be blindly applied to multipart uploads.**

Distinguish **request headers**, **part headers**, **part content**, and **response headers**; use standard parsers/builders for quoting and Unicode; separate **original filename**, **display name**, and **storage key**; and verify permissions and file formats instead of trusting client-supplied names. When debugging, read method, URI, `Content-Type`, status, caching/CORS, redirects, byte ranges, and connections together to isolate the root cause.

**Reference standards:** RFC 7578 (*Returning Values from Forms: multipart/form-data*); RFC 6266 (*Use of the Content-Disposition Header Field in the Hypertext Transfer Protocol*); RFC 8187 (*Indicating Character Encoding and Language for HTTP Header Field Parameters*); RFC 2046 (*MIME multipart syntax*); RFC 9110 (*HTTP Semantics*: content, range, conditional requests, and status); RFC 9111 (*HTTP Caching*); RFC 9112 (*HTTP/1.1*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*). For `curl`, browser `FormData`/Fetch, and Spring Boot, verify documentation and behavior for the **exact deployed versions**.
