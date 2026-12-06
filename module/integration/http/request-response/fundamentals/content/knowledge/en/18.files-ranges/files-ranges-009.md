# If-Range and Resuming Downloads When the Representation Still Matches

Imagine a user downloading a **1,000-byte** report file. After the client receives and writes the first 400 bytes, the connection drops. While disconnected, the report on the server may have been updated. If the client simply sends `Range: bytes=400-` and appends the new bytes onto the old slice, it risks assembling a file that **matches no valid version**.

HTTP solves this with the conditional field **`If-Range`**: *if the selected representation still matches the held validator, process the Range request; otherwise, ignore Range and send the entire representation*. This enables **version-safe resumption**, eliminating an extra round-trip after discovering the resource changed. However, `If-Range` does not verify checksums on its own, does not grant access permissions, and does not force the server to honor every Range.

This lesson belongs to the **Files and Ranges** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module aims to give a complete understanding of the HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections, while practicing caching, redirects, content negotiation, and transport errors. This lesson focuses on how clients and servers **negotiate resuming the exact same representation using `Range` combined with `If-Range`**, from syntax to error handling across proxies/CDNs.

After this lesson, you will be able to:

- Explain the difference between **`Range`** and **`If-Range`**, as well as `If-Match`, `If-None-Match`, and `If-Unmodified-Since`.
- Understand the role of **strong ETags** and when an HTTP-date may be used as `If-Range`.
- Analyze three key outcomes: **`206 Partial Content` returning the missing slice**, **`200 OK` returning the full file**, and **`416 Range Not Satisfiable` when a Range cannot be served**.
- See why *selected representation*, `Content-Encoding`, `Vary`, and validators must align when computing offsets.
- Design a resumption algorithm with temporary files, metadata, byte-count checks, integrity verification, and retries.
- Test with `curl`, Java `HttpClient`, and Spring MVC, avoiding wrong assumptions about automatic framework Range handling.
- Handle authentication, caching, redirects, I/O failures, stream drops, and CDN behaviors properly.

## 1. The Problem: Keep the First 400 Bytes of v7, Fetch the Rest of v7

Suppose the selected representation has exactly **1,000 bytes** and strong validator `ETag: "report-v7"`.

### 1.1. The First GET Is Interrupted

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Accept-Encoding: identity

```

Response begins:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="report.bin"
Content-Length: 1000
ETag: "report-v7"
Accept-Ranges: bytes

[supposed to be 1000 bytes of v7, but connection drops after 400 bytes]
```

The bracketed line is a **note**, not literally 1,000 bytes. The client recorded **400 valid bytes** at offsets **0–399**. The first missing byte sits at index **400**, not 399 or 401.

If received bytes were unverified or content coding was auto-decompressed by the HTTP library, the client must clarify which bytes genuinely represent the **400 bytes of the selected representation** before issuing a new Range.

### 1.2. Resuming with `Range` and `If-Range`

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Range: "report-v7"
Accept-Encoding: identity

```

The client is expressing:

> I already hold part of the representation bearing strong validator `"report-v7"`. If the current selected representation still matches this validator, send bytes from 400 onward. If not, send the full content instead.

**There is no `=` sign in `If-Range` syntax**: it holds either **one entity-tag** or **one HTTP-date**, not a list of key/value pairs.

### 1.3. Branch A: Validator Matches, Server Honors Range

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 400-999/1000
Content-Length: 600
ETag: "report-v7"
Accept-Ranges: bytes

[exact 600 remaining bytes of v7]
```

When the server serves the range, status `206` and `Content-Range` confirm:

- First byte returned: **400**.
- Last byte returned: **999**.
- Total length of selected representation: **1,000 bytes**.
- Response content bytes for this single range: **600 bytes** (`999 - 400 + 1`).

The client must verify those values, the validator, and the actual received bytes **before writing at offset 400**. `If-Range` does not mean "the server will definitely return `206`"; the server may still ignore Range per HTTP, the resource might not support it, or another condition may intervene.

### 1.4. Branch B: Validator Mismatches, Server Sends the Whole File

During the outage, the resource updated to v8:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1100
ETag: "report-v8"

[all 1100 bytes of v8]
```

Here **`200 OK` is the intended outcome of `If-Range`**: the server ignores the stale range and returns the full new representation. The client **must not append** v8's 1,100 bytes onto v7's 400 bytes; it must **replace the temp file** and update metadata/validator.

The server must not return `412 Precondition Failed` simply because **`If-Range` did not match**. That is the core difference between `If-Range` and `If-Match`.

### 1.5. Decision Flowchart

```mermaid
flowchart TD
    A["Client holds N verified bytes and strong ETag"] --> B["GET + Range: bytes=N- + If-Range"]
    B --> C["Server authenticates, authorizes, selects representation"]
    C --> D{"Would GET without Range return 200?"}
    D -- "No" --> E["304 / 412 / 401 / 403 / 404 ..."]
    D -- "Yes" --> F{"Does If-Range match current validator?"}
    F -- "No" --> G["Ignore Range → 200 full representation"]
    F -- "Yes" --> H{"Does server process Range?"}
    H -- "No" --> G
    H -- "Yes, range satisfiable" --> I["206 + Content-Range + exact bytes"]
    H -- "Unsatisfiable / set rejected" --> J["416 when appropriate"]
```

This diagram is a **reasoning model**, not a full substitute for RFCs or real parsers. It highlights that `If-Range` is evaluated on a **GET with Range** after normal preconditions. An intermediary may also produce the final response before origin.

## 2. Official Syntax and Semantics of `If-Range`

`If-Range` is an **HTTP request field**. Its syntax allows two options:

```text
If-Range: "report-v7"
If-Range: Wed, 21 Oct 2015 07:28:00 GMT
```

These are **two separate example request headers**—never put both together in one real request. A valid value is either **one entity-tag** or **one HTTP-date**:

| Form | Example | Meaning |
|---|---|---|
| **Strong entity-tag** | `If-Range: "report-v7"` | Strong comparison against selected representation's validator. |
| **HTTP-date** | `If-Range: Wed, 21 Oct 2015 07:28:00 GMT` | Exact match against date validator per HTTP rules. |

### 2.1. Must Accompany `Range`

`If-Range` is meaningful only when the client also sends `Range`:

```http
GET /files/report.pdf HTTP/1.1
Host: api.example.test
If-Range: "report-v7"

```

In the request above there is **no `Range`**, so the origin must **ignore `If-Range`**. It is not `If-None-Match`, does not turn GET into a conditional GET returning `304`, and does not force the server to send partial data.

If the target resource does not support Range, the server must also ignore `If-Range` per HTTP rules.

### 2.2. Branching Semantics, Not a Failed Precondition

Compare:

```text
Range: bytes=400-
If-Range: "report-v7"
```

- When the validator matches: **Range can be processed** to return the missing tail.
- When the validator mismatches: **Range is ignored** and GET proceeds normally, typically returning `200` full representation.

Never turn the mismatch branch into `412` just because the header starts with "If." `412` belongs to conditions like `If-Match` or `If-Unmodified-Since`; `If-Range` was specifically designed to **save a second round-trip** when data changed.

### 2.3. `If-Range` Does Not Specify Byte Positions

Byte positions still live in `Range`:

```http
Range: bytes=400-999
If-Range: "report-v7"
```

`If-Range` **contains no offsets**. It decides solely **whether to apply `Range` to the current selected representation**. The client must still inspect `Content-Range` in `206` to see which slice was actually sent.

### 2.4. Not a Mechanism for Uploads

`Range` has standard semantics only for **GET**. A `POST`/`PUT` carrying `If-Range` and `Range` does not become a partial upload. Resuming uploads requires an explicit protocol defining sessions, offsets, part IDs, and write authorization. `If-Range` exists for **fetching part of a representation over HTTP**, not for server-side file-update concurrency control.

## 3. Strong ETag Is the Primary Choice for Byte-Accurate Resumption

An ETag is an **opaque validator** issued by the server for a representation. Clients should never decode internal meaning from it or assume every ETag is a SHA-256 checksum. What matters for `If-Range` is the **strength of the validator** and that it accurately reflects the **selected representation**.

### 3.1. Distinguishing Strong and Weak ETags

```text
ETag: "report-v7"       # strong entity-tag example
ETag: W/"report-v7"     # weak entity-tag example
```

The `#` comments are **lesson annotations**, not real header data. `W/` denotes a **weak validator**.

| Validator | Suitable for byte comparison required by `If-Range`? | May client generate `If-Range` from it? |
|---|---|---|
| `"report-v7"` (strong) | Supports **strong comparison** per RFC, if issued properly by server. | **Yes**, when client holds matching partial representation. |
| `W/"report-v7"` (weak) | Insufficient to guarantee byte-for-byte identity. | **No**. |
| Filename `report.pdf` | Not an HTTP validator. | **No**. |
| File size = 1000 | Does not prove content stayed unchanged. | **No**. |
| Client-computed hash not issued by server as ETag | Not a server-published validator. | **Must not** be arbitrarily sent as an `If-Range` ETag. |

