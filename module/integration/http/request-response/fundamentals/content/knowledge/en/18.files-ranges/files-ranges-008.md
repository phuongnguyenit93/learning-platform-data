# 416 Range Not Satisfiable and Validating Byte Ranges

A downloader has written 1,000 bytes to a temporary file and sends `Range: bytes=1000-` to fetch the rest. If the server's representation is also exactly **1,000 bytes** long, byte 1000 does not exist: valid positions are **0 through 999**. The server may return **`416 Range Not Satisfiable`**, along with `Content-Range: bytes */1000` to report the current length.

However, **`416` does not mean every `Range`-related error must return `416`**. A request may have invalid syntax, use an unsupported range unit, have one unsatisfiable interval alongside a satisfiable one, be overridden by `If-Range`, or simply be **ignored** by the server. Those scenarios produce different outcomes: `200`, `206`, `304`, `400`, `412`, or context-dependent errors.

This lesson belongs to the **Files and Ranges** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module, where learners explore the HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections, while analyzing caching, redirects, content negotiation, and transport errors. Here the focus is **determining whether a byte-range request can be satisfied, when `416` is semantically appropriate, and how clients must handle it without corrupting resumed files**.

After this lesson, you will be able to:

- Understand `416 Range Not Satisfiable` in the context of a **GET** for a *selected representation*.
- Distinguish `Range: bytes=...` (request) from `Content-Range: bytes */N` (`416` response).
- Validate **`start-end`**, **`start-`**, **`-suffixLength`**, multi-range lists, and empty files.
- Separate **syntactically invalid ranges**, **valid yet unsatisfiable ranges**, **served ranges**, and **ignored ranges**.
- Explain `200`/`206`/`304`/`412`/`416` alongside `If-Range`, strong ETags, `Content-Encoding`, and caching.
- Write boundary tests and spot overflow bugs, range floods, and implementation flaws in Java/Spring Boot.
- Use `curl` and Java `HttpClient` to diagnose issues and design a safe resumption algorithm.

## 1. Starting with the 0-Based Byte Model

Suppose the server holds a **16-byte ASCII** representation:

```text
Offset:  0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15
Byte:    0 1 2 3 4 5 6 7 8 9  A  B  C  D  E  F
Contiguous content: 0123456789ABCDEF
```

With length `N = 16`, valid byte indices are **`0` through `N - 1 = 15`**. HTTP byte ranges are **inclusive at both ends**.

| Range request | Servable positions | Length |
|---|---|---:|
| `bytes=0-0` | 0 | 1 |
| `bytes=0-3` | 0, 1, 2, 3 | 4 |
| `bytes=4-7` | 4, 5, 6, 7 | 4 |
| `bytes=10-15` | 10–15 | 6 |
| `bytes=15-15` | 15 | 1 |
| `bytes=16-` | No bytes, since start offset equals length | 0 |
| `bytes=99-100` | No bytes | 0 |

**Formula for a valid interval** from `first` to `last`:

\[
\operatorname{length} = \operatorname{last} - \operatorname{first} + 1.
\]

For instance, `bytes=0-99` requests **100 bytes**, not 99 bytes. If a file already has `N` bytes saved and the client sends `bytes=N-`, the request begins at the **first non-existent byte**. Even so, relying on `416` alone to confirm download completion is still a mistake: local data might be corrupted, from another version, or from a different content coding.

### 1.1. A Typical `416` Response

**Request:**

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=16-

```

**A valid possible response:**

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */16
Content-Length: 0
Cache-Control: no-store

```

This response **has no body**. `Content-Range: bytes */16` advertises the total length **16 bytes** of the selected representation; it does not advertise a served interval. `Cache-Control: no-store` is an **illustrative policy** for an API forbidding caches from retaining the response, not a mandatory header on every `416`.

### 1.2. Direct Comparison with `206` and `200`

If the request is `Range: bytes=12-` on the same 16-byte file, a server may respond:

```http
HTTP/1.1 206 Partial Content
Content-Type: text/plain; charset=us-ascii
Content-Range: bytes 12-15/16
Content-Length: 4

CDEF
```

The body `CDEF` literally contains four ASCII bytes.

If the server **ignores Range**, it may return the whole file:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=us-ascii
Content-Length: 16

0123456789ABCDEF
```

**`416` means the range request was not served**, **`206` carries a partial byte response**, and **`200` can return a full representation despite the client sending Range**. Always inspect the **final status** before writing bytes to a temp file.

## 2. Standard Semantics of `416 Range Not Satisfiable`

Under HTTP Semantics (RFC 9110), `416` indicates that **none of the ranges in the `Range` request field overlap the current extent of the selected representation**, or that the set of ranges was rejected because of excessive small/overlapping ranges. The most common `bytes` case is that **no byte in the selected representation falls within any specified range**.

### 2.1. Not Every Request Containing `Range` Reaches `416` Evaluation

Before evaluating ranges, the server must check conditions such as:

- Does the method define Range semantics? **`Range` is defined for `GET`**; servers ignore `Range` on other methods.
- Is the caller authorized to read the resource?
- Does the URI exist and has a selected representation been determined?
- Do request preconditions yield `304 Not Modified` or `412 Precondition Failed`?
- Does `If-Range` match the validator? If not, serve the full representation rather than applying the old range.
- Is the range unit supported? Servers must **ignore** `Range` with unrecognized units.
- Does the server decide to **ignore** a valid Range and return a full response?

Thus, seeing `Range: bytes=999999-` is **not enough to conclude the response must be `416`**. Examine the whole request and server serving logic.

### 2.2. *Satisfiability* Condition for a Byte-Range Set

Let `N` be the byte length of the **selected representation** after the server picks media type, content coding, and variant. A valid byte-range set is satisfiable if **at least one** of two conditions holds:

1. There is a **byte-range-spec** whose `first-pos` is **strictly less than `N`**.
2. There is a **suffix-byte-range-spec** with a **non-zero** `suffix-length`.

This condition defines **formal satisfiability of a byte-range set**, without requiring the server to always emit `206`. There is a subtle edge case: when `N = 0`, a **non-zero suffix-length still satisfies the formal RFC satisfiability definition**, yet an empty representation has no actual bytes to return in a single-range `206`. The server may ignore Range and return an empty `200`, or handle the zero-byte overlap with `416` per appropriate semantics/policy. Never emit a bogus `Content-Range: bytes 0-0/0`.

**Multiple ranges:** if even **one** range is satisfiable, the entire set is not unsatisfiable merely because other ranges lie past the end. The server can serve the matching parts, coalesce/select appropriate ranges, or ignore Range.

### 2.3. `416` Is Also Used for Unreasonable Range Floods

A request such as:

```http
Range: bytes=0-0,2-2,4-4,6-6,8-8,10-10,12-12,14-14
```

has many tiny parts. A set containing **many tiny, overlapping, or unreasonable intervals** may be rejected by the server to prevent resource abuse. **There is no hardcoded HTTP threshold** such as "more than 8 ranges must always return `416`"; policy depends on the application and server within protocol rules.

Not every multi-range request is an attack: PDF readers, media players, or downloaders can legitimately need non-contiguous slices. Policies should set reasonable bounds and test against supported clients.

### 2.4. `416` Does Not Mean "The File Never Existed"

`416` means **the range on a selected representation was not satisfied** in this request. It differs from:

| Status | Typical meaning |
|---|---|
| `404 Not Found` | Resource not found or hidden by policy. |
| `401 Unauthorized` | Missing valid credentials; includes appropriate challenge. |
| `403 Forbidden` | Insufficient permission to access the resource. |
| **`416 Range Not Satisfiable`** | Range rejected/unsatisfiable for the current representation. |
| `413 Content Too Large` | **Request content** too large; not an overly high GET offset. |
| `431 Request Header Fields Too Large` | **Request header fields** too large; not out-of-bounds Range. |
| `400 Bad Request` | May fit syntactically invalid requests/headers, depending on parser and context. |

If the caller is unauthorized, never rush to emit `416` revealing a secret file's size; enforce access policy first. **`416` must not serve as a signal that the caller has read access to the resource.**

## 3. Validating the Three Single-Range Forms

The standard range unit is `bytes`. A request can use three forms:

```text
Range: bytes=first-last
Range: bytes=first-
Range: bytes=-suffixLength
```

Each follows different rules. Never parse simply by counting hyphens and applying one formula.

### 3.1. Closed Form: `bytes=first-last`

Example:

```http
Range: bytes=100-199
```

If the representation is 1,000 bytes, this is bytes 100–199, **100 bytes**. Conditions:

- `first` and `last` are valid non-negative integers per Range syntax.
- `last >= first`; otherwise the byte-range-spec is malformed.
- To serve actual bytes, `first < N`.
- If `last >= N` while `first < N`, the server can **clamp the end to `N - 1`**.

For example, `bytes=900-1200` with `N = 1000` can produce:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 900-999/1000
Content-Length: 100

[100 actual bytes]
```

