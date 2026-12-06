# Shorter-Than-Expected Input, Interrupted Connections, and Incomplete Data

## 1. Why doesn't receiving an HTTP status guarantee complete data?

A sales application calls `GET /v1/orders/O-501` and sees `200 OK`, yet while receiving the JSON, the TCP connection closes. Another application downloads an NDJSON report, processes 600 of 1,000 lines, and loses connection. In a third case, a client uploads a large file via `POST` yet only sends half the request body.

These scenarios all involve **incomplete data**, yet detection and consequences differ:

- If an HTTP response declares `Content-Length: 1000` yet drops after 600 bytes, this is an **incomplete HTTP message**.
- If an HTTP/1.1 response lacks `Content-Length`/`Transfer-Encoding` and is delimited by **closing the connection**, EOF may be valid for HTTP framing yet **does not prove** business content is complete.
- If the HTTP message is complete yet the gzip stream is broken, JSON is missing `}`, or the report lacks its closing record, this is a **content-decoding / structural / business-contract error**.
- If DNS, TLS, or TCP fails before any response arrives, **no HTTP status code even exists** to interpret.

> **Principle:** separate **completion at the HTTP framing layer**, **completion of representation decoding/parsing**, and **completion of the business transaction**. Receiving `200 OK` does not confirm a full body; receiving EOF does not always confirm complete data either.

This lesson belongs to the **Content Transfer** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module covers the HTTP request–response journey across URLs, methods, statuses, headers, bodies, protocol versions, and connections; practicing message inspection, caching, redirects, content negotiation, and transport errors so client–server communication stays semantically sound.

### Learning objectives

After this lesson, you can:

1. Distinguish bodies shorter than `Content-Length`, HTTP/1.1 chunked missing the last chunk, close-delimited responses, and stream resets.
2. Understand when an HTTP parser can **conclude a message is incomplete** and when extra business signals are required.
3. Apply `HEAD`, `1xx`, `204`, `205`, `304`, and `CONNECT` exceptions so you never raise false incomplete errors.
4. Diagnose client disconnects, servers stopping upload reads, gateway timeouts, and bodies truncated after headers arrive.
5. Separate HTTP framing errors from content coding, UTF-8, JSON, NDJSON, and checksum errors.
6. Practice with Java `HttpClient`, a local loopback Java server creating controlled failure modes, JavaScript `fetch`, and `curl`.
7. Design suitable retries, idempotency, connection cleanup, limits, and telemetry.

## 2. Three layers of completeness checks

Imagine a report-export response:

```mermaid
flowchart TD
    A["HTTP parser receives status and headers"] --> B{"HTTP message complete per framing?"}
    B -- "No" --> C["Framing/transport incomplete"]
    B -- "Yes" --> D{"Content decoding and media type parse succeed?"}
    D -- "No" --> E["Gzip/br, UTF-8, JSON/CSV parse error"]
    D -- "Yes" --> F{"Business contract complete?"}
    F -- "No" --> G["Missing records, footer, count, checksum, or commit status"]
    F -- "Yes" --> H["Safe to publish complete result"]
```

| Layer | Question | Common signals | What it does NOT prove |
|---|---|---|---|
| **HTTP framing** | Did the full message arrive? | N bytes per CL, last chunk, stream end | Whether JSON is valid/schema-complete |
| **Representation** | Did bytes decode/parse validly? | Gzip footer/checksum, UTF-8, JSON parser | Whether all expected business records arrived |
| **Business logic** | Did the operation truly complete? | Count, end marker, transaction/commit, business checksum | That the HTTP connection will stay alive forever |

An outcome should only be marked **complete for application purposes** when all relevant layers succeed. Never equate "already read a few JSON objects" with "imported the entire report."

### Running example

Resource `/v1/reports/R-42/download` returns NDJSON lines:

```text
{"type":"record","id":"O-501","status":"paid"}
{"type":"record","id":"O-502","status":"shipped"}
{"type":"end","count":2}
```

The three lines are an **illustrative contract**: the `type=end` line is a **business** end marker, not the HTTP/1.1 last-chunk symbol. A proxy or server might cut off content before the ending line, and the client only knows the report is short if it requires the end marker or count.

## 3. How HTTP/1.1 determines message end

In HTTP/1.1, the receiver reads the request/status line and headers, then determines body length via precedence rules.

| Case | End of HTTP message | Key note |
|---|---|---|
| Response to `HEAD`, `1xx`, `204`, `304` | Right after header section | Do not read body even if metadata mentions hypothetical length |
| `2xx` response to traditional `CONNECT` | Switches to tunnel after headers | Subsequent bytes are not an HTTP response body |
| `Transfer-Encoding` ending in `chunked` | Last chunk `0` and trailer termination | Missing last chunk means incomplete message |
| Valid `Content-Length: N`, no TE | Exact **N content bytes** | EOF after fewer than N bytes is incomplete |
| HTTP/1.1 **request** without CL/TE | Body length **0 bytes** | Never wait for socket close to read request body |
| HTTP/1.1 **ordinary response** without CL/TE | Connection close | Cannot distinguish server intentionally ending there from mid-content drop |

If a message carries both `Transfer-Encoding` and `Content-Length`, **the sender produced an invalid message**. HTTP/1.1 gives TE framing precedence on receipt, yet this input is a dangerous ambiguity signal; the server may reject it, and intermediaries must not retain an old CL when forwarding a TE message.

**Never pick** the first or last CL value when headers contain conflicting values. A message with conflicting length metadata is **malformed**, not "shorter than some chosen number" free for guessing.

### When can the parser be certain bytes are missing?

If framing provides **an explicit end signal** and the receiver has not seen it yet — CL missing N bytes, chunked missing last chunk, HTTP/2–3 stream reset — the message is incomplete. If a response relies on **connection close** without length or end markers, the receiver has weaker evidence of completeness.

## 4. Request shorter than `Content-Length`: server waits for more bytes

Example HTTP/1.1 request with framing declaring 12 bytes:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: text/plain
Content-Length: 12

hello
```

This is a **scenario illustration**, not a complete valid request: the actual body only has **5 ASCII bytes** `hello`, missing **7 bytes** vs. `Content-Length: 12`.

On the server side:

1. The HTTP parser read headers and knows per rules the body must be **12 octets**.
2. After receiving `hello`, the parser only has **5/12 bytes**.
3. If the socket stays open, the server may **wait for 7 more bytes**, never stopping at the letter `o`.
4. If EOF or connection reset arrives, the request is incomplete.
5. The server must not pass incomplete data to the handler as a valid body or commit business state assuming the request was complete.

### Why isn't this just a `Content-Type` error?

Even if the body looks like JSON with a closing `}`, **the HTTP parser must still obey CL**. HTTP never determines body end using JSON closing braces, newlines, or application sentinel strings.

### What may be observed on the client

- Client sends headers then drops mid-upload: may get an I/O exception, timeout, or connection reset.
- Server may choose to return an HTTP error like `400 Bad Request` or `408 Request Timeout` depending on timing and implementation, with **no guarantee** a specific status always reaches the client.
- If the server processed side effects before detecting the error, the business outcome may be **uncertain** from the client's view; rely on contract/idempotency rather than inferring from exceptions.

## 5. Response shorter than `Content-Length`: client already saw `200` yet still fails

Response example:

```text
HTTP/1.1 200 OK\r\n
Content-Type: text/plain\r\n
Content-Length: 12\r\n
Connection: close\r\n
\r\n
hello
[TCP FIN / socket close]
```

This is **illustrative escaped notation**, not a raw packet capture; the bracketed line is a comment.

The HTTP parser must read **12 bytes**, yet the server only sent **5 bytes**, missing **7 bytes**. The server sending `Connection: close` **does not legitimize** the 5-byte body, because CL already fixed the response length.

```mermaid
sequenceDiagram
    participant S as HTTP/1.1 Server
    participant C as HTTP/1.1 Client
    S-->>C: HTTP/1.1 200 OK, Content-Length: 12
    S-->>C: Body bytes "hello" (5 bytes)
    S--xC: Closes/resets connection before remaining 7 bytes
    Note over C: Response body incomplete despite status 200
    Note over C: Do not use "hello" as complete content
