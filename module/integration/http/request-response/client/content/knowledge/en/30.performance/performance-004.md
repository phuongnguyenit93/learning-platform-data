# Measuring the Impact of HTTP/1.1, HTTP/2, and Concurrent Streams

An HTTP client can send the exact same request to the exact same server and receive the exact same JSON, yet performance changes dramatically depending on the protocol and concurrency level. With HTTP/1.1, a client typically needs multiple TCP connections to serve multiple requests simultaneously; with HTTP/2, multiple requests can be multiplexed as streams over a single connection. This difference impacts socket count, TLS handshakes, queueing, latency, throughput, memory, and how upstream services overload.

However, **HTTP/2 is not automatically faster than HTTP/1.1 in every scenario**. Multiplexing reduces the need to open many connections and avoids certain HTTP-layer queueing forms, yet all streams on the same TCP connection share congestion control and suffer together under packet loss. Concurrent stream limits, flow control, encryption/decryption CPU, payload size, server worker pools, and network latency can all swing the outcome.

This lesson belongs to the **Performance** chapter of module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. We will design fair measurements comparing HTTP/1.1 and HTTP/2, scale up concurrent requests/streams, observe connection pools and latency percentiles, practice with JDK HttpClient and Spring clients, and interpret results to choose the right configuration.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish connections, requests, HTTP/2 streams, concurrency, and parallelism.
2. Explain how HTTP/1.1 and HTTP/2 handle multiple concurrent requests.
3. Understand the roles of keep-alive, connection pools, multiplexing, and `SETTINGS_MAX_CONCURRENT_STREAMS`.
4. Identify HTTP/1.1-layer head-of-line blocking and TCP packet loss impact.
5. Design benchmarks controlling payload, concurrency, TLS, server capacity, and connection reuse.
6. Measure throughput, p50/p95/p99, time-to-first-byte, body completion, error rate, and resource usage.
7. Configure JDK HttpClient to request HTTP/1.1 or HTTP/2 and verify the actual negotiated protocol.
8. Distinguish HTTP/2 stream count from TCP connection count and pool limits.
9. Test how concurrency impacts connection pools, event loops, queues, and upstream services.
10. Make protocol choices based on workload and SLOs rather than a single throughput number.

## 2. Concepts to Separate

| Concept | Meaning |
| --- | --- |
| **TCP connection** | Byte transport channel between two TCP endpoints; for HTTPS, TLS sits atop the connection |
| **HTTP request** | A logical request sent to a server |
| **HTTP/1.1 exchange** | Request and response on one connection under standard sequential usage |
| **HTTP/2 stream** | An independent request/response framing flow inside a single connection |
| **Concurrency** | Number of tasks in progress within the same time interval |
| **Parallelism** | Number of tasks genuinely executing simultaneously on CPUs/workers |
| **Connection pool** | Manages reusable connections, capping count and wait times |
| **In-flight requests** | Number of requests started but not yet completed |
| **Active streams** | Number of active HTTP/2 streams on a connection or across the client |
| **Throughput** | Number of requests completed per unit of time |
| **Latency** | Time from chosen start boundary to chosen completion boundary |

A client with 100 in-flight requests does not necessarily hold 100 TCP connections. With HTTP/1.1, the library may open multiple connections or queue requests. With HTTP/2, many streams can share one connection, though active stream capacity still depends on peer settings and implementation.

### Concurrency Is Not Thread Count

WebClient can handle many concurrent requests on a small group of event-loop threads. A test spawning 100 threads does not mean the client uses 100 connections or the server executes 100 CPU tasks in parallel. Measure workers, in-flight requests, active connections, and active streams separately.

## 3. HTTP/1.1: More Requests Usually Require More Connections

HTTP/1.1 supports persistent connections via keep-alive. Once a response is fully read, the connection can be reused for the next request. However, standard usage in modern clients is **one active exchange at a time per connection**; HTTP/1.1 pipelining is rarely used due to ordering issues and middlebox compatibility.

~~~text
HTTP/1.1 — 4 concurrent requests (illustrative)

Client                    Server
  |--- TCP connection A ----->| GET /a
  |<---------------------------| 200 /a
  |
  |--- TCP connection B ----->| GET /b
  |<---------------------------| 200 /b
  |
  |--- TCP connection C ----->| GET /c
  |<---------------------------| 200 /c
  |
  |--- TCP connection D ----->| GET /d
  |<---------------------------| 200 /d

Each connection may be kept alive for reuse.
~~~

With only one HTTP/1.1 connection and no pipelining, concurrent requests must wait for the prior exchange to finish. A client can open additional connections to the same host to increase concurrency, subject to pool bounds and server policies.

### Cost of Scaling Up Connections

- More TCP handshakes when connections are not reused.
- More TLS handshakes and TLS state when using HTTPS.
- More sockets, file descriptors, kernel buffers, and memory.
- Can exhaust server threads/connection slots or hit limits.
- More connections do not guarantee linear throughput scaling; the server or network still imposes limits.

**Keep-alive matters hugely in benchmarks.** Opening a new connection per request primarily measures connection setup/TLS handshakes rather than comparing persistent HTTP client workloads.

## 4. HTTP/2: Multiplexing Many Streams Over a Connection

HTTP/2 uses binary framing so one connection can carry multiple streams. Frames from different streams interleave over the same TCP connection while each stream tracks its own request/response state.

~~~text
HTTP/2 — 4 streams on one TCP connection

Client                         Server
  |======= TCP + TLS =============|
  |                               |
  |-- HEADERS stream 1 ---------->|
  |-- HEADERS stream 3 ---------->|
  |-- HEADERS stream 5 ---------->|
  |-- HEADERS stream 7 ---------->|
  |<-- DATA stream 5 -------------|
  |<-- DATA stream 1 -------------|
  |<-- DATA stream 7 -------------|
  |<-- DATA stream 3 -------------|
  |                               |
  |======= same connection =======|

Frames can interleave; stream ID distinguishes each exchange.
~~~

Common benefits:

- Multiple concurrent requests without needing one TCP connection per request.
- Fewer TCP/TLS setups when connections are reused.
- HPACK header compression reduces repetitive header overhead.
- Multiplexing eliminates standard HTTP/1.1 one-request-per-connection queueing.
- Stream- and connection-level flow control regulates in-flight DATA frames.

Yet HTTP/2 **does not eliminate all head-of-line blocking**: streams still share a single TCP byte stream. A lost packet forces TCP to wait for retransmission before delivering subsequent data to the HTTP/2 layer. HTTP/3 uses QUIC to address this differently at transport; that is a separate protocol outside this HTTP/1.1 vs HTTP/2 comparison.

## 5. Concurrent Stream Limits and SETTINGS_MAX_CONCURRENT_STREAMS

An HTTP/2 peer can send `SETTINGS_MAX_CONCURRENT_STREAMS` to cap how many concurrent streams the remote side may open. This limit applies **per direction** of stream initiation; client and server may advertise different values.

Illustrative example:

~~~text
Server advertises:
SETTINGS_MAX_CONCURRENT_STREAMS = 100

Client wants to send:
  1..100 streams -> Can open concurrently
  101..200       -> Must wait or use another connection
~~~

Do not interpret this setting as "the whole server handles only 100 requests." The limit applies per connection; a server can hold multiple connections, and client implementations may open extra connections or queue when reaching the limit. Measure actual connection counts and stream behavior in your chosen library.

### Stream Limit Is Not Application Concurrency Limit

A service might have:

- 500 in-flight application operations.
- 2 HTTP/2 connections to the same host.
- 100 active streams per connection per peer limit.
- The remainder waiting in a client-side queue or pool.

Actual numbers depend on the HTTP client, peer settings, flow control, connection coalescing, and proxies. Never predict system-wide throughput from a single setting alone.

## 6. Flow Control and Backpressure in HTTP/2

HTTP/2 enforces flow control for DATA frames at both stream and connection levels. Receivers advertise windows; senders must not exceed un-updated flow-control windows. This protects receivers from buffer overflow, yet can throttle throughput if windows are small relative to the bandwidth-delay product or if consumers read slowly.

Relevant factors:

- Stream-level flow-control window.
- Connection-level flow-control window.
- `WINDOW_UPDATE` frames.
- Slow consumers, buffers, and backpressure.
- Response body size and number of concurrently transferring streams.
- Proxies/gateways enforcing different flow-control policies than the origin server.

For instance, a large file download sharing a connection with many small requests may consume substantial bandwidth/window while other streams compete over the same transport. Benchmark a mix of small and large payloads rather than testing only identical 1 KB JSON responses.

**Never conclude "multiplexing equals independent speed."** Streams are not serialized per HTTP exchange as in typical HTTP/1.1, yet they still share the network, TCP congestion window, CPU, flow-control windows, and server capacity.

## 7. When HTTP/2 Helps and When It Doesn't

| Workload | HTTP/1.1 May Fit | HTTP/2 May Help |
| --- | --- | --- |
| Few requests, small payloads | Fast enough, simple | Difference may be negligible |
| Many concurrent small requests | Requires pool with many connections | Multiplexing cuts connection count |
| Many requests to the same host | Pool/keep-alive works well | Reuses a few connections/streams |
| Concurrent large uploads/downloads | Multiple connections compete for bandwidth | Flow control and multiplexing need measurement |
| Network with packet loss | Multiple connections can isolate flows | One TCP loss stalls multiple streams on that connection |
| Server caps connections | Can hit max connections | Fewer connections, though stream limits apply |
| Proxies/legacy middleboxes | HTTP/1.1 has broad compatibility | Must verify end-to-end HTTP/2 proxy support |
| High TLS setup cost | Connection reuse lowers cost | Can reduce TCP/TLS handshakes further |
| CPU-bound server | Protocol barely shifts bottleneck | Multiplexing adds no server CPU capacity |

These are tendencies for forming hypotheses, not benchmark outcomes. **Measure your real workload** with actual latency, payloads, error rates, and server limits.

## 8. Connection Pools and HTTP/2 Are Not the Same Concept

| Component | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| TCP connections | Often needs many for high concurrency | Can use fewer connections |
| Exchanges per connection | Usually one active exchange | Multiple active streams |
| Pool limit | Caps connection count | Caps connections; stream limit is separate |
| Pending queue | Waits for idle connection or opens a new one | Waits for stream slot/connection or opens another connection |
| Connection reuse | Critical | Still critical |
| Server overload | Many sockets raise connection pressure | Many streams raise request pressure |
| Metrics to watch | Active/idle/pending connections | Connections + active/pending streams |

A WebClient using Reactor Netty configures `ConnectionProvider`; Apache HttpClient 5 uses a connection manager; JDK HttpClient manages connections internally. APIs and tuning knobs differ. Never copy `maxConnections=100` from one library to another and assume equivalent concurrency.

### A Pool Saturation Example

If an HTTP/1.1 pool allows 10 connections and each handles one exchange at a time, 100 arriving requests see 10 running and the rest waiting. With HTTP/2, one connection can support many streams, yet stream limits and server processing capacity dictate actual progress. Regardless of protocol, unbounded pending queues cause memory and latency to grow uncontrollably.

## 9. Step Up Concurrency Gradually

Do not start a benchmark immediately with thousands of concurrent requests. Sweep load across steps to expose breaking points:

~~~text
Concurrency
  1  -> baseline latency
  4  -> low concurrency
  8  -> moderate
 16  -> typical service load
 32  -> higher load
 64  -> stress
128  -> saturation exploration
        |
        v
Measure p50/p95/p99, throughput, errors, CPU, pool, streams
~~~

Levels 1, 4, 8, 16, 32, 64, 128 are examples only. Pick levels matching your application's actual in-flight counts and environment capacity. You may use **closed-loop** load (each worker sends a new request after the previous completes) or **open-loop** load (requests arrive at an independent arrival rate). Both models answer different questions.

### Closed-Loop and Coordinated Omission

In closed-loop, when the server slows down, workers emit fewer requests. A benchmark may report lower latency for sent requests than users would experience in a fixed-arrival-rate system. This is a form of coordinated omission.