The RFC forbids clients from **generating `If-Range` containing a weak ETag**. When a server receives an entity-tag in `If-Range`, it must perform **strong comparison** against the current selected representation's validator.

### 3.2. Strong Comparison vs. Weak Comparison

A weak ETag can indicate two representations are **semantically equivalent** even if their bytes differ. During resumption, however, the client needs bytes at **exact positions of the exact version**.

For example, two CSV files containing identical business rows but differing in whitespace or line endings might be treated as equivalent in weak caching scenarios, yet their **byte offsets differ**. Never splice bytes based on a weak validator.

### 3.3. Strong ETags Must Reflect Variants

One resource can have:

- A `Content-Encoding: identity` variant;
- A `Content-Encoding: gzip` variant;
- Representations selected by `Accept`, `Accept-Language`, or query/business parameters;
- A new file even when URI and filename stay the same.

Whenever octets differ between two selected representations, **their strong validators must remain distinguishable under strong comparison**. Never assign the same `ETag: "report-v7"` to both gzip and identity bytes if that misleads clients/caches into thinking the byte sequences can be spliced together.

### 3.4. Generating ETags from Content or Object Versions

A server can derive strong ETags from a hash of the selected representation or an immutable version ID guaranteed to change whenever bytes change. There is no requirement for the value to reveal a hash algorithm; HTTP treats ETags as **opaque**.

For example, the server stores:

```json
{
  "fileId": "f-42",
  "objectVersion": "generation-0007",
  "sizeBytes": 1000,
  "httpStrongEtag": "\"report-v7\"",
  "selectedEncoding": "identity"
}
```

This is **application-defined metadata**. If an object can be overwritten while streaming, version ID/ETag/size must be bound to an **immutable copy or snapshot** so v7 headers never ship with v8 bytes.

### 3.5. ETags Are Not Security Signatures or Access Tokens

Knowing `ETag: "report-v7"` grants no permission to read the file. An ETag is not a credential. Even if the validator is an unguessable hash, the server must still authenticate and authorize principal/tenant/resource ID before serving a single byte.

## 4. `If-Range` Can Use an HTTP-Date — With Extreme Caution

Syntax also permits:

```http
GET /files/report.pdf HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Range: Wed, 21 Oct 2015 07:28:00 GMT

```

### 4.1. When May a Client Send a Date in `If-Range`?

Per RFC 9110, a client **must not generate `If-Range` with an HTTP-date** unless:

1. The client **has no entity-tag** for that representation.
2. That date-time qualifies as a **strong validator** under HTTP rules.

Thus, never grab an arbitrary `Last-Modified` and assume it is precise enough. A file can be modified twice within the same second; one-second resolution timestamps do not always distinguish content edits.

### 4.2. Date Comparison Is Exact Match, Not "Newer Than"

When a server receives an HTTP-date in `If-Range`, the evaluation rule is an **exact match** against the selected representation's date validator—not "current date <= client date" like `If-Unmodified-Since`.

| Client holds | Should it build `If-Range` from this? |
|---|---|
| Strong ETag `"v7"` | **Prefer ETag**, when tied to saved partial bytes. |
| Weak ETag `W/"v7"` | **No**; weak ETags must not be used in `If-Range`. |
| Only `Last-Modified` of unknown strength | **Do not automatically** use as `If-Range`. |
| No ETag and an HTTP-date known to be a strong validator | May use the HTTP-date form. |

### 4.3. Servers Must Still Evaluate Received Dates per Spec

The RFC specifies that servers evaluate an HTTP-date in `If-Range` via **exact match**, even if the date itself is weak. That is a **server** evaluation rule; it does not permit clients to send weak dates in violation of Section 4.1.

When matched, the server can process Range; when mismatched, it must ignore Range and serve the full representation. Clients must never treat a rounded or timezone-shifted header date as proof of identical bytes.

### 4.4. Response `Date` Differs from `Last-Modified`

Never take the response `Date` (when the message was generated) and use it as a content validator. `Last-Modified` describes when the representation changed, yet is a strong validator only under specific conditions. Date-based `If-Range` must reflect the **representation's validator**, not the client's local clock.

## 5. Distinguishing `If-Range` from Other Conditional Request Fields

Headers starting with `If-` are easily mixed up. They share the validator model yet answer different questions.

| Request field | Primary question | Outcome on mismatch |
|---|---|---|
| **`If-Range: "v7"`** + `Range` | "If still v7, give me the needed bytes; otherwise give me the full file." | **Ignores Range**, typically returning `200` full representation. |
| `If-Match: "v7"` | "Execute request only if strong validator matches." | May return **`412 Precondition Failed`**. |
| `If-None-Match: "v7"` on GET | "If unchanged, do not resend content." | When matched, may return **`304 Not Modified`**. |
| `If-Unmodified-Since: <date>` | "Execute only if resource has not changed since this time." | May return **`412`**. |
| `If-Modified-Since: <date>` on GET/HEAD | "Send content only if modified since this time." | May return **`304`**. |

### 5.1. Why `If-Match` Plus `Range` Costs an Extra Round-Trip

A client holds partial v7 and sends:

```http
GET /files/report.pdf HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Match: "v7"

```

If the file is now v8, `If-Match` fails and the server can return **`412`**. To fetch full v8, the client must issue a second GET. `If-Range` was designed to **collapse this round-trip**: on mismatch, Range is ignored and full v8 returns in that very GET (barring other conditions/errors).

### 5.2. `If-None-Match` Can Cause GET to Return `304` Before Range

```http
GET /files/report.pdf HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-None-Match: "v7"

```

If the ETag is still v7 and caching conditions hold, the server can return `304 Not Modified` **with no response content**. That **does not retrieve bytes 400 onward** when the client only saved the first 400 bytes. Hence, `If-None-Match` **does not replace `If-Range`** in a downloader fetching missing bytes.

### 5.3. Precondition Evaluation Order

HTTP requires evaluating normal request preconditions before processing `Range`; `Range` applies only when a GET **without Range** would produce `200 OK`. Thus, a request combining `Range` with `If-None-Match` or `If-Match` can still end in `304` or `412`.

`If-Range` governs **Range processing at the later stage**, never bypassing authentication, authorization, or higher-precedence preconditions.

### 5.4. Choosing the Right Header for Each Goal

- Want to **re-download the file if changed**, yet **fetch only missing bytes if identical**: use **`Range` + `If-Range` with strong ETag**, when supported by the server.
- Want to **skip GETting the whole file when a cache holds a fresh copy**: use `If-None-Match` / proper caching.
- Want to **prevent overwriting an updated resource**: use `If-Match` on update methods per contract.
- Want to **fetch an arbitrary slice of a large object**: use `Range`, while still checking validators/variants before splicing.

## 6. Interpreting Status Codes When Sending `Range` and `If-Range`

Never write a downloader expecting only `206`. A mismatched `If-Range` can yield `200`; an unsatisfiable Range can yield `416`; other preconditions or security errors produce other codes.

### 6.1. `206 Partial Content`: Served Range Returned

An arithmetic example you can verify by hand:

```text
Selected representation: 0123456789ABCDEF
Total bytes: 16
Client has already saved: 01234567  (first 8 bytes)
Strong ETag: "sixteen-v1"
```

Request:

```http
GET /examples/sixteen.txt HTTP/1.1
Host: api.example.test
Range: bytes=8-
If-Range: "sixteen-v1"
Accept-Encoding: identity

```

Matching response if representation is unchanged:

```http
HTTP/1.1 206 Partial Content
Content-Type: text/plain; charset=us-ascii
Content-Range: bytes 8-15/16
Content-Length: 8
ETag: "sixteen-v1"

89ABCDEF
```

The body `89ABCDEF` is **exact 8 ASCII bytes**, which concatenated after `01234567` yields `0123456789ABCDEF`. Before splicing, however, the client must verify:

1. **Status is `206`**.
2. `Content-Range` starts at **8** and ends at **15**, with total length **16**.
3. Actual received body contains **8 bytes**.
4. Selected representation and strong validator still match.
5. No content-coding transformation altered the byte sequence.

### 6.2. `200 OK`: Never Append to Old Data

Suppose the representation moved to v2:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=us-ascii
Content-Length: 16
ETag: "sixteen-v2"

abcdefghijklmnop
```

Upon receiving `200`, the body is all 16 bytes of v2. Appending to the 8 bytes of v1 would yield 24 bytes matching no valid representation. Replace or reset the temp file.

**`200` does not prove `If-Range` mismatched**: the server can also ignore Range if unsupported or declined. Regardless, the client action based on the **received status** remains: do not append.

### 6.3. `416 Range Not Satisfiable`: Validator Matched, Offset Out of Bounds

For a 1,000-byte file, the client sends:

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=1000-
If-Range: "file-v7"

```

If the validator matches yet byte 1000 does not exist, the server may return:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

This is **not** the validator-mismatch branch of `If-Range`. It states the Range request could not be served under Range semantics here. If the server ignored Range instead of evaluating it, full `200` could still happen.