The bracketed line is a note, not 100 wire bytes.

### 3.2. Open-Ended Form: `bytes=first-`

```http
Range: bytes=400-
```

With `N = 1000`, bytes **400 through 999** can be served, totaling **600 bytes**. If `first = 999`, exactly **one byte** remains; if `first = 1000`, **no bytes remain**, so that range is unsatisfiable.

Requested byte count when valid:

\[
\operatorname{length} = N - first.
\]

Do not use `N - first + 1` for the open-ended form: the last byte is `N - 1`.

### 3.3. Suffix Form: `bytes=-suffixLength`

```http
Range: bytes=-200
```

With `N = 1000`, this requests the **last 200 bytes**: offsets **800–999**. This is not a request starting at byte 200. If the suffix exceeds file length:

```http
Range: bytes=-1200
```

then **all 1,000 bytes** can be served, e.g., `Content-Range: bytes 0-999/1000`. A suffix-length of **0** (`bytes=-0`) requests zero bytes and creates no satisfiable byte range.

For `N > 0` and suffix-length `S > 0`:

\[
\operatorname{actualLength} = \min(S,N),\quad
\operatorname{start}=N-\operatorname{actualLength},\quad
\operatorname{end}=N-1.
\]

### 3.4. Always Distinguish `bytes=200-` from `bytes=-200`

| On a 1,000-byte file | Returned slice when served |
|---|---|
| `Range: bytes=200-` | Bytes **200–999**, 800 bytes. |
| `Range: bytes=-200` | Bytes **800–999**, 200 bytes. |
| `Range: bytes=0-200` | Bytes **0–200**, 201 bytes. |
| `Range: bytes=200-200` | **Only byte 200**, 1 byte. |

This is a frequent bug when implementing a "fetch tail" feature or resumption algorithm. Whether the hyphen precedes or follows the number creates **two completely different operations**.

## 4. Boundary Decision Table for a 1,000-Byte Representation

Assume `N = 1000`, so valid byte indices are `0..999`:

| `Range` | Servable portion | Status when range is processed |
|---|---|---|
| `bytes=0-0` | `0–0`, 1 byte | Can be `206`. |
| `bytes=0-99` | `0–99`, 100 bytes | Can be `206`. |
| `bytes=0-999` | `0–999`, 1,000 bytes | Can be `206` even though it spans the whole file. |
| `bytes=0-1000` | Clamped to `0–999` | Can be `206`. |
| `bytes=999-999` | `999–999`, 1 byte | Can be `206`. |
| `bytes=999-` | `999–999`, 1 byte | Can be `206`. |
| `bytes=1000-` | **No bytes remaining** | `416` if rejected as unsatisfiable; or Range may be ignored. |
| `bytes=1000-1000` | **No bytes remaining** | Same. |
| `bytes=2000-3000` | **No bytes remaining** | Same. |
| `bytes=-1` | `999–999`, 1 byte | Can be `206`. |
| `bytes=-1000` | `0–999`, 1,000 bytes | Can be `206`. |
| `bytes=-1500` | `0–999`, 1,000 bytes | Can be `206`. |
| `bytes=-0` | No bytes from suffix | Unsatisfiable; `416` or fallback per rules. |
| `bytes=900-1200` | Clamped to `900–999`, 100 bytes | Can be `206`. |
| `bytes=100-99` | **Malformed byte-range-spec syntax** | Do not blindly return `416`; needs parse/ignore policy. |
| `bytes=0-9,2000-3000` | At least `0–9` is satisfiable | Do not treat whole set as completely unsatisfiable. |
| `bytes=2000-3000,3000-4000` | No interval satisfiable | Can be `416` if set is rejected. |

**Do not memorize the status column as an absolute requirement**: a server can ignore Range and return **`200 OK`**, or request preconditions/auth can yield another status. This table describes outcomes when the server decides to **evaluate** range satisfiability.

### 4.1. Byte 1000 Is the Start of the *Missing Tail*, Not an Existing Byte

A client that saved exactly 1,000 bytes might send `Range: bytes=1000-` thinking "fetch from the next byte." If the resource is still 1,000 bytes long, `416` can occur. Yet that **does not prove the temp file is complete and valid**:

- The temp file might have duplicated 20 bytes and missed 20 others.
- The server might have replaced the file with another of the same size.
- The client might have saved **decompressed bytes** while Range counts **content-encoded** bytes.
- The file might not have been flushed to disk, or its checksum might fail.

Therefore, **verify length, strong validator, and integrity** before promoting a temp file to completed status.

### 4.2. Empty Files Must Be Tested Explicitly

With `N = 0`, byte 0 does not exist:

```http
GET /files/empty.bin HTTP/1.1
Host: api.example.test
Range: bytes=0-0

```

One valid response:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */0
Content-Length: 0

```

Alternatively, the server can **ignore Range and return `200` with empty content**. Never emit `206` with `Content-Range: bytes 0-0/0`, because an empty representation has no bytes.

## 5. `Content-Range: bytes */N` in a `416` Response

In a single-range `206`, `Content-Range` states the **served range**:

```http
Content-Range: bytes 400-999/1000
```

In a `416`, it uses the **unsatisfied-range** form:

```http
Content-Range: bytes */1000
```

The two forms differ in **both syntax and semantics**.

### 5.1. What Does `*` **Before** `/` Mean?

In `Content-Range: bytes */1000`:

- `bytes` is the range unit name.
- `*` stands in for the **served range**, because this response **serves no byte interval**.
- `1000` is the total byte length of the **selected representation** when known by the server.
- This is **not** `Range` request syntax; requests use `Range: bytes=...`.

Never parse `bytes */1000` as `first = 0` and `last = 1000`. This asterisk does **not** mean the client requested the entire file.

### 5.2. The Total Parameter Is Not `Content-Length`

A `416` can have an **empty body**:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

Here:

| Value | Meaning |
|---|---|
| `Content-Range: bytes */1000` | The file/representation is currently reported as 1,000 bytes long. |
| `Content-Length: 0` | The **current response** carries zero content bytes. |
| `416` | The range request was not served. |

The numbers 1,000 and 0 naturally coexist here; **there is no contradiction**.

### 5.3. A `416` Response Can Carry Explanatory Content

Not every `416` has an empty body. An API may return Problem Details:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Type: application/problem+json
Content-Range: bytes */1000
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/range-not-satisfiable",
  "title": "Requested range is not satisfiable",
  "status": 416,
  "detail": "No requested byte interval can be served.",
  "code": "RANGE_NOT_SATISFIABLE"
}
```

This example **omits HTTP message framing** and omits `Content-Length` since the displayed JSON must be properly byte-encoded in a real response. `code` is an application extension, not a mandatory RFC 9457 member.

Never send `Content-Length: 0` **together with** a JSON body like the above; the two would contradict. Clients must treat a `416` body as an **error**, never appending that JSON to a downloaded file.

### 5.4. `Content-Range` in `416` Should Be Sent When Length Is Known

Under RFC 9110, a server generating `416` for a byte-range request **should** include `Content-Range` with the **current length** of the selected representation whenever determinable. This metadata helps the client:

1. See whether its offset exceeded the current size.
2. Compare the saved temp file against the representation's total length.
3. Detect that the resource was truncated or changed version.
4. Decide whether to restart in full or verify completion.

**`Content-Range` does not replace ETags, checksums, or permission checks.** For private files, revealing the exact size can itself be sensitive.

### 5.5. Never Emit the Wrong `Content-Range` on `206` or `200`

| Response | Standard usage |
|---|---|
| Single-range `206` | `Content-Range: bytes first-last/total`. |
| `206 multipart/byteranges` | Each **part** carries `Content-Range`; never place a single outer `Content-Range`. |
| `416` for byte-range request | `Content-Range: bytes */total` when length is known. |
| Full `200 OK` response | Do not attach `Content-Range` pretending a full response is partial. |
| `304 Not Modified` | No content; not a byte-range response. |

In `206`, `bytes first-last/*` can be used if total length is genuinely unknown; when total length is known, supply the accurate value. `bytes */N` is strictly the **unsatisfied** form, not a served content slice.

## 6. Multiple Intervals: What If **One** Interval Is Satisfiable?

A `Range` header can contain a **list** of multiple intervals:

```http
Range: bytes=0-9,2000-3000
```

For a 1,000-byte file:

- Interval `0–9` is **satisfiable**, spanning 10 bytes.
- Interval `2000–3000` is **unsatisfiable**, lying past the end.
- The **set as a whole** is not "completely unsatisfiable" just because the second interval is out of bounds.

The server can serve the matching portion or ignore Range per policy; **do not mechanically return `416` for the entire set just because one interval is out of bounds**.

### 6.1. Three Examples to Distinguish

| Request on total 1,000 | Which interval is satisfiable? | Conclusion |
|---|---|---|
| `bytes=0-9,2000-3000` | `0–9` | **At least one** satisfiable interval exists. |
| `bytes=800-1200,1300-1400` | Clamped `800–999` | **At least one** satisfiable interval exists. |
| `bytes=1100-1200,1300-1400` | None | Unsatisfiable set; `416` may be appropriate. |

