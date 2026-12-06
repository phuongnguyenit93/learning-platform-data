# Distinguishing Connection Time, Time to First Byte, and Total Content Download Time

In the HTTP request–response lifecycle, the statement **“the API took 2 seconds”** is not enough to identify the cause of slowness. Those two seconds could have been spent **resolving DNS and connecting**, **sending the request/uploading the body**, **waiting for the server to process before the first response byte**, or **downloading a large response body until completion**. Three commonly cited metrics — **connection time**, **time to first byte (TTFB)**, and **total/download time** — measure different segments of the journey and are not interchangeable.

This lesson belongs to the **Request Lifecycle** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. The topic **“Distinguishing connection time, waiting for the first byte, and downloading complete content”** is framed within full HTTP context: URLs determine origin, methods and bodies affect upload/processing, headers/statuses affect how responses are received, HTTP/1.1–HTTP/3 affect connections/streams, and caches and redirects can alter actual exchange counts. The goal is knowing **from where to where you are measuring**, without confusing client measurements with server-side business execution time.

After this lesson, you can:

- Sketch a **timeline** from when the client begins calling a URL until the response is read and decoded.
- Distinguish **DNS lookup**, **TCP/QUIC connect**, **TLS/ALPN**, **sending request**, **TTFB**, **receiving full response body**, **parsing**, and **deadlines**.
- Interpret `curl -w` milestones accurately, such as `time_namelookup`, `time_connect`, `time_appconnect`, `time_pretransfer`, `time_starttransfer`, and `time_total`.
- Understand why those values are primarily **cumulative timestamps**, never added together to calculate total latency.
- Explain how **keep-alive, connection pooling, HTTP/2 multiplexing, HTTP/3 QUIC, proxies, caching, redirects, and streaming** affect measurements.
- Diagnose **high TTFB**, **slow download**, **slow connect**, or **truncated responses**, and practice using `curl` and Java HTTP Client.

## 1. Clock model of an HTTP request

Suppose a client calls:

```text
GET https://api.example.com/v1/reports/monthly?month=11
Accept: application/json
```

A request **needing a new HTTPS/TCP connection** can pass through these milestones:

```mermaid
flowchart TD
    A["t0: Call begins"] --> B["DNS lookup or cached result lookup"]
    B --> C["TCP handshake / select connection"]
    C --> D["TLS handshake + ALPN"]
    D --> E["HTTP client prepares and sends request"]
    E --> F["Proxy / server receives and processes"]
    F --> G["t_first: First response byte / response headers"]
    G --> H["Response body transmitted over network"]
    H --> I["t_end: Body completes validly"]
    I --> J["Decompress, decode, parse, and return app result"]
```

In practice, **some phases overlap**: the server may begin processing while the client is still uploading; HTTP/2/HTTP/3 have multiple streams sharing one connection; the client may reuse a connection, incurring **no new DNS/TCP/TLS handshake** for the current request.

At least **four different clocks** should be distinguished:

| Clock/milestone | Starts | Ends | Answers the question |
| --- | --- | --- | --- |
| **Connection setup** | When transport setup to endpoint is needed | TCP/QUIC connection ready at its layer | How long did opening the initial channel take? |
| **Secure connection setup** | When secure connection starts | TLS/QUIC handshake and validation satisfy requirements | How long did secure setup take? |
| **TTFB** | At tool's defined start point, usually transfer start | First response byte per tool's definition | How long until the response began arriving? |
| **Total transfer time** | At transfer start | When transfer finishes or fails | How long did the whole transfer take from start to finish? |
| **Application completion** | When caller begins operation | Parsing/validation and app handling finish | How long did the user/caller wait for a usable result? |

**TTFB usually includes phases occurring before the server even processes the request**, so never equate TTFB with “backend processing time”. **Total time usually includes TTFB and body transmission**, so you cannot add total time and TTFB together either.

### 1.1. An illustrative numeric timeline

Suppose a tool measures milestones from transfer start:

```text
t0                0 ms   start
DNS complete     12 ms
TCP connected    45 ms
TLS complete     81 ms
pretransfer      85 ms
first response  290 ms
body complete   970 ms
```

These are **hypothetical numbers**, not a benchmark of a real API.

| Value at milestone | Cumulative value | Implied interval in the example |
| --- | ---: | ---: |
| DNS complete | 12 ms | DNS roughly **12 ms** |
| TCP connect complete | 45 ms | From DNS done to TCP connected: **33 ms** |
| TLS/secure connection complete | 81 ms | From TCP connected to TLS done: **36 ms** |
| Ready to start transfer | 85 ms | Extra prep work: **4 ms** |
| First response byte | 290 ms | From pretransfer to first byte: **205 ms** |
| Body download complete | 970 ms | From first byte to completion: **680 ms** |

**Avoid wrong addition:** `12 + 45 + 81 + 85 + 290 + 970` is not latency. Every milestone is measured from t0. The **205 ms** after pretransfer **is not purely server processing time**: it can contain request upload, proxy transit, queuing, and network latency before the response.

### 1.2. Transfer completion differs from client business completion

An HTTP library may return the response object **when headers arrive**, or **after the entire body has been read**, depending on the BodyHandler. When fetching a 500 MB file, not needing a JSON parser does not mean the transfer finished when `200 OK` appeared. Conversely, for a small JSON body, **decompression, parsing, and validation** can continue after the last byte arrives and add application-layer latency.

Therefore, when saying “request completed”, specify whether you mean **in the client API, at HTTP message framing, at content download, or at business processing**.

## 2. Connection time: DNS, TCP/QUIC, and TLS are distinct milestones

Connecting typically starts with the URL and target selection. Example:

```text
https://api.example.com:443/v1/reports
scheme = https
host   = api.example.com
port   = 443
path   = /v1/reports
```

The client finds a suitable network address (possibly via DNS cache/resolver), then opens transport to the origin or **proxy**. For HTTPS over TCP, the client runs a TLS handshake on TCP; for HTTP/3, TLS 1.3 is integrated into **QUIC over UDP**, with no TCP handshake.

### 2.1. DNS lookup is not TCP connect

DNS lookup locates IP addresses or service info. It can take time due to cache misses, slow resolvers, DNS retries, or IPv4/IPv6 selection. Yet a resolver cache hit can yield near-zero DNS time while **no real network connection** to the server exists yet.

A TCP connect normally requires a **SYN → SYN-ACK → ACK** handshake with the network endpoint; it is subject to RTT, packet loss, firewalls, NAT, and address selection. Even when the DNS address is already known, TCP connect can still be slow.

With a proxy, TCP connects to the **proxy** and the proxy opens a separate upstream connection; client-observed time does not represent TCP connect across all upstream hops.

### 2.2. TLS handshake is a separate step for TCP/TLS

