# 206 Partial Content and Responses to Partial Data Requests

When accessing a large file, a client does not necessarily have to download the entire payload from scratch. A video player may need a few megabytes at a specific offset; a download manager may want to resume from already downloaded bytes; a PDF viewer may read only certain slices of a document. HTTP supports those scenarios through **range requests**: the client requests one or more **byte ranges** of a resource representation, and the server can fulfill the request with **`206 Partial Content`**.

Within the **Status Codes** chapter of the HTTP request–response module, `206` should be understood as part of the **entire message**: the URL identifies the resource, the method is normally `GET`, the `Range` header specifies the slice to fetch, the status code reports whether the server is returning partial content, `Content-Range` describes the actual slice, the body carries the data, and cache/validator headers help prevent concatenating mismatched versions. This mechanism is semantically consistent across HTTP/1.1, HTTP/2, and HTTP/3.

> **Core point:** `206 Partial Content` means the server is delivering **part of the selected representation**, typically in response to `Range` on `GET`. It does **not** mean a server error occurred, is not `202 Accepted` (unfinished job), and does not mean the network connection broke mid-transfer.

## 1. Why Fetch Only Part of the Data?

Imagine a 100 MiB video file. A user has watched near the end and seeks back to a middle segment. If the application always requested the entire file with a plain `GET`, repeatedly downloading unnecessary bytes would waste bandwidth and slow down playback. When a server supports byte ranges, the client can request just the needed segment:

```http
GET /media/intro.mp4 HTTP/1.1
Host: static.example.test
Range: bytes=1048576-2097151

```

`Range: bytes=1048576-2097151` asks for bytes from offset **1,048,576 through 2,097,151, inclusive**. If the server satisfies this slice, the status is typically `206` and the body carries only those 1,048,576 bytes of the selected representation.

Practical use cases:

| Scenario | Why Use Range Requests? | What to Watch Out For |
|---|---|---|
| **Resuming downloads** | Fetch only the missing portion after a connection drop | Must confirm the file version has not changed |
| **Seeking audio/video** | Retrieve data at the position the player needs | Byte offsets do not map directly to playback seconds |
| **Reading PDFs or large binaries** | Read only required structures/chunks | Must know how to locate offsets within the file format |
| **Chunked reading** | Bound bytes downloaded and memory used per batch | If reassembling, verify total length and consistency |
| **Segmented caching** | Caches can store and combine compatible parts | Only combine when HTTP caching rules and validators are satisfied |

Not every JSON API or resource needs byte-range support. `Range` operates at the HTTP representation layer; business pagination like `?page=2&size=20` or fetching objects by ID are **different** mechanisms.

## 2. `Range` Syntax: Zero-Based Byte Indexing

The standard and widely used range unit in HTTP is **`bytes`**. Byte offsets start at **0**, and the end offset (when given) is **inclusive**. Suppose a resource is an ASCII file of exactly 26 bytes:

```text
Content: abcdefghijklmnopqrstuvwxyz
Offset:  0123456789...             ...25
Total: 26 bytes; valid indices: 0 to 25
```

| Request Header | Requested Data | Explanation |
|---|---|---|
| `Range: bytes=0-4` | `abcde` | First 5 bytes, offsets 0 through 4 |
| `Range: bytes=5-9` | `fghij` | Next 5 bytes |
| `Range: bytes=10-` | `klmnopqrstuvwxyz` | From byte 10 to the end |
| `Range: bytes=-5` | `vwxyz` | **Last 5 bytes**, not "offset -5" |
| `Range: bytes=0-0` | `a` | First single byte |
| `Range: bytes=0-4,10-13` | `abcde` and `klmn` | Requests **two ranges** |

### Syntax Forms to Remember

```http
Range: bytes=0-499
Range: bytes=500-
Range: bytes=-500
Range: bytes=0-99,900-999
```

These forms correspond to:

1. **`first-last`:** Starts at `first`, ends at `last`, **inclusive of `last`**. When valid and within the representation, the byte count is `last - first + 1`.
2. **`first-`:** From byte `first` through the end of the representation.
3. **`-suffixLength`:** Fetches the **last `suffixLength` bytes**. If the requested suffix exceeds the representation size, the entire representation can be served.
4. **Multiple ranges:** Comma-separated. The server may deliver multiple parts inside a `multipart/byteranges` body or combine/process ranges according to HTTP rules.

**The unit is bytes, not Unicode characters.** With UTF-8 text, a single character can span multiple bytes; slicing midway through a multi-byte character produces data that cannot be decoded independently. When building resume features, operate on **representation bytes**, not JavaScript string lengths instead of byte offsets.

## 3. A `206` Response for a Single Range

Suppose the server stores `/files/alphabet.txt` containing the ASCII string `abcdefghijklmnopqrstuvwxyz`, totaling **26 bytes**. The client requests the first 5 bytes:

```http
GET /files/alphabet.txt HTTP/1.1
Host: static.example.test
Range: bytes=0-4
Accept-Encoding: identity

```

The server responds:

```http
HTTP/1.1 206 Partial Content
Content-Type: text/plain; charset=utf-8
Content-Range: bytes 0-4/26
Content-Length: 5
Accept-Ranges: bytes
ETag: "alphabet-v1"

abcde
```

Field-by-field explanation:

| Component | Meaning |
|---|---|
| **`206 Partial Content`** | Server is sending **part** of the representation as requested |
| **`Content-Range: bytes 0-4/26`** | Body carries bytes **0 through 4** out of a **26-byte** representation |
| **`Content-Length: 5`** | Byte count of **this response body** (if present), not the total file size |
| **`Content-Type: text/plain`** | Media type of the representation sent |
| **`Accept-Ranges: bytes`** | Server advertises support for byte ranges on the resource |
| **`ETag: "alphabet-v1"`** | Validator helping the client identify the representation version |
| **`abcde`** | Exactly the 5 requested bytes of data |

If the client already has the rest and needs to assemble the file, it must write `abcde` at offsets `0..4` in the output file. **Do not infer total file size from `Content-Length` on a `206`**; total size appears after the `/` in `Content-Range` when the complete length is known.

### Reading `Content-Range`

The basic syntax for a byte range is:

```text
Content-Range: bytes <first>-<last>/<complete-length>
```

Example:

```http
Content-Range: bytes 500-999/2000
```

This states: the response carries **500 bytes** from offset `500` through `999` of a **2,000-byte** representation. The `/` separates the **delivered slice** from the **complete length**; `Content-Range` does not use the request's `Range: bytes=...` syntax.

When the complete length is unknown in permitted cases, the length portion may be `*`, e.g., `Content-Range: bytes 0-99/*`; the client must not assume the total length is `100`. In a valid byte-range response, the first offset must not exceed the last offset, and the last offset must be less than the complete length if known.

### Byte Offset Illustration

```text
Full representation (26 bytes):
abcdefghij klmnopqrst uvwxyz
0123456789 0123456789 012345

Range: bytes=10-14
                  ↓
                   klmno

Response:
206 Partial Content
Content-Range: bytes 10-14/26
Body: klmno
```

Offsets in the original start at 0, so byte `10` is the character `k`. Explicitly tracking zero-based indices prevents *off-by-one* bugs when slicing files and assembling downloaded chunks.

## 4. What If the Server Does Not Send `206`?

Sending `Range` **does not force the server to always return `206`**. Clients must handle full responses and range errors as well.

| Status | When Does It Occur? | What Should the Client Do? |
|---|---|---|
| **`206 Partial Content`** | Server satisfies one or more ranges | Read `Content-Range` or multipart structure and place bytes at proper offsets |
| **`200 OK`** | Server does not support or **ignores `Range`**; may also return full body if `If-Range` fails | Treat as the **full representation**, do not blindly append to prior chunks |
| **`416 Range Not Satisfiable`** | No requested range overlaps the representation, or server rejects an abusive range set | Read `Content-Range: bytes */N` if present; recalculate ranges |
| **`304 Not Modified`** | Applicable conditional `GET` evaluated before processing `Range` | Reuse the matching cached entry; do not expect a new range body |
| **`404`, `403`, `5xx`, etc.** | Another error occurred accessing the resource | Handle per that error code; do not treat as a data slice |