If production receives requests at a roughly fixed arrival rate, add an open-loop load test and use tools/setups capable of recording wait times from when requests **should** have been issued. Never rely on blocking workers alone to simulate all workloads.

## 10. Choosing Metrics for Comparison

Record at minimum:

| Metric | Meaning |
| --- | --- |
| Requests completed/sec | Actual throughput |
| p50 latency | Typical experience |
| p95 latency | Latency of slower request cohort |
| p99 latency | Tail latency |
| Error/timeout rate | Reliability under rising load |
| Active TCP connections | Sockets currently in use |
| Idle connections | Reuse readiness |
| Pending connection acquires | Pool pressure |
| Active HTTP/2 streams | Multiplexed concurrency |
| Pending stream/request queue | Waiting due to stream limits/transport |
| TLS handshake count/time | Secure connection setup cost |
| Bytes/request | Payload/compression effect |
| Client CPU, heap, thread count | Client-side cost |
| Server CPU, queue, memory | Server-side bottleneck |
| TCP retransmits/resets | Network impact |
| Negotiated protocol | Actual HTTP/1.1 vs HTTP/2 |

### Do Not Look Only at Average Throughput

Two configurations can both achieve 10,000 requests/s, yet one has p99 of 80 ms while the other has p99 of 2 seconds and rising timeouts. If the SLO requires 99% of requests under 300 ms, the second configuration cannot be deemed better just for higher raw throughput.

### Measure Exact Latency Boundaries

- **Client end-to-end latency:** from application call start until the response body is consumed/validated.
- **Time to first byte/headers:** from send until response headers arrive.
- **Body completion time:** from header receipt until body finishes.
- **Pool wait/acquire latency:** time waiting for a connection or stream capacity.
- **Server processing time:** measured at the server when separating network from application work.
- **Overall operation latency:** includes retries/backoff/fallback if that represents caller experience.

Never compare time-to-headers p95 on one side against full-body-completion p95 on the other.

## 11. Controlling Variables in Benchmarks

To compare HTTP/1.1 against HTTP/2, hold these factors identical:

1. **Same endpoint and server build:** do not change server code between runs.
2. **Same payload:** response body, request body, and content encoding.
3. **Same network path:** same host/region/proxy/TLS termination.
4. **Same TLS policy:** cipher suites, cert chain, resumption, and trust config.
5. **Same keep-alive strategy:** avoid opening a new connection per request on one side only.
6. **Same concurrency and request arrival model:** never compare 50 workers against 50,000 RPS.
7. **Same client library/runtime:** when comparing protocols; separate experiments if comparing libraries.
8. **Warm-up before measuring:** JIT, connection pools, DNS, and TLS sessions.
9. **Record negotiated protocol:** HTTP/2 requests may fall back to HTTP/1.1.
10. **Run multiple rounds:** reverse order or alternate protocols to minimize thermal/CPU/background-load bias.
11. **Do not co-locate load generator and server when measuring real capacity:** if forced local, note clearly that it is a micro/integration benchmark only.
12. **Save configs and raw results:** protocol, concurrency, payload, JDK/library/server versions, p95/p99, and errors.

### Warm Connections and Cold Connections Are Two Separate Experiments

- **Warm:** connection already open, TLS handshaked, pool populated; measures exchange and body.
- **Cold:** new connection; DNS/TCP/TLS setup included in latency.
- **Mixed:** realistic workload with a specific ratio of new/reused connections.

Never use a warm-only benchmark to predict cold-start latency; nor use new-client-per-request if production reuses a singleton client.

## 12. HTTP/2 Must Actually Be Negotiated

With HTTPS, HTTP/2 is typically negotiated via TLS ALPN. Asking for HTTP/2 on the client does not mean the server selected HTTP/2. If the server/proxy lacks support, the client may use HTTP/1.1 depending on API and runtime.

Verify:

- Does the server listener have HTTP/2 enabled?
- Does TLS ALPN advertise `h2`?
- Does the proxy/load balancer preserve HTTP/2 or terminate and forward HTTP/1.1 to backends?
- Which protocol does the client response report?
- Do dashboards/load tests group by negotiated protocol?
- Does connection coalescing or multiple origins/authorities alter connection counts?

**Do not infer from builder configuration.** In JDK, inspect `HttpResponse.version()` on every response. With Reactor Netty, check protocol/connection metrics and server access logs per version capabilities; do not assume every API exposes negotiated protocol identically.

## 13. JDK HttpClient: Requesting Protocol and Verifying Response

JDK HttpClient supports version preference via `HttpClient.Builder.version(...)`. Example:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient http1 = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpClient http2 = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .connectTimeout(Duration.ofSeconds(2))
        .build();
~~~

Use identical URIs, request headers, body handlers, and concurrency to compare. Against an HTTPS endpoint supporting ALPN, JDK can negotiate HTTP/2; otherwise it may use HTTP/1.1. Record the actual version:

~~~java
var response = http2.send(
        request, java.net.http.HttpResponse.BodyHandlers.ofString());

System.out.println("Negotiated: " + response.version());
~~~

In real benchmarks, **count the distribution** of `response.version()` across all responses, not just the first response. To compare pure protocols, exclude or report fallback requests separately.

### One Client Instance Per Scenario

Create one `HttpClient` for the HTTP/1.1 scenario and one for HTTP/2, reusing each across all requests in its scenario. Never instantiate a client per request, as that alters connection reuse and TLS handshakes.

### HTTP/2 Server Fixtures Require TLS/ALPN

JDK HttpClient can easily test HTTP/1.1 against simple local servers; testing HTTP/2 requires a server fixture supporting HTTP/2 as negotiated by the JDK client. Use an appropriate local TLS server (e.g., Jetty/Netty with HTTP/2 modules) with test certificates and trust configuration. Never use an HTTP/1.1-only WireMock and declare an HTTP/2 benchmark successful simply because the builder set `HTTP_2`.

