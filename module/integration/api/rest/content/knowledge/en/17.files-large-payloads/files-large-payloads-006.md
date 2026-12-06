# Content-Disposition, Filenames, and Content-Type on Download

## 1. Three decisions in a file download response

When an API returns a file, the raw bytes are only part of the contract. The client also needs to know **what content type it is**, **whether to display it or prompt to save it**, and **what filename to suggest**. Three HTTP response headers govern these decisions:

| Header | Question it answers | Example |
| --- | --- | --- |
| `Content-Type` | Which media type do these bytes represent? | `application/pdf` |
| `Content-Disposition` | Should content be handled `inline` or as `attachment`; what suggested filename? | `attachment; filename="report.pdf"` |
| `Content-Length` | How many octets long is this response body, if known upfront? | `845321` |

Example report download API:

```http
GET /api/files/f-204/download HTTP/1.1
Host: api.example.test
Authorization: Bearer <synthetic-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="bao-cao-thang-11.pdf"; filename*=UTF-8''B%C3%A1o%20c%C3%A1o%20th%C3%A1ng%2011.pdf
Content-Length: 845321
Cache-Control: private, no-store
X-Content-Type-Options: nosniff

<845321 PDF octets>
```

`Content-Type` identifies PDF; `attachment` suggests saving; `filename` provides an ASCII fallback, while `filename*` represents **“Báo cáo tháng 11.pdf”** using UTF-8 percent-encoding. Browsers may use these headers to suggest a filename, though **the final filename and behavior rest with the client**. `<845321 PDF octets>` is a body placeholder, not literal HTTP bytes.

This lesson belongs to the **Files and Large Payloads** chapter of module **INTEGRATION_API_REST**. It ties resource/URI design, HTTP methods/statuses, data contracts, caching, authentication/authorization, error handling, and **Java/Spring** testing together in download scenarios—especially for large files or user-supplied filenames.

**Objectives:** after this lesson, learners can design RFC-compliant download headers, encode Unicode filenames accurately, block injection/path traversal, stream bytes without buffering the whole file in RAM, and test error paths, authorization, ranges, and caching.

## 2. Content-Disposition: `inline` and `attachment`

Per RFC 6266, `Content-Disposition` in an **HTTP response** advises how content should be handled:

```http
Content-Disposition: inline
```

`inline` indicates standard presentation (if supported by the media type and client). For example, images or PDFs may be rendered inside the browser.

```http
Content-Disposition: attachment
```

`attachment` advises the client to treat the payload as a downloadable file, typically triggering a save prompt or download dialog. This is **user-agent guidance**, not an absolute security boundary, and not all clients behave identically.

### 2.1. Same bytes, two experiences

```http
HTTP/1.1 200 OK
Content-Type: image/png
Content-Disposition: inline; filename="preview.png"
```

