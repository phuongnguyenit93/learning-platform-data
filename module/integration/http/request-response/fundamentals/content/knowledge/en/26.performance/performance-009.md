# Comparing Small Payloads, Large Payloads, and Many Short Requests Across HTTP Versions

When choosing between HTTP/1.1, HTTP/2, or HTTP/3, the useful question is not merely "which version is faster?" but **faster for what kind of workload, over what connections, and on what network?** A 2 KiB JSON response, a 50 MiB file, and 50 API calls returning a few hundred bytes each put very different pressures on the wire. This lesson is part of the **Performance** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module, helping you understand the request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections, and apply that understanding to evaluate client–server performance.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish connection setup cost, network latency, processing time, header transmission, and body transmission.
2. Explain why HTTP/1.0, HTTP/1.1, HTTP/2, and HTTP/3 behave differently for **a single small payload**, **a single large payload**, and **many short requests**.
3. Identify head-of-line blocking (HOL), multiplexing, header compression, bandwidth limits, and the impact of packet loss.
4. Design fair measurements, interpret test results, and select optimizations suited to the scenario.

## 1. Asking the Right Performance Question

An HTTP request may go through these steps: DNS resolution → creating or reusing a connection → securing the connection (if HTTPS) → sending the request → server processing → transmitting the response → client receiving the full body. Steps may overlap or run concurrently when multiple requests share a connection.

Common metrics:

| Metric | Meaning | When It Matters Most |
| --- | --- | --- |
| **RTT** (round-trip time) | Time for a signal to reach the other side and return | New connections, small-body requests, distant networks |
| **TTFB** (time to first byte) | From measurement start to receiving the first response byte; depending on the tool, may include DNS, connect, and TLS | Small payloads and server processing latency |
| **Total completion time** | Until the full response body is received | Large payloads and many concurrent requests |
| **Throughput** | Useful bytes of data received per unit of time | Large payloads |
| **p50/p95** | Median and 95th percentile of measured times | Stability, especially on mobile or lossy networks |
| **Connection count / pending requests** | Utilization and queueing on client–server | Many short requests |

For quick reasoning, you can use an approximate model:

```text
Completion time ≈ required setup time
                + request/response wait time (depends on RTT)
                + server processing time
                + data size / effective throughput
                + queueing, retransmission, and protocol overhead
```

This is a **mental model**, not an exact additive formula for every request. Under concurrent load, transmission and processing steps can overlap; when the network is congested or lossy, effective throughput changes too.

### How Do Small Payloads, Large Payloads, and Many Short Requests Differ?

- **A single small payload:** e.g., `GET /api/profile` returning 2 KiB JSON. Body bytes are few, so RTT, handshakes, wait times, and server processing usually dominate.
- **A single large payload:** e.g., downloading a 50 MiB file. Body transfer time, bandwidth, congestion control, and packet loss usually matter far more than a few hundred bytes of headers.
- **Many short requests:** e.g., a web page needing 40 assets or 40 API responses of 1 KiB each. Total data is modest, yet how requests are **queued versus transmitted concurrently** becomes the decisive factor.

Do not lump "40 requests × 1 KiB" together as "one 40 KiB request": the total bytes are similar, but how HTTP organizes those requests over connections differs substantially.

## 2. Mechanisms of Each HTTP Version

| Version | Connections and Request Handling | Header Compression | Key Performance Limitation |
| --- | --- | --- | --- |
| **HTTP/1.0** | Typically opens a new TCP connection per request; `Keep-Alive` extensions exist | No HTTP-layer header compression | High connection overhead when repeating many requests |
| **HTTP/1.1** | TCP connections kept open by default; subsequent requests can follow on the same connection | No HTTP-layer header compression | In practice, usually one active response in order per connection; pipelining exists in the spec but is rarely used by clients/browsers |
| **HTTP/2** | Multiple concurrent HTTP **streams** over one TCP connection using binary frames | **HPACK** | TCP packet loss can stall progress for all streams on that connection (TCP-level HOL) |
| **HTTP/3** | Multiple HTTP streams over **QUIC over UDP**, each stream with independent byte ordering; QUIC integrates TLS 1.3 | **QPACK** | Packet loss in one stream does not force other streams to wait for the lost bytes, though streams still share bandwidth and congestion control |

