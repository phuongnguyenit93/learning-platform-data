# Waiting Time for Name Resolution, Connection, TLS Handshake, and Response

When a client calls `https://api.example.test/orders/42`, fast business processing on the server **does not guarantee** the user receives a result quickly. The client can be blocked before knowing the host's IP address, before opening a connection, before finishing the TLS handshake, or after sending the request while waiting for a response. These phases produce **different kinds of wait times**. Lumping them all under a single "Request timeout" message leads engineers to misdiagnose the problem and tune the wrong configuration.

This lesson belongs to the **Timeouts and Errors** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Its goal is to understand the HTTP request–response journey across URL, method, status, headers, body, protocol versions, and connections; measure **DNS**, **TCP/QUIC**, **TLS**, and **response** times; distinguish timeouts from immediate failures; apply appropriate limits; and handle retries, redirects, caching, and reused connections. Examples use Java HttpClient, JavaScript, and `curl`.

## 1. Before the Server Processes Anything, What Does the Client Wait For?

For an HTTPS request over HTTP/1.1 on TCP, a typical journey when **no reused connection exists** is:

```text
Application starts HTTP call
    │
    ├─ Wait for slot/connection pool (if applicable)
    ├─ DNS resolution: api.example.test → IP address
    ├─ TCP handshake: establish connection to address/port
    ├─ TLS handshake: authenticate server, negotiate channel protection
    ├─ Send HTTP request line/headers/body
    ├─ Wait for proxy/server processing and response headers
    ├─ Read response body
    └─ Decompress/decode/parse → application data
```

Not every request goes through all steps: DNS may be cached, TCP/TLS may be reused, HTTP/2 allows multiple streams on one connection, and HTTP/3 uses QUIC with integrated TLS 1.3 instead of a separate TCP-then-TLS sequence.

| Stage | Question to answer | What may appear on failure |
|---|---|---|
| **DNS lookup** | Was the hostname resolved to an address to connect to? | Name cannot be resolved, DNS too slow or failed |
| **Connect** | Was a transport connection established to the destination? | Connection refused, no route, connect timeout |
| **TLS handshake** | Was an encrypted channel established and server identity verified? | Untrusted certificate, hostname mismatch, handshake timeout |
| **Request send** | Did headers/body reach the receiver? | Upload stall, socket reset |
| **Response wait** | After sending, were response headers/first byte received? | Slow server/proxy/DB, response timeout |
| **Response body read** | Was enough of the body received to be usable? | Read idle timeout, truncated stream, very slow download |

**Key takeaway:** a `connect timeout` does not necessarily limit response wait time, and a `read timeout` does not necessarily limit DNS time. You must identify the **measurement scope of each timeout in the actual library**.

## 2. Stage Diagram and Possible Timeout Points

```mermaid
flowchart TD
    A["Start HTTP operation"] --> B{"Reused connection available?"}
    B -->|Yes| F["Send request on existing connection/stream"]
    B -->|No| C["DNS lookup (if needed)"]
    C --> D["TCP connect or QUIC establishment"]
    D --> E["TLS handshake / security establishment"]
    E --> F
    F --> G["Wait for response headers / first byte"]
    G --> H["Read full response body"]
    H --> I["Decode, parse, and complete operation"]
    C -.->|DNS error| X["Failure before HTTP response"]
    D -.->|connect error| X
    E -.->|TLS error| X
    G -.->|timeout| Y["May not have HTTP status yet"]
    H -.->|body truncated| Z["May have status but incomplete body"]
```

This diagram is **not an on-the-wire protocol specification**. With HTTP/3/QUIC, transport and TLS establishment can overlap; with HTTP/2, the client can open a new stream on an existing connection. In some HTTP clients, the request body is also streamed concurrently as the server begins processing, so "send request" and "wait for response" times may overlap.

### Distinguish Timestamps from Durations

In a measurement, we can record **timestamps from the start**:

```text
t0 = 0 ms        operation started
t1 = 40 ms       name resolution finished
t2 = 135 ms      TCP connection established
t3 = 245 ms      TLS handshake completed
t4 = 265 ms      request sent
t5 = 790 ms      first response byte/headers received
t6 = 990 ms      body download finished
t7 = 1030 ms     parse/validation finished
```

In this illustrative sequential model:

- DNS: `40 - 0 = 40 ms`.
- TCP: `135 - 40 = 95 ms`.
- TLS: `245 - 135 = 110 ms`.
- Send request: `265 - 245 = 20 ms`.
- Wait to first byte: `790 - 265 = 525 ms`.
- Read body: `990 - 790 = 200 ms`.
- Parse: `1030 - 990 = 40 ms`.
- **End-to-end: 1,030 ms**.

In real systems, measurement points depend on the tool and may **not completely separate** every stage. Do not sum multiple numbers that are already measured **cumulatively from the start**, and do not add server duration onto TTFB if TTFB already includes waiting on the server.

## 3. DNS Wait Time: From Hostname to IP Address

When the URL is `https://api.example.test/orders/42`, the client must know how to contact the host for `api.example.test`. Typically it uses DNS or a cache/pre-existing result to find an appropriate IP address.

### Steps That May Occur

1. The HTTP client checks the connection pool: if a usable connection already exists, a new lookup may not be needed.
2. The resolver checks caches in the browser, OS, runtime, or configured DNS layer.
3. On a cache miss, the resolver queries DNS (possibly through a stub resolver, recursive resolver, DoH/DoT, or another mechanism).
4. It may receive one or more IPv4/IPv6 addresses.
5. The client selects/attempts addresses and begins establishing a connection.

**DNS success only means an address exists**; it does not confirm the service is accepting connections, the TLS certificate is valid, or the endpoint returns schema-valid JSON.