On `416`, compare **total length, actually saved bytes, selected representation, and integrity**. Never declare "download complete" merely because the local file length also equals 1,000.

### 6.4. `304 Not Modified` / `412 Precondition Failed` Come from Other Conditions

If the request also carries `If-None-Match`, `If-Match`, or similar conditions that decide the response, the client may get `304` or `412` **before Range evaluation**. `If-Range` alone does **not** directly return `304` or `412` on validator mismatch.

### 6.5. `401`, `403`, `404`, and Transport Failures

Expired sessions can return `401 Unauthorized`; missing permissions can return `403 Forbidden` or `404 Not Found` per policy; disconnects/TLS failures can yield **no HTTP status**. Never write error JSON or bytes from an unintended URL response into the temp file as missing bytes.

### 6.6. Downloader Decision Table

| Final response | Goal and meaning | Action on temp file |
|---|---|---|
| **Single-range `206`** | One slice of selected representation served. | Parse `Content-Range`, ETag/coding/body count; write at **exact offset**. |
| **Multi-range `206`** | A `multipart/byteranges` holding multiple slices. | Parse each part; never append raw MIME body. |
| **`200`** | GET returned the entire selected representation. | **Replace/truncate** old temp file; never append. |
| **`416`** | Range not served. | Compare `bytes */N`, validator, and integrity; adjust or restart. |
| **`304`** | Cache validator matched; response has no content. | Do not append. |
| **`412`** | Another precondition failed. | Do not append; re-evaluate conditions. |
| **`401`/`403`/`404`** | Auth/permissions/resource unavailable. | Stop/re-auth or report error; never write as file bytes. |
| **No final response received** | Transport/TLS/stream failure. | Keep **verified** bytes; bounded retry. |

## 7. `If-Range` Does Not Replace Accurate Range Math

Even when the validator still matches, `Range` must still address **servable bytes**. Clients must know these range forms.

### 7.1. Closed Range `bytes=first-last`

```http
Range: bytes=400-499
If-Range: "file-v7"
```

If the representation is 1,000 bytes and the validator matches, the server can return `Content-Range: bytes 400-499/1000`, containing **100 bytes**.

Formula: `last - first + 1`, because both ends are **inclusive**. Byte ranges start at offset 0, not 1.

### 7.2. Open-Ended Range `bytes=first-`

```http
Range: bytes=400-
If-Range: "file-v7"
```

For a 1,000-byte representation, the servable slice is **400–999**, **600 bytes** long. This is the natural form for resuming when the client holds a verified **contiguous prefix** of 400 bytes.

### 7.3. Suffix Range `bytes=-length`

```http
Range: bytes=-200
If-Range: "file-v7"
```

For 1,000 bytes, the suffix request corresponds to **800–999**, not 200–999. If the file is only 150 bytes long, a 200-byte suffix can return **all 150 bytes** when honored. `bytes=-0` requests zero bytes.

### 7.4. Range Ending Past End of File

```http
Range: bytes=900-1200
If-Range: "file-v7"
```

For a 1,000-byte file, the intersecting slice is **900–999**, **100 bytes**. The server can clamp `last` to `N - 1`. A server does not automatically return `416` merely because `last` exceeded the end, provided at least one interval can be served.

### 7.5. Range Starting Past End of File

```http
Range: bytes=2000-
If-Range: "file-v7"
```

If the representation is 1,000 bytes and the validator matches, byte 2000 does not exist; `416` is an appropriate outcome. If the validator **mismatches**, `If-Range` causes Range to be ignored and the server normally returns full `200` if a regular GET succeeds.

### 7.6. Multiple Ranges

```http
Range: bytes=0-9,100-109
If-Range: "file-v7"
```

If the validator matches and the server fulfills both slices, the response can be `206` with `Content-Type: multipart/byteranges; boundary=...`:

```text
HTTP/1.1 206 Partial Content
Content-Type: multipart/byteranges; boundary=ExampleRangeBoundary
ETag: "file-v7"

--ExampleRangeBoundary
Content-Type: application/octet-stream
Content-Range: bytes 0-9/1000

[10 bytes at positions 0..9]
--ExampleRangeBoundary
Content-Type: application/octet-stream
Content-Range: bytes 100-109/1000

[10 bytes at positions 100..109]
--ExampleRangeBoundary--
```

This is a **structural diagram**, not a complete MIME byte stream; bracketed lines are notes, whereas real MIME uses CRLF and exact part bytes. `Content-Range` appears **inside each part**, not merged into an outer response header. Outer `Content-Length`, if present, includes boundaries and part headers.

**`multipart/byteranges` differs from `multipart/form-data` uploads.** A download range part uses `Content-Range` to state offsets, not `Content-Disposition: form-data; name="file"` to define form fields.

### 7.7. Servers Can Ignore Range or Reject Overly Complex Sets

If a client asks for hundreds of tiny/overlapping intervals, the server may enforce limits, coalesce nearby intervals, ignore Range, or reject the abusive set under HTTP semantics. **A matching `If-Range` never forces the server to honor arbitrary ranges.**

## 8. Selected Representation and Content Coding: Same URL Does Not Mean Same Bytes

One URL can serve multiple variants depending on request headers. Determine the selected representation **before** applying byte offsets.

### 8.1. Identity and Gzip Have Different Bytes

Example text resource:

| Representation | `Content-Type` | `Content-Encoding` | Hypothetical length |
|---|---|---|---:|
| Identity | `text/plain; charset=utf-8` | None | 1,000 bytes |
| Gzip | `text/plain; charset=utf-8` | `gzip` | 420 bytes |

With `Range: bytes=400-`:

- In the **identity representation**, 600 bytes remain (400–999).
- In the **gzip representation**, 20 bytes remain (400–419).

If the client saved **400 identity bytes** and the server selects **gzip** on resume, fetching 20 gzip bytes **will not complete the 1,000-byte identity file**. It corrupts the file even though the status is `206`.

### 8.2. `Content-Encoding` Differs from `Content-Type`

`Content-Type` states whether the representation is text, PDF, image, or ZIP. `Content-Encoding: gzip` is an **HTTP content coding** applied to the representation. Byte ranges on a content-encoded representation measure **the content-encoded bytes**, not the decompressed text bytes.

A ZIP file with `Content-Type: application/zip` does not automatically carry `Content-Encoding: gzip` merely because it is compressed. Never mix file format with content coding when computing offsets.

### 8.3. Using `Accept-Encoding: identity` for Consistent Raw Bytes

A downloader can send:

```http
GET /files/archive.zip HTTP/1.1
Host: api.example.test
Accept-Encoding: identity
Range: bytes=400-
If-Range: "archive-v7"

```

This expresses the intent to receive a representation **without additional content coding**, simplifying byte storage. Still, the client must inspect the **actual response**: `Content-Encoding`, ETag, `Content-Range`, and whether any proxy/CDN altered content. Never treat sending `identity` as an absolute guarantee every hop complied.

### 8.4. HTTP Libraries May Auto-Decompress

Some HTTP clients automatically decode gzip/br before handing bytes to the application. Using **decompressed** byte counts as offsets for Range requests against a **compressed** representation breaks splicing.

Moreover, a partial gzip response is rarely a standalone gzip stream decompressable mid-stream. If your application requires byte-accurate resumption, control content coding explicitly and know exactly which bytes are written to the temp file.

### 8.5. `Vary` and Content Negotiation

If the server selects representations by `Accept-Encoding`, responses typically need `Vary: Accept-Encoding` so caches separate variants. Likewise, `Vary: Accept` or `Vary: Accept-Language` may be needed when those fields drive representation selection.

`Vary` helps caches pick the right response, yet **never replaces a strong ETag or integrity checks**. A CDN must never combine partial slices bearing different validators or variants simply because the URL matches.

### 8.6. Strong ETags for Variants and Byte Content

Example:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Encoding: gzip
Vary: Accept-Encoding
ETag: "guide-gzip-v3"

