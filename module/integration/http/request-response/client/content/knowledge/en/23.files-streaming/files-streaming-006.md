# Range Requests, Resuming Downloads, and Resource Version Verification

An integration service needs to download a 4 GiB report file from a partner. After 3.2 GiB has been downloaded, the connection resets. Restarting from byte 0 wastes bandwidth and time; however, appending the rest onto the old file **without verifying the resource version** can produce a file made of yesterday's report head and today's report tail. The file still has a size of 4 GiB yet **is not any valid version**.

HTTP lets a client request part of a representation using `Range`, receive `206 Partial Content` with `Content-Range`, and verify the version with `ETag`/`If-Range`. However, `Range` by itself does not make resuming automatically safe. The client must also manage checkpoints, content coding, sizes, checksums, connections, deadlines, retries, and atomic file operations.

This lesson belongs to the **Files and streaming** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module, focusing on designing reliable HTTP clients from URIs, headers, methods, and responses to timeouts, retries, connection management, security, and network fault testing. We will learn how to **resume exactly the missing portion of the same resource version**, practice with Java JDK `HttpClient` and Spring `RestClient`/`WebClient`, and simulate a file changing between two HTTP attempts.

> **Most important invariant:** Append data to the temporary file only when the response genuinely contains **the exact requested byte range of the same representation**, backed by an appropriate strong validator. If the server returns the whole file or the version changed, you must **restart from byte 0 into a new temporary file**, never append.

All `*.example` hosts, hashes, ETags, sizes, and durations in this lesson are illustrative. Size limits, timeouts, and download directories must be tuned to your API contract and system resource budgets.

## 1. What Problem Does a Range Request Solve?

Downloading a file with a regular GET:

```http
GET /v1/exports/orders-2026-12.csv HTTP/1.1
Host: files.partner.example
Accept-Encoding: identity
```

The server returns the body of the entire representation. If the connection drops after 800 MiB of a 1 GiB file, the client may want to fetch only the remaining 224 MiB via a new request instead of re-downloading everything.

```mermaid
sequenceDiagram
    participant C as Download client
    participant S as File API
    participant D as Local storage
    C->>S: GET /exports/report.csv
    S-->>C: 200, ETag "rev-42", total 1 GiB
    S->>D: (conceptual) Does not write directly; client writes
    Note over C,D: Client has written 800 MiB to .part
    S--xC: Socket closes mid-body
    C->>D: Read checkpoint (offset + strong ETag)
    C->>S: GET Range: bytes=838860800-, If-Range: "rev-42"
    S-->>C: 206, Content-Range: bytes 838860800-1073741823/1073741824
    C->>D: Append exact 224 MiB; verify integrity
    Note over C,D: Rename .part to completed file
```

*Note:* The arrow between the server and storage in the diagram only illustrates the data flow written to disk by the client; the server has no permission to write directly to local files.

### When Is Range Appropriate?

- Downloading large files: CSV exports, backups, media, or binary artifacts.
- Recovering after network drops or process restarts.
- Reading a slice of a large file when reliable byte offset indices exist.
- Downloading multiple independent parts, then assembling with integrity checks.
- Reducing re-download traffic over slow or metered-by-byte networks.

Range is not suitable for every response: SSE, continuously generated NDJSON, dynamic unversioned output, multipart uploads, and server-generated streams without random access require different protocols. HTTP Range is an **optional** feature; a server may ignore it even when the client sends a valid request. <https://www.rfc-editor.org/rfc/rfc9110#section-14>

## 2. `Range: bytes=...` Syntax and 0-Based Offsets

Byte ranges use **0-based offsets, with both start and end inclusive**. If an entire resource is `N` bytes long, the last byte has offset `N-1`.

| Request header | Meaning for a 1,000-byte file |
| --- | --- |
| `Range: bytes=0-99` | First 100 bytes, offsets 0…99 |
| `Range: bytes=100-199` | Next 100 bytes |
| `Range: bytes=700-` | From offset 700 to the end (300 bytes) |
| `Range: bytes=-200` | Last 200 bytes |
| `Range: bytes=0-0` | Only the first byte |
| `Range: bytes=0-99,200-299` | Two separate ranges; response may be `multipart/byteranges` |
| `Range: bytes=1000-` | Beyond end of 1,000-byte file: unsatisfiable, usually `416` |

How to calculate the byte count of a range:

```text
start = 700
end   = 999
length = end - start + 1 = 300 bytes
```

The `+1` is critical. If code computes `end - start`, the assembled file will miss a byte at the boundary; if it repeats the byte before the offset, the file will have duplicate bytes.

### Distinguishing Prefix, Suffix, and Open-Ended Ranges

```http
Range: bytes=4096-
```

Requests from the 4,097th byte in everyday counting—i.e., **offset 4096** in programming—through the end of the representation. This is the right form for resuming.

```http
Range: bytes=-4096
```

Requests the last 4,096 bytes, **not** from offset 4096 onward. Confusing these two forms can corrupt or mis-append files.

### Range Applies to the `GET` Method

RFC 9110 defines Range for `GET`. Do not use `Range` as a generic mechanism for POST/PATCH/uploads; resumable uploads typically have dedicated APIs (upload sessions, contract-specific `Content-Range`, tus, or object-store multipart uploads).

Multiple ranges in a single request complicate parsers and may be rejected by servers to mitigate request amplification. For sequential resuming, **a single range** is all you need.

## 3. Understand `200`, `206`, `416`, and `Content-Range`

Do not just check “status is 2xx” and append data to the file. Each status dictates a distinct handling path.

| HTTP status | Common situation | What must the resuming client do? |
| --- | --- | --- |
| `200 OK` | Server returns the **entire representation**, ignored Range or validator changed | Do not append; reset checkpoint, write again from byte 0 into a new temp file |
| `206 Partial Content` | Server accepted Range | Verify `Content-Range`, validator, coding, and count actual bytes before appending |
| `416 Range Not Satisfiable` | Offset lies outside current representation or Range unsatisfiable | Inspect `Content-Range: bytes */N` if present; reconcile checkpoint, **never assume already complete** |
| `304 Not Modified` | Conditional GET for cache; carries no new body | Do not append; re-check conditional header logic |
| `412 Precondition Failed` | `If-Match`/explicit precondition failed | Do not append; resolve version conflict, possibly restart |
| `301/302/307/308` | Resource moved URL | Never automatically forward `Authorization` or append across unapproved URLs |
| `404/410` | Resource missing or deleted | Stop or handle export TTL per contract |
| `429/503` | Throttling / temporary error | Bounded retry per deadline and `Retry-After`, preserving identity/version |
| `500/502/504` | Server/proxy error | Never treat error response body as file data; classify and preserve checkpoint safely |

### Valid `206` Response

Suppose a file has `N=10,000` bytes and the client already saved the first 4,000 bytes:

```http
GET /v1/exports/report.bin HTTP/1.1
Host: files.partner.example
Range: bytes=4000-
If-Range: "export-v17"
Accept-Encoding: identity
```

Server responds:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 4000-9999/10000
Content-Length: 6000
ETag: "export-v17"
Accept-Ranges: bytes

<6000 bytes at offsets 4000…9999>
```

The client appends only if:

1. Response is strictly `206` and the range unit is `bytes`.
2. `first-pos = 4000` equals the requested offset.
3. `last-pos ≥ first-pos`, `last-pos < total`.
4. `total` matches the representation's checkpoint (when `total` is known).
5. Response is not `multipart/byteranges` when the client supports only a single range.
6. Content coding matches (so offsets align) and version does not conflict.
7. **Actual bytes received** equal `last - first + 1`, and stay within disk/response budgets.

`Content-Length` enables failing fast, **but does not replace counting actual bytes** and must never be confused with total file size.

### A `416` Response Does Not Prove the File Is Complete

If the client has 10,000 bytes and sends:

```http
Range: bytes=10000-
```

The server may reply:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */10000
```

This *suggests* the offset equals the current length, but does not guarantee the 10,000 local bytes belong to **the same version**. Conclude the file is complete only when a strong validator matches the checkpoint, data length matches, and required integrity checks pass. If the validator is missing/changed or the 416 response is ambiguous, refresh metadata or re-download.

### `Accept-Ranges` Is Only an Advertisement Signal

`Accept-Ranges: bytes` indicates the server advertises byte-range support; it may be omitted even when the server supports ranges. Conversely, its presence **does not guarantee** the next request will return 206: server, cache, file state, or configuration can change. File assembly decisions must be driven by the **actual response**.

## 4. `Content-Range` Is Positional Proof, Not Decorative Info

For a single-range `206`:

```text
Content-Range: bytes 700-999/1000
                       ^   ^   ^
                       |   |   └── total representation length
                       |   └────── inclusive end offset
                       └────────── inclusive start offset
```

Cases to reject when attempting to append:

| Received header | Why it cannot be appended |
| --- | --- |
| `bytes 800-999/1000` when requesting from 700 | Missing bytes 700…799 |
| `bytes 650-999/1000` when requesting from 700 | Overlap; appending raw body duplicates data |
| `bytes 700-1000/1000` | End offset ≥ total: invalid value |
| `bytes 900-800/1000` | End smaller than start |
| `items 700-999/1000` | Unsupported range unit |
| `bytes 700-999/*` | Total unknown; accept only if policy supports it, cannot verify completion by length |
| Missing `Content-Range` in single `206` | No position to append safely |
| `multipart/byteranges` body | Needs dedicated multipart parser; never append raw body |