In HTTP, `Range` only modifies the semantics of `GET`; servers **must ignore `Range` on other methods**. With `HEAD`, the client requests metadata only, so do not expect `206` to deliver a body.

### Server Returns `200 OK` When Receiving `Range`

```http
GET /files/alphabet.txt HTTP/1.1
Host: static.example.test
Range: bytes=0-4

```

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 26

abcdefghijklmnopqrstuvwxyz
```

This is a **valid** outcome when the server chooses not to serve ranges. The client must treat the body as the **entire representation**, not just the first 5 bytes, even though the request included `Range`.

The `Accept-Ranges: bytes` header indicates that the server supports byte ranges, yet it **is not a guarantee that every range request will yield `206`**. A server can omit this header and still support ranges; `Accept-Ranges: none` indicates that the server does not support ranges for that resource. Clients can send `Range` even if they have not seen `Accept-Ranges` beforehand.

## 5. `416 Range Not Satisfiable`: Unsatisfiable Ranges

For a 26-byte file, the last byte has index `25`. If a client requests byte `26` onward:

```http
GET /files/alphabet.txt HTTP/1.1
Host: static.example.test
Range: bytes=26-

```

The server can reply:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */26
Content-Length: 0

```

In `416`, `Content-Range: bytes */26` **is not a returned slice**. The `*` before `/` indicates that no byte range is being sent; `26` is the **complete length of the representation**. Clients can use this information to detect that already downloaded bytes might already cover the file or that the file changed size, though they must verify validators before trusting stale data.

`416` can also occur when an overly complex, fragmented, or overlapping range set is rejected by the server to protect resources. That differs from a simple valid `GET` requesting offsets past EOF. Do not write client logic assuming `416` always has a single cause.

## 6. Multiple Ranges in One Request: `multipart/byteranges`

A client can request multiple slices of the same representation:

```http
GET /files/alphabet.txt HTTP/1.1
Host: static.example.test
Range: bytes=0-3,10-13

```

If the server returns **two separate slices**, the body is typically packaged as `multipart/byteranges`. The illustrative example below contains **two parts**, each carrying its own `Content-Range`:

```http
HTTP/1.1 206 Partial Content
Content-Type: multipart/byteranges; boundary=part_001
Accept-Ranges: bytes

--part_001
Content-Type: text/plain
Content-Range: bytes 0-3/26

abcd
--part_001
Content-Type: text/plain
Content-Range: bytes 10-13/26

klmn
--part_001--
```

Points to remember:

1. **Each part** has its own headers, notably `Content-Range`; parsers must handle the multipart *boundary* rather than treating the whole body as a plain text string.
2. With **multipart/byteranges**, the server **must not send `Content-Range` in the top-level response headers**; range metadata resides inside each part.
3. Servers may **coalesce** adjacent or overlapping ranges to reduce overhead, so clients should not assume they will always get the exact number and order of parts requested.
4. When returning only **a single range**, a standard `206` response puts one `Content-Range` in the top-level headers and the raw bytes directly in the body, without multipart.
5. A multipart body also contains boundary delimiters and per-part headers. Top-level `Content-Length`, if supplied, must measure the **entire multipart body** (including delimiters and part headers), not just the sum of payload bytes.

This example only illustrates structure; line endings in real `multipart` payloads follow the applicable MIME/HTTP framing rules. Large-file downloaders are often simpler to implement and control by fetching **one contiguous range per request**; use multi-range requests only when truly needed.

## 7. `If-Range`: Resuming Downloads Without Mixing Versions