[gzipped representation]
```

Clients must never take bytes of `"guide-gzip-v3"` and splice them onto a temp file from `"guide-identity-v3"`. ETags are meaningful only when **consistently issued by the server**; clients must never invent tags from filenames or timestamps.

## 9. Designing Client-Side Resumption State

A lone temp file like `report.part` lacks the context to know which exact bytes it holds. A downloader should store **metadata tied to the verified bytes**.

### 9.1. Minimal Metadata Model

Example JSON **designed by the application**, not an HTTP-mandated structure:

```json
{
  "resourceUrl": "https://api.example.test/v1/files/f-42/download",
  "selectedEncoding": "identity",
  "strongEtag": "\"report-v7\"",
  "expectedTotalBytes": 1000,
  "verifiedPrefixBytes": 400,
  "temporaryFile": "f-42.part",
  "integrityAlgorithm": "SHA-256",
  "expectedDigest": null
}
```

Here:

- `resourceUrl` or object ID identifies the resource; across redirects, track the final representation.
- `selectedEncoding` records the content coding used when saved bytes were fetched.
- `strongEtag` is the validator actually issued by the server.
- `expectedTotalBytes` (if known) is the total length of the **selected representation**.
- `verifiedPrefixBytes` counts only a **contiguous prefix written and verified**, not scattered intervals.
- `temporaryFile` is a **client-controlled** name/path, never raw untrusted `filename` from responses.
- `expectedDigest` can come from a signed manifest or separate contract when reliable integrity verification exists; `null` indicates no digest yet.

Never treat `Content-Disposition: filename="report.pdf"` as proof that local data belongs to the right representation, or use filenames to identify versions.

### 9.2. Steps for Resuming a Contiguous Prefix

**Step 1 — Initial GET.** Client receives `200`, records `Content-Type`/`Content-Encoding`/`Content-Length` and strong ETag (if any), and writes bytes to a temp file. If disconnected, determine the **exact number of bytes successfully written**.

**Step 2 — Verify state.** Confirm the temp file still holds the valid prefix, metadata aligns, and no other writer modified it. Never compute offsets from *expected* progress UI numbers.

**Step 3 — Send resume request.** When an eligible strong validator exists:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Range: "report-v7"
Accept-Encoding: identity

```

**Step 4 — Branch on status.** On `206`, parse `Content-Range` and verify offset/byte count/representation. On `200`, treat the body as a fresh file—never append. On `416`, check size/validator; handle auth or transport errors separately.

**Step 5 — Commit safely.** Once all bytes arrive and integrity checks pass per contract, rename/commit the temp file to the completed download. Never expose a "completed" file merely because response headers promised enough bytes.

### 9.3. Verify `Content-Range` Before Writing at Offset

For `Range: bytes=400-` on a 1,000-byte representation, expected response when validator matches:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 400-999/1000
Content-Length: 600
ETag: "report-v7"

[600 bytes]
```

The client must check:

1. Unit is `bytes`, not another unit.
2. `first = 400` equals the exact first missing byte.
3. `last = 999` and `total = 1000` are valid: `0 <= first <= last < total`.
4. Body delivers **600 bytes** when the response completes.
5. Validator/representation variant/content coding match the temp file.
6. No malformed headers or unexpected redirect switching the destination resource outside policy.

**Never blindly write at offset 400** just because status is `206`: an unexpected `Content-Range`, a multi-range body, or an origin bug can misplace bytes.

### 9.4. `416` When Offset Equals Length — Not Necessarily Complete

If the client saved 1,000 bytes, `Range: bytes=1000-` may return:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

This **does not prove** the local file is valid:

- The local file might hold 1,000 bytes with 20 duplicated and 20 missing.
- The selected representation might have the same length with different content/ETag.
- Saved bytes might be post-HTTP-decompression while the Range offset measured content-encoded bytes.
- The temp file might be unflushed or suffer I/O errors.

Check strong ETag, variant, expected length, and digest/checksum if available, or re-download/revalidate per contract.

### 9.5. `200` Can Appear Even When ETag Still Matches

Servers are **allowed to ignore Range** under HTTP semantics. Therefore, receiving `200` does not guarantee the file changed. The right action **remains treating it as a full representation** and replacing or resetting the temp file.

### 9.6. Bounded Retries and GET Idempotency

GET is **safe**; retrying GET after transport failures is generally safer than retrying file-creating POSTs, yet clients must still cap retry attempts, use backoff, and preserve integrity state. Never loop infinitely when Range repeatedly returns `416` or `200`.

### 9.7. Parallel Multi-Slice Downloads

If a downloader issues independent Range GETs in parallel:

- Every slice must share the **exact same selected representation and strong validator**.
- Each worker writes to its **own region** without colliding.
- If any worker receives `200` or a changed validator, re-evaluate **the entire plan**; never splice partials across versions.
- Commit only once all slices are filled with zero gaps or conflicts and integrity passes.
- Limit concurrent requests/random reads to avoid overloading origin/CDN.

`If-Range` helps enforce per-request consistency, yet the **client must still coordinate synchronization** across parallel workers.

## 10. `curl` Practice: Seeing `206` vs. `200` Clearly

Examples use a **hypothetical test endpoint you control** at `http://localhost:8080/files/example.bin`, without assuming it is running. To verify accurately, serve an immutable test file of known length and ETag.

### 10.1. Inspect Initial Metadata with HEAD

```bash
curl --http1.1 -I \
  'http://localhost:8080/files/example.bin'
```

HEAD can return `Content-Type`, `Content-Length`, `ETag`, and `Accept-Ranges`, **without sending response content**. If `Content-Length` appears in HEAD, it must reflect the byte length a corresponding GET would send per HTTP rules, not HEAD's own body.

**Never assume absent `Accept-Ranges` means Range is unsupported.** Servers can process ranges without advertising upfront; only an actual Range GET confirms.

### 10.2. Fetch One Slice, Separating Headers from Binary Output

```bash
curl --http1.1 \
  -r 0-399 \
  -D - \
  -o ./first-400.bin \
  'http://localhost:8080/files/example.bin'
```

`-r 0-399` corresponds to `Range: bytes=0-399`. `-D -` prints headers to stdout, while `-o` saves the **response body** to disk. If the server returns `206` with `Content-Range: bytes 0-399/1000`, the body is 400 bytes; if it returns `200`, the file may hold the entire representation.

Never run `-i -o ./first-400.bin` assuming the binary file is header-free. Use `-D -`/`--dump-header -` to keep headers and content separate.

### 10.3. Resume with `If-Range`

```bash
curl --http1.1 \
  -H 'Range: bytes=400-' \
  -H 'If-Range: "report-v7"' \
  -H 'Accept-Encoding: identity' \
  -D - \
  -o ./resume-response.bin \
  'http://localhost:8080/files/example.bin'
```

This snippet **only sends the request and saves the response**. It does not branch on `206`/`200` and **does not auto-append**. Inspect status, `Content-Range`, `ETag`, and byte count before splicing onto an existing file.

### 10.4. Intentionally Testing a Stale Validator

Against your test server, supply a hypothetical outdated ETag:

```bash
curl --http1.1 \
  -H 'Range: bytes=400-' \
  -H 'If-Range: "stale-version"' \
  -D - \
  -o ./stale-result.bin \
  'http://localhost:8080/files/example.bin'
```

If the server implements `If-Range` per spec and the validator mismatches, it **ignores Range**; when a regular GET succeeds, you receive **full `200`**. Do not expect `412` just because `If-Range`'s validator is stale.

### 10.5. Testing Offset Past End

```bash
curl --http1.1 \
  -r 2000- \
  -H 'If-Range: "report-v7"' \
  -D - \
  -o ./beyond-end-result.bin \
  'http://localhost:8080/files/example.bin'
```

With a 1,000-byte representation and matching validator, a range-capable server can return `416` with `Content-Range: bytes */1000`. If the validator mismatches or Range is ignored, full `200` can also occur.

### 10.6. Testing Multi-Range with `If-Range`

```bash
curl --http1.1 \
  -H 'Range: bytes=0-9,100-109' \
  -H 'If-Range: "report-v7"' \
  -D - \
  -o ./multipart-result.body \
  'http://localhost:8080/files/example.bin'
```

If the server fulfills both slices, the response can have `Content-Type: multipart/byteranges`. The output file contains the **entire MIME structure**, not just 20 raw payload bytes. You need a parser extracting boundaries, each part's `Content-Range`, and exact byte offsets.

### 10.7. Testing Date-Based `If-Range`

```bash
curl --http1.1 \
  -H 'Range: bytes=400-' \
  -H 'If-Range: Wed, 21 Oct 2015 07:28:00 GMT' \
  -D - \
  -o ./date-range-result.bin \
  'http://localhost:8080/files/example.bin'
```

This is a **syntax test**. In a real downloader, only build date-based `If-Range` when **no ETag exists** and the date is strong per RFC. An arbitrary sample date **does not match** your file.

### 10.8. Redirects Through Object Storage

```bash
curl --http1.1 -L \
  -H 'Range: bytes=400-' \
  -H 'If-Range: "report-v7"' \
  -D - \
  -o ./redirected-download.bin \
  'http://localhost:8080/v1/files/f-42/download'
```

`-L` instructs curl to follow redirects, yet **never assume** redirecting to another origin preserves Range, `If-Range`, authorization, and selected representation identically to the original origin. Inspect the final response, client header-forwarding policies, signed URLs, and object-storage ETags. Never paste real tokens into shared commands/logs.

## 11. Java `HttpClient`: Inspecting Status Before Writing Files

