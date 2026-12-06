# Distinguishing Network, CPU, GC, Event Loop, and Downstream Dependency Bottlenecks

## Lesson Objectives

When an RSocket request responds slowly, the root cause may lie on the network path, in Java code, in the garbage collector, on the event loop, or in a downstream service called by the handler. All of these can produce the same symptom—elevated latency—yet their verification and remediation differ sharply.

After this lesson, you will be able to:

- Trace the path of an RSocket request from client to handler and dependencies.
- Distinguish symptoms of network bottlenecks, CPU saturation, GC pauses, event-loop starvation, and downstream latency.
- Correlate latency, throughput, CPU, GC, thread dumps, event-loop metrics, and distributed traces.
- Use JFR, `jcmd`, GC logs, and Reactor Netty metrics to gather evidence.
- Offload blocking I/O and CPU-heavy work off the event loop properly.
- Avoid blindly increasing threads, connections, or heap before identifying the cause.
- Establish a repeatable performance investigation workflow and verify fixes afterward.

## Path of an RSocket Request

A request-response interaction can pass through several stages:

~~~mermaid
flowchart LR
    C[Client] --> N[Network / TCP / WebSocket]
    N --> E[Server event loop]
    E --> D[Decode data and metadata]
    D --> H[Spring handler]
    H --> X[CPU / business logic]
    X --> G[GC and memory allocation]
    X --> S[Downstream service / DB]
    S --> H
    H --> E
    E --> N
    N --> C
~~~

Total client-observed time can include:

- Network transit time for request and response.
- Event-loop or queue wait time.
- Payload and metadata decode/encode time.
- Business logic execution on CPU.
- Application stalls from GC pauses or safepoints.
- Waiting on databases, caches, other HTTP/RSocket services, or connection pools.

A measurement inside the handler covers only part of this path. Therefore, measure across multiple boundaries to locate where time is spent.

### Do Not Confuse Symptoms

| Symptom | Possible indication | What to verify |
|---|---|---|
| High client latency, low server handler latency | Network, proxy, client, or serialization | RTT, retransmits, client/server traces |
| Consistently high process CPU, hot methods in samples | CPU saturation | JFR execution samples, CPU profile |
| Periodic latency spikes matching GC pauses | GC or safepoints | GC logs, JFR GC events |
| Rising event-loop pending tasks, many connections slow simultaneously | Event loop overloaded or blocked | Thread dumps, event-loop metrics |
| Normal CPU/event loop while database/service wait climbs | Dependency bottleneck | Distributed traces, query/remote-service metrics |
| Throughput flat despite higher concurrency; queues and latency grow | A resource is saturated | CPU, pool wait, event loop, network, dependencies |

Never conclude from a single metric. High CPU might reflect heavy data processing or GC; high latency might stem from network issues or handlers waiting on a database. Cross-check multiple signals at the same timestamp.

## Establishing a Baseline Before Optimizing

Before changing code or settings, capture current behavior under a consistent load scenario:

- Request rate and concurrent client count.
- Request-response p50, p95, and p99 latency.
- Request-stream time-to-first-item and duration.
- Inbound/outbound payload throughput and payload sizes.
- Error, timeout, retry, and cancellation rates.
- Connection and active stream counts.
- Process/container CPU, heap, direct memory, GC pauses, and threads.
- Event-loop pending tasks and dependency wait times.

Keep inputs, client counts, warm-up duration, and measurement windows steady. Changing multiple variables at once makes it hard to identify which change actually improved results.

With RSocket, a connection can multiplex many streams. An open connection does not prove the handler can accept more requests. Similarly, do not compare two runs if one uses request-response and the other uses long-lived request-stream.

## Network Bottleneck

### Common Symptoms

A network bottleneck occurs when data spends excessive time in transit or links cannot keep up with traffic. Indicators include:

- High client latency while server handlers finish quickly.
- Rising RTT, packet retransmissions, or packet loss.
- Throughput nearing interface or link bandwidth limits.
- Increasing connection resets, timeouts, or WebSocket/TCP reconnects.
- Latency scaling proportionally with payload size.
- Cross-region services or multi-proxy paths running noticeably slower.