A major hazard of partial downloads is **the resource changing between requests**. Suppose a client already saved the first 1 MiB of video version A; while disconnected, the server replaces the file with version B. If the client merely asks for the remaining bytes and appends them to the old portion, the resulting file can be corrupted.

`If-Range` lets the client say: **"Only send the byte range if the representation still matches the version I know; otherwise, send the entire representation."**

### Step 1 — Receive Initial Copy with Validator

```http
HTTP/1.1 200 OK
Content-Type: video/mp4
Accept-Ranges: bytes
Content-Length: 8000000
ETag: "video-v3"

[8,000,000 bytes of representation, omitted in example]
```

Suppose the client saved the first 1,000,000 bytes of that representation and needs to resume.

### Step 2 — Send `Range` Together with `If-Range`

```http
GET /media/video.mp4 HTTP/1.1
Host: static.example.test
Range: bytes=1000000-
If-Range: "video-v3"
Accept-Encoding: identity

```

**Branch A — validator still matches:** The server can send the remaining portion:

```http
HTTP/1.1 206 Partial Content
Content-Type: video/mp4
Content-Range: bytes 1000000-7999999/8000000
Content-Length: 7000000
ETag: "video-v3"

[7,000,000 remaining bytes, omitted in example]
```

The client only appends after confirming the range starts at offset `1,000,000`, the total length aligns, and the validator and representation match.

**Branch B — validator does not match:** The server ignores `Range` and sends the **full** representation:

```http
HTTP/1.1 200 OK
Content-Type: video/mp4
ETag: "video-v4"
Content-Length: 8200000

[8,200,000 bytes of the new version, omitted in example]
```

Upon receiving `200`, the client must **restart the file from byte 0** with the new version, never appending to the old part.

### Validator Rules for `If-Range`

- `If-Range` accepts a **strong ETag** or a suitable **HTTP-date**. **Do not use a weak ETag** such as `W/"video-v3"` in `If-Range`: weak validators do not guarantee byte-for-byte identity between two versions.
- For HTTP-date-based `If-Range`, the time validator must satisfy strong-validator criteria; using a strong ETag whenever available is clearer and safer.
- `If-Range` is only meaningful alongside `Range`; it **does not replace** `If-None-Match` used for cache revalidation.
- When the server determines a `GET` request must not return `200` due to other HTTP preconditions, preconditions are evaluated in their standard order before `Range` is processed.

### `If-Range` vs. `If-None-Match`

| Request Header | Question the Client Is Asking | Possible Outcomes |
|---|---|---|
| `If-None-Match: "video-v3"` | "If the representation has not changed, may I reuse my cached copy?" | `304 Not Modified` if applicable and unchanged; if changed, server can return `200` |
| `Range: bytes=1000000-` + `If-Range: "video-v3"` | "If the representation is still v3, give me the rest; otherwise, send the whole thing." | `206` if matched and range satisfied; `200` if validator did not match |

These are **two distinct flows**: `304` enables **reusing a cached representation**, while `206` enables **receiving additional bytes of the same representation**.

## 8. `Content-Encoding`, Negotiated Content, and Byte Ranges

Byte ranges are calculated over the **selected representation**. If the server applies a content coding such as `gzip`, the byte range applies to the **encoded byte sequence**, not simply to uncompressed characters or bytes. Some HTTP clients also decompress automatically before handing the body to application code, so the `arrayBuffer` length observed in code can differ from the wire-level range declared.

Example with a text file:

```http
GET /files/log.txt HTTP/1.1
Host: static.example.test
Range: bytes=0-999
Accept-Encoding: gzip

```

If the server selects a representation with `Content-Encoding: gzip`, byte offsets in `Content-Range` apply to the **compressed representation**, not offsets in the decompressed text. For convenience when testing with `curl` or clients that control this header, you can request `Accept-Encoding: identity` and compare against the uncompressed file.

**Note:** In browsers, JavaScript cannot arbitrarily set certain request headers like `Accept-Encoding` via `fetch`; the browser manages negotiation and decoding. Consequently, reassembling bytes into a complete file must account for the data **actually received by the client**, its encoding, and its validator—rather than blindly concatenating response slices by offset.

