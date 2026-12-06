# Requesting Byte Ranges with Range

When a 1 GiB file download drops after 700 MiB, the client does not necessarily have to start over from byte zero. HTTP supports **range requests**: a client uses the `Range` field to request **one or more ranges of a resource representation**. When the server fulfills a range, it typically returns `206 Partial Content` and describes the returned byte slice using `Content-Range`. When a range cannot be satisfied, `416 Range Not Satisfiable` can inform the client of the current size.

However, `Range: bytes=...` is **not a guarantee** that the server will always return a partial file. The server may **ignore `Range`** and return the entire representation with `200 OK`. Nor can bytes from two different file versions be spliced together merely because they share a filename: reliable resumption requires identifying the **selected representation**, validator, and content coding.

This lesson belongs to the **Files and Ranges** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module explores the HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections, while practicing cache, redirect, content negotiation, and transport-error analysis. This topic focuses on **byte ranges during downloads**, connecting `GET`, response headers, caching, ETags, CDNs, and Java streaming.

After this lesson, you will be able to:

- Read and calculate `Range: bytes=0-99`, `bytes=500-`, `bytes=-200`, and multi-range lists.
- Distinguish `Range` in **requests** from `Content-Range` in **responses**, and `206` from `200`, `416`, and `304`.
- Understand what `Accept-Ranges` does and does not guarantee.
- Explain why `If-Range` requires a **strong validator** and why content coding affects byte offsets.
- Distinguish `multipart/byteranges` in **downloads** from `multipart/form-data` in **uploads**.
- Practice requesting and resuming via `curl`, Java `HttpClient`, and Spring MVC range-capable endpoints.
- Identify security, performance, caching issues, and scenarios where a client must restart from scratch.

## 1. What Problem Does Range Solve?

A resource `/v1/files/f-42/download` is represented by the server as exactly **1,000 bytes**, numbered **0** through **999**. The client only wants the first 100 bytes:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=0-99

```

If a range is served successfully, the server may return:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="example.bin"
Accept-Ranges: bytes
Content-Range: bytes 0-99/1000
Content-Length: 100

[100 actual bytes, not shown in example]
```

This is an **HTTP illustration**: the bracketed line is not literally 100 bytes; on the wire the server must send the exact matching content. `Content-Length: 100` states the **length of the response content**, while `Content-Range` states **where that slice sits inside the selected representation**.

Range is useful in scenarios such as:

1. **Resuming a download** after part of the data has been saved.
2. **Seeking** video/audio or reading a random-access section.
3. **Reading a slice** of a large object for business processing.
4. **Completing an incomplete response in a cache**, when validator conditions hold.
5. **Selective fetching** when an API genuinely supports byte ranges on a stable representation.

Range does **not** create a chunked upload protocol. `Range` defines requesting **part of a representation in GET**; sending a file incrementally to a server requires a dedicated upload session/offset/part contract.

### 1.1. Four Questions Before Implementing

| Question | Why does it matter? |
|---|---|
| Which resource is being fetched with GET? | URI, access permissions, and resource state must be clear. |
| Which representation was selected? | `Accept`, `Accept-Encoding`, and other headers can yield different bytes. |
| Does the server support Range and honor this request? | `206`, `200`, and `416` carry completely different meanings. |
| Do saved bytes and incoming bytes belong to the same version? | If not, splicing parts corrupts the file or leaks incorrect data. |

## 2. Semantics and Syntax of `Range: bytes=...`

`Range` is an **HTTP request field**. The common range unit is **`bytes`**, using **0-based**, inclusive byte positions.

```text
Range: bytes=0-99       # first 100 bytes
Range: bytes=500-999    # from position 500 through 999
Range: bytes=500-       # from position 500 to the end
Range: bytes=-200       # last 200 bytes
Range: bytes=0-99,200-299 # two intervals
```

The comments explain meaning only and are not part of the wire header value. In a real header, the client sends `Range: bytes=0-99`, **without** `#` or comments.

### 2.1. Closed Ranges: `bytes=first-last`

For a **1,000-byte** representation:

| Request | Start byte | End byte | Bytes if served |
|---|---:|---:|---:|
| `bytes=0-0` | 0 | 0 | 1 |
| `bytes=0-99` | 0 | 99 | 100 |
| `bytes=100-199` | 100 | 199 | 100 |
| `bytes=500-999` | 500 | 999 | 500 |
| `bytes=999-999` | 999 | 999 | 1 |
| `bytes=0-999` | 0 | 999 | 1,000 |

**Formula when both bounds are valid:** byte count = `last − first + 1`. Do not mistake `0-99` for 99 bytes. The last byte has index `N − 1` when representation length is `N`.

If the client requests `bytes=900-1200` on a 1,000-byte representation, the server **can satisfy the intersecting portion**, returning `Content-Range: bytes 900-999/1000` and 100 bytes. The client must never assume the server sent up to byte 1,200 simply because the request asked for it.

### 2.2. Open-Ended Ranges: `bytes=first-`

```http
Range: bytes=400-
```

For a 1,000-byte representation, this means **byte 400 through the last byte 999**, i.e., 600 bytes. This is useful when the client has saved **exactly the first 400 bytes** and wants the remainder.

If 400 bytes are already saved and the client sends `bytes=399-`, byte 399 will be duplicated when appended. Clients must track the **verified saved byte count** and 0-based indexing rather than guessing offsets from filenames or download progress.

### 2.3. Suffix Ranges: `bytes=-suffixLength`

```http
Range: bytes=-200
```

For 1,000 bytes, this asks for the **last 200 bytes**, i.e., **800–999**. If the file is only 150 bytes long, a 200-byte suffix corresponds to **all 150 bytes**. `bytes=-0` requests zero bytes and does not form a satisfiable range under suffix-byte-range semantics.

Distinguish:

- `bytes=200-`: from byte **200 to the end**;
- `bytes=-200`: the **last 200 bytes**.

The two produce very different results.

### 2.4. Multiple Ranges in One Request

```http
Range: bytes=0-99,400-499
```

The client asks for two non-contiguous slices. The server may return **`206 multipart/byteranges`**, coalesce overlapping/adjacent ranges, or ignore Range and return `200` per rules and implementation.

**Never assume** the order, count, or boundaries of parts in the response strictly mirror the intervals listed by the client. The client must read each part's **actual `Content-Range`**.

### 2.5. Unsatisfiable Ranges and Malformed Syntax

For a 1,000-byte file:

| Request | Interpretation |
|---|---|
| `bytes=1000-1200` | Start offset is past the end of representation → no bytes to return. |
| `bytes=2000-` | Start offset exceeds length → unsatisfiable. |
| `bytes=900-800` | `last` is less than `first` → invalid byte-range-spec syntax. |
| `bytes=-0` | Suffix 0 produces no satisfiable byte range. |
| `bytes=0-99,2000-2999` | One range is satisfiable; the server may serve the satisfiable part. |
| `bytes=0-999999999999999999999999` | Huge value must be handled safely by the parser without overflow. |

