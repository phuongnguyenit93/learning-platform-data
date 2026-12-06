# 206 Partial Content, Content-Range, and Accept-Ranges

A downloader saves the first 400 bytes of a 1,000-byte resource before the network drops. Once reconnected, it sends `Range: bytes=400-` asking for **just the missing portion**. If the server fulfills the request, the response typically carries status **`206 Partial Content`**, and **`Content-Range`** confirms the start byte, end byte, and total length of the **selected representation**. **`Accept-Ranges`** lets the server advertise supported range units, yet it is **not a promise that every Range request will return `206`**.

These three concepts are closely related, yet answer three different questions:

- **`206 Partial Content`:** "The server is sending **part** of the representation in response to a processed range request."
- **`Content-Range`:** "Which **positions** in which representation is this slice from, and what is the total length if known?"
- **`Accept-Ranges`:** "Which range units does the server **advertise support for** on this resource?"

This lesson belongs to the **Files and Ranges** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module aims to give a complete picture of the HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections, alongside caching, redirects, content negotiation, and transport errors. Here we focus on **interpreting and producing partial-download responses**, verifying byte counts, maintaining client–CDN–origin consistency, and handling resume failures.

After this lesson, you will be able to:

- Explain the exact meaning of a `206` response compared to `200`, `304`, `412`, and `416`.
- Check the syntax of `Content-Range: bytes first-last/total` and `Content-Range: bytes */total`, computing lengths with 0-based byte arithmetic.
- Understand when `Accept-Ranges: bytes`, `none`, or the **absence** of the field is meaningful.
- Parse single-range `206` and multi-range `206 multipart/byteranges` without mistakenly splicing boundaries into file data.
- Apply strong ETags, `If-Range`, `Content-Encoding`, `Vary`, and cache policies for safe resumption.
- Practice using `curl`, Java `HttpClient`, and Spring Boot, including testing tricky edge cases.
- Detect malformed responses, range abuse, and data-leak risks when serving partial files.

## 1. Putting `206`, `Content-Range`, and `Accept-Ranges` in Place

### 1.1. A Single Request–Response Exchange Showing All Three

**Client requests the first 100 bytes:**

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=0-99

```

**Server returns a partial slice:**

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Accept-Ranges: bytes
Content-Range: bytes 0-99/1000
Content-Length: 100
ETag: "file-v7"

[exact 100 bytes of the representation, not shown here]
```

The bracketed line is a **note**, not literally 100 bytes. Over HTTP/1.1, header lines use CRLF; `Content-Length: 100` must match the exact 100 content bytes transmitted on the wire if that field is present.

| Field / status | Level | Sender | Question answered |
|---|---|---|---|
| `Range: bytes=0-99` | Request header | Client | Which byte slice is requested? |
| **`206 Partial Content`** | Response status | Server or intermediary generating the response | Did this response satisfy part of a representation? |
| **`Content-Range: bytes 0-99/1000`** | Response header | Server | Which slice was returned, and how long is the representation? |
| **`Accept-Ranges: bytes`** | Response header | Server | Which range unit is advertised as supported? |
| `Content-Length: 100` | Response header | Server | How many bytes are in the **current response's** content? |
| `ETag: "file-v7"` | Response header | Server | Validator for the selected representation. |

**Key distinction:** `Content-Range` does not replace `Content-Length`; `Accept-Ranges` does not replace `Content-Range`; and **you cannot infer `206` solely from seeing `Accept-Ranges: bytes`**.

### 1.2. Processing Flowchart

```mermaid
flowchart TD
    A["GET /files/f-42 + Range: bytes=..."] --> B["Authenticate, authorize, and select representation"]
    B --> C["Evaluate conditional requests before Range"]
    C --> D{"Would GET without Range return 200?"}
    D -- "No" --> E["304, 412, 401, 403, 404... per conditions"]
    D -- "Yes" --> F{"If-Range present and matching?"}
    F -- "Mismatch" --> G["200: full representation"]
    F -- "Absent / match" --> H{"Does server process Range?"}
    H -- "Ignore" --> G
    H -- "Satisfiable bytes" --> I["206 + Content-Range + exact bytes"]
    H -- "Unsatisfiable / rejected" --> J["416 per rules"]
```

The diagram illustrates **semantics**, not a mandatory step-by-step algorithm every server must execute identically. A server may choose to ignore `Range`; a CDN may serve byte ranges on behalf of the origin. What matters is that the **final response matches the actual transmitted content**.

### 1.3. Byte Offsets Are 0-Based and Inclusive

A representation of `N = 1,000` bytes has valid offsets **0 through 999**. The range `bytes=0-99` has length:

\[
99 - 0 + 1 = 100\ \text{bytes}.
\]

Similarly, `bytes=400-999` spans **600 bytes**. Never use 1-based indexing, and never use Unicode string lengths or filenames to compute offsets. Byte ranges operate on the **bytes of the selected representation**, not PDF lines, CSV characters, or video frames.

## 2. What Exactly Does `206 Partial Content` Mean?

`206` is a **2xx success status**, yet it does not mean "the entire file has finished downloading." It means the server is fulfilling the request **by sending one or more parts of the selected representation** under range semantics.

### 2.1. Single-Range Case

Suppose a representation is exactly 16 ASCII bytes:

```text
Offset:  0000000000111111
         0123456789012345
Bytes:   0123456789ABCDEF
```

Client requests:

```http
GET /examples/sixteen.txt HTTP/1.1
Host: api.example.test
Range: bytes=5-9

```

Server may return a **complete, byte-verifiable response**:

```http
HTTP/1.1 206 Partial Content
Content-Type: text/plain; charset=us-ascii
Content-Range: bytes 5-9/16
Content-Length: 5
Accept-Ranges: bytes

56789
```

In this example, the body `56789` literally has **5 ASCII bytes**. `Content-Range` records **positions 5–9** of the 16-byte representation; `Content-Length` records the 5 bytes of the **current response**.

If the server sent `Content-Range: bytes 5-9/16` while the body contained `456789` (6 bytes), the response would be **self-contradictory**; a downloader must never silently splice it into a temporary file.

### 2.2. Why `206` Must Not Be Treated Simply as "HTTP OK"

A client might check `response.ok` in a browser or `200 <= status < 300` and write the body straight to a file. That is insufficient:

- `206` carries **a slice**, not the complete file.
- `206` can be **`multipart/byteranges`**, including MIME boundaries and part headers.
- `Content-Length` on `206` usually **differs** from the total resource length.
- A byte range must be written at the **exact offset**; appending at the wrong offset corrupts the file.

**File download clients need a dedicated branch for `206`**, even though HTTP libraries classify it as a "successful" status.

### 2.3. `206` with `Content-Type` and `Content-Disposition`

```http
HTTP/1.1 206 Partial Content
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
Content-Range: bytes 4096-8191/12288
Content-Length: 4096

[4096 PDF bytes of the representation, not shown]
```

The first two fields retain their normal meanings:

- `Content-Type: application/pdf` describes the selected representation's media type.
- `Content-Disposition: attachment; filename="report.pdf"` suggests how the client should handle and name the saved file.
- `Content-Range` describes the **byte range**.

A filename is not an ETag or version ID: never splice two slices from two different files simply because both carry `report.pdf`.

### 2.4. Metadata Headers on `206` and the Representation

A `206` response can include fields like `Date`, `Cache-Control`, `ETag`, `Expires`, `Content-Location`, or `Vary` as required by HTTP rules. These fields support caching and identify the **selected representation**, rather than merely decorating the response.

Example:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 0-511/2048
Content-Length: 512
ETag: "sha256-version-a"
Cache-Control: private, max-age=60
Vary: Accept-Encoding

