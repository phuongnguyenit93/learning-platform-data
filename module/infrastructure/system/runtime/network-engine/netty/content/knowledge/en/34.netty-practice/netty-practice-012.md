# Setting Up Logging, Metrics, and JVM Diagnostic Tools

A Netty service can accept thousands of concurrent connections, process data across multiple handlers, and execute most of its work on a small group of EventLoops. When latency spikes, connections drop, or direct memory runs out, looking solely at error logs is rarely enough to pinpoint the cause. We need to combine contextual logs, time-comparable metrics, and JVM observability tools to answer three questions: what happened, how widespread is the impact, and which resource is bottlenecked.

This lesson focuses on a Netty client/server service using TCP or UDP. The examples use Java, SLF4J, Logback, and Micrometer; you can substitute equivalent logging or metrics libraries used by your project. JVM commands apply to HotSpot/OpenJDK; some commands and flags depend on JDK version, so check against your deployed runtime.

## 1. Three Observability Layers to Coordinate

| Layer | Question Answered | Examples in a Netty Service |
|---|---|---|
| Logs | What specific event occurred, and on which connection or request? | Connection closed, TLS handshake failed, malformed frame, timeout |
| Metrics | How frequently is it occurring, and is it trending up or down? | Active channels, byte throughput, handler latency, unwritable channels |
| Diagnostics & profiling | Which JVM component or thread is consuming or waiting on resources? | Thread dumps, GC logs, JFR, heap/direct memory, CPU profiles |

Logs help investigate individual events; metrics reveal scope and trends; profiling uncovers causes inside the process. All three layers must share common concepts such as transport, operation type, and result codes so facts can be correlated. If the system uses distributed tracing, propagate trace IDs across async boundaries and include trace IDs in logs at key processing points.

A good observability setup does not need to log every byte or emit a metric per connection. It needs to provide clear enough signals to distinguish network failures, protocol errors, EventLoop stalls, backpressure, GC, and memory exhaustion.

## 2. Setting Up Logging

### 2.1. Choosing a Backend and Log Levels

Netty uses an internal logging abstraction and integrates with SLF4J when an SLF4J backend is on the classpath. Within an application, standardize on a single facade like SLF4J and configure the backend in one place. Do not change logger factories after Netty classes have initialized.

Minimal Logback configuration example:

~~~xml
<configuration>
    <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSS} %-5level [%thread] %logger{36} - %msg%n</pattern>
        </encoder>
    </appender>

    <logger name="io.netty" level="INFO"/>
    <logger name="com.example.network" level="INFO"/>

    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
    </root>
</configuration>
~~~

In development environments, you can raise log levels for application packages or enable DEBUG for a specific component. In production, keep default levels lean and raise logs temporarily during investigation. Never leave DEBUG/TRACE enabled across all of Netty long-term without estimating volume, CPU cost, and potential data exposure.

| Level | When to Use |
|---|---|
| ERROR | Failures that break an operation or render a connection unable to continue |
| WARN | Recoverable anomalies, retries, timeouts, or suspicious configuration |
| INFO | Service lifecycle, configuration changes, key operational events |
| DEBUG | Processing details needed to investigate a flow or group of connections |
| TRACE | Very fine-grained traces; enable only short-term and narrowly scoped |

### 2.2. Contextual Logging

A useful log entry normally includes timestamp, level, component name, event name, and a set of fields with stable semantics. For Netty, helpful fields include:

- **channelId**: Netty-assigned channel identifier, convenient for linking events within a connection's lifecycle.
- **remoteAddress**: peer address when genuinely needed for connection investigation; mask or omit per privacy policy.
- **transport**: bounded values such as tcp or udp.
- **event** and **result**: event name and outcome such as connected, closed, timeout, rejected.
- **protocol** and **handler**: relevant protocol or pipeline stage.
- **traceId/requestId**: request identifier when a proper context propagation mechanism is in place.

Example logging a connection close event:

~~~java
private static final Logger log =
        LoggerFactory.getLogger(ConnectionLifecycleHandler.class);

