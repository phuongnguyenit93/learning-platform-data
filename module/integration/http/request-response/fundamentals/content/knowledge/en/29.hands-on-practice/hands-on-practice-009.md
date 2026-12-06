# Downloading Files with Range, Resuming Downloads, and Detecting Changed Representations

> **Hands-On Practice — HTTP Request–Response.** This lesson traces the full journey when a client requests part of a resource, the server selects a representation to return, and the client saves data and resumes downloading after a connection interruption. The focus is deciding **when downloaded bytes can be concatenated** and **when you must restart from scratch**.

## 1. Objectives and Final Deliverables

After this hands-on practice, you should be able to:

1. Read the URL, method, request headers, status code, response headers, and response body of a file download.
2. Explain the meaning of `Range`, `Accept-Ranges`, `206 Partial Content`, `Content-Range`, `200 OK`, `416 Range Not Satisfiable`, and `Content-Length`.
3. Download a byte segment, resume with `Range`, and verify the reassembled file matches the full copy.
4. Use a **strong ETag** with `If-Range` to detect when a representation changed, even if the file size stayed the same.
5. Decide properly when the server ignores `Range`, when the offset exceeds the resource size, or when the transfer drops.
6. State how redirects, caching, content negotiation, content coding, and HTTP versions affect the resume workflow.

**Deliverables:** a log table of request outcomes, the two files `part.bin` and `tail.bin`, the properly assembled `resumed.bin` file, and answers for the changed-representation scenario. You do not need to build a full downloader to meet the goal; the final section provides a rigorous algorithm ready to expand into a real downloader.

## 2. Background Knowledge Needed

### 2.1. Range Refers to Bytes of the *Selected Representation*

A client can send:

```http
GET /file HTTP/1.1
Host: 127.0.0.1:8765
Range: bytes=0-9
```

`bytes=0-9` requests **10 bytes**: start offset 0, and end offset 9 **is inclusive in the result**. Likewise, `bytes=10-` means from byte 10 to the end; `bytes=-5` means the last 5 bytes. These positions apply to the byte sequence of the **selected HTTP representation**, not Unicode character counts, line numbers, or arbitrary offsets inside decompressed content.

A server supporting this request can reply:

```http
HTTP/1.1 206 Partial Content
Accept-Ranges: bytes
ETag: "v1"
Content-Type: application/octet-stream
Content-Range: bytes 0-9/26
Content-Length: 10

ABCDEFGHIJ
```

Here `Content-Range: bytes 0-9/26` indicates the returned range is 0–9 out of a 26-byte total representation. `Content-Length: 10` describes the **body size of this response**, not the whole file. `Accept-Ranges: bytes` announces that the server supports `bytes` units, though it is only a capability hint; the client must still inspect the **actual status and received body**.

Key responses:

| Situation | Common Status | Correct Action |
| --- | --- | --- |
| Server honors a byte range | `206 Partial Content` | Verify `Content-Range` before saving/appending bytes. |
| No `Range` sent, server ignores `Range`, or `If-Range` mismatched | `200 OK` | Treat the body as a **complete representation**; never append it to the old partial file. |
| Unsatisfiable range, e.g., starting past end of file | `416 Range Not Satisfiable` | Read `Content-Range: bytes */N` if present; recheck offset, validator, and file state. |
| Network error, server error, connection dropped mid-body | May have no complete response or `5xx` | Keep verified bytes, check actual byte count received, and retry safely. |

`416` does not guarantee the local file is complete: the resource version may have changed or the server may behave unexpectedly. Furthermore, a server is allowed to **ignore** a valid `Range` and return `200`.

### 2.2. Why Is If-Range Needed?

Suppose a client saved the first 10 bytes of version A. While disconnected, the server replaces the resource at the same URL with version B. If the client sends only `Range: bytes=10-`, the server may send the remaining bytes of B; concatenating A + B creates a corrupted file whose **length still looks valid**.

`ETag: "v1"` in this lesson is a **strong entity tag**: a value without the `W/` prefix. The client saves this validator with the first chunk and then sends:

```http
GET /file HTTP/1.1
Host: 127.0.0.1:8765
Range: bytes=10-
If-Range: "v1"
```

- If the representation still matches the validator, the server can return `206` for the remaining bytes.
- If the representation changed, the server ignores `Range` and sends `200` with the full new representation. The client must **replace** the old copy rather than appending.
- `If-Range` supports a strong ETag or an HTTP-date eligible as a strong validator. Clients **must not** use a weak ETag like `W/"v1"` in `If-Range`. Prefer strong ETags because `Last-Modified` timestamps sometimes fail to distinguish closely spaced updates.

`If-Range` has semantics specific to `Range`. Do not confuse it with `If-None-Match`: that header checks cache freshness and can yield `304 Not Modified`, which **has no body to append**.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: GET /file + Range: bytes=0-9
    S-->>C: 206 + Content-Range: 0-9/26 + ETag: "v1"
    Note over C: Save 10 bytes and strong ETag "v1"
    C->>S: GET /file + Range: bytes=10- + If-Range: "v1"
    alt Representation is still v1
        S-->>C: 206 + Content-Range: 10-25/26
        Note over C: Verify and append remaining bytes
    else Representation switched to v2
        S-->>C: 200 + all 26 bytes of v2
        Note over C: Discard old part, replace with v2
    end
```

## 3. Setting Up a Reproducible Lab Environment

**Requirements:** Node.js supporting built-in `node:http` and `node:fs`, one terminal for the server, one for the client, and `curl`. The client commands below are written for **Windows PowerShell**: use `curl.exe` to avoid older PowerShell's `curl` alias. On Linux/macOS, replace `curl.exe` with `curl` and use the corresponding shell syntax.

Create a dedicated directory, such as `http-range-lab`. Inside it, create `range-lab.js` with:

```javascript
const http = require("node:http");