**HTTP preserves common semantics** such as `GET`, `POST`, `200`, `404`, cache headers, and response content. HTTP/2 and HTTP/3 mainly change how messages are framed and transported. Switching protocol versions will not automatically fix an API slowed down by database queries, nor will it shrink response bodies by itself.

### HTTP/1.0 and HTTP/1.1: Reducing Connection Setup Cost

In typical HTTP/1.0, the client opens TCP, sends one request, receives one response, and closes. Repeating this many times forces the client to pay TCP handshake costs and, for HTTPS, TLS setup costs for every new connection. Some HTTP/1.0 systems use `Keep-Alive` extensions, so you should not claim every HTTP/1.0 connection always closes immediately.

HTTP/1.1 uses **persistent connections** by default. Multiple requests can run sequentially on an open connection; browsers may also open a pool of parallel connections to the same origin to reduce waiting. Even so, in typical HTTP/1.1 usage, responses on a single connection still proceed sequentially. **Pipelining** allows sending multiple requests before receiving responses, yet response ordering and compatibility issues make it rare in real-world browsers.

### HTTP/2: Multiplexing Over One TCP Connection

HTTP/2 splits requests and responses into frames tagged with different stream IDs. The client can send multiple requests before the first response finishes; the server can interleave frames from multiple responses. Thus a slow request does not necessarily block the server from sending frames for another request at the **HTTP layer**.

```text
HTTP/1.1: one connection (illustrating sequential usage)
time →       [request A → response A][request B → response B][request C → response C]

HTTP/2: one TCP connection, multiple HTTP streams
time →       [A1][B1][C1][A2][C2][B2][A3]...
             └── A ──┘     └── B ──┘     └── C ──┘
```

The remaining catch: **TCP delivers a single ordered byte stream**. When a TCP segment is lost, data arriving after the gap cannot yet be passed up to the HTTP layer, even if it belongs to another stream. This is **TCP head-of-line blocking**. HPACK reduces header bytes transmitted, especially when many requests repeat headers like cookies and field names.

### HTTP/3: Independent QUIC Streams at the Transport Layer

HTTP/3 retains concurrent streams, running on QUIC instead of TCP. QUIC implements its own loss detection, retransmission, and congestion control; missing bytes in one QUIC stream do not automatically block the remaining streams. QPACK is designed to compress headers safely alongside QUIC's multi-stream delivery.

QUIC integrates the TLS 1.3 security handshake into connection setup, commonly completing initial establishment in **1 RTT**. Under supported conditions, **resumed** connections can send early data via 0-RTT; this is not the default speed for first-time connections. 0-RTT data carries replay risks, so it is only appropriate for operations deemed safe by client/server policy.

HTTP/3 is often helpful with many concurrent streams on lossy networks, yet **it is not guaranteed to always be faster than HTTP/2**. A single file download can still slow down from packet loss within its own stream; streams still share link capacity, stream limits, CPU, and congestion control. If UDP/QUIC is blocked by intermediate networks or unsupported by the server, clients must fall back to another version.

> **Distinguishing two kinds of HOL:** HTTP/1.1 can wait behind an earlier response on **one connection**; HTTP/2 eliminates that HTTP-level queueing via multiplexing, yet still suffers HOL at the **TCP layer on packet loss**. HTTP/3 reduces HOL across **QUIC streams**; packet loss still slows down data belonging to that specific stream.

## 3. Comparing by Workload Type

### 3.1. A Single Small Response: Latency Usually Matters More Than Throughput

Suppose the client fetches `GET /api/profile` with a 2 KiB body.