To measure stream limit impact, configure the server fixture to advertise a specific `SETTINGS_MAX_CONCURRENT_STREAMS` (e.g., 16 or 64) and log that setting alongside connection counts. Run the same workload at concurrency below, equal to, and above the limit. Observe client queues, connection counts, and active streams to see whether the client queues or opens extra connections. This setting applies per connection/direction; never infer it as a server-wide processing limit.

## 14. JDK HttpClient: Fixed-Concurrency Benchmark Harness

The code below is a **minimal integration benchmark**, not a precise microbenchmark. It uses a fixed thread pool to bound concurrent calls, a reused `HttpClient`, and a `BodyHandler` discarding payloads after receipt to avoid retaining data in the test. It captures per-request latency, status, actual protocol, and total run throughput.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;

public class HttpProtocolBenchmark {

    record Sample(
            long latencyNanos,
            int status,
            HttpClient.Version version,
            String error) {}

    record Report(
            int requests,
            int success,
            int errors,
            double requestsPerSecond,
            long p50Micros,
            long p95Micros,
            long p99Micros,
            String negotiatedVersions) {}

    static HttpClient newClient(HttpClient.Version requestedVersion) {
        return HttpClient.newBuilder()
                .version(requestedVersion)
                .connectTimeout(Duration.ofSeconds(2))
                .build();
    }

    static Report run(
            HttpClient client,
            URI uri,
            int concurrency,
            int totalRequests) throws Exception {

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        ExecutorService workers =
                Executors.newFixedThreadPool(concurrency);

        try {
            List<Callable<Sample>> jobs = new ArrayList<>();
            for (int i = 0; i < totalRequests; i++) {
                jobs.add(() -> {
                    long start = System.nanoTime();
                    try {
                        HttpResponse<Void> response = client.send(
                                request,
                                HttpResponse.BodyHandlers.discarding());

                        return new Sample(
                                System.nanoTime() - start,
                                response.statusCode(),
                                response.version(),
                                null);
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        return new Sample(
                                System.nanoTime() - start,
                                -1, null, "INTERRUPTED");
                    } catch (IOException failure) {
                        return new Sample(
                                System.nanoTime() - start,
                                -1, null,
                                failure.getClass().getSimpleName());
                    }
                });
            }

            long wallStart = System.nanoTime();
            List<Future<Sample>> futures = workers.invokeAll(jobs);
            long wallNanos = System.nanoTime() - wallStart;

            List<Sample> samples = new ArrayList<>();
            for (Future<Sample> future : futures) {
                samples.add(future.get());
            }

            List<Long> latencies = samples.stream()
                    .map(Sample::latencyNanos)
                    .sorted()
                    .toList();

            int success = (int) samples.stream()
                    .filter(s -> s.status() >= 200 && s.status() < 300)
                    .count();

            int errors = totalRequests - success;

            String versions = samples.stream()
                    .filter(s -> s.version() != null)
                    .collect(Collectors.groupingBy(
                            s -> s.version().toString(),
                            Collectors.counting()))
                    .toString();

            double seconds = wallNanos / 1_000_000_000.0;

            return new Report(
                    samples.size(),
                    success,
                    errors,
                    samples.size() / seconds,
                    percentileMicros(latencies, 0.50),
                    percentileMicros(latencies, 0.95),
                    percentileMicros(latencies, 0.99),
                    versions);
        } finally {
            workers.shutdownNow();
            workers.awaitTermination(3, TimeUnit.SECONDS);
        }
    }

    static long percentileMicros(List<Long> sortedNanos, double p) {
        if (sortedNanos.isEmpty()) return 0;
        int index = (int) Math.ceil(p * sortedNanos.size()) - 1;
        index = Math.max(0, Math.min(index, sortedNanos.size() - 1));
        return TimeUnit.NANOSECONDS.toMicros(sortedNanos.get(index));
    }

    public static void main(String[] args) throws Exception {
        URI uri = URI.create(args[0]);
        int concurrency = Integer.parseInt(args[1]);
        int totalRequests = Integer.parseInt(args[2]);

        HttpClient h1 = newClient(HttpClient.Version.HTTP_1_1);
        HttpClient h2 = newClient(HttpClient.Version.HTTP_2);

        // Run separate warm-up before measurement; exclude from report.
        run(h1, uri, concurrency, 200);
        run(h2, uri, concurrency, 200);

        Report h1Report = run(h1, uri, concurrency, totalRequests);
        Report h2Report = run(h2, uri, concurrency, totalRequests);

        System.out.println("HTTP/1.1: " + h1Report);
        System.out.println("HTTP/2:   " + h2Report);
    }
}
~~~

### Reading the Results

- `requestsPerSecond` is the run's throughput across completed and failed requests; read it alongside success/error counts.
- p50/p95/p99 are computed from individual request durations, not just average latency.
- `negotiatedVersions` counts the version returned on each response. If H2 was configured yet many responses are `HTTP_1_1`, the measurement is not pure HTTP/2.
- `BodyHandlers.discarding()` consumes the body without retaining the payload; if real workloads decode JSON or stream files, run a dedicated body-processing benchmark.
- Both clients are created once and reused; no client is opened per request.
- Both scenarios use the same concurrency and total request count.

### Harness Limitations

- This is **closed-loop** with a fixed worker count; it does not simulate an independent arrival rate.
- A 200-request warm-up is illustrative only; choose warm-up based on your environment's JIT, TLS, and pool stabilization.
- Run multiple rounds and alternate H1/H2 order to minimize bias.
- This harness starts latency timing when a worker begins calling the client; time spent waiting in the executor queue is excluded from individual request latencies, though wall-clock throughput covers the whole run. For fixed arrival-rate workloads, use an open-loop generator.
- If the server lacks H2 support, the client may fall back; check protocol distributions before comparing.
- Do not run load generator and server on the same host when measuring true production capacity.
- For large payloads, use a bounded streaming consumer and measure full-body completion instead of `discarding`.
- If clients retry, record attempt counts separately; this basic harness does not auto-retry.
- Use an independent benchmark runner like k6/Gatling/Locust or an internal load-testing tool to verify results under open-loop traffic.

