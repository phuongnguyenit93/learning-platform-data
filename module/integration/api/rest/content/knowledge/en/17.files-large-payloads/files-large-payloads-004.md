# Size Limits, File Types, and Content Inspection

## 1. Why do file uploads need a strict contract?

A REST API lets staff upload product images and PDF documents. A user sends a **12 MiB** file to an endpoint accepting at most **10 MiB**; another renames an executable file to **avatar.png**; another client submits a tiny ZIP that decompresses into tens of gigabytes. If the API only checks the file extension or trusts the client-declared Content-Type, the system may store dangerous content, exhaust memory, fill disks, or accidentally expose sensitive files.

The issue involves **three independent decisions**:

1. **Size:** Should these bytes be accepted, at which layer, and under what limits?
2. **File type:** Which formats does the contract permit, and is there sufficient evidence to trust that the payload is that format?
3. **Content:** Can the file be parsed, stored, and served safely according to business rules?

In the **INTEGRATION_API_REST** module, this lesson ties those decisions to resources/URIs, HTTP methods and status codes, OpenAPI contracts, authentication/authorization, error handling, and Java/Spring testing. The goal is to design a **bounded and verified ingestion path**, not merely write a controller accepting MultipartFile.

### Learning outcomes

After this lesson, you will be able to:

- Distinguish **per-file**, **total multipart request**, **HTTP body**, **decompressed size**, and **storage quota** limits.
- Select **413 Content Too Large**, **415 Unsupported Media Type**, **400 Bad Request**, **422 Unprocessable Content**, and related error codes accurately by root cause.
- Explain why **client filenames, extensions, and Content-Type are all untrustworthy**.
- Design validation steps for signatures, format structure, dimensions/entries, malware scanning, and file publication.
- Configure and implement Spring MVC examples, protect streaming/temp storage, and test boundary limits.
- Design structured error responses and safe large-file upload workflows.

## 2. Placing limits at the right layers

A request may travel through **CDN/WAF → gateway/reverse proxy → servlet container → multipart parser → application → storage**. No single layer replaces all the others.

| Limit | What is counted? | Example and purpose |
|---|---|---|
| **HTTP request body** | Bytes transferred in request content as controlled by HTTP/server layer | Block oversized total bodies before consuming bandwidth and memory |
| **Total multipart request** | All file/form parts and multipart framing overhead | Total request does not exceed **12 MiB**, even if each file is small |
| **Single file part** | Byte count of an individual uploaded file | Individual image does not exceed **10 MiB** |
| **Part format/count** | File count, form field count, part names, nested multipart | Block thousands of empty files or oversized fields |
| **Post-decompression/decoding** | Data after processing (pixels, ZIP entries, XML, PDF...) | Block decompression bombs and parser exhaustion |
| **Account/tenant quota** | Total stored bytes or object count | Prevent one party from exhausting shared allocated resources |
| **Time/rate** | Upload duration, read rate, concurrent requests | Prevent holding connections indefinitely or filling temp disk |

**Example:** a 9 MiB file may exceed an 8 MiB image policy while remaining under a 12 MiB total multipart cap. A 1 MiB ZIP file may exceed a 100 MiB decompressed data limit. Both conditions must be checked independently.

### 2.1. MiB differs from MB, and multipart has overhead

**1 MiB = 1,048,576 bytes**; **10 MiB = 10,485,760 bytes**. In Spring Boot configuration, the **MB** unit in DataSize is interpreted in powers of 1024; however, in client-facing documentation, publish **limits in bytes** so they do not depend on how other SDKs or gateways interpret MB.

If each file is capped at **10 MiB** and the total request limit is also set to **10 MiB**, a file right at the threshold may be rejected due to **boundaries, field names, MIME headers, and multipart metadata**. Give the total request limit intentional headroom, without opening it too wide.

### 2.2. Content-Length is an early hint, not the sole proof

A request may lack a known length upfront or use streaming transfer. When present, **Content-Length** enables early rejection, yet applications/proxies must still **count actual received bytes**, including data read from an InputStream. For compressed content, track decompressed size separately.

**Never** read the entire body into byte[] before checking, because memory exhaustion can occur before limit checks even run.

## 3. HTTP semantics: how to respond when a file is rejected?

Assume **POST /documents** accepts multipart/form-data and the **file** part permits only PNG or PDF, up to 10 MiB.

