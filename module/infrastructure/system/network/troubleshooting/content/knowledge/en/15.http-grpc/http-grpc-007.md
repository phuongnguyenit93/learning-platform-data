# Inspecting Content-Length, Chunked Transfer, Compression, and Truncated Payloads

An HTTPS request can resolve DNS cleanly, establish TCP, complete the TLS handshake, and even return `HTTP 200`, yet the application still reports `unexpected EOF`, `incomplete read`, `ERR_CONTENT_LENGTH_MISMATCH`, or gzip decoding errors. In these incidents, what must be checked is not merely **whether the server sent a response**, but also **how the client detects where content ends, whether all bytes expected by that mechanism arrived, and whether the received bytes are compressed or decompressed**.

For example, `Content-Length` describes the number of **octets of content transferred as the representation after content coding has been applied**, not necessarily the character count seen by a user. `Transfer-Encoding: chunked` is an **HTTP/1.1 framing** mechanism, not a compression algorithm. HTTP/2, HTTP/3, and gRPC use different framing and end-of-message markers altogether. Confusing these layers leads to changing compression, proxy, or timeout settings for the wrong reason.

This lesson belongs to the **HTTP and gRPC** chapter of the **NETWORK_TROUBLESHOOTING** module. The objective is to train a diagnostic workflow from symptoms and impact scope down to DNS, IP/routing, TCP, TLS, and HTTP/gRPC; using measurement tools, packet captures, and logs to isolate the cause with evidence before changing configurations.

## 1. Learning Objectives

After this lesson, you can:

1. Correctly interpret `Content-Length`, `Transfer-Encoding: chunked`, and `Content-Encoding: gzip/br`; distinguish **wire body**, **decompressed content**, **byte length**, and **character count**.
2. Read HTTP/1.1 framing: bodyless responses, `Content-Length` responses, chunked responses, and close-delimited responses.
3. Identify signs of truncated payloads: fewer bytes received than `Content-Length`, missing terminating chunk, reset HTTP/2 stream, incomplete compressed stream, or missing gRPC messages/trailers.
4. Use `curl`, `xxd`, `wc -c`, `gzip -t`, reverse proxy logs, and authorized packet captures to compare responses across hops.
5. Understand why HTTP/2 and HTTP/3 **do not use chunked transfer coding** and why gRPC over HTTP/2 uses its own **message length prefix and trailers**.
6. Handle special cases: HEAD, 1xx, 204, 304, `206 Partial Content`, streaming responses, proxy re-compression, and caching with `Vary: Accept-Encoding`.
7. Document conclusions bounded by evidence; change one factor at a time with rollback, and verify TCP/TLS/HTTP/gRPC end-to-end.

**Scope:** this lesson uses HTTP/1.1 to explain byte framing and contrasts it with HTTP/2, HTTP/3, and gRPC. Hostnames `app.example.com`, `api.example.com` and IPs `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` are documentation examples; test only authorized systems.

## 2. Three Layers to Separate: Framing, Content Coding, and Application

A response is not just “headers followed by a file.” At least three layers alter how bytes are handled:

| Layer | Question to answer | Examples | Do not misinfer |
| --- | --- | --- | --- |
| **HTTP message framing** | Where does the content start and end? | `Content-Length`, chunked in HTTP/1.1; DATA/END_STREAM in h2 | Chunked is not compression. |
| **Content coding** | How are the content bytes encoded/compressed? | `Content-Encoding: gzip`, `br` | Decompressed file length does not necessarily equal `Content-Length`. |
| **Application semantics** | Is the data valid for the application? | JSON parse, file checksum, protobuf, gRPC status | Receiving complete framing bytes does not prove business success. |

Typical processing pipeline:

~~~mermaid
flowchart LR
    A["App generates JSON / file / protobuf"] --> B["Content coding if any: gzip, br, ..."]
    B --> C["HTTP framing: CL, chunked, h2/h3 DATA"]
    C --> D["TCP/TLS or QUIC over network"]
    D --> E["Peer receives and reassembles framing"]
    E --> F["Decode content coding"]
    F --> G["App parses and validates result"]
~~~

With a reverse proxy, this chain can **repeat at each hop**: the proxy receives chunked from upstream, strips framing, re-compresses content, and sends it downstream to the client with a different `Content-Length` or via HTTP/2 DATA frames. Therefore, never compare raw byte counts across two hops without knowing what transformations the proxy applied.

### 2.1. Bytes Are Not Characters

`Content-Length` is the **octet (byte) count**, not the Unicode character count or JSON line count. The ASCII string:

~~~text
{"status":"ok"}
~~~

is **15 bytes** in UTF-8 without a trailing newline. Adding a newline `\n` makes it **16 bytes**. A single Vietnamese or non-ASCII character can occupy multiple UTF-8 bytes, making string character length differ from wire byte count.

Simple HTTP/1.1 example (header lines end with CRLF, followed by a blank line and content):

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Length: 15

{"status":"ok"}
~~~

This is formatted for readability; on the actual wire, header line breaks are `\r\n` separating headers from body. Clients must not scan for `}` or wait for connection close to delimit the body when a valid `Content-Length` is present.

### 2.2. Same Application Content, Different Byte Counts by Coding

Suppose an original JSON file is 8,000 bytes, and after gzip it becomes 1,200 bytes. When the server sends:

~~~http
HTTP/1.1 200 OK
Content-Encoding: gzip
Content-Length: 1200
Content-Type: application/json
~~~

`Content-Length: 1200` describes **1,200 gzipped content bytes** transmitted, not the 8,000 bytes of decompressed JSON. A client that receives all 1,200 bytes yet fails to gunzip them still suffers a **data integrity** failure even though framing satisfied `Content-Length`.

Do not measure the size of a file auto-decompressed by cURL and conclude the server sent the wrong `Content-Length`. Capture **bytes before and after decoding** under identical conditions.

## 3. Content-Length in HTTP/1.1

### 3.1. Content-Length Pinpoints Where the Body Ends

In HTTP/1.1, a valid `Content-Length: N` header specifies the number of content octets. The client reads exactly N bytes following the headers. Any subsequent bytes must not be treated as an extension of that body; they may belong to the next response on a persistent connection or indicate a protocol error.

Example:

~~~text
Response headers end at CRLF CRLF
           |
           v
Content-Length: 11
hello world
^^^^^^^^^^^
   11 bytes
~~~

If the connection closes after `hello` (5 bytes), the response is **truncated** relative to framing: 6 bytes missing. If the client reads all `hello world` yet the JSON parser fails, that is an **application payload** issue, not missing bytes per `Content-Length`.

### 3.2. Content-Length Does Not Describe Transfer Timing

`Content-Length` does not specify how many TCP packets, TLS records, or `read()` calls occur. TCP is a **byte stream**, so 11 bytes may arrive across multiple segments or coalesced with other data. TLS also has its own record boundaries; never infer “one TCP packet = one HTTP chunk” or “one TLS record = one HTTP response.”

A client must keep reading until all announced bytes arrive, even when the socket returns partial chunks. However, if the stream closes early or a read error occurs before N bytes arrive, it must report an incomplete response rather than treating the partial bytes as valid full content.

### 3.3. Responses Without a Body