For an **unsatisfiable** range, the server may return `416`; for **malformed** syntax, handling depends on parser rules and server policy—it may be rejected or ignored. **Never assume every "weird" request automatically returns `416`.** A server **ignoring Range and returning `200`** remains an important valid possibility.

### 2.6. Zero-Byte Resources

An empty representation has `N = 0`, so **byte 0 does not exist**. A client cannot receive a `206` carrying a byte from an empty representation. If the server rejects an unsatisfiable range, the `416` response may include:

```http
Content-Range: bytes */0
```

Alternatively, the server may ignore Range and return `200 OK` with empty content per semantics. For empty files, clients should recognize "no bytes left to fetch" rather than polling for byte 0 indefinitely.

## 3. How `Range`, `Content-Range`, and `Accept-Ranges` Differ

Three similar-looking names live in different places with different meanings:

| Field | Typical sender | Example | Meaning |
|---|---|---|---|
| **`Range`** | **Request** | `Range: bytes=0-99` | Client requests part of a representation. |
| **`Content-Range`** | **Response** | `Content-Range: bytes 0-99/1000` | Server describes which part of the representation is actually returned. |
| **`Accept-Ranges`** | **Response** | `Accept-Ranges: bytes` | Server advertises support for the `bytes` range unit on the resource. |

`Content-Range` has a different syntax from `Range`:

```text
Range:         bytes=0-99
Content-Range: bytes 0-99/1000
```

`/1000` is the **total length of the selected representation** (when known), not the size of the response slice. `Content-Range` uses a **space** after the `bytes` unit, not `=` like `Range`.

### 3.1. Does `Accept-Ranges: bytes` Guarantee `206`?

**No.** `Accept-Ranges: bytes` indicates the server **supports** byte-range requests; it does not oblige the server to fulfill every specific request. Issues with authentication, representation changes, malformed requests, multi-range limits, or resource policy can still intervene.

```http
HTTP/1.1 200 OK
Accept-Ranges: bytes
ETag: "file-v7"
Content-Length: 1000

```

This is an **illustrative response headers snippet**. A client can learn of Range capability from this response, yet **must inspect the final status** of the subsequent Range request.

### 3.2. `Accept-Ranges: none` or Absent

`Accept-Ranges: none` is how a server signals it does not support range requests for the resource. If **`Accept-Ranges` is absent**, you cannot be certain Range is unsupported; many clients still try a `Range` GET when appropriate.

Never base resumption logic solely on `Accept-Ranges` while **ignoring status/`Content-Range`**. The header is useful for capability discovery, while the real result lies in the response.

### 3.3. `Range` Applies to GET, Not as an Upload Protocol

Under HTTP Semantics, `Range` processing is defined for **GET**; servers must ignore the field on methods where Range semantics are undefined. Thus:

```http
POST /v1/files HTTP/1.1
Host: api.example.test
Range: bytes=0-999
Content-Type: application/octet-stream

[uploaded bytes]
```

does not turn POST into "upload chunk 0–999." Similarly, `PUT + Content-Range` is not a universal partial-PUT mechanism clients can rely on arbitrarily; partial upload APIs require an explicit resumable-upload protocol/contract.

`HEAD` queries metadata; **HEAD responses send no content**, and `Range` on HEAD does not turn it into a partial-data GET.

## 4. Interpreting the Three Main Outcomes: `206`, `200`, and `416`

The first thing to check on a download response is the **status**, before inspecting the remaining fields.

### 4.1. `206 Partial Content`: Server Actually Returned a Range

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=200-299

```

Response:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 200-299/1000
Content-Length: 100
ETag: "file-v7"

[100 actual bytes, from offset 200 through 299]
```

A **single-range `206`** must describe the served interval via `Content-Range`; `Content-Length` (if present) reflects the response content byte count, not the 1,000-byte total representation. The client must compare the returned range against the missing interval rather than blindly appending the body to a temp file.

### 4.2. `200 OK`: Server Did Not Apply Range

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=200-

```

The server may return:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1000
ETag: "file-v8"

[all 1000 bytes of the representation]
```

If the client already holds the first 200 bytes and **appends the `200` body to them**, the resulting file duplicates 200 bytes or mixes versions. Upon receiving `200` for a Range request, the client must treat it as a **full representation**: replace/reset the temp file per contract, never append by default.

`200` is not necessarily a server bug. Causes include the server ignoring Range, a representation change triggered by `If-Range`, or an endpoint that does not support partial downloads.

### 4.3. `416 Range Not Satisfiable`: No Matching Interval

For a 1,000-byte file:

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=2000-2999

```

The response may be:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

`Content-Range: bytes */1000` reports the **current length** of the selected representation, not a byte interval. `416` usually occurs when a range is unsatisfiable, though servers can also reject abusive multi-range sets per policy.

A resuming client should:

1. Read the representation length from `Content-Range` if present.
2. Compare it against the size of saved temporary data.
3. Verify the validator/version rather than assuming "enough bytes are saved" just because an offset was out of range.
4. On mismatch, revalidate or restart from the beginning.

### 4.4. Do Not Confuse `304 Not Modified` with `206`

`304` is the result of a **conditional GET** when a cache already holds a valid representation; it **contains no response content**. On a request carrying both `If-None-Match` and `Range`, HTTP preconditions are evaluated before `Range` is applied. If preconditions yield `304`, the server does not return `206` just because `Range` was present.

| Status | Meaning | Append body to temp file? |
|---|---|---|
| **`206`** | One or more byte ranges served. | **Only after** verifying `Content-Range`, version, coding, and length. |
| **`200`** | Full representation per GET semantics. | **Never append blindly**; overwrite/replace full file. |
| **`416`** | Range unsatisfiable or rejected per situation. | Do not append; recheck size, validator, and offset. |
| **`304`** | Representation unchanged per matching condition. | No response content to append. |
| **`401`/`403`/`404`** | Auth, permission, or resource unavailable. | Never treat error bodies as file bytes. |

## 5. A `206` Can Be `multipart/byteranges`

When a client requests multiple non-contiguous ranges:

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=0-9,100-109

```

the server can return **a single `206` response** containing multiple MIME parts:

```text
HTTP/1.1 206 Partial Content
Content-Type: multipart/byteranges; boundary=RangeBoundary42
ETag: "file-v7"

--RangeBoundary42
Content-Type: application/octet-stream
Content-Range: bytes 0-9/1000

[10 bytes at positions 0..9]
--RangeBoundary42
Content-Type: application/octet-stream
Content-Range: bytes 100-109/1000

[10 bytes at positions 100..109]
--RangeBoundary42--
```

