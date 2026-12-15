# Choosing Output: stdout, stderr, or File

In the JVM, logging can be directed to standard output (`stdout`), standard error (`stderr`), or one or more log files. With the Java Logging API (`java.util.logging`, commonly called JUL), routing is performed via `Handler`: `ConsoleHandler` writes to the console using `System.err` by JUL convention, while `FileHandler` writes to files. If you want to write specifically to `System.out`, you can use `StreamHandler` with `System.out` as the output stream.

Choosing a log destination is an operational decision. Applications running in containers typically let the runtime collect stdout/stderr; services running on hosts may require file rotation and retention policies. The same record can be sent to multiple handlers, provided log levels, duplicate propagation, file write permissions, and handler lifecycles are controlled.

## Objectives

- Distinguish stdout, stderr, and file output.
- Understand the roles of `Logger`, `Handler`, `Formatter`, `Filter`, and `LogRecord` in JUL.
- Know that `ConsoleHandler` writes to stderr.
- Create a handler that writes to stdout using `StreamHandler`.
- Write logs to files using `FileHandler` and configure rotation.
- Choose a single destination or fan out the same record to multiple destinations.
- Control logger levels, handler levels, and parent handlers.
- Configure logging programmatically or via `logging.properties`.
- Understand `System.Logger` in Java 9 and its relationship with backends.
- Close handlers properly and avoid lost logs or file descriptor leaks.

## 1. The Three Output Destinations

| Destination | Common role | How to write in JUL |
| --- | --- | --- |
| `stdout` | Operational info, output collected by platform/container | `StreamHandler(System.out, formatter)` |
| `stderr` | Warnings, errors, and diagnostics | `ConsoleHandler` |
| File | Local log storage, rotation, and policy-based retention | `FileHandler` |

`stdout` and `stderr` are the two standard output streams of a process. They can be collected and redirected by a shell, service manager, IDE, or container runtime. File output is written directly to the path specified by the application or logging configuration.

No single destination is always right for every environment. Choose based on where operations collect logs, retention policies, filesystem permissions, and how the application is deployed.

## 2. Logging Architecture of java.util.logging

JUL separates where logs originate from where they are written:

- `Logger` creates a `LogRecord` containing the level, message, logger name, timestamp, and source info if available.
- `Handler` receives the record and decides where to write it.
- `Formatter` converts the record into a string or suitable representation.
- `Filter` can reject a record before the logger or handler processes it.
- `Level` determines the acceptance threshold for records.

A logger can attach multiple handlers. When a record is logged, the logger's handlers process it; by default, the record can also propagate to parent loggers. Consequently, the same record may appear multiple times if you attach handlers directly while leaving propagation to the root logger enabled.

## 3. Writing to stderr with ConsoleHandler

`ConsoleHandler` is JUL's standard console handler and writes to `System.err`. This is an appropriate choice for warnings and errors when the execution environment collects stderr separately.

~~~java
Logger logger = Logger.getLogger("com.example.service");
ConsoleHandler handler = new ConsoleHandler();
handler.setLevel(Level.WARNING);
handler.setFormatter(new SimpleFormatter());

logger.addHandler(handler);
logger.setLevel(Level.ALL);
logger.setUseParentHandlers(false);

logger.warning("disk usage is high");
~~~

In the example, the handler accepts records at `WARNING` and above. `logger.setLevel(Level.ALL)` lets the logger forward all levels to the handler; the handler's threshold then filters the records.

`ConsoleHandler` has no parameter to choose between stdout and stderr. By API contract, it uses `System.err`. If you want stdout, create a `StreamHandler` with `System.out` as shown in the next section.

## 4. Writing to stdout with StreamHandler

`StreamHandler` writes records to an `OutputStream`. You can pass `System.out` and the desired formatter:

~~~java
StreamHandler handler = new StreamHandler(System.out, new SimpleFormatter());
~~~

To publish and flush immediately after each record, create a small subclass:

~~~java
private static final class StdoutHandler extends StreamHandler {
    StdoutHandler() {
        super(System.out, new SimpleFormatter());
    }

    @Override
    public synchronized void publish(LogRecord record) {
        super.publish(record);
        flush();
    }

    @Override
    public synchronized void close() {
        flush();
    }
}
~~~

`StreamHandler` normally buffers output; calling `flush()` after `publish()` ensures records appear promptly when a process or collector reads stdout. `close()` in the subclass only flushes without closing `System.out`, because it is a standard stream managed by the JVM/runtime rather than owned exclusively by the handler.

If per-record flushing is unnecessary, you can flush in batches to reduce I/O cost. Balance observation latency against throughput.

## 5. Writing to Files with FileHandler

`FileHandler` writes logs to files and supports size limits and rotation:

~~~java
Files.createDirectories(Paths.get("logs"));