A server may enforce policy **rejecting overly complex range sets** even when part is satisfiable; in that case, distinguish "rejected due to count/layout policy" from "no overlapping bytes." Return an appropriate status and error details rather than promising every set with one valid range yields `206`.

### 6.2. When the Server Serves Multiple Intervals

Request:

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=0-9,100-109

```

A multi-range `206` response can use **`multipart/byteranges`**:

```text
HTTP/1.1 206 Partial Content
Content-Type: multipart/byteranges; boundary=RangeBoundary42
ETag: "file-v7"

--RangeBoundary42
Content-Type: application/octet-stream
Content-Range: bytes 0-9/1000

[first 10 bytes]
--RangeBoundary42
Content-Type: application/octet-stream
Content-Range: bytes 100-109/1000

[10 bytes at offset 100]
--RangeBoundary42--
```

This is a **structural model**, not 20 complete file bytes: real MIME uses CRLF, valid delimiters, and actual byte payloads per part.

**Never place** `Content-Range: bytes 0-109/1000` on the outer response as though the whole body were one contiguous slice. Each part declares **its own range**. If an outer `Content-Length` is used, it must include **all MIME overhead**.

### 6.3. `multipart/byteranges` Is Not `multipart/form-data`

| Feature | `multipart/byteranges` | `multipart/form-data` |
|---|---|---|
| Typical context | GET downloading **multiple slices** in response. | Form/file upload in request. |
| Each part has | `Content-Range`, matching media type. | `Content-Disposition: form-data; name="..."`. |
| Part meaning | A slice of the **same selected representation**. | A distinct form field, file, or metadata part. |
| Data assembly | Write bytes to **exact offsets**. | Bind fields by application `name`. |

A resuming client must never write an entire `multipart/byteranges` body straight to a file as raw bytes and treat it as complete. Parse the MIME structure and inspect each part's `Content-Range`.

### 6.4. Defending Against Excessive Range Requests

A request carrying hundreds of tiny/overlapping intervals can trigger:

- Non-contiguous filesystem or object-storage read I/O.
- CPU cost parsing, sorting, and merging intervals.
- Inflated MIME boundary/part-header sizes.
- Increased cache misses and CDN-to-origin traffic.
- High network/CPU cost relative to useful bytes transferred.

HTTP allows servers to reject abusive range sets, ignore Range, or serve the full representation. Servers should **cap range count, total overhead, concurrency, request rate, and read resources**; there is no obligation to serve arbitrary requests listing thousands of slices.

## 7. **Malformed** Range vs. **Unsatisfiable** Range

This distinction is vital when designing error handling.

### 7.1. Unsatisfiable: Syntax May Be Valid

```http
Range: bytes=2000-2999
```

This is a syntactically valid byte-range-spec, yet on a 1,000-byte file it **has zero bytes** to return. `416` with `Content-Range: bytes */1000` is a reasonable response.

### 7.2. Malformed Syntax: `last` Less Than `first`

```http
Range: bytes=900-800
```

Per byte-range-spec syntax, `last-pos` must be greater than or equal to `first-pos`. This request has **malformed interval syntax**, distinct from a syntactically valid range lying past the end of the file.

Depending on parser and context, the server may ignore Range, reject the malformed request, or respond otherwise appropriately. **There is no rule claiming every syntactically broken header must receive `416`**, because `416` primarily indicates a range cannot be served or was rejected under Range semantics.

### 7.3. Missing Numbers, Unknown Units, or Unusual Characters

| Illustrative header | Issue to recognize |
|---|---|
| `Range: bytes=` | No range-spec provided. |
| `Range: bytes=--100` | Invalid hyphen syntax. |
| `Range: bytes=abc-def` | Invalid byte positions. |
| `Range: bytes=100-50` | `last-pos` less than `first-pos`. |
| `Range: bytes=-0` | Suffix-length 0; yields no satisfiable byte range. |
| `Range: items=0-10` | Range unit `items` is unknown to this HTTP server: **ignore Range**. |
| `Range: bytes=999999999999999999999999999-` | Huge integer; parser must avoid overflow. |

A server understanding `bytes` that receives `items` **must ignore** Range with an unsupported unit per RFC. It must not reinterpret `items` as `bytes` or emit `416` merely for an unrecognized unit.

### 7.4. `Range` Does Not Apply to POST as an Upload Protocol

`Range` is defined in **GET** semantics. If a request sends:

```http
POST /v1/files HTTP/1.1
Host: api.example.test
Range: bytes=0-99
Content-Type: application/octet-stream

[actual uploaded bytes]
```

`Range` does **not** turn POST into "upload chunk 0–99"; servers ignore `Range` on methods where Range semantics are undefined. Partial uploads require a **dedicated protocol/endpoint with session, offset, part IDs, and rules**. Never confuse `Content-Range` of a `206` download with modifying part of a resource via PUT.

### 7.5. Huge Numbers in Headers Must Be Parsed Without Overflow

With a very long numeric string:

```http
Range: bytes=184467440737095516160-184467440737095516999
```

never parse into an `int` that overflows negative and accidentally seeks before the start of the file. Parsers must enforce bounds, check numeric limits, **never allocate memory proportional to client-supplied range lengths**, and never let abnormal requests crash the server.

If an API needs to handle numbers larger than backend storage limits, convert safely with explicit bounds rather than silently truncating `first` or `last`.

## 8. Order of Status Decisions: Preconditions, `If-Range`, and Policy

`Range` is processed only when a GET **without Range** would produce `200 OK`. Other HTTP conditions can prevent the request from ever reaching range checks.

### 8.1. `If-None-Match` Can Yield `304` Before Range Is Applied

```http
GET /files/report.pdf HTTP/1.1
Host: api.example.test
If-None-Match: "file-v7"
Range: bytes=400-

```

If the cache validator matches and relevant conditions hold, the server can return:

```http
HTTP/1.1 304 Not Modified
ETag: "file-v7"
Cache-Control: private, max-age=60

```

**`304` carries no content.** It cannot be appended onto a temp file as bytes 400–999. `If-None-Match` tests **representation freshness**, not replacing `If-Range` when completing missing file bytes.

### 8.2. Mismatched `If-Match` Can Yield `412`

Suppose a client sends `If-Match: "file-v6"` while the server holds `"file-v7"`. Depending on request and precondition order, the response may be **`412 Precondition Failed`** before `Range` is evaluated.

### 8.3. Mismatched `If-Range` Causes Range to Be Ignored

Suppose the client saved **the first 400 bytes of version v7**, while the server now has v8:

```http
GET /files/report.pdf HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Range: "file-v7"

```

When the validator mismatches, the server ignores Range and can return:

```http
HTTP/1.1 200 OK
ETag: "file-v8"
Content-Length: 1000

[full v8 representation]
```

**Never return `416` just because offset 400 exceeds a shorter new file** when a mismatched `If-Range` already requires returning the full file. `If-Range` exists to stop cross-version byte splicing.

### 8.4. `If-Range` Requires a Strong Validator

For entity tags:

```text
ETag: "file-v7"      # strong
ETag: W/"file-v7"    # weak
```

These two lines are **two separate examples**, never sent simultaneously. A client **must not generate `If-Range` with a weak ETag**: byte splicing requires strong comparison. `If-Range` can also carry an HTTP-date if that date qualifies as a strong validator under HTTP rules; never assume every `Last-Modified` proves identical bytes.

### 8.5. Logical Decision Flow

```mermaid
flowchart TD
    A["GET with Range"] --> B["Check authentication, permissions, and selected representation"]
    B --> C{"Without Range, would result be 200?"}
    C -- "No: 304/412/404/403..." --> D["Return corresponding status; Range not processed"]
    C -- "Yes" --> E{"If-Range present and matching?"}
    E -- "Mismatch" --> F["Ignore Range, return full 200"]
    E -- "Absent or match" --> G{"Range unit known and server willing to process?"}
    G -- "No" --> F
    G -- "Yes" --> H{"At least one byte-range satisfiable?"}
    H -- "Yes" --> I["206: exact bytes + Content-Range"]
    H -- "No / set rejected" --> J["416 when appropriate: may include bytes */N"]
