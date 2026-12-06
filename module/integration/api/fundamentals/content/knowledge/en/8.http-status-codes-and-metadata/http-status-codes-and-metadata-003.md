# Using 304 for Cache Validation and 206 for Partial Content

## 1. Two HTTP codes in 2xx–3xx solving two different needs

An integration application frequently needs to re-read data repeatedly and download large payloads over potentially unreliable networks. These raise two distinct questions:

1. **“Is the data I already saved still fresh?”** — **304 Not Modified** can be used in a conditional request to validate a stored representation without re-transmitting the body.
2. **“I only need a slice of the content—can I download just that part?”** — **206 Partial Content** can be used for a request asking for a *range* of a representation, typically a byte range.

For example, a sales system client already holds a 2 MB product catalog. Instead of re-downloading it every time the app opens, it sends a version-check condition: if unchanged, the server returns 304. Conversely, the client is downloading a large report file and the connection drops after 8 MB; if the server supports byte ranges, the client can request the remaining bytes and receive 206.

**304 and 206 are not two ways of calling the same thing.** Code 304 concerns **validating an already-held representation**; code 206 concerns **partially transferred content**. Both must be understood alongside request headers, response headers, caching, access control, and API policy.

This lesson belongs to the **“HTTP Status Codes and Response Metadata”** chapter in the **INTEGRATION_API_FUNDAMENTALS** module, where an API is treated as a **communication contract between systems**. To integrate properly, you cannot read only the status: you must also analyze `ETag`, `If-None-Match`, `Range`, `Content-Range`, `Cache-Control`, `Vary`, errors, and recoverability.

### Learning objectives

After this lesson, you will be able to:

- Explain when a server returns 304, why **304 has no response body**, and where the client gets the data from.
- Distinguish `ETag`/`If-None-Match` from `Last-Modified`/`If-Modified-Since`.
- Read and construct byte-range examples using `Range`, `Content-Range`, `Accept-Ranges`, and 206.
- Understand 200, 206, 304, and 416 across caching, file download, and resumable download flows.
- Design clients safely with respect to resource version changes, access permissions, and unexpected responses.
- Document cache/range commitments in API specs and contract tests.

## 2. Quick map: 200, 206, 304, and 416

| Status | Typically appears when | Representation body present? | What the client should do |
| --- | --- | --- | --- |
| **200 OK** | GET succeeds and server returns the full selected representation | Yes, for normal GET | Read and store/replace content per metadata |
| **206 Partial Content** | GET with valid `Range` is satisfied in full or in part by the server | Yes, but only the declared ranges | Verify `Content-Range`, assemble/write at the right offsets |
| **304 Not Modified** | Conditional GET/HEAD shows the stored representation is still suitable | **No** | Use stored copy, update cache metadata |
| **416 Range Not Satisfiable** | Range cannot be satisfied under range processing rules | May include error body | Verify size and version, and re-request appropriately |

Key statements:

- **206 belongs to 2xx**, meaning a partial content request succeeded under range policy.
- **304 belongs to 3xx**, yet it is **not a redirect to a new URL**. It indicates that a stored representation can be reused under cache validation semantics.
- **416 belongs to 4xx**, typically appearing when the client requests a range outside the current content.
- **206 is not “JSON with fewer items”**. It is an HTTP-layer *range requests* mechanism; API pagination is a different contract and normally still returns 200.

## 3. Background: representation, validator, and cache

### 3.1. Resource and selected representation

A URL such as `/v1/catalog` identifies the catalog resource. That resource may be represented in JSON, XML, or another format. HTTP calls the content matching the request and its associated metadata the **selected representation**.

When a client receives:

~~~http
GET /v1/catalog HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "catalog-v42"
Date: Fri, 27 Nov 2026 09:00:00 GMT

{
  "version": 42,
  "products": [
    { "sku": "BOOK-01", "name": "Sổ tay" }
  ]
}
~~~

it receives a **body** and **metadata**. `Cache-Control: public, max-age=60` is an illustrative caching policy: a conforming cache permitted to store it may consider the response *fresh* for the specified period, subject to HTTP cache age calculation rules. `ETag` is the validator for the selected representation.

Once the response is no longer fresh, the client/cache can **revalidate** instead of automatically downloading the entire body.

### 3.2. What is a validator for?

A **validator** lets the caller check whether a known representation still corresponds to the current one.

| Validator | Response header | Common request header | How to interpret |
| --- | --- | --- | --- |
| **Entity tag** | `ETag: "catalog-v42"` | `If-None-Match: "catalog-v42"` | Check entity tag match |
| **Modification time** | `Last-Modified: Fri, 27 Nov 2026 08:58:00 GMT` | `If-Modified-Since: Fri, 27 Nov 2026 08:58:00 GMT` | Check whether representation was modified after timestamp |

