# Range, Accept-Ranges, Content-Range, and 206 Responses

## 1. The problem: resuming a large file without fetching from the beginning

A client is downloading an 800 MiB report, receives 300 MiB, and loses network connectivity. A standard GET would restart from scratch; HTTP **Range** enables requesting the remainder of the **selected representation** starting at byte 314,572,800.

This is part of the **Files and Large Payloads** chapter in module `INTEGRATION_API_REST`. These concepts connect directly to URI/resource design, HTTP methods/statuses, caching, conditional requests, authentication/authorization, OpenAPI, and testing with Java/Spring.

**Objectives:** design `Range`, `Accept-Ranges`, and `Content-Range`; calculate byte spans and `Content-Length`; distinguish `200`/`206`/`416`; **safely resume via `If-Range` and strong ETags**; and handle multi-range, compression, streaming, caching, and security.

> **Principle:** Range slices **the bytes of an HTTP representation**, not JSON pagination, SQL record splitting, or "returning part of an object" in a business sense. An API returning 20 orders in a page normally still uses `200 OK`, not `206 Partial Content`.

## 2. Three core headers and one status code

| Component | Direction | Meaning |
| --- | --- | --- |
| `Range: bytes=500-999` | Request | Client requests bytes from offset 500 through 999 of the representation |
| `Accept-Ranges: bytes` | Response | Server advertises support for the `bytes` range unit on the resource |
| `Content-Range: bytes 500-999/1000` | Response | Body contains slice 500–999 out of a 1,000-byte total representation |
| `206 Partial Content` | Response status | Server fulfilled a range request, returning **one or more** parts of the representation |

`Range` is defined in HTTP Semantics (RFC 9110) and is typically used on **GET**. Servers must **ignore** Range on non-GET methods. Clients may send `Range` even without having seen `Accept-Ranges` beforehand; the header's absence **does not prove** the server lacks range support. A server can advertise `Accept-Ranges: none` to indicate non-support, though clients must still handle the actual response.

### Minimal HTTP exchange

```http
GET /files/f-42 HTTP/1.1
Host: api.example.test
Range: bytes=0-99

HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Accept-Ranges: bytes
Content-Range: bytes 0-99/1000
Content-Length: 100
ETag: "sha256-asset-v7"

[first 100 binary bytes]
```

The bracketed line illustrates the body, **not 100 literal bytes**. In a real application, the body consists of raw bytes transmitted on the wire.

**Offsets are 0-based, and endpoints are inclusive.** The span `0-99` has length `99 - 0 + 1 = 100` bytes. `Content-Range` on a 206 describes **the slice the server actually returned**, not merely echoing the client's requested `Range` string.

## 3. Byte range syntax and formulas

The standard range unit is `bytes`; three forms to know:

```http
Range: bytes=0-99
Range: bytes=500-
Range: bytes=-200
```

- **`bytes=a-b`:** from byte `a` to `b`, both inclusive. If `b` exceeds the end of the file, the server may clamp it to the last byte.
- **`bytes=a-`:** from position `a` through the end of the representation.
- **`bytes=-n`:** the **last n bytes** (suffix range), *not* a negative offset. If `n` exceeds the file size, it can cover the entire file.

Suppose the selected representation is exactly **1,000 bytes** long. Examples:

| Request Range | Returnable slice | Byte count | Outcome |
| --- | --- | ---: | --- |
| `bytes=0-0` | 0–0 | 1 | 206 |
| `bytes=0-99` | 0–99 | 100 | 206 |
| `bytes=500-999` | 500–999 | 500 | 206 |
| `bytes=500-` | 500–999 | 500 | 206 |
| `bytes=-200` | 800–999 | 200 | 206 |
| `bytes=-2000` | 0–999 | 1,000 | 206, even though returning the whole file |
| `bytes=900-2000` | 900–999 | 100 | 206, end clamped |
| `bytes=1000-` | No bytes | 0 | 416 if server rejects as unsatisfiable |
| `bytes=-0` | Unsatisfiable on this file | 0 | 416 if evaluated |

For a slice with `start` and `end`:

```text
0 <= start <= end < representationSize
returnedBytes = end - start + 1
```

