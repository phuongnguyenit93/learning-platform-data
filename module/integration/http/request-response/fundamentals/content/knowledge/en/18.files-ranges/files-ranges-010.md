# Partial Re-Downloads, Detecting File Changes, and Integrity Verification

An application needs to download a 2 GiB file to a user's machine. The network drops after the client writes 700 MiB; the next day, the user clicks "Resume." If the client merely reads the temp file's size and sends `Range: bytes=<offset>-`, it may save bandwidth **or** accidentally splice 700 MiB of an older version with the tail of a newer version. Even if the final byte count equals the expected size, the file can still be **corrupted** or fail to match what the user intended to download.

Partial re-download (resume) is therefore a problem coordinating **HTTP semantics**, **representation versioning**, **file-write state**, and **integrity verification**. `Range` requests missing bytes; `If-Range` with a **strong validator** prevents mixing two versions; `Content-Range` confirms the offset actually returned; and size, checksum, or digest checks per contract detect missing, duplicated, or altered data. Each mechanism solves a **different problem**, and none can arbitrarily substitute for another.

This lesson belongs to the **Files and Ranges** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module aims to understand the HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections, alongside analyzing caching, redirects, content negotiation, and transport errors. This lesson focuses on **file downloads**, especially interrupted GETs, safe recovery, and verifying data after assembling multiple responses.

After this lesson, you will be able to:

- Distinguish **restarting from scratch**, **partial resume**, **fetching a fixed slice**, and **parallel multi-slice downloads**.
- Understand why `200`, `206`, `304`, `412`, `416`, and transport failures require distinct handling branches.
- Use strong ETags/`If-Range` to detect representation changes; recognize limits of `Last-Modified`, weak ETags, and filename metadata.
- Determine accurate byte offsets across `Content-Encoding`, content negotiation, `Vary`, CDNs, and redirects.
- Distinguish **right byte count**, **right version**, **right checksum**, **trusted source**, and **durable file writes**.
- Build a state machine and crash-recoverable temp-file workflow.
- Practice with `curl`, Java `HttpClient`, and appropriate Spring MVC endpoint designs.
- Write tests for network resets, version changes, truncated bodies, offset mismatches, and bad checksums.

## 1. "Received Enough Bytes" Does Not Mean "Right File"

Suppose representation v7 has 1,000 bytes. The client received offsets **0–399**, then lost connectivity. Later, the server updates the resource to v8, still **1,000 bytes** long.

```text
File v7:   [ bytes 0.......399 ][ bytes 400.......999 ]
Client:    [ saved v7 0..399   ][       missing       ]

File v8:   [ bytes 0.......399 ][ bytes 400.......999 ]
                                \_____________________/
                                  differs from v7 in places

Bad splice:[ v7 0..399         ][ v8 400..999         ]
```

The bad splice still totals **1,000 bytes**, yet matches neither v7 nor v8. For ZIPs, PDFs, images, media, or executables, the file may fail to open or silently yield wrong results.

### 1.1. Four Verification Layers That Must Not Be Conflated

| Verification level | Question answered | Example | What it does **NOT** prove |
|---|---|---|---|
| **Byte count** | Did we receive the expected length? | 1,000 bytes on disk. | Does not prove each byte is right. |
| **Byte range** | Did each slice land at the right offset? | `Content-Range: bytes 400-999/1000`. | Does not guarantee the same version. |
| **Representation version** | Does the new slice match the selected representation? | Strong ETag `"v7"`, `If-Range`. | ETag is not automatically a checksum or signature. |
| **Integrity** | Does final content match a trusted value? | SHA-256 from a trusted manifest. | Does not authenticate origin if the manifest itself is untrusted. |

Critical systems also need a fifth layer: **write durability**. Even if bytes in RAM were valid, failing to persist them safely to disk before marking completion can leave a missing or corrupted file after restart.

### 1.2. Three Distinct HTTP Usage Goals

**Resuming:** client holds a **contiguous prefix** of `N` bytes and wants `N` to the end:

```http
Range: bytes=400-
If-Range: "file-v7"
```

**Fetching a fixed slice:** client intentionally reads a specific interval (e.g., metadata near the tail of an object):

```http
Range: bytes=900-999
```

**Parallel downloading:** client partitions an object into non-overlapping ranges, issues independent GETs, and writes to exact offsets. This is trickier because every worker must share the **exact same selected representation**, handle races, and commit only when **no gaps remain**.

HTTP `Range` **does not create resumable uploads**. When *uploading* a file to a server, use a dedicated upload session/protocol rather than GET's `Range` rules.

## 2. Lifecycle of an Interrupted Download

### 2.1. Initial GET

The client starts with a regular GET requesting a stable representation, such as without extra HTTP compression:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Accept-Encoding: identity

```

Origin returns metadata:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="archive.bin"
Content-Length: 1000
ETag: "archive-v7"
Accept-Ranges: bytes
Cache-Control: private, max-age=60

[expected 1000 bytes; connection drops after client writes 400 bytes]
```

Bracketed lines are **notes**, not a real response body. Note:

- `Content-Length: 1000` is the expected **response content** byte count for this `200`, not proof the client received all of them.
- `ETag: "archive-v7"` is a **strong entity-tag** if issued properly without `W/`.
- `Accept-Ranges: bytes` advertises byte-range support, **without guaranteeing** every resume attempt will return `206`.
- `Cache-Control: private` is an illustrative policy, not a replacement for endpoint authorization.
- `Content-Disposition` suggests a save name, not a version ID or trusted local path.

### 2.2. Disconnect After 400 Actually Saved Bytes

The client must distinguish:

```text
Server intended to send:  1000 bytes
Socket received:           425 bytes (example)
Application processed:     420 bytes
Temp file safely written:  400 bytes
Verified prefix:           400 bytes
First missing byte:        400
```

**Resume offsets must derive from saved and verified bytes**, never from `Content-Length`, socket counters, or UI progress. If the app read 420 bytes yet persisted only 400, requesting `bytes=420-` leaves a **20-byte gap**.

### 2.3. Resume GET Request

With a strong ETag matching the saved prefix:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Range: "archive-v7"
Accept-Encoding: identity

```

Meaning: "If the current selected representation still matches validator v7, send from offset 400 onward. Otherwise, send the whole thing."

This is a standard **GET** with two critical request fields; the server must still enforce authentication, authorization, HTTP preconditions, and Range policy.

### 2.4. If the Server Still Holds v7

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 400-999/1000
Content-Length: 600
ETag: "archive-v7"
Accept-Ranges: bytes

[600 bytes of the same selected representation v7]
```

The client must confirm:

1. Status is **`206`**, not `200`.
2. `Content-Range` describes **`400–999` of total `1000`**.
3. Actual received body contains **600 bytes** when complete.
4. Validator, representation variant, and content coding match.
5. Bytes are written starting at offset 400 without duplicating byte 399.
6. The assembled file has the full byte count and passes integrity checks.

### 2.5. If the Server Updated to v8

When `If-Range: "archive-v7"` mismatches, the server ignores Range and typically returns full `200`:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1100
ETag: "archive-v8"

[all 1100 bytes of v8]
```

**Never append the `200` body onto the v7 prefix.** Download/write representation v8 from offset 0 and update the validator and expected size. If v8 also drops mid-way, keep the verified v8 prefix and resume with the new validator on the next GET.

### 2.6. Decision Overview Diagram

```mermaid
flowchart TD
    A["Have N saved prefix bytes + metadata"] --> B["GET Range: bytes=N- + If-Range: strong ETag"]
    B --> C{"Final status?"}
    C -- "206" --> D["Parse Content-Range, variant, validator, byte count"]
    D --> E{"Offset and received bytes valid?"}
    E -- "Yes" --> F["Write at offset, verify integrity once complete"]
    E -- "No" --> G["Do not splice; restart or report error"]
    C -- "200" --> H["Full representation: replace temp file"]
    C -- "416" --> I["Compare total, validator, local prefix, integrity"]
    C -- "304 / 412 / 401 / 403 / 404" --> J["Handle precondition/auth, do not append"]
    C -- "No final response" --> K["Transport error; retain verified bytes only"]
    F --> L{"All checks PASS?"}
    H --> L
    L -- "Yes" --> M["Commit/rename temp file safely"]
    L -- "No" --> G
```

**Status is the first branching check, never the last check.**

## 3. Verifying Byte Ranges and `Content-Range` Properly

HTTP byte ranges use the `bytes` unit, **0-based** indexing, and **inclusive bounds**. For an `N`-byte representation, valid offsets run `0` through `N - 1`.

### 3.1. Three Basic Request Forms

| Request | Meaning | On a 1,000-byte representation |
|---|---|---|
| `Range: bytes=0-99` | Bytes 0 through 99. | First 100 bytes. |
| `Range: bytes=400-` | From byte 400 to end. | 600 bytes, from 400 to 999. |
| `Range: bytes=-200` | Last 200 bytes. | Bytes 800 to 999. |
| `Range: bytes=900-1200` | Requested interval extends past end. | Can clamp to 900–999, 100 bytes. |
| `Range: bytes=1000-` | Starts at offset equal to total. | No bytes left to serve. |
| `Range: bytes=2000-3000` | Completely past representation. | Zero satisfiable bytes. |

Formula for a single valid byte slice:

\[
\operatorname{count}=\operatorname{last}-\operatorname{first}+1.
\]

Never confuse `bytes=400-` ("from 400 onward") with `bytes=-400` ("last 400 bytes"). For suffixes longer than the file, the server can return the whole file. For empty resources, byte 0 does not exist.

### 3.2. `Content-Range` Describes What Was Actually Returned

Example:

```http
Content-Range: bytes 400-999/1000
```

Breakdown:

- `bytes`: range unit.
- `400`: first byte offset in the selected representation.
- `999`: last byte offset, **inclusive**.
- `1000`: total length of the selected representation.

Unlike request `Range: bytes=400-`, **`Content-Range` uses a space after `bytes` and includes `/total`**. Clients must parse syntax properly rather than arbitrarily splitting on `-`.

### 3.3. `206` `Content-Length` Is Not the Total File

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 400-999/1000
Content-Length: 600

[600 actual bytes]
```

