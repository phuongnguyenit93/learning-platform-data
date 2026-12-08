# HTTP/2 and Performance Verification by Scenario

## 1. The Question: Does Enabling HTTP/2 Automatically Make a Java App Faster?

Apache Tomcat serves as the servlet container for Java web applications. When tuning performance, operations teams frequently hear: "Enable HTTP/2 for faster page loads and fewer connections." That statement is **conditionally true**, yet it cannot be turned into a universal rule across all apps, clients, and topologies.

Consider two systems:

- **System A:** a web app serving dozens of small assets to browsers over high-RTT networks from a single origin with spare backend capacity.
- **System B:** an API executing a 1.5-second database query where each client sends requests sequentially and the database is already near saturation.

HTTP/2 can trim connection overhead and leverage multiplexing in System A. In System B, switching HTTP/1.1 to HTTP/2 **does not make the database execute SQL any faster**. Deployed without stream bounds, it can even push more concurrent work into the backend simultaneously and worsen tail latency.

This lesson in the **Performance** chapter builds a methodology for evaluating HTTP/2 on Tomcat:

1. Understand HTTP/2 mechanics and limits at the wire protocol layer.
2. Verify whether HTTP/2 actually reaches Tomcat or terminates at the reverse proxy.
3. Choose representative test scenarios: many small assets, parallel APIs, high-RTT networks, streaming, and heavy CPU/DB loads.
4. Design controlled HTTP/1.1 vs. HTTP/2 benchmarks without confounding caches, TLS, or client differences.
5. Monitor streams, connections, worker threads, flow control, errors, and recovery in production.

**Goal:** know when HTTP/2 is worth deploying, what to verify, and when bottlenecks lie outside the protocol.

## 2. How HTTP/1.1 and HTTP/2 Differ at the HTTP Transport Layer

HTTP/1.1 sends text-formatted requests/responses and usually needs multiple connections to run requests in parallel against one origin. HTTP/2 uses **binary framing** and multiple **logical streams** over one connection.

~~~text
HTTP/1.1 (illustrated without pipelining):
  TCP connection A -> request #1 -> response #1
  TCP connection B -> request #2 -> response #2
  TCP connection C -> request #3 -> response #3

HTTP/2:
  One TCP connection
      |
      +-- Stream 1: request #1 <-> response #1
      +-- Stream 3: request #2 <-> response #2
      +-- Stream 5: request #3 <-> response #3
~~~

Key HTTP/2 elements:

- **Connection:** one transport connection, typically TCP protected by TLS when serving browsers over `https://`.
- **Stream:** bidirectional sequence of frames carrying a request/response exchange or protocol flow.
- **Frame:** communication unit such as `HEADERS`, `DATA`, `SETTINGS`, `WINDOW_UPDATE`, `RST_STREAM`, `PING`, `GOAWAY`.
- **Multiplexing:** frames from multiple streams interleave over one connection without waiting for a prior full response before sending another.
- **Flow control:** caps how much `DATA` can be sent until the receiver grants additional receive window.

At the application layer, Servlets still receive `HttpServletRequest` and write `HttpServletResponse`, or use async APIs. Clients speaking HTTP/2 do not require rewriting Servlets to a new API.

## 3. HTTP/2 Is Not Just "Many Requests on One Socket"

HTTP/2 carries stream IDs and frame ordering, so distinguish **logical parallelism** from **actual CPU parallelism**.

~~~text
Client                          Tomcat
  |                                |
  |-- HEADERS stream 1 ----------> |
  |-- HEADERS stream 3 ----------> |
  |-- HEADERS stream 5 ----------> |
  |                                |
  | <--- DATA stream 3 ----------- |
  | <--- DATA stream 1 ----------- |
  | <--- DATA stream 5 ----------- |
  | <--- DATA stream 1 ----------- |
  |                                |
~~~

Stream 3's response can finish before Stream 1 even though Request 1 arrived first. That prevents a slow resource from blocking other resources at the **HTTP framing layer**.

However:

- Tomcat still enforces worker/Executor and Servlet execution limits.
- Concurrent streams needing JDBC connections still contend for the shared pool.
- Streams sharing one TCP connection suffer together when packets drop.
- A single connection can still stall under slow senders/receivers or flow control.
- Large response bodies still consume bandwidth, socket buffers, and heap.

Measure both **concurrent streams** and **TCP connections**, never using socket counts as a proxy for active request volume.

## 4. TLS, ALPN, and h2c: Know Which Protocol Was Negotiated

For browsers over HTTPS, HTTP/2 is typically negotiated via **ALPN** during the TLS handshake. ALPN lets client and server pick protocols such as `h2` or `http/1.1` when supported.

~~~text
Browser                TLS terminator
   | ClientHello + ALPN: h2, http/1.1 |
   | --------------------------------> |
   | <----- TLS negotiation selects h2 |
   |                                   |
   | ===== HTTP/2 frames over TLS ==== |
~~~

Terms to remember:

- `h2`: ALPN identifier for HTTP/2 over TLS.
- `h2c`: HTTP/2 over cleartext TCP, with setup mechanisms supported in certain stacks.
- `HTTP/1.1 Upgrade: h2c`: upgrading from HTTP/1.1 to cleartext HTTP/2 when both sides support it.
- **HTTP/2 over TLS** and **cleartext HTTP/2** have distinct security profiles; never expose an `h2c` port publicly on the Internet just to test speed.

Enabling Tomcat's HTTP/2 protocol handler alone **is not enough** if TLS/ALPN, the client, proxy, or JDK version fails to negotiate `h2`. Live traffic may silently fall back to HTTP/1.1 with zero HTTP/2 impact.

In modern environments, ALPN usually comes from the JDK TLS stack or native integrations supported by your Tomcat version. Verify **which protocol was actually negotiated on live connections** rather than trusting a line in `server.xml`.

## 5. Multi-Hop Proxies: HTTP/2 at the Edge Does Not Mean HTTP/2 at Tomcat

This is one of the most common reasons test results are misread:

~~~text
                  HTTP/2 (h2)           HTTP/1.1
Browser --------------------------------> Proxy --------------> Tomcat
                    TLS edge                 backend TCP
~~~

Browsers benefit from multiplexing between browser and proxy, while Tomcat receives only HTTP/1.1. That is a valid architecture: the proxy pools or splits connections, caches content, routes requests, and enforces upstream limits.