```

**Distinguish:** `200 OK` reports the processing status when the response was created; it is **not a delivery receipt that all content reached the client**. An HTTP client may receive status/headers first and then encounter premature EOF while reading the body.

### What if the server sent 12 bytes yet the application only read 5 bytes?

That may happen because the client **deliberately stopped reading**, canceled, or closed the stream. In that case, do not blame the server for sending short; inspect client read logs/status and transport events. **Enough bytes on the network** differs from **application consumed all bytes**.

## 6. Content-Length can be accurate yet business payload is still missing

Suppose the origin was supposed to export 1,000 records, yet due to a bug generated only 600 and **set CL to the exact byte count of those 600 records**. The HTTP message completes per CL; JSON/NDJSON also parses cleanly.

The remaining gap is **business completeness**: the app expected 1,000 records, yet the message held only 600. The HTTP parser knows nothing about expected row counts.

| Check | Example result |
|---|---|
| CL equals bytes received | Pass |
| H1 message ends per framing | Pass |
| JSON/NDJSON parser | May pass |
| All 1,000 records per business requirement | **Fail** |

**Defense:** APIs define counts, cursors/snapshots, end markers, business checksums, or job statuses when appropriate. Never treat `Content-Length` as a record count.

## 7. Chunked missing last chunk: differs from close-delimited responses

A valid HTTP/1.1 chunked response has a body like:

```text
5\r\nhello\r\n0\r\n\r\n
```

That means a chunk size `5` (hex), five bytes `hello`, then **zero-sized last chunk** and trailer termination. Total raw transfer-coded body in the example is **15 bytes**, while application content is only **5 bytes**.

### Truncated case

```text
5\r\nhello\r\n
[connection closes here; no final "0\r\n\r\n"]
```

Upon receiving the 5 bytes `hello` without **receiving the last chunk**, the receiver must treat the **chunked message as incomplete**. Never assume connection closure is equivalent to the last chunk.

### Does this still apply if JSON already parsed?

**Yes.** Content `hello` may be completely valid as `text/plain`, and a JSON record may already have parsed cleanly, yet **framing is still incomplete**. Never mark a download/import successful merely because early records looked valid.

## 8. A chunk cut mid-way is even easier to detect

For example, a chunk header declares 10 bytes (hex `A`), yet only 6 data bytes arrive:

```text
A\r\n
123456
[EOF]
```

The receiver is still waiting for the **remaining 4 data bytes**, CRLF after chunk data, further chunks, and the last chunk. This is **incomplete chunk framing**. A protocol-compliant HTTP stack cannot finish the chunk at EOF and hand half a body to the app as success.

### Related chunked errors

- Chunk size has invalid characters or fails to parse as **hexadecimal**.
- Missing CRLF after chunk-size or chunk-data.
- Chunk size exceeds limits or overflows numeric type.
- Zero-sized last chunk arrives yet **trailer section fails to terminate validly**.
- Sending both `Transfer-Encoding` and `Content-Length` as if both were co-equal framing sources.

**Malformed** and **incomplete** are distinct: malformed means invalid syntax/rules, whereas incomplete means the ending/bytes required by framing never arrived. Both can happen in practice. Log them as distinct error classes for diagnosis.

## 9. Close-delimited responses: EOF can be framing-valid yet semantically insufficient

An ordinary HTTP/1.1 response with no CL, no TE, and outside no-body exceptions can be **delimited by connection close**:

```text
HTTP/1.1 200 OK\r\n
Content-Type: text/plain\r\n
Connection: close\r\n
\r\n
hello
[connection closes]
```

By framing, the response can finish when the connection closes. From the client's perspective, however, it **cannot rely on EOF alone** to know whether the server originally meant to send `hello` or `hello-world-report-of-1000-records`.

### Three easily confused cases

| Case | Does HTTP know data is missing? | Why |
|---|---|---|
| CL=12 yet 5 bytes received before close | **Yes** | Knows 7 bytes are missing |
| Chunked without last chunk before close | **Yes** | Missing mandatory end marker |
| Close-delimited response sends 5 bytes then closes | **Uncertain** from framing | Close is the delimiter, yet no expected byte count was declared |

Because of this risk, prefer framing with explicit length/termination when building applications that verify integrity. If close-delimited is genuinely used, add appropriate **checksums, record counts, footers, or business expectations**.

### "Got EOF" does not mean "saved successfully"

In streaming responses, the app might receive half a file before the server closes. Even if the HTTP parser concludes close-delimited normally, the consumer still needs to verify file validity, checksum/record count, or end marker per contract.

## 10. Missing `Content-Length` in a request differs from missing CL in a response

An HTTP/1.1 **request** without `Transfer-Encoding` and `Content-Length` has a body length of **0 bytes** under framing. It does **not** use close-delimited to "read until the client closes the socket" like certain responses.

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json

```

This request **has a zero-length body** per framing. If the endpoint requires JSON, the handler can report an empty/invalid body, yet the parser must not wait for EOF looking for a body.

### Two error types to distinguish

- **Missing framing or 0-byte body declared:** message may be HTTP-syntactically valid, yet the application requires content and returns an error per API contract.
- **Declaring CL=N and sending fewer than N bytes:** incomplete HTTP message; must not turn into a valid empty request body.

This is a key difference between an **API validation error** and a **transport / message-framing error**.

## 11. No-body responses must take precedence before CL/TE

An HTTP parser cannot treat CL as the first rule for every response.

| Case | Has HTTP response body? | End rule |
|---|---|---|
| Response to `HEAD` | **No** | Right after header section |
| `1xx` | **No** | Informational response ends at headers; final response may follow |
| `204 No Content` | **No** | Ends at headers; sender must not send CL/TE |
| `304 Not Modified` | **No** | Ends at headers |
| `205 Reset Content` | **Must not generate content** | Zero length must be expressed validly, e.g., CL=0 |
| Traditional H1 `2xx` to CONNECT | **Tunnel**, not response content | Tunnel bytes follow headers |

HEAD example:

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 28
ETag: "p42-v7"

```

**Never conclude the HEAD response is missing 28 bytes.** CL if properly sent for HEAD can describe the length of a hypothetical GET representation. HEAD responses **have no body**, even though GET on the same URI has 28 bytes of JSON.

Likewise, `304` can carry CL metadata describing the corresponding `200 OK` response's length per rules, yet **there is no 304 body to wait for**.

### Why does `205` differ from `204` in framing details?

`205` must generate no content and needs to express zero-length validly (such as `Content-Length: 0`). By contrast, `204` **must not** send CL/TE. Do not route all "no-data" statuses through one code path that blindly injects `Content-Length: 0`.

## 12. HTTP/2: clean stream end vs. RST_STREAM

HTTP/2 does not use `Transfer-Encoding: chunked`; it uses **HEADERS/DATA frames** and stream end.

```mermaid
sequenceDiagram
    participant S as HTTP/2 Server
    participant C as HTTP/2 Client
    S-->>C: HEADERS :status=200, content-type=application/json
    S-->>C: DATA frame 1
    S-->>C: DATA frame 2
    S-->>C: Final DATA frame + END_STREAM
    Note over C: HTTP/2 response complete per stream framing
