# Boundaries, Form Fields, and Multipart Content Parts

When a browser submits a form with a file attachment, the **HTTP request body** is no longer just a JSON string or a single file byte stream. It is typically a `multipart/form-data` document made up of **multiple parts**: each part has a field name, may have a filename, may declare its own media type, and carries its own data. Parts are separated by a special string called a **boundary**.

If the server fails to read the boundary correctly, all bytes in the body may be treated as an unparseable blob. If `name` is confused with `filename`, the application may bind the wrong field or mistakenly trust a user-supplied path. If the **entire HTTP request's** `Content-Type` is confused with a **single part's** `Content-Type`, clients will receive hard-to-diagnose `400` or `415` errors.

This lesson belongs to the **Files and Ranges** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module covers the full HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections; caching, redirects, content negotiation, and transport errors all come into play as multipart payloads traverse browsers, CDNs, reverse proxies, and Java applications.

After this lesson, you will be able to:

- Read a `multipart/form-data` body from the **request header**, through each delimiter, part headers, and part content, to the closing delimiter.
- Distinguish the **boundary parameter** from **delimiters**, **form field names** from **filenames**, and request headers from part headers.
- Understand how multiple files, repeated field names, JSON parts, text charsets, Unicode filenames, and empty fields are represented.
- Send valid requests using `curl -F` and browser `FormData`, and read them in Spring Boot via `@RequestPart`/`MultipartFile`.
- Diagnose missing or mismatched boundaries, incorrect media types, exceeded limits, and malicious payloads.

## 1. Multipart Is a **Content** Structure, Not an HTTP Method

HTTP defines methods, target URIs, request/response fields, content, and status codes. `multipart/form-data` is a **media type for request content**; it does not replace `POST`, `PUT`, or other HTTP semantics.

For example, a profile-creation API might accept:

```http
POST /v1/profiles HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=FormBoundary42
Accept: application/json

... multipart body ...
```

The block above is only a **layout illustration**, not a complete HTTP/1.1 request: the `...` is not structured content, and the example intentionally omits `Content-Length` or actual wire framing.

In that request:

| Component | Which layer? | Role |
|---|---|---|
| `POST` | HTTP method | Asks the server to process the content per the `/v1/profiles` contract. |
| `/v1/profiles` | Target URI | Resource/endpoint receiving the request. |
| `Host` | Request header | Target authority in HTTP/1.1. |
| `Content-Type: multipart/form-data; boundary=FormBoundary42` | **Request header** | Explains how to decode the **entire request body**. |
| `Accept: application/json` | Request header | Desired **response** representation type. |
| `--FormBoundary42` | Inside **body** | Marker opening a part, based on the declared boundary. |
| `Content-Disposition: form-data; name="avatar"` | **Part header** | States which form field this part belongs to. |
| File bytes | **Part content** | Payload carried for a file field. |

A raw binary request differs:

```http
PUT /v1/files/f-42 HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Content-Length: 3

ABC
```

Here the body consists solely of **3 ASCII bytes `ABC`**, with no delimiter, part headers, or `name` field. A server expecting raw binary reads the bytes directly. A server expecting multipart parses the parts. The two formats **are not interchangeable** merely by renaming an endpoint.

## 2. Anatomy of a `multipart/form-data` Body

Suppose a form has three fields:

- `displayName`: text `An`;
- `avatar`: test file `hello.txt` containing `ABC`;
- `note`: text `Xin chào`.

**Request headers:**

```http
POST /v1/profiles HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=FormBoundary42
Accept: application/json

```

**Body shown in readable form for learning the structure:**

```text
--FormBoundary42
Content-Disposition: form-data; name="displayName"

An
--FormBoundary42
Content-Disposition: form-data; name="avatar"; filename="hello.txt"
Content-Type: text/plain

ABC
--FormBoundary42
Content-Disposition: form-data; name="note"
Content-Type: text/plain; charset=UTF-8

Xin chào
--FormBoundary42--
```

For multipart on the wire, **line breaks are CRLF** (`\r\n`), not simply the LF newline character in an editor. The Vietnamese string in the `note` part is encoded into bytes according to the declared charset. The example above intentionally omits `Content-Length` because it would need to count **all bytes of the body**, including CRLFs and delimiters.

```mermaid
flowchart TD
    A["HTTP Content-Type: multipart/form-data; boundary=FormBoundary42"] --> B["--FormBoundary42"]
    B --> C["Part 1 headers: name=displayName"]
    C --> D["Part 1 content: An"]
    D --> E["--FormBoundary42"]
    E --> F["Part 2 headers: name=avatar, filename=hello.txt, Content-Type=text/plain"]
    F --> G["Part 2 content: ABC"]
    G --> H["--FormBoundary42"]
    H --> I["Part 3 headers: name=note, Content-Type=text/plain; charset=UTF-8"]
    I --> J["Part 3 content: Xin chào"]
    J --> K["--FormBoundary42-- : end of multipart"]
```

### 2.1. There Are **Two Levels of Headers**

**Request headers** appear before the first blank line of the HTTP message and apply to the entire request. **Part headers** appear immediately after a part-opening delimiter, before the blank line separating them from that part's own content.

For example:

```text
HTTP request header:
    Content-Type: multipart/form-data; boundary=FormBoundary42

Body, avatar part:
    --FormBoundary42
    Content-Disposition: form-data; name="avatar"; filename="hello.txt"
    Content-Type: text/plain

    ABC
```

**Do not** look for `Content-Disposition: form-data` as if it were an outer HTTP request header. It is metadata **inside the body** for each part; a multipart parser knows where to read it.

### 2.2. A Part Does Not Have to Be a File

A part can be:

| Part type | Typical part headers | Content |
|---|---|---|
| Text field | `Content-Disposition: form-data; name="title"` | Bytes representing the title string. |
| File | `Content-Disposition: form-data; name="file"; filename="report.pdf"` and `Content-Type: application/pdf` | PDF bytes. |
| JSON metadata | `Content-Disposition: form-data; name="metadata"` and `Content-Type: application/json` | A JSON document per contract. |
| Repeated selection field | Multiple parts with the same `name="tags"` | Each part carries one value. |
| Empty file | File part with 0 bytes of content | Distinct from an **omitted field** only if the application defines that distinction. |