Alternative topologies:

~~~text
                  HTTP/2 (h2)        HTTP/2 (h2 over TLS)
Browser ----------------------------> Proxy --------------------> Tomcat
~~~

Or:

~~~text
Browser -------------- HTTP/2 TLS --------------> Tomcat
                         direct
~~~

Document **each hop**: protocol, TLS termination, ALPN, connection pooling, retries, keep-alive, timeouts, and concurrency limits.

If your goal is optimizing browser transfers, edge HTTP/2 may suffice. If you want fewer upstream connections or HTTP/2 stream multiplexing inside Tomcat, verify that your proxy supports and enables backend HTTP/2—many reverse proxies do not support it across all modes.

**Never assume Nginx, HAProxy, Apache HTTP Server, and cloud load balancers all speak HTTP/2 to upstream Tomcat by default.**

## 6. Observable Benefits

Scenarios where HTTP/2 can help:

| Scenario | Why it may improve |
|---|---|
| Pages loading 40+ small assets from one origin | Multiplexing cuts TCP connections and HTTP-level head-of-line stalls |
| High-RTT networks | Reuses an open connection instead of paying setup overhead repeatedly |
| Independent API calls fired nearly simultaneously | Runs multiple streams over one connection |
| Large repetitive headers | HPACK shrinks header bytes on the wire |
| Resource-limited clients capping sockets | One HTTP/2 connection handles many exchanges |
| Capable backend facing heavy TCP handshake churn | Connection reuse reduces setup overhead |

These are **possibilities**, not guaranteed speedups. On fast networks with single sequential requests, HTTP/2 framing and stream coordination may deliver no noticeable gain.

Browser gains might actually stem from TLS session resumption, caches/CDNs, content compression, or connection count changes; isolate those variables in benchmarks.

## 7. HPACK: Compresses Headers, Not Bodies

HTTP/2 uses **HPACK** to encode and compress HTTP header fields. Repeated headers across requests leverage a dynamic table and compact representation, cutting wire bytes.

Example repeated browser request:

~~~http
:method: GET
:scheme: https
:authority: shop.example.com
:path: /api/catalog
accept: application/json
user-agent: ExampleClient
cookie: session=REDACTED
~~~

Lines starting with `:` are HTTP/2 **pseudo-header fields**, not ordinary HTTP/1.1 header lines; they obey strict HTTP/2 ordering and encoding rules.

HPACK helps when requests carry repetitive headers, yet:

- It **does not compress JSON, image, video, or HTML bodies**. Body compression still requires content encodings like gzip/Brotli.
- HPACK uses CPU and memory for encode/decode plus dynamic table bounds.
- Oversized headers/cookies still create resource and security pressure.
- Sensitive headers must use non-indexed rules and side-channel assessment.

Never measure image download times and credit HPACK; quantify how much of total wire bytes headers actually represent.

## 8. Flow Control: Multiplexing Still Bounds Sending

HTTP/2 applies window-based flow control at both **stream level** and **connection level** for `DATA` frames. Receivers grant window updates as they consume bytes.

~~~text
Tomcat sends DATA frames
       |
       v
Per-stream window? ----- no --> wait for WINDOW_UPDATE
       |
      yes
       |
Connection window? ------ no --> wait for WINDOW_UPDATE
       |
      yes
       |
Transmit within window and peer capacity
~~~

A slow-reading client shrinks its stream window. Exhausting the connection window can stall other streams on the same connection too—making backpressure and response-streaming monitoring essential.

If Java code writes large responses synchronously to a slow client, workers or output buffers feel pressure. Servlet non-blocking I/O helps manage this without magically speeding up the network.

Verify HTTP/2 window sizes and concurrent stream settings against your Tomcat/stack version rather than raising them without bounds. Oversized windows expand memory/buffer exposure; undersized windows throttle throughput on high bandwidth-delay-product paths.

## 9. HTTP/2 Does Not Eliminate TCP Head-of-Line Blocking

HTTP/2 solves ordering stalls at **HTTP framing** across some HTTP/1.1 patterns, yet all streams still share one **TCP byte stream**.

~~~text
TCP packets:
  segment A -> arrives
  segment B -> LOST
  segment C -> arrives (cannot be delivered in order yet)
                 |
           wait for B retransmission
                 |
  multiple HTTP/2 streams may stall
~~~

When a TCP segment drops, TCP must recover byte order, delaying data for multiple HTTP/2 streams at once. This is **transport-level head-of-line blocking**.

Consequently, on high-packet-loss networks, one HTTP/2 connection carrying many streams can underperform multiple HTTP/1.1 connections for certain workloads. Outcomes depend on congestion control, packet loss, RTT, request counts, and response sizes.

HTTP/3 uses QUIC to multiplex at the transport layer differently, avoiding single-TCP-connection cross-stream stalls. **HTTP/3 is a different protocol, not a flag flipped inside Tomcat's HTTP/2 Connector.**

## 10. Prioritization and Server Push Are Not "Automatic Speedups"

HTTP/2 includes stream prioritization and originally specified server push, yet real-world benefits depend on clients, proxies, and product behavior.

- **Prioritization:** priority signaling has evolved across RFCs and implementations; never assume all browsers/proxies honor identical priority trees.
- **Server push:** once pitched for pushing assets early, most modern browsers and stacks restrict or ignore it; misguided pushes waste bandwidth on already-cached resources.
- **Preload, preconnect, `Cache-Control`:** remain effective at the app/frontend layer in specific cases without relying on server push.
- **Request scheduling:** evaluate on end-user timelines, not merely how many streams the backend processed.

Never build a performance strategy around server push without verifying **actual support across your browsers, CDNs, proxies, and Tomcat version**.

## 11. Enabling HTTP/2 in Tomcat: Configuration Structure

An HTTPS Tomcat Connector can declare `UpgradeProtocol` for HTTP/2. Illustrative structure:

~~~xml
<Service name="Catalina">
    <Connector port="8443"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               SSLEnabled="true">
        <UpgradeProtocol
            className="org.apache.coyote.http2.Http2Protocol" />
        <!-- Configure SSLHostConfig/Certificate separately per
             your instance's certificates and TLS policy. -->
    </Connector>
    <!-- Engine/Host configured separately in server.xml. -->