RSocket multiplexes many streams over one TCP connection, yet TCP remains an ordered byte stream. Packet loss can stall subsequent data on the same connection, even across unrelated business streams. RSocket-layer multiplexing does not eliminate TCP head-of-line blocking.

### How to Verify

1. Measure RTT between client and server during the incident window.
2. Check packet retransmissions, dropped packets, socket send/receive queues, and network interface errors.
3. Compare small vs. large requests to see if latency scales with byte count.
4. Compare same-region clients against cross-region clients.
5. Inspect proxies, load balancers, NATs, firewalls, and TLS termination.
6. Check DNS/TLS handshakes if slowness occurs mostly when opening new connections.

On Linux, inspect socket TCP statistics with:

~~~bash
ss -ti dst 10.0.2.15
~~~

This displays RTT, retransmissions, and TCP metrics exposed by the kernel. `ping` or `mtr` can probe the path, though ICMP may be rate-limited or prioritized differently from application traffic. Ping results do not replace measurements on live RSocket connections.

On Windows, you can start with:

~~~powershell
Get-NetTCPConnection -State Established
netstat -s
~~~

OS tools only provide a socket/network view. Correlate them with client-side latency and server-side handler latency.

### Remediation Approaches

- Trim unnecessary payload fields and avoid serializing redundant data.
- Compress when payloads are large enough that compression CPU is lower than network savings.
- Co-locate clients and services closer together when RTT dominates.
- Verify MTU, proxy timeouts, socket buffers, and network policies based on evidence.
- Use streaming to transfer data incrementally rather than buffering one oversized payload.
- Limit send rates and respect backpressure when consumers fall behind.

Do not increase event-loop threads to fix high RTT. More event loops cannot make packets cross the network faster.

## CPU Saturation

### Common Symptoms

- Process or container CPU near its limit while latency climbs.
- Throughput stalls despite adding concurrent clients.
- Runnable threads and CPU run queues grow.
- JFR highlights specific methods dominating execution samples.
- High CPU time inside JSON/CBOR codecs, compression, encryption, validation, mapping, or business algorithms.
- p95/p99 climb alongside CPU utilization; GC may appear as a secondary effect if allocation rates are high.

High CPU does not equal a blocked event loop. Long computations burn CPU; blocking calls leave the event loop waiting while CPU can stay low.

### How to Verify

Use JFR to capture an execution profile during representative load. JFR records execution samples, thread states, allocations, and JVM events; inspect recordings in Java Mission Control or JFR CLI tools.

Start a recording on a running JVM:

~~~bash
jcmd <pid> JFR.start name=RSocketProfile settings=profile duration=2m filename=rsocket-profile.jfr
~~~

Once the recording completes:

~~~bash
jfr summary rsocket-profile.jfr
jfr print --events jdk.ExecutionSample rsocket-profile.jfr
~~~

Inspect the most frequently sampled stack traces. A method appearing heavily in execution samples may be a CPU hotspot, though verify the broader context and whether it sits on the request's critical path.

In containers, check both CPU limits and CPU throttling. A process may use only part of host CPU yet still be throttled by its container quota.

### Remediation Approaches

- Eliminate duplicate work, data copying, and unnecessary object conversions.
- Pick suitable codecs; measure encode/decode time separately for large payloads.
- Cache expensive computations appropriately with explicit invalidation policies.
- Use lower-complexity algorithms if profiling exposes algorithmic hotspots.
- Cap concurrency of CPU-heavy tasks to prevent oversubscription.
- Offload long computations off the event loop onto bounded schedulers.

For CPU-bound work, use the scheduler designed for parallel computation:

~~~java
import reactor.core.scheduler.Schedulers;

Mono<Report> buildReport(ReportRequest request) {
    return Mono.fromCallable(() -> cpuHeavyReportBuilder.build(request))
        .subscribeOn(Schedulers.parallel());
}
~~~

This applies when `build()` is genuinely CPU-bound and synchronous. If the task performs blocking I/O, `Schedulers.parallel()` is not appropriate.

## GC and Memory Bottlenecks

### How GC Affects Latency

Java allocates objects for payloads, DTOs, collections, buffer wrappers, and business processing. High allocation rates force GC to run more often. Certain GC phases or safepoints pause application threads; long pauses show up as latency spikes.

