# System.Logger.Level and Log Level Mapping in Java

## 1. What is System.Logger.Level?

`System.Logger.Level` is an enum introduced in Java 9, nested inside the `System.Logger` interface. It standardizes seven log levels that Java code can use without depending directly on a specific logging framework.

The levels are ordered by ascending severity:

~~~text
ALL < TRACE < DEBUG < INFO < WARNING < ERROR < OFF
~~~

- **ALL** and **OFF** are marker levels: enable everything or disable everything.
- **TRACE** is used for very detailed diagnostic information.
- **DEBUG** is used for development and troubleshooting information.
- **INFO** records meaningful normal operations.
- **WARNING** records unusual situations where the application can still continue.
- **ERROR** records serious errors or failed operations.

`System.Logger.Level` is not a logging backend. It is a unified set of levels that `System.Logger` passes to `LoggerFinder` and the actual backend.

## 2. Severity of Each Level

Each enum constant has a name and an integer severity value. The larger the severity, the higher the seriousness.

| System.Logger.Level | Severity | Meaning |
|---|---:|---|
| ALL | Integer.MIN_VALUE | Marker allowing all levels |
| TRACE | 400 | Detailed diagnostics |
| DEBUG | 500 | Debugging information |
| INFO | 800 | Normal operations |
| WARNING | 900 | Warning |
| ERROR | 1000 | Error |
| OFF | Integer.MAX_VALUE | Marker disabling all levels |

You can read the name and severity via the API:

~~~java
System.Logger.Level level = System.Logger.Level.WARNING;

String name = level.getName();
int severity = level.getSeverity();
~~~

Other utility methods:

~~~java
System.Logger.Level[] levels = System.Logger.Level.values();
System.Logger.Level parsed = System.Logger.Level.valueOf("ERROR");
~~~

`valueOf()` requires the exact enum name and is case-sensitive. If the name does not exist, it throws `IllegalArgumentException`; if `null` is passed, it throws `NullPointerException`.

Do not use `ordinal()` to represent severity in configuration. `ordinal` is only the enum's position in source code; `getSeverity()` is the severity value published by the API.

## 3. Mapping to java.util.logging.Level

When the default backend uses `java.util.logging` (JUL), `System.Logger.Level` is mapped to the `java.util.logging.Level` with corresponding severity:

| System.Logger.Level | java.util.logging.Level | JUL Value |
|---|---|---:|
| ALL | ALL | Integer.MIN_VALUE |
| TRACE | FINER | 400 |
| DEBUG | FINE | 500 |
| INFO | INFO | 800 |
| WARNING | WARNING | 900 |
| ERROR | SEVERE | 1000 |
| OFF | OFF | Integer.MAX_VALUE |

Key points to remember:

- `TRACE` maps to `FINER`, not `FINEST`.
- `DEBUG` maps to `FINE`.
- `ERROR` maps to `SEVERE` because JUL has no standard constant named `ERROR`.
- `ALL` and `OFF` are markers at the two ends of the severity scale.
- JUL also has `CONFIG` with severity 700, but `System.Logger.Level` does not have a corresponding `CONFIG` level.

This mapping is the contract of the default `LoggerFinder` when using JUL. A custom `LoggerFinder` is responsible for mapping `System.Logger.Level` to the levels supported by its own backend; do not assume every backend uses JUL names or severity numbers.

## 4. Why Does Java Have System.Logger?

`System.Logger` provides a logging facade in the Java Platform. Libraries or JDK classes can emit logs without hard-coding a dependency on JUL or an external framework.

Obtaining a logger by name:

~~~java
System.Logger logger = System.getLogger(
    MyService.class.getName()
);
~~~

Logger names are usually based on the package or class so the backend can configure them by namespace.

Logging messages:

~~~java
logger.log(System.Logger.Level.INFO, "Service started");
logger.log(System.Logger.Level.WARNING, "Retrying request");
logger.log(System.Logger.Level.ERROR, "Request failed", exception);
~~~

`System.Logger` provides overloads for:

- `String` or `Object` messages.
- Messages with format parameters.
- An accompanying `Throwable`.
- A `Supplier` for lazy message construction.
- A `ResourceBundle` for message localization.

This API lets libraries emit logs through a stable interface while the application chooses the appropriate backend.

## 5. How Does LoggerFinder Select a Backend?

`System.LoggerFinder` is the service provider responsible for creating loggers and connecting them to a backend.

When the runtime needs a `LoggerFinder`:

1. Java searches for a custom provider using `ServiceLoader` and the system class loader.
2. If no custom provider is found, Java uses the default `LoggerFinder`.
3. `LoggerFinder` returns the `System.Logger` corresponding to the logger name and caller's module.
4. The logger forwards the message along with `System.Logger.Level` to the backend.

Behavior of the default provider:

- If the `java.logging` module is present, the backend is `java.util.logging`.
- If `java.logging` is absent, a simple implementation writes messages of `INFO` and above to `System.err`.
- A custom `LoggerFinder` can route logs to another framework.

A library that only needs to emit logs should use `System.Logger` and not configure the backend itself. Configuration belongs to the application or the chosen logging provider.

## 6. How to Log by Level

Example:

~~~java
private static final System.Logger LOG =
    System.getLogger(OrderService.class.getName());

void processOrder() {
    LOG.log(System.Logger.Level.INFO, "Order processing started");
    LOG.log(System.Logger.Level.DEBUG, "Validating order details");
    LOG.log(System.Logger.Level.WARNING, "Inventory is running low");
}
~~~

Choose the level based on the meaning of the event:

| Level | When to use |
|---|---|
| TRACE | Tracing individual internal steps or very detailed data |
| DEBUG | Recording state for diagnostics |
| INFO | Recording important operational events |
| WARNING | An unusual condition requires attention |
| ERROR | An operation failed or requires intervention |

Do not log every event at `INFO` or `ERROR`. Consistent categorization helps operators filter logs and set backend thresholds accurately.

Do not include passwords, tokens, session IDs, personal data, or secrets in messages. Sensitive data must be masked or removed before logging.

## 7. isLoggable and Checking Before Creating Messages

`isLoggable(level)` indicates whether the logger currently enables that level:

~~~java
if (LOG.isLoggable(System.Logger.Level.DEBUG)) {
    LOG.log(System.Logger.Level.DEBUG, buildExpensiveDiagnostic());
}
~~~

This avoids doing message-building work when `DEBUG` is disabled.

It can be written more concisely with a `Supplier`:

~~~java
LOG.log(
    System.Logger.Level.DEBUG,
    () -> buildExpensiveDiagnostic()
);
~~~

The `Supplier` is invoked only when the logger enables the corresponding level. This is a good choice when building the message is CPU-intensive, inspects large state, or constructs detailed strings.

`isLoggable` only reflects the logger's current configuration. The backend may still apply filters or additional rules when processing the record.

## 8. Logging with Parameters and Throwable

`System.Logger` supports parameterized messages:

~~~java
LOG.log(
    System.Logger.Level.INFO,
    "Processed order {0} in {1} ms",
    orderId,
    elapsedMillis
);
~~~

`System.Logger` format strings use `MessageFormat` rules, not `String.format`'s `%s` syntax.

You can attach a `Throwable` so the backend preserves exception information:

~~~java
try {
    saveOrder();
} catch (Exception exception) {
    LOG.log(
        System.Logger.Level.ERROR,
        "Unable to save order",
        exception
    );
}
~~~

Passing `Throwable` separately enables the backend to record the stack trace, exception type, and cause information according to the configured formatter.

Do not log only `exception.getMessage()` if error investigation is needed. The message often lacks the full stack trace or cause chain.

## 9. ResourceBundle and Message Localization

`System.Logger` supports `ResourceBundle` for messages that need localization.

~~~java
ResourceBundle bundle =
    ResourceBundle.getBundle("com.example.Messages");

System.Logger logger = System.getLogger(
    "com.example.OrderService",
    bundle
);