Here **600** is the response content length, while **1,000** is the representation length. `Content-Length` never replaces `Content-Range`.

### 3.4. When the Response Does Not Match the Request

The client saved the first 400 bytes yet receives:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 399-999/1000
Content-Length: 601

[601 bytes]
```

Never blindly append **601 bytes** at the end of the temp file: byte 399 is already stored, creating a duplicate byte. A client can optionally read overlapping data and write each byte at its exact offset after validation, though a simpler and safer policy for sequential prefix resumption is **requiring `first == verifiedPrefixBytes`**.

Likewise, if the server returns `Content-Range: bytes 400-999/1000` yet only 590 body bytes arrive before the stream ends, **never mark the 600-byte slice complete**.

### 3.5. Multi-Range and Non-Contiguous Data

A client might send:

```http
Range: bytes=0-99,400-499
```

The server may return `206` with `Content-Type: multipart/byteranges; boundary=...`. In that case, the body contains **boundaries, MIME part headers, and each slice's content**. Each part carries its own `Content-Range`; never dump the raw multipart body into a binary file.

Simple sequential prefix resumption **does not need multi-range**. If implementing multi-range or parallel downloads, track the **set of verified intervals**, guard against gaps/overlaps, and verify every part belongs to the same representation.

### 3.6. `416` Does Not Confirm Download Completion

Suppose a client holds 1,000 local bytes and sends `Range: bytes=1000-`. The server can return:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

`Content-Range: bytes */1000` reports the current total length. It does **not** prove the 1,000 local bytes match the file; they could have been miswritten, belong to another version, or come from different decompression. Verify validator/variant and integrity before finishing.

`416` can also arise when the server rejects an abusive range set. Servers can ignore `Range` and return full `200`. Never design a downloader that assumes `416` always means "download complete."

## 4. Detecting Changes Using HTTP Validators

A downloader cannot rely merely on URI, filename, or byte length. It needs a way to detect whether the selected representation changed between GETs.

### 4.1. Strong ETag vs. Weak ETag

Two **distinct** examples:

```text
ETag: "archive-v7"        # strong ETag
ETag: W/"archive-v7"      # weak ETag
```

`W/` marks a **weak validator**. The `#` comments are annotations only; a server never emits two conflicting ETag headers simultaneously.

| Validator | Safe for splicing bytes? | Why? |
|---|---|---|
| **Strong ETag** `"archive-v7"` | Fits `If-Range` when generated properly by server. | Strong comparison confirms identical representation bytes. |
| Weak ETag `W/"archive-v7"` | Client **must not** send in `If-Range`. | Can be semantically equivalent while differing in octets. |
| Filename `archive.bin` | No. | Same filename can refer to different versions. |
| `Content-Length: 1000` | No. | Same size can hold different bytes. |
| `Content-Type: application/zip` | No. | Media type does not identify a content version. |
| Arbitrary `Last-Modified` | Insufficient. | Timestamp may not be a strong validator. |

ETags are **opaque values** issued by the server. They are **not required to be SHA-256 or MD5**. A strong ETag can derive from an immutable object version or an appropriate digest, provided strong comparison never reports a match when selected representation bytes changed.

### 4.2. `If-Range`: Fetch Only the Missing Tail When Version Matches

```http
Range: bytes=400-
If-Range: "archive-v7"
```

When the strong validator matches and Range is processed, the server can return `206`. When it mismatches, the server **ignores Range** and serves a regular GET, typically `200` full representation.

**Never return `412` just because `If-Range` mismatched**: `If-Range` exists to deliver the new full representation in the same request, avoiding a `412` followed by another GET.

### 4.3. Never Use Weak ETags in `If-Range`

```http
If-Range: W/"archive-v7"
```

Clients **must not generate** this header with a weak entity-tag. A downloader holding only a weak ETag should use another trusted version/digest mechanism or **re-download in full** whenever it cannot guarantee saved bytes match the current representation.

### 4.4. HTTP-Dates and `Last-Modified`: Conditional Fallback

`If-Range` can carry an HTTP-date:

```http
Range: bytes=400-
If-Range: Wed, 21 Oct 2015 07:28:00 GMT
```

Under HTTP rules, **clients may generate date-based `If-Range` only when no entity-tag exists for the representation and the date is a strong validator**. Never use an arbitrary timestamp or `Date` (response creation time) in place of `Last-Modified`. A file edited twice within the same second renders `Last-Modified` too coarse for safe byte splicing.

Servers evaluate an HTTP-date in `If-Range` using **exact match** against the selected representation's date validator per spec, never "older is fine." On mismatch, the server ignores Range.

### 4.5. `If-Range` Differs from Other Conditional GET Headers

| Request field | Purpose | Typical outcome when condition does not apply |
|---|---|---|
| `If-Range: "v7"` + `Range` | If still v7, fetch tail; otherwise fetch full. | Ignores Range; typically `200`. |
| `If-Match: "v7"` | Execute method only on strong match. | `412 Precondition Failed` may occur. |
| `If-None-Match: "v7"` on GET | If unchanged, skip resending body. | On match, `304 Not Modified` may occur. |
| `If-Unmodified-Since: <date>` | Condition that representation did not change since time. | `412` may occur. |
| `If-Modified-Since: <date>` | Conditional GET/HEAD based on modification time. | `304` may occur. |

`If-None-Match` is suited to **revalidating a complete cached representation**, not as a direct substitute for `If-Range` when fetching bytes **never downloaded**. `304` contains no content and cannot complete an incomplete temp file.

### 4.6. When ETag Changes Even If Bytes Might Match

An ETag might change because the server changed versioning schemes or representation selectors. Even if the underlying bytes happen to match, a client must **never decide on its own that a new strong ETag is "equivalent" to an old one**. Safe splicing requires validator rules or trusted content verification, not guessing that two version IDs match.

## 5. The "Same URL" Can Still Serve Two Selected Representations

Byte ranges always apply to the **selected representation**, not decoded Unicode strings, filenames, or "the original file" unless that happens to be the selected representation.

### 5.1. `Accept-Encoding` and `Content-Encoding`

Suppose the same document has:

| Representation | Content coding | Hypothetical length |
|---|---|---:|
| Identity | No `Content-Encoding` | 1,000 bytes |
| Gzip | `Content-Encoding: gzip` | 420 bytes |

`Range: bytes=400-` on identity leaves **600 bytes**, while on gzip it leaves **20 bytes**. Saving 400 identity bytes and then receiving 20 gzip bytes corrupts the file, even though both GETs hit the exact same URL.

In HTTP, byte-range positions on a content-encoded representation refer to the **content-encoded bytes**, not post-decompression bytes. Some HTTP clients auto-decompress, making **application-observed byte counts** differ from wire bytes.

### 5.2. `Accept-Encoding: identity` to Reduce Variance

When downloading binary files meant for resumption, clients can send:

```http
Accept-Encoding: identity
```

This states a representation-selection preference, **not a substitute for checking the response**. Clients must still check `Content-Encoding`, ETag, `Content-Range`, and CDN behavior. Also, never confuse `Content-Type: application/zip` (ZIP format) with `Content-Encoding: gzip` (HTTP coding).

### 5.3. `Vary` and Content Negotiation

Servers may pick PDF or CSV based on `Accept`, Vietnamese or English based on `Accept-Language`, or gzip or identity based on `Accept-Encoding`. Responses/caches need matching `Vary` when request fields select the representation.

A resuming client must keep **representation selection parameters** stable or use a versioned URL. Never mix:

- PDF bytes with CSV bytes;
- Identity bytes with gzip bytes;
- Language variant A with B;
- File v7 with v8;
- Auto-decoded client bytes with raw encoded bytes.

### 5.4. Redirect Responses and Object Storage

An API can redirect to a signed URL:

```text
GET /v1/files/f-42/download      → 302 Found + Location
GET https://storage.example/...  → 200 or 206 from storage
```

Clients must inspect the **final response** actually sending bytes, rather than assuming the redirect response's ETag matches the object storage's strong ETag. HTTP clients may also strip headers/credentials across redirects. Protect signed URLs and never forward origin bearer tokens to untrusted hosts.

### 5.5. Caches/CDNs Can Serve `206` Before Origin

A CDN can serve Ranges from cache or origin; caches may combine partial responses only when they satisfy rules for the **same selected representation** and matching validators. Two slices at the same URL with differing strong ETags **must never be combined** solely because byte totals align.

Never treat `206` as proof the origin Java controller handled the request directly. Use logs/correlation IDs, `Via`/`Cache-Status` if present, and compare content coding/validators across hops.

## 6. Integrity Verification: Size, Validator, Checksum, and Trust Model

HTTP `If-Range` protects against mixing **different representation versions** when servers and caches behave properly. Still, systems should verify content directly when **files are high-value**, persisted long-term, executed, or business-critical.

### 6.1. Comparing Length: Necessary Yet Insufficient

For a file expected to be 1,000 bytes:

```text
Case A: 1000 matching bytes            → size PASS
Case B: 1000 bytes differing from v7   → size PASS, wrong content
Case C:  999 bytes                     → size FAIL
Case D: 1001 bytes, 1 duplicated byte  → size FAIL
```

When strict length matters, check **actual bytes on disk**, not merely server-declared `Content-Length`/`Content-Range`. Matching byte counts never confirm every byte matches.

### 6.2. Strong ETags Detect Changes, Not Necessarily Checksums

A value like:

```http
ETag: "version-884"
```