Not every response carrying headers sends content. Important cases:

| Case | Does this response carry a body? | How to read Content-Length |
| --- | --- | --- |
| **HEAD** | No response body; returns metadata only. | If present, describes the content length of the corresponding GET, **not bytes to read in HEAD**. |
| **1xx** (interim) | No response body for the 1xx message. | Do not read `Content-Length` as an instruction to read a 1xx body. |
| **204 No Content** | No message content. | Expect no body; per standard, `Content-Length` is not sent for 204. |
| **304 Not Modified** | No response body. | Metadata such as `Content-Length` has conditional semantics, **not the body bytes of 304**. |
| **2xx for CONNECT** | Switches to a CONNECT tunnel after headers. | Do not read tunnel bytes as an ordinary HTTP message body. |
| **Regular GET 200** | May have a body, including a zero-length body. | `Content-Length: 0` means empty content, not automatically an error. |

This is why testing with `curl -I` (HEAD) **cannot replace** testing the GET body. A passing HEAD does not prove GET delivers complete data, proper compression, or healthy backend streaming.

### 3.4. Response Body Delimited by Connection Close

In some HTTP/1.1 responses lacking both `Content-Length` and chunked encoding, the content boundary is determined by **connection close** per protocol rules. This framing method is less reliable for detecting truncation: clients struggle to distinguish a server closing cleanly **at the end of data** from a network drop closing the socket prematurely.

For ordinary HTTP/1.1 requests lacking `Transfer-Encoding` and `Content-Length`, the framing body length defaults to **0** rather than waiting for connection close to guess a request body. Responses and requests differ significantly in length-determination rules.

Do not automatically blame “unexpected EOF” on a missing `Content-Length`; identify which framing mechanism the response uses.

## 4. Chunked Transfer Coding in HTTP/1.1

### 4.1. Chunked Defines Boundaries, Not Compression

In HTTP/1.1, `Transfer-Encoding: chunked` allows sending content in chunks when total length is unknown upfront—common in streaming, proxies, or incrementally generated responses. Each chunk has a **hexadecimal length**, CRLF, that exact number of data bytes, and CRLF; terminated by a **zero-length chunk**, optional trailers, and a blank line.

Example sending the 9-byte body `Wikipedia`:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

4
Wiki
5
pedia
0

~~~

This shows lines formatted for display. On the wire, `4`, `Wiki`, `5`, `pedia`, and `0` are separated by standard CRLF:

~~~text
4\r\nWiki\r\n5\r\npedia\r\n0\r\n\r\n
~~~

The body delivered to the application after the HTTP stack de-chunks it is simply `Wikipedia`, **without** the `4`, `5`, or `0`. Thus:

- Application content length = **4 + 5 = 9 bytes**.
- HTTP/1.1 wire byte count is larger because of chunk sizes, CRLFs, zero chunk, and optional trailers.
- The `4` and `5` are neither gzip headers nor compressed byte counts.
- You cannot sum chunk sizes and claim that number is a wire `Content-Length` while the response remains chunked.

### 4.2. Final Chunk and Trailers

Chunk-size `0` signals no more content data remains in the chunk stream. **Trailer fields** may follow, ended by a blank line terminating the chunked section. Example with extra metadata:

~~~http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Trailer: X-Trace-ID

4
Wiki
5
pedia
0
X-Trace-ID: trace-7ab

~~~

A client/library may expose trailers via a dedicated API or ignore that metadata, yet framing must still complete cleanly. If the connection closes **before chunk 0** or before the trailer terminator, the chunked response is typically considered **incomplete**, even if received chunks already form parsable partial JSON.

**Not every trailer is a content integrity guarantee.** `X-Trace-ID` is purely illustrative metadata; verifying integrity requires an explicitly designed and validated checksum/digest mechanism.

### 4.3. Common Chunked Failure Modes

- Server sends `Transfer-Encoding: chunked` yet closes the connection before the zero-size chunk.
- Chunk size announces 32 bytes yet only 18 bytes arrive before connection loss.
- Multi-hop proxy strips chunked encoding upstream yet fails to apply valid framing downstream.
- Proxy or app injects stray newline characters, causing parsers to misread chunk sizes.
- Connection hits an idle timeout between slow chunks in a streaming response.
- Client reads raw socket bytes **without de-chunking** and tries to parse JSON prefixed with `4\r\n`.
- Gateway buffering/streaming alters chunk sizes, cadence, and completion timing.

**Chunked encoding itself is not a fault.** Seeing chunk counts vary between two requests for the same payload is normal; chunk boundaries shift due to buffer flushes, network timing, server scheduling, or proxies. Diagnosis asks **whether framing completed cleanly**, not “why were there multiple chunks?”

### 4.4. Content-Length and Transfer-Encoding Must Not Conflict

In HTTP/1.1, if a message carries `Transfer-Encoding` (especially chunked), transfer coding precedence overrides `Content-Length`. Sending **both `Transfer-Encoding` and `Content-Length` simultaneously** is dangerous/improper for unambiguous framing and can cause parser disagreements between proxy and backend.

A well-known security consequence is HTTP layers disagreeing on message boundaries, causing **request smuggling / desynchronization**. Never send exploit payloads to probe live systems. Safe remediation is **normalizing/stripping conflicting framing, rejecting malformed requests, enforcing RFC compliance, and updating reverse proxies/parsers** with logs and approved changes.

Never fix a truncated chunked response by injecting a `Content-Length` header into it.

## 5. HTTP Compression: Content-Encoding Differs from Transfer-Encoding

### 5.1. Content-Encoding Describes the Representation

Common content codings:

| Content coding | Illustrative header | Effect on byte count |
| --- | --- | --- |
| Uncompressed | Absent `Content-Encoding` or `identity` in context | Content bytes transmitted match serialized app payload before framing. |
| gzip | `Content-Encoding: gzip` | Transmitted bytes are a gzip stream; decoding yields larger/different app data. |
| Brotli | `Content-Encoding: br` | Typically shrinks text payloads; decoder must support it. |
| Zstandard | `Content-Encoding: zstd` | Support depends on client/proxy; verify negotiation. |
| Stacked codings | `Content-Encoding` lists multiple codings | Must decode in **reverse order of application**. |

Servers typically choose coding based on the client’s `Accept-Encoding` and content-type/size policies. `Accept-Encoding: gzip, br` means the client accepts those codings; **it does not guarantee the server will compress**. To let caches separate representations chosen by compression capability, responses typically need appropriate metadata like `Vary: Accept-Encoding`.

### 5.2. Separating Three Sizes

Suppose a response has:

~~~text
HTTP/1.1 200 OK
Content-Encoding: gzip
Content-Length: 1200

[1200 gzipped bytes of message content]

After gunzip: 8000 bytes of JSON
After JSON parse: multiple logical fields/values
~~~

Three distinct numbers:

1. **Encoded content length:** 1,200 bytes of the gzip stream; `Content-Length` describes this level when used for framing.
2. **Decoded content length:** 8,000 bytes of JSON after decompression.
3. **Character/field count:** cannot be inferred directly from 8,000 bytes when Unicode or structural variations exist.

There are also **HTTP framing overhead**, TLS records, TCP/IP headers, and network retransmissions, none of which count toward `Content-Length`.