logger.log(
    System.Logger.Level.INFO,
    bundle,
    "order.saved",
    new Object[] { orderId }
);
~~~

In the `ResourceBundle`, the key `order.saved` can be mapped to a locale-specific message.

Use stable keys rather than concatenating translated sentences directly in code. The backend or `LoggerFinder` is responsible for applying the `ResourceBundle` and formatter per the API.

Messages pre-built by a `Supplier` are treated as already-complete content; do not assume a `Supplier` returning a message key will be localized automatically.

## 10. Log Level Configuration Belongs to the Backend

A `System.Logger` instance obtained from `System.getLogger` does not have a `setLevel()` API. It only provides logging capabilities and `isLoggable` checks.

If the default `LoggerFinder` uses JUL, configure it through `java.util.logging`:

- Logger level determines the minimum level for the logger.
- Handler level determines which records are output by the handler.
- A Filter can exclude additional records.
- A Formatter determines how messages are displayed.

For example, JUL can be configured via `logging.properties`:

~~~properties
handlers=java.util.logging.ConsoleHandler
.level=INFO
java.util.logging.ConsoleHandler.level=ALL
com.example.level=FINE
~~~

To enable `TRACE` from `System.Logger` with a JUL backend, both the logger and the handler must allow the corresponding `FINER` level. Enabling only the logger level while the handler still blocks `FINER` will prevent the message from appearing.

If using another framework, configure it according to that backend's documentation. Do not call JUL APIs to configure a `System.Logger` that a custom `LoggerFinder` forwards to another backend.

## 11. Using System.Logger in Named Modules

`System.Logger` belongs to `java.base`, so code that only uses this facade does not need to declare `requires java.logging`.

Simple module example:

~~~java
module example.app {
}
~~~

If the application directly configures JUL or references `java.util.logging.Level`, it needs to read the `java.logging` module:

~~~java
module example.app {
    requires java.logging;
}
~~~

An application can swap the backend with a `LoggerFinder` provider through the service provider mechanism. In a module descriptor, the provider is declared with `provides` for `System.LoggerFinder`; on the classpath, it can be registered with the appropriate `META-INF/services` file.

Do not create or initialize heavy backends inside the `LoggerFinder` constructor. `LoggerFinder` may be loaded during runtime startup; complex initialization can cause class loading cycles or deadlocks.

## 12. Complete Example: Severity and JUL Mapping

The following program prints all `System.Logger.Level` values along with their severities and corresponding JUL levels. It configures JUL to demonstrate logging at `TRACE`, `DEBUG`, `INFO`, `WARNING`, and `ERROR`.

**File SystemLoggerLevelDemo.java:**

~~~java
import java.util.logging.ConsoleHandler;
import java.util.logging.Formatter;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class SystemLoggerLevelDemo {
    private static final class CompactFormatter extends Formatter {
        @Override
        public String format(LogRecord record) {
            String line = record.getLevel().getName() + ": "
                    + formatMessage(record);
            if (record.getThrown() != null) {
                line += " ["
                        + record.getThrown().getClass().getSimpleName()
                        + "]";
            }
            return line + System.lineSeparator();
        }
    }

    private static Level toJulLevel(System.Logger.Level level) {
        switch (level) {
            case ALL:
                return Level.ALL;
            case TRACE:
                return Level.FINER;
            case DEBUG:
                return Level.FINE;
            case INFO:
                return Level.INFO;
            case WARNING:
                return Level.WARNING;
            case ERROR:
                return Level.SEVERE;
            case OFF:
                return Level.OFF;
            default:
                throw new AssertionError(level);
        }
    }

    public static void main(String[] args) {
        String name = SystemLoggerLevelDemo.class.getName();
        Logger backend = Logger.getLogger(name);
        backend.setUseParentHandlers(false);
        backend.setLevel(Level.ALL);

        ConsoleHandler handler = new ConsoleHandler();
        handler.setLevel(Level.ALL);
        handler.setFormatter(new CompactFormatter());
        backend.addHandler(handler);

        System.Logger logger = System.getLogger(name);

        for (System.Logger.Level level : System.Logger.Level.values()) {
            System.out.println(level.getName() + " -> "
                    + toJulLevel(level).getName()
                    + " (" + level.getSeverity() + ")");
        }

        logger.log(System.Logger.Level.TRACE, "trace message");
        logger.log(System.Logger.Level.DEBUG, () -> "lazy debug message");
        logger.log(System.Logger.Level.INFO, "application started");
        logger.log(System.Logger.Level.WARNING, "slow response detected");
        logger.log(
                System.Logger.Level.ERROR,
                "operation failed",
                new IllegalStateException("demo")
        );
    }
}
~~~