Some `206` responses may return **fewer bytes than requested** (e.g., the server caps a slice or total length is unknown). Inspect the actual `Content-Range` and update the checkpoint by **confirmed bytes** rather than assuming every 206 finishes the remainder. After receiving a valid slice, the client can issue the next range request within its deadline/budget.

### Avoid Overflow and Loose Parsers

Because `Content-Range` comes from upstream, parse it safely:

- Accept only supported syntax and range units; never `String.split` and index unchecked arrays.
- Parse numbers as `long` and catch `NumberFormatException` (huge numbers, negatives, stray chars).
- Check `start ≥ 0`, `end ≥ start`, and `total > end` when total is known.
- Compute `length = end - start + 1` after validation to avoid overflow.
- Bound total size, part length, and total downloaded bytes per contract and storage budget.
- Never use a response offset to seek into an arbitrary path supplied by URL or headers.

A `206` with a syntactically valid `Content-Range` whose ETag differs from the checkpoint is still invalid to append. **Right position and right version are two independent requirements.**

## 5. Strong ETags, Weak ETags, and `If-Range`

A downloadable resource can change between attempts. HTTP provides an **entity tag (ETag)** so servers can identify representation versions. An ETag is a validator, **not guaranteed to be a content hash**.

```http
HTTP/1.1 200 OK
ETag: "blob-v42"
Last-Modified: Fri, 11 Dec 2026 02:00:00 GMT
Content-Length: 10000000
Accept-Ranges: bytes
```

- **Strong ETag:** typically looks like `"blob-v42"`, without the `W/` prefix. Used for byte-for-byte comparison of the selected representation under HTTP semantics.
- **Weak ETag:** `W/"blob-v42"`, indicating semantic equivalence but **not guaranteed identical bytes**; never use in `If-Range`.
- **Last-Modified:** server timestamp; may lack resolution to distinguish two updates within the same second; use in `If-Range` only when it qualifies as a **strong validator** under RFC 9110 rules.

```mermaid
flowchart TD
    A["Partial file with N bytes written"] --> B{"Strong ETag saved with partial?"}
    B -->|No| C["Do not resume blindly; download fresh or run alternative verification flow"]
    B -->|Yes| D["GET Range bytes=N- and If-Range: strong ETag"]
    D --> E{"HTTP status?"}
    E -->|206| F["Validate Content-Range, validator, coding, body length"]
    E -->|200| G["Representation changed or Range ignored"]
    E -->|416| H["Check total length + validator/integrity"]
    E -->|Other| I["Classify error, preserve checkpoint safely"]
    F -->|Pass| J["Append, update checkpoint, verify completion"]
    F -->|Fail| G
    G --> K["Discard/retire old partial, start fresh download from 0"]
```

### `If-Range` Solves the Race Between `HEAD` and `GET`

Unsafe sequence:

1. Send `HEAD`, receive `ETag: "v42"`.
2. Next send `GET` with `Range: bytes=N-` **without binding a validator**.
3. Server updates representation to `"v43"` between the two requests.
4. Client appends the tail of v43 onto the head of v42.

Solution:

```http
GET /v1/artifacts/build-42.zip HTTP/1.1
Range: bytes=5242880-
If-Range: "v42"
Accept-Encoding: identity
```

If the selected representation is unchanged by **strong comparison**, the server may return `206`. If it does not match, the server **ignores `Range`** and typically returns `200` with the **full new representation**, rather than `412`. Seeing `200`, the client must **truncate/restart** and never append. <https://www.rfc-editor.org/rfc/rfc9110#section-13.1.5>

RFC 9110 forbids sending `If-Range` with a weak ETag. For HTTP-date, clients must also not use it unless **no ETag is present** and the date is a strong validator in the HTTP sense. In practice, for downloads where integrity matters, **prefer strong ETags** and restart when no sufficiently strong validator exists.

### Comparing `If-Range`, `If-Match`, and `If-None-Match`

| Header | Intent | When condition fails |
| --- | --- | --- |
| `Range` | Fetch a slice of the representation | May be ignored → `200` |
| `If-Range` + `Range` | If same version fetch slice; if changed fetch whole file | Ignores `Range` → `200` |
| `If-Match` + `Range` | Fetch data only if ETag matches; do not want new version | Usually returns `412` on mismatch |
| `If-None-Match` | Cache revalidation, usually returns `304` if unchanged | Not the primary mechanism for appending bytes |
| `If-Unmodified-Since` + `Range` | Timestamp guard to block if resource changed | Usually `412` if modified |

**Do not send all conditional headers at once just to feel “safer”.** Design around your goal: `If-Range` is convenient when allowing the server to return the new version; `If-Match` fits when the caller demands the exact prior version or must fail.


## 6. Ranges Apply to Representation Bytes: Beware `Content-Encoding`

This is one of the easiest ways to corrupt a resumed file. `Range: bytes=...` references the **selected representation data**, which may be compressed via `Content-Encoding`. If the client writes **decompressed bytes** to disk yet asks the next request for an offset in **compressed bytes**, the two coordinate systems no longer align.

Example:

```text
Original JSON file:        12 MiB (identity representation)
Gzip representation:       1.3 MiB
Client receives gzip, auto-decompresses, writes 5 MiB to .part
Next request sends Range: bytes=5242880-  (wrong if server selects gzip)
                                      ^ offset exceeds gzip size!
```

Under HTTP semantics, `Range` applies to the **selected representation**, including any chosen content coding. If the server compresses dynamically, bytes can change if gzip settings or ETags change even when business content is identical.

### Simplest Approach for Resumable Binary Downloads

- Send `Accept-Encoding: identity`.
- Verify the response has **`Content-Encoding` absent or `identity`** (reject gzip/br when storing raw files by identity offsets).
- Write **the exact bytes** provided by the HTTP stack after removing HTTP transfer framing, running **no** extra decoder on them.
- When saving a checkpoint, record the coding policy and resource identity.
- With Java clients/connectors that perform transparent decompression, **verify actual behavior via tests**. Never assume omitting or setting one request header always disables decoders or forces server compliance.
- If the upstream mandates gzip/br, adopt an explicit design: store the encoded representation and resume by encoded byte offsets if supported by the contract, or **restart downloads**/use a provider-specific resumable protocol. Never directly stitch decompressed gzip slices using encoded offsets.

```http
GET /v1/artifacts/report.csv HTTP/1.1
Host: files.partner.example
Accept-Encoding: identity
Range: bytes=8388608-
If-Range: "identity-v18"
```

When CDNs, reverse proxies, or HTTP caches sit in the path, check `Vary: Accept-Encoding` and confirm ETags distinguish variants properly. Compressed and uncompressed representations must have **distinct strong ETags**. A server reusing the same strong ETag across different byte sequences when content coding changes violates HTTP validator semantics; the client should still defend itself by verifying coding, length, and actual bytes received.

### `Content-Length` Is Not Total Length

In a single-range `206`:
- `Content-Length` usually equals **the byte count of this partial response body**, e.g., 2 MiB.
- `Content-Range: bytes 8388608-10485759/10485760` states **the total representation is 10 MiB**.
- A `.part` file holding 8 MiB must append only 2 MiB and verify a total of 10 MiB; never use `Content-Length=2 MiB` to overwrite expected total.

In HTTP/2 and HTTP/3, transport framing changes, yet clients must still distinguish representation content coding, HTTP metadata, and byte offsets.

## 7. Checkpoints: What Must Be Stored So Resuming Never Mixes Versions?

A lone `download.part` file is insufficient. The client needs to know **which resource/representation the existing bytes belong to** and how much was durably written.

Example logical checkpoint:

```json
{
  "downloadId": "d-42",
  "source": "https://files.partner.example/v1/artifacts/report-v17.bin",
  "tenant": "t-42",
  "representation": {
    "method": "GET",
    "contentCoding": "identity",
    "strongETag": "\"release-17\"",
    "expectedTotalBytes": 1073741824
  },
  "local": {
    "partialFile": "/var/lib/app/downloads/d-42.part",
    "committedBytes": 838860800,
    "state": "PARTIAL"
  },
  "integrity": {
    "expectedSha256": null
  }
}
```

These values are illustrative. In real implementations, checkpoints are **trusted internal data**, never deriving file paths from external responses. Distinguish:

| Field | Why needed |
| --- | --- |
| Logical download/operation ID | One task may span multiple HTTP attempts |
| Normalized source URI / resource key | Prevents stitching bytes from two different URLs/resources |
| Tenant/provider/credential context | Prevents cross-tenant downloads and access-control leaks |
| Strong ETag or sufficiently strong validator | Proves ranges belong to the same version |
| Content coding / variant identity | Byte offsets must be measured on the same representation |
| Expected total bytes | Bounds disk, detects server length changes or 416 |
| Committed offset | Last byte written **and confirmed**; next attempt requests from here |
| Partial path and file identity | Prevents path traversal, symlinks, and writing wrong target |
| Expected SHA-256/manifest if available | Independent integrity check beyond ETag |
| State/attempts/deadline | Supports restarts, retry budgets, and cleanup |

### Physical File Size Does Not Always Equal Committed Bytes

If the process crashes mid-append, `Files.size(part)` can exceed the checkpoint's `committedBytes`. Never blindly use the file size as the next offset. Resume only from the **committed prefix**; any unconfirmed tail may need truncation.