| Scenario | Typically appropriate code | Why |
|---|---|---|
| Request content exceeds server-accepted size | **413 Content Too Large** | Byte limit on request content; formerly Payload Too Large |
| Request Content-Type is not among endpoint's supported media types | **415 Unsupported Media Type** | E.g., sending application/xml to an endpoint accepting only multipart/form-data |
| File part declares a media type unsupported by the API | **415** per published upload contract | Submitted content type is not allowed |
| Multipart missing boundary, malformed syntax, or missing required part | **400 Bad Request** | Request cannot be properly parsed |
| Accepted media type, but content fails file structure/rules | **422 Unprocessable Content** or **400** per contract | Protocol syntax valid, but file fails inspection |
| Unsafe content scan / policy rejection | **422**, **403**, or clearly defined domain code | Do not default to treating this as a size error |
| Too many uploads within a time window | **429 Too Many Requests** | Rate limiting; may include Retry-After |
| Oversized headers (not body) | **431 Request Header Fields Too Large** where supported | Do not confuse with 413 |
| Tenant out of total storage quota | **403/409/422** per product rules | Business quota differs from oversized request body |
| Server lacks storage capacity to fulfill request | **507 Insufficient Storage** where appropriate, or other 5xx | Storage capacity failure, distinct from proactive upload limits |

**Intentional distinction:** 415 describes an unsupported **request content media type**. When an endpoint accepts multipart and a file part contains a disallowed type, using 415 is a reasonable convention if explicitly stated in the contract. For **Content-Type declared as image/png whose bytes do not form a valid PNG**, 422/400 for content validation failure is clearer; no single code is mandated across all malware filters.

Oversized file example:

~~~http
POST /documents HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=boundary123
Content-Length: 15728640

... multipart content ...
~~~

~~~http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/file-too-large",
  "title": "Content Too Large",
  "status": 413,
  "detail": "File exceeds the 10 MiB limit.",
  "code": "FILE_TOO_LARGE",
  "maxFileBytes": 10485760
}
~~~

This is **Problem Details** per RFC 9457. **code** and **maxFileBytes** are API-defined extension members. A gateway may reject the request before Spring Controller runs, or even close the connection before reading the full body; therefore **never guarantee every 413 includes a JSON body**. Clients must handle both status codes and network interruptions.

**Retry-After** on 413 is only useful when the limit is temporary. With a fixed 10 MiB limit, waiting and re-sending 15 MiB solves nothing.

## 4. File types: never trust client-supplied attributes

A file upload may contain:

~~~http
Content-Disposition: form-data; name="file"; filename="avatar.png"
Content-Type: image/png
~~~

Three signals to evaluate:

| Data | Controlled by | Enough to trust the file is PNG? |
|---|---|---|
| **filename / .png extension** | Client | **No**: trivially renamed |
| **Part Content-Type: image/png** | Client | **No**: can be spoofed |
| **Magic bytes / signature** | File content | Filters out many fakes, **not enough** to prove the whole file is safe |
| **Format-specific parser/decoder** | Server | Catches malformed structure, must cap resources and keep libraries updated |
| **Malware scan, policy checks** | Content control system | Reduces risk, does not guarantee 100% detection |

For instance, a PNG signature starts with the 8 bytes **89 50 4E 47 0D 0A 1A 0A**. A file containing those initial 8 bytes followed by garbage or an appended payload **is not automatically a valid PNG image**.

### 4.1. Allowlists are better than denylists

For an avatar endpoint, allow **image/png** and **image/jpeg** with individual limits instead of blocking a list of extensions like .exe, .bat, .sh. Blocklists of forbidden formats can never cover all executable content, *polyglot* files, or encoding variants.

For each permitted type, define **media type, signature, validator, specific limits, and serving behavior on download**. If only PNG is needed, do not allow PDF, SVG, or HTML merely "for client convenience."

### 4.2. Special cases: PDF, SVG, ZIP, and images

- **PDF:** the %PDF- signature is only step one; documents can contain malformed structures, actions, attachments, or dangerous content. Requires a suitable parser, handling policies, and scanning.
- **SVG:** XML capable of holding active content and links; never treat it as equivalent to a safe raster image when served inline.
- **ZIP:** limit entry count, total decompressed size, compression ratio, nesting depth, and entry paths; block **zip slip** (directory-escaping paths).
- **Raster images:** limit width/height and total pixels **before allocating the decoded bitmap**; a small compressed file can decode into a massive bitmap.