**JMH is not the default choice for measuring end-to-end HTTP over a network.** JMH suits micro-operations like serialization, mapping, or header preparation; sockets, server scheduling, TLS, network jitter, and external services require controlled integration/load benchmarks.

## 15. Run a Benchmark Matrix Instead of a Single Measurement

Do not simply run H1 at concurrency 50 and H2 at concurrency 50 and draw conclusions. Build a matrix:

| Protocol | Concurrency | Payload | Purpose |
| --- | ---: | --- | --- |
| HTTP/1.1 | 1 | 1 KB | Baseline |
| HTTP/2 | 1 | 1 KB | Protocol overhead without multiplexing |
| HTTP/1.1 | 8 | 1 KB | Low concurrency |
| HTTP/2 | 8 | 1 KB | Low-level multiplexing |
| HTTP/1.1 | 32 | 1 KB | Higher pool/connection pressure |
| HTTP/2 | 32 | 1 KB | Stream concurrency |
| HTTP/1.1 | 128 | 1 KB | Stress |
| HTTP/2 | 128 | 1 KB | Stream limit/saturation |
| HTTP/1.1 | 32 | 64 KB | Medium payload |
| HTTP/2 | 32 | 64 KB | Flow control and bandwidth |
| HTTP/1.1 | 16 | 1 MB | Large body |
| HTTP/2 | 16 | 1 MB | Stream/connection flow control |

Vary only one dimension at a time. After establishing baseline results, add experiments for mixed payloads, high latency, packet loss, server concurrency limits, and cold connections.

### Stepping Up Concurrency

~~~text
Run 1: concurrency = 1
Run 2: concurrency = 4
Run 3: concurrency = 8
Run 4: concurrency = 16
Run 5: concurrency = 32
Run 6: concurrency = 64
Run 7: concurrency = 128
        |
        v
Plot throughput and p95/p99 against concurrency
        |
        v
Identify saturation knee and SLO boundary
~~~

The critical region is the **saturation knee**: where adding concurrency yields little throughput gain while p95/p99, pending queues, or errors surge. You do not need to drive load until the server crashes to see where a configuration breaches its SLO.

## 16. Spring RestClient: Using the Same JDK Transport to Compare Protocols

If an application uses Spring RestClient and needs to compare HTTP/1.1 vs HTTP/2 on the JDK transport, configure JDK `HttpClient` per version and wrap it with `JdkClientHttpRequestFactory`.

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
class RestClientProtocolConfiguration {

    @Bean
    RestClient http1RestClient(RestClient.Builder builder) {
        HttpClient transport = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        return builder
                .baseUrl("https://api.example")
                .requestFactory(new JdkClientHttpRequestFactory(transport))
                .build();
    }

    @Bean
    RestClient http2RestClient(RestClient.Builder builder) {
        HttpClient transport = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2)
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        return builder
                .baseUrl("https://api.example")
                .requestFactory(new JdkClientHttpRequestFactory(transport))
                .build();
    }
}
~~~

This is an illustrative configuration for Spring Framework with `JdkClientHttpRequestFactory` (Spring 6+). Verify that your project's request factory and JDK runtime support the desired protocol. The H2 client still requires a compatible TLS/ALPN server.

### Conditions for a Fair RestClient Comparison

- Same Spring version, message converters, interceptors, and observation settings.
- Same body type and same measurement endpoint.
- Never let one client use JDK transport and the other Apache, then attribute differences to HTTP version.
- If the Spring request factory does not expose the negotiated version, obtain it from transport/server instrumentation or cross-check directly with the JDK client.
- Measure request factory/connection setup and body handling; do not just compare lines of config code.

## 17. Spring WebClient with Reactor Netty: Choosing HTTP Protocol

Reactor Netty supports HTTP client protocols such as `HTTP11`, `H2`, and `H2C` depending on version. For HTTPS HTTP/2, configure the transport to request H2 and let TLS ALPN negotiate with the server:

~~~java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.HttpProtocol;
import reactor.netty.http.client.HttpClient;

HttpClient h1Transport = HttpClient.create()
        .protocol(HttpProtocol.HTTP11);

HttpClient h2Transport = HttpClient.create()
        .protocol(HttpProtocol.H2);

WebClient h1Client = WebClient.builder()
        .baseUrl("https://api.example")
        .clientConnector(new ReactorClientHttpConnector(h1Transport))
        .build();

WebClient h2Client = WebClient.builder()
        .baseUrl("https://api.example")
        .clientConnector(new ReactorClientHttpConnector(h2Transport))
        .build();
~~~

The enum comes from `reactor.netty.http.HttpProtocol`. Check enum names and behavior against your pinned Reactor Netty version. `H2` is typically HTTP/2 over TLS; `H2C` is cleartext HTTP/2 and not equivalent to HTTPS + ALPN in production.

### Do Not Create a New Connector/Provider Per Request

Create the transport/client once per dependency or benchmark scenario and reuse it. Creating a dedicated `ConnectionProvider` per request spikes connections/threads uncontrollably and breaks connection-reuse measurements.

### HTTP/2 Requested When Server Lacks Support

If H2 is requested yet the endpoint fails to negotiate H2, requests may fail or fall back depending on transport/config. Record the actual negotiated protocol via client/server instrumentation; never infer it solely from calling `protocol(HttpProtocol.H2)`.

### Bounding Concurrent Exchanges in WebClient

With reactive WebClient, you can bound simultaneously subscribed operations via `flatMap(..., concurrency)`. This is an **application-layer** concurrency limit, not an HTTP/2 SETTINGS configuration:

~~~java
import java.time.Duration;
import java.util.List;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record WebSample(long elapsedNanos, int status, String error) {}

List<WebSample> runReactiveLoad(
        WebClient client, int totalRequests, int concurrency) {

    return Flux.range(0, totalRequests)
            .flatMap(index -> {
                long start = System.nanoTime();
                return client.get()
                        .uri("/bench/{id}", index)
                        .exchangeToMono(response ->
                                response.bodyToMono(String.class)
                                        .defaultIfEmpty("")
                                        .map(body -> new WebSample(
                                                System.nanoTime() - start,
                                                response.statusCode().value(),
                                                null)))
                        .onErrorResume(error -> Mono.just(
                                new WebSample(
                                        System.nanoTime() - start,
                                        -1,
                                        error.getClass().getSimpleName())));
            }, concurrency)
            .collectList()
            .block(Duration.ofMinutes(2));
}
~~~