This can be suitable for vetted public illustrations. For downloadable invoices:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice-2026.pdf"
```

Do not treat `inline` and `attachment` as two different **media types**: the MIME type describes the content, whereas disposition guides presentation/saving. Setting `attachment` **does not make dangerous HTML safe**; if a user opens the downloaded file, the handling application can still be at risk.

### 2.2. Do not confuse response headers with multipart uploads

During a `multipart/form-data` upload, each **part** may carry `Content-Disposition: form-data; name="file"; filename="..."` per multipart specs. That is **untrusted input metadata** provided by the client.

On **download**, the server generates the **response** header `Content-Disposition: attachment` or `inline`. Never copy the raw multipart part header into the response; determine a valid display name and content type through your own system.

## 3. Unicode filenames: `filename` and `filename*`

### 3.1. Why are two parameters needed?

Traditional `filename` uses a **quoted-string** suited to legacy character sets/client compatibility, for instance:

```http
Content-Disposition: attachment; filename="monthly-report.pdf"
```

For accented names like `Báo cáo tháng 11.pdf`, never place raw Unicode arbitrarily inside a quoted-string expecting every browser/proxy to interpret it identically. `filename*` uses an **extended parameter** per RFC 8187 (inheriting RFC 5987 rules) with UTF-8 and percent-encoding:

```http
Content-Disposition: attachment; filename="bao-cao-thang-11.pdf"; filename*=UTF-8''B%C3%A1o%20c%C3%A1o%20th%C3%A1ng%2011.pdf
```

Meaning:

- `filename="bao-cao-thang-11.pdf"`: ASCII fallback name for older clients.
- `filename*=UTF-8''...`: internationalized name; the two single quotes after `UTF-8` separate an **empty language tag** from the encoded value.
- `B%C3%A1o`: `á` is UTF-8 encoded into bytes `C3 A1` and percent-encoded; spaces are `%20`, **not `+`**.
- When both are understood, RFC 6266 user agents should prefer `filename*`.

Placing **`filename` first and `filename*` second** lets older clients ignore the unrecognized parameter while retaining the fallback. Never emit duplicate `filename` or duplicate `filename*` parameters in the same disposition value: duplicate parameter names make the header field invalid under RFC 6266.

### 3.2. Common encoding mistakes

| Approach | Problem | Fix |
| --- | --- | --- |
| `filename="Báo cáo.pdf"` assuming every client understands UTF-8 | Unreliable across browsers/proxies | Use ASCII fallback + `filename*` |
| `filename*=UTF-8''B%C3%A1o+cao.pdf` | `+` is not valid space encoding in RFC 8187 | Use `%20` |
| `filename*=UTF-8''B%C3%A1o%2520cao.pdf` | Double-encodes `%` | Percent-encode UTF-8 bytes **once** |
| Using `URLEncoder.encode(name, UTF_8)` directly | `URLEncoder` is for HTML forms and converts spaces to `+` | Use an RFC 8187-compliant encoder |
| Using `filename*` as a browser navigation URL | Confuses display name with target URI | Filenames are not server paths |
| Copying raw names from upload requests | May contain CRLF/paths/dangerous Unicode | Normalize, filter, and store a safe display name |

### 3.3. Headers must never be storage paths

Example database metadata:

```json
{
  "fileId": "f-204",
  "storageKey": "files/7a/6d8c94e0.bin",
  "displayName": "Báo cáo tháng 11.pdf",
  "verifiedMediaType": "application/pdf",
  "sizeBytes": 845321
}
```

`storageKey` is system-generated, never derived from user names; `displayName` is merely a **download filename hint**. The client requests `/api/files/f-204/download`, the backend verifies permissions by `fileId`, and opens the linked storage object. Never construct `File("/data/uploads/" + filename)` from client-supplied names.

### 3.4. Filename sanitization rules

Treat filenames as **untrusted data** before building headers:

1. Keep the **base name** only; strip `/`, `\`, paths, CR/LF, NUL, control/bidi characters, empty names, `.`, `..`, and reserved device names where applicable.
2. Bound length by bytes/characters, and consider Unicode NFC normalization.
3. Match the **extension** against the verified media type and policy; do not trust the uploader's extension.
4. Generate an ASCII fallback free of `"`, `\`, `%`, or header delimiters.
5. Clients must still guard against overwrites/unsafe paths when saving; `filename*` is only a hint.

Examples of input names **never to use verbatim**:

```text
../../secrets/customer-list.csv
invoice.pdf.exe
report.pdf\r\nSet-Cookie: injected=1
..\\..\\windows\\system.ini
photo\u202Egpj.exe           (U+202E can reverse visual display)
```

`invoice.pdf.exe` is not header injection, yet it is **filename/extension spoofing**. Regex alone cannot eliminate all risks: determining the display name requires combining verified media types, business metadata, and file-type policies. Never put sensitive original filenames into access logs or metric labels.

## 4. Content-Type: accurately describing the bytes to download

`Content-Type` is metadata about the **representation's media type**. For downloads, this header influences how browsers/apps pick a viewer, handle content, and occasionally choose filenames/extensions.

| Actual file | Example Content-Type | Notes |
| --- | --- | --- |
| PDF | `application/pdf` | Can render inline or download |
| PNG | `image/png` | Distinct from `image/jpeg`; do not infer from name |
| ZIP | `application/zip` | May contain multiple file types; enforce extraction policies |
| UTF-8 CSV | `text/csv; charset=UTF-8` | CSV formula injection is a separate risk in spreadsheets |
| JSON export | `application/json` | Add disposition if meant to download as a file |
| Excel XLSX | `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` | Not `application/vnd.ms-excel` (legacy XLS) |
| Unverified/generic bytes | `application/octet-stream` | Generic binary; does not inherently make data safe |

CSV export example:

```http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=UTF-8
Content-Disposition: attachment; filename="orders-2026.csv"
X-Content-Type-Options: nosniff

orderId,total
ord-123,250000
```

`Content-Type` does not specify what filename to save under. Conversely, a `.csv` extension in `filename` does not turn an HTML payload into CSV.

### 4.1. Never trust upload Content-Type

