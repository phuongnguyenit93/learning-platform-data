# If-Range and Preventing Splicing Parts Across Versions

## 1. The problem: resuming a file that changed

A client is downloading an 800 MB video from a REST API. After receiving the first 200 MB, the connection drops. To save bandwidth, the client requests the rest starting at byte 200 MB using **Range**. Meanwhile, during the disconnect, the owner replaced the file with a new build at the **same URL**.

If the client simply appends the new bytes onto the old 200 MB, the result may combine **the beginning of version A + the end of version B**. The file can be corrupted, fail checksum checks, or worse: remain structurally readable while containing data matching no valid version at all.

**If-Range** lets the client say: *"Send only the byte slice I requested if the representation is still the version I was downloading. Otherwise, send the full new representation so I can start over."*

This lesson belongs to the **Files and Large Payloads** chapter of module **INTEGRATION_API_REST**. In REST API practice covering resources, URIs, methods, HTTP status codes, caching, OpenAPI contracts, authentication, authorization, and Java/Spring testing, If-Range is the specific piece enabling **version-safe download resuming**. The focus here is HTTP conditional semantics for **byte-range downloads**, not chunked upload architectures.

After this lesson, you will be able to:

- Distinguish **Range**, **Content-Range**, **If-Range**, and **ETag/Last-Modified** validators.
- Explain why **matching If-Range → may return 206**, while **mismatch → returns full 200**, rather than 412.
- Require sufficiently strong validators to prevent splicing bytes across versions.
- Build downloaders that verify status/headers/validators before appending data.
- Recognize risks involving content coding, CDNs, concurrency, security, and range limits.
- Implement HTTP examples, Spring MVC endpoints, integration tests, and scenario exercises.

## 2. Concepts to distinguish

| Component | Example | Role |
| --- | --- | --- |
| **Range** (request) | **Range: bytes=1000-1999** | Client requests one or more spans of the representation. |
| **Content-Range** (response) | **Content-Range: bytes 1000-1999/5000** | Server confirms the returned byte span and total representation length. |
| **Accept-Ranges** (response) | **Accept-Ranges: bytes** | Server advertises byte-range support; does not inherently bind versions. |
| **ETag** (response) | **ETag: "sha256-abcd..."** | Representation validator; needs a strong validator for safe resume. |
| **Last-Modified** (response) | **Last-Modified: Wed, 18 Nov 2026 10:00:00 GMT** | Modification timestamp as HTTP-date; sometimes used as validator with precision limits. |
| **If-Range** (request) | **If-Range: "sha256-abcd..."** | Range-specific condition: resume partially only if validator still matches. |
| **206 Partial Content** | HTTP response with byte slice | Range fulfilled; body is the requested slice, not the whole file. |
| **200 OK** | HTTP response with full representation | Server returns full version; client **must never append** onto partial data. |
| **416 Range Not Satisfiable** | **Content-Range: bytes */5000** | Requested ranges cannot be satisfied on the current representation. |

Range applies to an **HTTP representation**, including video/images if supported by the server. Offsets start at **0**, both bounds inclusive: **bytes=1000-1999** is 1,000 bytes; **bytes=1000-** fetches from 1000 to the end; **bytes=-1000** fetches the final 1,000 bytes.

## 3. How a valid resume works

### 3.1. Initial step: fetch full file or metadata

Assume resource **/files/f-42/content** is 10 bytes long, containing **0123456789**, with strong validator **"file-v1"**:

~~~http
GET /files/f-42/content HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept-Encoding: identity

HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 10
Accept-Ranges: bytes
ETag: "file-v1"
Cache-Control: private, no-store

0123456789
~~~

Suppose the client only saved **01234** (5 bytes). It keeps the **strong ETag "file-v1"**; production must generate ETags matching the actual representation.

### 3.2. Next step: send Range with If-Range

