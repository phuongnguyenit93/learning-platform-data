# Measuring G1, AOT, and HTTP/3 Against Separate Goals

Java 26 includes three improvements often mentioned together when optimizing applications: G1 reduced synchronization to increase throughput, AOT cache support for any garbage collector to improve startup/warm-up, and `HttpClient` adding HTTP/3 for communication over QUIC. These three changes affect three different parts of a system. Looking only at a single “the application is faster” number makes it hard to tell which improvement delivered the result and whether it is worth keeping in production.

Measure each goal separately:

- **G1:** how much work the application processes, how latency and GC pauses change, and how much CPU GC consumes.
- **AOT:** how much faster the process becomes ready to serve traffic, and how the first request and warm-up phase improve.
- **HTTP/3:** which HTTP version requests actually use, and how response receipt and body transfer times change under identical network conditions.

JEP 522, JEP 516, and JEP 517 are integrated in JDK 26. HTTP/3 and these two runtime improvements require no preview flags. AOT cache and G1 are HotSpot features; HTTP/3 is provided through the standard Java SE 26 `java.net.http` API.

## 1. Do Not Use One Measurement for All Three Goals

Each improvement answers a different performance question. Picking the wrong metric leads to false conclusions, such as using pause times to judge G1 throughput, using steady-state throughput to judge AOT startup, or looking only at `HttpClient.version()` to claim requests used HTTP/3.

| Component | Primary Goal | Priority Metrics | Cannot Conclude Solely From |
|---|---|---|---|
| G1 – JEP 522 | Reduce synchronization overhead, increase throughput | Operations/second, p50/p95/p99 latency, GC CPU, pause distribution, allocation rate | A single GC pause or current heap usage |
| AOT – JEP 516 | Reduce startup and warm-up time | Process start → readiness, first-request latency, time to steady throughput, cache load/fallback | Execution time of one request after the app is warm |
| HTTP/3 – JEP 517 | Evaluate HTTP efficiency over QUIC/UDP | Actual protocol, time-to-headers, time-to-first-body-byte, full-body time, throughput, errors, and latency by network | Version requested on the client or a single call over a different network |

```mermaid
flowchart TB
    T[Choose measurement goal] --> G[G1: runtime performance]
    T --> A[AOT: startup and warm-up]
    T --> H[HTTP/3: network exchange]
    G --> GM[Throughput · latency · GC CPU · pauses]
    A --> AM[Readiness · first request · warm-up ramp]
    H --> HM[Actual HTTP version · TTFB · body · network errors]
    GM --> C[Compare with identical workload and environment]
    AM --> C
    HM --> C
```

## 2. Prepare a Repeatable Baseline

Before measuring, fix factors that can alter results:

- Identical application artifact, dependencies, input data, and workload.
- Identical hardware, operating system, CPU quota, memory limit, and container configuration.
- Identical JDK vendor/build when comparing two configurations of the same release; record exact versions when comparing JDK 25 against JDK 26.
- Identical `-Xms`, `-Xmx`, collector, and JVM options not belonging to the variable under test.
- Identical request count, payload, concurrency, warm-up duration, and measurement window.
- Enough repetitions to reduce the impact of JIT warm-up, filesystem page cache, DNS cache, and network jitter.

Change only one configuration group per trial. For instance, when measuring JEP 522, hold workload and heap constant and compare G1 on JDK 25 against G1 on JDK 26. When measuring AOT, hold JDK, GC, and application constant and compare cache off against cache on. When measuring HTTP/3, hold server, endpoint, payload, and network constant and compare responses that actually used HTTP/2 against responses that actually used HTTP/3.

Do not run all three changes together in the first benchmark. If you simultaneously switch collectors, enable AOT, and change HTTP protocols, aggregate results cannot identify which factor yielded gains or caused regressions.

## 3. Measuring G1: Throughput, Latency, and GC Cost

JEP 522 improves G1 by reducing synchronization between application threads and card-table refinement threads. G1 uses two card tables: application threads write to the active table while refinement threads process the other; when needed, the JVM swaps the roles of the two tables. The goal is to lower write-barrier cost and increase throughput, particularly on workloads updating many object references.

This is an internal G1 change in JDK 26. Applications need no separate API or JVM flag to enable JEP 522. When measuring, use the same G1 collector and the same reference-heavy workload across the compared JDKs.

### 3.1. Choose G1 Metrics