can be a valid strong ETag when properly managed by the origin for representation bytes. Yet a client **cannot** compute SHA-256 of the file and compare it against `"version-884"`. An ETag is an **opaque validator**, not a mandatory digest format.

Especially in object storage, an ETag on a multipart-uploaded or encrypted object **may not equal the file's MD5**. Never infer "this is definitely MD5" from string length, hyphens, or ETag appearance.

### 6.3. Whole-File Hashing After Assembly

Suppose a trusted manifest publishes:

```json
{
  "objectId": "f-42",
  "version": "archive-v7",
  "length": 1000,
  "digest": {
    "algorithm": "sha-256",
    "hex": "VERIFIED_SHA256_HEX_VALUE"
  }
}
```

`VERIFIED_SHA256_HEX_VALUE` is a **placeholder**, not a valid SHA-256 string; this example shows **application-defined metadata**, not a mandatory HTTP JSON schema. In real deployments, the manifest must carry a **syntactically valid digest actually matching** the file bytes.

Verification steps:

1. Finish writing all bytes at their exact offsets.
2. Identify the exact byte set being hashed (e.g., **the entire saved file in identity form**).
3. Re-read all bytes of the temp file to compute the digest using the agreed algorithm.
4. Compare accurately against the expected value obtained from a trusted source.
5. Commit the file only when both total size and digest match.

SHA-256 detects altered content with negligible collision probability for integrity purposes; it **does not prove publisher authenticity** if an attacker controls the manifest itself.

### 6.4. Illustrating SHA-256 with Known Test Data

The ASCII string `abc` consists of the three hex bytes `61 62 63`. Its SHA-256 is:

```text
ba7816bf8f01cfea414140de5dae2223
b00361a396177a9cb410ff61f20015ad
```

The two lines above must be **joined with no whitespace** to form the 64-character hex digest:

```text
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
```

Command example on machines with `sha256sum`:

```bash
printf 'abc' | sha256sum
```

Avoid casually using `echo abc` here because it typically appends a newline byte; the hash of `abc\n` differs from the hash of the three bytes `abc`.

### 6.5. Per-Chunk Digests vs. Whole-File Digests

Suppose a 1,000-byte file is split into:

```text
Chunk A: bytes 0-249   (250 bytes)
Chunk B: bytes 250-499 (250 bytes)
Chunk C: bytes 500-749 (250 bytes)
Chunk D: bytes 750-999 (250 bytes)
```

With a trusted manifest carrying **per-chunk digests**, a client can verify each chunk before marking a byte region complete. This helps:

- Catch a corrupted slice early without re-downloading the whole file.
- Resume independent slices cleanly during parallel downloads.
- Know exactly which chunk to re-fetch after a worker fails.
- Avoid waiting until the end of a multi-GiB download to discover corruption.

You must still define **chunk size, ordering**, scope of each digest, representation version, and algorithm. You cannot take `hash(chunk A) + hash(chunk B)` and **concatenate strings** to get the whole-file hash; hashing concatenated digests does not equal hashing concatenated original bytes, unless the contract explicitly uses a structure like a Merkle tree with defined rules.

### 6.6. RFC 9530: `Content-Digest` and `Repr-Digest` Differ

HTTP standardizes digest fields in **RFC 9530**:

| Field | What it covers | Caveat when used with Range |
|---|---|---|
| **`Content-Digest`** | Digest of the **HTTP message content** currently sent. | On `206`, content may be only **part of the representation** or a multi-part MIME body; do not assume it is the whole-file hash. |
| **`Repr-Digest`** | Digest of the **selected representation** as defined by the RFC. | Must confirm exact representation variant/content coding and server declaration; never validate a local file with another variant's digest. |

Example Structured Fields header:

```http
Content-Digest: sha-256=:ungWv48Bz+pBQUDeXa4iI7ADYaOWF3qctBD/YfIAFa0=:
```

The value above is the SHA-256 of the **three ASCII bytes `abc`** in Structured Fields base64 (`:...:` delimiters). It holds only if the **checked message content is literally those three bytes `abc`**. Never copy this header onto a `206` carrying other bytes.

**Important note:** a digest sent alongside data by an untrusted server only checks internal consistency; it does not prove the payload came from your intended publisher. Defending against forged servers/manifests requires HTTPS, source authentication, and where warranted **digitally signed manifests or digests fetched over an independent trusted channel**.

### 6.7. `Content-Digest` on `206` Is Not `Repr-Digest` of the Completed File

Suppose a representation has 1,000 bytes and a client fetches the remaining 600 bytes in a `206`. When the response content is those 600 bytes, `Content-Digest` on that response checks those **600 message-content bytes**. It does not replace the digest of the **completed file after assembly**.

For `206 multipart/byteranges`, **message content** includes the MIME framing. You cannot hash the entire multipart body and compare it against two spliced file slices. Use `Repr-Digest` or manifest checksums only when you know the exact representation and content coding covered.

### 6.8. Why CRC32, MD5, and SHA-256 Serve Different Goals

| Mechanism | Typically useful for | Limitations |
|---|---|---|
| Byte count and `Content-Range` | Catching common missing/misaligned/duplicate offset bugs. | Does not prove byte contents are right. |
| CRC32 | Detecting accidental transit/storage bit flips when contracted. | Not collision-resistant against deliberate tampering. |
| MD5 | Some legacy systems checking accidental corruption. | Unsuitable for tamper resistance; known collision attacks exist. |
| **SHA-256** | Verifying file/chunk integrity against a trusted expected digest. | Does not authenticate the source if the digest itself is untrusted. |
| Digital signature on manifest | Authenticating manifest/digest and publisher when keys are trusted. | Requires key management, trust chains, and rotation policies. |

Never rely on weak checksums as "security verification" for downloaded software, firmware, or high-assurance documents.

### 6.9. Digest and Content Coding Must Align

If the client saved **decompressed** bytes while the server published a digest for the **gzip representation**, comparison fails. Before hashing, answer:

- Is the hash computed over **HTTP message content**, the **content-encoded representation**, or the **decoded identity file**?
- Was `Transfer-Encoding`/HTTP framing stripped at the transport layer? (HTTP chunk framing is **not** part of representation bytes.)
- Did redirects, CDNs, or transformations alter content coding or body?
- Which **version** and **whole file vs. chunk** does the expected digest cover?

Integrity contracts should be documented explicitly with test vectors, never vaguely stating "SHA-256 of the file" when sides disagree on which bytes constitute "the file."

## 7. Crash-Safe Temporary Files and Metadata Storage

A downloader can get HTTP completely right and still corrupt files when a process is killed, a disk fills up, power fails, or two tasks write concurrently.

### 7.1. Keep Temporary Files Separate from Completed Files

Example client-controlled directory layout:

```text
downloads/
  .tmp/
    f-42.v7.part
    f-42.v7.state.json
  completed/
    archive.bin
```

These names are **examples**, not a required standard. Never construct paths by concatenating raw `filename` values from `Content-Disposition`, query parameters, or unchecked headers. Use internal storage keys or random/UUID names.

### 7.2. Persisting Verified Prefix State

Example:

```json
{
  "resourceId": "f-42",
  "resolvedRepresentation": "identity",
  "strongEtag": "\"archive-v7\"",
  "expectedTotalBytes": 1000,
  "verifiedPrefixBytes": 400,
  "digestAlgorithm": "sha-256",
  "expectedDigestHex": null,
  "temporaryStorageKey": "f-42.v7.part",
  "stateVersion": 1
}
```

This is an **application-designed schema**, not HTTP metadata mandated from the server. `expectedDigestHex: null` indicates no trusted checksum is present; never treat whole-file integrity as passed automatically.

### 7.3. State-Update Ordering to Never Overstate Saved Bytes

A conceptual safe sequence:

1. **Lock** the temp file or download session (preventing two uncoordinated writers).
2. Write the verified segment bytes at their exact offsets.
3. Ensure bytes are persisted per durability needs (flush/fsync as required).
4. Update **state metadata** recording the new prefix.
5. Persist metadata by writing a new state file and atomically renaming/replacing where supported by the filesystem, syncing directory metadata when needed.

If a crash happens **after writing bytes yet before updating metadata**, the temp file may be **longer than `verifiedPrefixBytes`**. On restart, the client can **truncate the excess back to `verifiedPrefixBytes`** and re-fetch, rather than trusting uncheckpointed bytes. Conversely, updating metadata before data is durable can trick the client into believing unsaved bytes exist; therefore, **never advance the checkpoint prematurely**.

Actual durability guarantees of `fsync`, atomic rename, and directory sync depend on OS, filesystem, and keeping paths on the same volume; never assume every `rename` survives power loss identically across all systems.

### 7.4. Sparse Files and Parallel Downloads

When writing bytes 750–999 before bytes 250–499, many filesystems report a file size of **1,000 bytes** despite **unfetched holes**. Thus:

```text
File length = 1000 bytes   !=   complete coverage of [0,1000)
```

Parallel downloaders must persist a **verified-range set/bitmap** or per-chunk manifest. Never treat `File.length() == expectedTotal` as proof of completion; sparse holes or unwritten regions may contain fabricated zero bytes.

### 7.5. When Integrity Verification Fails

If the final checksum mismatches:

- **Do not commit the temp file** to the completed location.
- Preserve non-sensitive logs, correlation IDs, and version info for investigation.
- If chunk hashes exist, identify the corrupted chunk and re-fetch it from the **exact same version**.
- Without chunk-level integrity, consider **re-downloading the whole file** from a version-pinned representation.
- Never retry indefinitely when the server consistently serves data failing the expected hash.
- Surface clear errors to the application/user when safe completion fails.

If the expected digest came from the very same compromised source as the bytes, a tampered file with a matching forged digest will not be caught as publisher tampering; authenticate manifests whenever the threat model requires it.

### 7.6. Committing the Completed File

Only after byte count, coverage, version, and integrity all pass:

1. Close write handles and check for I/O errors.
2. Sync the temp file if power-loss durability is required.
3. Rename/move to the final destination **on the same filesystem** where atomicity is desired.
4. Handle safe download naming/paths, permissions, and filename collisions.
5. Delete or mark incomplete metadata committed cleanly.

Never let another application read `completed/archive.bin` while the downloader is only 70% done.

## 8. Sequential Resumption Algorithm with Integrity Checks

### 8.1. Explicit Assumptions

The following algorithm applies when:

- **GET** fetches a selected representation storable as bytes.
- The client can use `Range`/`If-Range`, or restart in full if Range is unsupported.
- Separate temp file and metadata track a **verified prefix**.
- Protecting against version changes during resume requires a **strong ETag** or equivalent strong RFC validator.
- Final integrity requires a **trusted expected digest** or equivalent verification.

Without a strong validator, clients should **restart from scratch** or use immutable versioned URLs/dedicated integrity contracts. Never simulate `If-Range` with `W/"weak"`.

### 8.2. Client-Side Pseudocode

```text
state = loadVerifiedDownloadState()

if state is absent or state.verifiedPrefixBytes == 0:
    response = GET(resourceUrl, preferredRepresentation)
else if state.strongEtag exists:
    response = GET(
        resourceUrl,
        Range = "bytes=" + state.verifiedPrefixBytes + "-",
        If-Range = state.strongEtag,
        sameRepresentationSelectionAsBefore
    )
else:
    response = GET(resourceUrl, preferredRepresentation)  // full restart

switch response.status:
  case 206:
    require single byte range response for this sequential algorithm
    parse Content-Range and validate first/last/total
    require first == state.verifiedPrefixBytes
    require same representation/coding and compatible validator
    stream exact response bytes to temporary file at first
    checkpoint only bytes successfully written and verified

  case 200:
    start a fresh temporary representation
    update validator, encoding, expected length metadata
    stream full response from offset 0
    replace old partial state only when safely recorded

  case 416:
    parse "Content-Range: bytes */total" if present
    compare local byte coverage, expected size, validator and coding
    verify full integrity before declaring complete
    otherwise refresh metadata or restart full download

  case 304:
    do not append; inspect conditional request/cache state

  case 401, 403, 404, 412:
    do not append; handle authorization, resource or precondition failure

  other HTTP errors:
    do not append as file content; retry only per policy

if no final HTTP response:
    record transport error; keep only previously verified bytes

if coverage is complete and total length matches:
    if trusted whole-file digest exists:
        require computedHash(tempFile) == expectedDigest
    ensure files are durable as required
    commit temporary file atomically where supported
```

**This is pseudocode**, not a production downloader: it omits streaming APIs, redirects, disk quotas, decompression, cancellation, timeouts, recovery, 64-bit bounds, manifest authenticity, multipart parsing, and retry budgets. Crucially, **never append on `200`** and **never commit before verifying integrity per contract**.

### 8.3. When a `206` Response Drops Mid-Body

Suppose headers declare `Content-Range: bytes 400-999/1000` and `Content-Length: 600`, yet only **250 bytes** arrive before connection reset.

The client must not advance `verifiedPrefixBytes` from 400 to 1000 merely because the server **intended** to send 600 bytes. It can:

- Keep the old checkpoint at 400 and resume from 400;
- Or if those 250 received bytes were written and suitably verified, advance checkpoint to **650** (the next missing offset) and resume from 650.

Never add 600 to the offset when the new bytes have not arrived, been written, or been verified.

### 8.4. When `206` Returns an Offset-Shifted Range

Suppose the client asks for `bytes=400-`, yet receives `Content-Range: bytes 300-999/1000`. A simple sequential downloader should **not append** that body. Accepting overlaps requires explicitly seeking to offset 300 (or discarding the first 100 bytes after validating consistency) rather than appending blindly at offset 400.

## 9. `curl`: Testing Partial Downloads, `If-Range`, and Hashes

These commands target a **hypothetical authorized test endpoint** `http://localhost:8080/files/example.bin`, serving a 1,000-byte binary test file with a strong ETag. If no server exists, commands will fail; use only non-sensitive test data.

### 9.1. Inspecting Initial Metadata

```bash
curl --http1.1 -I \
  'http://localhost:8080/files/example.bin'
```

Inspect `Content-Length`, `ETag`, `Content-Type`, and `Accept-Ranges` without downloading the body.

### 9.2. Fetching the First 400 Bytes (Prefix)

```bash
curl --http1.1 \
  -r 0-399 \
  -D - \
  -o ./first-400.bin \
  'http://localhost:8080/files/example.bin'
```

Verify status (`206` vs. `200`), `Content-Range`, `ETag`, and file size on disk. Never pass `-i` with `-o` on binary output.

### 9.3. Resuming from Byte 400 with `If-Range`

```bash
curl --http1.1 \
  -H 'Range: bytes=400-' \
  -H 'If-Range: "archive-v7"' \
  -H 'Accept-Encoding: identity' \
  -D - \
  -o ./resume-response.bin \
  'http://localhost:8080/files/example.bin'
```

If the server still holds v7 and processes Range, `206` can carry `Content-Range: bytes 400-999/1000` with **600 bytes**. If the version changed or the server ignores Range, `200` can carry the full file. **This curl command does not auto-append**: it deliberately saves the response into a separate file so you can inspect it first.

### 9.4. Intentionally Sending a Stale ETag

```bash
curl --http1.1 \
  -H 'Range: bytes=400-' \
  -H 'If-Range: "stale-version"' \
  -D - \
  -o ./stale-response.bin \
  'http://localhost:8080/files/example.bin'
```

On a server honoring `If-Range`, if the validator mismatches and a normal GET succeeds, the server ignores Range and typically returns **full `200`**. Do not expect `412` just because `If-Range` is stale.

### 9.5. Offset Past End

```bash
curl --http1.1 \
  -r 1000- \
  -D - \
  -o ./range-error.body \
  'http://localhost:8080/files/example.bin'
```

For 1,000 bytes, one response when Range is evaluated is `416` with `Content-Range: bytes */1000`. Yet the server can also ignore Range and return full `200`. `416` can also carry an explanatory JSON error body; never splice that body into a download file.

### 9.6. Multiple Ranges and MIME Overhead

```bash
curl --http1.1 \
  -H 'Range: bytes=0-9,100-109' \
  -D - \
  -o ./multi-range.body \
  'http://localhost:8080/files/example.bin'
```

If the server returns `multipart/byteranges`, total response body size **exceeds 20 bytes** due to boundaries and part headers. A parser must read each part's `Content-Range` and write bytes to their matching offsets. **Never use raw file concatenation tools** on the whole MIME body.

### 9.7. Computing Hashes with OS Tools

On systems with `sha256sum`:

```bash
sha256sum ./download-complete.bin
```

On Windows PowerShell:

```powershell
Get-FileHash -LiteralPath '.\download-complete.bin' -Algorithm SHA256
```

Compare the output against the **expected SHA-256 of the exact representation version** from a trusted manifest. **Never compute SHA-256 of a single `206` slice and compare it against the whole-file SHA-256**; never compare hex digests against an opaque ETag unless the contract explicitly defines it as SHA-256.

### 9.8. Common Pitfalls When Using `curl -C -`

`curl` supports offset-based resume via `-C -`/`--continue-at -`, convenient in many manual scenarios:

```bash
curl --http1.1 \
  -C - \
  -o ./download.part \
  'http://localhost:8080/files/example.bin'
```

However, **`-C -` does not replace application-level version and integrity protection**. Before running it, you must know which resource/representation the partial file belongs to; afterward, you must still verify validators, server behavior, byte counts, and checksums per contract. When you need deterministic `If-Range` control and `200`-mismatch replacement, build a metadata-backed downloader instead of merely re-running `curl`.

### 9.9. HTTP Status vs. curl Exit Code

A curl command can **finish transferring an HTTP error response** with an exit code that does not reflect "business file download succeeded," depending on flags. Always inspect both **final status** and received content/headers. `--fail`/`--fail-with-body` can flag 4xx/5xx errors, yet downloaders still need explicit branching for `206`/`200`/`416`.

### 9.10. Redirects and Credentials

When using `-L` to follow redirects to storage, inspect the final destination, how the client forwards `Range`/`If-Range`, and credential policies. Never expose bearer tokens or signed URLs in public logs. Origin API `ETag`s and object-storage `ETag`s may differ in format and semantics; never assume equivalence.

## 10. Java `HttpClient`: Inspecting Headers Before Saving Bytes

Java 11+ offers `java.net.http.HttpClient`, capable of sending `Range`/`If-Range`. A **probe** for small test files:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class PartialDownloadProbe {
    public static void main(String[] args) throws Exception {
        var client = HttpClient.newHttpClient();
        var request = HttpRequest.newBuilder(
                        URI.create("http://localhost:8080/files/example.bin"))
                .header("Range", "bytes=400-")
                .header("If-Range", "\"archive-v7\"")
                .header("Accept-Encoding", "identity")
                .GET()
                .build();

        HttpResponse<byte[]> response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());

        System.out.println("Status: " + response.statusCode());
        System.out.println("Content-Range: "
                + response.headers().firstValue("Content-Range")
                        .orElse("(absent)"));
        System.out.println("ETag: "
                + response.headers().firstValue("ETag")
                        .orElse("(absent)"));
        System.out.println("Content-Encoding: "
                + response.headers().firstValue("Content-Encoding")
                        .orElse("(absent)"));
        System.out.println("Bytes received: "
                + response.body().length);

        if (response.statusCode() == 206) {
            System.out.println("Validate partial body before append");
        } else if (response.statusCode() == 200) {
            System.out.println("Full body: replace old partial");
        } else {
            System.out.println("Handle status; do not append");
        }
    }
}
```

`BodyHandlers.ofByteArray()` holds the **entire response content** in RAM. If the server unexpectedly returns full `200` instead of `206`, a large file can exhaust memory. Use only for small test files; production needs streaming, quotas, and response metadata checks before writing.

### 10.1. Never Use `status 2xx` to Decide Whether to Append

Wrong:

```java
// Unsafe for resumable downloads:
if (response.statusCode() >= 200
        && response.statusCode() < 300) {
    appendToExistingFile(response.body());
}
```

`200` holds the full representation, `206` can hold one or more ranges, and other 2xx statuses may not hold file bytes at all. On `206`, parse `Content-Range`, verify the selected representation, and write at the exact offset.

### 10.2. Java: Computing SHA-256 of the Actual Saved File

Java 17+ example:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

public final class FileSha256 {
    private FileSha256() {}

    public static String sha256Hex(Path file) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream in = Files.newInputStream(file)) {
            byte[] buffer = new byte[64 * 1024];
            int n;
            while ((n = in.read(buffer)) != -1) {
                digest.update(buffer, 0, n);
            }
        }
        return HexFormat.of().formatHex(digest.digest());
    }

    public static void main(String[] args) throws Exception {
        Path path = Path.of("download-complete.bin");
        System.out.println(sha256Hex(path));
    }
}
```