[512 actual bytes]
```

This is a **logical illustration** omitting the real 512 bytes. If the response varies by `Accept-Encoding`, `Vary` and `ETag` must match the selected variant. Never invent an arbitrary validator from a filename or database row while ignoring that the representation's bytes may differ.

## 3. `Content-Range`: Reading Syntax and Arithmetic Correctly

`Content-Range` states **which part of a representation** is being sent, or the **total length** when a Range cannot be satisfied.

### 3.1. Byte-Range Syntax in `206` Responses

For a single byte range, the standard form is:

```http
Content-Range: bytes 100-199/1000
```

Breakdown:

| Component | Meaning |
|---|---|
| `bytes` | Range unit. |
| Space after `bytes` | Required by `Content-Range` syntax. |
| `100` | Start byte position, **0-based**. |
| `199` | End byte position, **inclusive**. |
| `/1000` | Total length of the selected representation is 1,000 bytes. |

Do not confuse with **request** syntax:

```text
Range: bytes=100-199
Content-Range: bytes 100-199/1000
```

**Requests** use `=` after `bytes`; **response `Content-Range`** uses a space and `/total`.

### 3.2. Validity Constraints for a Served Range

When the total length is known and greater than 0, `Content-Range: bytes first-last/total` must satisfy:

\[
0 \leq \text{first} \leq \text{last} < \text{total}.
\]

Byte length of the slice:

\[
\text{bodyBytes}=\text{last}-\text{first}+1
\]

for a **single range without MIME multipart overhead** and without another content coding confusing representation bytes.

| `Content-Range` | Valid bounds for declared total? | Slice length |
|---|---|---:|
| `bytes 0-0/1000` | Yes | 1 |
| `bytes 0-99/1000` | Yes | 100 |
| `bytes 950-999/1000` | Yes | 50 |
| `bytes 0-999/1000` | Yes | 1,000 |
| `bytes 0-1000/1000` | **No**: `last` is not less than `total`. | — |
| `bytes 200-199/1000` | **No**: `last` is less than `first`. | — |
| `bytes 0-0/0` | **No**: empty representation has no byte 0. | — |

**A `206` response does not become valid solely because its header parses.** Clients must also check that the interval matches the requested `Range`, byte count, validator, and actual content coding.

### 3.3. When Total Length Is Unknown: `*`

`Content-Range` syntax allows `*` for the complete length when total length is unknown:

```http
Content-Range: bytes 100-199/*
```

That states "returning bytes 100 through 199; **total length undisclosed/unknown**." It does **not** mean the total length is 0 or "infinite." For a downloader needing to verify full-file completion, an unknown total length means this header alone cannot confirm all data has arrived.

In stable file-download APIs, knowing total length is valuable for resumption, `416` checks, and progress UIs; provide it whenever the server has accurate size data.

### 3.4. `Content-Range` on `416` Uses an Asterisk Before the Slash

If a resource is 1,000 bytes long and the request:

```http
Range: bytes=2000-2999
```

cannot be satisfied, the response may contain:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

**`bytes */1000` does not describe a byte slice**; it reports the representation's current total length. Distinguish:

- `bytes 0-99/1000`: a **served range**;
- `bytes */1000`: **no range served**, reporting total length.

Never take a `416`'s `Content-Range` and try to parse `first-last`; the part before `/` is `*`, not an index pair.

### 3.5. Never Substitute `Content-Length` for Total Length

Example:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 200-299/1000
Content-Length: 100

[100 actual bytes]
```

**100** is the bytes of the **current response**, whereas **1,000** is the total length of the selected representation. When the server returns multiple ranges via `multipart/byteranges`, `Content-Length` can exceed the sum of useful payload bytes due to boundaries, CRLFs, and part headers.

### 3.6. Mismatches That Must Not Be Ignored

| Header or body | Issue |
|---|---|
| Single-range `206` without `Content-Range` | Fails to provide required metadata for a single-range `206`. |
| `Content-Range: bytes 100-199/150` | `last` exceeds `total`. |
| `Content-Range: bytes 100-99/1000` | Inverted range. |
| `Content-Range: bytes 0-99/1000`, 80-byte body | Body mismatches declared range when response ended. |
| `Content-Range: bytes 0-99/1000`, 100-byte body from wrong version | Matching byte count can still **corrupt data**. |
| `Content-Range` placed at outer level of `multipart/byteranges` response | Wrong placement for multi-range; each part needs its own range. |

HTTP parsers and byte-range clients must enforce checks for **huge integers, overflow, `first`/`last`/`total` bounds, and exact syntax**. Never use unbounded `parseInt` or naive `split("-")` on data from the Internet.

## 4. `Accept-Ranges`: Advertised Capability, Not a Guarantee

`Accept-Ranges` is a **response field** servers use to advertise range-unit support for the target resource.

### 4.1. `Accept-Ranges: bytes`

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1000
Accept-Ranges: bytes
ETag: "file-v7"

[1000 actual bytes]
```

The server indicates support for the **`bytes` range unit** on this resource. The client may choose to try `Range: bytes=...` next time.

However, when `Range` is actually sent, the outcome may be:

- **`206`** if the range is processed and matching bytes exist;
- **`200`** if the server ignores Range or an `If-Range` validator mismatches;
- **`416`** if the range set is unsatisfiable or rejected per policy;
- **`304`/`412`/`401`/`403`/`404`** if preconditions, authentication, or resource state dictate another result.

**Never write a downloader that says "saw `Accept-Ranges: bytes`, so always append the next response body."**

### 4.2. `Accept-Ranges: none`

```http
Accept-Ranges: none
```

This value indicates the server **does not support range requests** for the target resource at the time of advertisement. Clients should expect to download the full representation or use another mechanism. `none` is not a unit to request via `Range: none=...`.

### 4.3. Absent `Accept-Ranges`

If a response **omits** `Accept-Ranges`, you cannot conclude with certainty whether range support exists. Clients may try a `Range` GET when appropriate, then rely on the **actual status and `Content-Range`**.

Some origins/CDNs serve `206` without advertising upfront; others advertise `bytes` yet a specific endpoint or resource state declines ranges. Actual behavior depends on routing, representation, framework, and policy.

### 4.4. Can Appear in `HEAD` or `200`

Example metadata-probing request:

```http
HEAD /v1/files/f-42/download HTTP/1.1
Host: api.example.test

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 1048576
Accept-Ranges: bytes
ETag: "file-v7"

```

A HEAD response **carries no content**. `Content-Length`, if present, reflects the length a matching GET would send per HEAD rules; it does not mean the server sent 1 MiB in HEAD. `Accept-Ranges` helps the client decide whether to try byte-range GETs afterward.

### 4.5. This Field Does Not Reflect Authorization

An endpoint returning `Accept-Ranges: bytes` must still check permissions when a client sends a Range GET. Range capability **does not** authorize viewing the first 100 bytes of a private file. Even file-length metadata can be sensitive; applications should weigh `HEAD`/`416` responses for unauthorized callers.

## 5. Three Status Codes Frequently Seen Alongside `206`: `200`, `416`, and `304`

### 5.1. Server Ignores Range: Returns `200 OK`

Client sends:

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=400-

```

The server may still return:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1000

[all 1000 bytes of the representation]
```

`200` is not automatically a protocol error: `Range` is a request header that servers are **allowed to ignore** under HTTP semantics. A client already holding the first 400 bytes **must not append** all 1,000 new bytes to its old file. It must treat `200` as a **full representation**, replacing or resetting temporary data.

### 5.2. No Matching Range: `416 Range Not Satisfiable`

Request:

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=2000-2999

```

If the representation is 1,000 bytes long, the server may return:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

`416` does not prove the client has downloaded the whole file. It can mean the client's offset **is past the current size** because the file changed or local metadata is wrong. Never equate `416` with "download complete" without checking validator, saved bytes, and checksum.

### 5.3. Cache Conditions Yield `304 Not Modified`

A client might send:

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
If-None-Match: "file-v7"
Range: bytes=400-