| Metric | Question to Answer | Measurement Source |
|---|---|---|
| Application throughput | How many requests/jobs are processed per second? | Application metrics or load test |
| Latency p50/p95/p99 | What median and tail latency do users experience? | Client or server histograms |
| GC pause distribution | How long do typical and long pauses last? | GC Unified Logging or JFR |
| GC CPU time | How much cumulative CPU does GC consume? | `MemoryMXBean.getTotalGcCpuTime()` on JDK 26; process CPU metrics |
| Allocation rate | How fast does the application create objects? | JFR or profiler |
| Heap after GC/live set | How much live data remains after collection? | GC logs, JFR, and heap metrics |
| Process CPU | How does overall CPU share change? | OS/process metrics |

Throughput should be measured at the application layer. Shorter GC pauses do not automatically mean higher throughput; conversely, throughput can rise while pause distribution stays nearly unchanged. Always inspect latency percentiles to catch cases where throughput increases while tail latency degrades.

`MemoryMXBean.getTotalGcCpuTime()` measures cumulative CPU time for GC activity per the implementation. It is not pause duration. `GarbageCollectorMXBean.getCollectionTime()` is cumulative elapsed time per collector, nor is it total GC worker CPU. Use GC logs/JFR when specific pause times are needed.

### 3.2. Enable Logs and JFR When Measuring G1

Run the application explicitly with G1 and enable GC/safepoint logging:

```bash
java \
  -Xms4g -Xmx4g \
  -XX:+UseG1GC \
  -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags \
  -jar app.jar
```

To also record JFR:

```bash
java \
  -Xms4g -Xmx4g \
  -XX:+UseG1GC \
  -XX:StartFlightRecording=filename=g1.jfr,settings=profile,dumponexit=true \
  -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags \
  -jar app.jar
```

On Windows PowerShell, keep JVM options on a single line or use the backtick character for line continuation. Enable detailed logging only during the required measurement window because logs and JFR also consume CPU, I/O, and storage.

When analyzing, check pause distribution, GC phases, collection count, heap before/after GC, allocation, and CPU. If `Merge Heap Roots` or `Scan Heap Roots` takes significant time, inspect cross-region references and remembered sets; do not automatically increase heap or region size without evidence.

### 3.3. Benchmarking JEP 522

Create at least two workloads:

1. **Reference-heavy:** updates many reference fields, such as caches, object graphs, queues, or linked data structures.
2. **Reference-light:** a production-representative workload with few reference updates or primarily primitive processing.

Measure identical request counts and durations on JDK 25/G1 and JDK 26/G1. Record throughput, p95/p99 latency, GC CPU share, pause distribution, allocation rate, and total CPU. Published benchmarks for JEP 522 show reference-heavy workloads can see roughly 5–15% throughput improvements; those numbers are tied to specific workloads and environments, not guarantees for every application.

If throughput rises without p99 latency improving, that can still be a positive outcome when the goal is processing more work. If throughput rises while p99 worsens, check CPU contention, long pauses, queueing, and concurrency levels before concluding.

## 4. Measuring AOT: Startup and Warm-Up

JEP 516 extends HotSpot's AOT cache to store objects in a GC-agnostic format, enabling the cache to work with collectors such as G1 and ZGC. The AOT cache targets reducing class/object preparation work at startup and helping applications reach steady-state operation sooner.

Do not use steady-state throughput as the primary metric for AOT. Once JIT is warm and the application runs for a long time, AOT benefits may be less apparent. Measure from process creation until readiness to serve traffic, the first request, and the throughput ramp during warm-up.

### 4.1. Distinguish Time Milestones

| Milestone | Practical Definition | Meaning |
|---|---|---|
| Process start | OS creates the Java process | Includes JVM initialization and application startup |
| Main entered | Application begins executing `main()` | Excludes JVM startup prior to `main()` |
| Ready | Health/readiness endpoint reports the app can take traffic | Appropriate milestone for deployment startup |
| First request | First business request completes | Reflects the first execution path after readiness |
| Warm-up complete | Throughput/latency reaches a defined stability band | Reflects speed to steady performance |
| Steady state | Application runs stably post warm-up | Used to verify AOT introduces no long-term regression |

To measure true startup, record the process creation timestamp outside the JVM and the timestamp when the readiness endpoint reports ready. Logging at the top of `main()` misses the time spent loading JVM classes before `main()` runs. For long-lived server applications, do not measure from command launch to process exit; measure until readiness.