In Java 11+, `java.net.http.HttpClient` can send `Range` and `If-Range` and inspect response status and headers. Example **for small test files**:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class IfRangeProbe {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder(
                        URI.create("http://localhost:8080/files/example.bin"))
                .header("Range", "bytes=400-")
                .header("If-Range", "\"report-v7\"")
                .header("Accept-Encoding", "identity")
                .GET()
                .build();

        HttpResponse<byte[]> response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());

        int status = response.statusCode();
        String contentRange = response.headers()
                .firstValue("Content-Range")
                .orElse("(absent)");
        String etag = response.headers()
                .firstValue("ETag")
                .orElse("(absent)");
        String coding = response.headers()
                .firstValue("Content-Encoding")
                .orElse("(identity or unspecified)");

        System.out.println("Status: " + status);
        System.out.println("Content-Range: " + contentRange);
        System.out.println("ETag: " + etag);
        System.out.println("Content-Encoding: " + coding);
        System.out.println("Received bytes: " + response.body().length);

        if (status == 206) {
            System.out.println(
                    "Partial response: verify headers before append");
        } else if (status == 200) {
            System.out.println(
                    "Full representation: replace prior partial file");
        } else {
            System.out.println(
                    "Do not append: handle this status separately");
        }
    }
}
```

This example **performs no append** because it omits `Content-Range`, variant, validator, and integrity verification. `BodyHandlers.ofByteArray()` holds the entire body in RAM: if the server returns full `200` instead of `206`, a large file creates memory pressure. Use only for small test resources; production requires streaming and bounded file output.

### 11.1. Never Treat Every `2xx` as "Missing Bytes"

Code like:

```java
// INSUFFICIENTLY SAFE for a resumable HTTP downloader.
if (response.statusCode() >= 200 && response.statusCode() < 300) {
    append(response.body());
}
```

breaks on full `200`, `206 multipart/byteranges`, and other 2xx responses. **Write only after verifying metadata and actual received ranges.**

### 11.2. Needs a `Content-Range` Parser with Arithmetic Validation

Logical workflow for a single-range `206`:

```text
if status == 206 and selected response is single-range:
    read Content-Range as "bytes first-last/total"
    validate unit == bytes
    validate first >= 0, last >= first
    if total known: validate last < total
    validate first == verifiedPrefixBytes (or expected offset)
    validate body bytes == last - first + 1
    validate representation version / strong ETag / content coding
    then write the bytes to the validated offset
else if status == 200:
    store response as a new full representation
else if status == 416:
    inspect Content-Range bytes */total, validator and local state
else:
    handle auth, preconditions, cache or transport error
```

This is **pseudocode for learning**, not a drop-in parser: it omits huge integers, multiple ranges, HTTP-dates, variant switches, mid-stream interruptions, and `304`'s empty body. Never split headers with `split("-")` while ignoring the remaining constraints.

### 11.3. State Machine Model for a Downloader

You can model it as a state machine:

```mermaid
stateDiagram-v2
    [*] --> New
    New --> Downloading: GET
    Downloading --> PartialSaved: Disconnect after writing N verified bytes
    PartialSaved --> ResumeRequested: Range + If-Range
    ResumeRequested --> Downloading: 206, validate and continue writing
    ResumeRequested --> Replacing: 200 full representation
    ResumeRequested --> Rechecking: 416 or other status
    Replacing --> Downloading: Start fresh temp file
    Rechecking --> ResumeRequested: Bytes remain, valid offset/validator
    Rechecking --> Failed: Unable to synchronize
    Downloading --> Completed: Full data + integrity PASS
    Completed --> [*]
    Failed --> [*]
```

This is a **simplified model**; real software also handles timeouts, cancellation, re-authentication, retry budgets, auto-decompression, disk quotas, and crash recovery.

### 11.4. Successful Request Does Not Guarantee File Is Safe on Disk

A `206` can end prematurely due to I/O or connection reset; once headers are sent, the server cannot change status to `500` in the same response. Clients must:

1. Count **bytes actually written successfully**.
2. Flush or sync temp file/metadata per durability requirements.
3. Never treat `Content-Length` as guaranteed received bytes.
4. Verify integrity if a manifest/checksum is available.
5. Keep or discard incomplete fragments per verification state and recompute offsets next time.

## 12. Spring Boot/Spring MVC: Consistent Range and Validator Serving

On a Java server, a download endpoint must determine **which file** the caller may view **before** evaluating byte ranges. `If-Range` does not solve authorization or path traversal.

### 12.1. `Resource` Endpoint with Strong ETag

Spring Boot 3 / Spring MVC example:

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
class DownloadController {
    private final DownloadCatalog catalog;

    DownloadController(DownloadCatalog catalog) {
        this.catalog = catalog;
    }

    @GetMapping("/{id}/download")
    ResponseEntity<Resource> download(@PathVariable String id) {
        // Authorize by object ID and principal before reading file.
        // ID and original filename must never become filesystem paths.
        DownloadAsset asset = catalog.findAuthorizedDownload(id);
        Resource content =
                new FileSystemResource(asset.serverControlledPath());

        ContentDisposition disposition = ContentDisposition
                .attachment()
                .filename(asset.safeAsciiFilename())
                .build();

        return ResponseEntity.ok()
                .contentType(asset.verifiedMediaType())
                .eTag(asset.strongEtag())
                .header(HttpHeaders.CONTENT_DISPOSITION,
                        disposition.toString())
                .header("Accept-Ranges", "bytes")
                .body(content);
    }
}
```

`DownloadCatalog` is a **hypothetical application service**, not a built-in Spring class. It must enforce authentication, tenant/object authorization, storage root containment, file type, read permissions, and strong validators. Files must stay stable during streaming: avoid returning v7 ETag/size alongside v8 bytes.

### 12.2. Does Every Spring Version Handle `If-Range` Automatically?

**Never assume so.** Spring MVC handles byte ranges for certain `Resource`/`ResponseEntity<Resource>` return types, typically when the initial status is `200` and the resource supports length and repeatable reads. However, exact handling of `If-Range`, conditional requests, multi-range, and framework intervention order **must be verified on your deployed version**.

| Return type | What must be verified |
|---|---|
| `FileSystemResource` | Can the resource reopen/read by offset with accurate length; is MVC Range support active? |
| `InputStreamResource` | May be single-read; not all Range converters support it. |
| `StreamingResponseBody` | Does not automatically handle Range; requires custom logic or another layer. |
| `ResponseEntity<byte[]>` | Do not assume the framework converts it to `206` just because the body is a byte array. |
| `ResourceRegion`/`HttpRange` | Can assist region handling at the framework layer when properly configured. |
| Object storage / CDN | Which hop emits `206`/`200`/`416` and evaluates `If-Range`? |

**Merely adding `Accept-Ranges: bytes` does not guarantee the endpoint handles `If-Range` properly.** Write integration tests for both matching and mismatching validators.

### 12.3. Origin Rules When Implementing Manually

If the application implements Range manually rather than relying on converters/framework, the **conceptual** logic must be:

```text
authenticate + authorize caller for object ID
select a stable representation and strong ETag
evaluate normal HTTP preconditions
if GET without Range would not be 200:
    return that result (such as 304, 412, 403, 404)

if there is no supported Range request:
    return normal full 200 response

if If-Range is present:
    compare against current selected representation:
        entity-tag -> strong comparison
        HTTP-date -> exact validator-date match
    if it does not match:
        ignore Range and return full 200

validate Range syntax, limits and satisfiability
if no range can be served or unacceptable range set:
    respond 416 when appropriate, with "Content-Range: bytes */N"
else if a single interval is being returned:
    respond 206 with "Content-Range: bytes first-last/N"
    stream exactly those bytes
else:
    respond 206 multipart/byteranges with Content-Range in each part
```

This is **pseudocode**, not a complete HTTP server implementation. In the RFC, fields like `If-Match`, `If-None-Match`, and `If-Unmodified-Since` have specific evaluation ordering; do not replace them with three arbitrary `if` statements. **Servers must ignore `If-Range` if the request has no `Range` or the resource does not support Range.**

### 12.4. Why Not Hardcode `206` While Still Sending the Full File?

Incorrect example:

```java
// WRONG: bytes have not been sliced and valid Content-Range is missing.
return ResponseEntity.status(206).body(content);
```

`206` asserts the response contains **one or more specific slices** of the selected representation. Passing the whole `Resource` with an arbitrary `206` status tricks clients into appending the entire file. Single-range requires `Content-Range` and exact byte counts; multi-range requires valid `multipart/byteranges` or another compliant handling.

### 12.5. Minimum Integration Tests

| Request / test | What must be verified |
|---|---|
| GET without `Range` | Full `200`, accurate media type and strong ETag. |
| GET `Range: bytes=0-0` | If supported, `206` with 1 byte and `Content-Range`. |
| GET `Range: bytes=400-` + `If-Range: "v7"` on v7 file | `206` if server processes Range, accurate offset and byte count. |
| Same Range/If-Range after file updated to v8 | **Full `200`** when validator mismatches. |
| `If-Range: W/"v7"` | Weak tag must not match under strong comparison. |
| `If-Range` with valid strong date | Evaluated per HTTP-date validator rules. |
| `If-Range` with mismatching date | Range ignored; typically `200`. |
| Only `If-Range`, no `Range` | `If-Range` ignored; regular GET. |
| `Range: bytes=1000-` with matching validator | When processing Range, `416` with `bytes */1000` where appropriate. |
| Malformed `Range` or unknown unit | Do not lump every error into `416`. |
| Multi-range `Range` | Proper `206 multipart` part headers or clear fallback policy. |
| Matching `If-None-Match` + Range | `304` per preconditions; no bytes sent for append. |
| Failing `If-Match` + Range | `412` per preconditions; no append. |
| Gzip and identity variants | ETag/Range/`Content-Encoding` consistent per selected representation. |
| File modified mid-stream | Never serve v8 bytes under v7 metadata. |
| Unauthorized caller | Returns neither partial bytes nor sensitive size/ETag. |