</Service>
~~~

**Never copy this fragment as a complete `server.xml`.** `SSLHostConfig`/Certificates, private key paths/permissions, port hardening, `Service`/`Engine`/`Host`, client auth (if needed), timeouts, and monitoring must all be configured completely.

Conceptual cleartext backend Connector example:

~~~xml
<Connector port="8080"
           address="127.0.0.1"
           protocol="org.apache.coyote.http11.Http11NioProtocol">
    <UpgradeProtocol
        className="org.apache.coyote.http2.Http2Protocol" />
</Connector>
~~~

This enables cleartext HTTP/2 upgrade/setup where supported by Tomcat/clients, **without turning port 8080 into HTTPS**. If the proxy runs on another host, binding `127.0.0.1` blocks remote proxy connections; pick backend bind addresses per topology and secure with firewalls/TLS.

Depending on setup, HTTP/2 also relies on ALPN, JDK/TLS stacks, and cipher negotiation. Verify via logs and live probes rather than assuming from XML.

## 12. Verifying Which Protocol Is Actually in Use

Against an authorized staging HTTPS server:

~~~bash
curl -V
curl -v --http2 https://staging.example.com/orders/health
curl -v --http1.1 https://staging.example.com/orders/health
~~~

- `curl -V` shows whether your curl/libcurl build supports HTTP/2; without it, `--http2` tests nothing.
- `curl -v` reveals TLS ALPN negotiation and chosen HTTP version.
- `--http2` requests/prefers HTTP/2 where supported, **not proof the server chose `h2`**; inspect the `HTTP/2`/ALPN lines in output.
- `--http1.1` provides the HTTP/1.1 baseline path.

Through a proxy, curl verifies only **client → proxy** spoke HTTP/2—not **proxy → Tomcat**.

`curl --http2-prior-knowledge` can test cleartext `h2c` when both client and server support prior knowledge inside a test network. Never treat `h2c` as a public replacement for TLS.

In Java clients or browsers, DevTools Network shows the protocol column (`h2`/`http1.1`), though watch out for cached responses or service workers skewing results.

## 13. Verifying the Protocol Directly in Servlet and Tomcat

Behind a proxy, recording the protocol Tomcat actually sees provides hard proof. Inside an internal test Servlet:

~~~java
package com.example.ops;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/internal/protocol")
public class ProtocolServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        response.setHeader("Cache-Control", "no-store");
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println(request.getProtocol());
    }
}
~~~

`getProtocol()` reflects the protocol Tomcat received—not necessarily what the browser spoke before the proxy. In matching setups, it prints values like `HTTP/2.0` or `HTTP/1.1`.

**Security:** Keep this endpoint strictly internal/lab-only rather than exposing backend protocol details to public clients. Alternatively, configure access logs with Tomcat's protocol token and analyze aggregated counts.

Do not inject headers like `X-Backend-Protocol` onto public API responses if security policies prohibit leaking infrastructure info. In production, use standardized protocol labels on protected metrics or logs.

## 14. Scenario-Based Hypothesis Table

Do not just ask "how much faster is HTTP/2?". State testable hypotheses:

| Scenario | Hypothesis | Deciding metrics |
|---|---|---|
| Page with 40 small assets on one origin | HTTP/2 cuts connection setup and resource stalls | Page load p75/p95, waterfalls, TLS connects |
| 8 parallel independent GET APIs | HTTP/2 sustains throughput with fewer sockets | Batch completion p95, connections, CPU |
| Single 2 KB JSON POST + 2s SQL | Protocol has minimal impact | End-to-end p95, DB query time |
| 100 MB response stream | Flow control, packet loss, and bandwidth dominate | Transfer time, memory, backpressure |
| Mobile 150 ms RTT, 1% packet loss | HTTP/2 may help or hurt via multiplexing vs. HoL | p95/p99, retransmits, success rate |
| Edge speaks `h2`, Tomcat speaks `h1` | Browser gains may not change server threads | Edge waterfalls and Tomcat metrics separately |
| 10,000 WebSocket connections | Enabling `h2` does not speed up WebSockets | Handshake support, FD/memory, reconnects |
| DB pool max 30 connections | Concurrent HTTP streams do not expand DB pool | Pool waits, SQL latency, error rate |

A sound hypothesis defines **output metrics, load conditions, measurement layer, and acceptance criteria**. If CPU jumps 20% while p95 improves 1% within noise, HTTP/2 may not pay off for that workload.

## 15. Fair Benchmarking: Apples to Apples

Comparing HTTP/1.1 and HTTP/2 fails easily if multiple variables shift at once. Hold constant:

1. **Artifact:** identical WAR, code, and dependencies.
2. **Tomcat/JDK:** identical binaries, JVM flags, and resource limits.
3. **Topology:** identical proxy/LB, network zone, TLS termination, and backend pools.
4. **Payloads:** identical URLs, status codes, body sizes, compression, and headers/cookies.
5. **Caching:** identical warm/cold states for CDN, browser, JVM/JIT, and DB buffers.
6. **Concurrency and offered load:** define clients/connections/streams explicitly rather than passing the same `-c` blindly.
7. **Network:** identical or controlled RTT, bandwidth, and packet loss.
8. **Measurement window:** warm-up, steady state, and cooldown; never compare a single request.
9. **Observation:** RPS, p50/p95/p99, errors, CPU, GC, connections, workers, queues, DB waits.
10. **Statistical confidence:** run multiple alternating iterations, recording variance and confidence intervals where valid.

The trickiest trap is **concurrency parity**. `-c 50` in HTTP/1.1 uses 50 sockets, whereas in HTTP/2 it can mean 50 connections × N streams—far higher in-flight load. Tune client settings to hold **target in-flight requests or arrival rate** equal before comparing resource costs.

Never compare "HTTP/2 pushed 1,000 req/s" against "HTTP/1.1 tested at 100 req/s"—that compares different loads, not protocols.

## 16. Warm-up, Measurement, and Observation Windows

Tomcat/JVM have JIT compilation, class loading, pool initialization, and multi-layer caches, so cold runs measure startup rather than protocol speed.

~~~text
Deploy and verify
      |
Warm-up:
  JIT, classloading, TLS session cache,
  JDBC pool, app and DB caches
      |