`ETag` is an opaque validator: the client must not assume `"catalog-v42"` is a numeric version it can increment or decrement. The server may generate an ETag from a hash, version, or internal mechanism; the client simply preserves and uses it per the HTTP contract.

An entity tag can be:

- **Strong ETag**, e.g. `"catalog-v42"`: used in strong comparison for representation equivalence.
- **Weak ETag**, e.g. `W/"catalog-v42"`: used for semantic validation in cases allowing minor byte-level differences.

`If-None-Match` used with GET/HEAD applies **weak comparison** per HTTP semantics. Conversely, `If-Match` for write conditions typically relies on **strong comparison**; `If-Range` with an entity tag also requires an appropriate strong validator. Do not treat strong and weak as interchangeable notations.

### 3.3. Fresh cache, stale cache, and revalidation

~~~text
Client/Cache                        Origin API
     |                                  |
     |--- GET /catalog ---------------->|
     |<-- 200 + body + ETag ------------| store representation
     |                                  |
     |   While still fresh              |
     |--- read cached copy ------------>| (no need to contact origin)
     |                                  |
     |   When revalidation is needed    |
     |--- GET + If-None-Match --------->|
     |<-- 304 + metadata, no body ------| reuse stored body
~~~

**Having cached data** is a critical prerequisite for using 304: if a client receives 304 and **no longer holds the corresponding body**, it cannot treat status 304 as an empty JSON document for display. It must drop the relevant condition and re-request the full representation, per cache policy.

## 4. Code 304 Not Modified: avoiding re-transmission of existing body

### 4.1. ETag and If-None-Match flow

Step 1: the client fetches the data, storing the body and ETag:

~~~http
GET /v1/catalog HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "catalog-v42"

{
  "version": 42,
  "products": [
    { "sku": "BOOK-01", "name": "Sổ tay" }
  ]
}
~~~

Step 2: once the stored copy needs validation, the client asks whether the entity tag still matches:

~~~http
GET /v1/catalog HTTP/1.1
Accept: application/json
If-None-Match: "catalog-v42"
~~~

Step 3: if the condition matches and no new body is needed, the server returns:

~~~http
HTTP/1.1 304 Not Modified
Date: Fri, 27 Nov 2026 09:02:00 GMT
ETag: "catalog-v42"
Cache-Control: public, max-age=60
~~~

**There is no body in a 304 response.** The client uses the JSON body stored from the 200 response and updates cache metadata according to applicable rules. If the resource changed, the server returns **200 OK with the new body** and appropriate validator:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "catalog-v43"
Cache-Control: public, max-age=60

{
  "version": 43,
  "products": [
    { "sku": "BOOK-01", "name": "Sổ tay" },
    { "sku": "PEN-02", "name": "Bút" }
  ]
}
~~~

Do not write client code like `if (status == 304) JSON.parse(body)`. A 304 response does not carry JSON data, and the parser must run on the **stored body** or the new 200 body.

### 4.2. When can 304 occur?

304 is a response to a **conditional GET or HEAD**, typically when `If-None-Match` or `If-Modified-Since` shows the current representation does not need to be re-transmitted. HTTP does not allow returning 304 arbitrarily for every method.

For instance, with **GET/HEAD** having a matching `If-None-Match`, 304 is the appropriate outcome. With **other methods** having a matching `If-None-Match` (such as create-only PUT using `If-None-Match: *` when the resource already exists), failing the condition typically yields **412 Precondition Failed**, not 304.

Also do not interpret “Not Modified” as meaning the resource never changes. It only means: **in the context of the request and validator being evaluated, no new representation needs to be transferred**.

### 4.3. Validating with Last-Modified and If-Modified-Since

When the server supplies a modification time:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Last-Modified: Fri, 27 Nov 2026 08:58:00 GMT
Cache-Control: public, max-age=60

{ "version": 42 }
~~~

the client can send:

~~~http
GET /v1/catalog HTTP/1.1
If-Modified-Since: Fri, 27 Nov 2026 08:58:00 GMT
~~~

If the time condition matches, the server can return 304. Otherwise, it returns 200 with the current representation.

Modification timestamps have **resolution and limitations**: multiple rapid updates may occur within the same second, and clocks across components may drift. When an API supports appropriate ETags, ETag is generally the more reliable choice for representation validation.

If a request includes **both** `If-None-Match` and `If-Modified-Since`, a conforming server must evaluate **`If-None-Match`** and ignore `If-Modified-Since` per HTTP semantics precedence. Clients should not invent conflicting logic by treating both conditions as always having equal weight.

### 4.4. Metadata accompanying 304

304 has no body, yet still carries **important response headers**. Under HTTP semantics, a server generating 304 must send any applicable headers among `Cache-Control`, `Content-Location`, `Date`, `ETag`, `Expires`, and `Vary` that would have been sent in the corresponding 200 response. Metadata allows caches to update stored entries.