FileHandler handler = new FileHandler(
    "logs/application-%g.log",
    1024 * 1024,
    3,
    true
);
handler.setLevel(Level.ALL);
handler.setFormatter(new SimpleFormatter());

Logger logger = Logger.getLogger("com.example.file");
logger.setUseParentHandlers(false);
logger.addHandler(handler);
logger.info("application started");

handler.flush();
handler.close();
~~~

The four-argument constructor parameters mean:

| Parameter | Meaning |
| --- | --- |
| `pattern` | Pattern for the log file path |
| `limit` | Size limit per file in bytes; `0` means no limit |
| `count` | Number of file generations managed; must be at least 1 |
| `append` | Whether to append to existing files or start a new file |

In the pattern, `%g` is the generation number used for rotation. For example, `application-%g.log` can produce `application-0.log`, `application-1.log`, and `application-2.log`. When a file reaches the limit, the handler rotates to the next generation according to `FileHandler` policy.

`FileHandler` may need to create lock files and requires write permissions to the directory. Create the directory beforehand, verify filesystem permissions, and handle `IOException`/`SecurityException` during initialization. Relative paths are resolved from the process working directory; in production, configure explicit paths.

## 6. Sending a Record to One or Multiple Destinations

JUL allows a logger to attach multiple handlers. This is useful when you want to tee the same record to both console and file:

~~~java
logger.addHandler(new ConsoleHandler());
logger.addHandler(new FileHandler("logs/app-%g.log", 0, 1, true));
~~~

In that case, each handler has its own formatter and level. A single record can be written to both stderr and a file. If you want to route each log group to strictly one destination, use separate loggers or configure handlers/filters by record type.

Do not create a new handler on every log call. Create and configure handlers once during startup, then reuse them. Duplicate handlers increase I/O, can produce duplicate logs, and hold unnecessary file descriptors.

## 7. Logger Level, Handler Level, and Propagation

For a record to be written, it must pass the level thresholds of both the logger and the handler. For example, a logger at `INFO` will not forward `FINE` records to a handler, even if the handler is set to `ALL`.

| Level | General meaning |
| --- | --- |
| `SEVERE` | Serious failure |
| `WARNING` | Potential problem requiring attention |
| `INFO` | Operational information |
| `CONFIG` | Configuration information |
| `FINE`, `FINER`, `FINEST` | Increasingly detailed diagnostic traces |
| `ALL` | Accept all levels |
| `OFF` | Disable logging |

Example setting different thresholds:

~~~java
logger.setLevel(Level.INFO);
consoleHandler.setLevel(Level.WARNING);
fileHandler.setLevel(Level.FINE);
~~~

The logger will not forward `FINE` records because the logger threshold is `INFO`; the file handler set to `FINE` cannot receive records already filtered out by the logger.

### 7.1. Avoiding duplicate writes via parent loggers

Loggers have dot-separated hierarchical names. By default, records can be forwarded to parent loggers and the root logger. If an application attaches a handler directly while leaving parent handlers enabled, records may be logged a second time by a parent-level handler.

~~~java
logger.setUseParentHandlers(false);
~~~

Use this line when the logger takes full responsibility for its own handlers. If you want to inherit the root logger configuration, do not disable propagation and avoid attaching duplicate handlers.

## 8. Configuration with logging.properties

JUL can be configured using a properties file instead of instantiating handlers in code. Example configuring stderr console and file rotation:

~~~properties
handlers=java.util.logging.ConsoleHandler,java.util.logging.FileHandler
.level=INFO

java.util.logging.ConsoleHandler.level=WARNING
java.util.logging.ConsoleHandler.formatter=java.util.logging.SimpleFormatter

java.util.logging.FileHandler.level=ALL
java.util.logging.FileHandler.pattern=logs/application-%g.log
java.util.logging.FileHandler.limit=1048576
java.util.logging.FileHandler.count=3
java.util.logging.FileHandler.append=true
java.util.logging.FileHandler.formatter=java.util.logging.SimpleFormatter
~~~

Launch the JVM with the configuration file:

~~~text
java -Djava.util.logging.config.file=logging.properties -jar application.jar
~~~

The property must be set before JUL initializes `LogManager` and reads the configuration. If the application needs to reload configuration at runtime, `LogManager.readConfiguration(InputStream)` can be used under controlled lifecycle management.

The sample configuration above uses `ConsoleHandler`, so console output goes to stderr. To send logs to stdout, you need a handler based on `StreamHandler` and the appropriate handler class configuration, or create the handler in code as in the runnable example.

## 9. System.Logger in Java 9

Java 9 added `System.Logger` as a logging facade in the JDK:

~~~java
System.Logger logger = System.getLogger("com.example.service");
logger.log(System.Logger.Level.INFO, "application started");
logger.log(System.Logger.Level.WARNING, "disk usage high");
~~~