This is a **structural display diagram**, not a complete HTTP byte stream; bracketed lines are not file bytes and framing is omitted. MIME multipart on the wire uses **CRLF** and valid delimiter syntax. A real `multipart/byteranges` response must match its `Content-Type` boundary.

### 5.1. Ranges Live in **Part Headers**

In a multi-part response:

- **Response-level `Content-Type`** is `multipart/byteranges; boundary=...`.
- **Each part** carries `Content-Range` for its own slice.
- Each part may carry `Content-Type` describing the selected representation's media type.
- **The response must not place a single outer `Content-Range` covering the whole multipart** as if it were one contiguous byte slice.
- `Content-Length`, if present, must count the **entire multipart response body**, including delimiters, CRLFs, part headers, and data bytes—not just 10 + 10.

### 5.2. Completely Different from `multipart/form-data` Uploads

| `multipart/form-data` | `multipart/byteranges` |
|---|---|
| Usually a **request body** when users upload forms/files. | A **response body** when the server serves multiple byte ranges. |
| Each part usually carries `Content-Disposition: form-data; name="file"; filename="..."`. | Each part carries **`Content-Range`** identifying byte offsets. |
| Parts are **form fields**. | Parts are **slices of a single selected representation**. |
| `filename` is caller-declared metadata. | Download filename, if any, usually lives on **response-level** `Content-Disposition`, not form field parts. |
| Goal is parsing fields/files. | Goal is assembling or reading byte slices at exact offsets. |

**The boundary here is purely MIME framing**, not a substitute for `Content-Range` and not a "partial upload."

### 5.3. Servers Can Coalesce or Reject Multi-Range Requests

A client requesting hundreds of tiny ranges can trigger heavy CPU, numerous part headers, and random I/O. HTTP permits servers to enforce policies on multi-range requests, coalesce overlapping/close ranges, or ignore Range depending on context.

Clients should not request many ranges merely to probe bandwidth; for ordinary downloads, a **single contiguous range** is easier to verify and has less overhead. When multi-range is genuinely needed, read and validate **each part**, never assuming part order equals requested order.

## 6. `If-Range`: Preventing Byte Splicing Across Versions

Suppose a client has downloaded and saved bytes `0–399` of file version **v7**. While offline, the file on the server updates to **v8**. If the client sends `Range: bytes=400-` and receives bytes from v8, concatenating `v7[0..399] + v8[400..]` produces corrupted data matching **neither version**.

`If-Range` lets the client express: **"If the representation is still the version I have, send the missing part; if it changed, send the full representation."**

### 6.1. Strong ETag and Resume Requests

On the initial GET, the server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
ETag: "file-v7"
Content-Length: 1000

[1000 bytes, but connection drops after receiving 400 bytes]
```

The client holds the **verified** first 400 bytes of v7 and requests:

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Range: "file-v7"

```

If the selected representation still matches **strong ETag** `"file-v7"`, the server can return:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 400-999/1000
Content-Length: 600
ETag: "file-v7"

[remaining 600 bytes]
```

If the representation has changed:

```http
HTTP/1.1 200 OK
ETag: "file-v8"
Content-Length: 1000

[all bytes of v8]
```

The client must **replace** the temp file upon receiving full `200`, never appending v8 onto v7's prefix.

### 6.2. Strong ETag vs. Weak ETag

Two forms:

```http
ETag: "file-v7"
ETag: W/"file-v7"
```

are **two distinct example values**, never sent together as conflicting `ETag`s in a real response. `W/` marks a **weak validator**. For `If-Range` using an entity-tag, the client **must not generate `If-Range` containing a weak ETag**; comparison uses strong comparison.

Weak ETags are useful for semantic-equivalence caching, yet **do not guarantee identical bytes** when resuming an interrupted download. For reliable byte-stream resumption, require strong validators or a dedicated manifest/checksum protocol.

### 6.3. `If-Range` Can Also Carry an HTTP-Date

`If-Range` can contain an **HTTP-date** instead of an ETag when no entity-tag is available and the date is a sufficiently strong validator per HTTP rules. However, clock precision, how resources are generated, and rapid updates within the same second can prevent dates from guaranteeing byte identity.

**Prefer a stable strong ETag** whenever possible. Never build `If-Range` from an arbitrary `Last-Modified` assuming absolute version identity. The server must evaluate validators per HTTP rules; if mismatched, send the full representation instead of a mismatched slice.

### 6.4. `If-Range` vs. `If-None-Match`

| Field | Goal |
|---|---|
| `If-None-Match: "v7"` | "If the representation has not changed, return `304` instead of the full body." |
| `If-Match: "v7"` | Requires strong match; typically prevents lost updates/overwrites. |
| `If-Range: "v7"` + `Range` | "If v7 matches, return the requested slice; otherwise return the whole thing." |

Never substitute `If-None-Match` for `If-Range` in a file-append algorithm. When `If-None-Match` matches, `304` carries no content and does not supply the missing bytes to complete a temp file.

### 6.5. Precondition Evaluation Order

Servers must evaluate normal request preconditions first; `Range` is applied only when a GET without `Range` would have produced `200`. Thus, a request carrying `Range` can still result in `304 Not Modified` or `412 Precondition Failed` due to other conditions. **Never write clients assuming `Range` requests can only return `200`, `206`, or `416`.**

## 7. "File Bytes" or "Selected Representation Bytes"?

This is a subtle source of bugs during resumption.

### 7.1. Ranges Apply to the Selected Representation

An endpoint might serve:

- An **identity** copy (no content coding);
- A copy with **`Content-Encoding: gzip`**;
- Multiple media types per `Accept` (e.g., JSON/CSV);
- Multiple languages per `Accept-Language`.

Per HTTP, byte ranges apply to the **selected representation**. When content coding is applied, byte positions refer to the **content-encoded representation**, not the bytes after client-side decompression.

Example:

```http
GET /docs/guide.txt HTTP/1.1
Host: docs.example.test
Accept-Encoding: gzip
Range: bytes=0-99

