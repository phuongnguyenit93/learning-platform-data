# Distinguishing the Logging API from Storage Destinations and Operational Policies

## Goal

Logging in a Java application consists of multiple parts with distinct responsibilities. The logging API lets code emit events; handlers decide where events are sent; formatters decide how they are represented; configuration and operational policies decide which levels are recorded, how long data is retained, who can view it, and how the system handles destination failures.

In Java, `java.util.logging` (JUL) is the logging API built into the JDK. It provides `Logger`, `LogRecord`, `Level`, `Filter`, `Handler`, `Formatter`, and `LogManager`. This API is not synonymous with a specific storage destination or a complete operational policy.

Four questions should be separated:

1. **API:** How does code emit log events?
2. **Destination:** Where are events sent—console, file, socket, collector, or another system?
3. **Format:** Are events presented as text, XML, JSON, or another structured format?
4. **Operational policy:** How are log levels, filtering, security, rotation, retention, access control, buffering, and incident handling managed?

Separating these responsibilities lets you change storage destinations or policies without modifying every logging statement in business code.

## 1. Logging Architecture in Java

With JUL, the typical path of an event is:

~~~text
Business code
    |
    v
Logger.log(...)
    |
    +--> Logger level / Filter
    |
    v
LogRecord
    |
    v
Handler level / Filter
    |
    v
Formatter
    |
    v
Destination
    |
    +--> Console / stdout / stderr
    +--> File
    +--> Socket / remote collector
    +--> Custom handler / logging service
    |
    v
Storage, indexing, alerting, and retention managed by operations systems
~~~

The components do not share the same responsibilities:

| Component | Responsibility | Does not decide |
|---|---|---|
| `Logger` | Receives events from code, names the logger, checks level, and forwards records to handlers | Final storage destination and retention period |
| `LogRecord` | Carries data for one event: level, message, timestamp, logger, exception, parameters | Retention policy or access control |
| `Level` | Classifies importance severity | System-wide operational configuration |
| `Filter` | Permits or discards records based on conditions | Storage destination |
| `Handler` | Receives records and forwards them to a destination | Business policy on retention duration |
| `Formatter` | Converts records into a representation | Whether the record is durably persisted |
| `LogManager` | Manages loggers and JUL configuration | External storage infrastructure outside the JVM |

A logger can send the same record to multiple handlers. A handler can be attached to a child logger or a parent logger. Therefore, emitting a log record does not mean it is written only once or sent to only one destination.

## 2. The Logging API: Logger, LogRecord, and Level

### Logger

Application code typically obtains a logger by class name or namespace:

~~~java
private static final Logger LOGGER =
        Logger.getLogger(PaymentService.class.getName());
~~~

A logger allows recording by level:

~~~java
LOGGER.severe("Payment provider is unavailable");
LOGGER.warning("Retrying payment");
LOGGER.info("Payment accepted");
LOGGER.fine("Internal diagnostic details");
~~~

Logger names usually follow package structure or component names, such as `app.payment`, `app.payment.gateway`, and `app.storage`. JUL uses dot-separated parent/child relationships in logger names to inherit levels and propagate records to parent logger handlers.

### LogRecord

Each time a log is written, JUL creates or forwards a `LogRecord` containing the event data. Common fields include:

- Level and message.
- Record creation timestamp.
- Logger name.
- Source class and method name if determinable.
- Message parameters.
- `Throwable` if the log is attached to an exception.
- Resource bundle and message key when localization is used.

Record diagnostically meaningful information such as request ID, order ID, or operation name. Avoid placing passwords, access tokens, secrets, or unnecessary personal data into messages.

### Level

Standard JUL levels, from most severe to most detailed, include:

| Level | Common purpose |
|---|---|
| `SEVERE` | Serious error preventing an operation or component from continuing |
| `WARNING` | Unusual situation requiring attention, though the application can continue |
| `INFO` | Important operational event or business state worth tracking |
| `CONFIG` | Configuration information |
| `FINE` | Detailed debugging information |
| `FINER` | More detailed trace |
| `FINEST` | Very detailed trace |
| `OFF` | Disable logging |
| `ALL` | Allow all levels |

`Level` is a classification label. The exact meaning of `INFO` or `WARNING` must be agreed upon by development and operations teams. Do not use `SEVERE` for every exception or `INFO` for high-frequency internal steps.

## 3. Handlers Decide the Destination

`Handler` is the bridge from the logging API to the destination. JUL includes several common handlers:

| Handler | Destination | Use case |
|---|---|---|
| `ConsoleHandler` | Console, defaulting to stderr | Local runs, CLI tools, container logs via stdout/stderr |
| `FileHandler` | File on the host running the application | Application manages local log files directly |
| `SocketHandler` | Socket connection to a log-receiving system | Sending records to a remote service |
| Custom `Handler` | Destination defined by the application or integration library | Cloud logging client, queue, or custom collector |

### ConsoleHandler

~~~java
ConsoleHandler console = new ConsoleHandler();
console.setLevel(Level.INFO);
console.setFormatter(new SimpleFormatter());

logger.addHandler(console);
~~~

`ConsoleHandler` writes to the console. In containers, `stdout`/`stderr` are typically collected by the underlying platform runtime and forwarded to a centralized logging system. Long-term storage is managed by the container platform or log collector.

### FileHandler

~~~java
FileHandler file = new FileHandler(
        "%h/app-%g.log",
        5_000_000,
        5,
        true
);
file.setLevel(Level.FINE);
file.setFormatter(new SimpleFormatter());

logger.addHandler(file);
~~~

This example writes files in the user's home directory, limits each file to roughly 5 MB, and keeps at most 5 files in `FileHandler`'s rotation cycle. The last argument enables append mode. This is rotation by file size and file count, not a complete retention policy by days or compliance requirements.

### SocketHandler and Custom Handlers

`SocketHandler` sends logs over a socket to a receiver. When using a remote destination, design timeouts, transport security, disconnection handling, and error handling.

A custom `Handler` can push records to a queue, call a logging service, or emit JSON. However, a custom handler must clearly define its behavior when the destination is slow or failing: block the caller, buffer, drop records, or report errors via `ErrorManager`.

A handler is the destination integration point; it does not by itself create a durable storage guarantee if the downstream receiver makes no such guarantee.

## 4. Formatters Decide Log Shape

A `Formatter` converts a `LogRecord` into a string or representation suited for the handler. JUL includes `SimpleFormatter` and `XMLFormatter`; applications can also write custom formatters.

Short formatting example:

~~~java
public final class LineFormatter extends Formatter {
    @Override
    public String format(LogRecord record) {
        return record.getLevel().getName()
                + " " + record.getLoggerName()
                + " - " + formatMessage(record)
                + System.lineSeparator();
    }
}
~~~

A formatter can add timestamps, thread IDs, request IDs, or structured fields. If JSON is needed, use a proper serializer to escape strings correctly and avoid hand-building JSON via string concatenation.

Do not confuse the formatter with the storage destination: switching from `SimpleFormatter` to a JSON formatter only changes how the record is represented. The record is still forwarded by the handler to the configured destination.

## 5. Levels and Filters Can Be Applied at Multiple Layers

A record typically must pass multiple conditions:

1. The logger must allow that level.
2. The logger's filter, if present, must accept the record.
3. The receiving handler must allow that level.
4. The handler's filter, if present, must accept the record.

Example:

~~~java
logger.setLevel(Level.FINE);
console.setLevel(Level.INFO);
~~~

The logger accepts both `INFO` and `FINE`, but `ConsoleHandler` writes only `INFO` and above. If a `FileHandler` has level `FINE`, the file can receive extra debug records while the console receives less detailed logs.

A `Filter` lets you filter by content or metadata:

~~~java
logger.setFilter(record ->
        !record.getMessage().contains("health-check-poll")
);
~~~

This filter example is illustrative; in real applications, use structured fields or markers rather than relying on substring searches in messages.

## 6. Separating JUL Configuration from Business Code

JUL can be configured through a properties file, typically `logging.properties`:

~~~properties
handlers=java.util.logging.ConsoleHandler
.level=INFO

app.payment.level=FINE
java.util.logging.ConsoleHandler.level=INFO
java.util.logging.ConsoleHandler.formatter=java.util.logging.SimpleFormatter
~~~

In this example:

- The root logger defaults to `INFO`.
- Logger `app.payment` accepts down to `FINE`.
- `ConsoleHandler` still writes only `INFO` and above.
- The handler and formatter are selected via configuration.

Run the application with a dedicated configuration file:

~~~bash
java -Djava.util.logging.config.file=/path/to/logging.properties -jar app.jar
~~~

JUL can also be configured during startup via `LogManager.readConfiguration(InputStream)`. Load configuration before components initialize loggers and handlers so earlier default configuration state is not already in use.

You can obtain the current `LogManager`:

~~~java
LogManager manager = LogManager.getLogManager();
~~~

`LogManager` manages the logger namespace and configuration inside the JVM. It is not a remote log storage system or a retention-management tool.

## 7. Logger Hierarchy and Duplicate Logging

Logger names form a hierarchy tree. Example:

~~~text
app
 |
 +-- app.payment
 |      |
 |      +-- app.payment.gateway
 |
 +-- app.storage
~~~

A logger forwards records to its parent logger when `useParentHandlers` is enabled (the default). If the same handler is attached to both a child logger and a parent logger, a single record can appear multiple times.

You can disable propagation when a logger should manage its own handlers exclusively:

~~~java
logger.setUseParentHandlers(false);
~~~

Only disable propagation after configuring dedicated handlers on that logger. Otherwise, records may have no destination at all.

When debugging duplicate logs, check handlers attached to both child and parent loggers, along with `useParentHandlers`, before changing logging code.

## 8. System.Logger in Java 9

Java 9 added `System.Logger` and `System.LoggerFinder` as a logging API for platform components and libraries that want to avoid depending directly on a specific logging implementation.

Example:

~~~java
private static final System.Logger LOGGER =
        System.getLogger(MyComponent.class.getName());

LOGGER.log(System.Logger.Level.INFO, "Component started");
~~~

`System.Logger` is the API for emitting logs. `System.LoggerFinder` lets the runtime or a provider supply an appropriate implementation. This API does not specify which file logs are written to, how long they are kept, or who is permitted to access them.

When integrating with a logging framework, understand which provider or bridge the application uses and avoid circular bridge configurations. `System.Logger` is not a standalone storage system.

## 9. API Facades and Backends in the Java Ecosystem

Beyond JUL, applications may use a third-party facade such as SLF4J. Distinguish:

- **Logging API/facade:** the logger type and methods called by business code.
- **Backend/implementation:** the component that actually processes records and provides appenders/handlers.
- **Destination:** the file, console, socket, collector, or storage service behind the backend.

For example, SLF4J is a facade; Logback or Log4j2 can be the backend. An application may also use a bridge to route JUL logs to the chosen backend.

Do not add multiple logging backends just to solve changing destinations. Choose a clear architecture, identify the facade and backend, and configure handlers/appenders and bridges consistently. Avoid circular bridges where the same record bounces back and forth between systems.

## 10. Operational Policies Are More Than API Configuration

A production-ready logging system needs clear policies for the following concerns:

| Policy | Questions to answer |
|---|---|
| Level | Does production log INFO/WARNING/SEVERE, or enable debug temporarily? Who is allowed to change it? |
| Destination | Do logs go to stdout, local files, sockets, or a centralized collector? |
| Rotation | When a file reaches a size or time limit, how does the system create a new file? |
| Retention | How many days/months are logs kept? Who deletes them and by what criteria? |
| Access control | Who can view, download, or delete logs? |
| Redaction | How are tokens, passwords, cookies, secrets, and personal data removed? |
| Integrity | Do audit logs need tamper resistance, integrity checks, or separate storage? |
| Capacity | What are the storage limits, ingestion rate limits, and storage costs? |
| Failure handling | When disk is full or the collector disconnects, does the application block, buffer, or drop logs? |
| Monitoring | How are pipeline delays, dropped records, or write errors monitored? |

### Rotation and Retention Are Two Different Things

Rotation creates a new file or segment so a single file does not grow unbounded. Retention decides how long old data is kept before deletion or archival.

`FileHandler` supports rotation by file size and file count. Policies for time-based retention, long-term storage, archival, and secure deletion are typically managed by the OS, log agent, or storage platform.

### Content Security

Do not log passwords, access tokens, private keys, session cookies, or unnecessary personal data. When a transaction needs to be identified, use controlled business IDs or correlation IDs instead of logging entire payloads.

Prevent log injection: input data can contain newlines or control characters that forge log lines. Formatters and structured loggers must escape data properly.

### Logging and Auditing

Operational logs help diagnose systems. Audit trails track actions that matter for security or compliance. An ordinary log line does not automatically become a trustworthy audit record.

If auditing requires tamper resistance, restricted access, trustworthy timestamps, or mandatory retention, design a dedicated pipeline and storage for those requirements.

### Asynchronous Logging and Log Loss

Asynchronous handlers can reduce the time business threads spend waiting on I/O, but you must define:

- Queue capacity.
- Policy when the queue is full: block, drop, sample, or fall back.
- Flush timeout on shutdown.
- Behavior when the collector or network is unavailable.
- How dropped records are monitored.

You cannot assume a log has been durably stored just because `logger.info()` returned. Delivery guarantees depend on the handler and destination.

## 11. Complete Example: Separating API from Destination

The following example uses a JUL `Logger` to emit records, a separate `Handler` to choose `stdout` as the destination, and a separate `Formatter` for formatting. Business code does not directly build output formatting or write files.

File `LoggingSeparationDemo.java`:

~~~java
import java.util.logging.Formatter;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class LoggingSeparationDemo {
    private static final class LineFormatter extends Formatter {
        @Override
        public String format(LogRecord record) {
            return record.getLevel().getName() + " "
                    + record.getLoggerName() + " - "
                    + formatMessage(record) + System.lineSeparator();
        }
    }

    private static final class StdoutHandler extends Handler {
        @Override
        public synchronized void publish(LogRecord record) {
            if (record != null && isLoggable(record)) {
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

    public static void main(String[] args) {
        Logger logger = Logger.getLogger("app.payment");
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);

        Handler destination = new StdoutHandler();
        destination.setLevel(Level.INFO);
        destination.setFormatter(new LineFormatter());
        logger.addHandler(destination);

        logger.info("payment accepted");
        logger.fine("internal diagnostic");
        logger.log(Level.WARNING, "retry for order {0}", "ORD-42");

        logger.removeHandler(destination);
        destination.close();
    }
}
~~~

Compile and run with JDK 9 or later:

~~~bash
javac --release 9 -Xlint:all LoggingSeparationDemo.java
java LoggingSeparationDemo
~~~

Exact `stdout`:

~~~text
INFO app.payment - payment accepted
WARNING app.payment - retry for order ORD-42
~~~

The `FINE` line does not appear because both the logger and handler are set to `INFO`. If the handler is switched to `FileHandler`, business code can stay unchanged; only the destination and its configuration change.

The example uses a custom handler to illustrate the API/destination boundary. In real applications, prefer built-in handlers or a managed backend; custom handlers must define buffering, error handling, and lifecycle management themselves.

## 12. Useful and Cost-Effective Logging Practices

### Use Parameterized Messages

~~~java
logger.log(Level.INFO, "Order {0} accepted", orderId);
~~~

JUL supports message parameters for the formatter to process. This keeps messages consistent and avoids manual string concatenation at every call site.

### Defer Expensive Debug Message Construction

~~~java
logger.fine(() -> buildExpensiveDiagnosticMessage());
~~~

The `Supplier` is called only when the logger permits the corresponding level, avoiding expensive debug string construction when logging is disabled.

### Attach Exceptions Properly

~~~java
try {
    processPayment();
} catch (PaymentException error) {
    logger.log(Level.SEVERE, "Payment processing failed", error);
    throw error;
}
~~~

Passing `Throwable` lets the formatter/backend record the stack trace. Do not log only `error.getMessage()` if root-cause diagnosis is needed.

### Use Correlation IDs

When a request spans multiple services, logs should include a request ID or trace ID to correlate events. Avoid relying on log line ordering across multiple threads as proof of business execution order.

## 13. Common Pitfalls

| Mistake | Cause | Fix |
|---|---|---|
| Thinking Logger decides where logs are stored | Logger only emits and forwards records to handlers | Configure Handler/destination separately |
| Changing formatter to try writing logs to a file | Formatter only changes representation | Use FileHandler or an appropriate backend |
| Configuring only the logger level | Handler has its own level/filter so records can still be dropped | Check both logger and handler |
| Attaching handlers on both child and parent loggers | Records propagate to parent and may be written twice | Check useParentHandlers and where handlers are attached |
| Using FINE in production without control | Debug volume can surge sharply | Set levels per environment with a procedure for temporary enabling |
| Thinking FileHandler rotation equals retention | Size/count rotation differs from retention duration | Define retention and archival separately |
| Logging secrets for debugging convenience | Logs are often accessed by multiple systems and users | Redact or omit sensitive data |
| Treating operational logs as audit trails | Ordinary logs lack tamper resistance or mandatory retention | Design a separate audit pipeline |
| Using async handlers without an overflow policy | Full queues can block or drop logs | Define capacity, backpressure, and drop policies |
| Assuming logger.info returning means log is durable | Handler may buffer or destination has not confirmed | Define the pipeline's delivery guarantees |
| Creating circular bridges | A record can loop or return to the originating backend | Establish one clear bridge flow |
| Building debug messages with expensive string concatenation | Strings are still built even when the level is off | Use Supplier or check isLoggable |

## 14. Implementation Checklist

- Choose a clear API/facade: JUL, `System.Logger`, or the application's facade.
- Identify the backend and `Handler`/`Appender` performing the writes.
- Identify the actual destination: `stdout`, file, socket, or collector.
- Separate `Formatter` from destination.
- Specify logger and handler levels for each environment.
- Inspect the logger hierarchy to avoid dropped or duplicate logs.
- Configure rotation, retention, archival, and capacity separately.
- Redact secrets, tokens, and personal data.
- Define access permissions and integrity requirements for logs/audits.
- Define policies for handler, disk, network, or collector failures.
- If using async logging, define queue capacity, overflow behavior, and shutdown flush.
- Monitor pipeline health and test destination-failure scenarios.
- Do not treat calling a logging API as proof that a record was durably persisted.

## 15. References

- [java.util.logging — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.logging/java/util/logging/package-summary.html)
- [Logger — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.logging/java/util/logging/Logger.html)
- [Handler — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.logging/java/util/logging/Handler.html)
- [FileHandler — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.logging/java/util/logging/FileHandler.html)
- [System.Logger — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.Logger.html)
- [JEP 264 — Platform Logging API](https://openjdk.org/jeps/264)

The logging API defines how code emits events and how records flow through handlers. The destination decides where logs go; the formatter decides how logs look; operational policies decide how logs are filtered, protected, retained, and monitored. Keeping these boundaries clear makes it possible to change logging infrastructure without coupling business code to a specific storage destination.