- **New connection:** TCP/TLS or QUIC handshakes can be many times larger than transmitting 2 KiB. HTTP/1.0 opening a new connection per request is disadvantaged on repeated calls. HTTP/1.1 and HTTP/2 over HTTPS both require connection setup before sending application data; HTTP/3 may eliminate some round trips under favorable conditions.
- **Warm connection:** if HTTP/1.1, HTTP/2, and HTTP/3 all have ready connections, a single small request may show very little difference. Multiplexing brings little benefit when no other requests are competing.
- **Large headers relative to body:** HPACK/QPACK header compression can reduce bytes sent across many repeated requests, but does not necessarily improve a single isolated request significantly. Dynamic tables require connection state to pay off.

A 2 KiB request can still take 600 ms if the server spends 500 ms processing. Before changing protocols, separate server processing time, RTT, and connection time from TTFB.

### 3.2. A Single Large Response: Bandwidth and Packet Loss Usually Dominate

Suppose the client downloads a 50 MiB file over the same link. At an **ideal effective bandwidth of 40 Mb/s**, body transfer alone takes roughly:

```text
50 MiB × 8 / 40 Mb/s
≈ 10.5 seconds, excluding handshakes, headers, processing, and retransmissions.
```

Saving tens of milliseconds on a handshake is far less noticeable than shrinking file size, applying suitable content compression, caching, using a nearby CDN, or addressing bandwidth bottlenecks. HTTP/2 and HTTP/3 do not automatically split **one response** across multiple parallel HTTP streams; a single download remains bounded by path throughput.

Notable differences:

- HTTP/1.1 on a persistent connection can already stream one large body sequentially quite efficiently.
- HTTP/2 carries the body as frames on one TCP stream; when running alongside other requests, TCP-level HOL and resource scheduling can impact smaller responses.
- HTTP/3 can keep **other streams** progressing when a large download stream loses packets; the large download stream itself still waits for missing bytes in its own byte order.
- Depending on the environment, TCP or QUIC may achieve different throughput due to congestion control, CPU, OS/network support, and server tuning. Only benchmarking can decide a specific case.

**Note on compression:** HPACK/QPACK compress **headers**, not a 50 MiB body. `Content-Encoding: gzip` or `br` (where suitable for the content type) is a separate body-compression mechanism usable across HTTP versions. Already-compressed formats like JPEG/MP4 typically shrink little if recompressed.

### 3.3. Many Short Requests: Queueing and Multiplexing Usually Decide

Suppose a page fires **48 requests**, each returning a 1 KiB response, over a network with **70 ms RTT**. Solely to illustrate network round-trip waiting, assume responses are ready right after one RTT, with no bandwidth bottleneck, no packet loss, and ignoring handshakes:

- With HTTP/1.1, if the browser uses 6 connections and each connection handles one request at a time, 48 requests take roughly **8 rounds**. Round-trip waiting is roughly `8 × 70 = 560 ms`.
- With HTTP/2, if the server's concurrency limit allows 48 streams and the server keeps up, many requests can fit in **a single initial round** of exchange instead of sequencing across 8 rounds. HTTP/3 has a similar opportunity, plus potential resilience under packet loss.

These numbers are **not real-world predictions**: the server may take longer, browsers prioritize resources, TCP/QUIC have initial congestion window limits, HTTP/2 has `SETTINGS_MAX_CONCURRENT_STREAMS`, and streams share bandwidth. The point is to show *wait rounds* can outweigh *total byte count*.

An illustrative processing flow:

```mermaid
flowchart LR
    A[48 small requests] --> B{Version and connections}
    B --> C[HTTP/1.1: distributed across TCP connections]
    B --> D[HTTP/2: multiple streams over TCP]
    B --> E[HTTP/3: multiple streams over QUIC]
    C --> F[Queued per connection]
    D --> G[Interleaved frames, HOL on TCP packet loss]
    E --> H[Independent streams on packet loss]
```