~~~http
GET /files/f-42/content HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept-Encoding: identity
Range: bytes=5-
If-Range: "file-v1"
~~~

If the resource is **still the old representation**, the server serves the remainder:

~~~http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 5-9/10
Content-Length: 5
Accept-Ranges: bytes
ETag: "file-v1"

56789
~~~

The client **appends 56789** only after verifying 206, start=5, total=10, and matching validator/representation. The final file is **0123456789**.

### 3.3. If the server published a new version

Suppose the new representation contains **abcdefghij** with strong ETag **"file-v2"**. The client still tries:

~~~http
GET /files/f-42/content HTTP/1.1
Range: bytes=5-
If-Range: "file-v1"
Accept-Encoding: identity
~~~

Because the validator does not match, the server **ignores Range** and returns the entire new representation:

~~~http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 10
ETag: "file-v2"

abcdefghij
~~~

**200 after a Range request is the full representation, not the missing tail.** The client must **replace its temp file**, never appending to produce **01234abcdefghij**. If-Range prevents version splicing, though **it does not guarantee the server will always respond with 206**.

## 4. If-Range semantics: which comparison, which status?

Per **RFC 9110 – HTTP Semantics**, **If-Range** pairs with **Range** on GET. Its value is **a single entity-tag or a single HTTP-date**, not a list of entity tags like some other conditional headers.

### 4.1. If-Range with ETag

~~~http
Range: bytes=1048576-
If-Range: "sha256-strong-v3"
~~~

The origin server evaluates the validator using **strong comparison**. If the current validator is strong and **matches**, the server may process Range; if it **does not match**, the server must ignore Range and process the request as an unconditional non-range GET (typically **200** with the full representation).

**Clients must never construct If-Range with a weak ETag**, such as:

~~~http
If-Range: W/"file-v3"
~~~

A weak ETag conveys weak equivalence and **cannot prove the representation bytes are identical**. Servers must never treat a weak tag as a strong match allowing byte splicing.

### 4.2. If-Range with HTTP-date

~~~http
Range: bytes=1048576-
If-Range: Wed, 18 Nov 2026 10:00:00 GMT
~~~

HTTP allows an HTTP-date when the client **lacks an entity-tag** and Last-Modified is strong enough to act as a validator. However, timestamp resolution is typically **one second**: multiple updates within the same second leave Last-Modified unchanged despite different bytes. For rapidly overwritten files, a **reliable strong ETag is preferred**.

Never perform "approximate" date comparisons. Whenever a strong date match per HTTP rules cannot be verified, **return the full representation** rather than letting the client append bytes.

### 4.3. Do not confuse If-Range with If-Match

| Condition | Purpose | On mismatch |
| --- | --- | --- |
| **If-Range** with **Range** | Resume a **partial GET** only if the representation has not changed. | **Ignore Range**, normally **full 200**, **not 412**. |
| **If-Match** on PATCH/PUT | Execute mutation only if strong validator matches. | **412 Precondition Failed** when evaluated false. |
| **If-None-Match** on GET | Send representation only if client cache lacks a valid copy. | **304 Not Modified** when validator matches and GET conditions hold. |
| **If-None-Match: \*** on create-only PUT | Create only if no current representation exists. | **412** when condition fails. |

**If-Range is not "another If-Match returning 412."** It is uniquely helpful because the 200 response itself provides the recovery path: re-downloading the whole file when data changes.

**Scope:** If-Range has no effect without Range; servers may ignore Range and return 200. HTTP evaluates normal preconditions before Range; never bypass authentication/authorization. Range is for GET, not HEAD for resuming. Accept-Ranges only advertises support and does not replace checking the actual response status.

## 5. Content-Range and handling 206, 200, 416

### 5.1. 206 Partial Content

~~~http
HTTP/1.1 206 Partial Content
Content-Range: bytes 1000-1999/5000
Content-Length: 1000
ETag: "v3"
Content-Type: application/octet-stream
~~~