During upload, a client can send `Content-Type: application/pdf` while the bytes are HTML, script, or a malicious format. The pipeline should:

1. Enforce size limits and allowed file types immediately upon upload.
2. Verify media type via **trusted sources + signature/format parsing** where appropriate, rather than relying solely on extensions or client headers.
3. Scan for malware or quarantine depending on file type/risk; block downloads until policy passes.
4. Persist **verified media type**, size, and storage identifier separately from display name.
5. On download, emit the verified media type and server disposition policy.

Magic bytes are not an absolute safety certificate either: polyglot files or malicious payloads embedded in PDF/Office files can pass simple signature checks. When distributing untrusted files, add **origin isolation, preview controls, sandboxing/scanning, and download policies**.

### 4.2. `nosniff` and executable content types

```http
X-Content-Type-Options: nosniff
```

This header instructs browsers not to guess a different media type in applicable contexts; it is especially effective at blocking scripts/styles served with wrong MIME types. However, it **does not prevent a downloaded malicious file from being opened or executed locally**, nor does it replace content validation.

For user-supplied HTML, SVG, or files with active content, consider **disallowing inline previews on the app's authenticated origin**. Use a separate file-serving domain, appropriate cookie/credential policies, `Content-Security-Policy`, and sandboxing when previewing is needed. Switching `Content-Type` to `application/octet-stream` and setting `attachment` reduces direct rendering risk, yet still **does not replace origin isolation**.

### 4.3. Avoid misusing status codes during content negotiation

- The **response** `Content-Type` states the type of returned bytes, not a request-body check.
- `415 Unsupported Media Type` applies primarily when the server **does not support the request content's media type** (typically on upload or PATCH).
- `406 Not Acceptable` may be used when no representation satisfies the client's `Accept` header and the server enforces strict negotiation.
- A download API may declare that it returns **one fixed media type** matching the stored file; do not convert a PDF into JSON just because the client sent `Accept: application/json`.

When authorization fails or a file does not exist, a Problem Details response is an **error representation**, not the file bytes. Never attach the file's filename headers or `Content-Length` to 401/403/404 responses.

## 5. Large files: streaming, length, and byte ranges

For multi-gigabyte files, holding the entire body in heap via `byte[]` or `Files.readAllBytes` spikes memory, GC pressure, and OOM risk. **Stream** from object storage or the filesystem to the response, or delegate downloads to storage with proper authorization.

```mermaid
flowchart LR
    C[Client GET file ID] --> A[API: authn + authz + metadata]
    A --> S[(Object storage)]
    S -->|Stream chunks| A
    A -->|HTTP body stream| C
```

### 5.1. `Content-Length` must match transmitted bytes

If the exact representation size being transferred is known and no mid-path transformation occurs, send:

```http
Content-Length: 845321
```

For streaming of unknown length, **never guess** `Content-Length`. HTTP/1.1 can use chunked transfer encoding; HTTP/2/3 handle framing at the protocol layer. If `Content-Encoding` compression or proxy transforms occur, the transferred byte length may differ from the original file size.

An incorrect `Content-Length` can cause truncated downloads, hanging clients, or HTTP message framing issues. Setting `Content-Length` in Spring must rely on trusted metadata verified against the stored object.

### 5.2. Byte ranges for resuming downloads

If the API supports range requests, clients can ask for:

```http
GET /api/files/f-204/download HTTP/1.1
Range: bytes=0-1023
```

With a sufficiently long file and valid range, a typical response is:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/pdf
Content-Disposition: attachment; filename="bao-cao.pdf"
Accept-Ranges: bytes
Content-Range: bytes 0-1023/845321
Content-Length: 1024