A decompressed file totaling 8,000 bytes whose gzip stream lost its integrity trailer may still cause a decoder error depending on the decoder and where truncation occurred. Conversely, receiving all encoded bytes per `Content-Length` does not guarantee the decoded content is valid JSON.

### 5.3. Transfer-Encoding and Content-Encoding Can Coexist

An HTTP/1.1 response can transfer **gzipped content** inside **chunked framing**:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked

[chunks containing gzip-encoded bytes]
0

~~~

Typical receiver order:

1. Parse HTTP/1.1 chunk framing to extract the framed content bytes.
2. Decode `gzip` content coding to recover JSON.
3. Pass JSON to the application parser.

Chunk boundaries do not align with gzip block boundaries or JSON tokens. **One chunk is not an independent gzip file**; attempting to decompress individual chunks without maintaining decoder state causes false errors.

### 5.4. How Do Compression Errors Surface?

- `Content-Encoding: gzip` on plain JSON data; decoder reports invalid gzip header.
- Gzip stream missing data/trailer due to connection cut; decoder reports unexpected EOF or CRC/checksum error.
- Reverse proxy decompressed/altered content while leaving stale `Content-Encoding: gzip` or `Content-Length`.
- Client supports only gzip while server sends `br`/`zstd` outside negotiation.
- CDN caches a compressed representation and serves it to a client that does not accept that coding; check `Vary` and cache keys.
- `Content-Length` matches encoded bytes yet the app compares it against decoded length and mistakes it for truncation.
- Body bytes are intact yet `Content-Type`/charset or JSON schema is wrong, causing app-layer parse errors.

Compare **framing**, **codec**, and **application parser** together. Never disable compression globally over a parse error before confirming whether the fault is in encoding, `Content-Length`, or payload data.

## 6. HTTP/2 and HTTP/3: No Chunked Transfer Coding

### 6.1. HTTP/2 Frames with DATA Frames and END_STREAM

HTTP/2 does not use HTTP/1.1 chunked syntax. It has a **binary framing layer** using `HEADERS`, `DATA`, and the **`END_STREAM`** flag to mark stream completion. An HTTP/2 response may carry `content-length` as metadata for **total content octets** when known, yet must not use `Transfer-Encoding: chunked` to define boundaries.

~~~mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant S as HTTP/2 server
    C->>S: HEADERS request (END_STREAM if no body)
    S-->>C: HEADERS response (:status 200, content-length if known)
    S-->>C: DATA frame 1
    S-->>C: DATA frame 2
    S-->>C: DATA + END_STREAM (or trailing HEADERS + END_STREAM)
~~~

A response can fail if the stream resets via `RST_STREAM`, the connection receives `GOAWAY`/closes disruptively, or total `DATA` bytes disagree with an advertised `content-length`. **HTTP/2 `RST_STREAM` is not TCP RST**: one HTTP/2 stream can reset while the underlying TCP connection keeps serving other streams.

HTTP/2 permits the `TE` header solely with the value `trailers` per protocol rules; **it is not `Transfer-Encoding: chunked`**. When a proxy converts h1 chunked to h2, it must **de-chunk** upstream bytes and emit valid `DATA`/`HEADERS` frames.

### 6.2. HTTP/3 Also Has Its Own Framing

HTTP/3 runs over QUIC/UDP with its own stream/frame mechanisms, never HTTP/1.1 `Transfer-Encoding: chunked`. When an HTTP/3 client hits stream resets/aborts or misses completion signals, that differs from “missing chunk 0.”

HTTP/3 can use `Content-Length` with content semantics, though observation must occur at the HTTP/3 layer; undecrypted UDP packet captures do not show plaintext HTTP. If HTTP/3 fails and the client falls back to HTTP/2, record **the protocol actually used** so two runs are not conflated.

### 6.3. Do Not Infer One Hop’s HTTP Version from Another Hop

~~~mermaid
flowchart LR
    C["Browser: HTTP/2 over TLS"] --> G["CDN / Reverse proxy"]
    G -->|"HTTP/1.1 chunked"| A["Backend A"]
    G -->|"HTTP/2 DATA frames"| B["Backend B"]
~~~

Different hops can use different protocols by design. A client seeing `http_version=2` does not prove the backend sent HTTP/2. If the backend sends chunked and the proxy emits HTTP/2, the proxy is responsible for de-chunking, adjusting compression/`Content-Length`, and terminating streams cleanly.

To prove which hop truncated content, collect **upstream bytes vs. downstream bytes, status, reset/timeout, content coding, and request ID**. Do not compare `downstream_bytes` directly with `upstream_bytes` if the proxy re-compressed or re-framed payloads.

## 7. gRPC: Length Prefix, Compression, and Trailers

### 7.1. Standard gRPC Typically Runs Over HTTP/2

A typical gRPC request uses HTTP/2 with a content type such as `application/grpc`, carrying HTTP/2 DATA frames containing **one or more gRPC messages**. Each gRPC message has an envelope consisting of:

~~~text
+--------------------+--------------------------+----------------------+
| Compressed-Flag    | Message-Length           | Message bytes        |
| 1 byte             | 4-byte big-endian        | N bytes              |
+--------------------+--------------------------+----------------------+
~~~

- `Compressed-Flag` is usually `0` (uncompressed) or `1` (compressed using the negotiated `grpc-encoding`).
- `Message-Length` is the **byte length of the following Message bytes**, not the entire HTTP response length, and excludes the 5-byte prefix.
- With per-message gRPC compression, N is the length of the **encoded/compressed message bytes** per negotiated scheme.
- A single HTTP/2 DATA frame may hold **multiple gRPC messages** or only part of one message. Thus **DATA frame length ≠ gRPC message length** in general.

Example envelope of an uncompressed 6-byte message:

~~~text
Flag:          00
Length:        00 00 00 06  (big-endian)
Message bytes: [6 bytes of protobuf payload]
Total envelope: 1 + 4 + 6 = 11 bytes
~~~

If the stream closes after sending a prefix advertising `Message-Length = 6` yet only 4 payload bytes arrive, the **gRPC message is incomplete**, even if TCP/TLS carried bytes and HTTP headers arrived earlier.

### 7.2. gRPC Trailers Matter as Much as the Body

A gRPC stream normally ends with **trailers** such as `grpc-status` and optionally `grpc-message`. An HTTP/2 response carrying `:status 200` **does not prove the RPC succeeded**.

| Evidence | What is proven | What is not proven |
| --- | --- | --- |
| HTTP/2 response headers with `:status: 200` | An HTTP/2 response was generated. | RPC succeeded. |
| DATA frames received | HTTP/2 body payload arrived. | Message envelopes are complete or parse cleanly. |
| Full `Message-Length` bytes per gRPC message | Message framing is complete. | Business outcome of the RPC succeeded. |
| Trailer `grpc-status: 0` in valid response | RPC reported success at protocol level. | All downstream business effects match outside contract. |
| RST_STREAM before trailers | Stream ended abnormally. | Whether cause is DNS vs. app without logs. |

Some gRPC responses are **trailers-only** with no DATA message; do not classify “no body” as truncation if valid per method/response contract. In streaming RPCs, **having no fixed Content-Length** is normal; monitor message framing, stream termination, and `grpc-status`.