```

If the server selects a gzip representation, `bytes=0-99` refers to the **first 100 bytes of the gzip representation**, not 100 characters or 100 decompressed text bytes.

**Never splice gzip bytes with identity bytes.** They are completely different byte sequences even if they decode to the same text.

### 7.2. `Accept-Encoding: identity` When Downloading Original Bytes

A client wanting the exact raw file bytes can send:

```http
GET /files/archive.zip HTTP/1.1
Host: api.example.test
Accept-Encoding: identity
Range: bytes=500-
```

This expresses a preference for **no additional content coding**. Still, the client must **inspect the actual response**: `Content-Encoding`, `Content-Range`, `ETag`, and saved bytes. Never treat sending `identity` as proof that every CDN/proxy sent the exact stored bytes untouched.

A ZIP file with `Content-Type: application/zip` does **not** automatically require `Content-Encoding: gzip` just because ZIP is compressed; file format and content coding are separate layers.

### 7.3. HTTP Libraries May Auto-Decompress

Some HTTP clients decompress gzip/br automatically depending on API/configuration. If a client writes **decompressed** bytes to disk while calculating `Range` offsets against **compressed** bytes, resumption breaks.

With `curl`, `--compressed` requests compression and can auto-decompress on receipt, so use care when pairing it with partial-byte saving. Verify how your library saves/decodes bytes, select a consistent representation, and check checksums/validators.

### 7.4. `Content-Length` in `206`

For a single-range response, `Content-Length` (if present) reflects the **response content** byte count sent. For multi-range responses, it includes **MIME overhead**. When `Content-Encoding` applies, it reflects the encoded content bytes transmitted.

Never mistake `Content-Length` of a `206` for the **total resource size**: the total size (when known) appears after `/` in `Content-Range` or in separate metadata.

## 8. Caching and Range: What Is Stored, and When Can Slices Be Combined?

HTTP caches can store and reuse partial responses under HTTP Caching rules, provided combining multiple slices ensures they belong to the **exact same representation**.

### 8.1. Caches Must Never Mix Two Versions

Suppose:

```text
Cache A has bytes 0–499 of ETag "file-v7"
Cache B has bytes 500–999 of ETag "file-v8"
```

They must not be combined into a 1,000-byte file. Matching resource name and total length does not prove bytes belong to the same version. When combining partial responses, caches must enforce validator rules; **strong validators** play a key role in combining slices.

### 8.2. `Vary` and Representation Selection

If the origin varies representations by `Accept-Encoding` or `Accept`, responses may need appropriate `Vary`:

```http
HTTP/1.1 206 Partial Content
Content-Type: text/plain; charset=utf-8
Content-Encoding: gzip
Vary: Accept-Encoding
Content-Range: bytes 0-99/640
ETag: "gzip-v3"

```

This is an **illustrative headers snippet**; a real `206` must also include the matching byte content for the slice. A cache must not use partial bytes of `gzip-v3` to complete an identity copy.

### 8.3. Private Files and Shared Caches

User-specific downloads require authentication and cache policy:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice.pdf"
Cache-Control: no-store
Content-Range: bytes 0-99/1000

```

`no-store` forbids caches from storing the request/response per rules, suitable for sensitive documents when policy requires it. `private` and `public` carry distinct semantics. **`206` does not make data public**, and `Content-Disposition: attachment` does not stop a CDN from caching.

### 8.4. `304 Not Modified` Pertains to Caching, Not an "Empty Range"

`304` carries no response content. It updates cache metadata/validators for a stored representation per HTTP rules. Clients must never interpret `304` as "the server sent the remaining bytes"; completing a partial file requires knowing which bytes are missing and having a consistent validator.

## 9. Safe Client-Side Resumption Algorithm

A practical download client should persist **metadata alongside the temp file**, rather than relying solely on a `.part` file and guessing versions.

Example state:

```json
{
  "url": "https://api.example.test/v1/files/f-42/download",
  "representation": "identity",
  "etag": "\"file-v7\"",
  "expectedTotalBytes": 1000,
  "verifiedPrefixBytes": 400,
  "temporaryFile": "f-42.part"
}
```

This is an **application-defined metadata format**, not an HTTP request/response. Temp file paths on the client device must be managed safely; never use an unvalidated `filename` from the server as a freeform local path.

### 9.1. Recommended Steps

1. **Initial GET** over HTTPS, with authentication/permissions if needed; write bytes to a temp file. Record final URL, media type, content coding, strong ETag, and total length if advertised.
2. When the network drops, **count the exact number of successfully written and verified bytes**. Never treat a UI progress bar count as a guarantee everything was flushed to disk.
3. With a valid strong validator, send `Range: bytes=N-` and `If-Range: "<ETag>"`; preserve the same representation selection (e.g., `Accept-Encoding: identity`).
4. On **`206`**, confirm `Content-Range` starts at **N**, total length matches, ETag/content coding match, and body byte count matches; only then append at the returned position.
5. On **`200`**, treat it as a **new full representation**: write to a fresh temp file or truncate properly; never append onto old data.
6. On **`416`**, inspect `Content-Range: bytes */N` and the validator. Even if the local file already matches the total size, **still verify integrity**; never declare completion from status alone.
7. On **`304`**, auth errors, redirects, or transport failures, handle per their distinct meanings; never write an error JSON body into the file being downloaded.
8. Once all bytes are present, verify total size/digest/manifest if supported by the contract; only then **rename/commit** the temp file to the final file.

```mermaid
flowchart TD
    A["Have N verified saved bytes"] --> B["GET + Range: bytes=N- + If-Range: strong ETag"]
    B --> C{"Status?"}
    C -->|"206"| D["Check Content-Range, validator, coding, byte count"]
    D --> E{"Does slice match offset/version?"}
    E -->|"Yes"| F["Append/write at offset, verify integrity"]
    E -->|"No"| G["Discard unsafe partial, restart or fail"]
    C -->|"200"| H["Full representation: replace temp file"]
    C -->|"416"| I["Compare length/validator; may be complete or wrong offset"]
    C -->|"304 / 4xx / 5xx"| J["Handle per status, do not append"]
    C -->|"No HTTP response"| K["Transport error: keep verified partial, bounded retry"]
```

### 9.2. Why "Bytes on Disk" Is Not Enough

A temp file of N bytes might:

- Contain bytes from an older version;
- Contain bytes auto-decompressed by the HTTP client;
- Have been partially overwritten by two concurrent processes;
- Contain an HTTP error body because the client skipped checking status;
- Be corrupted due to an interrupted write before the filesystem finished.

Therefore, clients should store the **validator**, **representation selection**, and **verification state**, lock the temp file against concurrent writers, and verify checksums when provided. `Content-Length` and ETags assist comparison yet do not replace integrity checks when high assurance is needed.

### 9.3. If the Server Does Not Support Range

The system can still download via `200 OK`. Clients must re-download the full file, or design an **API splitting content into separate objects/segments** if data volume and UX demand it. A client cannot force an HTTP origin to support `206` merely by adding a `Range` header.

## 10. `curl` Practice: Observing Exact Bytes in Requests and Responses

These commands use a **hypothetical authorized test endpoint** at `http://localhost:8080/files/example.bin` or a lab environment. Never run heavy load or abusive multi-range tests against third-party services. An ideal test fixture is a stable binary file of known size on a Range-capable server.

### 10.1. Requesting the First 100 Bytes

```bash
curl --http1.1 \
  --range 0-99 \
  --dump-header - \
  --output ./first-100.bin \
  'http://localhost:8080/files/example.bin'
```

`--range 0-99` (equivalent to `-r 0-99`) requests `bytes=0-99`; `--dump-header -` prints response headers to stdout, while `--output` writes **only the response body** to disk. Verify whether the server returns **`206`** and `Content-Range: bytes 0-99/...`.