Signs to watch:

- p99 spikes aligning with GC pauses or safepoints.
- GC time rising relative to application uptime.
- High allocation rates with many short-lived objects.
- Post-GC heap usage creeping upward across cycles.
- Old generation growing steadily or Full GCs occurring.
- GC thread CPU climbing while application throughput drops.

High heap usage alone does not prove GC is the bottleneck. A large heap can operate steadily with short pauses. Inspect pause duration, frequency, allocation rate, and post-GC heap trend.

### Enabling GC and Safepoint Logs

On modern JDKs, use Unified JVM Logging:

~~~bash
-Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags
~~~

Logs reveal GC type, pause durations, collection causes, heap before/after sizes, and time spent at safepoints. Tag and level syntax can be tuned as needed; avoid leaving overly verbose trace logging enabled permanently without reason.

You can also inspect JVM metrics exposed by Spring Boot Actuator/Micrometer:

- Heap and non-heap usage.
- Buffer pools, including direct buffers where supported by the runtime.
- GC count and GC time.
- Thread counts.
- CPU and process metrics.

### Distinguishing Heap from Direct Memory

Reactor Netty/Netty commonly uses pooled byte buffers and direct memory for I/O. Consequently:

- Low heap does not guarantee low total memory.
- Rising direct memory does not necessarily trigger heap GC pauses.
- Buffers held too long can grow direct memory.
- Large payloads or buffer leaks can create off-heap memory pressure.

Monitor heap, direct memory, and allocator metrics together. If a buffer leak is suspected, enable Netty leak detection or profiling in test environments before turning on costly modes in production.

### Remediation Approaches

- Reduce unnecessary allocations on hot paths.
- Avoid creating multiple copies of large payloads.
- Use streaming/backpressure instead of collecting large datasets into lists.
- Audit long-lived objects, unbounded caches, and unreleased buffers.
- Tune heap size and GC collector only after capturing pause, throughput, and footprint data.
- Never raise heap size automatically: larger heaps can lengthen collections or mask memory leaks.

GC tuning comes after confirming allocation and pauses are the primary culprit. First cut allocations and identify which objects genuinely need to remain live.

## Event-Loop Bottleneck

### What the Event Loop Does

Reactor Netty uses event loops to handle I/O and short callbacks. A small group of event-loop threads serves many connections; threads must not be held up by blocking I/O or heavy computation.

Reactor Netty defaults to a shared Event Loop Group across servers and clients within the same JVM. Default worker counts scale with visible runtime processors, subject to an implementation minimum. Because the resource is shared, blocking code on an event loop can impact numerous connections and streams.

### Signs of Event-Loop Starvation

- Many connections see rising latency at the exact same time.
- Event-loop pending tasks climb.
- Callbacks and responses stall even when CPU is well below 100%.
- Thread dumps show event-loop threads waiting on JDBC, file I/O, monitor locks, or blocking calls.
- A handler invokes `block()`, `Thread.sleep()`, `Future.get()`, or synchronous APIs on an I/O thread.
- Streams have slow consumers or callbacks doing excessive work on the event loop.

Reactor Netty exposes the metric:

```text
reactor.netty.eventloop.pending.tasks
```

This gauge tracks tasks waiting on the event loop. When using Reactor Netty builders directly, enable Micrometer integration with `.metrics(true)` and configure an appropriate registry. With Spring Boot auto-configured transports, check instrumentation behavior for your exact version instead of assuming metrics appear automatically.

### Inspecting Thread Dumps

Capture thread dumps from a running JVM:

~~~bash
jcmd <pid> Thread.print
~~~

Take multiple thread dumps spaced shortly apart during an incident. A single stack trace is only a point-in-time snapshot; seeing the same event-loop thread repeatedly stuck in a JDBC driver, file I/O, or lock across dumps is far stronger evidence.

Look for threads named after Reactor Netty/Netty event loops, such as names containing `reactor-tcp-nio`, `reactor-http-nio`, or `nioEventLoop`, depending on version and configuration.