`System.Logger` lets code use a JDK logging API without depending directly on JUL classes. `System.LoggerFinder` determines the provider supplying loggers. Destinations (stdout/stderr/file) are determined by the provider or backend configuration; `System.Logger` itself provides no methods to attach `ConsoleHandler` or `FileHandler`.

If you need to configure log destinations directly with JUL, use `Logger` and `Handler`. If a library needs a stable facade allowing the application to choose the provider, `System.Logger` is the appropriate choice from Java 9 onward.

## 10. Distinguishing Logging from System.out and System.err

`System.out.println()` and `System.err.println()` write directly to standard streams without creating a `LogRecord`. They do not automatically provide levels, logger names, formatters, filters, rotation, or handler configuration.

~~~java
System.out.println("plain output");
System.err.println("diagnostic output");
~~~

This is valid for CLI output meant to be read by users, but for operational logs, use a logging framework for levels and metadata.

`System.setOut()` and `System.setErr()` replace the global standard streams of the JVM. Do not use them to route logs for an individual class or logger because every component in the process is affected and synchronization issues can arise.

Shells and containers can also redirect both streams outside the JVM:

~~~text
java -jar application.jar > application.out 2> application.err
~~~

In the example above, stdout and stderr are redirected into two files by the shell. This is process-level redirection, different from `FileHandler` managing files and rotation inside the application.

## 11. Complete Runnable Example on Java 9

The following example creates three independent loggers:

- Logger `demo.stdout` sends `INFO` to `System.out` via a custom `StreamHandler`.
- Logger `demo.stderr` sends `WARNING` to `System.err` via `ConsoleHandler`.
- Logger `demo.file` sends `SEVERE` to a file via a rotating `FileHandler`.

Parent handlers are disabled to avoid duplicate records via the root logger. Handlers are detached and closed in `finally`; the stdout handler only flushes without closing `System.out`.

**File:** `LoggingOutputDemo.java`

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.logging.ConsoleHandler;
import java.util.logging.Formatter;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;
import java.util.logging.StreamHandler;

public class LoggingOutputDemo {
    private static final class CompactFormatter extends Formatter {
        @Override
        public String format(LogRecord record) {
            return record.getLevel().getName() + " "
                + formatMessage(record) + System.lineSeparator();
        }
    }

    private static final class StdoutHandler extends StreamHandler {
        StdoutHandler() {
            super(System.out, new CompactFormatter());
            setLevel(Level.ALL);
        }

        @Override
        public synchronized void publish(LogRecord record) {
            super.publish(record);
            flush();
        }

        @Override
        public synchronized void close() {
            flush();
        }
    }

    private static Logger loggerFor(String name, Handler handler) {
        Logger logger = Logger.getLogger(name);
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.ALL);
        logger.addHandler(handler);
        return logger;
    }

    public static void main(String[] args) throws IOException {
        Path logDirectory = Paths.get("logs");
        Files.createDirectories(logDirectory);

        CompactFormatter formatter = new CompactFormatter();
        StdoutHandler stdoutHandler = new StdoutHandler();

        ConsoleHandler stderrHandler = new ConsoleHandler();
        stderrHandler.setLevel(Level.ALL);
        stderrHandler.setFormatter(formatter);

        Path logPattern = logDirectory.resolve("application-%g.log");
        Handler fileHandler = new java.util.logging.FileHandler(
            logPattern.toString(), 1024 * 1024, 3, true);
        fileHandler.setLevel(Level.ALL);
        fileHandler.setFormatter(formatter);

        Logger stdoutLogger = loggerFor("demo.stdout", stdoutHandler);
        Logger stderrLogger = loggerFor("demo.stderr", stderrHandler);
        Logger fileLogger = loggerFor("demo.file", fileHandler);

        try {
            stdoutLogger.info("application started");
            stderrLogger.warning("disk usage high");
            fileLogger.severe("database unavailable");
        } finally {
            stdoutLogger.removeHandler(stdoutHandler);
            stderrLogger.removeHandler(stderrHandler);
            fileLogger.removeHandler(fileHandler);
            stdoutHandler.close();
            stderrHandler.close();
            fileHandler.close();
        }
    }
}
~~~

Compile and run on JDK 9 or later:

~~~text
javac --release 9 LoggingOutputDemo.java
java LoggingOutputDemo
~~~

Output on stdout:

~~~text
INFO application started
~~~

Output on stderr:

~~~text
WARNING disk usage high
~~~

Content of `logs/application-0.log`:

~~~text
SEVERE database unavailable
~~~

In a terminal environment, stdout and stderr may appear in the same window and look like a single stream. When verification is needed, redirect them separately with `java ... 1>stdout.txt 2>stderr.txt`, then inspect the log files independently.

## 12. Handler Lifecycle and Closing Resources