### 4.2. Create AOT Configurations for Comparison

First, measure a baseline without cache:

```bash
java -XX:AOTMode=off -jar app.jar
```

Record a configuration file using a representative training workload:

```bash
java \
  -XX:AOTMode=record \
  -XX:AOTConfiguration=app.aotconfig \
  -jar app.jar
```

During the training run, send common business requests and operations. Then assemble the cache:

```bash
java \
  -XX:AOTMode=create \
  -XX:AOTConfiguration=app.aotconfig \
  -XX:AOTCacheOutput=app.aot \
  -jar app.jar
```

Measure in staging with cache loading required:

```bash
java \
  -XX:AOTMode=on \
  -XX:AOTCache=app.aot \
  -Xlog:aot \
  -jar app.jar
```

`AOTMode=on` is useful for fail-fast testing: if the cache fails to load, the JVM reports an error instead of silently running uncached. In production deployments, `AOTMode=auto` lets the JVM fall back if the cache is invalid or unavailable:

```bash
java \
  -XX:AOTMode=auto \
  -XX:AOTCache=app.aot \
  -Xlog:aot \
  -jar app.jar
```

`-Xlog:aot` is a diagnostic log, not sole proof of improvement. Use `AOTMode=on` in staging/CI to verify the cache actually loads; then measure startup/readiness and warm-up using the same workload.

### 4.3. How Mappable and Streamable Formats Affect Measurements

JDK 26 has two ways to store objects in the AOT cache:

| Format | Characteristics | Measurements to Separate |
|---|---|---|
| Mappable (GC-specific) | Can memory-map object cache into a compatible heap; fast warm start when the file is already in the filesystem page cache | Cold start and warm start, especially when cache is in vs. out of page cache |
| Streamable (GC-agnostic) | JVM reads a GC-neutral representation and materializes objects into the heap; supports different GCs | Materialization CPU, cold start, I/O overlap, and CPU headroom |

JDK 26 can pick the format heuristically based on training and heap/GC configuration. You can force streamable during cache creation with `-XX:+UnlockDiagnosticVMOptions -XX:+AOTStreamableObjects`. Do not compare a warm mappable cache against a cold streamable cache and conclude which format is faster. Record filesystem cache state and use identical conditions.

The AOT cache depends on the application, JDK release, operating system, and CPU architecture. When changing JDK, dependencies, classpath/module path, or deployment platform, regenerate the appropriate cache and re-verify with `AOTMode=on`.

### 4.4. Measuring Warm-Up by Requests

In a single run, send the same workload across consecutive time windows, such as every 10 seconds. Record throughput and p95/p99 latency per window until the stability threshold is met. Define warm-up completion beforehand, e.g., throughput varies by less than 5% across three consecutive windows and p95 stops dropping appreciably.

Also measure first-request latency after readiness. If AOT shortens readiness time while the first request remains slow, the training workload may not have covered that code path, or JIT still needs time to compile hot methods. An AOT cache does not mean every method is compiled to native code; JIT continues operating while the application runs.

## 5. Measuring HTTP/3: Verify the Actual Protocol Before Comparing

JEP 517 adds HTTP/3 to `java.net.http.HttpClient` in Java 26. HTTP/3 runs over QUIC/UDP, whereas HTTP/1.1 and HTTP/2 typically run over TCP. `HttpClient` still prefers HTTP/2 by default; HTTP/3 is selected only when the application sets the preferred version to `HttpClient.Version.HTTP_3`.

Setting HTTP/3 as the preferred version does not guarantee responses will use HTTP/3. The built-in `HttpClient` can select HTTP/2 or HTTP/1.1 depending on the server, connectivity, discovery mode, and network environment. Therefore, check `HttpResponse.version()` on each response.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_3)
        .connectTimeout(Duration.ofSeconds(5))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://example.com/health"))
        .version(HttpClient.Version.HTTP_3)
        .timeout(Duration.ofSeconds(15))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString());

