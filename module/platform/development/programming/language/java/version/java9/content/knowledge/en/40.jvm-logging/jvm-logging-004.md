# Additional Time, Thread, and Process Information in JVM Logs

A log event like "request completed" is often insufficient for incident investigation. When multiple requests execute concurrently, multiple JVMs serve the same system, or logs are processed asynchronously, you need to know **when the event occurred, in which process, on which thread, and to which request/trace it belongs**.

In Java, `java.util.logging` (JUL) provides `LogRecord` to carry log event metadata. `ProcessHandle` provides operating system process information. From these APIs, an application can build formatters or structured logs containing timestamp, process ID, thread name, thread ID, logger, level, source, and correlation ID.

This article focuses on current APIs in Java 17+, while pointing out deprecated older methods to avoid introducing them into new code.

## 1. Metadata Questions to Answer

A useful log event typically includes the following information groups:

| Group | Common fields | Purpose |
| --- | --- | --- |
| Time | `timestamp` | Identify when the event was recorded |
| Process | `pid` | Distinguish JVMs/processes on the same machine |
| Thread | `thread.name`, `thread.id` | Identify the thread emitting the log |
| Logger | `logger`, `level` | Identify the component and severity level |
| Source | `class`, `method` | Identify where the event originated |
| Request context | `requestId`, `traceId` | Correlate multiple log events belonging to the same request/trace |
| Event identity | `sequence` | Help distinguish records within a single JVM |

Not every application needs every field. Choose metadata based on operational practices and incident investigation needs; avoid logging sensitive data or information that does not serve diagnostics.

## 2. Timestamp of a Log Event

### `LogRecord.getInstant()`
Since Java 9, `LogRecord` represents the event timestamp using `java.time.Instant`. The record's constructor automatically initializes it to the current instant using the best clock available on the system. It can be read with:

~~~java
Instant eventTime = record.getInstant();
String timestamp = DateTimeFormatter.ISO_INSTANT.format(eventTime);
~~~

`Instant` represents a point on the timeline in UTC and supports nanosecond resolution. Representational resolution does not mean hardware clocks are always accurate to the nanosecond; actual precision depends on the operating system and machine clock.

Timestamps should be logged in ISO-8601 UTC format, for example:

~~~text
2026-11-06T10:15:30.123456789Z
~~~

Using UTC makes it easier to correlate logs across machines in different time zones. If a UI needs local time, convert at display time rather than storing timestamps without time zone information.

### Event time differs from formatter processing time

A handler may process a record later than when the logger created it, especially with asynchronous logging. `getInstant()` is the timestamp attached to the record; a formatter should not replace it with `Instant.now()` during formatting, as that would reflect log processing time rather than event occurrence time.

### Measuring duration with `System.nanoTime()`

Wall-clock timestamps track real time and can be adjusted. Do not subtract two `Instant` values or two epoch values to measure timeouts or exact durations within the same process.

To measure elapsed time, use `System.nanoTime()`:

~~~java
long started = System.nanoTime();
performOperation();
long elapsedNanos = System.nanoTime() - started;
long elapsedMillis = TimeUnit.NANOSECONDS.toMillis(elapsedNanos);
~~~

`nanoTime()` is a source for measuring relative intervals, not a wall-clock timestamp to log as date/time. You can log both `timestamp` and `durationNanos` if you need to know when an event occurred and how long an operation took.

## 3. Thread Name and Thread ID

### Thread name

The thread name is obtained from:

~~~java
String threadName = Thread.currentThread().getName();
~~~

Readable names help identify work pools such as `http-worker-3`, `scheduler-1`, or `request-worker-1`. Names can be set in a `ThreadFactory` when creating an executor:

~~~java
ThreadFactory factory = task -> new Thread(task, "request-worker-1");
ExecutorService executor = Executors.newFixedThreadPool(4, factory);
~~~

Thread names are observational labels. They can be changed, duplicated, or assigned defaults by the runtime; do not use thread names as unique request identifiers.

### Thread ID in LogRecord

`LogRecord.getLongThreadID()` returns the `long` thread ID of the thread where the log message originated. This API has been available since Java 16 and is preferred for current code:

~~~java
long threadId = record.getLongThreadID();
~~~

This thread ID belongs to the JVM; it is not necessarily the native thread ID displayed by the operating system. Nor does the ID replace a request ID or trace ID.