Seeing an event-loop thread inside a JDBC driver, file I/O, `block()`, lock contention, or a long-running method strongly indicates the event loop is blocked. A `RUNNABLE` thread is not necessarily a CPU hotspot; cross-check with JFR and CPU profiles.

### Offloading Blocking I/O Properly

If a blocking API must be called, wrap it in `Mono.fromCallable` and shift subscription onto the bounded elastic scheduler:

~~~java
import reactor.core.scheduler.Schedulers;

Mono<Customer> loadCustomer(String id) {
    return Mono.fromCallable(() -> blockingCustomerRepository.findById(id))
        .subscribeOn(Schedulers.boundedElastic());
}
~~~

Place the scheduler at the blocking source. Never invoke the blocking method before building the publisher:

~~~java
// Wrong: blocking call happens immediately when the method is invoked.
Mono<Customer> wrong(String id) {
    Customer customer = blockingCustomerRepository.findById(id);
    return Mono.just(customer);
}
~~~

If a library offers a reactive/non-blocking API, prefer it. `boundedElastic` is resource-bounded; do not dump all work onto it and do not create a new scheduler per request.

In dev/test environments, consider BlockHound to detect certain blocking calls on threads marked non-blocking. It serves as an early detection aid, not a substitute for thread dumps and load tests over real transports.

For CPU-heavy work, use a CPU-bound scheduler such as `Schedulers.parallel()` or a bounded custom scheduler. Do not treat `boundedElastic` as the default for CPU computations.

### Do Not Add Event Loops Before Finding the Root Cause

Adding event-loop threads can help when existing workers are genuinely saturated with I/O, yet also increases context switching and CPU contention. If the root cause is blocking calls, extra event loops merely provide more threads to block.

Before customizing `LoopResources`, inspect pending tasks, thread dumps, CPU, connection counts, and allocated cores. When using custom resources, manage disposal with the application lifecycle and avoid accidentally creating redundant groups.

## Downstream Dependency Bottlenecks

An RSocket handler might take only milliseconds itself while spending most of its time waiting on a database, cache, HTTP service, another RSocket service, or a message broker.

### Symptoms

- Current service's CPU and event loop look relatively normal.
- Server handler latency climbs in lockstep with downstream latency.
- Distributed traces show a dependency span dominating total duration.
- Connection pools show requests waiting to acquire connections.
- Retries, timeouts, or open circuit breakers rise.
- Queue depth and consumer lag climb.
- One specific dependency runs slower than others.

### Separating Dependency Timings

Measure separately:

- Connection pool acquisition wait time.
- Connect/TLS time when establishing new connections.
- Time to send the request to the dependency and receive the response.
- Database query time.
- Retry and backoff time.
- Post-response processing time.

Do not fold connection pool wait time into remote server processing time without noting it. If a pool is exhausted, the request may not even have been sent yet.

### Example Measuring an Outbound RSocket Call

Measure latency at the remote-call boundary:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.messaging.rsocket.RSocketRequester;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

class PricingClient {

    private final RSocketRequester requester;
    private final MeterRegistry registry;

    PricingClient(
            RSocketRequester requester,
            MeterRegistry registry) {
        this.requester = requester;
        this.registry = registry;
    }

    Mono<Quote> quote(QuoteRequest request) {
        return Mono.defer(() -> {
            Timer.Sample sample = Timer.start(registry);

            return requester
                .route("pricing.quote")
                .data(request)
                .retrieveMono(Quote.class)
                .doFinally(signal -> {
                    String outcome =
                        signal == SignalType.ON_COMPLETE ? "completed" :
                        signal == SignalType.ON_ERROR ? "error" :
                        signal == SignalType.CANCEL ? "cancelled" : "other";

                    sample.stop(
                        Timer.builder("rsocket.dependency.duration")
                            .tag("dependency", "pricing")
                            .tag("outcome", outcome)
                            .register(registry)
                    );
                });
        });
    }
}
~~~

This timer measures from publisher subscription to terminal signal. It includes waiting for the remote RSocket call's response, without automatically splitting network time, remote handler time, and remote dependencies. Splitting those segments requires tracing across both services or server-side handler instrumentation.

Never place dynamic URLs, user IDs, request IDs, or exception messages into metric tags. Use traces/spans to inspect individual requests.

