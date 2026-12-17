# Size Limits, Content-Type Validation, and Server-Provided Filenames

An HTTP client downloads an invoice from the Billing API:

~~~http
GET /api/invoices/inv-682/document HTTP/1.1
Host: billing.example
Accept: application/pdf
Authorization: Bearer <access-token>
~~~

The server returns `200 OK` with `Content-Type: application/pdf`, `Content-Length: 1048576`, and `Content-Disposition: attachment; filename="invoice.pdf"`. If the application trusts these headers completely and writes the response body directly to a path taken from `filename`, it can be attacked via **files larger than declared, mismatched content types, filenames containing traversal, disguised files, or overwriting valid files**. These flaws cause not only security issues: unclosed streams, full disks, exhausted connection pools, and treating a half-downloaded file as successful all cause operational incidents.

This lesson belongs to the **Files and streaming** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. Within the goal of designing reliable HTTP clients (URIs, headers, methods, responses, authentication, timeouts, retries, connections, observability, and network fault testing), we focus on three decisions when receiving a file from a server: **size limits**, **Content-Type verification**, and **handling server-supplied filenames**. Examples use JDK `HttpClient`, Spring `RestClient`, and `WebClient`, with testing and storage policies suited for production environments.

> **Principle:** HTTP headers are only **declared metadata**. Never use `Content-Length` as proof of actual received byte count, never use `Content-Type` or the file extension as sole proof of content, and **never use the raw filename in `Content-Disposition` as a storage path**. Read via streaming with a byte budget, verify the payload, stage in a private area, and only then publish the file.

All `*.example` hosts, invoice names, and size parameters are illustrative examples. Java 17+, Spring Framework 6.1+/WebFlux, and corresponding HTTP libraries are assumed; verify exact API signatures against your actual versions.

## 1. Threat Model of a File Response

The source of risk does not have to be an attacker directly controlling the Billing API. Responses may pass through CDNs, proxies, object storage, endpoints serving third-party uploads, or a compromised service. **A client must never delegate trust to any header merely because the connection uses HTTPS**: TLS authenticates the server and protects transit, not that the content supplied by the server is safe for the filesystem or file viewers.

~~~mermaid
flowchart TD
    A["Business request: download invoice PDF"] --> B["HTTPS Billing response"]
    B --> C{"HTTP status/headers valid?"}
    C -->|No| X["Stop, close stream, classify error"]
    C -->|Yes| D["Read body chunk by chunk with byte quota"]
    D --> E{"Enough bytes, within limit?"}
    E -->|No| X
    E -->|Yes| F["Verify MIME + signature/format + policy"]
    F -->|No| X
    F -->|Yes| G["Quarantine/temp file in controlled directory"]
    G --> H["Atomic publish + safe generated name"]
    H --> I["Save metadata, enforce access controls"]
~~~

### 1.1. Four Ways a Response Can Mislead the Receiver

| Case | What the response may declare | Risk if the client trusts blindly |
| --- | --- | --- |
| Declare small, send large | `Content-Length: 1048576` while actual body differs or size is omitted | Heap/disk exhaustion without a read-time limit |
| MIME spoofing | `Content-Type: application/pdf` while body is HTML/ZIP/script | Unsuitable parser/preview, risk of content execution |
| Malicious filename | `filename="../../config.yml"` or `filename="invoice.exe"` | Traversal, overwrite, dangerous file |
| Truncated body | Server closes socket before EOF / sends invalid framing | Incomplete file published as successful |

**Scope boundary:** the client is responsible for safely receiving and storing the file; downstream consumers (PDF viewers, image renderers, ZIP extractors, email attachment services) must still apply their own processing policies. A file with valid magic bytes can still contain malicious content.

## 2. Decision Table Before Receiving a File

Instead of writing an untyped `download(String url)` method, design an **operation contract**:

| Parameter | PDF invoice example | Rule |
| --- | --- | --- |
| Endpoint | `GET https://billing.example/api/invoices/{id}/document` | Fixed origin/path, validated ID |
| HTTP status | `200 OK` | `206 Partial Content` only when using controlled range resume |
| Media type | `application/pdf` | Exact-type allowlist; charset parameters do not alter essence |
| Max body bytes | 10 MiB = 10 × 1024 × 1024 | Enforced both before reading and inside the read loop |
| `Content-Encoding` | `identity` or omitted | Reject gzip/br unless the pipeline defines decompression limits |
| Filename | Advisory metadata from `Content-Disposition` | Never used as a storage path |
| Storage | Private staging directory + generated ID | No overwrites; never store directly in webroot |
| Integrity | SHA-256 or expected digest from a trusted source when available | Never trust an arbitrary checksum bundled in the same response as source authentication |
| Timeout | Connect, response, read idle, and total budget | Never let a stream read indefinitely |
| Failure policy | Delete temp, close body, report error | Never publish a partial file |

**MiB differs from MB:** 10 MiB = 10,485,760 bytes; 10 decimal MB = 10,000,000 bytes. Policies and metrics must use explicit units to prevent accidentally inflating limits.

## 3. Three Kinds of Size That Should Not Be Equated

A file response can involve at least three distinct sizes:

1. **Size declared in the HTTP header** — `Content-Length` when valid.
2. **Actual bytes transmitted/read by the application** — depends on transport and `Content-Encoding` handling.
3. **Post-processing size** — after decompressing ZIP/gzip, decoding images, rendering PDFs, or converting documents.

~~~text
         Content-Length (header, if present)
                     |
                     v
HTTP framing -> encoded representation bytes -> optional decompression
                     |                                |
                     v                                v
             network/body budget               decoded bytes budget
                                                      |
                                                      v
                                             parser output/render memory
~~~

| Metric | Example | Should a limit be set? |
| --- | --- | --- |
| Network/representation bytes | Response over HTTP chunked sends 8 MiB | Yes, on bytes read from the stream |
| Decoded payload bytes | 2 MiB gzip expands to 200 MiB | Yes, cap **after decompression** |
| Total ZIP entries | 5 MiB ZIP extracts to 1 GiB | Yes, total entries/size/depth/ratio |
| Image pixels | 1 MiB PNG renders 25,000 × 25,000 pixels | Yes, dimensions/pixels and parser memory |
| PDF pages/objects/scripts | 3 MiB PDF with complex structure | Yes, parser limits and sandbox/timeout |
| Storage quota | 9 MiB file across 10,000 concurrent downloads | Yes, per-instance/tenant/volume quota |

**A 10 MiB per-file limit is not enough** to protect against 1,000 concurrent downloads. You also need concurrency limits, disk quotas, per-tenant file counts, and backpressure.

## 4. `Content-Length`: Useful Early Check, Yet Insufficient

`Content-Length` is the declared size in **bytes** per HTTP semantics. In a valid response with `Content-Length`, HTTP framing enforces the exact byte count; however, the client must never rely solely on a header value and drop stream limits, because:

- The header may be **absent**, such as with HTTP/1.1 chunked responses or other framing mechanisms.
- The header may be misgenerated by an upstream/proxy or parsed abnormally; the HTTP engine may raise framing errors.
- The response may disconnect mid-body; a partial file must never be published.
- If `Content-Encoding` or stack-level decompression is active, bytes at the application layer can **differ from the declared count**.
- Size after unzipping/parsing can vastly exceed representation bytes.

### 4.1. Responses to Distinguish

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 1048576
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Transfer-Encoding: chunked
~~~

~~~http
HTTP/2 200
content-type: application/pdf
~~~

In the HTTP/1.1 chunked example, `Content-Length` is typically not sent alongside `Transfer-Encoding`, and chunks carry their own framing. HTTP/2 does not use HTTP/1.1 `Transfer-Encoding: chunked`; body length need not be announced upfront. All three cases require **an actual received-byte quota**.

### 4.2. Never Use an Untrusted `Content-Length` to Allocate an Array

~~~java
// ANTI-PATTERN: peer-declared size may be huge or wrong.
long length = response.headers()
        .firstValueAsLong("Content-Length")
        .orElse(0);

byte[] allBytes = new byte[(int) length]; // Cast overflow / OOME.
~~~

Even when the header is valid, `(int) length` can overflow; if the header is absent, `orElse(0)` does not mean the file is empty. Never use `ByteArrayOutputStream` or `BodyHandlers.ofByteArray()` for files of uncontrolled size when a **hard cap during reception** is required.

### 4.3. Two Size-Limit Gates

1. **Early rejection:** If `Content-Length` is valid and exceeds the limit, close the response body and reject **before writing a file**.
2. **Streaming enforcement:** For **every response**, add each actual `n` bytes read to a counter and stop **before exceeding the limit**, even when the header is missing or under-declared.

Under a contract accepting only identity encoding with untransformed bodies, you can compare `actualBytes == declaredBytes` after EOF as an additional consistency check. Any mismatch must be treated as an error/truncated response, **never replacing parser/framing validation**.

## 5. Streaming: Enforce the Limit While Reading, Not After Saving

Contrast the two download patterns:

~~~java
// UNSUITABLE for unknown-size files / hard caps:
byte[] bytes = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray()).body();
if (bytes.length > maxBytes) {
    throw new IllegalArgumentException("Too large"); // Too late.
}
~~~

~~~java
// Streaming approach: response headers arrive before reading the whole body.
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    // Validate status/headers first; read in finite chunks.
    // Stop before exceeding maxBytes and guarantee closing the body.
}
~~~

JDK `BodyHandlers.ofInputStream()` returns the response once headers are received, **without waiting for the entire body to download**. The caller must read to EOF or **close the `InputStream`** to release HTTP exchange resources; closing early may prevent connection reuse (an acceptable trade-off to bound risk).

### 5.1. Copy Function with Hard Cap and No Byte-Count Overflow

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public final class BoundedCopy {
    private BoundedCopy() {}

    public static long copy(
            InputStream source, OutputStream target, long maxBytes)
            throws IOException {
        if (maxBytes < 1) {
            throw new IllegalArgumentException("maxBytes must be positive");
        }

        byte[] buffer = new byte[64 * 1024];
        long total = 0;
        while (true) {
            int n = source.read(buffer);
            if (n == -1) {
                break;
            }
            if (n == 0) {
                continue;
            }
            // Compare against remaining budget to prevent total + n overflow.
            if ((long) n > maxBytes - total) {
                throw new IOException(
                        "Download exceeds maximum allowed bytes");
            }
            target.write(buffer, 0, n);
            total += n;
        }
        return total;
    }
}
~~~

Properties:

- Buffer memory has a **fixed** size, independent of file size.
- Writes a chunk only while within budget; never writes even one byte past the threshold.
- Comparing `maxBytes - total` prevents adding large numbers and overflowing `long`.
- The caller is responsible for **closing source and sink** and deleting the temp file on exception.
- If `InputStream.read` abnormally returns `0` repeatedly, this snippet lacks an idle counter or deadline; production code must add deadlines/transport read timeouts and test slow streams.

**Never** call `source.transferTo(output)` and check the file size after the method returns: by then the source may already have sent tens of GiB.

### 5.2. Include Signature-Peek Bytes in the Cap

If code reads 8 signature bytes before calling `BoundedCopy.copy`, subtract those 8 bytes from the budget or count through a single stream/wrapper. Never accidentally permit `maxBytes + signaturePeekBytes`. An easier-to-audit pattern is **writing everything to temp via bounded copy**, then reopening the **size-bounded temp file** to check its signature; the tiny I/O overhead is acceptable for 10 MiB files.

## 6. `Content-Encoding`, Compression, and Decompression Bombs

`Content-Encoding` describes the content coding of the representation, for example:

~~~http
Content-Encoding: gzip
Content-Type: application/pdf
~~~

Layers to distinguish:

- **Transfer framing**: chunked, HTTP/2 DATA frames, etc., do not mean payload compression.
- **Content-Encoding**: gzip/br/deflate transforms representation payloads that must be decompressed for use.
- **File format compression**: ZIP or PNG/PDF inside the response have their own internal structure/compression, independent of `Content-Encoding`.

If the HTTP library auto-decompresses, upstream `Content-Length` can reflect **encoded body bytes** while the app receives **decoded bytes**. Never assume JDK/OkHttp/HC5/Netty share the same automatic decompression policy; verify your exact connector version and `Accept-Encoding` behavior.

### 6.1. Simple Lab Policy: Identity Only

For a Billing API serving only PDF or PNG, you can request:

~~~http
Accept-Encoding: identity
~~~

and reject responses carrying any content encoding other than identity:

~~~text
Content-Encoding: gzip     -> REJECT if pipeline does not support decompression
Content-Encoding: br       -> REJECT if decoder/post-decode cap is absent
Content-Encoding: identity -> Accept and inspect further
Content-Encoding absent    -> Accept and inspect further
~~~

**Important:** `Accept-Encoding: identity` is a request/negotiation preference to the server, **not a security guarantee**; a peer may still send another encoding or an HTTP connector might decode transparently. Verify the actual response and transport contract rather than just adding the header and assuming the payload is raw PDF.

### 6.2. When gzip/br Must Be Supported

Enforce **at least two budgets**:

\[
B_{\text{encoded}} \le 10\ \text{MiB}, \qquad
B_{\text{decoded}} \le 40\ \text{MiB}
\]

Also bound decompression ratio, CPU time, and entry/object count for archives. Identify precisely which layer counts encoded vs. decoded bytes. If the HTTP engine already decompressed, do not mistake the current `InputStream` for the encoded stream; you lose the ability to measure encoded bytes at that layer.