This method uses a **64 KiB buffer** instead of loading the whole file into RAM, and hashes the **actual file bytes on disk**. Comparing the digest against an expected value requires a trusted source (signed manifest, authenticated channel). If the temp file contains unwritten holes, the hash includes invalid bytes; verify **coverage** rather than relying on the digest alone.

### 10.3. Strict Arithmetic Verification of Parsed `Content-Range`

For a single-interval `206`, parsed values can be modeled as:

```java
record ServedRange(long first, long last, long total) {
    ServedRange {
        if (total <= 0 || first < 0
                || first > last || last >= total) {
            throw new IllegalArgumentException("Invalid Content-Range");
        }
    }

    long byteCount() {
        return last - first + 1;
    }

    void requireResumeAt(long verifiedPrefix) {
        if (first != verifiedPrefix) {
            throw new IllegalStateException("Unexpected range start");
        }
    }
}
```

This is an **arithmetic check record after the parser extracted three valid integers**, not a full HTTP parser. It does not cover `total=*`, multipart, other range units, parse-time overflow, or empty representations; production needs a standard parser and numeric bounds.

### 10.4. Headers May Be Valid Yet the Stream Still Drops Mid-Transfer

A `206` declares:

```http
Content-Range: bytes 400-999/1000
Content-Length: 600
```

If the application writes only 250 bytes afterward, it must not advance the checkpoint to 1000. HTTP/1.1 chunk framing, HTTP/2 DATA frames, and HTTP/3 QUIC streams are **transport framing**, not proof of durable writes. Once the server commits `206`, it cannot switch to `500` mid-body; the client must detect truncated responses and stream resets.

### 10.5. Production Streaming Handlers

`BodyHandlers.ofInputStream()` or a streaming subscriber enables streaming reads, yet **streaming does not automatically handle** status verification, metadata checks, or crash recovery. Production designs typically:

1. Read response headers before deciding to append or replace.
2. On `206`, validate range/validator/coding and write at the target offset.
3. Enforce byte limits, timeouts, and total sizes; never trust huge header sizes to allocate RAM.
4. Write to a separate temp file and advance checkpoints only for verified writes.
5. Compute final digest and atomically commit only on pass.

Using a handler that writes straight to the final file without checking `200`/`206` risks corrupting saved data with error JSON or a full response.

## 11. Spring MVC and Object Storage: Servers Must Emit Consistent Bytes

A server supporting resumable downloads must keep **resource identity, validator, total length, and byte content** consistent in every response.

### 11.1. Illustrative Controller for Versioned Files

Spring Boot 3 / Spring MVC example:

```java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.ContentDisposition;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record DownloadAsset(
        Path immutablePath,
        String safeAsciiFilename,
        String strongEtag,
        MediaType verifiedMediaType) {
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
        // Catalog authenticates caller, checks tenant/object-level authorization,
        // and returns a server-controlled versioned/immutable path.
        DownloadAsset asset = catalog.findAuthorizedImmutableAsset(id);
        Resource resource = new FileSystemResource(asset.immutablePath());

        ContentDisposition disposition = ContentDisposition
                .attachment()
                .filename(asset.safeAsciiFilename())
                .build();

        return ResponseEntity.ok()
                .contentType(asset.verifiedMediaType())
                .eTag(asset.strongEtag())
                .header("Accept-Ranges", "bytes")
                .header("Content-Disposition", disposition.toString())
                .body(resource);
    }
}
```

`FileCatalog` is a **hypothetical service**, not a built-in Spring class. It must verify permissions and resolve safe file paths; strong ETags must bind to **exact representation bytes**. Never use `@PathVariable id` or an original upload filename directly as a filesystem path without lookup/validation.

### 11.2. How Far Does Framework Range Support Go?

Spring MVC can serve byte ranges for **certain** `Resource`/`ResponseEntity<Resource>` types and message converters when conditions are met. Still, **`If-Range`**, `206`/`416`, multipart, conditional requests, and streaming behavior depend on Spring version, servlet container, and proxies.

| Return type | What to verify |
|---|---|
| `FileSystemResource` | Seekable/readable with accurate length; does MVC handle Range properly? |
| `InputStreamResource` | Usually a single-use stream; unsuitable for many random-access mechanisms. |
| `StreamingResponseBody` | Do not assume automatic Range support; custom logic may be required. |
| `ResponseEntity<byte[]>` | Not guaranteed Range-aware just because it returns a byte array. |
| `ResourceRegion`/`HttpRange` | Helpers for slicing regions, though preconditions and tests remain necessary. |
| CDN / object storage | Does it emit `200`/`206`/`416` or alter content coding/ETag? |

Never set `206` manually while returning the full `Resource`:

```java
// WRONG: status 206 without slicing bytes or supplying Content-Range.
return ResponseEntity.status(206).body(resource);
```

### 11.3. When Files Change Mid-Stream

If a server calculates `Content-Length=1000` and ETag v7, and the file on disk is overwritten with v8 before reading finishes, the client can receive **v7 metadata + v8 bytes**. Fixes:

- Store **immutable versioned objects** (e.g., separate storage key per version).
- Open a snapshot or stable read handle for the duration of the response.
- Ensure total length, media type, encoding, strong ETag, and byte content originate from one version.
- If the origin lacks snapshots, copy to an immutable staging object before serving publicly.
- Keep cache keys and CDN behavior aligned with versions.

### 11.4. Distinguish Storage Integrity from Client Integrity

A backend may verify checksums during upload or storage persistence, yet that does not prove a client downloaded the file **completely and uncorrupted** across dropped connections. Conversely, a client holding a trusted SHA-256 does not eliminate the server's duty to enforce authentication, ACLs, and file-sharing policies.

For public releases, publish **versioned URLs + SHA-256 manifests with digital signatures**. For personal documents, enforce authenticated metadata and restrictive `Cache-Control`. Design integrity and security together without **conflating the two goals**.

### 11.5. Servers May Decline Range Support

Even with `Accept-Ranges: bytes`, a specific Range request may be ignored or unfulfilled. Servers may emit full `200`. On `If-Range` mismatch, returning full `200` prevents corrupt splicing. Clients must always retain a full-restart fallback.

### 11.6. Preconditions Evaluate Before Range

If `If-None-Match` matches, GET may return `304` with no content; a failed `If-Match` can yield `412`. `Range` is processed only when a GET **without Range** would return `200`. Never build servers returning `206` in violation of auth or higher-precedence preconditions.

## 12. Real-World HTTP Transport, Caching, Redirects, and Security

### 12.1. Never Confuse Message Framing with Representation Bytes

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Status | Status line `HTTP/1.1 206 Partial Content`. | `:status: 206` pseudo-header. | `:status: 206` pseudo-header. |
| Content framing | HTTP/1.1 message framing; chunked when valid. | DATA frames on streams. | DATA frames over QUIC streams. |
| `Range`, `If-Range` | Common HTTP semantics. | **Same semantics**. | **Same semantics**. |
| `Content-Range` | Offsets in selected representation. | Unchanged. | Unchanged. |
| Transport failure | TCP/TLS/HTTP framing error. | HTTP/2 stream reset/connection error. | QUIC/HTTP/3 stream/connection error. |

An HTTP/1.1 **chunk** or HTTP/2 **DATA frame** is **not** a byte-range interval. Clients must never treat frame boundaries as `Content-Range`; they operate on the body **after HTTP transport framing is stripped** and representation/content coding is resolved.

### 12.2. Network Failures May Produce No HTTP Status

If DNS fails, TLS handshakes fail, headers time out, or connections reset, the client may **receive no final HTTP response**. Never turn every network failure into `500 Internal Server Error`, `416 Range Not Satisfiable`, or `200`.

For GET, bounded retries with backoff are typically appropriate, provided you:

- Separate **network retries** from **HTTP-status retries**;
- Retain only bytes written and verified;
- Never reuse stale validators or offsets unchecked;
- Avoid infinite loops when a server keeps returning `200` to Range requests;
- Respect rate limits, timeouts, token expiration, and user cancellation.

### 12.3. `Cache-Control` for Private Files

`Content-Disposition: attachment` does not disable caching. A private document might use:

```http
Cache-Control: no-store
```

or another policy matching its sensitivity. `private` differs semantically from `no-store`; **private caches** and **shared caches** obey different rules. Never compromise data confidentiality merely to speed up resume.

### 12.4. CDNs Must Never Combine Partial Responses Across Validators

Suppose:

```text
Edge slice A: 0–399/1000, ETag "file-v7"
Edge slice B: 400–999/1000, ETag "file-v8"
```