If a file is **0 bytes**, no byte-range is satisfiable. A GET without Range can still return `200 OK` with `Content-Length: 0`; a GET requesting a byte range that the server evaluates typically receives `416`.

**Never use character lengths** for UTF-8 text: one accented character may encode to multiple bytes. `bytes=0-99` does not mean 100 characters, 100 CSV lines, or 100 JSON objects. Slicing JSON or UTF-8 mid-way can produce unparseable fragments; clients must reassemble the full payload before parsing integrity-sensitive formats.

## 4. Distinguishing 200, 206, and 416

### 4.1. Server satisfies a single range: 206

```http
GET /files/f-42 HTTP/1.1
Range: bytes=800-1200

HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 800-999/1000
Content-Length: 200
Accept-Ranges: bytes
ETag: "asset-r7"
```

The server clamped the end to 999 because the file is only 1,000 bytes long. For a **single range**, the body is bytes 800–999. `Content-Length` is **the length of the returned body slice (200)**, not the original file size (1,000). `Content-Range` confirms both.

### 4.2. Server ignores Range: 200

```http
GET /files/f-42 HTTP/1.1
Range: bytes=800-

HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1000
ETag: "asset-r7"

[all 1000 bytes]
```

A server is **allowed to ignore Range** (for example, unsupported, chooses to return full content, or declines requests with too many ranges). The right response then is **200 with the full representation**, not 206. **Resuming clients must strictly never append a 200 body onto an existing partial file**, as that would produce duplicated data. They must restart or treat it as a separate complete copy.

### 4.3. No satisfiable byte range: 416

```http
GET /files/f-42 HTTP/1.1
Range: bytes=1000-

HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Accept-Ranges: bytes
Content-Length: 0
```

With `416`, the server **should send** `Content-Range: bytes */<size>` when the total size is known. The `*` indicates no range is returned; the number is the total representation length. It is **not** `Content-Range: bytes 1000-.../1000`.

`416` is typically used when none of the requested byte ranges are satisfiable, or when a request contains nonsensical ranges the server rejects per HTTP semantics. **Do not return 416 merely because the server does not implement multi-range**: when a request may be ignored, returning a full 200 is an appropriate choice. Syntactically invalid ranges may be ignored or rejected per contract; do not assume every syntax error maps to 416.

### Summary matrix

| Response | What the client infers | How to handle the body |
| --- | --- | --- |
| `200 OK` | Received full representation; Range may have been ignored | **Replace** old data; never append |
| `206 Partial Content` | Received exact specified byte range(s) | Verify `Content-Range` and write at exact offsets |
| `416 Range Not Satisfiable` | Range cannot be served | Inspect `Content-Range: bytes */size`; recheck file/version |
| `304 Not Modified` | Conditional GET confirms cache, **no body** | Use matching cached representation; never append |
| `412 Precondition Failed` | An HTTP precondition such as `If-Match` failed | Do not stitch data; handle precondition failure |

## 5. Multiple byte ranges: `multipart/byteranges`

A request may ask for two disjoint slices:

```http
GET /files/f-42 HTTP/1.1
Range: bytes=0-2,7-9
```

When the server satisfies **multiple ranges**, the `206` response uses `multipart/byteranges`. Example on a 10-byte file containing ASCII `0123456789`:

```http
HTTP/1.1 206 Partial Content
Content-Type: multipart/byteranges; boundary=part_example
Accept-Ranges: bytes
ETag: "asset-r7"

--part_example
Content-Type: application/octet-stream
Content-Range: bytes 0-2/10

012
--part_example
Content-Type: application/octet-stream
Content-Range: bytes 7-9/10

789
--part_example--
```

This illustrates multipart syntax rather than exact CRLF framing bytes. **Never put `Content-Range` at the top-level response** when the body is multipart; each part carries its own `Content-Range`. If a top-level `Content-Length` is present, it must equal the **entire multipart body, including boundaries and headers**, not simply 3 + 3 = 6 bytes.

Servers may **coalesce overlapping or adjacent ranges** and may ignore range requests containing excessive small slices or anomalous ordering to mitigate resource abuse. A range set with both satisfiable and unsatisfiable parts need not return 416; the server may return the satisfiable ones per HTTP rules.