System.out.println("Requested: HTTP_3");
System.out.println("Actually used: " + response.version());
System.out.println("Status: " + response.statusCode());
```

`client.version()` and `request.version()` are the requested versions; `response.version()` is the version actually used for that response. If a benchmark requires HTTP/3, count only samples with `response.version() == HttpClient.Version.HTTP_3` in the HTTP/3 group. Record fallback counts separately to understand real deployment feasibility.

## 6. Choosing the Right HTTP/3 Discovery Mode

JDK 26 provides `HttpOption.H3_DISCOVERY` and three modes:

| Mode | How HTTP/3 Is Discovered | Suitable When |
|---|---|---|
| `ANY` | Implementation-specific algorithm; typically races QUIC and TLS/TCP and uses whichever connects first | Prioritizing working connections and accepting HTTP/2 or HTTP/1.1 fallback |
| `ALT_SVC` | Discovers HTTP/3 endpoints only via the HTTP Alternative Services header | Wanting HTTP/2/HTTP/1.1 first, then trying HTTP/3 on subsequent requests after the server advertises `h3` |
| `HTTP_3_URI_ONLY` | Attempts HTTP/3 only at the exact host/port in the URI; does not use Alt-Svc | Strict HTTP/3 benchmarks or directly testing a QUIC endpoint |

Example requiring HTTP/3 only:

```java
import java.net.http.HttpOption;
import java.net.http.HttpOption.Http3DiscoveryMode;

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://example.com/api"))
        .version(HttpClient.Version.HTTP_3)
        .setOption(HttpOption.H3_DISCOVERY,
                Http3DiscoveryMode.HTTP_3_URI_ONLY)
        .GET()
        .build();
```

If the endpoint is not listening for HTTP/3/QUIC at the authority in the URI, the request fails. This mode is useful for strict benchmarks because it does not silently measure HTTP/2 instead of HTTP/3. For production applications needing broad compatibility, `ANY` or `ALT_SVC` may be more appropriate.

Conditions to check on JDK 26's built-in `HttpClient`:

- Requests must use the `https` URI scheme; HTTP/3 is not used for `http` URIs.
- HTTP/3 is not used when a proxy is selected in this implementation. With `HTTP_3_URI_ONLY`, proxy configuration can cause requests to fail.
- Firewalls, NAT, or network policies must allow UDP to the QUIC endpoint. If UDP is blocked, fallback-capable modes may use TCP; URI-only mode will fail.
- Incompatible custom `SSLContext` or `SSLParameters` can cause the client to throw `UnsupportedProtocolVersionException`.
- `Http3DiscoveryMode` is ignored if neither the client nor the request sets the preferred version to HTTP/3.

## 7. Measuring HTTP/3 Response Timing

A useful measurement separates response header receipt, first body byte, and reading the full body. `BodyHandlers.ofInputStream()` allows measuring body reading separately rather than only total time until a full `String` or `byte[]` is constructed.

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

static void measure(HttpClient client, URI uri) throws Exception {
    HttpRequest request = HttpRequest.newBuilder(uri)
            .version(HttpClient.Version.HTTP_3)
            .timeout(Duration.ofSeconds(30))
            .GET()
            .build();

    long start = System.nanoTime();
    HttpResponse<InputStream> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofInputStream());
    long headersReady = System.nanoTime();

    long firstByteNanos = -1;
    long bodyBytes = 0;
    try (InputStream body = response.body()) {
        int first = body.read();
        if (first >= 0) {
            firstByteNanos = System.nanoTime();
            bodyBytes = 1L + body.transferTo(OutputStream.nullOutputStream());
        }
    }
    long completed = System.nanoTime();

    System.out.println("protocol=" + response.version());
    System.out.println("status=" + response.statusCode());
    System.out.println("headers_ms=" + (headersReady - start) / 1_000_000.0);
    System.out.println("first_body_byte_ms=" +
            (firstByteNanos < 0 ? -1 : (firstByteNanos - start) / 1_000_000.0));
    System.out.println("full_body_ms=" + (completed - start) / 1_000_000.0);
    System.out.println("body_bytes=" + bodyBytes);
}
```

These checkpoints use `System.nanoTime()` because it is a monotonic clock suited to interval timing. `headers_ms` is the time until response headers and the body stream are ready; `first_body_byte_ms` is the time until the first body byte is read; `full_body_ms` is the time to finish reading the body. For empty bodies, first byte is recorded as `-1`.

Close or drain the stream to EOF after receiving the response. Never abandon the response body stream, as the request may remain incomplete and connections may not be reused properly. In high-load benchmarks, do not print each sample to the console; record to a histogram or metrics collector so logging I/O does not skew measurements.