Field names are part of the **application contract**. Strings like `avatar`, `metadata`, or `tags` are not standardized by HTTP with universal business meanings.

## 3. What Is a Boundary, and How Does It Differ from a Delimiter?

### 3.1. The Boundary **Does Not** Include the Two Leading Hyphens

When a request declares:

```http
Content-Type: multipart/form-data; boundary=FormBoundary42

```

then:

| Structure | Value | Role |
|---|---|---|
| Boundary parameter | `FormBoundary42` | String defining the delimiters in the body. |
| Part-opening delimiter | `--FormBoundary42` | Opens the first or next part. |
| Closing delimiter | `--FormBoundary42--` | Signals that no more parts follow. |
| Line break | CRLF | Separates part headers/content and delimiters per MIME rules. |

The two hyphens `--` before `FormBoundary42` belong to the **delimiter**, not the boundary parameter string. A common mistake is for a client to set the header to `boundary=--FormBoundary42` while using `--FormBoundary42` in the body; the parser then expects a different delimiter and fails.

### 3.2. CRLF Is Not Decorative

Multipart uses MIME multipart rules. A delimiter typically appears at the start of the body or immediately after the CRLF ending the preceding content. A part has the structure:

```text
--FormBoundary42<CRLF>
Content-Disposition: form-data; name="field"<CRLF>
Content-Type: text/plain; charset=UTF-8<CRLF>
<CRLF>
value<CRLF>
--FormBoundary42<CRLF>
...
--FormBoundary42--<CRLF>
```

`<CRLF>` above represents the **two bytes CR and LF**, not literal characters sent on the wire. `...` represents remaining parts. In real systems, **part content can contain CR, LF, NUL, or non-printable bytes**; you cannot safely parse it using text-based `split("\\n")`.

A valid delimiter boundary has a specific structure; **not every occurrence of `FormBoundary42` inside a file automatically splits a part**. Still, the multipart generator must choose a boundary that does not form a valid delimiter inside the encapsulated content.

### 3.3. The Boundary Must Match Between Header and Body

**Incorrect** example:

```text
Content-Type: multipart/form-data; boundary=Boundary-A

--Boundary-B
Content-Disposition: form-data; name="file"; filename="a.txt"

ABC
--Boundary-B--
```

The header declares `Boundary-A`, while the body uses `Boundary-B`. A parser following the header will not find the expected delimiter and may return `400 Bad Request` or a parser error.

Another **incorrect** example:

```text
Content-Type: multipart/form-data

--FormBoundary42
...
--FormBoundary42--
```

Missing the `boundary` parameter, the server does not know which delimiter to expect. **Never** assume the server will guess the boundary from the first lines of the body.

### 3.4. How Is a Boundary Chosen?

A client or multipart library must:

1. Generate a boundary string that is **syntactically valid** and sufficiently unlikely to collide with part content.
2. Put that exact string in the `boundary` parameter of the **request-level** `Content-Type`.
3. Use the matching delimiter to open each part and the closing delimiter to end the body.
4. Use CRLF and valid part-header syntax.
5. Never write arbitrary extra bytes inside delimiters or cut off a part mid-transmission.

The boundary may need to be enclosed in quotes in the `Content-Type` parameter if it contains characters requiring quoted-parameter syntax; standard HTTP libraries handle this. **A boundary is not a security secret or authentication token.** Choosing a long/random boundary ensures clean separation and avoids collisions; it confers no authorization.

MIME multipart also allows preambles/epilogues in the general format rules; ordinary form-data applications should not rely on them to carry business data, and parsers must still maintain accurate part boundaries.

## 4. `Content-Disposition`, `name`, and `filename`

### 4.1. The Field Name Is Declared in `name`

RFC 7578 requires each `multipart/form-data` part to have `Content-Disposition: form-data` and a `name` parameter. For example:

```text
Content-Disposition: form-data; name="profileName"
```

`profileName` is the **form field name**, used to map data to an API parameter or DTO. In Spring MVC, an endpoint using `@RequestParam("profileName")` or `@RequestPart("profileName")` depends directly on this field-name contract.

**Not every part is a file.** A `profileName` part carrying only text still needs an appropriate `Content-Disposition`.

### 4.2. `filename` Is Only the Sender's Declaration

A file part typically has:

```text
Content-Disposition: form-data; name="file"; filename="report.pdf"
Content-Type: application/pdf
```

| Value | What does it tell you? | What does it NOT tell you? |
|---|---|---|
| `name="file"` | Which API field this part belongs to. | Not the storage filename on the server. |
| `filename="report.pdf"` | Filename declared by the caller or browser. | Does not prove the file is truly a PDF, nor guarantee a safe name. |
| `Content-Type: application/pdf` | Media type declared for the part. | Does not prove the content was validated or is non-malicious. |

For example, a part could declare:

```text
Content-Disposition: form-data; name="file"; filename="../../settings.yml"
```

The application **must not** concatenate `filename` directly into a target path and write bytes. Filenames can contain paths, separators, control characters, special Unicode, or OS-reserved names. Generate a **server-side storage key** and keep the caller-declared name only as normalized display metadata.

### 4.3. Missing, Empty, or Inconsistent `filename`

Some real-world situations:

| Part state | Possible implication | Do not conclude mechanically |
|---|---|---|
| No `filename` | Part may be a text field or a file part without a declared name. | Does not guarantee all content is plain text. |
| `filename=""` | Empty filename per client/form. | Does not necessarily mean there is no part or that there is a valid file. |
| `filename="a.txt"` with 0-byte content | File/part may be empty. | Does not necessarily mean the user skipped selecting a file, depending on browser/form. |
| `filename="a.pdf"` with part `Content-Type: image/png` | Conflicting metadata. | Do not trust either the extension or the header without checking bytes. |

An empty file input may be represented differently by different browsers or frameworks. APIs should **explicitly specify and validate**: whether the field is required, whether empty files are allowed, and the maximum file count.

### 4.4. Filenames and Unicode

RFC 7578 describes encoding filenames and text in form-data, including the possibility of **percent-encoding** certain UTF-8 bytes in filenames. In practice, browsers and libraries may behave differently with non-ASCII characters.