**Risk example:** a 100 KiB gzip representation decompressing to 200 MiB. Bounding only the 10 MiB network size can still cause parsing/previewing to exhaust memory or disk. With ZIP/TAR, also cap total uncompressed bytes, entry count, nesting depth, and archive entry paths, and never extract into arbitrary directories.

## 7. `Content-Type` Is Only a Claim by the Sender

HTTP `Content-Type` indicates the **declared media type**:

~~~http
Content-Type: application/pdf
~~~

or:

~~~http
Content-Type: image/png
~~~

If the actual response is an HTML error page, a script, or a different binary format, the client must not save it as `.pdf` and pass it to a PDF parser merely because the header says so. A TLS-trusted server can still have bugs, return a 200 proxy error page, or be compromised.

### 7.1. Per-Operation MIME Allowlist Policy

| Operation | Expected media type | Should not accept |
| --- | --- | --- |
| Download invoice | `application/pdf` | `text/html`, `application/zip`, `application/octet-stream` unless permitted by contract |
| Download PNG logo | `image/png` | `image/svg+xml` unless pipeline handles scripts/active content |
| Download JPEG photo | `image/jpeg` | `application/pdf` or HTML |
| Download JSON metadata | `application/json` | Binary files, HTML error pages |
| Download archive per contract | `application/zip` | Other formats; inspect archive structure before extraction |

`application/octet-stream` means generic binary and **does not prove** a file is PDF or PNG. Accept it only when the API contract genuinely requires it and a suitable identification/scanning/limiting pipeline exists.

### 7.2. Media Types with Parameters

~~~http
Content-Type: application/pdf
Content-Type: application/pdf; version=1
Content-Type: text/plain; charset=UTF-8
~~~

Media type names are case-insensitive per HTTP/MIME conventions, yet parameters must be parsed syntactically rather than checked with `startsWith("application/pdf")`. For example, `application/pdf-malicious` is **not** `application/pdf`. Use Spring `MediaType.parseMediaType(...)` or a MIME parser with a clear contract; if the upstream sends parameters outside your allowlist, explicitly decide whether to reject or ignore rather than silently accepting.

### 7.3. Empty, Repeated, or Malformed Headers

| Case | Conservative policy |
| --- | --- |
| Missing `Content-Type` | Reject when operation requires PDF/PNG |
| Single `Content-Type: application/pdf` | Proceed to magic/format checks |
| `Content-Type: text/html` | Reject; never save HTML as PDF |
| Two conflicting `Content-Type` values | Reject to avoid parser disagreement |
| Unparseable header | Reject with a clear error category |
| Valid header but wrong bytes | Reject after signature/format inspection |

Never try to “fix” an HTML error page by renaming its extension to `.pdf`. If a partner download does not guarantee accurate headers, build a dedicated contract that inspects payloads under security review rather than disabling MIME checks for all dependencies.

## 8. Magic Bytes, File Signatures, and Actual Format Validation

Both **file extensions** and `Content-Type` can be mislabeled or spoofed. Another defensive layer is inspecting **file signatures** (*magic bytes*) or using a hardened format parser.

| Type | Common leading signature | Limitations |
| --- | --- | --- |
| PNG | 8 bytes `89 50 4E 47 0D 0A 1A 0A` | Identifies header only; does not verify CRCs, chunks, or dimensions |
| PDF | ASCII `%PDF-` at file start in illustrative policy | Does not prove all objects/trailer are valid or the file is benign |
| JPEG | Starts with `FF D8 FF` | Requires parser for segments, dimensions, EXIF |
| ZIP | Typically starts with `50 4B 03 04` | Other ZIP variants exist; must inspect entries/central directory |
| GIF | `GIF87a` or `GIF89a` | Can contain many frames/animations |
| HTML | May start with `<!DOCTYPE html>`/`<html` | Many encodings/whitespace/variants exist; never rely on a simple prefix detector |

A file can **deliberately carry a valid signature alongside a malicious or polyglot payload**, such as content interpreted in two different ways by two parsers. Therefore, magic bytes are **one verification layer**, insufficient by themselves to guarantee safety.

### 8.1. Narrowly Scoped PNG/PDF Signature Helper

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

public final class FileSignature {
    private FileSignature() {}

    private static final byte[] PNG = new byte[] {
            (byte) 0x89, 0x50, 0x4E, 0x47,
            0x0D, 0x0A, 0x1A, 0x0A
    };
    private static final byte[] PDF =
            "%PDF-".getBytes(StandardCharsets.US_ASCII);

    public static void requirePng(Path file) throws IOException {
        try (InputStream in = Files.newInputStream(file)) {
            byte[] prefix = in.readNBytes(PNG.length);
            if (!Arrays.equals(PNG, prefix)) {
                throw new IOException("PNG signature mismatch");
            }
        }
    }

    public static void requirePdf(Path file) throws IOException {
        try (InputStream in = Files.newInputStream(file)) {
            byte[] prefix = in.readNBytes(PDF.length);
            if (!Arrays.equals(PDF, prefix)) {
                throw new IOException("PDF signature mismatch");
            }
        }
    }
}
~~~

This is a **minimal signature check** that intentionally requires PDFs to start immediately with `%PDF-` to keep the contract strict. Some PDF parsers tolerate prefixes at a non-zero offset; if business needs require compatibility, use a bounded, dedicated validator rather than scanning hundreds of MiB for a signature and accepting blindly.

**Important:** this function is not an antivirus, does not prove the PDF renders safely, and does not validate PNG chunks or image dimensions. After signature checks, apply a specialized parser and appropriate open/view/scan policies, especially for user- or third-party-supplied files.

### 8.2. Apache Tika and “Detected” Content Types

Apache Tika or similar format-detection libraries combine **magic bytes, container metadata, and content sniffing** to infer a media type. When integrating:

- Supply staged files under quota; avoid loading entire files onto the heap unless required by the API.
- Run maintained parser versions and track dependencies and CVEs.
- Set timeouts/process isolation for complex parsing; never run CPU/heap-unbounded parsers on the WebFlux event loop.
- Treat `detectedType` as a **signal** and compare against the operation's expected type.
- When detection is uncertain or `application/octet-stream`, reject or quarantine per policy rather than guessing from the filename extension.

Never rely on `Files.probeContentType(path)` as final proof: on many runtimes it relies on extensions, the OS, or installed file-type detectors. At a security boundary, always inspect **actual bytes + parser validation**.

### 8.3. Why Reject HTML/SVG Even When HTTP Returns 200?

`text/html` and `image/svg+xml` can carry active content such as scripts, external references, or trigger unwanted behaviors when displayed in a browser. If the business requires only invoice PDF/PNG, reject HTML/SVG. If SVG or HTML is genuinely needed:

- Use a sanitizer/sandboxed renderer with explicit policies.
- Validate MIME/headers and format; block external resource fetching / SSRF.
- When serving to browsers, apply `Content-Security-Policy` and `X-Content-Type-Options: nosniff` where appropriate without treating headers as a sanitizer.
- Never let browsers render untrusted files on the same origin holding session cookies or admin privileges without proper isolation design.

## 9. `Content-Disposition`: Server Suggests a Name, Not Write Permission

A server may send:

~~~http
Content-Disposition: attachment; filename="invoice-682.pdf"
~~~

or per [RFC 6266](https://www.rfc-editor.org/rfc/rfc6266) with `filename*` for Unicode names:

~~~http
Content-Disposition: attachment;
 filename="invoice-682.pdf";
 filename*=UTF-8''h%C3%B3a%20%C4%91%C6%A1n-682.pdf
~~~

`filename` is a quoted-string/token depending on grammar; `filename*` uses extended parameter encoding (referencing RFC 5987), representing Unicode with charset/language/percent-encoded bytes. When **both** appear and parse validly, RFC 6266 recommends compliant clients prefer `filename*` over `filename`. Yet **both remain purely advisory**, never a trusted storage path.

### 9.1. Do Not Confuse Download `Content-Disposition` with Multipart Requests

In a download response:

~~~http
Content-Disposition: attachment; filename="invoice.pdf"
~~~

In a **part** of a multipart form upload:

~~~http
Content-Disposition: form-data; name="file"; filename="upload.pdf"
~~~

These are two distinct header contexts. For file responses, `attachment`/`inline` influences how a user agent displays or saves the file, but **does not prove the file is safe**; a Java backend saving files still needs path and metadata controls regardless of `attachment` or `inline`.

### 9.2. Filenames Can Deliberately Contain Paths

~~~text
../../config/application.yml
..\..\Windows\System32\drivers\etc\hosts
/etc/passwd
C:\temp\report.pdf
\\server\share\invoice.pdf
invoice/../../admin.txt
invoice.pdf/another
~~~

Do not do:

~~~java
// ANTI-PATTERN: server filename turned into an arbitrary write path.
Path target = downloadDirectory.resolve(serverFilename);
Files.copy(responseBody, target);
~~~

`Path.resolve` does not verify that `serverFilename` is a single filename, nor does it block `..`, `/`, or `\\`. Moreover, checking `target.normalize().startsWith(root)` still does not fully protect against **symlinks/TOCTOU** if an attacker can modify the directory between check and write.

**Strongest rule for internally stored files:** **ignore the server-supplied filename when determining the storage path**. Generate an ID in the application or file-management system and save under a safe generated name with an extension determined by the **verified content type**; keep the original name only as sanitized display metadata if needed.

### 9.3. What Makes Filenames Dangerous?

| Category | Example | Risk |
| --- | --- | --- |
| Path traversal | `../secret.txt` | Escaping storage root |
| Absolute paths | `/etc/hosts`, `C:\\Windows\\...` | Writing outside permitted area |
| Windows device names | `CON`, `NUL`, `PRN`, `AUX`, `COM1`, `LPT1` | Special device names, OS errors/anomalies |
| Control characters | Newline, NUL, tab | Log forging, parser/filesystem errors |
| Leading/trailing spaces or dots | `report.pdf. ` | Name collisions / OS-dependent normalization |
| Unicode control/bidi | U+202E (Right-to-Left Override) | Disguising file extensions or misleading UIs |
| Unicode confusables/normalization | Visually identical variants | Collisions / spoofing |
| Double extensions | `invoice.pdf.exe` | User misled about file type |
| Casing/collisions | `Report.pdf` and `report.PDF` | Case-insensitive filesystems overwrite |
| `%xx` sequences | `report%2Eexe` | Another component unexpectedly decodes it |
| Extreme length | 100,000-character name | Memory/log/filesystem denial of service |

Do not trust a filename just because it has a `.pdf` suffix. If `Content-Type` is `image/png` while filename is `report.pdf`, policy must **never** store the file under the server-chosen extension. Either reject the inconsistency or use a generated `.png` from the verified file type, depending on contract.

### 9.4. Why Extracting the Basename Is Still Not Enough

RFC 6266 notes an approach of keeping only the **final path segment** across both slashes and backslashes. That strips some traversal attempts, yet:

- `CON.pdf` can still act as a special filename on Windows.
- `report.pdf.exe` remains dangerous if type is inferred from the final extension.
- Unicode bidi controls can still mask the extension.
- Filenames can still be overly long or cause collisions.
- Directories writable by attackers still suffer from symlink races.

Extracting the basename is only one step in **safe display-name processing**; it does not make a filename safe as a storage path. When preserving the original name is unnecessary, **ignoring the header completely** carries the least risk.

## 10. Parsing `filename*` and Abnormal Header Cases

**Never use** `header.split(";")` and split on `filename=`, because quoted-string filenames can contain semicolons or escaped characters:

~~~http
Content-Disposition: attachment; filename="report; draft.pdf"
~~~

Cases a parser must handle or reject:

- `filename="a.pdf"; filename*=UTF-8''b.pdf`: prefer `filename*` if valid per RFC.
- `filename="a;draft.pdf"`: a `;` inside quotes does not end the parameter.
- `filename*=UTF-8''h%C3%B3a%20%C4%91%C6%A1n.pdf`: decode according to the extended-value encoding.
- `filename="../../config.yml"`: never use as a file path.
- Duplicate `filename` or `filename*` parameters: may indicate an invalid header.
- `filename*=UTF-8''%ZZbad.pdf`: invalid percent-encoding.
- Headers containing CR/LF or control chars blocked by the HTTP engine: never reconstruct a filename by attempting to salvage rejected header data.
- Oversized headers: cap header size/metadata length to avoid excessive CPU/memory use.

### 10.1. Spring `ContentDisposition` Parser

Spring Framework provides `HttpHeaders.getContentDisposition()` and `ContentDisposition.getFilename()`:

~~~java
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;

HttpHeaders headers = response.getHeaders();
ContentDisposition disposition = headers.getContentDisposition();
String suggested = disposition.getFilename(); // nullable

// suggested is used only for display metadata after validation.
// NEVER: Path output = root.resolve(suggested);
~~~

This snippet is in the context of Spring `ClientHttpResponse`. Library parsers handle header grammar better than manual `split`, yet **do not automatically turn a filename into a safe path**. On malformed headers, fail closed or ignore metadata; never catch every exception and try to salvage a path with a homegrown parser.

### 10.2. Does JDK `HttpClient` Have a Built-in `Content-Disposition` Parser?

`java.net.http.HttpClient` exposes `HttpHeaders` containing header values, but has no built-in high-level RFC 6266 helper equivalent to Spring `ContentDisposition.parse`. You can use a well-tested parser library, or **ignore the server filename** and generate a safe name in the application. In our detailed JDK example below, we take the second approach to reduce attack surface.

### 10.3. Multi-Line or Multi-Value Headers

`Content-Disposition` has its own grammar, and a policy may require **exactly one** valid value. If an upstream sends conflicting header values or duplicate parameters, avoid arbitrarily picking first or last to use as a storage path. In particular, HTTP libraries and proxies can merge or normalize headers differently across versions, so consistent parser usage is an operational requirement.

## 11. Filename Policy: Storage Name and Display Name Are Two Separate Concepts

Example invoice file:

~~~text
Server filename hint:    "Hóa đơn inv-682.pdf"
Application file ID:     "c10e8e9c-3f19-4fa0-9d7e-0bb8263b9520"
Verified media type:     "application/pdf"
Stored filename:         "c10e8e9c-3f19-4fa0-9d7e-0bb8263b9520.pdf"
Display label:           "Hóa đơn inv-682.pdf" (after validation)
~~~

The storage key is **never** derived directly from the label. One file can have many labels (Vietnamese, English, revisions) while having one immutable storage ID. Users download files only through an authorized API, never by directly requesting `/storage/{raw-filename}` chosen by an external server.

### 11.1. When the Original Name Must Be Kept for Display

A safe display-name policy can:

1. Cap raw header/filename length before decoding and Unicode code points after decoding.
2. Strip or reject control characters, Unicode bidi controls, and NUL.
3. Reject slashes/backslashes and all path separators; if business rules mandate keeping the basename, split on both separator types and sanitize.
4. Reject `.`, `..`, Windows reserved names, and unusual leading/trailing dots or whitespace.
5. Normalize Unicode (e.g., NFC) to compare or warn on duplicates, without relying on it as primary access control.
6. Strip the server extension and **attach an extension derived from the validated media type**, or retain the label while adding an explicit type badge and preventing OS execution inference from the filename.
7. If input is invalid, fall back to an **application-generated** name such as `download-<id>.pdf`.

Exact rules depend on the OS and where the file is opened. For example, an S3 object key is not an NTFS path, yet arbitrary object keys can still cause confusion when synced to Windows or exported into ZIPs. Design safety rules **across the entire processing chain**.

### 11.2. An Intentionally Narrow Display-Name Helper

If supporting only simple partner-sent ASCII labels:

~~~java
import java.util.regex.Pattern;

public final class DisplayNamePolicy {
    private static final Pattern BASE =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9 _-]{0,59}");

    private DisplayNamePolicy() {}

    public static String safeLabel(
            String suggested, String generatedId, String extension) {
        if (suggested == null) {
            return "download-" + generatedId + extension;
        }
        String suffix = extension.toLowerCase(java.util.Locale.ROOT);
        String candidate = suggested.strip();

        if (!candidate.toLowerCase(java.util.Locale.ROOT)
                .endsWith(suffix)) {
            return "download-" + generatedId + extension;
        }

        String basename =
                candidate.substring(0, candidate.length() - suffix.length());
        if (!BASE.matcher(basename).matches()) {
            return "download-" + generatedId + extension;
        }
        return basename + extension;
    }
}
~~~