**Never combine `-i` with `--output ./first-100.bin` expecting clean binary bytes**: depending on invocation, including headers in the output file corrupts the file content. Use `-D -` or a separate header file.

### 10.2. Requesting from an Offset to the End

```bash
curl --http1.1 \
  -r 400- \
  -D - \
  -o ./tail-from-400.bin \
  'http://localhost:8080/files/example.bin'
```

If the file is 1,000 bytes and the server returns `206` with `Content-Range: bytes 400-999/1000`, the body is **600 bytes**. However, if the server returns `200`, `tail-from-400.bin` may contain **all 1,000 bytes**, not 600. Read the response status before splicing.

### 10.3. Requesting the Last N Bytes

```bash
curl --http1.1 \
  -r -200 \
  -D - \
  -o ./last-200.bin \
  'http://localhost:8080/files/example.bin'
```

`-r -200` expresses the suffix range `bytes=-200`. For a file shorter than 200 bytes, a valid `206` response can contain the whole file. Do not misread this as "from byte 200."

### 10.4. Sending `If-Range` with a Strong ETag

```bash
curl --http1.1 \
  -H 'Range: bytes=400-' \
  -H 'If-Range: "file-v7"' \
  -H 'Accept-Encoding: identity' \
  -D - \
  -o ./resume-response.bin \
  'http://localhost:8080/files/example.bin'
```

This command **only saves the response into a separate file**. Building a full downloader requires logic checking `206`/`200`, `Content-Range`, ETag, and coding before deciding to append or truncate. Never blindly run `cat` to join temp files without verification.

### 10.5. Multi-Range

```bash
curl --http1.1 \
  -H 'Range: bytes=0-9,100-109' \
  -D - \
  -o ./two-ranges.body \
  'http://localhost:8080/files/example.bin'
```

If the server returns `Content-Type: multipart/byteranges`, the output file contains **the entire MIME structure**, not just 20 raw data bytes. Never concatenate a multipart body directly into a binary file without parsing parts and `Content-Range`.

### 10.6. Requesting Beyond Total Length

```bash
curl --http1.1 \
  -r 2000-2999 \
  -D - \
  -o ./range-error-body.txt \
  'http://localhost:8080/files/example.bin'
```

For a 1,000-byte file, the response **may** be `416` with `Content-Range: bytes */1000`. Yet the client must handle the possibility of a **full `200`** if the server ignores Range, or another error depending on the situation. Never judge success solely from the output filename.

### 10.7. HEAD and `Accept-Ranges`

```bash
curl --http1.1 -I \
  'http://localhost:8080/files/example.bin'
```

HEAD inspects metadata like `Content-Type`, `Content-Length`, `ETag`, and `Accept-Ranges` **without downloading response content**. Omitting `Accept-Ranges` does not prove Range is unsupported; test with an actual Range GET when needed.

### 10.8. Do Not Blindly Trust Redirects or Download Filenames

When using `curl -L` to follow redirects, inspect the **final URL**, especially when redirected to object storage/signed URLs. Never accidentally forward tokens/cookies to an untrusted origin. `Content-Disposition` only suggests a download name; it is neither a storage key nor proof of a verified file.

## 11. Java `HttpClient`: Constructing Range Requests

Java 11+ provides `java.net.http.HttpClient` for sending HTTP requests. The example below intentionally loads a **small slice** into memory for easy inspection:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class RangeProbe {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder(
                        URI.create("http://localhost:8080/files/example.bin"))
                .header("Range", "bytes=0-99")
                .header("Accept-Encoding", "identity")
                .GET()
                .build();

        HttpResponse<byte[]> response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());

        System.out.println("Status = " + response.statusCode());
        System.out.println("Content-Range = "
                + response.headers()
                        .firstValue("Content-Range")
                        .orElse("(none)"));
        System.out.println("Body bytes = " + response.body().length);
    }
}
```

If the server returns `206` for 0–99, it typically prints `Body bytes = 100`. If the server returns `200`, `ofByteArray()` reads the **full response body**, which could be huge. Thus, this sample is suited only for **test servers and small files**; production downloaders require streaming/temp files, size caps, timeouts, retries, and metadata checks before appending.

### 11.1. Do Not Check Only `statusCode() == 206`

When building a real downloader:

1. Parse `Content-Range` with a proper parser, checking unit, start/end/total, and numeric bounds.
2. Compare against the missing offset, validator, and response `Content-Encoding`.
3. Prevent writing to the file if the response is error JSON or an unexpected media type.
4. On `200`, replace the temp file rather than appending.
5. For large files, use `BodyHandlers.ofFile` or appropriate streaming while still checking status **before committing final data**.
6. Never publish the completed file until byte count and integrity checks pass.

`HttpClient` supports HTTP/2 depending on configuration/conditions, yet **Range semantics do not change across HTTP versions**.

## 12. Spring Boot / Spring MVC: Returning a Range-Capable Resource

On the Java server side, Spring MVC can handle HTTP byte-range requests for certain `Resource`/`ResponseEntity<Resource>` return types when configured and backed by an eligible resource. Still, **not every controller returning a byte stream automatically gets Range support**.

### 12.1. Illustrative Controller for an Authorized Resource

```java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record StoredDownload(
        Path serverControlledPath,
        String safeAsciiFilename,
        MediaType verifiedMediaType,
        String strongEtag) {
}

@RestController
@RequestMapping("/v1/files")
class DownloadController {
    private final FileCatalog files;

    DownloadController(FileCatalog files) {
        this.files = files;
    }

    @GetMapping("/{id}/download")
    ResponseEntity<Resource> download(@PathVariable String id) {
        // Service must authenticate caller and check permissions by file ID.
        // Path must never come directly from URL or caller-sent filename.
        StoredDownload asset = files.findAuthorizedDownload(id);
        Resource resource =
                new FileSystemResource(asset.serverControlledPath());

        ContentDisposition disposition = ContentDisposition
                .attachment()
                .filename(asset.safeAsciiFilename())
                .build();

        return ResponseEntity.ok()
                .contentType(asset.verifiedMediaType())
                .header(HttpHeaders.CONTENT_DISPOSITION,
                        disposition.toString())
                .header(HttpHeaders.ACCEPT_RANGES, "bytes")
                .header(HttpHeaders.ETAG, asset.strongEtag())
                .body(resource);
    }
}
```

`FileCatalog` is a **hypothetical application service**, not a built-in Spring class. `findAuthorizedDownload` must enforce object-level authorization, prevent path traversal/symlinks, verify the file exists and is readable, and provide a **strong ETag reflecting the bytes of the selected representation**. Never populate `safeAsciiFilename` from unvalidated raw input.

**Caveats of this example:** Spring MVC supports Range for `Resource` when eligible (usually requiring a `Resource` with known length and repeatable access—**not a single-use `InputStreamResource`**). With `ResponseEntity<Resource>`, the initial status must be `200` for the framework's automatic Range support to engage. Verify your **Spring Framework/Spring Boot version**, servlet stack, message converters, and actual `If-Range`/ETag behavior; this snippet does not guarantee every container handles all multi-range variants accurately out of the box.

### 12.2. Why Not Hardcode Status `206` Yourself?

A controller usually only knows it **located the resource**, not whether the client's Range is valid or satisfiable. When relying on framework Range handling, let the framework compute `206`, `Content-Range`, byte count, and `416` where supported. Never write:

```java
// WRONG unless you actually slice the data and populate Content-Range.
return ResponseEntity.status(206)
        .body(resource);