Compile and run on JDK 17 or later:

~~~bash
javac --release 17 -Xlint:all SystemLoggerLevelDemo.java
java -cp . SystemLoggerLevelDemo
~~~

Output on a standard JDK with the default `LoggerFinder` and the `java.logging` module:

~~~text
ALL -> ALL (-2147483648)
TRACE -> FINER (400)
DEBUG -> FINE (500)
INFO -> INFO (800)
WARNING -> WARNING (900)
ERROR -> SEVERE (1000)
OFF -> OFF (2147483647)
FINER: trace message
FINE: lazy debug message
INFO: application started
WARNING: slow response detected
SEVERE: operation failed [IllegalStateException]
~~~

The program sets both the logger and handler levels to `ALL` so that all examples are emitted. In production, configure levels appropriate for the environment rather than leaving all levels enabled continuously.

Log output may differ if the runtime installs a custom `LoggerFinder` or another backend. The severity table and JUL mapping in the example describe the default provider using `java.util.logging`.

## 13. Common Pitfalls

- **Confusing ERROR with JUL.SEVERE:** `System.Logger` uses `ERROR`; JUL uses `SEVERE` for the corresponding severity.
- **Confusing TRACE with FINEST:** `TRACE` maps to `FINER`.
- **Enabling only the logger level and forgetting the handler level:** Records may be accepted by the logger but still discarded by the handler.
- **Treating ALL and OFF as ordinary business levels:** These are markers for enabling/disabling the log scale.
- **Using ordinal instead of severity:** Use `getSeverity()` to compare levels.
- **Using String.format with log format strings:** `System.Logger` uses `MessageFormat` for parameterized overloads.
- **Building expensive messages before checking the level:** Use `isLoggable` or `Supplier`.
- **Assuming every backend maps levels like JUL:** A custom `LoggerFinder` is responsible for its own mapping.
- **Configuring the backend from a library:** Libraries should emit logs through the facade; the application manages backend configuration.
- **Omitting Throwable when logging errors:** Pass the exception separately so the backend can record the stack trace.
- **Logging sensitive data:** Filter secrets and personal information out of messages.
- **Assuming java.logging is always present:** `System.Logger` belongs to `java.base`; the default backend depends on whether the `java.logging` module is present.

## 14. Key Takeaways

`System.Logger.Level` is a Java 9 enum standardizing seven levels: `ALL`, `TRACE`, `DEBUG`, `INFO`, `WARNING`, `ERROR`, and `OFF`. Their severities are `Integer.MIN_VALUE`, `400`, `500`, `800`, `900`, `1000`, and `Integer.MAX_VALUE`, respectively. With the default `LoggerFinder` using JUL, the mapping is `ALL`, `FINER`, `FINE`, `INFO`, `WARNING`, `SEVERE`, and `OFF`. `System.Logger` is a facade; `LoggerFinder` selects the backend and is responsible for mapping levels. Use `isLoggable` or `Supplier` to avoid unnecessary message construction, pass `Throwable` separately when logging errors, and let the application configure the backend per environment.

## 15. References

- [System.Logger.Level – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.Logger.Level.html)
- [System.Logger – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.Logger.html)
- [System.LoggerFinder – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.LoggerFinder.html)
- [java.util.logging.Level – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.logging/java/util/logging/Level.html)