Steady-state measurement:
  throughput, p95/p99, errors, resource use
      |
Cool-down:
  inspect logs, GC, connections, leaks
      |
Repeat with the other protocol
~~~

For A/B benchmarks, alternate order repeatedly (e.g., h1 → h2 → h2 → h1) to reduce time-drift bias. In shared environments, log CPU contention, deployments, maintenance, and external DB load.

You can benchmark **cold-start experience** separately (first connect/first page load), never mixing it into steady-state metrics. Cold TLS handshakes, connection reuse, and caches heavily sway first-request latency.

Reporting one mean over a 10-second run cannot justify a production protocol change.

## 17. Using `h2load` for Concurrent Tests

`h2load` from nghttp2 generates HTTP/2 load with configurable connections and concurrent streams. Example against an **authorized staging target** within approved load budgets:

~~~bash
h2load -n 2000 -c 20 -m 10 \
  https://staging.example.com/orders/catalog
~~~

In versions supporting these flags:

- `-n 2000`: total target requests.
- `-c 20`: target concurrent connections.
- `-m 10`: max concurrent streams per HTTP/2 connection per client config.

Theoretical concurrency reaches 20 × 10 = 200, though actual concurrency depends on negotiated stream limits, response duration, client scheduling, and tool version.

For the HTTP/1.1 control, use the corresponding flags in your `h2load` version or an explicit HTTP/1.1 client; **never assume identical `-c`/`-m` flags yield equal concurrency across both protocols**.

Never run this against production without authorization, rate caps, monitoring, and stop conditions. Never "benchmark" endpoints creating real orders or sending emails.

## 18. Controlling Load Shape: Closed-Loop vs. Open-Loop

Load-generation modes can yield opposite conclusions:

**Closed-loop:** clients maintain fixed concurrency. When the server slows down, each virtual user waits longer before the next send, dropping arrival rate automatically and masking overload.

**Open-loop:** clients send on a scheduled arrival rate largely independent of response times. When the server slows down, queues build, exposing tail latency and overload more realistically.

~~~text
Closed-loop:
  send -> wait -> receive -> send next

Open-loop:
  send at t0
  send at t1
  send at t2
  even when earlier requests still running
~~~

Neither is universally superior. Match your real traffic model, and record total in-flight work, timeouts, retries, and safety caps.

A claim that "HTTP/2 is 50% faster" often happens merely because the HTTP/2 generator drove higher concurrency. Test both **fixed arrival rate** and **fixed concurrency**, analyzing saturation points.

## 19. Choosing Metrics at the Right System Boundaries

| Metric group | Examples | What it tells you |
|---|---|---|
| Client/browser | LCP, p75/p95 navigation timings, waterfalls | Whether users perceive a difference |
| Load generator | Achieved RPS, latency histograms, timeouts/connect errors | Whether the server met target load |
| Reverse proxy | Downstream/upstream connections, queues, 5xx, retries | Whether `h2` helped at edge vs. backend |
| Tomcat Connector | `requestCount`, `errorCount`, `processingTime`, threads | HTTP workload reaching Tomcat |
| HTTP/2 protocol | Active streams, limits, resets/`GOAWAY` if instrumented | Multiplexing/concurrency/flow control |
| JVM/OS | CPU, heap, GC, native memory, FDs, TCP retransmits | Resource overhead and network quality |
| Application | DB pool waits, SQL latency, downstream time | Non-protocol bottlenecks |

**Note:** not every Tomcat version exposes every HTTP/2 stream or flow-control metric via JMX. Never guess MBean names; use access logs, tracing, proxy metrics, and verified instrumentation.

Always label whether percentiles come from **client, proxy, or Servlet**. Servlet p95 excludes TCP/TLS setup and external queues.

## 20. Concurrency in HTTP/2 and Tomcat Limits

One HTTP/2 connection carries many streams, yet Tomcat must bound allowed streams and concurrent execution. HTTP/2 protocol handlers expose attributes such as `maxConcurrentStreams` and `maxConcurrentStreamExecution` with distinct roles.

Conceptually:

- **Concurrent streams allowed:** max concurrent streams a peer may open per connection.
- **Concurrent stream execution:** concurrent stream tasks Tomcat lets execute per connection handler model.
- **Executor capacity:** actual worker threads/concurrency available in Tomcat/Service.
- **JDBC/outbound pools:** concurrent downstream operations supported.

These are **not all the same number**:

~~~text
HTTP/2 connection: 100 streams offered
                  |
       Tomcat stream admission
                  |
        Stream execution limit
                  |
          Shared Executor
                  |
        JDBC pool / remote API
~~~

If 100 streams all need the database while the JDBC pool holds 20 connections, requests queue at the pool. Raising concurrent streams just grows queues and p99 without raising RPS.

Never copy an oversized `maxConcurrentStreams` from another benchmark as optimal tuning. Check exact attribute names, defaults, and semantics for **your Tomcat version**, alongside client and proxy caps.

## 21. Worker Threads and Stream Multiplexing Are Not 1:1

With Tomcat NIO, idle sockets do not hold worker threads continuously, while one HTTP/2 connection can dispatch many stream tasks. Therefore:

- One connection is not one worker.
- One HTTP/2 connection carries multiple concurrent HTTP requests.
- A busy worker may be waiting on the database rather than parsing binary frames.
- Async Servlets can hold requests open without occupying threads constantly.
- A shared Executor can serve both HTTP/1.1 and HTTP/2 across multiple Connectors.

Never compute utilization as `open_connections / maxThreads`. Measure **busy threads/effective max**, **active streams if exposed**, **in-flight requests**, **RPS**, **queues, and latency**.

If switching to HTTP/2 lowers socket counts while raising busy workers, multiplexing pushed more concurrent requests into the backend—boosting throughput if downstreams have headroom, or triggering overload if dependencies are near their ceiling.

## 22. Slow Clients, Flow Control, and Memory

Slow-reading clients force Tomcat or proxies to hold data in output buffers. In HTTP/2, stream and connection windows govern `DATA` transmission.

Risks:

- Multiple concurrent large response streams consume buffers.
- One slow-reading client holds connection/stream resources longer.
- Oversized windows increase memory exposure; undersized windows cap throughput on long-haul links.
- A stalled connection can slow multiple streams sharing it.
- Unbounded synchronous writes hold workers long.