```

This diagram simplifies malformed-header handling, proxy statuses, and limit policies. It helps distinguish **different decision points** without replacing real HTTP parsers/frameworks.

## 9. `416` Must Be Evaluated Against the **Selected Representation**

A URL does not always map to a single immutable byte sequence. Servers select representations based on `Accept`, `Accept-Language`, `Accept-Encoding`, and resource state.

### 9.1. Length Can Differ Across Representations

Illustrative table:

| Variant | `Content-Type` | `Content-Encoding` | Hypothetical total bytes |
|---|---|---|---:|
| Identity text | `text/plain; charset=utf-8` | None | 1,000 |
| Same text, gzipped | `text/plain; charset=utf-8` | `gzip` | 420 |
| Rendered PDF | `application/pdf` | None | 12,000 |

For the same request `Range: bytes=500-`:

- 1,000-byte identity: **can** return bytes 500–999.
- 420-byte gzip: **has no byte 500**, so the range does not overlap the selected representation.
- 12,000-byte PDF: **can** return bytes 500–11999.

Thus, `416` cannot be determined from one raw file's size in storage while **ignoring which variant was actually selected**.

### 9.2. `Content-Encoding` Affects Range Byte Offsets

When a response has `Content-Encoding: gzip`, byte-range offsets apply to the **content-encoded representation**, not the decompressed text. A client that receives partial gzip bytes and auto-decompresses them to disk will lose alignment with `Content-Range` offsets.

Example:

```http
GET /docs/guide.txt HTTP/1.1
Host: docs.example.test
Accept-Encoding: gzip
Range: bytes=500-

```

If the gzip representation is 420 bytes long, the request does not overlap that variant's bytes. The server may ignore Range and send `200`, or if rejecting as unsatisfiable, return `416` with the **420-byte gzip length**, not the 1,000-byte identity length. Always check the final response and server policy.

### 9.3. `Vary` Helps Caches Select the Right Variant

A response chosen by `Accept-Encoding` may carry:

```http
Vary: Accept-Encoding
ETag: "guide-gzip-v7"
Content-Encoding: gzip
```

Never reuse the gzip variant's ETag as a strong validator for the identity variant when their byte sequences differ. A CDN or cache combining slices from two variants will corrupt the file despite identical URI and filename.

### 9.4. Never Treat a ZIP File as HTTP Gzip Coding

`Content-Type: application/zip` describes the ZIP file format; it does **not** imply `Content-Encoding: gzip`. If an object is a 5 MiB ZIP file transmitted raw (identity), range offsets operate on **those ZIP bytes**. Never decompress the ZIP and use post-extraction offsets for HTTP `Range`.

### 9.5. `Content-Length` and `Content-Range` Measure Different Things

A response:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 400-499/1000
Content-Length: 100

[100 actual bytes]
```

states the current response is 100 bytes and the full representation is 1,000 bytes.

A `416`:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

states there is no body and the representation is 1,000 bytes long. **`Content-Length: 0` must never be treated as total representation length when evaluating satisfiability.**

## 10. `416` During Resume: What Must the Client Do?

The most common scenario:

```text
Client has a local temp file: 1,000 bytes
Client sends Range: bytes=1000-
Server returns 416, Content-Range: bytes */1000
```

A client might think "great, I already have all 1,000 bytes!" That **may be true regarding byte count**, yet it does not prove the **right** content was downloaded.

### 10.1. Scenario A: Temp File Appears Complete

If:

1. Local byte count equals 1,000.
2. Total length in the `416` response is also 1,000.
3. The client holds a **strong ETag** that still matches the selected representation.
4. Content coding/variant is consistent.
5. Temp file integrity passes per contract.

then the client may proceed to finish the download, or run a conditional HEAD/GET to confirm accuracy. Yet **`416` + matching byte count alone is never enough**.

### 10.2. Scenario B: Temp File Is Longer Than Remote

```text
Local partial: 1,000 bytes
Server current representation: 800 bytes
Request: Range: bytes=1000-
Response: 416, Content-Range: bytes */800
```

The file may have been truncated, pointed to the wrong object, used a different content coding, or come from an older version. **Never truncate the local file from 1,000 down to 800 assuming it is valid.** Verify the validator; typically restart the full download or report a version change.

### 10.3. Scenario C: Temp File Is Shorter Than Remote, Yet Range Was Wrong

```text
Local verified prefix: 400 bytes
Remote total: 1,000 bytes
Client mistakenly sends Range: bytes=1200-
Response: 416, Content-Range: bytes */1000
```

Here **more data definitely remains**, yet the client computed the offset wrongly. Fix the offset calculation instead of concluding "the server lacks Range support" or "the download is complete."

### 10.4. Scenario D: `If-Range` Mismatches and Server Returns Full `200`

The client holds 400 bytes of v7 while the server now has v8:

```http
GET /files/report.pdf HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Range: "v7"

```

The server evaluates the validator mismatch and returns `200` with full v8. This is `If-Range` working as intended: **never splicing bytes across two versions**.

### 10.5. Resume Status Handling Table

| Final response | Meaning | Correct action |
|---|---|---|
| Single-range `206` | Part of representation returned. | Validate `Content-Range`/validator/coding; write at exact offset. |
| `206 multipart/byteranges` | Multiple MIME parts. | Parse each part and write at its offset. |
| `200` | Full selected representation. | Restart/overwrite temp file; never append blindly. |
| **`416`** | Range not served. | Compare `bytes */N`, version, local prefix, integrity; never auto-declare done. |
| `304` | No response content; cache validator matched. | Handle cached representation/metadata; never append. |
| `412` | Precondition failed. | Check validator/preconditions; never append. |
| `401`/`403`/`404` | Auth, permissions, or missing resource. | Never treat error bodies as file bytes. |
| No final status | Transport/TLS/stream failure. | Keep verified bytes; bounded retry per policy. |

### 10.6. Reference Resumption Algorithm

A client can store metadata (an **application-defined** format):

```json
{
  "resourceId": "f-42",
  "selectedEncoding": "identity",
  "strongEtag": "\"file-v7\"",
  "expectedLength": 1000,
  "verifiedPrefixBytes": 400,
  "tempFileId": "download-f-42.part"
}
```

Then:

1. Preserve the same URL/representation and proper auth/permissions.
2. Compute offset from **bytes written and verified**, never from progress UI.
3. If a strong validator exists, send `Range: bytes=N-` + `If-Range: "etag"`.
4. Inspect **status before deciding to append**.
5. On `206`, verify start/end/total, ETag, and content coding, then write at the exact offset.
6. On `416`, inspect `Content-Range: bytes */total`; verify local length and strong validator before declaring completion; on mismatch, restart or resynchronize.
7. On `200`, replace the temp file with the new full representation.
8. If checksum/digest is supported by the API, verify it once all bytes arrive.
9. Publish/rename the temp file only after byte count, validator, and integrity all pass.

```mermaid
flowchart TD
    A["Have N verified local bytes"] --> B["GET Range: bytes=N- + If-Range if strong ETag"]
    B --> C{"Final status?"}
    C -- "206" --> D["Verify Content-Range + ETag + coding + body count"]
    D --> E{"Valid slice?"}
    E -- "Yes" --> F["Write at offset, check integrity"]
    E -- "No" --> G["Discard unsafe partial / restart"]
    C -- "416" --> H["Read bytes */total if present"]
    H --> I{"Local length, version, and integrity match?"}
    I -- "Yes" --> J["Confirm completion per contract"]
    I -- "No" --> G
    C -- "200" --> K["Replace temp file with full representation"]
    C -- "304 / 412 / 4xx / 5xx" --> L["Handle status, do not append"]
    C -- "No response" --> M["Transport error, bounded retry"]
```

### 10.7. Never Use `416` as an "Existence Check" API

Sending huge Range offsets to probe a file's existence or size leaks metadata if the backend returns `Content-Range` before checking permissions. For private files, provide an **authorized** metadata/HEAD endpoint or enforce auth before every GET/Range.

## 11. Java: Computing **Byte Intervals** Without Hand-Rolling an HTTP Parser

To understand the arithmetic, let us write a helper solely responsible for **converting already-parsed numbers into actual byte intervals**. It is not a full HTTP Range parser.

### 11.1. `RangeBounds` Class Using `long` and `Optional`

Java 17+ example:

```java
import java.util.Optional;

public final class RangeBounds {
    private RangeBounds() {}

    public record Slice(long start, long end, long total) {
        public Slice {
            if (total <= 0 || start < 0
                    || end < start || end >= total) {
                throw new IllegalArgumentException("Invalid slice");
            }
        }

        public long length() {
            return end - start + 1;
        }

        public String contentRange() {
            return "bytes " + start + "-" + end + "/" + total;
        }
    }

    // Syntax "first-last" already parsed into two non-negative numbers.
    public static Optional<Slice> closed(
            long first, long requestedLast, long total) {
        requireTotal(total);
        if (first < 0 || requestedLast < first) {
            throw new IllegalArgumentException("Malformed byte range");
        }
        if (first >= total) {
            return Optional.empty();
        }
        long actualLast = Math.min(requestedLast, total - 1);
        return Optional.of(new Slice(first, actualLast, total));
    }

    // Syntax "first-" already parsed.
    public static Optional<Slice> open(long first, long total) {
        requireTotal(total);
        if (first < 0) {
            throw new IllegalArgumentException("Invalid first position");
        }
        if (first >= total) {
            return Optional.empty();
        }
        return Optional.of(new Slice(first, total - 1, total));
    }

    // Syntax "-suffixLength" already parsed.
    public static Optional<Slice> suffix(long count, long total) {
        requireTotal(total);
        if (count < 0) {
            throw new IllegalArgumentException("Invalid suffix length");
        }
        if (count == 0 || total == 0) {
            return Optional.empty();
        }
        long actual = Math.min(count, total);
        return Optional.of(
                new Slice(total - actual, total - 1, total));
    }

    private static void requireTotal(long total) {
        if (total < 0) {
            throw new IllegalArgumentException("Negative length");
        }
    }
}
```