In real web pages, browsers also use caching, coalesce or defer requests, and adjust priorities for images, CSS, and JavaScript. Comparisons must therefore document caching state and measure both batch completion speed and user-experience metrics like LCP where relevant.

### Qualitative Expectation Table

| Workload / Condition | HTTP/1.0 | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- | --- |
| **Single small payload, new connection** | Disadvantaged if opening connections repeatedly | TCP + TLS cost on HTTPS | TCP + TLS cost; multiplexing underutilized | Can improve setup depending on QUIC, resumption state, and path |
| **Single small payload, warm connection** | Depends on keep-alive support | Often competitive | Often good; headers may be smaller | Often good; not guaranteed to beat HTTP/2 |
| **Single large body** | Can achieve good throughput on one connection | Can achieve good throughput | Often comparable when link speed dominates | May be better or worse depending on QUIC, CPU, network |
| **Many short requests, stable network** | Heavy setup cost if closing repeatedly | Limited by connection count and queueing | Often advantageous via multiplexing and HPACK | Often advantageous via multiplexing and QPACK |
| **Many concurrent requests, with packet loss** | Depends on connection count and reopening | Each TCP connection can stall independently | Streams sharing TCP suffer TCP HOL | Often preserves progress across streams better |

Words like "often" and "may" reflect **expected behavior from protocol mechanics**, not an absolute ranking. Results depend on the same origin, server/CDN infrastructure, network, cold vs. warm connections, and client configuration.

## 4. Variables That Easily Skew Comparisons

### 4.1. Cold vs. Warm Connections

The first visit may include DNS, transport handshakes, TLS, HTTP version selection via ALPN, and HTTP/3 discovery (for example via `Alt-Svc`). Subsequent visits can reuse connections, DNS records, sessions, and header compression state. Measure **two separate groups**: cold connections and warm connections. Never compare a cold HTTP/1.1 run against a warm HTTP/3 run and credit the entire difference to the protocol version.

HTTP/3 supports 0-RTT on eligible resumed connections; 0-RTT is not guaranteed to be used, and replay safety must be evaluated for state-changing operations.

### 4.2. Packet Loss, RTT, and Congestion Windows

A fiber link near the server with 5 ms RTT and minimal loss differs vastly from a mobile network with 100 ms RTT and packet loss. Multiplexing saves more waiting rounds when RTT is high; the difference between TCP HOL and QUIC streams shows up more clearly with many streams under packet loss. For a huge file, congestion windows, flow limits, and bandwidth dominate.

### 4.3. Caching, Compression, Redirects, and Response Content

`200 OK` with a 50 MiB body differs from `304 Not Modified` with no body. `301/302/307/308` can add extra request round trips; `Content-Encoding`, `Accept-Encoding`, `Range`, and `206 Partial Content` change byte counts. Browser, reverse proxy, and CDN caches also alter TTFB. Verify **status code, Content-Length/actual received bytes, Content-Encoding, cache hit/miss, and redirect chain** before comparing numbers.

### 4.4. Connection Counts and Server-Side Limits

HTTP/2 and HTTP/3 allow many concurrent streams, which does not mean unlimited capacity. Max stream settings, flow control, CPU caps, thread pools, database pools, and resource prioritization can all make requests wait. HTTP/1.1 can open multiple TCP connections, so it does not automatically lose to an overloaded HTTP/2 connection.

### 4.5. The Actually Negotiated Version

Asking a tool for HTTP/2 or HTTP/3 does not guarantee the server will agree. Browsers typically choose the version based on TLS/ALPN, HTTP/3 support hints, network policies, and fallbacks. Always **verify the actual protocol used** rather than trusting configuration flags. In common web deployments, HTTP/2 typically runs over TLS; HTTP/3 uses QUIC with TLS 1.3. Do not confuse the labels `h2`, `h3`, and `http/1.1` in inspection tools.

## 5. Practical Measurement and Comparison

### Step 1: Create Three Controlled Workloads