Mitigations:

1. Cap request/response sizes where API contracts allow.
2. Apply proper timeouts and backpressure.
3. For streaming, evaluate Servlet async/non-blocking with bounded queues.
4. Monitor outbound buffers/native memory, GC, socket write delays, and client receive times.
5. Safely test on low-bandwidth paths with intentionally slow-reading clients.

Never raise window settings solely for one low-bandwidth test without checking packet loss, TCP congestion, and memory footprints first.

## 23. High-RTT and Packet-Loss Links

A test matrix can hold payloads and concurrency constant while varying network conditions cleanly:

| Condition | Question |
|---|---|
| Low RTT, ~0% loss | Is HTTP/2 framing overhead noticeable? |
| 100–200 ms RTT, ~0% loss | How much does multiplexing help many small requests? |
| High RTT, 0.5–1% loss | Do shared-TCP stalls hurt p99? |
| Low bandwidth | Does header compression or body size dominate? |
| Mobile jitter | How do reconnects and timeouts behave? |

RTT/loss figures are simulation examples only, not SLA standards. Shape traffic only in **authorized lab networks**, never altering `qdisc` on shared production nodes.

Under high packet loss, losing one segment on an HTTP/2 TCP connection stalls multiple streams; multi-connection HTTP/1.1 can sometimes outperform it. Inspect retransmission counters, per-stream latency, CPU, and error rates rather than average throughput alone.

## 24. Compare TLS and Connection Reuse Fairly

HTTP/2 normally runs over HTTPS; comparing plaintext HTTP/1.1 against TLS HTTP/2 attributes encryption cost to HTTP/2.

Keep fixed:

- Same TLS version, certificates, cipher policies, and endpoint.
- Same session resumption and warm/cold handshake conditions.
- Same request count and payload sizes.
- Same TLS termination point (edge proxy or Tomcat).
- Same CPU budget and network path.

Comparing **h1 over TLS** vs. **h2 over TLS** on the same endpoint isolates protocol behavior better. Connection counts will naturally differ by design; measure bytes/handshakes/CPU rather than artificially forcing equal socket counts if connection overhead is what you are testing.

HTTP/2 never replaces TLS hardening. If using cleartext `h2c` internally, enforce network segmentation and trust boundaries; saving a couple milliseconds never justifies weakening encryption.

## 25. Caching, CDNs, and Payloads Can Dwarf Protocol Gains

Browser caches and CDNs keep requests from reaching Tomcat altogether. In those cases, enabling HTTP/2 on the backend Connector yields zero gain for edge-served assets.

Similarly:

- A 2 MB response is dominated by bandwidth and compression.
- An API running 10 DB queries is dominated by SQL/query plans.
- A JavaScript-heavy page is dominated by main-thread execution.
- Small static files gain mostly from `Cache-Control`/preload.
- Distributed users are often dominated by distance to CDN POPs rather than backend protocol.

Record cache hit ratios, payload sizes, content encodings, wire bytes, and whether requests hit the app. Never credit an HTTP/2 Connector change when a CDN cache hit rise actually drove the improvement.

Effective optimization targets the **largest time consumer first**, not whichever protocol sounds newest.

## 26. Probing with Java `HttpClient`

Java 11+ `java.net.http.HttpClient` supports preferring HTTP/2. An internal probe can log the protocol used on the **hop from Java client to target endpoint**:

~~~java
package com.example.lab;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ProtocolProbe {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2)
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://staging.example.com/orders/health"))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println("status=" + response.statusCode());
        System.out.println("protocol=" + response.version());
    }
}
~~~

Notes:

- `HttpClient.Version.HTTP_2` is a **preference**; the client falls back to HTTP/1.1 if negotiation requires.
- Inspect `response.version()` to confirm the actual protocol.
- Through a reverse proxy, this prints the client–proxy protocol.
- Keep default truststore TLS verification enabled; **never disable certificate validation** for testing convenience.
- Record timeouts, exceptions, and HTTP statuses; HTTP 200 alone never proves HTTP/2.

A single request proves nothing about multiplexing. Benchmarking requires a client driving concurrent streams on a shared HTTP/2 connection with well-defined metrics.

## 27. Browser Tests Must Measure Real User Experience

Web apps have different goals than isolated API benchmarks. Measure:

- **Page navigation:** FCP, LCP, INP, and p75/p95 per organizational measurement policy.
- **Resource waterfalls:** asset count, sizes, cache hits, protocols, and load ordering.
- **Connection setup:** DNS, TCP, TLS, reuse, and ALPN negotiation.
- **JavaScript execution:** parse/execute durations and main-thread long tasks.
- **API UX:** time until users see meaningful content, not just one request's TTFB.
- **Devices/networks:** powerful laptops vs. low-end smartphones, good Wi-Fi vs. high-RTT mobile.

A page whose network waterfall speeds up under HTTP/2 while JavaScript blocks the main thread for 5 seconds barely feels faster to users. Likewise, improvements might come from minification, code splitting, or warm caches on a second try.

Never compare warm-cache DevTools runs on `h2` against cold-cache runs on `h1`. Use repeatable scenarios with identical cookies/auth and cache state, explicitly distinguishing cold vs. warm navigation.

## 28. HTTP/2 Stream Resets, Errors, and Application Impact

One stream can terminate via `RST_STREAM` while sibling streams continue; a connection-level error tears down all active streams on that connection.

Distinguish these signals:

| Event | Primary scope | Possible impact |
|---|---|---|
| `RST_STREAM` | One specific stream | That request/response fails to complete |
| `GOAWAY` | Connection and new stream creation | Stops accepting new streams on a draining connection |
| TCP reset / TLS failure | Entire connection | All active streams fail together |
| `SETTINGS` concurrency limit | Connection/peer | Allowed concurrent stream cap changes |
| Flow-control blocking | Stream and/or connection | `DATA` frame delivery stalls |
| `PING` timeout/idle behavior | Connection | Reveals peer liveness/reachability problems |

HTTP/2 error codes such as `REFUSED_STREAM`, `CANCEL`, `PROTOCOL_ERROR`, or `ENHANCE_YOUR_CALM` carry distinct meanings. Never collapse them all into "Servlet threw HTTP 500"; streams can reset before an HTTP response ever begins.

