# Contracts for Upload, Download, and Multipart Data

## 1. Files Are Also Data in the API Contract

A case-intake system asks customers to upload photos of ID documents, a PDF file, and descriptive fields such as document type and issue date. In the other direction, the system lets users download receipts or CSV reports. If the contract says only “upload file with POST” and “GET returns file”, essential questions remain unanswered:

- Is the file sent as a **direct binary body** or **a part inside multipart**?
- Is the descriptive metadata text, JSON, or a separate request? Which field names are required?
- What is the maximum byte size, which formats are allowed, and are hashes and content checks required?
- When returning `201`, has the server **stored the file**, **scanned it for safety**, or **finished business processing**?
- If the client loses the response after uploading, can it resend without creating duplicate files?
- On download, should browsers display the file inline or save it? Are byte-range resumes supported?
- Who is authorized to access it, does the URI expire, and may CDNs cache the file?

This is the subject of **Contracts for Upload, Download, and Multipart Data**, in the **Input Handling, Validation, and Updates** chapter of `INTEGRATION_API_FUNDAMENTALS`. Building APIs as communication contracts between systems requires defining **data representations, HTTP methods, status codes, input validation, security, reliability, performance, versioning, and compatibility** even for non-JSON payloads.

After this lesson, you will be able to:

1. Distinguish `multipart/form-data`, direct binary body uploads, and resumable multi-part upload protocols.
2. Correctly interpret `boundary`, `Content-Disposition`, per-part `Content-Type`, and accompanying metadata.
3. Write API contracts/OpenAPI definitions for requests combining files and data fields.
4. Specify validation, resource limits, cleanup of incomplete uploads, and safety scanning.
5. Design downloads with `Content-Type`, `Content-Disposition`, `ETag`, `Range`, access control, and caching.
6. Handle retries, idempotency, expiring signed URLs, and lost network responses.

## 2. Choose the File Transfer Model Based on Operation Semantics

Not every “multipart upload” refers to the same concept. Before designing endpoints, pick the right data model.

| Model | Illustrative request | When appropriate | What must be published |
|---|---|---|---|
| **Direct binary body** | `PUT /v1/files/f_17` with `Content-Type: image/png` | Client knows the target resource; payload is one file | Content type, size, validator, permissions, overwrite preconditions. |
| **Multipart form-data** | `POST /v1/attachments` with `Content-Type: multipart/form-data; boundary=...` | One request carrying file(s) plus fields | Part names, part counts, per-part MIME, metadata schema, atomicity. |
| **JSON with file reference** | `POST /v1/documents` sending `{"uploadId":"..."}` | File already uploaded or in a separate store; business step only links it | Upload ownership, TTL, scan status, permission to link to target resource. |
| **Stateful chunked upload** | `POST /v1/upload-sessions`, then `PUT /v1/upload-sessions/{id}/parts/{n}` | Large files, flaky networks, per-part retry needed | Part size, order, checksums, completion, session TTL, duplicate handling. |
| **Direct-to-object-storage upload** | API issues upload info; client sends bytes straight to storage | Offloads bandwidth/CPU from application server | Signed URL, bound method/headers, expiration, verification, scanning. |
| **File download** | `GET /v1/files/f_17/content` | Client needs bytes of an authorized file | MIME, suggested filename, byte ranges, cache, version, authz, errors. |

**Key distinction:** `multipart/form-data` is the **media type of a single HTTP message with parts**. “Multipart upload” in an object storage service may be a **protocol uploading byte chunks across multiple requests**. The two concepts are not automatically compatible and cannot be substituted without an explicit contract.

Nor must every file go through `POST multipart`. When an API receives a single file at an identified URI, `PUT` with a binary body can be simpler and easier to make idempotent.

## 3. Structure of multipart/form-data: One Body, Multiple Parts

Per RFC 7578, `multipart/form-data` uses multipart syntax with a **boundary** separating data parts. Request `Content-Type` declares the boundary; each part has its own headers and body.

An **illustrative** request sending a PDF with descriptive metadata:

```http
POST /v1/attachments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: multipart/form-data; boundary=UploadBoundary7f2

--UploadBoundary7f2
Content-Disposition: form-data; name="documentType"

IDENTITY_PROOF
--UploadBoundary7f2
Content-Disposition: form-data; name="metadata"
Content-Type: application/json

{"caseId":"case_42","description":"Tài liệu xác minh"}
--UploadBoundary7f2
Content-Disposition: form-data; name="file"; filename="evidence.pdf"
Content-Type: application/pdf

<binary PDF bytes>
--UploadBoundary7f2--
```

For readability, this example omits the explicit CRLF line endings used in real MIME framing, and `<binary PDF bytes>` is merely a byte placeholder, **not valid PDF data**. An HTTP library or browser encodes boundaries and framing per protocol rules; never build raw multipart bodies via string concatenation in application code.

### 3.1. Boundary Separates Parts

- The `boundary=UploadBoundary7f2` parameter in `Content-Type` tells the parser which delimiter separates parts.
- Each part starts with `--UploadBoundary7f2`; the final terminator uses `--UploadBoundary7f2--`.
- Boundaries must not collide with content inside part payloads; multipart libraries handle boundary selection.
- If a client manually sets `Content-Type: multipart/form-data` **without the boundary matching the body**, the server will fail to parse it.

**With browser `FormData`:** normally let the browser/`fetch` set `Content-Type` with its boundary automatically. Never manually force an incomplete multipart header just because an endpoint accepts files.

### 3.2. Content-Disposition Describes Each Part

Each part in `multipart/form-data` needs `Content-Disposition: form-data` and a `name` parameter matching the published form field name. For example, `name="file"` must match the contract; `filename="evidence.pdf"` is **client-declared filename metadata**, not proof of file safety or existence.

`filename` **may be omitted** in some cases. Do not rely solely on its presence to distinguish files from text fields: the server needs part schemas, limits, and agreed semantics.