| Header | Purpose |
| --- | --- |
| `ETag` | Validator of the current representation |
| `Cache-Control` | Rules for caching/reusing the response |
| `Date` | Response generation time, assisting cache age calculation |
| `Expires` | Freshness expiration time when using this mechanism |
| `Vary` | Specifies request headers affecting representation selection |
| `Content-Location` | Location info of the representation when present |

**Do not send a representation body with 304.** `Content-Length` in 304, if sent, is subject to specific HTTP constraints regarding the length of the hypothetical content in the corresponding 200 response; it **does not mean such a body accompanies 304**. To avoid confusion in basic examples, `Content-Length` may be omitted from 304.

### 4.5. `Cache-Control: no-cache` is not `no-store`

Two directives often misunderstood:

- **`no-cache`** does not forbid storage. It requires caches **not to use a stored copy to satisfy a subsequent request without successful revalidation** with the origin.
- **`no-store`** instructs caches **not to store the response** per the directive's rules. A client without a permitted stored body will not gain the usual benefit of receiving 304 and reading the body from cache.

For personal data, evaluate `private`, `no-store`, and applicable authorization policies. `public` in the catalog example is only appropriate if the data can genuinely be shared and cached publicly.

## 5. Code 206 Partial Content: server returns the exact requested slice

**206 Partial Content** occurs when the server successfully fulfills a GET **range request**. Consider a 26-byte file whose ASCII content is:

~~~text
ABCDEFGHIJKLMNOPQRSTUVWXYZ
~~~

The client wants bytes from position 10 to position 19 (0-indexed) instead of downloading all 26 bytes:

~~~http
GET /v1/files/file-01/content HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Range: bytes=10-19
Accept-Encoding: identity
~~~

If the server supports byte ranges and conditions are met, it responds:

~~~http
HTTP/1.1 206 Partial Content
Content-Type: text/plain
Content-Range: bytes 10-19/26
Content-Length: 10
Accept-Ranges: bytes
ETag: "file-01-v7"

KLMNOPQRST
~~~

Explanation:

- `Range: bytes=10-19` requests **bytes 10 through 19, inclusive**.
- `Content-Range: bytes 10-19/26` declares the actual span within the representation: start 10, end 19, total length 26 bytes.
- `Content-Length: 10` is the byte count of the **body transmitted in this response**, not the total file size.
- Body `KLMNOPQRST` is exactly 10 ASCII characters, corresponding to 10 bytes.
- `Accept-Ranges: bytes` advertises that the server can support the `bytes` range unit; this header is not strictly mandatory on every range-supporting response.
- `ETag` identifies the representation version; critical when downloading multiple chunks for reassembly.

**206 does not mean the server returns only “some fields” in JSON.** HTTP byte ranges refer to byte offsets of the representation, unaware of SQL query structure, JSON fields, or order business logic.

### 5.1. Common Range syntax

For a 26-byte representation:

| Request header | Meaning | Requested slice |
| --- | --- | --- |
| `Range: bytes=0-9` | First 10 bytes | `ABCDEFGHIJ` |
| `Range: bytes=10-19` | Bytes 10 through 19 | `KLMNOPQRST` |
| `Range: bytes=20-` | From byte 20 to the end | `UVWXYZ` |
| `Range: bytes=-5` | Last 5 bytes | `VWXYZ` |
| `Range: bytes=0-3,10-13` | Two separate ranges | `ABCD` and `KLMN` |

This is HTTP **byte ranges** syntax. `bytes=0-9` contains 10 bytes because the end offset **is inclusive**. In `bytes=-5`, the minus sign denotes a **suffix range**, not a negative file offset.

### 5.2. A Range request does not guarantee receiving 206

A server may **ignore Range** and return **200 OK with the full representation**, for example if it does not support ranges or decides not to honor the range request. Therefore, a client must never send `Range` and blindly assume every response body is a chunk to append.

Cases to distinguish:

~~~text
GET without Range                  -> typically 200 + full body
GET valid Range honored            -> 206 + Content-Range + partial body
GET Range ignored                  -> 200 + full body
GET Range unsatisfiable            -> potentially 416 per HTTP semantics
GET conditional cache match        -> potentially 304 before evaluating Range
~~~

In client design, the status **determines how data is written**. Appending a 200 body onto an already-saved chunk corrupts the file with duplicated content. Append or write to verified offsets only when receiving a valid 206.

### 5.3. Accept-Ranges is a capability hint, not a requirement

A full-file response may include:

~~~http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 26
Accept-Ranges: bytes
ETag: "file-01-v7"

ABCDEFGHIJKLMNOPQRSTUVWXYZ
~~~

`Accept-Ranges: bytes` indicates the server supports byte ranges for the resource. `Accept-Ranges: none` may indicate the server does not support ranges; a server **does not have to send `Accept-Ranges`** in order to process `Range`. The client must still check the **actual outcome** of the request.