### 7.3. `grpc-encoding` Differs from `Content-Encoding`

gRPC uses headers such as `grpc-encoding: gzip` to declare **per-message gRPC compression**, distinct from HTTP’s representation-level `Content-Encoding: gzip`. In standard gRPC, never apply HTTP `Content-Encoding` arbitrarily assuming gRPC messages will still parse; adhere to gRPC wire rules and client/server capabilities.

Failures occur when:

- Envelope compression flag is 1 yet the peer does not support `grpc-encoding`.
- Prefix advertises message length N yet the stream cuts off after N−k bytes.
- A proxy converts HTTP/2 gRPC into plain HTTP/1.1 without compatible protocol translation.
- Upstream fails and the gateway emits HTTP 502/504 without producing a valid gRPC response.
- Client checks only HTTP 200 and ignores non-zero `grpc-status`.
- Streaming RPC hits an idle timeout between messages even though earlier messages were valid.

**gRPC-Web** uses different framing/transport from native gRPC; do not apply native HTTP/2 trailer assumptions to gRPC-Web without checking client/gateway type.

## 8. Signs of Truncation at Each Layer

| Layer | Direct symptom | Causes to distinguish |
| --- | --- | --- |
| DNS/IP | No endpoint selected or unreachable route | No response body to inspect; failure precedes HTTP. |
| TCP/TLS | Early RST/FIN, read error, TLS alert, or stream timeout | Network, firewall, peer close, TLS termination; do not assume wrong `Content-Length`. |
| HTTP/1.1 Content-Length | Header states N yet only M bytes arrive, M < N | Upstream close, proxy timeout, server abort, path loss/reset. |
| HTTP/1.1 chunked | Missing chunk bytes or missing zero-size terminator/trailers | Early server/proxy close, parser/framing bug, idle timeout. |
| Content-Encoding | Encoded stream fails to decode or bad checksum | Truncated gzip/br frame, wrong coding header, proxy rewrite/alteration. |
| HTTP/2 | `RST_STREAM`, abnormal stream close, `content-length` vs. DATA mismatch | Proxy/backend error, HTTP/2 framing, flow control, timeout. |
| HTTP/3 | QUIC/HTTP stream aborted or incomplete | UDP path, QUIC state, edge timeout, upstream errors. |
| gRPC | Incomplete bytes for message-length prefix, missing trailers, error `grpc-status` | Streaming cancellation, gateway protocol mismatch, backend/flow control. |
| Application | JSON/Protobuf parse fails despite full HTTP byte count | Schema/charset/serialization error; not necessarily transport truncation. |

A “truncated” message from an app library may come from the **protobuf parser** (insufficient bytes per message length) rather than HTTP `Content-Length`. Identify which layer raised the error, which metric it checked, and actual byte counts.

## 9. Using cURL to Inspect Headers and Transfer State

### 9.1. Always Record URL, HTTP Version, Response Code, and Timing

Example on Linux/macOS with cURL installed:

~~~bash
curl --http1.1 --retry 0 \
  --connect-timeout 3 --max-time 20 \
  -sS -o /dev/null \
  -w 'http=%{http_code} ver=%{http_version} remote=%{remote_ip} bytes=%{size_download} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://app.example.com/report
echo "curl_exit=$?"
~~~

Reading the output:

- `http_code`: response status if received; `000` usually means no valid status arrived—check exit code/stderr.
- `http_version`: HTTP protocol cURL used for that transfer. `--http2` can fall back, so check this field.
- `remote_ip`: address cURL connected to; may be a proxy or VIP, **does not prove backend identity**.
- `size_download`: cURL counter for downloaded data; do not treat it automatically as **encoded HTTP wire bytes** when auto-decompression, proxies, redirects, or framing vary.
- `time_namelookup`, `time_connect`, `time_appconnect`, and `time_total` are milestones measured mostly from transfer start; do not sum cumulative milestones.

Useful diagnostic exit codes (varying by error and version): `18` often indicates **partial file** because transferred bytes disagreed with expected size; `28` timeout; `35` TLS handshake; `56` receive data failure; `60` certificate error; some HTTP/2 errors have dedicated codes like `92`. **Exit codes never replace** reading stderr, version, headers, and logs; do not assume every truncated body returns code 18.

### 9.2. Print Headers While Still Performing a GET

~~~bash
# -D - prints response headers; -o /dev/null discards body locally.
curl --http1.1 --retry 0 \
  --connect-timeout 3 --max-time 20 \
  -sS -D - -o /dev/null \
  https://app.example.com/report
~~~

Never use `curl -I` to prove a GET body is valid: `-I` sends HEAD, which carries no body by design. If redirects occur, cURL only follows them with `-L`; to inspect bodies per hop, record each status and `Location` instead of merging all hops into one response.

### 9.3. Capturing Encoded vs. Decoded Responses Properly

Test method in an **authorized environment** with temporary output files managed by the operator:

~~~bash
# Request gzip and save raw encoded body; leave --compressed off
# when inspecting encoded bytes. Check actual Content-Encoding.
curl --http1.1 --retry 0 --connect-timeout 3 --max-time 20 \
  -sS -D coded.headers \
  -H 'Accept-Encoding: gzip' \
  -o coded.body \
  https://app.example.com/report

# Measure saved file bytes and inspect header bytes.
wc -c < coded.body
xxd -l 32 coded.body
~~~

If the server actually sent `Content-Encoding: gzip` and the file holds a gzip stream, test integrity:

~~~bash
gzip -t coded.body
gzip -dc coded.body | wc -c
~~~

**Do not run `gzip -t` solely because the request sent `Accept-Encoding: gzip`**: the server may choose to return uncompressed content. Inspect headers and saved bytes first. Some clients/proxies handle content coding differently; if suspecting auto-decoding, check cURL version and exact flags.

To **request and auto-decompress** using codings supported by the cURL build:

~~~bash
curl --compressed --retry 0 --connect-timeout 3 --max-time 20 \
  -sS -D decoded.headers \
  -o decoded.body \
  https://app.example.com/report

wc -c < decoded.body
~~~

Two separate runs may be generated by the server at **different timestamps**, so contents, `ETag`, and lengths may differ. Only compare encoded vs. decoded byte counts directly as a pair when confirmed to be **the exact same representation/version**; if payloads vary over time or per user, record request ID/hash/ETag and run controlled comparisons.

### 9.4. Inspecting Raw Chunk Framing When Truly Needed

In cURL, `--raw` disables certain internal HTTP decoding steps, including transfer/content encoding per version docs, helping save a sample close to framed HTTP/1.1 body bytes:

~~~bash
# Use only when inspecting raw chunked bytes; confirm response is HTTP/1.1.
curl --http1.1 --raw \
  --retry 0 --connect-timeout 3 --max-time 20 \
  -sS -D raw.headers -o raw.body \
  https://app.example.com/report

xxd -l 192 raw.body
~~~

**Warning:** depending on backend and cURL version, `--raw` leaves both chunk framing and content coding intact in the output. Feeding a `Content-Encoding: gzip` raw output directly to a JSON parser creates false errors. Verify outputs, headers, cURL version, and data security limits before analyzing.