This snippet demonstrates closed-loop reactive load: as one operation finishes, `flatMap` can subscribe to the next, keeping active operations capped at `concurrency`. `block()` runs only on the benchmark/main thread, **never** inside a Reactor event loop. It reads the body as a String so it fits small payloads only; for large files, stream into a bounded sink and measure through write/validation completion. For HTTP status tracking, the code preserves every status including 4xx/5xx; transport errors are marked `-1`.

This represents application-level concurrency and does not prove an equal number of active HTTP/2 streams. The client may queue, open extra connections, or hit peer stream caps. Read transport/server metrics for actual stream counts.

## 18. Spring Boot Observation and Reactor Netty Metrics

To interpret performance, enable observability at two layers:

**Spring HTTP client observation** describes framework-level requests/responses: method, URI template, status, and duration.

**Reactor Netty transport metrics** describe the connection pool, active/idle/pending connections, acquire times, and transport behavior when enabled.

Not every Reactor Netty version enables all metrics automatically. Verify `ConnectionProvider`/HttpClient metrics configuration and your active Micrometer registry.

JDK HttpClient provides no stable public API exposing full internal connection-pool state or active HTTP/2 stream counts. With JDK clients, combine response protocol checks, JFR/OS socket metrics, server-side stream metrics, and application-level in-flight counters. Do not rely on undocumented system properties or internal classes not guaranteed stable across JDK releases.

Metric groups to collect:

| Group | Example Data |
| --- | --- |
| HTTP exchange | Count, duration, status/outcome |
| Connection provider | Active, idle, total, pending |
| Pool acquisition | Acquire time, timeouts, rejections |
| HTTP/2 | Active streams/stream limits where exposed by transport |
| Event loop | Thread count, pending tasks, utilization |
| JVM | CPU, heap, allocation, GC pauses, direct memory |
| OS/network | Socket counts, retransmits, resets, bandwidth |
| Server | Request queue, worker utilization, CPU, response time |

### Cardinality and Tags

Use finite URI templates/operation names. Never attach productId, tenantId, requestId, or raw URL queries to metrics. When analyzing by protocol, `protocol=HTTP_1_1|HTTP_2` has low cardinality. Never use connection ID or stream ID as metric labels; those are per-connection/per-request identifiers causing high cardinality.

### Minimum Dashboard

- Throughput and error rate by protocol.
- p50/p95/p99 by concurrency level.
- Active/idle/pending connections.
- Active/pending HTTP/2 streams if available.
- Pool acquire latency/timeouts.
- Client/server CPU and GC.
- Network retransmits/resets.
- Ratio of negotiated H2 vs H1 fallbacks.

## 19. Interpreting Results: Find the Bottleneck Before Choosing a Protocol

### Case A: HTTP/2 Reduces Connections, p95 Unchanged

This can still be worthwhile: fewer sockets/TLS sessions and lower client/server resource consumption. Even if SLO latency doesn't improve, resource efficiency alone may justify it.

### Case B: HTTP/2 Boosts Throughput Yet Worsens p99

The server may be accepting more concurrent requests while queues/workers/databases saturate. Multiplexing delivers requests to the server faster without increasing backend processing capacity. Lower concurrency/bulkheads or optimize the server rather than pushing more streams.

### Case C: HTTP/2 Is Slower at Low Concurrency

Protocol/ALPN/flow-control/implementation overhead or server configuration may outweigh multiplexing gains when only a few requests are active. At low load, differences can be minor; measure warm/cold behavior and real payloads.

### Case D: HTTP/1.1 Opens More Connections Yet Achieves Lower p99

Multiple TCP connections can distribute packet loss or utilize certain server architectures better on some networks. Weigh resource cost and connection churn carefully; do not conclude H1 is universally superior.

### Case E: HTTP/2 Active Streams Are Lower Than Requested Concurrency

The peer may cap concurrent streams, client queues may throttle, or flow-control/connector backpressure may hold streams back. Inspect SETTINGS, connection count, pending acquisitions, and stream metrics—don't blindly add client worker threads.

## 20. Why Raising Concurrency Can Make Everything Worse

Concurrency masks latency while spare resources exist, yet past capacity:

- Server queues grow, raising p95/p99.
- Thread pools/database pools exhaust.
- HTTP client pool pending queues grow.
- HTTP/2 stream limits force requests to wait.
- Memory climbs from response bodies/buffers waiting on consumers.
- Retries amplify traffic and overload upstream further.
- Timeouts/cancellations add churn and cleanup work.
- TCP congestion/loss raises retransmits.

~~~text
Throughput
   ^
   |                   ________
   |               ___/
   |           ___/
   |       ___/
   |   ___/
   |__/
   +----------------------------> Concurrency
                  |
                  | saturation knee
                  v
          Latency/errors surge sharply
          Throughput stays nearly flat
~~~

Illustrative curve, not real data. Locate the saturation knee via measurement, then set concurrency limits/bulkheads **below the SLO-breach region**.

## 21. Can HTTP/2 Share One Connection Across Multiple Origins?

HTTP/2 connection coalescing can allow reusing one connection across multiple origins if authority/certificate/IP address conditions and client policies are satisfied. However, never rely on this to design security boundaries or assume every host shares connections.

In benchmarks:

- Use one fixed origin for basic protocol comparisons.
- Do not mix multiple hosts/authorities in initial tests.
- If production spans multiple hosts, build a dedicated scenario.
- Measure actual connection counts and TLS sessions.
- Ensure credentials, cookies, and authority routing never bleed across boundaries.

Some proxies/gateways terminate HTTP/2 from clients and open HTTP/1.1 or separate connections to backends. **Client ↔ proxy protocol** can differ from **proxy ↔ server protocol**. Benchmarks must specify exactly which hop is measured.