An important specification detail: **the RFC 5987 `filename*` parameter is not used in `multipart/form-data` per RFC 7578**. Do not build an upload contract that only accepts `filename*` assuming every browser sends it. When Unicode filename support is needed, rely on a well-tested parser and clear storage/display rules rather than writing a custom decoder based on a single example.

## 5. Per-Part `Content-Type` and Data Semantics

### 5.1. Request-Level `Content-Type` vs. Part-Level `Content-Type`

```text
Content-Type: multipart/form-data; boundary=FormBoundary42

--FormBoundary42
Content-Disposition: form-data; name="metadata"
Content-Type: application/json

{"title":"HTTP Upload","public":false}
--FormBoundary42
Content-Disposition: form-data; name="file"; filename="report.pdf"
Content-Type: application/pdf

[PDF bytes]
--FormBoundary42--
```

Here:

- `multipart/form-data` describes the **overall body**.
- `application/json` describes the **metadata part**.
- `application/pdf` describes the **file part**.
- `Accept: application/json`, if sent in the request headers, describes the desired **response**; it does not replace any part `Content-Type`.

Do not change the request-level `Content-Type` to `application/json` merely because there is a JSON part. Doing so prevents the multipart parser from being selected properly.

### 5.2. What If a Part Declares No Media Type?

Under RFC 7578, **each part may optionally carry a `Content-Type`**. For text fields, the standard default media type is `text/plain`. A file of unknown media type may be sent as `application/octet-stream`.

Example of a text field with only:

```text
--FormBoundary42
Content-Disposition: form-data; name="description"

Notes
--FormBoundary42--
```

This part has text content even without a part `Content-Type`. The backend needs appropriate charset decoding rules; do not assume every string is guaranteed to be UTF-8 encoded solely because the header is absent.

### 5.3. JSON Parts Have Their Own Schema

If an API receives:

```text
Content-Disposition: form-data; name="metadata"
Content-Type: application/json

{"title":"Report","tags":["finance","2026"]}
```

the server must validate **JSON parsing**, **schema**, and **permissions** on the metadata object. If the JSON is syntactically invalid, the response may be `400`; if the schema is invalid or domain rules are violated, the API may return `400`/`422` per contract. **Successful multipart parsing does not guarantee the JSON part is valid.**

### 5.4. `Content-Transfer-Encoding` Is Deprecated in HTTP Form-Data

Classic MIME included transfer-encoding mechanisms like `Content-Transfer-Encoding`. However, RFC 7578 considers this field **deprecated** for `multipart/form-data` over transports such as HTTP that natively support binary bytes.

**Do not base64-encode entire file parts by default.** A multipart body can carry raw file bytes directly. Base64-encoding files unnecessarily increases payload size, CPU usage, and storage overhead when the API does not require it. If a legacy system has a custom contract using base64 inside a text field, that is an **application convention**, not inherent to multipart uploads.

### 5.5. Do Not Stuff Arbitrary HTTP Headers into Parts as Standard Metadata

RFC 7578 standardizes the core fields for parts, such as `Content-Disposition` and `Content-Type`; `Content-Transfer-Encoding` is deprecated. Other header fields **are not part of standard `multipart/form-data` rules** and should not be relied upon as an end-to-end metadata mechanism.

If you need `checksum`, `category`, or `visibility`, define an explicit **form field** or **JSON metadata part** rather than inventing `X-File-Category` in part headers and expecting every multipart parser to preserve it.

## 6. Charsets, `_charset_`, and Interpreting Text Fields

A text part may declare:

```text
--FormBoundary42
Content-Disposition: form-data; name="message"
Content-Type: text/plain; charset=UTF-8

Xin chào
--FormBoundary42--
```

The `charset=UTF-8` value describes how to interpret **that part's text bytes**, not the type of the whole request. A multipart body containing both a PDF file and text can specify a charset for the **text part** without applying that charset to the PDF bytes.

RFC 7578 also describes a **special `_charset_` form field**, which can declare the default charset for text fields that lack their own charset in certain form-submission flows:

```text
--FormBoundary42
Content-Disposition: form-data; name="_charset_"

UTF-8
--FormBoundary42
Content-Disposition: form-data; name="message"

Xin chào
--FormBoundary42--
```

**Do not assume every multipart parser interprets `_charset_` identically when handling a custom API.** Specify the encoding of text/JSON parts explicitly, inspect the bytes, and avoid letting two layers decode inconsistently.

### 6.1. Non-ASCII Field Names and Values

RFC 7578 provides guidance for non-ASCII field names/values, though HTML forms, browsers, and client libraries vary in behavior. For highly compatible APIs:

1. Prefer **stable ASCII field names** like `displayName`, `files`, `metadata`.
2. Specify content types/charsets, typically UTF-8 for text/JSON per contract.
3. Keep file bytes untouched; never "decode a file as a UTF-8 string" when the file is binary.
4. Test how your framework handles Unicode filenames and text payloads with the clients you actually support.

## 7. Multiple Parts with the Same Name, Ordering, and Empty Values

### 7.1. One Field Name Can Have Multiple Values

Suppose a user selects multiple tags:

```text
--FormBoundary42
Content-Disposition: form-data; name="tag"

java
--FormBoundary42
Content-Disposition: form-data; name="tag"

http
--FormBoundary42
Content-Disposition: form-data; name="tag"

upload
--FormBoundary42--
```

These are **three separate parts** sharing `name="tag"`. The backend can read them as an array `["java", "http", "upload"]` if the contract allows. **Avoid silently keeping only the first or last value** without documenting it, as doing so can lose data or create inconsistencies between a gateway and the backend.

### 7.2. Multiple Files in One Field

Under RFC 7578, multiple files associated with the same form field should be sent as **multiple top-level parts with the same `name`**, each containing its respective file:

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

The older **nested `multipart/mixed`** approach has been **deprecated** for this purpose; libraries/parsers may still handle it for compatibility, but new APIs should use multiple top-level parts with the same `name`. Field names like `files[]` are an **application convention** of certain clients/frameworks, not a universal RFC requirement.

### 7.3. Ordering and Duplicate Fields