`FileHandler` holds file resources and locks while active. When an application shuts down a logger or changes configuration, it should:

1. Stop sending new records to the handler.
2. Detach the handler from the logger with `removeHandler()` if no longer used.
3. Call `flush()` when needed to push buffered data.
4. Call `close()` to release handler resources.

Do not close `System.out` or `System.err` managed by the JVM. For a custom handler on `System.out`, override `close()` to flush while keeping the standard stream open. For `FileHandler`, call `close()` to close the file and release its lock.

Do not create and close a `FileHandler` for each individual record. The cost of opening files, acquiring locks, and initializing formatters can be large, and rotation and write ordering become hard to control.

## 13. Operational and Security Notes

- Log only information needed for diagnostics; never log passwords, tokens, secrets, or sensitive personal data.
- Use appropriate log levels; avoid keeping `FINEST` enabled continuously in production if log volume is high.
- Set file size limits, generation counts, and retention policies; monitor disk space.
- Ensure the user running the JVM has write permission to the log directory.
- Choose stable paths rather than relying on an accidental IDE working directory.
- Use a consistent formatter; include timestamps, thread names, and correlation IDs if the system requires tracing.
- If logs are collected by a container platform, typically let the process write to stdout/stderr and let the platform handle rotation/retention.
- If using files, decide who rotates, who archives, and how file locks are handled.
- Do not let two frameworks configure handlers for the same logger unintentionally.
- Check both logger level and handler level when a record fails to appear.

## 14. Common Pitfalls

| Pitfall | Cause | Solution |
| --- | --- | --- |
| Expecting `ConsoleHandler` to write stdout | JUL's ConsoleHandler writes to `System.err` | Use `StreamHandler(System.out, formatter)` |
| Logs appear twice | Parent logger also receives records | Check `setUseParentHandlers(false)` and root handlers |
| `FINE` logs do not appear | Logger level blocks before the handler | Check both logger level and handler level |
| Log file cannot be created | Directory missing or lacks write permission | Create directory and handle `IOException`/`SecurityException` |
| File grows without limit | Rotation not configured | Use `FileHandler` limit/count or external log rotation |
| Last logs lost on process exit | Buffer not flushed or handler not closed | Flush/close during controlled shutdown lifecycle |
| Closing `System.out` when closing handler | Handler closes shared standard stream | Override close to only flush for stdout handler |
| Log file remains locked | FileHandler not closed | Detach handler and close when no longer used |
| Calling `System.setOut()` to redirect one logger | Changes global stream | Route using dedicated handlers |
| Properties configuration has no effect | JUL initialized before property was set | Set `java.util.logging.config.file` at JVM startup |
| Same record sent to both console and file unintentionally | Multiple handlers attached or propagation | Check direct handlers and parent hierarchy |

## 15. Best Practices

1. Use `ConsoleHandler` when you want JUL to write to stderr.
2. Use `StreamHandler` with `System.out` when you want stdout; flush according to your latency/throughput policy.
3. Use `FileHandler` when application-managed file output and rotation are needed.
4. Choose one destination or multiple handlers intentionally; avoid duplicate propagation.
5. Set logger levels and handler levels according to a single clear policy.
6. Configure logging before the logger is used for the first time.
7. Create handlers once, reuse them, and close them properly in the lifecycle.
8. Do not close standard streams managed by the JVM.
9. In containers, consider stdout/stderr for platform collection; with files, manage quotas and retention.
10. Never log secrets or sensitive data to any log destination.
11. Use `System.Logger` when a facade is needed; configure the backend/provider to determine the destination.
12. Verify stdout, stderr, and files separately when testing logging configurations.

## 16. Self-Check

- Where does JUL's `ConsoleHandler` write? `System.err`.
- What is used to make JUL write to stdout? `StreamHandler` attached to `System.out`.
- What does `FileHandler` support besides writing files? Size limits and rotation via pattern/limit/count.
- What is `%g` in the pattern? The generation number of the rotated file.
- Why is `setUseParentHandlers(false)` needed? To prevent records from propagating to parent/root loggers and being logged twice when a logger has its own handlers.
- Where can a record be blocked? Logger level, filter, and handler level/filter.
- Should `System.out` be closed in `Handler.close()`? No; only flush the standard stream.
- Does `System.setOut()` change only a single logger? No, it replaces the global standard stream.
- Does `System.Logger` have an API to attach a FileHandler? No; the provider/backend decides the log destination.
- When should stdout/stderr be used in containers? When the runtime or agent collects process streams.
- When is `FileHandler` needed? When the application must manage log files and rotation itself.

Key takeaway: **In JUL, `ConsoleHandler` writes to stderr, `StreamHandler` can write to stdout, and `FileHandler` writes to files.** Choose handlers based on the runtime environment, control levels/propagation, and close handlers properly in the lifecycle.