### Common DNS Errors

| Symptom | Possible meaning | Distinguish from |
|---|---|---|
| Name does not exist (NXDOMAIN) | DNS confirms the queried name was not found | Server returning HTTP `404`; these are two different layers |
| Resolver fails to respond in time | DNS timeout | Connect timeout to a known IP |
| Temporary DNS error / SERVFAIL | Resolver/DNS system could not provide an answer | API returning `503` |
| Stale/wrong IP returned | Cache, TTL, configuration, or infra change | JSON parser error |
| IPv6 fails, IPv4 works | Routing/address selection | DNS "not working" at all |

Not every DNS lookup sends DNS packets onto the network. A **cache hit** can make the DNS phase near zero, and some tools only report DNS timing specifically for fresh requests.

### Is DNS Timeout Configured Separately?

It depends on the HTTP client: some libraries offer a dedicated lookup limit, while others only have a **connect timeout that covers setup work** in their implementation. In Java's `java.net.http.HttpClient`, the standard API has no separate setter named `dnsTimeout`. Therefore **you cannot assert** that setting `connectTimeout` alone cuts every DNS delay at that exact limit across all runtimes.

To bound total time, an **overall operation deadline** spanning DNS and all other phases is still required. With custom DNS resolvers, configure appropriate limits in the resolver library itself.

## 4. Connection: TCP Handshake, IP, and Port

Once an address is known, HTTP/1.1 and HTTP/2 typically run over TCP. The client must establish a connection to the target address and port, e.g., `443` for HTTPS.

TCP three-way handshake model:

```text
Client                       Server
  │ -------- SYN ----------> │
  │ <----- SYN + ACK ------- │
  │ -------- ACK ----------> │
  └──── TCP connection ──────┘
```

**TCP connect time** depends on RTT, port reachability, network conditions, and TCP-layer retry policies. In practice:

- **Connection refused:** an explicit refusal response is received, usually relatively quickly; unlike waiting until connect timeout expires.
- **Connection timed out:** unable to establish a connection before the deadline, e.g., due to dropped packets or an unresponsive host.
- **Network unreachable / no route:** routing or network error, which may be reported immediately.
- **Firewall/proxy:** may drop packets or block connections; error details depend on the blocking point.

A successful TCP connection **does not mean TLS will succeed**, much less that the API has received the request.

### IPv4/IPv6 and Happy Eyeballs

A hostname can have both `AAAA` (IPv6) and `A` (IPv4) records. Many clients apply a **Happy Eyeballs**-style strategy: racing or trying addresses/transports on a controlled staggered schedule to avoid stalling too long on a non-working address family.

This means:

- A single logical operation may involve **multiple connection attempts** before one is used.
- `time_connect` or connect logs may represent the winning attempt or the combined stage depending on the tool.
- Timeouts should apply to the **entire connect phase per client contract**, not unboundedly per IP and summed up.
- In multi-address setups, do not interpret `DNS success` as "only one IP was returned."

### HTTP/3 Uses QUIC

HTTP/3 uses **QUIC over UDP** and integrates TLS 1.3 into QUIC's security establishment; it does not perform a separate TCP three-way handshake like HTTP/1.1/2. Thus the "DNS → TCP → TLS → HTTP" flow is **most accurate for HTTPS over TCP**, not a mandatory sequence for every HTTP version.

When measuring latency for HTTP/3, use tools that understand QUIC and its metric semantics; do not assume a `TCP connect timeout` applies identically to a UDP/QUIC connection.

## 5. TLS Handshake: Connected Still Does Not Mean Safe from Failure

For HTTPS over TCP, after transport establishment, client and server negotiate TLS. A modern TLS session typically needs to:

- Negotiate a TLS version and compatible cipher suite.
- Verify the server's identity via certificate chain/hostname per client policy.
- Establish session keys to protect data.
- Negotiate the application protocol, typically via **ALPN** for HTTP/1.1 or HTTP/2 over TLS.

Not every TLS handshake takes the same number of network round trips. TLS 1.3, session resumption, and connection conditions alter latency; mTLS may require additional client-side authentication.

### Distinguish TLS Errors from TLS Timeouts

| Error | Example cause | Should you increase timeout? |
|---|---|---|
| **Handshake timeout** | Server/network fails to finish handshake in time | Only after investigating RTT, packet loss, resources, and server |
| **Certificate validation failed** | Untrusted CA, broken certificate chain | **No**; fix trust chain/certificate |
| **Hostname mismatch** | Certificate does not match the called hostname | **No**; fix URL/certificate/SNI config |
| **Certificate expired / not yet valid** | Certificate validity window or system clock | **No**; fix certificate/clock |
| **TLS protocol/cipher mismatch** | Client/server cannot agree | **No**; configure compatible, secure TLS |
| **Handshake alert from server** | Policy/mTLS/incompatible setup | Read TLS diagnostics, do not assume slowness |