In forms, part ordering and field repetition can matter. RFC 7578 notes **preserving part order and not collapsing duplicate field names automatically**. If an API depends on order, read data into an ordered structure rather than a single-value map per key.

However, some frameworks convert forms into maps, multimaps, or DTOs using their own rules. When designing an API:

- State clearly which fields **may repeat** and the maximum element count.
- Validate how many times a **required field** appears.
- For single-value fields like `visibility`, reject or define how to handle **two conflicting parts**.
- Avoid reusing the same field name for both **a file and a text field** if the framework can misbind them.

### 7.4. Distinguishing Absent, Empty, and Default Values

| Actual input | What the server observes | Policy that must be defined |
|---|---|---|
| `description` part not sent | No corresponding field/part. | Use default, keep existing, or fail validation? |
| `description` sent with 0 bytes | Field is present but empty. | Is an empty string allowed? |
| `description` containing a single space | Field has one whitespace character. | Trim or treat differently from empty in validation? |
| `file` not sent | No file part. | Is uploading a file required? |
| `file` sent with `filename=""` | Part is present, filename empty. | Inspect carefully; do not assume a file was selected. |
| `file` containing 0 bytes, named `a.txt` | An empty file part. | Are empty files permitted? |

**A multipart parser only provides structure**; business logic defines data constraints. Changing `name`, adding duplicate parts, or sending empty fields does not grant the request authorization to access data.

## 8. Consequences for Content-Length, Limits, and Streaming

A file with only 3 bytes `ABC`, once packaged into multipart, **produces a body larger than 3 bytes** because it includes delimiters, CRLFs, part headers, and other fields:

```text
--FormBoundary42<CRLF>
Content-Disposition: form-data; name="file"; filename="a.txt"<CRLF>
Content-Type: text/plain<CRLF>
<CRLF>
ABC<CRLF>
--FormBoundary42--<CRLF>
```

If the request uses `Content-Length` in HTTP/1.1, it must reflect the **full content byte count**, including all of these structural components. Never compute `Content-Length` from `file.size` alone, and never substitute Unicode character counts in text fields for UTF-8 byte counts.

### 8.1. Separate Thresholds to Enforce

| Limit | Hypothetical policy example | Why is it needed? |
|---|---|---|
| Total request content | 12 MiB | Reject oversized bodies before parsing/storing. |
| Single file part | 10 MiB | One huge file can exhaust quota even when part count is low. |
| Number of file parts | 3 | Prevent thousands of tiny files. |
| Number of text fields | 20 | Reduce parser cost and prevent field flooding. |
| Text field size | 32 KiB | Prevent metadata from consuming unbounded memory. |
| Part headers / filename size | Dedicated parser limit | Block malformed or abusive part metadata. |
| Post-decompression/scan content | Budget per file type | Prevent zip bombs and excessive CPU/RAM usage. |
| Total concurrent uploads | Quota per tenant/user | Protect disk space and processing throughput. |

These numbers are for **design illustration only**; they are not defaults of Spring Boot, Tomcat, CDNs, or HTTP. In real systems, effective limits depend on the client, edge, ingress, servlet container, multipart parser, and storage backend.

### 8.2. HTTP Framing vs. MIME Multipart Boundary

These are two distinct layers:

1. **HTTP message framing** tells the receiver **where the request content ends**; HTTP/1.1 uses `Content-Length` or `Transfer-Encoding: chunked` per framing rules, while HTTP/2/3 use DATA frames and stream termination.
2. **MIME multipart boundaries** tell the **multipart parser how to split request content into parts**.

Never use `boundary` to determine where an HTTP message ends on a reused connection. Never use `Content-Length` to locate individual part boundaries. A body that has received all HTTP bytes can still fail because of a missing multipart closing delimiter.

```mermaid
flowchart LR
    A["HTTP connection / stream"] --> B["HTTP framing reads a single request content"]
    B --> C["Content-Type identifies multipart/form-data"]
    C --> D["Multipart parser uses boundary to split parts"]
    D --> E["Application binds fields, files, JSON parts"]
    E --> F["Validation, authorization, storage"]
```

### 8.3. Streaming Does Not Mean Unbounded Safety

A multipart parser may stream files to temporary disk or buffer some content; behavior depends on the framework and configuration. The server still needs to:

- Count bytes actually received, even when `Content-Length` is absent.
- Check part counts, total bytes, and per-file limits **during** parsing.
- Avoid holding large files entirely on the heap just to construct a `byte[]`.
- Delete temporary files when requests abort or validation fails.
- Guard against overly complex payloads and excessive concurrent uploads.

Never write a homemade multipart parser using `String.split(boundary)` because file content can be binary, delimiters require CRLF, and MIME has specific formatting rules. Use a maintained, well-tested parser library.

## 9. `curl`: Building Multipart Without Hand-Assembling Boundaries

These examples use hypothetical local files such as `./avatar.png` and `./report.pdf` and an authorized test server at `http://localhost:8080`. If the files or API do not exist, the commands may fail; the goal is to learn the **structure of the generated HTTP request**.

### 9.1. One Text Field and One File

```bash
curl --http1.1 -i -v \
  -F 'displayName=An' \
  -F 'avatar=@./avatar.png;type=image/png' \
  'http://localhost:8080/v1/profiles'
```

`curl -F` creates a `multipart/form-data` request, selects a boundary, and sends the parts:

- `displayName` has content `An`;
- `avatar` has a `filename` derived from the file and part media type `image/png`.

**Do not manually add** `-H 'Content-Type: multipart/form-data'` unless you also supply the exact matching boundary. Let curl generate the request-level `Content-Type` with a matching `boundary` parameter.

### 9.2. `@` vs. `<`

```bash
# File is sent as a file part.
curl -F 'file=@./report.pdf;type=application/pdf' \
  'http://localhost:8080/v1/files'

# File content is read as the value of a form field.
curl -F 'description=<./note.txt' \
  'http://localhost:8080/v1/files'
```

In curl form syntax:

| Syntax | Intent | Key result |
|---|---|---|
| `-F 'file=@./report.pdf'` | Upload a file part. | Includes file type/filename metadata as curl constructs a file part. |
| `-F 'description=<./note.txt'` | Use file content as a field value. | Not equivalent to uploading a file part with `filename` like `@`. |
| `-F 'description=hello'` | Text form field. | Field content `hello`. |
| `--data-binary @./report.pdf` | Send **raw body**, not multipart. | No `Content-Disposition` or boundary unless added by the application. |