```

If the server/client sends `RST_STREAM` due to error or cancellation before finishing, that is an **abnormal stream termination**, never to be treated as an `END_STREAM` completing data. If a connection fails with multiple unfinished streams, the client must classify each exchange appropriately rather than treating "connection lost" as a completion signal.

### `Content-Length` remains meaningful on HTTP/2

HTTP/2 can carry `content-length: N`. When present, it must match content volume per message semantics; mismatch can make the message **malformed**, even though H2 has its own stream framing.

| Case | Conclusion |
|---|---|
| Valid stream end, no CL, JSON parses cleanly | HTTP stream may be complete |
| Valid stream end yet CL mismatches content volume | Malformed message per H2 rules |
| RST_STREAM before body completes | Do not recognize body as complete |
| HEAD response no DATA, valid stream end, CL describes GET | **Not** missing body |

**One DATA frame is not one JSON record.** H2 can split content along any frame boundaries dictated by flow control; the application parser must still assemble full bytes, UTF-8 characters, and record delimiters.

## 13. HTTP/3: QUIC FIN, RESET_STREAM, and incomplete responses

HTTP/3 uses **QUIC streams** to carry HTTP messages. A request stream carries HTTP/3 frames such as HEADERS and DATA; valid QUIC stream termination is the final stream-layer signal when HTTP structure is also valid.

| HTTP/3 observation | Interpretation |
|---|---|
| DATA frames and valid request stream end | Stream framing may be complete |
| `Content-Length` present yet mismatches actual content | Malformed per H3 semantics |
| QUIC stream reset before completion | Abnormal termination; **do not** assume body is complete |
| Connection closed due to error while stream still open | Exchange may be incomplete |
| HEAD/204/304 no DATA, valid stream termination | **Not** a missing body |

**HTTP/3 has no `Transfer-Encoding: chunked`**; do not wait for a `0` chunk-size like in HTTP/1.1. Frame/stream boundaries also **do not** align with application NDJSON lines or SSE events.

### Clean stream closure still does not guarantee enough business records

Suppose a server emits 600 NDJSON lines and cleanly closes the HTTP/3 stream, while the business contract expects 1,000 records. The gap shifts up to **business completeness**. Clients need counts, snapshot versions, end markers, or similar rules.

## 14. TCP FIN, TCP RST, TLS, and HTTP message end are not the same

A common bug is equating "socket closed" with "HTTP ended cleanly."

| Event | Layer | What can be concluded |
|---|---|---|
| TCP FIN | TCP | Peer sends no more bytes in that direction; **insufficient** to declare HTTP message complete if CL/chunked is unfinished |
| TCP RST | TCP | Connection was reset; unfinished exchanges may fail |
| TLS close notification or TLS error | TLS | Close state/integrity of encrypted channel; does not replace HTTP framing |
| H1 CL read exact N bytes | HTTP/1.1 | Message body complete per length if no other errors |
| H1 last chunk and trailer end | HTTP/1.1 | Chunked message complete per framing |
| Valid H2 `END_STREAM` | HTTP/2 | Stream end per version |
| Valid H3 QUIC stream end | HTTP/3 | Stream end per version |
| NDJSON `{"type":"end"}` | Application protocol | Business signal; verify against count/checksum |

Not every TCP FIN causes an error, nor does absence of RST mean data is complete. HTTP/1.1 keep-alive can keep a connection open after a message **already completed via CL/chunked**; no FIN is waited on then.

### Why shouldn't an H1 parser "read until idle"?

If the parser saw `Content-Length: 1000`, received 800 bytes, and the connection stays open, silence for a few seconds **does not substitute** for the missing 200 bytes. Timeout can make the application give up waiting, yet the outcome must be **timeout/incomplete**, never shrinking CL down to 800.

## 15. Timeouts, EOF, resets, and active cancellation: four distinct causes

| Symptom | Typical source | How to classify |
|---|---|---|
| **Idle/read timeout** | Waiting for body longer than limit | Timeout with incomplete body |
| **Overall request deadline** | Total request/response exceeds SLA | Deadline exceeded; business outcome may be uncertain |
| **Premature EOF** | Peer closes connection before expected bytes | Premature EOF / incomplete message |
| **Connection reset** | TCP RST, proxy/origin abort | Transport error; check received bytes |
| **Client cancellation** | User leaves page, `AbortController.abort()`, closes stream | Intentional cancellation; do not automatically treat as server error |
| **H2/H3 stream reset** | Stream abort/error | Incomplete stream if no valid completion |

### Important point about HTTP statuses

Codes `400`, `408`, `413`, `502`, and `504` can appear in some situations yet **do not map 1–1** to a single cause:

- `400 Bad Request`: may be caused by malformed request / invalid framing detected and responded to by the server.
- `408 Request Timeout`: server may generate when failing to receive a complete request within the deadline.
- `413 Content Too Large`: server rejects over-limit content.
- `502 Bad Gateway`: gateway received an invalid response from upstream or could not complete its intermediary role.
- `504 Gateway Timeout`: gateway did not receive the needed response from upstream in time.

**If the connection drops before a valid HTTP response, there may be no status code at all.** Avoid writing code that maps every socket error = 500 or every timeout = 504.

### Timeout does not tell whether the server committed

For `POST /v1/orders`, the server may have committed the order while the response to the client dropped. From a client-side exception, **you cannot deduce** "the order definitely does not exist."

## 16. Response status and body can arrive at two different times

An HTTP client can receive headers early and read the body as a stream.

```mermaid
sequenceDiagram
    participant C as Java/Browser client
    participant G as Gateway
    participant S as Origin server
    C->>G: GET /v1/reports/R-42/download
    G->>S: GET upstream
    S-->>G: 200 OK + Content-Length: 100000
    G-->>C: 200 OK headers
    Note over C: Client knows status, has not received all content yet
    S-->>G: 60000 content bytes
    G-->>C: Partial content
    S--xG: Disconnect / error mid-body
    Note over C,G: Incomplete response despite 200
```

Once headers have been sent to the client, the gateway normally **cannot change the status line `200` to `502` within the already-started response**. It can cancel the stream, close the connection, or handle errors as protocol capabilities permit.

### Why distinguish status success from stream success?

A downloader might create `report.csv` right after `200` before all bytes arrive. If that file is exposed to users when the stream fails, they receive a **truncated file**. Write to a **temporary file**, verify completeness, and only then publish / atomically rename when system conditions permit.

## 17. Incomplete uploads: client to origin can break at multiple hops

Real-world path can consist of:

```mermaid
flowchart LR
    C["Client upload"] --> P["Edge proxy"]
    P --> G["API gateway"]
    G --> O["Origin HTTP server"]
    O --> A["Handler/storage"]
```

A request declaring `Content-Length: 5000000` can:

- Be canceled by the client after 2 MiB; edge detects an incomplete request body.
- Be buffered completely by edge and then forwarded to origin with new framing.
- Be translated by the gateway from an HTTP/2 stream to HTTP/1.1 chunked.
- Hit an origin timeout mid-body even though edge already received it all; identify **which hop** failed.

**Do not look only at a browser header and assume the upstream origin saw that exact header.** Gateways can reframe, decompress, or buffer; when troubleshooting, log version, framing, bytes, and connection state **per hop**.

### If a request is incomplete, should the business handler run?

Good design lets the HTTP parser/ingress verify framing and limits before treating a request body as complete. Some frameworks allow handlers to **stream content early**; in that case the handler may already have consumed partial bytes before discovering the stream failed. Such side effects require **staging, rollback, or idempotent operations**, never assuming "handlers only run after the full body."

## 18. `Expect: 100-continue` and early server rejection of uploads

An HTTP/1.1 client can send headers first:

```http
POST /v1/files HTTP/1.1
Host: api.shop.example
Content-Length: 5000000
Content-Type: application/octet-stream
Expect: 100-continue

```

The server can return `100 Continue` for the client to proceed with sending the body, or return a **final response** early if rejecting the request, e.g., due to authentication/size policy.

**Distinguish two cases:**

1. **Genuinely broken request**: client meant to send N bytes, started sending, and dropped before N. The HTTP parser can conclude the request is incomplete.
2. **Intentional early rejection**: server decides to reject based on headers before the full body is sent and closes/cancels appropriately. This is not automatically proof of a "client CL bug" or that the client must finish sending the body to get the error response.

`100 Continue` **has no response body** and is not the final status of the exchange. Nor does it **replace** CL/chunked rules when transmitting the request body.

### Avoiding two-sided hangs

If the client waits for a response before sending the body while the server waits for all CL bytes before emitting any signal, both sides can hang until timeout. Standard HTTP clients manage Expect timers; avoid writing custom drivers that wait for "100 forever."

## 19. `Content-Encoding: gzip/br`: full HTTP bytes can still fail decoding

A response may declare:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 120

[120 valid or invalid gzip bytes]
```

The bracketed line is only a comment, **not 120 raw bytes**.

Suppose the HTTP parser read exact **120 bytes** per CL. It can conclude **HTTP message framing is complete**. Yet if gzip bytes are corrupted, missing the gzip trailer, or failing checksum verification, **the gzip decoder can still error**.

| Check | Possible outcome |
|---|---|
| Read exact 120 bytes per CL | PASS |
| Valid gzip decoder | FAIL |
| JSON parser receives data | Cannot run or FAIL |
| Business result complete | Not verified |