**Never execute or render uploaded content inside a high-privilege API process.** Use updated libraries, sandboxing/isolation when running parsers or complex scanners, timeouts, and CPU/memory limits.

## 5. Step-by-step secure upload pipeline

~~~mermaid
flowchart TD
    C[Client POST multipart] --> G[Gateway: body/rate/timeout limit]
    G --> A[Auth and quota per principal/tenant]
    A --> P[Parser: part count and individual files]
    P --> S[Isolated staging, server-generated name]
    S --> V[Verify signature and safe structure]
    V --> M[Scan and content policy check]
    M --> D{Passed?}
    D -->|Yes| PUB[Publish object + metadata within permission scope]
    D -->|No| DEL[Quarantine / delete staging, return appropriate error]
    PUB --> OK[201 Created or other contract result]
~~~

**Order matters:** never create a public download URL pointing to the file right as the first bytes arrive. Hold files in a **non-public staging store** until mandatory checks finish. For async scans, the initial state is **PENDING_SCAN** and transitions to **READY** only after verification; never report "safe" before the scanner completes.

### 5.1. Pre-publication conditions

The system must **authenticate/authorize**, check quota and size, write the file to **private staging with a server-generated name**, verify type/structure/scan per policy, and only then publish the READY resource. Whenever any step fails, clean up temporary files, avoid leaking quota permanently, and avoid exposing internal details. **Signatures do not replace decoders or malware scans.**

### 5.2. Serving downloads is also part of verification

Once stored, the download endpoint should:

- Verify permissions by owner/tenant/resource; never assume a public bucket or URL.
- Send a **server-determined Content-Type**, never echoing raw client-declared values.
- Use **Content-Disposition: attachment** for document types that should not render inline; if a filename is needed, encode/sanitize per standards.
- Consider **X-Content-Type-Options: nosniff** in appropriate browser contexts.
- Never allow user-supplied SVG, HTML, or scripts to execute under an origin holding application cookies/credentials without sandbox/isolated-origin design.
- Attach expiration, least privilege, and revocation mechanisms to signed direct-download URLs as required.

**Renaming a file does not make its content safe.** What matters are the true format, privilege level, serving headers, and provenance of the bytes being served.

## 6. Java/Spring Boot configuration and its boundaries

For **Spring Boot 3, Spring MVC/Servlet stack**, multipart configuration:

~~~yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 12MB
      file-size-threshold: 0B
~~~

- **max-file-size:** per-file multipart limit enforced by the multipart resolver.
- **max-request-size:** total multipart request size (including form fields and overhead).
- **file-size-threshold:** threshold before spooling to disk in the Servlet multipart mechanism; this does not mean unlimited temp disk or zero RAM usage.

You must also bound **temp storage path/capacity, part count, timeouts, connection concurrency, and upload rates** at supporting layers. Temp files created by the container/multipart resolver have their own lifecycle; do not confuse them with longer-lived application staging.

**Note:** these properties do not apply global limits to **raw application/octet-stream, JSON, XML**, or direct-to-object-storage uploads. Those paths require gateway/container policies and bounded stream-reading logic.

### 6.1. Gateway limits must align with the contract

If OpenAPI allows **10 MiB/file** and **12 MiB/request** while the reverse proxy blocks all request bodies at **8 MiB**, users cannot fulfill the contract. Measure across **Internet → proxy → API**, verify how each tier counts bytes, and size the multipart total to leave room for metadata.

If the application serves multiple file types with varying caps, Spring configuration can set the **overall ceiling** while the application checks **per-type caps**. For instance, allow up to 10 MiB for images but only 2 MiB for CSV; avoid raising limits across every endpoint just to accommodate one special flow.

## 7. Spring MVC example: accepting only PNG under 10 MiB

To focus on core principles, this example supports only **a single file part of media type image/png**. Checking the **8-byte PNG signature** is implemented in the controller; verifying **image structure, pixel limits, content scanning, and publishing** belongs to the staging service described below.

~~~java
import java.io.BufferedInputStream;
import java.io.IOException;
import java.net.URI;
import java.security.Principal;
import java.util.Arrays;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

record UploadedDocument(String id, String state) {}
record StoredDocument(String id) {}