Standard note: for **multipart/form-data**, RFC 7578 forbids using the RFC 5987/8187 `filename*` extended parameter syntax. Handle filename encoding per multipart rules and supported client conventions. This **differs** from `filename*` in the **download `Content-Disposition` response header**, discussed later.

### 3.3. Each Part Can Have Its Own Content-Type

The `metadata` part in the example is JSON, so it carries `Content-Type: application/json`. The `file` part is declared by the client as `application/pdf`. Plain text fields may use `text/plain` or the defined default; text **charset** must be clear when supporting multiple languages.

Request-level `Content-Type` is `multipart/form-data`, whereas **part-level** `Content-Type` describes the data inside that part. The server must not inspect only the request-level Content-Type and assume all parts are text or all parts are PDF.

### 3.4. Repeated Field Names and Multiple Files

A form may send multiple parts sharing `name="files"`:

```text
Content-Disposition: form-data; name="files"; filename="front.jpg"
Content-Type: image/jpeg

...bytes...

Content-Disposition: form-data; name="files"; filename="back.jpg"
Content-Type: image/jpeg

...bytes...
```

RFC 7578 allows multiple files via parts sharing the same name. The API must specify **how many times a field may repeat**, whether order matters, and how it maps to an array; never assume all parsers handle repeated fields identically.

For single-valued fields like `caseId`, define what happens if a client sends two differing `caseId` parts: rejecting ambiguous requests is usually safer than letting libraries pick the first or last value.

## 4. Defining Part Boundaries in the Contract

A multipart request does not itself declare all validation rules. Build a **part matrix**.

| Part | Required? | Content type | Count | Meaning/validation |
|---|---:|---|---:|---|
| `file` | Yes | `application/pdf` or `image/jpeg`, `image/png` | 1 | Main document bytes; 10 MiB cap in example contract. |
| `documentType` | Yes | UTF-8 text | 1 | Enum `IDENTITY_PROOF`, `ADDRESS_PROOF`. |
| `metadata` | No | `application/json` | 0–1 | Object with `caseId` and description; must be valid if present. |
| `attachments` | No | JPEG/PNG | 0–3 | Supporting images; total request bytes still capped. |

**Thresholds in the table are illustrative assumptions**, to be confirmed against product and infrastructure requirements. “Max 10 MiB file” must specify exact `MiB = 1,048,576 bytes`, while also capping total request size since multipart adds boundaries, headers, and extra fields.

The specification must also answer:

- Are unrecognized parts rejected or ignored? Can clients send future extensions?
- Can the `metadata` part carry JSON `null`? How does omitting it differ from `{}`?
- Is an empty (0-byte) `file` accepted or rejected?
- How are filenames with Unicode, `/`, or `\` handled?
- Is part ordering constrained? Usually avoid requiring part order unless strictly necessary.
- Must the whole request succeed atomically, or can individual files succeed with per-part results?

Note **business atomicity**: HTTP does not automatically enforce all-or-nothing across three files in one multipart request. If the contract demands “all or nothing”, the server must stage and commit/clean up accordingly. If partial success is allowed, design a transparent per-part status response instead of returning `201` as if everything succeeded.

## 5. Describing Multipart in OpenAPI

OpenAPI describes `multipart/form-data` via `requestBody.content`, part schemas, and `encoding` to declare per-part content types.

Abbreviated **OpenAPI 3.1** example:

```yaml
openapi: 3.1.0
info:
  title: Attachment API
  version: 1.0.0
paths:
  /v1/attachments:
    post:
      summary: Upload documents for a case
      requestBody:
        required: true
        content:
          multipart/form-data:
            schema:
              type: object
              required:
                - documentType
                - file
              properties:
                documentType:
                  type: string
                  enum: [IDENTITY_PROOF, ADDRESS_PROOF]
                metadata:
                  type: object
                  properties:
                    caseId:
                      type: string
                    description:
                      type: string
                      maxLength: 200
                file:
                  type: string
                  format: binary
                attachments:
                  type: array
                  maxItems: 3
                  items:
                    type: string
                    format: binary
            encoding:
              metadata:
                contentType: application/json
              file:
                contentType: application/pdf, image/jpeg, image/png
              attachments:
                contentType: image/jpeg, image/png
      responses:
        "201":
          description: Attachment resource created
          headers:
            Location:
              description: URI of the created attachment resource
              schema:
                type: string
        "400":
          description: Invalid multipart structure
        "413":
          description: Request exceeds size limit
        "415":
          description: Unsupported media type
        "422":
          description: Data understood yet invalid
```

`format: binary` is the standard OpenAPI convention for file data; actual wire framing comes from `multipart/form-data` and client libraries. The comma-separated `contentType` list under `encoding` in this example shows how OpenAPI lists accepted types for a part.

**OpenAPI does not check for malicious bytes, enforce total request size limits, or scan for malware.** The contract must back these up with additional rules, middleware, and server-side validation. Also test your client codegen: tools vary in how they handle JSON metadata parts, Unicode filenames, and repeated part names.

### 5.1. Watch Out When Placing JSON Inside Multipart

If `metadata` is published as an `application/json` part, the server must parse JSON and validate its schema. A form client sending a text field `metadata` containing string `{"caseId":"case_42"}` with a default text type will not automatically be parsed as JSON by every server. Both sides must agree on **part-level media types**.

For simple metadata of a few strings, separate text parts work well. For deeply nested objects, a JSON part or a separate JSON POST step is usually clearer. Avoid mixing wire formats casually just because a framework auto-coerces.

## 6. Synchronous Upload: Creating the Resource and Returning 201 Created

Suppose the server receives, checks size/type, authenticates, and stores the file in quarantine before publishing content. Once the **attachment resource** record is created, the API can return:

```http
HTTP/1.1 201 Created
Location: /v1/attachments/att_501
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "att_501",
  "fileName": "evidence.pdf",
  "contentType": "application/pdf",
  "sizeBytes": 829440,
  "status": "PENDING_SCAN",
  "_links": {
    "self": {"href": "/v1/attachments/att_501"}
  }
}
```

Here `201` states that **the attachment resource was created**, **not** that the file is publicly downloadable or cleared by security scans. `status: PENDING_SCAN` must have its own documented semantics and tracking link.

The client can `GET /v1/attachments/att_501` to poll status; only when the server reports `READY` per policy does the `content` link appear or serve downloadable bytes.

### 6.1. `Location` Identifies the Newly Created Resource

`Location` on `201 Created` gives the URI of the main created resource. If POSTing to `/v1/attachments`, return `/v1/attachments/att_501`; never force clients to guess paths by concatenating IDs or expose internal storage bucket URIs.

Never return internal URLs like `http://storage.internal/bucket/key` when public clients can only reach `https://api.example.test`. The gateway must construct trusted public URLs or use valid relative URIs—never build `Location` from unverified client `Host` headers.