Durable workflow per chunk/segment:

1. Download the range into a **temporary segment file**, cap bytes, and verify `Content-Range`, ETag, and body length.
2. Write the segment to the `.part` file at the **expected offset**, or assemble under a locked write region.
3. Flush/sync data per durability requirements (e.g., `FileChannel.force(true)`).
4. Write the checkpoint with the updated `committedBytes` via **atomic replace** (on the same filesystem where supported); sync metadata as needed.
5. On a crash before checkpoint commit, truncate the `.part` tail back to the committed offset on startup before retrying.
6. On a crash after checkpoint commit where file bytes are missing or inconsistent, detect and **refuse to resume**; mark checkpoint corrupt or restart cleanly.

Order matters: **data first, checkpoint second**, while still needing recovery logic for crashes between the two steps. Never mark bytes received off the wire as committed before they are actually written to disk.

### A Simple State Machine

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> FETCHING: first GET
    FETCHING --> PARTIAL: network drop or checkpoint needed
    PARTIAL --> VALIDATING: restart / resume
    VALIDATING --> FETCHING: strong ETag and offset valid
    VALIDATING --> RESTART: validator changed / 200 / wrong coding
    RESTART --> FETCHING: new file, offset=0
    FETCHING --> VERIFYING: received expected total bytes
    VERIFYING --> COMPLETE: checksum/durability pass
    VERIFYING --> FAILED: checksum/body error
    PARTIAL --> EXPIRED: retention/TTL expired
    FAILED --> RESTART: clean retry per policy
    COMPLETE --> [*]
    EXPIRED --> [*]
```

**Never** transition `PARTIAL → COMPLETE` just because `416` returned a total equal to local size, or because response headers announced the expected length when the body was truncated. `COMPLETE` requires proof over **the actual written data**.

## 8. Algorithms for Fresh Downloads and Safe Resumes

A download has two closely related flows with different preconditions.

### 8.1. Fresh Download from Byte 0

1. Create `downloadId` and a private temp directory/file, guarding against symlinks/overwrites; lock the operation.
2. Verify HTTPS URI / approved host, account authorization, disk quota, response cap, and deadline.
3. Send `GET` with `Accept-Encoding: identity`, typically omitting `Range` on the first request. Disable automatic redirects, or follow only strictly validated redirects.
4. If status is not a valid `200`, handle separately; never write error bodies to the file.
5. Read `ETag`, length/representation metadata, and coding; if no strong validator exists, follow policy: you can still download the **whole** file, **without promising safe resume** after interruptions.
6. Stream the body to the temp file, counting actual bytes, bounding total/disk quota, and updating checkpoints at committed intervals.
7. If EOF arrives short of expected length, keep `PARTIAL`; if exceeding cap or metadata mismatches, abort.
8. Once EOF and total/length pass, verify digest/manifest (if present), sync, and atomically rename to the final artifact.

If an initial chunked response has no known total, it can be downloaded in full and marked `COMPLETE` when the stream ends cleanly **per policy and integrity checks**; you cannot plan an offset-verified resume against an unknown total unless the server provides suitable validators/metadata.

### 8.2. Resuming from Committed Offset N

1. Load the checkpoint and file; verify provider/tenant/URI/variant and `PARTIAL` state.
2. Lock the download so two workers never append to the same file.
3. If physical file size differs from committed offset, truncate the uncommitted tail (per recovery policy) or mark the checkpoint corrupt.
4. If `N=0`, take the fresh-download path. If `N=total`, verify checksum/metadata and finalize or revalidate; do not send an out-of-bounds `Range` and blindly assume `416` means success.
5. Only when a saved **strong validator** exists, send:
   - `Range: bytes=N-`;
   - `If-Range: "<strong-etag>"` (preserving the opaque tag verbatim);
   - `Accept-Encoding: identity`.
6. On `206`, **validate** `Content-Range`/total/ETag/coding/response length and write to a quota-bounded segment file.
7. Commit the segment and checkpoint; if still below total, loop from the new offset within the deadline.
8. On `200`, **discard/retire the old partial version**, downloading anew from 0; never append `200`.
9. On `416`, reconcile total and validator/integrity. Without sufficient proof, restart fresh or error out.
10. Once all bytes arrive, verify the whole-file digest or signature (if provided by the API) and atomically move to the final file.

```mermaid
flowchart TD
    A["Load checkpoint N + strong ETag"] --> B{"N and committed file valid?"}
    B -->|No| C["Report corrupt or clean restart"]
    B -->|Yes, N = total| D["Verify hash + finalize/revalidate"]
    B -->|Yes, N < total| E["GET Range N-, If-Range ETag, identity"]
    E --> F{"Status?"}
    F -->|206| G{"Content-Range, ETag, coding, total, length valid?"}
    G -->|Yes| H["Stage segment, verify, append + atomic checkpoint"]
    H --> I{"Reached total?"}
    I -->|No| E
    I -->|Yes| D
    G -->|No| C
    F -->|200| C
    F -->|416| J["Do not auto-complete; reconcile version/length"]
    J --> D
    F -->|Other error| K["Bounded retry or keep PARTIAL"]
```

### Atomic Rename and Publishing the Artifact

Publish the final file only after `VERIFYING` succeeds. Example:

```java
Files.move(verifiedPart, finalPath,
        StandardCopyOption.ATOMIC_MOVE);
```

Atomic move depends on the filesystem and volume. If `ATOMIC_MOVE` is unsupported (throws `AtomicMoveNotSupportedException`), enforce a clear policy: fail closed or fall back with an explicit publish/manifest mechanism; **never** assume cross-filesystem renames are atomic. Overwriting an existing final file requires its own contract and must not be permitted by default.

### ETag Is Not a Trusted Checksum

A strong ETag guarantees strong comparison **per the representation semantics committed by the server**, preventing mixing different versions. It is **not** guaranteed to be SHA-256, does not detect local disk corruption, does not replace artifact signatures, and does not prove publisher authenticity if endpoints/credentials/URLs are unverified. For software packages, backups, or financial files, verify SHA-256/signatures from a **trusted manifest** upon completion.

## 9. `Content-Length` and File Changes Mid-Transfer: Edge Cases to Design For

| Moment | Symptom | Safe handling |
| --- | --- | --- |
| Before download | `HEAD` reports ETag A, yet `GET` returns ETag B | Never mix metadata A with body B; use metadata from the `GET` response or restart |
| Initial download | HTTP 200 disconnects at 100/300 MiB | Keep `PARTIAL` if strong ETag and committed bytes saved; never report `COMPLETE` |
| Resume | Server returns 206 at exact offset N with same strong ETag | Stage, validate, append while counting bytes |
| Resume | Server returns 206 with `start=N+1` | Reject; never leave a byte gap |
| Resume | Server returns 206 with `start=N-1` | Reject / never blindly append overlapping body |
| Resume | Server returns 200 with a new ETag | Never append; restart at 0 |
| Resume | Server ignores Range despite unchanged ETag and returns 200 | Also never append; restart at 0 |
| Resume | Server returns 416 with `total=local size` | Insufficient proof of `COMPLETE`; verify version/hash/metadata |
| Resume | Server returns 206 with `Content-Encoding=gzip` | Never append onto an identity representation |
| Resume | 206 body shorter than `Content-Range` | Do not commit missing slice; retry from committed offset |
| Resume | Body longer than `Content-Range` | Enforce quota; never append excess bytes |
| Resume | ETag `W/"v42"` | Never send `If-Range` with a weak tag; restart or use another flow |
| Resume | Same ETag v42 but URI changed to another account | Never stitch; different resource identity/context |
| After completion | Digest differs from manifest | Quarantine/delete artifact; report integrity error |
| On app restart | `.part` file larger than checkpoint | Truncate/recover back to committed prefix before requesting more |

**Operational rule:** Never use `Files.size(part)` as the sole basis for choosing `Range` when the file could be altered by another thread/process or unfinished crash recovery.


## 10. JDK `HttpClient`: Resuming a Single Segment with Offset and ETag Verification

The Java 17+ example below illustrates **a single resume attempt from a validated checkpoint**. The method does not initiate new downloads or persist checkpoints to a DB; it returns `ResumeResult` so the orchestrator decides whether to commit the checkpoint, fetch more, restart, or reconcile. Assumptions:

- The `.part` file is managed by the application inside a secure download directory with no concurrent writers.
- The checkpoint has already passed tenant, resource URI, content coding, size, strong ETag, and provider authorization checks.
- The `.part` file size **must equal the committed offset**; if skewed by a crash, the recovery layer already truncated/reconciled before calling.
- `HttpClient` is reused across operations; never create a client per attempt.
- The provider echoes `ETag` in 206 responses. This is a **strict policy of the example**: HTTP does not mandate `ETag` on every 206, so providers that omit it require a different verified validator strategy.

### Strict Model and Parser for `Content-Range`

```java
import java.io.IOException;
import java.net.URI;
import java.nio.file.Path;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

record DownloadCheckpoint(
        URI source, Path partFile, String strongEtag,
        long totalBytes, long committedBytes) {

    DownloadCheckpoint {
        if (source == null || partFile == null || strongEtag == null
                || totalBytes <= 0 || committedBytes <= 0
                || committedBytes >= totalBytes
                || !strongEtag.startsWith("\"")
                || !strongEtag.endsWith("\"")
                || strongEtag.startsWith("W/")) {
            throw new IllegalArgumentException("Unsafe resume checkpoint");
        }
    }
}