```

`206` does not mean "file download succeeded anyway"; it asserts the response carries **a specific slice of the selected representation**. Returning the whole file under `206` or omitting range metadata causes clients to assemble corrupted files.

### 12.3. Approaches That Do Not Support Range Automatically

| Return style | What to verify |
|---|---|
| `ResponseEntity<Resource>` with `FileSystemResource` | Whether your Spring MVC version and converter apply Range/`Content-Range`. |
| `ResponseEntity<byte[]>` | Never assume automatic Range handling just because it is a byte array. |
| `InputStreamResource` | Typically unsuitable for automatic Range needing length/re-reads; streams may be single-read. |
| `StreamingResponseBody` | Requires custom Range logic unless another layer handles it. |
| Server/CDN serving files directly | Verify which layer owns Range and validators so two layers do not conflict. |

If you need explicit control over range serving, explore Spring's `HttpRange` and `ResourceRegion` along with `ResourceRegion`-capable converters rather than slicing raw headers with `split("-")`. For multi-range requests, limits and `multipart/byteranges` handling must be consistent.

### 12.4. Single-Range Arithmetic (Illustrative, Not a Complete HTTP Parser)

For a representation of length `total`, once a library has parsed a **valid byte range**:

```text
If total == 0:
    no bytes can be served

If request is "start-end":
    if start >= total: unsatisfiable
    if end < start: malformed
    actualEnd = min(end, total - 1)
    actualLength = actualEnd - start + 1

If request is "start-":
    if start >= total: unsatisfiable
    actualEnd = total - 1
    actualLength = total - start

If request is "-suffix":
    if suffix == 0: unsatisfiable
    actualLength = min(suffix, total)
    actualStart = total - actualLength
    actualEnd = total - 1
```

This is **pseudocode explaining the arithmetic**, omitting quoted input syntax, overflow, multi-range, `If-Range`, conditional requests, content coding, caching, and stream errors. **Never deploy this directly as a production HTTP server parser.** Rely on maintained libraries and boundary tests.

### 12.5. Validators and Files Mutating Mid-Stream

If an ETag is computed at the start while the file gets overwritten mid-transfer, the response can contain bytes that no longer match the validator. Serve **immutable/versioned objects** or use snapshots/read locks so content, length, and ETag remain consistent throughout the response.

An `ETag` derived solely from filename or size can be weak or misleading: two files can share the same size with different bytes. `strongEtag` in the example must represent the **exact bytes of the representation** per contract, including content-coding variants.

## 13. Proxies/CDNs, Connection Errors, and Multi-Hop Consistency

A Range GET can traverse:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN / Edge
    participant O as Origin / Java
    C->>E: GET + Range: bytes=400- + If-Range: "v7"
    alt Edge holds the same valid representation
        E-->>C: 206 + Content-Range + bytes
    else Needs origin
        E->>O: Forward request / revalidate per cache policy
        O-->>E: 206 or 200/416/304
        E-->>C: Final HTTP response with valid semantics
    end
```

CDNs can serve slices from cache, coalesce cached slices, or forward to origin depending on product/configuration. Some reverse proxies lack multi-range support, buffer bodies, or alter content coding. **Never assume the backend directly produced every `206`**; logs and `Via`/`Cache-Status` (when present) aid observability, yet must be cross-checked against actual routing and config.

### 13.1. Range Across HTTP/1.1, HTTP/2, and HTTP/3

`Range`, `Content-Range`, and `Accept-Ranges` have the **exact same HTTP semantics** in HTTP/1.1, HTTP/2, and HTTP/3. What differs is **framing/transport**:

| Aspect | HTTP/1.1 | HTTP/2/HTTP/3 |
|---|---|---|
| Sending response content | HTTP/1.1 message framing; chunked when valid. | DATA frames on streams; no HTTP/1.1 chunked coding. |
| Range request | `Range: bytes=...` | Same header semantics. |
| Partial response | `206` + `Content-Range` | Same status and field semantics. |
| Multi-range | `multipart/byteranges` in body | Still `multipart/byteranges` in content. |
| Timeout / stream error | TCP/TLS or HTTP/1.1 framing failures | Stream reset / QUIC / connection failure per protocol. |

Never confuse **HTTP DATA frames** with **byte ranges**: a DATA frame is not "byte range 0–999" per `Content-Range`. Framing into frames is a transport detail; Range describes offsets within a representation.

### 13.2. When the Client Receives No Final HTTP Response

If the network drops or TLS fails, the client may **have no status code** to inspect. It should retain verified bytes and validator metadata if applicable, then perform bounded retries with backoff. Never fabricate a `500` or assume the server returned `206` when full headers never arrived.

### 13.3. Server Sent `206` Yet Stream Fails Mid-Body

Once status and headers are committed, the server cannot validly turn that response into a `500` with error JSON. The client may see a truncated body, fewer bytes than `Content-Length`, or a stream reset. A downloader must **count bytes actually saved**, never trusting `Content-Length` or expected progress alone.

## 14. Security and Limits When Serving Range

### 14.1. Range Does Not Grant Access Permissions

The server must authenticate and authorize access to the **entire resource**, including Range requests:

```http
GET /v1/tenants/t-99/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=0-99
Authorization: Bearer TOKEN_REDACTED

```

A user not authorized to download the full file **must not receive the first 100 bytes** merely by sending `Range`. Knowing a filename, ETag, or seeing `Accept-Ranges` is not a credential.

### 14.2. Never Access Storage Using a Caller-Declared Path

Never write:

```java
// Unsafe: client controls filesystem path directly.
Path path = uploadDir.resolve(request.getParameter("filename"));
```

Instead, accept a resource ID, check tenant/object permissions, resolve to a server-controlled storage key, prevent path traversal/symlink races, and serve the right representation. `Range` affects only the **byte slice of an authorized object**, never which object is selected.

### 14.3. Limit Abusive Multi-Range Requests

A client can request hundreds of tiny, overlapping, or out-of-order intervals. That amplifies MIME overhead, random I/O, and CPU load. Servers can:

- Cap **range count** or total bytes/overhead per request.
- Ignore Range and return full `200` when semantically appropriate.
- Coalesce overlapping or adjacent ranges per rules.
- Reject abusive range sets within protocol capabilities and policy.
- Enforce rate limits, timeouts, authentication, and quotas.