This helper **intentionally rejects** Unicode names and many otherwise-valid names outside the illustrative business contract, rather than defining “cross-OS safe Unicode filenames”. `extension` must come from a verified media-type enum (such as `.pdf`/`.png`), and `generatedId` must be application-generated with safe characters only. **Use the output only as a display label; never pass it to `Path.resolve` for file storage.** If business requires Unicode labels, use a well-tested Unicode library/policy rather than blindly loosening the regex.

## 12. File Paths: Controlled Roots, Temp Files, and Atomic Publication

A safe download should have two states:

~~~text
Private staging:  /.staging/download-UUID.part   (untrusted / unserved)
                        |
                        | Size + MIME + signature + scan PASS
                        v
Private ready:    /ready/UUID.pdf                (permitted for use)
~~~

Both directories must:

- Be owned by the **application account**, not writable by end users or untrusted processes.
- Be provisioned/configured by deployment with appropriate permissions/ACLs.
- Reside outside the webroot; for object storage, use private buckets with ACL/IAM controls.
- Reside on the **same filesystem** if using `Files.move(..., ATOMIC_MOVE)`. Cross-filesystem moves are not guaranteed atomic.
- Enforce quotas on capacity, temp file count, temp age, and cleanup of aborted downloads.
- Never incorporate server filenames or relative paths as filesystem path components.

### 12.1. Why Not Write Directly to the Final File?

If the process crashes after receiving 2 MiB of an 8 MiB PDF while streaming directly, `invoice.pdf` exists on disk and another service can mistake it for a valid file. Staging + validation + atomic publication ensures **incomplete files are never exposed as successful**.

### 12.2. Why Watch Out for Symlinks and TOCTOU?

Even when `root.resolve(name).normalize().startsWith(root)` evaluates to true, an attacker with write permission on the directory can swap a path component for a symbolic link between the check and the open call. **The preferred defense is denying attackers write access to staging/ready**, using generated names/secure file creation, and never accepting external paths. In multi-user storage where untrusted writers share a directory, safer path APIs, secure directory streams/dirfd-like operations, atomic reservations, and filesystem guarantees are needed; `normalize()` alone is insufficient.

### 12.3. Atomic Move Does Not Automatically Provide Uniqueness or ACLs

`Files.move(source, target, ATOMIC_MOVE)` guarantees an atomic move when supported by the provider, yet behavior when **the target already exists** can vary by provider; do not treat `ATOMIC_MOVE` as a `CREATE_NEW` overwrite guard. Production needs:

- Generated **unique file IDs** with clear ownership in a database/repository.
- A ready namespace managed exclusively by the application with no untrusted writers.
- Metadata locks/unique constraints to prevent name collisions, duplicate requests, and concurrent publishes for the same ID.
- Explicit handling of atomic-move availability; if unsupported, never silently fall back to copying and publishing partial files without a dedicated state protocol.

On Windows, network filesystems, S3/object storage, and POSIX filesystems, “atomic rename” / “object write” guarantees differ. Design around your actual storage provider rather than extrapolating from a local filesystem demo.

## 13. JDK HttpClient: A PDF Downloader with Hard Caps

The following example downloads an invoice PDF over a **fixed HTTPS origin**, accepts only `200` and `application/pdf`, rejects non-identity `Content-Encoding`, checks `Content-Length` if present, and enforces actual bytes via `BoundedCopy`. Files are written to private staging, signature-checked, and moved to ready under a generated name. This pattern combines all three goals of the lesson and is not a generic URL downloader.

### 13.1. Header Validation Helper Before Creating Any File

~~~java
import java.io.IOException;
import java.net.http.HttpHeaders;
import java.util.List;

public final class DownloadHeaders {
    private DownloadHeaders() {}

    public static long requirePdfHeaders(
            HttpHeaders headers, long maxBytes)
            throws IOException {

        List<String> types = headers.allValues("Content-Type");
        if (types.size() != 1
                || !"application/pdf".equalsIgnoreCase(
                        types.get(0).trim())) {
            throw new IOException("Unexpected Content-Type");
        }

        // Demo has a strict contract: reject gzip/br or
        // any codings other than identity.
        List<String> encodings =
                headers.allValues("Content-Encoding");
        if (!encodings.isEmpty()
                && (encodings.size() != 1
                    || !"identity".equalsIgnoreCase(
                            encodings.get(0).trim()))) {
            throw new IOException("Unsupported Content-Encoding");
        }

        List<String> lengths = headers.allValues("Content-Length");
        if (lengths.isEmpty()) {
            return -1L; // Undeclared: still read via bounded stream.
        }
        if (lengths.size() != 1) {
            throw new IOException("Ambiguous Content-Length");
        }

        String raw = lengths.get(0).trim();
        if (!raw.matches("[0-9]{1,19}")) {
            throw new IOException("Invalid Content-Length");
        }

        final long declared;
        try {
            declared = Long.parseLong(raw);
        } catch (NumberFormatException overflow) {
            throw new IOException("Content-Length overflow", overflow);
        }

        if (declared == 0 || declared > maxBytes) {
            throw new IOException("Declared length not permitted");
        }
        return declared;
    }
}
~~~

**Explanation and limitations:**

- MIME is matched strictly against `application/pdf`, rejecting extra parameters. This is the demo's conservative contract, not a rule that valid PDFs never carry parameters.
- Ambiguous/duplicate `Content-Length` headers are rejected; some HTTP libraries/intermediaries already process or merge headers before the application sees them. The HTTP framing layer still remains responsible for catching malformed messages per RFC 9110.
- `maxBytes` must be validated as positive in the caller; setting `maxBytes=0` violates the contract.
- Missing `Content-Length` returns `-1` to signal “unknown”, **not** zero.
- Even a valid `Content-Length` header **never** disables the streaming byte cap.
- With HTTP stacks that auto-decompress/transform bodies and rewrite headers, verify real stack behavior; this demo assumes identity representation bytes.

### 13.2. Full Download Flow: Staging → Atomic Move

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.time.Duration;
import java.util.Objects;
import java.util.UUID;
import java.util.regex.Pattern;

public final class SecureInvoiceDownloader {
    private static final Pattern INVOICE_ID =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");

    private static final long MAX_PDF_BYTES =
            10L * 1024L * 1024L; // 10 MiB.

    public record DownloadedFile(
            Path storagePath, long bytes, String mediaType) {}

    private final HttpClient http;
    private final Path stagingDir;
    private final Path readyDir;

    public SecureInvoiceDownloader(
            HttpClient http, Path stagingDir, Path readyDir) {
        this.http = Objects.requireNonNull(http);
        this.stagingDir = requirePrivateDirectory(stagingDir);
        this.readyDir = requirePrivateDirectory(readyDir);
    }

    private static Path requirePrivateDirectory(Path path) {
        Objects.requireNonNull(path, "path");
        if (!Files.isDirectory(path, LinkOption.NOFOLLOW_LINKS)
                || Files.isSymbolicLink(path)) {
            throw new IllegalArgumentException(
                    "Directory must exist and must not be symlink");
        }
        // Owner-only permissions/ACL and same FileStore must
        // be enforced/verified in deployment.
        return path.toAbsolutePath().normalize();
    }

    public DownloadedFile download(String invoiceId)
            throws IOException, InterruptedException {

        if (invoiceId == null
                || !INVOICE_ID.matcher(invoiceId).matches()) {
            throw new IllegalArgumentException("Invalid invoice ID");
        }

        URI target = URI.create(
                "https://billing.example/api/invoices/"
                        + invoiceId + "/document");

        HttpRequest request = HttpRequest.newBuilder()
                .uri(target)
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "application/pdf")
                .header("Accept-Encoding", "identity")
                .GET()
                .build();

        HttpResponse<InputStream> response = http.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        // Close body even if status/header validation fails.
        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException(
                        "Unexpected Billing status "
                                + response.statusCode());
            }

            long declared = DownloadHeaders.requirePdfHeaders(
                    response.headers(), MAX_PDF_BYTES);

            Path temp = Files.createTempFile(
                    stagingDir, "invoice-", ".part");
            boolean published = false;

            try {
                long actual;
                try (OutputStream out = Files.newOutputStream(
                        temp, StandardOpenOption.WRITE,
                        StandardOpenOption.TRUNCATE_EXISTING)) {
                    actual = BoundedCopy.copy(
                            body, out, MAX_PDF_BYTES);
                }

                if (actual == 0
                        || (declared >= 0 && declared != actual)) {
                    throw new IOException(
                            "Empty or incomplete invoice body");
                }

                FileSignature.requirePdf(temp);
                // Also run an appropriate PDF parser/scanner
                // when files originate from less-than-fully-trusted sources.

                Path destination = readyDir.resolve(
                        UUID.randomUUID() + ".pdf");
                Files.move(
                        temp, destination,
                        StandardCopyOption.ATOMIC_MOVE);
                published = true;

                return new DownloadedFile(
                        destination, actual, "application/pdf");
            } finally {
                if (!published) {
                    Files.deleteIfExists(temp);
                }
            }
        }
    }
}
~~~

**Critical preconditions:** `http` must be a Billing-dedicated client with `followRedirects(HttpClient.Redirect.NEVER)`, TLS hostname verification enabled, and policy-compliant proxy/egress settings. The constructor only checks that the directory exists and is not itself a symlink at check time; **it does not verify ACLs/ownership or parent-directory symlinks**. Deployment must provision `stagingDir`/`readyDir` under trusted paths not writable by untrusted users, on the same `FileStore` for `ATOMIC_MOVE` to succeed, with disk quotas and cleanup policies.

**On collisions:** destinations use random UUIDs in a private namespace. `ATOMIC_MOVE` **does not guarantee non-replacement on all providers**; production needs unique storage keys/DB constraints and writer coordination, or a filesystem-appropriate atomic reservation/publish protocol. When atomic move is unsupported, the code **fails closed** and deletes temp instead of silently copying an unverified file into ready.

**On completeness:** if `Content-Length` is valid and differs from read bytes in identity mode, reject. When length is undeclared, clean EOF plus valid signature is necessary yet insufficient to prove the business file is complete; require trusted checksum/size metadata if demanded by the contract. A PDF starting with `%PDF-` can still be truncated at the end and must pass parser validation.

### 13.3. Why Close the Stream on Error Paths Too?