**Never test controllers solely by calling Java methods directly**; Range processing can live in message converters, servlet containers, reverse proxies, or CDNs. Include real HTTP tests across the intended deployment path.

## 13. Caching and `If-Range`: Avoiding Mixed Partial Responses

An HTTP cache or CDN can hold a partial representation already fetched. Yet **matching URI, filename, or length does not guarantee matching bytes**.

### 13.1. Two Slices Sharing the Same Strong ETag

```text
Slice A: bytes 0-399/1000,   ETag "report-v7"
Slice B: bytes 400-999/1000, ETag "report-v7"
```

When HTTP Caching conditions hold, two slices of the exact same selected representation/strong validator can be combined to serve full content. Caches must obey cacheability, freshness, `Vary`, and partial-response combining rules.

### 13.2. Never Splice Two Different Strong ETags

```text
Slice A: bytes 0-399/1000,   ETag "report-v7"
Slice B: bytes 400-999/1000, ETag "report-v8"
```

Cannot be combined simply because offsets add up to 1,000 bytes. The resulting file matches neither v7 nor v8.

### 13.3. `If-Range` vs. `If-None-Match` in Caching Strategy

`If-None-Match` fits when the client/cache **already holds a complete representation** and wants to avoid re-downloading if unchanged. `If-Range` fits when the client **holds only part** and wants missing bytes if the version still matches.

A `304` response carries no new bytes to finish a temp file. A `200` response after an `If-Range` mismatch delivers the entire new representation, avoiding an extra request.

### 13.4. `Cache-Control` Is Not Disabled by `attachment`

`Content-Disposition: attachment` suggests downloading the file yet **does not prevent caching**. For private documents:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice.pdf"
Cache-Control: no-store
ETag: "invoice-v7"

[private PDF bytes]
```

`no-store` prevents caches from retaining responses per HTTP rules; `private` has distinct semantics allowing private caches under appropriate conditions. Balance resume UX against cache policy and sensitivity. **ETag and resource size can themselves be sensitive metadata** and should not be exposed prior to authorization.

### 13.5. Shared Caches and Authorization

Responses for requests with `Authorization` follow special shared-cache rules. Never mark personal files `Cache-Control: public` just to speed up resumption, and never assume a CDN isolates tenants automatically if cache keys/configuration are flawed. Range downloads need consistent policy across every hop.

## 14. CDNs, Redirects, and HTTP Versions

### 14.1. `If-Range` Can Be Handled at the Edge

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN / Edge
    participant O as Java origin
    C->>E: GET + Range: bytes=400- + If-Range: "v7"
    alt Edge holds valid v7 representation
        E-->>C: 206 + Content-Range + v7 bytes
    else Edge needs origin or revalidation
        E->>O: GET/revalidate per cache and Range policy
        O-->>E: 200 / 206 / 304 / 416 ...
        E-->>C: Final response consistent with selected representation
    end
```

The edge can serve partial responses from cache, enforce Range policies, or forward to origin. You cannot assume the **backend controller ran** just because the client received `206` or `200`.

When debugging, inspect `Via`, `Cache-Status` if present, correlation IDs, and origin/CDN logs. Never trust an unverified custom header as absolute proof; trace the actual request path.

### 14.2. HTTP/1.1, HTTP/2, and HTTP/3 Preserve Semantics

| Feature | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Status | `HTTP/1.1 206 Partial Content` | `:status: 206` | `:status: 206` |
| Request fields | Text header lines on wire | HPACK header block | QPACK header block |
| Content framing | HTTP/1.1 framing; chunked when valid | DATA frames on stream | DATA frames on QUIC stream |
| `Range` + `If-Range` | Standard HTTP semantics | Unchanged | Unchanged |
| `Content-Range` and `206` | Same byte-offset semantics | Unchanged | Unchanged |
| Multi-range | MIME `multipart/byteranges` | Still MIME body | Still MIME body |

**Never confuse an HTTP/2 DATA frame or HTTP/1.1 chunk with a byte-range interval.** Framing determines transport delivery; Range specifies positions **inside the selected representation**.

### 14.3. Redirects to Signed Download URLs

An application may issue a redirect to short-lived signed object-storage URLs:

```text
GET /v1/files/f-42/download   -> 302 Found + Location to storage
GET signed storage URL        -> 200 or 206 from storage
```

Some HTTP clients/SDKs do not preserve custom headers identically across redirects; security policies also strip credentials across origins. Therefore:

1. Verify whether your API **supports Range and `If-Range` across redirects**.
2. Inspect the final response that **actually sends bytes**, not merely `302` metadata.
3. Check whether the redirect target could point to a **different object version**; pin signed URLs to specific objects/versions when needed.
4. Never forward app bearer tokens or cookies to an untrusted origin.
5. Keep signed URLs out of unnecessary logs and referrers.

A change in destination can make the origin's strong ETag incompatible with the validator returned by storage. When that happens, never splice onto old data automatically.

### 14.4. Proxies Altering Content Coding or Response Body

A reverse proxy may buffer, gzip, or re-encode data. If it changes the selected representation while leaving the old strong ETag/`Content-Range` intact, client resumption can corrupt files. Test **end-to-end** and avoid uncontrolled content coding on downloads requiring random access.

### 14.5. Transport Failures Are Not HTTP Status Codes

If a TLS failure, stream reset, or timeout happens before receiving the final status, the client may **not know whether the server intended 206, 200, or 416**. Never assign `500` to every network failure. Retain verified partial state and retry per policy instead of guessing.

## 15. Security and Reliability When Using `If-Range`

### 15.1. `If-Range` Does Not Bypass Authentication or Authorization

An unauthorized caller must not retrieve **a single byte** of a private file just by supplying a valid validator and a tiny `Range`:

```http
GET /v1/tenants/t-17/files/f-42/download HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
Range: bytes=0-0
If-Range: "report-v7"

```

Servers must verify principal, tenant, object ID, and access permissions before reading bytes or disclosing sensitive metadata. `If-Range` and ETags are **version-checking mechanisms**, not proof of ownership.

### 15.2. Never Use Client-Supplied Filenames or Paths as Resource Identity

Unsafe example:

```java
// DO NOT DO THIS: caller controls physical filesystem path.
Path requestedFile = fileRoot.resolve(
        request.getParameter("filename"));
```

Never combine a raw filename with a caller-supplied offset to read arbitrary filesystem bytes. Accept a **resource ID**, authorize by ID and tenant, resolve to a **server-controlled storage key**, check for symlinks/path traversal, and only then serve ranges of the verified object.

### 15.3. Avoid Weak or Reused ETags

A strong ETag built **solely from file size** fails if two versions share the same length with different bytes:

```text
v7: size = 1000, content = X
v8: size = 1000, content = Y
Bad ETag: "size-1000" for both
```

A client sending `If-Range: "size-1000"` would get `206` from v8 and splice it onto v7's partial. Use genuinely strong validators for the selected representation, such as immutable version IDs or appropriate content digests.

### 15.4. Keep Streamed Resources Consistent

If a server computes `ETag: "v7"` and `Content-Length: 1000`, then reads a file overwritten to v8 mid-stream, it sends v7 metadata with v8 bytes. To prevent this:

- Serve **immutable** objects or versioned keys.
- Use snapshots or stable read handles per storage semantics.
- Guard against races when files are replaced, truncated, or renamed.
- Never accept partial responses across multiple content versions under one strong validator.
- Measure actual bytes sent and handle post-commit I/O failures.

### 15.5. Range Abuse Still Exists Even When `If-Range` Matches

A client can send hundreds of small ranges in one request or thousands of concurrent Range GETs, causing:

1. High random I/O, especially on network storage.
2. Elevated CPU cost computing and sorting ranges.
3. Large `multipart/byteranges` MIME overhead.
4. Increased cache misses and open streams.
5. High logging and memory cost for minimal useful payload.

Servers should cap range counts, total bytes/overhead, concurrency, and request rate. A matching `If-Range` **creates no exception** to resource limits. Never use `Range` to bypass quotas, and never allocate large arrays directly from caller-requested lengths.

### 15.6. Parsers Must Prevent Overflow

Example:

```http
Range: bytes=999999999999999999999999999-
If-Range: "report-v7"
```

A valid `If-Range` does not make those offsets safe. Casting to `int` and overflowing negative can cause wrong seeks or crashes. Use a standard parser, bound digit counts, validate before seeking/allocating, and distinguish malformed from unsatisfiable.