Looking solely at Tomcat `requestCount`/`errorCount` misses proxy, TLS, and framing failures. During error spikes, correlate client logs, proxy HTTP/2 metrics, Tomcat Catalina logs, and network counters.

Never leave detailed HTTP/2 frame-payload logging enabled indefinitely in production: headers, cookies, and bodies carry sensitive data.

## 29. `GOAWAY` and Graceful Draining During Redeploys

HTTP/2 defines `GOAWAY` so a peer announces it will stop accepting new streams, letting clients open fresh connections. That makes draining cleaner, yet **does not make in-flight requests immutable or automatically migrate them to another node**.

~~~text
Client                   Proxy/Tomcat
  |                           |
  |-- stream 1 --------------> |
  |-- stream 3 --------------> |
  | <--- GOAWAY ------------- |
  |     no new streams here    |
  |                           |
  |-- use new connection ----> |  (other backend if needed)
  |                           |
  |  in-flight streams drain   |
  |                           |
  |       connection closes    |
~~~

`GOAWAY` reports the highest stream ID the sender may have processed. That identifies streams guaranteed not to have been processed, yet **never guarantees whether in-flight requests completed or are safe to replay blindly**.

During rolling deployments:

1. Mark the backend draining in the orchestrator/LB.
2. Stop routing new traffic/streams at the routing layer.
3. Let in-flight requests finish within a bounded deadline.
4. Close HTTP/2 connections per proxy/container capabilities.
5. Let clients reconnect and retry strictly within idempotency contracts.
6. Stop Tomcat only after drain completes or the finite budget expires.

Do not assume tweaking `connectionTimeout` automatically emits clean graceful `GOAWAY` for every client. Verify exact shutdown behavior on your Tomcat and proxy versions.

## 30. Retries: A Failed Stream Does Not Mean Unexecuted Work

Suppose a client sends:

~~~http
POST /orders HTTP/2
content-type: application/json

{"productId":"p42","quantity":1}
~~~

If the connection resets before a response arrives, the server may have created and committed the order, or may not have. **Clients cannot infer business outcome from a closed transport.**

For safe retries:

- GETs and idempotent operations may retry within policy and timeouts.
- Side-effecting POSTs need idempotency keys, transaction/unique constraints, or business-state lookups before replaying.
- Audit proxy/LB retry rules, since proxies can retry independently of client SDKs.
- Never retry infinitely; enforce backoff, jitter, and deadlines.
- Monitor duplicate transactions and upstream timeouts.

HTTP/2 multiplexing means one dead TCP connection hits many streams simultaneously. If clients retry every stream immediately, they create a retry storm overwhelming healthy backends.

A protocol change succeeds only if post-failure business correctness remains intact—not merely because normal-path p95 improved.

## 31. Large Uploads/Downloads Behave Differently from Small Requests

A 500 MB upload or large report download behaves completely differently from a 2 KB JSON API. Under HTTP/2:

- `DATA` frames contend with HTTP/2 flow control and TCP congestion control.
- Multiple large streams compete for bandwidth on one connection.
- Slow-reading clients/servers exert backpressure and hold buffers.
- Proxies may buffer bodies or enforce separate timeouts.
- Resetting a stream never automatically rolls back already-committed application work.

Measure:

| Quantity | Why |
|---|---|
| Actual goodput (bytes/s to client) | Evaluates useful data delivery |
| Full-transfer completion p95/p99 | TTFB is insufficient |
| Memory/native buffers/GC | Concurrent streams multiply buffers |
| Timeouts and stream resets | Verifies reliability under load |
| Packet loss/retransmissions | Separates network from app issues |
| Servlet/file I/O/DB time | Isolates non-HTTP bottlenecks |

If resumable transfers are required, implement offset resumption at the application/upload protocol layer; HTTP/2 itself does not resume at byte offsets after a dropped connection.

## 32. WebSocket, SSE, Long Polling, and gRPC: Do Not Extrapolate

Real-time workloads carry specific constraints:

- **SSE:** streams inside an HTTP response; works over HTTP/2 when client/proxy/server agree, yet verify buffering, flow control, timeouts, and reconnects.
- **Long polling:** long-held requests; multiplexing changes socket counts while backend worker/async limits remain critical.
- **WebSocket:** commonly uses HTTP/1.1 Upgrade; extended `CONNECT` over HTTP/2 exists in some stacks, yet not all Tomcats/proxies/browsers align identically. Enabling `h2` on a Connector does not magically convert WebSockets into `h2` streams.
- **gRPC:** typically uses HTTP/2 with strict framing/metadata rules. **Enabling HTTP/2 in Tomcat does not turn a standard REST Servlet into a gRPC service**, nor guarantee end-to-end proxy HTTP/2 compatibility for gRPC.

Test each pattern end-to-end across browser/client → proxy → Tomcat: protocol negotiation, session/identity, streaming semantics, cancellation, timeouts, backpressure, and rollout disconnects.

When legacy clients break under HTTP/2, retain parallel HTTP/1.1 support per policy rather than locking out clients lacking ALPN `h2`.

## 33. Security: HTTP/2 Introduces Attack Surfaces Requiring Limits

HTTP/2 is not purely a performance toggle; multiplexed streams, header compression, and frame parsing require strict resource caps.

Risks to evaluate:

1. **Excessive concurrent streams:** each stream allocates state, buffers, or triggers app execution.
2. **Oversized or numerous headers:** burns CPU/heap during HPACK decoding and request handling.
3. **Reset/cancel floods:** abnormal reset patterns consume processing work before completing requests.
4. **Slow-reader/flow-control abuse:** clients stall streams and pin buffers long-term.
5. **Proxy `h2` → `h1` downgrade ambiguities:** differing parsers/header normalization can expose desync bugs.
6. **Unprotected cleartext `h2c` backends:** clients bypassing edge TLS/WAF if internal ports are reachable.
7. **Sensitive headers:** cookies/tokens in telemetry or compression contexts leaking if debugged carelessly.

Defenses:

- Patch Tomcat, JDK, proxies, and HTTP/2 libraries promptly against security advisories.
- Enforce sensible caps on streams, headers, requests, buffers, and timeouts.
- Harden backend network isolation, TLS, authentication, and rate limits.
- Alert on abnormal stream resets, connection errors, and CPU disproportionate to RPS.
- Audit proxy HTTP/2-to-HTTP/1.1 translation to prevent header ambiguity and request smuggling.
- Never lift resource caps indefinitely just to make a benchmark pass.