<first 1024 octets>
```

`Content-Length` on **206** is the length of **the returned slice**, not the whole file; `Content-Range` indicates the position within the complete representation. For unsatisfiable ranges, return **`416 Range Not Satisfiable`** with `Content-Range: bytes */845321` per RFC 9110.

If advertising:

```http
Accept-Ranges: bytes
```

the server must enforce ranges consistently; do not simply add the header while returning a full `200` or improperly slicing the body manually. **The `StreamingResponseBody` example in Section 7 supports full-file downloads only**, not automatic 206/416 handling. For true resumable downloads, use a range-aware resource handler or endpoint with dedicated tests.

### 5.3. Validators and safe resume

When file content at the same URI can change, use `ETag`/`Last-Modified` so clients know if the representation changed. `If-Range` lets clients accept a range only if the validator still matches; otherwise the origin can return the entire new representation rather than splicing new parts onto an old file.

For large downloads, prefer **version-immutable files** or strong ETags over actual bytes. If a client stitches two ranges from two different versions, the resulting file can be corrupted even though each 206 response was individually valid.

### 5.4. Errors after streaming has started

Once the server sends `200` headers and part of the body, storage read errors or client disconnects can still occur. Once the response **is committed**, the application cannot turn it into a complete JSON `500 ProblemDetail`. You must:

- Close the input stream, release resources, and stop reading.
- Emit metrics for `bytesSent`, stream errors, download duration, and client abort rates per logging policy.
- Design retry/resume via ranges if supported, or ask the client to re-download.
- Never treat "status 200 sent" as proof the complete file was delivered.

## 6. Securing the entire download path

### 6.1. Always authorize by file ID

Example endpoint:

```text
GET /api/files/{fileId}/download
```

On the server, perform **per-object authorization**: which tenant the user belongs to, whether they have view permission for that file, whether content inspection passed, and whether access was revoked or expired. Knowing `fileId` or guessing a storage key **does not** grant download rights.

| Risk | Defense |
| --- | --- |
| BOLA/IDOR: reading another user/tenant's file | Authorize on the file record before opening the stream |
| Path traversal from name | Never use display name as storage path; separate canonical storage key |
| CRLF response splitting | Sanitize names, use proper header builders/encoders |
| MIME spoofing, malicious content | Verified media type, scanning, isolated serving origin |
| Cache/CDN serving files to wrong user | `Cache-Control: private, no-store` or identity-aware cache policy |
| Leaked signed URLs | Short TTL, minimal scope, HTTPS, limit logs/referrers and download scope |
| Oversized / excessive concurrent downloads | Quotas, rate limits, streaming, resource caps |

`404` can be used to hide existence of unauthorized files per consistent policy; `401` when unauthenticated and `403` when authenticated without permission are standard. Never return storage paths, other users' filenames, or stack traces in error bodies.

### 6.2. Caching private data

For invoices or files containing personal data:

```http
Cache-Control: private, no-store
```

This header instructs compliant HTTP caches not to store the response; it **does not** stop the end user from saving the file on their device. If a file is public and immutable, longer caching can be designed using versioned URLs and matching policies. Verify that your CDN is not overriding origin headers or placing responses carrying `Authorization` into shared caches.

### 6.3. Cross-origin access via JavaScript

When a cross-origin frontend uses `fetch`, the browser may receive the response yet **prevent JavaScript from reading `Content-Disposition`** unless the server exposes it via CORS. Once specific origins are permitted, you can add:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Content-Disposition, Content-Length, ETag
```

CORS headers **do not grant file read permission**: the backend still verifies identity and authorization. With credentialed requests, CORS configuration must adhere to origin/credentials rules without arbitrary wildcards. Exposing `Content-Disposition` merely lets JavaScript read the metadata header from a CORS-approved response.

## 7. Java/Spring example: downloading files with StreamingResponseBody

Example using **Java 17+, Spring Boot 3, Spring MVC 6**. This code illustrates application layers and needs Spring Security, storage, and real error handling to run. It focuses on four principles: **authorize before opening the stream**, verified metadata, valid download headers, and never buffering the whole file in memory.

### 7.1. Authoritative metadata and controller