The CDN must never assemble them into a full v7 or v8 merely because lengths sum cleanly. It must follow HTTP caching rules, strong validators, and selected representation variants. A CDN that re-encodes bodies while keeping stale strong ETags/`Content-Range` headers breaks client resumption.

### 12.5. Redirects Change Where Bytes Are Fetched

When redirected to storage/CDN, verify:

1. Is the **final URI/host** trusted and permitted?
2. Does the HTTP client **forward `Range`/`If-Range`** per policy?
3. Is the pre-redirect API strong ETag compatible with the storage object's version?
4. If a signed URL expires, how do you recover without accidentally switching files/versions?
5. Could bearer tokens, cookies, or signed URLs leak via redirects, logs, or referrers?

Never treat `302` or `307` as proof part of the file arrived; the **final byte-sending response governs**.

### 12.6. Range Never Grants Access Permissions

An unauthorized caller must not get `Range: bytes=0-0` simply for asking for one byte. Servers must enforce authorization before serving bytes or sensitive metadata such as:

- Total size advertised in `Content-Range: bytes */N`;
- ETag/version identifiers;
- `Last-Modified`;
- Filenames or content dispositions;
- Cache metadata representing private objects.

### 12.7. Never Derive File Paths from Unvalidated Input

A download endpoint may look like `/v1/files/{id}/download`. It must never do:

```java
// Unsafe if caller controls raw filename or path.
Path file = storageRoot.resolve(
        request.getParameter("filename"));
```

Instead, accept an object ID, verify principal/tenant/permissions, resolve to a server-controlled storage key, guard against path traversal and symlink races, and apply `Range` only to that authorized resource. `If-Range`/checksums do not fix accessing the wrong object.

### 12.8. Range Floods and Quotas

A client can issue hundreds of tiny overlapping slices or too many concurrent downloads. Enforce bounds on:

- Ranges per request;
- Total multipart bytes/MIME overhead;
- Concurrent connections, streams, and requests;
- Random disk/object-storage I/O;
- Retry rates and anomalous requests;
- Numeric bounds preventing overflow when parsing `Range`/`Content-Range`.

Servers may ignore Range, coalesce intervals, or reject abusive sets under HTTP semantics. **Never allocate a large byte array directly from a caller-declared Range length.**

### 12.9. Protect Clients Against Malformed Server Responses

A server or proxy could emit `Content-Range` with huge integers, overflowing totals, or contradicting `Content-Length`. Downloaders must parse using bounded numeric types, prevent overflow, cap sizes, and never trust headers to allocate unbounded RAM.

Expected checksums can also be swapped if fetched from untrusted sources. Software downloaders need both **integrity** and **authenticity**: a hash matching a tampered manifest does not validate the genuine publisher.

## 13. Testing Matrix for Resumable Downloads

Some bugs stay hidden in unit tests of offset math; run **HTTP integration tests** with fault injection during file writes.

| Test case | Setup condition | Expected outcome |
|---|---|---|
| Normal full download | GET without Range | `200`, full bytes, final digest passes. |
| Mid-body disconnect | Server sends 1,000 bytes, cuts after 400 | Checkpoint only verified written bytes; resume from exact offset. |
| Same-version resume | `Range: bytes=400-`, `If-Range: "v7"`; origin still v7 | `206` if server honors Range, `Content-Range: bytes 400-999/1000`; clean splice. |
| Version change v7 → v8 | Client holds v7, origin has v8 | Full `200`; **never append** onto v7. |
| Server ignores Range | Client wants `206`, gets `200` | Replace temp file; avoid infinite retries. |
| Offset past total | `bytes=1000-` on 1,000-byte file | `416` when Range checked; inspect `bytes */1000` and integrity. |
| Shifted Range start | Requested 400, got `Content-Range` starting at 399 | Never blindly append; reject or handle overlap deliberately. |
| Truncated `206` body | Header claims 600 bytes, only 250 arrive | Do not mark 600 received; resume from true checkpoint. |
| Response length mismatch | `Content-Range` claims 100 bytes, body has 99 | Never commit; detect mismatch. |
| Weak ETag | Only `ETag: W/"v7"` | Do not generate `If-Range` from weak ETag. |
| Bad strong ETag reuse | v7/v8 differ in bytes yet share tag | Caught by expected digest / versioned objects. |
| Weak `Last-Modified` | File modified twice in one second | Do not rely on coarse timestamp for byte splicing. |
| Identity → gzip | Initial identity, resume gzip | Never splice two variants. |
| Proxy alters content coding | CDN compresses or re-encodes | Client checks final coding, ETag, and offsets. |
| Multi-range response | `multipart/byteranges` with two parts | Parser reads boundaries/part `Content-Range`; never saves raw MIME. |
| Parallel GETs | Ranges finish out of order | Full coverage, zero gaps, single consistent version. |
| Sparse file | File length equals total yet middle gaps exist | Never declare complete from file length alone. |
| Crash after write, before checkpoint | Old state, longer temp file | Recovery trusts `verifiedPrefix` and handles tail safely. |
| Crash after checkpoint, before flush | Deliberate fault injection | Design must never checkpoint non-durable prefixes. |
| Disk full | Fewer bytes written than read from socket | Never advance `verifiedPrefix` by socket bytes. |
| Wrong whole-file checksum | Right byte count yet altered byte | Never commit; retry per policy or fail. |
| Tampered manifest | Both hash and file swapped | Test trust model/signatures, not hash comparison alone. |
| Expired auth | `401`/`403` JSON response | Never write error body into temp file. |
| Missing resource | `404` or existence-hiding policy | Do not append; report error cleanly. |
| Conditional GET | `If-None-Match` returns `304` | Never treat `304` as missing bytes. |
| Different ETag + `If-Match` | `412` | Do not append; distinct from `If-Range`. |
| Redirect to storage | Final endpoint changes ETag or version | Commit only verified selected representation. |
| Multi-tenant caching | Same URL path across users | No cross-tenant byte/metadata leaks via CDN/shared cache. |
| Huge Range integer | Exceeds `long` or parser bounds | No crash, overflow, or unbounded allocation. |
| Stop and restart app | Temp file + `state.json` present | Resumes cleanly from verified checkpoint. |

### 13.1. Hand-Verifiable Fixture Data

Create a tiny ASCII file:

```text
0123456789ABCDEF
```

It contains **16 bytes** without trailing newline.

- `Range: bytes=0-7`: expected body is `01234567`.
- `Range: bytes=8-`: expected body is `89ABCDEF`.
- Joining both in order yields `0123456789ABCDEF`.
- After updating server content to `abcdefghijklmnop`, a client holding the old prefix must receive the new full response when `If-Range` mismatches.

With a 16-byte fixture, you can hex-dump every byte and catch off-by-one errors far faster than with multi-GiB binaries.

### 13.2. Integrity Tests with Different Files of Equal Length

Create two representations:

```text
v7 = 0123456789ABCDEF
v8 = abcdefghijklmnop
length(v7) == length(v8) == 16
SHA256(v7) != SHA256(v8)
```

With distinct strong ETags, `Range: bytes=8-` + `If-Range: "v7"` against v8 **must never splice v8's tail onto v7's prefix**. If the server reuses the same strong ETag for both, tests must catch that validator flaw.

### 13.3. Testing Failures After Response Headers Commit

In a controlled test environment, have the server send:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 400-999/1000
Content-Length: 600