### Remediation Approaches

- Optimize queries and indexes if the database is the bottleneck.
- Size pools to actual dependency capacity rather than increasing them indefinitely.
- Enforce SLA-aligned timeouts and overall request deadlines.
- Use bounded retries with backoff and jitter; do not retry non-recoverable errors.
- Apply circuit breakers/bulkheads to isolate slow dependencies.
- Cache suitable data with explicit TTL/invalidation rules.
- Bound concurrency and queues to avoid unbounded backlogs.
- Return an async status/job ID for long-running business work instead of holding requests open indefinitely.

Retries can amplify incidents. If a dependency is already overloaded, concurrent caller retries drive load even higher. Monitor retry rates alongside dependency latency and error rates.

## Combining Metrics and Tools

Spring Boot Actuator/Micrometer exposes baseline JVM and process metrics such as CPU, GC, heap, threads, and buffer pools. Reactor Netty exposes transport metrics when instrumentation is enabled and wired to a registry.

| Area | Metrics/evidence | Tools |
|---|---|---|
| Network | RTT, retransmits, resets, bytes, socket queues | `ss`, `netstat`, packet capture, network telemetry |
| CPU | Process/container CPU, execution samples, runnable threads | JFR, profilers, container metrics |
| GC | Pause duration, GC count/time, allocations, post-GC heap | GC logs, JFR, Actuator |
| Event loop | Pending tasks, thread stacks, callback delays | Reactor Netty metrics, `jcmd Thread.print`, JFR |
| Dependencies | Client spans, pool wait, query time, retries | Distributed tracing, dependency metrics |
| Off-heap memory | Direct buffer usage, allocator metrics | Micrometer, Reactor Netty/Netty metrics |

Useful Reactor Netty metrics depending on transport/version:

- `reactor.netty.eventloop.pending.tasks`: tasks queued on the event loop.
- `reactor.netty.bytebuf.allocator.active.direct.memory`: direct memory currently used by the allocator in versions providing this meter.
- Connection provider/pending acquire metrics: wait time or requests waiting for connections when pooling is active.

Exact meter names and availability depend on Reactor Netty version and transport. Inspect the live registry meter list rather than copying names from another version's docs.

Example enabling metrics directly on Reactor Netty TCP client/server:

~~~java
import reactor.netty.tcp.TcpClient;
import reactor.netty.tcp.TcpServer;

TcpClient client = TcpClient.create()
    .host("inventory-service")
    .port(7000)
    .metrics(true);

TcpServer server = TcpServer.create()
    .metrics(true);
~~~

This illustrates the direct Reactor Netty API. In a Spring Boot application using RSocket auto-configuration, do not replace transports or spin up separate servers/clients solely to enable metrics. Check how your Spring Boot/RSocket version configures Reactor Netty and Micrometer.

## Ordered Diagnostic Workflow

Use a shared request ID across logs and traces to compare client, server handler, and dependency timings.

~~~mermaid
flowchart TD
    A[Latency rises] --> B{Is server handler also slow?}
    B -->|No| C[Check network, proxy, client, serialization]
    B -->|Yes| D{Is process/container CPU high?}
    D -->|Yes| E[JFR CPU profile, check GC and throttling]
    D -->|No| F{Do GC pauses match spikes?}
    F -->|Yes| G[Inspect GC logs, allocations, and post-GC heap]
    F -->|No| H{Event-loop pending tasks or blocked threads?}
    H -->|Yes| I[Thread dump, locate blocking calls and locks]
    H -->|No| J{Is a downstream span slow?}
    J -->|Yes| K[Measure pool, query, remote latency, and retries]
    J -->|No| L[Inspect queues, codecs, locks, and uninstrumented boundaries]
~~~

Follow in order:

1. Confirm symptoms via p95/p99, throughput, error rate, and active streams.
2. Compare client end-to-end latency against server handler latency.
3. If server handler latency is low, inspect network, proxies, clients, and encode/decode.
4. If handler latency is high, inspect CPU, GC, and the event loop.
5. Inspect traces to identify which dependency consumes time.
6. Capture JFR, GC logs, or thread dumps during the problem window.
7. Formulate a testable hypothesis.
8. Change one variable, rerun the exact load scenario, and compare.
9. Monitor errors, memory, throughput, and saturation afterward to confirm the bottleneck did not merely shift elsewhere.