### What if both HTTP bytes and gzip trailer are missing?

Those can be **two errors observed at related layers**. Logs should capture what was detected first: incomplete HTTP framing or decoder failure. Do not log only `JSON parse failed` and lose the dropped-connection root cause.

### Watch out for auto-decompression

Browser `fetch` typically decodes content coding automatically for JavaScript. Some HTTP clients also support automatic decompression per config. **Content-Length of a gzip response**, if present, describes encoded content bytes; `response.text().length` or post-decompression byte counts **need not equal CL**. Never detect "missing bytes" by comparing quantities from two different layers.

## 20. UTF-8, JSON, NDJSON, and CSV: a complete message is still not enough

### UTF-8 and truncated characters

The character `ổ` normally uses **3 UTF-8 bytes**. If the stream cuts off after the character's first byte, a strict UTF-8 decoder must error at completion rather than treating a replacement character as valid data. With streaming decoders, keep state across buffers.

### JSON document missing closing brace

Example:

```text
{"id":"O-501","status":"paid"
```

Even if HTTP framing completed with this exact byte count, the JSON parser still reports an **invalid/incomplete JSON document**. This is a representation error, not necessarily an HTTP CL error.

### NDJSON with only a few records

```text
{"id":"O-501","status":"paid"}\n
{"id":"O-502","status":"ship
```

The first record is valid; the second is incomplete. An NDJSON parser must buffer the partial line, detect EOF, and apply the contract policy. If HTTP framing completes while the final line lacks LF, some systems still permit the final line; however, **JSON parsing must succeed** and the contract must state that policy explicitly.

### Multi-line CSV

A CSV record may have quoted fields containing newlines, so **one physical line is not always one record**. A truncated response may leave a quoted field unclosed even after many `readLine()` calls succeeded.

**Conclusion:** HTTP status and byte count alone are **not enough** to verify that a JSON array, NDJSON stream, CSV file, or report contains expected data.

## 21. Business end markers, record counts, and checksums

For streaming APIs, define explicit business completion signals:

```text
{"type":"record","id":"O-501"}
{"type":"record","id":"O-502"}
{"type":"end","count":2,"version":"r42-v3"}
```

The client can verify:

1. HTTP message/stream **ended validly**.
2. All lines parse as JSON per schema.
3. Exactly **one valid end marker** appears at the end per contract.
4. Received record count matches `count` and snapshot/version if required.
5. Business checksum/signature if the contract checks content integrity, verified using the appropriate algorithm/key.

### Do not equate footer with last chunk

In HTTP/1.1 chunked, last chunk `0` is a **framing** end marker. `{"type":"end"}` is **application data**. A response with a complete last chunk yet missing its end marker is HTTP-complete **yet business-incomplete** per contract.

### Content-coding checksums are not business signatures

Gzip has a checksum/trailer to catch certain byte corruptions, yet it is no proof that all 1,000 expected rows were generated or that the source is trustworthy. When auditability or tamper protection is needed, use appropriate business-layer integrity/authenticity mechanisms.

## 22. Caches must never turn a short-bodied response into a complete entry

A cache may receive:

```http
HTTP/1.1 200 OK
ETag: "report-r42-v3"
Cache-Control: public, max-age=60
Content-Length: 100000
Content-Type: application/octet-stream

[only 60000 bytes before connection drops]
```

**Never serve these 60,000 bytes as if they were a stored 100,000-byte complete representation** simply because headers say `200` or `max-age=60`. HTTP caches have specific rules for partial/incomplete responses; a compliant cache may retain incomplete portions under certain conditions to finish via range requests, yet **must never falsely present the partial copy as complete**.

### ETag and Range when resuming downloads

If the system supports ranges:

```http
GET /v1/files/F-42 HTTP/1.1
Host: api.shop.example
Range: bytes=60000-
If-Range: "report-r42-v3"

```

The client must inspect status `206 Partial Content`, `Content-Range`, validator, total size, and actual received bytes. If the server returns `200 OK` in full, **never** blindly append the new response onto the old 60,000 bytes.

### When `Content-Encoding` is present

Range byte offsets apply to the **selected encoded representation**. If the prior response was gzipped, **gzip byte offsets do not correspond to byte positions in decompressed JSON**. Resume only matching variants with matching validators; never stitch gzip and identity slices arbitrarily.

## 23. Redirects and content negotiation: multiple HTTP responses are not one body

A client GETs a URL, receives `307 Temporary Redirect`, and then GETs the new URI. Those are **two HTTP exchanges/responses**, each with its own framing and timeout.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Target server
    C->>G: GET /v1/reports/R-42
    G-->>C: 307 Location: /v2/reports/R-42
    C->>S: GET /v2/reports/R-42
    S-->>C: 200 + Content-Length: N
    S-->>C: Body short of N bytes then errors
    Note over C: Successful redirect does not rescue incomplete final body
```

**Never add Content-Length from a redirect response to the final response's length.** Browsers/clients may auto-follow redirects, so actual network requests differ from the single API call seen in code.

### Negotiation affects expected bytes

`Accept: application/json`, `Accept-Language`, and `Accept-Encoding: gzip, br` can yield **different selected representations**. Gzip Content-Length does not equal decompressed identity JSON bytes; when diagnosing mismatches, align coding, `Vary`, ETag, and HTTP version.

## 24. Proxies/API gateways must distinguish upstream errors before vs. after forwarding headers

A gateway can generate `502`/`504` if upstream fails **before response headers are forwarded**. Once the gateway emits `200 OK` and partial body down to the client, however, it normally cannot change the status mid-response.

| Failure timing | What can the gateway do? | What must the client do? |
|---|---|---|
| Before receiving headers from upstream | Can emit a gateway error status per contract | Distinguish HTTP error from transport error |
| Received upstream headers yet has not sent downstream headers | May pick an appropriate status in some architectures | Never infer business outcome from status alone |
| Already forwarded `200` and partial body | Cancel/close downstream stream, log root cause | Never treat response as complete |
| H2/H3 stream reset mid-content | Propagate error/cancel per protocol | Mark incomplete; never cache as complete |
| Client actively cancels | Stop/release upstream when possible | Do not auto-retry as server error unless user requests |

### Reframing

A gateway translating H2/H3 to HTTP/1.1 must create **valid H1 framing** (exact CL or chunked), never sending `Transfer-Encoding: chunked` in HTTP/2/H3. If decompressing/transcoding content, it must update Content-Length/Content-Encoding/validators accordingly.

### Watch out for connection pooling

After an H1 response with conflicting or incomplete framing, **never return the connection to the reuse pool as a clean connection**. Leftover/missing bytes can desynchronize request–response mapping on subsequent turns.

## 25. Java 11+ HttpClient: reading all and detecting truncated responses

Java `java.net.http.HttpClient` supports sending requests and reading bodies via several handlers. For small responses, `BodyHandlers.ofByteArray()` is convenient because `client.send(...)` returns only after the body handler completes.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class CompleteBodyClient {
    public static void main(String[] args) throws InterruptedException {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8111/bad-cl"))
            .timeout(Duration.ofSeconds(8))
            .GET()
            .build();

        try {
            HttpResponse<byte[]> response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());
            System.out.println("HTTP status: " + response.statusCode());
            System.out.println("Body bytes: " + response.body().length);
        } catch (IOException error) {
            // Could be premature EOF, reset, timeout, or other I/O error.
            // Specific exception class/message depends on JDK/transport.
            System.err.println("Response not completed: " +
                error.getClass().getSimpleName());
        }
    }
}
```

### Why use `byte[]` instead of `String` in this example?

- When observing CL, you need to distinguish **byte** counts from Unicode character counts.
- `BodyHandlers.ofString()` adds a charset decoding step; a UTF-8 error can create separate symptoms.
- In the server example in section 27, the body is all ASCII so counting is easy.
- `ofByteArray()` still **buffers the whole body in RAM**, suitable only for small bounded content.

**Warning:** do not depend on a single exact exception class name like `EOFException` across all implementations. Libraries can throw different IOException subtypes or fail right at the request/connection stage; handle by category and operation state.

## 26. Java: reading `InputStream` without marking complete too early

For large payloads, `BodyHandlers.ofInputStream()` lets Java code read incrementally and enforce limits:

```java
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class StreamingBodyClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .build();
        HttpRequest req = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8111/bad-chunk"))
            .timeout(Duration.ofSeconds(8))
            .GET()
            .build();

        HttpResponse<InputStream> response = client.send(
            req, HttpResponse.BodyHandlers.ofInputStream());

        // Status/headers may have arrived, yet body has not finished reading.
        System.out.println("Status: " + response.statusCode());
        long total = 0;
        boolean completed = false;

        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException(
                    "Unexpected status " + response.statusCode());
            }
            byte[] buf = new byte[4096];
            int n;
            while ((n = body.read(buf)) != -1) {
                total += n;
                if (total > 1024 * 1024) {
                    throw new IOException("Demo response too large");
                }
                // Only process/write bytes to a temporary .part file.
            }
            completed = true; // HTTP stream via client read to end.
        } catch (IOException error) {
            System.err.println("Read failed after " + total + " bytes");
            System.err.println(error.getClass().getSimpleName());
        }

        if (completed) {
            System.out.println("HTTP body read completed");
            // Before publishing data, also verify checksum/schema/count.
        } else {
            System.out.println("Do not publish partial body");
        }
    }
}
```

### Two important notes

1. `client.send(...ofInputStream())` can return `HttpResponse<InputStream>` once **headers arrive yet before the stream finishes**. Body errors can arise **later**, inside the `read()` loop. Therefore `statusCode() == 200` is not enough to set `completed=true`.
2. Setting `completed=true` only marks that **the HTTP client stream read to end without error**. For H1 close-delimited, that still **does not prove business record count**. With gzip/br, you must still decode/validate at the right layer.

For large bodies, avoid holding all bytes in RAM; use temporary output files, max-byte limits, cancellation, and cleanup rules. Avoid comparing **encoded** CL against a **decoded** `total` if the HTTP client auto-decodes content coding.

## 27. Java localhost server: four transfer outcomes to compare

The test server below binds only to `127.0.0.1:8111`. It intentionally emits four HTTP/1.1 responses:

| Path | Framing | Actual body bytes | Expectation |
|---|---|---:|---|
| `/ok` | `Content-Length: 5` | 5 bytes `hello` | Complete |
| `/bad-cl` | `Content-Length: 12` | 5 bytes `hello` | **Incomplete** |
| `/bad-chunk` | `Transfer-Encoding: chunked` | Chunk containing `hello` yet missing last chunk | **Incomplete** |
| `/close-delimited` | No CL/TE, `Connection: close` | 5 bytes `hello` | HTTP framing may complete; business completeness not guaranteed |

### Minimal source code

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public class TruncatedHttpDemoServer {
    public static void main(String[] args) throws Exception {
        try (ServerSocket server = new ServerSocket(
                8111, 20, InetAddress.getByName("127.0.0.1"))) {
            System.out.println("Demo http://127.0.0.1:8111/");
            while (true) { // Stop manually with Ctrl+C.
                try (Socket socket = server.accept()) {
                    socket.setSoTimeout(4000);
                    BufferedReader reader = new BufferedReader(
                        new InputStreamReader(
                            socket.getInputStream(),
                            StandardCharsets.US_ASCII));

                    String requestLine = reader.readLine();
                    if (requestLine == null) continue;

                    // One-request-per-connection demo only:
                    // do not use this parser for production or Internet.
                    String header;
                    int headerCount = 0;
                    while ((header = reader.readLine()) != null
                            && !header.isEmpty()) {
                        if (++headerCount > 100) {
                            throw new IllegalStateException(
                                "Too many request headers");
                        }
                    }
                    if (header == null) continue;

                    OutputStream out = socket.getOutputStream();
                    String path = requestLine.split(" ")[1];

                    if ("/ok".equals(path)) {
                        send(out,
                            "HTTP/1.1 200 OK\r\n" +
                            "Content-Type: text/plain\r\n" +
                            "Content-Length: 5\r\n" +
                            "Connection: close\r\n\r\n",
                            "hello");
                    } else if ("/bad-cl".equals(path)) {
                        send(out,
                            "HTTP/1.1 200 OK\r\n" +
                            "Content-Type: text/plain\r\n" +
                            "Content-Length: 12\r\n" +
                            "Connection: close\r\n\r\n",
                            "hello"); // Intentionally 7 body bytes short.
                    } else if ("/bad-chunk".equals(path)) {
                        send(out,
                            "HTTP/1.1 200 OK\r\n" +
                            "Content-Type: text/plain\r\n" +
                            "Transfer-Encoding: chunked\r\n" +
                            "Connection: close\r\n\r\n",
                            "5\r\nhello\r\n");
                        // Intentionally DO NOT send last chunk "0\r\n\r\n".
                    } else if ("/close-delimited".equals(path)) {
                        send(out,
                            "HTTP/1.1 200 OK\r\n" +
                            "Content-Type: text/plain\r\n" +
                            "Connection: close\r\n\r\n",
                            "hello");
                    } else {
                        send(out,
                            "HTTP/1.1 404 Not Found\r\n" +
                            "Content-Length: 0\r\n" +
                            "Connection: close\r\n\r\n",
                            "");
                    }
                } // Socket closes after response in all branches.
            }
        }
    }

    private static void send(
            OutputStream out, String headers, String body)
            throws Exception {
        out.write(headers.getBytes(StandardCharsets.US_ASCII));
        out.write(body.getBytes(StandardCharsets.US_ASCII));
        out.flush();
    }
}
```

**The sole purpose of these broken responses** is letting you observe **premature EOF/truncation in an isolated loopback environment**. Never use this sample server for real users, and never send ambiguous inputs to infrastructure you do not own or lack permission to test. Request parsing here is simplified, lacking authentication, TLS, request-line size limits, concurrency, logging/redaction, or production hardening.

### Running in a test environment

```bash
javac TruncatedHttpDemoServer.java
java TruncatedHttpDemoServer
```

The server exposes no ports to the Internet because it binds `127.0.0.1`, yet should only run in an authorized practice environment and be stopped with `Ctrl+C`. It handles one request sequentially per connection without keep-alive.

### What to predict before calling a client

- `/ok` returns exact 5 bytes; the client can read `hello`.
- `/bad-cl` returns 5/12 bytes; compliant clients **should not report full success**.
- `/bad-chunk` lacks the last chunk; compliant clients **should not report full success** even after seeing `hello`.
- `/close-delimited` may be treated by clients as **HTTP-framing complete** after EOF, even without knowing whether the sender intended to send more data.

## 28. `curl`: seeing premature EOF without guessing from `200`

While the test server from section 27 is running, open another terminal:

```bash
# Valid response: status 200, full 5 bytes.
curl --http1.1 -v http://127.0.0.1:8111/ok

# Actual body only 5 bytes despite declaring 12.
curl --http1.1 -v http://127.0.0.1:8111/bad-cl

# Missing last chunk.
curl --http1.1 -v http://127.0.0.1:8111/bad-chunk

# No CL/TE: EOF delimits response.
curl --http1.1 -v http://127.0.0.1:8111/close-delimited
```

On Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`; to invoke the real curl binary:

```powershell
curl.exe --http1.1 -v http://127.0.0.1:8111/ok
curl.exe --http1.1 -v http://127.0.0.1:8111/bad-cl
curl.exe --http1.1 -v http://127.0.0.1:8111/bad-chunk
curl.exe --http1.1 -v http://127.0.0.1:8111/close-delimited
```

### What should be observed?

1. **HTTP status:** you may see `200 OK` across all four routes.
2. **Framing fields:** `Content-Length`, `Transfer-Encoding: chunked`, or neither.
3. **Actual bytes:** compare against expected length in each case.
4. **curl exit status:** incomplete responses typically yield a **non-zero exit**, though exact message/exit code varies by error type and curl version.
5. **Partial content:** curl may already print `hello` before reporting the error; that **does not make the request successful**.

With insufficient `Content-Length`, curl often reports an error like *transfer closed with bytes remaining* (some versions use code `18`), yet **never hardcode logic depending on exact log wording**. Use `curl --write-out` and check exit code, status, headers, and actual bytes.

### Do not use `-I` to simulate a GET missing its body

`curl -I` sends HEAD; HEAD **has no response body** even when metadata contains CL. To test incomplete GET responses, use GET as in the commands above.