```

If `If-None-Match` matches and HTTP caching conditions lead to `304`, the server returns **`304 Not Modified`**, **with no response content**. Normal preconditions are evaluated **before** `Range` is applied. Thus, a request carrying `Range` is never guaranteed to return only `206` or `416`.

`If-None-Match` checks **representation freshness**; it is **not** a direct substitute for `If-Range` in an algorithm fetching missing bytes.

### 5.4. `412 Precondition Failed` Can Still Occur

A request with a mismatched `If-Match` can return `412` before `Range` is evaluated. Never write a `412` error body into a download file as if it were the next chunk, and never write clients that only check `status < 500`.

### 5.5. Client Decision Table

| Final status | Primary semantics | Action on temp file |
|---|---|---|
| **`206 Partial Content`** | One or more byte ranges served. | Parse `Content-Range`, coding, validator, byte count; write at **exact offset**. |
| **`200 OK`** | Full selected representation. | Restart/overwrite; **never append blindly**. |
| **`416 Range Not Satisfiable`** | Range request not served. | Compare size, validator, and saved bytes. |
| **`304 Not Modified`** | Cache validator matched; no content. | Do not append; handle cache/metadata. |
| **`412 Precondition Failed`** | An HTTP precondition failed. | Recheck representation/preconditions. |
| **`401`/`403`/`404`** | Auth, permissions, or resource missing. | Never write error body into file. |
| **No final response** | Timeout, TLS failure, or stream reset. | Keep only **verified** bytes; never invent a status. |

## 6. Common Forms of `Range` and `Content-Range`

### 6.1. A Closed Interval

```http
Range: bytes=250-499
```

With `total = 1,000`, a single-range `206` response can return:

```http
Content-Range: bytes 250-499/1000
Content-Length: 250
```

**250 bytes**, because `499 − 250 + 1 = 250`.

### 6.2. From a Given Position to the End

```http
Range: bytes=400-
```

For 1,000 bytes, the server can return:

```http
Content-Range: bytes 400-999/1000
Content-Length: 600
```

Appropriate when the client truly saved **the first 400 bytes**, making offset 400 the first missing byte.

### 6.3. Fetching the Last Bytes

```http
Range: bytes=-200
```

For a 1,000-byte representation:

```http
Content-Range: bytes 800-999/1000
Content-Length: 200
```

**`bytes=-200`** means "the last 200 bytes," **not** "from byte 200."

### 6.4. Range Extending Past End: Clamped to Boundary

Client requests:

```http
Range: bytes=900-1200
```

If the representation has 1,000 bytes, the server may return:

```http
Content-Range: bytes 900-999/1000
Content-Length: 100
```

The server does not fabricate dummy bytes out to offset 1200. The client must rely on the **actual range declared by the server** after validating it.

### 6.5. Suffix Longer Than File

For a 150-byte resource, `Range: bytes=-200` is still satisfiable: **all 150 bytes**, for instance:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 0-149/150
Content-Length: 150

[150 actual bytes]
```

Not every suffix larger than the file results in `416`.

### 6.6. Empty Files and Huge Offsets

A 0-byte representation **has no byte 0**. `Range: bytes=0-0` cannot return a valid byte; the server may return `416` with `Content-Range: bytes */0`, or ignore Range and return an empty full `200`.

For enormous offsets, such as:

```http
Range: bytes=999999999999999999999999999-
```

the server must parse safely, avoiding integer overflow or huge allocations. A `416` response must never result from overflowing arithmetic.

### 6.7. Malformed Range Is Not Always `416`

`Range: bytes=200-100` has `end` smaller than `start`; other malformed headers can fail syntax or be unsupported. Behavior depends on rules and parser: the server may **ignore Range**, reject the malformed request, or use `416` where appropriate. **Do not assign a single status to every broken `Range` string** without examining the cause.

## 7. Multi-Slice `206`: `multipart/byteranges`

A client asks for two non-contiguous slices:

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=0-9,100-109

```

The server may return a `206` containing multiple MIME parts:

```text
HTTP/1.1 206 Partial Content
Content-Type: multipart/byteranges; boundary=RangeBoundary42
ETag: "file-v7"

--RangeBoundary42
Content-Type: application/octet-stream
Content-Range: bytes 0-9/1000

[10 bytes at offsets 0..9]
--RangeBoundary42
Content-Type: application/octet-stream
Content-Range: bytes 100-109/1000

[10 bytes at offsets 100..109]
--RangeBoundary42--
```

This is a **structural description**, not a complete HTTP byte stream: bracketed lines are notes, header/body framing is omitted, and real multipart on the wire uses MIME-compliant CRLFs.

### 7.1. `Content-Range` Belongs to **Each Part**, Not the Outer Response

In `multipart/byteranges`:

- **Outer `Content-Type`** is `multipart/byteranges; boundary=...`.
- Each part needs **`Content-Range`** for its own slice.
- Parts may carry `Content-Type` reflecting the selected representation's media type.
- **Never** emit an outer response-level `Content-Range` describing the entire multi-slice body.
- If an outer `Content-Length` is present, it counts **all MIME boundary + part header + CRLF + data bytes**, not just 10 + 10 = 20.

This is a frequent bug: a client sees `206` and treats **the whole multipart body** as 20 raw file bytes. The saved file ends up containing strings like `--RangeBoundary42` and `Content-Range`.

### 7.2. Different from `multipart/form-data` Uploads

| `multipart/byteranges` | `multipart/form-data` |
|---|---|
| Usually a **response** for multi-range GETs. | Usually a **request** for uploading forms/files. |
| Parts use `Content-Range` to locate slices within a representation. | Parts use `Content-Disposition: form-data; name="..."` to identify fields. |
| Part bytes belong to **one selected representation**. | Parts can be text fields, JSON metadata, or multiple files. |
| No `name="file"` form field needed. | May carry caller-declared `filename` on file parts. |
| Goal is reading/writing exact byte offsets. | Goal is binding fields and files per contract. |

A multipart body with boundaries **is not automatically an upload**; inspect the media type to distinguish `multipart/byteranges` from `multipart/form-data`.

### 7.3. Servers Can Coalesce Multiple Ranges

Overlapping or nearby ranges may be coalesced by the server to cut overhead. Depending on the request and server decision, multiple requested ranges can yield a subset served or a full `200` response. Clients must never assume the part count or order strictly mirrors the intervals listed in `Range`.

**Parsers must read each part's actual `Content-Range`**, validate each byte interval, and write it to the proper position. If an implementation supports only single-range, document and test its fallback behavior clearly on multi-range requests.

### 7.4. Abuse via Hundreds of Tiny Ranges

Many tiny ranges can increase:

1. Random storage read operations.
2. Total bytes of MIME headers and boundaries.
3. CPU spent parsing/assembling ranges.
4. Cache misses and complex CDN handling.

Servers have the right to enforce policies on range count, gaps, overlap, and byte limits, and to ignore or reject abusive range sets. `Range` is **not** a way to bypass quotas or file authorization.

## 8. `If-Range` and ETag: Keeping Byte Versions Consistent

A `206` is only safe for resumption when existing bytes belong to the **exact same version** as the incoming bytes.

### 8.1. What If the File Changes Between Downloads?

Suppose a client holds bytes 0–399 of version **v7**. The origin then replaces the content with **v8**. If the client simply requests `Range: bytes=400-` and appends v8's bytes, the resulting file may match **no valid version whatsoever**.

`If-Range` expresses:

> If the representation still matches the prior validator, serve the missing portion. If it no longer matches, **return the full representation** so the client can replace it cleanly.

### 8.2. Example with a Strong ETag

Initially, the server returns a strong ETag:

```http
HTTP/1.1 200 OK
ETag: "file-v7"
Content-Type: application/octet-stream
Content-Length: 1000

[file bytes; connection drops after client saves the first 400 bytes]
```

Client resumes:

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Range: "file-v7"

```

If the selected representation is still v7:

```http
HTTP/1.1 206 Partial Content
ETag: "file-v7"
Content-Range: bytes 400-999/1000
Content-Length: 600

[remaining 600 bytes of v7]
```

If the representation has changed to v8, the server can send the full file:

```http
HTTP/1.1 200 OK
ETag: "file-v8"
Content-Length: 1000

[all 1000 bytes of v8]
```

The client **must replace its temp file** upon receiving full `200`, never appending v8's 1,000 bytes onto v7's 400 bytes.

### 8.3. Weak ETags Are Unsuitable for `If-Range`

Two different example values:

```text
ETag: "file-v7"    # Strong
ETag: W/"file-v7"  # Weak
```

The `#` comments are illustrative only; a real HTTP response never sends two conflicting `ETag`s side by side.

A client **must not generate `If-Range` from a weak entity-tag** `W/"..."`. Entity-tag comparison in `If-Range` requires **strong comparison**, because resumption requires guaranteeing the missing bytes come from the exact representation whose bytes were saved. Weak validators indicate "semantic equivalence," which is **insufficient** for byte-accurate splicing.

### 8.4. HTTP-Dates in `If-Range`

`If-Range` can carry an HTTP-date when the client lacks an ETag and the date qualifies as a **strong validator per rules**. Yet one-second timestamp granularity, rapid updates, or how `Last-Modified` is generated can make dates insufficiently strong.

Whenever possible, prefer a **strong ETag tied to the bytes of the selected representation**. Never treat an arbitrary `Last-Modified` value as proof of byte-for-byte identity.

### 8.5. Precondition Ordering Before Range

`If-Match`/`If-None-Match` and other HTTP preconditions have their own evaluation order. Range only applies when a GET **without Range** would have returned `200`. Thus, `304` or `412` can occur **before the server considers Range**. `If-Range` is never a way to bypass authentication, authorization, or other validators.