In typical large-file download systems, **one range per request** suffices. If multipart is unsupported, publish the supported scope and fall back to 200 rather than emitting a malformed 206 response.

## 6. Safe resume: keeping the same file version

Range specifies only **byte offsets**. If file content changes between requests, stitching "old first 300 MiB + tail from new version" can silently corrupt the file. Reliable resuming requires binding ranges to a **validator of the exact same representation**.

Suppose the client's initial GET receives:

```http
HTTP/1.1 200 OK
Accept-Ranges: bytes
Content-Length: 1000
ETag: "asset-r7"
Content-Type: application/octet-stream
```

The client saves the first 600 bytes **and strong ETag `"asset-r7"`**. After a network drop:

```http
GET /files/f-42 HTTP/1.1
Range: bytes=600-
If-Range: "asset-r7"
Accept-Encoding: identity
```

If the selected representation still matches the **strong ETag**:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 600-999/1000
Content-Length: 400
ETag: "asset-r7"
Content-Type: application/octet-stream

[remaining 400 bytes]
```

The client verifies start=600, total=1000, matching representation/validator, and writes 400 bytes at offset 600. Final length is 1,000 bytes.

If the file has changed to `"asset-r8"`, the `If-Range` condition fails; the server **ignores Range** and sends **200 with the complete new version**:

```http
HTTP/1.1 200 OK
Content-Length: 1050
ETag: "asset-r8"

[all 1050 bytes of the new version]
```

The client must **discard or replace the partial file**, never appending 450 bytes onto r7 data. `If-Range` prevents version mixing, though **it does not guarantee the server always returns 206**.

### Suggested client algorithm

1. Start a normal GET; durably save strong `ETag`, size (if present), and actual bytes written to disk.
2. On resume, compute offset from **actual persisted bytes**, not UI progress percentages.
3. Send `Range: bytes=<offset>-` and `If-Range` with the saved strong validator.
4. On **206**, parse `Content-Range`; confirm start matches offset and size/validator align, then write at that offset.
5. On **200**, the server returned the full file: **replace or restart from byte zero**.
6. On **416**, compare local length with `bytes */size` and validator/hash; never assume "already complete" merely because offset equals size.
7. Once assembled, verify total bytes and trusted checksum/hash if provided by contract; publish completion only after verification.

When no strong ETag is available, `If-Range` can use an **HTTP-date** if `Last-Modified` qualifies as a strong validator per HTTP rules. However, timestamps typically have 1-second resolution: rapid updates within the same second can leave Last-Modified unchanged despite altered bytes. In new systems, prefer **version-immutable artifacts** and strong ETags. **Never use weak ETags** (`W/"..."`) with `If-Range`.

## 7. `If-Range` vs. `If-Match` and `If-None-Match`

Three commonly confused conditionals:

| Header | Core meaning | When current version differs |
| --- | --- | --- |
| `If-Range: "r7"` + `Range` | "If still r7, return slice; if changed, return **full**" | Typically **full 200**, not 412 |
| `If-Match: "r7"` | "Execute request only if strong ETag matches r7" | **412 Precondition Failed** |
| `If-None-Match: "r7"` on GET | "Return representation only if it does not match r7" | **304 Not Modified**, no body |

HTTP evaluates **standard preconditions before Range**. For instance, a GET with `If-None-Match` matching the selected representation can return 304 without needing to build a 206. `If-Range` is not a generic precondition like `If-Match`; it solely **decides between returning partial or full content** when a valid Range is present.

`If-Range` only makes sense on a range request; never send it as a "version lock" on a GET without Range. If a client holds a partial download and cannot prove which representation it belongs to, the safe choice is a fresh full download.

## 8. Byte ranges and content coding: common traps

Under HTTP, byte ranges apply to the selected **representation data**. If a response uses **content coding** such as gzip, byte ranges address the **encoded form** of the representation, not necessarily the uncompressed source file's bytes.

Example:

```http
GET /files/f-42 HTTP/1.1
Accept-Encoding: gzip
Range: bytes=1000-1999