`Transfer-Encoding: chunked` does not exist in HTTP/2 or HTTP/3; forcing `--http1.1` tests **the HTTP/1.1 path**, which does not replicate browser HTTP/2 behavior if the bug occurs only on h2.

## 10. Using Logs and Captures to Pinpoint the Truncation Point

### 10.1. Packet Captures Cannot Always Read HTTP

With HTTPS, network packet captures show **TCP/TLS records** without plaintext `Content-Length`, chunk sizes, compressed bodies, or HTTP/2 frames unless decrypted. To pinpoint truncation, prioritize:

- Client/application logs: received byte count, response headers, parser/decoder errors, and request ID.
- Reverse proxy access/error logs: upstream/downstream statuses, response lengths, timeouts/resets, upstream close reasons, per-hop byte counts.
- Server logs: bytes written, exceptions, cancellations, compression middleware, response completion.
- Authorized TCP/TLS captures at client/server: FIN/RST, retransmissions, packet loss, disconnect timestamps.
- Decrypted captures or traces **only in authorized environments**, strictly protecting key material and sensitive payloads.

Example TCP/443 capture on the proper host and interface:

~~~bash
sudo tcpdump -ni eth0 -tttt \
  'tcp port 443 and host 192.0.2.40'
~~~

When saving samples, bound packet count/duration/snaplen and protect the files, since even TLS metadata can be sensitive. **You cannot count actual body bytes solely from total TCP bytes** due to TLS record headers, retransmissions, and multiple HTTP requests sharing a connection.

### 10.2. Synchronizing Three Measurement Points

~~~text
Client                      Reverse proxy                    Backend
  | ---- request -------------> | ----- upstream request -------> |
  |                             | <--- upstream content ---------- |
  | <--- downstream content ---- |                                  |
  | [decoder/truncation?]        | [timeout/reset/rewrite?]        | [write exception?]
~~~

Record matching **UTC timestamps and request/trace IDs**. For a failure, check:

1. Did the backend log “response complete”?
2. How many **upstream encoded/content bytes** did the proxy receive, and did it observe valid EOF/zero chunk/END_STREAM?
3. Did the proxy alter content coding, change framing, or retry upstream?
4. How many encoded bytes did the client receive, and did decompression succeed?
5. Did TCP/TLS see FIN/RST/timeouts on any leg?
6. Is there valid streaming, Range, or bodyless response semantics preventing a naive “full file” byte check?

When a proxy re-compresses, **`upstream_bytes ≠ downstream_bytes` can be completely normal**. Treat byte mismatches as evidence only after verifying units and authorized transformations.

### 10.3. Proxies Can Rewrite Content-Length and Transfer Coding

Example:

~~~text
Upstream -> Proxy:
  HTTP/1.1 200
  Transfer-Encoding: chunked
  Content-Encoding: gzip
  [chunked gzip bytes]

Proxy -> Client:
  HTTP/2 200
  Content-Encoding: gzip
  DATA frames + END_STREAM
~~~

This conversion is completely valid if the proxy strips chunking, preserves the gzip stream intact, and closes the HTTP/2 stream cleanly. A proxy might also decompress upstream bytes and send plain JSON; in that case it must adjust `Content-Encoding`, `Content-Length`/framing, and related metadata. Leaving the encoded `Content-Length` while sending a decoded body causes framing mismatches.

Note that proxy log fields like `body_bytes_sent`, `response_length`, and `upstream_response_length` can vary in units/semantics across software and versions; check metric definitions before subtracting values.

## 11. Special Cases That Are Not Truncated Bodies

### 11.1. HEAD and 304 Not Modified

A HEAD response can advertise the `Content-Length` of the representation GET would return while **carrying no body**. A 304 conditional cache validation response likewise carries no body and expects the client to use its cached representation. Seeing `Content-Length: 1200` on HEAD or 304 does not mean 1,200 body bytes should arrive for that response.

Valid check: issue an actual GET and record cache/ETag conditions if needed; never infer the server dropped 1,200 bytes from HEAD.

### 11.2. 206 Partial Content and Range Requests

When a client fetches ranges via `Range`, the server may answer `206 Partial Content` with `Content-Range`:

~~~http
HTTP/1.1 206 Partial Content
Content-Range: bytes 0-99/1000
Content-Length: 100

[first 100 bytes of resource]
~~~

Here, receiving only 100 bytes **matches the Range request**, not a truncated 1,000-byte file. With multipart ranges, framing/body differs; inspect content-type and each part. Behind CDNs, download managers often assemble range slices, producing many 206 log entries for a single file upstream.

### 11.3. Streaming, SSE, and Long Polling

Streaming responses intentionally **omit `Content-Length`** because total length is unknown upfront—for example Server-Sent Events or gRPC server streaming. Never expect “the body must reach 10 KB” when no fixed-size contract exists.

Success criteria must follow protocol:

- HTTP/1.1 chunked: valid chunk boundaries; when the stream ends intentionally, framing must finish cleanly.
- HTTP/2: stream does not reset unexpectedly and ends with `END_STREAM` when meant to finish.
- gRPC stream: every message has complete prefix/payload; stream ends with trailers/`grpc-status` per method.
- SSE/long polling: events, heartbeats, timeouts, and reconnect behavior per contract.

If a proxy’s idle timeout is shorter than intervals between valid heartbeats/events, it can close the stream prematurely. Compare timeouts and load before raising timeouts globally.

### 11.4. A Complete Payload Can Still Be Business-Invalid

Even when `Content-Length` matches, chunked framing closes cleanly, and gzip decodes cleanly, the app may still receive schema-invalid JSON, missing fields, or mismatched protobuf versions. That is a **semantic/application issue**, not transport truncation, unless evidence shows bad serialization or upstream source truncation prior to building the response.

Strong checksums/digests verified at the app layer or HTTP content integrity headers help detect data alteration; `ETag` is not always a cryptographic checksum and can vary across encodings.

## 12. Symptom-Driven Diagnostic Matrix

| Symptom | Hypothesis | Confirmation/falsification test |
| --- | --- | --- |
| cURL reports partial file (e.g., exit 18) | `Content-Length`/chunked incomplete. | Capture headers, raw body, transfer logs, proxy/server close, and byte counts. |
| `curl --compressed` reports decode error | Coded stream corrupted, wrong coding header, or truncated. | Fetch coded body, check `Content-Encoding`, run `gzip -t`, compare hops. |
| HTTP 200 yet JSON parse fails | Truncated body **or** malformed JSON generated. | Byte-level body, decode success, JSON parser message, app log/request ID. |
| Some downloads succeed, others come up short | Backend/proxy timeout, load balancing, Range/cache differences. | Per-IP/per-backend request ID, status, `Content-Range`, source network. |
| HTTP/1.1 chunked fails, HTTP/2 succeeds | H1 framing/proxy path differs from h2. | Pin protocol, trace each hop, verify zero chunk/end semantics. |
| HTTP/2 stream resets while TCP stays open | `RST_STREAM`/flow-control/peer/gateway on single stream. | HTTP/2 error code, stream ID, gateway/backend logs. |
| gRPC HTTP 200 yet missing data/trailers | Incomplete gRPC message or missing RPC status. | Message-length prefix, trailers/`grpc-status`, backend close. |
| Client sees `Content-Length: 1200`, gunzipped file 8000 B | Likely completely normal. | Compare encoded vs. decoded counts and headers. |
| HEAD/304 has no body | Normal per HTTP semantics. | Compare corresponding GET; inspect cache/ETag. |
| 206 returns 100 bytes of 1000-byte file | Normal per Range request. | Inspect `Content-Range` and `Range` header. |
| Fails only through proxy/CDN | Framing/compression conversion or bad cache leg. | Compare upstream/downstream encodings, lengths, statuses, proxy logs. |
| TCP/TLS failed | Never reached HTTP body. | DNS/IP route, TCP SYN/SYN-ACK, TLS SNI/cert/alert first. |