## 9. Content Coding: Bytes of Which Representation?

### 9.1. Byte Ranges Apply to the **Selected Representation**

A resource may be selected based on:

- `Accept: application/pdf` or another media type;
- `Accept-Language` when content has multiple languages;
- `Accept-Encoding: gzip` or `identity`;
- Other contracted metadata and `Vary`.

If the response carries **`Content-Encoding: gzip`**, byte positions in `Range`/`Content-Range` apply to the **content-encoded representation**, not positions in the decompressed text.

Example:

```http
GET /docs/guide.txt HTTP/1.1
Host: docs.example.test
Accept-Encoding: gzip
Range: bytes=0-99

```

If the server picks the gzip representation, `bytes=0-99` means the **first 100 bytes of the gzip representation**, not 100 characters of decompressed text.

### 9.2. One Resource, Two Variants Can Have Different Lengths

| Selected representation | `Content-Encoding` | Can total bytes differ? | Can ranges be spliced with the other variant? |
|---|---|---|---|
| Identity | None, or identity semantically | Yes | **Never** splice with gzip. |
| Gzip | `gzip` | Yes | **Never** splice with identity. |
| PDF export | Usually none | Differs from CSV export | **Never** mix PDF with CSV. |
| Language A | Depends on content coding | Differs from Language B | **Never** mix across languages/representations. |

A strong ETag must stay consistent with the selected representation. If a proxy changes content coding while keeping the strong validator of a different byte representation, downloaders can corrupt files.

### 9.3. `Content-Length` Is Not the Decompressed Byte Count

When a server sends gzip-encoded content with `Content-Length`, the length measures the **encoded content bytes** transmitted. If a client library auto-decompresses before saving, never use the **decompressed** byte count as the offset for a `Range` request against a **gzip representation**.

With `curl`, `--compressed` requests content coding and auto-decompresses. When learning byte ranges, use small test fixtures and explicitly verify `Content-Encoding`/`Accept-Encoding` to avoid offset mistakes.

### 9.4. `Vary` and Variant Caching

Example response:

```http
HTTP/1.1 206 Partial Content
Content-Type: text/plain; charset=utf-8
Content-Encoding: gzip
Content-Range: bytes 0-99/640
Content-Length: 100
Vary: Accept-Encoding
ETag: "guide-gzip-v3"

[100 bytes of the gzip representation]
```

`Vary: Accept-Encoding` clarifies that the response was selected using that request field, helping caches avoid serving the wrong variant. The bracketed note is illustrative, not literally 100 bytes. **`Vary` does not replace a strong ETag or authorization checks.**

## 10. Caching with `206`: When Stored and How Combined?

HTTP caching can store partial responses and reuse previously stored slices, yet that does not mean any `206` can be spliced with any other `206` from the same URL.

### 10.1. A Partial Response Still Has a Cache Policy

Example:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 0-499/1000
ETag: "file-v7"
Cache-Control: public, max-age=600

[first 500 bytes of public file]
```

A `206` response can be cached when HTTP caching conditions hold, but the cache must record its **partial state** and never claim to hold all 1,000 bytes when it has only 500. Cacheability and freshness still depend on method, response fields, authentication, and infrastructure policy.

### 10.2. Combining Partial Responses Requires the Same Representation

Suppose a cache holds:

```text
Slice A: bytes 0-499/1000,  ETag "file-v7"
Slice B: bytes 500-999/1000, ETag "file-v7"
```

If they genuinely belong to the **same selected representation** and satisfy HTTP Caching's combining rules, the cache can combine them to serve a subsequent full GET. However:

```text
Slice A: bytes 0-499/1000,  ETag "file-v7"
Slice B: bytes 500-999/1000, ETag "file-v8"
```

**must not** be combined merely because their byte counts sum to 1,000. Strong-validator and representation-variant rules must hold. Bytes can differ even when size, URI, and `Content-Disposition` match.

### 10.3. Never Mix Caches Across Variants

If the same URL has:

- An identity representation of 2,000 bytes;
- A gzip representation of 800 bytes;
- Another language representation of 1,900 bytes;

their `Content-Range`s and validators belong to **different byte sequences**. Caches/CDNs must respect representation selection and `Vary` rather than combining slices whenever offsets appear contiguous.

### 10.4. Private Files Still Need Authorization and Cache Policy

A private invoice file might return:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice.pdf"
Content-Range: bytes 0-255/8192
Cache-Control: no-store

[256 PDF bytes for authorized account]
```

`no-store` forbids cache retention. `private` is a different directive: it blocks shared caches from storing the response while permitting private caches under applicable rules. **`attachment` does not prevent caching**, `206` does not imply a public file, and ETag/length can also be sensitive metadata.

### 10.5. `304 Not Modified` Is Not Partial Content

`304` carries no content and is used in conditional requests/caching. It helps a cache refresh metadata on a stored representation, yet **supplies no missing bytes** for a client's temp file. Clients must evaluate status and local cache state before treating a download as complete.

## 11. Client Algorithm: Splice Bytes Only After Verifying `206`

A reliable downloader must persist **representation state**, not just a `.part` file and a progress percentage.

### 11.1. Metadata Alongside Saved Partial Data

Example **application-defined metadata format**:

```json
{
  "resourceUrl": "https://api.example.test/v1/files/f-42/download",
  "selectedEncoding": "identity",
  "strongEtag": "\"file-v7\"",
  "expectedTotalBytes": 1000,
  "verifiedPrefixBytes": 400,
  "tempStorageKey": "downloads/f-42.part"
}
```

This is **not** a JSON object mandated by HTTP. Temp filenames and client storage paths must be controlled safely by the downloader; never take `filename` from `Content-Disposition` and use it as an unchecked local path.

### 11.2. Resume Request

Once the first 400 bytes are **verified and complete**:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Range: "file-v7"
Accept-Encoding: identity

```

The client must check:

1. **Final status**: is it really `206`?
2. **Range unit**: does `Content-Range` specify `bytes`?
3. **Start**: does it equal the offset **400** the client needs?
4. **End and total**: are they valid, within total, and matching expectations?
5. **Validator**: does the representation match the stored strong ETag/metadata?
6. **Content coding**: did it switch from identity to gzip/br or vice versa?
7. **Actual received body**: did the declared byte count actually arrive?
8. **Integrity**: if supported by contract, does the final digest/checksum confirm the right object?

### 11.3. Never Append Just Because Status Is 2xx

Suppose the client has saved 400 bytes. Responses:

| Response | Correct behavior |
|---|---|
| `206` + `bytes 400-999/1000` + 600 bytes from v7 | Validate and write at offset 400. |
| `206` + `bytes 300-999/1000` | Do not append whole body at offset 400; range mismatches request. |
| `206 multipart/byteranges` | Parse each part and write at right offsets; never append raw MIME. |
| `200` + 1,000-byte body | Replace temp file with full representation; never append. |
| `416` + `bytes */1000` | Compare local size/version; never automatically declare complete. |
| `304` | No body to append. |
| `403` + error JSON | Never write JSON into a binary file. |
| Connection reset mid-`206` | Keep only verified bytes; recompute remaining offset next time. |

### 11.4. Why a Valid `Content-Range` Still Does Not Guarantee Correct Bytes

A server might **write the wrong body** despite valid header math. A CDN might splice two versions or preserve a stale ETag. A client might decompress content before writing and then compute offsets from compressed bytes.

Thus, downloaders may need to verify a **content digest** (e.g., SHA-256 over well-defined bytes) or a signed manifest by design. HTTP validators align representations for caches/conditionals, yet do not replace all application data-integrity needs.

### 11.5. Commit the File Only When Complete

```mermaid
flowchart TD
    A["Saved N verified bytes + metadata"] --> B["GET Range: bytes=N- + If-Range"]
    B --> C{"Final response status?"}
    C -- "206" --> D["Parse Content-Range, validator, content coding"]
    D --> E{"Exact offset and body byte count match?"}
    E -- "Yes" --> F["Write at exact position in temp file"]
    E -- "No" --> G["Do not splice; restart or report error"]
    C -- "200" --> H["Download full representation, replace temp file"]
    C -- "416" --> I["Inspect total size / version"]
    C -- "304 / 4xx / 5xx" --> J["Handle per status, do not append"]
    C -- "No response" --> K["Handle transport error, bounded retry"]
    F --> L{"All bytes present and integrity PASS?"}
    H --> L
    L -- "Yes" --> M["Atomic rename / commit download"]
    L -- "No" --> G