```mermaid
sequenceDiagram
    participant C as HTTPS client
    participant S as HTTPS origin or proxy
    C->>S: TCP SYN
    S-->>C: SYN-ACK
    C->>S: ACK
    Note over C,S: TCP connection ready
    C->>S: TLS ClientHello + SNI + ALPN
    S-->>C: TLS handshake data / certificate
    C->>S: Complete TLS per protocol
    Note over C,S: HTTPS channel ready
    C->>S: HTTP request
    S-->>C: HTTP response
```

Over HTTPS/TCP, **finishing TCP connect does not mean a qualified HTTPS connection exists**. The client still needs the TLS handshake, hostname/certificate validation, and application protocol agreement such as ALPN `http/1.1` or `h2`.

TLS 1.3 session resumption can reduce cost when creating a **new TLS connection**; it differs from **connection reuse** because reuse creates no new TLS connection at all. TLS 0-RTT and QUIC 0-RTT carry limits and replay risks; never assume arbitrary POSTs can safely be sent early.

### 2.3. HTTP/3 has no corresponding TCP connect

HTTP/3 runs on **QUIC/UDP**. Tools reporting `connect`/`appconnect` on HTTP/3 follow library/curl-defined semantics; do not mechanically interpret h3's `time_connect` as **TCP three-way handshake time**. QUIC handshakes, path validation, transport availability, and integrated TLS still incur costs.

If UDP/QUIC is blocked, the client may fail or fall back to HTTP/2/TCP when policy/implementation allows; changing transports can change measured milestones and total latency.

### 2.4. Connection reuse can eliminate the new-connection phase

In an HTTP client with a connection pool:

```text
First GET:
DNS if needed → TCP/TLS handshake → HTTP request → response

Subsequent GET on live connection:
Acquire connection from pool → HTTP request → response
```

HTTP/1.1 typically uses sequential persistent connections; HTTP/2 uses multiple streams on one TCP/TLS connection; HTTP/3 uses multiple QUIC streams on a QUIC connection.

On reuse, **DNS/connect/TLS milestones in the new transfer may read 0 or not reflect a fresh handshake**, depending on the tool. Never conclude networking became “physically 0 ms”; rather, **no new connection setup was needed** for that request.

Connection pools also involve **wait time to acquire a connection or stream slot**; a request can stall before sending even if DNS/connect metrics are near zero. HTTP/2/3 have flow control and stream limits; an open connection does not guarantee an immediate stream assignment.

## 3. TTFB: what exactly is “waiting for the first byte” waiting for?

**TTFB (Time To First Byte)** usually measures the interval from the tool's request/transfer start point until receiving the **first byte of the HTTP response** per the tool's definition. It is **not** “time from when the server enters the controller until the controller returns”, nor is it necessarily the first byte of the response **body**.

For HTTP/1.1, the first response byte can be the start of the status-line/headers, e.g.:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 25

{"id":42,"state":"ready"}
```

In HTTP/2/3, response status/headers travel as binary frames; high-level HTTP tools may report TTFB at the **arrival of response headers** rather than a raw byte on the wire. Exact calculations across browsers, `curl`, APMs, and network libraries are not identical.

### 3.1. TTFB can include multiple components

```mermaid
flowchart LR
    A["Transfer starts"] --> B["DNS / connect / TLS if needed"]
    B --> C["Send request headers / body"]
    C --> D["Proxy: routing, queue, cache, or upstream"]
    D --> E["Server: handler, DB, dependencies"]
    E --> F["Response headers travel over network"]
    F --> G["Client sees first byte/header"]
```

For example, a POST uploading a 100 MB file can have high TTFB even if server business logic is fast, because the client is still **transmitting the body** or a proxy is buffering the upload before the server returns a final response. Conversely, the server can return `401`/`413` early before reading the entire request body, yielding low TTFB despite incomplete upload.

TTFB is commonly affected by:

- **Connection acquisition/setup:** pool waits, DNS, TCP/QUIC, TLS.
- **Request upload:** body send rate, `Expect: 100-continue`, proxy buffering, flow control.
- **Network RTT:** request traveling to server and response headers returning.
- **Server-side queuing:** waiting for worker threads, event loops, DB pools, or rate limiting.
- **Business logic:** auth, routing, DB queries, downstream APIs, template rendering.
- **Proxy/CDN:** cache HITs, TLS edge, upstream retries, and separate connection pools.
- **Client scheduling:** browser queues, service workers, or concurrency limits.

Hence **“high TTFB ⇒ slow database”** is an unsupported conclusion. You need server logs, trace spans, upload metrics, proxy latencies, and connection reuse data to isolate the slow phase.

### 3.2. Does TTFB start when the request reaches the server?

No, **unless the metric itself is defined on the server**. For instance:

| Measurement | Start point | Valid conclusion |
| --- | --- | --- |
| Client TTFB | When client begins transfer per tool | Includes phases before the server ever sees the request |
| Edge upstream header latency | When edge starts forwarding upstream per proxy definition | Describes one upstream hop, not full client TTFB |
| Server handler latency | When framework enters handler until completion or starting response | Does not include DNS/connect/client download |
| Database query duration | Query start until DB returns result | Only one segment of server-side work |
| Browser “Waiting (TTFB)” | Per browser Network Timing model | Check whether connection/request upload are already separated in display |

Two similarly named metrics **cannot be compared directly** if their start/end points differ. When reporting performance, state the **observation point, HTTP version, proxy/cache, and measurement definition**.

### 3.3. Informational responses: 1xx arrives before the final response

A server can send a **1xx informational response** before the final status:

- `100 Continue`: used in `Expect: 100-continue` exchanges for requests with content.
- `103 Early Hints`: provides early hints about resources that may need loading.
- `101 Switching Protocols`: switches protocols in appropriate HTTP/1.1 contexts.

Example:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: GET /page
    S-->>C: 103 Early Hints
    Note left of C: Early info, no final response yet
    S-->>C: 200 OK + response headers
    S-->>C: Response body...
    S-->>C: End of response
```

A tool measuring raw **first response byte** may catch the informational message before the final response; a high-level HTTP client may report only **final response headers**. When `1xx` is present, check how your tool handles the response chain before equating TTFB with “server returned 200”. **`100` or `103` does not mean the request succeeded, nor has the exchange ended.**

### 3.4. Having TTFB does not mean the body has been read

One might observe:

```text
t = 250 ms    Client receives final 200 response headers
t = 260 ms    Client receives first 1 KB
t = 5,500 ms  Client receives last body bytes
```

TTFB is about 250 ms, yet time from start to body completion is 5.5 seconds. A UI showing great TTFB numbers while users wait long for files to load is common. **Never optimize TTFB while ignoring throughput/body completion.**

## 4. Total download time: when does the response finish?

**Total transfer time** is the time from start until the transfer succeeds/fails per the tool. For a response with a finite body, the **content transfer segment after first byte** can include server streaming, network transmission, flow control, and client consumption speed.