Limits must be tested across **origin and CDN**; never allow a range endpoint to become an I/O amplification vector.

### 14.4. Safe Parsing for Huge Numbers and Negative Intervals

Never parse `Range` by naively converting substrings to `int` or splitting without handling overflow, whitespace, multi-range lists, and syntax rules. A field like:

```http
Range: bytes=999999999999999999999999999-
```

can overflow standard integer types. Servers need an HTTP range parser safe enough to **reject or handle cleanly** without overflowing or allocating dangerous amounts of memory.

### 14.5. Avoid Disclosing Unnecessary Metadata

A `416` or `206` response can reveal file length. For sensitive resources, emit metadata only after **checking authorization**. An API hiding object existence may return `404` to unauthorized callers, remaining consistent and avoiding obvious side channels.

## 15. Diagnostic Matrix When Range Does Not Behave as Expected

| Symptom | Hypothesis to check | Action |
|---|---|---|
| Sent `Range` yet received `200` | Server ignored Range, `If-Range` mismatched, or CDN handled differently. | Treat as full file; check ETag/`Content-Encoding` and routing. |
| `206` yet body lacks expected byte count | Server clamped end, multi-range, content coding, or transmission cut off. | Read actual `Content-Range` and count bytes. |
| `416` during resume | Offset past current file, file changed/shorter, local metadata inconsistent. | Inspect `Content-Range: bytes */N`, ETag, and local size. |
| `304` when client needed remaining bytes | `If-None-Match`/conditional GET produced `304` before Range. | Use `If-Range` appropriately; never append `304`. |
| Two ranges return a MIME body larger than combined file bytes | Includes `multipart/byteranges` overhead. | Parse part headers/boundaries; do not treat body as raw file. |
| Resumed download corrupted after proxy | Proxy changed content coding, version, or ETag. | Keep selected representation, validator, and `Vary` consistent. |
| `Accept-Ranges` absent | Server did not advertise support. | Try Range if permitted; rely on actual response status. |
| HEAD returns no bytes | Normal HEAD semantics. | Send GET with Range to fetch bytes. |
| File has weak ETag `W/"..."` | Unsuitable for `If-Range` byte splicing. | Use a strong validator or restart download. |
| Downloaded file contains error JSON | Client ignored `401`/`403`/`404` and wrote body anyway. | Check status/media type before committing. |
| Client asked for 100 bytes yet saved headers too | Used `curl -i` with output file or broken parser. | Use `-D -` and `-o` to separate headers from body. |
| Range returns error with no backend logs | Edge/CDN/proxy rejected upstream. | Trace across hops and inspect request limits. |
| Offsets align yet file won't open | Spliced different versions/codings, missing bytes, or unflushed write. | Check ETag, digest, body length, and representation. |
| Server responds slowly to multi-range | Random I/O or excessive MIME parts. | Cap ranges, inspect storage/CDN, optimize streaming. |
| Browser fetches multiple slices automatically | Media player or download manager seeking. | Observe `Range` and `206` in network traces. |
| No HTTP status | TLS/DNS/timeout/stream reset. | Distinguish transport failure from `416`/`500`. |

### 15.1. Short Investigation Procedure

1. Verify **GET method**, URI, identity, and object permissions.
2. Record the exact **`Range`** value and how the client computed the offset.
3. Inspect the **final status** (not just `Accept-Ranges`).
4. On `206`, parse **`Content-Range`** and check single-range vs. multi-range.
5. Verify `ETag`/`If-Range` and the state of the local partial file.
6. Compare `Content-Encoding`, `Vary`, and media type across requests.
7. Check actual received bytes, HTTP framing/transport, and CDN/cache behavior.
8. Never share tokens, signed URLs, sensitive filenames, or raw response bodies when debugging.

## 16. Practice Exercises and Answers

### Exercise 1 — Why Is `0-99` 100 Bytes?

A file has 1,000 bytes; the client sends `Range: bytes=0-99`. How many bytes are requested?

**Answer:** **100 bytes**, because the range includes both byte 0 and byte 99: `99 − 0 + 1 = 100`.

### Exercise 2 — Open-Ended Range

A file is 1,000 bytes long; request `Range: bytes=400-`. If served as a single range, what are the slice and byte count?

**Answer:** **Bytes 400–999**, totaling **600 bytes**.

### Exercise 3 — Suffix Range

A file is 1,000 bytes long; request `Range: bytes=-200`. Which bytes are served?

**Answer:** **Bytes 800–999**, the last 200 bytes. Distinct from `bytes=200-`.

### Exercise 4 — Suffix Longer Than File

A file is 150 bytes long; the client sends `Range: bytes=-200`. Must it return `416`?

**Answer:** No. A 200-byte suffix exceeds the file length, yet can be satisfied with **all 150 bytes** in a `206`, or the server may ignore Range and return `200`.

### Exercise 5 — Client Requests Past the Last Byte

A 1,000-byte representation, request `bytes=900-1200`. What `Content-Range` can a valid `206` return?

**Answer:** **`Content-Range: bytes 900-999/1000`**, with a 100-byte body. The server clamps the upper bound to the actual length.

### Exercise 6 — No Satisfiable Bytes

A 1,000-byte file, request `Range: bytes=2000-2999`. What header can `416` include to report the length?

**Answer:** **`Content-Range: bytes */1000`**. That reports the current length, not a served interval.

### Exercise 7 — `200` After `Range`

A client has the first 400 bytes, sends `bytes=400-`, yet receives `200 OK` and the full file body. May it append?

**Answer:** **No.** `200` means the server returned the full selected representation. The client must treat it as a restart/overwrite, never appending onto the old partial.

### Exercise 8 — `Accept-Ranges` Absent

A HEAD response omits `Accept-Ranges`. Is GET `Range` guaranteed to be unsupported?

**Answer:** No. Absence does not prove lack of support. Test with an actual GET Range and check the status.

### Exercise 9 — `Range` on POST

A client sends a POST body with `Range: bytes=0-99` to "upload the first 100 bytes." Does HTTP automatically interpret this as a partial upload?

**Answer:** **No.** `Range` is defined for GET and does not create resumable uploads. A dedicated part-upload protocol/endpoint is required.

### Exercise 10 — `Content-Length` in `206`

A `206` response has `Content-Range: bytes 400-999/1000`. For a single range with no overhead, what can `Content-Length` equal?

**Answer:** **600 bytes**. The total representation is 1,000 bytes, not the response length.

### Exercise 11 — Multi-Range Multipart

A client requests `0-9,100-109` and receives `multipart/byteranges`. Can the whole body be concatenated directly into 20 bytes of the original file?

**Answer:** No. The body contains **boundaries, part headers, and `Content-Range`**; parse each part and place bytes at the right offsets.

### Exercise 12 — Multipart Download vs. Upload