HTTP/1.1 206 Partial Content
Content-Encoding: gzip
Content-Range: bytes 1000-1999/64000
Vary: Accept-Encoding
```

Here, 64,000 bytes is the length of the selected **gzipped representation**. A client cannot arbitrarily take "the second 1,000 bytes" of an uncompressed file and splice it into gzipped data.

**Simple policy for binary resume:** store/serve an immutable artifact with a fixed media type and normally offer an **identity/no dynamic compression** path. Clients send `Accept-Encoding: identity` when stable byte offsets are needed. Check whether proxies/CDNs compress, decompress, or transform bodies; `Cache-Control: no-transform` can request preserving the representation across hops, though live configuration must still be verified.

If supporting multiple variants (identity/gzip/br):

- Emit `Vary: Accept-Encoding` whenever request headers affect the representation.
- Assign distinct strong validators **matching each byte sequence**; never share one strong ETag across different byte streams.
- Clients must store the exact representation type they will resume; automatic decompression inside HTTP client libraries can shift the offsets observed by application code.
- Inspect `Content-Encoding`, `Content-Length`, and `Content-Range` downstream of the CDN, not just at the origin.

**Conclusion:** resuming "from byte N" is safe only when N is measured in **the exact representation** the server uses to compute Range.

## 9. Streaming large files: memory and immutability

A 4 GiB download endpoint must never call `Files.readAllBytes(...)` and return a giant byte array. Stream in chunks and enforce time/connection limits.

Key principles:

1. **Immutable storage or stable snapshot** held constant across every response emission. If the file mutates mid-transfer, `Content-Length`/`Content-Range` and actual bytes will diverge.
2. **Use 64-bit integers** for offsets/sizes; files over 2 GiB overflow 32-bit ints.
3. **Never load the full file into RAM**; use streams or seekable random-access files/channels by offset.
4. **Respect backpressure/cancellation**: stop reading and release handles when the client disconnects; monitor timeouts and bandwidth.
5. **Never delete an artifact serving active valid downloads** unless storage/backend guarantees the required snapshot semantics. With versioned object stores, pin the version ID when serving slices.
6. **Limit concurrency and tiny ranges**: attackers can open thousands of requests fetching a few bytes each, driving high connection, CPU, and origin egress costs.

A file download response typically adds:

```http
Content-Disposition: attachment; filename="report.csv"
Content-Type: text/csv
Accept-Ranges: bytes
ETag: "sha256-report-v3"
Cache-Control: private, no-store
```

Filenames in `Content-Disposition` must be safely generated/escaped—never insert raw user strings that could inject CRLF or paths. `Cache-Control` depends on data classification: private reports should avoid shared caches, whereas public immutable assets can allow CDN caching with appropriate TTLs.

## 10. Java/Spring: streaming a single byte range

Spring MVC provides `Resource`/`ResourceRegion` and partial-content converters; use framework or object-storage/CDN range support where suitable. The example below illustrates **a single byte range** and distinguishes 200/206/416; it does not implement multi-range, all conditional headers, or HTTP-date `If-Range`.

### 10.1. Parser with 64-bit offsets

```java
// Java 17+, imports for Optional, Pattern, Matcher.
record ByteWindow(long start, long end, long size) {
    long length() { return end - start + 1; }
    String contentRange() {
        return "bytes " + start + "-" + end + "/" + size;
    }
}
class UnsatisfiableRange extends RuntimeException {}

final class SingleRange {
    private static final Pattern P =
        Pattern.compile("^bytes=(\\d*)-(\\d*)$");

    static Optional<ByteWindow> parse(String header, long size) {
        if (header == null || header.contains(",")) return Optional.empty();
        var m = P.matcher(header.trim());
        if (!m.matches()) return Optional.empty();
        String a = m.group(1), b = m.group(2);
        if (a.isEmpty() && b.isEmpty()) return Optional.empty();

        try {
            if (size == 0) throw new UnsatisfiableRange();
            if (a.isEmpty()) {
                long suffix = Long.parseLong(b);
                if (suffix == 0) throw new UnsatisfiableRange();
                return Optional.of(new ByteWindow(
                    Math.max(0, size - suffix), size - 1, size));
            }
            long start = Long.parseLong(a);
            long end = b.isEmpty() ? size - 1 : Long.parseLong(b);
            if (end < start) return Optional.empty();
            if (start >= size) throw new UnsatisfiableRange();
            return Optional.of(new ByteWindow(
                start, Math.min(end, size - 1), size));
        } catch (NumberFormatException ex) {
            return Optional.empty();
        }
    }
}
```

The example assumes non-negative sizes; unsupported or malformed headers are **ignored → 200**, while syntactically valid but unsatisfiable ranges produce **416**. Production should use the framework's full parser when supporting multipart and other Range forms.

### 10.2. Controller preserving exact length, range, and validator

```java
// Spring MVC 6, Java 17+. DownloadStore/DownloadFile are abstractions.
@RestController
class FileController {
    private final DownloadStore store;
    FileController(DownloadStore store) { this.store = store; }