This helper is useful for testing **arithmetic**, yet has key limitations:

- It accepts **already-parsed `long` values**, does not parse raw `Range` headers, and knows nothing about range units, whitespace, commas, values exceeding `long`, HTTP preconditions, or `If-Range`.
- `Optional.empty()` here means **no actual byte slice exists to return** for that single spec; it is **not an official state machine deciding when the whole request must return `416`**. In particular, suffixes and empty files carry the formal RFC "satisfiability" nuance noted in Section 2.
- `IllegalArgumentException` represents helper syntax/input errors, **not an automatic mapping to HTTP `416`**.
- Does not handle multi-range sets, content coding, caching, strong validators, or streaming.
- For lengths exceeding `Long.MAX_VALUE` or overly long digit strings, the outer parser must reject/bound them safely.

### 11.2. Testing Calculations with JUnit 5

Example test cases:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class RangeBoundsTest {
    @Test
    void closedRangeIsInclusive() {
        var slice = RangeBounds.closed(0, 99, 1000).orElseThrow();
        assertEquals(100, slice.length());
        assertEquals("bytes 0-99/1000", slice.contentRange());
    }

    @Test
    void clampsLastToRepresentationEnd() {
        var slice = RangeBounds.closed(900, 1200, 1000)
                .orElseThrow();
        assertEquals(900, slice.start());
        assertEquals(999, slice.end());
        assertEquals(100, slice.length());
    }

    @Test
    void firstEqualToTotalHasNoBytes() {
        assertTrue(RangeBounds.open(1000, 1000).isEmpty());
    }

    @Test
    void suffixIsNotOpenRange() {
        var slice = RangeBounds.suffix(200, 1000).orElseThrow();
        assertEquals(800, slice.start());
        assertEquals(999, slice.end());
    }

    @Test
    void suffixLongerThanFileReturnsWholeFile() {
        var slice = RangeBounds.suffix(1200, 1000).orElseThrow();
        assertEquals(0, slice.start());
        assertEquals(1000, slice.length());
    }

    @Test
    void emptyFileHasNoActualByteSlice() {
        assertTrue(RangeBounds.open(0, 0).isEmpty());
        assertTrue(RangeBounds.suffix(1, 0).isEmpty());
    }

    @Test
    void reverseRangeIsMalformedInsteadOfOutOfBounds() {
        assertThrows(IllegalArgumentException.class,
                () -> RangeBounds.closed(900, 800, 1000));
    }
}
```

These test the **arithmetic helper**, not whether Spring MVC returns the right HTTP status and headers. Always write **HTTP integration tests** covering the layers actually handling GET/Range.

### 11.3. Never Build a Parser with `String.split("-")`

Byte-range syntax includes suffixes like `-200`, multi-range lists like `0-99,200-299`, huge numbers, unsupported units, and malformed inputs. A quick homemade parser can easily:

- Split `-200` into an empty string and `200` and misinterpret it as `0-200`.
- Accept `100-99` or produce negative lengths.
- Overflow when parsing huge numbers into `int`.
- Skip preconditions/`If-Range`.
- Emit `206` yet read the wrong byte count from the stream.

Use your HTTP server/framework's maintained Range parser; `RangeBounds` illustrates arithmetic **only after controlled parsing**.

## 12. Spring MVC: Serving `Resource` and Handling `416` at the Right Layer

In Spring Boot 3 / Spring MVC, an application can return `Resource` via `ResponseEntity<Resource>`; depending on version, resource type, converters, and response conditions, Spring MVC can handle Range requests without writing a full parser from scratch.

### 12.1. Illustrative Controller: Authorizing Before Reading the File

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
        String safeDownloadName,
        MediaType verifiedMediaType,
        String strongEtag) {
}

@RestController
@RequestMapping("/v1/files")
class FileDownloadController {
    private final FileCatalog catalog;

    FileDownloadController(FileCatalog catalog) {
        this.catalog = catalog;
    }

    @GetMapping("/{id}/download")
    ResponseEntity<Resource> download(@PathVariable String id) {
        // Catalog must check principal, tenant, and object permissions.
        // Never take paths directly from id or caller-sent filenames.
        DownloadAsset file = catalog.authorizedAsset(id);
        Resource content =
                new FileSystemResource(file.serverControlledPath());

        ContentDisposition disposition = ContentDisposition
                .attachment()
                .filename(file.safeDownloadName())
                .build();

        return ResponseEntity.ok()
                .contentType(file.verifiedMediaType())
                .header(HttpHeaders.CONTENT_DISPOSITION,
                        disposition.toString())
                .header("Accept-Ranges", "bytes")
                .eTag(file.strongEtag())
                .body(content);
    }
}
```

`FileCatalog` is a **hypothetical service** implemented by the application. `authorizedAsset` must authenticate and enforce object-level authorization; storage keys/paths must be server-controlled, media types verified, and download filenames sanitized. Strong ETags must represent the **bytes of the selected representation**, not just filename or size.

**Important:** this code illustrates controller structure and **does not guarantee automatic Range support** across every environment. Verify:

- Your exact Spring Framework/Spring Boot version and servlet container.
- `Resource` type: `FileSystemResource` is typically re-readable; `InputStreamResource` may be single-read and incompatible with some Range handlers.
- Initial status must be `200` for framework Range support to engage.
- Message converters, `HttpRange`/`ResourceRegion`, and conditional-request configuration.
- Whether `If-Range` evaluates cleanly with ETag and whether `416` emits proper `Content-Range`.
- Whether the file stays immutable during streaming.

**Never add `Accept-Ranges: bytes` and assume the controller produces `206`/`416` accurately.** Measure real responses with integration tests.

### 12.2. When Generating `416` Manually, Emit Appropriate Metadata

Suppose your code **has already verified** the byte-range request is well-formed, has zero overlapping bytes, and passed authorization. A response helper can return:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;

static ResponseEntity<Void> rangeNotSatisfiable(long totalBytes) {
    if (totalBytes < 0) {
        throw new IllegalArgumentException("Negative representation length");
    }
    return ResponseEntity.status(416)
            .header(HttpHeaders.CONTENT_RANGE, "bytes */" + totalBytes)
            .build();
}
```

This is only an **illustrative helper** inside a Java class with appropriate imports. **Never call this helper for parse errors, unsupported units, `Range` on POST, or before checking `If-Range`/preconditions.** Call it only once upstream logic confirms **`416` is the proper status**.

### 12.3. Why Not Hardcode `206` for the Entire File?

Wrong:

```java
// WRONG: if Resource still holds the entire file and lacks valid Content-Range.
return ResponseEntity.status(206).body(content);
```

`206` must contain the data of the served range(s). For a single range, the server needs `Content-Range: bytes first-last/total` and the exact byte slice. For multiple ranges, it needs well-formed `multipart/byteranges` or another valid handling. **Setting status 206 does not make Spring slice the stream automatically.**

### 12.4. Risks When Implementing Byte Slicing Yourself

A custom Range implementation must:

1. Parse range units/syntax and cap range lengths and counts.
2. Separate malformed from unsatisfiable.
3. Select the representation and declare accurate media type, content coding, and validator.
4. Evaluate preconditions and `If-Range` per spec before inspecting byte offsets.
5. Compute clamped `start`/`end` bounds without overflow.
6. Seek/skip exact bytes; for non-seekable streams, decide whether Range can even be supported.
7. Return `206`/`416`/`200` with consistent headers and body.
8. Ensure the object's bytes do not mutate between measuring size/ETag and streaming.
9. Handle partial I/O failures, client disconnects, and cleanup.

When storage is large files or an object store, consider `ResourceRegion`/`HttpRange`, framework support, CDN handling, or tested object-storage Range APIs instead of building parsers and stream slicers from scratch.

## 13. `curl`: Reproducing `416` and Observing Responses

These examples use a **hypothetical** test endpoint `http://localhost:8080/files/example.bin`, assuming a **1,000-byte** selected representation without content-coding changes. If no server or file exists, commands may fail; these are **test scenarios**, not guaranteed outputs.

### 13.1. Requesting a Valid Byte as a Baseline

```bash
curl --http1.1 \
  -r 999-999 \
  -D - \
  -o ./last-byte.bin \
  'http://localhost:8080/files/example.bin'
```

If the server supports Range and returns `206`, expect `Content-Range: bytes 999-999/1000` with **1 content byte**. Still read the actual status; the server has the right to ignore Range and return full `200`.