```

Never produce a "completed" file just because a UI progress bar reads 100%. Verify written bytes, validator, hash if applicable, I/O errors, and connection completion.

### 11.6. Parallel Multi-Range Downloads

A client can issue multiple independent Range GETs to fetch slices concurrently. However, it must:

- Lock/target exact write regions for each worker.
- Enforce the exact same **strong validator and representation variant** across all slices.
- Never treat one worker's `200` (full body) as a partial `206`.
- Avoid overwhelming the server/CDN with excessive connections and random I/O.
- Commit only after verifying **complete coverage** with no unhandled gaps or overlaps.

This is a client-side strategy; **servers are not required to permit every parallel download pattern**.

## 12. Inspecting Cases with `curl`

These examples use `http://localhost:8080/files/example.bin`, a **hypothetical endpoint you control**, with a 1,000-byte test file. If no endpoint exists or it lacks byte-range support, results will differ; the goal is inspecting **actual HTTP responses**, not asserting a test server is already running.

### 12.1. Requesting the First 100 Bytes, Separating Headers from File

```bash
curl --http1.1 \
  --range 0-99 \
  --dump-header - \
  --output ./part-0-99.bin \
  'http://localhost:8080/files/example.bin'
```

`--range 0-99` or `-r 0-99` sends `Range: bytes=0-99`. `--dump-header -` prints headers to stdout; `--output` writes only the body to disk.

Check:

```text
Status:         206 Partial Content?
Content-Range:  bytes 0-99/1000?
Content-Length: 100?
Body bytes:     exactly 100?
ETag:           matches the saved representation?
```

**Do not use `-i` with `-o part.bin` expecting "clean bytes" without checking**, as including headers can pollute the output file. `-D -`/`--dump-header -` separates headers from binary output.

### 12.2. Requesting from Offset 400 to the End

```bash
curl --http1.1 \
  -r 400- \
  -D - \
  -o ./part-from-400.bin \
  'http://localhost:8080/files/example.bin'
```

With a 1,000-byte file and Range support, the response may carry `Content-Range: bytes 400-999/1000` and 600 bytes. **If `200` is returned**, the output file may contain all 1,000 bytes, not 600. Never run an unconditional file-join command before checking status and validator.

### 12.3. Requesting the Last 200 Bytes

```bash
curl --http1.1 \
  -r -200 \
  -D - \
  -o ./last-200.bin \
  'http://localhost:8080/files/example.bin'
```

`-r -200` sends `Range: bytes=-200`. For a 1,000-byte file, the matching slice is `bytes 800-999/1000`.

### 12.4. Sending `If-Range` with a Strong ETag

```bash
curl --http1.1 \
  -H 'Range: bytes=400-' \
  -H 'If-Range: "file-v7"' \
  -H 'Accept-Encoding: identity' \
  -D - \
  -o ./resume-response.bin \
  'http://localhost:8080/files/example.bin'
```

This command **only saves the response** to a separate file. It does not automatically append on `206` or truncate on `200`. Real downloaders need full verification logic.

### 12.5. Multi-Range Request

```bash
curl --http1.1 \
  -H 'Range: bytes=0-9,100-109' \
  -D - \
  -o ./multi-range.body \
  'http://localhost:8080/files/example.bin'
```

If the server returns `Content-Type: multipart/byteranges`, the output file contains the **full MIME body**, including boundaries and part headers. Never treat the whole `multi-range.body` file as 20 raw payload bytes.

### 12.6. Unsatisfiable Request

```bash
curl --http1.1 \
  -r 2000-2999 \
  -D - \
  -o ./range-result.body \
  'http://localhost:8080/files/example.bin'
```

For a 1,000-byte representation, `416` with `Content-Range: bytes */1000` is a likely outcome. **Full `200` is also possible** if the server ignores Range. Even if the file is named `range-result.body`, it might contain full data or error text—always read status first.

### 12.7. Inspecting `Accept-Ranges` via HEAD

```bash
curl --http1.1 -I \
  'http://localhost:8080/files/example.bin'
```

HEAD can return `Accept-Ranges: bytes`, `ETag`, and `Content-Length` without sending response content. Never conclude Range is unsupported simply because `Accept-Ranges` is absent; verify with an actual Range GET.

### 12.8. Never Splice Data Across Untrusted Redirects

With `curl -L`, inspect the final destination if redirected to object storage or another origin. For sensitive credentials or signed URLs, never automatically reuse them on untrusted origins. The metadata and validator of the final response govern the downloaded file.

## 13. Java `HttpClient`: Reading `206` and `Content-Range`

Java 11+ offers `java.net.http.HttpClient`. A small probe to inspect **status + headers + byte count**:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class RangeResponseProbe {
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

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Content-Range: "
                + response.headers()
                    .firstValue("Content-Range")
                    .orElse("(absent)"));
        System.out.println("Accept-Ranges: "
                + response.headers()
                    .firstValue("Accept-Ranges")
                    .orElse("(absent)"));
        System.out.println("Content-Length: "
                + response.headers()
                    .firstValue("Content-Length")
                    .orElse("(absent)"));
        System.out.println("Body bytes: " + response.body().length);
    }
}
```

If the server returns a valid single-range `206`, `Body bytes` will be 100. If the server ignores Range and returns `200`, `ofByteArray()` **reads the entire body into RAM**, risking memory pressure for large files. Therefore, this example suits **small test files only**. Production code needs streaming/file handlers, response size limits, and status/metadata verification before committing.

### 13.1. Parsing `Content-Range` Must Validate Arithmetic

Logical checks for a minimal application parser:

```text
if status == 206 and response is single-range:
    require one valid Content-Range
    require unit == bytes
    require 0 <= first <= last
    if completeLength known: require last < completeLength
    require receivedBodyBytes == last - first + 1
    require first matches requested missing offset
    require selected representation and validator consistent
    write bytes at validated offset
else if status == 200:
    store as full representation, never blind append
else:
    handle status separately
```

This is **pseudocode**, not a production parser. It omits multi-range, content decoding, integer overflow, partial stream failures, request preconditions, and HTTP caching. Never split headers with simple regexes and ignore inconsistent states.

### 13.2. Streaming and Writing Temp Files

A real Java downloader can use `HttpResponse.BodyHandlers.ofFile(...)` or a streaming subscriber/handler. However, writing an unchecked response straight to the target file risks overwriting data with a `403` JSON error or a full `200`.

Write to a separate temp file, verify response metadata, synchronize writers, count actual bytes, verify checksum/ETag, and **publish/rename only after completion**. If the stream drops mid-body, only verified bytes should count toward the next retry offset.

## 14. Spring Boot / Spring MVC: Returning Partial Content Properly

Java servers can leverage framework capabilities to avoid hand-rolling HTTP Range parsers and file slicing.

### 14.1. Endpoint Returning `Resource` with Stable Metadata

Spring MVC example using `ResponseEntity<Resource>`:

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

record DownloadAsset(
        Path serverControlledPath,
        String safeAsciiFilename,
        MediaType verifiedMediaType,
        String strongEtag) {
}

@RestController
@RequestMapping("/v1/files")
class FileDownloadController {
    private final DownloadCatalog catalog;

    FileDownloadController(DownloadCatalog catalog) {
        this.catalog = catalog;
    }

    @GetMapping("/{id}/download")
    ResponseEntity<Resource> download(@PathVariable String id) {
        // catalog must authenticate the caller and check object-ID permissions.
        DownloadAsset asset = catalog.findReadableAsset(id);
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
                .header("Accept-Ranges", "bytes")
                .eTag(asset.strongEtag())
                .body(resource);
    }
}
```

`DownloadCatalog` is a **hypothetical service**, not a Spring class. It must enforce auth/permissions by file ID and control internal paths, media types, sizes, and object immutability while serving. Strong ETags must reflect the **exact selected representation**, not just filename or size.

**Framework caveat:** Spring MVC supports Range for certain `Resource` return types that are readable multiple times and have determinable length. `ResponseEntity<Resource>` with `FileSystemResource` can be converted to `206`/`Content-Range` when eligible and when the initial status is `200`. Still, exact behavior depends on Spring version, servlet stack, converters, validators, and configuration; **never assume every resource or `If-Range` case works properly without testing**.

### 14.2. Does `InputStreamResource` Differ from `FileSystemResource`?