```java
package example.files.api;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.security.Principal;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

record FileMeta(
        String storageKey,
        String asciiFallback,
        String displayName,
        String verifiedContentType,
        long sizeBytes) {}

interface FileStore {
    // Check actor/tenant/read permissions and file state before returning metadata.
    FileMeta findReadable(String actor, String fileId);
    InputStream openStream(String storageKey) throws IOException;
}

@RestController
@RequestMapping("/api/files")
public class FileDownloadController {
    private final FileStore store;

    public FileDownloadController(FileStore store) {
        this.store = store;
    }

    @GetMapping("/{id}/download")
    public ResponseEntity<StreamingResponseBody> download(
            @PathVariable("id") String id, Principal principal) {

        FileMeta file = store.findReadable(principal.getName(), id);
        String disposition = DownloadFilename.header(file);

        StreamingResponseBody body = output -> {
            try (InputStream input = store.openStream(file.storageKey())) {
                input.transferTo(output);
            }
        };

        ResponseEntity.BodyBuilder response = ResponseEntity.ok()
                .contentType(MediaType.parseMediaType(
                        file.verifiedContentType()))
                .header(HttpHeaders.CONTENT_DISPOSITION, disposition)
                .header("X-Content-Type-Options", "nosniff")
                .header(HttpHeaders.CACHE_CONTROL, "private, no-store");

        // Only write length when metadata reflects the exact body size.
        if (file.sizeBytes() >= 0) {
            response.contentLength(file.sizeBytes());
        }
        return response.body(body);
    }
}

final class DownloadFilename {
    private DownloadFilename() {}

    static String header(FileMeta file) {
        String fallback = file.asciiFallback();
        String display = file.displayName();

        // Accept only controlled ASCII fallback, rejecting quotes
        // or header delimiters; real names must also pass store policy.
        if (fallback == null ||
                !fallback.matches("[A-Za-z0-9][A-Za-z0-9._-]{0,119}")) {
            throw new IllegalArgumentException("Invalid ASCII filename");
        }
        if (display == null || display.isBlank() ||
                display.codePointCount(0, display.length()) > 150 ||
                display.codePoints().anyMatch(cp ->
                        Character.isISOControl(cp) || cp == '/' ||
                        cp == '\\' || cp == 0x202E || cp == 0x202D)) {
            throw new IllegalArgumentException("Invalid display filename");
        }

        return "attachment; filename=\"" + fallback +
                "\"; filename*=UTF-8''" + percentEncodeUtf8(display);
    }

    private static String percentEncodeUtf8(String value) {
        final String hex = "0123456789ABCDEF";
        StringBuilder out = new StringBuilder();
        for (byte b : value.getBytes(StandardCharsets.UTF_8)) {
            int v = b & 0xff;
            // Unreserved ASCII set: safe for RFC 8187.
            if ((v >= 'A' && v <= 'Z') ||
                (v >= 'a' && v <= 'z') ||
                (v >= '0' && v <= '9') ||
                v == '-' || v == '.' || v == '_' || v == '~') {
                out.append((char) v);
            } else {
                out.append('%')
                   .append(hex.charAt(v >>> 4))
                   .append(hex.charAt(v & 0x0f));
            }
        }
        return out.toString();
    }
}
```

**Code scope:** `DownloadFilename.header` is a final guardrail before writing the header, **not a complete filename normalizer**. Ingestion must still handle Unicode normalization, other bidirectional control characters, special names (`.`, `..`, device names), matching extensions, and file-type policies. For apps with complex MIME/formats, you can use Spring's `ContentDisposition` builder suited to your version; **inspect the emitted header** with Unicode, fallback, and target browsers rather than assuming every builder outputs both `filename` and `filename*` as desired.

`Principal` in the controller assumes authentication is configured on the route; `findReadable` **must independently verify authorization** before returning metadata. The internal `storageKey` points solely to an authorized object, never a path assembled from `id` or `displayName`. If the object is modified or deleted between metadata lookup and opening the stream, storage needs snapshots/versioning or proper error handling to avoid emitting stale sizes/ETags.

### 7.2. Production additions needed

- Limit concurrent downloads; configure an **async executor**, timeouts, backpressure, and metrics.
- Handle authorization/file errors **before streaming**; post-commit errors cannot switch to Problem Details.
- If `Range`, `If-Range`, `ETag`, and `HEAD` are needed, use a **range-aware** endpoint and test separately.
- For object-storage-issued **signed URLs**, verify permissions, TTL, scope, and actual disposition; never leak signed URLs via logs/referrer.

## 8. Testing: HTTP contract and actual content

### 8.1. MockMvc test with accented filename

The test below uses Mockito and the controller in Section 7 to verify UTF-8 filename, ASCII fallback, MIME type, and received bytes. With `StreamingResponseBody`, MockMvc requires handling **async dispatch**:

```java
package example.files.api;

import static org.mockito.Mockito.*;
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

class FileDownloadContractTest {
    @Test
    void usesUtf8FilenameAndStreamsExactBytes() throws Exception {
        byte[] content = "sample-pdf-bytes".getBytes(StandardCharsets.UTF_8);
        FileStore store = mock(FileStore.class);
        when(store.findReadable("alice", "f-204")).thenReturn(new FileMeta(
                "object-key-1", "bao-cao-thang-11.pdf",
                "Báo cáo tháng 11.pdf", "application/pdf", content.length));
        when(store.openStream("object-key-1"))
                .thenReturn(new ByteArrayInputStream(content));

        MockMvc mvc = MockMvcBuilders
                .standaloneSetup(new FileDownloadController(store)).build();
        MvcResult pending = mvc.perform(get("/api/files/f-204/download")
                    .principal(() -> "alice"))
                .andExpect(request().asyncStarted())
                .andReturn();

        mvc.perform(asyncDispatch(pending))
                .andExpect(status().isOk())
                .andExpect(header().string(HttpHeaders.CONTENT_TYPE,
                        "application/pdf"))
                .andExpect(header().string(HttpHeaders.CONTENT_DISPOSITION,
                        containsString(
                          "filename*=UTF-8''B%C3%A1o%20c%C3%A1o%20th%C3%A1ng%2011.pdf")))
                .andExpect(header().string("X-Content-Type-Options",
                        "nosniff"))
                .andExpect(content().bytes(content));
        verify(store).findReadable("alice", "f-204");
        verify(store).openStream("object-key-1");
    }
}
```