Related headers:

| Header | Role in Range Requests |
|---|---|
| `Range` (request) | Specifies desired byte ranges |
| `If-Range` (request) | Requests partial content only if the validator still matches |
| `Accept-Ranges` (response) | Advertises supported range units, typically `bytes` |
| `Content-Range` (response) | Confirms start/end bytes and representation length in single-range `206` or `416` |
| `Content-Length` (response) | Byte length of the **response body**, if supplied |
| `Content-Encoding` | Indicates representation content coding, affecting byte offset meaning |
| `ETag` / `Last-Modified` | Metadata for verifying representation version |
| `Vary` | Helps caches distinguish variants by `Accept-Encoding` or other negotiating headers |
| `Cache-Control` | Governs response storage/reuse, evaluated alongside partial response caching rules |

Content negotiation can cause the same URL to yield multiple representations. If representations vary by `Accept-Encoding`, `Accept-Language`, or `Accept`, ensure that combined ranges belong to the **exact same representation**, without mixing bytes across variants.

## 9. Caching and Integrity When Assembling Segments

A `206` response can participate in HTTP caching under caching specification rules. Caches can store individual segments and later combine them into a full representation, **provided the segments are compatible and belong to the exact same version**.

Suppose a client downloads two segments:

```text
Request 1: 206, Content-Range: bytes 0-499/1000,   ETag: "file-v7"
Request 2: 206, Content-Range: bytes 500-999/1000, ETag: "file-v7"
```

If both segments belong to the **same representation, same strong validator, same content coding**, and meet other combination rules, they can be assembled in order into 1,000 bytes. If the second carries `ETag: "file-v8"`, **do not combine them** just because the byte ranges look contiguous. A corrupted file can still have the exact expected byte length while mixing two different versions.

Practical verification steps for multi-part downloads:

1. Validate `206` and `Content-Range`; match the actual received range against the requested offsets.
2. Use a **strong validator** or API-guaranteed version identifier; ensure all segments match the same representation.
3. Check content coding, total size, and any overlapping or missing gaps.
4. Only mark "download complete" after all required bytes are present and integrity checks pass.
5. If the version changes or the server returns `200` on a resume request, discard incompatible partial fragments and reload the appropriate representation.

For sensitive content, consider private vs. shared caches: `Cache-Control: private` and `no-store` have different meanings and must align with policy. Never assume `206` is "never cacheable" or "always cacheable"; storage depends on HTTP caching rules, method, headers, and validators.

## 10. Inspecting with `curl` and Developer Tools

URLs using `example.test` are **illustrative**; replace them with real endpoints. When downloading files, `curl` can write output to disk instead of printing raw binary bytes to the terminal.

```bash
# Inspect resource headers. -I sends HEAD, without downloading a body.
curl -I https://static.example.test/files/alphabet.txt

# Request the first 5 bytes and show headers + body.
curl -i -H 'Range: bytes=0-4' \
  -H 'Accept-Encoding: identity' \
  https://static.example.test/files/alphabet.txt

# Request the last 5 bytes.
curl -i -H 'Range: bytes=-5' \
  https://static.example.test/files/alphabet.txt

# Send an out-of-bounds range to see if the server returns 416.
curl -i -H 'Range: bytes=26-' \
  https://static.example.test/files/alphabet.txt

# Download only a byte slice of a video file and save the body.
curl -D - -o video-part.bin -H 'Range: bytes=1000000-1999999' \
  https://static.example.test/media/video.mp4
```

`curl -D -` prints response headers to stdout, while `-o video-part.bin` saves the body to a file. If the endpoint returns `200`, `video-part.bin` may contain the **entire resource**, not just the requested slice. To see full connection exchange details, use `curl -v`. `curl -r 0-4 URL` is also a convenient shorthand for sending a byte range.