@Override
public void channelInactive(ChannelHandlerContext ctx) throws Exception {
    log.info("event=channel_closed channelId={} remoteAddress={}",
            ctx.channel().id().asShortText(),
            ctx.channel().remoteAddress());
    super.channelInactive(ctx);
}
~~~

Log at a boundary responsible for handling errors. If an exception propagates through multiple handlers, logging a stack trace in every handler creates duplicate records for the same fault. Intermediate handlers can add context or forward the exception; the terminal boundary decides whether to log, close the channel, or return an error to the caller.

Never log arbitrary payloads. Network traffic can contain passwords, tokens, cookies, personal data, or crafted content meant to break log viewers. When protocol inspection is necessary, log only metadata, lengths, frame types, and sanitized excerpts in controlled environments. Never log TLS keys, auth secrets, or sensitive headers in full.

### 2.3. Caution with MDC in Asynchronous Processing

MDC in many logging backends relies on ThreadLocal. In Netty, a request can hop across threads when moving from an EventLoop to a worker pool and back. Setting MDC on the receiving thread does not guarantee the value will exist on the next thread; one thread also serves many channels over time.

For connection-scoped metadata, store lifecycle-managed metadata in a Channel Attribute:

~~~java
static final AttributeKey<String> CONNECTION_ID =
        AttributeKey.valueOf("connectionId");

channel.attr(CONNECTION_ID).set(connectionId);
~~~

For per-request data, carry it inside the message/context or use your tracing framework's context propagation. If manually setting MDC around a block of work, always restore or clear it in finally. Never store a request ID at the channel level for a protocol multiplexing concurrent requests, because requests will overwrite each other's context.

### 2.4. Using LoggingHandler Within Proper Scope

Netty provides **LoggingHandler** to inspect channel and pipeline events:

~~~java
pipeline.addLast("diagnosticLogger",
        new LoggingHandler(LogLevel.DEBUG));
~~~

This is a useful tool when inspecting handler ordering, active/inactive events, reads/writes, or pipeline errors. However, verbose levels can dump ByteBuf contents as hex dumps. Only add this handler to pipelines under investigation, in appropriate environments, or for a short duration. Verify data policies before enabling content logging.

Log sinks themselves can become bottlenecks. Avoid synchronous I/O, serializing large objects, or building expensive stack traces on the EventLoop per message. If using an async appender, set queue bounds, monitor dropped log counts, and define queue-full behavior. An async appender with an unbounded queue merely shifts the bottleneck elsewhere and can cause steady heap growth.

## 3. Designing Metrics for Netty

### 3.1. Choosing Signals by Lifecycle and Bottleneck

Metrics should cover both connection lifecycle and data path. The table below is a starting set; you do not need to collect every metric on day one.

| Category | Suggested Metrics | Meaning |
|---|---|---|
| Connections | netty.channels.active, opens/closes, handshake successes/failures | Detect connection leaks, churn, or TLS errors |
| Traffic | inbound/outbound bytes and messages, by transport and bounded message type | Measure throughput and load shifts |
| Latency | handler processing time, request duration, TLS handshake duration | Pinpoint stages driving up latency |
| Errors | timeouts, decode failures, write failures, connection resets | Separate application errors from transport errors |
| Backpressure | unwritable channel count, time spent unwritable, rejected messages | Identify congested outbound buffers or producers |
| EventLoop | pending tasks, task execution lag, channels assigned per loop | Detect overloaded loops or blocking tasks |
| Memory | heap, direct memory, allocator usage, GC pauses, allocation rate | Separate heap pressure from direct-buffer pressure |

For TCP, active channel counts and connection duration matter greatly. For UDP, which lacks a similar connection lifecycle, focus on datagrams received/sent, decode errors, dropped packets, and payload sizes. For TLS, track handshake latency, handshake failures, and timeouts to separate certificate issues, misconfiguration, and CPU load.

### 3.2. Registering Metrics with Micrometer

Micrometer provides a facade for exporting metrics to Prometheus or other backends. The example below registers a gauge for active channels and counters for inbound/outbound bytes:

~~~java
public final class NettyMetrics {
    private final AtomicInteger activeChannels = new AtomicInteger();
    private final Counter inboundBytes;
    private final Counter outboundBytes;

    public NettyMetrics(MeterRegistry registry) {
        Gauge.builder("netty.channels.active",
                        activeChannels, AtomicInteger::get)
                .description("Number of active Netty channels")
                .register(registry);

        inboundBytes = Counter.builder("netty.bytes")
                .tag("direction", "in")
                .register(registry);
        outboundBytes = Counter.builder("netty.bytes")
                .tag("direction", "out")
                .register(registry);
    }

    public void channelOpened() {
        activeChannels.incrementAndGet();
    }

    public void channelClosed() {
        activeChannels.decrementAndGet();
    }

    public void recordInboundBytes(long count) {
        inboundBytes.increment(count);
    }

    public void recordOutboundBytes(long count) {
        outboundBytes.increment(count);
    }
}
~~~

A handler can invoke the shared metrics instance:

~~~java
public final class TrafficMetricsHandler extends ChannelDuplexHandler {
    private final NettyMetrics metrics;

    public TrafficMetricsHandler(NettyMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        metrics.channelOpened();
        super.channelActive(ctx);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        metrics.channelClosed();
        super.channelInactive(ctx);
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg)
            throws Exception {
        metrics.recordInboundBytes(readableBytes(msg));
        super.channelRead(ctx, msg);
    }

    @Override
    public void write(ChannelHandlerContext ctx, Object msg,
                      ChannelPromise promise) throws Exception {
        metrics.recordOutboundBytes(readableBytes(msg));
        super.write(ctx, msg, promise);
    }

    private static int readableBytes(Object msg) {
        if (msg instanceof ByteBuf) {
            return ((ByteBuf) msg).readableBytes();
        }
        if (msg instanceof ByteBufHolder) {
            return ((ByteBufHolder) msg).content().readableBytes();
        }
        return 0;
    }
}
~~~

Place the handler at the position matching the question you want to measure. Placed before the decoder, byte counts reflect raw transport bytes; placed after the decoder, the handler may receive decoded objects and no longer see ByteBufs. Similarly, placement before or after an encoder changes what outbound byte counts represent. Never call retain/release inside a measurement handler; only read readableBytes and forward the message normally.

This is an illustrative example. In production code, ensure each channel increments active once and decrements active once; test both normal closes and exceptions. Register gauges once when initializing the metrics set, not per channel.

### 3.3. Measuring Latency and Errors

Use a Timer to measure operations with clear boundaries, such as request handling duration or handler execution time. For asynchronous operations, start timing when receiving the request and stop when the promise/future completes; do not stop the timer immediately after calling write if the operation is still waiting on I/O.

~~~java
Timer requestTimer = Timer.builder("netty.request.duration")
        .tag("protocol", "example")
        .register(registry);

Timer.Sample sample = Timer.start(registry);
// When request processing finishes:
sample.stop(requestTimer);
~~~

Create dedicated counters for bounded outcome categories, such as success, timeout, rejected, and decode_error. Use appropriate histograms/percentiles to observe p50, p95, and p99; averages can hide a tail of very slow requests.

### 3.4. Measuring Backpressure and EventLoop Load

Netty uses high/low write buffer watermarks to drive writable state based on pending outbound bytes. By default, when pending outbound bytes exceed the high watermark, **channel.isWritable()** returns false; when bytes fall below the low watermark, the channel can become writable again. Applications can also toggle user-defined writability, so false is not always strictly caused by the outbound buffer. Handlers can observe transitions:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {
    if (!ctx.channel().isWritable()) {
        // Increment counter or record timestamp when backpressure begins.
        // Do not log every transition at INFO level.
    }
    ctx.fireChannelWritabilityChanged();
}
~~~

When a channel is not writable, producers should throttle, pause emission, or buffer into a bounded queue. You can inspect **bytesBeforeUnwritable()** and **bytesBeforeWritable()** to see remaining headroom. Never push messages into an unbounded queue; doing so inflates heap and causes delayed failure instead of resolving congestion.