~~~mermaid
flowchart TD
    A["HttpClient.send ofInputStream"] --> B{"HTTP 200?"}
    B -->|No| C["Close InputStream\ndo not create file"]
    B -->|Yes| D{"Headers valid?"}
    D -->|No| C
    D -->|Yes| E["Create staging temp, bounded copy"]
    E --> F{"Copy + signature pass?"}
    F -->|No| G["Close body/output\ndelete temp"]
    F -->|Yes| H["Atomic move to ready"]
    H --> I["Return DownloadedFile"]
~~~

`try-with-resources` closes `InputStream` when status is invalid, headers fail, body exceeds quota, signature fails, or move fails. `OutputStream` closes before signature check and move. If the body disconnects mid-transfer, the HTTP engine throws `IOException` and temp is deleted. **Do not** assume early `close()` guarantees connection reuse: the transport may discard the connection to avoid draining unread body bytes.

### 13.4. Why Not Use `BodyHandlers.ofFile` Directly?

The JDK offers `BodyHandlers.ofFile(...)` to stream straight to a file. It works well for **trusted downloads governed by policy**, yet for potentially hostile URLs/responses:

- The client needs to verify status, `Content-Type`, and `Content-Length` **before starting to write a file**.
- Byte limits must be enforced during reception, not only after completion.
- Safe filenames, staging location, and failure cleanup must be controlled.

Using `ofInputStream()` lets the business layer inspect headers before opening an output file and enforce an easily auditable hard cap. If performance demands `ofFile` or a custom `BodySubscriber`, implement **header-based handler selection + a bounded body subscriber** with equivalent tests; never assume `ofFile` protects against unlimited responses on its own.

### 13.5. Where Should `Authorization` Be Added?

The snippet above omits hardcoded bearer tokens. Production code should fetch tokens from a credential provider **after the URI/operation is validated** and attach them exclusively to the Billing origin:

~~~java
HttpRequest request = HttpRequest.newBuilder()
        .uri(target)
        .header("Accept", "application/pdf")
        .header("Accept-Encoding", "identity")
        .header("Authorization", "Bearer " + billingToken)
        .GET()
        .build();
~~~

`billingToken` is a placeholder for a Billing-scoped secret. Never log request headers, and never send Billing tokens to URLs obtained from `Content-Disposition` or redirect `Location` headers. Enforce TLS certificate verification and restrict redirects per outbound policy.

## 14. Download Integrity: Size, Checksum, ETag, and Digital Signatures

A file can have the expected size and valid PDF magic bytes yet **still not be the intended invoice**. Distinguish the checks:

| Check | Detects | Does NOT prove |
| --- | --- | --- |
| `Content-Length` vs. bytes | Missing/excess bytes when header is framing-accurate | That the file actually belongs to the right invoice ID |
| SHA-256 hash | Bytes match expected digest | Digest provenance if the digest arrived alongside the payload |
| `ETag` | Resource identifier/validator per HTTP semantics | ETag is not by default a SHA-256 or integrity signature |
| Legacy `Content-MD5` | A checksum form when provided | Not source authentication; MD5 is weak against collisions |
| Digital signature | Identity + integrity per trust/key policy | Does not guarantee the file contains no malware/active content |
| Parser validation | Valid format/structure | Does not guarantee benign content or proper user ownership |

### 14.1. Digests Must Come from a Trusted Source

If Billing provides an expected SHA-256 via a **signed manifest** or an independently verified metadata API, the client can compute SHA-256 while copying:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.security.MessageDigest;

static long copyAndHash(
        InputStream in,
        OutputStream out,
        long maxBytes,
        MessageDigest digest) throws IOException {

    byte[] buffer = new byte[64 * 1024];
    long total = 0;
    int n;
    while ((n = in.read(buffer)) != -1) {
        if (n == 0) {
            continue;
        }
        if (n > maxBytes - total) {
            throw new IOException("Byte budget exceeded");
        }
        digest.update(buffer, 0, n);
        out.write(buffer, 0, n);
        total += n;
    }
    return total;
}
~~~

The caller initializes `MessageDigest.getInstance("SHA-256")`, calls `digest.digest()` after copying, and uses constant-time comparison against the expected digest when timing leaks on sensitive values matter. A SHA-256 **sent by an untrusted server inside the same response** only confirms it matches those bytes; it does not establish an independent trust chain. Never substitute checksums for TLS, authorization, or file-format validation.

### 14.2. `ETag` Should Not Be Treated as a Checksum

`ETag: "v13"` or `ETag: W/"abc"` may be a version, timestamp, or server-chosen hash. A **weak ETag** has different semantics from a strong validator; never take an arbitrary ETag and assume it is the payload's SHA-256. For HTTP Range/resume, strong validators/`If-Range` per RFC 9110/9111 help ensure segments come from the same representation, yet require a dedicated state machine as noted in section 15.

## 15. Status 200, 206, 304, Redirects, and Download Resume

Do not treat every 2xx status as a complete PDF file.

| Status | Typical meaning | Policy for full download |
| --- | --- | --- |
| `200 OK` | Full response representation | Proceed to header checks + streaming + signature |
| `206 Partial Content` | One or more byte ranges | Reject unless executing a controlled resume |
| `204 No Content` | No response body | Never treat as a valid empty file |
| `304 Not Modified` | Conditional caching response | Carries no full payload; requires cache validator logic |
| `301/302/303/307/308` | Redirect per HTTP semantics | Disable follow or revalidate origin, path, credentials |
| `400/401/403/404` | Request/auth/not-found error | Close body; never save error JSON/HTML as PDF |
| `429/500/502/503/504` | Rate limit / upstream failure | Bounded retry per contract; never publish partial |

### 15.1. What Is Needed When Resuming with Range?

Resuming a download is not simply “I have 5 MiB so send `Range: bytes=5242880-`”. It requires:

1. Persisting representation state and a **strong validator** when available (such as an appropriate ETag).
2. Sending `Range`/`If-Range` semantically and validating `206` with `Content-Range`.
3. Checking start/end/total sizes, zero overlaps/gaps, and all byte limits.
4. Never appending if the server returns `200` with the full file; restart from zero or follow an explicit policy.
5. Never mixing bytes from two file versions if the origin updates the file.
6. Keeping the staging file unpublished until the entire representation is verified.
7. Subjecting every range/read to deadlines, retry budgets, and total byte quotas.

Example request:

~~~http
GET /api/invoices/inv-682/document HTTP/1.1
Range: bytes=5242880-
If-Range: "strong-etag-from-previous-response"
~~~

Resumable operations must be designed explicitly. **This lab accepts only `200`** and does not handle `206`.

### 15.2. Handling a 302 with a New Download URL

Some APIs redirect to a presigned object-storage URL. The URL in `Location` is server-supplied data and does not authorize sending Billing credentials to storage. If following is necessary:

- Verify HTTPS scheme, allowed host/port/path, and signed query tokens per policy.
- Bound redirect hops, sizes, timeouts, and credential scopes **per hop**.
- Strip Billing `Authorization` before calling object storage.
- Distinguish the final hop's `Content-Disposition` from original metadata; neither is trusted as a storage path.

Merely seeing `"invoice.pdf"` inside `Location` or its query string does not authorize connecting to an unapproved host.

## 16. Timeouts and Cancellation When Bodies Are Streamed

Setting `HttpRequest.timeout(Duration.ofSeconds(8))` in the JDK **must not be mechanically assumed** to stop every `InputStream.read` after response headers have returned across every JDK/version. With streaming handlers, `send()` completion time differs from body completion time. Verify actual transport behavior and **set a deadline across the entire streaming chain** (read/transfer/scan/publish), alongside a read-idle timeout or properly designed watchdog.

~~~text
T=0.0s  Open HTTP request
T=0.5s  Receive 200 + headers, return InputStream
T=0.5s  Start bounded copy
T=1.0s  Receive first 64 KiB
T=1.5s  No further body bytes
T=...   Without read-idle/deadline, download can stall
~~~

### 16.1. Layering Timeouts

| Limit | Phase | On exceedance |
| --- | --- | --- |
| DNS/connect | Resolution + TCP connect | Transport failure; no temp created |
| TLS handshake | TLS cert/key exchange | Fail closed; never downgrade to HTTP |
| Pool acquire | Waiting for connection slot | Reject/timeout per budget |
| Response headers timeout | Waiting for status/headers | Cancel exchange; save no file |
| **Read idle timeout** | Too long without new bytes | Cancel/close stream; delete temp |
| **Absolute download deadline** | Total request + stream + validation | Cancel; do not publish |
| Scan/parse timeout | Format/AV processing | Quarantine or reject; do not publish |
| Queue wait timeout | Waiting for worker/capacity | Prevent unbounded queues |

Never run blocking file I/O or heavy antivirus scans on the Reactor Netty event loop. With Spring `WebClient`, control schedulers and quotas so `boundedElastic` queues never grow huge.

### 16.2. Cancellation Is Best-Effort, Yet Cleanup Must Be Certain

When the client stops mid-transfer:

- Use `try-with-resources` to close JDK `InputStream` / Spring `ClientHttpResponse`.
- In Reactor, cancelling the subscription requests upstream to stop emitting; always release `DataBuffer`s per contract.
- Delete unpublished temp files and release disk reservations.
- Never signal business “download succeeded” merely because `200` arrived.
- Whether the server continues sending or the socket closes is transport behavior; never try to drain gigabytes just to reuse a socket.

### 16.3. Where Can a Retry Start?

If a previous download reached 5 MiB and timed out, a regular `GET` retry from the beginning **creates a fresh staging file** and re-validates size/MIME/signature. Never append onto a broken file unless running a validated resume state machine as in section 15. For large files, never retry indefinitely, as repeated byte transfers overload network, disk, and upstream.

## 17. Spring `RestClient`: `exchange()` to Read the Stream at the Right Moment

Spring `RestClient` is a blocking client. When file streaming requires validating status/headers before reading the body and copying under quota, `exchange((request, response) -> ...)` provides direct access to `ClientHttpResponse`:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Path;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class BillingRestDownloader {
    private static final long MAX = 10L * 1024 * 1024;

    private final RestClient client;
    private final Path stagingDir;
    private final Path readyDir;

    public BillingRestDownloader(
            RestClient client, Path stagingDir, Path readyDir) {
        this.client = client;
        this.stagingDir = stagingDir;
        this.readyDir = readyDir;
    }

    public Path fetchPdf(String invoiceId) {
        if (invoiceId == null
                || !invoiceId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid invoiceId");
        }

        return client.get()
                .uri("/api/invoices/{id}/document", invoiceId)
                .accept(MediaType.APPLICATION_PDF)
                .header(HttpHeaders.ACCEPT_ENCODING, "identity")
                .exchange((request, response) -> {
                    if (response.getStatusCode().value() != 200) {
                        throw new IOException("Unexpected HTTP status");
                    }

                    HttpHeaders headers = response.getHeaders();
                    MediaType type = headers.getContentType();
                    if (type == null
                            || !"application".equals(type.getType())
                            || !"pdf".equals(type.getSubtype())) {
                        throw new IOException("Invalid Content-Type");
                    }

                    String encoding = headers.getFirst(
                            HttpHeaders.CONTENT_ENCODING);
                    if (encoding != null
                            && !"identity".equalsIgnoreCase(
                                    encoding.trim())) {
                        throw new IOException("Encoding denied");
                    }

                    long declared = headers.getContentLength();
                    if (declared == 0 || declared > MAX) {
                        throw new IOException("Size denied");
                    }

                    // PdfStaging.store is defined immediately below.
                    try (InputStream body = response.getBody()) {
                        return PdfStaging.store(
                                body, declared, MAX,
                                stagingDir, readyDir);
                    }
                });
    }
}
~~~

In this sample, `RestClient` must be configured with `baseUrl("https://billing.example")`, a request factory enforcing TLS verification, redirects disabled, timeouts, and Billing-scoped credentials. The checks above are a **subset** of the header policy; to reject duplicate/invalid `Content-Length` or multiple `Content-Type` values in Java, inspect the header value lists and the specific HTTP engine's behavior.

### 17.1. Reusable Staging Helper for Spring `RestClient`

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

public final class PdfStaging {
    private PdfStaging() {}