Separate three concepts:

- **Time to first response byte/header:** when the client first receives a response signal.
- **Time to last response byte / end-of-message:** when the body ends validly per HTTP framing.
- **Time to usable application result:** when the client finishes decompressing, parsing, validating schema/checksums, and delivering data to the caller.

### 4.1. Body termination varies by HTTP version

| Response style | How content completion is determined |
| --- | --- |
| **HTTP/1.1 `Content-Length: N`** | Read exact N content bytes per message framing |
| **HTTP/1.1 `Transfer-Encoding: chunked`** | Receive terminating chunk, trailers if any, and valid end boundary |
| **HTTP/1.1 close-delimited** | Connection closure acts as boundary per rules; hard to tell clean close from mid-stream failure |
| **HTTP/2** | Receive `END_STREAM` on that stream with no protocol error; check `Content-Length` if declared |
| **HTTP/3** | Receive response-side FIN of QUIC request stream with no reset/protocol error |
| **`HEAD`, `1xx`, `204`, `304`** | By HTTP semantics, no message content to wait to read |

In HTTP/1.1, **one TCP packet does not necessarily hold one response**; the server can split a response across many TCP segments. In HTTP/2/3, DATA frames are likewise not fixed business records. Clients must rely on **HTTP framing and stream termination**, not `read()` or `recv()` call counts.

### 4.2. What causes slow body downloads?

| Cause | Symptoms | Investigation direction |
| --- | --- | --- |
| Large body | Moderate TTFB, high total, high `size_download` | Content size, pagination, streaming, Range |
| Low bandwidth/packet loss | Steady but slow or jittery reading | Throughput, retransmissions, RTT, and network path |
| Server generates content gradually | Low TTFB yet body arrives slowly in pieces | Write/flush timestamps, DB cursors, backend streaming |
| Slow client reading | Server stalls on socket/flow control; download stretches | Backpressure, client file I/O, consumer speed |
| Proxy buffering | Headers/body held at intermediary | Proxy buffering policy, upstream/downstream timings |
| Compression/decompression | Few wire bytes yet long CPU or parse time | `Content-Encoding`, CPU, and decompressed size |
| Throttling/rate limiting | Data rate intentionally capped | Policies, headers, proxy metrics |
| HTTP/2 TCP loss | Multiple streams slow together | TCP retransmissions/HOL and connection telemetry |
| HTTP/3 QUIC congestion | QUIC streams share bandwidth/congestion | QUIC stats, path quality, flow control |

**`Content-Length` is content byte size**, not duration or transfer rate. With `Content-Encoding: gzip`, `Content-Length` (if present) typically counts **transmitted compressed representation bytes**; decompressed data can be much larger. Never compare client JSON character count directly against wire `Content-Length`.

### 4.3. Unbounded bodies: SSE and continuous streaming

A `text/event-stream` (Server-Sent Events) may intentionally remain open to push events over time. For this connection type:

```text
t0:      response headers arrive
t1:      event #1
t2:      event #2
t3:      heartbeat
t4:      event #3
...      continues until canceled/closed
```

**There is no finite “total time to end of body”** while the stream runs as designed. Rather than measuring full download, measure **time to first event, inter-event intervals, event latency, reconnects, and bytes/sec**. When the caller cancels SSE, that can be normal operation, not a “file download complete” transfer.

An API using NDJSON can also emit record by record; record boundaries are defined by the **application format**, not TCP segments, chunked chunks, or HTTP/2 DATA frames.

### 4.4. Status `200` first, broken body later

Suppose:

```text
HTTP/1.1 200 OK
Content-Length: 1000000

Client receives first 400000 bytes
→ TCP connection is reset
```

TTFB can look great because headers arrived fast. Yet the response **is incomplete**: 400,000 out of 1,000,000 bytes. If the app checks only status `200`, it reports a false success.

Similar failures:

- HTTP/1.1 chunked stream missing the terminating chunk.
- HTTP/2 stream receives `RST_STREAM` before `END_STREAM`.
- HTTP/3 QUIC stream is reset before FIN.
- Content-Length disagrees with total received bytes.
- Full bytes downloaded, but gzip decompression fails or JSON fails to parse.

**Mid-stream errors can happen after server/proxy already sent final status**. Once headers are transmitted, an intermediary cannot always switch to `502`/`504`; it may only close/reset the stream. Always monitor **both HTTP status and body-read outcome/exit code/exceptions**.

### 4.5. Calculating the body download phase duration

If a tool reports:

- `T_first = 0.290 s`: first response byte,
- `T_total = 0.970 s`: transfer complete,

then an estimate of the post-first-byte segment is:

```text
Body/response transfer phase ≈ T_total − T_first
                             = 0.970 − 0.290
                             = 0.680 seconds
```

This is **not strictly “pure Internet content transmission time”**: it can include server pauses generating later chunks, sending trailers, final tool processing, and proxy buffering. With 1xx, redirects, or special streaming, verify how the tool defines first/total.

## 5. Timeouts are not all on the same clock

When a request fails with a timeout, the message **“request timed out”** does not say which stage expired. Identify **who set the limit and from what starting point**.

| Timeout/deadline | What is it waiting for? | Can it fire before any HTTP status? |
| --- | --- | --- |
| **DNS resolution timeout** | Resolver returning required addresses/info | Yes |
| **Pool/connection acquisition timeout** | Acquiring a connection or stream slot from client pool | Yes |
| **Connect timeout** | Establishing TCP/QUIC transport connection per library definition | Yes |
| **TLS/handshake timeout** | Finishing security setup/protocol negotiation | Yes |
| **Write/upload timeout** | Sending request headers/content in time | Yes |
| **Response headers/first-byte timeout** | Receiving first response or final headers per API | Yes |
| **Read/idle timeout** | Receiving more bytes while reading response stream | Can fire **after** status `200` arrived |
| **Overall/request timeout** | Entire call within time budget | Can fire at any stage |
| **Application processing deadline** | Parsing/validating/delivering result to caller | Can fire after HTTP body completed |

Names and calculation **are inconsistent across HTTP clients**: some libraries offer only connect and request timeouts; others separate first byte, header read, idle read, and total transfer. Read the exact documentation of your client instead of guessing.

### 5.1. Read/idle timeout differs from overall deadline

An **idle read timeout** may reset each time new bytes arrive. If the server sends one byte every 4 seconds and the idle limit is 5 seconds, the stream can drag on indefinitely without tripping the idle timeout, even as the user waits excessively.

An **overall deadline** normally bounds total time from request start to a client-defined completion event, yet in streaming APIs “completion” might mean **headers arrived and InputStream was returned**, not that the caller finished consuming the body. For long body streams, add **application-level read deadlines and cancellation** covering the read loop if business requirements bound total time.

