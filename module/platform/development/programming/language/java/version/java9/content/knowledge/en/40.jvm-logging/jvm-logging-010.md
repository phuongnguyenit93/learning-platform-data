# Measuring Logging Overhead Before Enabling Very Verbose Levels

Enabling DEBUG, TRACE, or equivalent verbosity levels can noticeably alter JVM performance. Overhead does not come solely from writing to disk: the application must also check levels, build messages, convert objects, allocate LogRecords, capture context, queue, format, encode, and ship data to appenders or handlers.

Before enabling very verbose logging, measure on a representative workload. Separate the cost when the level is disabled, the cost of creating and dispatching a LogRecord when enabled, and then measure the actual write path to files or centralized logging systems. Use the measurements to set logger scope, duration, sampling, and storage limits.

## 1. The Cost of a Log Call

A single log call may pass through multiple steps:

1. Check the logger's level and filters.
2. Evaluate Java expressions passed as arguments.
3. Build strings, call `toString`, serialize objects, or construct stack traces.
4. Allocate a `LogRecord` or corresponding event structure.
5. Capture timestamp, thread, logger name, source class/method, and context such as trace ID.
6. Pass the record through filters and handlers/appenders.
7. Format the message, add metadata, and encode into bytes.
8. Enqueue or write synchronously to a file, console, socket, or collector.
9. Flush, rotate files, retry, or handle backpressure when the sink is slow.

A disabled level usually skips most of the logger pipeline, yet does not undo Java work already executed before the logger method is called. For example, string concatenation and object serialization are evaluated before the log method runs.

Costs to observe include:

- CPU time and throughput.
- Allocation rate and GC pressure from messages, LogRecords, context, or encoders.
- Request latency, especially p95/p99 when handlers stall.
- Events per second and bytes per second.
- Queue depth, queue wait, dropped events, or blocked callers.
- File I/O, network I/O, flushing, and rotation.
- Lock contention across threads writing to the same appender.

A log call may be very cheap when disabled yet expensive when enabled if messages include large objects or stack traces. Therefore, do not infer overhead solely from the number of log statements in source code.

## 2. Verbose Levels Differ Across APIs

Level names depend on the logging API:

| API | Common verbose levels |
|---|---|
| java.util.logging (JUL) | FINE, FINER, FINEST |
| System.Logger (Java 9+) | DEBUG, TRACE |
| SLF4J / Log4j and similar frameworks | DEBUG, TRACE |

Do not assume FINE is strictly equivalent to DEBUG or FINEST strictly equivalent to TRACE. Severity, filter hierarchies, and configuration behavior depend on the provider/framework.

Java 9 added `System.Logger` as the JDK logging facade. This API includes `TRACE`/`DEBUG` levels and overloads accepting `Supplier` to defer message construction:

~~~java
System.Logger logger = System.getLogger(MyService.class.getName());

logger.log(
        System.Logger.Level.TRACE,
        () -> buildExpensiveDiagnosticMessage()
);
~~~

With `java.util.logging`, you can use:

~~~java
Logger logger = Logger.getLogger(MyService.class.getName());

logger.fine(() -> buildExpensiveDiagnosticMessage());
~~~

The `Supplier` is invoked only when the corresponding level is enabled and the event is loggable. This avoids constructing expensive messages while verbose logging is disabled.

## 3. Avoiding Message Construction Before Level Checks

The following eager pattern still builds the string even when `FINE` is disabled:

~~~java
logger.fine("request=" + buildExpensiveMessage(request));
~~~

String concatenation and `buildExpensiveMessage` run before the logger checks its level. If `buildExpensiveMessage` reads many fields, serializes objects, or generates a stack trace, the application still pays that cost.

There are two common ways to defer work:

**Logger Supplier**

~~~java
logger.fine(() -> "request=" + buildExpensiveMessage(request));
~~~

**Checking the level before computing**

~~~java
if (logger.isLoggable(Level.FINE)) {
    logger.fine("request=" + buildExpensiveMessage(request));
}
~~~

A `Supplier` is usually cleaner when the logger supports that overload. An explicit guard is helpful when one block computes several expensive values or executes multiple log calls under the same condition.

Parameterized logging also avoids formatting the message when the level is off:

~~~java
logger.log(Level.FINE, "request={0}, status={1}", new Object[] {
        requestId, status
});
~~~