    @GetMapping("/files/{id}")
    ResponseEntity<StreamingResponseBody> get(
            @PathVariable String id,
            @RequestHeader(value="Range", required=false) String range,
            @RequestHeader(value="If-Range", required=false) String ifRange,
            Authentication caller) {

        DownloadFile f = store.requireAuthorizedImmutable(id, caller);
        long size = f.size();
        String etag = f.strongEtag(); // quoted
        HttpHeaders h = new HttpHeaders();
        h.setETag(etag);
        h.set(HttpHeaders.ACCEPT_RANGES, "bytes");
        h.setContentType(MediaType.APPLICATION_OCTET_STREAM);
        h.setCacheControl("private, no-store, no-transform");

        ByteWindow w = null;
        // Compare strong ETag only; stale/unsupported If-Range -> full 200.
        if (range != null && (ifRange == null || ifRange.equals(etag))) {
            try {
                w = SingleRange.parse(range, size).orElse(null);
            } catch (UnsatisfiableRange ex) {
                h.set(HttpHeaders.CONTENT_RANGE, "bytes */" + size);
                h.setContentLength(0);
                return new ResponseEntity<>(
                    out -> {}, h, HttpStatus.REQUESTED_RANGE_NOT_SATISFIABLE);
            }
        }
        long start = w == null ? 0 : w.start();
        long length = w == null ? size : w.length();
        if (w != null) h.set(HttpHeaders.CONTENT_RANGE, w.contentRange());
        h.setContentLength(length);

        StreamingResponseBody body = out -> {
            try (RandomAccessFile raf =
                     new RandomAccessFile(f.path().toFile(), "r")) {
                raf.seek(start);
                byte[] buffer = new byte[64 * 1024];
                long remaining = length;
                while (remaining > 0) {
                    int take = (int)Math.min(buffer.length, remaining);
                    int n = raf.read(buffer, 0, take);
                    if (n < 0) throw new EOFException("File mutated");
                    out.write(buffer, 0, n);
                    remaining -= n;
                }
            }
        };
        return new ResponseEntity<>(body, h,
            w == null ? HttpStatus.OK : HttpStatus.PARTIAL_CONTENT);
    }
}
```

`DownloadStore` must authorize and return an **immutable/versioned file**; never append request IDs onto filesystem paths. Configure executor/timeouts for `StreamingResponseBody`, avoid loading whole files into RAM, support HEAD with matching metadata, and close streams on client disconnect. ETag must match the **selected representation bytes**. Full APIs must evaluate standard HTTP preconditions before Range; this sample only checks `If-Range` against a strong ETag and falls back to 200 otherwise. If a proxy compresses the body, re-verify content coding, `Vary`, validators, and byte offsets.

## 11. Securing byte-range download endpoints

Range requests **do not relax authorization requirements**: every request, even for a single byte, must verify tenant/owner/scope and download expiration. Clients must never treat a file ID or strong ETag as a credential.

| Risk | Control |
| --- | --- |
| **IDOR**: guessing another user's file ID | Look up resource by ID and check owner/tenant/permission; 403/404 per policy |
| **Path traversal/symlink** | Resolve storage key from verified metadata; never join input paths; confine directory and handle symlinks |
| **Range abuse** | Cap range count, total bytes per request, request concurrency, and rate; ignore or reject excessive ranges per policy |
| **Data leak via shared cache** | `Cache-Control: private/no-store` for private files; inspect proxy/CDN cache keys and auth |
| **Download via signed URL** | Short TTL, minimal scope, never log signatures; account for resume behavior upon URL expiry |
| **Filename/header injection** | Build `Content-Disposition` with safe escaping APIs; reject CRLF in headers |
| **File mutated or deleted mid-flight** | Immutable/versioned artifacts, leases/retention; never rely on mutable paths |
| **CORS for web clients** | Origin allowlist, proper credentials; expose `Content-Range`/`ETag` when JS needs them |

Example response for a web client on an allowed origin:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Accept-Ranges, Content-Range, ETag, Content-Disposition
Vary: Origin
```