`LogRecord.getThreadID()` and `setThreadID(int)` have been deprecated since Java 16. The legacy `int` value can be synthesized and does not necessarily correspond to the actual thread ID; new code should use `getLongThreadID()` and `setLongThreadID(long)`.

### Thread ID directly from Thread

On Java 17, `Thread.getId()` may still appear in older code. From Java 19 onward, this API is deprecated and replaced by `Thread.threadId()`:

~~~java
// Java 19+
long id = Thread.currentThread().threadId();
~~~

If formatting a JUL record, `getLongThreadID()` is the direct choice because the ID was already captured by the record at creation time.

### Virtual threads

On Java 21+, virtual threads may be used for many concurrent tasks. Do not assume a request is always bound to a fixed platform thread or a unique thread name. Log request/trace IDs as separate metadata; thread names and thread IDs merely supplement execution details at the moment the log was created.

## 4. Process ID and Process Information

`ProcessHandle` was added in Java 9 to identify and query native processes. Obtain the PID of the current JVM with:

~~~java
long pid = ProcessHandle.current().pid();
~~~

The PID is a number assigned to the process by the operating system. This metadata is useful when one machine runs multiple JVMs, multiple worker processes, or multiple instances of the same service.

A PID may be reused by the operating system after a process terminates. If you need to distinguish a process across restarts, combine the PID with its start time when that information is available.

### ProcessHandle.Info

You can read a snapshot of process information:

~~~java
ProcessHandle handle = ProcessHandle.current();
ProcessHandle.Info info = handle.info();

long pid = handle.pid();
Optional<Instant> startedAt = info.startInstant();
Optional<String> command = info.command();
Optional<String> user = info.user();
~~~

Fields on `ProcessHandle.Info` return `Optional` because the operating system or access permissions may not provide the information. Always handle empty cases; do not assume every platform returns command, user, arguments, or start time.

Safe formatting example:

~~~java
String processStart = ProcessHandle.current().info()
        .startInstant()
        .map(DateTimeFormatter.ISO_INSTANT::format)
        .orElse("unavailable");
~~~

There is no need to call `ProcessHandle.allProcesses()` to log the JVM's own PID. That method creates a snapshot of visible processes and may be subject to operating system permission limits.

### Process information can be sensitive

`commandLine()`, `arguments()`, executable paths, and user names may contain sensitive data. Do not include the full command line in default logs; startup arguments sometimes contain tokens, passwords, or environment secrets. Collect them only when there is a clear operational need, with access controls and appropriate retention policies.

## 5. Metadata Available in JUL LogRecord

`java.util.logging.LogRecord` carries many useful fields:

| API | Information |
| --- | --- |
| `getInstant()` | Event timestamp |
| `getLongThreadID()` | Thread ID as a long |
| `getSequenceNumber()` | Sequence number assigned within the JVM |
| `getLoggerName()` | Logger name |
| `getLevel()` | Log level |
| `getSourceClassName()` | Source class name |
| `getSourceMethodName()` | Source method name |
| `getMessage()`, `getParameters()` | Message and parameters |
| `getThrown()` | Attached Exception/Throwable |

The sequence number typically increments as `LogRecord` instances are created within the same VM. It helps distinguish records, but it is not a global sequence, cannot be compared directly across multiple processes, and does not guarantee handler write ordering when processed asynchronously.

`getMillis()` only returns the timestamp truncated to milliseconds; use `getInstant()` when full resolution is needed. `setMillis(long)` is deprecated; use `setInstant(Instant)` when assigning a timestamp to a record.

If source class/method are not set explicitly, `LogRecord` may infer them by inspecting the call stack when the getter is first called. For handlers that hand off records to another thread, set the source before handing off if you need to preserve the exact origin site.

Once a record is passed into the logging framework, the framework owns it; do not continue modifying the record from application code.

## 6. Capturing Metadata at the Event Origin

A common bug in asynchronous logging is calling `Thread.currentThread()` inside a formatter running on a handler thread. When that happens, the log shows the logging thread rather than the thread that emitted the event.

Capture context immediately when creating the record:

- Timestamp from `LogRecord` or `Instant.now()`.
- Thread ID from `LogRecord.getLongThreadID()`.
- Thread name from `Thread.currentThread().getName()`.
- PID from `ProcessHandle.current().pid()`.
- Request/trace ID from the business context already propagated to the log site.