## Practical Scenario: Request p99 Jumps from 80 ms to 900 ms

Suppose dashboards show request-response p99 jumped to 900 ms. Resist immediately raising connections or event-loop threads.

| Observed evidence | Provisional conclusion | Next step |
|---|---|---|
| Client p99 900 ms, server handler p99 40 ms | Delay lies outside the handler | Check RTT, proxies, serialization, and client |
| Server handler p99 900 ms, CPU 95%, JFR shows JSON mapping dominating samples | CPU hotspot | Optimize codec/mapping and re-measure |
| p99 spikes align with 700 ms GC pauses | GC/safepoints involved | Inspect allocations and post-GC heap |
| CPU 35%, event-loop pending tasks climbing, thread dump shows JDBC call on event loop | Blocked event loop | Offload blocking I/O or adopt a reactive driver |
| Handler span 850 ms, database span 820 ms | Database is the dependency bottleneck | Check query plans, locks, pool, and indexes |
| Database span low yet pool acquire wait is 500 ms | Connection pool saturated | Check pool size, connection leaks, and concurrency |

These are diagnostic hypotheses. Verify with concurrent traces, profiles, and metrics before changing configuration.

## Fixes That Often Make Things Worse

- **Adding event loops to fix blocking:** new event loops will also block while raising CPU and context switching.
- **Enlarging heap for every latency spike:** if caused by allocation churn or leaks, the problem is only delayed.
- **Increasing connection pools without bounds:** can overwhelm the database with more concurrent queries than it can serve.
- **Retrying immediately:** amplifies load against an already overloaded dependency.
- **Collecting streams into Lists:** inflates heap and allocations, forfeiting backpressure benefits.
- **Putting blocking I/O inside `map`:** callbacks can execute on event-loop threads.
- **Measuring averages instead of p95/p99:** hides slow request groups.
- **Changing multiple parameters at once:** obscures which change produced the effect.

## Checklist Before Concluding a Bottleneck

1. Have client end-to-end latency and server handler latency been separated?
2. Were request rate, payload size, and throughput measured at the same time?
3. Are RTT, retransmissions, and network queues abnormal?
4. Is process/container CPU saturated or throttled?
5. Does JFR point to CPU-heavy methods or allocation hotspots?
6. Do GC pauses and safepoints coincide with latency spikes?
7. Are post-GC heap and direct memory trending abnormally?
8. Are event-loop pending tasks increasing?
9. Do thread dumps show blocking calls or lock contention on the event loop?
10. Are dependency spans, pool waits, query latencies, or retry rates rising?
11. Have queues/backpressure and active streams been inspected?
12. After fixing, was the exact load scenario rerun to verify no new bottleneck emerged?

A slow RSocket request does not imply a slow network. Break the path into stages and correlate latency with CPU, GC, event loops, and dependencies. Use JFR for hotspots, GC logs for pauses, thread dumps and event-loop metrics for blocking, and traces for dependencies. Optimize only after evidence points to a specific cause; then rerun the identical load to verify latency improves without shifting pressure onto another component.

## References

- [Spring Boot Reference: Metrics and Micrometer](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Reactor Netty Reference Guide: TCP, event loop and metrics](https://docs.spring.io/projectreactor/reactor-netty/docs/current/reference/html/index.html)
- [Reactor Netty: Event Loop Group](https://docs.spring.io/projectreactor/reactor-netty/docs/current/reference/html/index.html)
- [Oracle JDK 21: jcmd diagnostic commands](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html)
- [Oracle JDK 21: Unified JVM Logging](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html)
- [Oracle JDK 21: jfr command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jfr.html)
- [Oracle Java Flight Recorder and Java Mission Control](https://docs.oracle.com/en/java/javase/21/troubleshoot/diagnostic-tools.html)
- [Micrometer Reference: JVM metrics and instrumentation](https://docs.micrometer.io/micrometer/reference/)
- [Project Reactor BlockHound](https://github.com/reactor/BlockHound)
