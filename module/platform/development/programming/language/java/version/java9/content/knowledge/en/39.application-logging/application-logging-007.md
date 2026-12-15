# Default Provider with java.util.logging

`System.Logger` is a logging facade provided by Java since Java 9. Application or library code can call `System.getLogger(name)` without depending directly on a specific logging framework. Creating loggers and forwarding log records to a backend are handled by the `System.LoggerFinder` service.

When the `java.logging` module is present and no custom `LoggerFinder` provider exists, the default provider uses `java.util.logging` (JUL) as its backend. Logs from `System.Logger` are then forwarded to a corresponding `java.util.logging.Logger`. JUL handles log level filtering, managing the logger hierarchy, dispatching records through `Handler`s, and formatting output.

If the runtime lacks the `java.logging` module, the default provider uses a simple logger that writes levels `INFO` and above to `System.err`. If the application installs a custom `LoggerFinder` provider, that provider is used instead of the default provider. Therefore, do not assume every runtime uses JUL; you need to know the application's actual modules and provider.

## 1. Roles of System.Logger and LoggerFinder

Three parts need to be distinguished:

| Component | Role |
|---|---|
| `System.Logger` | Facade API for code to emit log messages at standard Java levels |
| `System.LoggerFinder` | Service Provider Interface (SPI) that creates loggers and connects the facade to a backend |
| `java.util.logging` | Default backend on runtimes with the `java.logging` module, managing log records, levels, handlers, and formatters |

Obtaining a logger with the Java 9 API:

```java
System.Logger logger = System.getLogger("com.example.payment");
logger.log(System.Logger.Level.INFO, "Payment accepted");
```

Logger names usually reflect the package or application component. Loggers have dot-separated hierarchical names, such as `com.example` and `com.example.payment`, which helps configure log levels by functional area.

`System.Logger` belongs to the `java.base` module, so it can be used without importing JUL. If code directly configures or calls classes in `java.util.logging`, the application module must read the `java.logging` module.

In a named module:

```java
module com.example.app {
    requires java.logging;
}
```

If an application only calls `System.getLogger` and does not reference JUL directly, it does not need to declare `requires java.logging` solely to use the facade. Even so, the default provider can still use JUL if the logging module is present in the runtime.

## 2. Which Backend Does the Default Provider Choose?

Provider selection flow of a Java Runtime:

1. The runtime searches for a `System.LoggerFinder` provider supplied by the application or deployment environment using `ServiceLoader` with the system class loader.
2. If a matching provider is found, that provider creates loggers and routes messages to the backend it supports.
3. If no custom provider exists, the runtime uses the default `LoggerFinder`.
4. The default `LoggerFinder` uses JUL when the `java.logging` module is present.
5. If `java.logging` is absent, the default implementation uses a simple logger writing messages of `INFO` and above to `System.err`.

A standard runtime usually includes the `java.logging` module. However, a minimal runtime created with `jlink` can omit this module if the application does not need it. In that case, the default logger behavior switches to the simple logger; JUL configurations such as `Handler`s or `logging.properties` will not control that logger.

The default `LoggerFinder` is a default choice, not a guarantee that every Java application uses JUL. An application can replace it with another provider, even when the `java.logging` module is still present.

## 3. Mapping System.Logger.Level to JUL Level

`System.Logger.Level` defines seven standard levels. The default `LoggerFinder` translates these levels to the `java.util.logging.Level` with corresponding severity:

| System.Logger.Level | java.util.logging.Level | Common meaning |
|---|---|---|
| `ALL` | `ALL` | Enable all levels |
| `TRACE` | `FINER` | Detailed tracing information |
| `DEBUG` | `FINE` | Debugging information |
| `INFO` | `INFO` | Normal events |
| `WARNING` | `WARNING` | Unusual situations requiring attention |
| `ERROR` | `SEVERE` | Errors requiring handling |
| `OFF` | `OFF` | Disable logging |

JUL levels have their own severity order. A handler or logger emits a record only when the record's level is severe enough relative to the configured threshold. Because `TRACE` maps to `FINER` and `DEBUG` maps to `FINE`, a JUL configuration enabling only `INFO` will not display these two levels.

`ALL` and `OFF` are markers at the two ends of the severity range. They are mainly used for configuring thresholds; `OFF` should not be treated as a normal message level to log.

## 4. Path of a Log Message in JUL

When the default `LoggerFinder` forwards a `System.Logger` call to JUL, the message travels through the following components:

1. `Logger` receives the log request and checks its effective level.
2. If enabled, the logger creates or forwards a `LogRecord` containing the level, message, logger name, timestamp, thread, and exception if present.
3. The record is sent to the `Handler`s attached to the logger.
4. If the logger allows propagation to its parent, the record continues to the handlers of parent loggers and the root logger.
5. Each handler checks its own level, then uses a `Formatter` to convert the record into text or another format.
6. The handler outputs the data to a destination such as the console or a file.

Main components:

- `Logger`: naming, hierarchy, effective level, and parent relationships.
- `Level`: defines severity levels.
- `LogRecord`: data payload for a log event.
- `Handler`: outputs records to console, file, or another destination.
- `Formatter`: formats records into text or XML.
- `Filter`: applies extra conditions to accept or reject records.
- `LogManager`: manages configuration and the shared set of loggers.

Logger level and Handler level are two separate filters. A record can pass the logger level yet still be discarded by a handler. To enable `DEBUG`/`TRACE`, check both the logger's level and the level of the handler receiving the record.

## 5. Java 17 Example: System.Logger Using the Default JUL Backend

The following program configures the root logger and console handler to display all levels. The formatter is replaced with a concise formatter so console output can be verified accurately. The program uses `System.Logger` to log; it does not call `java.util.logging.Logger` directly to emit messages.

**Main.java**

```java
import java.util.logging.ConsoleHandler;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.LogManager;
import java.util.logging.Logger;

public class Main {
    public static void main(String[] args) {
        Logger root = LogManager.getLogManager().getLogger("");
        root.setLevel(Level.ALL);

        for (Handler handler : root.getHandlers()) {
            root.removeHandler(handler);
        }

        ConsoleHandler console = new ConsoleHandler();
        console.setLevel(Level.ALL);
        console.setFormatter(new java.util.logging.Formatter() {
            @Override
            public String format(LogRecord record) {
                return record.getLevel().getName() + ": "
                        + formatMessage(record) + System.lineSeparator();
            }
        });
        root.addHandler(console);

        System.Logger logger = System.getLogger("example.service");

        logger.log(System.Logger.Level.TRACE, "trace message");
        logger.log(System.Logger.Level.DEBUG, "debug message");
        logger.log(System.Logger.Level.INFO, "info message");
        logger.log(System.Logger.Level.WARNING, "warning message");
        logger.log(System.Logger.Level.ERROR, "error message");
        logger.log(System.Logger.Level.INFO, "processed {0} records", 3);
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 -Xlint:all Main.java
java Main
```

Console output (`ConsoleHandler` writes to `System.err` by default):

```text
FINER: trace message
FINE: debug message
INFO: info message
WARNING: warning message
SEVERE: error message
INFO: processed 3 records
```

The output demonstrates that the default provider routed `System.Logger` to JUL: `TRACE` appears under level name `FINER`, `DEBUG` becomes `FINE`, and `ERROR` becomes `SEVERE`. The parameterized call uses `MessageFormat` formatting, so `{0}` is replaced with `3`.

The example configures root and handler at level `ALL` to illustrate the full mapping. Production configurations usually do not enable all levels because `TRACE`/`DEBUG` can generate high log volumes.

## 6. Why Both Logger Level and Handler Level Matter

Suppose the root logger has level `INFO` while `ConsoleHandler` has level `ALL`:

- `TRACE`/`FINER` and `DEBUG`/`FINE` are discarded immediately at the logger.
- `INFO`, `WARNING`, and `SEVERE` can proceed to the handler.
- The handler cannot recover records already discarded by the logger.

Conversely, if the root logger is `ALL` while `ConsoleHandler` is set to `INFO`:

- The logger accepts records at all levels.
- The handler discards `FINER` and `FINE`.
- Only `INFO` and above are written to the console.

To see `TRACE` and `DEBUG`, both the logger path and the handler must allow the corresponding levels. The previous example sets both to `ALL`.

A child logger can have its own level. If a child logger's level is set explicitly, that level is used for the child logger; if left `null`, the logger inherits the effective level from its parent. When `useParentHandlers` is `true` (default), records are forwarded to parent handlers after passing the child logger.

Do not add the same `ConsoleHandler` to both a child logger and the root logger unless you want the same record to appear twice through two handlers.

## 7. Configuring JUL with logging.properties

Applications can configure JUL from a properties file at startup. Example:

**logging.properties**

```properties
handlers=java.util.logging.ConsoleHandler
.level=INFO

java.util.logging.ConsoleHandler.level=ALL
java.util.logging.ConsoleHandler.formatter=java.util.logging.SimpleFormatter

com.example.level=FINE
```

Launch:

```bash
java -Djava.util.logging.config.file=logging.properties -cp out Main
```

In this example:

- `.level=INFO` sets the default level for the root logger.
- `java.util.logging.ConsoleHandler.level=ALL` lets the handler receive every level passed by loggers.
- `com.example.level=FINE` enables `DEBUG`/`FINE` for loggers under the `com.example` branch.
- Other loggers continue inheriting the root's `INFO` level unless configured individually.

`LogManager` reads initial configuration from the file specified by the `java.util.logging.config.file` system property. If unspecified, JUL normally uses `conf/logging.properties` in the Java runtime. You can use `java.util.logging.config.class` to supply a class that initializes configuration instead of a properties file.

In applications that need to change configuration at runtime, JUL provides corresponding management APIs. However, libraries using `System.Logger` should let the application own backend configuration; libraries should not arbitrarily modify the root logger or install global handlers.

## 8. When Is a Custom LoggerFinder Needed?

