# Comparing TCP and WebSocket Under Identical Load Conditions

RSocket can run over TCP or WebSocket. When comparing performance, understand that these are two transports for the same RSocket protocol: RSocket over TCP uses a direct TCP connection; RSocket over WebSocket wraps RSocket frames inside WebSocket binary messages, and WebSocket still runs over TCP. Thus the measurement actually compares the cost of two ways of transporting RSocket over the same TCP foundation, not TCP versus a non-TCP protocol.

TCP generally has fewer encapsulation layers and fits service-to-service communication in controlled environments. WebSocket adds framing and an HTTP Upgrade handshake, but supports browsers, traverses HTTP infrastructure easily, and is often more convenient in enterprise networks. The actual performance difference depends on payload size, message frequency, TLS, proxies, connection count, backpressure, and business processing cost.

To conclude which transport is faster, you must run the same RSocket application, same payloads, same interaction model, same load, and same network conditions. You cannot take one TCP measurement on a LAN versus a WebSocket measurement through a reverse proxy and attribute the entire difference to transport.

## 1. Distinguishing the Two Transports

In this lesson, TCP means the RSocket TCP transport; WebSocket means the RSocket WebSocket transport. Both carry RSocket frames and support RSocket interaction models such as request-response, fire-and-forget, request-stream, and request-channel.

~~~mermaid
flowchart TD
    APP[RSocket application]
    APP --> FRAME[RSocket frame]
    FRAME --> TCP[RSocket TCP transport]
    FRAME --> WS[RSocket WebSocket transport]
    TCP --> TCPSTACK[TCP socket]
    WS --> WSFRAME[WebSocket binary frame]
    WSFRAME --> TCPSTACK
    TCPSTACK --> NETWORK[IP network]
~~~

| Characteristic | RSocket over TCP | RSocket over WebSocket |
|---|---|---|
| Transport layer | Direct TCP | WebSocket over TCP |
| Encapsulation | RSocket frame with transport length prefix | RSocket frame inside a WebSocket binary message |
| Connection setup | Open TCP socket, then RSocket SETUP | TCP (and TLS if using WSS), HTTP Upgrade, then RSocket SETUP |
| Per-frame overhead | RSocket framing and TCP/IP | RSocket framing, WebSocket framing, and TCP/IP |
| Browser | Web browsers do not expose raw TCP socket APIs to JavaScript | Built-in WebSocket API available |
| Proxies/HTTP infrastructure | Must allow the corresponding TCP port | Commonly reuses reverse proxies and HTTPS ports |
| Common use cases | Service-to-service, JVM/native apps | Browser-to-service, apps needing web infrastructure compatibility |

WebSocket does not replace TCP at the network layer. It adds message framing rules and a handshake on top of a TCP connection. When RSocket runs over WebSocket, RSocket interaction semantics remain unchanged; the transport only changes how frames travel across the network.

## 2. Framing and Handshake Overhead

RSocket TCP transport uses a 3-byte length prefix to delimit frames over a TCP byte stream. WebSocket also requires a header per message. A WebSocket header has 2 base bytes; payloads from 126 to 65,535 bytes require 2 additional length bytes, while payloads of 65,536 bytes or more require 8 additional length bytes. Frames sent from client to server must carry a 4-byte masking key per the WebSocket protocol; frames sent from server to client do not need masking.

If each RSocket frame corresponds to one WebSocket binary message, framing overhead can be estimated as follows:

| WebSocket message payload | WebSocket client → server | WebSocket server → client | RSocket TCP |
|---|---:|---:|---:|
| 0–125 bytes | 6 bytes | 2 bytes | 3 bytes per frame |
| 126–65,535 bytes | 8 bytes | 4 bytes | 3 bytes per frame |
| 65,536 bytes and above | 14 bytes | 10 bytes | 3 bytes per frame |

For a request-response consisting of one small frame in each direction, WebSocket framing adds about 2 bytes compared to two TCP length prefixes; in the medium payload tier it adds about 6 bytes, and in the very large tier about 18 bytes. This covers header math only, excluding TLS, TCP/IP, batching, fragmentation, or implementation details. For server-to-client-only streams, WebSocket frames carry no masking key, so the difference differs from the client-to-server direction.