## 22. TLS, ALPN, and Cold-Start Costs

HTTP/2 over HTTPS typically uses ALPN to select `h2` or `http/1.1`. For a fair comparison:

1. Match certificate chains, TLS versions, and cipher configurations.
2. Match truststores and hostname verification.
3. Record TLS handshake counts and handshake durations where available.
4. Separate initial cold connections from warm pooled connections.
5. Keep session resumption policy identical if enabled.
6. If a proxy terminates TLS, measure client-to-proxy and proxy-to-origin separately.
7. Never disable TLS validation to boost benchmark throughput.

A warm-connection-only benchmark masks TLS costs; opening a new client per request exaggerates handshakes. Match cold/warm proportions to production workloads.

## 23. Payload and Workload Mix

Run at least three payload groups:

| Group | Example | What to Observe |
| --- | --- | --- |
| Small | JSON 0.5–2 KB | Request overhead, headers, multiplexing |
| Medium | JSON 32–128 KB | Serialization, bandwidth, buffering |
| Large | File 1–10 MB | Flow control, backpressure, memory |
| Mixed | 80% small, 15% medium, 5% large | Production-like workload |

Proportions are examples only. Measure both request bodies and response bodies; uploads and downloads exhibit different flow-control behaviors. If payloads use compression, keep `Content-Encoding` and compression levels identical, or measure compression as an independent variable.

### Do Not Use Empty Response Bodies for All Benchmarks

Empty response bodies highlight protocol/header/scheduler overhead while ignoring data transfer. If production transfers JSON or files, use realistic bodies of representative sizes and distributions.

## 24. Benchmarking with Network Latency and Packet Loss

Local loopback has near-zero latency and does not represent paths across availability zones, proxies, or cloud load balancers. After local baselines:

- Run client and server on realistic separate hosts/zones.
- Inject controlled latency to simulate RTT.
- Inject packet loss/retransmissions in a network sandbox if needed.
- Keep the load generator strong enough so it never becomes the bottleneck.
- Monitor TCP retransmits and socket states.
- Test both warm and cold connections.
- Document all network shaping parameters in the report.

HTTP/2 multiplexing cuts connection counts, yet streams share a single TCP congestion window. As packet loss rises, its impact on streams sharing a connection differs from H1 spread across multiple TCP connections. Never extrapolate WAN behavior from a lossless local test.

## 25. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming HTTP/2 is always faster | Picks wrong protocol for workload | Measure against real SLO and payloads |
| Setting `HTTP_2` in builder and assuming H2 is active | Server may fall back | Measure negotiated protocol |
| Using an HTTP/1.1-only mock server | No real H2 exercised | Use a TLS server with ALPN/H2 |
| Creating a new client per request | Destroys pool reuse, spikes handshakes | Reuse client |
| Comparing two different client libraries in a protocol test | Cannot tell what caused differences | Same library, swap protocol first |
| Comparing cold H1 against warm H2 | Biased results | Separate cold/warm, hold conditions fixed |
| Measuring average latency only | Hides tail latency | Record p50/p95/p99 |
| Measuring throughput only | Can violate SLOs | Measure error rate and p99 |
| Equating connections with streams | Miscounts concurrency | Track both separately |
| Treating `MAX_CONCURRENT_STREAMS` as server-wide limit | Mispredicts queues/capacity | Scope per connection/direction |
| Ignoring pool pending queue | Misses client-side bottleneck | Measure acquire wait and timeouts |
| Increasing concurrency without bounds | Queues, memory, and errors grow | Bulkhead/cap per SLO |
| Extrapolating WAN from local benchmarks | Misses RTT/loss/proxies | Add network shaping scenarios |
| Co-locating load generator and server | CPU contention | Separate hosts or state limitations |
| Skipping JIT/TLS/pool warm-up | Measures startup instead of steady state | Separate warm-up phase |
| Using closed-loop for open-loop workloads | Coordinated omission | Add arrival-rate tests |
| Using empty bodies only | Ignores bandwidth/flow control | Realistic payload mix |
| Skipping server CPU/queue metrics | Misattributes bottleneck to protocol | Measure both ends |
| Enabling retries without recording attempts | Masks traffic amplification | Record attempts and overall operations |

## 26. Recommended Test Matrix

| ID | Protocol | Concurrency | Payload | Condition | Assertion |
| --- | --- | ---: | --- | --- | --- |
| P01 | H1 | 1 | Small | Warm | Baseline latency |
| P02 | H2 | 1 | Small | Warm | Negotiated H2 |
| P03 | H1 | 16 | Small | Warm | Pool connections and p95 |
| P04 | H2 | 16 | Small | Warm | Active streams and p95 |
| P05 | H1 | 64 | Small | Warm | Pending acquires/errors |
| P06 | H2 | 64 | Small | Warm | Stream limit/queue |
| P07 | H1 | 32 | Medium | Warm | Throughput/CPU |
| P08 | H2 | 32 | Medium | Warm | Throughput/flow control |
| P09 | H1 | 16 | Large | Warm | Memory/body completion |
| P10 | H2 | 16 | Large | Warm | Flow-control windows |
| P11 | H1/H2 | 32 | Mixed | High RTT | Tail latency |
| P12 | H1/H2 | 32 | Mixed | Packet loss | Retransmits/errors |
| P13 | H1/H2 | 1 | Small | Cold TLS | Handshake cost |
| P14 | H1/H2 | 64 | Small | Server CPU cap | Saturation knee |
| P15 | H1/H2 | 64 | Mixed | Proxy | Per-hop negotiation |

Each run should include warm-up, a measurement window, cooldown, and multiple repetitions. Keep server build/config fixed across runs and archive raw results for comparison.

## 27. Pre-Publication Benchmark Checklist