record ByteRange(long first, long last, long total) {
    long length() {
        return last - first + 1;
    }
}

final class ContentRanges {
    private static final Pattern SINGLE =
            Pattern.compile("^bytes ([0-9]+)-([0-9]+)/([0-9]+)$");

    static ByteRange parseSingle(String header) throws IOException {
        Matcher matcher = SINGLE.matcher(header);
        if (!matcher.matches()) {
            throw new IOException("Unsupported Content-Range");
        }
        try {
            long first = Long.parseLong(matcher.group(1));
            long last = Long.parseLong(matcher.group(2));
            long total = Long.parseLong(matcher.group(3));
            if (first < 0 || last < first || total <= last) {
                throw new IOException("Invalid byte range boundaries");
            }
            return new ByteRange(first, last, total);
        } catch (NumberFormatException invalid) {
            throw new IOException("Content-Range offset overflow", invalid);
        }
    }
}
```

This parser intentionally accepts only single `bytes first-last/total` with numeric total, rejecting `bytes first-last/*`, multipart, and other range units. This is a **policy choice** so the client can verify file length before finalizing, not a claim that other RFC forms are illegal.

### Downloading a Segment into a Temp File, Verifying, Then Appending

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Duration;
import java.util.List;
import java.util.Locale;

enum ResumeDecision {
    APPENDED, RESTART_FROM_ZERO, REVALIDATE
}

record ResumeResult(ResumeDecision decision, long newCommittedBytes) {}

final class RangeDownloader {
    private final HttpClient client;

    RangeDownloader(HttpClient client) {
        this.client = client;
    }

    ResumeResult resumeOneSegment(DownloadCheckpoint checkpoint)
            throws Exception {
        Path part = checkpoint.partFile();

        // Path and identity are already authorized/locked by the orchestrator.
        if (!Files.isRegularFile(part)
                || Files.isSymbolicLink(part)
                || Files.size(part) != checkpoint.committedBytes()) {
            throw new IOException("Partial file differs from checkpoint");
        }

        long offset = checkpoint.committedBytes();
        HttpRequest request = HttpRequest.newBuilder(checkpoint.source())
                .header("Range", "bytes=" + offset + "-")
                .header("If-Range", checkpoint.strongEtag())
                .header("Accept-Encoding", "identity")
                .timeout(Duration.ofSeconds(30))
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            if (response.statusCode() == 200) {
                // Server ignored Range: NEVER append full body onto part.
                return new ResumeResult(
                        ResumeDecision.RESTART_FROM_ZERO, offset);
            }
            if (response.statusCode() == 416) {
                // Do not conclude COMPLETE solely from 416.
                return new ResumeResult(
                        ResumeDecision.REVALIDATE, offset);
            }
            if (response.statusCode() != 206) {
                throw new IOException(
                        "Unexpected HTTP status " + response.statusCode());
            }

            List<String> contentRanges =
                    response.headers().allValues("Content-Range");
            if (contentRanges.size() != 1) {
                throw new IOException("Missing or ambiguous Content-Range");
            }

            String type = response.headers()
                    .firstValue("Content-Type")
                    .orElse("")
                    .toLowerCase(Locale.ROOT);
            if (type.startsWith("multipart/byteranges")) {
                throw new IOException("Multipart is not supported");
            }

            List<String> codings =
                    response.headers().allValues("Content-Encoding");
            if (codings.size() > 1
                    || (codings.size() == 1
                        && !codings.get(0).trim()
                                .equalsIgnoreCase("identity"))) {
                throw new IOException("Non-identity representation");
            }

            String etag = response.headers().firstValue("ETag")
                    .orElseThrow(() -> new IOException(
                            "206 must echo strong ETag per API policy"));
            if (!etag.equals(checkpoint.strongEtag())) {
                throw new IOException("ETag changed during resume");
            }

            ByteRange range = ContentRanges.parseSingle(
                    contentRanges.get(0));
            if (range.first() != offset
                    || range.total() != checkpoint.totalBytes()) {
                throw new IOException("Unexpected offset or total length");
            }
            long expectedPartBytes = range.length();

            var declaredPartBytes = response.headers()
                    .firstValueAsLong("Content-Length");
            if (declaredPartBytes.isPresent()
                    && declaredPartBytes.getAsLong() != expectedPartBytes) {
                throw new IOException("Partial Content-Length mismatch");
            }

            // Never append network body directly into the committed file.
            Path segment = Files.createTempFile(
                    part.toAbsolutePath().getParent(), "range-", ".stage");
            try {
                long received = 0;
                try (OutputStream output = Files.newOutputStream(
                        segment, StandardOpenOption.TRUNCATE_EXISTING,
                        StandardOpenOption.WRITE)) {
                    byte[] buffer = new byte[64 * 1024];
                    int count;
                    while ((count = body.read(buffer)) != -1) {
                        if (count > expectedPartBytes - received) {
                            throw new IOException("Excess bytes in HTTP 206");
                        }
                        output.write(buffer, 0, count);
                        received += count;
                    }
                }

                if (received != expectedPartBytes) {
                    throw new IOException("Truncated HTTP 206 body");
                }

                // Checkpoint still holds old offset until append succeeds safely.
                try (InputStream staged = Files.newInputStream(segment);
                     FileChannel destination = FileChannel.open(
                             part, StandardOpenOption.WRITE,
                             StandardOpenOption.APPEND)) {
                    byte[] block = new byte[64 * 1024];
                    int count;
                    while ((count = staged.read(block)) != -1) {
                        ByteBuffer bytes = ByteBuffer.wrap(block, 0, count);
                        while (bytes.hasRemaining()) {
                            destination.write(bytes);
                        }
                    }
                    destination.force(true);
                } catch (IOException writingFailure) {
                    // Roll back to committed prefix if append fails.
                    try (FileChannel destination = FileChannel.open(
                            part, StandardOpenOption.WRITE)) {
                        destination.truncate(offset);
                        destination.force(true);
                    } catch (IOException rollbackFailure) {
                        writingFailure.addSuppressed(rollbackFailure);
                    }
                    throw writingFailure;
                }

                // Caller must persist checkpoint(newCommittedBytes)
                // via atomic write before the next attempt.
                return new ResumeResult(
                        ResumeDecision.APPENDED, offset + received);
            } finally {
                Files.deleteIfExists(segment);
            }
        }
    }
}
```

Here `range.last()` may be **less than** `totalBytes-1`: the server sent only a slice even though the request asked through the end. The orchestrator inspects `newCommittedBytes`; if still less than total, it persists the checkpoint and starts the next attempt from the new offset.

### Intentional Limitations of the Example

This code demonstrates only **range validation and staged appending**. Production requires:

- **Secure download directory and file locking:** prevent two processes from writing the same `.part` file; guard against symlinks/TOCTOU, validate resolved paths, permissions, and quotas.
- **Checkpoint transactions:** after `APPENDED`, durably persist the new committed offset + metadata in data → checkpoint order; on crash, truncate uncommitted tails.
- **Body deadline:** `HttpRequest.timeout` with `BodyHandlers.ofInputStream()` **must not be assumed to enforce an absolute deadline across all application `read()` calls**. Add a read-progress timeout, cancellation, and overall deadline in the orchestrator.
- **Body handler:** never use `BodyHandlers.ofFile(...)` to write directly onto a committed part before branching on status/`Content-Range`; the handler could write data before business logic confirms the right range.
- **Do not create segments exceeding disk quota:** verify `expectedPartBytes`/total before creating and while writing; staging file + part file can need nearly double the space for the active segment.
- **Zero-length files and initial 200:** fresh downloads and empty files have separate paths; the checkpoint model requires `0 < committed < total`.
- **URI allowlist, TLS, redirects, and auth headers:** must be validated before calling; the client factory should disable automatic redirects or verify each hop.
- **Whole-file integrity:** a strong ETag is not SHA-256; publish artifacts only after verifying total size/digest against a trusted manifest.
- **Some providers omit ETag in 206:** this example chooses to fail closed; supporting them requires a different contract.
- **Runtime and filesystem differences:** atomic rename, locking, and fsync semantics vary across OSes and filesystems; test real crash recovery.

If the outcome is `RESTART_FROM_ZERO`, do not delete/overwrite the old `.part` before the `200` body's metadata is checked. Keep the old `.part` unpublished, start a **new download attempt** into a separate temp file, validate the new `200`, and only then delete the old copy per retention policy.

## 11. Finalizing the File: Byte Count, Checksum, and Atomic Publication

When downloaded bytes equal `totalBytes`, do not immediately return success. Verify:

1. The checkpoint records the **same source, representation coding, and strong ETag** across every assembled segment.
2. The `.part` file's actual size on disk matches expected total, not merely a number in metadata.
3. All bytes are committed with zero gaps/overlaps and no concurrent writers.
4. If the provider supplies an authentic SHA-256/signature, the file's digest matches the expected value.
5. The file is `force`/synced as required; never expose an unverified file as a business artifact.
6. Safely rename/move to the final path, atomically where supported by the filesystem.

### Computing SHA-256 via Streaming Without Loading the File into RAM

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

static String sha256(Path file) throws Exception {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    try (InputStream input = Files.newInputStream(file)) {
        byte[] block = new byte[128 * 1024];
        int n;
        while ((n = input.read(block)) != -1) {
            digest.update(block, 0, n);
        }
    }
    return HexFormat.of().formatHex(digest.digest());
}
```

The computed digest must be compared against an **expected checksum from a manifest or trusted source**, never computing `sha256(part)` and declaring it valid on its own. If the API returns `Digest`/`Content-Digest`, verify proper **HTTP digest semantics** and trustworthiness of the response; a digest sent by a compromised upstream does not replace publisher signatures.

### Atomic Move and File Naming

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void publishVerified(Path part, Path finalFile) throws Exception {
    // Caller already locked download, verified length/digest,
    // and confirmed part and finalFile sit inside approved directories.
    Files.move(part, finalFile, StandardCopyOption.ATOMIC_MOVE);
}
```

Many systems require `.part` and final files to reside on the **same filesystem** for atomic move to work. If `AtomicMoveNotSupportedException` is thrown, do not treat a `Files.copy` fallback as an atomic publish; use transactions/manifests/temporary finals + markers or fail per policy. For pre-existing final files, handle replacement/versioning explicitly; never silently overwrite valid data from an earlier download.

### Why Does `ETag` Not Replace a Content Hash?

| Property | Strong ETag | Verified SHA-256 / signature |
| --- | --- | --- |
| Checks server selected same representation across Range requests | Well suited | Usable if manifest/version API supports it |
| Detects local disk byte corruption | Not its direct purpose | SHA-256 detects when compared against trusted expected digest |
| Prevents publisher spoofing | Not guaranteed by itself | Digital signature requires a root of trust |
| Can be an opaque string changing on deploy | Yes | Checksum reflects exact bytes per algorithm |
| Usable directly in `If-Range` | **Yes if strong** | No, unless the server defines an HTTP validator accordingly |

A robust workflow uses **ETags to preserve version consistency across HTTP attempts** and **digests/signatures to accept the final artifact**.


## 12. Spring `RestClient`: Reading the Stream Inside `exchange(...)`

Spring `RestClient` is convenient for synchronous applications, yet `body(byte[].class)` or `body(String.class)` can buffer the entire response. For large files, use `exchange((request,response) -> ...)` to validate status/headers and stream the body into a **temporary segment** inside the callback.

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import org.springframework.web.client.RestClient;

final class SpringRangeSegmentReader {
    private final RestClient rest;

    SpringRangeSegmentReader(RestClient rest) {
        this.rest = rest;
    }

    long stage(DownloadCheckpoint checkpoint, Path approvedStageFile)
            throws IOException {
        return rest.get()
                .uri(checkpoint.source())
                .headers(h -> {
                    h.set("Range",
                            "bytes=" + checkpoint.committedBytes() + "-");
                    h.set("If-Range", checkpoint.strongEtag());
                    h.set("Accept-Encoding", "identity");
                })
                .exchange((request, response) -> {
                    int status = response.getStatusCode().value();
                    if (status != 206) {
                        // Caller must branch on 200/416/retry separately.
                        throw new IOException(
                                "Unexpected range status " + status);
                    }

                    String header = response.getHeaders()
                            .getFirst("Content-Range");
                    if (header == null) {
                        throw new IOException("Missing Content-Range");
                    }
                    ByteRange range = ContentRanges.parseSingle(header);
                    if (range.first() != checkpoint.committedBytes()
                            || range.total() != checkpoint.totalBytes()
                            || !checkpoint.strongEtag().equals(
                                    response.getHeaders().getETag())) {
                        throw new IOException("Wrong range or version");
                    }
                    var coding = response.getHeaders()
                            .getFirst("Content-Encoding");
                    if (coding != null
                            && !coding.equalsIgnoreCase("identity")) {
                        throw new IOException("Unexpected content coding");
                    }
                    long expected = range.length();
                    long received = 0;

                    try (InputStream input = response.getBody();
                         OutputStream output = Files.newOutputStream(
                                 approvedStageFile,
                                 StandardOpenOption.CREATE,
                                 StandardOpenOption.TRUNCATE_EXISTING,
                                 StandardOpenOption.WRITE)) {
                        byte[] buffer = new byte[64 * 1024];
                        int n;
                        while ((n = input.read(buffer)) != -1) {
                            if (n > expected - received) {
                                throw new IOException("Range body overflow");
                            }
                            output.write(buffer, 0, n);
                            received += n;
                        }
                    }
                    if (received != expected) {
                        throw new IOException("Truncated response");
                    }
                    return received;
                });
    }
}
```

In this example, `RestClient` must be configured with an HTTP request factory having **appropriate timeouts, TLS, proxy, connection pooling, and redirect policies**. `checkpoint.source()` must also be an approved URI; never let callers swap in arbitrary hosts and leak Bearer tokens.

**Important response lifecycle note:** The `exchange` callback executes while the HTTP response is managed. Never return `response.getBody()` out of the callback to read later, because the response may already be closed. Here data is consumed immediately, streams are closed, and the caller receives only the validated byte count. After `stage(...)`, the orchestrator **must not yet consider the resumed file complete**: it must commit the segment, sync the checkpoint, and verify hash/total as in sections 7–11. If `stage` fails, delete or quarantine the staging file per policy; never append broken data.

Spring `RestClient.exchange(...)` **does not automatically apply status handlers configured for `retrieve()`**, since the callback owns status verification. Without explicit handling of `200`/`416`, code could mistakenly treat an error body as file bytes.

### `RestClient` and JDK Streams: Who Manages the Final Timeout?

`ClientHttpRequestFactory` governs only the specific transport's behavior. Even with connect/response timeouts, **the overall deadline across reading from HTTP to disk** must be enforced at the download operation layer. For large files, add cancellation/interrupt handling capable of closing the stream, read-progress timeouts, or a bounded worker pool; never treat `socketTimeout=5s` as a whole-operation deadline.

## 13. Spring `WebClient`: `DataBuffer`, Backpressure, and File Staging

Spring `WebClient`/Reactor Netty suits streaming, yet calling `bodyToMono(byte[].class)` on multi-GiB files can over-buffer or trigger `DataBufferLimitException`. For downloads, use `bodyToFlux(DataBuffer.class)` combined with **total byte caps**, file writers, and cancellation.

### Writing a Single 206 Range to a Staging File

Example targeting Spring Framework 6.x with `DataBufferUtils.write(Publisher<DataBuffer>, Path, OpenOption...)`. `ContentRanges` and `DownloadCheckpoint` match section 10.

```java
import java.io.IOException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.http.HttpHeaders;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

final class ReactiveRangeSegmentReader {
    private final WebClient client;

    ReactiveRangeSegmentReader(WebClient client) {
        this.client = client;
    }

    Mono<Long> stage(DownloadCheckpoint checkpoint, Path stageFile) {
        return client.get()
                .uri(checkpoint.source())
                .headers(h -> {
                    h.set("Range",
                            "bytes=" + checkpoint.committedBytes() + "-");
                    h.set("If-Range", checkpoint.strongEtag());
                    h.set("Accept-Encoding", "identity");
                })
                .exchangeToMono(response -> {
                    if (response.statusCode().value() != 206) {
                        return Mono.error(new IOException(
                                "Cannot append: status "
                                        + response.statusCode().value()));
                    }

                    HttpHeaders h = response.headers().asHttpHeaders();
                    String value = h.getFirst("Content-Range");
                    if (value == null) {
                        return Mono.error(
                                new IOException("Missing Content-Range"));
                    }

                    ByteRange range;
                    try {
                        range = ContentRanges.parseSingle(value);
                    } catch (IOException badHeader) {
                        return Mono.error(badHeader);
                    }

                    if (range.first() != checkpoint.committedBytes()
                            || range.total() != checkpoint.totalBytes()
                            || !checkpoint.strongEtag().equals(h.getETag())) {
                        return Mono.error(new IOException(
                                "Unexpected offset/version"));
                    }
                    String coding = h.getFirst("Content-Encoding");
                    if (coding != null
                            && !coding.equalsIgnoreCase("identity")) {
                        return Mono.error(
                                new IOException("Unexpected compression"));
                    }
                    long declared = h.getContentLength();
                    long expected = range.length();
                    if (declared >= 0 && declared != expected) {
                        return Mono.error(
                                new IOException("Bad Content-Length"));
                    }

                    AtomicLong seen = new AtomicLong();
                    Flux<DataBuffer> bounded = response
                            .bodyToFlux(DataBuffer.class)
                            .<DataBuffer>handle((buffer, sink) -> {
                                int n = buffer.readableByteCount();
                                long already = seen.get();
                                if (n > expected - already) {
                                    DataBufferUtils.release(buffer);
                                    sink.error(new IOException(
                                            "Range body overflow"));
                                    return;
                                }
                                seen.addAndGet(n);
                                sink.next(buffer);
                            })
                            .doOnDiscard(
                                    DataBuffer.class, DataBufferUtils::release);

                    // The Path overload manages writing and releasing
                    // written DataBuffers in the current implementation.
                    // NEVER write directly to the committed .part here.
                    return DataBufferUtils.write(
                            bounded, stageFile,
                            StandardOpenOption.CREATE,
                            StandardOpenOption.TRUNCATE_EXISTING,
                            StandardOpenOption.WRITE)
                            .then(Mono.defer(() -> {
                                if (seen.get() != expected) {
                                    return Mono.error(new IOException(
                                            "Truncated range body"));
                                }
                                return Mono.just(seen.get());
                            }));
                })
                .timeout(Duration.ofSeconds(30));
    }
}
```

**Actual behavior to verify:** `DataBufferUtils.write(..., Path, ...)` returns `Mono<Void>`, manages the file channel, and releases written buffers in the current Spring implementation. Overloads taking `WritableByteChannel`/`AsynchronousFileChannel` return a `Flux` and **do not auto-release** source buffers; consult the documentation for your exact Spring version to avoid leaks. Never apply one overload's release rules blindly to all other overloads. <https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html>

On status `200`/`416`, the sample returns an error for the orchestrator to handle; production code must distinguish **restart** vs. **revalidate** and never drain error bodies unboundedly. `.timeout(30s)` covers the entire HTTP + file-write publisher for the segment, though multi-GiB transfers may need a larger deadline plus an idle-progress timeout. Never run `Files.move`, `FileChannel.force`, or long-blocking disk operations on the Netty event loop; use a bounded blocking scheduler or suitable async file APIs.

### When Should You Use a File-Writing `Mono<Void>`?

For large files, streaming avoids loading the whole representation onto the heap. Yet streaming **does not guarantee on its own**:

- Total byte limits must be counted inside the pipeline (as shown).
- Header validators must run **before opening the stage file and subscribing to the body**.
- Invalid parts must be deleted or kept unpublished.
- File writer backpressure does not imply a disk quota; enforce total caps and monitor free space.
- Concurrent downloads need bulkheads, bounded queues, and connection pool limits.
- HTTP/2 cancellation must not accidentally cancel healthy sibling streams on the same connection when the transport supports per-stream resets.

If the connector auto-decompresses responses, `DataBuffer`s hold **decompressed** bytes, differing from the byte offsets of the selected representation. For identity-representation resumes, verify the transport does not unexpectedly apply transparent decompression; `Accept-Encoding: identity` alone is not complete proof.

## 14. Multi-Range, Parallel Downloads, and `multipart/byteranges`

Range allows fetching multiple slices, yet parallelism sharply raises assembly risks.

### Requesting Multiple Ranges in One Request

```http
GET /big.bin HTTP/1.1
Range: bytes=0-999,2000-2999
If-Range: "v9"
```

The server may return:

```http
HTTP/1.1 206 Partial Content
Content-Type: multipart/byteranges; boundary=abc123

--abc123
Content-Type: application/octet-stream
Content-Range: bytes 0-999/10000

<1000 bytes>
--abc123
Content-Type: application/octet-stream
Content-Range: bytes 2000-2999/10000

<1000 bytes>
--abc123--
```

The response body now contains **MIME boundaries and per-part headers**. Never write the entire body at offset 0 or append the raw body: boundaries are not file data.

If multipart support is genuinely required, the parser must:

1. Cap part count and total body bytes.
2. Parse boundaries and headers safely without relying on newlines inside binary data.
3. Validate `Content-Range` **for every single part**.
4. Verify total length, ETag, and representation consistency across all parts.
5. Reject policy-violating overlaps/gaps and any out-of-bounds part.
6. Write each part to its exact offset in a staging file without exposing data before verification.

In most integrations, the safest choice is **one range per GET**. You do not need multipart support just to resume from offset `N`.

### Parallel Single-Range Requests

Example splitting a 1 GiB file into four slices:

| Worker | Request | Expected size |
| --- | --- | ---: |
| A | `bytes=0-268435455` | 256 MiB |
| B | `bytes=268435456-536870911` | 256 MiB |
| C | `bytes=536870912-805306367` | 256 MiB |
| D | `bytes=805306368-1073741823` | 256 MiB |

**All workers must pin the exact same strong ETag and content coding**, use non-overlapping ranges, check per-range bytes and total, and write via positional writes or segment files. Publish the file only after **every part is complete and the whole-file digest matches**.

Any worker receiving `200` because the ETag changed must cause **the whole download to fail/restart on the new version**, never keeping three parts from the old version and inserting one from the new. When using positional `FileChannel.write(buffer, offset)`, manage concurrent writes and a completion manifest; preallocating file length does not make unwritten regions valid data.

### Parallel Is Not Always Faster

- Servers may throttle connections or range requests per account.
- HTTP/2 multiplexing may funnel requests over a single TCP connection.
- Per-worker retries multiply load and make deadlines harder to predict.
- Bandwidth, CPU, disk I/O, or TCP congestion control may be the real bottleneck.
- CDNs may serve differing edge versions if validators/`Cache-Control` are inconsistent.
- Dynamic resources may lack strong ETags or random-access support.

Enable parallelism only after proving **a stable provider contract, large enough files, and clear benchmark gains**; by default, sequential resumable GET is simpler and more reliable.

## 15. Security, Timeouts, Retries, and Resource Management During File Downloads

Resuming is a **multi-request** workflow, so safety invariants must hold from the first request through the final artifact.

### Timeouts Must Cover Disk Writes Too

| Timer / budget | Applies to |
| --- | --- |
| DNS/connect/TLS | Opening connections to provider/proxy |
| Connection acquire | Waiting for an HTTP client pool slot |
| Time to first byte | Waiting for initial response |
| Idle read / progress timeout | Waiting for more data inside the download stream |
| Per-attempt absolute deadline | HTTP + body read + disk write of one attempt |
| Logical download deadline | All attempts, backoff, restarts, and verification |
| Disk quota and decoded bytes | Bounding files/segments on disk, not just heap |
| Concurrent downloads | Preventing pool, disk, and file-descriptor exhaustion |

A server sending **1 byte/second** can evade a 5-second read-idle timeout while holding a connection for days. Enforce an **absolute deadline** or minimum sustained throughput over a sliding window, with grace periods suited to large-file SLAs. With JDK `BodyHandlers.ofInputStream()`, `HttpRequest.timeout` does not prove every blocking `InputStream.read()` stops on a full-body deadline; add a tested stream cancellation/closure mechanism.

### Retry Only When You Know How to Handle Received Data

- For idempotent GETs, retrying after transient network errors is reasonable while deadline and retry budget remain.
- **Never** retry a `206` response with the wrong start offset or an ETag mismatch and try to append anyway; treat it as a protocol/representation mismatch.
- When a body disconnects mid-transfer, commit only the prefix **guaranteed** by your checkpoint strategy; never advance the offset by socket byte counters before syncing.
- On 429/503, honor `Retry-After` and cap attempts; never let every worker in a parallel downloader retry unboundedly.
- A final checksum failure is an **integrity failure**, not something to fix by randomly retrying the tail; restart the whole file and investigate server/storage.
- If the provider creates an export via POST before returning a download URL, that **export-creation POST** needs its own idempotency/operation ID; GET Range does not resolve an `UNKNOWN` outcome from POST.

### SSRF, Redirects, and Signed Download URLs

Never let a user pass an arbitrary URL into a downloader carrying provider Bearer tokens:

1. Validate HTTPS scheme, port, hostname/origin allowlist, and account ownership.
2. Block internal/loopback/link-local/metadata IP access via egress policy, including DNS-rebinding defenses.
3. Disable or strictly control redirects. An HTTP 302/307 to another host can leak credentials or download data outside the original resource.
4. For object-store presigned URLs, validate destination policy and **never** attach the provider's Bearer token to another host; the signed query string is usually already the credential.
5. Never log raw presigned URLs, `Authorization`, cookies, or response bodies.
6. When a URL expires mid-resume, request a **fresh URL for the exact same immutable object/version** from the provider; never assume a new URL points to identical bytes.

### Disk and Filesystem Security

- Download into a dedicated approved directory keyed by `downloadId`; never take `filename` from `Content-Disposition` directly as a path.
- Prevent path traversal, symlink/hardlink abuse, and cross-tenant collisions.
- Enforce max file bytes, max staging bytes, max concurrent downloads, and free-space reserves.
- Use temporary files, `fsync` per durability policy, and atomic rename after verification.
- Clean up stale segment files when an attempt cancels; set separate retention for partial files used for resuming.
- Checksum failures must be quarantined or deleted, never fed into downstream parsers/import pipelines.
- Distinguish download success from business file-processing success; downstream imports need their own operation IDs and idempotency.

### Metrics to Monitor

Useful metrics and structured logs: `download.bytes_committed`, `download.bytes_retried`, `download.resume_attempts`, `download.range_mismatch`, `download.etag_changed`, `download.checksum_failure`, `download.restart_from_zero`, `download.partial_age`, throughput MiB/s, pool active/pending, disk usage, and p95/p99 elapsed time. Use low-cardinality labels such as provider, operation, and failure class; never put raw URLs, arbitrary ETags, tenant user IDs, or signed credentials into metric labels.

**Measure resume effectiveness by bytes saved**, not merely by the number of `206` responses. Buggy logic can report “resume success” while stitching the final file from two mismatched versions.


## 16. Testing Resumable Downloads with MockWebServer: 206, 200, 416, and Version Changes

Proper tests must run an **in-process real HTTP server**. Mocking only the `Content-Range` parser misses response framing, stream EOF, connection resets, and the server ignoring `Range` when validators change.

With JUnit Jupiter, OkHttp MockWebServer 4.x, and JDK `HttpClient`, you can build a stub server serving an artifact with a mutable ETag.

### Dispatcher Accurately Simulating `If-Range`

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicReference;

import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;
import okio.Buffer;

final class VersionedArtifactDispatcher extends Dispatcher {
    record Version(byte[] bytes, String strongEtag) {}

    private final AtomicReference<Version> current =
            new AtomicReference<>(
                    new Version("HELLO-WORLD".getBytes(
                            StandardCharsets.US_ASCII), "\"v17\""));

    void replace(String newBody, String newEtag) {
        current.set(new Version(newBody.getBytes(
                StandardCharsets.US_ASCII), newEtag));
    }

    @Override
    public MockResponse dispatch(RecordedRequest request) {
        Version selected = current.get();
        String range = request.getHeader("Range");
        String ifRange = request.getHeader("If-Range");

        MockResponse base = new MockResponse()
                .addHeader("ETag", selected.strongEtag())
                .addHeader("Accept-Ranges", "bytes")
                .addHeader("Content-Type", "application/octet-stream");

        // No Range or If-Range mismatch:
        // send the ENTIRE new representation, not 206.
        if (range == null
                || !selected.strongEtag().equals(ifRange)) {
            return base.setResponseCode(200)
                    .setBody(new Buffer().write(selected.bytes()));
        }

        if (!range.matches("^bytes=[0-9]+-$")) {
            return base.setResponseCode(400);
        }

        long start;
        try {
            start = Long.parseLong(
                    range.substring("bytes=".length(),
                            range.length() - 1));
        } catch (NumberFormatException invalid) {
            return base.setResponseCode(400);
        }

        int total = selected.bytes().length;
        if (start >= total) {
            return base.setResponseCode(416)
                    .addHeader("Content-Range", "bytes */" + total);
        }

        int begin = Math.toIntExact(start);
        int last = total - 1;
        byte[] slice = Arrays.copyOfRange(
                selected.bytes(), begin, total);

        return base.setResponseCode(206)
                .addHeader("Content-Range",
                        "bytes " + begin + "-" + last + "/" + total)
                .setBody(new Buffer().write(slice));
    }
}
```

This stub uses a **single small resource** to clarify semantics. It does not simulate full HTTP caching, multi-range, ETag generation algorithms, or intermediary behavior. It returns 200 when `If-Range` does not match the ETag to model RFC 9110-compliant server behavior.

### Test 1: Append Only When `206` Has Matching Offset and ETag

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class RangeDownloaderTest {
    @Test
    void resumesOnlyTheMissingBytes(@TempDir Path directory)
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.setDispatcher(new VersionedArtifactDispatcher());
            server.start();

            Path part = directory.resolve("artifact.part");
            Files.write(part, "HELLO-".getBytes(
                    StandardCharsets.US_ASCII));

            DownloadCheckpoint checkpoint = new DownloadCheckpoint(
                    server.url("/file").uri(),
                    part, "\"v17\"", 11L, 6L);

            var downloader = new RangeDownloader(
                    HttpClient.newHttpClient());
            ResumeResult result = downloader.resumeOneSegment(checkpoint);

            assertEquals(ResumeDecision.APPENDED, result.decision());
            assertEquals(11L, result.newCommittedBytes());
            assertEquals("HELLO-WORLD",
                    Files.readString(part, StandardCharsets.US_ASCII));

            var captured = server.takeRequest();
            assertEquals("bytes=6-", captured.getHeader("Range"));
            assertEquals("\"v17\"", captured.getHeader("If-Range"));
            assertEquals("identity",
                    captured.getHeader("Accept-Encoding"));
        }
    }
}
```