An endpoint accepting `@RequestPart("file") MultipartFile` normally expects a file part named `file`, not raw `--data-binary`.

### 9.3. Two Files in the Same Field

```bash
curl --http1.1 -i \
  -F 'files=@./a.pdf;type=application/pdf' \
  -F 'files=@./b.pdf;type=application/pdf' \
  -F 'category=training' \
  'http://localhost:8080/v1/files/batch'
```

Curl produces **two parts with `name="files"`**. To receive them, the server must declare a list/array parameter per the framework rather than reading only a single file.

### 9.4. A JSON Part Separate from the File

```bash
curl --http1.1 -i \
  -F 'metadata={"title":"HTTP Guide","language":"vi"};type=application/json' \
  -F 'file=@./report.pdf;type=application/pdf' \
  'http://localhost:8080/v1/files/with-metadata'
```

Do not change the request-level `Content-Type` to `application/json` just because `metadata` is JSON. The multipart parser must receive the whole body as `multipart/form-data`, while the JSON converter handles only the **metadata part**.

### 9.5. Setting a Client-Declared Filename

```bash
curl --http1.1 -i \
  -F 'file=@./report.pdf;filename=public-report.pdf;type=application/pdf' \
  'http://localhost:8080/v1/files'
```

`filename=public-report.pdf` makes curl declare a different name than the actual file on disk. This demonstrates that `filename` is **client-controlled**, not trustworthy proof about the file or path.

### 9.6. Inspecting Traces Without Leaking Data

`-v` prints request/response headers and some transport details; for deep body/part inspection you can use curl's trace features in a test environment. **Never record or share traces containing tokens, cookies, real files, or personal information.** When debugging boundaries, prefer a test file `a.txt` with three bytes `ABC` rather than confidential files.

## 10. Browser `FormData`: Let the Browser Do the Encoding

JavaScript running in a browser can use `FormData` to construct a multipart body:

```javascript
const input = document.querySelector("#avatar");
const file = input.files?.[0];
if (!file) throw new Error("No file selected");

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

The browser picks a suitable boundary and generates `Content-Type: multipart/form-data; boundary=...`. When sending `FormData` with `fetch`, **do not manually set the `Content-Type` header** unless you intend to format the entire multipart payload yourself.

### 10.1. `append` vs. `set` for Duplicate Names

```javascript
const form = new FormData();
form.append("tag", "java");
form.append("tag", "http"); // Keeps both values.

form.set("visibility", "private");
form.set("visibility", "public"); // Replaces previous values with the same name.
```

`append` adds another value for an existing field name; `set` replaces existing values for that field according to `FormData` behavior. A frontend with multiple checkboxes or multi-file inputs must know whether it intends to send **multiple parts with the same name** or a single value.

### 10.2. `Blob` and `File`

`FormData.append(name, blob, filename)` sends content from a `Blob`/`File` and specifies a filename. With a plain `Blob`, the browser may use a default name such as `blob` if none is provided; exact behavior depends on the spec and implementation. If the API needs a stable display name, specify an explicit filename while still **never trusting it on the server**.

### 10.3. CORS and Credentials Do Not Change Multipart's Nature

If a frontend at `https://app.example.test` calls an API at `https://api.example.test`, the browser enforces CORS. A cross-origin request may trigger a **preflight** depending on the method, sent headers, and media type; an `Authorization` header typically causes a preflight.

`multipart/form-data` is one of the media types that can satisfy CORS-safelisted `Content-Type` conditions under Fetch rules when used appropriately, yet **that does not mean all multipart requests avoid preflight**, nor does it make a request safe against CSRF.

With session cookies, the server must enforce CSRF protection for state-changing operations and check authentication and authorization independently. **CORS only controls whether JavaScript can read cross-origin responses**, not whether a user is authorized to perform an action.

## 11. Java/Spring Boot: Binding Text, File, and JSON Parts

In Spring Boot 3 / Spring MVC, a multipart endpoint usually declares the media type in `consumes` and receives data via `@RequestParam`, `@RequestPart`, and `MultipartFile`.

### 11.1. One File and One Text Field

```java
import java.io.IOException;
import java.net.URI;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

record UploadResult(String id) {}

@RestController
@RequestMapping("/v1/files")
class FileController {
    private final UploadService service;

    FileController(UploadService service) {
        this.service = service;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<UploadResult> upload(
            @RequestPart("file") MultipartFile file,
            @RequestParam("description") String description)
            throws IOException {

        UploadResult saved = service.store(
                file.getInputStream(),
                file.getOriginalFilename(),
                file.getContentType(),
                description);

        return ResponseEntity
                .created(URI.create("/v1/files/" + saved.id()))
                .body(saved);
    }
}
```

`UploadService` is a hypothetical application-implemented component. This example focuses on **multipart binding**, not a complete upload service. The service must enforce authentication/authorization, byte counting, real file-type verification, safe storage-key generation, quota checks, and temp-file cleanup on failure.

`file.getOriginalFilename()` is **caller-declared data** that may be empty/null or contain a path. `file.getContentType()` is likewise a **part-header declaration**. Never use either as proof of a valid file or write permission.

### 11.2. Multiple Files in the Same Field

```java
@PostMapping(
    path = "/batch",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE
)
ResponseEntity<Void> uploadBatch(
        @RequestPart("files") java.util.List<MultipartFile> files,
        @RequestParam("category") String category)
        throws IOException {
    service.storeBatch(files, category);
    return ResponseEntity.noContent().build();
}
```

This is an **illustrative method within the same controller that has `service`**, not a standalone Java class. The name `files` must match `name="files"` on the parts. The application must cap **part/file count**, total size, preserve ordering if significant, and ensure a batch does not leave partial state if one file fails.

### 11.3. JSON Metadata Part with `@RequestPart`

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;

record FileMetadata(
        @NotBlank String title,
        String category) {
}