In the browser's **Network** tab, inspect **Request Headers → Range**, **Status → 206/200/416**, **Response Headers → Content-Range, Accept-Ranges, ETag, Content-Encoding**, transfer sizes, and timing. Some tools display **decompressed resource size** separately from **wire transfer size**; keep this distinction in mind when comparing byte offsets.

### JavaScript Example: Handling `206`, `200`, and `416`

```js
async function readFirstHundredBytes(url) {
  const response = await fetch(url, {
    method: 'GET',
    headers: { Range: 'bytes=0-99' }
  });

  if (response.status === 206) {
    const contentRange = response.headers.get('Content-Range');
    if (!contentRange) {
      throw new Error('206 missing Content-Range per byte-range contract');
    }
    const payload = await response.arrayBuffer();
    return {
      mode: 'partial',
      contentRange,
      payload
    };
  }

  if (response.status === 200) {
    // Server may ignore Range and return the full representation.
    const payload = await response.arrayBuffer();
    return { mode: 'full', payload };
  }

  if (response.status === 416) {
    const description = response.headers.get('Content-Range');
    throw new Error('Range not satisfiable: ' + (description || 'unknown size'));
  }

  throw new Error('Unexpected HTTP status: ' + response.status);
}
```

This is a **status-inspection** example, not a full parallel download manager. If `url` is cross-origin, reading `Content-Range` in JavaScript may require the server to allow it via **CORS** and `Access-Control-Expose-Headers: Content-Range`. Browsers may decompress encoded payloads before JavaScript sees the body; therefore, this snippet **does not assemble bytes by offset** or assume `payload.byteLength` always equals bytes transferred over the network.

If `fetch()` rejects due to DNS, TLS, CORS, request cancellation, or connection loss before receiving a response, the client may **receive no HTTP status code**. That is a transport or access-policy error, **not `206`**. If `206` arrives but reading the body aborts midway, the client must also verify the data before treating the chunk as complete.

## 11. Common Mistakes and How to Handle Them

| Misconception or Implementation Bug | Consequence | Fix |
|---|---|---|
| "`206` means the server only processed part of the work and is still running." | Confuses with `202 Accepted` | `206` is **partial content already returned** from a representation; `202` is unfinished job acceptance |
| "`bytes=0-499` has 499 bytes." | Wrong size and gaps/overlaps when assembling | The range contains **500 bytes** because the end offset is inclusive |
| "`Content-Length` in `206` is the total file size." | Wrong download progress calculation | Use `Content-Range` to determine complete length when known |
| "`Range` always makes the server return `206`." | Client mishandles full `200` responses | Always branch separately for `200` and `416` |
| "`206` always has a single top-level `Content-Range` header." | Parser breaks on multi-range responses | With `multipart/byteranges`, `Content-Range` sits inside **each part** |
| "Concatenating chunks by offset alone is enough." | Risk of mixing bytes from two different versions | Verify strong ETag/`If-Range`, content coding, and offsets |
| "`Range: bytes=-500` means negative byte index." | Misreading syntax | It means the **last 500 bytes** |
| "Ranges count Unicode characters in UTF-8 text." | Splits multi-byte characters mid-sequence | Ranges count **bytes of the selected representation** |
| "With `206`, I always get exactly 100 bytes after the browser decompresses." | Incorrect when content coding and decompression alter byte counts | Account for `Content-Encoding` and client decoding behavior |
| "`416` is a network error or server crash." | Debugging the wrong layer | `416` is a **valid HTTP response** about range bounds; DNS/TCP/TLS errors may have no status |
| "`206` is unrelated to caching." | Overlooks risk of stitching stale data | Use validators and partial-response caching rules |

### Server-Side Note: Protecting Resources

Requests containing **very many small, duplicate, or overlapping ranges** can consume CPU, memory, and bandwidth while the server constructs multipart bodies. Servers can impose reasonable limits, reject abusive range sets, coalesce nearby ranges, or ignore `Range` and return `200` per protocol rules. Applications must not assume any arbitrary range list will be honored verbatim.