### 5.2. Proxy timeouts differ from client timeouts

Hypothetical limits:

```text
Client deadline           10 s
CDN → gateway timeout      8 s
Gateway → app timeout      5 s
App → DB timeout           3 s
```

If the gateway does not get an upstream response in time and can still build a response, it may return `504 Gateway Timeout` or a policy-configured code. Yet if the **client hits its deadline before receiving an HTTP response**, the client sees only a client-side timeout error — **no `HTTP 504` to read**.

If the server already sent `200 OK` and part of the body before the proxy/upstream failed, the intermediary **cannot easily swap the status to `504`**; the client may just see a truncated body or stream reset. Combine status, byte counts, completion events, and per-hop logs.

### 5.3. A timeout does not prove the server skipped business processing

Client POSTs to create an order, server commits the transaction, and the response is lost on the return trip. Client hits read timeout and does not know whether the order was created.

**Never auto-retry POST simply because no response arrived.** Require a **server-enforced idempotency key per contract**, a request/transaction ID, or a status-lookup API. This principle holds regardless of new vs. reused connections or HTTP/1.1, HTTP/2, or HTTP/3.

GET/HEAD are generally friendlier to retries per idempotent semantics, yet must still respect rate limits, deadlines, and backoff. State-changing requests require stricter policies.

## 6. Caching, redirects, and proxies can skew measurements against intuition

### 6.1. Cache HIT: low TTFB does not mean the origin is fast

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN edge cache
    participant O as Origin API
    C->>E: GET /v1/catalog
    E->>E: Cache HIT
    E-->>C: 200 OK + cached representation
    Note over E,O: No new origin request generated
```

A client might see 20–40 ms TTFB because the edge is nearby on the network, while the origin **never ran the handler** this time. If the cached entry is stale, the edge may revalidate:

```text
Client → CDN: GET /v1/catalog
CDN → Origin: GET /v1/catalog + If-None-Match: "v7"
Origin → CDN: 304 Not Modified
CDN → Client: 200 OK + cached body
```

Client sees `200` and full body; origin returned `304`. That is a valid cross-hop difference. When evaluating **backend** TTFB, distinguish cache HIT, MISS, REVALIDATED, and whether an upstream request occurred.

### 6.2. Redirect: one user action can generate multiple HTTP exchanges

Example browser/curl configured to follow redirects:

```text
GET http://example.com/page
→ 301/308 Location: https://example.com/page
→ GET https://example.com/page
→ 200 OK + HTML
```

Along the way, the client may need a **new connection** due to scheme/port change, and tools report total time **across the whole redirect chain** in their own ways. `curl -L` can cross multiple statuses and endpoints, so never use one final number to conclude how long a single request took.

When benchmarking an API, compare:

- **No redirect following:** timing and status of the first exchange.
- **Follow redirects:** whole-journey time and hop count; check `url_effective`, `num_redirects`.
- **Direct final URL:** download time of the final response excluding earlier navigation.

**Do not use `-L` casually on state-changing methods like POST/PATCH** before understanding method preservation/conversion on `301`/`302`/`303`/`307`/`308` and credential-forwarding policies.

### 6.3. Forward/reverse proxies: connection time is from the client's perspective only

A request may traverse:

```text
Client → HTTPS/h3 → CDN
       → HTTPS/h2 → Gateway
       → HTTP/1.1 → Application
       → DB query
```

The client measures DNS/connect to the **CDN** or configured **forward proxy**, without automatically knowing when edge–gateway and gateway–app opened connections. Client TTFB can encompass:

- Queuing/load balancing at the edge.
- Connection pool waits between edge–gateway.
- Gateway upstream selection/retries.
- Application processing and returning response headers.
- Header transit time back through the hops to the client.

**An HTTP response using h3 at the client does not prove the app uses h3**. Each hop has its own transport, TLS, framing, connection reuse, and timeouts.

### 6.4. Content negotiation changes payload size and download time

Request headers like `Accept`, `Accept-Language`, and `Accept-Encoding` can cause the server to choose a different response representation:

```http
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip, br
```

A response with `Content-Encoding: gzip` can transmit **fewer bytes** than an uncompressed one, cutting network download time; in exchange, server/client spend CPU compressing/decompressing. `Vary` can affect cache keys and cache HIT rates.

**HTTP/2 HPACK and HTTP/3 QPACK compress header blocks**, distinct from `Content-Encoding` compressing representations. When comparing two measurements, hold **URL, method, request headers, representation, cache state, and HTTP version** equivalent before concluding one transport is faster or slower.

### 6.5. Browsers may avoid sending any network request

A browser can serve a resource from memory/disk cache or a service worker. In that case, timing charts may reflect internal handling only, with no DNS/connect or origin response for that access. Inspect **Size/Transferred**, **Service Worker**, cache flags, and DevTools settings before citing TTFB as proof of fast origin response.

## 7. How to read and use `curl -w` milestones

For a typical transfer, `curl --write-out` (`-w`) supports reporting timing values. The names below are common curl variables, though **version/build and transport** can affect measurement details.

| `curl -w` variable | Common meaning |
| --- | --- |
| `%{time_namelookup}` | From transfer start until name resolution completes per curl. |
| `%{time_connect}` | From start until transport connection is established to the remote host **or proxy**. |
| `%{time_appconnect}` | From start until TLS/SSL/SSH/application handshake completes, if any; not always non-zero. |
| `%{time_pretransfer}` | From start until curl is ready to begin transfer per tool definition. |
| `%{time_starttransfer}` | From start until first response byte arrives per curl's definition. Commonly used as TTFB. |
| `%{time_total}` | Total transfer/operation time per curl until completion. |
| `%{size_download}` | Download size per curl's definition; does not automatically equal decompressed/parsed data. |
| `%{num_connects}` | Number of new connections created in the transfer per curl. |
| `%{http_version}` | HTTP version reported by curl for the transfer. |
| `%{http_code}` | Final HTTP status recorded by the tool; also check exit code to confirm success vs. error. |

**Most importantly:** `time_namelookup`, `time_connect`, `time_appconnect`, `time_pretransfer`, `time_starttransfer`, and `time_total` are mostly **cumulative timestamps from start**, not six independent durations.

### 7.1. Subtraction table to use

For a simple single exchange, check start/end definitions before subtracting:

| Segment to estimate | Illustrative formula | Limitations |
| --- | --- | --- |
| After DNS until connected | `time_connect − time_namelookup` | Meaningful only within the same transfer when those phases occurred. |
| After connect until secure handshake done | `time_appconnect − time_connect` | Only when a corresponding handshake occurred; check definitions for HTTP/3/proxies. |
| After pretransfer until first byte | `time_starttransfer − time_pretransfer` | Includes upload, network, proxy, and server; **not purely backend**. |
| From first byte to total | `time_total − time_starttransfer` | Estimates remaining response transfer; may include other activities. |
| Total transfer | `time_total` | Do not add connect or TTFB to it. |

Subtractions **do not apply mechanically** when multi-step redirects occur, connection reuse skips phases, streaming runs continuously, or tools allocate timings differently. Whenever a value is 0 or missing, inspect verbose logs and documentation for your exact version.

## 8. Hands-on `curl`: measuring all three phases on a live request

`example.com` is a domain reserved for documentation and can be used to observe a public GET. Measurements vary by network, OS, server, proxy, caching, and time; examples here **do not claim fixed benchmark numbers**.

### 8.1. Linux/macOS: printing cumulative milestones

```bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} http=%{http_version} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} pretransfer=%{time_pretransfer} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download} new_conn=%{num_connects}\n' \
  https://example.com/