Only echo `Origin` when it belongs to an allowlist. CORS is browser-enforced, **not authorization**. For sensitive resources, the server must still authenticate and authorize every byte-range request; never make private files publicly cacheable.

## 12. Caching, CDNs, and validators on partial downloads

HTTP caches may store and combine partial responses per caching rules (RFC 9111), yet **must never combine slices from different representations**. A proper strong validator is essential for safely coalescing byte ranges.

Items to verify along the request path:

1. Does the edge forward `Range` and `If-Range` and return `206`, or does it always emit 200?
2. Do `Content-Range`/`Content-Length` match **actual wire bytes** after all transformations?
3. Does the CDN apply dynamic gzip/br, destabilizing byte offsets or strong ETags?
4. Is the cache partitioned by `Authorization`, Cookie, tenant, and needed `Vary` headers, or bypassed for private files?
5. Do stitched parts share the exact same strong ETag and selected representation?
6. When an object gets a new version or is purged, can stale byte ranges from the old version be served by mistake?

Even a 1-byte 206 consumes resources. Track request rates, bandwidth, range lengths, 200 fallbacks, 416 counts, and download completion; **never** use file IDs, user IDs, or ETags as metric labels.

## 13. OpenAPI: accurately documenting 200, 206, and 416

OpenAPI 3.0.3 snippet describing an endpoint supporting a **single byte range**:

```yaml
openapi: 3.0.3
info: {title: File API, version: 1.0.0}
paths:
  /files/{id}:
    get:
      parameters:
        - in: path
          name: id
          required: true
          schema: {type: string}
        - in: header
          name: Range
          schema: {type: string}
          description: 'Example: bytes=500-999'
        - in: header
          name: If-Range
          schema: {type: string}
          description: Strong ETag to resume the same representation
      responses:
        '200':
          description: Full file; Range may have been ignored
          headers:
            Accept-Ranges: {schema: {type: string}}
            ETag: {schema: {type: string}}
          content:
            application/octet-stream:
              schema: {type: string, format: binary}
        '206':
          description: Single byte range satisfied
          headers:
            Content-Range: {schema: {type: string}}
            ETag: {schema: {type: string}}
          content:
            application/octet-stream:
              schema: {type: string, format: binary}
        '416':
          description: Range not satisfiable
          headers:
            Content-Range:
              schema: {type: string}
              description: 'Example: bytes */1000'
        '404': {description: Not found or unauthorized to discover file}
```

In production, add `401`/`403`, `304`/`412`, security schemes, HEAD, actual media types, `Content-Disposition`, and cache policies. **Do not declare `multipart/byteranges`** if the server returns only single ranges. If multi-range is supported, describe `multipart/byteranges` as a distinct body type with `Content-Range` per part, not at the top level.

## 14. Testing byte ranges and resume

Create a deterministic 1,000-byte fixture with strong ETag `"r7"`. **Verify actual response bodies**, not just HTTP statuses:

| Request / scenario | Expectation |
| --- | --- |
| GET without Range | 200, all 1,000 bytes, no Content-Range |
| `bytes=0-0` | 206, `bytes 0-0/1000`, 1-byte body |
| `bytes=500-999` | 206, exact 500-byte body |
| `bytes=750-` | 206, 250-byte body |
| `bytes=-200` / `-2000` | 206, last 200 bytes / all 1,000 bytes |
| `bytes=900-2000` | 206, `900-999/1000` |
| `bytes=1000-` / empty file | 416, `bytes */1000` / `bytes */0` |
| Unsupported multi-range | Full 200, never a bogus 206 |
| Matching strong If-Range | 206; exact bytes from same version |
| Stale or weak If-Range | Full 200; never append old data |
| Another tenant's file | 403/404 per policy, no leaked bytes |