## 13. Step-by-Step Investigation Workflow

### Step 1 — Lock Down Reproduction Conditions

Record fully: hostname/URL/HTTP method, relevant request headers (`Accept-Encoding`, `Range`, cache validators), client/source network, IPv4/IPv6, proxy/VPN, HTTP version, TLS version if relevant, response status, UTC timestamp, and request ID. Ask whether the error is **constant, intermittent, load-dependent, or tied to a single backend**.

If responses contain personal data, do not dump entire bodies into uncontrolled shared logs. Use test endpoints or non-sensitive samples whenever possible.

### Step 2 — Verify Pre-HTTP Layers

Measure DNS A/AAAA/CNAME, actual selected remote IP, route, TCP connect, and TLS. A `curl` connect timeout has no HTTP body to call truncated. If multiple IPs exist, probe per-IP while preserving hostname/SNI via `--resolve` when authorized.

### Step 3 — Identify HTTP Protocol and Framing

Read response status, method, HTTP version, and headers:

- H1: valid `Content-Length`? `Transfer-Encoding: chunked`? Or close-delimited?
- H2/H3: did DATA stream finish? Does `content-length` (if present) match total content?
- Do HEAD/204/304/206/streaming impose special semantics?
- Did a proxy convert h1↔h2, re-compress, or modify headers?

### Step 4 — Separate Encoded and Decoded Payloads

Record `Content-Encoding`, `Accept-Encoding`, encoded byte count, and decoded byte count. If gzip, validate gzip stream integrity with appropriate tools. Never compare decoded file size against encoded `Content-Length`. If compression metadata disagrees, locate the middleware/proxy changing coding/length.

### Step 5 — Classify Termination Signals

H1: did all N bytes per `Content-Length` or zero chunk/trailers arrive? Does close-delimited framing risk silent truncation? H2/H3: did the stream close cleanly or reset/abort? gRPC: is every message complete and are trailers/`grpc-status` intact?

Explicitly note **the first point lacking full completion evidence**, e.g., “proxy received complete upstream bytes, yet client received only 73/100 bytes downstream.”

### Step 6 — Correlate Hops via Request ID Logs

Match client, edge/proxy, and backend by timestamp/ID. Compare units **only after understanding them**: raw wire bytes, encoded content bytes, decoded content bytes, HTTP response body bytes, application serializer bytes. If the proxy re-compresses, normalize comparisons before concluding where bytes were lost.

### Step 7 — Test a Single-Factor Change and Verify

Controlled tests: toggle gzip on one endpoint, switch proxy path, pin HTTP/1.1 vs. HTTP/2, adjust streaming idle timeout, or fix response-end handling. Keep payload/URL/source/load comparable; have a rollback plan. After remediation, verify **framing + decode + parse + business result**, not merely HTTP 200.

## 14. Practice Case A — Valid Content-Length Header Yet Body Closed Early

**Simulated context:** Downloading a JSON report over HTTPS; server returns `Content-Length: 50000`, yet cURL intermittently fails with `partial file`. Failures rise under load and cluster on one edge.

**Illustrative evidence:**

~~~text
Request ID: rpt-901
HTTP/1.1 200 OK
Content-Length: 50000
Content-Encoding: identity

Client received body: 31872 bytes
curl exit: 18 (example)
Proxy log: downstream connection closed prematurely
Backend log: wrote 50000 bytes
~~~

**Analysis:**

1. H1 framing expects 50,000 content bytes; client received 31,872 → **missing 18,128 bytes** in this request.
2. Backend logging all bytes written does not prove the client received them; kernel/proxy buffers may still hold data when the socket closes.
3. Inspect proxy downstream bytes, RST/FIN, queues, timeouts, and client source; if the proxy received complete upstream data yet sent fewer bytes downstream, truncation happened at **proxy→client or client**.
4. Under HTTPS, undecrypted PCAPs cannot directly count plaintext body bytes; rely on TLS endpoint/cURL metrics and logs.

**Remediation:** Fix the root cause of early closure (timeout, process crash, backpressure, or network reset) after verification. Never change `Content-Length` from 50,000 to 31,872 to “make the error go away”: that legitimizes truncated data.

**Verification:** Under matching payload/source/load, cURL downloads exactly 50,000 encoded content bytes, JSON parses cleanly, and the application returns accurate results.

## 15. Practice Case B — Chunked Response Missing Terminating Chunk

**Simulated context:** A streaming endpoint emits `Transfer-Encoding: chunked` over HTTP/1.1. The client parses several events and eventually throws `unexpected EOF`. No `Content-Length` is sent.

**Condensed observation:**

~~~text
Transfer-Encoding: chunked
Content-Type: text/plain

4\r\nWiki\r\n
5\r\npedia\r\n
[connection closes before "0\r\n\r\n"]
~~~

**Analysis:** Initial chunks are valid and produce `Wikipedia`, yet **framing lacks the terminating zero chunk**. For a response expected to finish, that marks a truncated chunked transfer. Ask whether the app server intentionally ended the stream, or whether a proxy idle timeout/draining or network drop hit between chunks. If the stream is intentionally open-ended, absence of chunk 0 **while the stream remains open** is not a fault; abnormal closure is.

**Control check:** Correlate upstream server logs, proxy logs, and client traces by request ID. If backend emitted chunk 0 yet the edge failed to forward it, the bug is in the proxy/downstream path. If backend failed to emit chunk 0 due to a handler exception, investigate the backend.

**Verification:** When the stream finishes normally, the client receives all chunks and terminator; or for long-lived streams, unexpected closes cease and event delivery satisfies the contract.

## 16. Practice Case C — Proxy Re-Compresses/Decompresses Without Updating Length

**Simulated context:** Backend returns 1,200 bytes of gzipped content; proxy middleware decompresses it into 8,000 bytes of JSON yet keeps `Content-Length: 1200` or `Content-Encoding: gzip` toward the client.

~~~text
Backend -> Proxy:
  Content-Encoding: gzip
  Content-Length: 1200
  Body: 1200 gzipped bytes

Proxy -> Client (illustrative bug):
  Content-Encoding: gzip
  Content-Length: 1200
  Body: 8000 plain JSON bytes
~~~

**Problem:** Client expects 1,200 gzipped bytes yet receives plain JSON; the gzip decoder fails with invalid header errors. Sending 8,000 bytes while advertising `Content-Length: 1200` on a persistent connection can also desynchronize framing for the next response. This is a **coordination bug between content coding and framing**, not “poor gzip compression ratio.”