```

To see proxy selection, DNS, TCP/TLS, ALPN, and request/response headers clearly:

```bash
curl -v -o /dev/null https://example.com/
```

If output resembles this hypothetical line:

```text
status=200 http=2 dns=0.012 connect=0.045 tls=0.081 pretransfer=0.085 ttfb=0.290 total=0.970 bytes=200000 new_conn=1
```

you can analyze in **seconds**:

- Connect duration after DNS: `0.045 − 0.012 = 0.033 s`.
- Connect → TLS completion: `0.081 − 0.045 = 0.036 s`.
- After pretransfer to TTFB: `0.290 − 0.085 = 0.205 s`.
- After first byte to transfer complete: `0.970 − 0.290 = 0.680 s`.
- Overall: **`time_total = 0.970 s`**.

This is only how to read **a typical transfer**. Never claim the server spent exactly `0.205 s` processing, since that window also covers upload/network/proxy. When the server responds early/streams or there are redirects/1xx, examine measurement details.

### 8.2. Windows PowerShell

Use `curl.exe` to avoid confusion with the `curl` alias in some PowerShell versions:

```powershell
curl.exe -sS -o NUL -w 'status=%{http_code} http=%{http_version} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} pretransfer=%{time_pretransfer} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download} new_conn=%{num_connects}\n' https://example.com/

curl.exe -v -o NUL https://example.com/
```

If `curl.exe` is unavailable or an older build lacks a variable, check `curl.exe --version`. Do not alter commands to print request bodies or tokens to the screen when working with real APIs.

### 8.3. Separating connect time from TTFB via connection reuse

Two separate `curl` calls in **two separate processes** have separate pools. To observe reuse, let **one process** fetch multiple URLs:

```bash
curl -v --http1.1 -o /dev/null \
  https://example.com/ \
  https://example.com/
```

Some curl builds print messages like `Re-using existing connection` or `Connection #... left intact`. If the server closes the connection, redirects, proxy policies interfere, or reuse is ineligible, the next call may still open a new connection.

With HTTP/2:

```bash
curl -v --http2 -o /dev/null \
  https://example.com/ \
  https://example.com/
```

`--http2` requires an HTTP/2-capable curl build and a compatible server; HTTPS may still pick HTTP/1.1 if h2 is not negotiated. Two sequential transfers on one connection demonstrate **reuse**, not **concurrent multiplexing**. Observing multiplexing requires concurrent requests/streams on a supporting client.

For HTTP/3, curl must include HTTP3 support and the server must support it; `--http3` may fall back depending on build/behavior. **Never interpret QUIC's `time_connect` as a TCP handshake.**

### 8.4. Checking redirect effects

```bash
# Do not auto-follow redirects
curl -sS -o /dev/null \
  -w 'status=%{http_code} total=%{time_total} redirects=%{num_redirects}\n' \
  http://example.com/

# Allow following redirects; inspect final URL and redirect count
curl -sS -L --max-redirs 5 -o /dev/null \
  -w 'status=%{http_code} final=%{url_effective} redirects=%{num_redirects} total=%{time_total}\n' \
  http://example.com/
```

If there is no redirect, the outputs won't differ. If there is, the second command measures **one operation spanning the redirect chain**; do not treat that total as only the final response's duration. Only use `-L` with state-changing methods once you understand redirect policies and credential handling.

### 8.5. Distinguishing HTTP status from transfer success

An HTTP `404`/`503` is still a valid HTTP-layer response and may exit with a different tool exit code than a TCP failure. Conversely, `200` may appear in headers while the body gets truncated; curl can report a **transfer error** and non-zero exit code. Always record **status, stderr, exit code, and byte count/end state**, not just `http_code`.

Before sharing `curl -v`, strip `Authorization`, `Cookie`, API keys, proxy credentials, and queries with personal data.

## 9. Java lab: separating “waiting for headers” and “waiting for full body” on localhost

To observe the difference without relying on the Internet, run a **demo HTTP server** on `127.0.0.1:8080`. Both endpoints return the **same 11 bytes** `hello world`, yet deliberately delay different phases:

- `/slow-headers`: sleeps ~900 ms **before sending response headers**.
- `/slow-body`: sends headers and the first five bytes early, then sleeps ~900 ms **before the remaining six bytes**.

This is an educational simulation, **not a production server benchmark**. Over loopback, DNS/TCP/TLS are negligible factors (the demo uses plain HTTP, no TLS).

### 9.1. Server using JDK `HttpServer`

Create `TimingLabServer.java` in your own practice folder:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;

public class TimingLabServer {
    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8080), 0);

        server.createContext("/slow-headers",
                exchange -> handle(exchange, true));
        server.createContext("/slow-body",
                exchange -> handle(exchange, false));

        server.setExecutor(Executors.newCachedThreadPool());
        server.start();
        System.out.println("Lab server: http://127.0.0.1:8080");
    }

    private static void handle(
            HttpExchange exchange, boolean delayHeaders) throws IOException {
        try {
            if (!"GET".equals(exchange.getRequestMethod())) {
                exchange.getResponseHeaders().set("Allow", "GET");
                exchange.sendResponseHeaders(405, -1);
                return;
            }

            if (delayHeaders) {
                sleepMillis(900);
            }

            byte[] first = "hello".getBytes(StandardCharsets.UTF_8);
            byte[] last = " world".getBytes(StandardCharsets.UTF_8);

            exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=utf-8");
            exchange.getResponseHeaders().set(
                    "Cache-Control", "no-store");
            exchange.sendResponseHeaders(200, first.length + last.length);

            try (OutputStream out = exchange.getResponseBody()) {
                out.write(first);
                out.flush();

                if (!delayHeaders) {
                    sleepMillis(900);
                }

                out.write(last);
            }
        } finally {
            exchange.close();
        }
    }

    private static void sleepMillis(long millis) {
        try {
            Thread.sleep(millis);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }
    }
}
```

**Points to note:**

- `first.length + last.length = 5 + 6 = 11 bytes`; `Content-Length` must match actual bytes sent. Use **byte array** length, not arbitrary code unit counts.
- `sendResponseHeaders` is delayed on `slow-headers`, so **TTFB increases**.
- `slow-body` calls `sendResponseHeaders` early, writes/flushes `hello`, then pauses before writing ` world`, stretching the **body transfer phase**.
- `flush()` requests pushing bytes through relevant buffers, though exact visibility depends on the HTTP server implementation, OS, and client.
- `HttpServer` in this demo is a simple HTTP/1.1 loopback server; no HTTPS, proxy, or HTTP/2/3.

Run with an appropriate JDK:

```bash
javac TimingLabServer.java
java TimingLabServer
```

Open another terminal to measure.

### 9.2. Measuring both endpoints with curl

**Linux/macOS:**

```bash
curl -sS -o /dev/null \
  -w 'endpoint=slow-headers ttfb=%{time_starttransfer} total=%{time_total}\n' \
  http://127.0.0.1:8080/slow-headers