Does `multipart/byteranges` need `Content-Disposition: form-data; name="file"` on each part?

**Answer:** No. That format represents **multiple slices of a representation in a response**, not a form upload. Each part uses an appropriate `Content-Range`.

### Exercise 13 — Strong vs. Weak ETag

A server returns only `ETag: W/"v7"`. Should the client use `If-Range: W/"v7"` to safely splice bytes?

**Answer:** **No.** `If-Range` with an entity-tag requires a **strong validator** and must not be constructed from a weak ETag. To ensure identical bytes, use a strong ETag or another integrity/version mechanism.

### Exercise 14 — File Changed During Resume

A client saved 400 bytes of v7 and sends `Range: bytes=400-` + `If-Range: "v7"`; the server returns `200` with v8. What must the client do?

**Answer:** **Discard the v7 partial for splicing**, save the full v8, update the validator, and verify. Never append the `200` v8 body onto the v7 partial.

### Exercise 15 — `If-None-Match` vs. `If-Range`

A request carries `If-None-Match: "v7"` and `Range`, and the server returns `304`. Are there any new bytes to complete the temp file?

**Answer:** No. `304` carries no response content. To fetch missing bytes of the same version, consider `If-Range` with a strong validator and handle statuses properly.

### Exercise 16 — Gzip and Byte Offsets

A client saved the first 500 bytes of an identity representation, then on resume the server selects a gzip representation. Can it splice at offset 500?

**Answer:** No. Byte ranges are computed on the **selected representation**, and gzip bytes differ from identity. Maintain consistent coding/validators or restart.

### Exercise 17 — Empty Resource

A file has 0 bytes. A client sends `Range: bytes=0-0`. Is there a byte 0 for the server to return?

**Answer:** No. An empty file has no bytes; the server can return `416` with `Content-Range: bytes */0` or ignore Range and return an empty `200`.

### Exercise 18 — Range and Access Permissions

A user is unauthorized to download file `f-42` yet tries `Range: bytes=0-10`. May the first 11 bytes be served?

**Answer:** **No.** Range does not bypass auth; the server must enforce object-level authorization before serving any bytes or sensitive metadata.

### Exercise 19 — Does HEAD Download Bytes?

A client sends HEAD and receives `Content-Length: 1000`. Does the server send a 1,000-byte body afterward?

**Answer:** No. A HEAD response **has no content**; `Content-Length`, if present, describes the content length that a matching GET would send.

### Exercise 20 — Range and HTTP Versions

A client uses HTTP/2 while the origin uses HTTP/1.1 behind a proxy. Must the proxy translate Range into another protocol?

**Answer:** No. `Range`/`Content-Range` preserve HTTP semantics across versions; the proxy translates framing/headers per protocol without altering byte-offset meanings.

### Exercise 21 — Server Slices Right Bytes with Wrong ETag

An origin returns `206` with bytes of the new file while keeping the strong ETag of the old file. What is the risk?

**Answer:** Clients/caches may assume both slices belong to the same representation and **splice a corrupted file**. Validators must match the actual bytes of the selected representation.

### Exercise 22 — No Status Received

A client downloads 200 bytes, then hits a TLS/transport reset before receiving full headers for the next request. May it conclude the server returned `416`?

**Answer:** No. This may be a transport failure **with no HTTP status**. Retain verified bytes, investigate the connection, and retry under bounded policy.

## 17. Checklist for Semantically Correct Range Implementation

| Verification question | Desired outcome |
|---|---|
| Is the endpoint a GET on a clearly defined representation? | Never use Range as an upload protocol. |
| Handled `start-end`, `start-`, and `-suffix`? | 0-based, inclusive arithmetic with proper bounds. |
| Handled empty resources and out-of-bounds offsets? | No overflow; `416`/`200` per rules. |
| Distinguished `206`/`200`/`416`/`304`? | Client handles each status distinctly; never appends blindly. |
| Does `Content-Range` match body and total length? | Valid start/end/total and exact byte count. |
| Inspected `Accept-Ranges` without over-relying on it? | Used as a capability hint; final status governs. |
| Multi-range bounded with proper MIME parser? | Boundary and per-part `Content-Range`, preventing DoS/ambiguity. |
| Distinguished `multipart/byteranges` from form-data? | Yes; never look for `name="file"` on range downloads. |
| Strong validator used for resume when needed? | ETag accurately reflects selected representation bytes. |
| `If-Range` handles strong validation and fallback? | On version mismatch, full `200` returned and client restarts. |
| Conditional GET/`304` evaluated before Range? | Yes; never treat `304` as a partial response. |
| `Content-Encoding` kept consistent? | Never mix gzip/identity bytes or different variants. |
| Cache/`Vary` preserves representation identity? | Never combine slices from different ETags/variants. |
| Policy defined for private files? | Object-level auth, suitable `Cache-Control`, no careless size leaks. |
| Same semantics across HTTP/1.1–HTTP/3? | Yes; only framing/transport differs. |
| Backend file stable while streaming? | Content, length, and ETag remain unchanged during a response. |
| Spring `Resource` Range support tested on real version? | Integration tests for `206`, `416`, multi-range, `If-Range`. |
| Client uses temp files and integrity verification? | Byte count, validator, digest when needed, commit after completion. |
| Bounded range counts and concurrent I/O? | Protects against multi-range abuse, rate limits, timeouts. |
| Tested across both origin and CDN? | Logs/status per response hop and content coding checked. |
| `curl` examples separate headers and body? | `-D -`, `-o`; never write headers into binary output. |
| Distinguished HTTP errors from transport failures? | Yes; never fabricate a status if no final response arrived. |

## Summary

**`Range` is a GET request field asking for part of a selected representation.** `bytes=0-99` means the first 100 bytes; `bytes=500-` means 500 to the end; `bytes=-200` means the last 200 bytes. When serving a range, servers use **`206 Partial Content`** and **`Content-Range`**; when unsatisfiable they may use **`416`**; when ignoring Range or when `If-Range` mismatches they may return **`200 OK`** with the full representation.

**Safe resumption is more than concatenating bytes.** Clients must verify status, offset, total length, **strong ETag/`If-Range`**, content coding, and temporary file integrity. For multiple ranges, `multipart/byteranges` is a **response** MIME format, distinct from `multipart/form-data` uploads. Every byte slice must respect authorization, caching, resource limits, and consistent HTTP semantics across client, CDN, and origin.

**Reference standards:** RFC 9110 (*HTTP Semantics*: Range Requests, `Content-Range`, `If-Range`, `206`, and `416`); RFC 9111 (*HTTP Caching*: partial content and combining responses); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 2046 (*MIME multipart*). RFC 7233 is the historical range-request specification, now superseded in HTTP semantics by RFC 9110. For Spring MVC `Resource`/`ResourceRegion`, Java `HttpClient`, `curl`, and CDNs, test against the **exact deployed versions and actual selected representations**.