You can use a `LogRecord` subclass or a structured event object to carry additional fields. The example below uses a subclass to store PID, thread name, and request ID at record creation time.

## 7. Request ID and Trace ID Are Not Thread IDs

A single request may span multiple threads and multiple processes. A single thread may handle many requests over time. Therefore:

- `pid` answers which process the log came from.
- `thread.id` and `thread.name` answer which thread emitted the log.
- `requestId` correlates events of the same request.
- `traceId` correlates spans or service calls in a distributed trace.

If using `ThreadLocal` or a logging framework's MDC to hold context, you must define how context is propagated across executors, callbacks, and async stages. Context is not automatically guaranteed to cross every asynchronous boundary. Use wrappers/decorators or the framework's context propagation mechanism; always clear context where threads are reused so a subsequent request does not inherit stale data from a previous request.

With virtual threads, `ThreadLocal` has a lifetime tied to each thread, yet request/trace identity should still be modeled explicitly. Never use thread ID as a substitute key for correlation ID.

## 8. Complete Example: JUL Formatter with Time, Thread, and Process

The following program creates a JUL `LogRecord` on a thread named `request-worker-1`. The record subclass captures the PID and thread name directly in its constructor; `LogRecord` stores the long thread ID itself. The formatter outputs timestamp, PID, thread, level, logger, request ID, and source. The program then prints the process start time if provided by the operating system.

The record's timestamp is fixed in the demo to make format verification easy. In a real application, keep the default instant generated by the constructor.

Create the file `JvmLogContextDemo.java`:

~~~java
import java.lang.ProcessHandle;
import java.time.Instant;
import java.time.format.DateTimeFormatter;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.logging.Formatter;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class JvmLogContextDemo {
    private static final class ContextLogRecord extends LogRecord {
        private static final long serialVersionUID = 1L;

        private final long processId;
        private final String threadName;
        private final String requestId;

        ContextLogRecord(Level level, String message, String requestId) {
            super(level, message);
            this.processId = ProcessHandle.current().pid();
            this.threadName = Thread.currentThread().getName();
            this.requestId = requestId;
            setLoggerName("demo.request");
            setSourceClassName(JvmLogContextDemo.class.getName());
            setSourceMethodName("handleRequest");
        }

        long processId() {
            return processId;
        }

        String threadName() {
            return threadName;
        }

        String requestId() {
            return requestId;
        }
    }

    private static final class MetadataFormatter extends Formatter {
        @Override
        public String format(LogRecord record) {
            ContextLogRecord context = (ContextLogRecord) record;
            return DateTimeFormatter.ISO_INSTANT.format(record.getInstant())
                    + " pid=" + context.processId()
                    + " thread=" + context.threadName()
                    + "[" + record.getLongThreadID() + "]"
                    + " level=" + record.getLevel().getName()
                    + " logger=" + record.getLoggerName()
                    + " requestId=" + context.requestId()
                    + " source=" + record.getSourceClassName()
                    + "#" + record.getSourceMethodName()
                    + " message=" + formatMessage(record)
                    + System.lineSeparator();
        }
    }

    private static final class StdoutHandler extends Handler {
        @Override
        public void publish(LogRecord record) {
            if (isLoggable(record)) {
                System.out.print(getFormatter().format(record));
            }
        }

        @Override
        public void flush() {
            System.out.flush();
        }

        @Override
        public void close() {
            flush();
        }
    }

    public static void main(String[] args) throws Exception {
        Logger logger = Logger.getLogger("demo.request");
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);

        StdoutHandler handler = new StdoutHandler();
        handler.setLevel(Level.ALL);
        handler.setFormatter(new MetadataFormatter());
        logger.addHandler(handler);

        ExecutorService executor = Executors.newSingleThreadExecutor(task -> {
            Thread thread = new Thread(task, "request-worker-1");
            thread.setDaemon(false);
            return thread;
        });

        try {
            Future<?> logged = executor.submit(() -> {
                ContextLogRecord record = new ContextLogRecord(
                        Level.INFO, "request completed", "req-42");
                record.setInstant(
                        Instant.parse("2026-11-06T10:15:30.123456789Z"));
                logger.log(record);
            });
            logged.get(5, TimeUnit.SECONDS);
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
            logger.removeHandler(handler);
            handler.close();
        }

        ProcessHandle.Info processInfo = ProcessHandle.current().info();
        String processStart = processInfo.startInstant()
                .map(DateTimeFormatter.ISO_INSTANT::format)
                .orElse("unavailable");
        System.out.println("process-start=" + processStart);
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac --release 17 -Xlint:all JvmLogContextDemo.java
java JvmLogContextDemo
~~~

Test run output:

~~~text
2026-11-06T10:15:30.123456789Z pid=3520 thread=request-worker-1[36] level=INFO logger=demo.request requestId=req-42 source=JvmLogContextDemo#handleRequest message=request completed
process-start=2026-11-06T16:47:25.651Z
~~~

PID, thread ID, and process start time depend on the run and operating system; they will differ on another machine. The first timestamp is fixed in the demo. The remaining fields are retrieved at runtime.

The key point of this example is that thread name and PID are captured in the `ContextLogRecord` constructor. If the handler were replaced with an asynchronous handler, the formatter would still print the context of the thread that emitted the event rather than the thread draining the queue.

## 9. Structured Logging

In production, consider structured data logs, typically JSON or a stable key-value format, instead of free-form string concatenation.

An event can have a schema like this:

~~~json
{
  "timestamp": "2026-11-06T10:15:30.123456789Z",
  "level": "INFO",
  "logger": "demo.request",
  "pid": 3520,
  "thread": {
    "name": "request-worker-1",
    "id": 36
  },
  "requestId": "req-42",
  "message": "request completed"
}
~~~

This example illustrates the structure only. In real applications, use a proven JSON encoder or logging appender to properly escape characters, serialize exceptions, and handle data types. Never build JSON strings manually via concatenation because quotes, newlines, or input data can corrupt the format.

Field names should be consistent across services. For instance, standardizing on `timestamp`, `pid`, `thread.name`, `thread.id`, `request.id`, and `trace.id` makes logs much easier to filter and query.

## 10. Common Pitfalls

- **Using `LogRecord.getThreadID()`**: deprecated since Java 16; use `getLongThreadID()`.
- **Using `LogRecord.setMillis(long)`**: deprecated; use `setInstant(Instant)`.
- **Logging only milliseconds when high resolution is needed:** use `getInstant()` instead of the timestamp truncated by `getMillis()`.
- **Reading thread name inside an async formatter:** may log the wrong handler thread; capture the thread name at event creation time.
- **Treating thread ID as OS thread ID:** the ID in `LogRecord` belongs to the JVM and may not map directly to a native thread.
- **Using thread ID as request ID:** a single thread can process multiple requests; use a dedicated correlation ID.
- **Treating PID as a permanent process identifier:** the operating system can reuse PIDs; combine with start time when needed.
- **Assuming `ProcessHandle.Info` always has data:** fields are Optional and depend on platform and permissions.
- **Logging the entire command line or arguments:** may leak tokens, passwords, or sensitive data.
- **Using timestamps to measure duration:** use `System.nanoTime()` for elapsed time.
- **Assuming sequence numbers provide system-wide ordering:** sequences are meaningful only within a VM; distributed tracing requires trace/span IDs.
- **Failing to propagate context across async boundaries:** request IDs may be lost or misused; design explicit context propagation.

## 11. Implementation Checklist

1. Record event time with `Instant`; output ISO-8601 UTC.
2. Use `System.nanoTime()` for durations, timeouts, and latencies.
3. Log PID via `ProcessHandle.current().pid()` when distinguishing JVMs is needed.
4. Capture thread name and `LogRecord.getLongThreadID()` at the event origin.
5. Log logger, level, source, and exception when helpful for diagnostics.
6. Add request ID/trace ID independent of process ID and thread ID.
7. Propagate context explicitly across executors and async stages; do not assume ThreadLocal transfers automatically.
8. Handle `Optional` values from `ProcessHandle.Info` and accept unavailable data.
9. Do not log command lines, credentials, or personal data without clear purpose and authorization.
10. Use a consistent formatter or structured encoder; preserve event metadata when logs are processed asynchronously.

Time, thread, and process information place a log event into its proper execution context. `LogRecord` provides timestamp and thread ID; `ProcessHandle` provides PID and a snapshot of process info; the application supplies thread name and request/trace context at the origin. Properly distinguishing event time from processing time, thread identity from request identity, and PID from process lifetime makes JVM logs far more effective for troubleshooting and monitoring multi-threaded, multi-process systems.