### 6.2. When to Return 200, 204, or 201?

- `POST` creating a new attachment resource: `201` usually fits.
- `PUT` writing to a target URI where no resource existed before: `201` per HTTP.
- `PUT` replacing an existing resource's state: `200` or `204` usually fits per HTTP.
- `202` if the request **was accepted yet not yet completed** per the requested operation's semantics; provide a way to track completion.

Choose based on **what the server can guarantee when returning the response**, not merely because bytes started arriving.

## 7. Direct Binary Upload: PUT to an Identified URI

When uploading **a single file** and the client knows the target URI, PUT can be used:

```http
PUT /v1/files/file_901/content HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: image/png
If-None-Match: *

<PNG binary bytes>
```

`If-None-Match: *` is a precondition requesting **create only if the target resource has no current representation**. If unsatisfied, the server returns `412 Precondition Failed`. Distinguish `/v1/files/file_901/content` from metadata `/v1/files/file_901` and clarify whether standalone content creation is allowed.

PUT has **idempotent** semantics in HTTP: identical requests to the same target share the same intended effect. Still, do not assume PUT can be retried blindly without care:

- If using `If-None-Match: *` and the first call succeeded, a retry returns `412`. That **does not by itself prove** the first call created it; another caller might have created it first.
- If PUT overwrites existing files, use `If-Match` or versioning policies to prevent concurrent lost updates.
- Security scans, events, logs, and downstream pipelines can have side effects; backend logic must prevent unintended duplicate processing.
- `Content-Type` must match allowed data; do not accept arbitrary bytes labeled `image/png`.

### 7.1. Integrity and Checksums

When file corruption in transit or storage is a material risk, an API can publish checksums/digests. For instance, `Content-Digest` per RFC 9530 describes content hashes using Structured Fields syntax, which the server compares against actual received bytes.

A **conceptual** flow (not a ready-to-paste header):

```text
Client computes SHA-256 over the exact bytes to send.
Client attaches Content-Digest with Base64 digest per RFC 9530.
Server recomputes over received bytes and compares before confirming.
If mismatch, reject and do not publish the file.
```

**Checksums do not prove a file is safe** and do not replace TLS or authentication. Matching hashes only verify byte integrity for the defined algorithm and scope. If files undergo compression, image transformation, or re-encoding, specify whether the hash applies to **uploaded bytes** or **post-transform canonical bytes**.

## 8. 202 Accepted: Bytes Received, Yet Processing Unfinished

A system may need to scan for malware, extract metadata, run OCR, or generate thumbnails before the file is usable. When an API accepts a **document-processing request** without completing the requested work yet, `202 Accepted` may fit:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_811
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op_811",
  "status": "PENDING",
  "statusUrl": "/v1/operations/op_811"
}
```

**Note:** `Location` in `202` here serves as a **monitoring URI per explicit API convention**, not a universal default mandate of RFC 9110 for every 202 response. Another API might place the status URI in the body or a `Link` header.

When the client calls `GET /v1/operations/op_811`:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op_811",
  "status": "RUNNING",
  "phase": "SECURITY_SCAN"
}
```

When finished:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op_811",
  "status": "SUCCEEDED",
  "result": {"href": "/v1/attachments/att_501"}
}
```

`200 OK` on GET status only confirms **reading the operation succeeded**; processing outcome lives inside `status`. `FAILED` can be a terminal status returned inside a `200` body if the status API itself works normally.

### 8.1. Quarantine Before Publishing

A secure upload workflow typically includes:

```mermaid
flowchart TD
    A[Client sends bytes and metadata] --> B[Gateway: auth, size/rate limits]
    B --> C[Server parses multipart and validates schema]
    C --> D[Stream to staging/quarantine zone]
    D --> E[Verify signature, file type, checksum]
    E --> F[Scan and process per policy]
    F --> G{Passed checks?}
    G -- No --> H[REJECTED; refuse publication and clean staging]
    G -- Yes --> I[Commit metadata and READY status]
    I --> J[Allow authorized downloads]