This is a **single contiguous range** response. The client must check:

1. Unit is **bytes** and syntax is **start-end/total**.
2. **start** matches expected offset; **end >= start** and less than total.
3. Actual bytes received equal **end - start + 1**.
4. Representation and validator match the version being assembled.
5. Content coding/media type are compatible with already stored parts.

Never assume "HTTP 206 equals success" and blindly append. A buggy server or proxy could emit a mismatched Content-Range, or the stream could drop mid-transfer.

### 5.2. 200 OK after a Range request

**200** means a full representation response as from a regular GET. For a resuming downloader, this signals **do not append**:

~~~text
IF response.status == 200:
    truncate_or_replace_temporary_file()
    write_full_response_from_offset_zero()
    remember_new_validator()
~~~

Publish the file only after full data verification. If the 200 body also drops mid-way, save the new partial data alongside the new validator for the next resume attempt.

### 5.3. 416 Range Not Satisfiable

If the current file is 5,000 bytes long and the client requests:

~~~http
Range: bytes=6000-
~~~

the server may return:

~~~http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */5000
~~~

**bytes */5000** announces the current length of a representation. It does not guarantee the client already finished downloading. If the client has 6,000 bytes in its temp file, local state is clearly inconsistent; recheck the validator/length and usually **restart**.

If the client already holds the exact byte count and a valid hash, completion may be confirmed per policy. Yet **416 is not a success response for fetching the next slice**, and must never trigger appending or assuming partial local bytes are correct.

**Multi-range** (e.g., **Range: bytes=0-99,200-299**) can return **206 multipart/byteranges**, with each part carrying its own Content-Range. Clients lacking multipart support should avoid sending multi-range requests and must never stitch parts as one contiguous slice.

## 6. Dangerous scenario: multiple parallel requests

A download manager may split a 100 MB file into four spans and fetch them concurrently. This boosts speed but introduces a race if the file changes between requests.

~~~text
T0: GET/HEAD retrieves strong ETag A, total = 100 MB
T1: Worker 1 GET bytes=0-24MB     -> 206, ETag A
T2: Server publishes version B at the same URI
T3: Worker 2 GET bytes=25-49MB    -> Without If-Range: 206 from B
T4: Stitch A + B                  -> CORRUPT FILE
~~~

On **every segmented request**, include the same strong validator A:

~~~http
GET /files/f-42/content HTTP/1.1
Range: bytes=26214400-52428799
If-Range: "strong-A"
~~~

If the server has already switched to B, it returns **full 200 of B** instead of serving a slice of B while the client assumes A still holds. The client must **discard the partial download set for A**, never writing the 200 response at offset 25 MB.

### 6.1. Parallel downloader rules

- Pin **one target version** before downloading; store its strong ETag and total length.
- Every segment request carries **If-Range with that ETag** and an exact Range.
- On 206, check **Content-Range** has no overlaps/gaps and matches the validator. Write bytes only at the exact offset in the temp file bound to that version.
- If any request returns **200** because the version changed, **invalidate the entire download session for A**, cancel remaining segments, and start fetching B.
- On 416, timeouts, mismatched ranges, weak/missing validators, or changed encoding: halt stitching, verify state, and recover per policy; never "patch" mismatched data.
- At the end, verify total length, gapless coverage, and **full-file checksum from a trusted source** if available; then **atomically rename the temp file to the final path** on an appropriate filesystem.

**A strong ETag is a validator, not a content-authenticity signature.** To guard against corruption, obtain a trusted SHA-256/digest from controlled metadata or a verified manifest, especially across multiple hops/caches.

### 6.2. Version-immutable URIs

Whenever possible, use **/files/f-42/versions/v17/content** for immutable snapshots. Resuming is easier because the URI pins a snapshot, though Range/integrity, TTLs, and access revocation checks are still required.

## 7. Representation and Content-Encoding: which bytes are counted?