However, expressions constructing arguments are still evaluated before the call. For example, `logger.debug("payload={}", serialize(payload))` still serializes `payload` even if DEBUG is disabled. To defer the computation itself, use a `Supplier` or a guard.

## 4. Do Not Turn Level Checks into Repeated Work

If logging a cheap literal string, calling the logger directly is usually sufficient:

~~~java
logger.fine("cache lookup completed");
~~~

If constructing a complex message, use a `Supplier`:

~~~java
logger.fine(() -> describeCacheState(cache));
~~~

If a block constructs several expensive values:

~~~java
if (logger.isLoggable(Level.FINER)) {
    String index = buildIndexDump(indexState);
    String queryPlan = explainQuery(query);
    logger.finer("index=" + index + ", plan=" + queryPlan);
}
~~~

There is no need to wrap every `Supplier` call in `isLoggable`; the level check already happens inside the logger. Redundant guards clutter code and perform an unnecessary extra check.

Note that creating a lambda/`Supplier` can also carry a small cost. The JVM often optimizes non-capturing lambdas, yet you should not assume every case is zero-cost. Benchmark the actual patterns used.

## 5. Commonly Overlooked Cost Sources

### Object conversion and serialization

An object's `toString` may traverse large graphs, query data, or allocate many strings. JSON serialization can create temporary buffers and strings. Do not log entire objects simply because TRACE is enabled.

### Stack traces

Constructing a `Throwable` to capture a stack trace can be expensive in CPU and allocations. Writing the same stack trace for thousands of failing requests can generate huge log volume. Use sampling, rate limiting, or log once per error type where appropriate.

### Context and caller location

MDC/thread context, trace ID, thread name, source class/method, and caller inference must be collected or copied. Some frameworks inspect the call stack to locate the caller; cost depends on implementation and configuration.

### Formatting and encoding

Message templates, timestamp formatting, JSON layouts, escaping, charset encoding, and metadata consume CPU. Complex formats and numerous fields increase both CPU time and event byte size.

### I/O and flushing

Writing to console, files, sockets, or collectors can block. Flushing too frequently undermines batching. File rotation, DNS, TLS, network congestion, or a slow collector can cause steep latency spikes.

### Queues and async logging

Async appenders move part of the work off application threads, yet do not eliminate the cost. The application still builds events and enqueues them; background threads still format and write. When the queue fills up, the framework may block callers, drop events, or apply another policy. Large queues also retain many objects on the heap and can increase GC work.

Exact behavior depends on the framework and configuration. Check queue-full policies, discarding, blocking, batching, and shutdown flushing before turning on TRACE.

## 6. Measuring Layer by Layer to Locate Overhead

A measurement plan should isolate the following cases:

| Case | Goal |
|---|---|
| Level off, eager message | Measure work still happening before the logger |
| Level off, Supplier | Measure early-exit log path and Supplier overhead |
| Level on, discarding handler | Measure logger, LogRecord, filtering, and dispatch |
| Level on, real formatter | Measure formatting and encoding |
| Level on, real file/network appender | Measure I/O, queueing, flushing, and backpressure |
| Multi-threaded workload | Measure contention, throughput, and tail latency |

Do not compare a case writing to console against a case using a discarding handler and conclude the difference is purely the log level. Keep workload, JVM, inputs, thread count, and sink equivalent when comparing.

### Estimating log data volume

Rough calculation:

~~~text
log bytes/second = events/second * average bytes/event
daily bytes = log bytes/second * 86,400
~~~

For example, 2,000 events/second averaging 700 bytes/event:

~~~text
2,000 * 700 = 1,400,000 bytes/second
1,400,000 * 86,400 = 120,960,000,000 bytes/day
~~~

That equals roughly 121 GB/day in decimal units, excluding transport, indexing, and replication overhead. Enabling verbose logging can also enlarge average event size due to stack traces, context, or payloads.

## 7. Using JMH for Microbenchmarks

JMH is OpenJDK's benchmark harness, designed to handle warm-up, forking, measurement iterations, and common JVM benchmarking pitfalls. Do not measure a log call using a single `System.nanoTime` loop and treat the numbers as conclusive.

A proper benchmark requires:

- Warm-up so JIT compiles and stabilizes profiles.
- Multiple forks to avoid results skewed by prior JVM state.
- Multiple measurement iterations.
- Representative inputs, not constant messages easily folded by optimizations.
- Controlled sinks to prevent console/file I/O from distorting microbenchmarks.
- Allocation profiling via `-prof gc`.
- Running both level-disabled and level-enabled cases.