```

This diagram separates **receiving bytes**, **safe processing**, and **publishing the resource**. For async processing, document intermediate states and staging retention windows. If a request disconnects mid-upload, the server must clean up partial uploads so unverified objects never become public.

## 9. Validating Files: Never Trust Client-Declared Filenames and MIME Types

Any uploaded file is **untrusted input**, even from an organizational client. Parsers, decompressors, image/PDF libraries, antivirus engines, and OCR pipelines can all encounter malformed or crafted exploit payloads.

### 9.1. Validation Layers

| Check layer | Example | Why needed |
|---|---|---|
| **Authentication/authorization** | May the caller add files to `case_42`? | Prevent writing into someone else's case. |
| **HTTP limits** | Content length, total streamed bytes, header count, upload timeout | Defend against overload and slowloris uploads. |
| **Multipart syntax** | Valid boundary, part headers, part counts, no ambiguous fields | Avoid parser confusion or smuggling. |
| **Metadata schema** | Valid `caseId` type, `documentType` in enum | Enforce business contract. |
| **Part sizes** | Main file max 10 MiB, max 3 supporting images | Bound RAM, disk, and cost. |
| **Allowed file types** | Only PDF, JPEG, or PNG per use case | Reduce attack surface. |
| **Byte signatures/structure** | Magic bytes, safe parsers, actual content inspection | Defeat spoofed extensions or fake MIME headers. |
| **Safety scanning** | Malware scan, policies on scripts/macros/active content | Prevent publishing dangerous payloads. |
| **Business rules** | Document numbers, image dimensions, max page counts | Ensure usable data for workflows. |
| **Lifecycle** | Staging → scanning → ready/rejected, TTL | Never publish unvetted files or leak abandoned ones. |

**Filenames, extensions, and part `Content-Type` headers are merely client claims.** The server must inspect contents proportionally to risk. Never check only `.pdf` extensions and accept arbitrary bytes, nor check only a few magic bytes while ignoring dangerous structure in the rest of the file.

### 9.2. Treat Filenames as Untrusted Metadata

Clients can send:

```text
../../admin.csv
C:\users\name\secret.pdf
evidence.pdf.exe
ảnh-định-danh.png
report<script>.html
```

The server should store files under a **server-generated storage key**, such as `att_501/blob`, never using the client's `filename` directly as a filesystem path. If retained, the original name serves only display/download purposes after length capping, normalization per policy, and stripping/escaping dangerous characters.

Defend against path traversal, file overwrites, control characters, confusing Unicode, OS reserved device names, and leaking internal paths. **Never concatenate `filename` onto a system path and assume a multipart library made it safe.**

### 9.3. Controlling Compressed Files and Complex Payloads

A tiny ZIP can decompress into massive output (*decompression bomb*); PDFs/images can contain structures triggering excessive CPU/RAM in parsers. When processing:

- Cap total decompressed bytes, entry counts, directory depth, and CPU time.
- Use up-to-date parsing libraries running with least privilege and sandboxing when appropriate.
- Never open uploaded files with over-privileged software or services.
- When accepting ZIPs, validate internal entry paths to prevent writing outside target directories (Zip Slip).
- For CSVs or spreadsheets exported back to users, watch for **formula injection** if user-supplied values can be interpreted as formulas by spreadsheet apps.

Exact controls depend on content type; no single validation routine covers all file formats.

## 10. Resource Limits and Errors During Uploads

You cannot rely solely on client-supplied `Content-Length`. Requests may stream with chunked framing or lie about size. The system must **count actual received bytes** and enforce limits at appropriate tiers.

### 10.1. Limits to Include in the Contract

- **Per-file** size, **total per-request** size, part count, text field sizes, filename length.
- Concurrent uploads per user/tenant, bandwidth, upload timeout, processing timeout.
- Storage quotas and cleanup policies for abandoned/failed uploads.
- Supported formats, max page counts, or max pixel dimensions if processed.
- Behavior when quota runs out or a file is rejected after bytes finish uploading.

### 10.2. Common Status Codes

| Status | Appropriate situation | Guidance for client |
|---|---|---|
| `400 Bad Request` | Malformed multipart syntax, missing boundary/required part per contract | Fix request structure. |
| `401 Unauthorized` | Unauthenticated | Do not keep retrying bytes without valid credentials. |
| `403 Forbidden` | Unauthorized to upload to target object | Knowing a case ID does not grant write access. |
| `404 Not Found` | Parent resource missing/hidden | Do not disclose existence of unauthorized data. |
| `409 Conflict` | Duplicate request/in-progress/business state conflict | Check situation; do not retry blindly. |
| `412 Precondition Failed` | `If-Match` or HTTP precondition failed | Fetch latest state/validator. |
| `413 Content Too Large` | Request exceeds server size limit | Do not retry same file unchanged. |
| `415 Unsupported Media Type` | Request or part has unsupported format per contract | Send valid content type. |
| `422 Unprocessable Content` | Parsed successfully yet file/schema/semantics violate rules | Fix file or metadata. |
| `429 Too Many Requests` | Upload rate limit exceeded | Back off; respect `Retry-After` if present. |
| `500`/`503`/`504` | Server or intermediary failure | Uncertain if file was saved; query status before resending. |

No standard mandates `400` vs. `422` for every validation failure; **the API contract must pick and publish a consistent policy**.

When errors carry a body, `application/problem+json` (RFC 9457) can be used:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/file-too-large",
  "title": "Uploaded file exceeds limit",
  "status": 413,
  "detail": "The primary file must not exceed 10 MiB.",
  "maxBytes": 10485760
}
```

`maxBytes` here is an **API-defined extension member**; RFC 9457 does not require it. If the server detects an exceeded threshold before finishing reading the body, it may abort/close the connection per protocol mechanics; clients should not assume every rejected upload yields a neat JSON error body.

## 11. Download: A Response Must Accurately Describe Bytes and Usage

When clients download files, the server usually returns content on `GET`. Responses should state **file type**, how browsers should handle it, and caching policy.

Example CSV download:

```http
GET /v1/reports/r_501/content HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: text/csv
```

```http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="sales-report.csv"
Cache-Control: private, no-store
X-Content-Type-Options: nosniff

<CSV bytes>
```

`<CSV bytes>` is illustrative. For real files, stream bytes matching the declared type and length/framing; never wrap CSV inside JSON while still claiming `Content-Type: text/csv`.

### 11.1. Content-Type Is the Returned Representation Type

`Content-Type: application/pdf`, `image/png`, `text/csv`, or `application/octet-stream` identifies the payload type. If the server does not know the exact type, `application/octet-stream` can represent generic binary data, yet **does not make unsafe bytes safe**.

When systems let users upload HTML/SVG and serve them back on the application origin, browsers may execute scripts inside the site's security context. Consider `attachment`, `nosniff`, a separate sandboxed origin, and strict content policies rather than trusting extensions.

### 11.2. Content-Disposition: Inline or Attachment?