On the same server/origin supporting the versions you want to test, prepare:

| Workload | Example Test Endpoint | Control |
| --- | --- | --- |
| Single small payload | `GET /bench/small` | Fixed JSON body ~2 KiB |
| Single large payload | `GET /bench/large` | Fixed file ~20–50 MiB; explicit compression state |
| Many short requests | `GET /bench/item/{id}` for 40–50 `id`s | Each response ~1 KiB; equivalent server work |

These URLs are **illustrative endpoints you implement yourself**, not live public endpoints. Ideally use the same host, certificate, routing, geographic location, and processing logic. If using a CDN, verify all versions hit the same serving point and cache state.

### Step 2: Check Protocol Version and Timing with curl

On Linux/macOS, replace the URL with your test endpoint:

```bash
curl -V  # inspect curl version and supported protocols

curl --http1.1 -sS -o /dev/null \
  -w 'protocol=%{http_version} ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://your-test-host.example/bench/small'

curl --http2 -sS -o /dev/null \
  -w 'protocol=%{http_version} ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://your-test-host.example/bench/small'

curl --http3-only -sS -o /dev/null \
  -w 'protocol=%{http_version} ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://your-test-host.example/bench/small'
```

On Windows PowerShell, invoke `curl.exe` and replace `/dev/null` with `NUL`. HTTP/2 and HTTP/3 support depends on the curl build; if `--http3-only` errors, check client, server, and UDP/QUIC reachability. `--http2` may negotiate down to HTTP/1.1 if the server lacks support; the `protocol` field reports the actual outcome. `time_starttransfer` and `time_total` are measured from the start of the transfer, so `time_starttransfer` must not be treated as server processing time alone.

Repeat with the large file; test both **new connections** and **connection reuse**, run multiple trials, and record p50/p95. Each fresh invocation of `curl` usually does not reuse the previous process's connection; to measure warm connections, use a tool or harness that keeps the client and connection pool alive across requests.

### Step 3: Observe 40–50 Short Requests in the Browser

Open Developer Tools → **Network**, enable the **Protocol** column, and inspect the Waterfall and **Timing**. Use the same origin and disable cache when isolating network transfer. You can run the following snippet in the Console on a page hosting the corresponding test endpoints:

```javascript
const urls = Array.from({ length: 40 }, (_, i) => `/bench/item/${i}`);
const started = performance.now();

await Promise.all(urls.map(async (url) => {
  const response = await fetch(url, { cache: 'no-store' });
  if (!response.ok) throw new Error(`${url}: HTTP ${response.status}`);
  await response.arrayBuffer(); // wait for the full body
}));

console.log(`Completed 40 requests: ${(performance.now() - started).toFixed(1)} ms`);
```

The total time above includes JavaScript execution and browser scheduling overhead; use it to complement the Waterfall, not replace per-request Timing inspection. `Promise.all` creates concurrency potential but does not force the browser to use HTTP/2 or HTTP/3. When testing multiple versions, configure the test server/endpoints accordingly and **verify Protocol on every request**.

### Step 4: Build a Controlled Measurement Table

Record at least these columns for each workload and protocol version:

| Recorded Column | Example / Meaning |
| --- | --- |
| `workload`, `protocol` | `40-small`, actual `h2` |
| `RTT`, `loss`, `bandwidth` | Network conditions or throttling profile |
| `cold/warm`, `connection count` | Connection state and observed count |
| `status`, `body bytes`, `encoding`, `cache` | Ensure responses are equivalent |
| `TTFB p50/p95` | Time-to-first-byte latency |
| `total p50/p95`, `throughput` | Completion latency and throughput |
| `server processing time` (if available) | Separate application bottleneck from network |

Run multiple iterations while holding conditions constant: same device, server, payload, background load, and cache state. Test at least two network profiles (low RTT/low loss and high RTT/lossy). Draw conclusions from the distribution rather than a single fastest run.

## 6. Example Results Analysis