Do not assume every `RST_STREAM` is an attack—real browsers cancel streams when navigating away, timing out, or losing network. Inspect rates and patterns.

## 34. Fix Backend Bottlenecks Before Blaming HTTP/2

For example: after enabling HTTP/2, clients burst 20 API calls over one connection where browsers previously queued behind per-origin HTTP/1.1 socket caps. If each call runs a slow DB query, profiles show rising busy threads, JDBC waiters, and p99 spikes.

Here, **unlocked transport concurrency exposed a downstream limit**.

Practical fixes:

- Cut redundant API calls; batch or coalesce where contracts allow.
- Add caching and optimize SQL/indexes/query plans.
- Enforce concurrency limits and bounded queues at app/dependency boundaries.
- Size pools to total replicas and database connection capacity.
- Use timeouts, circuit breakers, and retry budgets to stop cascades.
- For large streaming responses, verify backpressure and memory before raising windows.
- If protocol/crypto CPU dominates, audit JDK/TLS versions and edge TLS termination.

Never pick `h1` vs. `h2` from total CPU alone: compare throughput, latency, errors, and resource cost per successful request.

## 35. Complete Lab Scenario: HTTP/1.1 vs. HTTP/2

**Objective:** identify where HTTP/2 helps or hurts in an authorized staging Tomcat environment.

### Step 1 — Lock Baseline Configuration

Record:

~~~text
Tomcat version:
JDK version:
App WAR digest:
Connector/Executor:
TLS termination:
Proxy version:
Backend protocol:
CPU/memory/container limits:
JDBC pool max/active:
Cache state:
Network RTT/loss profile:
~~~

Keep secrets and cookies out of measurement records.

### Step 2 — Verify Live `h1` and `h2`

~~~bash
curl -V
curl -v --http1.1 https://staging.example.com/orders/catalog
curl -v --http2   https://staging.example.com/orders/catalog
~~~

Record ALPN, response protocol, status, and bytes. Also confirm inside Tomcat (via `getProtocol()` or sanitized access logs) whether the backend speaks `h1` or `h2`.

### Step 3 — Run Four Workloads

| Workload | Load | Hypothesis |
|---|---|---|
| W1 | 20 small resources from one origin | `h2` improves batch completion over high RTT |
| W2 | Single GET API with slow DB query | Protocol impact is minor |
| W3 | 8–20 parallel independent GET APIs | `h2` cuts sockets; watch worker/DB capacity |
| W4 | One large stream/download alongside small APIs | Test flow control, fairness, and p99 |

Use bounded request counts and arrival rates, stepping load gradually; never hit payment or live-write endpoints.

### Step 4 — Measure and Compare

| Metric | HTTP/1.1 | HTTP/2 | Notes |
|---|---|---|---|
| Negotiated protocol | Verify | Verify | Exact hop |
| Offered/achieved RPS | Measure | Measure | Same target load |
| p50/p95/p99 client latency | Measure | Measure | Latency distribution |
| Error/timeout/stream reset rate | Measure | Measure | Reliability |
| TCP/TLS connections | Measure | Measure | Resource cost |
| CPU/GC/heap/FDs | Measure | Measure | Tomcat and proxy |
| Busy threads/Executor queue | Measure | Measure | Same pool |
| JDBC/remote dependency waits | Measure | Measure | Non-protocol bottlenecks |
| Total bytes transferred | Measure | Measure | HPACK/body compression |
| Network retransmits | Measure | Measure | TCP HoL |

### Step 5 — Draw Workload-Specific Conclusions

If W1 improves while W2 stays flat, that is a valid result: **HTTP/2 helps multi-request small-asset patterns, not slow DB queries**. If W4 p99 worsens under packet loss, investigate TCP retransmissions, flow control, and stream fairness rather than declaring `h2` universally faster.

Archive scripts and benchmark configs under your team's test policy; this lesson does not require generating extra files or running live traffic.

## 36. Setting Acceptance Criteria Around SLOs and Cost

Adopt HTTP/2 when benefits are meaningful without hurting reliability.

Example acceptance criteria set by a **hypothetical team**:

- Target workload batch completion p95 improves noticeably beyond run-to-run benchmark noise.
- p99 latency stays within budget.
- Timeout/reset rates do not rise.
- CPU and native memory per successful request stay within budget.
- Proxy 5xx, Tomcat errors, and dependency saturation do not rise.
- Key clients still connect or fall back cleanly to HTTP/1.1.
- Rolling restarts, `GOAWAY`, and client retries preserve business correctness.

There is no universal "HTTP/2 must be at least 10% faster" threshold. Base decisions on user-facing SLOs, cost per request, network profiles, and real traffic mixes.

Differences smaller than run-to-run variance do not prove an improvement. Keeping HTTP/2 for interoperability or architecture reasons can still be valid, provided you state the **true reason** and cost.

## 37. Production Canary Rollout and Verification

Recommended sequence:

1. **Inventory:** Tomcat/Java/proxy versions, TLS/ALPN support, key clients, SLOs, and topology.
2. **Staging:** test `h1`/`h2` on identical WAR/config with realistic workloads including streaming and packet loss.
3. **Security:** bound streams/headers/buffers, apply patches, audit `h2↔h1` proxy forwarding and backend exposure.
4. **Canary:** enable `h2` on a small traffic slice or dedicated pool per gateway support.
5. **Observe:** compare p95/p99, RPS, CPU/GC, FDs, stream resets, `GOAWAY`, and backend JDBC waits.
6. **Verify protocol:** confirm client/edge/backend protocols actually negotiated as intended; distinguish edge `h2` from Tomcat `h2`.
7. **Failover test:** test rolling restarts and client/proxy reconnects, especially side-effecting POSTs.
8. **Expand:** step up traffic gradually while tracking client versions and network classes.
9. **Rollback:** keep a clean path to revert to `h1` or remove `UpgradeProtocol` at the right layer without breaking TLS/other apps.
10. **Post-review:** document per-workload gains and update baselines/capacity plans.

Never change Tomcat major version, JDK, TLS certificates, proxy, and HTTP/2 simultaneously if avoidable; when p99 spikes after bundling changes, isolating cause becomes nearly impossible.