## 29. Browser Fetch: headers already resolved yet `text()` can still fail

In the browser, `fetch()` can resolve to a `Response` object once headers arrive. **That does not mean the body completed.**

```javascript
async function readCompleteText(url, signal) {
  let response;
  try {
    response = await fetch(url, { signal });
  } catch (error) {
    // May be DNS/TLS/network error or user abort before headers.
    throw new Error("Failed to receive HTTP response", { cause: error });
  }

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  try {
    // Body can reject if stream is cut/reset while downloading.
    return await response.text();
  } catch (error) {
    throw new Error("Failed to read complete response body", { cause: error });
  }
}

const controller = new AbortController();
readCompleteText("/v1/reports/R-42", controller.signal)
  .then(text => console.log("Complete text:", text.length))
  .catch(error => console.error(error));

// When user cancels the operation:
// controller.abort();
```

### Key points to understand

- `response.ok` only indicates the status is in the success range, not that the body is verified complete.
- `response.text()`/`response.arrayBuffer()`/`response.json()` can fail **after** `fetch()` resolved if reading the body encounters an error.
- `response.json()` can also fail due to **invalid JSON syntax** even when HTTP framing succeeded.
- If the server closes an H1 close-delimited response cleanly after short data, the browser may treat the response as complete and return short text; apps need business end markers/counts.
- `AbortController.abort()` is client-side cancellation and does not prove the server returned `500` or skipped business commits.

### Content-Length and automatic decompression

Browsers may automatically decode `Content-Encoding: gzip/br` before passing the body to JavaScript. Therefore **do not compare** `response.text().length` against `Content-Length` of a compressed response to claim "missing bytes." The HTTP/browser parser checks content length per protocol; the app checks decoded content and contract.

## 30. Retries after disconnect: safe behavior depends on method

When a request–response is interrupted, "retry right away" is not always safe. **HTTP idempotency**, operation side effects, and when the server committed all matter.

| Situation | Safe to retry? | What to check |
|---|---|---|
| Product `GET` reset before body | Usually yes, per policy | Same resource version, deadline, rate limit |
| Metadata `HEAD` failed | Usually yes | Do not wait for a response body |
| `GET` partial file download | Can re-GET or resume per contract | `Range`/`If-Range`/ETag and checksum |
| Order-creating `POST` timed out before response | **Do not retry blindly** | Server may already have created order; idempotency key/status lookup |
| Idempotent-semantics `PUT`, response cut off | Can retry per contract | Precondition/ETag, version, business effect |
| Multi-part `POST` upload | Depends on upload protocol | Session ID, offset, per-part checksum |
| SSE stream dropped | Can reconnect | Last-Event-ID/sequence, dedup, and state |
| NDJSON report stream dropped | Depends on API | Cursor/snapshot and already-processed records |

### POST may have succeeded even if the response failed

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Order service
    participant DB as Database
    C->>S: POST /v1/orders, Idempotency-Key K-42
    S->>DB: Commit order O-501
    DB-->>S: Commit OK
    S-->>C: 201 Created + response headers
    S--xC: Body/connection interrupted
    Note over C: Cannot be sure whether order was created from failed body
    C->>S: Query result per contract / retry with same key
    Note over C,S: Do not use a new idempotency key creating a second order
```

**An idempotency key only works if the server implements and stores results by key.** An invented header alone does not stop duplicate orders. Contracts must specify key scope, request equivalence, TTL, concurrent duplicate handling, and response replay.

### Even GET retries are not infinite

GET being safe/idempotent does not mean retrying is free. Enforce overall deadlines, exponential backoff when suitable, retry caps, respect `429`/`Retry-After` if present, and avoid overloading an already-struggling upstream.

## 31. Import/streaming: handling partial data without publishing false results

Suppose a client receives 1,000 NDJSON records from an API. After 600 records, the stream errors. If the client already wrote all 600 into the main table and displayed "import succeeded," the system is broken even if the HTTP parser accurately reported an error.

### Staging pattern

```mermaid
flowchart TD
    A["Receive HTTP stream"] --> B["Parse record and validate"]
    B --> C["Write to staging under job/import ID"]
    C --> D{"HTTP stream and business footer complete?"}
    D -- "No" --> E["Mark FAILED / cleanup / allow resume"]
    D -- "Yes" --> F["Verify count, checksum, version"]
    F --> G{"Valid?"}
    G -- "No" --> E
    G -- "Yes" --> H["Commit or publish data per design"]
```

**Staging does not have to be one giant database transaction.** For large datasets, use partitions/batches tagged with an import ID, and flip dataset status from `IN_PROGRESS` to `READY` only when validation passes.

### Handling approaches

| Approach | Strength | Watch out for |
|---|---|---|
| Write `.part` file, verify then rename | Prevents serving incomplete files | Atomic rename depends on filesystem; cleanup on error |
| DB staging/import job | Enables count/checksum validation before publish | Staging storage, TTL/cleanup |
| Idempotent upsert by record ID | Retries do not easily duplicate | Version/conflict handling and event ordering |
| Cursor/checkpoint | Resume from committed point | Cursor requires snapshot/expiry constraints |
| Single all-or-nothing transaction | Clear atomicity | Long transactions/locks and memory |
| Compensating action | Useful when global transactions are impossible | Complex; cannot always undo every side effect |

### What metric is "processed 600 records"?

Distinguish clearly:

- `records_parsed`: validly parsed.
- `records_validated`: passed schema and business rules.
- `records_staged`: written to temporary staging.
- `records_committed`: officially published/committed.

An incomplete stream might show `records_parsed = 600` yet `records_committed = 0` under a staging design. That is far sounder than conflating the two counters.

## 32. Observability: what to log to pinpoint the bug accurately?

When seeing "client reports partial download" or "gateway timeout," determine **which hop** and **which layer** failed.

| Telemetry field | Purpose |
|---|---|
| `request_id` / `correlation_id` | Tie together logs of the same exchange across client/gateway/origin |
| `http_version_ingress/egress` | Reveal whether H2/H3 → H1 downgrade occurred |
| `method`, `route`, `response_status` | Identify no-body exceptions and handler |
| `framing_mode` | CL/chunked/stream/close-delimited |
| `declared_content_length` | Expected bytes when field is meaningful |
| `actual_encoded_content_bytes` | Content bytes actually received at the measured layer |
| `decoded_content_bytes` | Bytes after content decoding |
| `chunk_end_seen` / `stream_end_seen` | Valid framing end signal |
| `connection_end_reason` | FIN/RST/timeout/cancel/protocol reset |
| `body_read_error_class` | Distinguish premature EOF, malformed chunk, decoder error |
| `records_parsed/committed` | Separate partial business progress |
| `business_footer_valid` | Confirm contract end |
| `upstream_request_id` / `backend_target` | Pinpoint where gateway saw the failure |
| `cache_outcome` | Hit/miss/incomplete/validator handling |

### Count bytes in consistent units at the exact layer

Suppose a response has `Content-Encoding: gzip`, `Content-Length: 30000`, and decompresses to 100,000 JSON bytes. Seeing `decoded_content_bytes = 100000` on a dashboard is **not** a mismatch against CL=30000. Compare **encoded content bytes** against CL when the field applies.

### Do not turn debugging into a data leak

Never print raw `Authorization`, `Cookie`, full order bodies, or sensitive identifiers into logs. Record byte counts, error classes, generalized routes, and correlation IDs; run detailed traces in test environments with dummy data, access controls, and bounded retention.

## 33. Diagnostic workflow from client to origin

```mermaid
flowchart TD
    A["Client reports short body/read error/timeout"] --> B{"Valid HTTP headers/status received?"}
    B -- "No" --> C["Check DNS, TCP, TLS, proxy, deadline before response"]
    B -- "Yes" --> D{"Should method/status have a body?"}
    D -- "No" --> E["HEAD/1xx/204/304/CONNECT: do not read phantom body"]
    D -- "Yes" --> F["Identify HTTP version and framing at that hop"]
    F --> G{"H1 with CL/chunked, or H2/H3 stream?"}
    G -- "CL" --> H["Compare actual encoded bytes vs. CL"]
    G -- "Chunked" --> I["Verify all chunks and last chunk/trailers"]
    G -- "H2/H3" --> J["Verify stream end, reset, CL consistency"]
    G -- "Close-delimited" --> K["EOF may be valid, yet business checksum/count is needed"]
    H --> L{"Framing complete?"}
    I --> L
    J --> L
    K --> M["Validate content coding, parse, and business completeness"]
    L -- "No" --> N["Report incomplete/malformed; do not publish result"]
    L -- "Yes" --> M
    M --> O{"Representation and contract valid?"}
    O -- "No" --> P["Decode/parse/business incomplete; handle separately"]
    O -- "Yes" --> Q["Confirm data complete per contract"]