If an application wants to send logs to another backend, such as a logging framework standardized by an organization, it can supply an implementation of `System.LoggerFinder`.

A provider needs to:

- Extend `System.LoggerFinder`.
- Have a no-arg constructor suitable for `ServiceLoader` instantiation.
- Implement the factory methods to return a logger for the requested name and module.
- Return a logger that forwards `System.Logger` calls to the target backend.
- Map `System.Logger.Level` to levels supported by the backend.

In a named module, declare the provider using a `provides` directive:

```java
module com.example.logging.provider {
    provides java.lang.System.LoggerFinder
        with com.example.logging.CustomLoggerFinder;
}
```

A provider can also be declared via the service configuration mechanism when deployed on the class path. The runtime discovers providers using `ServiceLoader`; only when no custom provider is found does it use the default `LoggerFinder`.

A runtime maintains one system-wide `LoggerFinder`. Therefore, provider selection affects system loggers across the runtime, not just a single class. Installing a provider should be done deliberately at the application or runtime-environment level.

Do not write a custom `LoggerFinder` solely to change console formatting. JUL already supports `Handler` and `Formatter`. Consider a new provider when you genuinely need to integrate a different backend or logging policy.

## 9. System.Logger vs. JUL: Which API Should You Use?

| Need | Suitable API |
|---|---|
| Library or code wanting to avoid backend coupling | `System.Logger` |
| Application using JUL as backend and needing logger/handler configuration | `java.util.logging` |
| Application wanting another backend for System.Logger | Provide a `System.LoggerFinder` |
| Only needing to log messages by level | `System.Logger` is sufficient |
| Needing to create Handler, Formatter, Filter, or modify LogManager configuration | JUL API |

A library should generally call `System.getLogger` and not install global logging configuration. That way, the application can select the provider/backend per environment without modifying the library.

An application already standardized on JUL can continue using `java.util.logging.Logger` directly if it needs JUL-specific features. There is no need to migrate an entire codebase to `System.Logger` just because Java 9 introduced the new facade; choose one consistent convention per codebase.

## 10. Effective and Safe Logging

- Use levels for their intended purpose: `TRACE`/`DEBUG` for diagnostics, `INFO` for operational events, `WARNING` for unusual conditions, `ERROR` for errors needing attention.
- Do not log passwords, access tokens, secret keys, personal data, or sensitive payloads.
- Avoid building strings or performing expensive computations when the level is disabled.
- Use `Supplier` to defer message construction:

```java
logger.log(
        System.Logger.Level.DEBUG,
        () -> buildExpensiveDiagnosticMessage()
);
```

`Supplier` is invoked only when the logger enables the corresponding level. This avoids unnecessary message-construction overhead.

- For exceptions, pass `Throwable` via the corresponding overload so the backend can record the stack trace:

```java
try {
    processRequest();
} catch (IllegalStateException exception) {
    logger.log(
            System.Logger.Level.ERROR,
            "Request processing failed",
            exception
    );
}
```

- Do not use log levels to replace error handling or control business flow.
- Do not log the same exception at every layer if doing so creates duplicate log entries; choose the layer with enough context to record the error.

## 11. Common Pitfalls

| Symptom | Common cause | How to check |
|---|---|---|
| Only INFO and above appear | Root logger or handler threshold is set to INFO | Check both logger level and handler level |
| TRACE/DEBUG do not appear | TRACE/DEBUG are mapped to FINER/FINE and filtered out | Enable FINE/FINER on both logger and handler |
| System.Logger does not use the expected backend | Custom provider was not discovered by ServiceLoader | Check module/service declaration and class loader |
| JUL configuration has no effect | Runtime lacks java.logging module or another provider is active | Check module graph and actual LoggerFinder |
| A message appears twice | Handler is attached to both child logger and parent/root | Check useParentHandlers and handler lists |
| Message consumes CPU even though DEBUG is off | String was constructed before calling log | Use Supplier or isLoggable |
| Global configuration altered from a library | Library interferes with application backend | Let the application own configuration management |

## 12. Deployment Checklist

- Is the code using the `System.Logger` facade or the JUL API directly?
- Does the runtime include the `java.logging` module?
- Is a custom `LoggerFinder` provider loaded via `ServiceLoader`?
- If using the default provider, has the level mapping to JUL been accounted for?
- Do both Logger levels and Handler levels permit the required levels?
- Is the production configuration loaded from the right file or runtime config?
- Are handlers registered redundantly on both child and parent loggers?
- Do messages contain sensitive data or get constructed expensively when the level is off?
- Do libraries avoid altering the application's global backend configuration?

`System.Logger` provides a unified logging facade since Java 9; `System.LoggerFinder` determines the backend. On runtimes with the `java.logging` module and no custom provider, the default `LoggerFinder` routes to `java.util.logging` with mapping `TRACE`→`FINER`, `DEBUG`→`FINE`, `INFO`→`INFO`, `WARNING`→`WARNING`, and `ERROR`→`SEVERE`. Configure JUL through `LogManager`, loggers, and handlers; install a custom `LoggerFinder` only when the application truly needs a different backend.