**Byte ranges apply to the selected representation**, including content codings like **gzip**. Offsets then measure **compressed bytes**, not the original uncompressed file bytes.

Dangerous example:

~~~text
Request 1: Accept-Encoding: gzip     -> stores 1 MB of compressed bytes
Request 2: Accept-Encoding: identity -> fetches uncompressed bytes
Stitch both parts                    -> inconsistent data
~~~

To simplify resuming, clients can request the **identity representation**:

~~~http
Accept-Encoding: identity
~~~

Still inspect **Content-Encoding**, ETag, and total bytes downstream of proxies/CDNs. **Never assign the same strong ETag to representations with different bytes**, such as gzip and identity. If supporting multiple codings, configure **Vary/cache keys** and per-variant validators. For already-compressed formats like ZIP/MP4, identity is usually best for resuming.

## 8. Java/Spring MVC: handling If-Range with a single range

This **Spring Boot 3 / Spring Framework 6** sample uses byte[] to test HTTP behavior cleanly on **small files**. For large files, stream from a seekable **immutable snapshot** rather than reading into RAM.

### 8.1. Service returning a consistent snapshot

~~~java
import java.util.UUID;

// Bytes and strong ETag must belong to ONE immutable version.
record BlobSnapshot(byte[] bytes, String strongEtag) {}

interface BlobService {
    BlobSnapshot loadAuthorizedSnapshot(String actor, UUID id);
}
~~~

The service must **authorize first** and ensure byte[] is never mutated; a record does not make arrays immutable. ETag and content must belong to the **exact same object/version**.

### 8.2. Controller supporting bytes=start-end and bytes=start-

~~~java
import java.security.Principal;
import java.util.Arrays;
import java.util.UUID;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

@RestController
class FileDownloadController {
    private static final Pattern ONE_RANGE =
            Pattern.compile("bytes=(\\d+)-(\\d*)");
    private final BlobService storage;

    FileDownloadController(BlobService storage) {
        this.storage = storage;
    }

    @GetMapping("/files/{id}/content")
    ResponseEntity<byte[]> download(
            @PathVariable UUID id,
            Principal principal,
            @RequestHeader(value = "Range", required = false)
            String range,
            @RequestHeader(value = "If-Range", required = false)
            String ifRange) {

        // Authenticate/authorize before revealing length or ETag.
        BlobSnapshot blob =
                storage.loadAuthorizedSnapshot(principal.getName(), id);
        byte[] data = blob.bytes();
        String tag = blob.strongEtag(); // Example: "\"file-v1\""

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_OCTET_STREAM);
        headers.setETag(tag);
        headers.set("Accept-Ranges", "bytes");
        headers.setCacheControl("private, no-store");

        // Allow partial only if If-Range is absent or
        // matches EXACT strong ETag of current snapshot.
        boolean rangeAllowed = range != null
                && (ifRange == null
                    || (!ifRange.startsWith("W/") && ifRange.equals(tag)));

        if (rangeAllowed) {
            Matcher m = ONE_RANGE.matcher(range);
            if (m.matches()) {
                try {
                    long from = Long.parseLong(m.group(1));
                    long requestedTo = m.group(2).isEmpty()
                            ? data.length - 1L
                            : Long.parseLong(m.group(2));

                    if (requestedTo >= from) {
                        if (from >= data.length) {
                            headers.set("Content-Range",
                                    "bytes */" + data.length);
                            headers.setContentLength(0);
                            return new ResponseEntity<>(
                                    new byte[0], headers,
                                    HttpStatus.REQUESTED_RANGE_NOT_SATISFIABLE);
                        }

                        long to = Math.min(
                                requestedTo, data.length - 1L);
                        byte[] part = Arrays.copyOfRange(
                                data, (int) from, (int) to + 1);
                        headers.set("Content-Range",
                                "bytes " + from + "-" + to
                                        + "/" + data.length);
                        headers.setContentLength(part.length);
                        return new ResponseEntity<>(
                                part, headers, HttpStatus.PARTIAL_CONTENT);
                    }
                } catch (NumberFormatException invalidNumber) {
                    // Range too large or malformed: ignore Range.
                }
            }
        }