## 38. HTTP/2 Troubleshooting Table

| Symptom | Possible cause | What to check |
|---|---|---|
| `curl --http2` returns HTTP/1.1 | ALPN/client/proxy/server did not negotiate `h2` | `curl -V`, verbose TLS, Connector config |
| Browser uses `h2`, Tomcat sees `h1` | Proxy terminates `h2` and forwards HTTP/1.1 | Inspect upstream hop, `getProtocol()` |
| Enabling `UpgradeProtocol` breaks TLS | Bad `SSLHostConfig`/keystore/ciphers/ALPN | Catalina logs, TLS handshake, JDK |
| HTTP/2 uses fewer sockets yet higher CPU | Framing/HPACK/TLS, higher concurrency | CPU profile, RPS, bytes, stream counts |
| Poor p99 on lossy networks | Shared TCP head-of-line, retransmits | RTT/loss tests, TCP stats, stream latency |
| Random stream resets | Client cancels, timeouts, proxy/protocol limits | `RST_STREAM` codes, timelines, proxy logs |
| One large download slows small APIs | Bandwidth/flow control, slow consumer | Stream fairness, windows, buffers |
| During bursts, Tomcat busy/max spikes | Concurrent streams expose pool/DB bottlenecks | Executor, JDBC waits, SQL latency |
| Switching to `h2` leaves page load unchanged | Cache/CDN, JS main thread, DB dominate | Browser waterfall, app traces |
| Clients error after `GOAWAY` | Client/proxy mishandles drain or retries | Connection lifecycle, last-stream ID |
| POST executes twice after retry | Retries without idempotency | Request IDs, DB transaction audit |
| Backend `h2` healthy yet edge returns 502 | Wrong proxy upstream protocol/config | Backend health, TLS/ALPN, gateway logs |
| Legacy clients fail to connect | Missing `h2` support/fallback/ciphers | ALPN negotiation and compatibility |
| Memory rises after enabling `h2` | Buffer/stream/header limits, connections | Heap/native memory, stream concurrency |
| Spike in `RST_STREAM` and CPU | Reset storms or client/proxy bugs | Patch status, rates, limits, logs |
| `h2` test looks unrealistically faster | Unequal load/concurrency/cache state | Benchmark harness and run ordering |

Investigation order: **client protocol → ALPN/TLS → edge proxy → backend protocol → HTTP/2 frames/stream policy → Tomcat Executor → Servlets/dependencies → client timing**.

## 39. Common Misconceptions

**"Enabling HTTP/2 makes every API faster."** False. When DB or CPU dominates, protocol overhead barely matters.

**"One HTTP/2 connection handles only one request at a time."** False. Multiplexing supports many concurrent streams.

**"One HTTP/2 connection uses only one Java worker."** False. Each stream/request can dispatch work; worker and dependency limits still apply.

**"HTTP/2 eliminates all head-of-line blocking."** False. HTTP framing improves, yet streams share one TCP connection so packet loss stalls multiple streams.

**"HPACK compresses the whole HTTP body."** False. It compresses headers, not image or JSON response bodies.

**"Enabling `h2` in Nginx means Tomcat receives `h2`."** False. Proxies frequently speak HTTP/1.1 to backends.

**"`curl --http2` guarantees the server used HTTP/2."** No; check the actually negotiated protocol.

**"Server push always speeds up websites."** No; verify client support and cache state—most clients ignore server push.

**"`GOAWAY` guarantees a POST never executed and is safe to retry."** No. Enforce idempotency and understand stream ID semantics.

**"More concurrent streams is always better."** Not when workers, DB, memory, or flow control saturate.

**"HTTP/2 replaces TLS or allows exposing `h2c` publicly."** No. Transport protocols never replace network controls and authentication.

## 40. Checklist Before Claiming Performance Gains

**Protocol and Topology Verification**

- Know whether HTTP/2 runs on client–edge, edge–Tomcat, or both.
- Verified TLS/ALPN and live protocol via curl/browsers/Servlets.
- Recorded Tomcat/JDK/proxy versions and effective Connectors/Executors.
- Confirmed cleartext backends do not bypass security controls.

**Test Design**

- Identical WAR, payloads, caches, TLS, proxies, network, and limits.
- Explicitly chose fixed in-flight requests vs. arrival rate; avoided mismatched `-c`.
- Tested many small assets, single-request APIs, high concurrency, and streaming.
- Tested high RTT, packet loss, slow clients, and rolling restarts.
- Included warm-up, multiple runs, and baseline variance.
- Avoided real side effects or unauthorized load.

**Collection and Evaluation**

- Client/browser p50/p95/p99 latency and success rates.
- Edge/upstream protocol, connections, queues, 5xx.
- Tomcat request/worker/Executor metrics and active streams where available.
- CPU, memory, GC, FDs, retransmissions, wire bytes.
- JDBC waits/SQL latency to separate app bottlenecks.
- `RST_STREAM`/`GOAWAY` and retry/idempotency correctness.
- Benefits weighed against SLOs and resource cost, not peak RPS alone.

**Safe Operations**

- Configured stream/header/buffer limits and security patches.
- Never exposed JMX, Manager, or sensitive HTTP/2 debug traces publicly.
- Rolled out via canary, watching client compatibility and fallback.
- Maintained clean rollback at the right Connector/proxy without breaking TLS.
- Documented workloads where HTTP/2 brought no gain or worsened p99.

## 41. Conclusion

**HTTP/2 is a transport-layer optimization, not a guaranteed speedup for every Java app on Tomcat.** Binary framing, multiplexing, and HPACK can trim transfer overhead for workloads with many small concurrent requests while shifting connection-to-request ratios. Yet HTTP/2 remains constrained by TCP, flow control, worker threads, memory, reverse proxies, and dependencies like databases.

Verify **by scenario**: know which protocol runs on each hop, state measurable hypotheses, compare HTTP/1.1 against HTTP/2 under controlled conditions, and evaluate p95/p99, throughput, errors, resource usage, and stream/connection metrics together. Roll out via canary with security bounds, retry/idempotency rules, `GOAWAY`/draining, and clean rollback. Adopt HTTP/2 when **real workload gains are proven without sacrificing correctness or production operability**.