For EventLoops, monitor pending task counts and scheduling delay from submission to execution start. Some Netty implementations expose **pendingTasks()** on concrete executors; availability depends on executor type and version. If using this metric, sample periodically and confirm the API in your running Netty version. Also measure handler execution time to catch long callbacks. Never run heavy measurements or scan all channels on the EventLoop.

### 3.5. Keeping Cardinality Bounded

Metric labels must have a bounded set of values. Labels such as **channelId**, **requestId**, **userId**, peer IP, full URL, or exception messages can generate millions of time series and overwhelm the metrics backend. Keep fine-grained identifiers in logs or traces; in metrics, use only stable dimensions like transport, protocol, handler, result, and instance.

Avoid dynamically creating meters per channel. If you need per-channel visibility, use logs with channelId or a sampled tracing tool. Whenever adding a new metric, specify the operational question it answers, calculation method, unit, labels, and alert thresholds before shipping.

## 4. Diagnosing JVM and Netty

### 4.1. Enabling Baseline Signals at Startup

On JDK 9 and newer, enable unified GC logging:

~~~text
-Xlog:gc*,safepoint:file=logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Create the log directory before startup and ensure write permissions. Rotation policies must fit disk capacity and retention needs. GC logs reveal GC frequency and types, safepoint pauses, heap sizes before/after, and signs of allocation pressure.

You can add:

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=logs/
~~~

Heap dumps help investigate heap OutOfMemoryErrors, though they can be huge and contain sensitive in-memory data. Secure access permissions, disk capacity, and retention periods. Heap dumps also do not by themselves fully explain direct-memory exhaustion.

To track native memory with Native Memory Tracking (NMT), it must be enabled at JVM startup, for example:

~~~text
-XX:NativeMemoryTracking=summary
~~~

NMT carries resource overhead and does not replace Netty allocator metrics. Enable only when needed and benchmark overhead under realistic workloads.

### 4.2. Common Command-Line Tools

| Tool | Command or Action | Purpose |
|---|---|---|
| jcmd | jcmd -l | List running JVMs and PIDs |
| jcmd | jcmd <pid> VM.version and VM.flags | Inspect JVM version and startup flags |
| jcmd | jcmd <pid> Thread.print -l | Capture thread dump with lock info |
| jcmd | jcmd <pid> GC.heap_info | Inspect heap summary |
| jcmd | jcmd <pid> GC.class_histogram | Inspect instance counts and sizes by class |
| jstat | jstat -gcutil <pid> 1000 10 | Sample GC status every second, 10 times |
| jstack | jstack -l <pid> | Capture thread dump when jcmd is inconvenient |
| JFR | jcmd <pid> JFR.start ... | Record JVM events for analysis |
| JMC | Open .jfr file | Analyze CPU, allocations, GC, locks, and I/O |

Replace **<pid>** with the actual PID. Example taking three thread dumps a few seconds apart:

~~~text
jcmd <pid> Thread.print -l > thread-1.txt
jcmd <pid> Thread.print -l > thread-2.txt
jcmd <pid> Thread.print -l > thread-3.txt
~~~

A single snapshot may catch transient waiting. Comparing multiple snapshots reveals threads stuck long-term, repeating identical stacks, or contending on locks. When reading dumps, look for threads named **nioEventLoopGroup-...** or your application's custom EventLoop names. If EventLoop stacks repeatedly sit inside JDBC, synchronous HTTP clients, file I/O, sleep, or lock waits, a handler is likely blocking the loop.

**GC.class_histogram** can trigger a safepoint and impose noticeable pause overhead on large heaps. Run it only when necessary, ideally after evaluating impact. Avoid running heavy diagnostic commands continuously while a system is overloaded.

### 4.3. Recording Java Flight Recorder

JFR collects JVM events with overhead generally low enough for short-term investigations and certain always-on profiles. Example recording a 60-second profile:

~~~text
jcmd <pid> JFR.start name=NettyProfile settings=profile duration=60s filename=netty-profile.jfr
~~~

Open the file in Java Mission Control (JMC) and inspect:

- CPU usage and execution samples to find CPU-heavy methods.
- Allocations and object statistics to locate hot allocation sites.
- Garbage collection and heap summary to understand memory pressure.
- Java monitor enter, thread park, and lock contention to spot lock waits or contention.
- Socket read/write and I/O events if recorded by your JFR/runtime configuration.

JFR identifies which code paths warrant deeper inspection; it does not replace business logs or channel state metrics. When profiling in production, bound duration, choose a safe output path, and monitor resource impact.

### 4.4. Distinguishing Heap, Direct Memory, and ByteBuf

Netty commonly uses pooled allocators and may allocate ByteBufs in direct memory. Consequently, heap can still have plenty of room while the process fails direct buffer allocations. Monitor separately:

- Heap usage, allocation rate, and GC pauses from the JVM.
- Direct memory usage and the JVM's direct memory limit.
- Netty allocator metrics if the application uses PooledByteBufAllocator.
- Channel counts, traffic volume, and buffer retention time across processing stages.

Example reading the default allocator metrics when the application actually uses that allocator:

~~~java
PooledByteBufAllocatorMetric allocatorMetric =
        PooledByteBufAllocator.DEFAULT.metric();

long usedDirectMemory = allocatorMetric.usedDirectMemory();
long usedHeapMemory = allocatorMetric.usedHeapMemory();
~~~

If channels are configured with a custom allocator, measure the allocator actually in use rather than assuming DEFAULT. Some values may vary or be unavailable depending on Netty version and allocator type.

When suspecting a ByteBuf leak, enable the leak detector at an appropriate level in test environments:

~~~text
-Dio.netty.leakDetection.level=advanced
~~~

The **paranoid** level checks much more frequently and carries high overhead; use only in controlled testing. The leak detector is a diagnostic aid, not a substitute for enforcing ownership and reference counting. Audit every buffer path: who allocates, who transfers ownership, who retains, and who releases on success, exception, timeout, or cancellation.

The command **jcmd <pid> VM.native_memory summary** is only useful when NMT was enabled at startup. NMT output shows JVM native memory categories; to isolate Netty direct buffers, combine it with allocator metrics and direct memory limits like **-XX:MaxDirectMemorySize** if configured. Never raise memory limits before confirming buffers are properly released and no queue is growing unbounded.

## 5. Reading Signals by Symptom

| Symptom | Signals to Correlate | First Investigation Direction |
|---|---|---|
| High latency, low CPU | p95/p99 requests, thread dumps, EventLoop pending tasks, JFR thread park/lock | Look for synchronous I/O, locks, or long callbacks on the EventLoop |
| High CPU | CPU profile / JFR execution samples, allocation rate, throughput | Look for tight CPU loops, encode/decode, buffer copies, or excessive logging |
| Increasing GC pauses | GC logs, allocation rate, heap occupancy, JFR allocations | Look for high short-lived object churn, growing caches, or bloated queues |
| Direct memory growth or allocation failure | allocator direct usage, channel count, leak detector, NMT | Audit ByteBuf ownership, long-held buffers, and outbound queues |
| Dropping throughput, slow writes | unwritable channels, bytesBeforeWritable, write failures, queue depth | Check slow peers, watermarks, and backpressure mechanisms |
| Rising connect/TLS failures | connect errors, handshake duration/failures, timeouts, categorized exceptions | Check network, certificates, TLS settings, and CPU load |

Do not draw conclusions from a single metric. For example, low heap does not guarantee memory safety if direct memory is climbing; low CPU does not prove EventLoops are healthy if loops are blocked waiting on synchronous calls; high active channel count might be legitimate traffic or leaked unclosed connections.

## 6. Incident Investigation Workflow