The overhead ratio is more noticeable when payloads are very small and messages are sent at high frequency. With large payloads, framing bytes make up a smaller fraction of total data.

WebSocket also incurs an HTTP Upgrade handshake when establishing a connection. This is a one-time setup cost, not an HTTP header resent for every RSocket payload. When measuring steady-state throughput or message latency after connections are open, do not add the full Upgrade cost to every request.

If WSS is used, TLS handshake and encryption also incur cost. TCP can run as plain TCP or TLS-protected TCP; a fair comparison must place both sides in the same security mode:

- Plain TCP vs. unencrypted WebSocket is only suitable for internal measurements in a controlled environment.
- TCP/TLS vs. WSS is the more appropriate comparison for encrypted production deployments.
- Do not compare plain TCP against WSS and conclude WebSocket is slow purely because of TLS cost.

## 3. Factors That Determine the Outcome

Transport overhead is only part of total processing time. The following factors can outweigh framing differences:

- **Payload size:** messages of tens of bytes are more sensitive to framing overhead than messages of hundreds of kilobytes.
- **Message rate:** higher messages per second increase the significance of encode, decode, callback, and scheduling costs.
- **TLS:** encryption, decryption, session resumption, and cipher configuration affect CPU and latency.
- **Proxies/load balancers:** WebSocket passing through a reverse proxy can add hops, buffering, timeouts, and connection limits.
- **Concurrent connection count:** affects socket memory, event loops, keepalives, and schedulers.
- **Backpressure:** differing demand changes emitted payload counts and queues.
- **Interaction model:** request-response measures round-trip; request-stream and channel also incur stream maintenance and bidirectional throttling costs.
- **Serialization and business logic:** JSON/CBOR, codecs, databases, or business processing can mask transport differences.

Therefore, there is no fixed percentage stating how much slower WebSocket is than TCP. You must measure on the topology and workload the system actually uses.

## 4. Designing a Fair Test

The objective is to change only the transport while keeping all other variables identical. Use the same handler code, DTOs, codec, routes, processing logic, and RSocket configuration across both test runs.

| Factor | Condition to keep identical |
|---|---|
| Server application | Same binary version, handlers, and JVM configuration |
| Client/load generator | Same machine or machine group, same library versions |
| RSocket | Same version, MIME types, routes, and interaction model |
| Payload | Same data, sizes, schema, and ordering |
| Serialization | Same codec and compression settings |
| Load | Same client count, concurrency, request rate, and demand |
| Network | Same network zone, RTT, bandwidth, and packet loss |
| Security | Same TLS policy, certificates, and ciphers for production comparisons |
| Runtime | Same CPU/memory limits, JVM flags, GC, and socket options |
| Measurement | Same way of recording latency, throughput, errors, and resources |

If WebSocket traverses a reverse proxy while TCP connects directly, treat them as two different deployment topologies. You can measure both since that reflects the production path, but explicitly note the proxy as an additional variable rather than attributing the entire difference to WebSocket framing.

## 5. Running the Same Handler Over Both Transports

An easily controlled approach is packaging the same server application into two profiles or two instances. Both instances use the same handlers and services; only transport, port, and endpoint change.

Example TCP configuration:

~~~yaml
spring:
  rsocket:
    server:
      transport: tcp
      port: 7000
~~~

Example WebSocket configuration:

~~~yaml
spring:
  rsocket:
    server:
      transport: websocket
      port: 8080
      mapping-path: /rsocket
~~~

These properties illustrate Spring Boot configuration; verify exact property names and transport support for your Spring Boot version. Run each profile under equivalent resource allocations. If running concurrently on the same host, prevent the two instances from contending for CPU or memory and skewing results; run sequentially or use two identically provisioned environments.

The client changes only the connection endpoint. On Spring Framework versions providing `connectTcp` and `connectWebSocket` APIs, two requesters can be created as follows:

~~~java
import java.net.URI;
import org.springframework.messaging.rsocket.RSocketRequester;
import reactor.core.publisher.Mono;