Suppose you measure an e-commerce app and see the following (values are **illustrative only**, not standard benchmarks):

| Test | HTTP/1.1 | HTTP/2 | HTTP/3 | How to Read |
| --- | ---: | ---: | ---: | --- |
| 2 KiB JSON, warm connection, p50 | 85 ms | 82 ms | 84 ms | Small difference; check RTT and server work |
| 50 MiB file, warm connection | 11.2 s | 11.0 s | 11.3 s | Bandwidth dominates; no absolute winner |
| 48 × 1 KiB JSON, whole batch | 780 ms | 230 ms | 220 ms | Multiplexing cuts queueing substantially |
| 48 × 1 KiB JSON, lossy network, p95 | 1,400 ms | 1,000 ms | 650 ms | QUIC stream isolation can help on this network |

In this example, moving to HTTP/2 or HTTP/3 is worth testing for screens firing many requests. Still, if those 48 requests stem from an overly chatty API design, **sensible batching** or removing unnecessary requests can help even more. If large bodies are the issue, prioritize byte reduction, caching/CDN, and image/video optimization. If a single small request has high TTFB, check the server and network distance first.

## 7. Practical Selection Guidelines

1. **Many short requests to the same origin:** prioritize evaluating HTTP/2 or HTTP/3 to leverage multiplexing and header compression; re-measure on real user networks.
2. **Many streams on lossy networks:** try HTTP/3 since QUIC can reduce inter-stream packet-loss impact; also verify UDP/QUIC is unblocked and fallback works.
3. **One very large file:** focus on body size, link speed, caching, CDN, and streaming/range where applicable; compare actual throughput across transports.
4. **One small request or slow API server:** separate DNS, handshakes, RTT, server work, and response transfer; connection reuse often matters more than chasing the newest protocol version.
5. **Any comparison:** verify the actual protocol, keep payload/cache/network consistent, and examine p95 instead of just the best single result.

**Do not forget HTTP semantics:** proper caching via `Cache-Control`/`ETag`, clean redirects, suitable `Content-Encoding`, accurate status codes, and eliminating redundant requests complement protocol choice. HTTP/3 does not substitute for efficient request–response design.

## 8. Self-Check

**Question 1.** A client already has warm HTTP/1.1 and HTTP/2 connections and only needs to fetch one 500-byte JSON from a server that takes 400 ms to respond. Can we state HTTP/2 will be much faster?

*Suggested answer:* No. With only a single request and 400 ms spent in server processing, multiplexing has little effect. You must measure processing time, RTT, and headers separately before concluding.

**Question 2.** On a lossy network, 30 small responses sharing an HTTP/2 connection suddenly spike at p95; why might HTTP/3 help?

*Suggested answer:* HTTP/2 can suffer TCP HOL: a lost TCP segment stalls multiple HTTP streams. HTTP/3's QUIC maintains independent byte ordering per stream, so missing data in one stream does not automatically block others. Both still share bandwidth and common resources.

**Question 3.** Downloading a 100 MiB video is slow, yet switching HTTP/1.1 to HTTP/3 barely changes anything. What should be checked next?

*Suggested answer:* Link throughput, CDN placement, video size/encoding, caching, congestion/loss, client/server CPU, and progressive playback or HTTP Range support. Header compression and multiplexing make little difference for one single large body.

**Question 4.** Running `curl --http2` reports 300 ms total, while `curl --http3-only` reports 200 ms. Is that enough to prove HTTP/3 is 33% faster?

*Suggested answer:* Not yet. Check the actual protocol negotiated, cold vs. warm connections, DNS, cache, status/bytes, server/CDN, network variance, and sample count. Separate `curl` invocations also do not reproduce browser connection reuse.

---

**Takeaway:** For *small payloads*, look at RTT and connection cost; for *large payloads*, look at bytes and throughput; for *many short requests*, look at queueing, multiplexing, and packet loss. The right HTTP version is whichever performs best on **your actual measured workload and environment**.