1. **Define scope and timeline.** Record start time, deployed version, affected transport, error rates, and impacted client groups. Use logs and dashboards to identify the first anomaly.
2. **Correlate metrics.** Compare traffic, active channels, p95/p99 latency, error rates, backpressure, EventLoop health, and memory against normal baselines.
3. **Collect JVM evidence.** If blocked threads are suspected, take multiple thread dumps. If CPU, allocations, GC, or locks are suspected, record a short JFR. Save aligned GC logs.
4. **Isolate the pipeline stage.** Identify relevant handlers/decoders/encoders, byte measurement points, processing times, and exceptions. Verify whether blocking work runs on an EventLoop.
5. **Audit buffer ownership and backpressure.** Check channel writability, whether queues are bounded, and all ByteBuf release paths including errors/cancellations.
6. **Change one variable and re-measure.** Use the same workload or load window to compare latency, throughput, errors, GC, and direct memory. Record commands, timestamps, and outcomes so others can reproduce.

Never turn on full TRACE logging, paranoid leak detection, heap histograms, and heavy profiling simultaneously in production. Pick tools based on the hypothesis under test, bound collection duration, and monitor overhead.

## 7. Common Observability Mistakes

- **Logging every message or payload:** spikes CPU, I/O, and storage; risks leaking sensitive data. Log events and metadata selectively.
- **Putting unique IDs into metric labels:** causes high cardinality. Keep IDs in logs/traces and keep metric labels bounded.
- **Timing until write() returns instead of completion:** reports artificially low latency. With async APIs, stop timers when the future/promise completes.
- **Measuring buffers after decoders consumed them:** yields different byte counts than transport traffic. Place handlers at the exact layer you intend to measure.
- **Running heavy diagnostics on the EventLoop:** worsens the incident itself. Collect from management threads or external tools.
- **Treating heap as total memory:** misses direct and native memory. Monitor each memory pool with its corresponding tool.
- **Raising watermarks or memory limits to mask congestion:** merely delays failure. First locate producers outpacing consumers, slow peers, or unbounded queues.
- **Relying solely on MDC:** context gets lost across thread hops. Propagate context explicitly across async boundaries.

## 8. Practice Exercise

Suppose a Netty TCP server accepts requests, decodes frames, executes business logic, and writes responses. Under rising load, p99 latency climbs and direct memory grows.

**Task A — Establish Baseline Signals**

1. Configure logging with INFO default and DEBUG for the application package in development.
2. Log connect, close, timeout, and pipeline errors with channelId. Omit payloads and credentials.
3. Register an active channel gauge, inbound/outbound byte counters, and a request duration timer.
4. Add an unwritable channel count and a bounded queue depth metric.

**Task B — Collect Evidence**

1. Run steady load to record baseline throughput, p99, active channels, direct memory, and GC pauses.
2. Simulate a slow consumer to observe channels turning non-writable. Verify the producer throttles or rejects work when the queue hits its limit.
3. Capture three thread dumps while latency climbs. Check whether EventLoops are stuck in synchronous I/O, lock waits, or slow handlers.
4. Record a short JFR and inspect CPU, allocations, thread park, lock contention, and GC.
5. Enable the advanced leak detector in a test environment and verify ByteBuf release paths on decode errors and request cancellations.

**Task C — Write an Evidence-Based Summary**

Document symptoms, timestamps, before/after metrics, relevant stack traces or JFR events, root-cause hypothesis, and verification measurements. Propose concrete fixes such as moving blocking I/O to a bounded worker pool, bounding queues, fixing ByteBuf ownership, or reducing allocations. Re-run the same workload and compare p99, throughput, error rate, GC, and direct memory to verify the improvement.

## 9. Completion Criteria

- Logs are structured with enough context to link events across a channel's lifecycle without leaking sensitive payloads.
- Metrics cover connections, traffic, latency, errors, backpressure, and memory with bounded label cardinality.
- Instrumentation does not block the EventLoop, alter ByteBuf ownership, or introduce unbounded queues.
- You can capture thread dumps, GC logs, and JFR recordings to investigate a real JVM incident.
- You distinguish heap, direct memory, and native memory, and know when to use leak detection and allocator metrics.
- Incident reports clearly state evidence, hypothesis, attempted change, and verification metrics.

Completing these steps allows operations teams to connect application-layer events with channel, EventLoop, and JVM state, isolating Netty issues with verifiable data across deployments.