Mono<RSocketRequester> tcpRequester =
    RSocketRequester.builder()
        .connectTcp("benchmark.internal", 7000);

Mono<RSocketRequester> websocketRequester =
    RSocketRequester.builder()
        .connectWebSocket(
            URI.create("wss://benchmark.internal/rsocket")
        );
~~~

Connection APIs can vary across Spring Framework versions; use the corresponding method in your project's version. What must stay constant is that once connected, the requester invokes the same routes and payloads.

## 6. Using the Same Interaction Model

Do not benchmark TCP with request-response while benchmarking WebSocket with request-stream. The two interaction models have different load characteristics and costs.

| Interaction | Primary metrics | Aspects to keep identical |
|---|---|---|
| Request-response | Round-trip latency, successful requests/s | Same request/response payloads and same server processing |
| Fire-and-forget | Payloads sent/s, payloads processed/s, backlog, and errors | Same emit rate and server-side confirmation method |
| Request-stream | Time to first event, events/s, inter-arrival latency | Same source rate, demand, and stream duration |
| Request-channel | Bidirectional throughput, response latency, backlog | Same publishers on both sides, demand, and concurrency |

Fire-and-forget has no response payload for measuring round-trip latency. To know how far server processing has progressed, use server-side metrics/counters or design a dedicated test with acknowledgements. Do not infer processed message counts solely from how many times the client called the send API.

With request-stream and request-channel, keep `request(n)` or batch demand identical. If one side requests 1,000 items per batch while the other requests 1 item at a time, the test reflects backpressure differences rather than transport alone.

## 7. Payload and Concurrency Matrix

A single payload size is insufficient to evaluate transports. Test multiple size tiers:

| Tier | Suggested size | What to observe |
|---|---|---|
| Very small | 32–128 bytes | Framing, scheduling, and per-message cost |
| Small | 256 bytes–1 KiB | Event or short command workloads |
| Medium | 4–16 KiB | Typical business payloads |
| Large | 64–256 KiB | Throughput, buffer copying, and fragmentation |
| Very large | 512 KiB–1 MiB | Buffering, memory pressure, and frame limits |

These sizes are starting points. Choose based on real payloads and system frame limits. If RSocket fragmentation is enabled, keep the same fragment size and fragmentation policy across both transports.

Increase load in controlled steps, such as 50, 100, 250, then 500 concurrent connections, or choose levels matching environment limits. At each step, maintain the same request rate or concurrency and run long enough to measure steady state. Do not compare one transport at low load against the other near saturation.

## 8. Benchmark Procedure per Run

A measurement run should have distinct phases:

1. **Startup:** start server, wait for health check, and establish connections.
2. **Warm-up:** send representative load so JIT, class loading, connection pools, and caches stabilize.
3. **Steady-state:** drive load under a fixed profile and collect metrics.
4. **Cooldown:** stop load, wait for queues and resources to settle.
5. **Repeat:** run multiple iterations and alternate TCP/WebSocket order to reduce bias from CPU thermals, caches, or background load.

Measure connection setup time separately from request latency on already-open connections. For WebSocket, capture TCP connect, TLS handshake (if enabled), HTTP Upgrade, and RSocket SETUP. For TCP, capture TCP connect, TLS handshake (if enabled), and RSocket SETUP.

If the objective is measuring steady-state, exclude warm-up and setup times from request latency statistics. If the objective is screen-open experience or reconnect behavior, report cold start and reconnect times separately.

## 9. Metrics That Must Be Collected

| Metric | Interpretation | Significance |
|---|---|---|
| p50 latency | 50th percentile of round trip | Typical experience |
| p95 latency | 95th percentile | Latency for most requests |
| p99 latency | 99th percentile | Tail latency under high load |
| Throughput | Requests or payloads handled successfully per second | Processing capacity |
| Error/timeout rate | Percentage of errors and timeouts | Stability at load level |
| CPU | Server and client CPU | Transport and application processing cost |
| Heap/direct memory | Heap and off-heap memory | Buffer and connection pressure |
| GC pauses | Pause count and duration | Impact on tail latency |
| Network bytes | Bytes sent/received and bytes per payload | Transport overhead |
| Connection setup | Time to establish full session | Cold start cost |
| Reconnect time | Recovery time after disconnect | Resilience under failures |
| Backlog/queue | Messages waiting for processing | Sign of consumer falling behind |