- [ ] Server genuinely supports HTTP/1.1 and HTTP/2 on the measured endpoint.
- [ ] Negotiated protocol is recorded for every response or response distribution.
- [ ] Same client library/runtime is used when comparing protocols alone.
- [ ] Client is reused; connection reuse matches production.
- [ ] Concurrency and arrival model are identical.
- [ ] Payloads, headers, compression, and response body completion match.
- [ ] TLS/ALPN/certificate/proxy policies match.
- [ ] Warm-up is excluded from measurement.
- [ ] p50/p95/p99, throughput, errors, and timeouts are recorded.
- [ ] Active/idle/pending connections and active streams (if available) are recorded.
- [ ] Client and server CPU/memory/GC are recorded.
- [ ] Both cold and warm connection scenarios are covered.
- [ ] Small/medium/large payloads or a mixed workload are included.
- [ ] Load generator and server are not co-hosted when measuring true capacity.
- [ ] SLO compliance, saturation knee, and queue growth are checked.
- [ ] JDK, Spring, Reactor Netty, OS, server, and benchmark versions are saved.
- [ ] No dynamic IDs/connection IDs/stream IDs are used in metric labels.
- [ ] Multiple repetitions are run and checked for background-load variance.

## 28. Hands-On Exercise

**Scenario:** An integration service calls Catalog API with 300 concurrent requests during peak hours. Currently the client uses HTTP/1.1 with a 50-connection pool. As load rises, p95 jumps from 120 ms to 900 ms; pool pending acquires climb and server connection count is high. The server already supports HTTP/2, yet no benchmark exists.

**Requirements:**

1. Design an H1/H2 benchmark using the same JDK HttpClient and server endpoint.
2. Run concurrency 1, 16, 32, 64, 128, and 300.
3. Use 1 KB and 128 KB payloads.
4. Record negotiated protocol, throughput, p50/p95/p99, errors, active connections, and streams.
5. Separate cold TLS and warm keep-alive runs.
6. Locate the saturation knee and inspect server CPU/worker queues.
7. Evaluate what it means if H2 reduces connections yet p99 does not improve.
8. Propose connection/stream/concurrency limits aligned with SLOs.
9. Define a dashboard and rollback triggers if error rate spikes.
10. Write a report detailing measurement limitations and the protocol decision.

**Suggested approach:** use one client instance per protocol scenario; ensure server supports TLS/ALPN; verify response versions; keep payloads and request distributions identical. If H2 reduces sockets while server stream queues/p99 rise, cap in-flight requests or scale server capacity before raising streams. If H1 pool pending acquire is the bottleneck, evaluate pool sizing and reuse before concluding a protocol switch is required. Choose settings by SLO and capacity, never by socket count alone.

## 29. Self-Check Questions

1. How many concurrent streams can a single HTTP/2 TCP connection carry?
2. Is `SETTINGS_MAX_CONCURRENT_STREAMS` a server-wide limit?
3. Does HTTP/1.1 keep-alive mean multiple simultaneous requests on the same connection?
4. Why does HTTP/2 still suffer head-of-line blocking at the TCP layer?
5. What role does HTTP/2 flow control play?
6. How do concurrency and parallelism differ?
7. Why do 100 in-flight requests not imply 100 TCP connections?
8. Why might HTTP/2 reduce sockets without increasing throughput?
9. Does JDK HttpClient `version(HTTP_2)` guarantee every response uses HTTP/2?
10. Why must `HttpResponse.version()` be inspected?
11. How do cold connections differ from warm connections?
12. Why is measuring average latency alone insufficient?
13. What problem can closed-loop load conceal?
14. Why measure active/pending streams alongside the connection pool?
15. Can a single HTTP/2 connection be throttled by flow-control windows?
16. Why can HTTP/2 multiplexing worsen tail latency when the server is overloaded?
17. Why should you not instantiate a new `HttpClient` per request?
18. If a proxy accepts H2 while the origin accepts H1, which hop is the benchmark measuring?
19. When might H1 outperform H2 in a packet-loss environment?
20. What is the saturation knee and what is it used for?
21. Why is a local loopback benchmark insufficient for WAN workloads?
22. If H2 lowers connection count while p95/p99 stay flat, what benefit might still exist?

**Suggested answers:** (1) Up to the peer-advertised limit and implementation constraints. (2) No, typically per-connection and per-direction. (3) No; persistent connections allow reuse, not multiplexing. (4) Streams share one TCP byte stream. (5) Bounds DATA transmission so receivers control buffering. (6) Concurrency is multiple tasks making progress; parallelism is simultaneous execution. (7) H2 multiplexing or client queueing. (8) Server CPU/database may be the bottleneck. (9) No, server/ALPN may cause fallback. (10) Confirms negotiated protocol. (11) Cold pays DNS/TCP/TLS setup; warm reuses connections. (12) Hides tail latency. (13) Coordinated omission. (14) Separates pool queueing from stream limits. (15) Yes. (16) Multiplexing pushes more work into the backend simultaneously, increasing queue/flow-control contention. (17) Loses reuse and spikes handshakes/resources. (18) Client-to-proxy. (19) Multiple H1 TCP connections can partially isolate loss per flow. (20) Region where throughput flattens while latency/errors spike. (21) Lacks real RTT/loss/proxies. (22) Fewer sockets, TLS state, and lower resource usage.

## References

- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): streams, multiplexing, `SETTINGS_MAX_CONCURRENT_STREAMS`, and flow control.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): persistent connections and message semantics.
- [Oracle JDK — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): protocol preference and response version.
- [Oracle JDK — HttpResponse.version()](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html): actual HTTP version of a response.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient and request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive HTTP client and connectors.
- [Reactor Netty — HTTP Client Reference](https://projectreactor.io/docs/netty/release/reference/http-client.html): protocol, HTTP/2, connection provider, and metrics.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): metrics/observability for HTTP clients.
- [wrk2 — Constant Throughput Benchmarking](https://github.com/giltene/wrk2): open-loop/constant-throughput load and coordinated omission.
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/): HTTP client/server telemetry.

**Key takeaway:** HTTP/1.1 typically achieves concurrency via multiple keep-alive connections; HTTP/2 multiplexes many streams over fewer connections, yet still faces stream limits, flow control, TCP loss, and server capacity. A trustworthy comparison must measure **actual protocol, throughput, tail latency, errors, connections, streams, and resources on both client and server** under the same workload.