| Value | Common practical meaning | Considerations |
|---|---|---|
| `Content-Disposition: inline` | Browser may display directly if supported | Use only for allowed content types after evaluating active-content risks. |
| `Content-Disposition: attachment` | Suggests browser save/download instead of inline rendering | Appropriate for reports, documents, or downloadable files. |
| `filename="report.csv"` | Suggested download filename | Browsers may alter/sanitize it; cannot force overwriting user files. |
| `filename*=UTF-8''...` | Supplies internationalized filename per HTTP response syntax | Distinguish from `filename*` **disallowed** inside `multipart/form-data` parts per RFC 7578. |

Example downloading an accented filename:

```http
Content-Disposition: attachment; filename="bao-cao.csv"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.csv
```

Per RFC 6266, `filename` and `filename*` let servers supply both an ASCII fallback and an encoded filename for supporting clients. Clients should still **handle received filenames safely**, never trusting paths or control characters from servers or user-uploaded metadata.

### 11.3. Content-Length, HEAD, and ETag

- `Content-Length` indicates payload length per HTTP rules and must match transmitted bytes when sent; avoid keeping an uncompressed length after compression/transformation.
- `HEAD` queries GET-equivalent metadata without a body; handy when clients want file type, size, or validators before downloading.
- `ETag` or `Last-Modified` enables version checks. If files can change, design URIs and validators so two versions are never spliced together.
- `Cache-Control` governs caching; private files usually need `private` or `no-store` per sensitivity, never defaulting to public caching.

A `HEAD` response can include the `Content-Length` corresponding to the GET body it would have sent; **`HEAD` has no response body**.

## 12. Byte-Range Downloads: Range, 206, and 416

For large files, clients may want to resume interrupted downloads. HTTP supports **range requests** when advertised and implemented properly.

Client requests the first 1 KiB:

```http
GET /v1/files/f_17/content HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Range: bytes=0-1023
```

If the selected file is **5000 bytes** long and the server supports byte ranges, illustrative response:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Accept-Ranges: bytes
Content-Range: bytes 0-1023/5000
Content-Length: 1024
ETag: "file-f_17-v4"
Cache-Control: private, no-store

<exactly 1024 bytes>
```

`<exactly 1024 bytes>` is a placeholder; actual responses must contain exact 1024 bytes. `Content-Range` reports **the byte range and total length of the selected representation**. `206` does not mean a broken file or incomplete upload; it states the server returned a **requested slice of the content**.

### 12.1. When a Range Is Unsatisfiable

For a 5000-byte file, `Range: bytes=8000-9000` is unsatisfiable. The server can return:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */5000
Cache-Control: private, no-store
```

Never return `206` for a non-existent range or with a mismatched `Content-Length`. If the server **ignores `Range`**, returning `200 OK` with the full payload is valid; the client must recognize `200` as the complete file rather than appending bytes onto an earlier partial download as if it were `206`.

### 12.2. If-Range and Validators

If a file can mutate between downloads, clients can use `If-Range` with an appropriate **strong ETag** to resume **only if the representation is still the exact same version**. If the condition fails, the server returns the full representation instead of a range per HTTP rules.

**Never stitch bytes from two different file versions**: the resulting file corrupts even if per-chunk checksums look fine. Immutable versioned file URLs or hash-addressed URLs simplify resume handling for clients.

### 12.3. Compression and Ranges

Byte ranges apply to the **selected representation**, so `Content-Encoding` (e.g., gzip) affects which bytes ranges index into. If clients need resumes over original file bytes, both sides must understand representation and content negotiation; never slice ranges against an uncompressed file while sending headers for a compressed variant. Test `Accept-Encoding` and `Vary` when CDNs/proxies transform payloads.

## 13. Large File Uploads: Contracted Resumable and Chunked Uploads

For multi-GiB files or unstable mobile links, clients avoid re-uploading from byte zero after disconnects. You can design a stateful **upload session**.

### 13.1. An Illustrative Chunked Protocol

1. `POST /v1/upload-sessions` with size, content type, and expected overall checksum; server creates a session.
2. Server returns `201 Created` and `Location: /v1/upload-sessions/us_71`.
3. Client uploads parts via `PUT /v1/upload-sessions/us_71/parts/1`, `.../parts/2`. Each part is a direct binary body; the API defines part sizes, ordering, and checksums.
4. Client calls `GET /v1/upload-sessions/us_71` to see which parts succeeded, rather than guessing from missing responses.
5. Client sends `POST /v1/upload-sessions/us_71/completions` or an equivalent **contract-defined action** to finalize.
6. Server verifies all parts, overall hash, permissions, and scans the file before exposing the ready resource.

Example session creation:

```http
POST /v1/upload-sessions HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json
Idempotency-Key: upload-intent-01

{
  "fileName": "archive.pdf",
  "sizeBytes": 52428800,
  "contentType": "application/pdf"
}
```

Response:

```http
HTTP/1.1 201 Created
Location: /v1/upload-sessions/us_71
Content-Type: application/json

{
  "uploadId": "us_71",
  "partSizeBytes": 5242880,
  "expiresAt": "2026-11-28T12:00:00Z",
  "status": "OPEN"
}
```

PUT part:

```http
PUT /v1/upload-sessions/us_71/parts/1 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/octet-stream
If-None-Match: *

<binary part bytes>
```

**This is an illustrative application protocol, not a universal HTTP resumable upload standard.** In particular, do not assume sending `Content-Range` on PUT “appends to a file” unless the endpoint explicitly defines it and aligns with HTTP semantics; HTTP `Range` primarily serves GET byte selection. Other resumable protocols define their own metadata for offsets, chunk IDs, checksums, and duplicate rules.

### 13.2. Part-Level Idempotency

If `PUT /parts/1` is designed to write **specifically part 1** with a fixed checksum, retrying with identical bytes can be safe. If the part already exists and the request sends `If-None-Match: *`, the server returns `412`; the client should query part status/hash to verify **the right bytes** were saved rather than blindly treating every `412` as success.

For session completion, prevent two concurrent completion calls from creating two attachments; use idempotency keys, atomic state transitions, and session-scoped uniqueness. If the completion response is lost, query the session/result before re-issuing completion.