@RestController
@RequestMapping("/documents")
class PngUploadController {
    private static final long MAX_BYTES = 10L * 1024 * 1024;
    private static final byte[] PNG_SIGNATURE = {
        (byte) 0x89, 0x50, 0x4E, 0x47,
        0x0D, 0x0A, 0x1A, 0x0A
    };

    private final DocumentStagingService staging;

    PngUploadController(DocumentStagingService staging) {
        this.staging = staging;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<UploadedDocument> upload(
            @RequestPart("file") MultipartFile file,
            Principal caller) throws IOException {

        // Security filter must authenticate caller and control
        // upload rights. Service also enforces permissions/tenant.
        if (caller == null) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }
        if (file.isEmpty()) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "File is empty");
        }
        if (file.getSize() > MAX_BYTES) {
            throw new ResponseStatusException(
                HttpStatus.valueOf(413), "File too large");
        }
        if (!MediaType.IMAGE_PNG_VALUE.equalsIgnoreCase(
                file.getContentType())) {
            throw new ResponseStatusException(
                HttpStatus.UNSUPPORTED_MEDIA_TYPE,
                "Only image/png is supported");
        }

        try (BufferedInputStream stream =
                 new BufferedInputStream(file.getInputStream())) {
            stream.mark(PNG_SIGNATURE.length);
            byte[] prefix = stream.readNBytes(PNG_SIGNATURE.length);
            stream.reset();

            if (!Arrays.equals(prefix, PNG_SIGNATURE)) {
                throw new ResponseStatusException(
                    HttpStatus.UNPROCESSABLE_ENTITY,
                    "Invalid PNG content");
            }

            // Service must:
            // 1) read/count bytes against actual limit;
            // 2) write to private staging with random name;
            // 3) validate PNG dimensions/structure + scan;
            // 4) publish only on pass, clean up on error;
            // 5) verify permissions/tenant from trusted caller.
            StoredDocument stored =
                staging.verifyAndPublishPng(stream, MAX_BYTES, caller);

            return ResponseEntity
                .created(URI.create("/documents/" + stored.id()))
                .cacheControl(CacheControl.noStore())
                .body(new UploadedDocument(stored.id(), "READY"));
        }
    }
}

// DocumentStagingService is an UNIMPLEMENTED abstraction.
// Do not use this snippet as a complete secure pipeline.
~~~

**Meaning of status:** the example API returns **201 Created** only after the file is validated, content-checked, and published as READY. If scanning runs after POST responds, the API can design **202 Accepted with a monitor resource** or a pending-review upload resource with a clear contract; **never return 201 READY before checks finish**.

### 7.1. Count bytes while writing staging, don't just trust getSize()

A simple helper for bounded stream copying:

~~~java
static long copyAtMost(
        java.io.InputStream in,
        java.io.OutputStream out,
        long maxBytes) throws IOException {

    long count = 0;
    byte[] buffer = new byte[8192];
    int read;

    while ((read = in.read(buffer)) != -1) {
        if (read > maxBytes - count) {
            throw new ResponseStatusException(
                HttpStatus.valueOf(413), "File too large");
        }
        out.write(buffer, 0, read);
        count += read;
    }
    return count;
}
~~~

In a real service, use this method when writing to a **narrowly scoped staging file**, using **finally/try-with-resources to delete staging if any step fails**; publish only after the decoder/scanner verifies and permissions/metadata are recorded. Never assume matching a signature or copying under 10 MiB makes a file safe.

**Never call file.getBytes()** on large files unless you want the entire payload loaded into RAM; and never use **file.getOriginalFilename()** directly as a path. If storing a display name, bound its length, strip control characters, and normalize per policy; object keys must be server-generated.

## 8. Standardizing upload errors as Problem Details

Spring MVC may throw **MaxUploadSizeExceededException** when the multipart resolver receives data exceeding limits. In Spring Framework 6+, you can use **ProblemDetail**:

~~~java
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.multipart.MaxUploadSizeExceededException;

@RestControllerAdvice
class UploadErrorHandler {

    @ExceptionHandler(MaxUploadSizeExceededException.class)
    ResponseEntity<ProblemDetail> tooLarge(
            MaxUploadSizeExceededException ignored) {

        ProblemDetail problem = ProblemDetail.forStatus(413);
        problem.setTitle("Content Too Large");
        problem.setDetail("Multipart request limit exceeded.");
        problem.setProperty("code", "UPLOAD_TOO_LARGE");

        return ResponseEntity.status(413)
            .contentType(MediaType.parseMediaType(
                "application/problem+json"))
            .body(problem);
    }
}
~~~