## 6. Content-Range: reading the right slice and size

Common structure:

~~~text
Content-Range: bytes <first>-<last>/<complete-length>
~~~

With `Content-Range: bytes 1000-1999/5000`:

- The body segment represents bytes **1000 through 1999**, i.e. **1000 bytes**.
- The full representation is **5000 bytes** long.
- If all other segments are assembled from the **same version** at the **right offsets**, the client can reconstruct the full representation.
- `Content-Length` (if present) describes the **length of the response body transferred**, whereas `complete-length` describes the total representation length.

### 6.1. 416 Range Not Satisfiable

If a file is only 26 bytes long and the client requests starting at byte 100, there are no bytes to send:

~~~http
GET /v1/files/file-01/content HTTP/1.1
Range: bytes=100-
~~~

An appropriate response is:

~~~http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */26
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/range-not-satisfiable",
  "title": "Requested range not satisfiable",
  "status": 416,
  "detail": "The requested byte range is outside the current representation."
}
~~~

`Content-Range: bytes */26` reports the **current length** of 26, rather than a transferred `start-end` span. 416 can happen when a client saved a stale offset, the content changed, or the request cannot be satisfied. The client should verify metadata and file state rather than infinitely retrying the same invalid `Range`.

Note that a 416 response may or may not contain an error body; clients should not assume every server returns the same JSON error structure.

### 6.2. Multiple ranges and multipart/byteranges

HTTP allows a single request to ask for multiple ranges:

~~~http
GET /v1/files/file-01/content HTTP/1.1
Range: bytes=0-3,10-13
~~~

The server may return **206 with a multipart/byteranges body**:

~~~http
HTTP/1.1 206 Partial Content
Content-Type: multipart/byteranges; boundary=RANGE_DEMO

--RANGE_DEMO
Content-Type: text/plain
Content-Range: bytes 0-3/26

ABCD
--RANGE_DEMO
Content-Type: text/plain
Content-Range: bytes 10-13/26

KLMN
--RANGE_DEMO--
~~~

Each part has its own `Content-Range` and must be parsed according to multipart rules. The example only illustrates a readable structure; on the wire, boundaries and parts use MIME/HTTP line formatting.

The server **is not required to return each range exactly as listed by the client**. It may coalesce ranges, reject abusive multi-range requests, or choose to return a full 200 when appropriate. Simple download clients usually request **one range at a time**, reducing multipart parsing complexity.

## 7. 206 and resumable downloads: If-Range prevents mixing two versions

This is a high-risk scenario. Suppose a client downloads the first 10 bytes `ABCDEFGHIJ` from a representation with ETag `"file-01-v7"`. During a disconnect, the server updates the file to a new version. If the client resumes from byte 10 of the **new version** and appends it to the old 10 bytes, the file can become silently corrupted.

HTTP provides **`If-Range`** to express: “Return the range only if the representation still matches the validator I have; otherwise, return the entire representation.”

~~~http
GET /v1/files/file-01/content HTTP/1.1
Range: bytes=10-
If-Range: "file-01-v7"
Accept-Encoding: identity
~~~

**When the validator matches and ranges are supported:**

~~~http
HTTP/1.1 206 Partial Content
Content-Type: text/plain
Content-Range: bytes 10-25/26
Content-Length: 16
ETag: "file-01-v7"

KLMNOPQRSTUVWXYZ
~~~

The client appends or writes the 16-byte segment after the first 10 bytes of the **exact same version**; the complete file is `ABCDEFGHIJKLMNOPQRSTUVWXYZ`.

**When the validator does not match:** the server ignores `Range` and returns **200 OK with the current full representation**, instead of returning a slice from the new version for the client to mis-assemble.

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
ETag: "file-01-v8"
Content-Length: 26

ABCDEFGHIJKLMNOPQRSTUVWXYZ
~~~

The illustrative 200 body uses the same letters for simplicity, but the ETag changed; in practice the new content may differ. **The client must replace the old copy with the full body**, never appending to partial stale data.

### 7.1. Why does If-Range need a strong ETag?

`If-Range` may use an entity tag or an HTTP-date per HTTP semantics. When using an entity tag, the client **must not send a weak entity tag** like `W/"file-01-v7"` in `If-Range`, because byte reassembly requires exact representation matching. Use the strong ETag provided by the server; use HTTP-date only when it is a valid validator under HTTP rules.

Comparison:

| Header | Purpose | Behavior on mismatch |
| --- | --- | --- |
| `If-None-Match` on GET | “I have this representation; if it still matches, skip sending the body” | Typically returns 200 with the new body |
| `If-Match` on write operations | “Write only if the version I know is still current” | Typically returns 412 |
| `If-Range` with `Range` | “Return the slice only if content hasn't changed; if changed, return all” | Typically returns 200 with full content |