### 15.7. `416` Can Disclose Size

Response:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */8543021

```

discloses that the selected representation is currently 8,543,021 bytes long. For private files, emit metadata only after caller authorization. An API hiding object existence may return `404` to unauthorized callers, applied consistently across GET/HEAD/Range.

### 15.8. `Content-Disposition` Does Not Replace Permissions or Cache Policy

`Content-Disposition: attachment` only hints download behavior; it does not prevent caching or stop user agents from opening files. For sensitive data, apply proper `Cache-Control`, verified media types, and browser/origin protections as needed.

### 15.9. Never Log Signed URLs or Tokens

When investigating resumption, logs help when recording object ID, offset, status, and validator version. Never log raw `Authorization`, active signed URLs, session cookies, file contents, or sensitive filenames. Escape/redact logs because caller-supplied filenames/headers can inject fake log entries.

## 16. Troubleshooting When `If-Range` "Doesn't Work"

### 16.1. Symptom Matrix

| Symptom | Possible causes | What to check |
|---|---|---|
| Sent `If-Range` and `Range`, still got `200` | Validator mismatch or Range ignored. | Current ETag, selected representation, route/server behavior. |
| Got `206` even though resource changed | Reused bad strong ETag, stale cache, or wrong origin metadata. | Verify bytes/version and validators across hops. |
| Got `206` yet spliced file is corrupt | Wrong offset, different content coding, damaged local partial, or wrong body. | Parse `Content-Range`, compare ETag/coding, count bytes, check digest. |
| Got `304` when wanting missing bytes | `If-None-Match`/cache precondition matched. | Check condition order and use `If-Range` properly. |
| Got `412` | `If-Match`/`If-Unmodified-Since` failed. | Do not blame plain `If-Range` mismatch. |
| Got `416` with `bytes */1000` | Offset past representation or range set rejected. | Check local prefix length, version, and total. |
| `If-Range: W/"v7"` failed to return partial | Weak ETag invalid for strong comparison. | Obtain a strong validator or restart download. |
| HTTP-date `If-Range` rarely matches | Timestamp rounded, timezone/format mismatch, weak validator. | Check `Last-Modified` and exact-match requirement. |
| Sent `If-Range` without `Range`, got full `200` | `If-Range` ignored per spec. | Include `Range` if partial is desired and supported. |
| `Content-Encoding` switched from identity to gzip | Different variant; offsets incompatible. | Preserve negotiation headers and inspect final response. |
| CDN response differs from origin | Edge handles Range/cache/ETag or re-encodes. | Trace response hop, validators, and per-hop headers. |
| ZIP file resume fails | Confused gzip content coding with ZIP format, or file replaced. | Verify `Content-Encoding` and raw ZIP bytes. |
| `Accept-Ranges` absent | Server did not advertise support upfront. | Try valid Range if permitted; inspect actual status. |
| `206 multipart` looks larger than requested data bytes | MIME boundaries/headers included in body. | Parse each part; never append raw MIME. |
| 0-byte file produces `416` | No byte 0 to serve. | Inspect `bytes */0` if present; never fabricate bytes. |
| Origin has no request log yet client got `200`/`206` | Edge/CDN served from cache. | Check CDN logs/request IDs and origin traffic. |
| Server returned `206` yet content truncated | Stream reset, proxy buffering, or storage I/O error. | Count actually received bytes rather than trusting `Content-Length`. |
| Same filename yet different ETag | File updated or different representation variant. | Never treat filename as version identity. |
| Same ETag yet different bytes | Broken strong validator or intermediary mutation. | Fix ETag generation and cache/coding policies. |
| No HTTP status received | DNS, TCP, TLS, timeout, stream reset prior to response. | Distinguish transport error; bounded retry. |

### 16.2. Practical Debugging Order

1. Record **URI, GET method**, principal, and authorized file ID.
2. Confirm whether the initial request returned a **strong or weak ETag**, content type/coding, and total length.
3. Verify the local partial holds a **valid contiguous prefix** and exact offset `N`.
4. Confirm the resume request sends **both `Range` and `If-Range`**.
5. Read the **final response status**, not just `Accept-Ranges`.
6. On `206`, verify `Content-Range`, body byte count, and validator.
7. On `200`, detect the new representation and **do not append**.
8. On `416`, inspect `Content-Range: bytes */N` if present; never blindly assume completion.
9. Compare `Accept-Encoding`, `Content-Encoding`, `Vary`, redirect URLs, and ETags.
10. Determine whether CDN, proxy, storage, or origin generated the response.
11. Confirm the stream finished without reset; keep secrets out of logs.

### 16.3. Safe Structured Log Example

```text
requestId=req-906
method=GET
route=/v1/files/{id}/download
resourceId=f-42
requestedRange=bytes=400-
ifRangeKind=strong-etag
ifRangeMatched=true
selectedEncoding=identity
selectedVersion=report-v7
responseStatus=206
servedContentRange=bytes 400-999/1000
bytesActuallyWritten=600
responseSource=origin
```

These fields are **application-defined**, not mandatory HTTP headers. Record `ifRangeMatched` or `bytesActuallyWritten` only if **actually observed/measured**, never guessed from headers. Avoid logging full ETags if they embed sensitive internal structure; log a managed version fingerprint when needed.

## 17. Practice Exercises with Answers

### Exercise 1 — What Does `If-Range` Do?

A client has the first 400 bytes of v7 and wants bytes 400 onward **only if the file is still v7**. Which request fields are needed?

**Answer:** `Range: bytes=400-` and `If-Range: "v7"` (where `"v7"` is the **strong ETag** issued by the server for the selected representation).

### Exercise 2 — Still v7

File v7 is 1,000 bytes long; client sends `Range: bytes=400-` + `If-Range: "v7"`. The server honors Range and the tag matches. What can a valid `206` response contain?

**Answer:** `Content-Range: bytes 400-999/1000`, a **600-byte** body, and ETag/representation matching v7.

### Exercise 3 — Updated to v8

A client holds partial v7 while origin is now v8. `If-Range: "v7"` mismatches. What should the server do with `Range`?

**Answer:** **Ignore Range**, process GET normally, and typically return **`200 OK` with full v8** if no other errors/conditions apply. Never return `412` solely because `If-Range` mismatched.

### Exercise 4 — Why Not Append `200`?

A client holds 400 bytes of v7 and receives `200` with 1,100 bytes of v8. How long would the file become if appended, and is that safe?

**Answer:** It would become **1,500 bytes** (400 + 1,100) of mixed representations. **Replace** with full v8; never append.

### Exercise 5 — Server Ignores Range on Its Own

A client sends `Range` and `If-Range` with a valid ETag yet gets `200`. Did the ETag definitely change?

**Answer:** No. The server can **ignore Range** even when the validator still matches. The client must still treat `200` as a full response.

### Exercise 6 — `If-Range` Without `Range`

A client sends GET with only `If-Range: "v7"`. Must the server pick a byte slice or return `304`?

**Answer:** No. **`If-Range` is ignored** when `Range` is absent; the request runs as a normal GET subject to any other conditions present.

### Exercise 7 — Weak ETag

The initial response had only `ETag: W/"v7"`. May the client generate `If-Range: W/"v7"`?

**Answer:** **No.** The RFC forbids clients from creating `If-Range` with a weak entity-tag, since weak comparison cannot guarantee byte-accurate resumption.

### Exercise 8 — Strong ETag Need Not Be a Hash

An ETag is `"generation-22"` with no SHA-256 hex string. Can it be a strong ETag?

**Answer:** Yes, provided the **server guarantees** the strong validator changes whenever selected representation bytes change per rules. ETags are **opaque** to clients and do not have to be public hashes.

### Exercise 9 — ETag Based Only on Size

Two file versions are both 1,000 bytes long with different content, yet the server gives both the strong ETag `"size-1000"`. Why is this dangerous?

**Answer:** Clients/caches can splice slices from two incompatible versions because the validator fails to distinguish byte changes. Fix ETag generation.

### Exercise 10 — HTTP-Date in `If-Range`

A client has both a strong ETag and `Last-Modified`. Which validator should it prefer for resumption?

**Answer:** Prefer the **strong ETag**. Clients must not build date-based `If-Range` when an entity-tag exists, and dates may be used only when strong per RFC.

### Exercise 11 — How Does the Server Compare Dates?

`If-Range` contains an HTTP-date. Can the server treat any recent date prior to now as a match?

**Answer:** No. For the date form, servers must evaluate an **exact match** against the selected representation's date validator, never an arbitrary `<=` check.

### Exercise 12 — `Date` vs. `Last-Modified`

Should a client take the response `Date` header and send it in `If-Range`?

**Answer:** No. `Date` records when the message was generated; date validators typically derive from `Last-Modified` and must satisfy RFC strong-validator conditions before client use.

### Exercise 13 — `If-Match` Mismatch

A Range GET sends `If-Match: "v7"` while the server holds v8. What response fits, and how does it differ from `If-Range`?

**Answer:** Mismatched `If-Match` can produce **`412 Precondition Failed`**, whereas mismatched `If-Range` makes the server ignore Range and typically return **full `200`**.

### Exercise 14 — Matching `If-None-Match`

A GET carries `Range` and `If-None-Match: "v7"`, and the server returns `304`. Does the client receive missing bytes to append?

**Answer:** No. `304` carries no response content; `If-None-Match` is a conditional caching mechanism, not a substitute for `If-Range` to fetch missing bytes.

### Exercise 15 — First Missing Byte

A client saved offsets 0–399 accurately. Is `Range: bytes=399-` right for resuming?

**Answer:** No, it starts at byte **399 which is already saved**, duplicating a byte if appended. The right offset is **400**, so use `bytes=400-`.

### Exercise 16 — Byte Count Math

Representation v7 is 1,000 bytes; server returns `Content-Range: bytes 400-999/1000`. How long must the single-range body be?

**Answer:** **600 bytes**, since `999 - 400 + 1 = 600`.

### Exercise 17 — Is `Content-Length` the Total File?

A `206` response has `Content-Length: 600` and `Content-Range: bytes 400-999/1000`. Is the original file 600 or 1,000 bytes?

**Answer:** The selected representation is **1,000 bytes**; this `206` response carries **600 bytes**.

### Exercise 18 — `416` with Matching Validator

File v7 is 1,000 bytes; client sends `Range: bytes=1000-` + `If-Range: "v7"`. The server honors Range. Which status can fit?

**Answer:** **`416 Range Not Satisfiable`** with `Content-Range: bytes */1000` if rejecting the empty range. The server could also ignore Range and return full `200`.

### Exercise 19 — Does `416` Prove Completion?

A local file has 1,000 bytes and receives `416` with `bytes */1000`. Can we declare the checksum valid?

**Answer:** No. Matching byte counts do not prove valid contents. Check strong validator, variant, and integrity/checksum per contract.

### Exercise 20 — Suffix and `If-Range`

A client sends `Range: bytes=-200` on 1,000-byte v7. If `If-Range` matches and the server honors it, what slice arrives?

**Answer:** Bytes **800–999**, the last 200 bytes. `If-Range` does not alter suffix calculation.

### Exercise 21 — Range Extending Past End

A 1,000-byte file, request `bytes=900-1200` with matching `If-Range`. Must it always return `416`?

**Answer:** No. The server can clamp and return **`bytes 900-999/1000`**, 100 bytes.

### Exercise 22 — Multi-Range

A client requests `bytes=0-9,100-109` with matching `If-Range` and receives `multipart/byteranges`. Can the whole body be appended as 20 raw file bytes?

**Answer:** No. The body contains **boundaries, CRLFs, and part headers**. Parse each part and `Content-Range`, then write at the right offsets.

### Exercise 23 — Identity vs. Gzip

A client holds 400 identity bytes, then receives a `206` of the gzip representation. Is splicing at offset 400 safe?

**Answer:** No. Byte ranges apply to the **selected representation**, which may be gzip bytes. Maintain consistent coding/validators or restart.

### Exercise 24 — ZIP Files

A client downloads `application/zip` with Range. Does that automatically imply `Content-Encoding: gzip`?

**Answer:** No. ZIP is a **file format**, distinct from HTTP content coding. Byte-range offsets follow the actual transmitted representation.

### Exercise 25 — Redirects

An API redirects to a signed object-storage URL. Does the ETag on the redirect response automatically apply to the final response?

**Answer:** No. Inspect the **final response** serving the actual bytes, the storage validator, client `Range`/`If-Range` forwarding, and resource version.

### Exercise 26 — Same Filename

Two versions both carry `Content-Disposition: attachment; filename="report.pdf"`. Can bytes be spliced because the filenames match?

**Answer:** No. Filenames are not validators. You need the same selected representation and exact strong ETag/version.

### Exercise 27 — Transport Failures

The server intended to send `206` yet TCP/TLS dropped before the client received headers. May the client assign status `206` or `500`?

**Answer:** No. The client may have **no final HTTP status**. Distinguish transport failures from received HTTP responses.

### Exercise 28 — Does `If-Range` Grant Access?

A user lacks permission to download a file yet knows its strong ETag. Can they send `If-Range: "v7"` + `Range: bytes=0-0` to fetch one byte?

**Answer:** No. The server must enforce **object-level authorization** before sending any byte or sensitive metadata.

### Exercise 29 — Parallel Downloaders

Two workers fetch different ranges; one receives `206` v7 while the other receives full `200` v8. Can those slices be assembled into one file?

**Answer:** No. Resynchronize the whole plan, pick one selected representation/strong validator, and commit only once all bytes verify.

### Exercise 30 — Framework Automation

A Spring MVC controller returns `ResponseEntity<Resource>` with ETag and `Accept-Ranges: bytes`. Is `If-Range` guaranteed to work identically across all Spring versions and CDNs?

**Answer:** No. Test over real HTTP with matching/mismatching validators, `200`/`206`/`416`, multi-range, content coding, proxies/caches, and I/O errors.

## 18. Checklist for Resumable Downloads with `If-Range`

| Question | Desired outcome |
|---|---|
| Is GET targeting an authorized resource? | Never use `If-Range` as a token or upload mechanism. |
| Did the client record exact verified bytes `N`? | Next offset is `N`, never duplicated or off by 1 byte. |
| Held **strong ETag** from prior representation? | Yes, preserved verbatim as an opaque validator. |
| Does ETag genuinely reflect byte/version changes? | Never built solely from filename or file size. |
| What if only a weak ETag is available? | Never construct `If-Range` from `W/"..."`. |
| If using date-based `If-Range`? | No ETag available, date is a strong validator, valid HTTP-date. |
| Does server evaluate date-based `If-Range` properly? | Exact match, never arbitrary "older than." |
| Does `If-Range` accompany `Range`? | Yes; without `Range`, server ignores `If-Range`. |
| Are normal preconditions evaluated before Range? | `304`/`412` handled per semantics. |
| How is validator mismatch handled? | Range ignored; regular GET usually returns full `200`. |
| When validator matches, is `206` mandatory? | No; server may still ignore Range per HTTP. |
| On single-range `206`, is `Content-Range` valid? | Valid `first`/`last`/`total` and exact body bytes. |
| On `206 multipart/byteranges`? | Parse each part; never append raw MIME. |
| On `200`? | Replace/truncate temp file; never append. |
| On `416`? | Check total, ETag, content coding, local bytes, and integrity. |
| Kept selected representation consistent? | Never mix identity/gzip/language/format variants. |
| Verified `Content-Encoding` and `Vary`? | Aligned with cache selection and byte offsets. |
| Is the streamed file immutable? | Strong ETag, total length, and body come from one snapshot/version. |
| Bounded `Range`/multi-range requests? | Prevents overflow, resource exhaustion, and range floods. |
| Authorized before sending bytes or sizes? | Never leak private data via Range/`416`/HEAD. |
| Appropriate cache policy for private files? | `private`/`no-store` as needed; never rely on `attachment`. |
| Tested redirects and CDNs? | Final response has accurate status, ETag, and bytes. |
| Client uses temp files and checksums when needed? | Commit only after completion and integrity pass. |
| Handled stream resets/timeouts? | Never guesses HTTP status; preserves verified bytes. |
| Tested Spring/framework directly over HTTP? | Tests matching/mismatching ETags, `206`/`200`/`416`, and variants. |

## Summary

**`If-Range` lets a client resume a download when the selected representation still matches its held validator.** Paired with `Range`, the client expresses: **if the validator still matches, honor the byte range; otherwise, send the full representation**. For entity-tags, `If-Range` requires **strong comparison**, and clients **must not generate it from weak ETags**. For HTTP-dates, clients may generate it only without an entity-tag and with a strong date; servers evaluate date forms via **exact match**.

During resumption, **`206` is useful only when `Content-Range`, actual received bytes, strong validator, and content coding all align**. `200` means the client must handle a **full representation** rather than appending; `416` does not prove completion on its own; `304`/`412` can arise from other preconditions. Never use filenames or `Content-Length` alone as validators.

For reliable implementation, maintain **temp files with metadata**, stable versions/ETags, object-level authentication and authorization, range limits, cache/CDN policies, and pre-commit integrity checks. Always inspect the **final response** across redirects or content coding, and measure actual transferred bytes instead of trusting headers alone.

**Reference standards:** RFC 9110 (*HTTP Semantics*: `If-Range`, entity-tags and strong comparison, `Range`/`Content-Range`, `206`/`416`, preconditions); RFC 9111 (*HTTP Caching*: validation, partial responses, and combining stored responses); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 2046 (*MIME multipart*). RFC 7233 is the historical document on byte-range requests, with HTTP semantics now integrated into RFC 9110. For Spring MVC `Resource`/`ResourceRegion`, Java `HttpClient`, `curl`, CDNs, and object storage, test against the **exact deployed versions and actual selected representations**.