## 8. Comparing HTTP/2 and HTTP/3 Fairly

A minimal experiment should have two client groups with identical timeout configuration and the same endpoint:

```java
HttpClient http2 = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .connectTimeout(Duration.ofSeconds(5))
        .build();

HttpClient http3 = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_3)
        .connectTimeout(Duration.ofSeconds(5))
        .build();
```

For the HTTP/3 group needing protocol verification, set `HTTP_3_URI_ONLY` on requests. For the HTTP/2 group, check `response.version()` to confirm responses were not downgraded to HTTP/1.1. If the server does not support HTTP/2 or HTTP/3, record it as ineligible for comparison rather than mixing it into another protocol's metrics.

To prevent skew:

- Use the same server, region, URI, response body, request headers, and TLS certificate.
- Use the same client host, CPU quota, DNS resolver, and firewall/network route.
- Separate cold connections from warm persistent connections; connection reuse can shift results more than the protocol itself.
- Warm up each client with the same request count before measuring steady state.
- Run with identical concurrency and request issue rate; do not let either group be bottlenecked by the client generator.
- Alternate run order or interleave both protocols to reduce time-of-day and random network effects.
- Record fallbacks, timeouts, connection errors, and retries; do not count only successful requests.
- Measure p50/p95/p99, throughput, time-to-headers, first-byte, full-body, and client/server CPU.

HTTP/3 is not guaranteed to always be faster than HTTP/2. QUIC can improve scenarios with packet loss or many concurrent streams, yet benefits depend on RTT, loss rate, server, middleboxes, congestion control, and workload. A stable LAN with small payloads may show negligible difference.

## 9. Recommended Measurement Matrix

| Run | Configuration | Workload | Concluding Metrics |
|---|---|---|---|
| G1 baseline | JDK 25 + G1, fixed heap | Reference-heavy and production workload | Throughput, p95/p99, pauses, GC CPU |
| G1 JDK 26 | JDK 26 + G1, identical heap/options | Same baseline workload | Differences in throughput, latency, GC CPU, and pauses |
| AOT off | JDK 26, `AOTMode=off` | Fresh start, readiness, first request, and warm-up | Startup, first-request latency, warm-up ramp |
| AOT on | JDK 26, valid cache and `AOTMode=on` | Same workload, same environment | Startup/warm-up delta; verify cache load |
| AOT auto | JDK 26, `AOTMode=auto` | Production configuration | Stability on missing/mismatched cache and fallback |
| HTTP/2 | `HttpClient.Version.HTTP_2` | Same endpoint/payload/concurrency | Actual version, TTFB, full body, throughput, p99 |
| HTTP/3 | `HTTP_3` + `HTTP_3_URI_ONLY` for strict measurement | Same endpoint/payload/concurrency | Actual version, TTFB, full body, throughput, p99, and QUIC errors |

Measure cold starts and warm starts separately. Measure AOT with mappable/streamable caches separately if your application has a reason to use both. Measure HTTP/3 across different network conditions if your product serves users over diverse networks; do not generalize from a single internal network.

## 10. Interpreting Results and Deployment Decisions

### G1

- Throughput increases while p95/p99 stays stable or decreases: the improvement fits the workload.
- Throughput increases while p99 increases sharply: inspect queueing, CPU contention, and long pauses.
- GC CPU drops while throughput stays flat: GC may not be the main bottleneck.
- Pauses drop while GC CPU rises: the collector may be doing more concurrent work; check CPU headroom.

### AOT

- Readiness is faster while first request is slow: the training workload may have missed the first-request code path.
- Startup is faster while warm-up is unchanged: the cache speeds up startup, yet JIT still needs time to optimize hot methods.
- Cache fails to load under `auto`: check `-Xlog:aot`, verify JDK/app/OS/CPU, and rebuild the cache; do not count fallback runs as successful AOT runs.
- Streamable cold start uses high CPU: check CPU quota and materialization cost; measure mappable warm start as well if applicable.

### HTTP/3