Measure latency with a monotonic clock inside the same load-generator process, e.g., `System.nanoTime()` to compute round-trip duration. Do not send `nanoTime` values across the network or compare monotonic timestamps between two machines. If measuring one-way latency, synchronize clocks and account for clock skew.

## 10. Recording Latency with Micrometer

You can attach a `Timer` to the same request-response call method to record round-trip latency. The `Timer` and percentile configuration must be identical for both requesters:

~~~java
import java.util.concurrent.TimeUnit;
import io.micrometer.core.instrument.Timer;
import org.springframework.messaging.rsocket.RSocketRequester;
import reactor.core.publisher.Mono;

public Mono<BenchReply> measureRequestResponse(
    RSocketRequester requester,
    BenchRequest request,
    Timer latencyTimer
) {
    return Mono.defer(() -> {
        long startedAt = System.nanoTime();

        return requester.route("benchmark.request-response")
            .data(request)
            .retrieveMono(BenchReply.class)
            .doFinally(signal -> latencyTimer.record(
                System.nanoTime() - startedAt,
                TimeUnit.NANOSECONDS
            ));
    });
}
~~~

This is a client-side latency measurement, covering request send, server processing, and response receipt. It does not separate transport time from business processing time. Deeper analysis requires server-side spans/metrics and tracing instrumentation.

Record the `Timer` only when a subscription actually runs; `Mono.defer` ensures the start timestamp is captured per subscription. Distinguish success, error, timeout, and cancellation via counters or low-cardinality tags. Do not use request ID as a metric tag.

## 11. Avoiding Benchmark Bias

Common mistakes that render results incomparable:

- **Different payloads:** JSON on one side and binary on the other alters serialization and size.
- **Different load:** client count, concurrency, or request rate do not match.
- **Different TLS:** one side encrypted, the other unencrypted.
- **Different topology:** WebSocket via a proxy while TCP connects directly.
- **No warm-up:** measuring JIT or class-loading time as transport cost.
- **Looking only at average:** the average can hide a sharp p99 jump.
- **Uncontrolled closed-loop:** clients send the next request after the previous completes; when the server slows, send rate drops and can mask overload (coordinated omission).
- **Underpowered load generator:** client-side CPU or event loop saturates before the server.
- **Measuring only on the client:** missing whether the server finished processing fire-and-forget or accumulated a backlog.
- **Running two rounds under different background conditions:** differing caches, CPU frequencies, and background workloads skew results.

To evaluate capacity at a fixed arrival rate, use a load generator that emits on a schedule independent of responses and accounts for delayed requests. If using concurrency-based load, clearly report it as a closed-loop test and do not interpret results as an arrival-rate benchmark.

## 12. Interpreting Results by Workload Type

No single benchmark result holds true for every system. Results can be interpreted using patterns like these:

| Observation | Possible interpretation | What to verify |
|---|---|---|
| TCP clearly better at small payloads, high message rate | WebSocket framing and per-message handling add relatively higher overhead | Bytes/message, client/server CPU, messages/s |
| Minimal difference at large payloads | Payload and network costs dominate | Network throughput, buffer copies, fragmentation |
| WebSocket much slower only through proxy | Proxy, TLS termination, or buffering may be the main factor | Measure WebSocket directly and through proxy separately |
| p50 similar but WebSocket p99 higher | Tail latency may stem from event loop, proxy, queues, or GC | Queue depth, scheduler, GC, and proxy metrics |
| Similar throughput but higher WebSocket CPU | Framing/masking or implementation path has CPU cost | CPU profile, bytes/frame, allocations |
| TCP setup faster but steady-state equivalent | Difference lies mainly in transport establishment | Measure connect, TLS, Upgrade, and SETUP separately |