In this small test, the segment is staged, length-checked, and appended, producing the exact 11 expected bytes. In production, the next steps are **persisting the checkpoint at 11 bytes** and verifying the digest/finalizing per sections 7–11. The test uses HTTP on localhost to exercise Range behavior; **production must enforce HTTPS and a host allowlist**.

### Test 2: ETag Changed → Server Returns 200, Old File Is Never Appended To

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class VersionChangeTest {
    @Test
    void doesNotAppendAfterVersionChanged(@TempDir Path directory)
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            VersionedArtifactDispatcher dispatcher =
                    new VersionedArtifactDispatcher();
            dispatcher.replace("GOODBYE-WORLD", "\"v18\"");
            server.setDispatcher(dispatcher);
            server.start();

            Path part = directory.resolve("artifact.part");
            Files.write(part, "HELLO-".getBytes(
                    StandardCharsets.US_ASCII));

            var checkpoint = new DownloadCheckpoint(
                    server.url("/file").uri(),
                    part, "\"v17\"", 11L, 6L);

            var result = new RangeDownloader(HttpClient.newHttpClient())
                    .resumeOneSegment(checkpoint);

            assertEquals(ResumeDecision.RESTART_FROM_ZERO,
                    result.decision());
            assertEquals("HELLO-",
                    Files.readString(part, StandardCharsets.US_ASCII));

            // Caller must start a new download with ETag "v18" from byte 0.
            // Never append "GOODBYE-WORLD" onto "HELLO-".
        }
    }
}
```

The prior attempt left a partial of v17; the stub server switched to v18. Because `If-Range: "v17"` did not match, the `200` response carries the full v18 body. The downloader closes the body and signals `RESTART_FROM_ZERO`, preserving the old `.part` until restart/retention policy executes. This is the core test that prevents **corrupted cross-version file stitching**.

### 416 and Truncated Responses

Additional tests to include:

- Local checkpoint offset exceeds server total → server returns `416 Content-Range: bytes */N`; downloader returns `REVALIDATE`, **never** auto-marking `COMPLETE`.
- Server returns `206 Content-Range: bytes 7-10/11` when client requested from 6 → reject; `.part` remains unchanged.
- 206 response missing or mismatching ETag → reject per example policy.
- 206 response declares 5 bytes while body delivers only 3 bytes → reject and delete staged segment.
- Server sends body longer than `Content-Range`, or `Content-Encoding: gzip` violating identity contract → reject.
- Server returns 200 even though `If-Range` matched because it ignored Range → restart, **never** append.
- Passing `W/"v17"` as checkpoint strong ETag → constructor rejects.
- `.part` file longer than `committedBytes` → reject until safe crash-recovery/truncation runs.

### Testing Mid-Body Network Faults with `SocketPolicy`

MockWebServer provides `SocketPolicy` options to simulate connection drops before/during responses. Example:

```java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.SocketPolicy;