@PostMapping(
    path = "/with-metadata",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE
)
ResponseEntity<UploadResult> uploadWithMetadata(
        @Valid @RequestPart("metadata") FileMetadata metadata,
        @RequestPart("file") MultipartFile file)
        throws IOException {
    UploadResult result = service.storeWithMetadata(metadata, file);
    return ResponseEntity
            .created(URI.create("/v1/files/" + result.id()))
            .body(result);
}
```

Again, this is an **illustrative method inside a controller**. The `metadata` part should have `Content-Type: application/json` so the appropriate message converter can deserialize it into a DTO. `@Valid` only works when Bean Validation and a provider are configured; it does not replace authorization or business-rule checks.

### 11.4. Configuring Multipart Size Limits

Spring Boot 3 example:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 12MB
```

`max-file-size` limits a single file; `max-request-size` limits the total multipart request per the framework/container handling mechanism. **Multiple small files can together exceed the request total**, and boundary/part-header overhead also consumes bytes.

This configuration **does not automatically control** raw `application/octet-stream`, JSON bodies, part counts, JSON nesting depth, post-decompression sizes, or lower limits enforced at a CDN/ingress. Verify behavior against your exact Spring Boot version, servlet container, multipart resolver, and deployed infrastructure.

### 11.5. Why Might the Controller Never Be Called?

An invalid multipart request may be rejected:

1. At the CDN/WAF due to an oversized body or headers.
2. At the reverse proxy due to exceeding request size or quota.
3. At the servlet container or multipart parser due to missing boundary, malformed part headers, or parser limits.
4. At Spring binding due to a missing `@RequestPart("file")` or JSON metadata deserialization failure.
5. In the service due to insufficient permissions, invalid file, or business quota.

Therefore, **never blame every `400`/`413`/`415` on the controller**. Inspect logs at the right hop and preserve correlation IDs when supported.

## 12. Common Errors and Appropriate Status Codes

| Scenario | Issue category | Typical status |
|---|---|---|
| Request-level `Content-Type` is `application/json` on a multipart-only endpoint | Unsupported media type | **`415 Unsupported Media Type`** |
| `multipart/form-data` missing `boundary` | Invalid multipart framing/parsing | **`400 Bad Request`** typically |
| Header boundary differs from body delimiters | Parser cannot split parts | **`400`** or implementation-specific error |
| Required `file` part missing | Field/binding contract | **`400`** or **`422`** per API |
| `metadata` part declares JSON with malformed syntax | Part content parse error | **`400`** typically |
| Valid JSON part syntax, yet `title` is blank | Validation/schema | **`400`** or **`422 Unprocessable Content`** per contract |
| Total multipart exceeds server limit | Request content too large | **`413 Content Too Large`** |
| Filename `../../secret` | Dangerous caller input; must reject/sanitize | **`400`/`422`** per contract; never write to disallowed paths |
| Invalid token | Authentication | **`401 Unauthorized`** with appropriate challenge |
| Not permitted to upload to folder/tenant | Authorization | **`403 Forbidden`** |
| `PUT` with mismatched `If-Match` | HTTP precondition | **`412 Precondition Failed`** |
| File uploaded successfully; server created resource | Success | **`201 Created`** typically appropriate |
| Server accepted file for later processing | Asynchronous | **`202 Accepted`**; processing not yet complete |

**There is no universal rule that "every multipart field error must return 422."** Frameworks often use `400` for parsing/binding, whereas APIs may design `422` for syntactically valid content that violates rules. What matters is that the HTTP status reflects the cause and the response carries a stable error code for clients.

### 12.1. Distinguishing Three Easily Confused Errors

**`400 Bad Request` – parser cannot understand body structure:**

```text
Content-Type: multipart/form-data; boundary=WrongBoundary

--ActualBoundary
Content-Disposition: form-data; name="file"; filename="a.txt"

ABC
--ActualBoundary--
```

**`415 Unsupported Media Type` – endpoint does not support the request-level media type:**

```text
Content-Type: application/octet-stream
Body: [raw file bytes]
Endpoint: only supports multipart/form-data
```

**`413 Content Too Large` – byte limit exceeded:**

```text
Content-Type: multipart/form-data; boundary=FormBoundary42
Body: [valid syntax, but total content is 30 MiB]
Server limit: 12 MiB
```

These three examples are **logical descriptions**, not complete HTTP messages. Fixing one error does not automatically eliminate others; adding a valid boundary can still produce `413` if the file is too large.

### 12.2. Structured Error Responses

For APIs supporting RFC 9457, Problem Details can be returned:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/missing-part",
  "title": "Required multipart field is missing",
  "status": 400,
  "detail": "Expected a form part named file.",
  "code": "MISSING_FILE_PART"
}
```

This is an **illustrative response omitting framing**. `code` is an API-defined extension, not a mandatory RFC 9457 field. Do not reflect tokens, cookies, internal storage paths, or user file contents in error messages.

## 13. Multipart Security: Correct Parsing Is Not Enough

### 13.1. Both Fields and File Parts Are Caller-Controlled

File content is not the only thing requiring validation. `name`, `filename`, part `Content-Type`, part count, ordering, field repetition, and text metadata can all be manipulated by the caller.

Key controls:

- **Allowlist field names** per contract; check for missing, extra, or duplicate parts on single-value fields.
- **Resource permissions**: never take `userId`/`tenantId` from a part and treat it as authorized.
- **Server-side storage keys**: never write files under raw `filename`.
- **True file type**: inspect bytes/format rather than relying solely on extension or declared media type.
- **Limits**: field count, part count, total bytes, per-file size, filename length, JSON depth, concurrent uploads.
- **Quarantine/scanning** based on risk level, plus controls for archives/formats that can harbor malicious payloads.
- **Never serve uploaded files** where browsers could interpret them as scripts sharing a privileged origin with the application.

### 13.2. Filenames Are a Common Vector for Path Traversal

**Unsafe** example in Java:

```java
// NEVER use a caller-supplied filename directly to construct a path.
Path output = uploadDir.resolve(file.getOriginalFilename());
Files.copy(file.getInputStream(), output);
```

This snippet illustrates a **dangerous anti-pattern**, not a recommendation. Callers can pass filenames containing `../`, other path separators, or OS-reserved names. The solution is to generate an independent name via ID/UUID or a safe storage key, store only the sanitized filename as metadata, and check permissions/quotas before publishing.

### 13.3. Parser Mismatches Across Two Layers Can Create Vulnerabilities

If a WAF, reverse proxy, and backend use different multipart parsers, they may disagree on:

- Which delimiters are considered valid.
- Whether malformed CRLFs, broken headers, or unterminated parts are accepted.
- How duplicate `name`/`filename`, part counts, and repeated fields are handled.
- How charsets or escape characters in filenames are decoded.
- How files with conflicting media types/extensions are treated.

An attacker can exploit discrepancies to smuggle data past one inspection layer while a downstream layer interprets it differently. Use mature parsers, reject ambiguous requests, disallow unintended overwriting by duplicate fields, and validate data **in the application itself** before any business side effect.

### 13.4. Temporary File Lifecycle and Transactional State

A reliable upload design typically:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant T as Temp / Quarantine
    participant S as Permanent storage
    C->>A: POST multipart/form-data
    Note over A: Check auth and permissions
    A->>T: Stream file parts under limits
    Note over A,T: Parse metadata, validate, inspect file
    alt Valid
        T->>S: Publish/commit safely
        A-->>C: 201 Created or final success
    else Invalid / over quota / client disconnect
        A->>T: Clean up temp data
        A-->>C: 400/413/415/422 if sendable
    end
```