        // If-Range mismatch, no Range, or unsupported Range
        // variant in this sample: return FULL file, never splice.
        headers.setContentLength(data.length);
        return new ResponseEntity<>(data, headers, HttpStatus.OK);
    }
}
~~~

**Sample limitations:** handles only **bytes=start-end/start-**; suffix and multi-range fall back to **200**. Date-based If-Range also returns 200; production may support dates with sufficiently strong validators. Unparseable numbers are ignored, while gateway header-size limits should bound requests. **Arrays.copyOfRange** consumes RAM and must be replaced with seekable streaming for large files. Real systems must guard against proxy compression/transcoding, return proper 401/403/404, and enforce tenant isolation.

### 8.3. An easily overlooked design flaw

If a service reads **ETag from the DB and then opens a mutable file path that can be overwritten**, the validator and bytes can come from two different versions. Pin an **immutable version/generation ID** for both metadata and stream; swap the current-version pointer atomically. A separate prior HEAD never guarantees the file will not change during GET.

## 9. Designing a safely resumable downloader

A spec-compliant server solves only half the problem. Clients must also persist state and decide **append vs. replace** based on the actual response.

### 9.1. Temp file metadata

Store **URI, strong ETag, totalBytes, receivedBytes, content coding, and tempFile path**. For parallel downloads, track completed spans and verify coverage; **never trust receivedBytes if the temp file's actual size disagrees**.

### 9.2. Status-driven decisions

~~~text
resume(resource, tempFile, state):
    n = actual_size(tempFile)
    require n == state.receivedBytes
    require state.etag is a strong ETag

    response = GET(resource, headers={
        "Range": "bytes=" + n + "-",
        "If-Range": state.etag,
        "Accept-Encoding": "identity"
    })

    if response.status == 206:
        require Content-Range unit == "bytes"
        require Content-Range.start == n
        require Content-Range.total == state.totalBytes
        require response ETag == state.etag
        require content coding matches stored representation
        append_exact_range(response.body)

    else if response.status == 200:
        # DO NOT APPEND: version changed or server ignored Range.
        replace_temp_with_full_response(response.body)
        replace_metadata_with_response_validator_and_length()

    else if response.status == 416:
        verify_current_version_length_and_optional_checksum()
        if verification fails: restart_from_byte_zero()

    else:
        handle_auth_limit_timeout_or_http_error(response)

    if full_coverage_and_integrity_valid():
        atomic_publish_temp_file()
~~~

This is **pseudocode**. Production must stream to disk, check for truncated bodies, sync metadata, and recover from crashes. Without a strong validator, prefer re-downloading or using version-immutable URIs.

### 9.3. Do not rely on Content-Length alone