### 13.2. Requesting Starting Exactly Past the File

```bash
curl --http1.1 \
  -r 1000- \
  -D - \
  -o ./range-result.body \
  'http://localhost:8080/files/example.bin'
```

If the server rejects it as unsatisfiable, you may observe:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

**Never inspect `range-result.body` alone to draw conclusions**: it may be empty on `416`, contain structured error JSON, or even contain the full file if the server ignored Range and returned `200`.

### 13.3. Testing a Request Extending Past End of File

```bash
curl --http1.1 \
  -r 900-1200 \
  -D - \
  -o ./tail-result.bin \
  'http://localhost:8080/files/example.bin'
```

This is **not** a completely unsatisfiable range: on a 1,000-byte file, bytes **900–999** exist. A `206` can return **100 bytes** with `Content-Range: bytes 900-999/1000`.

### 13.4. Suffix Shorter and Longer Than File

```bash
curl --http1.1 -r -100 \
  -D - -o ./last-100.bin \
  'http://localhost:8080/files/example.bin'

curl --http1.1 -r -1500 \
  -D - -o ./last-1500.bin \
  'http://localhost:8080/files/example.bin'
```

For a 1,000-byte file, the first requests the last 100 bytes; the second can be served with **all 1,000 bytes** in a `206` response.

### 13.5. One Satisfiable Range and One Unsatisfiable Range

```bash
curl --http1.1 \
  -H 'Range: bytes=0-9,2000-3000' \
  -D - \
  -o ./mixed-ranges.body \
  'http://localhost:8080/files/example.bin'
```

If the server serves the matching portion in `206`, inspect the actual `Content-Type` and `Content-Range`. Do not force `416` solely because the second range lies past the file. If the server sends MIME multipart, **never save the entire MIME body as a single assembled binary file**.

### 13.6. `If-Range` When the File Changed

```bash
curl --http1.1 \
  -H 'Range: bytes=400-' \
  -H 'If-Range: "old-v7"' \
  -H 'Accept-Encoding: identity' \
  -D - \
  -o ./resume-result.bin \
  'http://localhost:8080/files/example.bin'
```

When the validator mismatches, the response can be **full `200`**. The command only saves the body; a real downloader must decide whether to overwrite or append after checking status/validator.

### 13.7. HEAD and Bodyless Metadata

```bash
curl --http1.1 -I \
  'http://localhost:8080/files/example.bin'
```

HEAD is useful for observing `Content-Length`, `ETag`, `Content-Type`, and `Accept-Ranges` **without downloading content**. Absence of `Accept-Ranges` **does not prove** lack of support; test an actual Range GET in an authorized environment when needed.

### 13.8. Keep Headers and File Bytes Separate

These examples use `-D -` to print headers and `-o` to save the body. Never run `curl -i -o ./file.bin` assuming the file holds clean binary bytes, as headers may be mixed into the output depending on invocation.

When testing file downloads, log **status**, **`Content-Range`**, **`Content-Length`**, **`Content-Encoding`**, **`ETag`**, and **actual received bytes**. Use non-sensitive test data; never share logs containing tokens, cookies, or signed URLs.

## 14. Java `HttpClient`: Observing a `416` Response

Java 11+ provides `java.net.http.HttpClient`. The example below deliberately targets a **small test file**, because `BodyHandlers.ofByteArray()` reads the entire body into memory even if the response is a full `200`.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class UnsatisfiedRangeProbe {
    public static void main(String[] args) throws Exception {
        var client = HttpClient.newHttpClient();
        var request = HttpRequest.newBuilder(
                        URI.create("http://localhost:8080/files/example.bin"))
                .header("Range", "bytes=1000-")
                .header("Accept-Encoding", "identity")
                .GET()
                .build();

        var response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Content-Range: "
                + response.headers().firstValue("Content-Range")
                        .orElse("(not present)"));
        System.out.println("Content-Length: "
                + response.headers().firstValue("Content-Length")
                        .orElse("(not present)"));
        System.out.println("Received bytes: " + response.body().length);
    }
}
```

Possible actual outcomes differ:

| Actual outcome | Explanation |
|---|---|
| `416` and `bytes */1000` | Range outside representation; server reports total. |
| `200` and 1,000-byte body | Server ignored Range; client got full file. |
| `401`/`403`/`404` | Credentials, permissions, or resource issue. |
| Exception / timeout | There may be **no HTTP response** to read. |

Never write `if (statusCode() >= 400)` and discard all headers: `Content-Range` on `416` is valuable for fixing resumption logic. Conversely, never use `Content-Range` to bypass auth or write error bodies into files.

### 14.1. Production Downloaders Need Streaming and Quotas

`ofByteArray()` can consume massive RAM on large responses, especially if the server unexpectedly returns a full `200`. For large files, use `BodyHandlers.ofFile` or a streaming subscriber, while designing **temp staging, status checks, byte limits, body/integrity validation, and atomic commit**.

If a response is auto-decompressed or has its variant altered by a proxy, verify that saved bytes belong to the **same selected representation** before computing the next offset.

## 15. CDNs, Caching, and HTTP/1.1–HTTP/3

### 15.1. Which Hop Issued the `416`?

A request can pass through:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN / Edge
    participant O as Origin / Spring
    C->>E: GET + Range: bytes=1000-
    alt Edge holds valid metadata/object version
        E-->>C: 416 / 200 / policy response
    else Edge needs origin verification or fetch
        E->>O: GET + Range / revalidation
        O-->>E: 200 / 206 / 416 / 304 / error
        E-->>C: Consistent final response
    end
```

CDNs may serve from cache, process Range directly, or forward to origin depending on configuration. A `416` from the edge **does not prove** the Spring controller ran. When diagnosing, inspect logs/correlation IDs, `Via` or `Cache-Status` if present, and compare validators/sizes across hops.

### 15.2. Caches Must Never Splice Bytes from Different Versions

Two partial responses:

```text
Slice A: bytes 0-499/1000, ETag "file-v7"
Slice B: bytes 500-999/1000, ETag "file-v8"
```

**Cannot be combined** just because URI and total size 1,000 match. HTTP caches must follow partial-combining and validator rules, especially **strong validators** when ensuring identical representation bytes.

A `416` tells a client/cache the current length, yet **produces no missing bytes**. Having a total-length header alone never validates local bytes.

### 15.3. Content Negotiation and `Vary`

If the origin selects representations via `Accept-Encoding` or `Accept`, caches must separate variants with `Vary` where appropriate. Never use `Content-Range: bytes */420` from a gzip variant to claim the identity variant is 420 bytes long.

### 15.4. `416` Can Happen Before the Origin Reads File Bytes

If a proxy holds verified metadata, it can determine an out-of-bounds range without reading file bytes. For private resources, however, **check permissions** before disclosing length or sending data.

### 15.5. HTTP Version Does Not Change `416` Meaning

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Status | Status line `HTTP/1.1 416 ...` | `:status` pseudo-header | `:status` pseudo-header |
| Headers | Header lines per HTTP/1.1 syntax | HPACK header block | QPACK header block |
| Response content | HTTP/1.1 framing; chunked when valid | DATA frames on stream | DATA frames over QUIC streams |
| `Range`, `Content-Range` | **Same byte-offset semantics** | Unchanged | Unchanged |
| `416` | Range not served | Unchanged | Unchanged |

The size of a DATA frame or HTTP/1.1 chunk **is not** a Range unit. Never infer `Content-Range` from frame byte counts without knowing the selected representation.

### 15.6. Redirects and Signed URLs

A download API can redirect to object storage. The final response determines `200`/`206`/`416`, total length, and ETag. Never assume metadata on a `302` response applies automatically to the post-redirect download. Protect signed URLs from leaking in logs/referrers and never forward tokens blindly to another origin.

## 16. `416` Security and Range-Validation Policy

### 16.1. Never Disclose File Size Before Checking Permissions

A request:

```http
GET /v1/tenants/t-7/files/f-9/download HTTP/1.1
Host: api.example.test
Range: bytes=999999999999-

```

could cause a weak server to reply:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */34722893

```

The number 34,722,893 bytes leaks metadata about a sensitive document. Systems must **authenticate and authorize per object** before serving files or revealing lengths, ETags, and related metadata. Unauthorized callers should receive `401`, `403`, or `404` per policy—not `416` just because the Range is huge.

### 16.2. Use Server-Controlled IDs and Storage Keys

**Unsafe pattern:**

```java
// UNSAFE: caller controls the path opened on disk.
Path selected = fileRoot.resolve(
        request.getParameter("filename"));