**Investigation:** Compare headers/encoded bytes at each hop, inspect compression middleware configs and logs, test GET of the same payload with `Accept-Encoding: identity` and `gzip`, and inspect `Vary: Accept-Encoding` cache behavior. Do not disable compression globally if only one route has broken middleware.

**Remediation:** Ensure the proxy emits coding/length/framing **matching the actual body sent**, or passes the original gzip stream untouched per design. Include rollback and multi-client verification.

**Verification:** Both encoded and decoded bodies are valid, JSON parses cleanly, no mismatch occurs on HTTP/1.1 or HTTP/2, and caches serve the right representation per request.

## 17. Practice Case D — HTTP/2 Stream Reset Looks Like a Truncated Body

**Simulated context:** Browser receives HTTP/2 `:status 200` for a download yet reports a stream error before completion; the TCP connection to the CDN stays open and other requests succeed.

**Evidence:**

- HTTP/2 client logs show stream ID X received `RST_STREAM` or ended abnormally.
- Server sent partial DATA; `content-length` (if present) was not satisfied on that stream.
- Gateway logs for the same request ID show upstream timeout or reset when backend overloaded.
- TCP did not necessarily reset, because HTTP/2 multiplexing shares one TCP connection across streams.

**Conclusion:** This is an **HTTP/2 stream** incident, insufficient to claim TCP dropped or `Content-Length` was wrong initially. Find why the stream aborted: client cancel, backend timeout, proxy buffer limit, flow control, or bug.

**Remediation:** Identify the `RST_STREAM` emitter and error code/timeout in logs, and adjust one config or fix upstream per evidence; do not downgrade all HTTP to 1.1 before assessing impact.

**Verification:** Stream ends cleanly with `END_STREAM`, DATA octets match metadata, application file/checksum is valid, and sibling streams remain unaffected.

## 18. Practice Case E — gRPC Streaming Missing Messages/Trailers

**Simulated context:** A gRPC server-streaming RPC sends multiple messages before a proxy closes the stream on idle timeout. Client sees HTTP/2 200 and received several protobuf messages, then gets gRPC `UNAVAILABLE` or “unexpected EOF.”

**Simulated data:**

~~~text
Message 1: flag=0, length=6, all 6 bytes received
Message 2: flag=0, length=1024, only 750 bytes received
Trailers: no valid terminating grpc-status observed
Proxy: upstream stream closed on timeout
~~~

**Analysis:**

1. Message 2’s envelope declared 1,024 bytes yet only 750 arrived → message 2 is incomplete.
2. HTTP/2 status 200 cannot save the RPC because data framing and trailers remain unfinished.
3. Cross-check streaming heartbeats, proxy idle timeouts, backpressure, message size, flow control, and backend logs.
4. If the backend uses `grpc-encoding`, prefix length is **encoded message bytes**, not decoded protobuf size; check logs/decoders at the proper layer.

**Remediation:** Fix stream lifetime and termination logic per contract (or ensure valid heartbeats if protocol permits), and handle backpressure/cancellation. Never try to fix this by adding a fixed `Content-Length` to a stream of unknown total size.

**Verification:** Client receives complete envelopes/payloads for every message, stream ends cleanly, `grpc-status` reflects true outcome, business logic completes, and no packets drop after timeout.

## 19. Practice Case F — 206 Partial Content Mistaken for Truncation

**Simulated context:** A client downloads a 10 MB file via multiple Range requests; proxy logs show many `206` responses of only 1 MB each. Dashboards alert “response size smaller than file size,” and engineers suspect truncation.

**Evidence:**

~~~text
Request: Range: bytes=0-1048575
Response: 206 Partial Content
Content-Range: bytes 0-1048575/10485760
Content-Length: 1048576
~~~

**Analysis:** Returning **1,048,576 bytes** matches the requested byte slice, not a truncated 10 MB file. Inspect the remaining Range requests and client assembly logic rather than expecting each response to contain the entire file.

**Investigation:** Record `Range`/`Content-Range`, status, per-part length, `ETag`/`If-Range` if present, and full-file checksum after assembly. An individual part with a valid `Content-Length` can still be truncated, though it must be compared against **that part’s length**, not the full resource.

**Verification:** All parts download completely with no overlaps or byte gaps, and final assembled checksum matches.

## 20. Self-Check Exercises and Answers

### Exercise 1 — Bytes or Characters?

A response sends `{"status":"ok"}` as UTF-8 ASCII without a newline. What is the proper `Content-Length`?

**Answer:** **15 bytes**. Appending a `\n` newline makes it **16 bytes**; Unicode characters can exceed one byte each in UTF-8.

### Exercise 2 — Missing Part of Content-Length

HTTP/1.1 returns `Content-Length: 1000`, yet the client receives 725 body bytes before connection close. How many bytes are missing and what error layer is this?

**Answer:** **275 bytes** missing under HTTP/1.1 content framing. Inspect logs/captures across hops to locate where truncation occurred rather than guessing a specific backend or route caused the loss.

### Exercise 3 — Chunked Length

A chunked response contains chunk `4` holding `Wiki`, chunk `5` holding `pedia`, and a valid zero chunk. How long is the content delivered to the application?

**Answer:** **9 bytes** (`Wikipedia`). On the HTTP/1.1 wire there are additional hex lengths, CRLFs, and the zero chunk; do not confuse total framing wire bytes with content size.

### Exercise 4 — Missing Zero Chunk

Chunked transfer sent all JSON bytes, then the connection closed before `0\r\n\r\n`. Can the message be considered complete under HTTP/1.1 framing?

**Answer:** No. When a response uses chunked encoding and is supposed to finish, missing the zero-size chunk/trailer terminator indicates incomplete framing even if an app parser manages to read partial JSON.

### Exercise 5 — Content-Length with gzip

Decompressed JSON is 8,000 bytes; the gzip stream is 1,200 bytes; response carries `Content-Encoding: gzip` and `Content-Length`. What should `Content-Length` be?

**Answer:** **1,200** bytes of encoded content, when sent with `Content-Length` framing and no overriding transfer coding. Never compare the 8,000 decompressed bytes to claim a mismatch.

### Exercise 6 — Wrong Content-Encoding Header

Server returns plain JSON while keeping `Content-Encoding: gzip`. What happens?

**Answer:** Auto-decompressing clients try to parse JSON as gzip and fail with invalid header/decompression errors. Inspect coded bodies and headers across proxies/middleware, and align metadata with payload.

### Exercise 7 — Does HTTP/2 Have Chunked?

An HTTP/2 request carries `content-length: 500`. Must the server send `Transfer-Encoding: chunked` and a terminating chunk 0?

**Answer:** **No**. HTTP/2 uses DATA frames and `END_STREAM`/trailing HEADERS. `content-length`, if sent, must match content size without turning h2 into HTTP/1.1 chunked.

### Exercise 8 — RST_STREAM vs. TCP RST

One HTTP/2 stream receives `RST_STREAM`, while sibling streams on the same TCP connection keep working. Can you say the TCP connection reset?

**Answer:** No. HTTP/2 `RST_STREAM` is a **per-stream** signal, distinct from connection-wide TCP RST. Check HTTP/2 error codes and upstream logs.