```java
@Test
void rangeMathIsExact() {
    ByteWindow mid = SingleRange.parse("bytes=500-999", 1000)
        .orElseThrow();
    assertEquals(500, mid.start());
    assertEquals(500, mid.length());
    assertEquals("bytes 500-999/1000", mid.contentRange());

    assertEquals(800, SingleRange.parse("bytes=-200", 1000)
        .orElseThrow().start());
    assertThrows(UnsatisfiableRange.class,
        () -> SingleRange.parse("bytes=1000-", 1000));
    assertTrue(SingleRange.parse("bytes=0-2,7-9", 1000).isEmpty());
}
```

With MockMvc, send `GET /files/f-42` with a `Range` header, assert status/`Content-Range`/`Content-Length`, then compare byte arrays after `asyncDispatch` for `StreamingResponseBody`. Integration tests through proxies/CDNs must mix `identity`/gzip, old/new versions, and various ranges. Also test bodyless HEAD, files larger than 2 GiB, early abort without resource leaks, and clients **replacing the file** on 200 rather than appending.

## 15. Practical exercise: resuming a 1 GiB report

Design `GET /reports/{id}/download` for per-tenant private reports. Reports are written version-immutably with strong ETags and retained for 48 hours. The gateway may compress content by default; clients must be able to resume after timeouts.

**Deliverables:**

1. Write the `200` response for the initial GET, including `Content-Length`, ETag, `Accept-Ranges`, and appropriate cache policy.
2. The client durably received **268,435,456 bytes** (256 MiB); write the `Range` and `If-Range` request for the remainder. Calculate `Content-Range` and `Content-Length` if the full file is **1,073,741,824 bytes** (1 GiB).
3. Propose how to handle the object changing from ETag v3 to v4 between requests; explain why returning full 200 on `If-Range` mismatch is appropriate.
4. Design an identity-encoding policy for stable offsets, range/connection caps, and streaming without full-RAM buffering.
5. Add tenant/owner checks, TTL-scoped signed URLs, retention, CORS, and safe `Content-Disposition`.
6. Write tests covering: 0–0, suffix, exact-size offset, multi-range fallback, stale If-Range, cross-tenant user, two downloads of same version, and empty file.

**Calculation hint:** 1 GiB = 1,073,741,824 bytes; first chunk already held = 268,435,456 bytes. Remainder length is **805,306,368 bytes**; required range is `bytes=268435456-`, and the 206 response has `Content-Range: bytes 268435456-1073741823/1073741824`. Never use 256 or 1,024 as byte offsets in HTTP.

### Grading rubric (100 points)

| Criterion | Points |
| --- | ---: |
| Accurate syntax, arithmetic, and 200/206/416 semantics | 25 |
| Safe resume with If-Range/strong ETag | 25 |
| Streaming, content coding, and cache/CDN | 20 |
| Security, authorization, large-resource limits | 15 |
| OpenAPI, byte/race tests, and practical design | 15 |

## 16. Self-check questions

1. How many bytes does `Range: bytes=0-99` request? Why?
2. How do `bytes=500-` and `bytes=-500` differ?
3. For a 1,000-byte file, what `Content-Range` does `bytes=900-2000` produce?
4. Does missing `Accept-Ranges` mean Range is unsupported?
5. When can 200 arrive even though Range was sent, and why must you never append a 200 body?
6. When is `416` used? What does `Content-Range: bytes */1000` mean?
7. At which level does multipart 206 place `Content-Range`?
8. How does `If-Range` differ from `If-Match` when a validator is stale?
9. Why should weak ETags never be used to resume?
10. How does gzip affect byte offsets and validators?
11. Why does a 1-byte range still require authorization?
12. Which test proves the server actually returned the right bytes, not merely status 206?

**Key takeaways:** `Range` requests **byte slices**; `Accept-Ranges` advertises capability; `Content-Range` identifies the slice and total length; `206` serves partial content, `200` may return full content when Range is ignored, and `416` applies when ranges are unsatisfiable. Safe resuming requires **the same representation**, strong ETag + `If-Range`, offset/byte verification, and proper handling of compression, streaming, caching, and authorization.