On **206**, Content-Length (if present) is the length of the **body slice**, while total file size follows the **/** in Content-Range. On **200**, Content-Length reflects the full body. Over chunked/HTTP2 transfers, count actual bytes, check EOF, and verify checksums; never infer completion merely from connection closure.

## 10. Security, caching, and preventing Range abuse

### 10.1. Authorize every segmented request

Every Range GET must verify **authentication, tenant/owner, and current permissions**, even if the client already downloaded earlier slices. **Never leak ETag/length/416 prior to authorization**; unguessable UUIDs are not sufficient security.

### 10.2. Range amplification and denial of service

Overlapping ranges, huge headers, or parallel bursts can cause DoS. Limit **headers, range counts, response sizes, connections, I/O, bandwidth, timeouts, and rates**; guard against integer overflow in start/end/length arithmetic. You may **ignore unsupported Ranges** instead of building expensive multipart responses.

### 10.3. CDNs can combine 206 responses

Caches/CDNs may only combine partial responses when HTTP semantics and **identical strong validators/representations** hold, alongside Content-Encoding, Vary, and access rules. Private files can use **Cache-Control: private, no-store**; public files at immutable URIs can cache efficiently with proper validators/Ranges. Having the same URL **does not prove the bytes are the same**.

### 10.4. Download URLs and sensitive data

Never log tokens, cookies, or presigned URLs. A signed URL is a **scoped credential with a TTL**; avoid redirecting to untrusted hosts and sanitize Content-Disposition filenames on the client.

## 11. OpenAPI 3.1: explicitly documenting Range and If-Range

~~~yaml
openapi: 3.1.0
info:
  title: Files API
  version: 1.0.0
paths:
  /files/{id}/content:
    get:
      summary: Download file with byte Range and If-Range
      description: >
        Matching If-Range may return 206; on mismatch
        or ignored Range, returns full 200.
      parameters:
        - in: path
          name: id
          required: true
          schema: {type: string, format: uuid}
        - in: header
          name: Range
          required: false
          description: "Example: bytes=1048576-"
          schema: {type: string}
        - in: header
          name: If-Range
          required: false
          description: Stored strong ETag; example accepts strong ETag only.
          schema: {type: string}
      responses:
        '200':
          description: Full representation; DO NOT append onto prior bytes
          headers:
            ETag:
              schema: {type: string}
          content:
            application/octet-stream:
              schema: {type: string, format: binary}
        '206':
          description: Byte slice of the same representation
          headers:
            Content-Range:
              required: true
              schema: {type: string}
            ETag:
              schema: {type: string}
          content:
            application/octet-stream:
              schema: {type: string, format: binary}
        '416':
          description: Range unsatisfiable on current representation
          headers:
            Content-Range:
              description: "Example: bytes */5000"
              schema: {type: string}
~~~

This snippet needs **securitySchemes**, 401/403/404/429 errors, Problem Details, and multipart/byteranges if supported. OpenAPI declarations **do not automatically implement If-Range handling** in Spring or proxies.

## 12. Testing HTTP and data consistency

### 12.1. Core test matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| R01 | GET without Range | **200**, full body, strong ETag and exact length. |
| R02 | Valid Range, no If-Range | **206** if server serves Range; accurate Content-Range. |
| R03 | Range + **matching** strong If-Range | **206**, accurate start/end/total, bytes from exact version. |
| R04 | Range + **stale** If-Range | **Full 200**, no partial Content-Range; client replaces instead of appending. |
| R05 | Weak If-Range or unsupported date form | **Full 200** per sample policy; never fake a strong match. |
| R07 | Range starting past end of file | **416** with **Content-Range: bytes */total**. |
| R08 | 1-byte start/end range or unsupported suffix/multi-range | No off-by-one; unsupported forms return full 200. |
| R10 | File changes between segments | Subsequent request with stale If-Range gets 200; downloader drops all old segments. |
| R11 | Different content coding or CDN swaps version mid-stream | Never mix gzip/identity; never emit ETag A with bytes B. |
| R12 | Cross-tenant, huge Range, truncated body | No leaked metadata, overflow, or publishing incomplete files. |

### 12.2. Spring MockMvc test for 206

Assume **BlobService** is mocked to return a snapshot with **0123456789** and strong ETag **"file-v1"** for an authorized UUID:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import java.nio.charset.StandardCharsets;

mockMvc.perform(get("/files/{id}/content", fileId)
        .principal(() -> "user-17")
        .header("Range", "bytes=5-")
        .header("If-Range", "\"file-v1\""))
    .andExpect(status().isPartialContent())
    .andExpect(header().string("Content-Range", "bytes 5-9/10"))
    .andExpect(header().string("ETag", "\"file-v1\""))
    .andExpect(content().bytes(
            "56789".getBytes(StandardCharsets.US_ASCII)));
~~~

Validator **mismatch** test:

~~~java
mockMvc.perform(get("/files/{id}/content", fileId)
        .principal(() -> "user-17")
        .header("Range", "bytes=5-")
        .header("If-Range", "\"file-older\""))
    .andExpect(status().isOk())
    .andExpect(header().doesNotExist("Content-Range"))
    .andExpect(content().bytes(
            "0123456789".getBytes(StandardCharsets.US_ASCII)));
~~~

**Note:** Principal in MockMvc does not replace real Spring Security tests with authentication/tenant/scope checks.

### 12.3. Integration tests to catch real races

Integration tests must publish A, download a slice, and then publish B at the same URI: **If-Range A must return full 200 B**. When fetching 3–4 parallel segments while swapping versions mid-flight, the downloader **must never produce an A+B file**. Test through gateway/CDN with gzip/identity, simulate power loss while writing temp files, and compare **final bytes** against the source snapshot. Also test 416, empty files, end/out-of-bounds offsets, huge numbers, and revoked permissions.

## 13. Exercise: video changes version during resume

An application downloads a **10,000-byte** video at URI **/videos/v-42/content**. The first GET receives **ETag: "v1"**, saving only the first **4,000 bytes**. The server then publishes **"v2"** at the same URI. The client sends:

~~~http
GET /videos/v-42/content HTTP/1.1
Range: bytes=4000-
If-Range: "v1"
~~~

A spec-compliant server returns:

~~~http
HTTP/1.1 200 OK
ETag: "v2"
Content-Length: 12000
Content-Type: video/mp4

<all 12,000 bytes of version v2>
~~~

**Questions:** Why return 200 instead of 206 or 412? If appended onto the old 4,000 bytes, how many bytes would result? Does equal length prove identical content? Is **If-Range: W/"v1"** valid for byte splicing? When downloading four parallel chunks through a CDN, what must be verified?

**Suggested answers:** If-Range mismatched so the server returned full v2; erroneous appending yields **16,000 bytes**. Matching length can still hide different bytes, and weak validators are insufficient. All parallel chunks must share the same strong ETag/content coding and valid Content-Range; a single 200 response requires discarding the old partial set.

## 14. Pre-release checklist for resumable downloads

- [ ] Server supports Range within published scope; understands **206/200/416** and Content-Range.
- [ ] **If-Range** is evaluated via **strong ETag** or sufficiently strong HTTP-date when supported.
- [ ] If-Range **mismatch** returns **full 200**, never 206 from a new version under an old validator.
- [ ] Never treat If-Range like If-Match/412; never treat weak ETag as a strong match.
- [ ] Byte representation and validator come from the same **immutable snapshot** throughout streaming.
- [ ] Clients append only on valid **206**, Content-Range, and matching validator.
- [ ] On receiving **200** after Range, clients **replace/restart**, never append.
- [ ] On **416**, verify metadata/length and checksum before deciding completion or restart.
- [ ] Parallel chunks share one representation, have no overlaps/gaps, and pass checksum checks if available.
- [ ] Content-Encoding, ETag, Content-Length, and Content-Range stay consistent across origin, proxy, and CDN.
- [ ] Auth/authorization enforced on **every** Range GET; never leak length/ETag of unauthorized resources.
- [ ] Protections against range amplification, integer overflow, connection floods, storage I/O, timeouts, and temp-file corruption.
- [ ] OpenAPI documents Range/If-Range and real statuses/headers; Spring handling or proxy config is verified.
- [ ] Integration tests simulate publishing v2 between GETs and parallel downloads; final file matches **one single version**.

**Conclusion:** **Range** lets clients request byte slices; **If-Range** ensures those slices are used only when the representation still matches the saved validator. When the validator has changed, **full 200 signals a restart**, never bytes to append. Correct design coordinates strong validators, stable byte snapshots, Content-Range, content coding, authorization, and race testing—ensuring final files are never spliced from different versions.