This is a **reference architecture**. With `202 Accepted`, post-processing can continue asynchronously; clients need a status API to know when the file is truly ready. Never create a "completed" resource when only part of a multipart body has been received.

## 14. Multipart Through Proxies, HTTP/2, HTTP/3, and Redirects

### 14.1. Boundaries Keep Their Semantics at the Content Level

HTTP/1.1 uses a request-line, `Host`, and HTTP/1.1 framing. HTTP/2 and HTTP/3 represent method/authority with pseudo-headers, transmit content via DATA frames, and close streams. **In all three versions**, when the request `Content-Type` is `multipart/form-data`, the content **still uses boundaries to divide parts**.

| Layer | HTTP/1.1 | HTTP/2/3 |
|---|---|---|
| Reading request target | Request-line + `Host` | `:method`, `:scheme`, `:authority`, `:path` |
| HTTP body framing | Content-Length or valid transfer coding | DATA frames and stream lifecycle |
| MIME multipart parser | Uses boundary from `Content-Type` | **Still uses the exact same boundary rules** |
| Authorization/content validation | At application/gateway per policy | **Unchanged across HTTP versions** |

Do not use `Transfer-Encoding: chunked` in HTTP/2 or HTTP/3. Do not confuse the size of a DATA frame with the size of a file part.

### 14.2. Proxies May Buffer or Reject Before the Backend

A CDN, WAF, ingress, or servlet container may enforce its own **request content** and header field limits. Multipart also carries overhead, so a file "under 10 MiB" can still exceed a 10 MiB total-request limit at the gateway. Some proxies buffer the entire body before forwarding, meaning a Spring controller sees zero bytes until the proxy finishes receiving.

When debugging, identify **which hop produced the response**. A `413` from an ingress does not mean the Spring service ever ran. If TLS/DNS fails or the connection resets before a final response, the client may **receive no HTTP status at all**.

### 14.3. Redirects and Retries for Multipart

A large `POST` upload may receive `307 Temporary Redirect` or `308 Permanent Redirect`. Following these redirects requires preserving the method, and the client may have to **replay the entire multipart body**. If the file source is non-replayable or the stream has already been consumed, the retry may fail.

**Never automatically forward files or credentials to another origin** on an untrusted redirect. If the connection drops before the final response, the server may have already finished saving the file; never blindly retry a resource-creating POST without deduplication (such as an API-supported idempotency key or upload-status endpoint).

`Range` is normally used to **GET part of a representation for downloading**; it does not automatically create a "partial multipart upload." If resumable uploads are needed, design a session/offset/part-ID/checksum mechanism or use a dedicated upload protocol.

## 15. Practice Scenarios with Answers

### Exercise 1 — How Do Boundary and Delimiter Differ?

`Content-Type: multipart/form-data; boundary=XYZ123`. What are the part-opening delimiter and closing delimiter?

**Answer:** Part-opening: `--XYZ123`; closing: `--XYZ123--`, with CRLF per MIME structure. **The `boundary` parameter value does not include the `--` prefix of the delimiter.**

### Exercise 2 — Missing Boundary

The browser uses `FormData`, yet the developer manually adds `Content-Type: multipart/form-data` without `boundary`. Why does the server error?

**Answer:** The header fails to describe the delimiter used in the body, so the parser cannot find part boundaries. Let the browser generate the header automatically when using `FormData`.

### Exercise 3 — Two Kinds of `Content-Type`

The overall request is `multipart/form-data`, and the `metadata` part has `Content-Type: application/json`. Should the request header be changed to `application/json`?

**Answer:** No. The request remains multipart; the JSON media type applies only to the **`metadata` part**. Changing the request-level header will select the wrong parser.

### Exercise 4 — `name` vs. `filename`

A part has `Content-Disposition: form-data; name="avatar"; filename="a.png"`. Which field name should the Spring controller read?

**Answer:** `avatar`. `a.png` is the caller-declared filename, not the field name or a safe storage key.

### Exercise 5 — Raw vs. Multipart

A client runs `curl --data-binary @./a.pdf` against an endpoint accepting only `@RequestPart("file") MultipartFile`. Why is there no file part?

**Answer:** `--data-binary` sends **raw bytes**, without creating `multipart/form-data`, `Content-Disposition`, or a boundary. Use `curl -F 'file=@./a.pdf'` or change the endpoint contract.

### Exercise 6 — Multiple Files Sharing `name`

Two parts have `name="files"` with `filename="a.txt"` and `filename="b.txt"`. Should the server default to keeping only the last part?

**Answer:** No. Multiple files for one field are represented as **multiple parts with the same name**; the controller can bind them to a list/array if the API supports it. Never silently drop data by collapsing duplicate keys.

### Exercise 7 — Dangerous `filename`

A client declares `filename="../../config.yml"`. May the server use that value to save the file?

**Answer:** No. `filename` is untrusted data that can cause path traversal or overwrites. Generate a server-side storage key and sanitize the display name if needed.