```

Never combine a caller-supplied filename/path with a byte offset to read arbitrarily from the filesystem. Instead:

1. Accept a valid **resource ID** from the route.
2. Authenticate the principal and check resource/tenant authorization.
3. Resolve the ID to a **server-controlled storage key**.
4. Determine the selected representation, length, and validator.
5. Only then validate Range and serve bytes within the permitted object.

If the file might mutate while streaming, use snapshots/immutable objects or consistent reads so offsets and ETags do not drift mid-response.

### 16.3. Multi-Range Floods and Parser Abuse

Very long, overlapping, or multi-hundred-segment Range requests can incur severe CPU/I/O cost. Risk stems not just from total returned bytes, but also from:

- Time spent parsing and comparing intervals.
- Scattered seeks and reads against object storage.
- Generating MIME bodies with huge overhead.
- Concurrent streams/downloaders hitting the same object.
- Integer arithmetic overflow or underflow.

Mitigations include capping range count, header length, total bytes served, I/O concurrency, request rate, and timeouts. Servers may ignore Range, coalesce ranges, or reject abusive sets per rules. Never write code that produces a proper `416` yet still allocates a `byte[]` sized by the caller's Range length.

### 16.4. Protect the Download Client as Well

A forged or broken response:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 0-9223372036854775807/9223372036854775808

```

can cause a client to overflow `long` or attempt giant allocations. Downloaders must bound lengths and received bytes, parse numbers safely, validate offsets, and never trust header metadata to allocate unbounded memory.

Similarly, a `416` with `Content-Range: bytes */999999999999999999999` must not crash the client. **Server-declared sizes are untrusted input for the client too.**

### 16.5. ETag Is Not an Authorization Token

Knowing a strong ETag grants no permission to view the file. `If-Range` and `If-None-Match` are **validator** mechanisms, not authentication. A private API must enforce permissions consistently across GET, HEAD, conditional GET, and Range GET.

### 16.6. Cache Policy and Private Data

`Content-Disposition: attachment` and `Range` do not stop CDNs/caches from storing data. For private resources, choose `Cache-Control: private` or `no-store` matching sensitivity and caching rules. Never attach `Cache-Control: public` to a `416`/`206` holding private metadata without checking consequences.

### 16.7. Transport Failures Must Not Become Fake `416`s

If TLS fails, an HTTP stream resets, or a connection drops before the final response, the client may **have no status**. Never invent `416` or `500` when no status line/response headers arrived. On resume, retain only verified bytes per policy.

## 17. Range Error Diagnostic Matrix

| Symptom | Possibilities to check | Action |
|---|---|---|
| `416` with `bytes */1000` when client has 1,000 bytes | May have all bytes, or wrong version/coding. | Verify strong validator, checksum, actual saved bytes. |
| `416` with `bytes */800` while local has 1,000 bytes | Remote file changed/truncated or different representation. | Never blindly truncate local file; recheck or restart full download. |
| `416` despite `bytes=0-9,2000-3000` | Server rejected unusual set or mishandled one satisfiable range. | Check policy/server implementation, status/headers. |
| `200` when client expected `416` | Server allowed to ignore Range, or `If-Range` mismatched. | Treat as full file; do not append. |
| `304` instead of `416` | Conditional GET evaluated prior to Range. | Check `If-None-Match` and cached representation. |
| `412` instead of `206` | Precondition failed. | Check `If-Match` and validator. |
| `400` when sending `bytes=900-800` | Malformed syntax; parser rejected invalid input. | Fix syntax; do not conflate with out-of-bounds range. |
| Unit `items` ignored | Origin does not understand range unit. | Use `bytes` or a supported protocol. |
| `bytes=-0` returns no bytes | Zero suffix length. | Fix suffix request. |
| `bytes=900-1200` returns `416` on 1,000-byte file | Clamping bug or stricter custom policy. | Check upper-bound clamping and logs. |
| Empty file returns `Content-Range: bytes 0-0/0` | Self-contradictory metadata. | Reject partial; fix origin. |
| `416` omits `Content-Range` | Server undisclosed total, unknown length, or missing metadata. | Do not guess total from `Content-Length`. |
| `416` has `Content-Length: 0` | Normal when error response has no body. | Look to `Content-Range` for file total if present. |
| `416` has JSON body | Server provides error details. | Read JSON as error; never append to file. |
| Malformed `Content-Range` header | Server/proxy emitted invalid field. | Use standard parser; refuse to trust offsets. |
| Client fails parsing huge total | Exceeded numeric type limits. | Parse safely with bounds; avoid crashing. |
| Resumed file corrupt despite matching `206` length | Different ETag, coding, or damaged temp file. | Verify version, representation, and digest. |
| `416` at CDN with no origin log | Edge handled request. | Trace CDN/proxy and cache metadata. |
| Backend has no request yet client sees error | Blocked at WAF/ingress. | Locate response hop via logs/request ID. |
| No HTTP status at all | Timeout, TLS, stream reset. | Investigate transport; do not guess `416`. |

### 17.1. Ordered Debugging Workflow

1. Record **HTTP method** and URI (in a safe environment).
2. Verify caller is authorized to read the object.
3. Identify the **selected representation** and content coding.
4. Record the exact `Range` value, not merely "wanted the rest."
5. Check preconditions, especially `If-None-Match`/`If-Match`/`If-Range`.
6. Read the **final status**, rather than inferring from `Accept-Ranges` or client expectations.
7. On `416`, parse `Content-Range: bytes */N` if present and compare with total/variant.
8. Compare saved bytes, strong ETag, checksum, and temp file state.
9. Identify whether origin, CDN, or proxy generated the response.
10. Redact credentials, signed URLs, private filenames, and content bytes from shared logs.

### 17.2. Illustrative Log

```text
requestId=req-816
method=GET
route=/v1/files/{id}/download
resourceId=f-42
requestedRange=bytes=1000-
selectedEncoding=identity
representationLength=1000
etagVersion=file-v7
responseStatus=416
responseContentRange=bytes */1000
responseSource=origin
```

This is an **application-defined log structure**, not a mandatory HTTP format. Never log tokens, raw file bodies, or active signed URLs. If there is no request at origin, check CDN/edge logs instead of assuming origin sent the `416`.

## 18. Practice Scenarios with Answers

### Exercise 1 — Last Position of a Representation

A file has 1,000 bytes. What is the offset of the last byte?

**Answer:** **999**. Byte offsets start at 0, so valid positions are 0–999.

### Exercise 2 — Range at the Very End of File

A client sends `Range: bytes=999-999` for a 1,000-byte file. Are there bytes to serve?

**Answer:** Yes, exactly **one byte**. The server can return `206` with `Content-Range: bytes 999-999/1000`.

### Exercise 3 — Range Starting at Total

A client sends `Range: bytes=1000-` for a 1,000-byte file. Why might `416` be returned?

**Answer:** Byte 1000 does not exist in that representation; if the server rejects unsatisfiable Ranges, `416` is appropriate.

### Exercise 4 — Distinguishing 1000 and 0

A response has `416`, `Content-Range: bytes */1000`, and `Content-Length: 0`. Is there a contradiction?

**Answer:** No. **1000** is the total byte length of the selected representation; **0** is the byte length of the **current response content**.

### Exercise 5 — `Content-Range` in `416`

What bytes did the server just send when returning `bytes */2048`?

**Answer:** **No served byte slice is declared.** It reports the representation's current total length of 2,048 bytes at the time of the request.

### Exercise 6 — Range Past End with Overlap

A 1,000-byte file; client sends `Range: bytes=900-1200`. Which bytes can be served?

**Answer:** Bytes **900–999**, totaling **100 bytes**, because the server can clamp the upper bound to the file limit.

### Exercise 7 — Open-Ended Range

A 1,000-byte file, `Range: bytes=400-`. What valid slice can be served?

**Answer:** Bytes **400–999**, totaling **600 bytes**.

### Exercise 8 — Suffix Range

A 1,000-byte file, `Range: bytes=-200`. What is the actual range?

**Answer:** Bytes **800–999**, comprising the last 200 bytes; not from byte 200.

### Exercise 9 — Suffix Longer Than File

A 1,000-byte file; request `Range: bytes=-1200`. Must it be `416`?

**Answer:** No. **All 1,000 bytes** can be served since the suffix exceeds representation length, or Range can be ignored to return full `200`.

### Exercise 10 — Zero Suffix

Does `Range: bytes=-0` request the first 0 bytes of the file?

**Answer:** No. It is a suffix-length of 0, **producing no range with bytes to satisfy**.

### Exercise 11 — Two Ranges, One Satisfiable

A 1,000-byte file, `Range: bytes=0-9,2000-3000`. Is the entire set unsatisfiable just because the second interval fails?

**Answer:** No. Interval **0–9** is satisfiable. The server can serve the matching part or apply another policy, rather than mechanically treating the whole set as empty.

### Exercise 12 — Both Intervals Past End

A 1,000-byte file, `Range: bytes=1200-1300,2000-3000`. Finding zero overlapping bytes, what status can fit?

**Answer:** **`416 Range Not Satisfiable`**, usually with `Content-Range: bytes */1000` if the server evaluates and rejects the set.

### Exercise 13 — Reversed Syntax

Is `Range: bytes=900-800` a syntactically valid byte-range-spec that happens to be out of bounds?