    public static Path store(
            InputStream in,
            long declaredLength,
            long maxBytes,
            Path stagingDir,
            Path readyDir) throws IOException {

        Path temp = Files.createTempFile(
                stagingDir, "pdf-", ".part");
        boolean published = false;

        try {
            long actual;
            try (OutputStream out = Files.newOutputStream(
                    temp, StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                actual = BoundedCopy.copy(in, out, maxBytes);
            }

            if (actual == 0 || (declaredLength >= 0
                    && declaredLength != actual)) {
                throw new IOException(
                        "Empty or inconsistent body length");
            }

            FileSignature.requirePdf(temp);
            // Validate full PDF / scan if required by contract.

            Path target = readyDir.resolve(
                    UUID.randomUUID() + ".pdf");
            Files.move(temp, target,
                    StandardCopyOption.ATOMIC_MOVE);
            published = true;
            return target;
        } finally {
            if (!published) {
                Files.deleteIfExists(temp);
            }
        }
    }
}
~~~

This helper reuses `BoundedCopy` and `FileSignature` from sections 5 and 8. The caller must protect private directories, same `FileStore`, and collisions as in section 12. Never use `filename` from headers to construct `target`. Here `declaredLength=-1` means “undeclared header”; `0` or values exceeding max are blocked before calling the helper.

**Response lifecycle note:** `RestClient.exchange(...)` closes `ClientHttpResponse` after the callback returns per API contract. Therefore **never return the `InputStream` out of the callback** to read later, as the response may already be closed. The file must be copied and validated inside the callback, or wrapped in an abstraction with explicit resource-lifetime ownership. If using `retrieve()`, body-to-byte-array or body-to-`Resource` does not automatically guarantee an actual-byte hard cap before buffering.

### 17.2. Spring `ContentDisposition` Parser

If extracting a display name:

~~~java
String suggested = response.getHeaders()
        .getContentDisposition()
        .getFilename();

String label = DisplayNamePolicy.safeLabel(
        suggested,
        generatedId,
        ".pdf");
~~~

`generatedId` is the file's own application-generated ID. Never pass `suggested` or `label` into a storage path. With non-RFC `Content-Disposition`, you may **ignore the label** and use an application-generated name. Avoid letting malformed display metadata fail an otherwise-verified PDF unless the contract mandates a filename; when required, define fail vs. ignore explicitly.

## 18. Spring `WebClient`: Streaming `DataBuffer` and Pre-Write Quotas

`WebClient` typically performs non-blocking I/O; for large files, never call `bodyToMono(byte[].class)` or unbounded `DataBufferUtils.join`, which can materialize the entire payload in memory.

The right API is:

~~~java
Mono<Path> result = client.get()
        .uri("/api/invoices/{id}/document", invoiceId)
        .exchangeToMono(response -> {
            // Check status/headers first, stream DataBuffers incrementally.
            // Do not subscribe manually and do not block the event loop.
        });
~~~

The snippet above is a **flow-illustrating skeleton**, not a complete `Mono`-returning lambda; the full implementation follows next.

### 18.1. Bounded `DataBuffer` Pipeline with `usingWhen`

The example below focuses on **lifecycle, byte budget, and temp cleanup**. The class holds `WebClient client`, `Path stagingDir`, and `Path readyDir` configured with a trusted base URL and private storage:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SynchronousSink;
import reactor.core.scheduler.Schedulers;

public final class ReactivePdfDownloader {
    private static final long MAX = 10L * 1024 * 1024;

    private final WebClient client;
    private final Path stagingDir;
    private final Path readyDir;

    public ReactivePdfDownloader(
            WebClient client, Path stagingDir, Path readyDir) {
        this.client = client;
        this.stagingDir = stagingDir;
        this.readyDir = readyDir;
    }

    public Mono<Path> download(String invoiceId) {
        if (invoiceId == null
                || !invoiceId.matches("[A-Za-z0-9_-]{1,64}")) {
            return Mono.error(new IllegalArgumentException(
                    "Invalid invoice ID"));
        }

        return client.get()
                .uri("/api/invoices/{id}/document", invoiceId)
                .accept(MediaType.APPLICATION_PDF)
                .header(HttpHeaders.ACCEPT_ENCODING, "identity")
                .exchangeToMono(this::handleResponse);
    }

    private Mono<Path> handleResponse(ClientResponse response) {
        if (response.statusCode().value() != 200) {
            return Mono.error(new IOException("Unexpected HTTP status"));
        }

        HttpHeaders h = response.headers().asHttpHeaders();
        MediaType type = h.getContentType();
        String encoding = h.getFirst(HttpHeaders.CONTENT_ENCODING);
        long declared = h.getContentLength();

        if (type == null
                || !"application".equals(type.getType())
                || !"pdf".equals(type.getSubtype())
                || (encoding != null
                    && !"identity".equalsIgnoreCase(encoding.trim()))
                || declared == 0 || declared > MAX) {
            return Mono.error(new IOException("Unsafe response metadata"));
        }

        Mono<Path> newTemp = Mono.fromCallable(() ->
                Files.createTempFile(stagingDir, "rx-", ".part"))
                .subscribeOn(Schedulers.boundedElastic());

        return Mono.usingWhen(
                newTemp,
                temp -> writeVerifyPublish(response, temp, declared),
                this::deleteTemp,
                (temp, failure) -> deleteTemp(temp),
                this::deleteTemp);
    }

    private Mono<Path> writeVerifyPublish(
            ClientResponse response, Path temp, long declared) {

        AtomicLong seen = new AtomicLong();
        Flux<DataBuffer> bounded = response.bodyToFlux(DataBuffer.class)
                .handle((DataBuffer buffer,
                         SynchronousSink<DataBuffer> sink) -> {

                    long size = buffer.readableByteCount();
                    if (size > MAX - seen.get()) {
                        DataBufferUtils.release(buffer);
                        sink.error(new IOException("File too large"));
                        return;
                    }
                    seen.addAndGet(size);
                    sink.next(buffer);
                })
                .doOnDiscard(DataBuffer.class,
                        DataBufferUtils::release);

        return DataBufferUtils.write(
                    bounded, temp,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)
                .then(Mono.fromCallable(() -> {
                    long size = seen.get();
                    if (size == 0 || (declared >= 0
                            && declared != size)) {
                        throw new IOException("Incomplete PDF body");
                    }
                    FileSignature.requirePdf(temp);
                    Path ready = readyDir.resolve(
                            UUID.randomUUID() + ".pdf");
                    Files.move(temp, ready,
                            StandardCopyOption.ATOMIC_MOVE);
                    return ready;
                }).subscribeOn(Schedulers.boundedElastic()));
    }