These interpretations are investigative hypotheses, not automatic conclusions. Metrics must be cross-checked against CPU profiles, network counters, and actual topology.

## 13. Example Results Report Table

Do not fill in illustrative numbers as though they were real results. After running the benchmark, record measured data using the same template:

| Transport | Payload | Concurrency | Throughput | p50 | p95 | p99 | Server CPU | Error rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| RSocket TCP | 128 B | ... | ... | ... | ... | ... | ... | ... |
| RSocket WebSocket | 128 B | ... | ... | ... | ... | ... | ... | ... |
| RSocket TCP | 4 KiB | ... | ... | ... | ... | ... | ... | ... |
| RSocket WebSocket | 4 KiB | ... | ... | ... | ... | ... | ... | ... |
| RSocket TCP | 64 KiB | ... | ... | ... | ... | ... | ... | ... |
| RSocket WebSocket | 64 KiB | ... | ... | ... | ... | ... | ... | ... |

Each report should also record:

- RSocket, Spring, Netty, JVM, and operating system versions.
- CPU, RAM, container quotas, and client/server placement.
- TLS, ciphers, certificates, proxies, and compression.
- Warm-up duration, measurement duration, and iteration count.
- Interaction model, payload schema, codec, fragmentation, and demand.
- Load generation mode: fixed arrival rate or concurrency-based.
- Errors, timeouts, reconnects, and backlog during each run.

Compare percentage differences only after multiple stable runs. Report the median across runs and variance; do not cherry-pick the single best run.

## 14. Choosing TCP or WebSocket for RSocket

| Requirement | Usually suitable choice | Reason |
|---|---|---|
| Service-to-service on internal network, controlled ports and clients | TCP | Fewer framing layers, direct path |
| JavaScript apps running in a browser | WebSocket | Browsers provide a WebSocket API; no standard raw TCP socket API |
| Environments allowing traffic only over HTTPS/reverse proxies | WebSocket/WSS | Integrates cleanly with existing web infrastructure |
| Native connections over internal network with custom policies | TCP or TCP/TLS | Enables direct socket and network tuning |
| Benchmarking real path through a proxy | WebSocket | Measures both transport and deployment infrastructure cost |

If a system has both browser clients and JVM services, you can use WebSocket for browsers and TCP for service-to-service. Both client groups still share the same route contracts and message schemas; ensure the server exposes the proper endpoints and security policies for each transport.

Do not pick WebSocket solely because it uses the HTTPS port, and do not pick TCP solely because a local benchmark was faster. The decision should balance latency, throughput, CPU, network traversal, client support, TLS, operations, and connection cost.

## 15. Pre-Publication Checklist

Before concluding whether TCP or WebSocket fits better, confirm:

- Both runs used identical handlers, routes, DTOs, codecs, and interaction models.
- Payload sizes, concurrency, arrival rate, and demand matched.
- TLS was enabled/disabled identically; WSS was compared against TCP/TLS when evaluating production.
- Connection setup time was separated from steady-state latency.
- p50, p95, p99, throughput, error rate, and CPU were measured.
- Memory, GC, network bytes, and backlog were checked.
- Load generator was not the bottleneck.
- Multiple runs were executed, transport order alternated, and environment conditions recorded.
- Proxies and network paths were explicitly documented.
- A local result was not generalized into a rule for every deployment.

## 16. Conclusion

RSocket TCP transport generally has a simpler transport path because it avoids WebSocket framing. RSocket WebSocket transport adds binary frame headers, client-to-server masking, and an HTTP Upgrade on connection open, yet still runs over TCP and provides compatibility with browsers and web infrastructure.

Steady-state differences are typically easier to observe with small payloads and high message rates; with large payloads or workloads dominated by business processing, differences may be small. TLS, proxies, backpressure, connection counts, and runtime configuration can change results substantially.

Hold everything else constant and vary only the transport. Measure setup separately, warm up before measuring, apply identical loads, and report percentiles alongside throughput, CPU, memory, and error rates. Only data gathered from your target deployment environment provides a solid basis for choosing TCP or WebSocket for an RSocket system.