const versions = [
  Buffer.from("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "ascii"),
  Buffer.from("abcdefghijklmnopqrstuvwxyz", "ascii"),
];
let current = 0;

const server = http.createServer((req, res) => {
  // Admin endpoint used only in the lab to flip versions.
  if (req.method === "POST" && req.url === "/flip") {
    current = 1 - current;
    res.writeHead(200, { "Content-Type": "text/plain; charset=utf-8" });
    res.end("Now serving v" + (current + 1) + "\n");
    return;
  }

  if (req.url !== "/file") {
    res.writeHead(404);
    res.end();
    return;
  }
  if (req.method !== "GET" && req.method !== "HEAD") {
    res.writeHead(405, { Allow: "GET, HEAD" });
    res.end();
    return;
  }

  const payload = versions[current];
  const etag = '"' + "v" + (current + 1) + '"';
  const common = {
    ETag: etag,
    "Accept-Ranges": "bytes",
    "Content-Type": "application/octet-stream",
    "Cache-Control": "no-store",
  };

  if (req.method === "HEAD") {
    res.writeHead(200, { ...common, "Content-Length": payload.length });
    res.end();
    return;
  }

  const range = req.headers.range;
  const ifRange = req.headers["if-range"];
  // Lab supports a single byte range and strong ETag; multi-part ranges
  // or unsupported formats are ignored (returns 200).
  const match = typeof range === "string"
    ? /^bytes=(\d*)-(\d*)$/.exec(range)
    : null;

  if (
    match &&
    (match[1] !== "" || match[2] !== "") &&
    (!ifRange || ifRange === etag)
  ) {
    const start = match[1] === ""
      ? Math.max(0, payload.length - Number(match[2]))
      : Number(match[1]);
    const end = match[1] === ""
      ? payload.length - 1
      : (match[2] === ""
          ? payload.length - 1
          : Math.min(Number(match[2]), payload.length - 1));

    if (
      !Number.isSafeInteger(start) ||
      !Number.isSafeInteger(end) ||
      start >= payload.length ||
      start > end
    ) {
      res.writeHead(416, {
        ...common,
        "Content-Range": "bytes */" + payload.length,
        "Content-Length": 0,
      });
      res.end();
      return;
    }

    const chunk = payload.subarray(start, end + 1);
    res.writeHead(206, {
      ...common,
      "Content-Range":
        "bytes " + start + "-" + end + "/" + payload.length,
      "Content-Length": chunk.length,
    });
    res.end(chunk);
    return;
  }

  res.writeHead(200, { ...common, "Content-Length": payload.length });
  res.end(payload);
});

server.listen(8765, "127.0.0.1", () => {
  console.log("Range lab: http://127.0.0.1:8765/file");
});
```

Run in **terminal 1**:

```powershell
node range-lab.js
```

Keep this process running. Run all remaining commands in **terminal 2**, inside the same directory. `127.0.0.1` stays on your machine; no Internet, accounts, or external services are required.

The fixture intentionally uses two versions **both 26 bytes long**:

| Version | Body | ETag | Bytes |
| --- | --- | --- | ---: |
| v1 | `ABCDEFGHIJKLMNOPQRSTUVWXYZ` | `"v1"` | 26 |
| v2 | `abcdefghijklmnopqrstuvwxyz` | `"v2"` | 26 |

Endpoint `POST /flip` toggles between v1 and v2 to simulate the server updating the resource. Every time you restart `node range-lab.js`, the server resets to **v1**. This is a teaching model: the `Range` parser handles only a single range, and `If-Range` only recognizes strong ETags generated by the fixture; real applications must implement the full applicable HTTP rules.

## 4. Practice A — Checking the Representation and Downloading the First 10 Bytes

**A1 — Inspect metadata with HEAD:**

```powershell
curl.exe -sS -I http://127.0.0.1:8765/file
```

You should see `HTTP/1.1 200 OK`, `ETag: "v1"`, `Accept-Ranges: bytes`, `Content-Length: 26`, and `Content-Type: application/octet-stream`. With `HEAD`, the response has no body despite carrying the header describing the body length that would be returned for `GET`.

**A2 — Download a segment and separate headers/body:**

```powershell
curl.exe -sS -D first.headers -o part.bin -H "Range: bytes=0-9" http://127.0.0.1:8765/file
Get-Content first.headers
node -e "const f=require('node:fs'); console.log(f.readFileSync('part.bin').toString('ascii'), f.statSync('part.bin').size)"
```

Expected:

- Status is `206 Partial Content`.
- `Content-Range` is `bytes 0-9/26`, `Content-Length` is `10`, and `ETag` is `"v1"`.
- The Node.js command outputs `ABCDEFGHIJ 10`.

**Record in your log:** method, URL, `Range`, status, `Content-Range`, `Content-Length`, `ETag`, and actual bytes saved. Never rely on `Content-Length` alone to decide whether the local copy is complete.

**A3 — Reading another Range syntax:**

```powershell
curl.exe -sS -D suffix.headers -o suffix.bin -H "Range: bytes=-5" http://127.0.0.1:8765/file
Get-Content suffix.headers
node -e "console.log(require('node:fs').readFileSync('suffix.bin').toString('ascii'))"
```

Expect `206`, `Content-Range: bytes 21-25/26`, and body `VWXYZ`. For a bounded range past EOF, such as `bytes=0-999`, the server clamps the end offset to the actual last byte and returns `bytes 0-25/26`.

## 5. Practice B — Resuming the Same Version

The client now has `part.bin` holding the first 10 bytes of v1 and strong validator `"v1"`. To fetch the rest, the start offset must equal the **number of saved bytes**: 10.

**B1 — Create the exact If-Range header.** Storing the header in a file keeps the command reliable even on older Windows PowerShell versions, whose native argument-quoting rules for double quotes differ from Bash:

```powershell
Set-Content -Path if-range-v1.txt -Value 'If-Range: "v1"' -NoNewline -Encoding ascii
Get-Content if-range-v1.txt
```

The file content must be a single line `If-Range: "v1"`, including **both quotation marks** around `v1`.

**B2 — Fetch the remaining 16 bytes of the same representation:**

```powershell
curl.exe -sS -D tail.headers -o tail.bin -H "Range: bytes=10-" -H "@if-range-v1.txt" http://127.0.0.1:8765/file
Get-Content tail.headers
node -e "const f=require('node:fs'); console.log(f.readFileSync('tail.bin').toString('ascii'), f.statSync('tail.bin').size)"
```

Expect `206`, `Content-Range: bytes 10-25/26`, `ETag: "v1"`, `Content-Length: 16`, and `KLMNOPQRSTUVWXYZ 16`. If you do not see these values, **stop before concatenating** and inspect your request and server state.

**B3 — Concatenate binary files and compare with a full GET.** Only perform this after verifying the status and headers in B2:

```powershell
node -e "const f=require('node:fs'); f.writeFileSync('resumed.bin', Buffer.concat([f.readFileSync('part.bin'), f.readFileSync('tail.bin')]));"
curl.exe -sS -o reference.bin http://127.0.0.1:8765/file
node -e "const f=require('node:fs'); console.log('bytes=',f.statSync('resumed.bin').size,'equal=',f.readFileSync('resumed.bin').equals(f.readFileSync('reference.bin')))"
```

Expect `bytes= 26 equal= true`. Here, a full byte-for-byte comparison confirms the result; checking **only** 26 bytes is not enough. In systems publishing a standard checksum, you can also verify the SHA-256 of the completed file.

> **Question B:** If the server returns `200` to `Range: bytes=10-`, may you slice the last 16 bytes of the body and append them? **No.** `200` returns the entire representation. Never assume the body holds only the requested slice; replace the file or restart the download after inspecting the response.

## 6. Practice C — Resource Changes While Length Stays Identical

Keep `part.bin` (10 bytes of **v1**) and `if-range-v1.txt`. Switch the server to v2:

```powershell
curl.exe -sS -X POST http://127.0.0.1:8765/flip
curl.exe -sS -I http://127.0.0.1:8765/file
```

Expect `Now serving v2`; the new `HEAD` shows `ETag: "v2"` while `Content-Length` is still **26**.

**C1 — Attempt to resume with the old validator:**

```powershell
curl.exe -sS -D changed.headers -o changed.bin -H "Range: bytes=10-" -H "@if-range-v1.txt" http://127.0.0.1:8765/file
Get-Content changed.headers
node -e "const f=require('node:fs'); console.log(f.readFileSync('changed.bin').toString('ascii'), f.statSync('changed.bin').size)"
```

Expect `200 OK`, `ETag: "v2"`, `Content-Length: 26`, and body `abcdefghijklmnopqrstuvwxyz`. Because `If-Range: "v1"` no longer matches, the server returns the **full v2** representation.

**C2 — Handling decision:**

- **Do not** concatenate `part.bin` from v1 with any tail from v2.
- Overwrite a fresh temp file with the **entire** verified `200` body; only after receiving all bytes, promote the temp file to the target file.
- Update the saved validator to `"v2"` for future downloads.

To see the bug that length checks miss, suppose the client **omits If-Range**:

```powershell
curl.exe -sS -D unsafe.headers -o unsafe-tail.bin -H "Range: bytes=10-" http://127.0.0.1:8765/file
Get-Content unsafe.headers
node -e "const f=require('node:fs'); const mixed=Buffer.concat([f.readFileSync('part.bin'),f.readFileSync('unsafe-tail.bin')]); console.log(mixed.toString('ascii'),mixed.length)"
```

The server returns `206`, yet the concatenated output is `ABCDEFGHIJklmnopqrstuvwxyz`—exactly **26 bytes** long while matching neither v1 nor v2. This is a mixed-representation corruption bug: `Range` specifies only **offsets**, whereas `If-Range` with a strong validator guarantees **the same version**.

**Question C:** If a server provides only a weak ETag `W/"v2"`, can you send that value verbatim in `If-Range`? **No.** Clients must not send a weak ETag in `If-Range`; without a strong validator, the safe choice is re-downloading the full file or using another explicitly designed verification mechanism.

## 7. Practice D — Unsatisfiable Range and Ignored Range

The server is at v2 after Practice C.

**D1 — Request beyond file length:**

```powershell
curl.exe -sS -D invalid.headers -o invalid.bin -H "Range: bytes=50-" http://127.0.0.1:8765/file
Get-Content invalid.headers
node -e "console.log(require('node:fs').statSync('invalid.bin').size)"
```

Expect `416 Range Not Satisfiable` and `Content-Range: bytes */26`; the fixture's body is 0 bytes. In a real client, recheck the local byte count, validator, total length, and whether the representation changed. Never treat `416` by default as a completed download.

**D2 — Server ignores multi-range unsupported by the fixture:**

```powershell
curl.exe -sS -D ignored.headers -o ignored.bin -H "Range: bytes=0-1,4-5" http://127.0.0.1:8765/file
Get-Content ignored.headers
node -e "console.log(require('node:fs').statSync('ignored.bin').size)"
```

The fixture returns `200 OK` and 26 bytes. In practice, a server supporting multiple ranges may return `206` with `Content-Type: multipart/byteranges; boundary=...`, where each part has its own `Content-Range`. This lesson intentionally uses **one range at a time**. Never treat a multipart body as a contiguous byte slice.

**D3 — Verify another valid range of v2:**

```powershell
curl.exe -sS -D small.headers -o small.bin -H "Range: bytes=0-1" http://127.0.0.1:8765/file
Get-Content small.headers
node -e "console.log(require('node:fs').readFileSync('small.bin').toString('ascii'))"
```

Expect `206`, `Content-Range: bytes 0-1/26`, body `ab`. Exercises D1–D3 show a server can respond in **three different ways** to requests that all contain `Range`.

## 8. Result Verification Log

Fill in or compare against this table after running all steps. Before step A, the server is on v1; after `POST /flip` in C, the server is on v2.

| Step | Notable Request | Status | Content-Range | ETag | Expected Body |
| --- | --- | --- | --- | --- | --- |
| A1 | `HEAD /file` | `200` | None | `"v1"` | None |
| A2 | `GET`, `bytes=0-9` | `206` | `bytes 0-9/26` | `"v1"` | `ABCDEFGHIJ` |
| A3 | `GET`, `bytes=-5` | `206` | `bytes 21-25/26` | `"v1"` | `VWXYZ` |
| B2 | `GET`, `bytes=10-` + `If-Range: "v1"` | `206` | `bytes 10-25/26` | `"v1"` | `KLMNOPQRSTUVWXYZ` |
| C1 | Same as B2, server now v2 | `200` | None | `"v2"` | `abcdefghijklmnopqrstuvwxyz` |
| C (no If-Range) | `GET`, `bytes=10-` | `206` | `bytes 10-25/26` | `"v2"` | `klmnopqrstuvwxyz` |
| D1 | `GET`, `bytes=50-` | `416` | `bytes */26` | `"v2"` | Empty |
| D2 | `GET`, multi-range | `200` | None | `"v2"` | Full 26 bytes |
| D3 | `GET`, `bytes=0-1` | `206` | `bytes 0-1/26` | `"v2"` | `ab` |

If your results differ, check which version the server is currently on: `POST /flip` **toggles** v1 ⇄ v2; restart the server to reset to v1 and rerun in order.

## 9. Designing a Safe Resume Workflow for a Real Application

A real downloader must store **metadata alongside the temp file**: final URL, saved byte count, strong ETag (if any), expected representation length (if known), requested content variant, and verification state. Atomically replace the target file upon completion so partial files are never mistaken for valid files.

Decision pseudocode:

```text
Have temp file of n bytes with strong ETag E?
  No  -> send full GET into a new temp file.
  Yes -> GET resource with Range: bytes=n- and If-Range: E.

If 206 received:
  - Parse Content-Range; unit must be bytes, start must equal n.
  - Check end, total length, ETag, and content variant.
  - Verify actual received body matches the returned range byte count.
  - Append to temp file only after all checks are consistent.
  - On completion, verify total bytes and checksum if available.

If 200 received:
  - This is the full body of the selected representation.
  - Do not append; write into a new temp file, verify, then replace target.

If 416 received:
  - Check Content-Range: bytes */N and current validator.
  - If n = N and same representation, verify the existing file.
  - If evidence is insufficient, refresh metadata or restart from scratch.

If connection error, truncated body, unexpected redirect, or 5xx:
  - Do not mark complete.
  - Preserve valid checkpoint; retry with limits and recheck validator.
```

**Checks required before appending data:**

1. **Range:** status is `206`; `Content-Range` uses `bytes` and start offset matches the checkpoint offset exactly. Temp file has the recorded byte size. If the response contradicts this, abort appending.
2. **Version:** strong ETag matches the checkpoint. If the validator differs, is missing, or the response lacks proof, do not append to the old checkpoint.
3. **Representation:** requests must select the same representation. `Accept-Encoding`, `Accept-Language`, `Accept`, cookies, authorization, or server config can cause the same URL to yield different bytes. For raw byte downloads, you can request `Accept-Encoding: identity` and verify the response applies no unexpected content coding; never assume the server obeys blindly.
4. **Completeness:** if total N is known, mark complete only when exactly N bytes exist **and** the content passes appropriate verification. Length or strong ETag alone do not substitute for a cryptographic hash when strict integrity is needed.
5. **Caching and redirects:** `Cache-Control`, `ETag`, `Vary`, and `Location` can affect which representation is returned. Across redirects or CDNs, track the final URL and actual received validator; never assume two endpoints always emit identical bytes.
6. **Connections and framing:** HTTP/1.1 can use `Content-Length` or chunked transfer; HTTP/2 and HTTP/3 use different framing. Regardless of version, `Range`, `206`, `200`, `416`, and `Content-Range` remain at the HTTP semantics layer; verify **actual received body bytes** when a connection drops mid-transfer.

**Note on other statuses:** Clients may encounter `3xx` redirects, `401/403` permission errors, `404` missing resource, `429` rate limits, `5xx`, or TLS/timeout failures. Never treat them as valid byte slices merely because the response has a body. If also sending cache headers like `If-None-Match`, preconditions may run before `Range` and yield `304`, so logic must branch on the actual status.

## 10. Applied Questions and Completion Criteria

**Scenario 1.** Client has saved the first 1 MiB and sends `Range: bytes=1048576-`; server returns `206` with `Content-Range: bytes 0-99/5000000`. Should it append?

**Answer:** No. The start offset in `Content-Range` does not match the 1 MiB offset; the response does not match the client's checkpoint.

**Scenario 2.** Client received `ETag: W/"x7"` on a `GET`. Can it use `If-Range: W/"x7"` to resume?

**Answer:** No. `If-Range` with an entity tag must use a strong ETag; a weak validator does not guarantee the byte-for-byte equivalence required for concatenation.

**Scenario 3.** Versions v1 and v2 are both 26 bytes; after resuming, the assembled file is also 26 bytes. Why can we not conclude success yet?

**Answer:** Matching size does not prove the content came from a single consistent representation. Practice C produced `ABCDEFGHIJklmnopqrstuvwxyz`—right length, yet a corrupted mix of v1 and v2.

**Scenario 4.** Server returns `416`, `Content-Range: bytes */4096`; client locally holds 4096 bytes. Is the file guaranteed complete?

**Answer:** Not enough evidence. You must verify those 4096 local bytes belong to the **same representation**, matching validator, and pass integrity checks; otherwise refresh metadata or re-download.

**Scenario 5.** Why is `Accept-Ranges: bytes` in `HEAD` insufficient to append data from a subsequent `GET`?

**Answer:** That header only advertises capability. The server may still ignore `Range`, or the representation may have changed between requests. Final decisions depend on status, `Content-Range`, validator, and actual body of the **GET response itself**.

**Self-assessment:** You complete this lesson when you can (a) run the server, (b) prove `resumed.bin` matches `reference.bin` before switching versions, (c) observe a mismatched `If-Range` yielding `200`, (d) reproduce a mixed-representation file with valid length when omitting `If-Range`, and (e) explain how to handle `206`/`200`/`416` without corrupting data.

**Cleanup:** press `Ctrl+C` in terminal 1 to stop the server. All files created by this practice remain inside the learner's lab directory.