### Exercise 8 — Small File, Larger Multipart Body

A 5 MiB file is packaged with several text fields. Why does the body exceed 5 MiB even though the file is exactly 5 MiB?

**Answer:** The body also contains boundary delimiters, CRLFs, part headers, and the contents of the other fields. You must distinguish **per-file limits** from **total request limits**.

### Exercise 9 — `filename*`

A developer claims RFC 7578 requires browsers to send `filename*=UTF-8''...` to support Unicode. Is that true?

**Answer:** False. RFC 7578 states **not to use RFC 5987 `filename*`** in `multipart/form-data`; handle filenames using compatible encoding rules and practices rather than assuming this parameter.

### Exercise 10 — Text Charset

The `note` part has `Content-Type: text/plain; charset=UTF-8`. Does that header apply to the bytes of a PDF `file` part?

**Answer:** No. That is a **part header** specific to `note`; the PDF part has its own byte content and media type.

### Exercise 11 — Is `_charset_` Guaranteed to Be Applied Identically by Every Parser?

A body contains a part `name="_charset_"` with value `UTF-8`. Can the application omit all charset rules of its own and assume every parser interprets it identically?

**Answer:** No. `_charset_` is a mechanism described in RFC 7578 for text defaults in certain cases, but you must verify how your framework/clients implement it and establish a clear contract. Never use it to decode binary file bytes.

### Exercise 12 — Malformed JSON Metadata

Multipart delimiters are valid and the file part is valid, but the `metadata` part declares JSON and contains `{"title":}`. What error is this?

**Answer:** **Malformed JSON syntax in the `metadata` part**, even though the multipart body was split into parts correctly. `400` is usually appropriate; do not call it a boundary error merely because final parsing failed.

### Exercise 13 — Missing Part vs. Empty Part

An API requires a `file` part. One client omits the part entirely, and another sends a `file` part with 0 bytes. Are they identical?

**Answer:** No. The first case is **missing the part**; the second has the part with empty content. The API must decide whether empty files are allowed and distinguish binding/validation accordingly.

### Exercise 14 — Does HTTP/2 Replace Boundaries?

A client sends multipart over HTTP/2. Since HTTP/2 uses DATA frames, can `boundary` be omitted?

**Answer:** No. DATA frames handle **HTTP framing**; the boundary is still required for the parser to split **MIME multipart parts** inside the request content.

### Exercise 15 — Browser CORS and File Uploads

A cross-origin frontend sends `FormData` successfully at the network level, but JavaScript cannot read the response due to missing CORS headers. Should `Authorization` be placed into a text part to fix CORS?

**Answer:** No. CORS governs how the browser reads responses, while authentication has its own mechanisms. Configure appropriate CORS response headers and preflight (if applicable), and continue checking user permissions. Never put tokens into form fields to evade headers or CORS.

### Exercise 16 — Error Appears Before the Spring Controller

A 20 MiB multipart upload receives `413` with no controller logs. Where could it come from?

**Answer:** A CDN, ingress, proxy, servlet container, or multipart parser may have rejected the content before the controller ran. Check limits at each hop and trace via correlation IDs/logs rather than assuming the app processed the file.

## 16. Multipart Design and Testing Checklist

| Question | Desired outcome |
|---|---|
| Does the request have a valid `Content-Type`? | `multipart/form-data; boundary=...` matches delimiters in the body. |
| Is the closing delimiter present? | `--boundary--` terminates cleanly with MIME-compliant CRLFs. |
| Are part headers distinguished from request headers? | `Content-Disposition` and part `Content-Type` are parsed at the right level. |
| Does every part have a `name` per contract? | No missing required fields or mismatched field names. |
| Is `filename` treated as untrusted data? | Server-generated storage key, no path traversal. |
| Is JSON metadata typed explicitly? | `metadata` part carries `Content-Type: application/json` when needed by the endpoint. |
| Are text charsets handled consistently? | Clear UTF-8/charset rules; binary file bytes are never decoded as text. |
| Are multiple parts with the same name supported? | API clearly defines list/array handling, order, and duplicate validation. |
| Are absent, empty, and null distinguished? | Binding and validation have clear criteria. |
| Are size limits enforced at every level? | Total request, per-file, part count, name/field lengths, quotas, and post-decompression limits. |
| Is the multipart parser maintained and tested? | Never split binary bodies manually by delimiter strings. |
| Are auth, permissions, and CSRF enforced as needed? | Yes; CORS is never used as an auth mechanism. |
| Are files safely processed before publishing? | Format checks, quarantine/scanning per risk, cleanup, and safe storage. |
| Tested through CDN/ingress? | Yes, since intermediate hops may reject before the controller. |
| Do retries/redirects preserve data and prevent duplicates? | Body replay, idempotency/upload-status checks, and trusted destinations. |
| Are failure cases explicitly tested? | Missing boundary, wrong boundary, empty file, duplicates, broken JSON, over-limit payloads. |

## Summary

**`multipart/form-data` is a structured body.** The **request-level `Content-Type`** declares the `boundary`; `--boundary` **delimiters** open each part and `--boundary--` closes the body. Each part has `Content-Disposition: form-data; name="..."` and may have a `filename` and its own `Content-Type`. **`name` identifies the form field, `filename` is an untrusted declaration of the filename**, and each part's content bytes may be text, JSON, or binary.

Reading multipart correctly requires distinguishing **HTTP framing** from **MIME boundaries**, **request fields** from **part headers**, and **successful parsing** from **data authorized for processing**. Let curl, browsers, or HTTP libraries generate boundaries; on the backend, enforce resource limits, check permissions, and store files safely. When errors occur, pinpoint whether the fault lies in the **request-level header, delimiter, part header, part content, schema, or business state**.

**Reference standards:** RFC 7578 (*Returning Values from Forms: multipart/form-data*); RFC 2046 (*Multipurpose Internet Mail Extensions, Part Two: Media Types*, multipart syntax); RFC 9110 (*HTTP Semantics*, methods, content, status); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 9457 (*Problem Details for HTTP APIs*). For browser `FormData` and `fetch`, consult WHATWG HTML/Fetch; for Spring Boot and curl, verify documentation for your exact versions and real deployment limits.