### 13.3. Cost and Cleanup of Abandoned Sessions

Sessions may never finish if clients drop offline or cancel. The server needs TTLs, storage quotas, garbage-collection jobs, abandoned-upload metrics, and session cancellation rules. Never retain hundreds of unverified parts indefinitely simply because quotas only count “completed” files.

## 14. Direct-to-Storage via Signed URLs: Separating Data Plane and Control Plane

For large files, an API may grant clients credentials to upload straight to object storage. Typical architecture:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Business API
    participant S as Object Storage
    participant W as Scan Worker
    C->>A: POST /upload-authorizations + metadata
    A-->>C: Expiring signed URL + method/headers
    C->>S: PUT bytes using signed URL & conditions
    S-->>C: Confirm bytes received
    C->>A: POST /uploads/{id}/completions
    A->>S: Verify object, size, checksum
    A->>W: Request scan & metadata verification
    W-->>A: Scan result
    A-->>C: Attachment READY / REJECTED via status API
```

Server-side verification is crucial: **never blindly trust a client claiming “I finished uploading”**. Verify the object actually exists, belongs to the right upload ID/tenant, and matches granted size and content rules.

### Security Clauses for Signed URLs

- URLs remain valid only as long as risk warrants, restricting HTTP method and destination path.
- If the signature binds `Content-Type`, checksum, or other headers, the client must send **those exact signed values**; altering them causes rejection.
- Never leak signed URLs into public logs, analytics, referrers, or unprotected messages; the URL acts as a capability token.
- Enforce quotas, rate limits, upload creation permissions, and size limits at both authorization and verification time.
- Objects must land in private/quarantine buckets before inspection; never let clients pick arbitrary public locations.
- When a URL expires, offer a way to reissue or resume the session rather than forcing uncontrolled duplicate business intents.

**An expiring signed URL does not replace application-level authorization.** Which case a file links to, who may download it, and when it takes effect must still be decided by the authoritative service.

## 15. Secure Downloads: Authorization, Caching, URLs, and Redirects

### 15.1. Resource IDs Are Not Proof of Access

`GET /v1/attachments/att_501/content` must verify the caller is authorized to view that attachment/case—not merely that `att_501` exists. For sensitive files, control **response body, headers, caching, logging, and CDNs**.

### 15.2. Caching Must Match Data Sensitivity

An immutable public image can use public caching with versioned names and long TTLs; an identity document may require:

```http
Cache-Control: private, no-store
```

`private` forbids shared caches from storing it, while `no-store` forbids caching altogether per HTTP policy; the two directives are not identical. When serving personalized files via CDNs, verify cookies, `Authorization`, tokens, cache keys, `Vary`, and scoping. Cross-tenant cache pollution is a severe data leak.

### 15.3. Redirects When Files Live in Storage

An API may redirect to an expiring download URL if permitted by contract:

```http
HTTP/1.1 303 See Other
Location: https://downloads.example.test/objects/signed-file-url
Cache-Control: no-store
```

The `Location` target here is illustrative; in practice it may carry signed tokens and must be protected. Clients must ensure the URL belongs to an allowed origin and **never forward `Authorization` headers to different hosts**. HTTP libraries differ in redirect handling; test redirect and credential policies explicitly.

`303 See Other` fits when directing clients to fetch another resource via GET. `307`/`308` preserve the original method on redirect, so avoid using them loosely if replaying POST/PUT to a new target could trigger side effects or leak data.

### 15.4. Protecting Against Active Content on Download

If a server returns HTML/SVG or browser-executable types under the application's origin, downloaded content can introduce XSS/session-reading risks. You must:

- Maintain an allowlist of file types and inspect content before publishing.
- Use `Content-Disposition: attachment` when content must not execute inline in browsers.
- Consider `X-Content-Type-Options: nosniff` and isolating untrusted content onto a separate origin.
- Never derive `Content-Type` from unverified user-supplied extensions.
- Prevent filenames and headers from allowing newline injection or invalid values.

## 16. Timeouts, Retries, and Deduplication in Upload/Download

### 16.1. When Upload Receives No Response

A client sends `POST /v1/attachments`; the server stores it and creates `att_501`, yet the `201` response is lost. From the client's perspective, a timeout means only **no outcome was received**, not that the upload failed.

If the client resends a POST with a fresh key, the system may create a duplicate `att_502`. For critical uploads, the contract needs:

1. Clients generate a stable `Idempotency-Key` before the first attempt and reuse it across retries of the same intent.
2. The server binds the key to tenant, endpoint/operation, and meaningful metadata/content, persisting results durably.
3. Two requests with the same key and payload never create two resources; differing payloads return a conflict error per policy.
4. A lookup endpoint by upload/session/clientRequestId exists if the initial response is lost.
5. Manage key retention TTL, concurrent duplicate contention, and in-progress scan/processing states.
6. When outcomes are uncertain, clients reconcile instead of blindly issuing new intents.

**`Idempotency-Key` is an application contract if supported by the server**, not an automatic feature of HTTP POST or `multipart/form-data`. For large byte streams, the server must match payloads via checksums/metadata and guard concurrent duplicates rather than necessarily buffering the entire request body for comparison.

### 16.2. Download Retries Differ from Upload Retries

GET is safe/idempotent in HTTP when the endpoint honors read semantics. Retrying GET is usually safer, yet still account for:

- Did the file version change between the initial fetch and retry?
- Were already-received bytes verified before resuming?
- Did a signed URL expire mid-transfer?
- Is the download subject to rate limits or access quotas?
- Might a redirect move to another host where tokens must not be forwarded?

For small files at stable URLs, retrying the full GET is simple. For large files, use `Range`/`If-Range` and strong validators if supported by the server.

### 16.3. Gateways Can Time Out Before the Backend Finishes

A proxy or gateway returning `504 Gateway Timeout` when upstream is slow does not prove the file was not saved. Ensure gateways and service meshes do not automatically retry POST uploads indiscriminately. If a large stream breaks mid-hop, the backend may have received most bytes; staging/cleanup and operation-status flows must handle uncertain states.

## 17. Performance and Operational Observability

Upload/download operations consume substantial bandwidth and resources. Design data paths so they do not starve ordinary JSON APIs.

| Aspect | Solution to consider | What to measure/test |
|---|---|---|
| **Streaming** | Stream bytes to staging instead of buffering whole files in RAM | Peak memory, backpressure, timeouts. |
| **Request limits** | Enforce limits from gateway down to service and storage | `413`, quotas, part counts, abandoned requests. |
| **Scan/transform** | Async workers, bounded queues, quarantine | `PENDING_SCAN` → `READY` latency, failure rate. |
| **Resumable upload** | Sessions and independent part retries | Completion rate, retried bytes, TTL cleanup. |
| **Large downloads** | Range, controlled CDNs, expiring URLs | Throughput, 206/416, cache hits, freshness. |
| **Checksums** | Verify integrity at appropriate boundaries | Mismatches, hashing CPU cost, corrupted files. |
| **Security** | Private storage, per-attachment authz, scanning, no-sniff | Cross-tenant access, malicious files, token leaks. |
| **Tracing/audit** | Upload ID, attachment ID, operation ID, trace context | Correlate logs across client–gateway–service–storage. |

In logs, never record raw file bytes, signed URLs, tokens, or sensitive metadata. Log size, verified MIME, result codes, resource IDs, scan status, policy-compliant tenant identifiers, durations, and rejection reasons. When emitting events like `AttachmentReady`, include event ID/version so consumers handle duplicates or out-of-order delivery.

Also define **storage cost** and lifecycle rules: how long staging/quarantine files remain, whether thumbnails can be regenerated, policy-governed data retention/erasure, and how linked files are deleted when parent business records are deleted.

## 18. End-to-End Contract Testing

Test **through the actual public endpoint** used by clients—including gateway, reverse proxy, and CDN/storage if present—rather than unit-testing only the multipart parser.

| Scenario | Expectation |
|---|---|
| Multipart with valid boundary and required parts | Server receives and validates fields/files; returns contract status and resource. |
| Missing boundary or boundary mismatching body | Syntax rejected; no READY attachment created. |
| `documentType` missing, duplicated twice, or out of enum | Consistent validation error; never arbitrarily picks one value. |
| `metadata` is schema-valid JSON part | Parses Unicode, field types, bounds, and permissions. |
| `metadata` sent as text instead of JSON | Accepted or rejected per contract, never coerced arbitrarily by parser. |
| Empty file part or wrong extension | Validated per file type; invalid files never published. |
| Extension `.pdf` yet bytes are not PDF | Does not trust filename; inspects actual content. |
| File exceeds max without `Content-Length` | Server still bounds actual received bytes and cleans up properly. |
| Too many parts or repeated field names | No resource exhaustion or ambiguous parsing. |
| Filename with path traversal, control chars, Unicode | No path traversal/header injection; stored and returned safely. |
| Multipart with one invalid file and one valid file | All-or-nothing or partial success matches contract. |
| Upload succeeds yet scan unfinished | Resource cannot be downloaded before READY; status accurate. |
| Scan fails or worker restarts | Final status/reconciliation/cleanup accurate; unvetted file never exposed. |
| POST commits yet response lost | Retry with same key/lookup creates no duplicate attachment. |
| PUT with `If-None-Match: *` on existing file | Returns `412` per precondition; no overwrite. |
| Two upload sessions complete concurrently | Never creates two results from one session; checksums and status accurate. |
| GET file with `Content-Disposition` | Browser receives safe name, accurate MIME, and bytes. |
| HEAD file | Metadata matches GET without a response body. |
| Valid range `bytes=0-1023` | Exact `206`, `Content-Range`, and length. |
| Out-of-bounds range | `416` with appropriate Content-Range if provided; no bad data. |
| Resume when ETag changes | Never splices bytes from two versions. |
| Personalized file and another tenant | No unauthorized downloads/metadata reads; no shared-cache leaks. |
| Redirect to expiring download URL | Never sends Authorization to disallowed origin; TTL honored. |
| Signed URL expires after upload completes | Mechanism to request new URL or query resource without duplicate uploads. |

### 18.1. Sending Multipart with curl

In a test environment with `./evidence.pdf`, you can invoke:

```bash
curl -i --max-time 60 \
  -H 'Authorization: Bearer <test_token>' \
  -F 'documentType=IDENTITY_PROOF' \
  -F 'metadata={"caseId":"case_42","description":"Tài liệu xác minh"};type=application/json' \
  -F 'file=@./evidence.pdf;type=application/pdf' \
  'https://api.example.test/v1/attachments'