This handler **only applies when the error reaches Spring MVC's handling layer**. Requests blocked earlier by a gateway, reverse proxy, or servlet connector bypass controllers/advice. For **ResponseStatusException** in the example, if all 400/413/415/422 errors must conform to **your product's exact Problem Details schema**, configure Spring ErrorResponse/ProblemDetail or add explicit mappings and verify with live tests instead of assuming every stack returns identical JSON.

Error messages should guide clients to **reduce size or choose a valid format**, without leaking staging paths, bucket names, scanner vendors, or stack traces. You can emit **X-Correlation-ID** for operations lookup. Never log whole files, tokens, or sensitive content to diagnose upload failures.

## 9. When files are very large: verified upload sessions

For videos or large files, you do not need to raise body limits on every REST endpoint. A sound flow: **POST /upload-sessions** verifies permissions/quotas and issues an expiring session; the client uploads parts or uses a narrowly scoped signed URL into **private staging**; **POST /upload-sessions/{id}/complete** verifies actual bytes, checksum, structure, scan, and permissions before publishing a READY document.

**A signed URL grants only byte-transfer capability**, not proof that the file is clean or belongs to the right tenant. Never fully trust client-declared size or Content-Type, or assume every object-storage ETag is a SHA-256. Concurrent finalizations must be handled atomically; failed/expired staging must be cleaned up. If scanning has not completed, the resource remains **PENDING_SCAN**, never READY.

## 10. Content security, permissions, and serving

| Risk | Required control |
|---|---|
| **Path traversal / overwrite** via filename | Server-generated storage keys; never use client names as paths |
| **Spoofed MIME, polyglots, active content** | Allowlist, signature + parser, handle active file types on isolated origins |
| **Zip/image bombs, parser vulnerabilities** | Bound expanded bytes, entry/pixel counts, CPU/memory/time; update libraries |
| **Quarantine bypass** | Private objects until verified; if scan fails, keep isolated |
| **Cross-tenant leaks** | Authentication/authorization on upload, finalize, and download; per-tenant quotas |
| **Upload floods** | Rate/concurrency limits, timeouts, temp disk caps, and cleanup |

On download, use **server-verified Content-Type**, **Content-Disposition: attachment** when inline browser rendering is unwanted, and consider **X-Content-Type-Options: nosniff**. Never record tokens, file contents, or internal paths in errors/logs. **Scanning does not guarantee 100% detection**: publish only when all mandatory steps pass, and fail closed on scanner errors per policy.

## 11. OpenAPI: publishing limits and errors before clients upload

For clients, limits belong in an **explicit contract**, not hidden solely in server config. OpenAPI 3.0.3 illustrating an endpoint **accepting only PNG**:

~~~yaml
openapi: 3.0.3
info:
  title: Documents API
  version: 1.0.0
paths:
  /documents:
    post:
      summary: Upload a PNG file
      description: >
        Accepts only a file part of type image/png; max 10 MiB
        (10485760 bytes) per file, 12 MiB total multipart.
        Returns 201 only after the file is vetted and published READY.
      requestBody:
        required: true
        content:
          multipart/form-data:
            schema:
              type: object
              required: [file]
              properties:
                file:
                  type: string
                  format: binary
            encoding:
              file:
                contentType: image/png
      responses:
        "201":
          description: File approved and resource created
          headers:
            Location:
              description: URI of the new document
              schema: {type: string, format: uri-reference}
          content:
            application/json:
              schema:
                type: object
                required: [id, state]
                properties:
                  id: {type: string}
                  state: {type: string, enum: [READY]}
        "400":
          description: Malformed multipart or missing file
        "401":
          description: Unauthenticated
        "403":
          description: Forbidden to upload
        "413":
          description: File or total multipart too large
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "415":
          description: Unsupported media type
        "422":
          description: Invalid file content
        "429":
          description: Rate/concurrency limit exceeded
components:
  schemas:
    ApiProblem:
      type: object
      required: [type, title, status]
      properties:
        type: {type: string}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        code: {type: string}
        maxFileBytes: {type: integer, format: int64}