**Do not disable TLS certificate checks** (such as `curl`'s `-k`/`--insecure` option) just to make a request "get past an error." Doing so can let the client talk to the wrong server and destroys HTTPS authentication guarantees.

### SNI, Hostname, and Proxies

When making an HTTPS connection, the client may send **SNI** so the server selects the certificate configuration for the hostname. When going through a forward proxy, the client may first establish a **CONNECT tunnel** before TLS to the origin. Therefore:

- There can be both **proxy connect time** and **origin TLS time**.
- If the proxy returns `407 Proxy Authentication Required`, that is an **HTTP response from the proxy**, not error JSON from the origin API.
- When TLS is terminated at a reverse proxy/load balancer, the separate hop from proxy to backend has its own timing and security.

**Successful TLS does not mean the API handled the request properly**: the server can still return `401`, `404`, `500`, or a body violating the contract.

## 6. Response: Waiting for Response Headers vs. Waiting for the Full Body

After the client starts sending the HTTP request, several milestones must be distinguished:

| Milestone | Meaning | Sufficient for the application? |
|---|---|---|
| Request headers sent | Server may know method/URL/headers | Request body may not be finished sending |
| Request body sent | Upload finished on client side | Does not prove server finished processing |
| Response status/headers received | HTTP status and metadata known | Usually does not include full body yet |
| First body byte received | Signal that content has started arriving | Complete JSON/file not yet available |
| Body read finished | Response bytes received per HTTP framing | May still need decompression/parsing/validation |
| Body processing finished | Usable result obtained | Completion point for many application operations |

**TTFB** (*time to first byte*) is typically defined by tools as the time until the first response bytes start arriving from the server; not all tools separate the first header byte from the first body byte in the same way.

A response with `200 OK` and `Content-Type: application/json` can deliver headers in 200 ms and then take 8 seconds to download the whole file/JSON. If the UI needs the full content, the useful duration is **through download and parse completion**, not just until status arrival.

### First-Byte Timeout, Response Timeout, Read Idle Timeout

- **Response/header timeout:** limits wait time for status/headers per library semantics.
- **First-byte timeout:** in some libraries, time waiting for the first response byte, though exact milestone definitions vary.
- **Read idle timeout:** limits intervals **with no data received** on the stream. If the server steadily trickles one byte before the limit expires, the body can still take a very long time without triggering an idle timeout.
- **Total request/operation deadline:** limits total time from the chosen start point to the chosen end point, even while the stream keeps making progress.

Never rely solely on `read idle timeout` to guarantee a file finishes downloading in 3 seconds; a continuously slow stream can exceed that target.

## 7. Example: Fast Connection, Slow Response

Suppose a client measures:

```text
DNS resolved:             25 ms
TCP connected:            85 ms
TLS handshake completed: 160 ms
Request uploaded:        180 ms
Response headers:       2,800 ms
Response body complete: 2,950 ms
JSON parsed:            2,970 ms
```

All milestones are measured from the start. **DNS + TCP + TLS** completed in 160 ms, while most of the time sits between **sending the request** and **receiving the response**. Possible causes include:

- The request is queuing at the gateway/server.
- The server is waiting on a connection pool/lock or DB query.
- A downstream service is slow or retrying.
- A proxy is performing extra processing before returning headers.
- The server has not finished reading the request body, or the client has not finished sending it if measured at the wrong milestone.

**Increasing `connect timeout` will not improve this case**, because the connection already succeeded. Investigate server-side traces, gateway queues, upstream calls, and response timing.

Conversely, if `DNS = 2.5 seconds` while TCP/TLS/server are all fast, optimizing the DB will not fix the root cause. Look at the resolver/cache, network path, and lookup wait settings.

## 8. Setting Per-Phase Limits While Keeping an Overall Deadline

An illustrative policy for a **logical GET operation** with a **3-second** budget:

| Phase | Example local limit | Note |
|---|---:|---|
| Pool acquisition | 200 ms | Not all clients expose a separate setter |
| DNS resolution | 400 ms | Only if resolver/client supports it |
| Connect + TLS | 700 ms | Some clients group the whole "connection phase" |
| Wait for response headers | 1,500 ms | Must account for previously elapsed time |
| Read idle | 500 ms between data bursts | **Not** a full-body completion limit |
| **Overall operation deadline** | **3,000 ms** | Measured across all phases, retries, redirects, and parsing |

Do not add the limits up as 200 + 400 + 700 + 1,500 + ... and treat the sum as the deadline: per-phase timeouts are only **maximum ceilings if a phase occurs**; some phases are skipped or overlap. A safer approach is to enforce a **shared deadline** as the upper bound.

### Decreasing Budget

```text
remaining = overallBudget - elapsedSinceStart
phaseTimeout = min(phaseCap, remaining - safetyMargin)
```

If remaining time is insufficient, do not start a new phase with a full timeout. For instance, if 2,600 ms of a 3,000 ms budget has elapsed after a redirect, **do not grant another 700 ms connect timeout plus 1,500 ms response timeout**.

Within a single process, use a **monotonic clock** to measure elapsed time: Java `System.nanoTime()` or JavaScript `performance.now()`. Avoid wall clocks for elapsed time because the system clock can be adjusted.

## 9. Connection Reuse Changes the Timeline

On a first GET call, the client may pay DNS/TCP/TLS costs. On a second GET call to the same origin, if the client has a suitable open connection:

```text
Request A (cold):
  DNS → TCP → TLS → GET → response

Request B (warm):
  reuse established connection → GET → response
```

Consequently, **cold request latency** and **warm request latency** can differ substantially, even when the server processes both identically.

Things to keep in mind:

- HTTP/1.1 supports persistent connections; many HTTP clients use connection pools.
- HTTP/2 commonly multiplexes multiple request/response streams over one connection.
- HTTP/3 also multiplexes streams over QUIC.
- Connection reuse is subject to idle timeouts, connection lifetimes, keepalives, server `GOAWAY`, or network changes.
- A connection believed to be alive may have been closed by the server/proxy. The client discovers the error when attempting to use it; whether retrying is safe depends on request semantics.
- The client may need fresh DNS/connect/TLS after a redirect to another origin or when the pool lacks a suitable connection.

**Near-zero metrics for DNS/TCP/TLS are not necessarily broken measurements**; they can be the result of caching/reuse. When measuring performance, distinguish cold starts, warm calls, proxies, and HTTP versions.

## 10. Comparing Timeouts with HTTP Statuses

This is a critical boundary: **a timeout before receiving a response does not automatically generate an HTTP status code**.

| Situation | Does client get an HTTP status from origin? | Typical signal |
|---|---|---|
| Host cannot be resolved via DNS | No | DNS exception / name resolution error |
| TCP connect fails | No | Connection refused, unreachable, or connect timeout |
| TLS handshake fails | No from origin | TLS/certificate exception |
| Client expires waiting for response | Possibly none yet | Local timeout exception/abort |
| Proxy expires waiting for upstream | Possibly response from proxy | `504 Gateway Timeout` |
| Server did not receive full request in time | Possibly response from server | `408 Request Timeout` |
| Server overloaded/temporarily unavailable | Possibly | `503 Service Unavailable` |
| Gateway receives invalid upstream response | Possibly | `502 Bad Gateway` |
| Response headers received, body truncated | Status exists, body incomplete | I/O stream/framing error |
| API succeeds | Yes | `2xx` per contract, if response reaches client |

### `408 Request Timeout`

`408` usually occurs because the **server did not receive a complete request** within the time it was prepared to wait; it is not a status that Java HttpClient synthesizes on a DNS or connect timeout.

### `504 Gateway Timeout`

`504` is a response from a gateway/proxy when it did not receive a timely response from upstream. This error **does not prove** the upstream application failed to complete side effects; for a POST, the request may have been processed while the response did not arrive in time.

### `503` and `502`

`503 Service Unavailable` typically indicates temporary unavailability, such as overload or maintenance, and is **not automatically synonymous with a timeout**. `502 Bad Gateway` means the gateway received an invalid response from upstream; it is not a generic label for every connect/TLS timeout.

Even a `2xx` HTTP status does not guarantee the body downloaded completely: the connection can drop after headers. Verify complete bytes/body before deserializing and using data.

## 11. Measuring in Practice with `curl`: DNS, Connect, TLS, and Response Milestones

`curl` provides a set of timing metrics well-suited to **isolating symptoms** before diving into server tracing. Example for an illustrative URL:

```bash
curl --silent --show-error \
  --connect-timeout 1.5 \
  --max-time 4 \
  --output /dev/null \
  --write-out 'dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s pretransfer=%{time_pretransfer}s first_byte=%{time_starttransfer}s total=%{time_total}s status=%{http_code}\n' \
  'https://api.example.test/orders/42'
```

The host `api.example.test` is not a real endpoint to call in this example; replace it with a server you are authorized to test. The `/dev/null` syntax fits Unix/Bash environments; on Windows use an appropriate output target (such as `NUL`).

### What Do These Metrics Mean?

| `curl --write-out` variable | Primarily measures |
|---|---|
| `time_namelookup` | From start until name resolution completes |
| `time_connect` | From start until transport connection establishment completes as curl measures it |
| `time_appconnect` | From start until TLS/SSH handshake or corresponding app-level connect completes; for HTTPS, typically used to observe TLS |
| `time_pretransfer` | From start until just before transfer begins per curl semantics |
| `time_starttransfer` | From start until the first response byte per curl semantics (often called TTFB) |
| `time_total` | Total duration of the transfer as curl measures it |
| `http_code` | HTTP response code if available; does not produce a valid status when DNS/TLS fails before a response |

**The `time_*` values are cumulative timestamps from the start**, not standalone phase durations to be summed together. For a typical fresh HTTPS connection without a proxy and with sequential phases:

```text
dnsDuration       ≈ time_namelookup
connectDuration   ≈ time_connect - time_namelookup
tlsDuration       ≈ time_appconnect - time_connect
pretransferGap    ≈ time_pretransfer - time_appconnect
waitToFirstByte   ≈ time_starttransfer - time_pretransfer
downloadDuration  ≈ time_total - time_starttransfer
```

These are only **approximations when the milestones match that configuration**. With proxies, DNS caching, HTTPS tunnels, QUIC, connection reuse, redirects, or HTTP/2 multiplexing, simple subtractions may not reflect separate physical phases.

### `--connect-timeout` vs. `--max-time`

```bash
curl --connect-timeout 1 --max-time 3 \
  'https://api.example.test/orders/42'
```

- `--connect-timeout 1` bounds the **connection phase** per curl semantics; for HTTPS this typically covers DNS, transport setup, and the necessary security handshake.
- `--max-time 3` bounds the duration of the **transfer**. It is broader than connect timeout and covers waiting for the response/downloading the body within the transfer.
- `curl` typically returns exit code **28** on timeout; that is a **tool error code**, **not HTTP status 28**.
- When using `--retry`, check the semantics of `--max-time` per attempt/transfer and `--retry-max-time`; do not assume multiple retries are guaranteed to stop in exactly 3 seconds total.

Simply raising `--connect-timeout` will not help a slow response if connect already succeeded. Conversely, if DNS/TLS takes longer than 1 second, `--connect-timeout 1` can abort the request before the server ever receives the HTTP request.

### Measuring First Byte vs. Full Body Download

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'TTFB=%{time_starttransfer}s TOTAL=%{time_total}s\n' \
  'https://api.example.test/export/large'
```

If TTFB is ~0.2 s while total is ~8 s, the slow part is likely **download/body streaming**. If TTFB is ~7.8 s and total is ~8 s, prioritize investigating **processing before sending the response** (gateway queue, upstream, DB), while still checking upload and transport.

### Speed/Idle Limits Differ from Total Timeout

`curl` supports low-speed options like `--speed-limit` and `--speed-time` to detect transfers that stay too slow over an interval, which is distinct from **`--max-time`**. A stream sending small amounts of data periodically can still drag on for a long time without a total deadline.

## 12. Observing HTTP/1.1, HTTP/2, and Proxies in Practice

Running two sequential calls can help compare behavior, though results must be interpreted carefully:

```bash
curl --http1.1 --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP1 total=%{time_total}s\n' \
  'https://api.example.test/orders/42'

curl --http2 --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP2 total=%{time_total}s\n' \
  'https://api.example.test/orders/42'
```

These two commands are **not a perfectly controlled experiment**: DNS caching, TLS resumption, server load shifts, and connection reuse differences can make the second run faster or slower. `--http2` also depends on the curl build, ALPN, and server capability; check the protocol **actually negotiated**, not just the flag requested.

To log protocol and connection details:

```bash
curl --verbose \
  'https://api.example.test/orders/42'
```

Verbose output may log hostnames, proxies, connections, certificates, ALPN, and response headers depending on version and configuration. Avoid putting traces containing `Authorization`, cookies, URL tokens, or personal data into public reports.

### HTTP/2 Can Reuse a Single Connection

An HTTP/2 client sending many concurrent requests over one connection may show no separate TLS handshake per request. This does not mean "TLS was not used": the connection was already secured beforehand.

### With a Proxy, Measure According to Topology

If using a forward proxy, a measurement may include:

```text
Client
  ├─ DNS/Connect to proxy (depending on config)
  ├─ CONNECT tunnel to origin
  ├─ TLS to origin over tunnel
  └─ HTTP request/response
```

Some proxies perform origin DNS resolution while other setups resolve on the client; measurements and error codes vary. With a reverse proxy/API gateway, the client may connect cleanly to the gateway while the gateway hits a DNS/connect/TLS timeout calling the backend. The user may then receive **`502` or `504`** from the gateway even though client-side connect was very fast.

## 13. Browsers: Using Network and Resource Timing

In Chrome/Edge/Firefox, **Developer Tools → Network** typically displays a waterfall containing intervals such as Queueing/Stalled, DNS, Initial connection, SSL, Request sent, Waiting (TTFB), and Content Download. Metric names and calculation rules vary across browsers and versions.

When investigating:

1. Identify the **actual URL**, method, final status, and whether redirects occurred.
2. Check if the request was **blocked/queued** before DNS.
3. Check whether a fresh **DNS lookup** and **connection** occurred; if not, caching/reuse may apply.
4. If TLS is slow/failing, inspect certificate, SNI, proxy, ALPN, handshake, and network.
5. Compare **Waiting/TTFB** against **Content Download** to separate server wait from body download.
6. Check response `Content-Type` before parsing JSON; if redirected to an HTML login page, a JSON parser error does not prove a network timeout.

### PerformanceResourceTiming

Browser JavaScript can query timing milestones (when the browser grants sufficient observation permissions):

```javascript
const url = "/api/orders/42";
const response = await fetch(url);
const body = await response.text();

const entries = performance.getEntriesByName(
  new URL(url, location.href).href,
  "resource"
);
const timing = entries.at(-1);

if (timing) {
  console.log({
    durationMs: timing.duration,
    dnsMs: timing.domainLookupEnd - timing.domainLookupStart,
    connectMs: timing.connectEnd - timing.connectStart,
    responseWaitMs: timing.responseStart - timing.requestStart,
    downloadMs: timing.responseEnd - timing.responseStart,
    nextHopProtocol: timing.nextHopProtocol
  });
}

console.log(response.status, body.length);
```

**These milestones are not always fully populated or interpretable as a fresh DNS/TCP/TLS cycle**:

- Connection reuse, caches, service workers, or preloading can cause some intervals to be 0 or omitted.
- For **cross-origin** resources, the browser may restrict detailed timing unless the server sends an appropriate `Timing-Allow-Origin`.
- Privacy policies, timer precision, and browser policies may coarsen or mask metrics.
- `body.length` counts UTF-16 code units of the JavaScript string, not bytes on the network.
- `responseStart - requestStart` is not solely server CPU time: it can include request transmission, network, proxy, queuing, and processing.

### The `Server-Timing` Header Aids Breakdown

A server may send:

```http
Server-Timing: app;dur=120, db;dur=45
```

This is optional telemetry **advertised by the server**, not DNS/TCP/TLS stages computed by the browser from the header. When accessible under policy, it helps break down server-side latency. Do not assume every server returns `Server-Timing`, and do not expose unnecessary sensitive internal details in public headers.

## 14. Java 11 HttpClient: Which Timeouts Actually Exist?

Java's `java.net.http.HttpClient` is a good example showing **the difference between a library's timeout APIs and every network phase**.

| Java API | Related scope | What not to assume |
|---|---|---|
| `HttpClient.Builder.connectTimeout(Duration)` | Timeout to establish a **new connection** per Java HttpClient semantics | Not a whole-request limit, does not apply identically to reused connections |
| `HttpRequest.Builder.timeout(Duration)` | Limits processing time of **one HTTP request** per API semantics | Not a shared deadline across multiple app-level retries/redirects |
| `HttpConnectTimeoutException` | Timeout during connection establishment | Not a universal DNS-specific exception |
| `HttpTimeoutException` | Request timeout per Java HttpClient | Does not guarantee the server cancelled side effects |
| `SSLHandshakeException` | TLS handshake failure | Not every handshake failure is a timeout |
| `IOException`/cause chain | Closed connection, DNS/network or stream error | Never force every IOException into HTTP `504` |

The standard Java 11 API **does not have separate public builder setters** for every phase: `dnsTimeout`, `tlsHandshakeTimeout`, `firstByteTimeout`, `readIdleTimeout`. Some phases are governed by the overall/connect timeout depending on the implementation, but applications **should not ascribe semantics the API does not declare**.

### Example GET Call with Connect and Request Limits

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import javax.net.ssl.SSLHandshakeException;

public class HttpTimeoutPhasesExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(800))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/orders/42"
            ))
            .header("Accept", "application/json")
            .timeout(Duration.ofSeconds(3))
            .GET()
            .build();

        try {
            HttpResponse<byte[]> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofByteArray()
            );

            System.out.println(
                "HTTP status = " + response.statusCode()
            );
            System.out.println(
                "Response bytes = " + response.body().length
            );
        } catch (HttpConnectTimeoutException e) {
            System.err.println(
                "Connection establishment timed out: " +
                e.getMessage()
            );
        } catch (HttpTimeoutException e) {
            System.err.println(
                "HTTP request timed out: " + e.getMessage()
            );
        } catch (SSLHandshakeException e) {
            System.err.println(
                "TLS handshake failed: " + e.getMessage()
            );
        } catch (IOException e) {
            System.err.println(
                "I/O/DNS/connection error: " + e.getMessage()
            );
        }
    }
}
```

This code uses Java 11+ and the illustrative endpoint `api.example.test`, not a live service. To test in your network, replace the URI with a valid host. `send` can also throw exceptions for network causes whose underlying class/cause should be logged safely.

**Important notes:**

- `HttpConnectTimeoutException` is a **subclass** of `HttpTimeoutException`, so place the specific `catch` first.
- `BodyHandlers.ofByteArray()` collects the body in memory and suits small responses; for large files use streaming and resource limits.
- `timeout(Duration.ofSeconds(3))` applies to **this request**, and does not automatically count time across an application-written retry loop.
- When using `BodyHandlers.ofInputStream()`, `send` may return while the input stream still needs to be read; an **external stream-reading deadline** still needs to be managed.
- `SSLHandshakeException` may reflect a certificate/trust/protocol mismatch; increasing wait time usually **cannot fix** these configuration errors.
- On a request reusing a connection, `connectTimeout` has no reason to execute as it would when opening a new connection.
- To know how long **DNS, TCP, TLS, and response** each took, additional client/network/proxy instrumentation is needed; `HttpClient` does not return that full breakdown out of the box.

### Preventing Late Results with an Overall Deadline

If an application performs operation A then B, each with 3 seconds, the total can exceed 3 seconds. Approach:

```java
import java.time.Duration;

long started = System.nanoTime();
long budgetNanos = Duration.ofSeconds(3).toNanos();

// Before each subsequent request:
long elapsed = System.nanoTime() - started;
long remaining = budgetNanos - elapsed;

if (remaining <= 0) {
    throw new IllegalStateException("Deadline exceeded");
}

Duration nextRequestTimeout = Duration.ofNanos(remaining);
// Set request.timeout(nextRequestTimeout) in the next attempt's builder.
```

This illustrates a **shared deadline**. For additional protection, each phase still needs local limits and margin; do not allow stream body reads, heavy parsing, backoff, or downstream work to overrun the overall budget.

## 15. TLS and DNS Errors Are Not HTTP Responses: Logging and Handling

Log the **failure kind** rather than collapsing everything into the string "HTTP 500". A useful log/metric structure:

```text
operation=loadOrder
url_path=/orders/{id}
attempt=1
http_version=HTTP_2
stage=tls_handshake
error_kind=certificate_validation_failed
elapsed_ms=182
http_status=none
request_id=...
```

Here `http_status=none` is an **illustrative logging system value**, not an actual HTTP header/status. If failure occurs before receiving a response, there may be **no status code** to record.

### Separate Timeouts, Fast Failures, and Business Errors

| Error | Diagnostic direction | Should you retry the identical request? |
|---|---|---|
| Transient DNS timeout | Resolver, network, DNS cache, lookup limits | Possible if budget remains and policy permits |
| NXDOMAIN due to wrong hostname | URL/DNS configuration | Usually no; fix hostname |
| Connection refused | Service/port/firewall or readiness | Bounded retry can help if transient |
| Connect timeout | IP/route/firewall/packet loss | Can try alternate address/controlled retry |
| Certificate hostname mismatch | URL/certificate/SNI | No; fix configuration |
| TLS handshake timeout | RTT/packet loss/proxy/TLS server | Possible after determining transience |
| HTTP `401`/`403` | Authentication/authorization | Do not retry blindly |
| HTTP `429` | Rate limit | Respect `Retry-After` and quota |
| HTTP `504` | Gateway did not get upstream in time | Consider idempotency/ambiguous outcome |
| HTTP `400` | Invalid input syntax | Do not auto-retry identical body |

**Never retry indefinitely** just because an error lacks an HTTP status. Retries can pile extra load onto a system right when it is saturated. Prefer **bounded attempts**, backoff with jitter, remaining deadlines, and idempotency policies.

### Do Not Log Secrets While Debugging

To diagnose timing, you usually only need log-safe hostname, route template, attempt, phase, elapsed time, response status, and filtered exception class/cause. Never log full query tokens, `Authorization`, cookies, sensitive response bodies, or private keys.

## 16. Retries and Redirects: The Connection Phase Can Occur Multiple Times

Example of a redirected request:

```http
GET /downloads/report-42 HTTP/1.1
Host: api.example.test
```

Server returns:

```http
HTTP/1.1 302 Found
Location: https://files.example.test/reports/42
```

The client may have to do:

```text
api.example.test:
    DNS → connect → TLS → GET → 302

files.example.test:
    DNS → connect → TLS → GET → 200 + download
```

If the two hosts do not share a suitable connection, DNS/connect/TLS **can repeat**. Thus total operation time is not merely "final server processing time." Retries can also trigger new connections, especially when the previous connection failed.

### Retries Must Stay Within the Overall Budget

Example:

```text
Total budget: 3000 ms
Attempt 1:
  DNS/TCP/TLS = 600 ms
  response wait timeout = 1400 ms
  elapsed = 2000 ms
Backoff: 300 ms
Remaining = 700 ms
Attempt 2:
  may use <=700 ms, minus final processing margin
```

Do not grant a fresh "500 ms DNS + 1 s connect + 2 s response" to the second attempt when only 700 ms remains before the total deadline.

### POST Timeout Can Leave an Uncertain Outcome

If `POST /payments` times out waiting for a response, the server may already have recorded the payment. Do not treat a local timeout as a business failure to resend immediately. You need a **server-supported idempotency key, status lookup, or reconciliation mechanism** per contract.

For `GET`/`HEAD` with idempotent semantics, retrying can make more sense on transient errors while budget remains. Still control rates, jitter, and statuses; **idempotence does not mean infinite retries are good**.

## 17. Gateway Timeouts/Errors Differ from Client-Side Errors

A multi-hop system can look like:

```text
Browser --HTTPS--> API Gateway --HTTPS--> Orders service --TCP--> DB
  │                  │                 │
  │                  ├─ DNS/backend connect timeout
  │                  ├─ TLS to upstream timeout
  │                  └─ upstream response timeout
  │
  └─ Only sees `502`/`504` response or error connecting to gateway
```

If the browser receives `504 Gateway Timeout`:

- DNS/connect/TLS from browser to gateway **may be completely healthy**.
- The gateway may have hit a DNS/connect/TLS timeout calling upstream.
- Or the gateway connected to upstream cleanly but waited too long for **response headers/body**.
- You cannot infer the exact failing phase from `504` alone. You need logs/tracing **at the gateway**.

### Deadlines Across Hops

If the browser has a 3-second deadline, the gateway receives the request after 400 ms and spends 200 ms on auth/routing, ~2,400 ms remains before subtracting margin. The gateway should not give Orders a 10-second timeout and keep work running after the caller has stopped waiting.

HTTP has no **mandatory universal deadline header** for all REST APIs. Internally, services can agree on a remaining-budget header such as `X-Request-Timeout-Ms: 2400`, but it must be **enforced in code/policy**, not merely forwarded as a header. Services must enforce local limits and never trust arbitrary durations sent by Internet clients.

### Cancellation Is Best Effort

When a client cancels a request, cancellation may propagate to the gateway, HTTP stream, server, and downstream depending on technology. There is **no guarantee** the server stopped the DB query or rolled back the transaction. When designing operations with side effects, maintain idempotency and outcome reconciliation capabilities.

## 18. Testing and Finding Root Causes by Phase

To distinguish errors, run controlled tests in a test environment:

| Test scenario | What to verify |
|---|---|
| Non-existent hostname | Classified as DNS error, not mapped to HTTP `404` |
| Slow DNS resolver | Lookup timeout/overall deadline and DNS phase logging |
| Refused TCP port | Fast connect failure vs. connect timeout |
| Dropped TCP packets | Configured connect timeout behavior |
| Wrong certificate hostname | TLS validation failure, no continuous retries |
| TLS endpoint stalls handshake | TLS/connection phase timeout |
| Server waits 2 seconds before headers | Response wait/TTFB metric increases |
| Server sends headers early then streams body slowly | Body read/idle/total timeout, not just header timeout |
| Gzipped JSON response | Body read/decompressed properly, decompressed byte limit enforced |
| Redirect to new host | DNS/TCP/TLS incurred again, sharing one deadline |
| Single retry after timeout | Backoff and second attempt use remaining budget |
| Proxy/gateway upstream timeout | Browser sees status `504` while client connect can be fast |

**Do not intentionally cause network loss, drop packets, or flood requests against production services** without authorization. Use dev/test environments, mock servers, test proxies, or controlled network emulation.

### Ordered Debugging Procedure

1. **Is there an actual HTTP response?** If not, inspect DNS/connect/TLS/timeout exceptions before analyzing status codes.
2. **Which stage is slowest?** Use `curl -w`/DevTools/traces to separate DNS, connect, TLS, TTFB, and body download.
3. **Is there a new connection?** Check connection reuse, pool wait, HTTP version, proxy, and redirects.
4. **Which hop is slow?** If a gateway exists, compare client timing against gateway/upstream timing.
5. **Is there a large request body?** Check upload time, `Expect: 100-continue`, flow control, and backpressure.
6. **Was the full response received?** An early `200` status does not guarantee a complete body.
7. **Which timeout actually fired?** Distinguish connect timeout, request timeout, read idle, gateway timeout, and overall deadline.
8. **Is a retry safe and within budget?** Base this on method, idempotency semantics, quota, `Retry-After`, and remaining budget.
9. **Fix the real cause:** DNS/resolver, network/firewall, certificate/proxy, server queue/DB, or response size — do not raise every timeout at once.

## 19. Common Mistakes

| Mistake | Why it is wrong | Right approach |
|---|---|---|
| Calling every network error "HTTP 504" | Many errors happen before any HTTP response | Log exception stage and presence/absence of status |
| Using connect timeout to limit TTFB | Connect already finished before waiting on response | Have an appropriate request/response deadline |
| Summing `time_namelookup + time_connect + time_total` | Cumulative metrics get double-counted | Use milestone differences in the right context |
| Assuming 0 ms DNS means broken DNS | Cache/reuse can skip lookup | Confirm connection reuse and caching |
| Assuming TLS failure means short wait | Certificate/hostname/cipher may be wrong | Inspect TLS failure cause |
| Disabling certificate verification to "fix timeout" | Breaks server authentication | Fix certificate, trust store, or URL |
| Resending POST after timeout without checking | Server may have committed | Idempotency/outcome lookup |
| Measuring only to response headers | Ignores body download and parse | Measure to application-usable result |
| Setting 3-second per-hop timeout on every service | Total can exceed user deadline | Propagate bounded remaining deadline |
| Granting a fresh full timeout after redirect/retry | Total time exceeds budget | One shared deadline |
| Increasing timeouts without measuring phases | Hides DNS/network/DB/queue errors | Use timing and tracing |
| Assuming HTTP/3 also has a TCP handshake | HTTP/3 runs over QUIC | Measure according to actual protocol |
| Equating `408` and `504` | Server awaiting request vs. gateway awaiting upstream | Read each status's semantics |
| Treating read idle timeout as total timeout | Stream can trickle small bytes indefinitely | Combine with an overall deadline |

## 20. Self-Check Exercises

**Question 1.** DNS lookup takes 2 seconds while TCP/TLS/server steps are fast. Will `read timeout=500ms` necessarily cut off the slow lookup?

**Answer:** No. Read timeout has its own semantics and does not cover DNS by default. Bound lookup/connect phases per library capabilities and enforce an **overall deadline**.

**Question 2.** Server returns `404 Not Found` — does that mean DNS failed to find the hostname?

**Answer:** No. `404` is an HTTP response from the server after HTTP communication was established; DNS errors happen earlier and usually have no HTTP status.

**Question 3.** TCP connects successfully, but HTTPS reports a certificate hostname mismatch. Will increasing connect timeout solve it?

**Answer:** No. This is a TLS identity verification error. Fix the hostname/certificate/SNI or valid trust configuration.

**Question 4.** `curl` reports `time_namelookup=0.04`, `time_connect=0.13`, `time_appconnect=0.25` seconds. Should you sum them to 0.42 seconds total?

**Answer:** No. These are cumulative timestamps. For a typical fresh HTTPS connection, estimated phases are DNS ~0.04s, TCP ~0.09s, TLS ~0.12s; TLS finished at ~0.25s.

**Question 5.** TTFB = 0.2 seconds, total response download time = 8 seconds. Which part needs investigation?

**Answer:** Primarily **response body reading/streaming**, bandwidth, flow control, body size, and network; do not assume 8 seconds of server processing.

**Question 6.** Client times out waiting for the response of `POST /orders`. Does this prove the server did not create the order?

**Answer:** No. The server may have committed while the response was lost. Use idempotency/status lookup before retrying side effects.

**Question 7.** Why doesn't `HttpClient.connectTimeout` help when an HTTP/2 connection is already reused?

**Answer:** There is no new connection establishment for that stream; a request/response timeout or shared deadline is needed to bound waiting for the result.

**Question 8.** Does HTTP/3 use a TCP handshake followed by an independent TLS handshake like HTTP/1.1?

**Answer:** No. HTTP/3 runs over QUIC/UDP with TLS 1.3 integrated into connection establishment.

**Question 9.** Browser receives `504`, yet DevTools shows very fast TCP/TLS. Is that a contradiction?

**Answer:** No. The browser can connect quickly to the **gateway**, while the gateway times out calling upstream.

**Question 10.** Client has a 3-second overall budget. After a redirect, 2.8 seconds have elapsed. May the client grant a 1-second connect timeout to the new host?

**Answer:** Not if it wants to keep the 3-second deadline. Only ~200 ms remains before margin; usually it should stop if budget is insufficient.

**Question 11.** Does a 1-second read idle timeout guarantee a download finishes within 1 second?

**Answer:** No. The server can send data regularly before each 1-second expiry so the download drags on very long. Add a deadline when business logic requires completion.

**Question 12.** Is `curl` exit code 28 an HTTP status code?

**Answer:** No. It is curl's timeout error code, which can occur before any HTTP response.

**Question 13.** Why can't `responseStart - requestStart` in the browser be used as exact DB query duration?

**Answer:** That interval also includes network, proxies, upload/queuing, and other processing. Server-side metrics/tracing are needed for DB query duration.

**Question 14.** Does TLS success mean the response is guaranteed to be schema-valid JSON?

**Answer:** No. TLS secures the channel; it does not guarantee status, media type, or business data. You still must check status, `Content-Type`, and parse/validate the body.

## Key Takeaways

- **DNS lookup** answers whether the hostname resolved; **connect** establishes transport; **TLS handshake** sets up the secure/authenticated channel; **response wait** waits for the HTTP reply. These are **distinct phases**.
- An error before an HTTP response usually has **no status code**. `408` and `504` are specific server/gateway responses, not generic labels for every timeout.
- `curl`, DevTools, and Java HttpClient measure/configure with **their own semantics**. Notably, curl's `time_*` milestones are **cumulative**, not directly additive.
- Connection reuse, HTTP/2 multiplexing, and HTTP/3 QUIC alter the timeline. DNS/TCP/TLS may not appear on every request.
- **Connect timeout**, **TLS/response timeout**, **read idle timeout**, and **overall deadline** do not replace one another. Share one deadline across retries, redirects, and multiple hops.
- Timing out or cancelling a request **does not prove the server did not process it**. Bound retries and account for idempotency.
- Debug at the right layer: **DNS/resolver → transport → TLS → gateway/server wait → body download/parse**, combining client timing with server tracing.

### References

- [RFC 9110 — HTTP Semantics: 408, 502, 503, 504, request/response](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html)
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 8305 — Happy Eyeballs Version 2](https://www.rfc-editor.org/rfc/rfc8305.html)
- [curl — Everything curl: timeouts](https://everything.curl.dev/usingcurl/timeouts.html)
- [curl — manpage: --connect-timeout, --max-time, and --write-out](https://curl.se/docs/manpage.html)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [Java SE 17 — HttpTimeoutException](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpTimeoutException.html)
- [MDN — PerformanceResourceTiming](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceResourceTiming)
- [MDN — Server-Timing header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Server-Timing)
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/)