You cannot substitute `If-None-Match` for `If-Range` and expect identical resume behavior. They evaluate **different conditions**.

### 7.2. Safe resumable download client algorithm

A conceptual flow:

~~~text
1. Initial download:
   - Receive 200 and save bytes successfully.
   - Persist URI, bytes received, strong ETag if present.

2. Upon interruption:
   - If a suitable strong ETag exists, send Range: bytes=<offset>-
     with If-Range: "<etag>".
   - If no reliable validator is available, consider restarting full download
     instead of blindly splicing two versions.

3. Handle response:
   - 206: verify Content-Range starts at exact offset and
          total length/validator match before appending.
   - 200: discard temp chunk or reset file; write full body.
   - 416: inspect offset/size and version state.
   - 401/403: resolve authorization; do not treat as file data.
   - 429/503: follow bounded retry/backoff policy.

4. Upon completion:
   - Verify total byte count and check checksum/digest if
     the contract provides an integrity check mechanism.
~~~

The client should not check only `Content-Length` and assume the bytes are at the right position. With 206, **`Content-Range` is essential metadata** for interpreting the received segment.

## 8. 304 and 206 when combined with conditions in one request

HTTP defines evaluation precedence between **conditional requests** and **range requests**. Conceptually: the server evaluates the request's preconditions first; it considers Range only if conditions allow proceeding as a normal GET.

Example:

~~~http
GET /v1/files/file-01/content HTTP/1.1
If-None-Match: "file-01-v7"
Range: bytes=10-19
~~~

If `If-None-Match` matches the current representation and the GET condition yields **304**, the server does not send a 206 byte range merely because the client also attached `Range`. The client must use its corresponding stored body and not look for `Content-Range` in 304.

If the resource changed so `If-None-Match` does not match, processing continues; `Range` may then be evaluated depending on the server. However, if the client intended to **resume the old version**, this is usually **not the safest approach**, as it risks receiving a slice of the new representation. A resume contract should use `If-Range` with a strong validator whenever possible.

### 8.1. Client decision diagram

~~~mermaid
flowchart TD
    A["GET request"] --> B{"Have cache validator?"}
    B -->|"Yes, need validation"| C["If-None-Match or If-Modified-Since"]
    C --> D{"Response?"}
    D -->|"304"| E["Use stored cache body, update metadata"]
    D -->|"200"| F["Store new body and validator"]
    B -->|"No, need byte range"| G["Range; If-Range if resuming"]
    G --> H{"Response?"}
    H -->|"206"| I["Check Content-Range, assemble exact bytes"]
    H -->|"200"| J["Use full body, do not append"]
    H -->|"416"| K["Re-read size/version"]
~~~

The diagram highlights two different goals: **validating a cached copy** versus **fetching a partial representation**. In real systems, a request can carry multiple conditions; strictly follow HTTP semantics and the behavior of the client's HTTP library.

## 9. Metadata must match the representation and content coding

Directly relevant metadata:

| Header | Used with | Meaning to understand |
| --- | --- | --- |
| `ETag` | 200, 206, 304 when applicable | Validator for the selected representation |
| `Last-Modified` | 200; validation conditions | Modification timestamp advertised by server |
| `Cache-Control` | 200/304 and cacheable responses | Rules for storing and reusing |
| `Vary` | Responses with multiple variants | Request headers affecting representation selection |
| `Range` | GET requests | Unit and span of data requested by client |
| `Content-Range` | Usually 206 or appropriate 416 | Segment offset/total length or current size |
| `Accept-Ranges` | Responses | Signal that server supports range units |
| `Content-Length` | Responses when appropriate | Transferred content length, not necessarily full resource length |
| `Content-Encoding` | Responses | Content coding of the representation |
| `Content-Type` | Responses with body | Media type of the content |

### 9.1. Vary: cache must select the right variant

If an API returns different content based on `Accept-Language`, `Accept-Encoding`, or other request headers influencing representation selection, the response can use `Vary` so caches do not mix up variants.

Example:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Vary: Accept-Encoding
ETag: "file-plain-v7"
~~~

A cache must inspect `Vary` per HTTP rules and not blindly serve the same stored entry to a request selecting a different representation. For per-user or per-tenant data, `Cache-Control` and access-control policies must also apply; `Vary` is no substitute for a security policy.

### 9.2. Range and compression: which representation do bytes belong to?

A common implementation bug is computing offsets against the **uncompressed original file**, while the server returns a representation with `Content-Encoding: gzip`. In HTTP, **byte ranges apply to the bytes of the selected representation**, including any applied content coding, not automatically to the decoded source document bytes.

Therefore:

- If the client computes offsets on uncompressed content, it needs an **explicit contract and representation selection**, e.g. requesting `Accept-Encoding: identity` and verifying the actual response.
- Server and client must agree on how `ETag` is interpreted per representation.
- Never splice bytes from a differently compressed representation with bytes downloaded from an uncompressed representation.
- CDNs/proxies may transform or choose content codings; inspect `Content-Encoding`, `Vary`, validator, and `Content-Range` rather than assuming all byte offsets are identical.

`Accept-Encoding: identity` is a representation preference request, **not an unconditional guarantee** that the server will return the uncompressed form the client wants. The client must verify the actual response.

## 10. Caching and 206: partial responses may be cached, never mistaken for full

A cache may store partial responses per applicable HTTP rules. However, **a 206 body is not a full representation**, and a client must not treat it as a 200 simply because it can parse a few bytes.

When storing multiple segments to combine:

1. Verify **the same target URI, selected representation, and matching version**.
2. Use a strong validator or properly designed equivalence check.
3. Verify **ranges have no gaps, no mismatched overlaps, and sit at exact offsets**.
4. Treat the dataset as complete only after all bytes are received and an appropriate integrity check passes.
5. Never reuse cache entries from another tenant, another token, or another `Vary` variant unless authorized.

In HTTP caching, rules for combining incomplete/partial responses are governed by validators and storage conditions; a conforming HTTP/cache library should handle those details. Application clients should assemble bytes manually only when truly necessary and all conditions are understood.

## 11. When to choose 304, 206, or API pagination

| Problem | Usually appropriate solution | Why |
| --- | --- | --- |
| Product catalog rarely changes, read often | Initial 200 + ETag, then 304 on revalidation | Avoids re-transmitting identical bodies |
| Personal profile cacheable only on user side | Controlled private cache or no storage, per security needs | Protects sensitive data |
| Interrupted 300 MB PDF download | Range + 206 + If-Range | Can resume from received bytes if file unchanged |
| Byte-stream media playback | Range/206 if server and client support it | Fetches segments for seeking or streaming |
| Fetch next 20 orders in a list | Cursor/page pagination per contract | Selecting **business items**, not byte spans |
| Need only a few JSON fields | Query/filter/field selection if supported by API | Byte ranges know nothing of JSON field boundaries |
| Prevent overwriting updates from stale version | `If-Match` + 412 on mismatch | This is a write precondition, not 304 |
| Verify downloaded customer file is still valid | ETag/Last-Modified, checksum/digest if needed | Validates data and integrity, not just status |

### 11.1. Why 206 does not replace JSON pagination

Suppose an API returns a list of 10,000 orders in JSON. Slicing `Range: bytes=0-999` returns **the first 1000 bytes of the JSON string**, usually cutting mid-object or mid-string and **producing invalid JSON**. A client cannot treat that as “page 1 with 20 orders”.

Pagination requires dedicated rules: `limit`, `cursor`, stable ordering, filters, permissions, and handling changes during iteration. The normal response status for JSON pages remains 200. Some APIs define custom-unit range conventions, but those are separate contracts and must not be inferred from `bytes`.

### 11.2. When not to optimize with 304 or 206

- The representation is tiny and changes so frequently that conditional checks yield negligible savings.
- Sensitive data prohibits storage, making standard caching flows unsuitable.
- The backend cannot efficiently perform random access or must decompress/compute the entire payload before serving a range.
- Bytes change frequently without a validator reliable enough to splice multiple downloads.
- The complexity of managing chunks, verification, and mismatch handling outweighs bandwidth savings.

**A status code alone does not create performance**; benefits materialize only when the contract, data, and implementation align.

## 12. Security, reliability, and operational limits

### 12.1. Security with private content

A downloadable file URL may belong to a single tenant. Even when returning 206, the server must enforce **authentication and authorization** just as for 200. Ensure:

- Sensitive byte slices are never returned to unauthorized callers.
- Shared caches do not store personal content when prohibited by policy.
- ETag, `Last-Modified`, and metadata do not leak unauthorized content or history.
- Permission revocations are not bypassed simply because a client holds a cached copy or sends a conditional request.
- URLs containing temporary access tokens are not logged or inadvertently shared.

### 12.2. Preventing Range abuse

Clients could request many tiny slices, overlapping ranges, or huge ranges causing CPU/memory/network overhead. Servers should consider:

- Limiting the number of ranges per request or rejecting/coalescing abusive cases.
- Bounding request size/length and processing time.
- Rate limiting per client/tenant when needed.
- Monitoring 416 errors, 206 frequency, and anomalous access patterns.
- Preventing `multipart/byteranges` from causing memory amplification or excessive resource consumption.

### 12.3. Retries and resuming

After a timeout, a client cannot conclude the server sent zero bytes or that the file did not change. Persist the **actual number of bytes successfully written**, validator, and version verification method—not merely the expected offset.

When receiving 429 or 503, follow the published retry policy with time limits, exponential backoff, and jitter. These statuses **do not contain file data bodies**, so never append them to a file being downloaded.