**Answer:** No. `last` is smaller than `first`, so it is **malformed syntax**; do not equate it with `bytes=2000-3000`, which is syntactically valid yet out of bounds.

### Exercise 14 — Unfamiliar Range Unit

A request sends `Range: items=0-9` while the server only understands `bytes`. Should it return `416` just for not knowing `items`?

**Answer:** No. Servers must **ignore Range** with unrecognized units, potentially serving a full GET if no other issues apply.

### Exercise 15 — Server Ignores Range

A client sends `bytes=2000-` yet the server returns `200 OK` with the entire file. Is this definitely an HTTP error?

**Answer:** No. Servers are allowed to **ignore Range** under HTTP semantics. The client must handle `200` as a full representation rather than appending to a temp file.

### Exercise 16 — Empty File

A 0-byte file, request `Range: bytes=0-0`. Can the server return `206` with `Content-Range: bytes 0-0/0`?

**Answer:** No. An empty representation has no byte 0. The server can respond with `416` or ignore Range and return an empty `200`; note the formal suffix satisfiability rule distinction.

### Exercise 17 — Client Already Saved Exact Byte Count

A client has 1,000 local bytes and receives `416` with `bytes */1000`. Can it conclude with certainty that the file is right?

**Answer:** Not yet. It must still verify **strong ETag/version, selected representation/content coding, and integrity**; matching byte counts do not prove identical data.

### Exercise 18 — Remote File Truncated

Local holds 1,000 bytes; `416` reports total 800. Can it simply chop off the last 200 local bytes and treat it as valid?

**Answer:** No. Content or encoding may have changed, not merely been truncated; recheck validators and typically re-download properly.

### Exercise 19 — `If-Range` Mismatch

A client holds 400 bytes of v7 and sends `Range: bytes=400-` + `If-Range: "v7"`, while the server has v8. What is the reasonable outcome?

**Answer:** The server ignores Range and can return **`200` with the full v8 representation**, letting the client replace its temp file without splicing two versions.

### Exercise 20 — Weak ETag

A server returns `ETag: W/"v7"`. Should the client use `If-Range: W/"v7"` for byte-accurate resumption?

**Answer:** No. `If-Range` with an entity-tag requires a **strong validator**; never rely on a weak ETag for byte precision.

### Exercise 21 — `If-None-Match` Takes Precedence Over Range

A GET has `Range` and a matching `If-None-Match`, and the server returns `304`. Does `304` contain the missing bytes?

**Answer:** No. `304` carries no content; preconditions are evaluated before Range.

### Exercise 22 — Gzip and Offsets

Identity representation is 1,000 bytes; gzip representation is 420 bytes. Can `Range: bytes=500-` on gzip be unsatisfiable even though identity has byte 500?

**Answer:** Yes. Ranges are computed on the **selected representation**, so the gzip total is 420 bytes. Never splice bytes across variants.

### Exercise 23 — Java Overflow

A server parses `first` using `int` and receives `999999999999999999999-`. What is the risk?

**Answer:** Overflow or unhandled exceptions leading to crashes or bad seeks. Use a safe numeric parser, enforce bounds, and never allocate unboundedly from caller numbers.

### Exercise 24 — Range Flood

A client sends hundreds of 1-byte intervals with complex overlaps. Is the server forced to generate a giant `206 multipart/byteranges`?

**Answer:** No. The server can enforce limits, ignore/coalesce/reject abusive range sets under HTTP semantics and resource policy.

### Exercise 25 — Multipart in Response

`206` returns `Content-Type: multipart/byteranges`. Can the entire body be saved directly as a 20-byte file when requesting two 10-byte ranges?

**Answer:** No. The body includes MIME boundaries, CRLFs, and part headers; parse each part's `Content-Range` and write at the right offsets.

### Exercise 26 — Metadata Security

An unauthorized caller sends a huge Range and the server returns `416` with a secret file's length. What went wrong?

**Answer:** The server leaked metadata before authorization. Check object-level permissions and enforce hiding policies when required.

### Exercise 27 — CDN Issued the Response

A client receives `416`, yet the Spring controller has no logs. What could explain this?

**Answer:** A CDN, edge, or reverse proxy may have answered before the request reached origin. Trace across hops instead of assuming the controller processed it.

### Exercise 28 — Connection Lost Before Final Status

A client loses network before receiving full response headers. Can it assert the server returned `416`?

**Answer:** No. That can be a **transport/TLS failure with no HTTP status**. Retain only verified bytes and retry per policy.

### Exercise 29 — JSON Error Body

A server returns `416` with `Content-Type: application/problem+json` and JSON error details. Should the downloader append that JSON to its `.part` file?

**Answer:** No. That is **error response content**, not the requested file slice.

### Exercise 30 — `Content-Length` of `416`

A server returns `Content-Range: bytes */4096` and `Content-Length: 0`. Do these two fields mean the same thing?

**Answer:** No. `4096` is the total representation length, whereas `0` is the body length of the **current `416` response**.

## 19. Checklist for Range Validation and `416` Handling

| Question | Desired outcome |
|---|---|
| Is GET used for the Range mechanism? | Never use GET's Range as an upload protocol. |
| Authenticated and authorized before returning metadata? | Never leak bytes or total sizes of private objects. |
| Is the selected representation determined? | Consistent media type, content coding, and version. |
| Distinguished `start-end`, `start-`, and `-suffix`? | Never confuse `bytes=200-` with `bytes=-200`. |
| Using 0-based, inclusive byte counting? | `0-99` = 100 bytes; last byte is `N-1`. |
| Checked `last >= first`? | Malformed syntax is not confused with unsatisfiable ranges. |
| Handled `first >= N`? | Never accesses bytes past representation end. |
| Clamped `last` when past `N-1`? | `900-1200` on `N=1000` can serve `900-999`. |
| Handled suffix longer than file? | Can serve whole file instead of forcing `416`. |
| Handled suffix 0 and empty files? | Never fabricates dummy ranges or bytes. |
| Evaluated multi-range as a set, not per single slice? | One satisfiable interval can satisfy the set; cap range floods. |
| Ignored unrecognized Range units? | Never treat unknown units as `bytes` or emit `416` blindly. |
| Protected against overflow and huge numbers? | Safe parser and arithmetic; no unbounded allocations. |
| Evaluated HTTP preconditions before Range? | `304`/`412` can occur prior to Range checks. |
| `If-Range` uses valid strong validator? | On mismatch, serves full `200` per semantics. |
| Understands `416` is not always mandatory? | Server may ignore Range and return `200`. |
| `416` carries `Content-Range: bytes */N` when total known? | Yes, helping clients verify offsets and lengths. |
| `Content-Length` understood as response length? | Never treat `Content-Length: 0` as the file total. |
| Single-range `206` has accurate metadata? | `Content-Range: bytes first-last/total` and exact content bytes. |
| Multipart `206` formatted properly? | `multipart/byteranges` with per-part `Content-Range`. |
| Client checks status before writing file? | `200` replaces file, `206` validates & splices, `416` verifies. |
| Checked ETag, coding, and checksum on resume? | Never splices two different selected representations. |
| Cache/CDN respects privacy policies? | No file/size leaks; never combines differing validators. |
| Tested against real Spring/container/proxy? | Tests for `200`/`206`/`304`/`412`/`416`, suffix, empty, huge numbers. |
| Transport failures tracked separately? | Never guesses a status if no response arrived. |

## Summary

**`416 Range Not Satisfiable` indicates a Range request was not served**, usually because none of the byte ranges overlap the selected representation or because an abusive range set was rejected. For an **`N`**-byte representation, the last byte is **`N-1`**; requesting `bytes=N-` leaves zero bytes to serve. A `416` can include **`Content-Range: bytes */N`**, while `Content-Length`, if present, states only the length of the **current error response**.

Never confuse **malformed range syntax** with a **valid yet unsatisfiable range**, and never assume `416` is mandatory for every out-of-bounds request. Servers can ignore Range and return **`200`**; preconditions can yield **`304`/`412`**; mismatched `If-Range` can request the full representation. With multiple ranges, evaluate the **entire set** rather than concluding from one interval.

For downloaders, **`416` does not by itself prove a file finished downloading**. Verify total length, strong validator, selected representation, content coding, saved byte count, and integrity before committing the file. On the backend, use safe parsers, cap range floods, enforce authorization before metadata, and ensure `206`/`416` carry semantically consistent headers and bodies.

**Reference standards:** RFC 9110 (*HTTP Semantics*: Range Requests, `Content-Range`, `If-Range`, `206`, and `416`); RFC 9111 (*HTTP Caching*: partial responses, cache validation, and combining stored responses); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 2046 (*MIME multipart*); RFC 9457 (*Problem Details for HTTP APIs*). RFC 7233 is the historical range-request specification, now superseded within RFC 9110's HTTP semantics framework. Verify behavior against the **exact deployed versions and actual selected representations** in Spring MVC, `curl`, Java `HttpClient`, and CDNs.