- Request asks for HTTP/3 but `response.version()` is HTTP/2: that is a fallback or discovery result, not an HTTP/3 sample.
- HTTP/3 improves first-byte while full-body is unchanged: gains lie in connection setup/response start rather than body throughput.
- HTTP/3 is slower on low-loss networks: check RTT, QUIC path, CPU, and connection reuse; never assume the newer protocol is always faster.
- Strict HTTP/3 errors: check UDP, HTTPS, authority/port, proxy, and SSL configuration before blaming the server.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using GC pauses to judge G1 throughput | Ignores CPU cost and application work | Measure throughput, latency, GC CPU, and pauses together |
| Treating `getCollectionTime()` as total GC CPU | Confuses elapsed time with multi-thread cumulative CPU | Use `getTotalGcCpuTime()` and GC logs as appropriate |
| Measuring AOT with a single post-warm-up request | Misses startup/warm-up | Measure process start, readiness, first request, and warm-up ramp |
| Measuring AOT when the cache failed to load | Results are confused with baseline | Verify with `AOTMode=on` and `-Xlog:aot` in staging |
| Comparing cold cache against warm cache | Filesystem page cache skews results | Separate cold/warm runs and record conditions |
| Assuming preferred HTTP/3 equals actual HTTP/3 | HTTP/2/1.1 fallbacks are miscounted | Check `HttpResponse.version()` |
| Using a proxy when benchmarking HTTP/3 with built-in client | HTTP/3 is bypassed or strict mode fails | Verify a direct route or note proxy as a deployment constraint |
| Mixing handshake and connection reuse in one metric | Unclear if gains come from protocol or connection | Separate cold connections and warm persistent connections |
| Reporting only averages | Hides tail latency and rare errors | Report p50/p95/p99, error rate, and fallback rate |
| Changing multiple settings at once | Cannot attribute causality | Change one variable per pass and maintain a baseline |

## 12. Feature Status on JDK 26

| Improvement | JEP | Status in JDK 26 | Usage Conditions |
|---|---|---|---|
| G1 reduced synchronization | JEP 522 | Official integration in HotSpot | Use G1; no preview flag needed |
| AOT object caching with any GC | JEP 516 | Official integration in HotSpot | Create/deploy cache matching JDK, app, OS, and CPU; no preview flag needed |
| HTTP/3 for HttpClient | JEP 517 | Official Java SE 26 API | `HttpClient.Version.HTTP_3`, HTTPS, and valid QUIC network path; no preview flag needed |

JEP 522 and JEP 516 are HotSpot improvements; other runtime vendors may have distinct behaviors or options. HTTP/3 is an extension of the standard `java.net.http` API; `HttpClient.Version.HTTP_3`, `HttpOption.H3_DISCOVERY`, and `Http3DiscoveryMode` are available from JDK 26. Neither `--enable-preview` nor an incubator module is needed for these three topics.

## 13. Checklist Before Finalizing Benchmark Results

- [ ] Clearly defined whether measuring GC throughput, AOT startup, or HTTP/3 performance.
- [ ] Baseline established and only one configuration group changed per run.
- [ ] JDK build, hardware, CPU/memory quota, workload, and data fixed.
- [ ] G1: collected throughput, latency percentiles, GC CPU, pause distribution, and allocation rate.
- [ ] AOT: verified cache load, measured process start → readiness, first request, and warm-up ramp.
- [ ] AOT: separated cold/warm filesystem cache and recorded mappable/streamable format.
- [ ] HTTP/3: checked `HttpResponse.version()` for every sample.
- [ ] HTTP/3: measured HTTPS, QUIC/UDP, same endpoint, same payload, and same concurrency.
- [ ] HTTP/3: separated time-to-headers, first body byte, full-body time, and fallback/error rate.
- [ ] Reported p50/p95/p99, throughput, error rate, and run count; never just a single mean.
- [ ] Saved command line, logs, JFR, cache artifacts, and environment metadata for reproducibility.

## References

- [JEP 522: G1 GC – Improve Throughput by Reducing Synchronization](https://openjdk.org/jeps/522)
- [JEP 516: Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516)
- [JEP 517: HTTP/3 for the HTTP Client API](https://openjdk.org/jeps/517)
- [Java SE 26 API: HttpClient](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 26 API: HttpResponse.version()](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.html#version())
- [Java SE 26 API: HttpOption.H3_DISCOVERY](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpOption.html)
- [Java SE 26 API: Http3DiscoveryMode](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpOption.Http3DiscoveryMode.html)
- [Inside Java: HTTP Client Updates in Java 26](https://inside.java/2026/03/04/jdk-26-http-client/)
- [Inside Java: Performance Improvements in JDK 26](https://inside.java/2026/06/09/jdk-26-performance-improvements/)
- [Oracle JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