Example benchmark using JUL and a discarding handler. This benchmark class requires JMH (`jmh-core` and annotation processor) on the benchmark classpath; it is not a standalone Java program:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;
import java.util.concurrent.atomic.LongAdder;

import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class LoggingCostBenchmark {
    @Param({"INFO", "FINE"})
    public String threshold;

    private Logger logger;
    private DiscardHandler handler;
    private int sequence;

    @Setup(Level.Trial)
    public void setup() {
        logger = Logger.getLogger(
                "benchmark." + Thread.currentThread().getId()
        );
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.parse(threshold));

        handler = new DiscardHandler();
        handler.setLevel(Level.ALL);
        logger.addHandler(handler);
    }

    @TearDown(Level.Trial)
    public void tearDown() {
        logger.removeHandler(handler);
    }

    private String buildMessage(int id) {
        StringBuilder text = new StringBuilder(256);
        for (int i = 0; i < 16; i++) {
            text.append("request=").append(id)
                    .append(", field").append(i).append('=').append(i)
                    .append(';');
        }
        return text.toString();
    }

    @Benchmark
    public void eagerConcatenation() {
        int id = ++sequence;
        logger.fine("details=" + buildMessage(id));
    }

    @Benchmark
    public void lazySupplier() {
        int id = ++sequence;
        logger.fine(() -> "details=" + buildMessage(id));
    }

    @Benchmark
    public void guardedMessage() {
        int id = ++sequence;
        if (logger.isLoggable(Level.FINE)) {
            logger.fine("details=" + buildMessage(id));
        }
    }

    static final class DiscardHandler extends Handler {
        private final LongAdder consumedCharacters = new LongAdder();

        @Override
        public void publish(LogRecord record) {
            if (isLoggable(record)) {
                consumedCharacters.add(record.getMessage().length());
            }
        }

        @Override
        public void flush() {
        }

        @Override
        public void close() {
        }
    }
}
~~~

Run JMH with the declared forks/warm-up/measurements and attach the GC profiler:

~~~bash
java -jar target/benchmarks.jar LoggingCostBenchmark -prof gc
~~~

Reading results by threshold:

- When threshold is INFO, `eagerConcatenation` still builds the message; `Supplier` and guard skip most message construction work.
- When threshold is FINE, all three patterns build messages and dispatch events.
- `gc.alloc.rate.norm` reveals allocations per operation.
- Average time does not fully capture tail latency; use sample-time mode or load tests when p95/p99 matters.

`DiscardHandler` measures only the logger, record creation, and dispatch to a mock handler. It does not represent a real JSON formatter, file appender, network collector, or async queue.

## 8. Measuring the Real Write Path with Load Tests

After microbenchmarks, run integration workloads with production-like handlers/appenders:

1. Use identical inputs, data, request counts, and thread counts.
2. Run a baseline at the current level.
3. Enable DEBUG/TRACE strictly for the target logger/package under investigation.
4. Use the same formatter, queue, file rotation, and network destination.
5. Run long enough for queues, batching, and rotation to exhibit real behavior.
6. Compare throughput, p50/p95/p99, CPU, allocations, GC, disk/network I/O, queue depth, and dropped events.
7. Repeat to ensure results are not random variance.

Do not use console output as the sole sink for throughput benchmarks. Consoles are often slow and can serialize writers; results then mostly measure terminal/pipe throughput.

Do not write to the same file across benchmark runs if accurate comparisons are needed. Use separate files or controlled sinks, and check both size and rotation cost.

## 9. Using Java Flight Recorder to Find Hotspots

Java Flight Recorder (JFR) on modern JDKs helps inspect CPU samples, allocations, file/socket I/O, thread parking, and lock contention. JFR does not output a single number labeled "logging overhead"; you need to inspect events and stack traces during the workload window with logging enabled.

Launch the application with a recording:

~~~bash
java -XX:StartFlightRecording=filename=log-cost.jfr,settings=profile,dumponexit=true -jar application.jar
~~~

Or attach to a running JVM:

~~~bash
jcmd <pid> JFR.start name=LogCost settings=profile
jcmd <pid> JFR.dump name=LogCost filename=log-cost.jfr
jcmd <pid> JFR.stop name=LogCost
~~~

Open the recording in Java Mission Control and focus on:

- Execution samples with stacks passing through loggers, formatters, encoders, or appenders.
- Allocation hot spots such as `String`, `byte[]`, `LogRecord`, and event/context objects.
- `FileRead`/`FileWrite` and `SocketRead`/`SocketWrite` when the sink is file or network.
- `ThreadPark`, `JavaMonitorEnter`, and waits related to queues or locks.
- CPU load and GC during the same time window.

JFR carries its own overhead and profile settings can collect many events. Use short recordings with matching workloads and configurations for baseline vs. verbose runs. JFR pinpoints causes; load tests are still required to measure request latency and throughput impact.

JFR is built into modern JDKs; when operating legacy Java 9 systems, verify JFR availability and distribution terms for the exact vendor/build. Do not take a JFR command from a modern JDK as proof that every Java 9 runtime supports the same features.

## 10. Controls When Enabling Very Verbose Logging

Do not enable TRACE/FINEST across the entire JVM for long durations when only one component needs investigation. Prefer to:

- Enable only the relevant logger/package/class.
- Set a short duration and assign clear ownership for disabling it.
- Use sampling or rate limiting for high-frequency repeating events.
- Avoid logging full request bodies, object graphs, or binary payloads.
- Never log passwords, tokens, session IDs, secrets, or unnecessary personal data.
- Limit message sizes and stack trace counts.
- Verify retention, rotation, disk quotas, and ingest/indexing costs.
- Monitor queue depth, dropped events, and appender errors.
- Ensure shutdown allows sufficient time to flush queues.
- Have a fast rollback plan if latency, CPU, heap, or disk crosses thresholds.

Async logging can reduce caller I/O wait times, yet may lose events when queues fill or the JVM terminates abruptly, depending on framework policies. Choose semantics deliberately: block, drop, synchronous fallback, or caller-runs. Never trade away reliability of audit/security logs merely to shave latency.

## 11. Common Measurement Pitfalls

**Measuring only when log levels are disabled:** misses formatting, encoding, appender, and I/O costs. Always measure the enabled path too.

**Measuring with a `System.nanoTime` loop:** JIT warm-up, dead-code elimination, timer overhead, and scheduling make results unreliable. Use JMH.

**Writing to console in microbenchmarks:** the terminal/pipe frequently becomes the bottleneck and masks logger cost.

**Ignoring allocations:** two approaches may have similar latency while one allocates far more objects and triggers GC under sustained runs.

**Using constant inputs:** the JIT may fold expressions or fail to represent real data. Use mutable state and realistic data distributions.

**Looking only at averages:** p99 may spike due to full queues, flushes, or slow collectors. Measure tail latency in load tests.

**Enabling all loggers simultaneously:** makes it hard to isolate cost sources and generates unnecessary log volume. Enable in narrow scopes.

**Assuming async is free:** queueing, context copying, encoding, and background I/O still consume resources.

**Ignoring log volume:** small events at high frequency can still produce hundreds of GB per day.

**Logging sensitive data while debugging:** verbose logs may persist longer than requests and be accessible to more systems. Redact sensitive data before writing.

## 12. Decision Process Before Enabling TRACE/FINEST

- Define the investigation question and the exact logger to enable.
- Estimate event rate, average event size, and active duration.
- Check `Supplier`/guards for expensive messages.
- Run JMH to separate eager, lazy, disabled, and enabled costs.
- Run load tests with real formatters/appenders.
- Use JFR to pinpoint CPU, allocation, I/O, and contention hotspots.
- Define acceptance thresholds for p95/p99, throughput, CPU, heap, disk, and dropped events.
- Roll out as a narrow canary, monitor, then expand if within thresholds.
- Disable verbose logging once sufficient data is collected and confirm logs are stored/readable properly.
- Document the configuration, active window, data volume, and conclusions.

The goal is not to make verbose logging always cheap. The goal is to know its exact cost on real workloads, bound its scope and duration, and ensure the diagnostic value justifies the resulting CPU, allocations, I/O, and storage consumption.

## References

- [System.Logger — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/System.Logger.html)
- [java.util.logging.Logger — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.logging/java/util/logging/Logger.html)
- [Java Flight Recorder — JDK Mission Control](https://docs.oracle.com/en/java/java-components/jdk-mission-control/)
- [OpenJDK JMH project and samples](https://github.com/openjdk/jmh)
- [JEP 328 — Flight Recorder](https://openjdk.org/jeps/328)