    private Mono<Void> deleteTemp(Path temp) {
        return Mono.fromRunnable(() -> {
                    try {
                        Files.deleteIfExists(temp);
                    } catch (IOException e) {
                        throw new UncheckedIOException(e);
                    }
                })
                .subscribeOn(Schedulers.boundedElastic())
                .then();
    }
}
~~~

**Key points of the pipeline:**

1. `exchangeToMono` inspects status/headers **before** subscribing to the file body. When returning an error early, `WebClient` manages releasing the unconsumed body once the publisher terminates per contract.
2. `handle` checks `buffer.readableByteCount()` **before passing the buffer to the writer**, ensuring no write exceeds `MAX`. It counts bytes of the `DataBuffer`s emitted by the codec, so understand connector decompression behavior.
3. A rejected buffer is released via `DataBufferUtils.release(buffer)`; buffers discarded on error/cancel are handled by `doOnDiscard(...)`.
4. With `DataBufferUtils.write(Publisher<DataBuffer>, Path, ...)`, Spring uses a file channel and releases written buffers; **unlike** `write(..., OutputStream/Channel)` overloads returning `Flux`, where the caller must release buffers after writing.
5. `Mono.usingWhen` cleans up temp on complete/error/cancel. Once temp is moved to ready, `deleteIfExists(temp)` is a harmless no-op that never deletes the finished file.
6. Staging/verification/atomic move/delete run on `Schedulers.boundedElastic()`, never blocking the Reactor Netty event loop.
7. Never call `subscribe()` manually or `block()` inside reactive request handlers. If a sync API wrapper is needed, bridge reactive → blocking **only at an approved boundary**, never on the event loop.

**Production limitations:** the example omits scan/read-idle timeouts, disk reservations, virus scanning, full PDF format validation, concurrency/queue caps, and trusted digest checks. Abrupt cancellation while the async file channel is still closing can cause temp deletion to fail on some OSes (especially Windows); add a monitored janitor/retry cleanup. Never assume `usingWhen` alone replaces process-crash lifecycle recovery.

### 18.2. Why Does `takeUntilByteCount` Not Replace a Hard-Error Policy?

Reactor/Spring `DataBufferUtils.takeUntilByteCount(publisher, max)` forwards up to a byte budget and completes per operator semantics. It **does not automatically mean** “error if the server sends byte 10,485,761”; if an operator truncates the stream and publishes the file, the application can accidentally persist a **truncated file marked as successful**.

If business logic requires “fail above 10 MiB”, implement a counter that signals **an error before writing past the cap**, like `handle` above, and verify EOF/completion. Using `join(..., maxByteCount)` is also unsuitable for large files when the goal is **stream-to-disk**, even with a memory cap.

### 18.3. `DataBufferLimitException` Is Not the Entire Download Policy

Spring codecs can limit `maxInMemorySize` for operations that buffer bodies to decode. It **does not guarantee** every `bodyToFlux(DataBuffer.class)` stops after 10 MiB, does not govern disk file size, and sets no budget after archive decompression. Each download pipeline still needs its own bounds.

### 18.4. Never Use `onErrorResume` to Return a Temp File as Success

~~~java
// ANTI-PATTERN: partial file returned to caller after a network error.
Mono<Path> unsafe = result.onErrorResume(error ->
        Mono.just(stagingDir.resolve("invoice.part")));
~~~

On size/MIME/timeout failures, keep the state **FAILED**, clean up or quarantine temp, and emit a reason code; never turn an exception into the path of a partial file. If the business allows partial previews, define a separate contract with an explicit `incomplete` flag, never for official invoices.

## 19. System-Wide Resource Limits: A Valid File Can Still Overload the System

An 8 MiB file is under a 10 MiB limit, yet **200 concurrent downloads** can occupy roughly 1.6 GiB of staging data, excluding headers, buffers, parallel scans, network bodies, retries, and filesystem overhead.

Suppose all 200 downloads reach 8 MiB:

\[
S_{\text{staging}} \approx 200 \times 8\ \mathrm{MiB}
= 1600\ \mathrm{MiB}
\]

That is only the **file storage estimate** when all concurrently store full bodies, not JVM memory; streaming with a 64 KiB buffer bounds per-download RAM, yet does not protect disk when task concurrency is high.

### 19.1. Multiple Independent Budgets

| Budget | Illustrative example | Purpose |
| --- | --- | --- |
| Per-file body | 10 MiB | Block an oversized single response |
| Per-file decoded size | 40 MiB | Block gzip/format decompression bombs |
| Per-file pixel count | 24 megapixels | Block huge image decodes |
| Per-file parse time | 3 s | Block parser CPU hangs |
| Concurrent downloads | 8 per instance | Prevent sudden fan-out spikes |
| Pending download queue | 32 tasks | Avoid unbounded waiting requests |
| Disk staging quota | 2 GiB per instance | Prevent filling the volume |
| Files/tenant/day | Per business quota | Prevent abuse and runaway cost |
| Retry attempts | Max 2 or per contract | Avoid repeatedly re-downloading gigabytes |
| Absolute operation deadline | e.g., 30 s | Avoid tying up workers indefinitely |
| Temp file TTL | e.g., a few hours | Reclaim leftover staging after crashes |

These numbers are **illustrative only**. Choose caps based on disk capacity, SLAs, upstream bandwidth, replica count, tenant count, and file types. Never assume 2 GiB suffices when multiple instances share a volume.

### 19.2. Bulkhead + Disk Reservation

A `Semaphore(8)` can cap concurrent downloads in a blocking gateway; in reactive code, use non-blocking admission/bulkheads. Yet 8 requests × 10 MiB can occupy 80 MiB of staging, and if a scanner holds files longer than the HTTP request, files still consume disk after permits release.

Therefore manage:

- **Reservation at job intake**: account for worst-case bytes or expected staging quota rather than waiting for disk-full errors.
- **Release after publish/delete**: including scanner failure/quarantine paths.
- **Ready retention**: published files need TTL/data lifecycle; do not confuse staging quota with total storage quota.
- **Crash recovery**: on restart, locate temp/jobs stuck in `RECEIVING`/`SCANNING` and clean up safely.
- **Fairness**: a tenant requesting hundreds of invoices must not exhaust other tenants' quotas.

### 19.3. Slow Responses and the Connection Pool

If an upstream sends 1 KiB every 30 seconds, a 10 MiB download holds an HTTP connection and worker for a very long time. Capping total bytes alone does not prevent slowloris-like behavior; you need read-idle timeouts and deadlines. When quota is exceeded, **close the body** instead of draining the remaining payload to salvage connection reuse.

If a connection pool has 20 slots and 8 large downloads hold connections for 20–30 seconds, lightweight APIs sharing that dependency can queue up; consider a **dedicated pool/bulkhead for downloads**, or tune reservations and priorities. Unbounded retries only worsen queue buildup.

## 20. Format-Specific File Validation and Content Scanning

A MIME allowlist plus magic bytes is only the first step. Files need deeper validation depending on **intended use** and threat model:

| File type | Additional validation | Risks to watch |
| --- | --- | --- |
| PDF | Parse objects/xref/trailer, encryption policy, signatures if needed | Embedded scripts, forms, malformed structures, parser CVEs |
| PNG/JPEG | Sandbox test decode, max dimensions/pixels/frames | Image decompression/decoder exploits |
| ZIP/TAR | Total uncompressed bytes, entries, depth, paths/symlinks | ZIP bombs, ZIP Slip, symlink traversal |
| Office docs | Content scanning, macro/embedded object policies | Macros/active content and parser exploits |
| HTML/SVG/XML | Sanitization, external resources disabled, max nesting | Scripts, SSRF, XXE, entity expansion |
| Video/audio | Codec validation, duration/dimensions/bitrate caps | Codec vulnerabilities, resource exhaustion |

### 20.1. Archives Must Never Be Extracted Directly by Entry Name

A ZIP entry can be named:

~~~text
../../config/application.yml
folder/../../../secrets.txt
safe/document.pdf
~~~

This is an **untrusted source analogous to `Content-Disposition.filename`**. When extracting, ensure every entry path resolves inside the extraction root, block absolute paths/`..`/symlink escapes, enforce total decompressed bytes, and cap entry count/depth/ratio. Prefer extracting inside a sandbox/private directory with a security-reviewed library rather than writing `root.resolve(entryName)` manually.

### 20.2. Malware Scanning Should Preceded Publishing

A pipeline might stage states as:

~~~text
RECEIVING -> TEMP_STORED -> SIGNATURE_VALIDATED
    -> FORMAT_VALIDATED -> SCAN_PENDING
    -> CLEAN -> READY

Any error/timeout/reject:
    -> REJECTED/QUARANTINED -> cleanup per policy
~~~

Scanners can be resource-heavy or time out; a file must not become visible/public merely because HTTP 200 arrived and its signature matched. If the scanner is unavailable, decide on fail-closed/quarantine or an explicitly approved exception workflow; **never default to “scan skipped => clean”**.

### 20.3. Signed Documents Do Not Equal Malware-Free

A digital signature can verify the signer and integrity per trust chain, yet a validly signed file can still contain payloads dangerous to a parser or viewer. On the same file, you may need:

- Integrity/authenticity from the issuer.
- Format parser validity.
- Malware/content controls.
- Access rights, retention, and deletion.

These layers answer **distinct questions**.

## 21. Serving Downloaded Files Back to Users: Do Not Undo the Safeguards

After downloading and validating, your application might expose the file via `GET /api/invoices/{id}/download`. At that point, **your application server** becomes the new origin of `Content-Type` and `Content-Disposition` for browsers.

### 21.1. Application-Controlled Metadata

| Response header when re-serving | Policy |
| --- | --- |
| `Content-Type` | Derived from verified media type, never raw upstream header |
| `Content-Length` | Measured from actual bytes of the ready file, never stale upstream header |
| `Content-Disposition` | Built from safe display name, never copied raw from upstream |
| `X-Content-Type-Options: nosniff` | Helps curb browser MIME sniffing |
| `Cache-Control` | Chosen for personal data/retention: typically `private, no-store` for sensitive invoices |
| `Content-Security-Policy` | Consider sandboxing/isolation when serving active content |
| `ETag` | Generated per service validator semantics, never copied blindly when bytes differ |

### 21.2. Spring `ContentDisposition` Builder Instead of String Concatenation

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;

String safeLabel = "invoice-682.pdf"; // Already validated by app.
ContentDisposition disposition = ContentDisposition.attachment()
        .filename(safeLabel, StandardCharsets.UTF_8)
        .build();

HttpHeaders out = new HttpHeaders();
out.setContentType(MediaType.APPLICATION_PDF);
out.setContentDisposition(disposition);
out.set("X-Content-Type-Options", "nosniff");
out.setCacheControl("private, no-store");
~~~

This builds **response headers** rather than copying `Content-Disposition` from Billing. Spring's API escapes/encodes according to library rules. When `safeLabel` contains Unicode, pick the appropriate charset overload; never build headers by concatenating `"attachment; filename=" + rawFilename`, which risks quote injection, CR/LF injection, or RFC encoding bugs.

**Note:** `nosniff` does not make a dangerous file harmless to open; it only curbs certain browser sniffing behaviors. If files carry active content or live on an origin with session cookies, isolate the download origin/bucket and enforce strict authorization.

### 21.3. Do Not Expose Files via Storage Paths

`/private/ready/UUID.pdf` is an **internal path**. The download API must authorize the caller for that invoice rather than letting users pass raw filesystem paths or guess UUIDs to read other users' files. Ensure:

- File IDs map to business owners/tenants with authorization checks.
- Absolute storage paths never appear in public error responses or logs.
- Download links with TTL/signatures (if used) are narrowly scoped and never logged with secrets.
- File deletion and retention follow data policies.
- Directory listing and public webroot access to `readyDir` are disabled.

### 21.4. Never Serve a File Before Its State Is `READY`

If DB metadata says `SCAN_PENDING` while the temp file exists on disk, the API must never stream those bytes to a user. Publish only after all mandatory checks succeed and metadata transitions to `READY` consistently; when coordinating object storage and an external DB, use transactions/outboxes so storage and DB states stay consistent.

## 22. Error Handling and Metrics for the Download Pipeline

All errors should carry **distinct** semantics for clear operations:

| Error category | When it occurs | Action |
| --- | --- | --- |
| `DOWNLOAD_STATUS_UNEXPECTED` | Out-of-contract 206/3xx/401/403/5xx | Close body, save no file |
| `DOWNLOAD_LENGTH_TOO_LARGE` | Declared length exceeds cap | Reject before copying |
| `DOWNLOAD_LENGTH_INVALID` | Non-standard/ambiguous length header | Reject or handle per contract |
| `DOWNLOAD_BODY_TOO_LARGE` | Stream exceeds byte limit | Abort, delete temp |
| `DOWNLOAD_BODY_TRUNCATED` | IO error or actual != declared when valid | Fail, do not publish |
| `DOWNLOAD_CONTENT_ENCODING_DENIED` | Unsupported gzip/br | Reject per policy |
| `DOWNLOAD_CONTENT_TYPE_DENIED` | MIME outside allowlist | Reject before copying |
| `DOWNLOAD_SIGNATURE_INVALID` | Magic bytes mismatch | Reject after temp |
| `DOWNLOAD_FORMAT_INVALID` | Invalid PDF/PNG parser structure | Quarantine/abort |
| `DOWNLOAD_FILENAME_REJECTED` | Display label has paths/controls/invalid Unicode | Generated fallback, or reject per contract |
| `DOWNLOAD_STORAGE_FULL` | Disk quota/permission/space error | Clean up, alert |
| `DOWNLOAD_SCAN_FAILED` | Scanner error/timeout | Fail closed/quarantine |
| `DOWNLOAD_TIMEOUT` | Response stream or total deadline exceeded | Cancel/close, clean up |
| `DOWNLOAD_PUBLISH_FAILED` | Atomic move/metadata commit failed | Never expose temp |

### 22.1. Structured Logging Without Secrets or File Contents

~~~json
{
  "event": "outbound_file_download_rejected",
  "dependency": "billing",
  "operation": "downloadInvoicePdf",
  "route": "/api/invoices/{id}/document",
  "reason": "DOWNLOAD_BODY_TOO_LARGE",
  "limitBytes": 10485760,
  "receivedBytes": 10485760,
  "declaredBytes": null,
  "mediaType": "application/pdf",
  "traceId": "trace-example-682"
}
~~~

`receivedBytes` here is the byte count **accepted/written into temp**, excluding the rejected chunk that exceeded the cap; define metrics consistently. Never log `Authorization`, presigned URLs, unsanitized `Content-Disposition` values, file bytes, raw PII, or high-cardinality invoice IDs in metric labels.

### 22.2. Metrics to Observe

| Metric | Unit / labels | Used for |
| --- | --- | --- |
| `file_download.bytes` | Histogram, dependency/type/outcome | Observing size distributions |
| `file_download.duration` | Timer p50/p95/p99 | Evaluating SLAs |
| `file_download.inflight` | Gauge per dependency | Detecting bulkhead saturation |
| `file_download.rejected` | Counter per error reason | Distinguishing MIME/size/filename rejections |
| `file_download.staging.bytes` | Gauge per instance | Preventing disk exhaustion |
| `file_download.staging.files` | Gauge per status/age bucket | Detecting temp leaks |
| `file_download.decoded_bytes` | Counter/histogram | Guarding decompression |
| `file_download.scan.duration` | Timer | Spotting slow scanners |
| `file_download.pool.pending` | Gauge | Spotting connection exhaustion |
| `file_download.cancelled` | Counter by reason | Tracking timeout cleanups |
| `file_download.storage.publish_failed` | Counter | Catching atomic move/ACL failures |
| `file_download.content_type_mismatch` | Counter dependency/expected/actual group | Detecting upstream format changes |

Never put raw filenames, URLs, queries, or tenant IDs in metric labels; use route templates and type categories. Correlation IDs can go into **protected traces/logs**, not unbounded Prometheus/Micrometer dimensions.

### 22.3. When Is Retrying Permitted?

- **Never retry** on invalid `Content-Type`, filename traversal, bad signatures, hard-cap exceedance, or policy denial; those are security/data-contract errors.
- **Bounded retries are allowed** for transient connection resets/503s/timeouts per SLA and GET idempotency, provided each new attempt creates a **fresh staging file** and re-runs all checks.
- If an invoice can change between attempts, use trusted version/ETag/manifest checks so you do not serve a stale/mixed version.
- When disk is full, immediately retrying network downloads worsens the incident; resolve disk quota/capacity first.
- Never fall back to a different host URL after a size/MIME failure unless explicitly authorized by business policy.

## 23. Testing: Verify Files Are Blocked Before Exceeding Quota

Safe download tests must not assert only HTTP 200 or a `.pdf` suffix. You need evidence that **no bytes past the hard cap are accepted, no partial data is published, server filenames never determine storage paths, and no resources leak on failure**.

### 23.1. Unit Testing Byte Boundaries of `BoundedCopy`

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.Arrays;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class BoundedCopyTest {
    @Test
    void acceptsExactlyAtLimit() throws Exception {
        byte[] content = new byte[1024];
        Arrays.fill(content, (byte) 0x41);
        ByteArrayOutputStream out = new ByteArrayOutputStream();

        long copied = BoundedCopy.copy(
                new ByteArrayInputStream(content), out, 1024);

        assertEquals(1024, copied);
        assertArrayEquals(content, out.toByteArray());
    }

    @Test
    void rejectsOneByteOverLimit() {
        byte[] content = new byte[1025];
        ByteArrayOutputStream out = new ByteArrayOutputStream();

        assertThrows(IOException.class, () ->
                BoundedCopy.copy(
                        new ByteArrayInputStream(content), out, 1024));

        // A ByteArrayInputStream may deliver all 1025 bytes
        // in one read; BoundedCopy rejects the chunk before writing.
        assertTrue(out.size() <= 1024);
    }

    @Test
    void rejectsInvalidLimit() {
        assertThrows(IllegalArgumentException.class, () ->
                BoundedCopy.copy(
                        new ByteArrayInputStream(new byte[1]),
                        new ByteArrayOutputStream(), 0));
    }

    @Test
    void permitsMissingBytesToBeDetectedByCaller() throws Exception {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        long actual = BoundedCopy.copy(
                new ByteArrayInputStream(new byte[10]), out, 100);

        long declaredLength = 11;
        assertNotEquals(declaredLength, actual);
        // Staging caller must reject when declared != actual
        // in identity encoding mode.
    }
}
~~~

`ByteArrayOutputStream` is for **small unit tests only**, not production download implementations. In the 1,025-byte case, the method may already have written prior chunks if the source splits data into smaller reads; the invariant is that **total bytes written never exceed 1,024** and the caller **deletes temp** on exception.

### 23.2. Unit Testing Oversized `Content-Length` and Wrong MIME

~~~java
import java.io.IOException;
import java.net.http.HttpHeaders;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class DownloadHeadersTest {
    static HttpHeaders headers(
            String type, String length) {
        return HttpHeaders.of(Map.of(
                "Content-Type", List.of(type),
                "Content-Length", List.of(length)),
                (name, value) -> true);
    }

    @Test
    void deniesTooLargeBeforeStreaming() {
        HttpHeaders h = headers(
                "application/pdf", "10485761");

        assertThrows(IOException.class, () ->
                DownloadHeaders.requirePdfHeaders(
                        h, 10L * 1024 * 1024));
    }

    @Test
    void deniesHtmlDisguisedAsPdf() {
        HttpHeaders h = headers(
                "text/html", "10");

        assertThrows(IOException.class, () ->
                DownloadHeaders.requirePdfHeaders(h, 1024));
    }

    @Test
    void allowsKnownSmallLength() throws Exception {
        HttpHeaders h = headers(
                "application/pdf", "1024");

        assertEquals(1024,
                DownloadHeaders.requirePdfHeaders(h, 2048));
    }

    @Test
    void deniesNonNumericLength() {
        HttpHeaders h = headers(
                "application/pdf", "1e9");

        assertThrows(IOException.class, () ->
                DownloadHeaders.requirePdfHeaders(h, 2048));
    }
}
~~~

`HttpHeaders.of` here is **JDK `java.net.http.HttpHeaders`**, not Spring `org.springframework.http.HttpHeaders`. These tests check metadata policy only; add socket integration tests for HTTP/1.1/HTTP/2 framing and HTTP engine behavior.

### 23.3. Verifying Staging Never Publishes on Signature Mismatch

~~~java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.*;

class PdfStagingTest {
    @TempDir Path workspace;