**Limitations:** The test data is dummy bytes, not a valid PDF; this verifies the **streaming contract**, not PDF parsing. Standalone `MockMvc` also **does not prove SecurityFilterChain**, tenant permissions, object storage, CDN, or browser behavior. Those require layered integration tests.

### 8.2. Release test matrix

| Case | Assertions required |
| --- | --- |
| Valid PDF, ASCII name | `200`, `application/pdf`, `attachment` disposition, intact bytes |
| Name `Báo cáo tháng 11.pdf` | Has ASCII fallback and valid UTF-8 `filename*` with `%20`/percent bytes |
| Name with CR/LF or `../` path | Rejected or sanitized in pipeline; no injected headers or out-of-root paths |
| Unauthenticated / unauthorized client | `401`/`403`/`404` per policy; **`openStream` never called** |
| 1 GiB file | Stable streaming, heap does not grow linearly with file size |
| Storage error before/after sending body | Pre-commit error handled cleanly via HTTP; post-commit never appends error JSON onto bytes |
| Wrong metadata length or object altered mid-request | Never serves truncated or mixed-version body; error handling and metrics work |
| Range supported | Accurate `206`, `Content-Range`, `416`, `If-Range`; stitched ranges match original file |
| Cross-origin | `Content-Disposition` readable via CORS when allowed; credentials never leak |
| Private file via CDN | Bytes never shared across users/tenants; cache policy enforced |

**Most important check:** do not assert only that `Content-Disposition` contains the word `filename`; verify **actual bytes**, headers as clients receive them, accented-filename downloads in target browsers, and security failure paths. If resume is supported, compare the checksum of the range-assembled file with the full file's checksum.

## 9. Scenario exercise

An application lets users download **“Hóa đơn tháng 11.pdf”** (`application/pdf`, 2 MiB) from `GET /api/files/f-88/download`. The document belongs to a specific tenant and is stored under a server-generated object key; the frontend calls the API from an allowed origin.

**Tasks:**

1. Write the key headers for the `200` response: ASCII fallback filename, UTF-8 `filename*`, MIME type, cache policy, and MIME-sniffing protection.
2. If the uploaded name was `../Hóa đơn.pdf` or contained CRLF, identify where it must be blocked and why this name must never open a storage object.
3. The frontend cannot read `Content-Disposition` from `fetch` despite a successful response: which layer do you check?
4. A client sends `Range: bytes=0-1023`: if the API supports ranges, what status, length, and content-range must it return? If unsupported, it must not pretend to return 206.
5. State three tests proving access control, filename encoding, and accurate byte streaming.

**Hint:** `attachment; filename="hoa-don-thang-11.pdf"` with `filename*=UTF-8''H%C3%B3a%20%C4%91%C6%A1n%20th%C3%A1ng%2011.pdf`, `Content-Type: application/pdf`, `Cache-Control: private, no-store`, `X-Content-Type-Options: nosniff`. Verify authorization by `fileId` before opening the stream; sanitize filenames at ingestion and before generating headers. For CORS, configure `Access-Control-Expose-Headers: Content-Disposition` for the valid origin. A valid range response for a 2 MiB file is `206`, `Content-Length: 1024`, `Content-Range: bytes 0-1023/2097152`. Test with a Unicode-named fixture, another tenant's user, and verify every received byte/chunk.

## 10. Conclusion

In REST downloads, **`Content-Type` describes the bytes**, while **`Content-Disposition` suggests presentation/saving and the filename**. `filename*` enables RFC-compliant Unicode filenames, yet both names and input MIME types must be verified and never used as storage paths. For large files, streaming, ranges/validators, and response-commit handling determine reliability; for private files, authorization, cache policies, origin isolation, and end-to-end testing determine security.