```

`-F` automatically generates the multipart body and boundary. Never manually set `Content-Type: multipart/form-data` without a boundary. When working with real files, avoid leaving tokens in shell history and use safe test credentials.

### 18.2. Downloading Files and Inspecting Responses

```bash
curl -i --max-time 30 \
  -H 'Authorization: Bearer <test_token>' \
  'https://api.example.test/v1/attachments/att_501'
```

To save bytes **without mixing headers into the file**:

```bash
curl --fail-with-body --location --max-time 60 \
  -H 'Authorization: Bearer <test_token>' \
  --output downloaded-report.csv \
  'https://api.example.test/v1/reports/r_501/content'
```

Depending on tools and redirect policies, control forwarding credentials to other hosts. `--location` automatically follows redirects, so use it only against verified hosts and never on untrusted URLs. `example.test` is an illustrative domain, not a live API.

Test partial downloads:

```bash
curl -i --max-time 30 \
  -H 'Range: bytes=0-1023' \
  'https://api.example.test/v1/files/f_17/content'
```

For binary responses, save headers and output separately in real tests to avoid binary payloads garbling your terminal.

## 19. Case Study: Document Intake Platform

An accounting platform has these requirements:

- Users submit an invoice PDF (max 20 MiB), company code, and notes.
- Up to two JPEG photos of supporting vouchers may be attached.
- Files must pass safety scanning before accountants can download them.
- Upon receipt, the system creates an attachment ID and a scan job. Scanning can take several minutes.
- Clients frequently use mobile networks; lost responses after upload are common.
- Once ready, PDFs are downloaded via a stable URI with tenant-scoped permissions; large reports support Range.
- The client library currently plans to send `Content-Type: multipart/form-data` **without a boundary**.
- One team member proposes saving files directly under `filename` and exposing them via public URLs.

### Questions

1. Which upload model fits PDF + metadata + supporting images? State part names, media types, and limits.
2. Why does request-level `multipart/form-data` need a boundary? How should browsers/curl handle it?
3. When the server has stored the attachment yet not finished scanning, can it return `201` or `202`? What must be clarified?
4. If a `201` or `202` response is lost after the server persists data, what mechanism prevents clients from creating duplicate files?
5. Why can you not trust `filename`, extensions, and part-level `Content-Type`?
6. Design the PDF download response with appropriate `Content-Type`, `Content-Disposition`, and `Cache-Control`.
7. For a 5000-byte file, what metadata must a successful `Range: bytes=0-1023` return? When the file version changes, how do you prevent splicing wrong bytes?
8. If accounting staff download via expiring signed URLs, how must permissions, TTL, and credential forwarding be controlled?
9. List at least five priority contract tests for correctness and security.

### Suggested Answers

- **(1)** Use `POST /v1/attachments` with `multipart/form-data`: required PDF part `file`, required text `companyCode`, optional `note`, and `images` repeated 0–2 times as JPEG. Specify max per-file size, total body size, part counts, and validation.
- **(2)** The boundary marks part limits; let HTTP libraries/browsers/curl generate the body and matching header. Never send a multipart header lacking the boundary parameter.
- **(3)** `201` fits if the **attachment resource was created**, provided the body states `PENDING_SCAN` and blocks downloads until ready. `202` fits if the request was **accepted for unfinished processing**; status location is an API convention to document. Never use either status to claim scanning already passed.
- **(4)** Clients generate a stable intent key/ID, the server deduplicates, and a resource/operation lookup endpoint exists; timeouts never prove failure.
- **(5)** Names and MIME are client-claimed, spoofable, and prone to path traversal; store under server-assigned storage keys, inspect bytes, and scan for safety.
- **(6)** `Content-Type: application/pdf`, `Content-Disposition: attachment; filename="invoice.pdf"`, `Cache-Control: private, no-store` for private documents; enforce authorization on the content endpoint.
- **(7)** `206 Partial Content`, `Content-Range: bytes 0-1023/5000`, `Content-Length: 1024`, and an appropriate validator; use `If-Range`/strong ETag on resume.
- **(8)** Keep signed URLs short-lived, never log or post them publicly, enforce origin and credential hygiene; downloads must still align with authorization/capability policies.
- **(9)** Test bad boundaries, spoofed MIME, oversized files, path-traversal filenames, lost response after commit, scan failures, cross-tenant downloads, Range/ETag, and private caching.

**Extension exercise:** Design a 3-part upload session flow simulating lost responses on part 2 and on completion. Write the contract so the client can verify saved parts, the server never creates two attachments, and no file enters `READY` status before checksum verification and safety scanning complete.

## 20. Pre-Release Contract Checklist

- [ ] Clearly selected **binary body**, `multipart/form-data`, upload session, or direct-to-storage.
- [ ] For multipart, documented **boundary, part names, per-part MIME, repetition counts, ordering, and JSON metadata**.
- [ ] Defined required/optional/null, enums, lengths, part counts, and byte limits.
- [ ] Server never trusts client `filename`, extensions, or MIME; inspects bytes, parsers, and scans proportionally to risk.
- [ ] Unsafe or incomplete files are never exposed publicly; staging/quarantine and cleanup exist.
- [ ] Explicitly defined **which resource is created** on `201` and **what remains pending** on `202`.
- [ ] Provided `Location`/status URL, state machine, and post-timeout lookup mechanism.
- [ ] Retries are bounded; Idempotency-Key or upload sessions prevent duplicate side effects.
- [ ] Downloads return accurate `Content-Type`, appropriate `Content-Disposition`, and safe filename handling.
- [ ] If supporting resume, `Range`, `206`, `416`, and `ETag`/`If-Range` are tested against exact representation bytes.
- [ ] Per-resource and tenant authorization, CDN/cache controls, signed URLs, and redirects are enforced.
- [ ] Quotas, backpressure, timeouts, TTL cleanup, and operational observability are in place.
- [ ] OpenAPI specs, client examples, and contract tests align—not just internal endpoint tests.
- [ ] Compatibility impact of changing part names, media types, file limits, or URLs is planned.

## 21. Key Takeaways

**A file API contract is much more than “POST upload” and “GET download”.** Multipart payloads have dedicated structure covering boundaries, parts, `Content-Disposition`, and per-part media types. Direct binary uploads, form-data, and resumable protocols serve different needs; choose based on business semantics, file size, and network reliability.

Systems must guard the boundaries among **receiving bytes, inspecting content, creating resources, and publishing files**. `201` and `202` carry distinct meanings; on lost responses, clients must never assume an upload failed. Downloads must protect byte integrity, filenames, MIME types, access control, and caching policies; for large files, byte ranges and validators enable safe resumes when supported by the contract. A dependable design must be verified end-to-end across **gateways, services, storage, scan workers, and real clients**.

**References:** [RFC 7578 — Returning Values from Forms: multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578) (boundaries, parts, filenames); [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (methods, statuses, Range, conditional requests); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111); [RFC 6266 — Content-Disposition in HTTP](https://www.rfc-editor.org/rfc/rfc6266) (download filenames); [RFC 8187 — Character Encoding and Language for HTTP Header Field Parameters](https://www.rfc-editor.org/rfc/rfc8187); [RFC 9530 — Digest Fields](https://www.rfc-editor.org/rfc/rfc9530) (content integrity verification); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (describing multipart); [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) (file upload defenses).