    @Test
    void wrongSignatureLeavesNoReadyFile() throws Exception {
        Path staging = Files.createDirectory(
                workspace.resolve("staging"));
        Path ready = Files.createDirectory(
                workspace.resolve("ready"));
        byte[] bad = "<html>not a PDF</html>"
                .getBytes(StandardCharsets.UTF_8);

        assertThrows(IOException.class, () ->
                PdfStaging.store(
                        new ByteArrayInputStream(bad),
                        bad.length, 1024, staging, ready));

        try (Stream<Path> contents = Files.list(ready)) {
            assertEquals(0, contents.count());
        }
        try (Stream<Path> leftovers = Files.list(staging)) {
            assertEquals(0, leftovers.count());
        }
    }
}
~~~

This is a **local filesystem** test and does not verify root ACLs, atomic move semantics on network filesystems, or scanner readiness. Use `@TempDir` so tests never touch files outside the test sandbox.

### 23.4. Testing Misleading `Content-Disposition` Values

Place these values in **header fixtures**, never passing them directly to `Path.resolve`:

~~~http
Content-Disposition: attachment; filename="../../secrets.yml"
Content-Disposition: attachment; filename="invoice.pdf.exe"
Content-Disposition: attachment; filename="CON.pdf"
Content-Disposition: attachment; filename="report;draft.pdf"
Content-Disposition: attachment; filename*=UTF-8''h%C3%B3a%20%C4%91%C6%A1n.pdf
Content-Disposition: attachment; filename="fallback.pdf"; filename*=UTF-8''report.pdf
~~~

Expectations:

- The download storage key is built from an **internal UUID/ID**, completely invariant to any filename value.
- Malformed filenames become a safe display fallback or a metadata error per contract.
- `filename*` takes precedence when a compliant parser accepts both fields as valid.
- Names containing `;` inside quotes are not split prematurely by `split(";")`.
- Server extensions never dictate the stored extension or invoke dangerous handlers.
- Windows reserved names, path traversal, and Unicode controls cannot bypass the display-name policy.

### 23.5. Integration Testing with MockWebServer or HTTPS Test Server

With **MockWebServer 4.x** or WireMock/Jetty HTTPS:

1. Start the server with a test CA certificate and matching hostname SAN; configure the client to trust only that test CA.
2. Return `200`, `Content-Type: application/pdf`, and a **known small PDF fixture**.
3. When bytes/signature pass, assert ready contains one exact file and staging is empty.
4. When `Content-Type: text/html`, assert the body is closed and ready stays empty.
5. When `Content-Length` exceeds the cap, assert **no temp file is created** and unnecessary body bytes are not read.
6. When **chunked/no `Content-Length`** sends 10 MiB + 1 byte, assert rejection **mid-stream**, never writing past the cap.
7. When the server disconnects early / resets the stream, assert temp is cleaned up and no business success occurs.
8. When the filename contains traversal/absolute paths, assert the file appears only under the generated storage name.

In tests where a body sends **more bytes than `Content-Length`**, an RFC-compliant HTTP engine may treat trailing bytes as the next message or raise a framing error; do not assume the application stream will see all extra bytes. To prove **the in-app hard cap**, test with chunked transfer encoding, omitted length, or a mock publisher emitting extra chunks. Framing mismatches are tested separately per HTTP engine.

### 23.6. Fault and Resource-Lifecycle Test Matrix

| Scenario | Setup | Criterion |
| --- | --- | --- |
| Header size > cap | `Content-Length: 10485761` | Early reject, 0 temp bytes |
| Header missing | No `Content-Length` | Bounded stream still enforces cap |
| Body equals cap | 10,485,760 bytes | Passes if type/signature are valid |
| Body cap + 1 | 10,485,761 bytes | Fails, no ready file |
| Very large HTTP chunked | Long-running chunks | Aborts on exceedance; never buffers all |
| Slow-drip body | 1 KiB every several seconds | Read-idle/total timeout, temp deleted |
| `Content-Encoding: gzip` | Disallowed coding | Rejected at headers if identity-only |
| Gzip bomb | Huge expansion ratio | Decoded budget/ratio/time cap triggers |
| HTML under PDF header | Right MIME, wrong bytes | Signature/parser fails |
| PNG bytes under PDF header | PNG signature, PDF `Content-Type` | Rejected |
| Valid PDF prefix, corrupt trailer | Corrupted fixture | Format parser fails before publish |
| 401/403/404/503 response | Error JSON/HTML body | Never saved as PDF |
| `206 Partial Content` | Unexpected range response | Not treated as full file |
| `304 Not Modified` | Conditional response | Does not create an empty new file |
| 302 redirect to unfamiliar host | Malicious `Location` | Token never forwarded |
| Server filename traversal | `../config.yml` | Generated ID, nothing written outside root |
| Unicode `filename*` | UTF-8 extended value | Display metadata per parser; storage ID unchanged |
| Windows reserved name | `CON.pdf` | Never used as storage path |
| Disk full / permission denied | Simulated FS or volume test | Fail closed, cleanup/alert |
| Atomic move unsupported | Non-atomic `FileStore` | Never publishes partial file |
| Cancel `WebClient` mid-body | Reactor cancellation | Buffers released, temp/janitor cleaned |
| 100 concurrent downloads | Controlled load | Bulkhead/disk quota/pool stay within limits |
| Process crash after 3 MiB | Kill test worker | Startup janitor identifies and removes stale temp |
| Scan service unavailable | Timeout/503 from scanner | File never transitions to `READY` |

### 23.7. Unit Tests Cannot Replace Integration Tests

`BoundedCopyTest` does not prove JDK `BodyHandlers.ofInputStream` closed the socket on 503. `PdfStagingTest` does not prove TLS certificates were verified or HTTP connections reused. A mocked `WebClient` can prove a publisher emits a size error, yet **cannot** prove `PooledDataBuffer`s are released when Netty's allocator issues direct buffers. Each test tier verifies its own boundary:

- Unit: byte counters, MIME validators, naming policies.
- HTTP integration: response headers, chunked framing, streaming, resets, redirects.
- Filesystem: temp cleanup, ACLs, move behavior, disk quotas.
- Reactive integration: `DataBuffer` leaks, cancellation, non-blocking event loop.
- Load/fault: pool pressure, disk capacity, retries, post-crash cleanup.

## 24. Hands-on Lab: Downloading and Storing PDF Invoices Within Quota

**Prompt:** The Orders application downloads invoices from the Billing API via `GET /api/invoices/{id}/document`, validates the files, and stores them in private storage. Billing may return oversized data, wrong MIME types, omit `Content-Length`, attach malicious filenames, or close the connection mid-body. Implement **at least one JDK or Spring gateway**, then run tests covering both success and failure paths.

### 24.1. Input Contract

- `invoiceId`: 1–64 ASCII characters in `[A-Za-z0-9_-]`.
- Host must be `billing.example` over HTTPS; all redirects are blocked by default.
- HTTP method is strictly `GET` for full downloads.
- Expected response: `200 OK`, `Content-Type: application/pdf`.
- `Content-Encoding`: identity/absent only in version 1.
- `Content-Length`: optional; if present, must be valid and ≤ 10 MiB.
- **Actual streamed bytes**: must not exceed 10 MiB; empty or truncated bodies are errors.
- PDF magic `%PDF-` must match; parser/scan per security policy.
- Server-provided filename is advisory; storage key is application-generated.
- Only `READY` files may be served by the API to authorized users.

### 24.2. Illustrative Configuration

~~~yaml
integration:
  billing-download:
    base-url: https://billing.example
    expected-media-type: application/pdf
    allowed-status: 200
    allowed-content-encoding: identity
    max-body-bytes: 10485760
    staging-directory: /srv/app/private/staging
    ready-directory: /srv/app/private/ready
    redirect-policy: deny
    max-concurrent-downloads: 8
    max-waiting-downloads: 32
    overall-deadline-ms: 30000
    scan-before-publish: true
    generate-storage-name: true
~~~

This is a **lab-designed custom configuration**, not standard Spring Boot properties. Bind it yourself via `@ConfigurationProperties` and enforce the values. Both directories must be provisioned by deployment with proper filesystem permissions; on Windows, substitute real paths and verify atomic rename/ACLs. Never commit secrets/tokens in YAML.

### 24.3. Stage A — Baseline Behavior and Byte Budget

1. Implement `BoundedCopy.copy(...)` from section 5 and test with 0, 1, 1,024, limit, and limit+1 bytes.
2. Use `BodyHandlers.ofInputStream()` or `RestClient.exchange()`; inspect headers before creating any temp file.
3. When `Content-Length` exceeds the cap, **close the body and reject immediately**.
4. When length is missing, continue streaming while the hard cap remains active.
5. On interrupted or short bodies in identity mode, return an error and delete temp.
6. Log received bytes and reason codes without logging raw file contents.

**Deliverable evidence:** tests at exact cap PASS; cap+1 FAIL; `readyDir` holds no partial files; memory does not grow linearly with file size.

### 24.4. Stage B — Media Type and File Signature

1. Have the server return `Content-Type: application/pdf` with a valid PDF fixture.
2. Change the header to `text/html` while keeping the same bytes: client must reject early.
3. Keep the PDF header while sending an HTML body: client must reject during signature check.
4. Send a PDF with `%PDF-` prefix and corrupted structure: test advanced parser validation if available.
5. Send `Content-Encoding: gzip`: the identity-only version must reject without auto-decompressing.
6. If implementing gzip support later, measure both **encoded and decoded budgets** and test decompression ratios.

**Evidence:** final file appears only after actual bytes, MIME, and format checks all pass. A `.pdf` filename never counts as validation.

### 24.5. Stage C — Filenames from `Content-Disposition`

Test:

~~~http
Content-Disposition: attachment; filename="invoice-682.pdf"
Content-Disposition: attachment; filename="../../application.yml"
Content-Disposition: attachment; filename="invoice.pdf.exe"
Content-Disposition: attachment; filename="CON.pdf"
Content-Disposition: attachment; filename*=UTF-8''h%C3%B3a%20%C4%91%C6%A1n.pdf
~~~

Requirements:

- Every ready file gets a **generated ID** and `.pdf` extension from the validated type, never from the header filename.
- No file appears outside the authorized `readyDir`/`stagingDir`.
- If preserving labels, use an RFC 6266 parser and safe display policy; labels never become storage paths.
- Long/duplicate/invalid headers must never cause hangs, crashes, or directory escapes.

### 24.6. Stage D — Slow Streams, Cancellation, and Concurrent Downloads

1. Use a mock HTTP server delaying chunks to simulate a slow response; verify read-idle/absolute deadlines.
2. Cancel the client at 50% body; verify source body cleanup, temp deletion, and cancellation metrics.
3. Simulate 100 concurrent downloads with max in-flight 8 and queue 32; excess tasks must fail/wait per policy without immediately creating 100 temp files.
4. Measure `staging.bytes`/`staging.files` under load and after tasks finish.
5. Crash a worker mid-download; run the janitor job on restart and prove stale temp files are never published.
6. Simulate scanner timeout/failure: files must not transition to `READY`.

**Evidence:** dashboard/logs reporting p95/p99, bytes/download, failure reasons, peak inflight/pending, post-test temp file counts, and cleanup failure counts.

### 24.7. Results Recording Table

| Test | Expected | Observed | PASS/FAIL |
| --- | --- | --- | --- |
| Valid PDF, 100 KiB | `READY` file; `type/pdf`; generated name | *(fill in)* | *(fill in)* |
| Missing `Content-Length` | Streams within cap | *(fill in)* | *(fill in)* |
| Header Length > 10 MiB | Rejected before creating temp | *(fill in)* | *(fill in)* |
| Chunked body = 10 MiB + 1 byte | Fails, no `READY` file | *(fill in)* | *(fill in)* |
| HTTP 200 + HTML body | Signature fails | *(fill in)* | *(fill in)* |
| MIME `image/png` with PDF body | MIME mismatch | *(fill in)* | *(fill in)* |
| `Content-Encoding: gzip` | Rejected by identity-only | *(fill in)* | *(fill in)* |
| Filename `../secret.txt` | Nothing written outside root | *(fill in)* | *(fill in)* |
| Unicode `filename*` | Metadata/label per policy | *(fill in)* | *(fill in)* |
| Stream reset mid-file | Temp cleaned up, no `READY` | *(fill in)* | *(fill in)* |
| HTTP 206 | Partial not accepted as full file | *(fill in)* | *(fill in)* |
| HTTP 302 to unknown host | Billing token not leaked | *(fill in)* | *(fill in)* |
| Read idle / overall timeout | Cancelled and cleaned up | *(fill in)* | *(fill in)* |
| 100 concurrent downloads | Quotas and queue limits respected | *(fill in)* | *(fill in)* |
| Disk full / move fails | Partial never published | *(fill in)* | *(fill in)* |
| Service crash | Janitor cleans leftover temp | *(fill in)* | *(fill in)* |

### 24.8. Acceptance Criteria

An implementation completes the lesson when:

- Invalid status/metadata is rejected **before** creating an output file.
- A **hard byte limit during streaming** is enforced, not only `Content-Length` or post-download file size.
- Per-operation MIME allowlist and appropriate signature/format validation are present.
- Server filenames are never used as storage paths; generated IDs, safe extensions, and ACLs are enforced.
- Incomplete downloads never appear in `READY`; staging temp files are deleted or quarantined per policy on error/crash.
- TLS/redirect/credential scopes match the HTTP client and dependency.
- Negative tests cover missing `Content-Length`, cap+1, 200 HTML, filename traversal, cancellation, and resource cleanup.
- Concurrency/disk quotas and read-idle/operation deadlines are enforced.
- Logs/metrics allow tracing errors without exposing secrets, raw file contents, or PII.

## 25. Anti-Patterns and Fixes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Using `BodyHandlers.ofByteArray()` for unbounded bodies | Heap / OOME | `ofInputStream` + chunked hard cap |
| Calling `transferTo` and checking size afterward | Too late to stop huge payloads | Increment counter before writing |
| Trusting `Content-Length` as exact byte count | Absent/malformed headers, decompression differs | Early reject + actual counter |
| `orElse(0)` when `Content-Length` is absent | Confuses unknown with empty | Unknown sentinel + streaming |
| Casting `long` `Content-Length` to `int` | Overflow / negative allocation | Strict `long` parse; never allocate from header |
| Peeking 8 bytes without deducting from cap | Permits exceeding limit by 8 bytes | Count all bytes or sniff temp after copy |
| Checking only `Content-Type` header | Server can spoof MIME | MIME allowlist + magic/parser |
| Checking only magic bytes | Polyglot/corrupted/malicious files | Format validation and scanner/sandbox |
| Accepting `application/octet-stream` by default | Actual format unknown | Explicit contract or reject |
| Parsing `Content-Disposition` with semicolon `split` | Breaks on quoted filenames / `filename*` | RFC 6266 parser |
| Saving raw `filename` from server | Traversal/overwrite/OS special names | Generated storage ID |
| Saving `invoice.pdf.exe` because `"pdf"` appears | Opened by dangerous handler | Verified type → extension |
| Relying on `Path.normalize().startsWith(root)` against all symlink races | TOCTOU | Private directories, secure FS operations |
| Writing directly to final file | Publishes partial file on timeout/crash | Staging + verify + atomic publication |
| Treating `ATOMIC_MOVE` as `CREATE_NEW` | Can replace target depending on provider | Unique ID/DB constraint/owner-only namespace |
| Unaware cross-filesystem rename | Non-atomic move, exposes partial state | Same `FileStore` or object-storage protocol |
| Assuming `Content-Encoding` is identity when library auto-decompresses | Miscounts representation bytes | Verify HTTP engine, enforce two budgets |
| Using `takeUntilByteCount` and returning success | Truncated file without error | Counter + error when exceeded |
| Unbounded `DataBufferUtils.join` | Loads entire file into heap | Streaming `write` + byte cap |
| Forgetting to release Netty `DataBuffer`s on error | Memory/pool leaks | `DataBufferUtils.release` / `doOnDiscard` |
| Returning `InputStream` out of `RestClient.exchange` callback | Response already closed | Consume/copy inside callback |
| Accepting `206` as a full PDF file | Partial file published | Status contract, range state machine |
| Using arbitrary `ETag` as SHA-256 | False integrity | Trusted hash / strong validator semantics |
| Retrying a stalled download via fresh GET and appending | Mixes versions, duplicates bytes | New staging file or validated resume |
| Sharing one pool across long downloads and short calls unmonitored | Pool slots starved | Dedicated bulkheads/pool budgets |
| Retrying continuously on disk full | Increases load/disk pressure | Capacity/cleanup, fail closed |
| Skipping temp cleanup on cancellation | Disk leaks over repeated failures | `finally`/`usingWhen`/janitor |
| Treating digitally signed files as parser-safe | Parsers can still be exploited | Format/AV/sandbox policies |
| Putting raw filenames in metric labels | Leaks / cardinality explosion | Type/route/reason codes |
| Allowing browsers direct access to `readyDir` | Bypasses authorization | Download API with owner/tenant checks |
| Skipping content validation because TLS succeeded | Trusted endpoints can still serve wrong data | Validate responses independently |

### 25.1. Code Review Checklist

- [ ] Endpoint and operation accept only a structured invoice ID, never arbitrary download URLs?
- [ ] HTTP status 200 checked before streaming? 206/304/3xx handled explicitly or rejected?
- [ ] `Content-Length` parsed/validated while still enforcing an actual-byte hard cap?
- [ ] Lengthless/chunked responses checked so truncated bodies never succeed?
- [ ] `Content-Encoding` and HTTP transport auto-decompression behavior confirmed?
- [ ] MIME allowlist matches exact type rather than `startsWith` or file extensions?
- [ ] Magic bytes, parser, and malware scanning match the file type?
- [ ] `Content-Disposition.filename`/`filename*` never used as a storage path?
- [ ] Windows/Unicode/control/path traversal/collision risks handled at the display layer?
- [ ] Files written to private staging and published only after verification with clear atomic/consistency semantics?
- [ ] All error/cancel/timeout paths close streams/responses and clean up temp files?
- [ ] Reactive `DataBuffer`s released properly without blocking the Netty event loop?
- [ ] Limits enforced on max body/decoded bytes, inflight, queue, disk quota, and scanner time?
- [ ] Re-served `Content-Type`/`Content-Length` derived from the validated file rather than raw upstream headers?
- [ ] Access control enforced by owner/tenant when serving ready files?
- [ ] Logs/metrics omit file bytes, secrets, sensitive invoice IDs, or raw filenames?
- [ ] Negative tests cover cap+1, absent headers, HTML masquerading, filename traversal, resets, and crashes?

## 26. Self-Check Questions

1. Why can `Content-Length` not replace counting the actual bytes read from an HTTP response?
2. Does an absent `Content-Length` mean the file is empty? When is it commonly absent?
3. At which processing layers do HTTP/1.1 `Transfer-Encoding: chunked` and `Content-Encoding: gzip` differ?
4. Does HTTP/2 use HTTP/1.1 `Transfer-Encoding: chunked`?
5. How many bytes are in 10 MiB? How does it differ from 10 decimal MB?
6. Why should you never cast a `long` `Content-Length` to `int` to allocate an array?
7. If a header declares 1 MiB yet the server sends 50 MiB under valid framing, which cap must the app enforce?
8. If the header omits length, how do you guarantee a 10 MiB + 1 byte file is never published?
9. Why is checking `n > maxBytes - total` safer than `total + n > maxBytes` in `long` arithmetic?
10. When the hard cap is exceeded, must the application drain multiple GiB just to reuse the connection?
11. When does JDK `BodyHandlers.ofInputStream()` return `HttpResponse` relative to the body?
12. Who must close the `InputStream` from `BodyHandlers.ofInputStream()`, and what happens if it is not closed?
13. Why is `BodyHandlers.ofFile()` not by itself an oversize-file protection policy?
14. Does calling `InputStream.transferTo()` and checking file size afterward guarantee a hard cap?
15. If peeking 8 signature bytes before copying, how do you prevent exceeding the cap by 8 bytes?
16. How do representation bytes, decoded bytes, and image pixel counts differ?
17. With a 100 KiB gzip payload expanding to 200 MiB, what does a 10 MiB network byte cap protect and what does it miss?
18. Can a 2 MiB ZIP file decompress to 1 GiB? What limits are needed during extraction?
19. Why is `Accept-Encoding: identity` not a guarantee against compression in every HTTP engine?
20. Does `Content-Type: application/pdf` prove the body is a valid PDF?
21. Is `Content-Type: application/octet-stream` suitable when the operation contract requires specifically a PDF?
22. Would `startsWith("application/pdf")` accept `application/pdf-malicious`? Why is that wrong?
23. How should conflicting multiple `Content-Type` header values be handled?
24. Do 8-byte PNG signatures and `%PDF-` prove a file has no malware or active content?
25. When a PDF has valid magic bytes yet a corrupted structure, which step detects it?
26. Why must `Files.probeContentType()` not be relied upon as the sole security method?
27. How does `Content-Disposition: attachment` differ in meaning from `inline`? Does either change file write safety?
28. How does `filename*` differ from `filename` under RFC 6266? When both are valid, which takes precedence?
29. Why can `split(";")` misparse a `Content-Disposition` header?
30. If `filename` is `../../config.yml`, why is `root.resolve(filename)` dangerous?
31. Does keeping only the server basename stop Windows `CON`, Unicode bidi, or filename collisions?
32. Why should a name like `invoice.pdf.exe` not determine the stored extension before inspecting content type?
33. What risk can `Report.pdf` and `report.PDF` pose on case-insensitive filesystems?
34. Why should application-generated storage filenames and server-supplied display filenames be kept separate?
35. Does `Path.normalize().startsWith(root)` stop every symlink race in an attacker-writable directory?
36. Why are a private staging directory and `ATOMIC_MOVE` useful when a download resets mid-stream?
37. Does `ATOMIC_MOVE` guarantee the target will not be overwritten on every filesystem?
38. If staging and ready are on two separate filesystems, can rename be assumed atomic?
39. In `RestClient.exchange(...)`, why should you not return the response `InputStream` out of the callback to read later?
40. Why is `WebClient` `bodyToMono(byte[].class)` unsuitable for unknown file sizes?
41. With `WebClient` `bodyToFlux(DataBuffer.class)`, who is responsible for pooled buffers on error/cancel?
42. Why does `DataBufferUtils.takeUntilByteCount` not replace raising an error when a byte cap is exceeded?
43. How does `DataBufferUtils.write(Path)` differ from `write(OutputStream/Channel)` overloads in buffer release contract?
44. On which terminal signals does `Mono.usingWhen` clean up temp, and why is a post-crash janitor still needed?
45. Does codec `DataBufferLimitException` automatically cap disk files at 10 MiB?
46. Once an HTTP client receives `200` headers, how do you prevent the response stream from hanging forever?
47. Can raw `Content-Length` be unconditionally compared to decoded bytes after gzip?
48. Why must `206 Partial Content` never be treated as a full invoice download?
49. When resuming a download, what problem do `If-Range` and a strong validator prevent?
50. Is `ETag` by default a SHA-256 hash of the file?
51. Does a SHA-256 digest included in the response from an untrusted server prove source authenticity?
52. Why do digitally signed PDFs still need parser/scanner policies?
53. Which steps catch an HTTP 200 response of valid size that contains HTML?
54. If a download finishes while the malware scanner is unavailable, should the file transition to `READY`?
55. Why does a 10 MiB per-file cap still require a per-instance disk quota and concurrency limit?
56. Roughly how many MiB of staging can 200 concurrent 8 MiB downloads consume?
57. On a GET retry after a stream reset without a resume contract, should you use a fresh temp file or append to the old one?
58. When serving a file back to a browser, why should `Content-Type`/`Content-Length` come from the verified file?
59. Why prefer Spring `ContentDisposition.attachment().filename(...).build()` over raw header string concatenation?
60. Can `X-Content-Type-Options: nosniff` replace signature/format validation?
61. Does possessing a downloaded file ID alone authorize a user to download it?
62. Why does unit test `BoundedCopyTest` not prove `WebClient`/Netty buffer release correctness?
63. What must be verified to assert that an over-limit response leaves no `READY` file?
64. Which fields should be excluded from logs/metrics to avoid leaking credentials, PII, or exploding cardinality?

## 27. Official References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): representation metadata, `Content-Type`/`Content-Length`, status 200/206/304, ranges, HTTP methods, and validators.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache semantics and validation with ETags/conditional requests.
- [RFC 6266 — Content-Disposition in HTTP](https://www.rfc-editor.org/rfc/rfc6266): `attachment`/`inline`, `filename`/`filename*`, path traversal, unsafe extensions, and treating filenames as purely advisory.
- [RFC 5987 — Character Set and Language Encoding for HTTP Header Field Parameters](https://www.rfc-editor.org/rfc/rfc5987): encoding of extended parameters referenced by RFC 6266.
- [RFC 8187 — Indicating Character Encoding and Language for HTTP Header Field Parameters](https://www.rfc-editor.org/rfc/rfc8187): updated extended parameter syntax/charset mechanism.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URL/URI paths, queries, percent-encoding, and reserved characters.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): HTTP/1.1 message framing and chunked transfer coding.
- [JDK 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): `ofInputStream`, `ofByteArray`, `ofFile`, streaming responses, and body lifecycle.
- [JDK 21 — HttpResponse.BodySubscribers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html): contract to read or close `InputStream` to release the HTTP exchange.
- [JDK 21 — java.nio.file.Files](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html): `createTempFile`, `newOutputStream`, `move`, file safety.
- [JDK 21 — StandardCopyOption](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/StandardCopyOption.html): `ATOMIC_MOVE` and file-move semantics.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient.exchange` and response handling.
- [Spring Framework — RestClient.RequestHeadersSpec Javadoc](https://docs.spring.io/spring-framework/docs/6.2.7/javadoc-api/org/springframework/web/client/RestClient.RequestHeadersSpec.html): response lifecycle inside `exchange`.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): streaming responses, status handling, and `exchangeToMono`.
- [Spring Framework — WebClient.RequestHeadersSpec Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/reactive/function/client/WebClient.RequestHeadersSpec.html): `exchangeToMono` body release semantics.
- [Spring Framework — ContentDisposition Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ContentDisposition.html): parse/builder, `filename`/`filename*`.
- [Spring Framework — DataBufferUtils Javadoc](https://docs.spring.io/spring-framework/docs/6.1.11/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html): `write`, `release`, `takeUntilByteCount`, `join`.
- [Spring Framework — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html): pooled buffers, ownership, release, and cancellation.
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): file type/extension/signature, filename, size limits, antivirus, storage permissions; analogous principles apply when receiving files from upstream.
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): untrusted path risks and defensive techniques.
- [OWASP — Server-Side Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): disallowing arbitrary URLs/redirects, outbound origin/egress policies.
- [Apache Tika — Project Overview](https://tika.apache.org/): library for identifying file types/metadata and parsing formats; must be used with proper sandboxing and limits.

**Conclusion:** When an HTTP client downloads a file, **the three values declared by the server are never a sole source of truth**: `Content-Length` enables early rejection yet does not replace **counting actual bytes**, `Content-Type` is only a declaration that must be corroborated by **signature/format validation**, and `Content-Disposition.filename` is a **display hint**, not a writable path. A reliable pipeline bounds both encoded/decoded bytes and total resources, closes streams and releases `DataBuffer`s per lifecycle, stages into **private staging**, validates format/scans, and **atomically publishes under an application-generated storage ID**. On errors, timeouts, cancellations, or short bodies, never allow an incomplete file to appear as a successful result.