~~~

In production, add **security schemes**, Problem Details schemas for 415/422, quota conditions, and multi-file upload rules. OpenAPI **does not enforce** multipart limits at the gateway/Spring; verify configuration across the real request path.

## 12. Testing HTTP, content, and post-failure cleanup

| Case | Outcome to confirm |
|---|---|
| Valid PNG, exactly at 10 MiB threshold | Succeeds per contract, exact bytes saved, READY only after validation |
| File **10 MiB + 1 byte** or multipart over 12 MiB | **413**, no orphaned staging files |
| Wrong request/part Content-Type | **415** matching contract |
| image/png with fake data, or valid PNG signature with corrupt structure | **422/400** per contract; not published |
| Missing boundary/part, empty file | **400** per API |
| ZIP bomb / massive pixel-count image | Blocked without OOM or full disk |
| Scanner error, traversal filename, or concurrent uploads | Quarantined/cleaned up, no overwrites, no leaked content |
| Caller from another tenant uploads/downloads | **401/403/404** per policy, no data leak |

MockMvc example checking **MIME declared as PNG but bytes are not PNG** (assuming test configures MockMvc, Spring Security Test, and fixtures):

~~~java
@Test
void rejectsFakePng() throws Exception {
    MockMultipartFile fake = new MockMultipartFile(
        "file", "avatar.png", "image/png",
        "not a PNG".getBytes(StandardCharsets.UTF_8));

    mockMvc.perform(multipart("/documents")
            .file(fake).with(user("alice")).with(csrf()))
        .andExpect(status().is(422));
}
~~~

Test classes/helpers must be imported per project; **MockMvc may bypass gateway/container multipart limits**. Supplement with real-HTTP integration tests for **10 MiB − 1 / exact limit / +1 byte**, total multipart size, and streaming requests with unknown length. Use real parsers/scanners in format tests (never mock a "clean" result for fake files). After any error, assert **no public object exists**, temp files are removed, and quotas remain accurate; try GET as another user to verify authorization. A 413 blocked by a proxy may not carry a JSON body.

## 13. Practical exercise: order attachments

Design **POST /orders/{orderId}/attachments** accepting one PNG up to **8 MiB** or PDF up to **20 MiB**; total multipart up to **22 MiB**. Only users authorized on the order may upload/download; files must pass scanning before becoming downloadable.

**Requirements:** (1) propose gateway/Spring limits and per-format limits; (2) classify HTTP statuses for oversized files, disallowed media types, spoofed PDFs, and missing permissions; (3) outline the staging → validate → scan → READY pipeline; (4) write four boundary and security tests.

**Hint:** 22 MiB total request leaves room for multipart overhead; Spring's general file limit accommodates 20 MiB while the application enforces 8 MiB for PNG. Too many bytes → **413**; unsupported type → **415**; validly declared PDF with corrupt content → **422/400** per contract; unauthorized → **403/404** per policy. Unscanned files are **not READY**; check actual bytes and permissions before publishing. Test +1 byte boundary, fake PDF, unavailable scanner, and cross-tenant access.

## 14. Checklist and references

- [ ] Limits for **file, total multipart, decoded content, part count, and quota** have clear byte values enforced across gateway/Spring.
- [ ] **Client Content-Type/filename are never trusted**; apply allowlists, signatures, parsers, and scanners proportional to risk.
- [ ] **Bounded streaming**, CPU/memory/temp-disk caps, error cleanup, and private staging prior to READY are in place.
- [ ] Server-generated object keys, authorization at **upload/finalize/download**, zero cross-tenant data leaks.
- [ ] Responses **413/415/400/422/401/403/429** and Problem Details are tested at the actual enforcement layer.
- [ ] Upload sessions/signed URLs enforce scope, expiry, post-upload content checks, and race-safe finalization.
- [ ] OpenAPI matches runtime; tests cover byte boundaries, fake MIME, malformed formats, scan failures, and cross-tenant checks.

References: [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110); [RFC 7578 — multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578); [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457); [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html); [Spring Boot Multipart](https://docs.spring.io/spring-boot/reference/web/servlet.html#web.servlet.spring-mvc.multipart).

**Remember:** Byte limits protect resources; type and content inspection protect the processing pipeline; authorization and isolated staging protect data. An upload is **ready for use only after passing all mandatory conditions**.