```

### Step 1 — Know whether the error is on the request or response

An upload missing bytes and a download missing bytes share framing concepts yet have different responsibilities. A client cannot reliably infer server-side upload progress solely from a response read error.

### Step 2 — Separate "status arrived" from "finished reading body"

Code may have logged `status=200` before hitting `IOException` on the body. Both log entries are factual. **Never rewrite logs to say `status=500` after a response was already emitted.**

### Step 3 — Check exception and termination cause

Timeout, premature EOF, malformed chunk, H2/H3 stream reset, gzip error, and JSON error are distinct layers. If cascading errors occur, log **the first observed root cause** along with subsequent symptoms rather than replacing everything with "JSON parse failed."

### Step 4 — Correlate across hops

Client may speak H2 to CDN; CDN uses H1 chunked with gateway; gateway uses H2 with origin. Each hop has its own framing. To tell whether the server sent too little data or a gateway cut it off, compare actual byte counts and stream-end signals at each hop.

### Step 5 — Verify business data

If HTTP reports completion yet the report has only 600/1,000 records, check generator logs, database cursors, end markers, and versions. A valid HTTP message **cannot fix a bug in the business generator**.

### Step 6 — Decide retry/recovery

GET may be retried with limits. POST requires checking idempotency keys/lookup. File downloads use proper validators/ranges; NDJSON/SSE use cursors/sequence IDs and deduplication.

## 34. Integration test matrix in an authorized environment

The scenarios below describe **expected behavior**, not instructions to send attack payloads to external services. Use the loopback server from section 27, mock HTTP clients, and an authorized private test environment.

| ID | Scenario | Expectation |
|---|---|---|
| T1 | H1 response CL=5, full 5-byte body | Full body read succeeds |
| T2 | H1 response CL=12, body only 5 bytes then EOF | Client reports incomplete; does not publish data |
| T3 | Valid H1 chunked response with last chunk | Full body read succeeds |
| T4 | H1 chunked missing last chunk | Incomplete message; EOF not treated as valid end |
| T5 | Chunk-size A yet fewer than 10 bytes delivered | Incomplete chunk-data |
| T6 | Malformed chunk-size grammar / missing CRLF | Malformed; reject/abort safely |
| T7 | H1 response no CL/TE, EOF after `hello` | May be framing-complete; business completeness separate |
| T8 | H1 request CL=N, fewer than N sent then closed | Server detects incomplete request |
| T9 | H1 request no CL/TE, handler requires JSON | Framing body=0; app may report empty body |
| T10 | HEAD response has CL describing GET | Client does not wait for N bytes of HEAD body |
| T11 | `304` response has valid CL metadata | Do not parse 304 body; cache uses stored representation |
| T12 | `204` response no body | Do not wait for Content-Length or JSON |
| T13 | H2 DATA ends with stream reset | Incomplete body; not success merely because `200` arrived |
| T14 | H2/H3 CL mismatches actual bytes | Detected as malformed per version |
| T15 | Gateway H2→H1 reframes valid response | Valid egress CL/chunked, no TE+CL conflict |
| T16 | Upstream drops after gateway forwarded `200` | Downstream reports stream error; cannot arbitrarily "change status" |
| T17 | Gzip HTTP has full bytes yet bad gzip trailer | Decoder errors; do not treat representation as valid |
| T18 | NDJSON missing end marker or record count | Business-incomplete despite complete HTTP framing |
| T19 | User cancels `fetch` mid-body | Classified as intentional cancellation; cleanup |
| T20 | POST commits then response drops | Retry/status lookup per idempotency contract; avoid duplicates |
| T21 | Range GET download when ETag changed | Do not stitch slices from different versions |
| T22 | App stops reading early itself | Do not blame "server missing CL bytes" if server actually sent all |

### Critical assertions beyond status code

- **Do not only assert `status == 200`**; assert reading/parsing the entire body succeeded.
- When the client streams the response, an error **mid-read loop** must result in FAILED/PARTIAL state, never READY.
- Ensure broken connections are not returned to pools as clean keep-alive connections.
- Only publish files after length/checksum/version meet appropriate conditions.
- When business side effects occur, staged records must not be treated as committed before stream completion.
- Checking request IDs and counters distinguishes client, gateway, and origin faults.

## 35. Common misconceptions to avoid

| Mistaken statement | Why it is wrong | Correct understanding |
|---|---|---|
| "HTTP 200 means the response body is complete." | Status can arrive before body | Wait for body handler/stream completion |
| "Server closing socket ends a CL body." | CL requires exact N bytes | Premature EOF is incomplete |
| "Chunked ends on FIN." | Chunked needs last chunk/trailers | Early close is not equivalent to last chunk |
| "If JSON is valid, the HTTP message must be complete." | JSON may be part of a longer report | Verify both HTTP end and business end |
| "Close-delimited always detects truncation." | EOF is the delimiter so there is no expected length | Use footers/counts/checksums |
| "POST request without CL makes server wait for EOF." | H1 requests default body to 0 without CL/TE | Do not misapply response rules |
| "HEAD with CL=28 is missing 28 body bytes." | HEAD has no content | CL can describe hypothetical GET |
| "304 with CL has new JSON." | 304 has no body | Use stored representation |
| "204 needs `Content-Length: 0` to be valid." | 204 forbids sending CL/TE | Ends at headers |
| "H2/H3 also end with chunk-size 0." | Uses stream framing | Separate END_STREAM/QUIC end from resets |
| "RST_STREAM is a successful end." | Reset is abnormal/abort | Mark incomplete without valid completion |
| "TLS close proves all JSON is valid." | TLS and HTTP/content are separate layers | Verify each layer |
| "Timeout shrinks Content-Length to received bytes." | Timeout does not alter protocol | Report timeout/incomplete |
| "Valid gzip stream proves all 1,000 orders arrived." | Codec knows nothing of business counts | Check end marker/count |
| "Comparing `response.text().length` with gzip CL works." | Different layers and units | Compare encoded bytes with CL |
| "GET range=600 resumes from record 600." | Range uses bytes, not records | Cursor/sequence or verified byte offset |
| "POST network failure means server did not commit." | May have committed before response lost | Idempotency/status lookup |
| "Gateway already forwarded 200 so can swap 500 mid-body." | Already-sent headers normally cannot swap status | Cancel/close stream, log error |
| "Every body error must report HTTP 500." | No response code may exist | Separate transport/protocol/decoder |
| "Client reading fewer bytes proves server sent too few." | Client may have canceled/stopped early | Correlate logs on both sides |
| "Cache can save half a body as a complete file." | Corrupts stored representation | Respect incomplete-cache rules |
| "Counting TCP packets gives body length." | TCP segments arbitrarily | Measure content bytes per HTTP framing |

## 36. Self-check exercises with answers

### Exercise 1 — simple missing bytes

An HTTP/1.1 response has `Content-Length: 12`, yet receives `hello` (5 bytes) before the connection closes. How many bytes are missing?

**Answer:** **7 bytes**. The response is incomplete despite status `200 OK`.

### Exercise 2 — does connection close validate CL?

The server sends `Connection: close` with `Content-Length: 100`, yet sends only 70 bytes. Is this a complete response?

**Answer:** No. `Connection: close` does not replace Content-Length; missing 30 bytes.

### Exercise 3 — chunked

Byte stream `5\r\nhello\r\n` then EOF contains the full content `hello`. Is the chunked message complete?

**Answer:** Not yet. Missing last chunk `0\r\n\r\n` and trailer termination.

### Exercise 4 — full chunked wire

`5\r\nhello\r\n0\r\n\r\n` has how many transfer-coded body bytes, and how many content bytes?

**Answer:** **15 wire transfer-coded body bytes**, **5 content bytes**.

### Exercise 5 — hexadecimal

A chunk declares size `A` (hex), yet only 6 data bytes have arrived. At least how many more data bytes are needed before the chunk's CRLF?

**Answer:** **4 bytes**, because `A` = 10 decimal.

### Exercise 6 — request without CL

An HTTP/1.1 POST request lacks CL/TE. Should the server wait for the client to close the socket to read the request body?

**Answer:** No. Framing body length is 0; if the API requires JSON, report an error per contract.

### Exercise 7 — close-delimited response

A response without CL/TE sends 600 lines and closes the connection. Can the client know from HTTP framing alone that the server intended to send 1,000 lines?

**Answer:** Not reliably; EOF can be a valid boundary. Needs a count, footer, checksum, or separate business signal.

### Exercise 8 — HEAD

HEAD `200 OK` returns `Content-Length: 28` without a body. Are 28 bytes missing?

**Answer:** No. HEAD has no response content; CL can describe the corresponding GET.

### Exercise 9 — 204

Is a `204 No Content` response accompanied by JSON `{}` valid?

**Answer:** No. 204 must not generate response content, and must not send CL/TE.

### Exercise 10 — 304

A `304 Not Modified` has a valid `Content-Length: 28`. Does the client wait for 28 bytes before using cached content?

**Answer:** No. 304 has no response body; use the stored representation per caching rules.

### Exercise 11 — H2 reset

HTTP/2 receives status 200, two DATA frames, and then `RST_STREAM` before completion. Can the file be marked fully downloaded?

**Answer:** No. Reset differs from successful `END_STREAM`; must treat stream as incomplete per circumstances.

### Exercise 12 — HTTP/3

An HTTP/3 client sees a QUIC stream reset; should it wait for a zero-sized last chunk?

**Answer:** No. HTTP/3 does not use H1 chunked; handle QUIC/HTTP/3 stream termination and errors.

### Exercise 13 — gzip

Client receives exact CL gzip bytes, yet `GZIPInputStream` throws a CRC error. Is this missing HTTP framing bytes?

**Answer:** Not necessarily. The HTTP message may be complete; the fault lies in **content coding / bytes**.

### Exercise 14 — JSON

Server sends exact `Content-Length` for the string `{"id":1` and ends. Can the HTTP parser PASS while the JSON parser errors?

**Answer:** Yes. HTTP framing and JSON grammar are two independent layers.

### Exercise 15 — business footer

An NDJSON stream reads the exact H1 last chunk yet lacks `{"type":"end","count":1000}` per contract. Should the report be published as complete?

**Answer:** No. HTTP-complete yet business-incomplete.

### Exercise 16 — fetch

`fetch()` already returned a `Response` with status 200, then `response.text()` rejected. Is there a contradiction?

**Answer:** No. Headers arrived; the body can still fail while downloading.

### Exercise 17 — Java streaming

`HttpClient.send(...BodyHandlers.ofInputStream())` returned `HttpResponse<InputStream>`. Should `downloadCompleted=true` be set right away?

**Answer:** No. Must read the body to a valid end, check for errors, and verify checksum/business contract if required.

### Exercise 18 — timeout after POST

Client POSTs to create an order and times out before receiving a response. Can it send a new POST with a different idempotency key "to make sure it succeeds"?

**Answer:** No. The server may already have committed; perform status lookup or retry with the **same server-supported idempotency key**.

### Exercise 19 — incomplete cache

A cache received only 60 KB from a response with CL=100 KB. Can it serve that as a complete stored entry?

**Answer:** No. Partial responses may be handled under caching rules if suitable, yet never disguised as complete representations.

### Exercise 20 — byte range

A client received 600 NDJSON lines. Will sending `Range: bytes=600-` fetch the next line?

**Answer:** No. Range counts representation bytes; must use a cursor/record ID or verified byte offsets and validators.

### Exercise 21 — decoded vs. encoded

A gzip response has CL=30,000 yet the browser decompresses it to 100,000 JSON bytes. Is this a mismatch?

**Answer:** No. CL applies to encoded content; decoded bytes are a separate layer.

### Exercise 22 — gateway

A gateway already sent `200 OK` headers to the client before learning upstream reset. Can it change the status inside the same response to `502`?

**Answer:** Normally already-sent headers cannot change status; the gateway cancels/closes the stream and logs per protocol, and the client detects incomplete delivery.

### Exercise 23 — intentional cancel

A user clicks cancel on a download after 10 MB/100 MB. Is that proof the origin suffered a transfer error?

**Answer:** No. It may be an intentional cancellation; classify separately and clean up partial files.

### Exercise 24 — observability

Gateway logs `actual_encoded_content_bytes=30000`; application logs `decoded_content_bytes=100000`. Are differing numbers enough to alert an error?

**Answer:** No. Need to know coding, measurement layer, and corresponding expected lengths; gzip can validly cause that difference.

## 37. Checklist for handling incomplete data in HTTP

1. **Has an HTTP response arrived yet?** If not, diagnose DNS/TCP/TLS/connection/timeout before assuming a status.
2. **What are method and status?** HEAD/1xx/204/304 have no body; 205/CONNECT have special rules.
3. **HTTP version at each hop?** H1 CL/chunked/close or H2/H3 stream framing?
4. **Is declared Content-Length valid?** Check decimal digits, duplicates/conflicts, and bounds.
5. **Are both CL and TE present?** H1 senders must not emit both; proxies must handle safely.
6. **What are actual measured bytes?** Encoded content, decoded content, HTTP wire, or characters?
7. **Did H1 CL receive exact N bytes?** If short, report incomplete and do not publish results.
8. **Did H1 chunked see last chunk/trailer end?** Never substitute EOF for last chunk.
9. **Does a close-delimited response have a business end signal?** EOF alone cannot verify every record.
10. **Did the H2/H3 stream end validly?** Reset/connection error is never automatic success.
11. **Does Content-Length on H2/H3 match content bytes?** Treat mismatch as malformed per rules.
12. **Is the upload body short?** If incomplete, never commit as a complete request.
13. **Did the server perform a valid early rejection?** Distinguish `100 Continue`/final response from a client genuinely sending short.
14. **Have headers already been emitted?** A gateway cannot change status already sent for an in-progress body.
15. **Timeout or premature EOF?** Log error class and phase separately; never treat timeout as a delimiter.
16. **Did content coding decode cleanly?** Gzip/br errors belong to a layer separate from HTTP framing.
17. **Did JSON/UTF-8/CSV/NDJSON parse validly?** Never let a bad record hide behind status 200.
18. **Did business end marker/count/checksum pass?** HTTP-complete is not sufficient for every dataset.
19. **Was partial data already written?** Use staging, partial files, idempotent upserts, or rollback.
20. **Using temp files before publishing?** Rename/publish only after verification.
21. **Do retries fit method and side effects?** GET differs from POST; idempotency keys require server support.
22. **Does resume check exact validators?** `206`, `Content-Range`, `If-Range`, and selected representation bytes.
23. **Are broken connections excluded from pools?** Prevent request-response desynchronization.
24. **Do gateways/CDNs reframe/transcode?** Verify length and stream end at every hop.
25. **Do caches separate incomplete stored responses?** Never disguise partial as full.
26. **Are resource limits in place?** Max encoded/decoded bytes, timeouts, memory, CPU, line/record size.
27. **Is observability sufficient?** Correlation ID, bytes, error class, end reason, records committed.
28. **Is sensitive data safe?** Never log tokens/cookies/bodies just for debugging.
29. **Have error modes been tested locally?** Short CL, chunked missing last chunk, H2/H3 reset, bad gzip, missing footer.
30. **Who confirms final success?** HTTP parser, decoder, and business validator must each complete their proper role.

**Key takeaway:** a response with `200 OK`, even after partially parsing JSON, can still be **incomplete**. In HTTP/1.1, `Content-Length` requires the exact byte count, and chunked requires the last chunk and trailer termination; a close-delimited response can finish on EOF yet **cannot itself prove complete business data**. In HTTP/2–3, distinguish valid stream termination from resets or connection failures. Verify sequentially **framing → content decoding/parsing → business completeness**, never publish partial results as full results, and handle retries/idempotency by operation semantics rather than guessing from a dropped connection.