Yes. An `InputStreamResource` wrapping a single-use stream is usually **unsuitable** for Range processors needing length or repeatable reads/seeks. `FileSystemResource` can generally be re-read from a stable file.

| Return type | What to verify |
|---|---|
| `ResponseEntity<Resource>` + `FileSystemResource` | Does your Spring MVC version/converter enable auto Range conversion? |
| `InputStreamResource` | Is the stream re-readable/seekable? Does the framework exclude it? |
| `ResponseEntity<byte[]>` | Never assume byte arrays are Range-aware by default. |
| `StreamingResponseBody` | Do you need to implement offsets and `206` responses yourself? |
| `ResourceRegion` / `HttpRange` | Useful when explicitly handling regions with supporting converters. |
| Proxy/CDN serving from object store | Which hop actually generates `206` and validators? |

### 14.3. Never Hardcode `206` While Returning the Full File

**Semantically wrong:**

```java
// DO NOT DO THIS: sends the entire Resource while claiming status 206.
return ResponseEntity.status(206).body(resource);
```

Unless you actually sliced the content and declared a valid `Content-Range`, the response is not a standards-compliant single-range `206`. A custom server implementation must:

1. Parse `Range` with count limits and overflow guards.
2. Evaluate preconditions and `If-Range` per rules.
3. Determine selected representation, media type, and content coding.
4. Compute served byte intervals (clamped to total length).
5. Return **`206 + Content-Range`** for single-range or well-formed **`multipart/byteranges`** for multiple ranges.
6. Return **`416 + Content-Range: bytes */N`** when appropriate, or full `200` if ignoring Range.
7. Stream exact bytes from storage and handle post-commit stream errors.

In Java APIs, prefer Spring's `HttpRange` and `ResourceRegion` or framework mechanisms over splitting `Range` strings manually with `split("-")`.

### 14.4. Verifying `ETag` When Files Mutate Mid-Stream

An object on disk could be overwritten while the server is serving bytes 0–999. Then:

- `Content-Length` may mismatch actual bytes.
- `Content-Range` may report the stale total length.
- `ETag` computed before the edit may ship alongside post-edit bytes.

To prevent this, serve **immutable/versioned objects**, snapshots, or consistent storage read handles/locks. Never rely solely on filename or file size as a strong ETag when bytes can change within the same length.

### 14.5. Mandatory Integration Tests for a Range Endpoint

For a real Spring endpoint, test at minimum:

| Request | What to assert |
|---|---|
| GET without Range | `200`, accurate full body, matching validator and media type. |
| `bytes=0-0` | `206` 1 byte, `Content-Range: bytes 0-0/N` if supported. |
| `bytes=0-99` | `206` 100 bytes or `200` full if server ignores Range per contract. |
| `bytes=100-` | Accurate offset and remaining byte count to end. |
| `bytes=-1` | Last byte if representation is non-empty. |
| `bytes=N-` with total N | `416`/`200` per rules; no out-of-bounds read. |
| Multi-range | Accurate per-part `multipart/byteranges` if supported; or clear fallback policy. |
| `If-Range` matching strong ETag | Partial response when possible. |
| `If-Range` mismatch | Full `200`, no cross-version splicing. |
| Weak `If-Range` | Not treated as matching under strong comparison. |
| GET with matching `If-None-Match` | `304` when applicable; no bytes sent despite Range. |
| Empty resource | No fabricated byte 0. |
| File modified after metadata read | Never returns mismatched ETag/length or mixed version bytes. |
| Unauthorized caller | Leaks neither partial bytes nor sensitive lengths. |

## 15. CDNs, Proxies, and HTTP Versions: Who Actually Sends `206`?

A client may talk to a CDN over HTTP/3 while the CDN fetches from a Java origin over HTTP/1.1. Despite different transport protocols, **the meanings of `206`, `Content-Range`, and `Accept-Ranges` stay identical**.

### 15.1. A Multi-Hop GET Request

```mermaid
sequenceDiagram
    participant C as Download client
    participant E as CDN / Edge
    participant O as Origin / Spring
    C->>E: GET Range: bytes=400- + If-Range: "v7"
    alt Edge holds valid partial bytes of same representation
        E-->>C: 206 + Content-Range + exact bytes
    else Edge needs to check or fetch data
        E->>O: GET/revalidation/Range per cache policy
        O-->>E: 200 / 206 / 304 / 416 / other error
        E-->>C: Final response with consistent semantics
    end
```

CDNs can serve partial responses from cache or fetch the full object from origin and slice it for clients, depending on product/configuration. Thus, if a client receives a bad `206`, **never automatically assume the Spring controller generated that header**.

Diagnostic clues include `Via`, `Cache-Status`, response request IDs, and CDN/origin logs when available. Custom headers and logs still do not replace inspecting the **final status and actual transmitted bytes**.

### 15.2. Differences Across HTTP/1.1, HTTP/2, and HTTP/3

| Topic | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Status code | Status line, e.g., `HTTP/1.1 206 Partial Content`. | `:status` pseudo-header. | `:status` pseudo-header. |
| Header fields | HTTP/1.1 line syntax. | HPACK header block. | QPACK header block. |
| Content transfer | HTTP/1.1 framing; chunked when valid. | DATA frames on HTTP/2 stream. | DATA frames on QUIC stream. |
| `Range` and `Content-Range` | Standard HTTP semantics. | **Identical semantics**. | **Identical semantics**. |
| `multipart/byteranges` | MIME body when serving multi-range. | **Still a MIME body**, not DATA-frame boundaries. | **Still a MIME body**. |

**HTTP/1.1 `Transfer-Encoding: chunked` is not a byte-range request.** Clients must never treat an HTTP/2 DATA frame as a "Range part" or slice defined by `Content-Range`. Those concepts belong to **two different layers**.

### 15.3. Proxies Changing Content Coding Can Break Resumption

If a client initially received identity bytes from origin, and on the next attempt a CDN chooses gzip while the client uses identity offsets, the file gets corrupted. For resumable downloads:

1. Select a stable representation and emit accurate `Vary`.
2. Ensure strong validators represent the exact bytes of each variant.
3. Inspect `Content-Encoding` on the final response.
4. For large files needing random-access range support, consider serving identity or application-managed object chunks.
5. Test end-to-end through CDN and origin, not just localhost.

### 15.4. Redirects to Storage: Verify the Final Response

An endpoint may return `302`/`307` to a signed download URL in object storage. `Accept-Ranges` and `ETag` on the redirect response **do not guarantee** the final response shares the same validator or supports Range.

Clients must:

- Validate destinations and limit redirects per policy.
- Never forward bearer tokens, cookies, or sensitive info to an untrusted origin.
- Verify `206`/`Content-Range` on the **final byte-serving response**.
- Never splice bytes from URLs serving different content solely by filename.

### 15.5. Connection Drops After Status Is Sent

A server may send `HTTP/1.1 206 Partial Content` and `Content-Length: 600`, then have the stream reset after delivering 250 bytes. The server **cannot change the committed status to `500` with valid JSON** mid-file.

Downloaders must:

1. Count bytes **actually written**, not just expected `Content-Length`.
2. Mark partial segments incomplete and use them only after verification.
3. Compute the next offset from verified state.
4. Distinguish transport failures **with no final HTTP response** from real `416`/`500` responses.

## 16. Security and Limits When Serving Partial Content

### 16.1. `206` Does Not Bypass Authorization

`Range: bytes=0-0` requests only **one byte**, yet that byte can still be secret. Systems must enforce authentication and **object-level authorization** before returning any content or sensitive metadata.

Example request:

```http
GET /v1/tenants/t-9/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=0-99
Authorization: Bearer TOKEN_REDACTED

```

The server must not supply the first 100 bytes if the caller lacks permission on `f-42`. Knowing a resource ID, ETag, filename, or `Accept-Ranges` **is not a credential**.

### 16.2. Lock Down Target Resource Before Slicing Bytes

**Unsafe pattern:**

```java
// Never let callers control filesystem paths directly.
Path path = fileRoot.resolve(request.getParameter("filename"));
```

A safe design accepts an **object ID**, checks principal/tenant permissions, resolves to a server-controlled storage key, and serves ranges only within **that exact selected representation**. Guard against path traversal/symlink races and never use the original filename to locate files.

### 16.3. `416` Can Leak File Size

A response:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */982451653