curl -sS -o /dev/null \
  -w 'endpoint=slow-body ttfb=%{time_starttransfer} total=%{time_total}\n' \
  http://127.0.0.1:8080/slow-body
```

**Windows PowerShell:**

```powershell
curl.exe -sS -o NUL -w 'slow-headers ttfb=%{time_starttransfer} total=%{time_total}\n' http://127.0.0.1:8080/slow-headers

curl.exe -sS -o NUL -w 'slow-body ttfb=%{time_starttransfer} total=%{time_total}\n' http://127.0.0.1:8080/slow-body
```

**Qualitative** expectations (exact millisecond figures not guaranteed):

| Endpoint | TTFB | `total - TTFB` | Explanation |
| --- | --- | --- | --- |
| `/slow-headers` | High, ~900 ms wait before headers | Relatively smaller | Server delays starting the response |
| `/slow-body` | Relatively smaller | High, due to ~900 ms wait between body parts | Server sends headers early, yet body ends late |

Without the local server running, you get **connection refused** with no HTTP status: that is a transport error, not `404`. If port 8080 is taken, change the port in the server and test commands. When measuring, run multiple times and never generalize network or Java performance from a single sample.

## 10. Java HttpClient: when headers arrive vs. when the body is fully read

Since Java 11, `java.net.http.HttpClient` supports HTTP/1.1 and HTTP/2 depending on server/ALPN. Choosing the **`BodyHandler`** determines when `send()` returns to the caller.

| Body handler | Key milestone | Best suited for |
| --- | --- | --- |
| `BodyHandlers.ofString()` | `send()` usually completes only after the body is received and decoded as a String or an error occurs. | Small/medium JSON/text |
| `BodyHandlers.ofByteArray()` | `send()` reads the entire body into a byte array before completing. | Small/medium binary payloads |
| `BodyHandlers.ofFile(...)` | Writes data to a file per handler lifecycle without holding all bytes in RAM. | File downloads |
| `BodyHandlers.ofInputStream()` | Can return `HttpResponse<InputStream>` **as soon as headers arrive**, leaving caller to read the body. | Streaming, separating TTFB from body completion |
| `BodyHandlers.discarding()` | Consumes and discards the body per API; unlike abandoning an open InputStream. | Responses whose body isn't needed |

A common mistake is timing `client.send(...)` with `ofInputStream()` and reporting “download finished in 30 ms”. **30 ms may only be the time until response headers arrived**, while the body stream has not even been read yet.

### 10.1. Measuring header arrival, first body byte, and EOF

The following Java code calls local `/slow-headers` or `/slow-body` from the lab above. Save as `TimingLabClient.java`:

```java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class TimingLabClient {
    public static void main(String[] args) throws Exception {
        String endpoint = args.length > 0
                ? args[0]
                : "http://127.0.0.1:8080/slow-body";

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .version(HttpClient.Version.HTTP_1_1)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(endpoint))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        long start = System.nanoTime();

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());
        long headersAt = System.nanoTime();

        long firstBodyAt;
        long endAt;
        long bytesRead = 0;

        try (InputStream input = response.body()) {
            int first = input.read(); // May block until first body byte arrives
            firstBodyAt = System.nanoTime();
            if (first != -1) {
                bytesRead++;
            }

            byte[] buffer = new byte[8192];
            int n;
            while ((n = input.read(buffer)) != -1) {
                bytesRead += n;
            }
            endAt = System.nanoTime();
        }

        System.out.println("Status: " + response.statusCode());
        System.out.println("HTTP version: " + response.version());
        System.out.println("Body bytes: " + bytesRead);
        System.out.println("Headers ms: " + ms(start, headersAt));
        System.out.println("First body ms: " + ms(start, firstBodyAt));
        System.out.println("Read-complete ms: " + ms(start, endAt));
        System.out.println("After-first-body ms: " +
                ms(firstBodyAt, endAt));
    }

    private static long ms(long begin, long end) {
        return (end - begin) / 1_000_000;
    }
}
```

Run from another terminal while the lab server is running:

```bash
javac TimingLabClient.java
java TimingLabClient http://127.0.0.1:8080/slow-headers
java TimingLabClient http://127.0.0.1:8080/slow-body
```

**Interpretation:**

- `Headers ms` is time at the **Java HTTP client layer** until `send(..., ofInputStream())` returns with final response metadata. It approximates “response headers available”, **not exact raw network TTFB like packet-level tools**.
- `First body ms` shows when the read loop obtained the first content byte, distinct from the first response header byte. If a response semantically **has no body**, the first `read()` returns `-1`; that timestamp then marks EOF detection rather than an actual body byte.
- `Read-complete ms` includes the time the **application consumes the stream to EOF**, not just handshake/TTFB.
- `After-first-body ms` can be large on `/slow-body` because the server pauses between the two chunks.
- `System.nanoTime()` is suited for measuring **elapsed duration** within one process; do not use `System.currentTimeMillis()` since wall clocks can be adjusted.
- The client sends a local GET with no auth/TLS/proxy. With real servers, results also depend on network, pool/reuse, HTTP version, streaming, and backpressure.

**Regarding timeouts:** `connectTimeout` governs only a scope of connection setup per the Java API; on connection reuse it may not apply to the request. `HttpRequest.timeout` should not be assumed to cover every `InputStream` read loop after `HttpResponse` is returned under an application-wide overall deadline. For large/long-running body streams, add application-level read limits/cancellation/deadlines if needed.

### 10.2. Mis-measuring by using only `ofString()`

If using:

```java
long begin = System.nanoTime();
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
long elapsedMs = (System.nanoTime() - begin) / 1_000_000;
```

`elapsedMs` generally reflects the entire `send()` finishing with the **body received/decoded per handler**; it **does not isolate TTFB**. It works for measuring caller-observed latency, while separating response headers/body requires an appropriate handler, instrumentation, or tool.

### 10.3. Streaming responses and releasing resources

With `BodyHandlers.ofInputStream()`, always consume or close the body stream properly. Dropping the stream after reading only headers:

- May render an HTTP/1.1 connection ineligible for reuse because old response bytes remain.
- Under HTTP/2 may reset that stream per library behavior, yet connection/stream resources still require cleanup.
- Can hold pool slots, slowing subsequent requests even with zero new TCP connects.

**Response status `200` does not automatically prove `InputStream` reached the end.** Failing while reading to EOF must be reported as a transfer failure, never logged as success solely from the status.

## 11. Browser DevTools and server tracing: two complementary perspectives

### 11.1. Reading a browser waterfall

In a browser, open the **Network** tab, select a request, and inspect **Timing**. Common items include:

- **Queueing/Stalled:** waiting for scheduler or socket/stream capacity.
- **DNS lookup:** name resolution when needed.
- **Initial connection / Connecting:** establishing transport connection.
- **SSL/TLS:** setting up security when applicable.
- **Request sent:** time transmitting the request onto the network.
- **Waiting / TTFB:** waiting for response per browser definition.
- **Content Download:** downloading the response after initial receipt.

Labels, grouping, and calculation scopes **differ across browsers/versions**. For example, HTTP/2/3 multiplexing may omit separate TCP connect phases; cache hits or service workers can avoid hitting the origin; preloads and redirects add events.

**Questions to ask before concluding:**

1. Was the data served from **memory/disk cache or a service worker**?
2. Are you looking at one final URL or the **entire redirect chain**?
3. Which HTTP version was used? Was the connection reused?
4. Under which label and from which start mark does the browser compute TTFB?
5. Is Content Download proportional to transfer size and network speed?
6. Were there stream errors, HTTP statuses, or blocks from browser/security policies?

### 11.2. Browser Resource Timing and privacy

Browsers expose APIs such as **Performance Resource Timing** providing network milestones for resources. Names you may encounter:

```text
domainLookupStart / domainLookupEnd
connectStart / connectEnd
secureConnectionStart
requestStart
responseStart
responseEnd
```

These timestamps have specific semantics and restrictions; **if a resource comes from cross-origin** without proper timing access permission, the browser may hide/restrict details per security policy. To allow valid cross-origin timing exposure, systems can use the `Timing-Allow-Origin` response header per policy, without overexposing sensitive info.

`responseEnd` in Resource Timing is usually the browser-defined end mark, **not when JavaScript finished parsing/validating JSON**. If measuring UX after DOM rendering or image decoding, add application-layer instrumentation.

### 11.3. `Server-Timing` and distributed tracing

A server/gateway may expose an illustrative header:

```http
Server-Timing: db;dur=42, app;dur=78
```

This may mean the server recorded ~42 ms for `db` and ~78 ms for `app` per its instrumentation. It is **not an automatic mandatory metric** on all servers, nor cryptographic proof of true durations. `app`/`db` spans may **overlap**, so do not add `42 + 78` without knowing how they were measured.

Distributed tracing/logging across hops separates:

```text
Client:   DNS → TCP/TLS → request upload → TTFB → body complete
Edge:     ingress → cache lookup → upstream acquire → response forward
Gateway:  request queue → app call → upstream headers/body
App:      auth → controller → DB → serialize → first response write
```

Combining milestones from proper sources shows whether slowness sits in **network/connection**, **proxy/queuing**, **server computation**, or **body transmission**. Request IDs/trace IDs must respect trust boundaries and never embed tokens or personal data.

## 12. Diagnosing by metric patterns: where is the slowness?

Inspect the following **hypothetical** measurements from simple GETs without following redirects, with finite bodies and identical tooling. Units are **seconds**, and each column is a **cumulative milestone**.

| Scenario | DNS | Connect | TLS | Pretransfer | TTFB | Total | Primary clue |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **A. Slow connect** | 0.150 | 1.200 | 1.260 | 1.280 | 1.400 | 1.550 | Check transport/network/target/proxy. |
| **B. Long wait for first byte** | 0.010 | 0.045 | 0.085 | 0.090 | 3.250 | 3.400 | Request upload, proxy queue, server/downstream. |
| **C. Slow body download** | 0.010 | 0.045 | 0.080 | 0.085 | 0.150 | 7.000 | Size, throughput, streaming/backpressure. |
| **D. Connection reuse** | 0.000 | 0.000 | 0.000 | 0.005 | 0.250 | 0.310 | No new handshake; check request wait/processing. |

Assume measurements start at the same t0 and follow cumulative ordering. Zeros in scenario D merely reflect **no new phase recorded by the tool**, not physical zero-time network transmission.

### 12.1. Scenario A — Slow connect

`time_connect − time_namelookup = 1.200 − 0.150 = 1.050 s`. Over one second lies **after DNS and before the connection is ready**. Check:

- Addresses/routes and IPv4/IPv6 fallback.
- RTT/packet loss, firewalls, SYN retransmissions, or proxy endpoint.
- Server/listener capacity and NAT/middleboxes.
- Whether a connection pool can reuse connections.

Do not rush to optimize SQL queries just because total latency is high; the request had not even reached backend processing while the connection was still opening.

### 12.2. Scenario B — Long wait for first byte

`TTFB − Pretransfer = 3.250 − 0.090 = 3.160 s`. This span can contain request upload and the entire proxy/server path before the response. Check:

- What method/body is the client sending? Is there a large upload or `Expect: 100-continue`?
- Is the edge/gateway buffering the body, rate limiting, queuing, or retrying upstream?
- When did the handler start; how slow were DB queries/downstream calls?
- Did `1xx` Early Hints make the tool's first-byte milestone differ from final response?
- Did the response come from the origin or a cache/middleware?

**Never label 3.160 s as “database time”** without traces proving it.

### 12.3. Scenario C — Slow download

`Total − TTFB = 7.000 − 0.150 = 6.850 s`. TTFB is fast yet the body arrives slowly. Check:

- `Content-Length`, `Content-Encoding`, `size_download`, and decompressed size.
- Throughput, TCP/QUIC packet loss, and flow control.
- Is the server streaming a database/file in many chunks?
- Is the proxy/client reading slowly or buffering?
- Was there a truncated response, timeout, or parser error at the end of the body?

For large files, consider pagination, Range/resume, streaming, and caching per API contract; optimizing TTFB alone may barely improve when users receive the complete file.

### 12.4. Scenario D — No new connect, yet TTFB remains high

The client uses an already-open persistent HTTP/2/QUIC connection. Near-zero `time_connect` **does not make every request instant**: it can still wait for stream slots, upload, proxies, server processing, or network response. Separate **connection reuse** from **application/service latency**.

### 12.5. Status arrives quickly, yet transfer fails mid-way

Illustrative log:

```text
ttfb=0.120 s
status=200
content_length=1000000
received_bytes=400000
read_error=connection reset
```

**Good TTFB does not make a response complete.** The accurate state is “received headers + partial body”, not “GET succeeded in 120 ms”. If using `GET Range` to resume, check `206 Partial Content`, `Content-Range`, and validators like `ETag`/`If-Range` to stay on the same representation version.

## 13. Self-check questions

### Question 1. `time_connect=0.04` and `time_starttransfer=0.40`, so did the server spend exactly 0.36 seconds processing?

**No.** That difference also contains TLS if used, request prep/sending, network/proxy transit, and server queuing/processing. Use `time_pretransfer`, upload metrics, and server tracing to break it down.

### Question 2. Does total time equal `time_connect + time_starttransfer + time_total`?

**No.** They are **cumulative milestones** from transfer start per the tool. Total is already `time_total`; do not add earlier milestones on top of it.

### Question 3. A subsequent HTTP/2 request has no new TCP handshake, so must `time_connect` be 0 and TTFB also be 0?

**No.** Having no new connection skips the connect phase, though whether the tool prints 0 depends on how it measures. TTFB still includes the remaining request/response phases.

### Question 4. Does `TTFB=100 ms` and `total=5 s` prove the backend processed slowly?

**No.** The backend could have returned headers quickly while the body was large or streamed slowly. Measure content transfer, size, flow control, client read speed, and server write timeline.

### Question 5. With `204 No Content`, should the client wait for body bytes like a GET with `Content-Type`?

**No.** `204` has no HTTP message content. Attempting to read/parse a JSON body is semantically wrong; `HEAD`/`304` also have rules against sending response content.

### Question 6. `curl -L` followed three redirects; is `time_total` definitely only the final origin's processing time?

**No.** An operation with a redirect chain includes earlier exchanges and possibly extra DNS/connect/TLS. Inspect `num_redirects`, the final URL, and measure individual hops if needed.

### Question 7. Browser DevTools shows no DNS/connect; does that prove the network layer didn't run?

**No.** The request may have reused a connection, hit cache/service worker, or the browser omitted/grouped phases. Inspect cache/transport/connection metadata first.

### Question 8. `BodyHandlers.ofInputStream()` returned the response object; does that mean the Java client read the full body?

**No.** It can return once response headers arrive; the caller must still read to EOF or close/cancel the stream properly. Timing only `send()` misses body transfer time if the stream isn't read.

### Question 9. Server sends `103 Early Hints`, then waits 800 ms before sending `200`. Which TTFB is “right”?

**Depends on the measurement definition.** A tool watching early response bytes may record `103`; an HTTP-level metric may measure up to the final response. When reporting, state clearly whether you measured **first informational response** or **final headers**.

### Question 10. Client POSTs to create a payment, gets headers, then the body drops. Can it unconditionally retry POST since transfer failed?

**No.** The server may already have processed the payment. Retrying requires a server-supported idempotency mechanism or status lookup, along with a retry budget/deadline.

### Question 11. `Content-Length` is 2,000 while decompressed JSON is 8,000 bytes. Is the response definitely broken?

**No.** With `Content-Encoding: gzip`, wire byte count can be **2,000 compressed bytes**, while decompressed JSON is 8,000 bytes. Compare metadata at the matching data layer.

### Question 12. HTTP/3 has no TCP; should a `time_connect` metric be dismissed as invalid?

**No.** Tools may still report a connect milestone for their transport layer, but for QUIC interpret it per QUIC/UDP and tool implementation rather than calling it a TCP SYN handshake.

## 14. Checklist when analyzing API latency

Before blaming “slow server”, record the following factors:

1. **Start/end points:** are you measuring browser, client library, proxy upstream, server handler, or total app time?
2. **URL and method:** what is the origin; are there proxies, large request body uploads, redirects, or service workers?
3. **HTTP version:** HTTP/1.1, HTTP/2, or HTTP/3; new connection or reused?
4. **Connection breakdown:** DNS, TCP/QUIC, TLS/ALPN, pool wait; any timeouts or connection retries?
5. **TTFB:** defined at first byte or final headers? Any `100`/`103`? How much belongs to upload/proxy/server?
6. **Server timeline:** edge/gateway queue, handler, DB, downstream, header flush time, and body completion time?
7. **Response content:** `Content-Type`, `Content-Encoding`, `Content-Length`, `Transfer-Encoding`/stream end, status, and body size?
8. **Download complete vs. headers only:** did client read full body and finish decompressing/parsing; any truncated response/reset/exception?
9. **Caching/redirects:** cache hit/miss/revalidated and redirect hop count? Did some requests skip the origin?
10. **Timeout policies:** do connect, response-header, idle-read, and overall deadline differ? Did timeout happen at client or proxy?
11. **Retries and idempotency:** could a state-changing request have been processed by the server despite a client timeout?
12. **Comparability:** do two samples match on endpoint, body size, Accept/Encoding, cache state, HTTP version, network, and concurrency?

**Diagnostic conclusions should name the exact phase:** “Connect took ~1 second opening TCP to the proxy” is accurate and actionable compared to “API is slow”; “low TTFB yet body download took 6 seconds” is completely different from “backend took 6 seconds to return headers”.

## 15. Key takeaways

- **Connection time** reflects transport setup to the endpoint; the **TLS handshake** is a separate milestone on HTTPS/TCP, while HTTP/3 integrates TLS 1.3 inside QUIC.
- **TTFB measures when the response begins arriving at the client per the tool**, often including connection, request upload, proxy/network, and server processing; **it is not solely database or controller latency**.
- **Time to content completion** is when the body ends per framing; in HTTP/1.1 by byte length/chunked/EOF per rules, in HTTP/2 by `END_STREAM`, and in HTTP/3 by QUIC FIN.
- **Total time encompasses earlier milestones**, so never add `time_connect`, `time_starttransfer`, and `time_total` together.
- **Body handlers shape completion timing:** `ofInputStream()` can return when headers arrive while the caller still must read the stream. Status `200` does not guarantee a complete file.
- **Connection reuse, multiplexing, proxies, caching, and redirects** alter measurements. Cache hits can bypass the origin; new HTTP/2/3 requests may need no new handshakes.
- **Content size, gzip/br, streaming, and backpressure** dominate post-first-byte duration. An SSE stream may intentionally have no “end of body” while active.
- **Transport errors and HTTP statuses differ.** A client may get no HTTP status on timeout, or receive `200` with a truncated body. For POST, never retry blindly.
- **Measure the exact milestone, hop, and tool definition** before optimizing; use `curl`, Java instrumentation, DevTools, and distributed traces to locate the true slow phase.

Once you separate **connection setup time**, **time to first response**, and **time to finish receiving content**, you can explain whether a slow request comes from network setup, queuing/server processing, body transfer, or how the client consumes responses — instead of lumping every delay into a contextless “API response time” number.