[send only 250 bytes then close connection]
```

The client must detect an **incomplete** body rather than marking 600 bytes received. The server cannot turn an already-committed response into a valid `500` mid-body. This test case differs from an HTTP `503` returned upfront.

### 13.4. Testing Crash Recovery with Checkpoints

Suppose metadata states `verifiedPrefixBytes=400`, while the temp file is 450 bytes long due to a crash after writing extra bytes before checkpointing. On restart:

1. Read and validate metadata.
2. Verify the temp file holds at least 400 matching bytes.
3. Do not blindly trust the uncheckpointed trailing 50 bytes.
4. Truncate back to 400 and resume, or verify those 50 bytes per contract before trusting them.
5. Never allow two writers to update state unlocked.

### 13.5. Testing Checksums on the Final File

An ideal integration test:

1. Obtains an **expected digest** computed from an independent fixture/trusted manifest.
2. Intentionally aborts the download after `N` bytes.
3. Resumes with the matching strong ETag.
4. Verifies total output byte count.
5. Recomputes SHA-256 from the **assembled file**.
6. Compares digests before marking the test PASS.

Never assert integrity solely from `206` status and `Content-Length`.

## 14. Diagnostic Matrix: Why Did the Resumed File Corrupt?

| Symptom | Possible cause | Resolution |
|---|---|---|
| File longer than remote | Appended `200` body to prefix, or duplicated offsets. | Inspect status; make `200` trigger full replacement. |
| File shorter than remote | Offset tracked socket bytes rather than durable disk bytes. | Use verified on-disk/checkpointed `verifiedPrefix`. |
| Length matches yet checksum fails | Mixed versions, bit error, sparse holes, or content coding. | Check ETag, coverage, content coding, and hash. |
| `206` start mismatches saved offset | Server clamped/coalesced, wrong request, or proxy altered. | Parse actual `Content-Range`; never append blindly. |
| Resumed PDF/ZIP fails to open | Spliced two versions or identity/gzip. | Use `If-Range`/strong ETag; verify coding and digest. |
| v7 and v8 share ETag despite differing bytes | Broken strong ETag generation. | Fix versioning strategy and serve immutable objects. |
| `If-Range` contains `W/` | Weak ETag invalid for client-generated `If-Range`. | Restart full download or use version/strong validator. |
| `Last-Modified` unchanged after edits | Coarse timestamp resolution. | Never splice bytes using weak dates. |
| `416` when local length equals total | Might have all bytes, or wrong content. | Verify coverage, validator, and full digest. |
| `304` when client needed missing bytes | Sent `If-None-Match` instead of `If-Range`. | Fix precondition header; `304` carries no content. |
| `200` despite matching `If-Range` | Server ignored Range or CDN policy differed. | Replace full file; do not assume error immediately. |
| File missing bytes on disk after crash | Checkpoint advanced before sync. | Enforce write/sync data before checkpointing. |
| Full length yet regions contain zeros | Sparse file with unfilled gaps. | Track coverage/chunk manifests. |
| `206 multipart` puts "Content-Range" text inside file | Wrote raw MIME body without parsing parts. | Parse boundaries/part headers; write at offsets. |
| Hash mismatches yet file looks readable | Different version than expected, or digest covers another representation. | Clarify hashed bytes, manifest source, and coding. |
| SHA-256 matches response digest yet wrong publisher | Both file and digest forged by compromised source. | Enforce trust/signatures/authenticated manifests. |
| Cache served another tenant's partial | Broken shared cache key/ACL. | Fix auth and cache policy to stop byte leaks. |
| Huge `Content-Range` crashes client | Numeric overflow or header-driven allocation. | Use safe bounded parsers. |
| Origin has no logs yet client saw `206` | CDN served from cache. | Trace edge, ETag, coding, and `Vary`. |
| No status/headers | Transport failure before final response. | Bounded retry while keeping verified checkpoint. |

### 14.1. 10-Step Debugging Sequence

1. **Confirm resource identity:** URL, object ID, tenant, access policy.
2. **Confirm representation:** media type, `Accept-Encoding`, `Content-Encoding`, and `Vary`.
3. **Check strong ETag:** does one exist, and does it match the local prefix's version?
4. **Check checkpoint:** what is `verifiedPrefixBytes`, and do temp file and metadata align?
5. **Check request:** exact `Range`, `If-Range`, and other preconditions.
6. **Check final status:** `206`/`200`/`416`/`304`/`412`/error.
7. **Check `Content-Range`:** start/end/total and single vs. multi-range format.
8. **Count actual bytes:** check for transport truncation, body truncation, or disk full.
9. **Verify integrity:** full/chunk digest against trusted expected source.
10. **Trace response origin:** CDN, proxy, object storage, or Java origin.

Never expose bearer tokens, signed URLs, full private filenames, or raw file content in public logs.

### 14.2. Verifiable Log Example

```text
requestId=req-1010
method=GET
route=/v1/files/{id}/download
resourceId=f-42
requestedRange=bytes=400-
ifRangeKind=strong-etag
ifRangeMatched=true
selectedCoding=identity
selectedVersion=archive-v7
responseStatus=206
servedRange=bytes 400-999/1000
actualBytesSent=600
responseSource=origin
```

These are **application-defined log fields**, not mandatory HTTP headers. Record `ifRangeMatched` and `actualBytesSent` only when **actually measured**; a log emitted before the stream completes cannot claim all bytes were sent or received.

## 15. Practice Scenarios with Answers

### Exercise 1 — Computing Resume Offset After Disconnect

A server holds a 1,000-byte file. A client wrote and verified bytes `0–399`. What `Range` header should the next request send?

**Answer:** `Range: bytes=400-`. The prefix contains 400 bytes, so the first missing byte is at offset 400.

### Exercise 2 — Socket Bytes vs. Persisted Bytes

A client received 420 bytes over the socket yet only persisted 400 bytes to disk. Which offset builds a safe Range?

**Answer:** Use the **400 verified persisted prefix bytes**, not the 420 socket bytes. Otherwise, bytes 400–419 will be missing.

### Exercise 3 — Why Matching Size Can Still Be Wrong

Local temp and remote files are both 1,000 bytes, yet their SHA-256 digests differ. Can the download be treated as complete?

**Answer:** No. **Matching byte counts do not prove identical byte content**; versions may have been spliced or data corrupted.

### Exercise 4 — How Strong ETag Helps

A client holds a v7 prefix and strong ETag `"v7"`. Which conditional header pairs with `Range` to resume only if the version still matches?

**Answer:** `If-Range: "v7"`. The server processes Range if the selected representation still matches the validator; otherwise, it ignores Range and typically returns full `200`.

### Exercise 5 — Version Changes Between Requests

A client holds 400 bytes of v7 while the server now only has v8. The client sends `Range: bytes=400-` and `If-Range: "v7"` and receives full `200` v8. May it append onto the v7 file?

**Answer:** **No.** `200` must be treated as a new full representation; overwrite the v7 temp file and update the validator.

### Exercise 6 — `206` of the Same Version

Server v7 is 1,000 bytes long and returns `Content-Range: bytes 400-999/1000`. How many bytes must the single-range response body carry?

**Answer:** **600 bytes**, since `999 - 400 + 1 = 600`.

### Exercise 7 — Off-by-One Duplicate Byte

A client saved bytes 0–399, sent `Range: bytes=399-`, and appended the entire body. What went wrong?

**Answer:** Byte 399 was duplicated, yielding a longer/corrupted file. Compute offset 400 accurately or use an overlap-aware algorithm writing at exact positions.

### Exercise 8 — Unexpected Response Start

A client requested `bytes=400-` yet received `206` with `Content-Range: bytes 300-999/1000`. Should it append the body?

**Answer:** Never append blindly. The returned start does not match the needed offset; a simple sequential downloader should reject it or handle overlap deliberately with verification.

### Exercise 9 — `Content-Length` and Total

A `206` has `Content-Length: 600` and `Content-Range: bytes 400-999/1000`. What is the size of the selected representation?

**Answer:** **1,000 bytes**. `600` is only the byte length of the current response content.

### Exercise 10 — Does `416` Confirm Completion?

A client holds 1,000 local bytes, and the server returns `416` with `Content-Range: bytes */1000`. Is the local file guaranteed valid?

**Answer:** No. You must still verify strong ETag, content coding/variant, byte coverage, checksum, and file durability.

### Exercise 11 — Truncated File

A client saved 1,000 bytes, and the server now reports `Content-Range: bytes */800` in a `416`. Can it chop off the last 200 local bytes and treat it as the new file?

**Answer:** No. File content may have changed completely, not just shrunk; verify validators and re-download the proper representation.

### Exercise 12 — Weak ETag

The initial response had `ETag: W/"v7"`. May the client send `If-Range: W/"v7"`?

**Answer:** **No.** Clients must not generate `If-Range` containing a weak entity-tag. Use a strong validator or another verification/version mechanism.

### Exercise 13 — Must an ETag Be MD5?

Object storage returns `ETag: "generation-7"`. Is that the MD5 digest of the whole file?

**Answer:** No. ETags are **opaque validators**; there is no universal rule that an ETag is MD5. In particular, multipart-uploaded object ETags often do not match the MD5 of the full bytes.

### Exercise 14 — Two Versions of Equal Length

Files v7 and v8 are both 16 bytes with different content. A poorly designed strong ETag uses only size, giving both `"size-16"`. What can happen?

**Answer:** Clients/caches can splice slices across two different versions. This is an **insufficiently strong validator** and must be replaced with an immutable version ID or proper digest.

### Exercise 15 — One-Second `Last-Modified`

A file is edited twice within the same second, preserving the exact same one-second timestamp. Is that date guaranteed to be a strong validator for `If-Range`?

**Answer:** No. The timestamp cannot distinguish the two byte versions. Prefer a strong ETag or restart when no strong date validator exists.

### Exercise 16 — `If-None-Match` and Incomplete Files

A client has only 400 bytes, sends `If-None-Match: "v7"`, and gets `304`. Did it obtain the missing 600 bytes?

**Answer:** No. `304` carries no response content; `If-None-Match` does not replace `If-Range` in an algorithm fetching missing slices.

### Exercise 17 — `If-Match` vs. `If-Range`

A client sends `Range` + `If-Match: "v7"`, the server holds v8, and returns `412`. How does an `If-Range` mismatch differ?

**Answer:** `If-Match` is a precondition that can yield **`412`**. A mismatched `If-Range` causes the server to **ignore Range**, typically returning full `200` so the client restarts in a single request.

### Exercise 18 — Suffix Range

On a 1,000-byte file, what does `Range: bytes=-200` mean?

**Answer:** **The last 200 bytes**, offsets 800–999. It does not mean "from offset 200."

### Exercise 19 — Empty File

A 0-byte file; client requests `Range: bytes=0-0`. Can the server return `206` with `Content-Range: bytes 0-0/0`?

**Answer:** No. Byte 0 does not exist in an empty representation; the server can ignore Range and return empty `200`, or return `416` where appropriate.

### Exercise 20 — Only `Accept-Ranges`

A server sends `Accept-Ranges: bytes`. Can we be certain every subsequent Range GET returns `206`?

**Answer:** No. The server may ignore Range, `If-Range` may mismatch, the Range may be unsatisfiable, or auth/preconditions may yield another status.

### Exercise 21 — Gzip After Identity

A client saved 400 identity bytes, yet the next response is a `206` of the gzip representation. Should it splice at offset 400?

**Answer:** No. Byte ranges count bytes of the **selected representation**, and gzip bytes differ from identity bytes. Keep coding/validators consistent or restart.

### Exercise 22 — ZIP and HTTP Gzip

A response has `Content-Type: application/zip` and no `Content-Encoding`. Does HTTP automatically compress it with gzip again?

**Answer:** No. ZIP is a file format, not HTTP `Content-Encoding: gzip`.

### Exercise 23 — Partial Hash vs. Full-File Hash

A client receives a 600-byte `206` and computes SHA-256 of those **600 response-content bytes**. Can it compare directly against the expected SHA-256 of the 1,000-byte file?

**Answer:** No. The two digests cover **different byte sets**. Hash the full assembled file or use chunk hashes scoped properly in a manifest.

### Exercise 24 — `Content-Digest` and `Repr-Digest`

Why doesn't `Content-Digest` on a `206` automatically prove the entire selected representation is valid?

**Answer:** `Content-Digest` covers the **current message content**, which can be a single slice or a multipart body. `Repr-Digest` per RFC 9530 pertains to the representation, yet still requires confirming the variant and trusting the digest source.

### Exercise 25 — SHA-256 from an Untrusted Source

An attacker replaces both the file and the SHA-256 inside an unsigned manifest. The client sees matching hashes. Does that authenticate the real publisher?

**Answer:** No. Matching hashes only show internal consistency; authenticating the source requires a trust model and, where appropriate, **digital signatures or authenticated manifests**.

### Exercise 26 — `abc` Test Vector

Why does `printf 'abc' | sha256sum` differ from `echo abc | sha256sum` on many shells?

**Answer:** `echo` typically appends a newline. The hash of the **three bytes `abc`** differs from the hash of the **four bytes `abc\n`**.

### Exercise 27 — Can Chunk Hashes Be Concatenated?

A client has SHA-256 of chunk A and SHA-256 of chunk B. Does concatenating those two hex strings yield the SHA-256 of file A+B?

**Answer:** No. You must hash **bytes A followed by bytes B** or follow a contracted Merkle-tree specification. Hashing digests is not hashing the original data.

### Exercise 28 — Sparse File

A parallel downloader wrote bytes 750–999 first, making file length reach 1,000, while bytes 250–499 were never received. Is the file complete?

**Answer:** **No.** Track byte coverage/chunk bitmaps; file length alone never proves every offset holds valid bytes.

### Exercise 29 — Crash After Writing, Before Metadata

Metadata records `verifiedPrefixBytes=400`, while the temp file has 450 bytes after a crash. Should resumption immediately start at 450?

**Answer:** No. Only 400 bytes have a trusted checkpoint. Truncate the tail or verify those extra 50 bytes per contract before using them.

### Exercise 30 — Checkpoint Before Flush

The app updates state to 600 verified bytes, yet only 400 bytes reached durable disk storage before power loss. What is the problem?

**Answer:** Metadata **over-promised relative to bytes actually on disk**. Always write/sync data first, update checkpoint afterward, and implement filesystem-aware recovery.

### Exercise 31 — Truncated `206` Stream

Headers claim a 600-byte body, yet the client writes only 250 bytes before connection reset. Should checkpoint jump from 400 → 1000?

**Answer:** No. Count only bytes **received, written, and verified**; if those 250 bytes are valid and safely checkpointed, the next offset can be 650, not 1000.

### Exercise 32 — CDN Serves Partials from Different Versions

A CDN holds slice 0–399 of v7 and slice 400–999 of v8. Can they be combined just because URL and total length match?

**Answer:** No. Caches may combine partial responses only under HTTP caching rules and **matching selected representation/validators**.

### Exercise 33 — Redirect to Signed URL

An API returns `302` to storage whose ETag differs from origin. May the client trust the `302`'s ETag when splicing bytes from the final response?

**Answer:** Not automatically. Check the **final response**, storage object version, `Range`/`If-Range` forwarding behavior, and trust policy.

### Exercise 34 — JSON Error Body Inside a Binary File

A token expired and the server returns `401` with JSON error details. A downloader appends every response body into `.part`. What happens?

**Answer:** The file becomes polluted with JSON and corrupted. **Always check status before writing** and handle authentication separately.

### Exercise 35 — Publishing Before Checking Digest

A downloader reaches 1,000 bytes yet has not verified the expected SHA-256. Should it rename into `completed` if the contract requires a checksum?

**Answer:** **No.** Commit only when byte count, coverage, version, checksum, and durability requirements all PASS.

### Exercise 36 — Huge Range Causing Overflow

A server receives `Range: bytes=999999999999999999999999999-` and parses it into `int`. What is the risk?

**Answer:** Overflow, wrong seeks, crashes, or huge allocations. Use a safe HTTP parser, enforce numeric bounds, and limit resource consumption.

### Exercise 37 — User Unauthorized for One Byte

An unauthorized user who knows an ETag sends `Range: bytes=0-0`. May one byte be returned?

**Answer:** No. Authentication and object-level authorization must govern the **entire resource**, including Range requests and `416` metadata.

### Exercise 38 — No HTTP Status Received

The TLS handshake fails right away. Can the client assert the server returned `500` or `416`?

**Answer:** No. That is a **transport failure with no final HTTP response**. Handle retries and telemetry separately.

### Exercise 39 — Server Lacks Range Support

A client sends `Range: bytes=400-` and repeatedly receives full `200`. Should it retry Range forever?

**Answer:** No. `200` is a full representation; fall back to downloading from scratch or switch to a versioned-chunk protocol if needed.

### Exercise 40 — HTTP Error vs. Valid Checksum

A client computes SHA-256 of a `200` body and it matches the expected digest, yet the caller was unauthorized for that resource. Does a valid hash make serving the file proper?

**Answer:** No. **Integrity never replaces authorization.** The server must still enforce permissions, and clients must obey access policies.

## 16. Checklist for Reliable Partial Re-Download Design

| Question | Implementation requirement |
|---|---|
| Does the resource have a clear identity? | URI/object ID and tenant/principal permissions verified. |
| Is the selected representation stable? | Content type, coding, and variant remain consistent across requests. |
| Is there a strong validator for byte-accurate resume? | Strong ETag or equivalent versioning/integrity mechanism. |
| Does the ETag genuinely represent bytes/version? | Never fake strong ETags from size or filename. |
| What if only a weak ETag exists? | Never build `If-Range` from `W/"..."`. |
| If using date-based `If-Range`? | No entity-tag present, date is a strong validator, server exact-matches properly. |
| Does the client know the first missing byte? | Offset based on verified prefix, never socket count. |
| Are `Range` bounds 0-based and inclusive? | `0-99` = 100 bytes; `N-` starts after `N`-byte prefix. |
| Sends `If-Range` when an eligible validator exists? | Triggers full fallback when representation changes. |
| Handles `206` separately from `200`? | `206` validates `Content-Range`; `200` replaces, never appends. |
| Checks `Content-Range` position and total? | Verifies first/end/total and actual received byte count. |
| Multi-range has a MIME parser? | Never saves raw `multipart/byteranges` as a binary file. |
| Handles `304`/`412` from preconditions? | Never treats them as missing byte payloads. |
| Handles `416` properly? | Compares size, coverage, validator, integrity; never auto-declares done. |
| Has fallback when server ignores Range? | Full download; never loops Range forever. |
| Does the HTTP client auto-decompress? | Offsets must align with the selected representation's bytes. |
| Are `Vary`/content negotiation consistent? | Never mixes identity/gzip or differing media/language variants. |
| Have a trusted expected digest? | When integrity is needed, hash exact representation with clear trust model. |
| Distinguished `Content-Digest` from `Repr-Digest`? | Checks message content vs. representation per RFC 9530. |
| Verifies per-chunk digests in parallel downloads? | Each chunk bound to exact offset, length, version, and checksum. |
| Tracks coverage bitmaps/checkpoints? | Never relies on file length alone for sparse files. |
| Uses isolated temp files and crash recovery? | Durable bytes before checkpointing; safe recovery. |
| Uses atomic commit where supported? | Renames/publishes only completed and verified files. |
| Caps size, RAM, and disk quotas? | Never allocates unboundedly from headers/Range values. |
| Enforces auth before Range/HEAD/`416` metadata? | Never leaks private bytes or file sizes. |
| Appropriate cache policies? | Isolates tenants/versions; uses `private`/`no-store` as needed. |
| Validates redirects and final URLs? | Never sends credentials to untrusted hosts; matches final origin ETag/version. |
| Tested end-to-end through CDNs/proxies? | Consistent status/`Content-Range`/ETag/coding end-to-end. |
| Fault-injection tests for network drops and disk full? | Checkpoints only bytes actually persisted and verified. |
| Retry budgets, timeouts, and cancellation? | Prevents infinite loops and resource exhaustion. |
| Safe logging? | Logs measured request ID/status/offsets without secrets or file data. |
| Tests equal-length files with differing content? | Detects version mismatch via validator/digest. |
| Authenticates manifest source when needed? | Digital signatures or trusted channels, not bare hash matching. |

## Summary

**Partial re-downloading is more than sending `Range` and appending bytes.** Clients must know **which exact bytes are saved**, **which selected representation** they belong to, whether the server still serves **the same version**, and whether incoming bytes sit at the **right offset**. When the server honors Range and the validator matches, `206 Partial Content` with `Content-Range` delivers the missing slice. When the representation changes or Range is ignored, `200 OK` must be treated as a **full response**, never appended. `416` never proves file completeness by itself.

**Strong ETag/`If-Range` guards version-consistent splicing; checksums/digests verify integrity over designated bytes.** Never equate ETags with MD5/SHA-256, never use a partial `Content-Digest` as the whole-file hash, and never treat an untrusted digest as proof of publisher authenticity. When authenticity is required, verify manifest signatures.

**A finished file must pass both HTTP and storage checks:** valid status, complete range coverage, consistent content coding, verified byte count and digest, durable temp writes, and atomic commit. Enforce permissions, variant-aware caching, safe redirects/CDNs, and distinct handling for network failures lacking an HTTP status.

**Reference standards:** RFC 9110 (*HTTP Semantics*: `Range`, `Content-Range`, `If-Range`, `ETag`, preconditions, `206`, and `416`); RFC 9111 (*HTTP Caching*: validation, partial content, and combining responses); RFC 9530 (*Digest Fields*: `Content-Digest`, `Repr-Digest`); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 2046 (*MIME multipart syntax*). RFC 7233 is the historical range-request document, whose HTTP semantics now reside in RFC 9110. When using Spring MVC, Java `HttpClient`, `curl`, CDNs, and object storage, always test against the **exact deployed versions and actual selected representations**.