### 12.4. Observability and compatibility

Useful metrics include cache hit rate, 304 validation ratio, bandwidth saved, 206/416 counts, validator mismatches, and successful resumes. `requestId` or trace context helps investigate failures across client, CDN, gateway, and origin.

When migrating an API from **no Range support** to Range support, or changing ETag algorithms, compression, cache policy, or access control, verify how existing clients holding older copies handle 200/206/304 and file assembly. This is part of the **compatibility and operations contract**, not merely an internal optimization.

## 13. End-to-end scenario: syncing catalog and downloading reports

Suppose system A calls system B's API for two purposes: fetching a product catalog multiple times a day and downloading an end-of-day report file.

### 13.1. Syncing the catalog with 304

**Proposed contract:**

- `GET /v1/catalog` returns JSON and `ETag`.
- Response carries appropriate `Cache-Control`; includes `Vary` if the representation varies by request headers.
- When the client holds a cached body and validator, it sends `If-None-Match` to revalidate.
- **304**: reuse old body, update metadata.
- **200**: replace with new body and new ETag.
- **401/403**: resolve authentication and authorization; never use 304 in place of permission checks.

~~~text
GET /catalog
    |
    +-- 200 + ETag "catalog-v42" -> save body
    |
GET /catalog + If-None-Match "catalog-v42"
    |
    +-- 304 -> reuse v42 body
    |
    +-- 200 + ETag "catalog-v43" -> replace body with v43
~~~

### 13.2. Resuming an interrupted report download with 206

**Proposed contract:**

- `GET /v1/reports/report-2026-11/content` returns a binary file, a strong ETag, and may support byte ranges.
- The client successfully downloads 8,000,000 bytes before losing connectivity.
- The client sends `Range: bytes=8000000-` and `If-Range` with the previous download's ETag.
- **206**: verify `Content-Range` starts at 8,000,000 and validator matches, then resume writing.
- **200**: server returns full body (e.g., file changed); client replaces temporary file and restarts from scratch.
- **416**: inspect offset, current length, and data consistency.
- **401/403/429/503**: handle per auth or recovery policy; never append error responses to the file.

~~~http
GET /v1/reports/report-2026-11/content HTTP/1.1
Authorization: Bearer <access-token>
Range: bytes=8000000-
If-Range: "report-2026-11-v5"
Accept-Encoding: identity
~~~

**What cannot be assumed automatically:** whether system B supports Range, whether its ETag is strong, how long the file is retained, whether it mutates mid-download, and whether file permissions change across user sessions or tenants. All of these must be confirmed before committing to a resume mechanism.

### 13.3. Integration acceptance criteria

| Test | Expected outcome |
| --- | --- |
| Initial catalog GET | 200, valid body, validator/cache metadata per contract |
| GET with matching `If-None-Match` | 304, **no body**, valid metadata |
| GET with stale validator | 200, new body and new validator |
| GET with `Range: bytes=10-19` | 206 with `Content-Range` and corresponding 10 bytes, if supported |
| Range request ignored | Full 200; client does not append |
| Range beyond length | 416 and appropriate size metadata when supported |
| `If-Range` matches | 206 with slice from the same representation |
| `If-Range` mismatches | 200 with full representation |
| Request with matching `If-None-Match` and Range | 304 per conditional handling, no partial 206 body |
| File with different content coding or changed permissions | No corrupted byte splicing, no data leakage |
| Mid-download disconnect | Accurate resume or safe re-download, integrity verified |

This is an illustrative scenario. Specific numbers, ETags, URIs, and policies take effect only when agreed upon by both integrating parties.

## 14. Common design mistakes and misconceptions

| Misconception/mistake | Why it is wrong | How to handle it |
| --- | --- | --- |
| “304 is success with empty JSON.” | 304 has no body and relies on a stored representation | Use cached body, update metadata |
| “304 is a redirect.” | It provides no new target URL to navigate to | Understand it as cache validation |
| “Sending `If-None-Match` guarantees 304.” | Server may return 200 if validator mismatches or conditions dictate | Handle both 200 and 304 |
| “`no-cache` forbids caching.” | The directive requires revalidation before reuse | Distinguish `no-cache` from `no-store` |
| “ETag is a computable version number.” | ETag is an opaque validator | Keep exact value for comparison |
| “`Content-Length` in 206 is total file size.” | It describes the partial response body | Use `Content-Range` for total size |
| “Range byte indexing starts at 1.” | Byte ranges are 0-based | `bytes=0-9` is 10 bytes |
| “Sending Range always returns 206.” | Server may ignore it and return full 200 | Check status before appending |
| “206 is JSON list pagination.” | Byte ranges ignore business object boundaries | Use cursor/page/filter |
| “Resuming doesn't need to check if file changed.” | Risks splicing two different versions | Use strong ETag and `If-Range` |
| “Weak ETag works in If-Range.” | Does not meet strong matching needed for byte splicing | Use an appropriate strong validator |
| “304 and 206 can share one body-parsing branch.” | 304 has no body; 206 has a partial body | Branch explicitly by status |
| “Range over CDN is always original file bytes.” | Content coding and selected representation may differ | Check `Content-Encoding`, `Vary`, validator |
| “Caching and ranges are unrelated to security.” | Risks leaking content via cache or data slices | Enforce permissions and policy on every read |