When serving `206`, the server must compute offsets accurately over the **selected representation**, emit consistent headers, and guard byte reads so data outside authorized resources is never leaked. Supporting partial downloads **does not bypass authentication or authorization**.

## 12. Self-Check Scenarios

**Scenario 1 — Byte counting:** A file has 1,000 bytes, and the client sends `Range: bytes=500-999`. If satisfied, what are `Content-Range` and the body byte count?

**Answer:** `Content-Range: bytes 500-999/1000`, and the body contains **500 bytes**.

**Scenario 2 — Fetching the end of a file:** File `abcdefghijklmnopqrstuvwxyz` has 26 bytes. What does `Range: bytes=-4` request?

**Answer:** The last 4 bytes, namely `wxyz` (offsets `22..25`).

**Scenario 3 — Server ignores Range:** A client asks for `bytes=0-9` but receives `200 OK` with a 2 MiB body. Can the first 10 bytes be treated as the entire partial reply?

**Answer:** No. The server returned the **full representation**; `200` must not be treated as `206`. The application should handle or discard the result appropriately.

**Scenario 4 — File version changed:** A client holds the first 1 MiB with `ETag: "A"`, sends `Range` with `If-Range: "A"`, while the server now has ETag `"B"`. What code should the client expect?

**Answer:** The server will ignore `Range` because the validator does not match and can return `200 OK` with the **entire** new representation; do not append to version A's 1 MiB.

**Scenario 5 — Out-of-bounds request:** On a 26-byte file, request `Range: bytes=99-`. If the server returns `416`, what length header might appear?

**Answer:** `Content-Range: bytes */26`.

**Scenario 6 — Multiple ranges:** A client requests `bytes=0-3,10-13` and the server returns `206` with `Content-Type: multipart/byteranges`. Can the body be extracted directly and written sequentially to form the original file?

**Answer:** No. The body contains **boundaries** and per-part headers; the client must parse the parts, read each `Content-Range`, and write bytes at their proper offsets.

**Scenario 7 — HTTP/2/3:** An HTTP/2 client sends `Range` and observes `:status` equal to `206`. Is the response non-standard because there is no status line?

**Answer:** No. HTTP/2/3 use the `:status` pseudo-header instead of transmitting a literal `HTTP/1.1 206 Partial Content` status line. The `206` semantics still apply.

## 13. Summary: How to Identify and Handle Partial Responses

Read a response to a range request in order:

1. **Method, URL, and Range:** Is the request `GET`? Which bytes does `Range` select, and for which representation version?
2. **Status code:** `206` is partial data; `200` is the full representation; `416` is an unsatisfiable range; other error codes must be handled separately.
3. **Response headers:** For single-range `206`, read `Content-Range`; for multi-range, parse `multipart/byteranges`; check `ETag`, `Content-Encoding`, `Content-Type`, and cache directives.
4. **Body:** Inspect the actual received bytes and place them at the right byte offsets; do not confuse `Content-Length` with total resource length.
5. **Connection and reliability:** If downloading is interrupted or the file changes version, resume safely using `If-Range` and an appropriate validator.

**`206 Partial Content` makes client–server transfer efficient when only part of a representation is needed**, but those benefits only hold when client and server agree on **byte ranges, resource versions, headers, and error recovery**.

### References

- [RFC 9110 — HTTP Semantics, `206 Partial Content`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.7): semantics of single and multipart partial responses.
- [RFC 9110 — Range](https://www.rfc-editor.org/rfc/rfc9110.html#section-14.2), [Content-Range](https://www.rfc-editor.org/rfc/rfc9110.html#section-14.4), [If-Range](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.5): range syntax, result framing, and version checking.
- [RFC 9110 — `416 Range Not Satisfiable`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.17): unsatisfiable range conditions and representation length reporting.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): storing, revalidating, and combining partial responses.
- [MDN — HTTP Range requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Range_requests): practical explanation of partial downloads and resuming.