// In concrete tests, pick the policy matching your MockWebServer version.
// Return headers and part of the body, then drop the socket.
MockResponse interrupted = new MockResponse()
        .setResponseCode(206)
        .addHeader("ETag", "\"v17\"")
        .addHeader("Content-Range", "bytes 6-10/11")
        .setBody("WORLD")
        .setSocketPolicy(SocketPolicy.DISCONNECT_DURING_RESPONSE_BODY);
```

Assertions on expected behavior must depend on **actual bytes read by the client**, never assuming the disconnect happens at an exact byte boundary on every transport. If a partial response body triggers `IOException`, the downloader must preserve the prior committed checkpoint, delete the staging file, and never publish the artifact. Follow up with a healthy request to verify connection pool recovery.

### Comprehensive Test Matrix

| Scenario | Behavior to prove |
| --- | --- |
| Initial GET returns 200, EOF matches length | Complete temp file; verify/publish |
| 206 with exact offset/ETag/total | Exact bytes appended; checkpoint advances |
| 200 during resume | Restart from 0; never append |
| 416 with local size = total | Finalize only with strong validator/hash evidence |
| Weak ETag or no validator | Never use `If-Range` blindly |
| Wrong, duplicate, missing, or overflowing `Content-Range` | Reject / never commit |
| 206 body too short or too long | Reject, staging cleaned up |
| Gzip representation vs. identity partial | Never mix byte offsets |
| Concurrent workers | File locking / non-overlapping write regions |
| Crash after append before checkpoint | Recover back to last committed offset |
| Crash after checkpoint with missing file bytes | Detect corrupt state |
| Server rotates ETag mid-download | Never stitch segments across versions |
| Signed URL expires and changes host | Never forward credentials; verify same version |
| GET 429/503 with `Retry-After` | Backoff within deadline/budget |
| TLS/proxy/connection reset | Classify error and resume without losing integrity |
| Final SHA-256 mismatch | Quarantine / file never published |
| Disk full or user cancel | Clean up stage without corrupting committed prefix |
| Unexpected `multipart/byteranges` | Reject unless parser is explicitly supported |
| 10 parallel downloads near disk quota | Stay within concurrency/quota policies |

## 17. Case Study: Downloading a Statement File Across Two Deployments

An accounting system downloads `statement.csv` from a partner nightly. The file is regenerated at **the exact same URI** once the partner's export job finishes. Tonight the file is 600 MiB.

- 01:00: Client starts GET, receives `ETag: "export-2026-12-10-A"`, and downloads 350 MiB.
- 01:07: Connection drops; client keeps `statement.part` and checkpoints offset `367001600`.
- 01:10: Partner re-runs the job, overwriting the file at the same URI with revised contents and ETag `"export-2026-12-10-B"`; total length happens to still be 600 MiB.
- 01:12: Client restarts and wants to fetch the remainder. Someone proposes sending `Range: bytes=367001600-` without `If-Range` because “the file lengths are equal”.

### Why Is That Proposal Wrong?

Versions A and B can have identical sizes while differing byte-for-byte. If the client sends `Range` alone, the server may return `206` containing the tail of **B**, yielding a local file equal to `head(A) + tail(B)`. The final size is still 600 MiB, and CSV parsing might even succeed, yet the data matches no valid statement at all.

**Proper design**:

1. Bind the checkpoint to report identity, strong ETag A, `identity` coding, and committed offset.
2. Resume using `Range: bytes=367001600-`, `If-Range: "export-2026-12-10-A"`, and `Accept-Encoding: identity`.
3. Server currently holds ETag B, so it returns `200 OK` with full version B per `If-Range` semantics.
4. Client **does not append**. It creates a fresh temp file and checkpoint B, downloading from 0.
5. Once all bytes arrive, it verifies total length and SHA-256 against a trusted manifest if supplied by the partner.
6. Publish file B only after verification and atomic move; partial file A is retired per retention policy.
7. Log an audit record that download A was superseded; do not falsely report a business export failure.
8. When immutability across jobs is required, design the partner API to issue **immutable export IDs / versioned download URLs** rather than overwriting a single URI in place.

### A Harder Variant

Server B returns `206` with `Content-Range: bytes 367001600-629145599/629145600` yet **omits `ETag`**, even though the client sent `If-Range: "A"`. Under the strict policy of our Java example, you must **reject** due to insufficient confirmation; never append solely because status is 206 and the offset matches. If an API omits ETag per contract, use another proven verification strategy (immutable versioned URLs, strong validators via conditional metadata and integrity manifests) or restart; **never** relax the policy to “trust every 206”.

### Self-Check Questions

1. How many bytes are in `Range: bytes=0-99`? Why?
2. How does `Range: bytes=-200` differ from `bytes=200-`?
3. When requesting from offset 500, if HTTP 206 returns `Content-Range: bytes 501-999/1000`, may you append?
4. Why must HTTP 200 on a resume request **never** be appended?
5. Does a `416` response with `bytes */1000` prove a 1,000-byte local file is valid?
6. At what guarantee level does a strong ETag differ from a weak ETag?
7. Why is `If-Range: W/"v1"` forbidden?
8. How does `If-Range` differ from `If-Match` in response behavior when the validator changes?
9. Why can issuing `HEAD` followed by a separate `Range` `GET` suffer a race condition?
10. If transparent gzip is active, do `Range` offsets necessarily match decompressed JSON byte counts?
11. When can the committed checkpoint differ from `Files.size(part)`?
12. Why must segments be staged and verified before appending?
13. Which two lengths do `Content-Length: 300` and `Content-Range: bytes 700-999/1000` describe?
14. Why can a `multipart/byteranges` body not be written straight as a raw file?
15. When downloading four ranges in parallel, what invariants must hold before publishing?
16. Why can `ETag` not replace SHA-256 / digital signatures?
17. When `WebClient` yields `DataBuffer`s, what must you watch regarding backpressure, release, and decompression?
18. If a signed URL redirects to another host, may you forward the original Bearer token?
19. If offset already equals total, what should happen next?
20. If the file `GET` succeeds and downstream import has side effects, should you unconditionally reuse `downloadId` as the import idempotency key?

**Suggested answers:** (1) 100 bytes, end inclusive. (2) Suffix last 200 bytes vs. from offset 200 onward. (3) No, off by 1 byte. (4) 200 is the full representation. (5) No; version/integrity verification is needed. (6) Strong validators assert byte-equivalence; weak ones assert only semantic equivalence. (7) Forbidden by the RFC. (8) `If-Range` typically returns full 200; `If-Match` fails with 412. (9) The resource can change between requests. (10) No. (11) Crash before checkpoint commit. (12) Prevents writing invalid/incomplete bytes into the committed file. (13) Part length vs. total representation length. (14) Contains MIME boundaries and per-part headers. (15) Same ETag/variant/total, no overlaps, all bytes complete, whole-file hash valid. (16) An opaque ETag is not a cryptographic digest. (17) Bound bytes, release buffers, verify coding. (18) No. (19) Verify/finalize or revalidate; never infer `416` = success. (20) No; download idempotency and import idempotency are separate contracts.


## 18. Implementation Checklist and References

### Checklist Before Enabling Resume in Production

- [ ] Identify download operation/resource identity: tenant, provider, approved URI, credentials, and immutable export ID if available.
- [ ] Use `Range: bytes=N-` with **zero-based inclusive offsets**; never confuse prefix, suffix, and open-ended ranges.
- [ ] Check `200`, `206`, `416` explicitly; never treat all 2xx responses as appendable.
- [ ] For single `206`, validate **`Content-Range` first/end/total**, start matching committed offset, and exact part length.
- [ ] Never append `multipart/byteranges` without a dedicated parser, limits, and positional write logic.
- [ ] Store the **strong ETag** of the selected representation; never use weak ETags in `If-Range`.
- [ ] When the server returns `200` on resume, **restart from 0** into a new temp file; never append.
- [ ] On `416`, reconcile `Content-Range` total, checkpoint, and validator/hash; never mark complete from status alone.
- [ ] Use HTTP-date in `If-Range` only when it is a strong validator and no ETag exists per RFC 9110.
- [ ] Send `Accept-Encoding: identity` when raw-file offsets are needed; verify `Content-Encoding` and actual transport decompression.
- [ ] Never assume `Content-Length` is total file size; distinguish partial length in `206` from total in `Content-Range`.
- [ ] Persist durable checkpoints with strong validator, source identity, content coding, total, committed bytes, and `.part` path atomically.
- [ ] On crash, detect `.part` size skew vs. committed offset; truncate tail or reject, never resuming from uncommitted offsets.
- [ ] Download each segment into a staging temp file and verify bytes/metadata before appending to the committed `.part`.
- [ ] Enforce disk/byte caps, per-attempt and total deadlines, idle-progress timeouts, retry budgets, and concurrency bounds.
- [ ] Cancel/close streams and delete staging files on early EOF, bad server headers, or caller cancellation.
- [ ] On Spring `WebClient`, avoid buffering large files in `bodyToMono(byte[].class)`; use `DataBuffer` streaming with overload-accurate releases.
- [ ] Prevent arbitrary URLs/redirects from sending Bearer tokens to unknown origins; guard against SSRF, symlinks, filenames, and signed URLs.
- [ ] When downloading parallel ranges, enforce zero overlaps/gaps, identical strong validator, identical total/coding, and whole-file digest verification.
- [ ] After receiving all bytes, verify checksum/signature from a trusted manifest if needed, sync, and atomically publish.
- [ ] For POST operations creating exports/jobs, use separate idempotency; `GET Range` does not resolve an `UNKNOWN` POST outcome.
- [ ] Test valid `206`, `200` on version change, `416`, missing/malformed `Content-Range`, weak ETag, gzip, truncated bodies, crash recovery, and disk full.
- [ ] Record metrics for attempts, bytes saved, version conflicts, partial age, and checksum failures without logging raw tokens or presigned URLs.

### Mistakes to Spot Immediately During Code Review

| Anti-pattern | Risk | Replacement |
| --- | --- | --- |
| `Files.newOutputStream(part, APPEND)` for all 2xx | Appends a full `200` response onto `.part` | Append only validated single-range `206` |
| `offset = Files.size(part)` unconditionally | Uses uncommitted bytes or concurrent writer output | Use committed checkpoint + recovery/locking |
| Comparing only length | Two versions have different bytes yet equal total size | Strong ETag / immutable version + checksum |
| Using `If-Range: W/"x"` | Weak tag insufficient and invalid per RFC | Strong ETag or restart |
| `HEAD` first then `Range GET` without precondition | Race between `HEAD` and `GET` | `If-Range` on the `GET` itself |
| Enabling gzip and appending decoded chunks at encoded Range offsets | Representation coordinates no longer align | Identity coding or dedicated protocol |
| Returning `COMPLETE` immediately on `416` | Local file may be wrong version or corrupt | Validator + digest + recovery |
| Ignoring `Content-Range` in `206` | Gaps, overlaps, or offset mismatches | Strict parsing and validation |
| Downloading whole file into `byte[]` | Exhausts heap on large artifacts | Streaming under disk quota |
| Retrying protocol-invalid `206` responses | Continues accepting untrusted bytes | Abort / restart / investigate |
| Skipping `Location` redirect checks | SSRF and credential exfiltration | Per-origin allowlist and strip tokens |
| Writing directly to final file before verifying | Callers read partial or version-mixed files | Stage, validate, atomically publish |

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — sections 8.8 (validators), 13 (conditional requests), 14 (Range/If-Range/Content-Range), 15.3.7 (206), and 15.5.17 (416).
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — caching, validators, and combining partial responses.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) — HTTP message framing and `Content-Length`.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — streaming/data frames, multiplexing, and HTTP semantics in HTTP/2.
- [RFC 9530 — Digest Fields](https://www.rfc-editor.org/rfc/rfc9530) — `Content-Digest`/`Repr-Digest` and representation/content integrity fields.
- [Java SE — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — HTTP requests, TLS, redirects, and connection management.
- [Java SE — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — `ofInputStream`, `ofFile`, and body consumption.
- [Java SE — java.nio.file.Files](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html) — stream IO, temporary files, and atomic file moves.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — `RestClient` `exchange` and request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive client response lifecycle and streaming.
- [Spring Framework — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html) — `DataBufferUtils.write`, pooled buffers, and resource release.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — HTTP connection pools, timeouts, and streaming.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/#mockwebserver) — HTTP fault simulation for unit/integration tests.
- [OWASP — Server-Side Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — controlling endpoints and redirects for outbound downloads.