### Exercise 9 — gRPC Message Prefix

A gRPC envelope has flag 0 and length 6. Five prefix bytes and 4 payload bytes arrive before the stream closes. How many bytes are missing?

**Answer:** **2 message payload bytes** are missing. HTTP status 200 does not confirm RPC success; inspect stream termination and `grpc-status`.

### Exercise 10 — HEAD vs. GET

`curl -I` returns `Content-Length: 1200` with no body. Is this truncation?

**Answer:** No. HEAD carries no response body by standard. `Content-Length` describes the corresponding GET content; test GET to inspect the body.

### Exercise 11 — 206 Range

Client requests `bytes=0-99` of a 1,000-byte file; server returns 206 with `Content-Range: bytes 0-99/1000` and a 100-byte body. Are 900 bytes missing?

**Answer:** No; the response returned **the exact requested 100-byte slice**. Inspect the other Range requests and assembly logic if the client expects the whole file.

### Exercise 12 — gRPC HTTP 200

An HTTP/2 stream returns `:status 200`, lacks a `grpc-status` trailer, and resets. Can you conclude the RPC succeeded?

**Answer:** No. HTTP 200 is insufficient; inspect gRPC framing and status/trailers per contract. Stream resets usually point to proxy/backend or cancellation checks.

### Exercise 13 — Streaming Without Content-Length

An SSE endpoint omits `Content-Length`, holds connections open for minutes, and emits events every 30 seconds. Is the server violating protocol by missing a header?

**Answer:** No. Streaming responses often lack a known total length upfront. Criteria are valid framing, contract-compliant heartbeats/events, and absence of unexpected closes; H1 uses chunked while h2/h3 use stream framing.

### Exercise 14 — Proxy Re-Compression

Upstream sends 1,200 bytes gzipped; proxy decompresses to 8,000 bytes JSON and sends plain JSON downstream. Can it keep `Content-Length: 1200` and `Content-Encoding: gzip`?

**Answer:** No. The proxy changed the representation; it must update content coding and framing/length to match the body **actually transmitted**, or pass the original gzip stream unchanged. Check cache metadata too.

### Exercise 15 — Reading cURL Output

`curl --compressed` saves an 8,000-byte file; response shows `Content-Length: 1200` and `Content-Encoding: gzip`. Is concluding truncation correct?

**Answer:** No. cURL auto-decompressed the stream, so 8,000 is decoded bytes while 1,200 is encoded bytes. Capture the coded representation and verify the gzip stream/headers for the same response.

## 21. Investigation Report Template

~~~text
INCIDENT:
Ticket, UTC timestamp, and measurement window:
Hostname/URL, method, query, HTTP version, actual remote IP:
Client source, proxy/VPN/LB/CDN, request ID:
Symptoms/exit code/parser errors, error rate, and load level:
Request headers: Accept-Encoding, Range, validators, cache:
Did TLS/TCP connect? Any DNS/route/ALPN anomalies?

RESPONSE FRAMING:
Status (including 204/304/206/HEAD/streaming if applicable):
Content-Length, Transfer-Encoding, Content-Encoding:
Vary, Content-Type, Content-Range, ETag if relevant:
HTTP/1.1: bytes after headers, terminating chunk/trailers:
HTTP/2/3: DATA octets, END_STREAM/RST_STREAM/abort:
Complete vs. truncation outcome, tool evidence:

COMPRESSION / INTEGRITY:
Client offered Accept-Encoding:
Server selected Content-Encoding:
Encoded bytes, decoded bytes, application size:
Decoder result (gzip integrity, br/zstd if supported):
Did JSON/protobuf content parse cleanly?
Did any middleware/proxy/cache transform content?

gRPC (IF APPLICABLE):
HTTP/2 or gRPC-Web? content-type/grpc-encoding:
Per-message flag, message length, received bytes:
Trailers grpc-status/grpc-message, business status:
Stream cancellation, deadlines, reset/error code:
Did upstream proxies speak proper HTTP/2/gRPC protocol?

PER-HOP EVIDENCE:
Client received bytes, error/timestamp:
Proxy upstream bytes vs. downstream bytes, metric semantics:
Backend response completion/write errors:
TLS/TCP FIN/RST, timeouts, packet loss/return path if any:
Did trace/request ID correlate all three measurement points?

CONCLUSION AND VERIFICATION:
First layer proven to fail:
Insufficient data; remaining hypotheses:
Approved change, risks, and rollback plan:
Post-change measurement under same source/payload/load/protocol:
Body complete + decode OK + parse OK + business outcome OK:
Observation window across failure cycle and user cohorts:
~~~

Example clear report: **“At 09:12 UTC, request R901 from branch A received HTTP/1.1 200 with Content-Length 50,000 and Content-Encoding identity, yet the client received only 31,872 content bytes before the connection closed. Backend logged 50,000 bytes written, while proxy downstream logs recorded premature closure for the same request ID. Data isolates the fault to the proxy→client leg or downstream handling; additional captures/logs are required before naming a specific device.”**

## 22. Acceptance Checklist

- [ ] Recorded exact URL, method, source, actual IP, HTTP version, timestamp, and request ID.
- [ ] Distinguished **encoded content bytes**, **decoded bytes**, **chunk/framing overhead**, and application bytes.
- [ ] Read response status/method before interpreting `Content-Length`, especially for HEAD, 1xx, 204, 304, 206.
- [ ] For HTTP/1.1 `Content-Length`, verified arrival of all N encoded content bytes.
- [ ] For HTTP/1.1 chunked, verified chunk sizes, chunk payloads, zero chunk, and trailer termination when response ends.
- [ ] Did not expect `Transfer-Encoding: chunked` in HTTP/2/3; verified DATA/`END_STREAM` and HTTP/2 stream resets.
- [ ] Inspected `Accept-Encoding`, `Content-Encoding`, `Vary`, and decoder results when suspecting compression.
- [ ] Did not compare a decompressed file directly against the `Content-Length` of a gzip stream.
- [ ] For gRPC, separated 5-byte message envelope, message payload, and `grpc-status` trailers; HTTP 200 alone is insufficient.
- [ ] For proxies/CDNs, compared upstream/downstream evidence only after confirming protocol translation and content transformation.
- [ ] Used decrypted PCAPs or response body logs strictly within authorization, protecting data and key material.
- [ ] Separated pre-HTTP DNS/TCP/TLS failures from framing/content-coding/application-parser errors.
- [ ] Tested one controlled change with a clear rollback, and re-measured under the load/conditions that triggered the failure.
- [ ] Conclusion provides evidence of the exact point of byte loss/reset/coding mismatch and verifies business outcome post-fix.

**Core principle:** **`Content-Length` and chunked encoding define content boundaries in HTTP/1.1; `Content-Encoding` governs representation decoding; HTTP/2/3 and gRPC use their own framing and completion signals.** To determine whether data was genuinely truncated or merely differs in size due to compression, HEAD, Range, or streaming, cross-reference **the exact layer, exact byte unit, exact request, and exact network hop**. Only when evidence pinpoints the first failing boundary can changes to proxies, backends, timeouts, or codecs be accurate rather than guesswork.