## 15. Self-check questions

**Question 1.** A client cached a 200 response for `GET /catalog` with ETag `"cat-v1"`. Next time, the client sends `If-None-Match: "cat-v1"` and the server returns 304. Where does the client get the catalog?

**Answer:** From the **body of the corresponding cached 200 copy**. The 304 response carries only appropriate metadata, no new JSON body.

**Question 2.** A file is 1000 bytes long. How many bytes does `Range: bytes=100-199` request, and what must a 206 response for this single range declare?

**Answer:** **100 bytes**, because both positions 100 and 199 are inclusive. A single-range 206 response needs `Content-Range: bytes 100-199/1000`, the matching slice body, and appropriate metadata.

**Question 3.** A client sends `Range: bytes=500-` but receives 200 with the entire file. Should it append the body to the already-saved 500 bytes?

**Answer:** **No.** This is the full representation body; it must be handled as a complete copy, never appended—appending would corrupt the file.

**Question 4.** A client resuming a file with ETag `"f-v1"` sends `Range` with `If-Range`. The server now has ETag `"f-v2"`. What is the expected behavior?

**Answer:** The server ignores the range and returns **200 with the entire current representation** because the `If-Range` condition did not match. The client downloads the new copy.

**Question 5.** An API uses `Range: bytes=0-999` to try to fetch the first 20 orders from a JSON list. Why is this wrong?

**Answer:** That is a **byte range**, not a data page. The body may split right through a JSON object; an API-designed pagination mechanism must be used.

**Question 6.** A GET request has both a matching `If-None-Match` and `Range`. Which mechanism should the server evaluate first?

**Answer:** Evaluate the **conditional request** first. If GET leads to 304, do not return a 206 partial body.

**Question 7.** Does `Cache-Control: private, no-cache` mean the response cannot be stored on the client?

**Answer:** No. `private` restricts it to private caches; `no-cache` requires revalidation before reuse. To forbid storage, consider `no-store` and applicable policy.

## 16. 304/206 contract and client design checklist

- [ ] Client knows **when a body may be stored**, per `Cache-Control` policy and data permissions.
- [ ] API returns a validator such as `ETag` or `Last-Modified` matching the selected representation.
- [ ] Client uses `If-None-Match`/`If-Modified-Since` on appropriate methods and understands precedence.
- [ ] **304 is never parsed as a JSON body**; metadata updates the stored cache entry.
- [ ] When no cached body remains, the client can fetch a **full 200**.
- [ ] API advertises **byte range** support only when genuinely handled; client does not rely solely on `Accept-Ranges`.
- [ ] Client verifies **206, `Content-Range`, offset, length, and validator** before writing a slice.
- [ ] Client distinguishes **full 200** from **partial 206** even when the request carried `Range`.
- [ ] For resuming, **`If-Range` with a strong validator** is used when available; on mismatch, two versions are never mixed.
- [ ] Client handles **416** by re-reading resource size and state.
- [ ] **`Content-Encoding`, `Vary`**, and representation variants are accounted for when using ranges/caching.
- [ ] All private content enforces proper authentication/authorization and never leaks across shared caches.
- [ ] Range counts, request sizes, retries, and backoff are bounded to prevent abuse.
- [ ] Tests cover 200/206/304/416, timeouts, validator changes, permission changes, cache misses, and compressed content.
- [ ] Changes to ETag rules, caching, ranges, or media types are treated as **integration contract changes**.

## 17. Takeaway

**304 Not Modified** is a **bodyless** response to a conditional GET/HEAD request when the stored representation remains valid; the client reuses the old body and updates cache metadata. **206 Partial Content** is a response to a satisfied Range GET request, carrying **one or more content slices** along with positional metadata such as `Content-Range`.

Both mechanisms save bandwidth, yet solve **two distinct problems**. Using them correctly in integration requires considering **validators, cache policy, range offsets, resource versions, content coding, access control, timeouts, retries, and compatibility**. That is why HTTP codes and metadata must always be designed as **part of the API contract**, not merely numbers returned by the server.

**Reference standards:** RFC 9110 (*HTTP Semantics*: conditional requests, range requests, codes 206/304/416); RFC 9111 (*HTTP Caching*); RFC 9457 (*Problem Details for HTTP APIs*). Endpoints, ETags, data, and policies in this lesson are study examples, not default guarantees of every API.