```

reveals how many bytes long the file is. For private resources, authenticate and authorize **before** emitting this metadata. An API hiding object existence can return `404` to unauthorized callers, remaining consistent across GET/HEAD/Range paths.

### 16.4. Mitigate Multi-Range Abuse

A request containing hundreds of tiny overlapping ranges can force the server to:

- Perform many scattered reads on disk or object storage.
- Generate excessive MIME part headers and boundaries.
- Spend heavy CPU calculating and sorting intervals.
- Inflate response metadata overhead relative to useful bytes.
- Degrade cache efficiency or cause bursts of range misses.

Mitigations include capping range counts, total bytes, total overhead, request rates, and concurrency; coalescing nearby intervals; ignoring abusive Ranges to return full `200`; or rejecting per semantics. Never respond to any arbitrary request with a **massive body** just because the parser accepts range syntax.

### 16.5. Never Use Undersized Integers

Example:

```http
Range: bytes=184467440737095516160-184467440737095516999

```

can exceed standard integer limits. Parsers must handle numbers **without overflow**, validating `first`/`last` and bounds before seeking or allocating. **Never trust caller-requested positions** when computing array indices or storage offsets.

### 16.6. Rate Limits, Caching, and Quotas Still Apply

Repeated `Range: bytes=0-0` requests can create heavy connection/logging load even though each response is 1 byte. Servers must limit request rates and concurrent downloads rather than assuming a tiny `Content-Length` means low cost.

For private documents, set appropriate `Cache-Control` (often `no-store`); for public/versioned assets, CDN caching of `206` can save bandwidth when properly configured. **Data policy** dictates caching choices, not the status code name.

## 17. Troubleshooting `206`, `Content-Range`, and `Accept-Ranges`

### 17.1. Symptom Matrix

| Symptom | Possible cause | What to check |
|---|---|---|
| Server advertises `Accept-Ranges: bytes` yet returns `200` | Range ignored, `If-Range` mismatch, or proxy handling differently. | Read final status, ETag, variant, and per-hop logs. |
| `Accept-Ranges` absent | Server did not advertise support. | Try valid Range GET if allowed; do not assume unsupported. |
| Single-range `206` lacks `Content-Range` | Response lacks required metadata. | Check serializer/framework/gateway; do not splice bytes. |
| `Content-Range: bytes 100-199/150` | Self-contradictory header. | Reject partial; fix origin. |
| `206` `Content-Length` is 100 while total is 1,000 | Completely normal. | `Content-Range` reports total; `Content-Length` reports current body. |
| `206` body shorter than declared length | Stream interrupted, storage failure, framing bug. | Count bytes and check transport I/O; keep partial safely. |
| `206` body writes boundary strings into downloaded file | Response is `multipart/byteranges`; client failed to parse parts. | Check outer `Content-Type` and per-part `Content-Range`. |
| `416` when client thought it saved 1,000 bytes | Offset past end, file mutated, client metadata stale. | Read `bytes */N`, validator, checksum, local size. |
| `304` despite sending `Range` | Conditional GET evaluated prior to Range. | Check `If-None-Match` and status; never append. |
| Client spliced compressed and uncompressed copies | Content coding/`Vary`/ETag mismatch. | Record selected representation and content coding. |
| `If-Range: W/"v7"` did not work | Weak ETag invalid for byte-accurate `If-Range`. | Use a strong ETag or restart download. |
| CDN `206` differs from origin | Edge caches/slices or transforms representation. | Identify response hop, CDN config, ETag/encoding. |
| 0-byte file returns `416` for `bytes=0-0` | No satisfiable bytes. | Check `Content-Range: bytes */0`; handle empty file. |
| Client saved PDF containing JSON | API returned `401`/`403`/`404` and client ignored status. | Check status and media type before committing. |
| Huge digits in Range header crash server | Overflow or unbounded parser. | Use standard parser, huge-number tests, and limits. |
| Many small ranges slow down server | Random I/O/MIME overhead/range flood. | Cap range count; profile origin and CDN. |
| HTTP/2 DATA frames mistaken for ranges | Confusing framing/transport with HTTP Semantics. | Rely on `Range`/`Content-Range`, not DATA frame sizes. |
| No final status due to timeout | Transport/TLS/stream reset. | Distinguish transport error from `416`/`500`; check connection logs. |

### 17.2. Ordered Diagnostic Checklist

1. **URI, method, and permissions:** is it a GET on an authorized file?
2. **Range request:** what exact `bytes=...` string was sent?
3. **Conditional fields:** are `If-Range`, `If-None-Match`, or `If-Match` present?
4. **Final response status:** `200`, `206`, `304`, `412`, `416`, or another error?
5. **`Content-Range`:** valid syntax, positions, and total length?
6. **`Content-Type`:** raw single-range body or `multipart/byteranges`?
7. **`Content-Length` and received bytes:** do byte counts match?
8. **`ETag`, `Content-Encoding`, `Vary`:** consistent with the saved data's selected representation?
9. **Response source:** origin or CDN/proxy?
10. **Transport:** did the stream complete or reset? Are safe correlation logs available?

### 17.3. Safe Diagnostic Log Example

```text
requestId=req-701
method=GET
route=/v1/files/{id}/download
resourceId=f-42
requestedRange=bytes=400-
responseStatus=206
servedRange=bytes 400-999/1000
etagVersion=file-v7
contentCoding=identity
actualBytesWritten=600
responseSource=origin
```

These fields are **not a mandatory HTTP standard**. Record `actualBytesWritten` only if actually measured, never inferred from headers. Never log tokens, active signed URLs, raw file bytes, or private data in shared logs. If `206` was served by a CDN, origin logs may contain no entry for that request.

## 18. Practice Scenarios with Answers

### Exercise 1 — Does Successful `206` Mean the Entire File Is Downloaded?

A server returns `206 Partial Content` with `Content-Range: bytes 0-99/1000`. Does the client have all 1,000 bytes yet?

**Answer:** **No.** The response delivers the first 100 bytes of a 1,000-byte representation; obtaining the whole file requires the remaining bytes or a verified full cached copy.

### Exercise 2 — `Content-Length` Differs from Total?

A `206` has `Content-Range: bytes 200-399/1000` and `Content-Length: 200`. Is there a contradiction?

**Answer:** **No.** Bytes 200–399 span 200 bytes; the total representation is 1,000 bytes.

### Exercise 3 — Range `0-0`

Request `Range: bytes=0-0` on a 1,000-byte file. What can a valid single-range `206` declare?

**Answer:** `Content-Range: bytes 0-0/1000` and `Content-Length: 1` when sending one byte.

### Exercise 4 — Range `100-249`

A file is 1,000 bytes long. How many bytes does `Range: bytes=100-249` request?

**Answer:** **150 bytes** (`249 − 100 + 1`).

### Exercise 5 — Open-Ended Range

A 1,000-byte file, `Range: bytes=400-`. What slice can a `206` response declare?

**Answer:** `Content-Range: bytes 400-999/1000`, with a 600-byte body.

### Exercise 6 — 200-Byte Suffix

A 1,000-byte file; the client sends `Range: bytes=-200`. If the server honors the range, where does the content sit?

**Answer:** **Bytes 800–999**, the last 200 bytes, not starting at byte 200.

### Exercise 7 — Suffix Longer Than Resource

A file is only 150 bytes long; request `bytes=-200`. Must the server return `416`?

**Answer:** **No.** The server can serve all 150 bytes in a `206`, or ignore Range and return `200`.

### Exercise 8 — Range Past End

A 1,000-byte file; client requests `Range: bytes=900-1200`. What `Content-Range` can a valid `206` use?

**Answer:** `Content-Range: bytes 900-999/1000`, because the actual last byte is 999.

### Exercise 9 — Unsatisfiable Range

A 1,000-byte file; request `bytes=2000-3000`. If `416` is returned, which header is typically helpful?

**Answer:** `Content-Range: bytes */1000`, reporting the current total length; it is **not** a served byte slice.

### Exercise 10 — Unknown Total Length

What does `Content-Range: bytes 100-199/*` mean?

**Answer:** Bytes 100–199 are served; **total length is unknown or undisclosed**, not 0 or infinite.

### Exercise 11 — Invalid Header

Is `Content-Range: bytes 100-199/150` valid?

**Answer:** **No.** End byte 199 cannot exist in a 150-byte representation (maximum valid index is 149).

### Exercise 12 — Does `Accept-Ranges: bytes` Force `206`?

A HEAD response advertises `Accept-Ranges: bytes`; a subsequent GET sends `Range` yet receives `200`. Is that necessarily a protocol bug?

**Answer:** **No.** The server may ignore Range or `If-Range` may have mismatched; the client must follow the final status and never append full `200`.

### Exercise 13 — Absent `Accept-Ranges`

A GET response has no `Accept-Ranges`. Can we conclude the endpoint definitely does not support Range?

**Answer:** **No.** Absence proves neither support nor lack of support; try a valid Range request where permitted and inspect the real response.

### Exercise 14 — `Accept-Ranges: none`

A server sends `Accept-Ranges: none`. How should the client interpret it?

**Answer:** The server indicates it **does not support range requests** for the resource; prepare to download in full or use another mechanism, and never send `Range: none=...`.

### Exercise 15 — Client Appending on `200`

A client saved the first 400 bytes and then receives `200 OK` with all 1,000 bytes. Should it append immediately?

**Answer:** **No.** Treat `200` as a full representation, replacing the temp file or restarting the download.

### Exercise 16 — Strong vs. Weak ETag

A server sends `ETag: W/"v7"`. Should the client send `If-Range: W/"v7"` for byte-accurate resumption?

**Answer:** **No.** Weak ETags are unsuitable for `If-Range` under strong comparison; use a strong validator or another integrity/versioning mechanism.

### Exercise 17 — File Version Changed

A client holds 400 bytes of v7 and sends `Range: bytes=400-` + `If-Range: "v7"`; the server now has v8 and returns full `200`. What should the client do?

**Answer:** Abandon splicing onto v7, accept full v8, and update the validator; never append v8 bytes onto the v7 partial.

### Exercise 18 — `If-None-Match` and `304`

A request carries `If-None-Match: "v7"` and `Range`, and the server returns `304`. Does `304` supply the missing bytes?

**Answer:** **No.** `304` has no response content. Preconditions are evaluated before Range; resuming requires an appropriate mechanism like `If-Range` with a strong validator.

### Exercise 19 — Two Ranges

A client sends `Range: bytes=0-9,100-109`. The server returns `multipart/byteranges`. Can the whole response body be written straight as 20 content bytes?

**Answer:** **No.** The body contains boundaries, CRLFs, and per-part headers. Parse each `Content-Range` and write at the right offsets; total body size exceeds 20 bytes due to MIME overhead.

### Exercise 20 — Outer `Content-Range` on Multipart?

A `multipart/byteranges` response has two parts. Should an outer response-level `Content-Range` specify a single span?

**Answer:** **No.** Each part carries its own `Content-Range`; the outer response does not carry a single range describing the entire multipart.

### Exercise 21 — Gzip Bytes or Text Bytes?

A server returns `Content-Encoding: gzip` and `Content-Range: bytes 0-99/640`. Does this correspond to 100 decompressed text bytes?

**Answer:** **No.** Byte offsets apply to the **gzip-encoded selected representation**, not 100 bytes of decompressed text.

### Exercise 22 — Binary File with `Content-Length` 100

A `206` response has `Content-Length: 100` and a `Content-Range` total of 2 GiB. Does that mean the original file is only 100 bytes?

**Answer:** **No.** `Content-Length` is the byte length of the **current response**; total representation length is declared via `Content-Range`.

### Exercise 23 — Empty File

A 0-byte file, request `Range: bytes=0-0`. Can the server return a dummy byte 0 to produce `206`?

**Answer:** **No.** An empty resource has no bytes to serve; the server can return `416` with `bytes */0` or ignore Range and return an empty `200`.

### Exercise 24 — `Range` and Permissions

A caller lacks permission to view a file yet tries `Range: bytes=0-0`. Should just one byte be allowed?

**Answer:** **No.** Partial downloads still require object-level authorization. Even `416`/HEAD can leak metadata if policy is not enforced.

### Exercise 25 — `206` Followed by Stream Failure

A server sends `206` with `Content-Length: 600` yet the network drops after the client receives 200 bytes. May the client mark the slice complete?

**Answer:** **No.** Count actually received bytes and verify integrity; never assume the entire slice arrived simply because the header declared 600.

### Exercise 26 — HTTP/2 DATA Frames

A client receives a `206` over HTTP/2 across multiple DATA frames. Does each DATA frame correspond to a byte-range part?

**Answer:** **No.** DATA frames are HTTP/2 framing, whereas `Content-Range` describes slices in the selected representation. They are not the same unit.

### Exercise 27 — Cache Policy Bug

A CDN splices `bytes 0-499/1000` from `"v7"` with `bytes 500-999/1000` from `"v8"` because URI and length match. What is wrong?

**Answer:** Two slices with different strong validators do not guarantee the same selected representation; splicing can produce a corrupted file. Caches must obey partial-combining and validator rules.

### Exercise 28 — `206` Response with Mismatched Metadata

A server returns `Content-Range: bytes 0-99/1000` while the body has only 99 bytes. What should the client do?

**Answer:** Do not treat the slice as valid to commit/splice; check for a truncated body/transport error and fail or retry per policy.

## 19. Design and Testing Checklist

| Question | Expectation |
|---|---|
| Does the endpoint have valid method/URI and object permissions? | `Range` never bypasses auth or alters target resource. |
| Does the client distinguish `206` from `200`? | `206` writes at offset; `200` is a full representation. |
| Is `Content-Range` valid in syntax and placement? | Single-range uses `bytes first-last/total`; multi-range places it per part. |
| Are `first`/`last`/`total` valid? | `0 <= first <= last < total` when total is known. |
| Does `Content-Length` match response content? | Single-range equals slice length; multi-range includes MIME overhead. |
| Is `Accept-Ranges` treated as a capability hint? | Yes, while final response status governs. |
| Handled `Accept-Ranges: none` or absent header? | Never assume `206` or definitive lack of support blindly. |
| Handled open/suffix/out-of-bounds ranges properly? | Inclusive arithmetic, clamped upper bound, empty files, and `416`. |
| Does `416` include total length when appropriate? | `Content-Range: bytes */N`, without leaking metadata before auth. |
| Handled `304`/`412` from preconditions? | Yes; never treat those responses as carrying file bytes. |
| Does `If-Range` use a strong validator? | Yes; weak ETags must never be used for byte-accurate resume. |
| Is the object kept stable while streaming? | Bytes, ETag, and total length stay consistent. |
| Checked selected representation/content coding? | Never splice identity with gzip or other variants. |
| Are `Vary` and cache policies accurate? | Never combine partials with differing validators/variants; never leak private files. |
| Multi-range has MIME parser and bounds? | Reads per-part `Content-Range`; prevents DoS/range floods. |
| Tested Spring `Resource`/Range on real deployed version? | Covers `200`/`206`/`304`/`416`/`If-Range`/multi-range/edge cases. |
| Client maintains temp files and integrity checks? | Never commits or splices with missing bytes. |
| Headers separated from body when using `curl`? | Uses `-D -` and `-o` or equivalent. |
| Tested through CDN/reverse proxies? | Status, ETag, `Content-Encoding`, cache, and actual bytes verified on final response. |
| Distinguished HTTP failures from transport failures? | Yes; never fabricates `500` when no final HTTP response arrived. |

## Summary

**`206 Partial Content` signals that the response served one or more slices of the selected representation; `Content-Range` states the actual byte slice and total length if known; `Accept-Ranges` merely advertises range-unit support.** `Content-Length` measures the **response content**, not the total file size in a `206`.

When requesting `Range: bytes=400-`, a client must still be ready for a **full `200` response** or **`416`**, as well as `304`/`412` from preconditions. Before splicing on resume, verify **status, `Content-Range`, strong ETag/`If-Range`, content coding, byte count, and integrity**. For multiple ranges, `multipart/byteranges` uses per-part **`Content-Range`**, differing from `multipart/form-data` uploads.

Treat every byte and file header as data requiring verification, keep authorization and caching consistent across client–CDN–origin, bound abusive multi-range requests, and never confuse **HTTP transport framing** with **representation ranges**.

**Reference standards:** RFC 9110 (*HTTP Semantics*, sections on Range Requests, `Content-Range`, `Accept-Ranges`, `If-Range`, `206`, and `416`); RFC 9111 (*HTTP Caching*, partial responses and combining stored responses); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 2046 (*MIME multipart syntax*). RFC 7233 is the historical document on Range Requests, whose HTTP semantics have been updated/integrated into RFC 9110. For Spring MVC `Resource`/`ResourceRegion`, Java `HttpClient`, `curl`, and CDNs, test against the **exact deployed versions and actual selected representations**.
